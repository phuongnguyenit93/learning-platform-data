# Dùng tham chiếu tới tệp lớn thay vì nhúng toàn bộ nội dung

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, một message thường đại diện cho **một yêu cầu xử lý** hoặc **một sự kiện nghiệp vụ**: đơn hàng đã tạo, ảnh cần tạo thumbnail, báo cáo đã sẵn sàng hay tài liệu cần quét virus. Khi công việc liên quan tới tệp PDF, ảnh, video hoặc tập dữ liệu lớn, cách triển khai trực giác là đưa toàn bộ byte của tệp vào body của message. Tuy nhiên, việc này có thể làm tăng đáng kể RAM, dung lượng đĩa, lưu lượng mạng, độ trễ xác nhận và thời gian hồi phục của broker.

Một thiết kế thường phù hợp hơn là **lưu tệp vào nơi chuyên lưu trữ dữ liệu lớn**, sau đó publish một **message nhỏ chứa tham chiếu và metadata** để consumer tự lấy nội dung khi cần. Cách này thường được gọi là *claim-check pattern*: một bên cất giữ dữ liệu lớn và trao cho bên nhận một “phiếu nhận” để truy xuất.

Bài học thuộc chương **Cấu trúc thông điệp** của module RabbitMQ: ngoài body và headers, người học cần phân biệt vai trò của exchange, queue, binding, routing, publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue và các giới hạn tải khi xử lý tệp.

## 1. Vì sao không nên nhúng tệp lớn vào RabbitMQ message?

Giả sử người dùng tải lên một tệp PDF dung lượng **20 MiB** để hệ thống xử lý. Nếu publisher đưa toàn bộ tệp vào mỗi message và gửi 1.000 công việc, riêng payload thô đã khoảng **20.000 MiB**, chưa tính metadata, lưu trữ trên đĩa, bản sao của queue hoặc việc gửi lại.

Trong khi đó, nếu message chỉ chứa `objectKey`, `sizeBytes`, `sha256`, `eventId` và thông tin nghiệp vụ, kích thước có thể chỉ vài trăm byte đến vài KiB. Nội dung 20 MiB nằm ở hệ thống lưu trữ tệp và được truyền tới consumer đúng lúc cần xử lý.

| Tiêu chí | Nhúng byte tệp vào message | Gửi tham chiếu tới tệp |
| --- | --- | --- |
| Kích thước RabbitMQ message | Tăng theo toàn bộ kích thước tệp | Chủ yếu gồm metadata, thường nhỏ |
| Tải mạng và đĩa trên broker | Có thể lớn, nhất là khi định tuyến nhiều queue/replication | Giảm dữ liệu lớn đi qua broker |
| Tài nguyên publisher/consumer | Dễ tạo buffer lớn, sao chép byte và tăng áp lực heap | Có thể upload/download theo luồng (*streaming*) |
| Định tuyến fanout | Mỗi queue đích có thể cần nhận payload lớn | Mỗi queue nhận một tham chiếu ngắn |
| Retry | Có thể phải giao lại toàn bộ payload qua broker | Retry trao tham chiếu, consumer tải lại nếu cần |
| Vòng đời dữ liệu | Buộc dữ liệu đi theo cơ chế lưu message | Có chính sách retention, versioning và kiểm soát truy cập riêng |
| Độ phức tạp | Không cần kho tệp riêng, nhưng broker chịu tải lớn | Phải quản lý hai hệ thống, quyền truy cập, dọn dẹp và nhất quán |

RabbitMQ có giới hạn kích thước message; giá trị và cơ chế cấu hình phụ thuộc phiên bản broker. **Không nên thiết kế bằng cách tăng giới hạn message tối đa** để chứa tệp tùy ý. Kể cả một message không vượt giới hạn, hàng nghìn message lớn đồng thời vẫn có thể gây áp lực RAM, đĩa, mạng và ảnh hưởng độ trễ cho những hàng đợi khác.

### Cẩn thận với Base64 trong JSON

Nếu chuyển tệp nhị phân thành Base64 rồi nhét vào JSON:

```json
{
  "eventType": "document.uploaded",
  "fileName": "report.pdf",
  "fileContentBase64": "JVBERi0xLjcKJc..."
}
```

Base64 thông thường làm kích thước phần dữ liệu nhị phân tăng khoảng **một phần ba**, chưa kể độ dài tên trường và JSON. Cách này tiện cho một số API nhỏ nhưng thường không hợp lý với tệp lớn hoặc lưu lượng cao qua message broker.

> **Nguyên tắc:** RabbitMQ phù hợp để chuyển **thông tin cần làm gì** và **tham chiếu tới dữ liệu**; object storage hoặc kho tệp được quản lý phù hợp hơn để chứa **nội dung lớn**.

## 2. Mô hình kiến trúc: object storage + RabbitMQ

Một giải pháp phổ biến sử dụng S3-compatible storage, Amazon S3, Azure Blob Storage, Google Cloud Storage hoặc hệ thống quản lý tài liệu của tổ chức. RabbitMQ vẫn phụ trách chuyển sự kiện và phân phối công việc.

```mermaid
flowchart LR
    U[Người dùng / hệ thống nguồn] --> API[Upload API]
    API -->|Upload, hoàn tất và xác minh| OS[(Object Storage)]
    API -->|Publish metadata| EX[Exchange: artifacts.events]
    EX -->|Binding: artifact.ready| Q[Queue: artifacts.process]
    Q -->|Deliver message| W[Consumer / worker]
    W -->|GET theo objectKey| OS
    W -->|Ghi kết quả xử lý| DB[(Database / kết quả)]
    W -->|ACK sau khi xử lý| Q
```

Vòng đời thông thường:

1. Publisher nhận hoặc tạo tệp, kiểm tra dữ liệu đầu vào và upload **hoàn chỉnh** tới kho tệp.
2. Kho tệp trả về thông tin đối tượng; hệ thống lưu **định danh đối tượng ổn định**, độ dài, checksum và phiên bản nếu có.
3. Publisher gửi message nhỏ đến exchange của RabbitMQ. Exchange dùng binding/routing key để chọn queue.
4. Consumer nhận message, kiểm tra schema và quyền truy cập, lấy tệp từ kho lưu trữ qua kết nối riêng.
5. Consumer xác minh tệp, thực hiện nghiệp vụ và ghi nhận trạng thái/idempotency.
6. Consumer **ack** delivery theo chính sách sau khi xử lý thành công. Tệp vẫn được lưu hoặc xóa sau đó theo **retention policy**, không phụ thuộc duy nhất vào việc queue được ack.

Ở mô hình này, dữ liệu lớn đi **qua storage**, còn RabbitMQ vận chuyển **yêu cầu xử lý**. Nếu sự kiện cần fanout đến ba dịch vụ, mỗi dịch vụ có thể có queue riêng và dùng cùng một object reference nhưng truy xuất theo quyền của mình.

### Một message nhỏ trông như thế nào?

```json
{
  "eventId": "evt-4512",
  "eventType": "artifact.ready",
  "schemaVersion": 1,
  "jobId": "job-0287",
  "storageArea": "reports",
  "objectKey": "exports/job-0287/report.pdf",
  "objectVersionId": "opaque-version-id",
  "contentType": "application/pdf",
  "sizeBytes": 20971520,
  "sha256": "0f2cb08b9cb11a9bf9b4bb141d59ebc0391f733992c9f201642903a522196c42",
  "createdAt": "2026-11-28T03:00:00Z"
}
```

Payload trên **chỉ mang tính minh họa**; checksum phải được tính từ byte thực của tệp, còn `objectVersionId` chỉ có khi storage bật versioning và thực sự cung cấp phiên bản. `storageArea` là mã logical area mà consumer được cấp quyền, không nhất thiết là tên bucket vật lý. Không nên gửi long-lived access key, mật khẩu hoặc secret trong message.

## 3. Thiết kế một tham chiếu tệp an toàn và đủ thông tin

Một tham chiếu tốt phải cho consumer biết **tệp nào**, **phiên bản nào**, **đọc bằng cách nào theo quyền của mình**, **kích thước/kiểu nội dung mong đợi** và **sự kiện nào để chống xử lý trùng**.

| Trường | Mục đích | Lưu ý |
| --- | --- | --- |
| `eventId` / `messageId` | Định danh lần phát sự kiện, hỗ trợ idempotency và tracing | Giữ ổn định khi retry cùng sự kiện |
| `jobId` / `aggregateId` | Định danh công việc hoặc thực thể nghiệp vụ | Không dùng thay cho `eventId` nếu một job có nhiều sự kiện |
| `schemaVersion` | Giúp consumer xử lý thay đổi schema tương thích | Có chính sách tiến hóa schema |
| `storageArea` | Chỉ định vùng lưu trữ logic được phép truy cập | Ánh xạ sang bucket/container qua cấu hình đáng tin cậy |
| `objectKey` | Định danh đối tượng trong storage | Khó đoán nếu cần, kiểm tra prefix/quyền, tránh đường dẫn tùy ý |
| `objectVersionId` | Gắn đúng phiên bản của object | Hữu ích khi storage hỗ trợ versioning |
| `sizeBytes` | Kiểm tra kích thước, hạn chế xử lý payload bất thường | Không tin tuyệt đối giá trị do publisher khai báo |
| `sha256` | Xác minh tính toàn vẹn nội dung | Tính trên byte gốc, không phải Base64/string URL |
| `contentType` | Gợi ý cách xử lý/kiểu tệp | Chỉ là metadata, cần kiểm chứng file signature khi quan trọng |
| `createdAt` / `retentionUntil` | Theo dõi tuổi tệp và khoảng lưu trữ | Phối hợp retention với thời gian retry/DLQ |
| `traceId` / `correlationId` | Theo dõi công việc xuyên dịch vụ | Không dùng làm chứng cứ dữ liệu đã xử lý xong |

### Tham chiếu bất biến tốt hơn tham chiếu có thể ghi đè

Giả sử message tham chiếu `uploads/latest.csv`. Nếu publisher ghi đè tệp đó trước khi consumer tải xuống, consumer có thể xử lý **phiên bản mới khác với nội dung đã phát sự kiện**. Với hệ thống bất đồng bộ, thời điểm publish và thời điểm consume có thể cách nhau vài phút hoặc vài ngày.

Chọn một trong các chiến lược:

1. **Immutable object key** theo `jobId`/UUID/content hash; không ghi đè đối tượng đã được publish.
2. **Object versioning** và lưu `versionId` trong message để tải chính xác phiên bản.
3. **Content-addressed storage** nếu phù hợp: khóa đối tượng dựa trên checksum nội dung; phải tính cả yêu cầu phân quyền và retention.

Tên tệp người dùng cung cấp như `report.pdf` nên được xem là **metadata hiển thị**, không nhất thiết là object key. Việc sinh object key an toàn tránh trùng tên, ký tự không hợp lệ và các vấn đề đường dẫn.

### Tham chiếu không đồng nghĩa URL công khai

`objectKey` là định danh; consumer sử dụng **SDK hoặc API có xác thực** để tải. URL được ký (*presigned URL*) có thể dùng khi cần cấp quyền truy cập có hạn, nhưng URL ký chính là một **bearer capability**: người có URL trong thời hạn hiệu lực có thể truy cập theo quyền đã ký.

