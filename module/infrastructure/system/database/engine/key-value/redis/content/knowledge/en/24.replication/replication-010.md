# Dung lượng mạng, đầu ra máy khách và đồng bộ tập dữ liệu lớn trong Redis

Redis replication giúp duy trì một hoặc nhiều **replica** nhận dữ liệu từ **primary** để mở rộng đọc, tăng khả năng sẵn sàng và hỗ trợ failover. Nhưng khi dataset có hàng chục hoặc hàng trăm GiB, quá trình đồng bộ không còn là chuyện chỉ đặt REPLICAOF rồi đợi: **dung lượng mạng, tốc độ ghi mới, replication backlog, bộ đệm đầu ra, fork/COW, tải RDB và giới hạn của máy chủ** cùng quyết định hệ thống có thể đồng bộ ổn định hay không.

Một replica chậm có thể khiến primary giữ dữ liệu chờ gửi trong bộ nhớ. Nếu vượt giới hạn output buffer, Redis có thể đóng kết nối replica; nếu backlog không đủ để đồng bộ phần thiếu, replica lại phải **full synchronization** từ đầu. Trên dataset lớn, chu kỳ **full sync → chậm → disconnect → full sync** có thể bào mòn bandwidth, CPU, RAM và disk, thậm chí làm xấu latency của các request Java vốn không liên quan trực tiếp tới replica.

Bài thuộc chương **Nhân bản** của module Redis, gắn với thiết kế khóa và dữ liệu, TTL, lưu bền RDB/AOF, Redis Cluster/Sentinel, Java client và quan sát hiệu năng. Trọng tâm là cách **tính dung lượng, kiểm tra các loại buffer và thiết kế runbook an toàn**, thay vì chỉ thay một tham số cấu hình khi replication gặp lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **full resynchronization** với **partial resynchronization** qua PSYNC.
2. Giải thích vai trò của **replication ID, byte offset và replication backlog**.
3. Tính sơ bộ **thời gian truyền RDB** và **dung lượng writes mới phát sinh trong lúc full sync**.
4. Phân biệt **replication backlog** với **output buffer của kết nối replica**.
5. Đọc cấu hình **client-output-buffer-limit replica** với hard và soft limit.
6. Phân tích vì sao replica đọc mạng chậm có thể bị disconnect và lặp lại full sync.
7. Mô tả **disk-backed** và **diskless replication**, chi phí fork/COW và load RDB.
8. Đọc **INFO replication**, **INFO stats**, **INFO memory**, **CLIENT LIST TYPE REPLICA**.
9. Xác định các chỉ số network, disk, CPU, RAM, lag và số lần full/partial sync.
10. Dự toán replication cho nhiều replica, nhiều AZ hoặc Redis Cluster.
11. Nhận diện giới hạn về tính nhất quán, durability và ứng dụng Java khi đọc replica.
12. Xây lab, bài tập capacity và runbook khi replica lớn bị kẹt trong vòng đồng bộ lại.

## 2. Mô hình primary–replica và dòng dữ liệu

~~~mermaid
flowchart LR
    A["Java writers"] --> P["Redis primary"]
    P -->|"Replication stream"| R1["Replica A"]
    P -->|"Replication stream"| R2["Replica B"]
    R1 --> RA["Java read traffic"]
    R2 --> RB["Java read traffic"]
~~~

Trong trạng thái ổn định, primary xử lý ghi từ client và truyền **replication stream** chứa những thao tác cần thiết để replica tái tạo cùng dataset. Replica định kỳ báo tiến độ đã nhận/xử lý bằng replication offset. Redis replication cơ bản là **bất đồng bộ**: primary không chờ mỗi write đều được replica ghi bền mới trả reply cho client.

### 2.1. Ba cơ chế cần phân biệt

| Cơ chế | Khi xảy ra | Nội dung truyền chủ yếu |
| --- | --- | --- |
| **Steady-state replication** | Replica đang kết nối và theo kịp | Dòng thay đổi mới |
| **Partial resynchronization** | Replica reconnect, lịch sử và backlog còn đủ | Phần replication stream bị lỡ |
| **Full resynchronization** | Replica mới hoặc không thể partial sync | Toàn bộ snapshot RDB và những thay đổi tiếp theo |

Full sync cần nhiều tài nguyên hơn vì phải cung cấp **dataset đầy đủ**, không chỉ những writes gần đây.

### 2.2. Replica không phải bản sao được cập nhật đồng thời tuyệt đối

Replica có thể **lag** sau primary. Một ứng dụng gửi SET lên primary rồi GET ngay ở replica có thể đọc giá trị cũ nếu không có cơ chế read-your-writes hoặc kiểm tra độ trễ phù hợp.

Replication cũng không thay thế AOF/RDB backup; một lần xóa nhầm dữ liệu trên primary có thể được replicate tới replicas.

## 3. PSYNC, replication ID và offset

Redis dùng **PSYNC** để thương lượng khả năng đồng bộ một phần. Mỗi lịch sử replication được nhận diện bởi **replication ID**; vị trí trong stream được nhận diện bởi **byte offset**.

~~~text
Replication ID: history-AAA (minh họa)
Primary offset:  2,000,000,000 bytes
Replica offset:  1,985,000,000 bytes

Lag theo byte offset ~ 15,000,000 bytes
~~~

Offset là **byte trong replication stream**, không phải số key, số request hay timestamp. Một HSET với payload lớn có thể làm offset tăng nhiều hơn hàng nghìn INCR nhỏ.

### 3.1. Yêu cầu partial sync

Một replica reconnect có thể yêu cầu phần còn thiếu dựa trên replication ID và offset đã biết.

~~~text
Replica                         Primary
   |------ PSYNC replid offset ---->|
   |<----- chấp nhận partial sync --|
   |<----- phần stream còn thiếu ---|
   |<----- writes mới ------------|
~~~

Nếu primary còn đúng lịch sử và đoạn stream cần thiết, không phải xây lại snapshot của toàn dataset.

### 3.2. Khi nào phải full sync?

Các trường hợp thường gặp:

- Replica mới, không có offset hợp lệ.
- Replica mất kết nối quá lâu, backlog đã ghi đè phần cần replay.
- Replication ID/lịch sử không còn phù hợp.
- Primary restart/failover và không giữ được lịch sử cho partial sync.
- Topology hoặc trạng thái phiên bản không cho phép tiếp tục partial sync.

### 3.3. Replication ID thứ cấp khi failover

Redis có cơ chế dùng replication ID thứ cấp trong những tình huống failover để hỗ trợ tiếp tục partial sync theo lịch sử cũ trong phạm vi hợp lệ. Vì vậy không nên kết luận mọi failover đều buộc replica phải full sync.

Nhưng **ID tương thích vẫn cần phần dữ liệu trong backlog**. Nếu phần thiếu đã bị đẩy ra khỏi buffer, vẫn có thể phải full sync.

## 4. Replication backlog: cửa sổ byte cho reconnect

Replication backlog là **buffer giới hạn dung lượng** trên primary, giữ một phần gần đây của replication stream để phục vụ partial resynchronization.

Hình dung:

~~~text
Primary replication stream:
[đã ghi rất lâu] ... [backlog giữ đoạn gần nhất] -> offset mới nhất
                       ^                     ^
                   first offset          current offset

Replica rớt mạng:
  Nếu đoạn thiếu còn trong backlog -> partial sync.
  Nếu đoạn thiếu đã bị ghi đè     -> full sync.
~~~

Đọc thông tin:

~~~bash
redis-cli INFO replication
redis-cli CONFIG GET repl-backlog-size
redis-cli CONFIG GET repl-backlog-ttl
~~~

Những trường liên quan gồm:

| Trường | Ý nghĩa |
| --- | --- |
| **master_replid** | ID lịch sử replication hiện tại |
| **master_repl_offset** | Offset hiện tại của primary |
| **repl_backlog_active** | Backlog đang hoạt động hay không |
| **repl_backlog_size** | Dung lượng cấu hình của backlog |
| **repl_backlog_first_byte_offset** | Byte offset đầu còn lưu |
| **repl_backlog_histlen** | Độ dài lịch sử hiện có trong backlog |
| **repl-backlog-ttl** | Chính sách thời gian giữ backlog khi không còn replica theo semantics server |

### 4.1. Kích thước backlog không tính theo dataset

Một dataset 100 GiB không bắt buộc cần backlog 100 GiB. Backlog phục vụ **các writes phát sinh trong thời gian replica mất kết nối**, không chứa bản copy toàn bộ dataset.

