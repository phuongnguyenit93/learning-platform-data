# Instrument producer và consumer Java theo phiên bản hỗ trợ

Để đưa một luồng Java vào Datadog Data Streams Monitoring (DSM), cần instrument process gửi và nhận message bằng tổ hợp được hỗ trợ. Bật một biến môi trường trên broker không đủ. Có APM spans cũng chưa chứng minh DSM đã nối được pathway hoặc tạo được mọi loại lag metric.

Bài này dùng Kafka làm đường thực hành chính. Mục tiêu là lựa chọn phiên bản có bằng chứng, bật Java agent ở đúng process, giữ context qua message và xác minh producer–topic–consumer trong Datadog. Những điểm khác biệt của RabbitMQ, SQS và wrapper/framework được đặt trong cùng cách đánh giá tương thích.

## 1. Xác định rõ những thành phần đang được ghép

Một hệ thống thường có nhiều “Agent” hoặc “version” mang vai trò khác nhau:

| Thành phần | Vai trò | Bằng chứng cần lưu |
|---|---|---|
| JVM/JDK | Chạy ứng dụng | Vendor, phiên bản Java, OS/architecture |
| `dd-java-agent.jar` | Instrument bytecode và tạo telemetry trong JVM | Phiên bản tracer, nguồn artifact, checksum |
| Datadog Agent | Nhận và chuyển telemetry từ ứng dụng | Phiên bản Agent, endpoint và cấu hình thu |
| Message client | API gửi/nhận thực tế | Artifact và phiên bản đã resolve |
| Framework | Bao client, quản lý listeners hoặc threads | Phiên bản cùng dependency management |
| Broker/queue | Vận chuyển và lưu message | Công nghệ, phiên bản, headers/format và quyền truy cập |

Ví dụ, `dd-trace-java` 1.x, Kafka client 3.x và Datadog Agent 7.x là ba hệ thống đánh số độc lập. Không so sánh số của chúng để kết luận bản nào “mới hơn” hoặc tương thích hơn.

Cần ba lớp bằng chứng:

1. Tổ hợp có trong tài liệu hỗ trợ đúng sản phẩm DSM.
2. Artifact và cấu hình hiệu lực ở runtime khớp với tổ hợp đã chọn.
3. Một đợt message kiểm soát được tạo ra topology và metric mong đợi.

APM compatibility là đầu vào cần kiểm tra, nhưng ma trận DSM quyết định khả năng quan sát luồng dữ liệu. Chẳng hạn tài liệu APM có thể liệt kê một integration được hỗ trợ trong khi DSM còn có giới hạn về latency hoặc lag cho cùng họ công nghệ.

## 2. Đọc bảng hỗ trợ theo khả năng cần dùng

Tại thời điểm đối chiếu tài liệu, Java DSM yêu cầu Datadog Agent từ 7.34.0. Một số dòng trong bảng Java:

| Công nghệ/client Java | Tracer tối thiểu trong bảng | Mốc tracer khuyến nghị trong bảng |
|---|---|---|
| Kafka `kafka-clients` | 1.9.0 | 1.43.0 trở lên |
| RabbitMQ `amqp-client` | 1.9.0 | 1.42.2 trở lên |
| SQS, AWS SDK v1/v2 | 1.27.0 | 1.42.2 trở lên |
| Google Cloud Pub/Sub | 1.25.0 | 1.42.2 trở lên |

