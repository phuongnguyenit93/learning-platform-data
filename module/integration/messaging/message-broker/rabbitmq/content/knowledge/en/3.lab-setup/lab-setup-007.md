# Gắn volume và kiểm chứng dữ liệu RabbitMQ sau khi khởi động lại

## 1. Mục tiêu và bối cảnh

Trong chương **Môi trường thực hành**, bạn sẽ chạy RabbitMQ bằng Docker Compose, gắn **volume** vào thư mục dữ liệu của broker và kiểm chứng rằng một queue cùng thông điệp quan trọng vẫn tồn tại sau khi RabbitMQ khởi động lại. Đây là bước nền trước khi thực hành publisher confirm, consumer acknowledgement, retry, dead-letter queue, quorum queue và vận hành cụm.

Sau bài lab, bạn có thể:

- Giải thích vì sao dữ liệu lưu trong lớp ghi của container có thể mất khi container bị xóa và tạo lại.
- Gắn Docker **named volume** vào đường dẫn dữ liệu `/var/lib/rabbitmq` của RabbitMQ.
- Khởi tạo **durable queue**, gửi **persistent message** và chờ **publisher confirm** bằng Java client.
- Phân biệt phép thử **restart cùng container** với phép thử **recreate container**; kiểm chứng cả tên queue lẫn nội dung message sau từng lần.
- Nhận diện tình huống message biến mất do ack, queue không durable, message không persistent, volume bị xóa hoặc tên node thay đổi.
- Biết giới hạn của volume: persistence cục bộ không thay thế backup, cơ chế chịu lỗi đa nút hay idempotency của consumer.

**Kịch bản:** Order Service phát sự kiện đơn hàng `order.created`. Để mô phỏng, ta lưu payload `lab-volume-check-001` vào queue `lab.persistence.q` và **chưa khởi chạy consumer**. Sau khi tạo lại container RabbitMQ, bài lab phải đọc được chính xác payload này.

> Các lệnh dành cho môi trường Docker trên máy cá nhân có Docker Engine và Docker Compose V2 (cú pháp `docker compose`). Tài khoản, mật khẩu và cổng được sử dụng chỉ phục vụ lab trên máy tin cậy. Không đưa cấu hình mẫu lên máy chủ công khai.

## 2. Dữ liệu RabbitMQ nằm ở đâu và điều gì cần bền vững?

Docker container có lớp filesystem ghi riêng. Khi **restart chính container đó**, lớp ghi thường còn nguyên. Khi **remove/recreate container**, lớp ghi của container cũ biến mất. Docker **volume** tồn tại độc lập với vòng đời container và có thể gắn lại vào container mới.

RabbitMQ lưu dữ liệu node tại thư mục dữ liệu, trong ảnh Docker chính thức thông dụng là **`/var/lib/rabbitmq`**. Khi gắn volume vào thư mục này, dữ liệu bền vững của RabbitMQ được ghi trong volume, bao gồm metadata/topology và nội dung thông điệp theo cơ chế lưu trữ của broker.

```mermaid
flowchart LR
    H["Máy chạy Docker<br/>named volume rabbitmq_data"] <-->|"mount /var/lib/rabbitmq"| C["RabbitMQ container A<br/>node rabbit@rabbitmq-lab"]
    C -. "xóa/tạo lại container" .-> N["RabbitMQ container B<br/>cùng node name"]
    H <-->|"mount lại cùng volume"| N
    N --> Q["Durable queue +<br/>persistent messages"]
```

Volume là **một điều kiện** để giữ dữ liệu, nhưng chưa đủ. Trong RabbitMQ còn có các thuộc tính quyết định message có sống sót qua quá trình restart hay không.

