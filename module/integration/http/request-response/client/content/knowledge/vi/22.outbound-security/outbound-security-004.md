# Kiểm tra từng redirect thay vì chỉ kiểm tra URL ban đầu

Một HTTP client nhận URL từ người dùng để lấy ảnh, đọc webhook document, kiểm tra metadata hoặc tải tệp. Ứng dụng xác nhận URL đầu tiên là **https://files.partner.example**, rồi để thư viện tự đi theo **302 Location**. Nếu endpoint này chuyển sang **http://127.0.0.1:8080/admin**, một IP nội bộ hoặc cloud metadata service, client có thể truy cập tài nguyên không dành cho người dùng bên ngoài. Cùng một sai lầm có thể làm lộ **Authorization: Bearer ...**, cookie, header API key hay nội dung POST tới origin mới.

Trong bảo mật outbound HTTP, kiểm tra URL **chỉ một lần** không kiểm soát được chuỗi redirect. **Mỗi Location mới là một quyết định kết nối mới**: parse, xác minh scheme/host/port/path, chính sách credential, đích mạng và giới hạn hop/deadline, rồi mới cho phép transport gửi request.

Bài thuộc chương **Bảo mật đầu ra** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng đến thiết kế HTTP client Java tin cậy: URI, header, phương thức, phản hồi, authentication, timeout, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường. Trọng tâm ở đây là **kiểm tra từng redirect thay vì chỉ kiểm tra URL ban đầu**, nhất là khi dùng **JDK HttpClient**, **Spring RestClient/WebClient**, **OkHttp**, DNS, TLS và proxy.

Sau bài học, bạn có thể:

1. Phân biệt **301, 302, 303, 307, 308**, Location tương đối/tuyệt đối và thay đổi method/body.
2. Giải thích tại sao URL đầu hợp lệ vẫn có thể dẫn tới **SSRF, rò token, HTTPS downgrade hoặc mạng nội bộ**.
3. Áp chính sách **per-hop allowlist**, phân biệt origin, hostname, IP thực, proxy và trusted destination.
4. Nhận diện **userinfo, IP literal, IPv6, IDN, trailing dot, encoded path, scheme-relative URL, port**.
5. Hiểu **DNS rebinding/TOCTOU**, giới hạn của URL validation và cần thiết của egress controls.
6. Tắt automatic redirects và xử lý từng hop trong **JDK HttpClient, RestClient, WebClient và OkHttp**.
7. Giữ **Bearer token/cookies/client certificate** đúng phạm vi; không forward khi cross-origin.
8. Đặt số hops, loop detection, overall deadline, response limits và retry budget.
9. Kiểm thử redirects tới external origin, loopback/private IP, cross-scheme và credential leakage.

> **Phạm vi:** Java 17+, Spring Framework 6.x và các HTTP connectors tương thích. Redirect defaults/APIs có thể đổi theo phiên bản JDK, OkHttp, Reactor Netty và request factory. Các hostname example.com/example.net và IP tài liệu 203.0.113.20 chỉ minh họa. Địa chỉ nội bộ/metadata được nêu để mô tả rủi ro, không phải mục tiêu kiểm tra trên hệ thống không được phép. **Không dùng trust-all TLS trong production.**

## 1. Vấn đề cốt lõi: kiểm tra URL ban đầu không kiểm soát kết nối tiếp theo

~~~mermaid
flowchart TD
    A["User URL: https://files.partner.example/start"] --> B{"Validate initial URL"}
    B -->|Allowed| C["Client follows redirects automatically"]
    C --> D["302 Location: http://127.0.0.1:8080/admin"]
    D --> E["Client requests internal resource"]
    E --> F["SSRF / possible credential exposure"]
~~~

Application chỉ nhìn URL A khi quyết định, nhưng HTTP client/proxy tự tạo request B tới URL khác. **Loopback của máy backend** không phải loopback của người dùng; nó có thể chứa management endpoints, local services hoặc dữ liệu nhạy cảm.

Thiết kế an toàn:

~~~mermaid
flowchart TD
    A["Original URL"] --> B["Validate policy and network destination"]
    B -->|Reject| X["Fail closed; no request"]
    B -->|Allowed| C["Send one HTTP request: auto-redirect OFF"]
    C --> D{"Response is accepted redirect?"}
    D -->|No| Y["Handle final status/body"]
    D -->|Yes| E["Resolve Location against current URI"]
    E --> F["Validate new origin, credentials, network destination"]
    F -->|Reject| X
    F -->|Allowed| G{"Hop budget/deadline available?"}
    G -->|No| X
    G -->|Yes| B
~~~

**Nguyên tắc:** một redirect mới phải được đánh giá như một **outbound request mới**. Chuỗi có thể đổi scheme, hostname, port, route, TLS peer, proxy hoặc credential.

### 1.1. Location là dữ liệu từ peer, không phải một lệnh được tin vô điều kiện

~~~http
HTTP/1.1 302 Found
Location: https://files.partner.example/next
~~~

Ngay cả một host thuộc allowlist có thể có **open redirect**, bị compromise, cấu hình CDN sai hoặc trả Location khác nhau theo dữ liệu request. **Trusted initial host không tự làm mọi Location trở thành trusted input.**

### 1.2. Ba quyết định tin cậy riêng biệt

| Quyết định | Ví dụ | Tầng thực thi |
| --- | --- | --- |
| **URL/Origin** | Chỉ HTTPS tới api.example.com:443. | Trước request đầu và mỗi redirect. |
| **Network destination** | Không tới loopback/private/link-local/metadata IP. | DNS/connection/egress firewall/proxy. |
| **Credential** | Token API A chỉ được gửi tới A. | Trước khi tạo header cho mỗi hop. |

Chỉ kiểm tra một trong ba chưa đủ, đặc biệt khi DNS rebinding hoặc proxy có cơ chế phân giải hostname riêng.

## 2. HTTP redirect semantics: không phải mọi 3xx đều giống nhau

| Status | Ý nghĩa thông dụng | Method và body khi redirect |
| --- | --- | --- |
| **301 Moved Permanently** | Chuyển URL về lâu dài. | Một số client có behavior lịch sử chuyển POST sang GET. |
| **302 Found** | Chuyển hướng tạm thời. | Client có thể đổi POST thành GET theo behavior tương thích. |
| **303 See Other** | Xem kết quả tại URI khác. | Thường chuyển sang GET, HEAD giữ HEAD. |
| **307 Temporary Redirect** | Chuyển tạm nhưng giữ method/semantics. | POST/body có thể được gửi lại tới URL mới. |
| **308 Permanent Redirect** | Chuyển lâu dài và giữ method. | Tương tự 307 về replay method/body. |

**300 Multiple Choices** và **304 Not Modified** không có nghĩa phải tự follow giống 301/302/303/307/308. **201 Created** có thể kèm Location để chỉ tài nguyên vừa tạo nhưng không phải redirect. **305 Use Proxy** đã bị deprecated; không dùng nó làm hướng dẫn cấu hình proxy.

### 2.1. Location có nhiều dạng

Giả sử URI hiện tại:

~~~text
https://api.example.com/v1/items/42?view=brief
~~~

| Location | URI đích khi resolve | Rủi ro |
| --- | --- | --- |
| **/v1/items/43** | https://api.example.com/v1/items/43 | Route authorization. |
| **../images/42.png** | https://api.example.com/v1/images/42.png | Path sau resolve. |
| **?view=full** | Cùng path, query mới. | Query policy và signed URLs. |
| **https://cdn.example.net/x** | https://cdn.example.net/x | Cross-origin, token và IP mới. |
| **//cdn.example.net/x** | https://cdn.example.net/x | **Network-path reference** đổi host. |
| **http://api.example.com/x** | http://api.example.com/x | HTTPS downgrade. |
| **https://api.example.com:8443/x** | https://api.example.com:8443/x | Đổi port/đổi origin. |
| **#section** | URI có fragment mới. | Fragment không gửi lên HTTP. |

Không tự ghép chuỗi để xử lý Location. Dùng **URI.resolve** theo URI hiện tại rồi **kiểm tra đích đã resolve**. Cần hiểu path/query escaping và behavior của transport; không tự decode lặp nhiều lần.

### 2.2. Redirect không tự an toàn cho phương thức ghi

Với **GET/HEAD**, follow redirect thường dễ kiểm soát hơn về side effects. Với **POST/PUT/PATCH/DELETE**, cần hỏi:

1. Status giữ hay đổi HTTP method?
2. Request body có replay nguyên vẹn được không, hay là InputStream chỉ dùng một lần?
3. Đích mới có được phép nhận body chứa PII, payment data hoặc signed content?
4. Idempotency key có thực sự được server đích hỗ trợ không?
5. Server đầu đã xử lý request hay mất response trước khi client biết kết quả?
6. Chữ ký request có gắn host/path/body cần tạo lại cho đích mới không?

**Không tự replay POST qua 307/308** chỉ vì HTTP status chỉ dẫn giữ method. Một redirect loop chỉ hỗ trợ **GET/HEAD** là lựa chọn an toàn, dễ kiểm chứng nếu nghiệp vụ không cần redirect phương thức ghi.

## 3. Threat model: SSRF, rò credential và HTTPS downgrade

### 3.1. SSRF qua một redirect

~~~text
Initial URL: https://trusted-download.example/start
Response:    302 Location: http://127.0.0.1:8080/internal
Unsafe follow: request tới loopback của backend
~~~

Nếu service có quyền truy cập tài nguyên nội bộ mà người dùng không có, application bị biến thành **SSRF pivot**. Rủi ro gồm quản trị nội bộ, debug endpoints, API không yêu cầu xác thực mạng nội bộ và metadata của hạ tầng cloud.

### 3.2. SSRF nhiều hop và open redirect

~~~text
Hop 0: https://files.partner.example/start
Hop 1: https://redirect.partner.example/continue
Hop 2: https://short-link.example/next
Hop 3: http://169.254.169.254/...  [link-local metadata risk]
~~~

Ngay cả khi URL đầu hợp lệ, hop cuối có thể không an toàn. Với chính sách **same-origin**, chặn ngay khi origin đổi. Nếu contract cho phép CDN khác origin, destination phải thuộc **exact allowlist**, qua network checks và credential policy riêng; không kế thừa mức tin cậy của hop trước.

### 3.3. Lộ Authorization qua cross-origin

~~~text
GET https://api.example.com/private
Authorization: Bearer INVENTORY_ACCESS_TOKEN

302 Location: https://untrusted.example.org/collect

Nếu custom loop sao chép headers:
Authorization: Bearer INVENTORY_ACCESS_TOKEN  [leak]
~~~