Nếu ứng dụng viết rất ít, backlog vừa phải có thể đủ cho một downtime tương đối dài. Nếu write rate rất cao, backlog cùng kích thước sẽ chỉ giữ được một cửa sổ rất ngắn.

### 4.2. Ước lượng cửa sổ reconnect

Với kích thước backlog B và tốc độ phát sinh replication stream W (bytes/s):

\[
T_{\mathrm{coverage}}\approx \frac{B}{W}
\]

Giả sử backlog **256 MiB**, stream mới sinh **12 MiB/s**:

\[
256/12\approx 21.3\ \text{giây}
\]

Một replica rớt kết nối **hai phút** gần như không thể dựa vào cửa sổ 21 giây đó để replay đầy đủ, nếu write rate vẫn đều và không có điều kiện đặc biệt khác.

**Đây là mô hình ước lượng**, không phải TTL được Redis cam kết. Tốc độ stream có thể tăng đột biến và backlog là circular buffer có điều kiện lịch sử/ID.

### 4.3. Đặt backlog theo peak chứ không chỉ average

Nếu write rate trung bình 2 MiB/s nhưng peak 20 MiB/s trong giờ cao điểm, backlog 256 MiB có thể giữ hơn hai phút trong thời gian nhẹ tải nhưng chỉ khoảng 12,8 giây khi peak.

Nên dùng **peak hoặc p95/p99 của replication stream generation rate**, thời gian reconnect dự kiến và safety margin.

## 5. Backlog khác output buffer của replica

Đây là phân biệt quan trọng nhất về memory:

| Thành phần | Dùng để | Khi nào quan trọng |
| --- | --- | --- |
| **Replication backlog** | Giữ đoạn lịch sử replication stream cho reconnect/partial sync | Mất liên kết tạm thời |
| **Replica client output buffer** | Giữ dữ liệu pending mà primary chưa gửi kịp tới kết nối replica | Replica đọc chậm, mạng nghẽn |
| **Input/query buffer của client** | Giữ command bytes client gửi tới Redis | Request lớn/chưa xử lý |
| **AOF buffers** | Phục vụ ghi persistence | fsync/rewrite |
| **RDB snapshot/buffer khi full sync** | Chuyển dataset ban đầu | Full synchronization |

Một backlog rất lớn **không bảo đảm** replica đang kết nối chậm sẽ không bị đóng vì output buffer. Ngược lại, tăng output buffer không thể tạo lại lịch sử đã bị backlog ghi đè trong lúc replica disconnected.

### 5.1. Trường hợp backlog đủ nhưng replica vẫn rớt

~~~text
Primary sinh replication stream: 30 MiB/s
Mạng/replica nhận được:          10 MiB/s
Tồn đọng lý thuyết:              20 MiB/s
~~~

Khi tồn đọng tăng liên tục, bộ đệm output/network có thể đầy. Primary phải áp dụng giới hạn và có thể đóng connection replica, dù backlog vẫn còn một phần lịch sử.

### 5.2. Redis 7+ có chia sẻ một phần bộ nhớ

Trong Redis 7+, replication buffers có thể chia sẻ memory với replication backlog, vì vậy các field memory như **mem_clients_slaves** có thể hiện giá trị thấp hoặc 0 khi replica không làm tăng allocation riêng; **mem_total_replication_buffers** giúp nhìn tổng thể hơn.

**Không cộng máy móc mem_clients_slaves + mem_replication_backlog và coi đó luôn là toàn bộ overhead**. Phải đọc đúng metric của phiên bản và hiểu cách chia sẻ memory.

## 6. Output buffer limit cho kết nối replica

Redis quản lý output buffer của các loại client để tránh một client chậm giữ vô hạn dữ liệu chờ gửi trong RAM.

Quan sát cấu hình trên môi trường được phép:

~~~bash
redis-cli CONFIG GET client-output-buffer-limit
redis-cli CLIENT LIST TYPE REPLICA
~~~

Cấu hình minh họa theo cú pháp redis.conf:

~~~conf
client-output-buffer-limit replica 256mb 64mb 60
~~~

Ý nghĩa:

- **replica**: áp dụng cho kết nối replica (một số cấu hình/phiên bản cũ dùng tên slave).
- **256mb**: **hard limit**; vượt ngưỡng thì Redis cố đóng connection sớm.
- **64mb**: **soft limit**.
- **60**: số giây buffer phải **liên tục** vượt soft limit trước khi Redis đóng connection.

Giá trị trong ví dụ cũng là mức thường thấy trong tài liệu Redis, **không được mặc định** là cấu hình của mọi deployment.

### 6.1. Hard và soft limit

| Limit | Cách áp dụng | Ý nghĩa vận hành |
| --- | --- | --- |
| **Hard** | Chạm ngưỡng bị đóng theo cơ chế server | Ngăn một connection giữ quá nhiều memory |
| **Soft** | Buffer vượt ngưỡng liên tục trong khoảng thời gian | Chấp nhận burst ngắn nhưng không chấp nhận tồn đọng kéo dài |

Nếu soft limit bị vượt trong một khoảng ngắn rồi xuống dưới, bộ đếm thời gian soft có thể được reset theo cơ chế Redis.

### 6.2. Output limit không thay cho network capacity

Nếu primary phát stream 30 MiB/s nhưng replica chỉ nhận được 10 MiB/s trong thời gian dài, tăng hard limit từ 256 MiB lên vài GiB **chỉ trì hoãn vấn đề**.

Giải pháp phải xử lý **write rate, băng thông, replica CPU/I/O, congestion và topo mạng**. Buffer chỉ giúp hấp thụ các burst ngắn, không thay thế một đường truyền đủ công suất.

### 6.3. Đừng chỉnh limit trực tiếp trên production để thử

Redis cho phép thay đổi nhiều cấu hình runtime, nhưng việc tăng output buffer có thể làm memory pressure tăng và ảnh hưởng maxmemory/eviction.

Trước khi sửa, cần tính tổng overhead của nhiều replica cùng chậm, capacity headroom, risk OOM và biện pháp rollout/rollback.

## 7. CLIENT LIST: đọc bộ đệm của replica

~~~bash
redis-cli CLIENT LIST TYPE REPLICA
~~~

Một dòng kết quả có thể chứa các field:

~~~text
id=42 addr=10.0.0.12:43852 flags=S
obl=0 oll=10 omem=10485760
cmd=replconf ...
~~~

Đây là **dữ liệu minh họa**, không phải một bản chụp thực tế. Những field cần biết:

| Field | Ý nghĩa |
| --- | --- |
| **flags=S** | Connection được Redis nhận diện là replica |
| **addr** | Địa chỉ/port peer |
| **obl** | Độ dài output buffer chính |
| **oll** | Số node trong output list |
| **omem** | Bộ nhớ dùng cho output buffer theo mô hình phiên bản |
| **tot-mem** | Tổng bộ nhớ client được báo khi hỗ trợ |
| **age/idle** | Tuổi connection và khoảng idle |
| **cmd** | Command gần nhất hoặc loại hoạt động |

Redis có thể bổ sung hoặc đổi fields giữa phiên bản; code monitoring nên parse theo tên, bỏ qua field không biết.

### 7.1. Một ảnh chụp không cho biết tốc độ tăng

Nếu omem=20 MiB, cần đo **nhiều thời điểm** để biết nó đang giảm, tăng hay dao động. Một burst ngắn có thể vô hại; xu hướng tăng kéo dài là dấu hiệu cần can thiệp.

### 7.2. Dùng CLIENT LIST để đối chiếu replica cụ thể

INFO replication trên primary cho biết replica connected, offset và lag. CLIENT LIST bổ sung góc nhìn output buffers. Ghép bằng địa chỉ/connection ID khi khả thi; không lấy total Redis memory tăng rồi mặc định một replica là nguyên nhân.

## 8. INFO replication: quan sát tiến độ và lag

~~~bash
redis-cli INFO replication
redis-cli ROLE
~~~

Trên primary, những field có thể thấy:

~~~text
role:master
connected_slaves:2
master_replid:...
master_repl_offset:2000000000
repl_backlog_active:1
repl_backlog_size:268435456
repl_backlog_histlen:268435456
slave0:ip=10.0.0.12,port=6380,state=online,offset=1985000000,lag=1
slave1:ip=10.0.0.13,port=6381,state=online,offset=1999000000,lag=0
~~~

