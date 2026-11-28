# ACCESS_REFUSED và kiểm tra tài khoản, virtual host, quyền trong RabbitMQ

Một dịch vụ Java/Spring Boot vừa triển khai báo `ACCESS_REFUSED`. Nhóm vận hành đổi mật khẩu nhiều lần nhưng lỗi vẫn xuất hiện; kết nối AMQP đã thành công, chỉ riêng consumer không đọc được queue `orders.billing`. Trường hợp khác, user mới được tạo nhưng ứng dụng không mở được connection tới vhost `orders`. Cả hai đều là **lỗi kiểm soát truy cập**, nhưng nằm ở **những lớp khác nhau** và không thể sửa bằng cùng một cách.

Bài thuộc chương **Chẩn đoán sự cố** trong module RabbitMQ: từ exchange, queue, binding, routing đến Java Client/Spring AMQP, độ tin cậy và vận hành cluster. Trọng tâm là phân biệt **authentication** (xác minh danh tính), **virtual host access**, **resource authorization** (`configure/write/read`) và **topic authorization**; thu thập bằng chứng từ broker/client; xử lý `403 ACCESS_REFUSED` bằng quyền **tối thiểu cần thiết** thay vì cấp `.* .* .*` cho toàn bộ users.

**Phạm vi:** RabbitMQ **4.4 / AMQP 0-9-1** và Spring Boot 3.x hoặc Java Client tương thích. Một số chi tiết kiểm quyền, đặc biệt **passive declarations**, đã thay đổi từ RabbitMQ 4.3.1; nếu vận hành phiên bản cũ hơn, kiểm tài liệu theo phiên bản thật. Lệnh thay đổi user/vhost/permission dưới đây chỉ là **lab cô lập có quyền quản trị**, không chạy trực tiếp trên production hoặc thay đổi quyền của người khác để “thử”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhìn log và phân biệt **không kết nối được TCP/TLS**, **đăng nhập sai**, **không có quyền vào vhost** và **không đủ quyền thao tác resource**.
2. Hiểu lỗi AMQP `403 ACCESS_REFUSED` khi channel bị đóng và cách phân biệt với `404 NOT_FOUND`, `405 RESOURCE_LOCKED` và `406 PRECONDITION_FAILED`.
3. Kiểm `username`, auth backend, password/secret, vhost thực tế, host/port/TLS và các permissions của một service account.
4. Sử dụng các lệnh `rabbitmqctl` để liệt kê users, vhosts, user permissions, topic permissions và kiểm log mà **không thay đổi cấu hình**.
5. Giải thích ý nghĩa đúng của ba biểu thức chính quy `configure`, `write`, `read` theo từng operation AMQP 0-9-1.
6. Thiết kế users riêng cho publisher, consumer và topology-deployer với quyền tối thiểu.
7. Tìm ra lỗi do `RabbitAdmin`/Spring AMQP tự declare exchange, queue hoặc binding khi user chỉ có quyền publish/consume.
8. Phân biệt RabbitMQ Management UI tags với quyền thực hiện AMQP operations.
9. Chẩn đoán vấn đề URI của vhost `/`, URL percent-encoding và sự khác nhau giữa vhost name với routing key/queue name.
10. Tái hiện lỗi trong lab bằng Java Client và xử lý channel bị đóng đúng cách.
11. Cân nhắc ảnh hưởng của cached authorization decisions, credential rotation, LDAP/OAuth2/mTLS và application reconnect.
12. Viết runbook khắc phục có evidence, kiểm tra hậu thay đổi và tránh mở rộng đặc quyền.

## 2. Mô hình kiểm soát truy cập theo bốn cửa

```mermaid
flowchart TD
    A["Java / Spring AMQP<br/>host, port, TLS, username, secret, vhost"] --> T{"TCP/TLS<br/>kết nối được?"}
    T -->|"Không"| N["DNS, TLS, firewall, port<br/>không phải ACL 403 resource"]
    T -->|"Có"| AUTH{"Authentication<br/>chứng minh danh tính?"}
    AUTH -->|"Không"| F1["Login refused<br/>connection bị đóng"]
    AUTH -->|"Có"| VH{"User có quyền vào<br/>vhost được yêu cầu?"}
    VH -->|"Không"| F2["access to vhost refused<br/>connection bị đóng"]
    VH -->|"Có"| RES{"Quyền configure/write/read<br/>có match resource?"}
    RES -->|"Không"| F3["403 ACCESS_REFUSED<br/>thường đóng channel"]
    RES -->|"Có"| TOPIC{"Có topic authorization?<br/>routing key được phép?"}
    TOPIC -->|"Không"| F4["Topic access refused<br/>channel/operation fail"]
    TOPIC -->|"Có"| OK["AMQP operation được phép"]
```

**Bốn câu hỏi phải tách riêng:**

- **AuthN:** Broker biết người dùng là ai? Username/password, X.509+EXTERNAL, OAuth2 token hay LDAP có hợp lệ?
- **Vhost access:** Người dùng đã xác thực có quyền **vào** vhost `orders` không? Vhost có tồn tại không?
- **Resource AuthZ:** Trong vhost đó, user được `queue.declare`, `basic.publish`, `basic.consume`, `queue.bind` trên **resource tên gì**?
- **Topic AuthZ:** Với một topic exchange có topic permissions, routing key có được phép hay không?

Không dùng “login success” làm bằng chứng `basic.publish` hay `basic.consume` sẽ thành công. Kết nối AMQP thành công chỉ chứng minh AuthN và vhost access đã qua; resource permissions thường được kiểm **khi operation chạy**.

## 3. Nhận diện lỗi theo giai đoạn và mã phản hồi

| Triệu chứng phía client | Giai đoạn thường gặp | Nguyên nhân cần kiểm | Bước tiếp |
| --- | --- | --- | --- |
| `UnknownHostException`, `Connection refused` | Trước AMQP handshake | DNS, broker chưa listen, Service/port, firewall | Network/listeners, không chỉnh permissions |
| `SSLHandshakeException` | TLS negotiation | CA/truststore, hostname, mTLS/client cert, TLS protocol | Kiểm TLS/listener, không tự vô hiệu hóa verification |
| `AuthenticationFailureException` hoặc login refused | AMQP authentication | Username/password, user disabled/deleted, backend, SASL mechanism | Broker logs + identity backend |
| `PossibleAuthenticationFailureException` hoặc EOF lúc start | Early connection handshake | Auth failure notification không hỗ trợ, network/protocol mismatch | Broker logs quyết định |
| `access to vhost 'orders' refused` | `connection.open` | User không có permission entry ở vhost, sai vhost | `list_user_permissions` và vhost |
| `403 ACCESS_REFUSED - access to queue ...` | Channel operation | Regex `read/write/configure` không match queue | Tìm đúng operation + resource |
| `403 ACCESS_REFUSED - access to exchange ...` | Channel operation | Publish, declare, bind, DLX/AE hoặc topic ACL | Xác định verb/target exchange |
| `404 NOT_FOUND` | Channel operation | Queue/exchange không tồn tại trong **vhost** | Kiểm topology thay vì cấp quyền |
| `405 RESOURCE_LOCKED` | Channel operation | Exclusive queue thuộc connection khác | Kiểm queue lifecycle, không nới ACL |
| `406 PRECONDITION_FAILED` | Channel operation | Queue/exchange redeclare với args/type/durability khác | So existing properties, không sửa permission |
| HTTP `401`/`403` từ Management API | HTTP API/UI | HTTP authentication, user tags, endpoint permissions | Tách khỏi AMQP `403` |

RabbitMQ phân loại những lỗi protocol của channel như `403`, `404`, `405`, `406` là **channel exception**. Broker đóng channel đang lỗi; connection vật lý có thể còn sống và có thể tạo channel mới. Việc cứ gửi tiếp trên **channel đã đóng** sẽ gây lỗi thứ cấp, làm log khó đọc. <https://www.rabbitmq.com/docs/channels>

### 3.1. Đừng coi `ACCESS_REFUSED` luôn có nghĩa mật khẩu sai

AMQP 0-9-1 cho phép RabbitMQ báo lỗi authentication lúc mở connection qua **connection.close ACCESS_REFUSED** nếu client hỗ trợ extension `authentication_failure_close`. Một client cũ có thể chỉ thấy TCP connection đóng và thông báo “possible authentication failure”. Trong khi đó, khi user đã đăng nhập và bị từ chối thao tác trên queue/exchange, thường thấy **`channel.close reply-code=403`**.

Do đó cần đọc **reply code + channel/connection + reply text + AMQP operation + broker log**, không dựa vào duy nhất chuỗi `ACCESS_REFUSED`. <https://www.rabbitmq.com/docs/auth-notification>

### 3.2. Đọc phần quan trọng nhất của một channel exception

Ví dụ **giả định**, lấy cảm hứng từ format log broker:

```text
Channel error on connection ... (vhost: 'orders', user: 'orders_reader'),
channel 1:
operation basic.consume caused a channel exception access_refused:
access to queue 'orders.billing' in vhost 'orders'
refused for user 'orders_reader'
```

Ý nghĩa:

1. User `orders_reader` đã kết nối vào vhost `orders`.
2. Lệnh bị từ chối là `basic.consume`, không phải đăng nhập.
3. Resource thiếu quyền là **queue `orders.billing`**, không phải exchange.
4. Cần kiểm **read regex** của user trên **vhost `orders`**, không cấp quyền chung toàn cluster.
5. Vì broker đóng channel, sau sửa ACL phải tạo **channel/consumer mới** hoặc cho listener container recover; không reuse channel cũ.

### 3.3. Log khác khi thiếu vhost access

```text
Error on AMQP connection ... (user: 'orders_reader', state: opening):
access to vhost 'orders' refused for user 'orders_reader'
```

Đây là lỗi **khi mở connection**, không có resource operation như `queue.declare` hoặc `basic.consume`. Có thể user chưa được gán permission cho vhost đó hoặc đang chỉ có permissions ở `/`. Một lệnh `set_permissions -p orders` phù hợp có thể cho phép user vào vhost, nhưng **chỉ sau khi xác minh đúng account và nhu cầu business**.

## 4. Quy trình triage 5–10 phút đầu

### 4.1. Ghi lại bằng chứng, không thay đổi trước

| Cần thu thập | Ví dụ | Điều phải che |
| --- | --- | --- |
| Thời điểm UTC + instance | `2026-11-28T07:00:00Z`, `orders-worker-02` | Không cần IP cá nhân không liên quan |
| RabbitMQ version/node | `rabbit@rmq1`, 4.4.x | Không |
| Protocol, listener | AMQP 0-9-1 `5672` / AMQPS `5671` | Không |
| Username theo client config | `orders_reader` | Không in secret |
| Vhost client yêu cầu | `orders` hoặc `/` | Không |
| Resource + operation | `queue.declare orders.billing` | Không in payload/credentials |
| Reply code/text | `403 ACCESS_REFUSED` | Loại bỏ nội dung nhạy cảm nếu có |
| Backend đang sử dụng | Internal, LDAP, OAuth2, mTLS | Không log raw JWT/cert private key |
| Thời điểm thay đổi | Deploy, password rotation, migration, topology change | Không đưa secrets vào incident |

**Không** bật toàn bộ DEBUG logging chứa frame/properties nhạy cảm rồi gửi public chat. Trong production, ưu tiên truy vết bằng **vhost/user/resource/operation/time window** và correlation ID của service, không log raw passwords, SASL response, JWT hoặc body messages.

### 4.2. Decision tree nhanh

