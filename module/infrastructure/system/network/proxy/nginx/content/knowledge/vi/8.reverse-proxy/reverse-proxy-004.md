# Thay tiền tố /api và bảo toàn đường dẫn khi chuyển tới upstream

Khi Nginx đứng trước một ứng dụng, đường dẫn mà **trình duyệt gọi** không nhất thiết là đường dẫn mà **backend nhận**. Ví dụ, client gửi **GET /api/orders/42**, trong khi backend có thể được thiết kế để xử lý **/api/orders/42** hoặc chỉ **/orders/42**. Cả hai kiến trúc đều hợp lệ; điều quan trọng là cấu hình reverse proxy phải chuyển đúng URI mà backend mong đợi.

Với Nginx, một dấu **/** ở cuối **proxy_pass** có thể quyết định việc giữ nguyên hay bỏ tiền tố **/api/**. Đây là nguyên nhân phổ biến của lỗi API 404, gửi nhầm yêu cầu đến dịch vụ khác, mất query string hoặc kiểm soát truy cập không còn áp dụng như dự kiến. Bài học thuộc chương **Reverse proxy** của module **NETWORK_PROXY_NGINX**, tập trung vào **cách bảo toàn hoặc thay tiền tố đường dẫn khi proxy đến upstream**. Kiến thức này cũng là nền tảng để triển khai virtual host, location, cân bằng tải, HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

## 1. Hai URI cần phân biệt

Giả sử ứng dụng bán hàng có một điểm vào công khai:

~~~text
Client:   https://shop.example.test/api/orders/42?view=full
Nginx:    listen 443 ssl; location /api/ { ... }
Upstream: http://10.0.1.11:8080
~~~

Có hai cách tổ chức router của backend:

| Thiết kế | URI mà client gửi đến Nginx | URI backend muốn nhận |
| --- | --- | --- |
| **Giữ tiền tố công khai** | /api/orders/42?view=full | /api/orders/42?view=full |
| **Bỏ tiền tố tại proxy** | /api/orders/42?view=full | /orders/42?view=full |

Trong cách thứ nhất, backend đăng ký route có prefix **/api**. Trong cách thứ hai, Nginx dùng **/api/** để phân luồng giữa nhiều dịch vụ, còn backend chỉ biết route **/orders/42**. Không có một cách nào mặc định đúng cho mọi dự án: phải thống nhất **hợp đồng đường dẫn** giữa bên cung cấp API và cấu hình proxy.

~~~mermaid
flowchart LR
    C["Client<br/>GET /api/orders/42"] --> N{"Nginx<br/>location /api/"}
    N -->|"proxy_pass không có URI"| K["Backend nhận<br/>/api/orders/42"]
    N -->|"proxy_pass kết thúc bằng /"| B["Backend nhận<br/>/orders/42"]
    K --> R1["Router có prefix /api"]
    B --> R2["Router không có prefix /api"]
~~~

**proxy_pass không phải HTTP redirect.** Khi proxy_pass chuyển request đến backend, URL hiển thị trong trình duyệt không đổi chỉ vì Nginx thay URI ở phía sau. Client thường chỉ nhìn thấy response được Nginx chuyển về. HTTP redirect thật dùng status 301/302/307/308 cùng Location, yêu cầu client tạo request khác.

## 2. Nguyên tắc cốt lõi của proxy_pass

Xét một **prefix location** thông thường, không có rewrite làm thay đổi URI:

~~~nginx
upstream api_backend {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://api_backend;
    }
}
~~~

Ở đây, **http://api_backend** chỉ định scheme và tên upstream, **không có phần URI** ở sau hostname. Nginx gửi tới backend URI gốc mà client yêu cầu, trong điều kiện request chưa được thay URI nội bộ:

~~~text
Client:  /api/orders/42?view=full
Backend: /api/orders/42?view=full
~~~

Nếu thay **chỉ một dòng**:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Thì dấu **/** cuối **http://api_backend/** chính là **phần URI** của proxy_pass. Với prefix location **/api/**, Nginx thay phần prefix khớp trên URI đã chuẩn hóa bằng URI **/** của proxy_pass:

~~~text
Client:  /api/orders/42?view=full
Backend: /orders/42?view=full
~~~

Đây là hai cấu hình **thay thế nhau**, không khai báo đồng thời hai location /api/ trong một server block. Khi bạn thấy lỗi API ngay sau khi thêm hoặc xóa dấu slash cuối proxy_pass, hãy so sánh đường dẫn thực tế ở backend trước khi kết luận backend hỏng.

### 2.1. Phân biệt “không có URI” với “URI bằng /”

| Cấu hình | Phần upstream được khai báo | Có phần URI trong proxy_pass? | Kết quả với /api/orders |
| --- | --- | --- | --- |
| proxy_pass http://api_backend; | scheme + upstream | **Không** | /api/orders |
| proxy_pass http://api_backend/; | scheme + upstream + **/** | **Có** | /orders |
| proxy_pass http://api_backend/api/; | scheme + upstream + **/api/** | **Có** | /api/orders |
| proxy_pass http://api_backend/v2/; | scheme + upstream + **/v2/** | **Có** | /v2/orders |

