# Tên node, DNS và kết nối mạng nội bộ cụm RabbitMQ

## Mục tiêu bài học

Trong RabbitMQ, một **cluster** là nhóm các broker node phối hợp để dùng chung thông tin định tuyến và quản trị, tạo nền tảng cho queue/stream có replica và cơ chế chịu lỗi. Tuy nhiên, để các node có thể làm việc cùng nhau, chúng phải **định danh chính xác**, **phân giải hostname hai chiều** và **kết nối mạng qua những cổng nội bộ phù hợp**. Chỉ cần một node đổi hostname, bản ghi DNS sai, hoặc firewall đóng cổng Erlang distribution, cluster có thể không hình thành, không khởi động lại đúng hoặc bị phân vùng mạng.

Bài này thuộc chương **Cụm và tính sẵn sàng** của module RabbitMQ, phục vụ hệ thống nhắn tin bất đồng bộ với exchange, queue, binding và publisher/consumer qua Java hoặc Spring AMQP. Sau bài học, bạn có thể:

1. Hiểu cấu trúc node name `<prefix>@<hostname>`, phân biệt **short node name** và **long node name (FQDN)**.
2. Thiết kế hostname/DNS ổn định trên VM, container và Kubernetes; kiểm tra khả năng phân giải tên **từ tất cả các node**.
3. Phân biệt **Erlang distribution**, `epmd`, cổng AMQP cho client, cổng quản trị và cổng replication của RabbitMQ Streams.
4. Cấu hình môi trường node, Erlang cookie và firewall/network policy phù hợp; dùng công cụ CLI để xác minh từng lớp.
5. Chẩn đoán lỗi `nodedown`, cookie mismatch, node mất kết nối, DNS thay đổi, network partition và các ảnh hưởng đến quorum queue.

> Ví dụ dùng cụm giả định ba node trên mạng nội bộ. Các địa chỉ IP, DNS và biến môi trường chỉ minh họa; khi triển khai phải kiểm tra phiên bản RabbitMQ/Erlang, sơ đồ mạng và phương thức quản lý cấu hình của tổ chức. Các lệnh shell ở đây chủ yếu dành cho Linux/Bash.

## 1. Node name là định danh của broker

RabbitMQ dùng **Erlang node name** để nhận diện từng thành viên cluster:

```text
<node-prefix>@<hostname>

rabbit@rmq-a
rabbit@rmq-b
rabbit@rmq-c
```

Hai thành phần có ý nghĩa riêng:

- **Prefix:** phần trước dấu `@`, thường là `rabbit`. Nếu chạy nhiều RabbitMQ node trên cùng một máy vật lý, cần prefix khác nhau như `rabbit1@lab-host`, `rabbit2@lab-host`.
- **Hostname:** phần sau dấu `@`, phải có thể được các node khác và công cụ CLI phân giải thành địa chỉ liên lạc đúng. Đây là phần tham gia nhận diện node, không phải chỉ là một mô tả trang trí.

Node name phải **duy nhất** trong cluster. `rabbit@rmq-a` và `rabbit@rmq-b` là hai node khác nhau, dù cùng chạy phần mềm RabbitMQ với cùng cấu hình logic.

RabbitMQ thường tự tạo node name với prefix `rabbit` và hostname máy nếu không thiết lập `RABBITMQ_NODENAME`. Trong production nên xác định rõ tên và tính ổn định của nó; tránh phụ thuộc vào hostname container ngẫu nhiên sau mỗi lần khởi động.

### 1.1. Tên ngắn và tên dài

| Dạng | Ví dụ | Khi phù hợp | Điểm phải đảm bảo |
| --- | --- | --- | --- |
| **Short name** | `rabbit@rmq-a` | Môi trường có hostname ngắn ổn định và resolver nội bộ nhất quán | `rmq-a` phải phân giải được từ mọi peer và nơi chạy CLI |
| **Long name** | `rabbit@rmq-a.messaging.example.internal` | Nhiều subnet, DNS theo domain, VM/Kubernetes cần FQDN rõ ràng | Tất cả node và CLI phải dùng chế độ **longnames** |
| **Không phù hợp cho cluster** | `rabbit@localhost` hoặc tên container thay đổi liên tục | Có thể chạy broker đơn lẻ/lab cực nhỏ | `localhost` từ node khác chỉ chính node đó; hostname thay đổi làm đổi định danh |

**Đừng trộn** `rabbit@rmq-a` (short) và `rabbit@rmq-b.messaging.example.internal` (long) trong cùng thiết kế cluster. Chọn một chính sách đặt tên thống nhất cho tất cả thành viên và công cụ quản trị.

Ví dụ cấu hình tên ngắn ở node A trong môi trường thử nghiệm:

```bash
# Ví dụ trong môi trường khởi chạy RabbitMQ bằng shell
export RABBITMQ_NODENAME=rabbit@rmq-a

# Server đọc các biến môi trường này khi khởi động
rabbitmq-server
```

Ví dụ tên dài ở node A:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-a.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true

rabbitmq-server
```

Trong triển khai systemd/container/Helm, đặt biến ở **cấu hình dịch vụ/manifest** thay vì chỉ export trong phiên shell của người quản trị. Khi đổi tên node đang mang dữ liệu, phải lập kế hoạch migration/khôi phục riêng; không coi việc sửa `RABBITMQ_NODENAME` là một thay đổi không tác động.

Với long name, CLI phải cùng chế độ. Ví dụ:

```bash
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal status

rabbitmqctl --longnames \
  -n rabbit@rmq-a.messaging.example.internal cluster_status
```

Có thể đặt `RABBITMQ_USE_LONGNAME=true` trong môi trường của CLI. Nếu node chạy short name, truyền `--longnames` cho CLI một cách tùy tiện sẽ khiến CLI tìm sai tên.

### 1.2. Vì sao hostname phải giữ ổn định?

RabbitMQ dùng node name trong metadata và liên kết giữa các peer. Thông thường đường dẫn database của node cũng liên quan đến tên node. Nếu hệ điều hành/container đổi hostname và broker tự tạo node name mới, RabbitMQ có thể khởi chạy như một **node khác** với thư mục dữ liệu khác; người vận hành tưởng dữ liệu bị mất hoặc node cũ “biến mất” khỏi cluster.

Ví dụ không an toàn:

```text
Lần chạy 1: rabbit@pod-8f41a  → thư mục dữ liệu của node A
Lần chạy 2: rabbit@pod-bc932  → node name khác, không tương ứng dữ liệu A
```

Thiết kế an toàn:

```text
Node identity ổn định: rabbit@rmq-a.messaging.example.internal
DNS / IP có thể được quản lý lại có kiểm soát
PVC / storage của node vẫn gắn đúng định danh đã được thiết kế
```

**Không đổi node name trực tiếp trên cluster đang chạy** chỉ để “sửa DNS”. Cần xác định nguyên nhân DNS, rồi thực hiện quy trình thay đổi host identity/cluster membership được phiên bản RabbitMQ hỗ trợ.

## 2. DNS: điều kiện tiên quyết để node nhìn thấy nhau

Cluster dựa trên tên node để liên lạc. Vì vậy, các node phải phân giải hostname của:

1. **Chính node đó**.
2. **Mọi thành viên khác** trong cluster.
3. **Máy chạy công cụ CLI** khi công cụ cần liên lạc/định danh từ bên ngoài node.

Các phương án phân giải phổ biến:

- **DNS nội bộ:** bản ghi A/AAAA hoặc vùng DNS riêng, phù hợp production.
- **`/etc/hosts`:** hữu ích trong phòng lab nhỏ có IP ổn định; khi mở rộng dễ bị cấu hình lệch giữa các máy.
- **Resolver tùy chỉnh của Erlang:** dùng khi hệ thống có hạn chế đặc biệt; cần kiểm tra cách JVM/OS/Erlang cùng phân giải tên.
- **DNS Kubernetes:** bản ghi Service và pod ổn định trong StatefulSet/headless Service; cần cho phép DNS sẵn sàng trước khi RabbitMQ khởi động.

### 2.1. Ví dụ DNS cho ba VM nội bộ

Giả sử có ba node:

| Node name | DNS phải phân giải | IP ví dụ |
| --- | --- | --- |
| `rabbit@rmq-a.messaging.example.internal` | `rmq-a.messaging.example.internal` | `10.10.20.11` |
| `rabbit@rmq-b.messaging.example.internal` | `rmq-b.messaging.example.internal` | `10.10.20.12` |
| `rabbit@rmq-c.messaging.example.internal` | `rmq-c.messaging.example.internal` | `10.10.20.13` |

Trên **cả ba máy**, chạy thử:

```bash
getent hosts rmq-a.messaging.example.internal
getent hosts rmq-b.messaging.example.internal
getent hosts rmq-c.messaging.example.internal

# Nếu có dig, kiểm tra bản ghi trực tiếp của DNS nội bộ
dig +short A rmq-a.messaging.example.internal
dig +short A rmq-b.messaging.example.internal
dig +short A rmq-c.messaging.example.internal
```

Kết quả dự kiến phải tương ứng IP đúng của từng node. Nếu dùng IPv6, kiểm tra bản ghi AAAA và cấu hình Erlang distribution tương thích; không chỉ dựa vào `ping` hoặc DNS A record.

**Lưu ý:** `getent` phản ánh phương thức lookup của hệ điều hành, gồm cả `/etc/hosts`; `dig` chủ yếu hỏi DNS. Có thể `getent` thành công nhưng `dig` không thấy bản ghi nếu hostname nằm trong hosts file. Để biết cách **Erlang runtime** nhìn thấy hostname, nên dùng công cụ RabbitMQ chuyên dụng.

### 2.2. Kiểm tra từ góc nhìn Erlang/RabbitMQ

RabbitMQ cung cấp:

```bash
# Kiểm tra resolver đang dùng
rabbitmq-diagnostics resolver_info

