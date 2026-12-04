# Redirect_uri_mismatch và URL qua proxy

Lỗi **redirect_uri_mismatch** xuất hiện khi authorization server không chấp nhận giá trị `redirect_uri` trong authorization request. Nguyên nhân thường gặp là URI client gửi khác URI đã đăng ký: sai scheme, host, port, path, dấu gạch chéo cuối, query hoặc cách mã hóa. Trong triển khai sau reverse proxy/load balancer, ứng dụng có thể nhìn thấy địa chỉ nội bộ như `http://oauth-app:8080` trong khi người dùng truy cập bằng URL công khai như `https://portal.example.com`. Nếu ứng dụng tự dựng callback từ request nội bộ hoặc tin nhầm header proxy, URI được gửi đi sẽ không khớp registration.

`redirect_uri` là địa chỉ callback của OAuth/OIDC client. Authorization server chuyển authorization response về URI này sau khi người dùng xác thực hoặc chấp thuận. URI phải thuộc client registration và được kiểm tra trước khi phát hành response. Với Authorization Code Flow, nếu client gửi `redirect_uri` trong authorization request thì token request đổi code cũng phải dùng cùng giá trị theo quy tắc OAuth. Vì vậy, cần kiểm tra cả authorization request, registration và token request.

Cách xử lý đúng là xác định **public callback URL chuẩn** cho từng môi trường, đăng ký chính xác URL đó tại authorization server, cấu hình reverse proxy chuyển tiếp đúng đường dẫn và để ứng dụng chỉ tin thông tin public URL đến từ proxy đã được tin cậy. Không dựng callback từ Host hoặc forwarded header tùy ý do client gửi.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này giải thích cách chẩn đoán redirect URI mismatch cho web, mobile và các ứng dụng sau reverse proxy. Phạm vi là OAuth/OIDC tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## redirect_uri là gì và được dùng ở đâu?

Trong Authorization Code Flow, client gửi authorization request đến authorization endpoint. Request có các tham số như `response_type=code`, `client_id`, `scope`, `state` và `redirect_uri`. Sau khi xử lý request, authorization server trả response về callback URI đã được client đăng ký.

Ví dụ authorization request:

~~~http
GET /authorize?response_type=code&client_id=web-portal&redirect_uri=https%3A%2F%2Fportal.example.com%2Foauth2%2Fcallback&scope=openid%20profile&state=RANDOM_STATE HTTP/1.1
Host: login.example.com
~~~

Sau khi người dùng xác thực, authorization server chuyển browser đến callback:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.com/oauth2/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
~~~

`redirect_uri` không phải URL trang đích tùy ý sau khi đăng nhập. Nó là endpoint cố định của client để nhận authorization response. Nếu sản phẩm cần chuyển người dùng đến trang `/orders` hoặc `/settings` sau khi đăng nhập, hãy lưu đích nội bộ đó trong transaction/state đã bảo vệ và kiểm tra theo allowlist riêng. Không biến tham số redirect callback thành một open redirect.

### Các giá trị phải thống nhất

| Thành phần | Giá trị ví dụ | Yêu cầu |
| --- | --- | --- |
| Client registration | `web-portal` | Registration phải thuộc đúng authorization server/issuer. |
| Registered redirect URI | `https://portal.example.com/oauth2/callback` | URI callback được đăng ký cho client. |
| Authorization request | `redirect_uri=https://portal.example.com/oauth2/callback` | Giá trị phải khớp registration. |
| Token request | `redirect_uri=https://portal.example.com/oauth2/callback` | Nếu đã gửi ở authorization request, phải dùng cùng giá trị khi đổi code. |
| Reverse proxy route | `/oauth2/callback` | Route công khai phải được chuyển đúng đến callback handler nội bộ. |
| Callback handler | `/oauth2/callback` | Ứng dụng phải nhận được response tại route đã công bố. |

Không phải mọi URL bên ngoài đều cần trùng URL nội bộ mà process ứng dụng lắng nghe. Reverse proxy có thể chuyển từ public URL sang internal address. Điều quan trọng là client gửi URI công khai đã đăng ký, còn proxy định tuyến URI đó đến đúng handler.

