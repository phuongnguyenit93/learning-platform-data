# Token lặp header: xử lý nhiều Authorization field trong Spring Security Bearer token filter

Khi một HTTP request tới **OAuth 2.0 Resource Server** có hai dòng `Authorization`, ví dụ hai giá trị `Bearer` khác nhau, server phải xác định **có một credential duy nhất, không mơ hồ** trước khi thực hiện bất kỳ quyết định xác thực nào. Một ứng dụng chọn token đầu tiên, gateway chọn token cuối cùng, còn proxy ghi một giá trị đã ghép bằng dấu phẩy sẽ tạo ra **sự bất đồng giữa các lớp bảo mật**. Vấn đề này thường gọi là **duplicate Authorization header**, **token lặp header** hoặc **ambiguous credential source**.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, Resource Server dùng **opaque access token**: Spring Security `BearerTokenAuthenticationFilter` lấy token từ request, `OpaqueTokenIntrospector` hỏi Authorization Server (AS) qua **RFC 7662**, và chỉ khi token hợp lệ mới tạo `Authentication`. Nếu bước **chọn token** không nhất quán, scope, audience, thời hạn, thu hồi và quyền trên dữ liệu đều có nguy cơ bị áp dụng cho **không đúng credential**. Bài này tập trung vào chủ đề **Bearer token filter → Token lặp header**, không biến việc parser header thành bài học về toàn bộ OAuth.

> **Quy tắc phòng thủ:** một protected API chỉ nhận một `Authorization` field mang một credential Bearer hợp lệ. **Hai Authorization field — kể cả hai giá trị giống nhau — phải bị từ chối theo policy kiểm soát mơ hồ.** Không chọn “first wins”, “last wins”, không nối hai token, không dùng token này nếu token kia sai. Từ chối sớm tại điểm nhận HTTP đầu tiên có thể quan sát đầy đủ field, sau đó vẫn kiểm lại trong ứng dụng Spring Security.

Các đoạn Java trong bài dùng **Spring Security Servlet/MVC** và `jakarta.servlet` của Spring Security hiện đại. Mọi cấu hình cần được kiểm với phiên bản đang sử dụng; kết luận an ninh quan trọng phải được chứng minh bằng **integration test qua proxy/container thực**, không chỉ test MockMvc.

## 1. Định nghĩa “token lặp header” chính xác

Có ba tình huống rất dễ bị trộn lẫn:

| Tình huống | Ví dụ rút gọn | Điều cần nhận ra |
| --- | --- | --- |
| **Hai dòng cùng tên `Authorization`** | `Authorization: Bearer T1` rồi `Authorization: Bearer T2` | **Duplicate header field lines**, có thể được API HTTP expose như hai giá trị |
| **Một dòng chứa hai credential bị ghép** | `Authorization: Bearer T1, Bearer T2` | Có thể do proxy gộp duplicate fields; **không hợp lệ với Bearer credentials** |
| **Hai nguồn access token khác nhau** | Header Bearer T1 và `?access_token=T2` | **Multiple token transport methods**, không phải chỉ duplicate header |

Chủ đề chính là **hai dòng/giá trị Authorization trong một HTTP request**, nhưng tình huống thứ ba có cùng nguyên tắc phòng thủ: không để một request mơ hồ về credential.

**Không coi hai request riêng biệt dùng cùng token là “token lặp header”.** Gửi T1 ở request A rồi gửi T1 ở request B có thể là sử dụng Bearer token bình thường trong thời gian còn hiệu lực; đó là bài toán chống replay/thu hồi khác. Ở đây ta đang xét **nhiều giá trị Authorization trong cùng một request**.

## 2. Căn cứ HTTP: Authorization không phải header dạng danh sách

**RFC 9110 mục 5.3** mô tả quy tắc cho các HTTP field lặp: bên gửi không được tự tạo nhiều field line cùng tên, trừ khi định nghĩa field đó cho phép giá trị dạng danh sách (hoặc ngoại lệ được chuẩn xác định). Một số field hợp lệ có nhiều giá trị; **Authorization** có cấu trúc credential và **không phải field định nghĩa kiểu danh sách để nối nhiều Bearer credential**.

Ví dụ **hợp lệ** với một credential:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Ví dụ **không được chấp nhận**:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Authorization: Bearer opq_demo_T2
```

Ví dụ hai dòng **giống hệt nhau** vẫn bị từ chối:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Authorization: Bearer opq_demo_T1
```

Vì sao không cho phép khi bằng nhau? Bởi vì cho phép duplicate khi “trông bằng nhau” tạo thêm quy tắc chuẩn hóa (khoảng trắng, encoding, parser khác nhau), trong khi giao thức chỉ cần **một** Authorization credential. Reject thống nhất giúp tránh khác biệt giữa các tầng.

**Phân biệt `WWW-Authenticate` trong response**: field này có thể chứa nhiều challenge và được định nghĩa theo ngữ nghĩa khác. Không áp quy tắc “mọi header lặp đều sai” một cách máy móc cho toàn bộ HTTP; quy tắc của bài áp dụng **Authorization request header của protected API**.

## 3. Vì sao duplicate Authorization nguy hiểm?

Một số rủi ro điển hình:

- **Parser differential:** proxy thấy `T1`, Servlet thấy `T2`; audit, gateway authentication và RS authorization đưa ra hai kết quả.
- **Credential confusion:** một service coi Bearer là source duy nhất, service khác ưu tiên custom header/query parameter.
- **Security policy bypass:** gateway xác thực token A, backend thực thi API bằng token B vì chọn giá trị khác.
- **Audit attribution sai:** log ghi client/subject của A, nhưng dữ liệu được trả theo quyền B.
- **Cache mismatch:** cache auth được key theo token đã canonicalize khác token thực sự đi tới introspection.
- **Debug khó điều tra:** một số công cụ giữ hai field, số khác ghép bằng dấu phẩy hoặc chỉ hiển thị giá trị đầu.
- **Biến thể qua HTTP versions:** HTTP/2 và HTTP/3 chuyển sang HTTP/1.1 ở edge có thể làm thay đổi cách expose duplicate header nếu implementation không thống nhất.

### Ranh giới tin cậy

```mermaid
flowchart LR
    C["OAuth Client / caller"] -->|"HTTP có thể mang duplicate Authorization"| E["CDN/WAF/Ingress"]
    E -->|"HTTP/2 → HTTP/1.1, normalize"| G["API Gateway"]
    G -->|"Servlet request"| F["Spring BearerTokenAuthenticationFilter"]
    F --> R["BearerTokenResolver"]
    R --> I["OpaqueTokenIntrospector"]
    I --> AS["Authorization Server"]
    AS --> I
    I --> AUTH["Authentication / SecurityContext"]
    AUTH --> API["Scope, audience, object policy"]
    E -.-> LOG["Edge audit"]
    G -.-> LOG
    API -.-> LOG
```

