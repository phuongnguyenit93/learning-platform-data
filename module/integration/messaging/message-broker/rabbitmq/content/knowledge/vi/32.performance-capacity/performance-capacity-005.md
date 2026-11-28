# Ảnh hưởng của kích thước body, headers và số binding

> **Chương:** Hiệu năng và dung lượng  
> **Phạm vi:** RabbitMQ với AMQP 0-9-1, exchange/queue/binding, Java client và Spring AMQP. Bài học phân tích ba biến thường bị bỏ qua khi dự báo throughput và capacity: **kích thước message body**, **kích thước/độ phức tạp của message headers**, và **số lượng cũng như hình dạng binding**. Các nguyên tắc áp dụng cho classic queue, quorum queue và những hệ thống tích hợp bất đồng bộ; số liệu cụ thể phải được kiểm chứng trên phiên bản và hạ tầng thực tế.

## 1. Tình huống: vẫn 1.000 message/giây nhưng broker bắt đầu nghẽn

Một hệ thống quản lý đơn hàng trước đây gửi sự kiện `orders.created` với JSON body khoảng 1 KiB, ba headers và một binding đến một queue. Sau khi mở thêm tích hợp:

- Body chứa toàn bộ đối tượng đơn hàng và lịch sử thay đổi, tăng lên 64 KiB.
- Mỗi message gắn thêm hàng chục headers phục vụ tracing, thông tin tenant và các thuộc tính do framework bổ sung.
- Exchange có thêm hàng trăm bindings cho nhiều hệ thống và một phần messages được chuyển tới nhiều queues.
- Một số queue chuyển từ classic sang quorum, có ba replica.
- Producer giữ nguyên tốc độ 1.000 events/s.

Số **message/giây** gần như không đổi, nhưng mạng, CPU, đĩa, bộ nhớ, độ trễ publisher confirm và backlog đều có thể tăng mạnh. Nguyên nhân không chỉ là “RabbitMQ yếu”: **khối lượng công việc thực tế đã thay đổi**.

```mermaid
flowchart LR
    P[Java / Spring AMQP Producer] -->|Body + properties + headers| X{RabbitMQ Exchange}
    B[(Binding rules)] --> X
    X --> Q1[(Orders Quorum Queue)]
    X --> Q2[(Analytics Queue)]
    X --> Q3[(Audit Queue)]
    Q1 --> C1[Transactional Consumer]
    Q2 --> C2[Analytics Consumer]
    Q3 --> C3[Audit Consumer]
    X -.-> CPU[Routing / metadata CPU]
    Q1 -.-> IO[Persistence + replication I/O]
    Q2 -.-> IO
    Q3 -.-> IO
```

Để phân tích đúng cần tách ba câu hỏi:

1. **Một bản message nặng bao nhiêu byte và cần bao nhiêu công để mã hóa, truyền, lưu, giải mã?**
2. **Mỗi message có bao nhiêu properties/headers và chúng ảnh hưởng metadata, routing, memory và CPU như thế nào?**
3. **Exchange cần xét bao nhiêu quy tắc và cuối cùng route tới bao nhiêu queues khác nhau?**

Số bindings và số **queue đích khớp** là hai đại lượng **khác nhau**. Một nghìn bindings nhưng chỉ một queue nhận có profile tài nguyên khác xa mười bindings khiến mười queue độc lập nhận message.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **message body**, **content header/properties**, **AMQP field table**, **binding arguments** và **routing key**.
2. Giải thích `frame_max` khác `max_message_size`, cách AMQP phân mảnh body thành frames.
3. Tính sơ bộ bandwidth, disk/backlog và replicated data pressure dựa trên **bytes/s**, không chỉ msg/s.
4. Phân tích chi phí của nhiều/headers lớn, JSON tracing metadata, headers exchange `x-match` và dead-letter headers.
5. Phân biệt **binding cardinality**, **matching fanout** và **number of queues**; hiểu các loại exchange không có chi phí giống nhau.
6. Thiết kế benchmark cô lập body size, headers và binding count; đo throughput, p95/p99, CPU, memory, disk và publisher confirms.
7. Viết producer/consumer Java hoặc Spring AMQP có giới hạn payload, properties rõ ràng, metric và idempotency.
8. Đề xuất phương án giảm chi phí: event envelope gọn, object-storage reference, compression có điều kiện, topic/routing model hợp lý và hạn chế binding churn.
9. Nhận biết các rủi ro bảo mật và độ tin cậy khi tối ưu hóa: không tắt confirms, không ACK sớm và không phá contract nghiệp vụ.

## 2. Một message AMQP 0-9-1 gồm những gì?

Khi một producer thực hiện `basic.publish`, RabbitMQ nhận thông tin publish và content qua nhiều **AMQP frames**, không phải một JSON document duy nhất:

| Thành phần | Nội dung | Ví dụ |
| --- | --- | --- |
| **Method frame** | Exchange, routing key, flags như `mandatory` | `orders.events`, `orders.created` |
| **Content header frame** | Body size và message properties | `content_type`, `delivery_mode`, `message_id`, `headers` |
| **Body frame(s)** | Bytes của nội dung message | JSON, Protobuf, Avro, văn bản, binary |
| **Protocol overhead** | Frame headers/end marker, transport/TLS/TCP overhead | Không nằm trong JSON body |
| **RabbitMQ internal metadata** | Exchange, routing references, queue index/state, replication metadata | Phụ thuộc queue type/version |

```mermaid
flowchart TD
    MSG[One logical message] --> M[Method frame]
    MSG --> H[Content header frame: properties + headers]
    MSG --> F[One or more body frames]
    M --> N[TCP / TLS transport]
    H --> N
    F --> N
    N --> BR[Broker: routing + message storage]
```

Vì vậy kích thước **`body.length`** đo trong Java **không bằng chính xác số bytes trên dây**. Khi message nhỏ, protocol properties và metadata có thể là tỷ trọng đáng kể; khi message lớn, body chiếm phần lớn bytes vận chuyển.

### Thuật ngữ dễ nhầm

- **Body size**: số bytes payload sau serializer/compressor, không phải số ký tự của chuỗi trước UTF-8.
- **Headers**: map key/value trong AMQP `BasicProperties.headers`, được mã hóa dưới dạng field table.
- **Basic properties**: các thuộc tính chuẩn như `messageId`, `timestamp`, `contentType`, `deliveryMode`. Chúng không nhất thiết là entry trong `headers`.
- **Routing key**: tham số của `basic.publish`; topic/direct exchange sử dụng để route, **không phải một header bắt buộc**.
- **Binding**: quy tắc nối exchange tới queue/stream/exchange; **không nằm trong mỗi message**.
- **Binding arguments**: field table thuộc topology/rule, không phải message headers; headers exchange so sánh chúng với headers của từng message.

## 3. Body size, `frame_max` và `max_message_size`

Hai cấu hình rất khác nhau:

| Cấu hình | Giới hạn cái gì? | Khi vượt giới hạn |
| --- | --- | --- |
| `frame_max` | Kích thước **một AMQP protocol frame** được hai phía thương lượng | Client phải chia payload ra nhiều body frames; frame vượt giới hạn là lỗi giao thức |
| `max_message_size` | Kích thước message/payload mà RabbitMQ cho phép publish | Message quá lớn bị từ chối theo cơ chế protocol/version |
| HTTP `management.http.max_body_size` | Kích thước HTTP request body của Management API | Không phải giới hạn AMQP `basic.publish` |
| `max-length-bytes` trên queue | Giới hạn tổng bytes messages trong queue theo chính sách | Drop-head/reject-publish tùy overflow, queue type và policy |

Theo tài liệu **RabbitMQ 4.4** hiện hành:

- `frame_max` mặc định: **131.072 bytes = 128 KiB**.
- `max_message_size` mặc định: **16.777.216 bytes = 16 MiB**.
- Giá trị cấu hình `max_message_size` lớn nhất được cho phép: **512 MiB**.

Các giá trị có thể thay đổi theo phiên bản/cấu hình. **Không dùng 16 MiB làm “kích thước lý tưởng”**: đó là giới hạn chấp nhận mặc định, không phải khuyến nghị thiết kế event.

```ini
# rabbitmq.conf — ví dụ giới hạn chặt hơn cho cluster chuyên event nhỏ
# Thay đổi phải được phê duyệt, thử nghiệm với clients và protocol/version.
max_message_size = 4194304

# Tránh tăng frame_max để “chữa” lỗi publish body 1 MiB:
# frame_max thông thường nên để broker/client dùng mặc định.
```

### Ví dụ body 256 KiB với frame 128 KiB

Một body 256 KiB cần **nhiều body frames** với giới hạn frame 128 KiB, cộng method/content-header frames và một phần overhead. Nó **không** tự bị từ chối chỉ vì vượt `frame_max`. Số body frames chính xác chịu ảnh hưởng framing overhead và giá trị `frame_max` thương lượng.

Nếu body lớn hơn `max_message_size` đã cấu hình, RabbitMQ có thể reject publish và đóng channel theo cách báo lỗi phù hợp. Client phải xử lý lỗi; không được coi mọi timeout hoặc channel close là broker đã nhận bền vững.

**Quy tắc:** để hệ thống ổn định, thiết kế message nhỏ hơn giới hạn tối đa rất nhiều, với **ứng dụng chủ động validate** từ trước khi publish.

## 4. Kích thước body thay đổi chi phí ở đâu?

Khi body lớn hơn, một message có thể gây thêm việc ở nhiều tầng:

1. **Producer serialization:** object → JSON/Avro/Protobuf, byte[] allocations và garbage collection.
2. **Publisher networking:** nhiều bytes, nhiều TCP packets/AMQP frames, có thể tăng TLS encryption cost.
3. **Broker ingest:** parse protocol, giữ dữ liệu trong bộ đệm/đường ghi và routing metadata.
4. **Queue persistence:** ghi bytes và index; queue type quyết định storage path.
5. **Replication:** quorum queue cần replicate logs/data tới members theo cơ chế đồng thuận.
6. **Consumer delivery:** truyền bytes từ broker đến từng consumer của các queues được route.
7. **Consumer deserialization:** parse body, allocate objects, tạo side effects; p99 có thể bị kéo dài.
8. **Retry/redelivery:** cùng bytes có thể đi qua mạng và consumer nhiều lần.

