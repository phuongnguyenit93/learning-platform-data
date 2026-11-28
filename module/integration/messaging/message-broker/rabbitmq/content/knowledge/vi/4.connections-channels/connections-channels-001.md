# Thiết lập kết nối RabbitMQ bằng URI và danh sách địa chỉ broker

## 1. Vì sao phải cấu hình kết nối trước khi publish và consume?

Trong hệ thống nhắn tin bất đồng bộ dùng RabbitMQ, publisher và consumer phải tạo **connection** tới broker trước khi mở **channel** để gửi hoặc nhận message. RabbitMQ hỗ trợ exchange, queue, binding và routing; tuy nhiên, nếu cấu hình sai địa chỉ broker, virtual host, thông tin xác thực hoặc TLS thì ứng dụng sẽ không thể đến bước thao tác trên những tài nguyên đó.

Bài học thuộc chương **Kết nối và channel** tập trung hai cách thiết lập endpoint của RabbitMQ trong ứng dụng Java hoặc Spring AMQP:

1. **URI AMQP**: gom giao thức, tên máy chủ, cổng, thông tin đăng nhập và virtual host trong một chuỗi cấu hình.
2. **Danh sách địa chỉ broker**: cung cấp nhiều endpoint để RabbitMQ Java Client thử kết nối khi có node không khả dụng, thường gặp ở cụm RabbitMQ.

Hai cách có thể dùng riêng hoặc kết hợp, nhưng cần hiểu rõ thuộc tính nào áp dụng chung cho connection và thuộc tính nào chỉ chọn **node đích**.

### Mô hình kết nối

```mermaid
flowchart LR
    APP["Ứng dụng Java / Spring AMQP"]
    C["TCP connection<br/>AMQP 0-9-1, optional TLS"]
    N1["RabbitMQ node A"]
    N2["RabbitMQ node B"]
    N3["RabbitMQ node C"]
    V["Vhost: orders"]
    CH["Channel #1: publish<br/>Channel #2: consume"]
    APP -->|"URI hoặc danh sách địa chỉ"| C
    C -->|"Một endpoint được chọn"| N1
    N1 -.->|"Các node cùng cluster"| N2
    N2 -.-> N3
    N1 --> V
    V --> CH
```

Một connection kết nối qua một node tại một thời điểm. **Channel** là luồng logic chạy trên connection đó; có thể mở nhiều channel trên một TCP connection để thực hiện các thao tác AMQP. Đặt nhiều địa chỉ trong cấu hình **không có nghĩa** một connection tự động đồng thời kết nối đến tất cả node.

## 2. Phân biệt connection, channel, vhost và node

| Khái niệm | Vai trò | Điều quan trọng khi cấu hình |
|---|---|---|
| Broker/node | Tiến trình RabbitMQ nhận kết nối AMQP. | Hostname/IP, cổng lắng nghe, tình trạng mạng và TLS. |
| Connection | Kết nối TCP lâu dài giữa ứng dụng và một node RabbitMQ; có thể được bọc TLS. | Xác thực, chọn vhost, heartbeat, timeout, automatic recovery. |
| Channel | Phiên AMQP logic được multiplex trên connection. | Publish, consume, confirm, ack; không chia sẻ một channel tùy tiện giữa các luồng. |
| Virtual host (vhost) | Không gian logic cho exchange, queue, binding và quyền. | Người dùng phải có quyền trên đúng vhost; cùng tên queue ở vhost khác là tài nguyên khác. |
| Cluster | Nhiều RabbitMQ node cùng tham gia một cụm. | Danh sách địa chỉ giúp chọn điểm kết nối; độ bền và sẵn sàng còn phụ thuộc loại queue, quorum và trạng thái cluster. |

**Ví dụ:** Ứng dụng gửi message tới `orders.events` thuộc vhost `orders`. Nếu connection được thiết lập nhầm vào vhost `/`, một exchange cùng tên ở vhost đó sẽ là **exchange khác**; nếu không tồn tại, thao tác publish có thể làm đóng channel do lỗi giao thức.

Connection thường được giữ lâu và tái sử dụng. Mở connection mới cho **mỗi message** tạo thêm TCP handshake, xác thực, tài nguyên broker và chi phí điều phối. Channel rẻ hơn connection nhưng cũng có chi phí; số channel và consumer cần được quản lý hợp lý.

## 3. Cấu trúc URI AMQP

### 3.1. Cú pháp và các phần của URI

URI phổ biến cho giao thức AMQP 0-9-1 có dạng:

```text
amqp://username:password@hostname:5672/vhost
amqps://username:password@hostname:5671/vhost
```

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Scheme | `amqp://` | AMQP qua TCP không TLS theo mặc định; thường dùng cổng 5672. |
| Scheme | `amqps://` | AMQP qua TLS; thường dùng cổng 5671. |
| Username | `order_app` | Tài khoản xác thực với RabbitMQ. |
| Password | `<password>` | Mật khẩu; phải được quản lý như secret, không ghi trực tiếp vào Git. |
| Hostname | `rabbitmq.internal` | Endpoint mà client kết nối qua DNS hoặc IP. |
| Port | `5672` hoặc `5671` | Cổng AMQP; khác với cổng Management UI `15672`. |
| Vhost path | `/orders` | Vhost tên `orders` trong ví dụ; các ký tự đặc biệt phải URI-encode. |

Một URI có thể không chỉ rõ port, credentials hoặc vhost; client áp dụng giá trị mặc định theo quy tắc URI và cấu hình client. Trong ứng dụng thật nên chỉ rõ các giá trị thiết yếu và xác minh vhost/port đang sử dụng, đặc biệt khi chuyển từ máy local sang cluster.

**Ví dụ dùng để học cú pháp** (các hostname và secret chỉ là minh họa):

```text
amqp://order_app:example-secret@rabbitmq.internal:5672/orders
amqps://order_app:example-secret@rabbitmq.internal:5671/orders
```

Khi ứng dụng dùng RabbitMQ Management UI trên `http://localhost:15672`, địa chỉ đó dành cho **giao diện/API quản trị**; Java AMQP client cần kết nối đến cổng giao thức như `5672` hoặc `5671`, không dùng `15672`.

### 3.2. Cách biểu diễn vhost trong URI

Phần sau dấu gạch chéo đầu tiên trong URI biểu diễn tên vhost đã được URL-encode. Đây là nguồn lỗi phổ biến:

| Vhost thực tế | Phần path trong URI | URI minh họa |
|---|---|---|
| `/` | `/%2F` | `amqp://localhost:5672/%2F` |
| `orders` | `/orders` | `amqp://localhost:5672/orders` |
| `team/orders` | `/team%2Forders` | `amqp://localhost:5672/team%2Forders` |
| `team dev` | `/team%20dev` | `amqp://localhost:5672/team%20dev` |

**Chú ý:** vhost mặc định có tên thật là `/`, nên biểu diễn rõ ràng bằng `/%2F` thay vì gõ `//`. Khi bỏ hẳn path, URI theo đặc tả AMQP có thể dùng vhost mặc định; tuy nhiên trong các môi trường khác nhau nên truyền vhost tường minh để tránh nhầm lẫn.

Username và password cũng phải percent-encode các ký tự có ý nghĩa đặc biệt trong URI, ví dụ `@` thành `%40`, dấu `:` thành `%3A`, ký tự `/` thành `%2F`. Tránh tự ghép URI từ chuỗi thô chứa secret; nếu có thể, hãy dùng cấu hình riêng cho host, username, password và vhost hoặc công cụ tạo URI đã escape đúng.

### 3.3. URI không thay thế cấu hình mạng và quyền

Chuỗi URI hợp lệ về mặt cú pháp vẫn có thể kết nối thất bại vì:

- DNS không phân giải được hostname, firewall chặn cổng, broker chưa lắng nghe hoặc endpoint sai.
- User không tồn tại, mật khẩu sai, cơ chế xác thực không phù hợp.
- User chưa được cấp quyền trên vhost chỉ định; vhost chưa được tạo.
- Client chọn `amqps://` nhưng endpoint chỉ lắng nghe AMQP không TLS, hoặc ngược lại.
- Chứng chỉ TLS không được tin cậy, hostname không khớp chứng chỉ hoặc chuỗi chứng chỉ thiếu thành phần.

URI chỉ mô tả **cách kết nối**; nó không tạo vhost hay cấp quyền. Việc khai báo exchange/queue/binding là bước khác, được thực hiện sau khi kết nối thành công và mở channel.

## 4. Java Client: tạo connection từ URI

Trong RabbitMQ Java Client, `com.rabbitmq.client.ConnectionFactory` có phương thức `setUri(...)` để đọc cấu hình kết nối từ chuỗi AMQP URI. Mã sau dùng biến môi trường để tránh ghi secret vào source.