Các dòng trên là **ví dụ mô phỏng**, và INFO có thể vẫn dùng chuỗi **slave** trong tên field/role vì tương thích ngược.

### 8.1. Byte offset gap

Đối với slave0:

\[
\text{offset gap}=2{,}000{,}000{,}000-1{,}985{,}000{,}000
=15{,}000{,}000\ \text{bytes}
\]

Đây là lượng chênh **byte offset**, không trực tiếp bằng **giây lag**. Muốn ước lượng thời gian, cần tốc độ stream hợp lý và hiểu dữ liệu đã ACK tới đâu.

### 8.2. Lag field không chỉ là byte gap

Trong INFO replica line, lag thường liên quan khoảng thời gian từ ACK/interaction gần nhất theo cơ chế Redis. Không diễn dịch đơn giản rằng **lag=1** có nghĩa replica chậm đúng một giây dữ liệu theo một SLA nhất quán.

Cần quan sát đồng thời offset gap, master_last_io_seconds_ago trên replica, thông lượng, trạng thái link và application read staleness nếu cần.

### 8.3. Replica-side metrics

Trên replica, có thể thấy:

~~~text
role:slave
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_repl_offset:1985000000
~~~

Trong lúc full sync có thể xuất hiện những trường như master_sync_total_bytes, master_sync_read_bytes, master_sync_left_bytes hoặc master_sync_perc. Một số phương pháp diskless khiến total bytes chưa biết chính xác, nên không xây progress bar chỉ dựa trên một field.

## 9. Full synchronization từng bước

Một replica mới kết nối hoặc không đủ điều kiện partial sync phải nhận toàn bộ dataset.

~~~mermaid
flowchart TD
    A["Replica kết nối / PSYNC"] --> B{"Có thể partial?"}
    B -->|Có| C["Truyền stream còn thiếu"]
    B -->|Không| D["Full sync"]
    D --> E["Primary tạo snapshot RDB"]
    E --> F["Chuyển RDB qua mạng"]
    F --> G["Replica nhận và load RDB"]
    G --> H["Áp dụng writes phát sinh trong lúc sync"]
    H --> I["Steady-state replication"]
    C --> I
~~~

### 9.1. Snapshot không phải toàn bộ chi phí

Ngoài bytes của RDB, cần tính:

- Fork latency và copy-on-write trên primary.
- CPU để serialize/compress snapshot.
- Disk I/O nếu dùng disk-backed sync.
- Network bytes gửi tới một hoặc nhiều replicas.
- Replica nhận, lưu và load RDB.
- Phần replication stream mới phát sinh sau mốc snapshot.
- Memory để giữ phần pending trên primary và replica.
- Ảnh hưởng p95/p99 request Java đang đọc/ghi Redis.

### 9.2. Replica có thể ngưng phục vụ đọc trong lúc load

Một số bước sync có thể cho replica tiếp tục phục vụ dữ liệu cũ, tùy cấu hình; tuy nhiên **xóa dataset cũ và load snapshot lớn** vẫn có thể tạo khoảng gián đoạn không nhỏ.

Không định tuyến read traffic vào replica chưa hoàn tất sync và mặc định nó đã trả dữ liệu mới nhất. Cần health/readiness kiểm tra master_link_status, master_sync_in_progress và độ trễ.

### 9.3. Replication không đồng nghĩa backup

Snapshot truyền cho replica phục vụ đồng bộ; replica tiếp tục nhận các cập nhật/xóa từ primary. Không dùng replica như bản backup bất biến cho lỗi người dùng xóa nhầm key. Với dữ liệu quan trọng, vẫn cần RDB/AOF backup ngoài failure domain và restore test.

## 10. Dung lượng mạng cho một lần full sync

Băng thông mạng thực tế là một trong những giới hạn quan trọng nhất khi truyền RDB.

Giả sử:

~~~text
RDB thực tế cần chuyển:       40 GiB
Thông lượng hiệu dụng:        80 MiB/s
Số replica đang full sync:     1
~~~

Đổi đơn vị:

\[
40\text{ GiB}=40\times1024=40960\text{ MiB}
\]

Thời gian chỉ riêng phần truyền snapshot:

\[
T_{\mathrm{transfer}}\approx \frac{40960}{80}
=512\text{ giây}\approx8\text{ phút }32\text{ giây}
\]

**512 giây chưa phải tổng thời gian đồng bộ.** Nó chưa tính tạo snapshot, chờ diskless sync, network/TLS overhead, replica load dataset, replay writes mới, scheduling và failover.

### 10.1. Đừng dùng used_memory làm RDB size chính xác

Trong Redis:

- Dataset trong RAM có thể dùng nhiều overhead (hashtable, allocator, fragmentation).
- RDB có encoding/compression riêng.
- Các loại dữ liệu như Hash, Set, Stream, List có kích thước nén khác nhau.
- Một số bộ dữ liệu giá trị khó nén có RDB lớn hơn dự kiến.
- TLS và transport compression (nếu có) cũng ảnh hưởng bytes trên mạng.

Vì vậy **40 GiB RDB** trong ví dụ là kích thước được giả định/đo từ file snapshot, **không phải suy trực tiếp từ 40 GiB used_memory**.

### 10.2. Network capacity tối thiểu cho RTO

Nếu muốn truyền RDB 40 GiB chỉ trong 4 phút:

\[
R_{\mathrm{required}}\approx\frac{40960}{240}
=170.7\text{ MiB/s}
\]

Về bit:

\[
170.7\times8\approx1365.6\text{ Mbit/s}
\]

Đây là **thông lượng payload hiệu dụng** cần đạt; NIC link speed phải còn dự phòng cho overhead, các replicas khác, writes mới, Java traffic và các tác vụ hạ tầng.

Một NIC 1 Gbit/s không thể đạt băng thông payload 1,37 Gbit/s trong điều kiện bình thường. Cần tăng thời gian cho phép hoặc cải thiện đường truyền/topology.

### 10.3. NIC 10 Gbit/s không bảo đảm full sync 10 Gbit/s

Thông lượng có thể bị giới hạn bởi:

- Băng thông được cloud provider cấp cho instance.
- Cross-AZ/cross-region link, routing/NAT.
- TCP congestion control và packet loss.
- Bandwidth của host/virtual NIC.
- TLS encryption/decryption CPU.
- Đọc/ghi disk hoặc tốc độ tạo RDB.
- Số connections đang tranh chấp.
- Tốc độ replica đọc và load snapshot.

Đo **actual network throughput** thay vì chỉ đọc thông số danh nghĩa của NIC.

## 11. Tốc độ writes mới trong lúc truyền RDB

Primary không ngừng ghi khi replica đang full sync. Những cập nhật phát sinh sau snapshot cần được truyền để replica bắt kịp.

Giả sử:

~~~text
Full sync mất:          512 giây
Replication stream mới: 12 MiB/s
~~~

Lượng thay đổi mới phát sinh trong khoảng đó:

\[
D_{\mathrm{delta}}\approx512\times12=6144\text{ MiB}=6\text{ GiB}
\]

Đây chỉ là **ước lượng dữ liệu phát sinh từ stream**, không nhất thiết toàn bộ được lưu cùng lúc trong một output buffer cụ thể theo phiên bản Redis. Tuy nhiên nó cho thấy áp lực phục vụ cả snapshot lẫn dữ liệu mới có thể rất lớn.

### 11.1. Nếu không đẩy kịp delta sau snapshot?

Replica có thể cần tiếp tục catch up; nếu tốc độ truyền replication stream sau full sync không cao hơn tốc độ tạo stream mới, lượng backlog/pending sẽ không giảm.

Ví dụ:

~~~text
Primary tạo writes:       12 MiB/s
Replica nhận/applies:     10 MiB/s
Tồn đọng tăng:             2 MiB/s
~~~

Không có buffer hữu hạn nào hấp thụ mãi được chênh lệch dương đó. Tăng giới hạn bộ đệm mà không cải thiện thông lượng sẽ chỉ kéo dài thời gian trước khi replica bị ngắt.

### 11.2. Tính khả năng bắt kịp

Nếu còn 6 GiB delta và sau snapshot replica có thể nhận hiệu dụng 80 MiB/s, trong khi primary vẫn tạo 12 MiB/s:

\[
T_{\mathrm{catchup}}\approx \frac{6144}{80-12}
\approx90.4\text{ giây}
\]

