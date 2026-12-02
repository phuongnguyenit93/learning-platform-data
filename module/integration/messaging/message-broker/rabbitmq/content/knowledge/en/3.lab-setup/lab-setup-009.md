# Gửi nhận thông điệp đầu tiên và quan sát số lượng trong queue

> **Chương:** Môi trường thực hành  
> **Bài thực hành:** Gửi nhận thông điệp đầu tiên và quan sát số lượng trong queue  
> **Phạm vi module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, thực hành exchange, queue, binding, routing, gửi nhận qua Java hoặc Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành.

## 1. Mục tiêu và kết quả đầu ra

Sau bài này, bạn có thể:

1. Tạo một queue thử nghiệm và gửi message đầu tiên qua **default exchange**.
2. Nhận message bằng Management UI hoặc RabbitMQ Java Client, đọc nội dung và metadata của message.
3. Theo dõi ba chỉ số **Ready**, **Unacked** và **Total**, giải thích vì sao chúng thay đổi khi gửi, nhận và xác nhận xử lý.
4. Thực hành **manual acknowledgement**: giữ một delivery chưa ACK, quan sát `messages_unacknowledged = 1`, sau đó ACK để số lượng giảm về 0.
5. Phân biệt một message còn nằm trong queue với message đã được phát tới consumer; hiểu điều kiện có thể dẫn tới **redelivery**.
6. Ghi lại kết quả bằng Management UI, HTTP API hoặc `rabbitmqctl` để đối chiếu thay vì chỉ dựa vào dòng log của ứng dụng.

**Điều kiện nghiệm thu:** sử dụng một queue thử nghiệm ban đầu rỗng; thấy tuần tự `Ready=0, Unacked=0` → `Ready=1, Unacked=0` → `Ready=0, Unacked=1` → `Ready=0, Unacked=0`, đồng thời xác nhận message nhận được có payload đúng với message đã gửi. Những chỉ số trên biểu thị **tồn đọng hiện tại**, không phải tổng số message lịch sử.

## 2. Chuẩn bị môi trường

Bài này giả định bạn đã có:

- RabbitMQ đang chạy; listener AMQP 0-9-1 khả dụng trên `127.0.0.1:5672` (hoặc host/cổng do môi trường của bạn cung cấp).
- Management Plugin đã bật và Management UI truy cập được tại `http://127.0.0.1:15672` (hoặc địa chỉ tương ứng).
- Một tài khoản có quyền **configure**, **write** và **read** trong vhost thử nghiệm, và tag thích hợp để vào Management UI.
- Nếu thực hành Java: **JDK 17+** và **Maven 3.9+**, cùng quyền tải dependency từ Maven repository của môi trường.
- Nếu sử dụng Docker: biết tên container đang chạy; ví dụ trong bài dùng tên `rabbitmq-lab`.

Các ví dụ dùng vhost mặc định `/` và queue `lab.first-message.q`. Nếu bạn dùng vhost khác, thay đồng nhất trong UI, Java, API và CLI. **Không dùng tên queue của dịch vụ đang chạy thực tế** để thử lệnh nhận, ACK hoặc xóa message.

### Kiểm tra nhanh trước khi bắt đầu

Trên máy chạy RabbitMQ:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -s listeners
```

Nếu broker trong Docker:

```bash
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q check_running
docker exec rabbitmq-lab rabbitmq-diagnostics -s listeners
```

Tìm AMQP listener trên `5672` và Management HTTP listener trên `15672`, hoặc các cổng được cấu hình thay thế.

**Lưu ý tài khoản:** RabbitMQ thường có user mặc định `guest` chỉ được kết nối từ loopback. Nếu bạn dùng container lab đã tạo với `RABBITMQ_DEFAULT_USER=lab-admin`, hãy dùng chính tài khoản đó khi đăng nhập Management UI và cấu hình Java. Không dùng tài khoản quản trị chia sẻ hoặc mật khẩu production trong ví dụ.

## 3. Hiểu hành trình của một message

Trong AMQP 0-9-1, publisher không tự đặt message vào queue. Publisher gửi tới một **exchange** cùng với **routing key**; exchange định tuyến theo các **binding** đến queue phù hợp. Consumer lấy message từ queue và, với chế độ manual acknowledgement, gửi ACK sau khi xử lý thành công.

```mermaid
flowchart LR
    P["Publisher\nJava hoặc Management UI"] -->|"basic.publish\nexchange='', routingKey=lab.first-message.q"| E{"Default exchange\nloại direct"}
    E -->|"Binding tự động\nkey = tên queue"| Q[("lab.first-message.q")]
    Q -->|"basic.get / basic.deliver"| C["Consumer"]
    C -.->|"basic.ack\nsau xử lý"| Q
