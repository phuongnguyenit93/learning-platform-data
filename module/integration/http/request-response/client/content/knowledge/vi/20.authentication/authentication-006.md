# Refresh token và làm mới access token theo khả năng của luồng OAuth

## 1. Bối cảnh: access token hết hạn nhưng người dùng chưa cần đăng nhập lại

Bài thuộc chương **Xác thực** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Khi thiết kế HTTP client tích hợp dịch vụ, ứng dụng phải quản lý URI, method, header, phản hồi, xác thực, timeout, retry và kết nối. Với OAuth 2.0, access token thường có thời hạn ngắn; refresh token (nếu authorization server cấp) cho phép client xin access token mới mà không yêu cầu người dùng thực hiện lại toàn bộ authorization flow.

Ví dụ một ứng dụng quản lý đơn hàng gọi Partner API bằng Bearer token. Access token hết hạn sau 10 phút, nhưng người dùng vẫn đang đăng nhập và quyền truy cập chưa bị thu hồi. Ứng dụng có thể dùng refresh token tại **authorization server** để lấy access token mới, sau đó tiếp tục gọi **resource server**. Hai đích này có vai trò khác nhau:

- **Access token** được gửi tới resource server để truy cập tài nguyên được cho phép.
- **Refresh token** chỉ được gửi tới authorization server tại token endpoint để xin token mới.
- **Client credentials** xác thực client với authorization server khi loại client và chính sách cấp token yêu cầu.
- **User authorization** xác định người dùng đã đồng ý cấp quyền nào; refresh token không tự mở rộng quyền đó.

Sau bài học, bạn có thể phân biệt hai loại token, xác định flow có thể cấp refresh token, thực hiện refresh grant, quản lý rotation và cache, xử lý request đồng thời, phân loại 401/403 và tích hợp Spring Security OAuth2 Client.

**Phạm vi:** OAuth 2.0 theo RFC 6749, Bearer token theo RFC 6750, Java 17+ và Spring Security OAuth2 Client tương thích với Spring Boot của dự án. Chi tiết extension/provider policy phải được đối chiếu với authorization server và phiên bản thư viện đã khóa. Không giả định mọi nhà cung cấp có cùng chính sách refresh token.

## 2. Access token và refresh token có nhiệm vụ khác nhau

```mermaid
sequenceDiagram
    participant C as OAuth client / ứng dụng
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Authorization flow / token request
    AS-->>C: Access token + có thể có refresh token
    C->>RS: API request với Bearer access token
    RS-->>C: Resource response
    Note over C: Access token sắp hết hạn
    C->>AS: grant_type=refresh_token + refresh_token
    AS-->>C: Access token mới + có thể refresh token mới
    C->>RS: Request tiếp theo với access token mới
    RS-->>C: Resource response
```

| Thuộc tính | Access token | Refresh token |
|---|---|---|
| Mục đích | Truy cập resource server | Xin access token mới tại authorization server |
| Nơi gửi | Header Authorization tới API đích được phép | Body form của token request tới token endpoint |
| Thời hạn | Thường ngắn hơn, do authorization server quyết định | Có thể dài hơn, có thể hết hạn hoặc bị thu hồi |
| Quyền | Scope/audience/resource được cấp | Tiếp tục authorization đã cấp trong phạm vi chính sách |
| Mức độ nhạy cảm | Nhạy cảm | **Rất nhạy cảm**, vì có thể tạo access token mới |
| Gọi API trực tiếp? | Có, nếu token hợp lệ cho API | Không |

**Không gửi refresh token trong header Authorization của resource API.** Resource server không phải nơi nhận refresh token. Không đính refresh token vào mọi request interceptor hoặc WebClient filter.

### 2.1. Refresh token không phải lúc nào cũng được cấp

Refresh token là tùy chọn theo authorization server và grant:

- **Authorization Code Grant:** server có thể cấp refresh token khi policy, consent và client configuration cho phép.
- **Device Authorization Grant:** có thể cấp refresh token tùy chính sách server.
- **Client Credentials Grant:** thông thường client xin access token mới bằng chính grant client credentials khi token cũ hết hạn; không nên giả định có refresh token.
- **Implicit Grant:** không phải lựa chọn phù hợp cho ứng dụng mới; không dựa vào flow này để thiết kế refresh token.
- **Password Grant:** đã bị loại khỏi khuyến nghị OAuth hiện đại; không dùng làm nền tảng cho thiết kế mới.

Nếu client credentials không có refresh token, **lấy access token mới bằng client credentials flow**. Không gọi refresh grant với một refresh token không tồn tại.

### 2.2. Refresh không tự mở rộng scope

Refresh grant không phải cách xin thêm quyền tùy ý. Theo OAuth 2.0, nếu client gửi scope khi refresh, scope được yêu cầu không được vượt quá scope đã được authorization ban đầu cấp. Nếu bỏ scope, authorization server áp dụng phạm vi ban đầu theo quy tắc của nó.

Ngoài scope, authorization server/resource server có thể ràng buộc token với audience, resource, tenant, client hoặc sender constraint. Access token được cấp cho Inventory API không tự có quyền gọi Payment API.

### 2.3. Client authentication khác user authorization

Một confidential client có thể cần xác thực tại token endpoint bằng HTTP Basic, private_key_jwt, mTLS hoặc phương thức đã đăng ký. Đây là danh tính **ứng dụng**, khác với authorization của người dùng.

Không đưa client secret vào browser/mobile app công khai như thể đó là confidential client. Public client không thể giữ một client secret tĩnh đáng tin cậy; việc dùng refresh token cho public client cần các biện pháp bảo vệ bổ sung theo chính sách server, như rotation hoặc sender-constrained token.

