# Xây dựng nhóm worker với prefetch và acknowledgement thủ công trong RabbitMQ

## Mục tiêu và kết quả thực hành

Trong hệ thống nhắn tin bất đồng bộ, publisher Java/Spring AMQP gửi công việc đến exchange, exchange định tuyến bằng binding/routing key vào queue, nhiều worker cạnh tranh nhận message và gửi **consumer acknowledgement** khi xử lý thành công. Chỉ cần cấu hình sai một lựa chọn như `autoAck=true` hoặc `prefetch=0`, hệ thống có thể nhận quá nhiều message, tạo backlog `unacknowledged`, thất thoát công việc khi worker chết hoặc lặp xử lý không kiểm soát.

Bài thuộc chương **Thực hành tổng hợp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Bạn sẽ tạo một **worker group** thực sự bằng RabbitMQ Java Client: các worker cùng đọc **một queue**, mỗi worker có channel riêng và giới hạn prefetch, tự gửi ACK sau xử lý, requeue một lỗi tạm thời có giới hạn và chuyển lỗi không phục hồi được sang **dead-letter queue (DLQ)**.

**Sau khi học, bạn làm được:**

1. Dựng broker RabbitMQ lab trên Docker, khai báo durable direct exchange, quorum work queue, DLX/DLQ và binding.
2. Viết Java publisher có **persistent messages** và **publisher confirms**; tạo job có ID và thời gian xử lý khác nhau.
3. Chạy **2–3 consumer workers trên cùng queue**, mỗi worker dùng `basicQos(n, false)` và `basicConsume(queue, false, callback)`.
4. Chứng minh số message in-flight được giới hạn bởi prefetch và số consumer, phân biệt `messages_ready` với `messages_unacknowledged`.
5. Thực hành `basicAck` sau khi hoàn tất, `basicNack` khi muốn requeue có kiểm soát, `basicReject(requeue=false)` cho poison message.
6. Mô phỏng worker crash giữa xử lý và ACK, quan sát redelivery và giải thích nhu cầu **idempotency**.
7. Đo throughput, fairness, retry/DLQ, timeout và mở rộng mô hình sang **Spring AMQP `@RabbitListener`**.
8. Phân biệt tính sẵn sàng, độ tin cậy của quorum queue và giới hạn của lab một node.

> **An toàn:** Chỉ chạy ví dụ trên **container/vhost lab**. Một vài lệnh tạo hoặc gửi message; ví dụ `crash` chỉ kết thúc **tiến trình Java worker trong lab**, không tắt RabbitMQ. Không dùng user, password hay queue production. Ví dụ Java được cung cấp để người học tự tạo project; worker biên soạn tài liệu không chạy Java/Maven hoặc chỉnh sửa file ngoài bài được giao.

## 1. Hiểu kiến trúc: một queue, nhiều workers

```mermaid
flowchart LR
    P["Java Publisher"] -->|"jobs.created"| X["hp003.jobs.x<br/>direct exchange"]
    X -->|"binding: jobs.created"| Q["hp003.jobs.q<br/>quorum queue"]
    Q --> W1["Worker-1<br/>channel 1<br/>prefetch n"]
    Q --> W2["Worker-2<br/>channel 2<br/>prefetch n"]
    Q --> W3["Worker-3<br/>channel 3<br/>prefetch n"]
    W1 -.->|"ACK / NACK"| Q
    W2 -.->|"ACK / NACK"| Q
    W3 -.->|"ACK / NACK"| Q
    Q -.->|"reject requeue=false"| DX["hp003.jobs.dlx"]
    DX --> DLQ["hp003.jobs.dlq"]
```

**Điểm cốt lõi:** **Ba workers cùng một queue** là mô hình *competing consumers*. Khi queue giao một delivery tới worker A, nó **không đồng thời giao cùng delivery đó cho B và C**. Nếu A mất connection trước khi ACK, message chưa xác nhận có thể được giao lại cho worker khác.

Khác với **fanout tới ba queues**: fanout sinh một bản **ở mỗi queue**, phù hợp pub/sub; ở bài này một job thông thường chỉ cần **một worker hoàn thành**.

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Publisher | Gửi công việc với ID ổn định, bật confirms | Coi `basicPublish` trả về là job đã được xử lý |
| Direct exchange | Route routing key `jobs.created` | Giữ backlog như queue |
| Quorum work queue | Lưu job, theo dõi ready/unacked, phân phối deliveries | Tự biết DB transaction thành công |
| Worker group | Chạy tác vụ, ACK đúng delivery tag sau xử lý | Chia sẻ một Java `Channel` giữa nhiều worker threads |
| Prefetch | Hạn chế deliveries chưa ACK **trên từng consumer** | Giới hạn tổng số job trong queue |
| DLX/DLQ | Giữ message thất bại hoặc bị từ chối | Tự động khắc phục poison-message logic |

### 1.1. Hai kiểu ACK, hai trách nhiệm

```text
Publisher                      RabbitMQ                      Worker
    | basic.publish              |                             |
    |--------------------------->|                             |
    |<-- publisher confirm ACK --|                             |
    |                            |-------- basic.deliver ------>|
    |                            |                         xử lý DB
    |                            |                         COMMIT DB
    |                            |<------- basic.ack -----------|
    |                            |                             |
```

**Publisher confirm ACK** xác nhận RabbitMQ đã nhận trách nhiệm publication theo semantics broker/queue; **consumer `basicAck`** xác nhận một delivery đã xử lý ở phía consumer. Chúng **không thay thế nhau**. Nếu bạn cần đảm bảo business, commit DB/idempotency phải xảy ra **trước consumer ACK**.

## 2. Prefetch là gì, giới hạn vào đâu?

Một consumer đang xử lý chậm có thể nhận thêm deliveries khi những message trước chưa ACK. `basic.qos` với `prefetch_count` kiểm soát số message ở trạng thái **unacknowledged** broker có thể giao cho consumer.

RabbitMQ mở rộng AMQP 0-9-1 theo hướng **per-consumer prefetch**:

```java
// Gọi trước basicConsume:
channel.basicQos(5, false); // tối đa khoảng 5 in-flight / consumer
channel.basicConsume("hp003.jobs.q", false, deliverCallback, cancelCallback);
```

- `prefetch=1`: consumer thường chỉ có một delivery chưa ACK tại một thời điểm; worker đang bận sẽ không được giao thêm cho đến ACK/NACK.
- `prefetch=5`: broker có thể gửi tối đa năm deliveries chưa ACK đến **mỗi consumer**; xử lý I/O có thể hưởng lợi nhưng có thêm buffering và phân phối có thể không đều.
- `prefetch=0`: **không giới hạn bằng basic.qos** theo ý nghĩa AMQP; **không nên dùng mặc định** với worker có thời gian xử lý lâu.
- `basicQos(n, false)`: `global=false`, tức per-consumer theo RabbitMQ.
- **Không dùng `global=true`** trong bài. Cơ chế global/channel prefetch đã **deprecated và bị vô hiệu hóa mặc định từ RabbitMQ 4.3**.

Đối với quorum queues, RabbitMQ còn áp dụng giới hạn bảo vệ ở phía broker (ví dụ giới hạn prefetch lớn), vì vậy `prefetch=0` không nên được hiểu là vô hạn thật trong mọi queue type. Hãy chọn một giá trị dương có chủ đích và đo thực tế.

### 2.1. Giới hạn in-flight và concurrency không phải một thứ

Với **W consumers** và prefetch **P**, khi mỗi consumer dùng một channel, ước lượng số deliveries đang chờ ACK tối đa là:

\[
U_{\max} \approx W \times P
\]

Ví dụ `3 workers × prefetch 4 ≈ 12 unacked` là **giới hạn lý thuyết của broker delivery** trong trạng thái ổn định, không phải cam kết luôn có đúng 12 message in-flight. Nếu queue rỗng hoặc worker nhanh, số unacked thấp hơn.

