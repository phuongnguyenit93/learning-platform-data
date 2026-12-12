# Webhook kích hoạt xác minh hợp đồng cần kiểm tra

## Mục tiêu bài học

Trong **consumer-driven contract testing**, Pact Broker không chỉ lưu file Pact và kết quả xác minh. Broker còn có thể **phát webhook khi xuất hiện một hợp đồng cần provider kiểm tra**. Nhờ vậy, ngay sau khi consumer publish thay đổi, pipeline của provider có thể tự chạy verification mà không phải đợi developer sửa code hoặc đợi một lịch chạy cố định.

Bài học này tập trung vào webhook liên quan đến sự kiện **`contract_requiring_verification_published`** trong Pact Broker, kết hợp Java/Spring, Pact JVM và CI/CD. Sau bài học, bạn có thể:

- Phân biệt **Pact được publish**, **Pact thay đổi nội dung**, **Pact cần xác minh**, và **kết quả provider verification**.
- Thiết kế webhook kích hoạt đúng pipeline provider, chọn đúng hợp đồng và phiên bản provider để kiểm tra.
- Triển khai luồng **Broker → webhook receiver → CI provider → verifier → Broker** với xử lý lỗi, retry và chống chạy trùng.
- Dùng provider state cô lập để kiểm tra Spring Boot application thật, rồi công bố verification result gắn đúng phiên bản.
- Hiểu webhook **không phải deploy gate**: kết quả verification và `can-i-deploy` mới cung cấp bằng chứng tương thích có ngữ cảnh triển khai.
- Bảo vệ endpoint webhook trước payload không đáng tin, lộ credential, truy cập URL tùy ý và kích hoạt CI ngoài ý muốn.

## 1. Vấn đề: provider không đổi code nhưng hợp đồng vẫn đổi

Xét hai dịch vụ:

- **Checkout** là consumer của Pricing API.
- **Pricing** là provider Spring Boot.
- **Pact Broker** lưu các Pact do Checkout tạo và kết quả Pricing xác minh.

Lúc đầu, Checkout đọc giá sản phẩm:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Sau một thay đổi UI, Checkout bắt đầu cần thêm trường `discountMinor` để hiển thị giá ưu đãi. Consumer test được cập nhật rồi publish Pact phiên bản mới:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

**Câu hỏi:** Ai sẽ biết rằng Pricing phải xác minh kỳ vọng mới, khi repository Pricing không có commit nào trong ngày?

Nếu chỉ chạy provider tests khi code Pricing thay đổi, CI của Pricing có thể **không được kích hoạt**. Pact mới nằm trên Broker nhưng chưa có bằng chứng rằng Pricing đang chạy đáp ứng nó. Nếu Checkout được deploy trước, tính năng mới có thể lỗi dù pipeline của chính Checkout đã xanh.

Webhook giải quyết vấn đề về **thời điểm phối hợp**: khi Broker nhận sự kiện thích hợp, Broker gửi một thông báo đến hệ thống CI của Pricing để **yêu cầu chạy provider verification**.

Cần tách rõ:

> Webhook chỉ báo “có việc cần xác minh” và khởi động quá trình. Nó **không xác nhận** Pricing tương thích. Chỉ kết quả provider verification gắn đúng các phiên bản mới là bằng chứng.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Tại sao quan trọng? |
| --- | --- | --- |
| **Pact publication** | Checkout publish một Pact cùng consumer version/branch | Một Pact có thể được publish lại mà nội dung không đổi |
| **Contract content change** | Nội dung hợp đồng đã khác | Có thể là thay đổi có ý nghĩa với provider, nhưng không tự nói phiên bản nào cần được verify |
| **Contract requiring verification** | Broker xác định một contract cần xác minh theo ngữ cảnh/policy tương ứng | Tín hiệu hữu ích để kích hoạt provider CI |
| **Provider verification result** | Một provider build xác minh một Pact và publish PASS/FAIL | Được liên kết với provider version và nội dung Pact đã kiểm tra |

Một webhook cho sự kiện `contract_published` có thể tạo nhiều job lặp lại, vì publish lại cùng nội dung cũng là một lần publish. Một webhook theo `contract_content_changed` quan tâm đến sự thay đổi nội dung hơn, nhưng không hoàn toàn đồng nghĩa “cần xác minh đối với provider branch đang xét”. Khi dùng sự kiện `contract_requiring_verification_published`, mục tiêu là gọi provider verification khi Broker xác định hợp đồng mới **đang cần được kiểm chứng**.

**Chi tiết khi nào Broker phát từng event phụ thuộc phiên bản Pact Broker và cách cấu hình branch/version/selectors.** Vì vậy cần kiểm tra sự kiện thực tế của Broker đang vận hành khi thiết lập webhook, thay vì suy luận rằng bất kỳ lần publish nào cũng phải phát đúng một webhook.

### 2.1. “Cần kiểm tra” không có nghĩa “chắc chắn phá vỡ”

Một Pact mới có thể bổ sung kỳ vọng mà Pricing đã đáp ứng sẵn. Khi đó verification sẽ PASS. Ngược lại, Pact cũng có thể yêu cầu trường mới mà Pricing chưa trả và verification FAIL.

Webhook không có khả năng phán đoán trước kết quả. Nó giúp provider nhận được yêu cầu kiểm tra **sớm**.

