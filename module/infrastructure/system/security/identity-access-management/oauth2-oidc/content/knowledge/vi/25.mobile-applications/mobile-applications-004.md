# App-claimed HTTPS redirect, custom URI scheme và loopback

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi áp dụng authorization code, PKCE, scope, access token và ID token cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào cách authorization server chuyển trình duyệt trở lại ứng dụng native sau khi người dùng xác thực hoặc cấp consent.

Ứng dụng native thường là **public client**: mã ứng dụng và cấu hình có thể được trích xuất từ thiết bị, vì vậy không thể bảo vệ một client secret được nhúng trong ứng dụng. Các kiểu redirect phổ biến gồm app-claimed HTTPS link, private-use custom URI scheme và loopback redirect. Mỗi kiểu có cách hệ điều hành định tuyến khác nhau và mức độ bảo đảm khác nhau về quyền sở hữu địa chỉ callback.

Các nguyên tắc trong bài áp dụng cho mọi nền tảng và ngôn ngữ. Android App Links và iOS Universal Links chỉ là ví dụ về cách hệ điều hành xác minh mối liên hệ giữa domain HTTPS và ứng dụng đã đăng ký.

## Vai trò của redirect URI trong OAuth/OIDC native

Trong Authorization Code Flow, ứng dụng chuyển người dùng đến authorization endpoint bằng trình duyệt bên ngoài. Sau khi hoàn tất đăng nhập và consent, authorization server chuyển trình duyệt đến `redirect_uri` đã được đăng ký, thường kèm authorization code và `state`. Ứng dụng nhận callback, kiểm tra giao dịch rồi gửi code cùng `code_verifier` đến token endpoint để đổi token.

Redirect URI là một phần của ranh giới bảo mật. Nếu code được chuyển đến ứng dụng khác hoặc endpoint không đáng tin, bên nhận có thể thử đổi code. Với native public client, luôn dùng Authorization Code với PKCE, ưu tiên phương pháp `S256`. PKCE ràng buộc authorization code với verifier chỉ ứng dụng khởi tạo giao dịch nắm giữ; bên chặn được code nhưng không có verifier không thể đổi code thành token.

PKCE không thay thế việc chọn redirect URI an toàn. Callback sai vẫn có thể gây gián đoạn, làm lộ metadata giao dịch hoặc tạo cơ hội tấn công nếu ứng dụng bỏ qua kiểm tra state, tái sử dụng verifier hay xử lý token không đúng. Hãy kết hợp PKCE, `state`, redirect URI chính xác và xác minh ID token khi dùng OIDC.

## Ba kiểu redirect thường gặp

| Kiểu redirect | Cách hệ điều hành định tuyến | Điểm mạnh | Rủi ro/cân nhắc chính |
|---|---|---|---|
| App-claimed HTTPS link | Hệ điều hành xác minh domain đã liên kết với ứng dụng rồi có thể mở ứng dụng khi URL tương ứng được gọi. | Dùng namespace HTTPS thuộc domain do tổ chức kiểm soát; giảm nguy cơ ứng dụng khác chiếm callback. | Cần cấu hình và xác minh liên kết domain-app đúng; phải xử lý trường hợp app chưa cài hoặc link mở trong browser. |
| Private-use custom URI scheme | Hệ điều hành tìm ứng dụng đăng ký scheme riêng, ví dụ `com.example.app`. | Dễ tích hợp, không cần domain web riêng cho callback. | Ứng dụng khác có thể đăng ký cùng scheme và tranh quyền nhận callback; hành vi chọn ứng dụng tùy nền tảng. |
| Loopback IP redirect | Ứng dụng mở HTTP listener trên loopback của chính thiết bị; browser chuyển hướng đến địa chỉ IP loopback và cổng listener. | Phù hợp ứng dụng native chạy trên desktop có thể mở cổng cục bộ tạm thời. | Cần quản lý listener, cổng động, timeout và xác thực callback; thường không phù hợp với ứng dụng mobile thông thường. |

