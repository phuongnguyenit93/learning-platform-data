# Nguy cơ ứng dụng khác chiếm callback

Ứng dụng di động thường dùng trình duyệt hệ thống để người dùng đăng nhập qua OAuth 2.0 hoặc OpenID Connect (OIDC). Sau khi người dùng xác thực và cấp quyền, authorization server chuyển kết quả về ứng dụng qua một redirect URI. Hệ điều hành nhận URI này và mở ứng dụng đã đăng ký xử lý callback.

Nếu một ứng dụng độc hại đăng ký cùng custom URI scheme hoặc tìm cách nhận callback thay ứng dụng thật, nó có thể chặn authorization code. Khi ứng dụng không dùng PKCE đúng cách, kẻ tấn công có thể đổi code lấy token. Bài học giải thích cách callback bị chiếm, các kiểu redirect URI, vai trò của PKCE và những kiểm tra cần thực hiện để bảo vệ luồng đăng nhập trên ứng dụng di động.

## 1. Callback trong luồng Authorization Code của ứng dụng di động

Ứng dụng di động là public client: mã ứng dụng được phân phối đến thiết bị người dùng và không thể giữ một client secret dùng chung như bí mật lâu dài. Theo thực hành tốt cho native app, ứng dụng khởi chạy authorization request bằng external user-agent, thường là trình duyệt hệ thống, rồi nhận phản hồi qua redirect URI đã đăng ký.

Luồng Authorization Code với PKCE có thể tóm tắt như sau:

```text
Ứng dụng di động       Trình duyệt hệ thống       Authorization Server
      |                         |                           |
      |-- tạo verifier/challenge                           |
      |-- mở authorization request ------------------------>|
      |                         |<-- trang đăng nhập -------|
      |                         |--- người dùng xác thực --->|
      |                         |<-- redirect URI + code ----|
      |<-- hệ điều hành chuyển callback --------------------|
      |-- POST code + verifier ----------------------------->|
      |<---------------- access token / ID token ------------|
      |                         |                           |
```

Ứng dụng tạo một `code_verifier` ngẫu nhiên, giữ nó trong bộ nhớ của giao dịch đăng nhập và tính `code_challenge` để gửi trong authorization request. Authorization server gắn challenge với authorization code. Khi nhận callback, ứng dụng gửi code cùng verifier đến token endpoint. Authorization server chỉ cấp token nếu verifier khớp với challenge đã lưu.

Callback thường chứa `code` và `state`, hoặc chứa tham số lỗi như `error`. Callback là dữ liệu đi từ bên ngoài vào ứng dụng; việc hệ điều hành chuyển URI đến đúng ứng dụng không tự chứng minh phản hồi là hợp lệ. Ứng dụng phải xác minh giao dịch và token trước khi tạo phiên đăng nhập.

## 2. Ứng dụng khác chiếm callback bằng cách nào?

Một custom URI scheme là scheme do ứng dụng định nghĩa, ví dụ `com.example.store:/oauth2redirect`. Ứng dụng đăng ký scheme này với hệ điều hành để được mở khi URI tương ứng xuất hiện. Trên một số nền tảng và cấu hình, một ứng dụng khác có thể đăng ký cùng scheme. Khi callback được phát ra, hệ điều hành có thể hiển thị lựa chọn ứng dụng, chuyển đến ứng dụng đăng ký trước hoặc xử lý theo quy tắc riêng của nền tảng.

Kẻ tấn công có thể cài một ứng dụng có cùng scheme để nhận callback trước ứng dụng hợp lệ. Nếu callback chứa authorization code, ứng dụng độc hại có thể đọc code và thử gửi đến token endpoint. Nếu luồng không có PKCE hoặc verifier bị lộ, code có thể bị đổi lấy access token và có thể cả ID token.

Ví dụ callback có nguy cơ bị chặn:

