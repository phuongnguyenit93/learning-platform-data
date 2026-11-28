# Quản lý mật khẩu, secret và luân phiên thông tin xác thực

## 1. Vì sao credential rotation quan trọng trong RabbitMQ?

Trong hệ thống RabbitMQ, ứng dụng Java/Spring AMQP thường sử dụng `username` và `password` để mở kết nối AMQP với broker. Nếu mật khẩu bị đưa lên Git, lộ trong log CI/CD hoặc được chia sẻ giữa quá nhiều dịch vụ, người có thông tin đăng nhập có thể truy cập các exchange, queue và vhost mà tài khoản được phép sử dụng. Đổi một chuỗi mật khẩu trong file `application.yml` không đủ để giải quyết rủi ro: broker, secret store, các instance đang chạy, kết nối lâu dài và kế hoạch thu hồi credential cũ đều phải được phối hợp.

Ví dụ: `Order Service` publish sự kiện vào exchange `orders.events.x`, còn `Inventory Service` consume `orders.created.q`. Hai service có quyền khác nhau. Nếu cùng dùng tài khoản `guest` hoặc một tài khoản administrator chung, một sự cố ở Inventory Service có thể làm lộ quyền publish/quản trị không cần thiết. Khi cần thay mật khẩu, nhiều process có thể tiếp tục dùng kết nối cũ, khiến việc xác định lúc nào credential thật sự được thu hồi trở nên khó khăn.

Bài thuộc chương **Bảo mật** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Phạm vi của module bao gồm messaging bất đồng bộ, exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Quản lý credential là nền tảng để các cơ chế đó được vận hành **với quyền tối thiểu và khả năng thay đổi an toàn**.

Sau bài, bạn có thể:

1. Phân biệt AMQP user password, secret store, TLS private key, Erlang cookie và thông tin xác thực của dịch vụ ngoài.
2. Thiết kế tài khoản và vhost theo nguyên tắc **least privilege**; không dùng user quản trị cho publisher/consumer.
3. Bảo vệ secret trong Git, môi trường triển khai, CI/CD, Docker, Kubernetes và logs.
4. Thực hiện quy trình **luân phiên không gián đoạn theo hai tài khoản** (*dual-credential/dual-principal rotation*) cho ứng dụng Spring AMQP.
5. Kiểm tra cả kết nối mới và kết nối cũ trước khi thu hồi user cũ; hiểu ảnh hưởng tới message chưa ACK và publisher confirms.
6. Xây dựng lịch rotation, quy trình ứng phó lộ credential và tiêu chí hoàn thành có thể kiểm chứng.

## 2. Phân biệt các loại credential

| Loại thông tin | Sử dụng ở đâu? | Cách quản lý phù hợp |
| --- | --- | --- |
| **AMQP username/password** | Java Client, `RabbitTemplate`, `@RabbitListener` khi kết nối broker bằng cơ chế username/password. | Tài khoản riêng theo service/role/vhost, secret manager, rotation theo kế hoạch. |
| **RabbitMQ Management API credential** | HTTP API/UI trên plugin Management. | Tài khoản có tag và quyền phù hợp; không tự động dùng chung với ứng dụng. |
| **Erlang cookie** | Xác thực Erlang distribution giữa RabbitMQ nodes và công cụ CLI phù hợp. | Secret hạ tầng cluster, rotation theo playbook riêng; **không** phải AMQP password. |
| **TLS server private key** | RabbitMQ TLS listener. | File/key store được bảo vệ, thay chứng chỉ và private key theo quy trình certificate. |
| **Client certificate/private key** | mTLS khi có yêu cầu xác thực bằng chứng chỉ. | Secret riêng và vòng đời certificate; không chỉ đổi AMQP password. |
| **LDAP/OAuth/OIDC credential/token** | Authentication backend tích hợp hoặc identity provider. | Rotation theo identity provider và loại token/secret; không coi `rabbitmqctl change_password` là đủ. |
| **Password hash trong definitions/internal store** | Lưu xác thực phía broker theo cơ chế hỗ trợ. | Không phải plaintext password nhưng vẫn là dữ liệu nhạy cảm; tránh phát tán/đưa vào Git công khai. |

Trong bài thực hành chính, ta giả định RabbitMQ sử dụng **internal authentication backend** cho AMQP username/password. Nếu hạ tầng dùng LDAP, OAuth2, mTLS hoặc backend khác, quy trình tạo/thu hồi identity phải tuân theo backend đó. Không tạo user nội bộ rồi mặc định nó sẽ được sử dụng nếu authentication chain của broker đang dựa vào hệ thống bên ngoài.

### Mô hình ai chịu trách nhiệm secret?

```mermaid
flowchart LR
    SEC[Secret manager / CI secret store] -->|Cấp secret theo version| DEP[Deployment controller]
    DEP -->|Inject secret v2| APP[Java / Spring AMQP process]
    APP -->|AMQP TLS + authentication| BROKER[(RabbitMQ broker)]
    ADMIN[Broker administrator / IaC] -->|Provision user, vhost, permissions| BROKER
    OBS[Monitoring / audit] -->|Xác minh kết nối & lỗi xác thực| BROKER
    OBS -->|Quan sát rollout| APP
```

**Secret manager không thay thế RabbitMQ user database.** Secret manager lưu và phân phối giá trị; broker phải có user/back-end chấp nhận thông tin mới. Ngược lại, tạo password mới trên broker mà chưa cập nhật tất cả ứng dụng sẽ gây lỗi `ACCESS_REFUSED` hoặc mất kết nối khi client reconnect.

## 3. Mô hình đe dọa và nguyên tắc phòng vệ

Secret có thể lộ qua nhiều đường: commit vào source, file `.env` không được bảo vệ, build artifacts, CI job log, process arguments, container environment, Kubernetes manifests, bản sao database/definitions hoặc nội dung được gửi qua ticket. Chỉ dùng chuỗi mật khẩu dài không bảo vệ được những nơi lưu trữ yếu.

