# Tên kết nối để nhận diện ứng dụng trong công cụ quản trị RabbitMQ

Trong một hệ thống sử dụng RabbitMQ, hàng chục ứng dụng có thể cùng kết nối đến broker: API đặt hàng, worker gửi email, tiến trình đồng bộ tồn kho và dịch vụ báo cáo. Khi mở trang **Connections** trong RabbitMQ Management, người vận hành cần biết một connection đang thuộc về ứng dụng nào, môi trường nào, instance nào và phục vụ vai trò gì. Nếu chỉ nhìn địa chỉ IP/cổng hoặc tên connection do broker tạo, việc nhận diện có thể khó khăn, đặc biệt trong Kubernetes, môi trường container hoặc khi ứng dụng tự kết nối lại.

RabbitMQ cho phép ứng dụng cung cấp **client-provided connection name** (tên kết nối do client cung cấp). Đây là nhãn dành cho **quan sát và chẩn đoán**, thường xuất hiện trong thông tin kết nối của công cụ quản trị và log. Bài học này giải thích cách đặt tên, kiểm chứng và sử dụng tên kết nối với **RabbitMQ Java client** và **Spring AMQP**, trong bối cảnh hệ thống nhắn tin bất đồng bộ có exchange, queue, binding, publisher confirms và consumer acknowledgements.

## 1. Connection name là gì?

Một **connection** AMQP 0-9-1 thường là một kết nối TCP dài hạn giữa ứng dụng và một RabbitMQ node. Trên một connection, ứng dụng có thể tạo nhiều **channel** để publish hoặc consume. Tại thời điểm thiết lập connection, client có thể gửi một chuỗi mô tả connection của mình thông qua thông tin client properties. RabbitMQ lưu và hiển thị nhãn đó cùng metadata kết nối.

Ví dụ:

```text
orders-api/prod/pod-orders-7df8/publisher
notifications-worker/prod/pod-notif-42/consumer
inventory-sync/staging/vm-sync-02/worker
```

Các tên này cho biết mục đích và nơi phát sinh connection mà không cần truy từ IP động về ứng dụng. **Client-provided name không thay thế danh tính kết nối nội bộ do broker cấp** và không phải mã định danh duy nhất.

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Client-provided connection name | Nhãn thân thiện do ứng dụng đặt | `orders-api/prod/pod-7/publisher` |
| Connection name/endpoint do broker hiển thị | Nhận diện phiên kết nối ở broker; có thể gắn với địa chỉ/cổng | `10.0.1.8:53342 -> 10.0.2.5:5672` |
| Connection username | Tài khoản AMQP đã xác thực | `orders_app` |
| Virtual host (vhost) | Không gian tách biệt topology/quyền trong RabbitMQ | `/orders-prod` |
| Client properties | Metadata client cung cấp khi handshake, có thể chứa `connection_name` | `product`, `version`, `connection_name` |
| Channel | Luồng AMQP logic thuộc một connection | Channel 1, 2, 3... |

Tên connection là **nhãn do client tự khai báo**, không phải bằng chứng xác thực danh tính. Một ứng dụng có thể tự đặt tên giống ứng dụng khác nếu được phép kết nối; quyết định quyền truy cập phải dựa trên **user, vhost, permissions, TLS** và cơ chế xác thực phù hợp.

## 2. Tên kết nối nằm ở đâu trong luồng AMQP?

Với AMQP 0-9-1, client và broker trao đổi các bước thiết lập connection trước khi mở channel và gửi message. Tên do client cung cấp là một phần của **client properties**, thường mang khóa `connection_name` trong giai đoạn handshake.

```mermaid
sequenceDiagram
    participant App as Java/Spring AMQP
    participant Broker as RabbitMQ node
    participant UI as Management UI
    App->>Broker: Mở TCP / TLS nếu được cấu hình
    Broker-->>App: connection.start
    App->>Broker: connection.start-ok (auth + client_properties)
    Note over App,Broker: client_properties.connection_name = orders-api/prod/pod-7
    Broker-->>App: connection.tune
    App->>Broker: connection.tune-ok
    App->>Broker: connection.open (vhost)
    Broker-->>App: connection.open-ok
    App->>Broker: Tạo channel; publish / consume
    UI->>Broker: Lấy thông tin connections
    Broker-->>UI: Metadata và client-provided name
```