### 2.2. Vì sao tên provider và branch quan trọng?

Một tổ chức có thể đồng thời có:

- Pricing nhánh `main` đang chuẩn bị release.
- Pricing nhánh `feature/discounts` đang bổ sung logic giảm giá.
- Checkout nhánh `main` đang chạy production.
- Checkout nhánh `feature/new-price-card` muốn trường `discountMinor`.

Một webhook gửi cho “Pricing” nhưng không có chính sách chọn nhánh sẽ dễ làm mơ hồ câu hỏi: **Pricing phiên bản nào phải verify Pact từ Checkout phiên bản nào?** Cần định nghĩa rõ từ đầu: ví dụ trigger một verification job cho **Pricing main hiện tại**, trong khi PR Pricing vẫn tự chạy verification với Pact được chọn theo branch policy.

## 3. Webhook trong Pact Broker là gì?

Webhook là cấu hình để Broker gửi **HTTP request tới một URL đích** khi một loại sự kiện được chọn xảy ra. URL đích có thể là:

- Endpoint của hệ thống CI/CD (nếu CI hỗ trợ trigger API an toàn).
- Một **webhook receiver** nhỏ của tổ chức, có nhiệm vụ xác thực, định tuyến rồi gọi API của CI.
- Một hàng đợi sự kiện/automation gateway nhận thông báo và khởi động job tương ứng.

Các thông tin cần cấu hình thường gồm:

| Mục cấu hình | Ví dụ minh họa |
| --- | --- |
| Event | `contract_requiring_verification_published` |
| Provider scope | `pricing` |
| Consumer scope | `checkout`, hoặc để mở nếu provider phục vụ nhiều consumer |
| HTTP method | POST |
| Endpoint | `https://ci-gateway.example.test/hooks/pact/pricing` |
| Authorization | Token/credential lưu trong secret manager |
| Request body | Dữ liệu xác định contract/consumer/provider và ngữ cảnh kích hoạt |
| Timeout/retry | Theo cơ chế và cấu hình Broker/CI receiver thực tế |
| Audit | Ghi nhận lần giao webhook và job được kích hoạt |

**Các tên field và cú pháp khai báo webhook cụ thể tùy phiên bản Broker, UI và Pact Broker CLI/API.** Bảng là mô hình cấu hình, không phải một lệnh CLI chạy nguyên xi.

### 3.1. Chọn sự kiện đúng mục đích

| Tín hiệu | Khi nào hữu ích | Rủi ro nếu dùng không đúng |
| --- | --- | --- |
| `contract_published` | Muốn thực hiện công việc cho mọi lần publish | Lặp job cho cùng nội dung/phiên bản |
| `contract_content_changed` | Muốn xử lý khi nội dung Pact mới xuất hiện | Chưa phản ánh đầy đủ ngữ cảnh nhánh/version cần verification |
| `contract_requiring_verification_published` | Muốn kích hoạt **provider verification** của hợp đồng cần kiểm tra | Phải cấu hình đúng event support, provider scope và branch policy |
| Sự kiện về verification result | Muốn gửi thông báo, phân tích chất lượng hoặc thực hiện bước hậu xử lý | Nếu lại kích hoạt cùng verification có thể tạo vòng lặp |
| Provider source/build changed | Chạy CI trên commit hoặc PR của chính provider | Không thay thế webhook khi consumer publish Pact mới |

Không chọn sự kiện chỉ theo tên gần giống. Mỗi event có ý nghĩa khác nhau, và có thể có các trường hợp **không xuất hiện webhook** do hợp đồng đã được xác minh hoặc chưa thỏa điều kiện của Broker. Provider CI vẫn cần chạy khi **code provider thay đổi**.

## 4. Luồng thực tế từ Pact mới đến kết quả kiểm chứng

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant W as Webhook receiver
    participant Q as Queue / CI orchestrator
    participant P as Pricing CI
    participant A as Pricing application test
    C->>B: Publish Pact + Checkout version/branch
    B->>B: Xác định hợp đồng cần xác minh
    B->>W: POST webhook
    W->>W: Xác thực và chuẩn hóa sự kiện
    W->>Q: Đưa vào hàng đợi (idempotent)
    W-->>B: HTTP 202 Accepted
    Q->>P: Trigger verification cho Pricing branch đã chọn
    P->>B: Lấy Pact theo selectors/pact URL tin cậy
    P->>A: Khởi động Pricing + provider states
    P->>A: Pact verifier gọi API thực
    A-->>P: HTTP response
    P->>P: So khớp theo Pact
    P->>B: Publish PASS/FAIL + Pricing version
~~~

Có ba **ranh giới trách nhiệm**:

1. **Broker** quyết định khi nào phát event và gửi request; nó không chạy code Pricing thay CI.
2. **Webhook receiver/CI** xác thực, định tuyến, chống trùng và lên lịch job; HTTP 202 chỉ có nghĩa là đã **nhận yêu cầu**, chưa có kết quả verification.
3. **Provider job** lấy đúng Pact, chạy đúng phiên bản Pricing, xác minh response thật và publish result về Broker.

Nếu receiver trả 200 nhưng không thực sự tạo job, luồng vẫn **thiếu bằng chứng verification**. Nếu job PASS nhưng publish result thất bại, Broker cũng có thể chưa đủ thông tin cho deploy gate.

