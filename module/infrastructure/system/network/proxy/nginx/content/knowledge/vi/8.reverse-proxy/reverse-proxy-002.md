# Định nghĩa upstream có tên và tái sử dụng trong nhiều location

## 1. Bài toán: nhiều đường dẫn cùng dùng một nhóm backend

Một dịch vụ API ban đầu chạy trên một máy ở `10.20.0.11:8080`. Người vận hành cấu hình Nginx:

~~~nginx
location /api/v1/ {
    proxy_pass http://10.20.0.11:8080;
}

location /api/v2/ {
    proxy_pass http://10.20.0.11:8080;
}
~~~

Cấu hình này có thể đáp ứng yêu cầu đơn giản, nhưng khi triển khai thêm backend `10.20.0.12:8080`, ta phải sửa nhiều vị trí, dễ bỏ sót đường dẫn hoặc áp dụng cách cân bằng tải khác nhau. Khi các backend có vai trò tương đương, Nginx cho phép **định nghĩa một nhóm đích với tên ổn định**, sau đó nhiều `location` cùng tham chiếu đến tên đó.

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 8080;
    server_name app.example.test;

    location /api/v1/ {
        proxy_pass http://api_pool;
    }

    location /api/v2/ {
        proxy_pass http://api_pool;
    }
}
~~~

**Lưu ý vị trí:** ví dụ trên là đoạn cấu hình nằm bên trong context `http`. Nếu đặt vào file `conf.d/*.conf` được include sẵn trong `http { ... }`, không viết thêm một khối `http` lồng bên trong. Tên `api_pool` là tên logic do người cấu hình chọn, **không bắt buộc là tên miền DNS**.

Nhờ đó, muốn thêm backend hoặc thay thuật toán chọn đích, ta tập trung thay đổi ở `upstream api_pool`. Mỗi `location` vẫn quyết định riêng đường dẫn nào được nhận, có cần bỏ tiền tố URI, thời gian chờ bao lâu và những header hay chính sách truy cập nào áp dụng.

Trong module **NETWORK_PROXY_NGINX**, kỹ năng này kết nối cấu hình virtual host và location với reverse proxy, cân bằng tải, TLS/HTTPS, cache, WebSocket, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:** sau bài này, người học có thể:

1. Khai báo và tham chiếu HTTP upstream có tên đúng context.
2. Tái sử dụng một nhóm backend ở nhiều `location` và nhiều virtual host mà vẫn giữ các chính sách theo tuyến độc lập.
3. Dự đoán backend nhận URI nào khi `proxy_pass` có hoặc không có phần URI.
4. Hiểu quan hệ giữa upstream, thuật toán cân bằng tải, keepalive, retry và khả năng sẵn sàng.
5. Kiểm tra backend thực nhận request nào bằng `nginx -t`, `curl`, access/error log và các biến upstream.

## 2. Ba lớp cần tách biệt

| Lớp | Khai báo chính | Trả lời câu hỏi |
| --- | --- | --- |
| **Virtual host** | HTTP `server`, `listen`, `server_name` | Client kết nối cổng/tên miền nào, Nginx chọn server nào? |
| **Route** | HTTP `location`, `proxy_pass`, header, timeout | URI nào được xử lý, request được chuyển đi ra sao? |
| **Nhóm backend** | HTTP `upstream`, các dòng `server`, thuật toán | Những máy backend nào có thể nhận request? |

Một HTTP request đi qua các quyết định này theo sơ đồ khái niệm:

~~~mermaid
flowchart LR
    C["Client"] --> N["Nginx: app.example.test"]
    N --> V1["location /api/v1/"]
    N --> V2["location /api/v2/"]
    N --> OPS["location /ops/"]
    V1 -->|"proxy_pass http://api_pool"| P["upstream api_pool"]
    V2 -->|"proxy_pass http://api_pool"| P
    OPS -->|"proxy_pass http://api_pool"| P
    P --> S1["10.20.0.11:8080"]
    P --> S2["10.20.0.12:8080"]
~~~

Điều quan trọng nhất: **nhiều location dùng chung upstream không có nghĩa các location hợp nhất thành một route**. Chúng chỉ chia sẻ tập đích và chính sách lựa chọn backend được định nghĩa trong upstream; Nginx vẫn xử lý URI, header, giới hạn và timeout theo cấu hình có hiệu lực của từng location.

### Hai kiểu `server` khác nhau

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 8080;
    server_name app.example.test;
}
~~~

Dòng `server 10.20.0.11:8080;` **bên trong `upstream`** khai báo một backend. Khối `server { listen ...; }` **bên trong `http`** khai báo một virtual host công khai. Chúng cùng dùng từ `server` nhưng chức năng và context khác nhau.

