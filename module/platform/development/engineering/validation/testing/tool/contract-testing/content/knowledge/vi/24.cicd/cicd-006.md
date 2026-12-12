# Thiết kế webhook và tránh vòng lặp kích hoạt build

Trong quy trình contract testing, một consumer có thể publish Pact mới lên Pact Broker. Broker gửi webhook tới CI của provider để yêu cầu xác minh hợp đồng đó. Provider CI chạy Pact verifier, sau đó publish verification result trở lại Broker. Đây là một luồng tự động hữu ích: consumer nhận phản hồi sớm mà không phải chờ provider có commit mới.

Tuy nhiên, nếu webhook được cấu hình quá rộng, chính kết quả của build có thể kích hoạt build tiếp theo. Ví dụ: consumer publish Pact → Broker webhook chạy provider build → provider publish verification result → webhook khác lại chạy provider build → job mới lại publish result. Một vòng lặp tương tự có thể xảy ra khi CI commit file generated, cập nhật version hoặc ghi deployment metadata và chính commit đó lại kích hoạt pipeline.

Bài thuộc chương **CI/CD** của module thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là thiết kế webhook event-driven cho provider verification, phân biệt event cần phản hồi với event chỉ để ghi nhận, ngăn trigger tự quay lại nguồn phát, xử lý retry/duplicate, kiểm soát concurrency, bảo mật receiver và giữ cho release gate có bằng chứng đúng. Mục tiêu là đạt **feedback nhanh, có thể truy vết và không tạo build vô hạn**.

## 1. Webhook trong contract testing giải quyết vấn đề gì?

Nếu chỉ dùng provider CI chạy khi có commit, Pact mới do consumer publish có thể phải chờ tới lần provider build tiếp theo mới được xác minh. Webhook cho phép Broker chủ động thông báo một sự kiện liên quan tới hợp đồng để provider pipeline bắt đầu sớm.

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant W as Webhook receiver
    participant P as Provider CI
    participant V as Pact verifier

    C->>B: Publish consumer Pact
    B->>W: Event: contract requires verification
    W->>P: Dispatch verification job
    P->>V: Verify selected Pact on provider build
    V-->>P: PASS / FAIL
    P->>B: Publish verification result
    B-->>P: Result stored
```

Webhook không thay thế Pact Broker hoặc Pact verifier. Nó là **cơ chế thông báo và khởi chạy công việc**:

- Broker lưu Pact, participant versions, branches và verification records.
- Webhook báo cho hệ thống bên ngoài biết một event đã xảy ra.
- Receiver xác thực request, lọc event và chuyển thành CI job.
- Provider verifier thực thi interaction với provider.
- Provider CI publish kết quả gắn với provider version thực tế.

Một HTTP response thành công từ receiver chỉ chứng minh request đã được nhận hoặc chấp thuận xử lý. Nó không chứng minh Pact đã được tải, provider test đã chạy hay verification đã PASS.

## 2. Nhận diện những event có thể tạo vòng lặp

Một webhook subscription nên được chọn theo **mục tiêu của job**, không chỉ theo việc “Broker có thay đổi gì”.

Các event có thể xuất hiện trong workflow (tên và điều kiện cụ thể tùy Pact Broker/PactFlow version và cấu hình):

| Nhóm event | Ý nghĩa | Có nên khởi chạy provider verification? |
|---|---|---|
| Pact/contract được publish hoặc cần verification | Có consumer contract mới hoặc version cần provider phản hồi | Thường có, nếu đúng provider và đúng policy |
| Contract content thay đổi | Nội dung Pact của cặp participant thay đổi | Có thể có; cần lọc theo provider/pair |
| Provider verification result được publish | Provider vừa ghi nhận PASS/FAIL cho Pact | Thường không khởi chạy lại cùng verification |
| Deployment/release được ghi nhận | Version đã được triển khai hoặc phát hành | Thường phục vụ selection/release policy; không mặc định chạy lại provider test |
| Webhook delivery/test event | Kiểm tra cấu hình receiver | Không chạy verification thật |
| Sự kiện quản trị hoặc metadata | Thay đổi branch/tag/environment hoặc cấu hình | Chỉ chạy khi workflow có yêu cầu cụ thể |

Tên event thực tế, template variables và payload phải lấy từ tài liệu/ cấu hình của Broker đang sử dụng. Không giả định mọi bản Pact Broker đều phát đúng một tên event hoặc payload giống ví dụ trong bài.

### 2.1. Phân biệt event nguồn và event phản hồi

Trong luồng consumer-driven:

- **Nguồn kích hoạt:** consumer publish Pact/version cần provider xác minh.
- **Kết quả phản hồi:** provider publish verification result.
- **Bước phát hành:** pipeline ghi nhận deployment/release sau khi ứng dụng thực sự được triển khai.

Nếu cùng một webhook subscription lắng nghe cả event nguồn và event phản hồi, provider result có thể kích hoạt lại chính job đã tạo ra result đó. Hãy thiết kế allowlist chỉ nhận event thực sự cần tạo verification job.

## 3. Vòng lặp build hình thành như thế nào?

### 3.1. Vòng lặp do nghe verification result

Một cấu hình lỗi có thể như sau:

```text
1. checkout-service publish Pact
2. Broker gửi webhook "Pact published"
3. catalog-api CI chạy provider verification
4. catalog-api CI publish verification result
5. Broker gửi webhook "verification published"
6. Cùng receiver coi event này là lý do chạy provider verification
7. catalog-api CI lại publish verification result
8. Quay lại bước 5
```

Job có thể không đổi code nhưng vẫn tiêu tốn runner, tải Pact, tạo log và ghi result lặp. Nếu CI tạo application version mới cho mỗi job, hệ thống còn có thể sinh ra một chuỗi version vô nghĩa.

### 3.2. Vòng lặp do consumer publish lại Pact

Một vòng khác:

```text
Consumer build
  -> run Pact tests
  -> publish Pact
  -> webhook starts provider build
  -> provider build triggers downstream consumer build
  -> consumer build runs Pact tests
  -> publish same Pact again
  -> webhook starts provider build again
