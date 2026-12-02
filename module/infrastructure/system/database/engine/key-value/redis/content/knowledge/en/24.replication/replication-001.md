# Mô hình primary–replica và cấu hình REPLICAOF trong Redis

## 1. Vì sao Redis cần replication?

Một nền tảng học tập Java dùng Redis để lưu cache bài giảng, bộ đếm truy cập, Hash hồ sơ, Sorted Set xếp hạng hoặc Streams. Khi chỉ chạy **một Redis server**, toàn bộ ứng dụng phụ thuộc vào tính sẵn sàng của server ấy: bảo trì, sự cố máy chủ và mất mạng có thể khiến các thao tác Redis không thực hiện được.

**Replication (nhân bản)** cho phép một Redis **primary** chuyển những thay đổi dữ liệu sang một hoặc nhiều **replica**. Replica lưu một bản sao dữ liệu của primary và có thể phục vụ một số nhu cầu đọc, khôi phục dịch vụ hoặc trở thành ứng viên được chọn làm primary khi xảy ra failover.

Đây là bài học thuộc chương **Nhân bản** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, nơi người học tìm hiểu Redis String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, thiết kế khóa, cache, Java client, clustering và chẩn đoán hiệu năng. Bài tập trung vào **mô hình primary–replica và lệnh `REPLICAOF`**; Sentinel, Cluster và persistence chỉ được giới thiệu đủ để hiểu ranh giới vận hành.

### Tình huống ứng dụng

```text
                Java application
                 /           \\
        ghi và đọc cần mới    đọc chấp nhận trễ
               |                |
               v                v
          +-----------+     +-----------+
          |  Primary  |====>| Replica A |
          | :16379    |     | :16380    |
          +-----------+     +-----------+
                ||
                || luồng nhân bản thay đổi
                vv
          +-----------+
          | Replica B |
          | :16381    |
          +-----------+

====>, ||: luồng đồng bộ primary -> replica
Không phải kết nối giao dịch đồng bộ mọi write.
```

Khi service ghi `SET course:42 ...` vào primary, Redis có thể trả kết quả cho client trước khi mọi replica áp dụng thay đổi. Replica không trở thành database có transaction đồng bộ chỉ nhờ việc được nối vào primary.

### Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Giải thích vai trò primary, replica, luồng dữ liệu một chiều và replication bất đồng bộ.
2. Dùng `REPLICAOF host port`, `REPLICAOF NO ONE` và directive cấu hình `replicaof` đúng hoàn cảnh.
3. Quan sát trạng thái qua `INFO replication` và `ROLE`, không nhầm replica connected với replica đã theo kịp hoàn toàn.
4. Mô tả full synchronization, partial resynchronization, replication ID, offset và backlog.
5. Phân biệt replication, persistence, backup, failover, Redis Sentinel và Redis Cluster.
6. Phân tích read-after-write, replica lag, dữ liệu mất khi failover và giới hạn của `WAIT`.
7. Dựng một lab an toàn, đo trạng thái và lên checklist xử lý sự cố.
8. Thiết kế Java client định tuyến ghi vào primary, đọc từ replica có kiểm soát độ mới và dự phòng.

## 2. Primary và replica là hai vai trò, không phải hai bản sao đối xứng

Trong mô hình thông thường:

- **Primary** nhận các lệnh ghi làm thay đổi dataset: `SET`, `HSET`, `SADD`, `ZADD`, `XADD`, `DEL`, `EXPIRE`…
- **Replica** kết nối tới upstream primary, đồng bộ dữ liệu ban đầu và tiếp tục nhận các thay đổi.
- **Ứng dụng** thường gửi mọi lệnh ghi tới primary. Replica cấu hình mặc định để từ chối các lệnh ghi do client trực tiếp gửi vào.
- **Replica có thể phục vụ lệnh đọc** nếu chính sách cho phép và ứng dụng chấp nhận dữ liệu hơi cũ.

Redis trước đây gọi vai trò này là *master/slave*; ngày nay ưu tiên **primary/replica** trong lời giải thích. Một số field RESP/INFO và thông báo lỗi Redis vẫn dùng chữ `master`/`slave` vì tương thích giao thức lâu dài.

### 2.1. Luồng nhân bản một chiều

```mermaid
flowchart LR
    AppW["Java writer"] -->|SET / HSET / XADD| P["Primary"]
    P -->|replication stream| R1["Replica 1"]
    P -->|replication stream| R2["Replica 2"]
    AppR["Reader chấp nhận stale"] -->|GET| R1
    AppFresh["Reader cần mới nhất"] -->|GET| P
    R2 -.->|failover candidate| Promote["Chọn primary mới: cần điều phối"]
```

Replica không tự đẩy những lệnh ghi tùy ý của client ngược về primary. Nếu cố ghi trực tiếp vào replica mặc định, Redis trả lỗi kiểu `READONLY You can't write against a read only replica`. Ghi đúng phải đi tới primary hiện hành.

### 2.2. Một primary có nhiều replica

Ví dụ:

```text
         Primary
         /     \\
    Replica A  Replica B
       |
    Replica C (replica of A, nếu cấu hình chain)
```

Redis hỗ trợ cấu trúc replica nối tiếp (replica theo một replica khác) trong một số topology. Tuy nhiên, nhiều tầng làm thay đổi đường đi và độ trễ dữ liệu; khi mới học, dùng **một primary và hai replica trực tiếp** là dễ kiểm chứng nhất.

Mỗi replica thường giữ **toàn bộ dataset** của upstream, không tự chia nửa số key giữa các replica. Thêm replica phục vụ đọc **không giống sharding**. Muốn phân phối các phần dữ liệu sang nhiều primary, phải dùng Redis Cluster hoặc một phương án phân mảnh ứng dụng.

### 2.3. Replication không tự thực hiện failover

Nếu primary mất kết nối, replica có thể vẫn lưu dữ liệu gần đây, nhưng chạy `REPLICAOF` đơn thuần **không tự tạo cơ chế**:

- phát hiện chính xác primary hỏng;
- bỏ phiếu chọn primary mới;
- cập nhật địa chỉ client;
- ngăn split-brain;
- chuyển các replica còn lại sang primary mới.

Các nhu cầu đó thường do **Redis Sentinel**, Redis Cluster hoặc tầng điều phối managed service đảm nhận. Học `REPLICAOF` trước để hiểu các bước topology cơ bản, nhưng không nhầm một replica đang kết nối với hệ HA đã hoàn chỉnh.

## 3. Replication Redis mặc định là bất đồng bộ

Giả sử Java gửi:

```redis
SET lesson:42:status published
```

Diễn biến có thể là:

```text
t1  Java gửi SET đến primary
t2  Primary thực hiện SET và tạo reply OK
t3  Java nhận OK
t4  Replica A nhận/applies luồng write
t5  Replica B nhận/applies luồng write
```

Thời gian thực tế giữa t2, t3, t4, t5 tùy lịch mạng và tải server; không suy rằng các mốc luôn tuyệt đối theo thứ tự mô phỏng. Điểm quan trọng là **OK từ primary không mặc định đợi replica A và B xác nhận đã áp dụng**.

### 3.1. Replica lag dẫn tới stale reads

```text
Primary: GET lesson:42:status => "published"
Replica: GET lesson:42:status => "draft" (chưa theo kịp)
```

Điều này có thể hợp lý cho trang thống kê hoặc cache, nhưng gây lỗi nếu ứng dụng vừa ghi trạng thái thanh toán rồi lập tức đọc replica để quyết định giao hàng.

| Nhu cầu | Có thể đọc replica? | Điều kiện |
|---|---|---|
| Trang danh sách bài học ít thay đổi | Có | Chấp nhận stale trong thời gian ngắn |
| Báo cáo analytics gần thời gian thực | Có | Hiển thị thời gian cập nhật và độ trễ |
| Đọc lại giá trị ngay sau khi chính request ghi | Thường đọc primary | Cần read-your-writes |
| Xác thực quyền/phiên đăng nhập vừa bị thu hồi | Cần chính sách nhất quán chặt hơn | Không dựa trên replica chưa theo kịp |
| Ghi quota, tồn kho, tiền | Ghi primary / nguồn giao dịch phù hợp | Replication không là transaction phân tán |

### 3.2. Replication bảo đảm gì và không bảo đảm gì?

| Thuộc tính | Primary–replica mặc định |
|---|---|
| Truyền những thay đổi primary sang replica | Có |
| Replica tải toàn bộ dữ liệu ban đầu | Có, khi cần full sync |
| Đồng bộ tiếp khi có thay đổi mới | Có |
| Mỗi ghi phải được mọi replica ACK trước khi primary trả OK | **Không** |
| Đọc replica luôn thấy chính xác write vừa ghi | **Không** |
| Tự tạo bản sao ở disk có thể khôi phục mọi mất mát | **Không** |
| Tự bỏ phiếu failover khi primary lỗi | **Không** |
| Tự có nhiều bản ghi cùng được phép write | **Không** |

Do đó **replication là cơ chế giữ bản sao và tăng lựa chọn sẵn sàng**, không phải phép biến mọi lệnh Redis thành giao dịch đồng bộ qua nhiều máy.

## 4. REPLICAOF: thay đổi vai trò và upstream của một Redis server

Lệnh:

```text
REPLICAOF host port
REPLICAOF NO ONE
```

Khi chạy `REPLICAOF 127.0.0.1 16379` **trên Redis server đích**, server đó được cấu hình làm replica của Redis primary tại địa chỉ `127.0.0.1:16379`. Kết nối replication sẽ được thiết lập và Redis tiến hành sync nếu cần.

**Lệnh phải được gửi đến instance sẽ trở thành replica**, không phải đến primary đang cho dữ liệu. Đây là một lỗi nhầm lẫn rất dễ gây gián đoạn hệ thống.

### 4.1. REPLICAOF không phải sao chép dữ liệu tùy chọn theo key

```text
REPLICAOF 127.0.0.1 16379
```

không phải “copy 10 key từ server A sang B”. Nó đặt server đích vào quan hệ replication với upstream, đồng bộ **dataset của instance/upstream** theo cơ chế replication. Dataset hiện tại của server đích có thể bị **thay thế** trong quá trình full sync.

Không chạy `REPLICAOF` trên một server có dữ liệu riêng chưa backup chỉ để “thử kết nối”: việc sync có thể làm mất dataset đích. Cần xác nhận hướng dữ liệu trước thao tác.

### 4.2. Cấu hình khi server đang chạy

Trong lab:

```bash
# Primary tại cổng 16379, replica tại 16380 đã chạy.
# Gửi lệnh tới replica tại cổng 16380:
redis-cli -p 16380 REPLICAOF 127.0.0.1 16379
```

