# Virtual host cho môi trường, nhóm ứng dụng và tenant

> **Chương:** Bảo mật  
> **Phạm vi:** RabbitMQ với AMQP 0-9-1, phân quyền theo virtual host, ứng dụng Java/Spring AMQP, multi-tenancy và vận hành cluster.

## 1. Bài toán: tại sao một broker cần nhiều không gian độc lập?

Một công ty sử dụng RabbitMQ để tích hợp các dịch vụ đơn hàng, thanh toán và thông báo. Các đội cùng muốn dùng tên queue `orders.created`, nhưng nhu cầu thực tế khác nhau:

- **Development** cần thử gửi event không ảnh hưởng đơn hàng thật.
- **Staging** chạy kiểm thử tích hợp và đôi khi phải purge queue.
- **Production** yêu cầu kiểm soát quyền, độ bền và quy trình thay đổi chặt chẽ.
- Một sản phẩm đa khách hàng (**multi-tenant**) muốn tenant A không đọc được message của tenant B.
- Các nhóm ứng dụng độc lập không muốn vô tình khai báo đè exchange hoặc binding của nhau.

RabbitMQ cung cấp **virtual host (vhost)** để tạo một ranh giới **cô lập logic** giữa các nhóm tài nguyên trong cùng broker hoặc cluster. Tên exchange/queue có thể trùng nhau giữa hai vhost nhưng chúng là những đối tượng khác nhau.

**Sau bài học, bạn có thể:**

1. Giải thích vhost là gì, nó cô lập được gì và không cô lập được gì.
2. Chọn chiến lược vhost theo **môi trường**, **nhóm ứng dụng** hoặc **tenant**.
3. Tạo vhost, tạo service account và cấp quyền `configure`, `write`, `read` đúng phạm vi.
4. Cấu hình `spring.rabbitmq.virtual-host` và `CachingConnectionFactory` để kết nối đúng vhost.
5. Thực hành hai vhost có cùng tên queue/exchange nhưng không trao đổi message trực tiếp.
6. Đặt giới hạn connection/queue, quản lý policy, kiểm soát việc xóa vhost và giám sát theo tenant.
7. Nhận biết khi nào vhost là chưa đủ và cần broker/cluster riêng để cách ly mạnh.

## 2. Virtual host là gì?

Một RabbitMQ **virtual host** là một không gian tên và ranh giới quyền truy cập cho các tài nguyên AMQP:

- Exchange (bao gồm các default/predefined exchange trong vhost).
- Queue và message nằm trong queue.
- Binding giữa exchange và queue.
- Connection được mở vào vhost đó.
- Quyền của user đối với các tên tài nguyên.
- Policy và một số giới hạn/cấu hình thuộc phạm vi vhost.

Khi thiết lập **một AMQP 0-9-1 connection**, client chỉ định một vhost. Các channel thuộc connection ấy chỉ làm việc với tài nguyên của **vhost đã chọn**. Không có thao tác “đổi vhost” cho channel đang mở; nếu cần vhost khác, tạo connection khác với cấu hình tương ứng.

```mermaid
flowchart TB
    subgraph CL["Một RabbitMQ cluster"]
        subgraph DEV["vhost: app.dev"]
            DX["orders.events"]
            DQ[("orders.created")]
            DX --> DQ
        end
        subgraph PROD["vhost: app.prod"]
            PX["orders.events"]
            PQ[("orders.created")]
            PX --> PQ
        end
        subgraph TEN["vhost: tenant.alpha"]
            TX["orders.events"]
            TQ[("orders.created")]
            TX --> TQ
        end
    end
    A["Dev connection"] --> DEV
    B["Prod connection"] --> PROD
    C["Tenant Alpha connection"] --> TEN
```

Cùng tên `orders.events` hay `orders.created` ở ba vhost **không tạo ra cùng một exchange/queue**. Một message publish trong `app.dev` không được broker tự động route vào `app.prod` chỉ vì tên giống nhau.

**Đối tượng định danh đúng không chỉ là tên queue**, mà là cặp **(vhost, queue name)**. Tương tự, một exchange được xác định trong phạm vi vhost của nó.

## 3. Cô lập logic khác cô lập vật lý

Vhost thường được hiểu nhầm là “một RabbitMQ nhỏ chạy bên trong RabbitMQ lớn”. Thực tế vhost **không** tự tạo node, disk, CPU, tiến trình hay mạng riêng.

| Khía cạnh | Vhost cung cấp | Vhost không cung cấp |
| --- | --- | --- |
| Tên queue/exchange | Namespace riêng; trùng tên giữa vhost được | Một namespace xuyên vhost tự route message |
| Quyền truy cập | User cần quyền trong **vhost tương ứng** | Cách ly mạnh trước người dùng ác ý có đặc quyền cao |
| Message | Queue và message thuộc vhost cụ thể | Lưu trữ vật lý/ổ đĩa riêng theo tenant |
| Policy | Policy áp trong vhost được chỉ định | Hàng rào tự bảo đảm tài nguyên không ảnh hưởng vhost khác |
| Vận hành | Thống kê và giới hạn một số loại tài nguyên theo vhost | SLA hiệu năng hoàn toàn độc lập giữa các tenant |
| Sự cố broker | Tài nguyên được phân nhóm logic | Chống được outage chung khi node/cluster mất khả dụng |