```

Điểm lỗi là consumer build được kích hoạt bởi kết quả provider nhưng vẫn chạy publication step như thể có contract mới. Nếu event subscription không phân biệt content change với result publication, hoặc consumer pipeline luôn publish lại artifact, hệ thống có thể lặp.

### 3.3. Vòng lặp do CI tự commit

Một số pipeline cập nhật file version, badge, generated metadata hoặc commit trạng thái sau khi build:

```text
CI build
  -> writes generated file
  -> bot commits to same repository
  -> push event starts CI
  -> CI writes generated file again
  -> bot commits again
  -> ...
```

Không phải mọi generated commit đều xấu; nhưng nếu nội dung thay đổi mỗi lần hoặc bot commit không được lọc, pipeline có thể tự kích hoạt liên tục.

### 3.4. Vòng lặp do deployment event

Nếu webhook chạy verification khi deployment được ghi nhận, trong khi verification job lại tự deploy một service hoặc ghi lại deployment record, event có thể quay lại receiver. Deployment recording nên là kết quả của release pipeline sau deploy thành công; nó không nên vô tình trở thành trigger để chạy chính release pipeline đó lần nữa.

## 4. Sơ đồ event flow có guard chống loop

Một thiết kế an toàn tách **event ingestion**, **job dispatch**, **verification** và **result publication**:

```mermaid
flowchart TD
    A["Pact Broker event"] --> B["Webhook receiver"]
    B --> C["Authenticate + validate payload"]
    C --> D{"Event type allowed?"}
    D -->|No| X["Acknowledge and ignore"]
    D -->|Yes| E["Resolve provider + Pact reference"]
    E --> F["Check idempotency key"]
    F --> G{"Already processed or running?"}
    G -->|Yes| H["Deduplicate / return accepted"]
    G -->|No| I["Enqueue bounded verification job"]
    I --> J["Pin provider build + verify Pact"]
    J --> K["Publish verification result"]
    K --> L["Audit completion; no self-trigger"]
```

Các guard quan trọng:

1. **Event allowlist:** chỉ event phù hợp được tạo provider job.
2. **Participant/pair filter:** chỉ nhận event thuộc provider mà receiver quản lý.
3. **Idempotency:** cùng một event/contract/provider build không tạo vô hạn jobs.
4. **Correlation:** lưu quan hệ giữa event nguồn và job/result.
5. **Pinned build identity:** job chạy trên provider artifact/version đã xác định.
6. **No self-trigger:** event do chính verification result/deployment step tạo ra không quay lại cùng subscription.
7. **Concurrency limit:** giới hạn số job đồng thời theo provider/resource.
8. **Dead-letter/reconciliation:** xử lý event lỗi hoặc bị bỏ lỡ mà không tạo retry vô hạn.

## 5. Chọn đúng webhook subscription và filter

Một receiver thường nên chỉ nhận event có ý nghĩa đối với workflow. Ví dụ, provider `catalog-api` cần phản hồi Pact mới mà nó là provider. Receiver nên kiểm tra:

- Event type thuộc allowlist.
- Provider participant là `catalog-api`.
- Consumer participant thuộc phạm vi mà provider team quản lý hoặc được phép xác minh.
- Contract reference/Pact URL đến từ Broker tin cậy.
- Consumer version/branch hợp lệ và không rỗng.
- Event chưa được xử lý hoặc chưa có job đang chạy cho cùng mục tiêu.
- Event không phải verification result do chính provider job vừa publish.

Không chỉ dựa vào tên event ở payload. Phải xác thực nguồn request trước khi tin các trường participant/version.

### 5.1. Ví dụ policy cho provider webhook

Một policy khái niệm:

```yaml
webhookPolicy:
  provider: catalog-api
  allowedEventTypes:
    - contract-requiring-verification
  ignoredEventTypes:
    - provider-verification-published
    - deployment-recorded
  allowedBrokerHosts:
    - broker.example.internal
  maxConcurrentJobs: 3
  deduplicateBy:
    - provider
    - pactReference
    - providerBuildVersion