**Nơi lý tưởng để loại bỏ mơ hồ** là edge đầu tiên có thể quan sát **đầy đủ các field line trước khi chúng bị gộp/chọn một**. Một ứng dụng backend vẫn nên kiểm lại những gì Servlet nhận được, nhưng không thể khôi phục thông tin mà proxy đã làm mất.

## 4. Threat model: attacker có thể kiểm soát những gì?

| Khả năng của attacker | Ví dụ | Điều hệ thống phải ngăn |
| --- | --- | --- |
| Gửi trực tiếp request tới ingress | Hai dòng `Authorization` cùng hoặc khác giá trị | Không chọn token tùy parser |
| Điều khiển header capitalization | `Authorization` và `authorization` | Tên HTTP field **không phân biệt hoa/thường** |
| Gửi giá trị đã gộp | `Bearer T1, Bearer T2` | Không parse thành một Bearer hợp lệ |
| Thêm token ở query/body | `Authorization: Bearer T1` và `?access_token=T2` | Không chấp nhận transport mơ hồ |
| Chọn token có scope khác nhau | T-read + T-admin | Gateway/RS không dùng khác credential |
| Chọn token có audience khác nhau | T-orders + T-billing | Không “chọn token hợp lệ” rồi bỏ qua phần còn lại |
| Kích hoạt proxy/header rewrite | Gateway ưu tiên một giá trị | Backend không được tin normalization thiếu hợp đồng |
| Thử token đã revoked/expired | T-revoked + T-active | Không cho token active “cứu” request có duplicate |
| Kiểm soát một custom header | `X-Forwarded-Authorization` từ Internet | Không biến header tự khai thành token đáng tin |

Attacker **không cần** phá thuật toán opaque token: nó lợi dụng **sự khác biệt ở bước chọn credential**. Định dạng JWT hay opaque đều có rủi ro nếu proxy và RS nhìn request khác nhau. Opaque token không tự miễn nhiễm với duplicate headers.

## 5. Các biến thể request phải được phân loại rõ

| HTTP input tại điểm nhận | Quyết định ở Bearer-only API | Lý do |
| --- | --- | --- |
| **Một** `Authorization: Bearer T1` | Tiếp tục introspection | Một nguồn credential rõ ràng |
| **Không** có Authorization | Authentication không được thiết lập từ Bearer | Protected endpoint thường yêu cầu 401 |
| **Hai** Authorization Bearer khác nhau | **Từ chối 400** theo policy `invalid_request` | Duplicate field |
| **Hai** Authorization Bearer giống nhau | **Từ chối 400** | Duplicate vẫn mơ hồ về transport |
| Authorization Bearer + Authorization Basic | **Từ chối 400** trên Bearer-only endpoint | Hai credential schemes trong một request |
| Hai field khác hoa/thường | **Từ chối 400** | Header name case-insensitive |
| Một field `Bearer T1, Bearer T2` | **Từ chối 400** như ambiguous credential theo policy | Bearer credentials không có cú pháp comma-list |
| Một field `Bearer T1` và query access token | **Từ chối query token** theo policy, thường 400 | Không truyền OAuth access token bằng URI query |
| Một field không phải Bearer, ví dụ Basic | Không thành Bearer Authentication | Route có scheme khác thì phải có chain/policy riêng |
| Token Bearer malformed | **401 invalid_token** hoặc phản hồi phù hợp theo resolver/framework | Cú pháp credential sai, **khác** duplicate-field policy |
| Một token active nhưng sai audience | **Từ chối** | Không đúng RS |
| Một token active, đúng audience, thiếu scope | **403 insufficient_scope** | Xác thực token thành công nhưng không đủ quyền |

**400/401 ở đây là gợi ý phân loại chính sách**: RFC 6750 có `invalid_request` cho request sai/credential mơ hồ và `invalid_token` cho token không hợp lệ. Mapping cuối cùng phụ thuộc `BearerTokenAuthenticationEntryPoint`, exception handler, proxy và phiên bản Spring Security. Phải kiểm bằng integration test thay vì hứa mọi cấu hình mặc định luôn trả một status cố định.

## 6. Proxy gộp, chọn trước hoặc bỏ mất Authorization như thế nào?

Có ít nhất ba hình dạng backend có thể nhận từ cùng một request phía Internet:

```text
Internet wire request:
  Authorization: Bearer T1
  Authorization: Bearer T2

Backend A thấy hai field:
  getHeaders("Authorization") = ["Bearer T1", "Bearer T2"]

Backend B thấy field đã gộp:
  getHeaders("Authorization") = ["Bearer T1, Bearer T2"]

Backend C thấy chỉ một field sau normalization:
  getHeaders("Authorization") = ["Bearer T1"]  hoặc ["Bearer T2"]
```

Trong trường hợp **A**, code có thể đếm field. Trong **B**, code có thể nhận ra giá trị Bearer chứa dấu phẩy và từ chối. Nhưng trong **C**, backend **không còn đủ thông tin** để chứng minh đầu vào từng có hai dòng. Vì vậy:

1. **Edge sớm nhất phải có chính sách reject duplicate Authorization**, không chỉ normalize rồi forward.
2. Chứng minh policy bằng **test thực qua từng hop và từng HTTP version** được hỗ trợ.
3. Backend vẫn phải reject duplicates khi Servlet container expose được và reject giá trị bị ghép.
4. Không dùng “gateway đã sanitize” để bỏ hoàn toàn kiểm validation trong RS trừ khi trust boundary được chứng minh và được kiểm soát vận hành.

Đừng giả định `request.getHeaders("Authorization")` luôn phản ánh **số field line nguyên bản trên wire**; Servlet API biểu diễn dữ liệu mà container và các proxy **đã xử lý**.

## 7. Spring Security: DefaultBearerTokenResolver làm gì?

Trên Servlet stack, **`BearerTokenAuthenticationFilter`** hỏi một **`BearerTokenResolver`** để lấy Bearer token từ `HttpServletRequest`.

**`DefaultBearerTokenResolver`** theo Spring Security hiện hành:

