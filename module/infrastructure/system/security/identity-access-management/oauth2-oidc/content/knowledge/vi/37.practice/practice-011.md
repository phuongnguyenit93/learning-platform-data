# Mô phỏng token sai issuer, audience hoặc nonce trong môi trường cô lập

Một client OAuth 2.0/OpenID Connect (OIDC) không được chấp nhận token chỉ vì token có cấu trúc JWT hợp lệ hoặc chữ ký có vẻ đúng. Client và resource server phải xác minh token theo đúng issuer, audience, thời hạn và mục đích sử dụng. Với OIDC, client còn phải kiểm tra `nonce` trong ID Token nếu đã gửi nonce trong authentication request. Sai một trong các ràng buộc này có thể khiến ứng dụng nhận nhầm danh tính, chấp nhận token dành cho ứng dụng/API khác hoặc ghép ID Token vào nhầm lần đăng nhập.

Bài thực hành này mô phỏng ba tình huống chính: token sai `iss`, token sai `aud` và ID Token sai `nonce`. Tất cả thao tác diễn ra trong môi trường kiểm thử cô lập với issuer giả lập, khóa ký dùng riêng cho test, client test và API test. Không dùng token, khóa, tài khoản hoặc endpoint production. Mục tiêu là quan sát validator từ chối đúng nguyên nhân và chứng minh request bị từ chối không tạo session hay truy cập dữ liệu.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, bài tập củng cố cách phân biệt xác minh ID Token của OIDC với xác minh access token của OAuth resource server. Phạm vi áp dụng chung cho web, mobile và dịch vụ; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người học có thể:

1. Dựng hai issuer giả lập có metadata và JWKS riêng.
2. Tạo một authentication transaction có `state`, `nonce` và PKCE verifier riêng.
3. Phân biệt `iss` và `aud` được kiểm tra ở ID Token với audience của access token.
4. Mô phỏng token được ký hợp lệ nhưng có issuer không đúng transaction.
5. Mô phỏng ID Token dành cho client khác.
6. Mô phỏng ID Token có nonce khác hoặc thiếu nonce đã gửi.
7. Xác minh chữ ký bằng khóa của issuer đã được cấu hình tin cậy trước khi tin claims.
8. Xác nhận token không hợp lệ bị từ chối và không tạo session, không gọi API.
9. Ghi nhận bằng chứng kiểm thử mà không để lộ token hoặc private key.

Kết quả mong đợi là một ma trận test có cả trường hợp hợp lệ và trường hợp âm tính. Mỗi test phải chỉ ra token fixture, issuer dự kiến, client/resource dự kiến, transaction tương ứng, kết quả validator và side effect quan sát được.

## 2. Phân biệt ba claim cần mô phỏng

`iss`, `aud` và `nonce` có vai trò khác nhau:

| Claim | Ý nghĩa | Kiểm tra ở đâu? | Giá trị kỳ vọng |
| --- | --- | --- | --- |
| `iss` | Issuer đã phát hành token. | ID Token tại OIDC client; access token tại resource server theo token profile. | Phải khớp chính xác issuer tin cậy đã gắn với transaction hoặc API configuration. |
| `aud` | Audience, tức bên nhận token. | ID Token tại OIDC client; access token tại resource server. | ID Token phải dành cho `client_id`; access token phải dành cho API/resource server. |
| `nonce` | Giá trị liên kết ID Token với authentication request. | OIDC client khi xác minh ID Token. | Phải khớp nonce đã lưu trong đúng transaction nếu request đã gửi nonce. |

Không dùng chung một giá trị audience cho mọi loại token. Trong OIDC, ID Token được phát hành cho client để client xác minh kết quả xác thực. Access token được phát hành để resource server kiểm tra quyền truy cập API. Một ID Token có `aud` đúng client không vì thế mà được phép gọi API; access token có `aud` đúng API cũng không thể thay thế ID Token để tạo phiên đăng nhập OIDC.

`nonce` là ràng buộc của OIDC authentication request và ID Token. Không áp dụng kiểm tra nonce của ID Token cho bearer access token thông thường. Với Authorization Code Flow, nếu client gửi nonce thì client phải kiểm tra nonce trong ID Token trả về.

## 3. Thiết kế môi trường cô lập

