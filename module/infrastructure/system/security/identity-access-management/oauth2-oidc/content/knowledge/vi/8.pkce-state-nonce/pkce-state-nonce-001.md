# PKCE và bài toán chặn đánh cắp authorization code

Trong OAuth 2.0 Authorization Code Flow, authorization server trả authorization code về client qua redirect URI. Client sau đó gửi code đến token endpoint để đổi lấy access token và, trong luồng OpenID Connect (OIDC), có thể nhận thêm ID token. Authorization code đi qua front-channel nên có nguy cơ bị chặn, sao chép hoặc chuyển nhầm đến ứng dụng khác. Nếu kẻ tấn công lấy được code và đổi được code tại token endpoint, kẻ đó có thể nhận token thay cho client hợp lệ.

Proof Key for Code Exchange (PKCE, đọc là “pixy”, RFC 7636) bổ sung một bí mật tạm thời cho từng giao dịch ủy quyền. Client tạo `code_verifier`, chỉ gửi giá trị dẫn xuất `code_challenge` trong authorization request, rồi chứng minh đang giữ verifier khi đổi code ở token endpoint. Authorization server chỉ cấp token nếu verifier khớp với challenge đã lưu cùng authorization code. Nhờ đó, kẻ chỉ đánh cắp được authorization code sẽ không thể đổi code nếu không có verifier tương ứng.

PKCE đặc biệt quan trọng với public client như ứng dụng mobile và ứng dụng chạy trong trình duyệt, vì các ứng dụng này không thể giữ một client secret dùng chung theo cách bí mật. PKCE cũng nên được dùng cho confidential client để tăng khả năng chống đánh cắp và chặn code injection. PKCE bổ sung cho xác thực client; nó không thay thế việc xác thực confidential client tại token endpoint.

## Bài toán đánh cắp authorization code

Authorization Code Flow tách việc người dùng tương tác với authorization server khỏi việc client đổi code lấy token. Authorization code được trả qua redirect URI, thường bằng redirect của trình duyệt. Một số tình huống có thể làm lộ code:

- Trên mobile, một ứng dụng độc hại có thể cố đăng ký cùng custom URI scheme với ứng dụng hợp lệ để nhận callback.
- Redirect URI hoặc liên kết ứng dụng được cấu hình không an toàn có thể khiến code bị gửi đến nơi không mong muốn.
- Code có thể lọt vào log, lịch sử, telemetry, hệ thống theo dõi lỗi hoặc một thành phần trung gian không được bảo vệ.
- Một kẻ tấn công có thể quan sát được giao dịch và tìm cách chèn code của giao dịch khác vào callback của client (code injection).

Nếu token endpoint chỉ kiểm tra code và client ID mà không có ràng buộc bổ sung, code bị đánh cắp có thể trở thành credential đổi token. Authorization code thường ngắn hạn, chỉ dùng một lần và gắn với client/redirect URI; các biện pháp đó giảm rủi ro nhưng không tự giải quyết việc code bị chặn trước khi sử dụng.

## PKCE hoạt động như thế nào?

PKCE sử dụng hai giá trị:

- `code_verifier`: chuỗi ngẫu nhiên do client tạo cho một giao dịch. Theo RFC 7636, chuỗi có độ dài từ 43 đến 128 ký tự, dùng các ký tự không dành riêng trong URI. Client nên tạo bằng bộ sinh số ngẫu nhiên mật mã.
- `code_challenge`: giá trị dẫn xuất từ verifier, được gửi trong authorization request. Phương thức khuyến nghị là `S256`.

Với `S256`, phép tính là:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

Base64url encoding bỏ dấu padding `=`. Client giữ `code_verifier` trong bộ nhớ hoặc kho lưu trữ tạm an toàn gắn với giao dịch; verifier không được đưa vào authorization URL, redirect URI, log hay front-channel. Authorization server lưu challenge và phương thức của nó cùng authorization code. Khi client đổi code, server tính lại challenge từ verifier nhận được và so sánh với giá trị đã lưu.

`S256` cần được ưu tiên. Phương thức `plain` gửi verifier trực tiếp làm challenge nên không cung cấp lợi ích che giấu trước việc quan sát authorization request; chỉ dùng khi có yêu cầu tương thích đặc biệt và hệ thống có đánh giá rủi ro phù hợp. Client và authorization server không nên âm thầm hạ cấp từ `S256` sang `plain` khi gặp lỗi.

