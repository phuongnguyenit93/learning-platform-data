# ROLE, CLIENT LIST và kiểm tra kết nối trong Redis

Một ứng dụng Java báo lỗi `READONLY` dù Redis vẫn trả `PONG`; một Redis primary có hàng nghìn connection nhưng chỉ vài request mỗi giây; hoặc sau failover, một số worker đã ghi vào primary mới còn một số vẫn kết nối tới node cũ. Những tình huống này khó chẩn đoán nếu chỉ hỏi **“Redis còn sống không?”**.

Redis cung cấp nhiều lớp quan sát, trong đó hai lệnh rất hữu ích là **`ROLE`** và **`CLIENT LIST`**:

- **`ROLE`** cho biết **vai trò của Redis process đang được hỏi** trong quan hệ replication: primary, replica hoặc Sentinel; kết quả còn chứa một số thông tin tiến độ nhân bản.
- **`CLIENT LIST`** cung cấp **ảnh chụp các kết nối client tới đúng Redis process đó**, gồm địa chỉ, thời gian kết nối, mức idle, trạng thái, command gần đây và những thống kê buffer tùy phiên bản.

Kết hợp chúng với `PING`, `INFO clients`, `INFO replication`, `INFO stats`, kiểm tra network/TLS/ACL và metric của Java client sẽ giúp phân biệt **mất kết nối**, **node đổi vai trò**, **replica lag**, **connection pool cạn**, **blocked client**, **slow subscriber** và **server thực sự quá tải**.

Bài thuộc chương **Quan sát vận hành** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bao quát Redis như hệ thống khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster và Java client. Nội dung tập trung vào quan sát và chẩn đoán **an toàn**, không tự động đổi cấu hình hay can thiệp các client production.

**Sau bài học, bạn có thể:**

1. Đọc và giải thích phản hồi `ROLE` của primary, replica và Sentinel.
2. Phân biệt `ROLE` với `INFO replication`, đặc biệt khi full synchronization hoặc failover đang diễn ra.
3. Đọc `CLIENT LIST`, hiểu các trường `id`, `addr`, `name`, `age`, `idle`, `flags`, `cmd`, `qbuf`, `omem`, `sub` và các bộ lọc hỗ trợ.
4. Dùng `PING` và các phép thử có phân quyền để phân biệt liveness, connectivity, authentication và readiness.
5. Chẩn đoán connection leak, pool exhaustion, blocked commands, slow Pub/Sub consumer và replication link.
6. Xây Java probe bằng Lettuce mà không gây lộ dữ liệu nhạy cảm hoặc biến health check thành tải lớn.
7. Lập dashboard, cảnh báo, runbook và lab kiểm chứng hành vi khi node đổi vai trò.

## 1. Ba câu hỏi vận hành không nên trộn làm một

Trước khi chạy lệnh, hãy xác định chính xác mình muốn biết điều gì.

| Câu hỏi | Công cụ gợi ý | Giới hạn |
| --- | --- | --- |
| Redis process này đang là primary hay replica? | `ROLE`, `INFO replication` | Không tự chứng minh dữ liệu của cả cluster đã hội tụ |
| Ai đang kết nối tới process này? | `CLIENT LIST`, `INFO clients` | Chỉ thấy connection **đến node đang hỏi** |
| Endpoint có thể phục vụ nghiệp vụ chưa? | `PING`, role/replication, test command an toàn, metric client | `PONG` không bảo đảm write đúng primary hoặc dữ liệu đã đủ |

Một process có thể **alive** nhưng không **ready**. Nó có thể đang loading dataset, là replica không nhận write, đang failover hoặc có connection pool hết slot ở phía Java.

```mermaid
flowchart TD
    APP["Java service quan sát lỗi Redis"] --> N{"Có mở kết nối TCP/TLS được không?"}
    N -->|"Không"| NET["Điều tra DNS, network, port, TLS, maxclients"]
    N -->|"Có"| AUTH{"Có xác thực và PING thành công?"}
    AUTH -->|"Không"| ACL["Kiểm tra ACL, endpoint, loading, server response"]
    AUTH -->|"Có"| ROLE["ROLE / INFO replication"]
    ROLE --> CL["INFO clients / CLIENT LIST"]
    CL --> READY{"Đúng role, sync, slot và workload readiness?"}
    READY -->|"Có"| OK["Phục vụ request theo SLO"]
    READY -->|"Không"| FIX["Đối soát topology, client pool, lag và dữ liệu"]
```

Đây là **sơ đồ chẩn đoán khái niệm**: Redis có thể từ chối một số lệnh trong lúc loading, ACL có thể hạn chế command quan sát và thứ tự kiểm tra thực tế phụ thuộc loại sự cố.

## 2. Bắt đầu bằng đúng endpoint

Lệnh Redis CLI đơn giản:

```bash
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16379 ROLE
redis-cli -h 127.0.0.1 -p 16379 INFO replication
redis-cli -h 127.0.0.1 -p 16379 INFO clients
```

**Trước khi diễn giải**, phải xác minh `127.0.0.1:16379` là node nào. Trong container, `127.0.0.1` của Java pod không nhất thiết là Redis; cổng service/proxy không nhất thiết là cổng tiến trình data server. Redis Cluster có nhiều primary; Sentinel có cổng điều phối riêng.

### 2.1. Các địa chỉ cần phân biệt

| Điểm kết nối | Ví dụ | Đọc kết quả thế nào |
| --- | --- | --- |
| Redis standalone primary | `redis-primary:6379` | `ROLE` thường là `master` |
| Redis replica | `redis-replica:6379` | `ROLE` thường là `slave` |
| Sentinel process | `sentinel-1:26379` | `ROLE` có thể là `sentinel` |
| Redis Cluster node | `redis-node-a:6379` | `ROLE` là vai trò node đó, không phải cả Cluster |
| Proxy/managed endpoint | `redis-service:6379` | Endpoint có thể route đến backend; phải xét cách nhà cung cấp triển khai |

Những tên host là **minh họa**, không phải địa chỉ cần chạy trên máy thật. Khi xử lý sự cố, ghi lại **địa chỉ thực đã kết nối, node ID nếu có và thời điểm đo** để tránh nhầm các snapshot từ nhiều node.

### 2.2. Redis CLI có thể tạo kết nối mới mỗi lần gọi

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 CLIENT LIST
```

Đây thường là **hai kết nối độc lập**. Trong khoảng giữa hai lệnh, node có thể chuyển vai trò hoặc một connection khác vừa đóng. Đừng ghép hai kết quả thành một ảnh chụp nguyên tử của toàn hệ thống.

## 3. ROLE: lệnh xác định vai trò Redis process

`ROLE` là lệnh đọc thông tin vai trò replication trên **server đang nhận lệnh**, không nhận tên key và không tự điều hướng tới primary.

```redis
ROLE
```

Các khả năng chính:

- `master`: node đang là **primary** trong thuật ngữ tài liệu hiện đại.
- `slave`: node đang là **replica**; tên phản hồi lịch sử vẫn có thể là `slave`.
- `sentinel`: process Redis chạy ở **Sentinel mode**.

**Đừng hiểu nhầm:** `ROLE` **không phải lệnh đổi role**. Nó không tương đương `REPLICAOF`, `CLUSTER FAILOVER` hay `SENTINEL FAILOVER`.

### 3.1. Vì sao phản hồi còn mang tên master/slave?

Một số giao diện protocol và trường thống kê Redis vẫn dùng từ khóa lịch sử như `master`/`slave`, dù ở phần giải thích bài học sử dụng **primary/replica**. Khi viết parser, cần xử lý **giá trị protocol thực** của phiên bản đang dùng, không tự đổi string `slave` thành `replica` rồi cho rằng server phải trả như vậy.

## 4. Đọc ROLE khi node là primary

Phản hồi của `ROLE` trên primary có dạng dữ liệu lồng nhau, tương tự:

```text
[
  "master",
  125000,
  [
    ["192.0.2.21", "6380", 124980],
    ["192.0.2.22", "6381", 125000]
  ]
]
```

**Đây là biểu diễn minh họa dễ đọc**, không phải JSON chính thức mà `redis-cli` luôn in ra. Địa chỉ thuộc dải IP dùng làm ví dụ, không phải host của người học.

| Thành phần | Ý nghĩa |
| --- | --- |
| `"master"` | Redis process được hỏi hiện là primary |
| `125000` | Replication offset của primary, ví dụ minh họa |
| Danh sách bên trong | Các replica được primary biết trong trạng thái kết nối/nhân bản |
| Địa chỉ và port | Replica connection theo góc nhìn primary |
| Offset ở replica | Mức tiến độ nhân bản mà primary đang ghi nhận |

### 4.1. Offset không phải số key hay số lệnh

Replication offset biểu diễn **vị trí trong replication stream**, không phải số lượng `SET`, số key hay bytes còn trống trong AOF. Một thay đổi lớn có thể làm offset tăng nhiều; một lệnh đọc không làm offset tăng như một write được nhân bản.

Không diễn giải hiệu `125000 - 124980 = 20` thành “replica thiếu đúng 20 key”.

### 4.2. Không suy đủ durability từ ROLE

Một replica có offset gần primary giúp đánh giá tiến độ sao chép. Nhưng `ROLE` không chứng minh:

- Replica đã fsync AOF.
- Mọi write được ACK tới client vẫn sẽ tồn tại qua mọi failover.
- Backup/restore có thể hoàn tất thành công.
- Replica bất kỳ được chọn promote sau partition.

Muốn đánh giá RPO/RTO, cần cơ chế và phép thử khác, kết hợp `INFO persistence`, replication metrics và đối soát dữ liệu.

## 5. Đọc ROLE khi node là replica

Trên replica, phản hồi `ROLE` có cấu trúc tương tự:

```text
[
  "slave",
  "192.0.2.10",
  6379,
  "connected",
  124980
]
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `"slave"` | Node đang là replica |
| IP/port | Primary mà replica được cấu hình theo |
| `"connected"` | Trạng thái đường replication theo phản hồi hiện tại |
| Offset | Tiến độ replication mà replica báo tại thời điểm đó |

