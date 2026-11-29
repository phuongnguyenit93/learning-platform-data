# Quản lý bí mật, chi phí và điều kiện chạy kiểm thử trong CI

Kiểm thử ứng dụng Spring AI có một khác biệt quan trọng so với kiểm thử service thông thường: một số test có thể gửi dữ liệu tới provider bên ngoài, dùng credential thật, tiêu thụ token/ảnh có tính phí và bị ảnh hưởng bởi rate limit hoặc chất lượng mạng. Nếu chạy toàn bộ test này trong mỗi pull request, CI có thể làm lộ secret, phát sinh chi phí khó dự đoán hoặc thất bại ngẫu nhiên khi provider tạm thời không khả dụng.

Một pipeline tốt phân chia rõ test không cần provider, test hợp đồng với stub, test tích hợp có kiểm soát và smoke test dùng provider thật. Credential được cấp qua secret store của CI, chỉ cho job cần thiết và không xuất hiện trong log. Live test phải có điều kiện bật rõ ràng, giới hạn số request/token và dữ liệu tổng hợp; khi được yêu cầu chạy mà thiếu credential hoặc vượt budget, job cần báo lỗi cấu hình có ý nghĩa thay vì âm thầm coi như đã kiểm thử thành công.

Bài học này tập trung vào quản lý secret, kiểm soát chi phí và điều kiện chạy kiểm thử Spring AI trong CI: từ test profile, fake provider, credential isolation, PR/fork security tới quota, rate limit, test gating, log redaction và báo cáo kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân chia unit, contract, integration và live-provider tests.
- Cấu hình test profile để unit test không gọi mạng/provider thật.
- Quản lý API key bằng secret store và biến môi trường của CI.
- Hạn chế quyền truy cập secret theo job, branch và môi trường.
- Bảo vệ credential khỏi log, artifact, exception và test report.
- Đặt điều kiện bật live test và phân biệt skipped với passed.
- Giới hạn request, token, output, concurrency, retry và chi phí trong CI.
- Dùng dữ liệu tổng hợp, project/test account riêng và provider allowlist.
- Xử lý rate limit, timeout và lỗi provider mà không làm unit suite chập chờn.
- Thiết kế pipeline CI có kết quả dễ hiểu và có thể kiểm toán.

## 1. Vì sao test Spring AI cần điều kiện riêng?

Một test gọi model thật có thể phụ thuộc vào nhiều yếu tố ngoài code của ứng dụng:

- API key, project, quota và quyền của provider.
- Model ID, deployment, region và khả năng endpoint.
- Kết nối internet, DNS, TLS, proxy và rate limit.
- Thời gian xếp hàng và xử lý của provider.
- Thay đổi model version hoặc output không tất định.
- Chi phí theo token, ảnh, request hoặc loại media.
- Chính sách retention và xử lý dữ liệu của nhà cung cấp.

Vì vậy, một test thất bại không nhất thiết có nghĩa logic ứng dụng sai. Ngược lại, một unit test chỉ mock `ChatModel` cũng không chứng minh credential, adapter hay endpoint thật đang cấu hình đúng.

### Tách loại test theo mục tiêu

| Loại test | Provider thật? | Chạy ở đâu | Mục tiêu |
|---|---|---|---|
| Unit test | Không | Mọi pull request | Kiểm tra logic, mapping, policy, validation |
| Contract/adapter test | Không, dùng stub/mock server | Pull request và main | Kiểm tra request/response mapping, headers, error handling |
| Integration test nội bộ | Không bắt buộc | Pull request hoặc main | Kiểm tra Spring context, wiring, database/vector store test |
| Live provider integration | Có | Job được bật có kiểm soát | Xác minh credential, endpoint, model và adapter thực tế |
| Scheduled smoke test | Có | Theo lịch hoặc sau deploy | Phát hiện credential hết hạn, model/deployment hoặc provider thay đổi |

Không dùng live provider test để thay thế unit test. Test logic phải nhanh, ổn định và không cần internet; live test chỉ xác minh những phần không thể mô phỏng đáng tin cậy.

## 2. Thiết kế test profile không phụ thuộc provider

Spring Boot có thể dùng profile riêng cho kiểm thử, ví dụ `test`, để cấu hình các bean giả hoặc adapter test. Unit test không nên cần API key thật để khởi động application context.

