# `login_required`, `consent_required` và `interaction_required`

Khi ứng dụng dùng OpenID Connect để đăng nhập không tương tác, nó có thể gửi authorization request với `prompt=none`. Yêu cầu này nói với OpenID Provider (OP) rằng không được hiển thị giao diện đăng nhập, consent hoặc màn hình tương tác cho người dùng. OP chỉ có thể trả kết quả ngay nếu trạng thái phiên, consent và các điều kiện xác thực đã đáp ứng. Nếu cần người dùng tương tác, OP trả lỗi như `login_required`, `consent_required` hoặc `interaction_required`.

Ba lỗi này không đồng nghĩa nhau. `login_required` thường cho biết OP không có phiên đăng nhập phù hợp hoặc mức độ mới của xác thực không đạt yêu cầu. `consent_required` cho biết cần sự chấp thuận của người dùng cho quyền được yêu cầu. `interaction_required` là trường hợp tổng quát hơn: OP cần một tương tác khác để hoàn thành yêu cầu, chẳng hạn xử lý policy, chọn phương thức xác thực hoặc step-up. Ứng dụng phải chuyển sang luồng tương tác phù hợp, giữ nguyên ràng buộc `state`/transaction và tránh lặp lại cùng một silent request vô hạn.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho web, mobile và dịch vụ. Nội dung là hướng dẫn chẩn đoán giao thức và vận hành tổng quát; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## 1. Hiểu vai trò của `prompt=none`

`prompt` là tham số authorization request của OpenID Connect dùng để điều khiển cách OP tương tác với End-User. Với `prompt=none`, client yêu cầu OP xử lý yêu cầu mà không hiển thị UI. OP có thể dùng phiên SSO đang tồn tại, consent đã lưu và authentication context hiện có để trả kết quả.

`prompt=none` không có nghĩa “bắt buộc đăng nhập thành công âm thầm”. Nó có nghĩa “không yêu cầu OP hiển thị tương tác”. Nếu không thể hoàn tất theo điều kiện này, OP phải trả lỗi phù hợp thay vì tự hiển thị màn hình đăng nhập/consent.

Các điều kiện có thể khiến silent request thất bại:

- Người dùng chưa đăng nhập tại OP hoặc phiên OP đã hết hạn.
- Cookie/phiên SSO của OP không được browser gửi trong ngữ cảnh hiện tại.
- Ứng dụng yêu cầu xác thực mới hơn mức OP session hiện có, ví dụ `max_age` đã vượt quá.
- Người dùng chưa consent cho scope hoặc resource được yêu cầu.
- Policy yêu cầu MFA, step-up, chọn tài khoản hoặc thao tác xác nhận.
- OP không thể hoàn tất yêu cầu mà không tương tác.

Silent authentication chỉ là cách kiểm tra xem điều kiện hiện tại có đủ hay không. Nó không thay thế luồng đăng nhập tương tác, không chứng minh access token còn hiệu lực và không tự cấp thêm quyền.

## 2. Phân biệt ba lỗi

| Lỗi | Ý nghĩa chính | Nguyên nhân điển hình | Hành động phù hợp |
|---|---|---|---|
| `login_required` | Cần xác thực người dùng | Không có phiên OP hợp lệ; phiên hết hạn; `max_age` yêu cầu xác thực mới; phiên không đáp ứng yêu cầu xác thực. | Chuyển người dùng đến luồng đăng nhập tương tác; sau đó kiểm tra lại transaction. |
| `consent_required` | Cần consent của người dùng | Scope/resource/authorization details chưa được consent hoặc consent cũ không còn áp dụng. | Khởi tạo request tương tác cho consent; giải thích quyền cần cấp và tuân thủ policy. |
| `interaction_required` | Cần một tương tác khác | Policy yêu cầu MFA/step-up, chọn tài khoản, xác nhận hoặc bước tương tác khác ngoài đăng nhập/consent cơ bản. | Dùng luồng tương tác theo policy OP; có thể yêu cầu step-up hoặc chọn tài khoản. |

Không nên suy luận nguyên nhân chi tiết chỉ từ tên lỗi. Provider có thể dùng `error_description` hoặc mã phụ riêng, nhưng client không nên phụ thuộc vào chuỗi mô tả tự do để quyết định quyền. Dùng error code chuẩn, tài liệu provider và telemetry đã được làm sạch.