Tạo một lab không kết nối tới IdP hoặc API production. Có thể dùng các tên miền test dành riêng hoặc host nội bộ chỉ phân giải trong mạng lab:

| Thành phần | Định danh mẫu | Vai trò |
| --- | --- | --- |
| Issuer A | `https://op-a.test` | OP dự kiến của transaction hợp lệ. |
| Issuer B | `https://op-b.test` | OP thứ hai để mô phỏng issuer ngoài transaction. |
| OIDC client | `oidc-client-test` | Client thực hiện Authorization Code Flow. |
| Redirect URI | `https://client.test/oidc/callback` | Callback đã đăng ký cho client test. |
| Resource server A | `https://api-a.test` | API nhận access token có audience tương ứng. |
| Resource server B | `https://api-b.test` | API khác để mô phỏng sai audience. |

Môi trường nên có:

- Hai issuer giả lập với issuer identifier khác nhau và JWKS riêng.
- Khóa ký test-only, tạo mới cho lab và không tái sử dụng ở môi trường khác.
- Một OIDC client test có cấu hình issuer A cố định.
- Một resource server test có cấu hình issuer và audience riêng.
- Đồng hồ có thể kiểm soát hoặc fixture có `iat`/`exp` xác định để test lặp lại.
- Log đã redaction, chỉ lưu test ID, correlation ID và loại lỗi.
- Cơ chế reset dữ liệu/session sau mỗi lượt chạy.

Không trỏ discovery URL, JWKS URI hoặc token endpoint của lab tới hệ thống production. Không nhập access token, refresh token, ID Token, client secret hoặc private key thật vào fixture.

### Sơ đồ môi trường

```mermaid
flowchart LR
    C[OIDC Client Test] -->|Authorization request| A[Issuer A / OP giả lập]
    C -->|Chỉ dùng khi test issuer B| B[Issuer B / OP giả lập]
    A -->|JWKS A| C
    B -->|JWKS B| C
    C -->|Access token| R[Resource Server Test]
    R --> D[(Dữ liệu test)]
```

Client test được cấu hình issuer A làm issuer dự kiến. Issuer B chỉ được dùng để tạo negative fixture. Không để client tự động tin issuer mới chỉ vì callback hoặc token nêu tên issuer đó.

## 4. Chuẩn bị cấu hình tin cậy

Trước khi tạo token, ghi rõ cấu hình kỳ vọng. Đây là cấu hình do test harness hoặc quản trị lab cung cấp, không lấy từ token chưa xác minh:

```yaml
oidc_client:
  client_id: oidc-client-test
  expected_issuer: https://op-a.test
  redirect_uri: https://client.test/oidc/callback
  allowed_id_token_algorithms:
    - RS256
  require_nonce_when_sent: true

resource_server:
  expected_issuer: https://op-a.test
  expected_audience: https://api-a.test
  allowed_access_token_algorithms:
    - RS256
```

Đây là cấu hình minh họa. Thuật toán và token profile thực tế phải theo metadata, đăng ký client và chính sách triển khai. Không sao chép cấu hình thuật toán mẫu sang production mà không đánh giá tương thích và key management.

Các nguyên tắc:

- `expected_issuer` được cấu hình từ nguồn tin cậy và gắn với client/API.
- JWKS được lấy từ metadata đã xác minh của issuer dự kiến.
- `kid` chỉ được dùng để chọn khóa ứng viên trong JWKS tin cậy đó.
- Thuật toán được giới hạn bằng allowlist; không chấp nhận `alg: none` hoặc thuật toán ngoài policy.
- Không lấy `jku`, `x5u` hoặc discovery URL tùy ý từ JWT chưa xác minh.
- Không thay issuer dự kiến sau khi transaction đã bắt đầu.

## 5. Tạo authentication transaction

Khi client bắt đầu OIDC Authorization Code Flow, tạo các giá trị riêng cho lần đăng nhập:

- `state`: liên kết callback với transaction của client và giảm login CSRF.
- `nonce`: liên kết ID Token với authentication request.
- `code_verifier`: bí mật PKCE do client giữ.
- `code_challenge`: giá trị dẫn xuất từ verifier, ưu tiên `S256`.
- `issuer`: issuer A đã chọn và được lưu trong transaction.
- `client_id` và `redirect_uri`: cấu hình client đã đăng ký.

