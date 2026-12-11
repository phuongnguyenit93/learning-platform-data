# Viết client đọc hồ sơ và ánh xạ lỗi bằng JDK HttpClient

Bài tập này yêu cầu xây dựng một HTTP client Java đọc **hồ sơ người dùng** từ dịch vụ bên ngoài bằng `java.net.http.HttpClient`. Đây không phải ví dụ `GET rồi in JSON` đơn thuần: lời gọi phải bảo vệ URI và token, xử lý HTTP status đúng ngữ nghĩa, không coi HTTP 404 là lỗi mạng, có timeout rõ ràng, kiểm tra JSON trả về và đóng response stream. Bạn sẽ tự viết một adapter có thể kiểm thử bằng server HTTP cục bộ, sau đó xác minh các trường hợp mạng bất thường và triển khai theo tiêu chí production.

Bài thuộc chương **Bài tập tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI/header/method/response tới xác thực, timeout, retry, quan sát và kiểm thử. Phạm vi tập trung vào JDK HttpClient; Spring RestClient/WebClient được nhắc tới ở phần đối chiếu, **không** thay thế yêu cầu thực hành `java.net.http`.

Mọi URL, token, ID và JSON dưới đây là dữ liệu **giả lập**. Không chạy các kịch bản lỗi với tài khoản thật hoặc API production. Bài giả định **Java 17**, Maven hoặc Gradle, Jackson 2.15+ để giải mã JSON và JUnit Jupiter 5 cho phần kiểm thử. JDK HttpClient là API chuẩn từ Java 11; Jackson/JUnit là dependencies riêng. Không cần Spring để hoàn thành bài.

## 1. Kết quả học tập và sản phẩm phải nộp

Sau bài học, bạn sẽ:

1. Chuyển hợp đồng HTTP của dịch vụ Profile thành một interface Java dễ dùng.
2. Tạo `HttpClient` dùng chung, `HttpRequest` theo từng lời gọi và xử lý `HttpResponse`.
3. Validate `profileId` trước khi ghép URI, không cho input điều khiển scheme/host.
4. Gắn Bearer token đúng phạm vi nhưng không bao giờ log credential.
5. Decode JSON bằng thư viện có hỗ trợ Java record và validate các field bắt buộc.
6. Ánh xạ 400/401/403/404/429/5xx thành các loại lỗi nghiệp vụ có mã ổn định.
7. Phân biệt HTTP error, request timeout, connect timeout, TLS, DNS và body bị cắt.
8. Phân tích `Retry-After` nhưng không tự tạo retry vô hạn.
9. Dùng response stream có giới hạn kích thước để tránh tải body quá lớn vào RAM.
10. Viết tests cho success/error và failure injection bằng server cục bộ.
11. Ghi telemetry an toàn dùng operation/URI template thay vì URL động.
12. Đánh giá client trước khi bật traffic thật: idempotency, resource ownership, SLO và rollback.

**Sản phẩm cuối cùng** gồm một DTO `Profile`, một lỗi có phân loại `ProfileClientException`, một adapter `ProfileClient`, bộ contract tests, bảng quyết định retry và báo cáo đối chiếu yêu cầu–kiểm thử.

## 2. Đề bài nghiệp vụ: Profile API

Dịch vụ nội bộ cần gọi đối tác `Profile Directory` để đọc thông tin một hồ sơ. Ứng dụng biết `profileId` và một access token được cấp bởi token provider. API demo có contract:

~~~http
GET /v1/profiles/p_042 HTTP/1.1
Host: profiles.example.test
Accept: application/json
Authorization: Bearer <synthetic-token>
~~~

Response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":"p_042","displayName":"Nguyen An","active":true}
~~~

Response không tìm thấy:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"PROFILE_NOT_FOUND","message":"Profile not found"}
~~~

Response bị giới hạn tốc độ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/json

{"code":"RATE_LIMITED","message":"Try later"}
~~~

Đây là contract **giả định cho bài tập**; không phải chuẩn chung cho mọi Profile API. Tên đường dẫn, status và JSON ngoài thực tế phải được xác minh với nhà cung cấp.

### Yêu cầu chức năng

- Đầu vào: `profileId` và Bearer token do thành phần xác thực cấp.
- Đầu ra: đối tượng `Profile(id, displayName, active)` khi HTTP 200 với JSON hợp lệ.
- `profileId` hợp lệ theo contract: 1–64 ký tự thuộc `A–Z`, `a–z`, `0–9`, `_`, `-`.
- ID không hợp lệ: fail ngay tại client, **không tạo HTTP request**.
- Status khác 200: không trả `null`, không chuyển thành Profile giả.
- JSON sai, thiếu field bắt buộc hoặc ID response không khớp request: fail contract.
- No auto-redirect; 3xx được báo là status không được mong đợi.
- Không tự retry trong bản đầu; bài nâng cao mới thêm retry policy.

### Yêu cầu phi chức năng

- Cùng một `HttpClient` được tái sử dụng, không tạo transport mới mỗi request.
- Connect timeout và request timeout phải cấu hình rõ, có giới hạn tổng theo use case.
- Với response 200, dữ liệu được đọc **có giới hạn byte**; response stream được đóng.
- Khi xảy ra lỗi, phân loại exception ổn định để người gọi quyết định fallback/retry.
- Không log token, body chứa PII, expanded URL có ID hoặc raw exception message.
- Tests độc lập với Internet, dùng port động và luôn dừng fixture.
- Không tắt TLS validation, không dùng trust-all SSLContext để “sửa” lỗi mạng.

## 3. Hợp đồng HTTP và bảng ánh xạ trạng thái

| Kết quả từ upstream | Kết quả của client | Thông tin cần giữ |
| --- | --- | --- |
| 200 + JSON hợp lệ | `Profile` | ID, displayName, active |
| 200 + JSON invalid | `INVALID_RESPONSE` | Status 200, không trả profile |
| 200 + ID không khớp | `INVALID_RESPONSE` | Dấu hiệu sai contract/trộn dữ liệu |
| 200 + body vượt giới hạn | `BODY_TOO_LARGE` | Không đọc không giới hạn |
| 204 | `UNEXPECTED_STATUS` | Không decode body rỗng thành Profile |
| 301/302/307/308 | `UNEXPECTED_STATUS` | Không tự follow Location |
| 400 | `BAD_REQUEST` | HTTP status 400 |
| 401 | `UNAUTHENTICATED` | HTTP status 401, xử lý token |
| 403 | `FORBIDDEN` | HTTP status 403 |
| 404 | `NOT_FOUND` | HTTP status 404, không retry |
| 408 | `UNEXPECTED_STATUS` | Có HTTP response; không giả thành TCP timeout |
| 409/412/422 | `UNEXPECTED_STATUS` | Phải hỏi contract nếu muốn mapping riêng |
| 429 | `RATE_LIMITED` | Status 429, tùy chọn `Retry-After` |
| 500–599 | `UPSTREAM_FAILURE` | Status chính xác, không làm thành IOException |
| Connection refused / DNS / TLS | `TRANSPORT_*` | Không có HTTP status |
| Connect timeout | `CONNECT_TIMEOUT` | Không có HTTP status |
| Request timeout | `REQUEST_TIMEOUT` | Không có HTTP status nếu chưa nhận response |
| EOF/reset khi đang đọc body | `INCOMPLETE_BODY` | Có thể đã nhận status 200 |
| Caller interrupt | `InterruptedException` | Caller quyết định hủy/propagate |

**Nguyên tắc chính:** `HttpClient.send()` **không tự ném IOException** vì upstream trả 404 hoặc 503. Đây là HTTP responses hợp lệ và phải được kiểm tra bằng `response.statusCode()`. IOException thể hiện lỗi I/O/transport; `InterruptedException` thể hiện luồng gọi bị gián đoạn. Decoder lỗi là một category khác nữa.

### Chọn kiểm tra status chính xác hay toàn bộ 2xx?

Trong bài này, API cam kết HTTP **200** với hồ sơ. Vì thế `201/202/204/206` không được coi là success. Một `202 Accepted` không chứng minh có profile hoàn chỉnh; `206 Partial Content` cũng không chứa JSON profile đầy đủ theo hợp đồng. Nếu API thực hỗ trợ status khác, hãy mở rộng contract và tests trước khi sửa điều kiện.

## 4. Thiết kế dữ liệu và ownership

~~~text
Business use case
      |
      v
ProfileReader / ProfileClient
      |
      +---- TokenProvider (access token đúng scope)
      |
      +---- Shared JDK HttpClient
      |          |
      |          +---- TCP/TLS/connection reuse
      |          +---- Proxy/Authenticator theo policy
      |
      +---- ObjectMapper
      |
      +---- Typed error mapping
      |
      v
Profile hoặc ProfileClientException
~~~