**Điểm bảo mật quan trọng:** RabbitMQ gọi vhost + permissions + limits là **soft isolation**. Mọi vhost trong cùng cluster vẫn chia sẻ CPU, RAM, đĩa và metadata store; một workload quá tải có thể kích hoạt memory/disk alarm hoặc flow control ảnh hưởng workload khác. Với **tenant không tin cậy nhau** hoặc yêu cầu cô lập hiệu năng/bảo mật nghiêm ngặt, nên cân nhắc **cluster riêng**, không chỉ thêm vhost.

Vhost giúp tránh nhầm lẫn và giới hạn quyền đối với các nhóm hợp tác, nhưng không phải sandbox chống mọi kiểu lạm dụng tài nguyên.

## 4. Ba chiến lược phân chia vhost

### 4.1. Theo môi trường: dev, test, staging và production

Ví dụ đặt tên:

```text
commerce.dev
commerce.test
commerce.staging
commerce.prod
```

| Mục tiêu | Lợi ích | Điểm cần cẩn trọng |
| --- | --- | --- |
| Dev có queue riêng | Dev có thể thử topology/TTL/retry mà không đụng queue prod | Dev vẫn dùng chung tài nguyên cluster nếu broker chung |
| Test có queue riêng | Tránh purge dữ liệu tích hợp khác | Không được dùng tài khoản test có quyền trên prod |
| Staging mô phỏng production | Có thể kiểm tra binding/schema trước rollout | Nếu cùng cluster, tải thử vẫn có thể ảnh hưởng production |
| Prod có quyền riêng | Giảm lỗi triển khai/đọc nhầm | Production quan trọng thường nên ở cluster khác môi trường không production |

**Vhost riêng không thay thế cluster riêng cho production.** Với workload quan trọng, tách cluster theo environment thường an toàn hơn, rồi có thể tiếp tục dùng nhiều vhost **bên trong** mỗi cluster.

### 4.2. Theo nhóm ứng dụng hoặc bounded context

Ví dụ trên một môi trường:

```text
prod.orders
prod.payments
prod.notifications
```

Hữu ích nếu mỗi nhóm sở hữu riêng topology, lịch deploy, queue retry, DLQ và quyền truy cập. Đổi lại, các dịch vụ cần gửi message **trực tiếp** qua exchange sẽ phức tạp hơn khi nằm ở hai vhost.

Nếu `OrderService` publish vào exchange của `prod.orders` còn `NotificationService` chỉ kết nối `prod.notifications`, exchange và queue hai vhost **không thể bind trực tiếp** với nhau. Cần một thành phần chuyển tiếp có kết nối đến cả hai vhost, hoặc RabbitMQ Shovel, hoặc chọn đặt các dịch vụ tích hợp chung vhost khi mức cách ly cho phép.

**Quy tắc quyết định:** Nếu nhiều dịch vụ có hợp đồng event chung và cần route theo binding trực tiếp, việc đặt chúng vào **cùng vhost với quyền resource được giới hạn** có thể đơn giản và chính xác hơn là tạo vhost cho từng service.

### 4.3. Theo tenant

Ví dụ:

```text
tenant.alpha
tenant.beta
tenant.gamma
```

Phù hợp khi cần phân biệt queue, policy, quyền và vòng đời tài nguyên cho từng khách hàng. Chẳng hạn tenant Alpha và Beta đều có `invoice.events`, nhưng không được consume message của nhau.

Tuy nhiên, **vhost-per-tenant không phải lựa chọn mặc định cho mọi SaaS**:

- Mỗi tenant tạo thêm metadata, queue, binding, connection và chi phí vận hành.
- Việc tạo nhiều vhost đồng thời là thao tác có chi phí cluster-wide.
- Monitoring, backup/restore và provisioning phải hỗ trợ số lượng tenant tăng.
- Cần kiểm soát giới hạn tài nguyên vì tenant vẫn dùng chung cluster.
- Nếu tenant không tin cậy nhau, nên dùng hard isolation ở cluster/địa điểm riêng khi yêu cầu đòi hỏi.

Với hàng chục hoặc hàng trăm tenant hợp tác, có thể cân nhắc vhost-per-tenant nếu giới hạn đã được thử nghiệm. Với quy mô tenant rất lớn, một **vhost chung với queue/routing key phân vùng, ACL và ràng buộc ứng dụng chặt** hoặc giải pháp broker khác có thể phù hợp hơn, nhưng phải đánh giá nguy cơ lộ dữ liệu và độ phức tạp thay vì chỉ tối ưu số vhost.

## 5. Chọn một thiết kế vhost: ma trận quyết định