```mermaid
flowchart TD
  START["App có ACCESS_REFUSED?"] --> C{"TCP/TLS đến broker thành công?"}
  C -->|"Không"| NET["Kiểm listener/DNS/TLS<br/>không sửa RabbitMQ ACL"]
  C -->|"Có"| L{"Broker log: login refused?"}
  L -->|"Có"| IDENT["Kiểm auth backend, user,<br/>secret, guest loopback"]
  L -->|"Không"| V{"Broker log: vhost refused<br/>state opening?"}
  V -->|"Có"| HOST["Kiểm vhost tồn tại<br/>+ user permissions trong vhost"]
  V -->|"Không"| M{"Có channel.close 403<br/>+ operation/resource?"}
  M -->|"Có"| REG["Ánh xạ operation → quyền<br/>kiểm regex và topic ACL"]
  M -->|"Không"| OTHER["So 404/405/406,<br/>Management HTTP, broker logs"]
  REG --> FIX["Sửa tối thiểu, reconnect<br/>và kiểm end-to-end"]
  HOST --> FIX
  IDENT --> FIX
```

Tìm **lỗi đầu tiên** trước khi retry storm làm ứng dụng in ra hàng trăm dòng `AlreadyClosedException`/`Channel shutdown`. Error đầu tiên thường chứa operation và resource đích chính xác hơn.

## 5. Đọc log và kiểm users/vhosts **chỉ bằng lệnh quan sát**

RabbitMQ 4.4 cung cấp CLI để kiểm danh tính, vhosts và permissions. Lệnh phải chạy từ host có RabbitMQ CLI và Erlang cookie phù hợp, hoặc trong container/Pod broker được phép quản trị. Những lệnh dưới đây **không thay đổi dữ liệu hay user**.

```bash
# Trên một RabbitMQ node hoặc container LAB:
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners
rabbitmqctl list_users
rabbitmqctl list_vhosts

# Liệt kê tất cả vhosts + regex permissions của 1 user:
rabbitmqctl list_user_permissions orders_reader

# Liệt kê users và 3 permission regex trên một vhost:
rabbitmqctl list_permissions -p orders

# Kiểm topic permissions nếu dùng topic exchanges:
rabbitmqctl list_topic_permissions -p orders
rabbitmqctl list_user_topic_permissions orders_reader
```

Ví dụ đầu ra minh họa:

```text
rabbitmqctl list_user_permissions orders_reader

Listing permissions for user "orders_reader" ...
orders   ^$   ^$   ^orders[.]billing$
```

Đọc đúng: User được **kết nối vào vhost `orders`**, không có quyền cấu hình hay publish resources, chỉ có `read` trên queue đúng tên `orders.billing`. Nếu ứng dụng dùng queue `orders.billing.retry`, regex trên **không match** và `basic.consume` sẽ bị từ chối — đó có thể là policy đúng chứ không phải cấu hình hỏng.

### 5.1. Với Docker/Kubernetes

```bash
# Docker Compose lab (service có tên rabbitmq):
docker compose logs --tail=150 rabbitmq
docker compose exec rabbitmq rabbitmqctl list_user_permissions orders_reader

# Kubernetes: tên Pod thay bằng Pod thực tế; không in secrets:
kubectl logs -n messaging POD_NAME --since=20m
kubectl exec -n messaging POD_NAME -- rabbitmqctl list_permissions -p orders
```

Nếu có nhiều nodes, log của **node nhận connection** thường hữu ích nhất. Khi app dùng load balancer, cần xác định backend node từ broker connection log/monitoring; không giả định mọi lỗi đều ở node vừa SSH vào.

### 5.2. Kiểm broker log theo ba mẫu

```text
# A. Sai danh tính/secret ở giai đoạn authentication:
PLAIN login refused: user 'orders_reader' - invalid credentials

# B. User được xác thực nhưng không có quyền vào vhost:
access to vhost 'orders' refused for user 'orders_reader'

# C. Connection đã mở, operation trên resource bị từ chối:
operation queue.declare caused a channel exception access_refused:
access to queue 'orders.billing' in vhost 'orders'
refused for user 'orders_reader'
```

Ba mẫu đều có thể khiến ứng dụng Java in chữ “access refused”, nhưng nguyên nhân khác nhau. Khi cần báo cho SRE/security, đưa **loại lỗi và resource**, không đưa raw password để họ “thử đăng nhập hộ”.

### 5.3. Những thứ `list_users` **không** chứng minh

- User có tồn tại không chứng minh **password/token hiện tại đúng**.
- User có tag `administrator` không đồng nghĩa mặc nhiên có mọi **vhost resource permission**.
- User có permissions ở vhost `/` không đồng nghĩa có permissions ở vhost `orders`.
- List users trong RabbitMQ internal backend có thể không đại diện đầy đủ các danh tính từ **LDAP/OAuth2/X.509**.
- Regex hiển thị đúng nhưng auth backend ngoài, topic ACL, cached connection và user thực tế của instance vẫn có thể khác.

Hãy gắn kết quả CLI với **broker log của lần kết nối đang lỗi**, không suy nguyên nhân từ một lệnh duy nhất.

## 6. Kiểm virtual host: đúng tên, đúng URL, đúng quyền

Một **virtual host** là namespace tách biệt resources và permissions. Exchange `orders.events` trong vhost `orders` và một exchange cũng tên `orders.events` trong vhost `/` là **hai resources khác nhau**.

### 6.1. Ba câu hỏi theo thứ tự

1. Vhost thực tế ứng dụng yêu cầu **có tồn tại** trên broker/cluster đích không?
2. Username đang dùng có **permission entry tại chính vhost đó** không?
3. Sau khi connection mở, các regex `configure/write/read` có match resource và operation không?

```bash
# Kiểm các vhost hiện có:
rabbitmqctl list_vhosts

# So quyền cùng user trên hai vhost KHÁC nhau:
rabbitmqctl list_permissions -p /
rabbitmqctl list_permissions -p orders
rabbitmqctl list_user_permissions orders_reader
```

Một connection dùng `virtualHost = "/"` không tự chuyển sang `orders` chỉ vì queue name bắt đầu bằng `orders.`. Tương tự, một service kết nối sai cluster nhưng dùng vhost trùng tên có thể đăng nhập được và thấy topology khác.

### 6.2. Cạm bẫy URI: ký tự `/` của vhost phải encode

Theo RabbitMQ AMQP URI Specification:

| Vhost muốn sử dụng | URI phần path đúng | Giải thích |
| --- | --- | --- |
| Vhost mặc định `/` | `amqp://broker.example/%2F` | Slash của tên vhost phải percent-encode |
| `orders` | `amqp://broker.example/orders` | Tên vhost là `orders` |
| `team/orders` | `amqp://broker.example/team%2Forders` | Slash **bên trong** tên phải encode |
| Không ghi path | `amqp://broker.example` | Vhost mặc định theo client/config, không phải vhost rỗng |

**Đừng** viết `amqp://broker.example//` để chỉ vhost `/`; đây là URI có nhiều path segments, không tuân theo AMQP URI spec. **Username/password trong URI** cũng cần percent-encode ký tự đặc biệt như `@`, `:`, `/`, `%`; tốt hơn inject secrets riêng thay vì ghi URI có password vào log/CI.

### 6.3. Vhost sai không phải lúc nào cũng hiện `403`

Vhost **không tồn tại** có thể gây connection open failure, ví dụ `NOT_ALLOWED`/connection closure theo protocol và client version; vhost **tồn tại nhưng user không được phép** có log `access to vhost '...' refused`. Không gắn cứng mọi lỗi vhost vào `channel 403`. Phải đọc **server reply text** và broker logs để phân loại đúng.

### 6.4. Trường hợp môi trường deploy khác local

- Local docker-compose tạo `/` nhưng staging tạo `orders` qua definitions import.
- Pod dùng secret của **user A**, biến `spring.rabbitmq.username` trên config lại là **user B**.
- Một profile Spring Boot đặt `spring.rabbitmq.virtual-host`, còn production `spring.rabbitmq.addresses` đi tới cluster khác.
- RabbitMQ cluster được restore bằng definitions cũ, có queue/vhost nhưng thiếu grant của user vừa tạo.
- Một vhost bị xóa/recreate, quyền của user ở vhost cũ **không nên được mặc định coi còn tồn tại**.

Luôn kiểm **effective configuration** mà không lộ password/token. Nếu nhiều sources gồm environment variables, Kubernetes Secret, Helm values và Spring profiles, liệt kê **thứ tự override**, không đoán.

## 7. Bảng quyền `configure/write/read`: đối tượng kiểm là queue hay exchange?

RabbitMQ dùng **ba regex**, **theo từng vhost và từng user**:

| Permission | Ý nghĩa gần đúng | Resource ví dụ |
| --- | --- | --- |
| `configure` | Tạo, xóa hoặc thay đổi definition | Declare/delete exchange hoặc queue |
| `write` | Publish/route hoặc quyền viết theo lệnh bind | Exchange cho publish; **queue** ở phía destination của binding |
| `read` | Consume/get hoặc quyền đọc theo lệnh bind | Queue cho consume; **exchange** ở phía source của binding |

Đối với AMQP 0-9-1, bảng dưới là **một phần operation→permission quan trọng** từ tài liệu RabbitMQ 4.4:

| AMQP operation | `configure` | `write` | `read` |
| --- | --- | --- | --- |
| `exchange.declare` | Exchange khai báo | — | — |
| `exchange.delete` | Exchange bị xóa | — | — |
| `queue.declare` | Queue khai báo | — | — |
| `queue.delete` | Queue bị xóa | — | — |
| `basic.publish` | — | **Exchange đích** | — |
| `basic.consume` / `basic.get` | — | — | **Queue đọc** |
| `queue.purge` | — | — | Queue bị purge |
| `queue.bind` / `queue.unbind` | — | **Queue đích** | **Exchange nguồn** |
| `exchange.bind` / `exchange.unbind` | — | Exchange đích | Exchange nguồn |
| Declare queue có `x-dead-letter-exchange` | Queue | **DLX exchange** | Queue |
| Declare exchange có `alternate-exchange` | Exchange | **AE exchange** | Exchange nguồn |

**Bất ngờ thường gặp:** `queue.bind` **không đơn giản là “configure queue”** theo bảng AuthZ của AMQP 0-9-1. Nó cần **write trên destination queue** và **read trên source exchange**. Nếu người triển khai chỉ được `configure` mà không có đúng `write/read` thì binding có thể bị `ACCESS_REFUSED`. <https://www.rabbitmq.com/docs/access-control>

### 7.1. Publish tới default exchange có quyền đặc biệt

Trong AMQP 0-9-1, `basic.publish("", "orders.billing", ...)` nghĩa là gửi tới **default exchange** có tên AMQP rỗng, routing key là queue name. RabbitMQ **ánh xạ tên exchange rỗng thành `amq.default`** trong permission check. Do đó:

- User có `write` trên `^orders[.]billing$` **không đủ** để publish tới **default exchange**.
- Cần `write` match `amq.default` (ví dụ `^amq[.]default$`), trong vhost tương ứng.
- Điều này **không** đồng nghĩa được quản trị queue; `write` kiểm exchange, không phải một permission “gửi thẳng đến queue” riêng.

Một publisher chỉ được `write` trên `orders.events` sẽ bị từ chối khi code Spring `convertAndSend("orders.billing", payload)` sử dụng **default exchange**, dù code cùng user có thể publish thành công qua `convertAndSend("orders.events", "orders.created", payload)`.

### 7.2. Passive declarations khác active declarations

- `queueDeclare("orders.billing", durable, ...)` là **active declaration**, cần `configure` trên queue; nếu có DLX còn có kiểm tra bổ sung.
- `queueDeclarePassive("orders.billing")` kiểm queue tồn tại, không thay đổi definition.
- **Từ RabbitMQ 4.3.1**, passive `queue.declare`/`exchange.declare` chỉ cần **ít nhất một** trong ba quyền `configure/write/read` trên resource, không nhất thiết `configure`.
- Nếu broker **trước 4.3.1**, không dùng giả định mới này để giải thích trường hợp passive declare bị từ chối.

Điều này đặc biệt hữu ích với **consumer chỉ có `read` trên queue**: passive check có thể được phép trên RabbitMQ mới, nhưng **active re-declare vẫn bị từ chối**. Muốn client không cần `configure`, tách việc tạo topology sang user/step hạ tầng đã được phê duyệt.

### 7.3. Thận trọng với DLX và alternate exchange

Một queue dùng `x-dead-letter-exchange` có thể cần:

- `configure` trên queue;
- `read` trên queue;
- `write` trên **DLX exchange**.

Việc thay đổi queue declaration bằng cách thêm DLX trong code nhưng không cấp quyền cần thiết sẽ gây `ACCESS_REFUSED` (hoặc `PRECONDITION_FAILED` nếu args khác queue cũ), dù listener vẫn có `read`. **Khuyến nghị:** khai báo DLX qua policies/infra-owned topology khi phù hợp, tránh để mỗi app listener tự định nghĩa toàn bộ hệ thống.

## 8. Regex permissions: đúng tên resource, không phải wildcard như ý nghĩ

`rabbitmqctl set_permissions -p <vhost> <user> <configure-regex> <write-regex> <read-regex>` gắn ba biểu thức chính quy trong vhost đã chọn.

| Regex | Ý nghĩa | Thận trọng |
| --- | --- | --- |
| `.*` | Match mọi resource name | Quá rộng cho production service user |
| `^$` | Chỉ match chuỗi rỗng; **không cấp quyền trên resources có tên** | Dùng để thể hiện “không quyền” |
| `^orders[.]events$` | Chỉ match exchange đúng tên `orders.events` | Dấu chấm được escape bằng `[.]` |
| `^orders[.]billing$` | Chỉ queue `orders.billing` | Không match `orders.billing.retry` |
| `^orders[.]billing([.]retry)?$` | Queue chính và queue retry tương ứng | Chỉ thêm nếu client thực sự cần |
| `^orders[.].*$` | **Mọi resource** bắt đầu `orders.` | Dễ rộng hơn dự kiến |
| `^(amq[.]default|orders[.]events)$` | Default exchange và exchange nghiệp vụ | Chỉ khi cần cả hai con đường publish |
| `^orders.billing$` | Dấu chấm không escape | Match **một ký tự bất kỳ**, không chính xác |

**Mỗi vị trí trong `set_permissions` có nghĩa khác nhau.** Thứ tự bắt buộc là `configure, write, read`; đảo `write` và `read` có thể làm publisher không publish được nhưng consumer lại có quyền không cần thiết.

### 8.1. Không đồng nhất regex với routing key pattern

- Resource regex `^orders[.]events$` match **tên exchange**, không match routing key `orders.created`.
- `topic exchange binding key` như `orders.*` hoặc `orders.#` dùng **quy tắc AMQP topic routing**.
- `set_topic_permissions` lại dùng **regular expressions** trên routing keys, không phải ký hiệu wildcard AMQP `*`/`#`.

Đừng đưa `orders.#` vào topic ACL regex và kỳ vọng nó mang ý nghĩa “mọi nhánh con” như binding key. Ví dụ cho phép key đúng `orders.created` bằng `^orders[.]created$`.

### 8.2. Quyền không cấp cho user “trên toàn cluster” một cách tùy ý

RabbitMQ cung cấp các công cụ quản lý toàn cục cho trường hợp đặc biệt, nhưng **cách làm an toàn cho service account là cấp theo vhost**, không dùng `set_permissions_globally` để sửa nhanh. Một user có thể được phép publish ở `orders` nhưng không được truy cập `payments`; đó là một **ranh giới đa thuê bao và an ninh** quan trọng.

## 9. Lab: ba users, một vhost và quyền tối thiểu

Thiết kế tình huống kiểm chứng trong **cluster lab**:

```mermaid
flowchart LR
  ADMIN["orders_topology<br/>deploy exchange/queue/binding"] --> X{{"orders.events<br/>topic exchange"}}
  PUB["orders_pub<br/>write exchange only"] -->|routing key: orders.created| X
  X --> Q[("orders.billing<br/>durable queue")]
  Q --> CON["orders_consumer<br/>read queue only"]
```

**Vhost:** `orders_lab`. **Exchange:** `orders.events`. **Queue:** `orders.billing`. **Binding key:** `orders.created`.

| User | `configure` regex | `write` regex | `read` regex | Vai trò |
| --- | --- | --- | --- | --- |
| `orders_topology` | `^(orders[.]events|orders[.]billing)$` | `^orders[.]billing$` | `^orders[.]events$` | Khai báo exchange/queue và binding |
| `orders_pub` | `^$` | `^orders[.]events$` | `^$` | Chỉ publish vào exchange |
| `orders_consumer` | `^$` | `^$` | `^orders[.]billing$` | Chỉ consume queue |

### 9.1. Tạo vhost/users trong **lab cô lập**

```bash
# Chỉ chạy khi có quyền admin trên broker LAB. KHÔNG dùng trên production.
rabbitmqctl add_vhost orders_lab

# RabbitMQ 4.4 CLI có thể hỏi password tương tác khi không truyền
# password trên command line (tránh để secret trong process args).
rabbitmqctl add_user orders_topology
rabbitmqctl add_user orders_pub
rabbitmqctl add_user orders_consumer

# Cấp chính xác ba quyền theo vị trí configure/write/read.
rabbitmqctl set_permissions -p orders_lab orders_topology \
  '^(orders[.]events|orders[.]billing)$' \
  '^orders[.]billing$' \
  '^orders[.]events$'

rabbitmqctl set_permissions -p orders_lab orders_pub \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders_lab orders_consumer \
  '^$' '^$' '^orders[.]billing$'

# Kiểm không bị đảo cột permissions:
rabbitmqctl list_permissions -p orders_lab
rabbitmqctl list_user_permissions orders_pub
rabbitmqctl list_user_permissions orders_consumer
```

**Lưu ý:** Lệnh `add_vhost`/`add_user` có thể báo “already exists” nếu lab dùng lại. Không xóa user/vhost cũ tùy tiện để làm bài; chỉ sử dụng **names được phép sở hữu** và setup idempotent trong hệ thống test. Mật khẩu nên được tạo bằng nguồn ngẫu nhiên và nhập qua cơ chế an toàn. Tránh `rabbitmqctl add_user user plaintextpassword` trên shell công khai vì password có thể bị lưu vào shell history/process list.

### 9.2. Khai báo topology bằng **đúng user topology**

Với user `orders_topology`, một app triển khai/CLI AMQP có thể thực hiện (Java):

```java
// ch là Channel của connection dùng orders_topology trên vhost orders_lab.
ch.exchangeDeclare("orders.events", "topic", true);
ch.queueDeclare("orders.billing", true, false, false, null);
ch.queueBind("orders.billing", "orders.events", "orders.created");
```

**Vì sao thành công?**

1. `exchangeDeclare` cần `configure` trên `orders.events`.
2. `queueDeclare` cần `configure` trên `orders.billing`.
3. `queueBind` cần `write` trên `orders.billing` và `read` trên `orders.events`.

Nếu thêm `x-dead-letter-exchange` hay alternate exchange vào declarations, có thêm quyền cần kiểm và topology khác với ví dụ; phải mở rộng permissions sau khi phân tích operation, không cấp `.*` mặc định.

### 9.3. Kỳ vọng với publisher

`orders_pub` được:

- Kết nối vào vhost `orders_lab`.
- `basic.publish("orders.events", "orders.created", ...)` vì có `write` trên exchange.

`orders_pub` **không** được:

- `exchangeDeclare("orders.events", ...)` vì thiếu `configure`.
- `queueDeclare("orders.billing", ...)` vì thiếu `configure`.
- `basicConsume("orders.billing", ...)` vì thiếu `read`.
- Publish qua default exchange (`""`) vì `amq.default` không nằm trong write regex.

Lưu ý rằng `mandatory=true` + publisher confirms giúp xác định routing/durability theo contract; **quyền publish vào exchange** không chứng minh message route được vào queue. Không nhầm `basic.return NO_ROUTE` (routing) với `ACCESS_REFUSED` (authorization).

### 9.4. Kỳ vọng với consumer

`orders_consumer` được:

- Kết nối vào `orders_lab`.
- `basic.consume` hoặc `basic.get` từ queue `orders.billing`.
- Trên RabbitMQ 4.3.1+, `queueDeclarePassive("orders.billing")` thường hợp lệ nhờ `read` trên resource đó.

Nhưng không được:

- Active `queueDeclare`/`queueDelete` vì không có `configure`.
- `basicPublish` vì không có `write`.
- `queueBind` vì không có `write` trên queue và `read` trên exchange.
- Consume queue `orders.billing.retry` vì regex chỉ match `orders.billing`.

**Đây là cấu hình đúng khi infrastructure sở hữu topology.** Không cần cấp configure cho consumer chỉ để nó chạy; cần điều chỉnh cách **client khai báo queue** (thụ động vs chủ động) nếu listener container hoặc framework đang tự tạo resources.

### 9.5. Cách kiểm một thay đổi quyền an toàn

1. Ghi backup/audit của permission state trước thay đổi: `list_user_permissions` và `list_permissions`.
2. Chỉ mở rộng **đúng regex của operation/resource** bị từ chối; giữ hai cột khác nguyên nếu không cần.
3. Áp dụng trên lab, chạy publisher/consumer integration test, đối chiếu broker logs.
4. Reconnect service để tránh cache authorization decisions.
5. Kiểm lại **quyền không mong muốn vẫn bị từ chối**.
6. Đưa thay đổi qua IaC/definitions/approved change management để khỏi drift ở lần deploy sau.

## 10. Topic permissions: lớp kiểm quyền thứ tư

Với topic exchanges, RabbitMQ có thể kiểm thêm **routing keys**. Cơ chế này **không thay thế** `write` trên exchange, và nếu dùng AMQP 0-9-1 consumer tiêu thụ từ queue thì vẫn cần `read` trên queue.

### 10.1. Cú pháp quản trị

```bash
# Chỉ trên vhost lab. Cho orders_pub publish key orders.created,
# không cho key khác qua exchange orders.events.
rabbitmqctl set_topic_permissions -p orders_lab \
  orders_pub orders.events \
  '^orders[.]created$' '^$'

# Quan sát:
rabbitmqctl list_topic_permissions -p orders_lab
rabbitmqctl list_user_topic_permissions orders_pub
```

Thứ tự `set_topic_permissions` là `user, exchange, write-key-regex, read-key-regex`. Ở đây regex thứ hai `^$` không cho phép tiêu thụ topic key qua những đường cần topic-read, không phải `read` queue. Khi muốn gỡ *topic permissions* cho một user/exchange, dùng `clear_topic_permissions` **theo quy trình thay đổi được duyệt** — việc gỡ topic ACL có thể làm quy tắc trở nên **ít chặt hơn**, không phải chỉ “xóa quyền”.

### 10.2. Nếu không cấu hình topic permissions thì sao?

Với default internal authorisation backend của RabbitMQ, **topic authorization là opt-in**: khi exchange/user không có topic permission rules, các kiểm tra topic tương ứng có thể cho phép theo mặc định, trong khi **resource-level write/read vẫn luôn được kiểm**. Do đó:

- `write=^orders[.]events$` cho phép publisher dùng exchange `orders.events`.
- Muốn giới hạn thêm chỉ key `orders.created`, đặt `set_topic_permissions` như trên.
- Đừng tưởng `write=^orders[.]created$` kiểm routing key; nó kiểm tên **exchange**.
- Với MQTT/STOMP, topic authorization tham gia theo semantics của protocol; cần kiểm chứng bằng client đúng giao thức.

**Bẫy binding:** Với topic exchange, `queue.bind` còn có thể bị topic authorization theo **binding key**, ngoài resource permissions. Một topology installer muốn tạo binding `orders.#` nhưng chỉ có key regex `^orders[.]created$` có thể bị từ chối. Việc giải quyết có thể cần user topology riêng và topic ACL đúng contract, không cho business publisher quyền tạo wildcard bindings.

### 10.3. Khi dùng external authentication/authorization backend

Nếu RabbitMQ cấu hình **LDAP**, **OAuth2** hoặc **HTTP auth backend**, cách diễn giải quyền và thời gian cache có thể không giống internal DB. OAuth2 thường lấy scopes từ JWT/access token; LDAP có groups/queries. `rabbitmqctl set_permissions` của internal backend **không nhất thiết là nguồn quyết định cuối** của external backend.

