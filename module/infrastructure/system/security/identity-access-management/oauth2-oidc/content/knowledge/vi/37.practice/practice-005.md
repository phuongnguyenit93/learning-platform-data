# Gọi UserInfo và đối chiếu subject

OpenID Connect cung cấp UserInfo Endpoint để client lấy các claim về End-User sau khi đã có access token. Bài thực hành này hướng dẫn tìm endpoint từ metadata của issuer tin cậy, gọi endpoint bằng access token, đọc response và đối chiếu claim `sub` với `sub` trong ID token đã được xác minh. Việc đối chiếu này rất quan trọng: UserInfo response phải nói về đúng End-User mà ID token đã xác nhận. Nếu hai subject không khớp, client phải từ chối kết quả UserInfo và không dùng các claim trả về để cập nhật hồ sơ hoặc liên kết tài khoản.

UserInfo là một protected resource. Client gửi access token trong HTTP Authorization header theo Bearer Token Usage. Không gửi ID token thay access token, không đưa token vào URL và không gọi UserInfo trước khi xác minh ID token trong authentication flow. UserInfo có thể trả thêm hoặc cập nhật các claim hồ sơ tùy scope, consent và policy của OP; các claim đó không thay thế định danh subject.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho web, mobile và dịch vụ. Nội dung thực hành dùng giao thức và HTTP tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Mục tiêu thực hành

Sau bài này, bạn có thể:

1. Lấy `userinfo_endpoint` từ OpenID Provider metadata đã được xác minh.
2. Phân biệt ID token và access token, chọn đúng token để gọi UserInfo.
3. Gọi UserInfo Endpoint qua HTTPS bằng `Authorization: Bearer`.
4. Kiểm tra HTTP status, content type, response body và claim `sub`.
5. So sánh chính xác `sub` từ UserInfo với `sub` của ID token đã xác minh.
6. Từ chối response khi subject mismatch, token không hợp lệ hoặc response sai định dạng.
7. Chỉ lưu các claim cần thiết, tôn trọng scope/consent và tránh ghi PII/token vào log.

## 2. Sơ đồ luồng cần thực hiện

Trước khi gọi UserInfo, client đã hoàn tất OpenID Connect Authorization Code Flow và xác minh ID token. Bài này bắt đầu ở thời điểm client có cả ID token hợp lệ và access token tương ứng.

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    C->>OP: Discovery metadata từ issuer tin cậy
    OP-->>C: issuer, userinfo_endpoint, jwks_uri, ...
    Note over C: Hoàn tất Authorization Code + PKCE
    OP-->>C: ID token + access token
    C->>C: Xác minh ID token và lưu expected sub
    C->>OP: GET UserInfo + Authorization: Bearer access_token
    OP->>OP: Xác minh access token và scope
    OP-->>C: UserInfo claims, gồm sub
    C->>C: So sánh UserInfo sub với ID token sub
    alt Subject khớp
        C->>C: Chấp nhận các claim được phép và cần thiết
    else Subject không khớp
        C->>C: Từ chối response, không cập nhật hồ sơ
    end
```

UserInfo không phải endpoint để đổi authorization code, refresh token hoặc xác minh access token theo cách thay thế token endpoint/introspection. Đây là endpoint trả claims của End-User khi access token cho phép.

## 3. Chuẩn bị dữ liệu và cấu hình

Trong một môi trường thử nghiệm, chuẩn bị các giá trị sau từ client registration và issuer đã được phê duyệt:

| Giá trị | Nguồn | Mục đích |
|---|---|---|
| `issuer` | Cấu hình tin cậy của ứng dụng | Xác định OP mà ứng dụng chấp nhận. |
| `userinfo_endpoint` | Discovery metadata của đúng issuer | URL để gọi UserInfo. |
| `client_id` | Client registration | Xác định OIDC client trong authorization flow. |
| `id_token` | Token response đã nhận | Xác minh danh tính và lấy expected `sub`. |
| `access_token` | Token response đã nhận | Credential gọi UserInfo. |
| `scope` | Authorization request/grant | Xác định nhóm claim có thể được trả về. |

Không tự suy ra UserInfo URL bằng cách nối chuỗi issuer. Hãy đọc metadata từ discovery endpoint tin cậy, xác minh TLS và so khớp `issuer` trả về với issuer cấu hình. Nếu metadata không có `userinfo_endpoint`, OP có thể không hỗ trợ UserInfo hoặc cấu hình hiện tại không bật endpoint này.

Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/authorize",
  "token_endpoint": "https://id.example.test/token",
  "jwks_uri": "https://id.example.test/keys",
  "userinfo_endpoint": "https://id.example.test/userinfo"
}
```

