# Max_age, auth_time và chính sách xác thực lại

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Đăng nhập và phiên**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Một phiên đăng nhập còn hiệu lực không có nghĩa lần xác thực gần nhất đủ mới cho mọi hành động. Người dùng có thể đăng nhập từ nhiều giờ trước, để ứng dụng mở lâu hoặc chỉ được cấp token mới bằng refresh token mà không nhập lại thông tin xác thực. Khi thực hiện thao tác nhạy cảm như đổi mật khẩu, thay đổi phương thức khôi phục, xem dữ liệu quan trọng hoặc phê duyệt giao dịch, Relying Party (RP) có thể cần yêu cầu xác thực lại.

OpenID Connect (OIDC) cung cấp hai thành phần quan trọng để thực hiện chính sách này:

- **`max_age`** là tham số trong authorization request, quy định số giây tối đa được phép kể từ lần End-User xác thực tại OpenID Provider (OP). Nếu thời điểm xác thực đã cũ hơn giới hạn, OP phải yêu cầu xác thực lại.
- **`auth_time`** là claim trong ID Token, cho biết thời điểm người dùng đã thực sự được xác thực. RP dùng claim này để kiểm tra độ mới của lần xác thực.

Hai giá trị giúp RP kiểm tra thời điểm xác thực thay vì suy luận từ thời điểm phát hành token hoặc tuổi của phiên ứng dụng. Tuy nhiên, độ mới và mức độ mạnh của xác thực là hai khía cạnh khác nhau: `max_age`/`auth_time` đo thời gian, còn yêu cầu xác thực đa yếu tố hoặc mức bảo đảm cao cần chính sách bổ sung như `acr` và `amr`.

Sau bài học, người học có thể:

- Giải thích cách `max_age` yêu cầu OP bảo đảm lần xác thực đủ mới.
- Đọc và kiểm tra claim `auth_time` trong ID Token.
- Phân biệt `auth_time` với `iat`, `exp`, thời gian tạo phiên RP và thời hạn access token.
- Thiết kế chính sách xác thực lại theo mức rủi ro và xử lý `max_age=0`.
- Xử lý trường hợp silent authentication không thể đáp ứng yêu cầu freshness.
- Kết hợp freshness với `acr`/`amr` khi cần xác thực tăng cường.

## `max_age` yêu cầu lần xác thực đủ mới

RP gửi `max_age` trong authorization request OIDC. Giá trị là số giây tối đa kể từ lần xác thực người dùng tại OP. Ví dụ, `max_age=300` yêu cầu OP bảo đảm lần xác thực gần nhất không cũ hơn 5 phút.

Ví dụ authorization request dùng Authorization Code Flow:

```http
GET /authorize?
  response_type=code&
  client_id=project-web-client&
  redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&
  scope=openid%20profile&
  max_age=300&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={pkce-challenge}&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

Khi OP nhận yêu cầu có `max_age`, OP phải kiểm tra thời điểm xác thực của phiên người dùng. Nếu lần xác thực gần nhất vượt quá giới hạn, OP phải yêu cầu người dùng xác thực lại. Khi yêu cầu có `max_age`, ID Token trả về phải chứa claim `auth_time` để RP có thể tự kiểm tra.

### `max_age=0`

`max_age=0` yêu cầu OP thực hiện xác thực lại ngay cho yêu cầu hiện tại, bất kể phiên SSO đang tồn tại. Đây là lựa chọn cho các hành động cần người dùng xác nhận lại tại thời điểm thực hiện.

Ví dụ, trước khi người dùng thay đổi địa chỉ email khôi phục, RP có thể gửi authorization request với `max_age=0`. OP sẽ yêu cầu xác thực lại theo khả năng và chính sách của mình, sau đó trả ID Token có `auth_time` tương ứng.

`max_age=0` không có nghĩa là access token phải có thời hạn bằng 0, cũng không phải tham số để thu hồi token. Nó điều khiển độ mới của lần xác thực người dùng tại OP.

### Khác biệt giữa `max_age` và `prompt=login`

`prompt=login` yêu cầu OP hiển thị hoặc thực hiện quy trình đăng nhập lại. `max_age` đưa ra giới hạn thời gian có thể kiểm tra được. Cả hai có thể dẫn đến xác thực lại, nhưng mục đích diễn đạt khác nhau:

| Cơ chế | Ý nghĩa | Khi phù hợp |
|---|---|---|
| `max_age=300` | Lần xác thực không được cũ hơn 300 giây | RP có chính sách freshness cụ thể. |
| `max_age=0` | Yêu cầu xác thực lại ngay | Thao tác nhạy cảm cần xác thực gần thời điểm thực hiện. |
| `prompt=login` | Yêu cầu OP thực hiện tương tác đăng nhập | RP cần yêu cầu người dùng đăng nhập lại theo chính sách, không đặt ngưỡng thời gian cụ thể. |
| Không có `max_age` và không có prompt đặc biệt | OP có thể dùng phiên SSO hiện tại mà không bắt xác thực mới | Đăng nhập thông thường khi freshness không phải điều kiện riêng. |

Không gửi `prompt=none` cùng với yêu cầu tương tác như `prompt=login`. Nếu RP yêu cầu silent authentication nhưng OP phải xác thực lại để đáp ứng `max_age`, OP không thể hiển thị giao diện; OP sẽ trả authorization error, thường là `login_required`. RP sau đó cần chuyển sang luồng tương tác.

## `auth_time` cho biết thời điểm xác thực thực sự

`auth_time` là claim OIDC dạng NumericDate, biểu diễn thời điểm End-User được xác thực tại OP. Giá trị thường là số giây tính từ Unix epoch.

Ví dụ ID Token:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "project-web-client",
  "iat": 1893452700,
  "exp": 1893456300,
  "auth_time": 1893452400,
  "nonce": "n-82f..."
}
```

Trong ví dụ, `iat` là thời điểm ID Token được phát hành, còn `auth_time` là thời điểm người dùng được xác thực. Hai giá trị có thể khác nhau vì OP có thể phát hành ID Token mới dựa trên phiên SSO đã tồn tại.

### Không dùng `iat` thay cho `auth_time`

Các claim thời gian có mục đích khác nhau:

| Claim/giá trị | Ý nghĩa | Dùng cho câu hỏi nào? |
|---|---|---|
| `auth_time` | Thời điểm người dùng được xác thực tại OP | Lần xác thực có đủ mới không? |
| `iat` | Thời điểm ID Token được phát hành | Token này được tạo khi nào? |
| `exp` | Thời điểm ID Token hết hạn | Token còn trong thời hạn sử dụng không? |
| RP session creation time | Thời điểm ứng dụng tạo phiên cục bộ | Phiên tại ứng dụng đã tồn tại bao lâu? |
| Access token expiry | Thời điểm access token hết hạn | Token có còn được dùng để gọi API không? |

Một access token có thể vừa được refresh và ID Token mới có `iat` mới, trong khi `auth_time` vẫn là thời điểm người dùng nhập thông tin xác thực lần cuối. Nếu RP dùng `iat` để đo freshness, ứng dụng có thể nhầm việc phát hành token mới với việc người dùng vừa xác thực lại.

## RP kiểm tra `auth_time` như thế nào?

Khi RP gửi authorization request có `max_age`, RP phải kiểm tra ID Token trả về có `auth_time`. Không có claim này trong trường hợp `max_age` được yêu cầu là lỗi xác minh theo OIDC; RP không được bỏ qua rồi tự coi lần xác thực là mới.

Quy trình kiểm tra:

1. Xác minh ID Token theo OIDC trước khi tin claim: chữ ký, issuer, audience, thời hạn, nonce và các điều kiện bắt buộc khác.
2. Đọc `auth_time` và xác nhận đây là NumericDate hợp lệ.
3. Kiểm tra `auth_time` không nằm quá xa trong tương lai so với thời gian hiện tại và clock skew được phép.
4. Tính thời gian đã trôi qua kể từ lần xác thực: `now - auth_time`.
5. So sánh với `max_age` đã lưu trong transaction của chính authorization request đó.
6. Nếu vượt giới hạn sau khi tính clock skew theo policy, từ chối kết quả cho hành động cần freshness và yêu cầu xác thực lại.
7. Chỉ tiếp tục hành động nhạy cảm khi cả xác minh token và freshness đều đạt.

