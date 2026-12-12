# Kế hoạch áp dụng cho hệ thống cũ và dịch vụ bên thứ ba

Một tổ chức hiếm khi bắt đầu contract testing từ một hệ thống hoàn toàn mới. Thực tế thường là mạng lưới gồm monolith đã vận hành nhiều năm, batch jobs, cơ sở dữ liệu dùng chung, API nội bộ thiếu tài liệu, dịch vụ SaaS và API của nhà cung cấp bên ngoài. Một số provider có thể sửa code và chạy test trong CI; một số khác chỉ cung cấp sandbox, tài liệu hoặc môi trường production. Nếu áp dụng cùng một quy trình Pact hay Spring Cloud Contract cho tất cả, nhóm dễ tạo ra nhiều contract nhưng không có bằng chứng tương thích đáng tin cậy.

Kế hoạch phù hợp cần bắt đầu từ **ranh giới tích hợp, quyền kiểm soát và bằng chứng có thể thu thập**. Với provider nội bộ có source code, có thể chạy provider verification trên implementation thật. Với hệ thống cũ khó thay đổi, có thể đặt adapter/facade để tạo ranh giới kiểm thử ổn định. Với dịch vụ bên thứ ba, consumer thường kiểm soát client và adapter của mình nhưng không kiểm soát provider implementation; khi đó cần kết hợp consumer contract, sandbox/certification, schema checks, simulator và giám sát production.

Bài học này xây dựng lộ trình áp dụng contract testing cho hệ thống legacy và third-party services trong Java/Spring. Mục tiêu là giúp nhóm chọn đúng phạm vi, triển khai theo từng giai đoạn, phân loại bằng chứng, xử lý thay đổi API và đưa compatibility checks vào CI/CD mà không tạo cảm giác an toàn giả.

## 1. Bắt đầu bằng bản đồ tích hợp

Đừng bắt đầu bằng việc cài Pact plugin cho mọi repository. Trước hết, lập danh sách những tương tác có rủi ro thay đổi hoặc gây gián đoạn.

| Hệ thống/provider | Loại tích hợp | Quyền kiểm soát | Cách kiểm thử phù hợp |
|---|---|---|---|
| Customer monolith | REST nội bộ | Có source, release theo đợt | Adapter tests và provider verification nếu có thể |
| Billing legacy | SOAP/XML, batch | Source hạn chế, owner khác | Characterization test, adapter contract, test environment |
| Inventory service | REST/JSON | Team nội bộ sở hữu | Pact provider verification hoặc SCC |
| Payment gateway | REST bên thứ ba | Không có source provider | Consumer contract, sandbox và certification |
| Address validation SaaS | REST bên thứ ba | Vendor quản lý | Consumer contract, adapter test, sandbox/quota |
| Data warehouse feed | File/CSV theo lịch | Nhiều team cùng quản lý | Schema/file contract, sample validation và reconciliation |

Mỗi tích hợp cần có tối thiểu:

- Consumer owner và provider/vendor owner.
- Giao thức, endpoint/topic/file format và authentication model.
- Tần suất gọi, mức độ quan trọng và tác động khi lỗi.
- Ai có thể thay đổi provider implementation hoặc schema.
- Có sandbox/test environment, changelog và deprecation notice không.
- Dữ liệu test có thể tạo mới và cô lập ở đâu.
- Có log, metrics, trace hoặc deployment inventory nào để xác minh runtime.

Inventory không cần hoàn hảo mới bắt đầu. Chọn một vài ranh giới có owner rõ, có khả năng kiểm thử và có rủi ro đủ lớn để chứng minh giá trị trước.

## 2. Phân loại theo quyền kiểm soát provider

Quyền kiểm soát quyết định loại contract test và mức bằng chứng có thể đạt được.

| Mức kiểm soát | Ví dụ | Cách tiếp cận chính |
|---|---|---|
| Toàn quyền | Provider service do team sở hữu | Consumer contract + provider verification trên implementation thật |
| Có quyền phối hợp | Monolith hoặc service do team khác trong tổ chức sở hữu | Consumer contract, provider verification qua CI của owner |
| Kiểm soát một lớp trung gian | Legacy/SOAP system được gọi qua adapter | Contract cho adapter boundary, characterization test cho legacy behavior |
| Không kiểm soát provider | API SaaS/third-party | Consumer contract, client adapter test, sandbox/certification và monitoring |
| Chỉ nhận dữ liệu theo lịch | Batch file, SFTP, event export | Schema/file contract, validation trước import, reconciliation |

Không nên gọi mọi test dùng mock là provider contract verification. Nếu provider implementation không được chạy, kết quả chỉ chứng minh consumer hoặc adapter hoạt động với ví dụ đã định nghĩa. Cần ghi rõ nguồn bằng chứng để người đọc không nhầm giữa “consumer expectations passed” và “provider đã xác minh tương thích”.

## 3. Chọn điểm bắt đầu theo rủi ro

Hệ thống cũ không mặc nhiên là ứng viên đầu tiên. Một API mới nhưng có nhiều consumer và thay đổi thường xuyên có thể đem lại lợi ích lớn hơn một batch job ổn định, ít người dùng.

Đánh giá mỗi tích hợp theo tác động nghiệp vụ, số consumer, tần suất thay đổi, lịch sử incident, khả năng tái tạo test data, khả năng tự động hóa CI và chi phí duy trì contract. Ví dụ:

| Tích hợp | Tác động | Thay đổi | Tự động hóa | Ưu tiên |
|---|---|---|---|---|
| Inventory REST | Cao | Cao | Cao | Cao |
| Billing SOAP | Cao | Trung bình | Trung bình | Cao, qua adapter |
| Payment gateway | Rất cao | Vendor-controlled | Trung bình | Cao, consumer boundary |
| Address lookup | Trung bình | Thấp | Cao | Trung bình |
| Nightly CSV export | Cao | Thấp | Cao | Trung bình |

Điểm số chỉ hỗ trợ thảo luận. Không dùng tổng điểm để bỏ qua dependency có yêu cầu pháp lý, bảo mật hoặc vận hành riêng.

## 4. Thiết lập nguyên tắc contract chung

Trước khi tạo nhiều Pact hoặc SCC contracts, thống nhất quy ước:

1. Mỗi contract có consumer/provider identity ổn định.
2. Mỗi tương tác có owner và mục đích nghiệp vụ rõ.
3. Contract chỉ giữ field, header và semantics consumer cần.
4. Dữ liệu mẫu là synthetic, không lấy trực tiếp từ production.
5. Matcher thể hiện đúng mức linh hoạt được chấp nhận.
6. Version ứng dụng và contract revision phải truy vết được.
7. Provider verification chỉ được đánh dấu thành công khi chạy trên implementation/provider environment xác định.
8. Third-party provider không được ghi là đã provider-verified nếu nhóm không chạy được implementation của họ.
9. Contract có lifecycle như proposed, verified/accepted, released và deprecated.
10. Có cách xử lý breaking change, consumer cũ và message/file còn tồn tại.

Các quy ước này giúp những dự án khác nhau tạo ra bằng chứng có thể so sánh, kể cả khi một dự án dùng Pact và dự án khác dùng Spring Cloud Contract.

## 5. Đưa contract testing vào legacy theo từng lớp

Legacy thường có monolith nhiều module phụ thuộc chung, API thiếu tài liệu, SOAP/WSDL, XML hoặc protocol riêng, database schema bị nhiều ứng dụng truy cập trực tiếp, batch jobs trao đổi file theo lịch, test suite chậm hoặc release cần phối hợp nhiều đội.

Đừng cố chuyển toàn bộ legacy system sang Pact ngay lập tức. Hãy tìm ranh giới có thể kiểm soát, thường là adapter hoặc facade ở phía consumer.

```mermaid
flowchart LR
    A[New Java/Spring consumer] --> B[Anti-corruption adapter]
    B --> C[Legacy API / SOAP / database]
    B --> D[Consumer contract tests]
    C --> E[Characterization tests]
    B --> F[Stable internal model]
```

Adapter chuẩn hóa protocol cũ thành interface nội bộ rõ ràng. Consumer test bảo vệ cách ứng dụng mới dùng adapter; characterization tests ghi lại behavior thực tế của legacy system; integration tests xác minh adapter giao tiếp đúng với môi trường legacy.

## 6. Dùng anti-corruption layer để cô lập legacy model

Ví dụ một billing system cũ trả XML:

```xml
<InvoiceReply>
  <ResultCode>00</ResultCode>
  <InvoiceNo>INV-TEST-801</InvoiceNo>
  <Amount>250000</Amount>
  <Currency>VND</Currency>
</InvoiceReply>
```

Ứng dụng Spring mới không nên để mọi service nghiệp vụ phụ thuộc trực tiếp vào tên node, mã trạng thái và cách biểu diễn của hệ thống cũ. Đặt adapter:

```java
public interface BillingGateway {
    InvoiceResult issueInvoice(IssueInvoiceCommand command);
}

public record InvoiceResult(
    String invoiceId,
    InvoiceStatus status,
    Money total
) {}
```

Adapter chuyển SOAP/XML response sang model nội bộ:

```java
@Component
final class LegacyBillingAdapter implements BillingGateway {

    private final LegacyBillingClient client;
    private final BillingResponseMapper mapper;

    @Override
    public InvoiceResult issueInvoice(IssueInvoiceCommand command) {
        LegacyInvoiceReply reply = client.issueInvoice(
            mapper.toLegacyRequest(command)
        );
        return mapper.toDomainResult(reply);
    }
}
```

Đây là cấu trúc minh họa; error handling, timeout, retry, SOAP fault và mapping thực tế cần theo API legacy. Adapter cô lập protocol cũ ở một nơi. Consumer contract test có thể mô tả interface mà ứng dụng mới phụ thuộc, trong khi adapter integration tests bảo vệ mapping với legacy endpoint.

**Contract của adapter không chứng minh toàn bộ legacy provider đã đúng.** Nó bảo vệ boundary mà consumer mới kiểm soát. Muốn có bằng chứng provider legacy, cần test environment hoặc quy trình xác minh riêng với owner hệ thống đó.

## 7. Characterization tests cho behavior legacy chưa được tài liệu hóa

Khi behavior hiện tại chưa rõ, đừng tự viết contract theo điều mà nhóm nghĩ hệ thống nên làm. Trước tiên cần quan sát và ghi lại behavior đang tồn tại.

Characterization test thường:

1. Chuẩn bị input đại diện trong môi trường test an toàn.
2. Gọi legacy endpoint hoặc adapter thật.
3. Ghi nhận response, status, fault và side effect quan trọng.
4. Chuyển kết quả quan sát thành test có thể lặp lại.
5. Phân loại behavior mong muốn và behavior cũ cần thay đổi.
6. Chỉ sau khi owner đồng thuận mới biến behavior thành contract cam kết.

Ví dụ, legacy API có thể trả HTTP 200 nhưng body chứa `resultCode=91` khi nghiệp vụ thất bại. Consumer mới cần hiểu quy ước này. Nếu contract chỉ ghi status 200 và field tồn tại, nó bỏ lỡ semantics quan trọng.

Characterization tests không nên khóa mọi chi tiết ngẫu nhiên như timestamp, generated ID hoặc thứ tự field XML nếu consumer không phụ thuộc. Chỉ giữ behavior thực sự có ý nghĩa.

## 8. Consumer-driven contract cho legacy provider

Khi provider legacy không hỗ trợ contract testing trực tiếp, consumer vẫn có thể mô tả những gì nó cần.

Với Pact, consumer viết interaction dựa trên client/adapter thực tế, dùng synthetic request/response, chạy consumer test và publish Pact để lưu expectation. Provider verification chỉ thực hiện nếu legacy owner có khả năng chạy verifier hoặc một provider harness phù hợp.

Nếu provider team không thể verify Pact, Broker vẫn có thể lưu contract nhưng compatibility evidence chưa đầy đủ. Cần ghi rõ provider verification chưa được thực hiện thay vì tạo kết quả PASS giả.

Với Spring Cloud Contract, có thể lưu contract source ở provider repo hoặc repository riêng nếu provider owner chấp nhận. Nếu legacy system không chạy SCC plugin, một facade mới có thể sở hữu contract của facade boundary. Không nên tạo SCC contract rồi tuyên bố nó chứng minh SOAP server cũ tương thích khi server đó chưa được kiểm tra.

## 9. Chọn Pact hay Spring Cloud Contract cho từng ranh giới

| Tình huống | Cách thường phù hợp | Lý do |
|---|---|---|
| Nhiều consumer độc lập cần mô tả expectation | Pact | Consumer-driven contracts và Broker quản lý version/verification |
| Provider Java/Spring sở hữu API và muốn sinh tests/stubs từ DSL | Spring Cloud Contract | Provider-owned source, generated tests và stub mappings |
| Legacy SOAP chỉ truy cập qua adapter Spring | Pact hoặc SCC tại adapter boundary | Test boundary mà nhóm kiểm soát |
| Third-party REST API | Pact consumer contract + sandbox | Consumer kiểm soát client, vendor kiểm soát provider |
| Batch CSV/SFTP | Schema/file contract và validator | Dữ liệu trao đổi là file theo lịch |
| Event stream | Pact message hoặc schema registry kết hợp integration tests | Bảo vệ message shape và semantics |

Nếu dùng cả hai, xác định rõ contract nào là nguồn chính, cách đồng bộ và loại bằng chứng nào được tạo. Pact Broker không tự động trở thành registry cho mọi SCC DSL; Maven repository chứa stub JAR cũng không thay thế Broker.

## 10. Dịch vụ bên thứ ba: kiểm soát phần mình sở hữu

Với API của vendor, consumer thường không có source code provider, không thể cài verifier vào pipeline của vendor và không thể quyết định lịch release. Chiến lược tập trung vào client adapter do mình sở hữu, request/response contract mà ứng dụng phụ thuộc, sandbox/certification, schema/documentation, simulator, integration tests có kiểm soát và runtime monitoring.

Ví dụ Payment Gateway trả response:

```json
{
  "paymentReference": "pay-test-801",
  "status": "AUTHORIZED",
  "amount": 125000,
  "currency": "VND"
}
```

Order Service chỉ nên phụ thuộc một interface nội bộ như `PaymentGateway`. Adapter xử lý vendor-specific headers, signature, status mapping và error codes. Pact consumer contract có thể bảo vệ response mà Order Service cần nhận từ adapter boundary hoặc mô tả HTTP interaction với vendor theo consumer expectations.

Nếu nhóm không chạy code provider của vendor, provider verification PASS không thể được suy ra từ consumer test. Bằng chứng vendor-side phải đến từ sandbox/certification, tài liệu/changelog được xác nhận hoặc quy trình kiểm thử do vendor cung cấp.

## 11. Xây adapter cho third-party client

Không gọi vendor API trực tiếp từ nhiều service nghiệp vụ. Đặt adapter có interface ổn định:

```java
public interface PaymentGateway {
    PaymentResult authorize(AuthorizePayment command);
    PaymentResult refund(RefundPayment command);
}

public record PaymentResult(
    String reference,
    PaymentStatus status,
    Money amount
) {}
```

Adapter chịu trách nhiệm mapping internal command sang vendor request, authentication/signature, timeout, retry, idempotency key, vendor error code sang domain error, pagination/rate-limit, version-specific payload và redaction logs.

Consumer/service test dùng interface nội bộ. Adapter contract/integration tests kiểm tra cách adapter giao tiếp với vendor protocol. Điều này giúp khi vendor đổi API, thay đổi được cô lập và không lan sang toàn bộ business logic.

