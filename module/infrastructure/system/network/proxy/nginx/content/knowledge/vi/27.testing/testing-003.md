# Dùng curl để kiểm tra status, header, cookie và nội dung

## 1. Kiểm thử HTTP bằng curl

Khi triển khai Nginx làm web server hoặc reverse proxy, cần kiểm tra response từ góc nhìn client. Một trang mở được trong trình duyệt chưa đủ chứng minh cấu hình hoạt động đúng. Nginx có thể trả sai status, thiếu header bảo mật, đặt cookie không đúng thuộc tính, chuyển hướng sai hostname hoặc gửi nội dung không khớp Content-Type.

curl là công cụ dòng lệnh gửi request tới URL và hiển thị response. Nó hỗ trợ HTTP/1.1, HTTP/2, HTTP/3 tùy phiên bản build, TLS, proxy, cookie, redirect, upload và nhiều giao thức khác. Với Nginx, curl hữu ích để kiểm tra:

- HTTP status code và redirect.
- Response headers như Content-Type, Cache-Control, Location, Set-Cookie và security headers.
- Request headers như Host, Authorization, Accept và X-Forwarded-For.
- Cookie jar và luồng session.
- Nội dung text, HTML, JSON, file hoặc response lỗi.
- Virtual host, location, reverse proxy và upstream.
- TLS certificate, SNI và protocol negotiation.
- Thời gian DNS, TCP connect, TLS handshake, TTFB và tổng thời gian.
- Hành vi có thể tự động kiểm tra trong script hoặc CI.

Bài học thuộc chương **Kiểm thử** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Gửi request HTTP bằng curl với method và request header khác nhau.
2. Đọc status code, response headers và response body.
3. Phân biệt GET, HEAD, POST, PUT, PATCH, DELETE và OPTIONS khi kiểm thử.
4. Kiểm tra JSON, HTML, file tải về và response lỗi.
5. Lưu, gửi lại và kiểm tra cookie.
6. Kiểm tra redirect, virtual host, Host header và TLS SNI.
7. Xác minh cache, CORS và security headers.
8. Đo thời gian request và phân biệt các giai đoạn kết nối.
9. Viết assertion shell có exit code rõ ràng cho CI.
10. Dựng lab Nginx cục bộ để lặp lại các phép kiểm tra.

## 2. curl hoạt động như thế nào?

Một request cơ bản:

~~~bash
curl http://127.0.0.1:8080/
~~~

curl phân tích URL, kết nối tới địa chỉ đích, gửi request, nhận response rồi ghi body ra standard output. Nếu response có header, lệnh mặc định chỉ in body. Dùng các tùy chọn phù hợp để xem thêm thông tin.

### 2.1. Các tùy chọn thường dùng

| Tùy chọn | Tác dụng |
| --- | --- |
| -i, --include | In response headers trước body |
| -I, --head | Gửi HEAD request và chỉ lấy response headers |
| -v, --verbose | Hiển thị chi tiết kết nối, request headers và response headers |
| -s, --silent | Tắt progress meter và thông báo thường |
| -S, --show-error | Khi kết hợp -s, vẫn hiển thị lỗi |
| -D FILE | Ghi response headers vào file; dùng -D - để in ra stdout |
| -o FILE | Ghi response body vào file |
| -O | Lưu body theo tên file từ URL |
| -w FORMAT | In metadata như status code và thời gian sau request |
| -L, --location | Theo redirect |
| -b, --cookie | Đọc cookie từ file hoặc gửi cookie string |
| -c, --cookie-jar | Ghi cookie nhận được vào file |
| -H, --header | Thêm request header |
| -X, --request | Chỉ định HTTP method |
| --data-binary | Gửi request body mà giữ nguyên byte |
| --data-urlencode | URL-encode dữ liệu gửi trong query hoặc body |
| --connect-timeout | Giới hạn thời gian thiết lập kết nối |
| --max-time | Giới hạn tổng thời gian request |
| --compressed | Báo hỗ trợ compression và tự giải nén response được hỗ trợ |

Trên Windows PowerShell 5.1, curl có thể là alias của Invoke-WebRequest. Dùng **curl.exe** để gọi chương trình curl thật. Các ví dụ dưới đây dùng cú pháp curl phổ biến trên Linux/macOS; trong PowerShell, thay lệnh curl bằng curl.exe khi cần.

### 2.2. Xem cả header và body với -i

~~~bash
curl -i http://127.0.0.1:8080/
~~~

Kết quả có dạng:

~~~http
HTTP/1.1 200 OK
Server: nginx
Content-Type: text/html
Content-Length: 42
Connection: keep-alive

<h1>Nginx is running</h1>
~~~

Phần đầu là status line và response headers. Dòng trống phân cách headers với body. Body có thể là HTML, JSON, text, binary hoặc rỗng.

### 2.3. -I không giống hệt GET

~~~bash
curl -I http://127.0.0.1:8080/
~~~

-I gửi request method HEAD. Theo HTTP semantics, server trả headers tương tự GET nhưng không gửi response body. Tuy nhiên, ứng dụng hoặc reverse proxy có thể xử lý HEAD khác GET, thậm chí không hỗ trợ HEAD.

Khi cần kiểm tra response thực tế người dùng nhận từ GET, hãy dùng GET với -i hoặc tách headers/body bằng -D và -o. Không kết luận GET đúng chỉ dựa trên HEAD.

### 2.4. Xem chi tiết bằng -v

~~~bash
curl -v https://example.com/
~~~

Verbose output thường thể hiện:

- Địa chỉ IP được resolve.
- TCP connection.
- TLS handshake và certificate verification.
- Request line và request headers đã gửi.
- Status line và response headers nhận được.

Dấu lớn hơn thường biểu thị dữ liệu request gửi đi; dấu nhỏ hơn biểu thị response headers; dấu sao thường là thông tin kết nối/TLS. Format cụ thể phụ thuộc phiên bản curl.

Verbose output có thể lộ Authorization, Cookie, query string hoặc dữ liệu nhạy cảm. Trước khi chia sẻ output trong ticket/chat, hãy che credential và thông tin riêng tư.

### 2.5. Tách response headers, body và metadata

~~~bash
curl -sS \
  -D response-headers.txt \
  -o response-body.json \
  -w 'status=%{http_code}\ncontent_type=%{content_type}\nsize=%{size_download}\ntime_total=%{time_total}\n' \
  https://api.example.test/v1/profile
~~~

- response-headers.txt chứa response headers.
- response-body.json chứa body.
- -w in metadata sau khi request hoàn tất.
- -sS giảm output phụ nhưng vẫn hiện lỗi curl.

Nếu dùng -D -, headers sẽ được in ra stdout. Nếu body cũng ghi stdout, hai phần có thể trộn lẫn; hãy tách file hoặc dùng -i khi muốn xem trực tiếp.

## 3. Kiểm tra HTTP status code

Status code cho biết kết quả xử lý request theo HTTP. Với Nginx reverse proxy, cần xác định status do Nginx tạo, do upstream trả hoặc do một lớp trước Nginx trả về.

### 3.1. Các nhóm status

| Nhóm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| 1xx | Informational | 100 Continue, 101 Switching Protocols |
| 2xx | Thành công | 200 OK, 201 Created, 204 No Content |
| 3xx | Redirect hoặc cache validation | 301, 302, 304, 307, 308 |
| 4xx | Request/client/policy error | 400, 401, 403, 404, 405, 413, 429 |
| 5xx | Server/gateway error | 500, 502, 503, 504 |

