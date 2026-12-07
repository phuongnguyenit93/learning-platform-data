# Quản lý bí mật trong connector, log và công cụ quan sát

Một pipeline dataflow thường kết nối nhiều hệ thống: broker, database, object storage, API, secret manager và công cụ quan sát. Mỗi kết nối có thể cần mật khẩu, API key, OAuth token, chứng thư hoặc private key. Những giá trị này phải được cấp đúng cho thành phần cần dùng, có thời hạn phù hợp và được bảo vệ trong toàn bộ vòng đời xử lý.

Rủi ro không chỉ nằm ở nơi lưu credential. Một secret có thể vô tình đi vào cấu hình pipeline, closure được serialize, log debug, exception message, metric label, trace attribute, baggage, dead-letter record hoặc checkpoint. Khi đã xuất hiện trong hệ thống quan sát, secret có thể được sao chép sang nhiều nơi với thời gian lưu giữ dài hơn dự kiến.

Bài thuộc chương **Bảo mật và tài nguyên** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào quản lý bí mật trong connector, log và công cụ quan sát: phân loại secret, workload identity, truy xuất tại runtime, vòng đời và xoay vòng credential, bảo vệ graph/closure/checkpoint, redaction log/metric/trace, audit, kiểm thử và xử lý sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt secret, configuration và dữ liệu nhạy cảm.
2. Xác định các điểm có thể làm lộ credential trong pipeline dataflow.
3. Thiết kế luồng cấp secret từ secret manager tới connector runtime.
4. Dùng workload identity và quyền truy cập tối thiểu thay cho credential tĩnh.
5. Tránh serialize secret vào pipeline options, closure, task graph và checkpoint.
6. Quản lý token, password, API key, certificate và private key theo vòng đời.
7. Xoay vòng credential mà không làm gián đoạn pipeline ngoài kế hoạch.
8. Thiết kế log có cấu trúc theo allowlist.
9. Loại bỏ secret khỏi metric label, trace attribute, baggage và MDC.
10. Kiểm soát quyền truy cập và thời gian lưu giữ của observability data.
11. Kiểm thử redaction, rotation, authorization và failure path.
12. Xử lý sự cố khi credential bị lộ hoặc bị sử dụng trái phép.

## 2. Secret, configuration và dữ liệu nhạy cảm

Không phải mọi cấu hình đều là secret. Việc phân loại đúng giúp chọn cơ chế lưu trữ và quyền truy cập phù hợp.

| Loại | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Public configuration | Tên stage, batch size, endpoint công khai | Có thể đặt trong config thường |
| Operational configuration | Timeout, retry count, worker count | Version hóa và kiểm soát thay đổi |
| Secret | Password, API key, bearer token, private key | Secret manager, quyền hẹp, rotation |
| Sensitive business data | Email, số tài khoản, địa chỉ, dữ liệu giao dịch | Phân loại dữ liệu, masking, access control |
| Cryptographic material | Encryption key, signing key, certificate private key | KMS/HSM hoặc secret store chuyên dụng |

Secret thường cho phép xác thực, giải mã, ký hoặc truy cập tài nguyên. Người có secret có thể thực hiện hành động với quyền của danh tính sở hữu secret.

Dữ liệu cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm cũng cần bảo vệ, nhưng không phải lúc nào cũng là credential. Một event chứa email khách hàng không phải API key; tuy vậy, log hoặc trace chứa email vẫn có thể vi phạm chính sách dữ liệu.

### 2.1. Những secret thường gặp trong dataflow

- Database username/password.
- Broker SASL password hoặc token.
- API key và OAuth client secret.
- Access token và refresh token.
- TLS client certificate và private key.
- Keystore/truststore password.
- Cloud service account credential.
- Encryption/signing key.
- Webhook signing secret.

Không đưa giá trị secret vào tên biến metric, tên stage, URL query parameter hoặc message nghiệp vụ.

## 3. Threat model và ranh giới bảo vệ

Một pipeline có thể chạy qua nhiều ranh giới tin cậy:

~~~mermaid
flowchart LR
    A["Deployment identity"] --> B["Secret manager"]
    B --> C["Worker runtime identity"]
    C --> D["Connector"]
    D --> E["External service"]
    C --> F["Logs / metrics / traces"]
    D --> F
    E --> G["Audit records"]
~~~

Các tài sản cần bảo vệ:
- Secret đang lưu trong secret manager.
- Secret đang truyền qua network.
- Credential tạm thời trong memory.
- Token cache và connection pool.
- Cấu hình connector.
- Log, trace, metric, dump và checkpoint.
- Audit record về quyền truy cập secret.

Các mối đe dọa thường gặp:
- Credential bị commit vào source hoặc container image.
- Secret bị in ra bởi exception, debug log hoặc HTTP wire log.
- Pipeline options hoặc closure bị serialize cùng credential.
- Worker có quyền đọc quá nhiều secret.
- Token hết hạn nhưng không được refresh.
- Secret rotation làm connection pool tiếp tục dùng credential cũ.
- Trace baggage hoặc metric label làm lộ token.
- Heap dump hoặc diagnostic artifact bị truy cập trái phép.