Không có một kiểu redirect phù hợp cho mọi ứng dụng. Hãy chọn theo nền tảng, khả năng kiểm soát domain, cơ chế liên kết ứng dụng của hệ điều hành và khả năng chạy listener cục bộ.

## 1. App-claimed HTTPS redirect

App-claimed HTTPS redirect dùng một URL HTTPS thuộc domain mà nhà phát triển kiểm soát, đồng thời khai báo với hệ điều hành rằng một ứng dụng cụ thể được phép xử lý một nhóm URL trên domain đó. Hệ điều hành xác minh mối liên kết dựa trên bằng chứng do domain công bố và cấu hình trong ứng dụng.

Ví dụ URI callback:

```text
https://login.example.com/mobile/oauth2/callback
```

Domain `login.example.com` phải được cấu hình để xác nhận ứng dụng hợp lệ. Trên các nền tảng phổ biến, việc này thường gồm hai phía:

- Ứng dụng khai báo domain và phạm vi URL mà nó muốn xử lý trong cấu hình/entitlement của nền tảng.
- Domain công bố tệp liên kết ứng dụng theo định dạng mà nền tảng yêu cầu. Tệp này nêu định danh ứng dụng và các điều kiện cho phép mở link.

Ví dụ khái niệm:

```text
Authorization server
       |
       | redirect: https://login.example.com/mobile/oauth2/callback?code=...&state=...
       v
Operating system checks the verified domain-to-app association
       |
       +---- App installed and URL is covered ----> Open the registered app
       |
       +---- No matching app / association fails -> Open the HTTPS URL in browser
```

### Cách thiết lập và vận hành

1. Chọn domain HTTPS do tổ chức sở hữu hoặc kiểm soát liên tục. Không dùng domain của bên thứ ba mà tổ chức không thể duy trì tệp liên kết.
2. Đăng ký chính xác domain và path callback trong cấu hình ứng dụng theo hướng dẫn của hệ điều hành.
3. Công bố tệp association trên domain tại vị trí và định dạng mà nền tảng yêu cầu; giới hạn đúng application identifier, package/signing identity và path cần thiết.
4. Xác minh liên kết sau khi phát hành, bao gồm môi trường production, staging và các biến thể domain thực sự sử dụng.
5. Đăng ký cùng redirect URI phù hợp tại authorization server. URI gửi trong authorization request phải khớp chính sách đăng ký của server.
6. Kiểm thử cả trường hợp ứng dụng đã cài, chưa cài, association bị lỗi, người dùng chọn mở trong browser và người dùng có nhiều ứng dụng liên quan.

Khi association hợp lệ, hệ điều hành có thể chuyển callback trực tiếp vào ứng dụng đã được xác minh. Nếu ứng dụng chưa cài, URL có thể mở thành trang web. Trang fallback không nên hiển thị hoặc lưu authorization code lâu hơn cần thiết; nếu cần hỗ trợ tiếp tục quy trình, hãy thiết kế rõ cách xử lý an toàn cho cả browser và app.

### Rủi ro và lưu ý

- Nếu domain hết hạn, bị chiếm quyền hoặc tệp association bị thay đổi trái phép, kẻ tấn công có thể ảnh hưởng đến định tuyến link. Bảo vệ DNS, hosting, quyền cập nhật và quy trình phát hành tệp association.
- Chỉ liên kết các path cần thiết. Một association quá rộng có thể khiến ứng dụng nhận nhiều URL ngoài phạm vi callback.
- Kiểm tra scheme, host, port, path và tham số callback trong ứng dụng. Không tin URL chỉ vì hệ điều hành đã mở ứng dụng.
- Dùng HTTPS và xác minh chứng thư ở mọi điểm mạng. Association domain-app không thay thế bảo mật TLS.
- Khi ứng dụng nhận URL từ hệ điều hành, xử lý dữ liệu như input không đáng tin: giới hạn độ dài, parse bằng thư viện URI chuẩn và từ chối cấu trúc không hợp lệ.

