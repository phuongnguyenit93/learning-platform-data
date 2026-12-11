# Chuẩn bị base URL, token, header và dữ liệu theo lần chạy

Một API test chỉ có thể tái lập khi mỗi lần chạy biết rõ mình đang gọi môi trường nào, dùng danh tính nào, gửi những header nào và thao tác trên bộ dữ liệu nào. Nếu các giá trị này nằm rải rác trong test code, biến môi trường của máy cá nhân hoặc cấu hình dùng chung, kết quả dễ phụ thuộc vào thứ tự chạy và trạng thái còn sót từ lần trước.

Cách tổ chức đáng tin cậy là tạo một ngữ cảnh thực thi cho từng test run. Ngữ cảnh đó chứa base URL đã được xác minh, nguồn cấp token, header chung, định danh run/worker và quy tắc tạo dữ liệu riêng. Test lấy cấu hình từ ngữ cảnh thay vì tự đọc secret hoặc tự ghép URL. Khi test kết thúc, fixture biết dữ liệu nào thuộc run để thu thập bằng chứng và cleanup đúng phạm vi.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, chuẩn bị API và dữ liệu theo lần chạy giúp kiểm soát môi trường, quyền truy cập, khả năng truy vết và tính độc lập của test. Với API bất đồng bộ, ngữ cảnh còn cần correlation ID để nối request với event hoặc trạng thái được xử lý sau đó.

## 1. Một test run cần có ngữ cảnh thực thi riêng

Một test run là một lần thực thi có định danh, phạm vi, build, môi trường và kết quả riêng. Các test trong cùng run có thể chia sẻ API client hoặc token provider nếu chính sách cho phép, nhưng dữ liệu có thể thay đổi cần được cô lập theo test hoặc worker.

Một ngữ cảnh API nên chứa:

- **Run identity:** run ID, build ID, commit và test suite revision.
- **Environment:** tên môi trường và base URL đã được xác minh.
- **Authentication:** cách lấy token, audience/scope cần thiết, thời hạn và cơ chế refresh.
- **Headers:** Accept, Content-Type, correlation ID và các header kiểm thử được hệ thống hỗ trợ.
- **Data namespace:** prefix hoặc tenant test riêng để nhận diện dữ liệu do run tạo.
- **Timeout/retry policy:** giới hạn kết nối, phản hồi, polling và retry.
- **Diagnostics:** quy tắc ghi request/response đã làm sạch và nơi lưu artifact.
- **Cleanup ownership:** tài nguyên nào do run, worker hoặc test sở hữu.

~~~mermaid
flowchart TD
    A["CI job / local runner"] --> B["Run metadata"]
    B --> C["Resolve environment config"]
    C --> D["Validate base URL"]
    C --> E["Secret provider / token provider"]
    B --> F["Run, worker and test IDs"]
    D --> G["API execution context"]
    E --> G
    F --> G
    G --> H["Build request: URL + token + headers"]
    H --> I["API service"]
    I --> J["Response / event / async result"]
    J --> K["Evidence and test data record"]
    K --> L["Cleanup owned data"]
~~~

Ngữ cảnh được tạo một lần ở cấp run, sau đó cung cấp các factory hoặc fixture có phạm vi hẹp hơn. Điều này giúp mọi request có cùng cách xác định môi trường và nhận diện run, trong khi mỗi test vẫn có dữ liệu độc lập.

## 2. Phân biệt base URL, endpoint path và resource identifier

Base URL xác định gốc API của một môi trường. Endpoint path xác định tài nguyên hoặc hành động. Resource identifier là ID của đối tượng cụ thể được tạo hoặc truy vấn.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Base URL | https://staging-api.example.test/ | Máy chủ và gốc API |
| API path | v1/orders | Endpoint collection |
| Resource ID | ord-test-8241 | Một đơn hàng cụ thể |
| Query parameter | status=pending | Điều kiện truy vấn |
| Correlation ID | run-241-test-14 | Liên kết các bước xử lý |

Không nhúng cả base URL và endpoint vào nhiều test case. Hãy cấu hình base URL một lần và để client ghép với path tương đối. Khi API version hoặc gateway prefix thay đổi, nhóm chỉ cần cập nhật cấu hình trung tâm.

Resource ID do server trả về cần được lưu ngay sau khi tạo thành công. Không suy đoán ID từ thứ tự bản ghi hoặc dùng ID của lần chạy trước.

## 3. Chọn base URL theo môi trường

Base URL thường được lấy từ cấu hình CI, environment variable hoặc property của test runner. Mỗi môi trường cần một giá trị tường minh, chẳng hạn local, integration, staging hoặc sandbox.

| Environment | Base URL mẫu | Mục đích |
|---|---|---|
| local | http://127.0.0.1:8080/ | API chạy trên máy hoặc container local |
| integration | https://integration-api.example.test/ | Kiểm tra tích hợp |
| staging | https://staging-api.example.test/ | Kiểm thử gần với cấu hình phát hành |
| sandbox | https://sandbox-api.example.test/ | Kết nối dịch vụ giả lập hoặc đối tác sandbox |

Tên miền chỉ là ví dụ. Không để test tự chọn production endpoint làm giá trị mặc định. Nếu test suite không được phép gọi production, cần allowlist hostname và từ chối URL ngoài danh sách.

Cấu hình nên tách môi trường khỏi code:

~~~yaml
test:
  environment: staging
  api:
    base-url: https://staging-api.example.test/
    connect-timeout-ms: 3000
    request-timeout-ms: 10000
    async-timeout-ms: 30000
~~~

File cấu hình không chứa token hoặc password. Secret được cấp qua secret manager hoặc cơ chế injection của CI có kiểm soát quyền.

## 4. Xác thực và chuẩn hóa base URL trước khi chạy

Không nên bắt đầu test khi base URL rỗng, sai scheme hoặc trỏ tới host ngoài môi trường được phép. Hãy kiểm tra cấu hình trong bước preflight.

Các điều kiện cần kiểm tra:

1. URL phải có scheme và host.
2. Dùng HTTPS cho môi trường từ xa theo chính sách tổ chức.
3. Cho phép HTTP chỉ với local loopback hoặc môi trường test cô lập được phê duyệt.
4. Host phải nằm trong allowlist của run.
5. Không chứa username/password trong URL.
6. Không chứa query hoặc fragment nếu chúng không thuộc hợp đồng cấu hình.
7. Chuẩn hóa dấu slash cuối để ghép path nhất quán.
8. Ghi base URL đã làm sạch vào metadata của run.

Ví dụ Java:

~~~java
import java.net.URI;
import java.util.Set;

public final class ApiEndpoint {
    private final URI baseUri;

    public ApiEndpoint(String configuredUrl, Set<String> allowedHosts) {
        URI parsed = URI.create(configuredUrl.trim());

        if (!parsed.isAbsolute() || parsed.getHost() == null) {
            throw new IllegalArgumentException("API base URL must be absolute");
        }
        if (parsed.getUserInfo() != null || parsed.getQuery() != null
                || parsed.getFragment() != null) {
            throw new IllegalArgumentException("API base URL contains unsupported parts");
        }

        boolean localHttp = "http".equalsIgnoreCase(parsed.getScheme())
                && ("localhost".equalsIgnoreCase(parsed.getHost())
                || "127.0.0.1".equals(parsed.getHost()));
        boolean remoteHttps = "https".equalsIgnoreCase(parsed.getScheme());

        if (!localHttp && !remoteHttps) {
            throw new IllegalArgumentException("API base URL must use approved HTTPS");
        }
        if (!allowedHosts.contains(parsed.getHost())) {
            throw new IllegalArgumentException("API host is not allowlisted");
        }

        String normalized = configuredUrl.trim().endsWith("/")
                ? configuredUrl.trim()
                : configuredUrl.trim() + "/";
        this.baseUri = URI.create(normalized);
    }

    public URI resolve(String relativePath) {
        if (relativePath.startsWith("/")) {
            throw new IllegalArgumentException("Use a relative API path");
        }
        return baseUri.resolve(relativePath);
    }
}
~~~

Allowlist phải được cấu hình theo môi trường, không lấy từ input không tin cậy. Ví dụ trên minh họa kiểm tra cơ bản; dự án có thể cần kiểm tra port, path prefix, DNS resolution và quy tắc egress của runner.

Khi base URL có path prefix như /gateway/, việc ghép path cần được kiểm tra để không vô tình bỏ prefix. Dùng path tương đối và quy ước dấu slash rõ ràng; không tự nối chuỗi URL ở từng test.

## 5. Quy định nguồn cấu hình và thứ tự ưu tiên

Một tham số có thể xuất hiện trong nhiều nguồn: file cấu hình, environment variable, JVM system property, Gradle/Maven property hoặc tham số CI. Nếu không có quy tắc ưu tiên, cùng một lệnh có thể chạy khác nhau trên local và CI.

Một thứ tự phổ biến:

1. Giá trị được cấp trực tiếp cho test run bởi CI hoặc runner.
2. Environment variable được quản lý theo môi trường.
3. File cấu hình mặc định không chứa secret.
4. Default an toàn dành riêng cho local.

Không nên âm thầm fallback sang local khi thiếu cấu hình staging. Nếu người vận hành yêu cầu staging nhưng base URL không được cấp, preflight cần fail sớm với thông báo nêu tên biến bị thiếu, không in giá trị secret.

Ghi lại nguồn cấu hình trong metadata, ví dụ base_url_source=CI_API_BASE_URL, thay vì chỉ lưu giá trị. Nhờ vậy, khi local và CI khác nhau, nhóm có thể xác định tham số được lấy từ đâu.

Không log toàn bộ environment hoặc system properties để điều tra. Chỉ log allowlist các tên cấu hình không nhạy cảm và trạng thái có/không có của secret.

## 6. Tạo API client dùng chung cho một run

API client nên đóng gói base URL, timeout, header chung, token provider và cơ chế diagnostics. Test không cần tự tạo HTTP client mới cho từng request nếu việc đó làm mất connection pooling hoặc tạo cấu hình không nhất quán.

Một cấu trúc đơn giản:

~~~java
public final class ApiRunContext {
    private final ApiEndpoint endpoint;
    private final TokenProvider tokenProvider;
    private final String runId;
    private final String workerId;

    public ApiRunContext(
            ApiEndpoint endpoint,
            TokenProvider tokenProvider,
            String runId,
            String workerId) {
        this.endpoint = endpoint;
        this.tokenProvider = tokenProvider;
        this.runId = runId;
        this.workerId = workerId;
    }

    public ApiEndpoint endpoint() {
        return endpoint;
    }

    public String accessToken() {
        return tokenProvider.currentToken();
    }

    public String runId() {
        return runId;
    }