# CLI tại máy đang chạy tự resolve tên đối tượng, không cần kết nối node
rabbitmq-diagnostics resolve_hostname \
  rmq-b.messaging.example.internal \
  --address-family IPv4 --offline

# Yêu cầu runtime node A resolve hostname node B
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal \
  resolve_hostname rmq-b.messaging.example.internal \
  --address-family IPv4
```

Nếu kết quả từ node A và kết quả trên máy chạy CLI khác nhau, hãy so sánh cấu hình resolver, `/etc/resolv.conf`, `/etc/hosts` và chính sách DNS/container runtime. Đặc biệt, một lệnh chạy trực tiếp trên máy quản trị không chứng minh node RabbitMQ bên trong pod/VM cũng phân giải được tên đó.

### 2.3. Những lỗi DNS hay gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Một node resolve tên A, node khác không | DNS nội bộ không nhất quán, khác `/etc/hosts` hoặc search domain | Chạy cùng lệnh từ mọi node, kiểm tra resolver và DNS server thực tế |
| CLI báo `nodedown` dù broker vẫn chạy | CLI hướng tới sai hostname, short/long mode hoặc tên bị đổi | So sánh node name chính xác, `--longnames` và resolver |
| Container khởi động sớm rồi không join được | DNS/Service chưa sẵn sàng ở thời điểm RabbitMQ boot | Xác minh DNS trước startup và readiness/bootstrap |
| Tên pod có sau restart nhưng RabbitMQ không thấy dữ liệu cũ | Pod có hostname mới, database node name cũ | Kiểm tra StatefulSet/persistent identity/PVC, không reset dữ liệu tùy tiện |
| Kết nối bằng IP được, bằng hostname lỗi | DNS A/AAAA sai, stale cache hoặc policy IPv4/IPv6 khác nhau | Kiểm tra resolver và cấu hình address family |
| DNS trả IP private đúng nhưng traffic vẫn bị chặn | NetworkPolicy, security group, firewall, routing | Kiểm tra TCP ports và quy tắc mạng giữa các peer |

**DNS không phải peer discovery.** DNS chỉ giúp chuyển hostname thành IP. Cơ chế **cluster formation/peer discovery** quyết định các node nào cần hình thành cluster và cách chúng nhận biết thành viên. Hai phần liên quan nhưng không thay thế nhau.

## 3. Các cổng mạng cần phân biệt

RabbitMQ dùng nhiều giao thức và listener khác nhau. Một cluster có thể nhận message bình thường trên cổng AMQP nhưng vẫn **không thể kết nối giữa các node** nếu cổng Erlang distribution bị chặn.

| Cổng TCP mặc định | Dùng cho | Ai cần truy cập? | Chú ý |
| --- | --- | --- | --- |
| **4369** | Erlang Port Mapper Daemon (`epmd`) | Node khác/CLI trong vùng quản trị được phép | Hỗ trợ tìm cổng Erlang distribution của node trên host |
| **25672** | **Erlang distribution** giữa RabbitMQ nodes và liên lạc CLI | Các node trong cluster, máy CLI được phép | Mặc định tính theo cổng AMQP + 20000; có thể đổi bằng cấu hình |
| **35672–35682** | Khoảng cổng phân phối **phía công cụ CLI** | Môi trường chạy CLI, tùy hướng kết nối và firewall | Mặc định tính theo distribution port +10000 đến +10010; không phải cổng client AMQP của broker |
| **6000–6500** | Replication của **RabbitMQ Streams** | Node tham gia stream replication khi tính năng dùng | Xác minh theo phiên bản/cấu hình stream |
| **5672** | Client AMQP không TLS | Publisher/consumer ứng dụng nếu được phép | Không đủ cho cluster nếu thiếu 4369 và 25672 |
| **5671** | Client AMQP qua TLS | Publisher/consumer ứng dụng nếu bật TLS | TLS client không đồng nghĩa đã bật TLS inter-node |
| **5552 / 5551** | Stream protocol client, không TLS / có TLS | Ứng dụng Stream client | Khác với các cổng stream replication |
| **15672 / 15671** | Management HTTP / HTTPS | Người vận hành, automation được cấp quyền | Chỉ hoạt động nếu plugin Management bật và listener được cấu hình |

### 3.1. EPMD và Erlang distribution hoạt động thế nào?

`epmd` là daemon chạy gần một RabbitMQ node để peer hoặc CLI hỏi **node Erlang đang lắng nghe ở cổng nào**. Sau khi tìm được cổng, các peer thiết lập kết nối **Erlang distribution** để trao đổi thông tin cần thiết.

```text
node A: rabbit@rmq-a                   node B: rabbit@rmq-b
        |                                       |
        | (1) Resolve rmq-b -> IP B             |
        |-------------------------------------->|
        | (2) TCP tới EPMD trên B:4369          |
        |-------------------------------------->|
        | (3) EPMD trả cổng Erlang distribution |
        |<--------------------------------------|
        | (4) TCP tới B:25672                   |
        |-------------------------------------->|
        | (5) Erlang cookie / distribution auth |
        |<------------------------------------->|
        | (6) Cluster communications            |
        |<=====================================>|
