# Tách authentication, authorization và quyền truy cập quản trị trong RabbitMQ

## 1. Bối cảnh và mục tiêu

Bài học thuộc chương **Bảo mật** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing qua Java hoặc Spring AMQP; triển khai publisher confirm, consumer ack, retry, dead-letter, quorum queue, giới hạn tải và vận hành cụm. Các cơ chế tin cậy chỉ có ích nếu broker **xác định đúng danh tính** và **chỉ cho phép đúng hành động**.

Một số sai lầm điển hình:

- Tài khoản của publisher có quyền tạo và xóa tất cả queue, dù chỉ cần gửi `orders.created`.
- Consumer thanh toán có thể đọc DLQ hoặc queue chứa dữ liệu của dịch vụ khác.
- Tài khoản xem thống kê được gắn `administrator`, có thể thay đổi users/vhosts/permissions.
- Lỗi `ACCESS_REFUSED` khiến developer cấp `".*"` cho cả ba quyền mà không xác định operation bị từ chối.
- Client sử dụng `guest/guest` qua mạng hoặc chứa mật khẩu cứng trong `application.yml`.
- Nhân viên vào được Management UI rồi hiểu rằng mình được phép consume/publish mọi message.

### 1.1. Ba câu hỏi khác nhau

1. **Authentication (authn, xác thực):** *Ai đang kết nối?* RabbitMQ kiểm tra mật khẩu, access token hoặc chứng chỉ client và ánh xạ thành một danh tính.
2. **Authorization (authz, phân quyền):** *Danh tính đã xác thực được phép làm gì?* RabbitMQ kiểm tra virtual host, resource permissions `configure/write/read` và topic permissions nếu có.
3. **Quyền truy cập quản trị (management access):** *Danh tính có được vào UI/HTTP API và quản trị gì?* RabbitMQ dùng tags hoặc scopes như `management`, `policymaker`, `monitoring`, `administrator`.

**Một user có quyền AMQP không nhất thiết có quyền Management UI; một user có management tag cao không tự có quyền AMQP trên mọi queue/exchange.**

Sau bài học, bạn có thể:

- Mô tả luồng xác thực, chọn vhost, cấp quyền theo operation và giới hạn quản trị.
- Thiết kế danh tính riêng cho publisher, consumer, topology provisioner, monitoring và admin theo least privilege.
- Sử dụng `rabbitmqctl` cấp quyền, đọc regex, kiểm tra topic permissions và tìm lỗi thiếu quyền.
- Cấu hình Spring Boot runtime không tự động cấp quyền tạo topology.
- Phân biệt TLS bảo vệ đường truyền với xác thực bằng client certificate và cơ chế `EXTERNAL`.
- Giải thích khi nào dùng internal backend, LDAP, HTTP backend hoặc OAuth 2.0/JWT.
- Thiết lập bài kiểm thử positive/negative, quy trình rotate/revoke credentials và quan sát sự cố.

> **Phạm vi:** Chủ yếu là RabbitMQ AMQP 0-9-1 và Management Plugin trên RabbitMQ 4.x. Một số quy tắc thay đổi theo phiên bản; kiểm tra tài liệu đúng release trước khi triển khai.

## 2. Ba tầng kiểm tra và một tầng nghiệp vụ

```mermaid
flowchart TD
    A["Ứng dụng / người vận hành"] --> N["Network và TLS listener"]
    N --> B{"Authentication hợp lệ?"}
    B -- Không --> X["Từ chối đăng nhập"]
    B -- Có --> C{"Có quyền vào vhost?"}
    C -- Không --> Y["Từ chối mở vhost"]
    C -- Có --> D{"Loại kết nối?"}
    D -- "AMQP / STOMP / MQTT" --> E{"Resource và topic permissions?"}
    E -- Không --> F["ACCESS_REFUSED / operation bị chặn"]
    E -- Có --> G["Thao tác messaging được thực hiện"]
    D -- "Management UI / HTTP API" --> H{"Tag / scope phù hợp?"}
    H -- Không --> I["Không được dùng chức năng quản trị"]
    H -- Có --> J["Giới hạn bởi tag và quyền vhost/resource"]
    G --> K["Ứng dụng vẫn phải kiểm tra quyền nghiệp vụ trên payload"]
```

| Tầng | Dữ liệu được đánh giá | Ví dụ |
| --- | --- | --- |
| Network/TLS | Client có tới được listener và chứng chỉ server có hợp lệ không? | Service chỉ được đi cổng AMQPS 5671 |
| Authentication | Username/password, JWT token, chứng chỉ client | `svc_order_pub` có danh tính hợp lệ |
| Vhost authorization | Permission entry trong namespace | `svc_order_pub` vào `/shop`, không vào `/finance` |
| Resource authorization | Regex `configure/write/read` cho operation | Publish `shop.events` được; consume `finance.payments` bị chặn |
| Topic authorization | Regex routing key của topic exchange khi được cấu hình | `orders.created` được; `payments.refunded` bị chặn |
| Management authorization | Tags/scopes qua UI/API | `ops_monitor` xem metrics nhưng không quản trị users |
| Business authorization | Quyền với dữ liệu người dùng, tenant, đơn hàng | Không cho phép user A giả mạo payment của user B |

RabbitMQ **không tự biết** `tenantId` trong JSON message có thuộc về người dùng gửi hay không. Broker kiểm soát danh tính và resource/topic; kiểm tra nội dung nghiệp vụ vẫn thuộc ứng dụng.

## 3. Authentication: chứng minh danh tính

### 3.1. User khác quyền

Một user được tạo trong RabbitMQ internal database **chưa chắc kết nối được**. User mới cần permission entry trên vhost dự định kết nối. Khi client mở connection, broker kiểm tra danh tính rồi vhost, sau đó mỗi operation có thể cần kiểm tra quyền tiếp.

```text
User: svc_order_pub
Credential: hợp lệ
Vhost: /shop
configure: ^$
write:     ^shop\.events$
read:      ^$

=> Login: thành công
=> Mở /shop: thành công
=> basic.publish đến shop.events: được phép
=> basic.consume shop.orders.work: bị từ chối
=> Management UI: không vào vì không có tag
```

Không dùng một tài khoản chung kiểu `backend` cho tất cả các service: khó audit, không rotate độc lập được và khi lộ credential rủi ro lan rộng.

### 3.2. Các cơ chế xác thực

