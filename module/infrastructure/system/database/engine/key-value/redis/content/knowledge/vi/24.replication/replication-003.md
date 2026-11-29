# Replication offset, độ trễ nhân bản và kiểm tra trạng thái trong Redis

Một nền tảng học trực tuyến có thể triển khai Redis với **primary** nhận các lệnh ghi và một hoặc nhiều **replica** để tăng tính sẵn sàng hoặc chia tải đọc. Khi Java cập nhật số lượt xem, trạng thái phiên học hoặc khóa cache trên primary, dữ liệu đó được chuyển sang replica **bất đồng bộ**. Vì vậy, trong một khoảng thời gian, hai node có thể đang giữ những trạng thái khác nhau.

Làm sao biết replica đã nhận và áp dụng đến đâu? Một replica báo `master_link_status:up` đã chắc chắn bắt kịp primary chưa? Trường `lag=0` trên primary có phải nghĩa là không có bản ghi nào bị chậm? Tại sao khi replica ngắt kết nối rồi nối lại, đôi lúc Redis chỉ truyền phần dữ liệu thiếu, còn đôi lúc phải đồng bộ toàn bộ? Những câu hỏi đó liên quan trực tiếp đến **replication ID, replication offset, acknowledgement, replication backlog và tình trạng kết nối**.

Bài thuộc chương **Nhân bản** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung tập trung vào cách hiểu và đo **replication offset**, phân biệt nhiều ý nghĩa của “lag”, sử dụng `INFO replication`, `ROLE` và các chỉ số liên quan, chẩn đoán full/partial resynchronization, theo dõi Redis Cluster/Sentinel và thiết kế đường đọc Java. Phần lab có hai Redis container để thực hành mà không làm ảnh hưởng môi trường sản xuất.

**Thông điệp quan trọng:** Replication Redis thông thường là **bất đồng bộ**. Một lệnh được primary xác nhận không đồng nghĩa replica đã nhận lệnh, replica đã ghi bền lệnh hay lần đọc từ bất kỳ replica nào cũng thấy ngay kết quả ấy.

## 1. Mô hình primary–replica và dòng dữ liệu nhân bản

Redis sử dụng cơ chế primary–replica: primary xử lý lệnh ghi, tạo **replication stream** và gửi thay đổi đến replica. Replica đọc stream, áp dụng các lệnh tương ứng để tiến gần trạng thái primary.

```mermaid
flowchart LR
    A["Java producer"] -->|"SET / HSET / INCR"| P["Redis primary"]
    P -->|"Replication stream, offset tăng"| R1["Replica A"]
    P -->|"Replication stream, offset tăng"| R2["Replica B"]
    Q["Java reader"] -->|"GET"| R1
    R1 -.->|"ACK offset"| P
    R2 -.->|"ACK offset"| P
```

Một lệnh ghi thành công trên primary thường có dòng thời gian:

```text
T1  Java gửi SET course:42:status published tới primary
T2  Primary thực thi SET, trả OK cho Java
T3  Replication stream đi tới replica
T4  Replica nhận và áp dụng thay đổi
T5  Replica gửi acknowledgement (ACK) offset cho primary
```

Các mốc chỉ minh họa quan hệ logic; hoạt động mạng, gửi stream, xử lý nội bộ và ACK có thể chồng lấp. Điều phải ghi nhớ là **không có cam kết T2 phải đợi T4/T5** trong replication bất đồng bộ mặc định.

| Thành phần | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| Primary | Tiếp nhận và xử lý lệnh ghi | Mọi replica đã nhận ngay lúc trả `OK` |
| Replica | Nhận và áp dụng replication stream | Luôn đồng bộ bằng thời gian thực |
| Replication offset | Theo dõi vị trí trong stream | Số lượng lệnh, số key hoặc số mili giây chậm |
| ACK | Báo tiến độ của replica tới primary | Dữ liệu đã được fsync vào ổ đĩa |
| Replication backlog | Giữ đoạn stream gần đây để replica bắt kịp | Luôn đủ cho mọi lần gián đoạn |

**Replication không phải backup.** Khi người vận hành xóa nhầm một key trên primary, thao tác xóa có thể được replicate tới các replica; muốn quay lại trạng thái cũ vẫn cần backup hoặc cơ chế khôi phục lịch sử phù hợp.

## 2. Replication ID và offset thực sự biểu thị điều gì?

Redis gắn một lịch sử nhân bản với **replication ID** (*replid*), đồng thời theo dõi **offset** là vị trí trong luồng dữ liệu nhân bản. Trên primary, trường `master_repl_offset` cho biết tiến độ vị trí stream của primary tại thời điểm đọc thống kê.

Điểm dễ nhầm: **offset không phải số thao tác ghi**. Nó về bản chất là **vị trí theo byte trong replication stream**. Một `SET` giá trị lớn, một lệnh thay đổi nhiều phần tử hay một số lệnh nhỏ liên tiếp có thể làm offset tăng khác nhau.

```text
Lịch sử nhân bản: replid = ABCD... (minh họa)

Stream:  [bytes 1..1000][bytes 1001..1300][bytes 1301..1600]
Primary offset: 1600
Replica A đã áp dụng đến: 1600
Replica B đã áp dụng đến: 1300

Replica B có khoảng cách offset khoảng 300 byte,
KHÔNG có nghĩa chậm đúng 300 lệnh hay 300 mili giây.
```

### Hai điều kiện để so sánh offset

1. **Cùng lịch sử replication**: cần xét replication ID và các mốc liên quan. Sau failover/chuyển primary, các offset cùng con số không nhất thiết đại diện cùng lịch sử dữ liệu.
2. **Mốc lấy mẫu có thể so sánh**: nếu đọc primary lúc 12:00:01 và replica lúc 12:00:03, hiệu số không phải snapshot nguyên tử của hai node.

Redis có thể công bố `master_replid`, `master_replid2` và `second_repl_offset` để hỗ trợ lịch sử nhân bản khi vai trò primary thay đổi. **Đừng chỉ nhìn một con số offset rồi kết luận node mới đã bắt kịp** nếu replication lineage đã thay đổi.

| Trường/khái niệm | Ý nghĩa thực hành |
| --- | --- |
| `master_replid` | ID của lịch sử nhân bản hiện hành |
| `master_replid2` | ID lịch sử trước được giữ để hỗ trợ một số trường hợp chuyển vai trò |
| `second_repl_offset` | Mốc kết thúc phạm vi liên quan đến ID lịch sử thứ hai |
| `master_repl_offset` | Vị trí stream của primary tại lúc đo |
| Replica offset | Tiến độ stream được replica nhận/xử lý/ACK tùy trường |

