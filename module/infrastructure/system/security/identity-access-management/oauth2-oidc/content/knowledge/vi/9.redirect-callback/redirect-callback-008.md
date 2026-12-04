# Proxy ngược, host header và URL công khai

Ứng dụng OAuth 2.0/OpenID Connect (OIDC) thường chạy phía sau reverse proxy, load balancer, API gateway hoặc ingress controller. Người dùng truy cập ứng dụng bằng một URL công khai như `https://app.example.com`, trong khi proxy chuyển tiếp yêu cầu đến máy chủ ứng dụng qua mạng nội bộ. Nếu ứng dụng không hiểu đúng URL bên ngoài, nó có thể tạo redirect URI sai, phát sinh callback không khớp với URI đã đăng ký, tạo liên kết HTTP thay vì HTTPS hoặc tin nhầm host do client gửi.

Trong OAuth, redirect URI là một phần của ranh giới bảo mật. Authorization server chỉ chuyển authorization code hoặc lỗi đến URI đã được đăng ký và kiểm tra. Ứng dụng phải biết chính xác URL công khai của mình, đồng thời chỉ tin thông tin host, scheme và địa chỉ client được chuyển tiếp bởi proxy nằm trong ranh giới tin cậy. Các header như `Host`, `Forwarded` và `X-Forwarded-*` không tự trở nên đáng tin chỉ vì chúng xuất hiện trong request.

## 1. Reverse proxy làm thay đổi góc nhìn URL của ứng dụng

Reverse proxy nhận yêu cầu từ Internet rồi chuyển tiếp đến ứng dụng phía sau. Ở phía người dùng, URL có thể là:

```text
https://login.example.com/identity/oauth/callback
```

Nhưng kết nối từ proxy đến ứng dụng có thể dùng HTTP nội bộ và một cổng khác:

```text
http://identity-service:8080/oauth/callback
```

Ứng dụng nhìn thấy kết nối nội bộ này và có thể suy ra sai scheme, host hoặc port nếu chỉ dựa vào socket đang kết nối. Khi đó, ứng dụng có thể tạo redirect URI như `http://identity-service:8080/oauth/callback`, trong khi authorization server chỉ đăng ký `https://login.example.com/identity/oauth/callback`.

| Thành phần URL | Người dùng nhìn thấy | Ứng dụng có thể nhìn thấy nếu không xử lý proxy |
|---|---|---|
| Scheme | `https` | `http` do proxy kết nối nội bộ bằng HTTP. |
| Host | `login.example.com` | `identity-service` hoặc hostname nội bộ. |
| Port | `443` mặc định | `8080` hoặc cổng nội bộ khác. |
| Path | `/identity/oauth/callback` | `/oauth/callback` nếu proxy loại bỏ prefix. |
| Client address | IP của người dùng | IP của reverse proxy. |

Ứng dụng cần tái dựng URL công khai từ cấu hình tin cậy hoặc thông tin chuyển tiếp đã được proxy xác thực và ghi đè. Không nên tự suy ra URL công khai từ bất kỳ header nào mà client có thể tự gửi.

## 2. Host header và forwarded headers

HTTP request thường có header `Host` để chỉ định host và port mà client muốn truy cập. Với HTTP/1.1, header này là thành phần quan trọng của request; với HTTP/2 và HTTP/3, thông tin tương ứng được biểu diễn bằng pseudo-header `:authority`. Ứng dụng có thể dùng host để tạo URL tuyệt đối, liên kết trong email, redirect, callback hoặc kiểm tra tenant.

Reverse proxy có thể chuyển tiếp thông tin URL bên ngoài qua các header:

| Header | Ý nghĩa thường gặp | Ví dụ |
|---|---|---|
| `Forwarded` | Header chuẩn hóa theo RFC 7239, có thể mang `for`, `by`, `host` và `proto`. | `Forwarded: for=203.0.113.10;proto=https;host="login.example.com"` |
| `X-Forwarded-For` | Địa chỉ IP client hoặc chuỗi proxy theo quy ước phổ biến. | `X-Forwarded-For: 203.0.113.10` |
| `X-Forwarded-Host` | Host mà client dùng ở phía ngoài proxy. | `X-Forwarded-Host: login.example.com` |
| `X-Forwarded-Proto` | Scheme bên ngoài. | `X-Forwarded-Proto: https` |
| `X-Forwarded-Port` | Port bên ngoài. | `X-Forwarded-Port: 443` |
| `X-Forwarded-Prefix` | Prefix đường dẫn công khai nếu proxy rewrite path. | `X-Forwarded-Prefix: /identity` |