Trạng thái kết nối có thể khác `connected` khi replica đang khởi tạo, reconnect hoặc full sync. Giá trị/string chi tiết phụ thuộc phiên bản Redis.

### 5.1. Replica connected chưa phải đã theo kịp

Một replica có link tới primary nhưng offset thấp hơn và còn đang áp dụng backlog. Vì vậy `ROLE` báo `slave` và connected **chưa đủ** để quyết định chuyển toàn bộ read workload sang replica.

Kiểm tra thêm:

```bash
redis-cli -p 16380 INFO replication
redis-cli -p 16380 INFO persistence
```

Các dấu hiệu có ích gồm `master_link_status`, `master_sync_in_progress`, replication offset và thời điểm I/O gần đây, nếu phiên bản cung cấp.

### 5.2. Replica không phải nơi ghi mặc định

Nếu Java gửi `SET` đến replica đang ở chế độ read-only, Redis có thể trả:

```text
READONLY You can't write against a read only replica.
```

**Đây không đồng nghĩa Redis bị chết.** Cần kiểm tra endpoint, client routing và failover. Không “chữa” bằng cách ép replica nhận write trong production khi chưa hiểu topology.

## 6. ROLE khi kết nối tới Sentinel

Redis Sentinel là process điều phối giám sát/failover; nếu `ROLE` được cho phép trên cổng Sentinel, phản hồi có thể bắt đầu bằng `sentinel` và liệt kê tên các monitored masters.

```text
[
  "sentinel",
  ["mymaster"]
]
```

Không so sánh output trên Sentinel với dữ liệu role của Redis primary/replica:

- Sentinel **không lưu dataset ứng dụng** như primary Redis.
- Sentinel không trở thành primary khi nó được bầu làm leader điều phối failover.
- Muốn biết primary hiện tại của tên `mymaster`, hỏi API Sentinel tương ứng.

```bash
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
```

Kết quả Sentinel là **góc nhìn tại thời điểm hỏi**; trong failover, một Sentinel có thể hội tụ thông tin chậm hơn Sentinel khác. Dùng Sentinel-aware client đã kiểm chứng thay vì chỉ lấy địa chỉ master một lần lúc Java startup rồi cache mãi.

## 7. ROLE khác INFO replication ở đâu?

`ROLE` thích hợp khi cần biết nhanh role và một số trường tiến độ ở cấu trúc phản hồi tương đối gọn. `INFO replication` cung cấp **thêm thông tin chuẩn đoán**, nhưng biểu diễn dưới dạng text field-value.

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO replication
```

Mẫu `INFO replication` của một primary:

```text
# Replication
role:master
connected_slaves:2
slave0:ip=192.0.2.21,port=6380,state=online,offset=124980,lag=1
slave1:ip=192.0.2.22,port=6381,state=online,offset=125000,lag=0
master_repl_offset:125000
```

Mẫu trên là **ví dụ hư cấu**. Tên field có thể dùng từ `slave` lịch sử và thay đổi theo phiên bản/role.

### 7.1. Dùng kết quả nào cho câu hỏi nào?

| Câu hỏi | Ưu tiên |
| --- | --- |
| Node này đang là primary hay replica? | `ROLE` hoặc `INFO replication` |
| Replica có đang full sync? | `INFO replication` trên replica |
| Có bao nhiêu replica connected? | `INFO replication` trên primary |
| Offset/lag theo từng replica? | `INFO replication` và `ROLE` kết hợp |
| Primary nào giữ slot của key? | `CLUSTER SHARDS`/`CLUSTER SLOTS`, không chỉ ROLE |
| Failover Sentinel đang ở pha nào? | `SENTINEL MASTER`/events, không chỉ ROLE |

### 7.2. Ảnh chụp thời điểm không phải chân lý vĩnh viễn

`ROLE` trả `master` lúc 10:00:00 không bảo đảm node đó vẫn là primary lúc 10:00:05. Sau failover, một connection cũ có thể chuyển từ primary thành replica. Ứng dụng phải có **cơ chế xử lý thay đổi role và reconnect**, không dùng `ROLE` một lần làm “cache topology” vĩnh viễn.

## 8. CLIENT LIST: ảnh chụp các connection tới một Redis process

`CLIENT LIST` trả danh sách **các kết nối hiện có** tới Redis process đang nhận lệnh:

```redis
CLIENT LIST
```

Đầu ra thường gồm **một dòng cho mỗi client**, với nhiều cặp `field=value`.

Ví dụ rút gọn:

```text
id=17 addr=192.0.2.30:55301 laddr=192.0.2.10:6379 name=orders-api age=720 idle=3 flags=N db=0 sub=0 psub=0 multi=-1 qbuf=0 omem=0 cmd=get user=app resp=3
id=18 addr=192.0.2.31:55210 laddr=192.0.2.10:6379 name=stream-worker age=402 idle=40 flags=b db=0 sub=0 psub=0 multi=-1 qbuf=0 omem=0 cmd=xreadgroup user=worker resp=3
```

Các dòng là **ví dụ đã giản lược**, không phải số liệu production và không bao gồm tất cả field mà Redis hiện đại có thể trả. Tên field, flags, phần mở rộng và command hiển thị thay đổi theo phiên bản.

### 8.1. Điều CLIENT LIST không nói được

- Không hiện toàn bộ **HTTP request ID** hoặc stack trace của Java.
- Không liệt kê mọi connection tới **các node khác** của Redis Cluster.
- Không giữ lịch sử connection đã đóng.
- Không bảo đảm phân biệt hai người dùng đứng sau cùng proxy/NAT.
- Không tự chứng minh một connection đang phục vụ request nghiệp vụ đúng.
- Không cho biết dữ liệu của một Redis key đã được fsync.

Nếu connection biến mất trước thời điểm chạy lệnh, `CLIENT LIST` không thể tái tạo lịch sử nó đã từng tồn tại.

## 9. CLIENT LIST: các trường nhận dạng và vòng đời

| Trường | Ý nghĩa chính | Cách dùng an toàn |
| --- | --- | --- |
| `id` | ID connection do Redis gán | Dùng để tương quan snapshot trong vòng đời connection |
| `addr` | Địa chỉ/port phía client mà Redis nhìn thấy | Có thể là proxy/NAT, không nhất thiết máy JVM thực |
| `laddr` | Địa chỉ local phía server mà connection đi vào | Giúp phân biệt listener/đường mạng nếu có |
| `name` | Tên client tùy chọn | Đặt tên ổn định theo service/role, không chứa PII |
| `age` | Thời gian connection tồn tại, thường theo giây | Phân biệt kết nối mới liên tục và kết nối lâu dài |
| `idle` | Thời gian connection chưa có hoạt động được Redis ghi nhận | Không tự suy connection hỏng nếu idle lớn |
| `fd` | File descriptor ở server nếu được hiển thị | Điều tra giới hạn FD, không phải client ID |
| `user` | ACL user gắn với connection nếu được hiển thị | Phát hiện sai tài khoản/quyền, không phải password |
| `db` | Logical database của connection | Trong Redis Cluster thường chỉ database 0 |
| `resp` | Phiên bản RESP được connection dùng | Giúp đối chiếu RESP2/RESP3 và hành vi client |

**Lưu ý:** `id` và `fd` là hai khái niệm khác nhau. ID gắn với connection Redis; file descriptor là tài nguyên hệ điều hành có thể được tái sử dụng sau khi socket đóng.

### 9.1. age cao thường là điều tốt cho connection pool

Một pool Java có các connection tồn tại nhiều giờ có thể vận hành khỏe nếu chúng được reuse hợp lý. Không đặt cảnh báo “age quá cao” như bằng chứng connection leak; leak cần phân tích **số lượng, tính tái sử dụng và việc release** của connection.

### 9.2. idle cao có thể bình thường

Kết nối quản trị đang nghỉ, connection dự phòng trong pool hoặc subscriber không có message mới có thể idle lâu. `idle=3600` một mình **không đủ** để `CLIENT KILL`.

## 10. CLIENT LIST: trạng thái và nhóm lệnh

| Trường | Diễn giải |
| --- | --- |
| `flags` | Các cờ thể hiện trạng thái/loại connection, ví dụ normal, blocked, Pub/Sub, replication |
| `cmd` | Lệnh gần đây mà Redis gắn với connection |
| `multi` | Trạng thái lệnh được queue trong transaction hoặc giá trị biểu thị không ở MULTI, tùy phiên bản |
| `sub` | Số channel subscriptions |
| `psub` | Số pattern subscriptions |
| `ssub` | Số shard channel subscriptions khi phiên bản hỗ trợ |
| `redir` | ID connection liên quan đến client tracking redirect nếu dùng |
| `events` | Trạng thái quan tâm sự kiện I/O theo internals Redis |

### 10.1. Một vài flags thường gặp

Các Redis versions có thể dùng:

- `N`: connection bình thường, không có flag đặc biệt.
- `b`: client bị block vì đang chờ thao tác blocking.
- `P`: connection Pub/Sub.
- `S` hoặc `M`: biểu thị connection liên quan replication theo quy ước Redis.

**Không viết bộ parser dựa duy nhất vào một ký tự flag mà chưa kiểm tra Redis version và tài liệu tương ứng**. Danh sách flags có thể được bổ sung/thay đổi và nhiều flags có thể cùng xuất hiện.

### 10.2. cmd không phải toàn bộ lịch sử command

Một dòng `cmd=get` chỉ nói command được server ghi nhận gần đây của connection. Nó **không** bảo đảm client lúc đó chỉ làm GET, không cho biết payload, không chứng minh GET thành công và không thay thế audit log.

### 10.3. Pub/Sub connection có đặc tính riêng

Một connection subscriber có thể có `sub>0` hoặc `psub>0` và idle cao vì chờ message. Nếu subscriber xử lý chậm, Redis output buffer có thể tăng. Không nên giết subscriber chỉ vì nó không gửi GET/SET.

## 11. CLIENT LIST: query buffer và output buffer

Các trường memory/buffer thường gặp:

| Trường | Diễn giải khái quát |
| --- | --- |
| `qbuf` | Bộ nhớ query/input buffer đang sử dụng |
| `qbuf-free` | Dung lượng còn trống của query buffer |
| `argv-mem` | Bộ nhớ có liên quan argument vector nếu được báo |
| `obl` | Độ dài output buffer dạng fixed buffer |
| `oll` | Độ dài output list |
| `omem` | Bộ nhớ output buffer |
| `tot-mem` | Tổng bộ nhớ Redis quy thuộc cho client theo field hỗ trợ |

### 11.1. omem lớn có thể cảnh báo client nhận reply chậm

Giả sử Redis gửi các Pub/Sub messages liên tục nhưng Java subscriber không đọc đủ nhanh. Reply có thể tích tụ trong output buffer. Nếu vượt giới hạn do Redis cấu hình, Redis có thể **ngắt connection** để bảo vệ bộ nhớ.

```text
Producer publish nhanh
         |
         v
