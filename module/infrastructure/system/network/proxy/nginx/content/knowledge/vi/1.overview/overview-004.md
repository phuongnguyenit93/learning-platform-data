# Các thuật ngữ nền tảng: client, server, upstream, downstream, origin và virtual host

Trong hệ thống web, một yêu cầu có thể đi qua trình duyệt, CDN, Nginx, ứng dụng và nhiều dịch vụ nội bộ trước khi có phản hồi. Cùng một thành phần đôi khi đóng vai trò **server** ở một kết nối và **client** ở kết nối kế tiếp. Hiểu đúng các thuật ngữ này là nền tảng để cấu hình Nginx làm web server, reverse proxy, chọn virtual host, định tuyến tới upstream và chẩn đoán lỗi.

Bài học thuộc chương **Tổng quan** của mô-đun **NETWORK_PROXY_NGINX**. Các ví dụ tập trung vào Nginx; những chủ đề như cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging sẽ được kết nối ở mức cần thiết để hình thành mô hình tư duy, trước khi đi sâu vào cấu hình riêng.

## 1. Nhìn tổng thể: ai nói chuyện với ai?

Xét hệ thống phục vụ trang `https://app.example.com/products/42`:

~~~mermaid
flowchart LR
    C["Trình duyệt\nClient"] -->|"HTTPS: yêu cầu /products/42"| N["Nginx\nReverse proxy"]
    N -->|"HTTP nội bộ"| A["Ứng dụng A\nBackend"]
    N -.->|"Có thể chọn"| B["Ứng dụng B\nBackend"]
    A --> D[("Cơ sở dữ liệu")]
    B --> D
~~~

Trong ví dụ này, trình duyệt kết nối tới Nginx. Nginx nhận yêu cầu, lựa chọn một backend, gửi yêu cầu tiếp và chuyển phản hồi của backend về trình duyệt. Nginx có thể đồng thời phục vụ tệp tĩnh mà không cần gọi backend.

Có hai chiều cần phân biệt:

- **Chiều đi của yêu cầu:** trình duyệt → Nginx → backend.
- **Chiều về của phản hồi:** backend → Nginx → trình duyệt.

Các mũi tên mô tả luồng xử lý logic. Mỗi chặng có thể dùng một kết nối mạng riêng, giao thức riêng hoặc mức bảo mật riêng. Việc trình duyệt dùng HTTPS **không tự động** có nghĩa Nginx cũng dùng HTTPS để kết nối backend.

| Thuật ngữ | Câu hỏi cần trả lời | Ví dụ trong sơ đồ |
| --- | --- | --- |
| **Client** | Bên nào khởi tạo yêu cầu trên kết nối đang xét? | Trình duyệt là client của Nginx; Nginx là client của backend. |
| **Server** | Bên nào nhận và xử lý yêu cầu trên kết nối đó? | Nginx là server đối với trình duyệt; ứng dụng A/B là server đối với Nginx. |
| **Upstream** | Nginx gửi yêu cầu tới hệ thống nào để xử lý tiếp? | Ứng dụng A và B. |
| **Downstream** | Phía nào nằm hướng về client nhận dịch vụ từ Nginx? | Trình duyệt; nếu có CDN trước Nginx thì CDN là chặng downstream trực tiếp. |
| **Origin server** | Thành phần nào là nguồn có thẩm quyền cung cấp nội dung/tài nguyên? | Ứng dụng tạo dữ liệu sản phẩm, hoặc Nginx nếu chính nó phục vụ tệp tĩnh gốc. |
| **Virtual host** | Yêu cầu thuộc website/tên miền logic nào trên Nginx? | `app.example.com` có thể là một virtual host. |

Những vai trò này mô tả **quan hệ giữa các thành phần**, không phải nhãn cố định cho một máy.

## 2. Client và server: vai trò theo từng chặng

**Client** là bên gửi yêu cầu, còn **server** là bên nhận, xử lý và tạo hoặc chuyển tiếp phản hồi. Trong HTTP, trình duyệt có thể gửi:

~~~http
GET /products/42 HTTP/1.1
Host: app.example.com
Accept: application/json
~~~