## 3. Refresh token grant hoạt động ra sao?

Khi access token gần hết hạn, client gửi token request dạng application/x-www-form-urlencoded tới **token endpoint**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=refresh_token&refresh_token=<refresh-token>
```

Authorization server xác minh:

1. Refresh token có hợp lệ, còn hiệu lực và chưa bị thu hồi/reuse không.
2. Refresh token có được cấp cho client đang xác thực không.
3. Authorization/consent tương ứng còn hiệu lực không.
4. Scope/resource/audience yêu cầu có nằm trong phạm vi cho phép không.
5. Các chính sách bổ sung (rotation, mTLS/DPoP binding, tenant/session policy) có được thỏa mãn không.

Response thành công có dạng khái quát:

```json
{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<new-refresh-token>",
  "scope": "orders.read inventory.read"
}
```

Các trường cụ thể phụ thuộc authorization server. Trường refresh_token trong response **có thể có hoặc không**. Nếu server cấp refresh token mới theo rotation, client phải lưu token mới và ngừng sử dụng token cũ theo contract. Nếu server không cấp token mới, không tự xóa token cũ trừ khi policy/provider yêu cầu.

### 3.1. Việc client cần làm sau response thành công

- Xác minh response đến từ đúng HTTPS token endpoint và client authentication đúng cấu hình.
- Kiểm tra token_type, access_token, expires_in và các trường bắt buộc theo contract.
- Nếu có refresh token mới, **thay thế token cũ an toàn và bền vững** trước khi request tiếp theo dùng trạng thái mới.
- Tính thời điểm refresh tiếp theo sớm hơn expiry một khoảng đệm.
- Cập nhật token cache theo principal/client registration/tenant/scope/resource.
- Không log access token, refresh token, client secret hoặc raw token response.
- Không trả token response cho browser/API caller nếu không thuộc hợp đồng sản phẩm.

### 3.2. Ví dụ token request với RestClient

Ví dụ cho confidential client được phép dùng HTTP Basic tại token endpoint. Dùng TLS và secret lấy từ secret manager/configuration được bảo vệ; không hard-code secret vào source code.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

public final class OAuthTokenEndpointClient {

    public record TokenResponse(
            @JsonProperty("access_token") String accessToken,
            @JsonProperty("token_type") String tokenType,
            @JsonProperty("expires_in") Long expiresIn,
            @JsonProperty("refresh_token") String refreshToken,
            @JsonProperty("scope") String scope) {}

    private final RestClient tokenClient;
    private final String clientId;
    private final String clientSecret;

    public OAuthTokenEndpointClient(
            RestClient tokenClient,
            String clientId,
            String clientSecret) {
        this.tokenClient = tokenClient;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public TokenResponse refresh(String currentRefreshToken) {
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("grant_type", "refresh_token");
        form.add("refresh_token", currentRefreshToken);

        return tokenClient.post()
                .uri("/oauth2/token")
                .headers(headers -> headers.setBasicAuth(
                        clientId, clientSecret))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(form)
                .retrieve()
                .body(TokenResponse.class);
    }
}
```

tokenClient phải được tạo với baseUrl trỏ tới token endpoint host đã được cấu hình tin cậy và request factory có connect/response timeout. Secret nên được cung cấp qua secret manager hoặc cơ chế quản lý secret tương ứng; constructor chỉ minh họa dependency injection.

**Giới hạn của ví dụ:** Nó chưa xử lý rotation persistence, refresh concurrency, invalid_grant, timeout sau khi server đã rotate token, scope validation hoặc retry. Không đặt method này vào interceptor chạy cho mọi request; hãy đặt trong token manager có trạng thái và đồng bộ.

### 3.3. Client authentication không phải lúc nào cũng HTTP Basic

OAuth client có thể xác thực tại token endpoint bằng phương thức đã đăng ký: client_secret_basic, client_secret_post, private_key_jwt, mTLS hoặc cơ chế khác theo provider. Dùng đúng phương thức đã đăng ký. Không gửi client secret trong body nếu provider đã hỗ trợ và cấu hình HTTP Basic/private-key/mTLS phù hợp.

Public client không có secret bí mật. Với public client, gửi client_id theo contract và áp dụng biện pháp bảo vệ refresh token được authorization server yêu cầu; không tự chế client secret tĩnh để giả lập confidential client.

## 4. Rotation: refresh token cũ có thể bị vô hiệu hóa

Với **refresh token rotation**, mỗi lần refresh thành công authorization server phát token mới và vô hiệu hóa token cũ. Cơ chế này giảm tác động của refresh token bị đánh cắp: nếu token cũ bị sử dụng lại, server có thể phát hiện replay và thu hồi token family/session liên quan.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh với RT-1
    AS->>AS: Xác thực RT-1, đánh dấu đã dùng
    AS-->>C: AT-2 + RT-2
    Note over C: Lưu RT-2, ngừng dùng RT-1
    C->>AS: Refresh với RT-2
    AS-->>C: AT-3 + RT-3
