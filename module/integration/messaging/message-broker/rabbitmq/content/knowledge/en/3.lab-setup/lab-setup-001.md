# Chọn phiên bản RabbitMQ, Erlang và thư viện client tương thích

**Chương:** Môi trường thực hành  
**Phạm vi:** Thiết lập bộ phiên bản tương thích để học RabbitMQ với Java và Spring AMQP, làm nền cho các bài về exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một lỗi thường gặp khi bắt đầu với RabbitMQ là cài phiên bản broker mới nhất, tự cài Erlang/OTP từ một hướng dẫn cũ, rồi sao chép dependency Java/Spring từ dự án khác. Các thành phần có thể đều khởi động riêng lẻ nhưng không tương thích về runtime, API hoặc giao thức. Cách làm đúng là chọn **một bộ phiên bản có kiểm chứng** và xác nhận bằng một lần gửi–nhận thông điệp thực tế.

> **Mốc kiểm tra của bài:** ngày 28/11/2026. Phiên bản và chính sách hỗ trợ thay đổi theo thời gian. Các con số dưới đây là bộ tham chiếu tại mốc này; trước khi cài đặt hoặc nâng cấp trên hệ thống thật, đối chiếu lại tài liệu chính thức được dẫn ở cuối bài.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt RabbitMQ Server, Erlang/OTP, Java Development Kit (JDK), RabbitMQ Java client và Spring AMQP; biết thành phần nào phải tương thích với thành phần nào.
- Đọc ma trận RabbitMQ ↔ Erlang/OTP và chọn bản phát hành còn được hỗ trợ.
- Phân biệt client **AMQP 0.9.1**, client **AMQP 1.0**, client **RabbitMQ Streams**, tránh dùng nhầm thư viện và starter.
- Chọn phiên bản Java client hoặc Spring Boot/Spring AMQP theo một quy trình có thể lặp lại.
- Dựng RabbitMQ bằng image Docker có version cố định, kiểm tra phiên bản thực tế, gửi và nhận thông điệp thử.
- Nhận diện các lỗi do sai phiên bản, sai giao thức, sai topology, quyền truy cập và đường kết nối.

## 2. Hiểu đúng từng lớp phiên bản

```mermaid
flowchart TB
    subgraph S["Máy chủ / Broker"]
        R["RabbitMQ Server<br/>ví dụ 4.4.1"]
        E["Erlang/OTP Runtime<br/>phải nằm trong ma trận RabbitMQ"]
        R -->|"chạy trên"| E
    end
    subgraph A["Ứng dụng Java"]
        B["Spring Boot / Spring AMQP<br/>hoặc Java client trực tiếp"]
        J["JDK để chạy ứng dụng<br/>ví dụ JDK 21"]
        B -->|"chạy trên"| J
    end
    B <-->|"AMQP 0.9.1 hoặc AMQP 1.0<br/>tùy thư viện/protocol"| R
```

| Thành phần | Công dụng | Quy tắc chọn |
|---|---|---|
| **RabbitMQ Server** | Broker quản lý exchange, queue, kết nối, routing và giao thông điệp | Chọn release đang hỗ trợ, phiên bản patch rõ ràng; xem release notes |
| **Erlang/OTP** | Runtime chạy RabbitMQ Server | Phải thuộc dải Erlang mà **đúng phiên bản RabbitMQ** hỗ trợ |
| **JDK** | Runtime và compiler cho chương trình Java | Theo yêu cầu của Java client, Spring Boot và các dependency |
| **RabbitMQ Java client** | Thư viện ứng dụng kết nối broker qua một giao thức | Chọn thư viện phù hợp AMQP 0.9.1/1.0; dùng phiên bản đang hỗ trợ |
| **Spring AMQP / Spring Rabbit** | Abstraction để gửi/nhận qua Spring | Đi cùng phiên bản Spring Framework và Spring Boot tương thích |
| **Spring Boot** | Quản lý dependency, cấu hình, lifecycle ứng dụng | Dùng BOM/parent của một release ổn định; chọn đúng starter cho protocol |
| **Docker image** | Đóng gói RabbitMQ và Erlang chạy trong container | Ưu tiên image version cụ thể; kiểm tra cả bản RabbitMQ và Erlang bên trong |

**Hai điều rất dễ nhầm:**

1. **Erlang/OTP chạy broker, JDK chạy client Java.** Không cần đặt phiên bản Erlang bằng phiên bản JDK; hai hệ version hoàn toàn khác nhau.
2. **RabbitMQ Server 4.x không buộc Java client phải có major version 4.x.** Khả năng kết nối phụ thuộc giao thức được hỗ trợ và API/tính năng sử dụng. Ví dụ, RabbitMQ Server 4.4.1 có thể được truy cập bằng Java client AMQP 0.9.1 dòng 5.x.

Đọc theo hai chuỗi riêng:

```text
Server: RabbitMQ 4.4.1 → Erlang/OTP tương thích (27.x đến 29.x)

Client: Spring Boot 4.2.0 → Spring AMQP do BOM quản lý
        → RabbitMQ Java client tương ứng → JDK được hỗ trợ
```