## Quy trình Authorization Code với PKCE

<ol>
  <li>Client tạo một `code_verifier` ngẫu nhiên và duy nhất cho giao dịch, rồi tính `code_challenge` bằng S256.</li>
  <li>Client lưu verifier cùng thông tin giao dịch và chuyển người dùng đến authorization endpoint với `response_type=code`, `client_id`, `redirect_uri`, `scope`, `code_challenge` và `code_challenge_method=S256`.</li>
  <li>Authorization server kiểm tra yêu cầu, xác thực người dùng khi cần và xử lý consent theo chính sách. Server gắn challenge với authorization code mới được phát hành.</li>
  <li>Authorization server chuyển hướng về redirect URI đã đăng ký, kèm authorization code. Client nhận code và xác minh phản hồi thuộc giao dịch đã khởi tạo.</li>
  <li>Client gửi code, `redirect_uri`, `client_id` và `code_verifier` đến token endpoint qua HTTPS. Confidential client còn xác thực bằng phương thức đã đăng ký.</li>
  <li>Authorization server kiểm tra code còn hiệu lực, chưa được dùng, đúng client/redirect URI và verifier tạo ra challenge khớp. Nếu mọi điều kiện hợp lệ, server phát hành token.</li>
</ol>

```mermaid
sequenceDiagram
    participant C as Client
    actor U as Người dùng
    participant AS as Authorization server
    C->>C: Tạo code_verifier ngẫu nhiên
    C->>C: Tính code_challenge = BASE64URL(SHA256(verifier))
    C-->>U: Chuyển hướng với code_challenge và S256
    U->>AS: Authorization request
    AS->>U: Xác thực và consent khi cần
    AS-->>U: Redirect URI + authorization code
    U-->>C: Callback mang code
    C->>AS: Token request + code_verifier
    AS->>AS: Tính challenge và so sánh
    AS-->>C: Token nếu verifier hợp lệ
```

Verifier không đi qua trình duyệt trong authorization request hoặc callback. Kẻ tấn công chỉ quan sát được code và challenge không thể tính ngược verifier từ challenge nếu dùng S256 và verifier có entropy đủ mạnh. Vì vậy, code bị chặn riêng lẻ không đủ để lấy token.

## Ví dụ authorization request và token request

Authorization request minh họa:

```text
GET https://identity.example.com/authorize?
    response_type=code&
    client_id=mobile-calendar&
    redirect_uri=com.example.calendar%3A%2F%2Fcallback&
    scope=openid%20calendar.events.read&
    state=<random-state>&
    nonce=<random-nonce>&
    code_challenge=<base64url-sha256-verifier>&
    code_challenge_method=S256
```

Client tạo verifier độc lập với state và nonce. Ví dụ, một verifier được sinh ngẫu nhiên có thể có dạng chuỗi Base64url 43 ký tự; giá trị thực phải được tạo mới cho từng giao dịch, không dùng hằng số hoặc tái sử dụng giữa người dùng.