Đây là dữ liệu minh họa. Trong hệ thống thật, dùng đúng metadata được lấy từ issuer đã cấu hình và kiểm tra các endpoint theo trust policy.

## 4. Chọn đúng token: access token, không phải ID token

ID token và access token có mục đích khác nhau:

| Token | Dành cho ai | Dùng để làm gì | Có gửi đến UserInfo? |
|---|---|---|---|
| ID token | OIDC client/Relying Party | Chứng minh kết quả xác thực và chứa subject đã được OP xác nhận | Không. |
| Access token | Resource Server/protected resource | Cấp quyền truy cập resource theo grant, scope và audience | Có, nếu access token được cấp để truy cập UserInfo theo OP profile. |
| Refresh token | Authorization Server token endpoint | Xin access token mới theo grant | Không. |

Không gửi ID token trong `Authorization` header tới UserInfo. ID token là assertion dành cho client, không phải access credential cho protected resource. Không gửi refresh token đến UserInfo hoặc API nghiệp vụ.

Trước khi gọi UserInfo, OIDC client phải xác minh ID token theo OpenID Connect Core, gồm các kiểm tra áp dụng như chữ ký, `iss`, `aud`, `exp`, `nonce` và `azp`. Chỉ sau khi xác minh thành công mới lấy `sub` làm `expected_sub` cho bước đối chiếu.

## 5. Scope và các claim có thể nhận

UserInfo chỉ trả các claim mà OP cho phép theo scope, consent, policy và yêu cầu claims. Các scope OIDC thường gặp:

| Scope | Nhóm claim thường liên quan | Ví dụ claim |
|---|---|---|
| `openid` | Kích hoạt OIDC; yêu cầu xác thực | `sub` trong ID token; UserInfo yêu cầu access token và OP hỗ trợ. |
| `profile` | Thông tin hồ sơ cơ bản | `name`, `given_name`, `family_name`, `preferred_username`, `picture`, `locale`, `updated_at`. |
| `email` | Email | `email`, `email_verified`. |
| `address` | Địa chỉ | `address` object. |
| `phone` | Số điện thoại | `phone_number`, `phone_number_verified`. |

Danh sách claim thực tế phụ thuộc OP, consent, claims request và policy. Client không được giả định mọi claim đều có mặt hoặc mọi scope luôn cho phép cùng một tập claim.

Chỉ yêu cầu scope cần cho mục đích sản phẩm. Nếu ứng dụng chỉ cần biết subject và hiển thị tên, không nên yêu cầu `address` hoặc `phone` chỉ vì provider hỗ trợ. Nếu OP trả claim ít hơn dự kiến, kiểm tra scope đã được cấp và consent thay vì tự suy ra dữ liệu còn thiếu.

## 6. Bước 1 — Xác minh ID token và lấy expected subject

Trước khi gọi UserInfo, xác minh ID token theo issuer/client hiện tại. Tối thiểu cần bảo đảm:

- Chữ ký hợp lệ theo key và thuật toán được tin cậy.
- `iss` khớp chính xác issuer đã cấu hình.
- `aud` chứa client ID của ứng dụng.
- `exp` chưa hết hạn; các claim thời gian khác được kiểm tra theo profile.
- `nonce` khớp transaction nếu authorization request đã gửi nonce.
- `azp` được kiểm tra khi điều kiện OIDC yêu cầu.