Xem `rabbitmq.conf`/backend configuration đang active, issuer/scopes hoặc LDAP group mapping, token expiration, clock skew và cache. **Không log raw JWT** để “so scope” trong ticket; chỉ trích những claims không nhạy cảm cần thiết theo chính sách bảo mật.

## 11. User tags và Management UI: 401/403 HTTP khác 403 AMQP

RabbitMQ phân biệt:

| Lớp | Cơ chế | Ý nghĩa |
| --- | --- | --- |
| AMQP resource access | `configure/write/read` theo vhost | Khai báo queue, publish/consume, bindings |
| Topic authorization | Regex routing key trên topic exchange | Giới hạn những routing keys được phép |
| Management plugin/UI | User tags như `management`, `monitoring`, `policymaker`, `administrator` | Quyền truy cập và thao tác trong **Management UI/API** |

User có tag `administrator` cho Management UI **không phải** lý do hợp lệ để bỏ qua ACL `write` trên exchange hay `read` trên queue. Ngược lại, service publisher có `write` đúng exchange **có thể publish bình thường** nhưng không login được Management UI vì **không có management tag** — đây có thể là thiết kế bảo mật đúng.

### 11.1. Kiểm user tags

```bash
rabbitmqctl list_users

# Kết quả minh họa:
# orders_pub       []
# orders_consumer  []
# ops_monitor      [monitoring]
# ops_admin        [administrator]
```

Đừng cấp `administrator` chỉ vì publisher gặp AMQP `403`. Điều cần sửa là **regex tương ứng operation + vhost** hoặc auth backend, không phải quyền quản trị giao diện.

### 11.2. Cùng số 403 nhưng giao thức khác

- AMQP: Broker có thể trả `channel.close reply-code=403 ACCESS_REFUSED`; channel bị đóng.
- Management HTTP API: `HTTP 403 Forbidden` khi user đăng nhập nhưng không được phép thao tác endpoint; cần xem tag, vhost permissions và resource restrictions.
- HTTP `401 Unauthorized` thường thuộc lỗi identity/credential đối với endpoint HTTP.
- Nếu truy cập Management API từ nơi khác, reverse proxy, OAuth gateway hoặc CORS có thể tạo `401/403` **trước khi request tới RabbitMQ**. So response headers/proxy logs với broker logs để biết tầng nào thực sự từ chối.

Khi báo bug, luôn ghi **giao thức** và **endpoint/operation**. “Bị 403” mà không biết đó là HTTP hay AMQP là chưa đủ dữ liệu để sửa.

## 12. Java Client: kiểm quyền thực tế và đọc lý do đóng channel

`rabbitmqctl list_user_permissions` cho biết **ACL cấu hình**; một integration probe dùng **chính user/vhost/endpoint của service** giúp chứng minh ACL ấy có hiệu lực hay chưa. Với RabbitMQ Java Client, protocol exception thường xuất hiện dạng `ShutdownSignalException` hoặc `IOException` có nguyên nhân bên trong, không nhất thiết được ném ngay khi gọi `basicPublish` vì publish là một phương thức bất đồng bộ.

Ví dụ Java 17+, dependency `com.rabbitmq:amqp-client`, topology ở phần 9 **đã được tạo trước bởi user topology**. Code chỉ cho mục đích lab:

**`AccessProbe.java`**

```java
package example.rabbitmq.troubleshooting;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.ShutdownSignalException;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AccessProbe {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.billing";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: AccessProbe publish|consume|declare");
        }

        String user = requiredEnv("RABBITMQ_USER");
        String password = requiredEnv("RABBITMQ_PASSWORD");

        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");           // RabbitMQ LAB only
        f.setPort(5672);
        f.setVirtualHost("orders_lab");
        f.setUsername(user);
        f.setPassword(password);
        f.setConnectionTimeout(5_000);

        try (Connection conn = f.newConnection("acl-probe-" + args[0]);
             Channel ch = conn.createChannel()) {

            ch.addShutdownListener(signal -> {
                if (!signal.isInitiatedByApplication()) {
                    describeShutdown(signal);
                }
            });

            switch (args[0]) {
                case "publish" -> publish(ch);
                case "consume" -> consumeOneAndRequeue(ch);
                case "declare" -> ch.queueDeclare(
                        QUEUE, true, false, false, null);
                default -> throw new IllegalArgumentException(
                        "Unsupported operation");
            }
            System.out.println("OPERATION_COMPLETED=" + args[0]);
        } catch (Exception e) {
            // Không in username/password, URI chứa secret hoặc payload.
            System.err.println("PROBE_FAILED=" +
                    e.getClass().getSimpleName());
            for (Throwable cause = e; cause != null;
                    cause = cause.getCause()) {
                if (cause instanceof ShutdownSignalException signal) {
                    describeShutdown(signal);
                    break;
                }
            }
            throw e;
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable: " + name);
        }
        return value;
    }

    private static void publish(Channel ch) throws Exception {
        ch.confirmSelect();
        AtomicBoolean returned = new AtomicBoolean(false);
        ch.addReturnListener((code, reply, exchange, routingKey,
                props, body) -> returned.set(true));

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId("acl-probe-lab-001")
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        ch.basicPublish(EXCHANGE, "orders.created", true,
                props,
                "{\"eventId\":\"acl-probe-lab-001\"}"
                        .getBytes(StandardCharsets.UTF_8));
        ch.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                    "Message returned: check routing/bindings");
        }
    }

    private static void consumeOneAndRequeue(Channel ch)
            throws Exception {
        // basic.get yêu cầu READ trên queue, kể cả khi queue trống.
        GetResponse response = ch.basicGet(QUEUE, false);
        if (response == null) {
            System.out.println("QUEUE_EMPTY_BUT_READ_ALLOWED");
            return;
        }
        // Chỉ lab: không xử lý message, trả lại queue để không xóa.
        ch.basicNack(response.getEnvelope().getDeliveryTag(),
                false, true);
        System.out.println("READ_ALLOWED_AND_REQUEUED");
    }

    private static void describeShutdown(ShutdownSignalException signal) {
        Object reason = signal.getReason();
        if (reason instanceof AMQP.Channel.Close close) {
            System.err.println("CHANNEL_CLOSE_CODE="
                    + close.getReplyCode());
            System.err.println("CHANNEL_CLOSE_TEXT="
                    + close.getReplyText());
        } else if (reason instanceof AMQP.Connection.Close close) {
            System.err.println("CONNECTION_CLOSE_CODE="
                    + close.getReplyCode());
            System.err.println("CONNECTION_CLOSE_TEXT="
                    + close.getReplyText());
        } else {
            System.err.println("CLOSE_REASON_TYPE="
                    + (reason == null
                    ? "unknown" : reason.getClass().getSimpleName()));
        }
    }
}
```

**Giới hạn của code:**

- Với `publish`, kết quả confirm ACK + không `basic.return` chứng minh đường route tại thời điểm test, không chứng minh consumer DB commit.
- `basicPublish` là bất đồng bộ; một số channel errors tới qua shutdown listener/confirm timeout. Khi channel đã đóng phải **tạo channel mới** sau khi sửa nguyên nhân.
- `consume` **có thể thay đổi thứ tự/redelivery marker** vì lấy và requeue message. Chỉ chạy trên **queue test**, không chạy trên queue nghiệp vụ thật.
- Khi auth failure xảy ra trước `newConnection` hoàn thành, exception có thể không có `AMQP.Channel.Close`. Lúc đó broker logs là bằng chứng chính.
- `describeShutdown` có thể in `reply text` chứa **tên resource/user**; chỉ đưa vào log nội bộ với quyền truy cập thích hợp, không dùng làm Prometheus label.

### 12.1. Kết quả mong đợi cho ba tài khoản lab

| Credential | `publish` | `consume` | `declare` |
| --- | :---: | :---: | :---: |
| `orders_pub` | PASS | 403 | 403 |
| `orders_consumer` | 403 | PASS | 403 |
| `orders_topology` | 403 theo policy hiện tại | 403 theo policy hiện tại | PASS |

**Diễn giải:** `orders_topology` có `read` trên exchange để bind, **không có `read` trên queue**; có `write` trên queue để bind, **không có `write` trên exchange** để publish. Nếu một app deployer cũng cần publish thử, hãy cấp một **quyền chỉ cho đúng trường hợp** hoặc dùng publisher user riêng, đừng chuyển topology account thành superuser.

### 12.2. Sai credentials và sai vhost

Thay environment `RABBITMQ_PASSWORD` bằng một giá trị giả chỉ ở lab và chạy `publish`:

- Kết nối không thành công, thường có authentication failure trên client.
- Broker log chứa `invalid credentials` hoặc cơ chế backend liên quan.
- Không có `queue.declare`/`basic.publish` resource-level channel error vì chưa mở được session.

Đổi `f.setVirtualHost("orders_lab")` sang một vhost khác mà user không có quyền:

- Mật khẩu có thể vẫn đúng nhưng `connection.open` bị từ chối.
- Xem broker log `access to vhost ... refused` và `list_user_permissions`.
- Không tạo vhost mới hoặc cấp quyền rộng trên production chỉ để làm test PASS.

## 13. Spring Boot/Spring AMQP: lỗi ACL khi ứng dụng **tự khai báo topology**

Một publisher Spring Boot có `write` trên `orders.events`. Nhưng code còn khai báo:

```java
@Bean
Queue billingQueue() {
    return QueueBuilder.durable("orders.billing").build();
}
```

Khi `RabbitAdmin` tự khai báo queue lúc connection được mở, ứng dụng gửi `queue.declare` cần **configure**. Vì publisher không có quyền đó, broker trả `ACCESS_REFUSED`. Đội phát triển có thể tưởng “không publish được” dù lỗi đầu tiên thực ra xảy ra **trước khi publish**, tại bước tự tạo topology.

### 13.1. Tách quyền của topology khỏi runtime

Thiết kế khuyến nghị:

1. **Deploy/Operator/IaC** tạo vhosts, exchanges, queues, bindings, DLX và policies bằng tài khoản topology được duyệt.
2. **Publisher runtime account** chỉ có `write` trên exchange cần thiết.
3. **Consumer runtime account** chỉ có `read` trên queue được giao.
4. Ứng dụng runtime **không khai báo resources chủ động** nếu không có `configure`.
5. Spring listener tham chiếu queue đã tồn tại; nếu queue bị xóa, coi đó là topology incident chứ không tự nâng quyền admin cho app.

### 13.2. Cấu hình ứng dụng Spring Boot 3.5

Ví dụ `application.yml` cho một **publisher app**:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: orders_lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    # Không auto-create AmqpAdmin khi topology do hạ tầng quản lý.
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Trong Spring Boot 3.5, `spring.rabbitmq.dynamic=false` ngăn tự tạo `AmqpAdmin` bean của auto-configuration (mặc định `true`). Nếu app **tự tạo một `RabbitAdmin` bean**, thiết lập này không tự vô hiệu hóa bean đó. Kiểm application context và cơ chế khai báo topology thực tế của app.

Ví dụ producer code (imports tương ứng từ Spring AMQP):

```java
@Component
public class OrderEventPublisher {
    private final RabbitTemplate rabbit;

    public OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String json) {
        // Publish vào exchange; cần WRITE trên orders.events.
        rabbit.convertAndSend("orders.events", "orders.created", json);
        // Trả về không đồng nghĩa confirm đã đến: production phải quan sát
        // CorrelationData.getFuture() và xử lý basic.return.
    }
}
```

Với **consumer app**, đổi credentials thành `orders_consumer` và dùng cùng vhost. Nếu chỉ có `read`, không để `RabbitAdmin` chủ động declare resources. Listener:

```java
@Component
public class BillingListener {
    @RabbitListener(queues = "orders.billing")
    public void process(String json) {
        // Gọi business service có idempotency/transaction riêng.
        // Spring container AUTO ack sau khi listener thành công theo
        // cấu hình; khác RabbitMQ Java Client autoAck=true.
    }
}
```

