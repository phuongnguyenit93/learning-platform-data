# Xây dựng ma trận tên miền, đường dẫn, phương thức và giao thức

## 1. Vì sao cần ma trận kiểm thử cho Nginx?

Nginx chọn cách xử lý request dựa trên nhiều thông tin: địa chỉ listener, tên miền, SNI của TLS, URI, phương thức HTTP và giao thức kết nối. Một cấu hình có thể trả đúng nội dung ở một URL nhưng định tuyến sai khi đổi Host header, thêm dấu `/`, dùng phương thức khác hoặc chuyển từ HTTP/1.1 sang HTTPS/HTTP/2.

Ví dụ, cùng một đường dẫn `/api/orders` có thể đi tới những nơi khác nhau tùy virtual host. `app.example.test` phục vụ frontend, `api.example.test` chuyển request tới API upstream, còn một hostname không xác định có thể rơi vào default server. Tại mỗi host, `location` lại chọn xử lý dựa trên URI đã chuẩn hóa. Phương thức có thể được cho phép, từ chối hoặc chuyển tiếp tới ứng dụng. Giao thức có thể làm thay đổi handshake, header, kết nối dài và cách client trao đổi dữ liệu.

Ma trận kiểm thử ghi rõ tổ hợp đầu vào, route kỳ vọng và kết quả cần quan sát. Nó giúp nhóm vận hành kiểm tra cả đường đi đúng lẫn các trường hợp biên, tránh chỉ thử một trang chủ rồi kết luận toàn bộ cấu hình hoạt động.

Bài thuộc chương **Kiểm thử** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định các chiều kiểm thử: tên miền, đường dẫn, phương thức và giao thức.
2. Thiết kế test case bao phủ virtual host, default server và SNI.
3. Kiểm tra thứ tự khớp `location`, URI chuẩn hóa và rewrite.
4. Kiểm tra phương thức HTTP được cho phép hoặc bị từ chối.
5. Kiểm tra HTTP, HTTPS, HTTP/1.1, HTTP/2 và các giao thức ứng dụng như WebSocket/gRPC.
6. Tạo test matrix có expected status, header, body và upstream.
7. Tự động hóa smoke test bằng curl và công cụ giao thức phù hợp.
8. Phân biệt lỗi cấu hình Nginx với lỗi backend, DNS, TLS hoặc test fixture.

## 2. Bốn chiều chính của ma trận

Một test case cơ bản có thể biểu diễn như sau:

```text
Test case = (Host, Path, Method, Protocol)
Expected  = (Virtual host, Location, Upstream, Status, Headers, Body)
```

Bốn chiều đầu mô tả request gửi vào. Phần Expected mô tả Nginx phải chọn cấu hình nào và client phải nhận được điều gì.

| Chiều | Cần kiểm tra | Ví dụ |
|---|---|---|
| Tên miền (Host) | Virtual host, default server, SNI và Host header | `app.example.test`, `api.example.test`, hostname không xác định |
| Đường dẫn (Path) | Exact/prefix/regex location, slash, query, rewrite | `/`, `/api/health`, `/assets/app.css`, `/admin` |
| Phương thức (Method) | Method được phép, method bị từ chối và hành vi ứng dụng | GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS |
| Giao thức (Protocol) | HTTP scheme/version, TLS, ALPN và giao thức ứng dụng | HTTP/1.1, HTTPS, HTTP/2, WebSocket, gRPC |

Không nhất thiết tạo toàn bộ tích Descartes của mọi giá trị. Nếu có 5 host, 20 path, 7 method và 4 protocol thì đã có 2.800 tổ hợp, chưa kể header và trạng thái backend. Thay vào đó, phân nhóm route, chọn các tổ hợp đại diện, kiểm tra boundary và thêm test pairwise cho những chiều có thể tương tác.

### 2.1. Mỗi test case phải có expected result cụ thể

Không ghi expected chung chung như “request thành công”. Một test case tốt cần nêu:

- Host/SNI mà client sử dụng.
- Scheme và HTTP version.
- Method, path và query string.
- Header quan trọng như `Content-Type`, `Origin`, `Upgrade`, `Authorization`.
- Virtual host, location và upstream dự kiến.
- HTTP status, response header và một phần body cần xác minh.
- Backend nào nhận request nếu test có thể quan sát.
- Log hoặc metric cần có khi test thất bại.

Ví dụ:

| Trường | Giá trị |
|---|---|
| Host/SNI | `api.example.test` |
| Request | `GET /api/health` |
| Protocol | HTTPS, HTTP/2 nếu client hỗ trợ |
| Route kỳ vọng | API virtual host → `/api/` → `api_backend` |
| Kết quả | HTTP 200, body chứa `ok`, backend nhận đúng path |
| Kiểm tra thêm | `Content-Type`, request ID, access log và upstream status |

### 2.2. Chia test theo mức độ

- **Positive test:** đầu vào hợp lệ phải tới đúng virtual host/location/upstream.
- **Negative test:** hostname lạ, method không cho phép, route bị chặn phải nhận kết quả đã định nghĩa.
- **Boundary test:** `/api`, `/api/`, `/api/x`, path có dấu slash lặp, query string và URI mã hóa.
- **Precedence test:** exact location, prefix có `^~`, regex location và default server.
- **Protocol test:** cùng route qua HTTP/1.1, HTTPS/HTTP/2 hoặc giao thức ứng dụng.
- **Regression test:** các route cũ vẫn hoạt động sau khi thêm server block, rewrite hoặc snippet mới.

Mỗi test nên kiểm tra một giả thuyết chính. Nếu một test đồng thời thay Host, path, method, protocol và auth header, khi thất bại sẽ khó biết chiều nào gây lỗi.

## 3. Lập danh mục virtual host và tên miền