| Lớp bảo vệ | Cấu hình/hoạt động | Vai trò |
| --- | --- | --- |
| Lưu dữ liệu ngoài vòng đời container | Mount volume vào `/var/lib/rabbitmq` | Giữ dữ liệu broker khi container bị thay thế |
| Queue tồn tại sau restart | `durable=true` | Broker duy trì định nghĩa queue khi khởi động lại |
| Message được lưu bền vững | Publish với `delivery_mode=2` (persistent) tới durable queue thích hợp | Đề nghị broker lưu bền message để có thể khôi phục |
| Publisher biết broker đã nhận trách nhiệm | Bật **publisher confirms** và chờ confirm | Giảm tình huống ứng dụng tưởng đã gửi thành công khi broker chưa nhận ổn định |
| Consumer không xóa message quá sớm | **Manual acknowledgement**, chỉ ack sau khi nghiệp vụ hoàn thành | Tránh xóa message khỏi queue trước khi xử lý xong |
| Chịu lỗi máy/nút | Nhân bản phù hợp (ví dụ **quorum queue**), giám sát, backup | Bảo vệ khỏi sự cố vượt quá vòng đời một container |

**Ba điều dễ nhầm:**

1. **Queue durable không có nghĩa mọi message đều persistent.** Với classic queue, gửi transient message không tạo cùng cam kết khôi phục như gửi persistent message.
2. **Persistent message không cứu được một queue không durable.** Phải xem cả cách khai báo queue và thuộc tính message.
3. **Một message đã được consumer ack và broker xóa thì không xuất hiện lại chỉ vì có volume.** Lab cố ý không chạy consumer trong lúc kiểm chứng.

Việc dữ liệu được khôi phục sau restart cũng **không phải** bảo đảm chính xác một lần (*exactly once*) cho nghiệp vụ. Có thể nhận lại message sau lỗi kết nối hoặc sau khi consumer xử lý xong nhưng chưa ack. Các bài sau sẽ xử lý idempotency và redelivery.

## 3. Tạo Docker Compose có named volume

Trong một thư mục thực hành riêng, tạo tệp `compose.yaml` với nội dung:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    environment:
      RABBITMQ_NODENAME: rabbit@rabbitmq-lab
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq_data:
```

Ý nghĩa các dòng quan trọng:

- `image: rabbitmq:4-management`: ảnh RabbitMQ thuộc nhánh major 4 có Management UI. Khi triển khai lâu dài, **pin phiên bản cụ thể hoặc digest** để lần chạy sau không tự đổi phiên bản ngoài ý muốn.
- `hostname: rabbitmq-lab` và `RABBITMQ_NODENAME`: giữ **Erlang node name ổn định** qua lần recreate. Dữ liệu RabbitMQ gắn với node identity; đổi tên node có thể khiến broker mở vùng dữ liệu khác hoặc không khôi phục như kỳ vọng.
- `ports`: AMQP trên cổng `5672`, Management HTTP trên cổng `15672`. Bind `127.0.0.1` giúp hạn chế truy cập từ bên ngoài máy thực hành.
- `rabbitmq_data:/var/lib/rabbitmq`: **điểm cốt lõi của lab**. Đây là named volume do Docker quản lý; tên Docker thực tế thường được ghép từ Compose project và tên volume.
- `healthcheck`: giúp quan sát tiến trình broker; lệnh `ping` kiểm tra node Erlang phản hồi nhưng không thay thế kiểm thử publish/consume.
- `RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS`: dùng để khởi tạo tài khoản khi broker khởi động **với dữ liệu trắng**. Nếu volume đã có cơ sở dữ liệu, việc sửa biến môi trường không có nghĩa tài khoản hiện hữu sẽ tự được đổi.

Trong lab này dùng named volume vì ít vướng quyền sở hữu file trên Linux, macOS và Docker Desktop hơn bind mount trực tiếp. Với hệ thống thật, hãy bảo vệ credentials bằng cấu hình bí mật phù hợp và bật TLS theo yêu cầu môi trường.

### Khởi động và kiểm tra node

Chạy trong thư mục chứa `compose.yaml`:

```bash
docker compose up -d
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Khi broker đã sẵn sàng, vào **http://localhost:15672**, đăng nhập bằng:

```text
Username: labuser
Password: labpass
Virtual host: /
```

Trong Management UI, kiểm tra phần **Overview** và **Queues and Streams**. Việc đăng nhập thành công xác nhận giao diện quản trị có thể truy cập; bước sau mới chứng minh message persistence.

### Xác nhận volume thật sự được gắn

```bash
docker compose exec rabbitmq sh -c 'test -d /var/lib/rabbitmq && echo "Data directory exists"'
docker volume ls
docker compose ps -q rabbitmq
```

