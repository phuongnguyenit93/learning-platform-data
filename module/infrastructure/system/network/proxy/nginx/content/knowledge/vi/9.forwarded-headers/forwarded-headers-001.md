# Header từng chặng và header đầu cuối trong chuỗi proxy

## 1. Mục tiêu và tình huống sử dụng

Một request tới ứng dụng có thể đi qua trình duyệt, CDN, load balancer, Nginx reverse proxy và backend:

```text
Client ──HTTPS──> CDN/Load balancer ──HTTP(S)──> Nginx ──HTTP──> Backend
               Chặng 1                  Chặng 2          Chặng 3
```

Mỗi kết nối giữa hai nút liền kề là một **chặng (hop)**. Header trong HTTP không đồng nhất về phạm vi: có trường chỉ dùng để điều khiển chặng hiện tại, có trường mang ý nghĩa xuyên qua proxy đến điểm cuối, và có trường mô tả lịch sử những chặng đã đi qua. Nếu không phân biệt, cấu hình có thể gửi sai header kết nối, làm mất Host gốc, báo sai HTTPS, tạo chuỗi IP có thể giả mạo hoặc gây lỗi khi WebSocket được nâng cấp.

Bài thuộc chương **Header và IP gốc** của module `NETWORK_PROXY_NGINX`, nơi thực hành Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán backend.

**Mục tiêu học tập**

1. Phân biệt header **hop-by-hop** và **end-to-end**, kể cả trường hợp header có tên tùy ý được chỉ định trong `Connection`.
2. Giải thích vì sao một HTTP proxy phải xử lý header của mỗi chặng và tạo message mới cho chặng kế tiếp.
3. Hiểu ý nghĩa của `Host`, `Authorization`, `X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded` và `Via`.
4. Thiết kế ranh giới tin cậy cho thông tin IP/giao thức khi Nginx có một hoặc nhiều proxy đứng trước.
5. Kiểm tra sự khác nhau giữa HTTP/1.1, HTTP/2, WebSocket và HTTPS.
6. Sử dụng `curl`, Nginx log và backend phản chiếu header để xác nhận dữ liệu thực tế.

## 2. Header hop-by-hop là gì?

**Hop-by-hop** hay **header từng chặng** có ý nghĩa đối với kết nối giữa **hai nút HTTP liền kề**. Khi request đi qua proxy, proxy nhận một message rồi xử lý hoặc tạo message mới cho chặng tiếp theo. Nó không được copy mù quáng các tùy chọn điều khiển chặng cũ sang chặng mới.

Ví dụ:

```text
Client ───────> Proxy A ───────> Proxy B ───────> App
Connection A    Connection B    Connection C

Chính sách giữ kết nối của A không bắt buộc giống B hoặc C.
```

Nếu client gửi `Connection: close`, yêu cầu này áp dụng cho kết nối **client–Proxy A**, không bắt Proxy A đóng mọi kết nối đến Proxy B. Proxy có thể quản lý pool socket upstream độc lập với socket client.

Trong HTTP/1.1, header `Connection` chứa các **connection options**. Proxy phải xử lý trường `Connection` và những tên trường được liệt kê trong đó như dữ liệu chỉ dành cho chặng hiện tại.

Ví dụ:

```http
GET /api/orders HTTP/1.1
Host: shop.example.test
Connection: keep-alive, X-Debug-Hop
X-Debug-Hop: only-for-this-link
Accept: application/json

```

Ở request này:

- `Connection` là header điều khiển chặng hiện tại.
- `X-Debug-Hop` cũng có phạm vi từng chặng vì được **nêu trong `Connection`**, dù tên không phải một header kết nối quen thuộc.
- `Accept` thường mang ngữ nghĩa đầu cuối nên có thể được chuyển tiếp đến ứng dụng.
- Một proxy tuân thủ HTTP phải loại bỏ/xử lý những trường được đánh dấu là connection-specific trước khi dựng message trên hop tiếp theo.

### Các header có quan hệ với chặng kết nối

| Header | Ý nghĩa | Lưu ý |
|---|---|---|
| `Connection` | Liệt kê các connection options | Tên trường có trong danh sách chỉ dành cho hop hiện tại |
| `Keep-Alive` | Tùy chọn lịch sử liên quan đến duy trì kết nối | Không phải thỏa thuận áp dụng cho toàn chuỗi |
| `Upgrade` | Đề nghị chuyển giao thức trên kết nối hiện tại | Quan trọng với WebSocket HTTP/1.1 |
| `TE` | Khả năng liên quan transfer coding/trailer | HTTP/2 chỉ cho phép `TE: trailers` |
| `Transfer-Encoding` | Cách đóng khung body trên chặng HTTP/1.1 | Không đồng nghĩa với `Content-Encoding` |
| `Trailer` | Thông tin về các trường trailer | Có ngữ nghĩa riêng, cần xử lý theo giao thức |
| `Proxy-Connection` | Header không chuẩn có lịch sử được một số proxy dùng | Không nên dựa vào nó |
| Trường ghi trong `Connection` | Ví dụ `X-Debug-Hop` | Trở thành hop-specific cho message đang xét |