```

Đây là **pseudo-YAML mô tả policy receiver**, không phải schema cấu hình Pact Broker. Tên event phải thay bằng event thực mà Broker version đang cung cấp. Nếu Broker không có event type phân biệt rõ như ví dụ, receiver cần lọc bằng event metadata/route riêng và kiểm tra kỹ điều kiện.

### 5.2. Một subscription cho mỗi provider hay một subscription chung?

| Cách tổ chức | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|
| Webhook riêng cho mỗi provider | Quyền, routing và logs rõ; dễ giới hạn scope | Nhiều cấu hình cần quản lý |
| Receiver chung, route theo provider | Giảm số endpoint và tái sử dụng logic | Cần allowlist, authorization và rate limit chặt |
| Một job tổng cho mọi provider | Dễ triển khai ban đầu | Có thể chạy quá rộng, khó deduplicate và dễ tạo coupling |

Nếu tổ chức có nhiều provider, receiver chung có thể hữu ích nhưng phải route theo participant đã được xác thực. Không cho payload tự chọn repository/CI project tùy ý; điều đó có thể trở thành đường gọi pipeline trái phép.

## 6. Idempotency: cùng một event chỉ nên tạo một công việc logic

Webhook delivery có thể được retry nếu receiver timeout hoặc Broker không nhận được acknowledgement. Vì vậy, receiver nên xử lý duplicate một cách an toàn.

Một khóa idempotency có thể dựa trên:

```text
event type
+ Pact/contract reference or content digest
+ consumer application version
+ provider participant
+ provider build version (when pinned)
```

Ví dụ:

```text
contract-requiring-verification
| checkout-service
| c101
| catalog-api
| pact-digest-7f3a
| provider-build-p205
```

Đây là ví dụ về khóa nghiệp vụ, không phải field/key mặc định do Pact Broker phát ra. Có thể dùng delivery ID nếu Broker cung cấp và đảm bảo duy nhất; nếu không, cần tạo khóa từ dữ liệu ổn định của event.

### 6.1. Phân biệt duplicate delivery và verification mới

- **Duplicate delivery:** cùng event được gửi lại do timeout/retry; không cần tạo job logic thứ hai nếu job đầu đã được nhận.
- **Pact version mới, nội dung giống nhau:** có thể vẫn là một application version cần được đánh giá theo release policy; không được tự động bỏ qua chỉ vì digest giống.
- **Pact content mới:** cần verification theo policy.
- **Provider build mới:** có thể cần chạy lại verification trên provider version mới, dù Pact content không đổi.
- **Manual rerun:** có thể cố ý tạo job mới để điều tra, nhưng phải ghi lý do và correlation ID riêng.

Đừng dùng duy nhất Pact digest làm idempotency key nếu mục tiêu là kiểm tra từng provider application version. Ngược lại, đừng dùng delivery ID đơn lẻ nếu cùng một event được phát lại dưới một delivery mới mà vẫn là cùng công việc logic.

### 6.2. Lưu trạng thái idempotency bền vững

Receiver có thể lưu event/job state trong database hoặc queue có deduplication. Ví dụ trạng thái:

```text
RECEIVED -> VALIDATED -> QUEUED -> RUNNING
         -> SUCCEEDED
         -> FAILED
         -> RETRYABLE
         -> DEAD_LETTER