Ví dụ `application-test.yml`:

```yaml
app:
  ai:
    live-provider-tests-enabled: false
    max-test-requests: 0
    max-output-tokens: 128

spring:
  main:
    banner-mode: off
```

Các property `app.ai.*` ở đây do ứng dụng định nghĩa, không phải property mặc định của Spring AI. Test profile nên cung cấp bean test thay cho provider bean nếu test chỉ cần kiểm tra business logic.

### Dùng fake `ChatModel` hoặc mock service

Ví dụ service phụ thuộc `ChatModel`:

```java
@Service
public class AnswerService {
    private final ChatModel chatModel;

    public AnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        return chatModel.call(question);
    }
}
```

Trong unit test, mock model để kiểm tra service gọi đúng contract:

```java
@ExtendWith(MockitoExtension.class)
class AnswerServiceTest {
    @Mock
    ChatModel chatModel;

    @InjectMocks
    AnswerService answerService;

    @Test
    void returnsModelResponse() {
        when(chatModel.call("How does RAG work?"))
            .thenReturn("RAG retrieves context before generation.");

        String answer = answerService.answer("How does RAG work?");

        assertThat(answer)
            .isEqualTo("RAG retrieves context before generation.");
        verify(chatModel).call("How does RAG work?");
    }
}
```

Đoạn code minh họa phương thức `ChatModel.call(String)`; với test dùng `Prompt`/`ChatResponse`, hãy mock đúng overload hoặc bọc model sau một interface ứng dụng để test ít phụ thuộc API hơn.

### Test adapter bằng stub server

Khi cần kiểm tra HTTP request thực tế của provider adapter, dùng mock web server hoặc stub server để xác minh:

- URL/path, method và content type.
- Authentication header có được gắn hay không mà không in giá trị secret.
- Request body/options được serialize đúng.
- Response body được ánh xạ thành response Spring AI.
- HTTP 400, 401, 429, 5xx, timeout và response lỗi được xử lý.

Stub server không phát sinh chi phí model và cho phép kiểm thử các lỗi khó tái hiện từ provider thật.

## 3. Phân vùng test theo profile và tag

Có thể dùng JUnit tags hoặc Maven/Gradle test task để tách suite:

| Tag/suite | Ví dụ | Điều kiện |
|---|---|---|
| `unit` | Prompt builder, router, quota policy | Luôn chạy; không cần secret/network |
| `contract` | Serialization và error mapping | Chạy với stub server |
| `integration` | Spring wiring, persistence, vector store test | Dùng dependency cô lập hoặc container test |
| `live-ai` | Gọi `ChatModel` thật, embedding hoặc moderation thật | Chỉ chạy khi bật rõ và credential có sẵn |
| `smoke-ai` | Một request nhỏ xác minh provider sau deploy | Chạy theo lịch hoặc release gate có kiểm soát |

Ví dụ JUnit:

```java
@Tag("live-ai")
class LiveChatProviderTest {
    // Test này gọi provider thật; chỉ chạy trong job đã được cấp credential.
}
```

Ví dụ Maven có thể chọn tag theo cấu hình Surefire/Failsafe của dự án. Cú pháp cụ thể phụ thuộc build plugin và cấu trúc build hiện tại; không giả định mọi project đều dùng cùng task.

### Phân biệt skipped và passed

Nếu live test bị bỏ qua vì không có secret, báo cáo phải thể hiện `SKIPPED` hoặc `NOT_RUN`, không tính là `PASSED`. Điều này giúp reviewer hiểu pipeline đã kiểm tra logic cục bộ nhưng chưa xác minh provider thật.

Ngược lại, nếu job được cấu hình rõ là bắt buộc chạy live test mà credential bị thiếu, job nên fail fast với thông báo `missing required CI secret` thay vì tự skip. Như vậy, lỗi cấu hình môi trường không bị che giấu.

## 4. Quản lý API key bằng secret store của CI

Không lưu API key trong source code, `application.yml`, file `.env` được commit, test fixture hoặc command line. Dùng secret store của CI hoặc secret manager được CI cấp quyền truy cập.

Spring Boot thường đọc cấu hình từ environment variables. Ví dụ property minh họa cho một provider:

```yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY:}
```

Tên property/provider starter cần khớp phiên bản Spring AI và adapter đang dùng. Giá trị rỗng mặc định chỉ phù hợp khi application context có thể khởi động mà không cần live provider; không được coi đó là credential hợp lệ.