App-claimed HTTPS link thường là lựa chọn ưu tiên cho ứng dụng mobile khi tổ chức có thể kiểm soát domain và triển khai liên kết đã xác minh trên nền tảng.

## 2. Private-use custom URI scheme

Custom URI scheme là scheme do ứng dụng hoặc nhà phát triển đặt, không phải `https`. Ví dụ:

```text
com.example.mobile:/oauth2redirect
```

Ứng dụng đăng ký scheme này với hệ điều hành. Khi browser điều hướng đến URL có scheme tương ứng, hệ điều hành tìm ứng dụng có handler phù hợp và chuyển URI cho ứng dụng. Tên scheme thường dùng dạng reverse-domain để giảm khả năng trùng lặp, nhưng đây là quy ước đặt tên chứ không phải bằng chứng sở hữu được xác minh toàn cầu.

### Vì sao có nguy cơ scheme bị chiếm?

Trên nhiều nền tảng, một ứng dụng khác có thể đăng ký cùng custom scheme. Khi có hai ứng dụng cùng nhận một scheme, hệ điều hành có thể hiển thị hộp thoại chọn ứng dụng, chọn theo mặc định hoặc áp dụng hành vi riêng của nền tảng. Một ứng dụng độc hại có thể cố nhận callback trước ứng dụng hợp lệ và đọc authorization code cùng các tham số khác.

PKCE giảm tác động của việc chặn code: ứng dụng độc hại nhận được code nhưng không có `code_verifier` tương ứng, nên authorization server phải từ chối token request của nó. Ứng dụng hợp lệ vẫn có thể đổi code bằng verifier đã giữ. Tuy vậy, scheme collision vẫn có thể gây denial of service, lừa người dùng chọn sai ứng dụng hoặc làm lộ thông tin giao dịch. Không dùng custom scheme mà bỏ PKCE.

### Cách giảm rủi ro

- Chọn scheme có dạng reverse-domain gắn với namespace do tổ chức kiểm soát, ví dụ `com.example.product`; tránh tên chung như `myapp` hoặc `oauth`.
- Đăng ký scheme trên hệ điều hành theo hướng dẫn nền tảng và kiểm thử hành vi khi có ứng dụng khác đăng ký trùng.
- Dùng Authorization Code với PKCE `S256`; tạo verifier mới cho mỗi giao dịch và chỉ giữ verifier trong ứng dụng đã khởi tạo giao dịch.
- Dùng `state` ngẫu nhiên, kiểm tra khớp chính xác với giao dịch đang chờ và từ chối callback cũ hoặc callback không có state.
- Đăng ký redirect URI cụ thể với authorization server và không cho phép redirect tùy ý do người dùng điều khiển.
- Không đặt access token hoặc refresh token trong redirect URI. Chỉ nhận authorization code và tham số cần thiết của giao thức.
- Parse URI bằng thư viện chuẩn; kiểm tra scheme, host nếu có, path, query, số lượng tham số và độ dài. Từ chối tham số trùng lặp hoặc cấu trúc bất thường theo chính sách ứng dụng.
- Không mở URL callback bằng WebView hoặc hiển thị nội dung callback như HTML. Chuyển dữ liệu sang luồng xử lý xác thực đã định nghĩa.

Custom scheme có thể cần thiết khi không có app-claimed HTTPS link hoặc khi nhà cung cấp authorization server yêu cầu. Hãy ghi nhận rõ rủi ro scheme collision và bảo đảm PKCE bắt buộc ở authorization server.

## 3. Loopback IP redirect

Loopback redirect thường được dùng bởi ứng dụng native trên desktop, chẳng hạn công cụ dòng lệnh có trình duyệt hệ thống hoặc ứng dụng cài trên máy tính. Ứng dụng mở một HTTP listener chỉ gắn với giao diện loopback của chính thiết bị, sau đó mở browser đến authorization endpoint. Sau khi người dùng xác thực, authorization server chuyển browser về listener đó.

