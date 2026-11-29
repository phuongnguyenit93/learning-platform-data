# Nhân bản bất đồng bộ và cửa sổ có thể mất dữ liệu trong Redis

> **Chương:** Nhân bản  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Phạm vi:** Redis primary–replica replication bất đồng bộ; thời điểm xác nhận ghi và truyền dữ liệu; replication ID/offset/backlog/PSYNC; mất dữ liệu khi failover; `WAIT`, `WAITAOF`, `min-replicas-to-write`; replica đọc dữ liệu cũ; persistence, Redis Sentinel/Cluster, Java Jedis, monitoring, ứng phó sự cố và thực hành an toàn.

Redis được dùng rộng rãi để phục vụ cache, session, counter, queue, dữ liệu String/Hash/Set/Sorted Set/Streams và nhiều cấu trúc chuyên biệt với độ trễ thấp. Khi một Redis primary dừng hoạt động, hệ thống thường trông đợi một **replica** thay thế để dịch vụ tiếp tục hoạt động. Nhưng có thêm replica **không đồng nghĩa** mọi lệnh `SET` đã trả `OK` trên primary chắc chắn được giữ lại sau khi chuyển vai trò.

Nguyên nhân cốt lõi: Redis replication mặc định là **bất đồng bộ**. Primary thực thi ghi và có thể xác nhận ngay với client; các bản sao nhận, áp dụng và xác nhận luồng replication **sau đó**. Khoảng thời gian giữa hai mốc tạo ra **cửa sổ có thể mất dữ liệu** (*data-loss window*). Nếu primary chết trước khi replica được chọn đã nhận write mới, failover có thể tạo một primary mới với trạng thái **cũ hơn** trạng thái mà client từng được báo là thành công.

```text
Thời điểm                 Primary P                    Replica R
---------                 ---------                    ---------
t0                        counter = 10                 counter = 10
t1  client gửi INCR       counter = 11
t2  P trả "11" cho client  write đã được ACK
t3                        đang truyền replication      vẫn counter = 10
t4  P gặp sự cố           không sẵn sàng               vẫn counter = 10
t5  R được promote        -                            thành primary, counter = 10

Client từng nhận "11", nhưng sau failover có thể chỉ thấy "10".
```

Đó là **một lịch xảy ra lỗi có thể có**, không phải kết quả của mọi lần failover. Bài học này tập trung giải thích **khi nào** rủi ro xuất hiện, **vì sao** replication offset/lag chưa đủ chứng minh dữ liệu đã bền vững, và **các biện pháp giảm rủi ro** mà không đưa ra lời hứa “zero data loss” thiếu căn cứ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Redis primary–replica replication mặc định bất đồng bộ.
2. Phân biệt **primary đã ACK**, **replica đã nhận/áp dụng**, và **đã fsync vào AOF**.
3. Mô tả cửa sổ mất dữ liệu khi primary crash, network partition hoặc failover.
4. Hiểu replication ID, offset và replication backlog; phân biệt `PSYNC` với full resynchronization.
5. Phân tích vì sao replica có thể trả giá trị cũ cho truy vấn đọc và khi nào đọc từ primary là cần thiết.
6. Giải thích giới hạn an toàn dữ liệu của Redis Sentinel và Redis Cluster.
7. Dùng `INFO replication`/`ROLE` để theo dõi liên kết, offset và tình trạng replica.
8. Sử dụng `WAIT` để đợi ACK từ replica và hiểu tại sao `WAIT` **không tạo strong consistency**.
9. Sử dụng `WAITAOF` (Redis 7.2+) khi cần xác nhận fsync AOF với điều kiện cấu hình phù hợp.
10. Hiểu `min-replicas-to-write`/`min-replicas-max-lag` và lỗi `NOREPLICAS`.
11. Thiết kế persistence, idempotency và nguồn dữ liệu có thẩm quyền khi write không được phép mất.
12. Tích hợp Java Jedis, quản lý cùng connection cho `SET` và `WAIT`, timeout và kết quả không rõ.
13. Đề xuất monitoring và runbook cho sự cố replication lag, full sync hoặc failover.
14. Thực hành bằng một cụm primary/replica thử nghiệm mà **không làm gián đoạn production**.

## 2. Mô hình primary–replica và điều gì được sao chép?

Trong Redis replication cơ bản:

- **Primary (master)** nhận các thao tác ghi của ứng dụng.
- **Replica (secondary/follower)** nhận luồng dữ liệu thay đổi từ primary để duy trì bản sao.
- Primary có thể có **nhiều replica**.
- Replica có thể phục vụ truy vấn đọc nếu cấu hình và yêu cầu độ mới dữ liệu cho phép.
- Sentinel và Redis Cluster cung cấp các lớp bổ sung để phát hiện sự cố/chuyển vai trò, nhưng không biến dữ liệu thành một log đồng bộ theo quorum commit.

```mermaid
flowchart LR
    C[Java API Client] -->|SET, INCR, XADD| P[(Redis Primary)]
    P -->|Replication stream bất đồng bộ| R1[(Replica 1)]
    P -->|Replication stream bất đồng bộ| R2[(Replica 2)]
    R1 -.->|Read nếu chấp nhận stale| Q[Read-only service]
    R2 -.->|Có thể được chọn khi failover| F[Failover controller]
    P -.->|Có thể được chọn khi failover| F
```

Những thay đổi được truyền không chỉ là `SET`:
- String/Hash/Set/Sorted Set/Streams và các cấu trúc dữ liệu khác được thay đổi.
- Xóa key, thay đổi liên quan TTL, expiration và eviction được phản ánh theo cơ chế đồng bộ Redis.
- Tác động ghi của Lua/Functions cũng phải được truyền theo mô hình replication tương ứng.
- Trạng thái replica sau full synchronization thường bao gồm toàn bộ dữ liệu Redis tại mốc đồng bộ cộng các thay đổi đến sau.

**Không hiểu replication là copy một lần rồi bỏ đó.** Redis liên tục giữ kết nối và truyền luồng cập nhật khi kết nối khỏe.

### 2.1. Replica không phải nguồn ghi độc lập mặc định

Redis replica thường được cấu hình `replica-read-only yes`. Nếu client gửi `SET` vào replica read-only, nó nhận lỗi như `READONLY You can't write against a read only replica`. Việc vô hiệu hóa read-only trong một số môi trường không tạo **multi-primary replication hợp nhất xung đột**: những ghi local trên replica có thể biến mất khi resync.

Đối với HA thông thường, ứng dụng phải định tuyến ghi tới **primary hiện hành** theo topology/Sentinel/Cluster client.

### 2.2. Replication không phải backup

Nếu client xóa nhầm một key trên primary, thay đổi đó có thể được replicate tới tất cả replica. Cả cụm cùng bị xóa nhầm. Replica giúp tăng khả năng sẵn sàng và giảm rủi ro mất write trong nhiều sự cố, nhưng **không** thay lịch sử backup, RDB/AOF và khả năng restore theo thời điểm.

## 3. Trình tự ACK: tại sao client nhận OK trước replica?

Một ghi bất đồng bộ điển hình:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: SET key value
    P->>P: Áp dụng vào RAM
    P-->>C: OK
    P-->>R: Stream thay đổi
    R->>R: Xử lý cập nhật
    R-->>P: ACK replication offset
    Note over C,R: OK của SET có thể đến trước ACK của replica
```

Thứ tự thực tế có thể chồng lấn do network scheduling và event loop, nhưng **Redis không bắt primary đợi replica ACK cho từng write mặc định**. Vì vậy, `SET` trả `OK` chứng tỏ primary đã xử lý lệnh trong điều kiện bình thường; nó **không tự chứng minh** replica cụ thể đã nhận, replica khác đã fsync hoặc bản backup offsite đã chứa write.

### 3.1. Ba tầng xác nhận cần tách biệt

| Tầng | Điều gì đã xảy ra? | Chưa chứng minh |
| --- | --- | --- |
| `SET`/`INCR` trả thành công | Primary chấp nhận và xử lý ghi | Có replica đã nhận; ghi đã bền trên đĩa |
| Replica ACK replication offset | Replica xác nhận đã xử lý đến một vị trí trong replication stream | Replica đã fsync AOF; failover chắc chắn chọn replica này |
| AOF fsync confirmation | File AOF liên quan được xác nhận fsync theo tiêu chí `WAITAOF` | Bảo đảm giao dịch phân tán hay tuyệt đối không mất dữ liệu |
| Backup/restore test | Có ảnh dữ liệu đã sao lưu và kiểm tra phục hồi | Mọi write sau mốc backup đều đã bền |

Trong thiết kế hệ thống, các từ “đã ghi”, “đã nhân bản” và “đã lưu bền” không thể dùng thay nhau.

### 3.2. Bản sao đã nhận không nhất thiết là bản được promote

Nếu có replica R1 và R2, write X đã tới R1 nhưng chưa tới R2, rồi R1 cũng gặp sự cố hoặc không được chọn làm primary, **failover sang R2 vẫn có thể mất X**. Đây là một trong những lý do `WAIT` làm tăng an toàn thực tế nhưng không biến Redis thành một hệ thống consensus commit mạnh.

## 4. Định nghĩa cửa sổ có thể mất dữ liệu

Cửa sổ mất dữ liệu có thể hiểu là **tập các thay đổi primary đã ACK nhưng chưa được bảo đảm hiện diện trên node cuối cùng có thể phục vụ sau sự cố**.

```text
ACK trên primary
     |
     |    <--- cửa sổ không chắc replica được promote đã có write --->
     |