```

Không lưu idempotency key chỉ trong memory của một pod nếu receiver chạy nhiều replicas hoặc có thể restart. Hai replicas có thể nhận cùng event đồng thời và cùng enqueue job. Dùng unique constraint/atomic insert hoặc queue semantics để chỉ một request thắng quyền dispatch.

## 7. Correlation ID giúp truy vết mà không kích hoạt lại

Mỗi event nguồn nên có một correlation identifier. Receiver chuyển ID này sang CI job, logs và kết quả audit:

```text
sourceEventId: evt-abc
correlationId: pact-catalog-checkout-c101
ciRunId: build-9821
providerVersion: p205
pactReference: trusted-reference
result: PASS
```

Correlation ID dùng để nối các bước:

- Event nào từ Broker tạo job?
- Job nào chạy Pact nào?
- Provider build/version nào được kiểm tra?
- Verification result nào được publish?
- Nếu job retry, đó là retry của run nào?

Correlation ID **không phải trigger** và không nên được phát ngược lại Broker thành metadata làm tạo event mới. Nó là dữ liệu truy vết, không phải tín hiệu để chạy build.

### 7.1. Không dùng CI run number làm application version

CI run ID có thể dùng làm job identifier, nhưng provider application version nên là immutable build identity phù hợp với release policy (ví dụ Git SHA hoặc artifact digest). Hai lần retry của cùng build không nên vô tình trở thành hai application versions khác nhau nếu artifact không đổi.

## 8. Xử lý retry, timeout và queue

Receiver không nên giữ HTTP connection mở cho toàn bộ thời gian provider verification. Build có thể mất vài phút hoặc lâu hơn. Một mô hình phổ biến:

1. Xác thực request.
2. Kiểm tra event và idempotency.
3. Ghi nhận/enqueue job bền vững.
4. Trả HTTP 2xx/202 theo semantics receiver.
5. Worker xử lý job bất đồng bộ.
6. Retry lỗi tạm thời theo giới hạn.
7. Đưa lỗi không thể khôi phục vào dead-letter queue.
8. Có reconciliation job để phát hiện event đã nhận nhưng chưa hoàn thành.

### 8.1. Retry chỉ cho lỗi có thể phục hồi

| Lỗi | Hành động |
|---|---|
| Broker tạm thời unavailable | Retry tải Pact với backoff |
| CI dispatcher timeout, không biết job đã tạo chưa | Tra cứu theo idempotency/correlation trước khi dispatch lại |
| Provider runner tạm thời hết capacity | Requeue có giới hạn |
| Pact reference không tồn tại/không hợp lệ | Fail event, không retry vô hạn |
| Verification mismatch | Ghi FAIL; không retry vô hạn vì đây là kết quả test |
| Credentials bị revoke/403 | Dừng và báo cấu hình/quyền |
| Broker publish result 503 | Retry publication của cùng result/version sau khi kiểm tra trạng thái |
| Build bị hủy do commit mới | Mark cancelled/superseded theo policy, không đổi version của job cũ |

Dùng exponential backoff và jitter cho lỗi hạ tầng. Đặt số lần retry tối đa, thời gian hết hạn event và dead-letter handling. **Không retry mismatch của Pact như thể đó là lỗi network.**

### 8.2. HTTP acknowledgement phải phản ánh việc nhận event

Nếu receiver trả 200 nhưng chưa lưu event và chưa enqueue, process có thể chết ngay sau đó và event bị mất. Tốt hơn là chỉ trả acknowledgement thành công sau khi đã ghi nhận bền vững hoặc enqueue thành công. Mã 202 là một lựa chọn thường dùng cho accepted asynchronous work; mã chính xác phụ thuộc contract của receiver/Broker.

## 9. Thiết kế receiver bằng Spring Boot

Một webhook receiver Spring Boot có thể có controller mỏng và service xử lý policy. Ví dụ khung:

```java
@RestController
@RequestMapping("/webhooks/pact")
class PactWebhookController {

    private final PactWebhookService service;

    PactWebhookController(PactWebhookService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<Void> receive(
            @RequestHeader("X-Webhook-Token") String token,
            @RequestBody PactWebhookEvent event) {

        service.accept(token, event);
        return ResponseEntity.accepted().build();
    }
}
```

Đây là ví dụ minh họa **header token do tổ chức quy ước**, không khẳng định Pact Broker mặc định gửi header tên này. Cấu hình header/authentication thực tế phải khớp Broker webhook template và receiver security policy.

Service xử lý:

```java
@Service
class PactWebhookService {

    private final WebhookAuthenticator authenticator;
    private final EventPolicy policy;
    private final WebhookInbox inbox;

    PactWebhookService(
            WebhookAuthenticator authenticator,
            EventPolicy policy,
            WebhookInbox inbox) {
        this.authenticator = authenticator;
        this.policy = policy;
        this.inbox = inbox;
    }