## Quy tắc so khớp redirect URI

OAuth 2.0 yêu cầu authorization server so sánh redirect URI với giá trị đã đăng ký. Khi một URI đầy đủ được đăng ký, RFC 6749 quy định so sánh bằng simple string comparison. Nhiều provider triển khai kiểm tra chính xác toàn bộ URI. Do đó, đừng dựa vào giả định rằng server sẽ tự chuẩn hóa các URI tương đương về mặt cú pháp.

Ví dụ, các URI sau là những chuỗi khác nhau:

| URI đã đăng ký | URI client gửi | Khác biệt |
| --- | --- | --- |
| `https://portal.example.com/oauth2/callback` | `http://portal.example.com/oauth2/callback` | Scheme HTTP/HTTPS. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com:443/oauth2/callback` | Cổng được ghi tường minh hay ngầm định. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/oauth2/callback/` | Dấu slash cuối. |
| `https://portal.example.com/oauth2/callback` | `https://www.portal.example.com/oauth2/callback` | Host khác. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/signin/callback` | Path khác. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/OAuth2/callback` | Khác chữ hoa/thường trong path. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/oauth2/callback?tenant=acme` | Query component khác. |

Scheme và host có quy tắc không phân biệt hoa/thường ở cấp URI, nhưng registration OAuth có thể áp dụng so sánh chuỗi đơn giản khi URI đầy đủ được đăng ký. Để tránh phụ thuộc vào cách chuẩn hóa riêng của provider, hãy dùng cùng một chuỗi canonical ở registration và request.

### Những chi tiết dễ gây mismatch

- **Scheme:** public callback production thường phải là HTTPS. Ứng dụng phía sau TLS termination có thể nhìn thấy HTTP nội bộ.
- **Host:** `portal.example.com`, `www.portal.example.com` và hostname nội bộ là các giá trị khác nhau.
- **Port:** `:443`, `:8443` hoặc không ghi port có thể không được provider xem là giống nhau.
- **Path:** path có thể bị proxy thêm/bỏ prefix hoặc rewrite.
- **Trailing slash:** `/callback` và `/callback/` khác nhau.
- **Query:** query component trong redirect URI cần ổn định và được đăng ký đúng nếu sử dụng.
- **Encoding:** URI được encode khi đặt bên trong query của authorization request. Cần parse lớp query bên ngoài đúng một lần rồi so sánh giá trị redirect URI; không decode lặp hoặc encode lại tùy tiện.
- **Fragment:** redirect URI không được chứa fragment theo quy tắc OAuth.
- **Whitespace:** khoảng trắng đầu/cuối hoặc ký tự xuống dòng do cấu hình copy/paste có thể làm giá trị khác nhau.

Ví dụ, giá trị URI thực là:

~~~text
https://portal.example.com/oauth2/callback?tenant=acme
~~~

Khi truyền nó làm tham số query `redirect_uri`, dấu `%` và các ký tự dành riêng bên trong URI phải được encode ở lớp query bên ngoài. Đừng so sánh chuỗi hiển thị trong URL request thô với registration trước khi tách và decode đúng lớp tham số. Nhưng cũng không decode giá trị nhiều lần: `%252F` sau một lần parse thành `%2F`; decode thêm lần nữa thành `/`, làm thay đổi URI.

## Lỗi thường gặp khi ứng dụng chạy sau reverse proxy

Một kiến trúc phổ biến:

~~~text
Browser
  |
  | https://portal.example.com/oauth2/login
  v
Public load balancer / reverse proxy
  |
  | http://oauth-app:8080/oauth2/login
  v
Application
~~~

TLS kết thúc ở proxy. Kết nối từ proxy đến application dùng HTTP trong mạng nội bộ. Nếu application tự suy scheme từ kết nối backend, nó có thể dựng callback thành:

~~~text
http://oauth-app:8080/oauth2/callback
~~~

Trong khi authorization server chỉ đăng ký:

~~~text
https://portal.example.com/oauth2/callback
~~~

Hai giá trị khác nhau nên authorization server từ chối request. Đây là một trong những nguyên nhân phổ biến nhất của mismatch sau khi đưa ứng dụng ra sau load balancer hoặc ingress.

### Các header proxy thường gặp

Proxy có thể truyền thông tin URL gốc qua các header như:

- `Forwarded` theo RFC 7239, ví dụ `Forwarded: proto=https;host=portal.example.com`.
- `X-Forwarded-Proto` để chỉ scheme bên ngoài.
- `X-Forwarded-Host` để chỉ host bên ngoài.
- `X-Forwarded-Port` để chỉ port bên ngoài.
- `X-Forwarded-Prefix` là header mở rộng thường dùng để mô tả path prefix đã được proxy thêm hoặc bỏ.

Các header X-Forwarded-* là quy ước triển khai phổ biến, không phải mọi chi tiết đều được chuẩn hóa thống nhất. Ứng dụng chỉ được tin các header này khi request đến từ proxy đã được cấu hình là trusted proxy.

### Không tin forwarded header từ Internet

Attacker có thể gửi request trực tiếp với header giả:

~~~http
GET /login HTTP/1.1
Host: internal-app
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: https
X-Forwarded-Port: 443
~~~

Nếu application tin các header này từ bất kỳ nguồn nào, nó có thể dựng callback trỏ đến host do attacker kiểm soát. Tùy cách triển khai, điều này có thể gây redirect URI mismatch, host-header poisoning, open redirect hoặc gửi authorization response đến nơi không mong muốn.

Proxy biên phải loại bỏ hoặc ghi đè forwarded headers do client bên ngoài gửi, sau đó thiết lập giá trị chuẩn của public request. Application chỉ xử lý forwarded headers từ địa chỉ proxy nằm trong trust configuration. Nếu có nhiều proxy, phải xác định chính xác hop nào được tin và cách chọn giá trị từ chuỗi header; không chọn mù quáng phần tử đầu/cuối.

## Dựng public URL đúng cách

Có hai cách phổ biến để application biết callback URI công khai.

### Cách 1: cấu hình callback URI cố định

Với ứng dụng có hostname và callback path ổn định, cấu hình đầy đủ URI theo môi trường:

~~~text
OAUTH_REDIRECT_URI=https://portal.example.com/oauth2/callback
~~~

Khi tạo authorization request và token request, client dùng chính giá trị này. Đây là cách dễ kiểm soát và ít phụ thuộc request header nhất.

Có thể dùng cấu hình riêng:

| Môi trường | Public redirect URI |
| --- | --- |
| Development | `https://portal-dev.example.net/oauth2/callback` |
| Staging | `https://portal-staging.example.net/oauth2/callback` |
| Production | `https://portal.example.com/oauth2/callback` |