Một status code không tự giải thích nguyên nhân. Ví dụ 502 có thể do upstream từ chối kết nối, reset, trả response sai định dạng hoặc DNS/network có vấn đề. Hãy đối chiếu error log, access log và backend.

### 3.2. Chỉ lấy status code bằng -w

~~~bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/healthz
~~~

Ví dụ output:

~~~text
200
~~~

/dev/null bỏ body trên Linux/macOS. Trên Windows, dùng NUL làm output sink:

~~~powershell
curl.exe -sS -o NUL -w "%{http_code}" http://127.0.0.1:8080/healthz
~~~

### 3.3. curl exit code và HTTP status là hai thứ khác nhau

Mặc định, curl có thể hoàn tất thành công ở tầng truyền tải dù server trả 404 hoặc 500. Khi đó:

- Exit code 0: request hoàn thành ở mức curl/network.
- HTTP status 404/500: response ở tầng HTTP là lỗi theo semantics của ứng dụng.

Dùng --fail để curl trả exit code khác 0 với response HTTP từ 400 trở lên. --fail-with-body cũng báo lỗi nhưng vẫn giữ response body để điều tra; tùy chọn này có từ curl 7.76.0.

~~~bash
curl --fail-with-body -sS https://api.example.test/health
~~~

Không dùng exit code 0 để kết luận endpoint trả 2xx nếu không kiểm tra status. Ngược lại, không nhầm exit code 22 của curl với HTTP status code 22.

### 3.4. Kiểm tra nhiều endpoint

~~~bash
for path in /healthz /api/status /missing; do
  printf '%-20s ' "$path"
  curl -sS -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:8080$path"
done
~~~

Ví dụ:

~~~text
/healthz             200
/api/status          404
/missing             404
~~~

Đây là phép smoke test đơn giản. Với endpoint cần authentication, gửi header/cookie đúng policy và không hardcode secret trong script.

## 4. Kiểm tra request headers và response headers

Header ảnh hưởng đến virtual host, content negotiation, cache, authentication, CORS và proxy behavior. Cần kiểm tra cả header client gửi và header server trả về.

### 4.1. Gửi request header bằng -H

~~~bash
curl -i \
  -H 'Accept: application/json' \
  -H 'X-Test-Client: curl-lab' \
  https://api.example.test/v1/status
~~~

Nginx hoặc upstream có thể sử dụng header để chọn representation, kiểm tra policy hoặc ghi log. Không gửi header giả mạo identity như X-Forwarded-For trong production để vượt qua access control. Khi kiểm thử RealIP/forwarded header, dùng lab và xác định rõ proxy nào được tin cậy.

### 4.2. Kiểm tra Content-Type và Content-Length

~~~bash
curl -sS -D - -o /dev/null \
  -w 'status=%{http_code}\ncontent_type=%{content_type}\nsize=%{size_download}\n' \
  https://example.test/
~~~

Content-Type cho biết media type của response. Ví dụ:

- text/html; charset=utf-8
- application/json
- text/plain
- image/png
- application/octet-stream

Content-Length là kích thước body theo byte nếu server gửi header này. Với response nén, streaming hoặc chunked transfer, header có thể vắng mặt hoặc không phản ánh kích thước dữ liệu sau giải nén.

### 4.3. Kiểm tra header bảo mật

Một số header thường được kiểm tra:

| Header | Mục đích |
| --- | --- |
| Strict-Transport-Security | Yêu cầu trình duyệt ưu tiên HTTPS cho hostname theo policy |
| Content-Security-Policy | Giới hạn nguồn nội dung trình duyệt được phép tải |
| X-Content-Type-Options: nosniff | Ngăn một số kiểu MIME sniffing |
| X-Frame-Options | Kiểm soát việc nhúng trang trong frame ở các browser hỗ trợ |
| Referrer-Policy | Kiểm soát thông tin referrer gửi đi |
| Permissions-Policy | Giới hạn một số browser features |

Kiểm tra response:

~~~bash
curl -sS -D - -o /dev/null https://www.example.test/
~~~

Không chỉ kiểm tra header có tồn tại. Cần xem giá trị có đúng policy, có bị lặp, có xung đột giữa Nginx và upstream hay không. Với HSTS, chỉ bật cho hostname đã phục vụ HTTPS ổn định và hiểu tác động của includeSubDomains/preload.

### 4.4. Kiểm tra header bị lặp

~~~bash
curl -sS -D - -o /dev/null https://www.example.test/
~~~

Một header như Set-Cookie có thể xuất hiện nhiều lần và mỗi dòng có ý nghĩa riêng. Một số header có thể được kết hợp theo quy tắc HTTP, nhưng không nên tự động nối mọi header thành một chuỗi. Kiểm tra đặc biệt các header do cả Nginx và upstream cùng thêm, ví dụ Cache-Control hoặc Access-Control-Allow-Origin.

### 4.5. Kiểm tra request header được Nginx chuyển tiếp

Tạo một upstream test có thể trả lại request headers hoặc ghi chúng vào log. Gửi:

~~~bash
curl -i \
  -H 'X-Debug-Trace: trace-lab-001' \
  -H 'X-Forwarded-Proto: https' \
  https://app.example.test/debug/headers
~~~

Sau đó kiểm tra backend nhận được header nào. Không mặc định Nginx tự chuyển tiếp mọi header theo cách mong muốn: proxy_set_header có thể ghi đè một số header, và các header hop-by-hop có quy tắc riêng.

Nếu Nginx chạy sau load balancer, không tin X-Forwarded-For/X-Forwarded-Proto do client gửi trực tiếp. Cấu hình trusted proxy ranges và chuẩn hóa forwarded headers ở lớp biên.

## 5. Kiểm tra response body và nội dung

### 5.1. Đọc body trực tiếp

~~~bash
curl -sS https://api.example.test/v1/profile
~~~

Dùng -i nếu cần cả headers và body:

~~~bash
curl -i https://api.example.test/v1/profile
~~~

### 5.2. Kiểm tra JSON

~~~bash
curl -sS \
  -H 'Accept: application/json' \
  https://api.example.test/v1/profile | jq .
~~~

jq parse JSON và format để đọc. Nếu JSON không hợp lệ, jq trả exit code khác 0. Có thể dùng assertion:

~~~bash
curl -fsS https://api.example.test/v1/profile \
  | jq -e '.id == 42 and .role == "learner"'
~~~

-f làm curl thất bại với HTTP 4xx/5xx. jq -e trả exit code khác 0 nếu biểu thức false/null hoặc dữ liệu không parse được.

### 5.3. Kiểm tra body text chính xác

~~~bash
curl -fsS http://127.0.0.1:8080/healthz
~~~

Nếu endpoint health trả ok, có thể so sánh output:

~~~bash
body=$(curl -fsS http://127.0.0.1:8080/healthz)
test "$body" = "ok"
~~~

Shell command substitution loại trailing newline; nếu cần kiểm tra byte chính xác, ghi body vào file rồi dùng công cụ so sánh phù hợp.

### 5.4. Kiểm tra nội dung HTML

~~~bash
curl -fsS https://www.example.test/ \
  | grep -F '<title>Example Portal</title>'
~~~

Đây là kiểm tra chuỗi cơ bản, không phải HTML parser. HTML có thể minify, thay đổi thứ tự attribute hoặc render nội dung bằng JavaScript. curl chỉ nhận HTML response ban đầu; nó không chạy JavaScript như browser.

### 5.5. Tải file và kiểm tra kích thước

~~~bash
curl -fS -o report.pdf https://files.example.test/report.pdf
file report.pdf
wc -c report.pdf
~~~

-o lưu response body vào file. -O dùng tên file từ URL. Không ghi đè file quan trọng khi thử nghiệm; chọn đường dẫn lab riêng.

### 5.6. Kiểm tra compression

~~~bash
curl --compressed -sS -D - -o response.txt https://www.example.test/
~~~

--compressed yêu cầu server dùng compression mà curl hỗ trợ và tự giải nén body. Header Content-Encoding có thể là gzip hoặc br tùy build/server. Kích thước file body sau giải nén khác với lượng byte truyền trên network; xem size_download và header khi cần phân tích.

### 5.7. Body rỗng và status 204

~~~bash
curl -i -X DELETE https://api.example.test/v1/items/42
~~~

Response 204 No Content không có body. Không coi body rỗng là lỗi nếu status và contract endpoint quy định như vậy. Với POST tạo tài nguyên, thường kiểm tra 201, Location và body theo API contract.

## 6. Kiểm tra cookie và session

Cookie thường được server gửi trong response bằng Set-Cookie và client gửi lại bằng request header Cookie. Với Nginx reverse proxy, cần xác minh cookie được giữ nguyên, rewrite đúng domain/path nếu có, và các thuộc tính bảo mật không bị mất.

### 6.1. Xem Set-Cookie

~~~bash
curl -i https://app.example.test/login
~~~

Một response có thể chứa nhiều dòng Set-Cookie. Mỗi dòng thường thiết lập một cookie riêng. Ví dụ:

~~~http
Set-Cookie: session_id=lab-value; Path=/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Max-Age=3600; SameSite=Lax
~~~

Các thuộc tính thường gặp:

- Secure: chỉ gửi cookie qua HTTPS.
- HttpOnly: JavaScript phía browser không đọc cookie qua document.cookie.
- SameSite: kiểm soát cookie trong một số ngữ cảnh cross-site.
- Path: giới hạn path mà browser gửi cookie.
- Domain: xác định hostname/subdomain nhận cookie; cookie host-only nếu không có Domain.
- Max-Age hoặc Expires: thời hạn cookie.

curl có thể lưu và gửi cookie theo cookie engine nhưng không mô phỏng toàn bộ chính sách browser như SameSite, CORS hay JavaScript.

### 6.2. Lưu cookie vào cookie jar

~~~bash
curl -i -c cookies.txt https://app.example.test/login
~~~

-c bật cookie jar và ghi cookie server trả về vào cookies.txt. Đây là cách kiểm tra session nhiều bước mà không cần tự copy giá trị cookie.

### 6.3. Gửi lại cookie từ cookie jar

~~~bash
curl -i -b cookies.txt https://app.example.test/account
~~~

-b đọc cookie từ file và gửi những cookie phù hợp với URL theo cookie rules. Có thể kết hợp -b và -c để đọc cookie cũ rồi cập nhật cookie mới:

~~~bash
curl -i -b cookies.txt -c cookies.txt https://app.example.test/account
~~~

### 6.4. Kiểm tra session flow

Một luồng kiểm tra:

1. Gọi login endpoint.
2. Lưu Set-Cookie bằng -c.
3. Gọi endpoint yêu cầu session bằng -b.
4. Kiểm tra status và body.
5. Gọi logout endpoint.
6. Kiểm tra cookie/session bị vô hiệu hóa theo contract ứng dụng.

Ví dụ:

~~~bash
curl -sS -c cookies.txt -o login-body.json \
  -w 'login_status=%{http_code}\n' \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"demo","password":"lab-password"}' \
  https://app.example.test/login

curl -sS -b cookies.txt -o account.json \
  -w 'account_status=%{http_code}\n' \
  https://app.example.test/account
~~~

Thông tin đăng nhập trong ví dụ chỉ là dữ liệu lab. Không đặt password thật trực tiếp trong shell history, script hoặc CI log. Dùng secret store hoặc biến môi trường có policy phù hợp; nhớ rằng command line/process list cũng có thể lộ argument.

### 6.5. Kiểm tra thuộc tính cookie

Đọc response headers và xác nhận:

- Session cookie có HttpOnly nếu JavaScript không cần đọc.
- Cookie xác thực có Secure trên HTTPS.
- SameSite phù hợp với luồng đăng nhập và tích hợp cross-site.
- Domain/Path đủ hẹp theo ứng dụng.
- Thời hạn hợp lý.
- Cookie cũ được xóa bằng Set-Cookie có Max-Age=0 hoặc Expires trong quá khứ khi logout.

Không chỉ kiểm tra cookie name/value. Cookie có giá trị đúng nhưng thiếu Secure hoặc HttpOnly vẫn có thể là lỗi bảo mật.
## 7. Kiểm tra HTTP method và request body

### 7.1. GET và query string

GET thường dùng để đọc tài nguyên. Dùng -G để đưa dữ liệu từ --data-urlencode vào query string:

~~~bash
curl -G \
  --data-urlencode 'q=nginx reverse proxy' \
  --data-urlencode 'page=2' \
  https://search.example.test/api
~~~

curl encode giá trị query. Tránh nối chuỗi thủ công khi tham số có dấu cách, dấu &, Unicode hoặc ký tự đặc biệt.

### 7.2. POST JSON

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"demo","enabled":true}' \
  https://api.example.test/v1/items
~~~

Content-Type mô tả kiểu dữ liệu request body. Accept mô tả kiểu response client muốn nhận. Đây là hai chiều khác nhau.

Các phiên bản curl mới có tùy chọn --json để gửi JSON và tự thêm các header JSON phù hợp. Nếu script phải chạy trên nhiều máy, kiểm tra curl --version và hỗ trợ option trước khi dùng. --data-binary gửi nguyên byte body; -d có quy tắc xử lý dữ liệu form riêng.

### 7.3. PUT, PATCH và DELETE

~~~bash
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"updated"}' \
  https://api.example.test/v1/items/42
~~~

~~~bash
curl -i -X PATCH \
  -H 'Content-Type: application/json' \
  --data-binary '{"enabled":false}' \
  https://api.example.test/v1/items/42
~~~

~~~bash
curl -i -X DELETE https://api.example.test/v1/items/42
~~~

-X chỉ đặt method string. Nó không tự tạo body, không tự thêm Content-Type và không bảo đảm server hỗ trợ method. Hãy kiểm tra API contract và response 405/Allow khi method không được phép.

### 7.4. OPTIONS và Allow

~~~bash
curl -i -X OPTIONS https://api.example.test/v1/items
~~~

Response có thể có Allow liệt kê method được hỗ trợ. OPTIONS cũng được dùng trong CORS preflight; khi kiểm tra CORS, cần gửi Origin và Access-Control-Request-Method/Headers đúng như browser.

### 7.5. Upload body

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @sample.bin \
  https://upload.example.test/files
~~~

Ký tự @ yêu cầu curl đọc nội dung từ file. Với multipart form:

~~~bash
curl -i \
  -F 'description=lab file' \
  -F 'file=@sample.bin' \
  https://upload.example.test/upload
