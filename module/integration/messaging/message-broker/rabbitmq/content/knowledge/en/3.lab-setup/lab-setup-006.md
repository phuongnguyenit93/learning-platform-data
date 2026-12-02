# Tạo virtual host riêng cho ứng dụng

Trong RabbitMQ, **virtual host (vhost)** là một không gian tên logic dành cho exchange, queue, binding và quyền truy cập. Khi nhiều ứng dụng cùng sử dụng một broker hoặc cluster, tạo vhost riêng giúp tránh đặt trùng tên tài nguyên, định tuyến nhầm thông điệp và cấp quyền quá rộng. Bài thực hành này hướng dẫn tạo một vhost, một tài khoản ứng dụng, một luồng gửi/nhận và kiểm tra kết nối từ Java hoặc Spring AMQP.

Đây là bài thuộc chương **Môi trường thực hành** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, hướng tới việc xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ. Kết quả của lab là nền tảng để thử nghiệm publisher confirm, consumer acknowledgement, retry, dead-letter queue, quorum queue, giới hạn tải, bảo mật và vận hành cluster ở các bài tiếp theo.

## 1. Mục tiêu và cấu trúc của lab

Sau khi hoàn thành, người học có thể:

1. Tạo vhost riêng bằng **Management UI** hoặc **rabbitmqctl**.
2. Tạo user ứng dụng và giới hạn quyền theo vhost cùng mẫu tên tài nguyên.
3. Khai báo direct exchange, durable queue và binding trong đúng vhost.
4. Gửi thông điệp thử, xác minh routing, và kết nối bằng RabbitMQ Java Client hoặc Spring AMQP.
5. Nhận diện lỗi do sai tên vhost, thiếu quyền, sai binding và nhầm hostname khi chạy Docker.
6. Giải thích được ranh giới cô lập logic và trách nhiệm vận hành của RabbitMQ.

Các tên dùng xuyên suốt bài:

| Thành phần | Giá trị trong lab |
| --- | --- |
| Vhost của ứng dụng | **lp-orders-dev** |
| User của ứng dụng | **lp-orders-app** |
| Direct exchange | **lp.events** |
| Queue | **lp.jobs** |
| Binding/routing key | **jobs.created** |
| Cổng AMQP | **5672** |
| Cổng Management UI | **15672** |

Sơ đồ hoạt động:

~~~mermaid
flowchart TB
    P["Publisher Java / Spring AMQP"] -->|"jobs.created"| E
    subgraph B["RabbitMQ broker / cluster"]
        subgraph V["Vhost: lp-orders-dev"]
            E["Direct exchange: lp.events"]
            Q[("Queue: lp.jobs")]
            E -->|"binding jobs.created"| Q
        end
        R["Vhost khác: /"]
    end
    Q --> C["Consumer Java / Spring AMQP"]
~~~