```mermaid
flowchart LR
    A[DTO / JSON serialization] --> B[Publisher byte buffers]
    B --> C[TCP + TLS + frames]
    C --> D[RabbitMQ routing]
    D --> E[Queue store]
    E --> F[Replication / disk I/O]
    E --> G[Consumer TCP + TLS]
    G --> H[Deserialization]
    H --> I[Business processing + ACK]
    B -.-> K[Memory / GC pressure]
    H -.-> K
```

Không có hệ số cố định “body tăng 4 lần → CPU tăng 4 lần”. JSON parsing, memory allocator, queue implementation, network link, disk cache, confirms và số queue nhận đều tác động. Tài liệu performance RabbitMQ khuyến nghị **đo tại workload thật**.

### Không nhầm bytes mỗi message với messages mỗi giây

Một broker đạt 10.000 msg/s với body 200 bytes không có nghĩa cũng đạt 10.000 msg/s khi body 200 KiB. Tổng byte-rate đã tăng gần ba bậc độ lớn.

Ngược lại, body giảm 50% cũng không tự làm throughput tăng gấp đôi nếu nút thắt nằm ở số message/second, binding matching, per-queue process hoặc DB downstream.

## 5. Capacity planning: quy đổi msg/s sang MiB/s

Một ước lượng **ingress payload**:

```text
payload_ingress_bytes_per_second = publish_rate × avg_body_bytes

payload_ingress_MiB_per_second =
    payload_ingress_bytes_per_second / 1,048,576

Ví dụ:
rate = 1,000 messages/s
avg_body = 65,536 bytes (64 KiB)

ingress payload = 65,536,000 bytes/s = 62.5 MiB/s
```

Đây chỉ là **payload ingress**, **chưa cộng** protocol headers, TLS/TCP, persistence, replication và queue deliveries.

Nếu một message đó được route tới **8 queues khác nhau**, lượng body được giao tới consumers, khi mỗi queue có một delivery thành công, có thể đạt tới:

```text
body_delivery_bytes_per_second
  ≈ 1,000 msg/s × 65,536 bytes × 8
  = 524,288,000 bytes/s = 500 MiB/s
```

Đây là **tổng bytes ở các đường gửi tới consumer**, không đồng nghĩa máy chủ có một NIC phải đẩy đúng 500 MiB/s: consumers có thể đặt trên nodes khác nhau, traffic không đồng thời, cache/shared storage có thể tối ưu nội bộ, backpressure làm giảm throughput thực.

### Vì sao nhân với số đích khớp, không phải số binding?

Một exchange có 1.000 bindings không nhất thiết gửi 1.000 bản message. Ví dụ 1.000 bindings nhưng chỉ một queue khớp → tối đa một message copy logic tới queue đó trong một lần routing. Ngược lại, một fanout exchange chỉ có 20 bindings nhưng trỏ tới 20 queues → có 20 logical queue deliveries.

Đây là điểm khác biệt quan trọng nhất để ước lượng **routing CPU** so với **storage/fanout load**.

### Công thức budget nhiều lớp

```text
λ = logical publishes/s
B = avg body bytes
H = avg encoded properties/headers bytes
Q = avg number of distinct matched destination queues
R_i = replica count of destination queue i

Ingress load (approx.):   λ × (B + H)
Queue ingress volume:     λ × (B + H) × Q       [logical]
Consumer delivery body:   λ × B × Q             [if 1 delivery per queue]
Replication work:         depends on queue types, R_i, topology, versions
Routing CPU:              depends on exchange type, bindings and match shape
```

Không dùng `λ×B×Q×R` như **ước lượng chính xác về disk/network**. Classic queue message store có thể chia sẻ payload; quorum queues tạo logs/replicas và tối ưu lưu trữ theo implementation. Nhân này chỉ là **độ lớn rủi ro**, cần đo I/O trên nodes thật.

## 6. Cùng 1.000 message/s, ba kiểu tải rất khác nhau

| Kịch bản | Body | Headers (ước lượng) | Distinct destination queues | Chỉ riêng body ingress | Body delivery nếu mọi queue tiêu thụ |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: event gọn | 1 KiB | 100 B | 1 | ~0,98 MiB/s | ~0,98 MiB/s |
| B: event giàu dữ liệu | 64 KiB | 2 KiB | 1 | 62,5 MiB/s | 62,5 MiB/s |
| C: event lớn + fanout | 64 KiB | 2 KiB | 8 | 62,5 MiB/s | 500 MiB/s |

**Bảng là tính toán lý thuyết**, không phải kết quả benchmark. Còn thiếu protocol overhead, RabbitMQ persistence, confirms, transport encryption và retries. Nhưng nó cho thấy tại sao một thay đổi tưởng “chỉ bổ sung JSON fields và thêm integrations” có thể khiến hạ tầng quá tải.

Nếu SLA xử lý đòi đúng một giây nhưng **một queue** nhận nhiều bytes hơn consumer có thể đọc/parse, queue sẽ tích lũy. Tăng consumer count không giải quyết nếu broker/đĩa/mạng là nút thắt; phải đánh giá cả producer, broker và consumer.

## 7. Storage và memory: body lớn không có nghĩa mọi payload luôn nằm RAM

RabbitMQ hiện đại có nhiều đường lưu trữ khác nhau:

| Queue type | Điểm cần hiểu | Liên hệ với body size |
| --- | --- | --- |
| **Classic queue v2** | Có queue index và message store; messages được đưa xuống disk chủ động | Message nhỏ/lớn có thể chọn storage path khác; headers cũng tham gia xác định kích thước |
| **Quorum queue** | Replicated log theo Raft, majority confirm | Body lớn làm tăng replication/disk I/O và thường giảm throughput |
| **Stream** | Append-only log, retention theo segment, người đọc theo offset | Data size ảnh hưởng disk/network; retention/replay khác queue thông thường |

Tài liệu RabbitMQ classic queues nêu ngưỡng nhúng message vào queue index mặc định khoảng **4 KiB**, xét theo **kích thước message bao gồm headers** và các điều kiện storage liên quan. Điều này khiến một message có body 3,8 KiB nhưng headers lớn có thể được lưu theo đường khác với message nhỏ hơn chỉ một chút. **Không** tự giả định bước nhảy throughput chính xác ở 4096 bytes trong mọi version/workload.

RabbitMQ cũng phân biệt:

- **Message payload memory**.
- **Metadata trong queue process**.
- **TCP/client buffers**.
- **Erlang process/allocator memory**.
- **OS page cache**.
- **On-disk queue/index/log bytes**.

Một message nhỏ vẫn có metadata overhead đáng kể; vì vậy 10 triệu messages 100 bytes không nhất thiết dùng RAM ít chỉ vì tổng body khoảng 1 GiB. Một message lớn có thể nhanh chóng chiếm disk và network dù chỉ có vài nghìn messages.

### Điều cần đo

```text
message_bytes / message_bytes_ready / message_bytes_unacknowledged
queue count and number of messages
node memory breakdown
disk bytes / IOPS / write latency
network receive/transmit bytes
GC pause and JVM heap on producer/consumer
quorum queue replica online count and confirm latency
```

Tên metric chính xác khác theo RabbitMQ version/exporter endpoint; xác minh đầu ra thực thay vì suy từ bảng.

## 8. Backlog theo bytes quan trọng hơn chỉ theo số messages

Hai queues đều có 20.000 messages:

```text
Queue A:
  average message body = 512 B
  payload backlog ≈ 10,240,000 B ≈ 9.77 MiB

Queue B:
  average message body = 512 KiB
  payload backlog ≈ 10,485,760,000 B ≈ 9.77 GiB
```

Chúng có cùng `messages_ready`, nhưng khác xa về disk pressure, network drain time và thời gian parse trên consumers. Dung lượng thực lưu có thể khác ví dụ vì headers, metadata, message store, queue type, replication và message age.

### Ước lượng thời gian drain

Giả sử hàng đợi B backlog 10 GiB payload và tốc độ xử lý hữu ích bị giới hạn bởi network **40 MiB/s**, không có messages mới:

```text
minimum payload drain time ≈ 10 × 1024 MiB / 40 MiB/s
                           ≈ 256 seconds
```

Thực tế còn ACK/confirm, DB, retry, TLS, scheduler và biến động traffic. Nếu arrivals vẫn vượt completions, backlog không giảm bền vững dù server có nhiều consumers.

**Đặt alert theo bytes, backlog age và SLO**, không chỉ queue length. Queue 1.000 message với body 5 MiB thường đáng lo hơn queue 10.000 message 200 bytes khi broker sắp hết disk.

## 9. Giới hạn body ở producer để tránh lỗi tại broker

`max_message_size` là **guardrail ở RabbitMQ**. Ứng dụng nên có **business limit thấp hơn**, phù hợp contract và SLA.

Ví dụ Java:

```java
package com.example.messaging;

import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class PayloadGuard {

    private static final int MAX_EVENT_BYTES = 256 * 1024; // 256 KiB

    public static byte[] encodeAndValidate(String json) {
        Objects.requireNonNull(json, "json must not be null");

        byte[] encoded = json.getBytes(StandardCharsets.UTF_8);
        if (encoded.length > MAX_EVENT_BYTES) {
            throw new IllegalArgumentException(
                    "Event payload exceeds the 256 KiB application limit");
        }
        return encoded;
    }

    private PayloadGuard() {
    }
}
```

**Tính theo UTF-8 bytes**, không dùng `json.length()` làm kích thước mạng. Một chuỗi tiếng Việt hoặc emoji có số bytes khác số Java `char`.

Nếu source data không tin cậy, kiểm tra payload **trước** khi serialize thành object quá lớn khi khả thi, đồng thời giữ giới hạn ở HTTP request/DB layer. Không log toàn bộ body của message vi phạm ngưỡng vì có thể chứa PII/credentials.

### Tối ưu code không được làm mất tính đúng đắn

Không cắt JSON ở byte thứ 262.144 để broker chấp nhận: JSON có thể không hợp lệ hoặc bị mất business fields. Hãy **reject có mã lỗi rõ**, chia aggregate thành events hợp lý hoặc dùng pointer tới blob object storage.

## 10. Khi nào gửi reference thay vì nhúng body lớn?

Một anti-pattern là đẩy ảnh, file PDF, báo cáo nhiều MB hoặc bản snapshot database vào RabbitMQ như một message event.

Mô hình **Claim Check / Payload Reference**:

```mermaid
sequenceDiagram
    participant P as Order / Report Service
    participant O as Object Storage
    participant R as RabbitMQ
    participant C as Consumer
    P->>O: Upload blob with checksum and retention
    O-->>P: Immutable object key
    P->>R: Small event {eventId, objectKey, checksum}
    R->>C: Deliver event
    C->>O: Fetch blob via authorized identity
    O-->>C: Blob bytes
    C->>C: Verify checksum, process idempotently
    C-->>R: ACK only after successful processing
```

