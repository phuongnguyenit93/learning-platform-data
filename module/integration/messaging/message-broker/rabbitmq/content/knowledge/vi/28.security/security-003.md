# Quyền configure, write, read theo biểu thức tên tài nguyên

Một ứng dụng Java hoặc Spring Boot có thể kết nối RabbitMQ bằng tài khoản hợp lệ nhưng vẫn nhận lỗi `ACCESS_REFUSED` khi khai báo queue, publish message, tạo binding hoặc tiêu thụ message. Nguyên nhân là **xác thực tài khoản thành công không đồng nghĩa tài khoản có mọi quyền trên exchange và queue**. RabbitMQ kiểm tra quyền theo **virtual host (vhost)**, **loại thao tác** và **tên tài nguyên**.

Với AMQP 0-9-1, cơ chế phân quyền tài nguyên nền tảng dùng ba biểu thức chính quy: **`configure`, `write`, `read`**. Một tài khoản phát sự kiện có thể chỉ được `write` vào một exchange; một consumer chỉ được `read` từ một queue; còn tài khoản triển khai topology cần quyền khác để khai báo exchange, queue, binding và dead-letter exchange. Nếu cấp rộng cả ba quyền bằng `.*` cho mọi dịch vụ, hệ thống rất khó giới hạn tác động khi ứng dụng bị lỗi hoặc thông tin đăng nhập bị lộ.

Bài thuộc chương **Bảo mật** của module RabbitMQ. Ta sẽ xây dựng bản đồ chính xác giữa lệnh AMQP và quyền, thiết kế regex **least privilege**, thực hành cấp quyền bằng `rabbitmqctl`, thử các ca bị từ chối bằng Java/Spring AMQP và phân tích những trường hợp đặc biệt như `queue.bind`, DLX, alternate exchange, default exchange, passive declaration và topic authorisation. Các ví dụ gắn với exchange, queue, binding, routing, consumer acknowledgement, retry, DLQ và vận hành ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **authentication**, **quyền truy cập vhost**, **quyền tài nguyên** và **tag giao diện quản trị**.
2. Giải thích regex `configure/write/read` khớp **tên exchange hoặc queue**, không tự khớp routing key hay nội dung message.
3. Ánh xạ đúng quyền cần thiết cho `exchange.declare`, `queue.declare`, `queue.bind`, `exchange.bind`, `basic.publish`, `basic.consume`, `basic.get` và `queue.purge`.
4. Dùng `^$` để không cấp quyền, `^...$` để khóa đúng tên, `[.]` để khớp dấu chấm; tránh regex quá rộng.
5. Tạo tài khoản riêng cho **publisher**, **consumer** và **topology provisioner**, có quyền vừa đủ trong một vhost.
6. Hiểu các quyền bổ sung khi khai báo queue có **dead-letter exchange (DLX)**, exchange có **alternate exchange (AE)** hoặc thao tác với default exchange `amq.default`.
7. Phân biệt quyền resource với **topic permissions** kiểm soát routing key của topic exchange.
8. Khắc phục `ACCESS_REFUSED` qua tên user, vhost, lệnh AMQP, regex và trạng thái connection; kiểm chứng bằng test **cho phép** và **từ chối**.

## 2. Ba lớp kiểm soát khi client kết nối RabbitMQ

```mermaid
flowchart TD
    C["Spring Boot / Java Client"] --> N["Kết nối TCP hoặc TLS"]
    N --> A{"Authentication: user/password, JWT hoặc x.509"}
    A -->|Không hợp lệ| R1["Từ chối kết nối"]
    A -->|Hợp lệ| V{"User có quyền ở vhost mục tiêu?"}
    V -->|Không| R2["ACCESS_REFUSED khi mở vhost"]
    V -->|Có| P["Gửi lệnh AMQP trong vhost"]
    P --> O{"Tên tài nguyên khớp regex quyền tương ứng?"}
    O -->|Không| R3["403 ACCESS_REFUSED, thường đóng channel"]
    O -->|Có| S["Lệnh được phép qua bước ACL"]
    S --> X["Broker còn kiểm tra tồn tại/thuộc tính/quota ..."]
```

**Authentication** trả lời câu hỏi "bạn là ai?". **Authorization** trả lời "bạn được làm gì?". RabbitMQ áp dụng kiểm tra quyền theo hai tầng:

- **Tầng vhost:** Một user mới tạo phải được cấp permission trong **ít nhất vhost mà nó muốn kết nối**. User tồn tại và password đúng nhưng không có quyền vào `orders-dev` vẫn không thể mở connection tới vhost đó.
- **Tầng tài nguyên:** Sau khi vào vhost, các lệnh truy cập exchange và queue phải vượt qua bộ regex quyền. Ví dụ publish cần `write` trên **exchange**, không phải trên queue nhận.

Đừng nhầm **TLS/mTLS** với ACL. TLS bảo vệ kênh truyền và có thể xác thực peer; ngay cả client có certificate được tin cậy vẫn phải thỏa cơ chế xác thực/ủy quyền RabbitMQ đã cấu hình. Khi dùng SASL EXTERNAL lấy username từ client certificate, user ánh xạ vẫn chịu kiểm tra vhost và quyền tài nguyên.

### Virtual host là ranh giới logic

```text
RabbitMQ Cluster
├── vhost orders-dev
│   ├── exchange orders.events
│   ├── queue orders.created.q
│   └── permissions user=orders_publisher, orders_consumer ...
└── vhost orders-prod
    ├── exchange orders.events
    ├── queue orders.created.q
    └── permissions hoàn toàn độc lập
```

Hai exchange cùng tên trong hai vhost là **hai tài nguyên khác nhau**. Cấp quyền `write` vào `orders.events` của `orders-dev` **không** cấp quyền tương tự ở `orders-prod`. Vhost tạo cách ly **logic**, không cách ly hoàn toàn CPU, RAM, disk của cluster.

**User tag** như `management`, `monitoring`, `policymaker`, `administrator` kiểm soát các khả năng của Management UI/API. Tag `administrator` **không tự thay thế** quyền `configure/write/read` trên các resource của một vhost. Ngược lại, user có quyền consume AMQP không nhất thiết có quyền đăng nhập UI.

## 3. Mô hình ACL là bộ ba regex theo tên resource

Một entry permissions về mặt ý tưởng có dạng:

```text
user + vhost
  ├── configure = "<regex cho tên tài nguyên>"
  ├── write     = "<regex cho tên tài nguyên>"
  └── read      = "<regex cho tên tài nguyên>"
```

Ví dụ:

```bash
rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'
```

Ba tham số sau username **luôn theo thứ tự**:

1. `configure` = `^$`: không cho user khai báo/xóa tài nguyên có tên thông thường.
2. `write` = `^orders[.]events$`: chỉ cho phép publish vào exchange **đúng tên** `orders.events`.
3. `read` = `^$`: không cho consume từ queue có tên thông thường.

RabbitMQ so **tên tài nguyên** với regex phù hợp thao tác. Nó **không** so regex này với routing key, message body, header `type` hay Java class name.

### Vì sao `^...$` và `[.]` quan trọng?

| Regex | Khớp ví dụ | Điều dễ nhầm |
|---|---|---|
| `^orders[.]events$` | Chỉ `orders.events` | An toàn khi muốn đúng một exchange |
| `^orders[.]` | Mọi tên bắt đầu `orders.` | Phù hợp nếu đã cố ý cấp quyền cả namespace |
| `^orders[.](created|cancelled)[.]q$` | `orders.created.q`, `orders.cancelled.q` | Cho phép danh sách queue cụ thể |
| `^orders.*` | `orders.events`, `orders_private`, `ordersX` | Dấu `.` là wildcard, pattern có thể rộng hơn dự kiến |
| `.*` | Mọi tên tài nguyên | Gần như toàn quyền đối với loại thao tác trong **vhost đó** |
| `^$` hoặc `''` | Không khớp tên resource thông thường | Biểu diễn **không cấp** nhóm quyền |
| `^amq[.]gen.*$` | Tên queue do broker tạo, ví dụ `amq.gen-...` | Chỉ dùng nếu ứng dụng thực sự cần queue tên ngẫu nhiên |
| `^amq[.]default$` | Default exchange qua tên kiểm tra ACL | Không mặc nhiên cấp quyền chỉ vì exchange có sẵn |

