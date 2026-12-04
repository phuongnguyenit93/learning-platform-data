# State và tương quan yêu cầu-callback

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **PKCE, state và nonce**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong Authorization Code flow, client chuyển hướng người dùng đến authorization server rồi nhận phản hồi qua redirect URI. Phản hồi có thể chứa authorization code hoặc thông tin lỗi. Client cần xác định phản hồi đó thuộc đúng yêu cầu đã khởi tạo, đúng browser/session và đúng authorization server. Tham số **`state`** giải quyết bài toán tương quan này: client tạo một giá trị ngẫu nhiên cho từng yêu cầu, lưu giá trị đó trong ngữ cảnh giao dịch, gửi nó trong authorization request và kiểm tra lại khi callback quay về.

`state` thường là một chuỗi opaque, không mang ý nghĩa nghiệp vụ và không phải token cấp quyền. Nó hoạt động như một khóa đối chiếu giữa yêu cầu đi và phản hồi về. Khi được tạo ngẫu nhiên, gắn với phiên đã khởi tạo và chỉ chấp nhận một lần, state còn giúp bảo vệ luồng redirect khỏi login CSRF và phản hồi bị gắn nhầm.

Sau bài học, người học có thể:

- Giải thích vai trò của `state` trong việc tương quan authorization request và callback.
- Thiết kế state khó đoán, riêng cho từng giao dịch, có thời hạn và liên kết với browser/session.
- Kiểm tra state ở cả callback thành công lẫn callback lỗi.
- Xử lý nhiều lần đăng nhập song song mà không tráo transaction.
- Phân biệt state với `nonce` và PKCE, đồng thời hiểu các giới hạn khi dùng state tự chứa hoặc dữ liệu điều hướng.

## State là gì và giải quyết vấn đề nào?

Client gửi tham số `state` trong authorization request. Authorization server trả lại giá trị tương ứng trong authorization response nếu có state được gửi. Client so sánh chính xác giá trị nhận được với một transaction đang chờ do chính client tạo trước redirect.

Ví dụ đơn giản:

```text
Client tạo state:  7f2...chuoi-ngau-nhien...a91

Authorization request:
  response_type=code
  client_id=project-app
  redirect_uri=https://app.example/callback
  state=7f2...chuoi-ngau-nhien...a91

Authorization response:
  code=authorization-code-value
  state=7f2...chuoi-ngau-nhien...a91
```

Client chỉ xử lý code khi state trong callback khớp với transaction đang chờ và transaction đó thuộc đúng phiên. Nếu state không có, không khớp, hết hạn hoặc đã được dùng, client từ chối callback và không đổi code.

State giúp trả lời câu hỏi: **“Phản hồi này có thuộc yêu cầu đăng nhập mà phiên trình duyệt này đã khởi tạo không?”** Nó không trả lời người dùng là ai, code có hợp lệ hay token có quyền gì. Các câu hỏi đó được xử lý ở những bước khác của giao thức.

## Vì sao cần tương quan request-callback?

Redirect tạo ra một khoảng thời gian mà client không trực tiếp điều khiển luồng tương tác. Người dùng có thể đăng nhập, đổi tài khoản, hủy consent, mở tab khác hoặc quay lại ứng dụng sau một thời gian. Trong thời gian đó, trình duyệt có thể nhận nhiều callback khác nhau.

Nếu client chỉ kiểm tra callback có `code`, mà không đối chiếu với yêu cầu đã tạo, ứng dụng có thể chấp nhận một phản hồi không liên quan đến phiên hiện tại. Một số rủi ro thường gặp:

- **Login CSRF:** kẻ tấn công khởi tạo đăng nhập bằng tài khoản của họ, sau đó khiến trình duyệt nạn nhân tiếp nhận callback của giao dịch đó. Ứng dụng có thể đăng nhập nạn nhân vào nhầm tài khoản do kẻ tấn công kiểm soát.
- **Authorization response injection:** callback do bên khác tạo ra hoặc lấy từ giao dịch khác được gắn vào phiên đang hoạt động.
- **Transaction mix-up ở phía client:** nhiều lần đăng nhập đồng thời làm state/verifier/nonce của giao dịch này bị dùng cho giao dịch khác.
- **Phản hồi lỗi giả:** callback lỗi không thuộc giao dịch đang chờ có thể làm ứng dụng thay đổi trạng thái hoặc hiển thị thông tin sai.
- **Open redirect:** ứng dụng dùng dữ liệu callback hoặc state chưa kiểm tra để điều hướng người dùng đến URL tùy ý.

