# Đồng bộ đầy đủ, đồng bộ từng phần và replication backlog trong Redis

Trong một hệ thống Redis có **primary** và một hoặc nhiều **replica**, dữ liệu được nhân bản để phục vụ đọc, tăng khả năng sẵn sàng và hỗ trợ failover. Nhưng một replica mới tham gia phải lấy dữ liệu ban đầu từ đâu? Khi mạng đứt 10 giây, replica có phải sao chép lại toàn bộ vài chục GB dữ liệu? Và tại sao cùng một lỗi mạng có lúc chỉ cần vài MB đồng bộ, có lúc lại gây một đợt `BGSAVE` và truyền RDB nặng nề?

Câu trả lời nằm ở ba cơ chế:

1. **Đồng bộ đầy đủ (full synchronization / full resynchronization):** primary tạo một ảnh chụp dữ liệu kiểu RDB, truyền toàn bộ snapshot cho replica, rồi gửi các thay đổi phát sinh trong thời gian sao chép.
2. **Đồng bộ từng phần (partial resynchronization):** replica tái kết nối và chỉ nhận phần **luồng lệnh replication bị bỏ lỡ**, khi primary vẫn nhận diện được lịch sử dữ liệu và còn giữ phần luồng cần thiết.
3. **Replication backlog:** bộ đệm vòng trong bộ nhớ của primary, lưu phần gần đây của luồng replication để cho phép partial resync thay vì truyền lại toàn bộ dataset.

Redis mặc định nhân bản **bất đồng bộ**: primary không chờ mọi replica xác nhận từng ghi trước khi trả kết quả cho client. Vì vậy, phân tích replication phải tách **tốc độ bắt kịp**, **dữ liệu đã áp dụng**, **khả năng phục hồi sau đứt kết nối** và **mức độ bền vững sau failover**.

Bài thuộc chương **Nhân bản** của mô-đun Redis, kết nối với cấu trúc String/Hash/Set/Sorted Set/Streams, TTL, persistence RDB/AOF, Redis Cluster, Sentinel, Java client và chẩn đoán hiệu năng. Trọng tâm là hiểu chính xác **full sync, partial sync và replication backlog**, không coi replication như một cơ chế đồng bộ mạnh hoặc backup độc lập.

> **Thuật ngữ:** Redis trước đây gọi hai vai trò là *master/slave*; tài liệu hiện nay thường dùng **primary/replica**. Một số lệnh, trường thống kê và log vẫn giữ chữ `master` hoặc `slave` vì lý do tương thích, ví dụ `master_repl_offset`, `slave_repl_offset`.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả luồng primary → replica trong điều kiện kết nối ổn định và khi có ngắt kết nối.
2. Giải thích các bước của **full synchronization**: handshake, `PSYNC`, `FULLRESYNC`, snapshot RDB, truyền dữ liệu, nạp snapshot và bắt kịp những lệnh ghi đang phát sinh.
3. Giải thích **partial resynchronization** và ý nghĩa phản hồi `CONTINUE`.
4. Nắm được **replication ID**, **replication offset** và cặp `(replid, offset)` xác định một nhánh lịch sử dữ liệu.
5. Hiểu **replication backlog** là bộ đệm vòng theo **byte của luồng replication**, không phải log sự kiện nghiệp vụ hay số phần tử keyspace.
6. Xác định điều kiện partial sync thành công, các nguyên nhân buộc phải full sync và ý nghĩa của replication ID thứ hai khi failover.
7. Ước lượng `repl-backlog-size` từ tốc độ sinh dữ liệu, thời gian outage kỳ vọng và hệ số dự phòng.
8. Dùng `INFO replication`, `ROLE`, `CONFIG GET` và log để quan sát tình trạng replica và backlog.
9. Giải thích trade-off của disk-based/diskless full sync, COW, RAM, network, replica buffers và tác động tới p95/p99 latency.
10. Phân biệt replication, `WAIT`, persistence và failover; biết vì sao replica đã ACK vẫn không tạo bảo đảm không mất dữ liệu tuyệt đối.
11. Thực hành một primary và một replica Redis bằng Docker, quan sát full sync rồi thử khôi phục kết nối.
12. Thiết kế metric, cảnh báo và quy trình vận hành giúp hạn chế full sync lặp lại.

## 2. Replication giải quyết việc gì?

Một topology đơn giản:

```mermaid
flowchart TB
    App["Ứng dụng Java<br/>ghi lên primary"] --> P["Primary Redis<br/>nhận ghi + tạo replication stream"]
    P --> R1["Replica A<br/>nhận và áp dụng lệnh"]
    P --> R2["Replica B<br/>nhận và áp dụng lệnh"]
    R1 --> Read1["Read clients"]
    R2 --> Read2["Read clients"]
    P --> Backlog["Replication backlog<br/>vòng trong RAM"]
```

Trong trạng thái bình thường, primary phát ra một **luồng các lệnh/hiệu ứng thay đổi dataset** cho replica. Những thay đổi này có thể đến từ:

- `SET`, `HSET`, `SADD`, `ZADD`, `XADD` và các lệnh ghi khác của client.
- Xóa hoặc thay đổi do key hết hạn/eviction theo cơ chế replication của Redis.
- Những thay đổi mà primary cần truyền cho replica để duy trì cùng trạng thái dữ liệu.

Replica nhận và thực thi lại luồng ở đúng thứ tự dành cho lịch sử replication đó. Khi đường mạng và tải ổn định, trạng thái replica thường **bắt kịp** primary sau một khoảng trễ nhỏ, nhưng không nên mặc định replica luôn có dữ liệu mới nhất ngay sau khi client ghi.

### 2.1. Replication khác backup và cache

| Khái niệm | Mục tiêu | Không tự đảm bảo |
| --- | --- | --- |
| **Replication** | Sao chép trạng thái Redis sang replica để đọc/HA | Không mất dữ liệu sau mọi failover, lưu nhiều phiên bản lịch sử |
| **RDB snapshot** | Lưu ảnh chụp dữ liệu tại một thời điểm | Mọi ghi mới sau snapshot đều bền |
| **AOF** | Ghi lại luồng thay đổi theo chính sách lưu bền | Không mất dữ liệu nếu cấu hình fsync/đĩa lỗi không phù hợp |
| **Backup độc lập** | Có bản lưu có thể phục hồi theo chính sách | Tự động có tính sẵn sàng cao |
| **Application cache** | Giảm truy cập nguồn dữ liệu chính | Dữ liệu luôn là nguồn chân lý |

Nếu một client thực hiện `DEL` nhầm trên primary, thay đổi đó thường cũng được nhân bản sang replica. **Replica không phải bản backup giữ nguyên dữ liệu trước khi xóa nhầm.**

### 2.2. Redis Sentinel và Cluster nằm ở lớp khác

Redis Sentinel hoặc Redis Cluster có cơ chế phát hiện lỗi, lựa chọn primary mới và tái cấu hình vai trò. **Full/partial sync** là cơ chế **đồng bộ dữ liệu bên dưới**. Chuyển vai trò tự động không có nghĩa toàn bộ replica đã nhận được tất cả các byte replication trước khi primary cũ chết.

## 3. Hai trục khái niệm: replication ID và offset

Redis cần biết replica có cùng “nhánh lịch sử” với primary hay không, và nó đã đọc tới đâu.

### 3.1. Replication ID: danh tính một lịch sử dữ liệu

Mỗi primary có **replication ID** (thường hiển thị ở trường `master_replid`), là chuỗi định danh một lịch sử replication. Replica đồng bộ với primary cũng dùng lịch sử đó.

Nếu một primary mới được bổ nhiệm sau failover, nó **đổi replication ID chính** để biểu thị một nhánh lịch sử mới. Điều này quan trọng trong tình huống phân vùng mạng: primary cũ có thể tiếp tục nhận ghi trong khi primary mới cũng nhận ghi. Không được coi hai lịch sử phân nhánh là cùng dữ liệu chỉ vì offset tình cờ trùng nhau.

### 3.2. Offset: vị trí trong luồng replication

Primary tăng **replication offset** theo **số byte được tạo trong luồng replication**, không phải:

- Số key đã ghi.
- Số lệnh `SET` hoặc `INCR`.
- Dung lượng RDB.
- Một timestamp theo wall clock.
- Số transaction nghiệp vụ.

Đối với một lịch sử nhất định, cặp:

```text
(replication_id, replication_offset)
```

giúp nhận diện vị trí/trạng thái trong lịch sử dữ liệu. Hai instance có cùng replication ID nhưng offset khác nhau có thể đang ở **hai thời điểm khác nhau trong cùng một lịch sử**.

Ví dụ:

```text
Primary: replid = ABC..., offset = 10 000 000
Replica: replid = ABC..., offset =  9 800 000

Replica có thể cần phần luồng sau offset 9 800 000
để theo kịp primary — nếu primary còn giữ được phần đó.
```