Nhiều HTTP transports loại bỏ Authorization khi cross-origin redirect, nhưng behavior phụ thuộc thư viện, phiên bản, hooks và mã redirect tùy chỉnh. **Không dựa vào mặc định chưa kiểm chứng**. Token của API A không có quyền tự động gửi tới API B chỉ vì HTTP client đang dùng cùng connection pool.

### 3.4. Lộ POST body, API key và signed URL

**307/308** có thể phát lại POST body chứa dữ liệu cá nhân/tài chính sang host khác. Signed download URLs có thể chứa quyền truy cập trong query. **Không log Location/raw query**, Authorization, Cookie, X-API-Key hay request/response body nhạy cảm. Khi cross-origin, một redirect được phép **không đồng nghĩa** được forward các secrets.

### 3.5. HTTPS downgrade

Redirect từ **https://api.example.com** sang **http://api.example.com** thay cả scheme và origin. Chặn downgrade với dữ liệu nhạy cảm vì HTTP plaintext dễ bị đọc/sửa. Việc redirect cùng hostname **không làm HTTP an toàn**.

### 3.6. Đích nội mạng có nhiều biểu diễn

Không chỉ cấm 127.0.0.1; cần xét:

- IPv4/IPv6 **loopback**.
- **RFC1918 private IPv4** và **IPv6 ULA**.
- **IPv4/IPv6 link-local**, trong đó có metadata endpoints của cloud.
- Unspecified, multicast, reserved và các dải non-global.
- Hostname công khai được DNS trả về IP nội bộ.
- Aliases/DNS CNAME có kết quả cuối không an toàn.
- Proxy/egress gateway có thể truy cập vùng mạng mà app không trực tiếp truy cập.

Regex chặn mỗi chuỗi “127.” không giải quyết SSRF. Một **network destination policy** cần giải quyết IPv4/IPv6, DNS resolution, proxy và trust boundary của môi trường.

## 4. Chính sách URL: origin, hostname, port và path

Một **origin** trong HTTP được xác định bằng **scheme + host + effective port**. Nhiều hosts dùng cùng IP nhưng khác origin, certificate, scope, audience và tenant.

### 4.1. So sánh URL với origin cho phép

| URL | Cùng origin với https://api.example.com? | Lý do |
| --- | --- | --- |
| https://api.example.com/path | Có. | HTTPS và port mặc định. |
| https://api.example.com:443/path | Có theo effective port. | Explicit port 443. |
| http://api.example.com/path | **Không.** | Scheme khác. |
| https://api.example.com:8443/path | **Không.** | Port khác. |
| https://api.example.com.evil.test/path | **Không.** | Hostname giả bằng suffix. |
| https://api.example.com@evil.test/path | **Không.** | api.example.com là userinfo. |
| https://[::1]/path | **Không.** | IPv6 loopback. |

Không dùng **contains/startsWith/endsWith** trên URL/hostname thay allowlist exact origin. Chúng dễ chấp nhận hostname giả.

### 4.2. Parse URI rồi fail closed

Parse bằng **java.net.URI**, chỉ chấp nhận **HTTPS**, URI tuyệt đối/hierarchical, hostname rõ ràng, port hợp đồng và không có userinfo. Từ chối hostname null, fragment không mong đợi, scheme khác hoặc URL mơ hồ. So hostname với **exact allowlist** sau normalization; không tự double-decode percent-encoding, không tự đổi backslash thành slash và không đưa signed query vào logs.

### 4.3. IDN, Punycode và trailing dot

DNS hostnames có các dạng IDN Unicode/Punycode, chữ hoa và trailing dot. Validator và HTTP transport phải hiểu **cùng một tên**. Nếu API chỉ có hostname ASCII cố định, reject những aliases không được khai báo. Nếu hỗ trợ IDN, chọn quy trình IDNA normalization có test thay vì cắt rawAuthority thủ công khi URI.getHost() trả null.

### 4.4. Path authorization không được bỏ qua

Các đường dẫn **/public/../admin**, **%2e%2e**, **%2f**, **%5c** và double encoding có thể bị proxy/backend diễn giải khác Java URI. Nếu route là security boundary, kiểm tra **path sau resolve Location** theo semantics của server, reject encoded separators/dot segments mơ hồ và chỉ chấp nhận routes nghiệp vụ cần. **Same-origin không thay thế route authorization.**

## 5. DNS rebinding: URL đã hợp lệ vẫn có thể kết nối sai IP

Một vấn đề tinh vi là **time-of-check/time-of-use (TOCTOU)**: validator kiểm tra DNS một lần nhưng HTTP transport lại resolve vào thời điểm khác.

~~~mermaid
sequenceDiagram
    participant V as Validator
    participant D as DNS
    participant H as HTTP transport
    V->>D: Resolve allowed.example
    D-->>V: 203.0.113.20 (public)
    V->>V: Approve
    H->>D: Resolve allowed.example again
    D-->>H: 127.0.0.1
    H->>H: Connect internal address
~~~

Nếu chỉ pre-resolve bằng **InetAddress.getAllByName** để kiểm tra rồi để client resolve lại, **không có gì buộc nó dùng IP đã duyệt**. Một tên có thể có nhiều A/AAAA records, CNAME chain, IPv6 fallback và cache/proxy khác nhau.

### 5.1. Nguyên tắc bảo vệ DNS

- Áp address policy cho **mọi địa chỉ** có thể dùng, bao gồm IPv4 và IPv6.
- Từ chối loopback, private, link-local, non-global, metadata routes khi không có nghiệp vụ cho phép.
- Kiểm tra **địa chỉ thực tại lúc connection được mở** bằng resolver/connector phù hợp hoặc egress policy; không chỉ preflight DNS.
- Nếu pin một IP đã kiểm tra, **vẫn giữ URI hostname làm TLS SNI, hostname verification và HTTP authority**.
- Không coi việc đổi URL sang **https://IP** rồi đặt Host header là tương đương một HTTPS request đúng hostname.
- Với forward proxy/service mesh, cần kiểm tra đích tại **egress nơi resolve thực**, không chỉ socket từ app tới proxy.

### 5.2. Không phải mọi HttpClient đều hỗ trợ pin DNS giống nhau

**JDK HttpClient** tiêu chuẩn không cung cấp một API resolver injection phổ thông qua HttpClient.Builder. Pre-resolve trong application **không đủ** để chứng minh IP thật được kết nối đã duyệt. Một số transports khác có hooks resolver nhưng cần đảm bảo URI authority/TLS verification không bị thay.

Với hệ thống nhận URL không tin cậy, ưu tiên kết hợp **origin allowlist + outbound proxy/egress firewall**, chặn đích nội bộ/metadata và chỉ mở ports cần thiết. Nếu buộc gọi private service được duyệt, dùng allowlist chính xác theo service và network segmentation, không chặn mù mọi private IP.

### 5.3. DNS và redirect là hai ranh giới khác nhau

Một domain public có IP hợp lệ vẫn có thể nhận nhầm Bearer token nếu redirect sang đó; network policy **không thay credential policy**. Ngược lại, same-origin allowlist có thể bị DNS rebinding nếu host trả IP sai; origin policy **không thay network destination policy**. Cả ba cần được áp nhất quán.

## 6. Thiết kế redirect policy theo từng hop

Một outbound redirect handler an toàn cần xác định **policy trước khi tạo request** và **đánh giá lại sau mỗi Location**. Nên áp dụng fail-closed: nếu header Location thiếu, nhiều giá trị mâu thuẫn, URI không parse được, origin ngoài allowlist, budget hết hoặc body không replay được, **dừng thay vì thử đoán**.

### 6.1. Những bất biến phải giữ

| Bất biến | Mục đích |
| --- | --- |
| **No automatic redirect** hoặc pre-connect redirect hook đầy đủ. | Ứng dụng không bị bỏ qua bước kiểm tra. |
| **Validate initial URL AND each resolved Location.** | Không cấp quyền kế thừa qua chuỗi. |
| **Scheme/host/effective-port allowlist.** | Chặn cross-origin/downgrade. |
| **Network destination policy at actual connect.** | Chống DNS rebinding/SSRF vào private IP. |
| **Per-origin credential selection.** | Không copy Authorization/Cookie/API key sang host lạ. |
| **Max redirects + loop detection.** | Không chạy vô hạn, tránh giữ resources. |
| **Overall deadline + per-phase timeouts.** | Không nhân SLA lên theo số hops. |
| **No unsafe method/body replay.** | Không vô tình phát lại POST/PII. |
| **Bounded body and cleanup.** | Không giữ socket/RAM qua redirect loop. |
| **Status/error taxonomy.** | Phân biệt redirect rejection với HTTP 401/503. |

### 6.2. Một thuật toán kiểm tra

~~~text
current = initialUri
deadline = monotonicNow + totalBudget
visited = empty set

for hop = 0..maxRedirects:
    validate Uri syntax + exact URL origin/route policy
    enforce network destination/egress policy before connect
    select credentials ONLY for current approved origin
    ensure deadline remaining; apply per-hop timeouts
    send ONE request with automatic redirects disabled
    consume/discard previous response safely
    if response not a supported redirect: return final outcome
    validate exactly one nonempty Location header
    next = current.resolve(Location)
    validate next BEFORE sending anything to it
    if loop, hop limit, deadline or method-replay constraint fails: reject
    current = next
~~~

### 6.3. Vòng lặp và hop limit

~~~text
https://api.example.com/a  -> 302 /b
https://api.example.com/b  -> 302 /a
~~~

Một **visited set** có thể phát hiện URL lặp theo biểu diễn đã chọn; một **maxRedirects** hữu hạn vẫn cần thiết vì chuỗi có thể sinh query/path khác nhau vô hạn. Nếu chỉ so URL string, URLs có thể tương đương sau normalization; đừng cố dùng normalization làm security boundary khi backend hiểu URI khác nhau. Giới hạn hops **kể cả khi chưa phát hiện loop**.

### 6.4. Tổng ngân sách thời gian

~~~text
Overall deadline 5s
  Hop 0: DNS+connect 0.4s, response 0.2s
  Hop 1: TLS 0.3s, response 0.5s
  Hop 2: wait pool 0.4s, response 2.0s
  Total elapsed 3.8s; remaining 1.2s
~~~

Không được đặt timeout 5 giây cho **mỗi hop** rồi tuyên bố toàn operation có timeout 5 giây. Dùng thời gian đơn điệu **System.nanoTime** để tính remaining budget; bổ sung connect/read/pool acquisition timeouts của transport. Cancellation cần đóng/tiêu thụ response body và không khởi tạo hop mới sau deadline.

### 6.5. Retry và redirect là hai phép nhân khác nhau

Nếu có 5 redirects, mỗi hop retry thêm 2 lần, một logical operation có thể tạo tới **15 HTTP attempts**. Với nhiều tầng gateway đều retry, amplification còn tăng. Giới hạn **total attempts trên toàn logical operation**, không reset retry budget ở mỗi Location; tôn trọng backoff/jitter, Retry-After và idempotency.