Nếu vendor thêm trạng thái `REVIEW_REQUIRED`, không nên tự động map thành `AUTHORIZED` chỉ để giữ contract cũ xanh. Hãy xác định domain behavior đúng: chờ xử lý, từ chối hay cần manual review. Unknown status cần chính sách rõ.

## 12. Phân biệt contract test, sandbox test và certification

| Lớp | Điều được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| Consumer contract test với Pact/mock | Consumer/client xử lý interaction đã mô tả | Vendor runtime thực tế đang đáp ứng |
| Adapter unit test | Mapping, validation và error translation đúng theo fixture | Network, auth và vendor behavior |
| Sandbox integration test | Client giao tiếp với sandbox vendor tại thời điểm chạy | Production configuration và mọi trường hợp dữ liệu |
| Vendor certification | Các scenario trong bộ certification đã pass | Mọi thay đổi ngoài scope hoặc runtime condition |
| Production monitoring | Hành vi thực tế quan sát được | Tính tương thích cho mọi scenario chưa xảy ra |

Đừng gọi sandbox test là provider verification nếu nó chỉ gửi request từ consumer tới endpoint vendor. Có thể ghi là third-party sandbox integration evidence. Phân biệt tên bằng chứng giúp release gate không đánh giá quá cao mức tin cậy.

## 13. Quản lý sandbox và test credentials của vendor

Sandbox thường có quota, dữ liệu giả, test account và behavior mô phỏng. Trước khi tự động hóa:

- Xác nhận sandbox được phép gọi từ CI và có SLA/maintenance window.
- Dùng test account riêng, không dùng credential production.
- Lưu secret trong CI secret manager, không trong Pact hoặc test fixture.
- Xác định quota/rate limit và giới hạn concurrency.
- Dùng idempotency key để tránh tạo giao dịch trùng.
- Xác định dữ liệu test có được reset hay tự hết hạn.
- Kiểm tra callback/webhook và cách nhận event test.
- Không gửi PII hoặc payment data thật nếu sandbox không yêu cầu và không được phê duyệt.
- Phân biệt lỗi sandbox/vendor outage với lỗi contract mismatch.

Không để mỗi pull request gọi vendor sandbox không giới hạn. Có thể chạy contract tests nội bộ trên mọi PR, còn sandbox integration tests chạy theo lịch, trước release hoặc khi adapter thay đổi đáng kể.

## 14. Khi vendor không có sandbox hoặc sandbox không đáng tin

Một số dịch vụ chỉ có production API, sandbox thiếu feature hoặc dữ liệu không đại diện. Trong trường hợp đó:

1. Dùng consumer contract tests với mock/stub để bảo vệ client behavior.
2. Dùng vendor OpenAPI/JSON Schema hoặc tài liệu được version hóa để kiểm tra request/response shape.
3. Tạo simulator dựa trên tài liệu và scenario đã được vendor xác nhận.
4. Dùng certification suite hoặc test endpoint do vendor cung cấp nếu có.
5. Thực hiện production smoke test chỉ với giao dịch an toàn, được phê duyệt và có giới hạn rõ.
6. Theo dõi lỗi protocol/status/field mới trong runtime.
7. Có feature flag, fallback hoặc manual handling khi vendor behavior khác contract.

Simulator là mô hình hành vi do nhóm xây dựng, không phải provider thật. Ghi provenance gồm simulator version, tài liệu/schema vendor revision và ngày xác nhận. Khi vendor cập nhật API, cần cập nhật simulator và contract fixtures.

Không tự động chạy test có side effect tài chính trên production chỉ để tăng độ tin cậy. Nếu bắt buộc kiểm tra production, dùng quy trình được vendor và tổ chức cho phép, giao dịch test có thể đảo ngược, hạn mức nhỏ và người chịu trách nhiệm rõ.

## 15. Thiết kế contract cho vendor API có thay đổi thường xuyên

Vendor có thể thêm field, đổi error codes, version endpoint hoặc ngừng một API theo lịch. Contract nên phân biệt field bắt buộc consumer dùng, field optional, enum/status, error code, header/version negotiation, rate-limit/retry semantics, idempotency, pagination/cursor và signature/timestamp requirements.

Ví dụ consumer chỉ cần payment reference và trạng thái:

```java
@Pact(consumer = "OrderService", provider = "PaymentGateway")
RequestResponsePact authorizePayment(PactDslWithProvider builder) {
    return builder
        .given("a test payment can be authorized")
        .uponReceiving("an authorization request")
        .path("/v1/payments/authorize")
        .method("POST")
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("paymentReference", "pay-test-801")
            .stringValue("status", "AUTHORIZED")
            .integerType("amount", 125000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Ví dụ minh họa Pact JVM DSL; imports và API cần khớp version đang dùng. Contract chỉ giữ những field consumer thực sự cần. Nếu vendor trả thêm metadata không liên quan, matching rules có thể cho phép field mở rộng nếu client/deserializer chấp nhận.

Nếu `status` có nhiều giá trị, không nên matcher mọi string rồi bỏ qua semantics. Consumer cần xử lý rõ các trạng thái đã biết và có fallback an toàn cho trạng thái mới.

## 16. Versioning và deprecation cho third-party services

Khi vendor công bố API v1/v2 hoặc ngày ngừng hỗ trợ, quản lý thay đổi theo lifecycle:

1. Ghi lại API version, SDK version và ngày deprecation.
2. Đánh giá consumer adapter đang dùng endpoint/field nào.
3. Tạo contract mới cho version đích.
4. Chạy consumer tests với cả fixture cũ và mới nếu cần hỗ trợ chuyển tiếp.
5. Chạy sandbox/certification tests cho adapter mới.
6. Triển khai adapter hỗ trợ version mới trước khi chuyển traffic.
7. Theo dõi response/error rate và fallback.
8. Chuyển traffic theo feature flag/canary nếu vendor cho phép.
9. Ngừng version cũ khi đã xác nhận không còn request.
10. Lưu evidence và ngày kết thúc hỗ trợ.

Không chỉ nâng SDK version rồi giả định wire contract không đổi. SDK có thể thay serializer, retry, default headers hoặc error mapping. Hãy test HTTP request/response thực tế ở adapter boundary.

## 17. Spring Cloud Contract với hệ thống legacy nội bộ

Nếu legacy provider có thể chạy trong test environment nhưng chưa có build hiện đại, có thể thêm provider verification harness độc lập gọi endpoint thật, đặt contract/stub generation ở module Spring riêng, tạo facade trước legacy backend hoặc tích hợp generated tests vào pipeline của provider owner.

Ví dụ contract source cho facade:

```groovy
Contract.make {
    description "Return a normalized invoice"

    request {
        method GET()
        url("/internal/invoices/INV-TEST-801")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            invoiceId: "INV-TEST-801",
            status: "ISSUED",
            currency: "VND"
        )
    }
}
```

Generated provider tests cần gọi facade implementation thật, và facade integration tests cần xác minh mapping với legacy backend. Nếu chỉ chạy generated test trên mock facade response, chưa có bằng chứng adapter/legacy integration hoạt động.

## 18. Dùng stub để phát triển độc lập, không dùng stub làm bằng chứng provider

Stub giúp consumer team tiếp tục phát triển khi provider chưa sẵn sàng hoặc sandbox vendor không ổn định. Với Spring Cloud Contract, provider có thể publish stub JAR để consumer dùng Stub Runner. Pact cũng có thể cung cấp mock server theo consumer contract.

Stub hữu ích cho consumer development không phụ thuộc lịch provider, test deterministic và cô lập, regression của client mapping, error handling và boundary cases. Nhưng stub phản ánh contract đã khai báo, không tự chứng minh provider implementation hiện tại đáp ứng. Cần provider verification, sandbox/certification hoặc runtime evidence phù hợp.

**Stub test xanh là bằng chứng consumer tương tác đúng với stub; provider verification xanh là bằng chứng provider implementation đáp ứng contract đã chọn.** Hai loại kết quả cần được lưu và trình bày riêng.

## 19. Contract cho file và batch integration

Không phải tích hợp nào cũng là REST hoặc message broker. Legacy systems có thể trao đổi CSV, fixed-width file, XML hoặc SFTP drop.

Contract cho file nên xác định file naming convention và version, encoding, delimiter, quote/escape rules, header/footer và checksum, column names/types/required fields, null/blank/default semantics, date/time format và timezone, decimal precision/currency/unit, maximum file size, duplicate handling, idempotency, partial file, retry, late arrival, replay và error-file behavior.

Ví dụ CSV tổng hợp:

```csv
invoice_id,amount,currency,issued_at
INV-TEST-801,250000,VND,2026-12-12T10:30:00Z
```

Có thể dùng JSON Schema/CSV schema validator hoặc validator riêng để kiểm tra trước khi import. Pact HTTP không thay thế file contract. Nếu file được upload qua API, có thể dùng Pact để bảo vệ request metadata/response, nhưng nội dung file vẫn cần schema validation.

### 19.1. Tích hợp database dùng chung

Một số legacy systems trao đổi qua shared database thay vì API. Khi đó contract là schema và semantics của bảng/view, transaction boundary, ownership của column và quy tắc migration.

Không nên coi query của consumer là contract được bảo vệ đầy đủ chỉ vì nó chạy trong test. Cần xác định owner schema, kiểm soát migration, backward-compatible expand-contract và test trên database version đại diện. Nếu có thể, chuyển dần sang API/event boundary để giảm coupling trực tiếp.

## 20. Kế hoạch rollout nhiều giai đoạn

Một chương trình adoption thực tế có thể chia thành sáu giai đoạn:

```mermaid
flowchart TD
    A[1. Discover integration boundaries] --> B[2. Select pilot and owners]
    B --> C[3. Create consumer contracts and fixtures]
    C --> D[4. Add provider or adapter verification]
    D --> E[5. Connect Broker and CI gates]
    E --> F[6. Expand, measure and govern]