Chênh lệch khoảng 200.000 là độ chênh **byte replication stream**, không có nghĩa chính xác 200.000 byte bộ nhớ key hay 200.000 phần tử dữ liệu đã mất.

### 3.3. Phân biệt đã phát, đã nhận và đã áp dụng

Khi đọc metric, không gộp mọi offset thành một khái niệm:

- Offset phía primary phản ánh vị trí luồng được primary tạo ra.
- Replica có offset thể hiện tiến độ đã xử lý/áp dụng luồng.
- Một số phiên bản expose offset đã đọc so với offset đã xử lý riêng biệt.
- Replica gửi ACK tiến độ cho primary theo cơ chế bất đồng bộ.

Nếu replica còn cách primary 20.000 byte, đó là dấu hiệu cần kiểm tra lag, **không tự chứng minh 20.000 byte lệnh chưa được ghi bền vào disk**. Replication, ACK và persistence là ba lớp khác nhau.

## 4. Bắt đầu đồng bộ: handshake và lệnh PSYNC

Khi replica cấu hình theo primary, chẳng hạn:

```text
replicaof redis-primary.example.internal 6379
```

hoặc chạy lệnh quản trị:

```bash
redis-cli -h replica-host REPLICAOF redis-primary.example.internal 6379
```

replica mở kết nối tới primary và tiến hành handshake. Tùy phiên bản/bảo mật, quá trình gồm kết nối, xác thực, ping, trao đổi thông tin/capability và yêu cầu đồng bộ.

Lệnh trọng tâm là:

```text
PSYNC <replication-id> <offset>
```

- **Lần đầu chưa có lịch sử:** replica có thể gửi ý nghĩa tương đương `PSYNC ? -1`, yêu cầu đồng bộ đầy đủ.
- **Đã từng đồng bộ và tái kết nối:** replica gửi replication ID đã biết cùng offset phù hợp để xin tiếp phần thiếu.
- **Primary quyết định:** nếu đủ điều kiện partial sync, phản hồi `CONTINUE`; nếu không, phản hồi `FULLRESYNC` kèm ID/offset của lịch sử rồi chuyển snapshot.

```mermaid
flowchart TD
    Replica["Replica kết nối tới primary"] --> Handshake["Handshake / AUTH / REPLCONF"]
    Handshake --> PSYNC["PSYNC replid offset"]
    PSYNC --> Match{"Lịch sử ID hợp lệ<br/>và backlog đủ byte?"}
    Match -->|"Có"| CONT["CONTINUE<br/>truyền phần luồng còn thiếu"]
    Match -->|"Không"| FULL["FULLRESYNC<br/>RDB snapshot + ghi phát sinh"]
    CONT --> Online["Replica bắt kịp<br/>tiếp tục nhận stream"]
    FULL --> Online
```

**Không nên gọi `PSYNC` thủ công qua Java app để vận hành replica.** Đây là phần giao thức nội bộ; ứng dụng cấu hình replication qua `replicaof`/`REPLICAOF` và để Redis quản lý handshake, transfer và resume.

## 5. Đồng bộ đầy đủ (FULLRESYNC) diễn ra như thế nào?

Full synchronization xảy ra khi replica không có trạng thái ban đầu phù hợp hoặc không thể nối tiếp lịch sử cũ.

### 5.1. Trình tự chi tiết

1. **Replica yêu cầu đồng bộ:** primary chấp thuận full sync và công bố replication ID/offset tham chiếu trong `FULLRESYNC`.
2. **Primary tạo snapshot:** theo đường replication hiện hành, Redis tạo nội dung RDB của dataset ở một thời điểm xác định, thường thông qua child process chạy nền.
3. **Primary vẫn xử lý ghi:** các thay đổi đến từ client trong thời gian tạo/truyền snapshot được **buffer** để replica không bỏ lỡ.
4. **Chuyển dữ liệu snapshot:** replica nhận RDB từ primary, qua đường dùng file tạm hoặc diskless tùy cấu hình.
5. **Replica nạp snapshot:** dựng trạng thái keyspace tương ứng; trong quá trình tải dataset, khả năng phục vụ đọc và nhu cầu bộ nhớ phụ thuộc phiên bản/chế độ.
6. **Áp dụng những lệnh ghi đã buffer:** replica chạy phần luồng phát sinh sau thời điểm snapshot.
7. **Chuyển sang streaming bình thường:** replica nhận lệnh mới và ACK offset định kỳ.

```mermaid
sequenceDiagram
    participant R as Replica
    participant P as Primary
    participant W as Writer
    R->>P: PSYNC ? -1 (hoặc không đủ history)
    P-->>R: FULLRESYNC replid offset
    Note over P: Tạo RDB snapshot
    W->>P: HSET / SET / XADD
    Note over P: Buffer thay đổi khi snapshot đang tạo/truyền
    P-->>R: RDB snapshot
    Note over R: Nạp RDB vào memory
    P-->>R: Các lệnh ghi đã buffer
    R->>P: REPLCONF ACK offset
    P-->>R: Luồng replication tiếp tục
```

**Điểm dễ nhầm:** snapshot RDB là **mốc dữ liệu nền**, không phải toàn bộ dữ liệu tại thời điểm replica tải xong. Replica vẫn phải áp dụng những thay đổi ghi trong thời gian snapshot được tạo và chuyển qua mạng.

### 5.2. FULLRESYNC không yêu cầu dừng mọi lệnh ghi ở primary

Redis thiết kế quá trình sao chép ban đầu để primary tiếp tục xử lý request. Tuy nhiên, **không blocking hoàn toàn về giao thức không có nghĩa hiệu năng không bị ảnh hưởng**:

- Snapshot thường cần `fork` child process, có thể gây một khoảng latency khi tạo child.
- Copy-on-write (COW) có thể tăng RSS nếu dữ liệu thay đổi nhiều khi snapshot còn diễn ra.
- Network cần truyền dataset lớn.
- Buffers chứa luồng cập nhật mới có thể tăng.
- Replica phải nhận, lưu/nạp snapshot và xử lý phần ghi để bắt kịp.

Một Redis primary lớn đang nhận nhiều ghi, nếu phải full sync nhiều replica liên tục, có thể bị tăng p99 latency hoặc tăng áp lực RAM/disk/network đáng kể.

### 5.3. Tại sao full sync lặp lại là dấu hiệu cần điều tra?

Giả sử dataset đã 40 GB nhưng replica chỉ bỏ lỡ 10 MB lệnh trong một đợt đứt mạng ngắn. Nếu không partial sync được, Redis có thể phải **tạo/truyền lại snapshot của cả dataset**, gây chi phí rất lớn so với phần thay đổi thực sự thiếu.

Nếu log liên tục xuất hiện FULLRESYNC sau reconnect, cần kiểm tra backlog, độ dài outage, tốc độ ghi, thay đổi replication ID, restart/failover và các cấu hình timeout trước khi chỉ tăng RAM tùy ý.

## 6. Đồng bộ từng phần (CONTINUE) diễn ra như thế nào?

Khi replica đứt kết nối một khoảng ngắn rồi quay lại, nó còn biết:

```text
replication ID trước đó
offset đã xử lý gần nhất
```

Primary so sánh lịch sử và kiểm tra còn giữ những byte cần thiết trong **replication backlog** hay không.

Nếu đáp ứng được:

1. Primary chấp nhận partial resync, thông báo `CONTINUE` theo phiên bản giao thức.
2. Replica **không phải nạp lại một bản RDB đầy đủ**.
3. Primary truyền các byte replication stream còn thiếu.
4. Replica xử lý phần thiếu, bắt kịp offset rồi tiếp tục streaming thời gian thực.

```mermaid
sequenceDiagram
    participant P as Primary
    participant B as Replication Backlog
    participant R as Replica
    Note over P,R: Cả hai đã sync tới offset 9000
    R-xP: Network disconnect
    Note over P: Tiếp tục nhận ghi, offset tăng tới 9600
    P->>B: Giữ byte từ khoảng 9001 đến 9600
    R->>P: PSYNC old-replid 9000
    P->>B: Kiểm tra history + phạm vi byte
    B-->>P: Phần cần thiết vẫn còn
    P-->>R: CONTINUE
    P-->>R: Luồng byte bị thiếu
    R->>P: ACK offset mới
```

**Ưu điểm:** tránh chi phí tạo RDB lớn, truyền toàn bộ dataset, nạp lại keyspace và áp lực COW khi thiếu chỉ một đoạn nhỏ.

### 6.1. Partial sync không phải “gửi từng key đã sửa”

Redis không so sánh toàn bộ keyspace để tìm key khác nhau, không gửi một danh sách “khóa cần vá” theo kiểu delta giữa hai snapshot. Nó truyền lại **đoạn liên tiếp của replication stream** đã bị thiếu.

Vì vậy, các khái niệm quan trọng là:

- Luồng byte replication.
- Replication ID và offset.
- Khoảng byte còn trong backlog.

Không phải số key được thay trong khoảng outage.

### 6.2. Partial sync vẫn tiêu thụ tài nguyên

Nếu replica chậm và thiếu hàng trăm MB stream, primary vẫn phải gửi phần đó qua network và replica phải xử lý. “Partial” chỉ có nghĩa **không chuyển toàn bộ snapshot**, chứ không bảo đảm tức thì hoặc không tốn CPU/RAM.

Nếu tốc độ xử lý của replica thấp hơn tốc độ ghi mới của primary trong thời gian dài, replica có thể không bao giờ bắt kịp dù lần reconnect đầu tiên đã bắt đầu partial sync thành công.

## 7. Replication backlog là gì?

**Replication backlog** là một **bộ đệm vòng (circular buffer)** trong RAM, giữ những byte gần nhất của luồng replication mà primary tạo ra.

```text
replication stream:  ... [old bytes][...][recent bytes][newest]
                              ^                 ^
                              |                 |
                  backlog_first_byte    master_repl_offset
```

Khi dữ liệu mới liên tục được ghi, các byte cũ sẽ bị **ghi đè trong vòng đệm** khi hết không gian. Backlog không tăng vô hạn theo toàn bộ lịch sử Redis.

### 7.1. Dung lượng và cửa sổ lịch sử

Giả sử backlog có dung lượng khoảng 4 MiB. Nếu primary liên tục sinh luồng replication, bộ đệm chỉ có thể giữ một **cửa sổ gần đây tối đa theo byte**, không phải theo phút cố định.

| Tốc độ stream trung bình | Backlog 4 MiB có thể giữ khoảng | Ý nghĩa |
| --- | --- | --- |
| 256 KiB/s | 16 giây | Mất kết nối 10 giây có thể còn đủ |
| 1 MiB/s | 4 giây | Mất kết nối 10 giây thường sẽ vượt cửa sổ |
| 4 MiB/s | 1 giây | Outage rất ngắn cũng có thể tràn backlog |

Các con số trên chỉ là phép chia lý thuyết **nếu backlog được duy trì đầy và tốc độ không biến động**. Trong thực tế, có burst, metadata, backlog chưa đầy, thay ID hoặc thay topology khiến kết quả khác.

**Mấu chốt:** đừng cấu hình backlog chỉ theo số giây mong muốn mà không đo **byte/s replication stream ở giờ cao điểm**.

### 7.2. Backlog không giống buffer truyền riêng của replica

Phải phân biệt:

- **Replication backlog:** cửa sổ byte dùng cho **partial resynchronization** sau reconnect.
- **Replication output buffer / queue dành cho từng replica:** dữ liệu primary đang chờ gửi cho một replica hiện tại, có giới hạn và chính sách xử lý client chậm riêng.
- **RDB transfer và buffer ghi trong full sync:** tài nguyên phát sinh trong quá trình tạo/truyền snapshot.
- **AOF:** log cho persistence, không thay backlog để phục vụ `PSYNC`.
- **Redis Streams:** cấu trúc dữ liệu ứng dụng lưu event, không phải replication stream nội bộ.

Tăng `repl-backlog-size` có thể làm partial sync thành công nhiều hơn, nhưng **không tự chữa replica quá chậm**, network quá yếu hoặc output buffer vượt giới hạn.

### 7.3. Backlog không phải cơ chế lưu lịch sử vô hạn

Khi bytes cũ bị ghi đè, primary không thể dùng chúng để “phát lại từ tùy thời điểm”. Không dùng backlog làm audit log hoặc nguồn tái xử lý nghiệp vụ; nó là cơ chế vận hành nội bộ của replication.

## 8. Điều kiện partial sync thành công

Để minh họa, xét:

```text
Primary:
  replid = ABC...
  master_repl_offset = 10 000 000
  repl_backlog_first_byte_offset = 5 805 697
  repl_backlog_histlen = 4 194 304

Replica:
  replid = ABC...
  last processed offset = 5 900 000
```

Replica cần phần stream **sau offset 5.900.000**. Nếu primary còn lịch sử từ 5.805.697 tới 10.000.000 và ID khớp, phần thiếu vẫn ở trong backlog; partial sync có thể xảy ra.

Nếu offset replica mới chỉ là 5.700.000, phần cần thiết đã bị ghi đè khỏi backlog, nên **không thể nối tiếp bằng chỉ những byte hiện có**. Full sync trở thành phương án khôi phục.

### 8.1. Bảng quyết định

| Tình huống | Partial sync? | Vì sao |
| --- | --- | --- |
| Replica mất mạng 2 giây, stream còn trong backlog, cùng replid | **Có thể** | Còn đủ lịch sử |
| Replica offline lâu, byte cần thiết bị ghi đè khỏi backlog | **Không** | Mất đoạn cần phát lại |
| Replica có replid thuộc một lịch sử khác không được primary nhận diện | **Không** | Không thể chứng minh cùng trạng thái nền |
| Replica mới chưa từng đồng bộ | **Không** | Cần snapshot lần đầu |
| Replica theo primary mới sau failover, replid cũ còn được nhận qua ID phụ | **Có thể** | Phụ thuộc offset và backlog |
| Replica có cùng replid nhưng offset nằm ngoài cửa sổ backlog | **Không** | ID khớp chưa đủ |
| Đang sync nhưng replica chậm hơn tốc độ phát sinh write | **Không bảo đảm bắt kịp** | Phải xử lý tải/network/replica capacity |
| Replica đang có snapshot cũ tùy ý | **Không mặc định** | Snapshot phải đi kèm metadata lịch sử/offset phù hợp |

**Lưu ý:** trong thực tế quá trình ra quyết định có thêm chi tiết handshake, các phiên bản `PSYNC`, trạng thái backlog và ranh giới offset. Bảng nhằm giải thích nguyên lý, không phải thuật toán kiểm tra từng byte để tự triển khai.

## 9. Replication ID thứ hai và sự liên tục sau failover

Redis giữ **replication ID chính** và có thể giữ **replication ID thứ hai** cùng một giới hạn offset nhằm hỗ trợ partial sync sau failover. Cơ chế này thường được gọi trong bối cảnh **PSYNC2**.

Khi replica được promote thành primary:

1. Nó nhận vai trò primary và tạo **replication ID chính mới**.
2. Nó lưu **replication ID của lịch sử cũ** dưới dạng ID phụ (`master_replid2`).
3. Nó ghi nhận giới hạn offset của lịch sử cũ (`second_repl_offset`).
4. Những replica khác tái kết nối và có thể dùng replid cũ để xin tiếp dữ liệu, **nếu offset hợp lệ và backlog còn đủ**.
5. Khi các điều kiện không đáp ứng, vẫn phải full sync.

```text
Trước failover:
  Primary A: replid = AAAAA, offset 5000
  Replica B: replid = AAAAA, offset 5000
  Replica C: replid = AAAAA, offset 4900

Sau khi B được promote:
  New Primary B:
    main replid = BBBBB
    secondary replid = AAAAA
    secondary valid up to offset tương ứng

C xin PSYNC dùng AAAAA, offset 4900
  -> có thể CONTINUE nếu lịch sử phụ và backlog đáp ứng.
```

### 9.1. Vì sao không giữ luôn cùng replication ID?

Nếu primary A cũ vẫn nhận ghi trong lúc phân vùng mạng, nó có thể tạo lịch sử mới khác B. Nếu A và B đều tiếp tục dùng cùng ID chính mà có offset trùng nhau cho dữ liệu khác nhau, cặp `(replid, offset)` sẽ mất ý nghĩa nhận diện một lịch sử duy nhất.

Thay ID sau promotion giúp mô hình tránh sự nhập nhằng đó. ID phụ giữ cơ hội nối tiếp những replica đang theo lịch sử cũ **ở phần lịch sử còn tương thích**, không bảo đảm mọi failover đều partial sync.

### 9.2. PSYNC2 không biến replication thành đồng bộ mạnh

Cơ chế ID phụ giúp tiết kiệm full sync trong một số tình huống promotion. Nó không bảo đảm primary mới luôn giữ được mọi lệnh ghi đã ACK ở primary cũ, đặc biệt khi replica được promote còn lag.

Vì vậy luôn tách:

- **Khả năng bắt kịp sau failover** nhờ PSYNC/backlog.
- **Mức mất dữ liệu có thể xảy ra** do replication bất đồng bộ.
- **Chính sách bền vững** RDB/AOF và lựa chọn replica khi failover.

## 10. Ước lượng và điều chỉnh repl-backlog-size

Một quy tắc khởi đầu thực dụng:

\[
\text{backlog mục tiêu}
\ \gtrsim\
\text{tốc độ stream (byte/giây)}
\times
\text{thời gian outage kỳ vọng (giây)}
\times
\text{hệ số dự phòng}
\]