## 7. JDK HttpClient: tắt auto-redirect, kiểm tra từng Location

JDK HttpClient cho phép khai báo rõ **HttpClient.Redirect.NEVER**. Khi đó ứng dụng nhận status 301/302/303/307/308 và có cơ hội kiểm tra **Location** trước khi gửi request tiếp theo.

Ví dụ sau chủ ý:

- Chỉ hỗ trợ **GET** và một HTTPS origin **api.example.com:443**.
- Không gửi request sang cross-origin, IP literal, scheme HTTP hoặc port khác.
- Loại bỏ body response ở mỗi hop bằng **BodyHandlers.discarding()** để không giữ kết nối bởi redirect body.
- Giới hạn **5 redirects**, phát hiện URL loop đơn giản và dùng **deadline tổng 5 giây**.
- Chỉ gắn Bearer token cho origin đã được chấp nhận.
- **Chưa giải quyết DNS rebinding** chỉ bằng code: deployment vẫn phải có egress enforcement.

### 7.1. Mã Java hoàn chỉnh

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class StrictRedirectGetClient {
    private static final String ALLOWED_HOST = "api.example.com";
    private static final int MAX_REDIRECTS = 5;
    private static final Duration TOTAL_BUDGET =
            Duration.ofSeconds(5);

    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public HttpResponse<Void> fetch(
            URI initial,
            String accessToken)
            throws IOException, InterruptedException {

        if (accessToken == null || accessToken.isBlank()) {
            throw new IllegalArgumentException("Missing token");
        }

        URI current = validateAllowedOrigin(initial);
        long deadline = System.nanoTime() + TOTAL_BUDGET.toNanos();
        Set<URI> visited = new HashSet<>();

        for (int hop = 0; hop <= MAX_REDIRECTS; hop++) {
            current = validateAllowedOrigin(current);
            if (!visited.add(current.normalize())) {
                throw new SecurityException("Redirect cycle");
            }

            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new HttpTimeoutException(
                        "Overall redirect deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(current)
                    .timeout(Duration.ofNanos(remaining))
                    .header("Accept", "application/json")
                    .header("Authorization", "Bearer " + accessToken)
                    .GET()
                    .build();

            HttpResponse<Void> response = http.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());

            int status = response.statusCode();
            if (!isFollowableRedirect(status)) {
                return response;
            }

            if (hop == MAX_REDIRECTS) {
                throw new SecurityException("Too many redirects");
            }

            List<String> locations =
                    response.headers().allValues("Location");
            if (locations.size() != 1
                    || locations.get(0).isBlank()) {
                throw new SecurityException(
                        "Missing or ambiguous Location");
            }

            URI next;
            try {
                next = current.resolve(
                        new URI(locations.get(0)));
            } catch (URISyntaxException | IllegalArgumentException ex) {
                throw new SecurityException(
                        "Malformed redirect Location", ex);
            }

            // Validate BEFORE the next transport request is built.
            current = validateAllowedOrigin(next);
        }

        throw new IllegalStateException("Unreachable redirect loop");
    }

    static boolean isFollowableRedirect(int status) {
        return status == 301 || status == 302 || status == 303
                || status == 307 || status == 308;
    }

    static URI validateAllowedOrigin(URI uri) {
        if (uri == null
                || !uri.isAbsolute()
                || uri.isOpaque()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || !ALLOWED_HOST.equalsIgnoreCase(uri.getHost())
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new SecurityException(
                    "Redirect destination denied");
        }
        return uri;
    }
}
~~~

### 7.2. Những gì ví dụ thực sự bảo đảm

**validateAllowedOrigin** so sánh URI scheme, hostname đã parse, effective port và chặn userinfo/fragment. Nó sẽ từ chối **https://api.example.com.evil.test**, **https://api.example.com@evil.test**, HTTP downgrade và port 8443. Cùng một token được gắn vào mỗi request vì **mọi hop được giữ trong cùng origin**. Nếu hợp đồng cho phép redirect sang CDN, cần tách credential policy: **không copy Bearer của API sang CDN**.

Mã **chỉ minh họa redirect handling cho GET**. Dùng **BodyHandlers.discarding()** nghĩa là body response cuối cũng bị bỏ; khi triển khai API thực cần một bộ xử lý final response **có giới hạn kích thước** và parse DTO đúng contract. Nếu dùng **ofString()** cho body chưa được kiểm soát, server có thể gửi dữ liệu rất lớn gây memory pressure. Không thay đổi body handler mà quên đảm bảo response body của **mọi redirect hop** được tiêu thụ hoặc đóng.

### 7.3. Những gì ví dụ chưa bảo đảm

- **Chưa pin IP sau DNS check**, do đó cần egress policy nếu hostname hoặc DNS không tin cậy.
- **Chưa giới hạn route/path** trong cùng origin; thêm allowlist paths nếu API có admin endpoints.
- **Chưa triển khai OAuth TokenProvider**; accessToken phải đến từ provider có expiry/audience/scope đúng.
- **Chưa xử lý POST/PUT/PATCH**, vì chuyển hướng có thể replay body/side effects.
- **Chưa phân biệt retry với redirect**; client có thể có retry/connection behavior riêng theo implementation.
- **Chưa xử lý cookie store**; nếu bật cookie management cần kiểm tra Domain/Path/SameSite theo ngữ cảnh phù hợp.
- **Chưa đo DNS/connect/TLS/pool timeouts** riêng trong overall deadline.

Nếu cần truy cập URL hoàn toàn do người dùng nhập, chính sách **single exact origin** có thể không đáp ứng nghiệp vụ. Đó là một tín hiệu nên xây **fetcher cô lập hoặc outbound gateway** với network rules, allowlist theo đối tác và credential separation, thay vì mở policy thành “mọi HTTPS domain đều hợp lệ”.

### 7.4. Tại sao validate trước mỗi request, không chỉ sau response?

Trong code, hàm validate được gọi ngay khi nhận initial URI, ngay sau resolve Location, **và ở đầu vòng lặp**. Việc lặp lại check không thay thế network enforcement nhưng làm invariant rõ: **không request nào được tạo cho URI chưa qua policy**. Nếu logic trong tương lai thêm redirect source khác hoặc sửa current URI giữa các bước, kiểm tra ngay trước request giảm nguy cơ bỏ qua.

### 7.5. Dừng khi Location bất thường

~~~http
HTTP/1.1 302 Found
Location: https://api.example.com/a
Location: https://evil.test/b
~~~

Với nhiều Location mâu thuẫn, client không nên tự đoán lấy giá trị đầu hay cuối. Chính sách minh họa **chỉ chấp nhận một giá trị**. Nếu response body chứa HTML/JavaScript tự redirect hoặc meta refresh, HTTP client không nên tự trình duyệt/thi hành nội dung đó. Với web scraping có headless browser, bài toán trust và egress phải đánh giá riêng cho **navigation của trình duyệt**.

## 8. Spring RestClient/RestTemplate: kiểm soát transport nền

Spring RestClient có thể chạy trên các request factories khác nhau. **Redirect behavior thường thuộc HTTP transport/request factory**, không phải một quy tắc toàn cục cố định của Spring. Một interceptor của RestClient có thể chỉ thấy request logic ban đầu nếu transport tự xử lý redirects bên dưới.

### 8.1. Tắt auto redirect bằng JDK request factory

~~~java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient client = RestClient.builder()
        .requestFactory(
                new JdkClientHttpRequestFactory(transport))
        .build();
~~~

Đây là cách **chủ động chọn transport cụ thể** thay vì dựa vào default request factory có thể thay đổi khi classpath có HttpComponents/Jetty khác. Với Spring RestTemplate cũng có thể dùng **JdkClientHttpRequestFactory** nếu phiên bản/framework hỗ trợ.

### 8.2. Đọc 3xx để kiểm tra Location

~~~java
import java.net.URI;
import org.springframework.http.ResponseEntity;

URI target = URI.create(
        "https://api.example.com/v1/items/42");

// Chỉ chạy SAU khi target đã qua validation.
ResponseEntity<Void> response = client.get()
        .uri(target)
        .retrieve()
        .toBodilessEntity();

int status = response.getStatusCode().value();
URI location = response.getHeaders().getLocation();

if (StrictRedirectGetClient.isFollowableRedirect(status)) {
    if (location == null) {
        throw new SecurityException("Missing Location");
    }
    URI next = target.resolve(location);
    StrictRedirectGetClient.validateAllowedOrigin(next);
    // Chỉ sau đó mới có thể phát request kế tiếp.
}
~~~

Đoạn này chỉ minh họa **một hop**, không phải vòng lặp hoàn chỉnh. Tầng application còn phải xét multiple Location, visited set, max hops, overall deadline, method/body, API status handling và credential scope. **RestClient.retrieve()** mặc định xử lý error 4xx/5xx theo status handlers; 3xx có thể được trả để code kiểm tra, nhưng **hãy test behavior thực tế với request factory đã chọn**.

### 8.3. Không “giải quyết” bằng status handler chạy sau auto follow

Nếu transport đã đi theo Location và gửi request tới đích không tin cậy, việc RestClient status handler phát hiện response cuối là 403/503 đã **quá muộn để ngăn SSRF**. Muốn kiểm soát origin phải chặn **trước network request của từng hop**, không chỉ kiểm tra status cuối.

## 9. Spring WebClient/Reactor Netty: kiểm tra từng hop trước subscribe

Với **WebClient**, redirect thường được xử lý ở Reactor Netty **HttpClient**. Một **ExchangeFilterFunction** viết ở tầng WebClient có thể không được gọi lại cho mỗi redirect nếu transport xử lý chúng ở tầng thấp. Vì vậy, khi cần strict policy, chọn transport **followRedirect(false)** rồi điều phối từng hop trong reactive pipeline.

### 9.1. Cấu hình WebClient không tự follow

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

**followRedirect(false)** biểu thị không tự tạo request theo Location ở Reactor Netty. Kiểm tra các request filters, proxy và retry operators khác để chắc không có một lớp khác tự follow. Đừng chỉ gắn một filter trước request đầu rồi cho transport tự động redirect với hy vọng filter luôn nhìn thấy mọi hop.

### 9.2. Reactive redirect loop với response cleanup

Đoạn sau minh họa một service dùng cùng chính sách **same-origin** ở ví dụ JDK, với các types/field được khai báo riêng:

~~~java
import java.net.URI;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.time.Duration;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;

final class RedirectingCatalogWebClient {
    private final WebClient client;

    RedirectingCatalogWebClient(WebClient client) {
        this.client = client; // connector: followRedirect(false)
    }

    Mono<String> get(URI start, String accessToken) {
        return Mono.defer(() ->
                oneHop(start, accessToken, 0, new HashSet<>()))
                .timeout(Duration.ofSeconds(5));
    }