Pseudocode minh họa:

```text
function validateAuthenticationFreshness(idToken, transaction, now):
    verifyIdTokenSignatureAndClaims(idToken)

    if transaction.max_age is absent:
        return applyLocalFreshnessPolicyIfAny(idToken.auth_time)

    if idToken.auth_time is absent:
        reject("missing_auth_time")

    if not isValidNumericDate(idToken.auth_time):
        reject("invalid_auth_time")

    if idToken.auth_time > now + allowedClockSkew:
        reject("auth_time_in_future")

    elapsed = now - idToken.auth_time
    if elapsed > transaction.max_age + allowedClockSkew:
        reject("authentication_too_old")

    return accept()
```

Đây là logic minh họa. RP cần dùng đồng hồ hệ thống được đồng bộ, quy tắc clock skew nhất quán và thư viện OIDC đã được kiểm chứng. Không tự nới `max_age` quá rộng để che lỗi đồng hồ hoặc hành vi OP không tuân thủ.

### Lưu `max_age` theo transaction

RP nên lưu giá trị `max_age` cùng transaction trước khi redirect, cùng với state, nonce, PKCE verifier, issuer, redirect URI và browser/session reference. Khi callback quay về, RP lấy ngưỡng từ transaction đã lưu thay vì tin một giá trị do browser gửi lại.

Ví dụ transaction:

```json
{
  "state": "S1-random",
  "nonce": "N1-random",
  "code_verifier": "V1-secret",
  "issuer": "https://identity.example",
  "redirect_uri": "https://app.example/oidc/callback",
  "max_age": 300,
  "created_at": 1893452700,
  "status": "PENDING"
}
```

Không đưa verifier hoặc token vào log. Transaction cần gắn với phiên/browser đã khởi tạo yêu cầu và chỉ được tiêu thụ một lần.

## Freshness khác với thời hạn phiên

RP session và OP session có vòng đời riêng. Một RP session có thể còn hoạt động dù lần xác thực tại OP đã cũ. Ngược lại, RP session có thể hết hạn trong khi OP vẫn giữ phiên SSO hợp lệ.

| Chính sách | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| Idle timeout | Thời gian không hoạt động của phiên ứng dụng | Đăng xuất sau 20 phút không có hoạt động. |
| Absolute session lifetime | Tổng thời gian phiên RP được tồn tại | Yêu cầu đăng nhập lại sau 12 giờ. |
| Token lifetime | Thời gian token được chấp nhận | Access token hết hạn sau 10 phút. |
| Authentication freshness (`max_age`) | Độ mới của lần xác thực tại OP | Thao tác nhạy cảm yêu cầu xác thực trong 5 phút gần nhất. |

Các chính sách này bổ sung cho nhau. Gia hạn cookie hoặc refresh token không tự làm mới `auth_time`. Việc người dùng vẫn đang hoạt động cũng không chứng minh họ vừa xác thực lại.

## Chính sách xác thực lại theo rủi ro

Không phải mọi thao tác đều cần cùng một ngưỡng. RP nên xác định rủi ro và yêu cầu tương ứng, tránh yêu cầu đăng nhập lại quá thường xuyên nhưng cũng không dùng phiên cũ cho thao tác nhạy cảm.

| Hành động | Chính sách freshness gợi ý | Lưu ý |
|---|---|---|
| Xem nội dung thông thường | Dựa trên phiên RP và policy chung | Không nhất thiết gọi OP mỗi lần xem trang. |
| Xem dữ liệu cá nhân nhạy cảm | `max_age` ngắn theo mức rủi ro | Có thể cần xác thực lại nếu phiên đã cũ. |
| Đổi mật khẩu hoặc phương thức recovery | `max_age=0` hoặc ngưỡng rất ngắn | Cần xác thực lại và thông báo thay đổi. |
| Thêm phương thức thanh toán hoặc chuyển tiền | Freshness ngắn và xác thực tăng cường theo policy | Freshness đơn thuần không chứng minh MFA. |
| Hành động quản trị đặc quyền | Freshness ngắn, ACR phù hợp và kiểm tra quyền riêng | Phải xác minh mức bảo đảm và quyền quản trị. |