Ví dụ số liệu đo được:

- Replication stream ở giờ cao điểm trung bình **2 MiB/s**.
- Muốn một replica có cơ hội partial sync sau outage **30 giây**.
- Chọn hệ số dự phòng **2** để đỡ burst và sai số.

\[
2\ \mathrm{MiB/s}\times30\ \mathrm{s}\times2
=120\ \mathrm{MiB}
\]

Đây là **giá trị thử nghiệm ban đầu**, không phải một cấu hình chuẩn cho mọi hệ thống.

### 10.1. Xác định tốc độ stream

Không lấy tốc độ từ kích thước database chia thời gian chạy. Có thể đo **chênh lệch `master_repl_offset` theo thời gian**:

```text
t0: master_repl_offset = 100 000 000
t1: master_repl_offset = 108 388 608
thời gian giữa t0 và t1 = 4 giây

tốc độ gần đúng = (108 388 608 - 100 000 000) / 4
                  = 2 097 152 byte/s
                  = 2 MiB/s
```

Đo ở nhiều khoảng: trung bình, p95 hoặc cửa sổ burst cao, không chỉ một mẫu yên tĩnh. Cần hiểu rằng offset phản ánh byte stream; đối với workload thay đổi, số byte có thể lớn hơn payload nghiệp vụ ban đầu do framing và lệnh tương ứng.

### 10.2. Cấu hình backlog

Có thể cấu hình trong `redis.conf` của primary:

```ini
repl-backlog-size 128mb
repl-backlog-ttl 3600
```

Hoặc xem cấu hình hiện tại:

```bash
redis-cli CONFIG GET repl-backlog-size
redis-cli CONFIG GET repl-backlog-ttl
```

Trên Redis lab có quyền quản trị, một số cấu hình có thể đổi lúc chạy:

```bash
redis-cli CONFIG SET repl-backlog-size 134217728
redis-cli CONFIG GET repl-backlog-size
```

Giá trị `134217728` byte tương đương **128 MiB**. Việc runtime config có được giữ qua restart hay không phụ thuộc cơ chế quản lý cấu hình; `CONFIG SET` không tự đảm bảo file config hoặc Kubernetes ConfigMap đã được cập nhật. Hãy sửa cấu hình khai báo theo quy trình quản trị thay vì dựa vào một thay đổi tạm.

### 10.3. Vai trò repl-backlog-ttl

`repl-backlog-ttl` liên quan đến thời gian Redis có thể giữ backlog sau khi **không còn replica nào kết nối**, tùy trạng thái và phiên bản. Nó **không phải** TTL của từng event hoặc TTL của cache key.

Nếu backlog bị giải phóng trong thời gian không có replica, replica quay lại có thể cần full sync dù lượng thay đổi không lớn. Ngược lại, tăng TTL giữ backlog lâu hơn có thể tiêu thụ RAM khi không có replica.

**Không nhầm:**

- `repl-backlog-size`: dung lượng cửa sổ byte.
- `repl-backlog-ttl`: chính sách thời gian giữ backlog khi không có replica theo cơ chế Redis.
- `repl-timeout`: thời gian timeout cho hoạt động liên quan replication.
- `repl-ping-replica-period`: nhịp ping/trao đổi duy trì link.

### 10.4. Backlog lớn hơn không phải lúc nào cũng tốt

Tăng backlog có lợi khi nhiều lần full sync bắt nguồn từ **replica chỉ tạm vắng và phần stream bị bỏ lỡ vừa vượt cửa sổ**. Nhưng nó không sửa được:

- Primary bị restart và lịch sử replication không phù hợp.
- Replica được dựng mới không có dữ liệu.
- Keyspace quá lớn hoặc mạng chậm khiến full sync ban đầu tốn kém.
- Replica thường xuyên bị ngắt vì thiếu CPU/RAM/đĩa.
- Output buffer của một replica đang online bị tràn.
- Bug trong cấu hình địa chỉ, auth, TLS hoặc topology.
- Thay đổi lịch sử sau failover không thể nối tiếp.

Đo nguyên nhân **trước khi tăng hàng GB backlog** trên node RAM hạn chế.

## 11. Quan sát bằng INFO replication và ROLE

### 11.1. Trên primary

```bash
redis-cli INFO replication
redis-cli ROLE
```

Ví dụ một số field thường gặp:

```text
role:master
connected_slaves:1
master_replid:<replication-id-chinh>
master_replid2:<replication-id-phu>
master_repl_offset:10000000
second_repl_offset:-1
repl_backlog_active:1
repl_backlog_size:134217728
repl_backlog_first_byte_offset:...
repl_backlog_histlen:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
```

Các dòng là **mẫu minh họa**, không phải snapshot thực của server. Tên field có chữ `master`/`slave` vẫn tồn tại ở nhiều phiên bản; không dựa vào một con số mẫu làm tình trạng môi trường.

| Field | Cách diễn giải |
| --- | --- |
| `role` | Role primary hay replica |
| `connected_slaves` | Số replica đang kết nối theo thông tin primary |
| `master_replid` | Lịch sử replication chính |
| `master_replid2` | ID phụ có thể phục vụ một giai đoạn sau failover |
| `master_repl_offset` | Offset luồng replication phía primary |
| `second_repl_offset` | Ranh giới offset cho lịch sử ID phụ |
| `repl_backlog_active` | Backlog có đang hoạt động |
| `repl_backlog_size` | Dung lượng backlog được cấu hình |
| `repl_backlog_first_byte_offset` | Offset byte đầu của phần lịch sử đang giữ |
| `repl_backlog_histlen` | Số byte lịch sử hiện có trong backlog |
| `slaveN ... offset` | Tiến độ của một replica mà primary đang thấy |
| `slaveN ... lag` | Dấu hiệu độ trễ ACK/heartbeat theo cách Redis công bố |

**Lưu ý:** `lag` ở dòng replica là một chỉ số vận hành dựa trên thời gian ACK/heartbeat theo triển khai, **không** mặc định bằng số giây data stale của một request cụ thể.

### 11.2. Trên replica

```bash
redis-cli -h replica-host INFO replication
redis-cli -h replica-host ROLE
```

Các field thường gặp:

```text
role:slave
master_host:...
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:...
slave_repl_offset:...
slave_priority:100
slave_read_only:1
```

- `master_link_status:up` nghĩa là link replica–primary hiện đang được báo là up, **không chứng minh mọi dữ liệu đã được ghi bền**.
- `master_sync_in_progress:1` gợi ý đang sync; cách diễn giải các field progress tùy giai đoạn và phiên bản.
- `slave_repl_offset` cho biết tiến độ replica đã xử lý theo metric của nó.
- `master_last_io_seconds_ago` cao có thể là dấu hiệu cần kiểm tra mạng/timeout, nhưng không tự kết luận data loss.
- `ROLE` là output dạng machine-readable tiện cho công cụ quan sát trạng thái/offset.

### 11.3. So sánh offset một cách đúng đắn

Một công cụ giám sát có thể so primary offset và replica offset **khi cùng replication ID/lịch sử**. Nhưng offset có thể đổi nhanh, và hai lệnh `INFO` lấy ở hai thời điểm khác nhau nên số chênh có thể không đại diện cho một ảnh chụp nguyên tử.

Đối chiếu thêm thời gian scrape, trạng thái link, pending full sync, network bytes và ứng dụng có đọc stale không. Không bật cảnh báo vì một chênh lệch vài byte trong một thời điểm đơn lẻ.

## 12. Lab Docker: quan sát initial FULLRESYNC

Lab này dùng hai Redis container riêng, **không có Sentinel/Cluster** và **không bật persistence**, chỉ để thấy giao thức full/partial sync. Không dùng dữ liệu quan trọng.

### Bước 1. Tạo network và hai Redis instance

Các lệnh shell dành cho Docker CLI:

```bash
docker network create redis-repl-lab

docker run -d \
  --name redis-primary-lab \
  --network redis-repl-lab \
  -p 127.0.0.1:6379:6379 \
  redis:7.4 redis-server --save "" --appendonly no

docker run -d \
  --name redis-replica-lab \
  --network redis-repl-lab \
  -p 127.0.0.1:6380:6379 \
  redis:7.4 redis-server \
  --replicaof redis-primary-lab 6379 \
  --save "" --appendonly no
```

**Lưu ý:**

- Image `redis:7.4` là một lựa chọn cố định để lab tái lập được, không phải cam kết “bản mới nhất”. Hệ thống production chọn phiên bản được hỗ trợ và đã kiểm thử.
- Cổng host `6379`/`6380` phải còn trống. Trên máy có Redis khác chạy, đổi binding để tránh xung đột.
- Lab dùng mạng Docker cô lập, không bật auth/TLS; **không public container ra mạng Internet**.
- Các instance không có persistence nên **restart có thể mất dữ liệu**, phục vụ mục tiêu quan sát replication chứ không mô phỏng durability production.