~~~

Khi upload qua Nginx, kiểm tra client_max_body_size, request buffering, upstream timeout và status 413. Đừng dùng file lớn hoặc tải thử nghiệm vào hệ thống production nếu chưa được phép.

### 7.6. Giới hạn thời gian request

~~~bash
curl -sS \
  --connect-timeout 3 \
  --max-time 15 \
  -o response.txt \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://api.example.test/slow
~~~

- --connect-timeout giới hạn thời gian thiết lập kết nối.
- --max-time giới hạn toàn bộ transfer.
- Nếu timeout, curl trả lỗi transport và status code có thể là 000 vì không nhận được HTTP response hoàn chỉnh.

Đặt timeout theo loại endpoint. Một API đọc ngắn, upload lớn và export dài không nhất thiết dùng cùng giới hạn.

## 8. Kiểm tra redirect

### 8.1. Xem Location mà không follow

~~~bash
curl -i http://example.test/
~~~

Nếu response là 301 hoặc 302, đọc Location để biết đích redirect. Đây là bước đầu để kiểm tra HTTP sang HTTPS hoặc canonical hostname.

### 8.2. Follow redirect với -L

~~~bash
curl -i -L --max-redirs 5 http://example.test/
~~~

-L theo redirect; --max-redirs giới hạn số lần chuyển hướng. Dùng -D headers.txt để lưu headers của từng response trong chuỗi redirect.

### 8.3. Phân biệt 301/302 với 307/308

- 301/302 thường được client xử lý như redirect lâu dài/tạm thời; một số client có thể chuyển POST thành GET theo behavior tương thích lịch sử.
- 307/308 giữ nguyên method và request body khi redirect theo HTTP semantics.
- 301/308 thường biểu thị redirect lâu dài; 302/307 thường là tạm thời.

Khi kiểm tra POST redirect, không chỉ xem response cuối. Kiểm tra status và Location của từng bước để xác nhận method/body được xử lý đúng.

### 8.4. Cẩn thận với credential khi follow redirect

Không theo redirect tới hostname không tin cậy khi request chứa Authorization, Cookie hoặc custom header nhạy cảm. Một số custom headers có thể tiếp tục được gửi qua redirect tùy tùy chọn và phiên bản curl. Xác minh từng Location và tránh dùng -L trên URL không tin cậy với credential.

### 8.5. Kiểm tra redirect HTTP sang HTTPS

~~~bash
curl -sS -D - -o /dev/null http://app.example.test/
~~~

Kiểm tra:

- Status có phải 301/308 theo policy không.
- Location có đúng scheme https không.
- Hostname có đúng không.
- Path và query có được giữ đúng không.
- Redirect có tạo vòng lặp không.

Sau đó kiểm tra đích HTTPS độc lập:

~~~bash
curl -i https://app.example.test/
~~~

## 9. Kiểm tra virtual host, Host header và location

### 9.1. Host header chọn virtual host HTTP

Nếu nhiều server block cùng listen trên một địa chỉ/port, Nginx dùng server_name và Host để chọn virtual host. Có thể gửi Host thủ công:

~~~bash
curl -i \
  -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/
~~~

Lệnh này kết nối tới 127.0.0.1 nhưng gửi Host là shop.example.test. Nó phù hợp kiểm tra HTTP virtual host.

### 9.2. Dùng --resolve để kiểm tra hostname và TLS SNI

Với HTTPS, chỉ đặt Host header không đủ để kiểm tra SNI. TLS handshake diễn ra trước HTTP request; SNI lấy từ hostname trong URL. Dùng --resolve để ánh xạ hostname tới IP mà vẫn giữ hostname trong URL:

~~~bash
curl -i \
  --resolve shop.example.test:443:127.0.0.1 \
  https://shop.example.test/
~~~

curl kết nối tới 127.0.0.1 nhưng URL vẫn là shop.example.test. Do đó, nó gửi đúng SNI và Host tương ứng. Đây là cách phù hợp để test certificate và HTTPS virtual host trên localhost trước khi DNS công khai trỏ tới server.

### 9.3. Kiểm tra location matching

Giả sử Nginx có các location:

~~~nginx
location = /healthz {
    return 200 "ok\n";
}