**Không** đặt `replid` bằng tên host, địa chỉ IP hay ID Redis Cluster node. Replication ID có ý nghĩa riêng trong protocol PSYNC.

## 3. Độ lệch offset: đọc thế nào cho đúng?

Nếu primary và replica đang đi theo cùng lịch sử nhân bản và lấy số liệu tương đối gần nhau:

\[
\text{offset gap} \approx
\text{primary master\_repl\_offset}
- \text{replica applied/ACK offset}
\]

Ví dụ giả lập:

| Node | Giá trị offset (minh họa) |
| --- | ---: |
| Primary | 5.200.000 |
| Replica A | 5.199.800 |
| Replica B | 5.080.000 |

Khi đó chênh lệch xấp xỉ:

- Replica A: **200 byte**.
- Replica B: **120.000 byte**.

Hai con số này chỉ cho biết **khoảng cách trong stream**, không khẳng định A chậm 200 ms hay B chậm 120.000 ms. Nếu throughput stream là 2 MiB/s, một khoảng lệch 120 KiB có thể được bù rất nhanh; nếu đường truyền chỉ đạt vài KiB/s hoặc replica đang bận CPU, thời gian bắt kịp có thể dài hơn.

### Các loại offset không phải lúc nào cũng đồng nghĩa

Trên replica của một số phiên bản Redis, `INFO replication` có thể hiển thị:

- `slave_read_repl_offset`: tiến độ **đã đọc** từ luồng primary.
- `slave_repl_offset`: tiến độ **đã xử lý/áp dụng** theo trạng thái replica báo cáo.
- `master_repl_offset`: một số phiên bản cũng xuất trường này trên replica, phản ánh offset theo góc nhìn của node đó.

Trên primary, `slave0:...offset=...` biểu diễn tiến độ **replica đã ACK** được primary biết đến. Cần đọc tên trường theo **role và phiên bản**, không coi mọi trường chứa chữ “offset” là cùng một metric.

Nếu thấy offset trên replica tiến xa hơn ACK offset mà primary đang hiển thị, có thể đơn giản là **ACK chưa được gửi/nhận/cập nhật**. Trong một cụm khỏe mạnh, độ lệch nhỏ thoáng qua có thể xảy ra tự nhiên.

## 4. Trường lag trên primary là gì?

Trong `INFO replication` của primary, trường `slave0`/`slave1` thường chứa một dạng:

```text
slave0:ip=172.20.0.3,port=6379,state=online,offset=5200000,lag=0
```

Đây là **output minh họa**, IP và offset không phải số liệu thực của môi trường người học.

**`lag` trong mục replica trên primary thường là số giây kể từ acknowledgement gần nhất được primary nhận từ replica.** Nó **không phải** phép chuyển đổi độ lệch replication offset thành số giây dữ liệu cũ.

| Chỉ số | Đơn vị | Cách hiểu |
| --- | --- | --- |
| `slave0 ... lag=2` | Giây | Primary đã không nhận ACK mới từ replica khoảng 2 giây |
| `master_repl_offset - slave0.offset` | Byte trong replication stream | Khoảng cách tiến độ stream mà primary biết |
| `master_last_io_seconds_ago` trên replica | Giây | Thời gian từ lần I/O gần nhất với primary theo góc nhìn replica |
| Latency GET trên replica | Mili giây | Thời gian một lệnh đọc hoàn thành, không trực tiếp là độ mới dữ liệu |
| Tuổi một event nghiệp vụ | Giây/phút | Cần timestamp/version của dữ liệu để xác minh |

Vì replica thường ACK định kỳ, `lag=1` không tự có nghĩa dữ liệu đọc cũ đúng một giây. Ngược lại, `lag=0` cũng **không chứng minh dữ liệu vừa ghi ở primary đã có trên replica**. Cần kết hợp **link status, ACK offset, offset gap, xu hướng qua nhiều mẫu và tính đúng của dữ liệu nghiệp vụ**.

### Một hiểu nhầm phổ biến

> “Master báo `lag=0` nên replica chắc chắn không trễ và ứng dụng có read-after-write consistency.”

Nhận định này sai. `lag=0` chỉ phản ánh ACK tương đối mới; giữa hai lần ACK, primary vẫn có thể phát sinh dữ liệu mới. Ngoài ra, nếu ứng dụng đang đọc từ replica khác, status của một replica không thay cho replica đó.

## 5. INFO replication trên primary

Trên primary, lệnh chính:

```redis
INFO replication
ROLE
```

Một ví dụ rút gọn có thể trông như sau:

```text
# Replication
role:master
connected_slaves:2
slave0:ip=172.20.0.3,port=6379,state=online,offset=5200000,lag=0
slave1:ip=172.20.0.4,port=6379,state=online,offset=5199800,lag=1
master_replid:0123456789abcdef...             (rút gọn)
master_replid2:0000000000000000000000000000000000000000
master_repl_offset:5200000
second_repl_offset:-1
repl_backlog_active:1
repl_backlog_size:1048576
repl_backlog_first_byte_offset:4151425
repl_backlog_histlen:1048576
```

Lưu ý các chuỗi `...` và giá trị trong output đều là **minh họa**; bản Redis thực trả các ID đầy đủ và trường có thể thay đổi theo phiên bản.

| Trường | Tác dụng giám sát |
| --- | --- |
| `role:master` | Node đang đóng vai primary |
| `connected_slaves` | Số replica đang kết nối được Redis ghi nhận |
| `slave0 ... state=online` | Replica tương ứng đã ở trạng thái online theo primary |
| `slave0 ... offset` | Mốc replica đã ACK mà primary nắm được |
| `slave0 ... lag` | Số giây từ ACK gần nhất |
| `master_repl_offset` | Offset hiện hành của stream primary |
| `master_replid` | ID lịch sử replication hiện hành |
| `repl_backlog_active` | Backlog buffer có đang hoạt động không |
| `repl_backlog_size` | Dung lượng cấu hình dành cho backlog |
| `repl_backlog_first_byte_offset` | Byte đầu tiên còn được giữ trong backlog |
| `repl_backlog_histlen` | Dung lượng lịch sử thực sự đang giữ |

Tên trường `slave0` và `connected_slaves` là **tên legacy còn xuất hiện trong output**, dù tài liệu hiện đại ưu tiên thuật ngữ “replica”. Không cần hiểu đó là một loại node khác.

### ROLE có giúp gì?