Các trường như `Proxy-Authorization` và `Proxy-Authenticate` liên quan **xác thực proxy**, không tương đương với `Authorization` dành cho origin server. Không được tùy tiện chuyển thông tin xác thực của proxy này cho proxy khác hoặc backend. Bảng hop-by-hop rút gọn trong tài liệu cũ có thể đặt các trường ấy cạnh nhau, nhưng cần hiểu đúng ý nghĩa và ranh giới xác thực.

### Kết nối bền vững không phải một cam kết xuyên proxy

HTTP/1.1 thường cho phép dùng kết nối bền vững khi không có điều kiện yêu cầu đóng. Trường `Connection: keep-alive` là tín hiệu điều khiển kết nối, không phải yêu cầu ứng dụng lưu trạng thái session. Một Nginx reverse proxy có thể nhận client keepalive, đóng upstream sau mỗi request, hoặc duy trì upstream keepalive theo cấu hình riêng.

## 3. Header end-to-end là gì?

**Header đầu cuối (end-to-end)** mô tả yêu cầu, response hoặc nội dung có ý nghĩa với client và origin server, hoặc với thành phần xử lý ngữ nghĩa ứng dụng. Ví dụ:

| Header | Ý nghĩa |
|---|---|
| `Accept`, `Accept-Language` | Định dạng/ngôn ngữ client ưu tiên |
| `Authorization` | Thông tin xác thực với dịch vụ đích |
| `Content-Type` | Kiểu media của body |
| `Content-Encoding` | Cách biểu diễn nội dung, ví dụ gzip |
| `Cache-Control` | Chính sách cache |
| `ETag`, `If-None-Match` | Validator và yêu cầu có điều kiện |
| `Cookie`, `Set-Cookie` | Dữ liệu trạng thái ứng dụng theo chính sách cookie |
| `traceparent`, `X-Request-ID` | Metadata truy vết qua các thành phần |

**Đầu cuối không có nghĩa mọi proxy bắt buộc giữ nguyên byte-for-byte.** Proxy có thể thêm, xóa hoặc sửa header khi có lý do chính đáng theo giao thức và chính sách, chẳng hạn xử lý `Host`, nén lại body, quản lý cache hoặc ngăn gửi token sang dịch vụ không cần.

Phân biệt hai header gần giống:

- `Transfer-Encoding: chunked` nói về **framing trên hop HTTP/1.1**. Proxy có thể giải mã chunked và đóng gói lại response theo giao thức ở hop kế tiếp.
- `Content-Encoding: gzip` nói về **biểu diễn nội dung**. Nếu một proxy giải nén, nó phải cập nhật dữ liệu và metadata có liên quan; không thể tự ý bỏ `Content-Encoding` nhưng vẫn để nguyên body nén.

Một header ứng dụng có thể được coi là end-to-end nhưng **không đáng tin**. Ví dụ `X-Request-ID` do client tự gửi có thể dài, chứa ký tự không phù hợp hoặc xung đột ID nội bộ. Dùng ID từ client cần chính sách kiểm tra và giới hạn.

## 4. Bảng phân biệt nhanh và dòng response

| Tiêu chí | Từng chặng | Đầu cuối |
|---|---|---|
| Phạm vi | Một liên kết HTTP giữa hai nút kế tiếp | Ngữ nghĩa request/response cho điểm gửi và điểm nhận |
| Khi đi qua proxy | Phải được xử lý theo giao thức hop cũ và hop mới | Có thể tiếp tục chuyển, nhưng từng proxy có thể áp dụng chính sách |
| Trường tiêu biểu | `Connection`, `Upgrade`, `Keep-Alive` | `Content-Type`, `Accept`, `Authorization` |
| Lỗi thường gặp | Copy thông số HTTP/1.1 sang HTTP/2, giữ header Upgrade sai chặng | Mất Host, lộ token, metadata nội dung không khớp |
| Cấu hình Nginx liên quan | `proxy_http_version`, `proxy_set_header Connection` | `proxy_set_header Host`, chuyển/chuẩn hóa header ứng dụng |

Quy tắc hoạt động ở cả chiều request và response:

```text
Request:  Client -> Edge -> Nginx -> Backend
Response: Client <- Edge <- Nginx <- Backend

Mỗi chiều, mỗi proxy xử lý thông tin connection của chặng liền kề.
```

Backend có thể gửi response dạng chunked tới Nginx nhưng Nginx trả về client với framing khác; điều đó không tự làm thay đổi nội dung JSON hay HTML mà ứng dụng muốn truyền.

## 5. Host: header ứng dụng nhưng proxy có thể chủ động đổi

Giả sử client gửi:

```http
GET /orders HTTP/1.1
Host: shop.example.test

```