Không nên nhúng URL ký sống quá ngắn vào message có thể nằm trong queue lâu hoặc vào DLQ: khi consumer nhận lại, URL có thể đã hết hạn. Đáng tin cậy hơn là publish **tham chiếu ổn định** và để consumer xin quyền truy cập ngắn hạn **khi cần tải**.

## 4. Đường đi của dữ liệu và độ tin cậy: hai hệ thống riêng

Lưu tệp và publish RabbitMQ là **hai thao tác trên hai hệ thống**. Một xác nhận upload thành công không có nghĩa sự kiện đã đến queue; ngược lại, publisher confirm từ RabbitMQ không chứng minh consumer đã tải được tệp.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Object Storage
    participant R as RabbitMQ
    participant C as Consumer
    P->>S: Upload object (hoàn tất)
    S-->>P: Upload thành công + objectKey/version
    P->>R: Publish metadata(eventId, objectKey)
    R-->>P: Publisher confirm
    R->>C: Deliver metadata
    C->>S: Download đúng object/version
    S-->>C: Byte tệp
    C->>C: Verify size/hash, xử lý idempotent
    C-->>R: Consumer acknowledgement
```

**Publisher confirm** trả lời câu hỏi broker đã chấp nhận publish theo bảo đảm của queue đến mức nào; **consumer acknowledgement** là xác nhận xử lý delivery. Không cơ chế nào tạo transaction nguyên tử giữa object storage, RabbitMQ và database nghiệp vụ.

### Những cửa sổ lỗi phải dự liệu

| Vị trí lỗi | Hậu quả có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| Upload lỗi giữa chừng | Tệp chưa hoàn chỉnh/không tồn tại | Không publish sự kiện thành công; retry upload an toàn, xử lý multipart upload còn dang dở |
| Upload xong nhưng publish chưa diễn ra | Có object **mồ côi**, không có message để xử lý | Lưu ý định phát sự kiện ở nguồn bền vững, có job reconciliation/cleanup |
| RabbitMQ chấp nhận message nhưng confirm bị mất | Publisher không biết publish đã thành công chưa | Retry có idempotency; tránh suy luận timeout là chưa ghi |
| Message được consume trước khi tệp có thể đọc được | Consumer gặp lỗi “not found”/tạm thời chưa sẵn sàng | Chỉ publish sau khi upload hoàn tất; retry giới hạn nếu là lỗi tạm thời |
| Consumer tải đúng tệp nhưng crash trước khi ack | Có thể download và xử lý lại | Dùng `eventId` và transaction/idempotency theo hiệu ứng nghiệp vụ |
| Object bị xóa trước khi retry hoặc DLQ replay | Message còn nhưng không lấy được nội dung | Retention phải phủ toàn bộ vòng đời xử lý/replay |
| Cùng `objectKey` bị ghi đè | Consumer có thể lấy sai dữ liệu | Dùng immutable key hoặc versionId + checksum |
| Storage lỗi kéo dài | Queue tồn đọng và retry tăng | Backoff, circuit breaker/rate limiting, DLQ và cảnh báo |

### Thứ tự đúng và giới hạn của transactional outbox

Tối thiểu, **upload phải hoàn tất trước khi publish sự kiện `artifact.ready`**. Tuy vậy vẫn còn khoảng trống “upload đã thành công nhưng tiến trình chết trước khi publish”. Với nghiệp vụ quan trọng, có thể sử dụng một bảng trạng thái/job hoặc **transactional outbox**:

1. Upload tệp thành công và lấy `objectKey`, checksum, version.
2. Trong **một transaction ở database ứng dụng**, ghi trạng thái công việc cùng một dòng outbox mô tả `artifact.ready`.
3. Outbox relay publish message đến RabbitMQ, chờ confirm và đánh dấu dòng outbox đã phát; có thể gửi lặp khi kết quả không rõ.
4. Consumer xử lý idempotent. Tiến trình reconciliation phát hiện object/job không có trạng thái hoàn tất; cleanup xử lý object mồ côi.

Outbox giúp gắn **database state** và **ý định phát message**, nhưng **không tự biến thao tác upload object storage thành một phần của transaction DB**. Cần thiết kế dọn object mồ côi nếu DB transaction thất bại sau upload và bù trừ nếu quá trình công việc bị hủy.

## 5. Ví dụ publisher Java/Spring AMQP: upload trước, publish tham chiếu sau

Giả sử dịch vụ báo cáo tạo một PDF và muốn giao việc kiểm tra nội dung cho consumer. Object storage sử dụng API tương thích Amazon S3; Spring AMQP dùng `RabbitTemplate` để publish metadata.

### 5.1. Khai báo message schema

```java
import java.io.Serializable;

