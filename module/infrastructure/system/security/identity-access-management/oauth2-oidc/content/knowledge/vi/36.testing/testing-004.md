# Token đúng chữ ký nhưng sai audience hoặc sai loại

Một JSON Web Token (JWT) có chữ ký hợp lệ chỉ chứng minh rằng token được ký bằng khóa tương ứng và nội dung chưa bị thay đổi kể từ lúc ký. Điều đó **không chứng minh token được phép dùng cho API hiện tại**. Resource server vẫn phải kiểm tra issuer, audience, loại token, thời hạn, scope và các ràng buộc theo profile trước khi xử lý request.

Hai lỗi kiểm thử quan trọng là:

- **Sai audience:** token được phát hành cho một API/client khác nhưng được gửi đến resource server hiện tại. Chữ ký vẫn hợp lệ, nhưng token không dành cho resource này.
- **Sai loại token:** token hợp lệ về chữ ký nhưng được dùng sai mục đích, chẳng hạn ID token được gửi đến API như access token, hoặc access token bị dùng ở nơi cần ID token.

Nếu hệ thống chỉ kiểm tra chữ ký rồi chấp nhận token, attacker có thể tận dụng token hợp lệ ở một ngữ cảnh khác để truy cập API, gây token substitution hoặc confused-deputy behavior. Bài kiểm thử phải cố ý tạo token có chữ ký đúng nhưng audience hoặc token profile sai, sau đó chứng minh resource server từ chối.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào kiểm thử resource server và OIDC client: phân biệt token authenticity với token applicability, xác minh audience và loại token theo hợp đồng, đồng thời xây dựng test case âm tính có kiểm soát. Nội dung áp dụng chung cho OAuth 2.0/OIDC, không phụ thuộc Java, Spring hoặc Spring Security.

## Chữ ký hợp lệ không đồng nghĩa token hợp lệ cho mọi nơi

JWT có thể được ký bằng JWS. Resource server xác minh chữ ký bằng public key tin cậy tương ứng với issuer. Nếu chữ ký hợp lệ, server biết payload không bị sửa sau khi ký và được ký bởi bên nắm private key tương ứng. Tuy nhiên, token còn phải phù hợp với ngữ cảnh sử dụng.

Ví dụ một authorization server phát hành ba token:

| Token | Issuer | Audience | Mục đích |
| --- | --- | --- | --- |
| Access token A | https://id.example.com/ | https://api.orders.example.com | Gọi Orders API |
| Access token B | https://id.example.com/ | https://api.billing.example.com | Gọi Billing API |
| ID token | https://id.example.com/ | web-portal | Client xác minh kết quả xác thực người dùng |

Cả ba token có thể được ký bằng cùng một khóa của issuer. Chữ ký của chúng đều hợp lệ. Nhưng Orders API chỉ nên chấp nhận access token được phát hành cho Orders API theo profile mà nó hỗ trợ. Nó phải từ chối token dành cho Billing API và ID token dành cho web-portal.

~~~mermaid
flowchart TD
    T[Token nhận được] --> S{Chữ ký hợp lệ theo issuer tin cậy?}
    S -- Không --> X[Từ chối]
    S -- Có --> I{Issuer đúng?}
    I -- Không --> X
    I -- Có --> A{Audience dành cho API hiện tại?}
    A -- Không --> X
    A -- Có --> K{Đúng loại token/profile?}
    K -- Không --> X
    K -- Có --> E{Còn hạn và claim hợp lệ?}
    E -- Không --> X
    E -- Có --> P{Scope và policy cho phép?}
    P -- Không --> F[401 hoặc 403 theo lỗi]
    P -- Có --> OK[Chấp nhận request]
~~~

Các bước trên là mô hình kiểm tra khái quát. Thứ tự và chi tiết phải tuân theo token profile đang dùng. Điều quan trọng là không dừng lại sau khi xác minh chữ ký.

## Audience là gì?

Claim `aud` xác định đối tượng nhận token. Với access token, audience thường là resource server hoặc resource identifier mà token được cấp để truy cập. Resource server phải kiểm tra token có audience phù hợp với chính API đó.

Ví dụ:

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "scope": "orders.read",
  "exp": 1796385180
}
~~~