Lệnh `docker volume ls` cho thấy các volume đang tồn tại; Compose thường tạo volume có tên kiểu `<ten-project>_rabbitmq_data`. Bạn có thể xem tên container bằng `docker compose ps` và dùng `docker inspect` để đọc thông tin Mounts, xác nhận đích gắn là `/var/lib/rabbitmq`.

**Lưu ý:** Chỉ nhìn thấy thư mục `/var/lib/rabbitmq` chưa chứng minh rằng volume đúng đã được mount; hãy kiểm tra cấu hình `volumes` và thông tin Mounts. Không chỉnh sửa trực tiếp file dữ liệu RabbitMQ trong volume khi broker đang hoạt động.

## 4. Tạo durable queue và gửi persistent message

Có thể thao tác qua Management UI, nhưng dùng **RabbitMQ Java client** giúp kiểm chứng chính xác ba thao tác: khai báo queue durable, publish với delivery mode persistent và chờ publisher confirm.

Để chạy độc lập, trong **cùng thư mục chứa `compose.yaml`**, tạo một thư mục con cho dự án Maven với Java 17:

```text
rabbitmq-volume-lab/
├── pom.xml
└── src/main/java/RabbitMqVolumeCheck.java
```

Nội dung `pom.xml` tối thiểu:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.rabbitmq</groupId>
    <artifactId>rabbitmq-volume-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Tạo lớp `RabbitMqVolumeCheck` tại `src/main/java/RabbitMqVolumeCheck.java`. Lớp có hai chế độ `publish` và `verify`, **verify chỉ đọc và requeue**, vì vậy không xóa mất bằng chứng của lần kiểm tra kế tiếp.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class RabbitMqVolumeCheck {
    private static final String QUEUE = "lab.persistence.q";
    private static final String EXPECTED_PAYLOAD = "lab-volume-check-001";

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"publish".equals(args[0]) && !"verify".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: publish | verify");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");
        factory.setVirtualHost("/");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            if ("publish".equals(args[0])) {
                // Queue durable, không exclusive, không auto-delete.
                channel.queueDeclare(QUEUE, true, false, false, null);

                // Publisher confirm trên chính channel publish.
                channel.confirmSelect();

                // Default exchange: routing key chính là tên queue.
                channel.basicPublish(
                        "", QUEUE, MessageProperties.PERSISTENT_TEXT_PLAIN,
                        EXPECTED_PAYLOAD.getBytes(StandardCharsets.UTF_8));

                // Chỉ công bố gửi thành công sau broker confirm.
                channel.waitForConfirmsOrDie(10_000);
                System.out.println("Published and confirmed: " + EXPECTED_PAYLOAD);

            } else {
                // Cố ý KHÔNG tạo queue trong bước verify.
                // Nếu queue mất, lệnh passive declare sẽ thất bại.
                channel.queueDeclarePassive(QUEUE);
                GetResponse delivery = channel.basicGet(QUEUE, false);
                if (delivery == null) {
                    throw new IllegalStateException("Queue exists but is empty");
                }

                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    String payload = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                    if (!EXPECTED_PAYLOAD.equals(payload)) {
                        throw new IllegalStateException(
                                "Unexpected payload: " + payload);
                    }
                    System.out.println("Verified persistent payload: " + payload);
                } finally {
                    // Requeue để kiểm thử sau vẫn còn cùng message.
                    channel.basicNack(tag, false, true);
                }
            }
        }
    }
}
```

Từ **thư mục chứa `compose.yaml`**, gọi Maven bằng tùy chọn `-f` và chạy chương trình với đối số `publish`:

```bash
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=publish"
```

Bạn cũng có thể chạy `main()` từ IDE, truyền tham số chương trình `publish` hoặc `verify`. Với cấu trúc package khác, điều chỉnh `exec.mainClass` thành tên lớp đầy đủ.

**Kết quả mong đợi:** `Published and confirmed: lab-volume-check-001`.

Cơ chế kỹ thuật trong ví dụ:

- `queueDeclare(..., true, ...)` yêu cầu queue **durable**. Nếu đã có queue cùng tên nhưng thuộc tính khác, RabbitMQ có thể từ chối khai báo do không tương thích; không sửa dữ liệu cũ bằng cách chạy lại.
- `basicPublish("", QUEUE, ...)` gửi vào **default exchange**, dùng tên queue làm routing key. Đây vẫn là publish qua exchange, không phải kết nối trực tiếp từ publisher tới queue.
- `MessageProperties.PERSISTENT_TEXT_PLAIN` đặt `delivery_mode=2` cho message.
- `confirmSelect()` và `waitForConfirmsOrDie()` giúp publisher phát hiện việc broker chưa confirm publish trong khoảng chờ.
- `basicGet(QUEUE, false)` lấy message với **manual acknowledgement**. `basicNack(..., requeue=true)` đưa message trở lại queue để lặp lại phép thử. Nếu không ack/nack mà đóng channel, RabbitMQ cũng có thể giao lại message chưa ack.
- Lab dùng **classic queue durable** theo mặc định của vhost khi chưa có cấu hình khác. Nếu vhost có default queue type khác, cơ chế storage có thể khác; không thay đổi queue type trên dữ liệu có sẵn khi đang kiểm tra.

> Chạy `publish` **một lần** trên queue mới, vì mỗi lần chạy tiếp theo thêm một thông điệp giống nhau. Nếu đã có dữ liệu cũ, hãy dùng tên queue riêng cho lần thử hoặc ghi nhận số message hiện có để tránh kết luận sai.

### Kiểm chứng lần đầu trước khi restart

Chạy:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged messages
```