| Tình huống | Cách chia thường hợp lý | Lý do |
| --- | --- | --- |
| Local development | Broker/container riêng, vhost test tùy ý | Dễ reset, không nguy hiểm tới prod |
| Dev và prod dùng chung broker do giới hạn ngân sách | Tối thiểu **vhost và account riêng**; cân nhắc tách broker sớm | Giảm sự cố cấu hình, không triệt tiêu noisy neighbor |
| Hai service cần bind chung một exchange | **Cùng vhost**, quyền read/write/configure tách biệt | Không cần bridge xuyên vhost |
| Hai bounded context ít giao tiếp, có team vận hành riêng | Vhost khác nhau | Giảm xung đột resource và quyền |
| Các tenant có dữ liệu riêng và nguy cơ nhầm lẫn vận hành | Vhost-per-tenant + service account + limits | Namespace/ACL/quan sát riêng |
| Tenant có yêu cầu cách ly mạnh hoặc không tin cậy nhau | Cluster riêng cho tenant hoặc nhóm tenant | Soft isolation của vhost không đủ |
| Workload thử tải/chaos | Cluster test riêng | Test có thể làm broker cạn tài nguyên |
| Môi trường có yêu cầu tuân thủ dữ liệu nghiêm ngặt | Xem xét tách cluster/network/storage/keys | Vhost không thay thế phân tách vật lý |

Tách vhost phải dựa vào **ranh giới tin cậy và luồng dữ liệu**, không dựa đơn thuần vào số lượng microservice. Một tổ chức có thể kết hợp cả ba cấp: cluster theo environment, vhost theo bounded context và account/quyền theo tenant.

## 6. User và permission được tổ chức thế nào?

RabbitMQ có **user account ở phạm vi broker/cluster**, còn quyền tài nguyên được cấp **theo từng vhost**. Một username có thể có quyền trong nhiều vhost nhưng **không tự có quyền ở mọi vhost** chỉ vì tài khoản đã tồn tại.

Một vhost mới thường được tạo với các exchange mặc định nhưng **chưa cấp quyền cho người dùng nào**. Cần cấp quyền trước khi ứng dụng có thể kết nối đến vhost đó.

Trong RabbitMQ, một permission thông dụng là bộ ba **regular expression**:

| Quyền | Tác động chính | Ví dụ |
| --- | --- | --- |
| `configure` | Khai báo/xóa queue, exchange, thay đổi cấu trúc phù hợp | `^orders\..*$` |
| `write` | Publish vào exchange; một số thao tác binding và dead-letter cần quyền bổ sung theo tài nguyên | `^orders\.events$` |
| `read` | Consume/get từ queue; một số thao tác binding và quyền tham chiếu exchange | `^orders\.created$` |

**Ví dụ nguyên tắc:**

- Publisher gửi vào exchange `orders.events`: thường cần **write** trên tên exchange đó.
- Consumer đọc queue `orders.created`: thường cần **read** trên tên queue đó.
- Deployment agent khai báo queue/exchange/binding: cần **configure** cùng những quyền phụ trợ theo đúng thao tác AMQP; ví dụ `queue.bind` liên quan quyền **write trên queue** và **read trên exchange**.
- Chỉ cấp `configure` cho workload phải tự khai báo topology, không cấp rộng cho mọi publisher/consumer.

Regex `.*` cho phép mọi resource **trong vhost đang xét**; `^$` là regex không khớp tên tài nguyên thông thường và thường dùng để **không cấp** quyền đó. Với default exchange, RabbitMQ dùng tên `amq.default` trong kiểm tra quyền, nên một publisher dùng exchange tên rỗng cần thiết kế ACL đúng trường hợp đó.

**Lưu ý:** User tags như `administrator` hoặc `management` ảnh hưởng khả năng sử dụng giao diện/quản trị và có đặc tính khác ACL tài nguyên. Không xem tag là cách thay thế việc cấp chính xác `configure/write/read` trong vhost.

## 7. Thực hành CLI: tạo hai vhost và hai account riêng

Các câu lệnh ở phần này **chỉ dành cho RabbitMQ local hoặc broker thử nghiệm**; phải có quyền quản trị tương ứng. Không chạy tự động trên production hoặc vhost dùng chung.

### 7.1. Khởi động RabbitMQ test

```bash
docker run -d --name rabbit-vhost-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Nếu máy đang dùng các cổng trên, đổi mapping host port và cấu hình Java tương ứng. Không dùng password mặc định `guest` ngoài môi trường local; mặc định RabbitMQ cũng hạn chế tài khoản `guest` kết nối từ remote.

### 7.2. Tạo hai vhost

```bash
docker exec rabbit-vhost-lab rabbitmqctl add_vhost "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl add_vhost "lab-orders-b"

docker exec rabbit-vhost-lab rabbitmqctl list_vhosts name
```

Sau đó tạo hai tài khoản **bằng lệnh tương tác để không lộ password trong shell history**:

```bash
docker exec -it rabbit-vhost-lab rabbitmqctl add_user "lab-app-a"
docker exec -it rabbit-vhost-lab rabbitmqctl add_user "lab-app-b"
```

Với mỗi lệnh, RabbitMQ CLI có thể yêu cầu nhập password tương tác. Trong CI, hãy dùng cơ chế provisioning/secret manager hoặc password hash phù hợp, **không đưa password plaintext vào git hoặc command history**.

### 7.3. Cấp mỗi account quyền trong đúng một vhost

Để đơn giản cho bài thực hành tạo topology bằng Java, cấp đủ ba quyền **chỉ trong vhost tương ứng**:

```bash
docker exec rabbit-vhost-lab rabbitmqctl set_permissions \
  -p "lab-orders-a" "lab-app-a" ".*" ".*" ".*"

docker exec rabbit-vhost-lab rabbitmqctl set_permissions \
  -p "lab-orders-b" "lab-app-b" ".*" ".*" ".*"