| Cơ chế | Phương án thực tế | Điều cần lưu ý |
| --- | --- | --- |
| Internal user/password | Account riêng cho mỗi workload | TLS, secret manager, rotation và vhost permissions |
| LDAP | User/group trong directory doanh nghiệp | External dependency, caching, mapping quyền |
| HTTP authentication backend | Tích hợp một dịch vụ IAM theo API | Latency, timeout, fail-closed và logs |
| OAuth 2.0/JWT | Token từ IdP/OIDC, claims/scopes | Signature, issuer, audience, expiry, scopes |
| x.509 client certificate + `EXTERNAL` | Client có certificate/key, broker ánh xạ identity | Plugin, mTLS, CA, renewal/revocation và mapping |

**TLS khác với authn:** Kết nối TLS có thể **vẫn dùng username/password**. Muốn xác thực bằng chứng chỉ, phải cấu hình cơ chế `EXTERNAL` và plugin ánh xạ danh tính phù hợp.

### 3.3. SASL PLAIN và bảo vệ credential

Cơ chế `PLAIN` của AMQP 0-9-1 **không tự mã hóa mật khẩu**; cần TLS để bảo vệ dữ liệu xác thực trên đường truyền. Với service runtime, nên:

- Dùng AMQPS/TLS, kiểm tra CA và hostname.
- Không lưu passwords trong Git, image, log hoặc stack trace.
- Cấp secrets bằng secret manager/runtime environment được bảo vệ.
- Tách danh tính publish/consume khỏi danh tính quản trị và CI.
- Có quy trình rotate/revoke mà không làm mất message đang xử lý.

### 3.4. Tài khoản `guest` chỉ dành cho môi trường mặc định

Một RabbitMQ node trống có thể tạo vhost `/` và user `guest` với password mặc định `guest`. Theo cơ chế bảo vệ mặc định, tài khoản này **chỉ được kết nối từ loopback/localhost**.

**Không khắc phục lỗi “guest can only connect via localhost” bằng `loopback_users = none` trong production.** Hãy tạo account riêng với password do hệ thống cấp phát. Với boot-time definitions import, đừng mặc định user guest/vhost mặc định luôn được tạo.

## 4. Authorization theo vhost

`/shop`, `/finance` và `/analytics` là các namespace khác nhau. Hai queue cùng tên ở hai vhost **không phải cùng resource**.

```text
RabbitMQ Cluster
  +-- vhost /shop
  |      shop.events
  |      shop.orders.work
  +-- vhost /finance
  |      finance.events
  |      finance.payments.work
  +-- vhost /analytics
         analytics.audit.stream
```

Phân quyền theo vhost là một ranh giới logic hữu ích, nhưng **không** tách vật lý CPU, memory, disk hoặc network giữa các tenant cùng cluster. Nếu cần cách ly cao hơn về bảo mật/tải, cân nhắc cluster riêng kết hợp network controls.

Một user cần permission entry trên vhost để kết nối, sau đó broker còn kiểm tra quyền trên tài nguyên cụ thể. Không suy từ “có quyền vhost” ra “đọc được mọi queue”.

## 5. `configure`, `write` và `read` trên tài nguyên

### 5.1. Bộ ba regex

`rabbitmqctl set_permissions` nhận tham số theo thứ tự:

```text
rabbitmqctl set_permissions -p VHOST USER CONFIGURE_REGEX WRITE_REGEX READ_REGEX
```

- **`configure`:** khai báo, xóa và một số thao tác điều chỉnh exchange/queue.
- **`write`:** publish vào exchange hoặc một số thao tác binding trên destination.
- **`read`:** consume/get/purge queue và một số thao tác binding trên source.

Đây là **regular expressions khớp tên resource**, không phải tên API/method, payload JSON hay danh sách routing keys.

| Regex | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `^$` | Không khớp tên queue/exchange thông thường | Cách phổ biến biểu đạt không cấp quyền resource |
| `.*` | Khớp gần như mọi tên | Quá rộng, rất dễ bị lạm dụng |
| `^shop\.events$` | Chỉ exchange có tên `shop.events` | Tốt cho publisher chỉ gửi một exchange |
| `^shop\.orders\..*$` | Tất cả resource bắt đầu `shop.orders.` | Cần rà soát nếu namespace chứa DLQ/admin resources |
| `^shop.events$` | Dấu `.` không escape là ký tự bất kỳ | Không chặt như mong muốn |

**Ưu tiên regex có anchor `^...$` và escape dấu chấm `\.`.** Không cấp `.*` cho mọi tài khoản chỉ vì một lỗi startup.

### 5.2. AMQP 0-9-1 operation cần quyền gì?

| Operation | `configure` | `write` | `read` |
| --- | --- | --- | --- |
| `exchange.declare` / `exchange.delete` | Exchange | — | — |
| `queue.declare` / `queue.delete` | Queue | — | — |
| `basic.publish` | — | Exchange đích | — |
| `basic.consume` / `basic.get` | — | — | Queue |
| `queue.purge` | — | — | Queue |
| `queue.bind` / `queue.unbind` | — | Destination queue | Source exchange |
| `exchange.bind` / `exchange.unbind` | — | Destination exchange | Source exchange |
| Declare queue với DLX argument | Queue | DLX exchange | Queue |
| Declare exchange với Alternate Exchange | Exchange | Alternate exchange | Exchange theo ngữ nghĩa AE |

Bảng theo kiểm tra quyền của RabbitMQ AMQP 0-9-1. Nó giải thích vì sao một service đọc queue đủ tốt nhưng **không có quyền tạo binding hoặc tự khai báo queue**. Đừng giải quyết bằng cách nâng toàn bộ `configure` cho consumer runtime nếu topology có thể provision trước.

### 5.3. Passive declaration và sự khác biệt phiên bản

`queue.declare(passive=true)` chỉ kiểm tra sự tồn tại, không tạo mới. Từ **RabbitMQ 4.3.1**, passive declarations yêu cầu ít nhất **một** quyền `configure`, `write` hoặc `read` trên resource; trong khi active declaration vẫn yêu cầu `configure`.

- Đừng coi passive declare thành công là bằng chứng có quyền tạo/delete queue.
- Kiểm tra broker version trong integration test.
- Nếu framework kiểm tra queue tồn tại bằng passive declaration, runtime consumer có `read` thường đáp ứng yêu cầu của release mới.
- Trên release cũ, kiểm tra semantics trong tài liệu đúng version thay vì tự suy.

### 5.4. Default exchange

Default exchange có tên AMQP là chuỗi rỗng `""`. Trong permission check, RabbitMQ dùng tên `amq.default` để biểu diễn default exchange.

Publisher có `write` chỉ trên `shop.events` **không tự có** quyền publish `basicPublish("", "shop.orders.work", ...)`. Điều này giúp ngăn bypass đường routing chủ định nếu không có nhu cầu publish trực tiếp bằng tên queue.

## 6. Topic authorization: kiểm soát cả routing key

