# Kiểm tra authentication header, token refresh và thông tin truy vết

> **Chương:** HTTP client và dịch vụ ngoài  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, HTTP stub, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test đáng tin cậy trong CI.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Kiểm tra client thực sự gửi **đúng authentication header** đến dịch vụ bên ngoài, không chỉ mock phương thức Java rồi giả định HTTP request đã đúng.
2. Phân biệt **access token**, **refresh token**, **client-credentials re-authorization**, thời hạn token và việc provider từ chối token.
3. Thiết kế bài test **401 `invalid_token` → lấy token mới → gửi lại có kiểm soát**, đồng thời không tự refresh khi gặp `403`, `429`, lỗi nghiệp vụ hoặc mọi loại `401`.
4. Xác minh `Authorization`, `Idempotency-Key`, `X-Correlation-Id` và `traceparent` theo đúng vai trò và ranh giới tin cậy; không rò rỉ bearer token.
5. Viết JUnit/Spring Boot integration test cho **HTTP client thật** với WireMock server trên cổng động, kiểm tra thứ tự request và response, retry một lần và không tạo request dư.
6. Hiểu đồng hồ token, expiry skew, đồng thời nhiều request, timeout, retry và giới hạn side effect khi gọi payment/shipping provider.
7. Kết hợp HTTP stub với PostgreSQL/Testcontainers để kiểm tra transaction, dữ liệu sau commit và outbox mà **không nhầm stub với provider sandbox thật**.
8. Thiết kế dữ liệu test riêng, assert ổn định và log có thể truy vết nhưng không lộ secret trên CI.

## 1. Một cuộc gọi đi ra ngoài có nhiều hợp đồng

Giả sử `Order API` nhận yêu cầu tạo đơn hàng, lưu PostgreSQL rồi gọi `Reservation Provider` để giữ hàng trong kho của đối tác:

```text
POST /orders
  -> OrderController
  -> OrderService
  -> PostgreSQL (orders / outbox)
  -> PartnerReservationClient
       -> OAuth2 Token Endpoint
       -> Partner HTTP API
  -> kết quả đặt chỗ
```

HTTP request gửi tới provider có thể có dạng:

```http
POST /v1/reservations HTTP/1.1
Host: partner.example.test
Authorization: Bearer <access-token-đã-che>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 3b4a75db-2140-4bee-8179-dd67b45bfc5f
X-Correlation-Id: it-order-8d93
traceparent: 00-2c10db8f39bb4f07a198a4de156de21b-04857201d1c8a978-01

{"orderId":"c9997a6d-c710-4581-ad53-7e401c020be2"}
```

Response minh họa:

```http
HTTP/1.1 201 Created
Content-Type: application/json
X-Correlation-Id: it-order-8d93

{"reservationId":"reservation-817","state":"RESERVED"}
```

Đây là **hợp đồng ví dụ**, không phải định dạng mặc định của mọi OAuth2 server hay provider. Các câu hỏi integration test cần trả lời:

- Client có gửi `Authorization: Bearer <token đúng>` và gửi tới **đúng host** không?
- Token có được lấy từ token endpoint đúng grant, credentials và scope/audience không?
- Token đã hết hạn hoặc bị provider thu hồi có được cấp lại theo **policy** không?
- Retry có giữ nguyên business/idempotency key để không đặt chỗ hai lần không?
- Correlation ID có xuyên suốt request, log và phản hồi theo contract không? W3C trace context có được instrumentation tạo/propagate đúng không?
- Provider trả 403, 429, 5xx hoặc timeout thì service có phản ánh đúng trạng thái và side effect không?
- Sau response, database/outbox có nhất quán với tình trạng provider không?

Chỉ assert một method `partnerClient.reserve(...)` “được gọi một lần” bằng Mockito **chưa** chứng minh các HTTP header hay token endpoint interaction đó tồn tại.

## 2. Phân loại danh tính và nơi lấy token

Một ứng dụng gọi ra ngoài có thể dùng các mô hình khác nhau:

| Mô hình | Ai là principal? | Thường dùng | Điều test cần phân biệt |
| --- | --- | --- | --- |
| **OAuth2 client credentials** | Ứng dụng/service | Service-to-service không cần người dùng | Client auth ở token endpoint, scope/audience, cấp token mới khi hết hạn |
| **OAuth2 authorization code + refresh token** | Người dùng + ứng dụng | Ứng dụng hành động có ủy quyền người dùng | Refresh-token grant/rotation, consent, token store |
| **Token exchange / on-behalf-of** | Danh tính được chuyển theo chính sách | Gọi downstream thay mặt người dùng | Audience/scope mới, không copy raw user token tùy tiện |
| **API key** | Client/app hoặc integration tenant | Provider có cơ chế key riêng | Tên header, rotation, không leak secret |
| **mTLS** | Client certificate | Kết nối dịch vụ cần mutual auth | Certificate/hostname/truststore, không chỉ bearer header |
| **Cookie/session** | Người dùng phiên đăng nhập | Web application | Cookie attributes/CSRF/security boundary |

Không dùng bearer token của **request đến Order API** làm token cho **provider bên ngoài** chỉ vì cùng có header `Authorization`. Token có issuer, audience, scope, TTL và quyền truy cập riêng; forward token sai đích có thể làm rò bí mật hoặc vi phạm security boundary.

### 2.1. Access token và refresh token không đồng nghĩa

- **Access token** là credential được gửi tới resource server, thường qua `Authorization: Bearer ...`.
- **Refresh token** (khi grant và provider cấp) được gửi tới **authorization server/token endpoint** để xin access token mới, không gửi cho resource API.
- **Client credentials grant** thường không cấp refresh token; khi access token hết hạn, client **yêu cầu token mới bằng client credentials**. Không đặt tên “refresh token flow” cho `grant_type=client_credentials` một cách thiếu chính xác.
- **Authorization-code flow** có thể có refresh token và rotation; nếu refresh token bị quay vòng, cần lưu token mới an toàn và vô hiệu hóa token cũ theo policy.

Bài minh họa chính sử dụng **client credentials**, vì module tập trung HTTP service-to-service. Phần sau mô tả cách mở rộng cho refresh-token rotation.

### 2.2. Token request đúng grant và Content-Type

Ví dụ token endpoint hỗ trợ OAuth2 client-credentials:

```http
POST /oauth/token HTTP/1.1
Host: auth.partner.example.test
Authorization: Basic <client-id:client-secret đã mã hóa Base64>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials
```

Response minh họa:

```json
{
  "access_token": "opaque-access-token",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "reservations.write"
}
```

**Cảnh báo:** Base64 trong HTTP Basic **không phải mã hóa bảo mật**; production cần TLS hợp lệ. Provider có thể yêu cầu client secret trong form, private-key JWT, mTLS hoặc cơ chế khác theo hợp đồng. Test phải mô phỏng đúng cách **provider thực chấp nhận**, không áp đặt Basic cho tất cả token servers.

### 2.3. Token không phải chuỗi nghiệp vụ được phép log

Không in:

- Giá trị `Authorization`/Bearer token.
- `client_secret`, refresh token, private key, session cookie.
- Toàn bộ token response, request debug có chứa secret.
- Full HTTP request/response trong CI nếu thư viện logging có thể lộ headers nhạy cảm.

Thay vào đó, log **trạng thái** (token expired/renewed), `client registration` không nhạy cảm, status code, correlation/trace ID và loại lỗi đã chuẩn hóa. Có thể dùng fingerprint không đảo ngược khi thật sự cần và được chính sách phê duyệt; đừng log vài ký tự đầu/cuối của token như một thói quen vô hại.

## 3. Ba loại header khác nhau về ý nghĩa

| Header | Ai kiểm soát? | Dùng để làm gì? | Có phải secret? |
| --- | --- | --- | --- |
| `Authorization: Bearer ...` | HTTP client/credential provider tin cậy | Xác thực và cấp quyền ở resource server | **Có** — phải bảo vệ |
| `Idempotency-Key` | Tầng nghiệp vụ hoặc client yêu cầu | Nhận diện **ý định thao tác** khi retry/replay | Không nhất thiết secret, nhưng không dùng làm bằng chứng quyền |
| `X-Correlation-Id` | Gateway/app trace policy | Nối log/tác vụ cùng yêu cầu | Thường không, nhưng cần validate và hạn chế PII |
| `traceparent` | Distributed tracing instrumentation | Ngữ cảnh trace/span chuẩn W3C | Không phải bearer token; vẫn kiểm soát dữ liệu |
| `tracestate` | Tracing vendors/instrumentation | Trạng thái liên quan trace theo chuẩn | Có thể mang metadata không phù hợp để lộ rộng |
| `baggage` | Instrumentation và nghiệp vụ theo policy | Truyền một số metadata qua hop | **Có nguy cơ PII/secret** nếu lạm dụng |
| `Content-Type`/`Accept` | HTTP client và provider contract | Kiểu representation | Không |
| `X-Request-Signature` | Cơ chế ký riêng của provider | Kiểm tra tính toàn vẹn/xác thực request | Chứa chữ ký; phải xử lý như security-sensitive |