docker exec rabbit-vhost-lab rabbitmqctl list_permissions -p "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl list_permissions -p "lab-orders-b"
```

Đây là **quyền rộng phục vụ lab** trong hai vhost cô lập. Production phải tách provisioning account và runtime account, hạn chế quyền theo regex như mục sau.

**Kỳ vọng:** `lab-app-a` không có quyền truy cập vhost `lab-orders-b`; `lab-app-b` không có quyền vào `lab-orders-a`. Tên queue giống nhau ở hai bên vẫn là hai queue riêng.

## 8. Least privilege: tách publisher, consumer và topology administrator

Trên môi trường production giả định vhost `prod.orders`, mô hình thường hợp lý là:

| Principal | `configure` | `write` | `read` | Lý do |
| --- | --- | --- | --- | --- |
| `orders-topology-deployer` | Chỉ tài nguyên được quản lý | Theo nhu cầu bind/policy | Theo nhu cầu bind/policy | Khai báo topology trong bước deploy |
| `orders-publisher` | Không | Exchange được phép publish | Không | Không được xóa queue hay đọc dữ liệu |
| `orders-consumer` | Không | Không, trừ workflow cần reply/DLQ riêng | Queue được phép consume | Không được tự thay binding/topology |
| `ops-monitor` | Quyền theo vai trò monitoring | Không | Quyền quan sát theo cơ chế quản trị | Theo dõi không trở thành publisher |

Ví dụ lệnh cấp ACL cho runtime **trên vhost đã được provision**:

```bash
# Tạo account theo quy trình quản trị an toàn trước khi chạy các lệnh này.
rabbitmqctl set_permissions -p "prod.orders" "orders-publisher" \
  '^$' '^orders\.events$' '^$'

rabbitmqctl set_permissions -p "prod.orders" "orders-consumer" \
  '^$' '^$' '^orders\.created$'

rabbitmqctl list_permissions -p "prod.orders"
```

Đây chỉ là cấu hình tối thiểu của **producer chỉ publish** và **consumer chỉ consume**. Nếu ứng dụng:

- Dùng `RabbitAdmin` tự khai báo queue/exchange/binding;
- Tạo reply queue tạm cho RPC;
- Publish message lỗi sang exchange riêng;
- Cấu hình DLX/alternate exchange có kiểm tra quyền bổ sung;

thì cần bổ sung quyền cụ thể. Không giải quyết bằng cách cấp `.*` toàn bộ một cách mặc định.

**Trường hợp Spring Boot:** Khi `RabbitAdmin` auto-declaration được bật và application có các bean `Queue`, `Exchange`, `Binding`, một runtime account chỉ có quyền publish/consume có thể gặp `ACCESS_REFUSED` lúc ứng dụng khai báo topology. Có hai lựa chọn: provision topology trước bằng account riêng rồi để runtime chỉ sử dụng, hoặc cấp đúng tập quyền configure nếu ứng dụng thật sự được giao sở hữu topology. Hai lựa chọn không nên bị trộn một cách vô thức.

## 9. Spring Boot kết nối đúng vhost

Với Spring Boot và RabbitMQ AMQP 0-9-1, ứng dụng cấu hình vhost tại `spring.rabbitmq.virtual-host`.

Ví dụ `application-dev.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: lab-orders-a
    username: lab-app-a
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 30s
```

Tại môi trường khác (ví dụ tenant khác hoặc staging), chỉ thay **vhost + credential + endpoint** theo cấu hình được cấp:

```yaml
spring:
  rabbitmq:
    host: rabbit-staging.internal.example
    port: 5672
    virtual-host: commerce.staging
    username: commerce-staging
    password: ${RABBITMQ_PASSWORD}
