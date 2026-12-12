# Review hợp đồng cùng thay đổi mã consumer và provider

Một thay đổi tích hợp chỉ an toàn khi **hợp đồng, mã consumer và mã provider cùng mô tả một hành vi tương thích**. Review riêng từng pull request có thể bỏ sót khoảng trống: consumer đã bắt đầu gửi field mới nhưng provider chưa hỗ trợ; provider đổi response enum nhưng consumer cũ không xử lý được; hoặc pact được nới matcher để build xanh dù behavior production đã thay đổi.

Trong hệ thống Java/Spring dùng **Pact, Pact Broker và Spring Cloud Contract**, review hợp đồng cần đi cùng review code tạo request, xử lý response và triển khai endpoint/message. Người review phải lần theo đường đi từ nhu cầu consumer, qua contract artifact, đến provider implementation và verification result. Một pact file hợp lệ hoặc một bộ generated tests pass chỉ là một phần bằng chứng; chúng cần gắn với đúng version code đang được đề xuất.

Bài học thuộc chương **Vận hành và quản trị** trong module thực hành contract testing Java/Spring. Bài hướng dẫn tổ chức review thay đổi xuyên repository, đánh giá tương thích trước và sau deploy, kiểm tra Pact interactions và SCC contracts, quản lý approval, và dùng CI/Broker evidence để đưa ra quyết định release.

Sau bài này, bạn có thể:

- Xác định một thay đổi API ảnh hưởng consumer, provider và contract ở đâu.
- Review consumer code cùng pact được tạo ra từ chính code đó.
- Review provider code, provider states và kết quả verification với pact liên quan.
- Phân biệt thay đổi tương thích, breaking change và thay đổi cần rollout nhiều bước.
- Đánh giá matcher, fixture và contract scope để tránh hợp đồng quá lỏng hoặc quá chặt.
- Tổ chức review giữa nhiều repository mà vẫn truy nguyên được cùng một thay đổi.
- Đặt CI gates và lưu bằng chứng tương thích trước khi deploy.

## 1. Vì sao phải review hợp đồng cùng thay đổi mã?

Một HTTP API hoặc message API là ranh giới giữa hai ứng dụng được phát triển và triển khai độc lập. Consumer sở hữu cách gọi và cách sử dụng dữ liệu; provider sở hữu cách thực hiện và phát dữ liệu. Contract ghi lại phần tương tác mà hai bên đồng ý.

Nếu chỉ review consumer code, reviewer có thể thấy client mới gọi đúng method nhưng không biết provider có hỗ trợ request đó. Nếu chỉ review provider code, reviewer có thể thấy endpoint mới trả đúng DTO nhưng không biết consumer cũ có thể deserialize response hay không.

~~~mermaid
flowchart LR
  C["Consumer code<br/>request + response handling"] --> PC["Consumer contract<br/>Pact interaction"]
  PC --> B["Pact Broker"]
  B --> V["Provider verification"]
  P["Provider code<br/>controller + service + serializer"] --> V
  V --> R["Verification result"]
  R --> D["Compatibility / deploy decision"]
~~~

Review phải trả lời bốn câu hỏi liên tiếp:

1. **Nhu cầu:** consumer thực sự cần interaction nào?
2. **Mô tả:** contract có ghi đúng request, response, metadata và state không?
3. **Hiện thực:** provider code có đáp ứng interaction đó không?
4. **Triển khai:** các version consumer/provider sẽ cùng tồn tại có tương thích không?

Nếu một mắt xích chưa có bằng chứng, không thể suy ra toàn bộ tích hợp an toàn từ một PR pass.

## 2. Xác định phạm vi review trước khi xem diff

Trước khi review code, xác định thay đổi đang chạm tới boundary nào:

| Boundary | Ví dụ | Artifact cần xem |
|---|---|---|
| Consumer HTTP request | Path, method, query, header, request body | Consumer client/service, Pact request |
| Provider HTTP response | Status, Content-Type, body, error | Controller, DTO, serializer, Pact verification |
| Consumer message handling | Event type, headers, payload | Message handler, Pact message interaction hoặc SCC stub |
| Provider message publishing | Destination, headers, serialized body | Publisher, SCC messaging contract hoặc Pact message provider |
| Security | Token, scope, authorization error | Client auth config, provider security config, contract interactions |
| Version/deployment | Branch, commit, environment | Pact Broker metadata, verification result, deployment record |