`ROLE` trả role và thông tin nhân bản ở một định dạng cấu trúc. Trên primary, kết quả thường chứa role `master`, offset và danh sách replica cùng vị trí stream. Nó hữu ích cho những công cụ muốn nhận diện vai trò, nhưng `INFO replication` thường rõ ràng hơn khi điều tra ACK lag, backlog và trạng thái sync.

## 6. INFO replication trên replica

Trên replica:

```redis
INFO replication
ROLE
```

Ví dụ rút gọn:

```text
# Replication
role:slave
master_host:redis-primary
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:5200000
slave_repl_offset:5200000
slave_priority:100
slave_read_only:1
```

Trong các bản Redis, tên/trường và thứ tự xuất hiện có thể khác. Nếu một trường không được trả về, **không bịa giá trị 0 để điền metric**; kiểm tra version và tài liệu phù hợp.

| Trường | Ý nghĩa quan trọng |
| --- | --- |
| `role:slave` | Node đang là replica |
| `master_host` / `master_port` | Upstream mà replica đang theo |
| `master_link_status:up` | Kết nối upstream đang hoạt động |
| `master_link_status:down` | Đường kết nối tới upstream đang lỗi/ngắt |
| `master_last_io_seconds_ago` | Thời gian tính từ I/O gần nhất với upstream |
| `master_sync_in_progress:1` | Replica đang trong quá trình đồng bộ ban đầu/toàn bộ |
| `slave_read_repl_offset` | Mốc stream replica đã đọc, nếu có |
| `slave_repl_offset` | Mốc stream replica đã xử lý, nếu có |
| `slave_read_only:1` | Replica cấu hình read-only |

**`master_link_status:up` không đồng nghĩa offset đã bằng primary.** Nó chỉ là điều kiện về liên kết; có thể vẫn có backlog, đang xử lý chậm hoặc chưa kịp ACK.

### Replication sync là một trạng thái quan trọng

Trong một lần đồng bộ toàn bộ, replica có thể báo `master_sync_in_progress:1` và những trường tiến độ cụ thể như phần dữ liệu đã chuyển. Lúc này có thể chưa phục vụ dữ liệu theo yêu cầu của ứng dụng. Không chuyển traffic read quan trọng tới replica chỉ vì tiến trình Redis đã phản hồi `PING`.

Nếu link down, replica có thể phục vụ **dữ liệu cũ** tùy cấu hình `replica-serve-stale-data`. Hành vi khi link down phải được kiểm thử với kiểu lệnh và phiên bản thực tế.

## 7. PSYNC: replica hỏi tiếp tục từ offset nào?

Khi replica kết nối tới primary, Redis có thể đồng bộ theo hai hướng:

1. **Partial resynchronization:** truyền phần stream còn thiếu, nếu primary còn dữ liệu lịch sử cần thiết và replication ID/offset đủ điều kiện.
2. **Full resynchronization:** truyền lại trạng thái dữ liệu nền, thường qua RDB, rồi tiếp tục áp dụng các thay đổi phát sinh trong quá trình sync.

Protocol **PSYNC** dùng replication ID và offset để kiểm tra xem replica có thể tiếp tục từ vị trí trước đó hay phải nhận lại toàn bộ.

```mermaid
flowchart TD
    A["Replica reconnect"] --> B["Đề nghị PSYNC: replid + offset"]
    B --> C{"Lịch sử khớp và backlog còn byte cần thiết?"}
    C -->|"Có"| D["Partial resync: truyền phần stream thiếu"]
    C -->|"Không"| E["Full resync: truyền snapshot + stream mới"]
    D --> F["Replica apply, ACK offset, online"]
    E --> F
```

### Vì sao full resync đắt hơn?

Đồng bộ toàn bộ có thể cần:

- Tạo/truyền ảnh dữ liệu và các thay đổi phát sinh lúc sync.
- Băng thông lớn, bộ đệm và I/O đáng kể.
- Thời gian nạp dataset trên replica.
- Thêm CPU và copy-on-write (COW) trên primary tùy cơ chế thực hiện.

Nếu dataset nhiều GiB và replica có link mạng chậm, full resync có thể tạo áp lực lớn hơn nhiều so với việc truyền vài kilobyte stream thiếu. Bởi vậy, **offset và replication backlog là chỉ số vận hành**, không chỉ metadata.

## 8. Replication backlog và điều kiện partial resync

Primary có một **replication backlog** dạng bộ đệm vòng, lưu lịch sử stream gần đây để replica bị đứt kết nối có thể nhận lại phần thiếu.

```text
Replication backlog (minh họa)

|<---- byte còn giữ trong buffer ---->|
                                      primary offset
first byte -------------------------->|
         replica A cần từ đây --------|

Nếu byte mà replica cần vẫn còn -> có cơ hội partial resync.
Nếu đã bị ghi đè khỏi buffer -> thường phải full resync.
```

Các trường trong `INFO replication`:

```redis
INFO replication
CONFIG GET repl-backlog-size
CONFIG GET repl-backlog-ttl
```

| Tên | Cách hiểu |
| --- | --- |
| `repl_backlog_size` | Dung lượng vòng đệm đã cấu hình (byte) |
| `repl_backlog_first_byte_offset` | Offset byte đầu tiên còn lưu |
| `repl_backlog_histlen` | Số byte stream thực sự còn trong backlog |
| `repl_backlog_active` | Backlog có đang được sử dụng không |
| `repl-backlog-ttl` | Khoảng thời gian Redis có thể giữ backlog sau khi không còn replica kết nối, tùy chế độ và phiên bản |

Khi backlog hoạt động và có dữ liệu, đoạn byte hiện còn xấp xỉ:

\[
[\text{first\_byte\_offset},
 \text{first\_byte\_offset} + \text{histlen} - 1]
\]

Để partial resync, replica cần byte **tiếp theo** sau offset đã đồng bộ trước đó, và đoạn cần đó phải còn trong lịch sử phù hợp. **Khoảng nằm trong backlog chưa phải điều kiện duy nhất**: replication ID, phiên bản, trạng thái failover và các điều kiện PSYNC cũng phải phù hợp.

### Backlog không phải cache dữ liệu key

Backlog lưu **stream bytes**, không chứa “1000 key gần nhất”. Tốc độ write traffic lớn có thể ghi đè vòng đệm rất nhanh, dù số key mới chỉ tăng ít. Nó cũng không phải AOF/RDB hay bản backup có thể dùng để khôi phục node đã mất dữ liệu tùy ý.

## 9. Ước lượng kích thước backlog theo lưu lượng và thời gian gián đoạn