```

Trong bài, ta dùng **default exchange** tên chuỗi rỗng `""`. RabbitMQ tự bind mỗi queue vào exchange này bằng tên queue làm routing key. Vì thế câu lệnh tương đương:

```java
channel.basicPublish("", "lab.first-message.q", null, body);
```

sẽ đưa message vào `lab.first-message.q` nếu queue tồn tại và quyền publish hợp lệ. Các bài sau mới cần khai báo topic/direct/fanout exchange riêng và nhiều binding.

### Ba chỉ số cần theo dõi

| Chỉ số trong UI | Tên thường thấy trong HTTP API và CLI | Ý nghĩa |
|---|---|---|
| **Ready** | `messages_ready` | Số message đang sẵn sàng để được giao cho consumer, chưa nằm trong số delivery chờ ACK. |
| **Unacked** | `messages_unacknowledged` | Số message đã được broker giao tới consumer nhưng consumer chưa ACK/NACK xong. |
| **Total** | `messages` | Tổng số message hiện được ghi nhận trong queue: thường bằng `Ready + Unacked` tại cùng thời điểm lấy mẫu. |

Đừng nhầm **Total** với tổng số message từ trước tới nay đã publish. Một message được ACK thành công không còn nằm trong queue nên `Total` giảm. Biểu đồ tốc độ publish/deliver/ack trong Management UI lại phản ánh **rate**, là nhóm số liệu khác với số lượng tồn đọng.

### Dự đoán trạng thái trong bài lab

| Thời điểm | Ready | Unacked | Total | Giải thích |
|---|---:|---:|---:|---|
| Queue mới, rỗng | 0 | 0 | 0 | Chưa có message. |
| Gửi thành công 1 message, chưa có consumer | 1 | 0 | 1 | Message đang chờ được nhận. |
| Consumer nhận với `autoAck=false`, chưa gửi ACK | 0 | 1 | 1 | Message đang *in-flight*; chưa được xác nhận xử lý. |
| Consumer gửi `basic.ack` thành công | 0 | 0 | 0 | Broker giải phóng delivery, message rời queue. |

Bảng giả định **chỉ có một message**, **không có consumer khác**, **không có TTL/overflow policy tác động** và chỉ theo dõi một queue. Management UI và HTTP API cập nhật thống kê theo chu kỳ, vì vậy có thể chậm vài giây so với hành động của ứng dụng. Trong môi trường có tải đồng thời, các giá trị có thể thay đổi quá nhanh để nhìn được trạng thái trung gian.

## 4. Phần A — Gửi và nhận message đầu tiên trong Management UI

Phần này không cần viết Java. Nó giúp bạn hiểu giao diện và kiểm tra nhanh đường đi của một message.

### A1. Tạo queue thử nghiệm

1. Truy cập `http://127.0.0.1:15672` và đăng nhập bằng tài khoản lab.
2. Chọn **Queues and Streams** (một số bản giao diện ghi **Queues**), chọn **Add a new queue**.
3. Chọn **Virtual host** là `/`, **Name** là `lab.first-message.q`.
4. Chọn **Type: Classic** nếu có tùy chọn; chọn **Durable: true**, **Auto delete: false** và để các arguments nâng cao ở mặc định.
5. Nhấn nút tạo queue và mở trang chi tiết của queue.

Nếu môi trường đã có queue cùng tên, **kiểm tra thông số và message hiện có trước khi dùng**. Để có kết quả một message chính xác, dùng queue thử nghiệm trống hoặc tên queue lab khác và sửa đồng bộ mọi ví dụ. Không purge/delete queue có dữ liệu cần giữ.

Tại trang queue mới, kỳ vọng:

```text
Queue: lab.first-message.q
Ready:   0
Unacked: 0
Total:   0
Consumers: 0
```

### A2. Publish một message