Hai chuỗi gặp nhau ở **giao thức kết nối** và những tính năng broker/client cùng hỗ trợ.

## 3. Chọn RabbitMQ Server và Erlang/OTP

### 3.1. Ma trận ví dụ tại ngày 28/11/2026

Theo tài liệu [Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang) và [RabbitMQ Release Information](https://www.rabbitmq.com/release-information):

| RabbitMQ Server | Erlang/OTP tối thiểu | Erlang/OTP tối đa được hỗ trợ | Nhận xét cho phòng lab |
|---|---|---|---|
| **4.4.1** | **27.0** | **29.x** | Lựa chọn minh họa ưu tiên cho bài này |
| **4.3.8** | **27.0** | **29.x** | Phương án hợp lệ khi cần giữ series 4.3 |
| **4.3.6** | **27.0** | **28.x** | Không tự ghép với Erlang 29 |
| **4.2.9** | **27.0** | **27.x** | Series cũ; kiểm tra lại tình trạng hỗ trợ trước khi chọn dự án mới |

**Quan trọng:** dải hỗ trợ có thể khác nhau **giữa hai patch trong cùng một series**. Không suy rằng “mọi RabbitMQ 4.x đều chạy được với Erlang mới nhất”. Ví dụ RabbitMQ 4.3.6 chưa hỗ trợ Erlang 29, trong khi 4.3.7 và 4.3.8 đã hỗ trợ theo ma trận ở thời điểm bài viết.

RabbitMQ 4.4.1 được công bố ngày **16/11/2026**. Ở thời điểm bài học, dòng 4.4 nằm trong giai đoạn hỗ trợ cộng đồng. Đối với môi trường triển khai dài hạn, ngoài tính tương thích cần kiểm tra vòng đời hỗ trợ và chính sách cập nhật bảo mật của tổ chức.

### 3.2. Tại sao không chọn Erlang tùy ý?

Erlang/OTP quyết định nhiều thành phần nền của broker: tiến trình đồng thời, kết nối phân tán giữa các node, TLS/crypto và lưu trữ liên quan. Thay đổi ở runtime có thể ảnh hưởng hoạt động của RabbitMQ ngay cả khi API AMQP ở phía ứng dụng không đổi.

Cài RabbitMQ 4.4.1 với một Erlang quá cũ có thể khiến node **không khởi động**. Dùng một bản OTP quá mới so với ma trận có thể phát sinh lỗi khó đoán và không nằm trong phạm vi hỗ trợ. Trong cluster, sự không đồng nhất giữa các node còn gây rủi ro khi join và rolling upgrade.

**Nguyên tắc:** chọn RabbitMQ trước → mở ma trận tương thích của phiên bản đó → chọn bản patch Erlang mới trong series được hỗ trợ → kiểm tra lại release notes nếu sử dụng TLS, cluster, quorum queue hoặc Khepri.

### 3.3. Với Docker, cần cài Erlang thủ công không?

**Không.** Image RabbitMQ chính thức đã đóng gói Erlang/OTP phù hợp. Trong phòng lab dùng Docker, chỉ cần chọn một image RabbitMQ rõ phiên bản và kiểm tra runtime trong container. Không cài riêng Erlang trên Windows/macOS/Linux host chỉ để phục vụ container này.

Với cài đặt **native** bằng package của hệ điều hành, cần kiểm tra chặt hơn: package RabbitMQ, package Erlang, nguồn repository và chính sách nâng cấp của hệ điều hành phải phù hợp. Không kết hợp một bộ package cũ với bản Erlang mới chỉ vì trình quản lý gói cho phép cài.

## 4. Chọn đúng giao thức và thư viện Java

RabbitMQ hỗ trợ nhiều kiểu giao tiếp. Từ “RabbitMQ client” chưa đủ để xác định dependency.

| Phạm vi bài thực hành | Giao thức / API | Thư viện chính | Điều cần lưu ý |
|---|---|---|---|
| Exchange, routing key, queue, binding, `basicPublish`, `basicAck` | **AMQP 0.9.1** | `com.rabbitmq:amqp-client`, dòng 5.x | Phù hợp với phần lớn ví dụ Java client truyền thống |
| Gửi/nhận qua RabbitTemplate, @RabbitListener với topology AMQP 0.9.1 | **AMQP 0.9.1** | Spring Rabbit (Spring AMQP) | Chọn starter tương ứng với phiên bản Spring Boot |
| AMQP 1.0, API và settlement theo AMQP 1.0 | **AMQP 1.0** | RabbitMQ AMQP 1.0 Java client hoặc Spring module tương ứng | Khác AMQP 0.9.1; không thay dependency rồi giữ nguyên API cũ |
| Dữ liệu tuần tự, stream protocol, replay từ offset | **RabbitMQ Stream** | RabbitMQ Stream Java client / Spring Rabbit Stream | Dùng API stream; không giả định cơ chế queue giống AMQP 0.9.1 |

**Trong lab nhập môn này chọn AMQP 0.9.1** để thống nhất với các bài exchange/queue/binding, publisher confirms và consumer acknowledgements. Khi chuyển sang AMQP 1.0 hoặc Streams ở bài khác, phải chọn lại client/protocol theo mục tiêu bài đó.

### 4.1. Java client trực tiếp

Dòng **`com.rabbitmq:amqp-client:5.x`** hỗ trợ JDK 8 trở lên theo trang thư viện chính thức. Tại mốc bài này, trang download chính thức liệt kê **5.36.0**; JDK **21 LTS** là lựa chọn thuận tiện cho lab.

Ví dụ dependency Maven cho **dự án Java thuần**:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Đây là phiên bản minh họa **đã cố định** để dễ tái lập bài thực hành. Khi chuyển sang ứng dụng thực tế, kiểm tra các bản vá và [thời hạn hỗ trợ Java libraries](https://www.rabbitmq.com/client-libraries/java-versions). Không lấy số phiên bản của server (4.4.1) để điền vào chỗ số phiên bản của Java client (5.36.0).

### 4.2. Spring Boot và Spring AMQP

**Tên starter phụ thuộc phiên bản Spring Boot**, đặc biệt khi cùng tên “AMQP” có thể trỏ đến protocol khác.

| Spring Boot | Starter cho RabbitMQ AMQP 0.9.1 | Ghi chú |
|---|---|---|
| **3.5.x** | `org.springframework.boot:spring-boot-starter-amqp` | Dòng 3.5 dùng Spring AMQP 3.2.x do Boot quản lý |
| **4.0.x / 4.1.x** | `org.springframework.boot:spring-boot-starter-amqp` | Xem tài liệu đúng **minor version** đang sử dụng |
| **4.2.0** | **`org.springframework.boot:spring-boot-starter-rabbitmq`** | Tên starter dành cho AMQP 0.9.1; `spring-boot-starter-amqp` ở dòng này dành cho **generic AMQP 1.0** |

Spring Boot **4.2.0** được phát hành ngày **19/11/2026**; dependency BOM của nó quản lý **Spring AMQP 4.2.0**. Spring Boot 4.2.0 yêu cầu **Java 17 trở lên**, và JDK 21 là lựa chọn LTS dễ dùng cho lab. Với Spring Boot, nên để parent/BOM quản lý phiên bản `spring-rabbit`, `spring-amqp` và các phụ thuộc bắc cầu; chỉ override khi có lý do cụ thể và đã kiểm tra tương thích.

Không copy nguyên dependency từ tutorial Spring Boot 3.x sang 4.2.0 mà bỏ qua đổi tên starter. Cũng không thêm đồng thời các starter AMQP 0.9.1 và AMQP 1.0 nếu bài chỉ sử dụng `RabbitTemplate` và `@RabbitListener`.

> Xem phần **AMQP** trong [Spring Boot reference](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) cho release hiện tại, hoặc trang reference theo phiên bản (ví dụ [Spring Boot 4.0](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html)) khi dùng bản cũ.

## 5. Hai bộ phiên bản đề xuất cho quá trình học

### Phương án A — Java thuần, tập trung RabbitMQ protocol

| Thành phần | Bản chọn |
|---|---|
| RabbitMQ Server | **4.4.1** |
| Hình thức chạy broker | Image `rabbitmq:4.4.1-management` |
| Erlang/OTP | Runtime có sẵn trong image, kiểm tra sau khởi động; phải phù hợp dải 27–29 |
| JDK | **21 LTS** |
| Java client | **`com.rabbitmq:amqp-client:5.36.0`** |
| Giao thức | **AMQP 0.9.1** |

Phù hợp khi muốn thấy rõ `ConnectionFactory`, `Connection`, `Channel`, exchange, routing, confirm và acknowledgement của Java client.

### Phương án B — Spring Boot, tập trung tích hợp ứng dụng

| Thành phần | Bản chọn |
|---|---|
| RabbitMQ Server / Image | **4.4.1 / `rabbitmq:4.4.1-management`** |
| Erlang/OTP | Runtime kèm image |
| JDK | **21 LTS** |
| Spring Boot | **4.2.0** |
| Spring AMQP | **4.2.0** do Spring Boot BOM quản lý |
| Starter | **`spring-boot-starter-rabbitmq`** |
| Giao thức | **AMQP 0.9.1** |

Phù hợp khi cần học `RabbitTemplate`, `@RabbitListener`, khai báo topology bằng bean và cấu hình kết nối qua `application.yml`.

**Nếu dự án đang dùng Spring Boot 3.5.x:** giữ đúng parent/BOM 3.5.x và `spring-boot-starter-amqp`, rồi kiểm tra dependency tree. Không bắt buộc nâng cấp Spring Boot chỉ vì server RabbitMQ mới hơn, miễn tổ hợp phiên bản/protocol/tính năng đã được xác minh.

## 6. Quy trình chọn phiên bản cho bất kỳ dự án nào

Thực hiện lần lượt từ yêu cầu nghiệp vụ đến môi trường thực tế:

1. **Xác định bài học cần giao thức nào.** Các bài exchange, queue, routing key, confirm, `basicAck` trong module này sử dụng AMQP 0.9.1; không chọn nhầm AMQP 1.0/Stream client.
2. **Xác định kỳ vọng vận hành.** Lab cá nhân một node có yêu cầu khác production có quorum queue, TLS, monitoring, rolling upgrade và SLA.
3. **Chọn series RabbitMQ còn được hỗ trợ.** Kiểm tra trang release information và chọn bản patch rõ ràng (ví dụ `4.4.1`), đọc release notes để biết thay đổi hoặc tính năng đã bỏ.
4. **Tra Erlang/OTP theo đúng patch RabbitMQ.** Đừng suy ma trận chỉ từ số major. Nếu dùng Docker official image, ghi lại phiên bản Erlang kèm theo.
5. **Chọn phiên bản Java/Spring.** Đối chiếu JDK, Spring Framework, Spring Boot, Spring AMQP và Java client. Ưu tiên BOM thay vì ghép thủ công các JAR.
6. **Kiểm tra tính năng đang dùng.** Một kết nối AMQP thành công không chứng minh mọi plugin, queue type, quorum feature, delayed delivery hay chính sách stream đều có mặt. Đọc tài liệu tính năng của đúng bản broker.
7. **Khóa và ghi nhận bộ phiên bản.** Lưu trong `pom.xml`/`build.gradle`, Docker Compose và tài liệu lab. Với CI/prod, có thể khóa image bằng digest để tránh image tag được rebuild.
8. **Chạy một phép thử kết nối và gửi/nhận.** Xem logs khi khởi động, khai báo queue, publish, consume, ack; sau đó mới triển khai logic của bài học.

Mẫu ghi nhận trong tài liệu nhóm:

```text
Lab version set (xác minh ngày 2026-11-28)
RabbitMQ: 4.4.1
Container image: rabbitmq:4.4.1-management
Erlang/OTP: <giá trị thực tế từ rabbitmq-diagnostics>
Java: 21 LTS
Protocol: AMQP 0.9.1
Direct client: com.rabbitmq:amqp-client:5.36.0
Spring option: Spring Boot 4.2.0 / Spring AMQP 4.2.0
Spring Boot starter: spring-boot-starter-rabbitmq
OS/Docker: <giá trị do người học ghi lại>
```

Giá trị Erlang/OTP thực tế phải lấy từ container đang chạy; không điền đại một phiên bản trong dải được hỗ trợ.

## 7. Tạo môi trường RabbitMQ nhất quán bằng Docker Compose

Với Windows, macOS hoặc Linux, có thể dùng Docker Desktop/Docker Engine và plugin Docker Compose để giữ cùng cấu hình. Nội dung dưới đây có thể lưu thành `compose.yml` trong **thư mục lab riêng của người học**:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-lab
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"   # AMQP
      - "127.0.0.1:15672:15672" # Management UI
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - rabbitmq-lab-data:/var/lib/rabbitmq

volumes:
  rabbitmq-lab-data:
```

**Giải thích cấu hình:**

- `rabbitmq:4.4.1-management` là image có số phiên bản cụ thể và management plugin được bật. Image chính thức chứa Erlang/OTP tương ứng.
- Cổng `5672` dùng cho AMQP; `15672` dùng cho giao diện quản trị HTTP. Đây là hai mục đích khác nhau.
- Ánh xạ `127.0.0.1` chỉ mở cổng trên loopback của máy học, giảm nguy cơ người khác trong mạng truy cập lab.
- `labuser/labpass` là tài khoản **chỉ để thử trên máy cá nhân**; production phải dùng secret phù hợp, TLS và quyền tối thiểu.
- Named volume giữ dữ liệu broker qua lần tạo lại container (trong giới hạn của môi trường lưu trữ); cần hiểu rằng **đổi biến môi trường user/password sau khi volume đã có dữ liệu thường không thay đổi tài khoản đã được khởi tạo**.

Khởi chạy:

```shell
docker compose config
docker compose up -d
docker compose ps
```

Mở `http://localhost:15672`, đăng nhập `labuser` / `labpass`. Management UI chứng minh HTTP management đã hoạt động, **chưa chứng minh client AMQP kết nối thành công**.

Các lệnh kiểm tra broker (chạy trên máy host):

```shell
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q server_version
docker exec rabbitmq-lab rabbitmq-diagnostics -q erlang_version
docker exec rabbitmq-lab rabbitmq-diagnostics listeners
```

Kỳ vọng lệnh `server_version` trả về `4.4.1`. `erlang_version` trả về **phiên bản thực tế** của Erlang/OTP trong image; đối chiếu với dải hỗ trợ. `listeners` giúp xác minh cổng đang lắng nghe. Không cần tự cài Erlang trên host để chạy các lệnh này.

**Nếu Java ứng dụng chạy ở máy host:** đặt host RabbitMQ là `localhost`, cổng `5672`. **Nếu Java ứng dụng cũng chạy trong cùng mạng Docker Compose:** kết nối tới tên service `rabbitmq` và cổng nội bộ `5672`. `localhost` trong một container ứng dụng không trỏ tới container RabbitMQ.

Khi kết thúc lab:

```shell
docker compose down
```

Lệnh trên dừng/xóa container và network nhưng **giữ named volume**. Chỉ dùng `docker compose down -v` khi chủ động muốn xóa dữ liệu lab; thao tác đó xóa cả volume của Compose project và không phù hợp nếu đang lưu thông điệp cần giữ.

## 8. Kiểm tra phiên bản và đường truyền bằng Java client

Sau khi có RabbitMQ chạy, mục tiêu phép thử là xác nhận đủ chuỗi: **JDK → Java client → AMQP port → broker → queue → consumer**.

### 8.1. Dependency của dự án Java thuần

Thêm `com.rabbitmq:amqp-client:5.36.0` vào Maven/Gradle theo quy ước dự án. Với Maven, nên đặt `maven.compiler.release` phù hợp JDK được chọn, chẳng hạn `21`, và đảm bảo Maven Compiler Plugin đủ mới để hỗ trợ cấu hình release.

Trong IDE/terminal, xác nhận:

```shell
java -version
mvn -version
mvn dependency:tree
```

`java -version` là runtime dùng để chạy chương trình. `mvn -version` thể hiện Java mà Maven đang sử dụng; hai giá trị có thể khác nếu `JAVA_HOME` hoặc cấu hình IDE không trùng nhau. `dependency:tree` giúp phát hiện một Java client JAR cũ được kéo theo từ dependency khác.

### 8.2. Bài kiểm tra gửi–nhận tối thiểu

Đây là chương trình Java độc lập sử dụng **AMQP 0.9.1**. Người học có thể chạy trong một dự án Maven đã khai báo dependency bên trên.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class RabbitVersionSmokeTest {
    private static final String QUEUE = "lab.version.smoke";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");
        factory.setVirtualHost("/");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Dùng queue durable để chạy lại lab không cần tạo topology mới.
            channel.queueDeclare(QUEUE, true, false, false, null);

            byte[] body = "hello RabbitMQ 4.4.1"
                    .getBytes(StandardCharsets.UTF_8);

            // Kiểm tra broker xác nhận publish; chưa phải xác nhận consumer.
            channel.confirmSelect();
            channel.basicPublish(
                    "",                    // default exchange
                    QUEUE,                 // routing key = tên queue
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body
            );
            channel.waitForConfirmsOrDie(5000);

            GetResponse delivery = channel.basicGet(QUEUE, false);
            if (delivery == null) {
                throw new IllegalStateException("Không nhận được thông điệp");
            }

            String text = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received: " + text);

            channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
        }
    }
}
```

**Kết quả mong đợi:**

```text
Received: hello RabbitMQ 4.4.1
```

Giải thích ba điểm cần quan sát:

1. `queueDeclare` thành công chứng tỏ client nói chuyện được với broker và user có quyền khai báo queue. Không nên dùng lại tên queue với thuộc tính khác, vì broker có thể trả `PRECONDITION_FAILED`.
2. `waitForConfirmsOrDie(5000)` kiểm tra publisher confirm, nhưng **không có nghĩa consumer đã xử lý**. Mục tiêu bài này chỉ là kiểm tra khả năng giao tiếp cơ bản và đúng API client.
3. `basicGet(..., false)` nhận một thông điệp mà chưa tự động ack; sau khi đọc, `basicAck` xác nhận delivery đó. Đây là bài thử một tiến trình, không phải thiết kế consumer production.

Trong trường hợp chạy lab nhiều lần với dữ liệu tồn cũ, queue có thể chứa thông điệp từ lần trước. Có thể dùng tên queue thử khác hoặc chủ động dọn dữ liệu lab theo đúng phạm vi, không suy rằng mọi message nhận được là từ phiên chạy hiện tại. Để bảo đảm so khớp, có thể gắn mã nhận dạng run ID vào payload.

## 9. Kiểm tra Spring Boot và Spring AMQP

### 9.1. Maven cho Spring Boot 4.2.0 (AMQP 0.9.1)

Ví dụ phần cấu hình chính của `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>rabbitmq-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-rabbitmq</artifactId>
        </dependency>
    </dependencies>