- Mặc định tìm Bearer credential trong **`Authorization`** header.
- Mặc định **không** cho phép truyền access token trong **form-encoded body** và **URI query**.
- Có thể bật form/query qua setters, nhưng không nên bật query vì chính sách OAuth bảo mật hiện nay.
- Dùng `HttpServletRequest.getHeader(...)` để đọc Authorization trong luồng mặc định, sau đó kiểm cú pháp `Bearer ...`.
- Có kiểm **multiple token sources** khi các nguồn khác được bật và resolver nhận nhiều token, nhưng điều đó **không đồng nghĩa tự đếm mọi field line `Authorization`**.

**Hệ quả quan trọng:** khi container expose hai Authorization field và `getHeader` chỉ trả **giá trị đầu**, logic default có thể **không biết field thứ hai**. Khi proxy đã ghép hai Bearer token bằng dấu phẩy vào một field, cú pháp Bearer thường không khớp và bị từ chối, nhưng loại lỗi chính xác có thể là `invalid_token` thay vì duplicate `invalid_request`.

**Không kết luận** rằng mọi phiên bản Spring Security, mọi reverse proxy hoặc mọi Servlet container có cùng hành vi. Luôn kiểm **source/docs phiên bản chạy thật**, kể cả những lớp tùy biến như `HeaderBearerTokenResolver`, gateway authentication plugins, custom filters và `HttpServletRequestWrapper`.

## 8. BearerTokenAuthenticationFilter tạo SecurityContext khi nào?

```mermaid
flowchart TD
    R["HTTP request"] --> B["BearerTokenAuthenticationFilter"]
    B --> S["StrictBearerTokenResolver"]
    S --> M{"Có duplicate/ambiguous header?"}
    M -- "Có" --> E["OAuth2AuthenticationException\ninvalid_request → reject"]
    M -- "Không" --> D["DefaultBearerTokenResolver"]
    D --> V{"Có một Bearer token?"}
    V -- "Không" --> N["Không Bearer Authentication\nchain tiếp tục"]
    V -- "Có" --> AM["AuthenticationManager"]
    AM --> OI["OpaqueTokenAuthenticationProvider\nOpaqueTokenIntrospector"]
    OI --> AS["AS introspection"]
    AS --> P{"Token active và policy đạt?"}
    P -- "Không" --> X["Authentication failure"]
    P -- "Có" --> SC["BearerTokenAuthentication\nSecurityContext"]
    SC --> AU["Scope / audience / object authorization"]
```

**Thứ tự đúng:** lọc **credential ambiguity** trước khi gọi AS để không “thử cả hai token” và không làm lộ thêm credential qua introspection. Nếu resolver phát hiện duplicate, nó nên ném **`OAuth2AuthenticationException` với `BearerTokenErrors.invalidRequest(...)`** để filter xử lý theo lỗi Bearer.

**Không đặt một filter tự đọc Authorization rồi gán `SecurityContextHolder.getContext().setAuthentication(...)`**. Làm như vậy bỏ qua cơ chế xác thực token, error handling và cleanup của Spring Security. Nếu cần policy kiểm số field, **custom `BearerTokenResolver`** là điểm tích hợp đúng trong Bearer-only Resource Server chain; **edge/gateway** vẫn phải có kiểm riêng.

## 9. Triển khai StrictSingleAuthorizationBearerTokenResolver

Một lớp Java minh họa có thể **đếm các giá trị Authorization nhìn thấy ở Servlet API**, chặn giá trị ghép bằng dấu phẩy rồi ủy quyền parsing cho `DefaultBearerTokenResolver`.

```java
package example.security;

import java.util.Collections;
import java.util.List;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenErrors;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class StrictSingleAuthorizationBearerTokenResolver
        implements BearerTokenResolver {

    private final BearerTokenResolver delegate = new DefaultBearerTokenResolver();

    @Override
    public String resolve(HttpServletRequest request) {
        // Dữ liệu đã qua các hop/container phía trước; không nhất thiết là raw wire.
        List<String> values = Collections.list(
            request.getHeaders(HttpHeaders.AUTHORIZATION));

        if (values.size() > 1) {
            reject("Multiple Authorization fields are not allowed");
        }

        if (values.size() == 1) {
            String authorization = values.get(0);
            // Dành riêng cho Bearer-only API: token68 không cho phép comma.
            // Có thể do upstream coalescing duplicate Authorization.
            if (authorization == null || authorization.indexOf(',') >= 0) {
                reject("Ambiguous Authorization field value");
            }
        }

        // Giữ parsing Bearer chuẩn của Spring Security:
        // Không tự decode opaque token, không tự chọn token đầu/cuối.
        return delegate.resolve(request);
    }

    private static void reject(String publicReason) {
        throw new OAuth2AuthenticationException(
            BearerTokenErrors.invalidRequest(publicReason));
    }
}
```

**Lưu ý về API và ngữ nghĩa:**

1. Ví dụ dùng `jakarta.servlet` cho Spring Security 6+/Servlet hiện đại. Bản cũ dùng `javax.servlet` và có API tương ứng.
2. `getHeaders(...)` có thể trả nhiều giá trị hoặc một giá trị đã gộp, **không bảo đảm thấy số dòng gốc**.
3. Đoạn `authorization.indexOf(',')` phù hợp với **Bearer-only API** vì Bearer token68 không nhận dấu phẩy. Nếu cùng chain chấp nhận một scheme khác có cú pháp chứa dấu phẩy, phải thiết kế policy theo scheme thay vì copy nguyên phép kiểm.
4. `DefaultBearerTokenResolver` vẫn phụ trách nhận diện `Bearer`, cú pháp token68, phân biệt request có/không token và behavior lỗi của framework.
5. Hai header giống nhau vẫn bị chặn vì `values.size()>1`; **không “deduplicate” để chấp nhận**.
6. Hàm `reject` chỉ tạo lỗi; **filter/`AuthenticationEntryPoint`** quyết định cách biểu diễn HTTP. Không tự gửi raw header/token vào error message.
7. Chính sách chặn `access_token` trong query nên được thiết kế **riêng cho protected routes**, kể cả khi Spring resolver mặc định không đọc query token.

**Điểm giới hạn không thể bỏ qua:** nếu edge đã **xóa trường thứ hai không để lại dấu vết**, resolver này chỉ thấy một trường và không phát hiện được. Cần policy tại **ingress trước normalizer** và kiểm chứng xuyên hạ tầng.

## 10. Wiring resolver vào Spring Security Resource Server