Kỳ vọng queue `lab.persistence.q` xuất hiện với `durable=true` và `messages_ready=1` (khi không có consumer nào đang nhận từ queue). Trong Management UI, vào **Queues and Streams → lab.persistence.q** và đối chiếu số message **Ready**.

Sau đó chạy chương trình ở chế độ `verify` để so sánh **nội dung**, không chỉ số lượng:

```bash
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=verify"
```

Kết quả mong đợi: `Verified persistent payload: lab-volume-check-001`. Chương trình trả message lại queue bằng `basicNack`, vì vậy message vẫn còn sẵn cho bước restart tiếp theo. Đây là **mốc kiểm chứng ban đầu**; nếu bước này không thành công, chưa nên tiếp tục và đánh giá persistence.

## 5. Phép thử A: khởi động lại cùng container

```bash
docker compose restart rabbitmq
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Đợi node phản hồi, sau đó chạy lại:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged messages
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=verify"
```

**Pass** khi queue vẫn là durable queue và chương trình in đúng payload `lab-volume-check-001`.

**Giới hạn của phép thử A:** `docker compose restart` thường dừng rồi khởi động **chính container hiện có**, giữ nguyên writable layer của nó. Vì vậy chỉ thử restart **không đủ chứng minh named volume** đang bảo vệ dữ liệu khi container bị thay thế. Cần phép thử B.

## 6. Phép thử B: xóa/tạo lại container nhưng giữ volume

Để chứng minh dữ liệu độc lập với vòng đời container, dùng:

```bash
docker compose up -d --force-recreate rabbitmq
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Tùy thời điểm node khởi tạo lại, lệnh `rabbitmq-diagnostics` có thể cần chạy lại sau khi broker sẵn sàng. **Không xóa volume** và luôn chạy trong cùng Compose project/thư mục cấu hình.

Sau khi container mới sẵn sàng, chạy:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged messages
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=verify"
```

Nếu queue và payload vẫn tồn tại, bước kiểm chứng thành công. Container cũ đã bị thay thế nhưng volume vẫn được gắn vào `/var/lib/rabbitmq`.

Có thể làm một phép thử tương đương bằng `docker compose down` rồi `docker compose up -d` (không thêm `-v`). Trong Docker Compose, `down` mặc định xóa container/network của project nhưng giữ **named volumes**; lệnh `up` sau đó sẽ gắn lại volume nếu tên Compose project và volume không đổi.

### Bảng ghi kết quả

| Mốc đo | Queue `lab.persistence.q` | `messages_ready` dự kiến | Nội dung khi `verify` |
| --- | --- | --- | --- |
| Sau `publish` ban đầu | Tồn tại, durable | 1 | `lab-volume-check-001` |
| Sau `docker compose restart` | Tồn tại, durable | 1 | `lab-volume-check-001` |
| Sau `up --force-recreate` | Tồn tại, durable | 1 | `lab-volume-check-001` |

