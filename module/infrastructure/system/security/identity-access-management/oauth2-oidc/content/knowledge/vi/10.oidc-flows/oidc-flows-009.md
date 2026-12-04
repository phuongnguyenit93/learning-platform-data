# Lỗi tương tác bắt buộc khi không thể đăng nhập im lặng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Luồng OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật dùng chung, áp dụng ở mức giao thức cho web, SPA, mobile, desktop và dịch vụ. Bài học không đưa nội dung chỉ dành riêng cho Java, Spring hoặc Spring Security.

OpenID Connect cho phép client thử xác thực người dùng mà không hiển thị giao diện đăng nhập bằng cách gửi tham số `prompt=none` đến authorization endpoint. Cách này thường được gọi là **silent authentication**. Nó chỉ thành công khi OpenID Provider (OP) có thể hoàn tất yêu cầu dựa trên trạng thái phiên và consent hiện có, đồng thời không cần người dùng tương tác.

Nếu OP cần người dùng đăng nhập, chọn tài khoản, chấp thuận consent hoặc thực hiện bước xác minh bổ sung, OP không được tự hiển thị giao diện khi nhận `prompt=none`. Thay vào đó, OP trả về lỗi như `login_required`, `interaction_required`, `consent_required` hoặc `account_selection_required`. Client phải hiểu đây là tín hiệu cần chuyển sang luồng tương tác phù hợp, hoặc dừng nếu người dùng/chính sách đã từ chối.

Sau bài học, người học có thể:

- Giải thích mục đích và giới hạn của `prompt=none`.
- Phân biệt `login_required`, `interaction_required`, `consent_required` và `account_selection_required`.
- Xác minh callback lỗi bằng state và issuer trước khi xử lý.
- Chuyển từ silent authentication sang đăng nhập tương tác mà không tạo vòng lặp redirect.
- Xử lý sự khác nhau giữa phiên tại OP và phiên cục bộ của ứng dụng.
- Thiết kế fallback phù hợp với trình duyệt, SPA, web có backend và ứng dụng native.

## Silent authentication và `prompt=none`

Trong OIDC, tham số `prompt` điều khiển việc OP có được yêu cầu tương tác với người dùng hay không. Giá trị `none` có nghĩa OP phải xử lý yêu cầu mà không hiển thị giao diện đăng nhập, consent hoặc chọn tài khoản. Nếu không thể hoàn tất theo điều kiện này, OP trả lỗi về client.

`none` không được kết hợp với các giá trị `prompt` yêu cầu tương tác khác trong cùng một yêu cầu. Nếu client cần đăng nhập lại, hiển thị consent hoặc chọn tài khoản, client phải khởi tạo một authorization request tương tác mới với giá trị `prompt` phù hợp.

Một authorization request OIDC dùng Authorization Code flow có thể trông như sau:

```http
GET {authorization_endpoint}?
  response_type=code&
  client_id=web-client-123&
  redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&
  scope=openid%20profile&
  prompt=none&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={base64url-sha256-of-verifier}&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

Yêu cầu này vẫn phải tuân thủ các quy tắc OAuth/OIDC thông thường: client đăng ký redirect URI, tạo state/nonce riêng cho transaction, dùng PKCE phù hợp, gửi yêu cầu đến issuer đã tin cậy và xác minh token nếu thành công. `prompt=none` chỉ thay đổi điều kiện tương tác; nó không bỏ qua xác minh token, consent đã được yêu cầu hoặc các chính sách bảo mật của OP.

Silent authentication thường được dùng để kiểm tra xem người dùng còn phiên SSO tại OP hay không, hoặc lấy kết quả xác thực mới khi RP cần. Nó không phải một cơ chế giữ phiên vô hạn, không thay thế refresh token và không đảm bảo trình duyệt sẽ gửi cookie của OP trong mọi ngữ cảnh.

## Vì sao silent authentication có thể thất bại?

OP chỉ có thể hoàn tất yêu cầu `prompt=none` khi không cần tương tác. Một số tình huống khiến yêu cầu không thể hoàn tất:

- Người dùng chưa đăng nhập tại OP, đã đăng xuất hoặc phiên SSO đã hết hạn.
- OP không thể xác định tài khoản phù hợp nếu có nhiều tài khoản và không có đủ thông tin để chọn.
- Client yêu cầu scope/claim cần consent mới mà người dùng chưa cấp.
- Chính sách xác thực yêu cầu đăng nhập lại, MFA hoặc bước xác minh tăng cường.
- Yêu cầu có `max_age` và thời điểm xác thực gần nhất đã quá giới hạn cho phép.
- Trình duyệt chặn hoặc phân vùng cookie bên thứ ba khiến OP không đọc được cookie phiên khi yêu cầu được gửi trong iframe.
- OP không thể xử lý yêu cầu do lỗi cấu hình hoặc sự cố tạm thời.

Khi `prompt=none` được gửi, OP không được tự mở trang đăng nhập hoặc consent để giải quyết những tình huống này. OP phải trả một authorization error phù hợp để client quyết định bước tiếp theo.

## Các lỗi tương tác thường gặp

OIDC Core định nghĩa các lỗi liên quan đến việc không thể hoàn tất yêu cầu không tương tác. Các lỗi cụ thể giúp client chọn hành động phù hợp:

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý ở client |
|---|---|---|
| `login_required` | OP không có phiên đăng nhập phù hợp, hoặc cần xác thực lại theo yêu cầu như `max_age`. | Chuyển người dùng sang đăng nhập tương tác; thường bỏ `prompt=none` hoặc dùng `prompt=login` nếu cần xác thực mới. |
| `interaction_required` | OP cần một hình thức tương tác để hoàn tất yêu cầu, nhưng `prompt=none` không cho phép tương tác. | Chuyển sang luồng tương tác; giải thích bước tiếp theo nếu cần. |
| `consent_required` | Cần consent của người dùng cho client hoặc phạm vi được yêu cầu. | Hiển thị consent qua luồng tương tác, có thể dùng `prompt=consent` khi phù hợp. |
| `account_selection_required` | OP cần người dùng chọn một tài khoản nhưng không thể tự chọn trong chế độ im lặng. | Cho người dùng chọn tài khoản, có thể dùng `prompt=select_account` nếu provider hỗ trợ. |

Các lỗi này không đồng nghĩa với việc client credentials hoặc token endpoint bị lỗi. Chúng thường xuất hiện trong authorization response tại redirect URI. Client vẫn phải xác minh state và issuer trước khi tin và xử lý nội dung callback.

### Phân biệt `login_required` và `interaction_required`

Hai lỗi này có thể dẫn đến cùng một bước fallback là đưa người dùng đến OP bằng một yêu cầu tương tác, nhưng ý nghĩa không giống nhau:

- `login_required` cho biết OP không thể xác thực người dùng mà không có tương tác đăng nhập, ví dụ không có phiên OP hoặc yêu cầu xác thực đã cũ.
- `interaction_required` cho biết yêu cầu hiện tại cần một tương tác nào đó ngoài việc đăng nhập im lặng. Có thể là bước xác thực bổ sung, consent hoặc một điều kiện tương tác theo chính sách.

Khi OP có thể trả lỗi cụ thể hơn như `consent_required` hoặc `account_selection_required`, client nên dùng lỗi cụ thể đó để tạo trải nghiệm rõ ràng hơn. Không nên coi mọi lỗi là `login_required` rồi buộc người dùng nhập lại mật khẩu; nhiều trường hợp chỉ cần chọn tài khoản hoặc chấp thuận một phạm vi quyền.

### Các lỗi khác không nên xử lý như yêu cầu đăng nhập lại

Không phải mọi authorization error đều có nghĩa cần người dùng đăng nhập lại:

| Lỗi/nhóm lỗi | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `access_denied` | Người dùng hoặc chính sách từ chối yêu cầu. | Tôn trọng quyết định; thông báo tính năng không khả dụng hoặc dừng. Không tự động yêu cầu lại liên tục. |
| `invalid_request` | Yêu cầu sai tham số hoặc không hợp lệ. | Ghi nhận lỗi cấu hình, sửa yêu cầu; không lặp lại nguyên trạng. |
| `unauthorized_client` | Client không được phép dùng loại yêu cầu/grant hoặc cấu hình tương ứng. | Kiểm tra client registration và chính sách provider. |
| `temporarily_unavailable`, `server_error` | OP hoặc dịch vụ gặp lỗi tạm thời. | Hiển thị lỗi có thể thử lại, áp dụng backoff và giới hạn retry; không mặc định bắt đăng nhập lại. |

`error_description` có thể giúp chẩn đoán nhưng là dữ liệu từ authorization response. Không đưa trực tiếp vào HTML hoặc log chứa thông tin nhạy cảm; escape khi hiển thị và chỉ ghi log ở mức cần thiết.

## Luồng xử lý silent authentication

Một quy trình an toàn thường gồm các bước sau:

1. Ứng dụng xác định có lý do hợp lệ để hỏi OP hay không, chẳng hạn cần kiểm tra SSO hoặc cần xác thực lại theo chính sách. Nếu phiên ứng dụng cục bộ còn hợp lệ và không cần làm mới danh tính, không nhất thiết phải gọi silent authentication mỗi lần tải trang.
2. Client tạo transaction mới với state, nonce và PKCE verifier/challenge riêng; lưu transaction gắn với browser/session, issuer và redirect URI trước khi điều hướng.
3. Client gửi authorization request OIDC với `prompt=none`.
4. Nếu callback thành công, client kiểm tra state/session/issuer, đổi authorization code, xác minh ID token và xử lý phiên theo chính sách.
5. Nếu callback trả lỗi tương tác, client kiểm tra state/session/issuer trước, sau đó phân loại lỗi.
6. Với `login_required`, `interaction_required`, `consent_required` hoặc `account_selection_required`, client hiển thị bước tiếp theo phù hợp và khởi tạo transaction mới cho yêu cầu tương tác.
7. Với lỗi từ chối hoặc lỗi cấu hình, client dừng hoặc xử lý theo loại lỗi; không tạo vòng lặp redirect.

```mermaid
flowchart TD
    A[Ứng dụng cần kiểm tra phiên OP] --> B[Tạo transaction: state, nonce, PKCE]
    B --> C[Lưu transaction trước redirect]
    C --> D[Gửi OIDC request với prompt=none]
    D --> E[Nhận callback]
    E --> F{State, session, issuer hợp lệ?}
    F -->|Không| X[Từ chối callback và ghi nhận an toàn]
    F -->|Có| G{Có authorization code?}
    G -->|Có| H[Đổi code và xác minh ID token]
    H --> I[Hoàn tất phiên theo chính sách]
    G -->|Không, có error| J{Phân loại error}
    J -->|login_required / interaction_required| K[Yêu cầu đăng nhập tương tác]
    J -->|consent_required| L[Yêu cầu consent tương tác]
    J -->|account_selection_required| M[Cho chọn tài khoản]
    J -->|access_denied| N[Tôn trọng từ chối và dừng]
    J -->|Lỗi cấu hình / tạm thời| O[Thông báo hoặc retry có giới hạn]
    K --> P[Tạo transaction mới và redirect tương tác]
    L --> P
    M --> P