Mỗi môi trường nên có client registration hoặc allowlist URI rõ ràng. Tránh để development callback xuất hiện trong registration production nếu không có nhu cầu và policy cụ thể.

### Cách 2: dựng URI từ request đã được proxy xác thực

Một số hệ thống cần nhiều hostname hoặc tenant-specific domain. Khi đó application có thể dựng external URL từ request context, nhưng chỉ sau khi:

1. Request đến từ trusted proxy.
2. Proxy đã xóa header forwarded do client cung cấp.
3. Proxy ghi đè scheme, host, port và prefix bằng thông tin public đã xác thực/allowlist.
4. Application chỉ tin forwarded headers từ các proxy đã cấu hình.
5. Host được đối chiếu với domain đã provision cho tenant/client.
6. Kết quả URI được so sánh với danh sách redirect URI đã đăng ký trước khi gửi đến authorization server.

Nếu tenant có domain riêng, dùng mapping có kiểm soát:

~~~text
tenant-acme -> https://login.acme.example/oauth2/callback
tenant-beta -> https://sso.beta.example/oauth2/callback
~~~

Không lấy hostname bất kỳ từ Host hoặc X-Forwarded-Host rồi nối thêm callback path. Nếu host không có trong allowlist, từ chối hoặc dùng domain canonical đã provision cho tenant.