| Workers (W) | Prefetch (P) | Tối đa unacked dự kiến | Công việc đang thực thi thật sự |
| ---: | ---: | ---: | --- |
| 1 | 1 | 1 | Một job tại một thời điểm |
| 2 | 1 | 2 | Hai jobs cùng xử lý |
| 3 | 5 | 15 | Nếu callback xử lý tuần tự trên mỗi worker: tối đa **3 jobs đang thực thi**, còn lại chờ |
| 8 | 20 | 160 | Có thể chỉ 8 jobs thực thi nếu một consumer callback/worker |

**Prefetch không tự làm một worker xử lý song song 20 jobs.** Nó chỉ cho phép broker gửi trước và giữ message ở trạng thái unacked. Với worker callback đồng bộ, concurrency chủ yếu do **số worker**.

### 2.2. Vì sao không đặt prefetch cực lớn?

- Worker chậm có thể **giữ nhiều deliveries** mà worker nhanh chưa thể lấy, gây phân phối không đều.
- Message đang unacked không được tính là `ready`; nhìn ready thấp có thể đánh lừa rằng queue đã được xử lý.
- Khi một connection chết, nhiều unacked deliveries phải được requeue, gây **redelivery burst**.
- Payload/unacked lớn có thể tăng memory ở client, broker và mở rộng thời gian recovery.
- Nếu retry sai, prefetch lớn khiến một loạt messages cùng bị requeue hoặc rơi vào delivery-limit khi worker crash liên tục.
- Tăng P quá cao thường không giúp nếu nút cổ chai là DB/API throughput.

### 2.3. Khi nào nên thử tăng prefetch?

Nếu network latency cao, callback async/non-blocking hoặc xử lý rất ngắn, `prefetch=1` có thể giới hạn throughput. Hãy đo:

- Successful consumer ACK/s, job processing p50/p95/p99.
- `messages_ready` tăng hay giảm theo thời gian.
- `messages_unacknowledged` và heap/memory trên consumer.
- Số DB connections, latency, rate limit downstream.
- Redeliveries, duplicates, retry và DLQ khi worker mất kết nối.

**Bắt đầu với P=1 để học fairness**, sau đó thử P=5, 20 và giữ cùng workload. Không đổi P và số worker cùng lúc nếu mục tiêu là xác định biến nào tạo khác biệt.

## 3. Manual acknowledgement: ACK, NACK, reject

| Cách kết thúc delivery | Thao tác Java Client | RabbitMQ hiểu là gì? | Dùng khi |
| --- | --- | --- | --- |
| **ACK** | `basicAck(tag, false)` | Consumer đã xử lý delivery, bỏ trạng thái unacked | Business transaction commit thành công |
| **NACK + requeue** | `basicNack(tag, false, true)` | Chưa xử lý được, đưa lại hàng đợi theo semantics requeue | Lỗi tạm thời **có giới hạn** |
| **NACK không requeue** | `basicNack(tag, false, false)` | Không xử lý lại ở source; dead-letter hoặc discard | Error nên tới DLQ theo policy |
| **Reject không requeue** | `basicReject(tag, false)` | Từ chối delivery; dead-letter/discard | Invalid/poison message |
| **Không ACK vì crash** | Connection/channel đóng khi còn unacked | Broker có thể tự requeue và giao lại | Worker chết, timeout/mất connection |
| **Auto ACK** | `basicConsume(queue, true, callback)` | Broker coi delivery được xử lý ngay khi giao | Chỉ workload chịu mất message; **không dùng ở lab này** |

Trong cả `basicAck` và `basicNack`, đối số thứ hai `multiple=false` nghĩa là xử lý **chỉ delivery tag này**. Dùng `multiple=true` bừa bãi có thể ACK/NACK hàng loạt delivery đang in-flight, kể cả những message chưa commit.

### 3.1. Delivery tag thuộc channel

`deliveryTag` là con số chỉ có ý nghĩa **trên channel đã giao delivery**. Không ACK một delivery từ channel A bằng channel B. Nếu sử dụng tag hai lần, dùng tag không hợp lệ hoặc ACK trên channel khác, broker có thể đóng channel với `PRECONDITION_FAILED`.

Worker trong ví dụ dưới đây có **channel riêng**; callbacks chỉ gửi ACK/NACK trên đúng channel của chính chúng. Trong Spring AMQP, listener container sẽ quản lý channel, nhưng nguyên tắc vẫn giống nhau.

### 3.2. Requeue không đồng nghĩa retry có backoff

`basicNack(tag, false, true)` có thể làm message **sớm được giao lại**, tạo vòng lặp `NACK → deliver → NACK` rất nhanh khi lỗi còn tồn tại. Trong production:

1. Phân biệt lỗi **tạm thời** (timeout DB/network) với lỗi **không thể sửa bằng retry** (schema invalid).
2. Có **max attempts** lưu bền theo business ID, hoặc chuyển message qua retry queue/delayed mechanism.
3. Backoff có giới hạn và theo dõi poison-message count.
4. Dùng DLX/DLQ cho việc điều tra, không drop âm thầm.
5. Với quorum queue RabbitMQ **4.3 trở lên**, `basic.nack(requeue=true)` **không còn làm tăng delivery-count** dùng cho delivery-limit; không trông chờ delivery-limit tự dừng vòng lặp NACK-requeue này.
6. `basic.reject`, consumer crash và các failed deliveries khác có semantics tính delivery-count khác; tham khảo docs của đúng broker version trước khi thiết kế retry policy.

Bài demo chỉ **requeue một lần trong cùng tiến trình Java** bằng một tập ID lưu trong memory. Đây là cách tạo thí nghiệm, **không phải retry tracking bền vững** cho production: restart process làm bộ đếm mất đi.

## 4. Dựng RabbitMQ lab cô lập

### 4.1. Yêu cầu

- Docker Desktop hoặc Docker Engine.
- JDK 17+ và Maven 3.9+.
- Terminal Bash, PowerShell hoặc terminal IDE; Management UI qua trình duyệt.
- Cổng host `5672` (AMQP) và `15672` (Management) đang rảnh.
- Đủ RAM/disk cho container RabbitMQ 4.x; bài này một node chỉ để học, **không mô phỏng HA cluster**.

### 4.2. Khởi động broker

```bash
docker run --rm -d --name rmq-worker-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=worker_lab rabbitmq:4-management
```

Container không dùng volume mount, ports bind vào loopback, user/password chỉ dùng trong lab cục bộ. **Không mang `lab_only_123`, cổng Management HTTP không TLS hoặc ví dụ Docker này sang production.**

Kiểm tra readiness:

```bash
docker ps --filter name=rmq-worker-lab

docker exec rmq-worker-lab rabbitmq-diagnostics -q ping
docker exec rmq-worker-lab rabbitmqctl list_vhosts

# Nếu broker chưa sẵn sàng, đọc log và thử ping lại sau.
docker logs rmq-worker-lab
```

Truy cập UI `http://localhost:15672`, đăng nhập `lab_user / lab_only_123`, chuyển sang vhost `worker_lab`.

**Lưu ý quorum queue:** container chỉ có **một RabbitMQ node**. Quorum queue có thể được tạo để học ACK và quorum queue semantics nhưng không có **đa số độc lập qua ba nodes**; một node mất là toàn bộ lab unavailable. Muốn chứng minh chịu lỗi một node phải dựng cluster ba RabbitMQ nodes, không thuộc phạm vi bài này.

### 4.3. Nếu port host đang bị chiếm

Dùng `-p 127.0.0.1:5673:5672` và `-p 127.0.0.1:15673:15672`, rồi đặt `RABBITMQ_PORT=5673` và mở UI `http://localhost:15673`. Không chạy hai lệnh `docker run` cùng `--name`; nếu đang có container lab, kiểm tra nó thay vì tạo lại bất ngờ.

## 5. Topology thực hành: work queue, dead-letter exchange và DLQ