### Bước 2. Kiểm tra role và link

```bash
docker exec redis-primary-lab redis-cli INFO replication
docker exec redis-replica-lab redis-cli INFO replication
docker exec redis-primary-lab redis-cli ROLE
docker exec redis-replica-lab redis-cli ROLE
```

Kỳ vọng sau khi full sync hoàn tất:

- Primary có `role:master`, thường `connected_slaves:1`.
- Replica có `role:slave` và `master_link_status:up`.
- `master_sync_in_progress:0` trên replica.
- Các offset tiến tới gần nhau khi không có thêm ghi.

Nếu replica còn đang nạp RDB, lặp kiểm tra sau một khoảng ngắn; không đọc một snapshot metric rồi kết luận replication lỗi.

### Bước 3. Ghi trên primary và đọc trên replica

```bash
docker exec redis-primary-lab redis-cli SET demo:repl:profile:42 Linh
docker exec redis-primary-lab redis-cli HSET demo:repl:metrics requests 1
docker exec redis-primary-lab redis-cli XADD demo:repl:events '*' type created id 42

docker exec redis-replica-lab redis-cli GET demo:repl:profile:42
docker exec redis-replica-lab redis-cli HGET demo:repl:metrics requests
docker exec redis-replica-lab redis-cli XRANGE demo:repl:events - +
```

Ở thời điểm replica đã bắt kịp, bạn thấy dữ liệu tương ứng. Do replication bất đồng bộ, **đọc ngay lập tức** có thể chưa thấy một ghi vừa thực hiện; hãy so trạng thái link/offset và thử lại thay vì giả định lỗi dữ liệu.

### Bước 4. Xem log full synchronization

```bash
docker logs --tail 100 redis-primary-lab
docker logs --tail 100 redis-replica-lab
```

Tìm các thông điệp thể hiện yêu cầu sync, full resync, gửi RDB và kết nối replica online. **Câu chữ chính xác trong log thay đổi theo phiên bản**, nên không hard-code grep một câu làm điều kiện thành công duy nhất.

## 13. Lab tiếp: mô phỏng mất kết nối và partial resync

Mục tiêu là nhận thấy **reconnect có cơ hội CONTINUE** khi replica chưa bỏ lỡ quá nhiều byte.

### Bước 1. Quan sát backlog trước khi ngắt

```bash
docker exec redis-primary-lab redis-cli INFO replication
docker exec redis-primary-lab redis-cli CONFIG GET repl-backlog-size
```

Ghi lại:

```text
master_replid
master_repl_offset
repl_backlog_first_byte_offset
repl_backlog_histlen
slave_repl_offset
```

### Bước 2. Ngắt riêng mạng của replica

```bash
docker network disconnect redis-repl-lab redis-replica-lab
```

Giữ thời gian mất kết nối ngắn trong lab. Ghi một số lệnh trên primary:

```bash
docker exec redis-primary-lab redis-cli INCR demo:repl:counter
docker exec redis-primary-lab redis-cli INCR demo:repl:counter
docker exec redis-primary-lab redis-cli SET demo:repl:latest v2
```

Khi replica bị tách mạng, nó không nhận những lệnh mới. Primary vẫn tăng offset; backlog có thể giữ những byte phát sinh.

### Bước 3. Kết nối lại

```bash
docker network connect redis-repl-lab redis-replica-lab

docker exec redis-primary-lab redis-cli INFO replication
docker exec redis-replica-lab redis-cli INFO replication
docker exec redis-replica-lab redis-cli GET demo:repl:latest
docker logs --tail 100 redis-primary-lab
docker logs --tail 100 redis-replica-lab
```

Nếu network và DNS trong Docker phục hồi, replica sẽ thử reconnect. Khi lịch sử và byte backlog hợp lệ, log có thể cho thấy **partial synchronization** hoặc cơ chế tương đương. Nếu Redis quyết định full sync, hãy kiểm tra offset/backlog/replid và log trước khi kết luận.

**Không thể bảo đảm 100% trong một lab ngắn sẽ thấy đúng dòng `CONTINUE`**: timing, phiên bản, cách ngắt network, trạng thái kết nối cũ và chính sách backlog đều ảnh hưởng kết quả.

### Bước 4. Thử quan sát khi backlog không đủ (tùy chọn)

Để quan sát trường hợp full sync do thiếu backlog, có thể **trong lab cô lập**:

1. Cấu hình backlog nhỏ ở primary.
2. Ngắt kết nối replica đủ lâu.
3. Ghi nhiều dữ liệu demo để byte stream vượt dung lượng backlog.
4. Kết nối lại và kiểm tra log, `INFO replication`.

**Không thực hiện trên production hoặc dataset quan trọng.** Việc tạo lượng ghi lớn, giảm backlog và ép full sync có thể gây RAM, CPU, disk và network spike. Không dùng một vòng lặp ghi vô hạn chỉ để chứng minh vấn đề.

### Bước 5. Dọn môi trường lab

```bash
docker rm -f redis-replica-lab redis-primary-lab
docker network rm redis-repl-lab
```

Chỉ chạy khi hai container/network này thực sự thuộc **lab của bạn** và không được service khác dùng. Không chạy `FLUSHALL` trên Redis thật.

## 14. Disk-based và diskless full synchronization

Redis hỗ trợ các biến thể truyền snapshot trong full sync.

### 14.1. Disk-based

Ở đường truyền truyền thống, primary tạo RDB qua background save rồi dùng file để chuyển snapshot cho replica. Ưu điểm: có thể phù hợp với hệ thống có disk nhanh và khả năng quản lý transfer; nhược điểm là thêm I/O disk và công việc snapshot.

### 14.2. Diskless replication

Với `repl-diskless-sync`, child process có thể **stream RDB trực tiếp qua network** cho replica, tránh việc dùng file RDB trên disk của primary làm trung gian truyền.

Kiểm tra:

```bash
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
redis-cli CONFIG GET repl-diskless-load
```

**Không đánh đồng các tham số:**

- `repl-diskless-sync`: cách primary tạo/gửi snapshot cho replica.
- `repl-diskless-sync-delay`: khoảng chờ để có cơ hội gom nhiều replica cần full sync vào một đợt transfer, tùy triển khai.
- `repl-diskless-load`: cách replica nhận/nạp snapshot trong những phiên bản hỗ trợ, có đánh đổi khả năng phục vụ/khả năng khôi phục.

Diskless **không bỏ snapshot**; nó thay cách snapshot được truyền, không thay ngữ nghĩa full sync. Network chậm hoặc replica xử lý chậm vẫn có thể gây tải lớn.

### 14.3. Điều chỉnh theo bottleneck thật

Nếu primary disk chậm nhưng network nhanh, diskless có thể hữu ích. Nếu network yếu hoặc có quá nhiều replica cùng sync, tối ưu diskless một mình không giải quyết được tải. Cần benchmark và quan sát:

- Thời gian tạo snapshot và fork latency.
- COW memory và RSS tăng khi ghi mạnh.
- Throughput truyền RDB.
- Thời gian replica load dataset.
- Thời gian catch-up tới offset mới nhất.
- Tác động lên request bình thường và p99.

Đừng đổi nhiều cấu hình replication cùng lúc rồi quy kết mọi cải thiện/thoái hóa cho một tham số.

## 15. Replica chậm, output buffer và backlog: ba bài toán khác nhau

Một hệ thống có thể bị full sync lặp dù backlog trông không nhỏ. Cần phân loại ba trạng thái:

### 15.1. Replica offline rồi reconnect

Giới hạn chính là **khoảng stream bỏ lỡ** so với backlog và replication ID. Tăng backlog có thể cải thiện nếu đây là nguyên nhân.

### 15.2. Replica đang kết nối nhưng không theo kịp

Primary phải duy trì output/buffers dành cho replica chậm. Nếu replica đọc quá chậm, Redis có thể ngắt kết nối theo chính sách client output buffer hoặc timeout. Sau đó replica reconnect và có thể partial hoặc full sync.

Trong trường hợp này, **chỉ tăng backlog mà không xử lý CPU, disk, network của replica có thể chỉ trì hoãn sự cố**.

### 15.3. Replica đang full sync, lag bắt kịp dài

Snapshot đang truyền/nạp, trong khi primary vẫn nhận nhiều ghi. Buffer thay đổi phát sinh có thể rất lớn; sau khi load RDB, replica vẫn cần thời gian xử lý phần cập nhật. Nếu tốc độ ghi nguồn vượt tốc độ catch-up, thời gian online ổn định có thể kéo dài.

### 15.4. Một checklist chẩn đoán nhanh