    public String workerId() {
        return workerId;
    }
}
~~~

TokenProvider là interface do dự án định nghĩa để lấy hoặc refresh token. Không lưu token trực tiếp vào run metadata. Với test chạy song song, API client có thể được chia sẻ nếu implementation thread-safe; token cache và mutable header phải có thiết kế đồng bộ.

Không sửa default header trên một client dùng chung cho từng test nếu thư viện HTTP giữ trạng thái mutable. Tạo request builder riêng cho từng request để correlation ID, tenant hoặc idempotency key không rò sang request khác.

## 7. Lấy token từ nguồn được quản lý

Token xác thực nên được cấp qua identity provider hoặc secret provider được tổ chức phê duyệt. Không hardcode token trong source code, test data, YAML hoặc command line.

Các cách cấp credential có thể gồm:

- CI secret injection với quyền giới hạn cho job.
- Workload identity hoặc service account khi runner hỗ trợ.
- OAuth 2.0 client credentials cho service-to-service nếu API dùng flow này.
- Token ngắn hạn do test environment cấp.
- Account test riêng theo vai trò và tenant.

Token cần phù hợp với audience, scope, tenant và môi trường. Token staging không nên được dùng cho sandbox hoặc production. Nếu test cần nhiều role, hãy cấp danh tính riêng cho từng role thay vì thay đổi quyền của một account dùng chung trong lúc chạy.

Một interface minh họa:

~~~java
public interface TokenProvider {
    String currentToken();
    void refresh();
}
~~~

Triển khai thực tế cần xử lý thời hạn token, lỗi cấp token, timeout và đồng bộ khi nhiều worker cùng yêu cầu refresh. Nếu token sắp hết hạn, provider có thể refresh trước khi gửi request. Nếu nhận 401, chỉ refresh và thử lại một lần khi lỗi được xác định là token hết hạn và request có thể gửi lại an toàn.

Không refresh vô hạn khi API trả 401 hoặc 403. 403 thường biểu thị quyền không đủ; lấy token mới cùng scope cũ không tự giải quyết được quyền bị thiếu.

## 8. Phân biệt token, API key và session cookie

Các cơ chế xác thực không thay thế cho nhau:

| Cơ chế | Cách gửi thường gặp | Lưu ý kiểm thử |
|---|---|---|
| Bearer access token | Authorization: Bearer token | Kiểm tra scope, audience, expiry |
| API key | Header hoặc query theo hợp đồng API | Không đưa key vào URL nếu có thể tránh |
| Basic authentication | Authorization: Basic credentials | Chỉ dùng qua TLS và credential test riêng |
| Session cookie | Cookie header | Quản lý session và CSRF theo ứng dụng |
| Mutual TLS | Client certificate | Runner cần certificate/key được cấp an toàn |

Test cần dùng đúng cơ chế mà API quy định. Không gửi đồng thời nhiều credential “để thử cho chắc”, vì server có thể chọn sai principal hoặc che khuất lỗi cấu hình.

API key trong query string dễ xuất hiện trong access log, proxy log và browser history. Ưu tiên header theo hợp đồng API. Nếu API bắt buộc dùng query key, phải có biện pháp redact tại mọi tầng log.

## 9. Quản lý vòng đời token và refresh

Token có thể hết hạn giữa một test run dài. Token provider cần lưu expiry metadata, refresh có kiểm soát và không làm lộ giá trị token.

Các nguyên tắc:

- Lấy token ngay trước khi bắt đầu request hoặc theo cache có expiry.
- Chỉ cache trong phạm vi run/identity phù hợp.
- Không chia sẻ token giữa các role hoặc tenant khác nhau.
- Dùng clock skew buffer nhỏ khi xác định token sắp hết hạn.
- Đồng bộ refresh để nhiều thread không cùng gọi token endpoint không cần thiết.
- Không retry liên tục khi token endpoint lỗi.
- Ghi token issuer, scope, expiry time và principal alias nếu được phép; tuyệt đối không ghi token value.

Nếu nhiều worker dùng chung một token, cần biết giới hạn concurrency và rate limit của identity provider. Với test kiểm tra session isolation hoặc logout, cấp token riêng cho từng test/identity.

Khi token bị revoke hoặc refresh thất bại, test phụ thuộc token cần chuyển sang trạng thái lỗi setup/authentication rõ ràng. Không phân loại nhầm thành assertion failure của endpoint nghiệp vụ.

## 10. Header chung và header theo request

Header có thể chia thành hai nhóm:

- **Header chung:** được áp dụng cho hầu hết request trong một run, ví dụ Accept, User-Agent hoặc run ID nếu API gateway hỗ trợ.
- **Header theo request:** thay đổi theo từng test hoặc thao tác, ví dụ Content-Type, correlation ID, idempotency key, tenant hoặc locale.

Một request JSON điển hình có thể dùng:

~~~http
Accept: application/json
Content-Type: application/json
Authorization: Bearer <access-token>
X-Test-Run-Id: RUN-241
X-Test-Worker-Id: worker-2
X-Correlation-Id: RUN-241-TC-ORDER-014-A02
~~~

Các header X-Test-Run-Id, X-Test-Worker-Id và X-Correlation-Id là ví dụ custom. Chỉ gửi chúng nếu API gateway hoặc ứng dụng hỗ trợ và có quy ước rõ. Không tự thêm header tùy ý vào API bên thứ ba nếu hợp đồng không cho phép.