Với **Spring MVC/Servlet Resource Server** dùng opaque token:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ResourceServerSecurityConfig {

    @Bean
    BearerTokenResolver bearerTokenResolver() {
        return new StrictSingleAuthorizationBearerTokenResolver();
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http, BearerTokenResolver resolver) throws Exception {
        http
            // Chỉ hợp lý với API không dùng cookie để xác thực.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .bearerTokenResolver(resolver)
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Ví dụ giả định `OpaqueTokenIntrospector` được Boot cấu hình bằng **AS introspection endpoint và credential RS**. Nếu dự án dùng nhiều `SecurityFilterChain`, phải wire đúng resolver **ở chain thực sự nhận Bearer tokens**. Không để chain khác vô tình cho phép duplicate Authorization hoặc bỏ toàn bộ authentication.

**Không dùng `csrf.disable()` một cách máy móc cho BFF hoặc endpoint xác thực bằng cookie trình duyệt.** Chính sách CSRF phải theo phương thức gửi credential. `STATELESS` không loại việc cần `SecurityContext` trong phạm vi request; nó chỉ tránh dùng HTTP session làm authentication persistence cho Bearer API.

## 11. Header lặp tại gateway: tại sao Spring-only chưa đủ?

Một kiến trúc có:

```text
Internet
  -> CDN/WAF (TLS termination)
  -> API Gateway (header normalization)
  -> Spring Boot (Servlet container)
  -> Orders API handlers
```

Nếu CDN nhận **hai** `Authorization` field nhưng gateway chỉ forward field đầu, `StrictSingleAuthorizationBearerTokenResolver` ở Spring không thể biết đã có duplicate. Do đó cần:

- Policy **reject duplicate Authorization field lines ở điểm nhận sớm nhất có thể** quan sát raw field representation.
- Policy xử lý **coalesced comma Bearer credentials** sau HTTP/2→HTTP/1.1 hoặc proxy rewrite.
- **Bảo toàn trust boundary**: client không được truy cập thẳng backend bỏ qua gateway bắt buộc.
- Không mirror raw Authorization sang staging/test service.
- **Không tự forward credential sang upstream không phải intended RS**.
- Quan sát khác biệt giữa edge và backend bằng **correlation ID, outcome**, không log credential thực.

**Không đưa một đoạn cấu hình NGINX tùy tiện dùng `$http_authorization` vào log** để “xem thực tế có hai header”. Log này có thể làm lộ token. Sử dụng token synthetic trong môi trường thử nghiệm và counters ở gateway.

Mỗi gateway/CDN/service mesh có khả năng expose duplicate khác nhau. Cần kiểm **manual/spec của sản phẩm và phiên bản đang dùng**, không hứa một biến cấu hình chung sẽ hoạt động với mọi HTTP server.

## 12. Tên header không phân biệt hoa/thường, nhưng giá trị token thì không được đoán

Các request:

```http
GET /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
authorization: Bearer opq_demo_T2
```

Vẫn có **hai Authorization field** về mặt HTTP semantics. Container/proxy phải xử lý header name **case-insensitive**. Tình huống này nên bị từ chối như duplicate.

Ngược lại, **raw opaque token** là credential do AS phát; không tùy ý:

- Đổi thành chữ thường;
- Decode URL rồi encode lại theo heuristic;
- Cắt sau dấu `.` hoặc `=` như với JWT;
- Xóa ký tự trông như padding;
- So “gần giống” token theo prefix;
- Chấp nhận token trong một `Authorization` value có dấu phẩy rồi lấy phần trước.

**Bearer token grammar** trong RFC 6750 cho phép các ký tự token68 nhất định, ví dụ chữ, số, `-`, `.`, `_`, `~`, `+`, `/` và `=` ở cuối. **Dấu phẩy không phải ký tự của bearer token**; nó thường báo hiệu giá trị mơ hồ sau khi proxy gộp field.

Đừng trộn việc **header name không phân biệt hoa/thường** với **token value được phép canonicalize**. Một thay đổi byte của opaque token có thể biến nó thành token khác/không tồn tại.

## 13. Header Authorization, Proxy-Authorization và header tự khai

**`Authorization`** là credential của request tới protected resource. **`Proxy-Authorization`** có mục đích khác: xác thực với proxy. Spring Security cho phép tùy biến tên header Bearer bằng `DefaultBearerTokenResolver.setBearerTokenHeaderName(...)` trong các môi trường đặc biệt, nhưng việc đó phải có **trust model rõ ràng**.

| Field | Vai trò | Nguy cơ khi lạm dụng |
| --- | --- | --- |
| `Authorization` | AuthN cho origin/Resource Server | Duplicate/ambiguous credentials |
| `Proxy-Authorization` | Credential cho proxy | Nhầm thành origin credential, lộ proxy secret |
| `X-Forwarded-Authorization` | Header tùy chỉnh, không phải bằng chứng OAuth mặc định | Client tự khai giá trị, backend tin nhầm |
| `X-Authenticated-User` | Identity assertion nội bộ chỉ nếu gateway được tin | Backend bị bypass nếu header Internet không bị xóa/ghi đè |
| `DPoP` | Proof JWT cho sender-constrained token | Proof cần kiểm theo token, request và chống replay |

**Không tự chọn `Proxy-Authorization` làm fallback khi Authorization có nhiều giá trị**. Với kiến trúc trusted gateway, nếu phải chuyển identity/credential qua header nội bộ, gateway phải **loại bỏ header client tự khai**, kết nối mTLS và backend chỉ tin gateway đã được xác thực.

Nếu cùng một request có cả `Authorization` và một custom token header, cần policy **one credential source** thật rõ: chỉ header nào được phép, có chặn request có cả hai hay không, và kiểm chính sách ở cả gateway/RS.

## 14. Phân biệt duplicate header với nhiều phương thức truyền access token

**RFC 6750** phân biệt trình bearer token qua header, form-encoded body và URI query theo điều kiện riêng. Nó yêu cầu client **không dùng nhiều phương pháp trình access token trong cùng request**. **RFC 9700 mục 4.3.2** yêu cầu OAuth client **MUST NOT** gửi access token trong URI query parameter.

Ví dụ request không được phép theo policy:

```http
GET /api/orders?access_token=opq_demo_T2 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

Ngay cả khi T1 và T2 giống nhau, không coi đây là request hợp lệ. Đừng chỉ dựa vào việc `DefaultBearerTokenResolver` **mặc định bỏ qua query token** rồi kết luận request an toàn: query có thể bị log ở CDN/WAF và vẫn vi phạm chính sách truyền credential.

**Một điểm tinh tế:** `DefaultBearerTokenResolver` mặc định **không cho phép** URI query/body token, nên cơ chế phát hiện “multiple transport methods” bên trong resolver **không tự đồng nghĩa với policy từ chối mọi request có `access_token` query**. Để reject token trong URL, hãy áp riêng policy tại gateway/protected API, kiểm normalized query theo parser đáng tin và bảo đảm **log ở edge đã được redact trước khi request bị reject**.

**Không chặn nhầm AS introspection/revocation**: các endpoint `/introspect` (RFC 7662) và `/revoke` (RFC 7009) truyền `token=...` trong **form body** theo thiết kế, nhưng đó là các request **tới AS** với chính sách caller authentication riêng, không phải protected API nhận OAuth Bearer token qua query.

## 15. Nên trả HTTP 400, 401 hay 403?

Một thiết kế nên phân biệt các loại thất bại để client và hệ thống vận hành không hiểu nhầm:

| Tình huống | Bản chất lỗi | Hướng HTTP thường dùng |
| --- | --- | --- |
| Hai Authorization field | Request không hợp lệ/credential ambiguous | **400 `invalid_request`** |
| Một giá trị `Bearer T1, Bearer T2` | Cú pháp/credential ambiguous | **400 `invalid_request`** theo strict resolver |
| Header + query access token | Nhiều nguồn/cấm query token | **400 `invalid_request`** theo policy |
| Không có Bearer token vào protected endpoint | Chưa có bằng chứng xác thực | **401** với Bearer challenge |
| Một Bearer token sai format | Token credential malformed | Thường **401 `invalid_token`** theo resolver |
| Token `active:false`/expired/revoked | Token không được AS công nhận | **401 `invalid_token`** |
| Token active nhưng sai audience | Token không dành cho RS | Thường **401 `invalid_token`** |
| Token active đúng aud nhưng thiếu scope | Xác thực được, thiếu quyền | **403 `insufficient_scope`** |
| Token đủ scope nhưng không có quyền object | Domain authorization từ chối | **403/404** theo policy |
| AS introspection timeout, không có cache còn hạn | Không thể xác minh hiệu lực | Không cấp quyền; có thể **503** |

Ví dụ lỗi duplicate:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_request"}
```

**Lưu ý:** cách Spring Security trả body/challenge cụ thể phụ thuộc phiên bản và `AuthenticationEntryPoint`. HTTP response minh họa trên là **mục tiêu chính sách** chứ không khẳng định cấu hình mặc định tự sinh đúng JSON này.

Ví dụ token không được công nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Không đưa raw Authorization, `client_id`, `sub` hoặc toàn bộ bearer token vào `error_description`**. Nếu muốn client biết request có cấu trúc sai, dùng mã lỗi ổn định, không echo credential.

## 16. Unit test resolver với MockHttpServletRequest

Spring Test có `MockHttpServletRequest`, giúp tạo nhiều giá trị cho một header tại mức Servlet để xác nhận resolver **không chọn một token tùy ý**. Ví dụ JUnit 5:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

class StrictSingleAuthorizationBearerTokenResolverTest {

    private final BearerTokenResolver resolver =
        new StrictSingleAuthorizationBearerTokenResolver();

    @Test
    void acceptsOneBearerField() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer opq_test_T1");

        assertEquals("opq_test_T1", resolver.resolve(request));
    }

    @Test
    void rejectsTwoDifferentBearerFields() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader("Authorization", "Bearer opq_test_T1");
        request.addHeader("Authorization", "Bearer opq_test_T2");

        OAuth2AuthenticationException ex = assertThrows(
            OAuth2AuthenticationException.class,
            () -> resolver.resolve(request));
        assertEquals("invalid_request", ex.getError().getErrorCode());
    }

    @Test
    void rejectsTwoIdenticalBearerFields() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader("Authorization", "Bearer opq_test_T1");
        request.addHeader("Authorization", "Bearer opq_test_T1");

        assertThrows(OAuth2AuthenticationException.class,
            () -> resolver.resolve(request));
    }

    @Test
    void rejectsCommaCoalescedValue() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.addHeader("Authorization",
            "Bearer opq_test_T1, Bearer opq_test_T2");

        OAuth2AuthenticationException ex = assertThrows(
            OAuth2AuthenticationException.class,
            () -> resolver.resolve(request));
        assertEquals("invalid_request", ex.getError().getErrorCode());
    }

    @Test
    void returnsNullWhenThereIsNoBearerCredential() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        assertNull(resolver.resolve(request));
    }
}
```

**Điều cần bổ sung khi chạy test thật:**

- Kiểm cách `MockHttpServletRequest.addHeader` biểu diễn **hai giá trị**, và test thêm header name khác hoa/thường tùy behavior container.
- Mock test **không chứng minh CDN/gateway/container sẽ bảo toàn hai field** trên kết nối thật.
- Với request không credential, resolver trả `null`; **Spring authorization** quyết định route nào bị 401, không phải resolver tự trả 401.
- Test một giá trị `Bearer` malformed riêng để phân biệt `invalid_token` với `invalid_request`.
- Test rằng **delegate không được gọi** khi duplicate; nếu delegate là custom test spy, xác minh không có request tới AS.

## 17. Integration test: phải qua Servlet filter chain và AS stub

Unit test resolver chưa đủ. Để chứng minh ứng dụng thực dùng resolver, hãy gửi **HTTP request** qua Spring Security filter chain với một AS introspection test stub.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant GW as Gateway / Embedded Container
    participant F as BearerTokenAuthenticationFilter
    participant R as Strict BearerTokenResolver
    participant AS as Introspection Stub
    T->>GW: 2 Authorization headers (synthetic)
    GW->>F: Forward servlet request
    F->>R: resolve(request)
    alt Duplicates còn quan sát được
        R-->>F: invalid_request
        F-->>T: 400
        Note over AS: Không có introspection request
    else Gateway làm mất một header
        Note over GW: Test phải phát hiện ingress policy chưa đạt
        F->>R: Chỉ thấy một giá trị
        R->>AS: Có thể introspect một token
        Note over T,AS: Cần fix gateway, không đổ lỗi riêng Spring
    end
```

