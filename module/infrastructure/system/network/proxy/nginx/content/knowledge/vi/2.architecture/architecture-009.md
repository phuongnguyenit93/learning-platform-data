# Những công việc Nginx thực hiện và những công việc thuộc ứng dụng phía sau

Trong một hệ thống web, Nginx thường xuất hiện ở phía trước các ứng dụng. Vì nhìn thấy gần như mọi HTTP request, Nginx có thể được dùng để giải quyết nhiều vấn đề như định tuyến, TLS, giới hạn lưu lượng, cân bằng tải và ghi log. Tuy nhiên, **nhận được request không có nghĩa là phải xử lý toàn bộ nghiệp vụ của request**. Phân định đúng trách nhiệm giữa Nginx và ứng dụng giúp cấu hình rõ ràng, giảm lỗi bảo mật và giữ hệ thống dễ phát triển.

Bài học thuộc phần **Kiến trúc** của module NETWORK_PROXY_NGINX, tập trung vào câu hỏi: việc nào phù hợp với **web server/reverse proxy Nginx**, việc nào nên nằm trong **backend**, và những việc nào hai tầng phải phối hợp? Đây là cơ sở cho các bài thực hành virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và xử lý sự cố trước backend.

## 1. Bắt đầu từ hai loại trách nhiệm

Giả sử hệ thống bán hàng có một giao diện web, hai bản sao API và cơ sở dữ liệu:

~~~mermaid
flowchart LR
    C["Trình duyệt<br/>HTTPS"] --> N["Nginx<br/>Điểm vào HTTP"]
    N -->|"Nội dung tĩnh"| F["HTML / CSS / JS / ảnh"]
    N -->|"Proxy /api/"| A["API instance A"]
    N -->|"Proxy /api/"| B["API instance B"]
    A -->|"Nghiệp vụ và truy vấn"| D[("Database")]
    B -->|"Nghiệp vụ và truy vấn"| D
    A -.-> K[("Cache / dịch vụ phụ trợ")]
    B -.-> K
~~~

Trong mô hình này, Nginx giải quyết câu hỏi **“request được tiếp nhận, bảo vệ ở biên và chuyển đi như thế nào?”**. Ứng dụng giải quyết câu hỏi **“request hợp lệ về mặt nghiệp vụ không, người dùng được phép làm gì và dữ liệu nào cần đọc hoặc thay đổi?”**. Cơ sở dữ liệu đảm nhiệm lưu trữ và truy vấn theo quyền được cấp.

Ví dụ, người dùng nhấn **Thanh toán**:

1. Nginx nhận HTTPS request POST /api/orders/42/pay, kiểm tra giới hạn kỹ thuật đã cấu hình và chuyển request đến một API instance.
2. Backend xác định người dùng, đối chiếu quyền với đơn hàng số 42, kiểm tra trạng thái đơn, giá tiền và quy tắc thanh toán.
3. Backend phối hợp với cơ sở dữ liệu và dịch vụ thanh toán, thực hiện các bước có kiểm soát giao dịch hoặc idempotency cần thiết.
4. Backend tạo kết quả nghiệp vụ; Nginx chuyển HTTP response trở lại trình duyệt và ghi số liệu phục vụ vận hành.

**Nginx không nên tự quyết định đơn hàng có được thanh toán hay không.** Ngược lại, ứng dụng thường không nên tự quản lý chứng chỉ TLS công khai hoặc tự cài thuật toán cân bằng tải cho các bản sao của chính nó nếu Nginx đã đảm nhận việc này.

## 2. Ma trận phân công trách nhiệm

Trong bảng dưới đây, **“chính”** là tầng thường sở hữu quyết định; **“phối hợp”** là tầng có thể bổ sung kiểm soát, không tự động được quyền thay tầng chính.