## 5. Chọn chính xác contract cần verify

### 5.1. Trường hợp minh họa

Giả sử:

~~~text
Checkout:
  branch: feature/new-price-card
  commit/version: C107
  Pact provider: pricing
  new field: discountMinor

Pricing:
  branch policy for webhook: main
  checked-out commit/version: P205

Desired evidence:
  Pricing P205 verifies the relevant Pact content
  published by Checkout C107.
~~~

Webhook có thể mang liên kết đến Pact cần verify hoặc đủ thông tin để job chọn Pact từ Broker. Một nguyên tắc an toàn là:

> Webhook là **tín hiệu kích hoạt**; phiên bản Pact và provider nào được verify phải được xác định lại bằng thông tin đã kiểm soát (Broker, commit SHA, branch policy), không tin hoàn toàn vào payload bên ngoài.

### 5.2. Payload minh họa của một receiver nội bộ

~~~json
{
  "event": "contract_requiring_verification_published",
  "consumer": "checkout",
  "provider": "pricing",
  "consumerVersion": "C107",
  "consumerBranch": "feature/new-price-card",
  "pactUrl": "https://broker.example.test/pacts/provider/pricing/consumer/checkout/version/C107",
  "triggerKey": "pricing:checkout:C107:pricing-main"
}
~~~

**Đây là schema do đội ngũ tự thiết kế để giải thích webhook receiver**, **không phải khẳng định Pact Broker phát đúng các JSON field này**. Khi triển khai, đối chiếu các template variable mà Broker của dự án hỗ trợ; chỉ sử dụng những giá trị thực sự được Broker cung cấp hoặc receiver tự truy xuất từ Broker đã xác thực.

Không giả định rằng mọi webhook luôn có:

- Consumer branch hoặc provider branch.
- Một URL Pact có thể truy cập không cần credential.
- Provider commit SHA cần verify.
- Một ID event duy nhất đủ để deduplicate mọi retry.

Những thông tin còn thiếu phải được giải quyết bằng **quy tắc định tuyến đã định nghĩa trước** hoặc truy vấn Broker/CI theo API phù hợp, không dùng giá trị đoán.

### 5.3. Hai chiến lược chọn Pact

**Chiến lược A — Verify đúng Pact mà webhook chỉ tới**

Job lấy hợp đồng cụ thể (thông qua một Pact URL/ID **đã được xác thực và giới hạn về nguồn**) và verify trên Pricing candidate. Phù hợp cho phản hồi nhanh khi một consumer publish thay đổi.

**Giới hạn:** verification cho một Pact chưa chứng minh provider candidate đáp ứng **mọi Pact khác đang liên quan đến deploy**. Do đó vẫn cần kiểm tra đầy đủ theo selectors khi build/release.

**Chiến lược B — Webhook chỉ kích hoạt, provider CI tự chọn Pact**

Job chạy provider verifier với các **consumer version selectors** và provider branch policy của tổ chức (ví dụ consumer main, các Pact có liên quan tới môi trường đích và những Pact đang cần được xem xét). Nhờ vậy một lần chạy có thể xử lý nhiều contract cần verify.

**Giới hạn:** selectors quá rộng có thể tốn tài nguyên; selectors quá hẹp có thể bỏ sót Pact vừa khiến webhook được kích hoạt. Phải chứng minh rằng chính Pact mới được lựa chọn và kiểm tra, hoặc có một job verify theo URL riêng.

Các khái niệm **pending pacts** và **WIP pacts** có thể giúp quản trị việc các thay đổi consumer mới tác động đến trạng thái build provider. Chúng **không phải một event type thay thế webhook**; chúng liên quan đến cách chọn Pact, diễn giải lỗi và tiến trình chấp nhận hợp đồng mới. Không coi “CI xanh do pending” là bằng chứng verification PASS: Broker vẫn cần phản ánh kết quả xác minh thực tế.

## 6. Thiết kế webhook receiver an toàn

Để Broker không phải giữ credential toàn quyền của CI trong URL, có thể đặt một receiver trung gian:

~~~text
Pact Broker
   |
   | HTTPS POST + credential chuyên dụng
   v
Webhook receiver
   |-- Xác thực người gửi
   |-- Chỉ chấp nhận provider "pricing"
   |-- Kiểm tra Pact URL thuộc Broker allowlist
   |-- Chuẩn hóa triggerKey, bỏ bản sao trùng
   |-- Đưa job vào queue
   v
CI service
   |-- Checkout provider code đúng branch/commit
   |-- Đọc Pact từ Broker bằng credential riêng
   |-- Chạy verifier và publish result
~~~

### 6.1. Pseudocode Spring Web cho receiver

Code dưới đây minh họa các **điểm kiểm soát**, không phải một endpoint production hoàn chỉnh. Các lớp `WebhookAuthenticator`, `PactUrlPolicy`, `VerificationJobQueue` và `VerificationSignal` là thành phần do dự án định nghĩa.

~~~java
@RestController
@RequestMapping("/internal/pact-hooks")
class PricingPactWebhookController {

    private final WebhookAuthenticator authenticator;
    private final PactUrlPolicy urlPolicy;
    private final VerificationJobQueue queue;