Trong CI, chỉ map secret vào environment của job/step thực sự cần gọi provider:

```yaml
env:
  SPRING_AI_OPENAI_API_KEY: ${{ secrets.SPRING_AI_OPENAI_API_KEY }}
  AI_LIVE_TESTS_ENABLED: "true"
```

Đây là cú pháp minh họa kiểu GitHub Actions. Với CI khác, dùng secret variables/secret manager tương ứng. Không ghi giá trị secret vào file cấu hình được upload làm artifact.

### Nguyên tắc cấp quyền tối thiểu

- Dùng project hoặc credential riêng cho CI thay vì key cá nhân của developer.
- Chỉ cấp quyền tới model/deployment cần test.
- Đặt quota thấp và budget riêng cho test environment.
- Dùng credential riêng cho dev, staging và production.
- Rotate key theo lịch và thu hồi key khi runner/job bị nghi lộ.
- Ưu tiên credential ngắn hạn hoặc OIDC federation nếu provider/cloud hỗ trợ.
- Không cấp secret production cho unit test hoặc pull request không đáng tin cậy.

Secret nên được inject ở runtime. Nếu CI hỗ trợ OIDC, có thể cấp token ngắn hạn từ cloud secret manager thay vì lưu một credential dài hạn trong CI. Khả năng này phụ thuộc nền tảng CI và provider.

## 5. Bảo vệ secret trong log, artifact và test report

CI log thường được nhiều người có quyền đọc hơn secret store. Một API key bị in ra log có thể tồn tại trong artifact, log retention hoặc bản sao thông báo lỗi lâu sau khi job kết thúc.

Không làm các việc sau:

- `echo`, `Write-Host` hoặc `print` giá trị secret.
- Chạy `env`, `printenv` hoặc dump toàn bộ process environment khi job có secret.
- Bật shell tracing như `set -x` quanh lệnh có credential.
- Đưa key vào command line argument có thể xuất hiện trong process list.
- Ghi HTTP Authorization header hoặc request object đầy đủ.
- Upload file config đã resolve placeholder thành artifact.
- Đưa secret vào assertion message, exception hoặc test report.

### Redaction và log an toàn

Log nên ghi metadata đủ để điều tra:

- Provider/model profile.
- Test name và correlation ID không nhạy cảm.
- HTTP status/error category.
- Thời gian, số attempt và usage nếu có.
- Kết quả `PASSED`, `FAILED`, `SKIPPED`.

Không ghi raw prompt/response nếu có thể chứa dữ liệu cá nhân hoặc nội dung bí mật. Nếu cần debug payload, dùng fixture tổng hợp, redaction theo schema và quyền truy cập hạn chế.

Masking của CI là lớp phòng vệ bổ sung; nó không thay thế việc tránh in secret. Masker có thể không nhận diện biến đổi, encoding hoặc một phần credential.

## 6. Bảo vệ pull request và fork

Pull request từ fork hoặc nguồn không đáng tin có thể sửa test/build script để đọc environment hoặc gửi secret ra ngoài. Không cấp provider key cho job chạy code không được tin cậy.

Một chính sách an toàn thường là:

- Unit/contract tests chạy trên mọi pull request mà không có provider secret.
- Live-provider tests chạy trên branch/release được bảo vệ hoặc environment cần approval.
- Pull request từ fork không nhận secret.
- Job có secret chỉ checkout/chạy code đã qua điều kiện tin cậy của repository.
- Quyền token CI và quyền đọc secret được giới hạn theo job.
- Workflow không chạy script từ artifact hoặc dependency không tin cậy với secret còn trong environment.

Trong GitHub Actions, không dùng `pull_request_target` một cách tùy tiện để chạy code từ fork trong context có quyền secret. Nếu cần workflow đặc biệt, phải kiểm soát chặt checkout ref và không thực thi nội dung PR không tin cậy với credential.

## 7. Điều kiện bật live-provider tests

Live test nên được bật bằng một cờ tường minh, ví dụ `AI_LIVE_TESTS_ENABLED=true`. Cần kiểm tra đồng thời:

1. Job thuộc branch/environment được phép.
2. Live test đã được bật rõ ràng.
3. Credential bắt buộc có mặt.
4. Provider/model profile nằm trong allowlist test.
5. Budget request/token/cost còn đủ.
6. Test dataset là dữ liệu tổng hợp hoặc đã được phê duyệt.
7. Network/region đáp ứng điều kiện của provider.

Ví dụ guard ở test:

```java
static void requireLiveTestConfiguration(
        boolean enabled,
        String apiKey,
        String modelProfile) {
    if (!enabled) {
        throw new TestAbortedException("Live AI tests are disabled");
    }
    if (apiKey == null || apiKey.isBlank()) {
        throw new IllegalStateException(
            "Live AI tests are enabled but the provider key is missing");
    }
    if (!Set.of("ci-small-chat", "ci-embedding").contains(modelProfile)) {
        throw new IllegalStateException(
            "Model profile is not allowlisted for CI live tests");
    }
}
```

`TestAbortedException` có thể được dùng để đánh dấu test aborted/skipped trong JUnit 5. Cần phân biệt trường hợp feature không bật (skip hợp lệ) với trường hợp feature đã bật nhưng thiếu secret (fail cấu hình). Trong thực tế, nên dùng configuration object và không đưa API key vào exception hoặc log.

### Không tự động chạy live test chỉ vì secret tồn tại

Việc CI có secret không có nghĩa mọi job đều được phép sử dụng nó. Cờ bật, branch protection, environment approval và allowlist provider phải cùng quyết định. Điều này giảm nguy cơ một workflow không chủ đích phát sinh request có tính phí.

## 8. Giới hạn chi phí của live tests

Live test nên có ngân sách cố định và nhỏ. Trước khi viết test, xác định số request tối đa, token tối đa, model profile và tần suất chạy.

Một bảng budget ví dụ:

| Hạng mục | Giới hạn CI minh họa |
|---|---:|
| Chat calls trong một job | Tối đa 3 |
| Output tokens mỗi call | Tối đa 128 |
| Input fixture | Một đoạn văn bản ngắn, tổng hợp |
| Embedding batch | Tối đa 5 đoạn |
| Image generation | Tắt trong PR; nếu cần thì một smoke test riêng |
| Retry | Tắt hoặc tối đa một lần với lỗi tạm thời đã chọn |
| Concurrency | 1 cho live provider suite nhỏ |
| Tổng cost cap | Giới hạn bằng budget của CI project |

Đây là giá trị minh họa, cần tính theo bảng giá và quota hiện hành. Một job có thể gọi ít request nhưng vẫn tốn nhiều tiền nếu prompt hoặc output quá dài.

### Giảm chi phí

- Dùng model nhỏ/chi phí thấp nhưng đủ capability cho smoke test.
- Đặt output token limit thấp.
- Dùng input fixture cố định, ngắn và tổng hợp.
- Không chạy lại live test trong mọi retry của pipeline.
- Không gọi image generation hoặc tool có side effect nếu test không cần.
- Tắt concurrency cao để tránh burst và rate limit.
- Chạy live test theo lịch, release hoặc manual dispatch thay vì mỗi commit.
- Cache dependency/build artifact, không cache response provider theo cách làm test bỏ qua xác minh endpoint.

### Hard cap và đối soát

Giới hạn trong test code không thay thế quota phía provider. Dùng project/test account có hard quota hoặc billing budget riêng nếu provider hỗ trợ. Theo dõi usage sau job và đặt cảnh báo ở mức tài khoản. Nếu provider không cung cấp hard spend cap, dùng hạn mức request/token trong CI và kiểm tra hóa đơn/usage định kỳ.

## 9. Rate limit, retry và parallel test execution

Nhiều test chạy song song có thể cùng dùng một API key và vượt RPM/TPM dù mỗi test riêng lẻ rất nhỏ.

Để tránh:

- Giới hạn concurrency của live test suite.
- Không bật parallel execution cho provider tests nếu quota thấp.
- Dùng một job/queue điều phối các test cần cùng provider quota.
- Tách credential/project nếu cần cô lập quota.
- Tôn trọng `Retry-After` khi provider trả 429.
- Đặt deadline tổng và số retry thấp.
- Không retry lỗi authentication, invalid model hoặc input sai.

Retry làm tăng chi phí và số request. Unit/contract test có thể mô phỏng 429/5xx để xác minh logic mà không cần provider thật. Live test nên xác minh một đường đi thành công tối thiểu, không dùng để stress test provider.