| Rủi ro | Nguyên nhân điển hình | Biện pháp |
| --- | --- | --- |
| Lộ secret trong Git | Đưa `spring.rabbitmq.password: actual-value` vào `application.yml`. | Tham chiếu secret, scanner, pre-commit policy và revoke/rotate nếu đã lộ. |
| Lộ qua command history/process list | Gọi lệnh CLI kèm plaintext password trong argument. | Dùng cơ chế provisioning có bảo vệ secret qua kênh thích hợp; tránh password trong argv/log. |
| Lộ qua CI/CD | In biến hoặc bật `set -x`/debug toàn bộ môi trường. | Mask logs, least-privilege secret access, không echo secret, audit và rotation. |
| Lộ trong container/pod spec hoặc runtime | Environment chứa secret có thể bị công cụ debug/host đọc. | Hạn chế RBAC và quyền máy chủ; ưu tiên cơ chế secret volume/identity thích hợp khi khả thi. |
| Dùng user chung | Mọi service truy cập cùng vhost/queue bằng admin. | Account riêng cho publisher/consumer và permission regex hẹp. |
| Secret tồn tại quá lâu | Không có owner, lịch rotation hoặc quy trình thu hồi. | Inventory, expiry/rotation schedule, dual-principal rollout, audit. |
| Mất kiểm soát khi revoke | Connection cũ vẫn mở và tiếp tục xử lý. | Kiểm tra connections theo username trên mọi node và đóng phiên cũ có kiểm soát. |
| Truyền credential qua mạng không an toàn | Client dùng AMQP TCP không TLS qua vùng mạng thiếu tin cậy. | AMQP over TLS, xác minh CA/hostname và bảo vệ network. |

### Quy tắc thiết kế

- **Tài khoản theo service và vai trò:** ví dụ `svc_orders_publisher` và `svc_inventory_consumer`, không bắt buộc dùng một credential cho cả hai.
- **Tách vhost theo môi trường/tenant:** credential của staging không có quyền vào production; permission là theo vhost và resource.
- **Quyền tối thiểu:** publisher cần write vào exchange liên quan; consumer cần read từ queue; quyền configure chỉ cho thành phần thật sự sở hữu topology.
- **Secret không ở source code:** không ghi plaintext trong `application.yml`, Java constants, unit tests hoặc committed `docker-compose.yml`.
- **TLS và quyền mạng:** password tốt vẫn có nguy cơ bị quan sát khi truyền qua kênh thiếu bảo vệ; tăng giới hạn truy cập listener.
- **Rotation có thể kiểm chứng:** không coi “secret store đã có v2” là hoàn tất khi tất cả kết nối vẫn dùng tài khoản cũ.

## 4. Tài khoản RabbitMQ và quyền truy cập

RabbitMQ thường dùng mô hình **user + virtual host + permissions**. Một AMQP user được xác thực trước, sau đó broker đánh giá quyền `configure`, `write` và `read` đối với tài nguyên của vhost. User tags như `administrator`, `monitoring` có ý nghĩa trong các chức năng quản trị/Management; **không dùng tags làm thay thế resource permissions**.

Ví dụ topology đã được nền tảng provision sẵn:

- Vhost: `orders`.
- Exchange: `orders.events.x`.
- Queue tiêu thụ: `orders.created.q`.
- Publisher chỉ gửi vào `orders.events.x`.
- Consumer chỉ đọc từ `orders.created.q`.

| Vai trò | Configure | Write | Read |
| --- | --- | --- | --- |
| `svc_orders_pub_v2` | Không được tự tạo topology. | Exchange `orders.events.x`. | Không cần đọc queue. |
| `svc_inventory_cons_v2` | Không được tự tạo topology. | Không cần publish. | Queue `orders.created.q`. |
| IaC/topology owner | Chỉ tài nguyên được giao quản lý. | Theo nhu cầu triển khai. | Theo nhu cầu kiểm tra. |

Để minh họa cách cấp quyền khi user đã được **provision bằng kênh quản trị an toàn**:

```bash
# Vhost orders và các user đã tồn tại trước khi thực hiện.
# Mẫu regex "a^" không khớp tên resource nào.
rabbitmqctl set_permissions -p orders svc_orders_pub_v2 \
  'a^' '^orders\.events\.x$' 'a^'

rabbitmqctl set_permissions -p orders svc_inventory_cons_v2 \
  'a^' 'a^' '^orders\.created\.q$'

# Kiểm tra quyền của đúng user.
rabbitmqctl list_user_permissions svc_orders_pub_v2
rabbitmqctl list_user_permissions svc_inventory_cons_v2
```

Thứ tự các tham số sau username là **configure, write, read**; chúng là regex, không phải tên exchange/queue literal. Ví dụ dùng một biểu thức không khớp `a^` để minh họa “không cấp quyền” cho mục không cần thiết. Cần kiểm chứng quyền trên đúng broker version, vhost và kiểu exchange; đặc biệt quyền của **default exchange** và topic exchange có những quy tắc riêng. Các command trên **không tạo user hoặc vhost** và sẽ thất bại nếu hai đối tượng đó chưa được chuẩn bị.

Với `RabbitTemplate`, permission write không tự cho phép ứng dụng khai báo queue/exchange. Nếu Spring Boot tự khởi tạo `RabbitAdmin` hoặc dùng `@RabbitListener(bindings=...)` để tạo topology, account thiếu `configure` có thể gặp lỗi. Đây là thiết kế có chủ đích trong production: ứng dụng dùng tài nguyên đã provision; phía triển khai/Infrastructure-as-Code sở hữu khai báo.

### Vì sao không dùng user `guest`?

RabbitMQ có cơ chế giới hạn tài khoản `guest` mặc định vào kết nối loopback ở những cấu hình thông dụng. Không khắc phục lỗi đăng nhập từ xa bằng cách vô hiệu hóa giới hạn `guest` hoặc dùng admin credential cho tất cả service. Thay vào đó, hãy tạo service account riêng với quyền trong vhost phù hợp, xác thực và kết nối qua TLS khi cần.

## 5. Lưu và phân phối secret trong ứng dụng Spring Boot

### 5.1. Không ghi password trực tiếp trong repository

Ví dụ **không nên sử dụng**:

```yaml
# ANTI-PATTERN: giá trị mật khẩu ở đây chỉ là chuỗi giả minh họa.
spring:
  rabbitmq:
    username: svc_orders_pub_v2
    password: CHANGE_ME_PLAINTEXT
```