    PricingPactWebhookController(
            WebhookAuthenticator authenticator,
            PactUrlPolicy urlPolicy,
            VerificationJobQueue queue) {
        this.authenticator = authenticator;
        this.urlPolicy = urlPolicy;
        this.queue = queue;
    }

    @PostMapping("/pricing")
    ResponseEntity<Void> onEvent(
            @RequestHeader("Authorization") String authorization,
            @RequestBody VerificationSignal signal) {

        authenticator.requireValid(authorization);

        if (!"pricing".equals(signal.provider())) {
            return ResponseEntity.badRequest().build();
        }
        if (!"contract_requiring_verification_published"
                .equals(signal.event())) {
            return ResponseEntity.badRequest().build();
        }

        urlPolicy.requireTrustedBrokerResource(signal.pactUrl());
        queue.enqueueOnce(signal, "pricing-main");

        return ResponseEntity.accepted().build();
    }
}
~~~

**Quan trọng:** đoạn mã chưa bao gồm xử lý lỗi, body size limit, telemetry, replay protection và xác thực payload; không sử dụng trực tiếp khi chưa hoàn thiện.

- `requireValid` phải thực sự xác thực credential của Broker/automation gateway, sử dụng phép so sánh an toàn khi phù hợp.
- `requireTrustedBrokerResource` phải dùng allowlist protocol HTTPS, host/port và URL shape; không được cho phép SSRF qua `pactUrl` tùy ý.
- `enqueueOnce` phải là thao tác **lưu bền/idempotent** để nhận lại webhook không sinh vô hạn job.
- Lệnh tạo CI job phải dùng provider repo và workflow **cố định trong cấu hình nội bộ**. Không cho payload đặt shell command, repository URL, path checkout hoặc credential.

### 6.2. Xác thực và bảo vệ bí mật

Một số cách bảo vệ:

1. Dùng **HTTPS** và credential chuyên dụng với quyền tối thiểu; không đưa token vào query string.
2. Cấu hình authorization header/secret theo khả năng webhook của Broker và receiver.
3. Nếu hạ tầng thực sự hỗ trợ chữ ký thông điệp, xác minh chữ ký **theo cơ chế đó**; **không giả định mọi webhook Pact Broker đều có HMAC signature mặc định**.
4. Hạn chế IP/network khi phù hợp, dùng rate limiting và theo dõi lỗi xác thực.
5. Không in raw token hoặc JSON có credential vào log, artifact test hoặc thông báo chat.
6. Chỉ để job CI có quyền đọc Pact và publish verification result của đúng phạm vi; không truyền token CI có quyền triển khai production vào webhook receiver.

Webhook payload là **dữ liệu không đáng tin** cho đến khi được xác thực và kiểm soát. Ngay cả payload từ nguồn đã xác thực cũng không được biến thành script command tùy ý.

### 6.3. Trả HTTP status thế nào?

- **202 Accepted:** receiver đã xác thực và **ghi nhận được** job vào queue một cách bền vững.
- **200 OK:** có thể phù hợp nếu endpoint hoàn thành xử lý nhận sự kiện ngay, nhưng không có nghĩa provider verification PASS.
- **4xx:** yêu cầu không hợp lệ hoặc không được phép. Đừng retry vô hạn cùng payload sai.
- **5xx:** receiver không thể tiếp nhận an toàn; Broker/automation layer có thể retry tùy chính sách.

Không trả 202 trước khi việc ghi nhận job thực sự thành công; nếu queue ghi thất bại mà vẫn trả thành công, yêu cầu verification có thể bị mất.

## 7. Chống chạy trùng, retry và chạy sai phiên bản

Webhook delivery có thể bị gửi lại sau timeout, mạng đứt, retry theo policy hoặc thao tác replay thủ công. Nếu mỗi request đều kích hoạt build mới, một lần publish có thể chạy hàng chục job giống nhau.

### 7.1. Idempotency key cần chứa đúng phạm vi

Một khóa minh họa:

~~~text
provider = pricing
targetProviderBranch = main
targetProviderCommit = P205
pactContentIdentity = SHA256(<canonical pact content>)  // minh họa
selectionPolicy = webhook-v1

dedupeKey = hash(provider, targetProviderCommit,
                 pactContentIdentity, selectionPolicy)
~~~

Đây là **mô hình thiết kế khóa nội bộ**, không phải công thức hash bắt buộc của Pact Broker. Nếu hợp đồng được biểu diễn qua nhiều phiên bản consumer có cùng nội dung, có thể gom job theo **nội dung Pact** khi policy cho phép; nếu cần báo cáo theo mỗi phiên bản/branch thì phải giữ thêm ngữ cảnh tương ứng.

Hai điều kiện quan trọng:

- **Provider commit thay đổi → phải cho phép verify lại**, dù nội dung Pact không đổi. Không dùng duy nhất `consumerVersion` làm khóa toàn cục.
- **Retry một job thất bại → phải có cơ chế thử lại có kiểm soát**, không được khóa vĩnh viễn vì từng có một record “started”.

### 7.2. Chiến lược xử lý sự kiện