- `HttpClient` được tạo ở startup theo security boundary rồi inject vào adapter.
- `HttpRequest` là immutable sau khi build; builder mới cho từng call.
- `ObjectMapper` sau khi cấu hình xong có thể dùng chung giữa threads; không mutate cấu hình trong lúc xử lý requests.
- Token provider cấp token đúng lúc, không giữ token user A rồi dùng cho user B.
- Response `InputStream` thuộc về một lời gọi, được đóng trong `try-with-resources`.
- Application orchestration giữ trách nhiệm retry/fallback/circuit breaker và overall deadline.

### Vì sao không đưa mọi logic vào Controller?

Nếu controller biết URI, Bearer token, status 429, exception JSON và retry, logic bị trộn với HTTP inbound và khó kiểm thử. Adapter tách giao thức outbound khỏi domain service; controller chỉ nhìn `Profile` hoặc domain error.

## 5. Cấu trúc project thực hành

Một cấu trúc độc lập với Spring:

~~~text
profile-client-lab/
  pom.xml hoặc build.gradle
  src/main/java/example/profile/
    Profile.java
    ProfileClientException.java
    ProfileClient.java
  src/test/java/example/profile/
    ProfileClientTest.java
    ProfileFaultTest.java            # bài mở rộng
~~~

Các đoạn code dưới đây có package `example.profile` (giữ cùng package giữa các file). Không tạo thêm file khi chưa cần; đề bài chỉ yêu cầu học viên thiết kế project, worker hiện tại chỉ ghi **tài liệu Markdown được giao**.

### Dependency mẫu

~~~xml
<!-- Maven: thay version bằng bản đã pin và phê duyệt của dự án. -->
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Các version là **minh họa theo một baseline Java 17**, không có ý nghĩa chúng là latest hoặc được dự án hiện tại approve. Cấu hình Maven Surefire/Gradle Test phù hợp để chạy JUnit 5, dùng dependency lock và security updates theo quy trình riêng. `jdk.httpserver` trong test nằm trong JDK (module `jdk.httpserver`); nếu dự án dùng module path cần add module dependency theo cấu hình build.

## 6. Khởi tạo HttpClient dùng lại

~~~java
package example.profile;

import java.net.http.HttpClient;
import java.time.Duration;

public final class ProfileTransportFactory {
    private ProfileTransportFactory() {}