Điều kiện áp dụng: **đường truyền và replica thực sự xử lý được 80 MiB/s stream**, cả hai tốc độ gần như ổn định, không bị chi phí khác giới hạn.

Nếu \(R_{\mathrm{replica}}\le W_{\mathrm{primary}}\), mẫu số không dương; replica không thể bắt kịp trong mô hình này.

### 11.3. Full sync workload là bài toán nhiều giai đoạn

Sơ bộ:

\[
T_{\mathrm{full}}\approx
T_{\mathrm{prepare}}+
T_{\mathrm{RDBtransfer}}+
T_{\mathrm{load}}+
T_{\mathrm{catchup}}
\]

Có thể có các giai đoạn chồng lấn theo triển khai; công thức chỉ giúp lập capacity budget. Thời gian load RDB trên replica có thể đủ lớn để làm sai ước lượng chỉ tính network.

## 12. Nhiều replica đồng bộ: tổng băng thông và tải primary

Một primary có 3 replicas mới cùng cần full sync. Giả sử mỗi replica cần nhận RDB 40 GiB.

Không nên mặc định tổng network bytes chỉ là 40 GiB. Tùy cấu hình, cơ chế disk-backed/diskless và khả năng chia sẻ snapshot, primary có thể phải truyền **mỗi kết nối replica một luồng dữ liệu tương ứng**.

### 12.1. Dự toán với ba replica

Nếu mỗi replica cần nhận khoảng 40 GiB, tổng egress payload lý thuyết có thể gần:

\[
D_{\mathrm{egress}}\approx 3\times40=120\text{ GiB}
\]

Con số thực tế phụ thuộc compression/transport/topology và có thể khác, nhưng **không được mặc định chỉ tính một bản RDB trên network**.

### 12.2. Băng thông chia sẻ

Giả sử primary có egress budget hiệu dụng 240 MiB/s cho full sync, chia gần đều ba replicas:

~~~text
Tổng khả dụng:     240 MiB/s
Mỗi replica:        80 MiB/s
RDB mỗi replica:    40 GiB
Thời gian truyền:  ~512 giây (chưa tính khác)
~~~

Nếu có thêm Java API và các node khác sử dụng 80 MiB/s trên cùng đường, budget còn cho replication giảm xuống, thời gian full sync có thể tăng rõ rệt.

### 12.3. Đồng loạt hay luân phiên?

- Đồng loạt có thể chia sẻ một số chi phí tạo snapshot, nhưng tăng egress và load trên primary.
- Luân phiên giảm network peak nhưng kéo dài thời gian toàn bộ replicas ổn định.
- Một nhóm replica có thể phù hợp diskless sync batch theo delay.
- Production cần quyết định theo số replicas, khu vực mạng, mức chịu tải và SLO.

**Không buộc hàng chục replicas phải cùng full sync trong giờ cao điểm chỉ vì provisioning cho tiện.**

## 13. Disk-backed và diskless replication

### 13.1. Disk-backed full sync

Trong cơ chế thường dùng, primary tạo RDB snapshot trên disk, sau đó phục vụ snapshot cho replica.

~~~text
Primary:
  fork child -> tạo RDB -> ghi disk
  tiếp tục nhận writes -> lưu phần delta cần replay
  truyền RDB qua socket tới replica

Replica:
  nhận RDB -> load dataset -> áp writes mới
~~~

Chi phí có thể gồm CPU tạo snapshot, fork/COW, disk writes/reads, network và replica load.

### 13.2. Diskless replication

Redis hỗ trợ **repl-diskless-sync** để child trực tiếp stream RDB tới replicas qua socket, không cần ghi file RDB trung gian lên disk ở primary cho quá trình truyền ấy.

Quan sát:

~~~bash
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
~~~

Ví dụ cấu hình Redis trong môi trường lab:

~~~conf
repl-diskless-sync yes
repl-diskless-sync-delay 5
~~~

**5 giây chỉ là giá trị ví dụ**: delay cho phép một nhóm replica kết nối trước khi child bắt đầu gửi snapshot; giá trị cấu hình và semantics cần kiểm tra theo phiên bản.

### 13.3. Diskless không có nghĩa không còn fork hay load RDB

Diskless giảm nhu cầu tạo file snapshot trung gian trên **primary** cho full replication, nhưng:

- Vẫn có thể cần fork/copy-on-write.
- Child vẫn phải xây/serialize snapshot.
- Vẫn cần băng thông truyền toàn dataset.
- Replica vẫn phải nhận và load snapshot.
- Parent vẫn phải xử lý writes mới.
- Kết nối replica chậm vẫn có thể gây tắc nghẽn.

Nó không tự rút RDB 40 GiB thành vài MiB và không thay thế replication backlog.

### 13.4. repl-diskless-load ở phía replica

Một số phiên bản có **repl-diskless-load** với các chế độ lựa chọn cách nạp snapshot qua network/disk ở phía replica. Đây là cấu hình **khác** với repl-diskless-sync ở primary.

Chỉ thay đổi sau khi hiểu mức downtime khi xóa dataset cũ và nạp dataset mới, khả năng memory headroom và tài liệu phiên bản. Không cho rằng bật diskless ở primary đồng nghĩa replica chắc chắn không dùng disk trong quá trình nhận/load.

## 14. Bộ đệm và áp lực RAM khi full sync

Trong full sync, memory pressure có thể đến từ nhiều nguồn cùng lúc:

- Dataset RAM đang phục vụ ứng dụng.
- Copy-on-write khi fork snapshot.
- Replication backlog và các replication buffers.
- Pending stream cho những replica chưa catch up.
- Output buffers khi network chậm.
- AOF rewrite/RDB persistence nếu có tác vụ đồng thời.
- Overhead của các clients Java, pipelining và Pub/Sub.

Một cách đặt câu hỏi:

\[
M_{\mathrm{peak}}\approx
M_{\mathrm{dataset}}+
M_{\mathrm{COW}}+
M_{\mathrm{replication}}+
M_{\mathrm{clients}}+
M_{\mathrm{other}}
\]

Đây là mô hình lập capacity, **không được cộng trùng memory** khi một số buffer có chia sẻ allocation trong Redis 7+.

### 14.1. Những metric memory nên nhìn

~~~bash
redis-cli INFO memory
redis-cli MEMORY STATS
~~~

| Metric | Ý nghĩa |
| --- | --- |
| **used_memory** | Bộ nhớ Redis allocator báo |
| **used_memory_rss** | RSS của tiến trình |
| **mem_replication_backlog** | Memory dùng cho backlog |
| **mem_total_replication_buffers** | Tổng replication buffers trên phiên bản hỗ trợ |
| **mem_clients_slaves** | Overhead của replica clients; có thể thấp do sharing |
| **mem_clients_normal** | Overhead clients thông thường |
| **mem_not_counted_for_evict** | Một số buffer tạm/replication/AOF không tính cho key eviction |
| **mem_aof_buffer** | Bộ nhớ AOF buffer nếu field được hỗ trợ |

Tùy phiên bản, bộ metric và cách tính có thể thay đổi. Đặc biệt, **không lấy mem_clients_slaves=0 làm bằng chứng replication không tốn RAM**.

### 14.2. maxmemory không phải giới hạn tuyệt đối RSS

Một số buffer trong quá trình replication/persistence không được tính vào thuật toán key eviction; RSS có thể vượt con số maxmemory do allocator, fragmentation, COW và buffers khác.

Container memory limit hoặc RAM vật lý vẫn là giới hạn thực. Nếu cấp Redis maxmemory gần bằng toàn bộ RAM host, một lần full sync có thể gây OOM.

### 14.3. Output buffer quá lớn làm trễ thất bại

Tăng client-output-buffer-limit giúp chịu burst lớn hơn nhưng cũng có thể giữ nhiều bytes chưa gửi. Với nhiều replica chậm, mức memory cần để nuôi pending buffers có thể rất lớn.

Chọn limit phải dựa trên **peak latency mạng, số replica, write rate và headroom**, không chỉ mặc định 256 MiB.

## 15. Replication backlog sizing cho thời gian mất kết nối

Muốn chịu được một khoảng mất mạng \(T\) mà vẫn có cơ hội partial sync:

\[
B_{\mathrm{target}}\gtrsim
W_{\mathrm{high}}\times T+
M_{\mathrm{safety}}
\]

Trong đó:

- \(W_{\mathrm{high}}\): mức stream generation rate cao hợp lý (MiB/s).
- \(T\): thời gian mất kết nối và reconnect tối đa cần hỗ trợ.
- \(M_{\mathrm{safety}}\): phần dự phòng cho burst, failover và thời gian rediscovery.