Publisher, exchange, queue và consumer ở sơ đồ đều sử dụng **lp-orders-dev**. Vhost khác như **/** không tự động nhìn thấy hoặc nhận thông điệp từ những tài nguyên này.

## 2. Chuẩn bị môi trường RabbitMQ

Cần có RabbitMQ đang chạy, tài khoản có quyền quản trị vhost/user, và một trong hai phương thức thao tác: **giao diện Management UI** hoặc **rabbitmqctl**. Nếu đơn vị học đã cung cấp broker, có thể dùng trực tiếp với thông tin kết nối được cấp; không cần dựng broker mới.

### 2.1. Chạy thử RabbitMQ bằng Docker (tùy chọn)

Trên máy đã có Docker Desktop và Docker Compose, tạo **compose.yaml** trong thư mục lab:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    container_name: rabbitmq-lab
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labadmin
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_ADMIN_PASSWORD}
    volumes:
      - rabbitmq_lab_data:/var/lib/rabbitmq

volumes:
  rabbitmq_lab_data:
~~~

Đặt **RABBITMQ_ADMIN_PASSWORD** bằng mật khẩu mạnh trong môi trường hoặc tệp **.env** (không commit vào Git):

~~~dotenv
RABBITMQ_ADMIN_PASSWORD=replace-with-a-strong-lab-password
~~~

Chạy:

~~~bash
docker compose up -d
docker compose ps
docker exec rabbitmq-lab rabbitmq-diagnostics ping
~~~

Khi broker đã sẵn sàng, mở **http://localhost:15672**, đăng nhập bằng user **labadmin** và mật khẩu đã cấu hình. Image **rabbitmq:4-management** phục vụ môi trường lab có bật giao diện quản trị; khi triển khai thật nên cố định phiên bản image đã kiểm thử, dùng TLS, quản lý secret và kiểm soát truy cập mạng. Ví dụ trên bind cổng vào **127.0.0.1** để không vô tình mở dịch vụ cho máy khác.

**Lưu ý về volume:** các biến tạo tài khoản mặc định dùng cho lần khởi tạo dữ liệu broker. Nếu volume đã có dữ liệu, thay biến môi trường rồi khởi động lại container không nhất thiết đổi mật khẩu của user hiện hữu. Cần đổi mật khẩu qua công cụ quản trị; không xóa volume nếu còn thông điệp hoặc định nghĩa tài nguyên cần giữ.

## 3. Bước 1 — Tạo virtual host

Có thể chọn một trong hai cách.

### Cách A: Management UI

1. Đăng nhập **Management UI** bằng tài khoản quản trị.
2. Vào **Admin → Virtual Hosts** (tên/vị trí mục có thể khác nhẹ giữa các phiên bản).
3. Chọn chức năng thêm virtual host, nhập **lp-orders-dev** rồi xác nhận.
4. Kiểm tra **lp-orders-dev** xuất hiện trong danh sách.

Tạo vhost chỉ sinh ra không gian tên; **user ứng dụng chưa có quyền trên vhost mới** nếu chưa được cấp quyền.

### Cách B: rabbitmqctl

Với broker chạy trong container ở bước chuẩn bị:

~~~bash
docker exec rabbitmq-lab rabbitmqctl add_vhost lp-orders-dev
docker exec rabbitmq-lab rabbitmqctl list_vhosts name
~~~

Nếu RabbitMQ được cài trực tiếp trên máy chủ, chạy **rabbitmqctl** từ môi trường quản trị broker thay vì **docker exec**. Kiểm tra danh sách trước khi tạo để tránh thực hiện lại lệnh trên vhost đã tồn tại.

**Kết quả mong đợi:** danh sách vhost có tên **lp-orders-dev**. RabbitMQ thường có vhost mặc định **/**, cũng là một không gian tên riêng. Một vhost mới không có nghĩa một node RabbitMQ hoặc máy chủ riêng được tạo ra.

## 4. Bước 2 — Tạo tài khoản ứng dụng và cấp quyền

Không nên dùng tài khoản quản trị trong ứng dụng để publish và consume. Bài lab sẽ dùng user riêng tên **lp-orders-app**.

### 4.1. Tạo user

Trong **Admin → Users**, tạo:

| Trường | Giá trị |
| --- | --- |
| Username | **lp-orders-app** |
| Password | Mật khẩu mạnh mới, do người học tự tạo |
| Tags | Để trống nếu chỉ kết nối AMQP, không cần quản trị |

Lưu mật khẩu trong biến môi trường **RABBITMQ_APP_PASSWORD** tại máy chạy Java/Spring. Không ghi mật khẩu thật trong mã nguồn hoặc lịch sử lệnh shell. Nếu dùng quy trình tạo user bằng CLI, chọn cách nhập mật khẩu an toàn được phiên bản RabbitMQ hỗ trợ.

### 4.2. Cấp quyền trong đúng vhost

RabbitMQ cấp ba nhóm quyền chính cho từng cặp **user + vhost**:

| Quyền | Vai trò thường gặp |
| --- | --- |
| **configure** | Declare hoặc thay đổi định nghĩa queue/exchange theo thao tác được phép |
| **write** | Publish vào exchange và các thao tác cần quyền ghi tài nguyên |
| **read** | Tiêu thụ queue và các thao tác cần quyền đọc tài nguyên |

Trong lab, ứng dụng có quyền tự tạo exchange, queue và binding, nên ta dùng biểu thức chính quy cho phép ba nhóm quyền trên các tài nguyên có tên bắt đầu bằng **lp.**:

~~~text
configure: ^lp\..*
write:     ^lp\..*
read:      ^lp\..*
~~~

Trong Management UI, chọn user **lp-orders-app**, chọn vhost **lp-orders-dev** ở mục **Permissions**, nhập ba biểu thức trên rồi lưu. Hoặc dùng CLI sau khi đã tạo user:

~~~bash
docker exec rabbitmq-lab rabbitmqctl set_permissions -p lp-orders-dev lp-orders-app "^lp\..*" "^lp\..*" "^lp\..*"
docker exec rabbitmq-lab rabbitmqctl list_permissions -p lp-orders-dev
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lp-orders-app
~~~

Các lệnh trên viết trên **một dòng** nên dùng được cả trong Bash và PowerShell. Dấu **^** chỉ đầu tên; **lp\\.** chỉ chuỗi ký tự **lp.**; phần **.*** khớp phần còn lại. Do đó, **lp.events** và **lp.jobs** được quyền truy cập theo biểu thức, trong khi **other.jobs** không khớp.

Không cấp thêm quyền trên vhost **/** chỉ để ứng dụng kết nối được. Nếu ứng dụng không thể mở connection đến **lp-orders-dev**, hãy kiểm tra tên vhost và quyền hiện có.

**Lưu ý production:** đây là quyền dành cho lab tự khai báo topology. Trong hệ thống thật, người vận hành có thể tạo sẵn exchange/queue/binding rồi cấp quyền giới hạn hơn cho publisher hoặc consumer. Thao tác tạo binding có thể cần quyền kết hợp trên các tài nguyên liên quan; không nên mặc định mỗi lệnh chỉ cần một trong ba nhóm quyền.

## 5. Bước 3 — Khai báo exchange, queue và binding

Để thử nghiệm định tuyến, ta cần một **direct exchange** và một queue cùng thuộc **lp-orders-dev**. Với direct exchange, thông điệp có routing key **jobs.created** được chuyển vào queue được bind với binding key tương ứng.

Trong Management UI:

1. Chọn/bộ lọc đúng **vhost lp-orders-dev**.
2. Trong **Exchanges**, khai báo exchange **lp.events**, loại **direct**, **durable = true**, **auto-delete = false**.
3. Trong **Queues and Streams**, khai báo queue **lp.jobs**, **durable = true**, **auto-delete = false**. Với lab này có thể dùng loại **classic**.
4. Mở trang chi tiết queue **lp.jobs**, tìm mục **Bindings**.
5. Thêm binding từ exchange **lp.events** tới queue **lp.jobs** với routing key **jobs.created**.
6. Kiểm tra exchange, queue và binding hiển thị dưới đúng vhost.

Đọc lại bằng CLI:

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p lp-orders-dev name type durable
docker exec rabbitmq-lab rabbitmqctl list_queues -p lp-orders-dev name durable messages_ready consumers
docker exec rabbitmq-lab rabbitmqctl list_bindings -p lp-orders-dev
~~~

Không thể tạo binding AMQP thông thường từ một exchange thuộc vhost **lp-orders-dev** sang queue thuộc vhost **/**. Nếu cùng tên exchange/queue xuất hiện ở hai vhost, đó vẫn là hai bộ tài nguyên khác nhau.

## 6. Bước 4 — Publish và kiểm chứng routing

Trước khi viết chương trình Java, bạn có thể thử gửi một thông điệp ngay trong Management UI:

1. Chọn vhost **lp-orders-dev**, mở exchange **lp.events**.
2. Tại **Publish message**, nhập routing key **jobs.created**.
3. Điền payload JSON:

~~~json
{
  "eventId": "lab-001",
  "eventType": "jobs.created",
  "jobId": "JOB-1001",
  "source": "rabbitmq-vhost-lab"
}
~~~

4. Publish thông điệp.
5. Mở queue **lp.jobs**. Nếu không có consumer, số **messages_ready** thường tăng thêm một.
6. Dùng chức năng **Get messages** để xem payload. Chọn đúng chế độ ack/requeue: ack thông điệp sẽ làm nó rời queue, còn requeue có thể đưa nó trở lại để consumer nhận.

Nếu đã có consumer đang hoạt động, **messages_ready = 0** không chứng minh publish thất bại: consumer có thể đã nhận và ack ngay. Kiểm tra thêm log consumer và số liệu publish/deliver/ack.

Để xem số liệu queue:

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p lp-orders-dev name messages_ready messages_unacknowledged consumers
~~~

**Nếu exchange nhận thông điệp nhưng queue không nhận:** kiểm tra đúng vhost, tên exchange, loại exchange, routing key và binding key. Thông điệp gửi được vào exchange không mặc nhiên có nghĩa được định tuyến tới queue; các bài sau sẽ đề cập publisher confirms, publisher returns và xử lý trường hợp unroutable.

## 7. Bước 5 — Kết nối từ RabbitMQ Java Client