Ưu điểm:

- RabbitMQ truyền event metadata gọn, giảm body bytes và fanout amplification.
- Blob có storage/retention tối ưu, có thể tải trực tiếp về consumer.
- Message chỉ tham chiếu object key/checksum/size/content type.

Nhược điểm phải giải quyết:

- **Lifecycle nhất quán**: object phải tồn tại trước khi event được publish; nếu publish thất bại, cần cleanup orphan blobs.
- **Quyền đọc**: consumer cần least-privilege IAM; không đưa signed URL dài hạn, token hoặc secret trong event.
- **Retention**: object phải sống đủ lâu cho retry/DLQ/replay và incident recovery.
- **Checksum/content integrity**: không tin dữ liệu thay đổi ngoài ý muốn.
- **Idempotency**: cùng event ID/object key bị redeliver phải không tạo side effect trùng.
- **Availability**: nếu object storage outage, message có thể được retry theo bounded policy.

Không coi cách tham chiếu blob là lựa chọn mặc định cho mọi event 10 KiB; HTTP fetch per message cũng có overhead. Benchmark cả hai phương án theo traffic thật.

## 11. Compression giúp giảm network nhưng tăng CPU và latency

Compression `gzip`, `zstd` hoặc định dạng nhị phân có thể giảm kích thước body với JSON/XML lặp nhiều. Nhưng:

- Producer phải nén, consumer phải giải nén.
- Tốn CPU, allocations, latency; small messages có thể **to hơn** sau khi nén.
- Dữ liệu đã nén/encrypted (JPEG, ZIP, protobuf nén, ciphertext) có thể ít lợi ích.
- RabbitMQ thường **không tự động giải nén body** khi route; message vẫn là bytes.
- Consumer nào không biết `content_encoding` có thể không deserialize được.
- Cần giới hạn **decompressed size** để tránh zip bomb khi dữ liệu đầu vào không tin cậy.
- Ghi metric **raw bytes, compressed bytes và compression ratio** thay vì chỉ throughput msg/s.

### Java producer nén body khi có lợi

```java
package com.example.messaging;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Map;
import java.util.zip.GZIPOutputStream;

public final class CompressedPublisher {

    public static byte[] gzip(byte[] input) throws IOException {
        try (ByteArrayOutputStream bytes = new ByteArrayOutputStream();
             GZIPOutputStream gzip = new GZIPOutputStream(bytes)) {
            gzip.write(input);
            gzip.finish();
            return bytes.toByteArray();
        }
    }

    public static void publish(Channel channel,
                               String exchange,
                               String routingKey,
                               String eventId,
                               byte[] jsonBody) throws IOException {

        byte[] zipped = gzip(jsonBody);
        boolean useGzip = jsonBody.length >= 4 * 1024
                          && zipped.length < jsonBody.length * 0.85;

        byte[] wireBody = useGzip ? zipped : jsonBody;

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding(useGzip ? "gzip" : "utf-8")
                .deliveryMode(2)
                .messageId(eventId)
                .headers(Map.of("schema-version", 1))
                .build();

        // Exchange và binding đã được platform provision.
        // Channel phải có confirmSelect() và caller xử lý confirms.
        channel.basicPublish(exchange, routingKey, true, props, wireBody);
    }

    private CompressedPublisher() {}
}
```

Lưu ý:

- Snippet chỉ minh họa **encoding contract**, không cung cấp confirm/return listener, authentication/TLS hay retry. Production phải xử lý confirm, mandatory return và outbox.
- `contentEncoding="gzip"` ở đây là quy ước mà **consumer phải hỗ trợ**; nếu consumer Java JSON converter nhận compressed bytes mà không giải nén, có thể lỗi deserialize.
- Với compressed payload, phải có giới hạn compressed **và** uncompressed size; ví dụ mã nén bên trên không tự đặt giới hạn ở consumer.
- Có thể thiết kế `content_encoding="gzip"` cùng `content_type="application/json"` nhưng cần thống nhất ý nghĩa charset với consumer (sau giải nén là UTF-8).
- Với throughput cao, nên dùng benchmark để chọn threshold/cấp độ nén; không copy ngưỡng 4 KiB/85% như chuẩn chung.

## 12. Header không miễn phí: chúng là bytes và metadata

Một message có thể mang AMQP properties chuẩn và `headers`:

```json
{
  "messageId": "evt-00042",
  "contentType": "application/json",
  "headers": {
    "schema-version": 2,
    "tenant": "north",
    "traceparent": "00-...",
    "event-type": "orders.created",
    "source-system": "order-service"
  }
}
```

JSON trên chỉ là **hình minh họa** cho properties; trên dây các trường được mã hóa theo giao thức AMQP, không phải nguyên JSON object như vậy.

Mỗi header entry có:

- Tên key và thông tin type.
- Giá trị encoded theo AMQP field table.
- Với chuỗi, độ dài bytes theo encoding/field representation.
- Có thể có nested table/array, làm parse/copy/traversal tốn thêm.
- Overhead nội bộ khi RabbitMQ chuyển đổi và lưu metadata.

Vì vậy “50 headers, mỗi header 100 ký tự” **không chỉ thêm 5.000 bytes**: còn có key lengths, type/length overhead và copies. Số bytes chính xác phải **đo encoded AMQP frame size**, không cộng chiều dài string một cách đơn giản.

### Header count và header bytes cần đo riêng

| Kịch bản | Số header entries | Kích thước giá trị | Vấn đề nổi bật |
| --- | ---: | ---: | --- |
| A | 3 | 16–40 B | Chi phí ít, thường hợp lý |
| B | 30 | 32–128 B | Metadata bytes tăng, dễ phải parse nhiều |
| C | 100 | 500 B | Header table lớn, memory/network overhead |
| D | 10 | Mỗi value 20 KiB | Số entries ít nhưng metadata bytes rất lớn |
| E | 20 | Có nested maps/arrays | Chi phí decode/traversal và compatibility cao |

Giá trị trên chỉ để tạo workload benchmark. Không khuyến nghị các trường hợp C–E trong production. **Body nhỏ không bảo đảm message nhỏ** khi field table và properties lớn.

## 13. Basic properties khác custom headers

RabbitMQ/AMQP 0-9-1 có các standard properties như:

| Standard property | Mục đích |
| --- | --- |
| `contentType` | Phân biệt JSON, Protobuf, Avro... |
| `contentEncoding` | Ghi encoding/compression contract |
| `deliveryMode` | Message persistence semantics trong queue type tương ứng |
| `priority` | Ưu tiên khi queue có hỗ trợ |
| `correlationId` | Tương quan request/reply hoặc tracing theo contract |
| `replyTo` | RPC reply destination |
| `expiration` | TTL per message |
| `messageId` | Stable ID khi ứng dụng định nghĩa |
| `timestamp` | Thời điểm tạo theo contract |
| `type` | Loại event |
| `headers` | Custom key/value table |

**Không lặp không cần thiết** cùng một thông tin trong body, `messageId`, routing key, `type` và custom header `event_type`. Sự lặp làm message lớn hơn và mở đường cho metadata bất nhất.

Ví dụ cùng một `eventId` có thể xuất hiện trong envelope JSON để consumer portable, và trong AMQP `messageId` phục vụ tracing/dedup. Điều đó có thể hợp lý; nhưng cần một **nguồn chuẩn** và validation để không có hai ID khác nhau.

### Tính tương thích type

AMQP headers hỗ trợ nhiều kiểu field table, không chỉ JSON strings. Khi producer Java dùng `Long`, `Integer`, `Boolean`, `byte[]` hoặc nested table, consumer khác ngôn ngữ/plugin có thể diễn giải type khác. Ví dụ routing trên headers exchange kiểm tra **cả tên và giá trị phù hợp**, nên kiểu dữ liệu ảnh hưởng matching.

Để tương thích rộng, ưu tiên metadata đơn giản, rõ schema; không gửi object Java tùy ý như một header rồi hy vọng serialization tương thích giữa mọi client.

## 14. Headers exchange và routing bằng header values

Các loại exchange trong RabbitMQ:

| Exchange | Dùng gì để route? | Hệ quả hiệu năng thường gặp |
| --- | --- | --- |
| `direct` | Routing key khớp chính xác | Lookup tương đối đơn giản với keys ổn định |
| `topic` | Routing key theo pattern `*` và `#` | Chi phí phụ thuộc cấu trúc pattern/index |
| `fanout` | Route đến mọi bound destinations | Chi phí chủ yếu theo số đích thực tế |
| `headers` | So sánh message headers với binding arguments | Parse/match nhiều thuộc tính có thể tốn CPU |
| Exchange-to-exchange | Chuyển routing qua graph bindings | Cần tính graph routes và đích cuối |

Headers exchange dùng binding arguments có `x-match`:

- `x-match=all`: các điều kiện header được khai báo đều phải khớp (AND).
- `x-match=any`: ít nhất một điều kiện phải khớp (OR).
- Routing key của `basic.publish` **không được dùng** trong matching của headers exchange.

Ví dụ:

```mermaid
flowchart LR
    P[Message headers: region=asia, tier=gold] --> X{Headers exchange}
    B1["Binding Q1: x-match=all\nregion=asia,tier=gold"] --> X
    B2["Binding Q2: x-match=any\nregion=europe,tier=gold"] --> X
    X --> Q1[(Q1)]
    X --> Q2[(Q2)]
```

Trong ví dụ, **cả Q1 và Q2 khớp**: Q1 khớp cả hai điều kiện; Q2 khớp một điều kiện `tier=gold`.

### Cấu hình Java cho headers exchange

```java
package com.example.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

public final class HeaderRoutingTopology {

    public static void declare(Channel ch) throws IOException {
        ch.exchangeDeclare("perf.headers", "headers", true);
        ch.queueDeclare("perf.gold.asia.q", true, false, false, null);

        ch.queueBind(
                "perf.gold.asia.q",
                "perf.headers",
                "", // routing key ignored by headers exchange
                Map.of("x-match", "all", "region", "asia", "tier", "gold")
        );
    }

    private HeaderRoutingTopology() {}
}
```

**Đây là ví dụ topology lab**: không nên để ứng dụng có quyền `configure` tự tạo hàng nghìn queue/binding động trong production nếu platform chịu trách nhiệm topology. Cần thống nhất `Map` key/value types giữa binding và message headers.