Replica nhận và xác nhận tới offset liên quan
     |
Có thể fsync dữ liệu (nếu AOF/policy/WAITAOF)
```

**Không có một hằng số “Redis luôn có thể mất tối đa 1 giây”**. Độ rộng cửa sổ phụ thuộc:
- Tải ghi, network và tốc độ replica áp dụng luồng.
- Replication lag, buffer backlog và việc mất kết nối.
- Cấu hình AOF/RDB và tần suất fsync ở primary/replica.
- Thời gian phát hiện lỗi và chọn primary mới.
- Replica nào còn sống và được chọn trong failover.
- Network partition và các primary cũ vẫn có thể ghi trong một khoảng ngắn.
- Yêu cầu client có/không dùng `WAIT`, `WAITAOF` và kiểm tra trả lời của chúng.

### 4.1. Không quy đổi trực tiếp sang số byte chênh offset

Chênh `master_repl_offset` và offset replica là chênh **vị trí luồng replication**, không phải:
- Số lệnh Redis bị mất.
- Số bản ghi nghiệp vụ đã mất.
- Số mili giây dữ liệu chậm.
- Số byte của dữ liệu ứng dụng cần restore.

Một lệnh tạo payload lớn có thể tăng offset nhiều byte; nhiều lệnh nhỏ cũng thế. Có thể dùng chênh offset như chỉ số **độ trễ luồng** nếu hai bên đang trong cùng history, nhưng **không suy ra số giây RPO bằng cách chia offset cho một hằng số tùy ý**.

### 4.2. RPO là mục tiêu, không phải cam kết ngầm của replication

**Recovery Point Objective (RPO)** mô tả lượng dữ liệu tối đa nghiệp vụ cho phép mất khi khôi phục. Redis replication bất đồng bộ không tự có một upper bound nghiêm ngặt cho mọi sự cố. Khi cần mục tiêu RPO khắt khe, phải thiết kế và kiểm chứng phối hợp persistence, HA, backup và business recovery.

## 5. Ba kịch bản điển hình gây mất dữ liệu

### 5.1. Primary crash trước khi replica nhận write

```text
t0  Primary A: stock=5
t1  Client: DECRBY stock 1
t2  A: stock=4, trả "4"
t3  Luồng replication chưa tới B
t4  A tắt đột ngột
t5  B promote, stock=5
```

Đây là **lost acknowledged write**. Kết quả nghiệp vụ client từng nhận có thể không còn trên primary mới.

### 5.2. Network partition và primary cũ vẫn nhận write

```text
Nhóm mạng X: client C1 ↔ primary cũ A
Nhóm mạng Y: replica B + controller đủ điều kiện promote B

A bị cô lập nhưng vẫn có thể tạm thời nhận write của C1.
B được promote và hình thành lịch sử ghi mới.
Khi A trở lại, nó phải đồng bộ theo lịch sử primary mới;
những write chỉ tồn tại trên nhánh A có thể bị loại bỏ.
```

Đây là một kiểu **split-brain/data divergence** trong cửa sổ sự cố. Sentinel/Cluster có cơ chế kiểm soát availability và promotion, nhưng replication bất đồng bộ không biến tất cả write trên primary cũ thành dữ liệu được giữ lại.

### 5.3. Primary và replica cùng hỏng trước khi dữ liệu được lưu bền

Ngay cả khi replica đã nhận write trong RAM, nếu cả primary và replica mất điện/hỏng ổ, dữ liệu chưa fsync AOF hoặc chưa được snapshot/backup có thể mất. Replication là **số bản sao RAM/đĩa ở nhiều node**, không phải một guarantee durable commit theo mặc định.

### 5.4. Vì sao sự cố thứ hai thường nguy hiểm hơn tưởng tượng?

Ứng dụng có thể nhìn thấy:
- `SET` trả `OK`.
- Primary cũ vẫn trả `GET` giá trị mới.
- Một phần client chuyển sang primary mới và đọc giá trị cũ.

Sau quá trình hợp nhất topology, primary cũ có thể bị đưa về replica và **phải đồng bộ lại** từ primary được chọn. Đừng coi dữ liệu trên primary cũ là source of truth chỉ vì nó chứa các write mới hơn nhưng chưa được hệ HA chọn.

## 6. Replication ID và offset: lịch sử thay đổi của Redis

Redis dùng **replication ID** và **replication offset** để định danh vị trí trong một lịch sử dữ liệu.

- **Replication ID (replid)**: chuỗi nhận diện một lịch sử replication.
- **Offset**: vị trí tăng theo byte của replication stream, phản ánh lượng thay đổi đã được sản sinh/xử lý.
- Cặp `(replid, offset)` giúp một replica biết nó đang đứng ở đâu so với primary của **cùng lịch sử**.

Ví dụ minh họa:

```text
Primary A:
  replid = H1
  master_repl_offset = 12000

Replica B:
  replid = H1
  processed offset = 11800

=> B có thể đang thiếu phần đuôi của stream tới offset 12000.
   Chênh 200 là byte luồng, không phải 200 sự kiện nghiệp vụ.
```

### 6.1. Khi failover thay đổi history

Một replica được promote thường tạo replication ID mới để phân biệt lịch sử ghi mới với lịch sử của primary cũ. Redis có cơ chế **secondary replication ID** (như `master_replid2`) để hỗ trợ một số replica kết nối lại bằng partial sync sau failover.

Không lấy offset từ hai node có **replid không liên quan** rồi trừ nhau như thể chúng thuộc một chuỗi ghi chung.

### 6.2. ROLE khác INFO replication

```redis
ROLE
INFO replication
```

`ROLE` trả vai trò và thông tin offset/replica dưới dạng đáp ứng máy đọc thuận tiện. `INFO replication` cung cấp các field theo dạng text, thường hữu ích cho monitoring. Trong các bản Redis cũ, tên field có thể chứa từ `slave` dù tài liệu mới gọi là *replica*; parser phải dựa vào protocol/version thực tế.

## 7. PSYNC và replication backlog: bắt kịp sau mất kết nối

Khi replica mất kết nối ngắn, nó có thể yêu cầu **partial resynchronization** thay vì tải lại toàn bộ dataset. Redis dùng `PSYNC` với replication ID và offset mà replica đã xử lý.

```mermaid
flowchart TD
    A[Replica kết nối lại] --> B[PSYNC với replid và offset]
    B --> C{Primary còn history và dữ liệu thiếu trong backlog?}
    C -->|Có| D[Partial resync: gửi phần thiếu]
    C -->|Không| E[Full resync: snapshot/dataset + stream tiếp]
    D --> F[Replica tiếp tục theo kịp primary]
    E --> F