## 10. Dùng dữ liệu test an toàn

Không đưa dữ liệu production, tài liệu khách hàng hoặc prompt chứa secret vào CI chỉ để kiểm tra model. Dùng fixture tổng hợp có cấu trúc tương tự workload.

Với RAG:

- Tạo tài liệu test giả lập và vector store cô lập.
- Không index kho tài liệu production trong CI.
- Kiểm tra tenant filter bằng dữ liệu synthetic nhiều tenant.
- Dọn dữ liệu sau test.

Với moderation:

- Dùng bộ input tổng hợp được phê duyệt.
- Không lưu raw content nhạy cảm vào report.
- Kiểm tra cấu trúc response và policy mapping bằng stub cho phần lớn trường hợp.

Với image/audio:

- Dùng media nhỏ, đã được phép và có định dạng xác định.
- Giới hạn byte size, thời lượng và số lượng.
- Tránh upload ảnh cá nhân hoặc dữ liệu khách hàng lên provider test.

## 11. Ví dụ pipeline CI nhiều tầng

Một pipeline có thể chia thành các job độc lập:

```mermaid
flowchart TD
    A[Push / Pull request] --> B[Static checks]
    B --> C[Unit tests: no secrets, no network]
    C --> D[Contract tests: stub provider]
    D --> E[Integration tests: isolated dependencies]
    E --> F{Trusted branch and live tests enabled?}
    F -->|No| G[Report live tests as skipped/not run]
    F -->|Yes| H[Acquire scoped CI secret]
    H --> I[Check model allowlist and budget]
    I --> J[Run bounded live smoke tests]
    J --> K[Record usage and redact reports]
```

Các job không cần secret nên chạy trước và không được inherit credential. Live job có thể chạy riêng sau approval hoặc theo lịch, với quyền secret tối thiểu.

### Ví dụ workflow kiểu GitHub Actions

Đây là cấu trúc minh họa; tên task, test tag và đường dẫn wrapper cần khớp build của dự án:

```yaml
name: spring-ai-tests

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  unit-and-contract:
    runs-on: ubuntu-latest
    env:
      SPRING_PROFILES_ACTIVE: test
      AI_LIVE_TESTS_ENABLED: "false"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run tests without provider credentials
        run: ./mvnw -B test

  live-provider-smoke:
    if: github.event_name != 'pull_request' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: ai-integration
    env:
      SPRING_PROFILES_ACTIVE: ci-live
      AI_LIVE_TESTS_ENABLED: "true"
      SPRING_AI_OPENAI_API_KEY: ${{ secrets.SPRING_AI_OPENAI_API_KEY }}
      AI_TEST_MAX_REQUESTS: "3"
      AI_TEST_MAX_OUTPUT_TOKENS: "128"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Verify live test configuration
        run: ./mvnw -B -DskipTests=false -Dgroups=live-ai test
```

Ví dụ trên dùng GitHub Actions syntax và Maven làm minh họa. Cấu hình thực tế cần xác minh cách Surefire/Failsafe chọn tag, tên property của provider và điều kiện branch/environment của repository. Với test bắt buộc trên branch khác, điều chỉnh gate theo branch protection và approval policy.

Không cấp secret cho job `pull_request` từ fork. Điều kiện `if` ở ví dụ chỉ là một lớp gate; repository vẫn cần kiểm tra quyền workflow, environment protection, token permissions và code được checkout. Không dùng `pull_request_target` để chạy code không tin cậy trong môi trường có secret.

## 12. Kiểm tra cấu hình live test fail-fast

Trước khi suite bắt đầu, có thể chạy một preflight nhỏ:

- Cờ live test có được bật rõ ràng không?
- API key có hiện diện không? Chỉ kiểm tra boolean/blank, không in giá trị.
- Model profile có nằm trong allowlist CI không?
- Budget request/token có hợp lệ và đủ không?
- Provider endpoint có đúng môi trường test không?
- Không có production project/credential bị chọn nhầm.

Nếu live test không được yêu cầu, suite nên được đánh dấu skip. Nếu live test được yêu cầu nhưng thiếu key, model profile hoặc budget, job cần fail fast trước khi gửi request. Không gửi request thử để “xem key có chạy không” trước khi xác nhận budget và endpoint.