Ví dụ callback:

```text
http://127.0.0.1:49152/oauth2/callback
http://[::1]:49152/oauth2/callback
```

`127.0.0.1` là địa chỉ loopback IPv4; `::1` là địa chỉ loopback IPv6. Cổng trong ví dụ chỉ minh họa. Ứng dụng thường yêu cầu hệ điều hành cấp một cổng trống tại thời điểm chạy, thay vì cố định một cổng có thể bị tiến trình khác chiếm.

### Quy trình hoạt động

1. Ứng dụng tạo `code_verifier`, `code_challenge` bằng `S256`, `state` và `nonce` nếu dùng OIDC.
2. Ứng dụng mở listener trên loopback, gắn với địa chỉ IP loopback và cổng tạm thời.
3. Ứng dụng tạo redirect URI dùng IP loopback và cổng đã nhận, sau đó đưa URI đó vào authorization request.
4. Ứng dụng mở browser hệ thống tới authorization endpoint. Người dùng xác thực và cấp consent tại authorization server.
5. Authorization server redirect browser về địa chỉ loopback. Listener nhận code, state hoặc thông tin lỗi.
6. Ứng dụng kiểm tra state, dừng listener theo vòng đời đã định và gửi token request gồm code cùng verifier.
7. Authorization server xác minh PKCE và các ràng buộc code trước khi phát token.

### Yêu cầu bảo vệ listener

- Chỉ bind vào địa chỉ loopback cụ thể như `127.0.0.1` hoặc `::1`; không bind `0.0.0.0`, `::` hay giao diện mạng LAN.
- Dùng cổng động do hệ điều hành cấp và truyền đúng redirect URI trong authorization request. Authorization server phải hỗ trợ quy tắc loopback redirect cho native app, bao gồm xử lý port theo đặc tả/chính sách của nó.
- Không dùng `localhost` thay cho IP loopback literal nếu triển khai theo mô hình loopback redirect của RFC 8252; việc phân giải tên có thể khác cấu hình và môi trường.
- Giữ listener hoạt động trong thời gian cần thiết, áp dụng timeout và đóng listener ngay khi hoàn tất hoặc thất bại.
- Chỉ chấp nhận path callback đã định, phương thức và tham số mong đợi; từ chối request không liên quan hoặc callback lặp.
- Kiểm tra `state` trước khi đổi code. PKCE vẫn bắt buộc để chống bên khác quan sát/chặn code.
- Không phục vụ nội dung tùy ý từ listener và không dùng nó làm web server chung. Trả trang hoàn tất tối giản, không đưa token vào HTML hoặc URL tiếp theo.
- Cân nhắc tiến trình cục bộ khác trên cùng thiết bị: loopback không bảo vệ trước malware có quyền truy cập cùng máy hoặc tiến trình có thể chiếm listener trước ứng dụng.

Authorization server có thể cho phép port động đối với loopback redirect của native app, trong khi vẫn yêu cầu địa chỉ IP và path đã đăng ký khớp. Không tự nới lỏng redirect URI cho các client web khác theo cách này. Cần xác nhận chính sách của authorization server thay vì giả định mọi endpoint hỗ trợ port tùy ý.

Loopback redirect thường không phải lựa chọn phù hợp cho mobile app vì hệ điều hành mobile không được thiết kế để ứng dụng giữ một HTTP listener cục bộ như mô hình desktop, và listener có thể bị ảnh hưởng bởi vòng đời ứng dụng, sandbox hoặc trạng thái mạng.

## Dùng trình duyệt bên ngoài cho đăng nhập native

Ứng dụng native nên thực hiện OAuth/OIDC thông qua external user-agent, thường là browser hệ thống hoặc phiên xác thực hệ thống do nền tảng cung cấp. Trình duyệt bên ngoài tách trang đăng nhập khỏi vùng hiển thị do ứng dụng tự kiểm soát, cho phép dùng phiên đăng nhập và cơ chế bảo vệ browser sẵn có.