Nếu cấu hình hợp lệ, Redis nhận lệnh (thường reply `OK`) và bắt đầu quy trình kết nối/synchronization. **Reply OK cho REPLICAOF không có nghĩa dataset đã đồng bộ xong**. Cần xem `INFO replication` hoặc `ROLE` và trạng thái link/sync.

### 4.3. Cấu hình bền qua restart

Trong cấu hình server replica:

```conf
port 16380
bind 127.0.0.1
protected-mode yes
replicaof 127.0.0.1 16379
replica-read-only yes
```

Đây là ví dụ cấu hình **lab local**; nếu chạy hai host thật, `127.0.0.1` trên replica nghĩa là chính host replica, nên phải thay bằng hostname/IP reachable của primary. Hai Redis container riêng biệt cũng không thể dùng localhost để trỏ sang nhau; dùng tên service/network của môi trường.

`replicaof` trong config giúp server khởi động với upstream đã định. Lệnh `REPLICAOF` chạy động chỉ đổi trạng thái runtime; **không mặc định đảm bảo file cấu hình trên disk đã được sửa**. Khi muốn giữ sau restart, cập nhật cấu hình triển khai hoặc dùng khả năng rewrite configuration có kiểm soát nếu phù hợp, và xác minh lại sau restart.

### 4.4. REPLICAOF NO ONE: gỡ quan hệ replica

```bash
redis-cli -p 16380 REPLICAOF NO ONE
```

Lệnh chuyển server đích thành **primary độc lập** với dataset hiện tại mà nó đã có tại thời điểm ngắt upstream. Nó **không tự kéo về mọi write còn thiếu** và cũng không có nghĩa chuyển đổi an toàn với toàn ứng dụng.

Trường hợp hợp lệ:

- Lab muốn hoàn nguyên một server sau thử nghiệm.
- Một hệ điều phối đã quyết định promote replica sau failover.
- Quá trình migration có kế hoạch, xác định nguồn dữ liệu và cutover client.

**Cảnh báo split-brain:** nếu primary cũ vẫn nhận write và replica mới cũng được `REPLICAOF NO ONE` rồi nhận write, hai bên có thể phân kỳ. Redis không tự reconcile những write xung đột như multi-primary database. Khi promote trong production, cần điều phối để client chỉ ghi vào primary hợp lệ.

### 4.5. Thay upstream khi server đã là replica

Nếu Redis server tại cổng 16380 đang replica của A và được chạy:

```text
REPLICAOF 10.0.0.50 6379
```

thì nó chuyển sang upstream mới. Tùy replication ID/offset và backlog có thể cần full resync, khiến dataset trên replica bị thay thế. Đây là **thao tác thay đổi topology**, không phải sửa một kết nối đọc thông thường.

Không thực hiện trên server production theo kinh nghiệm “đổi IP là xong” mà không kiểm tra dữ liệu, replication health, failover coordinator, persistence và khả năng mất write.

## 5. Lab hai Redis instance độc lập trên localhost

**Chỉ chạy trong môi trường lab**, không đụng các cổng, key và file dữ liệu của Redis đang phục vụ ứng dụng thật. Các cổng dưới đây chọn `16379` và `16380` để tránh nhầm cổng mặc định 6379; nếu đã có process dùng cổng này, chọn cổng lab khác.

### 5.1. Điều kiện

- Máy có `redis-server` và `redis-cli` tương thích.
- Hai instance lab tách port và data directory/persistence (nếu được cấu hình).
- Kết nối local được phép.
- Không đặt password thật vào command line hoặc bài học.
- Không dùng máy Redis có dữ liệu sản xuất.

Trên Linux/macOS/WSL, chuẩn bị **hai thư mục dữ liệu lab riêng biệt** để tránh cùng dùng file snapshot hoặc file cấu hình khi server tạo dữ liệu tạm:

```bash
mkdir -p /tmp/redis-lab-16379 /tmp/redis-lab-16380
```

Đây là đường dẫn ví dụ cho máy lab; trên hệ điều hành khác hãy thay bằng hai thư mục riêng đã được tạo và có quyền ghi. Không trỏ chúng vào data directory của Redis đang vận hành.

### 5.2. Khởi động primary

Tại terminal A trên môi trường học tập riêng:

```bash
redis-server --port 16379 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-lab-16379 --save "" --appendonly no
```

Các lựa chọn `--save "" --appendonly no` **chỉ nhằm tạo lab tạm không persistence**. Không dùng chúng cho production hoặc dữ liệu quan trọng. Redis có thể vẫn tạo snapshot tạm phục vụ full replication tùy cơ chế; đây không phải backup.

### 5.3. Khởi động replica

Tại terminal B:

```bash
redis-server --port 16380 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-lab-16380 --save "" --appendonly no --replicaof 127.0.0.1 16379
```

Các lệnh startup này tạo hai process riêng, mỗi process giữ terminal; không dán chúng liên tiếp trong cùng một terminal đang bận mà kỳ vọng Redis đầu tiên tự chạy background.

Nếu muốn thực hành **lệnh REPLICAOF runtime** thay vì startup flag, khởi động instance 16380 **không có** `--replicaof`, rồi ở terminal C gửi:

```bash
redis-cli -p 16380 REPLICAOF 127.0.0.1 16379
```

Chỉ chọn **một** trong hai cách thiết lập relationship để người học dễ quan sát kết quả.

### 5.4. Kiểm tra primary và replica

Tại terminal C:

```bash
redis-cli -p 16379 PING
redis-cli -p 16380 PING
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

Kỳ vọng:

- Cả hai PING trả `PONG` khi server kết nối được.
- Cổng 16379 là primary, trong `INFO replication` trường role có thể là `role:master`.
- Cổng 16380 là replica, trường role có thể là `role:slave` (tên field legacy).
- Replica có `master_host:127.0.0.1`, `master_port:16379` và cuối cùng `master_link_status:up` sau khi sync.
- Primary ghi nhận `connected_slaves:1` (tên legacy), sau khi link hoạt động.

**Chưa đồng bộ xong vẫn có thể PING thành công.** Không kết luận khỏe chỉ từ ping; xem role/link/sync và thử dữ liệu.

### 5.5. Ghi trên primary, đọc ở replica

```bash
redis-cli -p 16379 SET lab:repl:course:42 published
redis-cli -p 16380 GET lab:repl:course:42
redis-cli -p 16379 HSET lab:repl:profile:42 name Mai level 3
redis-cli -p 16380 HGETALL lab:repl:profile:42
redis-cli -p 16379 EXPIRE lab:repl:course:42 120
redis-cli -p 16380 TTL lab:repl:course:42
```

Nếu replica đã theo kịp, GET trả `published`, Hash có các field tương ứng và TTL được duy trì theo cơ chế replication. Vì nhân bản bất đồng bộ, đọc ngay sau write trên máy khác có thể nhận dữ liệu cũ hoặc chưa tồn tại; thử lại sau khi xác nhận link/sync để hiểu sự khác biệt giữa sai cấu hình và replication lag.

### 5.6. Thử ghi vào replica

```bash
redis-cli -p 16380 SET lab:repl:should-fail x
```

Kỳ vọng Redis từ chối vì replica mặc định read-only. Nếu lệnh này lại thành công, phải kiểm tra server 16380 có còn là replica không và giá trị `replica-read-only`; có thể bạn đang kết nối nhầm server hoặc replica bị cấu hình cho phép ghi cục bộ.

### 5.7. Hoàn nguyên lab

Sau thử nghiệm, có thể gỡ quan hệ replication ở server 16380:

```bash
redis-cli -p 16380 REPLICAOF NO ONE
redis-cli -p 16380 INFO replication
```

Nếu startup của instance 16380 vẫn chứa `--replicaof` hoặc file cấu hình có directive `replicaof`, **restart có thể làm nó trở lại replica**. Khi cleanup, dừng hai process lab bằng cách có kiểm soát từ terminal đã chạy, không dùng `FLUSHALL` hoặc `SHUTDOWN` trên Redis server không chắc thuộc lab.

## 6. Full synchronization: lần đầu replica có được dataset thế nào?

Khi replica chưa có trạng thái có thể partial sync với upstream, nó phải **full synchronization**. Một mô hình khái quát:

```mermaid
sequenceDiagram
    participant R as Replica
    participant P as Primary
    R->>P: Kết nối + bắt tay replication / PSYNC
    P-->>R: Không có lịch sử đủ -> full resync
    P->>P: Tạo snapshot RDB cho replication
    P-->>R: Truyền snapshot dữ liệu
    Note over P,R: Primary tiếp tục nhận write; thay đổi được buffer/stream
    R->>R: Nạp snapshot vào dataset replica
    P-->>R: Gửi thay đổi phát sinh trong lúc sync
    R->>R: Áp dụng luồng write để theo kịp
    Note over R: Replica chuyển sang replication online
```

Trong cơ chế Redis truyền thống, snapshot được tạo qua RDB và có thể sử dụng cơ chế **disk-backed** hoặc **diskless replication** tùy phiên bản/cấu hình; không phải lúc nào primary cũng buộc ghi một file RDB thường trú xuống ổ trước khi gửi.

### 6.1. Những tài nguyên full sync tiêu tốn

| Tài nguyên | Áp lực có thể phát sinh |
|---|---|
| CPU | Snapshot/fork, serialization, load RDB, áp dụng backlog |
| Memory | Copy-on-write trong quá trình snapshot, replication buffer |
| Disk | Snapshot tạm, load RDB hoặc AOF/RDB hoạt động tùy cấu hình |
| Network | Gửi dataset có thể nhiều GB cho replica |
| Latency | Áp lực CPU/memory/network khiến request client chậm hơn |
| Thời gian replica chưa sẵn sàng | Replica phải tải và bắt kịp trước khi xem là fully synchronized |

Nếu dataset 20 GB và nhiều replica kết nối lại cùng lúc, full sync có thể tiêu thụ băng thông và bộ nhớ đáng kể. Không lấy việc máy có 20 GB Redis dataset làm bằng chứng 20 GB RAM là đủ để chịu mọi chi phí fork, buffers và client load.

### 6.2. Full sync có thể thay dữ liệu sẵn có ở replica

Replica không thực hiện merge từng record với dataset riêng cũ. Khi đồng bộ với primary khác, dữ liệu replica được thay bằng dataset upstream phù hợp. Vì thế:

- Không dùng một Redis instance đang giữ dữ liệu độc lập làm replica thử nghiệm.
- Trước khi đổi upstream, xác minh nguồn nào là source of truth.
- Không dùng `REPLICAOF NO ONE` và lại nối qua primary cũ tùy tiện trong tình huống split-brain.
- Ghi rõ quy trình backup/restore và validation key count/version sau resync.

## 7. Partial resynchronization: PSYNC, replication ID và offset

Full sync lại toàn bộ dataset sau một ngắt mạng ngắn sẽ rất tốn kém. Redis hỗ trợ **partial resynchronization** khi primary vẫn giữ đủ lịch sử các thay đổi replica đã bỏ lỡ.

### 7.1. Replication ID và replication offset

Redis gắn luồng nhân bản với **replication ID** và **offset**:

- Replication ID định danh lịch sử dữ liệu của một primary theo cơ chế replication.
- Offset biểu thị vị trí đã xử lý trong luồng dữ liệu replication.
- Replica biết lịch sử và offset đã nhận/xử lý, có thể yêu cầu phần còn thiếu.

Sơ đồ:

```text
Primary stream:    [ ... A B C D E F G H I ... ]
                               ^
                         Replica có đến D