```

Transaction của yêu cầu `prompt=none` đã kết thúc sau khi callback được xử lý. Yêu cầu tương tác cần state, nonce và verifier mới; không tái sử dụng transaction hoặc verifier cũ.

## Xử lý callback lỗi an toàn

Authorization response lỗi thường chứa `error` và `state`, có thể kèm `error_description` hoặc `iss` theo khả năng provider. Client cần thực hiện kiểm tra trước khi dựa vào lỗi:

1. Nhận response tại redirect URI đã đăng ký và đúng response mode.
2. Tìm transaction đang chờ theo state trong đúng browser/session context.
3. Từ chối nếu state thiếu/không khớp, transaction hết hạn hoặc đã được tiêu thụ.
4. Xác minh issuer trong response nếu có và đối chiếu với issuer đã lưu trong transaction. Không lấy token endpoint từ dữ liệu callback không tin cậy.
5. Chỉ sau đó mới phân loại `error` và quyết định fallback.
6. Tiêu thụ transaction một lần và xóa dữ liệu tạm như verifier/nonce khi không còn cần.

Callback lỗi cũng phải được bảo vệ bằng state. Nếu client bỏ qua state chỉ vì response không có code, kẻ tấn công có thể gửi callback lỗi giả để làm sai trạng thái đăng nhập, gây gián đoạn hoặc kích hoạt vòng lặp không mong muốn.

## Chuyển sang đăng nhập tương tác

Khi silent authentication không thể hoàn tất, client nên đưa người dùng qua luồng authorization tương tác ở top-level browser hoặc user agent phù hợp. Cách fallback phụ thuộc lỗi:

- **Cần đăng nhập:** bỏ `prompt=none` để OP có thể hiển thị giao diện đăng nhập theo chính sách. Dùng `prompt=login` khi ứng dụng thực sự yêu cầu xác thực mới, chẳng hạn thao tác nhạy cảm hoặc `max_age` bắt buộc.
- **Cần consent:** yêu cầu người dùng xem và quyết định quyền. Có thể dùng `prompt=consent` nếu provider hỗ trợ và consent mới thực sự cần thiết.
- **Cần chọn tài khoản:** cho người dùng chọn tài khoản phù hợp. Có thể dùng `prompt=select_account` nếu provider hỗ trợ.
- **Cần xác thực tăng cường:** cho OP thực hiện MFA hoặc bước kiểm tra theo chính sách. Client không được tự hạ yêu cầu `acr_values`, `max_age` hoặc mức bảo đảm chỉ để silent flow thành công.

Không phải lúc nào cũng cần đặt `prompt=login`. Nếu OP chỉ cần consent hoặc chọn tài khoản, buộc người dùng nhập lại thông tin đăng nhập làm trải nghiệm kém và có thể tạo ra hành vi không đúng mục đích. Chọn prompt theo nguyên nhân lỗi và khả năng provider.

Khi chuyển sang luồng tương tác, ứng dụng nên:

- Giữ lại hành động người dùng muốn thực hiện và đường dẫn nội bộ đã được kiểm tra.
- Giải thích ngắn gọn vì sao cần đăng nhập, consent hoặc chọn tài khoản.
- Tạo state/nonce/PKCE mới và lưu transaction mới trước redirect.
- Giới hạn số lần tự động silent retry; không lặp `prompt=none` liên tục sau cùng một lỗi.
- Tôn trọng việc người dùng hủy hoặc từ chối; không tự khởi chạy lại prompt để gây áp lực.

## Phiên tại OP và phiên tại ứng dụng

Silent authentication thường dựa vào phiên đăng nhập mà OP duy trì, thường thông qua cookie trên domain của OP. Ứng dụng RP có phiên riêng của nó. Hai phiên này có thể còn/hết hạn độc lập.

| Trạng thái | Ý nghĩa | Hệ quả |
|---|---|---|
| Phiên RP còn hiệu lực, phiên OP hết hạn | Người dùng vẫn đang dùng ứng dụng nhưng không còn SSO tại OP | Không cần đăng xuất RP ngay lập tức nếu policy không yêu cầu; khi cần xác thực mới, silent request có thể trả `login_required`. |
| Phiên RP hết hạn, phiên OP còn hiệu lực | Ứng dụng cần tạo phiên mới, OP có thể xác thực im lặng | `prompt=none` có thể thành công nếu không cần consent/chọn tài khoản hay tương tác khác. |
| Cả hai phiên còn hiệu lực | Người dùng có thể đã đăng nhập ở cả RP và OP | Ứng dụng thường tiếp tục phiên RP; chỉ gọi OP khi có nhu cầu cụ thể. |
| Cả hai phiên hết hạn | Không còn phiên đăng nhập phù hợp | Chuyển người dùng sang đăng nhập tương tác. |

Không dùng silent authentication như cách gia hạn phiên vô hạn. RP vẫn phải quản lý thời hạn session, access token, refresh token, idle timeout và đăng xuất. Nếu access token hết hạn, client có thể dùng refresh token theo chính sách hoặc thực hiện authorization flow phù hợp; `prompt=none` là một yêu cầu authorization mới dựa trên phiên OP, không phải refresh token grant.

## Giới hạn của iframe và cookie bên thứ ba

Một số SPA trước đây dùng hidden iframe để gửi `prompt=none` đến OP, kiểm tra SSO mà không điều hướng trang chính. Cách này phụ thuộc vào việc trình duyệt cho phép iframe truy cập cookie của OP trong ngữ cảnh bên thứ ba.

Các trình duyệt hiện đại có thể chặn, phân vùng hoặc giới hạn third-party cookies và storage. Khi OP nằm ở origin khác với ứng dụng, iframe có thể không gửi được cookie phiên OP. Kết quả là OP không nhận ra phiên đăng nhập dù người dùng vẫn đăng nhập ở tab chính hoặc một ứng dụng khác. Silent authentication vì vậy có thể trả `login_required` hoặc không hoạt động như mong đợi.

Không nên tìm cách vượt qua chính sách bảo vệ quyền riêng tư của trình duyệt bằng fingerprinting hoặc kỹ thuật theo dõi người dùng. Thay vào đó:

- Xem silent iframe là khả năng có điều kiện, không phải bảo đảm nền tảng.
- Có fallback top-level redirect đến OP khi cần tương tác.
- Dùng BFF/backend session khi kiến trúc phù hợp để giảm phụ thuộc vào token trong browser.
- Dùng refresh token rotation và lưu trữ an toàn nếu provider/client hỗ trợ và chính sách cho phép.
- Kiểm thử trên các trình duyệt và chế độ quyền riêng tư thực tế; xử lý lỗi một cách minh bạch.

Nếu OP và RP cùng site hoặc có cơ chế phiên được provider hỗ trợ, hành vi cookie có thể khác. Không suy luận rằng mọi iframe đều thất bại hoặc mọi trình duyệt đều xử lý giống nhau; cần kiểm tra cấu hình và môi trường triển khai.

## Áp dụng theo loại ứng dụng

| Loại ứng dụng | Silent authentication và fallback | Điểm cần chú ý |
|---|---|---|
| Web có backend | Backend có thể thử authorization request `prompt=none` qua trình duyệt; nếu cần tương tác, điều hướng top-level đến OP. | Gắn transaction với session cookie; xác minh state/issuer; quản lý phiên RP độc lập với phiên OP. |
| SPA | Có thể thử silent request trong iframe nếu provider/browser hỗ trợ; khi thất bại, dùng top-level redirect. | Third-party cookie blocking có thể làm silent flow thất bại; không lặp iframe vô hạn; cân nhắc BFF. |
| Mobile/native | Có thể kiểm tra phiên provider bằng user-agent/browser session theo khả năng nền tảng; khi cần, mở system browser để tương tác. | Dùng Authorization Code + PKCE; không nhúng WebView để thu thập mật khẩu; xử lý việc người dùng đổi tài khoản hoặc hủy. |
| Desktop | Có thể dùng browser session của hệ điều hành/provider nếu luồng hỗ trợ; fallback sang system browser. | Gắn callback với transaction đang chờ, PKCE và state; không giả định mọi browser profile chia sẻ cookie. |
| Dịch vụ gọi dịch vụ | Thường không có người dùng để đăng nhập im lặng; silent OIDC không phải mô hình cấp credential workload. | Dùng Client Credentials hoặc workload identity; không giả lập người dùng hay lưu cookie người dùng trong service. |

## Tránh vòng lặp đăng nhập

Một lỗi thiết kế phổ biến là: ứng dụng gọi `prompt=none`, nhận `login_required`, lại gọi `prompt=none`, rồi tiếp tục lặp. Điều này có thể tạo redirect loop, tải nhiều request, gây trải nghiệm kém và làm khó chẩn đoán.

Client nên quản lý trạng thái fallback rõ ràng, ví dụ:

```text
SILENT_PENDING
  -> SILENT_SUCCESS
  -> INTERACTION_REQUIRED
  -> INTERACTIVE_PENDING
  -> INTERACTIVE_SUCCESS hoặc USER_CANCELLED