Ba hàng có phần URI dùng quy tắc **thay tiền tố /api/** bằng phần URI mới. Chẳng hạn, **/v2/** thay **/api/** khiến client gọi **/api/orders** nhưng backend nhận **/v2/orders**.

Quy tắc này áp dụng với **prefix location bình thường** khi Nginx xác định được phần URI cần thay. Nó có ngoại lệ quan trọng ở **regex location, named location, rewrite ... break và proxy_pass dùng biến**, được trình bày sau.

### 2.2. Công thức suy luận khi có phần URI

Với prefix location **/api/** và proxy_pass có URI **/v2/**:

~~~text
URI chuẩn hóa trước proxy:
    /api/orders/42

Prefix location đã khớp:
    /api/

Phần còn lại:
    orders/42

URI của proxy_pass:
    /v2/

URI gửi tới backend:
    /v2/orders/42
~~~

Không phải Nginx tùy tiện “cắt bốn ký tự /api” rồi ghép chuỗi. Nó thực hiện thay thế **phần URI khớp location** bằng **phần URI được chỉ định ở proxy_pass**. Vì thế dấu slash ở cả location lẫn proxy_pass rất quan trọng.

## 3. Bảng đối chiếu đường dẫn và query string

Giả sử cả bốn cấu hình bên dưới được dùng **lần lượt**, không đặt trùng trong cùng server block:

~~~nginx
# A — Giữ URI client, không có phần URI trong proxy_pass.
location /api/ {
    proxy_pass http://api_backend;
}

# B — Bỏ tiền tố /api/ bằng URI /.
location /api/ {
    proxy_pass http://api_backend/;
}

# C — Giữ prefix theo phép thay thế /api/ thành /api/.
location /api/ {
    proxy_pass http://api_backend/api/;
}

# D — Đổi prefix /api/ thành /service/v1/.
location /api/ {
    proxy_pass http://api_backend/service/v1/;
}
~~~

| Request tới Nginx | A: không có URI | B: URI / | C: URI /api/ | D: URI /service/v1/ |
| --- | --- | --- | --- | --- |
| /api/orders | /api/orders | /orders | /api/orders | /service/v1/orders |
| /api/orders/42 | /api/orders/42 | /orders/42 | /api/orders/42 | /service/v1/orders/42 |
| /api/ | /api/ | / | /api/ | /service/v1/ |
| /api/orders?limit=10 | /api/orders?limit=10 | /orders?limit=10 | /api/orders?limit=10 | /service/v1/orders?limit=10 |
| /api/v1/items/7?lang=vi&page=2 | /api/v1/items/7?lang=vi&page=2 | /v1/items/7?lang=vi&page=2 | /api/v1/items/7?lang=vi&page=2 | /service/v1/v1/items/7?lang=vi&page=2 |

Bảng giả định URI thông thường, không có rewrite, mã hóa ký tự bất thường hoặc dấu slash cần chuẩn hóa. Trong những trường hợp đó, cách gửi URI khi proxy_pass có phần URI có thể khác với việc giữ raw URI của client.

**Query string** không phải là phần được so khớp bởi location. Với proxy_pass thông thường như các ví dụ trên, Nginx chuyển các tham số **?limit=10** hoặc **?lang=vi&page=2** sang upstream theo hành vi mặc định. Nếu bạn chủ động tạo URI chứa query hoặc rewrite thay đổi args, cần xét quy tắc bổ sung; không áp dụng bảng trên một cách máy móc.

## 4. Phân biệt /api và /api/ ở ranh giới prefix

Một trong những lỗi khó nhận ra là client gọi **/api** (không có slash sau tên prefix), còn location được khai báo **/api/**:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Về so khớp chuỗi, **/api/** không phải prefix của **/api**. Tuy nhiên Nginx có quy tắc đặc biệt: khi một prefix location kết thúc bằng **/** và xử lý bằng **proxy_pass** (cũng như một số chỉ thị upstream tương tự), request đến chính đường dẫn **thiếu dấu slash cuối** thường nhận **301** chuyển sang đường dẫn có slash. Vì vậy:

~~~text
GET /api       -> có thể trả 301 Location: /api/
GET /api/      -> backend nhận / nếu dùng proxy_pass http://api_backend/
GET /api/users -> backend nhận /users
~~~

Để chủ động quyết định hợp đồng URL, thêm **exact location**:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Trong ví dụ này, exact location buộc việc chuẩn hóa **/api → /api/** bằng **308**, giúp client tự đi theo redirect mà không đổi method. Điều này có thể hữu ích với API nhận POST; tuy nhiên client phải hỗ trợ đi theo 308 và phát lại body nếu cần. Cũng có thể quyết định xử lý /api trực tiếp hoặc trả 404 rõ ràng, tùy thiết kế.

**Không nên dùng location /api để thay thế location /api/** mà không kiểm tra giới hạn prefix. Khối **location /api** cũng khớp các đường dẫn như **/apiv2**, **/apiary** nếu chúng bắt đầu bằng chuỗi **/api**, có thể gửi nhầm request tới API.

