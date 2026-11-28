# Thực nghiệm quorum queue khi leader dừng và khi mất đa số

## 1. Mục tiêu và kết quả cần chứng minh

Trong RabbitMQ, **quorum queue** dùng thuật toán đồng thuận Raft để sao chép trạng thái queue giữa nhiều node. Mỗi queue có một **leader** tiếp nhận và điều phối thay đổi trạng thái; các **follower** lưu bản sao. Leader có thể thay đổi sau sự cố. Quorum queue 3 thành viên cần ít nhất **2 thành viên còn hoạt động và có thể liên lạc** để tiếp tục xác nhận các thay đổi.

Sau bài thực hành, bạn có thể:

1. Dựng một RabbitMQ cluster 3 node, khai báo quorum queue 3 thành viên và xác định leader/follower.
2. Dùng Java AMQP client gửi thông điệp persistent và đợi **publisher confirm**; dùng **manual consumer acknowledgement** để kiểm tra dữ liệu.
3. Chủ động dừng node đang giữ leader, quan sát leader được bầu lại và tiếp tục gửi thông điệp qua node còn sống.
4. Dừng thêm một node để làm mất đa số, quan sát thông điệp mới không thể nhận được publisher confirm thành công, rồi khôi phục và đối soát dữ liệu.
5. Phân biệt **cluster còn một node chạy** với **quorum queue còn đủ đa số**, đồng thời hiểu giới hạn của thử nghiệm dừng container so với network partition thực sự.

> Phạm vi: đây là **lab cục bộ** sử dụng Docker Compose, RabbitMQ 4.1 và Java 17+. Các mật khẩu và cookie minh họa chỉ dùng trong lab. Không chạy các lệnh dừng node, xóa volume hoặc thay đổi cluster này trên hệ thống production.

### Dự đoán trước khi chạy

Với số thành viên `N = 3`, đa số cần thiết là `floor(N / 2) + 1 = 2`.

| Tình huống | Thành viên queue còn hoạt động | Kỳ vọng về leader và ghi dữ liệu |
| --- | ---: | --- |
| Bình thường | 3/3 | Có leader; publisher được xác nhận sau khi ghi được commit vào đa số. |
| Dừng một follower | 2/3 | Leader cũ vẫn có thể hoạt động; vẫn xác nhận publish. |
| Dừng leader | 2/3 | Có gián đoạn ngắn để bầu leader mới; sau bầu cử có thể tiếp tục xác nhận publish. |
| Dừng thêm một node | 1/3 | Không có đa số; queue không thể commit thông điệp mới để xác nhận thành công. |
| Khởi động lại một node | 2/3 | Khôi phục đa số; bầu/khôi phục leader và tiếp tục xử lý. |

**Điểm mấu chốt:** thông điệp đã được publisher confirm trước sự cố được bảo vệ theo đảm bảo của quorum queue, với điều kiện đa số thành viên không bị mất vĩnh viễn. Thông điệp **chưa** nhận confirm có trạng thái *chưa xác định* từ phía publisher: không kết luận chắc chắn rằng nó đã được lưu hoặc đã bị mất.

## 2. Chuẩn bị môi trường và sơ đồ

Cần Docker Engine/Docker Desktop có `docker compose`, Java JDK 17+ và Maven 3.9+; nên cấp tối thiểu khoảng 4 GB RAM cho Docker. Trên Windows, chạy các lệnh trong **PowerShell**; trên Linux/macOS chạy trong terminal. Kiểm tra công cụ:

```bash
docker version
docker compose version
java -version
mvn -version
```

Tạo thư mục thử nghiệm riêng, ví dụ `quorum-failover-lab`, rồi tạo file `compose.yaml` trong thư mục đó. Không cần thao tác vào source code của RabbitMQ.