## 3. Luồng silent authentication thành công và thất bại

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant App as Ứng dụng
    participant OP as OpenID Provider
    App->>OP: Authorization request với prompt=none
    OP->>OP: Kiểm tra phiên, consent và policy
    alt Điều kiện đã đáp ứng
        OP-->>App: Authorization response thành công
        App->>App: Kiểm tra state và tiếp tục code exchange
    else Cần đăng nhập
        OP-->>App: error=login_required
        App->>App: Giữ transaction hợp lệ, chuyển sang login tương tác
    else Cần consent
        OP-->>App: error=consent_required
        App->>App: Chuyển sang consent tương tác
    else Cần tương tác khác
        OP-->>App: error=interaction_required
        App->>App: Chuyển sang bước tương tác/step-up phù hợp
    end
```

Authorization response lỗi vẫn là response của một giao dịch OAuth/OIDC. Client cần kiểm tra `state` và các ràng buộc transaction tương ứng trước khi xử lý lỗi. Không bỏ qua state chỉ vì response không chứa authorization code.

## 4. Chẩn đoán `login_required`

### 4.1 Không có phiên OP

Người dùng có thể đã đăng nhập vào ứng dụng RP nhưng chưa đăng nhập tại OP. Phiên ứng dụng và phiên SSO của OP là hai phiên khác nhau. Việc RP còn session cookie không chứng minh OP còn session.

Kiểm tra:

- Người dùng đã đăng nhập ở OP trong browser/profile hiện tại chưa?
- OP session đã hết idle timeout hoặc absolute timeout chưa?
- Người dùng đã logout khỏi OP hoặc tài khoản bị vô hiệu hóa chưa?
- Silent request có đang chạy trong browser profile, tab hoặc embedded context khác không?
- OP có session policy riêng theo client, tenant hoặc authentication context không?

Nếu OP không có phiên hợp lệ, hành động đúng là đưa người dùng qua authorization request tương tác. Không tự tạo danh tính từ email, cache UI hoặc session cũ của RP.

### 4.2 Cookie OP bị chặn trong ngữ cảnh cross-site

Một SPA có thể cố kiểm tra SSO bằng iframe ẩn trỏ đến OP. Khi OP nằm ở third-party context, browser có thể chặn hoặc phân vùng cookie. Khi đó OP không nhận được cookie SSO và trả `login_required`, dù người dùng vẫn đang đăng nhập OP trong tab top-level.

Kiểm tra:

- Silent request chạy trong iframe hay top-level navigation?
- Cookie OP có `SameSite`, `Secure`, domain và expiry phù hợp không?
- Browser có chặn third-party cookies hoặc áp dụng storage partitioning không?
- Có thay đổi browser policy, privacy mode hoặc extension chặn cookie không?
- RP có phụ thuộc vào hidden iframe để duy trì phiên mà không có fallback tương tác không?

Không khuyến khích hạ chính sách cookie toàn cục hoặc yêu cầu người dùng bật third-party cookies như cách sửa mặc định. Ưu tiên luồng top-level redirect, BFF và các cơ chế phiên được provider hỗ trợ. Silent SSO trong iframe là mô hình có giới hạn và phụ thuộc browser.

### 4.3 `max_age` yêu cầu xác thực mới

OIDC `max_age` giới hạn tuổi của lần xác thực người dùng. Nếu thời điểm xác thực (`auth_time`) quá cũ so với yêu cầu, OP có thể trả `login_required` khi request dùng `prompt=none`, vì không thể hiển thị bước xác thực lại.

Kiểm tra:

- Request có gửi `max_age` không và giá trị có phù hợp nghiệp vụ không?
- ID token có claim `auth_time` khi request yêu cầu không?
- Thời gian hệ thống và clock skew có hợp lý không?
- Ứng dụng có đang dùng `max_age=0` ngoài ý muốn, khiến mỗi lần silent request đều yêu cầu xác thực mới không?

Nếu nghiệp vụ cần reauthentication, chuyển người dùng sang luồng tương tác. Không bỏ qua `max_age` hoặc giả định phiên RP hiện tại đủ thay thế lần xác thực mới tại OP.

## 5. Chẩn đoán `consent_required`

Consent là sự chấp thuận của End-User đối với quyền mà client yêu cầu, theo policy của OP. Silent request không thể hiển thị consent screen. Nếu consent cần thiết chưa có hoặc không còn hợp lệ, OP có thể trả `consent_required`.

Nguyên nhân thường gặp:

- Client mới yêu cầu scope chưa được consent.
- Client thêm resource/audience hoặc quyền chi tiết mới.
- Consent cũ bị thu hồi, hết hạn hoặc policy yêu cầu consent lại.
- Người dùng đăng nhập bằng tài khoản khác không có grant tương ứng.
- Client registration hoặc policy tenant thay đổi.
- OP không cho phép consent được suy ra từ lần đăng nhập trước.

### Cách xử lý

1. Kiểm tra scope/resource thực sự cần cho tính năng hiện tại.
2. Không tự động yêu cầu toàn bộ scope của ứng dụng nếu chỉ một tính năng cần thêm quyền.
3. Chuyển sang authorization request tương tác theo provider policy để người dùng xem và quyết định consent.
4. Giải thích rõ quyền mới và mục đích sử dụng; không che giấu quyền nhạy cảm.
5. Sau consent, xử lý callback mới như một transaction riêng và xác minh đầy đủ.
6. Nếu người dùng từ chối, giữ trạng thái ứng dụng phù hợp và không lặp consent prompt liên tục.

Không xử lý `consent_required` bằng cách bỏ scope validation ở Resource Server, dùng token cũ có quyền khác hoặc tự gán consent trong local database.

## 6. Chẩn đoán `interaction_required`

`interaction_required` bao quát trường hợp OP cần tương tác không thể thực hiện trong silent request. Một số tình huống:

- Policy yêu cầu MFA hoặc step-up authentication.
- Người dùng cần chọn một tài khoản trong nhiều tài khoản đang đăng nhập.
- OP yêu cầu xác nhận lại điều kiện sử dụng hoặc thông tin bảo mật.
- Risk engine yêu cầu xác minh bổ sung.
- `acr_values` hoặc `claims` request yêu cầu authentication context mà phiên hiện tại không đáp ứng.
- OP cần tương tác theo policy tổ chức hoặc theo phương thức xác thực được chọn.

### Hành động phù hợp

- Đọc yêu cầu authentication context mà client đã gửi, ví dụ `acr_values` hoặc `claims`.
- Chuyển người dùng sang authorization request tương tác để OP thực hiện MFA/step-up hoặc chọn tài khoản.
- Khi quay lại, xác minh ID token và các claim authentication context theo policy, chẳng hạn `acr`, `amr`, `auth_time`.
- Nếu OP không thể đáp ứng context yêu cầu, từ chối thao tác nhạy cảm và giải thích người dùng cần phương thức xác thực nào.

Không chỉ dựa vào việc có ID token để kết luận step-up đã đạt. Phải kiểm tra claim/context theo thỏa thuận với OP; giá trị `acr` và `amr` có semantics phụ thuộc issuer/policy.

## 7. Chọn `prompt` phù hợp khi chuyển sang tương tác

Sau lỗi silent request, client có thể khởi tạo authorization request tương tác với `prompt` phù hợp. Không nên thêm tất cả giá trị `prompt` theo kiểu thử lần lượt.

| Giá trị | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| `prompt=login` | Yêu cầu OP thực hiện đăng nhập lại | Khi cần reauthentication hoặc xử lý `login_required`; vẫn phải kiểm tra `auth_time`/policy. |
| `prompt=consent` | Yêu cầu OP hiển thị consent | Khi cần consent rõ ràng hoặc xử lý `consent_required`, theo policy OP. |
| `prompt=select_account` | Yêu cầu người dùng chọn tài khoản | Khi có nhiều tài khoản và cần xác nhận account context. |
| Không gửi `prompt` | OP xử lý theo mặc định và session/consent policy | Khi không cần ép hành vi tương tác cụ thể. |

`prompt=login` không bảo đảm MFA; nếu cần mức xác thực cao hơn, dùng authentication context/step-up theo profile provider. `prompt=consent` không nên được dùng thường xuyên nếu không có nhu cầu, vì có thể tạo consent fatigue. `prompt=select_account` cần được hỗ trợ bởi OP.

## 8. Xử lý lỗi mà không tạo vòng lặp redirect

Một lỗi phổ biến là ứng dụng nhận `login_required`, tự gửi lại đúng `prompt=none`, rồi lại nhận lỗi và lặp vô hạn. Điều này làm tăng tải OP, tạo trải nghiệm xấu và có thể gây rate limit.

Thiết kế nên:

1. Mỗi silent attempt có transaction ID và số lần thử được giới hạn.
2. Nếu nhận `login_required`, chuyển sang interactive login một lần hoặc hỏi người dùng.
3. Nếu nhận `consent_required`, yêu cầu consent tương tác đúng scope cần thiết.
4. Nếu nhận `interaction_required`, chuyển sang flow step-up/selection phù hợp.
5. Sau khi người dùng hủy hoặc từ chối, lưu kết quả để không tự động hỏi lại liên tục.
6. Chỉ thử silent request mới sau khi trạng thái session/consent thay đổi có căn cứ.
7. Dùng backoff/rate limit cho các lần thử lại có thể xảy ra do nhiều tab hoặc component.

Ví dụ pseudocode:

```text
handleSilentAuthorizationResponse(response, transaction):
    validateStateAndConsumeTransaction(response.state, transaction)

    switch response.error:
        case "login_required":
            markSilentUnavailable("login")
            offerInteractiveLogin(prompt="login")
        case "consent_required":
            markSilentUnavailable("consent")
            offerInteractiveConsent(requiredScopes=transaction.scopes)
        case "interaction_required":
            markSilentUnavailable("interaction")
            startProviderSpecificStepUpOrAccountSelection()
        default:
            handleOtherProtocolError(response.error)