    private Mono<String> oneHop(
            URI uri, String token, int hops, Set<URI> seen) {
        return Mono.defer(() -> {
            URI target =
                    StrictRedirectGetClient.validateAllowedOrigin(uri);
            if (!seen.add(target.normalize())) {
                return Mono.error(
                        new SecurityException("Redirect cycle"));
            }

            return client.get()
                    .uri(target)
                    .headers(h -> h.setBearerAuth(token))
                    .exchangeToMono(response -> handle(
                            response, target, token, hops, seen));
        });
    }

    private Mono<String> handle(
            ClientResponse response,
            URI current,
            String token,
            int hops,
            Set<URI> seen) {
        int code = response.statusCode().value();
        if (!StrictRedirectGetClient
                .isFollowableRedirect(code)) {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(String.class);
            }
            return response.createException()
                    .flatMap(Mono::error);
        }

        List<String> values = response.headers()
                .asHttpHeaders().get("Location");
        if (values == null || values.size() != 1
                || values.get(0).isBlank()) {
            return response.releaseBody().then(
                    Mono.error(new SecurityException(
                            "Missing or ambiguous Location")));
        }
        if (hops >= 5) {
            return response.releaseBody().then(
                    Mono.error(new SecurityException(
                            "Too many redirects")));
        }

        URI next;
        try {
            next = StrictRedirectGetClient.validateAllowedOrigin(
                    current.resolve(URI.create(values.get(0))));
        } catch (IllegalArgumentException | SecurityException ex) {
            return response.releaseBody()
                    .then(Mono.error(ex));
        }

        return response.releaseBody()
                .then(oneHop(next, token, hops + 1, seen));
    }
}
~~~

**Lưu ý cách chạy:** Một subscription tới **get(...)** tạo **HashSet riêng** nhờ **Mono.defer**, tránh chia sẻ mutable visited set giữa các subscribers. **releaseBody()** được chờ hoàn tất trước khi gửi hop mới. Toàn chuỗi có **timeout 5 giây đặt ngoài** và không có auto redirect của transport.

### 9.3. Ranh giới ví dụ WebClient

- **bodyToMono(String.class)** chỉ phù hợp với response có giới hạn kích thước; dùng decoder maxInMemorySize hoặc cơ chế streaming có kiểm soát.
- **Same-origin validator** không thay thế DNS rebinding/egress controls.
- **Bearer token** chỉ được gắn lại vì mọi hop giữ đúng một origin. Với multi-origin cần token provider theo từng origin và có thể bỏ Authorization.
- **HTTP 4xx/5xx** được chuyển thành exception bằng createException(), còn **redirect rejection** là local SecurityException; metrics cần phân biệt.
- **Mono.timeout** là overall deadline cho publisher này, không thay connect/pool/handshake/read timeouts chi tiết.
- **HTTP 301/302/303/307/308** đều được xử lý dưới GET; không sao chép mẫu để tự redirect POST.

Khi dùng **Spring HTTP Interface** xây từ **WebClientAdapter**, proxy thừa hưởng WebClient connector và filters nền. Một interface method không tự bảo đảm per-hop redirect validation. **Không triển khai lại URL validation chỉ ở HTTP Interface annotation** trong khi connector vẫn follow mặc định.

### 9.4. Có nên dùng Reactor Netty followRedirect callback?

Reactor Netty có APIs điều chỉnh redirect behavior và callback theo phiên bản. Chúng có thể cho phép kiểm tra trước khi follow ở tầng transport. Nhưng muốn dùng chúng làm **security boundary**, phải chứng minh callback thực thi:

1. Cho **mọi Location**, kể cả relative, scheme-relative và nhiều hops.
2. **Trước khi mở socket** tới đích mới.
3. Với chính xác hostname/port/scheme mà transport sẽ sử dụng.
4. Trước khi copy Authorization/Cookie/headers nhạy cảm.
5. Cùng DNS/proxy/egress policy và method/body replay rules.

Nếu không chứng minh được những thuộc tính này, **tắt auto-follow và tự điều phối từng hop** dễ kiểm tra hơn. Callback ở tầng application sau khi request đã đi không đủ ngăn SSRF.

## 10. OkHttp: application interceptor, redirects và response lifecycle

OkHttp có automatic follow-up behavior và phân biệt **application interceptors** với **network interceptors**. Không giả định interceptor ứng dụng chạy trước **mọi redirected network exchange** theo cách đủ mạnh làm access-control gate.

### 10.1. Cấu hình không tự follow

~~~java
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

OkHttpClient client = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(4, TimeUnit.SECONDS)
        .callTimeout(6, TimeUnit.SECONDS)
        .build();
~~~

Các options follow là lựa chọn rõ ràng cho client cần **manual redirect policy**. **callTimeout** áp cho mỗi **Call** mà OkHttp xử lý; nếu ứng dụng tự tạo Call mới cho mỗi hop, một callTimeout 6 giây trên từng hop **không tự trở thành deadline 6 giây cho cả chuỗi**.

### 10.2. Mỗi hop phải đóng Response

~~~java
import java.net.URI;
import okhttp3.Request;
import okhttp3.Response;

URI current = StrictRedirectGetClient.validateAllowedOrigin(
        URI.create("https://api.example.com/v1/items"));

Request request = new Request.Builder()
        .url(current.toString())
        .header("Authorization", "Bearer " + accessToken)
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    int status = response.code();
    String location = response.header("Location");

    if (StrictRedirectGetClient.isFollowableRedirect(status)) {
        if (location == null || location.isBlank()) {
            throw new SecurityException("Missing Location");
        }

        // Resolve against the ACTUAL current URL, not original URL.
        URI next = current.resolve(URI.create(location));
        StrictRedirectGetClient.validateAllowedOrigin(next);

        // Sau khi try block đóng Response, mới mở Call tiếp
        // trong vòng lặp có max hops, visited set và deadline.
    }
}
~~~

Đây chỉ là một hop, chưa phải method hoàn chỉnh. Lợi ích là **try-with-resources** đóng response body/connection handling khi rời block, không giữ response trước trong lúc mở hop mới. Nếu redirect body rất lớn, cân nhắc chính sách đóng/discard và khả năng tái sử dụng connection theo OkHttp semantics.

### 10.3. Không copy headers vô điều kiện

Một request mới không nên được tạo bằng cách clone toàn bộ headers của request cũ nếu origin có thể đổi. Đặc biệt với:

- **Authorization** của OAuth/resource server.
- **Cookie**, session token, API keys trong custom headers.
- **Proxy-Authorization** (dành cho proxy, không phải origin).
- **Host** header hoặc chữ ký request gắn hostname.
- **Idempotency-Key** và body nghiệp vụ khi method không được phép replay.

Nếu cho redirect sang CDN allowlisted, thường chỉ chuyển những headers cần thiết như Accept; dùng **credential cấp riêng cho CDN hoặc signed URL** theo contract. Không gửi token của inventory API sang object storage.

### 10.4. OkHttp EventListener không thay URL authorization

OkHttp **EventListener** hữu ích để đo DNS, connect, TLS, response headers và connection reuse. Nhưng một callback đo network events **sau khi connection đã bắt đầu** không phải nơi thích hợp để quyết định “được kết nối hay không”. Authorization check phải thực thi **trước Call** hoặc tại một network egress enforcement point thực sự.

## 11. Authorization, cookies, signed URLs và redirect boundaries

Không đủ để chỉ kiểm tra đích có HTTPS. **Mỗi credential có phạm vi gửi riêng**, và redirect có thể chuyển request ra ngoài phạm vi đó.

### 11.1. Ma trận xử lý credential theo destination

| Credential/header | Same-origin redirect được phép | Cross-origin redirect được allowlist |
| --- | --- | --- |
| **Authorization: Bearer** | Có thể gắn nếu token vẫn đúng audience/scope và route. | **Không forward token gốc**; chọn token riêng nếu API B yêu cầu. |
| **Cookie** | Cookie jar kiểm tra Domain/Path/Secure theo policy. | Không copy Cookie header thủ công; xem security contract. |
| **X-API-Key** | Chỉ trong origin và operation được phép. | Không copy key của API A sang B. |
| **Proxy-Authorization** | Tách biệt proxy authentication. | Không dùng như origin header. |
| **Idempotency-Key** | Chỉ theo operation và server contract. | Không cho rằng server mới hiểu hoặc có chung phạm vi khóa. |
| **Request signature / MAC** | Có thể cần ký lại nếu path/query đổi. | Phải xác minh credential và canonical request của origin mới. |
| **Signed URL query** | Truyền theo URL được cấp, kiểm soát logging. | Chỉ theo hợp đồng signed redirect; xem cả URL mới là bearer-like secret. |

### 11.2. Một access token có audience không đổi theo redirect

~~~text
Client token:
  audience = inventory-api
  scope = inventory.read

Hop 0: https://inventory.example.com/v1/products/A
Hop 1: https://cdn.example.net/assets/A
~~~

Chỉ vì **Hop 0** trả 302, token inventory-api không trở thành credential hợp lệ cho CDN. Nếu CDN dùng **signed URL** cho phép tải, request tới CDN thường **không cần** Authorization của inventory; việc copy token chỉ tạo rủi ro.

Một chính sách chỉ cho **same-origin** có thể giúp tránh cross-origin credential leak nhưng **không tự loại bỏ lộ token qua logs/proxy** hoặc authorization theo route. Phải có redaction và token scope checks.

### 11.3. Token trong query nhạy cảm ngay cả khi không có Authorization

~~~text
Location:
  https://cdn.example.net/download?signature=...&expires=...
~~~

Signed URL là một bearer capability trong thời gian hiệu lực. Đừng đưa full URL vào metrics labels, error messages, tracing spans hoặc debug tickets. Có thể log **hostname**, **route template**, **redirect hop index**, **HTTP status**, **policy decision** và một correlation ID không chứa secret.

### 11.4. Cookies không tự an toàn khi cross-origin

Cookie jar chuẩn có cơ chế Domain/Path/Secure, nhưng **copy nguyên Cookie header** trong custom redirect loop có thể bypass các cơ chế đó. Ngay cả một cookie được chấp nhận theo domain rộng cũng cần đánh giá nghiệp vụ multi-tenant và CSRF/session security. Với server-to-server HTTP clients, thường có thể **không bật cookie jar** nếu chỉ dùng Bearer.

### 11.5. Credential source không phải response Location

**TokenProvider** phải lấy token theo registration/origin/tenant/operation đã được tin cậy. Không chọn một token chỉ vì Location host chứa một chuỗi bất kỳ hoặc HTTP response yêu cầu scope mới. Đích mới từ redirect là **input chưa tin cậy**; không tự nâng quyền, làm OAuth on-behalf-of hoặc gửi refresh token cho nó.