Ngưỡng cụ thể cần dựa trên threat model, quy định và khả năng của OP. Không có một giá trị `max_age` phù hợp cho mọi ứng dụng.

## Freshness không đồng nghĩa với xác thực mạnh

`max_age` và `auth_time` cho biết lần xác thực gần nhất xảy ra khi nào. Chúng không cho biết người dùng đã dùng mật khẩu, passkey, OTP, khóa bảo mật hay nhiều yếu tố.

OIDC có các cơ chế liên quan đến mức xác thực:

- **`acr` (Authentication Context Class Reference)**: cho biết lớp/ngữ cảnh xác thực mà OP khẳng định đã đạt.
- **`amr` (Authentication Methods References)**: có thể mô tả phương thức xác thực đã dùng, ví dụ `pwd`, `otp` hoặc `mfa` theo registry/provider.
- **`acr_values`**: tham số authorization request để RP yêu cầu một hoặc nhiều mức/ngữ cảnh xác thực.

Ví dụ yêu cầu một mức xác thực do hệ thống và OP cùng thống nhất:

```text
acr_values=urn:example:loa:2
max_age=300
```

RP cần xác minh `acr` trả về có thuộc mức được policy chấp nhận không. Nếu dùng `amr`, RP cần biết rõ semantics mà OP cam kết cho từng giá trị. Không suy ra rằng một chuỗi `mfa` luôn có cùng mức bảo đảm giữa mọi provider.

Nếu OP không thể đáp ứng mức `acr` bắt buộc, RP phải từ chối thao tác nhạy cảm hoặc yêu cầu một phương thức xác thực khác được policy cho phép. Không hạ yêu cầu bảo đảm chỉ để hoàn tất đăng nhập.

## Xử lý silent authentication và lỗi xác thực lại

Ứng dụng có thể gửi `prompt=none` để thử dùng phiên OP hiện có mà không hiển thị giao diện. Nhưng nếu `max_age` đã vượt quá thời gian kể từ `auth_time`, OP cần tương tác để xác thực lại và không thể hoàn tất yêu cầu im lặng.

Trong trường hợp đó:

1. OP trả authorization error, thường là `login_required`.
2. RP xác minh callback bằng state, session binding và issuer như với mọi callback khác.
3. RP tiêu thụ transaction silent đã hoàn tất bằng lỗi.
4. RP thông báo rằng cần xác thực lại và khởi tạo authorization request tương tác mới với state, nonce, PKCE verifier và transaction mới.
5. RP giữ hành động đang chờ ở trạng thái chưa thực hiện; chỉ tiếp tục sau khi ID Token mới đạt freshness và assurance policy.

Không lặp `prompt=none` liên tục khi OP đã trả `login_required`. Không tái sử dụng state hoặc PKCE verifier của transaction cũ. Nếu người dùng hủy hoặc từ chối, ứng dụng phải giữ nguyên trạng thái an toàn và không thực hiện hành động nhạy cảm.

## Ví dụ tổng hợp

Một ứng dụng quản lý dự án cho phép người dùng đổi email khôi phục. Phiên RP vẫn còn hoạt động, nhưng thao tác này có thể ảnh hưởng đến khả năng chiếm lại tài khoản nên ứng dụng yêu cầu xác thực mới.