```

Nếu 4369 mở mà 25672 bị firewall chặn, bước tìm cổng có thể thành công nhưng kết nối distribution sẽ thất bại. Nếu cùng cổng và DNS đều ổn mà cookie khác nhau, bước xác thực Erlang vẫn thất bại.

Giá trị **25672** là mặc định cho phần lớn triển khai khi AMQP port 5672. Nếu thay đổi port distribution bằng biến `RABBITMQ_DIST_PORT` hoặc cấu hình tương đương, bảng firewall phải dùng **cổng hiệu lực thật**, không mặc định luôn là 25672.

### 3.2. Mở đúng phạm vi, không công khai cổng nội bộ

Trong production, 4369 và cổng Erlang distribution nên chỉ truy cập được giữa **các node cluster** và **máy quản trị có kiểm soát**. Không mở các cổng này công khai Internet. Ưu tiên private subnet, firewall/security group hoặc Kubernetes NetworkPolicy chặn nguồn không được phép.

Một mô hình kết nối cơ bản:

```text
                    App A / Java publisher
                           |
                      5671/TLS
                           |
                 internal LB / Service
                       /   |   \
                     /     |     \
                 rmq-a   rmq-b   rmq-c
                   ↔       ↔       ↔
               4369 + distribution 25672
               (và 6000–6500 nếu Streams)
```

**Các cổng nội bộ cần được mở theo hai hướng node A ↔ B**. Với firewall stateful, traffic trả về của kết nối đã thiết lập thường tự được cho phép; với firewall stateless cần xem xét đầy đủ cổng nguồn/đích và chiều về. Không thêm quy tắc “allow all” thay cho xác định port và source cụ thể.

### 3.3. Kiểm tra cổng từ từng node

Ví dụ kiểm tra node B từ node A trên Linux:

```bash
# Kiểm tra đã resolve đúng tên
getent hosts rmq-b.messaging.example.internal

# EPMD của node B
nc -vz rmq-b.messaging.example.internal 4369

# Erlang distribution của node B
nc -vz rmq-b.messaging.example.internal 25672

# Cổng AMQP TLS dành cho client; không thay thế 2 lệnh phía trên
nc -vz rmq-b.messaging.example.internal 5671
```

`nc -vz` chỉ cho biết **TCP handshake** tới cổng tương ứng thành công. Nó không xác minh Erlang cookie, tính sẵn sàng của RabbitMQ, tình trạng quorum queue hoặc TLS certificate. Cần tiếp tục kiểm tra ở tầng RabbitMQ.

Trên PowerShell của máy quản trị Windows có thể dùng `Resolve-DnsName` và `Test-NetConnection -ComputerName <DNS> -Port 25672`. Kết quả có thể bị khác với môi trường Linux/container nên phải kiểm tra từ chính nơi RabbitMQ chạy.

## 4. Erlang cookie: xác thực node ở tầng nội bộ

DNS và TCP thông suốt vẫn chưa đủ: RabbitMQ/Erlang dùng **Erlang cookie** để xác thực giữa các node và giữa CLI với node. Cluster node phải dùng **cùng giá trị cookie**. Cookie sai có thể gây log `Authentication failed` dù `nc` tới 25672 thành công.

Đặc điểm vận hành:

- RabbitMQ server thường đọc cookie từ file thuộc người dùng chạy RabbitMQ, ví dụ trên Linux `/var/lib/rabbitmq/.erlang.cookie` (đường dẫn thực phụ thuộc HOME/service/container).
- File cookie phải được bảo vệ nghiêm ngặt, ví dụ owner-only với permission tương đương `600` trên Linux.
- Một cluster cần cùng cookie ở các node; với CLI chạy dưới user khác, cần cookie tương thích để thực thi công cụ quản trị.
- Với production, phân phối cookie theo cơ chế secret/automation an toàn **trước khi các node lần đầu khởi động**; không copy giá trị vào ví dụ công khai hoặc in ra log.
- Cookie là một bí mật xác thực **không phải giao thức mã hóa lưu lượng**. Nếu cần bảo vệ traffic inter-node bằng TLS, đó là một cấu hình riêng.

Lệnh chẩn đoán đường dẫn cookie của CLI (không cần in nội dung cookie):

```bash
rabbitmq-diagnostics erlang_cookie_sources
```

Nếu output cho thấy CLI đọc file cookie khác với RabbitMQ service, kiểm tra user đang chạy CLI, biến môi trường và quyền truy cập. **Không tạo cookie mới ngẫu nhiên cho một node production đã tham gia cluster**; điều này sẽ cắt liên lạc với các peer còn lại.

## 5. Ví dụ thiết kế ba node trên VM

Giả sử hệ thống đơn hàng dùng ba VM ở cùng vùng mạng nội bộ, độ trễ thấp, kết nối ổn định. Chọn long names nhất quán:

```text
rabbit@rmq-a.messaging.example.internal   10.10.20.11
rabbit@rmq-b.messaging.example.internal   10.10.20.12
rabbit@rmq-c.messaging.example.internal   10.10.20.13
```

### 5.1. Cấu hình định danh của từng node

Ở node A:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-a.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true
```