</project>
```

Không khai báo thêm phiên bản cho `spring-rabbit` hay `amqp-client` trong dự án mẫu: BOM của Boot sẽ chọn bộ dependency tương ứng. Nếu ứng dụng còn dùng Spring Web/JPA/Security thì thêm các starter cần thiết theo chức năng; không bắt buộc cho phép thử RabbitMQ.

**Với Spring Boot 3.5.x**, vẫn dùng `spring-boot-starter-amqp` cùng parent 3.5.x. Khi chuyển lên 4.2.0, phải kiểm tra hướng dẫn migration và tên starter mới. Sự đổi tên này rất dễ bị nhầm khi tìm tutorial cũ.

### 9.2. Cấu hình kết nối

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass
    virtual-host: /
```

Đây là cấu hình mẫu cho **lab nội bộ**. Trong ứng dụng thực tế, password nên lấy từ secret hoặc environment variables; không commit secret thật vào repository. Nếu ứng dụng chạy trong Docker Compose cùng broker, đổi `host` thành `rabbitmq`.

Khi dùng AMQP 0.9.1 trên Spring Boot 4.2, tiền tố cấu hình vẫn là `spring.rabbitmq.*`. Các module AMQP 1.0 mới trong cùng phiên bản Boot có tiền tố và starter khác; không sao chép lẫn.