## Cấu hình reverse proxy minh họa

Giả sử public hostname là `portal.example.com`, TLS kết thúc tại proxy và application lắng nghe nội bộ ở port 8080. Proxy cần truyền external URL chuẩn cho application và định tuyến callback đến đúng handler.

Ví dụ cấu hình minh họa theo kiểu Nginx:

~~~nginx
server {
    listen 443 ssl;
    server_name portal.example.com;

    location / {
        proxy_pass http://oauth_app;

        # Thiết lập host public đã được cấu hình cho virtual host này.
        proxy_set_header Host portal.example.com;
        proxy_set_header X-Forwarded-Host portal.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Ghi đè header do client gửi; chỉ thêm thông tin hop theo policy.
        proxy_set_header Forwarded "proto=https;host=portal.example.com";
    }
}
~~~

Đây là cấu hình rút gọn để minh họa nguyên tắc, không phải cấu hình production đầy đủ. Cần bổ sung TLS, upstream health, timeouts, security headers và policy mạng phù hợp. Nếu có nhiều domain, mỗi virtual host phải xác định host public hợp lệ riêng; không thay giá trị cố định bằng header tùy ý mà không validate.

Ở phía application:

- Chỉ bật xử lý forwarded headers khi request đến từ proxy tin cậy.
- Giới hạn trusted proxy theo IP/network hoặc cơ chế identity của hạ tầng.
- Không cho phép truy cập trực tiếp từ Internet đến application listener nếu thiết kế yêu cầu mọi request đi qua proxy.
- Không dùng X-Forwarded-For để xác định trust của X-Forwarded-Host nếu chưa hiểu rõ chuỗi proxy.
- Đặt public base URL cố định nếu có thể; chỉ dùng request-derived URL khi thực sự cần.
- Nếu proxy rewrite prefix, cấu hình route/prefix rõ ràng để callback bên ngoài đến đúng handler.

### Proxy bỏ path prefix

Một tình huống khác:

~~~text
Public URL:  https://portal.example.com/auth/oauth2/callback
Internal:    http://oauth-app:8080/oauth2/callback
~~~

Proxy bỏ `/auth` trước khi chuyển request. Nếu application dựng URI từ path nội bộ, nó có thể gửi `/oauth2/callback` thay vì `/auth/oauth2/callback`. Authorization server so sánh với public registration và báo mismatch.

Cần thống nhất một trong hai hướng:

- Application được cấu hình external callback URI có prefix `/auth/oauth2/callback`, còn proxy map URI đó đến internal handler `/oauth2/callback`.
- Application nhận external prefix qua cấu hình/proxy header đã được tin cậy và tạo public URL chính xác.

Không sửa registration thành URL nội bộ chỉ để làm lỗi biến mất. Browser không thể gọi hostname nội bộ, và việc công bố internal address có thể làm lộ cấu trúc mạng.

## Đăng ký redirect URI tại authorization server

Client registration là nguồn chuẩn cho callback URI được phép. Cần đăng ký URI theo đúng loại client và provider.

Một registration minh họa:

~~~text
Client ID: web-portal
Redirect URI:
  https://portal.example.com/oauth2/callback
Post-logout redirect URI:
  https://portal.example.com/logout/callback
~~~

`redirect_uri` và `post_logout_redirect_uri` là hai mục đích khác nhau. OIDC RP-Initiated Logout có quy tắc đăng ký/kiểm tra riêng cho post-logout redirect. Đừng dùng callback OAuth làm URL logout tùy ý hoặc cho phép logout redirect đến domain không được đăng ký.

### Tránh wildcard và redirect URI quá rộng

Không đăng ký các pattern quá rộng như:

~~~text
https://*.example.com/*
https://portal.example.com/*
https://portal.example.com/callback?next=*
~~~

Wildcard có thể cho phép một subdomain bị chiếm hoặc route không an toàn nhận authorization response. Đăng ký URI callback cụ thể cho từng client và môi trường. Nếu provider hỗ trợ nhiều URI, chỉ thêm các URI thực sự cần dùng.