```yaml
services:
  rmq1:
    image: rabbitmq:4.1-management
    hostname: rmq1
    environment:
      RABBITMQ_NODENAME: rabbit@rmq1
      RABBITMQ_ERLANG_COOKIE: local-quorum-demo-cookie
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab123
    ports:
      - "5672:5672"
      - "15672:15672"
    volumes:
      - rmq1-data:/var/lib/rabbitmq

  rmq2:
    image: rabbitmq:4.1-management
    hostname: rmq2
    environment:
      RABBITMQ_NODENAME: rabbit@rmq2
      RABBITMQ_ERLANG_COOKIE: local-quorum-demo-cookie
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab123
    ports:
      - "5673:5672"
    volumes:
      - rmq2-data:/var/lib/rabbitmq

  rmq3:
    image: rabbitmq:4.1-management
    hostname: rmq3
    environment:
      RABBITMQ_NODENAME: rabbit@rmq3
      RABBITMQ_ERLANG_COOKIE: local-quorum-demo-cookie
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab123
    ports:
      - "5674:5672"
    volumes:
      - rmq3-data:/var/lib/rabbitmq

volumes:
  rmq1-data:
  rmq2-data:
  rmq3-data:
```

Mọi container đều nhận AMQP trên cổng nội bộ `5672`. Máy cá nhân truy cập lần lượt qua `localhost:5672`, `localhost:5673`, `localhost:5674`. Giao diện quản trị mở ở `http://localhost:15672` với `lab/lab123` khi `rmq1` đang chạy.

```mermaid
flowchart LR
    P["Java publisher / consumer"] --> A["rmq1 · host 5672"]
    P --> B["rmq2 · host 5673"]
    P --> C["rmq3 · host 5674"]
    A <-->|"Raft: sao chép log"| B
    B <-->|"Raft: sao chép log"| C
    A <-->|"Raft: sao chép log"| C
```

Docker Compose tạo mạng nội bộ để các node liên lạc bằng hostname `rmq1`, `rmq2`, `rmq3`. Ba node dùng **cùng một Erlang cookie**, nhưng **dữ liệu/volume riêng**. Việc các container chạy song song **chưa** đồng nghĩa chúng đã thuộc cùng một RabbitMQ cluster.

### Khởi động và tạo cluster

```bash
docker compose up -d
docker compose ps
docker compose exec -T rmq1 rabbitmq-diagnostics -q ping
docker compose exec -T rmq2 rabbitmq-diagnostics -q ping
docker compose exec -T rmq3 rabbitmq-diagnostics -q ping
```

Chỉ chuyển bước khi cả ba lệnh `ping` thành công. Khi mới khởi động lần đầu, node có thể cần thêm thời gian để sẵn sàng; nếu `ping` thất bại, xem `docker compose logs --tail 80 rmq1` hoặc log của node tương ứng rồi thử lại.

Trên **các node mới tinh chưa có dữ liệu cần giữ**, cho `rmq2` và `rmq3` gia nhập cluster của `rmq1`:

```bash
docker compose exec -T rmq2 rabbitmqctl join_cluster rabbit@rmq1
docker compose exec -T rmq3 rabbitmqctl join_cluster rabbit@rmq1
docker compose exec -T rmq1 rabbitmqctl cluster_status
```

Trong RabbitMQ 4.1, `join_cluster` tự chuẩn bị node để gia nhập; không cần chuỗi `stop_app/reset/start_app` cũ. **Lưu ý:** `join_cluster` làm mất dữ liệu cục bộ của node gia nhập, vì vậy chỉ dùng ở bước dựng lab mới. Đầu ra `cluster_status` cần thể hiện cả `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` trong nhóm **Running Nodes**. Nếu chỉ thấy một node, dừng tại đây và sửa cluster trước khi khai báo quorum queue.

## 3. Tạo Java publisher có confirm và consumer có ack

Trong thư mục lab, tạo `pom.xml` và `src/main/java/lab/QuorumLab.java`. Chương trình dùng RabbitMQ Java Client thuần để người học quan sát trực tiếp xác nhận từ broker; về nguyên tắc, Spring AMQP cũng phải bật publisher confirms và consumer acknowledgements tương ứng.

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.rabbitmq</groupId>
    <artifactId>quorum-failover-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.38.0</version>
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