### 11.6. Header Host, TLS SNI và mTLS

Khi URL đổi host:

- HTTP/1.1 **Host** hoặc HTTP/2 **:authority** phải phản ánh đích được cho phép.
- TLS **SNI/hostname verification** phải xác minh chứng chỉ của host đó.
- Nếu client dùng **mTLS certificate**, việc gửi cùng certificate sang origin khác có thể bộc lộ danh tính dịch vụ và vi phạm trust contract.
- Không đổi URI sang IP rồi tự override Host để né certificate validation.

Nếu có nhiều origins với mTLS/certificate policies khác nhau, dùng **HTTP clients/connectors riêng** để tránh chia sẻ credentials/trust store sai.

## 12. Proxy, DNS, TLS và các hop ẩn trong mạng

Ứng dụng có thể chỉ biết mình đang gọi một HTTPS URI, nhưng thực tế request đi qua:

~~~text
Application HTTP client
  -> local sidecar/service mesh (optional)
  -> corporate forward proxy / CONNECT (optional)
  -> egress gateway / firewall
  -> CDN / public reverse proxy
  -> backend resource API
~~~

### 12.1. HTTP CONNECT khác HTTP Location redirect

Một forward proxy thường nhận:

~~~http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443
~~~

Sau khi proxy tạo tunnel, TLS tới origin có thể diễn ra bên trong. **CONNECT không phải 301/302 Location redirect**. Tuy vậy, proxy có thể tự resolve hostname và mở socket tới mạng mà app không có quyền thấy. Nếu muốn chặn SSRF ở IP đích, egress proxy phải có **policy destination của chính nó**.

### 12.2. TLS interception tạo một peer khác

Với proxy giải mã TLS, app có thể đang bắt tay TLS tới proxy, còn proxy tạo một TLS connection mới tới origin. Do đó cần xét cả hai chặng: trust store, hostname verification, SNI, ALPN, Authorization redaction và origin routing. Không sử dụng trust-all certificate hoặc tắt hostname verification để “chữa” redirect rejection.

### 12.3. DNS rebinding sau proxy

Một application validator có thể thấy public DNS answer, nhưng proxy dùng resolver riêng và nhận private IP. Không thể dựa hoàn toàn vào pre-resolve tại app. Cấu hình **proxy egress allowlist** chặn IP/port nội bộ và cloud metadata, đồng thời có logs policy rejection để vận hành truy vết.

### 12.4. Reverse proxy có thể thêm redirect

Một ingress có thể trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.com/v2/items/42
~~~

Đây là một Location mới, phải được kiểm tra path/route và deadline dù hostname giữ nguyên. Nếu reverse proxy gửi **http://** vì X-Forwarded-Proto cấu hình sai, client nhạy cảm nên **chặn downgrade** và sửa cấu hình proxy, không tự cho phép HTTP plaintext.

### 12.5. Không tin Forwarded/X-Forwarded-Host từ internet

Nếu redirect URL được server xây từ **Forwarded** hoặc **X-Forwarded-Host** do người dùng điều khiển mà không sanitize, Location có thể trỏ tới host attacker. Đây là một nguồn **open redirect**. Gateway chỉ nên tin forwarded headers từ các proxies đã được xác thực và có chính sách replace/sanitize.

## 13. Redirect budget và quản lý tài nguyên

### 13.1. Tách số hops, số attempts và thời gian

Ba giới hạn độc lập:

| Giới hạn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Max redirects** | Số Location được follow. | 5 hops. |
| **Max HTTP attempts** | Bao gồm retries/network attempts. | 8 attempts tổng. |
| **Overall deadline** | Tổng wall-clock duration của operation. | 5 giây. |

Với max redirects 5 và retry 3 attempts cho mỗi hop, số HTTP attempts có thể lớn hơn nhiều hơn max redirects. **Không reset attempts/deadline** ở mỗi Location. Mỗi hop cũng có **connect, TLS, response, read, pool acquisition** limits và phải cleanup response.

### 13.2. Redirect loop không cần quay lại cùng URL nguyên văn

~~~text
https://api.example.com/a?n=1
  -> https://api.example.com/a?n=2
  -> https://api.example.com/a?n=3
  -> ...
~~~

Visited-set đơn giản không phát hiện chuỗi có query thay đổi liên tục. Cần **max hops hữu hạn**, giới hạn query/Location length theo contract, overall deadline và quy tắc URI parsing. Đừng tự lược bỏ query để detect loop nếu query là một phần identity cần thiết; dùng hop limit làm chốt an toàn.

### 13.3. Redirect response body cũng phải được xử lý

Server có thể gửi body cho 301/302. Nếu client đọc headers rồi bỏ response mà không release/close body, pool connections có thể bị giữ. Với JDK **BodyHandlers.discarding()**, WebClient **ClientResponse.releaseBody()**, OkHttp **try-with-resources Response**, cần đảm bảo body lifecycle đúng.

**Đọc toàn bộ redirect body vào String** có thể gây memory pressure nếu server độc hại phát body lớn; hãy bỏ qua hoặc đặt bound. Với HTTP/2, đóng stream có thể có tác động lên connection reuse; quan sát transport theo thư viện, không khẳng định mọi close đều tái sử dụng được socket.

### 13.4. Cancellation và POST side effects

Khi caller hết deadline ở hop 2, cancellation có thể ngừng đọc response và đóng stream, nhưng request POST ở hop trước có thể đã được server thực thi. Không coi timeout/cancel là rollback; với giao dịch ghi cần idempotency key được server hỗ trợ và reconciliation.

### 13.5. Redirect caching và permanent redirects

**301/308** có thể được cache theo HTTP caching semantics khi điều kiện phù hợp. Nếu HTTP client/proxy dùng cache redirect, một request sau này có thể **đi thẳng tới destination đã cache** mà application chỉ kiểm tra URL ban đầu. Bảo đảm điểm kiểm soát áp cho **đích mạng cuối kể cả khi Location được lấy từ cache**; review HTTP cache configuration và allowlist changes.

## 14. Error taxonomy và observability của redirect

Redirect **bị policy chặn** không giống response status do upstream trả hoặc lỗi TLS. Nên ghi một failure kind ổn định, không gộp tất cả thành HTTP 503.

| Failure kind | Tầng phát sinh | HTTP response có thể đã nhận? | Hướng xử lý |
| --- | --- | --- | --- |
| **redirect_origin_denied** | Application URL policy | Có thể đã nhận 301/302 từ hop trước. | Fail closed, không gọi next. |
| **redirect_scheme_downgrade** | URL policy | Có thể có 3xx. | Chặn HTTPS → HTTP. |
| **redirect_unsafe_method** | Method/body policy | Có 307/308. | Không phát lại body ghi thiếu contract. |
| **redirect_location_invalid** | Header/URI parser | Có 3xx. | Chặn header rỗng/đa nghĩa/URI lỗi. |
| **redirect_loop** | Application policy | Có nhiều 3xx. | Dừng, không retry mãi. |
| **redirect_hop_budget_exhausted** | Application policy | Có nhiều 3xx. | Dừng, kiểm tra upstream redirect config. |
| **network_destination_denied** | Resolver/egress | Có thể chưa có HTTP request. | Chặn socket tới IP không được phép. |
| **dns_resolution_failure** | DNS transport | Không nhất thiết. | Phân loại DNS; không coi là 503. |
| **tls_certificate_failure** | TLS | Chưa có HTTP response cho hop đó. | Sửa trust/hostname/cert, không trust-all. |
| **proxy_auth_407** | Forward proxy | Có HTTP response của proxy. | Sửa Proxy-Authorization, không refresh Bearer API. |
| **upstream_3xx** | HTTP response | Có. | Chỉ follow khi policy cho phép. |
| **upstream_4xx_5xx** | HTTP response | Có. | Xử lý status và Retry-After theo contract. |
| **overall_deadline_exhausted** | Orchestration | Có thể đã qua nhiều hops. | Cancel, cleanup, không tạo hop mới. |

### 14.1. Metrics nên theo dõi

~~~text
outbound_operation = catalog.getProduct
origin_group = catalog
redirect_hops = 2
redirect_result = allowed_or_denied
deny_reason = cross_origin
last_http_status = 302
network_request_to_denied_origin = false
elapsed_ms = 410
~~~

Đây là **mô hình nhãn minh họa**, không phải metric names mặc định của Micrometer. Tránh dùng raw Location/URL query, product IDs, email, Authorization hoặc API key làm labels vì cardinality cao và có thể lộ secrets.

### 14.2. Tracing theo logical operation và hops

Một GET có ba hops là **một logical operation nhưng ba HTTP exchanges**; nếu hop cuối thất bại, trace nên ghi route/scheme/host đã sanitize, status từng hop, thời gian DNS/TLS, retry attempts và reason rejection. Không log query chứa signed token, nội dung POST body hoặc cookie.

Nếu redirect bị từ chối **trước khi connect**, metric phải ghi **zero network attempts tới đích bị từ chối**. Điều này là bằng chứng mạnh hơn việc chỉ assert exception.

### 14.3. Không tự retry policy rejection

Một **SecurityException** vì redirect tới private IP hoặc host khác không phải transient 503. **Không đưa vào Retry.filter** dựa trên mọi RuntimeException; retry lập tức chỉ khiến ứng dụng lặp lại cùng request bị chặn. Circuit breaker dành cho health upstream cũng không nên tính mọi local policy rejection thành lỗi của downstream.

### 14.4. Alert từ redirect chain bất thường

Các dấu hiệu đáng điều tra:

- Redirect denial tăng đột ngột sau một deploy/upstream CDN migration.
- Nhiều Location nhắm tới loopback/link-local/private addresses.
- Một origin tạo quá nhiều hops hoặc vòng lặp.
- HTTP → HTTPS canonicalization bất ngờ chuyển thành **HTTPS → HTTP**.
- Redirect sang host khác đúng lúc OAuth token đang được gửi.
- Tỷ lệ signed URLs trong logs tăng (phải kiểm tra bằng redaction-safe audit).

Alert nên đủ để đội vận hành tái dựng đường đi **mà không công khai full sensitive URL**. Có thể lưu bản ghi kiểm toán bảo mật riêng với quyền truy cập hạn chế khi chính sách tổ chức cho phép.

## 15. Unit test chính sách URL mà không gửi network request

Các phép thử nhanh nhất là kiểm tra **validator thuần** với các URI có chủ đích. Không cần DNS hoặc TLS cho những trường hợp sai scheme/host/port/userinfo.

### 15.1. JUnit 5: test strict origin policy

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import org.junit.jupiter.api.Test;

class StrictRedirectOriginPolicyTest {