Không phải mọi thay đổi trong repository đều cần sửa contract. Refactor nội bộ không làm thay đổi interaction có thể không cần thay pact. Nhưng reviewer phải có lý do cụ thể để kết luận boundary không đổi, thay vì mặc định vì diff contract trống.

### 2.1. Lập change map

Một change map ngắn giúp các repository review cùng một ý định:

~~~text
Change: order response exposes currency

Consumer:
  - starts reading response.currency
  - displays currency beside totalCents
  - adds a Pact interaction expectation

Provider:
  - maps Order.currency to response
  - keeps field optional for older clients
  - verifies existing and updated consumer pacts

Contract:
  - response includes currency as a string
  - existing required fields remain unchanged

Rollout:
  - provider first
  - consumer after provider compatibility evidence
~~~

Change map nên liên kết PR, issue hoặc release record giữa các nhóm. Nó không thay thế code review; nó giúp reviewer biết phải đối chiếu những phần nào.

## 3. Xác định ai review phần nào

Một contract change thường có ít nhất ba góc nhìn:

| Người review | Trách nhiệm chính |
|---|---|
| Consumer owner | Request thực tế, response fields được sử dụng, error handling và Pact expectations |
| Provider owner | Endpoint/message behavior, data mapping, state setup, serialization và backward compatibility |
| Integration/API owner | Semantics chung, versioning, rollout order, consumer inventory và release policy |

Trong nhóm nhỏ, một người có thể giữ nhiều vai trò. Với API dùng chung, nên có ít nhất một reviewer hiểu provider behavior và một reviewer đại diện consumer impact.

Reviewer không cần phê duyệt business semantics mà họ không hiểu. Nếu thay đổi làm đổi ý nghĩa field, enum hoặc state transition, cần người sở hữu nghiệp vụ xác nhận trước khi merge.

### 3.1. Contract owner không đồng nghĩa provider owner

Pact thường theo consumer-driven model: consumer tạo pact thể hiện nhu cầu của mình. Provider owner không nên tự sửa pact consumer để làm verification pass nếu consumer chưa đồng ý. Ngược lại, consumer owner không nên nới matcher hoặc xóa interaction chỉ để provider build xanh mà không hiểu tác động.

Với Spring Cloud Contract, provider thường quản lý source contract. Consumer vẫn cần review stub behavior và xác nhận contract đáp ứng nhu cầu tích hợp. Quyền sở hữu file không thay thế trách nhiệm hai phía.

## 4. Review consumer change cùng Pact interaction

Consumer PR nên được xem như một bộ ba: code gọi API, code xử lý response và pact được tạo bởi consumer test.

Ví dụ consumer bắt đầu dùng field currency:

~~~java
public OrderSummary toSummary(OrderResponse response) {
    return new OrderSummary(
        response.getOrderId(),
        response.getTotalCents(),
        response.getCurrency()
    );
}
~~~

Pact interaction tương ứng:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrderWithCurrency(PactDslWithProvider builder) {
    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("a request for a paid order with currency")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000)
                .stringType("currency", "VND"))
        .toPact();
}
~~~

Ví dụ là Pact JVM DSL minh họa; annotation và method signatures cần khớp version đang pin.

Reviewer cần xác minh:

- Consumer code có thực sự đọc field mới không?
- Consumer test có gọi production client/service không?
- Pact request có đúng path, method, headers và body như code thực tế không?
- Pact response có đủ field mà consumer sử dụng không?
- Matcher có cho phép variation hợp lý không?
- Provider state có mô tả điều kiện nghiệp vụ có thể chuẩn bị không?
- Pact được publish với consumer version và branch đúng không?

### 4.1. Contract không nên chép toàn bộ response nếu consumer không cần

Nếu consumer chỉ đọc orderId, status và currency, pact không nhất thiết phải khóa mọi field nội bộ như auditCreatedAt, debugInfo hoặc metadata không được dùng. Contract quá chi tiết làm provider khó thay đổi implementation tương thích.