~~~mermaid
flowchart TD
    A["Webhook đến receiver"] --> B{"Đúng nguồn và provider?"}
    B -- "Không" --> R["Reject và ghi audit"]
    B -- "Có" --> C["Xác định target commit + Pact identity"]
    C --> D{"Job cùng khóa đang chạy hoặc PASS?"}
    D -- "Đã có" --> E["ACK duplicate, không sinh job mới"]
    D -- "Chưa có" --> F["Ghi durable queue record"]
    F --> G["ACK 202"]
    G --> H["CI chạy verification"]
    H --> I{"Kết quả?"}
    I -- "PASS" --> J["Publish PASS + provider version"]
    I -- "FAIL" --> K["Publish FAIL; ghi lỗi có thể điều tra"]
    I -- "Lỗi hạ tầng" --> L["Retry hữu hạn / đưa vào dead-letter queue"]
~~~

Tránh làm quá nhiều công việc đồng bộ trong HTTP receiver. Tốt hơn là xác thực, ghi nhận job bền vững rồi trả lời; CI thực hiện tác vụ có thể kéo dài độc lập. Có thể gộp nhiều webhook gần nhau vào cùng một verification job miễn không **bỏ sót** hợp đồng mới nào mà chính sách yêu cầu kiểm tra.

### 7.3. Race condition của nhiều webhook

Ví dụ hai lần publish liên tiếp:

~~~text
10:00 Checkout publish C107 -> job A cho Pricing P205
10:01 Checkout publish C108 -> job B cho Pricing P205
10:02 job B hoàn tất PASS
10:05 job A hoàn tất FAIL
~~~

Không được lấy đơn giản “kết quả gần nhất” để ghi đè trạng thái toàn hệ thống. Broker cần lưu **kết quả gắn với Pact content/consumer version và provider version**, sau đó đánh giá khả năng triển khai dựa trên **đúng những phiên bản liên quan**, không dựa trên thứ tự hoàn thành của job.

Với CI, có thể debounce/coalesce nhưng phải xác định C108 có thay thế toàn bộ nhu cầu kiểm tra C107 hay không. Nếu C107 vẫn được deploy ở môi trường khác, không thể tự ý bỏ qua sự tương thích của nó.

## 8. Provider verification thực sự làm gì trong Java/Spring?

Webhook không kiểm tra endpoint; **Pact JVM provider verifier** mới kiểm tra. Giả sử Pricing dùng Spring Boot và một database test dành riêng cho CI.

### 8.1. Khung provider test

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 is available for checkout")
    void skuAvailable() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND")
        );
    }

    @AfterEach
    void cleanup() {
        repository.deleteBySku("sku-42");
    }
}
~~~

**Đây là khung minh họa**, chưa phải file Java độc lập để biên dịch. Cần import và dependency tương ứng với Pact JVM JUnit 5, Spring Boot, datasource test, cấu hình Broker và selection policy. Những kiểu `PriceRepository`, `PriceEntity` là của ứng dụng.

Những điểm cần giữ đúng:

- `@Provider("pricing")` phải khớp provider name trên Broker.
- `@PactBroker` lấy Pact theo cấu hình Broker/selectors của job; **không mặc nhiên biết pactUrl trong webhook** nếu job không truyền/chọn nó.
- `HttpTestTarget` gọi HTTP vào Pricing application đang chạy.
- `@State` chuẩn bị dữ liệu để Pricing trả response thực; không trả JSON dựng sẵn thay controller/service.
- `@AfterEach` dọn fixture; cần test database cô lập để tránh xóa dữ liệu của worker khác.
- Nếu gọi HTTP qua random port, rollback ở test thread **không tự rollback** giao dịch do HTTP server thread commit.

Nếu Pricing có downstream service, có thể stub outbound dependency; tránh mock toàn bộ PricingService hoặc controller rồi tuyên bố đã verify provider implementation.

### 8.2. Mục tiêu của job CI

Một job được webhook kích hoạt thường cần:

1. Xác định nhánh/commit Pricing cần xác minh và checkout đúng code.
2. Cấp database, credential và service stub dành riêng cho test.
3. Lấy **Pact cần kiểm tra**, theo nguồn tin cậy và selectors đã thống nhất.
4. Chạy provider verification đối với build Pricing đang xét.
5. Công bố **kết quả xác minh thực tế** với **provider version** và **branch** phù hợp.
6. Ghi log đủ để điều tra nhưng không lộ token.
7. Đóng/dọn tài nguyên dù test thành công hay thất bại.

Ví dụ pseudo-pipeline (không phải Jenkinsfile/GitHub Actions YAML hoàn chỉnh):

~~~text
on verified webhook signal for provider "pricing":
    commit = resolveTargetCommit("pricing", branch="main")
    pacts = resolveRequiredPactsFromTrustedBroker(signal, policy)

    checkout pricing at commit
    start isolated test database
    configure broker URL and read-only verification credentials
    run Pact JVM provider verification for pacts

    publish actual verification results
      providerVersion = commit
      providerBranch = "main"
      consumerPactIdentity = each verified Pact

    record CI outcome
    cleanup test resources
~~~

**Quan trọng:** nếu verifier chỉ chạy một số Pact qua webhook, job release đầy đủ vẫn cần xác minh các selectors liên quan đến các consumer đang deployed/released. Một webhook đơn lẻ không thay thế toàn bộ bộ kiểm thử provider.

### 8.3. Trường hợp “trông có vẻ đã chạy nhưng chưa có bằng chứng”