Giả sử topic exchange `shop.events` nhận `orders.created`, `orders.cancelled`, `payments.authorized`. Quyền `write` trên exchange là điều kiện để publish, nhưng chưa đủ nếu muốn cấm service đơn hàng giả mạo sự kiện payment.

RabbitMQ có topic permissions như một lớp bổ sung:

```bash
# Topic permissions dùng regular expression, không phải binding wildcard.
rabbitmqctl set_topic_permissions \
  -p /shop \
  svc_order_pub \
  shop.events \
  '^orders\..*$' \
  '^$'

rabbitmqctl list_topic_permissions -p /shop
```

| Đối tượng | Cú pháp | Ý nghĩa |
| --- | --- | --- |
| Binding trên topic exchange | `orders.*` | Một từ phía sau `orders.` |
| Binding trên topic exchange | `orders.#` | Zero hoặc nhiều từ sau `orders.` |
| Topic permission | `^orders\..*$` | Regex cho routing key bắt đầu `orders.` |
| Resource permission | `^shop\.events$` | Regex cho **tên exchange** |

Topic authorization với internal backend là một lớp **tùy chọn**; nếu chưa cấu hình topic permissions thì không được mặc định là đã khóa các routing keys. Với AMQP 0-9-1, consumer đọc queue theo `read`; topic permissions không thay thế queue permissions. Kiểm tra binding routing keys tới topic exchange cũng có thể áp dụng topic authorization theo backend.

## 7. Management tags khác resource permissions

Management Plugin cung cấp web UI và HTTP API, thông thường cổng HTTP `15672` hoặc HTTPS khi cấu hình. User phải xác thực thành công **và** có tag/scope cho chức năng quản trị.

| Tag | Khả năng quản trị cơ bản | Hạn chế quan trọng |
| --- | --- | --- |
| **Không có tag** | Không có quyền truy cập Management UI/API theo user tag thông thường | Vẫn có thể publish/consume nếu được cấp AMQP permissions |
| `management` | Xem objects/thống kê trong vhosts được phép; quản lý connection/channel của mình | Không mặc nhiên có quyền quản trị users/policies |
| `policymaker` | Thêm khả năng tạo/sửa/xóa policies và runtime parameters trong vhosts được phép | Không tự có quyền cluster-wide monitoring hoặc user admin |
| `monitoring` | Thêm khả năng quan sát node/cluster metrics, thông tin kết nối và vhosts | Không tự có quyền publish/consume/delete queue |
| `administrator` | Kết hợp policymaker và monitoring, quản lý users, vhosts, permissions, connections | **Không tự có toàn quyền AMQP trên mọi resource** |

`policymaker` và `monitoring` là hai nhánh khả năng riêng mở rộng từ `management`, không phải lúc nào cũng bao hàm lẫn nhau; `administrator` bao gồm cả hai.

**Cảnh báo:** Dù `administrator` không tự cấp `write/read/configure`, user admin vẫn **có thể quản lý permissions**, nên mức đặc quyền rất cao. Không sử dụng administrator credentials làm credential của một Spring Boot service.

### 7.1. Monitoring-only không cần quyền consume

```text
User: ops_monitor
Tag: monitoring
Vhost /shop:
  configure = ^$
  write     = ^$
  read      = ^$

=> Có thể truy cập các tính năng theo dõi của management plugin.
=> Không có quyền consume, publish hoặc declare queue ở vhost /shop.
```

Management visibility và AMQP resource privileges phải được kiểm tra độc lập trên chính phiên bản broker/plugin. Tài khoản giám sát dùng Prometheus có thể có cách triển khai khác, nhưng nguyên lý least privilege không đổi.

## 8. Mô hình năm tài khoản tách trách nhiệm

### 8.1. Topology minh họa

```text
                   svc_order_pub
                        |
                write: shop.events
                        |
             Topic Exchange shop.events
                        |
                 orders.created binding
                        |
                 Quorum queue shop.orders.work
                        |
                  read: svc_order_cons

svc_shop_topology -> declare/bind (quyền resource giới hạn)
ops_monitor       -> Management UI monitoring
ops_platform_admin-> Management UI administrator
```

| Identity | Nhiệm vụ | Quyền AMQP | Management tag |
| --- | --- | --- | --- |
| `svc_order_pub` | Gửi event đơn hàng | `write` `shop.events`; không `configure/read` | Không có |
| `svc_order_cons` | Xử lý queue đơn hàng | `read` `shop.orders.work`; không `configure/write` | Không có |
| `svc_shop_topology` | Provision exchange/queue/bindings/DLX | `configure/write/read` chỉ trên objects cần thiết | Không có nếu chạy CLI; hoặc cấp mức cần cho API |
| `ops_monitor` | Xem monitoring | `^$` cả ba quyền | `monitoring` |
| `ops_platform_admin` | Quản trị users/vhosts/policies | Có thể giới hạn AMQP permissions riêng | `administrator` |

**Không có built-in RabbitMQ role “publisher/consumer” với quyền có sẵn**. Đây là vai trò trong thiết kế ứng dụng, hiện thực bằng identity, regex và tags.

### 8.2. Phân chia provisioning và runtime

```mermaid
flowchart LR
    CI["IaC / Provisioning Job"] -->|"identity có configure + bind permissions"| B["Broker topology"]
    B --> Q["shop.orders.work"]
    P["Order Publisher"] -->|"write shop.events"| B
    C["Order Consumer"] -->|"read"| Q
    MON["Ops Monitor"] -->|"monitoring tag"| UI["Management UI"]
    ADM["Platform Admin"] -->|"administrator tag"| UI
```

Tạo topology bằng một job có đặc quyền cần thiết trước khi chạy service runtime. Runtime publisher/consumer không giữ credential elevated nhiều tháng. Với DLX, `queue.declare` có thể cần thêm quyền trên exchange dead-letter; với bindings, `queue.bind` cần `write` trên destination queue và `read` trên source exchange.

## 9. RabbitMQ CLI: thiết lập quyền tối thiểu

**Các lệnh dưới đây là hướng dẫn thao tác trong broker LAB riêng**, không chạy trên production khi chưa có change approval và backup phù hợp. Password nhập bằng prompt hoặc secret workflow; không commit mật khẩu vào repository/terminal history.

### 9.1. Tạo virtual host và danh tính

```bash
rabbitmqctl add_vhost /shop

# Bỏ tham số password khi sử dụng CLI tương tác hỗ trợ password prompt.
rabbitmqctl add_user svc_order_pub
rabbitmqctl add_user svc_order_cons
rabbitmqctl add_user svc_shop_topology
rabbitmqctl add_user ops_monitor
rabbitmqctl add_user ops_platform_admin
```