### Vì sao headers exchange có thể đắt?

Khi có nhiều bindings với nhiều điều kiện, broker phải quyết định binding nào match trên cơ sở key/value. **Không được khẳng định thuật toán luôn O(N×H)**: RabbitMQ và các plugins có thể dùng index/optimization tùy exchange type/version. Nhưng về mặt workload, càng nhiều điều kiện/giá trị phức tạp càng có nhiều công việc để decode/match và giữ routing metadata.

Nếu bài toán chỉ cần routing `order.created` hoặc `region.asia.orders.created`, `direct`/`topic` thường dễ tối ưu, dễ quan sát và phù hợp hơn headers exchange với nhiều điều kiện không cần thiết.

## 15. Headers phình to do tracing, retry và dead-letter

Không phải mọi header đều do ứng dụng thêm một lần rồi giữ nguyên.

### Distributed tracing baggage

`traceparent` thường nhỏ và có cấu trúc cố định; nhưng **baggage** hoặc custom propagation có thể kéo theo nhiều thuộc tính không giới hạn nếu không có policy.

Không truyền:

- Authorization bearer tokens, API keys, cookies hoặc password.
- Nội dung PII trong baggage không được phê duyệt.
- Stack trace nguyên văn, HTTP request headers không lọc.
- Cả một object JSON lớn trong một header tên `context`.

Thay vào đó, gửi **trace ID/span context chuẩn**, business event ID và một tập headers đã allowlist. Logs/traces có thể chứa thông tin chi tiết theo hệ thống quan sát có retention/ACL thích hợp.

### Retry và dead-letter headers

RabbitMQ có thể thêm metadata như `x-death` khi dead-letter. Một message đi qua nhiều queues/reasons có thể có nhiều entries. Cần hiểu các entries có cơ chế gộp theo queue/reason và version, **không** tự giả định mỗi lần retry thêm một chuỗi vô hạn.

Nếu ứng dụng tự thêm `x-retry-count` hoặc `retry-history` dưới dạng mảng lớn, metadata có thể tăng đáng kể qua nhiều lần chuyển. Tốt hơn:

- Dùng retry strategy có giới hạn attempts.
- Giữ retry count ở định dạng nhỏ và ổn định, khi thích hợp.
- Không lưu full stack trace hay full lịch sử attempts trong headers.
- Đặt chi tiết lỗi vào log/tracing và DLQ error store riêng.
- Định nghĩa chính sách ai được sửa/đọc header nguồn, vì message producer có thể không đáng tin cậy.

**Không dựa vào một custom retry header dễ sửa làm cơ chế bảo mật.** Consumer phải validate và xử lý poison messages bằng policy đáng tin cậy.

## 16. Binding là dữ liệu topology, không phải field của message

Một binding có:

1. Source exchange.
2. Destination queue/stream/exchange.
3. Routing/binding key khi exchange type sử dụng.
4. Optional binding arguments.

Ví dụ:

```text
Exchange orders.topic, type=topic
  orders.created        -> queue billing.q
  orders.*              -> queue audit.q
  orders.#              -> queue search.q
  orders.created        -> queue analytics.q
```

Đối với publish có routing key `orders.created`, cả bốn queues có thể được chọn, vì các patterns trên đều khớp.

**Lưu ý:** Binding key của topic exchange có wildcard:

- `*` khớp **đúng một** segment phân tách bằng dấu chấm.
- `#` khớp **0 hoặc nhiều** segments.
- `orders.*` không khớp `orders.created.v2`, còn `orders.#` có thể khớp.

Đừng nhầm RabbitMQ topic wildcard với regular expression; `^orders[.].*$` không phải pattern topic exchange chuẩn.

### Binding count ảnh hưởng hiệu năng theo ít nhất ba cách

- **Routing decision cost:** phải tìm ra những bindings match.
- **Metadata/config cost:** lưu và phân phối topology state, xử lý khai báo/xóa bindings.
- **Fanout destinations:** có bao nhiêu queues thực sự nhận message, dẫn tới persistence và delivery.

Một benchmark chỉ thay số binding nhưng đồng thời thay số queue đích là **không thể xác định rõ** phần chậm do routing CPU hay do 100 queue phải lưu dữ liệu.

## 17. Số bindings lớn khác số queue nhận lớn

So sánh ba topology:

| Case | Binding rules | Distinct queues matched per publish | Chi phí dễ nổi bật |
| --- | ---: | ---: | --- |
| A | 1 | 1 | Baseline đơn giản |
| B | 1.000 | 1 | Topology/routing matching, metadata và binding churn |
| C | 10 | 10 | Fanout, queue ingress và consumer delivery |
| D | 1.000 | 100 | Cả routing + fanout/storage |
| E | 1.000 | 0 | Matching/unroutable handling; không có queue ingress |

**Không giả định Case B luôn chậm hơn C**: tùy exchange implementation, patterns, cache, message sizes, queue types và hardware. Mục tiêu của bảng là tách các biến độc lập trước khi benchmark.

Một message có thể match **nhiều bindings cùng dẫn tới một queue**; RabbitMQ routing không bắt một queue nhận một bản copy cho mỗi binding đó trong cùng một publish. Đối với exchange-to-exchange topology, RabbitMQ cũng tránh gửi nhiều bản tới cùng queue trong một lần routing graph theo semantics chính thức.

### Đồ thị routing

```mermaid
flowchart TD
    P[Publish one event] --> X{topic exchange}
    X -->|Binding 1| Q1[(queue A)]
    X -->|Binding 2| Q1
    X -->|Binding 3| Q2[(queue B)]
    X -->|Binding 4| Q3[(queue C)]
    NOTE[Distinct destinations: A, B, C] -.-> X
```

Kết luận: **4 binding paths không có nghĩa queue A nhận 2 messages**. Message có thể có 3 logical queue destinations. Việc publisher tự publish event hai lần là câu chuyện khác: broker có thể nhận hai logical publishes và queue nhận hai copies.

## 18. Exchange types và hiệu quả routing

### Direct

Direct exchange dùng so khớp chính xác routing key, phù hợp việc định tuyến tới một hoặc vài queues được định danh rõ. Ví dụ `orders.created` → `billing.q` và `analytics.q`.

Không nên có hàng triệu routing keys động nếu tạo binding mới cho từng request/user. Thay vì per-request queue, thường nên dùng một routing hierarchy ổn định và consumer lọc/partition theo key trong business layer khi phù hợp.

### Topic

Topic exchange linh hoạt, dùng pattern:

```text
orders.*          -> audit.q
orders.created    -> billing.q
regions.asia.#    -> reporting-asia.q
regions.*.orders  -> reporting-orders.q
```

**Pattern shape** quan trọng: wildcard rộng có thể match nhiều hơn dự kiến và tăng fanout. Ví dụ một binding `#` match mọi routing key, tương tự fanout cho destination đó. Khi có hàng nghìn distinct binding patterns, benchmark cần kiểm soát cả độ sâu segment và wildcard distribution.

### Fanout

Fanout exchange bỏ qua routing key, đưa message tới mọi bound queue/stream/exchange. Nó không cần so khớp routing key phức tạp, nhưng số destinations lớn có thể làm persistence/replication và delivery lớn.

Với 100 độc lập consumer groups cần mỗi nhóm một bản event, fanout có thể đúng nghiệp vụ; **chi phí băng thông không biến mất** chỉ nhờ chọn fanout.

### Headers

Headers exchange so sánh application properties theo header keys/values. Để chứng minh lựa chọn headers đáng giá, hãy benchmark:

1. Cùng body/header bytes.
2. Cùng số distinct destination queues.
3. Cùng publish rate.
4. Một topology dùng headers matching, một topology dùng topic/direct.
5. Đo CPU routing, confirm latency và throughput.

Không tuyên bố một exchange type luôn nhanh nhất trong mọi RabbitMQ version.

## 19. Exchange-to-exchange bindings, duplicate paths và topology churn

RabbitMQ cho phép binding từ exchange sang exchange. Một publish có thể đi qua đồ thị routing:

```mermaid
flowchart LR
    P[Publisher] --> A{orders.root}
    A --> B{orders.region}
    A --> C{orders.audit}
    B --> Q1[(orders.asia.q)]
    C --> Q2[(audit.q)]
    B -.-> Q2
```

RabbitMQ xử lý exchange-to-exchange routing như **một lần routing qua tổng graph**, không nhất thiết tạo ra một AMQP publish mới ở từng exchange. Nếu nhiều đường dẫn đi tới cùng queue, implementation phát delivery logic đúng semantics; không tự đếm mỗi cạnh là một message mới.

Tuy vậy một graph lớn có chi phí:

- Lưu metadata cho nhiều exchange/bindings.
- Tính reachable/matched destination sets.
- Kiểm soát cycles, policies và topology drift.
- Khi thay đổi bindings liên tục, phải cập nhật routing state.
- Bất kỳ fanout thật nào vẫn làm queue workloads tăng.

**Không tạo/xóa binding theo từng message hoặc HTTP request** nếu có thể encode tenant/event type vào routing key và dùng topology ổn định.

### Vấn đề quá nhiều temporary queues

Một số ứng dụng tạo queue tạm cho từng session/device rồi bind vào cùng fanout exchange. Khi số sessions lên hàng chục nghìn, broker phải quản lý nhiều queue processes, bindings, consumers và cleanup. Đây là bài toán topology/resource **khác** việc body lớn, nhưng có thể cùng lúc làm throughput giảm.

Xem xét web push/service relay, partitioned groups hoặc architectural split thay vì tạo queue cho mỗi request.

## 20. Fanout có thể làm chi phí quorum tăng mạnh

Khi một message match 10 **quorum queues**, mỗi queue có cơ chế replicated log, leader và quorum riêng. Broker phải tạo các logical queue entries và đảm bảo data safety cho từng queue theo kiểu hàng đợi.

```text
Publisher: 1 event
Exchange: fanout to 10 distinct quorum queues
Each queue: 3 replica members

= 10 logical queue copies/entries,
  each replicated under its own quorum queue protocol.
```

Không nên diễn giải “1 × 10 × 3 = chính xác 30 bản body vật lý độc lập trên disk”: cấu trúc log, page cache và network implementation có tối ưu riêng. Nhưng việc route tới nhiều quorum queues **thực sự tăng** tổng ghi/replication và có thể làm confirm latency dài hơn.