Nginx có thể phục vụ nhiều virtual host trên cùng địa chỉ IP/port. Nginx chọn server block dựa trên địa chỉ listener và tên server. Với HTTPS, TLS SNI tham gia chọn cấu hình TLS/certificate trước khi HTTP request được xử lý; Host header sau đó cũng có thể ảnh hưởng việc chọn server cho request.

### 3.1. Danh sách host cần kiểm tra

Bắt đầu bằng bảng ánh xạ hostname:

| Hostname | Listener | TLS/SNI | Server block kỳ vọng | Vai trò |
|---|---|---|---|---|
| `app.example.test` | 80, 443 | Có | `server_name app.example.test` | Frontend/static |
| `api.example.test` | 443 | Có | `server_name api.example.test` | Reverse proxy API |
| `admin.example.test` | 443 | Có | `server_name admin.example.test` | Khu vực quản trị |
| Host không xác định | 80, 443 | Tùy test | Default server | Từ chối hoặc trang mặc định |

Bảng này nên được duy trì cùng thay đổi cấu hình. Khi thêm hostname, thêm test cho host mới và kiểm tra rằng hostname đó không làm thay đổi default server hoặc server block đang hoạt động.

### 3.2. Kiểm tra Host header và default server

Với HTTP thuần, có thể gửi request tới IP nhưng chỉ định Host header:

```bash
curl -i -H 'Host: app.example.test' http://127.0.0.1/
curl -i -H 'Host: api.example.test' http://127.0.0.1/api/health
curl -i -H 'Host: unknown.example.test' http://127.0.0.1/
```

Các lệnh này kiểm tra cách Nginx chọn virtual host theo Host header trên listener HTTP. Kết quả cho hostname lạ phải khớp policy của default server, chẳng hạn 404, 444 hoặc nội dung mặc định. Không mặc định rằng Nginx sẽ luôn trả 404; kết quả phụ thuộc cấu hình `default_server`.

Nên có test riêng cho request không có Host hợp lệ và Host sai định dạng nếu listener nhận các request đó. Xác định expected behavior theo phiên bản Nginx và cách client gửi request.

### 3.3. Kiểm tra HTTPS phải giữ đúng SNI

Với HTTPS, chỉ thêm `-H 'Host: ...'` vào một URL dùng IP không đủ để kiểm tra SNI. TLS handshake diễn ra trước khi HTTP Host header được gửi. Hãy dùng hostname trong URL và ánh xạ hostname đó tới IP test bằng `--resolve`:

```bash
curl -i \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/

curl -i \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://api.example.test/api/health
```

`--resolve` giúp curl kết nối tới IP test trong khi vẫn dùng hostname URL cho SNI, certificate hostname verification và HTTP Host header. Dùng CA test tin cậy thay vì bỏ qua xác thực TLS. Không thêm `-k` vào test chứng thư vì tùy chọn này che giấu lỗi certificate.

### 3.4. Kiểm tra trường hợp SNI và Host không khớp

Có thể cố ý tạo request mà SNI và Host header khác nhau để xác minh policy:

```bash
curl -i \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  -H 'Host: api.example.test' \
  https://app.example.test/
```

Trong ví dụ, SNI và certificate verification dùng `app.example.test`, còn Host header là `api.example.test`. Kết quả cần được xác định trước: có thể request được xử lý theo server block phù hợp Host sau handshake, hoặc bị từ chối theo thiết kế. Đồng thời kiểm tra certificate mà server đã gửi trong handshake. Đây là test quan trọng khi nhiều hostname chia sẻ một listener TLS.

## 4. Lập danh mục đường dẫn và quy tắc location

`location` chọn cách xử lý URI trong server block đã được chọn. Vì vậy, cần kiểm tra hostname trước, sau đó kiểm tra path. Một route đúng ở `app.example.test` không chứng minh cùng path được cấu hình đúng ở `api.example.test`.

### 4.1. Nhóm path theo hành vi

| Nhóm | Ví dụ | Hành vi cần xác minh |
|---|---|---|
| Root | `/` | Trang mặc định hoặc ứng dụng frontend |
| Static | `/assets/app.css` | `root`/`alias`, MIME type, cache header |
| API prefix | `/api/health` | Proxy tới API upstream |
| Exact path | `/healthz` | Exact location, health response |
| Admin | `/admin/` | Authentication/IP allowlist |
| WebSocket | `/ws/chat` | Upgrade và kết nối dài |
| gRPC | `/inventory.Inventory/GetItem` | `grpc_pass`, HTTP/2 và gRPC status |
| Không tồn tại | `/missing/path` | 404 hoặc fallback đã định nghĩa |

Thêm các biến thể boundary cho mỗi prefix:

- `/api` và `/api/`.
- `/api/health` và `/api/health/`.
- `/assets` và `/assets/`.
- `/admin` và `/admin/`.
- Path có query string như `/search?q=nginx`.
- Path có percent-encoding như `/files/a%20b.txt`.
- Path có dấu chấm, dấu slash lặp hoặc segment `..` để kiểm tra chuẩn hóa và policy.

Query string không tham gia lựa chọn `location`; Nginx so khớp URI đã chuẩn hóa. Tuy vậy, query string có thể được chuyển tiếp tới backend và ảnh hưởng logic ứng dụng, nên cần kiểm tra riêng nội dung `$args` và URI nhận ở upstream.

### 4.2. Kiểm tra thứ tự khớp location

Các loại location chính:

| Cú pháp | Ý nghĩa |
|---|---|
| `location = /path` | Khớp chính xác URI |
| `location ^~ /prefix/` | Prefix ưu tiên; khi đã khớp thì không xét regex |
| `location /prefix/` | Prefix thông thường; Nginx nhớ prefix dài nhất rồi có thể xét regex |
| `location ~ pattern` | Regex phân biệt hoa/thường |
| `location ~* pattern` | Regex không phân biệt hoa/thường |