```mermaid
flowchart LR
    P["Publisher"] -->|"jobs.created"| X["hp003.jobs.x<br/>direct durable"]
    X -->|"binding jobs.created"| Q["hp003.jobs.q<br/>quorum durable"]
    Q -->|"competing deliveries"| W["Worker group"]
    W -->|"basicAck"| OK["Processed"]
    W -->|"basicReject false"| Q
    Q -->|"DLX: jobs.dead"| D["hp003.jobs.dlx<br/>direct durable"]
    D --> DLQ["hp003.jobs.dlq<br/>classic durable"]
```

Để tránh việc nhiều queue type có queue attributes giống tên không tương đương, bài dùng **tên riêng có tiền tố `hp003`**:

| Resource | Loại | Chức năng |
| --- | --- | --- |
| `hp003.jobs.x` | Durable direct exchange | Nhận jobs từ publisher |
| `hp003.jobs.q` | Durable quorum queue | Giữ jobs cho **nhiều workers cùng tiêu thụ** |
| `hp003.jobs.dlx` | Durable direct exchange | Nhận message bị từ chối / hết attempts |
| `hp003.jobs.dlq` | Durable classic queue | Lưu poison jobs để điều tra trong lab |
| Binding `jobs.created` | `jobs.x → jobs.q` | Chuyển job đúng work queue |
| Binding `jobs.dead` | `jobs.dlx → jobs.dlq` | Đưa job bị dead-letter vào DLQ |

**Vì sao DLQ dùng classic?** Để minh họa rằng source work queue và DLQ có thể có type khác nhau. Đây không phải lựa chọn production mặc định; yêu cầu độ bền/replication của DLQ cần thiết kế riêng. Với quorum queue source, chiến lược dead-letter mặc định có thể là **at-most-once transfer**; nếu bắt buộc an toàn dữ liệu khi chuyển sang DLQ, cần nghiên cứu `dead-letter-strategy=at-least-once` và điều kiện cấu hình tương ứng.

### 5.1. Message format có chủ đích

Mỗi job sẽ có body:

```text
job-<runId>-<i>|<workMs>|<mode>
```

Ví dụ:

```text
job-a8f1-001|250|OK
job-a8f1-003|850|CRASH
job-a8f1-007|250|RETRY
job-a8f1-011|250|FAIL
```

- `OK`: xử lý giả lập bằng `Thread.sleep(workMs)` rồi ACK.
- `CRASH`: mặc định xử lý như `OK`. Khi chạy worker ở chế độ `crash`, worker sẽ kết thúc JVM ngay **sau mô phỏng xử lý nhưng trước ACK**.
- `RETRY`: NACK-requeue **một lần** theo ID trong bộ nhớ tiến trình, rồi ACK ở lần tiếp theo.
- `FAIL`: từ chối bằng `basicReject(requeue=false)`, message vào DLQ nếu topology còn đúng.

Các job IDs được giữ nguyên khi broker redeliver. Đừng dùng `deliveryTag` làm ID nghiệp vụ vì tag thay đổi theo channel và có thể thay đổi qua redelivery.

## 6. Tạo dự án Maven và cách chạy

Cấu trúc file người học sẽ tạo trong **một project lab riêng**:

```text
rabbitmq-worker-lab/
├── pom.xml
└── src/main/java/vn/example/WorkerGroupLab.java
```

### 6.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>rabbitmq-worker-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.37.0</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>2.0.17</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Phiên bản RabbitMQ Java Client `5.37.0` là một phiên bản công bố trên Maven Central dùng trong lab; với production hãy chọn phiên bản đã được BOM/security review của dự án phê duyệt. Không cần Spring Boot để chạy chương trình Java Client này.

### 6.2. Biến môi trường lab

Bash:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_PASSWORD=lab_only_123
```

Windows PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_PASSWORD = "lab_only_123"
```

Nếu dùng nhiều terminals để chạy publisher/worker song song, **mỗi terminal cần các biến môi trường trên**. Không để password production trong project file hoặc version control.

### 6.3. Các chế độ chương trình

| Command | Hành vi |
| --- | --- |
| `setup` | Khai báo exchange, work queue, DLX/DLQ và bindings |
| `publish 16` | Gửi 16 jobs vào work queue, gồm job thử CRASH/RETRY/FAIL |
| `work 2 1 normal` | Mở 2 workers, prefetch 1 mỗi worker, chạy tới khi tiến trình dừng |
| `work 2 5 normal` | Mở 2 workers, prefetch 5 mỗi worker |
| `work 1 1 crash` | Một worker kết thúc JVM khi nhận job `CRASH`, trước consumer ACK |

**Thứ tự:** hãy chạy `setup`, khởi động workers hoặc publish theo kế hoạch thí nghiệm, rồi đối chiếu queue metrics. Code không thực hiện queue purge; vì vậy chạy nhiều lần có thể còn message cũ/đã xử lý từ đợt trước.

## 7. Mã Java hoàn chỉnh: publisher và worker group

Tạo `src/main/java/vn/example/WorkerGroupLab.java`:

```java
package vn.example;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;

public final class WorkerGroupLab {
    private static final String EXCHANGE = "hp003.jobs.x";
    private static final String QUEUE = "hp003.jobs.q";
    private static final String ROUTING_KEY = "jobs.created";
    private static final String DLX = "hp003.jobs.dlx";
    private static final String DLQ = "hp003.jobs.dlq";
    private static final String DEAD_KEY = "jobs.dead";

    // CHỈ LAB: đếm retry trong memory của một process.
    // Restart worker làm set này mất dữ liệu, KHÔNG phải durable retry policy.
    private static final Set<String> retriedOnce =
        ConcurrentHashMap.newKeySet();

    private WorkerGroupLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            printUsage();
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setUsername("lab_user");
        factory.setVirtualHost("worker_lab");

        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_PASSWORD");
        }
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("hp003-" + args[0])) {
            provision(connection);

            switch (args[0]) {
                case "setup" ->
                    System.out.println("Topology provisioned.");
                case "publish" -> {
                    int count = args.length > 1
                        ? Integer.parseInt(args[1]) : 16;
                    if (count < 1 || count > 1000) {
                        throw new IllegalArgumentException(
                            "Lab publish count phải trong [1, 1000]");
                    }
                    publishJobs(connection, count);
                }
                case "work" -> {
                    int workers = args.length > 1
                        ? Integer.parseInt(args[1]) : 2;
                    int prefetch = args.length > 2
                        ? Integer.parseInt(args[2]) : 1;
                    boolean crash = args.length > 3
                        && "crash".equals(args[3]);

                    if (workers < 1 || workers > 16
                            || prefetch < 1 || prefetch > 100) {
                        throw new IllegalArgumentException(
                            "Lab workers trong [1,16], prefetch trong [1,100]");
                    }
                    startWorkers(connection, workers, prefetch, crash);
                }
                default -> printUsage();
            }
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void printUsage() {
        System.out.println(
            "Usage: setup | publish [count] | work [workers] [prefetch] [normal|crash]");
    }

    private static void provision(Connection connection)
            throws Exception {
        // Dùng channel quản trị riêng; không declare trên hot path mỗi job.
        try (Channel admin = connection.createChannel()) {
            admin.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            admin.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);

            // DLQ được khai báo trước work queue.
            admin.queueDeclare(
                DLQ, true, false, false,
                Map.of("x-queue-type", "classic"));
            admin.queueBind(DLQ, DLX, DEAD_KEY);

            // Lab dùng x-arguments cố định để tự chạy được;
            // production nên dùng policy cho DLX, tránh config drift.
            admin.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY
                ));
            admin.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
        }
    }

    private static void publishJobs(
            Connection connection, int count) throws Exception {
        try (Channel publisher = connection.createChannel()) {
            // Confirm phía publisher là KHÁC consumer basicAck.
            publisher.confirmSelect();

            publisher.addReturnListener(
                (replyCode, replyText, exchange,
                 routingKey, props, body) ->
                    System.err.printf(
                        "UNROUTABLE code=%d exchange=%s key=%s%n",
                        replyCode, exchange, routingKey));

            String runId = UUID.randomUUID()
                .toString().substring(0, 8);

            for (int i = 1; i <= count; i++) {
                String mode = i == 3 ? "CRASH"
                    : i == 7 ? "RETRY"
                    : i == 11 ? "FAIL" : "OK";
                int workMs = i % 4 == 0 ? 900 : 250;

                String id = String.format(
                    "job-%s-%03d", runId, i);
                String body = id + "|" + workMs + "|" + mode;

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .deliveryMode(2) // persistent
                        .contentType("text/plain")
                        .messageId(id)
                        .build();

                publisher.basicPublish(
                    EXCHANGE, ROUTING_KEY, true,
                    props, body.getBytes(StandardCharsets.UTF_8));

                System.out.printf(
                    "PUBLISH id=%s mode=%s workMs=%d%n",
                    id, mode, workMs);
            }

            // Chờ broker confirms cho batch vừa publish.
            // Nếu timeout/nack: kết quả có thể UNKNOWN, cần outbox.
            publisher.waitForConfirmsOrDie(10_000);
            System.out.println("Batch publisher confirms received.");
            System.out.println(
                "Kiểm tra returns, queue ready và DLQ trong UI/CLI.");
        }
    }

    private static void startWorkers(
            Connection connection, int workerCount,
            int prefetch, boolean crashMode) throws Exception {

        for (int i = 1; i <= workerCount; i++) {
            final int workerId = i;
            final int speedFactor = i == 1 ? 3 : 1;

            // Một channel cho MỘT worker/consumer.
            // Các workers không publish/ACK đồng thời trên cùng Channel.
            final Channel channel = connection.createChannel();
            channel.basicQos(prefetch, false); // per-consumer QoS

            channel.basicConsume(
                QUEUE, false, // autoAck=false => MANUAL ACK
                (consumerTag, delivery) -> {
                    // Java Client tuần tự hóa callbacks trên một channel.
                    onDelivery(
                        workerId, speedFactor, channel,
                        delivery, crashMode);
                },
                consumerTag -> System.out.println(
                    "CANCEL worker-" + workerId
                    + " tag=" + consumerTag));

            System.out.printf(
                "START worker-%d prefetch=%d speedFactor=%d%n",
                workerId, prefetch, speedFactor);
        }

        System.out.println(
            "WORKERS RUNNING. Giám sát UI; Ctrl+C để dừng process.");
        // Chỉ giữ process sống cho lab. Trong service thật dùng
        // lifecycle/health checks và shutdown control của framework.
        new CountDownLatch(1).await();
    }

    private static void onDelivery(
            int workerId, int speedFactor,
            Channel channel, Delivery delivery, boolean crashMode)
            throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        boolean redelivered =
            delivery.getEnvelope().isRedeliver();

        String body = new String(
            delivery.getBody(), StandardCharsets.UTF_8);

        // Thử nghiệm chỉ dùng payload format đơn giản ID|duration|mode.
        // Production phải validate schema, content-type, tenant và auth.
        try {
            String[] parts = body.split("\\|", 3);
            if (parts.length != 3) {
                throw new IllegalArgumentException("Malformed job");
            }

            String id = parts[0];
            int durationMs = Integer.parseInt(parts[1]);
            String mode = parts[2];

            if (durationMs < 0 || durationMs > 10000) {
                throw new IllegalArgumentException(
                    "Job duration ngoài phạm vi lab");
            }

            System.out.printf(
                "RECEIVE worker-%d id=%s tag=%d redelivered=%s mode=%s%n",
                workerId, id, tag, redelivered, mode);

            if ("FAIL".equals(mode)) {
                // Poison message: vào DLX/DLQ, KHÔNG requeue vòng lặp.
                System.err.println("REJECT poison id=" + id);
                channel.basicReject(tag, false);
                return;
            }

            if ("RETRY".equals(mode) && retriedOnce.add(id)) {
                // Chỉ NACK-requeue một lần trong process lab.
                // Không coi cách này là durable retry strategy.
                System.out.println("REQUEUE_ONCE id=" + id);
                channel.basicNack(tag, false, true);
                return;
            }

            // Giả lập business work; worker-1 cố tình chậm gấp 3.
            Thread.sleep((long) durationMs * speedFactor);

            System.out.printf(
                "PROCESS_COMMIT worker-%d id=%s%n",
                workerId, id);

            if ("CRASH".equals(mode) && crashMode) {
                System.err.println(
                    "LAB CRASH before ACK, id=" + id);
                System.err.flush();
                // CHỈ LAB: kết thúc tức thì JVM của worker.
                // Không dùng trong ứng dụng production.
                Runtime.getRuntime().halt(33);
            }

            // Chỉ ACK SAU xử lý/commit thành công.
            channel.basicAck(tag, false);
            System.out.printf(
                "ACK worker-%d id=%s tag=%d%n",
                workerId, id, tag);

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            // Chưa hoàn tất xử lý: trả về queue để worker khác thử.
            channel.basicNack(tag, false, true);

        } catch (RuntimeException invalid) {
            // Trong lab mọi lỗi payload đều được coi là poison.
            // Production cần phân loại transient/invalid, policy retry.
            System.err.println(
                "REJECT invalid job: " + invalid.getMessage());
            channel.basicReject(tag, false);
        }
    }
}
```

### 7.1. Đọc code theo vòng đời

**Provisioning:** `provision(connection)` mở channel quản trị trong từng process lúc startup rồi đóng; các declarations tương đương là idempotent. Không khai báo exchange/queue/binding trên **mỗi job**.

**Publisher:** tạo một channel, bật `confirmSelect()`, publish batch với message persistent và ID, đợi confirms. `mandatory=true` giúp nhận `basic.return` khi không route; production còn cần correlation theo từng publish, outbox và return-tracking đáng tin.

**Workers:** tạo `workerCount` channels riêng, mỗi channel đăng ký **một consumer**, `basicQos(prefetch,false)` trước `basicConsume`. Java Client dispatch callbacks phù hợp channel; mỗi callback ACK/NACK trên đúng channel/delivery tag.

**Processing:** log `PROCESS_COMMIT` là **mô phỏng commit**. Trong hệ thống thực phải có DB transaction và persisted `processed_event_id`. Không coi log line là trạng thái bền vững hay exactly-once.

**RETRY:** dùng `ConcurrentHashMap.newKeySet()` vì callbacks của **nhiều channels** có thể chạy đồng thời. Dữ liệu retry trong memory mất khi process restart, nên bài này không nhằm cung cấp chiến lược retry production.

**CRASH:** `halt(33)` chỉ kích hoạt khi chọn `work ... crash` và job mode `CRASH`, tạo tình huống "đã xử lý nhưng chưa ACK". Đây là một failure injection có chủ đích để kiểm tra redelivery.

### 7.2. Những giới hạn của code demo

- Worker process chạy tới khi bị dừng; chương trình không triển khai graceful shutdown, liveness/readiness, TLS hay multi-broker failover hoàn chỉnh.
- Không phân tán retry state, không có DB và không có transactional outbox.
- Batch publisher confirm không gắn kết quả từng message với DB outbox; không nên dùng như publisher production mẫu.
- Quorum queue một node không mô phỏng Raft majority/replica failover.
- DLX arguments được đặt trong queue declaration để lab tự chạy. **Trong production**, RabbitMQ khuyến nghị dùng **policies** cho các khóa như DLX để thay đổi mà không redeclare queue.
- Retry trong lab một lần với `NACK-requeue` là bài thực hành; production cần backoff, maximum attempts và circuit breaker để tránh hot requeue.

## 8. Thí nghiệm A — Hai workers, prefetch = 1

Mở **terminal A** với biến môi trường đã khai báo:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="setup"
```

Mở **terminal B** để chạy hai workers:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 2 1 normal"
```