State khó đoán giúp bên ngoài không dễ tạo một callback khớp với transaction đang chờ. Liên kết state với phiên trình duyệt giúp client biết phản hồi thuộc đúng ngữ cảnh đã khởi tạo. Kiểm tra một lần và thời hạn ngắn hạn chế phát lại.

## Tạo state an toàn

State phải được tạo từ bộ sinh số ngẫu nhiên mật mã (CSPRNG), không dùng giá trị tuần tự, timestamp, user ID, email, tên người dùng hoặc chuỗi cố định. Các giá trị dễ đoán có thể cho phép kẻ tấn công dự đoán hoặc tạo callback phù hợp.

Các nguyên tắc chính:

1. **Ngẫu nhiên và khó đoán:** dùng CSPRNG của nền tảng. Mục tiêu triển khai phổ biến là ít nhất 128 bit entropy; có thể dùng giá trị ngẫu nhiên dài hơn tùy định dạng và chính sách.
2. **Riêng cho từng yêu cầu:** mỗi lần authorization có một state mới. Không dùng lại state giữa người dùng, tab, thiết bị hoặc lần đăng nhập.
3. **Không chứa bí mật:** state không nên chứa access token, refresh token, client secret, code verifier hoặc dữ liệu cá nhân. Dùng state opaque để tra cứu transaction phía client/server.
4. **Có thời hạn:** gắn `created_at` và `expires_at`; từ chối callback đến sau thời hạn.
5. **Liên kết phiên:** lưu state trong transaction gắn với browser/session đã tạo yêu cầu. Chỉ so sánh chuỗi mà không kiểm tra session binding là chưa đủ trong các tình huống login CSRF.
6. **Chỉ dùng một lần:** sau khi xử lý callback, đánh dấu transaction đã tiêu thụ và xóa dữ liệu tạm khi có thể.
7. **So sánh chính xác:** không chuẩn hóa tùy tiện, so khớp prefix hoặc chấp nhận một phần state.

Ví dụ, client tạo một chuỗi ngẫu nhiên 256 bit rồi mã hóa Base64url để truyền trong URL. Cách mã hóa chỉ biểu diễn dữ liệu; tính an toàn đến từ nguồn ngẫu nhiên đủ mạnh và việc lưu/kiểm tra đúng transaction.

## Lưu state và liên kết với browser/session

State phải được lưu trước khi client redirect. Một thiết kế thường dùng là lưu một transaction record ở phía backend hoặc trong storage tạm của ứng dụng, sau đó gửi state như khóa tham chiếu đến record đó.

Ví dụ transaction record:

```json
{
  "state": "7f2...random-value...a91",
  "session_ref": "server-side-session-reference",
  "issuer": "https://identity.example",
  "client_id": "project-app",
  "redirect_uri": "https://app.example/callback",
  "nonce": "n-82...random...",
  "code_verifier": "v-91...high-entropy...",
  "created_at": 1893452400,
  "expires_at": 1893453000,
  "status": "PENDING",
  "return_path": "/projects"
}
```

Đây là cấu trúc minh họa, không phải định dạng chuẩn OAuth. `session_ref` chỉ là tham chiếu nội bộ đến phiên, không nên là giá trị cookie nguyên vẹn. `nonce` và `code_verifier` thuộc cùng transaction nhưng có mục đích riêng. Không ghi record chứa verifier vào log hoặc telemetry.

### Liên kết với phiên trình duyệt

Khi tạo transaction, client cần ghi nhận phiên hoặc browser context hiện tại. Khi callback về, client tìm transaction bằng state và xác minh nó thuộc cùng phiên đã tạo yêu cầu.

Với web có backend hoặc BFF, backend có thể lưu state và dữ liệu transaction trong session store phía server. Cookie phiên nên có `Secure`, `HttpOnly` và `SameSite` phù hợp với response mode. Với callback top-level GET thường có thể dùng `SameSite=Lax`; nếu dùng `response_mode=form_post`, cookie có thể cần cấu hình khác như `SameSite=None; Secure` tùy luồng và chính sách trình duyệt. Cần kiểm thử cấu hình thực tế thay vì đặt cookie quá rộng.

Với SPA, transaction có thể được lưu theo tab trong `sessionStorage` hoặc bộ nhớ theo giao dịch. Tuy nhiên, JavaScript cùng origin có thể đọc `sessionStorage` khi xảy ra XSS. Cần giảm bề mặt XSS, không lưu token lâu dài trong browser và cân nhắc BFF nếu cần giữ credential phía server.