### 9.3. Smoke test bằng RabbitTemplate và @RabbitListener

Trong ứng dụng Spring Boot, định nghĩa một queue và một listener:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class LabQueueConfig {
    @Bean
    Queue labVersionQueue() {
        return QueueBuilder.durable("lab.version.spring").build();
    }
}

@Component
class LabReceiver {
    @RabbitListener(queues = "lab.version.spring")
    public void receive(String message) {
        System.out.println("Spring received: " + message);
    }
}
```

Gửi thử qua `RabbitTemplate` sau khi ứng dụng khởi động:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LabSenderConfig {
    @Bean
    CommandLineRunner sendSmokeMessage(RabbitTemplate template) {
        return args -> template.convertAndSend(
                "", "lab.version.spring", "hello from Spring AMQP");
    }
}
```

Đặt các lớp trên trong package được `@SpringBootApplication` quét, chạy ứng dụng với một broker đang hoạt động. Cấu hình chuẩn tự động khai báo queue từ `Queue` bean thông qua `RabbitAdmin` khi có kết nối phù hợp. Listener sẽ in:

```text
Spring received: hello from Spring AMQP
```

Đây chỉ là **smoke test tương thích**. Trong production còn cần chính sách xác nhận, retry, consumer idempotency, xử lý message lỗi và giới hạn đồng thời. Nếu queue chưa khai báo kịp hoặc ứng dụng không có quyền quản lý topology, cần kiểm tra log `RabbitAdmin` và connection thay vì vội kết luận phiên bản Spring không tương thích.