Mở **terminal C** để publish 16 jobs:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="publish 16"
```

Với `prefetch=1` và **mỗi channel một consumer**:

- Worker-1 chậm hơn (factor 3), Worker-2 nhanh hơn (factor 1).
- Broker không giao job tiếp cho worker đang giữ một delivery chưa ACK.
- Worker-2 có thể xử lý **nhiều job hơn** Worker-1 vì nhận job mới sau khi ACK nhanh hơn.
- Khi cả hai đang xử lý, `messages_unacknowledged` thường khoảng **2**; con số thay đổi theo thời điểm lấy snapshot.
- Khi job `RETRY` được NACK-requeue một lần, log có `REQUEUE_ONCE` và sau đó một delivery nữa có `redelivered=true` (nếu broker đánh dấu redelivery).
- Job `FAIL` bị reject không requeue, được đưa sang `hp003.jobs.dlq`.
- Job `CRASH` được xử lý bình thường trong chế độ `normal`.

Ví dụ log **minh họa**, thứ tự thực tế không cố định:

```text
START worker-1 prefetch=1 speedFactor=3
START worker-2 prefetch=1 speedFactor=1
RECEIVE worker-1 id=job-abc123-001 tag=1 redelivered=false mode=OK
RECEIVE worker-2 id=job-abc123-002 tag=1 redelivered=false mode=OK
PROCESS_COMMIT worker-2 id=job-abc123-002
ACK worker-2 id=job-abc123-002 tag=1
RECEIVE worker-2 id=job-abc123-003 tag=2 redelivered=false mode=CRASH
...
REQUEUE_ONCE id=job-abc123-007
RECEIVE worker-2 id=job-abc123-007 tag=8 redelivered=true mode=RETRY
...
REJECT poison id=job-abc123-011
```

**Không dự đoán worker cụ thể nhận job nào.** RabbitMQ dispatch phụ thuộc thời điểm subscribe, tốc độ ACK, queue state và network. Bài yêu cầu chứng minh **quy luật**, không yêu cầu một sequence log cố định.

### 8.1. Quan sát ready/unacked/consumers

Trong khi workers đang chạy:

```bash
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_queues \
  name type messages_ready messages_unacknowledged consumers

docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_consumers

docker exec rmq-worker-lab rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged prefetch_count

docker exec rmq-worker-lab rabbitmq-diagnostics alarms
```

CLI output thay đổi theo thời gian; thí nghiệm 16 jobs có thể hoàn tất quá nhanh để chụp đúng lúc. Để dễ quan sát, thử `publish 100` (trong giới hạn code), hoặc giảm số workers và tăng thời gian xử lý trong code.

### 8.2. Không nhầm READY với UNACKED

```text
total jobs trong queue = ready + unacknowledged
                 (trong một snapshot ổn định của queue)

READY:
  Broker còn giữ, chưa giao cho consumer.

UNACKED:
  Đã giao cho consumer với manual ACK,
  đang đợi ACK/NACK hoặc channel/connection recovery.
```

Khi queue có `ready=0`, `unacked=2`, **vẫn còn hai jobs chưa được broker xác nhận xử lý**. Không quyết định "xong backlog" chỉ dựa trên ready count. Khi một worker crash, những messages unacked của connection/channel đó có thể quay về ready rồi được redeliver.

## 9. Thí nghiệm B — Tăng prefetch lên 5

Dừng **chỉ Java worker process lab** ở terminal B, giữ broker và queue. Chạy lại workers mới:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 2 5 normal"
```

Ở terminal C, tạo một batch **mới**:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="publish 100"
```

Quan sát trong khi backlog lớn:

| Chỉ số | Prefetch 1 | Prefetch 5 |
| --- | --- | --- |
| Consumers đang chạy | 2 | 2 |
| Max unacked dự kiến | Khoảng **2** | Khoảng **10** |
| Jobs đang thực thi thật sự | Thường tối đa 2 | Vẫn thường tối đa 2 trong callback đồng bộ |
| Deliveries chờ ở client | Ít | Có thể nhiều hơn |
| Worker chậm giữ trước nhiều jobs? | Hạn chế | Có thể, làm phân phối không đều |
| Throughput | Đo thực tế | Có thể tốt hơn, tương đương hoặc kém hơn |
| Khi worker chết | Ít messages requeue hơn | Có thể nhiều unacked redeliver hơn |

**Câu hỏi:** Nếu thấy `messages_unacknowledged = 10`, có nghĩa 10 job đang được xử lý song song không?

> **Không.** Với 2 consumer callbacks tuần tự, chỉ khoảng 2 jobs đang thực thi; 8 deliveries còn lại có thể đã được broker gửi trước và đang chờ trong client dispatch/buffer.

### 9.1. Vì sao cần đo cùng workload?

Không so sánh trực tiếp lần chạy 16 jobs với lần 100 jobs. Muốn có benchmark có ý nghĩa:

1. Dùng **batch size giống nhau** và **lab queue trống** trước mỗi lần.
2. Giữ một số worker cố định, chỉ đổi prefetch.
3. Đo tổng thời gian từ bắt đầu publish tới khi work queue `ready=0` và `unacked=0`, DLQ ổn định.
4. Chạy nhiều lượt, dùng median/p95; ghi CPU/heap và DB latency nếu có.
5. So sánh successful ACK/s, throughput và tail latency, không chỉ số messages/s publisher.

Trong lab, Worker-1 chậm hơn Worker-2 nên prefetch lớn có thể khiến worker chậm **giữ nhiều job hơn**. Đây là quan sát thường gặp, không phải bảo đảm mọi lần chạy có cùng phân phối.

## 10. Thí nghiệm C — Crash sau xử lý nhưng trước ACK

Đây là phần quan trọng nhất để hiểu **at-least-once delivery** và tại sao code phải idempotent.

### 10.1. Chuẩn bị trạng thái sạch

Nên chạy thí nghiệm này trên **container/vhost lab mới hoặc queue đã xác nhận trống**, không dùng queue đang có job chưa xử lý. Mở riêng terminal worker và publisher.

Chạy một worker với prefetch 1 và chế độ crash:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 1 1 crash"
```

Sau đó publish đúng ba jobs:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="publish 3"
```

Trong batch này, job thứ ba có mode `CRASH`. Worker sẽ:

1. Nhận `job-...-003` trên channel, có delivery tag.
2. Chạy mô phỏng `Thread.sleep(...)`.
3. In `PROCESS_COMMIT`.
4. Gọi `Runtime.getRuntime().halt(33)` **trước `basicAck`**.

Kết quả: JVM worker kết thúc đột ngột, RabbitMQ phát hiện connection bị đóng, delivery chưa ACK được đưa lại queue theo semantics broker. Trong lab một node, **không** có worker nào khác cho đến khi bạn chạy worker lại.

### 10.2. Khởi động worker mới

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 1 1 normal"
```

Kỳ vọng job `...-003` xuất hiện trở lại, thường với `redelivered=true`, và được ACK ở lần xử lý mới. **Event ID không đổi**, nhưng delivery tag có thể khác vì nó thuộc channel mới.

```text
Worker A:
  RECEIVE job-...-003, redelivered=false
  PROCESS_COMMIT job-...-003
  CRASH before ACK

RabbitMQ:
  Connection A down
  Requeue unacked job-...-003

Worker B:
  RECEIVE job-...-003, redelivered=true
  PROCESS_COMMIT job-...-003
  ACK job-...-003

=> business processing có thể lặp lại dù broker bảo toàn delivery.
```

Với ví dụ chỉ log, hai lần `PROCESS_COMMIT` chưa gây side effect thật. Trong hệ thống đơn hàng, điều này có thể là trừ tồn kho hoặc ghi hóa đơn hai lần nếu không có **idempotency**.

### 10.3. Cách thiết kế idempotency đúng

Trong database, lưu `eventId` hoặc `jobId` làm unique key của bảng processed events và ghi business change **trong cùng transaction**:

```sql
-- Sơ đồ minh họa, cú pháp tùy RDBMS
CREATE TABLE processed_jobs (
    job_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Pseudocode:

```text
BEGIN DATABASE TRANSACTION

    INSERT processed_jobs(jobId)
    nếu unique conflict:
        ROLLBACK hoặc no-op theo contract
        ACK duplicate (vì business đã hoàn tất trước đó)
        RETURN

    APPLY business change