Bảo vệ cần bao phủ cả control plane, worker runtime và observability plane. Chỉ mã hóa secret trong kho lưu trữ không giải quyết được việc ứng dụng in secret ra log sau khi giải mã.

## 4. Nguyên tắc quản lý secret

Một thiết kế tốt thường tuân theo các nguyên tắc:

1. Không lưu secret trong source code, Git, Dockerfile, image layer hoặc build artifact.
2. Không truyền secret qua command-line argument vì process list và diagnostic tooling có thể hiển thị.
3. Dùng workload identity hoặc managed identity để worker xác thực với secret manager.
4. Cấp quyền đọc đúng secret cần thiết cho đúng workload.
5. Chỉ lấy secret khi connector cần khởi tạo hoặc refresh.
6. Giữ secret trong memory trong thời gian ngắn nhất có thể.
7. Không ghi secret vào log, metric, trace, baggage, MDC hoặc event payload.
8. Dùng TLS cho đường truyền và encryption at rest cho nơi lưu trữ.
9. Version hóa và xoay vòng credential theo lịch hoặc khi có sự cố.
10. Audit việc đọc, thay đổi và sử dụng secret.
11. Giới hạn quyền truy cập observability data và diagnostic artifact.
12. Có quy trình revoke, rotate và khôi phục khi secret bị lộ.
13. Bật secret scanning trong CI và kiểm tra cả thay đổi mới lẫn lịch sử repository theo quy trình của tổ chức.

Đừng coi việc mã hóa một chuỗi trước khi ghi log là redaction. Nếu log có thể giải mã hoặc khóa giải mã nằm cùng nơi, secret vẫn bị phơi bày.

## 5. Vòng đời của secret

Một secret đi qua các giai đoạn:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Stored: Store securely
    Stored --> Granted: Grant workload access
    Granted --> Retrieved: Runtime fetch
    Retrieved --> Used: Authenticate connector
    Used --> Rotated: New version issued
    Rotated --> Retired: Old credential disabled
    Used --> Revoked: Incident or access removal
    Retired --> [*]
    Revoked --> [*]
~~~

### 5.1. Tạo và lưu

Tạo credential bằng hệ thống quản lý danh tính hoặc secret manager. Tránh tạo password/token bằng cách nối chuỗi cố định hoặc dùng random generator không phù hợp cho mục đích mật mã.

Không ghi secret vào:
- Repository.
- File cấu hình mẫu.
- CI output.
- Build log.
- Container image.
- Artifact dùng chung.
- Ticket hoặc chat không được phân quyền.

File cấu hình môi trường hữu ích cho một số môi trường phát triển, nhưng không nên xem là secret vault. Nếu dùng local, phải bảo vệ quyền file, loại khỏi Git và không chia sẻ bản sao.

Environment variable có thể là cơ chế inject tạm thời trong một số runtime, nhưng vẫn có thể xuất hiện trong process inspection, crash dump hoặc child process. Nếu buộc phải dùng, giới hạn quyền đọc, scope và thời gian sống; ưu tiên workload identity cùng secret manager khi nền tảng hỗ trợ.

### 5.2. Cấp quyền

Cấp quyền theo workload identity, không theo danh tính người phát triển dùng chung. Worker chỉ nên đọc secret của connector mà pipeline đó cần.

Nếu pipeline có nhiều connector, có thể tách identity hoặc quyền theo connector để giảm phạm vi ảnh hưởng khi một thành phần bị xâm nhập.

### 5.3. Truy xuất và sử dụng

Lấy secret tại runtime, gần thời điểm tạo connector hoặc refresh token. Không fetch secret cho từng record nếu không cần thiết vì sẽ tăng latency, chi phí và tải secret manager.

Không giữ bản sao secret trong nhiều object hoặc cache không có TTL. Nếu connector cần credential lâu dài, ưu tiên API hỗ trợ token supplier/refresh callback thay vì lưu chuỗi bí mật trong nhiều tầng.

### 5.4. Thu hồi và hết hạn

Credential có thể hết hạn, bị thu hồi hoặc bị thay thế. Ứng dụng phải phân biệt:
- Authentication failure do credential hết hạn.
- Authorization failure do thiếu quyền.
- Network failure.
- Service unavailable.
- Secret manager unavailable.

Không retry vô hạn khi nhận 401/403. Retry credential lỗi liên tục có thể tạo tải lớn và che giấu cấu hình sai.

## 6. Workload identity và quyền tối thiểu

Workload identity cho phép worker chứng minh danh tính với cloud/service mà không phải mang theo một service account key tĩnh.

Một flow tổng quát:

1. Worker khởi chạy với runtime identity.
2. Identity provider cấp token ngắn hạn.
3. Worker dùng token để gọi secret manager.
4. Secret manager kiểm tra IAM/policy.
5. Worker nhận secret version được phép đọc.
6. Worker dùng credential để khởi tạo connector.

Ưu điểm:
- Không phải phân phối key dài hạn cho từng worker.
- Có thể revoke quyền theo workload.
- Có audit về danh tính đọc secret.
- Token có thể hết hạn và được refresh.

### 6.1. Least privilege

Không cấp quyền đọc toàn bộ secret store cho mọi worker. Hãy giới hạn:
- Project/account hoặc namespace.
- Secret cụ thể.
- Version được phép đọc.
- Hành động access, update, rotate.
- Môi trường dev/test/prod.

Quyền tạo secret, đọc secret và quản trị policy nên được tách nếu có thể. Pipeline runtime thường chỉ cần quyền đọc một số version; nó không cần quyền tạo hoặc xóa secret.

### 6.2. Tách submitter identity và worker identity

Người submit pipeline và worker thực thi pipeline có thể là hai danh tính khác nhau. Người submit cần quyền triển khai job; worker cần quyền truy cập source, sink và secret khi chạy.

Không mặc định cấp quyền của người submit cho tất cả worker. Xác định chính xác service account runtime được sử dụng bởi runner và connector.

## 7. Lấy secret tại runtime

Pipeline graph nên mang tham chiếu tới secret, không mang giá trị secret.

~~~mermaid
sequenceDiagram
    participant P as Pipeline submitter
    participant G as Dataflow graph
    participant W as Worker runtime
    participant I as Workload identity
    participant S as Secret manager
    participant C as Connector
    P->>G: Submit config with secret reference
    G->>W: Schedule transform
    W->>I: Obtain short-lived identity token
    I-->>W: Runtime identity
    W->>S: Access allowed secret version
    S-->>W: Secret payload
    W->>C: Initialize authenticated connection
    C-->>W: Ready
~~~

Tham chiếu có thể là tên secret và version, ví dụ resource identifier của secret manager. Tham chiếu không phải credential, nhưng vẫn có thể tiết lộ tên hệ thống, môi trường hoặc cấu trúc nội bộ; chỉ log nó nếu policy cho phép.

Không đặt secret trực tiếp trong:
- PipelineOptions.
- Transform constructor.
- DoFn field.
- Lambda capture.
- Static constant.
- Environment variable được copy vào graph.
- Serialized task descriptor.

### 7.1. Pipeline options chỉ chứa tham chiếu

Ví dụ cấu hình:

~~~java
import java.net.URI;

record ConnectorConfig(
    URI endpoint,
    String secretVersionName,
    String databaseName
) {}
~~~

secretVersionName là resource reference để worker đọc secret. Không dùng field password hoặc apiKey trong PipelineOptions. Tránh truyền credential qua tham số dòng lệnh của job.

### 7.2. Tạo connector trong lifecycle của worker

Với framework có lifecycle setup/teardown, hãy lấy secret và khởi tạo client ở worker runtime, sau đó đóng client đúng lifecycle. Đừng fetch secret ở máy submit rồi serialize client hoặc credential vào graph.

Nếu worker có thể restart, logic setup phải có khả năng khởi tạo lại connector. Nếu secret manager tạm thời unavailable, dùng retry có giới hạn và backoff, đồng thời phát metric về lỗi khởi tạo.

## 8. Java 17: bootstrap connector bằng secret reference

Ví dụ dưới đây dùng interface để tách secret provider khỏi connector. Secret được trả về dưới dạng char array và được xóa khỏi buffer của ứng dụng sau khi factory khởi tạo connector.

~~~java
import java.net.URI;
import java.util.Arrays;
import java.util.Objects;

record ConnectorConfig(
    URI endpoint,
    String secretVersionName
) {}

interface SecretProvider {
    char[] readChars(String secretVersionName);
}

interface AuthenticatedConnector extends AutoCloseable {
    void send(Event event);

    @Override
    void close();
}

interface ConnectorFactory {
    AuthenticatedConnector open(URI endpoint, char[] credential);
}

record Event(String id, String payload) {}

final class ConnectorBootstrap {
    static AuthenticatedConnector open(
            ConnectorConfig config,
            SecretProvider secretProvider,
            ConnectorFactory connectorFactory) {

        Objects.requireNonNull(config);
        Objects.requireNonNull(secretProvider);
        Objects.requireNonNull(connectorFactory);

        char[] credential =
            Objects.requireNonNull(
                secretProvider.readChars(config.secretVersionName()),
                "secret provider returned null"
            );

        try {
            return connectorFactory.open(config.endpoint(), credential);
        } finally {
            Arrays.fill(credential, '\0');
        }
    }
}
~~~