## 10. Cách phát hiện và xử lý lỗi tương thích

| Triệu chứng | Kiểm tra trước tiên | Hướng khắc phục |
|---|---|---|
| RabbitMQ node không khởi động | `docker logs rabbitmq-lab`, kết quả `erlang_version`, ma trận chính thức | Dùng image chính thức hoặc thay Erlang sang series được RabbitMQ hỗ trợ |
| `Connection refused` đến `localhost:5672` | Container đang chạy? Port mapping? `listeners`? Ứng dụng chạy trên host hay container? | Đúng hostname/cổng; với container ứng dụng dùng DNS service `rabbitmq` |
| Vào được Management UI nhưng client không kết nối được | Port 15672 khác 5672; kiểm tra user, vhost, firewall | Kết nối bằng AMQP tới 5672; kiểm tra credentials/vhost |
| `ACCESS_REFUSED` hoặc `NOT_ALLOWED` | Tài khoản, quyền configure/write/read và vhost | Cấp quyền phù hợp cho user của lab; không mở quyền quá rộng trong production |
| `PRECONDITION_FAILED` khi declare queue | Queue cũ có durable, exclusive hoặc arguments khác không? | Đồng bộ topology; ở lab có thể dùng tên queue mới thay vì thay cấu hình queue đang tồn tại |
| `ClassNotFoundException` / `NoSuchMethodError` | `mvn dependency:tree`; phiên bản JAR của Spring/client | Dùng BOM và bỏ override xung đột; loại dependency cũ bị kéo theo |
| Không có `RabbitTemplate` bean | Có đúng starter AMQP 0.9.1 cho phiên bản Boot không? | Boot 4.2 dùng `spring-boot-starter-rabbitmq`; kiểm tra module auto-configuration |
| Code dùng `com.rabbitmq.client.Channel` nhưng dependency lại là AMQP 1.0 | Nhóm artifact và protocol | Chọn `com.rabbitmq:amqp-client`/Spring Rabbit AMQP 0.9.1 |
| Publish xong không thấy message trong queue | Exchange, routing key, binding, quyền, mandatory returns | Kiểm tra routing; confirm broker nhận publish không khẳng định message được định tuyến |
| Listener xử lý nhiều lần | Consumer ack, connection reset, requeue/redelivery | Thiết kế idempotency; không quy mọi lần redelivery cho lỗi phiên bản |
| Đổi password trong `compose.yml` nhưng đăng nhập vẫn sai | Volume đã tồn tại và user được tạo trước đó | Đổi password bằng công cụ quản trị phù hợp hoặc tạo môi trường lab mới có chủ ý |