Một callback endpoint không nên chuyển tiếp authorization response đến URL do query parameter `next`, `return_to` hoặc `redirect` chỉ định. Nếu cần chuyển trang sau đăng nhập, xử lý đích nội bộ sau khi transaction hoàn tất và xác minh nó thuộc allowlist.

## redirect_uri trong token request phải khớp authorization request

Với Authorization Code Grant, nếu `redirect_uri` được gửi trong authorization request, client phải gửi giá trị tương ứng trong token request và hai giá trị phải giống nhau theo yêu cầu giao thức. Authorization server kiểm tra code được phát hành cho redirect URI nào.

Ví dụ authorization request:

~~~text
redirect_uri=https://portal.example.com/oauth2/callback
~~~

Token request:

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-portal&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fportal.example.com%2Foauth2%2Fcallback&
code_verifier=ORIGINAL_VERIFIER
~~~

Nếu authorization request dùng URI có slash cuối nhưng token request bỏ slash, token exchange có thể thất bại ngay cả khi authorization server đã chấp nhận authorization request. Vì vậy, lưu redirect URI thực tế vào transaction cùng state và verifier; không dựng lại từ request hiện tại khi callback đến.

## Các tình huống đặc thù

### TLS termination tại load balancer

Public browser kết nối HTTPS đến load balancer; load balancer chuyển HTTP đến application. Application nhìn thấy HTTP và có thể tạo callback sai scheme. Cấu hình public URL cố định hoặc forwarded proto đáng tin cậy; đảm bảo proxy ghi đè header và app chỉ tin proxy.

### Nhiều proxy trong chuỗi

Ví dụ CDN → ingress → service mesh → application. Mỗi hop có thể thêm forwarded header. Cần xác định proxy biên nào thiết lập public host/proto, proxy nội bộ nào được phép thêm thông tin và application đọc đúng giá trị. Nếu một proxy không tin cậy có thể chèn header, attacker có thể ảnh hưởng external URL được dựng.

### Hostname tenant tùy biến

SaaS có thể hỗ trợ `acme.example.com` và `beta.example.net`. Không suy tenant chỉ từ Host header. Tra host trong tenant domain registry đã xác minh, rồi lấy callback URI được provision cho tenant/client. Nếu domain chưa verified hoặc bị disable, không khởi tạo OAuth flow.

### Port động trong loopback redirect của native app

RFC 8252 cho phép native app dùng loopback IP redirect URI với port động trong các trường hợp phù hợp, để ứng dụng mở local listener trên port tạm thời. Đây là ngoại lệ có quy tắc dành cho loopback redirect của native app; không phải lý do để dùng wildcard port cho web callback hoặc cho mọi custom URI. Client phải tuân theo profile/provider và dùng loopback IP literal phù hợp như `127.0.0.1` hoặc `[::1]` theo nền tảng.

### Response mode form_post

Một số OIDC provider gửi authorization response bằng HTTP POST (`form_post`) thay vì query trong redirect. Callback URI vẫn phải được đăng ký phù hợp; reverse proxy/WAF phải cho phép đúng method và body size. Nếu proxy chỉ chuyển GET hoặc chặn POST, URI có thể khớp nhưng callback vẫn thất bại sau khi authorization server trả response. Phân biệt mismatch ở bước authorization request với lỗi routing/method ở bước callback.

## Quy trình chẩn đoán có thứ tự

Khi gặp `redirect_uri_mismatch`, đừng sửa ngẫu nhiên từng header. Thu thập giá trị ở từng ranh giới và đối chiếu theo thứ tự.

### Bước 1: xác định issuer và client registration

- Xác nhận request đến đúng authorization server/issuer.
- Xác nhận `client_id` thuộc đúng môi trường và đúng issuer.
- Mở registration tương ứng và lấy danh sách redirect URI đã đăng ký.
- Kiểm tra registration có được cập nhật ở đúng tenant/project/environment hay không.

Một redirect URI có thể đã được đăng ký ở staging nhưng client production lại gửi request đến issuer hoặc client registration khác.