**Không** dùng correlation ID làm phương án xác thực; người dùng có thể tự đoán/tự gửi giá trị này. Nó hữu ích để chẩn đoán, nhưng không chứng minh ai được phép tạo reservation.

### 3.1. Header Authorization phải chính xác

Khi provider yêu cầu OAuth2 Bearer:

```http
Authorization: Bearer access-123
```

Test nên bắt các lỗi:

- Thiếu header hoặc ghi sai tên/scheme: `Bearer` bị đổi thành `Basic`.
- Giá trị có prefix trùng: `Bearer Bearer access-123`.
- Dùng token cũ sau khi đã xác nhận `invalid_token`.
- Gửi `client_secret` thay access token cho resource API.
- Token được gửi tới host chuyển hướng không được phép.
- Chèn user token vào connection service-to-service không đúng audience.

HTTP header name không phân biệt hoa/thường, còn giá trị/scheme có semantics riêng. Dùng API `HttpHeaders.setBearerAuth(...)` thay vì tự nối nhiều interceptor và tạo duplicate header. Resource server xác nhận chữ ký/audience/scope; **client-side header assertion không thay thế kiểm thử authorization của provider**.

### 3.2. Redirect có thể làm rò credentials

Một số HTTP client tự đi theo 3xx. Với request có bearer token, phải hiểu policy redirect: client có thể giữ, xóa hoặc biến đổi `Authorization` khi đổi origin, tùy library và cấu hình.

Kiểm thử nên mô phỏng redirect cross-host trong một bài security chuyên biệt nếu provider sử dụng redirect; **không chấp nhận token bị phát đến arbitrary host**. Không tự động follow 302/307 tới domain nhận từ dữ liệu không tin cậy, và không dùng một RestClient/HttpClient có default Authorization header cho mọi URL.

## 4. Vòng đời token: lấy, cache, gia hạn, làm mất hiệu lực

### 4.1. Timeline thông thường

```mermaid
sequenceDiagram
    participant O as OrderService
    participant C as Partner HTTP client
    participant A as OAuth2 Token Endpoint
    participant P as Partner Resource API
    O->>C: reserve(orderId, requestId, correlationId)
    C->>A: client_credentials (nếu chưa có token hợp lệ)
    A-->>C: token A, expires_in=3600
    C->>P: Authorization Bearer A + idempotency key
    P-->>C: 201 RESERVED
    C-->>O: reservation result
    Note over C: Token A cache đến gần expiry
    O->>C: reserve(order tiếp theo)
    C->>P: Dùng lại token A khi còn hợp lệ
    P-->>C: 401 Bearer invalid_token
    C->>A: Xin token B bằng client credentials
    A-->>C: token B
    C->>P: Gửi lại 1 lần, cùng idempotency key
    P-->>C: 201 RESERVED
    C-->>O: reservation result
```

Đây là **policy minh họa** cho trường hợp token bị resource server từ chối. Một số ứng dụng dùng thư viện OAuth2 client chuẩn để tự làm mới authorized client; không nhất thiết cần code cache token thủ công.

### 4.2. Hai lý do cấp access token mới

**Chủ động trước expiration (proactive re-authorization):**

- Token endpoint trả `expires_in` hoặc một expiry được xác định bằng cơ chế hợp lệ.
- Client lưu thời điểm nhận/expiry.
- Trước expiry một khoảng **skew** để bù network latency, client xin token mới.
- Không hardcode “token sống đúng 3600 giây” khi endpoint trả thời hạn khác.

**Phản ứng khi resource API từ chối (reactive renewal):**

- Provider trả `401 Unauthorized` cùng `WWW-Authenticate: Bearer error="invalid_token"`, theo hợp đồng/chuẩn liên quan.
- Client vô hiệu hóa **token đúng cái bị từ chối**, xin token khác và có thể retry **một lần** khi hành vi retry an toàn.
- Nếu retry vẫn 401, dừng, không lặp vô tận.
- Nếu provider trả 403/insufficient scope, không “refresh cho đến khi đủ quyền”.

Không phải mọi 401 đều chắc chắn do token expired. Có thể token sai issuer/audience, client không được cấp scope hoặc cấu hình provider lỗi. Test cần bám **dấu hiệu có ý nghĩa trong response** và policy đã công bố, không retry mọi lỗi một cách mù quáng.

### 4.3. Expiration skew và nguồn đồng hồ

Giả sử token endpoint trả `expires_in=60`. Nếu client chờ đến giây thứ 60 mới refresh, token có thể hết hạn trước khi HTTP request đi qua mạng.

Một rule minh họa:

```text
receivedAt = clock.instant()
expiresAt  = receivedAt + expires_in
usable     = clock.instant() + skew < expiresAt
```

Skew có thể là 15–60 giây tùy token TTL, latency và policy; với token sống rất ngắn cần chọn skew tỷ lệ phù hợp. Skew quá lớn có thể tạo vòng xin token liên tục. Dùng `Clock` injectable để **unit test** proactive expiry deterministically; không `Thread.sleep(3600_000)` trong CI.

Không dùng response `exp` của một JWT như sự thật duy nhất khi provider định nghĩa expiry bằng cơ chế khác; token có thể bị thu hồi **trước** mốc exp.

### 4.4. Concurrency và token refresh stampede

Khi 100 HTTP requests cùng phát hiện token sắp hết hạn, nếu mỗi request gọi token endpoint, có thể tạo **refresh storm** và bị rate limit.

Một token provider có thể dùng lock/single-flight để chỉ một luồng lấy token mới, những luồng khác dùng token vừa cấp. Khi một request nhận 401 với token A, thao tác invalidation phải có điều kiện:

```text
cached token hiện tại = B
request bị từ chối đã dùng A
=> KHÔNG xóa B, vì B là token mới hợp lệ của request khác.
```

Test có thể mô phỏng concurrent 401 và assert số lần token endpoint được gọi theo thiết kế, thay vì chỉ kiểm tra single-thread flow.

### 4.5. Refresh token rotation là tình huống khác

Nếu provider dùng authorization-code grant và có refresh token:

```text
access A + refresh R1
    -> POST /oauth/token grant_type=refresh_token, refresh_token=R1
    -> access B + refresh R2
    -> lưu R2 an toàn, không dùng lại R1 nếu provider đã rotate
```

Điểm cần test riêng:

- Token refresh request có đúng grant, refresh token và client auth theo contract?
- Response refresh có token mới, thay đổi expiry và **rotate refresh token** không?
- Credential store lưu mới theo cơ chế atomic/cas để tránh hai luồng cùng dùng R1.
- `invalid_grant`/revocation phải báo lỗi hoặc yêu cầu authorize lại theo policy, không retry vô tận.
- Không lưu token vào test log, tài liệu hay source code.

Bài code chính bên dưới sử dụng `client_credentials`; nó **không giả lập refresh-token grant** và không được gọi là kiểm thử refresh token rotation.

## 5. Thiết kế bài test: request thật, server ngoài được mô phỏng

### 5.1. Chọn ranh giới

Có nhiều cách kiểm tra HTTP client:

| Cách | Chạy HTTP thật qua socket? | Điều chứng minh |
| --- | --- | --- |
| Mockito mock `PartnerClient` | Không | OrderService gọi dependency abstraction theo tương tác dự kiến |
| Mock `RestClient`/`WebClient` internals | Không nhất thiết | Một vài callback, dễ phụ thuộc cấu trúc implementation |
| **WireMock/MockWebServer trên cổng động** | **Có** giữa app và stub | HTTP method/path/headers/body, token/401/retry, timeout/error mapping |
| Provider sandbox | Có với hệ thống bên ngoài | Một phần contract/protocol/provider configuration thật |
| Production-like staging | Có, theo quyền và dữ liệu kiểm soát | Network/auth/IAM/TLS, hành vi môi trường gần thực tế |
| Full workflow + PostgreSQL/Kafka Testcontainers | Có các ranh giới được cấp phát | DB transaction, outbound request, outbox và consumer theo setup |

**Khuyến nghị cho CI thường xuyên:** chạy HTTP client thật với WireMock stub, cùng Spring context và database thật khi cần kiểm tra side effect. Chạy một số sandbox contract test riêng theo chi phí/quota và không đưa credential production vào PR CI.

### 5.2. Không mock chính phần muốn xác minh

Nếu mục tiêu là kiểm tra header `Authorization` hoặc token refresh, việc mock:

```java
when(partnerClient.reserve(any(), any(), any()))
    .thenReturn(new Reservation(...));
```

sẽ loại bỏ chính code tạo HTTP headers và token. Bài test vẫn có thể xanh khi client thật quên `setBearerAuth`.

Thay vào đó:

1. Khởi chạy một **HTTP server stub** có dynamic port.
2. Dùng `@DynamicPropertySource` hoặc connection/config binding để trỏ token endpoint và provider base URL đến server stub.
3. Giữ **RestClient/WebClient thực** cùng interceptors/filters.
4. Dùng WireMock verify **request đến HTTP boundary**, không chỉ method calls bên trong Java.