Sửa thành tham chiếu tới cấu hình được inject từ môi trường hoặc một integration với secret store:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
```

Đoạn trên dùng **Spring property placeholders**, không phải cú pháp thay thế biến trong file `rabbitmq.conf`. Nó tránh viết credential thật vào Git nhưng **không tự làm secret an toàn**: môi trường chạy và quyền đọc biến vẫn phải được bảo vệ. Không thêm fallback `password: guest` hoặc một mật khẩu mặc định cho production; thiếu secret thì nên fail fast, không chạy với account dự phòng nguy hiểm.

Với Java Client thuần:

```java
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost(System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
factory.setVirtualHost(System.getenv().getOrDefault("RABBITMQ_VHOST", "orders"));
factory.setUsername(requireEnv("RABBITMQ_USERNAME"));
factory.setPassword(requireEnv("RABBITMQ_PASSWORD"));

// requireEnv(...) là helper do ứng dụng tự định nghĩa: giá trị thiếu/rỗng -> fail fast.
// Ở production cần TLS đúng chính sách, timeout và recovery settings phù hợp.
```

Không in `factory`, connection URI chứa password hoặc nguyên nội dung environment ra logs. Nếu password có các ký tự đặc biệt và bạn nhúng vào AMQP URI, cần escape/encode đúng quy tắc URI; dùng property riêng như ví dụ giúp tránh sai cú pháp và rủi ro khi copy link.

### 5.2. Docker Compose: inject từ môi trường được bảo vệ

```yaml
services:
  orders:
    image: example/orders-service:1.0
    environment:
      RABBITMQ_HOST: rabbitmq
      RABBITMQ_VHOST: orders
      RABBITMQ_USERNAME: ${ORDERS_AMQP_USERNAME:?required}
      RABBITMQ_PASSWORD: ${ORDERS_AMQP_PASSWORD:?required}
```

Compose đọc các giá trị từ môi trường triển khai; **không** commit file `.env` chứa secret thật. Biến môi trường vẫn có khả năng bị đọc bởi người có quyền với runtime/container, vì vậy cần kiểm soát Docker host, CI variables và quyền truy cập. Với hạ tầng production, cân nhắc secret manager, mounted secret files hoặc identity-based integration thay cho quản lý chuỗi plaintext thủ công.

### 5.3. Kubernetes: tham chiếu một Secret đã được provision

Ví dụ phần container trong Deployment:

```yaml
containers:
  - name: orders
    image: example/orders-service:1.0
    env:
      - name: RABBITMQ_USERNAME
        valueFrom:
          secretKeyRef:
            name: orders-amqp-v2
            key: username
      - name: RABBITMQ_PASSWORD
        valueFrom:
          secretKeyRef:
            name: orders-amqp-v2
            key: password
```

Giả định Secret `orders-amqp-v2` đã được tạo qua pipeline hoặc External Secrets/CSI/secret manager được tổ chức quản lý. **Không đưa `stringData` chứa mật khẩu thật vào manifest Git.** Kubernetes Secret là một API object; trường `data` chỉ được base64-encode, **base64 không phải mã hóa bí mật**. Cần RBAC, encryption at rest theo chính sách, audit và giới hạn quyền người có thể đọc pod/secret.

**Quan trọng khi rotation:** giá trị inject bằng `env` thông thường được lấy khi container khởi động; cập nhật Secret không tự thay đổi biến môi trường trong process Java đang chạy. Cần **rollout/restart có kiểm soát** hoặc một cơ chế refresh kết nối thực sự được ứng dụng hỗ trợ. Mount secret làm file có thể được cập nhật bởi platform nhưng việc file đổi **không đảm bảo** `CachingConnectionFactory` đang dùng tự lấy password mới và tạo connection mới.

## 6. Vì sao không nên đổi password của cùng một user rồi hy vọng mọi thứ tự cập nhật?

Một ứng dụng RabbitMQ thường giữ **AMQP connection lâu dài** và tạo các channel trên connection đó. Việc xác thực username/password thông thường diễn ra khi connection được thiết lập. Các client Java/Spring có thể tiếp tục dùng connection đã mở trong một khoảng thời gian, không gửi lại password ở mỗi message. Vì vậy:

- Đổi password ở broker **không bảo đảm** mọi connection đang mở sẽ bị ngắt ngay hoặc được yêu cầu xác thực lại tức thì.
- Ứng dụng đã được cập nhật secret mới **chưa chắc** dùng nó nếu `ConnectionFactory` đang giữ connection cũ hoặc process chưa reload cấu hình.
- Một instance bị restart sau khi broker đã đổi password nhưng vẫn giữ secret cũ có thể **không kết nối lại được**.
- Xóa tài khoản hoặc sửa permission cần được kiểm tra cùng với **danh sách kết nối đang tồn tại**; không chỉ kiểm tra rằng login mới bằng credential cũ bị từ chối.

### Hai chiến lược rotation

| Chiến lược | Diễn giải | Ưu/nhược điểm |
| --- | --- | --- |
| **Đổi password tại chỗ** | Giữ `svc_orders_pub`, thay giá trị password của user. | Ít account hơn nhưng khó có khoảng thời gian chấp nhận song song hai secret cho **kết nối mới**; nhiều instance có nguy cơ mất kết nối khi rollout lệch nhịp. |
| **Tạo principal mới rồi chuyển dần** | `svc_orders_pub_v1` và `svc_orders_pub_v2` cùng tồn tại trong thời gian chuyển đổi có giới hạn. | Cho phép rolling deployment và kiểm tra rõ còn client nào dùng user cũ; phải quản lý quyền của hai account và thu hồi đúng hạn. |

Với RabbitMQ dùng internal username/password và hệ thống có nhiều replica, **dual-principal rotation** thường là cách dễ kiểm soát hơn. Đây là một ví dụ về kế hoạch giảm gián đoạn, **không phải yêu cầu phải tạo hàng chục user vĩnh viễn**. Khi v2 hoạt động ổn định, cần thu hồi v1.

### Các tín hiệu khác nhau khi xác minh rotation

```mermaid
flowchart TD
    A[Secret mới được tạo] --> B[Broker nhận identity mới]
    B --> C[Quyền vhost/exchange/queue đúng]
    C --> D[Ứng dụng được deploy với credential mới]
    D --> E[Connection mới xác thực bằng v2]
    E --> F[Publish / consume / confirm / ACK thành công]
    F --> G{Còn kết nối dùng v1?}
    G -->|Có| H[Điều tra client cũ / rollout tiếp]
    H --> G
    G -->|Không| I[Thu hồi v1]
    I --> J[Thử v1 không mở được connection mới]
    J --> K[Giám sát sau rotation + ghi audit]
```

**Quan trọng:** “Đã cập nhật Secret” chỉ chứng minh giai đoạn A, chưa chứng minh B–K. “Đã đổi mật khẩu trong RabbitMQ” cũng không chứng minh application traffic đã chuyển sang identity mới.

## 7. Quy trình chuẩn: luân phiên bằng hai service accounts

Giả sử publisher đang dùng `svc_orders_pub_v1` trong vhost `orders`. Mục tiêu là chuyển sang `svc_orders_pub_v2` mà không dừng đồng loạt các publisher và không tạo khoảng trống bảo mật không kiểm soát.

### Bước 0 — Lập inventory và giới hạn tác động

Trước khi thay đổi, ghi rõ:

1. **Owner** của user/password, vhost và các service sử dụng; môi trường nào là production/staging/test?
2. Authentication backend hiện tại có phải **internal RabbitMQ user** không?
3. Có bao nhiêu instance/pod, connection pool, job nền, admin script, exporter hoặc tool vận hành dùng user cũ?
4. Những resource nào user cũ được `configure/write/read`? Có service nào dùng chung một identity dù vai trò khác nhau?
5. Tình trạng queue, số message ready/unacked, publisher confirms, DLQ, quorum/cluster health và connection count tại thời điểm bắt đầu.
6. Chính sách rollback, cửa sổ overlap tối đa, người được phép revoke credential và tiêu chí “rotation hoàn tất”.

Đặc biệt, nếu một user phục vụ cả publisher và consumer, việc sửa quyền bất ngờ có thể làm gián đoạn nhiều đường message. Nên **tách vai trò** trong cùng kế hoạch hoặc có migration riêng thay vì sao chép tất cả quyền rộng của tài khoản cũ sang v2.

### Bước 1 — Tạo secret v2 an toàn và provision account v2

Tạo một secret ngẫu nhiên có entropy đủ cao bằng secret manager hoặc công cụ cấp phát đã được tổ chức phê duyệt. Không dùng timestamp, tên service, mật khẩu dùng lại giữa môi trường hoặc một chuỗi được hardcode trong pipeline. Lưu phiên bản và audit trail trong secret store.

Provision user `svc_orders_pub_v2` bằng RabbitMQ Management API/CLI/Infrastructure-as-Code trên kênh quản trị **được bảo vệ**. Khi sử dụng CLI, tránh truyền plaintext password trong argument có thể bị ghi vào shell history, job logs hoặc process list. Nếu cần API, dùng HTTPS, quyền tối thiểu và cơ chế cấp payload an toàn; đừng đưa token/password vào URL hoặc log request.

Bài này không trình bày một lệnh `rabbitmqctl add_user <user> <password>` với password thật, vì sao chép nguyên lệnh vào terminal/CI là cách dễ làm lộ credential. Tài khoản v2 phải được tạo **trước** khi rollout ứng dụng mới.

Kiểm chứng user đã tồn tại:

```bash
# Chạy với quyền quản trị trên broker/node đúng môi trường.
rabbitmqctl list_users
rabbitmqctl list_user_permissions svc_orders_pub_v2
```

`list_users` hiển thị danh tính và tags, không cần lộ password. **Không dùng tags administrator** cho service publisher nếu không thực sự cần API quản trị.

### Bước 2 — Cấp quyền hẹp cho account mới

Với ví dụ `orders` đã được provision, chỉ cho phép publish vào đúng exchange:

```bash
# User và vhost phải đã tồn tại. Không cấp configure/read không cần thiết.
rabbitmqctl set_permissions -p orders svc_orders_pub_v2 \
  'a^' '^orders\.events\.x$' 'a^'

rabbitmqctl list_user_permissions svc_orders_pub_v2
```

Ứng dụng Spring AMQP dùng user này không nên tự khai báo queue/exchange ở production. Nếu service hiện tại phụ thuộc `RabbitAdmin` auto declaration, cần chuyển ownership topology sang IaC/admin trước hoặc cấp permission theo thiết kế rõ ràng; không vội cấp `configure = .*` cho v2 chỉ để tránh lỗi.

Kiểm thử ở vhost test hoặc trong phạm vi vận hành được cấp quyền: v2 **publish đúng exchange** thành công, nhưng không thể truy cập tài nguyên ngoài phạm vi. Kiểm tra cả các trường hợp topic permissions/default exchange nếu topology dùng chúng.

### Bước 3 — Đưa v2 vào secret store và triển khai cuốn chiếu

1. Lưu `username` và `password` v2 dưới version/secret reference dành riêng cho service.
2. Cập nhật Deployment/CI configuration hoặc secret reference của **một nhóm canary** sang v2.
3. Khởi động/recreate connection của canary để bảo đảm nó **thực sự login bằng v2**, không chỉ còn dùng connection cũ.
4. Test publish vào exchange với một `eventId` riêng, quan sát publisher confirm hoặc xử lý downstream theo mục tiêu.
5. Giám sát AMQP auth failures, connection reconnect churn, logs ứng dụng, `messages_ready`/`messages_unacknowledged`, DLQ và độ trễ.
6. Nếu đạt, rollout dần sang các replica và job còn lại, tránh restart tất cả consumer/quorum-related workloads đồng thời khi không cần thiết.

**Spring AMQP nuance:** `CachingConnectionFactory` có thể giữ connection/channel cache. Nếu thay `RABBITMQ_PASSWORD` ở secret store nhưng không tạo lại connection hoặc ứng dụng không refresh cấu hình, process **vẫn có thể sử dụng thông tin đã nạp lúc startup**. Với Kubernetes `env` từ Secret, rolling restart của pod thường là cách rõ ràng nhất để thiết lập phiên mới bằng v2.

Giữa rollout, v1 và v2 có thể hoạt động đồng thời. Nếu cả hai là publisher, message vẫn được publish tới cùng exchange theo quyền tương ứng. Nếu cả hai là consumer trên **cùng queue**, chúng trở thành competing consumers; RabbitMQ không nhân bản từng delivery cho cả hai. Các handler phải idempotent, retry và redelivery được kiểm soát để rollout không tạo side effect trùng khi connection cũ bị ngắt.

### Bước 4 — Kiểm tra danh sách kết nối thực tế

Trên **từng node** của cluster phục vụ workload, dùng lệnh chỉ đọc:

```bash
# Liệt kê tên connection, user đã xác thực, vhost và trạng thái.
rabbitmqctl list_connections name user vhost state
```

Đối chiếu kết nối v1/v2 với replica, automation, job định kỳ và các service còn phụ thuộc. Một node không có kết nối v1 không chứng minh mọi node khác đã sạch. Kết nối v1 có thể tiếp tục tồn tại dù secret store đã cập nhật v2, vì AMQP connection là phiên dài hạn.

Khi thấy v1 vẫn kết nối:

- Kiểm tra replica chưa rollout, background job ít được chạy, pod bị kẹt hoặc worker không thuộc deployment chính.
- Không thu hồi account cũ một cách mù quáng khi chưa biết các message đang `unacked` hoặc các publish chưa nhận confirm.
- Nếu cần đóng connection cũ, dùng cơ chế đóng phiên có chọn lọc và kế hoạch drain; sự kiện mất connection có thể gây **redelivery** và tình trạng publisher chưa biết chắc publish có thành công hay chưa.
- Không dùng số lượng `0` từ một lần query duy nhất làm bằng chứng mãi mãi; tiếp tục quan sát một khoảng thời gian đủ bao phủ job định kỳ quan trọng.

### Bước 5 — Thu hồi v1

Khi tất cả client đã chuyển sang v2, không còn connection v1 cần thiết và owner xác nhận không còn tác vụ định kỳ phụ thuộc, thu hồi account cũ:

```bash
# Chỉ thao tác sau khi đã hoàn tất kiểm chứng và được phê duyệt.
# Ví dụ cho vhost orders; lệnh tác động đến user thực trên broker.
rabbitmqctl clear_permissions -p orders svc_orders_pub_v1
rabbitmqctl delete_user svc_orders_pub_v1
```

Nếu account cũ có quyền ở nhiều vhost, xóa user có phạm vi rộng hơn một lần `clear_permissions -p orders`; phải rà soát đầy đủ trước khi thực hiện. Một số đường authentication và connection đã tồn tại có thể không bị chặn ngay theo cách bạn mong đợi chỉ từ thay đổi password/user/permission. **Xác minh các phiên cũ thực sự kết thúc**, và dùng phương án disconnect có kiểm soát nếu yêu cầu ứng phó bảo mật cần thu hồi ngay.

Sau đó thử một **kết nối mới** với v1 trong môi trường kiểm tra được ủy quyền: nó phải không được chấp nhận. Đừng thử bằng một `RabbitTemplate` đang giữ connection v1 cũ rồi kết luận credential vẫn hợp lệ.

### Bước 6 — Hoàn tất audit và giám sát sau thay đổi

Ghi nhận thời điểm cấp v2, version secret, người phê duyệt, service đã rollout, các ca kiểm thử, thời điểm revoke v1 và tình trạng kết nối. Không ghi giá trị mật khẩu vào audit.

Tiếp tục theo dõi:

- `ACCESS_REFUSED` và các lỗi authentication/authorization mới.
- Số connection theo user và vhost trên từng node.
- Số reconnect/channel errors, tốc độ publish/consume, publisher confirms, consumer acknowledgements.
- `messages_ready`, `messages_unacknowledged`, DLQ và retry rate.
- Các job định kỳ hoặc tác vụ ít chạy có thể chỉ phát hiện lỗi sau khi account cũ bị thu hồi.

Khi hoàn tất, cập nhật inventory để v2 là principal đang dùng và có **lịch rotation tiếp theo**. Không giữ v1 vô hạn “để dự phòng” nếu yêu cầu ban đầu là thu hồi credential đã cũ.

## 8. Rollback và ứng phó khi credential đã bị lộ

### 8.1. Rotation định kỳ: chuẩn bị rollback trước khi revoke

Trong rotation chủ động chưa có bằng chứng rò rỉ, nếu canary v2 không kết nối được do permission, vhost hoặc TLS:

1. **Dừng rollout** sang các replica khác.
2. Xác định lỗi qua logs, `ACCESS_REFUSED`, quyền vhost và connection state.
3. Khi v1 còn được phép sử dụng, có thể chuyển canary về **secret v1 đã được giữ trong secret manager** và restart/recreate connection có kiểm soát.
4. Không xóa v2 khi đang có process phụ thuộc; dừng hoặc chuyển chúng trước.
5. Sửa cấu hình, thử lại v2, rồi mới tiếp tục rollout.

Sau khi đã revoke v1, **không mặc định khôi phục tài khoản cũ** để rollback, đặc biệt nếu đang xử lý credential bị nghi xâm phạm. Có thể tạo v3 và chuyển tiếp, hoặc dùng playbook khôi phục đã được phê duyệt. Rollback cần xét cả secret store version, RabbitMQ user/permissions, deployment image và kết nối thực tế; chỉ đổi một phía sẽ tái tạo lỗi.

### 8.2. Incident: secret bị lộ hoặc nghi bị chiếm dụng

Trong tình huống khẩn cấp, giữ hai credential hợp lệ trong thời gian dài có thể không chấp nhận được. Ưu tiên giảm khả năng bị lạm dụng, đồng thời thông báo ảnh hưởng tới ứng dụng:

1. Kích hoạt quy trình incident response; xác định account, vhost, quyền, phạm vi service, log và thời điểm nghi ngờ bị lộ.
2. Giới hạn network hoặc permission liên quan nếu cần **ngay lập tức**; việc này có thể làm giảm availability và phải được cân nhắc theo mức độ rủi ro.
3. Provision identity mới với secret an toàn, deploy nhanh theo nhóm ưu tiên, xác minh luồng publish/consume.
4. Thu hồi hoặc vô hiệu hóa identity cũ, **xác minh/đóng các connection cũ** theo playbook. Chỉ đổi password có thể không loại bỏ connection hiện có.
5. Thu thập audit, phân tích hoạt động bất thường và đánh giá message/queue/vhost nào có thể đã bị truy cập.
6. Xóa secret khỏi những nơi đã rò rỉ khi thích hợp, nhưng **không coi việc xóa commit khỏi Git là đủ**: phải revoke/rotate và kiểm tra forks, artifacts, caches, logs, backup có chứa secret.
7. Kiểm tra dịch vụ sau khi thu hồi, ghi lại root cause và cải tiến cách cấp/lưu credential.

**Ưu tiên bảo mật so với không gián đoạn** có thể thay đổi theo mức độ sự cố. Trong incident, việc buộc ngắt kết nối nghi bị chiếm dụng có thể tạo redelivery hoặc thất bại tạm thời, nhưng vẫn cần thiết để chặn lạm dụng. Phải có cơ chế phục hồi message an toàn.

## 9. Rotation tác động thế nào tới tính đúng đắn của messaging?

Credential rotation không chỉ là vấn đề đăng nhập. Khi restart consumer, đóng connection hoặc thay đổi permission, những delivery chưa ACK và những publish đang chờ confirm có thể đổi trạng thái.

| Thời điểm gián đoạn | Khả năng xảy ra | Biện pháp ứng dụng |
| --- | --- | --- |
| Consumer nhận message nhưng chưa ACK | Connection đóng làm broker có thể giao lại delivery chưa ack. | Handler **idempotent** theo `eventId`/khóa nghiệp vụ, có transaction phù hợp. |
| Publisher đã gửi message nhưng chưa thấy confirm | Broker có thể đã nhận, nhưng ACK confirm bị mất khi connection đóng. | Giữ logical event ID, retry với backoff và outbox khi cần; downstream chống trùng. |
| Container khởi động bằng secret cũ đã bị revoke | Lỗi xác thực khi mở AMQP connection; listener không chạy ổn định. | Rollout v2 có thứ tự, startup readiness và giám sát auth failures. |
| Publisher v2 có user hợp lệ nhưng thiếu quyền write | Kết nối mở được nhưng publish không thành công hoặc channel bị đóng. | Kiểm tra **thao tác thật**, không chỉ login. |
| Consumer v2 có user hợp lệ nhưng thiếu quyền read | Connection mở nhưng `basic.consume` bị từ chối. | Kiểm tra read permission trên queue và logs listener. |
| Hai thế hệ consumer chạy cùng queue | Cùng tranh delivery; không broadcast một bản cho mỗi generation. | Capacity plan, idempotency, thứ tự xử lý và retry có giới hạn. |
| Mất kết nối hàng loạt khi revoke | Reconnect storm, tăng tải broker/cluster, backlog. | Rolling rollout, backoff/jitter, điều chỉnh concurrency/prefetch theo thử tải. |

### Publisher confirms và consumer ACK không thay cho kiểm tra rotation

Một publisher dùng v1 có thể đã nhận confirm ACK trước khi v2 được deploy; điều này **không chứng minh** ứng dụng đang dùng credential mới. Phải quan sát connection **theo username** và thực hiện test riêng từ client v2.

Một consumer đã xử lý DB thành công nhưng chưa gửi ACK có thể nhận lại cùng event khi connection cũ bị đóng. Nếu đang thực hiện nghiệp vụ nhạy cảm như thanh toán hoặc giữ tồn kho, cần chống trùng bằng unique constraint/processed-event store trong transaction, không dựa vào “rotation chỉ xảy ra một lần”.

Nếu giai đoạn phát event kế tiếp xảy ra cùng lúc với ACK inbound, vẫn có cửa sổ lỗi giữa publish và ack. **Transactional outbox** giúp giữ ý định publish bền vững; publisher confirms giúp biết broker xử lý lần gửi; nhưng chúng không tự tạo exactly-once side effect ở mọi service.

## 10. Khác biệt giữa xoay mật khẩu AMQP, Erlang cookie và chứng chỉ TLS

### 10.1. Không dùng `rabbitmqctl change_password` để xoay Erlang cookie

`RABBITMQ_ERLANG_COOKIE` và file cookie của Erlang distribution phục vụ giao tiếp Erlang node/CLI theo cấu hình. Đây là **secret khác** với password của RabbitMQ AMQP user. Việc đổi cookie không dùng `rabbitmqctl change_password` của user AMQP; nó liên quan đến cách các node/CLI xác thực với nhau và thường cần playbook cluster riêng.

Trong cluster, nếu các node hoặc CLI dùng cookie khác nhau ngoài kế hoạch, hoạt động điều khiển/trao đổi giữa các node có thể bị gián đoạn. **Không đổi cookie từng node một cách tùy tiện** và không restart cả cluster đồng loạt để thử; phải đánh giá phiên bản, quorum, trạng thái dữ liệu và cách rollout được hỗ trợ.

### 10.2. Secret khởi tạo user trong Docker không phải cơ chế rotation

Một số image/entrypoint RabbitMQ hỗ trợ biến như `RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS` cho giai đoạn bootstrap trên node có state phù hợp. Với volume đã tồn tại, việc đổi các biến này **không nhất thiết cập nhật** password của user trong broker. Không coi việc sửa Docker Compose env và restart là đã rotate credential trong RabbitMQ.

Phải xác minh tài khoản trên broker thực sự có trạng thái mới, kết nối mới bằng v2 thành công và v1 đã được thu hồi. Nếu hệ thống dùng definitions import/password hash, nguồn cấu hình và lifecycle của user cũng cần được quản lý, tránh tình huống bootstrapping lần sau ghi đè account không mong đợi.

### 10.3. Nếu dùng LDAP/OAuth2/mTLS

| Cơ chế xác thực | Ai là nguồn sự thật? | Hướng luân phiên |
| --- | --- | --- |
| Internal user password | RabbitMQ internal authentication backend. | Tạo/đổi RabbitMQ user qua kênh quản trị bảo mật, rồi cập nhật client. |
| LDAP/Active Directory | Identity provider/directory. | Chính sách password/account rotation ở LDAP/AD, kiểm tra mapping quyền trong RabbitMQ. |
| OAuth 2.0/JWT | Identity provider và client/token lifecycle. | Rotate client secret/key/certificate hoặc token đúng quy trình IdP; kiểm tra token validity và audience/scope. |
| TLS client certificate / mTLS | CA/PKI và trust configuration. | Phát hành cert mới, cập nhật trust nếu cần, rollout client, thu hồi cert cũ theo PKI. |
| Erlang cookie | Erlang distribution của RabbitMQ nodes/CLI. | Playbook riêng cho cluster/server, không ghép với AMQP credential rotation. |

Không mặc định “thay user trong `rabbitmqctl`” sẽ có tác dụng nếu broker đang xác thực qua backend khác. Cần biết **thứ tự authentication backends và cơ chế authorization** thực tế, không chỉ nhìn thấy user trùng tên trong internal database.

## 11. Monitoring và tiêu chí nghiệm thu rotation

Để biết rotation thành công, đừng chỉ dùng số lượt deployment đã rollout. Hãy định nghĩa tiêu chí có thể đo:

| Kiểm tra | Nguồn bằng chứng | Điều kiện đạt |
| --- | --- | --- |
| New identity có quyền đúng | `rabbitmqctl list_user_permissions` và phép thử từ client v2. | v2 được vào vhost đúng, thao tác allowed thành công, denied operation bị từ chối. |
| Replica đã chuyển sang v2 | RabbitMQ connection listing + deployment inventory. | Không còn replica/job bắt buộc đang dùng v1. |
| Luồng publisher không mất chức năng | Confirm callback/metrics, test message với `eventId` riêng. | Publish và định tuyến đúng với quyền v2. |
| Consumer không gián đoạn kéo dài | Consumer metrics, queue ready/unacked, DLQ. | Backlog và lỗi trong ngưỡng đã chấp nhận; không có redelivery gây side effect trùng. |
| Old credential đã bị thu hồi | Kiểm tra user/permission và **kết nối mới** bằng v1 trong quy trình test được phép. | Login cũ bị từ chối; không còn phiên v1 hoạt động trái phép. |
| Bảo mật và audit | Secret manager audit, deployment changes, broker logs. | Không có plaintext trong Git/log, có timeline và owner rõ. |
| Cluster đồng nhất | Danh sách connections theo username trên từng node. | Không có node bỏ sót tiến trình dùng v1. |

### Những gì cần ghi log

Nên ghi **tên account không nhạy cảm**, tên service, vhost, node, timestamp, connection ID hoặc trace ID, action/result và loại exception. Không ghi:

- Password, token, Erlang cookie, private key, Authorization header.
- AMQP URI chứa username/password.
- Toàn bộ `Environment`, `ConfigProps` hoặc Kubernetes Secret object.
- Payload nghiệp vụ nhạy cảm chỉ để chứng minh đã đổi credential.

Khi dùng Spring Boot Actuator hoặc công cụ quan sát cấu hình, bảo vệ endpoint và xác nhận quy tắc **sanitization/redaction** đang hoạt động; không mặc định mọi phiên bản đều che toàn bộ custom secret keys.

## 12. Ma trận kiểm thử trước và sau rotation

Thực hiện các phép thử thay đổi user/permission hoặc cố ý ngắt kết nối trên vhost/broker **test cô lập**, không phá kết nối của dịch vụ production dùng chung.

| Case | Kịch bản | Điều kiện/đầu ra mong đợi |
| --- | --- | --- |
| **T1 — Tạo v2** | Provision `svc_orders_pub_v2` và cấp quyền hẹp. | User tồn tại, có permission đúng trên vhost `orders`, không có admin tag không cần thiết. |
| **T2 — Login mới bằng v2** | Mở connection AMQP/TLS từ client test dùng credential v2. | Connection mới xác thực thành công ở đúng broker/vhost. |
| **T3 — Publish đúng quyền** | v2 gửi message có ID riêng tới `orders.events.x`. | Broker nhận publish, confirm/routing phù hợp với yêu cầu test. |
| **T4 — Thao tác bị cấm** | v2 thử đọc queue không được cấp quyền trong môi trường test. | Broker từ chối read; kiểm tra không vô tình được cấp `.*`. |
| **T5 — Rolling canary** | Chuyển một replica sang v2 trong khi các replica còn lại dùng v1. | Publish/consume tiếp tục; connection listing thể hiện cả v1/v2 đúng thời điểm. |
| **T6 — All replicas** | Chuyển tất cả replica và background jobs sang v2. | Không còn kết nối v1 cần thiết trên bất kỳ node liên quan. |
| **T7 — Chặn credential cũ** | Sau thu hồi v1, thử mở **connection mới** bằng v1 theo quy trình được phép. | Bị từ chối xác thực; đồng thời không còn phiên v1 hoạt động không mong muốn. |
| **T8 — Restart/reconnect** | Restart một instance v2, quan sát client reconnect. | Client sử dụng v2 sau restart, không fallback về secret cũ. |
| **T9 — In-flight deliveries** | Trong môi trường test, dừng consumer khi còn delivery chưa ACK. | Redelivery không tạo side effect trùng nhờ idempotency. |
| **T10 — Confirm chưa rõ** | Ngắt publisher test khi publish đang chờ confirm. | Outcome được ghi là chưa xác định khi cần; retry giữ logical ID và không nhân đôi nghiệp vụ. |
| **T11 — Fail auth/permission** | Tạo canary có sai vhost hoặc thiếu write/read. | Test fail với nguyên nhân rõ; rollback trước khi revoke v1. |
| **T12 — Cluster coverage** | Đối chiếu connections/vhost/permission trên các node. | Không bỏ sót worker cũ hoặc một node load-balanced. |

Đừng dùng `Thread.sleep(5000)` rồi kết luận rotation thành công. Với RabbitMQ/Spring AMQP, kiểm thử nên **đợi điều kiện** (connection mới bằng v2, xử lý đúng `eventId`, không còn connection v1, confirm tương ứng) với timeout và diagnostic phù hợp. Một job định kỳ chạy mỗi 24 giờ cần inventory/checkpoint riêng, không thể suy luận từ một cửa sổ quan sát năm giây.

## 13. Những lỗi thường gặp và hướng khắc phục

| Triệu chứng | Khả năng thường gặp | Cách khắc phục |
| --- | --- | --- |
| `ACCESS_REFUSED - Login was refused` sau rollout | Sai secret, user chưa provision, vhost/backend không khớp, client còn dùng v1. | Đối chiếu secret version với broker account, auth logs và vhost; không in password. |
| Connection mở nhưng publish bị đóng channel | v2 thiếu quyền `write` trên exchange hoặc topic permissions. | Xem policy/regex và thao tác publish thực tế. |
| Listener không consume được | v2 thiếu `read` trên queue, hoặc queue/vhost chưa tồn tại. | Kiểm tra quyền trên đúng queue, tên vhost và listener logs. |
| Startup Spring báo không thể declare queue | Service thiếu `configure` nhưng `RabbitAdmin` đang khai báo topology. | Tách ownership; provision tài nguyên trước, không cấp admin bừa. |
| Secret trong Kubernetes đã đổi nhưng app vẫn dùng v1 | `env` chỉ được inject lúc container start; connection cũ vẫn cache. | Rollout pods, tạo lại connection theo phương án an toàn, quan sát user thực tế. |
| Đổi password cũ nhưng `list_connections` vẫn thấy v1 | Phiên AMQP lâu dài chưa được ngắt/chưa xác thực lại. | Drain/restart/disconnect có chọn lọc; xác minh trên mọi node. |
| V1 đã xóa nhưng job đêm thất bại | Job định kỳ không có trong inventory rollout. | Sửa inventory, provisioning/secret reference và quy trình canary cho job ít chạy. |
| Luồng message có bản sao sau rotation | Connection mất trước ACK/confirm, redelivery hoặc retry. | Idempotency, publisher confirms, outbox và kiểm thử fault injection. |
| Dữ liệu bị mất khi đổi user | Publish và ACK inbound không được phối hợp bền vững; credential bị revoke quá sớm. | Thiết kế outbox/confirm, drain và theo dõi pending trước revoke. |
| Cập nhật `RABBITMQ_DEFAULT_PASS` mà password không đổi | Đây là cơ chế bootstrap của image, không phải rotation đã có state. | Dùng user-management/provisioning đúng backend, rồi kiểm tra login mới. |
| Mọi pod reconnect cùng lúc | Rolling update không giới hạn hoặc secret hết hạn đồng thời. | Canary, backoff/jitter và giới hạn số replica unavailable. |
| Credentials vẫn lộ sau khi xóa file | Git history/fork, CI logs, container image hoặc backup còn lưu. | Revoke secret, rà nguồn lộ và dọn theo incident policy; không chỉ xóa working tree. |
| CLI không thể quản trị user | Erlang cookie/node name/CLI permission sai, hoặc đang dùng auth backend ngoài. | Tách lỗi CLI/cluster khỏi lỗi AMQP user; kiểm tra đúng nguồn identity. |

**Phân biệt lỗi xác thực và lỗi quyền:** AMQP connection có thể mở thành công bằng v2 nhưng channel vẫn bị đóng khi publish vào exchange mà user không có quyền. Vì vậy không xem phép thử “socket connect thành công” là đầy đủ. Cần thử **đúng thao tác mà service thực hiện**, bao gồm publisher confirms và consumer ACK khi có ý nghĩa.

## 14. Thực hành: lập kế hoạch luân phiên cho Order Service

### Phần A — Baseline và phân quyền

Trong broker test/vhost `orders`:

1. Tạo exchange `orders.events.x` và queue `orders.created.q` bằng một admin/topology owner, cấu hình binding phù hợp.
2. Provision service accounts v1 cho publisher và consumer; dùng secret giả dành riêng test.
3. Xác minh publisher chỉ write vào exchange, consumer chỉ read từ queue và cả hai không cần tag administrator.
4. Chạy ứng dụng Spring Boot local với secret inject từ môi trường; gửi một event `evt-baseline-001`, kiểm tra publish và consume.

**Không ghi mật khẩu thật vào Markdown, Git, log hoặc lệnh được lưu trong shell history.**

### Phần B — Tạo v2 và rollout có kiểm chứng

1. Tạo hai account/secret v2 qua kênh provisioning an toàn.
2. Cấp đúng quyền như thiết kế ở phần 4, không sao chép những quyền admin không cần thiết của v1.
3. Khởi động một publisher v2, ghi nhận connection trên broker và phát event `evt-canary-001`.
4. Mở một consumer v2 trên queue tương ứng; xác minh payload được xử lý và không có duplicate side effect khi v1/v2 cùng hoạt động.
5. Chuyển các instance còn lại; xác minh không còn connection v1 cần thiết trên mỗi node.
6. Thu hồi v1 trong test, thử **kết nối mới** bằng v1 thất bại và luồng v2 vẫn chạy.

### Phần C — Thử lỗi và rollback

1. Cố tình cấp sai quyền write cho **publisher v2 trong môi trường test**, quan sát authentication thành công nhưng publish bị từ chối.
2. Chỉ khi v1 còn hợp lệ và không bị lộ, rollback canary về v1 theo kế hoạch; không ép tất cả replica restart cùng lúc.
3. Khôi phục permission đúng, thử v2 lại rồi tiếp tục rollout.
4. Trong broker test, dừng một consumer v1 khi có delivery chưa ACK và quan sát redelivery; đánh giá idempotency.
5. Viết runbook nếu v1 thật sự bị lộ: cách chặn lạm dụng, thay secret, ngắt session cũ và đánh giá message bị tác động.

Đầu ra bài thực hành là **bảng thời gian sự kiện** gồm phiên bản secret, số connection v1/v2, tiến độ rollout, event IDs test, lỗi xác thực/quyền và thời điểm revoke, không chứa chính giá trị credential.

## 15. Checklist trước khi tuyên bố rotation hoàn thành

- [ ] Xác định đúng auth backend, vhost, service owner và tất cả client sử dụng identity.
- [ ] Tạo secret mạnh, duy nhất theo môi trường/service; không xuất hiện trong Git, logs, CLI args hoặc artifacts.
- [ ] User mới đã được provision trên RabbitMQ hoặc identity provider đúng nguồn sự thật.
- [ ] Quyền `configure/write/read` được giới hạn cho resource cần thiết; không cấp tag administrator thừa.
- [ ] TLS, hostname verification và secret delivery path được kiểm tra.
- [ ] Canary đã mở **connection mới bằng v2** và thử nghiệp vụ thật.
- [ ] Mọi pod/instance, batch job và automation đã nhận secret v2 và tạo connection mới.
- [ ] Không còn phiên v1 cần thiết trên các RabbitMQ nodes liên quan; nếu cần đã drain/terminate có kiểm soát.
- [ ] V1 đã bị thu hồi và **kết nối mới** bằng v1 không còn được chấp nhận.
- [ ] Publisher confirms, consumer ACK, queue backlog, DLQ, retry và idempotency đạt yêu cầu sau rollout.
- [ ] Có rollback/incident plan, audit trail và lịch rotation kế tiếp; không để credential cũ tồn tại vô thời hạn.

## 16. Câu hỏi tự đánh giá

1. Vì sao cập nhật `RABBITMQ_PASSWORD` trong Kubernetes Secret chưa đủ chứng minh Spring Boot đang dùng mật khẩu mới?
2. AMQP username/password và `RABBITMQ_ERLANG_COOKIE` khác nhau ở mục đích và quy trình rotation ra sao?
3. Vì sao dual-principal rotation thường phù hợp hơn đổi password tại chỗ khi có nhiều replica và connection lâu dài?
4. Tại sao nên có service account publisher/consumer riêng thay vì dùng một user administrator?
5. Trong `rabbitmqctl set_permissions -p orders user configure write read`, mỗi regex áp dụng lên nhóm quyền nào?
6. Một AMQP connection bằng v2 thành công có đủ chứng minh user đã publish được tới exchange chính không?
7. Vì sao `rabbitmqctl list_connections` cần được kiểm tra trên **từng node** khi broker chạy cluster?
8. Nếu đã đổi password nhưng connection dùng v1 vẫn đang mở, kết luận “user cũ đã mất toàn bộ khả năng hoạt động” có đúng không?
9. Khi đóng kết nối consumer để rotation, message chưa ACK sẽ ra sao? Handler cần có đặc tính gì?
10. Timeout khi publisher đợi confirm trong lúc restart có chứng minh broker chưa nhận message không?
11. Khi mật khẩu bị đưa vào Git, vì sao chỉ xóa dòng mật khẩu khỏi commit mới không đủ xử lý incident?
12. `RABBITMQ_DEFAULT_PASS` dùng trong image bootstrap có phải phương án rotate password cho node đã có dữ liệu không?
13. Tại sao Kubernetes Secret `data` ở dạng base64 không đồng nghĩa với mã hóa bí mật?
14. Nếu broker dùng LDAP hoặc OAuth2 backend, ai phải chịu trách nhiệm rotation identity?
15. Trước khi thu hồi v1, cần những bằng chứng gì để giảm nguy cơ gián đoạn service và bỏ sót job định kỳ?

**Tiêu chí hoàn thành:** người học bảo vệ được password/secret của RabbitMQ, phân quyền AMQP theo đúng service và vhost, lập được quy trình rotation an toàn từ v1 sang v2, xác minh connection/runtime trên mọi node, thu hồi credential cũ và giải thích được tác động đến publisher confirms, consumer acknowledgement, retry và khả năng xử lý trùng. Đồng thời, người học biết phân biệt AMQP password với TLS key/Erlang cookie và xử lý đúng tình huống credential bị lộ thay vì chỉ sửa một biến cấu hình.