Sơ đồ lược bỏ một số chi tiết giao thức để nhấn mạnh **thời điểm đặt tên**. Với connection đã mở, tên không được cập nhật đơn giản bằng cách đổi một biến Java hay sửa cấu hình ứng dụng; thay đổi tên thường có hiệu lực với **connection mới** sau khi reconnect/khởi tạo lại. Nếu ứng dụng sử dụng connection pool/cache, chỉ sửa channel hoặc tạo consumer mới chưa chắc tạo TCP connection mới.

**Điểm quan trọng:** tên connection không liên quan đến routing key, exchange, queue, binding hoặc lựa chọn node giữ queue leader. Dù ứng dụng có tên `orders-api/prod/pod-7`, RabbitMQ vẫn định tuyến message dựa trên **exchange và binding**; quyền publish/consume vẫn dựa trên cơ chế bảo mật của broker.

## 3. Vì sao cần đặt tên connection trong hệ thống thực tế?

### 3.1. Khoanh vùng ứng dụng đang tạo nhiều connection

Giả sử Management UI hiển thị 400 connections và thấy số lượng tăng đột biến. Nếu các instance có tên chuẩn, có thể nhóm chúng theo `orders-api`, `payment-worker` hoặc `email-service` để xác định ứng dụng đang tạo connection quá mức. Từ đó đối chiếu với cấu hình connection pooling và autoscaling.

Không nên suy ra mỗi connection là một publisher hoặc consumer riêng; một connection có thể chứa **nhiều channel** và nhiều hoạt động khác nhau. Muốn biết tải chính xác, cần xem tiếp thông tin channel, consumer, queue và metric.

### 3.2. Theo dõi reconnect và sự cố kết nối

Khi một connection mất rồi được mở lại, TCP endpoint và connection record ở broker có thể thay đổi. Một client-provided name ổn định theo **service + instance + vai trò** giúp người vận hành liên hệ connection mới với đúng ứng dụng hoặc pod trong log, trong khi vẫn kiểm tra thời điểm tạo connection để phân biệt các phiên.

Tên trùng nhau **không có nghĩa hai bản ghi là cùng một connection**. Nếu cần định danh chính xác từng phiên, kết hợp nhãn với thời gian kết nối và connection ID/endpoint do broker cung cấp.

### 3.3. Phân biệt publisher và consumer khi tách connection

Một số kiến trúc chủ động dùng connection riêng cho publisher và consumer. Khi đó hậu tố `/publisher` hoặc `/consumer` giúp nhận diện vai trò. Tuy nhiên, **chỉ thêm hậu tố không tự tạo hai connection**: nếu `RabbitTemplate` và `@RabbitListener` dùng chung `CachingConnectionFactory`, chúng có thể chia sẻ connection tùy cấu hình.

### 3.4. Hỗ trợ xử lý vấn đề vận hành cluster

Khi broker có nhiều node, ứng dụng có thể kết nối node A dù queue leader ở node B. Tên connection giúp xác định **client đang nối vào node nào**, còn thông tin queue/leader dùng để chẩn đoán tuyến message giữa node. Không dùng connection name để suy luận nơi lưu trữ hoặc replication của queue.

## 4. Quy tắc đặt tên rõ ràng và an toàn

Một quy ước đủ đơn giản cho nhiều đội:

```text
<service>/<environment>/<instance>/<role>
```

Trong đó:

- **service:** tên ứng dụng hoặc bounded context ổn định, ví dụ `orders-api`.
- **environment:** `local`, `dev`, `staging`, `prod`; tránh nhầm traffic giữa môi trường.
- **instance:** pod name, container ID rút gọn hoặc định danh instance phù hợp; giúp phân biệt các bản chạy cùng service.
- **role:** `publisher`, `consumer`, `mixed` hoặc chức năng riêng nếu thực sự có connection tách biệt.