Ví dụ transaction test:

```yaml
transaction_id: tx-test-001
issuer: https://op-a.test
client_id: oidc-client-test
redirect_uri: https://client.test/oidc/callback
state: state-test-7f4a
nonce: nonce-test-91bc
code_verifier: <test-only-secret-kept-by-client>
status: pending
expires_in_seconds: 300
```

Các giá trị trong ví dụ chỉ phục vụ lab. Trong triển khai thật, `state`, `nonce` và verifier phải được tạo bằng nguồn ngẫu nhiên mật mã; không dùng chuỗi tĩnh hoặc giá trị dễ đoán. Không ghi verifier hoặc token vào log.

Client gửi authorization request tới issuer A với `response_type=code`, `client_id`, `redirect_uri`, `state`, `nonce`, `code_challenge` và `code_challenge_method=S256`. Khi callback trở về, client chỉ xử lý nếu tìm được đúng transaction đang chờ.

## 6. Chuẩn bị token fixture hợp lệ

Tạo một ID Token test được issuer A ký bằng private key test của A. Claims tối thiểu minh họa:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-001",
  "aud": "oidc-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-test-91bc"
}
```

Header minh họa:

```json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "op-a-test-key-01"
}
```

Fixture hợp lệ cần đáp ứng:

- Chữ ký xác minh được bằng public key trong JWKS của issuer A.
- `iss` bằng chính xác `https://op-a.test`.
- `aud` chứa `oidc-client-test`.
- `exp` còn hiệu lực, `iat` hợp lý và các điều kiện thời gian khác được đáp ứng.
- `nonce` bằng nonce của transaction `tx-test-001`.
- Token được phát hành cho đúng client và đúng OIDC flow.

Tạo thêm access token test riêng cho API A. Access token có audience của resource server, ví dụ `https://api-a.test`; không dùng ID Token mẫu ở trên làm access token.

## 7. Xây dựng quy trình xác minh ID Token

Validator phải sử dụng cấu hình của transaction/client và metadata của issuer đã tin cậy. Một trình tự khái quát:

```text
validate_id_token(id_token, transaction, trusted_issuer_config):
    header = parse_untrusted_header(id_token)
    reject_if_algorithm_not_allowed(header.alg)

    jwks = load_jwks_for(trusted_issuer_config.expected_issuer)
    key = select_candidate_key(jwks, header.kid, header.alg)
    verify_signature(id_token, key)

    claims = parse_verified_claims(id_token)
    require_exact(claims.iss, transaction.issuer)
    require_audience(claims.aud, transaction.client_id)
    validate_azp_when_required(claims, transaction.client_id)
    validate_time_claims(claims.iat, claims.exp, claims.nbf)

    if transaction.nonce_was_sent:
        require_exact(claims.nonce, transaction.nonce)

    return authenticated_identity(claims.iss, claims.sub)
```

Đây là pseudocode mô tả logic, không phải thư viện xác minh JWT hoàn chỉnh. Phải dùng thư viện OIDC/JWT được duy trì và cấu hình theo OIDC Core. Không tự viết thuật toán xác minh chữ ký.

Header JWT chưa xác minh chỉ được dùng để chọn khóa ứng viên trong JWKS đã tin cậy và áp dụng allowlist. Không tin claim `iss`, `aud`, `sub` hoặc `nonce` cho đến khi chữ ký đã được xác minh. Sau khi chữ ký hợp lệ, vẫn phải kiểm tra từng claim theo transaction.

## 8. Test 1 — Token có chữ ký hợp lệ nhưng sai issuer

Mục tiêu là chứng minh chữ ký hợp lệ không đủ để chấp nhận token nếu issuer không khớp transaction.

### Cách tạo fixture

Tạo một ID Token được ký bằng private key test của issuer A, nhưng đặt claim `iss` thành `https://op-b.test`. Việc ký bằng khóa A giúp cô lập kiểm tra claim issuer: chữ ký có thể xác minh theo JWKS A, nhưng `iss` không khớp issuer A của transaction.

```json
{
  "iss": "https://op-b.test",
  "sub": "user-test-001",
  "aud": "oidc-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-test-91bc"
}
```