Một công thức sơ bộ:

\[
\text{backlog tối thiểu}
\approx
\text{tốc độ sinh replication stream}
\times \text{thời gian muốn chịu đứt kết nối}
\]

Giả sử dữ liệu giám sát cho thấy primary phát sinh trung bình **2 MiB/giây** replication stream và muốn replica có cơ hội bắt kịp sau khi link gián đoạn **30 giây**:

\[
2\ \text{MiB/s} \times 30\ \text{s} = 60\ \text{MiB}
\]

Nếu chỉ cấu hình backlog 16 MiB, lịch sử có thể bị ghi đè sau khoảng 8 giây ở tốc độ đó. Bật backlog 64 MiB có thể **vừa đủ theo trung bình** nhưng thiếu dự phòng cho traffic spike, tăng trưởng dữ liệu hoặc thời gian reconnect. Một thiết kế thực tế có thể chọn lớn hơn sau khi đo các burst và bộ nhớ sẵn có.

| Tình huống | Khả năng |
| --- | --- |
| Link đứt 5 giây, write stream thấp | Backlog có thể còn đủ để partial resync |
| Link đứt 1 phút, write stream rất lớn | Backlog có thể đã mất byte cần thiết |
| Replica đứt quá lâu và backlog bị deallocate | Có thể phải full sync |
| Primary mới sau failover với lịch sử khác | Cần xét replid cũ/mới và khả năng tiếp tục |

Chỉnh trong môi trường được phép:

```redis
CONFIG GET repl-backlog-size
CONFIG SET repl-backlog-size 67108864
CONFIG GET repl-backlog-size
```

`67108864` byte bằng **64 MiB**. **Không chạy `CONFIG SET` trên production chỉ vì một bài lab**: tăng backlog tốn RAM, thay đổi runtime có thể không tồn tại sau restart và phải xem chính sách cấu hình của hệ thống được quản lý.

## 10. Độ trễ nhân bản: network, CPU, I/O hay chính sách?

Replication lag có nhiều nguyên nhân, cần phân biệt theo dấu hiệu:

| Hiện tượng | Khả năng cần điều tra | Bước xác minh |
| --- | --- | --- |
| `master_link_status:down` | Mạng, DNS, firewall, auth, upstream down | Log Redis, kết nối tới upstream |
| Link up nhưng offset gap tăng liên tục | Replica không theo kịp tốc độ stream | CPU, network throughput, event loop, output buffer |
| `lag` trên primary tăng | ACK đến chậm hoặc liên kết có vấn đề | So sánh ACK và offset qua nhiều thời điểm |
| Replica `master_sync_in_progress:1` kéo dài | Full sync lớn/chậm, RDB hoặc tải dữ liệu khó khăn | `INFO persistence`, disk/network/RAM |
| `sync_full` tăng nhiều | Full resync lặp lại | Backlog, reconnect, replication ID, log |
| Replica thường xuyên reconnect | Link bất ổn, timeout, auth, resource | Log cả hai node và `master_last_io_seconds_ago` |
| Đọc từ replica thấy giá trị cũ dù gap nhỏ | Request đến replica khác hoặc replica chậm; read routing | Gắn node ID, kiểm tra phiên bản key tại đúng node |
| Throughput ghi tăng đột biến | Backlog quay nhanh, replica dễ hụt | Đo bytes/s, disk/network và backlog |

Một replica có thể **nhận stream nhanh nhưng áp dụng chậm** nếu bị nghẽn xử lý; vì vậy, nếu phiên bản cho cả read offset và applied offset, hãy so sánh hai chỉ số. Một khoảng cách lớn giữa hai mốc là tín hiệu cần điều tra, không chỉ dựa vào `master_link_status`.

### Không chuyển mọi số đo thành “lag seconds”

Độ lệch 10 MiB **không** chuyển được thành 10 giây nếu không biết tốc độ phát sinh và tốc độ bắt kịp. Phép chia gap/bytes-per-second chỉ là **ước lượng dưới giả định tốc độ ổn định**; workload tăng đột biến có thể làm nó sai.

## 11. INFO stats: full sync, partial sync và lỗi resync

Các counter thống kê hữu ích trên Redis tùy phiên bản:

```redis
INFO stats
INFO replication
INFO persistence
```

Một số trường trong `INFO stats`:

| Trường | Ý nghĩa |
| --- | --- |
| `sync_full` | Số lần đồng bộ toàn bộ được ghi nhận |
| `sync_partial_ok` | Số lần partial resync thành công |
| `sync_partial_err` | Số lần partial resync không thể thực hiện hoặc thất bại |
| `total_net_input_bytes` / `total_net_output_bytes` | Lưu lượng mạng tổng; **không** chỉ riêng replication |

Các counter trên cần xem **chênh lệch theo thời gian**, không chỉ giá trị tuyệt đối kể từ lúc tiến trình khởi động. Nếu `sync_full` liên tục tăng sau mỗi lần packet loss ngắn, kiểm tra backlog quá nhỏ, replica restart, timeout hoặc không tương thích lịch sử replication.

### Ví dụ diễn giải

```text
10:00 sync_full = 1, sync_partial_ok = 2
10:15 sync_full = 1, sync_partial_ok = 5

Trong khoảng 15 phút có thêm 3 lần partial resync;
không có thêm full resync. Điều này tự nó không chứng minh
hệ thống hoàn toàn khỏe: tại sao replica lại reconnect 3 lần?
```

Nếu metric xuất hiện trên primary và replica, cần xác định **node nào ghi nhận counter gì** theo bản Redis thực tế. Khi failover hoặc restart, counter có thể reset; không tính “tần suất âm” bằng cách lấy hiệu hai chu kỳ qua sự kiện đổi node.

## 12. WAIT: chờ replica ACK, nhưng không thành commit đồng bộ

Redis có lệnh `WAIT` để client yêu cầu chờ một số replica xác nhận đã xử lý luồng replication tới offset của **những lệnh ghi trước đó trên cùng connection**.

```redis
SET lab:repl:critical "v1"
WAIT 1 2000
```

Khi hai lệnh được gửi **trên cùng connection tới primary**, `WAIT 1 2000` yêu cầu tối thiểu **1 replica**, chờ tối đa **2.000 ms**. Phản hồi số nguyên biểu thị **số replica thực tế đạt điều kiện**, ví dụ `1`, hoặc `0` nếu chưa có đủ trước khi trả về.

**Ba giới hạn cần nhớ:**