| Công việc | Nginx | Backend / thành phần khác | Ranh giới cần hiểu |
| --- | --- | --- | --- |
| Nhận HTTP(S) ở điểm vào | **Chính** khi Nginx là edge | Client, CDN/LB phía trước có thể tham gia | Vị trí kết thúc TLS tùy kiến trúc thực tế |
| Chọn virtual host theo tên miền | **Chính** | Ứng dụng có thể dùng Host để sinh URL | server_name phân tuyến theo tên miền, không nhận biết quyền nghiệp vụ |
| Định tuyến theo đường dẫn | **Chính** tại proxy | **Chính** với các API route bên trong ứng dụng | /api/ tới dịch vụ API; /api/orders/{id} thuộc router backend |
| Phục vụ tệp tĩnh | **Chính** nếu file nằm trên máy Nginx | Ứng dụng hoặc object storage cũng có thể phục vụ | File tĩnh không cần ứng dụng dựng phản hồi mỗi lần |
| Chọn upstream, phân phối tải | **Chính** khi dùng Nginx làm load balancer | Ứng dụng phải hỗ trợ chạy nhiều bản sao | Chia tải không đồng nghĩa chia sẻ session hoặc giao dịch |
| TLS/HTTPS | **Chính** tại chặng Nginx nhận TLS | Tầng trước/sau có thể dùng TLS riêng | TLS chặng client → Nginx không mã hóa mặc định chặng tiếp theo |
| Kiểm soát kích thước, tốc độ request | **Chính** ở biên theo cấu hình | Backend có thêm quota và quy tắc sản phẩm | Rate limit theo IP khác quota theo tài khoản |
| Xác minh danh tính | Có thể **hỗ trợ** bằng Basic Auth hoặc dịch vụ xác thực | **Chính** trong ứng dụng/hệ thống nhận dạng | Proxy từ chối sớm không đủ để xác nhận quyền đối với từng bản ghi |
| Phân quyền đơn hàng, tài khoản, vai trò | Không phù hợp làm nơi quyết định cuối | **Chính** ở backend | Quyền phụ thuộc người dùng, đối tượng và ngữ cảnh nghiệp vụ |
| Kiểm tra dữ liệu đầu vào | Kiểm tra giới hạn cú pháp/kích thước ở HTTP | **Chính** với schema và quy tắc nghiệp vụ | Nginx không biết đơn giá, tồn kho hoặc trạng thái đơn |
| SQL, transaction, ghi dữ liệu | Không phải nhiệm vụ reverse proxy | **Chính** ở backend + DB | Proxy không nên có thông tin đăng nhập DB nghiệp vụ |
| Cache HTTP response | Có thể **chính** khi bật proxy_cache và cấu hình phù hợp | Backend quyết định cacheability, invalidation; app cache có thể dùng Redis | Nội dung cá nhân hóa cần kiểm soát cache nghiêm ngặt |
| Nén phản hồi, một số header HTTP | **Chính hoặc phối hợp** | Backend thiết lập Content-Type và ý nghĩa dữ liệu | Tránh cả hai tầng cùng thay đổi header thiếu nhất quán |
| WebSocket hoặc gRPC proxy | **Chính** trong chuyển tiếp giao thức | Backend triển khai thông điệp và nghiệp vụ | Cần cấu hình Upgrade hoặc grpc_pass phù hợp |
| Logging, metrics, tracing | **Chính** với số liệu ở proxy | **Chính** với sự kiện nghiệp vụ, DB và tracing xuyên dịch vụ | Cần request ID để nối hai góc nhìn |
| Đảm bảo giao dịch không xử lý hai lần | Không thể bảo đảm chỉ bằng cân bằng tải/retry | **Chính** tại backend và hệ thống dữ liệu | POST thanh toán cần idempotency ở tầng nghiệp vụ |
| Kiểm tra sức khỏe dịch vụ | Có thể hỗ trợ chọn upstream dựa trên tín hiệu kết nối/lỗi | Backend cung cấp endpoint health/readiness có ý nghĩa | Khai báo upstream không đồng nghĩa tự có active health check |

Từ bảng trên, có thể rút ra một tiêu chí thiết kế: **quy tắc phụ thuộc giao thức, kết nối hoặc tài nguyên ở biên** thường phù hợp với Nginx; **quy tắc phụ thuộc người dùng, dữ liệu và mục đích sử dụng** thường thuộc backend. Có những trách nhiệm dùng chung như bảo mật, cache và quan sát hệ thống, vì chúng cần cả hai tầng.

## 3. Nginx thực hiện những công việc cụ thể nào?

### 3.1. Đón kết nối và đưa request đến đúng dịch vụ

Nginx có thể lắng nghe cổng 80 và 443, xử lý HTTP/HTTPS và phân biệt các tên miền bằng server block. Trong một server block, Nginx chọn location dựa trên URI và các quy tắc match của Nginx. Kết quả có thể là:

- Trả trực tiếp file /assets/app.js từ ổ đĩa.
- Chuyển /api/users đến nhóm API.
- Chuyển /images/ đến một dịch vụ ảnh khác.
- Trả lỗi 404 hoặc 403 theo chính sách proxy.

Nginx chọn đích dựa trên thông tin mà nó có ở tầng giao thức. **Backend vẫn có router của riêng mình**: cùng một location /api/ của Nginx có thể chuyển hàng trăm route như GET /api/orders và POST /api/orders đến backend; ứng dụng quyết định route nào hợp lệ và cần thực hiện điều gì.

Nginx cũng có thể sử dụng rewrite hoặc redirect, nhưng cần phân biệt: **redirect** trả mã 3xx để trình duyệt tạo request mới; **proxy_pass** chuyển request ở phía máy chủ mà địa chỉ URL trên trình duyệt thường không thay đổi.