### 5.3. Các kịch bản tối thiểu

| Case | Token endpoint | Resource API | Điều test bắt buộc chứng minh |
| --- | --- | --- | --- |
| A01 | Cấp token A | 201 | `Bearer A`, đúng headers/body, không dùng secret làm token |
| A02 | Cấp token A một lần | Hai request 201 | Reuse token còn hạn, không gọi token endpoint thừa |
| A03 | Cấp token A rồi B | 401 `invalid_token` cho A; 201 cho B | Invalidate A, xin B, retry **đúng một lần**, giữ idempotency/tracing |
| A04 | Cấp token A | 401 không có dấu hiệu refresh phù hợp | Không mặc định refresh/retry vô hạn |
| A05 | Cấp token A | 403 `insufficient_scope` | Không xin token mới; propagate/map lỗi đúng |
| A06 | Token endpoint trả 400 `invalid_client` | Không được gọi resource API | Không retry vô hạn, không log client secret |
| A07 | Token endpoint trả 5xx/timeout | Không được gọi resource API | Lỗi có deadline và policy fail/fallback rõ |
| A08 | Cấp token A | 429/503 | Không lạm dụng token refresh để giải quyết rate limit |
| A09 | Token gần expiry theo `Clock` giả | 201 | Xin token mới trước expiry, không ngủ test |
| A10 | Nhiều request cùng expired | 201 sau renewal | Token cache/single-flight không gây storm |
| A11 | Cấp token A | Chuyển hướng tới host khác | Không phát token đến origin không tin cậy |
| A12 | Cấp token A | 201 với trace/correlation | Metadata được propagate và khớp log/request ID theo contract |

## 6. Ví dụ production code: token provider nhỏ để nhìn rõ hành vi

**Giả định môi trường:** Spring Boot 3.2+ có `RestClient`, Spring Web MVC/JDBC có thể hiện diện ở ứng dụng nhưng đoạn code này chỉ dùng HTTP client đồng bộ. Các version Spring Boot khác có thể dùng `WebClient` hoặc `RestTemplate` với cách API khác. Đây là một implementation **dạy cơ chế**, không thay thế mọi tính năng của Spring Security OAuth2 Client (`OAuth2AuthorizedClientManager`) trong production.

### 6.1. Configuration và secrets

Ứng dụng nhận thông số:

```yaml
partner:
  base-url: ${PARTNER_BASE_URL}
  token-url: ${PARTNER_TOKEN_URL}
  client-id: ${PARTNER_CLIENT_ID}
  client-secret: ${PARTNER_CLIENT_SECRET}
```

Các biến trên **không được ghi giá trị thật vào source**. Trong test integration dùng credential giả chỉ tồn tại ở WireMock. Với production, credentials nên lấy từ secret manager/vault hoặc cơ chế triển khai được bảo vệ.

`PARTNER_BASE_URL` cần được cấu hình/allowlist, không lấy nguyên từ request của người dùng để tránh SSRF và rò Authorization.

### 6.2. Token response DTO

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record TokenResponse(
    @JsonProperty("access_token") String accessToken,
    @JsonProperty("token_type") String tokenType,
    @JsonProperty("expires_in") long expiresIn
) {}
```

OAuth provider có thể trả thêm `scope`, `refresh_token` hoặc các field khác. Với client credentials mẫu, ta chỉ dùng ba field cần thiết. Nếu token_type không phải Bearer, client không được tự đặt Bearer một cách mù quáng.

### 6.3. Cache token và cấp lại bằng client credentials

```java
import java.time.Duration;
import java.time.Instant;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

@Component
public class PartnerTokenProvider {

    private record CachedToken(
            String value, Instant expiresAt) {}

    private final RestClient tokenHttp;
    private final String tokenUrl;
    private final String clientId;
    private final String clientSecret;
    private CachedToken cached;

    public PartnerTokenProvider(
            RestClient.Builder builder,
            @Value("${partner.token-url}") String tokenUrl,
            @Value("${partner.client-id}") String clientId,
            @Value("${partner.client-secret}") String clientSecret) {
        this.tokenHttp = builder.build();
        this.tokenUrl = tokenUrl;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public synchronized String currentAccessToken() {
        Instant now = Instant.now();

        // Skew minh họa 20s: không dùng token quá sát expiry.
        if (cached != null
                && now.plusSeconds(20).isBefore(cached.expiresAt())) {
            return cached.value();
        }

        MultiValueMap<String, String> form =
                new LinkedMultiValueMap<>();
        form.add("grant_type", "client_credentials");

        TokenResponse response = tokenHttp.post()
                .uri(tokenUrl)
                .headers(h -> h.setBasicAuth(
                        clientId, clientSecret))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .accept(MediaType.APPLICATION_JSON)
                .body(form)
                .retrieve()
                .body(TokenResponse.class);

        if (response == null
                || response.accessToken() == null
                || response.accessToken().isBlank()
                || !"Bearer".equalsIgnoreCase(
                        response.tokenType())
                || response.expiresIn() <= 0) {
            throw new IllegalStateException(
                    "Token endpoint returned an invalid response");
        }

        // Không ghi accessToken vào log.
        cached = new CachedToken(
                response.accessToken(),
                Instant.now().plusSeconds(response.expiresIn()));
        return cached.value();
    }

    public synchronized void invalidateIfCurrent(
            String rejectedToken) {
        // Tránh request dùng token A cũ xóa mất token B mới.
        if (cached != null
                && cached.value().equals(rejectedToken)) {
            cached = null;
        }
    }
}
```

**Điều code đã làm:**

- Gọi OAuth2 token endpoint thật qua RestClient và `application/x-www-form-urlencoded`.
- Đặt client credentials trong `Authorization: Basic` khi endpoint test yêu cầu.
- Cache access token đến gần expiry, có skew 20 giây minh họa.
- Serialize các lần xin token trong cùng instance bằng `synchronized` để giảm đồng thời refresh trong một JVM.
- Chỉ xóa token cache nếu nó vẫn là **token mà provider vừa từ chối**.

**Giới hạn cố ý:** `synchronized` có thể giữ lock khi gọi network nên throughput/latency production cần thiết kế lại; nhiều application instances vẫn có cache riêng. Một OAuth2 client library chuẩn quản lý authorized client, grant, failure handler, expiry và storage thường phù hợp hơn cho ứng dụng lớn. Mã mẫu không tự mã hóa token trong RAM, không triển khai refresh-token grant, không kiểm tra JWT signature hay quản lý multi-tenant scopes.

### 6.4. HTTP client tạo reservation và xử lý đúng một lần 401

```java
import java.util.Locale;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public record PartnerReservation(
        String reservationId, String state) {}

@Component
public class PartnerReservationClient {

    private final RestClient http;
    private final PartnerTokenProvider tokens;

    public PartnerReservationClient(
            RestClient.Builder builder,
            PartnerTokenProvider tokens,
            @Value("${partner.base-url}") String baseUrl) {
        this.http = builder.baseUrl(baseUrl).build();
        this.tokens = tokens;
    }

    public PartnerReservation reserve(
            String orderId,
            String requestId,
            String correlationId) {
        String firstToken = tokens.currentAccessToken();
        try {
            return send(firstToken,
                    orderId, requestId, correlationId);
        } catch (RestClientResponseException error) {
            if (!isInvalidTokenResponse(error)) {
                throw error;
            }

            // Một lần cấp token mới và một lần gửi lại:
            // không đặt retry vô hạn quanh cả method.
            tokens.invalidateIfCurrent(firstToken);
            String secondToken = tokens.currentAccessToken();
            return send(secondToken,
                    orderId, requestId, correlationId);
        }
    }

    private PartnerReservation send(
            String token,
            String orderId,
            String requestId,
            String correlationId) {
        PartnerReservation response = http.post()
                .uri("/v1/reservations")
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set(
                            "Idempotency-Key", requestId);
                    headers.set(
                            "X-Correlation-Id", correlationId);
                })
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .body(Map.of("orderId", orderId))
                .retrieve()
                .body(PartnerReservation.class);