Số **Ready** có thể dao động trong lúc chương trình `verify` đang lấy và requeue message. Hãy đo sau khi chương trình thoát và **không chạy consumer cạnh tranh**. Nếu có message cũ hoặc chạy `publish` nhiều lần, tổng Ready có thể lớn hơn 1; đánh giá trên tiền đề một queue thử nghiệm mới với đúng một lần publish.

## 7. Phân biệt restart, recreate và xóa volume

| Thao tác | Container | Named volume | Có chứng minh persistence nhờ volume? |
| --- | --- | --- | --- |
| `docker compose restart rabbitmq` | Dùng lại container cũ | Vẫn gắn | **Chưa đủ**: writable layer còn nguyên |
| `docker compose up -d --force-recreate rabbitmq` | Tạo container mới | Gắn lại volume cũ | **Có**, nếu queue/payload còn sau recreate |
| `docker compose down` rồi `up -d` | Container cũ bị xóa, tạo mới | Named volume mặc định vẫn còn | **Có**, nếu dùng cùng project và volume |
| `docker compose down -v` | Container bị xóa | **Volume của project cũng bị xóa** | Không; có thể mất dữ liệu |
| Đổi tên Compose project/volume | Tạo container theo tên project khác | Có thể tạo **volume mới trống** | Không; có thể tưởng dữ liệu mất dù volume cũ vẫn còn |
| Đổi `hostname`/`RABBITMQ_NODENAME` sau khi đã có dữ liệu | Node identity đổi | Volume có thể còn | Có nguy cơ không khôi phục đúng dữ liệu của node cũ |

**Cảnh báo thao tác mất dữ liệu:** Không chạy `docker compose down -v`, `docker volume rm` hoặc lệnh dọn volumes trong lúc muốn giữ dữ liệu của lab. Nếu muốn bắt đầu lại từ đầu, trước hết xác định đúng volume và chấp nhận việc xóa dữ liệu thử nghiệm.

Nếu muốn xem các volume thuộc Docker, dùng `docker volume ls` và `docker volume inspect <ten-volume>` để xác nhận trước khi thực hiện thao tác dọn dẹp.

## 8. Thực nghiệm bổ sung: tại sao chỉ gắn volume là chưa đủ?

Tạo một queue **không durable** tên `lab.transient.q` bằng Management UI, publish một message và xác nhận nó đang có trong queue. Sau khi restart/recreate broker, queue không durable thông thường sẽ biến mất. Đây là phép thử đối chứng với `lab.persistence.q`.

Hoặc tạo **durable queue** nhưng publish message có `delivery_mode=1` (transient). Số message vẫn có thể tồn tại trong một số điều kiện vận hành, nhưng **không được dựa vào đó làm cam kết persistence**. Để kiểm chứng độ bền một cách có ý nghĩa, dùng đúng phối hợp **volume + durable queue + persistent message + publisher confirm**.

Với **quorum queue**, tính bền vững và nhân bản có thêm cơ chế của quorum/Raft. Mount volume của một node vẫn cần thiết, nhưng nó không thay thế việc cấu hình cụm nhiều node, majority và chiến lược backup/khôi phục. Bài lab này là mô hình **một broker**, phù hợp để học persistence qua container lifecycle; chưa chứng minh high availability hay phục hồi khi mất toàn bộ ổ đĩa/host.

## 9. Khắc phục lỗi thường gặp

### 9.1. Queue biến mất sau recreate

Kiểm tra lần lượt:

1. Trong `compose.yaml`, volume có gắn **đúng** `/var/lib/rabbitmq` không?
2. Container mới có gắn lại **cùng named volume**? Bạn có vô tình chạy từ Compose project khác hoặc thay tên volume không?
3. `hostname` và `RABBITMQ_NODENAME` có giữ nguyên giữa hai lần chạy không?
4. Queue ban đầu có `durable=true` không?
5. Có lệnh dọn volume hoặc `down -v` nào đã chạy không?