| Quan sát | Giả thuyết | Kiểm tra thêm |
| --- | --- | --- |
| Full sync sau outage dài | Backlog bị ghi đè | Histlen, first offset, write rate, outage duration |
| Full sync ngay sau promotion | Replication ID/lịch sử thay đổi | replid2, second offset, topology |
| Replica disconnect nhiều lần mỗi phút | Network/timeout/output buffer | Ping, RTT, output buffer, CPU replica |
| Snapshot lớn, RAM primary tăng | Fork/COW khi full sync | Memory, persistence, RSS, write workload |
| Replica link up nhưng data stale | Replica lag hoặc route đọc sai | Read/apply offsets, read path, monitoring |
| Full sync khi replica dựng mới | Không có trạng thái nền tương thích | Đây là hành vi mong đợi |
| Backlog nhiều RAM nhưng vẫn full sync | Lịch sử ID không khớp hoặc buffer không chứa offset cần | replid, offset và trạng thái backlog |
| Replica load chậm | Disk/RAM/cpu replica, dataset lớn | Log load RDB, memory, I/O |
| Nhiều replica join đồng loạt | Batch RDB transfers / network spike | Diskless delay, số replica, lịch triển khai |

## 16. Replication bất đồng bộ, WAIT và min-replicas-to-write

### 16.1. Một ghi đã thành công trên primary chưa chắc có trên replica

Trình tự có thể là:

```text
Client: SET order:1001 paid
Primary: trả OK cho client
Network primary -> replica: chưa truyền xong
Primary chết
Failover chọn replica chưa có thay đổi trên
```

Vì vậy, ứng dụng không thể lấy phản hồi `OK` của `SET` trên primary làm bằng chứng mọi replica đã áp dụng.

### 16.2. WAIT: chờ số replica ACK tiến độ

Redis có lệnh:

```text
WAIT <numreplicas> <timeout-milliseconds>
```

Ví dụ thực hành qua **cùng một kết nối client**:

```redis
SET demo:repl:important value
WAIT 1 1000
```

`WAIT 1 1000` yêu cầu chờ tối đa khoảng 1000 ms để ít nhất một replica xác nhận đã xử lý luồng replication tới mốc ghi trước đó trên **cùng client connection**. Kết quả trả về là **số replica đã ACK trong điều kiện của lệnh**, có thể thấp hơn 1 khi timeout.

**Quan trọng:**

- `WAIT` **không tự rollback `SET`** nếu không đủ replica ACK.
- Một replica ACK không đồng nghĩa dữ liệu đã được fsync bền vào disk.
- Failover vẫn có thể mất những ghi đã được ACK trong một số tình huống.
- `WAIT` không làm Redis trở thành cơ sở dữ liệu có linearizable/quorum commit hay transaction phân tán.
- Không gửi `SET` qua connection A rồi `WAIT` qua connection B và mong tracking mốc ghi hoàn toàn tương đương.

### 16.3. min-replicas-to-write và min-replicas-max-lag

Trên primary có thể xem:

```bash
redis-cli CONFIG GET min-replicas-to-write
redis-cli CONFIG GET min-replicas-max-lag
```

Chính sách này có thể yêu cầu một số replica tối thiểu có ACK gần đây để primary **tiếp tục chấp nhận ghi**. Ví dụ khái niệm:

```ini
min-replicas-to-write 1
min-replicas-max-lag 10
```

Nếu không có đủ replica “khá mới” theo cơ chế này, primary có thể từ chối ghi. Tuy nhiên, nó **không chờ ACK từng lệnh** và không bảo đảm không mất dữ liệu. Nó là một guardrail giảm rủi ro khi primary bị cô lập.

**Đánh đổi:** tăng yêu cầu này có thể làm giảm availability của thao tác ghi khi replica/network gặp sự cố; chọn theo RPO và nhu cầu nghiệp vụ.

## 17. Đọc từ replica và tính nhất quán

Replica hữu ích để giảm tải primary cho truy vấn đọc, nhưng có nguy cơ stale read.

### 17.1. Read-after-write

Ví dụ:

```text
T0: Java ghi SET user:42:status active lên primary -> OK
T1: Java đọc GET user:42:status từ replica
T2: Replica mới nhận và áp dụng lệnh
```

Nếu `T1` đến trước `T2`, Java có thể đọc trạng thái cũ.

Các hướng xử lý:

1. Route những request cần **read-your-writes** tới primary trong một khoảng hoặc toàn luồng liên quan.
2. Dùng `WAIT` khi phù hợp để giảm xác suất đọc stale trên replica đã ACK, nhưng phải biết replica nào được đọc và hiểu không có bảo đảm mạnh toàn topology.
3. Dùng version trong dữ liệu, so sánh version và fallback sang primary khi replica không đủ mới.
4. Chỉ dùng replica cho những API chấp nhận độ trễ vài giây hoặc sai khác tạm thời.

### 17.2. Stale data không tự sửa bằng backlog lớn

`repl-backlog-size` chủ yếu giúp **khôi phục sau kết nối gián đoạn**, không phải tham số trực tiếp làm giảm replication lag trong điều kiện đường truyền ổn định. Nếu replica liên tục xử lý chậm, hãy đánh giá CPU/network/output buffer thay vì chỉ tăng backlog.

### 17.3. Replica không phải nguồn ghi độc lập

Redis replica mặc định ở chế độ read-only theo cấu hình thông thường. Không biến replica thành một primary thứ hai để “ghi nhanh hơn” rồi mong Redis hợp nhất hai nhánh dữ liệu: đó không phải chức năng của replication primary–replica.

## 18. Java Lettuce: đọc INFO replication và xác minh hội tụ