Tuy nhiên, không xóa field có ý nghĩa chỉ để matcher rộng hơn. Nếu consumer rẽ nhánh theo status, phải giữ expectation đủ chặt cho enum/value liên quan.

### 4.2. Matcher phải phản ánh cách consumer dùng dữ liệu

| Field | Consumer behavior | Matcher review |
|---|---|---|
| orderId | Dùng làm định danh | String/type hoặc exact theo state |
| status | Chọn flow PAID/CANCELLED | Exact enum/value cần thiết |
| totalCents | Hiển thị và tính tổng | Number type, range/semantics phù hợp |
| currency | Format tiền | Exact nếu consumer chỉ hỗ trợ tập currency xác định |
| createdAt | Hiển thị thời điểm | Format/date-time nếu giá trị thay đổi |
| traceId | Chỉ dùng để log | Type/pattern, không exact ID cố định |

Không dùng type matcher cho mọi field nếu consumer cần giá trị cụ thể. Không exact-match timestamp hoặc UUID ngẫu nhiên nếu consumer không phụ thuộc giá trị đó.

## 5. Review provider change cùng verification

Provider PR cần đối chiếu code implementation với các contract interactions đang được hỗ trợ, không chỉ với pact mới của một consumer.

Ví dụ response DTO:

~~~java
public record OrderResponse(
    String orderId,
    String status,
    Long totalCents,
    String currency
) {}
~~~

Mapping:

~~~java
public OrderResponse toResponse(Order order) {
    return new OrderResponse(
        order.id(),
        order.status().name(),
        order.totalCents(),
        order.currencyCode()
    );
}
~~~

Reviewer nên theo dõi đường đi của từng field:

1. Nguồn dữ liệu trong domain/entity.
2. Mapping sang response/message DTO.
3. Serialization và HTTP/message headers.
4. Status code hoặc destination.
5. Error handling khi dữ liệu thiếu hoặc trạng thái không hợp lệ.

Provider verification cần chạy với tập Pact versions được chọn theo policy. Nếu chỉ verify pact mới nhất từ main branch, có thể bỏ sót consumer version cũ đang deployed.

### 5.1. Review các đường lỗi cùng happy path

Một thay đổi endpoint thường ảnh hưởng nhiều response:

- 200 khi tìm thấy dữ liệu.
- 400 khi request không hợp lệ.
- 401/403 khi authentication/authorization thất bại.
- 404 khi tài nguyên không tồn tại.
- 409 khi trạng thái xung đột.
- 5xx khi lỗi hạ tầng hoặc lỗi không dự kiến.

Reviewer cần kiểm tra provider không vô tình đổi error mapping, Content-Type hoặc body schema. Nếu consumer xử lý Problem Details, response 404 chỉ đúng status nhưng body không parse được vẫn là breaking behavior.

### 5.2. Provider state phải phản ánh dữ liệu, không giả lập kết quả

Với Pact, given và @State phải chuẩn bị database/fixture để provider chạy logic thật. State handler không nên trả trực tiếp response giả thay provider. Với SCC, generated provider tests phải chạy qua controller/service/serializer theo target đã cấu hình.

Nếu provider test chỉ mock service trả DTO đúng, test có thể bỏ qua lỗi mapping hoặc persistence mà thay đổi vừa tạo ra.

## 6. Review Spring Cloud Contract source và generated artifacts

SCC thường lưu contract source dưới dạng Groovy hoặc YAML. Plugin tạo provider tests và stubs. Khi review thay đổi:

- Review source contract là tài liệu định nghĩa behavior.
- Review base test class/state setup nếu thay đổi fixture hoặc boundary.
- Xác nhận generated tests được tạo và chạy.
- Xác nhận stub artifact phản ánh contract source.
- Không chỉnh generated output thủ công nếu plugin sẽ ghi đè; sửa source hoặc cấu hình generator phù hợp.

Ví dụ contract:

~~~groovy
Contract.make {
    description 'Return a paid order with currency'

    request {
        method GET()
        url('/v1/orders/ORD-42')
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000,
            currency: 'VND'
        )
    }
}
~~~

Reviewer cần xác nhận contract tương ứng với provider implementation và consumer need. Nếu thay đổi contract làm stub thay đổi nhưng generated provider test không chạy, pipeline có thể chưa thực sự bảo vệ provider.

