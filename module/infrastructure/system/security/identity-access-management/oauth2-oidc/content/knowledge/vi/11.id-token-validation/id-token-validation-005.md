# Kiểm tra nonce gắn với giao dịch

Trong OpenID Connect (OIDC), `nonce` là giá trị do client tạo cho một yêu cầu xác thực và gửi đến OpenID Provider (OP). OP chuyển giá trị này vào claim `nonce` của ID token được phát hành cho yêu cầu đó. Khi nhận ID token, client phải xác minh token và đối chiếu nonce với giá trị đã lưu cho đúng giao dịch đăng nhập.

Việc kiểm tra này liên kết ID token với authentication request cụ thể. Nếu một ID token cũ bị phát lại, được lấy từ giao dịch khác hoặc bị tráo vào callback hiện tại, nonce trong token sẽ không khớp với nonce mà client đang chờ. Client phải từ chối token và không tạo phiên đăng nhập.

Trong module OAuth 2.0/OIDC, nonce là một phần của quá trình xác minh danh tính. Nó bổ sung cho chữ ký, issuer, audience, thời hạn, `state` và PKCE. Mỗi cơ chế bảo vệ một mối liên hệ khác nhau; không thể thay thế lẫn nhau.

## 1. Nonce là gì?

`nonce` (number used once) là một chuỗi ngẫu nhiên, khó đoán, được client tạo mới cho mỗi authentication request. Client gửi nonce trong yêu cầu đến authorization endpoint. Nếu OP chấp nhận yêu cầu OIDC và phát hành ID token, OP đưa giá trị nonce tương ứng vào ID token mà không thay đổi nội dung.

Ví dụ rút gọn:

```text
Authorization request:
  response_type=code
  scope=openid profile
  state=st_8d3...
  nonce=n_4f91...

ID token payload:
  {
    "iss": "https://login.example.net",
    "sub": "user-4821",
    "aud": "work-app",
    "exp": 1796400000,
    "nonce": "n_4f91..."
  }
```

Client lưu nonce đã tạo, gắn với giao dịch đăng nhập. Khi ID token về, client xác minh chữ ký và các claim bắt buộc trước, sau đó so sánh claim `nonce` trong ID token với giá trị của chính giao dịch đó. So sánh phải chính xác; không tự cắt khoảng trắng, đổi chữ hoa/thường, chuẩn hóa Unicode hoặc diễn giải nonce như một URL hay định danh người dùng.

Nonce không phải mật khẩu, client secret hay access token. Biết nonce không tự cho phép một bên đăng nhập hoặc gọi API. Tuy nhiên, nếu nonce dễ đoán, được tái sử dụng hoặc không gắn với đúng giao dịch, nó mất khả năng phân biệt phản hồi hiện tại với phản hồi cũ.

## 2. Nonce bảo vệ mối liên hệ nào?

Giả sử người dùng đăng nhập ứng dụng vào buổi sáng. OP phát hành ID token A với nonce A. Sau đó, một kẻ tấn công cố đưa ID token A vào callback của một lần đăng nhập mới. Client mới đã tạo nonce B. Khi client xác minh ID token A, claim nonce A không khớp nonce B nên phản hồi bị từ chối.

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant B as User Agent
    participant OP as OpenID Provider
    C->>C: Tạo nonce N1 và lưu trong giao dịch T1
    C->>B: Authentication request + nonce N1
    B->>OP: Chuyển yêu cầu OIDC
    OP->>OP: Xác thực người dùng
    OP-->>B: ID token có claim nonce=N1
    B-->>C: Phản hồi của giao dịch T1
    C->>C: Xác minh ID token và so nonce với N1
    C->>C: Chấp nhận nếu mọi kiểm tra đều đạt
