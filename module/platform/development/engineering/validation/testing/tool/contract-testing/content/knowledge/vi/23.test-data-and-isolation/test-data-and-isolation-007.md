# Xử lý token ngắn hạn mà không làm thay đổi cam kết giao tiếp

## 1. Vấn đề: token thay đổi liên tục, HTTP contract thì cần ổn định

Các ứng dụng Java/Spring thường bảo vệ API bằng OAuth 2.0 Bearer token hoặc JWT. Access token có thời hạn ngắn, có thể chỉ vài phút; sau khi hết hạn, consumer phải lấy token mới hoặc dùng refresh token theo grant flow phù hợp. Điều này tạo ra một thách thức cho contract testing: nếu mỗi lần chạy Pact lại ghi giá trị token thật vào hợp đồng, Pact file sẽ chứa dữ liệu thay đổi theo thời gian, dễ hết hạn và có nguy cơ làm lộ credential.

**Cam kết giao tiếp của API thường là consumer phải gửi một thông tin xác thực Bearer hợp lệ với quyền phù hợp; giá trị token cụ thể là dữ liệu runtime ngắn hạn.** Contract nên bảo vệ những phần ổn định của giao tiếp, còn việc cấp phát, hết hạn, làm mới và xác thực token cần được kiểm thử ở lớp phù hợp.

Ta dùng hai ứng dụng Spring Boot:

- `checkout-consumer`: gọi API sản phẩm để kiểm tra trước khi tạo đơn hàng.
- `product-provider`: cung cấp endpoint `GET /products/{id}`, bảo vệ bằng OAuth 2.0 Resource Server.
- `identity-provider`: hệ thống cấp access token cho consumer; trong test, phần này được thay bằng fixture hoặc test server được kiểm soát.

Bài học thuộc chương **Dữ liệu và cô lập** trong module thực hành contract testing với Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Ta tập trung vào cách giữ token khỏi Pact artifact, tạo dữ liệu xác thực ổn định cho provider verification, kiểm tra token lifecycle mà không phải chờ token thật hết hạn và giữ nguyên ý nghĩa bảo mật của API.

Sau bài này, bạn có thể:

1. Phân biệt access token runtime với cam kết HTTP mà contract cần bảo vệ.
2. Thiết kế consumer Pact test dùng token giả lập hoặc token mẫu không bí mật.
3. Kiểm tra header Authorization mà không đóng đinh giá trị token cụ thể.
4. Cấu hình provider verification để request được xác thực bằng credential test hợp lệ.
5. Kiểm thử expiry/refresh bằng clock và token provider có thể điều khiển.
6. Cô lập token cache, identity, scope và dữ liệu giữa các test.
7. Đưa kiểm tra xác thực vào CI/CD mà không phát tán token trong log hoặc Pact Broker.

## 2. Tách ba lớp: hợp đồng API, cấp token và kiểm tra bảo mật

Một request đến provider có thể có dạng:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
Authorization: Bearer eyJ...<access-token>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Có ba mối quan tâm riêng:

| Lớp | Nội dung | Cách kiểm thử phù hợp |
|---|---|---|
| API interaction | Method, path, header, status, body, matcher | Pact consumer test và provider verification |
| Token acquisition/lifecycle | Lấy token, cache, thời hạn, refresh, xử lý lỗi từ identity provider | Unit/component test cho token client; integration test với test issuer hoặc mock identity provider |
| Resource authorization | Token có issuer, audience, scope/role phù hợp; endpoint cho phép hoặc từ chối request | Spring Security integration test và provider verification với principal/credential test được kiểm soát |

Contract test của `checkout-consumer` cần bảo vệ việc client gửi header xác thực theo giao thức API và xử lý response. Nó không cần ghi nguyên token production vào Pact. Một token có thể được cấp lại nhiều lần với cùng issuer, audience và scope nhưng chuỗi ký hiệu của nó khác nhau; consumer vẫn đang thực hiện cùng cam kết giao tiếp.

Tuy nhiên, không nên xóa hoàn toàn yếu tố bảo mật khỏi test. Nếu endpoint yêu cầu `products:read`, test phải có cách chứng minh request được gửi với quyền phù hợp và provider từ chối request không có quyền. Ta chỉ tách **giá trị bí mật ngẫu nhiên** khỏi **quy tắc xác thực ổn định**.

### Access token và refresh token