### 4.1. Ví dụ Java hoàn chỉnh

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ConnectRabbitMqByUri {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Thiếu biến môi trường RABBITMQ_URI"
            );
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(10_000);  // thời gian kết nối: ms
        factory.setRequestedHeartbeat(30);     // giây; broker cùng đàm phán
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000); // ms

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            System.out.println("Kết nối RabbitMQ thành công");
            System.out.println("Channel đang mở: " + channel.isOpen());
            // Sau đây mới thực hiện exchangeDeclare/basicPublish/basicConsume...
        }
    }
}
```

Ví dụ chạy local với một vhost `/` và tài khoản đã được cấp quyền có thể đặt biến môi trường tương tự:

```powershell
$env:RABBITMQ_URI = "amqp://lab_user:local-only-password@localhost:5672/%2F"
```

Đối với Linux/macOS, có thể dùng cú pháp shell tương ứng:

```bash
export RABBITMQ_URI='amqp://lab_user:local-only-password@localhost:5672/%2F'
```

**Lưu ý bảo mật:** đây là chuỗi minh họa, không phải tài khoản mặc định đã được tạo sẵn. Đưa password trực tiếp vào dòng lệnh có thể bị lưu trong shell history; với môi trường thật hãy sử dụng trình quản lý secrets hoặc cơ chế cấp biến môi trường an toàn của nền tảng triển khai. Không in URI ra log vì nó có thể chứa mật khẩu.

### 4.2. Thứ tự cấu hình trong `ConnectionFactory`

Khi gọi `factory.setUri(uri)`, client áp dụng thông tin host, port, user, password, vhost và scheme TLS theo URI. Sau đó có thể đặt **những tham số không nằm trong URI** như connect timeout, heartbeat hoặc recovery.

Nếu vừa gọi `setUri` vừa gọi `setHost`, `setPort`, `setVirtualHost` hay `setUsername`, các lời gọi có thể ghi đè lên nhau theo thứ tự. Vì vậy hãy chọn một nguồn cấu hình rõ ràng, và chỉ đặt lại một thuộc tính khi chủ động muốn override nó. Để kết nối tới nhiều node, phần tiếp theo sử dụng danh sách `Address` làm ứng viên endpoint.

### 4.3. Vòng đời connection và channel

```mermaid
sequenceDiagram
    participant A as Java application
    participant F as ConnectionFactory
    participant R as RabbitMQ broker
    A->>F: setUri, timeout, heartbeat
    A->>F: newConnection()
    F->>R: TCP connect (+ TLS nếu amqps)
    R-->>F: AMQP handshake, authentication, vhost
    F-->>A: Connection
    A->>R: createChannel()
    R-->>A: Channel ready
    A->>R: basic.publish / basic.consume
    A->>R: close Channel và Connection
```

Với ứng dụng dài hạn, connection thường được quản lý ở mức service hoặc connection pool/framework, trong khi channel được phân bổ theo nhu cầu publish/consume. Đoạn ví dụ dùng `try-with-resources` để kiểm chứng kết nối một lần rồi đóng lại, không phải kiến trúc của một consumer chạy liên tục.

## 5. Kết nối bằng danh sách địa chỉ broker

### 5.1. Khi nào cần nhiều địa chỉ?

Trong môi trường production, RabbitMQ có thể chạy thành **cluster** với các node:

```text
rmq-a.internal:5672
rmq-b.internal:5672
rmq-c.internal:5672
```

Nếu ứng dụng chỉ trỏ đến `rmq-a.internal`, việc node đó tạm dừng sẽ làm các kết nối mới thất bại dù node khác trong cụm còn hoạt động. RabbitMQ Java Client cho phép truyền **`List<Address>`** vào `ConnectionFactory.newConnection(...)`, để client thử các endpoint khi xây dựng connection.

```mermaid
flowchart TB
    START["Ứng dụng cần mở connection"]
    LIST["Danh sách endpoint<br/>rmq-a / rmq-b / rmq-c"]
    TRY{"Một endpoint<br/>kết nối được?"}
    CONN["Connection tới một node"]
    FAIL["Không kết nối được endpoint nào<br/>→ xử lý lỗi / retry"]
    START --> LIST --> TRY
    TRY -->|Có| CONN
    TRY -->|Không, còn ứng viên| TRY
    TRY -->|Đã thử hết| FAIL