### 15.1. Ví dụ kết nối chập chờn 120 giây

Cho:

~~~text
Write stream p95:             8 MiB/s
Thời gian mất link mục tiêu: 120 giây
Safety margin:               25%
~~~

Kích thước sơ bộ:

\[
B_{\mathrm{target}}\approx 8\times120\times1.25
=1200\text{ MiB}\approx1.17\text{ GiB}
\]

Đây là một **điểm xuất phát để benchmark**, không phải quy tắc Redis bảo đảm partial sync sau đúng 120 giây.

### 15.2. Kiểm tra tính khả thi về RAM

Backlog 1,2 GiB là một allocation lớn với Redis nhỏ. Nếu nhiều primary cùng cấu hình lớn, tổng RAM của Cluster tăng theo từng node.

Cân nhắc:

- Có thể giảm thời gian reconnect bằng sửa mạng/DNS/topology?
- Có thể giảm write rate/size hoặc hot keys?
- Chấp nhận full sync khi downtime rất dài?
- Primary có memory headroom đủ?
- Giảm số lần replica rớt bằng keepalive và socket/network tuning?

### 15.3. repl-backlog-ttl khác byte coverage

**repl-backlog-ttl** điều khiển việc giữ backlog khi không còn replica theo ngữ nghĩa Redis, không phải “backlog chứa chính xác N giây dữ liệu”.

Một backlog vẫn tồn tại có thể đã ghi đè những bytes cũ trong lúc primary nhận writes. Cần nhìn **repl_backlog_first_byte_offset** và **repl_backlog_histlen** để đánh giá còn giữ bao nhiêu lịch sử thực sự.

## 16. Buffer growth do replica chậm: bài toán hàng đợi

Giả sử stream mới được tạo tại primary với tốc độ \(W\) và replica nhận được \(R\), lượng tồn đọng gần đúng:

\[
Q(t)\approx\max(0,(W-R)t)
\]

Nếu \(W=24\) MiB/s, \(R=8\) MiB/s:

~~~text
Tăng pending: 16 MiB/s
Sau 5 giây:   ~80 MiB
Sau 10 giây: ~160 MiB
Sau 16 giây: ~256 MiB
~~~

**Ví dụ không có nghĩa Redis sẽ đóng kết nối đúng giây thứ 16**: dữ liệu có thể nằm trong những buffer được chia sẻ, kernel socket, tình trạng flush khác nhau và soft/hard threshold được xét theo cơ chế cụ thể.

Nhưng mô hình cho thấy **đường truyền không đáp ứng tốc độ phát sinh sẽ luôn bão hòa** khi thời gian đủ dài.

### 16.1. Soft limit là một giới hạn thời gian

Với cấu hình minh họa:

~~~conf
client-output-buffer-limit replica 256mb 64mb 60
~~~

Buffer ở mức 70 MiB trong vài giây có thể chưa bị ngắt vì soft limit yêu cầu vượt ngưỡng **liên tục 60 giây**. Nhưng nếu tăng nhanh tới hard limit 256 MiB, connection có thể bị đóng trước khi hết 60 giây.

### 16.2. Sau disconnect có thể xảy ra vòng lặp

~~~mermaid
flowchart TD
    A["Replica mạng chậm"] --> B["Pending output tăng"]
    B --> C["Vượt output limit, bị disconnect"]
    C --> D{"Backlog và history còn đủ?"}
    D -->|Có| E["Partial sync"]
    D -->|Không| F["Full sync RDB lớn"]
    E --> A
    F --> G["Network/CPU/disk tiếp tục bị tải"]
    G --> A
~~~

Đây là **vòng lặp tự khuếch đại** nếu không xử lý nguyên nhân chậm ở mạng, replica I/O/CPU hoặc số lượng replicas.

## 17. Network topology và chi phí sao chép

Một Replica ở cùng host, cùng rack, cùng availability zone và khác vùng địa lý có thể có RTT/bandwidth rất khác nhau.

### 17.1. Cross-AZ và cross-region

Đặt replica khác AZ giúp tăng khả năng chịu lỗi AZ, nhưng có thể:

- Tăng RTT.
- Giảm throughput hiệu dụng.
- Tăng network egress cost.
- Dễ gặp packet loss/gián đoạn dài hơn.
- Khi full sync tạo burst hàng chục GiB trên link liên vùng.

Không thiết kế replica cross-region chỉ dựa trên mục tiêu high availability mà bỏ qua RTO và thông lượng mạng thực tế.

### 17.2. TLS, proxy và firewall

Redis replication chạy qua connection mạng. TLS, sidecar proxy, firewall/NAT, load balancer hoặc connection timeout không phù hợp có thể giảm throughput hoặc ngắt kết nối dài.

Cần giữ đường truyền ổn định, xác thực/ủy quyền đúng và không để Redis replication port mở công khai. Tối ưu mạng phải giữ nguyên yêu cầu bảo mật.

### 17.3. MTU, packet loss, bandwidth cap

Một network link có speed cao trên bảng cấu hình vẫn có thể thực tế bị giới hạn do retransmission, MTU mismatch, rate limit hoặc TCP receive windows. Đo từ chính host primary tới replica.

Không tự sửa sysctl/MTU/firewall production chỉ vì Redis báo sync_full tăng; cần có network metrics và quy trình thay đổi được kiểm chứng.

## 18. Replica loading RDB và tác động đến read traffic

Ngay cả khi chuyển xong RDB, replica còn phải **load dataset vào RAM** và áp replication stream mới.

### 18.1. Tài nguyên ở replica

- Disk space nếu nhận RDB qua disk.
- CPU deserialize/khởi tạo cấu trúc dữ liệu.
- RAM peak khi thay dataset cũ và nạp dataset mới.
- File I/O, page faults.
- Network bytes của stream sau snapshot.
- Thời gian replica chưa sẵn sàng phục vụ dữ liệu mới.

### 18.2. Readiness trước khi route GET

Một read replica chưa đồng bộ xong không nên được service Java chọn như một node đã sẵn sàng.

Theo dõi:

~~~bash
redis-cli INFO replication
redis-cli INFO persistence
redis-cli ROLE
~~~

Kiểm tra:

- **master_link_status=up**.
- **master_sync_in_progress=0**.
- Mức replica offset gap/lag trong giới hạn ứng dụng.
- Redis loading có hoàn tất không.
- Readiness và health checks do topology manager cung cấp.

Chỉ link=up không tự bảo đảm read-after-write mới nhất.

### 18.3. RDB load có thể block

Quá trình load snapshot lớn có thể khiến replica tạm ngừng phục vụ request trong một giai đoạn, tùy version/config. Nếu Java route một lượng lớn GET vào replica đang loading, API latency/error có thể tăng mạnh.

Cần tách readiness khỏi liveness: replica đang đồng bộ có thể còn sống, nhưng chưa đủ điều kiện trả read traffic.

## 19. Full sync liên tiếp và chẩn đoán nguyên nhân

Số lần đồng bộ được quan sát qua:

~~~bash
redis-cli INFO stats
redis-cli INFO replication
redis-cli CLIENT LIST TYPE REPLICA
~~~

Các field thường gặp:

| Metric | Diễn giải |
| --- | --- |
| **sync_full** | Số lượt full sync được ghi nhận |
| **sync_partial_ok** | Partial resync được chấp nhận |
| **sync_partial_err** | Partial resync không được chấp nhận |
| **connected_slaves** | Số replica kết nối theo field tương thích |
| **master_repl_offset** | Byte offset hiện tại |
| **repl_backlog_histlen** | Lịch sử còn trong backlog |
| **master_link_status** | Link trên replica đang up/down |
| **master_sync_in_progress** | Replica đang full sync |
| **omem/oll/obl** | Output buffer của replica connection |

### 19.1. Các khả năng khi sync_full tăng mạnh

- Backlog quá nhỏ so với write rate và downtime.
- Primary restart/failover làm thay đổi lịch sử, offset không tương thích.
- Output buffer của replica liên tục vượt limit.
- Network packet loss/bandwidth thấp.
- Replica CPU hoặc disk không nhận/load kịp.
- Replica restart liên tục/OOM.
- Một quá trình orchestration liên tục đổi primary/replica topology.

**Không chỉ tăng repl-backlog-size rồi coi như xong**. Nó chỉ xử lý một nguyên nhân làm partial sync thất bại.