### 3.2. Quản lý kết nối đến upstream và cân bằng tải

Nhóm upstream cho phép một tên logic trỏ tới nhiều bản sao của cùng dịch vụ. Nginx có thể phân phối request theo round-robin mặc định hoặc các phương pháp được cấu hình khác. Điều đó giúp dùng tài nguyên hiệu quả và hỗ trợ tiếp tục phục vụ khi một backend gặp vấn đề.

Tuy nhiên:

- Nếu toàn bộ backend cùng sử dụng một database đang lỗi, tăng số backend không sửa được lỗi database.
- Nếu backend lưu session trong RAM của từng instance, request đi vào instance khác có thể mất trạng thái. Cần thiết kế session dùng chung, token phù hợp hoặc cơ chế nhất quán tương ứng.
- Nếu Nginx là điểm vào duy nhất, nó cũng có thể là điểm lỗi đơn. Muốn sẵn sàng cao phải thiết kế cả tầng proxy, mạng và dữ liệu.
- Thử lại một request có tác dụng phụ không kiểm soát có thể khiến nghiệp vụ bị thực hiện hơn một lần. Cơ chế idempotency phải nằm ở backend/dữ liệu.

Với bản Nginx thông dụng, tham số như max_fails và fail_timeout hỗ trợ phát hiện lỗi upstream một cách thụ động qua những lần giao tiếp. Không được mặc định có active health check ở /health chỉ nhờ định nghĩa upstream; tính năng kiểm tra chủ động phụ thuộc phiên bản/sản phẩm hoặc giải pháp bổ sung.

### 3.3. Bảo vệ và tối ưu tầng HTTP

Nginx có thể đặt giới hạn kích thước body, timeout, số lượng yêu cầu trong một khoảng thời gian, chính sách truy cập theo địa chỉ và cách xử lý kết nối. Nó cũng có thể nén response, đệm dữ liệu và cache response nếu được bật. Các cơ chế này bảo vệ tài nguyên ở biên và giảm áp lực backend.

Giới hạn **10 request/giây/IP** tại Nginx không thay thế giới hạn **100 lần gửi mã xác minh/tài khoản/ngày** của sản phẩm. Kẻ tấn công có thể thay đổi IP; người dùng hợp lệ cũng có thể chia sẻ cùng IP sau NAT. Backend phải quản lý quota, khóa tài khoản và chống lạm dụng theo danh tính hoặc hành vi nghiệp vụ.

Nginx không mặc định là một hệ thống WAF đầy đủ chỉ vì nó đứng ở biên. Khả năng phát hiện và chặn các dạng tấn công HTTP nâng cao phụ thuộc mô-đun, dịch vụ WAF hoặc tầng bảo vệ khác. Đối với dữ liệu người dùng, backend vẫn phải kiểm tra và mã hóa/escape đầu ra đúng ngữ cảnh.

### 3.4. Ghi nhận tình trạng trao đổi HTTP

Nginx quan sát request đến lúc nào, URI, status, upstream nào được liên hệ, thời gian proxy xử lý và lỗi mạng hoặc giao thức. Đây là góc nhìn quan trọng để xác định request đang bị chặn ở tầng proxy hay mắc kẹt tại backend.

Nginx **không tự biết** một truy vấn SQL đã dùng chỉ mục nào, có bao nhiêu hàng tồn kho đã trừ hoặc đơn hàng có bị từ chối do hết hạn khuyến mãi hay không. Những sự kiện này cần log, metric và tracing từ backend, DB hoặc dịch vụ tương ứng.

## 4. Ứng dụng phía sau phải chịu trách nhiệm gì?

### 4.1. Xác thực và phân quyền theo tài nguyên

Backend cần kiểm tra ai đang gọi API, session/token có hợp lệ không và người dùng có quyền thao tác lên **đúng tài nguyên** hay không. Ví dụ:

~~~text
GET /api/orders/42

Nginx:  Chuyển request tới API, áp dụng giới hạn HTTP.
Backend: Người gọi là ai? Đơn 42 thuộc ai?
         Trạng thái đơn có cho phép xem?
         Trường dữ liệu nào được trả về?
Database: Trả dữ liệu cho truy vấn được backend thực hiện.
~~~

Nginx có thể chặn IP, yêu cầu Basic Auth cho một trang quản trị hoặc gọi một dịch vụ xác thực qua auth_request khi đã cấu hình. Nhưng quyết định **“người A có được xem đơn hàng của người B không?”** phải được bảo đảm tại nơi hiểu dữ liệu và quyền sở hữu, thường là backend. Dù có gateway xác thực ở phía trước, backend vẫn cần mô hình tin cậy và kiểm soát quyền rõ ràng.