Hợp đồng của ConnectorFactory trong ví dụ yêu cầu adapter chỉ sử dụng credential trong lúc khởi tạo và không giữ tham chiếu tới mảng đầu vào. Một thư viện thực tế có thể sao chép credential vào object nội bộ; cần đọc tài liệu của thư viện và giới hạn thời gian sống của bản sao đó.

Nếu thư viện chỉ nhận String, không thể xóa nội dung String khỏi heap bằng cách gọi clear. Khi đó:
- Chuyển đổi tại một boundary nhỏ.
- Không giữ String trong config/log/context.
- Giảm số bản sao và thời gian tham chiếu.
- Dùng cơ chế refresh credential của thư viện nếu có.
- Bảo vệ heap dump và diagnostic artifact.

Việc ghi đè char array chỉ giảm thời gian tồn tại của bản sao do ứng dụng quản lý; nó không bảo đảm mọi bản sao trong JVM hoặc thư viện đã biến mất.

## 9. Credential trong connector và connection pool

Connector thường giữ connection hoặc client lâu hơn một request. Cần xác định credential được dùng ở thời điểm nào:
- Khi tạo client.
- Khi mở mỗi connection.
- Khi refresh token.
- Khi reconnect.
- Khi retry request.

Với database connection pool, đổi secret trong secret manager không tự thay password của các connection đã mở. Cần cơ chế tạo connection mới bằng credential mới và loại bỏ connection cũ theo policy.

### 9.1. Không ghi connection string có password

Một URL có thể chứa userinfo hoặc query parameter nhạy cảm. Ví dụ dạng connection string chứa username/password không nên được log nguyên vẹn.

Log nên dùng:
- Connector type.
- Host đã chuẩn hóa nếu được phép.
- Database/schema identifier đã phân loại.
- Operation.
- Outcome.
- Duration.
- Error category.

Không log userinfo, token, password, signed query string hoặc full request URL nếu URL có credential.

### 9.2. HTTP client và header

Các header cần được coi là nhạy cảm:
- Authorization.
- Proxy-Authorization.
- Cookie.
- Set-Cookie.
- X-Api-Key.
- Các header nội bộ chứa bearer token hoặc signed credential.

Không bật wire logging toàn bộ header/body trong production nếu chưa có filter allowlist. Một HTTP interceptor ghi request đầy đủ có thể làm lộ token dù application logger không in secret.

### 9.3. TLS và certificate

Certificate public không nhất thiết là secret, nhưng private key và keystore password là secret. Truststore chứa chứng thư CA có thể là cấu hình nhạy cảm tùy môi trường.

Bảo vệ private key, giới hạn quyền đọc file, dùng certificate rotation và xác minh hostname/chain đúng. Không tắt certificate validation để xử lý lỗi kết nối.

## 10. Không serialize secret vào graph, closure và state

Dataflow runtime có thể serialize transform, closure, options hoặc state để chuyển công việc tới worker. Nếu secret nằm trong object graph, nó có thể bị sao chép vào:
- Job submission payload.
- Worker task descriptor.
- Retry/recovery metadata.
- Checkpoint/savepoint.
- Heap dump.
- Debug snapshot.
- Serialized closure.

~~~mermaid
flowchart TD
    A["Application config"] --> B["Pipeline graph"]
    B --> C["Serialize transform / closure"]
    C --> D["Worker task"]
    D --> E["Checkpoint / retry metadata"]
    S["Secret reference only"] --> B
    M["Runtime secret fetch"] --> D
    M --> X["Connector memory"]
~~~

Nguyên tắc:
- Graph chỉ chứa secret reference.
- Worker tự xác thực bằng runtime identity.
- Secret được đọc sau khi worker khởi tạo.
- Không capture credential trong lambda hoặc object được serialize.
- Không ghi secret vào keyed state, event payload hoặc side output.

### 10.1. Lambda capture

Một lambda có thể capture biến từ scope bên ngoài. Nếu framework serialize closure, các field được capture có thể trở thành một phần của payload.

Không viết logic tạo pipeline mà closure capture password/token. Thay vào đó, capture identifier không bí mật và truy xuất credential trong runtime lifecycle.

### 10.2. Checkpoint và state

Checkpoint có thể được lưu lâu dài và nhân bản. Không lưu token, password hoặc private key trong state. Nếu cần lưu trạng thái xác thực, ưu tiên lưu reference hoặc metadata không bí mật và lấy credential mới khi restore.

Nếu state buộc phải chứa dữ liệu nhạy cảm theo nghiệp vụ, cần encryption, access control và retention riêng. Không nhầm điều đó với việc lưu credential.

## 11. Secret trong CompletableFuture và Reactive Streams

Bất đồng bộ làm việc theo dõi vòng đời credential khó hơn vì callback có thể chạy trên thread khác hoặc lâu sau khi request ban đầu kết thúc.

### 11.1. CompletableFuture

Không capture secret trong lambda dài hạn:

Đoạn dưới đây cố ý minh họa anti-pattern; biến secret được capture và giữ cùng closure bất đồng bộ:

~~~java
// Avoid capturing a raw credential in an asynchronous closure.
CompletableFuture.supplyAsync(
    () -> client.callWithCredential(secret),
    ioExecutor
);
~~~

Nếu closure được giữ lâu, secret cũng có thể được giữ lâu trong heap. Thay vào đó, để client quản lý token refresh hoặc gọi một credential provider tại thời điểm gửi request.

Không đặt secret vào ThreadLocal hoặc MDC để truyền qua callback. Context propagation thường sao chép context sang worker; nếu context có credential, secret sẽ lan rộng tới nhiều thread và log.

### 11.2. Reactive Streams

Subscriber có thể nhận event rồi xử lý bất đồng bộ. Không gắn credential vào event hoặc Reactor/stream context để truyền xuống các operator. Context chỉ nên chứa correlation ID, tenant metadata đã được kiểm soát hoặc trace context phù hợp.

Authentication nên được thực hiện tại connector boundary bằng credential provider có quyền rõ ràng. Khi subscription cancel, cần đóng resource và dừng refresh task liên quan theo lifecycle.

### 11.3. Bảo vệ context propagation

MDC, ThreadLocal và tracing context có thể được sao chép qua executor. Hãy xác định allowlist field được phép propagate. Không propagate:
- Password.
- API key.
- Bearer/refresh token.
- Private key.
- Cookie.
- Full authorization header.

## 12. Log an toàn: allowlist thay vì ghi toàn bộ object

Logging an toàn nên chọn rõ trường được phép ghi. Không serialize nguyên request, response, connector config hoặc exception object nếu chưa kiểm soát nội dung.

~~~java
final class SafeConnectorLogging {
    record SafeConnectorLog(
        String connector,
        String operation,
        String outcome,
        String errorType,
        long durationMillis
    ) {}

    static SafeConnectorLog success(
            String connector,
            String operation,
            long durationMillis) {
        return new SafeConnectorLog(
            connector,
            operation,
            "success",
            null,
            durationMillis
        );
    }
}
~~~

Đây là model log an toàn ở mức cấu trúc. Logger thực tế chỉ ghi các field đã duyệt. Không thêm request headers/body, secret reference nếu nhạy cảm, hoặc exception message thô.

### 12.1. Tránh log exception nguyên bản

Exception message có thể chứa:
- URL có password hoặc token.
- SQL statement với literal nhạy cảm.
- HTTP header.
- Request body.
- Path nội bộ.
- Connection string.
- Payload nghiệp vụ.

Trong log vận hành, có thể ghi exception class, error code đã chuẩn hóa, operation và correlation ID. Stack trace chi tiết chỉ nên ghi vào hệ thống có kiểm soát sau khi xác minh exception không chứa secret. Một số SDK tự log request khi bật debug; cần cấu hình logger của dependency.

### 12.2. Masking không thay thế allowlist

Masking theo regex có thể bỏ sót format mới hoặc encoding khác. Ví dụ token nằm trong URL-encoded body hoặc header tùy chỉnh. Hãy ưu tiên allowlist trường được log; masking là lớp bảo vệ bổ sung.

Nếu cần mask dữ liệu nghiệp vụ, dùng quy tắc có kiểm thử và không log phần đầu/cuối của secret chỉ để tiện nhận diện.

## 13. Redaction cho URL, header và payload

Khi cần log endpoint, hãy parse URL rồi chỉ giữ scheme, host và path đã được cho phép. Loại bỏ:
- User information.
- Query parameter.
- Fragment.
- Signed URL token.
- Credential trong path nếu hệ thống dùng token ở path.

Với header, dùng allowlist như content-type hoặc request ID đã được phân loại. Không dùng denylist đơn thuần vì một header credential mới có thể xuất hiện mà chưa được thêm vào danh sách cấm.

Với payload:
- Không log toàn bộ event.
- Chọn field kỹ thuật đã được phê duyệt.
- Mask hoặc bỏ dữ liệu cá nhân.
- Giới hạn độ dài.
- Không log payload lỗi nếu payload có thể chứa credential.

## 14. Bảo vệ metric và label

Metric backend thường giữ dữ liệu lâu và cho phép nhiều nhóm truy cập. Không đưa secret vào metric name, label hoặc exemplar.

Không dùng:
- authorization token làm label.
- API key làm label.
- Password hoặc certificate serial có tính bí mật.
- URL đầy đủ chứa signed query.
- Raw tenant/customer identifier nếu cardinality và privacy không cho phép.

Nên dùng label có tập giá trị hữu hạn:
- connector type.
- operation.
- environment.
- region.
- outcome category.
- error class đã chuẩn hóa.

Ví dụ metric an toàn có thể đo số lỗi theo connector và error category mà không chứa credential hoặc raw endpoint.

## 15. Bảo vệ trace, baggage và span attributes