Nginx nhận yêu cầu tại địa chỉ IP và cổng mà nó đang lắng nghe, ví dụ `203.0.113.10:443`. Với reverse proxy, Nginx mở hoặc tái sử dụng kết nối đến backend, chẳng hạn `127.0.0.1:3000`, rồi gửi một yêu cầu HTTP tương ứng.

Vì thế, với cùng một yêu cầu:

1. Ở **kết nối trình duyệt ↔ Nginx**, trình duyệt là client, Nginx là server.
2. Ở **kết nối Nginx ↔ ứng dụng**, Nginx là client, ứng dụng là server.
3. Nếu ứng dụng truy vấn cơ sở dữ liệu, ứng dụng lại là client của máy chủ cơ sở dữ liệu.

Tên gọi **server** còn có một số nghĩa khác trong tài liệu Nginx:

- **Máy chủ:** máy vật lý hoặc máy ảo chạy dịch vụ.
- **Phần mềm server:** tiến trình Nginx hoặc tiến trình ứng dụng nhận yêu cầu.
- **Khối `server { ... }` của Nginx:** cấu hình một virtual server, thường tương ứng với một website hoặc nhóm tên miền.
- **Chỉ thị `server` trong khối `upstream`:** một địa chỉ backend mà Nginx có thể kết nối.

Không nên đồng nhất bốn nghĩa này. Một máy có thể chạy nhiều tiến trình, một tiến trình Nginx có thể phục vụ nhiều virtual host, và một nhóm upstream có thể chứa nhiều backend.

### Reverse proxy nằm ở đâu?

Ở mô hình **reverse proxy**, client công khai kết nối với Nginx và thường không biết địa chỉ nội bộ của backend. Nginx có thể quyết định chuyển yêu cầu đi đâu dựa trên tên miền, đường dẫn hoặc chính sách cấu hình. Điều này tạo một điểm vào chung để thực hiện TLS termination, kiểm soát truy cập, giới hạn yêu cầu, cache hoặc logging.

Một **forward proxy** cũng đứng giữa các bên nhưng thường đại diện cho phía client khi client muốn truy cập nhiều server đích. Phân biệt này giúp hiểu vì sao trong bài học, cụm “client của Nginx” thường chỉ trình duyệt, ứng dụng di động hoặc một proxy/CDN ở phía trước Nginx.

## 3. Upstream và downstream: hai hướng nhìn từ một proxy

### 3.1. Upstream

Trong ngữ cảnh reverse proxy, **upstream** là phía mà Nginx chuyển yêu cầu tới để xử lý. Đó có thể là ứng dụng HTTP, API, máy chủ gRPC hoặc một reverse proxy khác. Upstream không nhất thiết là một máy vật lý; một tên upstream có thể đại diện cho **nhóm nhiều backend**.

Nginx sử dụng từ `upstream` theo hai cách:

- **Khái niệm mạng:** backend nằm phía sau Nginx trong chuỗi xử lý yêu cầu.
- **Khối cấu hình `upstream name { ... }`:** định nghĩa nhóm backend để `proxy_pass`, hoặc các chỉ thị tương ứng như `grpc_pass`, có thể tham chiếu.

Ví dụ:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

Ở đây `app_backend` là **tên nhóm upstream**, còn hai dòng `server 127.0.0.1:...;` là các thành viên. Nginx mặc định sử dụng cơ chế phân phối vòng (round robin) khi nhóm có nhiều server, nếu không có cấu hình cân bằng tải khác. Backend phải thực sự lắng nghe ở các địa chỉ này; chỉ khai báo upstream không tự khởi chạy ứng dụng.

Cũng có thể proxy trực tiếp mà không đặt tên nhóm:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Trong ví dụ này, `127.0.0.1:3000` vẫn là upstream theo nghĩa kiến trúc, dù không có khối `upstream`. Khi `proxy_pass` không có phần URI sau host và cổng như hai ví dụ trên, Nginx chuyển tiếp URI yêu cầu theo quy tắc của proxy module; cách dùng dấu `/` sau địa chỉ trong `proxy_pass` có thể làm thay đổi phép ánh xạ đường dẫn và cần được xem xét riêng khi cấu hình `location`.

### 3.2. Downstream

**Downstream** là phía hướng về client nhận phản hồi từ proxy. Đối với Nginx trong ví dụ đầu, phía downstream là trình duyệt. Nếu phía trước Nginx có một CDN thì CDN mới là chặng downstream **trực tiếp** của Nginx; trình duyệt ở xa hơn trong cùng hướng.