### Bước 2: xem redirect_uri thực tế trong authorization request

Dùng browser developer tools hoặc log chẩn đoán đã được lọc để xác định tham số `redirect_uri` của request đến authorization endpoint. Parse query string đúng một lần, lấy giá trị tham số rồi so sánh với registration.

Không gửi toàn bộ callback URL hoặc authorization request chứa code/state vào ticket công khai. Chỉ ghi giá trị redirect URI đã được làm sạch; loại authorization code, state, nonce, verifier, cookie và token.

### Bước 3: so sánh từng thành phần

Đặt hai giá trị cạnh nhau:

~~~text
Registered:
https://portal.example.com/auth/oauth2/callback

Sent:
https://portal.example.com/oauth2/callback
~~~

Ở ví dụ này, public path prefix `/auth` đã mất. Kiểm tra scheme, host, port, path, trailing slash, query và encoding. Không dựa vào mắt nhìn nếu URI có ký tự Unicode hoặc percent-encoding; dùng công cụ parse URI và so sánh chuỗi sau một lần parse query parameter.

### Bước 4: kiểm tra proxy và URL mà application nhìn thấy

Kiểm tra:

- Request public đến proxy có đúng HTTPS và hostname không?
- Proxy có ghi đè forwarded headers hay giữ nguyên giá trị do client gửi?
- Application có nhận request từ trusted proxy không?
- Application đang dùng scheme/host/port/path nào để tạo callback?
- Prefix có bị strip/add ở proxy không?
- Có proxy thứ hai ghi đè `Forwarded` hoặc `X-Forwarded-*` không?
- Hostname có bị canonical redirect từ www sang non-www hoặc ngược lại không?

Nếu application có cấu hình public base URL, xác nhận nó khớp registration và deployment hiện tại.

### Bước 5: kiểm tra token request

Nếu authorization request đã thành công nhưng đổi code thất bại, so sánh `redirect_uri` trong token request với giá trị ở authorization transaction. Đảm bảo client dùng giá trị đã lưu ban đầu, không tạo lại dựa trên callback request.

Nếu authorization server trả `invalid_grant` thay vì `redirect_uri_mismatch`, có thể code đã hết hạn/đã dùng, client/redirect URI không khớp hoặc PKCE verifier sai. Đọc error semantics của provider và kiểm tra đúng bước; đừng kết luận mọi lỗi token exchange đều là proxy.

### Bước 6: kiểm tra callback routing sau khi authorization server chấp nhận

Nếu request được chấp nhận nhưng browser không quay lại đúng handler, kiểm tra:

- Proxy route có forward callback path đến đúng service không?
- HTTP method GET/POST có được hỗ trợ theo response mode không?
- WAF có chặn query/body chứa `code`, `state` hoặc `error` không?
- Redirect giữa www/non-www có làm mất query parameters không?
- Callback handler có bị authentication middleware yêu cầu đăng nhập trước khi nhận response không?
- Application có lưu transaction/state qua nhiều instance không?

Đây là lỗi callback delivery, khác với việc authorization server từ chối URI ngay từ authorization request.

## Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có khả năng | Cách xác minh |
| --- | --- | --- |
| Lỗi chỉ xuất hiện sau khi bật HTTPS | App dựng http:// do TLS termination | So sánh public scheme với URI gửi đến AS; kiểm tra trusted forwarded proto. |
| Host trong request là tên service nội bộ | App dùng Host nội bộ từ upstream | Kiểm tra public base URL và forwarded host. |
| Lỗi chỉ xảy ra ở một tenant | Mapping domain/issuer/registration tenant sai | Tra tenant registry và client registration của tenant đó. |
| Lỗi chỉ xảy ra production | Config environment khác staging | So sánh callback URI cấu hình, client ID và issuer. |
| Lỗi xuất hiện sau khi thêm path prefix | Proxy rewrite path hoặc app không biết prefix | So sánh public path và internal route. |
| Chỉ lỗi khi có trailing slash | Registration và app khác slash cuối | So sánh chuỗi đầy đủ. |
| Authorization thành công nhưng token exchange lỗi | Token request dùng redirect URI khác hoặc code/PKCE không hợp lệ | Kiểm tra transaction record và token request đã redacted. |
| Authorization server chấp nhận nhưng callback 404 | Proxy không route callback hoặc path bị strip sai | Kiểm tra ingress route và application access log. |
| Callback POST bị 405 | form_post bị proxy/WAF/app chặn | Kiểm tra response mode và method routing. |
| Host thay đổi theo request không rõ nguồn | Host-header/forwarded-header trust sai | Kiểm tra proxy có strip và overwrite headers không. |
| Login chỉ lỗi khi truy cập qua alias domain | Alias chưa đăng ký hoặc canonical host redirect | Kiểm tra domain mapping và redirect URI cho alias. |