Trong automation không có terminal, dùng workflow secret/definitions provisioning an toàn thay vì hardcode passwords trong shell arguments.

### 9.2. Cấp resource permissions

```bash
# Thứ tự: configure, write, read.
rabbitmqctl set_permissions -p /shop svc_order_pub \
  '^$' '^shop\.events$' '^$'

rabbitmqctl set_permissions -p /shop svc_order_cons \
  '^$' '^$' '^shop\.orders\.work$'

# Provisioner được phép thao tác đúng các object trong whitelist.
rabbitmqctl set_permissions -p /shop svc_shop_topology \
  '^shop\.(events|orders\.work|orders\.dlx|orders\.dlq)$' \
  '^shop\.(events|orders\.work|orders\.dlx|orders\.dlq)$' \
  '^shop\.(events|orders\.work|orders\.dlx|orders\.dlq)$'

# Monitor không có resource access nhưng có permission entry tại vhost.
rabbitmqctl set_permissions -p /shop ops_monitor \
  '^$' '^$' '^$'

# Admin có management tag riêng, AMQP vẫn có thể bị giới hạn.
rabbitmqctl set_permissions -p /shop ops_platform_admin \
  '^$' '^$' '^$'
```

Bộ regex provisioner rộng hơn publisher/consumer vì cần declare và bind một nhóm resource **đã biết tên**. Trong hệ thống thật nên review resource names, DLX, AE và policies; tách job provisioning thành nhiều mức quyền nếu có thể.

### 9.3. Gắn management tags

```bash
# Không có tag cho runtime users.
rabbitmqctl set_user_tags svc_order_pub
rabbitmqctl set_user_tags svc_order_cons
rabbitmqctl set_user_tags svc_shop_topology

rabbitmqctl set_user_tags ops_monitor monitoring
rabbitmqctl set_user_tags ops_platform_admin administrator
```

`set_user_tags` **thay thế** danh sách tags hiện tại của user, không chỉ thêm một tag. Kiểm tra metadata hiện tại trước khi thay đổi account đang phục vụ production.

### 9.4. Read-only verification

```bash
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p /shop
rabbitmqctl list_user_permissions svc_order_pub
rabbitmqctl list_user_permissions svc_order_cons
rabbitmqctl list_topic_permissions -p /shop
```

CLI trả về không có lỗi chưa chứng minh phân quyền an toàn. Cần thử thao tác dương/âm thực tế, ví dụ publisher publish được nhưng consume bị chặn, consumer consume được nhưng declare queue bị chặn.

## 10. Spring Boot: tài khoản runtime không tự declare topology

### 10.1. `application.yml` mẫu

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    virtual-host: /shop
    ssl:
      enabled: true

    # Cấp username/password từ các environment properties
    # SPRING_RABBITMQ_USERNAME và SPRING_RABBITMQ_PASSWORD.
    # Không commit mật khẩu thật vào file cấu hình.

    # Tránh Boot tự tạo AmqpAdmin nếu topology đã được provision.
    dynamic: false

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Theo Spring Boot, `spring.rabbitmq.dynamic=false` yêu cầu Boot **không tự tạo `AmqpAdmin` bean**. Nếu code tự khai báo `RabbitAdmin`/gọi `queueDeclare` thủ công, property này không tự ngăn đường khai báo đó. Cần audit application code và phân biệt trách nhiệm của provisioning job với runtime service.

### 10.2. Publisher chỉ write exchange

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String body) {
        template.convertAndSend("shop.events", "orders.created", body);
    }
}
```

Mã publish không yêu cầu `configure` nếu exchange đã tồn tại và tài khoản có `write` đúng exchange. Nếu topic permissions được bật, routing key cũng phải được phép. Nếu exchange tồn tại nhưng không có binding, message có thể bị trả về theo mandatory/returns — đây là lỗi routing, **không phải authz**.

### 10.3. Consumer chỉ read queue đã provision

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = "shop.orders.work")
    public void handle(String eventJson) {
        // Validate, commit DB/idempotency rồi để container ack.
    }
}
```

`@RabbitListener(queues="...")` chỉ tham chiếu tên queue. Ngược lại, `@RabbitListener(bindings=...)` hoặc Bean `Queue`/`Binding` cùng `RabbitAdmin` có thể kích hoạt declare/bind, đòi thêm permissions.

Nếu consumer có `read` mà vẫn bị `ACCESS_REFUSED` lúc startup, kiểm tra **operation chính xác**: có thể framework đang declare resources hoặc bind, không phải `basic.consume` bị từ chối. Không nâng `configure=.*` trước khi biết nguyên nhân.

## 11. Backend xác thực ngoài: LDAP, OAuth 2.0 và x.509

### 11.1. Authentication backend và authorization backend có thể độc lập

RabbitMQ hỗ trợ các backend thay thế hoặc bổ sung internal user database:

- **Internal:** username/password và permissions do RabbitMQ quản lý.
- **LDAP:** kiểm tra danh tính và/hoặc authorization qua directory theo plugin configuration.
- **HTTP auth backend:** gọi một dịch vụ quyết định danh tính/quyền theo protocol plugin.
- **OAuth 2.0:** xác thực access token JWT và áp dụng scopes tới vhost/resource/topics.
- **x.509/EXTERNAL:** xác thực danh tính bằng certificate TLS khi đã bật plugin và ánh xạ user.

Các backend có thể cung cấp authn, authz hoặc cả hai. Khi dùng backend bên ngoài, lệnh `rabbitmqctl set_permissions` trên internal database **có thể không phải nguồn sự thật** của mọi user/token; cần kiểm tra backend đang hoạt động và mapping tương ứng.

### 11.2. OAuth 2.0/JWT không phải chỉ “bật một checkbox”

Ví dụ mô tả một phần cấu hình RabbitMQ:

```ini
# Cấu hình minh họa, cần plugin rabbitmq_auth_backend_oauth2.
auth_backends.1 = oauth2

# Resource server và issuer phải khớp cấu hình IdP thực tế.
auth_oauth2.resource_server_id = rabbitmq
auth_oauth2.issuer = https://idp.example.internal/realms/messaging
```

Các lớp kiểm tra cần có:

| Thành phần | Vì sao quan trọng |
| --- | --- |
| Chữ ký JWT và tập khóa xác minh | Chặn token giả mạo |
| `iss`/issuer | Token phải được phát bởi IdP đã tin cậy |
| `aud`/audience | Token thực sự dành cho RabbitMQ resource server |
| `exp` và thời gian hiệu lực | Không cho token hết hạn dùng vô thời hạn |
| Scope/role mapping | Giới hạn `read/write/configure`, vhost, topic và tags |
| Token revocation/rotation | Hạn chế thời gian credential bị lộ còn có tác dụng |
| TLS tới IdP/JWKS | Chặn can thiệp đường truyền và key metadata |