Nginx ưu tiên exact match. Nếu không có exact match, nó tìm prefix dài nhất. Với prefix thông thường, các regex location được xét theo thứ tự xuất hiện và regex đầu tiên khớp có thể được chọn. Prefix có `^~` ngăn bước xét regex sau khi prefix đó được chọn.

Ví dụ cấu hình:

```nginx
server {
    server_name app.example.test;

    location = /healthz {
        return 200 "health\n";
    }

    location ^~ /assets/ {
        root /srv/www;
        expires 1h;
    }

    location ~* \.(css|js|png|jpg)$ {
        root /srv/www;
    }

    location /api/ {
        proxy_pass http://api_backend;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Test cần chứng minh `/healthz` đi vào exact location, `/assets/app.css` đi vào prefix có `^~`, `/other.js` khớp regex và `/dashboard` rơi vào fallback. Đừng chỉ xác nhận status; dùng body/header hoặc log route để biết location thực sự đã xử lý request.

### 4.3. URI chuẩn hóa và path boundary

Nginx thực hiện chuẩn hóa URI trước khi so khớp location, bao gồm giải mã phần `%XX`, xử lý segment `.`/`..` và có thể hợp nhất dấu slash liên tiếp tùy `merge_slashes`. Vì vậy, path mà client gửi và `$uri` trong Nginx có thể khác nhau.

Test các biến thể sau với expected result rõ ràng:

| Request target | Điểm cần xác minh |
|---|---|
| `/api/health` | Route chuẩn |
| `/api//health` | Ảnh hưởng `merge_slashes` |
| `/api/../admin` | URI sau chuẩn hóa có thể chuyển sang route khác |
| `/files/a%20b.txt` | Percent-encoding và tên file |
| `/search?q=a%2Fb` | Query string được giữ đúng |
| `/api/health/` | Chính sách trailing slash |

Không giả định mọi URI bất thường đều bị Nginx từ chối. Nếu path được chuẩn hóa thành route nhạy cảm, kiểm tra ACL/auth sau chuẩn hóa và hành vi của backend. Với endpoint file, tránh thiết kế `alias`/rewrite có thể cho phép truy cập ra ngoài thư mục dự kiến.

### 4.4. Kiểm tra proxy_pass có hoặc không có URI

Cách viết `proxy_pass` ảnh hưởng URI được gửi tới upstream:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}

location /v2/ {
    proxy_pass http://api_backend/internal/;
}
```

Ở ví dụ đầu, URI request thường được chuyển tiếp giữ nguyên theo quy tắc proxy_pass không kèm URI. Ở ví dụ sau, phần URI khớp location được thay bằng `/internal/`. Kết quả cụ thể còn phụ thuộc rewrite và URI đã chuẩn hóa; hãy kiểm tra path backend thực nhận bằng access log hoặc fixture ghi request target.

Đưa vào ma trận cả `/api`, `/api/`, `/api/items/42` và route có query string. Kiểm tra redirect slash nếu có `proxy_pass` trong location kết thúc bằng `/` và `proxy_redirect`/rewrite được cấu hình.
## 5. Lập ma trận phương thức HTTP

Nginx có thể chuyển tiếp nhiều method tới upstream. Việc method có hợp lệ với route hay không thường là contract của ứng dụng, nhưng Nginx cũng có thể giới hạn method bằng access policy hoặc xử lý một số method tại edge. Ma trận cần ghi rõ nơi chịu trách nhiệm cho từng quyết định.

### 5.1. Các method thường cần kiểm tra

| Method | Mục đích thường gặp | Điều cần xác minh |
|---|---|---|
| GET | Đọc tài nguyên | Status, body, cache policy và upstream |
| HEAD | Lấy header không lấy body | Status/header tương ứng GET, response body rỗng |
| POST | Tạo tài nguyên hoặc gửi thao tác | Body được chuyển tiếp, content type, auth và retry policy |
| PUT | Thay thế tài nguyên | Route có cho phép; body và status theo API contract |
| PATCH | Cập nhật một phần | Content type, body và xử lý method |
| DELETE | Xóa tài nguyên | Auth/authorization và kết quả theo contract |
| OPTIONS | Khám phá method hoặc CORS preflight | Allow/CORS headers, status và xử lý trước proxy |
| Method lạ | Kiểm tra policy | Bị từ chối theo expected status, không rơi vào route không mong muốn |

Không mặc định mọi route phải hỗ trợ mọi method. Một static location có thể chỉ cho GET/HEAD; API collection có thể hỗ trợ GET/POST; một endpoint health có thể chỉ cho GET. Lấy danh sách method từ contract của từng route.

### 5.2. Test method bằng curl

Các lệnh sau gửi cùng một path với nhiều method:

```bash
curl -i --request GET  https://api.example.test/api/orders
curl -I https://api.example.test/api/orders
curl -i --request POST \
  -H 'Content-Type: application/json' \
  --data '{"sku":"demo","quantity":1}' \
  https://api.example.test/api/orders
curl -i --request PUT \
  -H 'Content-Type: application/json' \
  --data '{"status":"held"}' \
  https://api.example.test/api/orders/42
curl -i --request PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"status":"shipped"}' \
  https://api.example.test/api/orders/42