Redis output buffer của subscriber tăng
         |
         v
Client không tiêu thụ kịp / network chậm
         |
         +--> Nguy cơ disconnect khi đạt buffer limit
```

`omem` lớn ở một thời điểm **không chứng minh lỗi Java**: cần đối chiếu throughput, network, reply size, CPU/GC của JVM và sự thay đổi theo thời gian.

### 11.2. qbuf cao có thể gợi ý request lớn/chưa xử lý kịp

Nếu input buffer lớn, xem lại:

- Pipelining quá sâu.
- Request payload quá lớn.
- Server đang bận thực thi lệnh nặng.
- Client gửi nhanh hơn Redis tiêu thụ trong thời gian ngắn.

Không tự suy `qbuf` cao là tấn công; cần xem ACL user, origin, command patterns và metric an toàn.

### 11.3. Bộ nhớ client không phải bộ nhớ key

`INFO memory` và `INFO clients` giúp phân biệt dataset với buffers/client overhead. Một Redis process có dataset khá nhỏ vẫn có thể chịu RSS lớn vì output buffers, replication buffers, fragmentation và các công việc background.

## 12. CLIENT LIST TYPE và ID: giảm phạm vi quan sát

Một số Redis versions hỗ trợ lọc:

```redis
CLIENT LIST TYPE normal
CLIENT LIST TYPE pubsub
CLIENT LIST TYPE master
CLIENT LIST TYPE replica
```

Và trong các phiên bản hỗ trợ:

```text
CLIENT LIST ID 17
```

**Kiểm tra `COMMAND INFO CLIENT` hoặc tài liệu phiên bản đang dùng** trước khi dựa vào cú pháp `TYPE`/`ID`. Các token, loại connection hoặc hỗ trợ filter có thể khác nhau giữa phiên bản và cách triển khai.

### 12.1. TYPE không có nghĩa dữ liệu của connection

`TYPE pubsub` nói về **loại connection**, không phải dữ liệu key kiểu Pub/Sub. `TYPE replica` lọc các connection phù hợp replication ở server đó, không có nghĩa server đang là replica; node primary có thể giữ các connection tới replicas.

### 12.2. CLIENT LIST chạy trên từng node

Trong Cluster ba primary có mỗi node 200 normal connections, chạy `CLIENT LIST TYPE normal` trên một primary **không** trả 600 dòng cho toàn cluster. Cần quan sát node bằng công cụ giám sát tập trung hoặc truy vấn từng node được phép, rồi gắn nhãn node ID/role để tổng hợp.

## 13. Đặt tên connection để điều tra Java dễ hơn

Một kết nối Java không có tên dễ bị lẫn với hàng trăm connection khác. Redis hỗ trợ:

```redis
CLIENT SETNAME orders-api-reader
CLIENT GETNAME
CLIENT ID
```

`CLIENT SETNAME` áp dụng cho **connection hiện tại**. Connection pool có nhiều connection thì **phải quản lý tên theo vòng đời từng connection** nếu muốn tất cả đều có tên.

### 13.1. Quy ước tên hữu ích

```text
orders-api-read
orders-api-write
orders-stream-consumer
inventory-cache-worker
redis-observer
```

Tên nên ổn định theo service/role, có thể bổ sung shard/instance **nếu cần và không gây high cardinality**. Không đưa access token, email, số điện thoại, request ID cá nhân hoặc secrets vào tên connection.

### 13.2. name không phải định danh bảo mật

Client có thể đặt tên trùng một client khác khi được cấp quyền. Dùng `name` để hỗ trợ quan sát, **không** dùng nó làm bằng chứng nguồn request đã được xác thực; dùng ACL, TLS/network policy và application tracing cho việc đó.

### 13.3. Tên có thể mất khi reconnect

Nếu socket cũ đóng và Lettuce mở socket mới, tên cũ không mặc nhiên được khôi phục nếu library/setup không cấu hình lại. Việc name biến mất trong `CLIENT LIST` sau failover có thể là dấu hiệu cần kiểm tra logic init/reconnect của client.

## 14. Kiểm tra kết nối theo từng lớp: TCP, TLS, ACL, Redis

“Không kết nối được Redis” có thể đến từ nhiều tầng khác nhau:

```mermaid
flowchart TD
    A["Ứng dụng Java -> Redis endpoint"] --> B["DNS / IP / network route"]
    B --> C["TCP 3-way handshake / port"]
    C --> D["TLS handshake nếu dùng TLS"]
    D --> E["Redis ACL / AUTH"]
    E --> F["PING / Redis protocol"]
    F --> G["ROLE / INFO / app command"]
    G --> H["Business readiness"]
```

Một lỗi ở tầng trước khiến các tầng sau không thể kiểm chứng. Ví dụ TCP timeout **không chứng minh Redis ACL sai**; `NOAUTH` nghĩa socket/protocol đã tới Redis nhưng chưa được xác thực phù hợp.

### 14.1. Lệnh kiểm tra cơ bản

```bash
# Trong Redis lab hoặc endpoint được phép.
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16379 ECHO "health-probe"
```

`PING` thường trả `PONG`. Với Redis cần ACL, dùng account quan sát được cấp quyền. Không gán `PONG` = “dữ liệu ứng dụng đã phục hồi”.

### 14.2. Khi Redis có username/password

```bash
# Redis CLI hỗ trợ tùy chọn này khi đúng phiên bản.
redis-cli -h redis.example.internal -p 6379 \
  --user observer --askpass PING