**Không vô hiệu hóa audience validation** bằng `auth_oauth2.verify_aud=false` chỉ để vượt qua lỗi token audience; phải sửa token hoặc cấu hình resource server cho đúng.

### 11.3. OAuth 2.0 trên AMQP và Management UI là hai mặt cấu hình

Một service dùng JWT để kết nối AMQP **không tự động** được phép đăng nhập Management UI. UI cần flow đăng nhập OAuth/OIDC riêng theo tài liệu plugin, ví dụ Authorization Code Flow + PKCE, và token cần scopes/tag phù hợp.

Không dùng access token của một user được cấp quyền quản trị để chạy background consumer. Tách client credentials cho máy và interactive user auth cho người vận hành, có khả năng audit/thu hồi riêng.

### 11.4. TLS và xác thực bằng certificate

**TLS server authentication** cho client biết đang nói chuyện với đúng broker; **mTLS** thêm xác thực certificate của client. Để dùng certificate làm **RabbitMQ identity**, cần plugin `rabbitmq_auth_mechanism_ssl` và SASL `EXTERNAL`.

Ví dụ thiết lập phía broker (để hiểu ý nghĩa; không đặt private key vào repository):

```ini
# Cấu hình listener AMQPS.
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/ca.pem
ssl_options.certfile = /etc/rabbitmq/server.pem
ssl_options.keyfile = /etc/rabbitmq/server.key

# Bắt buộc chứng chỉ client được CA tin cậy.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Chỉ dùng nếu rabbitmq_auth_mechanism_ssl plugin đã enable.
auth_mechanisms.1 = EXTERNAL
ssl_cert_login_from = common_name
```

Nếu `ssl_cert_login_from=common_name`, broker lấy CN từ certificate làm danh tính theo quy tắc plugin. Production nên cân nhắc mapping qua Subject DN/SAN và PKI naming policy; không mặc định CN luôn duy nhất, đáng tin giữa mọi certificate issuers.

**mTLS không cấp quyền vhost, queue, exchange hay management tag.** User được ánh xạ từ cert vẫn phải được kiểm tra authz.

### 11.5. Chọn backend nào?

| Tình huống | Hướng tiếp cận | Cần kiểm tra |
| --- | --- | --- |
| 3 microservices nội bộ, secrets quản lý tốt | Internal users riêng + TLS | Rotation, vhost resource regex |
| Doanh nghiệp có LDAP/AD và policy nhất quán | LDAP backend | Group mapping, latency, cache, outage |
| IAM/OIDC tập trung nhiều workload | OAuth 2.0/JWT | Scopes, claims, signature, issuer/audience, UI flow |
| Service mesh/PKI hỗ trợ mTLS | x.509 + EXTERNAL | Certificate mapping, CA, expiry, revocation |
| Policy nội bộ rất đặc thù | HTTP auth backend | Fail-closed, rate limiting, audit và availability |

Không thay đổi backend trên tất cả node mà không kiểm tra behavior với đúng user/credential. Trong cluster, các node cần nhất quán về plugin/configuration và cách lấy quyền.

## 12. Bảo vệ Management API và kênh kết nối

### 12.1. Các listener thường gặp

| Cổng (thường gặp) | Giao thức | Mục đích |
| --- | --- | --- |
| `5672` | AMQP 0-9-1 không TLS theo mặc định | Dev/lab hoặc mạng được kiểm soát |
| `5671` | AMQP qua TLS (nếu cấu hình) | Java/Spring AMQP production |
| `15672` | HTTP Management UI/API (plugin enabled) | Quản trị/quan sát |
| `15671` | HTTPS Management UI/API (nếu cấu hình) | Quản trị qua TLS |

Cổng là **quy ước phổ biến**, không bắt buộc ở mọi cluster. AMQP client không dùng cổng management, và trình duyệt không gửi HTTP vào cổng AMQP.

### 12.2. Chặn đường truy cập không cần thiết

- Chỉ namespace/service được phép mới có thể kết nối tới listener AMQPS.
- Management UI/API chỉ từ VPN, bastion, private network hoặc ingress quản trị được bảo vệ.
- Dùng HTTPS cho Management UI/API; chứng chỉ server hợp lệ và chính sách TLS chặt.
- Giới hạn firewall, Kubernetes NetworkPolicy và các endpoint được publish.
- Quản trị viên có IAM/SSO/MFA phù hợp và nhật ký audit thay đổi.
- Không expose trực tiếp Management API ra Internet chỉ vì đã có username/password.
- Giới hạn phạm vi của tài khoản export/import definitions: file có thể chứa password hashes và runtime parameters nhạy cảm.

**Kubernetes RBAC không tự chuyển thành RabbitMQ permissions.** Quyền truy cập Kubernetes resource `Secret` hoặc `Pod` phải bảo vệ riêng, còn quyền vhost/resource trong RabbitMQ kiểm tra theo backend của broker.

### 12.3. Quản trị bằng HTTP API có cần quyền AMQP không?

Tùy endpoint:

- User cần management tag/scope phù hợp để truy cập UI/API.
- Nếu endpoint tác động exchange/queue, resource permissions trên vhost vẫn có thể được kiểm tra.
- Tag `administrator` cho phép quản trị users/vhosts/permissions và có khả năng tự mở rộng quyền nên cần guardrail nghiêm ngặt.

Ví dụ `GET /api/overview` kiểm tra quyền HTTP monitoring, **không** kiểm tra user có được publish tới exchange:

```bash
# BASE_URL phải là HTTPS endpoint, credential từ nguồn bảo mật.
curl --fail --silent --show-error \
  --user "$RABBIT_MONITOR_USER:$RABBIT_MONITOR_PASSWORD" \
  "$BASE_URL/api/overview"
```

Đừng diễn giải lỗi HTTP `403` là lỗi queue `basic.consume`, hoặc `ACCESS_REFUSED` trên AMQP thành lỗi user không có management tag. Hai tầng đó độc lập.

## 13. Secrets, rotation và revoke quyền

### 13.1. Không lưu secret trong mã nguồn

```text
KHÔNG NÊN:
  spring.rabbitmq.password = "hardcoded-password"
  RabbitMQ URL chứa credentials được log nguyên văn
  Commit backup definitions có password_hash lên Git công khai

NÊN:
  Secret manager/Kubernetes Secret được bảo vệ theo RBAC
  Mã nguồn chỉ tham chiếu tới tên cấu hình/secret
  TLS cho kết nối, encryption at rest và quyền xem secrets tối thiểu
  Phân quyền distinct per service/tenant
```