Sau khi xác minh, lưu `sub` vào context của authentication transaction/session. Không lấy expected subject từ request parameter, form field, cookie do client tự tạo hoặc ID token chưa xác minh.

Ví dụ object logic:

```json
{
  "validated_identity": {
    "issuer": "https://id.example.test",
    "subject": "user-8f2a",
    "client_id": "web-portal",
    "id_token_validated": true
  }
}
```

Object này chỉ minh họa kết quả validation nội bộ. Không trả `id_token_validated: true` từ browser để backend tin; trạng thái xác minh phải được tạo và lưu trong thành phần đáng tin cậy.

## 7. Bước 2 — Gọi UserInfo Endpoint

UserInfo thường được gọi bằng HTTP GET với access token trong Authorization header:

```http
GET /userinfo HTTP/1.1
Host: id.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

Ví dụ lệnh curl minh họa:

```bash
curl --request GET \
  --url "https://id.example.test/userinfo" \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json"
```

Không thay URL bằng giá trị do người dùng nhập. Trong triển khai thật, lấy URL từ metadata đã xác minh. Tránh đặt token trực tiếp trong command history, shell trace, process listing hoặc log của công cụ; ví dụ trên dùng biến môi trường để minh họa, nhưng môi trường production nên dùng secret handling phù hợp.

Các yêu cầu transport:

- Dùng HTTPS và xác minh TLS certificate/hostname.
- Không theo redirect đến host không được phê duyệt; tránh làm lộ bearer token.
- Đặt connect/read/overall timeout.
- Giới hạn response size và content type.
- Không gửi access token trong query string hoặc URL fragment.
- Không ghi Authorization header vào access log, tracing hoặc error report.
- Chỉ gửi token đến đúng UserInfo endpoint của issuer đã cấp token.

## 8. Bước 3 — Đọc response và kiểm tra subject

Ví dụ UserInfo response:

```json
{
  "sub": "user-8f2a",
  "name": "Nguyen An",
  "given_name": "An",
  "family_name": "Nguyen",
  "email": "an@example.test",
  "email_verified": true
}
```

Client phải kiểm tra `sub` có tồn tại và có kiểu dữ liệu hợp lệ. Sau đó so sánh chính xác với `sub` của ID token đã xác minh:

```text
expected_sub = validated_id_token.sub
userinfo = call_userinfo(access_token)

if userinfo.sub is missing:
    reject_userinfo_response()

if userinfo.sub != expected_sub:
    reject_userinfo_response()
    raise_security_event("USERINFO_SUBJECT_MISMATCH")