`src/main/java/lab/QuorumLab.java`:

```java
package lab;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumLab {
    private static final String QUEUE = "lab.quorum.orders";

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                "Cach dung: init|send|drain <host-port> [message-id]");
        }

        String action = args[0];
        int port = Integer.parseInt(args[1]);
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setPort(port);
        factory.setUsername("lab");
        factory.setPassword("lab123");
        factory.setConnectionTimeout(3_000);
        factory.setHandshakeTimeout(5_000);
        factory.setChannelRpcTimeout(5_000);
        factory.setRequestedHeartbeat(10);
        // Moi lan chay la mot phep do doc lap, khong tu reconnect.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            switch (action) {
                case "init" -> {
                    Map<String, Object> options = Map.of(
                        "x-queue-type", "quorum",
                        "x-quorum-initial-group-size", 3);
                    channel.queueDeclare(QUEUE, true, false, false, options);
                    channel.confirmSelect();
                    for (int i = 1; i <= 3; i++) {
                        publishAndConfirm(channel, "before-0" + i);
                    }
                }
                case "send" -> {
                    if (args.length != 3) {
                        throw new IllegalArgumentException("send can message-id");
                    }
                    channel.confirmSelect();
                    publishAndConfirm(channel, args[2]);
                }
                case "drain" -> {
                    int count = 0;
                    GetResponse delivery;
                    while ((delivery = channel.basicGet(QUEUE, false)) != null) {
                        String id = delivery.getProps().getMessageId();
                        String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                        System.out.println("RECEIVED id=" + id + " body=" + body);
                        // Chi ack sau khi da xu ly/thuc hien ghi nhan du lieu.
                        channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
                        count++;
                    }
                    System.out.println("DRAINED count=" + count);
                }
                default -> throw new IllegalArgumentException("Action khong hop le: " + action);
            }
        }
    }

    private static void publishAndConfirm(Channel channel, String id) throws Exception {
        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener((replyCode, replyText, exchange, routingKey,
                                   properties, body) -> {
            returned.set(true);
            System.err.println("BASIC.RETURN " + replyCode + " " + replyText);
        });

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
            .messageId(id)
            .deliveryMode(2) // persistent message
            .contentType("text/plain")
            .build();
        byte[] body = ("order=" + id).getBytes(StandardCharsets.UTF_8);

        // Default exchange route theo ten queue; mandatory bao loi neu khong route.
        channel.basicPublish("", QUEUE, true, properties, body);
        // Co han 7 giay: mat quorum thi timeout/nack/loi la ket qua can ghi nhan.
        channel.waitForConfirmsOrDie(7_000);
        if (returned.get()) {
            throw new IllegalStateException("Thong diep khong duoc route: " + id);
        }
        System.out.println("CONFIRMED id=" + id);
    }
}
```

Chương trình có ba thao tác: `init` khai báo queue và gửi ba thông điệp ban đầu; `send` gửi một ID do người học chỉ định; `drain` đọc các thông điệp còn trong queue rồi `basicAck` **sau khi** in/ghi nhận kết quả. Với `send`, `basicPublish` chỉ là thao tác gửi yêu cầu; **chỉ dòng `CONFIRMED` sau `waitForConfirmsOrDie` thành công** mới chứng minh publisher đã nhận xác nhận. `mandatory=true` cùng `BASIC.RETURN` giúp phát hiện thông điệp không được route đến queue.

Biên dịch và chạy baseline khi **cả ba node còn sống**:

```bash
mvn -q -DskipTests package
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="init 5672"
docker compose exec -T rmq1 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
docker compose exec -T rmq1 rabbitmqctl list_queues name type messages_ready messages_unacknowledged
```

Kết quả mong đợi: có ba dòng `CONFIRMED id=before-01/02/03`, queue `lab.quorum.orders` có type `quorum`, ba thành viên và một leader. `messages_ready` thông thường là `3` vì chưa có consumer nhận; thông số thống kê có thể chậm cập nhật ngắn hạn. Ghi lại **leader thực tế** từ `quorum_status` thay vì suy đoán từ tên container. Với cấu hình mặc định `client-local` và queue được tạo qua `rmq1`, leader ban đầu thường là `rabbit@rmq1`.