Ví dụ trong hệ thống xử lý đơn hàng:

| Client | Connection name đề xuất | Đọc được điều gì? |
| --- | --- | --- |
| API nhận đơn | `orders-api/prod/orders-7d9/publisher` | Publisher của một pod ở production |
| Worker gửi email | `email-worker/prod/email-6b2/consumer` | Consumer xử lý email |
| Dịch vụ đồng bộ tồn kho | `inventory-sync/prod/sync-03/mixed` | Instance cùng dùng connection cho publish/consume |
| Chương trình phát thử | `rabbit-demo/local/dev-machine-01/mixed` | Client chỉ phục vụ môi trường local |

**Nguyên tắc thực hành:**

1. **Ngắn, dễ đọc, có quy ước chung.** Giữ vài thành phần ổn định; tránh chuỗi rất dài khiến danh sách quản trị khó quét.
2. **Chỉ đưa thông tin hữu ích để vận hành.** Tên microservice, môi trường, instance, vai trò thường đủ.
3. **Không đưa mật khẩu, token, API key, email cá nhân, nội dung message hoặc thông tin khách hàng** vào tên vì người có quyền xem connection/log có thể đọc được.
4. **Không tạo tên mới cho từng message, request hay job.** Tên gắn với **connection**, nên việc dùng request ID sẽ gây nhầm lẫn và tăng số giá trị metadata không cần thiết.
5. **Cho phép nhiều connection có cùng nhãn khi có lý do.** Tên không được RabbitMQ bảo đảm unique. Nếu cần phân biệt một pool có nhiều physical connections, thêm số thứ tự connection/pool trong phạm vi ứng dụng.
6. **Đặt tên trước khi mở connection.** Trong môi trường autoscaling, lấy `POD_NAME` hoặc instance ID từ cấu hình môi trường và khởi tạo connection theo tên đã tính.

Nếu ứng dụng dùng một connection cho cả publisher và consumer, hãy dùng `/mixed` hoặc bỏ thành phần vai trò, thay vì đánh dấu sai là `/publisher`. Đối với nhiều ứng dụng chia sẻ cùng credential, tên kết nối hỗ trợ quan sát nhưng **không thay thế phân quyền tách biệt theo service**.

## 5. Thiết lập tên với RabbitMQ Java client

RabbitMQ Java client hỗ trợ truyền tên khi **tạo connection** bằng overload `ConnectionFactory.newConnection(String connectionName)`.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class NamedRabbitConnectionDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setPort(5672);
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/orders-prod");

        String instance = System.getenv().getOrDefault(
                "APP_INSTANCE_ID", "local-01");
        String name = "orders-api/prod/" + instance + "/publisher";

        // Tên được cung cấp khi tạo connection vật lý.
        try (Connection connection = factory.newConnection(name);
             Channel channel = connection.createChannel()) {
            byte[] body = "hello from orders-api"
                    .getBytes(StandardCharsets.UTF_8);

            // Minh họa publish tới queue đã được tạo và cấp quyền trước.
            channel.basicPublish("", "orders.demo", null, body);
        }
    }
}
```

**Điều kiện của ví dụ:** broker và vhost đã tồn tại, user có quyền, queue `orders.demo` đã được khai báo; hệ thống thực tế phải xử lý trường hợp không định tuyến được, xác nhận publish và retry. Đoạn mã dùng try-with-resources để đơn giản hóa vòng đời trong chương trình thử nghiệm; **ứng dụng chạy lâu dài nên tái sử dụng connection**, không mở một TCP connection mới cho mỗi message.

Khi đoạn mã tạo connection, Management UI sẽ nhận được client-provided name như `orders-api/prod/local-01/publisher`. Vì ví dụ đóng connection ngay sau khi publish, nó có thể biến mất khỏi danh sách rất nhanh; để quan sát khi thực hành, giữ ứng dụng hoạt động bằng vòng đời ứng dụng phù hợp thay vì chèn sleep vào mã production.

### 5.1. Tên thuộc connection, không thuộc channel

```java
Connection connection = factory.newConnection(
        "orders-api/prod/pod-17/mixed");