curl -i --request DELETE https://api.example.test/api/orders/42
```

Trong CI, dùng dữ liệu fixture có thể tạo/xóa an toàn. Không chạy POST/PUT/PATCH/DELETE lên production chỉ để kiểm tra nếu chưa có test account, test tenant và quy trình dọn dữ liệu.

Với HEAD, dùng `curl -I` hoặc `--head`. Kiểm tra status và header, đồng thời xác nhận response body không được gửi. Đừng dùng `-X HEAD` thay cho chế độ HEAD của curl nếu mục tiêu là kiểm tra đúng hành vi client.

### 5.3. Kiểm tra method bị giới hạn

Nếu Nginx giới hạn method trong một location:

```nginx
location /static/ {
    root /srv/www;

    limit_except GET {
        deny all;
    }
}
```

Trong cấu hình này, GET và HEAD được phép; các method khác bị từ chối theo access policy, thường là 403. `limit_except` không tự biến mọi method bị cấm thành 405. Nếu API contract yêu cầu 405 Method Not Allowed, hãy kiểm tra ứng dụng hoặc cấu hình response tại edge trả đúng 405 và header `Allow` phù hợp.

Có thể kiểm tra nhanh:

```bash
curl -i --request GET  https://app.example.test/static/app.css
curl -I https://app.example.test/static/app.css
curl -i --request POST https://app.example.test/static/app.css
```

Expected trong ví dụ là GET/HEAD thành công và POST bị từ chối. Status thực tế phải được ghi theo cấu hình đang triển khai.

### 5.4. Kiểm tra OPTIONS và CORS preflight

CORS preflight thường là OPTIONS request có `Origin`, `Access-Control-Request-Method` và có thể có `Access-Control-Request-Headers`:

```bash
curl -i --request OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/api/orders
```

Kiểm tra:

- Status theo policy, thường là 204 hoặc 200.
- `Access-Control-Allow-Origin` chỉ chứa origin được phép.
- `Access-Control-Allow-Methods` có method mà client muốn gọi.
- `Access-Control-Allow-Headers` cho phép đúng header cần thiết.
- `Vary: Origin` có mặt khi response thay đổi theo Origin.
- Origin lạ không được nhận quyền CORS rộng hơn policy.

CORS là policy của trình duyệt; curl không thực thi CORS như browser. curl chỉ giúp kiểm tra response header. Nên có browser/integration test khi cần xác nhận hành vi thực của frontend.

### 5.5. Bảo đảm method không bị thay đổi ngoài ý muốn

Nếu Nginx dùng `rewrite`, `error_page`, internal redirect hoặc proxy sang nhiều ứng dụng, xác minh method và body mà backend thực nhận. `proxy_method` có thể ghi đè method gửi upstream; `proxy_pass_request_body` và `proxy_pass_request_headers` cũng ảnh hưởng dữ liệu được chuyển tiếp.

Fixture backend có thể ghi method, URI và content length vào response hoặc log để test. Tránh ghi nội dung nhạy cảm của request body vào CI log.
## 6. Lập ma trận giao thức và TLS

Cùng một host/path/method có thể có hành vi khác khi thay scheme hoặc HTTP version. Phải xác định rõ protocol mà listener hỗ trợ và client thực sự đã thương lượng.

### 6.1. HTTP và HTTPS

Nếu website chuyển HTTP sang HTTPS, test cả hai đầu:

```bash
curl -i --max-redirs 0 http://app.example.test/
curl -i --location --max-redirs 3 http://app.example.test/
curl -i --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/
```

Test đầu xác minh status và `Location` của redirect mà không tự đi theo. Test thứ hai xác minh chuỗi redirect cuối cùng và giới hạn số redirect để tránh loop. Test cuối xác minh HTTPS với hostname/SNI và CA test.

Các trường cần kiểm tra:

- HTTP có redirect đúng scheme/host/path và không tạo redirect loop.
- HTTPS có certificate đúng hostname, còn hạn và chain được client tin cậy.
- `Strict-Transport-Security` chỉ được gửi khi policy TLS đã sẵn sàng.
- Không lộ nội dung nhạy cảm qua HTTP trước redirect nếu route cần bảo vệ.
- Redirect không làm mất query string hoặc thay đổi path ngoài ý muốn.

### 6.2. HTTP/1.1 và HTTP/2

Dùng `curl -V` để kiểm tra client có hỗ trợ HTTP/2. Sau đó gửi cùng request bằng từng version:

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'http_version=%{http_version} status=%{http_code}\n' \
  https://api.example.test/api/health

curl --http2 -sS -o /dev/null \
  -w 'http_version=%{http_version} status=%{http_code}\n' \
  https://api.example.test/api/health
```

Kiểm tra giá trị `http_version` trong output để xác nhận protocol được thương lượng thực tế. `--http2` yêu cầu HTTP/2 qua TLS/ALPN trong cách dùng này; nếu client không hỗ trợ hoặc server không quảng bá h2, kết quả có thể fallback sang HTTP/1.1.

Cú pháp bật HTTP/2 phía Nginx phụ thuộc phiên bản. Từ Nginx 1.25.1, có thể dùng `http2 on;` trong server context cùng listener TLS; cấu hình cũ thường dùng tham số `http2` trên `listen`. Dùng cú pháp phù hợp phiên bản production và kiểm tra bằng chính binary đó.

### 6.3. Kiểm tra TLS handshake và ALPN

`openssl s_client` cho phép quan sát certificate, SNI và ALPN:

```bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername api.example.test \
  -alpn h2,http/1.1 \
  -CAfile ci/certs/test-ca.crt \
  -verify_return_error
```

Xem certificate được gửi, kết quả verify và protocol ALPN được chọn. Nếu cần kiểm tra hostname, dùng thêm `-verify_hostname api.example.test` trên phiên bản OpenSSL hỗ trợ tùy chọn này.

Một handshake TLS thành công không chứng minh route HTTP hoạt động. Sau handshake, vẫn cần gửi request với Host/path/method tương ứng. Ngược lại, curl thành công với `-k` không chứng minh certificate hợp lệ.

### 6.4. WebSocket

WebSocket bắt đầu bằng HTTP/1.1 Upgrade handshake rồi giữ kết nối hai chiều lâu dài. Test cần xác minh cả handshake lẫn khả năng trao đổi frame sau khi kết nối được nâng cấp.