### Phân biệt thiếu secret với secret sai

- **Missing**: biến môi trường không có hoặc rỗng; lỗi cấu hình CI.
- **Invalid**: provider từ chối credential; lỗi credential/permission.
- **Expired/revoked**: credential đã hết hạn hoặc bị thu hồi.
- **Insufficient quota**: credential hợp lệ nhưng project hết quota.

Không ghi credential hoặc toàn bộ response header vào log khi phân biệt các trường hợp này. Chỉ ghi error category, status code an toàn và request/correlation ID đã được provider cho phép chia sẻ.

## 13. Quản lý test profile và cấu hình Spring Boot

Có thể tách cấu hình theo profile:

- `test`: fake model, stub, không cần secret.
- `ci-live`: provider test thật, secret được inject từ CI.
- `local-live`: credential developer qua secret manager/local environment, chỉ bật thủ công.

Ví dụ cấu hình ứng dụng:

```yaml
# application-ci-live.yml
app:
  ai:
    live-provider-tests-enabled: true
    test-max-requests: 3
    test-max-output-tokens: 128
    allowed-model-profiles:
      - ci-small-chat

spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY:}
```

`app.ai.*` là property do ứng dụng tự định nghĩa. Phần provider property cần đối chiếu với starter và phiên bản Spring AI thực tế. Không đưa secret đã resolve vào `application-ci-live.yml`; file này chỉ chứa placeholder.

### Tránh profile chồng chéo ngoài ý muốn

Spring profile có thể được kích hoạt từ nhiều nguồn cấu hình. CI cần đặt profile rõ ràng và kiểm tra active profiles trong preflight. Tránh để `test` và `ci-live` cùng kích hoạt các bean provider thật và bean fake theo cách không xác định.

Có thể dùng `@Profile`, `@ConditionalOnProperty` hoặc cấu hình test bean để chọn implementation. Nếu thiếu điều kiện, application context nên fail rõ ràng thay vì âm thầm dùng provider mặc định.

## 14. Test output không tất định

Live model có thể trả nội dung khác nhau giữa các lần chạy, ngay cả khi input giống nhau. Test không nên so sánh toàn bộ câu trả lời với một chuỗi dài cố định trừ khi đang kiểm tra một contract deterministic của adapter.

Ưu tiên kiểm tra:

- Response không rỗng và có cấu trúc hợp lệ.
- JSON/structured output parse được và thỏa invariant.
- Kết quả có các trường bắt buộc.
- Moderation output có schema và category hợp lệ.
- Streaming phát ít nhất một chunk và kết thúc đúng trạng thái.
- Embedding có số chiều phù hợp với model profile.
- Image output có media type/kích thước hợp lệ.

Với semantic quality, dùng rubric, tập đánh giá và tolerance; không dùng một câu chữ duy nhất làm oracle. Ghi model/profile/version và options để có thể giải thích khi output thay đổi.

## 15. Quản lý test parallelism và CI cache

Unit test có thể chạy song song nếu không chia sẻ mutable state. Live test nên có concurrency thấp hoặc chạy tuần tự để kiểm soát provider quota và cost.

Không cache:

- API key hoặc file cấu hình đã resolve secret.
- Response chứa dữ liệu nhạy cảm.
- Artifact có prompt/response production.
- Trạng thái quota hoặc token budget giữa các job theo cách làm sai accounting.

Có thể cache Maven/Gradle dependencies và build outputs theo cơ chế CI an toàn. Cache dependency không được làm bỏ qua test cần chạy; cache test result chỉ nên dùng khi hệ thống build có invalidation chính xác và job live vẫn được thực thi theo gate riêng.

## 16. Báo cáo test và audit

Một báo cáo CI tốt nên phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| `PASSED` | Test đã chạy và assertions thành công |
| `FAILED` | Test đã chạy nhưng có lỗi/assertion fail |
| `SKIPPED` | Test không chạy vì điều kiện không bật hoặc không áp dụng |
| `NOT_RUN` | Suite chưa được gọi trong pipeline |
| `BLOCKED` | Suite được yêu cầu nhưng thiếu prerequisite như secret/budget/approval |

Với live test, lưu metadata đủ để audit:

- Commit SHA và CI run ID.
- Provider/model profile và test suite version.
- Thời gian chạy và outcome.
- Số request/attempt và usage nếu provider trả.
- Budget cap đã áp dụng.
- Lý do skip/block/fail.