```

Tên miền chỉ là ví dụ. `--askpass` giúp tránh gõ mật khẩu vào command text. Không nhúng secrets vào `redis://user:password@host` trong log/tài liệu công khai; nếu dùng URI có secret trong chương trình, phải có cơ chế bảo vệ phù hợp.

### 14.3. Khi endpoint bật TLS

```bash
redis-cli --tls --cacert /path/to/ca.pem \
  -h redis.example.internal -p 6379 \
  --user observer --askpass PING
```

Cần đúng CA/certificate, hostname verification và network policy của deployment. Không đặt `--insecure` chỉ để health check “màu xanh” rồi xem đó là test production hợp lệ.

### 14.4. TCP thành công chưa chứng minh Redis protocol thành công

Một port có thể mở nhưng server đang quá tải, TLS mismatch, ACL bị khóa, đã đạt `maxclients` hoặc process chưa nạp dữ liệu xong. Kiểm tra từ lớp TCP tới Redis command, không dừng ở “port open”.

## 15. Bảng giải mã lỗi kết nối thường gặp

| Biểu hiện | Hướng nghi vấn | Điều cần xác minh |
| --- | --- | --- |
| `Connection refused` | Không có listener ở host/port; bị từ chối ngay | Đúng endpoint, Redis process, port mapping/firewall |
| Connect timeout | Đường mạng/route/firewall hoặc server không đáp ứng | DNS, TCP, network policy, proxy |
| TLS handshake failure | Sai TLS mode/cert/CA/SNI | Cấu hình hai đầu, certificate validity |
| `NOAUTH` | Chưa xác thực | ACL user/credentials đúng đường kết nối |
| `WRONGPASS` | Xác thực thất bại | Username/password, secret rotation |
| `NOPERM` | Đã xác thực nhưng thiếu quyền command/key | ACL categories, key patterns, observer account |
| `LOADING` | Redis đang nạp dataset | Logs, INFO persistence/loading nếu được phép |
| `READONLY` | Ghi tới replica hoặc node đã đổi role | ROLE/INFO replication, client routing |
| `MOVED` | Cluster slot do node khác sở hữu | Cluster topology refresh |
| `ASK` | Redirect tạm khi migrate slot | Driver xử lý `ASKING`/migration |
| `TRYAGAIN` | Điều kiện tạm thời, có thể khi resharding | Retry có giới hạn và đánh giá outcome |
| Max clients reached | Giới hạn connection/file descriptor | `maxclients`, connected_clients, OS FD |
| `OOM` reply | Ghi bị từ chối do memory policy | INFO memory, maxmemory-policy |
| Mất reply sau write | Network/reconnect xảy ra giữa chừng | **UNKNOWN outcome**, idempotency/reconciliation |

**Không** sửa mọi lỗi bằng retry vô hạn. `NOPERM` và `WRONGPASS` đòi hỏi xử lý quyền, `CROSSSLOT` đòi hỏi sửa thiết kế key; `READONLY` đòi hỏi refresh role/routing.

## 16. INFO clients: bức tranh tổng hợp trước khi xem từng socket

`CLIENT LIST` có thể rất dài nếu có nhiều connection. Bắt đầu bằng `INFO clients` để lấy chỉ số tổng hợp:

```bash
redis-cli -p 16379 INFO clients
```

Các field thường hữu ích:

| Field | Gợi ý diễn giải |
| --- | --- |
| `connected_clients` | Số client connections hiện tại theo thống kê Redis |
| `blocked_clients` | Client đang chờ blocking operations |
| `maxclients` hoặc `CONFIG GET maxclients` | Giới hạn client connections theo cấu hình |
| `client_recent_max_input_buffer` | Thống kê mức input buffer cao gần đây |
| `client_recent_max_output_buffer` | Thống kê mức output buffer cao gần đây |
| `tracking_clients` | Số connection dùng client-side caching/tracking nếu hỗ trợ |
| `pubsub_clients` | Thông tin Pub/Sub clients khi version cung cấp |

Không phải bản Redis nào đều có mọi trường. Một Redis managed service có thể hạn chế một số lệnh INFO/CONFIG; thiếu field không có nghĩa server không có chức năng đó.

### 16.1. connected_clients tăng liên tục: nguyên nhân nào?

Có thể là:

- Ứng dụng tạo connection mới cho mỗi HTTP request và không close.
- Pool tạo nhiều connection do tăng concurrency hoặc node mới scale up.
- Reconnect storm sau sự cố mạng/failover.
- Một service không release borrowed connections.
- Load generator đang chạy.
- Proxy/tầng quản lý connection thay đổi lifecycle.

**Không kết luận connection leak chỉ vì count tăng một lần**. Cần chuỗi thời gian, deployment count, connection age, idle distribution và metric pool JVM.

### 16.2. Phần nào thuộc Redis, phần nào thuộc ứng dụng?

`connected_clients` tăng cho thấy Redis quan sát nhiều client sockets. Nó không cho biết vì sao một thread Java đang đợi pool. Cần ghép server metrics với:

- Pool active/idle/pending borrow counts nếu driver/pool cung cấp.
- Số TCP connections và reconnects.
- Java thread dump / async pending commands.
- Số replicas/Cluster nodes và số service instances.

## 17. INFO stats: kết nối mới và kết nối bị từ chối

```bash
redis-cli -p 16379 INFO stats
```

Một số counter hữu ích:

- `total_connections_received`: tổng số connection được Redis nhận kể từ khi process bắt đầu, theo thống kê.
- `rejected_connections`: các connection bị từ chối theo điều kiện Redis ghi nhận, ví dụ đạt limit.
- `total_commands_processed`: số Redis commands đã xử lý.
- `instantaneous_ops_per_sec`: ước lượng ops/s hiện tại của Redis.
- `total_error_replies`: nếu được hỗ trợ, giúp quan sát error replies tổng hợp.

### 17.1. Đo theo delta

```text
new_connections_during_window =
  total_connections_received(t2)
  - total_connections_received(t1)

rejections_during_window =
  rejected_connections(t2)
  - rejected_connections(t1)
```

Nếu Redis restart, counters có thể reset; bộ thu metric phải chú ý `uptime_in_seconds`/process identity để tránh diễn giải chênh lệch âm thành không có vấn đề.

### 17.2. Dấu hiệu connection churn

Một hệ thống có `connected_clients` khoảng 500 khá ổn định nhưng `total_connections_received` tăng hàng chục nghìn mỗi phút có thể đang mở/đóng connection liên tục. Điều này tạo chi phí TCP/TLS/auth và có thể tăng latency dù snapshot `CLIENT LIST` không quá lớn.

Ngược lại, hàng nghìn connection long-lived có thể phù hợp với số instance/pool của hệ thống nếu có capacity và giới hạn rõ ràng.

## 18. blocked_clients: không phải cứ block là Redis nghẽn

Redis có các lệnh blocking hợp lệ:

```redis
BLPOP jobs:queue 0
BRPOP jobs:queue 0
XREAD BLOCK 30000 STREAMS jobs:events $
XREADGROUP GROUP workers consumer-1 BLOCK 30000 STREAMS jobs:events >
```

Một Redis client đang đợi item/message bằng lệnh blocking có thể được tính vào `blocked_clients` và có flag kiểu `b` trong `CLIENT LIST`.

**Đây có thể là hoạt động hoàn toàn bình thường.** Một consumer Streams block 30 giây để chờ event không đồng nghĩa Redis server chậm hoặc Java thread bị deadlock.

### 18.1. Điều gì khiến blocked_clients đáng lo?

- Số blocked clients tăng không giới hạn so với worker count dự kiến.
- Nhiều worker mở một connection mới cho mỗi lần gọi blocking mà không tái sử dụng.
- Command blocking dùng sai timeout, không có cancellation hoặc shutdown path.
- Dữ liệu/producer ngừng hoạt động, backlog xử lý nghiệp vụ tăng.
- Các connection khác cùng pool bị starvation vì toàn bộ connection bị dành cho blocking consumers.

### 18.2. Dùng client connection riêng cho consumers

Trong Java, nên cân nhắc tách connection/pool dành cho `BLPOP`/`XREADGROUP BLOCK` với đường GET/SET latency-sensitive, tùy đặc tính thư viện Redis đang dùng. Một blocking operation có thể chiếm tài nguyên connection; cách xử lý cụ thể khác nhau giữa Lettuce/Jedis/driver.

### 18.3. Không tùy tiện CLIENT UNBLOCK

`CLIENT UNBLOCK` là lệnh quản trị có thể đánh thức client đang block, làm thay đổi luồng xử lý nghiệp vụ. Đừng chạy nó chỉ để làm `blocked_clients` giảm trong dashboard. Trước tiên xác định đó là consumer hợp lệ hay connection thật sự bị kẹt.