Replica reconnect -> PSYNC replication-id offset(D)
Primary còn E..I trong backlog -> chỉ gửi phần E..I
```

Nếu replication ID không tương thích hoặc dữ liệu còn thiếu không nằm trong backlog, Redis có thể phải làm **full synchronization**.

### 7.2. Replication backlog là gì?

Backlog là vùng đệm của primary giữ một phần các byte gần đây của replication stream nhằm hỗ trợ partial resync. Một số cấu hình liên quan:

```conf
repl-backlog-size 16mb
repl-backlog-ttl 3600
```

Đây là giá trị **minh họa**, không phải kích thước tối ưu chung:

- `repl-backlog-size`: dung lượng backlog giữ thay đổi gần đây.
- `repl-backlog-ttl`: thời gian primary có thể giữ backlog sau khi không còn replica kết nối, tùy hành vi cấu hình/phiên bản; đặt 0 có thể khiến backlog không được giải phóng vì thời gian.

Backlog không phải persistent event log cho ứng dụng và không thay thế Redis Streams. Nó phục vụ protocol replication.

### 7.3. Ước tính cửa sổ có thể partial sync

Nếu workload tạo trung bình `W` byte replication stream mỗi giây và backlog hiệu dụng có `B` byte, thời gian phủ xấp xỉ:

\[
T \approx \frac{B}{W}
\]

Ví dụ:

```text
Backlog B = 64 MiB = 67.108.864 byte
Write stream W ≈ 4 MiB/s = 4.194.304 byte/s
T ≈ 16 giây
```

Nếu replica mất kết nối 30 giây trong khi primary ghi đều 4 MiB/s, backlog 64 MiB có thể **không đủ** phần thiếu ⇒ full sync. Đây chỉ là ước tính: workload burst, protocol framing, cấu trúc buffer, backlog lifecycle và topology làm thời gian thực tế khác đi.

**Không tăng backlog tùy tiện** để tránh full sync bằng mọi giá; backlog tốn RAM trên primary. Cần đo tốc độ write replication, độ dài disconnect thường gặp và memory headroom.

### 7.4. Vì sao replication ID có thể đổi?

Một lần failover/promotion có thể tạo lịch sử primary mới với replication ID mới. Redis duy trì cơ chế nhận diện các lịch sử hợp lệ để tăng khả năng partial resync trong một số tình huống; không được giả định một ID tồn tại vĩnh viễn.

Nếu replica tìm tới một primary không chia sẻ lịch sử phù hợp, Redis phải đồng bộ lại. Trong incident, cần theo dõi **ID, offset, upstream và failover event** cùng nhau, không chỉ so số offset trần giữa hai primary khác nhau.

## 8. Trạng thái replica đang kết nối, đồng bộ hay bị mất liên kết

Một replica có thể đi qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Standalone
    Standalone --> Connecting: REPLICAOF host port
    Connecting --> FullSync: PSYNC full resync
    Connecting --> PartialSync: Có backlog phù hợp
    FullSync --> Online: Nạp snapshot + áp dụng writes
    PartialSync --> Online: Áp dụng delta
    Online --> Disconnected: Network/upstream fail
    Disconnected --> Connecting: Reconnect/retry
    Online --> Standalone: REPLICAOF NO ONE
```

Trong lúc sync hoặc mất link, replica có thể vẫn trả các lệnh đọc với dữ liệu cũ hoặc từ chối một số lệnh tùy `replica-serve-stale-data`, trạng thái và phiên bản Redis. Vì vậy **một GET thành công không đủ** để chứng minh replica đã nhận dữ liệu mới.

### 8.1. Khác nhau giữa tình trạng TCP và độ mới dữ liệu

| Quan sát | Có thể suy ra | Không thể suy ra |
|---|---|---|
| `PING` trả PONG | Redis process reachable | Replica đã sync xong |
| `master_link_status:up` | Link tới upstream đang up | Offset đã bằng nhau tại mọi thời điểm |
| `master_sync_in_progress:0` | Không đang full sync theo trạng thái INFO | Không còn replica lag |
| Replica `GET` trả value | Đang có dataset để đọc | Value mới nhất so primary |
| Primary `connected_slaves:1` | Một replica kết nối theo INFO | Replica đã bền vững giữ mọi write |
| `WAIT` trả một số replica | Số replica ACK trong phạm vi lệnh | Không bảo đảm không mất data qua mọi failover |

Phải kết hợp nhiều tín hiệu và kiểm tra ở tầng ứng dụng với version/timestamp theo nhu cầu nhất quán.

## 9. Quan sát thực tế bằng INFO replication và ROLE

Hai lệnh quan trọng nhất để xem topology:

```bash
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

Không cần đọc file cấu hình của Redis khác để biết vai trò **runtime** của server: `INFO replication` và `ROLE` trả thông tin server đang chạy. Tuy nhiên, chúng không thay thế cấu hình triển khai vì server có thể đã được đổi vai trò bằng lệnh động.

### 9.1. INFO replication ở primary

Đầu ra ví dụ **minh họa**, không phải kết quả lab đã thực thi:

```text
# Replication
role:master
connected_slaves:1
slave0:ip=127.0.0.1,port=16380,state=online,offset=125000,lag=0
master_failover_state:no-failover
master_replid:34aa...example...
master_replid2:0000000000000000000000000000000000000000
master_repl_offset:125000
second_repl_offset:-1
repl_backlog_active:1
repl_backlog_size:16777216
repl_backlog_first_byte_offset:1
repl_backlog_histlen:125000
```

Tên trường legacy `connected_slaves` và `slave0` thường vẫn xuất hiện ở Redis dù bài học gọi vai trò là replica.

| Trường | Ý nghĩa |
|---|---|
| `role:master` | Server hiện là primary (tên giao thức legacy) |
| `connected_slaves` | Số replica đang kết nối tới primary |
| `slave0:state=online` | Tình trạng replica được primary nhìn thấy |
| `slave0:offset=...` | Offset replica đã báo cho primary |
| `slave0:lag=...` | Độ trễ ACK/heartbeats theo thước đo của Redis, đơn vị giây |
| `master_replid` | ID lịch sử replication hiện hành |
| `master_repl_offset` | Offset hiện hành của luồng replication |
| `repl_backlog_active/size/histlen` | Trạng thái/dung lượng/lịch sử backlog |

Không lấy `lag=0` suy ra “replica chính xác đến từng command tại đúng cùng thời điểm đọc metric”. Lag trong INFO thể hiện nhịp ACK/connection trong điều kiện mẫu; đó **không phải cận nhất quán tuyến tính** cho mọi read.

### 9.2. INFO replication ở replica

Đầu ra minh họa:

```text
# Replication
role:slave
master_host:127.0.0.1
master_port:16379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:125000
slave_repl_offset:125000
slave_priority:100
slave_read_only:1
connected_slaves:0
```

| Trường | Ý nghĩa |
|---|---|
| `role:slave` | Replica, không phải primary |
| `master_host/port` | Upstream Redis đang theo |
| `master_link_status` | Link đến upstream up/down |
| `master_last_io_seconds_ago` | Thời gian kể từ lần giao tiếp I/O gần đây |
| `master_sync_in_progress` | Có đang đồng bộ snapshot ban đầu không |
| `slave_repl_offset` | Offset replica đang theo dõi |
| `slave_read_only` | Replica có được cấu hình từ chối ghi client |
| `slave_priority` | Độ ưu tiên ứng viên failover theo cơ chế điều phối tương ứng |

Các field có thể thay đổi theo Redis version và cơ chế replication; đừng viết code Java parse `INFO` bằng vị trí dòng cố định. Dùng key names và kiểm tra field vắng mặt.

### 9.3. Lệnh ROLE

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

`ROLE` trả một RESP array. Trên primary, phần tử đầu là `master`, tiếp theo là offset và thông tin replicas; trên replica, phần tử đầu thường là `slave`, tiếp theo là upstream host/port, trạng thái connection và offset.

**Khi viết client Java**, cần map reply array đúng kiểu; nếu chỉ cần biết một server có vai trò gì, `ROLE` là giao diện ngắn gọn. Nếu cần điều tra mất kết nối/backlog, `INFO replication` có nhiều trường chi tiết hơn.

### 9.4. Ước lượng lag từ offset

Ở cùng một lịch sử replication (cùng replication ID tương thích), chênh lệch:

\[
\Delta_{\mathrm{bytes}}
=\max(0,\ \text{masterReplOffset}-\text{replicaReplOffset})
\]

có thể dùng làm tín hiệu replica còn thiếu khoảng bao nhiêu **byte của replication stream**. Đây không phải số Redis keys hoặc số business events còn thiếu. Nếu primary thay history/ID qua failover, không so trực tiếp offsets thiếu context.

Ví dụ:

```text
Primary offset = 17.000.000
Replica offset = 16.500.000
Difference      = 500.000 replication bytes
```

Không được suy ra còn đúng 500.000 byte **data values** hoặc đúng 500.000 thao tác SET. Replication stream có protocol framing, command effects và overhead riêng. Quan trọng hơn, một offset bắt kịp tại một thời điểm không tạo guarantee replica sẽ bắt kịp ở mọi read sau đó.

## 10. Cấu hình và bảo mật đường replication

Trong môi trường thật, primary/replica thường chạy trên nhiều host, qua network có firewall, ACL, TLS và automation. Cấu hình đúng không chỉ là nhập đúng IP.

### 10.1. Cấu hình replicaof bằng hostname

```conf
replicaof redis-primary.internal 6379
replica-read-only yes
```

Hostname phải được replica resolve, cổng phải reachable, Redis primary phải bind đúng interface và ACL/protected-mode cho phép kết nối replication.

Một lỗi phổ biến khi dùng Docker/Kubernetes:

```text
Replica container:
    replicaof 127.0.0.1 6379    # SAI nếu primary chạy container khác