Nginx chuyển request đến backend nội bộ `127.0.0.1:9000`. Nếu backend sử dụng virtual host hoặc cần domain public để xây dựng URL tuyệt đối, hãy đặt Host upstream phù hợp:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
}
```

Ở Nginx HTTP proxy module, mặc định Host upstream được tạo từ `$proxy_host` nếu không được cấu hình lại; không nên giả định header Host client được giữ nguyên tự động.

Phân biệt:

- `$host`: tên host Nginx xác định từ request theo quy tắc của nó, thường không có port và có fallback.
- `$http_host`: giá trị header Host nhận được; có thể gồm port và do client điều khiển.
- `$proxy_host`: hostname/port được dùng trong địa chỉ proxy upstream.

Chọn `Host $host`, Host cố định hay Host theo hostname nội bộ là quyết định của hệ thống. Cần kiểm tra danh sách hostname được phép; không sử dụng một Host tùy ý từ client để sinh redirect, chọn backend hoặc quyết định cấp quyền.

```text
Client Host: shop.example.test
Nginx proxy_pass: http://127.0.0.1:9000

proxy_set_header Host $host;
=> Backend thường nhận Host: shop.example.test

Nếu dùng Host mặc định của proxy_pass:
=> Backend có thể nhận Host: 127.0.0.1:9000
```

## 6. Forwarded và X-Forwarded-* không tự động là hop-by-hop

Một nhóm header có tên chứa “Forwarded” hoặc mang ý nghĩa proxy được sử dụng để **mô tả lịch sử hoặc bối cảnh** request xuyên các proxy. Chúng **không phải** header điều khiển kết nối theo định nghĩa `Connection`.

| Header | Ý nghĩa phổ biến | Lưu ý |
|---|---|---|
| `Forwarded` | Chuẩn hóa các tham số `for`, `by`, `host`, `proto` | RFC 7239; Nginx không tự dựng đầy đủ trong mọi cấu hình |
| `X-Forwarded-For` | Danh sách địa chỉ qua chuỗi proxy | Chỉ có ý nghĩa tin cậy khi biết nơi tạo và cách nối |
| `X-Real-IP` | Một IP được proxy khai báo | Không có quy tắc chung về chuỗi qua nhiều proxy |
| `X-Forwarded-Proto` | Giao thức được một proxy khai báo | Có thể khác `$scheme` ở hop hiện tại |
| `X-Forwarded-Host` | Host trước một hoặc nhiều lớp proxy | Chỉ tin từ proxy đã được xác thực |
| `X-Forwarded-Port` | Cổng do proxy khai báo | Framework có thể diễn giải khác nhau |
| `Via` | Thông tin về intermediary đã tham gia | Trường HTTP chuẩn, khác X-Forwarded-For |

Ví dụ một header chuẩn hóa:

```http
Forwarded: for=198.51.100.27;proto=https;host=shop.example.test
```

Khi có nhiều proxy, `Forwarded` có cú pháp bổ sung phần tử và quy tắc quote, nhất là với IPv6. Header không tự có chữ ký xác thực; bất kỳ client nào cũng có thể cố gửi chuỗi giả mạo nếu edge không lọc.

**Phân biệt quan trọng:** một header **mô tả các hop trước đó** có thể được gửi xuyên nhiều proxy. Nó không phải hop-by-hop chỉ vì tên hoặc nội dung nói về proxy.

## 7. Chuỗi X-Forwarded-For và IP gốc

Giả sử:

```text
Client 198.51.100.27
      │
      ▼
Edge proxy 203.0.113.10
      │ X-Forwarded-For: 198.51.100.27
      ▼
Nginx nội bộ 10.0.0.20
      │ X-Forwarded-For: 198.51.100.27, 203.0.113.10
      ▼
Backend
```

Các IP trên là dải địa chỉ dùng trong ví dụ tài liệu. Theo quy ước phổ biến, proxy nối thêm IP peer mà nó nhìn thấy vào **bên phải** của chuỗi XFF.

Nhưng client có thể tự gửi:

```http
X-Forwarded-For: 10.0.0.5
```

Nếu edge chỉ nối thêm địa chỉ mà không kiểm tra/làm sạch, backend có thể thấy:

```text
X-Forwarded-For: 10.0.0.5, 198.51.100.27, 203.0.113.10
```

`10.0.0.5` có thể hoàn toàn giả. Backend lấy **phần tử trái nhất** rồi coi đó là IP nội bộ đáng tin để cấp quyền sẽ gặp rủi ro.

**Ranh giới tin cậy phải được thiết kế rõ:**

1. Xác định proxy công khai đầu tiên mà tổ chức kiểm soát.
2. Quyết định edge **ghi đè** hay chỉ tiếp nhận header forwarded từ một upstream đáng tin như CDN.
3. Chỉ chấp nhận IP/giao thức do các proxy tin cậy cung cấp; không lấy lời khai trực tiếp của client làm bằng chứng.
4. Chặn đường truy cập vòng qua edge đến internal proxy hoặc backend.
5. Cấu hình framework backend/Real IP dựa trên địa chỉ proxy thật và thử giả mạo header.

Header có tên nghe “đáng tin” không làm IP trở nên đáng tin. Độ tin cậy đến từ **peer thực, đường kết nối và chính sách** của chuỗi proxy.


## 8. Nginx là edge public: tạo lại các forwarded header

Giả sử Nginx nhận **trực tiếp** kết nối từ trình duyệt và proxy đến ứng dụng tại `127.0.0.1:9000`. Nếu không tin bất kỳ header XFF nào do client gửi, edge nên **ghi đè** các trường này bằng dữ liệu do chính edge quan sát.

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:9000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }
}
```

