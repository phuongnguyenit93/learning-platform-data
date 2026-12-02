# Open redirect

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích open redirect là gì và xác định các điểm tạo chuyển hướng trong ứng dụng web.
- Phân biệt redirect hợp lệ theo nghiệp vụ với chuyển hướng tới đích do người dùng kiểm soát.
- Nhận diện tham số như `next`, `returnUrl`, `redirect`, `continue` và các luồng đăng nhập, logout, khôi phục tài khoản có nguy cơ.
- Thiết kế kiểm tra URL dựa trên route nội bộ, allowlist và parser chuẩn.
- Xử lý an toàn scheme, host, port, path, encoding, Unicode, relative URL và redirect chain.
- Bảo vệ redirect trong OAuth/OIDC, SSO, password reset và các tích hợp bên thứ ba.
- Giảm nguy cơ phishing, rò rỉ token, bypass kiểm soát và lạm dụng header Location.
- Kiểm thử, ghi log và theo dõi thay đổi của redirect endpoint trong phạm vi được phê duyệt.

## 1. Open redirect là gì?

**Open redirect** là lỗi xảy ra khi ứng dụng chuyển hướng trình duyệt tới một URL hoặc đích điều hướng do người dùng kiểm soát mà không xác minh đích đó theo chính sách tin cậy. Kẻ tấn công có thể tạo một đường link bắt đầu bằng domain hợp pháp của tổ chức, sau đó khiến người dùng được chuyển tới website bên ngoài do attacker kiểm soát.

Ví dụ minh họa, một ứng dụng có endpoint:

~~~text
https://app.example.test/redirect?next=https://outside.example/
~~~

Nếu endpoint lấy nguyên giá trị `next` rồi trả HTTP redirect, một liên kết mang domain `app.example.test` có thể đưa người dùng sang một domain khác. Người dùng thường tin tưởng domain xuất hiện ban đầu trong email hoặc tin nhắn, nên open redirect có thể hỗ trợ phishing, giả mạo trang đăng nhập hoặc làm giảm độ tin cậy của thương hiệu.

Open redirect thường không tự động cho phép thực thi mã trên server. Tuy vậy, nó có thể trở thành một mắt xích trong đường tấn công: dẫn dụ người dùng tới trang giả mạo, chuyển tiếp thông tin nhạy cảm, lợi dụng luồng OAuth hoặc kết hợp với lỗi khác.

### 1.1. Các vị trí thường xuất hiện

- Tham số `next`, `return`, `returnUrl`, `redirect`, `redirect_uri`, `continue`, `callback` hoặc `destination`.
- Endpoint chuyển tiếp chung sau đăng nhập hoặc logout.
- Trang lỗi, trang xác nhận, trang thanh toán hoặc trang hoàn tất giao dịch.
- Luồng khôi phục mật khẩu, xác minh email và kích hoạt tài khoản.
- OAuth/OIDC authorization callback và liên kết SSO.
- Liên kết rút gọn, tracking click hoặc cổng điều hướng tài liệu.
- Cấu hình redirect trong reverse proxy, web server và framework.
- JavaScript điều hướng dựa trên query parameter hoặc dữ liệu API.

Không phải mọi tham số có tên `redirect` đều có lỗi. Cần kiểm tra cách ứng dụng phân tích, xác minh và sử dụng giá trị đó.

### 1.2. Tác động bảo mật

Open redirect có thể dẫn tới:

- Phishing sử dụng domain đáng tin cậy làm điểm xuất phát.
- Trang đăng nhập giả mạo hoặc trang thu thập credential.
- Lừa người dùng cung cấp OTP, thông tin thanh toán hoặc dữ liệu cá nhân.
- Làm rò rỉ authorization code hoặc token nếu luồng OAuth cấu hình sai.
- Vượt qua một số bộ lọc URL hoặc allowlist yếu.
- Hỗ trợ social engineering, malware delivery hoặc chuỗi tấn công nhiều bước.
- Làm suy giảm uy tín và tăng nguy cơ hỗ trợ khách hàng bị giả mạo.

Mức độ rủi ro phụ thuộc vào domain, vị trí redirect, người dùng có quyền gì, dữ liệu đi qua luồng và khả năng kết hợp với các kiểm soát khác.

## 2. Redirect flow và trust boundary

HTTP redirect thường được thực hiện bằng response 3xx cùng header `Location`. Browser nhận response rồi điều hướng tới URL được chỉ định.

~~~text
User / Browser
      |
      | 1. Request URL with return target
      v
Application endpoint
      |
      | 2. Read and validate target
      |
      +---- unsafe target ----> Reject / safe fallback
      |
      +---- approved target --> 3xx + Location
                                  |
                                  v
                              Browser
                                  |
                                  v
                         Destination website