```text
com.example.store:/oauth2redirect?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

Ứng dụng độc hại không cần biết mật khẩu người dùng. Nó chỉ cần nhận được phản hồi chứa code trong lúc người dùng đang hoàn tất đăng nhập. Tùy cách triển khai, việc chiếm callback có thể dẫn đến:

- **Đánh cắp authorization code:** kẻ tấn công thu được code trước ứng dụng hợp lệ.
- **Chiếm phiên đăng nhập:** nếu code đổi được thành token, kẻ tấn công có thể truy cập API trong phạm vi quyền đã cấp.
- **Giả mạo hoặc làm sai lệch phản hồi:** ứng dụng độc hại có thể gửi callback giả để làm ứng dụng thật xử lý nhầm một giao dịch.
- **Từ chối dịch vụ:** ứng dụng hợp lệ không nhận được callback hoặc nhận callback không dùng được.
- **Rò rỉ thông tin:** các tham số callback có thể bị ghi vào log hoặc chuyển tiếp đến thành phần không đáng tin nếu ứng dụng xử lý URI thiếu cẩn trọng.

Reverse-domain scheme như `com.example.store` giúp giảm va chạm tên do nhà phát triển tự chọn, nhưng không chứng minh quyền sở hữu scheme ở cấp hệ điều hành. Ứng dụng khác vẫn có thể cố đăng ký cùng scheme. Vì vậy, custom scheme cần được kết hợp với PKCE và các kiểm tra giao dịch khác.

## 3. Các loại redirect URI thường gặp

Native app có thể dùng một số loại redirect URI. Mỗi loại có đặc tính nhận diện ứng dụng khác nhau:

| Loại redirect URI | Ví dụ | Đặc điểm và rủi ro |
|---|---|---|
| Private-use/custom scheme | `com.example.store:/oauth2redirect` | Dễ tích hợp, nhưng ứng dụng khác có thể đăng ký cùng scheme trên một số nền tảng |
| Claimed HTTPS URI | `https://login.example.com/mobile/callback` | Gắn với domain đã xác minh và liên kết domain với ứng dụng; giảm nguy cơ ứng dụng khác nhận callback |
| Loopback interface | `http://127.0.0.1:51004/callback` | Thường dùng cho native app chạy trên máy tính; ứng dụng tạm mở listener trên loopback, không phải lựa chọn thông thường cho mobile |

**Custom scheme.** Ứng dụng đăng ký scheme riêng với hệ điều hành. Dùng tên scheme có namespace thuộc tổ chức và một callback path rõ ràng. Cách đặt tên tốt giảm nhầm lẫn nhưng không tạo ra cơ chế xác minh quyền sở hữu mạnh. Không gửi token trực tiếp trong URI.

**Claimed HTTPS URI.** Ứng dụng khai báo liên kết giữa domain và package/bundle identity thông qua cơ chế xác minh của nền tảng. Trên iOS, Universal Links dựa vào association file của domain; trên Android, verified App Links dựa vào domain association và xác minh ứng dụng. Khi liên kết được xác minh đúng, hệ điều hành có cơ sở chuyển URL đến ứng dụng đã được domain ủy quyền. Cấu hình sai hoặc association không được xác minh có thể khiến liên kết mở trong trình duyệt hoặc rơi về hành vi khác.

**Loopback redirect.** Đây là lựa chọn phổ biến cho native app trên máy tính để bàn. Ứng dụng mở listener chỉ trên loopback interface và dùng cổng động; authorization server cho phép port thay đổi theo quy tắc của profile native app. Không mở listener trên mọi network interface và không coi loopback là cách callback thông thường của ứng dụng iOS/Android.

Khi có thể triển khai claimed HTTPS redirect URI với domain association được xác minh, loại URI này giúp giảm nguy cơ tranh chấp callback. Với custom scheme, PKCE vẫn là lớp bảo vệ bắt buộc trong luồng Authorization Code của native app.

## 4. PKCE ngăn đánh cắp code như thế nào?

PKCE (Proof Key for Code Exchange, RFC 7636) ràng buộc authorization code với một bí mật ngẫu nhiên chỉ ứng dụng khởi tạo giao dịch biết. Bí mật này là `code_verifier`; ứng dụng gửi giá trị dẫn xuất `code_challenge` trong authorization request.

Với phương thức `S256`, ứng dụng tính:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Authorization request minh họa:

```text
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=com.example.store%3A%2Foauth2redirect&
  scope=openid%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256
```