Giải thích:

- `$remote_addr` là IP của peer mà Nginx nhìn thấy tại kết nối đến. Trong mô hình **client → Nginx trực tiếp**, đó thường là IP client.
- `X-Forwarded-For $remote_addr` **khởi tạo lại** chuỗi IP và không giữ lời khai XFF do client tự gửi.
- `X-Real-IP $remote_addr` truyền một địa chỉ theo chính sách của edge.
- `X-Forwarded-Proto $scheme` khai báo `http`/`https` trên chặng vào edge.
- `Host $host` truyền hostname Nginx đã xác định theo quy tắc HTTP; cần thêm kiểm tra hostname hợp lệ theo yêu cầu hệ thống.

Nếu có CDN hoặc load balancer **đứng trước Nginx**, `$remote_addr` tại Nginx sẽ thường là IP của CDN/LB. Khi đó cấu hình mẫu không tự cho biết IP client ban đầu: cần cơ chế lấy IP từ **upstream đáng tin** theo topology thực tế.

### Một điểm khác với proxy_add_x_forwarded_for

```nginx
# Tạo lại ở edge nhận trực tiếp client:
proxy_set_header X-Forwarded-For $remote_addr;

# Nối tiếp XFF mà request gửi đến:
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

`$proxy_add_x_forwarded_for` thường dựng chuỗi từ `$http_x_forwarded_for` hiện có (nếu có), sau đó thêm `$remote_addr`. Tại một edge public **chưa làm sạch đầu vào**, công thức này có thể giữ IP giả do client tự ghi ở đầu danh sách. Vì thế, không nên áp dụng máy móc cùng một công thức ở mọi lớp proxy.

### TLS ở edge

Nếu Nginx trực tiếp kết thúc HTTPS:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Các file chứng chỉ chỉ là ví dụ; phải tồn tại, hợp lệ và được quản lý an toàn. Với cấu hình này, chặng **client → Nginx** dùng HTTPS, nhưng chặng **Nginx → backend** dùng HTTP do `proxy_pass http://...`. Đây là hai liên kết độc lập, cần chính sách bảo vệ mạng nội bộ phù hợp.

## 9. Nginx là middle proxy: tiếp nhận thông tin đã được xác thực

Giả sử edge proxy đáng tin đã loại bỏ XFF/XFP do client tự gửi rồi đặt:

```http
X-Forwarded-For: 198.51.100.27
X-Forwarded-Proto: https

```

Một Nginx **nội bộ**, chỉ có thể được edge gọi và chưa bật Real IP, có thể dùng:

```nginx
location / {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;

    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
}
```

Ở đây:

- `$proxy_add_x_forwarded_for` nối IP peer mà middle nhìn thấy vào chuỗi XFF **đã được edge làm sạch**.
- `$http_x_forwarded_proto` giữ protocol do **edge đã xác thực** ghi nhận.
- Không dùng `$scheme` của middle để ghi đè: middle có thể nhận HTTP từ edge dù client bên ngoài dùng HTTPS.

Nếu edge có địa chỉ `203.0.113.10`, ứng dụng thường nhận:

```text
X-Forwarded-For: 198.51.100.27, 203.0.113.10
X-Forwarded-Proto: https
```

**Điều kiện bắt buộc để mẫu này có ý nghĩa:** phải ngăn client gọi trực tiếp Nginx middle/backend và đảm bảo các header đầu vào **chỉ đến từ edge tin cậy**. Nếu internal proxy mở công khai, client có thể gửi một request trực tiếp với header giả và bỏ qua mọi kiểm soát tại edge.

### Tránh nối IP bị trùng khi đã bật Real IP

Nếu middle dùng Real IP module để đổi `$remote_addr` từ IP edge thành IP client gốc, sau đó gọi `$proxy_add_x_forwarded_for`, phần được nối tiếp có thể là **IP đã thay**. Kết quả XFF có thể bị trùng IP thay vì biểu diễn đúng đường đi peer.

Khi cần giữ đủ lịch sử, hãy phân biệt:

- IP **peer thực ban đầu** khi middle nhận request.
- IP **client logic đã khôi phục** sau Real IP.
- Giá trị **XFF đã qua xác thực** mà middle nhận.
- Chuỗi header **middle gửi backend**.