Với ứng dụng native/mobile và desktop, state phải gắn với lần đăng nhập đang chờ trong ứng dụng. Dùng trình duyệt hệ thống, redirect URI được đăng ký và PKCE để bảo vệ code. Callback chỉ được chấp nhận nếu state khớp transaction mà ứng dụng đang giữ. Không dựa vào IP address hoặc User-Agent làm bằng chứng duy nhất cho phiên vì chúng có thể thay đổi hoặc bị giả mạo.

## Kiểm tra state khi callback quay về

Callback có thể chứa `code` và `state`, hoặc chứa `error`, `error_description` và `state`. Cả phản hồi thành công lẫn phản hồi lỗi đều phải được đối chiếu với transaction.

Quy trình kiểm tra:

1. Nhận callback tại redirect endpoint đã đăng ký.
2. Đọc state và tìm transaction đang chờ trong đúng browser/session context.
3. Từ chối nếu state thiếu, không khớp, transaction không tồn tại, hết hạn hoặc đã được tiêu thụ.
4. Xác minh transaction gắn với issuer và authorization server đã chọn khi khởi tạo yêu cầu; không chọn token endpoint từ dữ liệu callback chưa tin cậy.
5. Nếu response có `error`, xử lý lỗi sau khi state đã hợp lệ, rồi tiêu thụ transaction.
6. Nếu response có `code`, tiêu thụ transaction theo cơ chế nguyên tử, lấy verifier/nonce tương ứng và gửi code đến đúng token endpoint.
7. Với OIDC, xác minh chữ ký và claim của ID token, bao gồm issuer, audience, thời hạn và nonce.
8. Xóa state và dữ liệu tạm sau khi giao dịch hoàn tất; chỉ điều hướng về đường dẫn nội bộ đã được kiểm tra.

Pseudocode minh họa:

```text
function handleCallback(response, browserSession):
    state = response.state
    if state is missing:
        rejectCallback()

    transaction = findPendingTransaction(state, browserSession)
    if transaction is missing:
        rejectCallback()

    if transaction.expired or transaction.consumed:
        rejectCallback()

    if transaction.issuer is not trustedConfiguration:
        rejectCallback()

    consumeTransactionAtomically(transaction)

    if response contains error:
        handleAuthorizationError(response.error)
        return

    exchangeCode(response.code, transaction.code_verifier,
                 transaction.redirect_uri)
    validateIdTokenIfOidc(transaction.nonce)
    createApplicationSession()
```

Pseudocode chỉ thể hiện thứ tự logic. Việc lấy và tiêu thụ transaction cần được triển khai sao cho hai callback đồng thời không thể cùng thành công. Không được lấy transaction bằng state rồi để nguyên trạng thái `PENDING` trong lúc một request khác cũng có thể sử dụng nó.

Nếu state không hợp lệ, client không được bỏ qua kiểm tra để “cứ tiếp tục đăng nhập”. Hãy từ chối callback, ghi nhận sự kiện không chứa bí mật và yêu cầu người dùng bắt đầu một authorization request mới.

## Xử lý nhiều yêu cầu và callback song song

Một người dùng có thể mở nhiều tab hoặc nhấn đăng nhập nhiều lần. Mỗi yêu cầu phải có state riêng và transaction riêng. Không lưu duy nhất một biến `current_state` dùng chung cho toàn bộ ứng dụng vì yêu cầu mới có thể ghi đè yêu cầu cũ.

| Giao dịch | State | Phiên liên kết | Kết quả |
|---|---|---|---|
| Tab A | `state-A` | Session A | Callback A chỉ tìm transaction A |
| Tab B | `state-B` | Session A hoặc B theo thiết kế | Callback B chỉ tìm transaction B |
| Thiết bị khác | `state-C` | Session trên thiết bị đó | Không được dùng transaction của thiết bị khác |

Ở hệ thống nhiều instance, transaction store cần hỗ trợ thao tác compare-and-set, khóa hoặc cập nhật nguyên tử tương đương. Trạng thái có thể chuyển từ `PENDING` sang `CONSUMED` đúng một lần. Nếu hai instance cùng nhận callback, chỉ một instance được phép lấy verifier và tiếp tục token exchange.

Sau khi transaction đã được tiêu thụ, callback lặp lại với cùng state phải bị từ chối. Nếu phản hồi token bị mất sau khi authorization server đã tiêu thụ code, client không được suy luận rằng transaction còn mới và thử đổi lại vô hạn; cần xử lý lỗi mạng có giới hạn và khởi tạo giao dịch mới khi không thể xác định kết quả.