Nếu leader không nằm ở `rmq1`, hãy tạo lại môi trường lab sạch hoặc **đổi tên node và cổng kết nối** trong các bước dừng leader theo đúng kết quả `quorum_status`. Tuyệt đối không tuyên bố đã thử lỗi leader nếu node dừng thực tế chỉ là follower.

## 4. Thí nghiệm A — dừng leader, vẫn còn đa số

**Điều kiện đầu vào:** cluster có 3 node đang chạy, `quorum_status` cho thấy queue có 3 member và leader là `rabbit@rmq1`. Nếu leader nằm ở node khác, thay `rmq1` bằng node đó và chọn một cổng AMQP thuộc **node còn sống**.

1. Ghi lại đầu ra `quorum_status`, thời điểm bắt đầu và ba ID đã `CONFIRMED`.
2. Dừng container đang giữ leader (trong ví dụ là `rmq1`). Đây là mô phỏng **node failure**, không phải network partition thuần túy.
3. Đợi các thành viên sống phát hiện mất leader và bầu leader mới; xem `quorum_status` từ một node còn sống.
4. Gửi thông điệp mới qua một node sống, chờ publisher confirm.

```bash
docker compose stop rmq1
docker compose ps
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="send 5673 after-leader-stop-01"
docker compose exec -T rmq2 rabbitmqctl list_queues name type messages_ready messages_unacknowledged
```

**Quan sát mong đợi:** `rabbit@rmq2` hoặc `rabbit@rmq3` trở thành leader; node còn lại là follower. Sau khi bầu leader thành công, `send 5673 ...` in `CONFIRMED id=after-leader-stop-01`. Khoảng gián đoạn lúc bầu leader có thể làm request tạm thời thất bại hoặc bị timeout; thử lại **với ID mới** sau khi xác minh leader đã ổn định. Client đang kết nối trực tiếp tới `rmq1:5672` bị ngắt và cần kết nối lại tới một node sống; quorum queue không tự sửa TCP connection cho client.

Lúc này **khôi phục leader cũ** để tạo lại tiền đề 3/3 cho thí nghiệm tiếp theo:

```bash
docker compose start rmq1
docker compose exec -T rmq2 rabbitmqctl cluster_status
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
```

Đợi đến khi `quorum_status` cho biết cả ba thành viên trở lại trực tuyến. Thành viên vừa trở lại sẽ bắt kịp phần log còn thiếu; leader **không bắt buộc** phải chuyển lại về `rmq1`. Đừng mặc định cứ node cũ chạy lại là nó được bầu leader.

## 5. Thí nghiệm B — mất đa số 2/3 thành viên

**Điều kiện đầu vào:** cả ba member của queue đã online trở lại. Ta cố ý giữ `rmq3` sống và dừng **cả** `rmq1` lẫn `rmq2`. Như vậy queue chỉ còn `1/3` thành viên: dù node còn lại có thể nhận kết nối TCP/AMQP, nó **không có quyền tự mình commit thông điệp mới**.

```bash
docker compose stop rmq1 rmq2
docker compose ps
docker compose logs --tail 60 rmq3
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="send 5674 while-minority-01"
```

Ở lệnh `send`, **kết quả đúng là không có xác nhận thành công**. Tùy thời điểm và trạng thái kết nối, ứng dụng có thể nhận `basic.nack`, timeout khi chờ confirm, lỗi channel/connection hoặc thông báo broker không sẵn sàng. **Không lấy thành công của TCP connect, `basicPublish` trả về hay trạng thái container `Up` làm bằng chứng một message đã được commit.** Với timeout 7 giây của đoạn code, có thể quan sát lỗi; việc timeout không đủ để kết luận message chắc chắn đã bị loại bỏ.

