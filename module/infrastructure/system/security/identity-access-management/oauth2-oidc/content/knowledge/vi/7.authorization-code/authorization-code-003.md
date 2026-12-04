# Lưu trạng thái giao dịch trước khi chuyển hướng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Authorization Code**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Bài học không phụ thuộc Java, Spring hay Spring Security.

Trong Authorization Code flow, client chuyển hướng người dùng đến authorization server rồi chờ trình duyệt quay lại callback. Quá trình này có thể kéo dài qua nhiều trang, thao tác đăng nhập, consent, chuyển tab hoặc đổi ứng dụng. Khi callback quay về, client phải biết phản hồi đó thuộc yêu cầu nào, có được khởi tạo bởi chính phiên đang xử lý hay không, và cần dùng dữ liệu tạm thời nào để đổi authorization code.

Vì vậy, client cần tạo và **lưu trạng thái giao dịch trước khi chuyển hướng**. Trạng thái này thường bao gồm `state`, `nonce` khi dùng OIDC, `code_verifier` khi dùng PKCE, cùng thông tin về issuer, redirect URI, thời điểm hết hạn và phiên/trình duyệt đã khởi tạo yêu cầu. Chỉ sau khi dữ liệu đã được lưu thành công, client mới điều hướng người dùng ra ngoài ứng dụng.

Sau bài học, người học có thể:

- Giải thích vì sao client phải lưu transaction trước khi redirect.
- Phân biệt vai trò của `state`, `nonce`, `code_verifier` và `code_challenge`.
- Thiết kế bản ghi transaction gắn với đúng phiên hoặc browser context, có thời hạn và chỉ dùng một lần.
- Chọn nơi lưu phù hợp cho backend web, SPA và ứng dụng native.
- Xử lý an toàn callback thành công, callback lỗi, nhiều giao dịch song song, timeout và dữ liệu trạng thái không hợp lệ.

## Vì sao phải lưu trạng thái trước redirect?

Redirect đưa người dùng ra khỏi luồng xử lý hiện tại của client. Khi người dùng quay lại, client không nên dựa vào trí nhớ tạm thời của một hàm đang chạy hoặc các tham số do trình duyệt gửi về để tái dựng yêu cầu. Client cần có một bản ghi đã được tạo từ trước để đối chiếu phản hồi.

Nếu không lưu transaction trước khi redirect, một số vấn đề có thể xảy ra:

- Client không biết callback thuộc lần đăng nhập nào, đặc biệt khi người dùng mở nhiều tab hoặc khởi tạo nhiều yêu cầu cùng lúc.
- Ứng dụng có thể chấp nhận callback do bên khác tạo ra, dẫn đến login CSRF hoặc gắn nhầm danh tính vào phiên người dùng.
- Client không còn `code_verifier` tương ứng để đổi code trong PKCE.
- RP không có `nonce` đã gửi để kiểm tra ID token.
- Ứng dụng có thể đưa người dùng về URL tùy ý do callback hoặc tham số không đáng tin cậy cung cấp.
- Giao dịch cũ có thể bị dùng lại sau khi đã hoàn tất hoặc đã hết hạn.

Transaction record là trạng thái tạm thời của một lần authorization. Nó cho phép client xác nhận callback bằng dữ liệu do chính client tạo trước redirect, thay vì tin rằng bất kỳ callback nào có `code` đều hợp lệ.

## Những giá trị cần tạo trước khi chuyển hướng

### `state`: liên kết callback với giao dịch đã khởi tạo

`state` là giá trị client tạo và gửi trong authorization request. Authorization server trả lại giá trị này trong authorization response. Client so sánh giá trị nhận được với transaction đang chờ.

Một `state` an toàn cần:

- Được tạo bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), khó đoán và đủ entropy. Có thể dùng ít nhất 128 bit ngẫu nhiên làm mục tiêu triển khai phổ biến.
- Khác nhau cho mỗi giao dịch; không dùng một chuỗi cố định cho mọi lần đăng nhập.
- Được lưu cùng phiên hoặc browser context đã khởi tạo yêu cầu.
- Được kiểm tra chính xác khi callback quay về, kể cả callback mang lỗi.
- Được tiêu thụ một lần và xóa khi giao dịch kết thúc hoặc hết hạn.