### Bốn lớp test nên tách

1. **Unit test của resolver:** `MockHttpServletRequest` có hai `getHeaders` values → `invalid_request`.
2. **MockMvc filter-chain test:** ứng dụng test có cấu hình Spring Security thật, request có duplicate header, expected 400; xác minh controller không chạy.
3. **AS-stub integration test:** với request duplicate, **không có POST introspection**; với một token hợp lệ, AS nhận một POST và trả `active:true`.
4. **End-to-end proxy/container test:** gửi request qua HTTP stack giống production (HTTP/1.1, HTTP/2 và các hop), kiểm **ingress không normalize rồi cho qua** và không log raw token.

**Chú ý `with(opaqueToken())` trong Spring Security Test:** cách này tạo `Authentication` giả cho MockMvc, thường **không đi qua BearerTokenResolver hoặc introspection**. Nó không phù hợp để chứng minh duplicate Authorization bị chặn.

## 18. Opaque introspection chỉ nên thấy một token rõ ràng

Khi strict resolver đã trả đúng T1, `OpaqueTokenIntrospector` mới hỏi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Hoặc:

```json
{"active": false}
```

**Cần phân biệt hai Authorization headers ở hai HTTP request khác nhau:**

- **Client → RS:** `Authorization: Bearer T1`, cần policy **một Authorization field** cho request tới API.
- **RS → AS:** `Authorization: Basic ...` là **credential của RS introspection caller**, request khác tới AS; `token=T1` nằm trong form body theo RFC 7662.