```

**Giai đoạn 1 — Discover:** lập integration inventory, ownership, protocol, risk và khả năng kiểm thử. Chọn các ranh giới quan trọng, tránh cố bao phủ toàn hệ thống.

**Giai đoạn 2 — Pilot:** chọn một internal provider có owner và một consumer. Tạo Pact hoặc SCC contract, synthetic data, provider state và test pipeline nhỏ. Đo thời gian tạo/duy trì contract, mismatch phát hiện được và thời gian feedback.

**Giai đoạn 3 — Legacy boundary:** chọn adapter/facade trước legacy system. Viết characterization tests cho behavior hiện tại, rồi định nghĩa contract ổn định cho interface mới. Không thay đổi semantics legacy trong cùng bước di chuyển nếu chưa có kế hoạch riêng.

**Giai đoạn 4 — Third-party boundary:** tạo consumer contract cho vendor API, adapter tests và sandbox/certification suite. Phân loại rõ bằng chứng nào do nhóm tự chạy và bằng chứng nào do vendor cung cấp.

**Giai đoạn 5 — CI/CD integration:** publish Pact/verification results vào Broker hoặc publish stub artifacts vào Maven repository. Chạy compatibility gate trước deploy theo version/environment policy. Ghi deployment thực tế sau khi rollout được xác nhận.

**Giai đoạn 6 — Expand and govern:** mở rộng sang những integration có rủi ro cao tiếp theo. Chuẩn hóa naming, ownership, retention, deprecation, dashboards và quy trình xử lý breaking change.

## 21. CI/CD cho internal, legacy và third-party

Không nên ép mọi integration dùng một pipeline giống nhau.

| Pipeline | Trigger | Các bước chính | Gate |
|---|---|---|---|
| Internal provider | Provider PR/build | Generate tests, verify implementation, publish result/stub | Provider contract tests pass |
| Consumer | Consumer PR | Pact consumer test, publish Pact trên trusted branch | Consumer test pass |
| Legacy adapter | Adapter PR/nightly | Unit, characterization, adapter integration, contract test | Mapping và legacy behavior pass |
| Third-party adapter | Adapter PR/release | Consumer contract, simulator, sandbox/certification khi phù hợp | Client behavior pass; vendor evidence còn hiệu lực |
| File/batch | Schema/producer change | Schema validation, sample files, import/export tests | File contract pass |
| Deployment | Release | Compatibility check, environment approval, rollout, record deployment | Evidence đủ theo policy |

Pact Broker có thể hỗ trợ kiểm tra compatibility giữa các application versions đã publish. Lệnh `can-i-deploy` không tự kiểm tra quota vendor, schema registry, file transfer hoặc sandbox availability nếu các yếu tố đó không được tích hợp vào pipeline.

Đối với third-party, một gate có thể yêu cầu consumer contract PASS và sandbox certification còn hiệu lực trong một khoảng thời gian. Nếu vendor sandbox ngừng hoạt động, pipeline nên phân loại rõ “external dependency unavailable” thay vì biến thành contract mismatch hoặc tự động bỏ qua tất cả kiểm tra.

## 22. Quản lý bằng chứng và confidence level

Tạo evidence record cho mỗi integration/version:

| Evidence | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|
| Consumer contract | Passed | Consumer test và contract artifact được tạo |
| Provider verification | Passed / Not available | Provider implementation có/không được chạy xác minh |
| Adapter integration | Passed | Adapter đã giao tiếp với test endpoint/legacy environment |
| Sandbox certification | Passed on date/version | Scenario được vendor sandbox chấp nhận tại thời điểm đó |
| Schema validation | Passed | Payload/file/schema đáp ứng rule đã cấu hình |
| Runtime monitoring | Healthy / Unknown | Quan sát production có/không có bất thường |
| Deployment compatibility | Allowed / Blocked / Unknown | Bằng chứng tương thích theo version/environment |

Không gộp tất cả thành một kết quả “contract verified” nếu một số lớp chưa chạy. Ghi nguồn, thời điểm, version, môi trường và giới hạn của từng bằng chứng. Với vendor, sandbox pass tháng trước không bảo đảm behavior hiện tại nếu vendor thay đổi mà không thông báo.

## 23. Quản lý dữ liệu test và quyền truy cập

Legacy và third-party integration có thể dùng dữ liệu khách hàng, giao dịch, token hoặc test account. Contract artifacts thường được publish, lưu cache và chia sẻ giữa nhiều team, vì vậy:

- Dùng synthetic data hoặc dữ liệu được phê duyệt đã giảm thiểu.
- Không ghi PII thật vào Pact, SCC contract, stub JAR hoặc file fixture được commit.
- Không ghi API key, password, OAuth token, session cookie hoặc private key vào contract.
- Cấp sandbox credential riêng và quyền tối thiểu.
- Tách secret local, CI, staging và production.
- Redact Authorization, Cookie, body nhạy cảm trong logs.
- Giới hạn quyền read/write trên Pact Broker và artifact repository.
- Dùng token ngắn hạn/workload identity nếu hỗ trợ.
- Kiểm tra generated Pact/stub và test reports trước publish.
- Có quy trình revoke/rotate khi credential bị lộ.

Không dùng production token để chứng minh vendor sandbox hoạt động. Không gửi giao dịch thật từ contract tests trừ khi có quy trình production test được phê duyệt rõ ràng.

## 24. Governance: ai chịu trách nhiệm khi contract fail?

| Tình huống | Owner chính | Phối hợp |
|---|---|---|
| Consumer Pact thay đổi | Consumer team | Provider owner nếu thay đổi expectation |
| Internal provider verification fail | Provider team | Consumer owner/contract owner |
| Legacy adapter mapping fail | Adapter owner | Legacy system owner |
| Vendor sandbox behavior đổi | Third-party integration owner | Vendor support/account owner |
| Vendor production behavior đổi ngoài dự kiến | Service owner/on-call | Vendor support, incident team |
| Stub artifact không đúng version | Provider build owner | Artifact repository owner |
| Deployment gate thiếu evidence | Release owner | Consumer/provider owners |

Một contract fail không tự động có nghĩa provider có bug. Có thể consumer thay đổi expectation, fixture/provider state sai, contract stale hoặc môi trường test không ổn định. Phân loại nguyên nhân trước khi thay contract để làm test xanh.

Không sửa hoặc xóa Pact cũ chỉ để unblock deploy khi consumer version cũ còn deployed và được hỗ trợ. Nếu cần exception, ghi owner, phạm vi, thời hạn và biện pháp giảm rủi ro.

## 25. Kế hoạch xử lý breaking change

Khi internal provider hoặc vendor thông báo thay đổi breaking:

1. Xác định integration, endpoint/event/file và versions bị ảnh hưởng.
2. Tìm consumer owners và application versions đang deployed/released.
3. Đọc changelog/schema diff và xác nhận semantics với provider/vendor.
4. Tạo contract version/interaction mới; giữ expectation cũ trong thời gian chuyển tiếp nếu cần.
5. Cập nhật adapter để hỗ trợ cả hai versions hoặc tạo adapter mới.
6. Chạy consumer contract tests và provider/sandbox verification có thể thực hiện.
7. Triển khai consumer tương thích trước khi chuyển traffic nếu trạng thái trung gian an toàn.
8. Dùng canary/feature flag hoặc routing để chuyển dần.
9. Theo dõi error rate, latency, status distribution và fallback.
10. Ngừng version cũ sau khi xác nhận không còn consumer/request cần nó.
11. Lưu evidence và cập nhật deprecation/retirement record.

Với vendor, thêm bước xác nhận lịch deprecation, quota/certification và kênh hỗ trợ. Với legacy, thêm kiểm tra database/file migration và lịch batch.

## 26. Các anti-pattern khi áp dụng vào legacy và third-party

- **Ép mọi provider phải chạy Pact verifier:** vendor không cung cấp source hoặc quyền chạy code; dùng consumer contract và sandbox evidence phù hợp hơn.
- **Gọi mock là provider verification:** mock chỉ mô phỏng contract; không chứng minh provider runtime.
- **Tạo contract từ production traffic chưa làm sạch:** có thể lưu PII, credentials hoặc accidental semantics.
- **Viết contract trước khi hiểu behavior legacy:** contract có thể ghi điều mong muốn nhưng không phản ánh hệ thống hiện tại; dùng characterization tests trước.
- **Để consumer gọi trực tiếp SOAP/vendor API ở nhiều nơi:** protocol, auth và error mapping lan rộng; đặt adapter boundary.
- **Dùng một stub làm bằng chứng cho mọi môi trường:** stub không phản ánh quota, TLS, network, vendor deployment hoặc production configuration.
- **Bỏ qua version cũ vì consumer main branch đã đổi:** consumer cũ hoặc batch process có thể vẫn chạy.
- **Chạy sandbox trên mọi PR không giới hạn:** dễ vượt quota và làm pipeline phụ thuộc external availability; phân tầng trigger.
- **Không version hóa simulator:** simulator cũ có thể tiếp tục test một API vendor đã đổi.
- **Gộp mọi evidence thành một kết quả PASS:** người phát hành không thấy provider verification hoặc sandbox certification còn thiếu.
- **Dùng contract để thay security test:** header example không chứng minh chữ ký, scope hoặc authorization an toàn.
- **Mở rộng quá nhanh trước khi có ownership:** contract không có owner sẽ stale và làm tăng chi phí thay vì giảm rủi ro.

## 27. Bài thực hành: áp dụng cho Billing legacy và Payment Gateway

Giả sử hệ thống có Billing monolith dùng SOAP và Payment Gateway của vendor. Order Service Spring Boot gọi cả hai.

**Bước 1 — Lập inventory.** Ghi endpoint/WSDL, owner, consumer versions, test environment, dữ liệu cần và rủi ro.

**Bước 2 — Đặt adapter boundary.** Tạo `BillingGateway` và `PaymentGateway`; Order Service chỉ phụ thuộc interface domain, không biết XML/vendor response.

**Bước 3 — Characterize Billing.** Gọi test instance của monolith với dữ liệu tổng hợp, ghi lại SOAP faults, result codes và mapping. Xác nhận behavior với owner trước khi coi là contract.

**Bước 4 — Consumer contract.** Viết Pact cho cách Order Service dùng kết quả billing/payment. Giữ synthetic IDs, amounts và statuses. Contract test gọi client/adapter thực.

**Bước 5 — Billing verification.** Nếu test instance và owner hỗ trợ, chạy adapter/provider integration hoặc harness trên SOAP endpoint thật. Nếu không, ghi rõ chỉ có adapter contract và characterization evidence.

**Bước 6 — Payment sandbox.** Dùng test credentials riêng, quota có kiểm soát và certification scenario của vendor. Tách sandbox integration khỏi unit/contract tests chạy mọi PR.

**Bước 7 — Broker và CI.** Publish Pact từ trusted consumer build; provider/internal owner verify phần họ kiểm soát; dùng compatibility gate cho application versions có evidence phù hợp.

**Bước 8 — Runtime protection.** Theo dõi vendor error codes, timeout, rate limits và legacy SOAP faults. Có fallback/manual handling phù hợp với nghiệp vụ.

**Bước 9 — Version migration.** Khi Billing/Vendor đổi contract, cập nhật adapter trước, test cả old/new behavior và chuyển traffic có kiểm soát.

Kết quả mong đợi là Order Service có boundary ổn định, các thay đổi legacy/vendor được cô lập, consumer expectations được kiểm tra tự động và mức độ xác minh của từng provider được trình bày trung thực.

## 28. Lộ trình 30-60-90 ngày

| Khoảng thời gian | Mục tiêu | Kết quả có thể bàn giao |
|---|---|---|
| 0-30 ngày | Discover và pilot | Integration inventory, owner map, một Pact consumer flow, một provider verification hoặc adapter test |
| 31-60 ngày | Legacy và third-party boundaries | Một adapter có characterization/contract tests, một vendor sandbox/simulator flow, secret/data policy |
| 61-90 ngày | CI/CD và governance | Broker/artifact integration, deployment gate phù hợp, evidence dashboard, deprecation/ownership process |

Đây là mốc lập kế hoạch, không phải cam kết thời lượng cố định. Một hệ thống legacy có môi trường test khó dựng hoặc vendor có quy trình certification dài có thể cần nhiều thời gian hơn. Đo tiến độ bằng các ranh giới có evidence tốt, không bằng số lượng file Pact đã tạo.

## 29. Chỉ số để đánh giá adoption

Theo dõi những chỉ số phản ánh giảm rủi ro và chất lượng feedback:

- Tỷ lệ integration quan trọng có owner rõ.
- Tỷ lệ consumer/provider versions được publish vào Broker.
- Số breaking changes được phát hiện trước deployment.
- Tỷ lệ provider verification thực sự chạy trên implementation.
- Tỷ lệ legacy boundaries có characterization/adapter tests.
- Tỷ lệ vendor integrations có sandbox/certification hoặc simulator evidence cập nhật.
- Thời gian từ contract mismatch đến khi xác định owner/nguyên nhân.
- Số incident do schema/protocol drift.
- Tỷ lệ stub artifacts có provenance và version bất biến.
- Số contract stale hoặc không còn consumer sử dụng.
- Tỷ lệ deployment gate có evidence đầy đủ theo policy.

Không tối ưu số lượng contract đơn thuần. Một consumer contract ít nhưng đúng ranh giới và được verify đáng tin cậy có giá trị hơn hàng trăm Pact không ai sở hữu.

## 30. Checklist trước khi mở rộng contract testing

- [ ] Đã lập integration inventory cho internal, legacy và third-party systems.
- [ ] Mỗi ranh giới có consumer owner và provider/vendor owner phù hợp.
- [ ] Đã phân loại quyền kiểm soát provider và loại evidence có thể đạt.
- [ ] Pilot có phạm vi rõ, dữ liệu tổng hợp và feedback loop ngắn.
- [ ] Legacy behavior chưa rõ đã được characterization trước khi cam kết contract.
- [ ] Adapter/facade cô lập protocol và vendor-specific semantics.
- [ ] Pact/SCC được chọn theo ownership và workflow, không áp dụng máy móc.
- [ ] Contract source có owner, version và deprecation policy.
- [ ] Consumer tests chạy qua client/handler thực.
- [ ] Provider verification chỉ được ghi PASS khi chạy trên implementation tương ứng.
- [ ] Third-party sandbox/certification được phân biệt với provider verification.
- [ ] Simulator có version, provenance và ngày xác nhận.
- [ ] File/batch/database integrations có schema/format contract phù hợp.
- [ ] Consumer versions đang deployed/released được xem xét trước breaking change.
- [ ] Test data và credentials được cô lập, không đưa vào Pact/stub artifacts.
- [ ] CI secrets có scope tối thiểu; fork PR không nhận quyền tin cậy.
- [ ] Broker và artifact repository có read/write permissions phù hợp.
- [ ] Stub artifact bất biến và truy vết được về provider build/contract revision.
- [ ] Compatibility gate được dùng trong phạm vi evidence mà Broker thực sự biết.
- [ ] Sandbox quota, rate limit và external outage được xử lý riêng.
- [ ] Runtime monitoring bổ sung cho những provider không thể verify trực tiếp.
- [ ] Breaking changes có rollout, fallback và rollback plan.
- [ ] Có owner cho stale contract, vendor deprecation và legacy retirement.
- [ ] Adoption được đo bằng evidence và incident reduction, không chỉ số lượng contracts.

**Kết luận:** áp dụng contract testing cho legacy và dịch vụ bên thứ ba cần bắt đầu từ ranh giới mà nhóm thực sự kiểm soát. Với internal provider, kết hợp consumer contracts và provider verification trên implementation thật. Với legacy, dùng characterization tests và adapter/facade để tạo boundary ổn định trước khi mở rộng. Với vendor, bảo vệ client bằng Pact, simulator và sandbox/certification khi có thể, đồng thời ghi rõ giới hạn của bằng chứng provider-side. Kết hợp những lớp này với dữ liệu tổng hợp, versioning, Pact Broker, artifact provenance, CI/CD gates và runtime monitoring sẽ tạo một lộ trình khả thi mà không đánh đồng stub test với khả năng tương thích của hệ thống thực tế.