### 6.1. Pact và SCC không có cùng ownership model

| Nội dung | Pact | Spring Cloud Contract |
|---|---|---|
| Contract source | Consumer test tạo pact | Provider thường quản lý Groovy/YAML |
| Consumer behavior | Pact consumer test | Consumer test với Stub Runner/WireMock |
| Provider behavior | Provider verification replay pact | Generated provider tests |
| Artifact | Pact Broker | Stubs JAR/repository theo workflow |
| Review trọng tâm | Consumer need + provider compatibility | Provider contract source + consumer stub usage |

Nếu cùng dùng cả hai, tránh tạo hai nguồn khác nhau cho cùng interaction mà không có quy tắc đồng bộ. Ghi rõ artifact nào là nguồn tương tác consumer và artifact nào là provider-owned contract.

## 7. Phân loại thay đổi trước khi phê duyệt

Không thể quyết định rollout chỉ bằng cách nhìn số dòng diff. Hãy phân loại theo tác động lên wire contract và consumer behavior.

| Loại thay đổi | Ví dụ | Tác động thường gặp |
|---|---|---|
| Nội bộ | Refactor repository, đổi class name | Không đổi contract nếu behavior giữ nguyên |
| Additive response | Thêm optional field | Thường tương thích, nhưng strict deserializer có thể fail |
| Additive endpoint | Thêm path mới | Thường không ảnh hưởng consumer cũ |
| Request relaxation | Provider chấp nhận thêm giá trị/field | Thường tương thích |
| Request tightening | Field optional thành required | Có thể phá consumer cũ |
| Response removal | Xóa field consumer đang dùng | Breaking |
| Type change | Integer thành string | Breaking hoặc cần migration |
| Enum expansion | Thêm enum value | Có thể phá client generated cũ |
| Status/error change | 404 thành 200 hoặc đổi error body | Có thể phá consumer logic |
| Semantic change | PAID mang nghĩa khác | Có thể phá dù schema không đổi |
| Message routing change | Đổi topic/destination/header | Breaking với consumer binding |

Một thay đổi được gọi là backward-compatible chỉ khi participant cũ và mới có thể cùng hoạt động trong giai đoạn rollout dự kiến. Không chỉ dựa trên schema diff.

## 8. Dùng expand-and-contract cho thay đổi cần nhiều bước

Khi consumer và provider deploy độc lập, một breaking change thường cần rollout nhiều bước.

~~~mermaid
flowchart TD
  A["Bước 1: Provider chấp nhận cả customerCode và customerId"] --> B["Bước 2: Deploy provider tương thích"]
  B --> C["Bước 3: Consumer chuyển sang customerId"]
  C --> D["Bước 4: Verify consumer versions mới và cũ"]
  D --> E["Bước 5: Xác nhận không còn consumer dùng customerCode"]
  E --> F["Bước 6: Provider bỏ customerCode"]
~~~

Review mỗi bước cần xác nhận:

- Provider mới vẫn phục vụ consumer cũ.
- Consumer mới chỉ gửi field mà provider đã hỗ trợ.
- Verification bao phủ versions đang deployed.
- Broker deployment records cập nhật đúng.
- Chỉ bỏ field cũ sau khi consumer cũ đã rời môi trường và policy cho phép.

Không merge một thay đổi provider xóa field trước khi consumer cũ có đường nâng cấp rõ ràng.

### 8.1. Thêm response field

Nếu thêm currency:

1. Provider thêm field optional và giữ response cũ hợp lệ.
2. Provider contract test xác minh field và các field cũ.
3. Deploy provider.
4. Consumer bắt đầu đọc field sau khi provider đã hỗ trợ.
5. Consumer Pact mới được publish.
6. Provider verification kiểm tra pact mới và các pact cũ.
7. Nếu muốn field trở thành required, cần policy/versioning riêng; không âm thầm thay đổi.

### 8.2. Thêm enum value

Thêm REFUNDED vào status có thể làm client generated dùng enum cứng không parse được. Trước khi provider phát giá trị mới:

- Kiểm tra consumer client unknown-enum behavior.
- Cập nhật consumer handling để có fallback an toàn nếu cần.
- Publish Pact interaction cho flow mới.
- Xác minh các consumer versions cũ đang deployed có thể chịu được giá trị.
- Chỉ phát enum mới sau khi compatibility evidence đủ.