        if (response == null
                || response.reservationId() == null
                || response.state() == null) {
            throw new IllegalStateException(
                    "Partner returned an invalid reservation");
        }
        return response;
    }

    private static boolean isInvalidTokenResponse(
            RestClientResponseException error) {
        if (error.getStatusCode().value() != 401) {
            return false;
        }
        HttpHeaders headers = error.getResponseHeaders();
        if (headers == null) {
            return false;
        }
        String challenge = headers.getFirst(
                HttpHeaders.WWW_AUTHENTICATE);

        // Mẫu chỉ nhận format challenge được contract/stub quy định.
        // Parser đầy đủ cần xét quoting và nhiều challenges.
        if (challenge == null) {
            return false;
        }
        String normalized = challenge.toLowerCase(Locale.ROOT);
        return normalized.startsWith("bearer ")
                && normalized.contains(
                        "error=\"invalid_token\"");
    }
}
```

**Những quyết định quan trọng:**

1. `RestClient` xử lý HTTP request thực, không mock. `setBearerAuth` tạo đúng scheme.
2. `Idempotency-Key` và `X-Correlation-Id` **giữ nguyên** qua lần gửi lại; không dùng random ID mới trong nhánh retry.
3. Chỉ retry khi 401 có challenge Bearer `invalid_token` theo policy này. `403`, `429`, `500` không được coi là lý do cấp token mới.
4. Lần gửi lại **không** được bắt 401 rồi tiếp tục refresh vô hạn.
5. Cả request đầu và request lại đều có thể tới provider. Vì `POST` có side effect, chỉ cho phép retry nếu provider có **hợp đồng idempotency** thực sự. Nếu provider không hỗ trợ, phải chọn cách khác (truy vấn trạng thái/reconciliation) thay vì retry tự động.
6. Correlation ID nên đến từ thành phần tracing/request context tin cậy, đã được kiểm tra định dạng/độ dài; không forward tùy ý mọi giá trị client gửi vào.
7. Token client và resource client đều dùng RestClient.Builder; production cần cấu hình timeout, TLS và telemetry phù hợp. Không tái sử dụng basic credential/token endpoint auth cho resource API.

Đây là **mẫu rút gọn** để quan sát rõ semantics. Trong dự án thật nên sử dụng Spring Security OAuth2 Client cùng authorized-client manager/filters khi phù hợp, thay vì duy trì riêng tất cả error/refresh/concurrency paths.

## 7. Kiểm thử HTTP outbound bằng WireMock: không mock client

### 7.1. Tổ chức test

Test class dùng:

- Spring Boot TestContext để tạo `PartnerTokenProvider` và `PartnerReservationClient` thật.
- WireMockServer chạy trên **dynamic port**, cung cấp hai endpoint `/oauth/token` và `/v1/reservations`.
- `@DynamicPropertySource` trỏ cấu hình partner/token đến WireMock, không hardcode localhost port.
- `@BeforeEach` reset stub history/scenario và `@DirtiesContext(AFTER_EACH_TEST_METHOD)` để cache token không rò giữa test methods.
- JUnit Assertions + WireMock verify kiểm chứng headers, body và số lần gọi HTTP.

Dependencies minh họa Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.wiremock:wiremock:3.9.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Version `3.9.2` là **ví dụ có định danh rõ**; hãy dùng version tương thích và đã được tổ chức cho phép. Nếu Spring Boot project có BOM quản lý WireMock qua một artifact khác, cần thống nhất dependency để tránh trùng servlet/Jetty/HTTP client. Không có Gradle command nào được thực thi trong quá trình viết bài này.

### 7.2. Test class: xác minh token, header, correlation và reuse

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@DirtiesContext(classMode =
        DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class PartnerReservationClientIT {

    static final WireMockServer stub =
            new WireMockServer(wireMockConfig().dynamicPort());

    static {
        stub.start();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add("partner.base-url", stub::baseUrl);
        registry.add("partner.token-url",
                () -> stub.baseUrl() + "/oauth/token");
        registry.add("partner.client-id", () -> "it-client");
        registry.add("partner.client-secret", () -> "it-secret");
    }

    @Autowired PartnerReservationClient client;

    @BeforeEach
    void resetPartnerState() {
        stub.resetAll();
    }

    @AfterAll
    static void stopPartnerStub() {
        stub.stop();
    }

    private static void stubToken(String accessToken) {
        String basic = "Basic " + Base64.getEncoder()
                .encodeToString(
                    "it-client:it-secret"
                        .getBytes(StandardCharsets.UTF_8));

        stub.stubFor(post(urlEqualTo("/oauth/token"))
            .withHeader("Authorization", equalTo(basic))
            .withHeader("Content-Type",
                    containing("application/x-www-form-urlencoded"))
            .withRequestBody(
                    containing("grant_type=client_credentials"))
            .willReturn(okJson(
                    "{\"access_token\":\"" + accessToken
                    + "\",\"token_type\":\"Bearer\","
                    + "\"expires_in\":3600}")));
    }

    @Test
    void sendsBearerIdempotencyAndCorrelationHeaders()
            throws Exception {
        stubToken("access-A");

        stub.stubFor(post(urlEqualTo("/v1/reservations"))
            .withHeader("Authorization",
                    equalTo("Bearer access-A"))
            .withHeader("Content-Type",
                    containing("application/json"))
            .withHeader("Accept",
                    containing("application/json"))
            .willReturn(okJson("""
                    {"reservationId":"res-101","state":"RESERVED"}
                    """)));

        String order1 = UUID.randomUUID().toString();
        String request1 = UUID.randomUUID().toString();
        String correlation1 = "it-" + UUID.randomUUID();

        PartnerReservation result1 = client.reserve(
                order1, request1, correlation1);
        assertThat(result1.reservationId()).isEqualTo("res-101");
        assertThat(result1.state()).isEqualTo("RESERVED");

        // Hai business operations khác nhau, một access token hợp lệ.
        String order2 = UUID.randomUUID().toString();
        String request2 = UUID.randomUUID().toString();
        String correlation2 = "it-" + UUID.randomUUID();

        PartnerReservation result2 = client.reserve(
                order2, request2, correlation2);
        assertThat(result2.state()).isEqualTo("RESERVED");

        // Token endpoint phải được gọi đúng 1 lần.
        stub.verify(1, postRequestedFor(
                urlEqualTo("/oauth/token")));

        // HTTP request ra ngoài đã có đúng các giá trị.
        stub.verify(1, postRequestedFor(
                urlEqualTo("/v1/reservations"))
            .withHeader("Authorization",
                    equalTo("Bearer access-A"))
            .withHeader("Idempotency-Key",
                    equalTo(request1))
            .withHeader("X-Correlation-Id",
                    equalTo(correlation1))
            .withRequestBody(
                    containing(order1)));

        stub.verify(1, postRequestedFor(
                urlEqualTo("/v1/reservations"))
            .withHeader("Idempotency-Key",
                    equalTo(request2))
            .withHeader("X-Correlation-Id",
                    equalTo(correlation2))
            .withRequestBody(
                    containing(order2)));

        stub.verify(2, postRequestedFor(
                urlEqualTo("/v1/reservations")));
    }
}
```

**Mức bằng chứng của bài này:** Token endpoint được gọi bằng credentials test đúng; resource API nhận Bearer token, idempotency key, correlation ID và JSON payload; token hợp lệ được reuse giữa hai thao tác.

**Giới hạn:** WireMock là **HTTP server stub**, không phải OAuth provider thật. Việc WireMock chấp nhận `Bearer access-A` chưa chứng minh token có JWT signature, audience hoặc scope được provider production chấp nhận. Bài sandbox/contract test riêng cần xác minh phần đó nếu quan trọng.

### 7.3. Nhận diện header bị bỏ quên bằng stubbing chặt

Nếu client quên `Authorization`, stub ở trên không match và WireMock sẽ trả response không khớp expected; test fail. Ngoài việc stub match, `stub.verify(...)` sau request giúp chẩn đoán rõ:

- Token endpoint có thực sự được gọi?
- Resource request mang Bearer token nào?
- Idempotency key/correlation có giữ nguyên?
- Số lần gửi request có đúng không?

Không chỉ assert `response.state=RESERVED`, vì một stub quá rộng có thể trả success cho cả request thiếu authentication header.

## 8. Test 401 invalid_token → token B → retry đúng một lần

### 8.1. Dựng response theo state machine

WireMock Scenarios cho phép cùng token endpoint trả token A lần đầu và token B lần sau; provider chỉ từ chối A, chấp nhận B.

Thêm method sau vào lớp `PartnerReservationClientIT` ở trên:

```java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

@Test
void renewsTokenOnceAndPreservesBusinessKeysOn401() {
    // Token endpoint: lượt đầu A, lượt tiếp B.
    stub.stubFor(post(urlEqualTo("/oauth/token"))
        .inScenario("token-rotation")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(okJson("""
                {"access_token":"access-A",
                 "token_type":"Bearer","expires_in":3600}
                """))
        .willSetStateTo("second-token"));

    stub.stubFor(post(urlEqualTo("/oauth/token"))
        .inScenario("token-rotation")
        .whenScenarioStateIs("second-token")
        .willReturn(okJson("""
                {"access_token":"access-B",
                 "token_type":"Bearer","expires_in":3600}
                """)));

    // Resource server từ chối token A theo challenge.
    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-A"))
        .willReturn(aResponse()
            .withStatus(401)
            .withHeader("WWW-Authenticate",
                    "Bearer error=\"invalid_token\"")));

    // Sau khi cấp token B, request thành công.
    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-B"))
        .willReturn(okJson("""
                {"reservationId":"res-401","state":"RESERVED"}
                """)));

    String orderId = UUID.randomUUID().toString();
    String requestId = UUID.randomUUID().toString();
    String correlationId = "it-" + UUID.randomUUID();

    PartnerReservation result = client.reserve(
            orderId, requestId, correlationId);

    assertThat(result.reservationId()).isEqualTo("res-401");

    // Hai lần xin access token bằng client credentials.
    stub.verify(2, postRequestedFor(
            urlEqualTo("/oauth/token")));

    // Đúng 2 resource requests: lần đầu A, lần retry B.
    stub.verify(2, postRequestedFor(
            urlEqualTo("/v1/reservations")));

    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-A"))
        .withHeader("Idempotency-Key", equalTo(requestId))
        .withHeader("X-Correlation-Id", equalTo(correlationId))
        .withRequestBody(containing(orderId)));

    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-B"))
        .withHeader("Idempotency-Key", equalTo(requestId))
        .withHeader("X-Correlation-Id", equalTo(correlationId))
        .withRequestBody(containing(orderId)));
}
```