- **Access token:** credential được gửi tới resource server, thường dưới header `Authorization: Bearer ...`; có thời hạn và phạm vi quyền.
- **Refresh token:** credential dùng với authorization server để lấy access token mới theo grant flow cho phép; không được gửi tới API resource server.
- **Client credentials flow:** service thường lấy access token mới bằng client authentication khi cần; không nhất thiết có refresh token.
- **Authorization code flow:** ứng dụng có thể dùng refresh token tùy cấu hình và chính sách của authorization server.

Không đưa refresh token, client secret hoặc access token thật vào Pact file, fixture commit vào Git hay log CI. Pact artifact có thể được publish lên Broker và chia sẻ cho nhiều pipeline; mọi giá trị bên trong nên được xem là dữ liệu có thể bị người khác đọc.

## 3. Điều gì thuộc contract, điều gì là dữ liệu runtime?

Ví dụ consumer cần gọi `GET /products/{id}` với Bearer token có quyền đọc sản phẩm. Những điều có thể thuộc contract:

- Request dùng method GET và path đúng.
- Header Authorization có dạng Bearer credential.
- Provider trả 200 và JSON theo cấu trúc consumer cần khi credential hợp lệ.
- Provider trả 401 khi thiếu hoặc token không hợp lệ, nếu consumer cần xử lý trường hợp đó.
- Provider trả 403 khi credential hợp lệ nhưng thiếu quyền, nếu hành vi này là một phần API consumer cần.

Những thứ thường không nên đóng đinh trong contract:

- Chuỗi access token cụ thể được identity provider phát hành.
- Thời điểm `iat`, `exp`, `nbf` của một token production.
- Chữ ký JWT hoặc secret dùng để ký token.
- Client secret, refresh token hoặc private key.
- Token cache entry tồn tại giữa các lần chạy test.

| Thuộc tính | Có nên ràng buộc trong contract? | Lý do |
|---|---|---|
| Header Authorization có Bearer scheme | Có, nếu API yêu cầu | Đây là hình thức request consumer phải gửi |
| Token là chuỗi ký hiệu chính xác | Thường không | Thay đổi mỗi lần cấp và có thể hết hạn |
| Scope cần có để đọc sản phẩm | Có thể biểu diễn qua hành vi/interaction bảo mật | Scope là ý nghĩa quyền, không phải token value |
| JWT issuer/audience | Kiểm tra trong security integration test; đưa vào contract khi consumer phụ thuộc semantics đó | Đây là chính sách xác thực, không nên biến thành token mẫu bí mật |
| Token expiry timestamp cụ thể | Không | Là dữ liệu runtime |
| 401 khi thiếu/sai token | Có thể là interaction riêng | Consumer có thể cần xử lý unauthorized |
| 403 khi thiếu scope | Có thể là interaction riêng | Phân biệt đã xác thực nhưng không được phép |

Một token test có thể xuất hiện như **example value không bí mật** trong Pact nếu matcher cần một giá trị mẫu. Điều quan trọng là không dùng token production và không biến chuỗi ví dụ đó thành cam kết rằng provider phải chấp nhận đúng một token cố định.

## 4. Thiết kế consumer để token có thể thay đổi mà API client không đổi

Đừng để code gọi API tự tạo JWT hoặc đọc secret từ một file test. Tách việc lấy token khỏi HTTP client bằng một abstraction nhỏ:

```java
public interface AccessTokenProvider {
    String getAccessToken();
}
```

API client sử dụng provider này để gắn header:

```java
public final class ProductClient {
    private final WebClient webClient;
    private final AccessTokenProvider tokenProvider;

    public ProductClient(
            WebClient webClient,
            AccessTokenProvider tokenProvider) {
        this.webClient = webClient;
        this.tokenProvider = tokenProvider;
    }

    public Mono<ProductDto> find(String id) {
        return webClient.get()
                .uri("/products/{id}", id)
                .headers(headers -> headers.setBearerAuth(
                        tokenProvider.getAccessToken()))
                .retrieve()
                .bodyToMono(ProductDto.class);
    }
}
```

Trong production, implementation của `AccessTokenProvider` có thể dùng Spring Security OAuth2 Client và `OAuth2AuthorizedClientManager` để lấy/cấp lại token theo registration đã cấu hình. Trong consumer Pact test, thay implementation đó bằng một provider test trả token mẫu không bí mật.