```

Vì `127.0.0.1` trỏ đến **container replica**, không phải container primary. Thay bằng DNS/service endpoint phù hợp, có chiến lược khi primary failover/đổi địa chỉ.

### 10.2. AUTH và ACL cho replication

Khi upstream primary yêu cầu xác thực, replica cần credentials để đăng nhập trước khi đồng bộ. Redis cung cấp tùy chọn:

```conf
# Minh họa tên directive. Không ghi secret thật vào tài liệu.
masteruser repl_user
masterauth <secret-from-secret-manager>
```

`masteruser` chỉ định ACL username ở upstream, `masterauth` là password để xác thực replication link. Với những phiên bản/cấu hình Redis cũ chỉ dùng password default user, cơ chế có thể khác.

**Không commit thông tin mật thật** vào Git, log hoặc ví dụ command CLI. Trong production, secret được provision qua Secret Manager/config quản trị an toàn; kiểm soát quyền file và rotate có kế hoạch. Tài khoản replication cần đúng quyền theo tài liệu phiên bản, không dùng tài khoản admin ứng dụng không cần thiết.

### 10.3. TLS và mạng

Redis có thể bảo vệ kết nối bằng TLS, nhưng cần cấu hình **đường replication cũng sử dụng TLS** khi chính sách mạng yêu cầu (các tùy chọn như `tls-replication` thuộc cấu hình Redis hỗ trợ TLS).

Checklist:

1. Replica resolve đúng hostname primary.
2. Firewall/security group cho phép kết nối cần thiết, không mở Redis công khai internet.
3. TLS và chứng chỉ phù hợp nếu kết nối vượt ranh giới trust.
4. Replication user/password đúng và có quyền cần thiết.
5. Client traffic và replication traffic được giới hạn phù hợp với network capacity.
6. Khi primary di chuyển, routing/DNS/Sentinel/Cluster cập nhật nhất quán.

### 10.4. replica-announce-ip và replica-announce-port

Khi replica chạy sau NAT/container network, primary có thể nhìn thấy địa chỉ/port không hữu ích cho client hoặc failover coordinator. Redis có cấu hình:

```conf
replica-announce-ip 10.0.1.20
replica-announce-port 6379
```

Các giá trị là **ví dụ**. Chúng cung cấp địa chỉ replica tự quảng bá trong thông tin topology. Không bật vô điều kiện nếu không có nhu cầu NAT/container và đường network rõ ràng. Việc announce không thay thế cấu hình bind, TLS hay mở firewall.

### 10.5. Nguy cơ khi để replica có thể ghi

Redis có cấu hình:

```conf
replica-read-only yes
```

Đây là lựa chọn mặc định, bảo vệ khỏi client vô tình ghi vào replica. Có thể đặt `replica-read-only no` trong những trường hợp chuyên biệt, nhưng **không nên dùng** để xây multi-primary: những ghi local trên replica có thể bị xóa/ghi đè khi replication sync hoặc thay topology.

Các ứng dụng bình thường phải xem replica là **read-only, có thể stale**. Muốn ghi, route tới primary qua client/điều phối.

## 11. Đọc từ replica: scale đọc nhưng phải hiểu consistency

Tác dụng phổ biến của replica là phân tán read traffic. Ví dụ:

```text
             Java API
              /    \\
         writes     reads (stale OK)
           |          |
           v          v
         Primary   Replica pool
```

Điều cần phân biệt:

- **Load balancing đọc**: client chọn một replica khỏe để GET/ZRANGE/HGET.
- **Read-your-writes**: ngay sau SET, cùng request phải thấy giá trị mới.
- **Monotonic reads**: request sau không được thấy dữ liệu cũ hơn phiên bản đã thấy.
- **Strong consistency**: mọi read phản ánh một thứ tự giao dịch duy nhất tại cùng thời điểm.

Redis replica bất đồng bộ **không tự cung cấp** các đặc tính mạnh này cho đọc từ replica. Ứng dụng phải chọn tuyến dữ liệu theo yêu cầu.

### 11.1. Read-your-writes

Ví dụ:

```text
POST /profile
   -> HSET profile:42 nickname "An"  (primary OK)
GET /profile
   -> HGET profile:42 nickname       (replica có thể vẫn là "A")
```

Giải pháp thực dụng:

1. Trong request vừa ghi, đọc lại từ primary.
2. Với client/session cần monotonic read, tiếp tục pin đọc primary trong một khoảng hoặc giữ version fence.
3. Nếu chọn đọc replica, kiểm tra version của record thay vì tin rằng delay luôn nhỏ.
4. Với dữ liệu không cần mới tuyệt đối (blog list, số liệu dashboard), chấp nhận stale và công bố giới hạn.

Không dựa vào một `Thread.sleep(100)` cố định trong Java để “đảm bảo replica đã theo kịp”; độ trễ replication phụ thuộc tải, mạng và failover.

### 11.2. Version fence ở tầng ứng dụng

Giả sử Hash chứa:

```text
profile:42
  nickname  -> "An"
  version   -> 7
```

Nếu một request đã commit version 7, nhưng replica trả version 6, ứng dụng có thể:

- đọc lại primary;
- retry replica với budget nhỏ;
- dùng cached response version 7 đã giữ trong request;
- hoặc trả lỗi có kiểm soát nếu không thể cung cấp kết quả đủ mới.

**Điều kiện:** version phải được cập nhật **cùng với dữ liệu** theo hợp đồng nguyên tử (HSET nhiều field hoặc script nếu cần), và phải có nguồn hợp lệ để so. Một timestamp hệ thống local không phải luôn là version tăng đơn điệu giữa các node.

### 11.3. Replica stale khi mất link

Redis có tùy chọn `replica-serve-stale-data`. Thông thường replica có thể tiếp tục trả các read từ dataset có sẵn trong lúc mất upstream. Nếu đặt `no`, Redis hạn chế nhiều lệnh đọc khi không kết nối/sync, để giảm nguy cơ ứng dụng tưởng dữ liệu là mới.

```conf
replica-serve-stale-data yes
```

**Giữ mặc định hay đổi sang no phụ thuộc mục tiêu**: hệ cần availability đọc có thể chấp nhận stale; hệ ưu tiên không trả state cũ có thể chọn fail-closed. Đặt `no` không biến replica thành strong-consistent; nó chỉ ảnh hưởng cách phục vụ khi replica không bắt kịp/không nối upstream theo cơ chế Redis.

### 11.4. TTL và dữ liệu hết hạn trên replica

Primary thường chịu trách nhiệm quyết định xóa key hết TTL và truyền hiệu ứng xóa sang replica. Replica theo dõi metadata thời gian hết hạn và có logic để **không trả key đã hết hạn** trong nhiều tình huống đọc, nhưng không nên coi điều này là bằng chứng mọi trạng thái liên quan TTL đều có consistency như primary.

Thời gian máy chủ, network delay và trạng thái replica lúc failover ảnh hưởng hành vi hết hạn. Đối với session/permission expiry cần tính đúng, nên kiểm tra điều kiện thời gian ở tầng auth hoặc nguồn có bảo đảm phù hợp, không phụ thuộc duy nhất read replica.

## 12. WAIT: yêu cầu số replica ACK, không biến Redis thành fully synchronous

Redis hỗ trợ:

```text
WAIT numreplicas timeout
```

- `numreplicas`: số replica mong muốn đã nhận những write trước đó của client.
- `timeout`: thời gian chờ tối đa tính bằng **mili-giây** trong ngữ cảnh lệnh thông thường.
- Kết quả là **số replica thực tế** đã ACK đến mức offset cần thiết khi trả lời.

Ví dụ:

```bash
redis-cli -p 16379 SET lab:repl:wait:key value
redis-cli -p 16379 WAIT 1 1000
```

**Cảnh báo quan trọng:** `WAIT` theo dõi các write trước đó **trên cùng connection của client**. Hai lần gọi `redis-cli` độc lập như trên sử dụng **hai TCP connections khác nhau**, nên **không phải demo đúng** bảo đảm WAIT theo sau SET của một client. Muốn thử chuẩn, chạy hai command trong cùng một session `redis-cli -p 16379` hoặc dùng một Java connection có trạng thái liên tục:

```text
redis-cli -p 16379
127.0.0.1:16379> SET lab:repl:wait:key value
OK
127.0.0.1:16379> WAIT 1 1000
(integer) 1
```

Kết quả 1 là ví dụ khi có replica ACK kịp; thực tế có thể là 0 nếu replica offline hoặc timeout. Phải **kiểm tra số trả về**, không giả định Redis ném lỗi nếu không đạt số replica mong muốn.

### 12.1. WAIT làm được gì?

Giúp client đợi đến khi **ít nhất N replica ACK** các write trước đó trên cùng connection (tùy offset/hợp đồng Redis). Nó có thể giảm rủi ro write vừa được ACK ở primary nhưng chưa replica nào nhận trước khi primary hỏng.

### 12.2. WAIT không làm được gì?

- Không bảo đảm write đã được fsync bền vững trên mọi replica.
- Không tự chọn primary mới/failover.
- Không bảo đảm **sau mọi kiểu failover** write không mất.
- Không tạo transaction giữa Redis và database khác.
- Không biến read từ mọi replica thành linearizable.
- Không giải quyết retry khi client timeout giữa SET và WAIT.

Nếu hệ thống cần an toàn cao hơn với AOF, một số phiên bản Redis có `WAITAOF` (Redis 7.2+), nhưng điều kiện version/persistence và đáp ứng nghiệp vụ cần được kiểm tra riêng. Cả WAIT/WAITAOF đều không biến Redis thành hệ database giao dịch phân tán đầy đủ.

### 12.3. Chờ replica và tail latency

Nếu mỗi request chờ một hoặc hai ACK, p95/p99 của API có thể tăng khi replica lag hoặc mạng chậm. Cần đặt thời gian chờ hợp với budget, và quyết định:

```text
Nếu WAIT trả ít hơn yêu cầu:
  - Trả lỗi/chưa xác nhận?
  - Cảnh báo nhưng chấp nhận write đã chạy?
  - Dùng workflow reconcile theo source of truth?