accept_only_required_claims(userinfo)
```

So sánh subject là so sánh chính xác, không trim, lowercase, normalize email hoặc suy diễn theo tên hiển thị. `sub` là opaque identifier; client không cần hiểu cấu trúc bên trong.

### Vì sao bắt buộc so sánh?

ID token xác nhận subject cho authentication transaction. UserInfo được gọi bằng access token. Nếu UserInfo trả một `sub` khác, có thể đã xảy ra:

- Access token và ID token thuộc hai giao dịch hoặc hai người dùng khác nhau.
- Token cache bị dùng nhầm giữa user/session/tenant.
- Client gửi access token đến sai issuer hoặc endpoint.
- Có lỗi cấu hình multi-issuer hoặc audience/resource.
- OP/provider có lỗi triển khai hoặc dữ liệu không nhất quán.
- Token/response bị thay thế hoặc có hành vi tấn công.

Không được chọn một trong hai subject theo cảm tính. Dừng xử lý UserInfo, không cập nhật hồ sơ, không liên kết tài khoản và điều tra nguyên nhân.

## 9. Response format và content type

Theo OIDC Core, UserInfo response thường là JSON object chứa claims. OP cũng có thể hỗ trợ signed/encrypted UserInfo response theo cấu hình/metadata và thuật toán đã thương lượng.

Client cần:

- Kiểm tra HTTP status trước khi parse body.
- Kiểm tra `Content-Type` phù hợp với response format đã cấu hình.
- Nếu response là JWT/JWS/JWE theo profile đã thương lượng, xác minh chữ ký/giải mã và claims đúng cách trước khi sử dụng.
- Không chấp nhận JWT chỉ vì decode được.
- Từ chối JSON malformed, thiếu `sub`, `sub` sai kiểu hoặc response quá lớn.
- Không tự động chuyển parser format khi content type không khớp.

Nếu OP chỉ hỗ trợ JSON, không tự giả định UserInfo response được ký. HTTPS bảo vệ kênh truyền, nhưng client vẫn phải kiểm tra subject và chỉ tin endpoint/issuer đã cấu hình.

## 10. Xử lý lỗi HTTP và OAuth

| Kết quả | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| `200 OK` với JSON hợp lệ | UserInfo trả claims | Kiểm tra `sub`, kiểu claim và chỉ dùng claim cần thiết. |
| `400 Bad Request` | Request không đúng định dạng hoặc tham số không hợp lệ | Kiểm tra HTTP method/header và provider contract; không retry vô hạn. |
| `401 Unauthorized` | Access token thiếu, sai, hết hạn hoặc không hợp lệ | Kiểm tra token/resource; refresh chỉ theo grant và policy hợp lệ, sau đó gọi lại có giới hạn. |
| `403 Forbidden` | Token hợp lệ nhưng không đủ quyền hoặc policy từ chối | Kiểm tra scope/consent; không dùng ID token thay thế. |
| `429 Too Many Requests` | Rate limit/quota | Tôn trọng `Retry-After`, backoff và retry budget. |
| `5xx` hoặc timeout | OP tạm thời lỗi hoặc không phản hồi | Retry có giới hạn nếu request an toàn; không log token. |
| `200` nhưng thiếu `sub` | Response không đáp ứng yêu cầu OIDC UserInfo | Từ chối response và ghi sự kiện an toàn. |
| `200` nhưng `sub` khác ID token | Access token/ID token/issuer context không khớp | Từ chối toàn bộ UserInfo; không cập nhật dữ liệu; điều tra bảo mật. |
| JWT response không xác minh được | Sai chữ ký, key, issuer, audience hoặc profile | Từ chối; không fallback sang payload decode-only. |

Không refresh token chỉ vì UserInfo trả `403`; thiếu scope không tự biến mất sau refresh. Nếu cần thêm quyền, thực hiện authorization/consent theo policy. Nếu access token hết hạn, chỉ refresh bằng refresh token tại token endpoint, không gửi refresh token đến UserInfo.

## 11. Ví dụ logic hoàn chỉnh

Pseudocode dưới đây minh họa quy trình ở backend/BFF đáng tin cậy:

```text
loadUserProfile(authenticationTransaction):
    idToken = authenticationTransaction.idToken
    accessToken = authenticationTransaction.accessToken

    validatedId = validateOidcIdToken(
        idToken,
        expectedIssuer = authenticationTransaction.issuer,
        expectedClientId = authenticationTransaction.clientId,
        expectedNonce = authenticationTransaction.nonce
    )

    if validatedId is invalid:
        rejectAuthentication()

    expectedSub = validatedId.sub
    userinfoEndpoint = trustedMetadataFor(validatedId.iss).userinfo_endpoint

    response = httpGet(
        userinfoEndpoint,
        headers = {
            "Authorization": "Bearer " + accessToken,
            "Accept": "application/json"
        },
        timeout = configuredTimeout,
        redirects = disabledOrStrictlyAllowlisted
    )

    if response.status != 200:
        handleUserInfoError(response.status, response.headers)
        return

    claims = parseExpectedUserInfoFormat(response)
    if claims.sub is missing or not a valid string:
        rejectUserInfo("MISSING_OR_INVALID_SUB")

    if claims.sub != expectedSub:
        rejectUserInfo("USERINFO_SUBJECT_MISMATCH")

    profile = selectAllowlistedClaims(claims, ["name", "email", "picture"])
    updatePermittedProfileFields(profile)