Sau khi nhận code ở callback, client đổi code tại token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-calendar&
code=<authorization-code>&
redirect_uri=com.example.calendar%3A%2F%2Fcallback&
code_verifier=<original-code-verifier>
```

Ví dụ trên là public client. Confidential client gửi thêm thông tin xác thực client theo phương thức đã đăng ký. Client secret không nên được nhúng vào ứng dụng mobile hoặc mã JavaScript chạy trong trình duyệt, vì người dùng có thể trích xuất nó.

Nếu verifier bị thiếu, sai hoặc không khớp, token endpoint phải từ chối yêu cầu. Client không được thử lại bằng cách bỏ PKCE, dùng verifier mặc định hoặc chuyển sang một grant yếu hơn để “sửa” lỗi. Client nên kết thúc giao dịch lỗi, xóa dữ liệu tạm và bắt đầu một giao dịch mới nếu người dùng vẫn muốn đăng nhập.

## State, nonce và PKCE giải quyết các vấn đề khác nhau

Ba giá trị thường xuất hiện cùng nhau trong OIDC Authorization Code Flow, nhưng không thể thay thế tùy tiện:

| Giá trị | Được tạo bởi | Gửi ở đâu? | Được kiểm tra ở đâu? | Mục đích chính |
|---|---|---|---|---|
| `state` | Client | Authorization request và phản hồi redirect | Client tại callback | Ràng buộc phản hồi với giao dịch do client khởi tạo, giảm CSRF và nhầm lẫn callback |
| `nonce` | OIDC client | Authorization request; được phản ánh trong ID token | Client khi xác minh ID token | Ràng buộc ID token với yêu cầu xác thực cụ thể, giảm nguy cơ phát lại hoặc chèn ID token |
| `code_verifier` / `code_challenge` | Client | Challenge ở authorization request; verifier ở token request | Authorization server tại token endpoint | Chứng minh client đổi code đang giữ verifier của giao dịch đã khởi tạo |

`state` nên là giá trị khó đoán, duy nhất cho từng giao dịch và được lưu cùng ngữ cảnh giao dịch. Khi nhận callback, client phải so sánh state chính xác, xác nhận giao dịch còn tồn tại và chỉ xử lý một lần. Không nhận một state bất kỳ rồi tiếp tục. PKCE cũng có thể cung cấp bảo vệ CSRF trong một số cấu hình khi authorization server hỗ trợ và bắt buộc xác minh PKCE; tuy nhiên client vẫn nên dùng state để liên kết callback và xử lý giao dịch rõ ràng, đặc biệt khi tương thích với nhiều nhà cung cấp.

`nonce` thuộc OIDC, không phải tham số bắt buộc của OAuth thuần. Khi client gửi nonce, client phải xác minh claim `nonce` trong ID token trùng với giá trị đã lưu cho yêu cầu tương ứng. Kiểm tra nonce diễn ra sau khi xác minh chữ ký và các claim quan trọng khác của ID token. Nonce không thay thế state vì nó được kiểm tra trong ID token, còn state được kiểm tra tại callback.

## PKCE không thay thế các biện pháp bảo vệ khác

PKCE bảo vệ việc đổi authorization code bằng verifier. Nó không tự bảo vệ mọi dữ liệu hoặc mọi bước trong hệ thống. Một thiết kế an toàn vẫn cần:

- **Redirect URI chính xác:** đăng ký và so khớp redirect URI chặt chẽ; tránh wildcard rộng, open redirect và callback không kiểm soát.
- **HTTPS:** bảo vệ giao tiếp với authorization endpoint, token endpoint và callback web; dùng cơ chế liên kết ứng dụng an toàn cho mobile.
- **Authorization code dùng một lần và ngắn hạn:** authorization server từ chối code đã dùng, hết hạn hoặc không gắn với client/redirect URI tương ứng.
- **State và nonce:** kiểm tra state ở callback; với OIDC, kiểm tra nonce trong ID token nếu đã gửi.
- **Bảo vệ verifier:** tạo ngẫu nhiên bằng CSPRNG, giữ bí mật, gắn với đúng giao dịch và xóa sau khi hoàn tất hoặc thất bại.
- **Không hạ cấp PKCE:** yêu cầu và thực thi `S256`; từ chối giao dịch thiếu challenge hoặc dùng phương thức không được phép theo chính sách.
- **Xác thực confidential client:** tiếp tục xác thực client tại token endpoint khi client được đăng ký là confidential.
- **Bảo vệ token:** sau khi đổi code, lưu và sử dụng access token/refresh token theo chính sách riêng; PKCE không ngăn token đã cấp bị đánh cắp.

Đặc biệt, PKCE không sửa được cấu hình issuer sai, audience quá rộng, scope quá lớn, xác minh ID token thiếu sót hoặc resource server không kiểm tra quyền trên đối tượng. Các lớp kiểm soát phải được triển khai đầy đủ ở đúng thành phần.

## Áp dụng theo loại ứng dụng

| Loại client | Cách áp dụng PKCE | Lưu ý triển khai |
|---|---|---|
| Ứng dụng mobile | Dùng Authorization Code Flow với PKCE S256 qua trình duyệt hệ thống | Dùng redirect URI đã đăng ký; ưu tiên Universal Links/App Links hoặc cơ chế callback được nền tảng bảo vệ; không dựa vào client secret nhúng trong app |
| SPA | Dùng Authorization Code Flow với PKCE S256 | Bảo vệ verifier trong giao dịch; giảm nguy cơ XSS và cân nhắc backend-for-frontend để hạn chế token ở trình duyệt |
| Web có backend | Dùng Authorization Code Flow với PKCE; backend có thể là confidential client và xác thực thêm tại token endpoint | Lưu verifier phía server theo session/giao dịch; bảo vệ cookie phiên và callback; xác thực client theo phương thức đăng ký |
| Dịch vụ không có người dùng tương tác | Thường dùng grant dành cho service như Client Credentials khi phù hợp | PKCE gắn với Authorization Code Flow; không thêm PKCE vào một grant không sử dụng authorization code. Bảo vệ credential service bằng cơ chế xác thực client phù hợp |

PKCE không chỉ dành riêng cho ứng dụng mobile hoặc public client. Dùng PKCE cho mọi Authorization Code Flow giúp tạo một lớp bảo vệ thống nhất trước code interception và code injection, kể cả khi client có khả năng xác thực bằng secret hoặc khóa riêng.

## Ví dụ: ứng dụng mobile bị chặn authorization code

Một người dùng cài ứng dụng lịch chính thức và một ứng dụng độc hại trên cùng thiết bị. Ứng dụng chính thức bắt đầu đăng nhập, tạo verifier riêng và gửi challenge S256 đến authorization server. Sau khi người dùng xác thực, authorization server chuyển code về callback. Ứng dụng độc hại có thể tìm cách nhận được code nếu callback dùng custom URI scheme dễ bị tranh chấp.

Ứng dụng độc hại thử gửi code đến token endpoint bằng client ID của ứng dụng chính thức nhưng không có verifier. Authorization server tính challenge từ verifier nhận được; giá trị này không khớp challenge đã lưu với code nên server từ chối. Ứng dụng chính thức vẫn đổi được code bằng verifier gốc.

PKCE giảm tác động của code bị đánh cắp, nhưng ứng dụng vẫn cần callback an toàn, state, nonce trong OIDC, xác minh ID token và bảo vệ token sau khi cấp. Nếu thiết bị hoặc tiến trình ứng dụng chính thức bị chiếm quyền và verifier cũng bị lấy, PKCE không còn ngăn được kẻ tấn công dùng giao dịch đó.

## Những lỗi triển khai cần tránh

- Tái sử dụng cùng một verifier cho nhiều lần đăng nhập hoặc tạo verifier bằng giá trị cố định.
- Dùng `plain` khi có thể dùng `S256`, hoặc cho phép hạ cấp phương thức mà không có chính sách rõ ràng.
- Gửi verifier trong authorization URL, callback, log hoặc telemetry.
- Không gắn verifier với giao dịch cụ thể, khiến callback này có thể dùng verifier của giao dịch khác.
- Chấp nhận callback không có state hoặc state không khớp khi client dựa vào state để liên kết giao dịch.
- Không kiểm tra nonce trong ID token sau khi đã gửi nonce ở authorization request.
- Nghĩ rằng PKCE làm client secret không cần thiết đối với confidential client, hoặc làm mọi token sau khi cấp tự động an toàn.
- Coi PKCE là biện pháp thay thế redirect URI chính xác, HTTPS, xác minh token hoặc kiểm tra quyền API.

## Tự kiểm tra

1. Kẻ tấn công đánh cắp được authorization code nhưng không có `code_verifier`. Vì sao token endpoint từ chối yêu cầu đổi code?
2. `code_challenge` được gửi ở bước nào và `code_verifier` được gửi ở bước nào?
3. Vì sao nên dùng `S256` thay cho `plain`?
4. Phân biệt mục đích của `state`, `nonce` và PKCE.
5. Vì sao ứng dụng mobile không nên dựa vào client secret nhúng trong gói ứng dụng?
6. PKCE có bảo vệ access token sau khi token endpoint đã phát hành không? Giải thích.

Người học nắm vững bài này khi có thể mô tả cách tạo và kiểm tra cặp verifier/challenge, giải thích vì sao code bị chặn không đủ để lấy token, và phân biệt PKCE với state, nonce cùng các lớp bảo vệ còn lại của OAuth 2.0/OIDC.