```

**Không được retry write không idempotent vô điều kiện** sau khi WAIT trả 0: write trên primary có thể đã thành công, chỉ chưa có đủ ACK.

## 13. min-replicas-to-write: giới hạn khả năng ghi khi replica không đủ khỏe

Primary có các cấu hình liên quan:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Ví dụ này yêu cầu ít nhất một replica được xem là đủ khỏe theo ngưỡng lag thì primary mới **cho phép write** (theo điều kiện Redis áp dụng). Nếu không có đủ replica đáp ứng điều kiện, primary có thể từ chối write với lỗi kiểu `NOREPLICAS`.

### 13.1. Tác dụng và giới hạn

| Điều kiện | Tác động |
|---|---|
| Có đủ replica khỏe | Primary tiếp tục nhận write |
| Không đủ replica khỏe | Primary có thể chặn write để hạn chế rủi ro |
| Replica ACK rồi failover xảy ra | Không mặc định bảo đảm durability tuyệt đối |
| Network partition giữa primary và replicas | Có thể ưu tiên an toàn hơn nhưng giảm write availability |

Đây là **guard dựa trên tình trạng replication** chứ không phải two-phase commit. Nó không yêu cầu mỗi write phải được mọi replica xác nhận đồng bộ trước khi trả OK.

### 13.2. Chọn availability hay giảm rủi ro mất dữ liệu

Ví dụ dịch vụ cache:

- Nếu replica tạm mất 5 phút, vẫn cho phép write primary có thể là lựa chọn chấp nhận được vì cache tái dựng được.

Ví dụ hạn mức/điểm thưởng:

- Nếu nguy cơ mất write sau failover gây lỗi đáng kể, có thể muốn hạn chế write khi không có replica đủ khỏe, hoặc quan trọng hơn là dùng nguồn giao dịch chính.

**Không bật giới hạn trên mà không dự báo tác động lỗi ghi** khi replica bảo trì hoặc mất mạng. Cấu hình phải phù hợp SLO/RPO/RTO và được thử trên môi trường không có dữ liệu production.

## 14. Replica read-only khác lệnh READONLY của Redis Cluster

Có hai thuật ngữ dễ nhầm:

1. `replica-read-only yes`: **cấu hình của một Redis replica**, ngăn client ghi trực tiếp lên replica trong mô hình replication.
2. `READONLY`: **Redis Cluster command** cho phép connection được phục vụ các lệnh đọc trên replica node theo quy tắc slot/routing của Cluster.

Không phải cứ gửi `READONLY` trên Redis standalone thì bạn đã thay đổi `replica-read-only`. Ngược lại, cấu hình replica cho phép ghi local không tự thay đổi routing slot ở Cluster.

### 14.1. Tại sao không nên disable replica-read-only?

Giả sử replica có snapshot cache được primary nhân bản. Nếu một Java client nhầm địa chỉ và ghi local lên replica:

```text
Primary value: "A"
Replica local write: "B"
Re-sync từ primary -> value có thể trở về "A"
```

Hai hệ sẽ có trạng thái khó giải thích cho đến khi sync. Thay vì cho write local, sửa client routing và thông báo lỗi/readiness.

### 14.2. Replica không phải nơi xử lý side effect

Không chỉ SET: những command “đọc” mà thực tế có tác động phụ, script viết dữ liệu hoặc một Redis Function có write cũng không nên gửi tới replica read-only. Redis cung cấp các cơ chế script/function read-only trong phiên bản phù hợp, nhưng ứng dụng vẫn phải tính đến stale data.

## 15. Khi primary lỗi: những gì REPLICAOF tự làm và không làm

Giả sử primary tại 16379 chết:

```text
Primary :16379  X unavailable
Replica :16380  -> upstream link down
```

Replica có thể:

- ghi nhận `master_link_status:down`;
- cố kết nối lại upstream;
- tiếp tục phục vụ các read theo cấu hình stale-data;
- giữ bản sao dữ liệu cuối cùng nó đã nhận.

Replica **không tự quyết định** trở thành primary chỉ vì một client Java nhận timeout. Nếu người vận hành chạy:

```bash
redis-cli -p 16380 REPLICAOF NO ONE
```

thì đó là một thao tác **promotion thủ công**. Phải xác định:

1. Primary cũ thực sự không còn nhận ghi, hay chỉ đang bị partition?
2. Replica được chọn có dữ liệu mới nhất trong nhóm?
3. Các replica khác sẽ theo primary mới như thế nào?
4. Clients sẽ phát hiện/chuyển endpoint ghi ra sao?
5. Nếu primary cũ quay lại, làm sao tránh nó tiếp tục nhận write?

**Không dùng promotion tự động theo từng request** khi gặp lỗi kết nối: đây là cách tạo split-brain rất dễ dàng.

### 15.1. Sentinel và Cluster làm gì thêm?

| Môi trường | Vai trò điều phối |
|---|---|
| Primary + replica cấu hình REPLICAOF thuần | Replication; không tự failover |
| Redis Sentinel | Theo dõi primary, quorum/quyết định failover và reconfigure replicas |
| Redis Cluster | Phân phối hash slots theo nhiều primaries, có replicas và failover trong Cluster |
| Managed Redis service | HA/failover theo hợp đồng và đặc tính của nhà cung cấp |

Sentinel/Cluster không xóa hoàn toàn replication lag hoặc mất write trong mọi network partition. Cần thiết kế client topology discovery, retry, idempotency và RPO thực tế.

### 15.2. Thao tác failover không đồng nghĩa reconcile hai nhánh write

Sau một failover:

```text
Primary cũ ghi value X nhưng chưa replica nào nhận
Replica mới promote với value Y
```

Khi primary cũ được đưa lại vào cụm như replica của primary mới, dữ liệu riêng từng có trên primary cũ có thể bị thay thế theo nguồn dữ liệu mới. Không có phép merge tự động cho mọi ghi phân kỳ. Với sự kiện quan trọng, phải dựa vào transaction/outbox/event log và reconciliation từ nguồn có thẩm quyền.

## 16. Replication khác persistence và backup

Ba khái niệm:

- **Replication**: giữ bản sao sống của dataset trên một Redis server khác.
- **Persistence**: lưu dữ liệu Redis ra disk bằng RDB/AOF theo cấu hình.
- **Backup**: lưu các bản sao có retention và khả năng khôi phục khi lỗi vận hành/mất dữ liệu.

| Tình huống | Replication có bảo vệ hoàn toàn? |
|---|---|
| Primary host chết, replica đã nhận đủ write | Giúp dịch vụ có bản sao để failover |
| Client xóa nhầm key trên primary | **Không**: DEL cũng được nhân bản |
| Ứng dụng ghi dữ liệu sai | **Không**: dữ liệu sai được nhân bản |
| Primary/replica đều chịu ransomware/lỗi cấu hình | **Không** |
| Replica lag, primary chết trước khi replica nhận write | **Không** |
| Cần khôi phục dữ liệu về một thời điểm trước | **Không** chỉ bằng live replication |

**Replication không phải backup.** Các lệnh `DEL`, `FLUSHDB` hoặc hỏng dữ liệu logic có thể được nhân bản sang mọi replica rất nhanh. Muốn khả năng phục hồi, cần backup/AOF/RDB policy và kiểm thử restore.

### 16.1. RDB/AOF và nguy cơ cùng lúc mất dữ liệu

Nếu primary không có persistence và mất toàn bộ dataset sau restart, rồi replica kết nối lại và đồng bộ **dataset trống** từ primary, bản sao ở replica có thể bị xóa theo dữ liệu upstream. Đây là tình huống nguy hiểm khi primary tự động restart rỗng rồi rejoin topology.

Không biến “có replica” thành lý do tắt toàn bộ persistence trên cả primary và replicas trong hệ chứa dữ liệu quan trọng. Hãy thiết kế restart/failover coordinator, persistence và backup bảo đảm tránh lan truyền dataset rỗng.

### 16.2. Replication và TTL

Thông tin TTL được nhân bản theo cơ chế Redis và primary thường phát hành các hiệu ứng xóa khi key hết hạn để replica đồng bộ trạng thái. Khi promote replica, replica mới đảm nhiệm vai trò primary và có trách nhiệm hết hạn/xóa key theo cách của primary.

Điều này giúp giữ semantics TTL nhưng **không biến toàn bộ expiry event thành event log bền vững**. Các ứng dụng cần lịch sử chính xác của key hết hạn phải có nguồn sự kiện khác; keyspace notifications/PubSub cũng không bảo đảm delivery trong lúc offline.

## 17. Java/Lettuce: tách rõ cổng ghi primary và đọc replica

Trong ứng dụng Java, cần tránh một kiểu bug rất thực tế: sử dụng chung một danh sách Redis endpoints và **random load-balance mọi lệnh**, khiến `SET` hoặc Redis Functions có ghi bị gửi nhầm vào replica read-only.

Thiết kế nên đặt ranh giới API:

```text
WritePort  --> active primary endpoint
ReadPort   --> primary hoặc read-replica pool theo consistency policy
Monitor    --> ROLE / INFO / health / topology discovery
```

Với standalone lab hai instance cố định, có thể minh họa bằng Lettuce:

### 17.1. Java code trên hai connection riêng

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class ReplicationReadDemo {
    public static void main(String[] args) {
        RedisClient primaryClient =
                RedisClient.create("redis://127.0.0.1:16379");
        RedisClient replicaClient =
                RedisClient.create("redis://127.0.0.1:16380");

        try (StatefulRedisConnection<String, String> primary =
                     primaryClient.connect();
             StatefulRedisConnection<String, String> replica =
                     replicaClient.connect()) {

            // Ghi vào primary; không gửi SET/HSET tới replica.
            String reply = primary.sync().set("lab:repl:java:course", "v2");
            System.out.println("primary SET => " + reply);

            // Read-your-writes: đọc primary sau khi vừa ghi.
            String fresh = primary.sync().get("lab:repl:java:course");
            System.out.println("primary GET => " + fresh);

            // Replica đọc cho báo cáo/cache chấp nhận stale.
            String possiblyStale =
                    replica.sync().get("lab:repl:java:course");
            System.out.println("replica GET => " + possiblyStale);
        } finally {
            replicaClient.shutdown();
            primaryClient.shutdown();
        }
    }
}
```

**Điều kiện:** Redis lab ở 16379 và 16380 đã được cấu hình như phần 5; project có dependency Lettuce tương thích. Kết quả replica GET có thể là `null` hoặc `v2` nếu nó chưa/đã nhận write tại thời điểm đọc. Không viết test kiểu “replica bắt buộc thấy v2 ngay sau SET”.

**Chú ý quan trọng:** hai endpoint hardcoded chỉ thích hợp cho lab. Trong production có Sentinel/Cluster/managed failover, client phải theo **topology đang thay đổi** và phân định read/write theo vai trò hiện hành. Nếu primary chuyển sang host khác, kết nối cũ có thể trở thành replica; Java cần rediscovery/reconnect.