Trên RabbitMQ 4.3.1+, **passive queue declaration** cần một trong ba quyền `configure/write/read`; với consumer có `read` trên queue, passive check có thể thành công. Nếu broker cũ hơn, xem lại tài liệu theo phiên bản và operation thực tế. **Không cấp `configure=.*` để chữa một startup check khi chưa biết method nào bị từ chối**.

### 13.3. Lỗi Spring nào tương ứng lỗi RabbitMQ nào?

| Spring log hoặc root cause | Bản chất có thể xảy ra | Điều cần kiểm |
| --- | --- | --- |
| `AmqpAuthenticationException` | AuthN login, user/secret | Authentication logs |
| `PossibleAuthenticationFailureException` | Handshake chưa rõ auth hay network | Logs + TLS/port/auth backend |
| `ShutdownSignalException: 403 ... queue.declare` | Thiếu `configure` trên queue, nếu active | RabbitAdmin và user regex |
| `ACCESS_REFUSED: basic.consume` | Thiếu `read` queue | `list_user_permissions` |
| `404 NOT_FOUND: no queue ...` | Queue chưa tồn tại/sai vhost | IaC/topology state |
| `406 PRECONDITION_FAILED: inequivalent arg` | Queue đã có args/type/durability khác | Existing queue definition |
| `ACCESS_REFUSED: basic.publish` | Thiếu write trên exchange/topic ACL | Exchange, routing key và permissions |

Spring listener containers có retry/recovery riêng khi connection hoặc queue unavailable. `possibleAuthenticationFailureFatal` có thể được cấu hình khác nhau theo listener container type/phiên bản. **Không retry vô hạn một lỗi ACL cố định**; nó tạo log storm và connection churn mà không tự sửa quyền.

### 13.4. Một service cần vừa publish vừa consume?

Nếu publisher và consumer dùng cùng `ConnectionFactory`/account, phải cấp **tổng** quyền cần dùng (ví dụ `write` trên `orders.events` và `read` trên `orders.billing`), nhưng vẫn có thể giữ `configure=^$` nếu topology được quản lý ngoài app. Khi domain cần tách trách nhiệm mạnh hơn, dùng **hai ConnectionFactory hoặc hai services** với credentials khác nhau và kiểm rằng callbacks/containers dùng đúng factory.

## 14. Authentication backend ngoài internal DB: đừng sửa nhầm nguồn quyền

RabbitMQ có thể dùng **internal user database**, **LDAP**, **OAuth 2.0**, **HTTP auth backend** hoặc **TLS X.509 + SASL EXTERNAL**. Cơ chế xác thực và phân quyền có thể do những backend khác nhau xử lý; thêm user vào internal database không chắc giúp một client đang xác thực bằng token hay LDAP.

### 14.1. LDAP

- User/password có thể được xác minh qua directory server.
- Vhost/resource authorization có thể dựa trên **LDAP group/queries** thay vì các regex internal `rabbitmqctl` đang hiển thị.
- Kiểm bind DN/configuration, group mapping, TLS tới LDAP, thời gian cache và status của directory.
- Khi backend LDAP tạm không khả dụng, triệu chứng có thể là auth failure/timeout, không phải “không có user” trong internal DB.

### 14.2. OAuth 2.0/JWT

- Kiểm token còn hạn (`exp`), `iss`/`aud` đúng, Resource Server ID, scopes và clock skew.
- Scope mô tả `configure/read/write` lên vhost/resources, có thể thêm routing key pattern cho topic authorization.
- Nếu token mới đã được cấp nhưng service tiếp tục dùng token cũ, permissions cũ có thể còn đến lúc reconnect/refresh.
- Không in raw bearer token vào log hoặc copy token vào ticket; chỉ dùng các claims tối thiểu được phép.

### 14.3. X.509 certificate và `EXTERNAL`

- RabbitMQ cần TLS listener thích hợp và plugin `rabbitmq_auth_mechanism_ssl` được bật nếu dùng X.509 identity thông qua SASL `EXTERNAL`.
- Client cần gửi đúng **SASL mechanism**. Có certificate hợp lệ nhưng vẫn dùng PLAIN với sai username/password là một luồng khác.
- Kiểm CA trust, certificate subject mapping, expiry, hostname verification và quyền vhost của identity được ánh xạ.
- **Không tắt TLS verification** để xử lý `ACCESS_REFUSED`; nếu client không qua TLS handshake, xử lý trust/cert riêng.

### 14.4. Chuẩn hóa quy trình điều tra

Trước khi chỉnh ACL, hỏi: **authn backend nào thực sự xác thực connection này? authz backend nào quyết định resource?** Có thể internal authn + LDAP authz hoặc một tổ hợp khác. Kiểm `rabbitmq.conf` và plugins active qua kênh quản trị được phép; không tự sửa file config/bật plugin chỉ để điều tra trên production.

## 15. Quyền đã sửa nhưng kết nối cũ vẫn `403`

RabbitMQ có thể **cache authorization decisions trên connection/channel**. Vì vậy, sau khi cập nhật regex hoặc token scopes, một connection đã mở có thể chưa phản ánh quyền mới ngay; ngược lại, xóa bớt quyền có thể không chặn ngay tất cả operations trên connection cũ. Thời gian tùy backend/phiên bản.

Quy trình kiểm chứng:

1. Đối chiếu `list_user_permissions` đã hiển thị đúng vhost/regex và auth backend thực sự.
2. Dừng/tháo connection/channel **của service/instance được phép** hoặc rolling restart ứng dụng có kiểm soát.
3. Tạo connection/channel mới sau khi secrets/permissions đã cập nhật; tránh retry liên tục ngay khi permission chưa propagated.
4. Kiểm lại đúng operation bị từ chối trước đó với service credentials.
5. Kiểm **negative case** để chắc quyền không bị mở rộng ngoài ý muốn.
6. Quan sát broker logs/churn và đảm bảo production data không bị consume/publish thử ngoài kế hoạch.

**Không reset RabbitMQ cluster** hoặc xóa queue để “refresh ACL”. Với tình huống cần thu hồi quyền khẩn cấp, RabbitMQ khuyến nghị **xóa user** (kết nối liên quan sẽ bị đóng) hoặc rotate credential và đóng các connections tương ứng theo change management. Nếu sử dụng external backend, quy trình thu hồi phụ thuộc issuer/LDAP/cache, cần kiểm test thực tế. <https://www.rabbitmq.com/docs/access-control>

## 16. Ma trận sự cố điển hình và cách điều tra có mục tiêu

| Case | Bối cảnh | Dấu hiệu chính | Điều cần kiểm trước | Sửa đúng hướng |
| --- | --- | --- | --- | --- |
| A | Laptop kết nối bằng `guest/guest` được; Pod bị từ chối | `guest can only connect via localhost` | Username, source IP, broker log | Tạo service user mới, không bỏ loopback restriction |
| B | User mới tạo, vhost `orders` không mở được | `access to vhost 'orders' refused` | `list_user_permissions` | Cấp entry đúng vhost |
| C | Publisher publish được nhưng startup báo 403 | `queue.declare ACCESS_REFUSED` | Spring `RabbitAdmin` hoặc topology bean | Tách declarations sang deployment user |
| D | Consumer kết nối được nhưng không nhận message | `basic.consume ACCESS_REFUSED` | `read` regex trên queue | Cấp read đúng queue hoặc sửa queue name |
| E | Publisher qua default exchange bị từ chối | `basic.publish amq.default` | `write` regex có match `amq.default`? | Publish qua exchange nghiệp vụ hoặc cấp đúng default exchange |
| F | Topic exchange publish vài key được, vài key bị 403 | Topic authorization | `list_user_topic_permissions` | Điều chỉnh routing key ACL có kiểm soát |
| G | Auto-binding lúc deploy lỗi | `queue.bind access_refused` | Write queue đích + read exchange nguồn | Cấp hai quyền cho topology user |
| H | Vhost `/` hoạt động, vhost `team/orders` lỗi | URL path sai | `%2F` trong AMQP URI | Encode path, không mở rộng ACL mù quáng |
| I | Upgrade xong passive declare khác trước | 403 tại `queue.declare` passive | RabbitMQ version và method flags | Kiểm semantics 4.3.1+, phân biệt active/passive |
| J | OAuth token còn hạn nhưng scope sai | Access refused theo backend | Token scopes/issuer/audience | Sửa policy/issuer/scope, refresh token |
| K | Người dùng vào được UI nhưng app lỗi AMQP | Management tag không tương ứng ACL | `list_permissions -p vhost` | Sửa quyền resource, không cấp thêm UI admin |
| L | Auth user đúng nhưng host/port khác deploy | Sai broker/vhost/secret | Effective env, DNS, LB endpoint | Sửa client config |
| M | Một số instances thành công, số khác thất bại | Secret versions khác nhau, cache | Per-instance effective user/host/age | Đồng bộ rollout/rotate, reconnect |
| N | Consumer đọc được queue chính nhưng retry queue lỗi | Regex chỉ match queue gốc | Queue name trong `read` và listener config | Gắn đúng queue phụ cần thiết |
| O | Request Management HTTP API 403 nhưng AMQP ổn | HTTP tag/endpoint gate | Response source, UI tag, proxy | Khắc phục HTTP access riêng |
| P | `ACCESS_REFUSED` rồi lỗi liên tục “channel already closed” | Retry trên channel đã bị đóng | Lỗi channel đầu tiên | Dừng retry vô ích, sửa ACL rồi tạo channel mới |

### 16.1. Các câu hỏi giúp cắt thời gian điều tra

1. **Operation nào bị từ chối?** `queue.declare`, `exchange.declare`, `basic.publish`, `basic.consume` hay `queue.bind`?
2. **Resource nào?** Tên queue/exchange thực trong broker log có giống cấu hình ứng dụng không?
3. **Vhost nào?** `/`, `orders`, `team/orders` có đúng tên và URL encoding không?
4. **User nào thật sự đang login?** Có trùng secret/user của từng Pod không?
5. **Auth backend nào?** Internal DB, LDAP, OAuth2 hay EXTERNAL?
6. **Quyền nào?** `configure/write/read` regex hoặc topic routing key regex có match đúng không?
7. **Sau khi sửa, client đã reconnect?** ACL cache/connection pool có giữ session cũ không?
8. **Có cần đặc quyền đó về mặt kiến trúc không?** Hay application đang tự declare thứ hạ tầng phải quản lý?

## 17. Runbook: xử lý `ACCESS_REFUSED` an toàn trên production

### 17.1. Phase 1 — Phân loại (không thay đổi cấu hình)

1. Xác nhận impact: bao nhiêu services/Pods, tỉ lệ publish failures, consumer outage, message backlog và DLQ.
2. Ghi thời điểm UTC, broker node, AMQP/HTTP protocol, vhost, user, operation, error code và reply text.
3. Xem broker logs tại node nhận connection; đối chiếu `state: starting`, `opening` và `channel error`.
4. Kiểm client effective config **đã che secrets**: host/addresses, vhost, username, SASL/TLS settings.
5. Chạy `list_vhosts`, `list_users`, `list_user_permissions`, `list_permissions`, topic permission commands khi phù hợp.
6. Xác định **AuthN, vhost AuthZ, resource AuthZ, topic AuthZ, HTTP UI hoặc lỗi ngoài ACL**.

**Stop condition:** Nếu chưa biết user/vhost/resource đang lỗi, không thay đổi ACL trên sản xuất. Cấp `.* .* .*` trước khi xác định operation có thể biến một lỗi cấu hình thành lỗ hổng bảo mật.

### 17.2. Phase 2 — Chọn phương án khắc phục có phạm vi nhỏ nhất