Đây là các mốc hỗ trợ được công bố, không phải danh sách bản mới nhất hoặc chỉ định giữ một bản cũ trong production. Khi triển khai, mở lại bảng cho công nghệ đang dùng, chọn release đã được tổ chức phê duyệt và kiểm tra runtime tương ứng. [Setup DSM for Java](https://docs.datadoghq.com/data_streams/setup/language/java/).

Với Kafka cần chú ý hai ngoại lệ được tài liệu DSM nêu:

- `kafka-clients` 3.7.x không hỗ trợ tạo lag metrics theo đường này. Spring Boot 3.3.x và `spring-kafka` 3.2.x là những trường hợp có thể mang client 3.7.x; tài liệu hướng tới client 3.8.0 trở lên để xử lý giới hạn đó.
- Kafka Streams chỉ được DSM hỗ trợ một phần cho Java, có thể thiếu phép đo latency.

Không diễn giải “không có lag metric” thành “không có message” hoặc “toàn bộ instrumentation hỏng”. Đồng thời, trạng thái hỗ trợ APM của Kafka Streams không tự nâng mức hỗ trợ DSM. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Khi cần nâng client do giới hạn 3.7.x, kiểm tra compatibility của framework, serializer, broker và các thư viện dùng chung. Đổi dependency ngoài BOM có thể khắc phục một metric nhưng gây lỗi runtime nếu làm lệch các thành phần khác.

### Hỗ trợ JVM là một điều kiện riêng

Đối chiếu JVM thực tế với bảng Java tracer, bao gồm OS/architecture và mức GA/Preview. Một tổ hợp Java được hỗ trợ không có nghĩa mọi client trên JVM đó cũng được DSM hỗ trợ. Không dựa vào phiên bản Java trên máy build để suy ra container đang chạy. [Java compatibility requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

## 3. Kiểm tra dependency đã resolve, không chỉ file khai báo

Trong ứng dụng Spring, dòng khai báo `spring-kafka` thường không chứa trực tiếp phiên bản `kafka-clients`. BOM, dependency management hoặc constraint có thể quyết định bản cuối cùng. Với Maven, một bước kiểm tra trong dự án lab có thể là:

```sh
mvn dependency:tree -Dincludes=org.apache.kafka:kafka-clients
```

Đọc phiên bản được chọn sau xung đột. Với công cụ build khác, dùng báo cáo dependency tương đương và xem runtime classpath. Bản kê dependency trong source chưa chắc là artifact được đóng trong image đã triển khai.

Một bản ghi tương thích tối thiểu:

```text
JVM runtime:
Datadog Java tracer artifact/version/checksum:
Datadog Agent version và endpoint:
Framework/version/BOM:
Message client resolved version:
Broker/queue và message format:
DSM capability cần có: topology / latency / throughput / lag:
Giới hạn đã biết:
Release ứng dụng/image đã kiểm chứng:
```

Nếu dùng shaded JAR, custom classloader hoặc client do nền tảng cung cấp, kiểm tra lớp thực sự được tải. Không thêm một JAR thứ hai chỉ để “nâng version” trong báo cáo mà không biết classloader sẽ chọn bản nào.

Java agent phục vụ auto-instrumentation cũng khác thư viện API compile-time. Chỉ thêm `dd-trace-api` vào dependencies không tương đương gắn `dd-java-agent.jar` vào JVM. Ngược lại, Kafka auto-instrumentation cơ bản không yêu cầu chèn API DSM thủ công vào mỗi lần `send` hay `poll`.

## 4. Nạp Java agent và bật DSM ở cả hai phía

Bài thực hành dùng cách gắn agent khi khởi động JVM để dễ tái lập. Giả sử artifact tracer đã được cấp tại `/opt/datadog/dd-java-agent.jar` và application JAR tại `/opt/app/app.jar`:

```sh
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.data.streams.enabled=true \
  -Ddd.trace.remove.integration-service-names.enabled=true \
  -Ddd.service=orders-producer \
  -Ddd.env=lab \
  -Ddd.version=1.0 \
  -jar /opt/app/app.jar
```

Consumer dùng cùng cách khởi động nhưng đặt `dd.service=orders-consumer`. Tùy cách deploy, các giá trị service/env/version có thể được cấp từ môi trường thay vì command line. `-javaagent` phải trỏ tới file đọc được trong filesystem của chính process. [Instrument Java applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Các biến tương ứng để bật DSM:

```text
DD_DATA_STREAMS_ENABLED=true
DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true
DD_ENV=lab
DD_VERSION=1.0
```

Đặt `DD_SERVICE` riêng cho producer và consumer. Cấu hình được áp dụng lên service gửi/nhận, theo hướng dẫn Java DSM ở trên. Không đặt tên service bằng event ID, pod ID hoặc một giá trị đổi theo mỗi lần chạy.

Các JVM system properties phải nằm trước `-jar`; ở vị trí sau đó chúng có thể trở thành arguments của ứng dụng. Khi cùng khóa được đặt bằng system property và environment variable, Java SDK ưu tiên system property. Kiểm tra command khởi động thật cùng cấu hình hiệu lực thay vì chỉ nhìn manifest. [Configure the Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Trong môi trường có cơ chế tự nạp tracer, xác định cơ chế đang sở hữu việc cài agent trước khi thêm `-javaagent`. Tránh cấu hình hai nguồn nạp không kiểm soát. Một release phải xác định được artifact nào đã instrument process, không chỉ biết có một file mang tên `dd-java-agent.jar` trong image.

## 5. Tách đường message khỏi đường telemetry

```mermaid
flowchart LR
    P[Producer JVM + Java tracer] -->|message và context| K[Kafka topic]
    K -->|message và context| C[Consumer JVM + Java tracer]
    P -.-> A[Datadog Agent]
    C -.-> A
    A -.-> D[Datadog DSM]
```

Đường tới Kafka dùng bootstrap/advertised endpoints, TLS/SASL và ACL của Kafka. Đường tới Datadog Agent dùng cấu hình thu telemetry của môi trường. Một đường hoạt động không chứng minh đường còn lại hoạt động.

Trong container, `localhost` là namespace mạng của container đó. Chỉ dùng nó làm Agent endpoint nếu Agent thật sự nằm ở đó hoặc cấu trúc triển khai bảo đảm cách truy cập ấy. Kiểm tra địa chỉ/URL Agent đã cấu hình và khả năng kết nối từ chính producer, consumer.

API key dùng để Agent gửi dữ liệu tới Datadog không phải Kafka credential. Không chép key vào message header, payload hoặc log để kiểm tra. Không in toàn bộ environment hay client properties vì có thể chứa thông tin xác thực.

## 6. Bảo toàn context qua Kafka headers

DSM dùng metadata đi cùng message để nối các checkpoint produce và consume. Với Kafka, đường này sử dụng headers; nếu cấu hình `log.message.format.version` còn được đặt thì tài liệu DSM yêu cầu từ `0.11.0.0`. Kiểm tra cả adapter trung gian có giữ headers khi dựng record mới hay không. [Kafka DSM setup](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Ví dụ một bridge đọc record rồi chỉ sao chép `key` và `value` sang topic khác có thể làm đứt context, dù dữ liệu nghiệp vụ vẫn tới đích. Cần đánh giá cả biến đổi message lẫn instrumentation của process bridge.

Không giả định giữ trace ID trong JSON là đủ cho DSM. Trace context, DSM context và business correlation ID phục vụ mục đích khác nhau. Với Kafka auto-instrumentation được hỗ trợ, để integration quản lý context theo client; không tự sinh giá trị header nội bộ của tracer.

Trước khi thêm custom interceptor, serializer hoặc relay, ghi rõ thành phần nào được phép đổi/xóa headers. Việc che dữ liệu nhạy cảm phải có quy tắc cho metadata observability, không dùng phép xóa toàn bộ headers rồi kỳ vọng pathway vẫn nối liền.

## 7. Chuẩn bị một lab có thể đối soát

Dùng một Kafka lab đã cấu hình và một topic riêng ban đầu rỗng, ví dụ `dsm-java-lab`, với consumer group riêng `dsm-java-lab-worker`. Topic/group này chỉ có các process của bài thực hành. Không dùng việc reset offsets của một group chung để làm bài thử sạch.

Ví dụ code sau dùng Java 17 và API `kafka-clients` 3.8.1. Đây là bản pin để minh họa API; khi áp dụng vào hệ thống, chọn bản client được phê duyệt trong tổ hợp của bạn. Chọn Java tracer thỏa ma trận DSM, tương thích JVM và được pin bằng release/checksum trong môi trường lab.

Có thể tạo thư mục dự án lab với một `pom.xml` tối thiểu để resolve client và dependencies:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.lab</groupId>
  <artifactId>dsm-java-lab</artifactId>
  <version>1.0</version>
  <dependencies>
    <dependency>
      <groupId>org.apache.kafka</groupId>
      <artifactId>kafka-clients</artifactId>
      <version>3.8.1</version>
    </dependency>
  </dependencies>
</project>
```

Trong dự án lab, chuẩn bị thư mục `lib` từ dependencies đã resolve theo công cụ build đang dùng. Với Maven:

```sh
mvn dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=lib
```

Dùng một file cấu hình Kafka lab do môi trường cấp. Nó cần bootstrap servers thực tế cùng TLS/SASL thích hợp nếu cluster yêu cầu. Dạng phần cấu hình không chứa secret có thể là:

```properties
bootstrap.servers=<BOOTSTRAP_SERVERS_CUA_KAFKA_LAB>
```

Thay placeholder bằng giá trị lab trước khi dùng. Trỏ `LAB_KAFKA_CONFIG` tới file được bảo vệ theo cơ chế cấp credentials của môi trường. Hai process cần cùng phạm vi broker/topic; consumer còn cần quyền trên group lab.

Các biến dùng chung:

```text
LAB_KAFKA_CONFIG=<DUONG_DAN_FILE_KAFKA_LAB_PROPERTIES>
LAB_KAFKA_TOPIC=dsm-java-lab
DD_ENV=lab
DD_VERSION=1.0
DD_DATA_STREAMS_ENABLED=true
DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true
```

Producer dùng `DD_SERVICE=dsm-java-producer`. Consumer dùng `DD_SERVICE=dsm-java-consumer`, `LAB_KAFKA_GROUP=dsm-java-lab-worker`. Đặt các biến vào từng process/terminal theo shell của bạn; các khối `text` trên là danh sách cấu hình, không phải script có thể chạy nguyên văn.

## 8. Producer và consumer Java tối thiểu

Lưu class dưới đây thành `DsmKafkaLab.java` trong dự án lab. Nó có hai chế độ, mỗi chế độ chạy trong một JVM riêng. Payload chỉ gồm dữ liệu tổng hợp; lab không tạo side effects bên ngoài Kafka.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class DsmKafkaLab {
    private static final int EXPECTED = 20;

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing config: " + name);
        }
        return value;
    }

    private static Properties clientConfig() throws Exception {
        Properties config = new Properties();
        try (InputStream in = Files.newInputStream(
                Path.of(required("LAB_KAFKA_CONFIG")))) {
            config.load(in);
        }
        if (!config.containsKey("bootstrap.servers")) {
            throw new IllegalArgumentException("Missing bootstrap.servers");
        }
        return config;
    }

    private static void produce() throws Exception {
        Properties config = clientConfig();
        config.setProperty("client.id", "dsm-java-lab-producer");
        config.setProperty("acks", "all");
        config.setProperty("key.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        config.setProperty("value.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        String runId = UUID.randomUUID().toString();
        String topic = required("LAB_KAFKA_TOPIC");

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(config)) {
            for (int i = 0; i < EXPECTED; i++) {
                String eventId = UUID.randomUUID().toString();
                String value = "lab|" + runId + "|" + i + "|" + eventId;
                ProducerRecord<String, String> record = new ProducerRecord<>(
                        topic, Integer.toString(i), value);
                RecordMetadata delivered = producer.send(record)
                        .get(15, TimeUnit.SECONDS);
                System.out.printf(
                        "stage=broker_ack run=%s event=%s partition=%d offset=%d%n",
                        runId, eventId, delivered.partition(), delivered.offset());
            }
        }
        System.out.printf("stage=producer_done run=%s count=%d%n", runId, EXPECTED);
    }

    private static void consume() throws Exception {
        Properties config = clientConfig();
        config.setProperty("client.id", "dsm-java-lab-consumer");
        config.setProperty("group.id", required("LAB_KAFKA_GROUP"));
        config.setProperty("enable.auto.commit", "false");
        config.setProperty("auto.offset.reset", "earliest");
        config.setProperty("max.poll.records", "1");
        config.setProperty("key.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        config.setProperty("value.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        long delay = Long.parseLong(
                System.getenv().getOrDefault("LAB_DELAY_MS", "0"));
        delay = Math.max(0, Math.min(1000, delay));
        long deadline = System.nanoTime() + Duration.ofSeconds(90).toNanos();
        int completed = 0;

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(config)) {
            consumer.subscribe(List.of(required("LAB_KAFKA_TOPIC")));
            while (completed < EXPECTED && System.nanoTime() < deadline) {
                ConsumerRecords<String, String> records = consumer.poll(
                        Duration.ofSeconds(1));
                for (ConsumerRecord<String, String> record : records) {
                    String[] fields = record.value().split("\\|", -1);
                    if (fields.length != 4 || !fields[0].equals("lab")) {
                        throw new IllegalArgumentException("Unexpected lab record");
                    }
                    Thread.sleep(delay);
                    System.out.printf(
                            "stage=completed run=%s event=%s partition=%d offset=%d%n",
                            fields[1], fields[3], record.partition(), record.offset());
                    consumer.commitSync();
                    completed++;
                }
            }
        }
        if (completed != EXPECTED) {
            throw new IllegalStateException("Lab consumer incomplete: " + completed);
        }
        System.out.printf("stage=consumer_done count=%d%n", completed);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Use producer or consumer");
        }
        switch (args[0]) {
            case "producer": produce(); break;
            case "consumer": consume(); break;
            default: throw new IllegalArgumentException("Unknown mode");
        }
    }
}
```

`send` của Kafka producer là bất đồng bộ; ví dụ chờ Future để ghi lại delivery đã được xác nhận theo `acks` và điều kiện cluster. Nếu timeout, kết quả có thể chưa xác định tại thời điểm chờ kết thúc; không tự coi record chắc chắn chưa tới broker rồi gửi lại vô điều kiện. Delivery được xác nhận cũng chưa chứng minh consumer đã xử lý. [KafkaProducer API](https://kafka.apache.org/38/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html).

Consumer dùng `max.poll.records=1` và xử lý tuần tự, rồi commit. Trong kiểu xử lý này, `commitSync()` sau record không cố tình commit qua các record chưa xử lý trong cùng batch. Nếu mở rộng nhiều records mỗi poll hoặc đẩy sang worker pool, phải thiết kế lại quản lý offsets. `KafkaConsumer` không an toàn để dùng tùy ý từ nhiều threads. [KafkaConsumer API](https://kafka.apache.org/38/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Log `completed` chỉ là mốc kết thúc xử lý tổng hợp trong ví dụ. Nó không tạo giao dịch nguyên tử giữa một side effect nghiệp vụ và offset commit. Ứng dụng thực cần idempotency và cơ chế xử lý lại theo yêu cầu riêng.

### Biên dịch và chạy hai process

Sau khi `lib` có đủ runtime dependencies, biên dịch trong thư mục lab:

```sh
javac -cp "lib/*" -d out DsmKafkaLab.java
```

Trên Linux/macOS, chạy consumer trước với cấu hình consumer đã cấp:

```sh
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -cp "out:lib/*" DsmKafkaLab consumer
```

Sau đó ở terminal/process producer đã có service identity của producer:

```sh
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -cp "out:lib/*" DsmKafkaLab producer
```

Trên Windows, dùng đường dẫn tracer thực tế và classpath `"out;lib/*"`; lệnh một dòng sẽ tránh khác biệt về ký tự nối dòng của shell. Không dùng biến môi trường của producer cho consumer nếu nó làm hai bên cùng mang một tên service.

Đường auto-instrumentation nằm ở Java agent đã nạp. Ví dụ không gọi API DSM thủ công quanh Kafka client. Ghi lại phiên bản artifact, startup diagnostics, số producer acknowledgements và event IDs đã hoàn tất để đối chiếu với Datadog.

## 9. Xác minh theo thứ tự từ runtime tới pathway

### Xác nhận agent đã nạp vào đúng JVM

Đọc startup diagnostics của hai process và bản ghi cấu hình runtime được sản phẩm hỗ trợ. Ghi phiên bản tracer và cấu hình DSM hiệu lực. Nếu cần log chi tiết cho một lần điều tra giới hạn, có thể dùng `DD_TRACE_DEBUG=true`, rồi tắt lại sau khi lấy đủ bằng chứng. Không thu nguyên môi trường hoặc credentials để đính kèm ticket. [Java SDK diagnostics settings](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Một dòng command trong tài liệu deploy không đủ nếu entrypoint đã bỏ qua nó. Đặc biệt kiểm tra biến chứa JVM options có thật sự được launcher sử dụng không. Có file agent trên ổ đĩa cũng chưa chứng minh JVM đã nạp file đó.

### Xác nhận message thực sự đi qua cả hai đầu

Với topic lab rỗng và group được kiểm soát:

- Producer phải có 20 dòng `broker_ack` và một `producer_done` cùng run ID.
- Consumer phải có 20 dòng `completed` tương ứng event IDs rồi `consumer_done`.
- Khi lỗi hoặc thiếu records, giữ partition/offset, run ID và trạng thái tiến trình để điều tra.

Không chỉ đếm 20 dòng bất kỳ nếu topic đã có dữ liệu cũ. `auto.offset.reset=earliest` không tự tua một group đã có committed offsets hợp lệ về đầu topic. Khi lặp bài thực hành, dùng kế hoạch topic/group/offset rõ ràng và không trộn event của các lượt chạy.

### Xác nhận topology và scope trong Datadog

Mở DSM với environment `lab` và cửa sổ bao phủ đợt chạy. Tìm các thành phần theo giá trị thực tế:

```text
dsm-java-producer -> dsm-java-lab -> dsm-java-consumer
```

Kiểm tra topic/cluster không bị nhầm với topic cùng tên ở môi trường khác. Dữ liệu xuất hiện còn phụ thuộc chu kỳ tổng hợp và gửi telemetry; không kết luận lỗi từ một lần refresh ngay khi application vừa thoát.

| Điều cần kiểm chứng | Bằng chứng chấp nhận được |
|---|---|
| Producer và consumer có identity đúng | Hai service tương ứng, cùng environment lab |
| Context nối hai đầu | Pathway đúng topic và các service đã instrument |
| Đợt message được quan sát | Activity/throughput trong cửa sổ thử, đối chiếu logs |
| Latency đúng nghĩa | Mốc bắt đầu/kết thúc và loại pathway phù hợp |
| Lag có khả năng được tạo | Client/tracer tương thích cùng metric/chiều dữ liệu thực tế |

Một trace riêng lẻ bị sampling hoặc chưa có logs ingest không tự phủ định DSM. Ngược lại, có một trace Kafka không thay cho bằng chứng pathway. Dùng từng tín hiệu để xác minh phần nó thực sự đại diện.

## 10. Tạo chậm có kiểm soát để kiểm tra cách diễn giải

Sau baseline, giữ group/topic đã hiểu offsets, chạy consumer mới với `LAB_DELAY_MS=300` rồi producer phát thêm một đợt 20 records. Đối soát đúng run ID và chờ đợt này hoàn tất.

Delay nằm sau khi record được `poll`. Nó không tự kéo dài thời điểm consume của chính record đó. Các record phía sau có thể phải chờ trước lần poll tiếp theo, làm tăng latency tới consume hoặc lag trong cửa sổ phù hợp.

Thử nghiệm nhỏ có thể quá ngắn để mỗi chart tổng hợp thể hiện rõ một hình dạng. Khi đó ghi nhận giới hạn số mẫu/cửa sổ và dùng logs làm bằng chứng thời gian xử lý; không gán con số không quan sát được cho DSM.

Một contract đo có thể viết:

```text
Mốc nguồn: producer tạo checkpoint gửi Kafka
Mốc đích: checkpoint nhận message ở consumer
Mốc nghiệp vụ bổ sung: log completed sau phần xử lý tổng hợp
Throughput: thao tác gửi/nhận, không mặc định là số công việc duy nhất
Lag: đúng group/partition và định nghĩa của metric đang xem
```

Không đổi tên latency tới consume thành thời gian hoàn tất giao dịch nếu hệ thống còn gọi HTTP, ghi database hoặc phát event tiếp. Các retry và message nhận lại có thể làm số thao tác khác với số event nghiệp vụ duy nhất.

## 11. Framework, concurrency và manual instrumentation

### Spring Kafka

Kiểm tra ba thứ riêng: phiên bản Spring Boot/BOM, `spring-kafka`, và `kafka-clients` đã resolve. Gắn tracer vào process chứa `KafkaTemplate` hoặc listener container thực tế. Không chỉ instrument một service HTTP phía trước rồi kỳ vọng worker triển khai riêng đã được instrument.

Listener có thể được gọi theo batch, giao việc cho executor hoặc gọi một producer tiếp theo. Những biến thể này cần thêm đợt kiểm chứng context so với baseline tuần tự. Không sao chép cấu hình commit của class lab sang listener container mà chưa kiểm tra cơ chế acknowledgment của framework.

### Thread pool và fan-out

Khi một consumer xử lý nhiều record song song, cần duy trì association giữa record và task. Nếu việc phát event tiếp theo diễn ra sau khi context của record gốc đã rời scope, pathway có thể bị thiếu hoặc gán sai nhánh.

Bắt đầu từ một đường tuần tự rồi thêm concurrency từng bước. Kiểm tra event IDs trong logs, nhóm/partition và đường context. Đừng kết luận map đúng chỉ vì tổng throughput tăng theo số replicas.

### Khi cần gọi API DSM thủ công

Với message client hoặc queue chưa có auto-instrumentation phù hợp, manual instrumentation ghi produce checkpoint, mang context theo message, rồi extract ở consume checkpoint. API Java được tài liệu đặt trong package `datadog.trace.api.experimental`; phải đối chiếu API có trong artifact đang pin và hành vi runtime của phiên bản đó. [DSM manual instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

Phác thảo dưới đây là thiết kế luồng, không phải code có thể biên dịch nguyên văn:

```text
producer:
  tạo carrier gắn với message thật
  ghi produce checkpoint cho queue/topic đích
  gửi body và carrier cùng message

consumer:
  đọc carrier từ message nhận được
  ghi consume checkpoint cho đúng queue/topic
  xử lý event trong scope/context đã được thiết kế
  truyền tiếp context nếu phát event kế tiếp
```

Không đặt thêm checkpoint cho cùng thao tác Kafka đã được integration tự động ghi chỉ để map trông đầy đủ hơn. Trước khi dùng manual API, xác định chính xác đoạn thiếu, quyền sở hữu instrumentation và đơn vị đếm để tránh double counting.

## 12. Chẩn đoán sự cố mà không thay đổi nhiều biến cùng lúc

| Hiện tượng | Cần kiểm tra trước | Bước tiếp theo có bằng chứng |
|---|---|---|
| JVM không khởi động sau khi thêm agent | Đường dẫn, quyền đọc, artifact, JVM tương thích | Đọc lỗi startup và khôi phục command đã biết hoạt động |
| Chỉ thấy một service | Tracer/DSM có ở cả hai JVM không | Kiểm tra startup config cùng message logs của phía thiếu |
| Có activity hai bên nhưng pathway rời | Headers và adapter trung gian | Theo dõi một event lab qua từng bước biến đổi |
| Có APM nhưng DSM vắng | Flag, runtime artifact, client hỗ trợ và scope | Đối chiếu ma trận rồi chạy lại đợt lab đã kiểm soát |
| Topology có nhưng không có lag | Phiên bản `kafka-clients`, đường metric và filter | Đặc biệt phân biệt giới hạn 3.7.x với consumer không hoạt động |
| Không consumer record nào | Broker access, group/topic, assignment, offsets | Giải quyết delivery/consume trước khi sửa checkpoint |
| Chỉ lỗi khi deploy image mới | Artifact, entrypoint và options thực tế | So sánh release record của hai image |
| Latency bất thường khi thêm executor | Context theo task, batch và scope | Trở lại baseline tuần tự để định vị đoạn thay đổi |

Giữ một positive control: cùng cluster lab, cùng workload nhỏ, một tổ hợp đã có bằng chứng hoạt động. Khi so sánh, chỉ thay một yếu tố như tracer hoặc client. Nếu đổi cùng lúc JVM, BOM, broker config và service name, rất khó biết thay đổi nào tạo kết quả.

Debug logs nên có thời hạn và phạm vi nhỏ vì volume cao làm việc đọc bằng chứng khó hơn. Giữ phần cấu hình không nhạy cảm cùng version record; loại bỏ credentials và dữ liệu nghiệp vụ khỏi gói điều tra.

## 13. Nâng phiên bản và triển khai có điểm dừng rõ ràng

Mỗi lần nâng tracer hoặc client nên có một bản ghi thay đổi:

1. Khả năng đang thiếu hoặc lỗi đang cần sửa là gì?
2. Release nào được chọn và giới hạn tương thích nào liên quan?
3. Bản dependency/runtime inventory sau build có đúng dự kiến không?
4. Producer/consumer vẫn gửi, xử lý và commit theo hành vi ứng dụng yêu cầu không?
5. Topology, latency, throughput và lag cần thiết có đủ bằng chứng không?
6. Có thay đổi service naming, overhead hoặc telemetry volume đáng kể không?

Bắt đầu ở lab/staging, sau đó một phạm vi triển khai có thể quan sát. Lưu artifact và cấu hình của release trước để có thể quay lại. Nếu rollback consumer/client, xem cả hành vi dữ liệu và cấu hình group; rollback instrumentation không phải lý do reset offsets hoặc replay message chưa đánh giá.

Khi bật DSM cho một process còn các process khác chưa bật, ghi rõ coverage đang chuyển tiếp. Tránh đọc pipeline đang instrument dở như một sơ đồ hoàn chỉnh của toàn hệ thống.

Giữ `service`, `env`, `version` nhất quán với định danh ứng dụng. Topic/group có danh mục được quản lý giúp lọc và phân quyền; run ID và event ID phục vụ logs đối soát. Không đưa giá trị thay đổi theo từng message vào service name hoặc metric tags để làm map phân mảnh và tăng số tổ hợp dữ liệu.

## 14. Tiêu chí hoàn tất instrumentation

Một bài lab hoàn tất cần mô tả được cả kết quả và giới hạn:

```text
JVM / Java tracer / Datadog Agent:
Client và framework đã resolve:
Release/image cùng checksum tracer:
Cấu hình DSM hiệu lực trên producer:
Cấu hình DSM hiệu lực trên consumer:
Cluster/topic/group lab:
Run ID, số delivery xác nhận và số completed:
Topology/pathway và cửa sổ thời gian đã xem:
Mốc latency và lag metric đã kiểm chứng:
Tính năng thiếu hoặc giới hạn phiên bản:
Thử nghiệm delay và kết quả thực tế:
Overhead/telemetry volume cần theo dõi:
Cấu hình debug tạm thời đã khôi phục:
```

Dừng đúng hai process lab sau khi lấy đủ bằng chứng. Chỉ dọn topic/group và cấu hình do bài lab sở hữu theo quy trình môi trường. Giữ bản ghi phiên bản cùng kết quả để lần nâng tiếp theo có baseline so sánh.

Bạn đã instrument được producer và consumer khi xác định được tổ hợp hỗ trợ đang chạy, context nối được đường message và metric được đọc đúng scope. Bằng chứng delivery, completion và trạng thái nghiệp vụ vẫn cần được đối soát riêng; chính sự phân biệt này giúp dùng Datadog để tìm chặng lỗi hoặc chậm mà không đánh đồng một pathway xuất hiện với mọi công việc đã thành công.