```

Đây là logic minh họa, không phải thư viện production. Cần kiểm soát token storage, concurrent refresh, timeout, response size, content type, provider-specific signed response, error semantics và audit. Không dùng `updatePermittedProfileFields` để ghi đè email hoặc thuộc tính nhạy cảm nếu local policy yêu cầu xác minh riêng.

## 12. Bài tập thực hành A — Gọi UserInfo thành công

### Đầu vào

- Issuer tin cậy: `https://id.example.test`.
- Discovery metadata hợp lệ có `userinfo_endpoint`.
- ID token đã xác minh có `sub = user-8f2a`.
- Access token còn hiệu lực, được cấp cho UserInfo và có scope phù hợp.

### Thực hiện

1. Lấy `userinfo_endpoint` từ metadata.
2. Gửi GET với access token trong Bearer header.
3. Parse JSON response.
4. Kiểm tra `sub` tồn tại.
5. So sánh `sub` với `user-8f2a`.
6. Chỉ sau khi khớp mới chọn các claim cần cho UI/profile.

### Kết quả mong đợi

```json
{
  "sub_match": true,
  "userinfo_accepted": true,
  "profile_claims_used": ["name", "email"]
}
```

Không lưu toàn bộ response nếu ứng dụng chỉ cần một vài claim. Nếu claim email được dùng cho recovery hoặc account linking, áp dụng policy email riêng; không suy ra quyền sở hữu tài khoản chỉ từ `email_verified`.

## 13. Bài tập thực hành B — Subject mismatch

### Đầu vào

- ID token đã xác minh có `sub = user-8f2a`.
- UserInfo response có `sub = user-91cd`.

### Thực hiện

1. Giữ nguyên expected subject từ ID token đã xác minh.
2. Parse response theo format đã cấu hình.
3. So sánh exact string.
4. Từ chối response khi không khớp.
5. Không dùng `name`, `email`, `picture` hoặc claim khác từ response.
6. Ghi security event với issuer alias, client ID, request ID và reason code; không ghi token hoặc toàn bộ PII.
7. Kiểm tra token cache key, user/session binding, issuer, UserInfo endpoint và luồng refresh.

### Kết quả mong đợi

```json
{
  "sub_match": false,
  "userinfo_accepted": false,
  "profile_update": "REJECTED",
  "security_event": "USERINFO_SUBJECT_MISMATCH"
}
```

Không tự sửa bằng cách chọn subject mới hoặc tự đăng nhập người dùng khác. Đây là lỗi cần dừng và điều tra.

## 14. Bài tập thực hành C — Access token sai hoặc hết hạn

Thử gọi UserInfo với access token không hợp lệ hoặc đã hết hạn.

Kết quả mong đợi:

- OP từ chối request, thường bằng `401` và error response theo profile.
- Client không dùng ID token thay access token.
- Nếu có refresh token hợp lệ, client chỉ gọi token endpoint theo refresh grant.
- Nếu refresh thành công, client dùng access token mới gọi lại UserInfo một lần theo retry policy.
- Nếu refresh thất bại với `invalid_grant`, kết thúc phiên/ yêu cầu authorization lại theo policy.
- Không ghi token vào log để điều tra lỗi.

## 15. Bài tập thực hành D — Scope không đủ

Yêu cầu scope `openid profile` nhưng ứng dụng lại mong nhận `email`. OP có thể không trả claim email, hoặc từ chối theo policy. Thực hiện:

1. Kiểm tra scope thực tế đã được cấp, không chỉ scope client yêu cầu.
2. Kiểm tra consent và policy của OP.
3. Nếu nghiệp vụ thật sự cần email, khởi tạo authorization request tương tác/incremental authorization theo khả năng provider.
4. Giải thích mục đích sử dụng email cho người dùng khi cần consent.
5. Sau khi có grant mới, nhận token theo flow và gọi UserInfo lại.
6. Không coi việc claim email vắng mặt là lỗi subject hoặc tự suy ra email từ username.

## 16. Bài tập thực hành E — Không làm lộ token

Kiểm tra toàn bộ đường đi của access token:

- Request header có bị ghi vào reverse proxy access log không?
- HTTP client có log header ở debug mode không?
- APM/tracing có capture Authorization header không?
- Error report có đính kèm request object hoặc token response không?
- Token có xuất hiện trong URL, browser history, analytics hoặc crash report không?
- Có chia sẻ access token giữa tenant/user/session trong cache không?

Kết quả mong đợi: chỉ thành phần được phép mới xử lý token; log chỉ chứa request ID, issuer alias, status và reason code an toàn.

## 17. Claim freshness và cập nhật hồ sơ

UserInfo có thể phản ánh các claim hiện tại mà OP cho phép trả về, trong khi ID token phản ánh authentication event và claims tại thời điểm phát hành. Không giả định hai response phải có tất cả profile fields giống hệt nhau. Điều bắt buộc là subject phải khớp.

Khi nhận claim mới:

- Chỉ cập nhật field mà ứng dụng cho phép OP làm nguồn dữ liệu.
- Phân biệt profile display với dữ liệu pháp lý/nhạy cảm do ứng dụng quản lý.
- Lưu thời điểm lấy dữ liệu và issuer nếu cần audit.
- Không dùng UserInfo để tự động thay đổi quyền, role hoặc tenant membership trừ khi có provisioning contract riêng.
- Không gộp local account theo email hoặc username.
- Tôn trọng privacy, retention và data minimization.

Ví dụ: `name` và `picture` có thể dùng để hiển thị; `email` có thể dùng làm contact theo policy; `email_verified` không chứng minh người dùng hiện tại là chủ tài khoản local cũ nếu email đã được tái cấp.

## 18. Checklist kiểm tra trước khi chấp nhận UserInfo

- [ ] ID token đã được xác minh đầy đủ theo OIDC Core.
- [ ] Expected `sub` lấy từ ID token đã xác minh, không từ browser input.
- [ ] `userinfo_endpoint` lấy từ metadata của issuer đã allowlist.
- [ ] Metadata `issuer` khớp chính xác issuer cấu hình.
- [ ] Gọi endpoint bằng HTTPS và TLS verification.
- [ ] Access token được gửi trong Authorization Bearer header.
- [ ] Không gửi ID token hoặc refresh token đến UserInfo.
- [ ] Không đưa access token vào URL/query string.
- [ ] Timeout, redirect policy và response size được giới hạn.
- [ ] HTTP status và content type được kiểm tra trước khi parse.
- [ ] Response có `sub` hợp lệ.
- [ ] `userinfo.sub` khớp chính xác `id_token.sub`.
- [ ] Subject mismatch làm toàn bộ response bị từ chối.
- [ ] Chỉ sử dụng claim được cấp và cần thiết.
- [ ] Không tự động gộp account hoặc cấp quyền dựa trên email/claim hồ sơ.
- [ ] Log/APM không chứa token, Authorization header hoặc PII không cần thiết.