Trace thường đi qua nhiều service và được export tới collector/backend. Một attribute hoặc baggage có thể được copy sang nhiều span.

Không đưa secret vào:
- Span name.
- Span attribute.
- Baggage.
- Trace state tùy biến.
- Event annotation.
- Exception message.
- HTTP header capture.

Các header Authorization, Cookie, Set-Cookie, Proxy-Authorization và X-Api-Key phải bị loại khỏi auto-instrumentation capture.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

final class ConnectorTracing {
    static void recordConnectorFailure(
            Span span,
            String connectorName,
            Throwable error) {

        span.setAttribute("connector.name", connectorName);
        span.setAttribute(
            "error.type",
            error.getClass().getSimpleName()
        );
        span.setStatus(StatusCode.ERROR);
    }
}
~~~

Ví dụ chỉ ghi connector name và exception type. Không gọi recordException với exception thô nếu message/stack có thể chứa credential. Nếu cần exception event, hãy tạo nội dung đã sanitize và chỉ giữ field được phép.

### 15.1. Correlation ID không phải credential

Correlation ID hoặc trace ID giúp nối log và span. Chúng không nên được dùng làm token xác thực. Không đặt token vào baggage với lý do cần truyền qua service.

### 15.2. Sampling và retention

Sampling giảm số trace được lưu nhưng không phải biện pháp redaction. Một trace bị sample vẫn có thể chứa secret. Redaction phải diễn ra trước khi dữ liệu được export hoặc lưu trữ.

## 16. MDC, thread dump, heap dump và diagnostic artifact

Secret có thể lộ ngoài log nghiệp vụ:
- MDC hoặc ThreadLocal.
- Thread dump chứa tên thread hoặc stack có tham số nhạy cảm.
- Heap dump chứa String/byte array của credential.
- JFR event hoặc profiler snapshot.
- Crash report.
- Core dump.
- Checkpoint và savepoint.
- Dead-letter queue.
- Debug snapshot của connector.

Hãy:
- Không đặt credential vào thread name hoặc MDC.
- Hạn chế quyền truy cập dump và artifact.
- Mã hóa nơi lưu diagnostic artifact.
- Thiết lập retention ngắn phù hợp.
- Audit việc tải/xem artifact.
- Không gửi dump lên dịch vụ bên ngoài nếu chưa được phê duyệt.
- Có quy trình xử lý bản sao theo retention sau khi điều tra hoàn tất.

Heap dump có thể chứa credential ngay cả khi ứng dụng không log chúng. Vì vậy, quyền truy cập heap dump nên gần với quyền truy cập secret.

## 17. Rotation và refresh credential

Rotation thay credential cũ bằng credential mới. Một quy trình an toàn cần tránh cả downtime lẫn việc giữ credential cũ quá lâu.

~~~mermaid
sequenceDiagram
    participant M as Secret manager
    participant W as Worker
    participant C as Connector
    participant S as External service
    M->>M: Create version N+1
    W->>M: Fetch new version
    W->>C: Initialize new client/connection
    C->>S: Authenticate with new credential
    S-->>C: Authentication accepted
    W->>W: Switch traffic to new client
    W->>C: Drain and close old client
    M->>M: Revoke old credential
~~~

Một chiến lược thường dùng:
1. Tạo credential mới.
2. Cho service chấp nhận cả credential cũ và mới trong khoảng chuyển tiếp nếu hỗ trợ.
3. Cập nhật secret manager/version alias.
4. Worker refresh hoặc tạo connector mới.
5. Kiểm tra authentication thành công.
6. Chuyển traffic sang client mới.
7. Drain connection cũ.
8. Revoke credential cũ.
9. Kiểm tra log/audit và lỗi xác thực sau rotation.

### 17.1. Version pinning và latest alias

Pin version cụ thể giúp deployment tái lập nhưng cần rollout khi muốn đổi credential. Latest alias giúp worker lấy version mới nhưng cần xác định thời điểm refresh và cache TTL.

Chọn theo yêu cầu:
- Với batch job ngắn, có thể pin version khi khởi chạy.
- Với streaming job dài hạn, cần refresh hoặc rollout có kiểm soát.
- Với token ngắn hạn, dùng token provider tự refresh theo expiry.

Không để cache secret vô thời hạn nếu rotation phải có hiệu lực nhanh.

### 17.2. Connection pool

Connection đang mở có thể tiếp tục hoạt động bằng credential cũ sau khi secret được rotate. Điều này không nhất thiết là lỗi trong giai đoạn chuyển tiếp, nhưng cần giới hạn thời gian drain và xác định lúc nào credential cũ được revoke.

Nếu pool không hỗ trợ refresh, hãy tạo pool mới, kiểm tra health, chuyển traffic, rồi đóng pool cũ.

### 17.3. Tránh refresh storm

Khi nhiều worker cùng phát hiện token hết hạn, chúng có thể đồng loạt gọi secret manager hoặc identity provider. Dùng refresh trước expiry, jitter, single-flight hoặc cache có TTL trong phạm vi worker. Không dùng một token đã hết hạn để retry vô hạn.

