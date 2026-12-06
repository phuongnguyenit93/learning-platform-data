# Baggage và nguy cơ lan truyền bí mật sang dịch vụ khác

OpenTelemetry Baggage cho phép mang các cặp key-value theo execution context và truyền chúng qua ranh giới dịch vụ. Ví dụ, một ứng dụng có thể truyền `tenant.tier=standard` hoặc `workflow.kind=checkout` từ API gateway đến các dịch vụ downstream để bổ sung ngữ cảnh cho xử lý và chẩn đoán.

Khả năng truyền xuyên dịch vụ cũng tạo ra rủi ro bảo mật: mọi baggage được inject vào HTTP request hoặc message có thể đi qua nhiều process, proxy, broker và hệ thống ghi log. Nếu một service đưa access token, session secret, email hoặc dữ liệu cá nhân vào baggage, thông tin đó có thể lan rộng ra ngoài phạm vi ban đầu. Baggage là metadata phục vụ context propagation; nó không phải kho bí mật, cơ chế xác thực hay kênh truyền business payload.

## 1. Baggage là gì?

Baggage là tập hợp các cặp key-value gắn với OpenTelemetry Context. Khi propagator phù hợp được cấu hình, các entry có thể được inject vào request outbound và extract ở process nhận. Nhờ đó, một giá trị ngữ cảnh có thể đi cùng trace qua nhiều dịch vụ.

Ví dụ header W3C Baggage:

```http
baggage: tenant.tier=standard,workflow.kind=checkout
```

Header `baggage` theo W3C biểu diễn các member dạng key-value, có thể kèm properties. Giá trị chứa ký tự đặc biệt phải tuân theo quy tắc encoding của chuẩn. Ứng dụng nên dùng propagator của OpenTelemetry thay vì tự ghép, parse hoặc encode header bằng chuỗi thủ công.

Baggage khác với các thành phần context khác:

| Thành phần | Mục đích | Phạm vi điển hình |
|---|---|---|
| Trace ID | Nhóm spans của một distributed trace | Xuyên suốt trace |
| Span ID | Định danh một thao tác trong trace | Một span |
| Baggage | Mang metadata key-value theo context | Có thể truyền qua nhiều service/hop |
| Span attributes | Mô tả một span để truy vấn/phân tích | Span cụ thể |
| Resource attributes | Nhận diện nguồn phát telemetry | Service/process/resource |
| `tracestate` | Mang thông tin trace vendor-specific theo W3C Trace Context | Theo trace context |
| Business payload | Dữ liệu nghiệp vụ mà API/message cần xử lý | Theo contract của ứng dụng |

Baggage không tự động trở thành span attributes hoặc log fields. Muốn truy vấn một giá trị baggage trong backend, ứng dụng hoặc instrumentation phải chủ động sao chép giá trị đã được cho phép vào telemetry phù hợp. Việc sao chép đó cần được kiểm soát để không làm lộ dữ liệu nhạy cảm.

## 2. Baggage được truyền qua các dịch vụ như thế nào?

Một luồng HTTP điển hình:

1. Gateway hoặc service tạo baggage entry và đặt nó vào Context hiện hành.
2. HTTP client instrumentation lấy Context và inject các propagators được cấu hình vào request headers.
3. Request mang `traceparent` và có thể mang thêm `baggage`.
4. HTTP server instrumentation extract headers ở dịch vụ nhận và đặt context vào execution scope.
5. Code downstream có thể đọc baggage hiện hành; các lời gọi tiếp theo có thể tiếp tục inject baggage nếu propagator được bật.

```mermaid
sequenceDiagram
    participant G as API Gateway
    participant O as order-api
    participant P as payment-api
    participant I as inventory-api
    G->>O: Request + traceparent + baggage
    Note over O: Extract Context
    O->>P: HTTP call + propagated baggage
    Note over P: Extract Context
    P->>I: HTTP call + propagated baggage
    Note over I: Extract Context
```

Các giá trị được truyền đi phụ thuộc propagator, instrumentation và cách Context được giữ trong luồng thực thi. Nếu một ứng dụng không cấu hình Baggage propagator hoặc một thư viện không inject/extract Context, baggage có thể không được truyền. Ngược lại, nếu bật propagation rộng, một entry có thể đi xa hơn dự định.

## 3. Vì sao baggage có thể làm lộ bí mật?