## 19. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Access token hợp lệ, UserInfo trả `sub` khớp ID token | Chấp nhận response và chọn claim theo allowlist. |
| UserInfo trả `sub` khác | Từ chối toàn bộ response; không cập nhật profile; tạo security event. |
| UserInfo response thiếu `sub` | Từ chối response. |
| ID token chưa được xác minh | Không gọi UserInfo hoặc không dùng subject từ token đó. |
| Gửi ID token làm Bearer token | Không được triển khai; provider có thể từ chối, client phải sửa loại token. |
| Access token hết hạn | Nhận lỗi xác thực; refresh tại token endpoint nếu được phép. |
| Access token sai audience/resource | OP/API từ chối theo policy; không chuyển sang token khác tùy tiện. |
| Scope không đủ | Không có claim tương ứng hoặc bị từ chối; yêu cầu quyền đúng nếu cần. |
| Metadata issuer mismatch | Từ chối metadata/endpoint. |
| UserInfo URL redirect sang host không tin cậy | Không gửi tiếp bearer token. |
| Response content type không đúng profile | Từ chối hoặc xử lý theo profile đã cấu hình; không fallback parser tùy ý. |
| Signed UserInfo JWT có chữ ký sai | Từ chối response. |
| JSON response quá lớn hoặc malformed | Từ chối an toàn, không làm cạn tài nguyên. |
| UserInfo trả thêm claim không cần thiết | Bỏ qua và không lưu claim ngoài allowlist. |
| APM/debug log bật | Authorization header vẫn được redacted. |
| Cache dùng nhầm access token giữa hai subject | Test phải phát hiện; cache key và binding được sửa. |

## 20. Tự kiểm tra

**Câu 1.** Token nào được gửi đến UserInfo Endpoint?

- A. ID token.
- B. Access token.
- C. Refresh token.
- D. Authorization code.

**Đáp án:** B. UserInfo là protected resource và nhận access token theo profile OIDC.

**Câu 2.** ID token đã xác minh có `sub=A`, nhưng UserInfo trả `sub=B`. Nên làm gì?

- A. Chấp nhận UserInfo vì response HTTP 200.
- B. Chọn email trong UserInfo để tìm tài khoản.
- C. Từ chối toàn bộ UserInfo response, không cập nhật profile và điều tra token/issuer binding.
- D. Ghi đè subject trong session thành B.

**Đáp án:** C. Subject mismatch là điều kiện phải từ chối; không dùng các claim khác trong response.

**Câu 3.** Có thể tự nối `/userinfo` vào issuer URL để tìm endpoint không?

- A. Có, mọi OP đều dùng cùng path.
- B. Chỉ cần issuer có HTTPS.
- C. Không; lấy `userinfo_endpoint` từ discovery metadata đã xác minh.
- D. Dùng URL do browser gửi.

**Đáp án:** C. Endpoint được công bố trong metadata; issuer và metadata phải thuộc trust configuration.

**Câu 4.** `email_verified=true` có nghĩa email không bao giờ được tái sử dụng không?

- A. Có.
- B. Không; claim phản ánh quy trình xác minh của OP, không bảo đảm quyền kiểm soát lâu dài.

**Đáp án:** B.

## 21. Ghi nhớ

UserInfo là protected resource của OIDC và được gọi bằng access token trong Authorization Bearer header qua HTTPS. Trước khi gọi, client xác minh ID token và lấy expected `sub` từ token đã xác minh. Endpoint phải được lấy từ discovery metadata của issuer tin cậy. Khi nhận response, kiểm tra status, content type, cấu trúc và bắt buộc so sánh chính xác `userinfo.sub` với `id_token.sub`. Nếu thiếu hoặc khác subject, từ chối toàn bộ response và không dùng claim nào để cập nhật hồ sơ hay liên kết tài khoản. Scope/consent quyết định claim có thể được trả; chỉ lưu dữ liệu cần thiết. Không gửi ID token hoặc refresh token đến UserInfo, không đưa access token vào URL và không ghi credential/PII vào log.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — UserInfo Endpoint, UserInfo Response và quy tắc so khớp `sub` với ID Token.
- OpenID Connect Discovery 1.0 — Provider metadata và `userinfo_endpoint`.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, access token và scope.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP Cheat Sheet Series — OAuth 2.0 Cheat Sheet, Logging Cheat Sheet và Secrets Management Cheat Sheet.