Không có một directive append duy nhất đúng cho mọi kết hợp Real IP và nhiều proxy.

## 10. Real IP module: khôi phục địa chỉ client một cách có kiểm soát

Nginx cung cấp `ngx_http_realip_module` để thay IP được dùng như địa chỉ client từ thông tin do **proxy đáng tin cậy** cung cấp, khi bản Nginx có module này.

Ví dụ Nginx nội bộ chỉ tin edge tại `10.0.0.10`:

```nginx
# Trong ngữ cảnh http hoặc server được phép:
set_real_ip_from 10.0.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

Ý nghĩa:

| Directive/biến | Mục đích |
|---|---|
| `set_real_ip_from 10.0.0.10;` | Chỉ peer thuộc tập tin cậy được phép cung cấp địa chỉ thay thế |
| `real_ip_header X-Forwarded-For;` | Chỉ định trường đầu vào mà Real IP đọc |
| `real_ip_recursive on;` | Dò chuỗi proxy tin cậy theo cơ chế của module để tìm địa chỉ client không tin cậy gần nhất từ bên phải |
| `$remote_addr` | Sau xử lý, có thể chứa IP client logic đã được thay thế |
| `$realip_remote_addr` | Cho biết địa chỉ peer ban đầu trước khi thay, khi module đã thực hiện Real IP |

Ví dụ một format log đặt ở ngữ cảnh `http`:

```nginx
log_format ip_trace
    'peer=$realip_remote_addr client=$remote_addr '
    'xff="$http_x_forwarded_for" status=$status';
```

Điều cốt lõi là danh sách `set_real_ip_from` phải **chính xác và được duy trì theo topology thật**. Không tùy tiện cấu hình `set_real_ip_from 0.0.0.0/0;` vì khi tin mọi peer, giá trị IP client tự khai có thể ảnh hưởng log, `limit_req`/`limit_conn` theo IP, `allow`/`deny` hoặc chính sách ở backend.

Khi Nginx đứng sau CDN, dùng danh sách IP chính thức của CDN và chặn truy cập trực tiếp đến origin ngoài đường đi cho phép. Header XFF chỉ được tin từ nguồn đã qua mạng/trust boundary phù hợp.

## 11. HTTP/HTTPS gốc và các chặng sau TLS termination

Xét chuỗi:

```text
Browser --HTTPS:443--> CDN --HTTP:80--> Nginx --HTTP:9000--> App
                           │               │
                           │               └── $scheme có thể là http
                           └── TLS ngoài đã được kết thúc
```

Nếu Nginx middle đặt `X-Forwarded-Proto $scheme`, backend nhận `http`, vì middle thấy request HTTP. Backend có thể vì thế tạo redirect sai, lặp chuyển hướng HTTPS hoặc xử lý URL/cookie không đúng dự kiến nếu framework tin header này.

Cách triển khai phù hợp:

1. Xác định **chặng nào kết thúc TLS gốc** của client.
2. Cho phép chặng đáng tin ấy tạo header phản ánh giao thức ngoài.
3. Các chặng sau chỉ nhận và truyền giá trị đã xác thực, không để client gửi thẳng đến internal proxy.
4. Backend chỉ tin forwarded headers từ proxy được phép; framework thường có cấu hình riêng cho danh sách trusted proxies và allowed hosts.

Ví dụ middle **được bảo vệ và chỉ nhận header từ edge đáng tin**:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Host $host;
```

Không diễn giải `X-Forwarded-Proto: https` mà client public tự gửi như bằng chứng TLS. `Forwarded: proto=https` cũng có cùng vấn đề nguồn tin cậy nếu client kiểm soát chuỗi.

## 12. HTTP/1.1, HTTP/2 và gRPC khác nhau thế nào?

HTTP/1.1 sử dụng `Connection` để khai báo connection options, trong khi HTTP/2 có framing và multiplexing riêng. Vì vậy:

- HTTP/2 **cấm** các connection-specific header như `Connection`, `Keep-Alive` và `Upgrade` theo kiểu HTTP/1.1.
- `Transfer-Encoding` không được dùng để đóng gói HTTP/2 DATA frames.
- `TE` chỉ được phép có giá trị `trailers` theo quy tắc HTTP/2.
- HTTP/2 diễn đạt request bằng pseudo-header như `:method`, `:scheme`, `:authority` và `:path`.

Nginx có thể nhận HTTPS + HTTP/2 từ client nhưng dùng HTTP/1.1 đến backend. Nó phải xử lý từng hop đúng phiên bản giao thức, không thể copy nguyên các connection-specific header từ HTTP/1.1 sang HTTP/2.

**gRPC** thường sử dụng HTTP/2; với Nginx, proxy gRPC sử dụng `grpc_pass` và các directive tương ứng. Không áp dụng nguyên cấu hình `proxy_set_header Connection` của HTTP/1.1 cho tất cả các giao thức khác.