Ở node B:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-b.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true
```

Ở node C:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-c.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true
```

Các lệnh trên minh họa **giá trị cần khai báo trong môi trường khởi động**, không phải quy trình production hoàn chỉnh. Khi chạy systemd/container, đặt biến đúng chỗ để RabbitMQ service đọc được và giữ nguyên qua restart. Đồng thời, ba node phải dùng cùng Erlang cookie qua secret được quản lý.

### 5.2. Điều kiện phải hoàn tất trước khi join

Checklist tối thiểu:

1. **Từng node resolve được chính nó và hai node còn lại** bằng DNS ổn định.
2. **EPMD TCP 4369** và **Erlang distribution TCP 25672** (hoặc cổng đã tùy chỉnh) thông giữa các node theo đúng hướng.
3. **Cookie** và quyền đọc cookie trên ba node đúng và nhất quán.
4. **RabbitMQ/Erlang tương thích**, tên short/long đồng nhất; node name và dữ liệu thuộc đúng node.
5. **Clock, storage, CPU/RAM và hạ tầng mạng** đáp ứng điều kiện vận hành cụm; ở production nên dùng cluster discovery/formation được tự động hóa.

Sau khi các node đã hình thành cluster, dùng:

```bash
rabbitmqctl --longnames \
  -n rabbit@rmq-a.messaging.example.internal cluster_status

rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-b.messaging.example.internal status

rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-c.messaging.example.internal listeners
```

Kết quả `cluster_status` phải hiển thị các node mong đợi, tình trạng **running nodes** và thông tin network partitions. Nếu có node không xuất hiện, chẩn đoán thay vì tự ý reset.

**Ghi chú phiên bản:** RabbitMQ **4.1 trở lên** cho phép `rabbitmqctl join_cluster` tự chuẩn bị node khi join, không cần trình tự `stop_app/reset/start_app` cũ. Ở phiên bản trước, các bước có thể khác. **Join một node đã có dữ liệu vào cluster khác có thể làm mất dữ liệu cục bộ**, nên ví dụ bài này chỉ tập trung vào điều kiện DNS và mạng; production nên ưu tiên peer discovery/cluster formation do công cụ orchestration quản lý.

## 6. Kubernetes: StatefulSet, headless Service và DNS

Container thường có địa chỉ IP động. Để node RabbitMQ giữ định danh qua restart, nên sử dụng cách triển khai có **hostname và dữ liệu bền vững**, chẳng hạn StatefulSet (hoặc RabbitMQ Cluster Operator dựng trên cơ chế tương đương).

Ví dụ ba pod:

```text
rabbitmq-0.rabbitmq-headless.messaging.svc.cluster.local
rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local
rabbitmq-2.rabbitmq-headless.messaging.svc.cluster.local
```

Nếu dùng long names, các node có thể là:

```text
rabbit@rabbitmq-0.rabbitmq-headless.messaging.svc.cluster.local
rabbit@rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local
rabbit@rabbitmq-2.rabbitmq-headless.messaging.svc.cluster.local
```

**Điểm cần kiểm tra:**

- Headless Service và StatefulSet đặt đúng **tên service**, namespace, subdomain và hostname; DNS record của từng pod phải phân giải chính xác từ peer.
- Node name phải ổn định sau recreate pod, tương ứng **PVC của đúng node**; tránh gắn lại một volume vào một node name khác mà không có kế hoạch.
- DNS phải sẵn sàng **trước khi RabbitMQ node khởi động**. Các cluster mới có thể cần publish địa chỉ pod trước khi readiness của RabbitMQ đạt, nếu không sẽ tạo vòng lặp DNS/readiness; cách cấu hình phụ thuộc chart/Operator.
- Với CoreDNS, chú ý độ trễ và cache của DNS khi pod thay IP. Tài liệu RabbitMQ khuyến nghị **TTL cache khoảng 5–10 giây** cho môi trường Kubernetes, cân nhắc theo hạ tầng thực tế.
- NetworkPolicy phải cho phép **pod-to-pod** trên 4369 và distribution port, thêm replication ports nếu dùng Streams; không chỉ mở Service cổng 5672/5671 cho client.
- Nếu dùng IPv6/dual-stack, cấu hình resolver, Erlang distribution và CLI thống nhất với address family thực tế.

