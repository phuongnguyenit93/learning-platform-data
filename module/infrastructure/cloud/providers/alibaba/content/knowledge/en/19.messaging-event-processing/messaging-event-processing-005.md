# Producer acknowledgement và độ bền của thông điệp trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu, container và serverless tới dịch vụ nhắn tin, xử lý sự kiện, bảo mật, quan sát hệ thống và quản lý chi phí. Bài thuộc chương **Nhắn tin và xử lý sự kiện** này tập trung vào **producer acknowledgement (ACK)** và **message durability** — cách xác định khi nào một sự kiện đã được hệ thống messaging tiếp nhận, dữ liệu còn an toàn đến đâu sau lỗi, và ứng dụng cần làm gì nếu **không nhận được phản hồi rõ ràng**.

Bối cảnh: ứng dụng **Spring Boot trên ECS/ACK** ghi nhận một lượt học viên thanh toán khóa học vào **ApsaraDB RDS MySQL**, rồi phát sự kiện `PaymentSucceeded` lên **ApsaraMQ for Kafka** hoặc **ApsaraMQ for RocketMQ** để gửi email, cấp quyền học và cập nhật báo cáo. Nếu API trả “Thanh toán thành công” nhưng sự kiện bị mất, học viên có thể bị thu tiền mà chưa được cấp khóa học. Ngược lại, nếu sự kiện được gửi hai lần sau timeout/retry, downstream có thể cấp quyền hoặc gửi email hai lần.

**Nội dung cốt lõi:** ACK của producer là **bằng chứng ở một ranh giới kỹ thuật**, **không đồng nghĩa** consumer đã xử lý thành công, dữ liệu đã được lưu vĩnh viễn, tất cả replica/Region đã nhận, hoặc nghiệp vụ đã đạt exactly-once. Độ bền thực tế phải xét **cơ chế broker lưu và nhân bản, số replica đạt điều kiện, sự cố mạng/leader, retention, timeout/retry, tính nguyên tử với RDS và khả năng idempotency/reconciliation**.

> **Phạm vi:** Bài dùng **ApsaraMQ for Kafka** và **ApsaraMQ for RocketMQ 5.x** làm hai ví dụ chính; có bảng so sánh **Simple Message Queue (SMQ, trước đây MNS)**. Tên tham số, chế độ ACK và khả năng tính năng phụ thuộc **loại storage/topic, instance edition, phiên bản SDK/server, Region và protocol**. Nội dung dựa trên tài liệu Alibaba Cloud cập nhật đến **29/11/2026**; luôn kiểm tra Console/tài liệu product thực tại khi triển khai.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **producer send, broker ACK, replication ACK, consumer ACK/offset commit và business commit**.
2. Vẽ các mốc trạng thái của sự kiện từ request đến lưu trên broker, tiêu thụ và side effect.
3. Giải thích vì sao **timeout ≠ không gửi thành công** và vì sao retry có thể tạo bản sao.
4. So sánh **Kafka `acks=0`, `acks=1`, `acks=all/-1`**, **leader/ISR**, `min.insync.replicas` và replication factor dưới góc nhìn durability.
5. Biết sự khác nhau giữa **ApsaraMQ for Kafka cloud storage và local storage**; không mặc định `enable.idempotence=true` dùng được với mọi topic.
6. Cấu hình **Kafka Java producer** chờ ACK bằng `Future<RecordMetadata>` hoặc callback và xử lý mọi lỗi theo business key.
7. Phân biệt **RocketMQ 5.x synchronous, asynchronous và one-way send**, `SendReceipt`, retries và unknown outcome.
8. Hiểu retention, replication cross-AZ, DR cross-Region và vì sao ACK không biến broker thành backup vô hạn.
9. Xây **transactional outbox** để liên kết RDS commit với sự kiện cần gửi, cùng **idempotent consumer** bảo vệ side effects.
10. Thiết kế timeouts, retry budget, backoff/jitter, buffering, graceful shutdown và circuit breaker không mất events.
11. Quan sát **send success/failed/unknown, latency, retries, in-flight requests, broker throttling, replica health và consumer lag**.
12. Thực hành gửi message bằng Kafka/RocketMQ SDK, mô phỏng mất ACK và lập kế hoạch kiểm chứng durability trên môi trường lab.
13. Phân biệt “ACK đã nhận” với **business-completion SLO**, thực hiện runbook khi message có nguy cơ bị mất/nhân đôi.
14. Đề xuất cấu hình và bằng chứng nghiệm thu khác nhau cho telemetry, notification và payment/enrollment.

## 2. ACK của producer khác ACK của consumer và commit giao dịch

### 2.1. Năm mốc không được gộp thành một

| Mốc | Chủ thể phản hồi | Điều nó xác nhận | **Không** chứng minh |
| --- | --- | --- | --- |
| **A. Accepted locally** | Producer SDK nhận vào buffer khi gọi `send()` | Request đã được nhận trong client/process | Broker đã nhận hoặc lưu |
| **B. Producer ACK** | Broker trả response/`SendReceipt`/Kafka metadata | Broker công nhận send theo policy của product/acks | Consumer đã đọc hay nghiệp vụ thành công |
| **C. Replica/storage condition** | Broker/ISR/distributed storage | Các bản sao đáp ứng tiêu chí durability cụ thể | Cross-Region DR hoặc retention vô hạn |
| **D. Consumer ACK/offset commit** | Consumer báo hoàn tất/commit progress | Broker biết mốc consume theo API | Side effect trong RDS/OSS/email thật sự hoàn tất nếu ACK sai thời điểm |
| **E. Business commit** | DB và hệ thống nghiệp vụ | Giao dịch/cấp quyền/thanh toán được commit | Có sự kiện downstream nếu không có outbox/transaction protocol |

**Ví dụ sai:** trong Spring Boot gọi `kafkaProducer.send(record); return 200;`. `send()` **thường trả ngay** với một `Future`; API response có thể hoàn thành khi message còn trong buffer ứng dụng, chưa được broker ACK.

**Ví dụ sai khác:** consumer đọc event, gửi ACK hoặc commit offset **trước** khi ghi quyền học viên vào RDS. Nếu JVM crash sau ACK nhưng trước SQL commit, broker có thể không giao lại sự kiện, dẫn tới mất side effect.

### 2.2. Producer ACK không phải HTTP status của API

Một API có thể trả:

- **`201 Created`** sau khi order RDS được commit — nghĩa là order được ghi, chưa khẳng định event đã đến broker.
- **`202 Accepted`** sau khi order + outbox event được commit trong RDS — hệ thống cam kết **xử lý sự kiện bất đồng bộ**, không hứa downstream hoàn tất.
- **`200 OK`** sau khi đã có business side effect ở consumer — chỉ hợp lệ nếu API thật sự chờ được trạng thái và kiểm chứng.
- **`5xx`** do timeout publish — **không chứng minh broker chưa ghi**; client retry ngay có thể nhân đôi event.

Do đó cần một **contract** rõ: ứng dụng hứa với caller điều gì khi response, phần nào sẽ được xử lý eventual, và người dùng kiểm tra trạng thái ở đâu.

### 2.3. Message lifecycle tham chiếu

~~~mermaid
sequenceDiagram
  autonumber
  participant C as Client / API
  participant P as Producer SDK
  participant B as Broker leader / storage
  participant R as Replica / durable layer
  participant U as Consumer
  participant DB as RDS / business side effect
  C->>P: Produce event with stable business ID
  P->>P: Enqueue / batch / serialize
  P->>B: Send record / message
  B->>R: Replicate/persist per product settings
  R-->>B: Replication/storage condition met
  B-->>P: Producer ACK / SendReceipt
  P-->>C: Send confirmed at broker boundary
  B->>U: Deliver / fetch message
  U->>DB: Idempotent business transaction
  DB-->>U: Commit success
  U-->>B: Consumer ACK / offset progress
~~~

**Chú ý:** sơ đồ mô tả quan hệ logic, không khẳng định mọi product có 2 bước sync replication hoặc callback network giống nhau. Với Kafka `acks=0/1`, broker có thể không đợi Replica; với RocketMQ cloud-native storage, ý nghĩa ACK tuân theo cơ chế managed service/edition.

## 3. Tư duy durability: dữ liệu được bảo vệ ở tầng nào?

### 3.1. Các lớp rủi ro và bảo vệ

| Lớp | Mất dữ liệu có thể xảy ra khi | Biện pháp |
| --- | --- | --- |
| **Client memory** | JVM crash sau khi record được enqueue nhưng chưa gửi | Chờ ACK/callback, graceful flush; sự kiện critical phải có outbox bền vững |
| **Network/response** | Broker đã ghi nhưng ACK bị mất | Unknown outcome + business dedupe, retry có kiểm soát |
| **Broker leader** | Leader lỗi trước khi followers có record | `acks=all`/ISR và replica/HA policy phù hợp |
| **Storage** | Chỉ tồn tại ở page cache/log chưa đáp ứng persistence expectation; disk/node gặp lỗi | Hiểu cơ chế fsync/replicas/cloud disks; không đánh đồng ACK với sync-to-disk ở mọi platform |
| **Availability Zone** | AZ lỗi và bản sao không sẵn tại AZ khác | Kiểm tra multi-AZ **data** replication mode, không chỉ service routing |
| **Region** | Mất toàn Region, cross-region async lag | DR replication + reconciliation; không có zero-RPO tự động |
| **Retention** | Message cũ bị xóa do chính sách hoặc storage áp lực | Thiết lập thời gian lưu phù hợp với backlog/RTO; archive/replay source |
| **Application** | DB commit nhưng event chưa publish hoặc consumer xử lý trùng | Transactional outbox + idempotent consumer + reconciliation |

### 3.2. Durability ≠ availability ≠ exactly-once

- **Durability:** record được giữ theo cam kết lưu/replication/retention khi có failure trong fault model.
- **Availability:** producer/consumer có thể kết nối và tiếp tục xử lý dù một số nodes/AZ bị lỗi.
- **At-most-once:** có thể mất message, thông thường tránh trùng vì không retry hoặc commit trước.
- **At-least-once:** ưu tiên không mất trong phạm vi điều kiện, nhưng **có thể duplicate** khi retry/ACK lost.
- **Exactly-once:** trong một **phạm vi cụ thể** (ví dụ Kafka transaction qua các topic tương thích), không phải mọi external side effect trong RDS/email/payment cũng được giao dịch nguyên tử.

Không có một chữ `ACK` hay `exactly-once` trong UI thay thế cho việc xác định **phạm vi end-to-end và fault assumptions**.

### 3.3. Kịch bản ACK lost nhưng message đã được ghi

~~~mermaid
sequenceDiagram
  participant P as Producer
  participant B as Broker
  participant C as Consumer
  P->>B: Send event E(key=order-42/paid)
  B->>B: Persist/replicate E
  B--xP: ACK bị mất do đứt mạng
  Note over P: Timeout: kết quả không xác định
  P->>B: Retry E với cùng business key
  B->>B: Có thể ghi E lần hai
  B->>C: Deliver E bản gốc
  B->>C: Deliver E bản retry
  Note over C: Dedupe bằng business key trong DB transaction
~~~

**Đừng xử lý timeout bằng “tạo một event ID mới và retry mãi”**. Điều đó có thể biến một sự kiện nghiệp vụ thành nhiều sự kiện độc lập. Hãy giữ **event_id/business key ổn định**, điều tra kết quả nếu product có query/trace, và dùng idempotent receiver.

### 3.4. Không có ACK có hai nguyên nhân trái ngược

~~~text
Case A — Message never reached broker
  Producer -> network error -> broker receives nothing
  Timeout observed by client
  Retry is needed to avoid loss.

Case B — Broker stored message, response lost
  Producer -> broker persists message -> ACK dropped
  Timeout observed by client
  Blind retry may generate duplicate.

Client sees same timeout in both cases.
=> Outcome is UNKNOWN, not FAILED_WITH_CERTAINTY.
~~~

Cách xử lý đúng cho business-critical event là **retry theo budget, lưu lại ý định gửi bền vững, và bảo đảm consumer idempotent**; không tự tin vào phân biệt mà mạng không cung cấp.

## 4. ApsaraMQ for Kafka: `acks=0`, `acks=1` và `acks=all`

### 4.1. Bảng so sánh producer acknowledgement

Theo **ApsaraMQ for Kafka Client parameter configuration** và **Best practices for producers** cập nhật tháng 3/2026:

| `acks` | Khi client coi send thành công | Khả năng mất message | Phù hợp |
| --- | --- | --- | --- |
| **`0`** | Không đợi broker response; record có thể mới ở local socket buffer | **Cao**: client không biết broker có nhận không | Telemetry không critical, chấp nhận loss |
| **`1`** | Leader đã ghi vào log của nó, không đợi tất cả follower ISR | Leader crash trước replication có thể mất acknowledged record | Workload ưu tiên throughput, RPO chấp nhận mất một phần |
| **`all` / `-1`** | Broker đợi **tất cả in-sync replicas (ISR)** đáp ứng điều kiện ghi | Bền hơn trong ISR fault model; vẫn tùy actual ISR size/quorum, storage và configuration | Events nghiệp vụ cần durability cao |

Tài liệu Kafka Alibaba Cloud gợi ý `acks=1` cho một số workload muốn throughput. **Đây là đánh đổi hiệu năng**, không phải khuyến nghị mặc định cho tiền/đơn hàng. Với payment/enrollment, ưu tiên **`acks=all` khi storage engine hỗ trợ đúng semantics**, thêm outbox và kiểm soát durability end-to-end.