### WebSocket: phải thiết lập Upgrade trên hop upstream

WebSocket kiểu nâng cấp kết nối qua HTTP/1.1 có request ban đầu như:

```http
GET /ws/chat HTTP/1.1
Host: app.example.test
Connection: Upgrade
Upgrade: websocket

```

`Connection` và `Upgrade` là hop-specific. Nginx không mặc nhiên chuyển header Upgrade như dữ liệu end-to-end. Khi muốn backend nâng cấp kết nối, cần tạo header thích hợp trên **hop Nginx → backend**:

```nginx
# Trong http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Trong server:
location /ws/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_set_header Host $host;
    proxy_read_timeout 1h;
}
```

Backend phải hỗ trợ WebSocket và trả `101 Switching Protocols` để hoàn thành cơ chế Upgrade. `proxy_read_timeout` là khoảng thời gian chờ đọc giữa các lần nhận dữ liệu, không phải cam kết một kết nối sống đúng một giờ.

WebSocket qua HTTP/2 sử dụng cơ chế khác với `Connection: Upgrade` của HTTP/1.1. Không sao chép máy móc ví dụ trên sang hop HTTP/2.

## 13. Lab: ba lớp Nginx để nhìn trực tiếp header

Ta có thể dùng **một tiến trình Nginx với ba server block** để giả lập edge, middle và backend trên các cổng khác nhau:

```text
curl -> Edge :18080 -> Middle :18081 -> Echo backend :19000
```

Mục tiêu là tự kiểm chứng rằng header client giả mạo bị edge ghi đè, middle có thể nối chuỗi IP từ edge, còn `Connection` được đặt riêng trên từng hop.

Đặt các khối sau trong ngữ cảnh `http` của Nginx. Ví dụ ở môi trường Linux, file `/etc/nginx/conf.d/*.conf` thường đã được include từ `http`. Không lồng thêm khối `http` mới vào file đã được include tại cấp đó.

```nginx
# Backend phản chiếu một vài header không nhạy cảm.
server {
    listen 127.0.0.1:19000;
    server_name backend.test;
    default_type text/plain;

    location / {
        return 200 "host=$host\npeer=$remote_addr\nxff=$http_x_forwarded_for\nxreal=$http_x_real_ip\nxfp=$http_x_forwarded_proto\nconnection=$http_connection\n";
    }
}

# Middle: chỉ có thể được gọi qua loopback trong lab.
server {
    listen 127.0.0.1:18081;
    server_name middle.test;

    location / {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;

        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $http_x_real_ip;
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        proxy_set_header Connection close;
    }
}

# Edge: luôn ghi đè XFF và XFP từ client.
server {
    listen 127.0.0.1:18080;
    server_name public.test;

    location / {
        proxy_pass http://127.0.0.1:18081;
        proxy_set_header Host $host;

        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection close;
    }
}
```

Vì chạy trên loopback, `$remote_addr` ở các chặng có thể đều là `127.0.0.1`. Bài thử nhắm vào **cách cấu hình hoạt động**, không nhằm đo IP Internet thật. Việc middle/backend chỉ bind loopback cũng cho thấy lý do không nên mở rộng đường truy cập vòng qua edge tùy tiện.

### Kiểm tra cấu hình và cổng

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:18081|:19000'
```

Chỉ reload nếu `nginx -t` thành công. Nếu các cổng đã bị chiếm, chọn cổng khác và sửa đồng thời `listen` cùng `proxy_pass`.

### Gửi request bình thường

```bash
curl -i -H 'Host: public.test' \
  'http://127.0.0.1:18080/demo'
```

Backend sẽ in host, IP peer, XFF, X-Real-IP, XFP và Connection mà nó nhận. Trong lab chỉ dùng HTTP loopback, `xfp=http` là kết quả bình thường.

### Thử giả mạo XFF/XFP

```bash
curl -i -H 'Host: public.test' \
  -H 'X-Forwarded-For: 10.10.10.10' \
  -H 'X-Forwarded-Proto: https' \
  'http://127.0.0.1:18080/demo'
```

Theo cấu hình mẫu, backend **không nên nhận địa chỉ giả `10.10.10.10` trong chuỗi XFF** chỉ vì client tự gửi. `xfp` cũng vẫn phải phản ánh giao thức edge quan sát: `http` trong lab này.

Nếu kết quả khác dự kiến, xác nhận request có thật sự đi qua edge `:18080` và không gọi trực tiếp middle/backend. Thử nghiệm này minh họa vì sao chính sách **tạo lại header tại điểm vào** có ý nghĩa quan trọng với IP và giao thức gốc.

## 14. Logging để theo dõi header qua các lớp

Khi chẩn đoán, nên log có mục đích thay vì đổ mọi request header ra file. Header có thể chứa token, cookie, session ID hoặc dữ liệu nhạy cảm.

Ví dụ format đặt trong `http`:

```nginx
log_format proxy_headers
    'remote=$remote_addr realip_peer=$realip_remote_addr '
    'host="$host" scheme="$scheme" '
    'xff="$http_x_forwarded_for" xfp="$http_x_forwarded_proto" '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';