Có thể kiểm tra các chi tiết nền bằng:

```shell
docker logs rabbitmq-lab
docker exec rabbitmq-lab rabbitmq-diagnostics -q server_version
docker exec rabbitmq-lab rabbitmq-diagnostics -q erlang_version
docker exec rabbitmq-lab rabbitmq-diagnostics listeners
docker exec rabbitmq-lab rabbitmqctl list_users
```

Không đưa log chứa thông tin đăng nhập, token hay dữ liệu nhạy cảm vào báo cáo công khai.

### 10.1. Có cần client và broker cùng phiên bản không?

Không. Giao thức AMQP xác định khuôn dạng và hành vi truyền thông giữa client và broker; version của hai chương trình không có một bộ số chung. Tuy nhiên, **có thể kết nối thành công mà vẫn không dùng được một tính năng mới**, do feature đó yêu cầu phiên bản broker, plugin, queue type hoặc client API cụ thể.

Quy trình kiểm tra phù hợp là:

1. Đối chiếu tài liệu hỗ trợ của cả server và client.
2. Khởi tạo connection thành công.
3. Kiểm tra **thực sự** tính năng mà dự án dùng, ví dụ publisher confirm, mandatory return, consumer ack, DLX, quorum queue.
4. Kiểm tra tình huống broker restart, mất mạng, retry/redelivery và lỗi nghiệp vụ trước khi đưa lên production.