## Log chẩn đoán an toàn

Log cần giúp tìm ra URI sai nhưng không được lưu credential.

Nên ghi:

- Correlation ID của authorization transaction.
- Issuer alias và client ID.
- Redirect URI đã chọn từ cấu hình (nếu policy cho phép log).
- Redirect URI thực tế đã gửi, sau khi loại dữ liệu nhạy cảm ở query.
- Host/proto/port mà application xác định, cùng nguồn giá trị (configured/trusted proxy).
- Proxy route/prefix hoặc deployment version.
- Lý do mismatch ở mức thành phần: scheme, host, port, path, query hoặc registration.
- Thời điểm và môi trường.

Không log:

- Authorization code.
- Access token, refresh token hoặc ID token.
- PKCE verifier.
- Cookie/session ID.
- Client secret hoặc client assertion.
- Toàn bộ callback URL có code/state.
- Request body token endpoint chứa credential.

Nếu cần so sánh chính xác, có thể log một fingerprint/hash của URI đã chuẩn hóa theo quy tắc nội bộ và giữ bản URI trong cấu hình kiểm soát truy cập. Nhưng không tự chuẩn hóa trước khi so sánh với provider; hash chỉ phục vụ đối chiếu an toàn, không thay quy tắc exact matching.

## Pseudocode tạo callback an toàn

Pseudocode minh họa cách ưu tiên cấu hình public callback và chỉ dùng request-derived URL khi host được xác minh:

~~~text
function resolve_redirect_uri(request, transaction):
    client_config = load_client_config(transaction.issuer, transaction.client_id)

    if client_config.redirect_uri_is_fixed:
        return client_config.registered_redirect_uri

    require(request.remote_address in trusted_proxy_networks)

    external_scheme = trusted_forwarded_proto(request)
    external_host = trusted_forwarded_host(request)
    external_port = trusted_forwarded_port(request)
    external_prefix = trusted_forwarded_prefix(request)

    require(external_scheme == "https")
    require(host_is_provisioned_for_tenant(
        external_host,
        transaction.tenant_id
    ))

    candidate = build_callback_uri(
        external_scheme,
        external_host,
        external_port,
        external_prefix,
        client_config.callback_path
    )

    require(candidate in client_config.registered_redirect_uris)
    return candidate
~~~

Đây là logic minh họa. `trusted_forwarded_*` phải chỉ đọc header từ proxy đã xác thực; proxy biên phải ghi đè header từ Internet. Nếu không có lý do cần hostname động, callback cố định trong client configuration thường an toàn và dễ vận hành hơn.