Ví dụ kiểm tra từ bên trong pod có công cụ chẩn đoán:

```bash
rabbitmq-diagnostics resolver_info

rabbitmq-diagnostics resolve_hostname \
  rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local \
  --address-family IPv4 --offline

rabbitmq-diagnostics cluster_status
```

Khi làm việc với Kubernetes, không coi việc pod `Running` hoặc TCP 5672 mở là bằng chứng cluster đang khỏe. Theo dõi trạng thái peer, readiness, network partitions, tình trạng quorum/stream replicas và khả năng publish confirm của ứng dụng.

## 7. Định danh và mạng liên quan trực tiếp đến tính sẵn sàng

Một cluster RabbitMQ nhiều node **không tự động bảo đảm mọi message có replica**. Có thể chia sẻ metadata exchange/queue, users, vhosts, binding; nhưng tính sẵn sàng của **message** phụ thuộc vào loại queue/stream và cách bố trí replica.

Ví dụ:

- **Classic queue** không đương nhiên có bản sao nội dung chỉ vì cluster có ba node. Node giữ queue gặp sự cố có thể khiến queue đó không phục vụ được.
- **Quorum queue** lưu message theo cơ chế replica và đồng thuận. Với ba replica, thường cần **đa số (hai trong ba)** hoạt động/giao tiếp được để tiếp tục các thao tác yêu cầu đồng thuận.
- **RabbitMQ Streams** có cơ chế lưu trữ/replication riêng và dùng thêm cổng replication khi triển khai đa node.

Vì thế, DNS và Erlang distribution đáng tin cậy là tiền đề để các replica trao đổi và đạt quorum. Mất kết nối giữa các node có thể khiến một phía mạng không còn đủ đa số dù từng VM, pod hoặc cổng AMQP vẫn chạy bình thường.

```mermaid
flowchart LR
    P["Java / Spring publisher"] --> LB["Service / Load Balancer"]
    LB --> A["rabbit@rmq-a"]
    LB --> B["rabbit@rmq-b"]
    LB --> C["rabbit@rmq-c"]
    A <-->|"Erlang distribution"| B
    B <-->|"Erlang distribution"| C
    A <-->|"Erlang distribution"| C
    A --- QA["Quorum queue replica A"]
    B --- QB["Quorum queue replica B"]
    C --- QC["Quorum queue replica C"]
```

Mỗi application cần xử lý reconnect, publisher confirms và consumer acknowledgements phù hợp. AMQP client kết nối được vào node B **không đồng nghĩa** quorum queue đã sẵn sàng nếu các replica cần thiết không liên lạc được. Java/Spring client có thể dùng danh sách địa chỉ broker hoặc load balancer có health check, nhưng việc đó không thay thế kiểm tra trạng thái queue.

RabbitMQ nên được triển khai trên mạng nội bộ có **độ trễ thấp, băng thông đủ và mất gói ít**. Không kéo giãn một cluster trực tiếp qua các trung tâm dữ liệu cách xa/đường WAN không ổn định chỉ vì DNS có thể phân giải qua mạng; cân nhắc Federation hoặc Shovel nếu cần liên kết độc lập giữa hai địa điểm.

## 8. Chẩn đoán theo lớp: node name → DNS → TCP → cookie → cluster

Khi `rabbitmqctl` báo `nodedown`, `distribution failed` hoặc cluster thiếu node, kiểm tra theo đúng thứ tự để thu hẹp nguyên nhân.

### 8.1. Quy trình chẩn đoán

```mermaid
flowchart TD
    A["Node A không thấy node B"] --> N{"Node name chính xác và cùng short/long mode?"}
    N -- "Không" --> NFix["Sửa định danh, cấu hình CLI và startup"]
    N -- "Có" --> D{"Hostname của B phân giải đúng từ A?"}
    D -- "Không" --> DFix["Kiểm tra DNS, hosts, resolver, cache"]
    D -- "Có" --> E{"TCP 4369 từ A tới B thông?"}
    E -- "Không" --> EFix["Kiểm tra epmd, firewall và route"]
    E -- "Có" --> F{"TCP distribution port thông?"}
    F -- "Không" --> FFix["Kiểm tra 25672 hoặc RABBITMQ_DIST_PORT"]
    F -- "Có" --> C{"Cookie/phiên bản/handshake hợp lệ?"}
    C -- "Không" --> CFix["Kiểm tra cookie source, quyền và log"]
    C -- "Có" --> S["Kiểm tra cluster_status, partitions và replica health"]
```