```

Gắn vào `server` phù hợp:

```nginx
access_log /var/log/nginx/proxy_headers.log proxy_headers;
```

Cần phân biệt:

- `$remote_addr` có thể là IP được Real IP thay thế.
- `$realip_remote_addr` hữu ích khi cần xem peer trước thay thế.
- `$http_x_forwarded_for` và `$http_x_forwarded_proto` là **header mà hop hiện tại nhận**, không mặc nhiên là giá trị Nginx sẽ gửi upstream sau `proxy_set_header`.
- `$upstream_addr` cho biết backend đã được liên hệ.
- `$status` và `$upstream_status` giúp phân biệt lỗi response ở proxy và upstream.

Đường dẫn log thực tế phụ thuộc bản cài và quyền ghi. Nếu muốn biết **giá trị cuối cùng ứng dụng nhận**, cách đáng tin cậy nhất là ghi log hoặc phản chiếu ngay tại backend ở môi trường thử nghiệm.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân cần xem | Kiểm tra |
|---|---|---|
| Backend chỉ thấy IP Nginx | Chưa truyền forwarded header hoặc app chưa trust proxy | Kiểm tra header vào backend và trusted proxies của framework |
| XFF bắt đầu bằng IP nội bộ lạ | Edge giữ header client giả, backend chọn sai phần tử | Gửi request spoof XFF để thử |
| XFF có IP trùng | Real IP thay `$remote_addr` rồi tiếp tục append | So IP trước/sau Real IP và XFF tại từng hop |
| Backend nghĩ request là HTTP dù client dùng HTTPS | Middle ghi đè XFP bằng `$scheme` của hop HTTP | Xem nơi kết thúc TLS và chính sách XFP |
| Redirect HTTPS lặp | Framework tin sai protocol hoặc Host | Kiểm tra XFP, Host và cấu hình trusted proxy |
| Backend chọn sai virtual host | Host upstream sai, mặc định thành `$proxy_host` | Kiểm tra `proxy_set_header Host` và request tại backend |
| WebSocket không trả 101 | Thiếu header Upgrade/Connection trên upstream hoặc backend không hỗ trợ | Kiểm tra HTTP/1.1 handshake và timeout |
| HTTP/2 từ chối request | Header điều khiển kết nối HTTP/1.1 bị đưa vào HTTP/2 | Kiểm tra phiên bản giao thức từng chặng |
| HTTP 502/504 | Backend hoặc kết nối upstream có sự cố | `error_log`, backend IP/port, TLS, timeout |

Không nên suy chỉ từ status code rằng vấn đề nằm ở header: một 502 cũng có thể do backend chưa chạy, sai cổng, DNS hoặc TLS.

## 15. Những hiểu lầm phổ biến

**“Header nói về proxy là header từng chặng.”** Không. `X-Forwarded-For` ghi nhận lịch sử các proxy và có thể được chuyển qua nhiều chặng, nhưng không phải connection option của HTTP/1.1.

**“Header đầu cuối thì không được proxy sửa.”** Không. Proxy vẫn có thể sửa Host, Content-Length, encoding, cookie hoặc header ứng dụng theo ngữ nghĩa và chính sách. Việc sửa phải đúng và có chủ đích.

**“Connection: close ở client buộc backend phải đóng socket.”** Không. Mỗi hop có chính sách kết nối riêng.

**“IP đầu tiên trong X-Forwarded-For luôn là IP thật.”** Không. Client có thể tự khai IP giả nếu edge không loại bỏ hoặc kiểm soát đầu vào.

**“`$remote_addr` luôn là IP cuối cùng của người dùng.”** Không. Khi có proxy ở phía trước, Nginx thường thấy IP proxy; Real IP có thể thay địa chỉ theo danh sách trusted peers.

**“X-Forwarded-Proto: https tự chứng minh HTTPS.”** Không. Đó là một lời khai trong header; phải xác định thành phần đáng tin nào tạo nó.

**“proxy_add_x_forwarded_for luôn đúng.”** Không. Nó có thể giữ header giả ban đầu hoặc nối IP lặp khi Real IP đã thay đổi `$remote_addr`.

**“HTTP/2 có thể dùng Connection và Transfer-Encoding như HTTP/1.1.”** Không. HTTP/2 có framing riêng và cấm nhiều connection-specific header.

**“Có proxy_pass là WebSocket tự hoạt động.”** Không. WebSocket Upgrade kiểu HTTP/1.1 cần header và xử lý handshake phù hợp ở upstream.

## 16. Bài tập tự kiểm tra

### Bài 1 — Header được chỉ định trong Connection

Client gửi:

```http
GET / HTTP/1.1
Host: example.test
Connection: keep-alive, X-Hop-Info
X-Hop-Info: 123
Accept: application/json