**`acks=all` không có nghĩa “đợi mọi replica đã từng được cấu hình”**: nó đợi những replicas **đang ở ISR**, với điều kiện server kiểm soát độ lớn ISR. Nếu ISR chỉ còn 1 replica và cấu hình tối thiểu cho phép, một ACK `all` có thể vẫn không cung cấp hai bản sao độc lập.

### 4.2. Replica factor, ISR và `min.insync.replicas`

Trong **Apache Kafka dùng native ISR**:

- **Replication factor (RF)**: số replicas mong muốn của một partition (ví dụ RF=3).
- **Leader**: replica nhận writes và phân phối đến followers.
- **ISR**: tập replicas theo kịp leader theo tiêu chuẩn broker.
- **`acks=all`**: đợi các replicas còn trong ISR phản hồi.
- **`min.insync.replicas`**: số ISR tối thiểu để accept write với `acks=all`; thiếu ISR dẫn tới lỗi như `NotEnoughReplicasException` hoặc `NotEnoughReplicasAfterAppendException`.

Ví dụ RF=3, `min.insync.replicas=2` và `acks=all`: nếu chỉ còn một ISR, hệ thống **từ chối writes** để tránh phá durability objective. Đổi lại, **availability của write giảm** trong sự cố thiếu replica.

**Quan trọng với managed service:** `min.insync.replicas` là khái niệm Kafka chuẩn; quyền kiểm soát thực tế có thể bị **Alibaba Cloud quản lý/giới hạn theo engine/topic/instance edition**. Không hứa mọi user có thể tự đổi broker config; kiểm tra Kafka topic/storage settings được Console hoặc API hỗ trợ.

### 4.3. Ví dụ fault matrix của Kafka native-ISR

| Tình huống | `acks=1` | `acks=all` với min ISR phù hợp |
| --- | --- | --- |
| Leader ghi rồi ACK, follower chưa kịp replicate; leader mất | Có nguy cơ message biến mất | ACK chưa hoàn thành nếu chưa đạt ISR condition |
| Leader và follower đồng bộ, sau đó leader mất | Có thể sống sót nếu follower có record | Có khả năng giữ record trong ISR |
| ISR giảm thấp hơn min ISR | Leader có thể tiếp nhận tùy policy | Broker từ chối write; producer nhận lỗi/retry |
| Network partition khiến producer timeout | Không biết broker có ghi chưa | Vẫn unknown outcome, có thể duplicate khi retry |
| Consumer commit offset trước DB commit | Mất business side effect có thể xảy ra | **Không được `acks=all` giải quyết** |
| Message vượt retention, consumer chưa đọc | Có thể mất quyền replay | **Không được `acks=all` giải quyết** |

### 4.4. ACK và disk flush/fsync không phải một

Trong Apache Kafka, ACK thường phản ánh **append tới broker log và ISR replication**, không tự khẳng định mọi bytes đã được `fsync` đồng thời trên disk trước phản hồi. Kafka/managed storage dựa vào nhiều replicas, storage subsystem và cơ chế recover; **không suy từ một ACK rằng đã có bản backup bất biến**.

Trong Alibaba Cloud, topics có thể dùng **cloud storage hoặc local storage**, với kiến trúc lưu/replication khác nhau. Không dùng mô hình ISR thuần của local storage để giải thích **mọi chi tiết lưu của cloud storage**; đọc đúng product/storage engine guide.

## 5. ApsaraMQ for Kafka: cloud storage và local storage là hai trường hợp khác nhau

### 5.1. Đây là điểm phải kiểm chứng trước khi cấu hình

Theo tài liệu **Comparison between storage engines** và FAQ của Alibaba Cloud:

| Thuộc tính | Cloud storage | Local storage |
| --- | --- | --- |
| Nền tảng | Thuật toán phân tán trên cloud disks Alibaba | Cơ chế Kafka native ISR |
| Phổ biến/edition | Mặc định hoặc duy nhất ở một số edition, phù hợp nhiều workloads | Có ở tổ hợp edition/topic hỗ trợ, thường Professional Edition non-serverless |
| Copies dữ liệu | Distributed storage replica model theo product | Kafka partition replicas, ISR |
| `enable.idempotence` | **Không hỗ trợ** ở tài liệu Alibaba Cloud 2026 | **Có hỗ trợ**, cần quyền ACL khi bật |
| Kafka transactions/compaction | Không hỗ trợ theo comparison guide | Có hỗ trợ theo điều kiện |
| Message ordering | Có giới hạn khi failover theo tài liệu | Partition-order semantics của native Kafka/ISR |
| Chọn engine | Không phải mọi SKU cho tự chọn | Kiểm tra Console khi tạo topic |

**Rủi ro đặc biệt:** Kafka Java client **3.0+** thường bật `enable.idempotence=true` mặc định; nếu topic là **cloud storage** trên ApsaraMQ, producer có thể gặp `CORRUPT_MESSAGE` hoặc `Cluster authorization failed`. Theo hướng dẫn Alibaba Cloud tháng 6/2026, cần đặt `enable.idempotence=false` trên cloud storage. Với **local storage** và ACL, producer phải có quyền `IDEMPOTENT_WRITE` trên cluster.

Vì vậy **không copy cấu hình** `acks=all, enable.idempotence=true` từ một blog Kafka tự quản lý sang mọi ApsaraMQ for Kafka. Dùng **business key/outbox/consumer dedupe** dù producer idempotence bật hay tắt.

### 5.2. `acks=all` không tự giải quyết duplicate ở cloud storage

Với cloud storage, mặc dù có nhiều lớp lưu bền, client Kafka **không hỗ trợ broker-side idempotent producer** theo tài liệu sản phẩm. Một retry sau lost ACK có thể tạo duplicate. Với local storage có idempotent producer, broker dùng producer sequence để giảm duplicates **trong phạm vi phiên producer và partition theo tính năng**; **không** thay cho idempotency key ở RDS hoặc đảm bảo external exactly-once.

### 5.3. Những thứ phải xác nhận trên Console trước lab

1. Instance edition/type và Kafka protocol/server version.
2. **Topic storage engine = Cloud Storage hay Local Storage** (nếu có tùy chọn).
3. Replication/partition topology và khả năng điều khiển `min.insync.replicas`.
4. Network: VPC endpoint/bootstrap servers, SASL/TLS/ACL, Region.
5. Topic retention, partition count/quota, max message bytes.
6. SDK version và defaults `acks`, `enable.idempotence`, retries, delivery timeout.
7. Billing cho traffic, partitions, storage, replication và CloudMonitor/logs.

## 6. Producer Kafka Java: đợi ACK đúng cách, tránh báo thành công quá sớm

### 6.1. API `send()` thường không đợi broker ACK

~~~java
// Kafka Producer API minh họa: dòng này CHƯA chứng minh broker ACK.
Future<RecordMetadata> future =
    producer.send(new ProducerRecord<>(topic, businessKey, payloadJson));

// Chờ kết quả theo timeout mới có thể biết broker đã ACK ở mức acks cấu hình.
RecordMetadata metadata = future.get(15, TimeUnit.SECONDS);
~~~

Kafka `producer.send()` có thể đưa record vào **local memory buffer** và trả `Future`. Nếu gửi async, **completion callback** là nơi xác định success/failure; không log “publish success” ngay sau `send()`. Nếu xử lý business response đồng bộ, cần cân nhắc không làm API thread treo dài trong lúc broker tạm lỗi — **transactional outbox** thường tốt hơn cho business-critical events.

### 6.2. Cấu hình Kafka producer trên local-storage topic

Ví dụ chỉ dùng khi **ApsaraMQ for Kafka topic thật sự hỗ trợ local storage + idempotence**. Không hardcode SASL password/bootstrap URL; các biến môi trường phải được cấp bởi cơ chế secrets. Tài liệu SDK là Java Kafka client (không phải RocketMQ Java SDK).

~~~java
import java.time.Duration;
import java.util.Properties;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

public class KafkaAckLab {
    public static void main(String[] args) throws Exception {
        String bootstrap = System.getenv("KAFKA_BOOTSTRAP_SERVERS");
        String topic = System.getenv("KAFKA_TOPIC");
        if (bootstrap == null || topic == null) {
            throw new IllegalStateException("Missing lab Kafka environment settings");
        }

        Properties p = new Properties();
        p.put("bootstrap.servers", bootstrap);
        p.put("key.serializer", StringSerializer.class.getName());
        p.put("value.serializer", StringSerializer.class.getName());

        // CHỈ CHO LOCAL-STORAGE TOPIC CÓ IDEMPOTENCE / ACL PHÙ HỢP.
        p.put("acks", "all");
        p.put("enable.idempotence", "true");
        p.put("retries", "10");
        p.put("max.in.flight.requests.per.connection", "5");

        // Các timeout này là ví dụ lab, cần tune theo SLA + broker RTT.
        p.put("request.timeout.ms", "30000");
        p.put("delivery.timeout.ms", "120000");
        p.put("retry.backoff.ms", "1000");
        p.put("linger.ms", "5");
        p.put("batch.size", "16384");

        // THÊM security.protocol, SASL mechanism/JAAS, SSL truststore theo
        // đúng ApsaraMQ endpoint và secret injection trong môi trường lab.
        // Không bỏ qua TLS verification hoặc commit password vào repository.

        String eventId = "order-lab-1001/payment-succeeded/v1";
        String json = "{\"event_id\":\"" + eventId +
                      "\",\"order_id\":\"order-lab-1001\",\"status\":\"PAID\"}";

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(p)) {
            ProducerRecord<String, String> record =
                new ProducerRecord<>(topic, "order-lab-1001", json);
            record.headers().add("event-id",
                eventId.getBytes(java.nio.charset.StandardCharsets.UTF_8));

            try {
                RecordMetadata m = producer.send(record)
                    .get(15, TimeUnit.SECONDS);
                System.out.printf("ACK: topic=%s partition=%d offset=%d%n",
                    m.topic(), m.partition(), m.offset());
            } catch (TimeoutException e) {
                // UNKNOWN: broker có thể đã ghi; không sinh event_id mới.
                System.err.println("UNKNOWN delivery outcome: " + eventId);
                throw e;
            } catch (ExecutionException e) {
                // Kiểm tra cause để phân loại lỗi retryable/permanent.
                System.err.println("Send failed/uncertain: " + eventId +
                    ", cause=" + e.getCause().getClass().getSimpleName());
                throw e;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                // Giữ outbox event pending nếu có; KHÔNG tuyên bố đã bị mất.
                throw e;
            }
        }
    }
}
~~~

**Cảnh báo:** đây là mẫu cấu hình để học ACK và xử lý lỗi, **không phải chương trình production hoàn chỉnh**. Cần thêm dependency Kafka client tương thích với instance, SASL_SSL/ACL/TLS, connection health, request quotas và giao thức lấy secrets. Đặc biệt `future.get(15s)` timeout **không tự hủy message đang được gửi**: producer có thể hoàn thành send sau khi caller bỏ đợi; dùng `delivery.timeout.ms`, retry budget và persisted outbox để điều phối.

### 6.3. Nếu topic dùng cloud storage

Thay riêng cấu hình tương thích:

~~~java
// Khi topic ApsaraMQ for Kafka dùng CLOUD STORAGE:
p.put("acks", "all");
p.put("enable.idempotence", "false"); // Bắt buộc theo product support
p.put("retries", "10");
// Vẫn cần event ID ổn định + outbox + consumer idempotent.
~~~

**Không coi việc tắt idempotence là “tắt ACK”.** `acks=all` vẫn yêu cầu xác nhận của broker theo cơ chế Kafka/managed storage có hỗ trợ; tắt producer idempotence chỉ làm mất khả năng broker khử trùng ở phạm vi producer sequence, nên application cần chủ động chống duplicate. Kafka transactional API (`initTransactions/commitTransaction`) cũng **không khả dụng** trên cloud storage theo comparison guide; kiểm tra product matrix trước khi dùng.

### 6.4. Async callback và lifecycle của producer

~~~java
// Giả định producer, record được khởi tạo như mẫu trên.
producer.send(record, (metadata, exception) -> {
    if (exception == null) {
        // Broker ACK theo acks config, KHÔNG phải consumer đã xử lý.
        markSendAckedInMetrics(eventId, metadata.topic(), metadata.partition());
    } else {
        // Giữ event pending để background dispatcher retry/cảnh báo.
        markSendUnknownOrFailed(eventId, exception);
    }
});
~~~

Hai hàm `markSendAckedInMetrics` và `markSendUnknownOrFailed` là **placeholder nghiệp vụ**, không phải Kafka SDK API; cần tự triển khai một outbox state machine **idempotent**. Callback chạy trên thread client/IO: **không chặn hàng giây, không gọi SQL nặng**, và không được đánh dấu outbox DONE nếu việc ghi trạng thái DONE chưa bền vững.

Nếu service shutdown trước callback, có thể mất records trong memory; gọi `flush()`/`close(Duration)` theo shutdown lifecycle, hạn chế request mới, và để outbox re-drive những sends chưa được xác nhận. **`flush` không biến dữ liệu thành durable nếu broker không phản hồi hoặc cấu hình `acks` yếu**.

### 6.5. Ý nghĩa của metadata

Một Kafka `RecordMetadata` trả về `topic, partition, offset` sau khi request được broker hoàn tất theo cấu hình:

- **Offset** chứng tỏ một vị trí log đã được cấp/ack ở partition; không thay content integrity check.
- Với `acks=0`, thông tin offset có thể không xác định (`-1` theo client behavior), vì broker không xác nhận.
- Một offset mới **không bảo đảm tất cả consumers đã commit tới offset đó**.
- Partition count/keys ảnh hưởng ordering; khi retry với producer settings không phù hợp hoặc đổi số partitions, thứ tự các events cùng entity có thể bị ảnh hưởng.

Không dùng Kafka offset hoặc RocketMQ MessageId làm **duy nhất business dedupe key**. Chọn `event_id` do ứng dụng tạo ổn định qua retries.

## 7. Kafka retries, idempotence, ordering và transactional scope

### 7.1. Retry là điều kiện cần, nhưng không đủ

Các tham số Kafka producer thường cần kiểm:

| Tham số | Vai trò | Rủi ro cấu hình |
| --- | --- | --- |
| `retries` | Thử lại khi lỗi có thể retry | Không xử lý permanent auth/schema failures; số lần quá lớn che incident |
| `retry.backoff.ms` | Khoảng đợi giữa retries | Backoff nhỏ gây retry storm |
| `request.timeout.ms` | Thời gian chờ một request đến broker | Quá thấp tạo timeouts giả khi replica/queue bận |
| `delivery.timeout.ms` | Budget tổng cho send bao gồm queue/batching/retries | Hết budget dẫn đến error/unknown outcome cần outbox |
| `max.block.ms` | Giới hạn chờ metadata/buffer trong `send()` | Buffer đầy có thể block API thread |
| `buffer.memory` | Bộ nhớ cho records chưa gửi | RAM pressure, crash mất buffer |
| `linger.ms`, `batch.size` | Trade-off batching throughput/latency | Batch quá lâu làm tail latency tăng |
| `max.in.flight.requests.per.connection` | Số request đang chờ ACK trên connection | Với retries/no idempotence có thể reorder |
| `enable.idempotence` | Giảm duplicate producer retries khi hỗ trợ | **Cloud-storage topic ApsaraMQ không hỗ trợ** |
| `compression.type` | Giảm bytes truyền và lưu | CPU encode/decode, compatibility |
| `acks` | Mức xác nhận broker | `0/1` có thể không đáp ứng durability SLO |

**Khi `acks=0`**, producer không thể biết failure broker ở tầng ACK; retries không thể thay xác nhận. **Khi `acks=all`**, việc retry vẫn cần giải quyết timeout, broker leader election và throttling. End-to-end reliability thường cần **persistent intent + broker ACK + idempotent consumer**.

### 7.2. Kafka idempotent producer bảo vệ phạm vi nào?

Trên **native Kafka / ApsaraMQ local-storage topic khi hỗ trợ**, idempotent producer sử dụng producer ID/sequence để ngăn **một số duplicate sinh ra do client retries** trên cùng partition/producer session. Nhưng:

- Không khử một business event được một **instance mới** gửi lại bằng business key khác.
- Không ngăn hai microservices cùng publish cùng event nghiệp vụ.
- Không tự giao dịch với **RDS, OSS, email hoặc payment gateway**.
- Không chứng minh consumer nhận một lần tuyệt đối; consumer rebalancing/commit failure có thể xử lý trùng.
- Nếu topic là **cloud storage**, không được giả định tính năng này hiện diện.

Nếu cần Kafka transactions để đọc một topic và ghi sang topic khác atomically theo Kafka protocol, kiểm tra **storage engine local, edition, broker/client version, ACL và `read_committed`**. Ngay cả khi Kafka transaction hợp lệ, **giao dịch RDS khác không tham gia atomic** trừ khi được thiết kế riêng.

### 7.3. Retry có thể đổi thứ tự nếu không có idempotence

~~~text
Producer sends E1 and E2 on same partition.
  E1 fails temporarily.
  E2 succeeds.
  Producer retries E1.
Broker order can become E2, E1.

Mitigation:
  - local storage with supported idempotent producer, correct limits;
  - stable key -> same partition for one order;
  - bounded in-flight requests when ordering matters;
  - consumer uses business revision/sequence and rejects stale transitions.
~~~

**Có cùng Kafka record key chưa đủ chứng minh absolute order** nếu producer retries/partition count changes hoặc nhiều producers phát theo một entity không có sequencing. Với nghiệp vụ đơn hàng, lưu **`order_version`** trong RDS và event, consumer áp dụng state transition có version guard.

### 7.4. Min ISR: ví dụ trade-off durability vs write availability

Giả sử native Kafka topic có **RF=3** và admin có thể cấu hình **`min.insync.replicas=2`**:

| ISR hiện tại | Producer `acks=all` | Kết quả kỳ vọng |
| --- | --- | --- |
| 3 replicas | Đợi các replicas trong ISR | Write có thể thành công sau đồng bộ |
| 2 replicas | Đợi cả 2 ISR | Write có thể thành công, reduced redundancy |
| 1 replica | Không đủ min ISR | Write bị từ chối; producer retry/throttle/alert |
| 0 available leader | Không route được | Không có broker ACK |

Đó là **ví dụ về native ISR**, không phải thông số mặc định của Alibaba Cloud mọi loại instance. Khi managed service từ chối write trong lúc ISR thiếu, **đây là cơ chế bảo vệ dữ liệu**, không nên sửa min ISR xuống 1 chỉ để dashboard xanh mà không có quyết định RPO và phê duyệt.

### 7.5. Không xử lý failure bằng “trả thành công giả”

Nếu API đã commit RDS order nhưng Kafka send lỗi:

- Nếu **không có outbox**, app không thể rollback RDS commit chỉ bằng exception từ Kafka. Có khả năng missing event.
- Nếu outbox được insert **cùng transaction với order**, commit DB đảm bảo **đã lưu ý định phát**; publisher retry độc lập, có backoff/DLQ/reconciliation.
- API có thể trả `202 Accepted` và cung cấp endpoint trạng thái xử lý sau.
- Không gửi lại thanh toán bên ngoài chỉ vì publish timeout; phải **dedupe theo order/payment ID**.
- Nếu broker outage dài, backlog outbox tăng: cần metric/alert và capacity policy, không bỏ event pending.

## 8. ApsaraMQ for RocketMQ 5.x: synchronous, asynchronous và one-way

### 8.1. Tên “ACK” trong RocketMQ không phải Kafka `acks`

RocketMQ Java SDK 5.x có producer API và **`SendReceipt`**. Không nên tìm tham số Kafka `acks=0/1/all` trong RocketMQ 5 client; phải phân biệt **chế độ gửi** và cơ chế lưu/nhân bản **của instance edition**.

| RocketMQ send mode | Producer quan sát | Đánh đổi | Khi dùng |
| --- | --- | --- | --- |
| **Synchronous** | Chờ kết quả hoặc nhận exception; `SendReceipt` nếu thành công | Calling thread có thể block khi broker chậm/retry | Events quan trọng cần xác nhận trước bước kế tiếp |
| **Asynchronous** | Nhận result/failure trong future/callback | Không block caller, nhưng phải giữ lifecycle, theo dõi future | Throughput cao, pipeline event-driven có outbox |
| **One-way** (theo SDK/phiên bản hỗ trợ) | Không chờ response broker | Không thể khẳng định broker tiếp nhận, có thể mất | Logs/telemetry chấp nhận loss |

Tài liệu **RocketMQ 4.x** trình bày 3 chế độ `send/send with callback/sendOneway`. **RocketMQ 5.x dùng API khác**; đừng sao chép nguyên mã 4.x vào 5.x. Với 5.x, kiểm **Normal Messages/SDK** và các phương thức `send()`, `sendAsync()` của bản Java client thực tế. Với message loại **ordered, delayed, transactional**, kiểm topic type và các semantics khác nhau.

### 8.2. Ví dụ RocketMQ 5.x Java gửi normal message và nhận `SendReceipt`

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

public class RocketMq5AckLab {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ROCKETMQ_ENDPOINT");
        String topic = System.getenv("ROCKETMQ_NORMAL_TOPIC");
        if (endpoint == null || topic == null) {
            throw new IllegalStateException("Missing RocketMQ lab environment");
        }

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration configuration = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            // Thêm credential provider khi phương thức truy cập yêu cầu.
            // Không hardcode password/AccessKey; VPC auth tùy instance.
            .build();

        Producer producer = provider.newProducerBuilder()
            .setClientConfiguration(configuration)
            .setTopics(topic)
            .build();

        String businessKey = "order-lab-1001/payment-succeeded/v1";
        Message message = provider.newMessageBuilder()
            .setTopic(topic)
            .setKeys(businessKey)
            .setTag("payment")
            .setBody(("{\"event_id\":\"" + businessKey + "\"}")
                .getBytes(StandardCharsets.UTF_8))
            .build();

        try {
            SendReceipt receipt = producer.send(message);
            // Broker accepted theo RocketMQ 5.x send contract.
            System.out.println("ACK messageId=" + receipt.getMessageId());
        } catch (ClientException e) {
            // Failure/timeout có thể là UNKNOWN. Giữ businessKey ổn định
            // và outbox pending để đối soát/retry, tránh phát trùng side effect.
            System.err.println("Send failed or uncertain: " + businessKey);
            throw e;
        } finally {
            producer.close(); // Đóng theo lifecycle SDK hiện hành.
        }
    }
}
~~~

**Đây là lab minh họa.** Cần dependency `rocketmq-client-java` đúng phiên bản, endpoint của instance, topic **MessageType=Normal**, quyền data-plane theo RocketMQ 5.x và client network/TLS phù hợp. `SendReceipt` chứa MessageId để tra trace, **không** chứng minh consumer đã cập nhật RDS hoặc tất cả Regions nhận event. Trong ApsaraMQ RocketMQ 5.x, **HTTP protocol SDK 4.x không tương thích 1:1 với 5.x**; chọn SDK đúng phiên bản.

### 8.3. Async result vẫn cần được quan sát

~~~java
// Đoạn minh họa sau giả định producer và message từ mẫu RocketMQ 5.x.
producer.sendAsync(message).whenComplete((receipt, error) -> {
    if (error == null) {
        // ACK broker được trả qua future, không đồng nghĩa business done.
        recordSendConfirmation(businessKey, receipt.getMessageId());
    } else {
        // Tùy lỗi, outcome có thể UNKNOWN sau timeout/network loss.
        markPendingForReconciliation(businessKey, error);
    }
});
~~~

`recordSendConfirmation` và `markPendingForReconciliation` là **business placeholders**. Nếu publisher process chết trước callback, không được mất ý định gửi: **transactional outbox** hoặc durable job store phải nắm giữ trách nhiệm. Bảo đảm producer không bị đóng trước khi future hoàn thành hoặc outbox publisher đã xử lý shutdown.

### 8.4. RocketMQ send retries và flow control

Theo **RocketMQ 5.x Sending retry and throttling** (03/2026):

- SDK có retries built-in cho send lỗi, **sync throw exception** sau hết retry, **async future/callback báo lỗi**.
- Retry có thể khởi động do network exception, timeout, broker restart hoặc broker throttling.
- Với throttling, SDK dùng exponential backoff + jitter theo policy; **không viết vòng while(true) retry không giới hạn** ngoài SDK.
- **Timeout outcome không chắc chắn**: broker đã lưu rồi response bị mất, retry có thể duplicate.
- Retry budget cần phối hợp per-request timeout + max retries; sync mode có thể block business thread lâu.
- **Transactional messages** trong 5.x có policy retry riêng; tài liệu ghi SDK chỉ hỗ trợ transparent retry, **không retry trên network exceptions/timeouts** như normal messages. Không tái sử dụng policy normal một cách máy móc.

Ví dụ lập kế hoạch (số minh họa, không mặc định của mọi SDK):

\[
T_{\text{sync retry budget}}\approx N_{\text{attempts}}\times T_{\text{request}}+
\sum T_{\text{backoff}}.
\]

Nếu dự kiến 5 attempts mỗi request timeout 3 giây, chưa kể backoff tổng có thể ~15 giây hoặc hơn; API p95 budget 200 ms **không thể chờ đồng bộ mãi**. Dùng outbox/background publisher hoặc thiết kế response eventual.

### 8.5. RocketMQ producer ACK và consumer ACK

RocketMQ 5.x normal message lifecycle: **Initialized → Ready → Inflight → Acked → Deleted**. “Acked” trong danh sách lifecycle này thường nói tới **consumer result**, không phải ACK của producer. Cần phân biệt:

- **Producer `SendReceipt`**: broker chấp nhận gửi theo product contract.
- **Ready**: message có thể được consumer nhìn thấy.
- **Inflight**: consumer đang xử lý; timeout/failed consumption có thể retry.
- **Consumer ACK**: consumer báo đã xử lý; broker ghi nhận progress, nhưng **message chưa bị xóa ngay**.
- **Retention cleanup**: xóa theo thời gian lưu, không phải ngay khi consumer ACK.

Với **Simple Consumer** của RocketMQ 5.x, consumer chỉ gọi `ack(message)` **sau khi transaction nghiệp vụ thành công**. Nếu ACK mất sau khi DB commit, message có thể redeliver; phải idempotent.

## 9. RocketMQ 5.x: durability, retention, Multi-Zone và DR

### 9.1. Broker persistence không đồng nghĩa lưu vô hạn

Tài liệu RocketMQ 5.x **Messages** (10/2026) mô tả messages được lưu bền vào file/storage của broker theo cơ chế mặc định, message content immutable. Tài liệu **Message storage and cleanup** nêu:

- Messages được giữ **theo thời gian retention** được cấu hình; **consumed hay chưa** đều có thể bị xóa khi hết thời gian.
- ApsaraMQ for RocketMQ dùng cloud-native storage, tài liệu 5.x cam kết giữ đủ configured retention, thay vì xóa sớm do thiếu local disk như một số open-source deployments.
- Mặc định/maximum retention phụ thuộc **instance edition/SKU**, có product spec mô tả **mặc định 3 ngày, tối đa 30 ngày** cho các loại 5.x; không suy ra mọi SKU có cùng chính sách.
- Retention bắt đầu từ timestamp lưu theo broker (chi tiết cho scheduled/transactional khác); không tính bằng `Date.now()` từ laptop rồi bảo đảm consumer sẽ đọc đủ.
- Nếu consumer backlog vượt retention window, event có thể **không còn để replay** dù producer từng nhận ACK.

**Cần tính retention từ worst-case outage + thời gian sửa sự cố + backlog drain + audit/replay budget**, không chỉ vì 3 ngày là default.

### 9.2. Multi-AZ service HA khác multi-AZ data replication

Theo tài liệu **RocketMQ 5.x Instance disaster recovery / Instance specifications** (2026):

- Phần lớn instance không phải legacy single-node có **multi-AZ service availability** mặc định.
- **Multi-AZ data durability/replication mode** phụ thuộc edition/instance series: Standard/Professional có thể dùng **asynchronous cross-AZ replication**, còn một số **Dedicated Serverless/Platinum** hỗ trợ **synchronous cross-AZ** theo product matrix.
- Một endpoint failover sang healthy AZ **không tự chứng minh mọi message cuối đã đến AZ đích** khi data replication là asynchronous.
- Message storage thường có **three-replica data model** theo SKU, nhưng phải phân biệt **3 copies trong storage layer** với **zero-RPO khi cả AZ/Region lỗi**.
- Nếu business yêu cầu RPO=0 cho một AZ failure, cần kiểm product edition và cross-AZ **sync** capability/contract, không chỉ chọn “HA”.

### 9.3. Cross-Region DR không nằm trong producer SendReceipt

**Global Message Replication / Global Replicator** của RocketMQ 5.x hỗ trợ đồng bộ messages và consumer progress giữa instances theo product scope. Nhưng cross-region replication thường **asynchronous**:

~~~mermaid
flowchart LR
  P["Producer ở Region A"] --> A["RocketMQ instance A"]
  A -->|"SendReceipt: ACK A"| CLIENT["Producer sees success"]
  A -.->|"Global Replicator async"| B["RocketMQ instance B"]
  B --> CB["Consumers standby Region B"]
  F["Region A outage before sync"] -.->|"RPO gap possible"| B
  AUDIT["Reconciliation/outbox ledger"] --> B
~~~

**ACK A không phải ACK B.** Khi Region A gặp sự cố trước khi event được replicate, Region B có thể thiếu một phần events. Sau failover cần:

1. Xác định sync checkpoint và messages chưa nhận ở B.
2. Replay từ nguồn sự thật bền vững (outbox/RDS ledger) khi có thể.
3. Dedupe message trùng do retry/failover.
4. Đồng bộ consumer progress với cảnh báo rằng progress có thể trễ.
5. Kiểm side effects trước khi mở user traffic chính thức.
6. Lập quy trình failback và kiểm tra tính đúng sau phục hồi.

**Không hứa zero data loss cross-Region** chỉ vì đã bật Global Replicator. RPO/RTO phải được diễn tập và đo theo hoạt động business.

### 9.4. RocketMQ transactional messages và outbox là hai cơ chế khác nhau

RocketMQ 5.x **transactional message** dùng **half message** được lưu nhưng chưa visible, tiếp đến chạy local transaction, rồi commit/rollback state của message. Transaction checker có thể dùng **business key/DB state** để quyết định khi callback không rõ. Đây là cơ chế hỗ trợ eventual consistency, **không phải một giao dịch XA tự động trải dài qua mọi side effect**.

- Topic phải có `MessageType=Transaction`; normal topic không nhận transactional message tương ứng.
- Producer cần transaction checker và thiết kế idempotent.
- Half message ACK **chỉ chứng minh broker nhận half message**, chưa phải event đã committed for consumption.
- Transaction checker phải đọc **trạng thái giao dịch thật** từ RDS; tránh trả commit dựa trên memory cục bộ.
- Tài liệu RocketMQ có transaction timeout/check interval và eventual rollback policy; phải xem phiên bản/edition thực.

**Transactional outbox** phù hợp cả Kafka và RocketMQ khi ứng dụng đã có RDS transaction. RocketMQ transactional messages có thể là lựa chọn khác nếu team sẵn sàng quản lý checker và semantics; không dùng cả hai thiếu chủ đích làm hệ thống phức tạp không cần thiết.

### 9.5. SMQ/MNS so với Kafka/RocketMQ

**Simple Message Queue (SMQ, trước đây MNS)** dùng API `SendMessage` vào queue:

- Request thành công trả `MessageId`, `MessageBodyMD5`, có `ReceiptHandle` trong trường hợp delayed message theo response.
- `MessageBody` cần Base64 encode theo REST API chuẩn; SDK có thể xử lý serialization.
- `MessageId` là bằng chứng service nhận request ở tầng SMQ; **không có Kafka `acks=0/1/all`**.
- `MessageBodyMD5` có thể hỗ trợ kiểm tra content integrity tại API, **không phải bằng chứng chống sửa toàn bộ business event lifecycle**.
- Consumer có receive/visibility timeout/delete semantics riêng; sau producer success chưa có business completion.
- Timeouts/network loss vẫn có thể tạo unknown outcome; dùng event ID, dedupe/retry.

SMQ thích hợp hàng đợi tác vụ đơn giản, RocketMQ phù hợp event/messaging với loại message và group semantics, Kafka phù hợp append-log/streaming partitions. **Chọn theo nhu cầu và SLO**, không gán tham số ACK Kafka cho cả ba.

## 10. RDS transactional outbox: chống mất sự kiện giữa commit và gửi

### 10.1. Vấn đề dual-write

Ứng dụng cần hai hành động:

1. `COMMIT order/payments` vào RDS.
2. `SEND PaymentSucceeded` vào Kafka/RocketMQ.

Hai hành động này **không nằm trong cùng một ACID transaction** chỉ vì được viết trong cùng service method. Những thứ tự phổ biến đều có rủi ro:

| Thứ tự | Cửa sổ lỗi | Hậu quả |
| --- | --- | --- |
| **DB commit → send** | JVM crash ngay sau commit | Order tồn tại nhưng event chưa phát |
| **Send → DB commit** | DB commit thất bại | Event đến downstream dù order không tồn tại |
| **Send async → HTTP 200** | Process crash khi event còn ở buffer | Client tin rằng workflow đã được bắt đầu nhưng broker chưa nhận |
| **Send sync rồi commit** | Broker ACK thành công, DB rollback | Consumer nhận event cho giao dịch không có thật |
| **DB commit + event intent cùng transaction** | Chỉ còn lỗi send sau commit | Outbox giữ event pending để retry; có thể duplicate nhưng không mất ý định |

**Transactional outbox** dùng transaction trong **một RDS database** để ghi đồng thời **business row + pending event row**. Sau commit, một dispatcher độc lập publish và mark done khi có broker ACK; lỗi/restart không đánh mất ý định cần phát.

### 10.2. Sơ đồ outbox

~~~mermaid
sequenceDiagram
  participant C as Learner API
  participant B as Spring Boot business service
  participant R as RDS MySQL
  participant P as Outbox dispatcher
  participant MQ as Kafka / RocketMQ
  participant U as Idempotent consumer
  C->>B: POST payment/order
  B->>R: BEGIN transaction
  B->>R: INSERT/UPDATE order + INSERT outbox event
  B->>R: COMMIT both atomically
  R-->>B: Commit OK
  B-->>C: 202 Accepted / business status
  P->>R: Claim pending events (bounded batch)
  P->>MQ: Send with stable event_id/business key
  MQ-->>P: Producer ACK
  P->>R: Mark event published
  Note over P,R: Crash before mark => retry may duplicate
  MQ->>U: Deliver (possibly more than once)
  U->>R: INSERT processed_event + business effect in one TX
  R-->>U: Commit OK
  U-->>MQ: Consumer ACK / commit offset
~~~

### 10.3. Schema outbox tham chiếu MySQL 8.0

~~~sql
-- Chỉ dùng trong RDS lab đã được phê duyệt.
CREATE TABLE orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  learner_id VARCHAR(64) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  payment_status VARCHAR(16) NOT NULL,
  version_no BIGINT NOT NULL DEFAULT 1,
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
  event_id VARCHAR(100) NOT NULL PRIMARY KEY,
  aggregate_type VARCHAR(40) NOT NULL,
  aggregate_id VARCHAR(64) NOT NULL,
  event_type VARCHAR(80) NOT NULL,
  event_version INT NOT NULL,
  payload_json JSON NOT NULL,
  state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
  attempt_count INT NOT NULL DEFAULT 0,
  last_error_code VARCHAR(80) NULL,
  next_attempt_at TIMESTAMP(6) NULL,
  claimed_until TIMESTAMP(6) NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  published_at TIMESTAMP(6) NULL,
  INDEX idx_outbox_dispatch (state, next_attempt_at, created_at)
) ENGINE=InnoDB;
~~~

**`event_id` phải được tạo ổn định** khi business transaction tạo event; nếu retry API business request, có business idempotency key để **không tạo order/payment/event mới** cùng ý nghĩa. `state` và `attempt_count` phục vụ vận hành; nên có constraint hoặc code validation cho trạng thái hợp lệ. `claimed_until` là gợi ý lease để worker khác recover khi dispatcher chết, không phải locking protocol hoàn chỉnh.

### 10.4. Insert business row và event trong một transaction

~~~sql
-- Một transaction trên CÙNG MySQL instance/schema.
START TRANSACTION;

INSERT INTO orders (
  order_id, learner_id, course_id, payment_status, version_no
) VALUES (
  'order-lab-1001', 'learner-lab-7', 'course-java', 'PAID', 1
);

INSERT INTO event_outbox (
  event_id, aggregate_type, aggregate_id, event_type,
  event_version, payload_json, state
) VALUES (
  'order-lab-1001/payment-succeeded/v1',
  'Order', 'order-lab-1001', 'PaymentSucceeded', 1,
  JSON_OBJECT(
    'event_id', 'order-lab-1001/payment-succeeded/v1',
    'order_id', 'order-lab-1001',
    'course_id', 'course-java',
    'order_version', 1
  ),
  'PENDING'
);

COMMIT;
~~~

Nếu transaction rollback, **cả hai INSERT rollback**. Nếu commit thành công, event intent tồn tại trên RDS dù messaging tạm unavailable. Event payload nên là **fact** về trạng thái đã commit, không ghi dữ liệu chưa xác thực hoặc PII không cần thiết.

### 10.5. Dispatcher state machine

~~~mermaid
flowchart TD
  P["PENDING: outbox đã commit"] --> CLAIM["Claim với lease/worker ID"]
  CLAIM --> SEND["SENDING to broker"]
  SEND --> R{"Producer result"}
  R -->|"ACK"| M["Mark SENT / published_at"]
  R -->|"Timeout or network unknown"| RET["Keep retryable + bounded backoff"]
  R -->|"Permanent config/schema/auth failure"| DLQ["Alert, quarantine, manual repair"]
  RET --> CLAIM
  M --> DONE["Retain audit then prune/archive by policy"]
  DLQ --> FIX["Fix root cause, operator-approved replay"]
  FIX --> CLAIM
~~~

**State machine là mô hình**, không phải implement đầy đủ. Triển khai thực phải bảo đảm:

- Worker claim rows **atomically** (DB row locks/lease/CAS) để nhiều dispatcher không cùng gửi quá mức.
- Với MySQL 8, có thể dùng `SELECT ... FOR UPDATE SKIP LOCKED` trong transaction ngắn rồi cập nhật lease; tránh giữ DB transaction mở suốt thời gian network send.
- **Không đánh dấu SENT trước broker ACK.**
- Nếu broker ACK nhưng crash trước `UPDATE outbox SET state='SENT'`, event sẽ được phát lại: consumer phải idempotent.
- Nếu `UPDATE state='SENT'` thất bại, **không xóa event** và không hứa đã exactly-once.
- Không xóa pending events khi hết `N` retries; chuyển sang **quarantine/error state + operator alert** cho critical events.
- Có **checkpoint/reconciliation** theo order/transaction để phát hiện outbox row tồn nhưng chưa phát quá lâu.
- Không lưu unbounded payload PII trong outbox; dùng ID và tối thiểu metadata, có retention sau sent.

### 10.6. Outbox không phải message queue thay thế vĩnh viễn

Outbox là **bộ đệm bền vững và log ý định nghiệp vụ**, không dùng làm queue vô hạn:

- Cleanup những events `SENT` sau audit retention và đáp ứng compliance.
- Index theo `state/next_attempt_at/created_at`, tránh quét bảng lớn mỗi giây.
- Giám sát pending count/age, send lag, attempts, permanent failures.
- Scale dispatcher theo capacity, **không tạo retry storm khi MQ outage**.
- Cần kiểm tra order/version nếu nhiều events cùng aggregate và strict ordering quan trọng.
- Khi RDS failover, dispatcher reconnect và resume lease, event ID giữ nguyên.