### 19.2. Correlate log và metrics

Cần ghép timeline:

~~~text
T0: replica link down
T1: master output buffer tăng
T2: connection bị đóng (log buffer limit)
T3: replica reconnect, PSYNC rejected
T4: sync_full tăng, bắt đầu tạo RDB
T5: replica load rất lâu / lại disconnect
~~~

Khi dữ liệu cho thấy loop này, phải kiểm tra **thông lượng mạng và tốc độ nhận của replica** trước khi tăng RAM để chờ lâu hơn.

## 20. Giám sát thông lượng mạng replication

Không chỉ xem tổng lưu lượng network. Redis có các chỉ số giúp tách phần **replication** khỏi lưu lượng ứng dụng thông thường trong những phiên bản hỗ trợ.

~~~bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO replication
~~~

Các trường INFO stats thường thấy trong Redis mới:

| Trường | Ý nghĩa |
| --- | --- |
| **total_net_repl_input_bytes** | Tổng byte mạng đi vào phục vụ replication |
| **total_net_repl_output_bytes** | Tổng byte mạng đi ra phục vụ replication |
| **instantaneous_input_repl_kbps** | Tốc độ replication inbound gần hiện tại |
| **instantaneous_output_repl_kbps** | Tốc độ replication outbound gần hiện tại |
| **total_net_input_bytes** | Tổng lưu lượng inbound |
| **total_net_output_bytes** | Tổng lưu lượng outbound |
| **instantaneous_input_kbps** | Tốc độ inbound tổng thể |
| **instantaneous_output_kbps** | Tốc độ outbound tổng thể |

Tên field có thể khác hoặc không xuất hiện tùy version và bản phân phối; phải parse có kiểm soát.

### 20.1. Tính thông lượng bằng hiệu số counter

Nếu đo cách nhau \(\Delta t\) giây:

\[
R_{\mathrm{repl}}=
\frac{\text{counter}_{t_2}-\text{counter}_{t_1}}{\Delta t}
\]

Ví dụ số byte replication output tăng **1.258.291.200 bytes** trong 60 giây:

\[
R\approx\frac{1{,}258{,}291{,}200}{60\times1{,}048{,}576}
=20\text{ MiB/s}
\]

Nếu counter reset do Redis restart/failover, không lấy hiệu số âm làm lưu lượng; bắt đầu một cửa sổ đo mới và ghi dấu sự kiện restart.

### 20.2. Kiểm tra ở cả hai đầu

Một primary thấy egress 100 MiB/s không có nghĩa replica đã **apply 100 MiB/s** và sẵn sàng đọc. Nó có thể đang nhận snapshot hoặc bị CPU/disk load giới hạn.

Kết hợp:

- Primary net replication outbound.
- Replica net replication inbound.
- Replica load/CPU/disk metrics.
- Master/replica offsets.
- Pending output buffers và trạng thái liên kết.

### 20.3. Linux/cloud network metrics

Để hiểu network bottleneck, cần thêm:

- NIC throughput và dropped packets.
- Retransmissions/TCP RTT nếu có.
- Cloud provider network bandwidth quota.
- Cross-AZ traffic cost và shared link saturation.
- TLS/proxy CPU.
- Disk throughput khi snapshot/load.

Redis INFO **không thay thế** network telemetry ở tầng host/cloud.

## 21. Redis Cluster và Sentinel khi dataset lớn

Redis Sentinel và Redis Cluster có những mục đích khác nhau nhưng đều ảnh hưởng vòng đời replica.

### 21.1. Sentinel

Sentinel giám sát các Redis standalone primary/replica và có thể tổ chức failover. Khi một replica được promote thành primary, những replica còn lại cần reconnect tới primary mới và thương lượng PSYNC.

Không mặc định mọi failover bắt buộc full sync vì Redis hỗ trợ một số trường hợp partial resync qua lịch sử replication cũ. Tuy nhiên vẫn phải xem backlog, ID, offset và tình trạng mạng.

### 21.2. Redis Cluster

Trong Redis Cluster:

~~~text
Shard A:
  primary A -> replica A1, replica A2

Shard B:
  primary B -> replica B1

Shard C:
  primary C -> replica C1
~~~

Mỗi primary có **dataset shard riêng, replication stream, offsets, backlog và connections replica riêng**.

Không cộng dataset của cả Cluster rồi giả định một primary sẽ truyền toàn bộ dataset ấy cho một replica. Một lần full sync trên shard A thường liên quan dataset của shard A, trừ khi có migration/resharding khiến kích thước shard thay đổi.

### 21.3. Resharding và replication

Khi slots được chuyển giữa shards, dữ liệu các primary thay đổi và replication traffic trên các shard liên quan cũng thay đổi. Việc vừa reshard vừa đồng loạt thêm replicas có thể tăng load network, CPU và memory.

Nên lập kế hoạch migration theo giai đoạn và đo tải mỗi shard thay vì chỉ một giá trị trung bình toàn Cluster.

### 21.4. Không để mất headroom khi scaling

Thêm replica giúp mở rộng đọc nhưng gây **chi phí lần đầu** lớn. Nếu thêm mười replicas cùng lúc vào shard đang full tải, primary có thể không đủ egress để phục vụ tất cả trong thời gian mong muốn.

Phải kiểm tra thời gian full sync và traffic peak trước khi định kích thước autoscaling replica pool.

## 22. Đọc replica từ ứng dụng Java và tính nhất quán

Một ứng dụng Java có thể đọc primary hoặc read replica tùy thư viện và routing policy.

### 22.1. Đọc từ replica có thể stale

~~~text
T0: Java SET order:1001 paid trên primary
T1: Primary trả OK
T2: Java GET order:1001 từ replica chưa bắt kịp
T3: Replica trả trạng thái cũ
~~~

Điều này là hợp lệ với replication bất đồng bộ. Redis không hứa ngay sau một write được primary ACK, mọi replica đều đã có dữ liệu đó.

Các cách giảm rủi ro:

- **Read-after-write từ primary** cho luồng cần kết quả mới.
- Chọn replica dựa trên health và ngưỡng lag.
- Có version trong dữ liệu và kiểm tra tính mới.
- Đối với dữ liệu quan trọng, dùng database nguồn sự thật và consistency contract phù hợp.
- Không route request quan trọng tới replica đang full sync/loading.

### 22.2. WAIT không phải transaction đồng bộ tuyệt đối

Redis có lệnh **WAIT** để chờ một số replicas xác nhận writes trước đó theo semantics của connection. Điều này có thể tăng mức đảm bảo rằng replicas đã nhận dữ liệu nhưng **không biến Redis thành hệ thống đồng thuận** và không tự bảo đảm durability qua mọi failover.

Nếu cần chờ xác nhận lưu AOF ở một số phiên bản hỗ trợ, có thể xem **WAITAOF**, nhưng nó cũng không giải quyết mọi điều kiện exactly-once hoặc transaction xuyên database.

### 22.3. Read pool không nên chỉ nhìn TCP alive

Một replica có thể chấp nhận socket nhưng:

- đang loading RDB,
- link primary down,
- offset lag lớn,
- CPU bão hòa,
- hoặc đang bị disk I/O làm chậm.

Một health check cần xem **điều kiện phục vụ dữ liệu** thay vì chỉ PING nhận PONG.

## 23. Java/Lettuce: đọc và diễn giải INFO replication

Ví dụ Java 17+ dùng Lettuce đọc thông tin dạng text từ Redis local:

~~~java
import java.util.HashMap;
import java.util.Map;

import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class ReplicationMonitor {

    private static Map<String, String> parseInfo(String raw) {
        Map<String, String> fields = new HashMap<>();

        for (String line : raw.split("\\R")) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }

            int index = line.indexOf(':');
            if (index <= 0) {
                continue;
            }

            fields.put(
                line.substring(0, index),
                line.substring(index + 1).trim()
            );
        }

        return fields;
    }

    private static long longOr(
            Map<String, String> info, String name, long fallback) {
        try {
            return Long.parseLong(info.get(name));
        } catch (NumberFormatException exception) {
            return fallback;
        }
    }

    public void sample() {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands = connection.sync();

            Map<String, String> replication =
                parseInfo(commands.info("replication"));
            Map<String, String> memory =
                parseInfo(commands.info("memory"));

            String role =
                replication.getOrDefault("role", "unknown");
            String link =
                replication.getOrDefault(
                    "master_link_status", "not-a-replica"
                );

            long offset = longOr(
                replication, "master_repl_offset", -1L
            );
            long backlog = longOr(
                replication, "repl_backlog_histlen", -1L
            );
            long buffers = longOr(
                memory, "mem_total_replication_buffers", -1L
            );

            System.out.printf(
                "role=%s link=%s offset=%d backlog=%d buffers=%d%n",
                role, link, offset, backlog, buffers
            );
        } finally {
            client.shutdown();
        }
    }
}
~~~