Ví dụ test provider:

```java
final class FixedTestAccessTokenProvider
        implements AccessTokenProvider {
    @Override
    public String getAccessToken() {
        return "contract-test-access-token";
    }
}
```

Token này chỉ là fixture. Nó không phải JWT hợp lệ và không được dùng để gọi provider thật có xác minh chữ ký. Trong consumer test, Pact mock server chỉ cần nhận request do client gửi để kiểm tra method, path, header và response mapping.

### Giữ nguyên client production trong Pact test

Pact test nên khởi tạo `ProductClient` thật với base URL của Pact mock server và `FixedTestAccessTokenProvider`. Như vậy:

1. Client thực hiện cùng logic tạo request như production.
2. Token provider là dependency được thay bằng fixture.
3. Pact kiểm tra request mà client thực sự gửi.
4. JSON response được deserialize vào DTO thật.
5. Không cần gọi identity provider bên ngoài trong mỗi Pact test.

Không thay cả `ProductClient` bằng một mock trả `ProductDto` trực tiếp; làm vậy bỏ qua HTTP serialization, header và request path mà contract test cần kiểm tra.

## 5. Matcher cho Authorization header thay vì so sánh token cố định

Nếu Pact ghi chính xác `Authorization: Bearer contract-test-access-token`, provider verification có thể bị ràng buộc vào giá trị mẫu đó. Đây không phải cách mô tả tốt cho credential ngắn hạn.

Nên mô tả quy tắc ổn định: header phải có Bearer scheme và có một giá trị token không rỗng. Tùy Pact JVM version, sử dụng header matcher dạng regex hoặc matcher tương đương. Ví dụ minh họa ý nghĩa:

```text
Header:
  Authorization: "Bearer contract-test-access-token"

Matching rule:
  Authorization matches:
    ^Bearer [A-Za-z0-9._~-]+$
```

Chuỗi `contract-test-access-token` chỉ là example value để hiển thị interaction; matcher kiểm tra dạng header. Cú pháp khai báo matcher trong Pact DSL thay đổi theo phiên bản và DSL đang sử dụng; hãy dùng API matcher header tương ứng của Pact JVM version trong dự án. Không bỏ matcher rồi vô tình để Pact so sánh token ngẫu nhiên theo exact value.

### Có cần đưa scope vào Authorization header matcher không?

Không. Scope không nằm trong chuỗi Bearer token theo một format HTTP header chung. Scope thường nằm trong claim hoặc thông tin token do authorization server phát hành. Resource server xác minh chữ ký/issuer/audience rồi ánh xạ claim thành authority. Nếu consumer cần một scope cụ thể, hãy kiểm tra luồng token acquisition và provider authorization riêng, hoặc dùng provider state/fixture thể hiện principal có quyền tương ứng trong verification.

## 6. Kiểm thử lấy token và refresh riêng với contract API

Nếu `checkout-consumer` gọi identity provider để lấy access token, đó là một integration dependency riêng. Không cần biến mỗi Pact interaction với `product-provider` thành một cuộc gọi đến identity provider thật.

Một cấu trúc service đơn giản:

```java
public interface TokenClient {
    Mono<TokenResponse> requestClientCredentialsToken();
}

public record TokenResponse(
        String accessToken,
        long expiresIn,
        String tokenType
) {}

public final class ClientCredentialsTokenProvider
        implements AccessTokenProvider {
    private final TokenClient tokenClient;
    // Token cache, expiry policy và clock được inject.
}
```

Các test có thể tách thành:

| Test | Token source | Điều được chứng minh |
|---|---|---|
| Product consumer Pact test | Fixed test token provider | Client gọi product API đúng interaction |
| Token client contract/integration test | Mock/test identity provider | Request cấp token, client authentication và response token được xử lý đúng |
| Token cache unit test | Token response fixture và clock giả lập | Cache token, làm mới trước hạn, tránh gọi issuer quá nhiều |
| Resource server security test | JWT ký bằng test key hoặc test issuer | Provider xác minh issuer/audience/expiry/scope và trả đúng 401/403 |
| End-to-end auth test | Identity provider trong môi trường test | Luồng cấp token đến gọi resource server hoạt động với cấu hình gần thực tế |