`Forwarded` được chuẩn hóa trong RFC 7239; các header `X-Forwarded-*` là quy ước phổ biến nhưng không phải một bộ header được chuẩn hóa đồng nhất trong HTTP. Tên và cách diễn giải có thể khác nhau giữa proxy và nền tảng. Ứng dụng phải biết chính xác proxy đang đặt header nào, có nối chuỗi hay ghi đè, và framework hoặc máy chủ ứng dụng diễn giải chúng ra sao.

### Vì sao forwarded headers không mặc nhiên đáng tin?

Một client Internet có thể tự gửi `X-Forwarded-Host: attacker.example` hoặc `X-Forwarded-Proto: https` trong request. Nếu proxy chuyển nguyên header do client gửi đến ứng dụng, ứng dụng có thể tin nhầm dữ liệu do kẻ tấn công kiểm soát. Ngay cả khi header được proxy thêm vào, chuỗi nhiều proxy có thể chứa nhiều giá trị; chọn sai phần tử hoặc đếm sai số hop cũng dẫn đến kết quả sai.

Ranh giới tin cậy nằm ở proxy được quản trị. Proxy biên cần loại bỏ hoặc ghi đè forwarded headers không đáng tin từ Internet, sau đó tự đặt giá trị dựa trên kết nối mà nó quan sát được. Ứng dụng chỉ xử lý forwarded headers khi request đến từ proxy nằm trong allowlist hoặc mạng nội bộ được kiểm soát. Không bật chế độ tin mọi proxy trên một ứng dụng có thể truy cập trực tiếp từ Internet.

## 3. URL công khai và redirect URI phải ổn định

Public URL là địa chỉ mà người dùng và hệ thống bên ngoài dùng để truy cập ứng dụng. Trong OAuth/OIDC, URL này thường xuất hiện trong:

- `redirect_uri` của authorization request và token request.
- Callback URL mà authorization server dùng để trả code hoặc error.
- `post_logout_redirect_uri` trong luồng đăng xuất OIDC.
- Issuer URL trong hệ thống đóng vai trò authorization server/OpenID Provider.
- Link xác minh, liên kết email hoặc URL tuyệt đối do ứng dụng tạo.

Client phải dùng đúng redirect URI đã đăng ký. Với Authorization Code Flow, giá trị `redirect_uri` trong token request phải phù hợp với URI đã dùng ở authorization request theo quy tắc OAuth. Authorization server phải so khớp URI với đăng ký client; ứng dụng không được thay đổi host, scheme, port hoặc path dựa trên một header tùy ý.

Ví dụ, nếu callback đã đăng ký là:

```text
https://login.example.com/identity/oauth/callback
```

thì ứng dụng phải tạo và gửi đúng URI này ở mọi bước liên quan. Không để một request đến qua `http://identity-service:8080` khiến ứng dụng tự tạo callback khác. Cũng không nên chấp nhận callback có host do query parameter, `Host` hoặc `X-Forwarded-Host` không được xác thực quyết định.

### Cấu hình public URL rõ ràng

Với hệ thống có hostname công khai cố định, cách đơn giản và dễ kiểm soát là cấu hình base URL bên ngoài trong cấu hình triển khai:

```yaml
public_url:
  origin: https://login.example.com
  base_path: /identity
oauth:
  redirect_uri: https://login.example.com/identity/oauth/callback
```

Đây là cấu hình minh họa, không phải schema chuẩn. Tên trường và cách sử dụng phụ thuộc ứng dụng. Giá trị nên được quản lý theo môi trường triển khai, review khi thay đổi DNS hoặc proxy, và không lấy trực tiếp từ request không tin cậy. Nếu có nhiều hostname hoặc tenant, hãy ánh xạ từng hostname đã cho phép đến cấu hình public URL tương ứng.