```

Các hostname và account staging chỉ là ví dụ, không phải tài nguyên thật. Production cần TLS/mTLS hoặc cơ chế bảo mật vận chuyển phù hợp; vhost **không mã hóa lưu lượng TCP** và không thay thế TLS hay network ACL. Tên vhost không nên chứa bí mật.

Có thể đặt cùng exchange, routing key và queue name trong code của nhiều môi trường khi **mỗi môi trường có vhost riêng**. Nhưng việc cố kết nối với vhost khác khi thiếu permission sẽ làm thất bại quá trình mở connection; nó không tự fallback sang vhost `/` hoặc sang queue trùng tên ở môi trường khác.

### 9.1. Khi dùng AMQP URI

AMQP URI cũng chứa vhost, ví dụ:

```text
amqp://user:password@localhost:5672/lab-orders-a
```

Vhost mặc định `/` là một ký tự slash cần mã hóa đúng trong path URI (thường `%2F`). Không kết hợp sai giữa `spring.rabbitmq.addresses` và các thuộc tính `host/port/virtual-host` rồi giả định cả hai luôn cùng có hiệu lực; xem tài liệu Spring Boot đúng phiên bản và kiểm tra connection thực sự vào vhost nào.

**Tránh lộ credentials:** Không log nguyên AMQP URI có username/password, không hardcode password trong tài liệu triển khai và không dùng `guest/guest` làm cấu hình production.

## 10. Java/Spring AMQP: hai connection khác vhost

Nếu một thành phần thực sự phải truy cập hai vhost, cần **hai connection factory** hoặc một cơ chế routing connection factory được thiết kế cẩn thận. Không dùng một `Channel` để nhảy giữa hai vhost.

Đoạn Java chạy trong **broker lab**, dùng chính hai tài khoản đã provision ở mục 7. Nó tạo các topology có tên **giống hệt nhau** trong hai vhost rồi chứng minh message không vượt qua ranh giới:

```java
import java.util.Objects;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class VhostIsolationDemo {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.created";
    private static final String KEY = "order.created";

    static CachingConnectionFactory connect(
            String vhost, String username, String password) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setVirtualHost(vhost);
        factory.setUsername(username);
        factory.setPassword(Objects.requireNonNull(password));
        return factory;
    }

    static void declareTopology(CachingConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();
        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(KEY));
    }

    public static void main(String[] args) throws Exception {
        CachingConnectionFactory a = connect(
                "lab-orders-a", "lab-app-a",
                System.getenv("LAB_APP_A_PASSWORD"));
        CachingConnectionFactory b = connect(
                "lab-orders-b", "lab-app-b",
                System.getenv("LAB_APP_B_PASSWORD"));

        try {
            declareTopology(a);
            declareTopology(b);

            RabbitTemplate templateA = new RabbitTemplate(a);
            RabbitTemplate templateB = new RabbitTemplate(b);

            templateA.convertAndSend(EXCHANGE, KEY, "from-A");

            Object inB = templateB.receiveAndConvert(QUEUE, 500);
            Object inA = templateA.receiveAndConvert(QUEUE, 3_000);

            if (inB != null || !Objects.equals(inA, "from-A")) {
                throw new AssertionError(
                        "Unexpected cross-vhost routing or test state");
            }
            System.out.println("PASS: same names, distinct vhosts");
        } finally {
            a.destroy();
            b.destroy();
        }
    }
}
```

**Kỳ vọng trong môi trường lab mới, queue rỗng:** `templateA` đọc `from-A` từ `lab-orders-a`; `templateB` không nhận message từ `lab-orders-b`. Hai queue đều mang tên `orders.created` nhưng thuộc vhost khác nhau.

**Giới hạn thí nghiệm:** Với code `RabbitAdmin` tạo topology, hai lab account đang có quyền `configure/write/read = .*` trong đúng vhost. Không dùng quyền rộng này cho service runtime production. Nếu chạy lại ví dụ khi queue B đã có message khác, assertion âm không còn đáng tin; dùng vhost/queue test sạch, không purge queue chung.

**Lưu ý tính đúng:** Việc gọi `receiveAndConvert` là thao tác đọc làm thay đổi trạng thái queue (broker giao và message được xử lý theo template). Nó không phải “peek” không tiêu thụ. Chỉ chạy trên vhost/queue thử nghiệm do bạn sở hữu.

## 11. Một user có quyền trên hai vhost không làm chúng nhập vào nhau

Về mặt kỹ thuật, cùng một RabbitMQ user có thể được cấp permission vào `lab-orders-a` và `lab-orders-b`. User này vẫn phải mở **connection riêng** khi muốn làm việc trong vhost còn lại.

```text
user = integration-bridge
  connection #1 -> vhost: lab-orders-a -> consume queue A
  connection #2 -> vhost: lab-orders-b -> publish exchange B
```

Trong trường hợp này có hai lưu ý:

1. **Quyền cấp cho integration-bridge rộng hơn** vì nó có thể đọc và ghi qua hai không gian khi chủ động dùng hai connection. Cần bảo vệ credential và audit bridge.
2. RabbitMQ **không cung cấp binding trực tiếp** nối exchange vhost A sang queue vhost B. Việc chuyển tiếp phải là một hành động bổ sung của application hoặc một công cụ như RabbitMQ Shovel.

```mermaid
flowchart LR
    A[("Queue trong vhost A")] -->|"consume + ACK theo chính sách"| BR["Bridge (2 connections)"]
    BR -->|"republish, confirms"| B{{"Exchange trong vhost B"}}
    B --> C[("Queue trong vhost B")]
```

Bridge phải có chiến lược rõ cho publish confirm, ACK phía nguồn, retry, duplicate, loop và DLQ. Không ACK message nguồn trước khi bảo đảm sự kiện đã được chuyển tiếp bền vững theo mức yêu cầu. Nếu có yêu cầu at-least-once xuyên vhost, bridge vẫn cần idempotency vì mất xác nhận có thể dẫn tới gửi trùng.

## 12. Cấp giới hạn tài nguyên theo vhost

RabbitMQ hỗ trợ **vhost limits** như số connection và queue tối đa, để giảm nguy cơ một nhóm sử dụng quá mức số lượng tài nguyên nhất định. Ví dụ cho **broker lab**:

```bash
docker exec rabbit-vhost-lab rabbitmqctl set_vhost_limits \
  -p "lab-orders-a" '{"max-connections":25,"max-queues":200}'