| Root cause | Hướng khắc phục | Điều **không** nên làm |
| --- | --- | --- |
| Sai password/secret | Sửa secret nguồn đúng, rotate theo runbook, reconnect | Log password để debug |
| `guest` từ remote | Tạo dedicated service user | `loopback_users = none` để mở guest remote |
| Sai vhost/URI | Sửa vhost config/encode path | Tạo thêm vhost ngẫu nhiên |
| Chưa có vhost permission | Cấp permission entry ở **đúng** vhost, với regex tối thiểu | `set_permissions_globally .* .* .*` |
| Thiếu `write` exchange | Cho phép **exchange được gửi** | Cấp write trên mọi exchanges |
| Thiếu `read` queue | Cho phép **queue được consume** | Cấp read trên mọi queues |
| Tự declare từ app | Tách topology sang infra account hoặc quyền configure đúng đối tượng | Gán role administrator cho runtime user |
| Topic key bị chặn | Sửa topic regex/scope theo routing contract | Gỡ tất cả topic rules vô điều kiện |
| External authz sai | Sửa LDAP group/issuer scope/HTTP policy | Cấp internal ACL giả định có hiệu lực |
| Permission mới chưa phản ánh | Reconnect sessions liên quan sau khi kiểm policy | Restart toàn cluster |

### 17.3. Phase 3 — Kiểm thử dương tính **và âm tính**

**Positive test:** Đúng user có thể thực hiện đúng business operation, publisher ACK + no return, consumer nhận event, không còn 403 trong broker log.

**Negative test:** User vẫn **không** tạo queue, xóa exchange, consume queue khác, publish exchange khác hoặc dùng routing key ngoài allowlist.

**Tại sao cả hai?** Nếu chỉ có positive test, một lệnh `set_permissions -p orders user '.*' '.*' '.*'` cũng làm mọi test “xanh” nhưng mở quyền nguy hiểm. Negative test xác nhận giải pháp **không vi phạm least privilege**.

### 17.4. Phase 4 — Giám sát sau khắc phục

- Số authentication/authorization failures trong cửa sổ 5–15 phút giảm về baseline.
- Connection/channel churn và startup retries trở lại bình thường.
- Publisher confirms, mandatory returns, queue ingress/consumer acks, retry/DLQ phù hợp.
- Không có backlog tăng ngoài dự kiến, không có resource alarm.
- IAM/permission changes được lưu trong IaC, có owner và audit.
- Nếu consumer đã gián đoạn, kiểm **oldest message age** và backlog drain; khôi phục ACL chưa có nghĩa business đã xử lý hết.

Nếu publisher gặp lỗi auth/ACL, **đừng bỏ các logical events đã commit**. Với transactional outbox, chúng vẫn phải được replay sau khi quyền phục hồi. Nếu producer không nhận publisher confirm trước channel failure, phân loại **UNKNOWN** và retry idempotent, không tự cho là chắc chắn không gửi được.

## 18. Lỗi quyền tác động thế nào tới publisher confirm, retry và consumer?

### 18.1. Publish authorization thất bại

Khi app `basic.publish` tới exchange không được phép:

- Broker có thể đóng **channel** với `ACCESS_REFUSED`.
- Client chưa chắc nhận exception trực tiếp tại lệnh publish vì nó có thể gửi bất đồng bộ.
- Những confirms pending trên channel có thể có kết quả **không xác định**; phải xử lý theo semantics client và audit.
- Không retry với cùng permission sai vào một vòng vô hạn; chặn publisher/circuit breaker, cảnh báo chủ sở hữu ACL và giữ event trong outbox.

**Lưu ý:** Lỗi `basic.return NO_ROUTE` nghĩa là publish có quyền tới exchange nhưng **không có đường route hợp lệ** (trừ alternate exchange). Đây là **lỗi topology/routing**, không phải AuthZ.

### 18.2. Consumer authorization thất bại

Nếu `basic.consume` bị từ chối, listener không nhận message mới; queue backlog có thể tăng. Nó khác với consumer nhận được message nhưng handler ném exception và nack/requeue hoặc dead-letter.

Vì vậy, xem:

- Queue `messages_ready` tăng? Có active consumers không?
- Consumer container báo `403 ACCESS_REFUSED` trên queue nào?
- Có prefetch/unacked trên connection cũ không?
- Khi permission được sửa, listener có tạo **consumer registration mới** không?
- Có retry/DLQ tăng vì business errors **sau khi** consumer đã kết nối thành công không?

Không tăng prefetch/concurrency để chữa lỗi `403`: consumer không được cấp quyền đọc thì throughput bằng không dù tăng threads.

### 18.3. Topology declaration failure và deploy loop

Khi nhiều replicas Spring Boot cùng startup, mỗi replica cố declare cùng queue với user không có `configure`:

```text
Replica-1: connection OK -> queue.declare -> 403 -> channel closed
Replica-2: connection OK -> queue.declare -> 403 -> channel closed
Replica-3: connection OK -> queue.declare -> 403 -> channel closed
... retries ...
```

Giải pháp: tạo topology trước thông qua infra user, bật ứng dụng runtime chỉ sau khi readiness topology đã đạt, và giới hạn retry/log noise. Nếu queue **không tồn tại**, hãy sửa deployment order/IaC, không biến runtime account thành topology admin.

### 18.4. DLX, delay queues và retry topology

Một service có thể đọc queue chính nhưng không đọc được queue retry/DLQ do ACL regex quá hẹp. Tuy nhiên, không có nghĩa consumer luôn cần đọc DLQ: **recovery worker riêng** nên sở hữu DLQ và quyền tương ứng. RabbitMQ broker **dead-lettering nội bộ** không nhất thiết yêu cầu mọi consumer có quyền consume DLQ. Phân quyền dựa trên **ai thực sự thực hiện AMQP operation**.

### 18.5. Giữ message safety khi sửa ACL

- Không purge queues chỉ để loại những messages “bị kẹt”; điều đó làm mất dữ liệu.
- Không auto-ack hoặc disable publisher confirms để làm lỗi biến mất.
- Không tạo queue mới cùng tên ở vhost khác rồi chuyển traffic mù quáng.
- Sau sửa, với workloads at-least-once, kiểm redelivery và idempotent consumers.
- Giữ audit event IDs để đối soát những publishes không có kết quả dứt khoát.

## 19. Mật khẩu, secrets, rotation và bootstrap credentials

### 19.1. `guest` và quyền local loopback

RabbitMQ mặc định tạo user `guest`/password `guest` trong database mới, cho phép từ **localhost của node broker**. Một Pod khác hoặc laptop remote dùng `guest` sẽ bị từ chối với log `guest can only connect via localhost`.

**Sửa đúng:** tạo application user với mật khẩu ngẫu nhiên, gán đúng vhost/regex; hạn chế network/TLS. **Không** đặt `loopback_users = none` để cho `guest` truy cập từ remote, vì điều này mở user mặc định mật khẩu nổi tiếng.

### 19.2. Password có ký tự đặc biệt

Các ký tự `!`, `&`, `$`, `%`, `@`, `:` có thể bị xử lý bởi shell/YAML/URI/parser:

- Bash history expansion có thể diễn giải `!` tùy shell mode.
- Password trong URI phải percent-encode `@`, `:`, `/`, `%`; đừng double-encode.
- Kubernetes Secrets không tự giải quyết lỗi app lấy **key sai** hoặc secret chưa được rollout vào container.
- Khi chuyển từ Java `setUsername/setPassword` sang URI `setUri`, cần kiểm vhost và encoding.
- Tránh in full `SPRING_RABBITMQ_PASSWORD`/env vào logs hoặc paste vào issue.

### 19.3. Bootstrap credentials không nhất thiết được cập nhật sau restart

Trong Docker/Helm deployments, biến `RABBITMQ_DEFAULT_USER`/`RABBITMQ_DEFAULT_PASS` thường dùng **khi một node mới khởi tạo database**. Trên volume/PVC có metadata sẵn, thay biến bootstrap rồi restart **không tự đổi password user đã tồn tại**. Quản lý user trên RabbitMQ/secret backend thực và đồng bộ client credentials theo quy trình rotation.

### 19.4. Rotation an toàn

1. Xác định source of truth của credentials và applications nào sử dụng.
2. Chuẩn bị user mới hoặc change password theo chiến lược zero/minimal downtime.
3. Cấp permissions tối thiểu, test login/vhost/resource/negative cases.
4. Rollout secret đến clients và xác minh reconnect.
5. Thu hồi user/secret cũ, đóng sessions cũ khi cần theo policy.
6. Kiểm không còn connection sử dụng credentials cũ; giữ audit, tránh log giá trị password.

Không thay đổi mật khẩu production chỉ để tái hiện một lỗi đã đủ bằng chứng từ broker logs.

## 20. Các lệnh chẩn đoán nâng cao và giới hạn của chúng

Để điều tra có hệ thống, tách lệnh **xem trạng thái** với lệnh **thử danh tính** và lệnh **thay đổi ACL**. Không nhầm việc CLI truy cập được broker bằng Erlang cookie với việc một application user AMQP được xác thực.

### 20.1. Những lệnh quan sát an toàn

```bash
# Kiểm RabbitMQ node và listeners:
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners

# Kiểm user/vhost/resource ACL:
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_user_permissions orders_pub
rabbitmqctl list_permissions -p orders_lab
rabbitmqctl list_topic_permissions -p orders_lab

# Đang có connections user/vhost nào?
rabbitmqctl list_connections name user vhost state channels
```

Kiểm `list_connections` hữu ích khi service sau rollout đang dùng **user khác** dự kiến. Tuy nhiên user có permissions đúng nhưng **không có active connection** có thể là do service chưa connect, network/TLS/authn error hoặc đã reconnect đến cluster khác; đừng kết luận “permissions sai” chỉ vì không thấy connection.

### 20.2. `authenticate_user` kiểm password như thế nào?

`rabbitmqctl authenticate_user` yêu cầu username và password để kiểm authentication theo backend được cấu hình:

```text
rabbitmqctl authenticate_user <username> <password>
```

Đây là **cú pháp mô tả**, không phải lệnh để copy nguyên văn trong production. Nếu truyền password trực tiếp ở command line, nó có thể xuất hiện trong **shell history, process arguments, terminal transcript**; chỉ dùng qua quy trình bảo mật được phê duyệt trong lab, không đăng output chứa secrets. Với một ứng dụng sản xuất, **test connection qua client an toàn và broker auth logs** thường phù hợp hơn là đưa password vào ticket/chia sẻ shell.

**Giới hạn:** `authenticate_user` xác minh **AuthN**, không chứng minh user có quyền vào `orders_lab` hoặc `basic.consume` trên một queue. Một lần xác thực thành công phải được nối tiếp bằng `list_user_permissions` và integration test đúng vhost/resource.

### 20.3. Không nhầm Erlang cookie và AMQP credentials

`rabbitmqctl` dùng Erlang distribution/cookie để kết nối node điều khiển. Nếu CLI báo `nodedown`, `unable to perform operation on node` hay cookie mismatch, đó có thể là lỗi **CLI→broker node auth/connectivity**, không phải AMQP `ACCESS_REFUSED` của user ứng dụng.

Kiểm qua kênh nội bộ được phép:

```bash
rabbitmq-diagnostics erlang_cookie_sources
rabbitmq-diagnostics resolve_hostname rmq1
```

Không in giá trị cookie. Một cluster CLI hoạt động tốt **không** chứng minh username/password của Java/Spring AMQP đúng; chúng là hai loại credentials khác nhau.

### 20.4. Những lệnh thay đổi phải qua change management

| Lệnh | Tác động | Dùng khi |
| --- | --- | --- |
| `add_vhost` | Tạo namespace mới | IaC/deployment đã duyệt |
| `add_user` | Tạo danh tính | Service onboarding |
| `set_permissions` | Ghi **ba regex** của user/vhost | Sửa đúng quyền cần thiết |
| `clear_permissions` | Thu hồi entry/vhost access | Thu hồi có kế hoạch |
| `set_topic_permissions` | Thay routing-key ACL | Topic policy thay đổi |
| `clear_topic_permissions` | Gỡ topic ACL, có thể nới quyền | Chỉ sau phân tích policy |
| `change_password` | Đổi credential | Rotation có phối hợp client |
| `delete_user` | Xóa user, đóng connections tương ứng | Incident/security revocation |

**Không coi bất kỳ lệnh nào ở bảng này là “debug read-only”.** Các chỉnh sửa có thể ảnh hưởng nhiều services đang dùng chung user; vì vậy cần inventory, backup ACL state, owner approval và đo sau thay đổi.