Không dùng `Host` để tự tạo `redirect_uri` rồi gửi đến authorization server nếu host đó chưa được xác minh. Cấu hình cố định hoặc allowlist chính xác thường dễ kiểm toán hơn việc suy ra URL động.

## 4. Proxy rewrite path, prefix và cổng

Proxy có thể xuất bản ứng dụng dưới một path prefix, ví dụ người dùng truy cập `/identity/oauth/callback` nhưng proxy chuyển tiếp đến `/oauth/callback`. Nếu ứng dụng không biết prefix công khai, nó có thể tạo liên kết nội bộ thiếu `/identity`, hoặc tạo callback sai so với URI đã đăng ký.

Có hai cách thiết kế phổ biến:

1. **Giữ nguyên path:** proxy chuyển tiếp nguyên đường dẫn công khai đến ứng dụng. Cách này giảm nhu cầu ứng dụng phải tái dựng prefix.
2. **Rewrite path:** proxy thêm hoặc loại bỏ prefix. Khi đó ứng dụng phải được cấu hình base path/public prefix rõ ràng hoặc nhận forwarded prefix từ proxy tin cậy.

Không nên đồng thời cấu hình prefix ở proxy và ứng dụng mà không xác định rõ ai chịu trách nhiệm thêm prefix; điều này dễ tạo URL lặp như `/identity/identity/oauth/callback`. Hãy kiểm tra đường dẫn ở cả request công khai và request proxy chuyển đến backend.

Port cũng cần được xử lý nhất quán. HTTPS mặc định dùng port 443, HTTP mặc định dùng port 80; nếu public service chạy ở port không chuẩn, URL tuyệt đối cần phản ánh port đó. Không suy ra port công khai từ cổng backend khi proxy chấm dứt TLS ở cổng khác.

## 5. Cấu hình reverse proxy an toàn

Một proxy biên an toàn cần bảo đảm các điều kiện sau:

- **Chỉ chấp nhận hostname được phép:** cấu hình virtual host/server name rõ ràng, từ chối host không biết thay vì chuyển mọi host đến cùng ứng dụng.
- **Xóa hoặc ghi đè header chuyển tiếp từ client:** không chuyển nguyên `Forwarded` hay `X-Forwarded-*` không đáng tin. Proxy biên tự tạo giá trị mới từ thông tin kết nối thực tế.
- **Chỉ cho backend nhận request từ proxy tin cậy:** dùng private network, firewall, security group hoặc xác thực giữa proxy và backend khi phù hợp. Nếu backend có thể bị gọi trực tiếp từ Internet, kẻ tấn công có thể bỏ qua chính sách header ở proxy.
- **Đặt scheme công khai đúng:** nếu TLS kết thúc tại proxy, proxy phải truyền thông tin HTTPS bên ngoài một cách đáng tin; ứng dụng chỉ dùng thông tin đó từ proxy được phép.
- **Giới hạn số proxy hop:** nếu có nhiều lớp proxy, xác định rõ lớp nào được tin và cách chọn giá trị trong chuỗi. Không tin toàn bộ chuỗi `X-Forwarded-For` hoặc `Forwarded` mà không có chính sách.
- **Bảo vệ path và method:** chỉ chuyển tiếp callback route cần thiết; không rewrite hoặc chuyển callback sang route khác ngoài dự kiến.
- **Không đưa dữ liệu nhạy cảm vào log:** access log ở proxy có thể ghi query string chứa authorization code hoặc state. Cấu hình log để loại bỏ hoặc che tham số nhạy cảm.

Ví dụ cấu hình Nginx mang tính minh họa:

```nginx
server {
    listen 443 ssl;
    server_name login.example.com;

    location /identity/ {
        proxy_pass http://identity_service/;

        # Ghi đè bằng thông tin host/scheme đã xác định tại proxy biên.
        proxy_set_header Host login.example.com;
        proxy_set_header X-Forwarded-Host login.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Chỉ đặt IP client theo chuỗi proxy đã được kiểm soát.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Đây không phải cấu hình hoàn chỉnh cho mọi môi trường. Cần điều chỉnh `proxy_pass`, TLS, path rewrite, IP proxy phía trước và chính sách log theo hạ tầng thực tế. Nếu Nginx nằm sau một load balancer khác, `$remote_addr` có thể là địa chỉ load balancer; chỉ dùng real-IP module khi đã khai báo chính xác proxy tin cậy. Không bật tin cậy IP từ mọi nguồn.

## 6. Host-header poisoning và các kiểu tấn công liên quan

Host-header poisoning xảy ra khi ứng dụng sử dụng host do request cung cấp mà không kiểm tra. Kẻ tấn công có thể gửi:

```http
GET /login HTTP/1.1
Host: attacker.example
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: http
```

Nếu ứng dụng dùng các giá trị này để dựng URL tuyệt đối, nó có thể tạo liên kết hoặc redirect đến domain của kẻ tấn công. Trong hệ thống xác thực, điều này có thể dẫn đến nhiều hậu quả:

- **Password reset/verification poisoning:** email chứa liên kết xác minh hoặc đặt lại mật khẩu trỏ đến domain giả mạo.
- **OAuth redirect/callback confusion:** ứng dụng tạo redirect URI dựa trên host sai, gây mismatch hoặc đưa phản hồi đến nơi ngoài dự kiến nếu authorization server có cấu hình quá rộng.
- **Open redirect:** ứng dụng dùng host hoặc URL chuyển hướng từ request mà không allowlist, đưa người dùng đến trang giả mạo.
- **Cache poisoning:** proxy hoặc cache lưu nội dung được tạo theo host độc hại và trả cho người dùng khác.
- **Cookie/domain confusion:** host sai có thể làm ứng dụng thiết lập domain hoặc URL cookie không mong đợi, tùy cách triển khai.

Biện pháp phòng vệ:

1. Allowlist hostname công khai và từ chối host không hợp lệ ở proxy biên lẫn ứng dụng.
2. Dùng cấu hình public URL cố định khi có thể; nếu nhiều domain, ánh xạ rõ domain đến tenant/configuration đã đăng ký.
3. Chỉ tin forwarded headers từ proxy có địa chỉ hoặc danh tính được kiểm soát; proxy biên ghi đè header từ client.
4. Không dựng `redirect_uri`, link email hoặc absolute URL từ `Host`/`X-Forwarded-Host` chưa xác thực.
5. Với redirect sau đăng nhập/đăng xuất, chỉ cho phép URI đã đăng ký hoặc đường dẫn nội bộ theo allowlist; từ chối scheme, host hoặc port ngoài dự kiến.
6. Kiểm tra log và cache key có tính đến host đúng cách; tránh cache nội dung xác thực theo một host không đáng tin.

## 7. TLS termination, HTTPS và cookie phiên

Nhiều kiến trúc kết thúc TLS ở reverse proxy rồi chuyển tiếp HTTP trên mạng nội bộ. Điều này có thể chấp nhận nếu mạng giữa proxy và backend được bảo vệ theo mô hình đe dọa, nhưng ứng dụng vẫn phải biết request bên ngoài dùng HTTPS để tạo redirect và cookie an toàn.

Nếu ứng dụng nghĩ request là HTTP, nó có thể tạo `http://` redirect URI hoặc không bật cookie `Secure`. Kẻ tấn công trên mạng có thể lợi dụng downgrade hoặc rò rỉ dữ liệu nếu các lớp bảo vệ khác không chặn. Proxy phải truyền scheme bên ngoài đáng tin cậy và ứng dụng chỉ tin giá trị đó từ proxy được cấu hình. Nên bật HSTS trên hostname công khai khi phù hợp và chuyển hướng HTTP sang HTTPS ở lớp biên.

Cookie phiên của ứng dụng thường cần:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: không cho JavaScript đọc trực tiếp cookie.
- `SameSite`: chọn `Lax`, `Strict` hoặc `None` theo luồng điều hướng và yêu cầu cross-site; nếu dùng `None`, cookie phải có `Secure` theo yêu cầu trình duyệt hiện đại.
- `Path` và `Domain`: giới hạn phạm vi cookie theo ứng dụng; tránh đặt domain quá rộng nếu không cần chia sẻ giữa subdomain.

Luồng callback OAuth có thể dùng query response mode hoặc `form_post`, và chính sách SameSite ảnh hưởng việc cookie phiên có được gửi trong callback hay không. Thiết kế cần kiểm thử với trình duyệt thực tế và response mode đang dùng. Không hạ chính sách cookie toàn cục để giải quyết một callback chưa được phân tích đúng.