### Các bước

1. Khởi tạo transaction với issuer A và nonce `nonce-test-91bc`.
2. Đưa ID Token fixture sai issuer vào validator của client.
3. Xác minh chữ ký bằng JWKS A thành công.
4. Kiểm tra `iss` sau khi chữ ký hợp lệ.
5. Xác nhận validator từ chối vì issuer claim khác issuer của transaction.
6. Xác nhận client không tạo authenticated session và không gọi API bằng token này.

### Kết quả mong đợi

<badge color="success">EXPECTED: REJECT</badge>

Lỗi nội bộ có thể phân loại là `issuer_mismatch`. Không trả chi tiết nhạy cảm cho người dùng cuối; có thể hiển thị thông báo đăng nhập thất bại chung và ghi audit event đã redacted.

### Test bổ sung: token do issuer B thực sự ký

Tạo một token có `iss=https://op-b.test` và chữ ký từ khóa B, rồi đưa vào transaction đang chờ của issuer A. Client phải dùng trust configuration của A; không tự tải JWKS B dựa trên claim chưa xác minh. Kết quả có thể là `unknown_kid` hoặc `signature_invalid` theo cách triển khai, và giao dịch vẫn phải bị từ chối. Nếu hệ thống hỗ trợ nhiều issuer, chỉ chấp nhận issuer B trong một transaction khác đã được khởi tạo và ràng buộc rõ với B.

## 9. Test 2 — ID Token có audience sai

Mục tiêu là chứng minh ID Token phải được phát hành cho đúng OIDC client. Một token hợp lệ dành cho ứng dụng khác không được sử dụng để tạo session cho `oidc-client-test`.

### Cách tạo fixture

Ký token bằng khóa A, giữ `iss` và `nonce` hợp lệ nhưng đặt `aud` thành client khác:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-002",
  "aud": "another-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-test-91bc"
}
```

### Các bước

1. Khởi tạo transaction cho `client_id=oidc-client-test`.
2. Đưa fixture đã ký bởi issuer A vào ID Token validator.
3. Xác minh chữ ký, issuer và thời hạn hợp lệ.
4. Kiểm tra audience.
5. Xác nhận `aud` không chứa client ID hiện tại và validator từ chối.
6. Xác nhận không tạo session, không gắn subject vào tài khoản đang đăng nhập.

### Kết quả mong đợi

<badge color="success">EXPECTED: REJECT</badge>

Lỗi nội bộ có thể phân loại là `audience_mismatch`. Không được chấp nhận token chỉ vì `sub` tồn tại hoặc chữ ký hợp lệ.

### Test audience nhiều giá trị và `azp`

OIDC cho phép `aud` là chuỗi hoặc mảng audience. Nếu có nhiều audience, client cần kiểm tra `azp` theo OIDC Core; nếu `azp` xuất hiện, giá trị phải là client ID hiện tại. Tạo fixture có `aud=["oidc-client-test", "another-client-test"]` nhưng `azp="another-client-test"`; client test phải từ chối do authorized party không khớp. Cũng kiểm tra trường hợp nhiều audience mà thiếu `azp` theo yêu cầu xác minh của OIDC Core.

## 10. Test 3 — ID Token có nonce không khớp

Mục tiêu là chứng minh ID Token phải gắn với đúng authentication transaction đã gửi nonce.

### Cách tạo fixture

Giữ issuer, audience, chữ ký và thời hạn hợp lệ, nhưng đặt nonce khác giá trị trong transaction:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-003",
  "aud": "oidc-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-from-another-transaction"
}
```

### Các bước

1. Khởi tạo transaction `tx-test-001` với nonce `nonce-test-91bc`.
2. Đưa fixture có nonce khác vào ID Token validator.
3. Xác minh chữ ký, issuer, audience và thời hạn đều hợp lệ.
4. So khớp claim `nonce` với giá trị đã lưu trong transaction.
5. Xác nhận validator từ chối vì nonce mismatch.
6. Xác nhận client không tạo session và đánh dấu transaction không thành công.

### Kết quả mong đợi

<badge color="success">EXPECTED: REJECT</badge>

Lỗi nội bộ có thể phân loại là `nonce_mismatch`. Không được thay nonce dự kiến bằng giá trị nhận từ ID Token để làm test pass; expected nonce phải đến từ transaction ban đầu.