Token này được thiết kế cho Orders API. Billing API không được chấp nhận chỉ vì token cùng issuer và chữ ký đúng. Nếu Billing API chấp nhận token chỉ dựa trên issuer/chữ ký, token của Orders có thể bị dùng xuyên resource.

### Một audience hay nhiều audience?

Theo JWT, `aud` có thể là một string hoặc một array các string. Việc chấp nhận nhiều audience phụ thuộc profile và policy của resource server. Không nên tự động chấp nhận mọi token có audience chứa một giá trị gần giống hoặc có prefix chung.

Ví dụ:

~~~json
"aud": "https://api.orders.example.com"
~~~

và:

~~~json
"aud": [
  "https://api.orders.example.com",
  "https://api.billing.example.com"
]
~~~

Resource server phải có policy rõ ràng về việc có chấp nhận multi-audience token hay không. Nếu hệ thống yêu cầu token chỉ dành cho một API, test phải từ chối array có thêm audience không được phép. Nếu profile cho phép nhiều resource recipients, test phải xác minh chính xác tập audience được chấp nhận và ngăn việc mở rộng ngoài policy.

Không dùng kiểm tra chuỗi con như `aud contains "orders"` hoặc so sánh prefix hostname. Audience phải được so khớp theo identifier chính xác đã cấu hình.

### Audience không phải client ID trong mọi loại token

Với OIDC ID token, `aud` thường chứa client ID của relying party. Với OAuth access token, `aud` hướng đến resource server. Cùng một claim tên `aud` nhưng ý nghĩa phụ thuộc loại token/profile.

Vì vậy, không lấy client ID của web app để kiểm tra access token cho API nếu API có resource identifier riêng. Ngược lại, OIDC client phải kiểm tra ID token có audience chứa đúng client ID của nó.

## Phân biệt access token và ID token

Access token và ID token có thể đều là JWT, cùng issuer và cùng key set, nhưng phục vụ hai đối tượng và mục đích khác nhau.

| Đặc điểm | Access token | ID token |
| --- | --- | --- |
| Giao thức/mục đích | OAuth 2.0 authorization credential | OIDC authentication assertion |
| Bên nhận chính | Resource server/API | OIDC client/relying party |
| Audience | Resource server hoặc resource identifier | Client ID của OIDC client |
| Dùng để | Truy cập API trong phạm vi được cấp | Xác minh kết quả xác thực và thông tin subject |
| Scope/permission | Có thể chứa scope/permission dành cho API | Không thay thế quyền truy cập API |
| Xác minh chính | Resource server theo access-token profile | OIDC client theo OIDC Core |
| Nơi gửi | Authorization header hoặc cơ chế được API hỗ trợ | Token response đến OIDC client; không gửi như bearer token để gọi API |

Một lỗi phổ biến là client nhận ID token sau đăng nhập rồi gửi nó đến API vì “đó cũng là JWT có chữ ký hợp lệ”. API phải từ chối vì ID token không được phát hành cho API. Tương tự, một OIDC client không được coi access token là ID token chỉ vì access token có claim `sub`.

### Ví dụ ID token bị gửi nhầm đến API

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "web-portal",
  "nonce": "n-abc123",
  "exp": 1796385180
}
~~~

Chữ ký token có thể hoàn toàn hợp lệ. Nhưng Orders API mong đợi audience `https://api.orders.example.com`, không phải `web-portal`, và token profile là access token. API phải từ chối.

### Ví dụ access token bị dùng làm ID token

Một access token có thể chứa:

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "scope": "orders.read",
  "exp": 1796385180
}
~~~

OIDC client không được dùng token này thay ID token để tạo phiên đăng nhập. Audience là Orders API, không phải client ID `web-portal`; token cũng không đáp ứng yêu cầu claim và validation của ID token, chẳng hạn nonce khi được gửi trong authentication request.

## Token type và profile validation

Không phải mọi JWT đều có cùng semantics. Resource server cần biết token profile mà authorization server phát hành và kiểm tra theo profile đó.

Với JWT access token theo RFC 9068, access token sử dụng typ header `at+jwt` và có các claim được profile quy định. Resource server cần áp dụng đúng validation rules của profile, bao gồm issuer, audience, signature, thời gian và các claim liên quan.

Ví dụ JOSE header minh họa:

~~~json
{
  "alg": "RS256",
  "kid": "key-2026-01",
  "typ": "at+jwt"
}
~~~