HTTP `upstream` phải được khai báo trong `http`. Nginx cũng có nhóm `upstream` thuộc `stream` để proxy TCP/UDP, nhưng hai nhóm thuộc các context giao thức khác nhau; không thể coi cấu hình HTTP upstream là cấu hình stream dùng chung tự động.

## 3. Cấu hình mẫu: một upstream, ba location

Giả sử hai bản sao API chạy trong mạng nội bộ:

- API-A: `10.20.0.11:8080`.
- API-B: `10.20.0.12:8080`.
- Client truy cập Nginx qua `app.example.test:8080` trong môi trường thử nghiệm.

Ví dụ dưới đây có thể đặt **bên trong context `http`**:

~~~nginx
upstream api_pool {
    least_conn;

    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;

    keepalive 32;
}

server {
    listen 8080;
    server_name app.example.test;

    # Các thiết lập chung cho những location proxy kế thừa chúng.
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;

    access_log /var/log/nginx/app.access.log;
    error_log /var/log/nginx/app.error.log warn;

    location /api/v1/ {
        proxy_pass http://api_pool;
    }

    location /api/v2/ {
        proxy_read_timeout 60s;
        proxy_pass http://api_pool;
    }

    location /ops/ {
        allow 10.0.0.0/8;
        deny all;
        proxy_pass http://api_pool;
    }
}
~~~

**Cách đọc cấu hình:**

1. `upstream api_pool` định nghĩa **một nhóm đích có tên**; ở ví dụ này Nginx dùng `least_conn` để lựa chọn backend đang có ít kết nối hoạt động hơn theo cơ chế thuật toán.
2. `location /api/v1/` và `location /api/v2/` gọi cùng nhóm. Chúng có thể được gửi đến API-A hoặc API-B theo trạng thái upstream.
3. `/api/v2/` có thời gian chờ đọc upstream `60s` riêng; `/api/v1/` tiếp tục dùng `30s` từ cấp `server`.
4. `/ops/` giới hạn IP được phép truy cập; các location còn lại không tự thừa hưởng các dòng `allow`/`deny` chỉ được viết trong `/ops/`.
5. Các `proxy_set_header` chung ở `server` được kế thừa khi location **không tự khai báo** directive cùng nhóm. Đây là chi tiết quan trọng khi bổ sung header mới cho một route.

Các địa chỉ IP và tên miền ở trên chỉ dùng để minh họa. Muốn chạy thử phải có backend thực sự lắng nghe tại các địa chỉ đó, Nginx truy cập được mạng nội bộ và file log có quyền ghi phù hợp.

### Kết quả của một số request

| Request đến Nginx | Location | Upstream | URI backend nhận |
| --- | --- | --- | --- |
| `GET /api/v1/users` | `/api/v1/` | `api_pool` | `/api/v1/users` |
| `GET /api/v2/orders?page=2` | `/api/v2/` | `api_pool` | `/api/v2/orders?page=2` |
| `GET /ops/status` từ IP được phép | `/ops/` | `api_pool` | `/ops/status` |
| `GET /ops/status` từ IP bị từ chối | `/ops/` | Không gọi backend | Nginx từ chối theo access rule |

Các kết quả URI ở đây giả định không có rewrite, regex location hoặc internal redirect khác. Vì `proxy_pass http://api_pool;` **không chứa thành phần URI sau tên upstream**, Nginx giữ đường dẫn request theo quy tắc của cấu hình này.

## 4. Điểm quyết định: URI sau `proxy_pass`

Hai dòng sau không tương đương:

~~~nginx
proxy_pass http://api_pool;
proxy_pass http://api_pool/;
~~~

Ở dòng thứ nhất, URL upstream gồm scheme `http` và tên nhóm `api_pool`, **không có phần URI**. Ở dòng thứ hai, dấu `/` sau tên nhóm chính là một **phần URI** để Nginx thay phần đường dẫn khớp location.

Hãy so sánh ba cấu hình **độc lập** (mỗi phương án áp dụng riêng, không cùng khai báo những location trùng nhau trong một server):

~~~nginx
# Phương án A: backend giữ nguyên /public/
location /public/ {
    proxy_pass http://api_pool;
}

# Phương án B: backend bỏ /public/
location /public/ {
    proxy_pass http://api_pool/;
}

# Phương án C: backend đổi /public/ thành /v2/
location /public/ {
    proxy_pass http://api_pool/v2/;
}
~~~

| URI client gửi | A: backend nhận | B: backend nhận | C: backend nhận |
| --- | --- | --- | --- |
| `/public/users` | `/public/users` | `/users` | `/v2/users` |
| `/public/orders?id=7` | `/public/orders?id=7` | `/orders?id=7` | `/v2/orders?id=7` |

Nhóm backend vẫn là **`api_pool`** trong cả ba phương án. Hành vi thay URI được quyết định tại **`location` và dạng URL của `proxy_pass`**, không phải ở tên upstream hay danh sách máy thành viên.