Channel publisherChannel = connection.createChannel();
Channel consumerChannel = connection.createChannel();
```

Hai channel đều thuộc **cùng một named connection**. Không thể truyền `connectionName` riêng cho `publisherChannel` và `consumerChannel` bằng cách gọi `createChannel()`. Nếu muốn phân biệt connection theo vai trò, phải cấu hình hai physical connections hoặc ConnectionFactory có vòng đời phù hợp và không nhầm lẫn chúng với channel.

### 5.2. Khi ứng dụng kết nối lại

Nếu chương trình tự tạo `factory.newConnection(name)` sau lỗi, nó phải tiếp tục cung cấp tên ở lần tạo mới. Với client có automatic recovery, cần kiểm tra cơ chế recovery và metadata của đúng phiên bản thư viện đang chạy. Không nên giả định connection name có thể chỉnh trực tiếp sau khi channel đã mở.

Khi xảy ra reconnect, một tên ổn định giúp nhận diện ứng dụng; nhưng những publish chưa có publisher confirm vẫn có thể ở trạng thái không rõ đã được broker tiếp nhận hay chưa. Tên chỉ phục vụ quan sát; **idempotency, publisher confirm, consumer acknowledgement và outbox** giải quyết những vấn đề độ tin cậy riêng.

## 6. Đặt tên connection với Spring AMQP

Trong ứng dụng Spring, `RabbitTemplate` dùng để publish và `@RabbitListener` dùng để consume thường nhận connection từ một Spring AMQP **ConnectionFactory**, ví dụ `CachingConnectionFactory`. Thay vì gọi `newConnection(...)` trực tiếp ở từng phương thức xử lý, hãy cấu hình chiến lược đặt tên ngay tại ConnectionFactory.

Spring AMQP cung cấp **`ConnectionNameStrategy`**. `CachingConnectionFactory` hỗ trợ phương thức **`setConnectionNameStrategy(...)`**, cho phép sinh tên khi tạo physical connection mới. Với Spring Boot sử dụng RabbitMQ auto-configuration, các phiên bản hỗ trợ có thể lấy một bean `ConnectionNameStrategy` từ application context.

### 6.1. Cấu hình tên từ service, environment và instance

Ví dụ Spring Boot:

```java
import org.springframework.amqp.rabbit.connection.ConnectionNameStrategy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitNamingConfiguration {

    @Bean
    ConnectionNameStrategy connectionNameStrategy(
            @Value("${spring.application.name:unknown-app}") String service,
            @Value("${app.environment:local}") String environment,
            @Value("${APP_INSTANCE_ID:local-01}") String instance) {

        // Áp dụng khi Spring AMQP tạo physical connection mới.
        String name = service + "/" + environment + "/"
                + instance + "/mixed";
        return connectionFactory -> name;
    }
}
```

Ví dụ cấu hình ứng dụng:

```yaml
spring:
  application:
    name: orders-api
  rabbitmq:
    addresses: rabbitmq-a.internal:5672,rabbitmq-b.internal:5672
app:
  environment: prod
```

Trong Kubernetes, `APP_INSTANCE_ID` có thể được lấy từ metadata của pod bằng cơ chế cấu hình triển khai phù hợp, ví dụ:

```yaml
# Trích đoạn Deployment, đặt dưới containers[].env:
env:
  - name: APP_INSTANCE_ID
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

Nếu pod mang tên `orders-api-7df9c6d4b8-5ls9`, connection có thể được hiển thị với nhãn:

```text
orders-api/prod/orders-api-7df9c6d4b8-5ls9/mixed
```

**Lưu ý:** đoạn Java chỉ tạo **chiến lược đặt tên**; cấu hình host, credentials, vhost, TLS và publisher confirms vẫn phải do ứng dụng Spring Boot thiết lập. Hỗ trợ tự nhận bean `ConnectionNameStrategy` phụ thuộc phiên bản Spring Boot/Spring AMQP; nếu dự án không tự áp dụng bean này, gắn strategy trực tiếp lên `CachingConnectionFactory` đang được ứng dụng dùng và xác minh bằng Management UI.