    @Test
    void allowsExactHttpsOriginOnly() {
        assertDoesNotThrow(() ->
                StrictRedirectGetClient.validateAllowedOrigin(
                        URI.create("https://api.example.com/v1/items")));
        assertDoesNotThrow(() ->
                StrictRedirectGetClient.validateAllowedOrigin(
                        URI.create("https://api.example.com:443/v1/items")));
    }

    @Test
    void deniesCrossOriginAndDowngrade() {
        String[] denied = {
                "http://api.example.com/v1/items",
                "https://api.example.com:8443/v1/items",
                "https://api.example.com.evil.test/v1/items",
                "https://evil.test/api.example.com",
                "https://api.example.com@evil.test/x",
                "https://127.0.0.1/x",
                "https://[::1]/x",
                "https://api.example.com./x",
                "https://api.example.com/x#fragment"
        };

        for (String candidate : denied) {
            assertThrows(SecurityException.class, () ->
                    StrictRedirectGetClient.validateAllowedOrigin(
                            URI.create(candidate)),
                    candidate);
        }
    }

    @Test
    void resolvesRelativeAndSchemeRelativeLocation() {
        URI current = URI.create(
                "https://api.example.com/v1/items/42");

        URI relative = current.resolve(
                URI.create("/v1/items/43"));
        assertDoesNotThrow(() ->
                StrictRedirectGetClient.validateAllowedOrigin(relative));

        URI otherOrigin = current.resolve(
                URI.create("//untrusted.example.org/private"));
        assertThrows(SecurityException.class, () ->
                StrictRedirectGetClient.validateAllowedOrigin(otherOrigin));
    }
}
~~~

Đây là unit test của **origin predicate**. Nó không thử DNS rebinding, path normalization policy, proxy hoặc token leakage thực. Test dùng hostname ASCII cố định; nếu đổi sang mô hình multi-origin hoặc thêm IDN normalization, cần cập nhật test theo contract, không nới broad suffix allowlist tùy tiện.

### 15.2. Test path-specific policy riêng

Giả sử service chỉ được phép gọi **/v1/catalog/**. Một redirect đến **/admin/** cùng origin phải bị từ chối. Test nên có:

~~~text
ALLOWED  /v1/catalog/items/A
DENIED   /v1/catalog/../admin
DENIED   /v1/catalog/%2e%2e/admin
DENIED   /admin/metrics
DENIED   /v1/catalog/%2fadmin
~~~

Tập case phải phản ánh **cách reverse proxy và backend thực sự decode/canonicalize path**. Regex raw prefix đơn thuần không đủ. Nếu không thể định nghĩa semantics thống nhất, chọn policy thận trọng từ chối các encoding mơ hồ hoặc dùng server-side route authorization.

## 16. Integration test: đích bị từ chối nhận đúng 0 request

Một phép thử qua socket chứng minh hơn unit predicate: **khi source trả Location sang origin B, client thực sự không chạm tới B**. Dùng **MockWebServer 4.x** với hai servers trên loopback, cổng khác nhau. Tất cả tokens là chuỗi **synthetic**; HTTP cleartext ở đây chỉ dùng **loopback test**, không phải cấu hình production.

### 16.1. JUnit 5 + MockWebServer kiểm tra chặn cross-origin

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class RedirectNetworkIntegrationTest {

    private static boolean sameOrigin(URI a, URI b) {
        return Objects.equals(a.getScheme(), b.getScheme())
                && Objects.equals(a.getHost(), b.getHost())
                && a.getPort() == b.getPort();
    }

    @Test
    void doesNotSendRequestToRedirectedOrigin() throws Exception {
        MockWebServer allowed = new MockWebServer();
        MockWebServer denied = new MockWebServer();
        allowed.start();
        denied.start();
        try {
            allowed.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            denied.url("/private").toString()));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            URI initial = allowed.url("/start").uri();

            HttpRequest request = HttpRequest.newBuilder(initial)
                    .header("Authorization",
                            "Bearer synthetic-test-token")
                    .GET()
                    .build();

            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(302, response.statusCode());
            String location = response.headers()
                    .firstValue("Location").orElseThrow();
            URI next = initial.resolve(URI.create(location));

            // The application policy rejects before any second send.
            assertFalse(sameOrigin(initial, next));
            assertEquals(1, allowed.getRequestCount());
            assertEquals(0, denied.getRequestCount());

            RecordedRequest recorded =
                    allowed.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("Bearer synthetic-test-token",
                    recorded.getHeader("Authorization"));
        } finally {
            allowed.shutdown();
            denied.shutdown();
        }
    }
}
~~~

**Giới hạn bằng chứng:** Method **sameOrigin** của test so scheme/host/explicit port của **hai loopback test servers**, không phải production URI policy. Chính sách production trong mục 7 chỉ chấp nhận HTTPS và hostname cụ thể. Không sao chép một **HTTP loopback exception** vào production chỉ để test chạy.

Ở đây source server có thể thấy synthetic Bearer, nhưng destination server nhận **0 requests**. Điều này chứng minh thư viện không auto-follow khi đã chọn Redirect.NEVER. Để chứng minh toàn bộ ứng dụng, phải chạy **logic redirect handler thực** (hoặc adapter được inject policy) và assert quyết định reject được thực thi trước request thứ hai.

### 16.2. Test Location tương đối cùng origin

Với một server test:

~~~text
Request 1: GET /start
Response: 302 Location: /safe-next

Validator: current.resolve("/safe-next")
Policy: same-origin, permitted path, deadline còn

Request 2: GET /safe-next
Response: 200
~~~

Khi kiểm thử code manual loop, assert server nhận **đúng 2 requests**, cả hai có method mong đợi, và **header Authorization** chỉ xuất hiện trên những hops được policy cho phép. Test cũng cần một ca nhiều 3xx, không chỉ một redirect.

## 17. Ma trận kiểm thử redirect security

Một bộ test nên chia rõ **URL policy**, **HTTP follow behavior**, **network destination**, **credential handling** và **resource cleanup**:

| # | Kịch bản | Điều bắt buộc chứng minh |
| --- | --- | --- |
| 1 | Relative Location **/safe** cùng origin | URI được resolve đúng và check path. |
| 2 | Absolute Location cùng origin | Được phép sau policy, không skip validation. |
| 3 | Network-path Location **//other.example/x** | Đổi host được nhận diện và chặn nếu không allowlist. |
| 4 | Location đổi **https → http** | Chặn downgrade; không gửi token/body plaintext. |
| 5 | Location đổi sang port **8443** | Chặn vì effective port khác. |
| 6 | Host giả **api.example.com.evil.test** | Exact host check từ chối. |
| 7 | Userinfo **api.example.com@evil.test** | Parser xác định host thật, không bị prefix đánh lừa. |
| 8 | IPv4 loopback **127.0.0.1** | Không phát network request. |
| 9 | IPv6 loopback **[::1]** | Không phát network request. |
| 10 | IPv4 private range | Egress/network policy chặn nếu không được phép. |
| 11 | Link-local/metadata destination | Không kết nối. |
| 12 | Hostname public resolve tới private IP | Chặn ở DNS/actual egress destination. |
| 13 | DNS answer thay giữa validation/connect | Bảo vệ TOCTOU, không chỉ pre-resolve. |
| 14 | Nhiều A/AAAA DNS addresses | Không chỉ check record đầu. |
| 15 | CNAME chain tới internal | Đích cuối vẫn bị policy kiểm tra. |
| 16 | IDN/Punycode confusable | Normalization/allowlist nhất quán với transport. |
| 17 | Host có trailing dot | Chính sách canonicalization rõ và được test. |
| 18 | Encoded path **%2e%2e** hoặc **%2f** | Không bypass route authorization. |
| 19 | Location header vắng | Fail closed; không đoán route mới. |
| 20 | Location header rỗng | Fail closed. |
| 21 | Hai Location headers mâu thuẫn | Fail closed, không lấy giá trị tùy tiện. |
| 22 | Malformed Location | Parser từ chối trước request mới. |
| 23 | Redirect loop **/a ↔ /b** | Dừng khi phát hiện cycle. |
| 24 | Chain tạo query mới liên tục | Max hop limit vẫn dừng. |
| 25 | 301/302/303 GET | Method và target được thực thi theo contract. |
| 26 | 307/308 với POST body | Không replay khi body/idempotency chưa được chấp thuận. |
| 27 | 300/304/201 có Location | Không tự follow như 302. |
| 28 | 305 Use Proxy | Không tuân theo như proxy instruction. |
| 29 | Cross-origin Location cùng HTTPS | Bearer của origin A không tới B. |
| 30 | Cross-origin Cookie/X-API-Key | Không copy headers chứa secrets. |
| 31 | Signed CDN URL | Không log raw Location/query; đúng origin policy. |
| 32 | Cross-origin client mTLS | Certificate/client registration không bị sử dụng sai đích. |
| 33 | Deadline hết trước hop mới | Không tạo request sau deadline. |
| 34 | Redirect body lớn | Body không gom vào RAM; tài nguyên được release. |
| 35 | Pool saturated trên hop mới | Local acquire timeout được phân loại, không gán 503. |
| 36 | HTTP 407 từ proxy | Phân biệt Proxy-Authorization với Bearer API. |
| 37 | Proxy tự resolve DNS tới private IP | Egress policy chặn ở proxy. |
| 38 | HTTP 429 hoặc 503 giữa chain | Xử lý status/Retry-After; không tự lấy Location giả. |
| 39 | HTTP/2 421/coalescing | Kiểm tra authority/SNI/origin, không bypass redirect policy. |
| 40 | 301 được cache | Đích được cache vẫn chịu cùng policy khi dùng lại. |

### 17.1. Test nào chứng minh điều gì?

| Loại test | Thích hợp | Không tự chứng minh |
| --- | --- | --- |
| **Pure Java unit tests** | Scheme/host/port/Location parsing, policy. | DNS rebinding hoặc socket thật. |
| **MockRestServiceServer** | RestClient headers/status mapping. | TCP, TLS, DNS, proxy tunnel. |
| **MockWebServer/WireMock qua loopback** | Redirect chain, request count, headers, body lifecycle. | Remote egress/firewall của production. |
| **Controlled resolver/socket tests** | IPv4/IPv6, multiple answers, DNS rebinding, connect guards. | Proxy DNS khác nếu không mô phỏng. |
| **Proxy integration test** | CONNECT, proxy auth, resolver ở proxy, TLS interception. | Direct no-proxy behavior. |
| **Container/network policy test** | Egress chặn private/metadata networks. | Token stripping ở application nếu chưa test. |
| **Load/soak test** | Hops, pool exhaustion, retry amplification, p99 latency. | Độ đúng của từng invalid URL grammar. |

### 17.2. Nguyên tắc thử SSRF không làm hại môi trường