```

**Replication backlog** là một vùng nhớ vòng giữ phần dữ liệu replication stream gần đây. Nó giúp replica bị rớt link ngắn nhận lại những byte đã bỏ lỡ. Nếu replica mất kết nối quá lâu và offset cũ đã bị ghi đè khỏi backlog, Redis có thể phải full synchronization.

### 7.1. Cấu hình và metric backlog

```redis
CONFIG GET repl-backlog-size
INFO replication
```

Các field phổ biến:

- `repl_backlog_active`
- `repl_backlog_size`
- `repl_backlog_first_byte_offset`
- `repl_backlog_histlen`

Kích thước backlog nên được đánh giá theo **throughput thay đổi dữ liệu** và **thời gian mất link dự kiến**. Backlog quá nhỏ làm full sync xảy ra thường xuyên; quá lớn chiếm thêm RAM.

### 7.2. Backlog không phải durable transaction log

Backlog được dùng để đồng bộ replica, không phải kho audit/backup lâu dài. Nó có thể bị ghi đè, mất khi restart, hoặc không còn dữ liệu cần thiết cho một lịch sử khác. Không thiết kế “lấy lại đơn hàng bị mất” bằng cách giả định backlog luôn giữ mọi write đã ACK.

### 7.3. Partial sync không xóa rủi ro failover

Nếu replica thành công partial sync **trước** khi primary gặp sự cố, nó có thể chứa các write mới hơn. Nhưng nếu primary chết giữa quá trình và replica chưa nhận phần cuối, những write được primary ACK trong khoảng ấy vẫn có thể mất khi replica được promote.

## 8. Full resynchronization và ảnh hưởng tài nguyên

Khi không thể `PSYNC` phần thiếu, replica cần **full resynchronization**. Mô hình truyền thống:

1. Primary tạo ảnh dataset qua cơ chế RDB/background save hoặc cơ chế full sync phù hợp phiên bản/cấu hình.
2. Primary đồng thời buffer các write mới để gửi sau phần dataset ban đầu.
3. Replica nhận và nạp dataset.
4. Replica áp dụng phần thay đổi đã buffer, rồi tiếp tục stream thường xuyên.

Cơ chế truyền RDB có thể là **disk-based** hoặc **diskless replication** theo cấu hình/phiên bản. Không giả định mọi server luôn ghi một tệp RDB vật lý trên đĩa trước khi truyền.

### 8.1. Full sync không hề miễn phí

- Primary có thể fork, phát sinh copy-on-write.
- Truyền dataset lớn tiêu thụ network throughput.
- Replica nạp dataset có thể tăng RAM, CPU và độ trễ.
- Buffer replication lớn khi write rate cao có thể gây pressure.
- Nếu link lại rớt, quá trình full sync có thể lặp và làm tình trạng lag tệ hơn.

### 8.2. Truy vấn replica trong lúc sync

Hành vi phục vụ read khi đang mất kết nối/đồng bộ phụ thuộc cấu hình như `replica-serve-stale-data`. Một số phiên bản có thể tiếp tục trả dữ liệu cũ, trong khi cấu hình nghiêm ngặt hơn trả lỗi cho lệnh dữ liệu bình thường. Không quảng bá replica là nguồn đọc “luôn mới” chỉ vì nó báo vai trò replica hợp lệ.

## 9. Đọc từ replica: staleness và read-after-write

Một hệ thống dùng replica để giảm tải đọc có thể gặp:

```text
Client C gửi SET profile:42 "new" vào primary.
Primary trả OK.
Client C đọc GET profile:42 qua replica.
Replica chưa áp dụng stream mới nên trả "old".
```

Đây là **stale read** có thể xảy ra ngay cả khi primary không gặp sự cố. Do đó:

| Yêu cầu | Cách định tuyến thường phù hợp |
| --- | --- |
| Đọc cấu hình/catalog chấp nhận trễ nhỏ | Replica có kiểm tra freshness và fallback |
| Đọc lại ngay sau ghi của cùng request | Đọc primary hoặc thiết kế causal/read-your-writes phù hợp |
| Kiểm tra trạng thái vừa thanh toán, phân quyền mới | Nguồn có consistency phù hợp, không tùy tiện đọc replica stale |
| Dashboard/analytics tổng hợp | Replica nếu lag nằm trong ngưỡng sản phẩm |
| Giao dịch cần strong read consistency | Database có cơ chế nhất quán tương ứng, không dựa trên async replica mặc định |

### 9.1. Replica serve stale data

Tham số cấu hình thường gặp:

```redis
CONFIG GET replica-serve-stale-data
CONFIG GET replica-read-only
```

- `replica-serve-stale-data yes`: replica **có thể** tiếp tục trả dữ liệu cũ khi mất liên kết với primary, tùy lệnh/trạng thái.
- `replica-serve-stale-data no`: nhiều lệnh dữ liệu trả `MASTERDOWN` khi replica không còn liên hệ khỏe với primary.
- `replica-read-only yes`: ngăn ghi thường trực từ client tới replica.

Cấu hình này ảnh hưởng availability và freshness, nhưng **không làm async replication thành synchronous replication**.

### 9.2. Không dùng TTL của cache để che data stale

Một session vừa bị thu hồi ở primary có thể vẫn tồn tại vài thời điểm trên replica. TTL không bảo đảm thông báo revoke đến replica ngay lập tức. Với dữ liệu bảo mật nhạy cảm, cân nhắc đọc source of truth/primary theo policy thay vì replica stale.

## 10. Redis Sentinel và Redis Cluster không thực hiện quorum commit dữ liệu

**Sentinel** giám sát primary/replica, phát hiện lỗi và phối hợp promotion một replica khi đủ điều kiện. **Redis Cluster** bổ sung phân vùng key theo hash slots và cơ chế failover từng primary của slot tương ứng.

Chúng cải thiện **availability**, nhưng **không đợi đa số replica xác nhận mỗi write như một giao thức consensus trên dữ liệu** trước khi primary trả `OK`. Những thay đổi đã được ACK trên primary cũ vẫn có thể không nằm trên replica được promote.

### 10.1. Đừng nhầm “quorum Sentinel” với “quorum ghi”

Sentinel quorum dùng để **đánh giá primary lỗi/đồng thuận quyết định điều khiển failover**, không phải một ACK rằng majority replicas đã ghi write nghiệp vụ xuống disk.

### 10.2. Replica được chọn theo tiêu chí nào?

Việc chọn replica để promote thường cân nhắc tính hợp lệ, trạng thái kết nối, độ mới offset, ưu tiên và các quy tắc HA cụ thể. Đây là **best effort**. Không suy ra “đã WAIT 1 thì đúng replica ấy chắc chắn được promote”.

### 10.3. Cluster có thể có cửa sổ phân vùng mạng

Một primary cũ bị cô lập khỏi phần lớn cluster có thể có giai đoạn vẫn phục vụ client trước khi từ chối writes hoặc bị thay thế vai trò. Những write trong giai đoạn này có thể mất sau khi topology hội tụ. Các timeout và chính sách cluster giúp thu hẹp tình huống, không loại bỏ tuyệt đối mọi dạng split-brain/lost write.

## 11. WAIT: đợi replication ACK từ replica

Cú pháp:

```redis
WAIT numreplicas timeout
```

- `numreplicas`: số replica tối thiểu muốn đợi xác nhận.
- `timeout`: **milliseconds**; `0` là **đợi không giới hạn**.
- Kết quả: **số replica thực tế đã xác nhận** các write trước đó trong ngữ cảnh **cùng connection**.

Ví dụ trên một Redis primary có ít nhất một replica:

```redis
SET lab:repl:004:counter 1
WAIT 1 1000
```

Nếu replica đã ACK tới vị trí phù hợp trong vòng 1000 ms, `WAIT` có thể trả `(integer) 1` hoặc hơn. Nếu chưa đủ trước timeout, nó có thể trả `0`. Redis **không tự rollback** `SET` vì `WAIT` hết thời gian.

### 11.1. WAIT phải ở cùng connection với write

Redis theo dõi replication offset của những write trước đó **theo client connection**.

**Đúng:**

```text
Connection A:
    SET order:1 done
    WAIT 1 1000
```

**Sai về mục đích bảo vệ write trước đó:**

```text
Connection A:
    SET order:1 done

Connection B:
    WAIT 1 1000