Không nhúng trang đăng nhập authorization server trong WebView do ứng dụng tự kiểm soát. Embedded user-agent làm người dùng khó xác định mình đang nhập mật khẩu vào bên nào, có thể cho phép ứng dụng quan sát nội dung đăng nhập và cookie, đồng thời làm hỏng SSO hoặc các kiểm soát bảo mật của browser. Dùng external user-agent cùng redirect URI phù hợp và PKCE.

Với cả ba loại redirect:

- Native app là public client; không nhúng client secret.
- Dùng Authorization Code Flow với PKCE `S256`.
- Tạo và xác minh `state`; khi dùng OIDC, tạo và xác minh `nonce` trong ID token.
- Không dùng access token hoặc ID token làm tham số callback thay cho authorization code.
- Kiểm tra issuer, audience, thời hạn, scope và chữ ký token theo vai trò của client/resource server.
- Không ghi code, token, verifier hoặc session identifier vào log, analytics hay crash report.

## So sánh cách chọn redirect

| Tiêu chí | App-claimed HTTPS | Custom URI scheme | Loopback IP |
|---|---|---|---|
| Nền tảng thường dùng | Mobile | Mobile hoặc native khi cần tương thích | Desktop/native app có listener cục bộ |
| Cần domain do tổ chức kiểm soát | Có | Không nhất thiết | Không |
| OS xác minh liên kết app với domain | Có, qua association | Không có bảo đảm tương đương chỉ từ tên scheme | Không; callback đến listener trên loopback |
| Nguy cơ ứng dụng khác nhận callback | Thấp hơn khi association được xác minh đúng | Có nguy cơ scheme collision | Có nguy cơ tiến trình cục bộ chiếm listener hoặc cổng nếu thiết kế kém |
| Cần listener cục bộ | Không | Không | Có |
| Yêu cầu PKCE | Có | Có | Có |
| Xử lý khi ứng dụng chưa cài | Có thể mở trang HTTPS fallback | Thường không có handler tương ứng | Không áp dụng theo cách mobile link |

Nếu có thể xác minh domain-app association ổn định, app-claimed HTTPS thường là lựa chọn phù hợp cho mobile. Custom scheme là lựa chọn tương thích nhưng cần PKCE và xử lý scheme collision. Loopback IP phù hợp với native desktop app có thể mở listener an toàn trên loopback.

## Ví dụ một giao dịch native có PKCE

Giả sử ứng dụng `com.example.mobile` đăng nhập qua authorization server và dùng app-claimed HTTPS callback:

```text
redirect_uri = https://login.example.com/mobile/oauth2/callback
code_verifier = random_value_for_this_transaction
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
state = random_state_for_this_transaction
nonce = random_nonce_for_this_oidc_request
```

Authorization request minh họa:

```text
response_type=code
client_id=com.example.mobile
redirect_uri=https://login.example.com/mobile/oauth2/callback
scope=openid profile orders.read
state=<random-state>
nonce=<random-nonce>
code_challenge=<derived-challenge>
code_challenge_method=S256
```

Khi hệ điều hành mở ứng dụng qua link đã xác minh, ứng dụng parse callback, so khớp state với transaction đang chờ và lấy code. Ứng dụng gửi token request qua HTTPS với `grant_type=authorization_code`, `client_id`, `redirect_uri`, `code` và `code_verifier`. Không gửi client secret. Sau khi nhận token, client xác minh ID token theo OIDC; resource server xác minh access token và quyền cho API.

Nếu callback bị ứng dụng khác nhận do cấu hình custom scheme trùng, ứng dụng kia không có verifier và không thể đổi code nếu authorization server thực thi PKCE đúng. Nếu ứng dụng hợp lệ không nhận được callback, giao dịch cần thất bại an toàn và người dùng có thể bắt đầu lại; không bỏ PKCE hoặc state để khắc phục lỗi định tuyến.