public record ArtifactReady(
        String eventId,
        String jobId,
        String objectKey,
        String objectVersionId,
        String contentType,
        long sizeBytes,
        String sha256) implements Serializable {
}
```

Body này **không chứa byte của PDF**. `objectKey` trỏ đến tệp trong vùng lưu trữ mà service đã được cấp quyền đọc. Với hệ thống có nhiều loại tệp, `schemaVersion` và mã logical `storageArea` cũng nên có trong hợp đồng JSON; ví dụ Java rút gọn để tập trung vào upload/publish.

### 5.2. Upload tệp rồi gửi message

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

@Service
public class ArtifactPublicationService {
    private final S3Client storage;
    private final RabbitTemplate rabbitTemplate;
    private final String artifactBucket;
    private final FileHashService fileHashService;

    public ArtifactPublicationService(
            S3Client storage,
            RabbitTemplate rabbitTemplate,
            FileHashService fileHashService,
            @Value("${app.artifacts.bucket}") String artifactBucket) {
        this.storage = storage;
        this.rabbitTemplate = rabbitTemplate;
        this.fileHashService = fileHashService;
        this.artifactBucket = artifactBucket;
    }

    public String publishReport(Path source, String jobId) throws IOException {
        long size = Files.size(source);
        String sha256 = fileHashService.sha256(source);
        String key = "reports/" + UUID.randomUUID() + "/report.pdf";
        String eventId = UUID.randomUUID().toString();

        // Hoàn tất upload trước khi sự kiện artifact.ready được publish.
        var uploaded = storage.putObject(
                PutObjectRequest.builder()
                        .bucket(artifactBucket)
                        .key(key)
                        .contentType("application/pdf")
                        .build(),
                RequestBody.fromFile(source));

        var event = new ArtifactReady(
                eventId, jobId, key, uploaded.versionId(),
                "application/pdf", size, sha256);

        // Chỉ đưa tham chiếu và metadata lên RabbitMQ.
        rabbitTemplate.convertAndSend(
                "artifacts.events",
                "artifact.ready",
                event,
                new CorrelationData(eventId));
        return eventId;
    }
}
```

Giả định các bean `S3Client`, `RabbitTemplate`, `FileHashService` đã được cấu hình; `FileHashService.sha256(path)` phải tính **SHA-256 của byte tệp theo luồng**. `RabbitTemplate` và `@RabbitListener` cần **message converter JSON** tương thích với schema, không dựa vào việc Java record mặc nhiên luôn được chuyển thành JSON trong mọi phiên bản/cấu hình.

**Các giới hạn quan trọng của đoạn mã:**

- `storage.putObject` đồng bộ chỉ minh họa upload tệp có kích thước vừa và nằm trong giới hạn API của nhà cung cấp. Với tệp rất lớn, dùng **multipart upload/transfer manager** thích hợp và chỉ publish khi toàn bộ phiên upload đã hoàn tất. Cần dọn các multipart upload bị bỏ dở.
- Gọi `convertAndSend` **không có nghĩa đã nhận publisher confirm**. Production cần bật publisher confirms, theo dõi kết quả xác nhận và returned-message callback nếu dùng `mandatory`, đồng thời có cơ chế outbox/reconciliation khi message không được xác nhận.
- Kết quả `uploaded.versionId()` có thể `null` nếu storage không bật versioning; khi đó object key phải được coi là **bất biến**.
- Nếu upload thành công nhưng việc publish thất bại, code đơn giản này có thể để lại object mồ côi; một hệ thống quan trọng cần workflow bền vững và cleanup có kiểm soát.
- Không dùng object key hoặc file path do client cung cấp trực tiếp mà không kiểm tra quyền, định dạng và giới hạn tải.