| Hiện tượng | Tại sao chưa đủ | Cách xử lý |
| --- | --- | --- |
| Webhook delivery HTTP 200 | Chỉ xác nhận phía receiver | Kiểm tra job CI được enqueue và chạy |
| Job CI xanh vì không tìm thấy Pact nào | Không có interaction được verify | Kiểm tra selectors/URL; thiếu Pact phải là tín hiệu cần điều tra |
| Test chỉ mock controller trả JSON | Không chạy implementation provider thật | Verify app thật, chỉ stub dependency phía sau |
| Verification PASS nhưng không publish về Broker | Broker không có matrix tương thích cần thiết | Bật publication, kiểm tra credential và provider version |
| Publish result gắn provider version cũ | Không chứng minh commit mới | Dùng commit SHA của build đang chạy |
| Job chỉ verify Checkout feature Pact | Chưa chứng minh tương thích với consumer main/deployed | Chạy tập selectors đầy đủ trước deploy |
| CI xanh do pending Pact nhưng verification thực tế FAIL | Pending thay đổi việc build có bị chặn hay không | Quan sát kết quả thực trên Broker, không nhầm build status với contract compatibility |

## 9. Cách dùng pending/WIP mà không hiểu nhầm kết quả

Trong consumer-driven contract testing, producer có thể nhận một kỳ vọng mới mà chưa kịp triển khai. Nếu mọi Pact mới đều bắt provider main pipeline FAIL ngay, team provider có thể bị chặn bởi thay đổi nằm trên consumer feature branch.

Một chiến lược có kiểm soát:

- **Webhook** thông báo có Pact cần verify, tạo job và kết quả cụ thể.
- **Pending pacts** cho phép quản lý cách một verification thất bại ảnh hưởng tới trạng thái build trong giai đoạn hợp đồng chưa được provider chấp nhận, tùy policy/config.
- **WIP pacts** giúp chọn các Pact mới cần được đưa vào vòng xác minh theo cơ chế Broker và selectors phù hợp.
- **`can-i-deploy`** đánh giá ma trận phiên bản cho môi trường đích, không chỉ nhìn trạng thái xanh/đỏ của một CI job.

Ví dụ:

~~~text
C107 Checkout feature requires discountMinor.
P205 Pricing main does not return discountMinor.

Webhook -> Pricing verification job:
  actual contract verification: FAIL

If this is a pending contract:
  provider CI build policy may avoid blocking normal build,
  but verification result must still indicate incompatibility.

Deployment decision:
  Checkout C107 must not be assumed compatible with Pricing P205.
  Re-verify after Pricing implements discountMinor, then evaluate
  can-i-deploy for target environment.
~~~

Sự khác biệt giữa **build pass** và **contract verification pass** đặc biệt quan trọng. Không được báo cáo “Pricing đã tương thích” chỉ vì job có exit code 0 khi bật chế độ pending.

## 10. Webhook không thay thế các trigger CI khác

Có ít nhất bốn nguồn sự kiện cần được xử lý:

| Điều gì thay đổi? | Trigger phù hợp | Lý do |
| --- | --- | --- |
| Consumer publish Pact cần xác minh | Pact Broker webhook | Provider không có commit nhưng cần biết yêu cầu mới |
| Provider thay đổi code | Provider PR/build CI | Pact cũ có thể bị phá bởi code provider mới |
| Phiên bản được chuẩn bị deploy | Release/deployment gate | Cần đánh giá đúng cặp phiên bản của môi trường |
| Hạ tầng/verifier/webhook bị lỗi hoặc bỏ sót event | Reconciliation job/scheduled verification | Khôi phục bằng chứng còn thiếu |

### 10.1. Vì sao cần reconciliation?

Webhook là một **tín hiệu sự kiện**, không phải bảo đảm vĩnh viễn rằng job sẽ chạy. Receiver có thể ngừng hoạt động, credential hết hạn, cấu hình event sai hoặc CI job bị hủy.

Một **reconciliation job** có thể định kỳ so sánh các Pact theo policy với kết quả verification hiện có cho provider version/branch quan tâm, rồi khởi động lại những xác minh còn thiếu. Không cần kiểm tra liên tục quá mức; chọn chu kỳ và phạm vi phù hợp nhu cầu phát hành.

Đồng thời thiết lập cảnh báo khi:

- Webhook liên tiếp trả non-2xx.
- Delivery thành công nhưng không thấy CI job.
- Job chạy nhưng không verify Pact nào.
- Provider version có Pact liên quan mà không có verification result.
- Credential Broker/CI sắp hết hạn.
- Tỷ lệ job duplicate hoặc retry tăng bất thường.

### 10.2. Tránh vòng lặp sự kiện

Không cấu hình “mỗi khi publish verification result thì kích hoạt lại provider verification không điều kiện”. Điều này có thể tạo vòng lặp:

~~~text
verification finishes
  -> result published
    -> webhook fires
      -> new verification job
        -> new result published
          -> ...
~~~

Sử dụng event phù hợp (contract needing verification) và chỉ tạo các bước hậu xử lý riêng với điều kiện rõ ràng khi xử lý event về kết quả.

## 11. Phân tích lỗi từ đầu đến cuối

Để debug, luôn xác định lỗi nằm ở **delivery, orchestration, verification hay publication**.