```

**Quy tắc client:** nếu response có refresh token mới, phải thay thế token hiện tại theo contract. Đừng giữ token cũ làm fallback rồi thử nó sau khi rotation thành công; token cũ có thể đã bị vô hiệu hóa và reuse có thể kích hoạt phát hiện replay.

### 4.1. Rủi ro response refresh bị mất

1. Client gửi refresh bằng RT-1.
2. Authorization server chấp nhận RT-1, phát AT-2 và RT-2, vô hiệu RT-1.
3. Response bị mất trước khi client lưu RT-2.
4. Client chỉ còn RT-1.
5. Client thử RT-1 lần nữa; server có thể trả invalid_grant hoặc phát hiện reuse và thu hồi session/token family.

Đây là kết quả không xác định ở **token lifecycle**. Không retry refresh token cũ vô hạn. Hành vi khôi phục phụ thuộc provider: có thể có grace window, rotation reuse detection, token family revocation hoặc yêu cầu user re-authenticate. Phải đọc tài liệu authorization server.

### 4.2. Lưu token mới phải là một cập nhật nguyên tử

Token state tối thiểu có thể gồm:

```text
registration_id
principal_or_subject_id
tenant_id (nếu có)
access_token (secret)
access_token_expires_at
refresh_token (secret)
token_version / generation
updated_at
```

Khi rotation xảy ra, update access token, expiry, refresh token mới và generation thành **một lần ghi có kiểm soát**. Không ghi access token mới rồi để refresh token cũ trong một bản ghi khác, vì restart hoặc request song song có thể lấy một cặp token không đồng nhất.

Nếu token được lưu trong database, bảo vệ cột token bằng encryption at rest/KMS, quyền truy cập tối thiểu và audit. Nếu token chỉ ở memory cache, cần chấp nhận rằng process restart có thể mất trạng thái hoặc phải nạp lại từ secure store.

### 4.3. Grace period không phải cam kết phổ quát

Một số authorization server có khoảng thời gian cho phép token cũ được dùng lại trong race; một số phát hiện reuse và revoke toàn bộ token family ngay. Client không được tự giả định có grace period. Nếu provider hỗ trợ grace window, phải biết thời lượng, hành vi và giới hạn; vẫn cần single-flight refresh để giảm race.

## 5. Refresh đồng thời: nhiều request cùng phát hiện token sắp hết hạn

Giả sử 50 inbound requests cùng dùng access token AT-1. Khi token sắp hết hạn, tất cả cùng gọi refresh bằng RT-1. Nếu không đồng bộ, có thể có nhiều refresh requests đồng thời dùng cùng RT-1. Một request thành công, các request còn lại có thể bị invalid_grant hoặc reuse detection. Nếu provider revoke token family, cả session có thể mất hiệu lực.

**Giải pháp trong một process: single-flight refresh.** Các caller cùng token key cùng chờ một future/promise đang refresh; chỉ một request token endpoint được gửi.

```mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant R3 as Request 3
    participant M as Token manager
    participant AS as Authorization Server
    R1->>M: AT-1 gần hết hạn
    R2->>M: AT-1 gần hết hạn
    R3->>M: AT-1 gần hết hạn
    M->>AS: Refresh bằng RT-1
    AS-->>M: AT-2 + RT-2, RT-1 bị rotate
    M-->>R1: AT-2
    M-->>R2: AT-2
    M-->>R3: AT-2
```

### 5.1. Mẫu single-flight trong JVM

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;

public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    public CompletableFuture<V> execute(
            K key, Supplier<V> action) {

        CompletableFuture<V> shared = inFlight.computeIfAbsent(
                key, ignored -> {
                    CompletableFuture<V> future =
                            CompletableFuture.supplyAsync(action);
                    future.whenComplete((value, error) ->
                            inFlight.remove(key, future));
                    return future;
                });

        return shared.thenApply(value -> value);
    }
}
```

Đây là **mẫu minh họa**, chưa phải production-ready token manager: supplyAsync mặc định dùng common pool; cần executor riêng, timeout, xử lý cancellation và lifecycle rõ ràng. computeIfAbsent giúp gộp caller trong **một JVM**; nó không phối hợp nhiều pods. Cũng cần phân biệt future của caller với future refresh dùng chung: một caller cancel không nên vô tình hủy refresh đang phục vụ caller khác.

Một triển khai thực tế thường giữ một future chung theo key (registration + principal + tenant + resource/scope), dùng executor được quản lý, và cập nhật token store nguyên tử trước khi future hoàn tất.

### 5.2. Nhiều replicas cần coordination dùng chung

Nếu ứng dụng chạy nhiều pods, single-flight trong memory mỗi pod vẫn cho phép mỗi pod refresh cùng RT-1. Các cách phối hợp có thể gồm:

- Distributed lock có lease/fencing token theo token record.
- Optimistic locking/version trên token row; chỉ một updater được commit generation mới.
- Một token broker/service chịu trách nhiệm refresh tập trung.
- Provider có cơ chế rotation grace/idempotency phù hợp và contract cho phép nhiều refresh đồng thời.

**Distributed lock không tự giải quyết response bị mất sau rotation.** Nếu lock holder chết sau khi server rotate nhưng trước khi persist RT-2, lock hết hạn cũng không giúp biết token mới. Cần recovery policy theo provider và trạng thái UNKNOWN.

### 5.3. Tránh refresh theo từng 401 mà không kiểm tra trạng thái

Nếu resource server trả 401, nhiều request đang chạy có thể cùng phát hiện token invalid. Dùng single-flight refresh và sau khi có token mới, chỉ replay request được phép. Nếu một request đã thử bằng token version 7 nhưng token store hiện là version 8, nó có thể dùng token version 8 sẵn có thay vì kích hoạt refresh lần nữa.

## 6. Cache access token và thời điểm refresh

Access token thường đi kèm expires_in, tính bằng giây từ thời điểm cấp. Client nên refresh **trước** thời điểm hết hạn để tránh request đến resource server đúng lúc token vừa expired.