Baggage thường được vận chuyển trong HTTP headers hoặc message metadata. Header có thể được nhìn thấy bởi nhiều thành phần trung gian và được ghi lại ở nhiều nơi:

- Reverse proxy, ingress controller và API gateway.
- Access logs, request dumps và debug logs.
- HTTP client/server instrumentation nếu cấu hình capture headers.
- Service downstream và các thư viện có quyền đọc request context.
- Message broker, topic retention, dead-letter queue và consumer logs.
- Hệ thống telemetry nếu ứng dụng sao chép baggage sang span/log attributes.

Một giá trị được tạo ở service A có thể đi qua B, C và D. Mỗi hop làm tăng số hệ thống cần bảo vệ. Baggage header không có cơ chế mã hóa hoặc xác thực riêng; TLS bảo vệ đường truyền giữa các điểm kết nối nhưng không ngăn endpoint, proxy hoặc log pipeline được phép đọc header.

Vì vậy, không đưa các giá trị sau vào baggage:

- Password, API key, client secret, private key hoặc credential database.
- Access token, refresh token, bearer token, session cookie hoặc CSRF token.
- Authorization decision, thông tin xác thực hoặc dữ liệu dùng để cấp quyền.
- Số thẻ thanh toán, mã bảo mật thẻ, tài khoản ngân hàng hoặc dữ liệu tài chính nhạy cảm.
- Email, số điện thoại, địa chỉ, số định danh cá nhân hoặc thông tin sức khỏe.
- Request/response body, SQL bind values hoặc object nghiệp vụ đầy đủ.

Không đưa secret vào baggage ngay cả khi dự định chỉ truyền qua một service. Khi context được inject, ứng dụng có thể không kiểm soát hết các hop và nơi lưu header.

## 4. Baggage không phải cơ chế xác thực hoặc phân quyền

Baggage header do caller gửi đến có thể bị giả mạo. Một client bên ngoài có thể tự gửi:

```http
baggage: tenant.tier=gold,authorization.role=admin
```

Service không được tin các giá trị này để quyết định tenant, quyền truy cập, giá, hạn mức, routing bảo mật hoặc feature entitlement. Quyết định xác thực và phân quyền phải dựa trên security context được xác minh bởi authentication/authorization layer, chẳng hạn token đã được kiểm tra chữ ký, issuer, audience và claims.

Baggage có thể mang một nhãn chẩn đoán như `tenant.tier=gold` sau khi service xác thực tenant và tạo lại giá trị từ nguồn đáng tin cậy. Downstream vẫn phải coi metadata được propagate là context hỗ trợ quan sát, không phải bằng chứng quyền hạn. Nếu giá trị cần thiết cho logic nghiệp vụ, hãy truyền trong request/message contract và xác minh theo quy tắc domain.

## 5. Chỉ truyền dữ liệu tối thiểu và có allowlist

Thiết kế an toàn bắt đầu bằng câu hỏi: downstream thực sự cần biết điều gì? Nếu mục tiêu là phân loại trace theo loại workflow, một giá trị enum như `workflow.kind=checkout` có thể đủ. Không cần truyền toàn bộ user profile hoặc request headers.

Ví dụ các giá trị có thể cân nhắc sau khi được phê duyệt:

| Key | Giá trị mẫu | Điều kiện |
|---|---|---|
| `workflow.kind` | `checkout` | Tập giá trị nhỏ, không chứa dữ liệu người dùng |
| `tenant.tier` | `standard` | Chỉ tạo sau khi xác thực tenant; không dùng để cấp quyền |
| `deployment.ring` | `canary` | Metadata vận hành không nhạy cảm |
| `request.class` | `interactive` | Enum được kiểm soát, không phải raw URL hoặc payload |

Allowlist key cần được quản lý tập trung. Mỗi key nên có chủ sở hữu, mục đích, kiểu dữ liệu, nguồn tạo, nơi được phép propagate và thời hạn cần thiết. Không cho phép copy toàn bộ inbound baggage rồi forward nguyên trạng.

Một chính sách egress có thể chỉ giữ `workflow.kind` và `tenant.tier` đã được xác minh; xóa mọi key khác trước khi gửi ra ngoài trust boundary. Với partner hoặc dịch vụ bên thứ ba, mặc định không forward baggage nội bộ nếu chưa có thỏa thuận rõ.

## 6. Cấu hình propagator trong Java/Spring Boot

Với Java agent hoặc SDK autoconfigure, có thể khai báo propagators qua biến môi trường:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