```

**Đây là cơ chế chọn/khôi phục endpoint cho connection**, không phải cơ chế fanout message hoặc tự nhân bản message giữa node. Một connection được mở tới **một node** đã kết nối thành công; ứng dụng vẫn publish/consume qua channel trên connection đó. Quorum queue, replication và tính sẵn sàng của dữ liệu được quyết định bởi thiết kế queue và trạng thái cluster, không chỉ bởi số phần tử trong danh sách địa chỉ.

### 5.2. Java: `newConnection(List<Address>)`

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public class ConnectRabbitMqCluster {
    public static void main(String[] args) throws Exception {
        String username = System.getenv("RABBITMQ_USERNAME");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException("Thiếu RabbitMQ credentials");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(username);
        factory.setPassword(password);
        factory.setVirtualHost("orders");
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        List<Address> brokers = List.of(
            new Address("rmq-a.internal", 5672),
            new Address("rmq-b.internal", 5672),
            new Address("rmq-c.internal", 5672)
        );

        try (Connection connection = factory.newConnection(brokers);
             Channel channel = connection.createChannel()) {
            System.out.println("Kết nối thành công, channel=" + channel.isOpen());
            // Thực hiện công việc AMQP tại đây.
        }
    }
}
```

Đoạn code này giả định các node **thuộc cùng cluster**, dùng cùng vhost `orders`, cơ chế xác thực và bộ quyền tương thích, đều lắng nghe AMQP trên `5672`. Tên node là ví dụ, không phải hostname có thể truy cập trực tiếp ngoài môi trường đã cấu hình. Nếu dùng TLS, cần cấu hình SSL/TLS tương ứng cho factory và địa chỉ `5671` (hoặc cổng TLS do hệ thống cấp), đồng thời xác minh chứng chỉ.

Danh sách địa chỉ có thể được quản lý bằng cấu hình triển khai thay vì hardcode. Các node có thể không được thử theo đúng thứ tự khai báo, tùy Java Client và address resolver; không nên dùng thứ tự danh sách như một bảo đảm ưu tiên node. Ứng dụng phải xử lý trường hợp **không endpoint nào kết nối được**.

### 5.3. Kết hợp URI với danh sách địa chỉ

Có thể dùng URI để khai báo **thông tin dùng chung** (scheme/TLS, credentials, vhost) rồi truyền danh sách địa chỉ để chọn endpoint, ví dụ:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public class ConnectWithUriAndAddresses {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri); // user, password, vhost và TLS từ URI
        factory.setRequestedHeartbeat(30);

        List<Address> addresses = List.of(
            new Address("rmq-a.internal", 5671),
            new Address("rmq-b.internal", 5671),
            new Address("rmq-c.internal", 5671)
        );

        try (Connection connection = factory.newConnection(addresses)) {
            System.out.println("Connected: " + connection.isOpen());
        }
    }
}
```

Cho ví dụ kết hợp trên, `RABBITMQ_URI` có thể là URI **`amqps://`** với thông tin đăng nhập và vhost phù hợp, chẳng hạn `amqps://order_app:...@rmq-a.internal:5671/orders`. Những hostname trong `List<Address>` là **endpoint thực tế được thử** khi gọi overload `newConnection(addresses)`; địa chỉ host trong URI không còn là nguồn chọn endpoint của lần kết nối đó. Vì vậy cần giữ đồng nhất **scheme/cổng**, vhost, certificate hostname, credentials và quyền trên các node.

Không biến danh sách nhiều node thành một chuỗi `amqp://host1,host2:5672/...` rồi giả định AMQP URI chuẩn hỗ trợ cú pháp đó. Với Java Client, sử dụng đúng API danh sách `Address`, `AddressResolver` phù hợp hoặc điểm vào cân bằng tải do hạ tầng cung cấp.

### 5.4. Danh sách node khác gì load balancer và DNS?

| Cách chọn điểm kết nối | Ứng dụng biết gì? | Ưu điểm | Điểm cần chú ý |
|---|---|---|---|
| Một URI tới một node | Một hostname và một port. | Cấu hình đơn giản. | Node đích lỗi có thể khiến ứng dụng mất khả năng mở kết nối. |
| `List<Address>` | Nhiều hostname/port của các broker. | Client thử ứng viên khác khi thiết lập hoặc khôi phục kết nối. | Cần cập nhật danh sách khi cluster đổi node; không tự cân bằng message. |
| Một hostname của TCP load balancer | Một điểm vào ổn định. | Hạ tầng chọn backend, đơn giản hóa cấu hình client. | Cần health checks, TCP/TLS và thời gian timeout thích hợp; không bảo đảm thông điệp đã publish được xử lý. |
| DNS có nhiều IP | Một hostname ánh xạ nhiều địa chỉ. | Giảm hardcode node. | Hành vi lựa chọn/cache địa chỉ phụ thuộc DNS, JVM và address resolver; cần thiết kế retry. |