**Không dùng dấu chấm trần để thay cho dấu chấm trong tên.** Trong regex, `orders.events` có dấu `.` nghĩa là "một ký tự bất kỳ", nên có thể khớp `ordersXevents`. Dùng `orders[.]events` hoặc `orders\\.events` trong ngữ cảnh chuỗi đã escape đúng.

**Đừng bỏ dấu neo `^` và `$` khi cần khớp toàn bộ tên.** Nếu cố ý cấp quyền theo prefix, dùng một prefix rõ `^orders[.]` và xét mọi resource dự kiến/không dự kiến có thể mang prefix đó.

### Regex không phải topic binding pattern

Ba cách viết dưới đây **không tương đương**:

| Công cụ | Ví dụ | Được so với |
|---|---|---|
| Resource permission regex | `^orders[.]events$` | Tên exchange hoặc queue |
| Topic exchange binding key | `orders.created.*`, `orders.#` | Routing key phân tách bằng dấu `.` |
| Topic permission regex | `^orders[.]created[.]v1$` | Routing key với cơ chế topic authorisation |

Trong **topic routing**, `*` và `#` có semantics riêng. Trong **regex ACL**, `*` lặp phần trước, còn `#` chỉ là ký tự thông thường. Đừng copy binding pattern `orders.#` thành ACL rồi mong nó giới hạn đúng các queue `orders.*`.

## 4. Bảng quyền AMQP 0-9-1: thao tác nào kiểm tra gì?

Đây là bảng trọng tâm theo **RabbitMQ Access Control** cho AMQP 0-9-1. Ô trống nghĩa là thao tác thông thường không đòi nhóm quyền đó trên resource được nêu; một số option như DLX/AE có kiểm tra bổ sung.

| Lệnh AMQP | `configure` | `write` | `read` |
|---|---|---|---|
| `exchange.declare` | **Exchange đang khai báo** | — | — |
| `exchange.delete` | **Exchange bị xóa** | — | — |
| `queue.declare` | **Queue đang khai báo** | — | — |
| `queue.delete` | **Queue bị xóa** | — | — |
| `queue.bind` / `queue.unbind` | — | **Queue đích** | **Exchange nguồn** |
| `exchange.bind` / `exchange.unbind` | — | **Exchange đích** | **Exchange nguồn** |
| `basic.publish` | — | **Exchange được publish** | — |
| `basic.consume` / `basic.get` | — | — | **Queue được đọc** |
| `queue.purge` | — | — | **Queue được purge** |
| `queue.declare` có DLX | **Queue đang khai báo** | **DLX exchange** | **Queue đang khai báo** |
| `exchange.declare` có alternate exchange | **Exchange đang khai báo** | **AE exchange** | **Exchange đang khai báo** |

**Điểm rất dễ mắc lỗi:** `queue.bind("orders.created.q", "orders.events", "created")` cần:

```text
write permission  trên QUEUE đích       = orders.created.q
read permission   trên EXCHANGE nguồn   = orders.events

KHÔNG phải:
write exchange + read queue như trong publish/consume.
```

Các phương thức binding thay đổi **liên kết giữa hai resource**, do đó RabbitMQ kiểm tra quyền trên **cả hai resource**. Có `configure` trên queue **chưa đủ** để bind queue đó vào exchange.

### Ví dụ tính quyền từng bước

Giả sử:

```text
direct exchange: orders.events
  binding "created" -> queue orders.created.q
```

**Producer publish**:

```java
channel.basicPublish("orders.events", "created", null, body);
```

RabbitMQ kiểm tra **write** trên `orders.events`. Broker route tới `orders.created.q` theo binding hiện có; producer **không cần read trên queue** và cũng không cần write trực tiếp trên queue đó.

**Consumer consume**:

```java
channel.basicConsume("orders.created.q", false, deliverCallback, cancelCallback);
```

RabbitMQ kiểm tra **read** trên `orders.created.q`. Consumer không cần write trên exchange để ACK delivery của chính nó. ACK/NACK vẫn phải đúng `deliveryTag`/channel và tuân thủ QoS.

**Topology provisioner tạo binding**:

```java
channel.queueBind("orders.created.q", "orders.events", "created");
```

RabbitMQ kiểm tra **write** trên queue `orders.created.q` và **read** trên exchange `orders.events`. Việc có cả hai nhóm quyền này không có nghĩa nó được phép publish vào exchange `orders.events`: muốn publish vẫn cần **write trên exchange**.

### Lưu ý an toàn về `queue.purge`

Trong bảng AMQP 0-9-1, `queue.purge` cần **read** trên queue. Điều đó nghĩa là consumer có quyền read một queue **có thể có khả năng xóa các message đang Ready bằng purge** trên cùng queue. Tên nhóm `read` vì vậy **không có nghĩa là "read-only" theo trực giác của database**.

Hãy bảo vệ credential consumer, hạn chế quyền thực thi tooling/purge trong tổ chức, triển khai giám sát và phân tách các queue có độ nhạy cao. Nếu có yêu cầu không cho một dịch vụ có thể purge mà vẫn được consume cùng queue, ba regex resource permissions **không tự cung cấp** một quyền "consume-but-never-purge"; cần thêm biện pháp kiểm soát ngoài ACL cơ bản.

## 5. Quyền đặc biệt khi khai báo DLX và alternate exchange

Ví dụ queue `orders.created.q` muốn dead-letter vào `orders.dead`:

```java
channel.queueDeclare(
    "orders.created.q",
    true, false, false,
    Map.of(
        "x-dead-letter-exchange", "orders.dead",
        "x-dead-letter-routing-key", "created.failed"
    )
);
```

Khi khai báo queue với DLX, RabbitMQ kiểm tra:

- **`configure`** trên queue `orders.created.q`.
- **`read`** trên chính queue `orders.created.q`.
- **`write`** trên DLX exchange `orders.dead`.

Trong trường hợp chỉ khai báo queue thông thường không có DLX, kiểm tra `configure` trên queue là yêu cầu chính. Với các tùy chọn/loại queue đặc biệt, vẫn cần đọc hướng dẫn của phiên bản đang chạy.

Tương tự, khi khai báo exchange `orders.events` có **alternate exchange** `orders.unroutable`, RabbitMQ cần **configure + read trên exchange chính** và **write trên alternate exchange**. Đó là lý do một tài khoản có thể tạo direct exchange thông thường nhưng bị `ACCESS_REFUSED` khi thêm x-argument `alternate-exchange`.

**DLX không phải ACL.** Policy `dead-letter-exchange` điều khiển message bị dead-letter đi đâu; còn quyền của user quyết định có được thực hiện những thao tác khai báo/publish/bind hay không. Quản lý DLX bằng **user policy** có thể giảm ràng buộc x-arguments trong Spring, nhưng vẫn phải đánh giá quyền và kiểm thử hành vi thực tế của broker.

**Cảnh báo:** Không cấp write lên DLX cho mọi publisher chỉ vì DLQ tồn tại. Publisher bình thường cần write trên **business exchange**. Quyền thêm trên DLX chủ yếu liên quan việc khai báo queue có DLX và tác vụ publish trực tiếp tới DLX nếu được cho phép có chủ đích.