### Quy tắc có ngoại lệ

Cách thay tiền tố URI ở trên áp dụng cho **prefix location thông thường** khi không có rewrite đặc biệt. Cần xem xét lại khi:

- `location` là regex hoặc named location, nơi không thể xác định tiền tố URI để thay theo cách thông thường.
- Request đã bị `rewrite ... break` thay đổi URI trong cùng location.
- `proxy_pass` sử dụng biến trong URL hoặc request trải qua internal redirect.

Trong nhiều trường hợp này, giải pháp rõ ràng là dùng `proxy_pass http://api_pool;` **không có URI**, rồi kiểm tra URI thực nhận ở backend. Đừng thêm hoặc bỏ dấu `/` theo thói quen.

### Dùng chung upstream với hai kiểu URI khác nhau

Ví dụ hệ thống có API public yêu cầu bỏ tiền tố `/gateway/`, còn API nội bộ giữ nguyên URI:

~~~nginx
location /gateway/ {
    proxy_pass http://api_pool/;
}

location /internal/ {
    allow 10.0.0.0/8;
    deny all;
    proxy_pass http://api_pool;
}
~~~

Request `/gateway/users` tới backend thành `/users`; request `/internal/status` từ nguồn hợp lệ tới backend vẫn là `/internal/status`. Cùng upstream nhưng từng location mang quy tắc định tuyến và quyền truy cập độc lập.

## 5. Nhiều location dùng chung upstream nhưng tùy chỉnh khác nhau

Khi tái sử dụng upstream, thường cần phân biệt rõ **phần dùng chung** và **phần riêng theo route**.

| Thành phần | Thường đặt ở đâu? | Có dùng chung tự động không? |
| --- | --- | --- |
| Danh sách địa chỉ backend | `upstream` | Có, các location tham chiếu cùng tên dùng cùng nhóm |
| Thuật toán cân bằng tải | `upstream` | Có, áp dụng cho nhóm đó |
| Pool kết nối giữ lại | `keepalive` trong `upstream` | Có cơ chế reuse các kết nối đến thành viên upstream, tùy worker và cấu hình |
| URI gửi đến backend | `proxy_pass` và rewrite tại `location` | Không; từng location có thể có đường dẫn khác |
| Headers request gửi backend | `proxy_set_header` | Kế thừa theo quy tắc module; có thể khác từng location |
| Timeout proxy | `proxy_connect_timeout`, `proxy_read_timeout`, `proxy_send_timeout` | Có thể kế thừa/ghi đè theo context |
| Giới hạn request | `limit_req` tại `http`/`server`/`location` | Theo context và quy tắc kế thừa riêng |
| IP được phép truy cập | `allow`, `deny` | Theo context, không quyết định bởi `upstream` |
| Cache response | `proxy_cache` và các directive liên quan | Theo location/context, tùy chính sách |

Một upstream chỉ giải quyết phần **chọn kết nối backend**. Nó không phải "khối cấu hình kế thừa chung" tự động chứa mọi header, timeout, access rule và URI cho các location gọi đến nó.

### Ví dụ: timeout riêng cho một API chậm

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    proxy_connect_timeout 2s;
    proxy_read_timeout 20s;

    location /api/search/ {
        proxy_pass http://api_pool;
    }

    location /api/export/ {
        proxy_read_timeout 120s;
        proxy_pass http://api_pool;
    }
}
~~~

Ở ví dụ này, cả hai route có thể đến cùng backend; `/api/export/` được phép chờ lâu hơn **giữa các lần đọc dữ liệu từ upstream**. `proxy_read_timeout` không phải thời hạn tổng cộng tối đa của cả request. Cần kiểm tra hiệu năng và thời gian xử lý thật tại backend thay vì cứ nâng timeout nếu dịch vụ thường xuyên chậm.

### Ví dụ: header tùy chỉnh có thể làm mất header chung

Giả sử server đã có:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_pass http://api_pool;
    }

    location /api/experimental/ {
        proxy_set_header X-Experiment "enabled";
        proxy_pass http://api_pool;
    }
}
~~~

Mặc dù hai location dùng cùng `api_pool`, `/api/experimental/` **không kế thừa nhóm `proxy_set_header` được khai báo ở server**: một directive `proxy_set_header` tại location khiến nhóm header tùy chỉnh ở context cha không được kế thừa. Điều này có thể làm backend nhận `Host`, IP hoặc scheme khác với mong đợi.

Cách sửa là khai báo lại những header cần thiết **cùng cấp**:

~~~nginx
location /api/experimental/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Experiment "enabled";
    proxy_pass http://api_pool;
}
~~~