Password hashes cũng cần bảo vệ: chúng là dữ liệu nhạy cảm có thể bị tấn công offline hoặc dùng để suy đoán cấu trúc tài khoản. Runtime parameters của Shovel/Federation hay definitions export có thể chứa URI và credential, không coi mọi bản JSON xuất ra là an toàn để chia sẻ.

### 13.2. Thay password không đồng nghĩa ngắt ngay tất cả connection

Khi rotate một internal user:

1. Lập kế hoạch thay secret và người sở hữu app.
2. Tạo credential mới; cập nhật nguồn secret đáng tin.
3. Thay password trong broker/IdP theo thứ tự rollout phù hợp.
4. Đảm bảo app mở lại connection với credential mới.
5. Nếu cần revoke credential cũ ngay, **đóng những connection đang tồn tại** theo runbook.
6. Kiểm tra app reconnect, publisher confirms, consumer redelivery, DLQ và hệ quả đối với backlog.
7. Ghi audit, xử lý trường hợp một instance vẫn dùng credential cũ.

**Đổi password không nhất thiết cắt toàn bộ connection đã authenticate trước đó.** Tương tự, sửa permissions có thể không có hiệu lực tức thời trên connection/channel do authorization cache.

### 13.3. Thu hồi user bị lộ

Nếu nghi ngờ credential bị lộ:

- Xác định user đang có quyền vhost, resource regex, topic permissions và management tags nào.
- Tạm khóa ingress ở network nếu cần để ngăn hành vi tiếp diễn.
- Xóa/thu hồi user hoặc dùng cơ chế revoke chính thức, đảm bảo connection cũ bị đóng.
- Cấp credential mới với quyền hẹp hơn; cập nhật ứng dụng và kiểm tra connect.
- Đối soát dấu hiệu publish giả, consume/purge bất thường, queue/exchange/policy bị thay đổi.
- Rotate các thông tin liên quan khác nếu chúng từng được dùng chung.
- Lưu bằng chứng/audit theo chính sách, không ghi lại plaintext secret.

Với external auth backend, thao tác thu hồi/rotate có thể phải làm ở LDAP/IdP thay vì RabbitMQ internal user database. Cần kiểm tra token lifetime/caching.

## 14. Kiểm thử bảo mật: phải test cả allow và deny

### 14.1. Ma trận kiểm thử

| ID | Identity | Operation | Kỳ vọng |
| --- | --- | --- | --- |
| AUTHN-01 | Publisher đúng password | Connect `/shop` | Thành công |
| AUTHN-02 | Publisher sai password | Connect | Xác thực thất bại |
| VHOST-01 | Publisher hợp lệ | Connect `/finance` | Bị từ chối |
| PUB-01 | Publisher | Publish `shop.events` | Được phép |
| PUB-02 | Publisher | Publish `finance.events` | Bị từ chối |
| PUB-03 | Publisher | Publish default exchange `""` | Bị từ chối nếu không có quyền `amq.default` |
| PUB-04 | Publisher | Publish `payments.refunded` khi topic permission chỉ cho `orders.*` | Bị từ chối theo topic policy |
| CON-01 | Consumer | Consume `shop.orders.work` | Được phép |
| CON-02 | Consumer | Consume `shop.orders.dlq` | Bị từ chối |
| CON-03 | Consumer | Declare hoặc delete queue | Bị từ chối |
| BIND-01 | Consumer | Queue bind vào `shop.events` | Bị từ chối |
| TOP-01 | Topology account | Declare/bind resource whitelist | Thành công |
| TOP-02 | Topology account | Declare queue ngoài whitelist | Bị từ chối |
| MGMT-01 | Runtime publisher | Login Management UI | Không được do không có tag |
| MGMT-02 | Monitor | Xem metrics | Được theo tag |
| MGMT-03 | Monitor | Publish/consume/delete queue | Bị từ chối bởi resource permissions |
| MGMT-04 | Platform admin | Quản trị user/vhost qua UI/API | Được theo tag |
| MGMT-05 | Platform admin với `read=^$` | Basic consume trên queue | Vẫn bị từ chối |
| ROT-01 | User vừa rotate password | Connect mới bằng password cũ | Bị từ chối |
| REV-01 | User đã bị revoke | New connection | Bị từ chối |

**Chỉ test “publish được” không đủ**: một account cấp `.*` vẫn pass positive test nhưng là lỗi bảo mật nghiêm trọng. Luôn có negative tests nhằm chứng minh service **không** có đặc quyền vượt nhu cầu.

### 14.2. Java Client test probe

Mã dưới tập trung vào xác thực/vhost và publish. Nó **không phải** một chương trình triển khai độc lập đầy đủ, vì cần cấu hình TLS trust store và đưa credentials vào runtime an toàn.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class RabbitPermissionProbe {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();

        factory.setHost(System.getenv("RABBITMQ_HOST"));
        factory.setPort(5671);
        factory.setVirtualHost("/shop");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Ví dụ: SSL được bật; cấu hình CA/hostname verification
        // theo policy và phiên bản Java Client đang dùng.
        factory.useSslProtocol();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            System.out.println("AUTHN_AND_VHOST_ACCESS_OK");

            channel.basicPublish(
                "shop.events",
                "orders.created",
                null,
                "{\"eventId\":\"E-101\"}".getBytes(
                    StandardCharsets.UTF_8
                )
            );
            System.out.println("PUBLISH_SUBMITTED");
        }
    }
}
```

**Giới hạn của mã:** `factory.useSslProtocol()` chỉ minh họa API kết nối TLS; production cần trust store/CA và hostname verification cấu hình rõ ràng, không chấp nhận mọi certificate. Mặt khác, `basicPublish` thường gửi command bất đồng bộ: không throw **không đồng nghĩa** broker đã route; hãy kiểm tra publisher confirms/returns riêng.

### 14.3. Không nhầm lỗi từ chối với lỗi định tuyến

Một số biểu hiện:

```text
1. Authn sai: connection bị đóng ở handshake.
2. Vhost sai/không quyền: lỗi mở vhost/connection.
3. Thiếu write exchange: ACCESS_REFUSED, AMQP operation/channel bị từ chối.
4. Exchange tồn tại nhưng không có binding phù hợp:
   => publish có thể ack nhưng mandatory=true tạo NO_ROUTE return.
5. Consumer không tồn tại hoặc ứng dụng dừng:
   => message vẫn có thể Ready ở queue dù publisher route đúng.