Không nhầm credential của AS introspection caller với OAuth client `client_id=sales-portal` trong metadata token. Không log Basic secret hoặc raw `token` của introspection.

**Một HTTP 200 từ introspection không tự chứng minh T1 active**; phải kiểm `active` và metadata cần cho RS. Duplicate header được xử lý **trước**, còn `active`/`aud`/`scope` là kiểm tra **sau khi** đã có một token rõ ràng.

## 19. Audience, scope và object authorization sau khi giải quyết header

Một token được chọn đúng về mặt HTTP vẫn cần các bước authorization:

```mermaid
flowchart TD
    H["Một Authorization field Bearer T1"] --> INT["Introspection T1 tại AS"]
    INT --> A{"active=true?"}
    A -- "Không" --> T401["401 invalid_token"]
    A -- "Có" --> AUD{"aud=orders-api?"}
    AUD -- "Không" --> T401
    AUD -- "Có" --> S{"Scope đúng operation?"}
    S -- "Không" --> T403["403 insufficient_scope"]
    S -- "Có" --> O{"User/client có quyền order/tenant?"}
    O -- "Không" --> OBJ["403/404 theo policy"]
    O -- "Có" --> OK["Cho request vào business handler"]
```

Ví dụ:

| Metadata token | API request | Kết luận |
| --- | --- | --- |
| `active:true, aud:orders-api, scope:orders.read` | GET `/api/orders/42` của chính user | Có thể cho phép sau ownership check |
| `active:true, aud:billing-api, scope:orders.read` | GET Orders API | **Từ chối sai audience** |
| `active:true, aud:orders-api, scope:orders.read` | POST tạo order cần `orders.write` | **403 thiếu scope** |
| `active:true, aud:orders-api, scope:orders.read` | GET order của tenant khác | **Từ chối object authorization** |
| `active:false` | Bất kỳ protected operation | **401** |

**Không “thử T2 nếu T1 sai audience/scope” khi request có hai Authorization fields.** Quy tắc xử lý duplicate độc lập với token có hợp lệ hay không. Nếu còn hai nguồn credential, request **đã lỗi từ trước khi kiểm quyền**.

## 20. Caching và revocation: duplicate không được làm thay cache key

Trong opaque-token system, introspection cache có thể cải thiện latency, nhưng nếu đặt sai chỗ:

- Gateway cache key theo **Authorization header đầu tiên**, Spring lại introspect header thứ hai.
- Cache positive `active:true` cho T1 nhưng request chứa T1 và T2 vẫn được chấp nhận vì code bỏ qua duplicate.
- Cache authentication theo `sub`, khiến token của cùng user nhưng khác audience/scope bị trộn.
- AS revoke T1 nhưng RS còn cache positive quá lâu.

**Thiết kế đúng:**

1. Reject duplicate Authorization **trước cache lookup**; không tạo cache entry cho request ambiguous.
2. Cache introspection (nếu có) theo **issuer/AS, token fingerprint có bảo vệ, RS caller/policy context**.
3. TTL không vượt `exp` được AS cung cấp nếu có và không vượt **revocation SLO** đã thiết kế.
4. Khi AS lỗi, không gán `active:true` hoặc kéo dài cache đã hết TTL.
5. Mỗi request vẫn phải kiểm **scope, audience, object permission**; nếu sender-constrained, kiểm **proof hiện tại**.

**Không dùng raw token làm cache key xuất hiện trong log/metrics**. Có thể dùng HMAC token fingerprint có secret quản lý đúng; fingerprint vẫn cần quyền truy cập và privacy controls.

## 21. DPoP và mTLS: duplicate token/headers không biến mất

**Bearer token** dựa trên khả năng sở hữu chuỗi token. **Sender-constrained token** thêm yêu cầu chứng minh sở hữu khóa:

- **DPoP (RFC 9449):** access token ràng buộc public key `cnf.jkt`; client gửi `Authorization: DPoP T1` và header `DPoP: <proof-jwt>`.
- **mTLS certificate-bound (RFC 8705):** token ràng buộc `cnf["x5t#S256"]`; RS so chứng chỉ đã được TLS stack hoặc trusted gateway xác minh.

**Không dùng strict Bearer resolver như bằng chứng rằng token DPoP/mTLS đã được xác minh.** `DefaultBearerTokenResolver` xử lý **Bearer** scheme; một ứng dụng thực sự hỗ trợ `Authorization: DPoP` phải dùng authentication/validation integration phù hợp RFC 9449.

Những tình huống cần test:

| Trường hợp | Kết quả an toàn |
| --- | --- |
| Hai `Authorization: DPoP ...` field | Từ chối duplicate theo policy của DPoP authentication layer |
| Một Bearer và một DPoP Authorization field | Không cho phép “chọn scheme nào hợp lệ” |
| Một Authorization DPoP nhưng hai `DPoP` proof headers | Từ chối proof ambiguous; không chọn một |
| DPoP token đúng nhưng proof sai `ath`/`htu`/`htm` | Từ chối |
| DPoP proof `jti` bị replay | Từ chối theo replay store/nonce policy |
| mTLS-bound token đi qua gateway có header client certificate tự khai | Không tin header; kiểm cert đã xác minh |

**Không nhầm lẫn:** DPoP `jti` là bài toán **replay của proof qua nhiều request**, còn **duplicate Authorization** là bài toán **nhiều credential trong một request**. Hai kiểm tra bổ sung nhau, không thay thế.

## 22. Logging, alerting và privacy khi từ chối duplicate

Một request chứa hai Authorization values có thể mang **hai credential thật**. Nếu middleware log nguyên request để phân tích, chính bước kiểm tra bảo mật lại tạo **token leakage**.

Ví dụ audit event **an toàn**:

```json
{
  "event_type": "security.ambiguous_authorization",
  "timestamp": "2026-12-05T08:45:00Z",
  "component": "orders-api-ingress",
  "route_group": "/api/orders/{id}",
  "outcome": "invalid_request",
  "field_name": "authorization",
  "observed_values": 2,
  "correlation_id": "req-demo-532"
}
```