`tracecontext` xử lý W3C Trace Context như `traceparent`/`tracestate`; `baggage` bật W3C Baggage propagation. Tên propagator và khả năng cấu hình phụ thuộc phiên bản agent/SDK. Hãy kiểm tra đúng phiên bản đang dùng và chỉ bật baggage propagation nếu ứng dụng có nhu cầu rõ ràng.

Nếu dùng Spring Boot starter, xác nhận starter đang dùng có đọc cấu hình propagator này và HTTP/message instrumentation có dùng OpenTelemetry Context. Với SDK tự cấu hình, cần đăng ký Baggage propagator trong `ContextPropagators`; không nên giả định chỉ thêm OpenTelemetry API là baggage tự được inject vào mọi thư viện.

## 7. Tạo baggage an toàn bằng OpenTelemetry Java API

Ví dụ tạo baggage với các giá trị phân loại đã được kiểm soát:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void processCheckout() {
    Baggage baggage = Baggage.builder()
            .put("workflow.kind", "checkout")
            .put("tenant.tier", "standard")
            .build();

    try (Scope scope = baggage.storeInContext(Context.current()).makeCurrent()) {
        performCheckout();
    }
}
```

Khi scope đóng, Context trước đó được khôi phục. Các HTTP client hoặc messaging instrumentation có hỗ trợ propagation có thể inject baggage khi gửi request/message trong scope này và propagator được bật.

Ví dụ này không đặt `tenant.id`, email hoặc token vào baggage. Nếu cần tenant context, hãy đánh giá xem một tier enum có đáp ứng mục đích quan sát hay không. Nếu cần định danh tenant cho nghiệp vụ, dùng contract nghiệp vụ và kiểm soát quyền truy cập riêng.

## 8. Đọc baggage và chỉ sử dụng giá trị đã xác minh

Service nhận có thể đọc baggage hiện hành:

```java
import io.opentelemetry.api.baggage.Baggage;

String workflowKind = Baggage.current().getEntryValue("workflow.kind");
```

Giá trị extract từ request bên ngoài vẫn là dữ liệu không đáng tin cậy. Cần kiểm tra key có nằm trong allowlist, value có thuộc tập enum được phép và độ dài có nằm trong giới hạn không. Nếu giá trị được dùng cho telemetry, ghi rõ đó là giá trị do caller cung cấp hay do service đã xác minh.

Không dùng baggage làm nguồn dữ liệu duy nhất cho business decision. Không dùng `tenant.tier` từ header để quyết định quyền truy cập, giá sản phẩm hoặc hạn mức. Nếu cần một giá trị đáng tin cậy, lấy từ authentication principal hoặc hệ thống domain sau khi xác minh.

## 9. Không tự động sao chép mọi baggage entry vào spans hoặc logs

Baggage propagation và telemetry enrichment là hai hoạt động riêng. Một entry có thể được truyền đến downstream mà không xuất hiện trong span attributes. Ngược lại, khi ứng dụng copy baggage vào spans/logs, giá trị đó có thể được lưu lâu hơn trong backend và được nhiều người truy cập.

Nếu cần ghi một trường vào span, hãy copy có chọn lọc:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.api.trace.Span;

String workflowKind = Baggage.current().getEntryValue("workflow.kind");
if (workflowKind != null && ALLOWED_WORKFLOW_KINDS.contains(workflowKind)) {
    Span.current().setAttribute("workflow.kind", workflowKind);
}
```

Đoạn code chỉ minh họa copy một giá trị enum đã được kiểm tra. Không tạo một vòng lặp đưa toàn bộ baggage vào attributes. Nếu baggage chứa key không được phép hoặc giá trị không hợp lệ, bỏ qua hoặc loại bỏ nó theo chính sách.

Tương tự, không tự động đưa toàn bộ baggage vào MDC, structured logs hoặc metric attributes. Metric dimensions cần tập giá trị nhỏ; định danh động có thể làm tăng cardinality. Nếu cần truy vấn theo một thuộc tính, xác định signal và nơi lưu phù hợp.

## 10. Ranh giới tin cậy: lọc baggage inbound và egress

Một ứng dụng nên có chính sách rõ ở hai hướng:

- **Inbound:** không tin baggage từ Internet hoặc caller không cùng trust domain. Strip toàn bộ hoặc chỉ chấp nhận key allowlist sau khi xác minh nguồn.
- **Egress:** chỉ inject những key cần thiết đến service đích. Không forward baggage nội bộ đến partner hoặc third-party mặc định.