docker exec rabbit-vhost-lab rabbitmqctl list_vhost_limits -p "lab-orders-a"
```

Tùy phiên bản, giao diện CLI/Management API cho phép cấu hình hoặc xem giới hạn theo từng key; cần kiểm tra tài liệu đúng bản RabbitMQ.

| Limit/biện pháp | Kiểm soát | Không thay thế |
| --- | --- | --- |
| `max-connections` | Giới hạn tổng connection đang mở vào vhost | QoS/prefetch, giới hạn thông điệp/giây |
| `max-queues` | Giới hạn số queue tạo trong vhost | Giới hạn kích thước từng queue, message TTL |
| Queue length/max-length-bytes | Giới hạn backlog từng queue theo policy/arguments | Tổng RAM/CPU biệt lập theo tenant |
| Consumer prefetch | Giới hạn message unacked cho consumer | Hạn ngạch CPU/RAM cho vhost |
| Flow control/resource alarms | Bảo vệ broker khi memory/disk bị căng | SLA cô lập hiệu năng tuyệt đối |

**Không coi hai limit này là quota toàn diện.** Tenant có ít queue nhưng publish rất nhanh hoặc giữ message lớn vẫn có thể gây áp lực lên tài nguyên chia sẻ. Vhost-per-tenant cần kết hợp chính sách queue, publisher rate control, resource alarms, capacity planning và giám sát xuyên cluster.

Với một cluster cung cấp dịch vụ cho nhiều tenant, có thể cấu hình default limits cho nhóm tên vhost để tránh quên limit khi provision mới. Dù vậy, mức limit phù hợp còn tùy tải và cách tổ chức node/quorum queue.

## 13. Policy và cấu hình topology theo vhost

RabbitMQ policy được quản lý trong **một vhost** và chọn resource theo regex. Hai vhost có cùng tên queue vẫn có thể có policy khác nhau.

Ví dụ trên broker lab:

```bash
docker exec rabbit-vhost-lab rabbitmqctl set_policy \
  -p "lab-orders-a" "lab-ttl" '^orders\.' \
  '{"message-ttl":60000}' --apply-to queues

docker exec rabbit-vhost-lab rabbitmqctl list_policies -p "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl list_policies -p "lab-orders-b"
```

Trong ví dụ, policy cho `lab-orders-a` không tự áp sang `lab-orders-b`. Nhưng cần hiểu RabbitMQ ưu tiên tham số khai báo trong `x-arguments` của client, user policy và operator policy theo từng loại thuộc tính; việc thêm policy chưa chắc ghi đè argument hardcode.

**Default queue type (DQT)** cũng có thể định nghĩa ở mức vhost. Ví dụ vhost A dùng default quorum cho queue mới, vhost B dùng default classic. Đổi DQT **không chuyển** queue hiện có sang queue type mới. Nếu muốn classic → quorum, phải lên kế hoạch migration; không dựa vào việc đặt DQT rồi redeclare cùng queue name.

Mỗi vhost có tập queue, binding và policy riêng nhưng **sử dụng chung cluster**. Nếu nhiều vhost định nghĩa quorum queues, các replica/leader vẫn sử dụng tài nguyên của cùng tập node RabbitMQ.

## 14. Phân quyền cho tenant: ranh giới thực sự nằm ở đâu?

Khi thiết kế SaaS, có thể có hai lớp quyền:

1. **RabbitMQ-level permission:** service account nào được kết nối vhost, publish/consume tài nguyên nào.
2. **Application-level authorization:** tenant nào được gọi API gì, event payload thuộc tenant nào và service có quyền xử lý hay không.

Vhost không thay thế lớp authorization thứ hai. Một ứng dụng backend có credential đọc được tất cả queue tenant vẫn phải kiểm tra và xử lý thông tin tenant ở tầng nghiệp vụ.

Để tránh lộ dữ liệu chéo:

- Không chia sẻ credential quản trị giữa các tenant.
- Service account có vhost đúng và chỉ quyền trên resource cần thiết.
- Tạo queue/exchange theo hợp đồng rõ ràng; không nhận `replyTo` tùy ý từ nguồn không tin cậy.
- Đặt message envelope có `tenantId`/`eventId`; kiểm tra tenant khi nhận và trước khi ghi vào DB hoặc gọi service khác.
- Bảo vệ secret, TLS, network policy và audit logs.
- Không để một tenant tự khai báo binding tới exchange nhạy cảm nếu ACL không cho phép; xem xét permission cho thao tác `queue.bind` và các exchange liên quan.
- Với tenant không tin cậy nhau hoặc yêu cầu phân vùng pháp lý/dữ liệu nghiêm ngặt, cân nhắc **cluster, hạ tầng và khóa mã hóa riêng**.

**Chú ý:** RabbitMQ user-permission regex giới hạn theo **tên tài nguyên**, không phải cơ chế kiểm tra nội dung message. Một quyền `read` trên queue chứa dữ liệu của nhiều tenant không tự lọc ra message của đúng một tenant. Nếu chia tenant theo routing key trong cùng queue, RabbitMQ không ngăn consumer đọc message tenant khác chỉ bằng queue ACL.

## 15. Xóa vhost và thay đổi chiến lược cô lập

Xóa virtual host là thao tác **phá hủy**: RabbitMQ sẽ xóa các queue, exchange, binding, policies và permissions của vhost cùng dữ liệu liên quan. Vì vậy:

- Tuyệt đối không xem `delete_vhost` như lệnh “ngắt kết nối người dùng”.
- Trước khi xóa, phải xác minh đúng vhost, owner, environment, queue depth, unacked, DLQ và kế hoạch giữ/chuyển dữ liệu.
- Không dùng script wildcard xóa mọi vhost tên bắt đầu `test` nếu không có ownership registry và dry run.
- Nếu cần chuyển vhost, tạo vhost mới và lên kế hoạch copy/migration topology, message và cutover publisher/consumer. Broker không có lệnh đổi tên vhost tự động giữ nguyên mọi trạng thái.
- Với vhost production quan trọng, các phiên bản RabbitMQ hỗ trợ **deletion protection** có thể dùng cơ chế bảo vệ ở mức vhost để giảm nguy cơ xóa nhầm.

Tham khảo lệnh **chỉ trên môi trường lab và sau khi chắc chắn không còn dữ liệu cần giữ**:

```bash
# Kiểm tra trước khi thay đổi, không áp dụng cho vhost production:
docker exec rabbit-vhost-lab rabbitmqctl list_queues \
  -p "lab-orders-a" name messages_ready messages_unacknowledged