Không xóa queue, dùng `forget_cluster_node`, `force_boot`, `reset` hoặc thay quorum membership để “sửa” việc mất đa số. Các thao tác đó làm thay đổi bài toán đồng thuận hoặc có nguy cơ mất dữ liệu. Thí nghiệm này chỉ yêu cầu **phục hồi một thành viên cũ**:

```bash
docker compose start rmq2
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="send 5673 after-majority-restore-01"
docker compose start rmq1
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
```

Cho các node vừa khởi động thời gian bầu leader/cập nhật Raft; nếu lệnh quản trị bị timeout ngay sau `start`, kiểm tra lại khi node sẵn sàng. Khi đạt `2/3`, kết quả mong đợi là `CONFIRMED id=after-majority-restore-01`; sau khi `rmq1` trở lại sẽ có đủ `3/3` member trực tuyến.

### Đọc và đối soát thông điệp sau phục hồi

Chỉ đọc khi quorum đã ổn định. Dùng một node đang chạy (ví dụ `rmq2` trên host port `5673`):

```bash
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="drain 5673"
docker compose exec -T rmq2 rabbitmqctl list_queues name type messages_ready messages_unacknowledged
```

Các ID **bắt buộc tìm thấy**, miễn là các lần publish tương ứng đã hiện `CONFIRMED` và chưa có consumer khác xử lý:

```text
before-01
before-02
before-03
after-leader-stop-01
after-majority-restore-01
```

`while-minority-01` là trường hợp **chưa được confirm**: việc có hoặc không nhìn thấy nó sau phục hồi **không phải** phép kiểm chứng thông điệp đã được xác nhận. Trong sản phẩm thực, producer phải lưu trạng thái publish, dùng message ID/idempotency key và thiết kế retry an toàn vì khi kết nối đứt, một thông điệp chưa confirm vẫn có khả năng đã được ghi. Consumer `basicAck` sau khi xử lý cũng giúp tránh mất dữ liệu do ack sớm; thiết kế idempotent là cần thiết vì delivery có thể lặp lại.

## 6. Phiếu quan sát và tiêu chí đạt

Điền thông tin thực tế thay vì điền kết quả dự kiến:

| Mốc | Node chạy | Leader đọc từ `quorum_status` | Publisher confirm | Thông điệp liên quan |
| --- | --- | --- | --- | --- |
| T0 — trước lỗi | `rmq1, rmq2, rmq3` | `_____` | Thành công | `before-01..03` |
| T1 — dừng leader | `rmq2, rmq3` | `_____` | Thành công sau bầu lại | `after-leader-stop-01` |
| T2 — phục hồi 3/3 | `rmq1, rmq2, rmq3` | `_____` | Không gửi mới | Kiểm tra thành viên |
| T3 — mất đa số | `rmq3` | Không có leader đủ quorum | Không có confirm thành công | `while-minority-01` |
| T4 — phục hồi 2/3 | `rmq2, rmq3` | `_____` | Thành công sau ổn định | `after-majority-restore-01` |
| T5 — phục hồi 3/3 | `rmq1, rmq2, rmq3` | `_____` | Đối soát khi `drain` | Các ID đã confirm |

Một bài lab đạt yêu cầu khi có đủ bằng chứng sau: (a) cluster từng có 3 node và queue thuộc loại quorum với 3 member; (b) có dấu vết **leader thay đổi** sau khi node leader dừng; (c) trong giai đoạn 2/3, ứng dụng nhận publisher confirm thành công; (d) trong giai đoạn 1/3, không nhận xác nhận ghi thành công; (e) sau khôi phục, các message đã confirm còn đọc được bằng manual ack. Lưu ảnh/sao chép log console chứa node, thời điểm, ID và kết quả, không chỉ chụp số lượng message.

### Phân tích kết quả: câu hỏi tự kiểm tra