### 4.2. Xử lý quy tắc nghiệp vụ và tính nhất quán

Các việc như tính tổng tiền, kiểm tra tồn kho, xác nhận thanh toán, cấp quyền truy cập, ghi sự kiện hoặc đảm bảo không tạo hai đơn trùng nhau đòi hỏi hiểu trạng thái hệ thống. Backend chịu trách nhiệm:

1. Kiểm tra schema và các điều kiện nghiệp vụ.
2. Thực hiện thao tác trên DB/dịch vụ với quyền phù hợp.
3. Kiểm soát transaction, xử lý lỗi, retry và idempotency ở cấp nghiệp vụ.
4. Chọn HTTP status có ý nghĩa (400, 401, 403, 404, 409, 422, 500...) cùng response body hợp lý.
5. Ghi sự kiện phục vụ audit nghiệp vụ, truy vết và xử lý sự cố.

Ví dụ Nginx không nên được giao logic “giảm 10% đơn hàng trên 2 triệu đồng” bằng các biểu thức rewrite phức tạp. Khi chương trình đổi điều kiện khuyến mãi hoặc cần đảm bảo tính nhất quán với DB, quy tắc này phải được kiểm thử và triển khai cùng hệ thống nghiệp vụ.

### 4.3. Quản lý dữ liệu và bí mật nghiệp vụ

Thông thường backend có cấu hình truy cập database, cơ chế cấp quyền tối thiểu, kiểm soát pool kết nối, quản lý transaction và logic truy vấn. Nginx nhận request HTTP nhưng **không cần** giữ mật khẩu database cho chức năng API. Việc client được đi qua Nginx cũng không phải lý do để backend tin mọi dữ liệu do client gửi lên.

Tài nguyên được bảo vệ theo nhiều lớp: Nginx giới hạn điểm vào; backend thực hiện kiểm tra danh tính và quyền; database áp dụng quyền dữ liệu và các ràng buộc lưu trữ. Các lớp bổ sung cho nhau, vì một lỗi cấu hình tại proxy không nên làm toàn bộ dữ liệu trở nên công khai.

## 5. Ví dụ cấu hình: nhìn thấy ranh giới ngay trong file Nginx

Giả sử giao diện nằm tại /srv/shop-ui, API chạy trên hai máy nội bộ và Nginx là điểm kết thúc TLS của tên miền shop.example.test. Đoạn sau thuộc ngữ cảnh **http** của cấu hình Nginx; các IP, thư mục và chứng chỉ là ví dụ, cần thay theo hệ thống thực tế.