Không được giả định mọi provider đều phát hành JWT access token theo RFC 9068. Có provider dùng opaque access token; có profile cũ hoặc riêng dùng typ khác. Vì vậy:

- Xác định token profile từ hợp đồng issuer/resource server và metadata/tài liệu provider đã tin cậy.
- Nếu triển khai RFC 9068, kiểm tra `typ` và các quy tắc profile tương ứng.
- Không chỉ dựa vào `typ` để xác định mọi semantics nếu provider không cam kết profile.
- Không chấp nhận ID token tại API chỉ vì header có `typ: JWT`.
- Không chấp nhận một JWT tùy ý làm access token chỉ vì chữ ký được xác minh bằng key của issuer.

`typ` là một tín hiệu về loại nội dung theo JOSE/profile, nhưng validation phải kết hợp audience, issuer, claim set và ngữ cảnh endpoint. Hợp đồng rõ ràng giữa issuer, client và resource server là điều kiện quan trọng.

## Vì sao cần test token substitution?

Token substitution xảy ra khi một token hợp lệ cho một ngữ cảnh bị dùng trong ngữ cảnh khác. Có thể là ID token bị gửi đến API, access token của API A bị gửi đến API B, hoặc token của một client/flow bị dùng thay token của client/flow khác.

Một số tình huống:

- Người dùng đăng nhập qua OIDC, browser nhận ID token rồi ứng dụng gửi nhầm token đó đến API.
- Access token của Orders API bị đánh cắp từ log/cache và replay đến Billing API.
- Token có chữ ký hợp lệ nhưng được phát hành bởi issuer khác trong môi trường staging.
- JWT có audience array bao gồm resource không được API hiện tại cho phép.
- Một API chấp nhận token chỉ vì `sub` và `iss` đúng, bỏ qua `aud`.
- Client dùng access token như bằng chứng đăng nhập mà không xác minh ID token.

Test âm tính phải giữ chữ ký hợp lệ trong các trường hợp sai audience/sai loại. Nếu test dùng token có chữ ký sai, nó chỉ chứng minh signature validation hoạt động, không chứng minh audience/type validation hoạt động.

## Thiết kế test fixture có chữ ký hợp lệ

Để kiểm thử đúng, test environment cần một issuer giả lập hoặc signing fixture có private key riêng. Resource server test được cấu hình tin public key tương ứng. Test tạo nhiều token khác nhau, tất cả đều ký hợp lệ bằng key được tin cậy, nhưng mỗi token có audience, type hoặc claim profile khác nhau.

Ví dụ fixture:

| Fixture | Signature | Issuer | Audience | Type/profile | Kết quả tại Orders API |
| --- | --- | --- | --- | --- | --- |
| orders-access-valid | Hợp lệ | Issuer test | Orders API | Access token profile | Chấp nhận nếu scope/policy hợp lệ |
| billing-access-valid | Hợp lệ | Issuer test | Billing API | Access token profile | Từ chối audience |
| id-token-valid | Hợp lệ | Issuer test | web-portal | OIDC ID token | Từ chối audience và token type |
| wrong-issuer-valid-signature | Hợp lệ với key của issuer B được trust riêng trong fixture | Issuer B | Orders API | Access token profile | Từ chối issuer |
| orders-access-wrong-type | Hợp lệ | Issuer test | Orders API | JWT profile không được API chấp nhận | Từ chối token type/profile |
| orders-access-expired | Hợp lệ | Issuer test | Orders API | Access token profile | Từ chối hết hạn |
| orders-access-no-scope | Hợp lệ | Issuer test | Orders API | Access token profile | Token validation pass; authorization từ chối |

Đối với test sai audience, chỉ thay claim `aud` rồi ký lại bằng test key. Như vậy chữ ký vẫn hợp lệ và test cô lập được validation audience. Đối với test sai loại, tạo token có claim/header phù hợp với loại khác hoặc profile không được API hỗ trợ nhưng vẫn ký bằng key tin cậy.

Không chỉnh sửa payload sau khi ký để tạo fixture sai audience; cách đó làm chữ ký không hợp lệ và test không còn kiểm tra đúng lỗi. Hãy tạo token mới rồi ký lại bằng khóa test.

### Không dùng production private key trong test