Không “chữa cháy” bằng cách tự tạo queue mới ngay trong bước kiểm tra: queue mới tồn tại sẽ che dấu việc cấu hình persistence ban đầu thất bại. Trong mã Java, bước `verify` dùng **`queueDeclarePassive`** để tránh điều này.

### 9.2. Queue còn nhưng `messages_ready=0`

- Kiểm tra có consumer nào đã nhận và ack message không. Dữ liệu được xử lý và ack đúng cách thì message **phải biến mất** khỏi queue.
- Kiểm tra `messages_unacknowledged`; message có thể đang chờ consumer ack chứ chưa quay lại trạng thái Ready.
- Xác nhận publish đã dùng `delivery_mode=2`, queue durable và đã nhận publisher confirm.
- Kiểm tra queue có TTL, max-length, auto-delete, dead-letter policy hoặc cấu hình khác làm message chuyển đi/hết hạn không.
- Đối chiếu routing key và exchange: publish thành công ở mức API không tự bảo đảm message có route tới queue. Ví dụ dùng default exchange và routing key đúng tên queue.
- Đảm bảo bạn không chạy phép thử `verify` đồng thời hoặc publish nhiều lần rồi so sánh với kỳ vọng sai.

### 9.3. Container không khởi động được sau khi gắn volume

Xem:

```bash
docker compose ps
docker compose logs rabbitmq
```

Các nguyên nhân thường thấy:

- Quyền ghi của `/var/lib/rabbitmq` không phù hợp, nhất là khi dùng **bind mount** thư mục host.
- Volume chứa dữ liệu từ một node name khác; broker không tự động đổi định danh node để dùng nguyên trạng dữ liệu cũ.
- Thư mục dữ liệu đã có từ phiên bản RabbitMQ không tương thích với ảnh mới; cần kế hoạch nâng cấp theo đường nâng cấp được hỗ trợ.
- Thiếu tài nguyên bộ nhớ hoặc ổ đĩa khiến broker báo alarm.
- Broker đã khởi động một phần nhưng các dịch vụ AMQP/Management chưa sẵn sàng; hãy xem log và trạng thái trước khi lặp publish.

### 9.4. Thay user/password trong Compose nhưng không đăng nhập được

Biến `RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS` thường chỉ phục vụ khởi tạo lần đầu trên database trống. Khi volume đã có dữ liệu, tài khoản vẫn được lưu trong broker; đổi biến môi trường không tự sửa tài khoản cũ. Quản lý user/permissions bằng công cụ quản trị RabbitMQ thay vì xóa volume để đổi mật khẩu.

### 9.5. Muốn xem thư mục RabbitMQ trên máy host

Với **named volume**, Docker quản lý đường dẫn vật lý của volume; không nên trực tiếp sửa các tệp dữ liệu broker. Nếu cần **bind mount** để kiểm soát vị trí lưu, có thể thay đoạn `volumes` của service:

```yaml
    volumes:
      - ./rabbitmq-data:/var/lib/rabbitmq
```

Bind mount phù hợp khi cần sao lưu/quan sát filesystem ở môi trường kiểm soát, nhưng dễ gặp khác biệt quyền sở hữu thư mục và cách chia sẻ tệp trên Linux/Docker Desktop. Chọn **một** trong hai cách mount cho cùng thư mục dữ liệu, và bảo đảm người chạy RabbitMQ có quyền ghi. Không tự sao chép/xóa tệp dữ liệu sống để thay thế quy trình backup nhất quán.

## 10. Liên hệ với độ tin cậy của hệ thống nhắn tin

Một hệ thống nhắn tin bất đồng bộ dùng RabbitMQ cần nhiều lớp bảo vệ phối hợp:

```mermaid
flowchart TD
    P["Publisher"] -->|"Persistent publish"| B["RabbitMQ broker<br/>volume dữ liệu"]
    B -->|"Publisher confirm"| P
    B -->|"Deliver message"| C["Consumer"]
    C -->|"Commit nghiệp vụ"| DB[("Database")]
    C -->|"Ack sau commit"| B
    B -. "Lỗi cần xử lý" .-> D["Retry / Dead-letter"]
    B -. "Tăng khả năng chịu lỗi" .-> Q["Quorum queue / cluster"]
```