~~~mermaid
flowchart LR
    U["Người dùng"] --> C["CDN"] --> N["Nginx"] --> A["Ứng dụng"]
~~~

| Thành phần đang quan sát | Upstream của thành phần đó | Downstream của thành phần đó |
| --- | --- | --- |
| CDN | Nginx (nguồn mà CDN tìm tới khi cần) | Trình duyệt người dùng |
| Nginx | Ứng dụng backend | CDN |
| Ứng dụng | Có thể là API/dịch vụ mà ứng dụng gọi tiếp | Nginx |

Từ “upstream” và “downstream” **phụ thuộc vào điểm quan sát**. Nginx là upstream của CDN, đồng thời CDN là downstream của Nginx. Đừng hiểu “upstream” là dữ liệu đi lên và “downstream” là dữ liệu đi xuống trong mọi gói tin: cả yêu cầu và phản hồi đều có thể đi theo những hướng ngược nhau trên cùng chuỗi proxy.

Trong đo đạc hiệu năng, người ta thường phân biệt:

- **Thời gian phản hồi upstream:** thời gian liên quan đến việc Nginx nhận phản hồi từ backend, chẳng hạn biến log `$upstream_response_time`.
- **Thời gian toàn bộ yêu cầu:** thời gian Nginx xử lý yêu cầu phía client, chẳng hạn biến `$request_time`.

Hai giá trị có thể khác nhau vì còn có mạng phía client, truyền dữ liệu, xử lý tại proxy và các yếu tố khác. Không thể kết luận backend chậm chỉ từ tổng thời gian phía client.

## 4. Origin: nguồn nội dung và cách tránh nhầm nghĩa

Trong kiến trúc HTTP và cache, **origin server** là server có thẩm quyền cung cấp nội dung của tài nguyên. Khi một lớp proxy hoặc CDN lưu bản sao, nó có thể trả phản hồi từ cache; lúc cần làm mới, nó tìm về nguồn origin.

Ví dụ: người dùng yêu cầu `/products/42` qua CDN → Nginx → ứng dụng. Nếu chính ứng dụng sở hữu dữ liệu và tạo phản hồi cho đường dẫn đó, ứng dụng là nguồn nội dung ở cuối chuỗi xử lý. Trong cấu hình của CDN, **Nginx cũng có thể được khai báo là “origin”** mà CDN kết nối tới, dù Nginx tiếp tục proxy tới ứng dụng. Bởi vậy, khi đọc tài liệu CDN, phải kiểm tra thuật ngữ “origin” đang chỉ máy được CDN cấu hình làm nguồn hay thành phần thực sự tạo nội dung.

Với tài nguyên tĩnh, Nginx tự đọc tệp trong `root` và trả phản hồi. Khi đó Nginx có thể trực tiếp đảm nhiệm vai trò origin server cho tài nguyên ấy.

Cần phân biệt **ba cách dùng từ “origin”**:

| Ngữ cảnh | “Origin” có nghĩa gì? | Ví dụ |
| --- | --- | --- |
| Origin server / CDN / cache | Máy chủ mà lớp trung gian lấy nội dung gốc hoặc nội dung có thẩm quyền. | Nginx hoặc backend được CDN gọi tới. |
| Web origin của trình duyệt | Bộ ba **scheme + hostname + port** để xác định cùng nguồn (same-origin). | `https://app.example.com:443` khác `http://app.example.com:80`. |
| Header HTTP `Origin` | Header cho biết web origin đã khởi tạo yêu cầu trong một số tình huống như CORS. | `Origin: https://shop.example.com`. |

`Origin` là header liên quan đến chính sách nguồn gốc trên web, **không phải địa chỉ upstream** và cũng không chứng minh backend nào đã tạo phản hồi. Header này không nên được dùng như bằng chứng xác thực danh tính client.

### Origin và cache

Giả sử Nginx hoặc CDN đã lưu bản sao ảnh `/images/logo.png`. Khi có cache hit, yêu cầu có thể được phục vụ ngay mà không truy cập ứng dụng hoặc máy nguồn. Khi cache miss hoặc cần xác thực lại, proxy tìm tới upstream/origin theo cấu hình. Vì thế:

- **Upstream** trả lời câu hỏi proxy *kết nối đi đâu*.
- **Origin server** trả lời câu hỏi *nguồn có thẩm quyền của tài nguyên là ai*.
- **Cache** trả lời câu hỏi *có thể dùng bản sao đã lưu thay vì liên hệ nguồn hay không*.

Ba khái niệm thường liên quan, nhưng không luôn là cùng một thực thể.

## 5. Virtual host: nhiều website trên cùng một Nginx

**Virtual host** (virtual server) là một website hoặc một nhóm tên miền được phục vụ qua cấu hình logic riêng. Một tiến trình Nginx có thể nghe cùng một IP/cổng và chọn cấu hình cho từng request dựa trên tên máy chủ.

Ví dụ hai tên miền cùng trỏ về một IP:

~~~text
app.example.com      -> 203.0.113.10
static.example.com   -> 203.0.113.10
~~~

Máy Nginx có thể phục vụ cả hai: tên đầu được proxy tới ứng dụng, tên thứ hai đọc tệp tĩnh. **DNS** giúp client tìm địa chỉ IP để kết nối; DNS tự nó **không lựa chọn** khối virtual host bên trong Nginx.

Một cấu hình minh họa tối giản trong ngữ cảnh `http`:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

# Virtual host 1: chuyển tiếp ứng dụng
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# Virtual host 2: Nginx trực tiếp phục vụ tệp tĩnh
server {
    listen 80;
    server_name static.example.com;

    root /srv/www/static;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

**Giả định của ví dụ:** cấu hình nằm bên trong `http { ... }` hoặc trong tệp được `http` nạp; có ứng dụng chạy ở cổng 3000/3001; thư mục `/srv/www/static` và quyền đọc phù hợp đã tồn tại. Ví dụ dùng HTTP cổng 80 để tập trung vào thuật ngữ; website công khai thường cần thêm cấu hình HTTPS, chứng chỉ và chuyển hướng thích hợp.

Cách Nginx xử lý yêu cầu:

1. Client phân giải tên miền rồi kết nối đến IP và cổng đã công bố.
2. Nginx nhận request trên một `listen` tương ứng.
3. Với HTTP/1.1, tên trong header `Host` được dùng để xác định virtual host; với HTTP/2 và HTTP/3, HTTP authority tương ứng thường được truyền qua pseudo-header `:authority`.
4. Nginx chọn khối `server` phù hợp với địa chỉ/cổng và tên máy chủ, sau đó đối chiếu `location` **bên trong khối `server` đã chọn**.
5. `app.example.com` có thể được chuyển tới `app_backend`; `static.example.com` được phục vụ từ filesystem.

Nếu không có tên khớp, Nginx dùng virtual server mặc định của địa chỉ/cổng `listen` đó (có thể khai báo tường minh bằng `default_server`). Tên miền không khớp **không tự động** tạo ra một virtual host mới.

### Virtual host, Host và TLS SNI có gì khác nhau?

Ba thành phần thường xuất hiện chung nhưng hoạt động ở những lớp khác nhau:

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| DNS (`A`/`AAAA`/`CNAME`) | Phân giải tên | Giúp client tìm đích kết nối; không quyết định `location`. |
| HTTP `Host` / `:authority` | Yêu cầu HTTP | Cho Nginx biết tên website HTTP được yêu cầu để chọn cấu hình phù hợp. |
| TLS **SNI** | Bước bắt tay TLS, trước khi đọc HTTP | Cho server biết tên máy chủ TLS client định truy cập, thường để chọn chứng chỉ và cấu hình TLS. |
| Nginx `server_name` | Cấu hình virtual server | Khai báo tên mà khối `server` này nhận. |
| Nginx `location` | Bên trong virtual server | Chọn cách xử lý đường dẫn sau khi ngữ cảnh virtual server đã được xác định. |

Với HTTPS, Nginx thường cần biết SNI để trình ra chứng chỉ thích hợp **trước** khi xử lý request HTTP. Vì thế cấu hình và kết quả có thể bất ngờ nếu SNI, tên trong HTTP request và chứng chỉ không nhất quán. Khi thử HTTPS bằng IP, hãy dùng công cụ cho phép đặt đúng tên máy chủ trong cả bắt tay TLS và HTTP; chỉ sửa header `Host` chưa chắc đủ.

### Phân biệt `server_name` với `upstream`

- `server_name app.example.com;` xác định **tên website phía client yêu cầu tới Nginx**.
- `proxy_pass http://app_backend;` xác định **đích phía sau Nginx**.
- `server 127.0.0.1:3000;` trong `upstream` là **một backend**, không phải một virtual host mới.
- `location /api/` quyết định **xử lý đường dẫn**, nằm bên trong virtual host đã chọn.

Nhiều virtual host có thể cùng trỏ tới một upstream, và một virtual host có thể dùng nhiều upstream cho các đường dẫn khác nhau.

## 6. Theo dõi một request từ đầu tới cuối

Xét request:

~~~http
GET /products/42 HTTP/1.1
Host: app.example.com
~~~

Giả sử bản ghi DNS cho `app.example.com` dẫn tới Nginx và hai backend đang hoạt động:

| Bước | Điều diễn ra | Tên gọi liên quan |
| --- | --- | --- |
| 1 | Trình duyệt tìm IP và kết nối Nginx. | Trình duyệt = client; Nginx = server của chặng này. |
| 2 | Nginx đọc tên website được yêu cầu. | Virtual host `app.example.com`. |
| 3 | Nginx so khớp `location /`, thấy `proxy_pass`. | Định tuyến request. |
| 4 | Nginx chọn một backend trong `app_backend` và gửi request. | Backend = upstream; Nginx = client của backend. |
| 5 | Backend xử lý dữ liệu, tạo phản hồi. | Backend có thể là origin server của tài nguyên động. |
| 6 | Nginx chuyển phản hồi về trình duyệt. | Trình duyệt nằm phía downstream của Nginx. |

Trong chuỗi có thêm CDN, CDN là server với trình duyệt nhưng là client đối với Nginx. Khi phân tích log hoặc vẽ sơ đồ, luôn ghi rõ **đang quan sát kết nối nào** để không gán sai vai trò.

### Các header chuyển tiếp thường gặp

Trong ví dụ cấu hình, Nginx gửi một số thông tin cho backend:

- `Host: app.example.com`: tên website mà backend cần biết để xử lý route, sinh URL hoặc áp dụng cấu hình phù hợp.
- `X-Real-IP`: địa chỉ IP của peer kết nối trực tiếp tới Nginx theo `$remote_addr`.
- `X-Forwarded-For`: danh sách địa chỉ được mở rộng theo chuỗi proxy, giúp truy vết địa chỉ phía client.
- `X-Forwarded-Proto`: scheme của kết nối mà Nginx nhận, thường là `http` hoặc `https`.

Các header `X-Forwarded-*` có thể do client hoặc proxy phía trước cung cấp. Khi dùng chúng để quyết định bảo mật, xác định client IP thực hoặc giới hạn truy cập, **chỉ tin các proxy đã cấu hình tin cậy** và cần xét toàn bộ chuỗi proxy. Nếu Nginx đứng sau CDN hoặc load balancer, `$remote_addr` mặc định thường là IP của chặng đó, không nhất thiết là IP người dùng cuối.

## 7. Thử nghiệm và đọc log để xác định đúng vai trò

Khi cấu hình tương tự ví dụ ở mục 5 đã được nạp trên máy cục bộ, có thể kiểm tra cú pháp và nạp lại:

~~~bash
nginx -t
nginx -s reload
~~~

Lệnh nạp lại chỉ thực hiện sau khi kiểm tra cú pháp thành công, với quyền và cách quản lý dịch vụ phù hợp môi trường chạy.

Dùng `curl --resolve` để mô phỏng DNS trỏ tên miền tới Nginx ở `127.0.0.1`. Cách này cho phép kiểm tra virtual host HTTP trên máy local mà không cần chỉnh DNS công khai:

~~~bash
curl -i --resolve app.example.com:80:127.0.0.1 \
  http://app.example.com/products/42

curl -i --resolve static.example.com:80:127.0.0.1 \
  http://static.example.com/
~~~

Lệnh đầu sẽ đi vào virtual host `app.example.com` và cố kết nối upstream `app_backend`. Lệnh thứ hai dùng virtual host `static.example.com` để tìm nội dung trong thư mục tĩnh. Phản hồi cụ thể phụ thuộc ứng dụng và các tệp thực tế đã có.

Một số biến của Nginx hữu ích khi đọc access log:

| Biến | Ý nghĩa khi quan sát |
| --- | --- |
| `$remote_addr` | IP của peer kết nối tới Nginx, trừ khi có cấu hình xử lý địa chỉ client qua proxy tin cậy. |
| `$host` | Tên host Nginx suy ra từ request hoặc cấu hình theo thứ tự ưu tiên của biến này. |
| `$server_name` | Tên server chính của virtual server đang xử lý request. |
| `$upstream_addr` | Địa chỉ backend đã được liên hệ, nếu có; có thể có nhiều địa chỉ khi có retry. |
| `$upstream_status` | Mã trạng thái nhận từ upstream, nếu có. |
| `$status` | Mã trạng thái mà Nginx trả cho client. |
| `$request_time` | Thời gian xử lý request được Nginx đo phía client. |
| `$upstream_response_time` | Thời gian liên quan đến phản hồi từ upstream. |

Ví dụ khai báo định dạng log ở ngữ cảnh `http`:

~~~nginx
log_format route_debug
    'client=$remote_addr host=$host server=$server_name '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';

access_log /var/log/nginx/route_debug.log route_debug;
~~~

Khi Nginx phục vụ tệp tĩnh trực tiếp, các biến upstream thường không có giá trị (thường hiển thị `-`). Khi request được proxy, `$upstream_addr` giúp xác định backend nào đã được liên hệ. Nếu request đi nhầm virtual host, so sánh tên miền client gửi với `server_name`, `listen` và cấu hình mặc định trước khi kiểm tra ứng dụng.

### Ba tình huống hay nhầm lẫn

**Tình huống A — Gõ IP vào trình duyệt nhưng thấy website khác.** Trình duyệt gửi tên host khác hoặc không có tên đã cấu hình; Nginx có thể chọn virtual host mặc định. Kiểm tra `Host`/`:authority`, `server_name`, `listen` và `default_server`.

**Tình huống B — Nginx trả `502 Bad Gateway`.** Đây thường là dấu hiệu Nginx gặp lỗi khi trao đổi với upstream, chẳng hạn backend không chạy, từ chối kết nối hoặc phát sinh lỗi giao thức. Kiểm tra endpoint trong `proxy_pass`/`upstream`, mạng kết nối, log lỗi Nginx và trạng thái backend. Mã 502 không tự chứng minh backend là “origin” duy nhất của hệ thống.

**Tình huống C — Backend ghi nhận IP của Nginx thay vì người dùng.** Kết nối backend được Nginx khởi tạo nên IP peer của backend thường là IP Nginx. Có thể chuyển thông tin qua header phù hợp, nhưng ứng dụng phải diễn giải header theo danh sách proxy đáng tin cậy.

## 8. Tự kiểm tra

1. Trong chuỗi `browser → CDN → Nginx → API`, Nginx là server của thành phần nào và client của thành phần nào?
2. Nếu `app.example.com` và `static.example.com` cùng trỏ tới một IP, Nginx dựa vào đâu để phục vụ nội dung khác nhau?
3. `upstream app_backend` có nhất thiết là một máy chủ hay một origin server duy nhất không?
4. Khi Nginx tự trả tệp `/logo.svg`, request đó có bắt buộc đi tới upstream không?
5. Vì sao khi thử virtual host HTTPS, chỉ thêm header `Host` đôi khi chưa đủ?

**Đáp án gợi ý:** (1) Nginx là server đối với CDN và client đối với API; (2) tổ hợp `listen`, tên host của HTTP request và cấu hình `server_name`, kèm SNI/chứng chỉ khi dùng HTTPS; (3) không, đó có thể là nhóm nhiều backend; (4) không, Nginx có thể trực tiếp là server phục vụ nội dung; (5) vì TLS SNI và lựa chọn chứng chỉ diễn ra trước khi Nginx xử lý HTTP.

Khi thiết kế hoặc xử lý sự cố một sơ đồ reverse proxy, hãy xác định **chặng kết nối đang xét**, **tên virtual host client yêu cầu**, **đích upstream Nginx gọi tới** và **nguồn tạo nội dung thực sự**. Bốn thông tin đó giúp dùng chính xác các thuật ngữ client, server, upstream, downstream, origin và virtual host trong hầu hết cấu hình Nginx.