**Không đưa vào log:**

- `Authorization` raw values, kể cả một phần token trước/sau dấu phẩy.
- Introspection form body `token=...`, client secret của RS, refresh token.
- Full URL/query nếu client đã gửi `?access_token=...`.
- DPoP proof JWT, mTLS private key, subject/tenant/client info không cần.
- `SecurityContext` hoặc `Authentication.getCredentials()`.

**Metrics hữu ích** gồm `security_duplicate_authorization_total` theo route group, HTTP version và edge/backend outcome, cùng `bearer_invalid_request_total`. Không gắn token, raw URL, `client_id` hay user ID làm metric labels.

**Quan sát giới hạn:** không log raw token để biết proxy đã gộp ra sao. Dùng **test token synthetic** và ghi **số field được quan sát, trạng thái reject, nơi đã reject**, hoặc trace ID không nhạy cảm tại mỗi hop.

## 23. Runbook ứng phó nếu phát hiện token lặp header trong production

Không phải mọi duplicate đều do tấn công: SDK có thể thêm Authorization hai lần hoặc proxy “thêm header” thay vì ghi đè. Dù nguyên nhân nào, **không cho request ambiguous đi tiếp**.

### Bước 1 — Xác định nơi phát hiện

Xem ingress/CDN, gateway, container, `BearerTokenResolver` và RS logs **đã redact** để biết lỗi được phát hiện ở lớp nào. Không dựa vào sự hiện diện của `401` để suy gateway đã chặn duplicate.

### Bước 2 — So sánh canonicalization giữa các hop

Trong môi trường test, gửi hai Authorization fields (giống và khác giá trị), theo cả HTTP/1.1 và HTTP/2 nếu được hỗ trợ. Xác định edge **reject**, **gộp** hay **chọn một**. Không tạo debug dump raw production traffic.

### Bước 3 — Kiểm việc lạm dụng credential

Nếu có bằng chứng token đã lọt vào log/proxy hoặc bị chuyển sai upstream, đánh giá **scope, audience, TTL, client/grant, dấu hiệu truy cập** và có thể cần **revoke token/family/credential** tương ứng. Duplicate riêng lẻ **không tự chứng minh token đã lộ**; phạm vi incident phải dựa trên bằng chứng.

### Bước 4 — Sửa nguồn và không hạ policy

Sửa SDK/interceptor gắn header hai lần, reverse proxy append thay vì overwrite, hoặc custom authentication filter dùng sai header. **Không chấp nhận duplicate “tạm thời” để khôi phục availability**; phải sửa upstream.

### Bước 5 — Triển khai kiểm thử chống tái diễn

Kiểm cả trường hợp giá trị giống nhau, khác nhau, Basic + Bearer, case variation, comma-coalesced, header + query, AS outage, cache và authorization. Thêm alert theo tỷ lệ reject nhưng không log token raw.

**Nếu token đã bị lộ và đang active**, AS có thể revoke theo RFC 7009 hoặc cơ chế quản trị tương ứng. RS có thể còn positive introspection cache trước revoke, do đó cần kiểm **SLO phản ánh revoke** ở mọi vùng.

## 24. Tình huống xuyên suốt: gateway và Spring chọn token khác nhau

Giả sử client `sales-portal` có hai opaque token test:

```text
T_READ:
  aud=orders-api
  scope=orders.read
  active=true

T_BILL:
  aud=billing-api
  scope=billing.read
  active=true
```