## 19. Slow clients và output buffers: khi người nhận không theo kịp

Một Redis process có thể xử lý `PUBLISH` rất nhanh nhưng subscriber Java lại xử lý message chậm. Dữ liệu phản hồi chưa gửi hết có thể tích tụ trong **output buffers** của connection.

### 19.1. Tín hiệu cần quan sát

```bash
redis-cli -p 16379 CLIENT LIST TYPE pubsub
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO memory
```

Trên phiên bản có hỗ trợ, so sánh các field `omem`, `obl`, `oll`, `tot-mem` giữa các snapshot. Nếu một connection có output buffer tăng đều, hãy xem:

1. Tốc độ publisher so với tốc độ xử lý subscriber.
2. Network RTT/bandwidth giữa Redis và client.
3. CPU/GC hoặc backpressure phía JVM.
4. Payload message và số lượng subscriptions.
5. Giới hạn output buffer theo client type.

### 19.2. Client-output-buffer-limit là rào bảo vệ, không phải băng thông miễn phí

Redis có cấu hình `client-output-buffer-limit` cho các loại clients phù hợp. Khi output buffer tăng vượt ngưỡng áp dụng, Redis có thể đóng kết nối để bảo vệ server.

Một subscriber bị disconnect vì buffer limit có thể **bỏ lỡ Pub/Sub messages** trong lúc offline. Với sự kiện cần xử lý chắc chắn, Redis Streams và cơ chế ACK/recovery hoặc một broker bền vững phù hợp hơn Pub/Sub thuần túy.

### 19.3. Không dùng MONITOR như cách mặc định để hiểu slow client

`MONITOR` có thể phát sinh lượng output lớn, gây overhead và lộ payload nhạy cảm. Đừng chạy `MONITOR` lâu trên production để kiểm tra vài connection. Ưu tiên `INFO`/`CLIENT LIST`, metrics và trace Java.

## 20. Quan sát replication connections

Redis primary có thể giữ những connection phục vụ replication tới replicas. Không nên coi chúng là HTTP clients bị leak:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO replication
redis-cli -p 16379 CLIENT LIST
```

### 20.1. Vì sao một replica chiếm output buffer?

Primary cần chuyển replication stream đến replica. Nếu replica hoặc network nhận chậm:

- Replication lag có thể tăng.
- Buffer/backlog liên quan có thể tăng.
- Replica có thể phải partial/full resync khi link gián đoạn.
- Memory pressure và throughput của primary có thể bị ảnh hưởng.

`CLIENT LIST` giúp quan sát connection, nhưng **`INFO replication` mới phù hợp** để hiểu offset/lag, trạng thái replica và backlog. Không chỉ đọc `omem` rồi kết luận “replica chắc chắn mất dữ liệu”.

### 20.2. Replication offset không cho biết key nào thiếu

Giữa primary và replica, chênh lệch offset là chênh lệch vị trí stream, không phải count of keys. Muốn đánh giá tính đúng của dữ liệu nghiệp vụ, cần test/đối soát theo giao thức đã thiết kế, không chỉ một ngưỡng bytes.

### 20.3. WAIT không biến ROLE thành durability check

`WAIT` có thể chờ các replica ACK replication offset của những write trước đó trên **cùng client connection**. Nhưng `ROLE` chỉ báo trạng thái node và tiến độ theo ảnh chụp; nó không xác nhận riêng một operation Java và không chứng minh AOF fsync.

## 21. Redis Sentinel: kiểm tra đúng primary sau chuyển đổi

Trong Redis Sentinel, client có thể cần hỏi nhiều Sentinel endpoints để tìm primary của tên logic `mymaster`:

```bash
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26380 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26381 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Sau đó kiểm tra `ROLE`/`INFO replication` **trực tiếp trên Redis node mới**. Nếu client vẫn kết nối primary cũ đã bị chuyển thành replica, lệnh ghi có thể trả `READONLY`.

### 21.1. Một failover có nhiều mốc

```text
Sentinel phát hiện primary có vấn đề
       |
       v
SDOWN / ODOWN / leader election
       |
       v
Replica được promote -> ROLE thay đổi
       |
       v
Sentinel công bố địa chỉ primary mới
       |
       v
Java client reconnect / refresh endpoint
       |
       v
Business readiness và request thành công trở lại
```

**ROLE đổi thành master không chứng minh mọi Java client đã quay lại phục vụ.** Cần đo thời điểm request thành công thực sự sau reconnect và kiểm tra kết quả ghi không chắc chắn.

### 21.2. Không tự ép role trong lúc chẩn đoán

`REPLICAOF NO ONE` và `SENTINEL FAILOVER` là thao tác **thay đổi topology**, không phải lệnh kiểm tra. Trong tình huống partition, thao tác thiếu kiểm soát có thể tạo split brain/data divergence. Dùng `ROLE` và API quan sát trước, chỉ chuyển đổi theo runbook được duyệt.

## 22. Redis Cluster: ROLE theo node, không phải toàn cụm

Trong Redis Cluster, các primary sở hữu những hash slots khác nhau. `ROLE` trên một node trả role **của node đó**; `CLIENT LIST` trên node đó chỉ thấy connections tới node đó.

```mermaid
flowchart LR
    J["Java Cluster-aware client"] --> A["Primary A: slots thuộc A"]
    J --> B["Primary B: slots thuộc B"]
    J --> C["Primary C: slots thuộc C"]
    A --> RA["Replica A1"]
    B --> RB["Replica B1"]
    C --> RC["Replica C1"]
    A -.-> LA["ROLE + CLIENT LIST ở A"]
    B -.-> LB["ROLE + CLIENT LIST ở B"]
    C -.-> LC["ROLE + CLIENT LIST ở C"]
```

### 22.1. Xác minh topology thực tế

```bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
```

Ở các phiên bản hỗ trợ:

```bash
redis-cli -c -p 7000 CLUSTER SHARDS
```

`CLUSTER SHARDS`/`CLUSTER SLOTS` giúp biết slot owners. `CLUSTER INFO` cho biết trạng thái cụm. Không dùng `ROLE` một mình để suy primary nào giữ key `user:{42}:profile`.

### 22.2. MOVED, ASK và READONLY cần đọc khác nhau

- `MOVED`: slot được node khác sở hữu; client cần cập nhật topology/route.
- `ASK`: redirect tạm thời trong slot migration; client cần hỗ trợ `ASKING` phù hợp.
- `READONLY`: thường là write được gửi tới replica/node không nhận write.

Khi lệnh có outcome UNKNOWN do network timeout, retry phải có idempotency; không coi mọi redirect hoặc reconnect là bằng chứng lệnh cũ chưa chạy.

### 22.3. Tổng hợp metrics theo primary

Một Cluster có tổng 10.000 connections nhưng 8.000 tập trung vào một primary có thể đang mất cân bằng routing/hot slot. Dashboard nên gắn nhãn node ID, role, shard/slot-owner và workload liên quan, thay vì chỉ hiển thị **một tổng số connection**.

## 23. Java Lettuce: kết nối, ROLE và INFO trong một probe