Khi có nhiều location, có thể dùng một snippet `include` chứa các header chung để tránh lặp; `include` chèn directive vào đúng context nơi nó xuất hiện. Phải kiểm tra đường dẫn và các directive khác trong snippet, tránh nạp lặp hoặc làm mất header.

Các `X-Forwarded-*` header cần được backend xem xét theo mô hình tin cậy proxy. Backend không nên tin giá trị do client bên ngoài tự đặt mà chưa qua chuỗi proxy được ủy quyền; nếu trước Nginx còn có load balancer/CDN, cần cấu hình real IP và xử lý chuỗi proxy phù hợp.

## 6. Cơ chế chọn backend trong upstream

### 6.1. Mặc định: round robin

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
~~~

Khi không khai báo thuật toán khác, HTTP upstream dùng cơ chế **round robin có xét trọng số** để lựa chọn backend trong các server khả dụng. Không nên hiểu điều này là mọi chuỗi hai request chắc chắn đi theo A rồi B; kết quả còn liên quan đến nhiều worker, yêu cầu đang xử lý, server bị lỗi hoặc retry.

### 6.2. `least_conn`: xét số kết nối đang hoạt động

~~~nginx
upstream api_pool {
    least_conn;
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
~~~

`least_conn` ưu tiên server có ít kết nối đang hoạt động hơn, có xét trọng số theo thuật toán. Nó có thể phù hợp khi thời gian xử lý request không đồng đều. Nó không tự bảo đảm backend nào cũng có CPU hoặc bộ nhớ rảnh nhất.

### 6.3. Trọng số

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080 weight=3;
    server 10.20.0.12:8080 weight=1;
}
~~~

Khi hai backend khỏe và điều kiện tương đương, backend đầu có **trọng số lựa chọn** lớn hơn. Tỷ lệ request quan sát được trong một mẫu nhỏ vẫn có thể dao động do tải, lỗi và chính sách thuật toán.

### 6.4. `ip_hash` và phiên làm việc

~~~nginx
upstream api_pool {
    ip_hash;
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
~~~

`ip_hash` cố gắng đưa các request từ một địa chỉ IP client tới cùng một backend khi có thể. Điều này chỉ là một cách affinity theo địa chỉ, **không thay thế cơ chế quản lý session**: nhiều client có thể cùng IP do NAT, địa chỉ có thể thay đổi và khi thành viên upstream đổi trạng thái, tuyến thực tế có thể khác. Với hệ thống cần scale, session store dùng chung hoặc backend stateless thường dễ quản lý hơn.

Các ví dụ trên là **những lựa chọn thuật toán riêng**, không đặt nhiều thuật toán thay thế nhau trong một upstream.

## 7. Keepalive: tái sử dụng kết nối tới backend

Nếu mỗi request mới đều mở TCP connection mới tới backend, việc bắt tay, cấp phát socket và trạng thái kết nối có thể gây chi phí. Directive `keepalive` trong upstream cho phép worker Nginx giữ **một số kết nối upstream đang nhàn rỗi** để tái sử dụng:

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
    keepalive 32;
}

server {
    listen 8080;
    server_name app.example.test;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;

    location /api/v1/ {
        proxy_pass http://api_pool;
    }

    location /api/v2/ {
        proxy_pass http://api_pool;
    }
}
~~~

Ở ví dụ, `keepalive 32` là giới hạn số **kết nối upstream nhàn rỗi được lưu trong cache của mỗi worker** cho nhóm đó. Đây **không phải** ngưỡng tối đa 32 kết nối đang hoạt động và cũng không phải số lượng backend được phép có.

Hai `location` cùng gửi đến `api_pool` có thể hưởng lợi từ các kết nối upstream được tái sử dụng khi Nginx/HTTP backend cho phép. Cấu hình minh họa ghi rõ HTTP/1.1 và xóa header `Connection` ở phía upstream để hỗ trợ keepalive phù hợp, kể cả trên bản Nginx cũ vốn có mặc định giao thức khác. Backend phải hỗ trợ giữ kết nối; proxy và ứng dụng cũng có timeout riêng.

**Phân biệt ba loại kết nối:**

| Loại | Điểm đầu/cuối | Vì sao cần phân biệt? |
| --- | --- | --- |
| Client → Nginx | Trình duyệt/API client tới Nginx | Có thể dùng HTTPS/HTTP/2; không phụ thuộc trực tiếp vào `keepalive` của upstream |
| Nginx → backend | Worker Nginx tới server trong `api_pool` | `keepalive` upstream liên quan tới cache kết nối ở chặng này |
| Backend → cơ sở dữ liệu | Ứng dụng tới DB | Do ứng dụng/connection pool DB quản lý, không bị Nginx điều khiển |