Có hai cách phổ biến tùy phiên bản giao diện:

- Vào **Exchanges** → chọn exchange mặc định **(AMQP default)** với tên rỗng `""` → mở khu vực **Publish message**.
- Nếu trang queue có tính năng publish trực tiếp, sử dụng chức năng đó; Management UI vẫn định tuyến message qua exchange.

Điền:

| Trường | Giá trị |
|---|---|
| Exchange | Default exchange (`""`) |
| Routing key | `lab.first-message.q` |
| Payload | `Hello RabbitMQ! Message 001` |
| Payload encoding | `string` nếu giao diện có lựa chọn |
| Delivery mode | `2 / persistent` nếu có lựa chọn |
| Properties/headers khác | Để mặc định |

Nhấn **Publish message** một lần. Nếu giao diện hiện thông báo thành công, chuyển tới trang chi tiết queue và làm mới trạng thái.

**Quan sát kỳ vọng:** `Ready=1, Unacked=0, Total=1`. Trên queue đang mở, dòng message rate có thể khác 0 trong thời gian ngắn rồi trở về 0; điều đó không làm mất message đang chờ.

> Trạng thái “Publish succeeded” ở Management UI chỉ nói về thao tác gửi. Để chứng minh đã đến đúng queue, phải quan sát trạng thái queue hoặc kiểm tra routing/binding.

### A3. Nhận message từ giao diện

Trên trang queue, tìm mục **Get messages**. Chọn lấy **1 message**; với mục đích này, chọn chế độ **ack** (lấy và xác nhận/xóa khỏi queue), không chọn chế độ requeue nếu bạn muốn message được tiêu thụ xong. Tên lựa chọn có thể khác theo phiên bản Management UI.

Nhấn **Get Message(s)**, kiểm tra:

```text
Payload: Hello RabbitMQ! Message 001
Routing key: lab.first-message.q
Exchange: (default exchange, tên rỗng)
```

Sau khi lấy bằng cơ chế ACK và thống kê cập nhật, queue trở lại `Ready=0, Unacked=0, Total=0`.

**Điểm cần hiểu:** thao tác “Get messages” của UI có thể **lấy và ACK rất nhanh**, nên bạn gần như không nhìn thấy `Unacked=1`. Phần Java sau chủ động giữ delivery chưa ACK để bạn quan sát trạng thái đó. Management HTTP API/UI Get messages chỉ phù hợp thao tác kiểm thử, không nên dùng thay consumer ứng dụng cho lưu lượng thực tế.

## 5. Phần B — Java Client: gửi, nhận và giữ message trước ACK

Trong phần này, bạn tạo một chương trình Java chạy ở hai chế độ:

- `send`: khai báo queue nếu chưa có, publish **đúng một** message và chờ publisher confirm.
- `receive`: lấy một message bằng `basicGet(..., false)`, **dừng chờ Enter** trong khi message đang Unacked, sau đó gửi `basicAck`.

Dùng `basicGet` một lần để minh họa trạng thái là lựa chọn có chủ đích cho lab. Ứng dụng làm việc liên tục thường dùng `basicConsume` hoặc `@RabbitListener` của Spring AMQP thay vì lặp polling `basicGet`.

### B1. Tạo cấu trúc dự án Java nhỏ

Trong một thư mục riêng do bạn tự tạo, chuẩn bị:

```text
rabbitmq-first-message/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── FirstMessageLab.java
```