```text
refresh_at = issued_at + expires_in - safety_skew
```

Ví dụ token sống 600 giây và safety skew 30 giây, client có thể bắt đầu refresh sau khoảng 570 giây. Giá trị skew cần dựa trên latency, clock differences, tải token endpoint và policy; không refresh quá sớm đến mức tạo nhiều token requests không cần thiết.

### 6.1. Dùng monotonic time để đo thời gian sống trong process

Trong JVM, dùng System.nanoTime() để đo elapsed time từ lúc nhận token; không dùng currentTimeMillis() làm đồng hồ duy nhất cho việc so sánh thời lượng vì wall clock có thể bị điều chỉnh.

Token response expires_in là nguồn thông tin chính theo contract. Nếu access token là JWT, claim exp có thể được dùng như thông tin kiểm tra bổ sung sau khi xác minh token theo đúng quy trình, nhưng **không decode JWT rồi coi nó là hợp lệ**. Token opaque không có claim exp mà client đọc được; không giả định tất cả access token là JWT.

### 6.2. Cache key phải cô lập đúng identity và quyền

Không cache một access token toàn cục cho mọi caller. Key cache có thể phải bao gồm:

- Client registration / issuer.
- Principal hoặc subject (đối với delegated/user token).
- Tenant/account nếu hệ thống phân vùng quyền.
- Scope đã cấp hoặc tập scope được yêu cầu.
- Resource/audience nếu authorization server hỗ trợ resource-specific token.

Nếu bỏ principal/tenant khỏi cache key, token của user A có thể bị dùng nhầm cho user B. Nếu dùng một token có scope rộng cho mọi API, có nguy cơ cấp quyền vượt nhu cầu. Token cache phải được xem là một phần của **security boundary**.

### 6.3. Refresh sớm và jitter

Nhiều pods khởi động hoặc nhận token cùng lúc có thể cùng refresh đúng một thời điểm. Thêm jitter nhỏ vào thời điểm refresh để phân tán tải, nhưng không vượt expiry safety margin. Không để jitter làm token hết hạn trước khi refresh bắt đầu.

## 7. 401, 403 và lỗi OAuth: phân loại trước khi refresh

Resource server có thể trả 401 vì access token thiếu, hết hạn hoặc không hợp lệ. Với Bearer token, header WWW-Authenticate có thể cung cấp error như invalid_token. 403 thường thể hiện token hợp lệ nhưng thiếu quyền/scope hoặc bị policy từ chối; refresh lại token không tự cấp thêm quyền.

| Kết quả | Ý nghĩa thường gặp | Hành động |
|---|---|---|
| HTTP 401 + Bearer invalid_token | Token thiếu/hết hạn/không hợp lệ theo resource server | Có thể refresh một lần nếu refresh token còn hợp lệ và flow hỗ trợ. |
| HTTP 401 do không có Authorization | Client quên gắn access token hoặc token provider không hoạt động | Sửa cấu hình/injection; không lặp refresh mù quáng. |
| HTTP 403 / insufficient_scope | Token không có quyền phù hợp | Không refresh vô hạn; cần scope/consent/role phù hợp. |
| Token endpoint invalid_grant | Refresh token hết hạn, revoked, không hợp lệ, reuse hoặc grant không còn hiệu lực | Re-authenticate/reauthorize theo contract; không lặp lại cùng token vô hạn. |
| Token endpoint invalid_client | Client authentication sai hoặc client không được phép | Sửa credential/client registration; không retry liên tục. |
| HTTP 429/503 tại token endpoint | Authorization server đang rate-limit/quá tải | Backoff có giới hạn, deadline, retry budget; giữ token state hiện tại nếu còn hiệu lực. |
| TLS/DNS/connect timeout | Không thể thiết lập/hoàn thành kết nối token endpoint | Phân loại transport; không coi refresh token đã bị revoke chỉ vì mạng lỗi. |

**Không refresh mọi 401 vô điều kiện.** Nếu token mới vẫn không có scope/audience đúng, retry resource request chỉ tạo thêm tải. Chỉ một lần refresh/replay có kiểm soát cho token lỗi phù hợp; nếu vẫn 401, dừng và báo lỗi authentication.

### 7.1. invalid_grant là tín hiệu trạng thái authorization

Khi token endpoint trả invalid_grant, có thể refresh token đã expired/revoked, token đã được rotate và dùng lại, hoặc grant/session không còn hiệu lực. Client nên:

1. Ngừng dùng refresh token vừa bị từ chối.
2. Đánh dấu authorized client/credential state cần reauthorization theo contract.
3. Không log refresh token hoặc raw form request.
4. Nếu đang xử lý delegated user, yêu cầu user thực hiện lại authorization/login theo UX phù hợp.
5. Nếu service account/client flow, kiểm tra client registration/policy và quy trình cấp token mới.
6. Không xóa business data hoặc coi mọi request trước đó thất bại; lỗi refresh không thay đổi các side effects đã xảy ra ở resource server.

### 7.2. Resource server 401 sau khi token vừa refresh

Một 401 sau refresh có thể do token mới chưa đúng audience/resource, API có cache/JWKS/clock skew, header Authorization bị ghi đè/mất, token subject/tenant không đúng hoặc server thực sự từ chối token. Không lặp refresh liên tục. Ghi nhận token generation/registration (không ghi token value), status, WWW-Authenticate đã redacted và endpoint template; dừng sau một lần recovery theo policy.

## 8. Replay request sau refresh: chỉ khi request còn an toàn