## 6. Default exchange và queue do broker cấp tên

Default exchange AMQP 0-9-1 có tên rỗng `""` khi client gọi `basic.publish`:

```java
channel.basicPublish("", "orders.created.q", null, body);
```

RabbitMQ dùng tên **`amq.default`** để kiểm tra quyền resource đối với default exchange. Vì vậy, tài khoản chỉ có `write=^orders[.]events$` sẽ **không** được phép publish trực tiếp qua default exchange cho queue `orders.created.q`.

Đây là một phân biệt bảo mật quan trọng:

| Publish | Exchange thực tế | `write` ACL phải match |
|---|---|---|
| `basicPublish("orders.events", "created", ...)` | Business exchange | `orders.events` |
| `basicPublish("", "orders.created.q", ...)` | Default exchange | `amq.default` |

Muốn cấp quyền cả hai cách, có thể dùng biểu thức rõ:

```text
^(orders[.]events|amq[.]default)$
```

Tuy nhiên, **chỉ thêm `amq.default` khi ứng dụng thực sự cần**. Default exchange có thể publish đến nhiều queue theo routing key là tên queue, nên cấp write vào nó thường mở đường gửi rộng hơn việc chỉ cấp write cho một business exchange. Nếu cần ràng buộc đích, ưu tiên exchange được thiết kế và chỉ cấp quyền đúng tên.

### Queue tên ngẫu nhiên `amq.gen-...`

Một số mô hình như callback/RPC reply queue sử dụng queue exclusive/auto-delete do broker cấp tên. Tên thường bắt đầu bằng `amq.gen-`. Nếu ứng dụng cần tạo, bind và đọc những queue đó, regex phải xét các lệnh cần quyền trên **tên server-generated queue**; ví dụ `^amq[.]gen.*$`.

Tuy nhiên, cấp quyền lên toàn bộ `amq.gen.*` có thể rộng hơn dự kiến trong một vhost dùng chung. Hãy xem đây là namespace nhạy cảm, cân nhắc dùng vhost tách biệt cho workload RPC, thiết kế direct reply-to khi thích hợp hoặc tạo reply queue có tên được kiểm soát.

## 7. Thiết kế least privilege cho ba vai trò của hệ thống đơn hàng

Giả sử vhost `orders-dev` đã có topology:

```mermaid
flowchart LR
    P["orders_publisher"] -->|"write: orders.events"| E["Direct exchange: orders.events"]
    E -->|"routing key created"| Q["Queue: orders.created.q"]
    Q -->|"read: orders.created.q"| C["orders_consumer"]
    Q -.->|"reject/requeue=false"| D["DLX: orders.dead"]
    D -->|"created.failed"| DLQ["Queue: orders.created.dlq"]
    T["orders_topology"] -->|"configure queue/exchange + bind"| E
    T -->|"configure + read/write cho DLX/binding"| Q
    T -->|"provision"| D
```

Chúng ta tách ba tài khoản:

| User | `configure` | `write` | `read` | Được phép |
|---|---|---|---|---|
| `orders_publisher` | `^$` | `^orders[.]events$` | `^$` | Publish vào business exchange, không khai báo/consume |
| `orders_consumer` | `^$` | `^$` | `^orders[.]created[.]q$` | Consume queue chính |
| `orders_topology` | `^orders[.](events\|created[.]q\|dead\|created[.]dlq)$` | `^orders[.](created[.]q\|created[.]dlq\|dead)$` | `^orders[.](events\|created[.]q\|dead)$` | Declare exchange/queue, declare queue có DLX, tạo hai binding |

Giải thích quyền provisioner:

- `configure` khớp **hai exchange + hai queue** để tạo chúng.
- `write` khớp `orders.created.q` khi bind queue chính, `orders.created.dlq` khi bind DLQ, và `orders.dead` để khai báo queue chính với DLX.
- `read` khớp `orders.events` khi bind queue chính; `orders.dead` khi bind DLQ; `orders.created.q` khi khai báo queue có DLX.
- Provisioner **không cần** write vào `orders.events` để khai báo exchange hoặc binding; publisher runtime có quyền đó.

Nếu bổ sung retry queue `orders.retry.q`, quorum queue hay exchange mới, bạn phải cập nhật regex theo **các lệnh thật sự cần chạy**, không mặc định cấp `.*` trên cả vhost.

## 8. Thực hành: tạo RabbitMQ và virtual host riêng

Chỉ thực hành trên broker **thử nghiệm riêng**. Để hạn chế truy cập từ mạng ngoài, cổng Docker được bind vào loopback host:

```bash
docker run -d --name rabbitmq-security-acl-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=acl_lab_admin \
  -e RABBITMQ_DEFAULT_PASS=acl_demo_local_only \
  rabbitmq:4-management

# Tạo vhost dành riêng cho bài học:
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl add_vhost orders-dev

# Tài khoản admin demo cần quyền với vhost vừa tạo.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev acl_lab_admin \
  '.*' '.*' '.*'
```

Mật khẩu `acl_demo_local_only` chỉ là **giá trị minh họa dễ nhớ** trong container cục bộ, không an toàn cho môi trường chia sẻ hoặc production. Với môi trường thực phải dùng secret ngẫu nhiên/secret manager, TLS và hạn chế truy cập broker/Management API.

### Tạo ba service accounts

```bash
# Chạy ở terminal hỗ trợ TTY; CLI hỏi password tương tác.
docker exec -it rabbitmq-security-acl-lab \
  rabbitmqctl add_user orders_publisher

docker exec -it rabbitmq-security-acl-lab \
  rabbitmqctl add_user orders_consumer

docker exec -it rabbitmq-security-acl-lab \
  rabbitmqctl add_user orders_topology
```

Ở bước này, user mới **chưa được cấp quyền** vào `orders-dev`. RabbitMQ không tự cấp full access chỉ vì user vừa tạo.

### Cấp quyền bằng regex

```bash
# Producer: chỉ write vào orders.events.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'

# Consumer: chỉ read từ orders.created.q.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_consumer \
  '^$' '^$' '^orders[.]created[.]q$'

# Provisioner: chỉ đúng resources và quyền phụ thuộc cho DLX/bindings.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_topology \
  '^orders[.](events|created[.]q|dead|created[.]dlq)$' \
  '^orders[.](created[.]q|created[.]dlq|dead)$' \
  '^orders[.](events|created[.]q|dead)$'

# Đọc lại. Thứ tự cột: user, configure, write, read.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_permissions -p orders-dev

docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_user_permissions orders_publisher
```

**Không cấp tag `administrator` cho ba service accounts.** Chỉ user vận hành/provisioning cần quyền quản trị user/vhost qua CLI/Management; account chạy ứng dụng không cần nhìn mọi vhost.

### Cách gỡ quyền

```bash
# Thu hồi permissions trên đúng vhost (CHỈ LAB):
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl clear_permissions -p orders-dev orders_publisher
```

Lệnh `clear_permissions` xóa entry permission của user trong vhost. Nếu muốn tiếp tục lab, chạy lại `set_permissions` ở trên. **Lưu ý kết nối đang mở**: broker có thể cache kết quả ủy quyền theo connection/channel, nên thay đổi quyền có thể cần reconnect để kiểm chứng.

## 9. Khai báo topology bằng account được phép

Ta dùng **Spring Boot 3.5 + Java 17+** và dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Với Spring Boot 4.x, starter chuyên cho RabbitMQ AMQP 0-9-1 là `spring-boot-starter-rabbitmq`. Những ví dụ Java phía dưới dùng Spring AMQP API và tập trung vào quyền broker, không thay đổi semantics của ACL.