Nội dung `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-first-message</artifactId>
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

Ở đây dùng RabbitMQ Java Client 5.x để dễ chạy trên JDK 17. Trong dự án thực tế, hãy dùng version đã được dự án kiểm soát, kiểm tra tương thích với broker và cập nhật dependency theo chính sách của nhóm phát triển.

### B2. Viết chương trình Java

Nội dung `src/main/java/demo/FirstMessageLab.java`:

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class FirstMessageLab {
    private static final String QUEUE = "lab.first-message.q";

    private static String config(String key, String fallback) {
        String value = System.getenv(key);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            System.err.println("Usage: FirstMessageLab send|receive");
            System.exit(2);
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(config("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(config("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(config("RABBITMQ_VHOST", "/"));
        factory.setUsername(config("RABBITMQ_USER", "guest"));
        factory.setPassword(config("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Tạo queue nếu chưa có; tên/thuộc tính phải tương thích
            // với queue cùng tên đã được tạo từ Management UI.
            channel.queueDeclare(QUEUE, true, false, false, null);

            if ("send".equals(args[0])) {
                sendOne(channel);
            } else {
                receiveOneAndWaitForAck(channel);
            }
        }
    }

    private static void sendOne(Channel channel) throws Exception {
        String text = "Hello RabbitMQ! Message 001";
        byte[] body = text.getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .contentType("text/plain")
                .contentEncoding("UTF-8")
                .deliveryMode(2) // persistent message
                .messageId(UUID.randomUUID().toString())
                .build();

        channel.confirmSelect();
        channel.basicPublish("", QUEUE, properties, body);
        channel.waitForConfirmsOrDie(5_000);

        System.out.println("Published: " + text);
        System.out.println("Broker confirmed publish. Queue: " + QUEUE);
    }

    private static void receiveOneAndWaitForAck(Channel channel)
            throws Exception {

        // false = manual acknowledgement.
        GetResponse response = channel.basicGet(QUEUE, false);

        if (response == null) {
            System.out.println("Queue empty: nothing to receive.");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();
        String text = new String(
                response.getBody(), StandardCharsets.UTF_8);

        System.out.println("Received: " + text);
        System.out.println("Redelivered: " +
                response.getEnvelope().isRedeliver());
        System.out.println("Message currently UNACKED.");
        System.out.println("Observe Ready/Unacked/Total in UI now.");
        System.out.println("Press Enter to ACK the message...");
        System.in.read();

        // ACK bằng đúng channel đã nhận delivery.
        channel.basicAck(tag, false);
        System.out.println("ACK sent. Message processing complete.");
    }
}
```

**Giải thích các lời gọi cốt lõi:**

| Phương thức | Tác dụng trong lab |
|---|---|
| `queueDeclare(QUEUE, true, false, false, null)` | Khai báo queue durable, không exclusive, không auto-delete, không custom arguments. |
| `confirmSelect()` | Bật publisher confirms trên channel gửi. |
| `basicPublish("", QUEUE, properties, body)` | Gửi message đến default exchange, routing key bằng tên queue. |
| `waitForConfirmsOrDie(5_000)` | Chờ broker xác nhận việc publish trong tối đa 5 giây; không đồng nghĩa consumer đã xử lý. |
| `basicGet(QUEUE, false)` | Lấy **một** message và yêu cầu manual ACK; message chưa biến mất cho tới khi ACK/NACK hoặc delivery được xử lý lại. |
| `getDeliveryTag()` | Lấy delivery tag trong phạm vi channel đã nhận. |
| `basicAck(tag, false)` | Xác nhận delivery được xử lý; broker bỏ nó khỏi tập Unacked. |

**Lưu ý về độ bền:** durable queue cộng với persistent message cho phép lưu trữ theo cơ chế queue phù hợp; publisher confirm giúp biết broker đã chấp nhận publish. Bài lab chưa chứng minh chịu lỗi phần cứng/cluster. Với bài toán cần HA, quorum queue và xử lý idempotent sẽ được xét ở phần khác.

### B3. Cấu hình tài khoản

Ví dụ với RabbitMQ mặc định chạy cục bộ có thể sử dụng `guest/guest`. Nếu bạn dùng Docker lab có user `lab-admin`, hãy đặt biến môi trường trước khi chạy:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Chỉ nhập password cho tài khoản lab trên máy của bạn. Với ứng dụng triển khai lâu dài, dùng cơ chế quản lý secrets của môi trường và TLS cho kết nối từ xa; đừng commit password vào source code.

### B4. Gửi một message

Từ thư mục dự án Maven, mở terminal thứ nhất và chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.FirstMessageLab -Dexec.args=send
```

Trên PowerShell có thể đặt các thuộc tính Maven trong dấu nháy kép nếu shell xử lý dấu `=` khác mong đợi:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.FirstMessageLab" "-Dexec.args=send"
```

Output kỳ vọng:

```text
Published: Hello RabbitMQ! Message 001
Broker confirmed publish. Queue: lab.first-message.q
```

Đến Management UI → **Queues and Streams** → `lab.first-message.q`, làm mới thống kê. Khi không có consumer khác:

```text
Ready:   1
Unacked: 0
Total:   1
```

Nếu trước đó đã chạy Phần A và queue trống thì không cần tạo queue lại. Nếu queue còn message cũ, bạn sẽ thấy số lượng cao hơn; hãy dùng queue lab mới hoặc xử lý các message đã có bằng cách được phép trước khi so sánh với bảng.

### B5. Nhận message và cố ý chưa ACK

Mở **terminal thứ hai** ở cùng thư mục Maven, giữ terminal thứ nhất và Management UI sẵn sàng để quan sát. Chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.FirstMessageLab -Dexec.args=receive
```

Hoặc trên PowerShell:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.FirstMessageLab" "-Dexec.args=receive"
```

Output kỳ vọng:

```text
Received: Hello RabbitMQ! Message 001
Redelivered: false
Message currently UNACKED.
Observe Ready/Unacked/Total in UI now.
Press Enter to ACK the message...
```

**Chưa nhấn Enter.** Chương trình đang giữ một delivery được nhận với `autoAck=false`. Quay sang Management UI và làm mới queue, chờ số liệu cập nhật:

```text
Ready:   0
Unacked: 1
Total:   1
```

Tại thời điểm này, message đã được lấy khỏi tập sẵn sàng nhưng broker **vẫn quản lý delivery đang chờ ACK**. Nó chưa bị xác nhận hoàn thành.

Nếu bạn không thấy `Unacked=1`, kiểm tra xem có đúng một phiên nhận đang mở, queue ban đầu có đúng một message, chương trình đang dừng ở lời nhắc Enter và thông tin vhost trong Java trùng với UI hay không.

### B6. ACK và xác nhận queue rỗng

Trở về terminal `receive` và nhấn **Enter**. Output:

```text
ACK sent. Message processing complete.
```

Sau khi giao diện cập nhật:

```text
Ready:   0
Unacked: 0
Total:   0
```

Thực hiện lại chế độ `receive` khi queue đã rỗng, chương trình in:

```text
Queue empty: nothing to receive.
```

Đây là bằng chứng message đã được lấy và ACK. Không thể dựa riêng vào việc chương trình in “Received” để kết luận queue đã hoàn tất xử lý.

## 6. Quan sát không qua giao diện: CLI và HTTP API

UI dễ học, còn CLI/API phù hợp đối chiếu khi dashboard cập nhật chậm hoặc cần thu thập bằng chứng tự động.

### 6.1 RabbitMQ CLI

Trên node cài trực tiếp:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Với Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Ví dụ dòng kết quả trong lúc Java đang chờ ACK:

```text
name                  messages_ready  messages_unacknowledged  messages  consumers
lab.first-message.q   0               1                        1         0
```

**Vì sao `consumers=0` vẫn có message Unacked?** Ví dụ Java dùng `basicGet` một lần, **không đăng ký consumer dài hạn** bằng `basicConsume`. Message vẫn được giao và chờ ACK, nhưng chỉ số `consumers` đếm subscription đang đăng ký, không phải số tiến trình vừa gọi `basicGet`.

Trên Windows PowerShell, có thể dùng lệnh một dòng tương ứng; nếu RabbitMQ cài trực tiếp, thay `rabbitmqctl` bằng `rabbitmqctl.bat` tùy `PATH`.

### 6.2 HTTP API của Management Plugin

Queue nằm trong vhost `/`. Trong URL của HTTP API, vhost này phải được mã hóa thành `%2F`:

```text
GET http://127.0.0.1:15672/api/queues/%2F/lab.first-message.q
```

Ví dụ yêu cầu nhập mật khẩu tương tác:

```bash
curl -i --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.first-message.q"
```

Windows PowerShell:

```powershell
curl.exe -i --user lab-admin "http://127.0.0.1:15672/api/queues/%2F/lab.first-message.q"
```

Thay `lab-admin` bằng user Management UI của bạn. HTTP response thành công có status `200 OK` và JSON về queue, ví dụ các trường:

```json
{
  "name": "lab.first-message.q",
  "vhost": "/",
  "messages_ready": 0,
  "messages_unacknowledged": 1,
  "messages": 1,
  "consumers": 0
}
```