## 11. Consumer idempotency: chống side effects trùng

### 11.1. Producer ACK mạnh vẫn có thể sinh duplicate downstream

Với at-least-once delivery, một consumer có thể:

1. Đọc `PaymentSucceeded(order-1001)`.
2. Commit ghi danh `enrollment` vào RDS.
3. Crash trước consumer ACK/commit offset.
4. Broker redeliver same business event.
5. Nếu consumer đơn giản `INSERT enrollment` mà không kiểm key, có thể tạo **đăng ký trùng** hoặc gửi email hai lần.

**Producer `acks=all`/`SendReceipt` không khắc phục lỗi ở phía consumer**.

### 11.2. Inbox/processed-events table

~~~sql
-- Trong database của downstream consumer, không nhất thiết cùng DB của producer.
CREATE TABLE processed_events (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(100) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE learner_enrollments (
  learner_id VARCHAR(64) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  source_order_id VARCHAR(64) NOT NULL,
  granted_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (learner_id, course_id),
  UNIQUE KEY uq_enrollment_source_order (source_order_id)
) ENGINE=InnoDB;
~~~

Chỉ cần message key ổn định **trên phạm vi business**, không phụ thuộc vào Kafka offset/RocketMQ MessageId, vì retries/application republish có thể tạo nhiều broker message IDs cho cùng event.

### 11.3. Một consumer transaction idempotent

~~~sql
-- Worker lấy event_id và nội dung đã validate từ broker.
START TRANSACTION;

-- Chèn marker; duplicate trả affected rows = 0 ở MySQL.
INSERT IGNORE INTO processed_events (consumer_name, event_id)
VALUES ('grant-course-consumer', 'order-lab-1001/payment-succeeded/v1');

-- APPLICATION phải kiểm affectedRows:
-- Nếu = 0: event đã xử lý, COMMIT và ACK.
-- Nếu = 1: tiếp tục grant dưới đây; nếu lỗi, ROLLBACK cả marker.

INSERT INTO learner_enrollments (
  learner_id, course_id, source_order_id
) VALUES ('learner-lab-7', 'course-java', 'order-lab-1001');

COMMIT;
-- Chỉ sau COMMIT thành công mới gửi consumer ACK / commit offset.
~~~

**Cảnh báo thực thi:** đoạn SQL trên có **nhánh điều kiện ở application** (affectedRows). **Không chạy tất cả statements bất kể affectedRows**, vì khi duplicate event, `INSERT enrollment` có thể bị lỗi unique. Nếu business cho phép đổi quyền/thu hồi quyền, phải dùng state/version guard thay vì cứ bỏ mọi event có order ID cũ.

Một transaction đảm bảo **marker + business DB effect** cùng commit/rollback; nếu SQL fail, rollback rồi **không consumer ACK** để broker retry. Với email/OSS/payment API ngoài DB, không thể atomic cùng RDS transaction; dùng **outbox tiếp theo** hoặc idempotency key của external service.

### 11.4. Spring Boot giao diện handler tham chiếu

~~~java
// PSEUDOCODE: Repository và Event là abstraction của ứng dụng.
// @Transactional chỉ hoạt động qua Spring proxy và DB datasource tương ứng.
@Service
public class GrantCourseHandler {
    private final ProcessedEventRepository processed;
    private final EnrollmentRepository enrollments;

    public GrantCourseHandler(
        ProcessedEventRepository processed,
        EnrollmentRepository enrollments
    ) {
        this.processed = processed;
        this.enrollments = enrollments;
    }

    @Transactional
    public void apply(PaymentSucceeded event) {
        // SQL INSERT IGNORE; return 1 nếu chưa xử lý, 0 nếu đã có.
        int inserted = processed.insertIfAbsent(
            "grant-course-consumer", event.eventId()
        );

        if (inserted == 0) {
            return; // Idempotent duplicate; no new side effect.
        }

        enrollments.grantOnce(
            event.learnerId(), event.courseId(), event.orderId()
        );
        // TX commit xảy ra khi method @Transactional kết thúc thành công.
    }
}

// Adapter consumer Kafka/RocketMQ phải gọi:
// handler.apply(event) rồi mới commit offset / ack message.
// Nếu apply ném exception: KHÔNG ACK, để retry/DLQ theo policy.
~~~

Không có class `ProcessedEventRepository`, `PaymentSucceeded` hay `EnrollmentRepository` sẵn trong SDK; đây là skeleton để diễn giải transaction boundary. **Không bao hết exceptions rồi ACK**; chỉ ACK khi đã chắc chắn event duplicate là cùng semantics hoặc transaction business commit thành công.

### 11.5. Exactly-once trong business được xây bằng invariant

“Không cấp khóa học hai lần” có thể đạt bằng **unique(learner_id, course_id)**, processed-event PK và transaction, ngay cả khi broker giao message 2–3 lần. Nhưng điều này **không** có nghĩa Kafka/RocketMQ đã giao exactly-once physically; nó là **effectively-once business effect** trên phạm vi action được khóa duy nhất.

Mức cần thiết tùy side effect:

| Side effect | Idempotency anchor |
| --- | --- |
| Tạo enrollment | Unique `learner_id+course_id` hoặc business enrollment ID |
| Thu tiền | Provider idempotency key `payment_attempt_id`, ledger uniqueness |
| Gửi email | Notification outbox ID và dedupe theo channel/campaign |
| Upload OSS object | Stable object key + preconditions/version/ETag check |
| Tăng counters | Event ID ledger hoặc state transition version guard |
| Thay đổi trạng thái đơn | `order_id+version`, chỉ nhận version mới hơn |
| Tạo invoice | `order_id+invoice_type` unique, audit/fiscal rules |

Không dùng chỉ `SETNX key TTL 5 phút` trên cache khi business cần dedupe suốt nhiều tháng: duplicate sau TTL vẫn có thể tái thực thi. DB unique constraints hoặc durable dedupe ledger phù hợp dữ liệu nhạy cảm.

## 12. Failure matrix: điều gì có thể xảy ra sau mỗi ACK?

### 12.1. Các trường hợp producer-side

| Failure window | Producer quan sát | Broker reality | Cách xử lý |
| --- | --- | --- | --- |
| Crash trước `send` | Không có ACK | Chưa gửi | Outbox pending, restart dispatcher |
| Crash sau enqueue trước network send | Không có ACK | Có thể chưa nhận | Retry outbox, giữ event ID |
| Network drop trước broker receive | Timeout/exception | Không có record | Retry với backoff |
| Network drop sau broker persist | Timeout/exception | **Có record** | Unknown; retry có thể duplicate, consumer dedupe |
| `acks=1` ACK, leader chết trước follower copy | Success ở client | Có thể mất record | Dùng durability policy mạnh hơn nếu business cần |
| `acks=all` ACK, broker failover | Success theo ISR/storage condition | Tùy fault model; thường survive replica failure | Kiểm tra replica health và min ISR, DR |
| ISR dưới min requirement | Error/retry | Không được chấp nhận theo policy | Alert/retry, không giảm min ISR mù quáng |
| Queue quota/throttling | Retryable error hoặc timeout | Có thể chưa lưu | Bounded retries, scale/quota, outbox |
| Auth/topic invalid | Permanent failure | Không nhận message | Dừng retry vòng lặp, sửa config/permission |
| Broker ACK rồi dispatcher crash trước outbox SENT | ACK trong callback bị mất theo process | Record đã tồn tại | Re-send same event_id, idempotent consumer |
| App reports success before async callback | HTTP 200 | Chưa biết broker state | Fix API contract, outbox/202 |
| Lost Region trước DR replicate | Có ACK từ Region nguồn | Region đích có thể thiếu record | DR reconciliation/replay |
| Message quá hạn retention trước consumption | Send ACK trước đây | Event đã bị cleanup | Chọn retention/monitor backlog/replay |

### 12.2. Các trường hợp consumer-side

| Failure window | Consumer ACK | Business effect | Kết quả/biện pháp |
| --- | --- | --- | --- |
| Crash trước xử lý | Chưa ACK | Chưa | Broker retry |
| DB commit thành công, ACK bị mất | Broker chưa biết | Đã | Redelivery, cần processed-event dedupe |
| ACK/offset commit **trước** DB commit | Đã ACK | Chưa | Có thể mất side effect; **không nên làm** |
| Handler ném exception | Chưa ACK | Rollback | Retry với giới hạn/DLQ |
| External email gửi xong nhưng DB marker chưa commit | Chưa ACK | Email đã gửi | Có thể gửi lặp; outbound idempotency |
| Duplicate event đến sau 1 giờ | Đã/đang ACK | Từng xử lý | Durable business key chống duplicate |
| Message bị retry quá số lần | DLQ/expiry tùy product | Chưa | Alert + manual replay sau sửa nguyên nhân |
| Consumer chậm quá retention | Không kịp đọc | Chưa | Retention/window/RTO sai; rebuild từ source |

### 12.3. Vì sao không dùng broker console “message count tăng” làm bằng chứng E2E?

Kafka topic message-count/partition-offset tăng xác nhận **broker đã nhận traffic**, nhưng không chứng minh:

- Event ID ứng với transaction đã được tạo đúng.
- Tất cả messages được producer nhận ACK.
- Có duplicate/đổi thứ tự hay không.
- Consumer nào đã xử lý, ghi DB và side effects thành công.
- Message có nằm ở Region DR khi disaster xảy ra.
- Event có hết retention trước khi consumer catch up không.

RocketMQ message trace với `Sent/Failed` và MessageId hữu ích điều tra một send, nhưng **business completion** vẫn cần giao dịch/consumer result/ledger và reconciliation.

## 13. Thiết kế reliability theo mức độ quan trọng của sự kiện

| Loại event | Độ quan trọng | Cấu hình và chiến lược gợi ý |
| --- | --- | --- |
| Clickstream/metrics tần suất cao | Chấp nhận một phần loss | Có thể chọn Kafka `acks=0/1` hoặc one-way nếu loss được chấp thuận, đo loss rate |
| Email marketing | Có thể retry, duplicate email không mong muốn | Broker ACK, stable event ID, notification outbox và dedupe theo campaign |
| Video transcoding task | Task có thể chạy lâu; cần retry | Broker ACK, visibility/consumer ACK sau ghi kết quả, idempotent object key |
| Course enrollment | Phải gắn với paid order | RDS outbox + ACK mạnh + unique enrollment key |
| PaymentSucceeded | Không được phát sai hoặc mất ý định gửi | Payment ledger authoritative, RDS outbox, ID ổn định, consumer idempotent, đối soát |
| Inventory/seat reservation | Có thể contention/ordering | Aggregate version, partition/message group theo key, stale event guard |
| Critical audit evidence | Cần retention độc lập MQ | RDS/OSS immutable archive và compliance retention, MQ chỉ vận chuyển |
| Cross-Region active/standby | RPO/RTO theo sự cố Region | Global Replicator nếu hỗ trợ + outbox/reconciliation, không hứa zero-RPO khi async |

**Khuyến nghị ưu tiên theo kiến trúc:** với payment/enrollment, đừng chỉ tranh luận `acks=all` hay `SendReceipt`. Hãy chứng minh **DB transaction atomic với outbox, retry idempotent, quorum/storage phù hợp, consumer commit đúng thứ tự và khả năng replay sau sự cố**.

### 13.1. RPO/RTO và mức durability được công bố

- **RPO**: lượng thay đổi business tối đa chấp nhận mất trong fault scenario.
- **RTO**: thời gian tối đa cần khôi phục khả năng xử lý.
- **Availability SLA của messaging instance** không phải business RPO/RTO.
- **Durability SLA của storage** là chỉ tiêu trong phạm vi sản phẩm/edition, không thay cho kiểm nghiệm đường mạng và RDS/outbox.
- **Retention duration** quyết định thời gian có thể tiêu thụ lại; không phải RPO của source business data.

Nếu mục tiêu RPO=0 khi **một AZ lỗi**, phải xác nhận cross-AZ data synchronization theo đúng RocketMQ edition/SKU hoặc Kafka storage replication, chứ không chỉ service HA. Nếu mục tiêu chịu **toàn Region mất**, cần DR architecture và đối soát cụ thể.

### 13.2. Lập SLO end-to-end, không chỉ broker latency

Ví dụ giả định cho hệ thống học tập:

| SLO/KPI | Mục tiêu lab minh họa | Đo ở đâu |
| --- | --- | --- |
| Producer ACK rate | 99.9% successful sends trong healthy window | Client metrics + broker logs |
| Producer ACK p95 | Dưới 100 ms khi tải đại diện | SDK timers |
| Unknown send outcome | Dưới ngưỡng alert 0.1% | Timeout/network exceptions |
| Outbox oldest pending age | Dưới 30 s bình thường | SQL/CloudMonitor/SLS |
| Consumer end-to-end lag | Dưới 10 s | Event created_at và effect commit_at |
| Unprocessed critical events | 0 quá 5 phút | Outbox + processed-event reconciliation |
| Duplicate business effects | **0** | Unique constraints + audit |
| Consumer DLQ critical count | 0 unresolved | MQ metrics + runbook |
| Cross-Region lag | Theo RPO đã công bố | Replicator/checkpoint metrics |
| Retention headroom | Lớn hơn worst-case outage + catch-up | Topic/instance config + backlog |

**Mọi số 100 ms/30 s/10 s/0.1% là ví dụ học tập**, không phải SLA chuẩn của Alibaba Cloud. Các SLO phải phản ánh workload và business (thanh toán khác clickstream). Chính việc “unknown outcome được đo và giải quyết” quan trọng hơn chỉ số send success được hiển thị.

## 14. Quan sát producer ACK và hệ thống lưu bền trên Alibaba Cloud

### 14.1. Metrics cần gom từ nhiều tầng

| Tầng | Chỉ số | Điều cần suy ra |
| --- | --- | --- |
| **Producer SDK** | `send_total`, `send_ack_success_total`, `send_error_total`, `send_timeout_total` | Tỉ lệ kết quả send đã xác định |
| **Producer latency** | enqueue/buffer wait, request latency, ACK p50/p95/p99 | Network/broker bị chậm, batch có quá dài? |
| **Retries** | retry rate, backoff time, exhausted retries | Broker throttling hoặc network instability |
| **Producer buffer** | buffer available bytes, blocked send calls, in-flight count | API có nguy cơ bị block/OOM? |
| **Kafka topic** | message count/partition offsets, inbound/outbound traffic, ISR/under-replicated partitions khi hỗ trợ | Broker nhận dữ liệu, khả năng HA/replication |
| **RocketMQ instance** | send TPS, failed sends, throttling, queue backlog, message trace | Service nhận/send, quota capacity |
| **Outbox** | pending count, oldest age, attempts histogram, stuck claimed rows | Ý định gửi nào bị kẹt chưa ACK? |
| **Consumer** | lag, retry/DLQ count, commit failures | Consumer có theo kịp retention? |
| **Business** | ungranted paid orders, duplicate enrollment, payment reconciliation | E2E đã hoàn tất chưa? |
| **Cross-Region DR** | replication lag, checkpoint, failed sync tasks | Standby có theo kịp không? |
| **Security** | auth failures, ACL changes, abnormal network activity | Publish bị từ chối hay có truy cập trái phép? |
| **Cost** | messages/TPS, throughput, partitions, storage, DR traffic, logs | Durability choice có ảnh hưởng chi phí thế nào? |

**Quy tắc:** metric `producer_success_total` được cập nhật **chỉ sau callback/`Future.get`/`SendReceipt` thành công** theo policy, không sau `send()`. Với `acks=0`, tách hẳn metric “queued locally” khỏi “broker acknowledged”, vì không có ACK thực để đếm.

### 14.2. Một event ID xuyên suốt logs/traces

Gắn các trường nhất quán:

~~~json
{
  "event_id": "order-lab-1001/payment-succeeded/v1",
  "aggregate_id": "order-lab-1001",
  "event_type": "PaymentSucceeded",
  "event_version": 1,
  "trace_id": "trace-lab-8e1",
  "producer_attempt": 2,
  "broker_product": "ApsaraMQ-for-Kafka",
  "broker_message_id_or_offset": "recorded-on-ack-only",
  "send_outcome": "ACKED",
  "business_state": "PENDING_CONSUMER"
}
~~~

**Không log raw payment data, bearer token, SASL password, AccessKey hoặc toàn bộ PII.** Với Kafka, `topic/partition/offset` là broker position; với RocketMQ, `MessageId` là trace identifier. **`event_id` do ứng dụng tạo mới là business dedupe anchor**.

### 14.3. CloudMonitor, SLS và message traces

- **ApsaraMQ for Kafka Console → topic/partition status/CloudMonitor** có thể hiển thị messages và traffic. Dùng kết hợp client callback và consumer lag để chẩn đoán.
- **ApsaraMQ for RocketMQ → Message Trace** ghi thời điểm producer send, broker stored arrival, Sent/Failed result, Message ID/key, consumer attempts theo tính năng/billing.
- **CloudMonitor alarms** cho TPS/errors/backlog và instance thresholds; kiểm khả năng alarm/subscription của Region/edition, không mặc định mọi metric tự gửi thông báo.
- **Simple Log Service (SLS)** hoặc APM giúp nối trace từ API → RDS/outbox → MQ → consumer → RDS effect. Bật log retention và data masking theo policy, cân nhắc phí ingest/search/retention.
- **ActionTrail/RAM/ACL audit** cho control-plane thay đổi topic, quyền, instance/endpoint. Data-plane auth và network permissions cần audit riêng theo sản phẩm.

### 14.4. Message trace giúp điều tra gì, và điều gì chưa chắc?

Với RocketMQ, nếu producer timeout nhưng Console có thể tìm theo `business message key`:

1. Tìm theo instance/topic và khoảng thời gian đủ rộng.
2. Tra những message IDs có cùng business key.
3. Kiểm send result và arrival time, phân biệt message đã nhận hay không.
4. Kiểm consumer trace và processing result (nếu trace/feature khả dụng).
5. Đối chiếu RDS processed-events/business ledger trước khi replay.
6. Ghi kết luận `ACKED/UNKNOWN/RECONCILED` theo **business event**, không theo một network attempt.

Không phải message trace là nguồn sự thật vĩnh viễn; retention/feature/edition và sampling có thể giới hạn. **Không thấy trace không được suy ra chắc chắn “broker chưa nhận”** khi telemetry có độ trễ hoặc dữ liệu đã hết retention.

## 15. Performance và chi phí của durability

### 15.1. Đánh đổi latency/throughput

~~~mermaid
flowchart LR
  IN["1000 events/s"] --> CHOOSE{"ACK + durability policy"}
  CHOOSE -->|"No broker ACK"| FAST["Low wait; loss risk"]
  CHOOSE -->|"Leader ACK"| MID["Lower latency; leader failure window"]
  CHOOSE -->|"Replicated ACK"| SAFE["Higher confidence; more coordination"]
  FAST --> TOTAL["E2E delivery contract"]
  MID --> TOTAL
  SAFE --> TOTAL
  TOTAL --> AP["Outbox + idempotent consumer + recovery plan"]
~~~

Với Kafka `acks=all` trên native ISR, p95 có thể tăng khi replica chậm hoặc leader election; với `acks=1`, producer sớm hơn nhưng data-loss window lớn hơn. Với RocketMQ edition dùng **synchronous cross-AZ replication**, độ trễ/chi phí có thể khác asynchronous mode. Tối ưu phải đo **end-to-end event lag**, không chỉ `send` latency.

Các công cụ tuning:

- **Batching:** tăng `batch.size` và `linger.ms` để giảm network/CPU per event, nhưng tăng enqueue wait cho traffic thấp.
- **Compression:** giảm throughput bytes và storage/network, đổi lại CPU encode/decode.
- **Producer concurrency:** dùng producer thread-safe, hạn chế số clients/connections; tránh tạo producer mỗi event.
- **Retry policy:** retry có delay, jitter, bounded budget; tránh nhân đôi traffic trong lúc broker lỗi.
- **Partition/queue count:** đủ scale nhưng không quá nhiều làm tăng overhead, cost và thay ordering.
- **Quota/throttling:** nếu broker từ chối vì vượt TPS/bandwidth, tune capacity hoặc circuit-break producer chứ không tăng retries vô hạn.

### 15.2. Mô hình chi phí tổng thể

\[
C_{\text{monthly}}\approx
C_{\text{MQ instance}}+
C_{\text{network/throughput}}+
C_{\text{storage/retention/replicas}}+
C_{\text{outbox RDS}}+
C_{\text{DR replication}}+
C_{\text{monitoring/logs}}+
C_{\text{operations}}.
\]

Đây là **mô hình hoạch định**, không phải công thức billing chính thức mọi SKU. Mỗi sản phẩm/edition/Region có cách tính riêng (resource reservations, message TPS, throughput, storage, traffic, v.v.); xem **Pricing/Billing** tại thời điểm mua.

Ví dụ giả định tải **500 events/giây**, payload **2 KiB**:

\[
500\times 2\ \mathrm{KiB/s}=1000\ \mathrm{KiB/s}\approx 0.977\ \mathrm{MiB/s}
\]

Lượng payload logic trong 24 giờ khoảng:

\[
1000\ \mathrm{KiB/s}\times 86400 / (1024^2)
\approx 82.4\ \mathrm{GiB/day}.
\]

**Đây không phải billable storage chính xác**: chưa tính serialization headers, compression, broker indexes, replication copies, log cleanup, overhead, traffic chiều đọc, các loại message/SKU. Nếu cần giữ 3 ngày với 1 replica hay 3 copies, capacity/billing tăng theo storage implementation và chính sách của Alibaba Cloud. **Không đơn giản nhân ba đơn giá nếu SKU đã bao gồm replicas**.

### 15.3. Bài học retention và backlog

Giả sử consumer offline 5 ngày, còn queue/topic retention 3 ngày: **đã ACK từ producer không giúp đọc lại message hết hạn**. Nâng `acks=all` không giải quyết việc tồn đọng lâu hơn retention. Cần:

1. Dự trù retention lớn hơn **worst-case outage + thời gian recover/drain**.
2. Bật alert backlog **theo tuổi message cũ nhất**, không chỉ count.
3. Khi có outage kéo dài, ưu tiên nâng capacity consumer, không bỏ qua idempotency.
4. Lưu source-of-truth/outbox/OSS archive nếu cần replay vượt retention.
5. Đặt retention của outbox/audit đủ để reconciliation và DR.
6. Kiểm chi phí storage/replication khi kéo retention dài.

### 15.4. Khi nào không cần ACK mạnh?

Nếu loại message chỉ là **sample telemetry** và loss 0.1% đã được product owner chấp nhận, có thể chọn `acks=0` hoặc one-way mode theo product/SDK hỗ trợ để giảm latency/cost. Nhưng phải đo **actual loss** và không cho telemetry lẫn với events cần accounting. Với course enrollment/payment, loss event có tác động thực, nên **ưu tiên broker acknowledgment và durable source event intent**.

## 16. Lab A — Kafka producer ACK và unknown outcome

### 16.1. Prerequisites

- Có **ApsaraMQ for Kafka instance/topic dành riêng cho lab**, được phép tạo/xem traffic.
- Đọc storage engine topic: **cloud** hay **local**. Chỉ bật producer idempotence trên local storage có hỗ trợ.
- Có ECS/ACK lab trong **VPC phù hợp**; SASL_SSL/ACL/TLS theo endpoint/edition; không hardcode secrets.
- Có Kafka Java client tương thích (ví dụ Kafka client 3.x theo server matrix), JDK và quyền publish topic.
- Có một consumer lab đọc records và in **event_id + key + partition + offset** để đối chiếu.
- Đặt budget/quota, không tạo load lớn, không gây fault injection trên production.

Các giá trị cấu hình dùng **placeholder** và cần kiểm tra tài liệu **Client parameter configuration** cho phiên bản cụ thể. Không chạy trên topic thanh toán thật.

### 16.2. Bước 1 — Tạo event và producer

Dùng mã `KafkaAckLab` ở Mục 6.2. Thay `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_TOPIC` bằng môi trường lab, bổ sung authentication. Với cloud storage sửa `enable.idempotence=false` như Mục 6.3.

Ghi một bảng kết quả:

| Thử nghiệm | `acks` | `idempotence` | Kết quả đo |
| --- | --- | --- | --- |
| A | 0 | false | Callback/Future **không phải broker ACK** |
| B | 1 | false hoặc theo hỗ trợ | Leader ACK; latency thực |
| C | all | false trên cloud, true trên local khi hỗ trợ | ACK theo product storage/ISR; latency thực |

**Đo** ACK latency qua histogram 100–1.000 messages nhỏ với tốc độ được cho phép; không ghi sẵn kết quả giả định “all chậm hơn đúng 2 lần”. Có thể có batching/network noise và topology khác nhau. Khi thay `acks` cho test, tạo producer mới với cấu hình tương ứng; **không thay giữa một phiên production và so vô điều kiện**.

### 16.3. Bước 2 — Ghi lại broker metadata

Với `acks=1/all` và result thành công:

~~~text
event_id: order-lab-1001/payment-succeeded/v1
topic: <actual lab topic>
partition: <actual value from RecordMetadata>
offset: <actual value from RecordMetadata>
ack_latency_ms: <measured p50/p95>
producer_config: acks=<...>, idempotence=<...>, storage=<...>
~~~

**Không hardcode partition/offset mong đợi**: phụ thuộc key hashing, partition count và records khác trong topic.

### 16.4. Bước 3 — Mô phỏng unknown ACK mà không phá broker

Thay vì cố tình tắt broker production, dùng một **test-double/fake publisher** trong ứng dụng để tạo hai trường hợp:

~~~text
Test case A: broker mock "not stored" then throws TimeoutException
  Outbox state: PENDING -> retry
  Downstream eventually sees exactly one business effect.

Test case B: broker mock "stored event" then drops ACK and throws timeout
  Outbox state: PENDING -> retry
  Broker/mock sees duplicate event attempts
  Consumer processed_event table accepts one business effect.

Assertions:
  business event_id identical across attempts;
  no success recorded on timeout alone;
  outbox not silently deleted on exhausted retries;
  processed-event marker + side effect commit atomically.
~~~

**Cái cần kiểm ở lab là xử lý hậu quả đúng, không nhất thiết gây mất dữ liệu broker thật**. Nếu team có môi trường chaos/staging và được phê duyệt, có thể thử network timeout/leader failover trên resources lab, nhưng thao tác đó không thuộc STEP 4; không giả định sẽ tạo được loss theo một lần thử.

### 16.5. Bước 4 — Quan sát consumer offset và retention

- Tạo consumer group **lab** riêng, bắt đầu ở offset theo policy đã thống nhất.
- Dùng Console/CloudMonitor xem partition traffic/consumer lag, không suy từ message count tăng rằng consumer đã commit business.
- Ghi các event IDs đã đọc, đối chiếu bản sao và sequence theo key.
- Test consumer duplicate handler bằng fake duplicate input trên DB lab trước khi thử redelivery thật.
- Xem retention topic đủ lâu cho backfill/incident; không điều chỉnh retention topic dùng chung.

### 16.6. Bước 5 — Cleanup và chi phí

Đóng producers/consumers đúng lifecycle, xóa **chỉ các resources lab** nếu được duyệt; không xóa topic dùng chung hoặc reset offset của consumer group production. Kiểm tra paid Kafka instance, partitions/storage, CloudMonitor/SLS và network resources còn phát sinh phí. Lưu event IDs/metrics không nhạy cảm làm bằng chứng.

## 17. Lab B — RocketMQ 5.x SendReceipt và retries

### 17.1. Prerequisites

- ApsaraMQ for RocketMQ **5.x** instance lab, topic **MessageType=Normal**, endpoint/VPC/access đúng.
- Java SDK gRPC `rocketmq-client-java` phiên bản hỗ trợ, JDK và producer quyền publish.
- Có RocketMQ console access đủ xem **message trace**, không trao admin credentials cho code.
- Có consumer lab hoặc dùng trace tools để xác nhận message đã được chấp nhận theo điều kiện; **consumer ACK** thử độc lập.
- Không dùng message loại Transaction/Ordered/Scheduled vào topic Normal.

### 17.2. Bước 1 — Gửi sync và ghi `SendReceipt`

Dùng `RocketMq5AckLab` ở Mục 8.2. Mã ví dụ gửi `event_id=order-lab-1001/payment-succeeded/v1`, in MessageId khi có `SendReceipt`. **Expected semantics:** sync `send()` chỉ hoàn tất thành công khi SDK nhận kết quả broker; **không suy consumer đã hoàn tất**.

| Trường | Nơi lấy |
| --- | --- |
| Topic và instance ID | RocketMQ Console |
| Business event key | Code `setKeys` |
| MessageId | `SendReceipt.getMessageId()` |
| Producer send timestamp | Ứng dụng/trace |
| Broker arrival timestamp | Message trace nếu bật |
| Send result | `Sent/Failed` trong trace/SDK |
| Consumer processing | Consumer logs + business DB |
| Retry count | SDK metrics/traces khi hỗ trợ |

### 17.3. Bước 2 — Async ACK và process shutdown

- Gửi một message qua `sendAsync`, chờ future/callback trong lab để xác định success/failure.
- Dùng **shutdown hook** để không đóng producer khi còn sends đang pending.
- Thực nghiệm **mock timeout** như Lab A: callback timeout dù broker mock đã lưu.
- Không tạo producer mới trong mỗi retry loop; tái sử dụng client như SDK khuyến nghị.
- Với normal messages, SDK có transparent retries; đừng chồng thêm application retry vô hạn.

### 17.4. Bước 3 — So sánh producer và consumer acknowledgments

Một consumer Simple Consumer của RocketMQ có thể:

~~~text
receive(message)
BEGIN DB transaction
  insert processed_event(event_id) if absent
  perform business side effect idempotently
COMMIT
ack(message)

If DB fails: ROLLBACK and DO NOT ack(message)
If ack fails after DB commit: message can redeliver -> dedupe.
~~~

Dùng `AckMessage`/`ack` đúng với **5.x SimpleConsumer** nếu mode được chọn; PushConsumer trả processing result qua callback nên **khác API ACK**. Không gọi RocketMQ consumer ACK trong producer callback và không đánh dấu “E2E done” từ `SendReceipt`.

### 17.5. Bước 4 — Kiểm retention, Multi-Zone và DR theo edition

- Mở **Instance specifications** xác định retention mặc định/max, data replicas và **cross-AZ replication mode (sync/async)**.
- Đọc các metrics/trace và hiểu producer ACK của instance nguồn không phải cross-Region ACK.
- Nếu có Global Replicator lab, quan sát replication lag và kiểm logic duplicate/reconciliation. Không phá AZ/Region production để “chứng minh”.
- Ghi product edition/Region/instance type như một phần report, không gán một mô hình độ bền cho mọi RocketMQ SKU.

### 17.6. Bước 5 — Cleanup

Xóa **chỉ topic/group/instance lab** theo approval; kiểm tra retention/DR replication tasks, trace billing và CloudMonitor/SLS. Không dùng thông số lab để khẳng định production SLA hoặc zero-RPO. Lưu các thông tin phi nhạy cảm và run ID để đối chiếu.

## 18. Troubleshooting khi producer không nhận ACK hoặc message không còn

| Triệu chứng | Nguyên nhân khả dĩ | Bước chẩn đoán an toàn |
| --- | --- | --- |
| `send()` trả Future nhưng broker không có message | Buffer chưa flush, process crash, auth/network | Chờ callback/Future, outbox và client logs |
| Kafka `acks=0` “success” nhưng không có offset đúng | Không có broker ACK | Đổi policy nếu business cần xác nhận |
| `acks=1` rồi mất record khi leader fail | Chưa kịp replicate | Chọn `acks=all` với ISR/replica policy hợp lý |
| Kafka `acks=all` timeout | ISR/replica lag, leader election, network | Check ISR/under-replicated, client timeout |
| `NotEnoughReplicas` | ISR dưới `min.insync.replicas` | Kiểm replica health, không hạ min ISR tùy tiện |
| `NotEnoughReplicasAfterAppend` | Append rồi không đủ replica response | Outcome có thể cần reconciliation; retry idempotent |
| `TimeoutException` nhưng consumer thấy message | ACK response thất lạc hoặc callback trễ | Dedupe event_id, không kết luận send failed chắc chắn |
| Kafka `CORRUPT_MESSAGE` trên cloud storage | Bật idempotence unsupported | `enable.idempotence=false` theo engine/topic |
| Kafka `Cluster authorization failed` khi idempotence | Thiếu `IDEMPOTENT_WRITE` hoặc cloud storage | Local ACL permission/cloud compatibility |
| `SaslAuthenticationException` | Sai credentials/ACL/TLS/endpoint | Kiểm VPC/SASL_SSL/secret rotation |
| Kafka producer blocked ở `send` | `buffer.memory` full, metadata unavailable | `max.block.ms`, in-flight, throughput/throttle |
| Duplicate Kafka messages sau retry | Lost ACK, idempotence không có hoặc ngoài scope | Business key/outbox/inbox |
| Message key cùng order nhưng xử lý sai thứ tự | Multiple producers, retries, partition topology đổi | Order version guard, partition/SDK configuration |
| RocketMQ `ClientException` khi send | Topic type/ACL/quota/timeout/endpoint | Check 5.x topic type + SDK, send traces |
| RocketMQ normal topic nhận transactional send | Type mismatch | Tạo đúng MessageType, không sửa topic production tùy tiện |
| RocketMQ sync send làm API chậm | SDK retries và broker throttle | Timeout/retry budget, outbox async |
| RocketMQ async request không có callback | Process shutdown, future không được quan sát | Tracked futures, graceful shutdown |
| RocketMQ message trace báo Sent nhưng chưa có enrollment | Consumer lag/DB lỗi/idempotent handler | Kiểm consumer/retry/DLQ/business ledger |
| Consumer ACK thành công rồi DB fail | ACK quá sớm | Chuyển DB commit trước consumer ACK |
| Consumer DB commit nhưng ACK fail | Lost consumer ACK | Idempotent consume, broker retry |
| Event bị xóa khi consumer offline | Retention hết | Retention planning, outbox/archival replay |
| Source Region ACK nhưng DR thiếu message | Cross-Region async replication lag | Global Replicator checkpoint, reconciliation |
| Service HA nhưng AZ data loss window | Cross-AZ async data mode theo edition | Kiểm SKU; sync mode nếu RPO cần |
| ACK success nhưng DB order không tồn tại | Send trước DB commit hoặc dual-write | Transactional outbox/transaction checker |
| Outbox pending mãi | Dispatcher fail/lease stuck/auth | Claim lease timeout, retry/DLQ, alert |
| Outbox bị xoá sau exhausted retries | Implementation sai durability | Không xóa pending critical events; quarantine |
| Dedupe marker có nhưng enrollment thiếu | Marker commit riêng với side effect | Gộp trong một DB transaction |
| Too many duplicate emails | External side effect thiếu idempotency | Notification outbox/provider idempotency |
| Billing tăng sau bật DR/retention | Thêm replicas/storage/traffic/trace | Cost Center, budget, RPO trade-off |

### 18.1. Runbook 12 bước khi xuất hiện tỉ lệ send timeout cao

1. **Khoanh vùng** product/Region/instance/topic, Kafka storage engine hoặc RocketMQ version/edition, thời gian sự cố.
2. Xác định **business impact**: payment/enrollment events hay chỉ telemetry; số pending và old age.
3. Dùng client metrics phân biệt **enqueue, ACK success, timeout, permanent error**; không xóa events outcome unknown.
4. Kiểm VPC/DNS/bootstrap endpoint, security groups/allowlists, SASL/ACL/TLS và secret rotation.
5. Kiểm broker health/quota/throttle, Kafka ISR/replicas hoặc RocketMQ instance limits.
6. So timestamps network RTT, request timeout, delivery timeout, retries và backoff.
7. Kiểm topic storage engine: nếu Kafka cloud storage, client có bật idempotence không?
8. Đối chiếu **message trace/partition status** với stable event IDs — thiếu trace không chứng minh không nhận.
9. Đóng băng thay đổi cấu hình nguy hiểm, **không** giảm min ISR/bật `acks=0` để chạy tiếp payment traffic.
10. Dùng outbox dispatcher replay events pending với bounded backoff và consumer idempotency.
11. Kiểm **processed_events / business ledger**, DLQ, retention window và cross-Region lag.
12. Xác minh E2E SLO đã phục hồi, ghi postmortem, số events reconciled, duplicate side effects (phải 0), chi phí và corrective actions.

### 18.2. Những thao tác không nên làm

- Không cho `Future` returned đồng nghĩa broker ACK.
- Không xem producer ACK là consumer business commit.
- Không bắt `TimeoutException` rồi tạo event ID mới để retry thanh toán.
- Không dùng Kafka `enable.idempotence=true` khi topic ApsaraMQ cloud storage không hỗ trợ.
- Không đặt `acks=0` cho payment/enrollment chỉ vì throughput tăng.
- Không tự sửa `min.insync.replicas` hay giảm replicas để “fix” timeout mà chưa đánh giá RPO.
- Không ACK consumer trước khi DB transaction commit.
- Không chạy retry vòng lặp vô hạn và log mọi payload PII.
- Không xóa outbox pending/failed critical events hoặc DLQ chưa được xử lý.
- Không coi retention hoặc multi-AZ service HA là backup/zero-RPO cross-region.

## 19. Case study tổng hợp: PaymentSucceeded và rủi ro lost ACK

### 19.1. Bối cảnh

Nền tảng học trực tuyến **Spring Boot trên ACK** có 8 API replicas, dùng **RDS MySQL** lưu `orders`/`payments`, gửi `PaymentSucceeded` lên **ApsaraMQ for Kafka** để một consumer cấp quyền học viên và một consumer gửi email. Khi mở bán, có **1.200 messages/giây** peak, payload trung bình **2 KiB**. Đội backend hiện viết:

~~~java
// CODE SAI cho business event critical — KHÔNG đưa vào production.
orderRepository.save(order);  // Một transaction riêng có thể commit.
kafkaProducer.send(new ProducerRecord<>(topic, orderId, payload));
return ResponseEntity.ok("Payment succeeded");
~~~

Triệu chứng:

- Trong sự cố broker leader election, API vẫn trả 200 nhưng một số học viên chưa thấy khóa học.
- Producer đôi khi có `TimeoutException`, đội triển khai retry bằng cách tạo **event UUID mới**.
- Consumer gửi email trước khi ghi `processed_events`, do đó có **email trùng**.
- Kafka topic dùng **cloud storage** nhưng client Kafka 3.x có `enable.idempotence=true` và báo `CORRUPT_MESSAGE`.
- Có DR cross-Region, song đội ngũ cho rằng source producer nhận ACK là **Region B đã có bản sao**, chưa theo dõi replication lag.

### 19.2. Nhiệm vụ thiết kế

1. Chỉ ra tại sao code `send()` trên chưa có broker ACK và vì sao HTTP 200 không phản ánh completion.
2. So sánh `acks=0/1/all` cho ba mức importance: telemetry, email marketing, payment.
3. Xác nhận **storage engine** Kafka đang dùng; giải thích vì sao cloud storage yêu cầu tắt idempotence trong docs Alibaba Cloud 2026.
4. Nếu cần Kafka native idempotent producer/transactions, cần loại storage/edition/ACL nào? Nêu giới hạn.
5. Giải thích RF=3, ISR=2, `min.insync.replicas=2` và vì sao broker có thể từ chối write khi ISR còn 1.
6. Phân biệt **ACK bị mất** và **message chưa bao giờ tới broker** khi cùng xuất hiện timeout.
7. Thiết kế **stable event ID** theo order/payment attempt và giữ ID khi retries.
8. Viết schema `event_outbox`, cho order + outbox commit atomically trong RDS.
9. Đề xuất dispatcher claim lease, publish, ACK confirmation, retry và error quarantine.
10. Thiết kế consumer inbox/processed table và unique enrollment, ACK **sau** DB transaction.
11. Giải thích vì sao email external side effect cũng cần notification outbox/idempotency key.
12. Phân biệt broker consumer offsets với business completion trong RDS.
13. Lập kế hoạch test **lost ACK** bằng mock broker stored-but-response-lost và chứng minh 1 business effect.
14. Thiết kế retention sao cho consumer offline 4 ngày vẫn có thể replay; đánh giá chi phí.
15. Lập kế hoạch DR Region B với replication lag, outbox reconciliation và không hứa zero-RPO.
16. Đề xuất dashboard producer ACK p95, retries, outbox oldest age, consumer lag, critical unresolved events, duplicate effects.
17. Thiết lập fault-injection acceptance tests **chỉ trên staging**; không thao tác broker production.
18. Mô tả cách giải quyết `CORRUPT_MESSAGE` sau upgrade client mà không tắt TLS hoặc hạ ACK.
19. So sánh có cần chuyển sang RocketMQ 5.x hay không; phân biệt `SendReceipt` với Kafka `acks`.
20. Lập cost model gồm MQ instance/throughput/storage/replicas, RDS outbox, DR sync, logs và runbook.

### 19.3. Ma trận quyết định

| Tiêu chí | Cấu hình/giải pháp cần chứng minh | Bằng chứng |
| --- | --- | --- |
| Producer ACK | `acks=all` theo storage engine nếu yêu cầu durability cao | Callback/RecordMetadata và broker metrics |
| Persistence | Broker storage replication/ISR đáp ứng target failure model | Topology/instance edition/replica health |
| Event intent | RDS order và outbox cùng transaction | SQL integration test với rollback |
| Unknown outcome | Timeout không bị coi chắc chắn là fail | Test lost ACK và outbox pending |
| Retry | Giữ cùng event ID, backoff/jitter/timeout budget | Retry metrics và event IDs |
| Dedup | Consumer DB transaction + unique business key | 2 deliveries → 1 business effect |
| Ordering | Order version và partition/message group theo key | Test stale update không ghi đè new state |
| Retention | Lớn hơn outage + catch-up + safety margin | Backlog oldest age và configured retention |
| DR | Replication checkpoint và replay/reconciliation | Regional failover drill, measured RPO |
| Security | VPC, ACL/SASL/TLS, secrets, RAM least privilege | Config/audit review |
| Operations | Error alerts, DLQ/outbox age, runbook | On-call drill |
| Cost | Bills và capacity plan theo traffic/replica/retention | Cost Center cùng workload |

### 19.4. Giải thích kết quả mong đợi

**Giải pháp không phải đơn thuần “bật `acks=all`”.** Cần:

- Bước 1: RDS **commit order + outbox event** như một transaction.
- Bước 2: Outbox dispatcher publish **cùng business event ID** đến Kafka topic tương thích, quan sát **broker ACK** rồi mới mark event SENT.
- Bước 3: Khi broker ACK lost, dispatcher có thể retry; **consumer dedupe** đảm bảo side effects không lặp.
- Bước 4: Consumer ghi marker và cấp quyền trong **một DB transaction**, ACK/commit offset **sau** commit.
- Bước 5: Email gửi bằng outbound notification outbox + provider idempotency theo khả năng.
- Bước 6: Theo dõi RDS payment vs enrollments, kiểm tra pending/DLQ và đối soát cả khi DR chuyển Region.
- Bước 7: Ưu tiên khả năng **replay/compensate** từ authoritative DB hơn là tin rằng broker retention bất biến.

Nếu thêm RocketMQ 5.x: dùng `SendReceipt`, message keys/trace, SDK retries và phù hợp instance HA/data replication; **đừng sử dụng Kafka `acks=all` như tham số RocketMQ**. Nếu cần transactional messages, nghiên cứu riêng half-message/transaction checker/timeout; chúng không tự thay xử lý consumer idempotent và business reconciliation.

## 20. Câu hỏi tự kiểm tra và tiêu chí hoàn thành

### 20.1. Câu hỏi

1. `producer.send()` trả `Future` có chứng minh broker nhận event không?
2. Producer ACK và consumer ACK xác nhận hai điều gì khác nhau?
3. Có thể kết luận “event chưa được lưu” khi producer nhận `TimeoutException` không?
4. Tại sao retry sau lost ACK có thể tạo duplicate?
5. `acks=0`, `acks=1` và `acks=all` khác nhau thế nào?
6. “All replicas” trong `acks=all` có phải mọi replica được cấu hình từ đầu không?
7. RF=3 nhưng ISR=1; `acks=all` có chắc chắn có 3 copies không?
8. `min.insync.replicas=2` có trade-off availability nào khi ISR thấp?
9. Producer `enable.idempotence=true` có dùng được với ApsaraMQ Kafka cloud-storage topic theo docs 2026 không?
10. Kafka local-storage idempotence có cần quyền ACL nào nếu ACL được bật?
11. Kafka producer idempotence có làm transaction RDS atomic với Kafka send không?
12. Kafka native transactions có được hỗ trợ trên mọi storage engine Alibaba Cloud không?
13. `Future.get(timeout)` timeout có nhất thiết hủy network send không?
14. Tại sao callback async phải được giám sát và xử lý graceful shutdown?
15. RocketMQ 5.x `SendReceipt` cho biết điều gì?
16. Vì sao không lấy code `sendOneway` của RocketMQ 4.x ghép nguyên sang 5.x?
17. RocketMQ 5.x có message storage retention độc lập với consumer ACK không?
18. Multi-AZ service HA có tự bảo đảm synchronous cross-AZ data replication không?
19. Producer ACK từ Region A có chứng minh Global Replicator đã ghi Region B không?
20. Transactional message half ACK có nghĩa consumer được phép đọc event ngay không?
21. Vì sao DB commit rồi `send` mà không có outbox có thể mất sự kiện?
22. Outbox dispatcher crash sau broker ACK nhưng trước mark SENT dẫn tới chuyện gì?
23. Consumer nhận duplicate xử lý bằng cách nào để chỉ cấp quyền học một lần?
24. Vì sao `processed_events` marker phải commit cùng business side effect?
25. Với email external API, một transaction RDS có tự rollback email gửi rồi không?
26. Nếu consumer offline lâu hơn retention, producer ACK có bảo vệ quyền replay không?
27. SMQ `SendMessage` trả `MessageId` có đồng nghĩa đã có consumer business commit không?
28. Metric nào giúp phát hiện những payment events bị kẹt trong outbox?
29. Vì sao “send success rate 100%” không tự chứng minh “business effects 100%”?
30. Khi tăng `linger.ms`, trade-off latency/throughput là gì?
31. Bị `CORRUPT_MESSAGE` trên ApsaraMQ Kafka sau nâng cấp client phải kiểm tra gì?
32. Khi chọn `acks=1` để giảm latency, phải có quyết định business nào?
33. Độ bền message khác thời gian retention và DR RPO thế nào?
34. Có nên retry mọi lỗi publish vĩnh viễn, kể cả `TopicNotFound/AccessDenied`?
35. Lab lost ACK cần chứng minh chỉ một broker message hay chỉ một business side effect?
36. Khi consumer offset đã commit nhưng RDS side effect chưa có, lỗi thiết kế ở đâu?

### 20.2. Gợi ý đáp án ngắn

| Câu | Trọng tâm đáp án |
| --- | --- |
| 1–4 | `send()` chưa phải ACK; timeout unknown; retry trùng |
| 5–8 | ACK level và ISR/min ISR/quorum write trade-off |
| 9–12 | ApsaraMQ cloud storage không idempotent producer; local storage/ACL/transaction scope |
| 13–14 | Timeout không cancel chắc chắn; async callback/shutdown |
| 15–20 | RocketMQ 5 SendReceipt, mode, retention, multi-AZ, half message và async cross-region |
| 21–25 | Transactional outbox, duplicate replay, inbox DB transaction, external side effects |
| 26–29 | Retention không vô hạn; broker ACK khác business completion |
| 30–33 | Batch latency, storage compatibility, business RPO, retention/DR |
| 34–36 | Permanent vs transient errors; business exactly-once effect; consumer ACK chỉ sau DB commit |

### 20.3. Tiêu chí nghiệm thu thực hành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Hiểu semantics | Phân biệt enqueue/broker ACK/consumer ACK/business commit |
| Kafka policy | So `acks=0/1/all` và cảnh báo cloud vs local storage |
| Client code | Có callback/`Future.get`/exception và secret injection |
| RocketMQ 5 | `SendReceipt` và normal topic/SDK đúng |
| Failure testing | Mock lost ACK và retry không đổi business event ID |
| Durable intent | Order+outbox same RDS transaction |
| Idempotency | Marker+side effect same DB transaction |
| Ordering | Per-aggregate sequence/revision guard |
| Disaster recovery | Không hứa zero-RPO với async cross-region |
| Retention | Có kế hoạch backlog/replay sau consumer outage |
| Monitoring | ACK latency, timeouts, outbox pending/age, DLQ, consumer lag |
| Security | Private VPC/ACL/TLS/secret handling |
| Cost | MQ, storage/retention/DR, logs, RDS outbox |
| Safety | Không fault-inject hoặc xóa resources production |

## 21. Tổng kết và tài liệu chính thức

### 21.1. Những nguyên tắc cần ghi nhớ

**Producer ACK là một mắt xích trong chuỗi bảo đảm dữ liệu**. Trên Alibaba Cloud:

1. Với Kafka, `acks=0` không chờ broker; `acks=1` đợi leader; `acks=all` đợi ISR/storage condition mạnh hơn nhưng phải hiểu replica health/min ISR.
2. **Kafka cloud-storage topic không hỗ trợ producer idempotence** theo tài liệu Alibaba Cloud; khi dùng Kafka 3.x cần cấu hình tương thích và chống duplicate ở business layer.
3. Với RocketMQ 5.x, `SendReceipt` của normal message chứng minh broker accept theo send contract; **không đồng nghĩa consumer đã xử lý** và cũng không nói gì về cross-Region async replica.
4. **Timeout không định nghĩa kết quả chắc chắn**. Broker có thể đã lưu message trong khi phản hồi ACK mất; retry phải giữ event ID ổn định.
5. **Transactional outbox** bảo đảm ý định gửi cùng commit RDS; consumer **idempotent transaction** bảo vệ side effects khỏi duplicate.
6. **Retention, Multi-AZ data replication, DR lag và RPO/RTO** phải được thiết kế riêng; không tồn tại “message không thể mất trong mọi tình huống” chỉ vì ACK.
7. Vận hành cần giám sát **send ACK/unknown, outbox backlog, consumer progress, DLQ, replication lag, security và chi phí**.
8. **Bằng chứng tốt nhất** là integration tests và fault-injection an toàn trên staging, cộng reconciliation với business ledger — không chỉ đọc một dashboard “sent successfully”.

### 21.2. Tài liệu Alibaba Cloud — ApsaraMQ for Kafka

- [ApsaraMQ for Kafka — Configure client parameters (11/03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters)
- [ApsaraMQ for Kafka — Best practices for producers (11/03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-producers)
- [ApsaraMQ for Kafka — Confirm sends through callbacks and CloudMonitor (2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-determine-whether-a-message-is-sent-on-the-client)
- [ApsaraMQ for Kafka — Comparison between storage engines](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-between-storage-engines)
- [ApsaraMQ for Kafka — Kafka cloud storage idempotence unsupported / authorization error (21/06/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/cluster-authorization-failed)
- [ApsaraMQ for Kafka — FAQ and producer acks](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/other-questions)
- [ApsaraMQ for Kafka — Storage engine terms](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms)
- [ApsaraMQ for Kafka — Resolve Kafka client connection/authentication errors](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/what-do-i-do-if-an-error-is-reported-when-i-use-the-apsaramq-for-kafka-client)

### 21.3. Tài liệu Alibaba Cloud — ApsaraMQ for RocketMQ 5.x

- [RocketMQ 5.x — Normal message lifecycle and Java SDK sample](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages)
- [RocketMQ 5.x — Message sending retries and throttling (11/03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling)
- [RocketMQ 5.x — Message definition, persistence and usage (08/10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages)
- [RocketMQ 5.x — Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup)
- [RocketMQ 5.x — Instance specifications and cross-AZ data replication](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/instance-specifications)
- [RocketMQ 5.x — Instance multi-AZ and cross-region disaster recovery](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/instance-disaster-recovery)
- [RocketMQ 5.x — Best practices based on SLA (16/09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla)
- [RocketMQ 5.x — Transactional messages and half-message commit](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages)
- [RocketMQ 5.x — Consumer types and ACK semantics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types)
- [RocketMQ 5.x — Global Message Replication / Replicator](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/instructions-for-use)
- [RocketMQ 5.x — Message trace parameters and costs](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces)
- [RocketMQ 4.x — Three normal sending modes (for version comparison)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/three-modes-used-to-send-normal-messages)

### 21.4. SMQ và Apache Kafka tham khảo bổ sung

- [Simple Message Queue (formerly MNS) — SendMessage API](https://www.alibabacloud.com/help/en/mns/developer-reference/sendmessage)
- [Apache Kafka — Producer Configs (acks, retries, idempotence, timeouts)](https://kafka.apache.org/documentation/#producerconfigs)
- [Apache Kafka — Delivery semantics](https://kafka.apache.org/documentation/#semantics)