## 18. Audit và kiểm soát truy cập observability

Audit cần trả lời:
- Danh tính nào đã đọc secret?
- Secret/version nào được truy cập?
- Thời điểm và nguồn truy cập?
- Quyền được cấp qua policy nào?
- Ai đã thay đổi hoặc revoke secret?
- Ai truy cập log, trace, heap dump và checkpoint?

Tách quyền:
- Đọc log vận hành.
- Xem trace chi tiết.
- Tải heap dump.
- Đọc secret.
- Quản trị secret.
- Thay đổi retention hoặc export sink.

Người có quyền xem log không mặc nhiên cần quyền đọc secret. Người có quyền debug pipeline cũng không nên có quyền rộng để tải mọi dump trong production.

## 19. Kiểm thử secret handling

Nên kiểm thử các contract:

| Test | Kết quả mong đợi |
| --- | --- |
| Secret reference trong config | Không có secret value trong serialized config |
| Worker runtime fetch | Chỉ identity được cấp quyền mới đọc được |
| Unauthorized access | Bị từ chối và ghi audit |
| Connector initialization | Secret không xuất hiện trong log |
| Exception chứa token giả | Redaction/allowlist không ghi token |
| HTTP wire logging | Authorization/cookie/api key bị loại |
| Metric labels | Không có secret hoặc raw credential |
| Trace attributes/baggage | Không chứa credential |
| Rotation | Worker chuyển sang credential mới |
| Revocation | Credential cũ không còn được chấp nhận sau thời điểm policy |
| Retry | Không tạo refresh storm hoặc log token |
| Checkpoint/restore | Không serialize credential vào state |
| Heap dump access | Chỉ nhóm được phép mới truy cập |
| DLQ | Không chứa secret ngoài schema được phép |
| CI secret scanning | Phát hiện credential vô tình được thêm vào diff/repository |

### 19.1. Dùng canary secret trong test

Tạo một chuỗi giả có định dạng dễ nhận diện, ví dụ TEST_SECRET_DO_NOT_LOG_9f3a. Cho nó đi qua các failure path:
- Authentication failure.
- Timeout.
- Retry.
- Exception.
- Debug logging.
- Trace export.
- Dead-letter route.

Sau đó quét output test để xác nhận canary không xuất hiện. Không dùng credential production thật làm test fixture.

### 19.2. Test rotation

Mô phỏng:
1. Worker đọc version A.
2. Secret manager chuyển alias sang version B.
3. Worker refresh theo policy.
4. Connector mới xác thực bằng B.
5. Connector cũ được drain.
6. Version A bị revoke.
7. Pipeline tiếp tục xử lý mà không phát sinh lỗi vượt ngưỡng.

## 20. Xử lý khi secret bị lộ

Khi phát hiện secret trong log, trace, repository hoặc artifact:

1. Xác định loại credential, phạm vi quyền và tài nguyên bị ảnh hưởng.
2. Revoke hoặc rotate credential theo quy trình khẩn cấp.
3. Chặn hoặc giới hạn identity đáng ngờ nếu cần.
4. Kiểm tra audit log để xác định việc sử dụng trái phép.
5. Xác định mọi bản sao: log backend, trace store, CI artifact, dump, DLQ, cache và repository history.
6. Hạn chế truy cập các bản sao và xử lý theo retention/incident policy.
7. Giữ bằng chứng audit cần thiết cho điều tra; không xóa dấu vết trái quy trình.
8. Sửa nguồn rò rỉ và thêm regression test.
9. Kiểm tra credential mới hoạt động và credential cũ đã bị vô hiệu hóa.
10. Ghi lại nguyên nhân, phạm vi và hành động khắc phục.

Chỉ xóa dòng log khỏi dashboard không thu hồi credential. Nếu token đã bị lộ, cần revoke/rotate ngay cả khi đã che log hiển thị.

## 21. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đặt password trong PipelineOptions | Secret có thể đi vào graph/job metadata | Chỉ truyền secret reference |
| Fetch secret ở máy submit | Có thể serialize credential vào worker task | Fetch tại worker runtime |
| Capture token trong closure | Credential bị giữ hoặc serialize | Dùng runtime provider |
| Ghi full request/response | Lộ header/body | Allowlist và redact |
| Log exception message thô | URL/SQL/header có thể chứa secret | Log error type/code đã chuẩn hóa |
| Đưa token vào trace baggage | Token lan qua nhiều service | Chỉ propagate trace context cần thiết |
| Dùng secret làm metric label | Rò rỉ và high cardinality | Dùng label hữu hạn, không nhạy cảm |
| Cache secret vô thời hạn | Rotation không có hiệu lực | TTL/refresh có kiểm soát |
| Chỉ rotate trong secret manager | Connection pool vẫn dùng credential cũ | Recreate/drain client |
| Cấp quyền đọc toàn bộ secret store | Tăng blast radius | Least privilege |
| Dùng env/CLI làm vault | Process inspection hoặc dump có thể lộ | Workload identity và secret manager |
| Cho rằng masking regex đủ | Bỏ sót format mới | Allowlist trước, masking bổ sung |
| Mở heap dump cho mọi developer | Credential trong memory bị lộ | Access control, encryption, audit |
| Retry 401 vô hạn | Tạo tải và che giấu credential lỗi | Refresh có giới hạn, phân loại lỗi |