Đây là **ví dụ trích các trường quan tâm**; API thực tế trả thêm nhiều trường, tùy cấu hình và phiên bản. Chỉ số có thể trễ so với CLI và hành động vừa thực hiện. Nếu trả `401`/`403`, kiểm tra tài khoản và quyền truy cập, đừng nhầm với việc queue rỗng.

### 6.3 Các phép đo khác nhau

- **Queue depth (`Ready`):** có bao nhiêu message chờ được giao.
- **In-flight (`Unacked`):** có bao nhiêu delivery đã giao nhưng chưa được xác nhận.
- **Consumers:** số subscription đang gắn vào queue, không nhất thiết bằng số kết nối hoặc số lệnh `basicGet`.
- **Publish/Deliver/Ack rates:** số message mỗi giây trong một khoảng thời gian; khác với các bộ đếm trạng thái hiện tại.
- **Publisher confirm:** xác nhận ở phía publisher rằng broker đã chấp nhận publish; **không** phải consumer acknowledgement.

## 7. Thử nghiệm redelivery khi chưa ACK

Thử nghiệm này giúp bạn nhận ra lý do ứng dụng thật phải xử lý idempotent.

1. Đảm bảo queue trống. Chạy `send` để publish một message.
2. Chạy `receive`, quan sát `Ready=0, Unacked=1`; **chưa nhấn Enter**.
3. Đóng tiến trình consumer đang giữ message (ví dụ Ctrl+C trong terminal thử nghiệm), làm kết nối/channel của nó kết thúc trước khi ACK.
4. Đợi broker phát hiện connection/channel đã đóng; với một delivery chưa ACK, RabbitMQ có thể **requeue message**. Khi không còn consumer nào đang nhận, queue sẽ trở lại `Ready=1, Unacked=0`.
5. Chạy `receive` lần nữa. Bạn có thể thấy `Redelivered: true`, sau đó nhấn Enter để ACK và trả queue về 0.

**Lưu ý:** cờ `redelivered` là gợi ý về việc broker đã giao lại, không phải định danh duy nhất bảo đảm phát hiện mọi tình huống trùng lặp nghiệp vụ. Sau khi broker giao lại một message cho cùng hoặc consumer khác, xử lý ghi DB, gửi email hay trừ tiền có thể bị thực hiện lần nữa nếu ứng dụng không có cơ chế chống trùng.

**Trường hợp Ctrl+C không tạo lại `Ready=1` ngay:** client/connection có thể chưa đóng hoàn toàn hoặc broker chưa kịp phát hiện; xem danh sách connections và cập nhật queue sau một khoảng thời gian. Không nhấn “Purge” để giải quyết điều này vì purge sẽ xóa các message đang ready của queue.

## 8. Câu hỏi “vì sao số lượng không giống mong đợi?”

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra |
|---|---|---|
| Publish có log thành công nhưng `Ready=0` | Consumer khác nhận ngay; sai queue/vhost khi quan sát; message chưa được định tuyến nếu dùng exchange khác. | Đọc `Unacked` và `Total`, xem bindings, vhost, consumer hiện có; kiểm tra publisher confirm/return khi áp dụng. |
| `Ready` tăng 2 thay vì 1 | Bạn đã nhấn Publish hai lần hoặc chạy `send` hai lần. | Xem lịch sử thao tác và queue hiện có; dùng queue lab mới để bắt đầu từ 0. |
| Sau khi nhận mà `Unacked=0` | UI Get messages đã ACK ngay; Java `receive` đã nhấn Enter; hoặc client dùng autoAck. | Kiểm tra chế độ nhận và dừng tại lời nhắc Enter trong Java. |
| Sau ACK, `Total` chưa về 0 | Còn message khác, ACK chưa thành công, hoặc số liệu UI đang trễ. | So sánh CLI/API, log lỗi, chờ một chu kỳ cập nhật. |
| `receive` in “Queue empty” | Queue trống hoặc publisher gửi vào queue/vhost khác. | Kiểm tra đúng `RABBITMQ_VHOST`, tên queue, routing key và `messages_ready`. |
| Channel báo `PRECONDITION_FAILED` khi `queueDeclare` | Queue cùng tên đã tồn tại với durability, auto-delete hoặc arguments không tương đương. | So sánh thuộc tính queue trong UI và code; chọn queue lab khác hoặc dùng cấu hình trùng khớp. |
| Java báo `ACCESS_REFUSED` / `NOT_ALLOWED` | Sai user/pass, user chưa có quyền trong vhost hoặc dùng guest từ kết nối không được phép. | Đối chiếu credentials, vhost permissions và loopback restrictions. |
| Java báo `Connection refused` | Sai host/cổng, listener không hoạt động hoặc Docker chưa publish cổng AMQP. | Kiểm tra `rabbitmq-diagnostics -s listeners` và Docker port mapping. |
| Message trở lại Ready sau khi tắt consumer | Delivery chưa được ACK; broker requeue khi connection/channel đóng. | Đây là hành vi mong đợi của manual ACK; ứng dụng phải xử lý được redelivery. |
| Queue và rate không cập nhật ngay | Management UI có thời gian lấy mẫu/thống kê. | Refresh UI, kiểm tra CLI/API và không kết luận từ một snapshot duy nhất. |