~~~

Ranh giới tin cậy nằm ở nơi ứng dụng nhận URL hoặc route do client cung cấp và biến nó thành hành động điều hướng. Giá trị đến từ query string, form, cookie, header, database hoặc API đều có thể không đáng tin nếu người dùng có thể tác động tới nguồn đó.

### 2.1. Xác định ai kiểm soát đích đến

Cần trả lời:

- URL do browser gửi, do server tạo hay được lưu từ lần trước?
- Ai có thể tạo hoặc sửa giá trị?
- Giá trị được lưu ở database hay session không?
- Có service hoặc proxy nào thay đổi URL trước khi redirect?
- Redirect có mang theo token, code, state hoặc dữ liệu nhạy cảm không?
- Người dùng có thể chọn tenant, locale, domain hoặc callback không?
- Đích đến có được kiểm tra lại sau khi giải mã và chuẩn hóa không?

Không coi dữ liệu trong database là đáng tin tuyệt đối. Một URL được lưu từ form trước đó vẫn có nguồn gốc từ user input.

### 2.2. Redirect phía server và phía browser

Redirect phía server thường dùng status 3xx và header Location. Redirect phía browser có thể dùng `window.location`, `location.assign`, `location.replace`, meta refresh hoặc điều hướng của framework.

Cả hai đều cần kiểm soát đích đến. Nếu server trả JSON chứa `nextUrl` và frontend điều hướng tới URL đó, kiểm tra ở server vẫn cần thiết và frontend không nên tin dữ liệu đó một cách mù quáng.

## 3. Phân biệt redirect hợp lệ và open redirect

Ứng dụng có nhiều nhu cầu điều hướng hợp lệ:

- Quay lại trang người dùng vừa yêu cầu sau khi đăng nhập.
- Trở về trang chi tiết sau khi lưu biểu mẫu.
- Điều hướng tới trang thanh toán hoặc nhà cung cấp đã cấu hình.
- Chuyển sang locale hoặc subdomain chính thức.
- Quay lại client đã đăng ký sau OAuth/OIDC.

Các trường hợp này chỉ an toàn khi đích được xác định hoặc kiểm tra theo một chính sách rõ ràng.

| Kiểu đích | Ví dụ | Cách xử lý |
|---|---|---|
| Route nội bộ cố định | `/account` | Cho phép theo route/route ID đã định nghĩa |
| Relative path cùng ứng dụng | `/orders/123` | Parse và xác minh là path nội bộ |
| URL tuyệt đối cùng origin | `https://app.example.test/orders` | So khớp origin chính xác sau khi parse |
| Domain bên ngoài đã phê duyệt | `https://payments.partner.test/return` | Allowlist host, scheme, port và path theo tích hợp |
| URL tùy ý do client gửi | Domain bất kỳ | Từ chối hoặc dùng trang trung gian có cảnh báo theo policy |
| URL rút gọn hoặc redirect chain | Link trỏ tiếp qua nhiều domain | Không dựa vào domain ban đầu; kiểm soát từng đích |

Đích hợp lệ cần được xác định từ nghiệp vụ. Không dùng kiểm tra đơn giản như “URL có chứa tên miền của công ty” để quyết định.

## 4. Nguồn input và tham số redirect phổ biến

### 4.1. Query và form parameter

Tên tham số thường gặp:

- `next`, `next_url`, `return`, `return_to`.
- `returnUrl`, `returnURL`, `return_uri`.
- `redirect`, `redirect_url`, `redirect_uri`.
- `continue`, `destination`, `target`, `callback`.
- `success_url`, `failure_url`, `logout_url`.

Tên không quyết định có lỗi hay không. Cần rà soát mọi nơi lấy giá trị và truyền tới API redirect.

### 4.2. Header và cookie

Một số hệ thống dùng header như `Referer`, `Origin`, `Host`, `X-Forwarded-Host` hoặc cookie để quyết định nơi quay lại. Các giá trị này không tự động đáng tin.

- Referer có thể vắng mặt hoặc bị kiểm soát bởi môi trường gửi request.
- Host header có thể bị thay đổi nếu proxy không giới hạn host hợp lệ.
- X-Forwarded-Host chỉ nên được tin từ proxy được cấu hình và xác thực.
- Cookie có thể được người dùng sửa nếu không được bảo vệ bằng chữ ký/MAC và kiểm tra session.

Không lấy URL đích từ header tùy ý rồi trả lại trong Location.

### 4.3. Dữ liệu lưu trữ và API