Với dự án Java đã thêm dependency **com.rabbitmq:amqp-client**, ví dụ dưới đây gửi thông điệp vào vhost **lp-orders-dev**:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class VhostPublishDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("lp-orders-dev");
        factory.setUsername("lp-orders-app");
        factory.setPassword(System.getenv("RABBITMQ_APP_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("lp.events", "direct", true);
            channel.queueDeclare("lp.jobs", true, false, false, null);
            channel.queueBind("lp.jobs", "lp.events", "jobs.created");

            String payload = "{\"eventId\":\"lab-java-001\","
                + "\"jobId\":\"JOB-1002\"}";
            channel.basicPublish(
                "lp.events",
                "jobs.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                payload.getBytes(StandardCharsets.UTF_8)
            );
            System.out.println("Published to lp-orders-dev");
        }
    }
}
~~~

Trước khi chạy, khai báo biến môi trường **RABBITMQ_APP_PASSWORD** cho tiến trình Java bằng mật khẩu đã tạo. Khi chạy app trên máy học và broker chạy Docker có publish port, hostname **localhost** là phù hợp. Nếu chương trình Java chạy trong một container khác, **localhost** là chính container đó; khi các container ở cùng Docker network, thường phải dùng hostname service **rabbitmq**.

Điểm quan trọng nhất là **factory.setVirtualHost("lp-orders-dev")**: vhost được chọn ngay khi tạo connection, không phải lúc gọi **basicPublish**. Các thao tác exchangeDeclare, queueDeclare và queueBind thực hiện trong phạm vi connection này. Payload đặt persistent làm tăng khả năng giữ thông điệp qua một số tình huống khởi động lại cùng với cấu hình tài nguyên phù hợp, nhưng **chưa đủ để bảo đảm publish an toàn**: ví dụ chưa bật publisher confirms hoặc xử lý các tình huống publish thất bại, mất kết nối hay không có đường định tuyến.

## 8. Bước 6 — Kết nối bằng Spring Boot và Spring AMQP

Với Spring Boot, cần dependency **spring-boot-starter-amqp**. Cấu hình **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: lp-orders-dev
    username: lp-orders-app
    password: ${RABBITMQ_APP_PASSWORD}
~~~

Sau đây là một cấu hình Spring AMQP minh họa (lược bỏ import để tập trung vào RabbitMQ):

~~~java
@Configuration
public class RabbitLabTopology {
    @Bean
    public DirectExchange labEvents() {
        return new DirectExchange("lp.events", true, false);
    }

    @Bean
    public Queue labJobs() {
        return QueueBuilder.durable("lp.jobs").build();
    }

    @Bean
    public Binding labJobsBinding(Queue labJobs, DirectExchange labEvents) {
        return BindingBuilder.bind(labJobs)
            .to(labEvents)
            .with("jobs.created");
    }
}
~~~

Các bean exchange, queue và binding có thể được Spring AMQP khai báo tự động khi có RabbitAdmin phù hợp. Nếu ứng dụng thực hiện bước declare, user phải có quyền tương ứng; đó là lý do lab cấp quyền **configure**.

Thêm publisher và consumer:

~~~java
@Component
public class RabbitLabRunner implements CommandLineRunner {
    private final RabbitTemplate template;