### 4.1. Prefix location có thể bị regex vượt qua

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}

location ~* \.(js|css|json)$ {
    root /srv/www;
}
~~~

Request **/api/orders.json** có thể khớp regex tệp tĩnh thay vì prefix **/api/**, khiến Nginx tìm file trong **/srv/www** và trả 404. Nếu yêu cầu là mọi request **/api/** đều được proxy, cân nhắc dùng:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}
~~~

**^~** có tác dụng khi đây là **prefix khớp dài nhất** ở bước so khớp; nếu có prefix dài hơn với cấu hình khác, cần xem lại toàn bộ thuật toán location. Việc chọn sai location là một nguyên nhân 404 độc lập với cách thay prefix của proxy_pass.

## 5. Lab: hai cổng proxy và một backend echo

Để tự quan sát đường dẫn backend thực sự nhận, có thể dùng **chính Nginx làm backend giả lập**: một server trả về phương thức và URI đã nhận, hai server khác cùng proxy tới đó với cấu hình proxy_pass khác nhau.

Lab này chỉ cần Nginx đang chạy trong **môi trường thực hành**, có quyền mở các cổng localhost **18080**, **18081** và **18082**. Các server block và upstream sau đây đặt **trực tiếp trong ngữ cảnh http** (chẳng hạn một file cấu hình được include bên trong http). Không tạo thêm http { ... } lồng bên trong một file đã được include ở http.

~~~nginx
# Nhóm upstream của lab, trỏ vào server echo.
upstream lab_echo {
    server 127.0.0.1:18081;
}

# Backend mô phỏng: cho biết nó nhận gì từ Nginx.
server {
    listen 127.0.0.1:18081;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "method=$request_method\nrequest_uri=$request_uri\nuri=$uri\nargs=$args\n";
    }
}

# Proxy A: không có phần URI trong proxy_pass => giữ URI gốc.
server {
    listen 127.0.0.1:18080;
    server_name _;

    location /api/ {
        proxy_pass http://lab_echo;
    }
}

# Proxy B: có phần URI / => thay tiền tố /api/ bằng /.
server {
    listen 127.0.0.1:18082;
    server_name _;

    location /api/ {
        proxy_pass http://lab_echo/;
    }
}
~~~

Sau khi đặt cấu hình trong file đã được Nginx include, kiểm tra và reload đúng instance:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Nếu Nginx được systemd quản lý và unit hỗ trợ reload, có thể sử dụng **sudo systemctl reload nginx** thay cho lệnh gửi tín hiệu trực tiếp. **nginx -t** chỉ kiểm tra cú pháp và những tài nguyên Nginx kiểm tra được; nó chưa chứng minh cổng lab không bị chặn hoặc backend có thể nhận request.

### 5.1. Cùng URL path, thay cổng để so sánh

~~~bash
# Không có URI trong proxy_pass: giữ tiền tố.
curl -i 'http://127.0.0.1:18080/api/orders/42?view=full'

# URI / trong proxy_pass: bỏ tiền tố.
curl -i 'http://127.0.0.1:18082/api/orders/42?view=full'
~~~

Kết quả mong đợi trong body do server echo trả:

~~~text
# Port 18080:
method=GET
request_uri=/api/orders/42?view=full
uri=/api/orders/42
args=view=full

# Port 18082:
method=GET
request_uri=/orders/42?view=full
uri=/orders/42
args=view=full
~~~

**Điểm quan sát:** client gọi **/api/orders/42** trên cả hai cổng, nhưng server echo nhận hai URI khác nhau. Tại proxy B, việc thay prefix diễn ra bên trong Nginx; không có HTTP 3xx chỉ vì proxy_pass có dấu slash.

### 5.2. Thử POST có body

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -d '{"id":42}' \
  'http://127.0.0.1:18080/api/orders?source=app'

curl -i -X POST \
  -H 'Content-Type: application/json' \
  -d '{"id":42}' \
  'http://127.0.0.1:18082/api/orders?source=app'
~~~

Server echo sẽ cho biết cả hai request vẫn dùng **POST**; chỉ phần path chuyển từ **/api/orders** thành **/orders** ở proxy B. Mô hình lab không đọc và in nội dung body, nhưng với proxy_pass thông thường, request body được Nginx chuyển đến upstream nếu không có cấu hình khác thay đổi hoặc chặn. Lỗi 404 xảy ra khi đường dẫn bị thay sai không có nghĩa POST tự biến thành GET.

### 5.3. Thử /api thiếu slash

~~~bash
curl -i http://127.0.0.1:18080/api
curl -i http://127.0.0.1:18082/api
~~~

Quan sát status và **Location** của response, sau đó gọi **/api/**. Các prefix location có dấu slash cuối và proxy_pass thường khiến Nginx trả chuyển hướng **301** từ **/api** sang **/api/**, như đã giải thích ở phần 4. Nếu muốn tránh redirect ngoài ý muốn, phải khai báo exact location và quyết định chính sách rõ ràng.

### 5.4. Thử mã hóa URI và chuẩn hóa

Trong một thử nghiệm bổ sung, bạn có thể so sánh URI như **/api/a%2Fb**, **/api//orders** hoặc **/api/./orders**. Với Nginx, trường hợp proxy_pass **không có phần URI và không rewrite** thường chuyển URI gốc đến upstream, còn trường hợp **có phần URI** sẽ dựa trên URI đã được Nginx chuẩn hóa trước khi thay prefix. Kết quả vì thế có thể khác không chỉ ở /api/ mà còn ở cách biểu diễn ký tự mã hóa.