Private key dùng để tạo test token phải tách khỏi production. Có thể sinh key pair tạm trong test suite hoặc dùng fixture key chỉ dành cho môi trường kiểm thử. Public key test được cấu hình rõ vào verifier test.

Không tải key từ URL do token cung cấp. Không sử dụng JWKS production chỉ để tạo token test. Nếu test cần mô phỏng key rotation, tạo key set test riêng và điều khiển JWKS fixture.

## Ma trận kiểm thử audience

Các test sau tập trung vào việc token có chữ ký hợp lệ nhưng audience không phù hợp.

| ID | Token fixture | API đích | Điều kiện sai | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| AUD-01 | Access token audience Orders | Orders API | Không có | Chấp nhận nếu các kiểm tra khác pass |
| AUD-02 | Access token audience Billing | Orders API | Audience khác | Từ chối invalid_token |
| AUD-03 | Access token audience Orders | Billing API | Audience khác | Từ chối invalid_token |
| AUD-04 | ID token audience web-portal | Orders API | Client audience thay vì API | Từ chối invalid_token |
| AUD-05 | Access token có aud là array không được policy cho phép | Orders API | Audience thừa/không hợp lệ | Từ chối |
| AUD-06 | Access token không có aud | Orders API | Thiếu audience bắt buộc | Từ chối |
| AUD-07 | Access token audience là prefix gần đúng | Orders API | Identifier không khớp chính xác | Từ chối |
| AUD-08 | Access token audience là URL staging | Orders API production | Môi trường/resource khác | Từ chối |
| AUD-09 | Access token audience Orders, chữ ký hợp lệ, scope thiếu | Orders API | Authorization thiếu quyền | Token validation pass; request bị từ chối do scope/policy |
| AUD-10 | Access token audience Orders nhưng issuer không được API tin cậy | Orders API | Issuer mismatch | Từ chối issuer |

Các test AUD-02 đến AUD-08 cần dùng token có chữ ký hợp lệ để chứng minh API không chỉ kiểm tra chữ ký. AUD-09 giúp phân biệt authentication/token validation với authorization: audience đúng chưa có nghĩa scope đủ.

## Ma trận kiểm thử loại token

| ID | Token được gửi | Nơi nhận | Sai lệch | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| TYP-01 | JWT access token profile hợp lệ | Orders API | Không có | Tiếp tục kiểm tra scope/policy |
| TYP-02 | OIDC ID token hợp lệ | Orders API | Dùng sai loại | Từ chối |
| TYP-03 | Access token hợp lệ | OIDC client tại ID-token validation | Không phải ID token | Từ chối |
| TYP-04 | JWT có typ không đúng profile API yêu cầu | Orders API | Type/profile mismatch | Từ chối |
| TYP-05 | JWT header typ=JWT nhưng audience là client ID | Orders API | Không phải API token | Từ chối |
| TYP-06 | Opaque access token hợp lệ | API dùng introspection | Không có nếu provider hỗ trợ opaque profile | Chấp nhận khi introspection và policy pass |
| TYP-07 | ID token từ issuer khác nhưng chữ ký được test harness tin cậy | OIDC client | Issuer không đúng transaction | Từ chối |
| TYP-08 | Token có claim sub nhưng thiếu claim bắt buộc của profile | Resource/client tương ứng | Profile không đầy đủ | Từ chối |

Test phải xác định rõ token profile đang được triển khai. Không áp đặt `typ=at+jwt` cho provider không tuyên bố RFC 9068; thay vào đó kiểm tra hợp đồng thực tế và đảm bảo ID token không bị nhầm thành access token.

## Kiểm tra audience ở từng resource server

Mỗi API nên có expected audience riêng, không dùng một audience chung cho toàn bộ hệ thống nếu các API có ranh giới quyền độc lập.

Ví dụ cấu hình:

~~~text
Orders API:
  trusted_issuer = https://id.example.com/
  expected_audience = https://api.orders.example.com
  accepted_token_profile = jwt-access-token

Billing API:
  trusted_issuer = https://id.example.com/
  expected_audience = https://api.billing.example.com
  accepted_token_profile = jwt-access-token

Files API:
  trusted_issuer = https://id.example.com/
  expected_audience = https://api.files.example.com
  accepted_token_profile = opaque-or-jwt-access-token
~~~