Một queue có nhiều consumer chạy song song không còn bảo đảm bạn nhìn được các trạng thái từng bước như bảng. Để tái hiện, dùng **một queue lab riêng** và bảo đảm không có consumer khác đang đọc queue.

## 9. Liên hệ với Spring AMQP và kiến trúc production

Bài Java ở trên minh họa trực tiếp các thao tác của giao thức. Trong Spring Boot, `RabbitTemplate.convertAndSend(...)` đóng vai trò publisher và `@RabbitListener` thường được dùng để nhận message qua listener container.

```java
// Ví dụ khái niệm: RabbitTemplate đã cấu hình đúng connection/vhost.
rabbitTemplate.convertAndSend("", "lab.first-message.q",
                              "Hello RabbitMQ from Spring");
```

```java
// Ví dụ khái niệm: queue đã tồn tại, listener container được bật.
@RabbitListener(queues = "lab.first-message.q")
public void receive(String payload) {
    System.out.println("Received: " + payload);
}
```

Với listener mặc định do Spring AMQP quản lý, ACK thường được framework thực hiện sau khi callback xử lý xong theo chế độ acknowledge đã cấu hình. Muốn quan sát `Unacked` trong Spring, phải chủ động tạo tình huống đang xử lý hoặc cấu hình manual ack phù hợp; **không tự áp quy tắc dừng Enter của Java `basicGet` lên `@RabbitListener`**.

Từ bài lab này, khi hệ thống phát triển lên nhiều publisher, consumer hoặc nhiều node, cần quan tâm thêm:

- **Publisher confirms và returns:** một lần publish được confirm chưa đủ chứng minh message đã được xử lý; khi dùng exchange/binding khác, theo dõi các trường hợp unroutable.
- **Manual acknowledgement và idempotency:** message có thể giao lại khi mất kết nối trước ACK, nhất là với các thao tác nghiệp vụ quan trọng.
- **Prefetch và giới hạn tải:** nhiều message Unacked có thể là dấu hiệu consumer xử lý chậm hoặc prefetch cao; chỉ số queue phản ánh cả mức tồn đọng Ready lẫn In-flight.
- **Retry và DLX:** không tạo vòng lặp requeue vô hạn; nếu xử lý lỗi, dùng retry có giới hạn và dead-letter queue khi phù hợp.
- **Quorum queue:** phục vụ bài toán HA bằng cơ chế replication, nhưng các khái niệm Ready/Unacked/ACK vẫn cần hiểu; thử nghiệm ở đây không đo khả năng chịu lỗi cluster.
- **Bảo mật và quan sát:** dùng tài khoản riêng với quyền tối thiểu, TLS cho lưu lượng từ xa, metrics và cảnh báo về backlog, tốc độ xử lý, connection/channel và alarm tài nguyên.

## 10. Checklist nghiệm thu và biên bản kết quả

Điền kết quả sau **khi trực tiếp thao tác**:

| Bước kiểm tra | Bằng chứng cần có | Kết quả |
|---|---|---|
| RabbitMQ và Management UI hoạt động | AMQP listener, HTTP listener và giao diện có thể truy cập | PASS / FAIL |
| Queue đúng vhost, ban đầu rỗng | `lab.first-message.q` — Ready 0, Unacked 0, Total 0 | PASS / FAIL |
| Gửi một message | Publish thành công; Ready 1, Unacked 0, Total 1 | PASS / FAIL |
| Nhận trước ACK | Terminal hiển thị đúng payload, dừng trước Enter; Ready 0, Unacked 1, Total 1 | PASS / FAIL |
| ACK sau xử lý | Sau Enter: Ready 0, Unacked 0, Total 0 | PASS / FAIL |
| Đối chiếu số liệu | Ít nhất một lần đọc queue bằng UI, CLI hoặc HTTP API | PASS / FAIL |
| Hiểu thao tác GET của UI | Giải thích vì sao nhận bằng UI có thể không nhìn thấy Unacked | PASS / FAIL |
| (Tùy chọn) Redelivery | Mô tả kết quả khi đóng consumer trước ACK | PASS / SKIP / FAIL |

Mẫu ghi nhận:

```text
Ngày thực hiện:
Môi trường: Native / Docker / VM
RabbitMQ node:
Vhost:
Queue:
Publisher: Management UI / Java
Payload đã gửi:
Sau tạo queue: Ready=..., Unacked=..., Total=...
Sau publish:   Ready=..., Unacked=..., Total=...
Trước ACK:     Ready=..., Unacked=..., Total=...
Sau ACK:       Ready=..., Unacked=..., Total=...
Nguồn số liệu: Management UI / rabbitmqctl / HTTP API
Kết luận: PASS / FAIL
Ghi chú lỗi (nếu có):
```

## 11. Tự kiểm tra kiến thức

1. Trong default exchange, vì sao routing key `lab.first-message.q` đưa message vào queue cùng tên?
2. Khi `Ready=0, Unacked=1, Total=1`, đã có message nào được consumer nhận chưa? Có chắc đã xử lý xong không?
3. Vì sao `Total` không phải số message từng publish trong lịch sử?
4. Khi ACK thành công, ba chỉ số thay đổi như thế nào nếu không có message khác?
5. Tại sao Java dùng `basicGet` mà chỉ số `consumers` vẫn bằng 0?
6. Consumer đã ghi DB nhưng chết trước ACK: khi nhận lại message, nguy cơ nghiệp vụ là gì?
7. Một message publish đã có publisher confirm ACK, điều đó có khẳng định consumer đã nhận hoặc ACK không?
8. Nếu queue được chia sẻ bởi hai consumer đồng thời, liệu bảng dự đoán bốn mốc còn luôn đúng không?
9. Management UI Get messages có phải lựa chọn phù hợp cho worker xử lý hàng nghìn message mỗi giây không?
10. Khi dùng Spring AMQP `@RabbitListener`, điều gì quyết định thời điểm broker nhận ACK?

**Gợi ý đáp án:** (1) Default exchange có binding tự động theo tên queue. (2) Đã nhận nhưng chưa ACK nên chưa xác nhận hoàn tất. (3) Nó đo backlog và in-flight hiện tại. (4) Cả ba về 0. (5) `basicGet` là thao tác lấy một lần, không đăng ký long-lived consumer. (6) Xử lý trùng; cần idempotency. (7) Không; confirm và consumer ACK thuộc hai trách nhiệm khác nhau. (8) Không, trạng thái thay đổi theo lịch nhận/ACK của các worker. (9) Không; dùng `basicConsume` hoặc Spring listener. (10) Chế độ acknowledge của listener container và kết quả callback xử lý.

## 12. Tài liệu tham khảo

- [RabbitMQ AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchange, queue, binding, default exchange và routing key.
- [RabbitMQ Java Tutorial — Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java) — gửi/nhận message đầu tiên với Java.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — connection, channel, consumer và publisher.
- [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual ACK, redelivery và publisher confirms.
- [RabbitMQ Management Plugin](https://www.rabbitmq.com/docs/management) — quan sát queue và metrics trên giao diện web.
- [RabbitMQ HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference) — GET thông tin queue.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — RabbitTemplate, RabbitListener và acknowledge mode.

> **Sau bài lab:** bạn đã nhìn thấy vòng đời một message qua các trạng thái Ready → Unacked → đã ACK. Đây là nền tảng để thiết kế consumer đáng tin cậy, giới hạn prefetch, xử lý retry/dead-letter và đọc metrics khi vận hành RabbitMQ với Java hoặc Spring AMQP.