Cấu hình proxy thường có dạng:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

location /ws/ {
    proxy_pass http://ws_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
```

Có thể dùng `websocat` để test handshake và gửi/nhận message:

```bash
websocat -v ws://127.0.0.1:8080/ws/chat
```

Với TLS:

```bash
websocat -v \
  wss://app.example.test:8443/ws/chat
```

Cấu hình DNS hoặc hosts của runner để `app.example.test` trỏ tới IP test, đồng thời cài CA test vào trust store của runner. Như vậy URL dùng đúng hostname cho HTTP Host và TLS SNI, còn client vẫn xác minh certificate. Không dùng chế độ bỏ qua xác thực TLS trong test chứng thư. Cú pháp option của websocat có thể khác theo phiên bản; xác nhận bằng `websocat --help`. Expected result gồm handshake thành công (HTTP 101), message client gửi tới được backend và message phản hồi quay lại client. Cũng test auth, origin policy, idle timeout và đóng kết nối.

### 6.5. gRPC

gRPC dùng HTTP/2 và có semantics riêng cho status. Nginx reverse proxy gRPC dùng `grpc_pass`, không dùng `proxy_pass` như HTTP API thông thường:

```nginx
location /inventory.Inventory/ {
    grpc_pass grpc://inventory_backend;
}
```

Test bằng `grpcurl` với service/method đã biết và descriptor/proto phù hợp:

```bash
grpcurl -cacert ci/certs/test-ca.crt \
  -d '{"id":"42"}' \
  grpc.example.test:443 \
  inventory.Inventory/GetItem
```

Đảm bảo `grpc.example.test` phân giải tới IP test từ runner. Kiểm tra RPC status, message và metadata. HTTP status 200 không đồng nghĩa RPC thành công; cần kiểm tra `grpc-status` và lỗi gRPC được trả trong trailer. Với backend gRPC plaintext trong mạng riêng, cấu hình upstream có thể dùng `grpc://`; nếu backend dùng TLS, cần cấu hình `grpcs://` cùng xác minh certificate phù hợp.

### 6.6. HTTP/3 và TCP/UDP stream là các bài test riêng

HTTP/3 dùng QUIC trên UDP và chỉ khả dụng khi Nginx binary, TLS library, listener và client đều hỗ trợ. Nếu hệ thống bật HTTP/3, thêm test riêng bằng curl có hỗ trợ HTTP/3 và xác minh version được thương lượng; không giả định `curl --http3-only` có mặt trên mọi runner.

Nginx stream proxy cho TCP/UDP là tầng L4. Nó không có HTTP Host/path/method như ma trận HTTP ở bài này. Với stream, lập ma trận riêng theo listener, địa chỉ nguồn/đích, TCP hay UDP, TLS passthrough/termination và payload. Có thể dùng `nc`, `socat` hoặc client giao thức chuyên dụng để kiểm tra kết nối và dữ liệu.
## 7. Kết hợp bốn chiều thành test matrix

Khi đã lập danh sách host, path, method và protocol, chọn các tổ hợp có khả năng làm thay đổi kết quả định tuyến. Ma trận dưới đây là ví dụ cho một hệ thống có frontend, API, admin, WebSocket và gRPC.

| ID | Host/SNI | Path | Method | Protocol | Expected route/result |
|---|---|---|---|---|---|
| T01 | `app.example.test` | `/` | GET | HTTP/1.1 | Frontend; redirect HTTPS nếu policy yêu cầu |
| T02 | `app.example.test` | `/` | GET | HTTPS/HTTP2 | Frontend; 200 và certificate đúng host |
| T03 | `api.example.test` | `/api/health` | GET | HTTPS/HTTP2 | `api_backend`; 200 và body health |
| T04 | `unknown.example.test` | `/` | GET | HTTP/1.1 | Default server; 404 hoặc policy đã định nghĩa |
| T05 | `api.example.test` | `/api/orders` | POST | HTTPS/HTTP2 | API tạo fixture; status theo contract, body tới đúng backend |
| T06 | `app.example.test` | `/assets/app.css` | GET | HTTPS/HTTP1.1 | Static location; MIME type CSS và cache header |
| T07 | `app.example.test` | `/assets/app.css` | POST | HTTPS/HTTP1.1 | Method bị từ chối theo policy |
| T08 | `api.example.test` | `/api` và `/api/` | GET | HTTPS/HTTP1.1 | Boundary slash/redirect đúng thiết kế |
| T09 | `admin.example.test` | `/admin/` | GET | HTTPS/HTTP1.1 | Chỉ IP/user được phép nhận nội dung |
| T10 | `app.example.test` | `/ws/chat` | GET + Upgrade | HTTPS/HTTP1.1 | WebSocket handshake 101, gửi/nhận frame |
| T11 | `grpc.example.test` | `/inventory.Inventory/GetItem` | POST | HTTPS/HTTP2 | gRPC method chạy và `grpc-status` đúng |
| T12 | SNI app, Host API | `/` | GET | HTTPS/HTTP1.1 | Kết quả theo policy SNI/Host mismatch |
| T13 | `api.example.test` | `/api/../admin` | GET | HTTPS/HTTP1.1 | URI chuẩn hóa không vượt qua ACL |
| T14 | `api.example.test` | `/api/health` | DELETE | HTTPS/HTTP1.1 | Method không được phép bị từ chối theo contract |

Các status trong bảng là expected theo ví dụ và phải được thay bằng contract thật của hệ thống. Ví dụ, T01 có thể trả 200 nếu HTTP được phục vụ trực tiếp; T07 có thể là 403 hoặc 405 tùy policy; T09 cần định nghĩa rõ danh tính/IP được phép. Không coi các giá trị minh họa là mặc định của Nginx.

### 7.1. Ưu tiên boundary và tương tác

Một ma trận hiệu quả nên có tối thiểu:

- Mỗi hostname được kiểm tra ở listener và scheme mà nó phục vụ.
- Mỗi prefix quan trọng có path ngay tại biên, path con và path không khớp.
- Mỗi method được kiểm tra trên ít nhất một route cho phép và một route từ chối.
- Mỗi protocol được kiểm tra với route tương thích.
- SNI/Host mismatch và hostname lạ được kiểm tra ở default server.
- Một số tổ hợp cross-dimension được chọn để tìm lỗi tương tác, ví dụ POST qua HTTP/2 tới API và OPTIONS qua HTTPS với Origin.

Nếu số lượng test lớn, dùng pairwise testing để mỗi cặp giá trị giữa các chiều xuất hiện ít nhất một lần. Tuy nhiên, các tổ hợp rủi ro cao vẫn cần test riêng, đặc biệt TLS/SNI, admin ACL, method ghi dữ liệu, WebSocket và gRPC.

### 7.2. Phân loại expected theo lớp

Expected result nên tách thành các lớp để test không chỉ kiểm tra status:

| Lớp | Điều cần xác nhận |
|---|---|
| Virtual host | `$server_name`/hostname phục vụ đúng server block |
| Location | URI vào đúng handler, static root, proxy hoặc rewrite |
| Method | Method được giữ nguyên hoặc bị từ chối đúng policy |
| Protocol | HTTP version, TLS, ALPN hoặc upgrade đúng |
| Upstream | Đúng peer/service nhận request; status và timing phù hợp |
| Response | Status, headers, body và redirect đúng contract |
| Security | Auth, ACL, CORS, certificate và không rò dữ liệu |
| Observability | Request ID, access log, error log và metric đủ để điều tra |

## 8. Ghi log để xác định test đã đi đúng route

Khi một test thất bại, status code đơn lẻ không cho biết Nginx đã chọn virtual host/location/upstream nào. Trong môi trường test, có thể dùng access log chi tiết:

```nginx
http {
    log_format route_test
        '$time_iso8601 request_id=$request_id '
        'host=$host server=$server_name '
        'scheme=$scheme protocol=$server_protocol '
        'method=$request_method uri="$request_uri" '
        'normalized_uri="$uri" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/route-test.log route_test;
}
```

Các trường có ý nghĩa:

- `$host`: hostname từ request hoặc giá trị host được Nginx suy ra.
- `$server_name`: tên server block đã xử lý request.
- `$scheme` và `$server_protocol`: scheme và protocol phía client.
- `$request_uri`: request target gốc, gồm query string.
- `$uri`: URI hiện tại đã chuẩn hóa; có thể thay đổi qua internal redirect/rewrite.
- `$request_method`: method nhận từ client.
- `$upstream_addr`, `$upstream_status`, `$upstream_response_time`: peer và kết quả giao tiếp backend.

Có thể ghi `$ssl_server_name` khi cần đối chiếu SNI, nếu phiên bản/module hỗ trợ biến đó. Log SNI cùng Host giúp nhận biết request có hostname TLS và HTTP khác nhau.

Trong production, không bật log chi tiết chỉ để kiểm thử nếu chưa đánh giá dung lượng và quyền truy cập. Không ghi Authorization, cookie, token hoặc request body nhạy cảm. Log route test có thể tiết lộ tên backend và topology nội bộ; chỉ bật trong môi trường kiểm thử hoặc giới hạn quyền đọc.

### 8.1. Dùng response marker trong môi trường test

Một cách khác là thêm header chỉ trong cấu hình test để nhận biết server block hoặc route đã xử lý request:

```nginx
server {
    server_name api.example.test;

    add_header X-Test-Vhost api always;

    location /api/ {
        add_header X-Test-Route api-proxy always;
        proxy_pass http://api_backend;
    }
}
```

Test có thể xác minh `X-Test-Vhost` và `X-Test-Route`. Cần lưu ý `add_header` có quy tắc kế thừa theo context; khi một location khai báo `add_header` riêng, các header ở cấp cha có thể không còn được kế thừa theo cách mong đợi. Kiểm tra response thực tế và bỏ các header debug trước khi phát hành production.

### 8.2. Đối chiếu access log với backend fixture

Backend test có thể ghi method, path, Host và request ID mà nó nhận. Khi test POST tới API, xác minh:

- Nginx chọn đúng upstream.
- Backend nhận đúng method và path sau proxy_pass/rewrite.
- Query string được giữ hoặc biến đổi đúng theo thiết kế.
- Header request ID được chuyển tiếp.
- Body có đúng content type và kích thước dự kiến.
- Client nhận status/body theo API contract.

Không cần ghi toàn bộ request body vào log để kiểm tra. Có thể dùng fixture trả lại method/path/request ID hoặc ghi checksum/độ dài body.
## 9. Tự động hóa test matrix trong CI

Ma trận nên được lưu dưới dạng bảng hoặc manifest version-controlled. Mỗi test case có ID ổn định để kết quả CI có thể đối chiếu với pull request và release.

### 9.1. Manifest test case

Ví dụ manifest YAML rút gọn:

```yaml
tests:
  - id: app-home-http-redirect
    host: app.example.test
    path: /
    method: GET
    scheme: http
    version: "1.1"
    expected_status: 301
    expected_location: "https://app.example.test/"

  - id: api-health-h2
    host: api.example.test
    path: /api/health
    method: GET
    scheme: https
    version: "2"
    expected_status: 200
    expected_body: "ok"

  - id: static-post-denied
    host: app.example.test
    path: /assets/app.css
    method: POST
    scheme: https
    version: "1.1"
    expected_status: 403
```

Manifest là ví dụ về cách mô tả test; runner phải biết cách ánh xạ từng trường thành request và assertion. Giữ expected status theo contract thực tế. Nếu default server đóng kết nối bằng Nginx `return 444`, test runner cần kiểm tra lỗi kết nối/không có HTTP response thay vì mong đợi status 444.

### 9.2. Hàm kiểm tra status bằng curl

Ví dụ shell script đơn giản:

```bash
#!/usr/bin/env bash
set -euo pipefail

body="$(mktemp)"
trap 'rm -f "$body"' EXIT

assert_status() {
    expected="$1"
    shift

    actual="$(curl -sS -o "$body" -w '%{http_code}' "$@")"

    if [ "$actual" != "$expected" ]; then
        printf 'expected=%s actual=%s\n' "$expected" "$actual" >&2
        cat "$body" >&2
        return 1
    fi
}

assert_status 200 \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://api.example.test/api/health

grep -q 'ok' "$body"

assert_status 404 \
  -H 'Host: unknown.example.test' \
  http://127.0.0.1/
```

Không dùng `curl --fail` trong hàm này nếu test cần xác minh status 4xx/5xx; `--fail` có thể làm curl trả exit code khác 0 trước khi script so sánh status. Nếu test mong đợi kết nối bị đóng như Nginx 444, viết assertion riêng cho lỗi transport.

### 9.3. Test method và response body

Để test method, thêm method và body vào request:

```bash
assert_status 201 \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  --request POST \
  -H 'Content-Type: application/json' \
  --data '{"sku":"fixture-1","quantity":1}' \
  https://api.example.test/api/orders

grep -q '"id"' "$body"
```

Đảm bảo backend fixture trả dữ liệu ổn định. Nếu API tạo ID ngẫu nhiên, kiểm tra cấu trúc hoặc field bắt buộc thay vì so sánh toàn bộ body với chuỗi cố định. Dọn dữ liệu test sau mỗi run hoặc dùng namespace riêng cho từng pipeline.

### 9.4. Tách config test và integration test

Một pipeline có thể tổ chức:

1. Render cấu hình.
2. Chạy `nginx -t` bằng image Nginx tương ứng production.
3. Khởi động Nginx và backend fixture trong network riêng.
4. Chạy test matrix cho Host/path/method/protocol.
5. Thu thập access/error log khi test thất bại.
6. Dọn container, network và dữ liệu fixture.
7. Chỉ tạo artifact release nếu các gate bắt buộc đều thành công.

Nếu test chạy song song, mỗi job cần port/network/container riêng để tránh đụng listener hoặc chia sẻ trạng thái backend. Dùng cùng một artifact cấu hình đã được kiểm tra cho các bước tiếp theo; không render lại với giá trị khác mà bỏ qua test.

## 10. Chẩn đoán khi test thất bại

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Host app trả nội dung của API | Server name/default server hoặc Host header không đúng | Ghi `$host`, `$server_name`; kiểm tra listener và `server_name` |
| HTTPS trả certificate sai | SNI không khớp, thiếu SAN hoặc server block TLS mặc định được chọn | `openssl s_client -servername`; kiểm tra certificate và `listen` |
| HTTP đúng nhưng HTTPS sai | TLS listener/certificate/ALPN hoặc server block 443 khác cấu hình 80 | Test riêng scheme, SNI và HTTP version |
| `/api` khác `/api/` | Prefix, slash redirect hoặc `proxy_pass` URI khác nhau | Kiểm tra `location`, rewrite và path backend nhận |
| `/assets/x.js` đi vào API | Regex/prefix location precedence | Kiểm tra prefix dài nhất, `^~` và thứ tự regex |
| GET thành công nhưng POST bị 403 | `limit_except`, ACL hoặc auth policy | Kiểm tra method policy và access log |
| OPTIONS không có CORS header | Preflight bị proxy tới backend hoặc response edge chưa thêm header | Kiểm tra Origin, Access-Control-Request-* và response |
| HTTP/2 test vẫn báo version 1.1 | Client không hỗ trợ h2 hoặc ALPN không thương lượng h2 | `curl -V`, output `http_version`, `openssl s_client -alpn` |
| WebSocket trả 400/426 hoặc đóng ngay | Thiếu Upgrade/Connection header, sai HTTP version hoặc backend không hỗ trợ | Dùng websocat, kiểm tra header và error log |
| gRPC trả HTTP 200 nhưng RPC lỗi | `grpc-status` khác 0 hoặc trailer báo lỗi | Dùng grpcurl và đọc status/message/metadata |
| Backend nhận path sai | `proxy_pass` có URI, rewrite hoặc slash boundary | Ghi request target ở backend fixture |
| CI chạy được nhưng production sai | Test image, DNS, module, secret hoặc artifact khác production | So sánh image digest, `nginx -V`, file render và test trên máy đích |

### 10.1. Quy trình điều tra

1. Xác nhận request thực gửi: Host, SNI, path, query, method và protocol.
2. Xem status, redirect, response headers và body.
3. Kiểm tra access log với `$server_name`, `$request_uri`, `$uri` và `$server_protocol`.
4. Kiểm tra `$upstream_addr`, `$upstream_status` và `$upstream_response_time` nếu request có proxy.
5. Xem error log để xác định lỗi TLS, DNS, connect, timeout hoặc upstream response.
6. Chạy `nginx -T` trong môi trường được bảo vệ để xác nhận cấu hình đã nạp.
7. Lặp lại test với một chiều thay đổi mỗi lần để khoanh vùng nguyên nhân.

Một test fail không tự động có nghĩa Nginx là nguyên nhân. DNS, certificate, client capabilities, backend fixture và test data cũng có thể làm kết quả sai.
## 11. Bài tập tự kiểm tra

1. **Host:** Vì sao request HTTP tới IP với Host header chưa đủ để kiểm tra virtual host HTTPS?  
   **Đáp án:** TLS handshake xảy ra trước HTTP request. Phải gửi đúng SNI bằng hostname trong URL hoặc tùy chọn client tương ứng.

2. **SNI và Host:** SNI là `app.example.test` nhưng Host header là `api.example.test`. Cần kiểm tra những gì?  
   **Đáp án:** Certificate được chọn khi handshake, server block xử lý HTTP request sau đó và policy cho trường hợp hai hostname không khớp.

3. **Location:** Khi `location /api/` và `location ~* \.js$` cùng có thể khớp một URI, điều gì quyết định kết quả?  
   **Đáp án:** Nginx chọn prefix dài nhất rồi xét regex theo thứ tự nếu prefix không có `^~`; exact match có ưu tiên cao hơn.

4. **Query string:** `/search?q=one` và `/search?q=two` có chọn hai location khác nhau không?  
   **Đáp án:** Không. Query string không tham gia khớp location, nhưng có thể được chuyển tới backend và làm thay đổi kết quả ứng dụng.

5. **Method:** `limit_except GET { deny all; }` thường trả status nào cho POST?  
   **Đáp án:** Thường là 403 theo access policy. Nếu API contract cần 405 và header `Allow`, phải cấu hình/kiểm tra hành vi đó riêng.

6. **HEAD:** Vì sao cần test HEAD thay vì chỉ test GET?  
   **Đáp án:** HEAD phải trả status/header phù hợp nhưng không gửi response body; proxy và ứng dụng có thể xử lý sai nếu chỉ kiểm tra GET.

7. **HTTP/2:** Làm sao biết curl thực sự dùng HTTP/2?  
   **Đáp án:** Kiểm tra `curl -V` có hỗ trợ HTTP/2 và đọc `%{http_version}` sau request; không chỉ dựa vào việc lệnh `--http2` không báo lỗi.

8. **WebSocket:** HTTP status 101 đã đủ chứng minh WebSocket hoạt động chưa?  
   **Đáp án:** Chưa. Cần gửi và nhận frame sau handshake, kiểm tra timeout, auth và đóng kết nối.

9. **gRPC:** HTTP status 200 nhưng RPC trả lỗi có thể xảy ra không?  
   **Đáp án:** Có. Phải đọc `grpc-status`, message và trailer, không chỉ xem HTTP status.

10. **Ma trận:** Vì sao không tạo mọi tổ hợp Host × Path × Method × Protocol?  
    **Đáp án:** Tích Descartes có thể quá lớn. Chọn boundary, tổ hợp rủi ro cao và pairwise testing để kiểm tra tương tác hiệu quả.

## 12. Checklist và tài liệu tham khảo

Trước khi chấp nhận thay đổi cấu hình Nginx, hãy kiểm tra:

- [ ] Có danh sách hostname, listener, TLS/SNI và server block.
- [ ] Có test hostname lạ, default server và SNI/Host mismatch.
- [ ] Mỗi virtual host có path đại diện cho root, static, API, admin và route đặc biệt.
- [ ] Đã kiểm tra exact, prefix, `^~`, regex và thứ tự location.
- [ ] Đã kiểm tra path boundary, trailing slash, query string và URI mã hóa.
- [ ] Đã xác minh URI backend nhận sau `proxy_pass` và rewrite.
- [ ] Mỗi route có danh sách method cho phép và method bị từ chối.
- [ ] Có test GET/HEAD và method ghi dữ liệu trên fixture an toàn.
- [ ] Có test OPTIONS/CORS nếu frontend gọi API từ origin khác.
- [ ] Có test HTTP redirect, HTTPS certificate, hostname verification và ALPN.
- [ ] Đã xác nhận HTTP version thực tế từ client, không suy ra từ cấu hình.
- [ ] WebSocket được kiểm tra cả handshake và frame hai chiều.
- [ ] gRPC được kiểm tra bằng RPC status/trailer, không chỉ HTTP status.
- [ ] HTTP/3 hoặc TCP/UDP stream có ma trận riêng nếu hệ thống sử dụng.
- [ ] Expected result ghi rõ virtual host, location, upstream, status, headers và body.
- [ ] Access/error log đủ thông tin để xác định route và backend.
- [ ] Test fixture, test account và dữ liệu được cô lập, dọn sau test.
- [ ] CI chạy test trên artifact và phiên bản Nginx tương ứng môi trường triển khai.
- [ ] Negative test không bị bỏ qua do `curl --fail` làm dừng script trước assertion.
- [ ] Đã chạy regression test cho các hostname/route hiện hữu.

Tài liệu tham khảo:

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): chọn server và xử lý request.
- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html): virtual host và server name.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `location`, URI, `limit_except` và các directive core.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, method, header và proxy behavior.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS certificate và HTTPS listener.
- [Nginx — HTTP/2](https://nginx.org/en/docs/http/ngx_http_v2_module.html): hỗ trợ HTTP/2.
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade và proxy WebSocket.
- [Websocat — WebSocket client documentation](https://github.com/vi/websocat/blob/master/doc.md): cách dùng client và các tùy chọn TLS.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): cấu hình reverse proxy gRPC.
- [curl — Command line options](https://curl.se/docs/manpage.html): HTTP method, resolve, HTTP version và output format.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): kiểm tra TLS, SNI và ALPN.

**Ghi nhớ:** Test Nginx theo tổ hợp Host/SNI, path, method và protocol. Xác nhận cả route nội bộ lẫn response client: virtual host, location, upstream, status, header, body và log. Ưu tiên boundary, SNI/Host mismatch, method policy, HTTP version, WebSocket/gRPC và các route có rủi ro; dùng fixture an toàn và tự động hóa ma trận trong CI.