### 8.2. Các lệnh read-only thường dùng

```bash
# Trên node/host: kiểm tra hostname nội bộ
hostname
hostname -f

# Kiểm tra phân giải tên theo hệ điều hành
getent hosts rmq-b.messaging.example.internal

# Kiểm tra resolver của CLI/Erlang
rabbitmq-diagnostics resolver_info

# Kiểm tra hostname theo Erlang trên local CLI
rabbitmq-diagnostics resolve_hostname \
  rmq-b.messaging.example.internal \
  --address-family IPv4 --offline

# Kiểm tra kết nối TCP từ A tới B
nc -vz rmq-b.messaging.example.internal 4369
nc -vz rmq-b.messaging.example.internal 25672

# Kiểm tra cookie source mà CLI đang dùng; không hiển thị bí mật
rabbitmq-diagnostics erlang_cookie_sources

# Trạng thái node A và toàn cluster
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal status
rabbitmqctl --longnames \
  -n rabbit@rmq-a.messaging.example.internal cluster_status

# Listener và port RabbitMQ node đang sử dụng
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal listeners
```

Nếu broker chạy trong container, thực thi các lệnh ở đúng **namespace mạng** của broker hoặc trong pod tương ứng, đồng thời kiểm tra thêm DNS và firewall từ node B quay lại A. Khi CLI không truy cập được broker vì lý do mạng, `status`/`cluster_status` có thể thất bại; lúc đó chẩn đoán DNS/TCP trước, không suy ra broker bị dừng chỉ từ CLI failure.

### 8.3. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân điển hình | Cách khắc phục |
| --- | --- | --- |
| `rabbitmqctl: nodedown` | Sai tên node, DNS lỗi, node không chạy, cổng blocked hoặc cookie mismatch | Kiểm tra exact name, resolver, EPMD, distribution port, cookie source và log |
| `epmd reports node ...` nhưng distribution lỗi | Cổng 25672 không thông, handshake/cookie lỗi, node name sai | Dùng `nc` tới distribution port; xác minh cookie, log và tên chính xác |
| `Authentication failed (rejected by remote node)` | Erlang cookie không khớp | Kiểm tra nguồn cookie CLI/server và secret chung; tránh in cookie ra log |
| Node name đổi sau restart | Hostname container/VM thay đổi; tên không được cố định | Dùng FQDN/StatefulSet ổn định, giữ PVC tương ứng; lập kế hoạch khôi phục |
| Kubernetes pod không join khi mới tạo | Pod DNS chưa được công bố, cache hoặc NetworkPolicy | Xác minh headless Service, bootstrap/readiness và DNS, kiểm tra pod-to-pod |
| Node dùng `rabbit@localhost` | Peer từ xa trỏ `localhost` về chính nó | Đặt hostname routable và resolve được trên mọi peer |
| Cổng 5672 mở nhưng cluster không hình thành | AMQP client port không phải Erlang distribution | Mở và kiểm tra 4369 + distribution port giữa các node |
| Có một node “mất” trong `cluster_status` | Mất DNS/TCP/cookie, network partition hoặc node thực sự chết | Xác định node và partition, sửa hạ tầng trước khi thao tác membership |
| CLI trên máy quản trị lỗi nhưng CLI trong pod chạy | Máy quản trị không resolve được pod DNS hoặc không vào được private network | Chạy CLI trong môi trường có DNS/network phù hợp, không mở cổng công khai |
| Tất cả node chạy nhưng quorum queue không phục vụ | Replica không đạt đa số hoặc replica placement chưa đúng | Kiểm tra quorum/replicas, network partition và leader; tránh reset mù quáng |

### 8.4. Khi phát hiện network partition

Một **network partition** là tình huống cluster chia thành các nhóm node không giao tiếp được với nhau. Điều này ảnh hưởng metadata và replica consistency tùy metadata store, loại queue và chính sách xử lý partition.

Các bước thực hành an toàn:

1. Kiểm tra `cluster_status` từ các phía mạng còn truy cập được và thu thập log/time series của node.
2. Xác minh DNS, routing, ACL/network policy, packet loss và latency; so sánh hai chiều, không chỉ từ A sang B.
3. Xác định loại queue/stream và tình trạng quorum; với ba replica, không ép phía thiếu đa số ghi tiếp.
4. Khôi phục kết nối mạng ổn định trước; quan sát tiến trình node/replica hội nhập lại.
5. Chỉ thực hiện thao tác can thiệp membership hoặc phục hồi dữ liệu theo runbook đã đánh giá. **Không chạy `reset` hoặc `forget_cluster_node` chỉ vì thấy `nodedown`.**