Một client thường muốn tự refresh khi resource API trả 401 rồi gửi lại request. Đây là hai HTTP exchanges khác nhau: request tài nguyên bằng token cũ, refresh tại token endpoint, rồi replay request tài nguyên bằng token mới.

Replay chỉ hợp lệ khi request **chưa tạo side effect** hoặc API hỗ trợ idempotency. GET thường có thể replay; POST tạo payment sau khi server đã xử lý mà vẫn trả response không rõ không được replay mù quáng.

Quy tắc an toàn:

- Chỉ tự refresh khi lỗi được xác định là token invalid/expired và refresh flow hợp lệ.
- Refresh tối đa một lần cho một request attempt; không tạo vòng lặp refresh.
- Nếu token store đã có generation mới hơn token dùng trong request, dùng token mới hiện hữu thay vì refresh lần nữa.
- Replay request chỉ khi method/body có thể phát lại và business semantics cho phép; với POST dùng idempotency key được server thực thi.
- Giữ nguyên body, operation ID và idempotency key khi replay cùng một intent.
- Nếu refresh token endpoint trả lỗi cuối, không gửi lại request tài nguyên bằng token cũ.
- Nếu caller đã cancel hoặc deadline hết, không bắt đầu refresh/replay mới.

Một request body từ byte array/DTO có thể được encode lại. Một InputStream một lần đọc, file đang bị thay đổi hoặc publisher không replayable có thể không tái tạo được. Với upload lớn, thiết kế upload session/chunk ID hoặc resumable protocol thay vì tự động replay toàn bộ stream.

## 9. Spring Security OAuth2 Client: ưu tiên framework quản lý authorized client

Trong ứng dụng Spring, **Spring Security OAuth2 Client** cung cấp abstraction để quản lý client registration, authorized client, access token và refresh theo grant/provider. Đây thường là lựa chọn tốt hơn việc tự xây token cache, rotation, persistence và concurrency từ đầu.

| Thành phần | Vai trò |
|---|---|
| ClientRegistration | Metadata của authorization server/client: client ID, grant, token endpoint, scopes, client authentication method. |
| OAuth2AuthorizedClient | Authorized client gắn với registration và principal, chứa access token và có thể refresh token. |
| OAuth2AuthorizedClientManager | Điều phối authorize/re-authorize và provider phù hợp. |
| OAuth2AuthorizedClientProvider | Thực hiện grant cụ thể, ví dụ authorization code, refresh token hoặc client credentials. |
| OAuth2AuthorizedClientService / repository | Lưu authorized client theo ứng dụng hoặc web request/session, tùy mô hình. |
| OAuth2 WebClient filter | Lấy authorized client và thêm access token vào outgoing request theo registration. |

### 9.1. Cấu hình registration

Ví dụ cấu hình khái quát trong application.yml (giá trị client secret phải đến từ secret management, không commit vào repository):

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          partner:
            provider: partner-idp
            client-id: partner-client
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - orders.read
              - inventory.read
        provider:
          partner-idp:
            authorization-uri: https://auth.example.com/oauth2/authorize
            token-uri: https://auth.example.com/oauth2/token
            user-info-uri: https://auth.example.com/userinfo
            user-name-attribute: sub
```

Đây là cấu hình minh họa cho delegated authorization code flow; provider có thể cần thêm issuer/JWK/user info hoặc cấu hình khác. Refresh token chỉ xuất hiện nếu authorization server cấp theo policy. Một số provider yêu cầu offline_access hoặc tham số riêng để cấp refresh token; **không thêm scope đó nếu provider không định nghĩa hoặc không cần**.

Đối với client credentials, registration có authorization-grant-type là client_credentials; khi access token hết hạn, provider có thể xin token mới bằng grant này. Không kỳ vọng có refresh token cho grant đó.

### 9.2. OAuth2AuthorizedClientManager cho service-side use

Với tác vụ service-side cần quản lý authorized client qua OAuth2AuthorizedClientService, có thể cấu hình manager và provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration(proxyBeanMethods = false)
public class OAuthClientConfiguration {

    @Bean
    OAuth2AuthorizedClientManager authorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClientService) {

        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .refreshToken()
                        .clientCredentials()
                        .build();

        var manager =
                new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                        registrations, authorizedClientService);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Provider chỉ hỗ trợ grant mà ứng dụng đăng ký/cần dùng; có thể bỏ clientCredentials nếu không áp dụng. AuthorizedClientServiceOAuth2AuthorizedClientManager phù hợp service-tier dùng authorized client service; web request theo user/session có thể cần manager/repository dành cho servlet request context. Reactive WebFlux có các biến thể reactive riêng.

**Không giả định** việc khai báo manager tự động thêm Bearer token vào mọi RestClient/WebClient. Cần tích hợp OAuth2 client filter hoặc lấy authorized client rồi đặt access token cho đúng request. Cũng cần kiểm tra cách service lưu authorized client, principal name và refresh token qua nhiều replicas.

### 9.3. WebClient cho OAuth2 client registration

Trong ứng dụng WebFlux, dùng reactive OAuth2 authorized-client manager và ServerOAuth2AuthorizedClientExchangeFilterFunction/cơ chế phù hợp của Spring Security reactive. Trong ứng dụng servlet, có ServletOAuth2AuthorizedClientExchangeFilterFunction. Không trộn hai biến thể tùy tiện vì chúng có context và repository khác nhau.

Filter nên chọn đúng registration/authorized client, lấy access token còn hiệu lực hoặc yêu cầu manager refresh/authorize, gắn access token vào header Authorization của resource request, và **không đưa refresh token ra resource request**. Khi refresh thất bại, trả lỗi authentication rõ ràng; không gửi request bằng token cũ như thể vẫn hợp lệ.

## 10. Lưu trữ và bảo vệ refresh token

Refresh token có thể tạo access token mới, do đó cần bảo vệ nghiêm hơn một giá trị cache thông thường.

- **Server-side web application:** lưu token trong OAuth2AuthorizedClientService/repository được bảo vệ, encrypted at rest nếu cần, phân quyền theo service/principal.
- **Mobile/native public client:** dùng secure platform storage (Keychain/Keystore hoặc cơ chế OS tương ứng); không dùng plain preferences/file.
- **Backend service:** secret manager/KMS hoặc secure persistence; hạn chế token theo client, tenant và principal.
- **Browser SPA:** không giả định có thể bảo vệ refresh token như backend confidential client. Dùng authorization code + PKCE, BFF hoặc cơ chế identity provider khuyến nghị; cân nhắc cookie HttpOnly/SameSite/Secure và CSRF khi dùng BFF.
- **Logs/traces/metrics:** redaction Authorization, refresh token, client secret và raw token endpoint body.
- **Memory:** hạn chế thời gian sống và quyền truy cập; tránh sao chép token qua nhiều DTO hoặc exception message.

### 10.1. Rotation và storage transaction

Khi nhận RT-2 thay RT-1, update cần gắn với version/generation của token record. Một cách dùng optimistic locking:

```sql
UPDATE oauth_authorized_client
SET access_token_ciphertext = :newAccessToken,
    refresh_token_ciphertext = :newRefreshToken,
    access_token_expires_at = :expiresAt,
    token_version = token_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE registration_id = :registrationId
  AND principal_id = :principalId
  AND token_version = :expectedVersion;