Ví dụ Java 17 minh họa **hai connection riêng**, một trỏ primary ở host port 6379 và một trỏ replica ở host port 6380 theo lab Docker mục 12.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class ReplicationReadDemo {
    public static void main(String[] args) throws Exception {
        RedisClient primaryClient =
                RedisClient.create("redis://127.0.0.1:6379");
        RedisClient replicaClient =
                RedisClient.create("redis://127.0.0.1:6380");

        try (StatefulRedisConnection<String, String> primaryConnection =
                     primaryClient.connect();
             StatefulRedisConnection<String, String> replicaConnection =
                     replicaClient.connect()) {

            RedisCommands<String, String> primary =
                    primaryConnection.sync();
            RedisCommands<String, String> replica =
                    replicaConnection.sync();

            String key = "demo:repl:java:profile:42";
            String value = "v3";

            primary.set(key, value);
            System.out.println("Primary = " + primary.get(key));

            // Replication bất đồng bộ: có thể cần một khoảng để bắt kịp.
            boolean caughtUp = false;
            for (int attempt = 0; attempt < 10; attempt++) {
                if (value.equals(replica.get(key))) {
                    caughtUp = true;
                    break;
                }
                Thread.sleep(100);
            }

            System.out.println("Replica caught up = " + caughtUp);
            System.out.println("Primary replication info:");
            System.out.println(primary.info("replication"));
            System.out.println("Replica replication info:");
            System.out.println(replica.info("replication"));

            if (!caughtUp) {
                System.out.println(
                        "Check link, offsets and server logs; " +
                        "do not assume the write was lost");
            }
        } finally {
            replicaClient.shutdown();
            primaryClient.shutdown();
        }
    }
}
```

**Bài học rút ra:**

- Một response `SET OK` trên primary không bảo đảm `GET` từ replica ngay sau đó trả giá trị mới.
- Một vòng polling có timeout chỉ phục vụ **quan sát hội tụ trong lab**. Nó không thay thiết kế consistency hoặc circuit breaker của API production.
- `info("replication")` dùng để quan sát link/offset; parser ở production nên xử lý field có thể thay đổi theo Redis version.
- Nếu ứng dụng cần đọc dữ liệu ngay sau ghi để ra quyết định quan trọng, ưu tiên primary hoặc một giao thức version/read routing rõ ràng.

### 18.1. Java Cluster/Sentinel cần routing đúng role

Trong Redis Sentinel, client Java có thể tự phát hiện primary mới nếu cấu hình phù hợp. Trong Redis Cluster, client cần nhận diện các primary/replica của từng shard. **Không dùng một endpoint cố định rồi giả định sau failover endpoint ấy vẫn giữ nguyên role**.

Với read-from-replica, cần kiểm tra driver có tự retry/route sang node khác khi timeout không; một thao tác đọc sau failover có thể nhìn thấy lịch sử khác nếu ứng dụng chưa đặt yêu cầu consistency.

## 19. Backlog và khả năng khôi phục sau restart

### 19.1. Restart primary có thể làm mất khả năng partial sync

Nếu primary restart theo cách tạo lịch sử replication mới hoặc không còn backlog tương ứng, replica reconnect có thể không chứng minh được rằng dữ liệu nền của nó vẫn tương thích và phải full sync.

Không suy ra rằng cứ replica giữ dataset trên disk là sẽ partial sync được với mọi primary vừa restart.

### 19.2. Replica restart và metadata replication

Trong một số đường shutdown/restart được Redis hỗ trợ, metadata replication liên quan RDB có thể giúp replica nối tiếp từ một trạng thái trước đó. Tuy nhiên khả năng partial sync sau restart phụ thuộc cách shutdown, định dạng persistence, lịch sử replid/offset và backlog còn ở primary.

**Không mặc định:** replica restore từ bất kỳ AOF/RDB cũ nào cũng đủ thông tin để `PSYNC CONTINUE`. Khi nâng cấp, kiểm thử cụ thể với chế độ persistence đang dùng và cách dừng/khởi động replica.

### 19.3. Kết hợp với Sentinel và Cluster

Khi Sentinel hoặc Cluster promote một replica và các replica khác chuyển theo, ID phụ có thể cho phép partial sync. Nhưng:

- Replica được promote có thể chưa nhận mọi lệnh ghi từ primary cũ.
- Sau failover, primary mới tạo lịch sử replication chính mới.
- Những replica không có phần lịch sử thích hợp hoặc đã thiếu backlog vẫn cần full sync.
- Ứng dụng có thể cần đối soát dữ liệu từ nguồn nghiệp vụ sau failover.

**Không dùng “có 3 replica” làm lời cam kết RPO bằng 0.**

## 20. Những lỗi và dấu hiệu bất thường thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Replica mới bắt đầu và full sync | Không có trạng thái nền | Bình thường; theo dõi thời gian và tài nguyên |
| Mỗi lần mạng chập chờn đều full sync | Backlog quá nhỏ hoặc ID lịch sử không hợp lệ | So replid/offset, backlog first/histlen, tốc độ stream |
| Full sync lâu dù CPU thấp | Dataset lớn, disk hoặc network transfer chậm | Đo RDB transfer, thử diskless nếu phù hợp |
| RAM primary tăng khi sync | Fork/COW, replication buffers, nhiều replica | Theo dõi RSS, memory và write rate |
| Replica `master_link_status:down` | Mạng, DNS, ACL, TLS, timeout, primary chưa sẵn | Kiểm tra log và cấu hình kết nối |
| Replica `master_sync_in_progress:1` lâu | Nạp/chuyển snapshot chưa xong | Đo RDB bytes, disk, CPU và buffer |
| Replica link up nhưng GET trả cũ | Replication lag hoặc route sai node | So offsets/version và read routing |
| Primary offset tăng nhanh khi workload write | Stream phát sinh nhiều byte | Đo bytes/s ở peak, cân nhắc backlog |
| Backlog active nhưng không đủ byte | Outage dài hoặc burst ghi | Tăng size theo số liệu hoặc giảm outage |
| Backlog có nhiều RAM nhưng vẫn full sync | replid khác / history bị đổi / offset không hợp lệ | Kiểm tra failover, primary restart, ID phụ |
| Replica disconnect vì chậm | Client output buffer/IO bottleneck | Giảm tải, tăng network, xem buffer limits |
| `WAIT` timeout hoặc trả 0 | Không đủ replica ACK kịp | Kiểm tra link/lag, không retry ghi mù |
| Ghi bị từ chối khi replica mất | `min-replicas-to-write` hoặc chính sách an toàn khác | Kiểm tra cấu hình và SLA availability |
| Sau failover thiếu một ghi đã OK | Replication bất đồng bộ | RPO, WAIT/durability, nguồn dữ liệu và phục hồi |
| Replica bị WRONGTYPE khi ứng dụng ghi trực tiếp | Replica thường chỉ đọc hoặc dùng sai endpoint | Route write về primary |
| Full sync sau restart replica | Không đủ metadata/offset để partial | Kiểm tra shutdown/persistence và lịch sử |
| Log đầy sync/disconnect lặp lại | Mạng không ổn định/timeout hoặc replica quá tải | Phân loại theo phase, đo latency/CPU/network |

## 21. Thiết kế dashboard và cảnh báo vận hành

Không có một metric duy nhất cho “replication đang tốt”. Nên quan sát ít nhất:

| Nhóm | Metric gợi ý | Mục đích |
| --- | --- | --- |
| Topology | Role primary/replica, số connected replicas | Phát hiện thiếu replica |
| Health | `master_link_status`, last I/O, sync in progress | Phát hiện mất kết nối |
| Progress | Primary offset, replica read/applied offset | Theo dõi khả năng bắt kịp |
| Backlog | Active/size/histlen/first offset | Dự đoán partial sync window |
| Rate | Chênh offset theo thời gian | Đo byte/s stream và burst |
| Recovery | Số lần full sync/partial sync, thời gian catch-up | Đánh giá tính hiệu quả và outage |
| Resources | RAM, RSS/COW, output buffers, CPU | Đánh giá chi phí đồng bộ |
| Transport | Network throughput, RTT, socket errors | Chẩn đoán replica chậm |
| Durability | AOF/RDB status, replica ACK, failover events | Đánh giá rủi ro mất dữ liệu |
| User impact | Read stale/version lag, request p95/p99 | Liên hệ hiệu năng với nghiệp vụ |

### 21.1. Cảnh báo theo nguyên nhân

Ví dụ những loại cảnh báo nên có:

- Replica down quá ngưỡng chấp nhận.
- Lag byte/time kéo dài trong khi replica vẫn connected.
- Full sync xuất hiện nhiều lần trong một khoảng ngắn.
- Backlog window theo tốc độ stream peak nhỏ hơn thời gian outage mục tiêu.
- Fork duration/COW/RSS tăng mạnh khi full sync.
- Replica output buffer tăng và disconnect.
- RDB load/transfer kéo dài vượt giới hạn vận hành.
- `WAIT` trả thấp hơn yêu cầu thường xuyên.
- Failover xảy ra cùng với thiếu dữ liệu hoặc read-after-write violation.

Đặt ngưỡng dựa trên RPO/RTO, throughput và tải thực. Không có một “lag 1 giây là an toàn” áp dụng cho mọi hệ thống.

### 21.2. Một quy trình xử lý sự cố có thứ tự

1. Kiểm tra topology đúng: ai là primary hiện tại, replica nào theo ai.
2. Kiểm tra link: `INFO replication` trên **cả primary và replica**.
3. Xác định replica đang streaming, partial hay full sync.
4. Nếu full sync, xem log để biết do thiếu backlog, đổi replid, restart hay nguyên nhân khác.
5. Đo tốc độ offset và window backlog trước khi thay size.
6. Kiểm tra diskless/RDB, CPU, COW, RAM và network.
7. Kiểm tra persistence/replica lag trước khi route read hoặc failover.
8. Sau điều chỉnh, theo dõi số lần full sync giảm hay không và p99 có cải thiện hay không.

## 22. Case study: backlog không đủ khi mạng gián đoạn

Một Redis primary giữ **20 GiB dữ liệu**, có hai replica. Trong giờ cao điểm, replication stream khoảng **4 MiB/s**. Một replica mất kết nối **90 giây**, trong khi backlog chỉ **64 MiB**.

### 22.1. Ước lượng byte bỏ lỡ

\[
4\ \mathrm{MiB/s}\times90\ \mathrm{s}=360\ \mathrm{MiB}
\]

Replica có thể đã bỏ lỡ khoảng 360 MiB replication stream theo giả định tải ổn định. Nếu backlog chỉ 64 MiB và luồng chạy liên tục, những byte cần thiết đã bị ghi đè. Trên cùng lịch sử ID, primary **vẫn không còn đủ dữ liệu** để partial resync, nên full sync là hệ quả dự kiến.

### 22.2. Vì sao sự cố kéo dài thêm?

Full sync tạo/truyền snapshot của dataset 20 GiB, trong khi primary tiếp tục ghi dữ liệu. Replica phải load snapshot và catch up. Nếu lần full sync diễn ra đúng lúc peak, CPU/RAM/network còn có thể khiến replica bắt kịp chậm hơn.

### 22.3. Cải thiện theo nhiều lớp

- **Backlog:** dùng tốc độ stream peak và outage mục tiêu để thử một size lớn hơn, có dự phòng cho burst.
- **Network:** tìm nguyên nhân outage 90 giây; giải quyết mất kết nối thay vì chỉ tăng backlog.
- **Replica capacity:** đủ RAM/disk/CPU để catch up, tránh disconnect lặp lại.
- **Diskless:** thử nếu disk RDB transfer là nút thắt chính.
- **Monitoring:** cảnh báo trước khi backlog window nhỏ hơn mức outage thực tế.
- **Durability/availability:** xác định liệu ứng dụng có đang đọc replica stale và có RPO chấp nhận được không.

### 22.4. Nếu tăng backlog lên 512 MiB?

Với stream ổn định 4 MiB/s, cửa sổ lý thuyết khoảng:

\[
512\ \mathrm{MiB}/(4\ \mathrm{MiB/s})=128\ \mathrm{giây}
\]

Outage 90 giây **có cơ hội** partial sync khi replid còn hợp lệ và backlog giữ đủ stream. Nhưng peak burst lớn hơn hoặc failover thay lịch sử vẫn có thể dẫn tới full sync. Không nên viết SLA rằng “backlog 512 MiB chắc chắn chịu được mọi outage 90 giây”.

## 23. Bài tập thực hành có đáp án

**Câu 1.** Primary có dataset 8 GiB, một replica mất mạng 5 giây. Replication backlog giữ đủ phần stream thiếu và replid khớp. Cần full sync không?

**Đáp án:** Thông thường **không**. Replica có thể partial sync qua `PSYNC`/`CONTINUE` bằng cách lấy phần luồng bị bỏ lỡ thay vì tải RDB 8 GiB.

**Câu 2.** `master_repl_offset` tăng 20.000 sau 10 lần `SET`. Có thể nói Redis đã tạo thêm 20.000 key?

**Đáp án:** Không. Offset đo **byte replication stream**, không phải số key, lệnh hoặc kích thước bộ nhớ dataset.

**Câu 3.** Vì sao cùng replid chưa đủ để partial sync?

**Đáp án:** Replica còn phải có offset nằm trong lịch sử mà primary **còn giữ**. Nếu phần byte cần phát đã bị ghi đè khỏi backlog, phải full sync.

**Câu 4.** `repl-backlog-size=4 MiB`, stream 1 MiB/s ổn định. Một outage 12 giây có chắc partial sync không?

**Đáp án:** Không. Cửa sổ lý thuyết khoảng 4 giây nếu backlog đầy. Outage 12 giây sinh khoảng 12 MiB stream sẽ vượt vùng giữ; full sync rất có thể cần thiết.

**Câu 5.** Full sync có đóng băng mọi client ghi trên primary tới khi replica load xong không?

**Đáp án:** Không theo thiết kế bình thường. Primary tiếp tục xử lý ghi và buffer cập nhật; nhưng fork/COW/disk/network có thể làm tăng độ trễ và áp lực tài nguyên.

**Câu 6.** Redis full sync đã gửi RDB xong thì replica chắc chắn bắt kịp chưa?

**Đáp án:** Chưa chắc. Replica còn phải áp dụng lệnh ghi phát sinh trong thời gian snapshot tạo/truyền và tiếp tục stream tới offset gần hiện tại.

**Câu 7.** Sau failover, primary mới có replid khác. Mọi replica bắt buộc full sync chứ?

**Đáp án:** Không. Redis có cơ chế ID phụ/PSYNC2 để nối tiếp lịch sử cũ trong phạm vi offset hợp lệ nếu backlog còn đủ.

**Câu 8.** Tăng `repl-backlog-size` sẽ làm một replica đang online mà xử lý chậm tự chạy nhanh hơn?

**Đáp án:** Không. Backlog giúp phục hồi **sau disconnect**. Replica chậm kéo dài cần kiểm tra network, CPU, disk, output buffer và tốc độ ghi nguồn.

**Câu 9.** `WAIT 1 1000` trả `1`. Có thể kết luận ghi chắc chắn bền sau mọi failover không?

**Đáp án:** Không. Lệnh chỉ cung cấp xác nhận tiến độ replication từ số replica mong muốn, không phải fsync hay quorum commit mạnh.

**Câu 10.** Khi đọc từ replica ngay sau ghi lên primary, ứng dụng có thể thấy dữ liệu cũ không?

**Đáp án:** Có. Replication bất đồng bộ tạo cửa sổ stale read. Dùng primary cho đường cần read-your-writes hoặc cơ chế version/wait/read routing phù hợp.

**Câu 11.** `repl-backlog-ttl` có xóa key sau số giây đó không?

**Đáp án:** Không. Nó liên quan giữ backlog khi không còn replica kết nối, không phải TTL dữ liệu ứng dụng.

**Câu 12.** Primary giữ 20 GiB dataset, stream 4 MiB/s; replica offline 90 s, backlog 64 MiB. Nên xử lý thế nào?

**Đáp án:** Ước lượng phần thiếu khoảng 360 MiB nên backlog hiện tại không đủ; cần full sync. Điều tra outage và đánh giá tăng backlog có dự phòng, cùng năng lực network/RAM/disk và chi phí full sync.

## 24. Checklist triển khai production

Trước khi vận hành replication trên Redis:

1. **Topology:** primary và replica thuộc đúng instance/shard, role/routing được cập nhật khi failover.
2. **Handshake:** auth/ACL/TLS/DNS và cấu hình `replicaof` đã kiểm thử.
3. **Độ mới:** ứng dụng xác định API nào được đọc replica và mức stale chấp nhận được.
4. **RPO/RTO:** có mục tiêu mất dữ liệu và thời gian phục hồi rõ ràng.
5. **Persistence:** RDB/AOF và backup được đánh giá riêng, không coi replica là backup đầy đủ.
6. **Backlog:** đo tốc độ `master_repl_offset` theo peak và tính size từ outage mục tiêu.
7. **TTL backlog:** hiểu `repl-backlog-ttl` và tác động khi không còn replica.
8. **Full sync:** đã đo fork/COW/diskless/RDB transfer và headroom RAM chưa?
9. **Buffers:** đã theo dõi replica output buffer và tình trạng client chậm chưa?
10. **Partial sync:** có kiểm thử reconnect ngắn và quan sát log/INFO không?
11. **Failover:** có kiểm thử replid2/second offset và đường sync sau promotion không?
12. **Replication lag:** dashboard theo dõi link, progress, last I/O và sự khác biệt giữa byte lag/ACK/data staleness?
13. **Backpressure:** không để full sync nhiều replica đồng thời làm vượt CPU/RAM/network?
14. **Writes:** nếu dùng `min-replicas-to-write`, đã chấp nhận khả năng từ chối ghi khi thiếu replica?
15. **WAIT:** kiểm tra cùng client connection, timeout và xử lý khi số ACK thấp hơn mong muốn.
16. **Java:** driver có phát hiện role mới, retry hợp lý và không route ghi vào replica?
17. **Cluster/Sentinel:** routing, promotion, reconfiguration và observability tương thích với phiên bản.
18. **Bảo mật:** replication link không lộ ra mạng công khai, credentials/tls được quản lý đúng.
19. **Recovery:** có thể restore từ backup và kiểm chứng keyspace/offset sau sự cố.
20. **Nghiệm thu:** đo hiệu năng cả lúc bình thường **và trong quá trình sync** dưới workload gần thật.

## 25. Ghi nhớ

- **Full sync:** primary tạo/truyền RDB snapshot, buffer những lệnh ghi phát sinh và gửi chúng để replica bắt kịp. Đây là đường khôi phục tốn tài nguyên khi không thể nối tiếp lịch sử.
- **Partial sync:** replica xin phần luồng bị thiếu bằng `PSYNC replid offset`; primary có thể trả `CONTINUE` nếu lịch sử và backlog còn hợp lệ.
- **Replication backlog:** bộ đệm vòng trong RAM theo **byte của replication stream**, không phải event log, cache TTL hay danh sách key thay đổi.
- **Cùng replid chưa đủ:** offset replica phải còn nằm trong vùng lịch sử mà primary giữ. Dữ liệu cần phát bị ghi đè → full sync.
- **replication ID thứ hai/PSYNC2** giúp một số replica nối tiếp qua failover; không phải mọi failover đều cần full sync nhưng cũng không bảo đảm không mất dữ liệu.
- **Backlog sizing** dựa trên byte/s stream ở giờ cao điểm × outage mục tiêu × hệ số dự phòng; tăng size chỉ đúng khi nguyên nhân là cửa sổ backlog quá ngắn.
- **`INFO replication` và `ROLE`** giúp quan sát role, link, ID, offset và backlog; đừng dùng một offset đơn lẻ để kết luận tính bền vững.
- **Diskless full sync** đổi đường truyền snapshot, không loại bỏ chi phí RDB hoặc bảo đảm partial sync.
- **`WAIT` và min-replicas-to-write** có thể giảm rủi ro nhưng không làm Redis trở thành hệ thống đồng bộ mạnh tuyệt đối.
- **Replica có thể stale**, ngay cả khi link đang up; read routing và yêu cầu nhất quán phải được thiết kế ở ứng dụng.

Hiểu mối quan hệ giữa **replication ID, offset và backlog** cho phép trả lời chính xác câu hỏi “lần reconnect này có phải copy lại toàn bộ dữ liệu không?”. Thiết kế tốt cần vừa **duy trì cửa sổ partial resync đủ lớn**, vừa **giảm nguyên nhân replica mất kết nối**, bảo đảm đủ tài nguyên cho full sync bất khả kháng và có kế hoạch durability/failover riêng.

### Tài liệu tham khảo Redis

- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [PSYNC command](https://redis.io/docs/latest/commands/psync/)
- [WAIT command](https://redis.io/docs/latest/commands/wait/)
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)