```

Đây là pseudocode khái niệm. Error response phải được xử lý theo giao thức và provider contract; không dùng `error_description` làm lệnh hoặc điều kiện cấp quyền. Nếu response có `state`, phải xác minh nó trước khi tin mã lỗi.

## 9. Giữ nguyên correlation và PKCE khi chuyển từ silent sang interactive

Khi silent request thất bại, không tái sử dụng tùy tiện authorization transaction cũ. Một lần interactive login/consent mới nên có transaction mới với:

- `state` mới, ngẫu nhiên và gắn với browser session.
- PKCE verifier/challenge mới cho authorization code transaction mới.
- `nonce` mới nếu request OIDC mới yêu cầu authentication.
- Issuer, redirect URI, client ID và response mode đã được xác định.
- Scope/resource tối thiểu cần cho lần tương tác.
- Transaction TTL và trạng thái one-time.

Không tái sử dụng code verifier sau khi code đã bị tiêu thụ hoặc giao dịch đã hết hạn. Không chuyển `state` cũ sang một request mới chỉ để làm callback “khớp”.

Nếu OP trả lỗi từ một transaction `prompt=none`, client cần xác minh state của lỗi response rồi kết thúc transaction đó. Interactive transaction sau đó là giao dịch mới; giữ liên kết UX bằng correlation ID nội bộ, không dùng lại state như credential.

## 10. Session OP và session RP không đồng nhất

Ứng dụng có thể còn phiên local trong khi OP session đã hết hạn; hoặc OP session còn nhưng phiên local của RP đã hết hạn. Silent request kiểm tra khả năng OP xử lý một authentication request, không phải kiểm tra trực tiếp cookie/session của RP.

| Trạng thái RP | Trạng thái OP | Kết quả có thể xảy ra |
|---|---|---|
| RP session còn | OP session còn | Silent request có thể thành công nếu consent/authentication context phù hợp và browser gửi được cookie OP. |
| RP session còn | OP session hết hạn | `login_required`; RP có thể cần interactive login hoặc reauthentication. |
| RP session hết hạn | OP session còn | User có thể đăng nhập lại nhanh qua SSO nếu silent/top-level flow được hỗ trợ. |
| RP session hết hạn | OP session hết hạn | Cần interactive login đầy đủ. |
| RP session còn | Consent thiếu | `consent_required` dù OP session còn. |
| RP session còn | Step-up chưa đạt | `interaction_required` hoặc lỗi theo provider policy. |

Không dùng sự tồn tại của RP session để bỏ qua kiểm tra token hoặc authentication context. Cũng không coi OP SSO session là bằng chứng rằng local session của ứng dụng vẫn hợp lệ.

## 11. Third-party cookie restrictions và silent SSO

Silent SSO trong iframe từng được dùng để kiểm tra OP session mà không điều hướng top-level. Tuy nhiên, browser privacy controls có thể chặn third-party cookies, phân vùng storage hoặc giới hạn tracking. Điều này khiến iframe không gửi được cookie OP và làm silent authentication thất bại.

Khi lỗi chỉ xuất hiện trên một số browser:

- So sánh top-level navigation với iframe silent request.
- Kiểm tra browser version, privacy mode và third-party cookie policy.
- Kiểm tra OP cookie và storage partitioning behavior.
- Xem provider có hỗ trợ cơ chế session management/front-channel/back-channel logout hoặc refresh strategy phù hợp không.
- Đánh giá BFF và top-level redirect thay vì dựa vào iframe hidden.

Không giả định `SameSite=None; Secure` sẽ luôn khắc phục third-party cookie blocking; browser có thể chặn hoặc partition cookie theo chính sách riêng. Không yêu cầu người dùng tắt bảo vệ quyền riêng tư như cách sửa sản phẩm mặc định.

## 12. Phân biệt lỗi đăng nhập với lỗi token/API

`login_required`, `consent_required` và `interaction_required` là lỗi ở authorization/authentication interaction. Chúng không đồng nghĩa với `401 invalid_token` hoặc `403 insufficient_scope` từ Resource Server.

| Lỗi | Lớp | Hướng xử lý |
|---|---|---|
| `login_required` | OIDC authorization request | Tương tác đăng nhập/reauthentication. |
| `consent_required` | OIDC authorization request | Consent tương tác cho quyền cần thiết. |
| `interaction_required` | OIDC authorization request | Step-up, chọn tài khoản hoặc tương tác theo policy. |
| `invalid_grant` | Token endpoint | Kiểm tra authorization code/refresh token, expiry, rotation, client binding; không retry mù quáng. |
| `invalid_token` / HTTP 401 | Resource Server | Kiểm tra access token, issuer, audience, signature, expiry và token profile. |
| `insufficient_scope` / HTTP 403 | Resource Server | Quyền hiện có không đủ; cần authorization/consent phù hợp nếu nghiệp vụ cho phép. |

Không gọi login lại chỉ vì API trả `403`; điều đó có thể gây consent loop. Không refresh token chỉ để xử lý `login_required` nếu vấn đề thực sự là OP session hoặc yêu cầu reauthentication. Refresh token cấp access token mới theo grant, nhưng không nhất thiết chứng minh người dùng vừa xác thực lại.

## 13. `max_age`, `auth_time` và step-up

Khi ứng dụng cần xác thực gần đây, nó có thể gửi `max_age`. Nếu OP hoàn tất authentication, ID token có thể chứa `auth_time` để chỉ thời điểm người dùng thực sự xác thực.

Client cần:

- Gửi `max_age` theo yêu cầu nghiệp vụ, tránh giá trị quá nghiêm ngặt không cần thiết.
- Xác minh ID token trước khi đọc `auth_time`.
- Kiểm tra thời điểm theo clock policy và semantics của OP.
- Nếu cần assurance level, yêu cầu `acr_values` hoặc `claims` theo profile provider và kiểm tra `acr`/`amr` được trả về.
- Không suy ra MFA chỉ từ việc có `amr` hoặc một giá trị `acr` chưa được định nghĩa trong hợp đồng với OP.

Nếu `prompt=none` kết hợp với `max_age` khiến OP phải xác thực lại, OP không thể hiển thị tương tác và có thể trả `login_required`. Hãy chuyển sang interactive step-up/re-authentication. Không tự bỏ `max_age` rồi tiếp tục thao tác nhạy cảm như thể yêu cầu ban đầu đã được đáp ứng.

## 14. Consent và scope tối thiểu

`consent_required` có thể chỉ ra client đang yêu cầu quyền mới hoặc quyền mà OP cần xin lại. Trước khi chuyển người dùng sang consent, kiểm tra ứng dụng có yêu cầu quá nhiều scope không.

Thực hành tốt:

- Dùng scope tối thiểu cho tính năng hiện tại.
- Tách quyền cơ bản khỏi quyền nhạy cảm hoặc ít dùng.
- Dùng incremental authorization khi cần thêm quyền ở một bước sau, nếu provider hỗ trợ.
- Giải thích rõ lý do và dữ liệu sẽ được truy cập.
- Tôn trọng từ chối consent; không lặp prompt liên tục.
- Không dùng email/claim UI để suy ra consent đã được cấp.
- Resource Server vẫn kiểm tra scope/permission trong access token và authorization policy.

Consent tại OP và authorization nội bộ của ứng dụng là hai lớp khác nhau. Người dùng có thể consent một scope nhưng local policy/tenant membership vẫn không cho phép truy cập một tài nguyên cụ thể.

## 15. Logout và thay đổi session

Sau logout, RP session có thể đã kết thúc trong khi OP session còn, hoặc ngược lại. Vì vậy, một silent request tiếp theo có thể thành công qua SSO dù người dùng vừa logout khỏi một ứng dụng, tùy logout flow và OP policy.

Chẩn đoán cần phân biệt:

- Local RP logout: vô hiệu hóa session ứng dụng và xóa cookie.
- OP logout: kết thúc phiên tại Identity Provider.
- RP-initiated logout: client chuyển người dùng đến OP logout endpoint theo OIDC RP-Initiated Logout.
- Front-channel/back-channel logout: thông báo phiên cần kết thúc theo profile provider hỗ trợ.
- Token revocation: thu hồi refresh token/access token theo semantics; không đồng nghĩa browser cookie/session tự biến mất.

Nếu sản phẩm yêu cầu logout khỏi toàn bộ SSO, cần cấu hình đúng OP logout và xử lý callback/logout token. Không suy ra OP session đã kết thúc chỉ vì RP xóa cookie local.

## 16. Ma trận chẩn đoán nhanh

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| `login_required` ngay sau khi mở app | OP session, cookie, browser context, `max_age` | Interactive login/reauthentication; kiểm tra SSO policy. |
| `login_required` chỉ trong iframe | Third-party cookies, storage partitioning | Chuyển top-level flow/BFF hoặc cơ chế provider hỗ trợ. |
| `login_required` sau một khoảng thời gian cố định | Idle/absolute timeout OP, `max_age` | Điều chỉnh policy nếu phù hợp hoặc yêu cầu reauth. |
| `consent_required` sau khi thêm feature | Scope/resource/authorization details mới | Consent tương tác cho quyền tối thiểu. |
| `consent_required` với user mới | Consent chưa có cho subject/client | Hiển thị consent theo provider policy. |
| `interaction_required` khi thao tác nhạy cảm | MFA/step-up/ACR/AMR policy | Chuyển step-up và kiểm tra assurance claim. |
| `interaction_required` với nhiều tài khoản | Account selection | Yêu cầu chọn tài khoản tương tác. |
| Silent request lặp vô hạn | Retry/redirect loop, thiếu state machine | Giới hạn attempt và chuyển interactive một lần. |
| Chỉ một browser bị lỗi | Cookie/privacy policy/response mode | Kiểm thử browser cụ thể; không tắt bảo vệ toàn cục. |
| API 403 nhưng app lại login liên tục | Nhầm authorization failure với login error | Kiểm tra scope và resource policy; không ép login nếu không cần. |

## 17. Logging và telemetry an toàn

Ghi lại giai đoạn và mã lỗi để phân biệt lỗi provider, browser và ứng dụng:

```json
{
  "event": "oidc_silent_auth_failed",
  "request_id": "req-73ac",
  "transaction_ref": "tx-2b19",
  "issuer_alias": "corp-idp",
  "client_id": "web-portal",
  "prompt": "none",
  "error_code": "login_required",
  "response_mode": "query",
  "browser_family": "supported-browser-family",
  "stage": "authorization_response",
  "timestamp": "2026-12-04T09:12:00Z"
}
```

Nên theo dõi:

- Tỷ lệ silent success/failure theo issuer, client và browser.
- Phân bố `login_required`, `consent_required`, `interaction_required`.
- Số lần silent attempt trên mỗi user/session và số redirect trung bình.
- Tỷ lệ lỗi theo response mode, iframe/top-level và cookie policy.
- Tỷ lệ interactive fallback thành công hoặc bị người dùng hủy.
- `max_age`, step-up và consent flow outcomes ở mức không nhạy cảm.

Không log raw authorization response, code, state, nonce, access token, refresh token, ID token, cookie hoặc `error_description` chưa được làm sạch. Dùng transaction reference nội bộ và reason code chuẩn hóa.

## 18. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| OP session còn, consent đủ, `prompt=none` | Silent request có thể thành công; client xác minh state và response. |
| OP session không tồn tại | OP trả `login_required`; client chuyển interactive login. |
| OP session hết hạn | Không tạo session mới từ silent response lỗi; yêu cầu login tương tác. |
| Consent chưa được cấp | `consent_required`; client yêu cầu consent tương tác, scope tối thiểu. |
| Người dùng từ chối consent | Dừng tính năng cần quyền; không lặp prompt tự động. |
| Policy yêu cầu MFA/step-up | `interaction_required` hoặc flow provider tương ứng; interactive step-up. |
| `max_age` vượt ngưỡng | Reauthentication theo policy; xác minh `auth_time` sau khi hoàn tất. |
| Cookie OP bị chặn trong iframe | Silent flow thất bại có kiểm soát; fallback top-level/BFF. |
| Callback lỗi có state hợp lệ | Xử lý đúng error code sau khi xác minh transaction. |
| Callback lỗi thiếu/sai state | Từ chối response; không dùng error code để bỏ correlation. |
| Silent request lỗi bị retry nhiều lần | Retry/redirect limit ngăn loop và provider request storm. |
| API trả 403 insufficient scope | Không tự động lặp login; xử lý quyền/consent riêng nếu phù hợp. |
| Refresh token còn hiệu lực nhưng OP session hết hạn | Không giả định refresh token chứng minh reauthentication; áp dụng policy `max_age`/step-up. |
| Logout local nhưng OP session còn | Hành vi SSO tiếp theo đúng logout policy đã định nghĩa. |
| Browser privacy mode khác nhau | Có fallback rõ ràng, không yêu cầu tắt bảo vệ privacy. |

## 19. Checklist xử lý sự cố

- [ ] Xác định request có dùng `prompt=none` hay không.
- [ ] Phân biệt `login_required`, `consent_required` và `interaction_required`.
- [ ] Xác minh `state` của success/error response trước khi xử lý.
- [ ] Kiểm tra OP session và RP session là hai phiên riêng.
- [ ] Kiểm tra cookie/SameSite/third-party cookie/storage partitioning và response mode.
- [ ] Kiểm tra `max_age`, `auth_time`, `acr_values`, `claims` và step-up policy.
- [ ] Kiểm tra scope/resource/consent tối thiểu.
- [ ] Chuyển interactive login/consent/step-up phù hợp, không retry cùng silent request vô hạn.
- [ ] Tạo transaction mới với state/PKCE/nonce mới cho lần interactive flow mới.
- [ ] Không bỏ validation, không dùng email/claim chưa xác minh và không tạo session từ error response.
- [ ] Phân biệt lỗi authorization interaction với `invalid_grant`, `invalid_token`, `401` và `403`.
- [ ] Ghi telemetry an toàn, không log token/code/state/nonce/cookie.
- [ ] Kiểm thử browser, iframe, top-level redirect, nhiều tab và logout lifecycle.

## 20. Ghi nhớ

`prompt=none` yêu cầu OP không hiển thị UI; nếu không thể hoàn tất âm thầm, OP trả lỗi. `login_required` thường cần đăng nhập hoặc xác thực lại; `consent_required` cần người dùng chấp thuận quyền; `interaction_required` cần một tương tác khác như MFA, step-up hoặc chọn tài khoản. Kiểm tra state ngay cả trên error response. Phân biệt phiên RP với phiên OP, và lưu ý third-party cookie restrictions có thể làm silent iframe SSO thất bại. `max_age` có thể khiến OP yêu cầu xác thực mới; sau interactive flow phải kiểm tra `auth_time` và assurance claims theo policy. Không lặp `prompt=none` vô hạn, không bỏ state/nonce, không dùng refresh token thay cho reauthentication và không biến lỗi API 401/403 thành login loop. Khi silent flow không đáp ứng điều kiện, chuyển sang interactive flow phù hợp với transaction mới và quyền tối thiểu.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — Authentication Request, `prompt`, `max_age`, `auth_time` và Authentication Error Response.
- OpenID Connect Session Management 1.0 — Session state và silent authentication considerations.
- OpenID Connect RP-Initiated Logout 1.0 — RP-initiated logout.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, authorization error response và scope.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP Cheat Sheet Series — Authentication, Session Management và OAuth 2.0 Cheat Sheet.