Tạo ứng dụng chính `AclSecurityApplication.java` trong package `example.rabbitsecurity` để Spring quét được các lớp ví dụ:

```java
package example.rabbitsecurity;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AclSecurityApplication {
    public static void main(String[] args) {
        SpringApplication.run(AclSecurityApplication.class, args);
    }
}
```

Tạo file `SecurityTopology.java`:

```java
package example.rabbitsecurity;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("acl-topology")
public class SecurityTopology {
    static final String EVENTS = "orders.events";
    static final String MAIN_QUEUE = "orders.created.q";
    static final String DEAD = "orders.dead";
    static final String DEAD_QUEUE = "orders.created.dlq";

    @Bean
    Declarables orderDeclarables() {
        DirectExchange events = new DirectExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DEAD, true, false);

        Queue created = QueueBuilder.durable(MAIN_QUEUE)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("created.failed")
                .build();
        Queue failed = QueueBuilder.durable(DEAD_QUEUE).build();

        return new Declarables(
                events,
                dead,
                created,
                failed,
                BindingBuilder.bind(created).to(events).with("created"),
                BindingBuilder.bind(failed).to(dead).with("created.failed")
        );
    }
}
```

**Vì sao cần đủ ba nhóm quyền?**

1. `RabbitAdmin` khai báo `orders.events`, `orders.dead`: cần `configure` trên **hai exchange**.
2. `RabbitAdmin` khai báo `orders.created.q` có DLX: cần `configure` + `read` trên queue và `write` trên `orders.dead`.
3. Khai báo `orders.created.dlq`: cần `configure` trên DLQ.
4. Bind main queue vào `orders.events`: cần `write` main queue + `read` main exchange.
5. Bind DLQ vào `orders.dead`: cần `write` DLQ + `read` DLX.

Hai phương thức `queue.bind` ở trên có thể thành công **dù provisioner không được phép publish vào business exchange**.

### Chủ động kích hoạt declaration khi chạy profile topology

`RabbitAdmin` thường tự khai báo các `Declarables` khi connection đầu tiên được mở; nếu application không mở connection, việc tạo bean chưa chắc phát ngay lệnh declare. Trong ứng dụng provisioning nhỏ, có thể dùng:

```java
package example.rabbitsecurity;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("acl-topology")
class TopologyStartupCheck {
    @Bean
    ApplicationRunner verifyQueueExists(RabbitTemplate template) {
        return (ApplicationArguments args) ->
                template.execute(channel -> {
                    // Mở connection, để RabbitAdmin tự declare,
                    // rồi xác nhận queue đã tồn tại.
                    channel.queueDeclarePassive("orders.created.q");
                    return null;
                });
    }
}
```

Với user `orders_topology`, passive check có quyền hợp lệ trên queue đó. Nếu gặp lỗi 403 hoặc 406, xem nested AMQP reply code và broker logs để phân biệt **thiếu quyền** với **khai báo tài nguyên không tương đương**.

## 10. Cấu hình Spring Boot: tách profile provisioner, publisher, consumer

Tạo cấu hình chung `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-dev}
    dynamic: false
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Tạo riêng `application-acl-topology.yml`:

```yaml
spring:
  rabbitmq:
    dynamic: true
```

Khi chạy với `acl-topology`, cấp biến môi trường `RABBITMQ_USERNAME=orders_topology` và mật khẩu đã nhập lúc `add_user`. Bật profile làm class `SecurityTopology` được đăng ký và Boot cấu hình `RabbitAdmin` mặc định để declare.

Khi chạy với `acl-publisher` hoặc `acl-consumer`:

- `SecurityTopology` **không** được đưa vào context vì có `@Profile("acl-topology")`.
- `spring.rabbitmq.dynamic=false` không tạo `AmqpAdmin` mặc định của Boot; tránh runtime vô tình khai báo topology cần `configure`.
- Nếu dự án còn **custom RabbitAdmin** hoặc annotation tự tạo queue như `queuesToDeclare`/`bindings`, phải kiểm tra và tắt/hạn chế chúng riêng; đặt `dynamic=false` **không bảo đảm** mọi custom admin đều dừng.

Spring AMQP listener cần queue tồn tại và user có `read`; nó không cần `configure` chỉ để consume một queue đã được provision.

### Publisher chỉ có write exchange

```java
package example.rabbitsecurity;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("acl-publisher")
public class OrderPublisherDemo implements ApplicationRunner {
    private final RabbitTemplate template;