```

Các nhánh có nguyên nhân khác nhau. Không cấp administrator để “chữa” một lỗi `NO_ROUTE`, vì quyền quản trị không tự tạo binding đúng.

### 14.4. Vấn đề async channel close

Một lệnh AMQP như `basic.publish` có thể bị broker từ chối bất đồng bộ; channel close/error đến sau khi lời gọi Java trả về. Integration test nên:

- Dùng connection/channel riêng cho test có chủ đích gây `ACCESS_REFUSED`.
- Đăng ký shutdown listener/quan sát cause hoặc chờ AMQP RPC tiếp theo xác định channel bị đóng.
- Dùng timeout hữu hạn, không chỉ `assertThrows` quanh một phương thức publish.
- Không để lỗi channel một test phá các test khác dùng chung connection cache.

## 15. Troubleshooting phân quyền trong Java và Spring AMQP

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `PLAIN login refused` | Sai password, user không tồn tại, guest dùng remote | User/backends/credentials/server logs |
| `access to vhost refused` | Không có permission entry cho vhost đích | `list_user_permissions USER` |
| `ACCESS_REFUSED - access to exchange refused` | Thiếu `write` trên exchange hoặc topic authz | `list_permissions -p VHOST`, `list_topic_permissions` |
| `ACCESS_REFUSED - access to queue refused` | Thiếu `read`, `configure` hoặc `write` tùy operation | Xác định operation cụ thể trong log |
| Consumer có `read` nhưng start lỗi | Spring `RabbitAdmin` tự declare/bind | Xem `spring.rabbitmq.dynamic` và Bean declarations |
| Management UI không đăng nhập | Không có management tag/scope hoặc auth lỗi | `list_users`, IdP token, UI logs |
| Monitor thấy metrics nhưng không publish được | Đúng mô hình monitoring-only | Không sửa trừ khi thực sự có business need |
| Admin tag nhưng không consume được | Management tag khác AMQP resource permission | Kiểm tra `read` trên queue |
| Topic permissions không chặn message | Chưa cấu hình trên đúng topic exchange/backend | Xác nhận exchange type, regex, quyền route |
| Test publisher thấy queue không có message | Sai binding/routing; không nhất thiết authz | Mandatory returns, confirms, bindings |
| Permission vừa thay nhưng app vẫn bị từ chối | Cache/connection lâu đời hoặc deployment vẫn dùng credential cũ | Reconnect và log identity |
| Quorum queue/stream declare bị từ chối | Thiếu configure hoặc feature/type mismatch | Phân biệt authorization với PRECONDITION_FAILED |
| OAuth token bị từ chối | Sai signature, issuer, audience, expiry hoặc scopes | IdP/JWKS configuration và broker logs |
| TLS handshake thất bại | Server cert, client cert, CA, hostname, protocol mismatch | TLS logs và certificate chain |
| Password rotate rồi client vẫn chạy | Existing AMQP connections chưa đóng | Runbook close connections và recycle client |

### 15.1. Runbook khi gặp `ACCESS_REFUSED`

1. Xác nhận broker node, user, vhost và loại operation **thực tế** từ log/client, không chỉ đọc file YAML gốc.
2. Xác nhận đó là authn error, vhost denial, resource denial hay HTTP management tag error.
3. Chạy `rabbitmqctl list_user_permissions USER` và `rabbitmqctl list_permissions -p VHOST`.
4. Với topic exchange, kiểm tra `list_topic_permissions -p VHOST` và routing key.
5. Kiểm tra queue/exchange name, regex anchor, escape dấu chấm, default exchange `amq.default`.
6. Kiểm tra ứng dụng có đang tự gọi `queueDeclare`, `exchangeDeclare` hoặc `queueBind` không.
7. Cấp đúng **permission operation còn thiếu** cho đúng resource; tránh `.*` tạm thời mà quên thu hồi.
8. Nếu quyền đã thay nhưng kết nối vẫn cũ, thử reconnect có kiểm soát và đánh giá cache behavior.
9. Thử lại positive và negative tests, xem publisher confirms/returns nếu sự cố là message không đến queue.
10. Ghi lại thay đổi IAM và regression test để ngăn tái diễn.

## 16. Thực hành: dựng least-privilege từ đầu

### 16.1. Mục tiêu

Một broker test có:

- Vhost `/shop`, topic exchange `shop.events` và queue `shop.orders.work`.
- Binding `orders.created` từ exchange vào queue.
- Publisher user chỉ publish được vào exchange đã chọn.
- Consumer user chỉ consume được queue đã chọn.
- Monitor user có thể quan sát qua UI, không publish/consume/delete.
- Admin user có quyền quản trị nhưng resource permissions vẫn được kiểm soát riêng.

### 16.2. Các bước

**Bước 1:** Tạo vhost, exchange, queue và binding bằng identity provisioning được phê duyệt. Không dùng publisher/consumer để tự khai báo topology.

**Bước 2:** Tạo user names/credentials riêng theo mục 9, lưu secrets trong hệ thống quản lý. Xác nhận `list_users` và `list_permissions`.

**Bước 3:** Dùng `svc_order_pub` publish `orders.created`. Quan sát publisher confirm và không có return khi binding đúng.

**Bước 4:** Dùng cùng user thử `basic.consume` hoặc `queue.delete`; xác nhận operation bị từ chối. Đừng kết luận bằng việc client chỉ mất kết nối; đọc reason.

**Bước 5:** Dùng `svc_order_cons` đọc message, ack sau nghiệp vụ; thử publish vào exchange chính và xác nhận bị từ chối.

**Bước 6:** Thêm topic permission `^orders\..*$` cho publisher; thử routing key hợp lệ và một key `payments.authorized` bị chặn.

**Bước 7:** Gắn `monitoring` cho `ops_monitor` với resource permissions `^$`; kiểm tra UI read-only và denial khi cố publish/consume.

**Bước 8:** Thử `administrator` tag trên account tách biệt; quan sát quyền quản trị và thử AMQP queue consume khi `read=^$`.

**Bước 9:** Chạy Spring Boot publisher/consumer với credential runtime và `dynamic=false`, kiểm tra app vẫn hoạt động khi topology đã tạo sẵn.

**Bước 10:** Thay password/rotate trong môi trường test; kiểm tra connection cũ/mới, cache permission và cơ chế reconnect trước khi áp dụng production.

### 16.3. Tiêu chí đạt

- Thực hiện đúng tối thiểu **5 positive/negative operation pairs** (publish, consume, declare, vhost access, UI access).
- Chứng minh được `svc_order_pub` và `svc_order_cons` không thể tự mở rộng privilege.
- Không runtime user nào có management tag.
- User monitoring không có queue message permissions.
- Admin tag và resource permissions được xác minh là hai cơ chế độc lập.
- Các kênh lỗi authn/authz/routing/consumer ack được phân biệt rõ trong log.
- Không làm lộ password, JWT, private key hay payload nhạy cảm trong test artifacts.

## 17. Checklist trước khi vận hành production

- [ ] Mỗi service hoặc vai trò có identity và owner riêng, không dùng `guest/guest`.
- [ ] Vhosts được tách theo domain/tenant và có mô hình network isolation tương ứng.
- [ ] Publisher chỉ có `write` trên exchanges cần thiết.
- [ ] Consumer chỉ có `read` trên queues cần thiết.
- [ ] `configure` chỉ được cấp cho identity provisioning hoặc bước deployment được kiểm soát.
- [ ] Bindings, DLX và Alternate Exchange đã được tính đủ quyền trên source/destination.
- [ ] Mọi permission regex được anchor/escape, hạn chế `.*`.
- [ ] Topic permissions được dùng khi cần kiểm soát routing key và backend hỗ trợ.
- [ ] Không gắn `management`/`administrator` cho runtime accounts không cần UI.
- [ ] Monitoring-only account có management tag đúng và không có quyền message.
- [ ] `administrator` được hạn chế, có audit, xác thực mạnh và quy trình revoke.
- [ ] AMQPS/TLS và Management HTTPS hoạt động với certificate verification đúng.
- [ ] API quản trị chỉ truy cập từ mạng/vùng người vận hành được phép.
- [ ] Secrets được cấp qua hệ thống quản lý, không commit/hardcode vào mã nguồn.
- [ ] Có quy trình rotation/revoke và kiểm soát open connections, authz cache.
- [ ] Có integration test **được phép** và **bị từ chối** trên đúng phiên bản broker.
- [ ] Spring Boot service không tự declare topology khi chạy bằng identity không có `configure`.
- [ ] Phân biệt rõ publish `NO_ROUTE`, publisher confirm, `ACCESS_REFUSED` và lỗi consumer.
- [ ] Authorization dữ liệu nghiệp vụ được kiểm tra trong application, không chỉ RabbitMQ.
- [ ] Có lịch rà soát permissions, tags, orphan accounts và changes in IAM backends.

## 18. Câu hỏi tự kiểm tra

1. **Authentication khác authorization thế nào?** — Một bên chứng minh danh tính, một bên quyết định quyền.
2. **Tạo một RabbitMQ user đã đủ để kết nối vhost bất kỳ chưa?** — Chưa, cần permission entry ở vhost đích.
3. **`write` trong AMQP 0-9-1 cần cho publish trên tài nguyên gì?** — Exchange đích.
4. **`read` cần cho basic.consume trên tài nguyên gì?** — Queue được consume.
5. **Để bind một queue vào exchange cần quyền nào?** — `write` trên destination queue và `read` trên source exchange.
6. **`configure` thường dùng để làm gì?** — Declare/delete queue và exchange, một số thao tác thay đổi resource.
7. **Regex `^shop.events$` có tương đương `^shop\.events$` không?** — Không; dấu chấm chưa escape có thể khớp ký tự khác.
8. **User có tag `administrator` có tự được phép consume mọi queue không?** — Không. Resource permissions vẫn được kiểm tra riêng.
9. **User không có management tag có thể publish/consume không?** — Có, nếu authn và AMQP permissions hợp lệ.
10. **`policymaker` và `monitoring` khác nhau ở đâu?** — Một bên quản lý policies/parameters; bên kia theo dõi các thông số toàn cluster/node.
11. **`rabbitmqctl set_user_tags` thêm hay thay thế tags?** — Thay thế bộ tags hiện tại.
12. **Topic permission và topic binding có chung cú pháp không?** — Không. Topic permission dùng regex, binding dùng wildcard của topic exchange.
13. **Topic permissions có tự kiểm tra tenantId trong JSON body không?** — Không; cần business authorization của ứng dụng.
14. **Chỉ bật TLS có tự biến client certificate thành RabbitMQ user không?** — Không, cần `EXTERNAL` + plugin/mapping khi dùng cert auth.
15. **Cơ chế SASL PLAIN tự mã hóa password không?** — Không; cần TLS.
16. **Thay password có tự đóng mọi connection đã authenticate không?** — Không chắc; phải quản lý kết nối cũ.
17. **Vì sao consumer read-only vẫn lỗi lúc Spring startup?** — Có thể `RabbitAdmin` hoặc listener code đang active declare/bind.
18. **Từ RabbitMQ 4.3.1, passive declare yêu cầu gì?** — Ít nhất một trong `configure/write/read` trên resource, khác active declare.
19. **Một monitor có cần đọc message để xem metrics không?** — Không; có thể dùng management tag với resource permissions rỗng.
20. **Quorum queue có thay thế authorization hoặc idempotency không?** — Không; replication/ack/ACL là các trách nhiệm khác nhau.

## 19. Kết luận

Bảo mật RabbitMQ phải tách thành những lớp có trách nhiệm rõ ràng:

- **Authentication** xác định đúng danh tính khi mở connection hoặc đăng nhập quản trị.
- **Authorization** áp dụng quyền vhost, `configure/write/read` theo operation và topic permissions khi được cấu hình.
- **Management tags/scopes** giới hạn khả năng UI/API như monitoring, policies, users và vhosts.

Mức quyền quản trị cao **không tự cấp toàn quyền AMQP**, song một `administrator` vẫn có khả năng thay đổi users/vhosts/permissions nên phải bảo vệ chặt. Một service chỉ publish/consume không nên sử dụng credential quản trị, được cấp `.*` hoặc giữ quyền declare topology suốt vòng đời runtime.

Kết hợp **identity tách biệt, least privilege, TLS, secret rotation, provisioning riêng và positive/negative integration tests** để ngăn lạm dụng hoặc truy cập ngoài phạm vi. Sau khi một hành động được cấp phép, publisher confirms, consumer acknowledgements, retry, DLX và idempotency vẫn cần thiết để đảm bảo dữ liệu được xử lý tin cậy.

## Tài liệu tham khảo

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): authn/authz, vhost, resource/topic permissions, passive declarations và revocation.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): tags `management`, `policymaker`, `monitoring`, `administrator` và giới hạn API/UI.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): user lifecycle, `set_permissions`, `set_topic_permissions` và introspection.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): passwords, password hashes, credential rotation và EXTERNAL identity.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS verification, mutual TLS, cert mapping và auth mechanism.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): JWT audience/issuer/scopes, resource server và management UI integration.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespace isolation và vhost management.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): network, TLS, security và observability.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic`, username/password, SSL, publisher confirms/returns.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `RabbitAdmin`, `@RabbitListener` và lifecycle của topology.