## State, nonce và PKCE có vai trò khác nhau

Ba cơ chế thường được dùng cùng nhau nhưng kiểm soát những ràng buộc khác nhau:

| Cơ chế | Được gửi ở đâu | Được kiểm tra ở đâu | Mục tiêu |
|---|---|---|---|
| `state` | Authorization request; được trả lại trong authorization response | Client kiểm tra callback với transaction và session đã lưu | Tương quan request-callback, chống CSRF và phản hồi bị gắn nhầm |
| `nonce` | Authorization request OIDC; xuất hiện trong ID token | RP kiểm tra claim nonce trong ID token | Liên kết ID token với yêu cầu xác thực, chống token bị phát lại/tráo |
| PKCE | Client gửi `code_challenge`; gửi `code_verifier` tại token endpoint | Authorization server kiểm tra verifier khi đổi code | Ngăn bên chỉ chặn được authorization code đổi code thành token |

`state` không xác minh chữ ký ID token. `nonce` không thay thế việc kiểm tra callback với session. PKCE không thay thế kiểm tra audience, issuer hoặc quyền của access token. Mỗi cơ chế cần được dùng ở đúng bước.

Trong một số triển khai, PKCE có thể cung cấp bảo vệ CSRF cho Authorization Code flow khi client bảo đảm authorization server hỗ trợ và thực thi PKCE đúng cách. OIDC nonce cũng tạo ràng buộc phản hồi xác thực. Tuy nhiên, state vẫn hữu ích để tương quan callback với transaction và session, đặc biệt khi ứng dụng cần xử lý nhiều yêu cầu hoặc nhiều issuer. Không nên bỏ state chỉ vì đã có PKCE mà chưa đánh giá đầy đủ mô hình và thư viện đang dùng.

## State và authorization server mix-up

Ứng dụng có thể hỗ trợ nhiều OpenID Provider hoặc authorization server. Nếu client không nhớ issuer đã chọn cho từng transaction, kẻ tấn công có thể tìm cách khiến callback hoặc code từ server này bị xử lý như phản hồi của server khác. Đây là nhóm rủi ro authorization server mix-up.

Client cần lưu issuer và endpoint tin cậy trong transaction trước redirect. Khi callback về, nó phải tiếp tục dùng đúng authorization server đã gắn với transaction, không lấy token endpoint từ tham số callback tùy ý. Nếu provider hỗ trợ issuer identification trong authorization response (tham số `iss` theo RFC 9207), client cần xác minh giá trị này khớp issuer đã lưu. Các thiết kế cũng có thể dùng redirect URI riêng cho từng issuer khi phù hợp.

State ngẫu nhiên không tự giải quyết hoàn toàn mix-up nếu client không kiểm tra issuer và định tuyến token request đúng. Tương quan giao dịch và xác minh issuer là hai bước bổ sung cho nhau.

## Có nên nhúng dữ liệu vào state?

Một số ứng dụng đặt đường dẫn quay về hoặc dữ liệu transaction vào state. Cách này dễ dẫn đến việc tin dữ liệu không được xác minh, làm lộ thông tin hoặc tạo open redirect.

Thiết kế được ưu tiên thường là:

- Dùng state opaque ngẫu nhiên làm khóa tham chiếu đến transaction lưu ở server hoặc storage tạm có kiểm soát.
- Lưu `return_path` riêng và chỉ chấp nhận đường dẫn nội bộ hoặc đích nằm trong allowlist.
- Không chứa code verifier, access token, refresh token, client secret hoặc dữ liệu cá nhân trong state.
- Nếu state tự chứa dữ liệu, phải bảo đảm tính toàn vẹn, bí mật khi cần, thời hạn, chống replay và liên kết session. Chữ ký đơn thuần chỉ bảo vệ tính toàn vẹn, không che nội dung.