location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(php|cgi)$ {
    return 403;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Dùng curl để kiểm tra từng đường dẫn:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/assets/app.css
curl -i http://127.0.0.1:8080/test.php
curl -i http://127.0.0.1:8080/api/users
~~~

Mỗi request nên được đối chiếu với location dự kiến, status, response headers và nội dung. Nếu kết quả khác dự kiến, xem nginx -T để kiểm tra cấu hình đã nạp và thứ tự location matching.

### 9.4. Kiểm tra query string không làm thay đổi path routing ngoài ý muốn

~~~bash
curl -i 'http://127.0.0.1:8080/api/users?page=2&sort=name'
~~~

Nginx location matching chủ yếu dựa trên normalized URI path, không dùng query string để chọn prefix/regex location. Query string vẫn có thể được chuyển tới upstream và ảnh hưởng logic ứng dụng. Dùng dấu nháy quanh URL trong shell để ký tự & không bị diễn giải thành chạy nền.

### 9.5. Kiểm tra response do Nginx hay upstream tạo

Status và body có thể do Nginx tạo bằng return/deny hoặc do upstream trả. Hãy đối chiếu:

- Server/Location headers nếu hệ thống có quy ước.
- X-Request-ID được truyền tới upstream.
- Access log với upstream_status và upstream_addr.
- Error log khi connect/timeout.
- Body đặc trưng của Nginx hoặc ứng dụng.

Không dựa riêng vào Server header để kết luận vì header có thể bị ẩn, ghi đè hoặc thay đổi.

## 10. Kiểm tra TLS và HTTPS

### 10.1. Xác minh certificate mặc định

~~~bash
curl -v https://app.example.test/
~~~

curl xác minh certificate chain và hostname theo CA store mặc định. Nếu certificate không hợp lệ, hết hạn, thiếu intermediate hoặc hostname không khớp, curl thường dừng và trả lỗi TLS thay vì gửi HTTP request.

Đây là hành vi mong muốn trong kiểm thử. Không dùng tùy chọn bỏ xác minh làm giải pháp sửa lỗi certificate production.

### 10.2. Kiểm tra certificate lab với CA riêng

Nếu lab dùng CA nội bộ, chỉ định CA bundle:

~~~bash
curl --cacert ./lab-ca.pem -i https://app.example.test/
~~~

--cacert cung cấp CA dùng để xác minh server certificate. Cách này giữ việc xác minh certificate và hostname, phù hợp hơn bỏ xác minh.

### 10.3. --insecure chỉ dùng trong lab cô lập

~~~bash
curl -k -i https://127.0.0.1:18443/
~~~

-k hoặc --insecure bỏ qua xác minh certificate của peer, bao gồm việc xác minh chain tin cậy và hostname. Chỉ dùng tạm thời trong lab với endpoint đã xác định. Không đưa -k vào script CI production vì nó có thể che lỗi certificate chain hoặc hostname.

### 10.4. Kiểm tra TLS protocol

~~~bash
curl --tlsv1.2 -i https://app.example.test/
~~~

--tlsv1.2 đặt TLS 1.2 làm phiên bản tối thiểu, không có nghĩa luôn ép kết nối chỉ dùng đúng TLS 1.2. Cần phân biệt minimum TLS version với việc giới hạn maximum version; đọc tài liệu curl đúng phiên bản khi cần kiểm tra một khoảng protocol cụ thể.

### 10.5. Kiểm tra HTTP/2 và HTTP/3

~~~bash
curl --http2 -i https://app.example.test/
~~~

~~~bash
curl --http3-only -i https://app.example.test/
~~~

Các option HTTP/2/HTTP/3 chỉ hoạt động nếu curl build có hỗ trợ tương ứng. Kiểm tra:

~~~bash
curl --version
~~~

Trong output, xem danh sách Features và thông tin TLS backend. HTTP/3 cần build với backend hỗ trợ QUIC/HTTP/3; không phải mọi bản curl cài sẵn đều có.

### 10.6. Kiểm tra certificate hostname/SNI khi DNS chưa cập nhật

~~~bash
curl -v \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
~~~

Địa chỉ 203.0.113.10 là địa chỉ tài liệu minh họa, hãy thay bằng IP lab/server được phép kiểm tra. URL giữ hostname để curl xác minh certificate đúng tên và gửi SNI đúng.

## 11. Kiểm tra cache và conditional request

### 11.1. Kiểm tra cache headers

~~~bash
curl -sS -D - -o /dev/null https://static.example.test/assets/app.js
~~~

Xem các header:

- Cache-Control.
- Expires.
- ETag.
- Last-Modified.
- Age.
- Vary.
- X-Cache hoặc header debug riêng nếu hệ thống có cấu hình.

Age và X-Cache không bắt buộc phải có. Chúng chỉ xuất hiện nếu cache layer hoặc ứng dụng thêm header tương ứng.

### 11.2. Conditional request với ETag

Nếu response có ETag:

~~~bash
curl -i -H 'If-None-Match: "asset-v42"' \
  https://static.example.test/assets/app.js
~~~

Server có thể trả 304 Not Modified nếu representation chưa đổi. 304 không có response body. Dùng đúng ETag đã nhận từ response trước, bao gồm dấu quote theo giá trị thực.

### 11.3. Conditional request với Last-Modified

~~~bash
curl -i \
  -H 'If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT' \
  https://static.example.test/assets/app.js
~~~

Thay timestamp bằng Last-Modified thực tế. Kiểm tra 304 và headers đi kèm.

### 11.4. Kiểm tra cache hit/miss

Gửi cùng request nhiều lần:

~~~bash
curl -sS -D - -o /dev/null https://app.example.test/catalog
curl -sS -D - -o /dev/null https://app.example.test/catalog
~~~

So sánh Age, X-Cache hoặc log cache status nếu Nginx được cấu hình proxy_cache. Không giả định response thứ hai phải là HIT: cache key, method, cookie, authorization, Cache-Control, bypass/no-cache rules và cache validity đều ảnh hưởng kết quả.

### 11.5. Kiểm tra cache không lưu response riêng tư

Với endpoint trả dữ liệu cá nhân/session, kiểm tra Cache-Control và cache policy. Response có Set-Cookie hoặc Authorization context thường cần policy thận trọng. Không chỉ nhìn header; xác minh proxy_cache_bypass/proxy_no_cache và cache key theo cấu hình thực tế.

## 12. Kiểm tra CORS và security behavior

### 12.1. Kiểm tra CORS preflight

~~~bash
curl -i -X OPTIONS \
  -H 'Origin: https://frontend.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,authorization' \
  https://api.example.test/v1/orders
~~~

Kiểm tra các response headers như:

- Access-Control-Allow-Origin.
- Access-Control-Allow-Methods.
- Access-Control-Allow-Headers.
- Access-Control-Allow-Credentials.
- Access-Control-Max-Age.
- Vary: Origin.

Nếu cho phép credentials, Access-Control-Allow-Origin không thể dùng wildcard * theo browser CORS rules. Cần trả origin cụ thể đã được allowlist.

### 12.2. curl không thực thi CORS policy của browser

curl gửi request và hiển thị response. Nó không chặn JavaScript đọc response theo CORS như browser. Vì vậy, curl giúp kiểm tra server có phát header đúng hay không, nhưng không thay thế kiểm thử browser integration.

### 12.3. Kiểm tra authentication và authorization

Basic Auth:

~~~bash
curl -i -u demo:lab-password https://secure.example.test/private
~~~

Bearer token:

~~~bash
curl -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/me
~~~

Không ghi token thật trong shell history, terminal transcript hoặc CI output. Với token từ secret store, bảo đảm script không bật verbose/trace khi có credential. Kiểm tra response 401 khi thiếu/invalid credential và 403 khi đã xác thực nhưng không đủ quyền theo contract ứng dụng.

### 12.4. Kiểm tra method và access policy

~~~bash
curl -i -X TRACE https://app.example.test/
curl -i -X PUT https://static.example.test/assets/app.js
~~~

Nếu method bị cấm, kiểm tra status 405/403 theo policy và header Allow nếu có. Không chạy method phá hoại như DELETE trên dữ liệu production chỉ để thử status; dùng fixture/lab riêng.

## 13. WebSocket, gRPC và các giới hạn của curl

curl phù hợp kiểm tra HTTP request/response, headers, redirect, TLS và một số handshake. Tuy nhiên, không phải công cụ chuyên dụng cho mọi protocol được Nginx proxy.

### 13.1. WebSocket

WebSocket bắt đầu bằng HTTP handshake có Upgrade/Connection headers trong HTTP/1.1. Có thể quan sát một handshake bằng verbose output hoặc gửi header thử nghiệm, nhưng kiểm tra session, frame, ping/pong và reconnect cần client WebSocket chuyên dụng.

Ví dụ công cụ phù hợp có thể là websocat hoặc wscat. Với HTTP/2 WebSocket (extended CONNECT), yêu cầu client và server hỗ trợ đúng protocol; không suy luận từ một handshake HTTP/1.1.

### 13.2. gRPC

gRPC sử dụng HTTP/2, content type application/grpc và framing/protobuf. curl có thể giúp xem kết nối HTTP/2 hoặc headers ở mức thấp nhưng không phải lựa chọn phù hợp để tạo RPC protobuf chuẩn nếu không tự dựng frame.

Dùng grpcurl hoặc client được sinh từ protobuf để gọi method, gửi metadata và kiểm tra gRPC status/trailer. Khi Nginx dùng grpc_pass, kiểm tra cả HTTP status và grpc-status/trailer từ client chuyên dụng.

### 13.3. TCP/UDP stream proxy

curl không thay thế công cụ kiểm tra TCP/UDP stream như nc, openssl s_client hoặc client protocol tương ứng. Chọn công cụ theo protocol đang được proxy.
## 14. Đo thời gian và chẩn đoán hiệu năng

### 14.1. In timing fields với -w

~~~bash
curl -sS -o /dev/null \
  -w 'http_code=%{http_code}\nremote_ip=%{remote_ip}\nnamelookup=%{time_namelookup}\nconnect=%{time_connect}\ntls=%{time_appconnect}\nstarttransfer=%{time_starttransfer}\ntotal=%{time_total}\nsize=%{size_download}\n' \
  https://app.example.test/api/status
~~~

Các trường thường dùng:

| Trường | Ý nghĩa |
| --- | --- |
| time_namelookup | Thời gian phân giải hostname |
| time_connect | Thời gian tới khi TCP connection được thiết lập |
| time_appconnect | Thời gian tới khi TLS handshake hoàn tất; thường là 0 với HTTP không TLS |
| time_pretransfer | Thời điểm trước khi transfer bắt đầu |
| time_starttransfer | Thời gian tới byte đầu tiên (TTFB theo phép đo curl) |
| time_total | Tổng thời gian transfer |
| remote_ip | IP server mà curl kết nối |
| http_code | HTTP response status |
| size_download | Số byte body curl tải xuống |

Các giá trị time_* là thời gian tích lũy tính từ lúc bắt đầu request. Muốn ước lượng giai đoạn riêng, lấy hiệu giữa các mốc phù hợp. Ví dụ TLS handshake xấp xỉ time_appconnect trừ time_connect; thời gian từ sau kết nối tới byte đầu tiên xấp xỉ time_starttransfer trừ time_pretransfer. Đây là phép đo client-side, không phải profiling chính xác bên trong Nginx/backend.

### 14.2. Phân biệt connect timeout và response timeout

~~~bash
curl -sS \
  --connect-timeout 2 \
  --max-time 10 \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://api.example.test/slow
~~~

Nếu không kết nối được, xem DNS, TCP, firewall, listener và TLS. Nếu kết nối thành công nhưng request vượt max-time, xem upstream latency, timeout policy, response streaming và client/network.

### 14.3. So sánh trực tiếp và qua Nginx

Nếu backend có endpoint chỉ mở trong network lab, đo backend trực tiếp rồi đo qua Nginx:

~~~bash
curl -sS -o /dev/null -w 'direct=%{time_total}\n' http://127.0.0.1:9000/health
curl -sS -o /dev/null -w 'proxy=%{time_total}\n' http://127.0.0.1:8080/health
~~~

Chênh lệch không chỉ là overhead Nginx. DNS, network namespace, connection reuse, TLS, buffering, load và thời điểm đo đều có thể ảnh hưởng. Lặp lại đủ lần và so percentile thay vì kết luận từ một request.

### 14.4. Reuse connection

curl có thể reuse connection khi nhiều URL được gửi trong cùng một process. Nếu gọi curl riêng từng lần, mỗi process thường không chia sẻ connection cache với process tiếp theo. Để kiểm tra connection reuse, gửi nhiều URL trong một lần gọi hoặc dùng load test tool phù hợp; xem verbose output và server log để xác minh.

### 14.5. Retry cần hiểu semantics

curl có tùy chọn --retry cho một số lỗi tạm thời và status nhất định. Không bật retry mù quáng với POST/operation không idempotent: request đầu có thể đã được backend xử lý nhưng response bị mất, retry có thể tạo thao tác trùng lặp. Với API ghi, dùng idempotency key và retry policy do API contract quy định.

## 15. Tự động hóa kiểm tra bằng shell và CI

### 15.1. Kiểm tra status và body

~~~bash
#!/usr/bin/env bash
set -eu

BASE_URL=http://127.0.0.1:18080

status="$(curl -sS -o response.txt -w '%{http_code}' "$BASE_URL/healthz")"
test "$status" = "200"
grep -Fxq "ok" response.txt
~~~

Script dừng ngay khi một lệnh lỗi. Nó kiểm tra status độc lập với curl exit code và kiểm tra body đúng nội dung. Nếu test môi trường khác, gán BASE_URL bằng URL của môi trường đó trước khi chạy.

### 15.2. Kiểm tra JSON schema đơn giản

~~~bash
curl -fsS http://127.0.0.1:18080/profile | jq -e '
  .id == 42 and
  .role == "learner"
'
~~~

Nếu endpoint thay đổi response contract, test sẽ thất bại. Với API lớn, dùng JSON Schema validator hoặc contract test thay vì chỉ kiểm tra vài field.

### 15.3. Kiểm tra headers bằng file

~~~bash
curl -sS -D headers.txt -o body.txt http://127.0.0.1:18080/profile
grep -qi '^Content-Type: application/json' headers.txt
grep -qi '^Cache-Control: no-store' headers.txt
grep -qi '^Set-Cookie: session_id=' headers.txt
~~~

Header names không phân biệt hoa thường. Cần tránh giả định thứ tự header; kiểm tra theo tên và giá trị mong đợi.

### 15.4. Kiểm tra cookie jar

~~~bash
rm -f cookies.txt
curl -sS -c cookies.txt -o /dev/null http://127.0.0.1:18080/cookie
test -s cookies.txt
curl -sS -b cookies.txt -o account.txt -w '%{http_code}' http://127.0.0.1:18080/account
~~~

Cookie jar có thể chứa session credential. Bảo vệ file, không upload artifact này lên CI hoặc commit vào repository. Xóa file theo policy sau khi test.

### 15.5. Kiểm tra redirect

~~~bash
curl -sS -o /dev/null -D redirect-headers.txt http://127.0.0.1:18080/redirect
grep -qi '^Location: /healthz' redirect-headers.txt
~~~

Sau đó kiểm tra follow redirect riêng:

~~~bash
curl -sS -L -o final-body.txt -w '%{http_code}\n' http://127.0.0.1:18080/redirect
~~~

Tách kiểm tra redirect đầu tiên và response cuối để không bỏ qua lỗi chain.

### 15.6. Kiểm tra nhiều điều kiện cùng lúc

Một smoke test có thể xác nhận:

- Nginx config hợp lệ bằng nginx -t.
- Endpoint health trả 200.
- Header Content-Type đúng.
- Cookie có thuộc tính bắt buộc.
- JSON body có field quan trọng.
- Redirect tới hostname/path đúng.
- HTTPS certificate được xác minh.
- Upstream không trả 502/504.

Không nên đưa credential thật vào output của CI. Mask secret trong CI system và không bật curl -v trong job có Authorization/Cookie.

### 15.7. Phân biệt smoke test, integration test và load test

| Loại test | Mục đích | Công cụ phù hợp |
| --- | --- | --- |
| Smoke test | Xác nhận endpoint căn bản hoạt động | curl |
| Functional/API test | Kiểm tra method, body, headers và contract | curl + jq, Postman/Newman hoặc test framework |
| Integration test | Kiểm tra Nginx ↔ upstream, auth, cookie, cache | curl + backend fixture/container |
| TLS test | Certificate, SNI, protocol/cipher | curl, openssl s_client |
| Load test | Throughput, concurrency, latency percentile | k6, wrk, hey, vegeta hoặc công cụ chuyên dụng |

curl phù hợp một request hoặc chuỗi request có kiểm soát. Không dùng vòng lặp curl đơn giản làm benchmark production; nó không tạo tải phân phối chuẩn và thiếu phân tích concurrency/latency đầy đủ.
## 16. Lab: kiểm tra status, headers, cookie và body trên Nginx

Lab tạo Nginx cục bộ, publish port trên loopback và cung cấp các endpoint có response đã biết. Nó không cần backend Internet hoặc tài khoản bên ngoài.

### 16.1. Tạo thư mục

~~~bash
mkdir -p nginx-curl-lab
cd nginx-curl-lab
~~~

Tạo file nginx.conf:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr warn;

events {
    worker_connections 256;
}

http {
    access_log /dev/stdout;

    server {
        listen 8080 default_server;
        server_name app.example.test;

        add_header X-Lab-Server nginx-curl-lab always;
        add_header X-Content-Type-Options nosniff always;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location = /profile {
            default_type application/json;
            add_header X-Lab-Server nginx-curl-lab always;
            add_header X-Content-Type-Options nosniff always;
            add_header Cache-Control "no-store" always;
            add_header Set-Cookie "session_id=lab-session; Path=/; HttpOnly; SameSite=Lax" always;
            return 200 '{"id":42,"role":"learner"}';
        }

        location = /cookie {
            default_type text/plain;
            add_header X-Lab-Server nginx-curl-lab always;
            add_header Set-Cookie "session_id=lab-session; Path=/; HttpOnly; SameSite=Lax" always;
            return 200 "cookie issued\n";
        }

        location = /account {
            default_type text/plain;
            add_header X-Lab-Server nginx-curl-lab always;
            if ($http_cookie = "") {
                return 401 "cookie missing\n";
            }
            return 200 "cookie received\n";
        }

        location = /redirect {
            return 302 /healthz;
        }

        location = /bad {
            default_type application/json;
            return 400 '{"error":"invalid request"}';
        }

        location = /gone {
            return 410 "resource gone\n";
        }

        location = /cache {
            default_type text/plain;
            add_header Cache-Control "public, max-age=60" always;
            add_header ETag '"lab-v1"' always;
            return 200 "cache sample\n";
        }

        location / {
            default_type text/plain;
            return 404 "not found\n";
        }
    }
}
~~~

Các endpoint /profile và /cookie phát cookie phục vụ lab HTTP trên loopback. Cookie production dùng HTTPS nên cần Secure; không đưa session cookie lab này vào ứng dụng thật.

### 16.2. Tạo compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-curl-lab
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
~~~

### 16.3. Kiểm tra cấu hình và khởi động

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Nếu port 18080 đang được sử dụng, đổi host port trong compose.yaml. Container vẫn listen trên port 8080.

### 16.4. Kiểm tra health status và body

~~~bash
curl -i http://127.0.0.1:18080/healthz
~~~

Mong đợi status 200, Content-Type text/plain và body ok. Kiểm tra riêng status:

~~~bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18080/healthz
~~~

### 16.5. Kiểm tra JSON, header và cookie

~~~bash
curl -i http://127.0.0.1:18080/profile
~~~

Xác nhận status 200, Content-Type application/json, Cache-Control no-store, Set-Cookie có HttpOnly/SameSite=Lax và body có id 42 cùng role learner.

Parse JSON:

~~~bash
curl -fsS http://127.0.0.1:18080/profile | jq -e '.id == 42 and .role == "learner"'
~~~

### 16.6. Kiểm tra cookie jar

~~~bash
curl -i -c cookies.txt http://127.0.0.1:18080/cookie
curl -i -b cookies.txt http://127.0.0.1:18080/account
~~~

Đây là minh họa cookie persistence ở phía curl. Location /account chỉ kiểm tra request có Cookie header hay không, không xác thực session thực hoặc chữ ký cookie. Nếu cookie jar rỗng hoặc cookie không khớp Domain/Path, endpoint trả 401; nếu có cookie, endpoint trả 200. Muốn test authorization thực tế, cần backend fixture xác minh session và quyền truy cập.
### 16.7. Kiểm tra status lỗi

~~~bash
curl -i http://127.0.0.1:18080/bad
curl -i http://127.0.0.1:18080/gone
curl -i http://127.0.0.1:18080/missing
~~~

Mong đợi lần lượt 400, 410 và 404. So sánh status với body để xác minh response error format.

### 16.8. Kiểm tra redirect

~~~bash
curl -i http://127.0.0.1:18080/redirect
curl -i -L http://127.0.0.1:18080/redirect
~~~

Lệnh đầu cho thấy 302 và Location. Lệnh thứ hai theo redirect tới /healthz và nhận 200.

### 16.9. Kiểm tra virtual host

~~~bash
curl -i \
  --resolve app.example.test:18080:127.0.0.1 \
  http://app.example.test:18080/profile
~~~

URL chứa hostname app.example.test nên curl gửi Host tương ứng. --resolve ánh xạ hostname tới loopback chỉ cho request này.

### 16.10. Kiểm tra cache headers

~~~bash
curl -i http://127.0.0.1:18080/cache
~~~

Mong đợi Cache-Control public, max-age=60 và ETag lab-v1. Endpoint này chỉ minh họa headers; nó không tự thực hiện conditional 304 hoặc proxy cache HIT.

### 16.11. Đọc log và dọn lab

~~~bash
docker logs --tail=100 nginx-curl-lab
docker compose down
~~~

Access log cho biết request URI và status. Khi tích hợp backend thật, thêm request ID và upstream timing để đối chiếu với response curl.

## 17. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| curl exit code 0 nhưng HTTP 404 | curl hoàn thành transport, server trả HTTP error | Kiểm tra %{http_code}; dùng --fail/--fail-with-body |
| Status 000 | Không nhận được HTTP response hoàn chỉnh | Kiểm tra DNS, TCP, TLS, timeout và verbose output |
| 301/302 lặp lại | Redirect loop giữa HTTP/HTTPS hoặc hostname | Xem từng Location, scheme và forwarded proto |
| 403 dù file tồn tại | Permission, access rule hoặc location policy | Kiểm tra Nginx error log, allow/deny và filesystem |
| 404 ở một hostname | Chọn sai virtual host hoặc location | Kiểm tra URL Host, --resolve và nginx -T |
| 502 | Upstream connection/refused/reset hoặc response lỗi | Kiểm tra upstream address, error log và backend health |
| 504 | Upstream hoặc dependency chậm quá timeout | So sánh request_time và upstream_response_time |
| Content-Type sai | default_type, types mapping hoặc upstream header | Kiểm tra response headers và cấu hình location |
| Cookie không được gửi lại | Cookie Domain/Path/Secure không khớp URL hoặc jar không lưu | Kiểm tra Set-Cookie và file cookie jar |
| Cookie bị lặp | Nginx và upstream cùng thêm hoặc nhiều cookie cùng name/path | Kiểm tra từng Set-Cookie và proxy_cookie_* |
| Certificate verify failed | CA chain, expiry hoặc hostname mismatch | Dùng -v, --cacert và --resolve |
| Host đúng nhưng certificate sai | TLS SNI không khớp hostname | Dùng hostname trong URL và --resolve thay cho chỉ sửa Host header |
| Header bảo mật biến mất ở location | add_header inheritance hoặc location override | Xem nginx -T và response theo từng location |
| JSON parse lỗi | Body không phải JSON hoặc có error page | Xem status, Content-Type và body gốc |
| curl theo redirect nhưng kết quả lạ | Method/body thay đổi hoặc header không phù hợp | Xem headers từng bước, status và Location |
| CORS vẫn lỗi trong browser dù curl thành công | curl không enforce browser CORS | Kiểm tra preflight và thử trong browser |
| HTTP/2 option không hoạt động | curl build thiếu HTTP/2 support | Kiểm tra curl --version và TLS backend |
| Response chậm | DNS, connect, TLS, upstream hoặc body transfer | In timing fields và đối chiếu Nginx/backend logs |

### 17.1. Quy trình điều tra một response bất thường

1. Ghi lại URL, method, Host và thời điểm request.
2. Chạy curl -i để xem status, headers và body.
3. Chạy curl -v nếu cần phân tích kết nối/TLS; che dữ liệu nhạy cảm trước khi chia sẻ.
4. Tách headers và body bằng -D/-o để phân tích chính xác.
5. Kiểm tra redirect từng bước, không follow ngay nếu đích chưa rõ.
6. Với HTTPS virtual host, dùng --resolve để giữ hostname và SNI.
7. Đối chiếu access log/error log Nginx bằng timestamp/request ID.
8. Nếu là reverse proxy, xem upstream status/address/response time.
9. Kiểm tra backend log hoặc trace.
10. Lặp lại test sau khi sửa và lưu command/assertion làm regression test.

## 18. Checklist kiểm thử bằng curl

### Request

1. Dùng đúng URL, method và query parameters.
2. Gửi Accept và Content-Type theo API contract.
3. Dùng --data-binary hoặc -F phù hợp với body.
4. Kiểm tra Host và virtual host.
5. Không giả mạo forwarded headers ngoài lab/trusted proxy context.

### Response

6. Xác minh status code, không chỉ curl exit code.
7. Kiểm tra Content-Type và body format.
8. Kiểm tra Location và redirect chain.
9. Kiểm tra cache headers và conditional response.
10. Kiểm tra security headers theo từng location.

### Cookie và bảo mật

11. Kiểm tra mọi Set-Cookie, không chỉ cookie đầu tiên.
12. Kiểm tra Secure, HttpOnly, SameSite, Domain, Path và expiry.
13. Dùng cookie jar cho session flow.
14. Không ghi credential vào shell history, cookie artifact hoặc CI logs.
15. Không dùng -k để bỏ qua lỗi TLS production.

### Proxy và protocol

16. Dùng --resolve để test hostname/SNI trước khi đổi DNS.
17. Đối chiếu response với Nginx access/error logs.
18. Kiểm tra upstream headers/status/time.
19. Dùng client chuyên dụng cho WebSocket/gRPC.
20. Kiểm tra HTTP/2/HTTP/3 support trong curl build.

### Automation

21. Dùng --fail-with-body khi cần exit code và giữ body lỗi.
22. Dùng -w để ghi status/timing có cấu trúc.
23. Dùng jq hoặc validator để kiểm tra body.
24. Giới hạn timeout và tránh retry operation không idempotent.
## 19. Câu hỏi tự kiểm tra

**Câu 1.** curl mặc định hiển thị phần nào của HTTP response?

**Câu 2.** -i và -I khác nhau thế nào?

**Câu 3.** Khi nào nên dùng -v?

**Câu 4.** Vì sao curl exit code 0 không có nghĩa HTTP status là 2xx?

**Câu 5.** --fail và --fail-with-body khác nhau thế nào?

**Câu 6.** -D, -o và -w dùng để làm gì?

**Câu 7.** Vì sao Content-Type request khác Accept request header?

**Câu 8.** Vì sao không nên nối query string bằng chuỗi thủ công?

**Câu 9.** -X POST có tự tạo request body không?

**Câu 10.** --data-binary khác -F thế nào?

**Câu 11.** Cookie jar -b và -c dùng để làm gì?

**Câu 12.** Vì sao curl không thay thế browser khi test SameSite/CORS?

**Câu 13.** Các thuộc tính Secure và HttpOnly bảo vệ điều gì?

**Câu 14.** Vì sao 301/302 cần được kiểm tra khác 307/308 khi request là POST?

**Câu 15.** Vì sao -L có thể gây rủi ro khi request chứa custom credential header?

**Câu 16.** Host header và TLS SNI khác nhau ở thời điểm nào?

**Câu 17.** Vì sao --resolve hữu ích khi test HTTPS virtual host?

**Câu 18.** Vì sao -k không nên dùng trong kiểm thử production?

**Câu 19.** stub_status hay access log giúp kiểm tra response status chi tiết hơn?

**Câu 20.** Vì sao 304 có body rỗng?

**Câu 21.** curl có tự thực thi CORS policy của browser không?

**Câu 22.** Công cụ nào phù hợp để gọi gRPC method bằng protobuf?

**Câu 23.** Những timing field nào giúp tách DNS, TCP, TLS và TTFB?

**Câu 24.** Vì sao không nên retry POST không idempotent một cách tự động?

**Câu 25.** Một smoke test curl tốt nên xác nhận những điều kiện nào?

### Đáp án tham khảo

1. Body; headers chỉ hiện khi dùng -i/-D/-v.
2. -i in headers cùng body; -I gửi HEAD và không lấy body.
3. Khi cần xem DNS, TCP, TLS, request và response headers.
4. Vì mặc định curl coi HTTP response 4xx/5xx vẫn là transfer hoàn tất.
5. Cả hai báo lỗi HTTP; --fail-with-body vẫn giữ response body.
6. -D ghi headers, -o ghi body, -w in metadata.
7. Content-Type mô tả body gửi; Accept mô tả representation muốn nhận.
8. Vì ký tự đặc biệt có thể cần URL-encode và shell có thể diễn giải ký tự.
9. Không; -X chỉ chọn method.
10. --data-binary gửi raw body; -F tạo multipart form.
11. -b đọc/gửi cookie; -c ghi cookie nhận được.
12. curl không chạy JavaScript và không enforce browser cookie/CORS policy.
13. Secure giới hạn gửi qua HTTPS; HttpOnly chặn JavaScript đọc cookie.
14. 301/302 có behavior tương thích có thể đổi POST thành GET; 307/308 giữ method/body.
15. Header tùy chỉnh có thể tiếp tục đi qua redirect; phải kiểm tra đích.
16. SNI trong TLS handshake trước HTTP request; Host nằm trong HTTP request.
17. Nó ánh xạ hostname tới IP mà giữ URL hostname cho SNI và Host.
18. Nó bỏ qua xác minh certificate và có thể che lỗi TLS.
19. Access log có thể ghi status theo request; stub_status không có status breakdown.
20. 304 báo representation chưa đổi và không gửi body.
21. Không; browser mới enforce CORS.
22. grpcurl hoặc client sinh từ protobuf.
23. time_namelookup, time_connect, time_appconnect, time_starttransfer và time_total.
24. Backend có thể đã xử lý request trước khi response mất; retry có thể tạo thao tác trùng.
25. Status, headers, body contract, cookie, redirect/TLS và kết quả upstream.

## 20. Tài liệu tham khảo

- [curl man page](https://curl.se/docs/manpage.html) — tùy chọn request, response, cookie, redirect và timing.
- [Everything curl](https://everything.curl.dev/) — cách curl xử lý URL, HTTP, TLS, cookie và connection.
- [Nginx HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — server/location, return, header và request processing.
- [Nginx Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_pass, proxy_set_header và upstream response behavior.
- [Nginx SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) — TLS, certificate và SNI.
- [Nginx Headers Module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — add_header và expires.
- [MDN HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status) — ý nghĩa status code.
- [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) — cookie attributes và browser behavior.
- [MDN CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — preflight và browser CORS enforcement.
- [gRPC over HTTP/2](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md) — protocol mapping và trailers.

**Kết luận:** curl cho phép kiểm tra Nginx từ góc nhìn HTTP client: status, headers, cookie, body, redirect, hostname, TLS và timing. Hãy tách transport exit code khỏi HTTP status, xác minh Host/SNI bằng --resolve, dùng cookie jar cho session flow và viết assertion có thể chạy lại. Với WebSocket/gRPC và browser policy, chọn client chuyên dụng để xác minh protocol behavior đầy đủ.