Một ứng dụng có thể lưu return URL trong profile, database, cache hoặc trạng thái giao dịch. Nếu người dùng có thể sửa trường đó, redirect vẫn là dữ liệu không tin cậy khi được sử dụng sau này.

API trả về `redirectUrl` cũng cần kiểm soát nguồn và contract. Frontend không nên điều hướng tới URL tùy ý chỉ vì nó được trả từ một endpoint nội bộ.

## 5. Kiểm tra URL đúng cách

### 5.1. Dùng URL parser chuẩn

Không kiểm tra URL bằng phép tìm chuỗi đơn giản. Ví dụ, kiểm tra `url.includes("example.test")` có thể chấp nhận domain giả có chứa chuỗi đó ở vị trí không phải hostname.

Dùng parser URL chuẩn của nền tảng để tách:

- Scheme.
- Username/password trong authority nếu có.
- Hostname.
- Port.
- Path.
- Query.
- Fragment.

Sau đó so sánh từng phần với policy. Parser cần được chọn theo nền tảng và dùng nhất quán ở nơi validate và nơi thực hiện redirect.

### 5.2. So khớp origin chính xác

Origin gồm scheme, host và port. Nếu chỉ cho phép quay về ứng dụng hiện tại, so sánh origin đã parse với origin được cấu hình từ server, không dựa vào Host header không tin cậy.

Ví dụ:

~~~javascript
const allowedOrigin = "https://app.example.test";
const target = new URL(candidate, allowedOrigin);

if (target.origin !== allowedOrigin) {
  throw new Error("Redirect target is not allowed");
}

return target.pathname + target.search + target.hash;
~~~

Đoạn mã minh họa ý tưởng parse và so sánh origin. Trong ứng dụng thực tế, cần xác định rõ chính sách với relative path, backslash, credentials, path normalization và URL encoding theo thư viện đang dùng. Không lấy base URL từ request header nếu proxy chưa xác minh host.

### 5.3. Ưu tiên route ID hoặc destination key

Cách đơn giản và dễ kiểm soát là để client gửi một mã đích thay vì URL tự do:

~~~json
{
  "destination": "orders"
}
~~~

Server ánh xạ `orders` tới route nội bộ đã định nghĩa. Với đối tác, dùng key như `payment-provider-a` để ánh xạ tới URL cấu hình đã được phê duyệt.

Cách này giảm sự mơ hồ của URL và tránh việc client điều khiển scheme, hostname hoặc port.

### 5.4. Allowlist chính xác

Nếu nghiệp vụ cần redirect ra domain bên ngoài, allowlist nên xác định:

- Scheme được phép, thường chỉ HTTPS.
- Hostname chính xác hoặc tập hostname con được quản lý rõ.
- Port được phép.
- Path prefix hoặc callback path nếu cần.
- Tích hợp và tenant nào được sử dụng đích đó.
- Có cho phép query parameter nào hay không.
- Cách xử lý redirect tiếp theo từ destination.

Tránh wildcard rộng như cho phép mọi subdomain nếu subdomain có thể do tenant hoặc bên thứ ba kiểm soát.

### 5.5. Từ chối khi không xác minh được

Nếu URL không parse được, thiếu thành phần bắt buộc, có origin không được phép hoặc mâu thuẫn với policy, hãy từ chối và dùng trang an toàn đã cấu hình. Không cố đoán ý định của URL lỗi bằng cách cắt bỏ một phần chuỗi.

## 6. Relative URL, scheme và hostname đặc biệt

URL có nhiều dạng khiến kiểm tra sơ sài dễ sai.

### 6.1. Relative path

Relative path như `/account` thường được dùng để điều hướng nội bộ. Chỉ cho phép dạng path-rooted phù hợp với ứng dụng và kiểm tra rằng sau khi parse, origin vẫn là origin nội bộ.

Các giá trị như `//outside.example` là protocol-relative URL: browser có thể dùng scheme hiện tại nhưng chuyển tới host bên ngoài. Không coi mọi chuỗi bắt đầu bằng dấu gạch chéo là an toàn.

### 6.2. Scheme không phải HTTP

Không cho phép scheme tùy ý như `javascript:`, `data:`, `file:` hoặc custom scheme nếu chức năng không yêu cầu. Redirect tới scheme chủ động có thể kích hoạt hành vi không mong muốn trong browser hoặc ứng dụng native.

Với redirect web thông thường, giới hạn scheme theo policy, thường là HTTPS cho URL tuyệt đối và route tương đối cho nội bộ.

### 6.3. Userinfo và ký tự @

URL có thể chứa phần userinfo trước hostname. Kiểm tra chuỗi bằng mắt hoặc tìm tên miền ở bất kỳ vị trí nào có thể hiểu sai host thật.