~~~bash
curl -i --path-as-is 'http://127.0.0.1:18080/api//orders'
curl -i --path-as-is 'http://127.0.0.1:18082/api//orders'
~~~

**--path-as-is** giúp curl không tự chuẩn hóa một số thành phần đường dẫn trước khi gửi; nó không vô hiệu hóa xử lý URI phía Nginx. Kết quả phụ thuộc cấu hình **merge_slashes** và những quy tắc chuẩn hóa URI đang áp dụng. Đừng thiết kế hợp đồng API dựa vào cách viết URL bất thường mà chưa kiểm chứng ở cả proxy lẫn backend.

## 6. Nginx xử lý URI gốc, URI chuẩn hóa và query như thế nào?

Hai biến rất quan trọng khi debug:

| Biến | Ý nghĩa |
| --- | --- |
| **$request_uri** | URI nguyên gốc client gửi tới Nginx, gồm query string; thường không thay đổi khi rewrite nội bộ |
| **$uri** | URI **hiện tại đã chuẩn hóa** của Nginx; có thể đổi khi rewrite, index hoặc internal redirect |
| **$args** | Query string hiện tại, có thể bị sửa bởi rewrite hoặc cấu hình khác |
| **$is_args** | Là dấu **?** khi $args không rỗng, còn không thì rỗng |

Ví dụ client yêu cầu:

~~~text
/api/products/42?lang=vi&detail=full
~~~

Trong trường hợp thông thường:

~~~text
$request_uri = /api/products/42?lang=vi&detail=full
$uri         = /api/products/42
$args        = lang=vi&detail=full
$is_args     = ?
~~~

**Location matching** xét URI đã chuẩn hóa, không xét query string. Với prefix location và proxy_pass có phần URI, phép thay thế tiền tố cũng được thực hiện trên **URI chuẩn hóa** rồi chuyển các args tương ứng. Với proxy_pass không có phần URI, Nginx thường chuyển URI theo nguyên dạng client gửi, **nếu request chưa bị thay URI trong khi xử lý**.

### 6.1. “Giữ đường dẫn” có nhiều mức độ

Trong thực tế, người vận hành có thể nói “giữ nguyên đường dẫn” theo ba nghĩa khác nhau:

1. **Giữ cấu trúc route:** backend vẫn nhận **/api/orders** thay vì **/orders**.
2. **Giữ cả query string:** backend vẫn nhận **?lang=vi&detail=full**.
3. **Giữ biểu diễn URI gốc:** cần quan tâm mã hóa như **%2F**, dấu slash lặp lại hoặc thứ tự biểu diễn escape.

**proxy_pass http://api_backend** thường là lựa chọn đúng để giữ **URI gốc** của client trong trường hợp không có rewrite. **proxy_pass http://api_backend/api/** có thể giữ cấu trúc route **/api/** nhưng vẫn thực hiện phép thay prefix dựa trên URI chuẩn hóa, vì vậy không được coi nó luôn **giống byte-for-byte** với cách không chỉ định URI.

Nếu backend và proxy chuẩn hóa khác nhau, cần đồng nhất quy ước encode/decode, kiểm tra đường dẫn đặc biệt và không dùng việc đổi URI để bỏ qua xác thực/phân quyền. Nginx có thể áp dụng các bước như giải mã escape, giải quyết **.**, **..** và gộp slash lặp lại khi **merge_slashes on** (mặc định).

### 6.2. Query string không nằm trong phần location

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Hai request:

~~~text
/api/search?q=nginx&page=1
/api/search?q=proxy&page=2
~~~

đều khớp **location /api/** và backend lần lượt nhận:

~~~text
/search?q=nginx&page=1
/search?q=proxy&page=2
~~~

Không thêm **$args** vào proxy_pass một cách tùy tiện khi Nginx đã có cơ chế chuyển query mặc định, vì có thể tạo query sai hoặc trùng tham số khi cấu hình thêm các biến. Nếu cần đổi query, hãy làm rõ quy tắc rewrite, phần query trong URI đích và kiểm thử từng trường hợp.

## 7. Rewrite có thể thay đổi quy tắc proxy_pass thông thường

Xét location:

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 break;
    proxy_pass http://api_backend;
}
~~~

Với **/api/orders/42?view=full**, chỉ thị **rewrite ... break** thay URI hiện tại thành **/internal/orders/42**, rồi tiếp tục xử lý trong location hiện tại. Do proxy_pass **không có phần URI**, Nginx chuyển **URI đã thay đổi** đến backend:

~~~text
Client:  /api/orders/42?view=full
Rewrite: /internal/orders/42
Backend: /internal/orders/42?view=full
~~~