```mermaid
flowchart TD
    A[External request + baggage bất kỳ] --> B[Ingress gateway]
    B --> C[Strip / validate / allowlist]
    C --> D[Internal service Context]
    D --> E[Egress policy]
    E --> F[Downstream được phép]
    E --> G[Third-party: bỏ baggage nội bộ]
```

Ở ingress, có thể loại bỏ header `baggage` đến từ caller không tin cậy rồi để ứng dụng tạo baggage mới từ dữ liệu đã xác thực. Nếu cần chấp nhận một số key, validate cả tên, độ dài và tập giá trị; không chỉ kiểm tra header có tồn tại.

Ở egress, policy nên dựa trên đích đến và trust domain. Một request đến service nội bộ đã được phê duyệt có thể nhận một số metadata vận hành; request đến dịch vụ thanh toán bên ngoài không nên tự động nhận baggage nội bộ của tổ chức.

## 11. Kiểm soát kích thước, số entry và cardinality

Baggage đi qua HTTP headers hoặc message metadata nên làm tăng kích thước request. Một client có thể gửi nhiều entry hoặc value rất dài để làm tăng chi phí parse, memory và network. Proxy/server cũng có giới hạn tổng header size.

Thiết lập giới hạn tại các lớp liên quan:

- Số baggage members được chấp nhận.
- Độ dài key và value.
- Tổng kích thước header sau encoding.
- Tập ký tự và định dạng value được phép.
- Số hop hoặc trust boundary mà baggage được phép đi qua.
- Số key được copy sang span/log attributes.

Các thư viện và proxy có thể áp dụng giới hạn khác nhau. Không dựa vào một giới hạn mặc định chung cho mọi Java agent, SDK, gateway và message broker. Kiểm tra hành vi thực tế và cấu hình giới hạn ở ingress trước khi nhận traffic không tin cậy.

Tránh các giá trị cardinality cao như user ID, email, session ID, order ID hoặc request ID nếu chúng không cần thiết để propagation. Baggage không phải nơi vận chuyển mọi định danh để truy vấn telemetry. Dùng Trace ID/Span ID cho trace correlation; business ID chỉ đưa vào signal phù hợp sau khi được đánh giá.

## 12. Baggage trong xử lý bất đồng bộ và message broker

Message headers có thể giữ trace context và baggage khi message được publish. Broker có thể lưu header trong retention, replication, dead-letter queue hoặc bản backup. Consumer có thể đọc lại message sau nhiều giờ hoặc chuyển message sang một hệ thống khác.

Do đó, baggage trong message có thể có vòng đời dài hơn HTTP request ban đầu. Không đưa credential, session secret hoặc PII vào baggage chỉ vì message broker nằm trong mạng nội bộ. Cần kiểm tra:

- Producer có inject baggage vào message headers không.
- Consumer có extract baggage không.
- Broker lưu header trong bao lâu và ai có quyền đọc topic.
- Retry/DLQ có sao chép header sang hệ thống khác không.
- Có consumer bên thứ ba hoặc analytics pipeline nhận cùng message không.
- Baggage có được lọc trước khi publish hoặc forward sang topic khác không.

Nếu message cần business metadata như `order.id`, đặt nó trong payload theo schema nghiệp vụ và bảo vệ như dữ liệu nghiệp vụ. Baggage chỉ mang context tối thiểu cần thiết cho propagation/observability.

## 13. Collector có thể làm gì và không thể làm gì với baggage?

Collector nhận OTLP telemetry từ SDK/agent. Baggage header được truyền trong HTTP request giữa các ứng dụng không tự động trở thành một phần của OTLP span/log record. Nếu ứng dụng không copy baggage vào telemetry, Collector thường không có header baggage gốc để lọc.

Collector processors như `attributes`, `transform` hoặc `filter` có thể xóa/biến đổi các giá trị đã được copy vào span attributes, log attributes hoặc các context telemetry được hỗ trợ. Chúng không thể thu hồi header đã được gửi từ service A đến service B hoặc xóa bản ghi header mà reverse proxy đã lưu trước đó.

Vì vậy:

- Lọc baggage inbound/egress tại gateway hoặc ứng dụng trước khi inject.
- Không copy baggage không cần thiết vào OTLP attributes.
- Dùng Collector redaction như lớp bảo vệ bổ sung cho telemetry đã nhận.
- Kiểm tra proxy access logs, application logs và broker headers riêng; Collector không quản lý mọi bản sao đó.