## 11. Lựa chọn phiên bản cho quorum queue, tải lớn và cluster

**Một-node lab** giúp thực hành queue API, cấu hình và các thao tác cơ bản; nó **không chứng minh khả năng chịu lỗi đa node** của quorum queue. Nếu mục tiêu là kiểm thử quorum queue chịu lỗi một node, phải có cluster đa node phù hợp, cấu hình replication và bài kiểm thử thật.

Khi đi xa hơn môi trường lab:

- **Quorum queue:** kiểm tra tính năng và giới hạn ở đúng phiên bản RabbitMQ; chi phí đĩa, replication, cơ chế leader và số node khác classic queue.
- **Publisher confirms và acknowledgements:** broker/client đều phải hỗ trợ cơ chế đang dùng; xác nhận publish và xác nhận xử lý delivery là hai thời điểm khác nhau.
- **Retry, TTL và dead-letter:** kiểm tra semantics của loại queue, routing, policy và cách đếm retry; tránh tạo vòng lặp requeue vô hạn.
- **Flow control và capacity:** phiên bản mới không loại bỏ giới hạn tài nguyên; phải tính queue depth, ingress/egress, prefetch, bộ nhớ, đĩa và độ trễ.
- **Bảo mật:** chọn phiên bản không còn lỗ hổng đã biết chưa vá, cấu hình TLS, quyền user/vhost và hạn chế management endpoint.
- **Cluster:** cố gắng giữ các node trên cùng phiên bản Erlang major, sử dụng đúng đường nâng cấp RabbitMQ và bật các feature flags cần thiết trước rolling upgrade theo hướng dẫn. Không thực hiện rolling upgrade chéo phiên bản một cách tùy ý.