```

Nếu update count bằng 0, record đã thay đổi bởi một refresh khác hoặc bị xóa. Không ghi đè token generation mới hơn bằng response cũ. Cần đọc lại record và xác định có access token mới hợp lệ không.

**Cảnh báo:** Optimistic locking chỉ bảo vệ update storage. Nó không ngăn hai requests cùng gửi RT-1 tới authorization server trước khi một bên cập nhật. Muốn tránh race, cần single-flight/distributed coordination hoặc policy rotation grace của provider.

### 10.2. Sender-constrained refresh token

Một số hệ thống có thể ràng buộc token với client instance/khóa hoặc certificate, ví dụ mTLS hoặc DPoP theo extension tương ứng. Client phải giữ private key/certificate an toàn, chứng minh possession theo contract và không copy token sang worker/host không có key binding. Không tự bật DPoP/mTLS khi authorization server chưa hỗ trợ và đăng ký tương ứng.

## 11. Lỗi, timeout và retry tại token endpoint

Refresh token endpoint cũng là một HTTP dependency. Nó cần timeout, connection pool, TLS verification, rate limit và observability như các API khác. Nhưng retry token refresh cần cẩn trọng hơn vì rotation có thể đã xảy ra.

| Lỗi token endpoint | Ý nghĩa có thể có | Xử lý |
|---|---|---|
| invalid_grant | Refresh token hết hạn/revoked/reused hoặc grant không còn hợp lệ | Dừng dùng token đó; reauthorization theo flow/provider. |
| invalid_client | Client auth sai hoặc client bị vô hiệu hóa | Sửa cấu hình; không retry liên tục. |
| invalid_request / unsupported_grant_type | Request/registration không đúng | Sửa protocol/configuration. |
| HTTP 429/503 rõ ràng | Rate limit/quá tải | Backoff có giới hạn nếu provider cho phép; không vượt deadline. |
| Connect timeout trước khi gửi | Có thể chưa đến authorization server | Retry có điều kiện theo transport/policy, vẫn giữ trạng thái cẩn trọng. |
| Timeout sau khi request đã gửi | Có thể server đã rotate và response mất | **UNKNOWN**; không mù quáng dùng lại refresh token cũ. Kiểm tra provider recovery policy. |
| TLS certificate/hostname error | Không tin cậy token endpoint | Dừng và sửa trust/TLS; không tắt certificate verification. |

Nếu refresh token bị rotation, timeout sau khi gửi refresh request là một **ambiguous credential state**. Không áp dụng retry policy GET thông thường cho token request. Xác minh provider có hỗ trợ grace window hoặc recovery endpoint; nếu không, có thể cần reauthorization. Lưu trạng thái lỗi an toàn để hỗ trợ vận hành, không log token.

### 11.1. Retry 401 một lần có kiểm soát

```text
1. Lấy access token hợp lệ theo token manager.
2. Gửi request resource.
3. Nếu 2xx: trả kết quả.
4. Nếu 401 + invalid_token và request replayable:
   a. Kiểm tra token generation hiện tại.
   b. Nếu đã có token mới: dùng token mới.
   c. Nếu chưa: single-flight refresh một lần.
   d. Replay request tối đa một lần theo contract.