Accept mô tả định dạng response client mong muốn. Content-Type mô tả định dạng request body. Không cần gửi Content-Type cho request không có body nếu API/client không yêu cầu.

## 11. Correlation ID, trace ID và idempotency key

Các ID này phục vụ mục đích khác nhau:

| ID | Mục đích | Vòng đời |
|---|---|---|
| Run ID | Nhận diện cả test run | Dùng xuyên suốt run |
| Test/Execution ID | Nhận diện test case hoặc lần thực thi | Riêng từng execution |
| Worker ID | Nhận diện worker chạy song song | Trong phạm vi run |
| Correlation ID | Nối request với log/event liên quan | Theo một luồng nghiệp vụ |
| Trace ID | Liên kết span qua các service nếu tracing được bật | Theo trace |
| Idempotency key | Nhận diện một thao tác ghi để server chống tạo lặp | Theo một ý định nghiệp vụ và retry của nó |

Correlation ID không tự tạo tính idempotent. Idempotency key cũng không thay thế run ID. Dùng ID đúng mục đích để log có thể truy vết và thao tác ghi có thể retry an toàn khi API hỗ trợ.

Với request tạo đơn, idempotency key nên được giữ nguyên khi retry cùng một ý định tạo đơn. Nếu tạo một đơn mới độc lập, cần key mới. Không tạo key mới mỗi lần retry cùng request vì điều đó có thể khiến server tạo nhiều đơn.

Nếu hệ thống hỗ trợ W3C Trace Context, dùng traceparent theo định dạng chuẩn và để tracing library quản lý trace/span ID. Không tự chế giá trị traceparent không hợp lệ.

## 12. Header theo tenant, role và locale

Một số API yêu cầu header tenant, account context hoặc locale. Những giá trị này ảnh hưởng trực tiếp đến dữ liệu trả về và quyền truy cập.

Trước khi gửi:

- Xác minh tenant thuộc môi trường test.
- Đảm bảo token được cấp cho tenant hoặc audience tương ứng.
- Dùng account alias thay vì ghi credential vào test record.
- Không để tenant header mutable trên client dùng chung giữa các test.
- Kiểm tra locale/timezone nếu assertion phụ thuộc định dạng ngày, tiền tệ hoặc thông báo.
- Ghi lại các header không nhạy cảm đã dùng trong execution metadata.

Không cho test tự đặt tenant ID tùy ý nếu API không cho phép. Header do client gửi không thay thế kiểm tra quyền ở server. Test negative authorization cần xác minh server từ chối tenant/role không hợp lệ.

## 13. Dữ liệu test cần được tạo theo từng run

Dữ liệu test phải có thể nhận diện và quản lý theo vòng đời. Một quy ước phổ biến là kết hợp run ID, worker ID, test ID và attempt để tạo namespace.

Ví dụ:

~~~text
run_id       = RUN-241
worker_id    = worker-2
test_id      = TC-ORDER-014
attempt      = 02
external_ref = qa-RUN-241-worker-2-TC-ORDER-014-A02
~~~

Khi tạo record, lưu response ID và external reference vào execution record. Cleanup có thể tìm đúng dữ liệu của test thông qua ID hoặc namespace.

Không dùng email, số điện thoại hoặc tên người dùng thật làm dữ liệu test nếu không cần thiết. Dùng dữ liệu synthetic và giá trị được tạo theo quy tắc hợp lệ của domain. Nếu dữ liệu phải có dạng email, dùng domain dành cho test theo chính sách của tổ chức.

Với dữ liệu có quan hệ, tạo theo dependency graph: customer trước order, order trước payment, rồi mới kiểm tra event hoặc notification. Ghi rõ ID cha/con để cleanup theo thứ tự ngược và điều tra khi setup thất bại giữa chừng.

## 14. Chọn dữ liệu xác định được và tái lập

Dữ liệu ngẫu nhiên giúp tránh collision nhưng có thể làm khó tái lập. Dữ liệu cố định dễ so sánh nhưng có thể xung đột khi nhiều worker chạy song song.

Có thể kết hợp:

- Dùng seed ổn định từ run ID và test ID để tạo dữ liệu có thể tái dựng.
- Thêm worker ID và attempt khi cần tránh xung đột.
- Ghi seed vào execution metadata.
- Lưu ID do server trả về thay vì chỉ lưu input.
- Với retry cùng một execution, quyết định rõ có reuse record hay tạo record mới.
- Xóa dữ liệu cũ theo namespace trước khi tái sử dụng seed nếu điều đó an toàn và được phép.

Không dùng timestamp đơn lẻ làm định danh duy nhất; hai worker có thể tạo giá trị trùng trong cùng độ phân giải thời gian. UUID hoặc ID do hệ thống cấp thường phù hợp hơn.

## 15. Chuẩn bị dữ liệu qua API setup

Nếu test cần tạo dữ liệu bằng API, hãy dùng helper hoặc fixture có trách nhiệm rõ ràng:

1. Xác nhận base URL và token.
2. Tạo dữ liệu cha cần thiết.
3. Lưu ID trả về ngay sau khi tạo.
4. Tạo dữ liệu con với external reference riêng.
5. Xác minh dữ liệu đã sẵn sàng cho bước test.
6. Trả về object chứa ID và metadata cần thiết.
7. Đăng ký cleanup cho từng tài nguyên sau khi tạo thành công.

Ví dụ Java giả định một API client của dự án:

~~~java
public final class OrderTestData implements AutoCloseable {
    private final ApiClient api;
    private final String customerId;
    private final String orderId;