Nếu identity provider là một API mà consumer trực tiếp phụ thuộc, có thể tạo contract riêng cho token endpoint. Khi đó contract cần mô tả các trường ổn định mà client dùng, ví dụ `access_token`, `token_type`, `expires_in`, cùng request parameters cần thiết. **Giá trị access token trong response vẫn phải là example/matcher, không phải credential thật.**

Token endpoint có thể dùng form-encoded body, Basic authentication hoặc cơ chế client authentication khác. Contract phải phản ánh cấu hình thực tế; không tự giả định mọi OAuth server dùng cùng một cách.

## 7. Xử lý token ngắn hạn bằng clock có thể điều khiển

Một lỗi thường gặp trong test là dùng token thật, chờ vài phút để nó hết hạn rồi mới kiểm tra refresh. Test như vậy chậm, phụ thuộc thời gian và có thể flake khi CI bị tải.

Hãy inject `Clock` vào token cache để điều khiển thời điểm:

```java
public final class CachedAccessTokenProvider
        implements AccessTokenProvider {
    private final TokenClient tokenClient;
    private final Clock clock;
    private final Duration refreshSkew;

    private CachedToken cached;

    public CachedAccessTokenProvider(
            TokenClient tokenClient,
            Clock clock,
            Duration refreshSkew) {
        this.tokenClient = tokenClient;
        this.clock = clock;
        this.refreshSkew = refreshSkew;
    }

    // Pseudocode: phần đồng bộ/async và error handling phụ thuộc ứng dụng.
    public boolean shouldRefresh(CachedToken token) {
        return token == null
                || !clock.instant().plus(refreshSkew)
                        .isBefore(token.expiresAt());
    }

    @Override
    public String getAccessToken() {
        // Lấy token mới khi cache null hoặc sắp hết hạn.
        // Không trả token đã hết hạn cho API client.
        return cached.value();
    }
}

record CachedToken(String value, Instant expiresAt) {}
```

Đoạn mã tập trung vào chính sách refresh; implementation thực tế phải đảm bảo lấy token mới trước khi trả về, đồng bộ khi nhiều request cùng cần refresh và xử lý lỗi từ token endpoint. `refreshSkew` là khoảng đệm để tránh token hết hạn giữa lúc client gửi request và provider nhận request.

Ví dụ token có `expires_in = 300` giây. Ứng dụng có thể làm mới khi thời gian còn lại nhỏ hơn một khoảng đệm đã chọn theo độ trễ hệ thống. Không nên hard-code một con số áp dụng cho mọi môi trường; dựa vào TTL được issuer cấp, network latency và chính sách vận hành.

### Test expiry không cần sleep

Dùng `Clock.fixed` hoặc `Clock.offset` để điều khiển thời gian:

```java
Instant issuedAt = Instant.parse("2026-12-12T10:00:00Z");
Clock initialClock = Clock.fixed(
        issuedAt, ZoneOffset.UTC);

Clock afterExpiry = Clock.fixed(
        issuedAt.plusSeconds(301), ZoneOffset.UTC);
```

Test có thể:

1. Trả token fixture có thời hạn 300 giây.
2. Gọi API lần đầu và xác nhận token được cache.
3. Dùng clock ban đầu để xác nhận request tiếp theo tái sử dụng token còn hiệu lực.
4. Thay clock sang thời điểm đã vượt TTL/refresh window.
5. Xác nhận token provider gọi issuer fixture để lấy token mới.
6. Xác nhận API client sử dụng token mới.

Không dùng `Thread.sleep` để đợi token hết hạn. Không dựa vào đồng hồ hệ điều hành của CI để tạo kết quả test quyết định.

### Lấy thời hạn từ nguồn đáng tin cậy

Nếu token endpoint trả `expires_in`, client nên dựa vào response đó theo giao thức đã thống nhất. Nếu hệ thống dùng JWT, claim `exp` có thể được resource server xác minh sau khi kiểm tra chữ ký và claim cần thiết. Không nên chỉ decode payload JWT ở consumer rồi tin giá trị đó mà không xác minh; nội dung JWT chưa được xác minh không phải bằng chứng token hợp lệ.

## 8. Provider verification: tạo token hợp lệ trong môi trường test

Consumer Pact test có thể dùng token mẫu vì request chỉ đến mock server. Nhưng provider verification chạy qua resource server thật, nên nếu Spring Security xác minh chữ ký JWT, token mẫu không ký hợp lệ sẽ nhận 401. Có ba cách tiếp cận phổ biến:

### Cách A: dùng test issuer/JWT ký bằng khóa chỉ dành cho test

Test environment cấu hình resource server tin một public key dành riêng cho test. Provider verification tạo token có issuer, audience, expiry và scope phù hợp, ký bằng private key test. Không dùng private key production hoặc token từ tài khoản thật.

Ưu điểm: kiểm tra được đường xác minh JWT thật của Spring Security. Cần bảo đảm key/issuer test chỉ được chấp nhận trong profile test và không bị đưa vào production.

### Cách B: chạy identity provider giả lập trong integration environment

Khởi chạy test issuer hoặc mock OAuth server có khả năng cấp token, sau đó cấu hình provider test xác minh issuer tương ứng. Cách này hữu ích khi cần kiểm tra cả token acquisition và resource server trong một luồng. Đổi lại, môi trường test có thêm thành phần và cần cô lập dữ liệu/port.

### Cách C: test authentication adapter riêng, thay identity ở provider contract test

Nếu mục tiêu của Pact provider verification là kiểm tra payload/HTTP interaction, có thể cấu hình một authentication adapter test có principal/scopes xác định. Tuy nhiên, đây là một profile test có thay đổi đường xác thực; phải có security integration tests riêng chứng minh cấu hình Resource Server production vẫn xác minh token đúng. Không được vô tình vô hiệu hóa security filter rồi tuyên bố đã kiểm tra authentication.