Đặt `keepalive` không tự tạo cân bằng tải tốt hơn hoặc giới hạn tổng kết nối. Khi backend cần giới hạn số kết nối đồng thời, phải xét tài nguyên và cơ chế điều tiết phù hợp ở từng tầng.

## 8. Phát hiện lỗi, chuyển backend và retry

Một nhóm upstream giúp Nginx có **nhiều ứng viên backend**, nhưng không tự bảo đảm hệ thống luôn sẵn sàng.

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
}
~~~

Trong ngữ cảnh có nhiều server, `max_fails` và `fail_timeout` tham gia cơ chế **ghi nhận lỗi thụ động**: các lần kết nối/request thất bại thuộc loại được Nginx coi là không thành công có thể khiến một server tạm thời bị đánh giá không khả dụng. Đây không đồng nghĩa mọi bản Nginx tự chạy health-check chủ động đến endpoint `/health`.

Để kiểm soát một số điều kiện thử sang backend khác, có thể cấu hình theo route:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 15s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_pool;
}
~~~

Điểm cần hiểu:

- Một số lỗi kết nối/timeout có thể khiến Nginx thử một thành viên khác theo chính sách và số lần cho phép.
- Không phải mọi response lỗi ứng dụng đều được retry. Ví dụ `404` thường là kết quả route/dữ liệu và không được coi là lỗi backend cần cân bằng lại.
- Một khi Nginx đã gửi một phần response về client, nó không thể tùy ý thay response đó bằng một phản hồi mới từ backend khác.
- Các request **không idempotent** như POST tạo đơn hàng cần đặc biệt cẩn thận với retry; việc backend đã thực hiện nghiệp vụ nhưng kết nối bị đứt có thể dẫn tới xử lý trùng nếu thiết kế không có idempotency key hoặc kiểm soát ở ứng dụng.

Nếu chỉ khai báo **một server** trong upstream, một số tham số kiểm tra lỗi thụ động có hành vi khác hoặc bị bỏ qua theo quy tắc của Nginx; không thể coi cấu hình một thành viên là HA chỉ vì đã đặt `max_fails`.

### Failure không chỉ nằm ở Nginx

Hai bản sao API có thể cùng phụ thuộc một cơ sở dữ liệu, queue hoặc hệ thống xác thực. Dù Nginx luân chuyển thành công giữa API-A và API-B, lỗi của phụ thuộc chung vẫn khiến cả hai backend thất bại. Cần quan sát độ trễ, CPU, trạng thái app, kết nối DB và tính nhất quán dữ liệu.

## 9. Tái sử dụng upstream trong nhiều virtual host

Upstream HTTP được khai báo ở `http` có thể được tham chiếu bởi nhiều HTTP `server`, không chỉ nhiều location trong cùng virtual host:

~~~nginx
upstream shared_api {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 8080;
    server_name customer.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://shared_api;
    }
}

server {
    listen 8080;
    server_name admin.example.test;

    location /admin-api/ {
        allow 10.0.0.0/8;
        deny all;

        proxy_set_header Host $host;
        proxy_pass http://shared_api;
    }
}
~~~

Các virtual host dùng chung **danh sách backend** nhưng có thể khác chính sách truy cập và header `Host`. Backend cần biết phân biệt các route/host nếu ứng dụng phục vụ nhiều miền.

Điểm đáng lưu ý: nếu hai server dùng chung `shared_api`, tên miền khách hàng và tên miền quản trị không tự tách biệt về tài nguyên backend, cache ứng dụng hay dữ liệu. Cần cân nhắc việc tách nhóm upstream khi hai workload cần giới hạn, năng lực hoặc mức tin cậy khác nhau.

### Một upstream hay nhiều upstream?

| Tình huống | Có nên dùng chung upstream? | Lý do |
| --- | --- | --- |
| `/api/v1/` và `/api/v2/` được cùng hai backend hỗ trợ | Thường có thể | Cùng tập backend và chính sách cân bằng tải |
| `/public/` và `/private/` chạy trên cùng cụm API | Có thể, nếu kiểm soát route và quyền ở từng cấp | Chia sẻ đích nhưng phải cấu hình bảo vệ riêng |
| `/images/` cần dịch vụ media khác với API | Thường nên dùng nhóm riêng | Tập backend và giao thức/hiệu năng khác |
| Tác vụ export chậm cần cụm worker riêng | Có thể cần upstream riêng | Tránh workload dài ảnh hưởng API nhanh |
| Backend A chỉ hỗ trợ v1, backend B chỉ hỗ trợ v2 | Không nên gộp một nhóm chung | Nginx có thể gửi request tới backend không hỗ trợ route |

Quyết định sử dụng chung không chỉ dựa vào việc các backend cùng port. **Các thành viên trong upstream phải thực sự có khả năng xử lý mọi request được gửi từ những location tham chiếu tới nhóm đó**.

## 10. DNS và tên máy trong upstream