Không lưu secret, raw Authorization header hoặc dữ liệu nhạy cảm vào report. Nếu lưu prompt/response mẫu, dùng fixture tổng hợp và retention ngắn.

## 17. Kiểm thử chi phí và giới hạn trong CI

Tạo test cho chính các guardrails:

- Cờ live test tắt thì không có provider request.
- Thiếu secret khi live test bật thì fail trước khi gọi provider.
- Model ngoài allowlist bị từ chối.
- Request count/token/output vượt cap bị từ chối.
- Retry không làm vượt max attempts.
- Parallel live tests không vượt concurrency limit.
- Cost estimate vượt budget bị chặn.
- Actual usage được ghi nhận hoặc đánh dấu unavailable.
- Job fail vẫn tạo summary không chứa secret.

Dùng fake provider để xác nhận request count và budget logic. Chỉ một số smoke test tối thiểu cần gọi provider thật.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Commit API key vào config/test fixture | Secret bị lộ và khó thu hồi triệt để | Secret store và environment injection |
| Cấp secret cho mọi PR | Code không tin cậy có thể exfiltrate key | Tách unit job khỏi live job; bảo vệ fork PR |
| In environment để debug | Credential xuất hiện trong log | Chỉ log tên biến/trạng thái presence |
| Unit test gọi provider thật | Test chậm, tốn phí và chập chờn | Fake model hoặc stub server |
| Live test tự skip khi thiếu key nhưng báo xanh | CI không thực sự xác minh provider | Phân biệt skip hợp lệ với missing-secret failure |
| Chạy live tests song song không giới hạn | Vượt RPM/TPM và quota | Giới hạn concurrency và request count |
| Không đặt output token cap | Một test có thể sinh output dài và tốn phí | Giới hạn output và total budget |
| Dùng dữ liệu production trong CI | Rủi ro lộ dữ liệu tới provider/log | Synthetic fixtures và test tenant riêng |
| Retry nhiều tầng | Số request/chi phí nhân bội | Một retry owner, attempt cap và deadline |
| So sánh nguyên văn output model | Test flaky do non-determinism | Assert schema, invariant và rubric |
| Dùng secret production cho CI | Rủi ro lớn khi runner/job bị xâm nhập | Credential/project riêng, quyền tối thiểu |

## 19. Quy trình triển khai CI an toàn cho Spring AI

Khi đưa test Spring AI vào CI, có thể làm theo thứ tự:

1. Phân loại test thành unit, contract, integration, live provider và scheduled smoke.
2. Tạo test profile dùng fake/stub, bảo đảm unit suite không cần mạng hoặc secret.
3. Tạo test project/provider credential riêng với quota và quyền tối thiểu.
4. Đưa secret vào secret store của CI và chỉ inject vào live job được bảo vệ.
5. Chặn secret khỏi fork PR và code không tin cậy.
6. Bật live suite bằng cờ tường minh, branch/environment gate và provider allowlist.
7. Fail fast khi live test được yêu cầu nhưng thiếu secret, model profile hoặc budget.
8. Đặt request/token/output/concurrency/retry/cost caps.
9. Dùng synthetic fixtures, log redaction và report không chứa raw secret.
10. Chạy unit/contract thường xuyên; chạy live smoke theo lịch, release hoặc manual gate.
11. Ghi rõ passed/failed/skipped/blocked, usage và model profile.
12. Rotate/revoke credential và rà soát quyền/usage định kỳ.

## Kết luận

Kiểm thử Spring AI trong CI cần tách phần logic có thể kiểm tra bằng fake/stub khỏi phần thật sự cần provider. Unit và contract tests nên chạy thường xuyên mà không có secret hoặc network; live tests chỉ chạy trong job được bật rõ ràng, có credential riêng, provider allowlist và ngân sách nhỏ.

Secret phải đến từ secret store, chỉ được cấp cho job đáng tin cậy và không xuất hiện trong log/artifact. Mỗi live suite cần giới hạn request, token, output, concurrency, retry và cost; dùng dữ liệu tổng hợp; phân biệt rõ passed, skipped và blocked. Với các điều kiện này, CI có thể xác minh integration thật khi cần mà vẫn giữ pipeline ổn định, bảo vệ credential và kiểm soát chi phí.