Khi token request được gửi, ứng dụng cung cấp verifier ban đầu:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-client&
code=AUTHORIZATION_CODE&
redirect_uri=com.example.store%3A%2Foauth2redirect&
code_verifier=ORIGINAL_RANDOM_VERIFIER
```

Authorization server tính lại challenge từ verifier và so khớp với challenge gắn với code. Ứng dụng độc hại có thể nhận được code qua custom scheme, nhưng nếu không lấy được verifier thì không thể hoàn tất việc đổi code.

Để PKCE bảo vệ đúng:

- Tạo verifier bằng bộ sinh số ngẫu nhiên mật mã, đủ độ dài và entropy theo RFC 7636.
- Dùng `S256`; không dùng `plain` khi có thể dùng `S256`.
- Tạo verifier mới cho mỗi authorization request; không tái sử dụng giữa các lần đăng nhập.
- Giữ verifier trong vùng lưu trữ phù hợp với vòng đời giao dịch, không đưa nó vào redirect URI, log, analytics hoặc clipboard.
- Chỉ gửi verifier đến token endpoint qua HTTPS khi đổi đúng authorization code.
- Authorization server phải bắt buộc PKCE cho public native client và từ chối verifier không khớp.

PKCE bảo vệ việc đổi code. Nó không ngăn ứng dụng độc hại làm người dùng mất callback, không tự xác minh issuer của phản hồi và không thay thế kiểm tra `state`, `nonce` hoặc chữ ký ID Token. Nếu verifier bị lộ cùng code, lợi ích bảo vệ sẽ mất.

## 5. Vai trò của `state`, `nonce` và issuer

Ba cơ chế này giải quyết các vấn đề khác nhau trong một giao dịch OIDC:

| Giá trị | Được dùng ở đâu | Mục đích |
|---|---|---|
| `state` | Authorization request và callback | Liên kết phản hồi với giao dịch do ứng dụng khởi tạo, chống CSRF và phản hồi không mong đợi |
| `nonce` | Authorization request và ID Token | Liên kết ID Token với yêu cầu xác thực cụ thể, giảm nguy cơ phát lại ID Token |
| Issuer (`iss`) | Cấu hình authorization server và phản hồi/token | Xác nhận phản hồi đến từ authorization server đã chọn, giảm nguy cơ authorization server mix-up |

Ứng dụng tạo `state` ngẫu nhiên, lưu cùng giao dịch đang chờ và so sánh chính xác khi callback đến. Mỗi state chỉ được dùng một lần; phản hồi không có state, sai state hoặc đã xử lý phải bị từ chối. Không dùng một giá trị cố định cho mọi giao dịch.

Trong OIDC, ứng dụng tạo `nonce` ngẫu nhiên và so khớp với claim `nonce` trong ID Token đã xác minh. `nonce` giúp ràng buộc ID Token với yêu cầu đăng nhập. Không chấp nhận ID Token chỉ vì callback chứa một authorization code hợp lệ.

Với client có thể làm việc với nhiều authorization server, ứng dụng cần phòng vệ authorization server mix-up. Cấu hình issuer phải được gắn với giao dịch ban đầu. Khi authorization response có tham số `iss` theo RFC 9207, kiểm tra nó khớp issuer đã chọn. Có thể dùng redirect URI riêng cho từng authorization server như một biện pháp phân tách bổ sung. Không quyết định token endpoint dựa trên dữ liệu không đáng tin trong callback.

PKCE, state, nonce và issuer validation nên được xem là các lớp bổ trợ. PKCE ràng buộc code với verifier; state ràng buộc callback với giao dịch; nonce ràng buộc ID Token với yêu cầu OIDC; issuer xác định đúng authorization server.

## 6. Xử lý callback an toàn trên thiết bị

Callback là đầu vào không đáng tin ngay cả khi URI được hệ điều hành chuyển đến ứng dụng hợp lệ. Một ứng dụng khác, một trang web hoặc một thành phần trên thiết bị có thể tạo URI giống callback. Ứng dụng cần phân tích URI theo một hợp đồng chặt chẽ trước khi sử dụng bất kỳ tham số nào.

Quy trình nhận callback có thể thực hiện theo thứ tự:

1. **Xác nhận route.** Chỉ xử lý scheme/host/path đã đăng ký cho đúng client. Từ chối URI khác route hoặc có cấu trúc bất thường.
2. **Phân tích tham số có kiểm soát.** Yêu cầu đúng dạng response đã dùng, chẳng hạn `code` và `state`, hoặc `error` và `state`. Từ chối tham số trùng lặp, thiếu giá trị, mã hóa sai hoặc kết hợp `code` và `error` không hợp lệ.
3. **Khớp giao dịch đang chờ.** Tìm giao dịch theo state, kiểm tra state chưa hết hạn và chưa được sử dụng. Không tạo giao dịch mới chỉ vì nhận được callback.
4. **Xác định issuer đã chọn.** Kiểm tra issuer của phản hồi nếu profile cung cấp và lấy token endpoint từ cấu hình tin cậy đã lưu trong giao dịch.
5. **Đổi code bằng PKCE.** Gửi code, redirect URI và verifier tương ứng đến token endpoint. Không gửi code đến endpoint do callback tự chỉ định.
6. **Xác minh token.** Với OIDC, xác minh chữ ký ID Token, issuer, audience, thời hạn và nonce theo quy tắc OIDC. Kiểm tra access token theo cách phù hợp với resource server và profile của nó.
7. **Hoàn tất giao dịch một lần.** Đánh dấu state/code đã dùng, xóa verifier và dữ liệu tạm sau khi giao dịch kết thúc; chỉ khi xác minh thành công mới tạo trạng thái đăng nhập cục bộ.

Không tự động mở URL tùy ý từ tham số callback. Tránh dùng callback làm một open redirect, không đưa code hoặc token vào thông báo lỗi, telemetry hay log ứng dụng. Nếu callback có lỗi OAuth, ứng dụng cần xử lý theo giao dịch đã xác minh và hiển thị thông báo phù hợp mà không tiết lộ dữ liệu nhạy cảm.

## 7. Redirect URI phải khớp với đăng ký

Authorization server phải so khớp redirect URI với giá trị đã đăng ký theo quy tắc chính xác của profile và chính sách bảo mật. Ứng dụng không nên tạo redirect URI từ input bên ngoài hoặc chấp nhận mọi đường dẫn thuộc cùng một domain.

Những lỗi thường gặp gồm:

- Cho phép wildcard quá rộng trong redirect URI, khiến callback có thể bị chuyển đến route do kẻ tấn công kiểm soát.
- Dùng một custom scheme chung như `myapp` mà không có namespace riêng.
- Cho phép callback URL có host hoặc path tùy ý vì chỉ kiểm tra scheme.
- Dùng redirect URI khác nhau ở authorization request và token request.
- Chấp nhận URI có tham số trùng lặp hoặc cách mã hóa khác nhau dẫn đến parser hiểu không thống nhất.
- Dùng URL callback có thể chuyển tiếp authorization code sang một domain khác.

Với Authorization Code flow, token request phải gửi cùng `redirect_uri` đã dùng trong authorization request khi quy tắc của authorization server yêu cầu. Không đổi callback giữa hai bước. Việc so khớp phải nhất quán giữa authorization server và ứng dụng, tránh trường hợp một bên diễn giải URL khác bên kia.

## 8. Vì sao nên dùng trình duyệt hệ thống?

Native app nên dùng external user-agent để xác thực. Trình duyệt hệ thống giữ phiên đăng nhập và các cơ chế bảo vệ của trình duyệt tách biệt với ứng dụng. Ứng dụng không cần đọc mật khẩu người dùng và không thể tùy ý quan sát nội dung đăng nhập.

Embedded WebView do ứng dụng kiểm soát có thể khiến ứng dụng quan sát thông tin xác thực, nội dung trang, cookie hoặc thao tác đăng nhập. Nó cũng làm người dùng khó phân biệt giao diện thật của OP với giao diện giả. Vì vậy, thực hành tốt cho native app khuyến nghị dùng trình duyệt hệ thống hoặc external user-agent phù hợp.

Callback hijacking và WebView là hai rủi ro khác nhau. Dùng trình duyệt hệ thống giúp bảo vệ bước xác thực, còn PKCE và redirect URI an toàn bảo vệ bước trả authorization code về ứng dụng. Một triển khai cần cả hai lớp.

## 9. Ví dụ tình huống và cách phòng vệ

Giả sử ứng dụng `Store` đăng ký custom scheme `com.example.store`. Người dùng cài thêm ứng dụng độc hại `Coupon Helper`, ứng dụng này cũng đăng ký cùng scheme. Khi người dùng đăng nhập Store, authorization server chuyển authorization code về callback. Hệ điều hành có thể chuyển URI cho Coupon Helper hoặc hỏi người dùng chọn ứng dụng.

Nếu Store không dùng PKCE, Coupon Helper có thể thử đổi code tại token endpoint. Nếu Store dùng PKCE S256 và giữ verifier an toàn, Coupon Helper chỉ có code nhưng thiếu verifier nên không đổi được code. Store vẫn cần kiểm tra state để chắc chắn callback thuộc giao dịch do Store khởi tạo và xác minh ID Token/nonce trước khi tạo phiên.

Nếu Store dùng claimed HTTPS redirect URI và domain association được xác minh, hệ điều hành có cơ sở chuyển callback đến ứng dụng được domain ủy quyền. Điều này giảm nguy cơ ứng dụng khác đăng ký cùng custom scheme. Tuy vậy, Store vẫn phải dùng PKCE, state và xác minh token vì redirect URI không thay thế các kiểm tra giao thức.

## 10. Những lỗi triển khai cần tránh

- **Dựa vào custom scheme để xác thực ứng dụng nhận callback:** tên scheme không phải bằng chứng quyền sở hữu. Kết hợp claimed HTTPS khi phù hợp và luôn dùng PKCE.
- **Không dùng PKCE cho native public client:** code có thể bị đánh cắp và đổi lấy token. Bắt buộc PKCE S256 cho Authorization Code flow.
- **Đưa verifier vào callback hoặc lưu ở nơi không an toàn:** kẻ tấn công có cả code và verifier sẽ vượt qua lớp bảo vệ PKCE.
- **Bỏ qua state:** ứng dụng có thể xử lý phản hồi không gắn với giao dịch đã khởi tạo. Tạo state ngẫu nhiên, so khớp và dùng một lần.
- **Bỏ qua nonce trong OIDC:** ID Token có thể không thuộc yêu cầu xác thực hiện tại. Xác minh nonce sau khi xác minh ID Token.
- **Tin issuer hoặc token endpoint từ callback:** có thể dẫn đến authorization server mix-up hoặc gửi code đến endpoint sai. Dùng cấu hình issuer gắn với giao dịch.
- **Chấp nhận redirect URI rộng:** callback có thể bị chuyển hướng đến ứng dụng hoặc website khác. Đăng ký URI cụ thể và so khớp chặt.
- **Dùng embedded WebView để thu thập thông tin đăng nhập:** làm tăng khả năng ứng dụng quan sát thông tin xác thực. Dùng external user-agent.
- **Đăng nhập ngay khi nhận code:** code chưa được đổi bằng verifier và token chưa được xác minh. Chỉ tạo phiên sau khi hoàn tất toàn bộ bước kiểm tra.
- **Ghi code/token vào log:** log có thể trở thành kênh rò rỉ credential. Che hoặc loại bỏ dữ liệu nhạy cảm trong log và telemetry.

## 11. Checklist bảo vệ callback

Trước khi phát hành ứng dụng di động dùng OAuth/OIDC, nhóm phát triển nên xác nhận:

- [ ] Ứng dụng dùng Authorization Code flow với PKCE S256.
- [ ] Verifier có entropy phù hợp, được tạo mới cho từng giao dịch và không bị lộ.
- [ ] Redirect URI được đăng ký chính xác; ưu tiên claimed HTTPS URI với domain association đã xác minh khi nền tảng hỗ trợ.
- [ ] Nếu dùng custom scheme, scheme có namespace riêng và nhóm hiểu rằng scheme không chứng minh quyền sở hữu.
- [ ] Ứng dụng mở external user-agent thay vì thu thập thông tin đăng nhập trong embedded WebView.
- [ ] Callback chỉ chấp nhận route và tham số theo hợp đồng; xử lý an toàn tham số trùng, thiếu hoặc sai định dạng.
- [ ] `state` được tạo ngẫu nhiên, so khớp với giao dịch đang chờ và chỉ dùng một lần.
- [ ] OIDC `nonce` được so khớp trong ID Token đã xác minh.
- [ ] Issuer và token endpoint được lấy từ cấu hình tin cậy; phản hồi được kiểm tra để phòng authorization server mix-up.
- [ ] Token request dùng đúng redirect URI và verifier của giao dịch tương ứng.
- [ ] ID Token được xác minh chữ ký, issuer, audience, thời hạn và nonce trước khi tạo phiên.
- [ ] Authorization code, verifier, access token và ID token không xuất hiện trong log, URL analytics hoặc thông báo lỗi.
- [ ] Kiểm thử trên thiết bị có ứng dụng khác đăng ký cùng custom scheme và các trường hợp callback giả, phát lại, sai state hoặc sai issuer.

Callback interception là rủi ro xuất phát từ việc hệ điều hành chuyển URI giữa nhiều ứng dụng có thể cùng muốn nhận một scheme. PKCE S256 khiến authorization code bị chặn không đủ để lấy token; redirect URI được xác minh, state, nonce và issuer validation bảo đảm phản hồi thuộc đúng giao dịch và đúng authorization server. Ứng dụng chỉ nên tạo phiên sau khi tất cả kiểm tra này thành công.