Ví dụ không an toàn là lấy `return_url` từ query string rồi ghép trực tiếp vào state và chuyển hướng đến đó sau callback. Kẻ tấn công có thể thay URL để đưa người dùng đến website giả mạo. Thay vào đó, client lưu một đường dẫn nội bộ đã kiểm tra trong transaction và chỉ sử dụng sau khi state hợp lệ.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Không gửi state hoặc bỏ qua state trong callback | Callback không được gắn với yêu cầu đã khởi tạo; tăng nguy cơ login CSRF | Tạo state ngẫu nhiên, lưu và kiểm tra trước khi xử lý code/error. |
| State cố định hoặc dễ đoán | Kẻ tấn công có thể dự đoán giá trị callback cần có | Dùng CSPRNG, entropy đủ mạnh và giá trị riêng từng giao dịch. |
| Chỉ kiểm tra state mà không kiểm tra session binding | Callback của giao dịch do kẻ tấn công tạo có thể bị gắn vào phiên nạn nhân | Ràng buộc transaction với browser/session đã khởi tạo yêu cầu. |
| Dùng một state cho nhiều tab | Callback có thể bị tráo hoặc ghi đè transaction | Lưu transaction theo state riêng; hỗ trợ nhiều yêu cầu đồng thời. |
| Không tiêu thụ state sau callback | Callback có thể được phát lại | Chuyển transaction sang trạng thái đã dùng một cách nguyên tử. |
| Xử lý callback error mà không kiểm tra state | Kẻ khác có thể gây lỗi giả hoặc làm sai trạng thái giao dịch | Kiểm tra state cho cả success response và error response. |
| Đưa URL tùy ý vào state rồi redirect lại | Open redirect hoặc chuyển người dùng đến trang lừa đảo | Lưu return path riêng, kiểm tra đường dẫn nội bộ/allowlist. |
| Lấy issuer/token endpoint từ callback | Có thể xử lý code tại authorization server sai | Lưu issuer và endpoint từ cấu hình tin cậy trong transaction; xác minh issuer response khi hỗ trợ. |
| Ghi state/verifier/token vào log | Rò rỉ dữ liệu có thể hỗ trợ replay hoặc chiếm phiên | Redact query nhạy cảm, không log bí mật, giới hạn telemetry và thời gian lưu. |

## Ví dụ tổng hợp

Một ứng dụng quản lý dự án hỗ trợ đăng nhập bằng một OpenID Provider. Người dùng đang ở trang `/projects` và bấm nút đăng nhập.

1. Client tạo state ngẫu nhiên `S1`, nonce `N1` và PKCE verifier `V1`, sau đó tính challenge `C1`.
2. Client lưu transaction `{S1, N1, V1, issuer, redirect_uri, session_ref, expires_at, return_path}` gắn với phiên hiện tại. Chỉ khi lưu thành công mới redirect.
3. Client gửi authorization request chứa `state=S1`, `nonce=N1` và `code_challenge=C1`.
4. Sau khi người dùng xác thực, provider trả callback có authorization code và `state=S1`.
5. Client tìm transaction S1 trong đúng session, kiểm tra thời hạn và trạng thái `PENDING`, sau đó tiêu thụ transaction một lần.
6. Client gửi code cùng `V1` đến token endpoint của issuer đã lưu. Provider kiểm tra PKCE và các ràng buộc code rồi trả token.
7. RP xác minh ID token, bao gồm chữ ký, issuer, audience, thời hạn và nonce N1; sau đó tạo phiên ứng dụng và đưa người dùng về `/projects` đã được kiểm tra.

Nếu kẻ tấn công đưa callback có `state=S2` từ một giao dịch khác vào trình duyệt này, client không tìm thấy transaction S2 gắn với session nên từ chối. Nếu callback S1 được gửi lại, transaction đã tiêu thụ nên lần xử lý tiếp theo thất bại. Nếu người dùng mở hai tab, S1 và S2 vẫn được xử lý độc lập, không dùng chung verifier hoặc nonce.

## Nguyên tắc ghi nhớ

- `state` là giá trị tương quan do client tạo trước redirect và authorization server trả lại trong callback. Client phải đối chiếu chính xác với transaction đang chờ.
- State cần ngẫu nhiên, riêng cho từng yêu cầu, có thời hạn, gắn với browser/session và chỉ được tiêu thụ một lần.
- Kiểm tra state cho cả callback có code lẫn callback có error. State thiếu, sai, hết hạn hoặc đã dùng phải dẫn đến từ chối.
- `state`, `nonce` và PKCE có vai trò khác nhau: tương quan callback, ràng buộc ID token và bảo vệ bước đổi authorization code.
- Với nhiều issuer, lưu issuer tin cậy trong transaction và kiểm tra issuer response khi provider hỗ trợ; state đơn lẻ không ngăn mọi dạng mix-up.
- Ưu tiên state opaque trỏ đến transaction lưu có kiểm soát. Không đặt token, verifier, client secret, dữ liệu cá nhân hoặc URL tùy ý vào state.
