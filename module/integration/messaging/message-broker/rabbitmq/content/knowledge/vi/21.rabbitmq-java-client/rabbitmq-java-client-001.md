# Thêm thư viện Java client và tạo `ConnectionFactory`

## 1. Mục tiêu và bối cảnh

Khi một ứng dụng Java cần gửi hoặc nhận thông điệp qua RabbitMQ, bước đầu tiên là thêm **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) và cấu hình `ConnectionFactory` để mở kết nối AMQP tới broker. Đây là nền tảng cho các bài thực hành tiếp theo về exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter và quorum queue.

Sau bài này, bạn có thể:

- Thêm thư viện RabbitMQ Java Client bằng Maven hoặc Gradle.
- Phân biệt `ConnectionFactory`, `Connection` và `Channel`.
- Cấu hình host, port, virtual host, tài khoản, heartbeat và timeout.
- Viết chương trình Java kết nối RabbitMQ, mở channel và giải phóng tài nguyên đúng cách.
- Nhận biết các lỗi thường gặp khi thiết lập kết nối; biết những điểm cần thay đổi khi chuyển từ môi trường học tập sang production.

Trong chương **RabbitMQ Java Client** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, ta làm việc trực tiếp với thư viện Java sử dụng giao thức **AMQP 0-9-1**. Nếu dự án dùng Spring Boot/Spring AMQP, tầng `CachingConnectionFactory` của Spring có cách cấu hình và quản lý tài nguyên riêng; không nên áp dụng nguyên xi vòng đời connection/channel ở ví dụ Java thuần vào các bean Spring.

## 2. Ba đối tượng cần phân biệt

```mermaid
flowchart LR
    A[Ứng dụng Java] --> F[ConnectionFactory<br/>Cấu hình kết nối]
    F --> C[Connection<br/>Kết nối TCP/AMQP tới broker]
    C --> H1[Channel A<br/>Gửi thông điệp]
    C --> H2[Channel B<br/>Nhận thông điệp]
    C --> H3[Channel C<br/>Khai báo tài nguyên]
    H1 --> R[(RabbitMQ broker)]
    H2 --> R
    H3 --> R
```

| Đối tượng | Vai trò | Cách sử dụng điển hình |
| --- | --- | --- |
| `ConnectionFactory` | Giữ cấu hình và tạo kết nối; bản thân việc khởi tạo factory **chưa** mở kết nối mạng. | Cấu hình khi ứng dụng khởi động, dùng lại để tạo connection khi cần. |
| `Connection` | Kết nối vật lý/logical AMQP với broker; tạo các channel. | Duy trì lâu dài trong service, tránh tạo mới cho từng thông điệp. |
| `Channel` | Kênh AMQP chạy trên một connection; thực hiện khai báo queue/exchange, publish, consume, ack... | Tạo theo công việc hoặc từng luồng xử lý; tránh truy cập đồng thời cùng một channel từ nhiều thread. |

**Luồng thực tế:** `ConnectionFactory` → `newConnection()` → `createChannel()` → thao tác AMQP → đóng `Channel` và `Connection` lúc phù hợp. Việc tạo `ConnectionFactory` thành công **không chứng minh** RabbitMQ có thể truy cập; lỗi mạng hoặc xác thực thường chỉ xuất hiện lúc gọi `newConnection()`.

## 3. Điều kiện trước khi chạy

1. Có dự án Java (ví dụ JDK 17 trở lên) dùng Maven hoặc Gradle.
2. RabbitMQ broker đang chạy và có địa chỉ/port truy cập được. Kết nối AMQP thông thường dùng **5672**; AMQP qua TLS thường dùng **5671**, nếu broker đã cấu hình listener TLS.
3. Có **username**, **password** và quyền truy cập **virtual host** (`vhost`) tương ứng. Vhost mặc định thường là `/`, nhưng tài khoản ứng dụng production nên sử dụng vhost và quyền riêng do quản trị viên cấp.
4. Firewall, DNS và chính sách mạng cho phép ứng dụng truy cập broker. **15672** là port giao diện quản trị HTTP (nếu được bật), không phải port AMQP cho Java Client.