Thành viên upstream có thể dùng tên máy:

~~~nginx
upstream api_pool {
    server api-a.internal.example:8080;
    server api-b.internal.example:8080;
}
~~~

Tuy nhiên, **tên logic của upstream** (ví dụ `api_pool`) và **tên DNS của thành viên** (ví dụ `api-a.internal.example`) là hai khái niệm khác nhau.

Trong cấu hình truyền thống, Nginx có thể phân giải tên backend khi nạp/kiểm tra cấu hình và không tự cập nhật địa chỉ mỗi lần bản ghi DNS đổi. Một số phiên bản và kiểu cấu hình hỗ trợ làm mới DNS của thành viên upstream bằng cơ chế `resolver`, `resolve` và vùng shared memory `zone`; yêu cầu hỗ trợ có thể khác theo phiên bản/bản phân phối. Không nên dán tùy chọn này vào cấu hình mà chưa kiểm tra `nginx -V` và tài liệu phù hợp với bản đang chạy.

Với container hoặc môi trường điều phối, IP backend có thể thay đổi khi restart/scale. Việc một nhóm upstream dùng **tên** không tự bảo đảm service discovery động, health check và cân bằng tải cập nhật ngay. Cần chọn cơ chế discovery tương thích với Nginx đang dùng, hoặc cập nhật/reload cấu hình theo quy trình của môi trường.

## 11. TLS, WebSocket, gRPC và cache khi dùng chung upstream

### 11.1. HTTPS phía client và phía backend là hai chặng

~~~text
Client --HTTPS--> Nginx --HTTP hoặc HTTPS--> api_pool
~~~

Một `server` Nginx có thể nhận HTTPS từ client nhưng proxy HTTP trong mạng nội bộ:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
}
~~~

Nếu chính sách yêu cầu mã hóa chặng Nginx → backend, dùng upstream HTTPS tương ứng và cấu hình xác minh danh tính backend:

~~~nginx
# Đặt trong một location của HTTPS virtual host thích hợp.
location /api/ {
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;
    proxy_pass https://api_tls_pool;
}
~~~

Đoạn trên giả định có nhóm `api_tls_pool` được định nghĩa riêng với thành viên nghe TLS, chứng chỉ backend hợp lệ với `api.internal.example` và CA tin cậy tồn tại. Không thể chỉ đổi `http://` thành `https://` nếu backend không hỗ trợ TLS. Dùng chung nhóm upstream HTTP không tự mã hóa lưu lượng.

### 11.2. WebSocket

WebSocket có thể tiếp tục dùng HTTP proxy tới cùng nhóm backend **nếu mọi thành viên đều hỗ trợ endpoint WebSocket**. Ví dụ:

~~~nginx
# Context http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Bên trong HTTP server:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
    proxy_pass http://api_pool;
}
~~~

Khối `map` và `location` ở **hai context khác nhau**. Một location khai báo `proxy_set_header` mới cần khai báo đầy đủ các header thực sự cần, do quy tắc kế thừa cả nhóm. Upstream có tên không tự tạo WebSocket Upgrade; cần backend hỗ trợ giao thức và cấu hình timeout phù hợp.

### 11.3. gRPC

Nếu backend phục vụ gRPC, Nginx cần chuyển tiếp bằng `grpc_pass` với giao thức upstream phù hợp. Có thể định nghĩa nhóm HTTP upstream dành riêng cho các máy gRPC:

~~~nginx
# Context http:
upstream grpc_pool {
    server 10.20.0.21:50051;
    server 10.20.0.22:50051;
}

# Trong server có cấu hình hỗ trợ HTTP/2 từ client:
location / {
    grpc_pass grpc://grpc_pool;
}
~~~

Ví dụ này minh họa **nhóm backend gRPC riêng**. Không nên dùng nhóm HTTP/1.1 API thông thường cho `grpc_pass` trừ khi các server trong nhóm thực sự phục vụ gRPC trên cổng đó. Địa chỉ `grpc://` dùng gRPC không TLS tới upstream; `grpcs://` dành cho upstream TLS. Phía client cũng cần cấu hình giao thức phù hợp.

### 11.4. Cache

Hai location chia sẻ `api_pool` nhưng một route có thể cache response còn route kia không:

~~~nginx
# Context http:
proxy_cache_path /var/cache/nginx/public
    levels=1:2
    keys_zone=public_cache:10m
    max_size=1g
    inactive=10m;

# Bên trong server:
location /public/catalog/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 30s;
    proxy_pass http://api_pool;
}

location /private/profile/ {
    proxy_pass http://api_pool;
}
~~~

`proxy_cache_path` và các `location` thuộc **hai cấp cấu hình**; ví dụ chỉ cache route public khi response đủ điều kiện. Cần xét cookie, Authorization, cache key, header của backend và dữ liệu riêng tư trước khi cho phép cache. Dùng chung upstream không đồng nghĩa phản hồi từ mọi route đều dùng cùng cache policy.