# Chỉ khi chắc chắn đây là vhost thử nghiệm do bạn sở hữu:
docker exec rabbit-vhost-lab rabbitmqctl delete_vhost "lab-orders-a"
```

Vhost creation cũng là một thao tác cấu hình cluster-wide có chi phí; tạo hàng nghìn vhost liên tục có thể làm tăng độ trễ provisioning. Với platform lớn, nên quản lý vhost lifecycle qua IaC, definitions import, rate limiting và cleanup có thời hạn, không tạo mới một vhost mỗi request HTTP.

## 16. Quan sát và khắc phục lỗi kết nối vào vhost

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra / hành động |
| --- | --- | --- |
| Username/password đúng nhưng không connect được | Chưa cấp quyền vào vhost hoặc tên vhost sai | `list_vhosts`, `list_user_permissions`, `list_permissions -p` |
| Dev publish nhưng staging không nhận | Hai app ở hai vhost hoặc cluster khác nhau | Log/metric connection `vhost` và endpoint |
| Queue name đúng nhưng `NOT_FOUND` | Queue chỉ tồn tại ở vhost khác | Kiểm tra vhost của connection, topology của vhost |
| Spring `RabbitAdmin` báo `ACCESS_REFUSED` | Runtime user không có `configure`/binding permissions | Tách provisioning hoặc cấp quyền cụ thể |
| Consumer đọc không được queue | Không có `read` với tên queue | Kiểm tra regex, queue name |
| Publisher trả lỗi permission | Không có `write` trên exchange hoặc dùng default exchange chưa được cho phép | Kiểm tra exchange và ACL |
| Tenant A ảnh hưởng độ trễ tenant B | Soft isolation: dùng chung CPU/RAM/disk | Giới hạn tải, metrics, cân nhắc cluster riêng |
| App đột ngột không thể mở thêm connection | Chạm `max-connections` của vhost hoặc node limit | `list_vhost_limits`, connection count |
| Tạo queue bị từ chối khi tăng tenant | Chạm `max-queues` hoặc cluster limit | Đo số queue và hoạch định capacity |
| Vhost mất queue sau cleanup | Vhost bị xóa hoặc resource bị delete nhầm | Audit thao tác quản trị; kiểm tra backup/definitions |

Lệnh chẩn đoán cho **broker lab**:

```bash
docker exec rabbit-vhost-lab rabbitmqctl list_vhosts name
docker exec rabbit-vhost-lab rabbitmqctl list_user_permissions "lab-app-a"
docker exec rabbit-vhost-lab rabbitmqctl list_permissions -p "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl list_queues \
  -p "lab-orders-a" name messages_ready messages_unacknowledged consumers