    private OrderTestData(ApiClient api, String customerId, String orderId) {
        this.api = api;
        this.customerId = customerId;
        this.orderId = orderId;
    }

    public static OrderTestData create(ApiClient api, String externalRef) {
        String customerId = api.createCustomer(externalRef + "-customer");
        try {
            String orderId = api.createOrder(customerId, externalRef + "-order");
            return new OrderTestData(api, customerId, orderId);
        } catch (RuntimeException setupFailure) {
            try {
                api.deleteCustomer(customerId);
            } catch (RuntimeException cleanupFailure) {
                setupFailure.addSuppressed(cleanupFailure);
            }
            throw setupFailure;
        }
    }

    public String orderId() {
        return orderId;
    }

    @Override
    public void close() {
        RuntimeException firstFailure = null;
        try {
            api.deleteOrder(orderId);
        } catch (RuntimeException cleanupFailure) {
            firstFailure = cleanupFailure;
        }

        try {
            api.deleteCustomer(customerId);
        } catch (RuntimeException cleanupFailure) {
            if (firstFailure == null) {
                firstFailure = cleanupFailure;
            } else {
                firstFailure.addSuppressed(cleanupFailure);
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
~~~

Đây là ví dụ minh họa. Phương thức close cố gắng xóa customer kể cả khi xóa order thất bại và gắn lỗi cleanup thứ hai vào lỗi đầu tiên. Fixture gọi close trong teardown; nếu test đã có lỗi gốc, framework cần giữ lỗi test làm primary và ghi cleanup failure như lỗi phụ. Nếu API xóa có eventual consistency, cần chờ trạng thái xóa hoàn tất trong giới hạn thời gian.

## 16. Fixture và phạm vi dữ liệu

Chọn scope của API client, token và dữ liệu theo khả năng chia sẻ an toàn:

| Thành phần | Scope thường phù hợp | Lý do |
|---|---|---|
| Base URL/config bất biến | Run | Dùng chung trong một môi trường |
| HTTP connection pool | Run hoặc worker nếu thread-safe | Tái sử dụng kết nối |
| Token provider | Run theo identity/role | Quản lý expiry và refresh |
| Token của từng user | Test hoặc worker theo account | Tránh chia sẻ session sai danh tính |
| Header correlation ID | Request | Không để ID của test khác rò sang |
| Dataset mutable | Test hoặc worker namespace | Tránh tranh chấp ghi |
| Dữ liệu chỉ đọc được seed chung | Run | Có thể dùng chung nếu không bị sửa |
| Async subscription/consumer | Test hoặc worker | Tránh nhận nhầm event |

Một fixture run-scoped có thể cung cấp API client; fixture function-scoped tạo data record và cleanup. Nếu test thay đổi tenant, locale hoặc token, tạo request context riêng thay vì thay đổi default header toàn cục.

## 17. Xử lý API bất đồng bộ bằng correlation ID

Một API bất đồng bộ có thể trả về HTTP 202 Accepted cùng operation ID hoặc resource ID. Điều đó chỉ xác nhận request được tiếp nhận, không có nghĩa nghiệp vụ đã hoàn tất.

Luồng điển hình:

1. Client gửi command với correlation ID.
2. API xác thực và chấp nhận command.
3. Service đưa message vào queue hoặc tạo operation.
4. Worker xử lý bất đồng bộ.
5. Trạng thái operation chuyển từ pending sang succeeded hoặc failed.
6. Test truy vấn trạng thái hoặc chờ event tương ứng.

~~~mermaid
sequenceDiagram
    participant T as API Test
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Data Store
    T->>A: POST command + correlation ID
    A-->>T: 202 Accepted + operation ID
    A->>Q: Publish command
    Q->>W: Deliver message
    W->>D: Process and persist result
    T->>A: GET operation status
    A-->>T: pending / succeeded / failed
    T->>T: Assert terminal state
~~~

Test cần lưu operation ID và correlation ID ngay khi nhận response. Khi timeout, dùng các ID này để truy vấn trạng thái và tìm log. Không gửi lại command chỉ vì chưa thấy kết quả; trước tiên kiểm tra request ban đầu đã được chấp nhận hay chưa.

## 18. Polling trạng thái với timeout hữu hạn

Không nên dùng sleep cố định rồi giả định event đã được xử lý. Thời gian xử lý có thể thay đổi theo tải. Dùng polling có giới hạn thời gian, khoảng chờ tăng dần và điều kiện kết thúc rõ ràng.

Ví dụ Java:

~~~java
import java.time.Duration;
import java.time.Instant;

public final class Await {
    public static OperationStatus untilTerminal(
            OperationClient client,
            String operationId,
            Duration timeout) throws InterruptedException {

        Instant deadline = Instant.now().plus(timeout);
        long delayMs = 200;

        while (true) {
            long remainingMs = Duration.between(Instant.now(), deadline).toMillis();
            if (remainingMs <= 0) {
                break;
            }

            OperationStatus status = client.getStatus(
                operationId, Duration.ofMillis(remainingMs)
            );

            if (status.isTerminal()) {
                return status;
            }

            long waitMs = Math.min(
                delayMs,
                Math.max(1, Duration.between(Instant.now(), deadline).toMillis())
            );
            Thread.sleep(waitMs);
            delayMs = Math.min(delayMs * 2, 2000);
        }

        throw new AssertionError(
            "Operation did not reach terminal state: " + operationId
        );
    }
}
~~~

Trong ví dụ, OperationClient cung cấp overload getStatus nhận request timeout; HTTP client phải thực thi timeout đó để một request đơn lẻ không vượt deadline tổng. Trong code production test, cần xử lý response 429/5xx theo chính sách, thêm jitter nếu nhiều worker polling cùng lúc và lưu lần poll cuối cùng để điều tra. Timeout nên được cấu hình theo SLA hoặc đặc tính của môi trường test; không tăng vô hạn chỉ để làm test xanh.

Nếu API trả Retry-After, tôn trọng header đó trong giới hạn timeout tổng. Polling endpoint nên là thao tác đọc an toàn, không tạo thêm command.

## 19. Chờ event thay vì polling khi phù hợp

Một số hệ thống cho phép test subscribe vào event stream, webhook capture hoặc message broker. Khi đó test có thể chờ event mang correlation ID tương ứng.

Các điều kiện cần đảm bảo:

- Subscription được thiết lập trước khi gửi command nếu event có thể phát nhanh.
- Consumer chỉ nhận event thuộc run/test namespace.
- Correlation ID được giữ xuyên suốt các service.
- Consumer có timeout và đóng subscription trong teardown.
- Event được lưu làm artifact nếu test thất bại.
- Test xử lý event trùng hoặc event đến sai thứ tự theo hợp đồng hệ thống.

Không giả định một event được giao đúng một lần. Nhiều broker cung cấp semantics at-least-once; consumer/test có thể nhận duplicate. Assertion nên dựa trên event ID hoặc business key và quy tắc deduplication của hệ thống.

Nếu subscription không nhận event, cần phân biệt event không được phát, event phát nhưng consumer không nhận, filter sai correlation ID hoặc consumer kết nối sau thời điểm event đã đến.

## 20. Retry, timeout và idempotency cho API request

Retry cần dựa trên loại request và trạng thái server:

| Tình huống | Hướng xử lý |
|---|---|
| GET bị lỗi mạng tạm thời | Có thể retry có giới hạn với backoff |
| POST tạo tài nguyên timeout, chưa rõ server đã xử lý | Tra cứu theo idempotency key hoặc external reference trước |
| POST có idempotency key được server hỗ trợ | Có thể retry cùng key theo hợp đồng API |
| PUT/DELETE idempotent theo hợp đồng | Có thể retry có giới hạn, vẫn cần xác minh trạng thái |
| HTTP 401 | Kiểm tra expiry, audience và refresh token theo chính sách |
| HTTP 403 | Kiểm tra role/scope/tenant; không refresh vô hạn |
| HTTP 429 | Tôn trọng Retry-After và rate limit |
| HTTP 5xx | Thu thập response/log, retry có giới hạn nếu thao tác an toàn |

Đặt riêng connect timeout, request timeout và async operation timeout. Connect timeout kiểm soát thời gian thiết lập kết nối; request timeout giới hạn chờ phản hồi HTTP; async timeout giới hạn chờ nghiệp vụ hoàn tất sau khi API đã chấp nhận command.

Không retry mọi exception giống nhau. Assertion failure, validation error hoặc 4xx do dữ liệu sai thường không được giải quyết bằng retry. Mỗi retry phải ghi attempt và giữ correlation/idempotency key theo đúng semantics.

## 21. Ghi request/response để điều tra nhưng phải redact

API diagnostics cần đủ dữ kiện để tái hiện request nhưng không được làm lộ token hoặc dữ liệu nhạy cảm.

Có thể lưu:

- HTTP method và path đã làm sạch.
- Host/base URL và environment.
- Status code và duration.
- Request ID, correlation ID, operation ID.
- Header allowlist như Accept, Content-Type và test run ID.
- Body đã loại bỏ password, token, email hoặc trường nhạy cảm.
- Response body đã làm sạch khi cần.
- Retry count và timeout category.

Không log Authorization, Cookie, Set-Cookie, API key hoặc token endpoint response nguyên bản. Không bật wire logging toàn bộ trong CI nếu chưa có cơ chế masking đã được kiểm chứng.

Một bản ghi diagnostics minh họa:

~~~json
{
  "run_id": "RUN-241",
  "execution_id": "EXE-TC-ORDER-014-A02",
  "environment": "staging",
  "method": "POST",
  "path": "/v1/orders",
  "status": 202,
  "duration_ms": 184,
  "correlation_id": "RUN-241-TC-ORDER-014-A02",
  "operation_id": "OP-TEST-8841",
  "authorization": "[REDACTED]"
}
~~~

Artifact cần có quyền truy cập và retention phù hợp. Nếu cần raw packet hoặc raw body để điều tra, lưu trong khu vực hạn chế quyền và chỉ sau khi được phép.

## 22. Quản lý dữ liệu và cleanup khi test thất bại

Dữ liệu test có thể được tạo thành công dù assertion sau đó thất bại. Cleanup phải chạy trong lifecycle của fixture và lưu resource ID ngay khi nhận được.

Các nguyên tắc:

1. Chỉ xóa tài nguyên do test/run sở hữu.
2. Xóa theo ID hoặc namespace cụ thể, không xóa theo điều kiện rộng có thể khớp dữ liệu của người khác.
3. Cleanup theo thứ tự ngược với quan hệ tạo dữ liệu.
4. Cleanup idempotent và có timeout.
5. Nếu cleanup lỗi, ghi resource ID và lỗi để janitor xử lý.
6. Không xóa bằng chứng cần thiết trước khi thu thập diagnostics.
7. Không rollback hoặc reset dữ liệu dùng chung của môi trường.

Với dữ liệu có quan hệ customer → order → payment, thường cần xử lý payment/test transaction trước, sau đó order và cuối cùng customer, theo API và chính sách xóa thực tế. Nếu payment là bản ghi audit bất biến, có thể không xóa được; hãy dùng test tenant hoặc dữ liệu synthetic được hệ thống tự hết hạn.

## 23. Chạy song song và tránh collision dữ liệu

Nhiều worker có thể dùng chung base URL và API client, nhưng dữ liệu ghi phải được tách. Các xung đột thường gặp:

- Hai worker tạo cùng external reference.
- Một test xóa record mà test khác đang kiểm tra.
- Nhiều test thay đổi cùng account hoặc tenant.
- Correlation ID bị tái sử dụng khiến event của test khác bị nhận nhầm.
- Token dùng chung không đủ quyền cho một role.
- Polling quá dày làm API bị rate limit.

Dùng định danh kết hợp run ID, worker ID, test ID và attempt. Nếu test framework cung cấp worker ID, dùng giá trị đó; nếu không, tạo ID duy nhất khi worker khởi tạo và ghi vào metadata.

Không dùng số thứ tự test để tạo ID duy nhất nếu thứ tự có thể thay đổi giữa các lần chạy. Không giả định test chạy tuần tự chỉ vì local đang chạy một worker.

## 24. Xác minh dữ liệu trước khi chạy và sau khi cleanup

Trước khi test, xác minh điều kiện đầu vào qua API hoặc fixture:

- Account/tenant tồn tại và có role phù hợp.
- Dữ liệu seed có trạng thái mong đợi.
- External reference chưa bị dùng trong namespace hiện tại.
- Dependency và endpoint sẵn sàng.
- Token còn hạn và có scope cần thiết.
- Test không phụ thuộc vào dữ liệu do một test khác tạo mà không khai báo.

Sau khi test, xác minh cleanup:

- Resource ID đã được xóa hoặc chuyển trạng thái hết hạn.
- Không còn operation pending ngoài dự kiến.
- Subscription/consumer đã đóng.
- Token ngắn hạn đã được thu hồi nếu quy trình yêu cầu.
- Artifact và cleanup summary đã được lưu.
- Tài nguyên còn lại có owner và thời điểm janitor xử lý.

Nếu API delete trả 202, đó có thể chỉ là yêu cầu xóa được tiếp nhận. Cần chờ trạng thái terminal hoặc xác minh resource không còn tồn tại theo hợp đồng API.

## 25. Một cấu hình mẫu cho mỗi test run

Ví dụ metadata không chứa secret:

~~~yaml
run:
  id: RUN-241
  build: 2.8.1-rc3
  environment: staging
  worker: worker-2

api:
  base_url: https://staging-api.example.test/
  connect_timeout_ms: 3000
  request_timeout_ms: 10000
  async_timeout_ms: 30000
  allowed_hosts:
    - staging-api.example.test

auth:
  token_source: ci-secret-provider
  principal_alias: qa-order-writer
  required_scopes:
    - orders.write
    - orders.read

headers:
  accept: application/json
  content_type: application/json
  test_run_id: RUN-241
  worker_id: worker-2

data:
  namespace: qa-RUN-241-worker-2
  synthetic_data_only: true
  cleanup_owner: test-run
~~~

Giá trị trong mẫu là minh họa. Token thực tế được lấy từ secret provider lúc chạy và không được ghi vào file metadata. Cấu hình được lưu cùng run để người điều tra biết endpoint, principal alias, scope, header và namespace nào đã được sử dụng.

## 26. Ví dụ một API test từ setup đến cleanup

Một luồng kiểm thử đơn hàng bất đồng bộ có thể được tổ chức như sau:

1. Run fixture xác minh base URL và tạo API client.
2. Token provider lấy token có scope orders.write và orders.read.
3. Test fixture tạo customer với external reference riêng.
4. Test gửi POST tạo order kèm correlation ID và idempotency key.
5. API trả 202 cùng operation ID.
6. Test polling operation status trong timeout đã cấu hình.
7. Khi operation succeeded, test GET order và kiểm tra trạng thái.
8. Khi lỗi, diagnostics ghi status code, operation ID, correlation ID và response đã làm sạch.
9. Teardown xóa order/customer theo resource ID và xác minh cleanup.
10. Nếu cleanup thất bại, lưu resource ID vào cleanup summary để xử lý sau.

Test không gửi lại POST khi response timeout mà chưa tra cứu operation theo idempotency key hoặc external reference. Nếu operation đã được tạo, test tiếp tục theo dõi cùng operation thay vì tạo thêm đơn.

Luồng này giữ mối liên hệ từ cấu hình run tới request, event, dữ liệu và cleanup. Người khác có thể mở execution record và biết test đã gọi host nào, dùng principal alias nào, gửi correlation ID gì và tạo ra resource nào.

## 27. Những lỗi thường gặp

**Hardcode base URL trong test:** mỗi môi trường cần sửa code hoặc có thể gọi nhầm endpoint. Đưa base URL vào run configuration và validate allowlist.

**Fallback sang local khi thiếu staging URL:** test có thể chạy nhầm môi trường mà không báo lỗi. Fail fast khi thiếu cấu hình bắt buộc.

**Ghép URL bằng chuỗi tùy tiện:** dấu slash hoặc path prefix sai dẫn tới endpoint khác. Chuẩn hóa base URL và dùng URI/path resolver.

**Dùng token cố định trong repository:** token hết hạn hoặc bị lộ. Dùng secret provider và token ngắn hạn.

**Dùng một token cho mọi role:** quyền và tenant bị trộn. Cấp identity phù hợp theo role và scope.

**Để Authorization header trong log:** artifact làm lộ credential. Redact header và tắt wire logging không an toàn.

**Đặt correlation ID ở default header mutable:** request của test sau có thể mang ID của test trước. Tạo header theo từng request.

**Dùng chung dữ liệu ghi giữa worker:** test xóa hoặc sửa record của nhau. Tạo namespace theo run/worker/test.

**Tạo dữ liệu nhưng không lưu ID trả về:** cleanup không biết xóa gì hoặc phải tìm kiếm rộng. Lưu ID ngay sau mỗi lần tạo thành công.

**Retry POST với idempotency key mới:** server có thể tạo resource trùng. Giữ cùng key cho cùng ý định retry.

**Coi HTTP 202 là hoàn tất:** test kết thúc trước khi worker xử lý. Chờ operation hoặc event tới trạng thái terminal.

**Polling vô hạn:** CI bị treo khi service không hoàn tất. Đặt deadline và lưu trạng thái cuối cùng.

**Xóa dữ liệu trước khi thu thập bằng chứng:** mất dấu vết của lỗi. Thu thập diagnostics trước cleanup.

**Dùng dữ liệu thật không cần thiết:** tăng rủi ro và làm test khó chia sẻ. Dùng synthetic data và masking.

## 28. Checklist chuẩn bị API và dữ liệu theo run

**Trước khi chạy**

- [ ] Có run ID, build ID, environment và suite revision.
- [ ] Base URL được cấp từ nguồn cấu hình đã xác định.
- [ ] URL hợp lệ, host nằm trong allowlist và scheme phù hợp.
- [ ] Không có production endpoint trong cấu hình test thông thường.
- [ ] Token provider dùng đúng identity, audience, tenant và scope.
- [ ] Token được cấp từ secret provider, không lưu trong source hoặc artifact.
- [ ] Header chung và header theo request được phân biệt.
- [ ] Correlation ID và idempotency key có quy tắc tạo riêng.
- [ ] Timeout, retry và async deadline đã được cấu hình.
- [ ] Namespace dữ liệu được tạo theo run/worker/test.

**Trong khi chạy**

- [ ] Mỗi request dùng base URL và token từ run context.
- [ ] Correlation ID được truyền xuyên suốt request/event nếu hệ thống hỗ trợ.
- [ ] Lưu resource ID và operation ID ngay khi nhận response.
- [ ] Không log Authorization, Cookie hoặc secret.
- [ ] Polling có deadline và không tạo side effect.
- [ ] Retry tuân theo semantics idempotency và Retry-After.
- [ ] Dữ liệu mutable không bị chia sẻ giữa test không liên quan.
- [ ] Ghi nhận status, duration, attempt và lỗi đã làm sạch.

**Sau khi chạy**

- [ ] Thu thập response, operation state và log cần thiết trước cleanup.
- [ ] Xóa đúng dữ liệu do run sở hữu.
- [ ] Xác minh trạng thái xóa nếu API xử lý bất đồng bộ.
- [ ] Ghi resource còn sót và cleanup failure.
- [ ] Đóng subscription, client hoặc tài nguyên phụ thuộc.
- [ ] Lưu metadata cấu hình không nhạy cảm cùng test report.
- [ ] Kiểm tra không có token hoặc dữ liệu cá nhân trong artifact.

## 29. Nguyên tắc vận hành

Chuẩn bị base URL, token, header và dữ liệu theo lần chạy cần duy trì các nguyên tắc sau:

1. **Một run context rõ ràng:** endpoint, identity, header, timeout và namespace có nguồn cấu hình xác định.
2. **Fail fast với cấu hình sai:** kiểm tra base URL, allowlist và quyền trước khi thực thi.
3. **Credential có vòng đời:** token ngắn hạn, đúng scope và không xuất hiện trong log.
4. **Header theo đúng phạm vi:** header chung bất biến ở cấp run; correlation và idempotency key theo request.
5. **Dữ liệu có chủ sở hữu:** mỗi record gắn với run/worker/test và có resource ID để cleanup.
6. **Bất đồng bộ có correlation:** request, operation, event và log có thể nối với nhau.
7. **Polling và retry có giới hạn:** tôn trọng timeout, Retry-After và idempotency semantics.
8. **Cleanup đúng phạm vi:** chỉ xóa dữ liệu do test sở hữu và giữ bằng chứng trước khi xóa.
9. **Diagnostics an toàn:** log đủ để điều tra nhưng đã redact secret và dữ liệu nhạy cảm.
10. **Tái lập được:** lưu build, environment, config source, principal alias, namespace và attempt trong execution metadata.

Khi mỗi test run có cấu hình API và dữ liệu riêng, nhóm có thể xác định chính xác request đã đi tới môi trường nào, dùng quyền nào, tác động lên resource nào và được xử lý tới đâu. Điều đó giúp test API đồng bộ và bất đồng bộ chạy độc lập, an toàn khi song song, dễ điều tra và có thể tái lập qua các lần chạy trên local lẫn CI.