- **Volume** bảo vệ dữ liệu node khỏi việc container bị xóa/tạo lại, khi cùng volume vẫn tồn tại và được gắn đúng.
- **Durable queue** và **persistent message** xác định dữ liệu nào cần sống sót sau restart.
- **Publisher confirm** giúp publisher biết broker đã nhận trách nhiệm với publish, nhưng không cho biết consumer đã hoàn tất nghiệp vụ.
- **Consumer acknowledgement** quyết định khi nào broker có thể loại message khỏi queue. Trường hợp consumer xử lý xong rồi chết trước ack có thể dẫn tới redelivery; consumer nên hỗ trợ **idempotency**.
- **Retry và dead-letter** giúp xử lý message lỗi, tránh vòng lặp requeue vô hạn.
- **Quorum queue**, giám sát cụm và backup giúp tăng khả năng chống chịu trước lỗi node/host; một volume trên một máy không chống được mất toàn bộ ổ đĩa.
- **Giới hạn tải** (prefetch, consumer concurrency, producer rate, disk alarms) giúp ngăn backlog làm đầy volume. **Bảo mật** (quyền truy cập, TLS, secret management) bảo vệ dữ liệu và điểm kết nối.

**Quan trọng với vận hành:** Volume không phải bản backup. Một lệnh xóa volume, hỏng ổ đĩa hoặc lỗi dữ liệu có thể làm mất dữ liệu. Trong môi trường sản xuất, cần lịch backup/restore đã kiểm thử, cơ chế lưu trữ phù hợp và theo dõi dung lượng đĩa, số message Ready/Unacked, tốc độ ack, publisher confirm và resource alarms.

## 11. Bài tự kiểm tra

**Câu 1.** Bạn chỉ chạy `docker compose restart` và thấy message còn. Có thể kết luận volume đã hoạt động đúng không?

**Đáp án:** Chưa. Restart giữ container cũ; cần phép thử tạo lại container nhưng giữ named volume, sau đó xác nhận queue và payload.

**Câu 2.** Một queue được khai báo `durable=true` nhưng publisher gửi message transient. Đã đủ cam kết message sống sót sau restart chưa?

**Đáp án:** Chưa. Cần dùng persistent message và publisher confirm cùng với queue durable và lưu trữ đúng cấu hình.

**Câu 3.** Sau khi consumer xử lý thành công và gửi ack, message có nên còn trong queue sau restart không?

**Đáp án:** Không. Ack cho broker biết delivery đã xử lý, message có thể được xóa. Kiểm chứng persistence phải dùng message chưa được ack/xóa.

**Câu 4.** Sau `docker compose down` rồi `up -d`, queue biến mất. Hai nhóm nguyên nhân cần kiểm tra đầu tiên là gì?

**Đáp án:** (1) Volume không còn hoặc không được gắn lại đúng; (2) queue/message không được thiết lập bền vững. Đồng thời kiểm tra project name và Erlang node name.

**Câu 5.** Vì sao bước `verify` gọi `queueDeclarePassive` thay vì `queueDeclare`?

**Đáp án:** Để không tự tạo queue mới trong lúc kiểm tra. Nếu queue biến mất sau restart, phép thử phải thất bại rõ ràng.

**Câu 6.** Trong Compose, lệnh nào có thể xóa named volume của project và phá hỏng bằng chứng của lab?

**Đáp án:** `docker compose down -v`. Chỉ dùng khi muốn chủ động xóa toàn bộ dữ liệu lab và đã xác nhận phạm vi ảnh hưởng.

## Tổng kết thực hành

Bài lab chỉ đạt khi **cùng queue durable và cùng payload persistent** được xác nhận trước khi restart, sau khi restart và sau khi recreate container, trong khi container mới sử dụng lại đúng Docker volume. Hãy ghi nhận ít nhất ba mốc kiểm tra trong bảng kết quả ở mục 6.

Khi đã nắm được sự khác biệt giữa container lifecycle, RabbitMQ durability và cơ chế publisher/consumer xác nhận, bạn có nền tảng để triển khai các bài tiếp theo về **publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm** một cách có kiểm chứng.

### Tài liệu tham khảo

- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Compose — `down` command](https://docs.docker.com/reference/cli/docker/compose/down/)