### 6.2. Áp dụng trực tiếp trên CachingConnectionFactory

Khi bạn **tự tạo và sở hữu** `CachingConnectionFactory`, có thể cấu hình như sau:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;

CachingConnectionFactory connectionFactory =
        new CachingConnectionFactory("rabbitmq.internal");

connectionFactory.setConnectionNameStrategy(
        factory -> "orders-worker/prod/worker-03/consumer");
```

Đây là đoạn minh họa phần **naming**. Trong ứng dụng thực cần cấu hình user, password/secret, vhost, TLS, port, các endpoint dự phòng và vòng đời bean đúng cách. Nếu Spring Boot đã tạo một `CachingConnectionFactory`, **đừng tạo thêm factory thứ hai chỉ để đặt tên** mà không xem xét cách auto-configuration và dependency injection đang hoạt động.

Đặt chiến lược **trước khi connection vật lý đầu tiên được mở**. Khi dùng `CachingConnectionFactory`, connection được tái sử dụng và nhiều channel có thể cùng nằm trên một connection. Do đó, thêm `RabbitTemplate`, tạo listener mới hoặc thay đổi channel cache không có nghĩa sẽ xuất hiện thêm tên connection mới.

### 6.3. Khi publisher và consumer dùng những connection khác nhau

Giả sử ứng dụng chủ động sử dụng một ConnectionFactory cho publisher và một ConnectionFactory cho consumer. Có thể đặt hai nhãn:

```java
publisherConnectionFactory.setConnectionNameStrategy(
        factory -> "orders-service/prod/pod-18/publisher");

consumerConnectionFactory.setConnectionNameStrategy(
        factory -> "orders-service/prod/pod-18/consumer");