### 5.3. Topology RabbitMQ tương ứng

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ArtifactMessagingTopology {
    @Bean
    DirectExchange artifactsExchange() {
        return new DirectExchange("artifacts.events", true, false);
    }

    @Bean
    Queue artifactProcessingQueue() {
        return QueueBuilder.durable("artifacts.process").quorum().build();
    }

    @Bean
    Binding artifactReadyBinding(
            Queue artifactProcessingQueue, DirectExchange artifactsExchange) {
        return BindingBuilder.bind(artifactProcessingQueue)
                .to(artifactsExchange)
                .with("artifact.ready");
    }
}
```

Đây là topology **quorum queue** minh họa cho công việc cần độ bền; lựa chọn loại queue và số replica phải cân nhắc khả năng tài nguyên của cluster. Sử dụng `direct exchange` với routing key `artifact.ready` là đủ cho ví dụ; không nên hiểu rằng tham chiếu tệp tác động tới cơ chế routing. Nếu cần thông báo nhiều dịch vụ, dùng queue riêng cho từng nhóm consumer phù hợp.

## 6. Ví dụ consumer Java/Spring AMQP: tải theo luồng và xác minh

Consumer nhận message nhỏ, xác minh tham chiếu thuộc vùng được phép, tải file bằng SDK có xác thực, kiểm tra kích thước/checksum rồi mới xử lý nghiệp vụ.

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;

@Component
public class ArtifactConsumer {
    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private final S3Client storage;
    private final ArtifactProcessor processor;
    private final String artifactBucket;

    public ArtifactConsumer(
            S3Client storage,
            ArtifactProcessor processor,
            @Value("${app.artifacts.bucket}") String artifactBucket) {
        this.storage = storage;
        this.processor = processor;
        this.artifactBucket = artifactBucket;
    }

    @RabbitListener(queues = "artifacts.process")
    public void onArtifactReady(ArtifactReady event)
            throws IOException, NoSuchAlgorithmException {

        if (event.objectKey() == null
                || !event.objectKey().startsWith("reports/")
                || event.sizeBytes() < 0
                || event.sizeBytes() > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid artifact reference");
        }

        var request = GetObjectRequest.builder()
                .bucket(artifactBucket)
                .key(event.objectKey());
        if (event.objectVersionId() != null
                && !event.objectVersionId().isBlank()) {
            request.versionId(event.objectVersionId());
        }

        // Tên tệp tạm do ứng dụng tạo, không lấy trực tiếp từ objectKey.
        Path temp = Files.createTempFile("rabbit-artifact-", ".bin");
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long downloaded = 0;
            try (var input = storage.getObject(request.build());
                 OutputStream output = Files.newOutputStream(temp)) {
                byte[] buf = new byte[64 * 1024];
                int n;
                while ((n = input.read(buf)) != -1) {
                    downloaded += n;
                    if (downloaded > MAX_BYTES) {
                        throw new IOException("Artifact exceeds size limit");
                    }
                    digest.update(buf, 0, n);
                    output.write(buf, 0, n);
                }
            }

            String actualHash = HexFormat.of().formatHex(digest.digest());
            if (downloaded != event.sizeBytes()
                    || !actualHash.equalsIgnoreCase(event.sha256())) {
                throw new IllegalArgumentException("Artifact integrity mismatch");
            }

            // Phải tự cài đặt idempotency / transaction nghiệp vụ tại đây.
            processor.processOnce(event.eventId(), event.jobId(), temp);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

Đoạn mã sử dụng `ArtifactProcessor` là thành phần nghiệp vụ **cần tự cài đặt**. Một triển khai thật còn phải kiểm tra schema, quyền sở hữu tài nguyên/tenant, content type thực, định dạng file và chống malware theo mức độ rủi ro. Kiểm tra prefix bằng chuỗi chỉ là ví dụ tối thiểu; **không đủ làm cơ chế ủy quyền đa tenant**. Nên ánh xạ quyền truy cập bằng cấu hình và thông tin danh tính đáng tin cậy, chẳng hạn namespace/bucket được cấp cho đúng consumer và quan hệ `jobId` với chủ sở hữu trong DB.

Ở phương thức trên, data được **stream từ storage xuống tệp tạm**, không tải toàn bộ nội dung vào heap. Giới hạn `MAX_BYTES` chặn việc ghi tệp lớn ngoài dự kiến; giá trị 100 MiB chỉ để minh họa và phải được thiết kế theo tải/đĩa thực tế. Nếu không cần lưu file tạm, consumer có thể xử lý dữ liệu trực tiếp bằng streaming API, nhưng vẫn phải kiểm tra byte count, checksum và không rò rỉ tài nguyên khi lỗi.

Khi `@RabbitListener` dùng chế độ acknowledgement tự động của Spring AMQP (`AcknowledgeMode.AUTO`), container thường ack khi phương thức hoàn tất bình thường; nếu phương thức ném ngoại lệ, việc reject/requeue/retry phụ thuộc cấu hình listener và error handler. **Không để mọi lỗi đều requeue tức thì vô hạn**: lỗi tạm thời của storage khác lỗi schema sai, checksum không khớp hoặc object bị thu hồi vĩnh viễn.

### Phân loại lỗi tải tệp

| Lỗi | Ví dụ | Cách phản ứng gợi ý |
| --- | --- | --- |
| Lỗi mạng/storage tạm thời | Timeout, `503`, throttling | Retry với backoff, jitter, giới hạn số lần và concurrency |
| Tệp chưa sẵn sàng | Upload chưa complete hoặc metadata chưa được đồng bộ theo cơ chế storage | Kiểm tra thứ tự upload/publish; retry ngắn hạn nếu kỳ vọng trạng thái tạm thời |
| Không tồn tại lâu dài | Key sai, file bị xóa, version không còn | Cách ly/DLQ và cảnh báo; đối soát với nguồn sở hữu tệp |
| Không có quyền đọc | `403`, credential sai, IAM policy thiếu | Sửa cấu hình/quyền; không retry vô hạn bằng cùng credential lỗi |
| Size/hash không khớp | Dữ liệu hỏng hoặc object bị ghi đè | Không xử lý tiếp; điều tra/quarantine và cảnh báo an toàn dữ liệu |
| Tệp quá lớn hoặc sai định dạng | Vượt giới hạn, file signature không hợp lệ | Từ chối theo chính sách nghiệp vụ, DLQ hoặc trả lỗi hữu ích |
| Consumer chết sau khi xử lý | DB đã cập nhật nhưng chưa ack RabbitMQ | Nhận lại message rồi bỏ qua hiệu ứng trùng bằng idempotency |

Không xóa object ngay khi một consumer ack. Khi exchange route tới nhiều queue, các nhóm consumer có tiến độ độc lập; một nhóm có thể cần retry sau khi nhóm khác đã hoàn tất.

## 7. Vòng đời tệp: retention, cleanup, retry và dead-letter

Điểm khó của claim-check không nằm ở cú pháp `objectKey`, mà ở câu hỏi: **tệp phải tồn tại đến khi nào?** RabbitMQ có thể giữ message đang chờ, giao lại sau lỗi, đưa vào retry queue hoặc dead-letter queue (DLQ), trong khi object storage có lifecycle policy và thời hạn truy cập riêng.

Giả sử xử lý bình thường mất vài phút, nhưng người vận hành có thể khôi phục message trong DLQ sau **ba ngày**. Nếu object storage tự xóa file sau **24 giờ**, một message còn nguyên trong DLQ vẫn trở thành vô dụng vì nội dung được tham chiếu đã biến mất.

### Thiết kế trạng thái tham chiếu

Có thể quản lý vòng đời bằng trạng thái công việc trong database:

```text
CREATED
   |
   v
UPLOADING ---> FAILED_UPLOAD
   |
   v
UPLOADED ---> EVENT_PENDING ---> PUBLISHED
                                  |
                                  v
                              PROCESSING
                              /        \
                             v          v
                         COMPLETED    RETRYABLE_ERROR
                             |          |
                             |          +--> DLQ / MANUAL_REVIEW
                             v
                    RETENTION_WINDOW
                             |
                             v
                    DELETE_ELIGIBLE