    void accept(String token, PactWebhookEvent event) {
        authenticator.verify(token);

        if (!policy.isAllowed(event)) {
            return;
        }

        // Ghi event bền vững với unique idempotency key.
        // Worker riêng sẽ dispatch CI sau khi transaction commit.
        inbox.storeIfAbsent(event);
    }
}
```

Đoạn code lược bỏ schema validation, error mapping, audit và persistence implementation. Điểm thiết kế:

- Controller không trực tiếp gọi shell command hoặc chạy Gradle.
- Authentication diễn ra trước khi tin payload.
- Policy lọc event/provider.
- Inbox lưu bền vững và chống duplicate.
- Worker dispatch CI bất đồng bộ sau khi event đã được commit.

### 9.1. Không ghép payload vào shell command

Một lỗi nguy hiểm là:

```java
String command = "trigger-build --branch " + event.branch();
Runtime.getRuntime().exec(command);
```

Branch hoặc field từ request có thể chứa ký tự gây thay đổi lệnh. Ngoài rủi ro command injection, receiver còn trao cho request quyền chọn branch/repository tùy ý.

Dùng CI API/SDK với arguments được validate và mapping cố định từ provider participant tới pipeline/project. Nếu bắt buộc gọi process, truyền arguments tách biệt, không dựng một shell string từ payload và giới hạn executable/working directory.

## 10. Xác thực và bảo vệ webhook endpoint

Webhook receiver là endpoint có thể kích hoạt chi phí CI và truy cập Broker. Cần bảo vệ nó như một API nội bộ quan trọng.

Các lớp kiểm soát:

1. **TLS:** chỉ nhận HTTPS qua endpoint tin cậy.
2. **Authentication:** secret/token, chữ ký hoặc cơ chế mà Broker hỗ trợ.
3. **Authorization:** event chỉ được phép trigger provider/project nằm trong allowlist.
4. **Payload validation:** schema, field length, enum values, version format.
5. **Replay protection:** timestamp/signature/delivery ID nếu giao thức hỗ trợ.
6. **Rate limiting:** giới hạn request và job creation.
7. **Network policy:** chỉ cho nguồn Broker hoặc gateway được phép gọi nếu có thể.
8. **Secret management:** không hardcode token trong source hoặc log.
9. **Audit:** ghi actor/source/event type và outcome mà không lưu secrets/PII.

Nếu dùng HMAC signature, phải xác minh signature trên **raw request body** theo thuật toán và header mà hệ thống gửi thực sự hỗ trợ; không tự giả định Broker có một header signature cụ thể. Nếu Broker chỉ hỗ trợ shared secret/header authentication, cấu hình receiver theo cơ chế đó và bổ sung network restrictions.

### 10.1. Pact URL và SSRF

Payload có thể chứa Pact URL hoặc contract reference. Không fetch một URL tùy ý do request gửi lên. Rủi ro gồm:

- URL trỏ tới localhost/metadata service.
- URL trỏ tới host nội bộ không thuộc Broker.
- Redirect tới địa chỉ không tin cậy.
- URL có token trong query string bị ghi vào log.

Nên resolve contract qua Broker base URL đã cấu hình, kiểm tra host allowlist và xác thực participant/version. Nếu API/tool cho phép truyền URL trực tiếp, chỉ chấp nhận URL thuộc Broker origin được cấu hình.

### 10.2. Quyền CI tối thiểu

Webhook job thường chỉ cần:

- Đọc Pact/contract từ Broker.
- Checkout/build provider repository ở commit đã xác định.
- Chạy test.
- Publish provider verification result.
- Gửi status/log về CI.

Nó không mặc nhiên cần quyền deploy production, sửa repository, quản trị Broker hoặc đọc toàn bộ secrets của tổ chức. Tách credentials theo nhiệm vụ giảm thiệt hại nếu endpoint bị lạm dụng.

## 11. Tránh loop do CI commit hoặc bot update

Một số CI provider có thể tạo commit tự động: cập nhật version, changelog, generated source, badge hoặc metadata. Commit đó lại kích hoạt push workflow.

Cách kiểm soát:

- Không commit build output nếu có thể tái tạo trong CI.
- Nếu bot phải commit, dùng author/bot identity được nhận diện rõ.
- Lọc push events do bot tạo khi pipeline đó chỉ chứa file generated/metadata.
- Không bỏ qua mọi commit của bot nếu bot cũng tạo release/version commit quan trọng.
- Chỉ chạy publication khi contract source hoặc consumer code liên quan thay đổi.
- Không để verification job tự sửa source/branch mà nó đang verify.
- Nếu cập nhật file status, tách workflow tổng hợp metadata khỏi workflow chạy contract verification.

Ví dụ policy GitHub Actions **minh họa**:

```yaml
on:
  push:
    branches:
      - main
    paths:
      - "src/**"
      - "build.gradle"
      - "gradle/**"
      - "contracts/**"
jobs:
  verify:
    if: github.actor != 'contract-bot'
```

Đây không phải policy phù hợp cho mọi repository: bỏ qua toàn bộ commit của bot có thể bỏ lọt release do bot tạo. Ưu tiên lọc theo **event, actor và paths** đúng mục tiêu. Nếu bot cập nhật version source thực sự ảnh hưởng application build, cần có workflow release riêng để verify.

### 11.1. Phân biệt bot commit với webhook event

Bot commit và Broker webhook là hai trigger channels khác nhau. Một hệ thống có thể lọc actor trên GitHub nhưng vẫn nhận event từ Pact Broker. Ngược lại, receiver có allowlist tốt không ngăn được pipeline tự chạy lại do push commit.

Hãy lập bảng trigger cho từng workflow:

| Workflow | Trigger được phép | Trigger cần bỏ qua hoặc xử lý riêng |
|---|---|---|
| Consumer Pact publish | Consumer source/test/contract changes | Provider verification result, generated metadata-only commit |
| Provider webhook verification | Pact event cần verify cho provider | Provider verification result của chính job, deployment event không liên quan |
| Provider regular verification | Provider code/PR/release/schedule | Commit bot chỉ đổi report/badge nếu không ảnh hưởng code |
| Deployment pipeline | Release approval/candidate | Verification result event hoặc deployment record do chính pipeline vừa ghi |

## 12. Event-driven job và provider regular CI phải bổ trợ nhau

Webhook không nên là cơ chế duy nhất chạy provider verification. Provider code có thể thay đổi mà không có consumer publish Pact mới. Vì vậy vẫn cần regular CI:

- Provider pull request/commit chạy verification theo selector policy.
- Consumer publish Pact mới kích hoạt targeted verification qua webhook.
- Release pipeline chạy gate cho candidate version và target environment.
- Scheduled reconciliation kiểm tra event/job bị bỏ lỡ hoặc selection metadata cần cập nhật.

| Luồng | Trigger | Tập Pact | Mục tiêu |
|---|---|---|---|
| Provider regular CI | Commit/PR/release/schedule | Consumer versions cần bảo vệ theo selectors | Chặn regression của provider build |
| Webhook targeted CI | Pact event hợp lệ | Pact được event chỉ định hoặc suite chắc chắn chứa nó | Feedback nhanh cho consumer |
| Release gate | Candidate sắp deploy | Quan hệ liên quan environment đích | Đánh giá can-i-deploy |
| Reconciliation | Lịch định kỳ | Tập selection đã định nghĩa | Bù event thất lạc và phát hiện stale state |

Không nên cho webhook job tự động gọi release pipeline chỉ vì verification PASS. Verification là một bằng chứng; release còn cần artifact approval, security checks, operational readiness và deployment policy.

## 13. Concurrency và superseded builds

Consumer có thể publish nhiều Pact versions liên tiếp trong vài phút:

```text
checkout-service@c101 -> Pact A
checkout-service@c102 -> Pact B
checkout-service@c103 -> Pact C
```

Nếu provider CI tạo ba jobs cùng lúc, chúng có thể tranh database/Testcontainers, Broker rate limits hoặc runner capacity. Có thể dùng concurrency group theo provider và pair, nhưng cần cân nhắc mục tiêu:

- Chạy tất cả versions nếu mỗi version có ý nghĩa release/audit.
- Hủy job cũ nếu policy chỉ cần feedback cho latest branch candidate và job cũ chưa bắt đầu.
- Không hủy verification đang phục vụ release gate mà chưa có bằng chứng thay thế.
- Không để job c101 bị đổi source sang provider HEAD mới rồi publish kết quả dưới provider version của c103.

Một concurrency policy khái niệm:

```yaml
providerVerification:
  maxConcurrentPerProvider: 2
  groupBy:
    - providerParticipant
    - consumerParticipant
  supersede:
    featureBranchCandidate: newest-only
    releaseCandidate: never
```

Đây là pseudo-configuration, không phải cú pháp của CI vendor. Cần ghi lại lý do job bị supersede/cancelled và không coi cancelled là PASS.

### 13.1. Pin provider build

Khi event được nhận, receiver cần quyết định provider build nào được verify:

- Provider branch HEAD tại thời điểm dispatch.
- Commit SHA được gắn với một release candidate.
- Artifact digest đã build sẵn.
- Một ephemeral provider build được tạo từ commit đã pin.

Nếu dùng branch HEAD động, hai webhook đến cách nhau có thể chạy trên hai commits khác nhau. Hãy ghi lại resolved SHA trước khi chạy và dùng cùng SHA/artifact cho toàn bộ verification job.

## 14. Không publish lại khi contract không đổi nếu không có lý do

Consumer pipeline có thể chạy trên mọi commit. Nếu mỗi commit đều publish Pact, Broker có thể nhận nhiều application versions có nội dung contract giống nhau. Đây không tự động là lỗi: application version mới có thể cần được ghi nhận để release policy. Nhưng nếu consumer build được kích hoạt chỉ bởi provider verification result, việc publish lại Pact có thể tạo thêm event không cần thiết.

Tách các trường hợp:

| Trigger consumer build | Có cần chạy consumer Pact test? | Có cần publish Pact? |
|---|---|---|
| Consumer source/contract change | Có | Thường có |
| Consumer dependency change ảnh hưởng HTTP client | Có | Theo policy; có thể Pact content không đổi nhưng version mới vẫn quan trọng |
| Provider verification result event | Có thể cần test tích hợp, nhưng tránh tự động publish nếu không có thay đổi/need | Không mặc định |
| Chỉ cập nhật README/badge | Thường không cần contract suite | Không |
| Release candidate build mới | Có, theo release policy | Thường cần version gắn với artifact candidate |

Một cơ chế kiểm tra Pact content digest có thể giảm publish lặp không cần thiết, nhưng không được thay thế application version tracking nếu tổ chức cần đánh giá version mới. Quyết định nên dựa trên **mục tiêu của build**, không chỉ tối ưu số event.

## 15. CI status và verification result là hai loại trạng thái

Một pipeline có thể xanh dù một WIP/pending Pact mismatch không chặn build. Ngược lại, job có thể fail vì Broker outage dù provider interaction đã PASS. Hãy phân biệt:

- **Test result:** Pact interaction PASS/FAIL/ERROR.
- **CI job result:** job thành công/thất bại theo policy, gồm cả hạ tầng và publication.
- **Webhook delivery result:** request được nhận hay delivery thất bại.
- **Broker publication result:** verification record đã được lưu hay chưa.
- **Deployability result:** candidate có tương thích với versions đang triển khai ở environment đích không.

Ví dụ:

```text
Webhook delivery: accepted
Provider verifier: PASS
Publish verification result: failed (Broker 503)
CI job: FAILED (publication evidence missing)
can-i-deploy: UNKNOWN / insufficient evidence
```

Đây không phải contradiction. Provider test PASS nhưng Broker chưa có result, nên release gate không nên suy ra evidence đã được lưu. Có thể retry publication của cùng result/provider version sau khi xác nhận trạng thái, không cần chạy lại toàn bộ build nếu artifact và test report còn hợp lệ theo policy.

## 16. Quan sát và cảnh báo vòng lặp

Một hệ thống webhook tốt cần metrics/logs để phát hiện bất thường:

| Metric/log | Dấu hiệu cần cảnh báo |
|---|---|
| Webhook events received per provider | Tăng đột biến so với baseline |
| Accepted vs ignored event count | Tỷ lệ ignored bất thường hoặc event lạ |
| Duplicate/idempotent hits | Tăng cao, có thể receiver/Broker retry liên tục |
| Jobs enqueued per event | Một event tạo nhiều jobs |
| Jobs per Pact reference/provider version | Cùng cặp bị chạy lặp bất thường |
| Average queue age | Queue backlog tăng |
| CI build chain depth/correlation | Một correlation tạo nhiều build nối tiếp |
| Verification result publication count | Result lặp không cần thiết |
| Self-generated event count | Provider job kích hoạt lại chính provider job |
| Dead-letter count | Event không thể xử lý tăng |

Log tối thiểu nên có event ID, correlation ID, event type, consumer/provider participant, Pact reference đã redact nếu có secret, provider SHA, CI run ID, idempotency outcome và thời gian xử lý.

Không log token, raw Authorization header hoặc toàn bộ payload nếu có dữ liệu nhạy cảm.

### 16.1. Phát hiện loop bằng correlation chain

Nếu một event nguồn có correlation ID `corr-123`, mọi job/result liên quan giữ ID đó. Hệ thống có thể đặt giới hạn số lần dispatch trong một chain hoặc cảnh báo khi:

```text
same correlationId
+ same Pact reference
+ same provider version
+ multiple active jobs
```

Một lần retry có kiểm soát là hợp lệ; hàng chục jobs cùng cặp là dấu hiệu cấu hình loop hoặc duplicate handling lỗi.

## 17. Bài thực hành: thiết kế webhook không tự kích hoạt lại

### Tình huống A — verification result tạo loop

Cấu hình hiện tại nhận mọi event từ Broker. Provider job publish verification result; Broker phát event; receiver lại tạo provider job.

**Sửa:** allowlist event cần verification; ignore verification-result event trong subscription/receiver. Bổ sung idempotency để duplicate delivery không tạo nhiều job.

### Tình huống B — consumer build chạy lại sau provider result

Consumer CI lắng nghe provider status. Mỗi lần status thay đổi, consumer build chạy và publish lại Pact dù consumer code không đổi.

**Sửa:** tách job kiểm tra provider status khỏi consumer Pact publication. Consumer có thể chạy integration/release gate, nhưng publication chỉ chạy khi consumer build/contract version cần publish theo policy.

### Tình huống C — Broker timeout khiến receiver enqueue hai jobs

Receiver đã enqueue nhưng response bị timeout trước khi Broker nhận acknowledgement. Broker gửi lại cùng event.

**Sửa:** lưu event bền vững với unique idempotency key trước khi acknowledgement. Lần gửi lại tra thấy event đã được nhận và trả accepted mà không dispatch job thứ hai.

### Tình huống D — provider webhook job chạy branch HEAD thay đổi

Event đến khi provider commit p205 đang là HEAD. Trước lúc worker lấy source, p206 được push. Job chạy p206 nhưng log gắn provider version p205.

**Sửa:** resolve và pin SHA/artifact trước khi enqueue; provider version trong verification publication phải khớp artifact thực chạy.

### Tình huống E — CI bot commit generated report

Provider job cập nhật report trong repo. Push workflow lại chạy verification, rồi report lại đổi timestamp và bot commit tiếp.

**Sửa:** giữ report như CI artifact nếu có thể; nếu phải commit, lọc actor/path phù hợp và không để report-only commit chạy contract publication. Tránh thay đổi timestamp/content vô ích.

### Tình huống F — webhook nhận Pact URL từ host lạ

Request chứa URL tới host nội bộ. Receiver fetch URL trực tiếp và truy cập tài nguyên ngoài dự kiến.

**Sửa:** xác thực request, resolve Pact từ Broker origin đã cấu hình, allowlist host/path, chặn redirect ra host không tin cậy và không ghi token vào logs.

## 18. Mẫu kiến trúc end-to-end cho Java/Spring

Một triển khai thực tế có thể gồm bốn thành phần:

1. **Pact Broker webhook:** phát event khi consumer Pact cần provider verification.
2. **Spring Boot webhook receiver:** xác thực, validate, filter và lưu event vào inbox.
3. **Queue/worker:** deduplicate, giới hạn concurrency, resolve provider build/Pact reference và gọi CI API.
4. **Provider CI:** chạy Pact JVM verifier, publish result và gửi trạng thái về receiver/audit.

```mermaid
flowchart LR
    B["Pact Broker"] -->|HTTPS event| R["Spring Boot receiver"]
    R --> A["Auth + event allowlist"]
    A --> I["Durable inbox / queue"]
    I --> W["Worker + idempotency"]
    W --> C["CI dispatcher"]
    C --> P["Provider build + Pact verifier"]
    P -->|verification result| B
    P --> O["Audit / metrics"]
    W --> O
```

Receiver không cần chạy Gradle trực tiếp trong web request. Tách queue giúp xử lý burst, retry và backpressure. CI provider vẫn là nơi build/test với toolchain chuẩn; receiver chỉ điều phối và theo dõi.

### 18.1. Một event contract nội bộ

Có thể chuẩn hóa event nội bộ sau khi adapter đọc payload Broker:

```json
{
  "source": "pact-broker",
  "sourceEventId": "evt-abc",
  "correlationId": "corr-123",
  "eventType": "CONTRACT_REQUIRES_VERIFICATION",
  "consumer": {
    "name": "checkout-service",
    "version": "c101",
    "branch": "feature/new-checkout"
  },
  "provider": {
    "name": "catalog-api"
  },
  "contract": {
    "reference": "broker-managed-reference",
    "contentDigest": "sha256:example"
  },
  "receivedAt": "2026-12-12T10:30:00Z"
}
```

Đây là **schema nội bộ do tổ chức định nghĩa**, không phải payload mặc định của Broker. Adapter chịu trách nhiệm ánh xạ field thật, validate và loại bỏ dữ liệu không cần thiết. Provider build version có thể được bổ sung khi worker resolve/pin artifact, không nên giả vờ consumer event luôn biết provider SHA.

## 19. Release gate vẫn phải kiểm tra đúng environment

Webhook verification chỉ là feedback cho một provider build. Trước khi deploy, pipeline cần hỏi Pact Broker với candidate version và target environment cụ thể:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Sau khi deploy thành công, ghi nhận version:

```bash
pact-broker record-deployment \
  --pacticipant catalog-api \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Lệnh minh họa cần CLI version hỗ trợ flags tương ứng. Không gọi `record-deployment` chỉ vì webhook verification PASS; deployment record phải phản ánh ứng dụng đã thực sự chạy ở production.

Webhook receiver không nên tự triển khai service. Tách **verification event** khỏi **release approval/deployment event** giúp tránh vòng lặp và giữ quyền deploy ở release pipeline có kiểm soát.

## 20. Checklist thiết kế webhook an toàn, không loop

- [ ] Xác định rõ event nguồn cần trigger provider verification.
- [ ] Chọn event subscription cụ thể, không nhận mọi event Broker.
- [ ] Lọc provider participant và consumer/provider pair theo allowlist.
- [ ] Ignore verification-result event do chính job tạo ra trong cùng trigger path.
- [ ] Phân biệt contract content changed với application version mới cần verify.
- [ ] Xác thực request trước khi tin payload.
- [ ] Validate Pact reference/URL và chỉ truy cập Broker origin tin cậy.
- [ ] Dùng idempotency key bền vững cho duplicate delivery.
- [ ] Correlation ID nối event, CI job và verification result.
- [ ] Acknowledge chỉ sau khi event đã được ghi/enqueue bền vững.
- [ ] Retry lỗi hạ tầng có backoff, jitter và giới hạn.
- [ ] Không retry Pact mismatch vô hạn.
- [ ] Có dead-letter queue và reconciliation cho event lỗi/bị bỏ lỡ.
- [ ] Pin provider SHA/artifact trước khi chạy verifier.
- [ ] Publish result với đúng provider application version.
- [ ] Giới hạn concurrency theo provider và tài nguyên test.
- [ ] Có policy cho superseded feature jobs nhưng không hủy release evidence quan trọng.
- [ ] Không để webhook payload chọn shell command, repository hoặc branch tùy ý.
- [ ] CI token chỉ có quyền đọc Pact và publish verification khi cần.
- [ ] Tách provider regular CI khỏi webhook-triggered feedback.
- [ ] Lọc bot/generated commits theo actor và paths có chủ đích.
- [ ] Không publish lại Pact vô điều kiện khi build chỉ được kích hoạt bởi verification result.
- [ ] Theo dõi event/job/result counts và cảnh báo build chain lặp.
- [ ] Release gate chạy can-i-deploy theo đúng environment.
- [ ] Deployment chỉ được record sau khi triển khai thành công.
- [ ] Webhook 2xx, CI job PASS, Broker result và deployability được theo dõi riêng.

## Kết luận

Webhook giúp provider nhận yêu cầu xác minh Pact ngay khi consumer công bố hợp đồng, nhưng một subscription quá rộng có thể tạo vòng lặp: build phát event, event kích hoạt build, build lại phát event. Cách kiểm soát là **chọn đúng event, lọc đúng participant, xác thực payload, chống duplicate, pin provider build, giới hạn concurrency và không để verification result tự kích hoạt lại cùng workflow**.

Với Java/Spring, một receiver Spring Boot mỏng kết hợp durable inbox/queue và provider CI giúp xử lý webhook bất đồng bộ, có retry và audit. Provider verification vẫn phải chạy trên ứng dụng thật và publish result theo version bất biến; regular provider CI tiếp tục bảo vệ các consumer versions đang hoạt động; release pipeline dùng `can-i-deploy` theo môi trường đích. Khi tách rõ event nguồn, kết quả verification và hành động deployment, nhóm có feedback nhanh mà không tạo build vô hạn hoặc dùng nhầm một job xanh làm bằng chứng phát hành.