Khi triển khai một cluster RabbitMQ, không nhất thiết phải liệt kê mọi node trong ứng dụng nếu có load balancer hoặc cơ chế service discovery đã được thiết kế tốt. Chọn giải pháp phù hợp với hạ tầng và kiểm thử thực tế tình huống node/đường mạng gặp sự cố.

## 6. Spring Boot và Spring AMQP

Spring AMQP sử dụng `CachingConnectionFactory` để quản lý và tái sử dụng kết nối/channel cho `RabbitTemplate` và listener container. Trong ứng dụng Spring Boot, phần lớn cấu hình có thể đặt trong `application.yml` rồi inject bằng biến môi trường hoặc trình quản lý secrets.

### 6.1. Một endpoint qua URI

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_URI}
    requested-heartbeat: 30s
    connection-timeout: 10s
```

Ví dụ biến môi trường `RABBITMQ_URI`: `amqp://order_app:<encoded-password>@rabbitmq.internal:5672/orders`. Spring Boot sử dụng địa chỉ trong cấu hình để thiết lập connection factory. Khi dùng URI có user/password/vhost, không nên cấu hình các giá trị mâu thuẫn ở các thuộc tính khác; kiểm tra quy tắc ưu tiên của phiên bản Spring Boot đang sử dụng.

Nếu không muốn chứa password trong URI, có thể cấu hình tách biệt:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders
    requested-heartbeat: 30s
    connection-timeout: 10s
```

Các placeholder phải được môi trường cung cấp thực tế. Tránh commit password hoặc file `.env` chứa secret vào Git.

### 6.2. Nhiều địa chỉ trong Spring Boot

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders
    requested-heartbeat: 30s
    connection-timeout: 10s
```

Trong trường hợp này, `addresses` chỉ định **các host:port được thử**, còn username, password và vhost là cấu hình chung. Các tên host ở ví dụ cần được thay bằng địa chỉ được cấp cho môi trường thật.

Khi ứng dụng sử dụng TLS, cần chuyển sang endpoint TLS và cấu hình SSL, truststore/CA và hostname verification phù hợp phiên bản Spring Boot/Spring AMQP. **Không chỉ đổi port 5672 thành 5671 rồi kỳ vọng tự có TLS** khi cấu hình đang dùng danh sách `host:port` thuần túy.

### 6.3. Từ connection tới publisher và consumer

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String jsonPayload) {
        rabbitTemplate.convertAndSend(
            "orders.events", "orders.created", jsonPayload
        );
    }
}
```

`RabbitTemplate` sử dụng connection factory đã cấu hình. Để sử dụng Java object thay JSON string, cần cấu hình message converter thích hợp; ví dụ chỉ cho thấy cấu hình endpoint được tái sử dụng khi gửi. **Publisher confirm** và **return callback** phải được cấu hình/kiểm tra riêng nếu yêu cầu biết broker nhận và route message; việc kết nối được không chứng minh message đã đến queue hoặc consumer xử lý xong.

Consumer khai báo bằng `@RabbitListener(queues = "orders.created.q")` cũng dùng connection factory tương ứng. Nếu muốn kiểm soát ack thủ công, phải cấu hình listener/container và acknowledgement mode theo thiết kế; không liên quan trực tiếp đến cú pháp URI hay danh sách địa chỉ broker.

## 7. Heartbeat, timeout và automatic recovery

Một cấu hình endpoint tốt cần đi kèm chiến lược phát hiện và xử lý mất kết nối.

| Tham số | Ví dụ Java Client | Ý nghĩa | Lưu ý |
|---|---|---|---|
| Connection timeout | `setConnectionTimeout(10_000)` | Thời gian tối đa chờ kết nối TCP, đơn vị ms. | Không phải timeout xử lý nghiệp vụ hay timeout confirm. |
| Requested heartbeat | `setRequestedHeartbeat(30)` | Chu kỳ heartbeat **đàm phán** giữa client và broker, đơn vị giây. | Giúp phát hiện kết nối chết; giá trị hiệu lực phụ thuộc thỏa thuận với broker. |
| Automatic recovery | `setAutomaticRecoveryEnabled(true)` | Client cố gắng khôi phục connection/channel sau những tình huống lỗi kết nối được hỗ trợ. | Không bảo đảm message chưa confirm đã được broker nhận. |
| Network recovery interval | `setNetworkRecoveryInterval(5_000)` | Khoảng cách giữa các lần thử kết nối lại theo cơ chế recovery, đơn vị ms. | Cần cân nhắc quy mô fleet để tránh dồn tải khi toàn cụm phục hồi. |
| Topology recovery | `setTopologyRecoveryEnabled(true)` | Khôi phục một số khai báo topology/consumer do connection đã theo dõi khi phục hồi, nếu hỗ trợ. | Không thay thế quản lý topology và schema migration. |

Các giá trị là ví dụ có thể điều chỉnh theo mạng, broker, quy mô hệ thống và phiên bản client. Heartbeat quá ngắn trong môi trường thường xuyên nghẽn hoặc tạm dừng JVM có thể gây false positive; heartbeat quá dài làm chậm phát hiện sự cố.

### 7.1. Khi một node đang kết nối bị tắt

Chuỗi sự kiện thường là:

```mermaid
sequenceDiagram
    participant App as Java publisher/consumer
    participant A as RabbitMQ node A
    participant B as RabbitMQ node B
    App->>A: Connection đang hoạt động
    A--xApp: Node A dừng hoặc mạng lỗi
    Note over App: Client nhận lỗi hoặc heartbeat timeout
    App->>B: Thử phục hồi qua endpoint còn khả dụng
    B-->>App: AMQP connection mới
    Note over App: Khôi phục trạng thái được hỗ trợ
    App->>B: Tiếp tục publish/consume sau recovery