`state` chủ yếu là khóa tương quan và biện pháp chống CSRF cho luồng redirect. Giá trị này không nên chứa thông tin cá nhân, access token, refresh token, client secret hoặc dữ liệu nghiệp vụ nhạy cảm. Cách đơn giản và an toàn thường là dùng một chuỗi ngẫu nhiên opaque, còn dữ liệu transaction được lưu ở phía client/backend.

### `nonce`: liên kết ID token với yêu cầu OIDC

Với OpenID Connect, RP tạo một `nonce` ngẫu nhiên và gửi trong authorization request. OpenID Provider đưa nonce tương ứng vào ID token. Sau khi nhận token, RP kiểm tra claim `nonce` có khớp với giá trị đã lưu cho đúng transaction hay không.

Nonce bảo vệ mối liên hệ giữa ID token và yêu cầu xác thực đã khởi tạo. Nó giúp phát hiện ID token bị phát lại hoặc bị tráo từ giao dịch khác. `nonce` không thay thế `state`: state được kiểm tra ở authorization response, còn nonce được kiểm tra trong ID token.

### `code_verifier` và `code_challenge`: ràng buộc bước đổi code

Với PKCE, client tạo một `code_verifier` ngẫu nhiên riêng cho từng giao dịch. Client tính `code_challenge` từ verifier rồi gửi challenge trong authorization request. Khi đổi authorization code tại token endpoint, client gửi verifier gốc; authorization server tính lại challenge và so khớp.

Với phương thức `S256`:

\[
\text{code\_challenge}=\text{BASE64URL} (\text{SHA256}(\text{code\_verifier}))
\]

Verifier phải được giữ bí mật trong suốt giao dịch và không gửi qua front-channel. Client chỉ gửi challenge qua redirect; verifier được gửi trực tiếp đến token endpoint qua HTTPS khi đổi code. `S256` được ưu tiên hơn `plain`.

PKCE ngăn bên chỉ chặn được authorization code đổi code thành token nếu bên đó không có verifier. Nó không thay thế việc kiểm tra state, bảo vệ phiên, xác minh ID token hoặc bảo vệ access token sau khi được cấp.

## Transaction record nên lưu những gì?

Một bản ghi transaction có thể chứa các trường sau. Cấu trúc thực tế tùy nền tảng và kiến trúc, nhưng mỗi giá trị cần gắn với đúng một lần authorization:

| Trường | Mục đích | Yêu cầu xử lý |
|---|---|---|
| `state` hoặc khóa transaction | Tìm và đối chiếu callback | Ngẫu nhiên, khó đoán, duy nhất trong phạm vi đang hoạt động |
| `nonce` | Xác minh ID token OIDC | Giữ nguyên đến khi ID token được xác minh; tiêu thụ một lần |
| `code_verifier` | Hoàn tất PKCE token exchange | Bí mật, ngẫu nhiên, không đưa vào URL hoặc log |
| `code_challenge_method` | Biết cách tạo challenge ban đầu | Lưu `S256` nếu dùng PKCE |
| `issuer` | Biết authorization server/OP mà client đã gửi yêu cầu | Chỉ lấy từ cấu hình hoặc issuer đã tin cậy; không chọn từ callback chưa xác minh |
| `redirect_uri` | Dùng đúng callback đã gửi trong authorization request | Lấy từ cấu hình client và lưu nguyên giá trị của transaction |
| `client_id` | Liên kết transaction với client registration | Không lấy client ID thay thế từ dữ liệu callback |
| `requested_scopes` và `resource` | Ghi nhận phạm vi và API mà client yêu cầu | Dùng để xử lý kết quả cấp quyền; không coi là quyền đã được cấp |
| `created_at`, `expires_at` | Giới hạn vòng đời transaction | Thời hạn ngắn, có kiểm tra khi callback |
| `browser_session` hoặc session binding | Liên kết transaction với phiên đã khởi tạo | Dùng cookie/session hoặc browser context phù hợp; không chỉ dựa vào state do request gửi về |
| `return_path` đã kiểm tra | Đưa người dùng về đúng trang trong ứng dụng | Chỉ cho phép đường dẫn nội bộ hoặc danh sách đích được phép |

Ví dụ bản ghi ở dạng JSON minh họa:

```json
{
  "state": "s_4d9f2c...random...",
  "nonce": "n_82ab7e...random...",
  "code_verifier": "q4v...high-entropy-verifier...",
  "code_challenge_method": "S256",
  "issuer": "https://identity.example",
  "client_id": "project-web-client",
  "redirect_uri": "https://app.example/oidc/callback",
  "requested_scopes": ["openid", "profile", "projects.read"],
  "created_at": 1893452400,
  "expires_at": 1893453000,
  "browser_session_id": "session-reference",
  "return_path": "/projects"
}
```

Đây là ví dụ cấu trúc, không phải một định dạng chuẩn bắt buộc. `browser_session_id` là tham chiếu nội bộ, không nên là session cookie nguyên vẹn. Không ghi transaction record hoặc verifier vào log. Không đưa các bí mật này vào analytics hay telemetry.

## Thứ tự xử lý: tạo, lưu rồi mới redirect

Trình tự an toàn cần bảo đảm rằng transaction đã sẵn sàng trước khi trình duyệt rời client:

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as Client / RP
    participant S as Kho transaction
    participant OP as Authorization Server / OP
    U->>C: Bắt đầu đăng nhập
    C->>C: Tạo state, nonce, verifier và challenge
    C->>S: Lưu transaction gắn với phiên
    S-->>C: Xác nhận lưu thành công
    C->>U: Redirect với state, nonce, challenge
    U->>OP: Authorization request
    OP->>U: Đăng nhập và consent
    OP->>U: Redirect callback với code và state
    U->>C: Callback
    C->>S: Tìm transaction theo state và phiên
    S-->>C: Trả transaction còn hạn, chưa dùng
    C->>S: Đánh dấu/tiêu thụ transaction
    C->>OP: Token request với code và verifier
    OP-->>C: Token response
    C->>C: Xác minh ID token, tạo phiên