Nếu một gateway nhận token cho nhiều API, gateway cần biết resource đích của từng route và kiểm tra audience phù hợp. Không nên xác minh một lần ở gateway rồi để backend tin mọi request nếu backend có thể bị gọi trực tiếp hoặc qua đường mạng khác.

Một token có audience đúng cho Orders API không được tự động chấp nhận tại route Billing chỉ vì cả hai route đi qua cùng gateway.

## Opaque access token và introspection

Không phải access token nào cũng là JWT. Opaque token thường là chuỗi không mang claim có thể giải mã tại client/resource server. Resource server dùng introspection endpoint hoặc cơ chế kiểm tra được authorization server công bố để biết token có active hay không và nhận thông tin như audience, scope, subject, client và expiration.

Với opaque token, test tương đương cần xác minh:

- Introspection response xác nhận token active.
- Audience/resource phù hợp API hiện tại theo hợp đồng provider.
- Token type/usage phù hợp resource server.
- Scope đủ cho hành động.
- Issuer và authorization server là nguồn tin cậy.
- Token inactive, sai resource hoặc thiếu quyền bị từ chối.

Không áp dụng quy tắc đọc `typ` từ JWT header cho opaque token. Phải kiểm tra theo introspection contract và token profile.

## Phân biệt 401 và 403 trong kết quả test

Khi test token sai audience hoặc sai loại, resource server thường coi credential không hợp lệ cho API và trả 401 Unauthorized với `WWW-Authenticate` phù hợp, thường có `error="invalid_token"` theo bearer token usage. Khi token hợp lệ nhưng scope/quyền không đủ, API thường trả 403 Forbidden với `insufficient_scope` hoặc lỗi authorization tương ứng.

| Trường hợp | Lớp thất bại | Kết quả HTTP thường gặp |
| --- | --- | --- |
| Chữ ký sai | Token authentication | 401 |
| Issuer sai | Token authentication | 401 |
| Audience sai | Token authentication | 401 |
| Token là ID token gửi đến API | Token/profile validation | 401 |
| Token hết hạn | Token authentication | 401 |
| Token hợp lệ, scope thiếu | Authorization | 403 |
| Token hợp lệ, subject không có quyền trên object | Business authorization | 403 hoặc 404 theo policy chống enumeration |

Mã lỗi cụ thể phụ thuộc API contract, nhưng test cần phân biệt invalid credential với insufficient permission. Không trả chi tiết nội bộ như expected audience, signing key hoặc claim nhạy cảm trong response công khai.

## Pseudocode kiểm tra access token

Pseudocode sau minh họa validation theo profile. Đây không phải API của thư viện cụ thể:

~~~text
function authorize_api_request(raw_token, api_policy):
    token = parse_token_strictly(raw_token)

    require(token.signature_valid(
        trusted_keys_for(api_policy.issuer)
    ))

    require(token.issuer == api_policy.issuer)

    require(token.audience_matches_exactly(
        api_policy.expected_audience
    ))

    require(token.matches_access_token_profile(
        api_policy.accepted_token_profile
    ))

    require(not token.expired())
    require(token.not_before_is_valid())

    require(token.has_required_scope_for_request())

    require(subject_and_tenant_policy_allows(token, request))

    return ACCEPT
~~~

Một số profile yêu cầu thêm kiểm tra `iat`, `jti`, `client_id`, `cnf`, `azp` hoặc claim khác. Chỉ kiểm tra claim theo profile đã chọn và policy của hệ thống; không bỏ qua claim bắt buộc, cũng không tự suy diễn claim tùy chỉnh.

Với OIDC ID token, dùng validator riêng theo OIDC Core. Validator phải kiểm tra issuer, audience client, chữ ký, thời hạn, nonce khi áp dụng và các quy tắc ID token khác. Không dùng cùng một hàm generic “JWT valid” làm cổng chấp nhận cho cả API access token lẫn OIDC login.

## Ví dụ test âm tính: chữ ký đúng, audience sai

Pseudocode test:

~~~text
test "valid signature but wrong audience is rejected":
    token = sign_with_trusted_test_key({
        iss: "https://id.example.com/",
        sub: "user-42",
        aud: "https://api.billing.example.com",
        scope: "payment.read",
        exp: future_time()
    })

    response = call_orders_api(
        authorization = "Bearer " + token
    )

    assert response.status == 401
    assert response.error == "invalid_token"
    assert request_was_not_processed()