COMMIT

basicAck(deliveryTag, multiple=false)
```

Nếu DB commit thành công nhưng ACK mất, lần redelivery sẽ gặp duplicate ID và **không làm lại business change**, sau đó ACK message. Ngược lại, nếu DB transaction fail thì **không ACK**; để broker redeliver/retry theo policy.

**Lưu ý:** kiểm tra header `redelivered` không phải cơ chế dedup bền vững. Flag này chỉ gợi ý broker đã giao message trước đó; không đại diện business đã commit hay chưa.

## 11. Thí nghiệm D — NACK một lần và dead-letter job lỗi

Lab mã hóa hai loại lỗi:

### 11.1. Job `RETRY`

```text
RECEIVE job-...-007, mode=RETRY
   |
   +--> retriedOnce.add(id) trả true lần đầu
         basicNack(tag, multiple=false, requeue=true)
           |
           v
     RabbitMQ đưa job trở lại queue
           |
           v
RECEIVE job-...-007 lần tiếp theo
   |
   +--> retriedOnce.add(id) trả false
         PROCESS_COMMIT
         basicAck(tag, false)
```

Điều cần quan sát:

- Cùng `messageId`/job ID có thể được giao cho worker khác.
- Delivery tag phụ thuộc channel, không giữ nguyên sau retry.
- `redelivered` thường được đánh dấu true, nhưng không thay thế attempt counter.
- Code demo **chỉ giới hạn NACK-requeue trong bộ nhớ tiến trình**. Nếu worker JVM restart, nó có thể NACK lần đầu thêm một lần nữa.
- RabbitMQ 4.3+ không tự tăng delivery-count cho trường hợp `basicNack(requeue=true)`, vì vậy **không dựa vào quorum delivery-limit để cắt vòng requeue**.

Trong production nên có retry queue TTL + DLX, delayed exchange/worker scheduler hoặc hệ thống retry có backoff, maximum attempts và quan sát source của lỗi.

### 11.2. Job `FAIL`

Job `...-011` luôn được `basicReject(tag, false)`:

```text
Worker:
    RECEIVE job-...-011, mode=FAIL
    REJECT poison id=job-...-011

RabbitMQ:
    source queue hp003.jobs.q
         |
         | x-dead-letter-exchange: hp003.jobs.dlx
         | x-dead-letter-routing-key: jobs.dead
         v
    hp003.jobs.dlq (ready +1)
```

Kiểm tra:

```bash
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_queues \
  name type messages_ready messages_unacknowledged consumers

docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_bindings
```

Khi work queue đã xử lý hết, `hp003.jobs.dlq` dự kiến giữ **một message cho mỗi batch có job FAIL**. Vì DLQ không có consumer trong bài, `consumers=0` ở DLQ **không phải lỗi**. Không purge DLQ để che poison message.

**Quan trọng:** `basicReject(tag,false)` có thể làm message bị **discard** nếu DLX không tồn tại, binding không route, permission/policy sai hoặc dead-letter transfer thất bại. Vì vậy phải kiểm chứng DLX + DLQ đầy đủ; không mặc định reject đồng nghĩa chắc chắn đã lưu DLQ.

### 11.3. Vì sao không `basicAck` trong mọi nhánh catch?

Nếu DB commit thất bại nhưng code vẫn `basicAck` trong `finally`, RabbitMQ xóa delivery khỏi queue dù business chưa hoàn tất — một dạng **mất công việc**. Chỉ ACK sau kết quả đã commit; với lỗi tạm thời chọn retry có giới hạn; với invalid job chọn DLQ/poison handling phù hợp.

## 12. Quan sát sâu bằng CLI và Management UI

### 12.1. Các chỉ số quan trọng

| Chỉ số | Ý nghĩa | Khi nào đáng lo? |
| --- | --- | --- |
| `messages_ready` | Chờ giao, chưa gửi cho consumer | Liên tục tăng vì arrivals vượt successful ACK/s |
| `messages_unacknowledged` | Đã giao nhưng chưa ACK/NACK | Sát `W×P` kéo dài; worker treo, DB chậm hoặc prefetch quá cao |
| `consumers` | Đang đăng ký với work queue | Bằng 0 không mong đợi khi dịch vụ cần luôn xử lý |
| `deliver/s` | Rate broker giao deliveries | Cao không có nghĩa business success cao |
| `ack/s` | Rate consumer ACK thành công ở broker | Thấp hơn publish/s lâu dài → backlog tăng |
| `redeliver/s` | Messages giao lại | Tăng liên tục: crash/requeue/timeouts |
| `reject/nack/s` | Messages bị từ chối/nack | Retry loop, poison messages hoặc resource downstream |
| `DLQ depth` | Message lỗi đang chờ điều tra | Tăng nhanh và không có owner xử lý |
| `oldest message age` | Job chờ lâu nhất | SLA xử lý có nguy cơ trễ |
| `publisher confirms` | Broker đã confirm publication | Không thay cho consumer ACK/DB commit |

### 12.2. CLI giám sát broker

```bash
# Queue totals
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_queues \
  name type state messages_ready messages_unacknowledged consumers

# Consumer registrations, kèm channel/ack required/prefetch
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_consumers

# Active channel states và unacked in-flight
docker exec rmq-worker-lab rabbitmqctl list_channels \
  number consumer_count messages_unacknowledged prefetch_count

# Nếu dùng quorum work queue, inspect leader/member
docker exec rmq-worker-lab rabbitmq-queues quorum_status \
  --vhost worker_lab hp003.jobs.q

# Alarms: nếu memory/disk alarm xảy ra, publisher có thể bị block
docker exec rmq-worker-lab rabbitmq-diagnostics alarms
```

Nếu một trường của CLI khác theo version, xem `rabbitmqctl help list_channels` hoặc Management UI thay vì coi số liệu vắng mặt là 0.

### 12.3. Management UI

Mở `http://localhost:15672` → **Queues and Streams** → vhost `worker_lab` → `hp003.jobs.q`. Trong lúc workers đang bận, quan sát:

- **Ready** giảm dần khi broker giao.
- **Unacked** tăng tới mức liên quan đến prefetch/consumer concurrency rồi giảm khi ACK.
- **Consumers** bằng 2 hoặc 3 theo command.
- **Consumer details** thể hiện prefetch và ack requirement.
- `hp003.jobs.dlq` tăng khi job FAIL bị reject.

Có thể xem Connections/Channels để xác nhận một connection worker process chứa nhiều channels. Sau khi worker process dừng, connection đóng; unacked deliveries có thể được requeue.

### 12.4. Thu thập timeline đơn giản

Trong staging, ghi snapshot sau mỗi 2–5 giây:

| Mốc | Ready | Unacked | Consumers | Ack/s | DLQ ready | Ghi chú |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Trước publish | 0 | 0 | 2 | 0 | 0 | Baseline |
| Ngay sau publish | 98 | 2 | 2 | Thấp | 0 | P=1 |
| Khi workers bận | 40 | 2 | 2 | Tăng | 1 | Một poison job reject |
| Sau khi xử lý | 0 | 0 | 2 | 0 | 1 | Main queue drained |
| Sau worker crash | Tăng tạm | Giảm | 1/0 | Gián đoạn | Không đổi | Redelivery |

**Đây là bảng giả định để học cách đọc chỉ số**, không phải số liệu đo từ một lần chạy cụ thể. Hãy thu kết quả thật và ghi timestamp, workload, prefetch và workers.

## 13. Tính toán capacity: workers, service rate và backlog

Giả sử:

- Mỗi worker xử lý tuần tự, thời gian job trung bình `S = 0,5 giây`.
- `W = 4` workers độc lập, backend DB đáp ứng cùng lúc.
- Publisher tạo `λ = 5 jobs/s`.

Throughput lý thuyết tối đa trong điều kiện đơn giản:

\[
\mu_{\text{max}} \approx \frac{W}{S}
= \frac{4}{0{,}5} = 8\ \text{jobs/s}
\]