## 9. Checklist triển khai và bài tập tự kiểm tra

### 9.1. Checklist trước khi đưa cluster vào production

- [ ] Mỗi node có `RABBITMQ_NODENAME` duy nhất, **ổn định** sau restart; short/long name thống nhất.
- [ ] Mỗi node phân giải được chính nó và mọi peer; CLI từ nơi vận hành cũng dùng được tên đúng.
- [ ] DNS đủ ổn định trước startup; Kubernetes/StatefulSet gắn identity và persistent volume chính xác.
- [ ] Mỗi node có cùng Erlang cookie, được quản lý như secret và có quyền đọc phù hợp.
- [ ] Network/firewall cho phép node-to-node trên **4369** và **distribution port**; thêm stream replication ports nếu dùng.
- [ ] Cổng nội bộ không mở Internet; client chỉ dùng những listener AMQP/Stream được phép.
- [ ] Các node sử dụng phiên bản RabbitMQ/Erlang hỗ trợ lẫn nhau và hệ thống có theo dõi network partition.
- [ ] Quorum/stream replica placement đáp ứng mục tiêu availability; publisher confirms/consumer ack và retry được kiểm thử khi một node tạm mất.
- [ ] Chạy lệnh DNS, TCP và `cluster_status` từ nhiều node trước khi đánh dấu triển khai hoàn tất.

### 9.2. Câu hỏi tự kiểm tra

**Câu 1.** Một cluster dùng long name `rabbit@rmq-a.messaging.example.internal` nhưng CLI gõ `rabbit@rmq-a`. Có thể gặp lỗi gì?

> CLI đang nhắm **định danh khác** và có thể báo `nodedown`. Phải dùng tên đầy đủ chính xác với `--longnames` hoặc cấu hình `RABBITMQ_USE_LONGNAME=true` cho CLI.

**Câu 2.** Port 5672 của node B mở, Java publisher gửi message được, nhưng node A không join vào B. Tại sao?

> Port 5672 dành cho **AMQP client**. Liên lạc cluster cần ít nhất DNS, `epmd` 4369 và Erlang distribution (mặc định 25672), cùng Erlang cookie.

**Câu 3.** `nc` tới B:4369 và B:25672 đều thành công, nhưng log có `Authentication failed`. Bước kế tiếp là gì?

> Kiểm tra **Erlang cookie và nguồn cookie** mà server/CLI sử dụng. Kiểm tra quyền file, config secret, đúng node name và log thay vì reset cluster.

**Câu 4.** Pod RabbitMQ restart, IP thay đổi, node name vẫn là `rabbit@rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local`. Đó là thiết kế phù hợp hay chưa?

> **Có thể phù hợp** khi DNS pod cập nhật đúng, PVC tương ứng giữ nguyên, mạng thông suốt và cơ chế cluster formation/Operator xử lý reconnect. IP động không bắt buộc node name phải đổi.

**Câu 5.** Cluster ba node tự bảo vệ nội dung mọi classic queue khi một node hỏng không?

> **Không.** Cluster chia sẻ metadata và hạ tầng, nhưng nội dung queue chỉ có HA tùy loại queue/replication. Quorum queue cần đa số replica hoạt động để duy trì an toàn.

**Câu 6.** Một node đang chạy trong mạng khác có RTT 80 ms tới hai node còn lại. Chỉ cần mở port là nên join chung cluster?

> **Không nên quyết định chỉ dựa vào cổng.** RabbitMQ cluster cần mạng nội bộ đáng tin cậy và độ trễ thấp; cần xem lại kiến trúc, có thể dùng Federation/Shovel giữa các địa điểm.

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node name, DNS, Erlang cookie, cluster requirements, membership và lưu ý phiên bản.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): resolver, ports, Erlang distribution, IPv4/IPv6 và CLI connectivity.
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation): các cơ chế hình thành cluster tự động, gồm DNS và Kubernetes.
- [RabbitMQ — CLI Tools](https://www.rabbitmq.com/docs/cli): CLI node names, Erlang cookie và lệnh chẩn đoán.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): phân vùng mạng, tác động và cách vận hành.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum, replica và tính sẵn sàng dữ liệu message.
- [RabbitMQ — Inter-node Traffic with TLS](https://www.rabbitmq.com/docs/clustering-ssl): bảo vệ Erlang distribution, độc lập với TLS AMQP client.

**Ghi nhớ:** một cluster khỏe bắt đầu từ **node name ổn định**, **hostname phân giải được trên mọi peer**, **đúng cổng Erlang distribution** và **cookie chung được bảo vệ**. Kết nối AMQP thành công không chứng minh các node đã kết nối với nhau; hãy kiểm tra DNS, TCP, xác thực Erlang, `cluster_status` và trạng thái replica để đánh giá tính sẵn sàng thực tế.