~~~

Test fixture ký token bằng private key test tương ứng với public key mà Orders API tin cậy. Vì vậy, nếu test bị từ chối, nguyên nhân không phải chữ ký sai. Assertion cần chứng minh request bị chặn trước khi business handler thực thi.

## Ví dụ test âm tính: ID token gửi đến API

~~~text
test "OIDC ID token is not accepted as API access token":
    id_token = sign_with_trusted_test_key({
        iss: "https://id.example.com/",
        sub: "user-42",
        aud: "web-portal",
        nonce: "login-transaction-nonce",
        exp: future_time()
    })

    response = call_orders_api(
        authorization = "Bearer " + id_token
    )

    assert response.status == 401
    assert response.error == "invalid_token"
    assert orders_database_was_not_changed()
~~~

Trong test này, ID token có chữ ký hợp lệ và issuer tin cậy nhưng audience là OIDC client. Orders API không được diễn giải `sub` hoặc nonce thành quyền gọi API.

## Ví dụ test access token dùng sai ở OIDC client

~~~text
test "access token cannot replace ID token":
    access_token = sign_with_trusted_test_key({
        iss: "https://id.example.com/",
        sub: "user-42",
        aud: "https://api.orders.example.com",
        scope: "orders.read",
        exp: future_time()
    })

    result = oidc_client.validate_id_token(access_token)

    assert result == REJECTED
    assert no_login_session_created()
~~~

OIDC client phải dùng ID token nhận từ OIDC token response và xác minh theo client ID/nonce/issuer. Access token không thay thế assertion xác thực dù có claim `sub`.

## Test không được vô tình kiểm tra sai điều kiện

Một test “audience sai” sẽ không có giá trị nếu token cũng sai chữ ký hoặc sai issuer, vì resource server có thể từ chối ở bước trước mà chưa bao giờ kiểm tra audience.

Để cô lập từng kiểm soát:

- Với test audience, giữ chữ ký, issuer, thời gian và token profile hợp lệ; chỉ thay audience.
- Với test token type, giữ chữ ký và issuer hợp lệ; tạo token profile sai nhưng các yếu tố khác hợp lý.
- Với test issuer, giữ chữ ký hợp lệ từ key được test harness tin cậy cho issuer tương ứng, nhưng issuer claim khác issuer được API cấu hình.
- Với test scope, giữ signature, issuer, audience, type và thời hạn hợp lệ; chỉ bỏ scope cần thiết.
- Với test expiration, giữ các claim khác hợp lệ và chỉ đặt `exp` trong quá khứ.
- Với test key rotation, dùng key hợp lệ trong JWKS của issuer và kiểm tra cache/refresh đúng issuer.

Mỗi test nên có assertion cho kết quả HTTP, error category, business side effect và audit event. Chỉ kiểm tra status code đôi khi chưa đủ nếu middleware đã cho request đi vào business handler rồi mới trả lỗi.

## Bộ test tích hợp theo đường đi request

Test ở cấp unit validator có thể xác minh từng claim, nhưng cần test tích hợp để chắc chắn mọi route thực sự dùng validator đúng.

Một kế hoạch tham khảo:

1. Cấu hình issuer test và JWKS test.
2. Cấu hình Orders API với expected audience Orders.
3. Cấu hình Billing API với expected audience Billing.
4. Phát hành fixture token có chữ ký hợp lệ cho từng audience và loại.
5. Gửi token qua middleware/gateway/router giống đường đi production.
6. Xác minh token sai audience/type bị từ chối trước business handler.
7. Gửi token đúng audience nhưng thiếu scope để xác minh 403/authorization failure.
8. Gửi token hợp lệ và scope đủ để xác minh request thành công.
9. Kiểm tra log không chứa raw token và có correlation ID.
10. Chạy lại khi JWKS key rotation và cache refresh.

~~~mermaid
flowchart TD
    A[Test runner] --> B[Signing fixture bằng test key]
    B --> C[Resource server với trusted JWKS]
    C --> D{Signature / issuer}
    D -- Fail --> X[401 invalid_token]
    D -- Pass --> E{Audience và token profile}
    E -- Fail --> X
    E -- Pass --> F{Expiry và claim bắt buộc}
    F -- Fail --> X
    F -- Pass --> G{Scope / object policy}
    G -- Fail --> Y[403 authorization denied]
    G -- Pass --> H[Business handler]
    H --> I[Assert side effect và audit]