### Test nonce bị thiếu

Tạo ID Token không có claim `nonce` trong khi transaction đã gửi nonce. Client phải từ chối. Nếu transaction không gửi nonce, không áp đặt quy tắc “nonce luôn bắt buộc” ngoài yêu cầu của flow/profile; validator phải thực hiện đúng semantics đã cấu hình. Trong lab này, vì transaction có nonce, claim bị thiếu là negative case.

## 11. Phân biệt sai issuer/audience của ID Token và access token

ID Token và access token có audience khác nhau vì người nhận và mục đích khác nhau.

| Loại token | Issuer kỳ vọng | Audience kỳ vọng | Nonce |
| --- | --- | --- | --- |
| ID Token | OP/issuer đã khởi tạo OIDC transaction. | OIDC client ID. | Kiểm tra nếu authentication request đã gửi nonce. |
| Access token | Authorization server được resource server tin cậy. | API/resource server nhận token. | Không dùng OIDC ID Token nonce để xác minh bearer access token thông thường. |

Ví dụ access token dành cho API A:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-001",
  "aud": "https://api-a.test",
  "scope": "profile.read",
  "iat": 1796382000,
  "exp": 1796382300
}
```

Nếu token có `aud=https://api-b.test` được gửi tới API A, API A phải từ chối dù chữ ký và issuer hợp lệ. Nếu token có `aud=oidc-client-test`, đó có thể là ID Token hoặc token dành cho client theo profile khác; không được chấp nhận như access token dành cho API A.

Với opaque access token, resource server có thể dùng introspection thay vì đọc JWT claims. Dù token opaque hay JWT, resource server vẫn phải xác minh issuer/trust, audience/resource, trạng thái, thời hạn và quyền theo cơ chế đã thống nhất.

## 12. Kiểm tra chữ ký trước khi tin claims

Một JWT có ba phần được phân tách bằng dấu chấm, nhưng decode header/payload chỉ cho biết dữ liệu được khai báo, không chứng minh dữ liệu đáng tin. Kẻ tạo token có thể tự tạo payload chứa `iss`, `aud`, `sub` hoặc `nonce` tùy ý.

Trong lab, kiểm tra các tình huống:

- Token có chữ ký hợp lệ từ issuer A và claims hợp lệ.
- Token có claim `iss` sai nhưng chữ ký vẫn hợp lệ theo khóa A.
- Token do issuer B ký nhưng validator chỉ tin JWKS A.
- Token bị sửa payload sau khi ký.
- Token có `kid` không tồn tại trong JWKS A.
- Token dùng thuật toán ngoài allowlist hoặc `alg: none`.

Kết quả phải phân biệt được lỗi chữ ký/khóa với lỗi claim. Không bỏ qua signature verification để test issuer/audience/nonce. Nếu chữ ký không hợp lệ, validator phải dừng trước khi tin các claim. Nếu chữ ký hợp lệ nhưng claim sai, validator phải từ chối ở bước claim validation tương ứng.

## 13. Ma trận test đầy đủ

| ID | Fixture | Chữ ký | Claim/điều kiện sai | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| T00 | ID Token hợp lệ từ A | Hợp lệ theo JWKS A | Không có | Accept trong lab; tạo session test. |
| T01 | Token ký bởi A, `iss=B` | Hợp lệ theo khóa A | Issuer mismatch | Reject. |
| T02 | Token ký bởi B, `iss=B`, transaction chờ A | Không hợp lệ theo trust config A/không có khóa tương ứng | Issuer/key source ngoài transaction | Reject. |
| T03 | ID Token ký bởi A, `aud=another-client-test` | Hợp lệ | Audience mismatch | Reject. |
| T04 | ID Token có nhiều `aud`, `azp` là client khác | Hợp lệ | Authorized party mismatch | Reject. |
| T05 | ID Token ký bởi A, nonce khác transaction | Hợp lệ | Nonce mismatch | Reject. |
| T06 | ID Token không có nonce khi request đã gửi nonce | Hợp lệ | Missing nonce | Reject. |
| T07 | ID Token có nonce đúng nhưng hết hạn | Hợp lệ | `exp` đã qua | Reject. |
| T08 | Payload bị sửa sau khi ký | Không hợp lệ | Signature invalid | Reject trước khi tin claims. |
| T09 | Token dùng `kid` không tồn tại | Không xác minh được | Unknown key | Reject hoặc refresh JWKS tin cậy có giới hạn rồi reject. |
| T10 | Token dùng thuật toán không cho phép | Không được phép xác minh | Algorithm policy violation | Reject. |
| T11 | Access token có `aud=api-b` gửi tới API A | Hợp lệ theo khóa A | Resource audience mismatch | API A reject. |
| T12 | ID Token gửi tới API A | Có thể chữ ký hợp lệ | Sai token purpose/audience/profile | API A reject. |
| T13 | Callback không có transaction/state hợp lệ | Không cần xác minh token tiếp | Transaction binding failure | Client reject; không gọi token endpoint. |