1. `WAIT` không bảo đảm replica đã **fsync** dữ liệu xuống đĩa.
2. `WAIT` không thay Redis thành hệ thống đồng thuận mạnh hay giao dịch phân tán; vẫn có các kịch bản failover/mất dữ liệu.
3. `WAIT` có ràng buộc **connection**. Không gửi `SET` bằng connection A rồi gọi `WAIT` qua connection B từ pool và cho rằng đang chờ đúng thao tác.

### WAITAOF và fsync là cấp độ khác

Trên Redis hỗ trợ `WAITAOF` (từ Redis 7.2) và cấu hình persistence phù hợp, client có thể chờ một số local/replica fsync AOF:

```redis
WAITAOF 1 0 2000
```

Đây là ví dụ cú pháp: yêu cầu **1 local**, **0 replica**, timeout **2.000 ms**. Cần kiểm tra giá trị trả về và tính năng server; lệnh không thay thế backup hay bảo đảm chống mọi lỗi thiết bị.

**Không dùng ví dụ `WAITAOF` trực tiếp trên lab có `appendonly no`** và mong được bảo đảm fsync: lab nhân bản bên dưới cố ý tắt AOF để tách chủ đề replication khỏi persistence.

## 13. min-replicas-to-write: giới hạn nhận ghi theo độ sẵn sàng replica

Primary có thể được cấu hình để **từ chối một số lệnh ghi** khi không có đủ replica được xem là “đang cập nhật” theo ngưỡng:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Ý tưởng của cấu hình minh họa: muốn có ít nhất một replica đang phản hồi ACK đủ gần (ví dụ ngưỡng 10 giây). Khi không đạt điều kiện, primary có thể từ chối ghi với lỗi như `NOREPLICAS`.

| Tùy chọn | Mục đích | Không bảo đảm |
| --- | --- | --- |
| `min-replicas-to-write` | Số replica tối thiểu được xem là khả dụng để cho phép ghi | Replica đã nhận chính lệnh đang được xác nhận |
| `min-replicas-max-lag` | Ngưỡng tuổi ACK để xem replica có theo kịp | Replication offset gap luôn bằng 0 |

**Đây là kiểm soát giảm rủi ro**, không phải synchronous replication. Replica có ACK mới gần đây chưa chắc đã nhận lệnh của Java vừa được primary xác nhận.

Nếu cấu hình quá nghiêm, một sự cố mạng nhẹ có thể làm primary từ chối ghi dù Redis vẫn đang chạy. Khi triển khai cần đánh đổi **availability và nguy cơ mất dữ liệu**, xem yêu cầu nghiệp vụ, quyền cấu hình và kế hoạch vận hành.

## 14. Đọc từ replica: stale read và read-after-write

Ví dụ API Java vừa cập nhật trạng thái:

```text
Java -> primary: SET course:42:status completed
Primary -> Java: OK
Java -> replica: GET course:42:status
Replica -> Java: "in-progress" (còn cũ)
```

Đây là hành vi có thể xảy ra với replication bất đồng bộ, **không nhất thiết là lỗi Redis**. Nếu màn hình yêu cầu **read-your-writes**, một thiết kế đọc từ replica tùy ý có thể không đáp ứng.

### Lựa chọn theo yêu cầu nghiệp vụ

| Nhu cầu | Hướng thiết kế phù hợp |
| --- | --- |
| Dashboard thống kê chấp nhận lệch ngắn | Có thể đọc replica và công bố độ mới |
| Tra cứu catalog không nhạy cảm | Có thể đọc replica khi link/offset gap trong ngưỡng |
| Hiển thị trạng thái ngay sau người dùng vừa ghi | Đọc primary trong một cửa sổ, hoặc dùng version/watermark phù hợp |
| Quyết định số chỗ còn lại trước khi đăng ký | Không dựa trên replica stale; dùng nguồn/operation nguyên tử |
| Phân quyền, thu hồi token, giá thanh toán | Thận trọng; chọn đường đọc đáp ứng yêu cầu consistency |
| Báo cáo có yêu cầu snapshot đồng nhất | Replication offsets không tự tạo snapshot xuyên nhiều node |

**`WAIT 1` không đồng nghĩa request GET tiếp theo trên replica bất kỳ chắc chắn thấy ghi trước đó.** Nếu có nhiều replica, WAIT có thể hoàn thành vì replica A, trong khi Java đọc replica B vẫn chậm. Nếu failover hoặc thay đổi routing, bảo đảm phải được đánh giá lại.

### Cấu hình phục vụ stale data

Replica có các tùy chọn như `replica-read-only` và `replica-serve-stale-data`. Chúng ảnh hưởng đến loại lệnh có thể phục vụ khi link với primary bị ngắt hoặc chưa sync xong.

```redis
CONFIG GET replica-read-only
CONFIG GET replica-serve-stale-data
```

Đừng nhầm `replica-read-only yes` với “đảm bảo dữ liệu đọc mới”. Nó chỉ hạn chế đường ghi trên replica, không làm stream nhân bản đồng bộ tức thời.

## 15. Redis Sentinel, Cluster và việc đổi primary

Trong mô hình Sentinel hay Redis Cluster, sự cố có thể làm một replica được chọn làm primary mới. Từ đó:

- Role thay đổi từ replica sang primary.
- Replication ID và lịch sử offset có thể chuyển sang thế hệ mới; Redis giữ thông tin ID thứ hai trong những tình huống phù hợp để hỗ trợ partial resync.
- Các replica còn lại cần theo primary mới.
- Java client có thể đổi endpoint sau failover; những chỉ số lấy ở node cũ không còn là số liệu primary hiện hành.

**Không so sánh offset của primary cũ và primary mới như cùng một thước đo không đổi** sau sự kiện failover nếu chưa kiểm tra replid/lineage.

### Sentinel không tự loại bỏ dữ liệu cũ

Sentinel giúp giám sát, phát hiện và điều phối failover trong các mô hình thích hợp, nhưng replication Redis vẫn là bất đồng bộ. Một primary đã xác nhận ghi mà replica chưa nhận vẫn có nguy cơ mất ghi khi failover.

### Redis Cluster

Cluster có nhiều primary cho các hash slot khác nhau; mỗi primary có dòng nhân bản và tập replica của **chính nó**. Không tồn tại một `master_repl_offset` duy nhất cho toàn cluster. Khi giám sát phải gắn nhãn **cluster, shard, node, role, replication ID** và theo dõi từng cặp primary–replica.

Nếu ứng dụng dùng Java client Cluster, tránh pin cứng một địa chỉ replica cũ sau khi topology thay đổi. Đánh giá rõ chính sách đọc từ primary/replica của client và xử lý redirect/failover.