~~~

## Test contract cho nhiều resource server

Nếu một authorization server phát hành token cho nhiều API, cần contract test giữa issuer và từng resource server. Contract phải mô tả:

- Issuer identifier và quy tắc xác minh.
- Token format: JWT hay opaque.
- JWT access-token profile nếu áp dụng.
- Audience/resource identifier chính xác.
- Scope names và semantics.
- Thời hạn, clock skew và claim bắt buộc.
- Cách xử lý key rotation và unknown kid.
- Sender constraint như mTLS/DPoP nếu có.
- Error response khi token sai audience, type, issuer hoặc scope.
- Cơ chế revocation/introspection nếu cần.

Không dùng một test token “universal” cho mọi API nếu production policy yêu cầu audience riêng. Mỗi API nên có fixture dành riêng cho audience của nó, cùng fixture âm tính được ký hợp lệ cho các audience khác.

## Các lỗi thường gặp khi viết test

- **Dùng token chữ ký sai để test audience.** Ký lại fixture bằng test key để chữ ký vẫn hợp lệ.
- **Chỉ kiểm tra issuer và signature.** Thêm expected audience cho từng resource server.
- **Chấp nhận ID token tại API.** Dùng access-token validator/profile riêng cho API.
- **Dùng access token làm ID token.** OIDC client cần ID-token validator theo OIDC Core.
- **Kiểm tra audience bằng substring.** So khớp identifier chính xác theo policy.
- **Bỏ qua audience array.** Định nghĩa rõ có chấp nhận multi-audience hay không và test trường hợp thừa.
- **Dùng chung validator cho mọi loại JWT.** Phân biệt token profile và mục đích sử dụng.
- **Ép typ=at+jwt cho provider không hỗ trợ RFC 9068.** Kiểm tra theo profile đã thống nhất; không suy diễn từ một header đơn lẻ.
- **Chỉ test validator unit.** Bổ sung integration test qua gateway, middleware và route thực.
- **Không assert side effect.** Đảm bảo business handler/database không xử lý request bị từ chối.
- **Nhầm 401 với 403.** Credential sai audience/type thường là 401; token hợp lệ nhưng thiếu quyền thường là 403.
- **Log token để debug.** Dùng fixture ID, correlation ID và claim đã redacted.

## Bảng kiểm kiểm thử

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Fixture | Token sai audience/type có chữ ký hợp lệ từ test key được tin cậy không? |
| Signature | Test có giữ chữ ký hợp lệ để cô lập audience/type không? |
| Issuer | API có kiểm tra issuer chính xác và key set đúng issuer không? |
| Audience | Mỗi resource server có expected audience riêng và so khớp chính xác không? |
| Multi-audience | Policy có định nghĩa rõ việc chấp nhận array audience không? |
| Token type | API có chỉ chấp nhận access-token profile được cấu hình không? |
| ID token | API có từ chối ID token; OIDC client có validator riêng không? |
| Expiration | exp, nbf và clock skew được test không? |
| Scope | Test phân biệt token invalid với token hợp lệ nhưng thiếu scope không? |
| Side effect | Request bị từ chối có bị chặn trước business handler/database không? |
| Integration | Test đi qua gateway, middleware và route thực không? |
| Opaque token | Introspection response có được kiểm tra active, audience/resource và scope không? |
| Key rotation | JWKS refresh và unknown kid có được cô lập theo issuer không? |
| Logging | Không có raw token, authorization header hoặc secret trong log không? |
| Contract | Issuer và resource server có thống nhất token profile, audience và error semantics không? |

Một token đúng chữ ký vẫn có thể sai audience hoặc sai loại. Resource server phải kiểm tra token được phát hành cho chính API đó và đúng access-token profile; OIDC client phải xác minh ID token theo client ID và OIDC Core. Test có giá trị phải dùng token sai ngữ cảnh nhưng chữ ký vẫn hợp lệ, đồng thời xác nhận request bị chặn trước business side effect. Như vậy, bộ kiểm thử mới chứng minh hệ thống phân biệt được **token authenticity** với **token applicability** thay vì chỉ chứng minh chữ ký số hoạt động.