```

Thứ tự này quan trọng. Nếu client redirect trước khi lưu transaction, callback có thể quay về trong khi state, nonce hoặc verifier chưa tồn tại hoặc chưa được ghi bền vững. Khi đó client không thể xác minh đúng giao dịch và có thể bị buộc phải bỏ qua kiểm tra.

Một quy trình khái quát:

1. Lấy issuer và endpoint từ cấu hình/discovery của provider đã tin cậy.
2. Tạo giá trị ngẫu nhiên riêng cho `state`, `nonce` và `code_verifier`.
3. Tính `code_challenge` với `S256`.
4. Tạo transaction record, liên kết với session/browser context hiện tại và đặt thời hạn ngắn.
5. Lưu transaction thành công. Với kho phân tán, cần bảo đảm dữ liệu có thể đọc được ở callback server xử lý.
6. Chỉ sau khi bước lưu hoàn tất mới tạo authorization URL và điều hướng user agent.
7. Khi callback về, tìm đúng transaction, xác minh state và session binding, kiểm tra thời hạn rồi tiêu thụ transaction theo cách chỉ một callback có thể thành công.

Nếu không lưu được transaction, client phải dừng trước redirect và báo lỗi có kiểm soát. Không tạo URL authorization rồi điều hướng với hy vọng trạng thái sẽ được lưu sau.

## Liên kết transaction với phiên và trình duyệt

Chỉ so sánh state là chưa đủ nếu ứng dụng không biết state đó thuộc phiên nào. Client cần ràng buộc transaction với browser/session context đã khởi tạo yêu cầu. Nếu một kẻ tấn công có thể tạo một giao dịch ở phiên của họ rồi đưa callback sang trình duyệt của nạn nhân, ứng dụng có nguy cơ gắn nhầm tài khoản hoặc phiên.

Các cách liên kết phổ biến:

- **Backend web/BFF:** lưu transaction phía server và liên kết với session cookie của browser. Cookie nên có `Secure`, `HttpOnly`, `SameSite` phù hợp; callback phải đến trong đúng session đã tạo transaction. Không lưu verifier trong JavaScript nếu backend có thể giữ nó phía server.
- **SPA:** lưu mỗi transaction theo tab hoặc browser context, chẳng hạn trong `sessionStorage` hoặc bộ nhớ theo transaction. `sessionStorage` vẫn có thể bị JavaScript cùng origin đọc khi có XSS; vì vậy cần giảm bề mặt XSS và không lưu token lâu dài. Không dùng một key chung bị ghi đè bởi các lần đăng nhập song song.
- **Mobile/native:** giữ transaction trong bộ nhớ hoặc kho lưu trữ an toàn phù hợp với nền tảng, gắn với lần mở đăng nhập và redirect URI đã đăng ký. Dùng trình duyệt hệ thống và PKCE để bảo vệ code khi callback quay về ứng dụng.
- **Desktop:** gắn transaction với tiến trình/phiên đăng nhập đang chờ, dùng PKCE và redirect loopback/custom URI được kiểm soát. Không chấp nhận callback không khớp với giao dịch đang chờ.

Không dùng IP address hoặc User-Agent làm bằng chứng duy nhất cho session binding. Các giá trị này có thể thay đổi hoặc bị giả mạo. Chúng có thể là tín hiệu phụ để giám sát rủi ro, nhưng cần một cơ chế session/browser binding thực sự.

## Xử lý callback an toàn

Callback thường nhận `code` và `state`, hoặc các tham số lỗi như `error` và `error_description`. Client phải kiểm tra trạng thái giao dịch trước khi dùng code hoặc hiển thị lỗi:

1. Kiểm tra callback đến đúng endpoint và đúng phương thức/định dạng đã cấu hình.
2. Đọc `state` nhận được và tìm transaction đang chờ trong session/browser context tương ứng.
3. Từ chối nếu không tìm thấy transaction, state không khớp, transaction hết hạn hoặc đã được tiêu thụ.
4. Kiểm tra issuer/authorization server theo transaction đã lưu, đặc biệt khi client hỗ trợ nhiều provider để phòng authorization server mix-up.
5. Nếu callback mang `error`, chỉ xử lý sau khi xác minh state và transaction; sau đó xóa transaction.
6. Nếu callback mang `code`, tiêu thụ transaction một cách nguyên tử, lấy `code_verifier` cùng redirect URI đã lưu và gửi token request đến đúng token endpoint.
7. Với OIDC, xác minh ID token, gồm chữ ký, issuer, audience, thời hạn và nonce. Chỉ sau khi xác minh thành công mới thiết lập danh tính/phiên ứng dụng.
8. Xóa transaction và dữ liệu tạm thời sau khi hoàn tất; không để code, state hoặc error details nhạy cảm tồn tại trong log hay URL được chia sẻ.

Nếu `state` thiếu hoặc không khớp, không được “bỏ qua để tiếp tục”. Client phải từ chối callback, ghi nhận sự kiện an toàn ở mức không chứa bí mật và yêu cầu người dùng bắt đầu lại giao dịch.

## Nhiều giao dịch song song và tính dùng một lần

Người dùng có thể mở hai tab, nhấn đăng nhập nhiều lần hoặc đăng nhập nhiều tài khoản. Mỗi giao dịch phải có state, nonce và verifier riêng. Không dùng một biến `current_state` hoặc `current_verifier` duy nhất có thể bị ghi đè bởi lần đăng nhập mới.

Ví dụ:

| Giao dịch | State | Verifier | Kết quả callback |
|---|---|---|---|
| Tab A | `state-A` | `verifier-A` | Chỉ được tra transaction A |
| Tab B | `state-B` | `verifier-B` | Chỉ được tra transaction B |

Nếu callback của tab A nhận `state-A`, client phải lấy `verifier-A`. Không dùng verifier của tab B chỉ vì đó là giá trị được lưu gần nhất. Sau khi transaction A đã được tiêu thụ, callback lặp lại với `state-A` phải bị từ chối.

Ở backend nhiều instance, việc tìm và tiêu thụ transaction cần có tính nguyên tử hoặc cơ chế khóa/compare-and-set tương đương. Nếu hai instance cùng xử lý callback, chỉ một instance được phép chuyển trạng thái transaction từ `PENDING` sang `CONSUMED`. Cần tránh tình huống cả hai instance cùng lấy verifier và gửi hai token request.

## Nơi lưu transaction theo kiến trúc

| Kiến trúc | Nơi lưu phù hợp | Lưu ý bảo mật |
|---|---|---|
| Web có backend | Session store hoặc kho transaction phía server | Liên kết với cookie phiên; mã hóa/bảo vệ dữ liệu nhạy cảm khi lưu; TTL ngắn; không gửi verifier xuống browser. |
| BFF | Kho session/transaction phía backend | Browser chỉ giữ cookie phiên; backend quản lý state, nonce và verifier; bảo vệ CSRF trên các endpoint BFF. |
| SPA thuần | Bộ nhớ theo transaction hoặc `sessionStorage` theo tab | Dữ liệu vẫn có thể bị XSS đọc; tránh `localStorage` cho verifier/token dài hạn; xóa khi hoàn tất và giới hạn TTL. |
| Mobile/native | Bộ nhớ tiến trình hoặc secure storage trong thời gian cần thiết | Giới hạn vòng đời, gắn với redirect đang chờ, dùng system browser và PKCE. |
| Desktop | Bộ nhớ tiến trình/kho lưu trữ bảo vệ theo người dùng | Gắn với callback loopback/custom scheme và giao dịch đang chờ; xóa khi kết thúc. |

Không có một nơi lưu duy nhất phù hợp mọi ứng dụng. Nguyên tắc chung là chỉ lưu dữ liệu cần thiết, trong thời gian ngắn, với quyền truy cập tối thiểu và có liên kết rõ ràng với phiên/giao dịch. Dữ liệu bí mật như verifier không nên xuất hiện trong URL, log, crash dump hoặc telemetry.

### Có nên đặt toàn bộ transaction vào `state`?

Một số thiết kế mã hóa hoặc ký dữ liệu transaction vào tham số `state`. Cách này làm tăng độ phức tạp: client phải bảo đảm tính toàn vẹn, bí mật nếu dữ liệu nhạy cảm, thời hạn, chống replay và liên kết với browser session. JWT ký nhưng không mã hóa chỉ bảo vệ tính toàn vẹn, nội dung vẫn có thể đọc được.

Với đa số ứng dụng, một `state` opaque ngẫu nhiên làm khóa tham chiếu đến transaction lưu ở phía client/server dễ kiểm soát hơn. Không đặt `code_verifier`, access token, refresh token, client secret hay dữ liệu cá nhân trong state. Nếu dùng state tự chứa, phải có thiết kế mật mã và kiểm tra replay được đánh giá riêng; không coi chữ ký đơn thuần là đủ.

## Thời hạn, dọn dẹp và xử lý lỗi

Transaction nên có TTL ngắn, đủ cho người dùng đăng nhập và consent trong điều kiện bình thường. Thời hạn cụ thể tùy trải nghiệm và chính sách; không nên để transaction tồn tại vô thời hạn. Khi callback đến sau `expires_at`, client từ chối và yêu cầu bắt đầu lại.

Các tình huống cần xử lý:

- **Người dùng hủy đăng nhập:** provider trả lỗi hoặc người dùng đóng cửa sổ. Client xác minh state nếu có callback lỗi, sau đó xóa transaction.
- **Provider trả lỗi:** xử lý `error` sau khi đối chiếu state; không tin `error_description` để hiển thị HTML hoặc nội dung chưa được escape.
- **Không nhận callback:** transaction hết hạn và được dọn dẹp; không giữ verifier vô thời hạn.
- **State không tồn tại hoặc không khớp:** từ chối callback, không đổi code.
- **Token exchange thất bại:** xóa hoặc đánh dấu transaction đã xử lý theo chính sách; không thử lại code đã hết hạn hoặc đã tiêu thụ vô hạn.
- **Ứng dụng bị đóng giữa chừng:** transaction cũ có thể bị bỏ; khi mở lại, chỉ tiếp tục nếu dữ liệu còn hợp lệ, gắn đúng phiên và chưa hết hạn. Nếu không, bắt đầu mới.

Khi transaction bị tiêu thụ, cần xóa verifier và nonce khỏi kho lưu trữ càng sớm càng tốt. Một cơ chế dọn dẹp nền có thể xóa bản ghi hết hạn, nhưng callback vẫn phải kiểm tra TTL; không dựa vào việc tác vụ dọn dẹp đã chạy đúng lúc.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Redirect trước khi lưu transaction | Callback quay về nhưng client không có state/verifier/nonce để xác minh | Lưu transaction thành công rồi mới điều hướng. |
| Dùng state cố định hoặc dễ đoán | Kẻ khác có thể tạo hoặc gắn callback vào giao dịch | Dùng CSPRNG, state riêng cho mỗi lần và đủ entropy. |
| Chỉ kiểm tra state mà không liên kết với session | Callback của phiên khác có thể bị gắn nhầm | Liên kết transaction với browser/session context đã tạo nó. |
| Dùng một verifier cho nhiều lần đăng nhập | Callback có thể dùng nhầm verifier hoặc bị tráo transaction | Mỗi giao dịch có verifier riêng và tra cứu theo state. |
| Lưu verifier trong URL hoặc log | Verifier bị lộ cùng code, làm suy yếu PKCE | Lưu phía server hoặc storage tạm phù hợp; không log và không đưa vào front-channel. |
| Dùng localStorage cho mọi dữ liệu nhạy cảm của SPA | XSS có thể đọc dữ liệu tồn tại lâu | Giảm thời gian lưu, dùng bộ nhớ/sessionStorage theo transaction khi phù hợp, cân nhắc BFF. |
| Không xóa transaction sau callback | State/verifier có thể bị replay hoặc rò rỉ về sau | Tiêu thụ một lần, TTL ngắn và dọn dữ liệu ngay sau khi hoàn tất. |
| Dùng URL quay về tùy ý lấy từ state/query | Có thể tạo open redirect hoặc chuyển người dùng đến trang lừa đảo | Chỉ lưu đường dẫn nội bộ đã kiểm tra hoặc dùng allowlist. |
| Bỏ qua state khi callback có error | Kẻ tấn công có thể tạo lỗi giả hoặc gây nhầm trạng thái giao dịch | Kiểm tra transaction/state cả với callback thành công lẫn callback lỗi. |

## Ví dụ tổng hợp

Một ứng dụng quản lý dự án dùng OIDC Authorization Code + PKCE. Người dùng đang ở trang `/projects` và bấm đăng nhập.

1. Client tạo state ngẫu nhiên `S1`, nonce `N1`, verifier `V1` và challenge `C1 = BASE64URL(SHA256(V1))`.
2. Client lưu transaction `{S1, N1, V1, issuer, redirect_uri, expires_at, session_ref, return_path}` vào kho phù hợp với kiến trúc. Việc lưu phải hoàn tất trước redirect.
3. Client chuyển trình duyệt đến OP với `state=S1`, `nonce=N1`, `code_challenge=C1` và `code_challenge_method=S256`.
4. Sau đăng nhập/consent, OP chuyển trình duyệt về callback với authorization code `A1` và `state=S1`.
5. Client tìm transaction bằng S1 trong đúng session, kiểm tra còn hạn và chưa dùng. Client tiêu thụ transaction, lấy V1 và gửi A1 cùng V1 đến token endpoint.
6. OP kiểm tra code và PKCE, rồi trả ID token. RP xác minh chữ ký, issuer, audience, thời hạn và nonce N1 trước khi tạo phiên.
7. Client đưa người dùng về `/projects` từ đường dẫn đã lưu và kiểm tra an toàn. Transaction cùng verifier được xóa.

Nếu kẻ tấn công gửi callback có `state=S2` từ giao dịch khác hoặc từ session khác, client không tìm thấy transaction hợp lệ và từ chối. Nếu callback S1 được gửi lại, transaction đã tiêu thụ nên lần xử lý thứ hai thất bại. Nếu client không lưu được V1 trước redirect, nó không được bắt đầu luồng đăng nhập.

## Nguyên tắc ghi nhớ

- Trạng thái giao dịch phải được tạo và lưu thành công trước khi redirect; callback chỉ được chấp nhận khi khớp transaction đang chờ.
- `state` liên kết authorization response với yêu cầu và session đã khởi tạo; `nonce` liên kết ID token OIDC với yêu cầu; PKCE verifier bảo vệ bước đổi code.
- Mỗi giao dịch có state, nonce và verifier riêng, thời hạn ngắn, được ràng buộc với browser/session context và chỉ tiêu thụ một lần.
- Không đưa verifier, token, client secret hoặc dữ liệu nhạy cảm vào URL, log hay telemetry. Ưu tiên state opaque ngẫu nhiên trỏ đến transaction lưu có kiểm soát.
- Callback thành công và callback lỗi đều phải qua kiểm tra state/session. State không hợp lệ, transaction hết hạn hoặc đã dùng phải bị từ chối.
- Backend/BFF nên giữ verifier phía server; SPA, mobile và desktop cần storage tạm phù hợp, bảo vệ khỏi XSS/ứng dụng khác và xóa dữ liệu khi kết thúc.