    public RabbitLabRunner(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(String... args) {
        template.convertAndSend(
            "lp.events", "jobs.created", "JOB-SPRING-001"
        );
    }
}

@Component
public class RabbitLabConsumer {
    @RabbitListener(queues = "lp.jobs")
    public void handle(String jobId) {
        System.out.println("Received job: " + jobId);
    }
}
~~~

Khi chạy thành công, console của ứng dụng phải ghi dòng tương tự **Received job: JOB-SPRING-001**. **CommandLineRunner** sẽ gửi thêm một thông điệp mỗi lần chạy lại ứng dụng, phù hợp mục đích demo nhưng không phải mẫu phát sự kiện dùng cho production.

Trong chế độ acknowledge **AUTO** thông thường của Spring AMQP listener container, framework ack khi listener xử lý thành công. Nếu listener ném exception, hành vi requeue, reject hoặc retry phụ thuộc cấu hình container. Việc tạo vhost không tự thay đổi các bảo đảm về ack hay retry.

Nếu ứng dụng phải dùng nhiều vhost đồng thời, cần **ConnectionFactory riêng cho mỗi vhost** và gắn RabbitTemplate hoặc listener container với factory thích hợp. Một connection/channel đang mở không thể đổi sang vhost khác theo từng lần gửi.

## 9. Bước 7 — Kiểm tra giới hạn quyền và phạm vi cô lập

Thực hiện kiểm chứng:

1. Liệt kê exchange và queue trong **lp-orders-dev**: phải thấy **lp.events**, **lp.jobs**.
2. Chuyển Management UI sang vhost **/**: hai tài nguyên này không tự xuất hiện ở đây.
3. Kiểm tra quyền **lp-orders-app**: chỉ cần có quyền trên **lp-orders-dev**.
4. Cấu hình client thử kết nối vào vhost **/** bằng **lp-orders-app**; nếu user không được cấp quyền trên **/**, broker từ chối mở kết nối. Sau thử nghiệm, trả cấu hình về **lp-orders-dev**.

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p lp-orders-dev name type
docker exec rabbitmq-lab rabbitmqctl list_queues -p lp-orders-dev name messages_ready
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lp-orders-app
~~~

RabbitMQ có thể chứa các exchange hệ thống trong mỗi vhost; vì thế không nên dự đoán vhost **/** hoàn toàn trống. Điều cần kiểm chứng là **các tài nguyên do bạn tạo trong lp-orders-dev không tự chuyển hoặc dùng chung với vhost khác**.

### Quyền dùng trong lab khác quyền runtime production

Ứng dụng đang có quyền trên cả ba nhóm **configure/write/read** theo tiền tố **lp.** để dễ tự khai báo topology. Khi triển khai thật, nên tách trách nhiệm:

| Thành phần | Quyền thường cần nếu topology đã được tạo sẵn |
| --- | --- |
| Publisher | **write** lên exchange đích; không cần tự tạo queue |
| Consumer | **read** lên queue cần xử lý; không cần tự tạo exchange |
| Tài khoản bootstrap/deploy | Quyền **configure** và các quyền cần để khai báo binding |

Các quyền cần phù hợp cả thao tác framework thực hiện khi khởi động, không chỉ lệnh publish/consume xuất hiện trong business code. Không cấp **.\*** cho mọi tài nguyên ở mọi vhost như cách sửa lỗi nhanh.

## 10. Xử lý lỗi thường gặp

| Triệu chứng | Khả năng xảy ra | Cách xử lý |
| --- | --- | --- |
| **ACCESS_REFUSED** lúc mở connection | Sai user/mật khẩu hoặc thiếu quyền trên vhost | Kiểm tra tên vhost, user và **list_user_permissions** |
| **NOT_FOUND** khi dùng exchange | Exchange chưa được khai báo trong vhost hiện tại | Kiểm tra **lp.events** ở **lp-orders-dev** |
| **ACCESS_REFUSED** lúc declare/bind | Regex không cho phép hoặc thao tác cần quyền kết hợp | Kiểm tra quyền **configure/write/read** trên tài nguyên |
| **PRECONDITION_FAILED** khi declare lại | Thuộc tính khai báo khác exchange/queue đã tồn tại | Đối chiếu **durable**, type, arguments; không xóa queue có dữ liệu |
| Publish thành công nhưng queue không nhận | Routing key hoặc binding không khớp | Kiểm tra **jobs.created** ở cả publisher và binding |
| **messages_ready = 0** | Consumer đã tiêu thụ và ack ngay | Kiểm tra log consumer, **messages_unacknowledged**, số liệu deliver/ack |
| App trong container dùng **localhost:5672** nhưng thất bại | Đang trỏ về chính container ứng dụng | Dùng hostname service **rabbitmq** trên network phù hợp |
| Đổi mật khẩu Compose nhưng không hiệu lực | Tài khoản trong volume cũ vẫn tồn tại | Đổi qua công cụ quản trị; giữ nguyên dữ liệu cần bảo vệ |

Nếu kết nối lỗi **ngay khi mở connection**, hãy kiểm tra host, port, TLS, user, password và vhost. Nếu lỗi xảy ra **sau khi connection đã mở**, xem quyền resource, exchange/queue/binding và trạng thái consumer. Phân biệt hai giai đoạn giúp tìm đúng nguyên nhân thay vì mở rộng quyền không cần thiết.

## 11. Bảo mật, vận hành và giới hạn của vhost

Một vhost **cô lập tên tài nguyên và quyền truy cập**, nhưng **không tạo broker vật lý riêng**. Hai vhost cùng cluster vẫn dùng chung CPU, RAM, đĩa, mạng và có thể cùng chịu tác động của disk/memory alarm, lỗi node hoặc thay đổi cấu hình cluster.

Khi xây dựng môi trường thật:

| Vấn đề | Khuyến nghị |
| --- | --- |
| **Tên vhost** | Đặt rõ ứng dụng và môi trường, ví dụ **orders-dev**, **orders-prod** |
| **Tài khoản** | Dùng user riêng theo ứng dụng/vai trò, tránh tài khoản quản trị cho runtime |
| **Mật khẩu và TLS** | Lưu trong secret manager hoặc biến môi trường an toàn; mã hóa và xác minh kết nối theo yêu cầu |
| **Quyền** | Cấp quyền trên vhost và tài nguyên cụ thể, thường tách quyền khai báo topology |
| **Management UI** | Giới hạn truy cập mạng và tài khoản quản trị |
| **Giới hạn tải** | Giám sát số queue, connection, backlog, prefetch, memory/disk alarm |
| **Độ tin cậy** | Thiết kế publisher confirms, consumer acknowledgements, retry giới hạn và DLQ |
| **Độ sẵn sàng** | Xem xét classic/quorum queue, số node và chính sách cluster |
| **Tách môi trường** | Chọn cluster riêng khi cần cô lập tài nguyên và miền lỗi mạnh |

**Không dùng việc xóa vhost như một thao tác reset tùy tiện.** Xóa vhost có thể làm mất exchange, queue, binding và các thông điệp thuộc vhost đó. Nếu cần dọn lab, xác định chính xác những tài nguyên thử nghiệm và kiểm tra không có ứng dụng khác sử dụng trước khi thao tác.

## 12. Checklist nghiệm thu

Đánh dấu khi đã tự kiểm tra:

- [ ] Vhost **lp-orders-dev** xuất hiện trong danh sách vhost.
- [ ] Tài khoản **lp-orders-app** đã được tạo, có mật khẩu riêng.
- [ ] User có quyền trên **lp-orders-dev**, không cần quyền ở vhost **/**.
- [ ] Exchange **lp.events** là direct exchange trong đúng vhost.
- [ ] Queue **lp.jobs** tồn tại và được khai báo durable.
- [ ] Binding **jobs.created** dẫn từ exchange tới queue.
- [ ] Publish thông điệp và xem được payload ở queue hoặc log consumer.
- [ ] Java/Spring AMQP dùng đúng vhost **lp-orders-dev**.
- [ ] Đã kiểm chứng tài nguyên ở vhost mới không dùng chung namespace với **/**.
- [ ] Có thể giải thích vì sao vhost không thay thế TLS, phân quyền chi tiết, giám sát hoặc cluster riêng.

## 13. Bài tập mở rộng

1. Tạo vhost **lp-orders-test**, khai báo queue cũng tên **lp.jobs** rồi publish thông điệp vào **lp-orders-dev**. Giải thích vì sao queue ở **lp-orders-test** không tự nhận thông điệp này.
2. Tạo user chỉ có quyền **read** trên queue **lp.jobs** của **lp-orders-dev** sau khi topology đã tạo. Thử consume và thử declare một exchange mới để so sánh hành vi; chú ý các thao tác bổ sung của framework.
3. Thay binding key thành **jobs.updated**, giữ publisher gửi **jobs.created** và quan sát kết quả. Khôi phục key đúng và thử lại.
4. Tạm dừng consumer, publish một số thông điệp, theo dõi **messages_ready** và **messages_unacknowledged**; sau đó cho consumer chạy để thấy khả năng đệm tải.
5. Thảo luận cách bổ sung DLQ, retry và quorum queue cho cùng vhost, cùng những giới hạn của việc dùng nhiều vhost trên một cluster.

### Ghi nhớ

**Tạo virtual host riêng là bước đầu để ứng dụng sử dụng RabbitMQ có phạm vi rõ ràng.** Một lab hoàn chỉnh bao gồm: tạo vhost, cấp quyền user, khai báo exchange/queue/binding, publish và consume thử, đồng thời cấu hình Java/Spring AMQP chọn đúng vhost ngay khi kết nối. Vhost giúp tách namespace và phân quyền; độ tin cậy, giới hạn tải và khả năng chịu lỗi vẫn cần được thiết kế qua publisher confirms, acknowledgements, retry, DLQ, quorum queue, bảo mật và vận hành cụm.