## 16. Java: đo trạng thái và quyết định đường đọc

Với Jedis trên một endpoint Redis cụ thể, có thể lấy `INFO replication`:

```java
import redis.clients.jedis.Jedis;

public class ReplicationInfoDemo {
    public static void main(String[] args) {
        // Redis đã được cấu hình auth/TLS/port phù hợp trong thực tế.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String info = jedis.info("replication");
            System.out.println(info);
        }
    }
}
```

Đoạn trên chỉ minh họa **đọc text INFO từ endpoint** trên localhost; không tự suy được primary/replica khác trên cluster nếu chỉ gọi một node. Với phiên bản Jedis cụ thể, kiểm tra dependency, cấu hình TLS/auth và cách client quản lý connection/pool.

### Không parse lag bằng cách tìm substring tùy tiện

Một hệ thống monitoring đúng nên:

1. Tách mỗi dòng `INFO replication` thành **key–value** an toàn.
2. Đọc `role` trước khi diễn giải tên trường.
3. Trên primary, parse từng bản ghi `slaveN` thành `ip`/`port`/`state`/`offset`/`lag`.
4. Trên replica, đọc `master_host`, `master_link_status`, `master_sync_in_progress` và các trường offset có mặt.
5. Giữ nhãn node/role/replid và thời điểm đo; **không nhập chung offset khác generation**.
6. Không giả định INFO luôn có mọi field trên mọi Redis version.
7. Xây metric theo thời gian và cảnh báo trên nhiều mẫu, không kích hoạt trên một lần gap nhỏ thoáng qua.

### Pseudocode chọn đường đọc

```java
// Pseudocode thiết kế, không phải mã Java biên dịch nguyên xi.
ReadTarget chooseReadTarget(Operation op, ReplicationHealth health) {
    if (op.requiresImmediateConsistency()) {
        return PRIMARY;
    }
    if (!health.linkUp()
        || health.fullSyncInProgress()
        || health.offsetGapBytes() > configuredMaxGapBytes()
        || health.ackAgeSeconds() > configuredMaxAckAge()) {
        return PRIMARY; // nếu primary khỏe và nghiệp vụ cho phép fallback
    }
    return REPLICA;
}
```

Các lớp và phương thức trong pseudocode chỉ là **ý tưởng**. Không dùng ngưỡng offset gap tĩnh cho mọi traffic; ngưỡng tốt cần xét tốc độ stream và khả năng stale của dữ liệu. **Fallback sang primary** cũng phải có capacity/timeout, nếu không toàn bộ traffic đọc có thể dồn vào primary khi replica gặp sự cố.

## 17. Giám sát: gộp nhiều tín hiệu thay vì nhìn một con số

Một dashboard vận hành replication nên chứa:

| Metric | Nguồn | Điều cần tìm |
| --- | --- | --- |
| Role hiện tại | `INFO replication`/`ROLE` | Primary/replica có đổi ngoài kế hoạch? |
| Link status | Replica `master_link_status` | Link up/down theo thời gian |
| Replica ACK age | Primary `slaveN.lag` | ACK trễ kéo dài |
| Primary stream offset | `master_repl_offset` | Tốc độ phát sinh stream |
| Replica progress | `slaveN.offset` / replica offset | Độ lệch và xu hướng bắt kịp |
| Replication ID | `master_replid` và lineage | Có đổi thế hệ sau failover? |
| Backlog size/histlen | `INFO replication` | Lịch sử còn đủ cho sự cố dự kiến không |
| Full/partial resync | `INFO stats` | Reconnect có chuyển thành full sync thường xuyên? |
| Sync in progress | Replica `master_sync_in_progress` | Đồng bộ kéo dài bất thường |
| Network bytes/s | `INFO stats` + OS | Băng thông và nghẽn |
| CPU, memory, I/O | `INFO` + hệ điều hành | Replica theo kịp khả năng xử lý không |
| Freshness nghiệp vụ | Timestamp/version trong dữ liệu ứng dụng | Người dùng có đang thấy bản cũ không |

### Ví dụ một chính sách cảnh báo có điều kiện

Không có một ngưỡng chuẩn duy nhất cho mọi Redis. Một thiết kế tham khảo:

- **Critical** nếu `master_link_status:down` liên tục nhiều chu kỳ đo hoặc replica không thể sync.
- **Warning** nếu offset gap tăng liên tục qua nhiều mẫu **và** không có dấu hiệu bắt kịp.
- **Warning** nếu ACK age vượt ngưỡng theo yêu cầu vận hành, không chỉ một spike ngắn.
- **Warning** nếu `sync_full` tăng liên tiếp, đặc biệt khi dataset lớn.
- **Critical** nếu bộ lọc đọc chấp nhận replica stale trong khi nghiệp vụ đòi hỏi consistency mạnh.

Phải phân biệt trường hợp monitoring **mất khả năng thu thập số liệu** với trường hợp offset thực sự bằng 0. Nếu không đọc được node, giá trị nên biểu thị **unknown/missing**, không điền số 0.

### Mẹo xử lý sampling

Giả sử bạn đọc:

```text
t0: primary offset 1,000,000; replica ACK offset 999,900
t1: primary offset 1,500,000; replica ACK offset 1,450,000
t2: primary offset 2,000,000; replica ACK offset 1,999,900
```

Gap lần lượt là **100**, **50.000**, **100 byte**. Chỉ mẫu `t1` lớn không đủ kết luận replica bị kẹt lâu; đến `t2` nó đã bắt kịp. Cảnh báo nên dựa trên xu hướng và thời gian, không phải một số đo tức thời.

## 18. Bài lab Docker: primary, replica và offset

Thực hành trên **hai Redis container riêng**, không dùng Redis production. Các lệnh bên dưới chỉ là **hướng dẫn**, không phải kết quả đã được thực thi khi soạn bài. Docker network tách biệt giúp container tìm nhau theo tên. Ví dụ dùng Redis 7.4; pin image digest khi cần tái hiện chính xác.

### Bước A — Tạo hai node Redis có replication

Trên terminal host có Docker:

```bash
docker pull redis:7.4
docker network create redis-repl-net-lab
docker run --name redis-repl-primary-lab --rm --network redis-repl-net-lab -d redis:7.4 redis-server --save "" --appendonly no
docker run --name redis-repl-replica-lab --rm --network redis-repl-net-lab -d redis:7.4 redis-server --replicaof redis-repl-primary-lab 6379 --replica-read-only yes --save "" --appendonly no
docker exec redis-repl-primary-lab redis-cli PING
docker exec redis-repl-replica-lab redis-cli PING
```