RabbitMQ docs lưu ý **quorum queues không phải lựa chọn tối ưu cho large fanouts**, và stream/partitioned streams đôi khi phù hợp hơn nếu cần nhiều nhóm độc lập đọc lại cùng một luồng dữ liệu.

### Quyết định theo nhu cầu nghiệp vụ

| Nhu cầu | Gợi ý kiến trúc |
| --- | --- |
| Một work queue, nhiều competing consumers | Một durable/quorum queue, không cần fanout |
| Một event cho vài hệ thống độc lập | Topic/direct với vài queues |
| Một event cho hàng trăm subscribers có replay | Đánh giá RabbitMQ Streams/superstreams hoặc event log |
| Mỗi consumer cần backlog độc lập và DLQ riêng | Queues riêng có chủ đích, dự toán fanout thật |
| Hàng nghìn recipients nhưng không cần broker queue từng người | Application fanout/notification service, partitioning hoặc stream model |

Tối ưu hiệu năng **không nên bỏ quyền nhận sự kiện của một downstream** khi business contract đòi nó; trước tiên làm rõ số consumer groups cần thiết.

## 21. Binding metadata và overhead khi thay đổi topology

Không chỉ routing một publish; **khai báo/binding churn** cũng tốn CPU và làm metadata thay đổi trên broker:

- `exchangeDeclare`/`queueDeclare`/`queueBind` tạo hoặc xác minh topology.
- Cluster phải quản lý metadata changes; cách lưu/replicate phụ thuộc metadata store/version.
- Quá nhiều auto-delete/exclusive queues có thể gây churn ở peak traffic.
- Management UI/API listing bindings hoặc export definitions có thể trở nên chậm và nặng.
- Operator/CI import definitions liên tục có thể tăng khối lượng control-plane.
- Một user được cấp `configure` quá rộng có thể vô tình tạo ra rất nhiều bindings.

**Đừng viết code tự tạo một binding mới cho mỗi message**. Nếu routing key có cấu trúc ổn định như `orders.region.event`, có thể dùng vài pattern bindings thay vì hàng nghìn binding keys cụ thể.

### Đừng nhầm binding arguments với message headers

Binding của headers exchange có field table arguments riêng. Thay binding arguments nghĩa là **thay topology**, không phải thêm metadata cho một message. Điều này ảnh hưởng quyền `configure`, quá trình audit/drift, reload và chi phí matching cho những publishes tiếp theo.

## 22. Benchmark đúng phải cô lập ba biến

Nếu thay body size từ 1 KiB lên 1 MiB, đồng thời tăng headers từ 3 lên 100 và số queue nhận từ 1 lên 50, throughput giảm không cho biết **biến nào là nguyên nhân chính**.

Thiết kế benchmark theo từng chiều:

| Nhóm | Biến thay đổi | Các biến giữ cố định | Mục tiêu |
| --- | --- | --- | --- |
| **A: Body** | 256 B, 4 KiB, 64 KiB, 1 MiB | Headers ít, 1 binding, 1 destination | Đo byte-driven bottleneck |
| **B: Header** | 0, 5, 30, 100 entries | Body 4 KiB, 1 queue đích, cùng exchange | Đo metadata size/encoding |
| **C: Header bytes** | 10×16 B, 10×1 KiB, 10×8 KiB | Body 4 KiB, 10 headers | Tách size khỏi count |
| **D: Bindings** | 1, 10, 100, 1.000 bindings | Body 4 KiB, headers cố định, **1 matched queue** | Đo routing/index/metadata |
| **E: Fanout** | 1, 5, 20, 100 matched queues | 4 KiB, 5 headers, exchange cố định | Đo destination amplification |
| **F: Exchange type** | direct, topic, fanout, headers | Cùng payload, destinations, publish rate | So sánh routing mechanism |
| **G: Queue type** | classic vs quorum 3 replicas | Cùng payload/topology, confirms/ACK | Đo persistence/replication |
| **H: Combined** | 64 KiB + 30 headers + 20 destinations | Mô phỏng production | Kiểm chứng interaction |

Dùng **lab/performance cluster riêng**, không tạo 100 queues hay 1.000 bindings trên production để “thử nhanh”.

### Những biến môi trường cần khóa

- RabbitMQ version/Erlang version và plugin list.
- Queue type, durability, replicas, TTL, max-length/overflow.
- Disk/volume type, IOPS, filesystem, CPU/memory limits, network RTT và TLS.
- Publisher count, confirm strategy, in-flight limit.
- Consumer count, prefetch và ACK mode; consumer processing delay.
- Message content distribution và compressibility.
- Warm-up time, sample duration, load-shaping, iteration count.
- Existing backlog, leader placements và node health.

Nếu không khóa các biến này, benchmark có thể đo **cache hit, GC, disk flush hoặc failover** chứ không đo body/headers/bindings.

## 23. RabbitMQ PerfTest: đo baseline body size

RabbitMQ có công cụ **PerfTest**; tài liệu chính thức dùng `--size/-s`, `--rate/-r`, `--producers/-x`, `--consumers/-y` và options cho confirms, message properties.

Ví dụ **lệnh tham khảo** dùng jar PerfTest đã cài trong môi trường lab:

```bash
# 1 publisher, 1 consumer; 4 KiB payload, 120 giây.
# -p bật publisher confirms theo PerfTest phiên bản hỗ trợ.
java -jar perf-test.jar \
  -x 1 -y 1 \
  -u "perf.body.4k" \
  -s 4096 \
  -z 120 \
  -p \
  -f persistent \
  --id "body-4k"

# Body 64 KiB, các yếu tố còn lại tương tự.
java -jar perf-test.jar \
  -x 1 -y 1 \
  -u "perf.body.64k" \
  -s 65536 \
  -z 120 \
  -p \
  -f persistent \
  --id "body-64k"
```

Tùy PerfTest version, xác minh các flags qua `java -jar perf-test.jar --help`. **Dùng queue riêng hoặc dọn/đưa queue về cùng baseline** trước mỗi phép thử; chạy trên cùng queue chứa backlog cũ làm sai latency/throughput.

**PerfTest mặc định không giống mọi workload production**. Nhiều bài test dùng một queue, payload tổng hợp và consumer không thực hiện DB transaction, nên cho kết quả cao hơn thực tế. Để đo pipeline nghiệp vụ cần thêm Spring consumer benchmark và persistence/ACK semantics đúng.

### Test headers bằng message properties

PerfTest hỗ trợ `--message-properties`:

```bash
java -jar perf-test.jar \
  -x 1 -y 1 -u "perf.headers.small" \
  -s 4096 -z 120 -p -f persistent \
  --message-properties "contentType=application/json,headerA=valueA,headerB=valueB" \
  --id "headers-small"
```

Nếu cần 100 headers/nested tables hoặc muốn đo **encoded header sizes chính xác**, nên dùng custom Java producer với cùng pattern và log **chỉ số kích thước**, không log payload/secrets. Đừng so PerfTest minimal headers với Spring Boot JSON message converter có hàng chục headers mà coi là cùng workload.

### Test tốc độ giới hạn

```bash
# Rate-limited to reduce risk and compare latency at fixed offered load.
java -jar perf-test.jar \
  -x 1 -y 1 -u "perf.rate.1" \
  -s 4096 -r 500 -z 120 -p \
  --id "rate-500"
```

Nếu producer không đạt offered rate do CPU, cần ghi **actual publish rate**, không chỉ target rate.

## 24. Java benchmark producer điều khiển body/header size

Để đo ảnh hưởng của headers khi cố định body, có thể dùng RabbitMQ Java client.

**Điều kiện:** exchange `perf.direct` (type direct) và queue `perf.q` được tạo và bind `perf.q` với routing key `bench` từ trước; URI AMQPS được inject qua secret. Dùng queue test, không phải queue nghiệp vụ.

```java
package com.example.perf;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

public final class SizeHeaderBenchmark {

    public static void main(String[] args) throws Exception {
        int bodySize = Integer.parseInt(args[0]);        // e.g. 4096
        int headerCount = Integer.parseInt(args[1]);     // e.g. 20
        int headerValueBytes = Integer.parseInt(args[2]); // e.g. 64
        int messages = Integer.parseInt(args[3]);        // e.g. 10000

        if (bodySize < 1 || bodySize > 1024 * 1024
                || headerCount < 0 || headerCount > 100
                || headerValueBytes < 0 || headerValueBytes > 8192
                || messages < 1 || messages > 100_000) {
            throw new IllegalArgumentException("Lab limits exceeded");
        }

        String uri = System.getenv("PERF_AMQP_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalStateException(
                    "Use secret-backed PERF_AMQP_URI with amqps://");
        }

        byte[] body = new byte[bodySize];
        Arrays.fill(body, (byte) 'x'); // Highly compressible lab payload.

        Map<String, Object> headers = new LinkedHashMap<>();
        String value = "x".repeat(headerValueBytes);
        for (int i = 0; i < headerCount; i++) {
            headers.put("h-" + i, value);
        }

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/octet-stream")
                .headers(headers)
                .build();

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection connection = factory.newConnection("size-header-lab");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            long start = System.nanoTime();

            for (int i = 1; i <= messages; i++) {
                // Destination is predeclared; production must also handle
                // mandatory returns and correlation IDs.
                channel.basicPublish(
                        "perf.direct", "bench", false, props, body);

                // Batch confirms instead of waiting on every publish.
                if (i % 500 == 0) {
                    channel.waitForConfirmsOrDie(10_000L);
                }
            }
            channel.waitForConfirmsOrDie(10_000L);

            double seconds = (System.nanoTime() - start) / 1e9;
            System.out.printf(
                    "body=%d headers=%d valueBytes=%d published=%d secs=%.3f rate=%.1f/s%n",
                    bodySize, headerCount, headerValueBytes,
                    messages, seconds, messages / seconds);
        }
    }

    private SizeHeaderBenchmark() {}
}
```

**Giới hạn của code:**

- Đây là **demo lab một publisher**; nó chỉ đo tốc độ publish/confirm theo batch, không đo p95/p99 per-message, total CPU, network hoặc business completion.
- Một byte body lặp `x` là **payload dễ nén**; nếu so với JSON/random bytes cần thêm các body types thực tế.
- `mandatory=false` chỉ đơn giản hóa ví dụ benchmark; production phải dùng `mandatory=true` và xử lý returned messages để xác minh routing.
- Không nên dùng cùng `AMQP.BasicProperties` cho mọi message nghiệp vụ nếu cần `messageId` riêng; benchmark size này cố định properties để cô lập variables.
- Không log AMQP URI vì có thể chứa credential; certificate chain/hostname phải được xác minh đúng.
- Các queues/exchanges tồn tại trước test; publisher không tạo topology trong timing loop.
- Nếu broker bị memory/disk alarm hoặc consumer drain chậm, kết quả đo có thể phản ánh backpressure, không chỉ header processing.
- Producer confirms đảm bảo một khía cạnh data safety; không tắt chỉ để khoe throughput khi so với pipeline cần confirms.