## 12. Quan sát upstream nào thực sự xử lý request

Nếu muốn xác minh rằng nhiều location cùng sử dụng nhóm backend, cần đo **upstream thực nhận** thay vì chỉ đọc tên `api_pool` trong file.

### 12.1. Log địa chỉ và thời gian upstream

Khai báo `log_format` trong `http`:

~~~nginx
log_format upstream_trace
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_connect=$upstream_connect_time '
    'upstream_header=$upstream_header_time '
    'upstream_response=$upstream_response_time '
    'request_time=$request_time';
~~~

Trong `server`, chọn log format ấy:

~~~nginx
access_log /var/log/nginx/upstream-trace.log upstream_trace;
~~~

Giá trị `$upstream_addr` thường cho biết địa chỉ backend đã được liên hệ; `$upstream_status` giúp đối chiếu mã phản hồi từ upstream. Các biến thời gian kết nối, nhận header và phản hồi hỗ trợ tách chậm do kết nối khỏi xử lý backend.

Khi Nginx retry nhiều backend hoặc thực hiện internal redirect qua các upstream, biến upstream có thể chứa **nhiều giá trị**. Không nên giả định một dòng log luôn chỉ có đúng một backend. Cần đối chiếu cả `$status`, access/error log và log ứng dụng.

### 12.2. Các lệnh kiểm tra

Trên hệ Linux có Nginx và cấu hình tương ứng:

~~~bash
# Xem phiên bản và các cờ build có liên quan
nginx -V 2>&1

# Kiểm tra cú pháp trước khi áp dụng
sudo nginx -t

# Xem các file cấu hình đã được include
sudo nginx -T
~~~

`nginx -T` in cả cấu hình đang được đọc; đầu ra có thể chứa địa chỉ nội bộ hoặc bí mật được khai báo trực tiếp. Chỉ chia sẻ đầu ra sau khi kiểm tra nội dung. `nginx -t` PASS xác nhận cấu hình hợp lệ trong phạm vi kiểm tra, **không chứng minh** mọi server upstream đang khỏe hoặc mọi route backend tồn tại.

Sau khi cấu hình đã được kiểm tra và áp dụng vào dịch vụ thử nghiệm nghe cổng 8080 tại `127.0.0.1`:

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/api/v1/users

curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/api/v2/orders
~~~

Với ví dụ ở mục 3, hai request đều chọn nhóm `api_pool`. Để xác định chính xác API-A hay API-B đã nhận request, xem access log dùng `$upstream_addr` và log backend. Kết quả HTTP cuối cùng phụ thuộc các endpoint thực tế; không mặc định request nào cũng trả 200.

Nếu môi trường dùng systemd, sau `nginx -t` thành công có thể reload bằng:

~~~bash
sudo systemctl reload nginx
~~~

Trong môi trường container hoặc chạy nhiều master Nginx, cần áp dụng cấu hình đúng tiến trình, đúng binary và đúng tệp cấu hình. Không chạy reload trên dịch vụ đang phục vụ người dùng chỉ để thử những địa chỉ backend minh họa.

## 13. Bảng lỗi thường gặp khi tái sử dụng upstream

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `"upstream" directive is not allowed here` | Đặt block `upstream` trong HTTP `server`/`location` | Di chuyển khai báo lên context `http` |
| `host not found in upstream` khi nạp cấu hình | Tên DNS backend không phân giải được ở giai đoạn cần thiết | Kiểm tra DNS, resolver, bản Nginx và tên thành viên |
| `no live upstreams` | Không có thành viên upstream khả dụng tại thời điểm xử lý | Xem tình trạng backend, lỗi thụ động và error log |
| HTTP 502 | Kết nối backend thất bại, backend đóng kết nối sớm hoặc lỗi giao thức | Kiểm tra `$upstream_addr`, error log, IP/port và ứng dụng |
| HTTP 504 | Upstream không phản hồi trước điều kiện timeout | Xem `proxy_connect_timeout`, `proxy_read_timeout`, tải backend |
| Một location được, location khác 404 | URI/path backend mong đợi khác nhau | So `proxy_pass` có/không dấu `/`; kiểm tra route backend |
| WebSocket hoạt động ở route cũ nhưng route mới thất bại | Thiếu header Upgrade/Connection, timeout hoặc backend không hỗ trợ | Kiểm tra config riêng của location WebSocket |
| Backend nhận `Host` hoặc scheme không đúng | Nhóm `proxy_set_header` bị ghi đè tại location | Xem kế thừa header và log request thực nhận |
| Các request đều đến một máy | Thuật toán affinity, trọng số, tình trạng backend hoặc mẫu đo ít | Xem `upstream` thực tế, `$upstream_addr` và trạng thái từng backend |
| Lưu lượng tăng nhưng API vẫn chậm | Database, lock, session hoặc phụ thuộc chung là nút thắt | Đo thời gian xử lý tại backend và hệ thống phụ thuộc |