## 14. Bảo vệ logging và debug tooling

Không log nguyên header `baggage` trong production. Khi cần debug propagation, chỉ ghi tên key đã allowlist hoặc trạng thái có/không có entry, không ghi value nhạy cảm.

Kiểm tra các cấu hình capture request/response headers của Java agent và HTTP instrumentation. Nếu bật capture rộng, `baggage` có thể bị ghi vào span attributes hoặc logs. Chỉ capture các header không nhạy cảm đã được duyệt; loại bỏ `authorization`, `cookie`, `baggage` nếu không có lý do cụ thể và policy bảo vệ tương ứng.

Debug dumps, exception messages, proxy logs và message inspection tools cũng có thể lộ header. Hạn chế quyền truy cập, thời gian bật debug và retention của các công cụ này.

## 15. Xử lý baggage không hợp lệ hoặc độc hại

Service nhận cần coi baggage là input bên ngoài và xử lý an toàn:

1. Giới hạn tổng kích thước header trước khi parse.
2. Từ chối hoặc loại key không nằm trong allowlist.
3. Kiểm tra value theo enum/format đã định nghĩa.
4. Loại ký tự điều khiển và định dạng có thể gây log injection nếu value được dùng trong log.
5. Không dùng value để tạo SQL, shell command, URL hoặc biểu thức truy vấn.
6. Không cho phép key trùng hoặc giá trị mơ hồ nếu contract không quy định.
7. Không forward nguyên baggage chưa được kiểm tra.

Nếu header malformed, xử lý theo policy của gateway/propagator; không làm request nghiệp vụ thất bại chỉ vì telemetry metadata không hợp lệ, trừ khi tổ chức có contract rõ yêu cầu từ chối. Không tự viết parser đơn giản cho W3C Baggage vì encoding và properties có quy tắc riêng.

## 16. Ví dụ chính sách allowlist cho một luồng nội bộ

Một hệ thống checkout chỉ cần hai metadata vận hành. Có thể mô tả policy:

| Key | Nguồn được tin | Value được phép | Có forward ra partner? | Có copy vào span? |
|---|---|---|---|---|
| `workflow.kind` | API gateway nội bộ sau routing | `checkout`, `refund` | Không | Có, nếu cần phân tích |
| `tenant.tier` | Identity/tenant service đã xác minh | `standard`, `premium` | Không | Có, nếu policy cho phép |
| `authorization` | Không cho phép | Không có | Không | Không |
| `user.email` | Không cho phép trong baggage | Không có | Không | Không |
| `session.token` | Không cho phép | Không có | Không | Không |

Khi request đến từ Internet, gateway loại bỏ baggage caller gửi lên. Sau khi xác thực và phân loại request, gateway tạo baggage mới chỉ với hai key được duyệt. Egress policy chỉ forward chúng đến service nội bộ thuộc trust domain. Khi gọi partner, baggage nội bộ bị loại; partner chỉ nhận business payload và credentials qua kênh bảo mật riêng.

## 17. Kiểm thử chính sách baggage

Trước khi triển khai, kiểm thử cả propagation hợp lệ và các trường hợp không tin cậy:

1. Gửi request có baggage hợp lệ và xác nhận chỉ key allowlist được extract.
2. Gửi `authorization`, cookie, token, email và session ID giả lập; xác nhận bị strip và không xuất hiện ở downstream.
3. Gửi key không biết, key trùng, value quá dài và header vượt giới hạn.
4. Kiểm tra percent-encoding và ký tự đặc biệt theo W3C Baggage.
5. Xác nhận Java agent/Spring integration inject đúng header khi context đang active.
6. Xác nhận downstream extract được key hợp lệ và không tin key do caller tự gửi.
7. Kiểm tra egress đến third-party không mang baggage nội bộ.
8. Kiểm tra message broker, retry topic và DLQ không giữ dữ liệu nhạy cảm.
9. Kiểm tra access logs, debug logs, spans và logs không ghi raw baggage.
10. Kiểm tra Collector redaction cho các baggage values đã được copy vào telemetry attributes.

Dùng dữ liệu giả lập, không dùng token hoặc PII production để kiểm thử. Một test chỉ xác nhận `traceparent` hoạt động không chứng minh baggage policy an toàn; cần kiểm tra riêng header `baggage` và từng trust boundary.