### 11.1. Các trạng thái cần quan sát

~~~mermaid
flowchart TD
    A["Consumer publish Pact"] --> B{"Broker phát webhook?"}
    B -- "Không" --> X["Xem event type, scope, selector, cấu hình"]
    B -- "Có" --> C{"Receiver nhận và chấp nhận?"}
    C -- "Không" --> Y["Kiểm tra auth, URL, TLS, HTTP response"]
    C -- "Có" --> D{"CI job được tạo?"}
    D -- "Không" --> Z["Kiểm tra queue, idempotency, rate limit"]
    D -- "Có" --> E{"Verifier chọn đúng Pact?"}
    E -- "Không" --> Q["Kiểm tra selectors và Broker credential"]
    E -- "Có" --> F["Chạy verification"]
    F --> G{"Kết quả publish được?"}
    G -- "Không" --> R["Kiểm tra publish permission, version, network"]
    G -- "Có" --> H["Đánh giá compatibility theo môi trường"]
~~~

### 11.2. Bảng triệu chứng cụ thể

| Triệu chứng | Nguyên nhân khả dĩ | Bước chẩn đoán |
| --- | --- | --- |
| Checkout publish nhưng Pricing CI không chạy | Sai webhook event, thiếu webhook, scope provider sai | Xem delivery/event của Broker và trigger policy |
| Receiver báo 401/403 | Token hết hạn hoặc chính sách auth khác | Rotate credential và thử request an toàn |
| Receiver trả 200 nhưng không có job | Enqueue không bền hoặc logic định tuyến sai | Audit trace event → queue record → CI job ID |
| Một publish tạo nhiều job | Retry/replay không dedupe | Tạo khóa idempotency có provider commit |
| Job chạy nhưng không có Pact | Selector không bao gồm consumer branch mới | Ghi selectors và Pact identity được chọn |
| Provider verification fail | Pricing chưa trả field, state sai hoặc matcher quá chặt | So khớp actual response, fixture và Pact |
| Provider verification pass nhưng Broker không thấy | Chưa bật publish result hoặc sai credential | Kiểm tra publication, provider version/branch |
| Job cũ FAIL sau job mới PASS | Race completion, dashboard dùng “latest job” | Dựa vào ma trận version/content cụ thể |
| `can-i-deploy` vẫn chặn dù một Pact đã PASS | Thiếu các cặp/version khác hoặc deployment metadata | Xem toàn bộ tập consumer/provider liên quan đến môi trường |
| Webhook test thủ công PASS nhưng thực tế vẫn không chạy | Test manual không tái hiện điều kiện phát event thật | Publish một Pact mới cần verify và kiểm tra toàn tuyến |

## 12. Một kịch bản từ FAIL tới triển khai an toàn

**Tình huống:** Checkout C107 bổ sung kỳ vọng `discountMinor`. Pricing P205 chưa có trường này.

### Bước 1 — Checkout publish Pact mới

Checkout CI chạy Pact consumer test, trong đó client thật đọc response mẫu chứa `discountMinor`. CI publish Pact lên Broker với consumer version C107 và branch rõ ràng.

### Bước 2 — Broker phát sự kiện cần verify

Nếu Pact đó thỏa điều kiện phát sự kiện theo Broker configuration, webhook `contract_requiring_verification_published` gửi thông báo đến receiver của Pricing.

**Điều kiện cần:** webhook đã đăng ký đúng provider/event; URL reachable; credential còn hiệu lực.

### Bước 3 — Receiver kích hoạt Pricing CI

Receiver xác thực nguồn, xác định commit P205 trên Pricing main, lưu triggerKey, đưa job vào queue và trả 202. Nó không trả kết quả PASS/FAIL của Pact vì CI còn chưa chạy.

### Bước 4 — Pricing xác minh và FAIL

Verifier gọi Pricing Spring Boot build P205 với provider state `sku-42 has price 199000 VND`. Response thực tế thiếu `discountMinor`; với matching rules yêu cầu trường này, Pact verification FAIL.

Job publish verification result phản ánh thất bại, gắn đúng P205 và Pact content. Nếu hợp đồng pending, exit code của build có thể chịu policy pending; điều đó **không làm thay đổi tính không tương thích** của cặp phiên bản.

### Bước 5 — Pricing sửa code và verify lại

Developer thêm logic tính giảm giá vào Pricing branch phù hợp. Pricing P206 chạy provider verification trong chính CI của provider (không cần phải đợi Checkout publish lại Pact). Nếu thực thi đúng contract, verification PASS và được publish với P206.

### Bước 6 — Quyết định deploy

Trước khi phát hành Checkout C107 hoặc Pricing P206, pipeline dùng Pact Broker để đánh giá `can-i-deploy` cho môi trường đích và các phiên bản đang được triển khai/phát hành. Nếu thiếu bằng chứng tương thích với một consumer/provider version khác, chưa đủ điều kiện chỉ vì C107/P206 PASS.

**Bài học:** webhook giải quyết **độ trễ phát hiện và điều phối công việc**; provider verification giải quyết **bằng chứng kỹ thuật**; deploy gate giải quyết **quyết định tương thích theo môi trường**.

## 13. Thực hành có hướng dẫn

Giả sử bạn có:

- Checkout consumer tests viết bằng Pact JVM.
- Pricing provider Spring Boot và provider states có database test cô lập.
- Pact Broker với các consumer/provider version và branch đang được dùng.
- Một CI có API trigger job cùng receiver nhận HTTPS POST.

### Phần A — Cấu hình webhook

1. Đăng ký webhook có event `contract_requiring_verification_published`, scope đến provider `pricing`; giới hạn consumer `checkout` nếu đó là policy mong muốn.
2. Chọn endpoint và credential chuyên dụng. Đảm bảo receiver không trực tiếp chạy shell từ request body.
3. Thiết lập quy tắc chọn Pricing branch/commit; ví dụ webhook luôn verify Pricing main hiện tại.
4. Viết log correlation từ webhook đến CI job ID và Pact identity, không ghi secret.
5. Thử delivery trong môi trường test; phân biệt thử endpoint với việc thực sự tạo **event cần verify** trong Broker.

### Phần B — Kiểm tra nghiệp vụ

6. Publish Pact Checkout C107 thêm trường `discountMinor`.
7. Xác minh receiver nhận signal và tạo đúng một job Pricing, ngay cả khi delivery bị replay.
8. Chạy verifier qua HTTP vào Pricing build hiện tại, không mock controller/service tạo response.
9. Nếu Pricing chưa có trường, ghi nhận **verification FAIL** trong Broker. Xác nhận webhook HTTP 202 không bị hiểu nhầm thành PASS.
10. Bổ sung field trong Pricing P206, verify lại khi provider code đổi và publish kết quả đúng version.
11. Chạy kiểm tra compatibility của môi trường đích, không chỉ kiểm tra exit code job pending.

### Phần C — Khả năng phục hồi

12. Giả lập receiver trả 500 một lần, kiểm tra retry theo policy và dedup khi nhận lại.
13. Giả lập queue nhận tín hiệu nhưng CI không chạy; chứng minh có cảnh báo/reconciliation.
14. Gửi payload có provider khác, Pact URL khác host Broker, branch chứa ký tự nguy hiểm; receiver phải từ chối/không thực thi shell không đáng tin.
15. Publish hai Pact liên tiếp và cho job mới hoàn thành trước job cũ; xác minh dashboard/deploy logic dựa trên version/content chứ không dựa thứ tự kết thúc.
16. Tạo hai provider builds P205 và P206 cho cùng Pact; idempotency không được chặn verification mới của P206.

**Tiêu chí hoàn thành:** khi consumer publish Pact thật sự cần kiểm tra, một provider CI job được lên lịch an toàn; job kiểm tra đúng Pact trên đúng provider version, publish kết quả, xử lý duplicate/retry, và deployment decision chỉ dựa trên bằng chứng tương thích liên quan.

## 14. Checklist triển khai production

Trước khi đưa webhook vào CI/CD chính thức, rà soát:

- [ ] Event type thực sự là sự kiện **hợp đồng cần verify** mà Broker phiên bản đang dùng hỗ trợ.
- [ ] Webhook scope tới đúng provider/consumer và không vô tình trigger toàn hệ thống.
- [ ] Receiver có HTTPS, auth, giới hạn request và chính sách URL allowlist.
- [ ] Credential không nằm trong URL, log hoặc file Pact; được rotate theo chính sách.
- [ ] Payload không được phép chọn lệnh shell, repository hay credential tùy ý.
- [ ] Trigger có idempotency; retry hữu hạn, dead-letter hoặc manual replay khi cần.
- [ ] Có correlation ID từ delivery đến queue, CI job, Pact identity và verification result.
- [ ] Job xác định đúng Pricing source commit/branch và đúng Pact(s) cần kiểm tra.
- [ ] Provider verification gọi implementation Spring Boot thật ở ranh giới hợp đồng.
- [ ] Provider states cô lập, reset fixtures, không dùng database chung không kiểm soát.
- [ ] Kết quả PASS/FAIL được publish với provider version/branch chính xác.
- [ ] Pending/WIP được hiểu đúng; build xanh không tự động đồng nghĩa contract PASS.
- [ ] Provider commit tự kích hoạt verification kể cả khi consumer Pact không đổi.
- [ ] Release pipeline dùng compatibility evidence và `can-i-deploy` cho môi trường đích.
- [ ] Có cảnh báo delivery/job/publication và phương án reconciliation khi webhook bị bỏ lỡ.

## Tổng kết

**Webhook kích hoạt xác minh hợp đồng cần kiểm tra** là cơ chế nối Pact Broker với CI của provider khi consumer publish kỳ vọng mới cần được đánh giá. Sự kiện `contract_requiring_verification_published` đặc biệt phù hợp với mục tiêu này, nhưng cách phát sự kiện và chọn Pact phải phù hợp phiên bản Broker, branch selectors và chính sách dự án. Trong Java/Spring, job được kích hoạt cần chạy Pact JVM provider verification trên build thật với provider state cô lập, sau đó publish kết quả gắn đúng provider version. Bảo vệ webhook bằng xác thực, allowlist, idempotency, retry hữu hạn và giám sát. Cuối cùng, **webhook thành công không đồng nghĩa contract tương thích**: chỉ verification evidence đầy đủ và đánh giá `can-i-deploy` theo phiên bản/môi trường mới hỗ trợ quyết định triển khai an toàn.