## 22. Bài tập thực hành

Một pipeline streaming nhận OrderEvent từ broker, ghi dữ liệu vào database và gọi API đối tác. Pipeline chạy liên tục trên nhiều worker. Mỗi worker dùng database password và API token. Log/trace được export về một observability backend tập trung.

Hiện tại:
- Database password nằm trong file cấu hình được đóng gói cùng job.
- API token được truyền qua constructor của transform.
- HTTP debug logger ghi toàn bộ header.
- Exception handler ghi nguyên request URL.
- Token được đưa vào MDC để callback bất đồng bộ sử dụng.
- Secret rotation yêu cầu restart toàn bộ job.

Yêu cầu:

1. Phân loại từng giá trị cấu hình thành public config, secret hoặc dữ liệu nhạy cảm.
2. Thiết kế workload identity để worker đọc đúng secret từ secret manager.
3. Sửa PipelineOptions/transform constructor để chỉ mang secret reference.
4. Xác định nơi khởi tạo connector và nơi refresh credential.
5. Đề xuất cách xử lý API token ngắn hạn và database connection pool khi rotation.
6. Thiết kế allowlist log cho connector operation.
7. Xác định header và URL component phải redact.
8. Loại bỏ secret khỏi MDC, CompletableFuture closure và Reactive Streams context.
9. Đề xuất metric label và trace attribute an toàn.
10. Thiết kế audit policy cho secret access và heap dump.
11. Viết test canary secret đi qua timeout, retry, exception và DLQ.
12. Lập quy trình rotate/revoke nếu token bị lộ trong trace backend.
13. Xác định cách kiểm tra checkpoint/serialized graph không chứa credential.
14. Đề xuất rollout credential mới mà không làm gián đoạn pipeline.

### Gợi ý đối chiếu

- Worker runtime identity đọc secret theo resource reference và least privilege.
- Secret không nằm trong graph, closure, state hoặc checkpoint.
- Connector lấy credential tại runtime; client hỗ trợ refresh nếu có.
- Database pool cần tạo connection mới và drain connection cũ.
- HTTP logger chỉ ghi header allowlist; bỏ Authorization, Cookie, Set-Cookie, Proxy-Authorization và X-Api-Key.
- Log exception type/error code đã chuẩn hóa; không log URL hoặc message thô.
- MDC/trace baggage chỉ chứa correlation metadata không bí mật.
- Metric label dùng connector, operation, outcome và error category.
- Canary test quét log, trace, metric, DLQ và artifact.
- Khi lộ token, revoke/rotate, kiểm tra audit, giới hạn truy cập bản sao và giữ bằng chứng điều tra.
- Rotation có thể dùng dual-credential overlap, refresh worker, chuyển traffic rồi revoke version cũ.

## 23. Ghi nhớ

- Secret gồm password, API key, bearer/refresh token, private key và credential xác thực; dữ liệu nghiệp vụ nhạy cảm cần policy riêng.
- Workload identity và least privilege giảm nhu cầu phân phối key dài hạn.
- Pipeline graph, options, closure và checkpoint chỉ nên chứa secret reference.
- Worker lấy secret tại runtime và giữ bản sao trong thời gian ngắn nhất.
- Connector và connection pool phải có kế hoạch refresh/rotation, không chỉ đổi giá trị trong secret manager.
- Không log full URL, header, payload hoặc exception message chưa được kiểm soát.
- Metric label, trace attribute, baggage và MDC không được chứa credential.
- Sampling không phải redaction; phải lọc trước khi export.
- Heap dump, thread dump, JFR, checkpoint và DLQ cũng có thể chứa dữ liệu nhạy cảm.
- Rotation cần version, overlap, refresh, connection drain và revoke.
- Audit cần ghi nhận việc đọc/thay đổi secret và truy cập observability artifact.
- Khi secret bị lộ, revoke/rotate credential, kiểm tra bản sao và giữ bằng chứng theo incident policy.

Quản lý bí mật trong dataflow đòi hỏi kiểm soát **nơi secret được tạo, danh tính nào được đọc, thời điểm connector sử dụng và mọi nơi dữ liệu có thể bị sao chép**. Giữ credential ngoài graph và observability payload, kết hợp runtime identity, rotation và allowlist logging sẽ giảm đáng kể nguy cơ lộ bí mật trong pipeline phân tán.