## 9. Review cùng lúc nhiều repository

Consumer và provider thường có PR độc lập. Dùng một change identifier chung để liên kết:

~~~text
Integration change: ORDER-CURRENCY-2026

Consumer PR:
  checkout-service#184
  - uses response.currency
  - adds Pact interaction

Provider PR:
  order-service#392
  - maps currency to response
  - adds provider test coverage

Contract evidence:
  consumer version: <commit-sha>
  pacticipant: checkout-service
  provider verification: <provider-commit-sha>
  result: PASS

Rollout:
  provider -> consumer
~~~

Change identifier nên xuất hiện trong PR, issue hoặc release record. Reviewer của mỗi PR cần liên kết PR còn lại và xác nhận trạng thái phụ thuộc. Không yêu cầu merge đồng thời nếu rollout backward-compatible; nhưng không deploy consumer trước provider nếu consumer bắt buộc field mới.

### 9.1. Review order và merge order khác nhau

Có thể merge consumer PR trước nếu consumer chưa bật code path mới hoặc vẫn tương thích provider cũ. Có thể merge provider PR trước nếu provider thay đổi additive và tương thích consumer cũ.

Điều cần quyết định là **deploy order**, không chỉ merge order. Feature flag, dual-read/dual-write hoặc compatibility adapter có thể cho phép merge sớm nhưng bật sau.

### 9.2. Nếu PR bên kia chưa sẵn sàng

PR có thể được review với contract draft và test mock, nhưng không nên tuyên bố provider compatibility đã được chứng minh. Ghi rõ evidence còn thiếu, version dự kiến và điều kiện trước deploy. Release gate phải đợi verification thực tế.

## 10. Kiểm tra Pact Broker evidence trong review

Một consumer Pact pass trên mock server không chứng minh provider đáp ứng nó. Reviewer provider cần xem verification result cho đúng cặp versions.

Kiểm tra:

- Consumer participant/version/branch đúng với commit PR.
- Pact content được publish sau consumer test.
- Provider participant/version/branch đúng với build đang review.
- Selector đã lấy pact production/deployed cần thiết.
- Interaction mới và các interaction cũ đều được replay.
- Pending pact policy không che failure.
- Verification result được publish thành công lên Broker.
- can-i-deploy nhắm đúng environment trước deploy.

Version nên bất biến, thường gắn với commit SHA. Không dùng branch name làm version vì nhiều build trên cùng branch sẽ ghi đè danh tính artifact.

### 10.1. Verification matrix phải có đúng hai chiều

Một provider version có thể pass với pact consumer mới nhưng fail với consumer cũ. Reviewer cần nhìn tập consumer versions liên quan tới môi trường, không chỉ một dòng kết quả.

Ngược lại, consumer mới có thể pass với provider main nhưng production đang chạy provider release cũ. Cần xem compatibility cho đúng version pair dự kiến cùng tồn tại.

### 10.2. Không diễn giải không có kết quả thành pass

Nếu selector không chọn pact hoặc Broker không trả artifact, job có thể không chạy interaction nào. CI nên báo số pact/interactions được resolve và fail hoặc cảnh báo khi số lượng bằng 0 ngoài trường hợp được phép.

## 11. Review Spring Cloud Contract verification và stubs

Với SCC, reviewer provider cần xác nhận generated provider tests chạy trên implementation thật và stubs artifact được tạo từ source contract mới.

Checklist riêng:

- Contract file nằm trong source directory được plugin nhận diện.
- Request matcher không bỏ qua path/header/body quan trọng.
- Response status, headers và body khớp behavior.
- Provider base class chuẩn bị state cô lập.
- Generated tests được compile và execute.
- Test report cho thấy đúng số contract.
- Stubs JAR có version/provenance đúng.
- Consumer Stub Runner resolve đúng stubs artifact version.
- Không dùng generated mapping cũ hoặc artifact mutable trong release.

Nếu contract được lấy từ Git repository hoặc Maven artifact, reviewer cần biết revision/version mà build đã resolve. Một contract source trên branch local không đảm bảo CI đang dùng cùng nội dung.