    public OrderPublisherDemo(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(ApplicationArguments args) {
        template.convertAndSend(
                "orders.events", "created", "order-created:O-1001");
    }
}
```

Tài khoản chạy profile này chỉ cần `write` trên `orders.events`. Không cần quyền đọc queue, không cần quyền configure exchange. Với production, bổ sung publisher confirms/mandatory returns và outbox để xử lý publish không xác định kết quả; quyền ACL **không thay thế** độ tin cậy gửi tin.

### Consumer chỉ có read queue

```java
package example.rabbitsecurity;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("acl-consumer")
public class OrderConsumerDemo {
    @RabbitListener(queues = "orders.created.q")
    public void onOrder(String payload) {
        System.out.println("Received order event: " + payload);
        // Production: validation, idempotent business work, retry/DLQ.
    }
}
```

Chạy profile này với `RABBITMQ_USERNAME=orders_consumer`. Broker chỉ kiểm tra `read` trên `orders.created.q` khi consumer đăng ký, còn Spring ACK message sau khi handler return bình thường với `acknowledge-mode=auto`. Khi handler ném exception, cần chính sách retry/NACK/DLQ phù hợp; đó là bài toán độ tin cậy, không phải lý do để cấp rộng ACL.

### Thứ tự chạy lab theo profile

Sau khi tạo Maven project và cấu hình đủ các class ở mục 9–10, chạy lần lượt trong môi trường shell có các biến `RABBITMQ_HOST=localhost` và `RABBITMQ_VHOST=orders-dev`:

1. **Provisioner:** đặt `RABBITMQ_USERNAME=orders_topology`, `RABBITMQ_PASSWORD` là mật khẩu của account này, chạy ứng dụng với `--spring.profiles.active=acl-topology`. Kiểm tra Management UI có exchange, queue, DLQ và bindings.
2. **Consumer:** mở tiến trình thứ hai với `RABBITMQ_USERNAME=orders_consumer` và mật khẩu tương ứng, chạy profile `acl-consumer`. Kiểm tra broker ghi nhận một consumer trên `orders.created.q`.
3. **Publisher:** mở tiến trình thứ ba với `RABBITMQ_USERNAME=orders_publisher` và mật khẩu tương ứng, chạy profile `acl-publisher`. Đoạn `ApplicationRunner` sẽ phát một message, consumer ở bước 2 sẽ nhận.
4. **Negative cases:** thử `AclProbe` ở phần sau bằng từng user, ghi nhận lỗi `ACCESS_REFUSED` cho thao tác không được phép.

Ví dụ lệnh khởi chạy khi các biến môi trường đã được cấu hình cho **từng tiến trình**:

```bash
# Thực hiện từng lần với đúng RABBITMQ_USERNAME/RABBITMQ_PASSWORD
# của topology / consumer / publisher. Không đặt password thật ở command line.
./mvnw spring-boot:run -Dspring-boot.run.profiles=acl-topology
./mvnw spring-boot:run -Dspring-boot.run.profiles=acl-consumer
./mvnw spring-boot:run -Dspring-boot.run.profiles=acl-publisher
```

Ba dòng thể hiện **ba chế độ chạy riêng**, không yêu cầu chạy nối tiếp trong cùng một terminal đang bị chiếm bởi consumer. Nếu bạn dùng Windows PowerShell, tạo biến môi trường `$env:RABBITMQ_USERNAME` và `$env:RABBITMQ_PASSWORD` cho từng cửa sổ; không lưu mật khẩu thật vào script đã commit. Không triển khai ba profile trong cùng một JVM của production: các role nhằm thể hiện **quyền và trách nhiệm riêng**.

## 11. Thử âm bản: các thao tác phải bị từ chối

Một kiểm thử bảo mật tốt không chỉ xác nhận thao tác **được phép** thành công; nó phải chứng minh thao tác **bị cấm** thực sự trả lỗi.

### Bảng kiểm chứng ACL

| User | Lệnh AMQP | Kỳ vọng | Lý do |
|---|---|---|---|
| `orders_publisher` | `basic.publish("orders.events", ...)` | **ALLOW** | Write main exchange |
| `orders_publisher` | `exchange.declare("orders.events")` | **DENY** | Không có configure exchange |
| `orders_publisher` | `basic.get("orders.created.q")` | **DENY** | Không có read queue |
| `orders_publisher` | `basic.publish("", "orders.created.q", ...)` | **DENY** | Không có write `amq.default` |
| `orders_consumer` | `basic.consume("orders.created.q")` | **ALLOW** | Read main queue |
| `orders_consumer` | `queue.declare("orders.created.q")` (active) | **DENY** | Không có configure queue |
| `orders_consumer` | `basic.publish("orders.events", ...)` | **DENY** | Không có write exchange |
| `orders_consumer` | `queue.bind("orders.created.q", "orders.events")` | **DENY** | Không có write queue/read exchange |
| `orders_topology` | Declare exchanges/queues + bindings demo | **ALLOW** | Regex đã bao phủ các quyền phụ thuộc |
| `orders_topology` | `basic.publish("orders.events", ...)` | **DENY** | Không có write main exchange |
| Mọi user trên `orders-dev` | Tự kết nối `orders-prod` không có permission | **DENY** | Vhost ACL độc lập |

**Lưu ý về kiểm thử:** Khi RabbitMQ trả `403 ACCESS_REFUSED` cho một lệnh AMQP sau khi connection đã mở, channel thực hiện lệnh thường bị đóng. Vì vậy **mỗi negative case nên dùng channel riêng**; không gửi lệnh tiếp theo trên channel đã bị đóng rồi gán lỗi mới cho ACL.

### Java Client probe cho allow/deny

Ví dụ class `AclProbe.java` giúp thử những lệnh khác nhau trong vhost `orders-dev`. Mật khẩu được truyền qua biến môi trường, không ghi vào source:

```java
package example.rabbitsecurity;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public final class AclProbe {
    private AclProbe() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: AclProbe <publish|declare|bind|get|default|passive>");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv().getOrDefault(
                "RABBITMQ_HOST", "localhost"));
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            byte[] body = "acl-probe".getBytes(StandardCharsets.UTF_8);
            switch (args[0]) {
                case "publish" -> channel.basicPublish(
                        "orders.events", "created",
                        MessageProperties.PERSISTENT_TEXT_PLAIN, body);

                case "declare" -> channel.exchangeDeclare(
                        "orders.events", BuiltinExchangeType.DIRECT, true);

                case "bind" -> channel.queueBind(
                        "orders.created.q", "orders.events", "created");

                case "get" -> {
                    GetResponse response =
                            channel.basicGet("orders.created.q", false);
                    if (response != null) {
                        // Probe consume thật; tránh dùng trên dữ liệu production.
                        channel.basicAck(
                                response.getEnvelope().getDeliveryTag(), false);
                    }
                }

                case "default" -> channel.basicPublish(
                        "", "orders.created.q",
                        MessageProperties.PERSISTENT_TEXT_PLAIN, body);

                case "passive" ->
                        channel.queueDeclarePassive("orders.created.q");

                default -> throw new IllegalArgumentException(
                        "Unknown probe: " + args[0]);
            }
            System.out.println("Operation completed: " + args[0]);
        }
    }
}
```

**Đọc kết quả:** Với tài khoản `orders_publisher`, `publish` hợp lệ, `declare`/`get`/`default` bị từ chối. Với `orders_consumer`, `get` và `passive` có thể hợp lệ, còn `publish`/`declare`/`bind` bị từ chối. Đối với `get`, nếu không có message thì `response=null`, nhưng quyền read vẫn được kiểm tra.

**Probe không phải integration test hoàn chỉnh**: Nó minh họa lệnh AMQP và ACL, không tự dựng container/broker hay assert mã reply. Trong CI, nên chạy broker riêng, cấp service accounts qua provisioning, xác nhận lỗi gốc `403` rồi tạo channel mới cho mỗi case. Lệnh `basicPublish` trả về từ client không đủ chứng minh message đã được lưu; nếu test mục đích là độ tin cậy, bật publisher confirms.

### Kiểm tra broker logs

```bash
docker logs rabbitmq-security-acl-lab

docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_permissions -p orders-dev

docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_user_permissions orders_consumer
```

Log thường chứa kiểu thông báo:

```text
operation queue.declare caused a channel exception access_refused:
access to queue 'orders.created.q' in vhost 'orders-dev'
refused for user 'orders_consumer'
```

Đây là mô tả lỗi minh họa. Hãy đọc **operation**, **resource**, **vhost**, **username** và mã reply thực tế, không chỉ tìm chữ `ACCESS_REFUSED`.

## 12. Passive declaration: thay đổi đáng chú ý ở RabbitMQ 4.3.1

Một ứng dụng runtime chỉ cần biết queue tồn tại đôi khi gọi:

```java
channel.queueDeclarePassive("orders.created.q");
```

Passive declaration **không tạo queue** và không đổi thuộc tính queue. Từ **RabbitMQ 4.3.1**, passive `queue.declare`/`exchange.declare` cần người dùng có **ít nhất một** trong ba quyền `configure`, `write`, `read` trên resource mục tiêu. Active declaration vẫn cần riêng **`configure`** vì có thể tạo hoặc khai báo lại tài nguyên.

Do đó:

- User consumer chỉ có `read=^orders[.]created[.]q$` có thể **passive check** queue ấy trên RabbitMQ 4.3.1+.
- User publisher chỉ có `write=^orders[.]events$` có thể passive check exchange tương ứng, nếu resource tồn tại.
- Cả hai vẫn bị từ chối khi **active declare** cùng tài nguyên do thiếu `configure`.

Trên các phiên bản cũ hơn, hành vi kiểm tra quyền passive declarations có thể khác; cần test với đúng broker version trong production. **Không thêm `configure` cho mọi consumer** chỉ để vượt một bước active declare không cần thiết.

### Phân biệt passive với 404 NOT_FOUND

Nếu queue chưa tồn tại, `queueDeclarePassive` có thể trả `404 NOT_FOUND` và đóng channel. Đây là lỗi **thiếu tài nguyên**, không nhất thiết là lỗi ACL. Nếu queue tồn tại nhưng user không có quyền, nhận `403 ACCESS_REFUSED` theo chính sách phiên bản.

Với Spring Boot, kiểm tra cả việc `RabbitAdmin` auto-declare ngoài ý muốn; đặt `spring.rabbitmq.dynamic=false` cho runtime-only và không đăng ký custom admin nếu không cần.

## 13. Topic authorisation: muốn giới hạn routing key phải dùng lớp khác

Giả sử publisher được `write` trên topic exchange `orders.events` nhưng chỉ được phát loại sự kiện `orders.created.v1`, không được tự publish `orders.refunded.v1`. **Regex resource permission chỉ kiểm tra tên exchange**; nó không giới hạn routing key của `basic.publish`.

RabbitMQ cung cấp **topic permissions** như một lớp authorization bổ sung cho **topic exchange** (khi được cấu hình):

```bash
# Chỉ khi exchange orders.events được khai báo loại topic.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_topic_permissions \
  -p orders-dev \
  orders_publisher \
  orders.events \
  '^orders[.]created[.]v1$' \
  '^$'