Như vậy nếu `λ=5` và các giả định đúng, queue có khả năng xả nhanh hơn tốc độ đến. Nhưng nếu DB chỉ commit được 3 jobs/s tổng cộng, throughput thật bị DB giới hạn, không phải prefetch.

### 13.1. Nếu consumer outage 2 phút?

```text
arrival rate λ = 5 jobs/s
consumer outage = 120 seconds
initial backlog ≈ 5 × 120 = 600 jobs

sau recovery:
successful worker rate μ = 8 jobs/s
arrivals tiếp tục λ = 5 jobs/s
net drain = μ - λ = 3 jobs/s

T_clear ≈ 600 / 3 = 200 seconds (3 phút 20 giây)
```

**Prefetch không làm thay đổi phép tính khi CPU/DB mới là giới hạn thực.** Muốn giảm `T_clear`, phải tăng năng lực xử lý thành công `μ`, giảm arrival tạm thời hoặc phân phối tải/đặt backlog hợp lý.

### 13.2. Prefetch ảnh hưởng memory thế nào?

Giả sử `W=10`, `P=100` và message body trung bình `100 KiB`, chỉ riêng **payload unacked tiềm năng** có thể cỡ:

```text
Unacked capacity = 10 × 100 = 1.000 messages
Payload ≈ 1.000 × 100 KiB ≈ 97,7 MiB

Chưa gồm headers, client buffers, heap/GC, queue metadata,
quorum WAL và các messages trong ready backlog.
```

Vì vậy tăng prefetch từ 1 lên 100 mà không có lý do có thể tăng memory và làm việc phục hồi sau crash phức tạp hơn đáng kể.

### 13.3. Một worker chậm không nhất thiết kéo cả nhóm chậm

Với `P=1`, worker đang xử lý job dài sẽ không được giao thêm delivery trước khi ACK. Broker có thể giao jobs tiếp theo cho workers đang rảnh. Nếu `P=20`, worker chậm có thể đang giữ 20 jobs **unacked** dù mới xử lý 1 job, làm worker nhanh không lấy được những jobs đó.

Đây là lý do thử `P=1` khi job durations biến động lớn. Không mặc định RabbitMQ bảo đảm fairness tuyệt đối trong mọi thời điểm; routing/scheduling và prefetch quyết định kết quả.

## 14. Mở rộng sang Spring AMQP và Spring Boot

Trong Spring Boot, `CachingConnectionFactory` quản lý connection/channel; `@RabbitListener` tạo consumer subscriptions. Bạn **không** cần viết vòng `basicConsume` bằng tay trong từng controller.

### 14.1. Cấu hình listener group

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        concurrency: 3
        max-concurrency: 3
        prefetch: 5
        default-requeue-rejected: false
```

`concurrency=3` và `max-concurrency=3` cố định ba concurrent consumers cho ví dụ; `prefetch=5` đặt giới hạn khoảng 15 unacked deliveries. Nếu bạn muốn autoscaling consumers, có thể đặt `max-concurrency` lớn hơn nhưng phải kiểm soát DB capacity và side effects.

`default-requeue-rejected: false` chỉ đặt behavior mặc định cho exception mà framework quản lý; nếu tự `basicNack`/`basicReject` trong manual-ack listener, phải bảo đảm không đồng thời để container tự xử lý cùng delivery. Cần kiểm tra error handler/container semantics của phiên bản Spring AMQP cụ thể.

**Production:** dùng AMQPS/TLS, xác thực hostname/CA, secret manager, outbox/idempotency và cluster endpoints; cấu hình 5672 chỉ để minh họa cơ chế listener.

### 14.2. Spring topology beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class WorkerTopology {
    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("orders.jobs.x", true, false);
    }

    @Bean
    Queue jobsQueue() {
        return QueueBuilder.durable("orders.jobs.q")
            .quorum()
            .build();
    }

    @Bean
    Binding jobsBinding(
            Queue jobsQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
            .to(jobsExchange).with("jobs.created");
    }
}
```

Đây là phần **work topology**, chưa gồm DLX/retry queue, permissions, monitoring. Production nên quản lý DLX bằng policy (không hardcode mọi arguments trong Java), và xác minh RabbitAdmin không redeclare queue đang tồn tại với type/flags không tương đương.