> Tài khoản mặc định `guest` thường bị RabbitMQ giới hạn kết nối từ `localhost` của chính máy chạy broker. Khi ứng dụng chạy trên máy/container khác, hãy dùng tài khoản ứng dụng được cấp quyền thay vì coi `guest/guest` là cấu hình dùng chung.

## 4. Thêm thư viện Java Client

### Maven (`pom.xml`)

Thêm dependency sau vào phần `<dependencies>` của dự án:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.22.0</version>
</dependency>
```

`5.22.0` là **phiên bản minh họa** cho ví dụ trong bài, không phải cam kết đó là bản mới nhất. Dự án thực tế cần chọn bản tương thích với JDK và chính sách nâng cấp/bảo mật của đội phát triển. Khi dùng BOM hoặc dependency management của hệ thống, có thể để cơ chế đó quản lý phiên bản.

### Gradle (Groovy DSL, `build.gradle`)

```groovy
dependencies {
    implementation 'com.rabbitmq:amqp-client:5.22.0'
}
```

### Gradle (Kotlin DSL, `build.gradle.kts`)

```kotlin
dependencies {
    implementation("com.rabbitmq:amqp-client:5.22.0")
}
```

**Giải thích:** artifact `amqp-client` cung cấp `com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel` và API AMQP 0-9-1. Nó không tự khởi chạy RabbitMQ broker. Nếu sử dụng `spring-boot-starter-amqp`, Spring đã quản lý dependency của Java client, nên cần kiểm tra dependency tree trước khi thêm một phiên bản độc lập để tránh xung đột.

## 5. Cấu hình `ConnectionFactory` bằng Java

### Những thuộc tính thường dùng

| API | Tác dụng | Lưu ý |
| --- | --- | --- |
| `setHost("localhost")` | Hostname/IP của broker. | Trong Docker/Kubernetes, `localhost` là máy/container đang chạy **ứng dụng**, không tự động trỏ đến broker. |
| `setPort(5672)` | Port listener AMQP. | TLS thường sử dụng listener 5671 nếu được cấu hình. |
| `setVirtualHost("/")` | Vhost chứa tài nguyên mà client sẽ truy cập. | Tài khoản phải được cấp quyền trên đúng vhost. |
| `setUsername(...)`, `setPassword(...)` | Thông tin xác thực AMQP. | Đọc từ biến môi trường/secret manager, không ghi mật khẩu vào source code. |
| `setRequestedHeartbeat(30)` | Đề xuất heartbeat 30 giây, giúp phát hiện kết nối mất liên lạc. | Giá trị heartbeat được thương lượng với broker, không nhất thiết bằng giá trị đề xuất. |
| `setConnectionTimeout(10_000)` | Timeout thiết lập kết nối TCP (mili giây). | Không đồng nghĩa tổng timeout của mọi thao tác AMQP. |
| `setHandshakeTimeout(10_000)` | Giới hạn thời gian handshake AMQP (mili giây). | Cần xem xét cùng độ trễ mạng và chính sách broker. |
| `setAutomaticRecoveryEnabled(true)` | Cho phép client tự khôi phục connection đã kết nối rồi bị gián đoạn. | Không thay thế logic retry cho lần `newConnection()` ban đầu thất bại. |
| `setTopologyRecoveryEnabled(true)` | Khôi phục topology mà client theo dõi sau khi reconnect. | Không bảo đảm thông điệp đã publish được gửi lại hoặc xử lý đúng một lần. |

### Ví dụ Java hoàn chỉnh

Tạo file `src/main/java/example/RabbitMqConnectionDemo.java`:

```java
package example;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class RabbitMqConnectionDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();

        factory.setHost(envOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(envOrDefault("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(envOrDefault("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));

        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setHandshakeTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection = factory.newConnection("java-client-demo");
             Channel channel = connection.createChannel()) {

            System.out.println("Connection open: " + connection.isOpen());
            System.out.println("Channel open: " + channel.isOpen());
            System.out.println("Connected to RabbitMQ successfully.");
        }
    }

    private static String envOrDefault(String name, String fallback) {
        String value = System.getenv(name);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

**Vì sao cấu hình như vậy?**

- `envOrDefault` sử dụng mặc định cho thông số không nhạy cảm, thuận tiện khi chạy broker cục bộ; `requiredEnv` buộc người chạy truyền thông tin xác thực từ môi trường.
- `factory.newConnection("java-client-demo")` mới thực sự thực hiện kết nối và xác thực với broker. Tên connection giúp nhận diện ứng dụng trong công cụ quản trị và khi quan sát kết nối.
- `connection.createChannel()` xác minh ứng dụng có thể mở một kênh AMQP. Ví dụ chỉ kiểm tra kết nối nên không tạo queue hay gửi thông điệp lên hệ thống.
- `try-with-resources` đóng channel và connection khi chương trình kết thúc, kể cả khi có ngoại lệ. Đối với service chạy liên tục, nên giữ connection sống cho tới khi service dừng.

### Chạy thử

Đặt các biến môi trường sau trong cấu hình chạy của IDE hoặc môi trường triển khai:

```text
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_VHOST=/
RABBITMQ_USERNAME=<tai-khoan-duoc-cap>
RABBITMQ_PASSWORD=<mat-khau-tu-secret>
```

Sử dụng broker và tài khoản thực sự có quyền trên vhost. Mở `RabbitMqConnectionDemo.main()` trong IDE để chạy. Kết quả mong đợi khi kết nối thành công:

```text
Connection open: true
Channel open: true
Connected to RabbitMQ successfully.
```

Sau khi chương trình kết thúc, connection sẽ được đóng do `try-with-resources`; vì vậy nó có thể xuất hiện rất ngắn trong màn hình quản trị. Nếu chương trình báo thiếu biến môi trường, hãy thiết lập `RABBITMQ_USERNAME` và `RABBITMQ_PASSWORD` trước khi chẩn đoán vấn đề mạng.

## 6. Các cách cấu hình khác và nguyên tắc bảo mật

### Sử dụng URI

Java client cũng hỗ trợ cấu hình qua URI:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setUri(System.getenv("RABBITMQ_URI"));
// Ví dụ cú pháp: amqp://user:password@broker.example:5672/my-vhost
```

Với URI, thông tin host, port, tài khoản và vhost nằm trong cùng một chuỗi. Các ký tự đặc biệt trong username/password/vhost phải được **percent-encode** theo quy tắc URI; đặc biệt vhost `/` cần được biểu diễn đúng. Không in URI chứa mật khẩu ra log, không nhúng URI có secret vào Git. Trường hợp cần dùng thêm cấu hình heartbeat/timeout, vẫn có thể thiết lập bằng các setter tương ứng sau khi gọi `setUri(...)`.

### Sử dụng TLS (`amqps`)

Đối với kết nối qua mạng không tin cậy hoặc môi trường có yêu cầu mã hóa, bật TLS **sau khi broker đã có listener TLS và chứng chỉ hợp lệ**. Ví dụ cấu hình các bước cơ bản khi dùng CA đã được JVM tin cậy:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.example.internal");
factory.setPort(5671);
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("/");

factory.useSslProtocol();
factory.enableHostnameVerification();
```

Ở môi trường có CA riêng, cần cấu hình **trust store** hoặc `SSLContext` phù hợp để client xác minh chuỗi chứng chỉ của broker. `enableHostnameVerification()` yêu cầu tên máy trong kết nối khớp tên trên chứng chỉ; bản thân việc đặt port 5671 không tự bật TLS. Nếu broker yêu cầu chứng chỉ phía client (mutual TLS), cần cấu hình thêm key material. Không tắt xác thực chứng chỉ chỉ để giải quyết lỗi handshake.

## 7. Vòng đời connection trong ứng dụng thật

Ví dụ `main()` phía trên chủ động đóng connection ngay sau smoke test. Trong một ứng dụng chạy lâu dài, cách tổ chức thường là:

1. Nạp cấu hình và khởi tạo `ConnectionFactory` khi service khởi động.
2. Mở một hoặc một số `Connection` phục vụ nhu cầu của ứng dụng, theo tải và cách cô lập publisher/consumer.
3. Mỗi worker hoặc luồng thao tác sử dụng `Channel` phù hợp; **không chia sẻ một `Channel` để publish đồng thời giữa nhiều thread** vì có thể gây lỗi giao thức và sai thứ tự frame.
4. Khi service dừng, ngừng luồng xử lý trước rồi đóng channel và connection có kiểm soát.

**Lưu ý về phục hồi:** `setAutomaticRecoveryEnabled(true)` giúp khôi phục connection sau khi kết nối đang hoạt động bị đứt. Nó không tự retry vô hạn khi lần khởi tạo `newConnection()` đầu tiên thất bại, không tự khôi phục toàn bộ trạng thái nghiệp vụ, và không thay thế cơ chế **publisher confirm, consumer acknowledgement, idempotency** trong các bài sau. Khi broker quá tải, cần theo dõi tài nguyên, giới hạn tải và thiết kế retry có backoff, thay vì mở thêm connection liên tục.

## 8. Sự cố thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `Connection refused`, `ConnectException` | Broker chưa chạy, sai host/port hoặc listener chưa bật. | Kiểm tra tên máy, port AMQP 5672/5671, network policy, trạng thái listener. |
| `UnknownHostException` | DNS/hostname sai hoặc không phân giải được. | Kiểm tra hostname trong đúng môi trường chạy Java. |
| `ACCESS_REFUSED`, `Login was refused` | Sai tài khoản/mật khẩu, cơ chế xác thực không phù hợp, dùng `guest` từ xa. | Kiểm tra credentials, user và log xác thực tại broker. |
| Lỗi quyền truy cập vhost | Tài khoản không có quyền trên vhost cấu hình. | Kiểm tra `setVirtualHost(...)` và permission tại broker. |
| `SSLHandshakeException` | Client/broker lệch cấu hình TLS; CA hoặc hostname chứng chỉ không hợp lệ. | Kiểm tra listener TLS, trust store, SAN/CN của chứng chỉ, cấu hình mTLS nếu áp dụng. |
| Timeout khi khởi tạo | Mạng có độ trễ, firewall chặn, broker phản hồi chậm hoặc sai port. | Kiểm tra kết nối TCP, heartbeat/handshake, log broker và timeout client. |
| Kết nối thành công rồi bị ngắt | Kết nối mạng bất ổn, heartbeat bị trễ, broker restart hoặc resource alarm. | Kiểm tra log hai phía, cơ chế recovery, trạng thái tài nguyên và số connection. |

Nên log **hostname, port, vhost, tên connection và loại ngoại lệ** để dễ chẩn đoán, nhưng tuyệt đối không log password hay URI chứa password. Đừng chỉ dựa vào `connection.isOpen()` để kết luận mọi thao tác publish/consume đã thành công; kết quả nghiệp vụ phải được kiểm tra ở chính thao tác tương ứng.

## 9. Tự kiểm tra kiến thức

1. Vì sao tạo được `new ConnectionFactory()` nhưng vẫn có thể gặp `ACCESS_REFUSED` khi chạy ứng dụng?
2. Khi dùng Docker, tại sao `setHost("localhost")` đôi khi không kết nối được tới RabbitMQ dù broker đang chạy?
3. Nếu ứng dụng cần publish từ 10 worker thread, vì sao không nên dùng chung một `Channel` cho tất cả?
4. Điểm khác nhau giữa `setConnectionTimeout(...)` và `setRequestedHeartbeat(...)` là gì?
5. Khi broker tạm ngừng rồi khởi động lại, vì sao bật automatic recovery chưa đủ để đảm bảo không mất hoặc xử lý trùng thông điệp?

**Tiêu chí hoàn thành bài thực hành:** dự án resolve được dependency `amqp-client`, chương trình tạo `ConnectionFactory` bằng cấu hình từ môi trường, kết nối thành công tới đúng broker/vhost, mở được một channel, và đóng tài nguyên đúng vòng đời. Đây là điểm xuất phát để xây dựng publisher/consumer qua Java hoặc tích hợp Spring AMQP trong các bài tiếp theo.