Chạy negative tests trong **mạng test cô lập** với server/fixtures do nhóm kiểm soát. Không dùng metadata endpoints hoặc internal admin services thật làm “test target” ở môi trường production. Có thể mô phỏng một địa chỉ bị cấm qua **mock resolver và egress policy test**, đồng thời assert **zero blocked network connects** mà không phải gửi request tới một dịch vụ thật.

### 17.3. Bằng chứng mạnh nhất: nơi bị cấm nhận 0 request

Một test chỉ assert **SecurityException** có thể không phát hiện request đã được gửi trước khi exception được ném. Dùng server B có bộ đếm, proxy egress logs hoặc fake connector với connect counter để xác minh **B nhận 0 attempts**. Test cần ghi rõ **điểm chặn trước DNS, trước TCP hay trước HTTP headers**.

## 18. Thiết kế theo năm tình huống tích hợp

### 18.1. Catalog API chỉ chuyển route trong một origin

Ứng dụng gọi **https://api.example.com/v1/catalog/items/42**. Service có thể chuyển sang endpoint phiên bản mới cùng origin:

~~~text
GET https://api.example.com/v1/catalog/items/42
301 Location: /v2/catalog/items/42
GET https://api.example.com/v2/catalog/items/42
200 JSON
~~~

Một policy thích hợp:

- Chỉ cho **HTTPS + api.example.com + effective port 443**.
- Route allowlist gồm **/v1/catalog/** và **/v2/catalog/** sau canonicalization theo contract.
- Mỗi Location được validate lại; max redirects 3.
- Bearer token chỉ gắn vào đúng origin, scope **catalog.read**.
- Response 301/200 được xử lý với body consumption; deadline tổng bao phủ cả chuỗi.

Nếu upstream trả **Location: https://api.example.com/admin/metrics**, origin vẫn đúng nhưng **route authorization không đúng**, phải từ chối.

### 18.2. Partner API redirect tới CDN dùng signed URL

Một API có Bearer token trả về signed URL để tải object:

~~~text
GET https://api.example.com/v1/documents/42
Authorization: Bearer DOCUMENT_READ_TOKEN

302 Location:
  https://cdn.example.net/objects/42?signature=...&expires=...

GET https://cdn.example.net/objects/42?signature=...
Authorization: [ABSENT]
~~~

Đây là một redirect cross-origin **có thể hợp lệ theo contract**, khác với same-origin policy mẫu. Cần:

1. Allow **exact CDN origin** do provider công bố; không allow mọi HTTPS host.
2. Kiểm tra scheme/port/TLS/certificate, IP destination và proxy.
3. **Bỏ Bearer của API** khi chuyển sang CDN; URL signed có credential riêng.
4. Không log signed query/Location nguyên văn.
5. Giới hạn download size/time, stream body vào kho lưu trữ phù hợp.
6. Nếu CDN lại trả 302 sang host thứ ba, **tiếp tục cùng quy tắc kiểm tra từng hop**; không thả lỏng vì đã cho phép CDN.

Khi signed URL được trả như JSON property thay vì HTTP Location, nó vẫn là **URL mới do peer cung cấp** và phải chịu cùng chính sách trước khi fetch.

### 18.3. Dịch vụ preview URL do người dùng nhập

Một “URL preview service” có thể cần lấy trang từ nhiều public websites, nên same-origin allowlist tĩnh có thể không đáp ứng. Không giải quyết bằng chính sách “mọi HTTPS URL đều cho qua”.

Thiết kế mạnh hơn:

- **Tách URL fetcher** vào workload/namespace/network cô lập, không có quyền tới nội mạng nhạy cảm.
- Egress gateway chặn private/loopback/link-local/metadata IP và chỉ cho ports cần.
- URL validator/parser thống nhất, kiểm tra mỗi redirect và destination IP ngay tại connect.
- Không gắn **Authorization/Cookie** nội bộ vào requests của fetcher.
- Giới hạn redirects, bytes, content type, decompression size, connect/read/overall deadlines.
- Có abuse controls, quotas, rate limits, concurrency bulkheads và logging đã redact.
- Tránh render/chạy JavaScript của trang tải về trong môi trường có quyền mạng rộng; nếu dùng headless browser cần navigation/request interception cho **mọi subresource**.

Một trang HTML có thể tham chiếu CSS, ảnh, iframe hoặc JavaScript tải URLs khác. **Chỉ kiểm tra URL navigation chính không bảo vệ các network requests phụ** trong trình duyệt hoặc HTML renderer.

### 18.4. Corporate forward proxy và service mesh

Một ứng dụng gọi HTTPS nhưng mọi egress bắt buộc qua proxy. Ứng dụng phải kiểm tra **URL policy**, còn proxy kiểm tra **destination IP sau DNS resolution của proxy**:

~~~text
Application:
  approve exact HTTPS origin and headers

Egress proxy:
  permit CONNECT only to approved hostname/port
  resolve name and deny internal/metadata IP
  enforce no unauthorized HTTP downgrade

Resource server:
  verify TLS identity and Bearer token audience/scope
~~~

Nếu proxy có TLS interception, cần đánh giá enterprise CA, certificate validation, credential redaction và dữ liệu có được phép giải mã. Không dùng access token của resource API làm **Proxy-Authorization**.

### 18.5. 307 redirect với POST thanh toán

~~~text
POST https://billing.example.com/v1/charges
Authorization: Bearer BILLING_TOKEN
Idempotency-Key: key-123
Body: payment request

307 Location: https://payments-backup.example.net/v1/charges
~~~

Không tự sao chép method/body/token theo 307. Muốn cho phép failover phải có **chính sách của payment provider** xác nhận backup origin, mTLS/credential selection, idempotency key scope và trạng thái giao dịch. Nếu response trước bị mất hoặc server đã ghi dữ liệu, client có thể không biết kết quả; cần trạng thái **UNKNOWN/pending reconciliation** thay vì gửi lại vô hạn.

### 18.6. Quyết định policy theo loại operation

| Operation | Redirect policy khởi điểm | Credential/body |
| --- | --- | --- |
| **Catalog GET** | Same-origin, route allowlist, max hops thấp. | Bearer theo catalog API. |
| **Document download qua CDN** | Explicit source/CDN origins, kiểm tra mỗi hop. | Bỏ source Bearer tại CDN; signed URL chỉ dùng đúng đích. |
| **User URL preview** | Isolated public-only fetcher + egress, strict redirects. | Không kèm internal secrets. |
| **Webhook delivery** | Thường không follow cross-origin, tùy hợp đồng. | Chữ ký gắn đúng URL/method/body; chống SSRF. |
| **Payment POST** | Tắt redirects theo mặc định hoặc strict provider-specific. | Idempotency và reconciliation; không mù quáng replay. |

## 19. Những anti-pattern dễ làm redirect policy mất hiệu lực

| Sai lầm | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm tra **initial URL**. | Location đưa client sang host/IP khác. | Validate mỗi Location trước khi connect. |
| Bật **auto-follow** rồi kiểm tra final response. | SSRF đã xảy ra trước khi kiểm tra. | Tắt auto-follow hoặc pre-connect hook được chứng minh đầy đủ. |
| Dùng **url.startsWith(allowedBase)**. | Nhận URL có hostname prefix giả. | Parse URI, so exact scheme/host/effective port. |
| Dùng **url.contains(allowedHost)**. | Userinfo/path đánh lừa substring check. | Dùng URI.getHost và reject userinfo. |
| Chỉ chặn **127.0.0.1**. | Bỏ sót IPv6, private/link-local/metadata. | Network destination policy bao quát. |
| Kiểm tra một DNS answer trước khi client tự resolve lại. | DNS rebinding/TOCTOU. | Enforce tại actual connect hoặc egress. |
| Chỉ kiểm tra DNS trong JVM khi dùng forward proxy. | Proxy resolve IP khác. | Policy tại proxy/egress. |
| Cho mọi **https://** vì “TLS an toàn”. | HTTPS attacker host vẫn nhận credential. | Allowlist origin và token audience. |
| Cho HTTPS → HTTP redirect. | Lộ credential/body ở plaintext. | Chặn downgrade. |
| Gắn một Bearer token ở **global WebClient**. | Token tới origin không liên quan. | Client/provider theo upstream/registration. |
| Copy tất cả headers khi manual follow. | Rò Cookie/API key/Authorization. | Rebuild headers theo đích mới. |
| Copy POST body sang 307/308 không kiểm soát. | Lộ dữ liệu hoặc gây duplicate side effects. | Idempotency, replayability và provider contract. |
| Cho cross-origin chỉ vì **cùng DNS IP**. | Domains khác nhau có trust boundary riêng. | Xem exact origin/TLS identity. |
| Dùng path prefix raw làm authorization. | Encoded traversal qua parser/proxy. | Route allowlist với canonicalization thống nhất. |
| Cho qua **//host/path** vì không có scheme. | URI.resolve kế thừa scheme và đổi host. | Validate URI đã resolve. |
| Không kiểm tra **port**. | Kết nối tới admin port cùng host. | Allow effective port rõ. |
| Tắt **hostname verification** khi dùng IP. | TLS peer giả mạo. | Giữ URI hostname + kiểm soát DNS/egress. |
| Nhầm **Host header** với TLS SNI. | Certificate mismatch và route sai. | Validate URI authority, SNI và cert. |
| Chấp nhận mọi URL sau CDN được allowlist. | CDN open redirect tới host thứ ba. | Lặp policy ở **mọi** hop. |
| Bỏ qua signed URL query trong threat model. | Query là một credential và bị log. | Redact, validate origin/expiry theo contract. |
| Không giới hạn hops. | Redirect loop gây cạn thread/pool/time. | Max redirects và visited set. |
| Reset deadline ở mỗi hop. | 5 hops × 5 giây vượt SLA. | Overall deadline monotonic. |
| Retry mọi redirect rejection. | Vòng requests vô ích, alert nhiễu. | Local security error không retry. |
| Không giải phóng redirect body. | Pool starvation, connection leak. | Consume/discard/close trước next hop. |
| Chỉ test exception, không đếm network requests. | Request tới host bị cấm có thể đã gửi. | Assert **zero attempts** tới blocked destination. |
| Giả định **interceptor/filter** sẽ chạy cho redirect của transport. | Bypass application validation. | Test transport behavior; tự follow nếu cần. |
| Bật wiretap debug với Authorization và raw Location. | Secrets vào logs/traces/CI artifacts. | Redact trước khi ghi; logs chỉ route template. |
| Sử dụng **URL shortener** làm trust signal. | Không biết chuỗi redirect cuối. | Kiểm tra từng Location; explicit destinations. |
| Coi HTTP 3xx là transient network error. | Retry loop thay vì follow policy. | Phân biệt status redirect với transport errors. |
| Tin vào 301/308 cache không qua policy nữa. | Đích đã cache có thể không còn được phép. | Revalidate destination lúc dùng. |