    public static HttpClient create() {
        return HttpClient.newBuilder()
                // Ban đầu dùng H1 để fixtures/test dễ lặp lại.
                // Có thể đo HTTP/2 riêng sau khi behavior ổn định.
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
~~~

Nếu chọn thêm `ProfileTransportFactory`, project có bốn file main thay vì ba; cũng có thể đặt cấu hình builder trong startup/application configuration để không cần class riêng.

**Ba điều quan trọng:**

1. Không tạo `HttpClient.newHttpClient()` trong `getProfile()` mỗi lần; việc reuse giúp pooling, giảm số sockets/TLS handshakes.
2. `connectTimeout` chỉ có ý nghĩa khi phải mở connection mới. Khi connection đã reuse, request có thể fail ở write/receive mà không đi qua giai đoạn connect.
3. `HttpClient.Version.HTTP_1_1` là baseline cho lab; bật HTTP/2 phải kiểm tra `HttpResponse.version()` thật, TLS ALPN/peer support và concurrency/stream settings.

### Java 17 và Java 21 khác nhau về vòng đời

Java 17 `HttpClient` không có `close()`/`shutdown()` public tương tự Java 21+. Không copy code JDK 21 vào Java 17. Trong ứng dụng Java 17, dùng client sống lâu và quản lý executor tùy chỉnh; với Java 21+, áp dụng API shutdown tại đúng owner và không đóng shared client khi còn callers sử dụng.

## 7. Validate profileId: chặn sai URI và request thừa

Trong bài, ID chỉ được phép là **một path segment đơn giản**:

~~~java
private static final Pattern PROFILE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

static String requireValidId(String raw) {
    if (raw == null || !PROFILE_ID.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid profileId");
    }
    return raw;
}
~~~

Các input phải bị từ chối trước network:

| Input | Kỳ vọng | Lý do |
| --- | --- | --- |
| `p_042` | Hợp lệ | Chỉ ký tự được phép |
| `A-1` | Hợp lệ | Chỉ ký tự được phép |
| Chuỗi rỗng | Invalid | Không đủ độ dài |
| `../admin` | Invalid | Có slash/dot traversal |
| `a/b` | Invalid | Slash thay đổi path |
| `abc?role=admin` | Invalid | Query injection |
| `x#fragment` | Invalid | URI fragment |
| `a b` | Invalid | Space không thuộc regex |
| ID dài 65 ký tự | Invalid | Vượt giới hạn |
| `https://host/...` | Invalid | Không được đổi scheme/host |

Không dùng một `URI.create(base + "/..." + userInput)` mà không kiểm tra hoặc encode path segment. Đây không phải giải pháp tổng quát cho mọi Profile API: nếu ID thật cho phép Unicode hoặc dấu chấm, phải thay validator và dùng URI builder encode **path segment** đúng RFC 3986, không đơn giản nới regex rồi nối chuỗi raw.

## 8. Thiết kế lỗi có mã ổn định, không chứa PII

Business layer cần biết `NOT_FOUND` khác `RATE_LIMITED`, `TLS_FAILURE` hoặc `INVALID_RESPONSE`. Một class exception đủ dùng nếu có enum `Kind`, HTTP status tùy chọn và `Retry-After` tùy chọn.

~~~java
package example.profile;

import java.time.Duration;
import java.util.Optional;

public final class ProfileClientException extends RuntimeException {

    public enum Kind {
        BAD_REQUEST,
        UNAUTHENTICATED,
        FORBIDDEN,
        NOT_FOUND,
        RATE_LIMITED,
        UPSTREAM_FAILURE,
        UNEXPECTED_STATUS,
        INVALID_RESPONSE,
        BODY_TOO_LARGE,
        CONNECT_TIMEOUT,
        REQUEST_TIMEOUT,
        DNS_FAILURE,
        TLS_FAILURE,
        CONNECT_FAILURE,
        INCOMPLETE_BODY,
        TRANSPORT_FAILURE,
        CONFIGURATION_FAILURE
    }

    private final Kind kind;
    private final Integer httpStatus;
    private final Duration retryAfter;

    public ProfileClientException(
            Kind kind, Integer httpStatus,
            Duration retryAfter, Throwable cause) {

        // Tuyệt đối không đưa body lỗi/token/full URL vào message.
        super("profile_read_failed kind=" + kind
                + (httpStatus == null ? "" : " httpStatus=" + httpStatus),
                cause);
        this.kind = kind;
        this.httpStatus = httpStatus;
        this.retryAfter = retryAfter;
    }

    public Kind kind() { return kind; }

    // Null nghĩa là không nhận được HTTP status.
    public Integer httpStatus() { return httpStatus; }

    public Optional<Duration> retryAfter() {
        return Optional.ofNullable(retryAfter);
    }
}
~~~

`httpStatus=null` không phải `status=500`; nó có nghĩa **không có HTTP status** được nhận. Với `INCOMPLETE_BODY` có thể có `httpStatus=200`: headers đã nhận nhưng body chưa hoàn tất. Một API có thể chọn `OptionalInt` thay null để biểu diễn tình trạng này; điều quan trọng là **không tự chế status code**.

### Ví dụ phản hồi với tầng controller

| `Kind` | Gợi ý xử lý ở business | Không nên làm |
| --- | --- | --- |
| `NOT_FOUND` | Trả kết quả vắng mặt/404 theo hợp đồng nội bộ | Retry vô hạn |
| `UNAUTHENTICATED` | Refresh token có giới hạn/raise auth issue | Log Bearer token |
| `FORBIDDEN` | Trả access denied/đối soát quyền | Refresh token lặp vô hạn |
| `RATE_LIMITED` | Budget/backoff theo Retry-After | Retry ngay đồng loạt |
| `UPSTREAM_FAILURE` | Fallback/breaker nếu dữ liệu cho phép | Giả thành profile rỗng |
| `INVALID_RESPONSE` | Báo contract drift | Bỏ qua JSON schema |
| `CONNECT_TIMEOUT` | Có thể retry GET trong deadline | Chờ không giới hạn |
| `TLS_FAILURE` | Kiểm tra trust/SAN/mTLS | Tắt SSL verification |
| `CONFIGURATION_FAILURE` | Sửa token/provider/endpoint | Retry mạng liên tục |

Không map các category này ra HTTP inbound status theo công thức cố định. Một upstream 401 **không nhất thiết** có nghĩa end user gửi request sai; có thể credential của service-to-service bị hết hạn. API inbound cần riêng một policy an toàn, tránh phản chiếu chi tiết partner.

## 9. DTO Profile và quy tắc xác minh JSON

~~~java
package example.profile;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record Profile(String id, String displayName, Boolean active) {}
~~~

Jackson hỗ trợ Java records trong các phiên bản mới; bài giả định Jackson 2.15+. Annotation `ignoreUnknown=true` giúp nhận thêm field mới mà không phá client. Tuy nhiên, client **vẫn kiểm tra**:

- `id` khác null và **khớp hoàn toàn** với ID yêu cầu.
- `displayName` khác null, không blank, chiều dài ở mức hợp lý.
- Response JSON là một document hợp lệ, không kèm trailing tokens.
- `Content-Type` phản ánh JSON đúng contract.
- Body không vượt giới hạn byte.
- `active` là Boolean khác null theo contract, để phân biệt giá trị `false` hợp lệ với field bị thiếu.

### Vì sao dùng Boolean thay cho boolean primitive?

Trong một số cấu hình Jackson, field `active` bị thiếu có thể khiến primitive `boolean` mang giá trị mặc định `false`. Điều đó làm client không phân biệt “người dùng không active” với “response sai hợp đồng”. Dùng `Boolean` và kiểm tra `active() != null` sau parse giúp phát hiện lỗi. Bài mở rộng yêu cầu đánh giá trường hợp JSON chứa kiểu dữ liệu không đúng (ví dụ string thay boolean) và bật các deserialization features cần thiết để tránh kiểu coercion ngoài contract.

## 10. Retry-After là tín hiệu, không phải lệnh ngủ vô thời hạn

HTTP 429 có thể gửi `Retry-After` là **delta-seconds** hoặc **HTTP-date**. Parser phải xử lý dữ liệu sai, overflow, date đã qua và đồng hồ lệch.

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 11 Dec 2026 04:00:00 GMT
~~~

Ví dụ parser thực hành hỗ trợ delta-seconds và IMF-fixdate thông dụng:

~~~java
static Optional<Duration> parseRetryAfter(
        java.net.http.HttpHeaders headers,
        java.time.Clock clock) {

    return headers.firstValue("Retry-After").flatMap(value -> {
        String raw = value.trim();

        try {
            long seconds = Long.parseLong(raw);
            return seconds < 0
                    ? Optional.empty()
                    : Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException notDeltaSeconds) {
            try {
                java.time.Instant future =
                        java.time.ZonedDateTime.parse(
                                raw,
                                java.time.format.DateTimeFormatter
                                        .RFC_1123_DATE_TIME)
                                .toInstant();

                Duration wait = Duration.between(
                        clock.instant(), future);
                return Optional.of(
                        wait.isNegative() ? Duration.ZERO : wait);
            } catch (java.time.format.DateTimeParseException
                     | ArithmeticException invalid) {
                return Optional.empty();
            }
        }
    });
}
~~~

Parser này có thể xem là phiên bản sư phạm, chưa giải quyết toàn bộ header parsing/duplicate values/obsolete date formats theo HTTP spec. Không lấy một `Retry-After: 86400` rồi chờ nguyên ngày trong request đang có deadline 2 giây. **Bản đầu chỉ trả `retryAfter` về caller**; retry policy (nếu có) phải xét idempotency, giới hạn attempts, jitter và remaining operation budget.

## 11. Đọc body có giới hạn và đóng InputStream

Chọn `BodyHandlers.ofInputStream()` để tránh giữ body chưa xác thực kích thước trong memory:

~~~java
static byte[] readAtMost(InputStream body, int maxBytes)
        throws IOException {

    byte[] bytes = body.readNBytes(maxBytes + 1);
    if (bytes.length > maxBytes) {
        throw new ProfileClientException(
                ProfileClientException.Kind.BODY_TOO_LARGE,
                200, null, null);
    }
    return bytes;
}
~~~

Bài đặt `maxBytes` là 16 KiB cho response profile; body > 16 KiB bị từ chối. `InputStream.readNBytes` có thể block nếu server không gửi đủ bytes hoặc EOF: **giới hạn kích thước không đồng nghĩa giới hạn tổng thời gian**. Với streaming body, `HttpRequest.timeout` có thể không bảo vệ toàn bộ thời gian ứng dụng còn giữ InputStream sau khi `send` trả; cần operation deadline/cancellation ở tầng orchestration cho môi trường production.

Đối với status không phải 200, bài **không cần đọc error body** để tạo exception an toàn. Đóng InputStream có thể khiến connection không được tái sử dụng, nhưng ngăn response resource bị giữ. Nếu muốn giữ reuse, có thể drain một error body đã biết nhỏ **có giới hạn** và trong deadline; không drain body vô hạn.

## 12. Code chính: ProfileClient dùng JDK HttpClient

Mã sau triển khai **một HTTP GET**, kiểm tra token/ID, không tự follow redirect, kiểm tra status, đọc body có giới hạn, parse JSON và ánh xạ IOException. Đoạn code giả định cùng package và hai class `Profile` và `ProfileClientException` đã trình bày ở trên.

~~~java
package example.profile;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;
import java.util.regex.Pattern;
import javax.net.ssl.SSLHandshakeException;

public final class ProfileClient {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final int MAX_BODY_BYTES = 16 * 1024;
    private static final int MAX_NAME_CHARS = 200;

    private final HttpClient http;
    private final URI origin;
    private final ObjectMapper json;
    private final Supplier<String> tokenSupplier;
    private final Clock clock;
    private final Duration requestTimeout;

    public ProfileClient(
            HttpClient http, URI origin,
            ObjectMapper json, Supplier<String> tokenSupplier,
            Clock clock, Duration requestTimeout) {

        this.http = Objects.requireNonNull(http);
        this.origin = requireTrustedOrigin(Objects.requireNonNull(origin));
        this.json = Objects.requireNonNull(json).copy()
                .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
        this.tokenSupplier = Objects.requireNonNull(tokenSupplier);
        this.clock = Objects.requireNonNull(clock);
        this.requestTimeout = Objects.requireNonNull(requestTimeout);

        if (requestTimeout.isZero() || requestTimeout.isNegative()) {
            throw new IllegalArgumentException("requestTimeout must be > 0");
        }
        if (http.followRedirects() != HttpClient.Redirect.NEVER) {
            throw new IllegalArgumentException(
                    "ProfileClient requires redirects disabled");
        }
    }

    public Profile getProfile(String requestedId)
            throws InterruptedException {

        String id = requireId(requestedId); // Fail before network
        String token = tokenSupplier.get();

        if (token == null || token.isBlank()
                || token.indexOf('\r') >= 0
                || token.indexOf('\n') >= 0) {
            throw failure(
                    ProfileClientException.Kind.CONFIGURATION_FAILURE,
                    null, null, null);
        }

        URI target = origin.resolve("/v1/profiles/" + id);
        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(requestTimeout)
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        Integer receivedStatus = null;
        try {
            HttpResponse<InputStream> response = http.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            receivedStatus = response.statusCode();

            // Body luôn đóng dù status lỗi, parse lỗi hoặc return.
            try (InputStream body = response.body()) {
                if (receivedStatus != 200) {
                    throw mapStatus(
                            receivedStatus, response.headers(), clock);
                }

                String contentType = response.headers()
                        .firstValue("Content-Type")
                        .orElse("");
                String mediaType = contentType.split(";", 2)[0]
                        .trim().toLowerCase(Locale.ROOT);

                if (!mediaType.equals("application/json")) {
                    throw failure(
                            ProfileClientException.Kind.INVALID_RESPONSE,
                            200, null, null);
                }

                byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
                if (bytes.length > MAX_BODY_BYTES) {
                    throw failure(
                            ProfileClientException.Kind.BODY_TOO_LARGE,
                            200, null, null);
                }

                Profile value;
                try {
                    value = json.readValue(bytes, Profile.class);
                } catch (JsonProcessingException invalidJson) {
                    throw failure(
                            ProfileClientException.Kind.INVALID_RESPONSE,
                            200, null, invalidJson);
                }

                if (value == null
                        || !id.equals(value.id())
                        || value.displayName() == null
                        || value.displayName().isBlank()
                        || value.displayName().length() > MAX_NAME_CHARS
                        || value.active() == null) {
                    throw failure(
                            ProfileClientException.Kind.INVALID_RESPONSE,
                            200, null, null);
                }
                return value;
            }

        } catch (HttpConnectTimeoutException timeout) {
            throw failure(
                    ProfileClientException.Kind.CONNECT_TIMEOUT,
                    null, null, timeout);
        } catch (HttpTimeoutException timeout) {
            throw failure(
                    ProfileClientException.Kind.REQUEST_TIMEOUT,
                    receivedStatus, null, timeout);
        } catch (SSLHandshakeException tls) {
            throw failure(
                    ProfileClientException.Kind.TLS_FAILURE,
                    receivedStatus, null, tls);
        } catch (UnknownHostException dns) {
            throw failure(
                    ProfileClientException.Kind.DNS_FAILURE,
                    null, null, dns);
        } catch (ConnectException connection) {
            throw failure(
                    ProfileClientException.Kind.CONNECT_FAILURE,
                    null, null, connection);
        } catch (IOException io) {
            throw failure(
                    receivedStatus == null
                            ? ProfileClientException.Kind.TRANSPORT_FAILURE
                            : ProfileClientException.Kind.INCOMPLETE_BODY,
                    receivedStatus, null, io);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    private static String requireId(String id) {
        if (id == null || !ID.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid profileId");
        }
        return id;
    }

    private static URI requireTrustedOrigin(URI uri) {
        String host = uri.getHost();
        boolean https = "https".equalsIgnoreCase(uri.getScheme());
        boolean localTest = "http".equalsIgnoreCase(uri.getScheme())
                && "127.0.0.1".equals(host);

        String path = uri.getRawPath();
        boolean rootPath = path == null || path.isEmpty()
                || path.equals("/");

        if (host == null || !(https || localTest)
                || uri.getUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || !rootPath) {
            throw new IllegalArgumentException(
                    "Origin must be a trusted HTTP(S) authority");
        }
        // Vẫn cần allowlist origin từ configuration, không từ input.
        return uri;
    }

    private static ProfileClientException mapStatus(
            int status, HttpHeaders headers, Clock clock) {

        ProfileClientException.Kind kind;
        Duration retryAfter = null;

        if (status == 400) {
            kind = ProfileClientException.Kind.BAD_REQUEST;
        } else if (status == 401) {
            kind = ProfileClientException.Kind.UNAUTHENTICATED;
        } else if (status == 403) {
            kind = ProfileClientException.Kind.FORBIDDEN;
        } else if (status == 404) {
            kind = ProfileClientException.Kind.NOT_FOUND;
        } else if (status == 429) {
            kind = ProfileClientException.Kind.RATE_LIMITED;
            retryAfter = parseRetryAfter(headers, clock).orElse(null);
        } else if (status >= 500 && status <= 599) {
            kind = ProfileClientException.Kind.UPSTREAM_FAILURE;
            if (status == 503) {
                retryAfter = parseRetryAfter(headers, clock).orElse(null);
            }
        } else {
            kind = ProfileClientException.Kind.UNEXPECTED_STATUS;
        }

        return failure(kind, status, retryAfter, null);
    }

    private static Optional<Duration> parseRetryAfter(
            HttpHeaders headers, Clock clock) {

        return headers.firstValue("Retry-After").flatMap(value -> {
            String raw = value.trim();
            try {
                long seconds = Long.parseLong(raw);
                return seconds >= 0
                        ? Optional.of(Duration.ofSeconds(seconds))
                        : Optional.empty();
            } catch (NumberFormatException notDelta) {
                try {
                    Instant at = ZonedDateTime.parse(
                            raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                            .toInstant();
                    Duration wait = Duration.between(
                            clock.instant(), at);
                    return Optional.of(wait.isNegative()
                            ? Duration.ZERO : wait);
                } catch (DateTimeParseException | ArithmeticException e) {
                    return Optional.empty();
                }
            }
        });
    }

    private static ProfileClientException failure(
            ProfileClientException.Kind kind,
            Integer status, Duration retryAfter, Throwable cause) {

        return new ProfileClientException(
                kind, status, retryAfter, cause);
    }
}
~~~

### Những giới hạn có chủ đích

- Không tự retry hoặc auto-redirect: bài tập muốn người học phân biệt status/error trước khi thêm policy.
- Parser `Retry-After` hỗ trợ delta-seconds và IMF-fixdate thường gặp, chưa bao quát mọi dạng HTTP-date lịch sử hoặc duplicate fields.
- `readNBytes(16KiB+1)` giới hạn memory, **không** là overall time limit. Phải bổ sung deadline/cancellation nếu server slow-drip và body được stream sau `send`.
- Origin production phải đến từ configuration allowlist; logic cho phép `http://127.0.0.1` chỉ phục vụ local test fixture.
- Một số IOException có thể được wrap, tùy JDK, proxy và TLS provider. Nhóm transport fallback giữ cause, nhưng không log raw exception message.
- Bản này chưa có Micrometer/OpenTelemetry instrumentation và chưa làm resilience retry. Phần nâng cao đặt chúng tại đúng ownership boundary.

## 13. Khởi tạo và dùng ProfileClient từ service

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;

HttpClient shared = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_1_1)
        .build();

ProfileClient client = new ProfileClient(
        shared,
        URI.create("https://profiles.example.test"),
        new ObjectMapper(),
        () -> tokenProvider.currentAccessToken(),
        Clock.systemUTC(),
        Duration.ofSeconds(3));

Profile profile = client.getProfile("p_042");
System.out.println(profile.id() + " active=" + profile.active());
~~~

`tokenProvider` ở đây là abstraction của hệ thống xác thực mà ứng dụng phải cung cấp, không phải class có sẵn của Java. Ví dụ không hướng dẫn in `displayName`/token vào logs; ID được in ở ví dụ console local, nhưng production không đưa user identifiers vào metric tags/log tập trung nếu không được phép.

### Khi tầng use case muốn Optional

Một use case có thể map duy nhất `NOT_FOUND` sang `Optional.empty()` nếu business contract cho phép, trong khi các lỗi còn lại vẫn là exception:

~~~java
import java.util.Optional;

public Optional<Profile> findProfile(ProfileClient client, String id)
        throws InterruptedException {

    try {
        return Optional.of(client.getProfile(id));
    } catch (ProfileClientException failure) {
        if (failure.kind()
                == ProfileClientException.Kind.NOT_FOUND) {
            return Optional.empty();
        }
        throw failure;
    }
}
~~~

Không biến `RATE_LIMITED`, `TLS_FAILURE` hay `INVALID_RESPONSE` thành Optional.empty; dữ liệu không sẵn sàng khác với hồ sơ thực sự không tồn tại.

## 14. Đọc code theo 15 bước

| Bước | Hành động | Điều cần kiểm tra |
| --- | --- | --- |
| 1 | Validate ID | Không tạo request khi ID sai |
| 2 | Token supplier | Không gắn token sai scope hoặc blank |
| 3 | Trusted origin | Không nhận arbitrary URL/SSRF |
| 4 | Build GET | Method, URI, headers chính xác |
| 5 | Request timeout | Có thời hạn request rõ |
| 6 | `http.send` | Handle IOException/InterruptedException |
| 7 | Save status | Phân HTTP response với transport error |
| 8 | try-with-resources | Body luôn đóng |
| 9 | Non-200 mapping | Không parse lỗi thành Profile |
| 10 | Check Content-Type | Chỉ JSON theo contract |
| 11 | Read max bytes | Không buffer body vô hạn |
| 12 | Parse JSON | Từ chối syntax/trailing tokens sai |
| 13 | Validate fields | ID đúng, name và active hợp lệ |
| 14 | Return Profile | Chỉ có success sau khi body valid |
| 15 | Map transport exceptions | Cause retained và error category ổn định |

### Vì sao Content-Type và ID matching quan trọng?

Một gateway misroute có thể trả HTTP 200 và JSON của đối tượng **khác ID**. Nếu client trả Profile không xác minh ID, business có thể dùng sai hồ sơ người dùng. Một upstream cũng có thể trả HTML login/error page với status 200. Phải kiểm tra body contract, không chỉ status.

## 15. Timeline của một exchange

~~~text
Caller getProfile("p_042")
    |
    +--- Invalid ID --------------------> IllegalArgumentException
    |
    +--- Missing token ----------------> CONFIGURATION_FAILURE
    |
    v
HttpRequest GET + Accept + Authorization
    |
    +--- DNS/TCP/TLS/timeout ----------> Transport categories
    |
    v
HTTP headers
    |
    +--- 401 --------------------------> UNAUTHENTICATED
    +--- 403 --------------------------> FORBIDDEN
    +--- 404 --------------------------> NOT_FOUND
    +--- 429 --------------------------> RATE_LIMITED (+ Retry-After)
    +--- 5xx --------------------------> UPSTREAM_FAILURE
    +--- 3xx/204/other ----------------> UNEXPECTED_STATUS
    |
    v
HTTP 200 + InputStream
    |
    +--- Invalid Content-Type ---------> INVALID_RESPONSE
    +--- >16 KiB ----------------------> BODY_TOO_LARGE
    +--- IOException/early EOF --------> INCOMPLETE_BODY
    +--- Bad JSON/ID/field ------------> INVALID_RESPONSE
    |
    v
Profile -> close body -> caller
~~~

**Nhận HTTP 200 chưa có nghĩa operation thành công.** Nếu socket reset giữa body hoặc JSON bị cắt, client phải fail; nếu body có ID khác request, phải fail để bảo vệ tính đúng đắn và riêng tư của dữ liệu.

## 16. Phân định retry, cache và fallback

| Lỗi | Cách xử lý ở tầng ứng dụng |
| --- | --- |
| 404 | Optional.empty nếu contract business phù hợp |
| 401 | Token refresh một lần có kiểm soát nếu policy cho phép |
| 403 | Dừng, kiểm tra quyền; không retry dày |
| 429 | Đọc Retry-After, kiểm tra remaining deadline |
| 503 | Bounded retry GET với backoff/jitter nếu transient |
| Connect timeout | Có thể retry GET có ngân sách |
| Invalid JSON | Báo contract drift, không retry vô hạn |
| TLS handshake/cert | Fail closed, không tắt validation |
| Caller cancel | Không tạo attempt mới; release body |
| Profile active=false | Profile vẫn tồn tại, không biến thành 404 |

**Không cho `ProfileClient` tự refresh token vô hạn hoặc retry mọi `RuntimeException`.** Retry có thể làm upstream đang 429/503 quá tải thêm. Khi thêm circuit breaker, giữ error categories giúp tính failure rate đúng: 404 không nên mặc định trip breaker.

## 17. Body size limit khác body deadline

`MAX_BODY_BYTES` chặn response quá lớn, nhưng `InputStream.readNBytes` vẫn có thể chờ network. Ví dụ server gửi một byte mỗi 900 ms có thể làm tổng thời gian vượt nhiều phút mà không vượt max bytes. Vì `BodyHandlers.ofInputStream()` cho phép caller đọc body **sau** `send`, đừng coi `HttpRequest.timeout` là giới hạn duy nhất cho toàn bộ stream.

Để đưa vào production, bổ sung:

- Overall deadline từ lúc caller bắt đầu tới khi parse/validate hoàn tất.
- Cancellation owner, cách hủy/đóng InputStream, và bound số callers đồng thời.
- Separate connect timeout và response/overall budget theo SLA.
- Soak tests cho slow-drip, cancellation và connection pool recovery.
- File download khác Profile JSON: dùng streaming + checksum + temp file.

Nếu chọn `BodyHandlers.ofByteArray()` vì response profile nhỏ, test rằng response thực sự có upstream size limit; handler đó buffer body trước khi adapter biết size, nên không phù hợp nguồn thiếu kiểm soát.

## 18. Structured logging và metrics có giới hạn cardinality

~~~json
{
  "event": "outbound_profile_read_failed",
  "dependency": "profile-directory",
  "operation": "profile.read",
  "method": "GET",
  "uriTemplate": "/v1/profiles/{profileId}",
  "attempt": 1,
  "httpStatus": 429,
  "errorCategory": "RATE_LIMITED",
  "elapsedMs": 179,
  "traceId": "synthetic-example-trace-id"
}
~~~

Chỉ dùng `dependency`, `operation`, `method`, `uriTemplate`, `status`/`errorCategory` làm metric tags. Không đưa `profileId`, token, displayName, email, full URL, raw error body hoặc exception message vào logs chung. `traceId` phù hợp cho logs/traces được phân quyền, **không** phù hợp làm metric label.

Metrics nên phân biệt:

1. Thời gian **toàn operation** (kết thúc sau khi body được validate).
2. HTTP **attempt** (nếu có retry).
3. HTTP status có thật và lỗi transport không có status.
4. Trạng thái `INVALID_RESPONSE` và `INCOMPLETE_BODY` dù headers có 200.
5. In-flight requests, retry attempts và timeouts theo dependency.

## 19. Contract tests bằng JUnit 5 + JDK HttpServer

Dùng `com.sun.net.httpserver.HttpServer` để tạo HTTP/1.1 server **trên loopback với cổng động**. Test kiểm tra request thật mà client gửi và phân loại response thật; không mock `HttpClient.send()`, không gọi Internet, không cần token production.

~~~java
package example.profile;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ProfileClientTest {
    private HttpServer server;
    private URI baseUri;
    private final AtomicInteger requests = new AtomicInteger();
    private final AtomicReference<String> auth =
            new AtomicReference<>();
    private final AtomicReference<String> method =
            new AtomicReference<>();
    private final AtomicReference<String> path =
            new AtomicReference<>();

    private volatile int status = 200;
    private volatile String contentType = "application/json";
    private volatile String body =
            "{\"id\":\"p_042\",\"displayName\":\"An\",\"active\":true}";
    private volatile String retryAfter;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/profiles/", exchange -> {
            requests.incrementAndGet();
            method.set(exchange.getRequestMethod());
            path.set(exchange.getRequestURI().getPath());
            auth.set(exchange.getRequestHeaders()
                    .getFirst("Authorization"));

            byte[] payload = body.getBytes(StandardCharsets.UTF_8);
            try {
                if (contentType != null) {
                    exchange.getResponseHeaders()
                            .set("Content-Type", contentType);
                }
                if (retryAfter != null) {
                    exchange.getResponseHeaders()
                            .set("Retry-After", retryAfter);
                }
                exchange.sendResponseHeaders(status, payload.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(payload);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();
        baseUri = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort());
    }

    @AfterEach
    void stopServer() {
        if (server != null) server.stop(0);
    }

    private ProfileClient client() {
        HttpClient transport = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofMillis(500))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        return new ProfileClient(
                transport,
                baseUri,
                new ObjectMapper(),
                () -> "synthetic-test-token",
                Clock.fixed(
                        Instant.parse("2026-12-11T04:00:00Z"),
                        ZoneOffset.UTC),
                Duration.ofSeconds(2));
    }

    private ProfileClientException expect(
            ProfileClientException.Kind kind) {
        ProfileClientException error = assertThrows(
                ProfileClientException.class,
                () -> client().getProfile("p_042"));
        assertEquals(kind, error.kind());
        return error;
    }

    @Test
    void successMapsProfileAndSendsCorrectRequest()
            throws Exception {
        Profile p = client().getProfile("p_042");

        assertEquals("p_042", p.id());
        assertEquals("An", p.displayName());
        assertEquals(Boolean.TRUE, p.active());
        assertEquals("GET", method.get());
        assertEquals("/v1/profiles/p_042", path.get());
        assertEquals("Bearer synthetic-test-token", auth.get());
        assertEquals(1, requests.get());
    }

    @Test
    void notFoundMaps404() {
        status = 404;
        body = "{\"code\":\"PROFILE_NOT_FOUND\"}";
        var e = expect(ProfileClientException.Kind.NOT_FOUND);
        assertEquals(Integer.valueOf(404), e.httpStatus());
        assertEquals(1, requests.get());
    }

    @Test
    void unauthenticatedMaps401() {
        status = 401;
        assertEquals(Integer.valueOf(401),
                expect(ProfileClientException.Kind.UNAUTHENTICATED)
                        .httpStatus());
    }

    @Test
    void forbiddenMaps403() {
        status = 403;
        expect(ProfileClientException.Kind.FORBIDDEN);
    }

    @Test
    void rateLimitParsesRetryAfter() {
        status = 429;
        retryAfter = "3";
        var e = expect(ProfileClientException.Kind.RATE_LIMITED);

        assertEquals(Duration.ofSeconds(3),
                e.retryAfter().orElseThrow());
        assertEquals(1, requests.get()); // Không auto retry.
    }

    @Test
    void httpDateRetryAfterUsesInjectedClock() {
        status = 503;
        retryAfter = "Fri, 11 Dec 2026 04:00:05 GMT";

        var e = expect(ProfileClientException.Kind.UPSTREAM_FAILURE);
        assertEquals(Duration.ofSeconds(5),
                e.retryAfter().orElseThrow());
    }

    @Test
    void invalidJsonDoesNotBecomeProfile() {
        body = "{\"id\":\"p_042\",";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void differentIdIsRejected() {
        body = "{\"id\":\"other\","
                + "\"displayName\":\"An\",\"active\":true}";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void missingActiveIsRejected() {
        body = "{\"id\":\"p_042\",\"displayName\":\"An\"}";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void htmlWithStatus200IsRejected() {
        contentType = "text/html";
        body = "<html>login</html>";
        expect(ProfileClientException.Kind.INVALID_RESPONSE);
    }

    @Test
    void bodyOver16KiBIsRejected() {
        body = "x".repeat(17 * 1024);
        expect(ProfileClientException.Kind.BODY_TOO_LARGE);
    }

    @Test
    void unsafeIdIsRejectedBeforeNetwork() {
        assertThrows(IllegalArgumentException.class,
                () -> client().getProfile("../admin"));
        assertEquals(0, requests.get());
    }

    @Test
    void errorMessageNeverEchoesResponseOrToken() {
        status = 500;
        body = "upstream-secret-sentinel";

        var e = expect(ProfileClientException.Kind.UPSTREAM_FAILURE);
        assertFalse(e.getMessage().contains("upstream-secret-sentinel"));
        assertFalse(e.getMessage().contains("synthetic-test-token"));
    }
}
~~~

### Đọc các assertions theo yêu cầu

| Test | Điều chứng minh |
| --- | --- |
| 200 và GET | JSON đúng, method/path/header và một request |
| 404 | Không nhầm NOT_FOUND với IOException |
| 401/403 | Authentication khác authorization |
| 429 | Có Retry-After, không tự retry |
| 503 + HTTP-date | Clock injection giúp test định lượng |
| JSON invalid | Status 200 không bảo đảm payload hợp lệ |
| ID mismatch | Không nhận nhầm hồ sơ người khác |
| Missing active | Field required được kiểm tra |
| HTML 200 | Content-Type sai bị từ chối |
| Body >16 KiB | Giới hạn byte trước parser |
| ID `../admin` | Fail fast, không chạm network |
| Error message | Không phản chiếu token/error body |

**Phạm vi test:** fixture này là HTTP/1.1 không TLS, không proxy, không HTTP/2. Các thử nghiệm mạng nâng cao cần fixture riêng; không suy từ các tests 200/404 rằng timeout, connection pool và TLS đã được chứng minh.

## 20. Fault tests: phản hồi chậm, kết nối lỗi và body bị cắt

Contract test không thay thế kiểm thử network. Ví dụ server HTTP thực có thể trả 404 đúng, nhưng TCP connect vẫn refused, TLS handshake fail, hoặc connection đóng giữa JSON. Những fault này xảy ra **trước hoặc sau khi có HTTP status**, vì vậy cần test riêng.

### Slow headers: TCP đã kết nối nhưng không có HTTP response

Fixture dưới đây dùng `ServerSocket` nhận TCP rồi giữ im lặng một giây. Client có request timeout 200 ms, nên phải thất bại **trước khi nhận status**:

~~~java
// Đoạn test minh họa; dùng cùng package example.profile.
try (var listener = new java.net.ServerSocket(
        0, 1, java.net.InetAddress.getByName("127.0.0.1"))) {

    listener.setSoTimeout(3000);
    var worker = java.util.concurrent.Executors
            .newSingleThreadExecutor();

    try {
        var accepted = worker.submit(() -> {
            try (var peer = listener.accept()) {
                Thread.sleep(1000);
                // Không gửi bất kỳ HTTP status/headers nào.
            } catch (Exception ignored) {
                // Fixture teardown hoặc caller timeout/cancel.
            }
        });

        URI uri = URI.create(
                "http://127.0.0.1:" + listener.getLocalPort());
        ProfileClient slowClient = new ProfileClient(
                HttpClient.newBuilder()
                        .version(HttpClient.Version.HTTP_1_1)
                        .connectTimeout(Duration.ofMillis(500))
                        .followRedirects(HttpClient.Redirect.NEVER)
                        .build(),
                uri, new ObjectMapper(),
                () -> "synthetic-test-token",
                Clock.systemUTC(), Duration.ofMillis(200));

        var error = assertThrows(
                ProfileClientException.class,
                () -> slowClient.getProfile("p_042"));

        assertEquals(ProfileClientException.Kind.REQUEST_TIMEOUT,
                error.kind());

        accepted.get(3, java.util.concurrent.TimeUnit.SECONDS);
    } finally {
        worker.shutdownNow();
    }
}
~~~

**Đây không phải connect timeout.** TCP connection đã được accept thành công, còn phần response headers không đến kịp. Nếu cần test `CONNECT_TIMEOUT` thật, dùng controlled SYN drop qua network sandbox/proxy có hỗ trợ; không dùng IP công cộng “không tồn tại” vì firewall/VPN có thể trả refused/unreachable.

### Connection refused

Chọn một loopback port hiện không có listener thường gây `ConnectException`, nhưng cách lấy cổng động rồi đóng listener trước khi gọi có một race nhỏ (port có thể bị ứng dụng khác sử dụng). Với CI nhiều nền tảng, assert **transport failure category và không có HTTP status**, tránh assert message “Connection refused” chính xác.

### Body bị cắt sau HTTP 200

Raw TCP fixture cần tạo response như sau rồi đóng socket:

~~~text
HTTP/1.1 200 OK\r\n
Content-Type: application/json\r\n
Content-Length: 1000\r\n
Connection: close\r\n
\r\n
{"id":"p_042"
~~~

Ứng dụng chỉ nhận vài byte, dù headers khai báo 1000. JDK parser có thể ném IOException khi stream kết thúc quá sớm, khi đó adapter map `INCOMPLETE_BODY`; nếu tầng transport trả bytes thiếu mà không ném, JSON parser phải phát hiện `INVALID_RESPONSE`. **Assertion bền vững:** không có `Profile` được công bố từ body chưa hoàn chỉnh, và InputStream không bị giữ.

### Body “đủ bytes” nhưng sai contract

Một response 200 có `Content-Length` chính xác và JSON hợp lệ vẫn có thể là hồ sơ ID khác:

~~~json
{"id":"p_999","displayName":"Khac","active":true}
~~~

Test mục 19 đã bảo vệ tình huống này bằng cách so `value.id()` với `requestedId`. Với dữ liệu nhạy cảm, đây là integrity check quan trọng hơn việc chỉ nhìn HTTP status.

### TLS certificate lỗi

Dùng local HTTPS server có test certificate/SAN/CA phù hợp. Cần có case trust hợp lệ và case trust không hợp lệ; kết quả sau phải fail closed. Không dùng trust-all TrustManager hoặc tắt hostname verification để biến TLS failure thành success. Nếu exception SSL bị wrap, có thể map vào TRANSPORT_FAILURE nhưng cause chain phải được giữ để vận hành chẩn đoán.

## 21. Test matrix tổng hợp và ưu tiên trong CI

| ID | Tình huống | Expected |
| --- | --- | --- |
| C01 | `p_042` + JSON 200 | `Profile` đúng |
| C02 | ID `../admin`, dấu `?` | Fail trước network |
| C03 | Missing/blank token | CONFIGURATION_FAILURE, 0 requests |
| C04 | 400 | BAD_REQUEST |
| C05 | 401 | UNAUTHENTICATED |
| C06 | 403 | FORBIDDEN |
| C07 | 404 | NOT_FOUND |
| C08 | 429 + Retry-After seconds | RATE_LIMITED + Duration |
| C09 | 429 + HTTP-date | RATE_LIMITED + duration theo Clock |
| C10 | 429 Retry-After invalid | RATE_LIMITED, Optional.empty |
| C11 | 500/503/504 | UPSTREAM_FAILURE + status thật |
| C12 | 204/302/307 | UNEXPECTED_STATUS; không follow |
| C13 | 200 + HTML | INVALID_RESPONSE |
| C14 | 200 + malformed JSON | INVALID_RESPONSE |
| C15 | 200 + trailing JSON tokens | INVALID_RESPONSE |
| C16 | 200 + ID không khớp | INVALID_RESPONSE |
| C17 | 200 thiếu `active` | INVALID_RESPONSE |
| C18 | 200 + `active=false` | Thành công, không phải not found |
| C19 | 200 + body 17 KiB | BODY_TOO_LARGE |
| C20 | 200 + Content-Length cắt | INCOMPLETE_BODY hoặc INVALID_RESPONSE |
| C21 | Slow headers | REQUEST_TIMEOUT |
| C22 | DNS fail | DNS_FAILURE/TRANSPORT_FAILURE |
| C23 | TCP refused | CONNECT_FAILURE/TRANSPORT_FAILURE |
| C24 | Controlled TCP connect blackhole | CONNECT_TIMEOUT |
| C25 | TLS cert invalid | TLS_FAILURE/TRANSPORT_FAILURE, fail closed |
| C26 | Caller interrupt | InterruptedException giữ semantics |
| C27 | 100 requests đồng thời | Không trộn ID/token |
| C28 | Cancel giữa body | Không leak stream/connection |
| C29 | 503 rồi 200, không retry policy | Chỉ một attempt, trả lỗi 503 |
| C30 | Proxy trả 407 | Có phân loại proxy, không coi origin 401 |

**Phân tầng:** C01–C19 có thể chạy nhanh mỗi PR; C20–C30 chạy trong controlled integration suite hoặc CI có network fixture. Không “đạt” C24 chỉ bằng test slow headers: hai timeout đó thuộc giai đoạn khác nhau.

## 22. Bài tập thiết kế: thêm retry mà không phá contract

Bản đầu không auto retry. Ở phần nâng cao, tạo `ProfileReaderWithRetry` bao ngoài `ProfileClient`, với chính sách minh họa:

- Chỉ retry phương thức GET đọc hồ sơ an toàn trong cùng một overall operation.
- Max attempts 2 hoặc 3 (theo SLO); có retry budget để tránh amplification.
- Retry connect/request timeout, HTTP 502/503/504 hoặc 429 theo policy đã phê duyệt.
- Không retry 400/401/403/404, INVALID_RESPONSE, BODY_TOO_LARGE, TLS_FAILURE hoặc cancellation.
- Nếu `Retry-After` lớn hơn remaining deadline, dừng; không ngủ vượt deadline.
- Có exponential backoff và jitter, không bỏ qua thời gian server yêu cầu.
- Ghi attempt-level metrics và operation-level result riêng.
- Đảm bảo response trước đó đã close trước attempt sau.

~~~text
overall deadline
     |
     v
Attempt 1 -> HTTP 503 + Retry-After: 1
     |
     v
remaining deadline >= server wait + next attempt budget ?
     |
     +-- No --> fail with UPSTREAM_FAILURE
     |
     +-- Yes -> bounded wait -> Attempt 2
                                    |
                                    +--> 200/Profile -> success
                                    +--> fail -> stop/budget decision
~~~

### Ví dụ điều kiện dừng

Operation còn 800 ms nhưng server trả `Retry-After: 3`. Đừng sleep 3 giây rồi retry. Trả RATE_LIMITED để caller quyết định UX/queue/backoff ở ngoài synchronous operation. **Không đặt token refresh và retry 429 ở cả adapter, gateway và controller** khiến một logical call sinh nhiều request không kiểm soát.

## 23. Bài tập bảo mật: xác thực, redirect và SSRF

Thử kiểm tra thêm các yêu cầu:

1. `ProfileClient` không chấp nhận origin do HTTP inbound caller tự nhập.
2. Base origin có userinfo, query, fragment hoặc path prefix ngoài contract phải bị từ chối.
3. Origin HTTP plaintext chỉ được dùng trên `127.0.0.1` làm fixture trong lab.
4. Mọi redirect (301/302/307/308) đều không được tự follow.
5. Header Authorization có Bearer token đúng scope của lời gọi.
6. Token CR/LF, blank hoặc bị thiếu phải fail trước network.
7. Log/trace không có token, raw profile body, user ID hoặc signed URL.
8. TLS server invalid certificate phải fail closed.
9. Nếu cần proxy, cấu hình riêng ProxySelector/Authenticator và không lẫn proxy 407 với origin 401.
10. Nếu ứng dụng phục vụ nhiều users, token supplier phải lấy đúng token theo context/caller; không chia sẻ mutable token state giữa requests.

### Vì sao redirect NEVER hợp lý ở bài này?

GET đọc profile có chứa Bearer token. Auto redirect sang một host khác có thể tạo rủi ro credential forwarding hoặc data exfiltration nếu không kiểm soát. Để học viên hiểu status mapping trước, bản đầu dùng `NEVER`. Nếu partner cần redirect nội bộ, mở một policy riêng chỉ follow destination allowlisted, không downgrade HTTPS → HTTP và có contract tests.

## 24. Bài tập về concurrent requests và connection reuse

Một service có thể nhận 100 profile lookup đồng thời. Đừng tạo 100 `HttpClient` hoặc một token mutable field dùng chung. Trong test:

1. Khởi động local fixture có nhiều profile IDs.
2. Tạo **một** `HttpClient`, **một** `ProfileClient`.
3. Chạy nhiều requests với các ID khác nhau bằng một executor giới hạn.
4. Server ghi path và request count, không ghi Bearer token thật.
5. Assert mỗi response `id` đúng ID request, không lẫn dữ liệu.
6. Đo latency p95/p99, lỗi và số in-flight operations.
7. Quan sát connection reuse qua server/OS metrics khi cần.
8. Nếu bật HTTP/2, đo `response.version()` và active streams; không suy từ builder.

### Một mẫu gọi đồng thời bằng ExecutorService

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

var pool = Executors.newFixedThreadPool(8);
try {
    List<Callable<Profile>> jobs = new ArrayList<>();

    for (int n = 0; n < 32; n++) {
        final String id = "p_" + n;
        jobs.add(() -> client.getProfile(id));
    }

    List<Future<Profile>> futures = pool.invokeAll(jobs);
    for (int n = 0; n < futures.size(); n++) {
        Profile p = futures.get(n).get();
        assertEquals("p_" + n, p.id());
    }
} finally {
    pool.shutdownNow();
}
~~~

Mã ở đây là test skeleton, giả định `client` là một `ProfileClient` đã được khởi tạo với fixture trả đúng ID cho mọi request. Không chạy trên partner production. Trong Java 17, pool được shutdown do test sở hữu; trong ứng dụng thật, dùng bounded executor/caller concurrency policy phù hợp và không tạo pool per request.

## 25. Rubric chấm bài và tiêu chí nghiệm thu

| Tiêu chí | Trọng số | Đạt nếu |
| --- | ---: | --- |
| Request contract | 15% | GET đúng URI/path/headers; Bearer token đúng |
| HTTP status mapping | 20% | Phân đúng 400/401/403/404/429/5xx/3xx |
| JSON validation | 15% | Parse đúng, phát hiện ID mismatch/field thiếu/invalid body |
| Transport error handling | 15% | Timeout/DNS/TLS/IO không biến thành HTTP status |
| Resource & timeout | 10% | Reuse HttpClient, close InputStream, bounded body |
| Security | 10% | Allowlist origin, validate ID, không leak token/PII, TLS fail closed |
| Tests & reproducibility | 10% | JUnit local server, CI deterministic, mock cleanup |
| Observability & explanation | 5% | Safe categories, operation/URI template, phân tích tradeoffs |
| **Tổng** | **100%** | Hoàn thành đầy đủ |

**Điều kiện bắt buộc trước khi nghiệm thu:** không có credential leak, không trả profile sai ID, không coi truncated/invalid body là thành công, không auto retry hoặc auto redirect ngoài policy, và không disable TLS verification. Một bài nhiều điểm nhưng vi phạm các điều kiện này phải sửa trước khi đưa vào ứng dụng.

### Những lỗi khiến bài không đạt

- `return null` cho mọi status ngoài 200.
- `catch (Exception)` rồi tạo Profile rỗng để “không crash”.
- Ghi full URL, token, JSON chứa PII vào log.
- Dùng `BodyHandlers.ofString()` với body không giới hạn kích thước mà không có policy.
- Không đóng `InputStream` khi 404 hoặc JSON invalid.
- Parse HTTP 500 thành `NOT_FOUND`.
- Tự retry 429 liên tục, bỏ qua Retry-After.
- Chấp nhận `../../admin` hoặc URL tùy ý từ người dùng.
- Dùng trust-all TLS để vượt qua certificate validation.
- Đặt test gọi URL production thay vì loopback fixture.

## 26. Quy trình tự thực hành trong một buổi học

Bài được chia thành các lượt nhỏ để học viên có thể chứng minh từng bước thay vì copy nguyên code và hy vọng chạy được.

### Lượt 1: Đọc contract, chưa viết network call

Ghi rõ method GET, path template, request headers, payload 200 và error statuses. Trả lời: nếu upstream trả `404` có phải client mất mạng không? Nếu nhận `200` nhưng ID khác request, có được dùng data không? Nếu `Retry-After=30` nhưng caller chỉ chờ 2 giây, phải làm gì?

**Kết quả nộp:** bảng request/response contract và bảng error mapping, có giải thích vì sao status/transport/decode là ba nhóm riêng.

### Lượt 2: Dựng cấu hình và DTO

Tạo `Profile.java`, `ProfileClientException.java`, cấu hình một shared `HttpClient` với timeout và `Redirect.NEVER`. Đảm bảo build bằng Java 17 và Jackson 2.15+, không có bất kỳ token hard-code production.

**Kết quả nộp:** mô tả resource ownership và lựa chọn DTO `Boolean active` để bắt field thiếu.

### Lượt 3: Viết getProfile

Validate ID trước network, build URI từ trusted origin, gắn Bearer token, GET, đọc status và body. Bảo vệ Content-Type, JSON, kích thước và ID matching. Đóng InputStream dù gặp lỗi.

**Kết quả nộp:** implementation đọc hồ sơ và unit/integration tests cho 200, 404, 429 và invalid JSON.

### Lượt 4: Thử lỗi mạng

Mô phỏng slow headers, TCP refused và truncated body. Phân biệt lỗi trước khi nhận HTTP status với lỗi sau headers. Tránh xác nhận sai rằng server accept rồi im lặng là connect timeout.

**Kết quả nộp:** test report gồm failure category, nhận được status hay chưa, dữ liệu có được publish không, và cleanup evidence.

### Lượt 5: Soát bảo mật

Dùng sentinel token, input `../admin`, URL có query và 302 Location giả. Kiểm tra token không được log, ID không đổi path và client không follow redirect ngoài policy.

**Kết quả nộp:** threat checklist và ít nhất ba security assertions.

### Lượt 6: Quan sát và báo cáo

Ghi metric/log category cho 200, 404, 429, 503, INVALID_RESPONSE và NETWORK_FAILURE. Đặt max concurrent calls và overall deadline theo SLO giả lập; không triển khai retry thực cho tới khi có policy và test budget.

**Kết quả nộp:** bản tổng kết câu hỏi “Mốc nào xác nhận success?” và “Làm sao biết migration/lab có regression?”.

### Lệnh chạy gợi ý tại project học viên

~~~bash
# Cần JDK 17+ và Maven project đã cấu hình JUnit 5.
java -version
mvn test

# Có thể chỉ chạy test class của bài, tùy Maven Surefire:
mvn -Dtest=ProfileClientTest test
~~~

Các lệnh trên dành cho người học trong project lab, **không** phải bước đã chạy để xác minh tài liệu hiện tại. Nếu dùng Gradle, bật `useJUnitPlatform()` và chạy `./gradlew test` trong môi trường tương ứng.

## 27. Các câu hỏi kiểm tra hiểu biết

1. `HttpClient` được tạo một lần hay mỗi request? Vì sao?
2. `HttpRequest` có mutable sau khi `build()` không?
3. Tại sao phải validate ID trước ghép vào URI?
4. Vì sao một ID chứa `/` hoặc `?` gây lỗi nếu nối raw?
5. `HttpClient.send()` có tự throw vì HTTP 404 không?
6. HTTP 401 upstream có luôn nghĩa người dùng của ứng dụng chưa đăng nhập không?
7. 404 khác TCP refused ở dữ liệu quan sát nào?
8. Tại sao HTTP 200 chưa đủ bảo đảm Profile hợp lệ?
9. `Content-Type=text/html` và HTTP 200 được xử lý thế nào?
10. Vì sao cần so response `id` với requested ID?
11. Tại sao DTO dùng `Boolean active` thay vì primitive `boolean`?
12. Nếu body > 16 KiB, client nên trả gì?
13. Giới hạn 16 KiB có tự ngăn slow-drip kéo dài không?
14. `ofInputStream()` có thể trả trước khi body đọc xong không?
15. Ai sở hữu InputStream và khi nào phải close?
16. `HttpConnectTimeoutException` và `HttpTimeoutException` liên quan thế nào?
17. TLS certificate invalid có thể sửa bằng cách disable verification không?
18. Parser `Retry-After` có thể nhận những định dạng gì?
19. Có thể auto retry GET trên mọi RuntimeException không?
20. Vì sao không retry 404?
21. Vì sao không ghi full URL hoặc Bearer token vào logs?
22. Một test status 200 có chứng minh proxy/TLS đúng không?
23. Làm thế nào biết test có gửi request khi ID không hợp lệ?
24. Vì sao curl ở laptop có thể khác Java trong Pod?
25. Nếu HTTP/2 được yêu cầu, làm sao xác minh protocol thực tế?
26. Gặp 503 rồi 200 tại fixture, client chưa có retry nên làm gì?
27. Caller interrupt nên được xử lý ra sao?
28. Khi nào được map NOT_FOUND sang Optional.empty?
29. Vì sao cần overall deadline ngoài request timeout khi stream body?
30. Những điều kiện nào khiến bài phải bị từ chối dù các unit tests khác pass?

**Đáp án gợi ý:** (1) Một client dùng lại để reuse connections. (2) Không, request bất biến sau build. (3) Chặn path/query manipulation và request sai. (4) Slash/query thay cấu trúc URI. (5) Không; status có trong HttpResponse. (6) Không, có thể là service token. (7) 404 có HTTP status, refused không. (8) Body/JSON/ID có thể sai hoặc bị cắt. (9) INVALID_RESPONSE. (10) Bảo vệ dữ liệu đúng hồ sơ. (11) Phân biệt false với null do thiếu. (12) BODY_TOO_LARGE. (13) Không; size không là deadline. (14) Có. (15) Caller của response stream, luôn close. (16) ConnectTimeout là subtype của HttpTimeout. (17) Không; phải sửa CA/SAN/SNI/mTLS. (18) Delta-seconds và HTTP-date. (19) Không. (20) Thường là permanent absence theo contract. (21) Bảo mật, privacy và cardinality. (22) Không; HTTP loopback fixture không kiểm TLS/proxy. (23) Assert request counter bằng 0. (24) Network path/proxy/truststore khác. (25) HttpResponse.version() và ALPN/server metrics. (26) Trả UPSTREAM_FAILURE ở attempt đầu. (27) Giữ interrupt semantics và cleanup. (28) Khi domain contract cho phép. (29) Stream có thể tiếp tục sau khi send trả headers. (30) Credential leak, sai hồ sơ, invalid/truncated body thành success, retry/redirect không được phép hoặc TLS bị disable.

## 28. Tự đánh giá kết quả và định hướng nâng cấp

### Mức hoàn thành cơ bản

Học viên đạt khi:

- Code Java 17 với JDK HttpClient có thể biên dịch trong project đã cấu hình dependency.
- Test 200 cho Profile đúng.
- 404 được nhận như status, map thành NOT_FOUND.
- 429 đọc Retry-After; 503 map UPSTREAM_FAILURE.
- ID invalid fail trước network.
- Invalid JSON, ID mismatch và body quá lớn đều fail.
- Token không bị log; response InputStream được đóng.

### Mức vận hành

Bổ sung test timeout, failed transport, TLS trust, slow-drip, cancellation và concurrent calls. Đo error category và overall duration. Chứng minh không phát retry khi không có policy, và khi nâng cấp retry thì vẫn giữ deadline.

### Mức production-ready

Thêm application-level deadline bao trùm body read, bounded concurrency/bulkhead, optional token refresh có giới hạn, Micrometer/OpenTelemetry instrumentation, certificate/proxy policy theo environment, contract validation nghiêm ngặt (type coercion/schema), canary/rollback và operational runbook. Phần này đòi hỏi integration tests trên connector/runtime thật và kiểm thử dưới tải; không thể chỉ dựa vào unit mocks.

### Mẫu báo cáo học viên

~~~text
Bài: Viết client đọc hồ sơ và ánh xạ lỗi bằng JDK HttpClient

Environment:
  Java version:
  Jackson/JUnit version:
  HTTP fixture:
  Test runtime:
  TLS/proxy test scope:

HTTP contract:
  Base origin policy:
  GET URI template:
  Headers:
  Successful Profile fields:
  Status-to-error mapping:

Implementation:
  Client lifetime/ownership:
  Response body lifetime/limit:
  Connect/request/overall timeout:
  Retry policy:
  Logging/redaction policy:

Validation:
  Tests passed:
  HTTP status cases:
  Network fault cases:
  Invalid data cases:
  Security assertions:
  Resource cleanup:
  Known gaps and follow-up:

Conclusion:
  Ready for lab demonstration / needs changes:
~~~

## 29. Tài liệu chính thức để tra cứu

- [Oracle JDK 17 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): builder, send, sendAsync, connectTimeout, redirect policy.
- [Oracle JDK 17 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): method, URI, headers, per-request timeout.
- [Oracle JDK 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofInputStream/ofString/ofFile.
- [Oracle JDK 17 — HttpResponse](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.html): statusCode, headers, body, version.
- [Oracle JDK 17 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): connect timeout classification.
- [Oracle JDK 17 — jdk.httpserver module](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/module-summary.html): local HTTP fixture.
- [Jackson — FasterXML jackson-databind](https://github.com/FasterXML/jackson-databind): ObjectMapper và Java record support.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): assertions, lifecycle, timeouts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, methods và Retry-After.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, Content-Length và incomplete bodies.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, framing và flow control khi mở rộng client.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): chặn untrusted URL/host.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): telemetry và thống nhất error categories.

**Ghi nhớ:** Một client đọc hồ sơ đáng tin cậy không chỉ gửi GET và parse JSON. Nó phải biết **khi nào có HTTP response**, map đúng 404/401/429/5xx, từ chối dữ liệu sai ID hoặc không hoàn chỉnh, giữ token và URI an toàn, giới hạn body, quản lý timeout/stream và có tests độc lập với Internet. `Profile` chỉ được trả về sau khi toàn bộ response được đọc và validate thành công; mọi lỗi khác phải có category rõ ràng để tầng ứng dụng quyết định xử lý.