Một request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_test_T_READ
Authorization: Bearer opq_test_T_BILL
```

| Hành vi lớp | Nếu triển khai sai | Thiết kế đúng |
| --- | --- | --- |
| CDN/WAF | Chỉ log dòng thứ hai và forward cả hai | **Reject duplicate** trước logging raw credential |
| Gateway | Dùng dòng cuối để xác thực nhưng forward dòng đầu | Reject, không chọn token |
| Spring `DefaultBearerTokenResolver` | Có thể chỉ nhìn dòng đầu từ `getHeader` | `StrictSingleAuthorizationBearerTokenResolver` kiểm mọi giá trị còn nhìn thấy |
| Introspection | AS nhận T_READ, trả active | **Không gọi AS** nếu request ambiguous |
| Authorization | Scope read cho qua, dù request mơ hồ | Request bị **400 invalid_request** trước khi kiểm scope |
| Audit | Gắn token B ở gateway và token A ở backend | Chỉ ghi event duplicate, không khẳng định principal |

**Nếu gateway đã chọn một token và làm mất thông tin duplicate**, resolver trong Spring không sửa được sự cố đó. **Cần gateway reject trước khi normalize**. Đặt strict policy ở cả edge và RS tạo **defense in depth**, nhưng không thay test triển khai thực.

## 25. Ma trận kiểm thử đầy đủ

| Test | Kết quả kỳ vọng |
| --- | --- |
| Một Authorization Bearer hợp lệ | Resolver trả đúng token cho introspection |
| Không Authorization vào protected route | 401, không tự tạo principal |
| Hai Bearer headers khác nhau | 400 `invalid_request` theo strict policy |
| Hai Bearer headers giống nhau | 400, không deduplicate |
| Hai headers `Authorization`/`authorization` | 400 sau case-insensitive field handling |
| Authorization Bearer + Basic | 400 trên Bearer-only API |
| Authorization có comma-coalesced Bearer values | 400, không chọn phần trước/sau dấu phẩy |
| Authorization value có dấu phẩy trong một Bearer token | Bị từ chối theo grammar/policy |
| Một Bearer token với `=` padding hợp lệ | Không tự cắt padding; xử lý theo grammar |
| Một malformed Bearer token | Từ chối, không gọi AS với token sai format |
| Bearer scheme khác chữ hoa/thường | Default resolver xử lý theo spec, không chuẩn hóa token value |
| Header name duplicate qua HTTP/2 → HTTP/1.1 | Edge reject trước khi làm mất thông tin |
| HTTP/1.1 raw duplicate đến container | Edge hoặc servlet guard reject |
| Proxy ghép duplicate thành comma | Backend guard reject |
| Proxy chọn một và bỏ field còn lại | **E2E test fail** đến khi sửa ingress |
| Request có Authorization + `?access_token` | Protected API từ chối query token |
| Query `access%5Ftoken`/duplicate parameters | Normalized parser policy không bị bypass |
| AS introspection request form body chứa `token` | Không chặn nhầm API AS theo RFC 7662 |
| Token `active:false` | 401 `invalid_token` |
| AS trả HTTP 200 với `active:false` | Không coi token active |
| Token active sai audience | Từ chối |
| Token active thiếu scope | 403 `insufficient_scope` |
| Token active đủ scope nhưng tenant khác | 403/404 theo object policy |
| AS timeout, không cache hợp lệ | Không fail-open, phân loại dependency |
| Cache T1 được tạo trước revoke | Hết TTL/invalidation trong revocation SLO |
| Token T1 và T2 cùng `sub` khác scope | Không chia sẻ cached Authentication theo user ID |
| Unit test resolver hai headers | `OAuth2AuthenticationException.invalid_request` |
| MockMvc test với `with(opaqueToken())` | **Không được** coi là kiểm duplicate resolver |
| AS stub thấy request duplicate | **Không** nhận introspection call |
| Hai DPoP Authorization fields | DPoP layer reject duplicate |
| Hai DPoP proofs trong một request | Request-level DPoP policy từ chối |
| mTLS-bound token gửi cert header giả | Không tin proxy header do client tự khai |
| Structured logs/trace khi reject | Không chứa raw token hoặc full sensitive URI |
| Client SDK gửi duplicate do interceptor | Phát hiện và sửa SDK, không hạ security policy |
| Hai `Authorization` fields trên route public | Ingress policy vẫn reject nếu bảo vệ toàn endpoint theo thiết kế |

**Kiểm thử có phạm vi:** dùng môi trường test/staging với token synthetic, AS stub, proxy thực cùng phiên bản production. Không phát tán access/refresh token production vào log/monitoring hoặc traffic generator.

## 26. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist trước khi phát hành

- Định nghĩa **“một Authorization field, một Bearer credential”** cho protected API và áp dụng nhất quán tại edge/RS.
- Không chọn first/last, không deduplicate hai header giống nhau, không split comma rồi chọn token.
- Kiểm field name **case-insensitive**, gồm khả năng container/proxy gộp hoặc bỏ field.
- Gateway/CDN **reject trước khi normalize** nếu có thể, backend kiểm thêm `getHeaders(...)`.
- Dùng `BearerTokenResolver` tùy biến thay vì filter tự tạo authenticated principal.
- `DefaultBearerTokenResolver` vẫn xử lý grammar và không bật form/query token trừ khi có policy phù hợp; **query token bị cấm theo RFC 9700**.
- Chặn credential trong query tại protected routes, không chỉ bỏ qua nó khi header có giá trị.
- Chỉ gọi AS introspection sau khi đã giải quyết **một** token hợp lệ về cấu trúc.
- Introspection AS được xác thực bằng credential của RS và kết quả được kiểm `active`.
- Sau xác thực, RS kiểm **audience, scope, expiration/revocation, tenant/object authorization**.
- Không để AS unavailable hoặc positive cache quá TTL làm hệ thống fail-open.
- Nếu DPoP/mTLS, xử lý duplicate/PoP bằng lớp authentication phù hợp; không coi strict Bearer resolver thay proof verification.
- Bảo vệ `Authorization`, `DPoP`, raw token và introspection body khỏi logs/traces/cache metrics.
- Có unit, MockMvc filter-chain, AS-stub integration và **E2E test qua gateway/container thật** cho các biến thể duplicate.
- Giám sát `invalid_request` và event duplicate qua **counts/correlation ID**, không qua token value.
- Có runbook xử lý SDK/proxy normalization lỗi, rà soát leak và revoke đúng phạm vi nếu token thật bị lộ.

### Câu hỏi tự kiểm tra

1. “Hai Authorization field” khác “một Bearer token dùng ở hai request” ở điểm nào?
2. Tại sao hai field `Authorization: Bearer T1` **giống nhau** vẫn phải từ chối theo policy an toàn?
3. RFC 9110 giải thích việc lặp HTTP field line như thế nào, và vì sao không thể gộp hai Bearer credential thành comma-list?
4. `getHeader("Authorization")` và `getHeaders("Authorization")` khác nhau ở điểm nào?
5. Nếu gateway chọn token đầu và bỏ token sau, Spring backend có còn phát hiện được duplicate nguyên gốc không?
6. Tại sao `DefaultBearerTokenResolver` không được mặc nhiên coi là lớp chặn **mọi** Authorization header duplicate?
7. Vì sao nên reject duplicate trước khi introspection, ngay cả khi một trong hai token là active?
8. Khi một `Authorization` chứa `Bearer T1, Bearer T2`, nên tự split token hay từ chối?
9. Nếu request có Bearer header và `access_token` trong query, tại sao chỉ “bỏ qua query” không đủ an toàn?
10. Khi AS trả HTTP 200 với `active:false`, hệ thống có xác thực thành công không?
11. Khi token active nhưng audience khác, hoặc thiếu scope, phản hồi khác nhau thế nào?
12. Tại sao `with(opaqueToken())` của MockMvc không chứng minh `BearerTokenResolver` đã kiểm duplicate?
13. Vì sao DPoP `jti` replay check không thay duplicate Authorization check?
14. Cần đo gì ở CDN/gateway/Servlet để biết cấu hình duplicate policy đang thực sự có hiệu lực mà không log raw token?
15. Nếu một token bị lộ qua log trong sự cố duplicate, sửa proxy thôi đã đủ chưa?

**Ghi nhớ:** **token lặp header là lỗi cấu trúc request và ranh giới chọn credential, không phải lỗi nội dung opaque token**. Một protected API chỉ nên dùng **một Authorization field với một Bearer token**, từ chối các field lặp dù giống nhau, và không “sửa” request bằng cách chọn token đầu/cuối. Trong Spring Security, `DefaultBearerTokenResolver` thường đọc một giá trị qua `getHeader(...)` nên **không nên giả định nó kiểm hết duplicate field lines**; một `BearerTokenResolver` chặt chẽ có thể kiểm `getHeaders(...)` và comma-coalesced values, nhưng **ingress phải chặn trước khi proxy làm mất thông tin**. Chỉ sau đó RS mới introspect, kiểm **`active`, audience, scope, revocation/cache và quyền dữ liệu**.

**Tài liệu chuẩn và Spring Security tham khảo:**

- **RFC 9110** — *HTTP Semantics*, đặc biệt mục 5.3 Field Order/Multiple Field Lines: https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 6750** — *OAuth 2.0 Bearer Token Usage*, mục 2 và 3: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*, mục 4.3.2: https://www.rfc-editor.org/rfc/rfc9700.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- Spring Security — *OAuth 2.0 Resource Server Bearer Tokens*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *DefaultBearerTokenResolver API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html
- Spring Security source — *DefaultBearerTokenResolver.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.java