1. Người dùng chọn đổi email khôi phục. RP xác định policy yêu cầu xác thực lại ngay.
2. RP tạo transaction mới và gửi authorization request với `max_age=0`, state, nonce và PKCE challenge.
3. OP kiểm tra phiên SSO. Vì `max_age=0`, OP yêu cầu người dùng xác thực lại thay vì chỉ dựa vào phiên cũ.
4. OP trả authorization code. RP kiểm tra state/session/issuer, đổi code bằng PKCE verifier và xác minh ID Token.
5. RP kiểm tra `auth_time` có mặt, hợp lệ và không ở tương lai; kiểm tra freshness theo transaction. Nếu policy còn yêu cầu mức xác thực mạnh, RP kiểm tra thêm `acr`/`amr` theo hợp đồng với OP.
6. Nếu mọi kiểm tra đạt, RP cho phép người dùng tiếp tục đổi email và gửi thông báo đến các kênh liên hệ liên quan. Nếu `auth_time` thiếu/quá cũ hoặc ACR không đạt, RP từ chối thao tác và yêu cầu quy trình xác thực phù hợp.

Nếu ứng dụng chỉ kiểm tra `iat`, token mới được phát hành dựa trên phiên SSO cũ có thể bị nhầm là một lần xác thực mới. Kiểm tra `auth_time` giúp phát hiện đúng tình huống này.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Dùng `iat` thay `auth_time` | Token vừa phát hành có thể bị hiểu nhầm là người dùng vừa xác thực | Đo freshness bằng `auth_time`; dùng `iat` cho thời điểm phát hành token. |
| Gửi `max_age` nhưng không kiểm tra `auth_time` | RP không tự xác nhận OP đã đáp ứng ngưỡng freshness | Bắt buộc claim `auth_time` khi có `max_age`; so sánh với giá trị đã lưu trong transaction. |
| Chấp nhận ID Token thiếu `auth_time` khi đã yêu cầu `max_age` | Bỏ qua điều kiện xác minh OIDC | Từ chối response và ghi nhận lỗi giao thức. |
| Tin `auth_time` trước khi xác minh chữ ký/issuer | Claim giả có thể làm vượt chính sách freshness | Xác minh ID Token đầy đủ trước khi đọc claim. |
| Không kiểm tra timestamp tương lai | Giá trị bất thường có thể làm sai phép tính freshness | Kiểm tra NumericDate, clock skew và đồng bộ đồng hồ. |
| Dùng `max_age` như bằng chứng MFA | Lần xác thực mới có thể chỉ dùng một yếu tố yếu | Kết hợp `acr`/`amr` và policy assurance khi cần. |
| Lặp silent request sau `login_required` | Redirect loop và trải nghiệm không thể hoàn tất | Chuyển sang interactive login với transaction mới. |
| Tin phiên RP còn sống đồng nghĩa OP authentication còn mới | Thao tác nhạy cảm có thể dựa trên lần xác thực cũ | Áp dụng freshness riêng cho hành động có rủi ro. |
| Cho phép thao tác trước khi reauthentication hoàn tất | Kẻ tấn công có thể lợi dụng trạng thái chờ | Giữ hành động ở trạng thái pending; chỉ thực hiện sau khi xác minh đạt. |

## Nguyên tắc ghi nhớ

- `max_age` là số giây tối đa kể từ lần xác thực tại OP mà RP chấp nhận; `max_age=0` yêu cầu xác thực lại ngay.
- Khi có `max_age`, ID Token phải chứa `auth_time`; RP xác minh chữ ký và claim chuẩn rồi mới kiểm tra freshness.
- `auth_time` là thời điểm xác thực người dùng; `iat` là thời điểm phát hành ID Token. Refresh token hoặc SSO có thể tạo token mới mà không làm lần xác thực trở nên mới hơn.
- Lưu `max_age` trong transaction trước redirect và so sánh `auth_time` với chính sách đã yêu cầu, có xét clock skew hợp lý.
- Freshness khác idle timeout, absolute session lifetime và token expiry; cần quản lý độc lập.
- `max_age` không chứng minh MFA hoặc mức assurance. Dùng `acr_values`, kiểm tra `acr` và semantics `amr` khi policy yêu cầu xác thực mạnh.
- Nếu silent authentication không đáp ứng freshness, xử lý callback lỗi và chuyển sang interactive login; không lặp vô hạn hoặc bỏ qua kiểm tra.