Parser cần xác định hostname thực tế. Thường nên từ chối URL có username/password trong authority vì chúng không cần thiết cho điều hướng ứng dụng.

### 6.4. Port và hostname con

So sánh hostname theo ranh giới domain chính xác. `app.example.test.attacker.test` không phải subdomain của `example.test`. Nếu cho phép subdomain, kiểm tra suffix theo ranh giới dấu chấm và quản lý quyền tạo subdomain.

Port cũng thuộc origin. Nếu chỉ cho phép HTTPS trên port chuẩn, từ chối port khác thay vì bỏ qua.

### 6.5. IDN và Unicode

Tên miền quốc tế hóa có thể hiển thị bằng Unicode hoặc dạng ASCII Punycode. Ký tự nhìn giống nhau có thể thuộc bảng chữ cái khác nhau.

Khi allowlist hostname, chuẩn hóa theo quy tắc IDNA của nền tảng và so sánh dạng canonical đã xác định. Không so sánh trực quan hoặc chuyển đổi tùy tiện. Với đích hiển thị cho người dùng, cân nhắc hiển thị hostname chuẩn hóa để họ nhận biết domain.

## 7. Encoding, normalization và parser differential

Một URL có thể được encode nhiều lần hoặc được diễn giải khác nhau giữa proxy, framework, ứng dụng và browser.

Các điểm cần kiểm tra:

- Percent-encoding trong path và query.
- Double decoding hoặc decode ở nhiều lớp.
- Backslash và slash trong parser của nền tảng.
- Dấu chấm, path segment `.` và `..`.
- Unicode normalization và IDN.
- Whitespace, control character và ký tự null.
- URL có nhiều dấu phân cách hoặc authority mơ hồ.
- Khác biệt giữa URL parser của server và browser.

Quy trình an toàn:

1. Nhận giá trị theo encoding của request contract.
2. Parse bằng thư viện chuẩn một lần theo quy tắc đã xác định.
3. Chuẩn hóa thành biểu diễn canonical.
4. Kiểm tra scheme, origin, host, port và path.
5. Tạo Location từ giá trị đã parse hoặc từ route ID.
6. Không decode lại sau validation.
7. Kiểm tra end-to-end bằng browser và framework thực tế.

Không viết regex để tự parse toàn bộ cú pháp URL. Parser khác nhau có thể diễn giải cùng chuỗi theo cách khác; hãy dùng một quy tắc canonical thống nhất và kiểm tra kết quả cuối cùng mà browser nhận được.

## 8. Open redirect trong luồng đăng nhập

### 8.1. Return URL sau login

Một ứng dụng thường muốn đưa người dùng trở lại trang họ yêu cầu trước khi đăng nhập. Nếu lưu URL tùy ý từ request rồi redirect sau khi xác thực, endpoint login có thể trở thành open redirect.

Cách an toàn:

- Lưu route nội bộ hoặc resource ID trong session phía server.
- Ràng buộc trạng thái với phiên đăng nhập.
- Kiểm tra lại đích khi sử dụng.
- Dùng fallback route cố định nếu không có đích hợp lệ.
- Không tin URL được gửi lại từ hidden field hoặc query parameter.

### 8.2. Redirect sau logout

Sau logout, ứng dụng có thể điều hướng tới trang đăng nhập, portal hoặc nhà cung cấp danh tính. Không cho client truyền URL tùy ý vào logout endpoint.

Nếu cần chọn nơi quay lại, dùng destination key hoặc allowlist chính xác. Đăng xuất không nên biến thành endpoint chuyển tiếp miễn phí tới domain bất kỳ.

### 8.3. Password reset và email verification

Link đặt lại mật khẩu hoặc xác minh email thường mang token có giá trị cao. Nếu luồng cho phép tham số redirect tùy ý, token hoặc trạng thái có thể bị gửi tới domain không được phép tùy theo cách xây dựng URL.

- Gắn token với đúng account và purpose.
- Giới hạn thời gian và số lần sử dụng.
- Không đưa token vào redirect URL bên ngoài.
- Không để trang trung gian chuyển tiếp query chứa secret.
- Dùng callback nội bộ cố định hoặc destination đã đăng ký.
- Sau khi hoàn tất, xóa token khỏi URL/history theo thiết kế phù hợp.

### 8.4. Trang lỗi và thông báo

Một số ứng dụng dùng tham số `continue` để quay lại trang sau lỗi. Không phản chiếu URL đó vào Location nếu chưa kiểm tra. Trang lỗi cũng có thể được dùng làm điểm đầu trong phishing nếu hiển thị thông điệp đáng tin trước khi chuyển sang domain ngoài.