```

Đây là **workflow minh họa**, không phải state machine do RabbitMQ tự tạo. Trạng thái `PUBLISHED` cũng không đồng nghĩa tác vụ đã xử lý xong; consumer phải có trạng thái hoàn tất riêng.

### Quy tắc retention

1. **Xác định thời gian tối đa message có thể được xử lý lại:** queue backlog, retry backoff, DLQ, re-drive thủ công, sự cố storage và yêu cầu kiểm toán.
2. **Đặt thời gian giữ object dài hơn cửa sổ cần truy xuất**, có khoảng an toàn và chính sách pháp lý/nghiệp vụ phù hợp.
3. **Không ràng buộc việc xóa object với ack của một consumer đơn lẻ** khi có nhiều queue/nhóm đăng ký. Cần cơ chế theo dõi đủ điều kiện hoàn tất hoặc retention theo thời gian.
4. **Dọn object mồ côi** khi upload thành công nhưng không tạo được job/outbox/event, dựa trên trạng thái bền vững và khoảng grace period; không suy đoán chỉ bằng độ tuổi ngắn của file.
5. **Dọn multipart upload chưa hoàn tất** và tệp tạm phía consumer để tránh rò rỉ dung lượng.
6. Với object versioning, phải hiểu rằng xóa khóa logic có thể tạo delete marker còn các **phiên bản cũ vẫn chiếm dung lượng**; chính sách xóa phiên bản cần cấu hình riêng.

TTL của RabbitMQ message và lifecycle của object storage là **hai bộ đếm thời gian độc lập**. Việc message hết hạn/chuyển DLQ không tự xóa tệp, và việc tệp bị lifecycle xóa không tự làm RabbitMQ loại message.

### Nếu nhiều consumer cần chung một tệp

Ví dụ một sự kiện `artifact.ready` được định tuyến tới queue quét virus, queue tạo thumbnail và queue lưu trữ hồ sơ. Cả ba queue dùng chung object key nhưng **mỗi consumer có acknowledgement, retry và tiến độ riêng**. Không dùng “consumer đầu tiên ack thì xóa file”. Có thể giữ object theo retention cố định, hoặc quản lý số nhóm xử lý cần hoàn tất bằng cơ sở dữ liệu/workflow với cơ chế khôi phục khi có nhóm thất bại.

## 8. Bảo mật khi message chứa tham chiếu tệp

Message nhỏ **không tự động an toàn**. Tham chiếu có thể tiết lộ cấu trúc hệ thống hoặc dẫn tới truy cập nội dung nhạy cảm nếu được dùng như một URL công khai.

| Rủi ro | Thiết kế phòng ngừa |
| --- | --- |
| Consumer đọc đối tượng ngoài phạm vi | Tài khoản/IAM riêng theo service, hạn chế bucket/prefix, kiểm tra quyền sở hữu job hoặc tenant từ DB |
| Message chứa presigned URL bị lộ qua log/DLQ | Ưu tiên object key; tạo URL ký ngắn hạn khi tải, hạn chế ghi URL/token vào log |
| Tên objectKey bị sửa để đọc file người khác | Không tin payload; ánh xạ logical storage area, validate prefix và ủy quyền dựa trên nguồn đáng tin cậy |
| Metadata bị sửa hoặc tệp bị ghi đè | SHA-256, size, immutable key/version ID, kiểm tra định dạng; xác thực nguồn message khi cần |
| Nội dung bị nghe lén khi truyền | TLS tới RabbitMQ và storage; mã hóa dữ liệu khi lưu theo chính sách |
| Dữ liệu nhạy cảm nằm trong file | Kiểm soát truy cập, encryption at rest/KMS, retention và audit phù hợp |
| Tệp nén giải nén quá lớn hoặc tệp độc hại | Giới hạn byte tải/giải nén, giới hạn CPU/thời gian, sandbox/scan theo nghiệp vụ |
| Tệp bị giữ lâu hơn cần thiết | Lifecycle policy, theo dõi object chưa tham chiếu, quy trình xóa hợp lệ |

**Định danh tệp không phải quyền truy cập.** Consumer phải dùng credential của riêng mình và được cấp quyền tối thiểu. Một `objectKey` có cú pháp hợp lệ chưa chứng minh người yêu cầu được phép đọc đối tượng đó.

### Tại sao không đặt presigned URL dài hạn trong message?

Một presigned URL có thể cấp quyền GET cho bất kỳ ai nắm được URL trong thời gian hiệu lực. Vì RabbitMQ có thể giữ và chuyển message qua retry/DLQ, URL có thể bị lộ trong log hoặc hết hạn trước khi consumer xử lý.

Nếu kiến trúc bắt buộc dùng presigned URL, nên thiết kế dịch vụ **cấp lại URL có xác thực khi tiêu thụ**, dùng TTL đủ ngắn, tránh in URL nguyên vẹn và luôn kiểm tra chủ thể yêu cầu. Đối với consumer backend có IAM/credential riêng, đọc trực tiếp bằng SDK thường dễ quản lý quyền và vòng đời hơn.

## 9. Hiệu năng, giới hạn tải và chi phí cần đánh đổi

Claim-check chuyển phần lớn traffic từ RabbitMQ sang storage. Vì thế cần đánh giá **cả hai hệ thống**, thay vì chỉ thấy queue message nhỏ hơn rồi kết luận thiết kế nhanh hơn trong mọi trường hợp.

### Ước lượng lưu lượng

Giả sử một tệp **15 MiB**, có 1.000 event cùng kích thước, chưa tính các bản sao retry hay fanout:

- **Nhúng binary:** khoảng **15.000 MiB** payload đi qua broker.
- **Nhúng Base64:** xấp xỉ **20.000 MiB** chỉ riêng phần dữ liệu mã hóa Base64.
- **Tham chiếu 1 KiB/message:** khoảng **1.000 KiB**, tức gần **1 MiB** payload tham chiếu qua broker; nội dung lớn nằm trong storage.

Phép tính chỉ là **ước lượng bậc độ lớn**. Byte thực tế trên RabbitMQ còn phụ thuộc headers, persistence, replication, cách lưu trữ của queue, delivery lại và chi phí giao thức. Với quorum queue, replication làm tăng network/disk theo cơ chế riêng; không nên nhân thô một con số rồi coi đó là đo lường hệ thống.

### Những nút thắt mới

- **Storage request rate và băng thông:** nhiều consumer GET đồng thời có thể bị throttling hoặc gây egress cost; cần giới hạn concurrency và đặt hạ tầng gần nhau khi có thể.
- **Độ trễ hai chặng:** consumer phải đọc RabbitMQ message **và** tải tệp. Với file nhỏ, một GET bổ sung có thể làm tăng latency không đáng.
- **Dung lượng tệp tạm:** tải song song 20 tệp × 1 GiB cần tài nguyên đĩa đáng kể; nên đặt quota, streaming hoặc worker concurrency hợp lý.
- **Retry tải tệp:** repeated GET có thể làm tăng chi phí lưu lượng; backoff, caching hợp lệ và idempotency giúp hạn chế tải lại không cần thiết.
- **Storage outage:** RabbitMQ có thể vẫn hoạt động nhưng công việc không hoàn tất vì không tải được tệp; phải giám sát cả storage và end-to-end task latency.

**Không nhất thiết mọi byte đều phải trở thành object.** Một event vài trăm byte hoặc tài liệu JSON nhỏ, có kích thước được kiểm soát và cần xử lý ngay có thể được đưa trực tiếp vào message. Quyết định dựa trên kích thước thực tế, lưu lượng, fanout, retention, chi phí và yêu cầu vận hành.

## 10. Giám sát và vận hành end-to-end

| Vị trí | Chỉ số/kiểm tra hữu ích | Câu hỏi cần trả lời |
| --- | --- | --- |
| Publisher | Upload success/failure, upload latency, số object chưa publish, outbox lag | Có tệp nào đã lưu nhưng chưa phát sự kiện? |
| RabbitMQ | Publish/confirm latency, nacks/returns, `ready`, `unacked`, consumer throughput | Metadata đã đến queue và được tiêu thụ chưa? |
| Object storage | GET latency, `404`/`403`/`5xx`, bytes download, throttling, dung lượng | Consumer có đọc được tệp đúng phiên bản? |
| Consumer | Processing time, retry counts, checksum mismatch, idempotency hits | Tệp có đúng, xử lý đã hoàn tất hay chỉ mới tải xong? |
| DLQ | Số message và tuổi message, lý do thất bại | Tệp được tham chiếu còn tồn tại khi re-drive? |
| Lifecycle | Object orphan count, multipart upload bỏ dở, object quá retention | Dữ liệu lớn có bị lưu lâu hoặc xóa sớm? |
| Bảo mật | Storage access denied, truy cập ngoài prefix, truy vết key/tenant | Có vi phạm ranh giới quyền truy cập? |

Tạo `eventId`, `jobId` và `traceId` nhất quán xuyên publisher, broker, consumer và log storage. **Không log toàn bộ nội dung tệp**, không log secret/URL ký. Đối với nhiều tenant, không đưa dữ liệu nhạy cảm vào tên metric có cardinality rất cao.

### Đánh giá giới hạn tải

Thiết lập giới hạn theo năng lực của **consumer và storage**, không chỉ theo số message trong RabbitMQ:

1. Giới hạn số message chưa ack ở consumer bằng `prefetch` và concurrency phù hợp.
2. Giới hạn số GET đồng thời và tổng byte đang tải; nếu cần, dùng semaphore theo service hoặc storage client.
3. Khi storage chậm, tránh retry tức thì làm nghẽn thêm; dùng backoff có jitter và giới hạn tổng thời gian retry.
4. Giới hạn dung lượng object/temporary disk, timeout kết nối và thời gian xử lý.
5. Dùng retry/DLQ cho message metadata lỗi; đừng republish byte của file vào queue để “sửa nhanh”.
6. Quan sát memory/disk alarms, queue length/byte limits và quorum availability nếu RabbitMQ cluster đang chịu tải cao.

## 11. Những sai lầm thường gặp

**1. Publish trước khi multipart upload hoàn tất.** Consumer nhận được event nhưng đối tượng chưa tồn tại hoặc chưa sẵn sàng. Cần publish **sau** bước complete upload thành công và trạng thái đã được xác minh theo hợp đồng storage.

**2. Lưu URL ký với thời hạn 10 phút vào message có thể retry sau vài ngày.** URL hết hạn và consumer không thể tải. Dùng object key/phiên bản ổn định, tạo quyền truy cập ngắn hạn lúc cần.

**3. Dùng key `latest.zip` và ghi đè liên tục.** Consumer có thể xử lý sai phiên bản. Dùng immutable key hoặc version ID, kèm checksum.

**4. Xóa object ngay khi RabbitMQ ack.** Consumer ack chỉ đại diện cho một delivery; các queue khác, retry/DLQ hoặc quy trình kiểm toán có thể còn cần file. Dùng retention và trạng thái xử lý tổng thể.

**5. Tin `contentType` và `sizeBytes` từ message mà không kiểm tra.** Metadata có thể sai hoặc bị sửa; phải kiểm chứng byte thực, giới hạn tải và file signature theo loại nghiệp vụ.

**6. Download toàn bộ file vào `byte[]`.** Với nhiều worker song song, heap có thể tăng đột biến và tạo lỗi OOM. Dùng streaming, tệp tạm có quota và giới hạn concurrency.

**7. Coi publisher confirm là transaction giữa storage và RabbitMQ.** Confirm chỉ liên quan tới publish tại broker; cần outbox, reconciliation và cleanup nếu yêu cầu độ tin cậy cao.

**8. Xử lý lại mà không idempotent.** Ack có thể mất sau khi nghiệp vụ đã hoàn tất; event có thể được giao lại. Dùng định danh ổn định và cơ chế chống lặp tại nơi tạo hiệu ứng.

**9. Cho mọi consumer quyền đọc toàn bucket.** Một object key bị đoán hoặc message bị sửa có thể dẫn tới lộ dữ liệu. Dùng quyền tối thiểu, phân vùng/tenant isolation và validation phía consumer.

**10. Dùng RabbitMQ làm nơi lưu tệp lâu dài.** Queue truyền thống được thiết kế để giao công việc và quản lý message, không phải repository chính cho object lớn, versioning và tải về nhiều lần.

## 12. Bài tập thực hành

### Bài 1: Chuyển message nhúng Base64 thành tham chiếu

Một dịch vụ gửi message:

```json
{
  "eventType": "invoice.generated",
  "invoiceId": "inv-500",
  "fileContentBase64": "... vài chục MB ..."
}
```

Hãy thiết kế payload mới gồm `eventId`, `invoiceId`, `storageArea`, `objectKey`, `objectVersionId`, `sizeBytes`, `sha256`, `contentType`. Xác định thứ tự upload/publish, cấu hình exchange/queue và yêu cầu quyền truy cập storage của consumer.

### Bài 2: Lỗi “object không tồn tại”

Consumer nhận message nhưng storage trả `404`. Hãy nêu ít nhất bốn khả năng: publish quá sớm, key sai, version bị xóa, object hết retention. Đề xuất cách phân biệt lỗi tạm thời với lỗi vĩnh viễn và khi nào chuyển DLQ.

### Bài 3: Hai consumer độc lập

Một event có hai queue: `virus.scan` và `thumbnail.generate`. Consumer quét virus đã ack, consumer thumbnail đang retry sau 12 giờ. Nếu publisher xóa file sau ack đầu tiên, chuyện gì xảy ra? Hãy thiết kế retention hoặc trạng thái hoàn tất đáp ứng cả hai nhóm.

### Bài 4: Tính dung lượng

Một ngày có 2.000 tài liệu, trung bình 12 MiB/tài liệu. Ước lượng payload thô nếu nhúng vào RabbitMQ, so sánh với message tham chiếu 1 KiB. Sau đó xác định các khoản chi phí mới ở storage: dung lượng lưu, GET/PUT, truyền dữ liệu, versioning và vòng đời dọn dẹp.

### Bài 5: Sự cố giữa upload và publish

Publisher upload tệp thành công nhưng chết ngay trước khi phát event. Bạn sẽ dùng trạng thái công việc, outbox và reconciliation ra sao để không bỏ sót sự kiện? Nếu DB ghi outbox thất bại, object mồ côi sẽ được phát hiện và dọn bằng tiêu chí nào?

### Bài 6: Kiểm tra idempotency

Consumer đã ghi kết quả tạo thumbnail vào DB và object storage nhưng mất connection trước khi ack. Khi RabbitMQ redeliver event, làm cách nào để không tạo thumbnail hoặc trừ quota lần thứ hai? Giải thích vai trò của `eventId`, ràng buộc unique, transaction và object key đầu ra ổn định.

## 13. Checklist trước khi đưa vào production

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Payload RabbitMQ có chỉ chứa tham chiếu và metadata cần thiết? | Có; không gửi nội dung tệp lớn/Base64 |
| Upload đã complete trước khi publish event? | Có; kiểm tra kết quả storage và version |
| Object reference có bất biến hoặc ràng buộc đúng version? | Có; checksum và size được xác minh |
| Publisher có giải pháp cho khoảng trống upload–publish? | Có outbox/workflow/reconciliation phù hợp mức độ quan trọng |
| Consumer download theo luồng, có limit và timeout? | Có; tránh tải cả tệp vào RAM |
| Consumer xác thực quyền truy cập và chống xử lý trùng? | Có; chính sách IAM/tenant và idempotency |
| Retry phân biệt lỗi tạm thời và vĩnh viễn? | Có; backoff, giới hạn và DLQ/alert |
| Retention đủ dài cho backlog/retry/DLQ/re-drive? | Có; cleanup không xóa sớm các object cần xử lý |
| Có theo dõi cả RabbitMQ, storage và tiến độ nghiệp vụ? | Có; dùng `eventId`/`jobId` để liên kết |
| Có thử các lỗi upload, publish, consumer crash, xóa object sớm? | Có bằng môi trường kiểm thử |

## 14. Tổng kết

Khi công việc cần xử lý **tệp lớn**, hãy cân nhắc mô hình **object storage + message chứa tham chiếu**: publisher upload hoàn tất, RabbitMQ định tuyến metadata nhỏ qua exchange/binding/queue, rồi consumer tải đúng object/phiên bản để xử lý. Thiết kế này giảm tải dữ liệu lớn qua broker và hỗ trợ streaming, retry cũng như chia sẻ tham chiếu giữa nhiều dịch vụ.

Đổi lại, hệ thống phải giải quyết **tính nhất quán giữa storage và RabbitMQ, quyền truy cập, checksum, versioning, retention, idempotency và dọn dẹp**. Publisher confirm không bảo đảm tệp có thể đọc, consumer ack không phải lệnh xóa tệp. Một tham chiếu đáng tin cậy cần chỉ đúng **đối tượng bất biến**, tồn tại đủ lâu và có khả năng kiểm chứng độc lập.

### Tài liệu tham khảo để học thêm

- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): nguyên tắc gửi message, xác nhận publisher và định tuyến.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): bảo đảm tại hai chặng publish và consume.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): độ bền và replication của queue.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): cấu trúc, giới hạn và vòng đời queue.
- [AWS S3 – Object Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html): cách quản lý nhiều phiên bản object.