=> B không tự mang offset của write do A thực hiện.
```

Đây là bẫy thường gặp với connection pool và load balancer. Client library phải giữ cùng **physical connection tới cùng primary** từ lúc write đến lúc `WAIT`.

### 11.2. WAIT kiểm tra thành công bằng số trả về

Sai:

```text
SET key value -> OK
WAIT 1 1000 -> 0
return SUCCESS_WITH_REPLICA_ACK
```

`WAIT` trả số ACK ngay cả khi timeout; **cần so sánh `ackCount >= requestedCount`**. Nếu không đủ, policy có thể:
- Trả trạng thái chưa đạt mức bảo vệ replica (nhưng ghi trên primary **có thể đã được thực hiện**).
- Đợi thêm trong giới hạn deadline hợp lý nếu yêu cầu nghiệp vụ cho phép.
- Lưu outcome và thực hiện reconciliation, không retry ghi mù.
- Chuyển sang hệ thống bền hơn khi nghiệp vụ không chấp nhận rủi ro.

### 11.3. WAIT không bảo đảm fsync

`WAIT` xác nhận replica đã nhận/xử lý replication stream tới offset; nó **không có nghĩa** replica đã fsync write xuống AOF. Khi primary và replica đồng thời gặp sự cố nguồn/đĩa, dữ liệu vẫn có thể mất.

### 11.4. WAIT không biến Redis thành hệ thống nhất quán mạnh

Ngay cả sau `WAIT 1 1000` trả `1`:
- Replica đã ACK có thể không còn sống hoặc không được promote.
- Một replica khác cũ hơn có thể được chọn theo sự cố/thông tin topology.
- Persistence trên các node có thể không đủ.
- Split-brain và network partitions vẫn tồn tại.
- Client timeout sau write/WAIT có thể khiến kết quả nghiệp vụ không rõ.

WAIT **giảm xác suất mất dữ liệu trong nhiều kịch bản**, không đưa ra **cam kết zero loss**.

## 12. WAIT trong transaction, script và một số phiên bản

Theo tài liệu Redis hiện hành, nếu `WAIT` được gọi **bên trong MULTI/EXEC** hoặc **ngữ cảnh không cho phép chặn** như Lua script, nó không block theo cách đợi replica như khi gọi riêng bên ngoài; nó trả số ACK hiện đã biết.

Vì thế:

```redis
MULTI
SET lab:repl:004:counter 2
WAIT 1 1000
EXEC
```

**Không phải mẫu chuẩn để đảm bảo đợi replica cho write mới**. Mẫu rõ ràng hơn:

```redis
MULTI
SET lab:repl:004:counter 2
EXEC
WAIT 1 1000
```

Đảm bảo **cùng connection**, kiểm tra kết quả `EXEC` trước và số ACK của `WAIT` sau.

### 12.1. WAIT có làm mất tính nguyên tử của transaction không?

Không. Transaction Redis vẫn có semantics nguyên tử theo nghĩa không lệnh khác chen vào trong `EXEC`, nhưng `WAIT` gọi **sau** `EXEC` là bước xác nhận replication riêng biệt. Không có “rollback toàn bộ transaction nếu replica chưa ACK” do `WAIT` cung cấp.

### 12.2. Timeout 0 có nguy cơ treo request

`WAIT 1 0` đợi không giới hạn cho tới khi đủ ACK; trong môi trường replica down, nó có thể làm thread HTTP/connection bị giữ rất lâu. Với ứng dụng, dùng timeout dương, tổng deadline và circuit breaker.

## 13. WAITAOF: chờ xác nhận fsync vào AOF (Redis 7.2+)

Từ Redis Open Source **7.2**, lệnh `WAITAOF` giúp kiểm tra việc những write trước đó đã được **fsync vào AOF** trên local primary và/hoặc số replica yêu cầu.

Cú pháp:

```redis
WAITAOF numlocal numreplicas timeout
```

Trong đó:

- `numlocal` = `0` hoặc `1`: có yêu cầu local Redis fsync hay không.
- `numreplicas`: số replica cần xác nhận AOF fsync.
- `timeout`: milliseconds, `0` là không giới hạn.
- Response: **mảng hai số** `[localFsyncCount, replicaFsyncCount]`.

Ví dụ **chỉ trên môi trường có AOF phù hợp**:

```redis
SET lab:repl:004:durable "v1"
WAITAOF 1 1 1000
```

Nếu trả:

```text
1) (integer) 1
2) (integer) 1
```

thì những write trước lệnh trên connection đó đã được xác nhận fsync theo yêu cầu ở một local Redis và ít nhất một replica. Nếu trả `[1, 0]` thì **local fsync đạt, replica fsync chưa đạt**, không được báo “hai bản đã bền”.

### 13.1. Điều kiện dùng WAITAOF

- Redis hỗ trợ `WAITAOF` (Redis 7.2+ hoặc sản phẩm có compatibility tương ứng).
- Nếu `numlocal=1`, **AOF phải bật ở local Redis**.
- Replica được tính phải thực sự hỗ trợ AOF/fsync theo cơ chế yêu cầu.
- Gọi sau write **trên cùng connection tới đúng primary**.
- So sánh cả hai số trả về với ngưỡng mong muốn.
- Tránh `timeout=0` trên đường request có deadline.
- Không đặt trong `MULTI`/Lua rồi kỳ vọng nó chặn cho đến khi fsync.

### 13.2. WAITAOF vẫn không phải strong consensus

Ngay cả fsync được xác nhận trên một số node, failover/topology/persistence và các sự cố độc lập còn có rủi ro. Tài liệu Redis khẳng định `WAITAOF` cải thiện an toàn dữ liệu nhưng **không biến Redis thành một strongly-consistent store**.

### 13.3. So sánh WAIT và WAITAOF

| Tiêu chí | `WAIT` | `WAITAOF` |
| --- | --- | --- |
| Khả dụng | Redis 3.0+ | Redis 7.2+ |
| Đợi điều gì? | Replica ACK các write đã gửi | AOF fsync local/replica |
| Cú pháp | `WAIT N timeout` | `WAITAOF local N timeout` |
| Trả về | Số replica đã ACK | Mảng `[local, replicas]` |
| Cần AOF | Không | Có ở node muốn đếm fsync |
| Tại sao dùng? | Giảm nguy cơ mất write do replica lag | Tăng cơ hội giữ write sau crash/restart |
| Đảm bảo zero data loss? | **Không** | **Không** |
| Trường hợp không nên | Retry nóng/timeout vô hạn, cross-shard thiếu kiểm soát | AOF không bật, version thiếu, yêu cầu SLA vượt khả năng |

## 14. min-replicas-to-write và min-replicas-max-lag

Redis Open Source có hai tham số để yêu cầu primary chỉ chấp nhận ghi khi có đủ replica được coi là **đang kết nối và không quá cũ**:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Ý nghĩa: primary chỉ chấp nhận các lệnh ghi khi có ít nhất **một replica đủ điều kiện** với thời gian nhận ACK gần nhất **không quá 10 giây** theo điều kiện kiểm tra.

**Không hiểu “10 giây” là số giây dữ liệu nhiều nhất có thể mất**. Đây là độ trễ/tuổi lần ACK được dùng để xác định replica đủ điều kiện nhận writes; Redis **không kiểm tra ACK riêng cho mỗi write mới trước khi trả OK** chỉ vì cấu hình này.

### 14.1. Lỗi NOREPLICAS

Nếu không có đủ replica đáp ứng cấu hình, lệnh ghi có thể trả:

```text
NOREPLICAS Not enough good replicas to write.
```

Các lệnh đọc vẫn có thể tiếp tục hoạt động. Đây là lựa chọn **đánh đổi availability để giảm nguy cơ ghi trên primary không có replica khỏe**, chứ không bảo đảm nhất quán tuyệt đối.

### 14.2. Không tự thay đổi cấu hình production khi sự cố

Những lệnh kiểm tra read-only (với quyền cho phép):

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
INFO replication
```

Khi `NOREPLICAS`, cần xem network, lag, replica down, CPU/disk pressure, full sync và policy HA. Hạ `min-replicas-to-write` xuống `0` có thể khôi phục ghi nhưng **tăng rủi ro mất dữ liệu**; quyết định này cần người chịu trách nhiệm RPO/availability phê duyệt, không phải một retry handler tự động.

### 14.3. So sánh với WAIT

- `min-replicas-to-write`: kiểm tra **điều kiện số replica khỏe** khi primary chấp nhận ghi.
- `WAIT`: sau write, client yêu cầu **xác nhận offset đã được một số replica nhận**.
- `WAITAOF`: bổ sung **xác nhận fsync AOF**.
- Ba cơ chế hỗ trợ lẫn nhau trong những thiết kế phù hợp, nhưng không cung cấp **2PC/quorum commit tuyệt đối**.

## 15. Redis persistence và nhân bản: hai trục độc lập

Replica có thể lưu RDB/AOF của riêng mình; primary cũng có thể có AOF/RDB hoặc không. Những chọn lựa này ảnh hưởng **durability khi process/host gặp lỗi**, độc lập với mức lag của replication.

### 15.1. Chỉ replication, không persistence

Nếu cả primary và replica đều chỉ lưu RAM, một sự cố mất điện đồng thời có thể làm mất toàn bộ dữ liệu đã ACK. Bật nhiều replica trên cùng host/power domain cũng không bảo vệ tốt trước common-mode failure.

### 15.2. Chỉ RDB snapshot định kỳ

Nếu primary crash trước lần snapshot mới, dữ liệu sau snapshot có thể mất nếu không có bản sao/nguồn dữ liệu khác giữ nó. Thậm chí một replica có dữ liệu mới trong RAM vẫn có thể chưa snapshot kịp trước khi nó gặp sự cố.

### 15.3. AOF appendfsync và điểm fsync

Một cấu hình AOF có thể dùng `appendfsync everysec`, `always` hoặc policy khác. Mỗi lựa chọn trao đổi throughput/latency với mức mất dữ liệu khả dĩ khi crash. Không coi một write đã đến replica RAM là AOF đã bền, cũng không khẳng định `everysec` bảo đảm mất đúng tối đa một giây trong **mọi** loại lỗi hệ thống.

### 15.4. Primary không persistence và tự restart: trường hợp đặc biệt nguy hiểm