## 9. OAuth 2.0, OpenID Connect và SSO

Redirect là thành phần cốt lõi của các flow OAuth/OIDC. Open redirect trong hoặc xung quanh authorization flow có thể ảnh hưởng tới authorization code, token hoặc phiên đăng nhập.

### 9.1. Redirect URI phải được đăng ký

Authorization server cần so khớp `redirect_uri` với URI đã đăng ký cho client theo quy tắc chính xác của profile và triển khai. Không chấp nhận wildcard rộng hoặc URL bất kỳ do client gửi.

- Đăng ký callback cụ thể cho từng client và môi trường.
- So khớp chính xác theo yêu cầu của OAuth provider.
- Không cho callback trỏ tới open redirect trên domain hợp pháp.
- Tách callback production khỏi staging và development.
- Review thay đổi redirect URI như thay đổi bảo mật.

### 9.2. Không dùng open redirect làm callback trung gian

Một client có thể đăng ký callback là endpoint hợp pháp rồi endpoint đó chuyển tiếp authorization response tới URL khác do client cung cấp. Điều này có thể làm mất hiệu lực của việc kiểm tra redirect URI ở authorization server.

Callback nên xử lý response tại endpoint đã đăng ký và hoàn tất flow trong cùng trust boundary. Nếu cần điều hướng sau đăng nhập, dùng route nội bộ hoặc trạng thái đã ràng buộc với session.

### 9.3. State và PKCE

- `state` cần được tạo ngẫu nhiên, ràng buộc với phiên và xác minh khi callback trở về.
- PKCE ràng buộc authorization code với client verifier.
- `nonce` được dùng trong OIDC theo flow để ràng buộc ID token với giao dịch.
- Các giá trị này không thay thế việc xác minh redirect URI.
- Không dùng state như một URL tự do hoặc nơi chứa destination chưa kiểm tra.

### 9.4. RelayState và SAML

Trong SAML, RelayState có thể mang trạng thái hoặc thông tin điều hướng. Không dùng RelayState làm URL tùy ý. Hãy ràng buộc với AuthnRequest hoặc session, giới hạn giá trị và ánh xạ sang route nội bộ hoặc đích được phê duyệt.

## 10. Redirect chain và dịch vụ bên ngoài

Một URL được allowlist có thể tự chuyển hướng sang nơi khác. Nếu ứng dụng hoặc browser đi theo nhiều redirect, đích cuối có thể khác với đích ban đầu.

### 10.1. Kiểm soát redirect chain

- Không giả định host đầu tiên là host cuối cùng.
- Với dịch vụ tích hợp, cấu hình callback và destination cụ thể.
- Nếu backend theo redirect, xác minh lại từng hop và giới hạn số lần.
- Không chuyển tiếp Authorization header, cookie hoặc secret sang host khác.
- Giới hạn scheme, host, port và response size.
- Ghi nhận redirect chain trong môi trường kiểm thử khi cần.

### 10.2. Phân biệt open redirect với SSRF

Open redirect điều khiển browser hoặc client điều hướng tới đích. SSRF xảy ra khi server gửi request tới URL do attacker kiểm soát. Một tính năng redirect thường không tự tạo SSRF, nhưng cùng một input URL có thể được sử dụng ở cả hai nơi nếu ứng dụng có chức năng fetch hoặc preview.

Nếu backend tải URL, cần áp dụng SSRF controls riêng như egress restriction, chặn IP nội bộ, xử lý DNS/redirect và giới hạn response. Không coi kiểm tra open redirect là đủ cho SSRF.

### 10.3. URL shortener và click tracking

Dịch vụ rút gọn link hoặc tracking click thường có mục đích chuyển hướng ra ngoài. Cần chống lạm dụng domain tổ chức để che giấu destination độc hại:

- Chỉ cho phép URL theo policy hoặc yêu cầu review.
- Hiển thị domain đích trước khi chuyển nếu phù hợp.
- Có cơ chế báo cáo và vô hiệu hóa link.
- Theo dõi hành vi lạm dụng theo account và tenant.
- Không cho phép domain nội bộ hoặc scheme nguy hiểm.

## 11. Thiết kế redirect an toàn

### 11.1. Ưu tiên destination key

Thay vì nhận URL tự do, nhận một lựa chọn có tên:

~~~json
{
  "destination": "dashboard"
}
~~~

Server ánh xạ key sang route nội bộ. Với tích hợp bên ngoài, key được ánh xạ tới cấu hình đã được phê duyệt và có owner.

### 11.2. Safe redirect helper

Tạo một helper tập trung để:

- Parse URL theo thư viện chuẩn.
- Chỉ cho phép route nội bộ hoặc origin allowlist.
- Từ chối scheme, host, port và path ngoài policy.
- Xử lý relative path theo quy tắc rõ.
- Trả fallback cố định nếu input không hợp lệ.
- Ghi log quyết định mà không lưu token hoặc dữ liệu nhạy cảm.

Không để mỗi controller tự viết một cách kiểm tra khác nhau.

### 11.3. Fallback an toàn

Nếu đích không hợp lệ, chuyển tới trang mặc định cùng origin hoặc trả lỗi phù hợp. Không fallback về URL từ Referer hoặc Host header nếu chúng chưa được xác minh.

Fallback nên nhất quán để không tạo ra một đường redirect thứ hai không được kiểm soát.

### 11.4. Redirect allowlist có owner

Danh sách domain ngoài cần có:

- Mục đích tích hợp.
- Owner nghiệp vụ và kỹ thuật.
- Hostname và scheme chính xác.
- Path hoặc callback được phép.
- Tenant/client được dùng.
- Thời hạn review và cách thu hồi.
- Bằng chứng xác minh quyền sở hữu destination.

Không thêm domain chỉ để giải quyết lỗi tạm thời mà không xác định owner.

## 12. Framework và triển khai

Framework thường cung cấp hàm redirect nhưng không nhất thiết tự xác minh đích theo nghiệp vụ. Cần đọc tài liệu framework và kiểm tra hành vi phiên bản đang dùng.

### 12.1. Nguyên tắc triển khai

- Dùng API redirect chính thức của framework.
- Truyền vào route nội bộ hoặc URL đã được validate.
- Không ghép chuỗi Location thủ công từ input.
- Không tin `Host` hoặc `X-Forwarded-Host` nếu proxy chưa được cấu hình trusted.
- Kiểm tra cách framework parse relative URL và protocol-relative URL.
- Xử lý exception khi URL không hợp lệ.
- Kiểm thử qua reverse proxy và production-like configuration.

### 12.2. Pseudocode an toàn

~~~text
function redirectAfterAction(request):
    destinationKey = request.get("destination")

    route = approvedRoutes.lookup(destinationKey)
    if route is not found:
        return redirectToFixedLocalHome()

    return frameworkRedirect(route)
~~~

Nếu nghiệp vụ bắt buộc nhận URL:

~~~text
function safeRedirect(candidate):
    parsed = standardUrlParser.parse(candidate)

    if parse failed:
        return fixedLocalFallback

    if parsed.scheme is not allowed:
        return fixedLocalFallback

    if parsed.origin is not exact approved origin:
        return fixedLocalFallback

    if parsed contains userinfo:
        return fixedLocalFallback

    return redirectToCanonicalApprovedUrl(parsed)
~~~

Pseudocode mô tả nguyên tắc. Quy tắc cụ thể cần phù hợp với parser và framework thực tế.

### 12.3. Header Location

Không tự nối dữ liệu chưa kiểm tra vào header Location. Từ chối ký tự điều khiển và giá trị bất thường theo framework; dùng API response header an toàn để tránh lỗi header injection. Redirect target vẫn cần validation độc lập.

## 13. Kiểm thử open redirect có phạm vi

Kiểm thử phải xác định rõ ứng dụng, endpoint, môi trường, role, flow đăng nhập và domain được phép. Chỉ dùng domain thử nghiệm do tổ chức kiểm soát hoặc route giả lập; không dẫn người dùng thật tới website độc hại.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Absolute URL | URL ngoài allowlist | Bị từ chối hoặc dùng fallback |
| Same-origin | URL tuyệt đối cùng origin đã cấu hình | Được phép nếu path hợp lệ |
| Relative path | Path nội bộ | Được phép theo policy |
| Protocol-relative | URL bắt đầu bằng `//` | Không được vượt origin |
| Scheme | javascript/data/file/custom scheme | Bị từ chối nếu không được hỗ trợ rõ |
| Hostname lookalike | Host có chuỗi domain hợp pháp nhưng thuộc domain khác | Bị từ chối |
| Subdomain | Subdomain không được quản lý hoặc không nằm trong allowlist | Bị từ chối |
| Port | Port ngoài policy | Bị từ chối |
| Userinfo | URL có username/password trước hostname | Bị từ chối |
| Encoding | Percent-encoding, double encoding, backslash và Unicode | Kết quả canonical nhất quán; không bypass |
| Path | Path traversal hoặc path ngoài route cho phép | Bị từ chối |
| Header source | Host, Referer hoặc X-Forwarded-Host bị thay đổi | Không quyết định redirect nếu chưa tin cậy |
| Login/logout | Return target do client gửi | Chỉ route/session đã xác minh |
| OAuth/OIDC | redirect_uri không đăng ký hoặc callback qua open redirect | Authorization server/client từ chối |
| SAML | RelayState ngoài transaction/policy | Không redirect tới đích ngoài |
| Redirect chain | Destination hợp lệ chuyển tiếp tới host khác | Hành vi theo policy; không rò rỉ credential |
| Client-side redirect | API trả URL không tin cậy cho frontend | Frontend không điều hướng tùy tiện |
| Error handling | URL lỗi hoặc parse exception | Fallback an toàn, không lộ stack trace |