```

**Câu hỏi:** trường nào có phạm vi một chặng?

**Đáp án:** `Connection` và `X-Hop-Info`, do tên `X-Hop-Info` được liệt kê trong `Connection`. `Accept` thông thường là header đầu cuối.

### Bài 2 — IP giả mạo

Client gửi `X-Forwarded-For: 10.0.0.8`, nhưng edge trực tiếp nhìn thấy client tại `198.51.100.27`. Edge public không muốn tin XFF của client. Nên đặt gì?

**Đáp án:** có thể dùng `proxy_set_header X-Forwarded-For $remote_addr;` để tạo lại danh sách, sau đó chỉ cho internal proxy/backend nhận từ edge tin cậy.

### Bài 3 — Nơi kết thúc TLS

Client dùng HTTPS tới CDN, CDN gọi Nginx bằng HTTP, Nginx gọi backend bằng HTTP. `$scheme` ở Nginx thường là gì?

**Đáp án:** `http`. Nếu cần biết giao thức client ngoài cùng, phải dùng metadata do CDN đáng tin tạo và bảo toàn qua chuỗi proxy.

### Bài 4 — Số phần tử XFF

Edge đã làm sạch và đặt `X-Forwarded-For: 198.51.100.27`. Middle chưa bật Real IP, nhìn thấy peer edge `203.0.113.10` rồi dùng `$proxy_add_x_forwarded_for`. Backend nhận gì?

**Đáp án:** thường là `198.51.100.27, 203.0.113.10`, giả sử request thực sự chỉ đi qua edge như thiết kế.

### Bài 5 — WebSocket

Vì sao phải thiết lập `Upgrade` và `Connection` phù hợp trên hop Nginx–backend khi dùng WebSocket HTTP/1.1?

**Đáp án:** vì đây là những trường điều khiển **kết nối hiện tại**. Proxy cần tạo lời đề nghị nâng cấp hợp lệ cho upstream thay vì mặc định chuyển nguyên mọi header của client.

### Bài 6 — HTTP/2

Request HTTP/2 có thể mang `Connection: keep-alive` không?

**Đáp án:** không. HTTP/2 không cho phép trường connection-specific kiểu HTTP/1.1.

### Bài 7 — Real IP

Vì sao cấu hình `set_real_ip_from 0.0.0.0/0` có thể làm sai log IP và chính sách hạn chế theo IP?

**Đáp án:** vì cho phép tin giá trị IP được khai bởi mọi peer, kể cả nguồn không kiểm soát. Cần chỉ định đúng địa chỉ proxy đáng tin và hạn chế truy cập vòng qua proxy.

### Bài 8 — Host ở upstream

Nginx nhận `Host: shop.example.test` nhưng backend cần domain public để chọn virtual host. Vì sao cần xét `proxy_set_header Host`?

**Đáp án:** mặc định Host đi upstream có thể là `$proxy_host` từ địa chỉ `proxy_pass`. Cần đặt Host phù hợp và kiểm tra danh sách hostname được phép khi backend dùng thông tin này.

## 17. Kết luận và tài liệu tham khảo

- **Hop-by-hop header** mô tả kết nối giữa hai nút HTTP. Trường `Connection` và các tên trường được liệt kê trong đó phải được xử lý ở từng proxy.
- **End-to-end header** có ngữ nghĩa request/response xuyên các hop; vẫn có thể được proxy sửa hoặc lọc theo quy tắc và chính sách.
- `Forwarded` và `X-Forwarded-*` mô tả **bối cảnh qua chuỗi proxy**. Chúng không tự là bằng chứng xác thực IP hay giao thức.
- Tại edge public, xác định rõ cách ghi đè/làm sạch header; ở internal proxy, chỉ tin dữ liệu từ peer được cho phép.
- `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for` và `$proxy_add_x_forwarded_for` là những dữ liệu khác nhau. Cần hiểu cách Real IP thay giá trị trước khi dùng cho log, rate limit hoặc quyền truy cập.
- HTTP/2, WebSocket và gRPC có quy tắc kết nối riêng, nên không copy mù quáng header điều khiển HTTP/1.1.

Nguồn tham khảo kỹ thuật:

- [RFC 9110, mục Connection](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1) — xử lý connection-specific fields tại intermediary.
- [RFC 7239, Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239) — cú pháp và ngữ nghĩa header `Forwarded`.
- [RFC 9113, HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) — quy tắc header và framing HTTP/2.
- [Nginx proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header) — tạo header gửi upstream.
- [Nginx Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`.
- [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — chuyển tiếp HTTP/1.1 Upgrade.

Khi đọc một cấu hình reverse proxy, hãy tự hỏi **header này điều khiển chặng nào, thành phần nào tạo giá trị, backend có cần nó và có được phép tin nó không**. Trả lời rõ bốn câu hỏi đó là nền tảng để giữ đúng IP, hostname, giao thức và ý nghĩa HTTP khi request đi qua nhiều lớp Nginx và backend.