Tài liệu Redis cảnh báo: nếu primary cấu hình **không persistence** nhưng bị restart tự động rất nhanh, nó có thể khởi động với **dataset trống** rồi replica kết nối lại và đồng bộ theo primary trống ấy. Kết quả là replica cũng có thể mất dữ liệu đã giữ trước đó.

Với hệ cần an toàn dữ liệu, **không bật auto-restart mù quáng cho primary không persistence** nếu chưa thiết kế HA/failover và khôi phục phù hợp.

## 16. Redis Cluster: cửa sổ mất dữ liệu theo từng shard

Một Redis Cluster có nhiều primary; mỗi primary chịu trách nhiệm một tập hash slots. Mỗi primary có thể có các replica riêng.

```text
Slot group A: Primary A1 -> Replica A2
Slot group B: Primary B1 -> Replica B2
Slot group C: Primary C1 -> Replica C2
```

Nếu chỉ A1 crash và A2 được promote, các write chưa tới A2 có thể mất **trong slot group A**. B/C có thể không bị ảnh hưởng trực tiếp. Nhưng một nghiệp vụ liên quan nhiều key trải qua nhiều shard có thể bị **trạng thái lệch giữa shard** nếu ứng dụng không có workflow bù trừ.

### 16.1. WAIT trên Cluster không tự đồng bộ nhiều shard

`WAIT` gắn với replication stream/connection tới một primary cụ thể. Nếu Java client cluster-aware gửi ba write tới ba primary khác nhau, gọi `WAIT` một lần trên một connection bất kỳ **không chứng minh** cả ba primary đã được replica của chúng ACK.

Cần:
- Biết key nào thuộc primary nào.
- Thiết kế write và `WAIT`/`WAITAOF` trên đúng connection/node hỗ trợ.
- Hiểu ràng buộc same-slot đối với transaction/Lua nhiều key.
- Xử lý partial failure nếu một shard đạt ACK còn shard khác không.
- Không quảng bá một business transaction nhiều shard là all-or-nothing nếu chưa có cơ chế riêng.

### 16.2. Không dồn mọi key vào một hash tag để né vấn đề

Gom tất cả key vào `{global}` chỉ để có một primary có thể làm **hot slot**, phá phân tán tải và vẫn không bảo đảm an toàn sau primary failover. Cần thiết kế aggregate/partition hợp lý.

## 17. Cùng connection: ví dụ Java Jedis chờ một replica

Trong Jedis, tên API cho `WAIT` là `waitReplicas` (vì `Object.wait()` đã tồn tại trong Java). Tài liệu Jedis hiện đại định nghĩa phương thức dạng:

```java
long waitReplicas(int replicas, long timeout)
```

Ví dụ **chỉ cho primary standalone/lab hoặc client kết nối đúng một primary**:

```java
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class WriteWithReplicaAck {
    private final JedisPool pool;

    public WriteWithReplicaAck(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Result write(String businessId, String payload) {
        if (businessId == null || !businessId.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid businessId");
        }
        Objects.requireNonNull(payload, "payload");

        String key = "lab:repl:004:business:" + businessId;
        try (Jedis jedis = pool.getResource()) {
            // Phải là CÙNG physical connection tới primary.
            String reply = jedis.set(key, payload);
            if (!"OK".equals(reply)) {
                throw new IllegalStateException("Primary write not accepted");
            }

            long acknowledgments = jedis.waitReplicas(1, 1500);
            if (acknowledgments < 1) {
                // Redis primary có thể ĐÃ ghi; WAIT thiếu ACK không rollback SET.
                return Result.PRIMARY_WRITTEN_REPLICA_ACK_NOT_CONFIRMED;
            }

            return Result.PRIMARY_WRITTEN_REPLICA_ACKED;
        }
    }

    public enum Result {
        PRIMARY_WRITTEN_REPLICA_ACKED,
        PRIMARY_WRITTEN_REPLICA_ACK_NOT_CONFIRMED
    }
}
```

**Quan trọng:** đây là ví dụ minh họa cơ chế `WAIT`, chưa phải giải pháp production hoàn chỉnh. Một lỗi socket/timeout giữa `SET` và `WAIT` có thể để lại **outcome unknown**. Để xử lý chính xác, phải gắn business ID, kiểm tra trạng thái tại nguồn và tránh retry ghi có side effect hai lần.

### 17.1. Vì sao không dùng hai lần pool.getResource()?

Sai:

```java
try (Jedis writer = pool.getResource()) {
    writer.set(key, value);
}
try (Jedis reader = pool.getResource()) {
    reader.waitReplicas(1, 1500); // Không gắn với offset writer trước đó.
}
```

Hai lần mượn không bảo đảm cùng connection; ngay cả khi pool có lúc trả cùng socket, code không thể dựa vào tình cờ ấy.

### 17.2. WAIT không tự tạo idempotency

Trong ví dụ trên, `jedis.set(key,payload)` có thể vô tình “idempotent theo giá trị cuối” nếu cùng key và cùng payload. Nhưng thao tác thật như `DECRBY stock 1`, `INCR balance` hoặc `XADD` có side effect khác nhau khi retry. `WAIT`/`WAITAOF` không tạo business dedup.

### 17.3. Redis Cloud/managed và proxy

Nếu kết nối đi qua proxy/router hoặc sử dụng client tự điều phối Cluster, cần kiểm chứng `WAIT` có gắn đúng context primary/shard trên sản phẩm đó. Không suy ra mẫu `JedisPool` tới một node local áp dụng nguyên trạng cho Redis Cloud Active-Active hoặc Cluster nhiều primary.

## 18. Lỗi sau ghi, timeout và idempotency

Một API xử lý “đặt giữ hàng”:

```text
1) DECRBY stock:sku17 1
2) WAIT 1 1000
3) Trả xác nhận cho client
```

Các tình huống:

| Tình huống | Trạng thái có thể | Cách ứng dụng xử lý |
| --- | --- | --- |
| `DECRBY` báo lỗi chắc chắn | Write không đạt contract | Sửa dữ liệu/điều kiện |
| Write trả OK và WAIT đủ ACK | Đã xử lý trên primary + ACK từ replica | Trả mức bảo vệ tương ứng, không khẳng định zero loss |
| Write trả OK nhưng WAIT thiếu ACK | Primary **có thể đã ghi**, replica chưa xác nhận đủ | Không rollback giả; ghi nhận mức bảo vệ thấp |
| Timeout khi gửi write | Không biết primary có xử lý chưa | Tra cứu business ID, không retry vô điều kiện |
| Timeout khi gọi WAIT | Write trước đó có thể đã chạy, ACK có thể đến muộn | Đối soát trạng thái, không gọi write mới mù |
| Failover giữa write và WAIT | Node/connection thay đổi | Xem outcome unknown; xử lý topology và idempotency |
| Primary cũ quay lại sau promotion | Có thể cần resync và bỏ history diverged | Không tin riêng primary cũ là source of truth |

### 18.1. Idempotency key ở nguồn có thẩm quyền

Một thiết kế an toàn hơn khi nghiệp vụ quan trọng:

1. Nhận `operationId` duy nhất từ request.
2. Database giao dịch có unique constraint/transaction ghi nhận operation và thay đổi có thẩm quyền.
3. Sự kiện outbox phát cập nhật cache/Redis và có thể retry idempotent.
4. Redis giữ cache/materialized state; replica giúp HA và scale read.
5. Sau failover, tái dựng Redis từ source of truth nếu cần.

Nếu Redis thật sự là nguồn duy nhất, phải thiết kế dedup và persistence nghiêm túc, có khả năng reconcile, chấp nhận rằng Redis asynchronous replication **không cung cấp cam kết ACID xuyên cluster**.

### 18.2. Không biến thiếu ACK thành “cứ gửi lại lệnh”

Ví dụ `INCR` đã tăng counter rồi `WAIT` trả 0. Nếu client chạy `INCR` lại để “thử replication”, counter có thể thành +2. Nếu cần đợi thêm, xem xét `WAIT` lại trên đúng connection trong giới hạn deadline, chứ **không tái thực hiện write nghiệp vụ** mà không có dedup.

## 19. INFO replication: theo dõi liên kết và offset

Trên node Redis tự quản lý có quyền phù hợp:

```redis
INFO replication
ROLE
```

Ví dụ **giá trị minh họa, không phải output bảo đảm của mọi Redis**:

```text
# Replication
role:master
connected_slaves:1
slave0:ip=127.0.0.1,port=6380,state=online,offset=420500,lag=0
master_replid:example-replid-h1
master_repl_offset:420600
repl_backlog_active:1
repl_backlog_size:1048576
repl_backlog_histlen:780000
```

Một replica có thể hiển thị:

```text
role:slave
master_host:127.0.0.1
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:420500
slave_repl_offset:420500
```

Tên field và tính khả dụng phụ thuộc phiên bản; không hardcode mọi field như bắt buộc có trên server thực.