## Lỗi triển khai thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Nhúng client secret trong native app | Secret có thể bị trích xuất từ gói cài đặt hoặc bộ nhớ. | Đăng ký native app là public client; không dựa vào secret nhúng. |
| Dùng WebView nhúng để đăng nhập | Ứng dụng có thể kiểm soát hoặc quan sát trang xác thực; SSO và bảo vệ browser bị suy giảm. | Dùng external user-agent hoặc browser hệ thống. |
| Dùng custom scheme chung như `myapp` | Ứng dụng khác có thể đăng ký trùng và nhận callback. | Dùng scheme reverse-domain, PKCE `S256` và state. Ưu tiên app-claimed HTTPS nếu có thể. |
| Bỏ PKCE vì đã dùng HTTPS redirect | Code vẫn có thể bị chặn hoặc chuyển nhầm; HTTPS không ràng buộc code với ứng dụng. | Bắt buộc Authorization Code với PKCE cho public native client. |
| Coi association link là bằng chứng callback hợp lệ | URL và query vẫn là dữ liệu đầu vào; cấu hình association có thể sai hoặc bị thay đổi. | Kiểm tra state, parse URI nghiêm ngặt và xác minh token. |
| Dùng redirect URI wildcard | Code có thể bị chuyển đến endpoint ngoài dự kiến. | Đăng ký URI cụ thể và xác minh khớp theo chính sách server. |
| Loopback listener bind mọi giao diện | Thiết bị khác trên mạng có thể truy cập listener. | Chỉ bind IP loopback literal, dùng cổng động và timeout ngắn. |
| Giữ loopback listener sau khi hoàn tất | Listener còn mở tạo bề mặt tấn công không cần thiết. | Đóng ngay sau callback hợp lệ hoặc timeout. |
| Không kiểm tra state hoặc nhận callback lặp | Có thể chấp nhận phản hồi giả hoặc xử lý giao dịch nhiều lần. | Ràng buộc state với transaction, đánh dấu một lần và từ chối callback lặp. |
| Ghi code hoặc verifier vào log | Log có thể trở thành nguồn lộ credential giao dịch. | Redact dữ liệu nhạy cảm ở app, browser và backend. |

## Checklist trước khi phát hành

- [ ] Native app được đăng ký là public client; không có client secret nhúng.
- [ ] Dùng external user-agent cho đăng nhập OAuth/OIDC.
- [ ] Authorization Code Flow yêu cầu PKCE và sử dụng `S256`.
- [ ] `code_verifier`, `state` và OIDC `nonce` được tạo mới cho mỗi transaction.
- [ ] Redirect URI được đăng ký chính xác; không có open redirect hoặc wildcard rộng.
- [ ] App-claimed HTTPS association được xác minh ở domain và trong cấu hình ứng dụng.
- [ ] Custom scheme dùng namespace reverse-domain và đã đánh giá scheme collision.
- [ ] Loopback listener chỉ bind `127.0.0.1` hoặc `::1`, dùng port động, timeout và đóng sau callback.
- [ ] Callback kiểm tra scheme/host/path, state, lỗi giao thức và callback lặp.
- [ ] Token request gửi verifier gốc, đúng client ID và redirect URI; không gửi client secret.
- [ ] ID token được xác minh theo OIDC; access token được dùng và xác minh theo audience/API.
- [ ] Không ghi authorization code, token, verifier hoặc session identifier vào log.
- [ ] Kiểm thử trường hợp app chưa cài, association lỗi, scheme trùng, callback sai và người dùng hủy đăng nhập.

App-claimed HTTPS, custom URI scheme và loopback đều là cách đưa browser trở lại native app, nhưng mức độ tin cậy đến từ các cơ chế khác nhau. Chọn redirect theo nền tảng, kiểm soát quyền sở hữu callback, dùng external user-agent và PKCE cho mọi native public client; sau đó xác minh state, token và phiên như một phần của toàn bộ quy trình OIDC/OAuth.