### 13.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm endpoint login, logout, reset password hoặc email verification.
- Thêm tham số return URL hoặc callback.
- Thêm OAuth/OIDC client, SAML IdP/SP hoặc nhà cung cấp mới.
- Thay URL parser, framework hoặc reverse proxy.
- Thay allowlist domain, subdomain hoặc port.
- Thêm click tracking, URL shortener hoặc link preview.
- Thay cách frontend điều hướng dựa trên API response.
- Thay cấu hình Host, trusted proxy hoặc forwarded header.

Mỗi phát hiện cần gắn với endpoint, tham số, nguồn dữ liệu, đích thực tế, flow, owner và kết quả xác minh lại.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện cần ghi

- Endpoint và HTTP method.
- Actor, client và tenant đã xác minh.
- Tham số redirect theo dạng đã redacted hoặc destination key.
- Quyết định allow/reject và policy rule.
- Host/origin đã chuẩn hóa khi cần điều tra.
- Flow liên quan như login, logout, reset password hoặc OAuth callback.
- Correlation ID và thời điểm.
- Thay đổi allowlist, callback hoặc redirect configuration.

Không ghi access token, authorization code, password reset token, session cookie hoặc toàn bộ query string nhạy cảm. Nếu cần giữ bằng chứng URL, loại bỏ secret và giới hạn quyền truy cập log.

### 14.2. Dấu hiệu cần cảnh báo

- Redirect tới domain ngoài allowlist.
- Một account tạo nhiều link redirect bất thường.
- Thay đổi allowlist hoặc callback ngoài quy trình.
- Nhiều request thử các biến thể encoding hoặc hostname.
- Redirect endpoint được dùng trong chiến dịch email/phishing.
- OAuth authorization response đi qua endpoint trung gian bất thường.
- Một tenant tạo lượng lớn link tới domain mới.
- Redirect chain vượt số hop hoặc đi tới scheme không mong đợi.

### 14.3. Ứng phó sự cố

1. Xác định endpoint, tham số, actor, tenant và thời gian.
2. Giữ log đã redacted, cấu hình allowlist và bằng chứng redirect.
3. Vô hiệu hóa destination hoặc link bị lạm dụng.
4. Xác định người dùng, email hoặc giao dịch đã đi qua link.
5. Nếu có token/code bị lộ, thu hồi hoặc kết thúc phiên theo cơ chế liên quan.
6. Kiểm tra callback OAuth/SAML và các redirect trung gian.
7. Sửa validation tập trung, route mapping và cấu hình proxy.
8. Kiểm thử lại các trường hợp encoding, host và redirect chain.
9. Cập nhật allowlist, inventory và quy trình review.

## 15. Ví dụ: quay lại trang sau đăng nhập

Giả sử một ứng dụng quản lý khách hàng cho phép người dùng mở một trang được bảo vệ. Khi chưa đăng nhập, ứng dụng chuyển họ tới trang login rồi quay lại sau khi xác thực.

### 15.1. Thiết kế có rủi ro

Client gửi URL đích trong query parameter. Server lưu giá trị này vào session rồi sau đăng nhập chuyển browser tới URL đó mà không kiểm tra. Người dùng có thể nhận một link có domain của ứng dụng nhưng bị chuyển tới website bên ngoài sau khi login.

### 15.2. Thiết kế an toàn hơn

- Server xác định route nội bộ mà người dùng yêu cầu.
- Lưu route ID hoặc path đã canonicalize vào session phía server.
- Ràng buộc giá trị với login transaction.
- Sau đăng nhập, kiểm tra route còn hợp lệ và người dùng có quyền truy cập.
- Nếu giá trị thiếu hoặc không hợp lệ, chuyển tới dashboard mặc định.
- Không chuyển token, code hoặc session secret vào URL đích.

### 15.3. Luồng tham khảo