### 17.2. Tách contract ở tầng ứng dụng

```java
public interface RedisCourseStore {
    // Ghi vào primary; sau khi hoàn tất phải phát sinh version tăng.
    long publishVersion(String courseId, String content);

    // Luôn đọc từ primary hoặc nguồn đảm bảo read-your-writes.
    String getFresh(String courseId);

    // Có thể dùng replica và trả dữ liệu stale trong giới hạn policy.
    String getEventuallyConsistent(String courseId);
}
```

Đây là interface do ứng dụng **tự định nghĩa**, không phải method sẵn có của Lettuce. Mục tiêu là để reviewer nhìn rõ những API nào có thể đọc từ replica. Một số library hỗ trợ read preference như `ReadFrom.REPLICA_PREFERRED`; phải hiểu nó có thể fallback và không tạo strong consistency.

### 17.3. Ví dụ anti-pattern với permission

**Không nên:**

```text
revocation API:
   DELETE token:123 trên primary
   GET token:123 trên replica
   nếu vẫn tồn tại -> coi delete thất bại rồi cấp quyền lại
```

Replica có thể chưa áp dụng DEL. Với xác thực, token revocation và quyền truy cập, nên dùng đường đọc/ghi đủ nhất quán theo policy bảo mật; Redis replication không phải cơ chế authorization có consistency tuyệt đối.

### 17.4. WAIT trên đúng connection trong Java

Hợp đồng của một adapter theo Redis client:

```java
public interface ConfirmedPrimaryWritePort {
    record WriteAckResult(boolean primaryWriteSucceeded,
                          long acknowledgedReplicas) {}

    // SET và WAIT được thực thi tuần tự trên CÙNG primary connection.
    WriteAckResult writeThenWait(
            String key,
            String value,
            int requiredReplicas,
            long timeoutMillis);
}
```

Trong implementation:

1. Borrow một primary connection (không chuyển giữa các socket).
2. Gửi `SET` và kiểm tra reply.
3. Trên **chính connection đó** gọi `WAIT requiredReplicas timeoutMillis`.
4. Kiểm tra số replica thực tế trả về.
5. Release connection theo pool/client sau khi hoàn tất.

Đây là **port minh họa**, không khẳng định tên phương thức `wait...` cụ thể có trong mọi phiên bản Lettuce. Khi sử dụng Redis Cluster cần kiểm tra cách client giữ connection và routing của WAIT theo shard; không gửi WAIT tới node khác rồi kỳ vọng bảo đảm về write ban đầu.

### 17.5. Retry và trạng thái không rõ

Giả sử Java gửi `HINCRBY quiz:42:attempts 1` trên primary. Redis đã tăng, nhưng response bị mất do timeout. Nếu Java tự retry, counter có thể tăng **hai lần**.

Không được giải quyết bằng cách “đọc replica xem giá trị đã tăng chưa”: replica có thể stale. Nếu một request phải thực hiện đúng một lần, thiết kế request ID/idempotency ở nguồn giao dịch hoặc logic nguyên tử trên primary, kết hợp tái đối soát khi failover.

Redis replication sao chép **kết quả thay đổi**, không tự dedup HTTP requests hoặc Java retries.

## 18. Runbook: chẩn đoán replica bị mất kết nối

Khi replica không theo primary, đừng lập tức promote nó hoặc tăng timeout mù quáng. Một trình tự kiểm tra có thể là:

### Bước 1 — Xác nhận mình đang nhìn đúng instance

```bash
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16380 PING
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

Nếu Redis chạy nhiều host, thay host theo deployment. **Không** gửi lệnh thay đổi role trước khi xác nhận topology/source of truth.

### Bước 2 — Xem INFO replication của cả hai phía

```bash
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
```

Kiểm tra:

- Primary thực sự có `role:master`?
- Replica có đúng `master_host/master_port`?
- `master_link_status` đang `up` hay `down`?
- `master_sync_in_progress` có bằng 1?
- Primary nhìn thấy replica ở `connected_slaves` hay không?
- Offset/backlog và thời gian `master_last_io_seconds_ago` thay đổi thế nào?

### Bước 3 — Kiểm tra mạng/xác thực

Nếu link down:

- DNS/hostname/port của primary có reachable từ **host replica**?
- Firewall, network policy, NAT, container service discovery có thay đổi?
- Password/ACL `masteruser/masterauth` có hết hạn hoặc sai?
- TLS certificate/replication TLS có đúng cấu hình?
- Primary có đang restart/failover không?

Không dùng thông tin `PING` từ **máy phát triển cá nhân** thay cho kiểm tra kết nối từ chính host replica.

### Bước 4 — Phân biệt full sync hay partial sync

Nếu log và INFO cho thấy full resync liên tục:

- Backlog quá nhỏ so với write rate và thời gian mất mạng?
- Primary restart hoặc đổi replication history?
- Replica bị ngắt liên tục do giới hạn network/CPU/output buffer?
- RDB transfer/load thất bại do thiếu disk/memory?
- Deployment có quá nhiều replica đồng thời yêu cầu sync?

Nếu partial resync thành công sau disconnect ngắn, chỉ cần theo dõi catching-up và độ trễ read.

### Bước 5 — Đọc log/metrics có kiểm soát

Không đọc log của Redis production khi chưa có quyền. Trong môi trường vận hành thực, người quản trị có thể tra event log container/systemd/managed console để xác định:

```text
Connecting to MASTER ...
MASTER <-> REPLICA sync started
Partial resynchronization accepted
Full resync from master
MASTER <-> REPLICA sync finished with success
Connection with master lost
```

Các câu trên là **diễn giải log thường gặp**, không phải cam kết nguyên văn ở mọi phiên bản Redis. Kết hợp alert về replica link down, offset lag và full resync frequency.

### Bước 6 — Xác nhận ứng dụng trở lại bình thường

Sau khi upstream healthy:

1. Replica `master_link_status:up`.
2. Không còn full sync đang chạy.
3. Offset/lag tiến về bình thường theo workload.
4. Test một key lab mới được ghi primary rồi thấy trên replica trong budget.
5. Java client read/write route đúng; alert quay về trạng thái bình thường.
6. Không có một Redis instance cũ còn nhận ghi ngoài primary hiện hành.

**Khôi phục link chỉ là điều kiện kỹ thuật**. Nếu xảy ra failover với mất write hoặc split-brain, cần reconciliation dữ liệu nghiệp vụ theo nguồn có thẩm quyền.

## 19. Tối ưu hiệu năng và sizing replication

Replication chịu chi phí CPU, memory, network và persistence I/O. Một topology có nhiều replica không có nghĩa primary được “miễn phí” thêm năng lực.

### 19.1. Write amplification qua network

Giả sử primary phát trung bình `W=10 MiB/s` luồng replication, có 3 replica trực tiếp. Băng thông outbound payload trên primary có thể xấp xỉ:

\[
\text{outboundRate}\approx W\times3=30\ \text{MiB/s}
\]

Đây là phép tính sơ bộ **chưa tính protocol framing, ACK, snapshot full sync và TLS overhead**. Nếu cả ba replica cần full sync của dataset 50 GiB, traffic có thể tăng đột biến. Có thể dùng topology theo tầng/replica chain khi được thiết kế và benchmark rõ, nhưng nó tăng độ phức tạp và nguy cơ lag tích lũy.

### 19.2. Backlog và thời gian reconnect

Nếu ứng dụng ghi tăng từ 1 MiB/s lên 8 MiB/s nhưng vẫn giữ backlog 16 MiB:

```text
Trước: 16 MiB / 1 MiB/s ≈ 16 giây
Sau:   16 MiB / 8 MiB/s ≈ 2 giây
```

Chỉ cần mạng gián đoạn vài giây đã có thể khiến partial resync thất bại và phải full sync. Monitor:

- write rate/replication stream rate;
- backlog histlen và size;
- số full sync theo giờ;
- replication lag và disconnect duration;
- RDB transfer/load time;
- RSS memory, CPU, network throughput, disk I/O.

Không tăng `repl-backlog-size` vô hạn: memory primary có giới hạn và phải dành headroom cho clients, copy-on-write và buffers.

### 19.3. Replica phục vụ nhiều read làm đồng bộ chậm hơn

Một replica vừa phải:

- áp dụng replication stream;
- trả GET/HGET/ZRANGE cho nhiều client;
- quản lý memory/network;
- đôi khi persistence/snapshot.

Nếu CPU/network bị bão hòa, replica có thể chậm áp dụng dữ liệu, làm lag tăng. Khi read scale, đo **khả năng bắt kịp replication dưới tải đọc thực**. Một replica chuyên cho analytics query nặng có thể cần cấu hình/tài nguyên riêng thay vì dồn mọi read vào một replica.

### 19.4. Tránh full sync trong giờ cao điểm

Khi chuẩn bị thêm replica:

1. Ước lượng dataset size và thời gian truyền.
2. Kiểm tra memory/disk headroom trên primary và replica.
3. Giảm rủi ro nhiều replica cùng sync từ đầu một lúc.
4. Cân nhắc diskless replication phù hợp với version/hạ tầng.
5. Giám sát thời gian replica chuyển sang `online` và impact p99 latency.
6. Chỉ đưa replica vào read pool sau khi đồng bộ đủ khỏe.

Không lấy `PING PONG` làm health readiness cho replica mới vừa join; nó có thể đang tải snapshot hoặc chưa theo kịp.

## 20. Lựa chọn replication, Sentinel và Cluster cho ba kịch bản

### 20.1. Cache service nhỏ, có thể tái tạo dữ liệu

```text
Redis primary + 1 replica
Source of truth: database
```

Ưu tiên:

- Replica cho báo cáo/đọc stale OK.
- Có backup/configuration nếu muốn phục hồi nhanh.
- Nếu primary chết, có thể tái tạo cache hoặc dùng managed failover.
- Không đòi hỏi strong consistency cho mỗi cache GET.

Với workload rất nhỏ, một managed Redis có HA sẵn thường ít chi phí vận hành hơn tự xây hệ failover.

### 20.2. Ứng dụng học tập cần tăng availability

```text
        Java services
           |
         Sentinel/HA discovery
           |
    +---------------+
    | Active primary| -> Replica 1
    +---------------+ -> Replica 2