Hai container không publish Redis port ra host. `--appendonly no --save ""` chủ động **tắt persistence trong lab này** để tập trung vào replication; không sao chép cấu hình này vào môi trường lưu dữ liệu quan trọng. Nếu đã có network/container trùng tên, xác minh nguồn sở hữu trước khi thao tác.

### Bước B — Xác minh role và link

```bash
docker exec redis-repl-primary-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli INFO replication
docker exec redis-repl-primary-lab redis-cli ROLE
docker exec redis-repl-replica-lab redis-cli ROLE
```

Kết quả dự kiến sau khi sync ổn định:

- Primary có `role:master`, `connected_slaves` ít nhất 1.
- Replica có `role:slave`, `master_host:redis-repl-primary-lab`, `master_link_status:up` và `master_sync_in_progress:0`.
- Offset không có **giá trị cố định**: heartbeat, handshake và replication stream có thể làm nó tăng.

Nếu vừa khởi tạo, replica có thể vẫn đang đồng bộ. Hãy đọc lại `INFO replication` sau khi trạng thái thay đổi; đừng kiểm tra “offset phải bằng 0/100” vì kết quả phụ thuộc thời điểm.

### Bước C — Ghi vào primary rồi đọc ở replica

```bash
docker exec redis-repl-primary-lab redis-cli SET lab:repl:course:42 "Redis"
docker exec redis-repl-primary-lab redis-cli INCR lab:repl:views
docker exec redis-repl-primary-lab redis-cli HSET lab:repl:course:42:stats enrolled 7 completed 3
docker exec redis-repl-replica-lab redis-cli GET lab:repl:course:42
docker exec redis-repl-replica-lab redis-cli GET lab:repl:views
docker exec redis-repl-primary-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli INFO replication
```

Kết quả cuối khi replica đã bắt kịp: `GET ...course:42` trả `"Redis"`; `GET ...views` trả `"1"` và Hash chứa hai field. **Một GET ngay lập tức có thể thấy giá trị cũ/nil** nếu stream chưa đến; nếu vậy kiểm tra link, offset và đọc lại có giới hạn.

### Bước D — Đo offset gap và ACK age

Đọc từ primary:

```bash
docker exec redis-repl-primary-lab redis-cli INFO replication
```

Tìm các trường:

```text
master_repl_offset:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
repl_backlog_size:...
repl_backlog_histlen:...
```

Tính gap xấp xỉ bằng `master_repl_offset - offset` ở dòng `slave0`. Chỉ so sánh khi đang cùng replication ID/role và trạng thái online. Nếu `lag=0`, giải thích nó biểu diễn tuổi ACK gần nhất, **không phải 0 ms độ cũ dữ liệu**.

### Bước E — Thử WAIT trên đúng một connection

Mở **một phiên CLI tương tác tới primary**, không chạy từng lệnh qua những tiến trình `docker exec ... redis-cli` riêng vì `WAIT` quan tâm lệnh ghi trước đó trên cùng connection:

```bash
docker exec -it redis-repl-primary-lab redis-cli
```

Trong phiên vừa mở:

```redis
SET lab:repl:wait-check "v1"
WAIT 1 2000
GET lab:repl:wait-check
```

Khi replica đã online và theo kịp, `WAIT` thường trả **1**; nếu hết thời hạn mà chưa có replica đạt điều kiện, nó có thể trả **0**. Lệnh này **không** xác nhận AOF fsync (lab đang tắt AOF). Rời CLI bằng `exit`.

### Bước F — Quan sát đứt kết nối và tự nối lại (tùy chọn, CHỈ LAB)

**Chỉ làm trên hai container và Docker network của lab này**. Để quan sát cơ chế catch-up, tạm tách replica khỏi network của lab:

```bash
docker network disconnect redis-repl-net-lab redis-repl-replica-lab
docker exec redis-repl-primary-lab redis-cli SET lab:repl:course:42 "Redis updated while disconnected"
docker exec redis-repl-replica-lab redis-cli INFO replication
docker network connect redis-repl-net-lab redis-repl-replica-lab
```

Khi mất đường mạng, replica có thể báo `master_link_status:down` (có thể mất thời gian timeout mới phản ánh đầy đủ). Lệnh ghi vào primary vẫn có thể thành công vì mặc định lab **chưa cấu hình** `min-replicas-to-write`. Sau khi reconnect, replica sẽ thử đồng bộ lại qua PSYNC.

Kiểm tra:

```bash
docker exec redis-repl-primary-lab redis-cli INFO stats
docker exec redis-repl-primary-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli GET lab:repl:course:42
```

Kết quả cuối mong muốn khi replica đã bắt kịp là `"Redis updated while disconnected"`. **Không cam kết partial hay full sync cố định**: kết quả phụ thuộc thời gian link down, kích thước backlog, lưu lượng ghi và replication ID. Để quan sát, xem `sync_partial_ok`/`sync_full` và log nếu cần trong môi trường lab.

### Bước G — Dọn đúng phạm vi lab

```bash
docker exec redis-repl-primary-lab redis-cli UNLINK lab:repl:course:42 lab:repl:views lab:repl:course:42:stats lab:repl:wait-check
docker stop redis-repl-replica-lab
docker stop redis-repl-primary-lab
docker network rm redis-repl-net-lab
```

`UNLINK` chỉ gỡ key được chỉ định. Vì hai Redis container chạy `--rm` và không gắn volume, dữ liệu lab cũng sẽ biến mất khi dừng. **Không dùng `FLUSHDB`/`FLUSHALL`**, không xóa network/container khi không chắc chúng do chính bạn tạo.