T00 là positive control. Nếu T00 không thành công, cần sửa cấu hình lab trước khi diễn giải các negative test. Không được làm cho negative test pass bằng cách nới lỏng validator.

## 14. Kiểm tra side effect sau khi token bị từ chối

Một validator trả lỗi là chưa đủ nếu ứng dụng vẫn tạo session hoặc gửi request tới API. Với từng negative case, kiểm tra:

- Không tạo authenticated session.
- Không thay đổi subject hoặc tài khoản đang đăng nhập.
- Không lưu token không hợp lệ vào session/cache.
- Không gọi resource server bằng token bị từ chối.
- Không cấp refresh token hoặc tạo grant mới.
- Transaction được đánh dấu failed/consumed theo thiết kế, không thể replay.
- Người dùng nhận thông báo chung, không lộ chi tiết key/issuer nội bộ.
- Audit event có test ID, loại lỗi và correlation ID nhưng không có token thô.

Nếu một token sai nonce bị từ chối nhưng client vẫn giữ session từ một transaction trước, test cần phân biệt session cũ hợp lệ với session mới không được tạo. Không xóa session hợp lệ của người dùng ngoài phạm vi test nếu không có yêu cầu riêng.

## 15. Bảng ghi kết quả thực hành

Ghi lại kết quả cho mỗi test. Không sao chép JWT nguyên bản hoặc private key vào báo cáo.

| Trường | Nội dung |
| --- | --- |
| Test ID | T00–T13 theo ma trận. |
| Environment | Tên lab, phiên bản client/validator và issuer giả lập. |
| Expected issuer | Issuer được lưu trong transaction hoặc cấu hình API. |
| Actual issuer category | Match, mismatch hoặc untrusted issuer; không cần ghi token. |
| Expected audience | Client ID hoặc resource identifier. |
| Actual audience category | Match/mismatch; chỉ ghi giá trị fixture không nhạy cảm. |
| Nonce status | Match, mismatch, missing hoặc not applicable. |
| Signature result | Valid, invalid, unknown key hoặc unsupported algorithm. |
| Validation result | Accept/Reject và mã lỗi nội bộ. |
| Side effects | Session/API call/grant có được tạo hay không. |
| Evidence | Correlation ID, timestamp và log đã redacted. |
| Verdict | PASS/FAIL và ghi chú. |

Ví dụ ghi kết quả:

```text
Test ID: T05
Expected issuer: https://op-a.test
Expected client: oidc-client-test
Signature: valid with OP-A test key
Issuer: match
Audience: match
Nonce: mismatch
Validator: rejected (nonce_mismatch)
Session created: no
Resource API called: no
Evidence: test-run-2026-12-04-005 (redacted)
Verdict: PASS
```

## 16. Những lỗi trong cách mô phỏng cần tránh