```

Thứ tự hai regex cuối của `set_topic_permissions` là **write routing key** và **read routing key**. Với topic permission trên, publisher có thể publish đúng key `orders.created.v1` nếu đồng thời đã được cấp resource write trên `orders.events`, nhưng bị từ chối khi cố publish key nằm ngoài regex.

**Không áp lệnh này trực tiếp vào lab direct exchange ở mục 9** rồi mong thay đổi hành vi; đây là **ví dụ mở rộng cho một topic exchange**. Khi kiểm thử thực tế, hãy dựng exchange topic riêng và dùng routing key phù hợp.

Lưu ý:

- Topic permission và resource permission là **hai phép kiểm tra khác nhau**. Thiếu resource `write` trên exchange thì topic permission không bù đắp được.
- Với AMQP 0-9-1, các consumer đọc **queue**; resource `read` queue là nền tảng. Khi tạo **binding** tới topic exchange, RabbitMQ còn có thể kiểm tra topic permissions cho binding routing key nếu đã cấu hình.
- Khi chưa định nghĩa topic permissions trong backend nội bộ mặc định, topic authorisation thường **không bổ sung hạn chế**. Vì vậy không thể giả định broker đang giới hạn routing keys chỉ vì đã dùng topic exchange.
- Các giao thức như MQTT/STOMP có semantics topic authorization khác với Java AMQP 0-9-1; chọn cơ chế theo protocol thực tế.

**Không biến routing key thành quyền truy cập dữ liệu nhạy cảm duy nhất**: publisher/consumer vẫn có thể sử dụng những resource được cấp quyền khác. Cần kiểm thử toàn bộ mô hình quyền và tránh đưa bí mật vào event có subscriber rộng.

## 14. Quản lý qua RabbitMQ Management UI/API

RabbitMQ Management UI chạy trên cổng phổ biến `15672` và chỉ phục vụ quản trị/quan sát, **không phải cổng AMQP**. Quyền đăng nhập Management gắn với **user tags** và quyền thực hiện thao tác quản lý, trong khi publish/consume vẫn kiểm tra resource ACL.

Ví dụ:

| Vai trò | Management tag | Resource permissions | Quyền thực tế |
|---|---|---|---|
| Service publisher | Không cần tag | Chỉ write một exchange | Publish qua AMQP; thường không truy cập Management UI |
| Service consumer | Không cần tag | Chỉ read queue | Consume qua AMQP; thường không truy cập Management UI |
| Observer | `monitoring` | Có thể là `^$ ^$ ^$` | Quan sát metric theo khả năng tag, không tự publish/consume |
| Operator | `administrator` | Cần ACL phù hợp nếu thao tác qua giao thức | Quản trị users/vhosts/permissions; tag không tự cấp toàn quyền resources |

Nếu dùng HTTP API để cấp ACL, endpoint thường có dạng:

```text
PUT /api/permissions/{vhost}/{username}
```

Ví dụ body cho `orders_publisher`:

```json
{
  "configure": "^$",
  "write": "^orders[.]events$",
  "read": "^$"
}
```

Chỉ tài khoản quản trị được ủy quyền mới nên gọi API này; không embed admin credentials vào Spring Boot runtime. Khi vhost có ký tự đặc biệt như `/`, cần **percent-encode** trong URL (vhost `/` thành `%2F`).

**Audit thay đổi:** ghi lại user nào cấp/sửa/xóa quyền, thay đổi regex, vhost, lý do phê duyệt và thời điểm rollout. Dùng definitions import/GitOps khi có nhiều môi trường để tránh quyền thủ công trôi lệch.

## 15. Phân quyền trong Spring AMQP: vì sao RabbitAdmin thường gây 403?

Spring Boot có thể tự tạo `AmqpAdmin`/`RabbitAdmin` và khi mở connection sẽ declare các bean `Exchange`, `Queue`, `Binding`. Nếu bạn chạy application bằng **tài khoản consumer chỉ có read queue**, việc tự khai báo topology có thể tạo lỗi `403 ACCESS_REFUSED` trước khi listener thực sự đăng ký nhận message.

Ví dụ:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.created.q")
            .deadLetterExchange("orders.dead")
            .build();
}
```

Với bean trên, `RabbitAdmin` có thể phát `queue.declare` **active**, cần:

```text
configure trên orders.created.q
read      trên orders.created.q  (do có DLX)
write     trên orders.dead       (DLX)
```

Consumer chỉ có read queue **không đủ quyền**. Tăng toàn bộ quyền cho consumer chỉ để ứng dụng khởi động là cách giải quyết quá rộng. Chọn một trong hai chiến lược có chủ đích:

1. **Provision trước:** Một job/account có quyền topology khai báo exchange, queue và binding; runtime producer/consumer không auto-declare; dùng `spring.rabbitmq.dynamic=false` và quản lý custom `RabbitAdmin`/annotations thích hợp.
2. **Application sở hữu topology:** Một service có trách nhiệm khai báo và được cấp đủ configure/write/read **chỉ cho resource nó quản lý**; các service khác runtime-only.

Với nhiều phiên bản triển khai, thống nhất topology contract. `406 PRECONDITION_FAILED` khi durable/arguments không tương đương **khác** `403 ACCESS_REFUSED` thiếu quyền; tăng ACL không giải quyết xung đột thuộc tính queue.

### Khi kết nối được nhưng publish/consume vẫn thất bại

| Điểm lỗi | Biểu hiện thường gặp | Điều cần kiểm tra |
|---|---|---|
| Mở connection | `ACCESS_REFUSED` hoặc authentication failure | Username/password; user có entry quyền vhost chưa? |
| `RabbitAdmin.exchangeDeclare` | `403 ACCESS_REFUSED` trên exchange | Configure regex có match tên exchange? |
| `RabbitAdmin.queueDeclare` | `403 ACCESS_REFUSED` trên queue | Configure; nếu DLX, thêm read queue/write DLX |
| `RabbitAdmin.declareBinding` | `403 ACCESS_REFUSED` | Write queue đích và read exchange nguồn |
| `RabbitTemplate.convertAndSend` | `403 ACCESS_REFUSED` trên exchange | Write regex match exchange đang publish? |
| `@RabbitListener` đăng ký consume | `403 ACCESS_REFUSED` | Read regex match queue? Listener có bị auto-declare? |
| Publisher dùng default exchange | `403 ACCESS_REFUSED` | Có write `amq.default` không? |
| `queueDeclarePassive` | `404 NOT_FOUND` hoặc `403` | Queue tồn tại? Phiên bản passive ACL? |
| `queue.declare` khác attributes | `406 PRECONDITION_FAILED` | Durable, queue type, x-arguments có tương đương không? |

Đừng tắt toàn bộ log exception hoặc `ignoreDeclarationExceptions=true` cho queue bắt buộc để né lỗi bảo mật; điều này có thể khiến ứng dụng "chạy" nhưng message không được định tuyến/tiêu thụ như thiết kế.

## 16. Quyền khi dùng retry, DLQ, quorum queue và streams

Cơ chế resource permissions không biến mất khi dùng các loại queue khác, nhưng **resource/tính năng bổ sung** có thể phát sinh quyền cần cấp.