Nếu rewrite thay URI bằng **break** và request tiếp tục được xử lý trong cùng proxied location, phần URI khai báo trong proxy_pass (nếu có) **bị bỏ qua** theo quy tắc riêng của Nginx. Do đó, tốt nhất nên dùng **proxy_pass không có phần URI** trong mẫu này và kiểm tra URI được gửi thực tế.

### 7.1. Phân biệt last với break

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 last;
}

location /internal/ {
    proxy_pass http://api_backend;
}
~~~

**last** khởi động lại quá trình tìm location với URI mới **/internal/...**. Request có thể được xử lý trong **location /internal/** thay vì ở location /api/. Nếu có thêm các location regex hoặc chính sách access/limit ở /internal/, chúng cũng có thể tác động đến request. **break** thì dừng vòng rewrite và tiếp tục xử lý trong ngữ cảnh hiện tại, không tự tìm lại location vì chính lệnh rewrite đó.

Đây là lý do không thể chỉ nhìn một dòng proxy_pass để kết luận chắc chắn backend nhận URI nào khi cấu hình có rewrite, try_files, error_page hoặc internal redirect.

### 7.2. Query string khi rewrite

Ví dụ:

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /v2/$1 break;
    proxy_pass http://api_backend;
}
~~~

Request **/api/items?limit=10** thường chuyển thành **/v2/items?limit=10**, vì query string cũ được giữ khi replacement của rewrite không chỉ định query mới. Nếu replacement thêm tham số mới, query cũ có thể được nối vào; nếu chủ động kết thúc replacement bằng **?**, Nginx có thể bỏ query cũ theo cú pháp rewrite. Cần thử kỹ các trường hợp có query trước khi đổi route của API sản xuất.

## 8. Regex location, named location và proxy_pass dùng biến

Không phải mọi location đều có prefix cố định để Nginx biết phần URI nào cần thay.

### 8.1. Regex location

~~~nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://api_backend;
}
~~~

Ở đây, **location** là regex, Nginx không có một đoạn prefix URI cố định để thay theo quy tắc **proxy_pass http://api_backend/** có URI. Vì vậy, trong regex location, thông thường phải dùng **proxy_pass không có phần URI**. Viết **proxy_pass http://api_backend/** với dấu slash cuối trong trường hợp này có thể bị Nginx từ chối vì không xác định được phần URI cần thay thế.

Để giữ hay đổi prefix API trong regex location, hãy xem xét kỹ cách rewrite URI và proxy_pass không có phần URI, hoặc cấu trúc lại thành prefix location rõ ràng nếu có thể.

### 8.2. Named location

~~~nginx
upstream api_backend {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8090;
    root /srv/site;

    location / {
        try_files $uri @backend;
    }

    location @backend {
        proxy_pass http://api_backend;
    }
}
~~~

**@backend** là named location chỉ được gọi từ điều hướng nội bộ, không phải một prefix người dùng chọn trực tiếp bằng URL. Vì không xác định được phần URI thay thế theo cách prefix thông thường, **proxy_pass** trong named location cũng thường dùng dạng **không có phần URI**.

### 8.3. proxy_pass có biến

Ví dụ dùng biến để chọn đích, đặt các chỉ thị trong một **location** hợp lệ:

~~~nginx
# Chỉ minh họa cú pháp; trong môi trường thật cần quản lý DNS/allowlist.
location /dynamic/ {
    set $dynamic_target "http://127.0.0.1:9000";
    proxy_pass $dynamic_target;
}
~~~

Khi dùng biến trong **proxy_pass**, quy tắc URI có những khác biệt: nếu URI được chỉ định trong giá trị proxy_pass dạng biến, URI đó có thể được chuyển **nguyên dạng thay cho URI gốc**, thay vì thay prefix theo cơ chế location thông thường. Đừng suy từ ví dụ đơn giản **proxy_pass http://api_backend/** sang mọi proxy_pass tạo từ biến.

Với đích DNS động, Nginx có thể cần cấu hình resolver và chính sách lựa chọn upstream phù hợp. Không để tham số của client quyết định tùy ý hostname hoặc URL backend, vì có thể dẫn tới truy cập nội bộ không mong muốn (SSRF). Trong module học này, ưu tiên **upstream tĩnh** và prefix location rõ ràng cho các bài đầu tiên.

## 9. Phối hợp với virtual host, upstream và các header

Đường đi của một request tới API thường là:

~~~mermaid
flowchart LR
    C["Client<br/>/api/orders/42"] --> S["Nginx server block<br/>shop.example.test"]
    S --> L["location ^~ /api/"]
    L -->|"proxy_pass http://api_backend/"| U["upstream api_backend"]
    U --> B1["Backend A<br/>/orders/42"]
    U --> B2["Backend B<br/>/orders/42"]
    B1 --> D[("Cơ sở dữ liệu")]
    B2 --> D
~~~

Đây là một cấu hình minh họa đầy đủ hơn, đặt upstream ở ngữ cảnh **http** và các location trong **server**:

~~~nginx
upstream api_backend {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop.crt;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;

    location ^~ /api/ {
        # Backend định tuyến từ /orders, /users ...; bỏ /api/ tại proxy.
        proxy_pass http://api_backend/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

**Các trách nhiệm được tách biệt:**

- **server_name/listen/TLS** quyết định Nginx nhận request ở đâu và bằng giao thức nào.
- **location ^~ /api/** quyết định nhánh API và hạn chế regex tĩnh vượt qua prefix khi đây là prefix dài nhất.
- **proxy_pass http://api_backend/** quyết định **bỏ /api/** khỏi URI được gửi lên backend.
- **upstream api_backend** quyết định nhóm instance nhận request, khác với quy tắc thay URI.
- **proxy_set_header** truyền ngữ cảnh tên miền, IP và scheme; những header này **không làm thay đổi URI** theo cách proxy_pass có phần URI làm.

Nếu backend cần giữ **/api/**, đổi duy nhất thành **proxy_pass http://api_backend;**, đồng thời bảo đảm backend thực sự có route tương ứng. Backend không nên suy đoán route từ Host hoặc X-Forwarded-Proto để che sai lệch cấu hình path.

### 9.1. Phần URI và Host không liên quan trực tiếp

Nếu Nginx không đặt Host khi proxy, Host gửi tới upstream có thể mặc định dựa trên **$proxy_host**. Trong cấu hình trên, **proxy_set_header Host $host** chủ động truyền tên miền client dùng đến Nginx (theo cách Nginx xác định biến đó). Điều này cần thiết khi backend định tuyến hoặc sinh absolute URL theo hostname công khai, nhưng **không quyết định có bỏ /api/** hay không.

X-Forwarded-For và các header do client gửi có thể chứa thông tin không đáng tin cậy. Backend chỉ nên tin dữ liệu về client/proxy khi đã biết và bảo vệ chuỗi proxy trung gian; không xem header là bằng chứng xác thực người dùng.

### 9.2. HTTPS phía trước và HTTPS tới backend

**proxy_pass http://api_backend/** dùng HTTP ở chặng Nginx → backend, dù client truy cập Nginx bằng HTTPS. Nếu chặng sau yêu cầu bảo mật TLS, cần thiết kế và cấu hình **HTTPS tới upstream**, kiểm tra chứng chỉ theo chính sách phù hợp. Việc chọn HTTP hay HTTPS upstream **không tự đổi quy tắc thay tiền tố URI**.

Nếu Nginx nằm sau CDN/load balancer kết thúc TLS, Nginx có thể nhìn thấy scheme **http** trên chặng nội bộ. Khi truyền X-Forwarded-Proto cần xác định rõ lớp proxy đáng tin cậy và scheme bên ngoài để tránh backend sinh redirect sai hoặc tạo vòng lặp HTTPS.

## 10. Cẩn trọng với location, bảo mật và caching

Một lỗi định tuyến có thể vượt xa chuyện “API trả 404”:

| Tình huống | Rủi ro | Cách tránh |
| --- | --- | --- |
| /api/admin/users bị đổi sang /admin/users | Backend router nhận route khác kỳ vọng | Thống nhất API prefix, kiểm thử quyền từng route |
| location /api thường bị regex \.json$ vượt qua | Request vào file tĩnh hoặc nhánh cache không chủ định | Kiểm tra thuật toán location; dùng ^~ khi phù hợp |
| /api thay vì /api/ | Redirect 301 ngoài dự kiến; POST có thể đổi thành GET tùy client | Dùng exact location và chính sách 307/308 hoặc xử lý /api rõ ràng |
| Cache proxy được bật ở /api/ nhưng dữ liệu là riêng tư | Có thể lưu và phát lại dữ liệu người dùng khác nếu cache key/chính sách sai | Cấu hình cache dựa trên loại dữ liệu, quyền và header thích hợp |
| Proxy và backend chuẩn hóa URI khác nhau | Kiểm tra auth hoặc path ở hai tầng có thể không nhất quán | Kiểm thử encoding, slash, dot-segment và route được bảo vệ |
| URI bên ngoài cho phép đi đến nhiều backend tùy ý | Có thể lộ dịch vụ nội bộ hoặc truy cập ngoài chính sách | Hạn chế proxy_pass động, giữ allowlist, bảo vệ backend khỏi truy cập trực tiếp |

**Nginx chịu trách nhiệm định tuyến HTTP; backend chịu trách nhiệm xác thực, phân quyền và kiểm tra dữ liệu nghiệp vụ.** Dù client gửi đúng path, backend vẫn phải bảo đảm user có quyền truy cập bản ghi đó. Đổi prefix tại Nginx không thay thế được kiểm tra tài nguyên ở backend.

Cache tại reverse proxy, giới hạn tốc độ, ghi log hoặc cấu hình WebSocket thường được đặt trong location. Nếu một location khác thắng khi match, các chỉ thị ấy có thể không được áp dụng như dự tính. Trước khi debug proxy_pass, cần xác nhận request có thực sự đi vào location mong muốn.

Với WebSocket, request chuyển tiếp còn cần cấu hình Upgrade/Connection phù hợp. Với gRPC, Nginx có chỉ thị **grpc_pass** và yêu cầu giao thức tương ứng; **không áp dụng máy móc cách thêm slash của proxy_pass HTTP thông thường sang grpc_pass**.

## 11. Chẩn đoán: backend thực sự nhận đường dẫn gì?

Khi xuất hiện 404 hoặc request đến sai backend, hãy điều tra theo luồng sau:

1. **Client gọi URL nào?** Ghi lại phương thức, Host, đường dẫn gốc, query string và scheme.
2. **Đúng server block chưa?** Xác định listen/Host và các proxy/CDN ở phía trước.
3. **Đúng location chưa?** Kiểm tra exact, prefix dài nhất, ^~ và regex có thể vượt qua.
4. **proxy_pass có phần URI không?** So sánh **http://backend** với **http://backend/**.
5. **Có rewrite/try_files/internal redirect không?** Điều đó có thể thay URI hiện tại hoặc chọn location khác.
6. **Backend thực nhận URI nào?** Xem router/access log ở backend hoặc chạy lab echo.
7. **Chỉ sau đó mới xét nghiệp vụ:** route, phân quyền, database, ứng dụng hoặc upstream lỗi.

### 11.1. Log ở Nginx và log ở backend bổ sung cho nhau

Định dạng log Nginx có thể đặt trong ngữ cảnh **http**:

~~~nginx
log_format proxy_path
    '"$request" request_uri="$request_uri" uri="$uri" '
    'host="$host" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_id="$request_id"';

access_log /var/log/nginx/proxy-path.log proxy_path;
~~~

**$request_uri** cho thấy URI gốc client gửi, **$uri** là URI hiện tại ở phía Nginx, **$upstream_addr** cho thấy upstream đã liên hệ, và **$upstream_status** cho biết mã HTTP từ upstream (nếu có). Nginx **không có biến chuẩn $upstream_uri** dùng chung để hiện chính xác URI đã gửi lên backend trong mọi trường hợp. Để biết chắc chuỗi path backend nhận, hãy ghi log ở backend hoặc dùng một echo service như lab.

Có thể thêm request ID:

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
    proxy_set_header X-Request-ID $request_id;
}
~~~

Backend ghi X-Request-ID cùng request path và method để liên kết log. Tránh đưa cookie, Authorization, dữ liệu cá nhân hoặc request body chứa bí mật vào access log.

### 11.2. Dùng curl so sánh URL và method

~~~bash
# Kiểm tra trực tiếp điểm vào proxy, dùng đúng tên miền/địa chỉ môi trường.
curl -i 'https://shop.example.test/api/orders/42?view=full'

# Thử một request POST, kiểm tra backend có nhận POST ở route đích.
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -d '{"orderId":42}' \
  'https://shop.example.test/api/orders'

# Xem Location nếu có redirect /api -> /api/.
curl -i 'https://shop.example.test/api'
~~~

Tên miền **shop.example.test** ở đây mang tính minh họa. Chỉ chạy curl khi môi trường đã cấu hình DNS/certificate tương ứng; không bỏ qua xác minh chứng chỉ TLS để che sai lỗi. Với backend có thể truy cập trong mạng thử nghiệm, hãy so sánh request qua Nginx với request trực tiếp ở cùng đường dẫn mà backend được thiết kế để nhận.

### 11.3. Cách đọc các lỗi phổ biến

| Biểu hiện | Nguyên nhân có thể xảy ra | Thử trước |
| --- | --- | --- |
| **404** chỉ với /api/orders.json | Regex location tĩnh chiếm request | Ghi dấu location, kiểm tra regex và ^~ |
| **404** với mọi /api/... nhưng backend chạy | proxy_pass đã vô tình thêm hoặc bỏ /api/ | Echo URI/backend access log, xem dấu / cuối |
| **301** với /api, nhưng /api/ chạy | Quy tắc thêm slash tự động của prefix proxy | Xem exact location và Location |
| **405** tại backend | Route tồn tại nhưng method không đúng hoặc nhận nhầm route | So sánh method, path và redirect trong chuỗi |
| **502 Bad Gateway** | Nginx không kết nối được upstream hoặc nhận phản hồi upstream lỗi | Error log, cổng/backend, không chỉ sửa URI |
| **504 Gateway Timeout** | Nginx chờ upstream quá thời hạn tương ứng | Timeout, latency backend và truy vấn DB |
| Query bị mất hoặc nhân đôi | Rewrite hoặc proxy_pass có biến/query được ghép sai | Xem $request_uri, $args, URL backend nhận |
| Ảnh/file tĩnh bị chuyển sang backend | Location prefix/regex hoặc try_files sai | So khớp URI, root/alias, proxy_pass |
| Truy cập riêng tư qua URI mã hóa khác hoạt động lạ | Proxy và backend hiểu normalization khác nhau | Kiểm tra path/encoding, auth ở backend |

Một request không tự trở thành GET chỉ vì Nginx chuyển từ **/api/orders** sang **/orders** bằng proxy_pass. Nếu method thay đổi, hãy kiểm tra **redirect 301/302** hoặc hành vi client, rewrite hoặc phần mềm trung gian khác thay vì quy toàn bộ lỗi cho dấu slash của proxy_pass.

## 12. Bài tập thực hành

### Tình huống A — Backend chỉ có route /orders

Client bắt buộc gọi **https://shop.example.test/api/orders**. Backend chỉ cung cấp **GET /orders** và **POST /orders**.

**Yêu cầu:** viết location Nginx chuyển tới upstream **api_backend** sao cho backend nhận **/orders** với cả hai phương thức. Hãy giải thích ý nghĩa dấu slash cuối và dự đoán đường dẫn khi gọi **/api/orders/42?view=full**.

Gợi ý cấu hình:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}
~~~

Backend nhận **/orders** và **/orders/42?view=full**; Nginx không chuyển POST thành GET khi proxy bình thường.

### Tình huống B — Backend đã có prefix /api

API backend có các route **/api/users**, **/api/orders**. Sau khi thêm **proxy_pass http://api_backend/**, mọi request từ trình duyệt tới /api/... trả 404.

**Yêu cầu:** sửa một dòng cấu hình để giữ nguyên URI client trong trường hợp không rewrite. Chỉ ra vì sao dùng **proxy_pass http://api_backend** có ý nghĩa khác với **proxy_pass http://api_backend/**.

### Tình huống C — Client gọi /api mà không có dấu slash cuối

Ứng dụng có endpoint xử lý **POST /api/**. Trình duyệt gửi **POST /api**, Nginx trả **301** và một client theo redirect bằng GET, khiến backend trả **405**.

**Yêu cầu:** viết **location = /api** xử lý rõ URL không có slash. Nếu muốn redirect mà phải giữ method/body, mã 3xx nào phù hợp khi thay đổi URL lâu dài? Client cần có khả năng gì khi theo redirect?

Gợi ý: dùng **308** khi canonical URL là thay thế vĩnh viễn và muốn giữ method. Cũng có thể thiết kế xử lý request /api trực tiếp nếu hợp đồng API yêu cầu tránh redirect.

### Tình huống D — Chỉ route .json bị 404

Nginx có **location /api/** proxy tới ứng dụng và **location ~* \.json$** dùng root để trả file tĩnh. **/api/orders** hoạt động nhưng **/api/orders.json** trả 404.

**Yêu cầu:** giải thích thuật toán location, thử với **^~ /api/** và nêu vì sao thay dấu slash ở proxy_pass chưa chắc sửa được lỗi này.

### Tình huống E — Cấu hình rewrite bỏ prefix

Yêu cầu client gọi **/api/v1/orders**, còn backend nhận **/internal/v2/orders**. Hãy viết location dùng **rewrite ... break** và **proxy_pass không có phần URI**. Dự đoán kết quả khi client gửi **?page=2**, sau đó phân biệt tác dụng của **last** nếu chuyển sang location khác.

### Tình huống F — Lab so sánh encode/normalize

Chạy hai proxy của lab phần 5 với URI **/api//orders**, **/api/a%2Fb** và một query string. Quan sát **request_uri** và **uri** tại backend echo. Giải thích vì sao giữ cấu trúc route không đồng nghĩa giữ nguyên cách biểu diễn URI gốc.

### Câu hỏi tự kiểm tra

1. Với **location /api/**, backend nhận URI gì khi dùng **proxy_pass http://backend**?
2. Với cùng location, backend nhận URI gì khi đổi thành **proxy_pass http://backend/**?
3. Vì sao **proxy_pass http://backend/api/** khác với **proxy_pass http://backend** dù có thể tạo path giống nhau trong trường hợp bình thường?
4. Nếu location là **/api/** và proxy_pass có URI **/v2/**, client gọi **/api/orders/42** thì backend nhận gì?
5. Vì sao phải xử lý **/api** và **/api/** riêng trong một số API có POST?
6. Query string có tham gia so khớp location hay không? Nó thường được xử lý thế nào khi proxy_pass bình thường?
7. **$request_uri** khác **$uri** như thế nào sau internal rewrite?
8. Khi rewrite dùng **break** trong cùng proxied location, phần URI của proxy_pass được xử lý ra sao?
9. Vì sao regex location thường phải dùng proxy_pass **không có phần URI**?
10. Làm sao xác nhận chắc chắn URI upstream nhận nếu Nginx không có biến $upstream_uri chuẩn?
11. Một regex tệp tĩnh có thể làm thay đổi kết quả định tuyến /api/... thế nào?
12. Nếu proxy bình thường đưa POST /api/orders thành POST /orders, bản thân proxy_pass có thay method không?

Khi cấu hình reverse proxy, hãy bắt đầu từ **route thực tế mà backend chấp nhận** rồi xác định URI công khai muốn cung cấp. Với prefix location **/api/**, **proxy_pass http://backend** thường bảo toàn URI gốc, còn **proxy_pass http://backend/** thay **/api/** bằng **/**. Sau đó kiểm tra URL thiếu slash, query string, rewrite, regex location và chuẩn hóa URI; cuối cùng đối chiếu bằng log hoặc backend echo. Làm như vậy giúp thay tiền tố chính xác, bảo vệ hợp đồng API và giảm đáng kể thời gian xử lý lỗi trước upstream.