## 8. Kiểm thử cấu hình URL công khai và proxy

Nên kiểm thử cả URL mà người dùng truy cập và request sau khi proxy chuyển đến backend. Một bộ tình huống cơ bản:

| Tình huống | Kết quả mong đợi |
|---|---|
| Host hợp lệ `login.example.com`, HTTPS | Ứng dụng tạo URL công khai đúng hostname và scheme. |
| Host không nằm trong allowlist | Proxy hoặc ứng dụng từ chối request. |
| Client tự gửi `X-Forwarded-Host: attacker.example` | Proxy biên ghi đè/xóa; ứng dụng không dùng giá trị độc hại. |
| Client tự gửi `X-Forwarded-Proto: http` khi kết nối ngoài là HTTPS | Proxy đặt lại `https`; ứng dụng tạo redirect HTTPS. |
| Proxy kết thúc TLS rồi gọi backend qua HTTP | Callback và URL tuyệt đối vẫn dùng HTTPS công khai. |
| Proxy rewrite `/identity` thành `/` | Public URL vẫn có prefix chính xác; callback khớp URI đã đăng ký. |
| Request đi qua nhiều proxy | Ứng dụng chọn đúng hop theo trust configuration, không tin chuỗi tùy ý. |
| Callback route được gọi trực tiếp vào backend | Network policy ngăn truy cập trực tiếp hoặc ứng dụng từ chối nguồn không tin cậy. |
| Host hoặc forwarded header bị thiếu/trùng lặp/sai định dạng | Ứng dụng từ chối hoặc dùng cấu hình public URL cố định, không đoán. |

Kiểm thử OAuth cần xác nhận thêm rằng authorization request và token request dùng cùng redirect URI đã đăng ký, authorization server không chấp nhận URI tùy ý và callback không bị thay đổi bởi path rewrite. Kiểm tra access log ở proxy, application log, tracing và hệ thống giám sát để chắc chắn authorization code, token và dữ liệu nhạy cảm không bị ghi lại.

## 9. Checklist triển khai

Trước khi đưa ứng dụng OAuth 2.0/OIDC sau reverse proxy vào môi trường thật, hãy xác nhận:

1. Public origin (scheme, host, port) và base path được cấu hình rõ ràng cho từng môi trường.
2. Redirect URI được đăng ký chính xác và không được dựng từ Host hoặc forwarded header chưa xác thực.
3. Proxy biên chỉ chấp nhận hostname hợp lệ, loại bỏ/ghi đè forwarded headers từ client và đặt thông tin chuyển tiếp đáng tin.
4. Backend chỉ nhận request từ proxy tin cậy hoặc có cơ chế xác thực nguồn request tương đương.
5. Ứng dụng chỉ xử lý forwarded headers khi request đến từ proxy được allowlist; số hop và thứ tự header được cấu hình rõ.
6. Scheme HTTPS, port công khai và path prefix được giữ chính xác qua TLS termination và rewrite.
7. Callback route và `post_logout_redirect_uri` được giới hạn theo đăng ký/allowlist; không có open redirect.
8. Cookie phiên có thuộc tính Secure, HttpOnly, SameSite, Domain và Path phù hợp với kiến trúc.
9. Log proxy, application, tracing và analytics không ghi authorization code, access token, refresh token hoặc dữ liệu nhạy cảm trong query.
10. Đã kiểm thử host lạ, spoofed forwarded headers, nhiều proxy hop, TLS termination, path rewrite và callback trực tiếp.

Reverse proxy có thể thay đổi cách ứng dụng nhìn thấy scheme, host, port và path. Với OAuth 2.0/OIDC, những giá trị này quyết định URL công khai và redirect URI, nên cần được thiết lập từ cấu hình đáng tin cậy và ranh giới proxy rõ ràng. Khi proxy ghi đè header đúng cách, backend chỉ tin proxy được phép và ứng dụng dùng URL công khai đã kiểm soát, callback sẽ ổn định và giảm nguy cơ host-header poisoning, open redirect và rò rỉ thông tin xác thực.