## 19. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra/khắc phục |
| --- | --- | --- |
| Replica có `role:slave` nhưng không có dữ liệu | Đang full sync, link down hoặc chưa áp dụng stream | `master_sync_in_progress`, `master_link_status`, offset |
| Primary `connected_slaves:0` | Chưa có replica kết nối, sai upstream/auth/network | `INFO replication` hai phía, Redis log |
| `lag=0` nhưng GET trả giá trị cũ | ACK gần đây nhưng stream mới chưa tới, đọc replica khác hoặc client cache stale | Kiểm tra offset, node đích và dữ liệu nghiệp vụ |
| Offset gap tăng liên tục | Replica chậm CPU/network hoặc write rate quá cao | Đo CPU, I/O, network, offset qua nhiều mẫu |
| `lag` tăng, link down | Replica không ACK được | Kiểm tra link, timeout, DNS/firewall, upstream |
| Full sync lặp lại nhiều lần | Backlog quá nhỏ, mất link lâu, lịch sử replid thay đổi | `sync_full`, `sync_partial_err`, backlog |
| Partial resync không thực hiện được | Byte cần thiết đã bị ghi đè hoặc replid không phù hợp | Offset, replid, `repl_backlog_first_byte_offset` |
| Độ lệch offset âm khi tính bằng script | Lấy mẫu không đồng thời hoặc nhầm lineage/field | Gắn timestamp/role/replid, không coi gap âm là thành công |
| Sau failover dashboard báo gap cực lớn | So sánh offset khác lịch sử | Reset metric/so sánh theo replid mới |
| `WAIT 1` trả 0 | Replica không ACK kịp/không online | Kiểm tra connection và trạng thái replica |
| `WAIT 1` trả 1 mà failover vẫn mất ghi | WAIT không bảo đảm fsync hay consensus | Persistence, failover và idempotency |
| Primary từ chối ghi với `NOREPLICAS` | Chính sách min-replicas không thỏa | Kiểm tra ACK age, link, yêu cầu availability |
| Client Java thỉnh thoảng đọc stale | Load balancing tới replica còn trễ | Ràng buộc đường đọc và freshness |
| Replica mất kết nối nhưng vẫn trả dữ liệu | Cấu hình serve-stale-data cho phép | Xem `replica-serve-stale-data`, contract API |
| Offset bằng nhau nhưng dữ liệu không đúng kỳ vọng | Sai key, TTL, route, cache ứng dụng hoặc đối chiếu sai thời điểm | Kiểm tra key cụ thể, timestamp/version nghiệp vụ |

### Checklist trước khi đưa vào production

1. Định nghĩa **mức stale cho phép** đối với từng loại key và API.
2. Quan sát **cả primary và replica**, có nhãn role, node, replid và timestamp.
3. Phân biệt **ACK age** (giây) với **offset gap** (byte).
4. Theo dõi link status, full sync, partial sync, reconnect và backlog.
5. Chọn `repl-backlog-size` dựa vào write stream bytes/s, thời gian đứt kết nối dự kiến và biên độ burst.
6. Không so sánh offset qua hai thế hệ primary mà không kiểm tra replication ID.
7. Nếu dùng `WAIT`, gọi sau lệnh ghi **cùng connection**, kiểm tra giá trị số replica thực tế.
8. Không xem `WAIT` là `WAITAOF`, backup hay transaction nhiều node.
9. Đánh giá `min-replicas-to-write` theo cả RPO và yêu cầu availability.
10. Không dùng replica stale để quyết định tồn kho, thanh toán hoặc quyền truy cập.
11. Kiểm thử Java client sau failover, Sentinel/Cluster redirect và thay đổi đường đọc.
12. Có backup/persistence/idempotency và runbook đối soát sau mất dữ liệu.

## 20. Câu hỏi tự kiểm tra

1. Redis replication mặc định đồng bộ hay bất đồng bộ? `SET` trả `OK` đã nói gì về replica?
2. Replication offset đo số lệnh, số key, mili giây hay vị trí byte trong stream?
3. Vì sao so sánh hai offset bằng nhau từ hai replication ID khác nhau có thể vô nghĩa?
4. Trong `INFO replication` của primary, `slave0:...offset=...` khác `master_repl_offset` như thế nào?
5. `slave0:...lag=0` có đảm bảo Java đọc được ghi mới nhất trên replica không? Vì sao?
6. `master_last_io_seconds_ago` trên replica có giống offset gap không?
7. Khi replica reconnect, điều kiện nào giúp PSYNC thực hiện partial resync thay vì full sync?
8. `repl_backlog_size` chứa key/value snapshot hay những byte replication stream gần đây?
9. Với 2 MiB/s replication stream và 30 giây gián đoạn, backlog 16 MiB có vẻ đủ không? Vì sao cần dự phòng burst?
10. `sync_full` và `sync_partial_ok` giúp phát hiện vấn đề vận hành nào?
11. `WAIT 1 2000` trả 1 có bảo đảm replica đã fsync hay primary không thể mất dữ liệu khi failover không?
12. Vì sao `WAIT` trên connection B không tự chờ lệnh ghi vừa gửi từ connection A?
13. `min-replicas-to-write` có khiến primary hoàn toàn đồng bộ với replica không? Rủi ro availability là gì?
14. Khi replica `master_link_status:down`, có thể vẫn phục vụ GET không? Phụ thuộc cấu hình gì?
15. Redis Cluster có một replication offset chung toàn cluster không? Làm sao gắn metric theo shard?
16. Sau failover, cần kiểm tra những gì trước khi tiếp tục so sánh offset?
17. Nếu API đăng ký khóa học phải giảm số chỗ một cách chính xác, có nên dựa vào số chỗ đọc từ replica không?
18. Trong lab, vì sao phải gọi `SET` và `WAIT` trên **cùng một phiên CLI**?

**Ghi nhớ:** Redis replica theo dõi tiến độ bằng **replication ID và byte offset**. `master_repl_offset` là vị trí stream primary; offset của replica/ACK cho thấy tiến độ phía replica. **Offset gap** là khoảng cách theo byte, còn trường **`lag`** trong danh sách replica trên primary chủ yếu phản ánh **tuổi ACK theo giây** — không phải thời gian dữ liệu cũ được đảm bảo. `INFO replication` và `ROLE` cho biết role, link, tiến độ và backlog; `INFO stats` giúp theo dõi full/partial sync. PSYNC có thể nối tiếp từ backlog nếu lịch sử và byte cần thiết còn phù hợp; nếu không, có thể phải full resync. `WAIT` cải thiện mức quan sát ACK nhưng không bảo đảm fsync hay consistency mạnh. Khi thiết kế Java, phải xác định rõ **mức stale chấp nhận**, đường đọc và phương án failover/backup/đối soát.

### Tài liệu tham khảo chính thức

- [Redis replication — cơ chế replica, PSYNC và replication ID](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [INFO — replication, stats và persistence](https://redis.io/docs/latest/commands/info/).
- [ROLE — vai trò và trạng thái replication](https://redis.io/docs/latest/commands/role/).
- [WAIT — chờ acknowledgement của replica](https://redis.io/docs/latest/commands/wait/).
- [WAITAOF — chờ AOF sync khi phiên bản hỗ trợ](https://redis.io/docs/latest/commands/waitaof/).
- [Redis Sentinel — điều phối failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis Cluster specification — shard, replica, failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