## 25. Spring AMQP: đo serialized bytes trước khi publish

Trong Spring Boot, `RabbitTemplate.convertAndSend` phụ thuộc `MessageConverter`. Một object Java có thể nhỏ trong heap nhưng JSON serialization làm body lớn; cũng có thể có extra headers do converter, tracing hoặc custom `MessagePostProcessor`.

Cấu hình Spring Boot minh họa:

```yaml
spring:
  rabbitmq:
    addresses: mq1.internal:5671,mq2.internal:5671,mq3.internal:5671
    virtual-host: perf
    username: perf_producer
    password: ${RABBITMQ_PERF_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đừng lưu mật khẩu trong Git; cấp từ secret manager. Nếu sử dụng JSON converter, kiểm thử version/schema compatibility và mọi custom headers mà Spring/framework thêm.

### Producer gửi body đã được serialize

```java
package com.example.perf;

import java.util.Map;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SizedEventPublisher {

    private final RabbitTemplate template;

    public SizedEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(byte[] payload, String eventId,
                     String tenant, String schemaVersion) {

        if (payload == null || payload.length > 256 * 1024) {
            throw new IllegalArgumentException("Payload exceeds application budget");
        }

        MessageProperties properties = new MessageProperties();
        properties.setContentType("application/json");
        properties.setContentEncoding("utf-8");
        properties.setDeliveryMode(
                org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(eventId);

        properties.setHeader("tenant", tenant);
        properties.setHeader("schema-version", schemaVersion);
        properties.setHeader("trace-id", UUID.randomUUID().toString());

        Message message = new Message(payload, properties);
        template.send("perf.direct", "bench", message);

        // Sending returns before asynchronous publisher confirm.
        // Outbox + correlation/confirm callbacks are needed for reliability.
    }
}
```

**Lưu ý:** trace ID ở ví dụ là một ID kỹ thuật cho lần publish; production nên propagate trace context chuẩn thay vì phát UUID tùy ý ở mỗi bước. **Không** dùng trace ID làm event ID dedup. `RabbitTemplate.send` trả về không chứng minh message đã được broker confirm hoặc route; phải theo dõi correlated confirms/returns nếu yêu cầu reliability.

### Consumer đo xử lý thực

```java
package com.example.perf;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SizedEventListener {

    private final EventProcessor processor;
    private final MeterRegistry meters;

    public SizedEventListener(EventProcessor processor, MeterRegistry meters) {
        this.processor = processor;
        this.meters = meters;
    }

    @RabbitListener(queues = "perf.q")
    public void handle(Message message) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "failure";

        try {
            // Business layer validates schema and commits idempotently.
            processor.processOnce(message.getBody(),
                    message.getMessageProperties().getMessageId());
            outcome = "success";
        } finally {
            sample.stop(Timer.builder("app.rabbitmq.processing.duration")
                    .tag("queue", "perf.q")
                    .tag("outcome", outcome)
                    .register(meters));
            meters.summary("app.rabbitmq.body.bytes",
                    "queue", "perf.q").record(message.getBody().length);
        }

        // Spring AUTO acknowledgement happens after this synchronous
        // listener returns successfully. Exceptions must propagate.
    }
}
```

`EventProcessor` là interface nghiệp vụ do dự án tự định nghĩa. Với `@Transactional`, đảm bảo transaction hoàn tất trước khi listener return. Khi lỗi phải propagate để Spring NACK/retry/DLQ theo chính sách đã thiết kế; đừng nuốt exception rồi ACK.

**Metric labels:** không dùng eventId/customerId/routing key động làm tag Prometheus; chỉ dùng các nhãn low-cardinality như queue/service/outcome. Body size là **giá trị histogram/summary**, không phải label `body_size=65536` gây thêm series theo từng payload.

## 26. Message size và consumer prefetch/ACK

Với AMQP manual acknowledgements, consumer có thể giữ `prefetch` messages chưa ACK. Khi body lớn:

```text
Unacked in-flight payload upper-order estimate:
    consumers × prefetch × average_body_bytes

Example:
    10 consumers × prefetch 50 × 256 KiB
    = 125 MiB of logical in-flight body data.
```

Đây là **khối lượng logical data in-flight**, không phải bộ nhớ heap chính xác: client library dispatch, copying, protocol buffers, streaming, message concurrency và network buffers sẽ làm RAM thực khác. Tuy nhiên nó giúp thấy vì sao **prefetch=1.000 có thể nguy hiểm** với body 1 MiB.

Một consumer chỉ xử lý đồng bộ một event tại một thời điểm nhưng prefetch=500 có thể **giữ hàng trăm bodies trong client/broker in-flight state**, làm GC và redelivery burst tăng khi consumer chết.

### Tuning có chủ đích

| Loại payload | Prefetch khởi điểm gợi ý để đo | Cần quan sát |
| --- | --- | --- |
| Vài trăm bytes | 20–100 | Throughput, ACK latency, CPU |
| 4–32 KiB | 10–50 | Heap, unacked bytes, p95 latency |
| 256 KiB–1 MiB | 1–10 | GC, network, memory, large redelivery |
| Workload I/O-bound lâu | Phụ thuộc concurrency và DB pool | In-flight, deadline, downstream saturation |

Các con số chỉ là **kịch bản benchmark**, không phải RabbitMQ defaults hay khuyến nghị áp dụng chung. Trong Spring AMQP, `prefetch` khác `concurrency`: tăng prefetch không tự tạo nhiều threads thực thi.

### Đừng ACK sớm để giải phóng bộ nhớ

Nếu consumer ACK trước khi ghi DB, message có thể mất khỏi queue khi app crash sau ACK. Hãy ACK **sau business commit**, dùng streaming/limited buffering, kiểm soát concurrency và thiết kế payload hợp lý. Publisher confirms, consumer ACK, idempotency không được hy sinh chỉ để đạt số msg/s đẹp.

## 27. Binding cardinality và quản trị tài nguyên

Một dấu hiệu xấu là số bindings tăng theo request/tenant/session mà không được dọn. Điều này ảnh hưởng:

- **Topology metadata size**.
- Thời gian khai báo/xóa resources và export definitions.
- Match lookup khi routing, tùy exchange type/shape.
- Management HTTP API trả về danh sách bindings rất lớn.
- Số queues/consumers liên quan và chi phí đăng ký.
- Quyền `configure`, quota và nguy cơ lộ thông tin giữa tenants.

### Policy thiết kế để tránh binding explosion

- Định nghĩa routing key theo **loại event/region/service** ổn định.
- Không bind queue riêng cho mỗi event ID.
- Dùng một nhóm queues hoặc sharding theo aggregate ID khi workload cho phép.
- Thiết lập lifecycle owner/TTL cho temporary queues phù hợp; tránh auto-delete churn ở peak.
- Giới hạn quyền cấu hình topology cho provisioner, runtime service chỉ có write/read.
- Theo dõi bindings/queues count và tốc độ thay đổi, không chỉ message throughput.
- Dùng IaC/definitions versioned để phát hiện drift; review changes tăng fanout.
- Giữ hợp đồng consumer rõ: mỗi queue đích có mục tiêu và SLA cụ thể.

**Hạn chế binding không đồng nghĩa giảm tất cả queues một cách máy móc**. Nếu nhiều subscriber phải giữ backlog độc lập, số queue là yêu cầu nghiệp vụ; cần capacity planning/kiến trúc thay vì xoá queue.

## 28. Đo tác động của headers đối với routing đúng cách

Một test có **headers exchange** phải giữ cùng kết quả routing khi thay headers:

```text
Test H1:
  10 headers, 100 bindings
  matching destination queues = 1

Test H2:
  100 headers, 100 bindings
  matching destination queues = 1
```

Nếu H2 vô tình làm 50 queues khác match, thông lượng giảm có thể do **fanout**, không phải chỉ header parsing.

Tương tự khi tăng số binding:

```text
Test B1:
  10 bindings; 1 queue matched

Test B2:
  1,000 bindings; still 1 queue matched
```

Cần tạo binding patterns sao cho phần lớn **không match**, nhưng vẫn có cùng một routing key match queue chính. Sau đó thêm test riêng tăng distinct matched queues để đo fanout.

### Với header exchange, dùng type ổn định

Trong AMQP field table, string `"42"` có thể khác integer `42`; việc match cần hiểu type/value. Hãy ghi lại encoded header types/values và giữ hằng số giữa benchmark runs. Tránh thêm header test `x-match` vào message nếu đó thực ra là **binding argument**; nội dung `x-match` thường được khai báo ở binding.

## 29. Phân phối tải và độ trễ publisher confirm

Publisher confirm là một phần của reliability khi message vào queue durable/quorum. Thời gian confirm chịu tác động bởi:

- Queue type, replicated quorum và disk flush/log.
- Body/header bytes phải được truyền/ghi.
- Số queue đích nhận message và độ tải từng queue.
- Broker CPU, network latency, disk IOPS và alarms.
- Publisher in-flight count, confirm batching/asynchronous callbacks.
- Resource flow control, connection/channel churn.

Ví dụ:

```text
Scenario A: body 1 KiB, 1 quorum queue -> confirm p99 = t_A
Scenario B: body 64 KiB, 1 quorum queue -> confirm p99 = t_B
Scenario C: body 64 KiB, 10 quorum queues -> confirm p99 = t_C