### 19.1. Cách đọc lag theo thời gian

`lag=0` trong dòng `slave0` thường cho thấy replica có phản hồi ACK gần đây theo độ phân giải giây. Nó **không phải bằng chứng zero lag cho từng write vừa được primary ACK trong mili giây này**.

`master_last_io_seconds_ago` cho biết thời gian từ lần nhận dữ liệu tương tác với primary, không phải một upper bound chắc chắn của stale read. Cần kết hợp offset, health, business freshness và monitoring.

### 19.2. Hãy nhìn cả hướng primary và replica

- Trên primary: `connected_slaves`, từng dòng `slaveN` gồm `state`, `offset`, `lag`, backlog và master offset.
- Trên replica: `master_link_status`, `master_sync_in_progress`, offset, `master_last_io_seconds_ago`, tình trạng tải full sync.
- Trong Sentinel/Cluster: trạng thái failover, số replica phù hợp và topology/promotion events.

Một primary hiển thị `connected_slaves:1` không chứng minh replica đang có mọi dữ liệu mới nhất.

## 20. Monitoring production: đo cửa sổ rủi ro thay vì đếm node

Một dashboard nên có:

| Metric | Ý nghĩa | Đánh giá |
| --- | --- | --- |
| Primary/replica roles | Topology thực | Bất ngờ đổi role cần alert |
| `master_link_status` | Kết nối replica ↔ primary | `down` kéo dài làm tăng rủi ro lag |
| `connected_slaves` | Số replica primary thấy | So với HA policy |
| `slaveN.offset` vs master offset | Độ chậm theo byte stream | Chỉ trừ khi cùng history |
| `slaveN.lag` | Tuổi ACK gần nhất tính bằng giây | Không xem như RPO |
| `master_sync_in_progress` | Full/partial sync đang diễn ra | Phân tích load và read freshness |
| Backlog size/histlen | Khả năng PSYNC phần thiếu | So với write throughput/network loss |
| `WAIT` insufficient ACK rate | Số write thiếu mức bảo vệ kỳ vọng | Metric ứng dụng rất quan trọng |
| `WAITAOF` fsync counts | Số node đã fsync | Tách local và replicas |
| `NOREPLICAS` rate | Primary đang từ chối writes do policy | Alert availability |
| AOF/RDB errors | Lỗi persistence độc lập replication | Rủi ro durability |
| Failover/promotion count | Thay đổi lịch sử và nguy cơ divergence | Incident analysis |
| Replica read staleness | Tuổi dữ liệu theo business version | Cần instrumentation ngoài Redis |
| JVM request latency | p50/p95/p99 write + WAIT | Cân đối safety và latency |

### 20.1. Metric business version là bằng chứng mạnh hơn

Nếu ứng dụng có update sequence/version trên mỗi aggregate, có thể kiểm tra một số ID mẫu trên primary và replica để thấy **khác biệt quan sát được**. Tuy nhiên, không tự suy ra snapshot toàn Redis nhất quán từ vài ID mẫu; đây là telemetry bổ sung.

### 20.2. Không chỉ alert khi replica hoàn toàn down

Replica còn `up` nhưng network chậm, CPU bận, disk/AOF fsync nghẽn hoặc full sync lặp đi lặp lại vẫn có thể khiến cửa sổ dữ liệu chưa được bảo vệ lớn. Alert cần bắt cả offset lag, age ACK, full-sync duration và persistence failures.

## 21. Runbook: xử lý replication lag và sự cố network

Khi phát hiện lag/`NOREPLICAS` hoặc read stale:

1. Xác định **đúng môi trường/node/shard** và topology hiện tại; không dùng hostname cũ nếu failover vừa xảy ra.
2. Đọc `INFO replication`/`ROLE` từ primary và replica khi có quyền.
3. Kiểm tra `master_link_status`, offset, `lag`, `master_sync_in_progress`, backlog.
4. Xem network connectivity, DNS/TLS/ACL, CPU, disk, memory, full sync và Redis logs.
5. Đối chiếu rủi ro RPO: primary vẫn nhận writes? `min-replicas-to-write` đang áp? App đã dùng WAIT/WAITAOF?
6. Nếu replica dùng cho read, cân nhắc **tạm chuyển read sang primary** theo policy khi replica quá cũ.
7. Không tự promote/reconfigure replica hoặc tắt min-replicas policy trên production.
8. Khi topology ổn định, kiểm tra business invariants/idempotency và tìm các write có kết quả không rõ.
9. Giám sát cho tới khi replica theo kịp và persistence/backup trở lại chuẩn.
10. Ghi sự cố, tiến trình timeline, write ACK có thể bị mất, nguyên nhân gốc và hành động phòng ngừa.

### 21.1. Tránh thao tác làm mất dữ liệu trong lúc điều tra

```redis
REPLICAOF NO ONE
REPLICAOF 127.0.0.1 6379
```

Hai lệnh trên là **lệnh đổi role/topology**. Trên một replica, `REPLICAOF NO ONE` có thể promote thành primary; `REPLICAOF host port` có thể làm dữ liệu hiện tại bị thay bởi snapshot/luồng của primary đích. **Không chạy trên production như một bước chẩn đoán thông thường**. Chỉ controller HA/operator được ủy quyền mới thực hiện theo quy trình.

### 21.2. Khi thấy NOREPLICAS

Không coi đây là lỗi client có thể retry vô hạn cho tới khi Redis tự “chịu ghi”. Đây là **một quyết định an toàn dữ liệu cấu hình trên primary**. Cần tìm nguyên nhân replica không đủ điều kiện, đánh giá availability vs RPO và chỉ thay policy sau phê duyệt.

## 22. Tình huống thiết kế A: session và token thu hồi

Một hệ thống auth ghi `session:42 revoked=true` trên primary, đồng thời dịch vụ kiểm tra session lại đọc replica.

- Primary có thể trả `OK` ngay cho thao tác thu hồi.
- Replica chưa nhận write, `GET session:42` có thể vẫn thấy session còn hiệu lực.
- Một lần đọc stale có thể tạo **rủi ro bảo mật** trong cửa sổ replication lag.

Giải pháp kiến trúc:
- Đường xác thực/thu hồi nhạy cảm không dựa hoàn toàn vào async replica đọc stale.
- Dùng source-of-truth/primary hoặc hệ thống auth có consistency contract phù hợp.
- Áp TTL/rotation token, phiên bản quyền, cơ chế revoke list và fail-closed theo yêu cầu.
- Có kiểm thử network partition/replica lag, không chỉ thử ở một instance local.

**Đây không phải bài toán WAIT là đủ.** `WAIT` làm replica có khả năng đã nhận một write, nhưng request xác thực tiếp theo có thể đi tới **replica khác** hoặc xảy ra trong failover; cần policy đọc và định tuyến.

## 23. Tình huống thiết kế B: queue và payment

Một worker nhận message từ Redis Streams, ghi `status=processed` trên Redis rồi gửi tác động thanh toán qua hệ thống ngoài.

Nếu Redis mất acknowledged status sau failover, message có thể được xử lý lại. Nếu ứng dụng không có idempotency, payment bị thực thi hai lần.

Hướng xử lý:
- Mỗi payment có **stable paymentId** và unique constraint/idempotency ở provider hoặc database.
- Dùng outbox/transaction phù hợp cho trạng thái nghiệp vụ có thẩm quyền.
- Redis Streams/replicas có thể giúp phân phối và HA nhưng không đảm bảo exactly-once business effect.
- Monitor consumer acknowledgments, pending entries và khoảng mất dữ liệu khi failover.
- Không suy ra từ `XACK` thành công rằng nội dung đã fsync trên mọi replica.

## 24. Tình huống thiết kế C: cache có thể dựng lại

Một Redis cache giữ 2 triệu bản ghi product lấy từ database. Nếu mất vài giây write cache sau failover:
- Cache có thể chứa giá trị cũ hoặc miss.
- Ứng dụng có thể reload từ database.
- RPO của **cache** có thể chấp nhận rộng hơn RPO của **database gốc**.

Tuy nhiên, khi replica đọc dữ liệu cũ, ứng dụng cần tránh trả những giá trị đã bị thu hồi (giá/permission) nếu nghiệp vụ không cho phép. Cache warmup/invalidations và nguồn sự thật vẫn là một phần thiết kế.

**Không phải mọi hệ thống Redis đều cần `WAIT 2 1000` cho từng `SET cache`**. Chi phí latency/availability có thể lớn hơn lợi ích nếu dữ liệu có thể tái tạo.

## 25. Bài thực hành an toàn: quan sát replication và WAIT