**Vì sao quan trọng?** Hai request có **cùng business identity** dù dùng token khác nhau. Nếu client sinh `Idempotency-Key` mới khi retry, provider có thể coi chúng là hai thao tác và giữ hàng hai lần.

**Giới hạn policy:** Retry POST sau 401 được sử dụng vì provider **giả định cam kết** rằng request bị từ chối trước side effect và hỗ trợ idempotency key. Nếu không có cam kết đó, không tự retry các lệnh không idempotent; cần truy vấn trạng thái provider hoặc quy trình reconciliation.

### 8.2. Kiểm tra nhánh 401 vẫn thất bại sau token mới

Một bài test bổ sung nên tạo:

```text
token endpoint -> access-A, rồi access-B
resource API   -> 401 invalid_token cho A
resource API   -> 401 invalid_token cho B
expected       -> phương thức báo lỗi, tổng cộng 2 resource calls
                 và 2 token calls, KHÔNG có lần thứ ba
```

Đây là assertion quan trọng để chống vòng lặp refresh vô hạn gây bão request lên token server. Code `reserve` của ví dụ chỉ bắt lỗi ở lần `send` đầu, nên lỗi lần hai được propagate.

### 8.3. Trường hợp 403 không được refresh

Thêm method vào cùng lớp:

```java
@Test
void forbiddenDoesNotTriggerAnotherTokenRequest() {
    stubToken("access-A");

    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .willReturn(aResponse()
            .withStatus(403)
            .withHeader("WWW-Authenticate",
                    "Bearer error=\"insufficient_scope\"")));

    assertThatThrownBy(() -> client.reserve(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "it-" + UUID.randomUUID()))
        .isInstanceOf(
                org.springframework.web.client.RestClientResponseException.class);

    stub.verify(1, postRequestedFor(
            urlEqualTo("/oauth/token")));
    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations")));
}
```

Status `403` thường thể hiện quyền/scope không đủ, không giải quyết được bằng việc lặp lại một token grant với cùng credentials. Nếu partner contract định nghĩa policy khác, cần ánh xạ thành một test **được xác nhận**, không gán mặc định `403 = invalid_token`.

### 8.4. Token endpoint 400 invalid_client

Nếu token endpoint từ chối credentials:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_client"}
```

Đường resource API **không được gọi**; client nên fail có kiểm soát, phân loại cấu hình credential và không log `client_secret`. Test kiểm tra `stub.verify(0, postRequestedFor(urlEqualTo("/v1/reservations")))`.

Không tự retry liên tục khi client secret sai: điều đó vừa không chữa được nguyên nhân vừa có thể kích hoạt rate limits hoặc security alarms.

## 9. Trace context: correlation ID khác distributed trace

### 9.1. Correlation ID

`X-Correlation-Id` là quy ước ứng dụng, ví dụ:

```http
X-Correlation-Id: order-9a870f10
```

Nó giúp gắn các log/call/DB effects vào một request, nhưng không định nghĩa chuẩn về parent-child span, sampling và propagation. Tên header và policy là **hợp đồng của hệ thống**, không phải HTTP/OAuth chuẩn bắt buộc.

Nếu request inbound không có correlation ID, gateway/service có thể tạo một ID mới. Nếu inbound có, phải validate độ dài/ký tự và có chính sách tin cậy để tránh log injection hoặc gắn nhầm tenant. Correlation ID không được dùng làm authorization check.

### 9.2. W3C `traceparent`

Một header theo W3C Trace Context có dạng:

```http
traceparent: 00-2c10db8f39bb4f07a198a4de156de21b-04857201d1c8a978-01
```

Các phần:

| Phần | Độ dài/ý nghĩa theo version 00 |
| --- | --- |
| `00` | Version |
| `2c10db8f39bb4f07a198a4de156de21b` | trace-id 16 bytes, 32 hex characters, không all-zero |
| `04857201d1c8a978` | parent-id 8 bytes, 16 hex characters, không all-zero |
| `01` | trace-flags, ví dụ bit sampled |

**Quan trọng:** Khi outbound span được tạo, `trace-id` thường được giữ qua request chain, còn `parent-id` trong header outbound là **span ID hiện tại phù hợp với propagation**, không nhất thiết bằng giá trị parent-id inbound. Không test “outbound traceparent phải byte-for-byte bằng inbound traceparent”. Điều đó có thể cấm instrumentation tạo child span đúng.

### 9.3. Propagation nên do instrumentation quản lý

Với Spring Boot + Micrometer Observation/Tracing, HTTP client được tạo bằng `RestClient.Builder` do Spring quản lý có thể nhận observation/tracing customizers **khi dependencies, tracing bridge và propagator được cấu hình đầy đủ**. Khi đó framework thường có thể inject `traceparent`/`tracestate` theo tracing context hiện hành.

Đừng tự nối `traceparent` từ một request header chưa validate lên mọi downstream call; cũng đừng tạo trace ID bằng random string sai định dạng.

Ví dụ test **chỉ áp dụng khi instrumentation W3C propagation đã được bật**:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

@Autowired Tracer tracer;

@Test
void propagatesW3cTraceContextWhenInstrumented() {
    stubToken("access-A");
    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .willReturn(okJson("""
                {"reservationId":"res-trace","state":"RESERVED"}
                """)));

    Span span = tracer.nextSpan().name("it-partner-call").start();
    try (Tracer.SpanInScope ignored = tracer.withSpan(span)) {
        client.reserve(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "it-" + UUID.randomUUID());
    } finally {
        span.end();
    }

    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("traceparent",
            matching("^00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}$")));
}
```

Đoạn này là **method mở rộng** của test class có WireMock server và token stub. Nó cần Micrometer Tracing/bridge, propagator W3C và instrumented RestClient bean/builder. Nếu project chưa bật tracing, test có thể fail đúng vì chưa có `traceparent`; **không** khẳng định mặc định mọi Spring Boot app phát header đó.

Khi cần xác minh **cùng trace**, kiểm tra outbound trace ID bằng `span.context().traceId()` (có điều chỉnh representation theo exporter/bridge) thay vì chỉ regex, và kiểm tra parent-child relation bằng tracing SDK/test collector nếu nằm trong phạm vi. Chỉ regex format không chứng minh các span thuộc đúng cây trace.

### 9.4. Baggage và PII

Không truyền bearer token, user email, raw customer ID có tính định danh, account number hoặc secrets trong `baggage`/`tracestate` để “debug thuận tiện”. Các header tracing có thể đi xuyên nhiều ranh giới mạng, được collector/exporter lưu dài hạn.

Tối thiểu hóa metadata, kiểm soát sampling, trust boundary và giới hạn kích thước header. Correlation ID/test ID có thể giúp liên kết sự kiện, nhưng cũng cần chính sách log retention.

## 10. Truy vết một lần retry mà không đánh đồng request

Một retry có thể có:

- **Một business operation** (`requestId` không đổi).
- **Hai HTTP attempts** đến provider (lần đầu dùng token A, lần hai token B).
- **Hai outbound HTTP spans** dưới cùng trace hoặc trong span điều phối theo instrumentation.
- **Một kết quả reservation cuối** theo idempotency policy.
- **Một transaction/order** trong PostgreSQL theo business invariant.

```mermaid
flowchart TD
    A["Order request<br/>requestId=K"] --> B["Partner attempt #1<br/>Bearer A"]
    B --> C["401 invalid_token"]
    C --> D["Acquire token B"]
    D --> E["Partner attempt #2<br/>Bearer B, same K"]
    E --> F["201 reservation R"]
    F --> G["OrderService outcome"]
    G --> H[("PostgreSQL / outbox")]
    A -.-> T["Correlation ID / Trace ID"]
    T -.-> B
    T -.-> D
    T -.-> E
    T -.-> G
```

Khi debug, phân biệt `operationId`, `attemptNumber`, `traceId` và `partnerRequestId`. Không dùng một header tùy biến để thay thế mọi khái niệm.

**Một trace đầy đủ** có thể ghi attempt #1 lỗi authentication và attempt #2 thành công. Nếu log của API chỉ ghi “201 success” mà không có trace/correlation với token refresh, vấn đề refresh storm có thể bị bỏ sót.

## 11. Retry có thể gây duplicate side effect