### Khung provider verification với test target

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists for a reader")
    void prepareAuthorizedProduct() {
        // Tạo sản phẩm trong database test.
        // Cấu hình fixture/principal có products:read theo test profile.
    }
}
```

Đây là khung test, không phải cấu hình token hoàn chỉnh. Với JWT Resource Server, cần cấu hình test issuer/public key và cách cung cấp credential cho request verification. Có thể dùng request filter của Pact verification để thay token example trong Pact bằng một test token hợp lệ, nếu phiên bản Pact JVM đang dùng hỗ trợ cơ chế đó. Việc thay credential phải giữ nguyên request semantics và matcher; không sửa Pact artifact thành token production.

Nếu test target là HTTP server thực trên cổng ngẫu nhiên, `@WithMockUser` hoặc MockMvc post-processor không tự áp dụng vào request HTTP bên ngoài do Pact gửi. Chúng chỉ tác động đến security context trong test execution tương ứng. Để kiểm tra bearer auth qua HTTP thật, phải cung cấp credential mà Resource Server test thực sự chấp nhận.

## 9. Provider state và scope: kiểm tra quyền mà không lưu token

Một interaction có thể cần người gọi có quyền `products:read`. Contract có thể mô tả hành vi khi có credential hợp lệ, nhưng provider verification cần chuẩn bị principal/authorization phù hợp.

Provider state nên mô tả điều kiện nghiệp vụ và quyền cần có:

- `product sku-42 exists for a reader`: sản phẩm tồn tại, principal có scope đọc.
- `product sku-42 exists for a writer only`: sản phẩm tồn tại nhưng principal không có scope đọc.
- `product sku-42 does not exist for a reader`: principal hợp lệ nhưng tài nguyên không tồn tại.

Tách các trường hợp giúp kiểm tra:

| Request | Token | Kết quả mong đợi | Ý nghĩa |
|---|---|---|---|
| GET product | Thiếu | 401 | Chưa xác thực |
| GET product | Hết hạn/không hợp lệ | 401 | Credential không được chấp nhận |
| GET product | Hợp lệ, không có `products:read` | 403 | Đã xác thực nhưng không đủ quyền |
| GET product | Hợp lệ, có `products:read` | 200 hoặc 404 theo state | Có quyền; kết quả phụ thuộc tài nguyên |

Không nên gom tất cả trường hợp vào một Pact interaction thành công. Nếu consumer cần xử lý 401/403, tạo interaction riêng hoặc test security riêng với provider state rõ ràng. Tránh để provider state chỉ đổi một biến global làm bypass toàn bộ Spring Security mà không có test bảo vệ security thật.

## 10. Cô lập token cache và dữ liệu giữa các test

Một nguồn lỗi phổ biến là token cache hoặc authorized-client store được chia sẻ giữa nhiều test. Test A lấy token có scope đọc; test B cần token scope ghi nhưng vô tình nhận lại token cũ. Một test khác làm token hết hạn khiến thứ tự chạy ảnh hưởng kết quả.

Các nguyên tắc cô lập:

1. Tạo token provider/cache riêng cho mỗi test hoặc mỗi application context có cấu hình rõ.
2. Không dùng static mutable cache dùng chung giữa các test.
3. Nếu dùng Spring OAuth2 Authorized Client Service, làm sạch test client registration/principal entry sau mỗi test khi cần.
4. Phân biệt cache theo client registration, principal, audience và scope; không tái sử dụng token sai ngữ cảnh.
5. Dùng clock giả lập thay vì sửa đồng hồ hệ thống hoặc chờ token thật hết hạn.
6. Tạo test token riêng cho từng test suite, dùng key test và TTL đủ cho thời gian chạy test.
7. Không ghi token vào assertion message, HTTP wire log, Pact file hoặc CI artifact.

Ví dụ một test dùng token provider độc lập:

```java
@Test
void sendsBearerHeaderToProductApi() {
    AccessTokenProvider tokenProvider =
            () -> "contract-test-token-001";

    ProductClient client = new ProductClient(
            webClientPointingToPactMockServer,
            tokenProvider);

    // Gọi client và xác nhận Pact interaction được thực hiện.
}
```

Trong test suite thực tế, fixture có thể tạo token khác nhau cho từng test để phát hiện việc cache chia sẻ nhầm. Token fixture vẫn phải là dữ liệu giả, không phải token từ identity provider production.

## 11. Không làm rò rỉ token qua Pact, log và CI

Pact Broker và Maven repository có thể được nhiều người/runner truy cập. Nếu token thật bị ghi vào Pact, nó có thể tồn tại trong lịch sử artifact lâu hơn TTL của token. Token hết hạn không làm việc lưu trữ đó an toàn: log, refresh token hoặc credential khác có thể vẫn còn giá trị.

Quy tắc bảo vệ:

- Dùng token giả hoặc example value không bí mật trong consumer Pact test.
- Không commit access token, refresh token, client secret, private key hoặc password vào Git.
- Tắt/redact header Authorization trong HTTP wire logging và exception logging.
- Không in token khi assertion fail; chỉ ghi nhận header có/không, scheme hoặc trạng thái xác thực.
- Không upload Pact/trace chứa credential thật thành CI artifact.
- Cấp test secret từ secret store khi test cần ký JWT; giới hạn quyền và vòng đời.
- Nếu credential thật bị lộ, xử lý như sự cố secret: revoke/rotate theo hệ thống phát hành, đánh giá artifact/log đã lưu và thu hồi quyền truy cập.

Ví dụ log an toàn:

```text
request.method=GET
request.path=/products/sku-42
authorization.scheme=Bearer
authorization.present=true
authorization.value=[REDACTED]
response.status=200
```

Không log token prefix dài để "dễ debug" nếu không có nhu cầu bảo mật rõ ràng. Thông tin scheme/presence/status thường đủ để điều tra việc header có được gắn hay không.

## 12. 401, 403 và refresh: không retry mù quáng

Khi gọi API, token có thể hết hạn giữa lúc được lấy và lúc provider xác minh. Consumer cần phân biệt:

- **401 Unauthorized:** token thiếu, hết hạn, sai chữ ký, issuer/audience không hợp lệ hoặc không được chấp nhận.
- **403 Forbidden:** token hợp lệ nhưng principal không đủ quyền, tùy chính sách Resource Server.

Không phải mọi 401 đều có thể giải quyết bằng refresh. Một token có thể sai audience hoặc chữ ký; refresh rồi gọi lại liên tục sẽ tạo vòng lặp. Với 403, lấy token mới thường không giúp ích nếu scope/role vẫn không thay đổi.

Một retry policy có thể:

1. Chỉ thử refresh một lần khi response thể hiện lỗi token hết hạn/invalid token mà client có thể xử lý.
2. Lấy token mới và retry request khi operation an toàn hoặc có idempotency protection.
3. Không retry vô hạn; giữ giới hạn số lần và timeout.
4. Với POST tạo đơn hàng, không gửi lại tùy tiện nếu request có thể đã được xử lý; dùng idempotency key hoặc truy vấn trạng thái trước khi retry.
5. Nếu nhận 403, trả lỗi quyền phù hợp thay vì refresh liên tục.

Contract tests có thể mô tả 401/403 nếu consumer phụ thuộc cách xử lý đó. Test retry/refresh nên kiểm tra riêng token provider và client policy với response fixture, clock giả lập và số lần gọi xác định.

## 13. Bảng phân bổ test cho token ngắn hạn

| Kịch bản | Test nên chịu trách nhiệm | Kết quả cần chứng minh |
|---|---|---|
| Client gắn Bearer header vào Product API | Consumer Pact test | Header được gửi theo matcher; không phụ thuộc token value thật |
| Consumer lấy access token từ issuer | Token client integration/contract test | Request cấp token và response token được xử lý đúng |
| Token còn hạn được cache | Unit test token provider | Không gọi issuer lại không cần thiết |
| Token gần hết hạn | Unit test với clock | Refresh trước ngưỡng an toàn |
| Token đã hết hạn | Unit/security integration test | Token cũ bị từ chối; client lấy token mới theo policy |
| Token thiếu scope | Provider security test | 403 theo chính sách API |
| Token sai chữ ký/issuer/audience | Resource Server integration test | 401; không bypass xác thực |
| Provider response với token hợp lệ | Pact provider verification | Interaction thực tế đáp ứng contract |
| Nhiều test chạy song song | Isolation test | Không dùng nhầm token/cache/principal giữa test |
| CI publish Pact và log | Pipeline/security check | Artifact và log không chứa secret thật |

Một test suite nhanh không nhất thiết phải khởi động identity provider cho mọi Pact interaction. Nhưng ít nhất một nhóm security integration tests phải chứng minh resource server xác minh credential thực sự theo cấu hình gần production.

## 14. Những lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Pact consumer test fail vì token khác mỗi lần | Exact-match Authorization header | Dùng fixture không bí mật và matcher cho Bearer header |
| Provider verification trả 401 dù Pact consumer test xanh | Token mẫu không được test Resource Server chấp nhận | Cấp test JWT/test issuer hoặc request filter thay credential bằng token hợp lệ |
| Test đầu xanh, test sau 401 | Token cache dùng chung hoặc clock/expiry phụ thuộc thứ tự | Cô lập cache, inject clock, reset authorized-client store |
| CI thỉnh thoảng fail do token hết hạn | Dùng token thật có TTL ngắn, suite chạy lâu | Dùng test issuer/token fixture và TTL phù hợp; không dựa vào token production |
| 403 bị xử lý như token hết hạn | Không phân biệt authentication và authorization | Tách policy 401/403, kiểm tra scope/authority |
| Request retry tạo hai đơn hàng | Retry POST không idempotent | Dùng idempotency key và kiểm tra trạng thái trước khi retry |
| Pact Broker artifact chứa credential | Token thật bị ghi vào Pact | Dừng publish artifact đó, revoke/rotate secret và rà soát log/artifact |
| `@WithMockUser` xanh nhưng HTTP provider verification 401 | Security context của test không áp dụng cho request HTTP bên ngoài | Cung cấp credential test được Resource Server chấp nhận |
| Token mới vẫn bị từ chối | Audience/issuer/scope/key không đúng hoặc clock skew | Kiểm tra claims đã xác minh, issuer metadata, key rotation và thời gian |

Khi điều tra, không yêu cầu in toàn bộ token. Ghi nhận request ID, issuer, audience/scope đã được xác minh theo cách không lộ credential, thời điểm hết hạn và mã lỗi. Nếu cần so sánh token, dùng fingerprint an toàn theo quy trình nội bộ thay vì ghi chuỗi token vào log.

## 15. Đưa token test vào CI/CD

Một pipeline có thể chia thành các lớp:

```mermaid
flowchart TD
    A[Consumer commit] --> B[Unit tests: token cache and clock]
    B --> C[Token client tests with test issuer]
    C --> D[Consumer Pact test with fixture token]
    D --> E[Publish Pact without real credential]
    F[Provider commit] --> G[Start Spring Resource Server]
    G --> H[Configure test issuer or test signing key]
    E --> I[Pact Broker]
    I --> J[Provider verification with valid test identity]
    H --> J
    J --> K[Publish verification result]
    K --> L[can-i-deploy for target environment]