Ví dụ tại mốc bài này, khi nâng cấp RabbitMQ từ một số series cũ lên 4.4, tài liệu RabbitMQ yêu cầu **đi qua series trung gian phù hợp** thay vì nhảy trực tiếp; cần đọc [RabbitMQ Upgrade Guide](https://www.rabbitmq.com/docs/upgrade) theo đúng phiên bản nguồn và đích. Việc một client Java kết nối được tới 4.4 không nói lên rằng một cluster cũ có thể rolling upgrade trực tiếp lên 4.4.

## 12. Bài thực hành: tự chứng minh bộ phiên bản

**Bối cảnh:** nhóm học viên cần một môi trường dùng được cho cả ví dụ Java thuần và Spring AMQP, đồng thời đủ ổn định để tiếp tục làm bài queue, exchange và ack.

### Nhiệm vụ A — Chốt bộ phiên bản

Điền vào bảng sau:

| Thành phần | Giá trị thực tế | Nguồn xác minh |
|---|---|---|
| RabbitMQ Server | ... | `rabbitmq-diagnostics server_version` |
| Erlang/OTP | ... | `rabbitmq-diagnostics erlang_version` |
| Docker image tag | ... | `compose.yml` / image inspect |
| JDK trên máy phát triển | ... | `java -version` |
| JDK Maven dùng | ... | `mvn -version` |
| Java client trực tiếp | ... | `pom.xml` / dependency tree |
| Spring Boot | ... | Parent/BOM |
| Spring AMQP | ... | Maven dependency tree |
| Giao thức | ... | API/client đang sử dụng |

**Điều kiện đạt:** RabbitMQ ↔ Erlang nằm trong ma trận; JDK đáp ứng yêu cầu ứng dụng; thư viện Java và Spring phù hợp AMQP 0.9.1.

### Nhiệm vụ B — Khởi động và kiểm tra broker

1. Khởi chạy Compose với RabbitMQ 4.4.1.
2. Kiểm tra broker khởi động và trả về các phiên bản đã chọn.
3. Truy cập Management UI, xác nhận listener AMQP.
4. Nếu port 5672 đã bị chiếm, thử thay **host port** (ví dụ `127.0.0.1:5673:5672`) rồi cập nhật port trong client; không cần đổi broker port bên trong container.

**Điều kiện đạt:** CLI lấy được version, Management UI hoạt động và client có thể kết nối AMQP.

### Nhiệm vụ C — Java và Spring AMQP

1. Chạy `RabbitVersionSmokeTest`, xác nhận một lần publish/consume/ack thành công.
2. Chạy thử Spring Boot 4.2.0 với starter dành cho RabbitMQ AMQP 0.9.1.
3. In dependency tree và xác nhận các dependency Spring AMQP được BOM quản lý.
4. Dừng RabbitMQ, quan sát lỗi kết nối; khởi động lại và thử gửi nhận lại.

**Điều kiện đạt:** hai ứng dụng kết nối được cùng broker; người học phân biệt lỗi mạng/broker với lỗi dependency/protocol.

### Nhiệm vụ D — Phân tích tình huống chọn sai

Hãy giải thích kết quả mong đợi và hướng xử lý cho từng tình huống:

1. RabbitMQ 4.3.6 nhưng hệ thống cài Erlang 29.x.
2. Spring Boot 4.2.0 dùng `spring-boot-starter-amqp`, trong khi bài thực hành yêu cầu `RabbitTemplate`/AMQP 0.9.1.
3. JDK 21 trên terminal nhưng Maven dùng JDK khác.
4. Client trong container dùng `localhost:5672` để gọi RabbitMQ ở container khác.
5. RabbitMQ Server đã nâng patch nhưng một dependency Java client bị khóa ở bản cũ và xuất hiện `NoSuchMethodError`.

Với mỗi tình huống, nêu rõ **đối tượng sai**, **dấu hiệu kiểm tra**, **cách sửa** và **bằng chứng xác nhận sau sửa**.

## 13. Checklist trước khi bắt đầu các bài RabbitMQ tiếp theo

- [ ] Đã ghi chính xác server release/patch, Erlang/OTP và JDK thực tế.
- [ ] Dải RabbitMQ ↔ Erlang nằm trong ma trận hỗ trợ chính thức.
- [ ] Đã chọn AMQP 0.9.1, AMQP 1.0 hay Stream theo yêu cầu bài học.
- [ ] Đã khai báo đúng Java client hoặc Spring Boot starter, tránh dependency xung đột.
- [ ] Đã khóa phiên bản image và dependency đủ để người khác dựng lại lab.
- [ ] Đã xác minh cổng 5672, Management UI, username/vhost/permissions.
- [ ] Đã publish và consume ít nhất một thông điệp thành công.
- [ ] Đã hiểu publisher confirm khác consumer acknowledgement.
- [ ] Đã biết cách xem logs, CLI status, dependency tree khi có lỗi.
- [ ] Đã ghi lại giới hạn của lab một node trước khi thử quorum/cluster.

## 14. Tài liệu chính thức để kiểm tra lại phiên bản

Các liên kết cần mở lại **vào thời điểm thực tế triển khai**, vì ma trận và phiên bản mới sẽ tiếp tục thay đổi:

1. [RabbitMQ — Release Information](https://www.rabbitmq.com/release-information): phiên bản server, ngày phát hành, vòng đời hỗ trợ.
2. [RabbitMQ — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang): ma trận RabbitMQ ↔ Erlang/OTP và ghi chú cho từng release.
3. [RabbitMQ — Installing RabbitMQ](https://www.rabbitmq.com/docs/download): các cách cài và image Docker để bắt đầu.
4. [Docker Hub — RabbitMQ Official Image](https://hub.docker.com/_/rabbitmq): các tag image `-management`, phiên bản và kiến trúc được hỗ trợ.
5. [RabbitMQ — Java Client Library](https://www.rabbitmq.com/client-libraries/java-client): thư viện Java AMQP 0.9.1 và phiên bản phát hành.
6. [RabbitMQ — Java Libraries Support](https://www.rabbitmq.com/client-libraries/java-versions): vòng đời hỗ trợ và dải JDK.
7. [Spring Boot — AMQP Reference](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starter và cấu hình theo giao thức ở phiên bản Spring Boot hiện hành.
8. [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java, Maven, Gradle, Spring Framework.
9. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): API Spring, @RabbitListener và RabbitTemplate.
10. [RabbitMQ — Upgrade Guide](https://www.rabbitmq.com/docs/upgrade): đường nâng cấp phiên bản và feature flags.

**Ghi nhớ:** chọn phiên bản cho RabbitMQ là chọn **một tổ hợp có chứng cứ**: server phù hợp Erlang, Java/Spring phù hợp JDK, client dùng đúng giao thức, và bộ phiên bản thực tế được kiểm tra bằng kết nối gửi–nhận. Khi tiêu chí này đạt, các bài tiếp theo về routing, độ tin cậy, giới hạn tải và vận hành cụm mới có nền tảng đáng tin cậy.