```

**Quan trọng:** mất connection có thể xảy ra đúng lúc publish vừa gửi hoặc consumer vừa ack. Publisher không nên suy luận *mọi message chưa confirm đều chưa đến broker*. Một số message đã vào queue nhưng confirm bị mất, nên gửi lại có thể tạo trùng. Consumer có thể hoàn tất transaction nhưng ack không đến broker; message sẽ có thể được giao lại. Thiết kế hệ thống tin cậy cần:

- Publisher confirms và cách xử lý kết quả không chắc chắn khi timeout/mất mạng.
- Consumer manual acknowledgement sau khi xử lý/commit và idempotency dựa trên event ID.
- Retry có giới hạn, dead-letter khi cần, và cơ chế kiểm soát số message đang xử lý như prefetch/backpressure.
- Theo dõi queue, connections, channels và hoạt động của cluster, kể cả quorum queue khi sử dụng.

Automatic recovery giúp **thiết lập lại transport và trạng thái client được hỗ trợ**. Nó không tự giải quyết transaction nghiệp vụ, message trùng hoặc mất kết quả của một publish chưa xác nhận.

### 7.2. Khi broker vẫn sống nhưng ứng dụng dùng sai channel

Một connection thành công không ngăn được lỗi channel như `NOT_FOUND` khi publish tới exchange không tồn tại hoặc `PRECONDITION_FAILED` khi khai báo queue với thuộc tính không tương đương. Các lỗi do thao tác giao thức/lỗi ứng dụng này cần được phân biệt với mất TCP connection. Tự reconnect vô hạn không giải quyết được cấu hình topology sai.

## 8. Bảo mật: URI, TLS và quyền truy cập

### 8.1. Không đưa credentials vào log

URI có thể chứa nguyên username và password. Các hành động sau có nguy cơ làm lộ secret: commit `application.yml` chứa mật khẩu, in toàn bộ URI khi debug, truyền secret ở command line, ghi vào exception/log hoặc gửi cấu hình qua kênh không an toàn.

Biện pháp phù hợp:

1. Dùng secrets manager, cơ chế secret injection hoặc biến môi trường được quản lý.
2. Hạn chế quyền đọc cấu hình và log; không ghi mật khẩu ra log kể cả khi kết nối thất bại.
3. Phân quyền RabbitMQ theo nguyên tắc tối thiểu: **configure**, **write**, **read** trong vhost phù hợp.
4. Tách tài khoản phục vụ ứng dụng khỏi tài khoản quản trị broker khi có thể.
5. Định kỳ luân chuyển credentials và xác minh ứng dụng có thể reconnect với secret mới.

Tài khoản `guest` mặc định trong RabbitMQ thường chỉ được dùng từ loopback theo cấu hình mặc định. Không coi `guest/guest` là tài khoản production hoặc cách kết nối đến cluster từ xa.

### 8.2. TLS và `amqps`

`amqps://` yêu cầu kết nối AMQP qua TLS tới một endpoint có cấu hình TLS. Để bảo vệ dữ liệu **và xác thực đúng broker**, cần cấu hình:

- Broker có listener TLS, certificate và private key hợp lệ.
- Client tin cậy certificate authority/truststore thích hợp.
- Hostname verification đúng với tên DNS/certificate của endpoint.
- Nếu hệ thống yêu cầu mutual TLS, cấu hình client certificate và private key theo chính sách.