5. Nếu vẫn 401/403: dừng và báo lỗi authn/authz.
6. Nếu 401 không phải invalid_token: phân loại, không tự refresh.
```

Không dùng vòng lặp “401 thì refresh, gọi lại; lại 401 thì refresh tiếp”. Token có audience sai hoặc scope thiếu vẫn bị từ chối. Replay phải nằm trong deadline tổng của request và không làm POST side effect lặp.

## 12. Quan sát token lifecycle

Các số liệu hữu ích không cần ghi token value:

| Metric/event | Ý nghĩa |
|---|---|
| access_token_refresh_total theo registration/provider/outcome | Tần suất refresh và tỷ lệ thành công |
| access_token_seconds_until_expiry | Token cache có đủ safety margin không |
| refresh_duration và token endpoint latency | Phân biệt authorization server chậm |
| refresh_singleflight_waiters | Bao nhiêu request cùng chờ một lần refresh |
| refresh_rotation_total | Theo dõi rotation và phát hiện provider behavior thay đổi |
| invalid_grant_total / invalid_client_total | Phân biệt refresh token state với client configuration |
| resource_401_invalid_token_total | Tỷ lệ access token hết hạn/không hợp lệ |
| resource_403_insufficient_scope_total | Tình trạng authorization/scope |
| unknown_refresh_outcome_total | Refresh đã gửi nhưng không xác định response/state |
| authorized_client_reauthorization_required | Cần user/service cấp quyền lại |

Log/trace chỉ nên có registration ID, provider ID, principal reference đã pseudonymize, token generation, outcome, status và correlation ID theo chính sách. **Không log access token, refresh token, client secret, Authorization header, raw token response hoặc full form body.**

Đặt cảnh báo khi invalid_grant tăng đột biến, refresh timeout tăng, token endpoint 429/503 tăng hoặc một nhóm principal phải reauthorize bất thường. Đừng gắn token/key/subject raw vào metric labels vì cardinality và bảo mật.

## 13. Kiểm thử refresh token và rotation

### 13.1. Unit test token manager

Dùng fake clock và fake token endpoint để kiểm tra:

1. Access token còn hạn xa hơn safety skew: không refresh.
2. Token còn dưới safety skew: refresh một lần.
3. Refresh response có RT-2: token store thay RT-1 bằng RT-2 và tăng generation.
4. Refresh response không có refresh_token: giữ/xử lý RT hiện tại theo contract provider.
5. expires_in thiếu/không hợp lệ: áp policy rõ ràng, không mặc định token sống vô hạn.
6. Token endpoint trả invalid_grant: không gọi lại RT cũ vô hạn; trạng thái cần reauthorization.
7. Caller cancel trong lúc chờ: không tạo thêm refresh/replay; refresh dùng chung không bị hủy nhầm bởi một waiter riêng.
8. Hai requests cùng lúc: một token endpoint refresh được phát, các request còn lại chờ cùng kết quả.
9. Cache key khác principal/tenant/scope: không dùng chung access token sai phạm vi.
10. Wall clock bị thay đổi: remaining/expiry logic trong process dùng monotonic elapsed time.

### 13.2. Integration test rotation và response bị mất

Dựng mock authorization server có stateful refresh token family:

```text
Initial state: RT-1 = ACTIVE
Request 1: refresh RT-1
Server: RT-1 -> USED; issue RT-2 = ACTIVE
Fault injector: drop response after server committed rotation
Client: still holds RT-1
Next attempt: refresh RT-1 again
Server: invalid_grant or reuse detection
```

Test phải chứng minh client đi vào recovery/reauthorization theo policy, không gửi RT-1 lặp vô hạn. Nếu provider có grace window, test đúng hành vi đã cấu hình và xác nhận token family không bị revoke ngoài dự kiến.

### 13.3. Kiểm thử nhiều replicas và concurrent refresh

- Chạy ít nhất hai instances dùng chung token store test.
- Cho hai instances cùng nhận requests với một authorized client sắp hết hạn.
- Ghi số refresh token requests đến authorization server.
- Kiểm tra single-flight/distributed lock/versioning và rotation state.
- Giả lập một instance chết sau khi server rotate nhưng trước khi persist token mới.
- Xác minh instance còn lại không tự suy đoán RT-1 vẫn hợp lệ; thực hiện recovery theo provider contract.
- Kiểm tra token response không xuất hiện trong logs/traces/test reports.

### 13.4. Ma trận resource server

| Kịch bản | Kết quả mong đợi |
|---|---|
| Access token hợp lệ, GET trả 200 | Không refresh thừa. |
| 401 + invalid_token, refresh thành công | Refresh một lần, replay request an toàn một lần. |
| 401 không có Bearer challenge phù hợp | Phân loại lỗi; không tự refresh mù quáng. |
| 403 + insufficient_scope | Không refresh vòng lặp; báo thiếu quyền. |
| Refresh token invalid_grant | Dừng sử dụng token cũ; reauthorization/recovery. |
| Token endpoint 429/503 | Backoff có giới hạn và deadline; không retry bão hòa. |
| Refresh response có RT mới | Persist token mới; request sau dùng generation mới. |
| Refresh response mất sau rotation | Ambiguous token state; theo provider policy, không retry vô hạn token cũ. |
| 20 request đồng thời cần refresh | Single-flight; không có 20 refresh requests cho cùng token key trong cùng coordination scope. |
| Hai tenant có registration/principal khác nhau | Token cache và persistence không lẫn nhau. |
| Caller cancel trước khi refresh bắt đầu | Không gọi token endpoint. |
| Caller cancel trong khi refresh dùng chung đang chạy | Waiter ngừng chờ; refresh dùng chung chỉ tiếp tục theo policy còn caller khác. |
| Resource request POST không replayable | Không tự gửi lại body đã tiêu thụ; yêu cầu idempotency/resumable protocol. |

## 14. Bài thực hành: Partner API với access token ngắn hạn và refresh rotation

**Bối cảnh:** Order Service gọi Partner Inventory API. Authorization server cấp access token sống 10 phút và có thể cấp refresh token rotation cho delegated authorization. Service chạy ba replicas; 30 request đồng thời có thể gặp access token hết hạn. Provider trả invalid_grant nếu refresh token cũ bị reuse.

Hãy thực hiện:

1. Xác định grant type thực tế (authorization code, device hoặc client credentials) và xác minh provider có cấp refresh token hay không. Không giả định client credentials cần refresh token.
2. Cấu hình token endpoint HTTPS, client authentication đúng registration, scopes/resource/audience và timeout.
3. Xây token state theo registration/principal/tenant với access expiry, refresh token, generation; lưu refresh token bằng secure persistence.
4. Dùng safety skew để refresh sớm; cache access token theo identity/permissions, không chia sẻ giữa users.
5. Tạo single-flight refresh trong một process và cơ chế phối hợp/versioning cho nhiều replicas.
6. Khi server cấp RT mới, thay thế RT cũ atomically trước khi request khác sử dụng; kiểm tra behavior khi response bị mất sau rotation.
7. Khi resource server trả 401 + invalid_token, refresh/replay tối đa một lần nếu request replayable và còn deadline; 403 thiếu scope không trigger refresh.
8. Khi token endpoint trả invalid_grant, dừng dùng token cũ và chuyển sang reauthorization/recovery theo provider policy.
9. Không log tokens/secrets; thêm metrics refresh outcome, single-flight waiters, unknown outcome và reauthorization required.
10. Test 20 requests đồng thời, hai pods, refresh rotation, server drop response, invalid_grant, 429/503, user cancel và tenant isolation.

**Tiêu chí đạt:** Chỉ token hợp lệ được gắn vào resource request; refresh token chỉ tới token endpoint; token cache không lẫn principal/tenant; rotation được lưu nguyên tử; concurrent refresh không tạo reuse race trong coordination scope; 401/403 được phân biệt; lỗi refresh mơ hồ có recovery rõ; không lộ secret.

## 15. Những sai lầm thường gặp

- **Gửi refresh token tới resource server.** Refresh token chỉ dùng tại authorization server token endpoint.
- **Giả định mọi OAuth grant đều cấp refresh token.** Client credentials thường xin access token mới bằng grant ban đầu.
- **Tạo refresh token mới ở client.** Chỉ authorization server mới cấp token hợp lệ.
- **Tạo một UUID mới cho mỗi refresh retry.** Refresh token là credential do server cấp, không phải idempotency key do client tự thay.
- **Giữ dùng RT-1 sau khi server đã rotate sang RT-2.** Có thể kích hoạt reuse detection/revoke token family.
- **Hai request đồng thời refresh cùng token.** Có thể tạo race và invalid_grant; cần single-flight/coordination.
- **Single-flight trong một JVM được coi là đủ cho nhiều pods.** Mỗi pod có memory riêng; cần coordination hoặc provider policy phù hợp.
- **Refresh mọi HTTP 401.** Chỉ xử lý lỗi token phù hợp; 403 thiếu scope không được chữa bằng refresh.
- **Retry invalid_grant liên tục.** Token đã hết hạn/revoked/reused cần reauthorization hoặc recovery, không retry mù quáng.
- **Coi timeout token endpoint nghĩa refresh chưa xảy ra.** Server có thể đã rotate nhưng response bị mất.
- **Lưu refresh token plain text hoặc log raw token response.** Đây là credential có quyền tạo access token mới.
- **Cache token chỉ theo client ID.** Có thể dùng nhầm token giữa principal, tenant, scope hoặc audience.
- **Decode JWT để coi token hợp lệ.** Cần validation theo issuer/signature/audience; opaque token không có claim cho client đọc.
- **Replay mọi request sau refresh.** POST side effect hoặc body stream không replayable có thể bị lặp/hỏng.
- **Dùng refresh token như một access token dài hạn.** Hai token có mục đích và nơi sử dụng khác nhau.

## 16. Ghi nhớ và câu hỏi tự kiểm tra

**Ghi nhớ:** Refresh token là credential cho authorization server để xin access token mới, không phải credential gọi resource API. Chỉ các flow/provider hỗ trợ mới cấp refresh token; client credentials thường lấy access token mới bằng grant client credentials. Khi có rotation, client phải thay token cũ bằng token mới và bảo vệ cập nhật đó trước concurrency. Timeout trong lúc refresh có thể tạo **trạng thái token không xác định**, đặc biệt nếu server đã rotate nhưng response bị mất.

Spring Security OAuth2 Client có sẵn abstraction quản lý authorized client và refresh provider; dùng chúng khi phù hợp, nhưng vẫn cần hiểu registration, principal, token store, concurrency và provider policy. Với resource API, chỉ refresh/replay một lần cho invalid_token phù hợp, không biến 403 thiếu scope thành vòng lặp refresh. Secret phải được bảo vệ và không xuất hiện trong logs.

**Tự kiểm tra:**

1. Vì sao refresh token không được gửi trong header Authorization tới Inventory API?
2. Client credentials hết hạn access token thì thường làm gì nếu không có refresh token?
3. Khi authorization server trả RT-2 và vô hiệu RT-1 nhưng response bị mất, vì sao retry RT-1 có thể làm token family bị revoke?
4. Vì sao một synchronized block trong JVM không bảo vệ refresh rotation giữa ba pods?
5. 401 invalid_token khác 403 insufficient_scope như thế nào?
6. Nếu token response không có refresh_token, client nên thay đổi token store ra sao theo contract?
7. Vì sao phải scope token cache theo principal/tenant/resource?
8. Nếu POST đã tạo reservation nhưng client không nhận response, refresh access token có tự làm POST an toàn để replay không?