## 21. Quan sát ACL failures trên broker, application và hệ thống vận hành

Một dashboard chỉ có `connection count` sẽ không chỉ ra lý do `ACCESS_REFUSED`. Kết hợp logs/metrics ở ba tầng:

| Tầng | Nên quan sát | Tránh |
| --- | --- | --- |
| Broker logs | Authentication failures, vhost refused, channel ACL errors, node/time | Log raw tokens/passwords |
| Broker metrics | Connection/churn, channel closures, queue ready/unacked, publish/consume rates | Tự suy diễn mọi channel close là ACL |
| App Java/Spring | Exception class, AMQP reply code, method, vhost, logical service | In full URI có credentials |
| Deployment | Secret version/rollout time, auth backend change, topology diff | In Kubernetes Secret values |
| Business | Outbox pending age, consumer backlog, DLQ, business commits/s | Đánh đồng broker lắng nghe port với business healthy |

### 21.1. Metric names gợi ý do ứng dụng tự instrument

```text
app.rabbitmq.connection.failures{stage="authentication"}
app.rabbitmq.connection.failures{stage="vhost_open"}
app.rabbitmq.channel.closures{reason="access_refused"}
app.rabbitmq.channel.closures{reason="not_found"}
app.rabbitmq.channel.closures{reason="precondition_failed"}
app.rabbitmq.publisher.outcomes{outcome="unknown"}
app.rabbitmq.listener.start.failures{reason="resource_acl"}
```

Đây là **tên logic gợi ý**, không phải RabbitMQ/Micrometer built-in meter names. Đặt label có cardinality thấp như `service`, `environment`, `stage` và `reason`. Không dùng **full reply-text**, password, token, user-specific IP, eventId hoặc dynamic queue name làm metric label vô hạn.

### 21.2. Tương quan theo thời gian

```text
14:02  Deployment đổi RabbitMQ username trong Secret
14:03  Pod mới tạo connection, authn success
14:03  AmqpAdmin gọi queue.declare => channel 403
14:04  12 Pod retry consumer startup, connection churn tăng
14:05  orders.billing queue ready tăng
14:11  Tắt auto-declare, giữ topology từ IaC
14:12  Listener reconnect, consume success
14:20  Backlog trở lại baseline
```

Đây là kịch bản **giả định**. RTO của business flow không nên dừng lúc “ACL đã đổi” nếu consumer vẫn chưa xử lý backlog theo SLO. Thống kê lỗi `403` có thể giảm trong khi việc xử lý nghiệp vụ còn gián đoạn vì client không reconnect.

### 21.3. Alert phù hợp

- Tăng đột biến authentication/vhost failures của cùng service sau rollout.
- Channel closures do `403` tăng và listener active consumers giảm.
- Publisher confirmed throughput giảm trong khi outbox pending tăng.
- Consumer acknowledgements giảm, `messages_ready`/oldest message age tăng.
- Có quyền bị mở rộng ngoài baseline/IaC policy, đặc biệt runtime account mới có `configure` rộng hoặc user mặc định từ remote.

Alert ACL chỉ nên page người trực khi tác động service/SLO đáng kể; một lần negative access test bị từ chối đúng chính sách **không phải** sự cố production.

## 22. Bài thực hành kiểm chứng `ACCESS_REFUSED` trong lab

**Điều kiện bắt buộc:** Broker lab hoặc vhost riêng, service accounts riêng, dữ liệu thử không có PII, có quyền quản trị môi trường đó và không tác động queue thật. Mỗi bài tập phải ghi **user, vhost, operation, expected result, actual log, permission state trước/sau**. Sử dụng topology `orders_lab` ở phần 9.

### Lab A — sai password (AuthN)

1. Tạo `orders_pub` trên RabbitMQ lab với secret ngẫu nhiên.
2. Thử Java `AccessProbe publish` với password đúng: dự kiến connection vào `orders_lab` thành công.
3. Thử với password sai: dự kiến `AuthenticationFailureException`/connection failure, broker log `invalid credentials`.
4. Xác minh chưa có lỗi `queue.declare` hoặc `basic.publish` trên channel vì connection chưa hoàn tất.
5. Khôi phục secret đúng và reconnect.

**Đạt:** Người học không sửa `configure/write/read` để chữa một lỗi password.

### Lab B — đúng password nhưng thiếu vhost permission

1. Tạo một user **`new_reader`** trong lab nhưng **chưa gán permission nào** ở `orders_lab`.
2. Kiểm `list_users` thấy user, `list_user_permissions new_reader` không có entry cho vhost.
3. Kết nối thử bằng Java Client đúng username/password, `setVirtualHost("orders_lab")`.
4. Quan sát broker log `access to vhost 'orders_lab' refused`.
5. Gán `read` chính xác trên `orders.billing` và hai regex còn lại là `^$`; kết nối lại.

**Đạt:** Phân biệt **user tồn tại** với **user được phép vào vhost**.

### Lab C — producer chỉ được publish exchange

1. `orders_pub` có `configure=^$`, `write=^orders[.]events$`, `read=^$`.
2. Thử `AccessProbe publish`: dự kiến **PASS**, exchange đã tồn tại và binding đúng.
3. Thử `AccessProbe declare`: dự kiến **403 queue.declare**.
4. Thử `AccessProbe consume`: dự kiến **403 basic.get**.
5. Khẳng định permission list không hề bị mở rộng sau thử.

**Đạt:** Positive publish và negative configure/read đều đúng.

### Lab D — consumer read-only và passive declaration

1. Với `orders_consumer`, chạy `AccessProbe consume`: được phép đọc.
2. Thử `queueDeclarePassive("orders.billing")` bằng Java Client trên RabbitMQ 4.3.1+: dự kiến qua nếu queue tồn tại.
3. Thử active `queueDeclare("orders.billing", ...)`: dự kiến `ACCESS_REFUSED` thiếu configure.
4. Với RabbitMQ trước 4.3.1, ghi rõ phiên bản và so semantics thực thay vì kết luận code hỏng.

**Đạt:** Phân biệt active vs passive declare và version dependency.

### Lab E — default exchange `amq.default`

1. Dùng `orders_pub` chỉ có write exchange `orders.events`.
2. Gửi `basicPublish("", "orders.billing", ...)`: dự kiến không có quyền write `amq.default` và lỗi channel 403.
3. Gửi `basicPublish("orders.events", "orders.created", ...)`: dự kiến PASS.
4. Chỉ khi nghiệp vụ yêu cầu default exchange, xem xét regex `^(amq[.]default|orders[.]events)$`; kiểm negative publish tới exchange khác vẫn fail.

**Đạt:** Giải thích được vì sao routing key giống tên queue không quyết định quyền publish.

### Lab F — binding cần **hai** quyền resource

1. Dùng user topology có configure exchange/queue, nhưng tạm **chưa** cho `read` trên source exchange.
2. Thử `queueBind("orders.billing","orders.events","orders.created")` trên lab: dự kiến access refused.
3. Cấp `read` source exchange, giữ `write` trên destination queue, thử lại: dự kiến thành công.
4. Tắt permission sau lab theo policy đã lưu và không ảnh hưởng service accounts khác.

**Đạt:** Không nhầm `queue.bind` chỉ cần `configure`.

### Lab G — topic routing-key ACL

1. Dùng `set_topic_permissions` cho `orders_pub` và exchange `orders.events` chỉ cho key `orders.created`.
2. Publish đúng key: PASS.
3. Publish `orders.cancelled`: dự kiến topic authorization từ chối, dù resource write exchange vẫn match.
4. Kiểm broker logs, `list_user_topic_permissions` và rằng consumer queue ACL không thay đổi.

**Đạt:** Xác minh hai lớp `write on exchange` và `topic key` khác nhau.

### Lab H — Spring Boot auto declaration

1. Dùng `spring-boot-starter-amqp`, kết nối bằng `orders_pub` có quyền publish nhưng không configure.
2. Đặt `@Bean Queue` và để `RabbitAdmin` active; xem error `queue.declare 403` khi startup/connection initialization.
3. Chuyển topology sang bước infra và đặt `spring.rabbitmq.dynamic=false`, loại bỏ `RabbitAdmin` bean tự tạo nếu có.
4. Chạy lại publisher theo đúng exchange/routing key: xác nhận publish thành công qua confirms/returns.
5. Không cấp thêm `configure` cho runtime account.

**Đạt:** Sửa **kiến trúc sở hữu topology** thay vì mở rộng ACL không cần thiết.

### Lab I — quản trị UI khác AMQP

1. Giữ `orders_pub` không có management tag, `write` trên exchange đúng.
2. Java publisher có thể chạy, nhưng user không truy cập UI nếu không có tag phù hợp.
3. Tạo account monitor riêng có tag `monitoring` và permissions phù hợp; kiểm UI.
4. Không trao `administrator` cho business publisher.

**Đạt:** Không đánh đồng HTTP `403` với channel `403` của AMQP.

### Lab J — cache và reconnect

1. Mở một connection của user lab với regex `read` cho một queue.
2. Trong lab, thay regex có kiểm soát để hạn chế quyền, ghi thời điểm đổi.
3. So operation trên connection/channel **đã mở** và **connection mới**; ghi mọi khác biệt do cache.
4. Khôi phục policy, reconnect và kiểm negative tests.

**Đạt:** Hiểu tại sao thay permissions không nhất thiết ảnh hưởng ngay mọi session, và biết cách thu hồi phù hợp mà không restart toàn broker.

### 22.1. Mẫu bảng ghi kết quả

| Case | User/vhost | Operation | Expected | Actual | Evidence |
| --- | --- | --- | --- | --- | --- |
| A | orders_pub / orders_lab | authenticate wrong password | connection fail | (điền) | broker login log |
| B | new_reader / orders_lab | connection.open | vhost refused | (điền) | list_user_permissions |
| C | orders_pub / orders_lab | queue.declare | channel 403 | (điền) | broker channel error |
| D | orders_consumer / orders_lab | basic.get | pass | (điền) | Java probe |
| E | orders_pub / orders_lab | basic.publish default | channel 403 | (điền) | AMQP method + regex |
| F | orders_topology / orders_lab | queue.bind | fail → pass after narrow fix | (điền) | ACL diff |
| G | orders_pub / orders_lab | topic publish wrong key | denied | (điền) | topic perms |
| H | orders_pub / orders_lab | Spring RabbitAdmin declare | fail → pass after topology split | (điền) | app/broker logs |

**Các kết quả “Expected” không phải kết quả đã chạy.** Hoàn thành bài lab khi người học đối chiếu thật log/client/permissions; nếu môi trường khác phiên bản hoặc backend thì ghi **khác biệt có giải thích**, không sửa kỳ vọng cho đẹp.

## 23. Thiết kế ACL bền vững và tránh lặp lại sự cố

Một lần sửa `ACCESS_REFUSED` chỉ thực sự hoàn tất khi cách tạo users/permissions, rollout secrets và topology được **mã hóa thành quy trình lặp lại được**. Nếu chỉnh thủ công trên một cluster rồi lần sau Helm/IaC import lại definitions cũ, lỗi có thể xuất hiện trở lại.

### 23.1. Quy định tài khoản theo vai trò

| Loại user | Quyền nên có | Quyền nên tránh |
| --- | --- | --- |
| Publisher | `write` đúng exchanges, topic keys nếu cần | `configure` toàn vhost, `read` mọi queues |
| Consumer | `read` đúng queues | `write` mọi exchanges, `configure` rộng |
| Topology deployer | Đúng `configure` resources, `write/read` cần để bind, DLX/AE | Dùng làm credential runtime cho business apps |
| DLQ/retry worker | `read` DLQ cần xử lý, `write` exchange replay | `read` mọi queues khác hoặc xóa/purge |
| Monitoring user | Tag/rights vừa đủ cho Management API/monitoring | Business service dùng quyền administrator |
| Emergency admin | Quyền theo break-glass policy, MFA/vault/audit | Dùng thường xuyên trong application config |