~~~nginx
# Cấu hình trong http { ... }
upstream shop_api {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;
limit_req_status 429;

log_format edge '$remote_addr "$request" status=$status '
                'request_time=$request_time upstream=$upstream_addr '
                'upstream_status=$upstream_status '
                'upstream_time=$upstream_response_time request_id=$request_id';

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop.crt;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;
    index index.html;
    access_log /var/log/nginx/shop-access.log edge;

    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    location /api/ {
        limit_req zone=api_per_ip burst=20 nodelay;
        client_max_body_size 2m;

        proxy_pass http://shop_api;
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

**Các dòng thể hiện trách nhiệm của Nginx:**

- **listen, server_name, ssl_certificate:** xác định điểm vào và TLS.
- **location /assets/** và **try_files:** quyết định file tĩnh có được trả trực tiếp.
- **location /api/** và **proxy_pass:** đưa request API tới backend, giữ nguyên đường dẫn trong trường hợp proxy_pass không có phần URI.
- **upstream shop_api:** xác định nhóm backend và phân phối request.
- **limit_req, client_max_body_size:** giới hạn lượng request và kích thước body ở biên.
- **proxy_set_header:** chuyển thông tin ngữ cảnh sang backend. Ứng dụng phải biết header nào được tin.
- **proxy_*_timeout, access_log:** quy định cách chờ upstream và theo dõi hoạt động proxy.

**Những gì không có trong cấu hình:** kiểm tra người dùng có quyền xem đơn nào, giá bán, tồn kho, khấu trừ coupon, ghi transaction hay quản lý trạng thái thanh toán. Chúng thuộc các API handler, service và tầng dữ liệu phía sau.

### Một chi tiết cấu hình có thể làm hỏng API

Trong prefix location /api/ cơ bản, hai cách viết có hệ quả khác nhau:

~~~nginx
location /api/ {
    proxy_pass http://shop_api;
}
# Request /api/orders/42 -> backend nhận /api/orders/42

location /api/ {
    proxy_pass http://shop_api/;
}
# Request /api/orders/42 -> backend nhận /orders/42
~~~

Thêm phần URI **/** vào proxy_pass khiến Nginx thay phần tiền tố /api/ đã khớp bằng /. Nếu ứng dụng chỉ đăng ký route /api/orders/42, cấu hình thứ hai có thể gây 404 mặc dù backend khỏe mạnh. Quy tắc thay URI có ngoại lệ trong các trường hợp regex location, rewrite hoặc URI dùng biến; không suy rộng ví dụ này cho mọi kiểu location.

### Đừng bỏ qua giả định về môi trường

Ví dụ trên dùng HTTPS từ client đến Nginx và HTTP nội bộ đến backend; nếu môi trường yêu cầu mã hóa chặng sau, phải cấu hình HTTPS tới upstream và kiểm tra chứng chỉ theo chính sách. Giới hạn theo $binary_remote_addr là địa chỉ peer mà Nginx nhìn thấy: khi đặt sau CDN/load balancer, đó có thể là IP của proxy phía trước, không phải người dùng cuối. Khi dùng địa chỉ thật từ header, chỉ nên tin các proxy đã được xác định và cấu hình tin cậy, không nhận bừa địa chỉ do client khai báo.

Các timeout trên áp dụng cho những giai đoạn giao tiếp upstream; chúng không phải một thời hạn tuyệt đối cho toàn bộ giao dịch. Thông số giới hạn, thuật toán chia tải và số lượng backend cần được đo lường và thiết kế theo yêu cầu thật.

## 6. Ba vùng giao thoa dễ phân công nhầm

### 6.1. Xác thực ở proxy và phân quyền trong ứng dụng

Một hệ thống có thể yêu cầu Nginx chỉ cho phép truy cập /admin/ từ mạng nội bộ, đặt Basic Auth hoặc dùng một dịch vụ kiểm tra đăng nhập. Đây là **hàng rào ở điểm vào**. Sau đó, backend vẫn cần kiểm tra tài khoản nào được đọc dữ liệu nhân sự, đơn hàng hoặc thao tác quản trị.

Ví dụ cùng một user đăng nhập thành công nhưng chỉ có quyền xem đơn 42. Nginx không thể suy ra người đó được xem đơn 43 chỉ vì cả hai đường dẫn cùng bắt đầu bằng /api/orders/. Quyền theo tài nguyên là một quyết định nghiệp vụ cần dữ liệu và ngữ cảnh.

Nếu Nginx tạo hoặc chuyển các header nhận dạng như X-User-ID từ một dịch vụ xác thực, backend cần tin chúng **chỉ khi request chắc chắn đi qua tầng proxy đáng tin cậy**. Không nên cho client internet truy cập thẳng backend rồi tự điền header để giả danh người dùng.

### 6.2. Rate limit ở biên và quota theo tài khoản

Nginx rất phù hợp với các chính sách giới hạn kỹ thuật, ví dụ một số request/giây/IP hoặc giới hạn số kết nối. Backend phù hợp hơn với quy tắc như “một tài khoản tạo tối đa ba báo cáo đang chạy” hoặc “một số điện thoại nhận tối đa năm OTP trong một khoảng thời gian”.

| Tình huống | Xử lý tại Nginx | Xử lý tại ứng dụng |
| --- | --- | --- |
| Client gửi 1.000 request/giây tới API | Giới hạn tốc độ/đệm và từ chối sớm theo policy | Có thể ghi dấu hiệu lạm dụng, bảo vệ tài nguyên nhạy cảm |
| Một tài khoản liên tục yêu cầu gửi OTP qua nhiều IP | Có thể giảm lưu lượng theo IP nhưng chưa đủ | Quota theo tài khoản, số điện thoại, khoảng thời gian và rủi ro |
| Người dùng upload file quá lớn | client_max_body_size chặn trước theo cấu hình | Kiểm tra loại file, quyền tải lên, nội dung và giới hạn nghiệp vụ |
| Nhiều khách hàng cùng chung NAT | Giới hạn IP có thể ảnh hưởng lẫn nhau | Quota theo danh tính và loại gói dịch vụ |

Trong cấu hình minh họa, **limit_req_status 429** chọn HTTP 429 cho request bị giới hạn; nếu không đặt, mã phản hồi mặc định của limit_req có thể khác. 429 chỉ nói request bị giới hạn theo cấu hình, không khẳng định người dùng đã vi phạm quota sản phẩm.

### 6.3. Cache ở reverse proxy và cache trong ứng dụng

Hai loại cache hoạt động ở các mức ngữ nghĩa khác nhau:

- **Nginx proxy cache** có thể lưu HTTP response theo khóa, thời gian và chính sách đã cấu hình, giúp trả dữ liệu mà không phải gọi backend cho mỗi lần truy cập.
- **Cache ứng dụng** có thể lưu đối tượng, kết quả truy vấn, trạng thái phiên hoặc dữ liệu được tính toán, thường qua hệ thống như Redis.

Backend hiểu dữ liệu nào được phép lưu và khi nào cần vô hiệu hóa: trang công khai có thể cache trong thời gian dài, nhưng thông tin tài khoản, lịch sử mua hàng hoặc phản hồi chứa cookie/authorization cần được xử lý cẩn trọng. Không bật cache chia sẻ cho endpoint cá nhân hóa chỉ vì muốn giảm tải.

Nginx chỉ lưu cache khi có cấu hình và điều kiện cache thích hợp. Không được mặc định rằng mọi request GET đều được cache hay mọi header từ backend đều có cùng tác dụng với mọi cấu hình.

## 7. WebSocket, gRPC và kết nối kéo dài: ai làm phần nào?

Với REST API thông thường, một request dẫn đến một response trong một khoảng thời gian tương đối ngắn. Các giao thức khác làm thay đổi cách Nginx chuyển tiếp nhưng không thay đổi nơi thực thi nghiệp vụ.

| Loại lưu lượng | Việc Nginx cần làm | Việc backend cần làm |
| --- | --- | --- |
| HTTP API | Chuyển request/response, chọn upstream, giới hạn và timeout | Xử lý API route, dữ liệu, quyền và logic |
| WebSocket | Chuyển HTTP Upgrade/Connection phù hợp, duy trì proxy hai chiều và timeout thích hợp | Quản lý kết nối, phòng chat, xác thực phiên, sự kiện/thông điệp |
| gRPC | Dùng cấu hình chuyển tiếp gRPC phù hợp, ví dụ grpc_pass, cùng điều kiện HTTP/2 | Định nghĩa service/method, xử lý RPC và thông điệp |
| Streaming/Server-Sent Events | Xem xét buffering và thời gian chờ để không giữ dữ liệu quá lâu | Tạo sự kiện liên tục, quản lý client bị ngắt kết nối |
| File lớn | Kiểm soát kích thước, đệm dữ liệu, timeout và truyền tải | Xác nhận quyền, kiểm tra loại file và quy trình lưu trữ |

WebSocket có quá trình bắt tay bằng HTTP rồi chuyển sang kênh hai chiều; Nginx phải chuyển đúng header liên quan đến Upgrade. gRPC dùng cơ chế chuyển tiếp riêng của Nginx trên nền HTTP/2 phù hợp. Không thể suy ra rằng cấu hình proxy_pass dành cho HTTP API thông thường đủ cho mọi loại giao thức.

Ứng dụng vẫn là nơi phát ra thông điệp WebSocket, xử lý RPC và bảo đảm tính hợp lệ của dữ liệu. Nginx chỉ là tầng chuyển tiếp và thực thi những chính sách liên quan tới giao thức/kết nối đã được cấu hình.

## 8. Chẩn đoán: lỗi thuộc Nginx, backend hay DB?

Khi xảy ra lỗi, muốn xác định đúng người chịu trách nhiệm sửa, cần phân biệt **nơi nhìn thấy lỗi** với **nơi sinh ra nguyên nhân**. Một 504 xuất hiện trên trang Nginx có thể bắt nguồn từ ứng dụng đang chờ query database, còn 404 có thể được tạo bởi chính Nginx hoặc backend.

| Biểu hiện | Các khả năng chính | Kiểm tra |
| --- | --- | --- |
| Không truy cập được HTTPS | DNS, firewall, certificate, cổng/TLS endpoint | DNS, kết nối đến điểm vào, chứng chỉ, error log Nginx |
| File JS/CSS bị 404, API vẫn hoạt động | Sai root/alias/try_files hoặc file chưa deploy | Cấu hình location tĩnh, đường dẫn file và access log |
| API 404 nhưng gọi thẳng backend thành công | Sai location, rewrite hoặc dấu / của proxy_pass | URI backend thực nhận, log proxy và log router backend |
| **502 Bad Gateway** | Kết nối upstream bị từ chối, upstream đóng kết nối sớm hoặc gửi phản hồi không hợp lệ | Error log Nginx, địa chỉ/cổng, tiến trình backend, mạng |
| **504 Gateway Timeout** | Nginx chờ upstream quá giới hạn; backend có thể bị chậm do DB/dịch vụ khác | Thời gian upstream, log backend, truy vấn DB |
| **413** khi upload | Body vượt giới hạn ở proxy hoặc tầng trước | client_max_body_size, giới hạn của CDN/LB và backend |
| **429** trên một số request | Chính sách rate limit tại proxy hoặc ứng dụng | Log Nginx, policy và quota |
| API trả 403 cho một đơn hàng cụ thể | Backend từ chối quyền theo dữ liệu hoặc Nginx có rule chặn | Xem status do upstream trả, logic phân quyền và rule proxy |
| User bị “đăng xuất ngẫu nhiên” sau mở rộng backend | Session lưu cục bộ ở instance, cookie hoặc cấu hình reverse proxy sai | Kiến trúc session, cookie, Host/scheme, log instance |
| WebSocket thường xuyên ngắt | Upgrade header, timeout, proxy trung gian hoặc backend đóng kết nối | Handshake, proxy_read_timeout, sự kiện ở backend |

**Ví dụ đối chiếu log:** Nginx ghi status=502, upstream=10.0.1.11:8080 và upstream_status trống hoặc thất bại. Điều này hướng điều tra về kết nối hoặc phản hồi upstream. Nếu status=404 và upstream_status=404, backend có thể đã trả 404; cần kiểm tra đường dẫn backend nhận và quy tắc API. Để kết luận chính xác phải xem cả access log, error log và log backend.

Với yêu cầu nhạy cảm, không nên ghi toàn bộ Authorization, cookie, body hoặc dữ liệu cá nhân vào access log. Log tầng proxy cần đủ thông tin vận hành nhưng phải tuân thủ chính sách bảo vệ dữ liệu của hệ thống.

### Dùng request ID để nối hai tầng

Một cách thực dụng là Nginx tạo request ID và gửi xuống backend bằng header:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Backend ghi ID đó cùng log xử lý và có thể truyền tiếp cho các dịch vụ khác. Khi người dùng báo lỗi, có thể lần theo:

~~~text
Nginx access log:
request_id=abc123 status=504 upstream=10.0.1.12:8080

Backend application log:
request_id=abc123 action=GET_/api/reports state=waiting_for_db

Database metrics:
Thời gian truy vấn tăng, connection pool đang chờ
~~~

Các dòng trên là dữ liệu mô phỏng để diễn giải cách điều tra. Bản thân Nginx không thể tự xác định câu SQL nào đang chậm; backend cần chủ động ghi dấu và liên kết trace. Trong hệ thống có nhiều lớp proxy, nên thống nhất quy tắc sinh, bảo vệ và truyền request ID để tránh trùng lặp hoặc tin dữ liệu do client giả mạo.

## 9. Quy trình quyết định nên đặt một chức năng ở đâu

Khi nhận yêu cầu bổ sung tính năng, hãy lần lượt hỏi:

1. **Tính năng có cần hiểu dữ liệu nghiệp vụ không?** Nếu cần thông tin về quyền sở hữu đơn hàng, tiền, tồn kho, trạng thái giao dịch hoặc điều kiện sản phẩm, đặt quyết định tại backend.
2. **Tính năng có chủ yếu liên quan đến kết nối, tên miền, đường dẫn hoặc giao thức không?** Định tuyến, TLS termination, timeout và chuyển tiếp upstream là công việc tự nhiên của Nginx.
3. **Đặt tại Nginx có đủ thông tin và bảo đảm không tạo rủi ro không?** Chặn IP hợp lý tại edge; nhưng chống spam OTP theo người dùng cần backend/identity service.
4. **Nếu dùng cả hai tầng, nguồn quyết định cuối cùng nằm ở đâu?** Nginx có thể trả lỗi sớm vì giới hạn kỹ thuật; backend là nguồn quyết định nghiệp vụ và phân quyền từng đối tượng.
5. **Lỗi sẽ được theo dõi và kiểm thử thế nào?** Mỗi tầng cần log/metric, request ID và bài kiểm tra phù hợp; kiểm thử API nghiệp vụ không thể thay bằng một lệnh kiểm tra cú pháp Nginx.

### Những sai lầm thiết kế thường gặp

**Sai lầm 1 — Cho rằng “đã dùng HTTPS” là đủ cho mọi chặng.** HTTPS từ trình duyệt đến Nginx chỉ bảo vệ chặng ấy. Nếu đường mạng giữa Nginx và backend không được tin cậy, cần TLS hoặc cơ chế bảo vệ phù hợp ở chặng tiếp theo. Tương tự, kết nối backend → DB cần chính sách riêng.

**Sai lầm 2 — Tin mọi X-Forwarded-For hoặc X-User-ID.** Những header này có thể được client gửi vào. Chỉ tin header nhận dạng khi đã xác lập chuỗi proxy đáng tin cậy, kiểm soát đường kết nối trực tiếp tới backend và xác định thành phần nào được phép ghi đè header.

**Sai lầm 3 — Đưa quy tắc sản phẩm vào các location và rewrite.** Một nhánh /api/ phù hợp để định tuyến; điều kiện “người dùng VIP được hoàn tiền tối đa bao nhiêu” phải nằm tại backend vì phụ thuộc quyền, trạng thái và dữ liệu.

**Sai lầm 4 — Chỉ tăng timeout khi backend chậm.** Việc tăng proxy_read_timeout có thể làm request chờ lâu hơn nhưng không giải quyết truy vấn chậm hoặc cạn kết nối DB. Cần đo thời gian ở từng chặng.

**Sai lầm 5 — Bật cache tại proxy cho tất cả phản hồi.** Cache phản hồi có thông tin phiên, đơn hàng hoặc quyền riêng tư không đúng quy tắc có thể làm lộ dữ liệu. Backend phải thể hiện rõ chính sách cache, còn Nginx phải tuân thủ cấu hình an toàn.

**Sai lầm 6 — Cho rằng cân bằng tải đảm bảo nghiệp vụ an toàn khi retry.** Dù upstream có nhiều bản sao, hai lần xử lý POST thanh toán có thể gây hậu quả nghiêm trọng nếu ứng dụng không có idempotency hoặc ràng buộc dữ liệu thích hợp.

## 10. Thực hành phân công trách nhiệm

### Tình huống A — Bảo vệ API đặt hàng

Yêu cầu: giảm request ồ ạt từ một địa chỉ IP, chỉ cho khách hàng xem đơn của chính họ, và đảm bảo thao tác thanh toán không bị thực hiện hai lần.

**Phân công:** Nginx giới hạn lưu lượng ở tầng HTTP; backend xác thực người dùng và kiểm tra chủ đơn; backend và DB thực hiện idempotency và tính nhất quán thanh toán. Nếu có CDN/WAF, các cơ chế đó hỗ trợ thêm ở điểm vào trước Nginx.

### Tình huống B — Phục vụ trang giao diện và API

Yêu cầu: /assets/ lấy file từ máy web, /api/ đi tới nhóm backend, đường dẫn giao diện /orders/42 phục vụ ứng dụng SPA.

**Phân công:** Nginx chọn location, phục vụ file và fallback tới index.html. JavaScript trong trình duyệt điều hướng màn hình; API backend quyết định dữ liệu đơn hàng nào được trả. Nginx không xác định người dùng có quyền xem đơn chỉ dựa vào /orders/42 trên giao diện.

### Tình huống C — Gỡ lỗi 504 khi tạo báo cáo

Yêu cầu: sau 30 giây, người dùng nhận lỗi 504 dù ứng dụng vẫn hoạt động với các API khác.

**Phân công điều tra:** kiểm tra log/timeout upstream tại Nginx để biết thời điểm chờ; backend cung cấp log thời gian chạy báo cáo; DB cho biết query, lock và connection pool. Sau khi xác định nguyên nhân mới quyết định tối ưu query, đưa công việc sang hàng đợi bất đồng bộ hoặc thay timeout phù hợp.

### Tình huống D — Chat trực tuyến bằng WebSocket

Yêu cầu: trình duyệt duy trì kết nối chat và gửi tin nhắn theo thời gian thực.

**Phân công:** Nginx chuyển tiếp handshake Upgrade và kết nối dài tới service chat, cấu hình timeout thích hợp; service chat xác thực người tham gia, phân quyền phòng, xử lý gửi nhận tin, lịch sử và trạng thái kết nối. Nếu triển khai nhiều bản sao chat, kiến trúc backend cần cơ chế chia sẻ sự kiện/trạng thái giữa các bản sao.

### Câu hỏi tự đánh giá

1. Nginx có thể chặn POST /api/orders vì body quá lớn. Vậy ai quyết định đơn hàng có vượt hạn mức mua hàng của tài khoản hay không, và vì sao?
2. Một API trả 404 qua Nginx nhưng thành công khi gọi trực tiếp. Cần so sánh những thông tin nào trước khi sửa router backend?
3. Đặt limit theo IP có đủ để ngăn một tài khoản spam OTP qua nhiều mạng khác nhau không? Thành phần nào cần giữ quota theo danh tính?
4. Vì sao HTTPS ở tầng Nginx không tự động bảo vệ kết nối tới database?
5. Khi một upstream trả 502, có thể kết luận toàn bộ backend bị lỗi hay chưa? Cần quan sát log và điểm kết nối nào?
6. Tại sao proxy cache và cache Redis của ứng dụng cần hai chính sách lưu trữ khác nhau?
7. Khi thêm một bản sao backend, ứng dụng phải bảo đảm những tính chất gì về session, idempotency và truy cập dữ liệu?

Khi thiết kế hoặc chẩn đoán hệ thống Nginx, hãy xác định cụ thể **ai nhận kết nối, ai chọn dịch vụ, ai xác minh quyền trên dữ liệu, ai ghi dữ liệu và ai ghi log của từng bước**. Cách phân chia này cho phép Nginx làm tốt nhiệm vụ web server/reverse proxy và giúp backend giữ các quyết định nghiệp vụ ở đúng nơi có đủ thông tin.