| Lỗi | Vì sao không đúng | Cách làm đúng |
| --- | --- | --- |
| Chỉ decode JWT rồi kết luận issuer/audience đúng | Claims chưa được xác thực. | Xác minh chữ ký bằng khóa của issuer tin cậy trước khi tin claims. |
| Lấy JWKS URL từ token chưa xác minh | Attacker có thể điều khiển nguồn khóa. | Dùng metadata/JWKS đã gắn với issuer dự kiến. |
| Sửa payload JWT nhưng không ký lại rồi gọi đó là test issuer claim | Validator có thể chỉ dừng ở signature failure; không cô lập issuer validation. | Dùng test key để ký fixture có claim issuer sai. |
| Dùng khóa production để tạo fixture | Tạo rủi ro lộ hoặc sử dụng sai credential thật. | Chỉ dùng khóa test mới, riêng cho lab. |
| Dùng cùng một audience cho client và API | Làm mờ khác biệt giữa ID Token và access token. | Dùng client ID và resource identifier riêng. |
| Kiểm tra nonce trong access token thông thường | Nhầm semantics OIDC ID Token với OAuth access token. | Kiểm tra nonce trong ID Token khi request đã gửi nonce. |
| Lấy expected nonce từ chính ID Token | Attacker có thể tự chọn nonce và test luôn pass. | Lấy expected nonce từ transaction đã lưu trước authorization request. |
| Chấp nhận token từ issuer mới khi `kid` không tìm thấy | Có thể biến key lookup thành trust-on-first-use không an toàn. | Chỉ refresh JWKS của issuer đã tin cậy; không đổi issuer tự động. |
| Chỉ kiểm tra response lỗi, không kiểm tra session/API | Side effect vẫn có thể xảy ra sau validation failure. | Xác nhận không tạo session, không gọi API và không cấp grant. |

## 17. Dọn dẹp lab và bảo vệ bằng chứng

Sau khi hoàn thành:

1. Xóa test session, authorization transaction và token fixture khỏi storage tạm.
2. Hủy hoặc xóa private key test theo quy trình của lab.
3. Xóa secret test khỏi biến môi trường, terminal history và file tạm.
4. Giữ lại test ID, kết quả, cấu hình không nhạy cảm và log đã redacted.
5. Xác nhận không có callback, discovery hoặc JWKS URL nào trỏ tới production.
6. Reset dữ liệu giả lập trước khi chạy lại.

Không lưu JWT đầy đủ trong ticket hoặc tài liệu kết quả. Nếu cần liên kết token giữa log, dùng fingerprint được tạo bằng cơ chế an toàn và chỉ trong môi trường test; không dùng token thô làm correlation ID.

## 18. Tiêu chí hoàn thành bài thực hành

- [ ] Lab có issuer A và issuer B giả lập, mỗi issuer có khóa/JWKS test riêng.
- [ ] Client test được cấu hình issuer A cố định.
- [ ] Transaction lưu state, nonce, PKCE verifier, issuer, client ID và thời hạn.
- [ ] T00 chứng minh ID Token hợp lệ được chấp nhận.
- [ ] T01/T02 chứng minh token sai issuer hoặc issuer ngoài transaction bị từ chối.
- [ ] T03/T04 chứng minh audience hoặc `azp` sai bị từ chối.
- [ ] T05/T06 chứng minh nonce mismatch/missing bị từ chối khi request đã gửi nonce.
- [ ] T08–T10 chứng minh signature, key và algorithm policy vẫn được thực thi.
- [ ] T11/T12 chứng minh access token sai resource audience hoặc ID Token dùng nhầm cho API bị từ chối.
- [ ] Mọi negative case không tạo session, không gọi API và không phát hành grant.
- [ ] Log/bằng chứng không chứa token, verifier, secret hoặc private key.
- [ ] Lab được dọn dẹp và không sử dụng credential/endpoint production.

## 19. Câu hỏi tự kiểm tra

1. Vì sao một JWT có chữ ký hợp lệ vẫn có thể bị từ chối do sai issuer?
2. `aud` của ID Token khác `aud` của access token ở điểm nào?
3. Nếu OIDC request đã gửi nonce nhưng ID Token không có claim nonce thì client xử lý thế nào?
4. Vì sao không được lấy expected nonce từ token nhận về?
5. Tại sao không được tải JWKS từ URL tùy ý trong JWT chưa xác minh?
6. Vì sao test issuer mismatch nên có một fixture được ký hợp lệ nhưng claim `iss` sai?
7. Nếu validator từ chối token nhưng ứng dụng vẫn tạo session thì bài test có đạt không?
8. Khi client hỗ trợ nhiều issuer, transaction cần lưu thông tin gì để tránh mix-up?

## Tài liệu tham khảo

- [OpenID Connect Core 1.0 – ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 9207 – OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