### 19.1. Tại sao status handler không phải nơi đầu tiên cần sửa?

Một HTTP status handler thường thực thi **sau khi transport đã nhận response**. Nếu transport tự follow 302 tới origin bị cấm, application status handler có thể chỉ nhìn final response (200/403/500), không có cơ hội chặn kết nối. Do đó hãy kiểm tra **request factory/connector redirect configuration** trước, rồi mới thiết kế chính sách 3xx ở application.

### 19.2. Vì sao đếm request count quan trọng?

Một test có thể ném SecurityException **sau** khi client đã gửi token sang origin B. Test chỉ assert exception sẽ đạt nhưng bảo mật đã hỏng. Đích B, proxy egress hoặc fake network connector phải xác nhận **không có request/connection tới destination bị chặn**. Khi credential có thể rò, assert header ở mọi request được phép và **số request ở đích không được phép = 0**.

### 19.3. Phân quyền ứng dụng không thay egress network segmentation

Nếu resource API hoặc private service không yêu cầu auth vì “chỉ mở trong VPC”, một SSRF có thể dùng quyền mạng của backend để chạm vào nó. Hãy vẫn áp **authentication/authorization** cho internal services quan trọng và tách mạng quản trị, bên cạnh URL/redirect egress policy. Đây là **defense in depth**, không phải lý do để bỏ application validation.

## 20. Checklist triển khai production

1. **Phân loại nguồn URL**: URL do code tạo từ base cố định, do partner trả, do người dùng nhập hay từ một signed URL.
2. **Xác định allowed origin(s)** theo scheme/hostname/effective port; không dùng substring/suffix allowlist thô.
3. **Định nghĩa allowed routes/path** nếu một origin còn phục vụ admin hoặc tenant khác.
4. **Tắt automatic redirect** trong HTTP client/request factory/connector hoặc có pre-connect hook được kiểm chứng.
5. **Parse Location đúng cách và resolve tương đối** với URI của hop hiện tại.
6. **Validate lại scheme, origin, port, route, query constraints** trước **mỗi** HTTP attempt.
7. **Fail closed** khi Location thiếu/đa nghĩa, URI không hỗ trợ, userinfo hoặc authority bất thường.
8. **Chặn HTTPS → HTTP downgrade** và protocol schemes không được cấp phép.
9. **Không gửi credential cross-origin theo mặc định**; token/cookie/API key phải được chọn theo đích.
10. **Không tự replay POST/PUT/PATCH/DELETE** qua redirect khi chưa có method/body/idempotency policy.
11. **Chọn HTTP client riêng cho upstream nhạy cảm** khi credentials, mTLS, proxy hoặc trust policies khác nhau.
12. **Bảo vệ IPv4/IPv6**: loopback, private, link-local, metadata, multicast/reserved theo network policy.
13. **Kiểm soát DNS rebinding và TOCTOU** ở resolver/actual connection/egress, không chỉ pre-resolve.
14. **Nếu dùng proxy**, xác định proxy nào resolve/connect và áp network deny policy tại nơi đó.
15. **Giữ URI hostname cho TLS SNI và certificate verification**, không chuyển sang IP literal rồi tắt verify.
16. **Giới hạn redirect hops và phát hiện loops**; tính cả query-changing chains qua max hops.
17. **Có overall deadline** bao trùm DNS, pool acquire, TCP/TLS, body, redirects và retry/backoff.
18. **Có giới hạn HTTP attempts tổng**, không reset retry budget sau mỗi Location.
19. **Giới hạn kích thước response/Location** và consume/close redirect body trước next hop.
20. **Bảo vệ signed URL query** và không log Authorization/Cookie/secret hoặc raw Location.
21. **Phân loại errors**: redirect_denied, network_denied, timeout, TLS, proxy 407 và real HTTP status.
22. **Không retry local security rejection** hoặc tính nó như upstream HTTP 503.
23. **Kiểm thử cross-origin bằng hai HTTP servers**; đích bị cấm phải nhận **0 requests**.
24. **Kiểm thử DNS rebinding** bằng resolver/fake connector và egress firewall trong môi trường cô lập.
25. **Kiểm thử method rewrite/replay** cho 301/302/303/307/308 theo contract.
26. **Kiểm thử 301/308 cache** nếu hệ thống có caching redirect.
27. **Theo dõi hop counts, deny reasons, p95/p99, pool pending, retries** trong observability không chứa secrets.
28. **Xác định policy owner và release process**: ai thêm origin mới khi upstream chuyển CDN/proxy.
29. **Review ranh giới trust qua CI/CD**, không cho config test HTTP loopback trở thành production.
30. **Test lại khi nâng phiên bản HTTP library** vì redirect defaults, header stripping và retry behavior có thể thay đổi.

### 20.1. Một decision tree để review outbound call

~~~mermaid
flowchart TD
    A["Outbound operation"] --> B{"URL controlled by whom?"}
    B -->|"Application fixed base"| C["Exact origin and route policy"]
    B -->|"Partner or user"| D["Strict allowlist or isolated fetcher"]
    C --> E{"Redirect needed?"}
    D --> E
    E -->|No| F["Auto redirect OFF; execute once"]
    E -->|Yes| G["Receive 3xx and parse Location"]
    G --> H{"Next URL and actual destination allowed?"}
    H -->|No| X["Reject before network; audit reason"]
    H -->|Yes| I{"Method/body/credentials allowed?"}
    I -->|No| X
    I -->|Yes| J{"Hop/attempt/time budgets remain?"}
    J -->|No| X
    J -->|Yes| K["Send one validated hop; repeat check"]
~~~

### 20.2. Khi phát hiện redirect bị chặn ở production

Một runbook gọn:

1. Xác định **operation, origin group, last allowed hop** và deny reason (đã sanitize).
2. Xem upstream đã đổi route/CDN/hostname hợp lệ theo thông báo chính thức chưa.
3. Xác minh **scheme/port/TLS/SNI/certificate**, Location parser và path semantics.
4. So DNS answers với egress proxy/network policy; không tự whitelist IP chỉ vì một lần resolve public.
5. Nếu bị chặn vì cross-origin, xác định **credential nào có thể lộ** và thiết kế token separation.
6. Nếu liên quan 307/308 với POST, hỏi idempotency, replayability, reconciliation trước khi cho phép.
7. Sửa **policy/config và test** trong change process, không tắt validator để khôi phục traffic tạm thời.
8. Theo dõi denied request count cùng upstream changes; không chuyển SecurityException sang retry storm.

### Câu hỏi tự kiểm tra

1. Tại sao kiểm tra URL ban đầu là HTTPS trên exact allowlist host chưa đủ để ngăn SSRF?
2. Khi server trả **Location: //another.example/path**, scheme và host của hop tiếp theo là gì?
3. Vì sao **https://api.example.com@evil.test/path** không thuộc origin api.example.com?
4. Một 301 và một 307 khác nhau thế nào về rủi ro khi redirect POST?
5. Vì sao một 201 Created có Location không có nghĩa phải gửi request thứ hai?
6. Nếu client đã bật automatic redirects, interceptor ở application có chắc nhìn thấy mọi hop không?
7. JDK HttpClient.Redirect.NEVER giúp kiểm soát thời điểm kiểm tra URL như thế nào?
8. Vì sao **URI.getHost()** đáng tin hơn việc dùng startsWith trên raw URL string cho exact host policy?
9. Chặn loopback IPv4 nhưng không chặn IPv6/private/link-local có đủ bảo vệ SSRF không?
10. Tại sao DNS pre-resolve một lần không chống được DNS rebinding/TOCTOU?
11. Nếu ứng dụng dùng corporate forward proxy, nơi nào cần kiểm soát IP thực được kết nối?
12. Tại sao không sửa HTTPS certificate mismatch bằng cách đổi URL sang IP rồi bỏ hostname verification?
13. Nếu API A redirect tới CDN B, token Bearer của A có nên được gửi tới B không?
14. Signed URL không có Authorization header có thể vẫn chứa credential ở đâu?
15. Nếu Location vẫn cùng origin nhưng path chuyển từ **/public/** sang **/admin/**, kiểm tra gì?
16. Tại sao visited-set không đủ khi query string thay đổi ở mọi hop?
17. Overall deadline khác per-hop timeout ở điểm nào?
18. Một redirect chain ba hops có hai retries mỗi hop có thể gây bao nhiêu HTTP attempts và cần budget nào?
19. Trong WebClient, vì sao **ClientResponse.releaseBody()** phải được xử lý trước hop mới?
20. Trong OkHttp, tại sao đóng Response và tắt followRedirects cần được kiểm tra cùng nhau?
21. HTTP 407 của forward proxy khác 401 của resource server về credential và policy ra sao?
22. Tại sao **SecurityException** do redirect policy không nên được retry như upstream HTTP 503?
23. Làm thế nào test chứng minh URL bị chặn **chưa hề nhận request** thay vì chỉ thấy exception?
24. Nếu backend đổi CDN hợp lệ, quy trình nào cho phép thêm origin mới mà không làm mất security boundary?
25. Vì sao headless URL preview phải kiểm soát cả **subresource requests**, không chỉ trang chính?

**Kết luận:** **Mỗi HTTP redirect là một cơ hội thay đổi điểm đến và ranh giới tin cậy**. URL ban đầu hợp lệ không bảo đảm các Location tiếp theo hợp lệ. Một HTTP client an toàn phải **tắt hoặc kiểm soát auto-follow**, resolve Location rồi kiểm tra **scheme, exact origin, port, route, credential, đích mạng thực**, đồng thời giới hạn hops/attempts/deadline và đảm bảo cleanup response. URL validation không thay DNS/egress enforcement; TLS không tự cho phép cross-origin; và status handler chạy sau request không chặn được một SSRF đã xảy ra. Chỉ khi các kiểm tra được áp **trước mỗi kết nối**, kết hợp kiểm thử **zero requests to denied destinations**, mới có cơ sở bảo vệ outbound HTTP đáng tin cậy.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 3xx, Location, 301/302/303/307/308, method semantics, idempotency, request routing.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI components, authority, relative references và URI resolution.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 message framing, header parsing và protocol handling.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — HTTP/2 streams và authority handling.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — Authorization Bearer và token disclosure risks.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239) — trusted forwarding headers.
- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlists, network destinations, DNS rebinding và defense in depth.
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html) — redirect trust boundaries và URL handling.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — followRedirects, proxy, connection và TLS configuration.
- [Java SE 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request URI, headers và per-request timeout.
- [Java SE 21 — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — getHost, getPort, userinfo, resolve và normalize.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient và request factory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — exchangeToMono, response lifecycle và filters.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — redirect behavior, TLS, proxy, DNS và connection pooling.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — network/application interceptor semantics.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — kiểm thử HTTP redirect qua socket với recorded requests.