```

Trong CI:

1. Consumer Pact test dùng token fixture hoặc token sample không bí mật; kiểm tra header và response contract.
2. Token lifecycle tests dùng clock giả lập, test issuer và credential test riêng.
3. Provider verification dùng token hợp lệ trong test environment, có issuer/audience/scope được kiểm soát.
4. Publish Pact/verification result theo application version bất biến.
5. Kiểm tra compatibility trước deploy bằng dữ liệu Pact Broker.
6. Redact Authorization header và không đưa secret vào Pact artifact hoặc log.

Nếu pipeline cần private key để ký JWT test, key đó chỉ dành cho môi trường test, được cấp từ secret store và chỉ được resource server test tin cậy. Không copy private key production vào CI. Sau khi test kết thúc, token/cache/fixture nên được hủy hoặc làm sạch theo lifecycle của runner.

## 16. Bài thực hành với Product API

Trên `checkout-consumer` và `product-provider`, thực hiện:

1. Tách `AccessTokenProvider` khỏi `ProductClient`; production implementation dùng cơ chế OAuth2 Client của Spring.
2. Viết Pact consumer test gọi client thật qua mock server, dùng token fixture `contract-test-access-token`.
3. Cấu hình matcher cho Authorization header theo Bearer scheme thay vì exact-match token value.
4. Xác nhận Pact file không chứa access token, refresh token hay secret thật.
5. Viết test token cache với `Clock.fixed`: token còn hạn được dùng lại, token gần hết hạn được làm mới.
6. Viết test cho token endpoint bằng test issuer/mock server; kiểm tra `expires_in`, token type và lỗi cấp token.
7. Cấu hình provider verification với test JWT/test issuer mà Spring Resource Server thực sự chấp nhận.
8. Tạo provider state cho sản phẩm tồn tại và principal có `products:read`; verify response 200.
9. Tạo test riêng cho thiếu token (401) và thiếu scope (403).
10. Chạy test song song hoặc đổi thứ tự để xác nhận token cache và provider state không rò rỉ giữa các test.
11. Kiểm tra log/artifact của CI không ghi Authorization value.

### Bảng ghi nhận kết quả

| Kiểm tra | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|
| Consumer gửi Bearer header | Pact interaction match | Ghi PASS/FAIL |
| Token value thay đổi giữa hai lần cấp | Pact content vẫn bảo vệ cùng quy tắc header | Ghi PASS/FAIL |
| Token còn hạn | Dùng cache hợp lệ | Ghi PASS/FAIL |
| Token hết hạn/gần hết hạn | Refresh theo policy, không sleep | Ghi PASS/FAIL |
| Provider nhận token test hợp lệ | 200 theo provider state | Ghi PASS/FAIL |
| Thiếu token | 401 | Ghi PASS/FAIL |
| Thiếu scope | 403 | Ghi PASS/FAIL |
| Test chạy song song | Không dùng nhầm token hoặc fixture | Ghi PASS/FAIL |
| Pact/log/artifact | Không chứa credential thật | Ghi PASS/FAIL |

Không đánh dấu PASS chỉ vì consumer Pact test chạy được với mock server. Provider verification và security tests cần chạy với cấu hình xác thực được kiểm soát để chứng minh các lớp tương ứng.

## 17. Tự đánh giá

Bạn nắm được chủ đề khi có thể giải thích:

- Vì sao access token ngắn hạn là dữ liệu runtime, không phải giá trị bất biến cần ghi vào Pact.
- Contract cần bảo vệ Bearer header và hành vi API nào, còn token acquisition/expiry/refresh thuộc lớp kiểm thử nào.
- Vì sao consumer Pact test có thể dùng token fixture nhưng provider verification với Resource Server thật cần credential test hợp lệ.
- Cách dùng clock giả lập để kiểm tra expiry mà không cần chờ hoặc sleep.
- Vì sao 401 và 403 cần được xử lý khác nhau.
- Cách cô lập token cache, provider state, issuer và scope giữa các test.
- Cách ngăn token thật rò rỉ qua Pact Broker, log và CI artifacts.

**Điểm cốt lõi:** giữ nguyên cam kết giao tiếp bằng cách kiểm tra Bearer header và hành vi API ổn định; tạo token ngắn hạn như fixture runtime có thể thay thế; kiểm tra cấp phát, expiry, refresh và quyền truy cập ở các lớp riêng. Khi token không bị đóng đinh vào Pact và dữ liệu test được cô lập, contract tests có thể lặp lại ổn định mà vẫn bảo vệ đúng ranh giới bảo mật của các ứng dụng Java/Spring.