Mã dành cho **Redis local và monitoring minh họa**, không phải lớp client production hoàn chỉnh. Trong ứng dụng thật cần TLS, ACL, connection timeout, tên node/shard và quản lý RedisClient theo lifecycle.

### 23.1. Không bỏ qua field thiếu

Nếu một field không tồn tại trên phiên bản Redis đang chạy, code dùng **-1** như trạng thái không biết. Không diễn giải -1 là “0 byte lag” hoặc “không có replication buffers”.

### 23.2. Theo dõi nhiều nodes

Trong Redis Cluster, mỗi primary/replica có metric riêng. Một monitor chỉ kết nối tới một node **không chứng minh cả Cluster đều khỏe**.

Nên có inventory node, routing theo topology và nhãn metrics như:

~~~text
cluster_id
shard_id
node_id
role
availability_zone
redis_version
~~~

Không đặt địa chỉ nội bộ hoặc credentials vào log công khai.

### 23.3. Chặn thao tác quản trị từ API thường

Không để Java REST endpoint công khai gọi REPLICAOF, CLIENT KILL, CONFIG SET hoặc DEBUG chỉ để điều tra lag. Những thao tác ấy có thể gây full sync hoặc mất traffic; cần runbook operator có phân quyền rõ.

## 24. Cấu hình trong môi trường test và quyền hạn

Một Redis test có thể cấu hình replica bằng file cấu hình:

~~~conf
replicaof 127.0.0.1 6379
replica-read-only yes
~~~

Hoặc thao tác REPLICAOF thông qua CLI trên **replica test** để trỏ tới primary test:

~~~bash
redis-cli -p 6380 REPLICAOF 127.0.0.1 6379
~~~

**Không chạy lệnh này trên một node production tùy ý.** REPLICAOF thay đổi vai trò và có thể dẫn tới thay thế dataset của node khi đồng bộ; dữ liệu chưa được backup có thể không thể phục hồi.

### 24.1. Cấu hình buffer cần được quản trị

Ví dụ các tham số để **đọc** trước khi thay đổi:

~~~bash
redis-cli CONFIG GET repl-backlog-size
redis-cli CONFIG GET repl-backlog-ttl
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
redis-cli CONFIG GET client-output-buffer-limit
redis-cli CONFIG GET repl-timeout
~~~

Tùy phiên bản, có thêm các cờ liên quan TCP keepalive, diskless load hoặc compression. Không chép nguyên cấu hình từ blog cũ sang Redis mới mà không kiểm tra tài liệu và giá trị thực.

### 24.2. Bảo mật replication

Replication connections cần được bảo vệ bằng:

- Network segmentation/firewall.
- Authentication/ACL thích hợp.
- TLS nếu môi trường yêu cầu.
- Secret rotation được điều phối để tránh cắt đứt replica hàng loạt.
- Không mở Redis listener ra Internet.
- Thực hiện thay đổi trong maintenance window khi có nguy cơ full resync.

Nếu sử dụng managed Redis, cấu hình replica và buffer có thể phải đi qua APIs của provider.

## 25. Runbook: replica lớn liên tục full resync

Một runbook nên thu thập bằng chứng **trước khi sửa cấu hình**.

### Bước 1 — Xác nhận topology

~~~bash
redis-cli INFO replication
redis-cli ROLE
~~~

Ghi nhận primary/replica, node IDs, IP nội bộ, slot/shard và lịch failover/restart. Không suy luận topology chỉ từ connection cũ trong Java.

### Bước 2 — Phân loại full hay partial sync

~~~bash
redis-cli INFO stats
redis-cli INFO replication
~~~

Đo delta của **sync_full**, **sync_partial_ok** và **sync_partial_err** theo thời gian. Nếu sync_partial_err và sync_full tăng cùng nhau, kiểm tra backlog và history/ID mismatch.

### Bước 3 — Kiểm tra output buffer và memory

~~~bash
redis-cli CLIENT LIST TYPE REPLICA
redis-cli INFO memory
redis-cli MEMORY STATS
~~~

Xem output buffer omem/oll/obl, tổng replication buffers, RSS và headroom. Coi **mem_clients_slaves=0** chỉ là một metric, không phải bằng chứng không có pending data.

### Bước 4 — Đo network và replica load

- Egress primary, ingress replica.
- Packet loss, TCP retransmission, RTT, bandwidth quota.
- CPU/TLS saturation.
- Disk I/O khi snapshot.
- Thời gian replica load RDB.
- Replica process OOM/restart.

### Bước 5 — Kiểm tra backlog

~~~bash
redis-cli CONFIG GET repl-backlog-size
redis-cli INFO replication
~~~

So chênh lệch offset và kích thước lịch sử còn giữ. Ước lượng cửa sổ \(B/W\) trong giờ cao điểm; kiểm tra log PSYNC rejected hoặc full sync.

### Bước 6 — Quyết định thay đổi nhỏ nhất

- Nếu **backlog quá ngắn** cho downtime thường gặp: tăng có kiểm soát sau capacity review.
- Nếu **replica nhận dữ liệu quá chậm**: sửa network/CPU/disk, không chỉ tăng buffer.
- Nếu **full sync dùng disk quá chậm**: cân nhắc diskless sync theo phiên bản, RPO và I/O.
- Nếu **nhiều replicas cùng full sync**: điều phối staged provisioning khi có thể.
- Nếu **failover liên tục**: xử lý topology/restart/health checks trước.

### Bước 7 — Kiểm chứng

Một thay đổi chỉ được coi cải thiện khi:

- Replica duy trì **master_link_status=up**.
- sync_full không tăng lặp lại ngoài kỳ vọng.
- sync_partial_ok tăng khi có reconnect ngắn có kiểm soát.
- Offset gap và network backlog được kiểm soát.
- Buffers không tăng vô hạn.
- Redis CPU/RSS/disk và API p99 vẫn trong SLA.

## 26. Case study: dataset lớn và đường truyền yếu

Một primary có:

~~~text
Dataset RAM:                70 GiB
Kích thước RDB:             42 GiB
Tốc độ sinh stream:         18 MiB/s (peak)
Băng thông primary->replica: 60 MiB/s hiệu dụng
Backlog hiện tại:          512 MiB
Output buffer hard limit:  256 MiB (giả định)
Replica cách primary:      khác AZ
~~~

### 26.1. Thời gian chỉ chuyển snapshot

\[
42\times1024/60\approx716.8\text{ giây}
\]

Tức khoảng **11 phút 57 giây**, chưa tính fork, wait, load và catch up.

### 26.2. Writes mới phát sinh trong 12 phút

Với peak 18 MiB/s:

\[
18\times720=12960\text{ MiB}\approx12.66\text{ GiB}
\]

Đây là lượng stream sinh ra theo mô hình, không phải số byte chắc chắn nằm cùng lúc trong một buffer Redis.

### 26.3. Backlog coverage

\[
512/18\approx28.4\text{ giây}
\]

Một sự cố link 2 phút trong giờ peak rất có thể làm mất đoạn stream cần cho partial sync.

### 26.4. Liệu tăng output limit có đủ?

Không. Nếu replica nhận được tối đa 60 MiB/s trong trạng thái bình thường, về lý thuyết cao hơn write stream 18 MiB/s, nên replica **có thể bắt kịp** sau full sync nếu không bị CPU/disk và buffering giới hạn.

Nhưng nếu đường truyền vì lỗi chỉ còn 5 MiB/s:

~~~text
Stream mới:            18 MiB/s
Nhận được:              5 MiB/s
Tồn đọng:              13 MiB/s
~~~

Một buffer 256 MiB có thể bị lấp đầy nhanh trong mô hình đơn giản. Tăng buffer sẽ chỉ mua thêm thời gian; cần sửa network bottleneck để có tốc độ nhận bền vững vượt write rate.

### 26.5. Kế hoạch cải thiện