Kết nối qua TLS có thể vẫn thất bại khi dùng danh sách địa chỉ nếu certificate chỉ hợp lệ cho một hostname nhưng client thử các hostname khác. Tất cả endpoint trong danh sách cần tương thích với cơ chế TLS và tên máy chủ mà client sử dụng.

**Không tắt xác minh chứng chỉ hoặc hostname để xử lý nhanh lỗi production.** Thay vào đó xác minh CA, SAN/hostname, chain, cổng listener và đồng bộ cấu hình TLS giữa các node.

## 9. Thực hành kiểm chứng hai cách kết nối

Chuẩn bị RabbitMQ đang hoạt động, vhost `orders` (hoặc thay mọi ví dụ thành vhost được cấp) và account có quyền truy cập phù hợp. Không cần khai báo exchange/queue để **chỉ kiểm chứng connection**, nhưng phải có vhost và credentials.

### Thử nghiệm A — Kết nối bằng URI

1. Đặt `RABBITMQ_URI` với scheme, host, port, credentials và vhost hợp lệ.
2. Chạy `ConnectRabbitMqByUri` trong ứng dụng có RabbitMQ Java Client.
3. Xác nhận output `Kết nối RabbitMQ thành công` và `Channel đang mở: true`.
4. Mở RabbitMQ Management UI → **Connections** để xem kết nối **khi chương trình còn chạy**; chương trình demo đóng connection ngay khi kết thúc nên có thể quá nhanh để quan sát ở UI.
5. Để thử vhost, thay vhost trong URI bằng một tên không tồn tại rồi quan sát lỗi mở connection; trả lại cấu hình hợp lệ trước khi tiếp tục.

### Thử nghiệm B — Kết nối bằng nhiều địa chỉ

1. Chuẩn bị ít nhất hai endpoint RabbitMQ hợp lệ của **cùng cluster** (nếu chỉ có một broker local thì có thể minh họa cơ chế qua code, không giả lập một cluster thực).
2. Đặt username, password và vhost chung trong `ConnectionFactory`.
3. Tạo `List<Address>` tương ứng và gọi `newConnection(addresses)`.
4. Kiểm tra chương trình mở được connection/channel.
5. Trong môi trường lab được phép thao tác, tạm làm không khả dụng **một** endpoint rồi chạy lại. Client có thể thử endpoint còn lại; kiểm tra log/đầu ra mà không ghi secret.
6. Khi không endpoint nào còn truy cập được, xác minh ứng dụng ghi nhận lỗi và không coi đó là publish thành công.

**Không chủ động tắt node trên hệ thống production hoặc cluster dùng chung** để làm bài tập. Có thể thử trên cụm lab riêng hoặc dùng tình huống giả định để phân tích.

### Thử nghiệm C — Phân biệt đường AMQP và Management UI

| Thao tác | Địa chỉ/cổng ví dụ | Kết quả mong đợi |
|---|---|---|
| Mở giao diện quản trị bằng trình duyệt | `http://localhost:15672` | Trang Management UI nếu plugin/port được bật. |
| Java Client mở AMQP connection | `amqp://localhost:5672/%2F` + credentials | Bắt tay AMQP và mở channel. |
| Java Client dùng nhầm port 15672 | `amqp://localhost:15672/%2F` | Không thể thực hiện AMQP handshake đúng giao thức. |
| Java Client dùng `amqps://` trên listener không TLS | `amqps://localhost:5672/%2F` | TLS handshake thất bại. |

Ví dụ ở bảng giả định môi trường local sử dụng các port mặc định. Một hệ thống thật có thể dùng port khác, proxy hoặc load balancer; hãy dựa vào cấu hình hạ tầng được cung cấp.