~~~text
Browser requests protected route
             |
             v
       Authentication check
             |
       +-----+------+
       |            |
    Signed in     Not signed in
       |            |
       v            v
   Serve route   Store local route ID
                    |
                    v
                Login flow
                    |
                    v
             Verify identity
                    |
                    v
          Re-check route + access
                    |
             +------+------+
             |             |
          Allowed        Invalid
             |             |
             v             v
        Local route     Fixed dashboard
~~~

### 15.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Input | Destination key hoặc route nội bộ |
| Session | Ràng buộc return target với transaction |
| Authorization | Kiểm tra quyền trên route/resource sau login |
| Redirect | Framework API và origin/path policy |
| OAuth/SSO | Callback cố định, state/PKCE và URI đã đăng ký |
| Logging | Ghi quyết định và destination đã redacted |
| Operations | Allowlist owner, alert và incident response |

## 16. Sai lầm thường gặp

- **Chỉ kiểm tra chuỗi có chứa domain hợp pháp:** hostname thực tế có thể là domain khác.
- **Cho phép mọi relative-looking URL:** protocol-relative URL có thể đổi host.
- **Dựa vào Referer để quay lại:** header có thể thiếu hoặc không đáng tin.
- **Dùng Host header để tạo base URL:** cấu hình proxy sai có thể làm host do client kiểm soát.
- **Cho phép wildcard subdomain rộng:** subdomain do tenant hoặc bên thứ ba quản lý có thể bị lạm dụng.
- **Chỉ validate trước khi lưu:** dữ liệu có thể bị sửa hoặc thay đổi trước lúc sử dụng; kiểm tra lại tại điểm redirect.
- **Coi OAuth redirect_uri đã được kiểm tra là đủ:** endpoint callback của client có thể tiếp tục redirect tới nơi khác.
- **Dùng state làm URL:** state cần là giá trị ràng buộc giao dịch, không phải destination tự do.
- **Bỏ qua URL encoding và parser differential:** gateway, server và browser có thể hiểu URL khác nhau.
- **Không kiểm tra redirect chain:** đích ban đầu có thể chuyển tiếp sang host ngoài policy.
- **Cho frontend tin redirectUrl từ API:** browser vẫn có thể điều hướng tới URL không được phép.
- **Dùng open redirect để rút gọn link:** domain tổ chức có thể bị lợi dụng để che đích phishing.
- **Không xem xét token trong URL:** query chứa code hoặc reset token có thể bị chuyển tiếp hoặc ghi log.

## 17. Checklist rà soát Open redirect

- [ ] Các endpoint redirect và tham số return/callback được kiểm kê.
- [ ] Nguồn input và actor có thể kiểm soát đích đến được xác định.
- [ ] Ưu tiên route ID hoặc destination key thay cho URL tự do.
- [ ] URL được parse bằng thư viện chuẩn, không kiểm tra bằng substring/regex đơn giản.
- [ ] Scheme, origin, hostname, port và path được so khớp theo policy.
- [ ] Protocol-relative URL, userinfo, IDN và hostname lookalike được xử lý.
- [ ] Encoding, normalization và decoding được thực hiện nhất quán.
- [ ] Không tin Host, Referer hoặc forwarded header nếu proxy chưa được xác minh.
- [ ] Fallback là route nội bộ cố định.
- [ ] Domain ngoài có owner, allowlist chính xác và quy trình review.
- [ ] Redirect target được kiểm tra tại thời điểm sử dụng, kể cả dữ liệu đã lưu.
- [ ] Login, logout, reset password và email verification không nhận đích tùy ý.
- [ ] OAuth/OIDC redirect URI khớp client registration và không qua open redirect.
- [ ] State, PKCE, nonce và SAML RelayState được dùng đúng mục đích.
- [ ] Redirect chain không làm rò rỉ credential hoặc đi ra ngoài policy.
- [ ] Frontend không điều hướng mù quáng theo URL từ API.
- [ ] Location header được tạo bằng framework API và không chứa input chưa kiểm tra.
- [ ] Log ghi quyết định redirect nhưng không lưu token/code/secret.
- [ ] Có cảnh báo cho domain ngoài allowlist và thay đổi callback.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Open redirect xuất hiện khi ứng dụng cho phép dữ liệu không tin cậy quyết định đích điều hướng. Lỗi này có thể hỗ trợ phishing, lừa đảo danh tính và làm suy yếu các luồng đăng nhập hoặc OAuth/SSO. Thiết kế an toàn ưu tiên route nội bộ hoặc destination key, parse URL bằng thư viện chuẩn, kiểm tra origin/host/path theo allowlist, ràng buộc return target với session và dùng fallback cố định. Redirect cần được kiểm tra ở đúng thời điểm sử dụng, ghi nhận có kiểm soát và kiểm thử qua browser cùng các lớp proxy thực tế.