## Kịch bản kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Public HTTPS, upstream HTTP | Client vẫn gửi public HTTPS callback đã đăng ký. |
| Client gửi giả X-Forwarded-Host trực tiếp | Application bỏ qua vì request không đến trusted proxy hoặc proxy đã ghi đè. |
| Host không nằm trong tenant domain registry | Không tạo authorization request với host đó. |
| Proxy strip prefix | Public redirect URI vẫn chứa prefix đã đăng ký và callback được route đúng. |
| Trailing slash khác nhau | Kiểm thử phát hiện mismatch trước khi phát request hoặc registration được sửa có chủ đích. |
| Token request dựng lại URI từ callback | Test thất bại; client phải dùng URI đã lưu trong transaction. |
| Authorization response dùng form_post | Proxy và callback handler nhận POST đúng route nếu provider cấu hình response mode đó. |
| Callback đi qua www alias | Alias phải có registration rõ hoặc được canonicalize trước khi bắt đầu flow. |
| Callback query chứa code/state | Log không ghi các giá trị nhạy cảm. |
| Host header poisoning | Không thể khiến callback được dựng đến domain attacker. |
| Hai tenant có custom domain | Mỗi domain chỉ ánh xạ đến URI đã provision của tenant tương ứng. |
| Development callback dùng trong production | Registration/configuration kiểm soát và từ chối URI sai môi trường. |

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Registration | Redirect URI đầy đủ đã đăng ký cho đúng issuer, client và môi trường chưa? |
| Exact match | Scheme, host, port, path, slash và query có thống nhất không? |
| Public URL | Callback có dùng public URL thay vì hostname/port nội bộ không? |
| TLS termination | App có nhận biết HTTPS bên ngoài qua cấu hình hoặc trusted proxy không? |
| Forwarded headers | Proxy có strip/overwrite header do client gửi và app chỉ tin proxy được chỉ định không? |
| Host validation | Host có được allowlist hoặc mapping theo tenant đã provision không? |
| Path prefix | Prefix bên ngoài và route nội bộ có được mapping nhất quán không? |
| Token request | Redirect URI khi đổi code có lấy từ transaction ban đầu không? |
| Client/issuer | Client ID và registration có thuộc đúng issuer/environment không? |
| Native app | Loopback/custom scheme có tuân theo profile native app, không mở rộng wildcard tùy tiện không? |
| Response mode | Proxy/WAF có hỗ trợ method và body của callback theo response mode không? |
| Open redirect | Callback có tránh chuyển tiếp đến URL tùy ý sau đăng nhập không? |
| Logging | Log có loại code, token, verifier, cookie và state không? |
| Testing | Có kiểm thử public URL, proxy header giả, prefix rewrite, host alias và token exchange không? |

## Những lỗi cấu hình thường gặp

- **Dùng URL nội bộ làm redirect URI.** Đăng ký và gửi public callback URL; để proxy chuyển đến internal handler.
- **Ứng dụng tự dựng callback từ kết nối HTTP nội bộ.** Dùng public base URL cố định hoặc forwarded metadata từ trusted proxy.
- **Tin mọi X-Forwarded-Host/Proto.** Proxy biên phải ghi đè header bên ngoài và application chỉ tin proxy được cấu hình.
- **Đăng ký wildcard quá rộng.** Dùng callback URI cụ thể cho client/environment.
- **Khác slash cuối hoặc path prefix.** Đồng bộ registration, app config và proxy route.
- **Dùng Host tùy ý để chọn tenant/issuer.** Đối chiếu host với tenant domain registry đã xác minh.
- **Dùng URI khác khi đổi authorization code.** Lưu và tái sử dụng đúng redirect URI của transaction.
- **Nhầm redirect URI với trang đích sau login.** Callback là endpoint cố định; return path phải được kiểm tra riêng.
- **Chỉ sửa registration để khớp URL sai do proxy.** Sửa nguồn dựng public URL và route; không công bố internal hostname.
- **Bỏ qua response mode.** Đảm bảo proxy/WAF hỗ trợ GET hoặc POST đúng theo cấu hình.
- **Log toàn bộ callback URL.** Loại code, state và credential khỏi log.

`redirect_uri_mismatch` cần được chẩn đoán bằng cách so sánh giá trị callback thực tế với registration của đúng issuer/client. Khi có reverse proxy, hãy phân biệt public URL mà browser và authorization server nhìn thấy với internal URL mà application dùng để lắng nghe. Cấu hình callback công khai ổn định, tin forwarded headers chỉ từ proxy đã xác thực, kiểm tra host/tenant theo allowlist và tái sử dụng đúng URI trong token request sẽ xử lý phần lớn lỗi mismatch mà không làm suy yếu ranh giới redirect.