```

Các nguyên tắc:

- Chỉ thử silent authentication khi có mục tiêu cụ thể và có thể xử lý kết quả.
- Mỗi silent attempt có transaction mới và giới hạn retry.
- Sau `login_required` hoặc `interaction_required`, chuyển sang luồng tương tác thay vì thử silent lại ngay.
- Sau `consent_required` hoặc `account_selection_required`, hiển thị đúng bước tương ứng.
- Sau `access_denied`, tôn trọng quyết định của người dùng và dừng.
- Với lỗi tạm thời của OP, áp dụng backoff và thông báo; không biến lỗi hạ tầng thành yêu cầu đăng nhập liên tục.
- Ghi nhận loại lỗi, issuer và correlation ID mà không ghi code, state, token hoặc dữ liệu cá nhân nhạy cảm.

## Ví dụ tổng hợp

Một SPA có phiên ứng dụng hết hạn nhưng muốn kiểm tra xem người dùng còn SSO tại OP hay không trước khi yêu cầu nhập lại thông tin đăng nhập.

1. SPA tạo transaction mới với state `S1`, nonce `N1`, PKCE verifier `V1` và challenge `C1`; lưu theo tab/browser context.
2. SPA gửi authorization request với `prompt=none`, `response_type=code`, scope `openid profile`, redirect URI đã đăng ký và PKCE challenge.
3. Trình duyệt chặn cookie bên thứ ba trong iframe nên OP không đọc được phiên SSO. OP trả callback với `error=login_required` và `state=S1`.
4. SPA tìm transaction S1, xác minh đúng browser context và issuer, sau đó tiêu thụ transaction. SPA không lặp silent request.
5. Ứng dụng hiển thị thông báo cần đăng nhập lại và chuyển trình duyệt chính đến OP bằng yêu cầu tương tác mới với state `S2`, nonce `N2` và verifier `V2`.
6. Người dùng đăng nhập. OP trả authorization code; SPA xác minh state S2, đổi code với V2, xác minh ID token và tạo phiên ứng dụng mới.

Nếu lỗi là `consent_required`, giao diện cần giải thích quyền đang được yêu cầu và để người dùng quyết định. Nếu lỗi là `access_denied`, ứng dụng dừng tính năng cần quyền đó. Nếu OP trả lỗi tạm thời, ứng dụng thông báo và retry có giới hạn thay vì buộc người dùng nhập lại mật khẩu.

## Nguyên tắc ghi nhớ

- `prompt=none` yêu cầu OP hoàn tất xác thực mà không hiển thị giao diện. Nếu cần tương tác, OP trả authorization error.
- `login_required` thường chỉ ra thiếu phiên xác thực phù hợp; `interaction_required` là nhu cầu tương tác rộng hơn; `consent_required` và `account_selection_required` mô tả các trường hợp cụ thể.
- Callback lỗi vẫn phải kiểm tra state, browser/session và issuer trước khi xử lý. Không tin `error_description` như nội dung HTML.
- Silent authentication không phải refresh token grant và không thay thế quản lý phiên RP. Phiên OP và phiên ứng dụng có vòng đời độc lập.
- Cookie bên thứ ba bị chặn/phân vùng có thể làm silent iframe thất bại. Luôn có fallback top-level interactive login phù hợp.
- Không lặp `prompt=none` vô hạn, không ép đăng nhập lại khi chỉ cần consent/chọn tài khoản, và tôn trọng `access_denied`.