```

Điều kiện là `publisherConnectionFactory` và `consumerConnectionFactory` thực sự là hai instance được cấu hình và quản lý trong ứng dụng. Chỉ khai báo hai biến trỏ tới **cùng một object** sẽ không tạo hai physical connections độc lập. Nếu ứng dụng không phân tách kết nối, đặt `/mixed` cho đúng bản chất là đủ.

Trong hệ thống sản xuất, còn phải hiểu cơ chế cache connection/channel của phiên bản Spring AMQP, các connection phục vụ publisher confirms và listener container; các tên nhìn thấy trên UI phản ánh **physical connections thực tế** chứ không tự tương ứng một-một với số lượng bean hay số listener.

## 7. Quan sát tên trong RabbitMQ Management UI và CLI

### 7.1. Dùng RabbitMQ Management UI

Khi Management Plugin đã bật và tài khoản có quyền xem phù hợp:

1. Mở địa chỉ Management UI của môi trường tương ứng và đăng nhập bằng tài khoản được cấp quyền.
2. Vào mục **Connections**.
3. Tìm connection của ứng dụng trong danh sách; mở chi tiết connection nếu cần.
4. Tìm trường có ý nghĩa **Client-provided name** hoặc thông tin `connection_name` trong **client properties**, tùy phiên bản giao diện.
5. Đối chiếu với `User name`, `Virtual host`, `Node`, `Client host`, `Channels`, trạng thái connection và thời điểm kết nối nếu được hiển thị.

Ví dụ, người vận hành có thể nhìn thấy:

| Trường | Giá trị minh họa |
| --- | --- |
| Client-provided name | `email-worker/prod/pod-email-03/consumer` |
| User | `email_worker_app` |
| Vhost | `/orders-prod` |
| Connected node | `rabbit@rmq-b` |
| Channels | `4` |
| State | `running` |

Tên do client cung cấp giúp **nhận diện**; các thông tin khác giúp **xác minh**. Ví dụ connection có tên `email-worker/...` nhưng lại đăng nhập bằng tài khoản dành cho ứng dụng khác là dấu hiệu cần kiểm tra cấu hình, không phải bằng chứng hai ứng dụng là một.

**Lưu ý về màn hình:** nhãn cột và cách trình bày khác nhau theo RabbitMQ Management version. Có phiên bản hiển thị tên thân thiện ngay trên danh sách, có phiên bản cần mở chi tiết hoặc client properties. Trường `name` nội bộ do broker hiển thị và `client_properties.connection_name` là **hai dữ liệu có ý nghĩa khác nhau**.

### 7.2. Kiểm tra bằng rabbitmqctl

Nếu có quyền vận hành broker, có thể kiểm tra thông tin connections bằng CLI:

```bash
rabbitmqctl list_connections name user vhost peer_host peer_port client_properties
```

Các thuộc tính `client_properties` được RabbitMQ trả về có thể chứa `connection_name`. Dữ liệu đầu ra được định dạng khác nhau theo phiên bản và công cụ; không nên viết parser phụ thuộc tuyệt đối vào cách xuống dòng của CLI.

Khi chẩn đoán cluster, chạy lệnh bằng môi trường vận hành phù hợp và đối chiếu node đang giữ kết nối. Một kết quả liệt kê connection hiện tại **không phải lịch sử tất cả connection đã đóng**.

### 7.3. Quan sát qua HTTP Management API

RabbitMQ Management HTTP API cung cấp endpoint lấy thông tin connection hiện tại, ví dụ:

```http
GET /api/connections
```

Trong phản hồi JSON, một connection có thể chứa metadata theo cấu trúc tương tự:

```json
{
  "name": "10.1.2.3:51248 -> 10.1.5.6:5672",
  "user": "orders_app",
  "vhost": "/orders-prod",
  "client_properties": {
    "connection_name": "orders-api/prod/pod-17/mixed"
  }
}
```

Đây là **ví dụ rút gọn** nhằm giải thích quan hệ giữa `name` do broker hiển thị và `connection_name` do client cung cấp, không phải đặc tả toàn bộ phản hồi API. Management API cần xác thực và phân quyền; không đưa credential hoặc bản dump client properties nhạy cảm vào log công khai.

### 7.4. Kết hợp tên với metric thay vì chỉ đọc tên

Tên connection chỉ trả lời **ai đang mở connection**. Để chẩn đoán các vấn đề nhắn tin bất đồng bộ, cần phối hợp:

| Câu hỏi | Nguồn dữ liệu cần xem |
| --- | --- |
| Ứng dụng nào đang tạo nhiều connections? | Client-provided name, connection count, node, thời điểm kết nối |
| Ứng dụng nào giữ nhiều channels? | Connection details và channel count |
| Publisher có gặp lỗi publish không? | Publisher confirms/nacks, returns, timeout, log ứng dụng |
| Consumer xử lý chậm hay bị nghẽn? | Queue `ready`, `unacked`, deliver/ack rate, consumer count, thời gian xử lý |
| Connection có bị ngắt liên tục? | Created/closed connections, reconnect log, broker alarms, network |
| Vì sao ứng dụng đã publish nhưng job chưa hoàn thành? | Exchange routing, queue backlog, DLQ, consumer errors, trạng thái nghiệp vụ |

Không dùng tên connection để suy ra rằng một message **đã được ghi bền vững**, **đã được routing đến queue**, **đã được consumer ack** hay **đã xử lý nghiệp vụ thành công**. Những việc đó cần publisher confirms, returns, consumer acknowledgements, logging/tracing và trạng thái nghiệp vụ tương ứng.

## 8. Các lỗi thường gặp khi triển khai connection naming

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Connection không có tên dễ nhận diện | Ứng dụng chưa truyền client-provided name; strategy chưa được áp dụng | Kiểm tra `newConnection(name)` hoặc `setConnectionNameStrategy`, khởi tạo connection mới và đọc client properties |
| Cập nhật cấu hình nhưng UI vẫn hiển thị tên cũ | Connection vật lý đang được cache hoặc chưa reconnect | Xác minh vòng đời connection, chỉ áp dụng tên mới khi mở connection mới |
| Tên của mọi pod giống nhau | Thiếu hoặc không lấy được instance ID | Inject pod/instance identifier đúng từ môi trường triển khai |
| Một ứng dụng có nhiều connection cùng tên | Có nhiều physical connections hoặc reconnect; tên không bắt buộc unique | Xem endpoint, thời điểm kết nối; thêm suffix cho pool nếu cần |
| Không thấy connection của worker | Worker chưa khởi tạo kết nối, đang lỗi xác thực hoặc kết nối sang cluster/vhost khác | Kiểm tra cấu hình host/vhost, credentials, log và trạng thái kết nối |
| Tên ghi `/publisher` nhưng UI thấy nhiều consumer channels | Publisher và consumer dùng chung ConnectionFactory | Dùng tên `/mixed` hoặc tách connection thực sự theo yêu cầu |
| Cấu hình Spring không có hiệu lực | Bean strategy không được factory thực dùng; có nhiều factory; bean tạo sau khi connection mở | Xác định ConnectionFactory nào đang được inject và áp dụng strategy trước lần connect đầu |
| Tên chứa token hoặc dữ liệu người dùng | Lấy nhầm metadata động/sensitive làm nhãn | Sửa quy ước đặt tên, ngăn ghi bí mật và luân chuyển secret nếu đã lộ |

### 8.1. Lỗi kiến trúc: mở một connection cho mỗi message

Trong Java client, đoạn mã kiểu sau nên tránh ở các ứng dụng có tải thường xuyên:

```java
for (String payload : messages) {
    try (Connection conn = factory.newConnection("orders-api/prod/pod-1")) {
        try (Channel ch = conn.createChannel()) {
            ch.basicPublish("", "orders.events", null, payload.getBytes());
        }
    }
}
```

Mỗi lần lặp thiết lập và đóng connection gây chi phí handshake, socket và tài nguyên broker. Dù tất cả connection mang cùng tên, nguyên nhân tải lớn là **vòng đời connection không phù hợp**, không phải do thiếu một nhãn duy nhất. Hãy tái sử dụng connection, quản lý channel đúng cách và sử dụng connection pooling/caching của Spring AMQP khi phù hợp. Đoạn mã trên chỉ minh họa **anti-pattern**, không áp dụng trực tiếp.

### 8.2. Lỗi quan sát: nhầm tên với danh tính được broker tin cậy

Không triển khai quy tắc bảo mật kiểu “cho phép ghi exchange nếu client-provided name bắt đầu bằng `payment-service`”. Một client có credential hợp lệ nhưng không thuộc service đó vẫn có thể tự khai tên như vậy. Hãy cấp quyền theo RabbitMQ user/vhost/permissions, cách ly tài khoản theo ứng dụng và sử dụng TLS/xác thực để bảo vệ đường truyền.

## 9. Tình huống chẩn đoán minh họa

Giả sử cluster RabbitMQ phục vụ ba nhóm:

- `orders-api`: 6 pod, mỗi pod nên mở một số ít connection dài hạn để phát sự kiện `order.created`.
- `email-worker`: 4 pod, dùng queue riêng để nhận thông điệp email; mỗi worker cần theo dõi trạng thái xử lý và ack.
- `report-service`: 2 pod, xuất báo cáo PDF từ queue công việc.

Sau khi triển khai phiên bản mới, Management UI báo tổng connection tăng từ khoảng 12 lên hơn 200. Nếu đã dùng naming convention, người vận hành phát hiện phần lớn connection mới mang nhãn `report-service/prod/report-02/mixed`.

Các bước chẩn đoán:

1. **Xác định owner:** nhóm connection có prefix `report-service` và instance `report-02`, đối chiếu deployment/version vừa cập nhật.
2. **Kiểm tra connections/channels:** xem chúng liên tục mở rồi đóng hay ở trạng thái chạy lâu; xem số channel và thời điểm kết nối.
3. **Kiểm tra mã tạo connection:** tìm nơi tạo `ConnectionFactory.newConnection(...)` trong mỗi job hoặc nơi tạo thêm `CachingConnectionFactory` trong mỗi lần xử lý, nếu có.
4. **Sửa vòng đời:** tái sử dụng ConnectionFactory và connection theo mô hình ứng dụng, để channel/consumer được quản lý đúng cách.
5. **Xác nhận cải thiện:** so sánh connection count, số lần reconnect, broker CPU/flow control, queue backlog và thời gian hoàn tất báo cáo.

**Ý nghĩa:** tên connection làm giảm thời gian khoanh vùng service/instance, nhưng việc tối ưu vẫn dựa trên metric và thiết kế connection/channel. Nếu chỉ đổi tên từ `report-02` sang `report-main`, số connection và chi phí tài nguyên **không giảm**.

## 10. Kiểm tra lại trong môi trường phát triển

Có thể thực hành với một RabbitMQ broker đang bật Management UI và một ứng dụng Java hoặc Spring Boot:

1. Đặt tên như `orders-demo/local/<instance>/mixed` trong mã hoặc bean `ConnectionNameStrategy`.
2. Chạy ứng dụng có giữ **physical connection** mở đủ lâu để quan sát; đăng nhập Management UI và mở **Connections**.
3. Tìm client-provided name hoặc `client_properties.connection_name`; xác minh đúng user/vhost/node của connection.
4. Mở thêm channel trên cùng connection, kiểm tra connection name **không đổi** mặc dù số channel có thể tăng.
5. Đóng ứng dụng/connection rồi khởi động lại với instance ID khác; quan sát một phiên connection mới có nhãn mới, không lẫn với phiên cũ.
6. Thử một connection không đặt tên để so sánh trải nghiệm chẩn đoán bằng IP/cổng, user và vhost.
7. Với Spring AMQP, kiểm tra số lượng connection thực tế trước khi nghĩ rằng số listener hoặc số `RabbitTemplate` quyết định số TCP connections.

Khi thử nghiệm với tên chứa ký tự `/`, khoảng trắng hoặc ký tự đặc biệt, ưu tiên nhãn đơn giản và ổn định. Nếu đưa client-provided name vào URL của Management API hoặc công cụ tự viết, cần URL-encode đúng theo giao diện đang dùng; không ghép chuỗi URL tùy tiện. Đừng đặt tên mới liên tục để thay thế cơ chế tracing request/message.

### Bài tập tự kiểm tra

**Bài 1.** Một service có hai pod `a` và `b`, mỗi pod có hai AMQP channel. Nếu mỗi pod chỉ có một physical connection thì Management UI thường có bao nhiêu connection? Có bao nhiêu client-provided name? **Gợi ý:** tên áp dụng theo connection; mỗi connection có thể chứa nhiều channel.

**Bài 2.** Consumer xử lý message và không gửi ack do bị lỗi. Việc đổi tên connection có làm message được ack không? Giải thích sự khác nhau giữa metadata connection và consumer acknowledgement.

**Bài 3.** Một nhóm dùng tên `customer@example.com/order-1234`. Chỉ ra hai vấn đề về bảo mật và quan sát, rồi đề xuất tên thay thế.

**Bài 4.** Spring Boot có `RabbitTemplate` và ba `@RabbitListener`. Ứng dụng đang dùng chung một `CachingConnectionFactory`. Có nên cấu hình bốn tên khác nhau không? Trong trường hợp nào cần tách physical connections?

## 11. Ghi nhớ khi vận hành

**Client-provided connection name** là nhãn do ứng dụng khai báo khi mở AMQP connection, giúp người quản trị nhận biết **service, môi trường, instance và vai trò** trong RabbitMQ Management, CLI hoặc Management API. Với Java client, đặt tên khi `newConnection(name)`; với Spring AMQP, dùng `ConnectionNameStrategy` trên ConnectionFactory mà ứng dụng thực sự sử dụng.

Nhãn này **không thay đổi routing, durability, permission hay acknowledgement**, và **không bảo đảm tính duy nhất**. Vận hành đáng tin cậy cần kết hợp tên với user/vhost/connection details, trạng thái queue, publisher confirms, consumer acknowledgements, chính sách retry/dead-letter, quan sát cluster và quản trị credential đúng cách.