Ví dụ sau minh họa kết nối tới **một Redis standalone/node cụ thể** bằng Lettuce và lấy tín hiệu quan sát. Nó không thực hiện write nghiệp vụ hay thay đổi server configuration.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConnectionInspection {
    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://127.0.0.1:16379");
        try (StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            RedisCommands<String, String> commands = conn.sync();

            commands.clientSetname("redis-observer");
            String pong = commands.ping();
            Object role = commands.role();
            String clientInfo = commands.info("clients");
            String replicationInfo = commands.info("replication");

            System.out.println("PING=" + pong);
            System.out.println("ROLE=" + role);

            // Lab only. Trong production, parse các field cần thiết
            // và xuất metric, không dump toàn bộ INFO/CLIENT LIST.
            System.out.println(clientInfo);
            System.out.println(replicationInfo);
        } finally {
            client.shutdown();
        }
    }
}
```

**Giới hạn và lưu ý:**

- Cần dependency Lettuce tương thích với các API; kiểm thử bằng phiên bản dự án thực tế.
- Endpoint, auth và TLS ở trên **chỉ dành cho lab**; production cần dùng secrets/configuration an toàn.
- `ROLE` trả cấu trúc dữ liệu; **không** hardcode cách `toString()` của đối tượng Java làm parser production.
- `INFO`/`CLIENT SETNAME` có thể bị giới hạn bởi ACL hoặc managed service.
- Code này không tự xử lý failover Sentinel/Cluster. Với Cluster, phải truy vấn/đánh giá từng node theo topology.
- Một lần `PING` thành công **không** khẳng định hệ thống đáp ứng SLO hoặc dữ liệu đã khôi phục đủ.

### 23.1. CLIENT LIST từ Java

Khi API client/ACL hỗ trợ, có thể gọi command `CLIENT LIST` qua Lettuce hoặc Spring Data Redis. Tuy nhiên kết quả chứa IP, connection name, ACL user và các chi tiết vận hành: **không ghi nguyên danh sách này vào logs production** hay gắn raw `addr`/`name` làm metric labels cardinality cao.

Chỉ lấy các fields phục vụ chẩn đoán, ví dụ tổng số connection theo role/service được phép, output buffer cao, và dùng collector quan sát riêng với phân quyền tối thiểu.

### 23.2. Một kết nối debug khác connection đang lỗi

Java probe tạo **connection mới**. Nó có thể `PING` thành công trong khi connection cũ của service đang mất hoặc đang trỏ tới node cũ. Vì vậy muốn chẩn đoán issue từ pool thật, cần instrument **driver connection lifecycle**, timeout và route của request thực, không chỉ chạy một RedisClient riêng.

## 24. Mẫu readiness: từ PONG tới workload phù hợp

**Liveness** hỏi process còn hoạt động hay không. **Readiness** hỏi instance có nên nhận loại traffic hiện tại hay không.

### 24.1. Một quy trình kiểm tra thực tế

```text
connectivityCheck():
    kiểm tra DNS / TCP / TLS / ACL
    nếu lỗi -> NOT_READY

    gửi PING với timeout hữu hạn
    nếu không hợp lệ -> NOT_READY

    đọc ROLE và INFO replication nếu có quyền
    nếu workload cần write và endpoint là replica -> NOT_READY
    nếu replica read workload chưa sync đủ -> NOT_READY

    nếu đang LOADING hoặc đang chuyển topology -> NOT_READY
    nếu cần Cluster slots mà slot coverage chưa ổn -> NOT_READY
    nếu có index/function bắt buộc chưa ready -> NOT_READY

    kiểm tra điều kiện ứng dụng được phép và an toàn
    return READY
```

Đây là **pseudocode thiết kế**. Không nhất thiết mỗi health request phải chạy `ROLE`/`INFO`; nên dùng caching/metrics tần suất hợp lý để tránh tạo tải giám sát vô ích.

### 24.2. Không dùng key có TTL làm dấu sẵn sàng đơn giản

Một `GET health:ready` trả null có thể vì key hết TTL/evicted, không phải Redis bị mất dữ liệu. Nếu cần data invariant, chọn marker/nguồn có lifecycle và hợp đồng rõ ràng; không dùng `SET health:ok` làm check liveness mặc định vì nó thay đổi dataset và có thể gặp OOM/replication.

### 24.3. Đọc từ replica cần yêu cầu cụ thể

Readiness của replica phụ thuộc workload:

| Workload | Cần gì ngoài PONG? |
| --- | --- |
| Cache eventual consistency | Replica online, lag trong mức chấp nhận |
| Read-your-write nghiêm ngặt | Đọc primary hoặc cơ chế consistency khác |
| Consumer Streams | Stream/group tồn tại, pending recovery, worker lease/idempotency |
| Redis Cluster client | Slot routing, primary reachable, redirect/failover behavior |
| Search/Vector index | Index/function/module đã sẵn sàng, query đặc trưng hoạt động |

Không có một check `PING` chung bao quát mọi loại readiness.

## 25. Connection pool: phân biệt tăng connections bình thường và leak

Một Java service mở thêm instances khi autoscaling có thể làm tổng `connected_clients` tăng đáng kể. Không nên tự động gọi đó là leak.

### 25.1. Ví dụ tính số connection kỳ vọng

Giả sử **minh họa**:

```text
12 Java service instances
Mỗi instance có pool tối đa 16 connections cho một Redis node
Tối đa từ các pool này: 12 × 16 = 192 connections
```

Đây chỉ là **ước lượng theo cấu hình đã giả định**, chưa tính observers, Sentinel, replica, cluster connections, connection riêng cho blocking workers hay cách Lettuce multiplex thay vì dùng đúng pool 16 connections. Không lấy 192 làm giới hạn thực tế nếu chưa đo.

### 25.2. Dấu hiệu leak đáng tin hơn

- Số connected clients tăng đều **khi số instance và traffic không tăng**.
- Nhiều connections cùng tên/ACL user, tạo mới liên tục, age thấp.
- Java pool active tăng không giảm, pending borrowers tăng.
- Lỗi maxclients hoặc OS file descriptor tăng.
- Sau khi workload kết thúc, các connection không trở về baseline như hợp đồng pooling.

### 25.3. Nên làm gì khi gần maxclients?

1. Đo `connected_clients` và `total_connections_received` theo thời gian.
2. Kiểm tra `CONFIG GET maxclients` bằng account được phép.
3. So sánh với OS file descriptor limit và listener config.
4. Xác định service nào tạo connections dựa trên name, ACL user và tracing.
5. Sửa connection lifecycle, pool, reconnect loop hoặc autoscaling.
6. Chỉ thay `maxclients` khi đã đánh giá resource headroom và security.

Tăng `maxclients` mà không sửa connection leak có thể chuyển điểm nghẽn sang RAM/file descriptors.

## 26. Phương pháp giám sát kết hợp: dashboard và cảnh báo

Các metric nên nhóm theo **node/role/shard**, không chỉ hiển thị tổng.

| Nhóm | Metric/event | Vì sao quan trọng |
| --- | --- | --- |
| Connectivity | Successful PING, connect failures, TLS/auth failures | Phân biệt network với Redis protocol |
| Role | Current role, role changes | Phát hiện failover và stale endpoints |
| Replication | Link status, lag/offset, sync-in-progress | Đánh giá replica readiness |
| Connections | connected_clients, new connections/s | Capacity và connection churn |
| Rejections | rejected_connections/s | Gần maxclients hoặc điều kiện từ chối |
| Blocked | blocked_clients | Phát hiện consumers và pool starvation |
| Buffers | client output/input memory, high-water marks | Slow consumers và memory pressure |
| Commands | ops/s, errors/s, command latency | Hiệu năng và loại lỗi |
| Persistence | loading, AOF/RDB last status | Startup/failover và durability |
| Application | Pool pending, reconnect rate, HTTP p99 | Ảnh hưởng người dùng thực |
| Business | Unknown writes, reconciliation pending | Bảo vệ tính đúng sau lỗi mạng |

### 26.1. Ví dụ cảnh báo có điều kiện

Không nên dùng các ngưỡng cứng cho mọi Redis deployment. Các **ý tưởng alert**:

- `connected_clients / maxclients` tăng đến vùng nguy hiểm **và** vẫn tiếp tục tăng.
- `rejected_connections` delta > 0 trong vài cửa sổ liên tiếp.
- Output buffer của một nhóm subscriber tăng đều cùng với disconnects.
- Replica link down hoặc lag vượt ngưỡng SLO cho workload đọc.
- Role thay đổi không mong đợi hoặc Cluster slot coverage bất thường.
- Java reconnect storms đi kèm API error rate tăng.

Ngưỡng và thời lượng cụ thể phải lấy từ capacity test/baseline của hệ thống, tránh cảnh báo nhiễu khi có deployment/scale event hợp lệ.

### 26.2. Vì sao không poll CLIENT LIST mỗi giây trên cluster lớn?

Truy xuất danh sách hàng nghìn/mười nghìn connections tạo chi phí CPU, network và khối log đáng kể; tăng nguy cơ lộ IP, user và metadata nhạy cảm. Hãy dùng `INFO clients` để thu thập metric thường xuyên hơn, dùng `CLIENT LIST` như công cụ **điều tra có chủ đích** hoặc lấy mẫu giới hạn.

## 27. Runbook: Java báo READONLY sau failover

**Triệu chứng:** API ghi dữ liệu trả `READONLY`, nhưng chạy `PING` vẫn thấy `PONG`.

1. Xác định Redis endpoint mà **Java connection thật sự** đang dùng; ghi thời điểm và node ID nếu có.
2. Chạy `ROLE` trên node đó. Nếu node đã là `slave`, đây là một hướng giải thích lỗi ghi.
3. Kiểm tra `INFO replication` để biết primary mới hoặc replication link.
4. Với Sentinel, hỏi nhiều Sentinel endpoints bằng `SENTINEL GET-MASTER-ADDR-BY-NAME`; với Cluster, kiểm tra `CLUSTER SHARDS`/topology.
5. Kiểm tra Lettuce/Jedis đã bật Sentinel/Cluster-aware mode, có refresh topology và reconnect không.
6. So sánh connection pool cũ/mới bằng metric Java; tránh giữ socket trỏ tới role cũ.
7. Đánh giá các write mất reply trong lúc failover: dùng idempotency/đối soát, không retry `INCR`/`XADD` mù.
8. Xác minh API write/read thực sự trở lại READY và không còn error rate bất thường.

**Không làm:** ép replica nhận ghi hoặc tự chạy `REPLICAOF NO ONE` chỉ vì muốn xóa lỗi `READONLY`. Đó là thay đổi topology có thể gây data divergence.

## 28. Runbook: connected_clients tăng nhanh, Java timeout

**Triệu chứng:** service thỉnh thoảng timeout; `INFO clients` cho thấy connected clients tăng, `CLIENT LIST` có nhiều connection mới.

1. Đọc `INFO clients`/`INFO stats` theo thời gian, tính new connections/s và rejected/s.
2. Kiểm tra `CONFIG GET maxclients`, OS FD limit và cgroup memory.
3. Dùng `CLIENT LIST` với filter phù hợp để tìm `name`, `user`, `addr` và `age` của nhóm kết nối.
4. Xác minh có deployment/autoscaling mới, load test hoặc reconnect storm không.
5. Kiểm tra Java connection pool: active, idle, borrow wait, release, connection creation, retry behavior.
6. Nếu một node Cluster bị dồn nhiều connection, kiểm tra slot/hot key, topology và routing.
7. Nếu output buffer tăng, xem slow subscriber/replica thay vì chỉ pool leak.
8. Giảm tải/giới hạn reconnect và sửa lifecycle; thay capacity sau khi biết root cause.
9. Xác minh rejected_connections và p99 giảm, connection count quay về baseline.

**Không làm:** `CLIENT KILL TYPE normal` hoặc `CLIENT PAUSE` trên production chỉ để giảm count; các lệnh này có thể làm request nghiệp vụ lỗi và gây reconnect storm nghiêm trọng hơn.

## 29. Runbook: blocked_clients tăng nhưng Redis vẫn PONG

**Triệu chứng:** `blocked_clients` tăng liên tục, trong khi Redis command CPU thấp.

1. Đọc `CLIENT LIST` để xem `flags`/`cmd`; xác định nhiều `BLPOP`, `XREAD` hay `XREADGROUP` có phải workers hợp lệ không.
2. Kiểm tra số producer/consumer và partition group, lag/backlog/PEL nếu dùng Streams.
3. Kiểm tra blocking timeout và cơ chế shutdown/cancellation của Java.
4. Tách connection budget cho blocking consumers và latency-sensitive GET/SET.
5. Nếu không có event mới, blocked connections **có thể đúng thiết kế**, không phải server deadlock.
6. Nếu tồn tại connection không còn owner, dùng quy trình quản lý connection có thông tin ID/owner và chính sách can thiệp rõ ràng.

Không suy “blocked_clients=100 nghĩa 100 Redis server threads bị khóa”. Redis blocking commands là cơ chế chờ phía client/protocol, không đồng nghĩa server xử lý 100 CPU-bound tasks cùng lúc.

## 30. Lab cô lập: ROLE và CLIENT LIST trên Redis standalone

Lab dưới đây chỉ để người học thực hành trên máy/VM có Docker và Redis CLI. **Không thực thi lệnh cấu hình/xóa trên production** và không cần tạo thêm file trong workspace module đang biên soạn.

### 30.1. Khởi động Redis local lab

```bash
docker run -d --name redis-observe-002 \
  -p 127.0.0.1:16379:6379 \
  redis:7.4 redis-server \
    --appendonly no --save ""