### 14.3. Manual ACK trong `@RabbitListener`

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersJobListener {
    private final JobService jobService;

    public OrdersJobListener(JobService jobService) {
        this.jobService = jobService;
    }

    @RabbitListener(queues = "orders.jobs.q")
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Giả định xử lý có DB transaction + idempotency.
            jobService.processOnce(message.getBody());
            channel.basicAck(tag, false); // ACK sau COMMIT

        } catch (IllegalArgumentException malformed) {
            // Job lỗi payload: gửi tới DLQ nếu topology cấu hình.
            channel.basicReject(tag, false);

        } catch (RuntimeException transientOrUnknown) {
            // Trong ví dụ: chuyển sang DLQ để retry operator xử lý.
            // Production: phân loại lỗi, delayed retry có giới hạn.
            channel.basicNack(tag, false, false);
        }
    }
}
```

`JobService` là interface/service giả định do dự án cung cấp; fragment tập trung vào delivery/ack. **Không** bắt IOException từ `channel.basicAck` rồi cố ACK lại trên channel mới; ACK timeout/connection loss có thể khiến message redeliver dù DB commit xong. Handler phải idempotent.

Nếu yêu cầu exactly-once business effect, triển khai unique constraints/outbox/inbox theo `jobId`. RabbitMQ thông thường cung cấp **at-least-once delivery** khi dùng manual ACK và retry, không tự đảm bảo business exactly-once.

## 15. Troubleshooting: worker chậm, backlog và sai ACK

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
| --- | --- | --- |
| `messages_ready` tăng lâu dài | Successful ACK rate thấp hơn arrival, DB chậm | Đo ACK/s, consumer count, DB p95, scale hợp lý |
| `messages_unacknowledged` tăng tới `W×P` rồi đứng | Workers treo/chậm, prefetch lớn | Quan sát worker logs, DB calls, consumer timeouts |
| Một worker xử lý nhiều hơn worker khác | Worker speeds khác, P=1 fair dispatch tương đối | Có thể là behavior bình thường, đo thời gian commit |
| Worker chậm giữ nhiều jobs | P lớn, deliveries prefetched | Giảm P, tăng workers nếu backend chịu được |
| Job biến mất khi consumer crash | `autoAck=true` hoặc đã ACK trước DB commit | Dùng manual ACK, commit trước ACK, outbox |
| Job được xử lý hai lần | DB commit xong nhưng ACK mất | Dedup theo job ID, unique constraint |
| `PRECONDITION_FAILED unknown delivery tag` | ACK hai lần hoặc tag từ channel khác | ACK đúng channel, `multiple=false` |
| Queue không có consumers | Worker process đã dừng, wrong vhost/queue | `list_consumers`, check connection health |
| `basicNack(requeue=true)` lặp mãi | Poison/transient retry không có giới hạn | Retry budget + delay/DLQ, không trông chờ default delivery-limit |
| DLQ không tăng sau reject | Sai DLX/binding/permissions hoặc source config | `list_bindings`, policy, server logs, dead-letter strategy |
| Job bị DLQ khi worker chết nhiều lần | Quorum delivery-limit hoặc poison handling | Xem `x-delivery-count` và version semantics |
| Publisher confirms ACK nhưng không thấy job trong queue | Sai routing/mandatory returns, consumer đã nhận rất nhanh | Kiểm tra bindings, returns, ready/unacked/ACK rates |
| Quorum queue không chịu lỗi khi tắt container lab | Một-node quorum group, không có majority dự phòng | Test HA trên cluster 3 nodes khác |
| Quorum queue không nhận message | Disk/memory alarm, quorum unavailable | `rabbitmq-diagnostics alarms`, `quorum_status` |
| Worker reconnect tạo consumers trùng | Custom recovery cộng với client/framework recovery | Chỉ một lifecycle/recovery owner |

### 15.1. Quy trình điều tra trong 5 phút

1. **Xác định queue/vhost thật**, không dựa trên tên ứng dụng đã cấu hình.
2. Chạy `list_queues` lấy ready/unacked/consumers và quan sát **ít nhất hai snapshots**.
3. Chạy `list_consumers`, `list_channels`: có bao nhiêu workers? QoS/prefetch đúng không?
4. Kiểm tra consumer logs theo jobId, exception, `basicAck`/`basicNack` và redelivered.
5. Phân biệt broker vấn đề (memory/disk alarm, quorum loss) với downstream DB/API chậm.
6. Xác minh DLQ và routing retries trước khi thay retry policy.
7. Không purge queue, tăng prefetch lên vô hạn hoặc ACK hàng loạt để "xóa backlog" khi business chưa commit.

## 16. Bài tập mở rộng và tiêu chí nghiệm thu

### Bài 1 — Giải thích giới hạn unacked

Bạn có `4 workers`, mỗi consumer prefetch `6`, mỗi worker xử lý đồng bộ từng callback. Tổng có 1.000 jobs đang chờ.

**Câu hỏi:** tối đa bao nhiêu deliveries có thể `unacknowledged`? Có bao nhiêu jobs thực thi song song?

> **Đáp án:** khoảng `4 × 6 = 24 unacked`; nhưng thường chỉ **4 jobs thực sự đang xử lý** vì mỗi worker callback đồng bộ. 20 deliveries còn lại có thể đã được prefetched và đang chờ.

### Bài 2 — Fairness khi job durations khác nhau

Đặt worker A chậm gấp bốn lần worker B. Chạy hai lượt riêng: `P=1` và `P=10`, cùng batch, cùng số workers.

**Yêu cầu:** ghi số jobs ACK theo worker, tổng thời gian xử lý, p95 lag, peak unacked và redeliveries. Dự đoán `P=1` thường giúp worker nhanh nhận thêm jobs hơn, nhưng kết luận phải dựa số đo thật.

### Bài 3 — Worker crash và at-least-once

Một worker đã commit đơn hàng vào DB nhưng chết trước ACK. Worker khác nhận lại cùng job.

**Câu hỏi:** message có bị mất không? Nghiệp vụ có thể trùng không?

> **Đáp án:** message chưa ACK thường được redeliver khi broker phát hiện mất channel/connection; **business side effect có thể trùng**. Cần `jobId` duy nhất và DB transaction ghi processed marker cùng business change.

### Bài 4 — Poison message, DLX và không requeue vô hạn

Job schema không hợp lệ, retry 100 lần cũng không sửa được. Hành động thích hợp?

> **Đáp án:** `basicReject(tag,false)` hoặc `basicNack(tag,false,false)` để dead-letter vào queue có owner, kèm alarm và quy trình sửa/replay. Không requeue vô hạn.

### Bài 5 — Đọc số liệu queue

Một snapshot hiển thị:

```text
messages_ready = 0
messages_unacknowledged = 12
consumers = 3
prefetch = 4
```

**Câu hỏi:** Queue đã xử lý hết chưa? Có thể dừng workers an toàn không?

> **Đáp án:** **Chưa.** Vẫn có 12 deliveries chưa ACK, bằng giới hạn dự kiến `3×4`. Dừng workers có thể khiến 12 messages requeue; nên đợi processed ACK/commit, hoặc shutdown có kiểm soát với idempotent recovery.

### Bài 6 — Phân biệt publisher confirm và consumer ACK

Publisher nhận confirm ACK cho job J-7, nhưng worker DB transaction thất bại.

> **Đáp án:** publisher confirm không phải business success. Consumer **không ACK**, phải retry hoặc dead-letter theo policy; outbox của publisher và inbox/dedup của consumer chịu trách nhiệm khác nhau.

### Bài 7 — RabbitMQ 4.3 và poison-message delivery limit

Có một worker luôn `basicNack(tag,false,true)` khi gặp exception. Nó trông chờ quorum queue mặc định sẽ chuyển DLQ sau 20 lần, vì broker đang chạy 4.4.

> **Đáp án:** **Sai.** RabbitMQ 4.3+ không tăng `delivery-count` khi chỉ `basic.nack(requeue=true)` theo semantics mới; cần retry budget/backoff ở ứng dụng hoặc cấu hình phù hợp, không để vòng lặp vô hạn.

### 16.1. Checklist hoàn thành lab

- [ ] RabbitMQ lab riêng chạy, vhost/user/password riêng và broker accessible qua 127.0.0.1.
- [ ] `hp003.jobs.x`, `hp003.jobs.q` (quorum), `hp003.jobs.dlx` và `hp003.jobs.dlq` được declare đúng.
- [ ] Producer publish có ID, persistent properties, publisher confirms và mandatory returns logging.
- [ ] Ít nhất 2 workers cùng consume **một work queue**, có channels riêng, `autoAck=false`.
- [ ] Prefetch được đặt trước `basicConsume` và quan sát `unacked ≲ workerCount×prefetch`.
- [ ] Manual ACK chỉ sau job xử lý xong, không `multiple=true` khi không cần.
- [ ] Bài RETRY requeue một lần, sau đó được ACK; hiểu giới hạn in-memory retry.
- [ ] Bài FAIL xuất hiện trong DLQ; không purge dữ liệu.
- [ ] Bài CRASH làm redelivery cùng job ID, giải thích tại sao cần idempotency.
- [ ] Có số liệu ready/unacked/consumers/ACK/s/redelivery từ CLI hoặc UI.
- [ ] Thực hiện hai lượt benchmark có số workers/batch giống nhau và chỉ khác prefetch.
- [ ] Hiểu vì sao lab quorum một node **không** chứng minh RabbitMQ HA.
- [ ] Biết chuyển logic sang Spring `@RabbitListener` manual acknowledgement.

## 17. Kết thúc lab và dọn tài nguyên

Khi không còn cần dữ liệu lab:

```bash
# Chỉ xóa container rmq-worker-lab ĐÃ XÁC MINH là môi trường riêng
# không mount data volume và không phục vụ người khác.
docker rm -f rmq-worker-lab
```

Lệnh này xóa **toàn bộ broker lab container**, không chỉ queue của bài. Không chạy với container/cluster production hoặc nơi có dữ liệu chưa được kiểm tra. Nếu muốn chạy lại mà vẫn giữ broker, tạo **vhost lab khác** hoặc áp dụng quy trình cleanup được phê duyệt cho các tài nguyên `hp003.*`, không purge DLQ để che lỗi ứng dụng.

### Tài liệu tham khảo

- [RabbitMQ — Java Tutorial 2: Work Queues](https://www.rabbitmq.com/tutorials/tutorial-two-java): worker group, manual ACK và `basicQos(1)` để fair dispatch.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): prefetch per-consumer, `global=false`, `prefetch=0` và khác biệt với AMQP spec.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK/reject, delivery tags, prefetch, requeue và confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum data safety, delivery-limit mặc định, khác biệt `basic.nack`/`basic.reject` ở 4.3+ và DLX.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `x-dead-letter-exchange`, dead-letter routing, permissions và khuyến nghị policies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable, queue type, declaration equivalence và queue lifecycle.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Channel thread safety, `basicConsume`, recovery, consumer callbacks.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): Management UI và metrics queue/consumer/channel.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): concurrency và listener containers.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual acknowledgement, prefetch, error handling và requeue.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): resource headroom, prefetch, network, disk và monitoring.

**Ghi nhớ:** nhóm worker xử lý theo **competing consumers trên một queue**; **prefetch điều khiển số delivery chưa ACK**, không phải số tác vụ thực thi song song. Để tránh mất việc, dùng `autoAck=false` và **ACK sau business commit**; để tránh xử lý trùng khi crash, cần **event/job ID và idempotency**; để tránh retry storm, dùng **retry có giới hạn cùng DLQ**. Điều chỉnh số workers và prefetch bằng số liệu thực thay vì chọn giá trị càng lớn càng tốt.