## 12. Review request, response và message semantics

Schema không bao quát hết mọi semantics. Reviewer cần hỏi consumer thực sự phụ thuộc điều gì.

### 12.1. HTTP request

Kiểm tra method và path, path/query parameters và encoding, required headers và content negotiation, request body types cùng required/nullable fields, authentication/authorization context, idempotency key, correlation ID hoặc version header nếu có.

### 12.2. HTTP response

Kiểm tra status code theo từng state, Content-Type, required headers, body fields/types/enum/null/missing behavior, error schema cho 4xx/5xx, pagination/sorting/cache/ETag nếu consumer phụ thuộc.

### 12.3. Messaging

Kiểm tra destination/topic/queue, event type và schema version headers, key/partition/order semantics nếu cần, body serialization/content type, retry/duplicate delivery/idempotency semantics, label trong SCC stub workflow nếu consumer trigger message theo label.

Một thay đổi đổi tên header hoặc destination có thể phá consumer dù JSON body không đổi.

## 13. Review matcher và fixture để không che regression

Matcher quyết định độ nhạy của contract. Matcher quá rộng có thể cho phép breaking change lọt qua; matcher quá hẹp có thể khiến thay đổi tương thích bị chặn.

| Trường hợp | Matcher phù hợp |
|---|---|
| Enum consumer dùng để chọn flow | Exact value hoặc tập giá trị được hỗ trợ |
| ID do provider sinh | Type/format matcher |
| Timestamp | Date-time format/type |
| Money amount | Number type; thêm assertion nghiệp vụ nếu cần |
| Optional metadata không dùng | Có thể không assert |
| Header dùng để route | Exact value |
| Error status | Exact status |
| Dynamic trace ID | Pattern/type, không exact fixture |

Fixture cần đại diện một trạng thái nghiệp vụ cụ thể, dùng dữ liệu tổng hợp, có thể tạo lại độc lập, không chứa secret/PII, không phụ thuộc database staging/production và không dùng một state chung khiến nhiều interaction ghi đè nhau.

Nếu reviewer thấy matcher đổi từ exact sang type, cần hỏi vì sao. Có thể đó là cách đúng để loại bỏ biến động; cũng có thể nó đang che việc provider đổi giá trị nghiệp vụ.

## 14. Review error paths và security cùng code change

Một PR chỉ thêm happy-path Pact interaction có thể bỏ sót lỗi mà consumer đang phụ thuộc.

Ví dụ provider thay đổi exception handler:

- 404 từ Problem Details thành body rỗng.
- 401 và 403 bị gộp.
- 409 được đổi thành 400.
- Content-Type error không còn là application/problem+json.

Consumer có thể dựa vào status/error code để quyết định retry, yêu cầu đăng nhập hoặc hiển thị thông báo. Review nên kiểm tra Pact interactions hoặc SCC contracts cho các error paths có ý nghĩa.

Với security, xác nhận token/authorization header được truyền đúng, provider kiểm tra issuer/audience/scope theo policy, user không có quyền nhận status/error đúng, không đưa token thật vào Pact fixture hoặc logs, và error response không tiết lộ stack trace hay dữ liệu nhạy cảm.

## 15. PR template cho contract-related changes

Một PR template ngắn có thể yêu cầu tác giả ghi:

~~~markdown
## Integration change
- Consumer:
- Provider:
- Related PRs / issue:
- Contract artifact:

## Behavior change
- Request/message changes:
- Response/message changes:
- Error/security changes:
- Consumer fields actually used:

## Compatibility
- Existing consumer versions affected:
- Existing provider versions affected:
- Breaking or backward-compatible:
- Expand/contract rollout steps:

## Evidence
- Consumer tests:
- Pact published version / branch:
- Provider verification version:
- Selected pact versions:
- SCC generated test count (if applicable):
- can-i-deploy target/result:

## Rollout and rollback
- Deploy order:
- Feature flag / compatibility fallback:
- Rollback behavior:
~~~

Tác giả không cần lặp lại toàn bộ CI logs trong PR. Họ cần cung cấp link/artifact và các version để reviewer kiểm tra đúng bằng chứng.

## 16. CI gates cho review và release

Pipeline nên chia rõ các bước:

~~~mermaid
flowchart TD
  A["Consumer PR"] --> B["Consumer tests + Pact"]
  B --> C["Publish pact with immutable version"]
  D["Provider PR"] --> E["Compile + unit tests"]
  E --> F["Provider contract verification"]
  C --> F
  F --> G["Publish verification result"]
  G --> H["Review compatibility matrix"]
  H --> I["can-i-deploy target environment"]
  I --> J["Deploy"]
  J --> K["Record deployment"]
~~~

Các gate quan trọng:

1. Consumer test phải chạy với production client hoặc message handler thực.
2. Pact artifact phải được publish cùng version/branch đúng.
3. Provider verification phải resolve pact theo selector policy.
4. Verification phải chạy interaction, không chỉ compile.
5. Kết quả phải publish lên Broker hoặc lưu report SCC.
6. Deployment gate phải kiểm tra target environment.
7. Sau deploy, deployment record phải được cập nhật.

Không cho phép release chỉ dựa vào consumer mock test pass hoặc provider unit test pass nếu thay đổi có ảnh hưởng cross-service.

## 17. Quyết định merge, deploy và rollback

Ba quyết định này có liên quan nhưng không đồng nghĩa:

- **Merge:** code đã được review và các checks của PR đạt.
- **Deploy:** các participant versions có thể cùng tồn tại theo compatibility evidence.
- **Rollback:** version quay lại vẫn tương thích với participant versions còn chạy.

Ví dụ provider thêm field optional có thể merge/deploy trước consumer. Consumer mới bắt đầu dùng field sau khi provider mới có mặt. Nếu rollback provider về version cũ trong khi consumer mới đã phụ thuộc field, rollback có thể phá consumer. Cần giữ compatibility window hoặc có fallback ở consumer.

### 17.1. Compatibility matrix theo giai đoạn

| Giai đoạn | Provider | Consumer | Kỳ vọng |
|---|---|---|---|
| Ban đầu | v1 | v1 | Tương thích |
| Provider mở rộng | v2 hỗ trợ v1 + field mới | v1 | Tương thích |
| Consumer nâng cấp | v2 | v2 dùng field mới | Tương thích |
| Sau migration | v3 có thể bỏ legacy field | v2 | Chỉ an toàn nếu consumer v1 đã rời môi trường |
| Rollback cần xét | v1 | v2 | Có thể không tương thích |

Review phải xem cả trạng thái trung gian và rollback, không chỉ trạng thái cuối.

## 18. Anti-patterns trong contract review

| Anti-pattern | Rủi ro | Cách review tốt hơn |
|---|---|---|
| Chỉ review file Pact | Không biết code thực tế có dùng interaction đó | Đối chiếu production client/handler |
| Provider tự sửa pact consumer | Consumer expectation bị thay đổi không có đồng thuận | Yêu cầu consumer owner cập nhật |
| Nới mọi matcher thành type | Che sai enum/value nghiệp vụ | Matcher theo semantics |
| Chỉ verify main branch | Bỏ sót release consumer đang deployed | deployed/environment selectors |
| Dùng mutable version | Không truy nguyên được artifact | Commit SHA/build ID bất biến |
| Mock provider trong provider verification | Không kiểm tra implementation thật | Chạy provider target thật |
| Generated SCC tests không chạy | Build xanh giả do zero tests | Kiểm tra test count/report |
| Merge đồng nghĩa deploy | Bỏ qua compatibility trong rollout | Gate riêng theo target environment |
| Bỏ error interaction | Regression ở 4xx/5xx không được phát hiện | Review error paths |
| Contract chứa dữ liệu production | Rò rỉ dữ liệu và test không tái lập | Synthetic fixtures |

## 19. Ví dụ review end-to-end: thêm currency vào order response

Giả sử consumer muốn hiển thị tổng tiền cùng currency. Thay đổi liên quan:

**Consumer PR**
- Generated client/DTO nhận field currency.
- UI/service đọc currency.
- Pact interaction thêm expectation currency là string.
- Consumer version được publish với commit SHA.

**Provider PR**
- Response DTO thêm currency.
- Mapper lấy currency từ order domain.
- Provider test có state cho đơn VND.
- Provider verification chạy pact mới và pact của consumer versions đang deployed.
- Provider version/branch được publish chính xác.