```

`redis:7.4` chỉ là một tag minh họa cho Redis 7.x, không có ý khẳng định là phiên bản mới nhất. Lab tắt persistence, nên restart có thể làm mất dữ liệu thử.

Kiểm tra:

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO replication
```

### 30.2. Một client có tên và ID

Mở một phiên tương tác riêng:

```bash
redis-cli -p 16379
```

Trong phiên:

```redis
CLIENT SETNAME lab-reader
CLIENT GETNAME
CLIENT ID
PING
GET lab:obs:002:key
```

Mở một terminal khác và chạy:

```bash
redis-cli -p 16379 CLIENT LIST
redis-cli -p 16379 INFO clients
```

Tìm connection có `name=lab-reader` và so sánh `id`, `age`, `idle`, `cmd`. Khi phiên `lab-reader` đóng, connection sẽ biến mất khỏi một snapshot `CLIENT LIST` mới.

### 30.3. Quan sát blocked client hợp lệ

Mở thêm một terminal:

```bash
redis-cli -p 16379 XREAD BLOCK 30000 \
  STREAMS lab:obs:002:events '$'
```

Trong khoảng 30 giây chờ event, ở terminal khác:

```bash
redis-cli -p 16379 INFO clients
redis-cli -p 16379 CLIENT LIST
```

Bạn có thể thấy `blocked_clients`/flag `b` tăng cho đến khi `XREAD` kết thúc. Kết quả phụ thuộc timing, có client khác cùng lab hay không và phiên bản Redis. Để tạo event:

```bash
redis-cli -p 16379 XADD lab:obs:002:events '*' type CREATED id evt1
```

Sau khi client nhận message hoặc timeout, quan sát `blocked_clients` giảm. **Không dùng `CLIENT UNBLOCK`** khi chưa hiểu cơ chế blocking trong môi trường thật.

### 30.4. Quan sát Pub/Sub connection

Mở terminal subscriber:

```bash
redis-cli -p 16379 SUBSCRIBE lab:obs:002:channel
```

Ở terminal khác:

```bash
redis-cli -p 16379 CLIENT LIST TYPE pubsub
redis-cli -p 16379 PUBLISH lab:obs:002:channel hello
```

Quan sát connection Pub/Sub, `sub` và hành vi subscriber khi message tới. Đóng subscriber rồi `PUBLISH` tiếp để hiểu Pub/Sub không có replay cho client offline.

### 30.5. Dọn lab đúng tài nguyên

```bash
docker stop redis-observe-002
docker rm redis-observe-002
```

Chỉ dùng khi chắc chắn container do bạn tạo và chỉ chứa dữ liệu thử. Không chạy `FLUSHALL` hoặc `CLIENT KILL` trên Redis dùng chung để “làm sạch” lab.

## 31. Lab tùy chọn: primary và replica

Để quan sát sự khác biệt giữa ROLE primary/replica, dùng Docker network riêng khi được phép:

```bash
docker network create redis-role-lab

docker run -d --name redis-role-primary \
  --network redis-role-lab \
  -p 127.0.0.1:16381:6379 \
  redis:7.4 redis-server --appendonly no --save ""

docker run -d --name redis-role-replica \
  --network redis-role-lab \
  -p 127.0.0.1:16382:6379 \
  redis:7.4 redis-server \
    --replicaof redis-role-primary 6379 \
    --appendonly no --save ""
```

Kiểm tra:

```bash
redis-cli -p 16381 ROLE
redis-cli -p 16382 ROLE
redis-cli -p 16381 INFO replication
redis-cli -p 16382 INFO replication
redis-cli -p 16381 CLIENT LIST
```

Trên primary kỳ vọng phản hồi `ROLE` có `master` và danh sách replicas phù hợp. Trên replica kỳ vọng `slave`, địa chỉ primary và trạng thái link sau khi sync.

**Chú ý:** không có Sentinel trong lab này nên **không có automatic failover**; nó chỉ phục vụ quan sát replication. Không dừng primary rồi kỳ vọng replica tự trở thành primary. Dọn khi xong:

```bash
docker stop redis-role-replica redis-role-primary
docker rm redis-role-replica redis-role-primary
docker network rm redis-role-lab
```

Chỉ xóa đúng network/containers của lab, không đụng các tài nguyên production.

## 32. Checklist an toàn và bảo mật khi quan sát connection

`CLIENT LIST` có thể hiển thị địa chỉ IP, tên service, ACL user, command gần đây và các thông tin vận hành nhạy cảm. Một dashboard/debug report cần:

1. **Tài khoản quan sát quyền tối thiểu**, không dùng root/admin key vô điều kiện.
2. **TLS/auth** theo chính sách; không dùng plaintext từ mạng công cộng.
3. **Không log password, access token, raw PII**, hay toàn bộ `CLIENT LIST` vào shared logs.
4. Không gắn client IP, raw connection ID hoặc Redis key làm metric labels vô hạn.
5. Dùng `INFO` tổng hợp cho polling, `CLIENT LIST` theo điều tra có chủ đích.
6. Không dùng `MONITOR` dài hạn nếu chưa đánh giá overhead và bảo mật.
7. Không chạy `CLIENT KILL`, `CLIENT PAUSE`, `CONFIG SET` hoặc `REPLICAOF` như một bước “quan sát”.
8. Ghi thời điểm, node ID, role, Redis version và endpoint khi chia sẻ bằng chứng.
9. Giới hạn retention/quyền xem của log có thông tin topology nội bộ.
10. Tách kết quả **node-specific** với **cluster-wide** để không kết luận sai.

### 32.1. Quan sát không nên làm tình hình xấu hơn