```

Quan trọng:

- Replica được đồng bộ qua `REPLICAOF` (trực tiếp hoặc hệ điều phối cấu hình).
- Sentinel/managed HA theo dõi và chọn primary mới.
- Java client tự tìm primary hiện tại, xử lý reconnect.
- SLO ghi/đọc và rủi ro mất write còn cần kiểm chứng.

### 20.3. Dataset và QPS vượt một primary

Nếu một server không đủ RAM/CPU và một keyspace cực lớn:

```text
Redis Cluster
  Slot group A: Primary A + Replica A1
  Slot group B: Primary B + Replica B1
  Slot group C: Primary C + Replica C1
```

Ở đây:

- **Sharding** chia keyspace/slots giữa nhiều primary.
- **Replication** sao chép dữ liệu của từng primary cho các replica thuộc shard ấy.
- **Failover** được điều phối theo thuật toán Cluster.

Thêm 10 replica cho một primary **không chia đều dataset** và không tăng write throughput cho một hot key. Nếu nóng ở một key, cần thiết kế lại key/data model; replication chỉ có thể giúp phân tải read traffic trong giới hạn.

### 20.4. Khác biệt với Redis Streams

Streams giữ **event history** theo key và có consumer groups; replication sao chép Stream key từ primary sang replica. Khi primary mất write chưa được replica nhận, ngay cả Stream entry cũng có nguy cơ mất nếu không được bảo vệ theo yêu cầu durability.

Redis Streams giải bài toán **job delivery/replay trong dataset**, còn replication giải bài toán **bản sao dataset giữa server**. Hai tính năng bổ sung nhau, không thay nhau.

## 21. Bài thực hành theo tình huống

Tất cả ví dụ bên dưới là **mô phỏng hoặc lệnh dành cho Redis lab hai cổng 16379/16380**, không được áp dụng ngay lên máy chứa dữ liệu thật. Không tạo thêm file trong phạm vi bài học này; người học có thể thực hiện khi có môi trường riêng theo hướng dẫn.

### Bài 1 — Phân biệt primary và replica bằng ROLE

Khi hai server đã chạy:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

**Yêu cầu:** giải thích phần tử đầu của mỗi reply và vì sao có thể gặp các từ `master`/`slave` trong giao thức dù giáo trình dùng primary/replica.

**Đáp án định hướng:** primary trả role `master`, replica trả `slave` trong giao thức truyền thống. Đây là tên tương thích Redis API, không phải lỗi cấu hình hoặc bằng chứng có thêm topology khác.

### Bài 2 — Thiết lập replica bằng REPLICAOF

Giả sử cả hai server lab được khởi động độc lập, chưa có quan hệ nhân bản:

```bash
redis-cli -p 16380 REPLICAOF 127.0.0.1 16379
redis-cli -p 16380 INFO replication
```

**Yêu cầu:** xác định lệnh cần chạy trên máy nào, vì sao reply OK chưa chứng minh full sync đã hoàn tất, và điều gì có thể xảy ra với dataset cũ của server 16380.

**Đáp án:** gửi tới server muốn làm replica (16380). Redis cần kết nối và đồng bộ; khi full sync dataset của replica có thể được thay thế bằng bản sao từ primary. Không sử dụng server chứa dữ liệu riêng để thử.

### Bài 3 — Kiểm chứng write primary/read replica

```bash
redis-cli -p 16379 SET lab:repl:ex3 hello
redis-cli -p 16380 GET lab:repl:ex3
redis-cli -p 16380 SET lab:repl:ex3 local-write
```

**Yêu cầu:** giải thích lý do GET replica có thể nhất thời chưa thấy `hello`, và lệnh SET gửi replica thường nhận kết quả gì.

**Đáp án:** dữ liệu được nhân bản bất đồng bộ, nên GET có thể stale. Replica mặc định read-only từ chối SET; Java nên route lệnh ghi tới primary.

### Bài 4 — Theo dõi Hash và TTL

```bash
redis-cli -p 16379 HSET lab:repl:ex4 name Redis level 1
redis-cli -p 16379 EXPIRE lab:repl:ex4 60
redis-cli -p 16380 HGETALL lab:repl:ex4
redis-cli -p 16380 TTL lab:repl:ex4
```

**Yêu cầu:** mô tả vì sao TTL trên replica giảm theo thời gian và vì sao không thể dùng một lần TTL/GET trên replica làm bằng chứng replica hoàn toàn đồng bộ.

**Đáp án:** TTL là metadata key được replication đồng bộ, nhưng trạng thái đọc có thể cũ khi replica lag, lúc full sync hoặc network down. Kiểm tra thêm link/offset.

### Bài 5 — Partial resync cần bao nhiêu backlog?

Một primary tạo replication stream 4 MiB/s, backlog 64 MiB. Replica mất mạng 10 giây rồi reconnect.

\[
T\approx64/4=16\ \text{giây}
\]

**Yêu cầu:** partial sync có khả năng thành công không? Nếu ngắt 30 giây thì sao?

**Đáp án:** với write rate ổn định, 10 giây thường nằm trong cửa sổ lý thuyết 16 giây, **có thể** partial resync nếu replication ID/history hợp lệ và backlog chưa bị mất. 30 giây có thể vượt backlog và buộc full sync. Không coi T là guarantee vì write bursts/offset/lifecycle có thể khác.

### Bài 6 — Đọc INFO replication

Cho dữ liệu minh họa:

```text
Primary:
  connected_slaves:1
  master_repl_offset:900000
  slave0:state=online,offset=850000,lag=1

Replica:
  master_link_status:up
  master_sync_in_progress:0
  slave_repl_offset:850000