### 11.1. Tại sao chỉ retry sau 401 vẫn phải cẩn thận?

Một số provider có hợp đồng 401 nghĩa là request bị từ chối **trước khi xử lý**; một số gateway hoặc luồng multi-hop có thể phức tạp hơn. Nếu client không thể chắc request POST đã được xử lý hay chưa (đặc biệt khi timeout), việc gửi lại có thể đặt chỗ/charge hai lần.

**Hợp đồng idempotency** nên xác định:

- Cùng key và cùng payload: trả cùng reservation hoặc kết quả tương đương đã ghi.
- Cùng key nhưng payload khác: từ chối xung đột theo policy.
- Thời hạn lưu idempotency key: đủ cho retry window.
- Retry từ nhiều app instances dùng **cùng key nghiệp vụ**.
- Mức uniqueness ở provider và dữ liệu local.

`Idempotency-Key` là một HTTP convention được nhiều API áp dụng, nhưng **không phải mọi provider tự bảo đảm semantics** chỉ vì header có mặt. Phải xác nhận với provider contract.

### 11.2. Lỗi timeout là trạng thái không chắc chắn

Ví dụ:

```text
Client sends POST reservation
Provider commits reservation
Network drops response
Client sees timeout
```

Client không biết chắc provider đã tạo reservation hay chưa. Nếu retry bằng key mới, có thể tạo duplicate. Nếu dùng key cũ và provider hỗ trợ idempotency bền vững, có thể lấy lại kết quả. Nếu không có idempotency, cần **query status/reconcile**.

Một test WireMock trả timeout chỉ chứng minh client xử lý timeout theo policy; nó **không** tự chứng minh cơ chế idempotency của provider sandbox thật.

### 11.3. Không refresh token khi gặp mọi lỗi

| Tình trạng | Nên cân nhắc | Không nên làm |
| --- | --- | --- |
| 401 Bearer `invalid_token` | Xin token mới, retry một lần **nếu an toàn** | Loop vô hạn |
| 401 không có challenge hợp lệ | Phân tích auth contract, fail có chẩn đoán | Tự giả định expired token |
| 403 `insufficient_scope` | Xử lý quyền/configuration | Refresh lặp lại cùng scope |
| 400 invalid payload | Sửa request/mapping | Xin token mới |
| 409 conflict | Áp dụng business/idempotency contract | Auto retry với key mới |
| 429 rate limit | Respect `Retry-After`, rate limiting/jitter và budget | Coi là expired token |
| 500/503 provider | Retry có chọn lọc với idempotency và deadline | Retry vô hạn hoặc bỏ qua transaction |
| Socket timeout/reset | Kiểm tra uncertain outcome/reconciliation | Mặc định thao tác chưa xảy ra |

## 12. Spring Security OAuth2 Client: khi nào nên dùng công cụ chuẩn?

Mã `PartnerTokenProvider` ở trên dạy rõ cơ chế, nhưng một dự án Spring Boot dùng OAuth2 client nên cân nhắc Spring Security OAuth2 Client hỗ trợ:

- Client registration/provider metadata.
- `OAuth2AuthorizedClientManager` hoặc biến thể phù hợp môi trường servlet/reactive.
- `client_credentials` và grant providers phù hợp.
- Authorized client service/repository lưu token/expiry.
- Failure handler để loại authorized client hỏng theo policy.
- Tích hợp `WebClient`/`RestClient` qua interceptor/filter phù hợp Spring Security **và phiên bản**.

**Không copy nguyên cấu hình từ ứng dụng WebFlux sang Servlet**: `ReactiveOAuth2AuthorizedClientManager` và servlet `OAuth2AuthorizedClientManager` có API và storage context khác nhau.

### 12.1. Cấu hình client registration minh họa

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          reservation-partner:
            provider: reservation-auth
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope: reservations.write
        provider:
          reservation-auth:
            token-uri: ${PARTNER_TOKEN_URL}
```

Đây là **cấu hình registration**, không đủ để khẳng định mọi outbound RestClient request tự nhận token. Cần gắn OAuth2 request interceptor/filter đúng bean, client registration ID và authorized client manager theo bản Spring Security của dự án.

Integration test vẫn giữ nguyên nguyên tắc: WireMock token endpoint và partner API, kiểm tra **HTTP header thực**, số lần cấp token, refresh invalidation và auth/trace propagation. Dùng thư viện chuẩn không loại bỏ nhu cầu kiểm thử.

### 12.2. Đừng truyền sai principal context

`client_credentials` thể hiện ứng dụng, không nhất thiết gắn với một user đang đăng nhập. Khi scheduled job hoặc message consumer không có HTTP security context, phải thiết kế authorized client manager/registration hoạt động được cho service principal đúng cách.

Một bài test chỉ chạy thành công trong controller có authenticated user, nhưng thất bại trong Kafka consumer không có user session, có thể là **lỗi chọn OAuth2 client context**. Thêm test gọi client từ background job/consumer context khi use case yêu cầu.

## 13. Kết hợp PostgreSQL Testcontainers: auth lỗi không được tạo trạng thái nửa vời

### 13.1. Ranh giới phải nói rõ

Giả sử OrderService cần:

1. Nhận `requestId`.
2. Ghi ý định/order trong PostgreSQL.
3. Gọi provider đặt reservation.
4. Cập nhật order state hoặc ghi outbox event theo kết quả.

Một database transaction **không tự bao trùm** provider HTTP bên ngoài. Gắn `@Transactional` quanh method có HTTP POST không làm provider rollback khi PostgreSQL rollback.

Với failure mode `401 invalid_token` sau đó retry thành công, test cần xác minh:

- Không có **hai order rows** cho một `requestId`.
- Không có **hai reservation business effects** theo provider's idempotency policy.
- Local state chuyển thành `RESERVED` chỉ khi kết quả được xác nhận.
- Nếu provider vẫn lỗi, local state phản ánh `PENDING`/`FAILED`/`UNKNOWN` theo contract, không giả vờ thành công.
- Correlation ID có mặt ở HTTP request và các logs/event theo trace policy.

### 13.2. Bảng kịch bản tích hợp

| Kịch bản | HTTP stub | PostgreSQL evidence | Ý nghĩa |
| --- | --- | --- | --- |
| Token A hợp lệ | 201 | 1 order, 1 reservation state | Auth header + persistence đúng |
| Token A hết hiệu lực, B hợp lệ | 401 → 201 | Không tạo duplicate order | Refresh/retry giữ business identity |
| Token endpoint invalid_client | 400 | Không claim RESERVED | Fail an toàn, không lộ secret |
| Partner 403 | 403 | Không vượt quyền/tạo reservation giả | Error mapping đúng |
| Partner timeout sau khi có thể commit | Timeout | Trạng thái UNKNOWN/PENDING hoặc reconcile theo contract | Không suy là chắc thất bại |
| Event outbox cần publish | 201 + DB commit | Outbox row đúng correlation | Chưa chứng minh Kafka đã nhận |

### 13.3. Ví dụ extension: live HTTP + DB assertions

Nếu Spring Boot ứng dụng thật có `POST /orders`, PostgreSQL Testcontainers và WireMock partner server:

```java
// Mẫu thân method: @SpringBootTest(RANDOM_PORT),
// @ServiceConnection PostgreSQLContainer và WireMock đã nối
// qua @DynamicPropertySource. http/jdbc đã được inject.

UUID requestId = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();

wireMock.stubFor(post(urlEqualTo("/oauth/token"))
        .willReturn(okJson("""
                {"access_token":"access-test",
                 "token_type":"Bearer","expires_in":3600}
                """)));

wireMock.stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-test"))
        .withHeader("X-Correlation-Id",
                equalTo(correlationId))
        .willReturn(okJson("""
                {"reservationId":"res-501","state":"RESERVED"}
                """)));