Không có kết quả định trước rằng t_C = 10 × t_B.
Phải đo histogram và xác nhận cùng broker load/conditions.
```

Khi một quorum queue trong số các queue đích mất majority, broker có thể không xác nhận publish bình thường theo semantics của publish/queue. Đừng phân tích message size khi cluster đang có partition hoặc resource alarm mà chưa phân biệt các vấn đề này.

### Không tắt confirms để “tối ưu”

Tài liệu RabbitMQ nêu cách **publisher confirms bất đồng bộ/streaming** thường đạt throughput tốt hơn nhiều so với chờ confirm đồng bộ **sau từng message** mà vẫn giữ cơ chế xác nhận. Việc chờ xác nhận per message là hình thức dễ gây throughput thấp vì bị giới hạn RTT.

Đối với ứng dụng Spring, dùng correlated publisher confirms và bounded in-flight, outbox để retry khi confirm `IN_DOUBT`. Không coi mất confirm là chắc chắn chưa publish; consumer phải idempotent.

## 30. Các metric giúp tách ba nguyên nhân

| Metric/quan sát | Nguồn | Cho biết |
| --- | --- | --- |
| Publish/confirm rate và latency p50/p95/p99 | Java/Spring publisher | Producer bị chậm ở serialization, network hay broker confirm? |
| Body bytes histogram, header count/bytes | App instrumentation | Payload thật thay đổi như thế nào? |
| Ingress/egress bytes per node/connection | RabbitMQ/OS | Có bị network bandwidth giới hạn? |
| Queue `messages_ready`/`unacked` | RabbitMQ | Queue chờ xử lý hay consumers giữ in-flight? |
| Queue bytes ready/unacked | Management/API nếu supported | Backlog theo bytes |
| Queue consumers và ACK rate | RabbitMQ | Consumer có theo kịp không? |
| Queue leader/replica count và quorum state | RabbitMQ | Replication overhead/availability |
| Disk write bytes/IOPS/latency | OS/volume metrics | Storage bottleneck |
| Node memory breakdown / GC | RabbitMQ/Erlang | Metadata/buffers pressure |
| JVM heap/GC/CPU của producer/consumer | Micrometer/JVM | Serialize/deserialize/headers overhead |
| Routing fanout (matched queues) | App topology inventory/test | Có bao nhiêu đích nhận mỗi publish? |
| Exchange/binding counts và churn | Definitions/Management API | Control-plane growth |
| `basic.return`, publisher NACK, `IN_DOUBT` | Java/Spring publisher | Routing hoặc data-safety failures |
| Retry/DLQ arrivals, redelivery rate | Broker + app | Byte amplification do xử lý lại |

**Không giả định exporter RabbitMQ có sẵn metric tên “header_bytes” hoặc “matched_destinations_per_publish”**. Những chỉ số này thường phải instrument ở producer, test harness hoặc lấy từ topology inventory. Nếu gắn routing key hoặc event ID vào Prometheus label, cardinality có thể tăng không kiểm soát.

### RabbitMQ CLI/HTTP API

```bash
# Lệnh read-only, chạy trên node lab với quyền phù hợp.
rabbitmqctl list_exchanges -p perf name type durable

rabbitmqctl list_bindings -p perf \
  source_name destination_name destination_kind routing_key

rabbitmqctl list_queues -p perf \
  name type consumers messages_ready messages_unacknowledged messages

rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q status
```

Số field CLI có thể khác theo version; xem `rabbitmqctl help list_bindings`/`help list_queues` nếu field không được hỗ trợ. Đừng xuất toàn bộ binding list 1 triệu dòng vào hệ thống log production; dùng Management API có lọc/pagination hoặc tool inventory phù hợp.

HTTP API hữu ích:

```text
GET /api/queues/{vhost}/{name}
GET /api/exchanges/{vhost}
GET /api/bindings/{vhost}
GET /api/overview
```

API có authentication/authorization riêng, tránh đưa credentials vào URL hoặc curl arguments. Management HTTP API thống kê có thể tốn tài nguyên ở cluster lớn; không poll sâu mỗi giây.

## 31. Prometheus/Grafana: bytes rate, backlog và p99

RabbitMQ Prometheus plugin thường dùng `15692`; các detailed metric families phải được chọn nếu cần per-queue values:

```text
GET /metrics/detailed?vhost=perf&family=queue_coarse_metrics&family=queue_consumer_count
```

Một dashboard tối thiểu:

1. **Msg/s:** publish, confirmed, ACK, redelivery, per queue.
2. **MiB/s:** ingress/egress bytes từ OS/network và app histograms.
3. **Latency:** publisher confirm p95/p99, consumer processing p95/p99.
4. **Backlog:** queue ready/unacked, bytes và oldest message age.
5. **Memory/disk:** RabbitMQ memory breakdown, disk I/O, alarms, JVM heap.
6. **Topology:** bindings count, distinct matched queues, exchange type changes.
7. **Failure:** returns, NACKs, in-doubt, retry/DLQ, queue quorum state.

### Ví dụ PromQL cho ready count

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_messages_ready{
    cluster="perf-test",
    vhost="perf"
  }
)
```

Nếu scrape nhiều nodes, **không cộng các gauges theo queue một cách mù quáng**; phải biết metric ownership/leader semantics. `max by` trong ví dụ giúp tránh cộng trùng khi một queue xuất hiện ở nhiều nodes, nhưng vẫn cần xử lý stale series/leader movement theo version.

### Ví dụ app metric body size

Ứng dụng có thể xuất histogram `app_rabbitmq_body_bytes` (custom). Để đo average body size từ cumulative sum/count:

```promql
sum(rate(app_rabbitmq_body_bytes_sum{service="order-producer"}[5m]))
/
clamp_min(
  sum(rate(app_rabbitmq_body_bytes_count{service="order-producer"}[5m])),
  0.001
)
```

Đây là metric **tự triển khai**, không có sẵn trong RabbitMQ. Đo **bytes thực trước publish**; nếu có compression, xuất raw và wire body size riêng.

### Không alert chỉ vì body tăng một lần

Một batch xuất báo cáo có thể hợp lệ khi body lớn hơn nhiều. Cảnh báo hữu ích hơn nếu:

- p99 confirm latency vượt SLO và ingress bytes tăng.
- `queue_message_bytes` tăng cùng disk free giảm.
- Consumer p99 deserialize tăng, ACK rate giảm.
- New binding rollout làm fanout destinations tăng đột ngột.
- Một service publish message vượt business payload limit.

Threshold phải dựa theo workload và tier; không dựa vào “RabbitMQ luôn nên gửi body 1 KiB” — không có giới hạn kiến trúc phổ quát như vậy.

## 32. Kết quả benchmark cần trình bày thế nào?

Một bảng kết quả **mẫu để điền**, không phải số đo thực:

| Run | Body bytes | Header entries/bytes | Bindings | Queues matched | Publish rate | Confirm p99 | Disk write | CPU |
| --- | ---: | --- | ---: | ---: | --- | --- | --- | --- |
| A1 | 1.024 | 3 / đo thực | 1 | 1 | _đo_ | _đo_ | _đo_ | _đo_ |
| A2 | 65.536 | 3 / đo thực | 1 | 1 | _đo_ | _đo_ | _đo_ | _đo_ |
| B1 | 4.096 | 5 / đo thực | 1 | 1 | _đo_ | _đo_ | _đo_ | _đo_ |
| B2 | 4.096 | 100 / đo thực | 1 | 1 | _đo_ | _đo_ | _đo_ | _đo_ |
| C1 | 4.096 | 5 / đo thực | 10 | 1 | _đo_ | _đo_ | _đo_ | _đo_ |
| C2 | 4.096 | 5 / đo thực | 1.000 | 1 | _đo_ | _đo_ | _đo_ | _đo_ |
| D1 | 4.096 | 5 / đo thực | 10 | 10 | _đo_ | _đo_ | _đo_ | _đo_ |
| D2 | 4.096 | 5 / đo thực | 100 | 100 | _đo_ | _đo_ | _đo_ | _đo_ |

Bổ sung:

- Version RabbitMQ/Erlang và client.
- Queue type/replicas và confirms/ACK mode.
- Offered rate/actual rate, payload encoding/compressibility.
- Warm-up, test duration, iterations và độ biến động.
- p95/p99, not just average; error/return/timeout counts.
- Network RTT/bandwidth, disk latency, CPU/heap/GC.
- Queue backlog delta và age, số unacked, drain throughput.
- Cấu hình TLS và khác biệt giữa producer/consumer placement.

### Cách kết luận có trách nhiệm

Không ghi “RabbitMQ xử lý 1.000 bindings chậm gấp 5 lần” nếu một run có 1 destination, run kia có 50 destinations. Phải chỉ ra **biến nào giữ nguyên**, sự khác nhau có ý nghĩa thống kê/độ lặp và liệu nguyên nhân là routing matching, fanout hay consumer bottleneck.

## 33. Anti-pattern và cách cải thiện

| Anti-pattern | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gửi file 20 MiB vào event queue | Chạm message limit, đĩa/mạng/GC tăng | Object reference + checksum + retention |
| Nghĩ `frame_max=128KiB` là trần body | Chẩn đoán sai | Phân biệt message limit và frame fragmentation |
| Tăng `max_message_size` lên 512 MiB để tránh thiết kế lại | Tăng rủi ro DoS/OOM/latency | Đặt business cap, kiểm thử tải |
| Dùng `json.length()` thay byte length | Sai với UTF-8 | Đo `byte[].length` |
| Serialize toàn aggregate thay event nhỏ | Thừa bytes, privacy leakage | Event contract tối thiểu, versioned schema |
| Đưa token/password vào headers | Lộ credential qua DLQ/tracing | Allowlist, secret handling |
| Đưa stack trace và retry history lớn vào headers | Header table phình | Ghi vào log/store riêng, giữ ID |
| Dùng header exchange cho routing chỉ cần eventType | Chi phí routing phức tạp | Direct/topic nếu semantics phù hợp |
| Dùng pattern `#` vô tình ở nhiều queues | Fanout lớn không chủ đích | Review match cardinality |
| Nghĩ 1.000 bindings nghĩa 1.000 message copies | Dự toán sai | Đếm distinct matched destinations |
| Nghĩ hai bindings tới cùng queue tạo hai deliveries | Hiểu sai routing | Một publish route tới queue theo semantics dedup |
| Tạo/delete binding cho từng request | Metadata churn | Stable binding keys/partitioning |
| Không tính quorum replicas khi fanout | Dự toán disk/replication thiếu | Plan per-queue members và I/O |
| Tăng prefetch rất cao với body lớn | Unacked bytes/heap/GC tăng | Prefetch hữu hạn theo payload |
| Dùng AMQP autoAck để đạt benchmark đẹp | Có thể mất message khi consumer chết | ACK sau business commit |
| Tắt publisher confirms khi đo rồi đem số liệu làm SLO | Benchmark không tương đương production | Confirms strategy giống production |
| So benchmark classic với quorum mà không ghi type | Kết luận sai | Ghi topology/replicas/persistence |
| Không xử lý mandatory return | Publish confirm có thể không route | Validate topology/returns |
| Nén mọi body nhỏ | CPU/latency tăng, ratio kém | Chỉ nén khi đo có lợi |
| Nén nhưng consumer không hỗ trợ `content_encoding` | Deserialize fail, DLQ tăng | Schema/encoding contract |
| Dùng số messages, bỏ qua queue bytes | Không thấy disk budget | Theo dõi ready/unacked bytes và disk |
| Chỉ đo msg/s, không đo MiB/s/p99 | Bỏ qua nút thắt network/storage | Multi-dimensional dashboard |
| Benchmark cùng queue có backlog cũ | Kết quả không tái lập | Isolated workloads/baseline |
| Dùng user app có `configure=.*` tạo mọi binding | Topology drift và security risk | Provisioning identity riêng |
| Không đo body/header distributions | Trung bình che message cực lớn | p50/p95/p99 size histograms |
| Queue size giảm nhưng DLQ tăng | Đánh giá sai hiệu năng nghiệp vụ | Business completion/retry metrics |