| Kiến trúc | Kiểm tra ACL cần chú ý |
|---|---|
| Retry bằng queue TTL + DLX | Provisioner cần khai báo retry queue, DLX, binding; client khai báo queue có DLX cần read queue và write DLX |
| Consumer reject message | Cần read queue để consume; `basic.reject/basic.nack` không đồng nghĩa được cấp quyền publish DLX |
| Publisher gửi lại vào retry exchange | Publisher phải có **write trên retry exchange** nếu trực tiếp republish |
| Quorum queue | Tài khoản provisioner cần configure khi declare queue và các quyền binding/DLX liên quan; queue type không tự cấp quyền |
| Stream qua AMQP 0-9-1 | Tài nguyên vẫn thuộc vhost, nhưng khả năng stream/retention và giao thức khác có thể thêm semantics |
| RabbitMQ Stream Client | Không sao chép mù quáng bảng lệnh AMQP 0-9-1 sang stream protocol; tham khảo riêng access control của protocol |
| Topic exchanges | Resource ACL trên tên exchange/queue, có thể thêm topic permissions trên routing key |
| Publisher confirms | Confirms chứng minh broker chấp nhận publish theo semantics, **không phải cấp quyền đọc queue** |

**Không phát hiện ACL bằng cách cứ retry vô hạn.** Một `ACCESS_REFUSED` do cấu hình sai là lỗi cần điều tra/quyền thay đổi; việc retry lặp lại thường chỉ đóng thêm channel và làm log đầy. Với retry nghiệp vụ và DLQ, bảo đảm message không bị mất/nhân bản khi xử lý lỗi bằng ACK, publisher confirms, idempotency và các giới hạn retry thích hợp.

## 17. Vấn đề đổi quyền trên connection đang mở

RabbitMQ có thể cache kết quả kiểm tra quyền theo **connection hoặc channel**. Vì vậy sau khi chạy:

```bash
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'
```

ứng dụng có thể chưa quan sát ngay quyền mới nếu đang sử dụng kết nối cũ. Khi chẩn đoán, xác nhận ACL bằng `list_user_permissions`, sau đó **reconnect ứng dụng có kiểm soát** để thử trên connection mới.

### Thu hồi quyền và phản ứng sự cố

Nếu nghi ngờ credentials bị lộ:

1. Xác định user/vhost/resources có thể bị truy cập, kiểm tra log hành động.
2. Thu hồi hoặc vô hiệu user bị ảnh hưởng theo quy trình; **xóa user** sẽ làm các connection của user đó bị đóng theo hướng dẫn RabbitMQ.
3. Tạo/luân chuyển thông tin xác thực, cập nhật secret tại service và rolling restart/reconnect.
4. Cấp lại **quyền tối thiểu** cho tài khoản mới; kiểm thử cả allow/deny.
5. Theo dõi kết nối lạ, publish/consume bất thường, queue purge và thay đổi topology.

**Chỉ gọi `clear_permissions` không phải lúc nào cũng cắt ngay mọi hành vi trên connection đang mở** do caching. Với sự cố bảo mật khẩn cấp, ưu tiên quy trình revoke user và đóng connections theo hướng dẫn phiên bản broker.

### TLS và tách môi trường

ACL không mã hóa password hoặc payload trên mạng. Production nên sử dụng TLS, xác minh certificate và quản lý secret; có thể tách vhost cho dev/staging/prod nhưng đừng coi vhost là ranh giới cách ly hạ tầng chống tenant độc hại. Những tenant không tin cậy lẫn nhau có thể cần **cluster riêng** để tránh ảnh hưởng tài nguyên chia sẻ.

## 18. Thực hành nâng cao: kiểm thử ACL tự động

Khi bảo mật là yêu cầu quan trọng, thêm kiểm thử ACL vào CI thay vì chỉ chạy probe thủ công:

1. Dùng **Testcontainers RabbitMQ** hoặc broker disposable cho integration suite, cấp user/vhost từ script provisioning.
2. Dùng admin test khai báo exchange, queue, DLX, binding đúng tên; tránh để hai test tranh cùng resource.
3. Tạo publisher connection bằng `orders_publisher`, test ALLOW publish đúng exchange; dùng **channel mới** test DENY `exchange.declare` và default-exchange publish.
4. Tạo consumer connection bằng `orders_consumer`, test ALLOW `basic.consume` hoặc `basic.get`, DENY active `queue.declare` và publish.
5. Tạo provisioner connection, test ALLOW khai báo topology, DENY publish vào business exchange.
6. Test regex prefix sai bằng tên tương tự như `ordersXevents`: không được cấp nhầm write/configure.
7. Test user không có permissions trên vhost khác bị từ chối ngay khi mở connection.
8. Test update/revoke quyền; luôn tạo connection mới khi đánh giá ACL sau thay đổi.

### Assertion không nên chỉ dựa vào "thành công/không exception"

Một negative test nên kiểm tra **nguyên nhân broker thực tế**:

```java
// Pseudocode minh họa assertion với một Channel RIÊNG.
try {
    channel.exchangeDeclare("orders.events", "direct", true);
    throw new AssertionError("Publisher unexpectedly declared exchange");
} catch (java.io.IOException ex) {
    // Kiểm tra cause là ShutdownSignalException,
    // AMQP reply-code = 403 ACCESS_REFUSED.
    // Không chấp nhận mọi IOException như là bằng chứng ACL đúng.
    assertBrokerReplyCode(ex, 403);
}
```

Đoạn trên **cố ý là pseudocode**: `assertBrokerReplyCode` cần được implement bằng cách duyệt exception chain/`ShutdownSignalException` và đọc `AMQP.Channel.Close.getReplyCode()` trong dự án test. Không dùng lệnh AMQP thứ hai trên channel đã bị đóng sau lỗi 403.

Với positive test producer, nên bật publisher confirms và kiểm tra message thực sự vào queue kiểm thử; quyền publish hợp lệ không bảo đảm binding đúng. Với consumer, ACK sau khi side effect thành công và idempotent theo event ID.

## 19. Những lỗi regex và anti-pattern phổ biến

| Thiết kế sai | Tác động | Hướng sửa |
|---|---|---|
| `set_permissions user '.*' '.*' '.*'` cho tất cả services | Mọi service có thể declare/delete, publish và consume quá rộng | Cấp ba regex theo vai trò và tên resource cụ thể |
| Dùng `^orders.*` khi chỉ muốn `orders.` | Khớp cả `ordersX`/`orders_private` | Dùng `^orders[.]` và anchor tên khi cần |
| Để `configure` khác `^$` cho publisher runtime | Publisher có thể tạo/xóa resources nếu regex match | Publisher chỉ cần write business exchange |
| Consumer được `read` toàn bộ `.*` trong vhost | Có thể đọc/purge nhiều queue không thuộc phạm vi | Read đúng queue hoặc namespace sở hữu |
| Cấp `write` trên `amq.default` mà không cần | Mở đường publish trực tiếp tới nhiều queue | Dùng business exchange với regex chính xác |
| Nhầm `queue.bind` cần write exchange/read queue | Thừa/thiếu quyền, topology fail | Write queue đích + read exchange nguồn |
| Chỉ cấp `configure` cho queue có DLX | Active declare có DLX bị từ chối | Bổ sung read queue và write DLX cho provisioner |
| Tag `administrator` được coi là full ACL | App vẫn lỗi hoặc admin có quyền UI quá rộng | Quản lý resource permissions riêng với tags |
| Regex resource được coi là lọc routing key | Producer có thể phát mọi key trong exchange được cấp | Dùng topic permissions nếu cần giới hạn key |
| Chia một user chung cho dev/prod | Lộ một secret ảnh hưởng nhiều môi trường | Tài khoản/vhost/secret tách biệt; cluster riêng khi cần |
| User mới tạo mà quên `set_permissions -p ...` | Login đúng nhưng connection vào vhost bị từ chối | Cấp entry vào đúng vhost |
| Tăng ACL để chữa `406 PRECONDITION_FAILED` | Vẫn sai attributes; làm rộng quyền không cần thiết | Sửa queue declaration contract/migration |
| `clear_permissions` rồi nghĩ connection cũ bị cắt ngay | Có thể còn cached authorization | Revoke/close connection theo quy trình |
| Spring runtime auto-declare bằng consumer-only user | `403 ACCESS_REFUSED` lúc startup | Provision topology riêng, `dynamic=false` |
| Dựa vào `guest/guest` ngoài loopback | Connection bị từ chối, lộ credential mặc định | Tạo service user, secret ngẫu nhiên và TLS |