Một `upstream` có tên giúp quản lý dễ hơn nhưng không làm mất những lỗi thuộc phần đường dẫn, giao thức, quyền truy cập hoặc logic ứng dụng. Chẩn đoán hiệu quả thường bắt đầu bằng cách lần theo **client request → location → proxy_pass → upstream member → backend response**.

## 14. Bài tập: chọn chỗ đặt cấu hình

### Bài 1 — Dùng chung backend, timeout khác nhau

Một hệ thống có `/catalog/` và `/reports/` cùng được API-A và API-B xử lý. `/reports/` có thể chờ phản hồi lâu hơn. Hãy xác định:

1. Nên khai báo bao nhiêu upstream?
2. Nên đặt danh sách backend ở đâu?
3. Directive nào đặt riêng ở `/reports/`?

**Đáp án gợi ý:** có thể dùng một HTTP upstream có tên (nếu cả hai backend hỗ trợ cả hai route); khai báo tập server ở `http`; mỗi location gọi `proxy_pass http://api_pool;`. Đặt `proxy_read_timeout` riêng cho `/reports/` trong location đó. Không cần nhân đôi danh sách server chỉ vì hai route có timeout khác nhau.

### Bài 2 — Tính đường dẫn backend nhận

Giả sử ba location sau là **ba phương án độc lập**, cùng tham chiếu đến `api_pool`:

~~~nginx
# A
location /service/ {
    proxy_pass http://api_pool;
}

# B
location /service/ {
    proxy_pass http://api_pool/;
}

# C
location /service/ {
    proxy_pass http://api_pool/v3/;
}
~~~

Với request `GET /service/users?active=true`, backend nhận:

| Phương án | URI backend nhận |
| --- | --- |
| A | `/service/users?active=true` |
| B | `/users?active=true` |
| C | `/v3/users?active=true` |

Cả ba dùng chung **tập backend**; chỉ quy tắc thay URI khác nhau.

### Bài 3 — Một lỗi khó phát hiện khi thêm header

Cho cấu hình:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_pass http://api_pool;
    }

    location /api/beta/ {
        proxy_set_header X-Release "beta";
        proxy_pass http://api_pool;
    }
}
~~~

**Câu hỏi:** `/api/beta/` có chắc được kế thừa hai header tùy chỉnh `Host` và `X-Forwarded-Proto` từ server không?

**Đáp án:** không. Location này đã khai báo `proxy_set_header` riêng, nên nhóm directive cùng loại ở server không được kế thừa. Phải thêm lại `Host` và `X-Forwarded-Proto` ở chính location (hoặc include một snippet tương đương). Việc cả hai route cùng dùng `api_pool` không ảnh hưởng đến quy tắc kế thừa header.

### Bài 4 — Hai backend không hỗ trợ cùng API

Backend A chỉ hỗ trợ `/v1/`, còn backend B chỉ hỗ trợ `/v2/`. Nếu đưa cả A và B vào `api_pool` rồi để hai location `/v1/`, `/v2/` cùng gọi nhóm này, điều gì có thể xảy ra?

**Đáp án:** Nginx có thể chọn backend không có route tương ứng, khiến một số request trả 404/405 hoặc phản hồi sai. Nên dùng hai nhóm upstream với tập backend phù hợp, hoặc nâng cấp các backend để cùng xử lý được mọi route được phân phối. Đây là lý do quan trọng nhất để quyết định có thể tái sử dụng một upstream hay không: **khả năng xử lý tương đương của các thành viên đối với từng request**.

## 15. Cách tư duy khi thêm một location mới

Với mỗi route mới, hãy lần lượt xác định **(1)** request nào chọn location đó, **(2)** backend nào có khả năng xử lý route, **(3)** có thể tái sử dụng upstream hiện có hay cần nhóm riêng, **(4)** backend mong nhận URI nào, **(5)** các header, quyền truy cập, timeout và cache nào được áp dụng, **(6)** log nào chứng minh request đã đến đúng backend.

Một cấu hình tốt có thể dùng **một upstream có tên ở `http` và nhiều `location` có chính sách độc lập**. Nhờ đó việc thêm hoặc thay backend trở nên tập trung, trong khi những quyết định theo route vẫn được thể hiện rõ tại điểm nhận request. Khi triển khai, xác minh cả cấu hình Nginx và hành vi backend để bảo đảm việc tái sử dụng nhóm đích không che giấu khác biệt về URI, giao thức hoặc khả năng xử lý.