Khi Redis đang có hàng chục nghìn connections và output buffers gần giới hạn, gọi `CLIENT LIST` liên tục rồi đổ toàn bộ kết quả vào log có thể tạo thêm tải. Bắt đầu bằng metric tổng hợp, giảm tần suất truy vấn chi tiết và chọn đúng node.

## 33. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “PING trả PONG nghĩa service đã sẵn sàng ghi.” | Có thể đang là replica hoặc chưa đạt business readiness |
| “ROLE là lệnh đổi node thành primary.” | `ROLE` chỉ đọc thông tin |
| “ROLE=master nghĩa Redis đã fsync mọi write.” | Role khác durability |
| “ROLE=slave nghĩa process đã chết.” | Node đang là replica |
| “ROLE trả master trên một node nghĩa cả Cluster khỏe.” | Chỉ là trạng thái node được hỏi |
| “Sentinel leader chính là Redis primary.” | Sentinel điều phối, Redis replica được promote |
| “Replication offset khác nhau 100 là thiếu 100 key.” | Offset là vị trí stream |
| “Replica connected nghĩa đã theo kịp.” | Cần xem lag và sync state |
| “CLIENT LIST liệt kê tất cả client trong Cluster.” | Chỉ connections tới node đang hỏi |
| “CLIENT LIST là lịch sử tất cả connections.” | Chỉ snapshot hiện tại |
| “CLIENT id là OS file descriptor.” | `id` khác `fd` |
| “age lớn là connection leak.” | Connection pool long-lived có thể bình thường |
| “idle lớn nghĩa socket hỏng.” | Có thể là connection nhàn rỗi/subscriber |
| “flags=b nghĩa Redis CPU bị block.” | Blocking operation có thể đúng thiết kế |
| “cmd=get chứng minh mọi lệnh trước đó là GET.” | Chỉ gợi ý command gần đây |
| “addr luôn là IP thật của JVM.” | Có thể thấy địa chỉ proxy/NAT |
| “name là danh tính đáng tin tuyệt đối.” | Client name tùy chọn, không phải authentication |
| “CLIENT LIST omem lớn chắc chắn do bug Redis.” | Có thể subscriber hoặc network chậm |
| “connected_clients thấp nghĩa không có connection churn.” | Có thể mở/đóng cực nhanh |
| “maxclients lỗi thì cứ tăng limit.” | Phải kiểm tra FD/RAM và leak |
| “NOAUTH nghĩa TCP không kết nối được.” | TCP/protocol có thể đã tới Redis, cần auth |
| “READONLY chỉ cần retry cùng connection.” | Có thể đang trỏ node cũ sau failover |
| “CLIENT KILL là lệnh kiểm tra vô hại.” | Là thao tác ngắt client có tác động nghiệp vụ |
| “MONITOR luôn an toàn để bật liên tục.” | Có thể nặng và lộ payload |
| “INFO clients thay thế hoàn toàn CLIENT LIST.” | Metric tổng hợp không cho chi tiết từng connection |
| “CLIENT LIST thay thế hoàn toàn INFO replication.” | Replication state/lag cần quan sát chuyên biệt |
| “Một RedisClient probe mới chứng minh pool Java cũ khỏe.” | Probe có thể mở connection khác |
| “Cluster MOVED là cùng lỗi READONLY.” | Slot redirect khác role read-only |
| “Có PONG rồi retry INCR vô hạn là an toàn.” | Kết quả ghi cũ có thể UNKNOWN |

## 34. Câu hỏi ôn tập và bài tập vận dụng

1. `ROLE` trả lời câu hỏi gì? Nó có đổi vai trò Redis node không?
2. Ba giá trị mở đầu phổ biến của `ROLE` là gì? Tên phản hồi lịch sử nào vẫn thường gặp?
3. Trên primary, `ROLE` có thể trả những thông tin nào ngoài chuỗi `master`?
4. Replication offset khác số key hoặc số command như thế nào?
5. Trên replica, địa chỉ primary và trạng thái link giúp chẩn đoán điều gì?
6. Nếu replica báo connected nhưng vẫn lag, `ROLE` có chứng minh nó sẵn sàng cho read-after-write nghiêm ngặt không?
7. Khi hỏi `ROLE` trên Sentinel, vì sao output không nên được hiểu là role của Redis dataset server?
8. Khi failover xảy ra, tại sao `ROLE` ở thời điểm t1 không bảo đảm role ở t2?
9. `CLIENT LIST` lấy thông tin từ node nào? Nó có thể liệt kê các client node khác trong Cluster không?
10. Phân biệt `id`, `fd`, `addr` và `laddr` trong `CLIENT LIST`.
11. Vì sao `addr` có thể là địa chỉ NAT/proxy thay vì JVM đang lỗi?
12. `age` lớn khác `idle` lớn ở ý nghĩa nào?
13. Một connection có `flags=b` và `cmd=xreadgroup` có nhất thiết là lỗi không?
14. `sub`, `psub` và `ssub` giúp hiểu điều gì?
15. `qbuf` và `omem` khác nhau về hướng dữ liệu ra sao?
16. Nếu `omem` của một Pub/Sub subscriber tăng liên tục, bạn sẽ kiểm tra ba nguyên nhân nào?
17. Vì sao `cmd=get` không thay thế audit log đầy đủ?
18. `CLIENT LIST TYPE pubsub` có liên quan tới Redis key data type không?
19. `CLIENT SETNAME` giúp điều tra pool Java thế nào? Vì sao tên biến mất sau reconnect?
20. Vì sao tên client không thể thay ACL authentication?
21. `PING` thành công khác readiness của Java workload như thế nào?
22. Trình bày các bước phân biệt TCP failure, TLS failure, `NOAUTH` và `NOPERM`.
23. Khi nào `READONLY` xuất hiện sau Sentinel failover? Nên làm gì?
24. Trong Redis Cluster, vì sao cần `CLUSTER SHARDS`/`CLUSTER SLOTS` ngoài `ROLE`?
25. `connected_clients` khác `total_connections_received` như thế nào?
26. Phân tích tình huống connected_clients ổn định nhưng total_connections_received tăng rất nhanh.
27. Những dấu hiệu nào đáng tin hơn một age lớn khi muốn phát hiện connection leak?
28. `blocked_clients` có thể tăng khi hệ thống hoàn toàn khỏe trong trường hợp nào?
29. Tại sao không nên chạy `CLIENT UNBLOCK` chỉ để cải thiện dashboard?
30. Khi `rejected_connections` tăng, những cấu hình/tài nguyên nào cần kiểm tra?
31. Redis process dùng RAM cao nhưng dataset nhỏ: CLIENT LIST có thể giúp điều tra như thế nào?
32. Một Java probe tạo connection mới và PONG; vì sao điều đó không chứng minh connection pool của service khỏe?
33. Nêu ba loại metric JVM nên ghép với `INFO clients`.
34. Vì sao cần đo role và số connection **theo từng primary** trong Redis Cluster?
35. Thiết kế alert kết hợp connected_clients, maxclients, rejected_connections và reconnect rate.
36. Tại sao không nên poll toàn bộ CLIENT LIST mỗi giây ở production có hàng chục nghìn connections?
37. Dựng lab hai Redis data nodes: quan sát `ROLE` trên primary và replica rồi đối chiếu `INFO replication`.
38. Dựng lab `XREAD BLOCK`, so sánh `blocked_clients` trước/trong/sau lệnh.
39. Thiết kế runbook xử lý Java `READONLY` sau failover mà không ép đổi role thủ công.
40. Thiết kế runbook xử lý output buffer Pub/Sub tăng nhanh, có cân nhắc message loss và Streams.
41. Chỉ ra giới hạn của `ROLE`/`CLIENT LIST` khi phải đánh giá RPO/RTO và tính đúng của một write bị timeout.
42. Xây checklist readiness cho service chỉ đọc cache eventual consistency và service ghi dữ liệu nghiệp vụ; hai checklist khác nhau ra sao?

**Ghi nhớ:** `ROLE` trả lời **Redis process này đang giữ vai trò nào**, còn `CLIENT LIST` trả lời **những connections nào đang gắn với chính process đó tại thời điểm hỏi**. `ROLE` không tạo failover và replication offset không bảo đảm fsync; `CLIENT LIST` không phải lịch sử đầy đủ hoặc danh sách toàn Redis Cluster. Kết hợp `PING` với `INFO replication`, `INFO clients`, `INFO stats`, client buffers và metric Java để phân biệt lỗi network/TLS/ACL, node đổi role, replica lag, connection churn/leak, blocked consumers và slow subscribers. Quan sát theo đúng node/role/shard, phân loại kết quả ghi UNKNOWN khi timeout và dùng readiness theo nghiệp vụ; **không coi PONG, ROLE=master hoặc số connected_clients thấp là bằng chứng hệ thống đã khôi phục đầy đủ**.