**Review quyết định**
1. Xác nhận provider có field optional trước khi consumer deploy.
2. Xác nhận serializer phát JSON string đúng tên field.
3. Xác nhận consumer cũ bỏ qua field mới.
4. Xác nhận consumer mới xử lý currency được hỗ trợ.
5. Xác nhận Pact Broker có verification result cho đúng pair.
6. Xác nhận can-i-deploy tới production.
7. Deploy provider trước, consumer sau.
8. Giữ rollback path nếu consumer mới quay lại provider cũ.

Nếu provider chỉ thêm field trong Java DTO nhưng serializer đặt tên currencyCode, contract verification phải fail. Nếu Pact matcher không kiểm tra field hoặc client không dùng production serializer, lỗi có thể lọt qua.

## 20. Checklist review hợp đồng cùng mã consumer/provider

### Change scope và ownership
- [ ] PR/issue liên kết consumer và provider changes.
- [ ] Consumer/provider owners đã review đúng phần trách nhiệm.
- [ ] Business semantics của field/status/event được xác nhận.
- [ ] Change map nêu rõ contract artifacts bị ảnh hưởng.

### Consumer
- [ ] Production client/handler được dùng trong test.
- [ ] Pact request phản ánh method/path/headers/body thực tế.
- [ ] Pact response phản ánh dữ liệu consumer thực sự sử dụng.
- [ ] Matcher đủ chặt cho field nghiệp vụ và đủ linh hoạt cho dữ liệu động.
- [ ] Provider states có tên và fixture rõ.
- [ ] Pact version/branch gắn với commit đúng.

### Provider
- [ ] Controller/service/publisher và serializer đáp ứng contract.
- [ ] Happy path và error paths được xem xét.
- [ ] Provider states chuẩn bị dữ liệu thật trong test boundary.
- [ ] Verification chạy với pact versions liên quan, gồm deployed consumers.
- [ ] Provider version/branch và verification result chính xác.
- [ ] Không có zero-interaction/zero-generated-test false green.

### Compatibility và rollout
- [ ] Thay đổi được phân loại compatible/breaking.
- [ ] Consumer cũ và provider cũ được xem xét trong rollout window.
- [ ] Expand-and-contract được dùng khi cần.
- [ ] Deploy order và feature flag/fallback rõ.
- [ ] Rollback path không tạo version pair không tương thích.
- [ ] Pact Broker can-i-deploy hoặc gate tương đương nhắm đúng environment.

### Evidence và governance
- [ ] Pact/SCC artifact có version và provenance bất biến.
- [ ] CI lưu test report, selected pact list và verification result.
- [ ] Deployment/undeployment records phản ánh runtime thực tế.
- [ ] Contract change được review như một phần của code change.
- [ ] Không chứa secret hoặc dữ liệu production trong fixture/log.
- [ ] Quyết định exception/risk acceptance có owner và thời hạn.

## 21. Tài liệu tham khảo theo phiên bản

- [Pact — Consumer testing](https://docs.pact.io/implementation_guides/jvm/consumer)
- [Pact JVM — Provider verification](https://docs.pact.io/implementation_guides/jvm/provider)
- [Pact Broker — Consumer version selectors](https://docs.pact.io/pact_broker/advanced_topics/consumer_version_selectors)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact Broker — Recording deployments](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)

Pact JVM annotations, Broker selectors, SCC DSL, generated test lifecycle và plugin configuration thay đổi theo release. Đối chiếu tài liệu đúng phiên bản dự án đang pin; khi review, ưu tiên verification log và artifact thực tế thay vì chỉ dựa vào code sample.

---

**Kết luận:** Review hợp đồng có ý nghĩa khi reviewer đối chiếu cùng lúc consumer code, contract source/artifact, provider implementation và bằng chứng verification. Consumer owner xác nhận nhu cầu và Pact interaction; provider owner xác nhận implementation, state setup và provider verification; integration owner xác nhận compatibility matrix và rollout. Khi version bất biến, selectors bao phủ consumer đang triển khai, matcher bám semantics và CI lưu đủ evidence, nhóm Java/Spring có thể phát hành thay đổi xuyên service với rủi ro tích hợp được kiểm soát.