## 20. Bài tập thực hành

### Bài tập A — Sửa ACL sai

Một ứng dụng chỉ có quyền:

```text
configure = ^$
write     = ^orders[.]events$
read      = ^$
```

Ứng dụng gọi `RabbitTemplate.convertAndSend("", "orders.created.q", payload)` và nhận `ACCESS_REFUSED`. Hãy chỉ ra **exchange** nào được RabbitMQ kiểm tra. Bạn nên cấp `amq.default` hay sửa producer để publish tới `orders.events`? Giải thích ảnh hưởng bảo mật của hai lựa chọn.

### Bài tập B — Topology với dead-letter exchange

Provisioner cần khai báo `payments.events`, `payments.pending.q` có DLX `payments.dead`, `payments.failed.dlq` và hai binding. Hãy lập ba regex configure/write/read đủ dùng mà **không** cho phép publish vào `payments.events`. Sau đó giải thích vì sao quyền `configure` trên queue chưa đủ.

### Bài tập C — Topic permission khác binding

Producer được write trên topic exchange `orders.topic` nhưng chỉ được phát các key `orders.created.v1` và `orders.cancelled.v1`. Hãy viết **topic permission regex** khớp đúng hai key, đồng thời giữ resource permission trên tên `orders.topic`. Thử thêm `orders.refunded.v1` và giải thích kết quả.

### Bài tập D — Kiểm chứng 403/404/406

Trên broker test, tạo ba kịch bản: (1) user thiếu `configure` khi `queue.declare`, (2) `queue.declare(passive)` tới queue không tồn tại, (3) active redeclare queue hiện hữu với `durable` khác. Ghi lại reply code, reply text và channel lifecycle. Vì sao chỉ báo "RabbitMQ error" không đủ cho vận hành?

### Bài tập E — Read có đồng nghĩa an toàn để purge?

Giả sử tài khoản Audit có quyền read trên `audit.events.q` để ghi dữ liệu vào kho kiểm toán. Từ bảng AMQP, quyền này còn cho phép lệnh nào có thể xóa backlog? Hãy đề xuất kiểm soát vận hành và bảo vệ secret để giảm nguy cơ.

## 21. Câu hỏi tự kiểm tra

1. Authentication khác authorization ở đâu trong RabbitMQ?
2. User có password đúng nhưng chưa có permissions trong `orders-prod` sẽ kết nối được không?
3. Regex `^orders[.]events$` khớp `ordersXevents` không? Vì sao?
4. Vì sao `^$` được dùng để biểu diễn "không cấp quyền"?
5. `basic.publish("orders.events", ...)` kiểm tra write trên exchange hay queue?
6. `basic.consume("orders.created.q")` cần nhóm quyền nào?
7. `queue.bind("orders.created.q", "orders.events")` cần write/read trên những resource nào?
8. `exchange.bind(source, destination)` cần write trên source hay destination?
9. Vì sao `queue.purge` là điểm rủi ro của một tài khoản consumer có quyền read?
10. Khi khai báo queue có DLX, ngoài configure còn cần quyền nào trên queue/DLX?
11. Khi publish qua default exchange `""`, regex ACL phải xét tên exchange nào?
12. `@RabbitListener(queues="orders.created.q")` có nhất thiết cần quyền configure không?
13. `RabbitAdmin` tự động có thể tạo 403 cho tài khoản runtime như thế nào?
14. Từ RabbitMQ 4.3.1, passive declaration có thể thành công với read queue nhưng active declare lại bị từ chối không?
15. Resource permission regex có tự hạn chế routing key của topic exchange không?
16. User tag `administrator` có tự cấp full access mọi exchange và queue không?
17. Tại sao thay đổi permissions có thể chưa hiện hiệu lực trên connection đang mở?
18. Nên xử lý `403 ACCESS_REFUSED` bằng retry vô hạn hay điều tra ACL?
19. Hai queue cùng tên trong hai vhost có cùng một quyền truy cập không?
20. Khi cần xử lý sự cố lộ secret nghiêm trọng, tại sao có thể phải xóa user/đóng connection chứ không chỉ clear permissions?

**Gợi ý đáp án:** (1) nhận diện user so với quyết định thao tác được phép; (2) không; (3) không, vì `[.]` chỉ dấu chấm; (4) không khớp tên resource thông thường; (5) exchange; (6) read queue; (7) write queue đích + read exchange nguồn; (8) write exchange đích và read exchange nguồn; (9) queue.purge cũng cần read; (10) read queue, write DLX; (11) `amq.default`; (12) không nếu queue đã tồn tại và không active declare; (13) auto-declare queue/exchange/binding thiếu quyền; (14) có; (15) không, cần topic permissions; (16) không; (17) authz cache; (18) điều tra ACL; (19) không; (20) permission cache và connection đang mở cần thu hồi an toàn.

## 22. Ghi nhớ

- RabbitMQ kiểm soát tài nguyên theo **user + vhost + ba regex `configure/write/read`**. Quyền này so với **tên resource**, không tự so routing key.
- **Producer** thường cần write trên exchange; **consumer** cần read trên queue; **provisioner** cần configure cùng các quyền phụ thuộc cho bindings, DLX và alternate exchange.
- **`queue.bind` cần write queue đích + read exchange nguồn**. Bảng lệnh AMQP là cơ sở thiết kế quyền, không suy luận từ tên "read/write" theo trực giác.
- Dùng `^$` để không cấp quyền, `^...$` để match đúng tên, `[.]` để khớp dấu chấm, và tránh `.*` ngoài phạm vi thực sự cần.
- Default exchange được kiểm tra bằng tên **`amq.default`**; cấp write lên đó có thể mở rộng quyền gửi tới queue hơn dự kiến.
- **`queue.purge` sử dụng quyền read queue**: phân quyền read không giống vai trò chỉ đọc dữ liệu vô hại.
- Spring Boot runtime nên tách khỏi quá trình khai báo topology nếu dùng least-privilege producer/consumer; `spring.rabbitmq.dynamic=false` chỉ tắt admin mặc định, không vô hiệu custom `RabbitAdmin`.
- Kiểm tra cả **ALLOW và DENY** bằng broker thử nghiệm, đọc nguyên nhân AMQP 403/404/406, dùng connection mới sau thay đổi quyền; không retry vô hạn một lỗi ACL.
- ACL là một lớp của bảo mật: kết hợp **TLS, bí mật an toàn, vhost isolation phù hợp, user rotation, hạn chế Management API, giám sát và cảnh báo**.

## Tài liệu tham khảo

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): bảng quyền AMQP 0-9-1, regex configure/write/read, DLX/AE, passive declarations, topic authorization và thu hồi quyền.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): phân quyền theo vhost, tách biệt tài nguyên logic và cách tạo vhost.
- [RabbitMQ — rabbitmqctl Command Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): cú pháp `set_permissions`, `clear_permissions`, `set_topic_permissions`, `list_permissions`.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI/API, user tags, quyền quản trị và điều kiện truy cập.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): xác thực broker, bảo vệ connection và client certificate.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, dead-letter routing, policy và kiểm tra quyền khi khai báo queue.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): độ tin cậy publish/consume độc lập với ACL.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, exchange/queue/binding và quyền khai báo.
- [Spring AMQP — Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` và listener containers.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ connection properties, listener và auto-configuration.