1. Vì sao dừng **một** node trong nhóm 3 thành viên vẫn có thể bầu leader, còn dừng **hai** node thì không? Viết phép tính majority.
2. Nếu node dừng là follower, có phải luôn phải bầu leader mới không? Vì sao?
3. Vì sao `basicPublish()` chạy xong mà chưa có publisher confirm thì không đủ bằng chứng dữ liệu đã an toàn?
4. Sau khi leader cũ khởi động lại, tại sao nó có thể tiếp tục làm follower?
5. Nếu producer retry khi không biết kết quả của một lần publish trước, consumer phải phòng tránh điều gì?
6. Kết quả nào trong lab mô phỏng **node mất nguồn**, và tại sao nó chưa thay thế được kiểm thử **chia cắt mạng**?

## 7. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xác minh/xử lý trong lab |
| --- | --- | --- |
| `join_cluster` lỗi, `cluster_status` chỉ có 1 node | Các node chưa sẵn sàng, sai hostname/cookie hoặc volume cũ | Kiểm tra `rabbitmq-diagnostics -q ping`, hostname, cùng Erlang cookie và `docker compose logs`; chỉ dựng lại volume nếu đây là lab và chấp nhận mất dữ liệu lab. |
| `queueDeclare` không tạo được 3 thành viên | Chưa có cluster đủ 3 node hoặc cấu hình queue sai | Kiểm tra `cluster_status` trước khi `init`; xem `quorum_status`, type `quorum` và group size 3. |
| Dừng `rmq1` xong publisher không kết nối được | Vẫn dùng cổng `5672` của node đã dừng | Chuyển sang `5673` hoặc `5674`; quan sát leader thực tế trước khi đánh giá failover. |
| Gửi ngay sau khi dừng leader bị timeout | Leader election chưa hoàn thành | Kiểm tra trạng thái leader từ node sống, rồi thử lại với **ID mới**; ghi nhận thời gian gián đoạn. |
| `while-minority-01` không timeout theo đúng một kiểu lỗi | Kênh hoặc node có thể từ chối hoặc treo RPC trước bước confirm | Ghi rõ loại lỗi và mốc thời gian; tiêu chí là **không có publisher confirm thành công**. |
| Sau khôi phục, số message khác dự tính | Có publish chưa confirm, consumer khác hoặc đã `drain` trước | Đối soát theo `messageId` với danh sách **đã confirm**, không suy luận chỉ từ `messages_ready`. |

### Dọn môi trường

Khi đã lưu xong bằng chứng, dừng môi trường lab:

```bash
docker compose down
```

Lệnh trên giữ lại named volumes để có thể khảo sát tiếp. **Chỉ khi chủ động muốn xóa toàn bộ dữ liệu thử nghiệm** mới chạy:

```bash
docker compose down -v
```

## 8. Mở rộng thử nghiệm

Khi đã nắm vững hai kịch bản chính, thử lặp lại thí nghiệm A với **follower** (leader không đổi), hoặc tạo một quorum queue **5 thành viên** và tính ngưỡng `3/5`: hai node có thể dừng, nhưng node thứ ba dừng sẽ làm mất đa số. Một bước nâng cao khác là mô phỏng network partition bằng công cụ mạng có kiểm soát; khi đó phải xác định rõ **phía nào có đa số**, vì một node vẫn `Up` không đồng nghĩa quorum queue của nó có quyền commit.

Trong vận hành thật, đo thêm thời gian bầu leader, độ trễ publisher confirm, số lần reconnect, unacked deliveries và tỷ lệ redelivery. Thiết kế client nên kết nối lại qua nhiều địa chỉ broker hoặc endpoint cân bằng tải phù hợp, dùng publisher confirms, acknowledgement thủ công và xử lý thông điệp theo kiểu idempotent.

### Tài liệu đối chiếu

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): membership, majority, leader election, data safety, publisher confirms.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): `join_cluster`, node naming và yêu cầu cùng Erlang cookie.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): hành vi khi leader biến mất và ảnh hưởng của mất kết nối.
- [rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status` và các lệnh quản trị quorum queue.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `confirmSelect`, `waitForConfirmsOrDie`, `basicGet`, `basicAck`.