1. Đo stream rate peak và output queue trên Redis thật.
2. Kiểm tra AZ link, bandwidth quota và packet loss.
3. Tăng backlog theo downtime SLO và memory headroom.
4. Điều chỉnh số replicas sync cùng lúc.
5. Xem xét diskless replication nếu disk-backed là nút thắt.
6. Kiểm tra replica load RDB/CPU.
7. Đảm bảo persistence backup không bị thay bằng suy luận “có replica là đủ”.
8. Kiểm thử network fault trên staging, đo số lần full/partial resync sau phục hồi.

## 27. Bài thực hành

Thực hiện trên Redis local/staging với dữ liệu giả lập, **không chủ động ngắt kết nối production** và không thay primary/replica role trên node đang phục vụ khách hàng.

### Bài 1 — Đọc trạng thái replication

~~~bash
redis-cli INFO replication
redis-cli INFO stats
redis-cli INFO memory
~~~

Ghi lại role, offset, backlog, sync_full/sync_partial_ok/sync_partial_err.

### Bài 2 — Quan sát replica output buffer

Trên primary test có replica kết nối:

~~~bash
redis-cli CLIENT LIST TYPE REPLICA
redis-cli CONFIG GET client-output-buffer-limit
~~~

Xác định ý nghĩa flags=S, omem, obl và oll. Nếu omem bằng 0, giải thích vì sao vẫn cần xem mem_total_replication_buffers trên Redis 7+.

### Bài 3 — Ước lượng backlog coverage

Giả sử backlog=256 MiB và stream rate=12 MiB/s. Tính coverage khoảng **21,3 giây**. Nếu cần chống mất link 2 phút ở peak, ước lượng backlog cần bao nhiêu MiB với margin 25%.

### Bài 4 — Tính thời gian full sync

Với RDB 40 GiB, throughput 80 MiB/s, tính thời gian khoảng **512 giây**. Nếu RTO mong muốn phần transfer chỉ 4 phút, throughput payload tối thiểu khoảng **171 MiB/s**.

### Bài 5 — Phân biệt steady, partial và full

Vẽ sơ đồ PSYNC sau khi replica mất link 5 giây, 30 giây và 5 phút. Với backlog cố định, giải thích khi nào có cơ hội partial sync và vì sao history ID cũng quan trọng.

### Bài 6 — Hard và soft output buffer

Cho:

~~~conf
client-output-buffer-limit replica 256mb 64mb 60
~~~

Một replica có output buffer 70 MiB trong 5 giây, sau đó còn 20 MiB. So sánh với trường hợp buffer ở 70 MiB liên tục 70 giây và trường hợp chạm 260 MiB.

### Bài 7 — Mô hình queue tăng

Cho stream rate 24 MiB/s, tốc độ nhận 8 MiB/s. Tính tồn đọng sau 5, 10 và 16 giây; giải thích giới hạn của phép tính so với số liệu Redis thực.

### Bài 8 — Diskless sync

Tra config trên Redis test:

~~~bash
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
redis-cli CONFIG GET repl-diskless-load
~~~

Vẽ so sánh disk-backed với diskless. Xác định phần nào vẫn cần fork, network và loading.

### Bài 9 — Theo dõi sync metrics

Thu INFO stats/replication ở nhiều thời điểm, tính hiệu số sync_full và sync_partial_ok. Nếu output buffer tăng đồng thời sync_full tăng, xây giả thuyết và chỉ rõ metrics cần thêm.

### Bài 10 — Read replica correctness

Trên staging, viết Java flow SET ở primary rồi GET ở replica. Kiểm tra khả năng stale read và đề xuất cách đọc từ primary cho yêu cầu read-your-writes.

### Bài 11 — Redis Cluster capacity

Một Cluster có 4 primary, mỗi shard có 2 replica, mỗi shard chứa RDB 25 GiB. Tính tổng payload egress lý thuyết nếu mọi replica phải full sync một lần. Giải thích tại sao không nên dùng kết quả để suy throughput chính xác khi thực thi đồng thời.

### Bài 12 — Runbook sự cố

Replica thường xuyên reconnect, backlog=128 MiB, stream peak 20 MiB/s, network bị gián đoạn 30 giây. Phân tích vì sao partial sync dễ thất bại và cách xác định xem network, output buffer hay backlog là nút thắt trước khi thay đổi cấu hình.

## 28. Câu hỏi tự đánh giá

1. Redis replication đồng bộ hay bất đồng bộ theo mặc định?
2. Full sync khác partial sync ở dữ liệu cần truyền thế nào?
3. PSYNC sử dụng replication ID và offset làm gì?
4. Offset là số lệnh, số key hay số byte?
5. Replica có chắc phải full sync sau mọi failover không?
6. Replication backlog lưu cả dataset hay đoạn stream gần đây?
7. Làm sao ước lượng backlog coverage từ B và W?
8. Vì sao backlog nên xét write rate peak?
9. repl-backlog-ttl có phải thời gian retention chính xác của bytes không?
10. Replication backlog khác replica output buffer ở đâu?
11. Tại sao output buffer tăng khi replica nhận chậm?
12. Hard limit và soft limit khác nhau như thế nào?
13. Cấu hình replica 256mb 64mb 60 có ý nghĩa gì?
14. Tại sao tăng output limit không giải quyết link chậm kéo dài?
15. CLIENT LIST TYPE REPLICA cho biết những field nào?
16. Vì sao mem_clients_slaves=0 không chứng minh không có replication overhead?
17. mem_total_replication_buffers giúp quan sát điều gì?
18. Full sync gồm những giai đoạn chính nào?
19. Vì sao tổng thời gian full sync không bằng RDB bytes/bandwidth?
20. Diskless sync loại bỏ bước nào và không loại bỏ bước nào?
21. repl-diskless-sync khác repl-diskless-load ở đâu?
22. Vì sao replica có thể không phục vụ read khi loading RDB?
23. Khi nào Java read-after-write ở replica có thể trả stale data?
24. WAIT và WAITAOF có biến Redis thành strong consistency không?
25. Nếu primary có 3 replicas, tính egress full sync thế nào ở mức sơ bộ?
26. Redis Cluster có một replication backlog cho toàn cụm không?
27. Vì sao phải đo network egress ở primary và ingress ở replica?
28. sync_partial_err tăng nói lên những nguyên nhân khả dĩ nào?
29. Vì sao backup độc lập vẫn cần dù đã có nhiều replicas?
30. Một vòng full sync rồi disconnect lặp lại cần chẩn đoán những gì?
31. Khi nào nên tăng backlog, khi nào nên sửa network/replica disk?
32. Nếu output buffer liên tục tăng thì batch write Java có phải nguyên nhân duy nhất?
33. Thêm replica cùng lúc ảnh hưởng snapshot, bandwidth và COW ra sao?
34. Có nên dùng CLIENT KILL hoặc REPLICAOF trực tiếp trên production để thử lỗi không?
35. Những metric nào chứng minh replication đã ổn định sau một lần thay đổi?

## 29. Tổng kết và nguyên tắc vận hành

Một hệ thống Redis replication có dataset lớn cần trả lời năm câu hỏi:

1. **Có đồng bộ phần thiếu được không?** Theo dõi PSYNC, replication ID/offset và backlog coverage.
2. **Network có đủ capacity không?** Đo băng thông hiệu dụng, thời gian chuyển RDB và lưu lượng replication stream phát sinh trong lúc sync.
3. **Replica có nhận dữ liệu nhanh hơn tốc độ primary tạo dữ liệu mới không?** Quan sát output buffers, CPU, I/O và khả năng catch up.
4. **Tài nguyên đủ an toàn cho full sync không?** Dự trù fork/COW, RAM, disk, stream buffers và số replica đồng thời.
5. **Ứng dụng đọc dữ liệu đúng yêu cầu không?** Kiểm soát read replica readiness, lag, stale reads, failover và backup.

**Điểm cần nhớ:** **Replication backlog giúp nối lại phần stream bị lỡ, còn replica output buffer hấp thụ chênh lệch giữa tốc độ phát và tốc độ nhận.** Hai buffer giải quyết những giai đoạn khác nhau và không thay thế được network capacity. Với dataset lớn, hãy tính cả **RDB transfer, writes phát sinh, replica loading và catch-up**, đo INFO replication/stats/memory cùng CLIENT LIST và xử lý nguyên nhân đầy đủ trước khi chỉ tăng buffer limits.

Tài liệu tham khảo chính thức: [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [Redis client output buffer limits](https://redis.io/docs/latest/develop/reference/clients/), [INFO](https://redis.io/docs/latest/commands/info/) và [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/).