## 34. Bài thực hành tổng hợp: đo body, headers và bindings độc lập

**Bối cảnh:** dựng môi trường RabbitMQ test gồm exchange `perf.direct`, `perf.topic`, `perf.headers` và các queues tách biệt. Dùng producer Java/PerfTest và Spring AMQP consumers. Các phép thử **không được tạo tải trên production**.

### Phần A — Chuẩn bị

1. Ghi version RabbitMQ, Java client, Spring Boot và loại queue được dùng.
2. Cấu hình AMQPS, tài khoản riêng, giới hạn test throughput để không ảnh hưởng hệ thống khác.
3. Tạo vhost `perf` và topology bằng provisioner; producer không cần `configure`.
4. Khai báo 1 queue classic/quorum test phù hợp và 1 binding baseline.
5. Bật publisher confirms/mandatory returns và manual ACK hoặc Spring AUTO đúng contract.
6. Chuẩn bị Prometheus/Grafana/OS metrics và Micrometer application histograms.
7. Lưu test run ID, payload encoding và source code version.

### Phần B — Thay body size

1. Giữ 1 queue, cùng headers và binding.
2. Gửi 256 B, 4 KiB, 64 KiB, 1 MiB; mỗi run có warm-up và thời gian đo giống nhau.
3. Đo actual publish msg/s, MiB/s, confirm p99, CPU, disk và backlog age.
4. Lặp lại với body giống JSON thật, random/incompressible và highly compressible.
5. Kiểm tra `max_message_size` rejection trong lab bằng một message quá giới hạn ứng dụng, không làm thay đổi broker global limit bừa bãi.
6. Kết luận giới hạn do network/serialization/storage hay queue process.

### Phần C — Thay headers

1. Cố định body 4 KiB, 1 queue nhận.
2. Thử 0, 5, 30, 100 headers với value 32–128 B; quan sát encoded size.
3. Giữ số entry = 10 nhưng thay mỗi value 16 B, 1 KiB, 8 KiB.
4. Đo heap allocations, producer encode CPU, broker memory/confirm latency.
5. Kiểm chứng consumer vẫn deserialize đúng khi thêm custom headers.
6. Test security: có thể phát hiện/chặn headers chứa token hoặc dữ liệu nhạy cảm trước khi publish.

### Phần D — Thay số binding nhưng không thay số queue nhận

1. Tạo topic exchange và 1 destination queue `perf.route.q`.
2. Tạo 1, 10, 100, 1.000 binding rules theo patterns đã định.
3. Bảo đảm cùng một routing key chỉ match **một distinct queue** trong mọi run.
4. Đo throughput và routing CPU; ghi thời gian startup/topology provisioning riêng.
5. So sánh pattern wildcard hẹp/rộng với cùng matched queues để hiểu shape.
6. Không đồng thời thêm 1.000 queues ở bước này.

### Phần E — Thay fanout destination count

1. Giữ body và headers không đổi.
2. Tạo fanout exchange có 1, 5, 20, 100 **distinct queues**.
3. Với một số runs, dùng classic queues; runs khác dùng quorum 3 replicas, nếu hạ tầng cho phép.
4. Đo publish confirm latency, disk writes, queue ingress bytes, consumer aggregate egress.
5. So sánh chi phí per-message và tổng replica pressure.
6. Ghi rõ bottleneck: exchange routing, queue persistence, consumers hay network.

### Phần F — Compression và object reference

1. Dùng body JSON ~256 KiB compressible và JPEG 256 KiB ít compressible.
2. So compressed/uncompressed wire bytes, CPU, p99 processing, consumer success.
3. Thử object-storage reference khi body vài MiB, đo tổng end-to-end latency (RabbitMQ + fetch blob).
4. Test object expired/permission denied/checksum mismatch, bounded retry và DLQ.
5. Đề xuất threshold dựa trên số đo, không chỉ body bytes.

### Phần G — Tổng hợp và báo cáo

Báo cáo cần có:

- Biểu đồ publish rate vs body size và wire bandwidth.
- Header count **cùng encoded header bytes** vs p99.
- Binding count vs routing CPU **khi giữ matched queue count cố định**.
- Matched queue count vs disk I/O/confirm p99.
- Classic/quorum queue differences và actual replica placement.
- Producer/consumer JVM memory/GC, network, disk alarms.
- Consumer business commit rate và retry/DLQ; xác minh không mất confirmed event ngoài fault model.
- Những thay đổi đề xuất, trade-off, rollback plan và SLO.

### Tiêu chí đạt

Người học phải chứng minh rằng **byte-rate, metadata overhead và fanout routing là ba chiều tải khác nhau**, không dùng số msg/s hoặc binding count làm toàn bộ capacity plan. Mọi kết luận phải có run IDs, số liệu, biến được giữ cố định, hệ thống đo và phạm vi ứng dụng.

## 35. Câu hỏi tự kiểm tra

1. `frame_max` và `max_message_size` khác nhau thế nào?
2. Vì sao body 256 KiB có thể publish dù frame_max là 128 KiB?
3. RabbitMQ 4.4 mặc định có max message size bao nhiêu theo tài liệu?
4. Vì sao `json.length()` không phải byte length của UTF-8 payload?
5. Những bước nào trong producer→broker→consumer tăng chi phí khi body lớn?
6. Khi 1.000 msg/s có body 64 KiB, ingress body MiB/s là bao nhiêu?
7. Một message match 20 queues có làm egress body lớn hơn không?
8. Vì sao không nhân đơn giản `body × matched queues × replicas` rồi coi là bytes disk chính xác?
9. Classic queue v2 có các storage paths khác nhau theo message size không?
10. Header size có thể ảnh hưởng path lưu trữ của classic queue không?
11. Body nhỏ và 100 headers lớn có thể vẫn tạo message rất nặng vì sao?
12. Phân biệt `BasicProperties.messageId` và custom header `eventId`.
13. Headers exchange dùng `x-match=all` và `x-match=any` như thế nào?
14. Direct/topic exchange dùng routing key khác headers exchange ra sao?
15. Vì sao `*` và `#` của topic exchange không phải regex?
16. Một message khớp hai bindings đến cùng một queue có tạo hai copies trong queue không?
17. Tại sao số bindings và số distinct matched destination queues cần đo riêng?
18. Binding churn ảnh hưởng gì ngoài per-message routing?
19. Quorum queue replication ảnh hưởng thế nào tới payload lớn và fanout?
20. Khi nào nên cân nhắc RabbitMQ Streams thay nhiều quorum queues trong large fanout?
21. Gzip có luôn làm total latency thấp hơn không?
22. Consumer cần làm gì nếu `contentEncoding=gzip`?
23. Nguy cơ nào khi truyền JWT/token/PII vào message headers?
24. Tại sao tracing baggage không được tăng vô hạn?
25. Prefetch=500 khi body 1 MiB có thể gây vấn đề gì?
26. Vì sao ACK trước DB COMMIT không phải tối ưu an toàn?
27. Có thể kết luận throughput từ PerfTest một queue bằng production fanout không?
28. Để đo tác động của 1.000 bindings, cần giữ yếu tố nào cố định?
29. Để đo tác động của fanout, cần tăng yếu tố nào và giữ những gì cố định?
30. Những metric nào phân biệt producer serialization CPU với broker disk bottleneck?
31. Vì sao publisher confirm timeout không tự đồng nghĩa message bị mất?
32. `mandatory=true` và `basic.return` giúp phát hiện tình huống nào?
33. Capacity planning nên dùng msg/s, bytes/s hay cả hai?
34. Vì sao queue `messages_ready` thấp không chứng minh pipeline đã xử lý xong?
35. Một báo cáo benchmark đủ tin cậy phải ghi rõ những cấu hình nào?

## 36. Ghi nhớ

**Body size**, **header count/encoded bytes** và **binding/routing topology** tác động tới RabbitMQ theo các chiều khác nhau:

- **Body lớn:** tăng bytes serialize/parse, mạng, persistence, replication, consumer delivery và latency; cần quản lý max message size, payload contract và bytes backlog.
- **Headers nhiều/lớn:** tăng protocol field table, metadata, memory/encode/decode CPU và có thể ảnh hưởng routing khi dùng headers exchange; phải kiểm soát schema, tracing baggage và thông tin nhạy cảm.
- **Bindings nhiều:** tăng topology/routing work theo exchange type và pattern shape; **số queues thực sự được chọn** mới quyết định phần lớn fanout storage/consumer delivery. Một nghìn bindings không mặc nhiên tạo một nghìn message copies.

Đừng lấy `frame_max` làm trần message, lấy **message/s** làm thước đo capacity duy nhất, hoặc lấy `consumer ACK` làm bằng chứng xử lý đúng nghiệp vụ. Đo **bytes/s, p95/p99, broker/node disk/memory/network, actual matched queues, publisher confirms, consumer ACK/DB COMMIT**, kiểm thử các biến một cách độc lập và giữ idempotency.

Muốn tối ưu an toàn, thường bắt đầu từ **event payload gọn**, headers allowlist, topology ổn định, fanout có chủ đích, đúng queue type/replication, limits theo nghiệp vụ và benchmark có kiểm soát. Khi message quá lớn, cân nhắc **Claim Check/object reference** hoặc compression sau khi đo trade-off. Không hy sinh publisher confirms, ACK sau business commit hay an toàn dữ liệu để đạt một con số throughput đẹp.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Limits and Timeouts (max_message_size, frame_max)](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Exchanges and Bindings](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reasoning About Memory Use](https://www.rabbitmq.com/docs/memory-use)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ PerfTest — Official Guide](https://perftest.rabbitmq.com/)
- [RabbitMQ Java Client Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