## 10. Chẩn đoán sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/xử lý |
|---|---|---|
| `UnknownHostException` | Hostname không phân giải được; sai DNS/network. | Kiểm tra hostname, DNS, phân giải trong runtime/container đang chạy ứng dụng. |
| `ConnectException: Connection refused` | Không có listener tại host:port, broker chưa chạy hoặc map port sai. | Xác minh listener AMQP, Docker port mapping, firewall và địa chỉ. |
| `SocketTimeoutException` khi kết nối | Đường mạng chặn, node chậm/không phản hồi hoặc timeout quá ngắn. | Kiểm tra reachability, latency, network policy và connection timeout. |
| Lỗi xác thực `ACCESS_REFUSED` / login refused | User/password hoặc auth mechanism sai, account bị hạn chế. | Kiểm tra credentials, auth backend, log broker; không in password. |
| Không mở được vhost | Vhost sai, vhost không tồn tại hoặc user chưa được cấp quyền. | Đối chiếu path được URI-encode, vhost và permissions trong RabbitMQ. |
| TLS handshake / certificate error | Sai scheme/port, thiếu CA, chain, hostname hoặc certificate client. | Kiểm tra listener TLS và truststore/certificate/hostname verification. |
| Kết nối thành công nhưng publish lỗi | Exchange không tồn tại, quyền write thiếu hoặc channel lỗi. | Kiểm tra exchange/vhost, permissions và mã lỗi AMQP ở channel. |
| Danh sách địa chỉ vẫn không kết nối được | Tất cả node không sẵn sàng, hostname cũ, port/TLS không đồng nhất. | Kiểm tra từng endpoint và trạng thái cluster, không chỉ số lượng phần tử. |
| Reconnect liên tục, nhiều connection ngắn | Sai thông số heartbeat, mạng không ổn định, thiếu tài nguyên hoặc recovery loop. | Kiểm tra logs/metrics connections, heartbeat timeout, broker memory/disk alarms. |
| Consumer bị giao lại message sau reconnect | Delivery chưa ack tại thời điểm connection mất. | Đảm bảo idempotency, ack sau commit và xử lý redelivery an toàn. |

### Checklist khi ứng dụng không kết nối được

```text
[ ] Đang dùng đúng giao thức AMQP? (amqp/amqps, không phải HTTP Management)
[ ] Hostname/IP và port truy cập được từ chính container/VM của ứng dụng?
[ ] DNS, firewall, proxy/load balancer có phù hợp không?
[ ] URI đã encode đúng vhost, username, password?
[ ] RabbitMQ user có quyền truy cập đúng vhost?
[ ] TLS listener, CA, hostname và certificate đã hợp lệ?
[ ] Nếu dùng List<Address>, mỗi node có chung vhost, account và TLS policy?
[ ] Có log nguyên nhân gốc, thời gian lỗi, endpoint (không lộ secret)?
[ ] Automatic recovery/backoff đã phù hợp và được quan sát?
```

Một cách chẩn đoán hữu ích là **tách lỗi connection khỏi lỗi channel**. Đăng nhập đúng chưa có nghĩa đã có quyền publish vào exchange; mở channel được chưa có nghĩa topology đúng; publisher confirm thành công chưa chứng minh consumer đã hoàn thành xử lý.

## 11. Khuyến nghị thiết kế khi đưa vào hệ thống thật

| Quyết định | Gợi ý thực tế | Lý do |
|---|---|---|
| Nguồn cấu hình | Thống nhất cấu hình qua env/secrets/config server. | Tránh hardcode địa chỉ và secret trong code. |
| Số connection | Tái sử dụng connection, dùng pooling/cache của framework khi phù hợp. | Giảm chi phí TCP/AMQP handshake và tài nguyên broker. |
| Nhiều node | Danh sách `Address`, DNS hoặc TCP load balancer phù hợp hạ tầng. | Có đường mở connection khi một node không khả dụng. |
| TLS | Dùng `amqps`/cấu hình SSL và xác minh certificate/hostname. | Bảo vệ traffic và xác thực broker. |
| Vhost | Chọn đúng vhost, phân quyền tối thiểu. | Giữ cách ly topology và giới hạn tác động. |
| Heartbeat/recovery | Thiết lập timeout, interval hợp lý, quan sát reconnect. | Phát hiện lỗi transport và phục hồi có kiểm soát. |
| Tin cậy thông điệp | Publisher confirm, manual ack, idempotency, retry/DLQ. | Phục hồi kết nối không thay thế bảo đảm nghiệp vụ. |
| HA dữ liệu | Thiết kế quorum queue/replication và kiểm thử sự cố. | Danh sách node chỉ giúp chọn endpoint, không tự nhân bản queue. |
| Giám sát | Theo dõi số connections/channels, rate disconnect, authentication failures, ready/unacked, tài nguyên node. | Phát hiện nghẽn và phân biệt vấn đề ứng dụng, mạng, cluster. |

**Ghi nhớ:** URI là cách mô tả một endpoint và thông số kết nối; `List<Address>` là danh sách các endpoint để client có phương án kết nối khi node không khả dụng. Cả hai đều đưa ứng dụng đến bước mở **connection**. Sau đó ứng dụng mới mở **channel**, publish vào exchange hoặc consume từ queue. Cấu hình kết nối tốt phải đi cùng bảo mật, phục hồi và xử lý message idempotent để hệ thống RabbitMQ hoạt động tin cậy khi xảy ra sự cố.