```

**Yêu cầu:** replica online có nghĩa đã đồng bộ đầy đủ không? Chênh lệch offset là bao nhiêu? Có thể tự chuyển chênh lệch thành “số write thiếu” không?

**Đáp án:** chênh lệch 50.000 byte trong luồng replication (theo các offset cùng lịch sử); online/link up không bảo đảm không lag. Không suy ra số lệnh write/event còn thiếu.

### Bài 7 — Read-your-writes

Một Java request:

```text
HSET profile:42 nickname "Mai" trên primary
HGET profile:42 nickname từ replica ngay lập tức
```

**Yêu cầu:** nếu app phải trả nickname mới chắc chắn cho chính người vừa cập nhật, chọn hướng đọc nào? Nếu cần scale đọc cho trang danh sách public ít thay đổi thì sao?

**Đáp án:** đọc primary hoặc dùng version fence đáp ứng read-your-writes; trang public có thể đọc replica nếu chấp nhận stale.

### Bài 8 — WAIT phải dùng đúng connection

Trong **cùng một session** `redis-cli -p 16379`:

```text
SET lab:repl:ex8 new
WAIT 1 1000
```

**Yêu cầu:** giải thích ý nghĩa kết quả WAIT trả 1, 0; tại sao gọi SET và WAIT bằng hai lần `redis-cli` tách rời không có cùng hợp đồng.

**Đáp án:** WAIT đợi ACK của những write trước đó trên cùng connection. Kết quả 1 nghĩa có ít nhất một replica báo đã xử lý tới offset cần thiết, 0 nghĩa không đủ ACK trong điều kiện hiện tại; không chứng minh fsync. Hai CLI processes dùng hai connections khác nhau.

### Bài 9 — min-replicas-to-write và availability

Một primary được cấu hình:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

**Yêu cầu:** khi mọi replica mất kết nối, primary có tiếp tục nhận SET không? Vì sao tùy chọn này không biến replication thành synchronous commit?

**Đáp án:** primary có thể từ chối write vì thiếu replica đáp ứng tình trạng lag. Đây là điều kiện tổng quát trên availability replica, không buộc replica ACK từng write trước khi primary trả OK.

### Bài 10 — REPLICAOF NO ONE và split-brain

Giả sử A vẫn nhận ghi, B là replica. Một operator nghi ngờ A chết và chạy trên B:

```text
REPLICAOF NO ONE
```

Đồng thời service cũ tiếp tục ghi vào A.

**Yêu cầu:** mô tả hậu quả và kế hoạch cần có để promotion an toàn.

**Đáp án:** hai primary độc lập có thể phân kỳ. Cần xác nhận leader cũ không còn nhận write, chọn replica, chuyển endpoint, cấu hình các replica còn lại và reconcile; nên dùng Sentinel/Cluster/HA service thay promotion ad-hoc.

### Bài 11 — Tính băng thông replication

Primary phát trung bình 8 MiB/s replication stream, có 4 replica trực tiếp.

**Yêu cầu:** tính outbound payload xấp xỉ và giải thích những phần chi phí chưa tính.

**Đáp án:** khoảng 32 MiB/s = 33.554.432 byte/s (chưa gồm TCP/RESP framing, TLS, full sync snapshot, ACK và client traffic). Đo network thật để capacity plan.

### Bài 12 — Khác nhau giữa replica và backup

Một developer chạy nhầm:

```redis
DEL lesson:42
```

trên primary. Một giây sau mọi replica cũng không còn `lesson:42`.

**Yêu cầu:** vì sao đây là hành vi đúng của replication nhưng không giúp phục hồi dữ liệu đã xóa nhầm?

**Đáp án:** xóa key là thay đổi hợp lệ từ primary nên được nhân bản. Phục hồi cần backup/restore, event log, audit hoặc nguồn dữ liệu có khả năng tái tạo; replica live không giữ lịch sử phiên bản.

### Bài 13 — Docker/Kubernetes và hostname

Replica chạy container R, primary chạy container P. File replica có:

```conf
replicaof 127.0.0.1 6379
```

**Yêu cầu:** tìm lỗi, đề xuất dùng hostname DNS của service P và nêu thêm hai điều kiện kết nối.

**Đáp án:** localhost trỏ về container R; dùng địa chỉ P reachable, kiểm tra firewall/network policy, TLS và credentials. Khi failover, endpoint cũng phải cập nhật theo coordinator.

### Bài 14 — Java client và retry không idempotent

Java gọi `INCR score:alice`; server thực hiện nhưng reply mất; Java tự gọi INCR lại.

**Yêu cầu:** sau hai lần INCR, replication có tự xóa trùng request không? Đọc replica ngay sau timeout có chứng minh lệnh đầu chưa chạy không?

**Đáp án:** không. Replication chuyển những thay đổi primary đã thực hiện, không xử lý request ID. Replica có thể stale. Muốn chính xác mỗi business event một lần, cần idempotency key/transaction phù hợp.

### Bài 15 — Chọn công nghệ cho hệ học tập

Hệ có 1 Redis primary phục vụ cache, 50 nghìn reads/s, 2 nghìn writes/s, dataset 15 GiB; yêu cầu:

- Có thể mất cache và rebuild từ DB.
- Trang danh sách chấp nhận stale khoảng ngắn.
- Điểm thưởng/tồn kho phải có nguồn giao dịch chính xác.
- Cần tự chuyển primary khi một máy chết.

**Đáp án định hướng:** cân nhắc primary + replicas để scale reads, Sentinel/managed HA để failover, đọc primary cho phiên cập nhật nhạy cảm và DB transaction cho điểm thưởng/tồn kho. Benchmark RAM/CPU/network/lag; không dùng replica làm backup duy nhất.

## 22. Bảng xử lý nhanh các lỗi replication

| Biểu hiện | Nguyên nhân có thể | Hướng xác minh |
|---|---|---|
| `REPLICAOF` trả OK nhưng GET không thấy dữ liệu | Sync đang tiến hành hoặc replica lag | `INFO replication`, `ROLE`, chờ link online |
| Replica mãi `master_link_status:down` | Sai host/port, mạng, ACL/TLS | Host DNS, firewall, auth, logs |
| `master_host=127.0.0.1` trong container | Localhost nhầm container | Đổi thành service DNS của primary |
| Client SET trên replica báo READONLY | Gửi write nhầm replica | Route lại primary |
| Primary báo `connected_slaves:0` | Replica không kết nối đến nó | Kiểm tra role/upstream từ hai phía |
| Full sync lặp lại | Backlog nhỏ, network flaps, primary restart | Tính write rate, backlog, RDB logs |
| Replica PING OK nhưng value cũ | Link down hoặc replica lag | Kiểm tra offset, master link |
| Sau promote xuất hiện dữ liệu phân kỳ | Primary cũ còn write, split-brain | Fencing/HA coordinator, reconciliation |
| WAIT trả 0 | Không đủ replica ACK trong timeout | Đúng connection? replicas online? mạng? |
| Java retry làm counter tăng đôi | Timeout sau write, không idempotency | Request IDs, ledger, retry policy |
| Primary từ chối write với NOREPLICAS | min-replicas-to-write guard | Kiểm tra replica status/lag |
| Replica tải RDB thất bại | Thiếu disk/RAM, network đứt, config sai | Resources, logs, RDB transfer |
| Read traffic làm replica lag tăng | Replica quá tải CPU/network | Read QPS/CPU/lag, thêm replica phù hợp |
| Key đã xóa nhầm cũng mất trên replicas | DEL được nhân bản hợp lệ | Backup/restore, không trông chờ replica |
| Sau restart server tự trở lại replica | Config còn directive `replicaof` | Kiểm tra cấu hình khởi động/deployment |
| INFO có `role:slave` dù giáo trình dùng replica | Tên field legacy | Đúng vai trò, không phải lỗi |

Để xử lý sự cố, ưu tiên **đọc trạng thái trước** rồi mới thay đổi topology. Chuyển vai trò primary/replica và phục hồi từ backup là những thao tác có thể thay thế dữ liệu, cần runbook và quyền quản trị.

## 23. Câu hỏi tự kiểm tra

1. Redis replication giúp giải quyết vấn đề gì khi có một primary?
2. Primary và replica thường nhận những loại lệnh nào?
3. Một replica có lưu nửa keyspace không?
4. Thêm replica có tự tăng write throughput cho một hot key không?
5. Vì sao một primary và một replica **chưa đủ** để gọi là HA tự động?
6. Lệnh `REPLICAOF host port` phải gửi vào server nào?
7. Vì sao REPLICAOF không phải một phép copy key có chọn lọc?
8. Có thể mất dữ liệu local của replica khi full sync không?
9. `REPLICAOF NO ONE` làm gì với vai trò và dataset?
10. Vì sao promote replica thủ công có thể gây split-brain?
11. Directive `replicaof` trong file config khác lệnh runtime ra sao?
12. Vì sao `127.0.0.1` dễ sai khi Redis chạy trong Docker?
13. Vì sao `replica-read-only yes` nên giữ mặc định?
14. `READONLY` của Redis Cluster có giống `replica-read-only` không?
15. Replication Redis mặc định đồng bộ hay bất đồng bộ?
16. SET trả OK trên primary có buộc replica đã nhận update không?
17. Khi nào replica có thể trả stale reads?
18. Làm sao đạt read-your-writes sau một cập nhật profile?
19. Version fence giải quyết vấn đề nào?
20. Full synchronization cần gửi những thành phần dữ liệu nào?
21. Partial resynchronization dựa vào replication ID, offset và backlog như thế nào?
22. Nếu backlog không đủ, Redis thường phải làm gì?
23. `repl-backlog-size` có ảnh hưởng RAM và network không?
24. Vì sao `repl-backlog-ttl` không phải thời gian giữ các business events?
25. `master_link_status:up` có chứng minh replica vừa theo kịp mọi write không?
26. `ROLE` và `INFO replication` khác nhau về mức độ thông tin?
27. Hai offset ở những replication IDs khác nhau có được trừ trực tiếp để suy lag không?
28. Vì sao `WAIT` phải theo sau write trên cùng connection?
29. WAIT trả số 1 có phải fsync bền vững trên 1 replica không?
30. Cấu hình `min-replicas-to-write` có biến Redis thành synchronous database không?
31. Khi nào `replica-serve-stale-data no` hữu ích và đánh đổi gì?
32. Tại sao một `GET` thành công trên replica không chứng minh data mới?
33. Redis replication thay thế backup được không?
34. Vì sao DEL nhầm key trên primary được nhân bản sang replicas?
35. Điều gì xảy ra nếu primary restart rỗng rồi replica sync theo?
36. Sentinel khác `REPLICAOF` thuần ở tính năng gì?
37. Redis Cluster dùng replication và sharding đồng thời ra sao?
38. Vì sao lệnh INCR bị retry sau timeout có thể tăng gấp đôi?
39. Các thành phần nào phải đo khi thêm ba replicas cho dataset lớn?
40. Khi hệ thống cần giao dịch tiền không mất write, phải bổ sung những thành phần nào?

## 24. Checklist cấu hình trước khi đưa vào vận hành

| Nhóm | Cần xác nhận |
|---|---|
| **Vai trò** | Primary/replica đúng theo `ROLE`, upstream host/port đúng |
| **Hướng dữ liệu** | Không vô tình dùng server có dataset độc lập làm replica |
| **Lệnh** | `REPLICAOF host port` hoặc directive `replicaof` có chủ đích |
| **Thay đổi topology** | `REPLICAOF NO ONE` chỉ khi có quy trình promotion |
| **Địa chỉ mạng** | DNS/container service, firewall, bind, protected mode |
| **Xác thực** | `masteruser/masterauth`, ACL, secret rotation, TLS replication |
| **Khả dụng** | Sentinel/Cluster/managed coordinator và client auto-discovery |
| **Trạng thái** | `master_link_status`, `master_sync_in_progress`, offset, lag |
| **Full sync** | RDB transfer, diskless options, RAM/disk/network headroom |
| **Partial sync** | Backlog size/ttl đủ theo write rate và disconnect window |
| **Replica reads** | Những endpoint nào được phép stale; read-your-writes |
| **Write safety** | Không ghi trực tiếp replica; guard `min-replicas...` nếu phù hợp |
| **ACK** | Nếu dùng WAIT, kiểm tra return count và cùng connection |
| **Durability** | AOF/RDB, backups và quy trình restore đã kiểm thử |
| **Sự cố** | Split-brain fencing, failover, old primary rejoin, recovery |
| **Java** | Kết nối read/write theo role, retry và idempotency policy |
| **Quan sát** | CPU, disk, network, backlog histlen, full sync events, p95/p99 |
| **An toàn dữ liệu** | Phân biệt cache tái dựng và dữ liệu tài chính/tồn kho quan trọng |

## 25. Tổng kết: quyết định thiết kế đúng

| Nhu cầu | Cơ chế Redis nên cân nhắc | Điều không được nhầm |
|---|---|---|
| Giữ một bản sao dataset | Primary–replica với `REPLICAOF` | Không phải snapshot backup |
| Mở rộng read throughput | Đọc từ replicas khỏe | Replica có thể stale |
| Đồng bộ ban đầu | Full sync qua snapshot RDB | Có thể thay dataset của replica |
| Bắt kịp sau ngắt ngắn | PSYNC partial + backlog | Cần cùng history, đủ backlog |
| Biết topology runtime | `ROLE` và `INFO replication` | PING không đủ |
| Tránh client write nhầm | `replica-read-only yes` | Không tạo multi-primary |
| Đợi một số replica ACK | `WAIT` | Không bảo đảm fsync hoặc không mất dữ liệu |
| Hạn chế ghi khi ít replica khỏe | `min-replicas-to-write` | Có thể đánh đổi write availability |
| Promote server thủ công | `REPLICAOF NO ONE` | Dễ split-brain nếu primary cũ còn write |
| Failover tự động | Sentinel/Cluster/managed HA | Replication riêng không tự failover |
| Phân tải data theo nhiều primaries | Redis Cluster sharding | Replicas không tự chia keyspace |
| Bảo vệ khỏi xóa nhầm/lỗi logic | Backup, source log, restore | Replication sẽ sao chép cả DEL |
| Dữ liệu tiền/tồn kho cần giao dịch | Database/ledger transaction phù hợp | Không dựa chỉ vào async replication |

**Kết luận:** Redis primary–replica mang lại một đường nhân bản dữ liệu **bất đồng bộ**, giúp xây dựng các topology đọc và ứng viên failover. Lệnh `REPLICAOF` quyết định server nào theo upstream nào; `REPLICAOF NO ONE` tách một replica thành primary độc lập. Để triển khai an toàn phải hiểu **full vs partial sync**, kiểm tra `INFO replication`/`ROLE`, quản lý stale reads, backlog, TLS/ACL, topology discovery, persistence và backup. Không suy ra từ một replica online rằng mọi write đã được giao, lưu bền hoặc sẽ tự được chọn làm primary khi có sự cố.

### Tài liệu Redis chính thức

- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — cơ chế async replication, PSYNC, full/partial sync và cấu hình.
- [REPLICAOF](https://redis.io/docs/latest/commands/replicaof/) — thay đổi upstream và `REPLICAOF NO ONE`.
- [INFO](https://redis.io/docs/latest/commands/info/) — các trường trạng thái replication trên primary và replica.
- [ROLE](https://redis.io/docs/latest/commands/role/) — vai trò server và offsets.
- [WAIT](https://redis.io/docs/latest/commands/wait/) — chờ replica ACK những write trước đó.
- [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — cơ chế chờ AOF theo phiên bản Redis.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF và lựa chọn durability.
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — phát hiện hỏng và failover.
- [Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — sharding, replication và thay đổi topology.
- [Lettuce Redis client](https://redis.io/docs/latest/develop/clients/lettuce/) — kết nối Java và quản lý client.