```

Nonce gắn ID token với yêu cầu xác thực đã khởi tạo. Nhờ đó, client có thêm căn cứ phát hiện ID token bị phát lại hoặc bị ghép vào một giao dịch khác. Nonce không ngăn kẻ tấn công sử dụng access token đã đánh cắp sau khi token được phát hành; access token cần được bảo vệ bằng các cơ chế riêng.

## 3. Tạo nonce an toàn

Client cần tạo nonce bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG). Không dùng timestamp, số đếm, email, user ID, session ID tuần tự, chuỗi cố định hoặc giá trị suy ra từ dữ liệu công khai.

OIDC yêu cầu nonce có đủ entropy để chống đoán và phát lại; chuẩn không quy định một độ dài cố định áp dụng cho mọi triển khai. Một hướng dẫn thực tế là dùng ít nhất 128 bit ngẫu nhiên, mã hóa thành chuỗi an toàn khi truyền trong URL. Tổ chức có thể chọn entropy cao hơn theo chính sách.

Pseudocode:

```text
nonce_bytes = CSPRNG(16 bytes or more)
nonce = BASE64URL_ENCODE_WITHOUT_PADDING(nonce_bytes)
```

Các nguyên tắc quan trọng:

- Tạo nonce mới cho mỗi authentication request, kể cả khi cùng người dùng đăng nhập lại vào cùng client.
- Không tái sử dụng nonce giữa các tab, thiết bị, phiên hoặc lần thử đăng nhập.
- Lưu nonce gắn với đúng transaction ID, state và issuer dự kiến.
- Giữ nonce đến khi phản hồi được xác minh hoặc giao dịch hết hạn; sau đó xóa hoặc đánh dấu đã dùng.
- Không ghi nonce cùng toàn bộ callback/token vào log. Log vận hành chỉ nên ghi mã giao dịch nội bộ và kết quả kiểm tra đã được làm sạch.
- Nếu yêu cầu bị hủy hoặc hết hạn, không dùng lại nonce cũ cho lần đăng nhập kế tiếp.

Nonce không cần được giữ bí mật như client secret, nhưng phải khó đoán và được quản lý theo từng giao dịch. Nếu nonce bị lộ, việc lộ đơn lẻ không tương đương lộ token; rủi ro chính là kẻ tấn công có thể lợi dụng giá trị dễ đoán hoặc tái sử dụng để làm suy yếu liên kết giữa request và ID token.

## 4. Lưu nonce và gắn với đúng giao dịch

Điểm dễ mắc lỗi không chỉ là tạo nonce yếu, mà còn là lưu nonce không đúng phạm vi. Ứng dụng có thể có nhiều lần đăng nhập đồng thời, nhiều tab hoặc nhiều issuer. Nếu chỉ lưu một biến `current_nonce` dùng chung, lần đăng nhập mới có thể ghi đè nonce của lần trước. Callback đầu tiên khi quay về sẽ đối chiếu với giá trị sai hoặc vô tình dùng nonce thuộc giao dịch khác.

Mỗi lần xác thực cần một bản ghi giao dịch riêng, tối thiểu gồm:

| Trường | Mục đích |
|---|---|
| Transaction ID | Định danh nội bộ cho lần đăng nhập đang chờ. |
| Nonce | Giá trị phải khớp claim `nonce` trong ID token. |
| State | Giá trị dùng để tìm và xác minh callback thuộc giao dịch đã khởi tạo. |
| Issuer dự kiến | OP mà client đã chuyển người dùng đến. |
| Client ID và redirect URI | Ngữ cảnh client và callback đã đăng ký cho giao dịch. |
| Thời điểm tạo/hết hạn | Giới hạn thời gian giao dịch có thể được chấp nhận. |
| Trạng thái | Ví dụ `pending`, `processing`, `consumed` hoặc `expired`. |

Không phải mọi ứng dụng đều cần lưu mọi trường đúng như bảng, nhưng phải có cách xác định duy nhất giao dịch, issuer và nonce cần kiểm tra. Bản ghi cần hết hạn tự động để tránh giữ dữ liệu đăng nhập đang chờ vô thời hạn.

### Web app có backend

Backend có thể lưu nonce trong transaction store phía máy chủ và liên kết giao dịch với phiên trình duyệt đã bắt đầu đăng nhập. Trình duyệt chỉ mang cookie phiên có thuộc tính bảo vệ phù hợp. Khi callback về, backend kiểm tra state, tìm đúng giao dịch, đổi authorization code nếu dùng Code Flow, rồi xác minh nonce trong ID token.

Không nên chỉ lưu nonce trong một cookie không được ràng buộc với phiên hoặc cho phép nhiều giao dịch ghi đè lẫn nhau. Nếu callback dùng `form_post` và cookie `SameSite=Lax` không được gửi trong cross-site POST, cần một cơ chế correlation phù hợp như transaction store và state; không được bỏ kiểm tra nonce hoặc state để xử lý sự cố cookie.

### SPA chạy trong trình duyệt

SPA phải giữ nonce theo từng giao dịch và tránh một biến toàn cục dùng chung. Có thể lưu tạm trong bộ nhớ ứng dụng hoặc dùng một cơ chế giao dịch có thời hạn; cần cân nhắc việc reload trang và nhiều tab. `localStorage` tồn tại lâu và có thể bị JavaScript cùng origin đọc, nên không nên dùng làm nơi lưu mặc định cho dữ liệu nhạy cảm của luồng đăng nhập. XSS có thể đọc dữ liệu trong môi trường JavaScript, vì vậy cần phòng vệ XSS và cân nhắc Backend for Frontend (BFF).

### Ứng dụng mobile và desktop

Ứng dụng native thường mở trình duyệt hệ thống để xác thực. Nonce cần được lưu theo giao dịch trước khi mở user agent, rồi lấy lại khi callback/deep link quay về. Dữ liệu có thể nằm trong bộ nhớ hoặc kho lưu trữ an toàn phù hợp với vòng đời ứng dụng. Cần bảo vệ callback URI, tránh để ứng dụng khác nhận nhầm giao dịch và không dùng một nonce chung cho mọi lần đăng nhập.

### Dịch vụ không có người dùng

Một giao dịch service-to-service dùng Client Credentials thường không có OIDC authentication request và không nhận ID token người dùng. Vì vậy, không có nonce OIDC để kiểm tra trong luồng này. Nếu dịch vụ cần danh tính workload, hãy dùng cơ chế xác thực workload/client phù hợp; không tự thêm nonce OIDC vào một grant không phát hành ID token.

## 5. Kiểm tra nonce trong quy trình xác minh ID token

Nonce chỉ có ý nghĩa khi client xác minh đúng ID token và đúng giao dịch. Không được đọc claim nonce từ một JWT chưa xác minh chữ ký rồi coi đó là bằng chứng đáng tin cậy.

Quy trình tổng quát:

1. Nhận callback và tìm giao dịch đang chờ bằng state hoặc cơ chế correlation tương đương.
2. Kiểm tra state khớp với giao dịch và giao dịch chưa hết hạn/chưa được sử dụng.
3. Nếu dùng Authorization Code Flow, đổi code tại token endpoint theo đúng client, redirect URI và PKCE verifier; nhận ID token từ phản hồi token.
4. Xác minh chữ ký ID token bằng khóa tin cậy lấy từ metadata/JWKS của issuer dự kiến.
5. Kiểm tra `iss`, `aud`, `azp` khi áp dụng, `exp`, `iat` và các điều kiện OIDC liên quan.
6. Kiểm tra claim `nonce` có tồn tại nếu client đã gửi nonce trong authentication request, rồi so sánh chính xác với nonce lưu trong giao dịch.
7. Chỉ khi tất cả điều kiện đều đạt mới đánh dấu giao dịch đã tiêu thụ và tạo phiên đăng nhập.
8. Xóa hoặc vô hiệu hóa nonce/state/verifier tạm thời; không tái sử dụng chúng.

OIDC Core quy định: nếu client gửi `nonce` trong Authentication Request, Authorization Server phải đưa nonce tương ứng vào ID token; client phải kiểm tra giá trị này. Với Implicit Flow, nonce là tham số bắt buộc theo OIDC Core. Với Authorization Code Flow, nonce có thể không bắt buộc trong mọi trường hợp theo đặc tả, nhưng client có thể và thường nên gửi nonce để ràng buộc ID token với yêu cầu xác thực.

### So sánh chính xác

Nonce là một chuỗi opaque. Client so sánh giá trị trong ID token với giá trị đã lưu; không cần giải mã, băm lại hay diễn giải nội dung. Nếu thiếu nonce trong ID token trong khi request đã gửi nonce, hoặc giá trị không khớp, client phải từ chối ID token.

Không chấp nhận các cách “sửa cho khớp” như:

- Bỏ qua nonce vì chữ ký ID token hợp lệ.
- Chấp nhận nonce của một giao dịch đăng nhập khác.
- Cắt bớt ký tự hoặc bỏ khoảng trắng trước khi so sánh.
- Dùng email, `sub` hoặc session ID thay cho nonce.
- Tạo nonce mới sau khi nhận ID token rồi so với token.
- Bỏ qua kiểm tra nonce khi callback đến chậm hoặc người dùng mở nhiều tab.

## 6. Xử lý nonce thiếu, sai hoặc hết hạn

Nếu client đã gửi nonce mà ID token không có claim nonce, hoặc nonce không khớp giao dịch, client phải từ chối phản hồi. Không tạo phiên, không coi người dùng đã đăng nhập và không tiếp tục gọi API bằng token đi kèm phản hồi đó.

Các nguyên nhân có thể gồm:

- ID token bị phát lại từ một lần đăng nhập trước.
- Callback của một tab bị ghép với transaction của tab khác.
- Client ghi đè nonce do dùng biến dùng chung.
- Ứng dụng gửi request đến một OP nhưng xác minh phản hồi theo issuer khác.
- OP hoặc thành phần trung gian trả ID token không gắn với request hiện tại.
- Giao dịch đã hết hạn hoặc nonce đã bị xóa trước khi callback hoàn tất.
- Lỗi triển khai khiến nonce gửi đi khác nonce lưu lại, ví dụ xử lý encoding không nhất quán.

Quy trình xử lý an toàn:

1. Hủy giao dịch hiện tại và không tạo phiên.
2. Đánh dấu transaction đã thất bại/không còn sử dụng; không thử ghép nonce với giao dịch khác.
3. Ghi nhận sự kiện bảo mật với transaction ID, issuer dự kiến và loại lỗi; không ghi ID token, authorization code hoặc dữ liệu nhạy cảm đầy đủ.
4. Thông báo lỗi đăng nhập chung cho người dùng, tránh tiết lộ chi tiết nội bộ.
5. Cho phép người dùng bắt đầu một authentication request mới với state và nonce mới.
6. Nếu lỗi xảy ra lặp lại, kiểm tra correlation, issuer, cấu hình OP, xử lý callback và đồng hồ hệ thống.

Không tự động thử lại bằng nonce cũ. Một giao dịch mới cần nonce mới và state mới. Nếu token request đã tiêu thụ authorization code nhưng bước xác minh ID token thất bại, client cần hủy giao dịch và bắt đầu flow mới theo chính sách; không tái sử dụng code cũ.

## 7. Nonce, state và PKCE khác nhau thế nào?

Ba cơ chế thường được sử dụng cùng nhau trong Authorization Code Flow với OIDC, nhưng bảo vệ các liên kết khác nhau:

| Cơ chế | Giá trị được gửi ở đâu? | Ai kiểm tra? | Mối liên hệ được bảo vệ |
|---|---|---|---|
| `state` | Authentication/authorization request; được trả lại trong callback. | Client. | Callback thuộc giao dịch đã khởi tạo và phiên/trình duyệt phù hợp; giảm CSRF và response injection. |
| `nonce` | Authentication request; OP phản ánh vào claim trong ID token. | OIDC client. | ID token thuộc đúng yêu cầu xác thực; giảm replay hoặc token substitution. |
| PKCE `code_verifier`/`code_challenge` | Challenge ở authorization request; verifier ở token request. | Authorization Server. | Authorization code chỉ được đổi bởi bên giữ verifier tương ứng. |

Ví dụ: state hợp lệ không chứng minh ID token mới nhận thuộc đúng yêu cầu xác thực nếu nonce không được kiểm tra. Nonce hợp lệ không chứng minh authorization code được đổi bởi đúng client nếu PKCE bị bỏ qua. PKCE đúng không tự chứng minh callback được gắn với đúng phiên nếu client không kiểm tra state hoặc cơ chế chống CSRF tương đương.

Vì vậy, trong một luồng OIDC Code Flow an toàn, client thường tạo state, nonce và PKCE verifier riêng cho cùng transaction, lưu tất cả theo một bản ghi giao dịch và kiểm tra từng giá trị ở đúng bước.

## 8. Nonce và các loại token khác

Nonce OIDC được phản ánh trong ID token. Nó không phải claim bắt buộc của mọi access token, không phải refresh token và không phải session ID. API resource server thường không kiểm tra nonce để quyết định quyền truy cập API; API xác minh access token theo issuer, audience, thời hạn, chữ ký/introspection và quyền.

Nếu một phản hồi có cả ID token và access token, client xác minh nonce trong ID token để gắn danh tính với authentication request. Resource server xác minh access token độc lập. Không chuyển nonce thành một quyền, không dùng nonce làm khóa định danh người dùng và không dựa vào nonce để thu hồi access token.

Nonce cũng không thay thế claim `jti`. `jti` có thể định danh một token để phục vụ audit hoặc cơ chế chống phát lại riêng; nonce gắn ID token với authentication request. Hai claim có thể cùng xuất hiện nhưng không có cùng ý nghĩa.

## 9. Ví dụ xử lý nhiều giao dịch đồng thời

Người dùng mở hai tab của ứng dụng và bắt đầu đăng nhập ở cả hai tab. Tab A tạo transaction A với state A và nonce A. Tab B tạo transaction B với state B và nonce B. Cả hai giao dịch được lưu riêng trong transaction store.

Tab B hoàn tất trước. Callback B mang state B; client tìm transaction B, đổi code và nhận ID token có nonce B. Client xác minh token, đánh dấu transaction B đã dùng và tạo phiên. Sau đó callback A quay về với state A; client vẫn tìm được transaction A và xác minh ID token có nonce A. Hai giao dịch không ghi đè dữ liệu của nhau.

Nếu ứng dụng chỉ có một biến `current_nonce`, tab B có thể ghi đè nonce A. Khi callback A quay về, ứng dụng có thể so nonce A với nonce B, dẫn đến từ chối nhầm; nguy hiểm hơn, nếu triển khai sai và bỏ qua mismatch, có thể chấp nhận ID token trong sai ngữ cảnh. Transaction store theo từng lần đăng nhập giải quyết vấn đề này.

## 10. Kiểm thử nonce

Nên kiểm tra cả trường hợp hợp lệ, lỗi và giao dịch đồng thời:

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| ID token có nonce khớp transaction đang chờ | Tiếp tục các bước xác minh; chỉ đăng nhập khi mọi kiểm tra khác đạt. |
| ID token không có nonce dù request đã gửi nonce | Từ chối ID token và không tạo phiên. |
| Nonce trong ID token khác nonce đã lưu | Từ chối phản hồi; ghi nhận lỗi đã làm sạch. |
| ID token cũ được phát lại trong giao dịch mới | Nonce cũ không khớp nonce mới; từ chối. |
| Callback có state không khớp | Không tìm/không chấp nhận transaction; không xử lý ID token. |
| Giao dịch đã hết hạn hoặc đã tiêu thụ | Từ chối callback lặp lại. |
| Hai tab đăng nhập đồng thời | Mỗi callback chỉ dùng nonce của transaction tương ứng. |
| Hai issuer khác nhau được dùng đồng thời | Nonce và transaction được gắn với issuer dự kiến; token từ issuer sai bị từ chối. |
| Nonce bị thay đổi encoding hoặc cắt ký tự | So sánh chính xác thất bại; không tự chuẩn hóa để chấp nhận. |
| ID token có chữ ký không hợp lệ nhưng nonce khớp | Vẫn từ chối vì nonce không thay thế xác minh chữ ký. |

Kiểm thử nên xác nhận cả trạng thái sau lỗi: không có session mới, transaction bị vô hiệu hóa đúng cách, token không được sử dụng và log không chứa credential nhạy cảm. Với ứng dụng mobile, cần thử callback đến sai ứng dụng hoặc callback lặp. Với SPA, cần thử nhiều tab và reload trang giữa chừng.

## 11. Nguyên tắc cần ghi nhớ

1. Client tạo nonce ngẫu nhiên cho mỗi OIDC authentication request và gửi nó đến OP.
2. Nếu request có nonce, OP phải đưa nonce tương ứng vào ID token và client phải kiểm tra giá trị đó.
3. Nonce trong ID token phải khớp chính xác nonce đã lưu cho đúng transaction; thiếu hoặc sai thì từ chối.
4. Tạo nonce bằng CSPRNG, đủ entropy, không tái sử dụng và gắn với issuer/phiên/giao dịch cụ thể.
5. Quản lý mỗi lần đăng nhập như một transaction riêng để hỗ trợ nhiều tab, thiết bị và issuer đồng thời.
6. Xác minh chữ ký, issuer, audience và thời hạn của ID token trước khi tin claim nonce.
7. State bảo vệ callback và giao dịch redirect; PKCE ràng buộc authorization code; nonce ràng buộc ID token với authentication request.
8. Nonce không bảo vệ access token khỏi bị đánh cắp sau khi phát hành và không thay thế kiểm tra quyền tại API.
9. Khi nonce mismatch, hủy giao dịch, không tạo phiên, ghi log đã làm sạch và yêu cầu một lần đăng nhập mới với nonce mới.

Kiểm tra nonce là một bước nhỏ nhưng có vai trò rõ ràng trong xác minh ID token. Khi nonce được tạo mới, lưu đúng transaction và so khớp sau khi xác minh token, client có thể phát hiện ID token cũ hoặc phản hồi bị ghép sai ngữ cảnh trước khi tạo phiên cho người dùng.