## 18. Khi phát hiện bí mật đã lan truyền qua baggage

Nếu credential hoặc dữ liệu nhạy cảm đã được đưa vào baggage:

- Ngừng inject/forward key đó và cập nhật allowlist ở ingress/egress.
- Rotate hoặc revoke credential nếu giá trị là secret có thể sử dụng.
- Xác định các service, proxy, broker, topic, DLQ và log store đã nhận header.
- Kiểm tra access logs, debug dumps, trace attributes, backups và retention.
- Xóa hoặc hạn chế bản sao theo quy trình incident response và yêu cầu lưu trữ.
- Rà soát instrumentation capture headers và policy copy baggage vào attributes.
- Thêm test regression để key nhạy cảm không thể được propagate trở lại.

Chỉ xóa giá trị ở service nguồn là chưa đủ nếu header đã được forward và lưu ở các hop trước đó. Xử lý sự cố cần theo dõi toàn bộ đường đi của dữ liệu.

## 19. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đưa access token vào baggage | Token có thể đến nhiều service, proxy và log store | Không đưa credential vào baggage; dùng authentication channel riêng |
| Tin `tenant.tier` do caller gửi | Caller có thể giả mạo context và ảnh hưởng logic | Strip/validate inbound baggage; lấy quyền từ identity context đã xác minh |
| Copy toàn bộ baggage vào span attributes | Bí mật và PII được lưu lâu trong telemetry | Chỉ copy key allowlist và value đã kiểm tra |
| Forward baggage đến third-party | Metadata nội bộ rời khỏi trust domain | Dùng egress allowlist theo đích đến |
| Ghi nguyên baggage header vào access log | Header values bị nhân bản vào log storage | Redact header và chỉ ghi metadata không nhạy cảm |
| Đưa ID động vào baggage rồi thành metric labels | Cardinality tăng mạnh | Dùng trace context/exemplar; giới hạn metric dimensions |
| Nghĩ Collector có thể xóa mọi baggage header | Header đã được truyền giữa services trước Collector | Lọc tại ingress/egress; Collector chỉ xử lý telemetry đã nhận |
| Không giới hạn kích thước baggage | Tăng request size, memory và nguy cơ DoS | Giới hạn số entry, độ dài và tổng header size |
| Dùng baggage làm business payload | Metadata thiếu schema, retention và validation phù hợp | Dùng request/message contract cho dữ liệu nghiệp vụ |
| Không kiểm tra broker/DLQ | Baggage nhạy cảm tồn tại lâu trong message storage | Kiểm tra headers, retention, ACL và redaction trước publish |

## Checklist triển khai

- [ ] Chỉ bật Baggage propagator khi có mục đích cụ thể.
- [ ] Không đưa password, token, cookie, credential, PII hoặc payment data vào baggage.
- [ ] Xem inbound baggage là dữ liệu không đáng tin cậy.
- [ ] Strip hoặc validate baggage tại ingress theo allowlist.
- [ ] Chỉ forward key cần thiết đến downstream thuộc trust domain phù hợp.
- [ ] Không forward baggage nội bộ đến third-party mặc định.
- [ ] Giới hạn số entry, độ dài value và tổng kích thước header.
- [ ] Không dùng baggage để xác thực, phân quyền hoặc thay thế business payload.
- [ ] Không tự động copy toàn bộ baggage vào spans, logs hoặc metrics.
- [ ] Kiểm tra HTTP instrumentation, proxy logs và broker headers có capture baggage không.
- [ ] Dùng Collector redaction bổ sung cho telemetry attributes đã được copy.
- [ ] Kiểm thử malformed headers, spoofing, oversized baggage, fan-out và egress.
- [ ] Có quy trình rotate/revoke và xử lý các bản sao nếu secret đã bị lan truyền.

Baggage giúp mang metadata nhỏ theo Context qua nhiều dịch vụ, nhưng mỗi lần inject đều mở rộng phạm vi nơi dữ liệu có thể bị đọc hoặc lưu lại. Hãy chỉ truyền key allowlist, tạo giá trị từ nguồn đã xác minh, loại baggage không tin cậy tại ranh giới mạng và không đưa secret/PII vào header. Giữ Baggage tách biệt với trace identifiers, span attributes và business payload sẽ giúp ứng dụng Java/Spring Boot duy trì context hữu ích mà không biến propagation thành đường lan truyền bí mật.