try {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.set("X-Correlation-Id", correlationId);

    HttpEntity<Map<String, Object>> request = new HttpEntity<>(
            Map.of("requestId", requestId.toString(),
                   "sku", "SKU-IT", "quantity", 1),
            headers);

    ResponseEntity<Map> response = http.postForEntity(
            "/orders", request, Map.class);

    assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

    Integer stored = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE request_id = ? AND status = 'RESERVED'
            """, Integer.class, requestId);
    assertThat(stored).isEqualTo(1);

    wireMock.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("X-Correlation-Id",
                equalTo(correlationId)));
} finally {
    jdbc.update("DELETE FROM orders WHERE request_id = ?",
            requestId);
}
```

**Đây là một skeleton mở rộng, không phải class hoàn chỉnh:** cần `WireMockServer wireMock`, `TestRestTemplate http`, `JdbcTemplate jdbc`, imports, schema migration và client/service thật; bổ sung outbox cleanup theo FK nếu app có bảng liên quan. Status/table fields là **hợp đồng giả định**.

### 13.4. Về transaction và cleanup

Với `@SpringBootTest(RANDOM_PORT)`, request HTTP server chạy trong transaction/thread riêng. `@Transactional` trên JUnit method **không rollback** dữ liệu đã commit phía server.

Tạo fixture có commit trước request; dùng `requestId`/SKU riêng; dọn đúng rows do test sở hữu và bảo đảm background relay không tạo race. Không `TRUNCATE` bảng hoặc `FLUSHDB` Redis chia sẻ giữa runners.

Nếu application dùng outbox, transaction local có thể bảo đảm `orders` và `outbox_events` cùng commit, nhưng **không** bảo đảm provider HTTP và PostgreSQL tham gia một distributed transaction.

## 14. Tracing và logging: kiểm tra được mà không lộ token

### 14.1. Log hữu ích

Một log an toàn minh họa:

```text
traceId=2c10db8f39bb4f07a198a4de156de21b
correlationId=it-order-8d93
requestId=3b4a75db-2140-4bee-8179-dd67b45bfc5f
partner=reservation
operation=reserve
attempt=1
result=HTTP_401_INVALID_TOKEN
tokenRenewal=started

traceId=2c10db8f39bb4f07a198a4de156de21b
correlationId=it-order-8d93
requestId=3b4a75db-2140-4bee-8179-dd67b45bfc5f
partner=reservation
operation=reserve
attempt=2
result=HTTP_201
tokenRenewal=completed
```

Không log access token thật, refresh token, Basic authorization, client secret hoặc full request/response headers không được redact.

### 14.2. Kiểm thử log redaction là một bài riêng

Có thể dùng test appender hoặc capture log ở môi trường cô lập để xác minh token giả `access-A` không xuất hiện trong log khi client nhận 401. Tuy nhiên **không** nên chỉ so một chuỗi trong một logger rồi kết luận toàn bộ HTTP stack không rò secret; cần kiểm soát request/response wire logging, tracing baggage, exception.toString, proxy log và CI artifact.

Một số HTTP client library có thể bật mức log rất chi tiết để debug; cần chặn Authorization và cookies ở mọi tầng theo chính sách production.

### 14.3. Không tự log hết headers để tìm correlation

Khi test fail, report nên cung cấp:

- Correlation ID, trace ID (khi có), business `requestId`.
- Provider path và **host đã xác thực**, không dump URL chứa query secret.
- HTTP status, token renewal attempt count.
- Exception/error category đã chuẩn hóa.
- Kỳ vọng và số request thực tế theo WireMock verify.

Không cung cấp giá trị Authorization, cookie, password hoặc payload chứa PII.

## 15. Timeout và CI: refresh token không được vượt thời gian chờ tổng

Một request trải qua nhiều hop:

```text
Order API
  -> token endpoint (nếu cần)
  -> partner HTTP request #1
  -> token endpoint (nếu 401 invalid_token)
  -> partner HTTP request #2
  -> PostgreSQL transaction/state update
```

Nếu mỗi hop có timeout độc lập rất dài, tổng latency có thể vượt HTTP deadline dù không hop nào “timeout”. Test cần kiểm chứng **total budget** và error handling khi budget bị tiêu hết.

### 15.1. Các timeout khác nhau

| Timeout/deadline | Phạm vi | Lưu ý |
| --- | --- | --- |
| DNS/connect timeout | Kết nối token/provider host | Không giống token TTL |
| Read/response timeout | Chờ token/provider trả | Không bảo đảm request chưa được xử lý |
| OAuth2 token expiry | Validity của access token | Không làm HTTP socket timeout |
| HTTP inbound deadline | Order API phải phản hồi trong giới hạn | Có thể hủy request phía client |
| Retry/backoff budget | Bao nhiêu lần và bao lâu trước khi dừng | Tránh retry storm |
| Awaitility/JUnit deadline | Giới hạn thời gian test quan sát kết quả | Không điều khiển token endpoint |
| Kafka eventual consistency | Outbox relay/consumer hội tụ | Là deadline khác nếu test bao gồm messaging |

Không gọi `Thread.sleep(60_000)` để test token expires; inject `Clock` trong token provider hoặc tạo response ngắn hạn cho bài được kiểm soát. Với HTTP stub, dùng delay/fault injection có deadline để kiểm tra timeout; tách test timeout khỏi test expiry.

### 15.2. Fixture và dynamic port

- WireMock dynamic port để không tranh cổng khi CI chạy song song.
- `@DynamicPropertySource` đăng ký host/port URL **trước khi Spring context tạo HTTP client**.
- Token cache phải reset/cô lập giữa các method; `@DirtiesContext(AFTER_EACH_TEST_METHOD)` là cách dễ hiểu nhưng tốn startup. Suite lớn có thể dùng bean test scope/reset hook riêng với ownership rõ ràng.
- Nếu nhiều classes cùng dùng WireMock static server, context cache cần được quản lý để không trỏ đến server đã dừng.
- Không dùng credentials thật để gọi provider production trong pull request CI.
- Dùng test request IDs và correlation IDs duy nhất để không nhận nhầm request từ bài khác.

### 15.3. Kiểm tra concurrency có kiểm soát

Nếu nhiều request cùng cần token mới:

1. Làm token provider ở trạng thái expired bằng `Clock` có thể điều khiển, hoặc provider stub từ chối token cũ.
2. Dùng barrier để nhiều call bắt đầu gần nhau, không dùng sleep để “tạo race”.
3. Assert không có nhiều hơn số token requests theo policy; kiểm tra số partner attempts và business key.
4. Đảm bảo không xóa token B mới khi một 401 của request dùng token A cũ tới muộn.
5. Quan sát database/provider stubs sau khi các call hoàn tất, không chỉ thread completion.

Bài concurrency có thể đắt và không cần đặt vào mọi PR, nhưng phù hợp khi hệ thống có traffic cao hoặc đã từng gặp token renewal storm.

## 16. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách kiểm thử/sửa |
| --- | --- | --- |
| Mock `PartnerClient` khi muốn kiểm header | Header bị bỏ qua mà test vẫn pass | HTTP server stub và request verification |
| Cho rằng client credentials dùng refresh token | Viết sai OAuth grant/token storage | Phân biệt re-authorization với refresh-token rotation |
| Đưa client secret vào Bearer header | Lộ secret và resource auth sai | Token endpoint client auth, resource dùng access token |
| Forward inbound Authorization sang provider bất kỳ | Token sai audience hoặc rò credential | Token riêng per provider, allowlisted destination |
| Catch mọi 401 rồi retry vô hạn | Bão token requests, che cấu hình sai | Chỉ invalid_token theo policy, tối đa một lần |
| Gặp 403 thì refresh lại | Không sửa thiếu quyền, tăng tải | Fail/map `insufficient_scope` |
| Retry POST sinh key mới | Duplicate reservation/charge | Giữ nguyên idempotency key và kiểm provider contract |
| Chỉ assert method gọi một lần | Không chứng minh HTTP/headers | Verify token request và resource requests thực |
| Token hết hạn đúng mốc nhưng test sleep quá sát | Flaky vì clock/network | Clock injectable, expiry skew |
| Mọi thread cùng xin token | Refresh storm/rate limit | Single-flight/locking và concurrency test |
| Clear cache khi 401 của token A dù cache đã có B | Xóa token mới hợp lệ | Compare-and-invalidate |
| Assert outbound traceparent bằng inbound nguyên xi | Cấm child span hợp lệ | Kiểm trace ID/span relation theo instrumentation |
| Đặt PII/secret trong baggage | Rò dữ liệu qua nhiều service/collector | Baggage allowlist, redaction |
| Xem correlation ID là auth | Bị giả mạo/nhầm quyền | Dùng auth token, correlation chỉ để truy vết |
| Auto-follow redirect cross-host | Có thể rò Authorization | Enforce redirect policy, allowlist host |
| Token stub trả 200 không match header mà test vẫn pass | Stub quá rộng, che lỗi | Strict stub matcher + verify request count |
| HTTP 201 rồi kết luận PostgreSQL/Kafka đã hoàn tất | Bỏ sót transaction/async boundaries | Query DB sau commit, Kafka test riêng |
| Dùng transaction JUnit để rollback live HTTP | Server data vẫn commit | Cleanup explicit theo business key |
| In toàn bộ HTTP headers khi test fail | Lộ bearer/secret trong CI | Redacted diagnostics |
| Không phân biệt timeout và 401 | Retry sai nhánh | Fault injection riêng cho network và auth |

## 17. Bài tập thực hành: Payment Authorization Client

**Bối cảnh:** `PaymentService` dùng provider bên ngoài để authorize số tiền, truy cập qua OAuth2 client credentials. Order được lưu trong PostgreSQL; kết quả authorization ảnh hưởng trạng thái `PENDING_PAYMENT`, `AUTHORIZED` hoặc `FAILED`. Một outbox event sẽ kích hoạt workflow kế tiếp sau khi trạng thái local commit.

### 17.1. Hợp đồng bài tập

- `POST /payments/authorizations` gửi `Authorization: Bearer <accessToken>`, `Idempotency-Key` bằng `paymentAttemptId`, `X-Correlation-Id` và trace context do instrumentation quản lý.
- Token endpoint `POST /oauth/token` yêu cầu `grant_type=client_credentials`.
- 401 `Bearer error="invalid_token"` cho phép xin token mới và retry **một lần** với cùng paymentAttemptId.
- 403 `insufficient_scope` không refresh.
- 429 và 503 được xử lý theo timeout/backoff/idempotency policy riêng; không coi là expired token.
- Nếu socket timeout sau khi gửi payment request, payment state là **không chắc chắn** cho đến khi reconcile, không mặc định charge chưa xảy ra.
- Không log access token, secret hoặc raw PAN/card data.

### 17.2. Ma trận kiểm thử

| Case | Stub token | Stub payment | Assert HTTP và side effect |
| --- | --- | --- | --- |
| P01 — success | Token A, 3600s | 201 AUTHORIZED | Bearer A, paymentAttemptId, correlation; DB AUTHORIZED |
| P02 — reuse | Token A một lần | Hai payment intents khác nhau | Token endpoint gọi một lần, keys khác nhau |
| P03 — refresh | A rồi B | 401 invalid_token → 201 | Hai token calls; hai payment calls; **same key** |
| P04 — retry vẫn 401 | A rồi B | 401 → 401 | Dừng tại attempt 2, không vòng lặp |
| P05 — thiếu quyền | A | 403 insufficient_scope | Token endpoint một lần; DB không giả AUTHORIZED |
| P06 — client secret sai | 400 invalid_client | Không gọi payment | Fail an toàn, không log secret |
| P07 — rate limit | A | 429 Retry-After | Không tự refresh; timeout budget được tôn trọng |
| P08 — uncertain timeout | A | Delay/connection reset | DB state UNKNOWN/PENDING + reconciliation |
| P09 — tracing | A | 201 | trace ID/correlation xuyên hop, không truyền PII |
| P10 — concurrent expiry | A hết hạn | N requests | Tránh refresh storm, không duplicate charge |

### 17.3. Nhiệm vụ

1. Dùng WireMock hoặc MockWebServer để dựng token endpoint và payment API ở dynamic ports.
2. Dùng RestClient/WebClient thật và test đúng `Authorization`, `Content-Type`, `Idempotency-Key`, `X-Correlation-Id`.
3. Cài policy cấp token mới qua client credentials hoặc dùng Spring Security OAuth2 Client theo framework đã chọn.
4. Viết test token A bị 401 invalid_token, token B thành công; xác minh **số request** và **key giống nhau**.
5. Viết test 403, invalid_client và timeout; không dùng chung một expected exception cho các loại lỗi.
6. Dùng PostgreSQL Testcontainers để kiểm tra trạng thái local sau HTTP transaction; tách 201 authorized khỏi 202 accepted.
7. Nếu có outbox/Kafka, kiểm tra outbox trong DB trước, sau đó broker/consumer ở test riêng với polling.
8. Kiểm tra logging/diagnostics không chứa token giả `access-A`, `it-secret` hoặc credential khác.
9. Thiết kế test rotation nếu provider hỗ trợ refresh-token grant, nhưng **không** áp dụng flow đó cho client-credentials mặc định.
10. Ghi rõ chỗ nào cần sandbox provider để xác minh thực tế scope, audience, mTLS, TTL và idempotency.

### 17.4. Hướng giải logic

```text
receive payment authorization command
    -> validate business input, requestId
    -> get usable access token from authorized client
    -> POST /authorizations with Bearer + same idempotency key
    -> 201: record AUTHORIZED using DB transaction
    -> 401 invalid_token:
         invalidate rejected token only
         reacquire token
         retry once with SAME business key
         if still rejected: fail safely
    -> 403: fail authorization policy; NO token refresh
    -> 429/503: apply separate safe retry policy/budget
    -> timeout after send: mark UNKNOWN/PENDING, reconcile
    -> write outbox atomically with local state transition
    -> relay/consumer operate asynchronously afterwards
```

**Câu hỏi tự đánh giá:**

1. **Access token khác client secret thế nào?** Access token được resource API chấp nhận theo scope/audience; client secret dùng xác thực ứng dụng ở token endpoint, không forward trực tiếp tới resource.
2. **Client credentials có phải dùng refresh token không?** Không mặc định; thường xin access token mới bằng chính client credentials.
3. **Tại sao không refresh mọi 401?** Vì 401 có thể do audience, issuer, credentials hoặc policy khác; chỉ retry theo contract và dấu hiệu phù hợp.
4. **403 insufficient_scope có giải quyết bằng token renewal không?** Thường không; cần đúng quyền/scope/registration.
5. **Vì sao giữ nguyên Idempotency-Key khi retry?** Để provider nhận diện cùng một ý định thao tác và tránh duplicate side effect, nếu provider hỗ trợ.
6. **Vì sao traceparent outbound có thể khác inbound?** Instrumentation có thể tạo child span, làm thay parent-id trong cùng trace.
7. **Một WireMock test pass có chứng minh provider thật chấp nhận JWT không?** Không; nó chứng minh HTTP behavior với stub theo contract.
8. **Vì sao HTTP timeout không có nghĩa provider chưa charge?** Request có thể đã được xử lý nhưng response bị mất trên đường về.
9. **Tại sao không log bearer token để debug 401?** Vì người đọc log có thể dùng token như credential.
10. **Khi nào cần PostgreSQL/Kafka integration test?** Khi mục tiêu bao gồm transaction local, outbox, publish hoặc consumer effect, không chỉ outbound header.

## 18. Checklist trước khi đưa HTTP external-service auth test vào CI

- [ ] Tôi xác định grant flow: client credentials, authorization code + refresh token, token exchange hay API key.
- [ ] Token endpoint và resource endpoint có **base URL/host tách biệt**, được cấu hình và allowlist.
- [ ] Test dùng client HTTP thật, không mock chính interceptor/filter muốn kiểm tra.
- [ ] Token request có đúng grant, client auth, content type và phạm vi theo provider contract.
- [ ] `Authorization` của resource request có đúng Bearer token, không duplicate scheme hoặc lộ client secret.
- [ ] Access token được cache đến gần expiry, có skew và test đồng hồ deterministically.
- [ ] Nếu có 401 invalid_token, token bị từ chối được invalidate có điều kiện, renewal đúng policy và retry tối đa giới hạn.
- [ ] 403/429/5xx/timeout không bị coi tự động là lý do refresh token.
- [ ] Idempotency key giữ nguyên khi retry cùng business intent; provider contract thực sự hỗ trợ semantics đó.
- [ ] Trường hợp replay với payload khác và timeout uncertain outcome có giải pháp riêng.
- [ ] Correlation ID đúng request/call chain; không dùng làm auth hoặc chứa PII.
- [ ] Với distributed tracing, test đúng W3C trace relationship, không đòi traceparent outbound giống inbound từng byte.
- [ ] Không truyền secret/token/user PII qua baggage, tracestate hoặc query params.
- [ ] HTTP stubs có request matching chặt và verify số lần token/resource requests.
- [ ] Stub dynamic ports và `@DynamicPropertySource` không trỏ tới production domain.
- [ ] Token cache, Spring context cache và stub lifecycle được cô lập giữa test methods/classes.
- [ ] HTTP connect/read timeouts, retry budget và JUnit/Awaitility deadline có giới hạn.
- [ ] Một provider timeout được xử lý như **uncertain outcome** khi có thể đã có side effect.
- [ ] Nếu kiểm DB, dùng PostgreSQL Testcontainers, fixture commit và query state sau response đúng ranh giới transaction.
- [ ] Nếu kiểm Kafka/outbox, không suy từ outbox row rằng consumer đã xử lý.
- [ ] Cleanup theo requestId/business key, không truncate/xóa resource được dùng chung.
- [ ] Auth error/log/trace không in Authorization, refresh token, password hoặc client secret.
- [ ] Sandbox/provider test chỉ dùng credential/scope được cấp và dữ liệu an toàn.
- [ ] Báo cáo CI ghi rõ trường hợp token issue/reuse/renewal, số attempts, correlation và error category đã che secret.
- [ ] Kết luận nêu đúng **ranh giới đã chạy**: HTTP stub, Spring integration, sandbox hay full workflow.

## Ghi nhớ

Một kiểm thử HTTP client với dịch vụ ngoài phải nhìn xa hơn “method đã được gọi”: nó cần chứng minh **Authorization header thật**, luồng cấp access token, hành vi **401 invalid_token → renew → retry có kiểm soát**, và sự liên tục của **idempotency key, correlation ID, distributed trace**. Đừng nhầm access token với refresh token hay client-credentials re-authorization, đừng refresh mọi lỗi 4xx và đừng forward bearer token sang host không tin cậy. Dùng **Spring TestContext, JUnit và WireMock** để kiểm tra HTTP wire behavior; mở rộng bằng **PostgreSQL/Kafka Testcontainers** khi mục tiêu bao gồm transaction, outbox và consumer. Với fixture riêng, dynamic endpoint, timeout budget và log được redact, bài integration test sẽ đáng tin cậy và an toàn hơn trong CI.