**Mỗi user/vhost ACL là một phần của hợp đồng kiến trúc.** Đổi tên exchange/queue hoặc thêm retry/DLX cần đi kèm thay đổi **ACL và integration tests**. Trong review PR, mọi regex `.*` nên được cảnh báo nếu xuất hiện cho runtime account.

### 23.2. Infrastructure as Code và permission drift

Một quy trình GitOps/definitions được kiểm soát nên:

1. Giữ resource inventory: `exchange`, `queue`, `binding`, vhost, queue type và routing key.
2. Định nghĩa danh tính service và **ACL allowlist** tương ứng.
3. Tạo topology trước rollout application.
4. Inject secrets qua Secret Manager/External Secrets, không lưu raw password vào Git.
5. Kiểm user được gán đúng vhost, sau đó mới bật publisher/listener traffic.
6. Chạy **positive/negative ACL integration tests** trên staging.
7. Theo dõi config drift từ Management UI hoặc manual CLI.
8. Khi rotate credential, cập nhật cả clients và chủ động xử lý existing connections.

Nếu startup cần tạo temporary reply queues (ví dụ RPC sử dụng `amq.gen-...`), đừng tự động gán `configure=.*`. Hãy tìm các resource names thật do framework tạo, cân nhắc regex hạn chế như `^amq[.]gen.*` trên đúng vhost và quyền operations tương ứng. Server-named queues có lifecycle khác durable business queues; phải kiểm API behavior trước khi cấp quyền.

### 23.3. Nhiều vhost hay cùng một vhost?

Vhost là **namespace security boundary** ở RabbitMQ:

- Cùng resource name ở hai vhosts không cùng queue.
- Users có thể được grant **khác nhau theo từng vhost**.
- Không thể tạo một AMQP `queue.bind` xuyên hai vhosts trực tiếp vì exchange/queue đều thuộc một vhost.
- Federation/Shovel qua vhosts hoặc clusters cần credentials/permissions riêng cho từng endpoint.
- Khi clone vhost `orders` sang `orders-dr`, cần cấu hình **đúng permissions và secrets** cho endpoint DR; không giả định grants tự copy.

Tách vhost theo environment/tenant có thể giúp hạn chế blast radius, nhưng không được coi vhost tự cô lập CPU, disk hoặc node-level resource alarms. Bảo mật và capacity vẫn phải được giám sát ở cấp broker/cluster.

### 23.4. Không quản trị bằng user `guest`

Trong lab local, `guest` có thể tiện để học RabbitMQ, nhưng production nên:

- Xóa hoặc khóa user mặc định theo chính sách đã duyệt.
- Tạo **service identities** riêng với password ngẫu nhiên hoặc backend có thể xoay credential.
- Không cho ứng dụng sử dụng cùng identity với human admin/CI topology deployer.
- Giới hạn AMQP/Management listeners vào mạng được phép, bật TLS/mTLS theo chính sách.
- Theo dõi authentication failures và anomalous permission changes.

## 24. Checklist kết thúc điều tra `ACCESS_REFUSED`

| Kiểm tra | Được xem là đạt khi |
| --- | --- |
| Protocol | Biết lỗi từ AMQP 0-9-1, Management HTTP, TLS hay nguồn khác |
| Broker node | Xác định node/cluster/endpoint thật đã tiếp nhận connection |
| Error type | Có mã/exception và reply text đầu tiên, không chỉ hậu quả “already closed” |
| Identity | User thực tế được xác định, không lộ credentials |
| Backend | Biết authn/authz backend active và nơi quản lý policy |
| Vhost | Vhost tồn tại, URI encode đúng, user có permission entry |
| Resource | Biết exchange/queue/binding/routing key liên quan |
| Permission | `configure/write/read` match đúng operation/resource |
| Topic policy | Nếu topic exchange, đã kiểm key regex và protocol semantics |
| Spring declarations | Runtime app không tự khai báo topology vượt quyền |
| Passive/version | Đã xét thay đổi RabbitMQ 4.3.1+ nếu liên quan |
| Management | HTTP tags/API permission không bị trộn với ACL AMQP |
| Cache/reconnect | New connection thực sự dùng credentials/ACL mới |
| Security | Không bật remote guest, không mở `.* .* .*` cho runtime |
| Validation | Cả positive và negative tests đạt |
| Reliability | Publisher confirms/returns, consumer ACK, outbox/DLQ bình thường |
| Recovery | Backlog/oldest message age và business commits đã phục hồi |
| Audit | Permission change có owner, time, evidence, rollback |
| Prevent recurrence | IaC/definitions, secret rotation/runbooks và integration test được cập nhật |

**Một cách tóm tắt vấn đề tốt trong ticket:**

```text
Incident: RabbitMQ AMQP ACCESS_REFUSED
Service: orders-billing-consumer
Time UTC: 2026-11-28T07:00:00Z
RabbitMQ node/version: rabbit@rmq1 / 4.4.x
Vhost: orders_lab
Authenticated user: orders_consumer
AMQP method: basic.consume
Resource: queue orders.billing
Broker reply: channel.close 403 ACCESS_REFUSED
Observed ACL before: read ^other[.]queue$
Required least privilege: read ^orders[.]billing$
Change: reviewed ACL only, no other verbs changed
Verification: new connection, consume passes;
              publish/declare remain denied
Business impact: queue backlog recovered in 8 minutes
Evidence: internal log + CLI + metrics links
Secret values: NEVER ATTACHED
```

Đây là **mẫu báo cáo**, không phải sự cố thực đã quan sát. Tránh ghi hostnames cá nhân, password, JWT hoặc body message trong ticket có người truy cập rộng.

## 25. Câu hỏi tự kiểm tra

1. Authentication và authorization khác nhau ở bước nào của AMQP handshake?
2. User đã xác thực thành công có chắc được phép vào mọi vhost không?
3. `ACCESS_REFUSED` tại `connection.close` khác gì `ACCESS_REFUSED` tại `channel.close`?
4. Vì sao khi client cũ login sai có thể thấy EOF/possible auth failure thay vì reply code `403`?
5. Broker log nào cho thấy lỗi password sai? Log nào cho thấy lỗi vhost access?
6. Khi log ghi `operation basic.consume ... access to queue X refused`, phải xem cột quyền nào?
7. Với `queue.declare` active, quyền nào là bắt buộc?
8. Với `basic.publish` vào exchange `orders.events`, quyền được kiểm trên resource nào?
9. `basicPublish("", "orders.billing",...)` kiểm write permission cho exchange tên gì?
10. Vì sao `queue.bind` cần cả `write` trên queue đích và `read` trên exchange nguồn?
11. `queue.purge` kiểm `configure` hay `read` theo bảng quyền RabbitMQ 4.4?
12. Việc declare queue với `x-dead-letter-exchange` đòi hỏi kiểm thêm quyền nào?
13. Từ RabbitMQ 4.3.1, passive declarations khác active declarations ra sao về permissions?
14. `^orders.billing$` có khác `^orders[.]billing$` không? Vì sao?
15. `^$` trong RabbitMQ ACL thường được dùng với mục đích gì?
16. Trong `set_permissions`, thứ tự ba regex là gì?
17. Vhost `/` phải biểu diễn thế nào trong AMQP URI?
18. Vì sao URI `amqp://broker/team/orders` không phải biểu diễn đúng vhost `team/orders`?
19. `rabbitmqctl list_user_permissions` giúp trả lời câu hỏi nào?
20. `rabbitmqctl authenticate_user` có kiểm resource permissions trên queue không?
21. RabbitMQ CLI Erlang cookie khác với password của application user ở điểm nào?
22. Vì sao `guest` bị chặn khi kết nối từ remote? Cách khắc phục an toàn là gì?
23. User có Management tag `administrator` có mặc nhiên được publish vào mọi exchange không?
24. Vì sao một publisher Java có thể gửi được qua exchange nhưng không qua default exchange?
25. Topic permission regex kiểm cái gì và khác routing pattern `orders.#` thế nào?
26. `RabbitAdmin` có thể gây `403 queue.declare` như thế nào khi application startup?
27. Spring Boot 3.5 `spring.rabbitmq.dynamic=false` làm gì và khi nào chưa đủ?
28. Consumer Spring chỉ có `read` queue có thể sử dụng `@RabbitListener` không, với điều kiện topology nào?
29. Khi channel đã bị broker đóng vì 403, có nên gửi tiếp trên cùng channel không?
30. Tại sao đổi ACL có thể chưa có tác dụng ngay trên existing connections?
31. Nếu RabbitMQ dùng LDAP/OAuth2 authz backend, `rabbitmqctl set_permissions` internal có chắc sửa được quyền hiện hành không?
32. Vì sao token JWT hết hạn hoặc sai audience có thể giống một lỗi sai password?
33. Khi dùng mTLS X.509 với `EXTERNAL`, username/password PLAIN còn được xử lý như thế nào?
34. Một consumer bị từ chối `basic.consume` thì tăng prefetch có giúp không?
35. Vì sao không dùng `set_permissions .* .* .*` như cách chữa nhanh `ACCESS_REFUSED`?
36. Những negative tests nào nên chạy cho một publisher chỉ được `write` một exchange?
37. Lỗi `404 NOT_FOUND` khác `403 ACCESS_REFUSED` và `406 PRECONDITION_FAILED` thế nào?
38. Vì sao `basic.return NO_ROUTE` không phải là quyền bị từ chối?
39. Khi publisher channel đóng và chưa nhận confirm, kết quả publish là gì? Cần bảo vệ event thế nào?
40. Sau khi sửa ACL cho consumer, ngoài hết lỗi `403`, phải kiểm những SLI/business metrics nào?

## Tài liệu tham khảo

- [RabbitMQ 4.4 — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): authn, vhost access, ba regex, bảng operation/permissions, topic authorization, guest, revocation/caching.
- [RabbitMQ — Authentication Failure Notifications](https://www.rabbitmq.com/docs/auth-notification): AMQP `authentication_failure_close`, `ACCESS_REFUSED` lúc handshake và legacy connection closure.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): `403 ACCESS_REFUSED`, `404 NOT_FOUND`, `405 RESOURCE_LOCKED`, `406 PRECONDITION_FAILED` và channel lifecycle.
- [RabbitMQ — rabbitmqctl CLI Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_users`, `list_user_permissions`, `list_permissions`, `set_permissions`, `set_topic_permissions`, `authenticate_user`.
- [RabbitMQ — AMQP URI Specification](https://www.rabbitmq.com/docs/uri-spec): vhost `/`, path encoding, credentials percent-encoding.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespaces, vhost deletion/creation, multi-tenancy.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): tags, HTTP API access, management permissions.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): password hashing, user credentials và quản trị bảo mật.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): JWT scopes, resource server, token authorization.
- [RabbitMQ — LDAP Authentication Backend](https://www.rabbitmq.com/docs/ldap): directory-backed authentication/authorization và mappings.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): X.509, truststore/CA và TLS listener diagnostics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phân biệt published/returned/acked và kết quả chưa biết khi channel bị đóng.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): broker logs, connection/channel health và operational metrics.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.dynamic`, `virtual-host`, user/password, publisher confirms.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, `RabbitAdmin` và lifecycle.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): listener startup/recovery và authentication failure behavior.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): active/passive queue declaration, confirms, consume/get.

**Ghi nhớ:** Không sửa `ACCESS_REFUSED` bằng việc **mở mọi quyền**. Hãy tìm **AMQP method + user + vhost + resource + auth backend** trong broker logs, xác định bước lỗi là **login**, **vhost open** hay **channel resource operation**, kiểm đúng regex `configure/write/read` và topic ACL, sửa phạm vi nhỏ nhất rồi **reconnect và thử cả case được phép lẫn bị cấm**. Với Spring AMQP, việc `RabbitAdmin` tự khai báo topology thường là nguồn gốc của `403 queue.declare` khi runtime user chỉ được publish/consume. Cuối cùng, hãy kiểm publisher confirms, consumer ACK và business backlog để bảo đảm luồng đã phục hồi thực sự.