**Điều kiện bắt buộc:** sử dụng Redis Open Source **riêng để học**, đã có một primary thử nghiệm và một replica thử nghiệm hoặc lab do người quản trị tạo. Ví dụ giả định primary ở `127.0.0.1:6379`, replica ở `127.0.0.1:6380`. Đây **không phải cấu hình production**. Không ép sửa role trên Redis có dữ liệu thật và không kill primary để “xem mất dữ liệu”.

### 25.1. Kiểm tra topology không thay đổi dữ liệu

Trên primary:

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 ROLE
```

Trên replica:

```bash
redis-cli -h 127.0.0.1 -p 6380 INFO replication
redis-cli -h 127.0.0.1 -p 6380 ROLE
```

Kỳ vọng:
- Primary có `role:master`, thấy ít nhất một replica ở trạng thái online sau sync.
- Replica có `role:slave`, `master_link_status:up` và `master_sync_in_progress:0` sau khi sync hoàn tất.

Nếu chưa có replica trong lab, không chạy ngay `REPLICAOF` trên instance dùng chung. Hãy dùng **hai instance mới hoàn toàn và rỗng**, có data directory riêng, hoặc để người vận hành thiết lập topology thử nghiệm.

### 25.2. Ghi vào primary và đọc từ replica

```bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:repl:004:demo v1
redis-cli -h 127.0.0.1 -p 6380 GET lab:repl:004:demo
```

Khi liên kết khỏe và replication đã bắt kịp, replica trả `v1`. Nếu đọc ngay lập tức, nó **có thể** chưa kịp; việc nhiều lần demo nhận v1 ngay không chứng minh nhân bản đồng bộ trong mọi tình huống.

### 25.3. Quan sát WAIT trên một connection

Mở một terminal tương tác với **primary**:

```bash
redis-cli -h 127.0.0.1 -p 6379
```

Trong chính terminal ấy:

```redis
SET lab:repl:004:demo v2
WAIT 1 1000
GET lab:repl:004:demo
```

Kỳ vọng khi replica online và kịp ACK:
- `SET` trả `OK`.
- `WAIT 1 1000` trả số `>= 1`.
- `GET` trên primary trả `v2`.

Nếu `WAIT` trả `0` do timeout, **không** kết luận `SET` tự bị rollback. Kiểm tra lại replica và metric trước khi đánh dấu đáp ứng yêu cầu.

### 25.4. Kiểm tra replica lag và offset

```redis
INFO replication
```

Ghi các trường:
- `master_replid`.
- `master_repl_offset`.
- `connected_slaves`, `slaveN.offset` và `slaveN.lag`.
- `repl_backlog_size` và `repl_backlog_histlen`.

Trên replica, ghi `master_link_status`, `master_last_io_seconds_ago`, các offset có sẵn. Tính chênh offset **chỉ khi cùng replication history**; không dùng chênh này để khẳng định đã mất chính xác N lệnh.

### 25.5. Kiểm tra lỗi thiếu replica mà không phá mạng

Nếu lab chưa có replica và không được phép tạo thêm, có thể gọi `WAIT 1 300` sau khi `SET` trên standalone Redis **để quan sát** việc lệnh trả số replica thực tế (thường 0), không cần tắt bất kỳ instance nào. Không chỉnh mạng hay ép failover.

```redis
SET lab:repl:004:single v1
WAIT 1 300
```

Lệnh này có thể trả `0` sau khoảng timeout nếu không có replica ACK. Vẫn phải hiểu write `single=v1` đã được primary xử lý.

### 25.6. WAITAOF là bài tùy chọn theo capability

Chỉ thực hiện nếu Redis test hỗ trợ **Redis 7.2+**, AOF đã bật và hệ thống cho phép:

```redis
SET lab:repl:004:aof-check v1
WAITAOF 1 1 1000
```

Kiểm tra hai số trả về:
- Local `>=1` là local fsync đã đạt.
- Replica `>=1` là ít nhất một replica fsync đã đạt.
- Nếu số nhỏ hơn yêu cầu, coi là **chưa đủ xác nhận**, không tự retry write.

Không tự `CONFIG SET appendonly yes` trên Redis dùng chung để làm bài thực hành vì việc bật AOF có tác động persistence và vận hành.

### 25.7. Thảo luận failover bằng timeline, không phá primary

Cho sơ đồ:

```text
A ACK write X ở offset 1000.
R1 đã ACK offset 1000.
R2 mới ACK offset 980.
A crash, R1 cũng unreachable, R2 được promote.
```

Trả lời:
1. X có chắc tồn tại trên primary mới R2 không?
2. `WAIT 1` thành công trước crash có đủ bảo đảm không?
3. Nếu X là thanh toán quan trọng, cần thành phần nào khác?

Kỳ vọng: (1) không chắc, (2) không, (3) nguồn transaction có thẩm quyền, idempotency, persistence và recovery policy.

Không tắt process hoặc dùng `REPLICAOF NO ONE` trên production để chứng minh ví dụ mất write.

### 25.8. Dọn dữ liệu đúng namespace

```redis
UNLINK lab:repl:004:demo
UNLINK lab:repl:004:single
UNLINK lab:repl:004:aof-check
UNLINK lab:repl:004:counter
UNLINK lab:repl:004:durable
```

Thực hiện trên **primary** lab. Để replica nhận lệnh xóa qua replication; không ghi/xóa trực tiếp trên replica read-only. Nếu cần kiểm tra, đọc `GET` từ replica sau khi nó theo kịp. Không dùng `FLUSHALL`/`FLUSHDB`, không đổi role hoặc phá volume.

## 26. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `SET` OK nhưng replica trả giá trị cũ | Async replication chưa đến hoặc read từ sai node | `INFO replication`, route đọc và freshness |
| `WAIT 1 1000` trả 0 | Chưa có replica ACK theo yêu cầu trong timeout | Kiểm tra link/lag; không retry ghi mù |
| `WAIT` gọi ở pooled connection khác write | Offset không thuộc connection đó | Giữ cùng Jedis connection và đúng primary |
| `WAIT` trong MULTI không chờ như mong muốn | Ngữ cảnh không cho blocking | Gọi sau EXEC cùng connection |
| `WAITAOF` báo lỗi với numlocal=1 | AOF local chưa bật hoặc version/ACL không hỗ trợ | Xác minh `INFO persistence`/version |
| `WAITAOF` trả [1,0] | Local fsync đạt, replica fsync chưa đạt | So ngưỡng, xử lý policy |
| `NOREPLICAS` | Primary thấy thiếu replica khỏe theo cấu hình | Network, replica lag và policy HA |
| `READONLY` trên write | Gửi write tới replica hoặc primary đã đổi vai trò | Refresh topology/primary routing |
| `MASTERDOWN` khi đọc replica | Link down, stale-data mode không cho read | Health/fallback theo consistency |
| `master_link_status:down` | Network, auth, TLS, primary không sẵn sàng | Check logs/config, không promote tùy tiện |
| Full sync lặp đi lặp lại | Backlog thiếu, link chập chờn, replica restart | Đo write rate và backlog/I/O |
| Offset không so sánh được | Replication history/replid khác | Đối chiếu replid/epoch sau failover |
| ACK rồi sau failover mất dữ liệu | Write chưa tới replica được chọn hoặc chưa durable | RPO, WAIT/WAITAOF + backup/idempotency |
| Primary không persistence restart rỗng | Dữ liệu chỉ RAM bị mất, replica sync dữ liệu trống | Thiết kế persistence/auto-restart/HA |
| Cluster một shard vẫn stale dù shard khác khỏe | Mỗi primary có luồng replication riêng | Quan sát đúng shard/slot |
| HTTP timeout sau write | Kết quả có thể đã được áp dụng | Reconcile theo business operationId |
| Metric `lag=0` nhưng đọc vẫn có thể stale | Lag theo tuổi ACK, không phải barrier từng write | Dùng read/write routing hoặc WAIT phù hợp |

## 27. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một lệnh `SET` đã trả `OK` vẫn có thể biến mất sau failover Redis?

**Câu 2.** “ACK trên primary”, “ACK offset từ replica” và “AOF fsync” khác nhau ở điểm nào?

**Câu 3.** Cửa sổ mất dữ liệu có phải luôn đúng một giây không? Hãy nêu ít nhất bốn yếu tố làm nó thay đổi.

**Câu 4.** Nếu primary offset 12000, replica offset 11800 với cùng replid, có thể kết luận replica thiếu 200 lệnh không?

**Câu 5.** Replication backlog giúp điều gì? Nó có phải backup lâu dài không?

**Câu 6.** Khi nào Redis dùng partial `PSYNC` và khi nào cần full sync?

**Câu 7.** Một ứng dụng vừa đổi password/scope trên primary rồi đọc replica trả dữ liệu cũ. Đây có phải bug Redis không? Thiết kế cần làm gì?

**Câu 8.** Sentinel quorum có tương đương quorum ACK cho từng write nghiệp vụ không?

**Câu 9.** `WAIT 1 1000` trả 0 có nghĩa `SET` trước đó chưa chạy không?

**Câu 10.** Vì sao `WAIT` phải được gọi trên cùng connection có write? Connection pool ảnh hưởng thế nào?

**Câu 11.** `WAIT` đã trả 1 nhưng replica được promote khác replica đã ACK. Write có chắc còn không?

**Câu 12.** `WAITAOF 1 1 1000` trả `[1,0]` thì điều gì đã được xác nhận, điều gì chưa?

**Câu 13.** Khi AOF local chưa bật, `WAITAOF` với `numlocal=1` có dùng được không?

**Câu 14.** `min-replicas-to-write 1`, `min-replicas-max-lag 10` có bảo đảm mọi write đã tới replica khi primary trả OK không?

**Câu 15.** Lỗi `NOREPLICAS` là gì? Tắt min-replicas policy có tác động ra sao?

**Câu 16.** Trong Redis Cluster ba primary, gọi `WAIT` trên một primary có bảo vệ write trên hai primary còn lại không?

**Câu 17.** Tại sao không nên chạy một primary không persistence rồi auto-restart mù quáng nếu replica giữ dữ liệu quan trọng?

**Câu 18.** Bật replica read-only có đồng nghĩa replica không thể trả stale data không?

**Câu 19.** Vì sao Redis replication không thay thế backup RDB/AOF lịch sử?

**Câu 20.** Sau timeout ở Java, có thể retry `DECRBY stock 1` vô điều kiện không?

**Câu 21.** Để giám sát rủi ro mất dữ liệu, nên thu thập các metric nào ngoài số lượng replica?

**Câu 22.** Nếu vừa có failover, vì sao cần kiểm tra `replid` trước khi so offset giữa hai node?

**Câu 23.** Một Redis cache dựng lại được từ PostgreSQL có cần cùng mức bảo đảm như sổ cái thanh toán không?

**Câu 24.** Với `WAIT 1 0`, rủi ro đối với thread HTTP khi replica down là gì?

### Gợi ý đáp án

1. Primary ACK trước khi replica chắc chắn nhận write; failover có thể chọn replica cũ.
2. Primary xử lý RAM, replica ACK luồng, AOF xác nhận fsync disk.
3. Không; network, replica lag, write rate, failover, persistence, topology.
4. Không; 200 **byte replication stream**, không phải lệnh.
5. Giúp reconnect dùng partial sync, không phải durable audit log.
6. Còn replid/history và phần thiếu trong backlog thì partial; nếu không full.
7. Async replication cho phép stale; cần consistency/routing phù hợp.
8. Không; Sentinel quorum điều khiển failover, không commit write đa replica.
9. Không; write có thể đã thành công ở primary, WAIT thiếu ACK.
10. Offset của write theo connection; hai connection khác nhau không đủ căn cứ.
11. Không chắc; WAIT giảm rủi ro, không strong consistency.
12. Local đã fsync, chưa đủ replica fsync.
13. Không nếu yêu cầu local AOF fsync.
14. Không; nó kiểm tra số replica ACK đủ gần theo thời gian, không chờ từng write.
15. Không đủ replica khỏe, primary từ chối writes; tắt policy giảm mức an toàn.
16. Không; mỗi shard/primary có stream riêng.
17. Restart trống có thể làm replica đồng bộ lại thành dataset trống.
18. Không; read-only chỉ giới hạn ghi, không làm dữ liệu luôn mới.
19. Replication sao chép cả xóa nhầm; backup giữ điểm khôi phục độc lập.
20. Không; có thể đã trừ một lần, cần operationId/idempotency.
21. Offset difference cùng history, lag/last ACK, sync status, WAIT failures, AOF/RDB status, failover events.
22. Offset chỉ so sánh có ý nghĩa trong cùng replication history.
23. Không; thiết kế RPO theo mức độ mất dữ liệu được chấp nhận.
24. `timeout 0` đợi không giới hạn, có thể giữ tài nguyên lâu.

## 28. Checklist vận hành và thiết kế an toàn dữ liệu

| Nhóm | Câu hỏi cần xác minh | Bằng chứng |
| --- | --- | --- |
| Topology | Primary và replicas thực tế ở đâu? | `ROLE`, `INFO replication` |
| Network | Replica link up, lag ổn định? | `master_link_status`, ACK age |
| Replication stream | replid/offset cùng history và backlog đủ? | `INFO replication`, PSYNC/full-sync logs |
| Read routing | Đường đọc nào chịu được stale? | API contract và read-after-write tests |
| ACK policy | Cần `WAIT` bao nhiêu replica, timeout bao lâu? | Integration tests cùng connection |
| Durability | Cần `WAITAOF`/AOF fsync hay chỉ ACK? | Persistence config, test crash/restart |
| Availability | `min-replicas-to-write` có làm từ chối write? | RPO/availability policy |
| HA control | Sentinel/Cluster chọn replica thế nào? | Failover drill và topology logs |
| Cluster | Các business writes trải trên bao nhiêu shard? | Key slot map, sharded tests |
| RPO | Có chấp nhận mất acknowledged writes không? | SLA, failure analysis |
| Backup | Có RDB/AOF/offsite và restore drill? | Backup metadata và restore report |
| Idempotency | Timeout/failover có thể lặp side effect? | Operation ID và dedup tests |
| Security | Auth/revocation có dùng replica stale không? | Authorization consistency tests |
| Observability | Có alert lag, ACK failures, failover? | Dashboards và paging policy |
| Incident | Khi NOREPLICAS/READONLY/MASTERDOWN, ai quyết định? | Runbook/SRE ownership |
| Capacity | Full sync/COW/network buffer ảnh hưởng tải? | Load test, memory/network metrics |
| Client | Jedis cluster/HA routing và pool bảo đảm đúng connection? | Dependency/API tests |
| Production gates | Mức bảo vệ có được kiểm tra qua lỗi thật? | Controlled staging chaos drill |

**Chỉ có thể tuyên bố “đã nhân bản đủ” nếu có bằng chứng cho đúng write và đúng cơ chế**; một replica báo `online` hoặc `lag=0` chưa đủ để thay thế barrier `WAIT`, và barrier `WAIT` cũng chưa đủ để cam kết bền vững tuyệt đối.

## Tài liệu tham khảo

- [Redis replication — replication async, ID/offset, PSYNC, backlog, min replicas và rủi ro data loss](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT — ACK, cùng connection, timeout và giới hạn consistency](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF — fsync AOF trên local/replica (Redis 7.2+)](https://redis.io/docs/latest/commands/waitaof/)
- [Redis INFO — replication fields và chỉ số offset/backlog](https://redis.io/docs/latest/commands/info/)
- [Redis ROLE — thông tin vai trò và replication offset](https://redis.io/docs/latest/commands/role/)
- [Redis REPLICAOF — đổi topology và cảnh báo xóa dataset khi sync](https://redis.io/docs/latest/commands/replicaof/)
- [Redis PSYNC — partial/full replication synchronization](https://redis.io/docs/latest/commands/psync/)
- [Redis NOREPLICAS — thiếu replica đủ điều kiện](https://redis.io/docs/latest/develop/reference/errors/common/noreplicas/)
- [Redis MASTERDOWN — replica mất liên kết, stale-data policy](https://redis.io/docs/latest/develop/reference/errors/common/masterdown/)
- [Redis persistence — RDB/AOF và tác động durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Sentinel — giám sát primary và failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis Cluster specification — failover, hash slots và data safety](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Jedis ServerCommands — waitReplicas / waitAOF API](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/commands/ServerCommands.html)
- [Redis Jedis — Java client, quản lý connection/pooling](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Software — WAIT/WAITAOF và tính nhất quán trong HA](https://redis.io/docs/latest/operate/rs/databases/durability-ha/consistency/)

**Ghi nhớ:** Redis replication mặc định **bất đồng bộ**: primary có thể ACK write khi replica chưa nhận, và một failover có thể chuyển sang lịch sử **không chứa write đã được xác nhận cho client**. Replication ID/offset và backlog giúp hiểu, đồng bộ lại và giám sát luồng thay đổi, nhưng không bảo đảm zero loss. `WAIT` đợi ACK replica trên **cùng connection**; `WAITAOF` tăng mức bảo vệ bằng xác nhận **fsync AOF**; `min-replicas-to-write` chỉ giới hạn điều kiện chấp nhận ghi khi có replica đủ khỏe. Tất cả đều là biện pháp **giảm rủi ro**, không thay một thiết kế hoàn chỉnh gồm **source of truth, idempotency, persistence, backup, failover runbook, kiểm thử RPO và routing đọc phù hợp**.