docker exec rabbit-vhost-lab rabbitmqctl list_connections user vhost state
```

Một số thay đổi permission có thể cần connection/channel reconnect mới có hiệu lực do RabbitMQ cache kết quả kiểm tra quyền. Không nhầm lỗi quyền/vhost với lỗi networking thuần túy; tăng retry liên tục không giải quyết được thiếu ACL.

**Giám sát theo vhost và toàn cluster:** metrics theo từng vhost giúp phát hiện tenant gây backlog, nhưng vẫn cần memory/disk alarms, flow control, connection/channel counts và health toàn cluster để bắt ảnh hưởng liên vhost.

## 17. Thực hành có kiểm chứng

### Bài A — hai vhost có cùng tên queue

1. Trên RabbitMQ lab, tạo `lab-orders-a` và `lab-orders-b`.
2. Tạo hai account với quyền chỉ trong từng vhost.
3. Chạy `VhostIsolationDemo`, bảo đảm các queue ban đầu rỗng.
4. Publish `from-A` tới `orders.events` trong A.
5. Xác minh `orders.created` trong A nhận message, B không nhận.

**Tiêu chí đạt:** Phân biệt được `(vhost A, orders.created)` và `(vhost B, orders.created)` là hai queue khác nhau dù dùng chung node/port.

### Bài B — kiểm chứng deny-by-default qua vhost

1. Dùng credential `lab-app-a` thử connect tới `lab-orders-b`.
2. Quan sát kết nối bị broker từ chối khi chưa được cấp quyền.
3. Xác minh `lab-app-a` vẫn làm việc trong `lab-orders-a`.
4. Không sửa quyền để “test cho qua”; ghi lại nguyên nhân xác thực/phân quyền.

**Tiêu chí đạt:** Một user được tạo ở cluster không mặc nhiên được phép truy cập mọi vhost.

### Bài C — runtime producer chỉ được publish

1. Tạo account publisher trong vhost test, grant `configure=^$`, `write` chỉ lên một exchange, `read=^$`.
2. Publish vào exchange được phép và xác minh broker nhận/route.
3. Thử publish sang exchange khác, đọc queue và khai báo queue mới.
4. Kiểm tra các thao tác ngoài quyền bị từ chối; không chạy test này trên môi trường thật.

**Tiêu chí đạt:** Giải thích vì sao service chỉ publish thường không cần quyền declare/delete topology.

### Bài D — policy chỉ áp trong một vhost

1. Đặt policy `message-ttl` cho `lab-orders-a`.
2. Kiểm tra `lab-orders-b` không tự nhận policy đó.
3. Quan sát giá trị hiệu lực nếu queue có hardcoded `x-message-ttl`.
4. Gỡ đúng policy của lab sau test.

**Tiêu chí đạt:** Nắm scope policy và precedence, không nhầm resource names trùng nhau.

### Bài E — hạn chế noisy neighbor

1. Đặt `max-queues` nhỏ cho vhost lab A.
2. Trong môi trường test, tạo queue đến sát giới hạn rồi thử thêm.
3. Kiểm tra vhost B có hạn mức riêng; quan sát metric cluster vẫn chia sẻ tài nguyên vật lý.
4. Không dùng load/chaos test trên broker production để đo ảnh hưởng tới vhost khác.

**Tiêu chí đạt:** Phân biệt quota số queue/connection với cách ly toàn diện tài nguyên.

### Bài F — thiết kế tích hợp giữa hai bounded context

1. Vẽ thiết kế `prod.orders` và `prod.notifications`.
2. Cho biết vì sao direct exchange ở Orders không thể bind trực tiếp sang queue Notifications trong vhost khác.
3. Đề xuất một bridge hoặc quyết định giữ hai service trong cùng vhost với ACL hẹp.
4. Mô tả confirm, ACK, retry và idempotency nếu dùng bridge.

**Tiêu chí đạt:** Không giả định routing xuyên vhost xảy ra tự động.

### Bài G — tenant và lựa chọn hard isolation

1. Giả sử 20 tenant nội bộ đáng tin cậy dùng chung cluster; đề xuất vhost, account, policy và limits.
2. Giả sử có tenant bên ngoài không tin cậy, workload không dự đoán được và yêu cầu bảo mật nghiêm ngặt; xem xét cluster riêng.
3. Liệt kê những tài nguyên vẫn được chia sẻ trong phương án vhost-per-tenant.
4. Xây dựng kế hoạch theo dõi queue depth, unacked, CPU, RAM, disk alarms và giới hạn tài nguyên.

**Tiêu chí đạt:** Nhận diện được soft isolation của vhost và tình huống cần tách hạ tầng.

## 18. Câu hỏi tự kiểm tra

1. Một AMQP connection có thể thay đổi vhost giữa chừng bằng `queue.declare` hay không?
2. Tên queue `orders.created` ở hai vhost có biểu diễn cùng một queue không?
3. Vhost cô lập logic hay cô lập CPU/RAM/disk?
4. Vì sao nên tách production khỏi development bằng cluster riêng khi có thể?
5. Khi nào nên chia theo bounded context, khi nào giữ các service trong cùng vhost?
6. Có thể bind exchange ở vhost A sang queue ở vhost B trực tiếp không?
7. Tại sao một vhost mới thường không cho service account kết nối ngay?
8. `configure`, `write`, `read` khác nhau về mục đích gì?
9. Một producer chỉ publish vào `orders.events` cần quyền nào?
10. Vì sao `RabbitAdmin` trong Spring có thể làm runtime account chỉ có quyền publish bị `ACCESS_REFUSED`?
11. Một user có quyền vào cả hai vhost có làm message tự di chuyển giữa chúng không?
12. Vì sao `set_permissions -p prod.orders ...` không cấp quyền ở `prod.payments`?
13. Vì sao vhost-per-tenant không bảo vệ hoàn toàn khỏi malicious tenant?
14. `max-connections` và `max-queues` có chặn tenant publish quá nhiều bytes/giây không?
15. DQT của vhost thay đổi có tự chuyển classic queue đang tồn tại thành quorum queue không?
16. Điều gì có thể xảy ra khi xóa vhost mà queue của nó đang chứa message?
17. Tại sao không nên dùng `guest/guest` hay credential quản trị làm tài khoản application production?
18. Làm sao kiểm chứng dev app không vô tình kết nối vào production vhost?
19. Nếu đổi ACL nhưng app vẫn gặp lỗi, tại sao cần xem xét cache quyền và reconnect?
20. Khi nào bạn chọn cluster riêng thay vì thêm một vhost?

## Tài liệu tham khảo

- [RabbitMQ — Virtual Hosts: Logical Separation, Tenant Isolation, Client Connections](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Resource Limits and Timeouts](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Queues and Queue Lifecycles](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — RabbitMQ CLI Tool: rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [Spring Boot — AMQP 0-9-1 RabbitMQ Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
