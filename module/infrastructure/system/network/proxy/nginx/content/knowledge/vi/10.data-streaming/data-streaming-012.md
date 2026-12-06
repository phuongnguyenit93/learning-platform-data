# Vai trò của X-Accel-Buffering và X-Accel-Redirect trong Nginx

## 1. Vì sao ứng dụng có thể điều khiển cách Nginx xử lý response?

Khi Nginx làm reverse proxy, backend thường quyết định nội dung và trạng thái HTTP; Nginx chịu trách nhiệm chuyển response tới client. Tuy nhiên, có những tình huống backend **biết rõ mục đích của response** hơn cấu hình Nginx chỉ dựa trên URL:

- Một API thông thường trả JSON ngắn và có lợi khi Nginx đệm response.
- Một API khác trả Server-Sent Events (SSE), cần mỗi sự kiện được truyền tới client sớm.
- Một ứng dụng kiểm tra quyền tải báo cáo rồi muốn Nginx tự phục vụ tệp lớn trên đĩa, thay vì để tiến trình ứng dụng đọc và truyền toàn bộ file.

Nginx hỗ trợ một số response header đặc biệt thuộc họ `X-Accel-*`. Hai header quan trọng trong các bài toán trên là:

1. **`X-Accel-Buffering`** — yêu cầu Nginx bật hoặc tắt cơ chế đệm *response* cho phản hồi đang xử lý.
2. **`X-Accel-Redirect`** — yêu cầu Nginx thực hiện *internal redirect* tới một URI khác, thường để phục vụ một file được bảo vệ sau khi ứng dụng đã xác thực và phân quyền.

Đây **không phải** hai biến thể của cùng một chức năng. `X-Accel-Buffering` quyết định *cách chuyển dữ liệu*; `X-Accel-Redirect` quyết định *đường xử lý và tài nguyên dùng để tạo response cuối cùng*.

Trong module **NETWORK_PROXY_NGINX**, việc hiểu hai header này giúp triển khai reverse proxy với `location`, `upstream`, TLS/HTTPS, nội dung streaming, cache, logging và kiểm soát truy cập đúng ranh giới trách nhiệm giữa Nginx với ứng dụng.

**Kết quả học tập mong đợi:** người học có thể giải thích chính xác hai header, triển khai SSE không bị đệm ngoài ý muốn, xây luồng tải file riêng tư bằng internal location, kiểm soát rủi ro path traversal và giả mạo header, rồi kiểm chứng bằng `nginx -t`, `nginx -T`, `curl` và log.

## 2. Bản đồ luồng response và vai trò của hai header

Một response thông thường:

~~~text
Client ──request──> Nginx ──request──> Ứng dụng
Client <─response── Nginx <─response── Ứng dụng
~~~

Với `X-Accel-Buffering: no`, ứng dụng vẫn cung cấp body; Nginx thay đổi cách **đọc và chuyển body đó**.

Với `X-Accel-Redirect: /_private/reports/a.pdf`, ứng dụng cung cấp **quyết định chuyển xử lý nội bộ**; Nginx có thể bỏ qua body upstream và phục vụ file tương ứng trong một location được bảo vệ.

~~~mermaid
flowchart TB
    C["Client gửi request"] --> N["Nginx chọn location"]
    N --> A["Backend ứng dụng"]
    A --> H{"Response có X-Accel nào?"}
    H -->|"X-Accel-Buffering: no"| S["Nginx chuyển response body dần"]
    H -->|"X-Accel-Redirect: /_private/..."| I["Internal redirect tới URI được phép"]
    H -->|"Không có"| D["Xử lý response theo cấu hình proxy"]
    I --> F["Nginx mở file hoặc xử lý internal location"]
    S --> C
    F --> C
    D --> C
~~~

Sơ đồ mang tính khái niệm: Nginx còn xét context, filter, bộ nhớ, cấu hình ignore headers và điều kiện của request. Đừng suy rằng mỗi lần ứng dụng gọi `write()` sẽ tạo đúng một packet TCP hoặc một lần cập nhật màn hình client.

### Bảng phân biệt nhanh

| Tiêu chí | `X-Accel-Buffering` | `X-Accel-Redirect` |
| --- | --- | --- |
| Nơi phát sinh thông thường | Response header của backend | Response header của backend |
| Giá trị tiêu biểu | `no` hoặc `yes` | URI nội bộ, ví dụ `/_private/report.pdf` |
| Tác dụng chính | Thay đổi response buffering | Chuyển xử lý nội bộ sang một URI khác |
| Có tạo HTTP 301/302 cho client? | Không | Không |
| Backend có gửi body cuối cùng? | Có, với phản hồi streaming thông thường | Thường không; Nginx phục vụ tài nguyên đích |
| Có cần `internal` location? | Không | Nên có đối với tệp riêng tư |
| Mục đích phổ biến | SSE, phản hồi streaming | Tải file có kiểm tra quyền, tài nguyên lớn |
| Rủi ro chính | Tăng số kết nối upstream phải giữ khi client chậm | Lộ tài nguyên nếu URI đích/ủy quyền không được kiểm soát |

## 3. `X-Accel-Buffering`: điều khiển đệm response theo từng phản hồi

### 3.1. Response buffering của Nginx là gì?

Khi `proxy_buffering on;`, Nginx cố đọc dữ liệu từ upstream nhanh, giữ các phần response trong buffer bộ nhớ và có thể dùng tệp tạm nếu cần. Mục đích là giảm việc backend phải chờ client Internet có tốc độ đọc chậm.

~~~nginx
# Ví dụ bên trong một HTTP server.
location /api/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Với JSON nhỏ, cách này thường hợp lý. Nhưng với response kéo dài, các chunk nhỏ có thể bị giữ lại trong buffer, làm client nhận cập nhật muộn.

`X-Accel-Buffering` cho phép backend **đưa ra yêu cầu theo từng response**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no

event: progress
data: {"percent":10}

~~~

Khi Nginx xử lý header theo cách mặc định, giá trị `no` yêu cầu tắt response buffering cho phản hồi đó. Giá trị `yes` có thể yêu cầu bật buffering. Việc có hiệu lực hay không vẫn phụ thuộc cấu hình và module proxy thực tế.

**Lưu ý:** header được gửi từ **backend tới Nginx**, không phải header mà client tự gửi để ra lệnh cho Nginx. Nginx thường tiêu thụ các `X-Accel-*` header như thông tin điều khiển nội bộ thay vì chuyển nguyên văn cho client. Vì vậy không thấy `X-Accel-Buffering` trong `curl -i` ở phía client **không chứng minh** backend không gửi header hoặc Nginx không áp dụng nó.

### 3.2. Không nhầm với `proxy_request_buffering`

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Hai directive khác nhau:

- `proxy_request_buffering` tác động tới **request body** từ client đi lên backend.
- `proxy_buffering` tác động tới **response body** từ backend đi về client.

`X-Accel-Buffering` liên quan đến response buffering, **không biến** `proxy_request_buffering on` thành `off` và không tự làm request upload của client được truyền dần.

Nên nhớ quy tắc: backend trả `X-Accel-Buffering: no` khi nó biết response cần được **đẩy từng phần**; ứng dụng vẫn phải chủ động flush dữ liệu, nếu không sẽ không có chunk nào để Nginx chuyển tiếp.

### 3.3. Vì sao `X-Accel-Buffering: no` thường đi cùng SSE?

Server-Sent Events (SSE) là một HTTP response được giữ mở trong thời gian dài, thường có `Content-Type: text/event-stream`. Mỗi sự kiện được tách bằng dòng trống:

~~~text
event: status
data: {"message":"started"}

event: progress
data: {"completed":25}

event: progress
data: {"completed":50}

~~~

Nếu các event chỉ xuất hiện thành từng cụm sau hàng chục giây, client sẽ mất tính thời gian thực. Backend có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no

: heartbeat

event: status
data: {"message":"ready"}

~~~

Trong ví dụ, dòng bắt đầu bằng dấu `:` là comment SSE có thể dùng làm heartbeat. Backend cần flush header và từng event khi cần; Nginx không thể tự tạo các event còn nằm trong buffer của framework ứng dụng.

### 3.4. Cấu hình Nginx cho response streaming

Giả sử ứng dụng cung cấp đồng thời JSON và SSE trên cùng backend:

~~~nginx
# Đặt bên trong HTTP server.
location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    proxy_buffering on;
    proxy_read_timeout 90s;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Ở dạng này, `proxy_buffering on` là chính sách mặc định của location. Nếu endpoint `/api/events` trả `X-Accel-Buffering: no`, Nginx có thể tắt buffering **cho riêng response đó**; các response JSON khác vẫn dùng chính sách buffer thông thường.

Cách khác là tách route SSE để cấu hình trực tiếp:

~~~nginx
location /api/events/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;

    proxy_pass http://127.0.0.1:8080;
}
~~~

Đây là **hai lựa chọn thiết kế**, không cần áp dụng đồng thời cho cùng một request. Cách thứ nhất linh hoạt khi backend biết phản hồi nào là streaming; cách thứ hai cho Nginx quản lý chính sách theo route.

Lưu ý `proxy_read_timeout` là thời gian chờ **giữa các thao tác đọc từ upstream**, không phải giới hạn tổng thời gian kết nối SSE được phép tồn tại. Backend có thể cần heartbeat định kỳ để tránh một kết nối im lặng lâu bị đóng bởi Nginx hoặc proxy trung gian.

### 3.5. Điều gì khiến header bị bỏ qua?

Nginx có directive:

~~~nginx
proxy_ignore_headers X-Accel-Buffering;
~~~

Nếu directive này có hiệu lực tại location, Nginx sẽ **bỏ qua tác động điều khiển** của response header `X-Accel-Buffering` từ backend. Khi ấy việc backend gửi `X-Accel-Buffering: no` không còn là cơ chế đáng tin để thay đổi buffering tại location đó.

Ví dụ minh họa hai chính sách khác nhau:

~~~nginx
# Phương án A: tôn trọng X-Accel-Buffering từ backend.
location /api/events/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}

# Phương án B: bỏ qua header điều khiển của backend.
# Không dùng cùng tiền tố location và cùng tên trong một server với A.
location /api/events/ {
    proxy_buffering on;
    proxy_ignore_headers X-Accel-Buffering;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Với A, backend có thể yêu cầu `no` theo từng response. Với B, chính sách proxy buffering tại Nginx tiếp tục quyết định, không bị header đó thay đổi.

**Phân biệt các directive dễ lẫn:** `proxy_ignore_headers` ngăn Nginx *xử lý* một số upstream response header đặc biệt, còn `proxy_hide_header` điều khiển việc *có chuyển một header upstream ra response của client hay không*. Hai mục đích khác nhau; việc ẩn header khỏi client không phải cách chuẩn để quyết định buffering.

### 3.6. Giới hạn của streaming

Kể cả khi `X-Accel-Buffering: no` có hiệu lực, thời điểm client nhìn thấy dữ liệu còn phụ thuộc:

- Ứng dụng/backend có gọi flush sau mỗi event không.
- Middleware có nén, gom body hoặc đợi đủ kích thước buffer không.
- Nginx có dùng filter khác hoặc bị chính sách proxy ghi đè không.
- CDN/load balancer đứng trước Nginx có buffer hoặc timeout riêng không.
- TLS, TCP congestion/flow control, HTTP/2 framing và ứng dụng client có tự buffer đầu ra không.

**`X-Accel-Buffering: no` không tạo một “đường ống zero-copy” và không bảo đảm thời gian truyền tuyệt đối.** Nó là một tín hiệu điều khiển cơ chế buffering response của Nginx khi được hỗ trợ và không bị bỏ qua.

## 4. `X-Accel-Redirect`: giao việc phục vụ tài nguyên cho Nginx

### 4.1. Bài toán file riêng tư

Giả sử người dùng yêu cầu tải báo cáo hóa đơn:

~~~text
GET /downloads/report-42
Cookie: session=...
~~~

Ứng dụng phải kiểm tra:

1. Session/token hợp lệ không?
2. Người dùng có quyền đọc báo cáo `report-42` không?
3. File báo cáo đã được tạo và thuộc đúng tổ chức/người dùng không?

Nếu ứng dụng sau đó phải đọc và gửi tệp vài GiB qua một HTTP response, nhiều worker/backend connection có thể bị giữ lâu vì client tải chậm. Nginx vốn có cơ chế phục vụ file tĩnh hiệu quả hơn ở tầng web server. Cách phân chia phù hợp là **ứng dụng quyết định quyền**, rồi **Nginx phục vụ file**.

Backend sau khi xác thực thành công có thể trả:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_private/reports/report-42.pdf

~~~

Nginx đọc header `X-Accel-Redirect`, sau đó chuyển xử lý **nội bộ** tới URI `/_private/reports/report-42.pdf`, theo cấu hình location tương ứng. Client không nhận 301/302 để tự truy cập URI này; trình duyệt tiếp tục nhận response từ URL `/downloads/report-42`.

Backend **không cần tự gửi nội dung file** trong response chứa `X-Accel-Redirect`. Phần body upstream nếu có không phải nội dung download cuối cùng trong cách triển khai này.

### 4.2. Luồng xác thực rồi tải file

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Ứng dụng
    participant F as File riêng tư
    C->>N: GET /downloads/report-42 + cookie
    N->>A: Chuyển request
    A->>A: Xác thực và phân quyền
    alt Không được phép
        A-->>N: 401 / 403
        N-->>C: Chuyển response lỗi
    else Được phép
        A-->>N: 200 + X-Accel-Redirect: /_private/reports/report-42.pdf
        N->>N: Internal redirect đến location có internal
        N->>F: Đọc file được chỉ định
        F-->>N: Bytes của file
        N-->>C: 200/206 và file bytes
    end
~~~

HTTP status cuối cùng còn tùy sự tồn tại của file, loại request và cấu hình: nếu file không tồn tại, Nginx có thể trả 404; nếu client yêu cầu một byte range hợp lệ và cơ chế phục vụ file hỗ trợ, response có thể là 206. `X-Accel-Redirect` không tự cam kết luôn trả 200.

### 4.3. Nginx phải có một location nội bộ

Ví dụ file thật nằm ở:

~~~text
/srv/app/private-files/reports/report-42.pdf
~~~

Cấu hình nằm trong một HTTP server:

~~~nginx
location /_private/ {
    internal;
    alias /srv/app/private-files/;
}
~~~

Khi backend gửi `X-Accel-Redirect: /_private/reports/report-42.pdf`, Nginx ánh xạ URI đến:

~~~text
/srv/app/private-files/reports/report-42.pdf
~~~

`alias` thay phần tiền tố URI `/_private/` bằng thư mục `/srv/app/private-files/`. Các dấu `/` cuối trong ví dụ được chọn nhất quán để tránh cách nối đường dẫn không mong muốn.

Directive `internal;` ngăn client bên ngoài yêu cầu trực tiếp location này. Nếu ai đó gọi:

~~~http
GET /_private/reports/report-42.pdf HTTP/1.1
Host: files.example.test
~~~

Nginx thông thường trả **404** vì location chỉ dành cho internal request. Nhưng internal redirect được phép đưa request vào location đó.

**Quan trọng:** `internal` không tự xác định user được tải báo cáo nào. Chính ứng dụng phải hoàn thành kiểm tra quyền trước khi phát header. `internal` chỉ ngăn truy cập trực tiếp qua URL public.

## 5. Cấu hình hoàn chỉnh: ứng dụng phân quyền, Nginx truyền file

Giả sử ứng dụng xác thực ở `127.0.0.1:9000`; các file đã được lưu dưới `/srv/app/private-files/`. Ví dụ lab dùng cổng 8088 để không ảnh hưởng dịch vụ HTTPS production.

~~~nginx
# Đặt trong context http (không lồng thêm http nếu file đã được include).
upstream download_app {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8088;
    server_name files.example.test;

    access_log /var/log/nginx/download.access.log;
    error_log /var/log/nginx/download.error.log warn;

    # Client chỉ gọi endpoint này.
    location /downloads/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        proxy_cache off;
        proxy_pass http://download_app;
    }

    # Không cho client trực tiếp truy cập URI nội bộ.
    location /_private/ {
        internal;
        alias /srv/app/private-files/;

        add_header Cache-Control "private, no-store" always;
    }
}
~~~

Ví dụ backend có thể xử lý `GET /downloads/report-42` như sau:

~~~text
1. Nhận cookie/token và xác định user/tenant.
2. Tra DB theo report ID, kiểm tra quyền đọc báo cáo.
3. Nếu không hợp lệ: trả 401/403/404 theo hợp đồng API.
4. Nếu hợp lệ: lấy đường dẫn lưu trữ đã được kiểm soát của báo cáo.
5. Trả 200 với header:
   X-Accel-Redirect: /_private/reports/report-42.pdf
   Không cần stream nội dung PDF từ ứng dụng.
~~~

Giả định backend biết cách ánh xạ report ID sang đường dẫn URI an toàn. Tên `report-42.pdf` không phải giá trị lấy trực tiếp từ một tham số tự do của client mà chưa được kiểm tra. Chương trình không nên cho phép người dùng chỉ định `../../../` hoặc URI nội bộ bất kỳ.

### File nào sẽ được tải?

| Client gọi | Ứng dụng trả | Nginx thực hiện |
| --- | --- | --- |
| `/downloads/report-42` và đã có quyền | `X-Accel-Redirect: /_private/reports/report-42.pdf` | Đọc file `/srv/app/private-files/reports/report-42.pdf` |
| `/downloads/report-42` nhưng không có quyền | `403` hoặc `404` theo chính sách | Chuyển response từ app; không phục vụ file |
| `/_private/reports/report-42.pdf` trực tiếp | Không cần gọi app | Trả 404 vì `internal` |
| `/downloads/report-42` đã có quyền nhưng file bị xóa | Header redirect nội bộ hợp lệ | Có thể trả 404 từ Nginx khi mở file |

Nếu file nằm trên máy khác và **Nginx không nhìn thấy filesystem đó**, cấu hình `alias` không tự tạo đường truyền đến máy chứa file. Cần dùng shared volume, object storage gateway hoặc kiến trúc khác, bảo đảm Nginx thật sự đọc được tài nguyên được ủy quyền.

### Có thể tối ưu phục vụ file

Nginx có thể dùng các cơ chế phục vụ tệp như `sendfile` trong môi trường hỗ trợ:

~~~nginx
# Ví dụ trong context http hoặc server phù hợp:
sendfile on;
~~~

Việc tối ưu thực tế còn phụ thuộc hệ điều hành, hệ thống tệp, TLS, lưu lượng và cấu hình gửi file. Không cần coi `sendfile on` là điều kiện bắt buộc để `X-Accel-Redirect` hoạt động.

Nginx cũng có thể xử lý request HTTP Range đối với file tĩnh trong điều kiện phù hợp, giúp download tiếp tục từ một vị trí xác định. Tuy nhiên, phải kiểm thử `206 Partial Content`, `Content-Range`, cache và trình tải thực tế; không mặc nhiên suy rằng mọi kiểu file backend đều hỗ trợ Range như nhau.

## 6. Bảo mật với `X-Accel-Redirect`: những điều không thể bỏ qua

### 6.1. `internal` là lớp bảo vệ, không phải cơ chế phân quyền

Một ứng dụng có lỗi phân quyền vẫn có thể phát `X-Accel-Redirect` tới file của người dùng khác. Nginx sẽ xử lý URI được ủy quyền trong phạm vi cấu hình, vì vậy **ứng dụng phải xác thực danh tính, quyền tài nguyên, tenant và trạng thái file** trước khi phát header.

Nguyên tắc an toàn:

1. Dùng một prefix nội bộ riêng, chẳng hạn `/_private/`, với directive `internal`.
2. Trỏ `alias` tới một thư mục tối thiểu cần thiết, không trỏ vô ý vào `/`, `/etc/` hoặc toàn bộ storage.
3. Không dùng trực tiếp path do client cung cấp làm `X-Accel-Redirect`; ánh xạ từ resource ID đã kiểm tra sang URI nội bộ được phép.
4. Chuẩn hóa/kiểm tra đường dẫn và tên file trước khi tạo header; đặc biệt cẩn thận với `..`, dấu phân cách, mã hóa URL và symlink.
5. Kiểm tra quyền đọc file của worker Nginx; worker không cần quyền ghi vào kho file chỉ để phục vụ download.
6. Tránh để thông tin đường dẫn nội bộ và thông tin nhạy cảm xuất hiện trong response public hoặc log không được bảo vệ.

Một location `internal` không tự ngăn các file symlink trỏ ra khỏi thư mục được dự kiến. Chính sách filesystem và, khi phù hợp, cấu hình kiểm soát symlink của Nginx cần được xem xét độc lập.

### 6.2. Không tin mọi upstream có thể trả X-Accel-Redirect

`X-Accel-Redirect` là **header điều khiển Nginx**, vì vậy backend gửi nó phải được xem là nguồn tin cậy theo đúng phạm vi. Nếu một backend ít tin cậy hoặc ứng dụng cho phép client điều khiển response header, nó có thể làm Nginx đi vào những internal location không nên được truy cập bằng cách đó.

Một cơ chế giới hạn là:

~~~nginx
location /untrusted-service/ {
    proxy_ignore_headers X-Accel-Redirect;
    proxy_pass http://127.0.0.1:9100;
}
~~~

Khi directive này có hiệu lực, Nginx **không xử lý** `X-Accel-Redirect` của response upstream đó như yêu cầu internal redirect. Nên kết hợp với việc không chia sẻ quyền truy cập filesystem nhạy cảm cho những thành phần không cần thiết.

**Không áp dụng `proxy_ignore_headers X-Accel-Redirect;` tại route tải file được ủy quyền** nếu chính route đó đang cần header hoạt động. Đây là lựa chọn dành cho một ngữ cảnh khác, khi cần chủ động vô hiệu hóa khả năng điều khiển internal redirect từ upstream.

### 6.3. Tên file tải xuống và response headers

Ứng dụng có thể muốn người dùng nhận tên file có ý nghĩa thông qua `Content-Disposition`, và định dạng file qua `Content-Type`. Khi có internal redirect, Nginx xử lý response cuối cùng tại tài nguyên đích; **không nên giả định mọi header của response upstream ban đầu được giữ nguyên trong mọi tình huống**.

Hãy kiểm tra response cuối cùng bằng `curl -i` và đặt những header cần thiết trong internal location hoặc thiết kế cơ chế truyền metadata đáng tin phù hợp. Không chèn trực tiếp tên file có ký tự điều khiển vào HTTP header; với tên file quốc tế hóa, cần cân nhắc cú pháp `filename*` theo chuẩn HTTP.

Với tài nguyên riêng tư, có thể đặt:

~~~nginx
location /_private/ {
    internal;
    alias /srv/app/private-files/;
    add_header Cache-Control "private, no-store" always;
}
~~~

Đây là tín hiệu chính sách HTTP cho cache ở phía client/proxy; nó **không tự mã hóa file trên đĩa** hoặc ngăn mọi hình thức lưu tạm nội bộ. Cần đánh giá thêm quyền file, volume và chính sách lưu dữ liệu của hệ thống.

### 6.4. Không biến endpoint download thành open redirect hoặc file gateway tùy ý

Ví dụ nguy hiểm về mặt thiết kế:

~~~text
Client: GET /downloads?path=/_private/other-tenant/secret.pdf
Backend: X-Accel-Redirect = giá trị query path do client cung cấp
~~~

Nếu backend không kiểm tra quyền và giới hạn URI, Nginx có thể bị dùng để phục vụ file ngoài phạm vi của người gọi. Đúng hơn là:

~~~text
Client: GET /downloads/report-42
Backend: tra report-42 trong cơ sở dữ liệu và kiểm tra quyền
Backend: ánh xạ report-42 -> URI nội bộ trong tập file cho phép
Backend: trả X-Accel-Redirect cho URI đã được kiểm soát
~~~

Nên ghi audit log về **resource ID, người dùng/tenant đã được xác minh và kết quả phân quyền**, thay vì chỉ ghi một đường dẫn file.

## 7. Vì sao X-Accel-Redirect không phải HTTP redirect?

Đối với HTTP redirect thông thường:

~~~http
HTTP/1.1 302 Found
Location: /new-url
~~~

Client có thể gửi **request thứ hai** đến `/new-url`; URL có thể thay đổi và request thứ hai có thể phải xác thực lại.

Đối với `X-Accel-Redirect`:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_private/reports/report-42.pdf
~~~

Header được Nginx xử lý **bên trong request hiện tại**. Client không cần truy cập trực tiếp URI `/_private/` và không thấy một response 302 chỉ vì ứng dụng gửi `X-Accel-Redirect`.

| Điểm so sánh | `return 302` / HTTP `Location` | `X-Accel-Redirect` |
| --- | --- | --- |
| Ai thực hiện bước tiếp theo? | Client (nếu theo redirect) | Nginx |
| Client thấy URL mới? | Thường có | Không |
| Số request client tạo? | Có thể thêm request | Không cần thêm request |
| Có thể đi tới location `internal`? | Client không được quyền truy cập trực tiếp | Có, nếu URI và cấu hình cho phép |
| Dùng để phục vụ file riêng tư sau khi app cấp quyền? | Có thể thiết kế bằng URL ký số riêng | Rất phù hợp với mô hình Nginx đọc file |
| Backend vẫn phải kiểm tra quyền? | Tùy kiến trúc | **Có**, trước khi phát header |

`X-Accel-Redirect` cũng khác `rewrite` và `try_files`: `rewrite` thay URI theo quy tắc cấu hình; `try_files` kiểm tra file theo các ứng viên; `X-Accel-Redirect` để **upstream phản hồi bằng một URI nội bộ** sau khi ứng dụng đã thực hiện quyết định của mình.

## 8. Quan hệ với caching, buffering và tải file lớn

`X-Accel-Buffering` và `X-Accel-Redirect` không phải cơ chế cache. Có thể hiểu qua ba lớp:

| Cơ chế | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- |
| Response buffering | Có đọc trước/đệm byte response cho request hiện tại không? | `proxy_buffering on/off`, `X-Accel-Buffering: no` |
| Internal redirect | Tài nguyên nào sẽ tạo response cuối cùng? | `X-Accel-Redirect: /_private/report.pdf` |
| Proxy cache | Có lưu response để phục vụ những request về sau không? | `proxy_cache`, `proxy_cache_path` |

Trong ví dụ SSE, tắt buffering giúp event đi tới client sớm, còn cache thường phải tắt hoặc kiểm soát đặc biệt.

Trong ví dụ private download, backend chỉ gửi header; Nginx phục vụ file nội bộ. Vì vậy các thiết lập **response buffering của chặng proxy backend** không phải cách chính để tối ưu việc Nginx đọc file tĩnh sau internal redirect. Hãy xem xét cấu hình static file serving, tốc độ client, file permissions và HTTP caching ở location đích.

Nếu một endpoint công khai có thể cache, cần quyết định điều đó dựa trên quyền và dữ liệu. **Không cache tùy tiện response xác thực phụ thuộc cookie, Authorization hoặc tenant**, kể cả khi backend dùng `X-Accel-Redirect`. Cũng không mặc định rằng bật `proxy_buffering on` sẽ lưu response cho người dùng kế tiếp.

## 9. Quan sát và kiểm chứng X-Accel-Buffering trong thực tế

### 9.1. Cách kiểm thử SSE đúng

Giả sử Nginx nghe tại `127.0.0.1:8088` với host `app.example.test` và route `/api/events`. Backend phải thực sự phát event cách nhau khoảng vài giây.

~~~bash
curl -i -N --http1.1 \
  --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/api/events
~~~

`-N` hoặc `--no-buffer` tắt buffering đầu ra của chính `curl`. Khi kiểm tra, ghi lại **thời điểm backend flush event** và **thời điểm client nhìn thấy event**.

Thực hiện các phép thử có kiểm soát:

1. Backend không phát `X-Accel-Buffering`, Nginx có `proxy_buffering on`.
2. Backend phát `X-Accel-Buffering: no`, Nginx vẫn có `proxy_buffering on` và không ignore header.
3. Nginx đặt `proxy_ignore_headers X-Accel-Buffering;` để so sánh.
4. Nginx trực tiếp đặt `proxy_buffering off` tại location SSE.

Nếu không có sự khác biệt rõ rệt, kiểm tra kích thước event, flush tại ứng dụng, compression, các tầng CDN, trình client và cấu hình Nginx đang nạp. Không tự kết luận header sai chỉ vì một lần quan sát chưa có thay đổi.

### 9.2. Không tìm header bằng cách chỉ nhìn response client

Do Nginx có thể tiêu thụ `X-Accel-Buffering` như header nội bộ, lệnh `curl -i` tới Nginx **có thể không hiển thị nó**. Khi cần xác minh backend thực sự phát header, kiểm tra response trực tiếp ở backend trong môi trường thử nghiệm hoặc sử dụng log/trace nội bộ.

Có thể ghi nhận một số upstream response header qua biến Nginx như `$upstream_http_x_accel_buffering` khi phù hợp, nhưng cần kiểm tra cấu hình và tránh đưa thông tin không cần thiết vào access log công khai.

### 9.3. Phân biệt timeout và buffering

Nếu client SSE bị ngắt sau khoảng 60 giây im lặng, nguyên nhân có thể là `proxy_read_timeout` hoặc timeout của proxy khác. Nếu event đến muộn nhưng kết nối vẫn mở, nguyên nhân có thể là buffering/flush. Đây là **hai nhóm triệu chứng khác nhau**.

Nên đo đồng thời:

| Dấu hiệu | Có thể gợi ý |
| --- | --- |
| Event được nhận thành từng cụm, không đều | Buffering ở backend, Nginx, CDN hoặc client |
| Kết nối bị đóng khi lâu không có byte mới | Idle/read timeout |
| Backend gửi event đúng nhịp nhưng client nhận muộn | Cần kiểm tra proxy/filter ở giữa |
| Nginx log 502/504 | Vấn đề upstream/timeout/giao thức; xem error log |
| Client nhìn thấy header HTTP 200 nhưng không thấy event | Chưa flush, buffering, hoặc backend không phát dữ liệu |

## 10. Quan sát và kiểm chứng X-Accel-Redirect

### 10.1. Kiểm tra ba kịch bản bắt buộc

Với ví dụ ở mục 5, nên thử:

1. **Người dùng có quyền:** gọi `/downloads/report-42`, xác nhận response chứa đúng file và metadata cần thiết.
2. **Người dùng không có quyền:** gọi cùng endpoint, xác nhận chỉ nhận response lỗi theo hợp đồng ứng dụng, không rò rỉ file.
3. **Truy cập trực tiếp URI nội bộ:** gọi `/_private/reports/report-42.pdf`, xác nhận bị từ chối (thông thường là 404).

Lệnh ví dụ dành cho lab:

~~~bash
# Yêu cầu tải file qua endpoint ứng dụng. Thêm cookie/token lab hợp lệ nếu cần.
curl -i \
  --resolve files.example.test:8088:127.0.0.1 \
  http://files.example.test:8088/downloads/report-42

# Thử truy cập đường dẫn nội bộ từ bên ngoài.
curl -i \
  --resolve files.example.test:8088:127.0.0.1 \
  http://files.example.test:8088/_private/reports/report-42.pdf
~~~

Đối với file lớn hoặc nhị phân, không nên in toàn bộ body lên terminal. Có thể chỉ xem header bằng `curl -I` khi backend hỗ trợ HEAD đúng cách, hoặc dùng `curl -D headers.txt -o downloaded.pdf ...` **trong thư mục thử nghiệm được phép**. GET và HEAD có thể đi qua các nhánh ứng dụng khác nhau; nếu chỉ kiểm thử HEAD, chưa chắc đã xác minh được luồng GET.

Đối với một file có hỗ trợ byte ranges, có thể kiểm tra một phần:

~~~bash
curl -i \
  -H "Range: bytes=0-99" \
  --resolve files.example.test:8088:127.0.0.1 \
  http://files.example.test:8088/downloads/report-42
~~~

Nếu file thực sự được Nginx phục vụ theo cơ chế range, response phù hợp có thể là `206 Partial Content` với `Content-Range` hợp lệ. Không coi mọi phản hồi khác 206 là lỗi nếu route/ứng dụng hoặc điều kiện file không hỗ trợ range.

### 10.2. Tách lỗi xác thực khỏi lỗi file

| Kết quả | Hướng kiểm tra |
| --- | --- |
| App trả 401/403 | Session/token, kiểm tra quyền ở ứng dụng; chưa tới bước phục vụ file |
| Client nhận 404 khi gọi URI `/_private/...` trực tiếp | `internal` đang chặn truy cập ngoài như dự kiến |
| Có quyền nhưng client nhận 404 | Đường dẫn trong `X-Accel-Redirect`, `alias`, file tồn tại/quyền đọc |
| Có quyền nhưng client nhận 403 | Quyền file/thư mục, policy ở location hoặc hệ thống tệp |
| Tải sai file | Lỗi ánh xạ resource ID → URI nội bộ, normalize/path traversal, dữ liệu tenant |
| Nội dung sai `Content-Type` hoặc tên file | Response headers cuối ở internal location và metadata của backend |
| Download rất chậm | Tốc độ client, đĩa, sendfile, TLS, range, I/O và khả năng đọc file |
| Đường dẫn nội bộ lộ trong response | Kiểm tra cách proxy xử lý header và các header được expose/log |

### 10.3. Nginx logs chưa kể hết câu chuyện

Một request tải file qua `X-Accel-Redirect` có thể gồm cả **upstream authorization response** và **giai đoạn nội bộ phục vụ file**. Trạng thái cuối `$status` phản ánh response thực gửi client; các biến upstream có thể phản ánh việc đã liên hệ backend.

Muốn tìm nguyên nhân cần:

- Access log Nginx: request URI ban đầu, status cuối, thời gian, số byte gửi.
- Error log Nginx: lỗi mở file, quyền truy cập, URI nội bộ, lỗi upstream.
- Application log: user/tenant đã xác thực, resource ID, quyết định phân quyền, URI nội bộ được chọn (ở log giới hạn quyền).
- Kiểm tra filesystem: file thật, quyền đọc, volume mount và symlink.

Tránh ghi token, cookie hoặc đường dẫn chứa thông tin nhạy cảm vào log công khai. Một mã request dùng chung giữa Nginx và ứng dụng giúp nối các giai đoạn của cùng request mà không cần log dữ liệu mật.

## 11. Khi nào dùng hai X-Accel header và khi nào không?

| Bài toán | Lựa chọn nên cân nhắc | Vì sao |
| --- | --- | --- |
| JSON API ngắn, thông thường | Giữ response buffering mặc định | Giúp tách backend khỏi client đọc chậm |
| SSE cần đẩy từng sự kiện | `X-Accel-Buffering: no` từ app hoặc `proxy_buffering off` tại location | Tránh gom event ngoài ý muốn |
| Response streaming chỉ xuất hiện có điều kiện trên cùng route | Backend điều khiển bằng `X-Accel-Buffering` | Chính ứng dụng biết response cụ thể nào cần stream |
| Upload body lớn từ client lên app | `proxy_request_buffering`, body/temp limits | `X-Accel-Buffering` không điều khiển chiều request |
| Tải báo cáo riêng tư nằm trên đĩa Nginx | `X-Accel-Redirect` + location `internal` + `alias` | Ứng dụng cấp quyền, Nginx truyền file |
| Ảnh công khai từ thư mục tĩnh | `root`, `alias`, `try_files` | Không cần app xác thực từng lần |
| File lưu ở object storage khác host | Signed URL hoặc gateway/truy cập storage phù hợp | `alias` chỉ đọc được file/volume mà Nginx truy cập được |
| Backend không đáng tin có thể điều khiển response headers | `proxy_ignore_headers X-Accel-Redirect` nếu không cần chức năng | Không cấp khả năng điều hướng tới URI nội bộ ngoài ý muốn |
| Muốn trình duyệt chuyển sang URL khác | HTTP 3xx/`Location` | `X-Accel-Redirect` không làm client đổi URL |

## 12. Bài tập dự đoán hành vi

### Bài 1 — Buffering có bị tắt không?

Xét location:

~~~nginx
location /events/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Backend trả `Content-Type: text/event-stream` và `X-Accel-Buffering: no`.

**Câu hỏi:** Nginx có thể chuyển event tới client sớm hơn so với mặc định không? Header này có làm `proxy_request_buffering` chuyển thành `off` không?

**Đáp án:** có thể có, nếu Nginx xử lý header và không bị `proxy_ignore_headers` vô hiệu hóa. Header yêu cầu tắt **response** buffering, không thay đổi request buffering.

### Bài 2 — `proxy_ignore_headers` làm gì?

~~~nginx
location /events/ {
    proxy_buffering on;
    proxy_ignore_headers X-Accel-Buffering;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Backend tiếp tục trả `X-Accel-Buffering: no`.

**Đáp án:** Nginx bỏ qua tác động điều khiển của header đó; không thể trông chờ backend tắt buffering bằng `X-Accel-Buffering` tại location này. Muốn đảm bảo route chuyển response dần theo chủ đích của cấu hình, có thể đặt `proxy_buffering off` trực tiếp và kiểm tra toàn bộ các tầng.

### Bài 3 — URI nội bộ ánh xạ tới file nào?

~~~nginx
location /_files/ {
    internal;
    alias /data/private/;
}
~~~

Ứng dụng trả:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /_files/invoices/2026-12.pdf

~~~

**Câu hỏi:** file nào được Nginx mở, và client có thể dùng trực tiếp URL `/_files/invoices/2026-12.pdf` không?

**Đáp án:** Nginx dự kiến mở `/data/private/invoices/2026-12.pdf`. Client trực tiếp gọi URI nội bộ bị `internal` chặn, thông thường nhận 404. Khi đi qua endpoint ứng dụng được cấp quyền, internal redirect vẫn có thể phục vụ file đó.

### Bài 4 — Header X-Accel-Redirect có phải đã cấp quyền?

Một ứng dụng trả `X-Accel-Redirect: /_files/tenant-B/secret.pdf` dù người gọi thuộc tenant A.

**Phân tích:** đó là lỗi phân quyền hoặc lỗi ánh xạ tài nguyên nghiêm trọng ở backend. `internal` không cứu được trường hợp backend **đã phát** URI nội bộ không hợp lệ; Nginx được yêu cầu phục vụ tài nguyên mà ứng dụng đã “ủy quyền” một cách sai lầm. Cần kiểm tra ownership/tenant, sanitize URI, giới hạn tập đường dẫn được phép và ghi audit.

### Bài 5 — Nginx khỏe nhưng download 404

User đã đăng nhập và được ứng dụng chấp thuận tải `report-42`, nhưng client vẫn nhận 404. Backend log cho biết đã trả `X-Accel-Redirect`.

**Đáp án gợi ý:** đối chiếu giá trị URI trong header với location `internal`, kiểm tra `alias` có dấu `/` phù hợp, file có thật trên host/container đang chạy Nginx hay không, quyền đọc của worker và symlink/mount. 404 cũng có thể do URI redirect không khớp location; đừng tự kết luận lỗi xác thực chỉ từ mã status cuối.

### Bài 6 — Thiết kế hệ thống báo cáo có SSE và download

Một ứng dụng tạo báo cáo lâu và muốn:

1. Client xem tiến độ mỗi vài giây.
2. Sau khi hoàn tất, người dùng đã được phân quyền tải PDF 2 GiB.
3. File PDF nằm trên volume mà Nginx đọc được.

**Thiết kế gợi ý:** dùng endpoint SSE với response streaming và `X-Accel-Buffering: no` (hoặc tắt `proxy_buffering` tại route), có heartbeat và timeout hợp lý. Khi hoàn tất, client gọi endpoint download; backend kiểm tra quyền đối với đúng report ID, rồi trả `X-Accel-Redirect` tới URI nội bộ có `internal` và `alias`. Nginx phục vụ PDF, ứng dụng không phải stream toàn bộ file cho client. Không dùng `X-Accel-Redirect` như cách thay thế xác thực hoặc dùng `X-Accel-Buffering` để giới hạn kích thước upload.

## 13. Quy trình kiểm tra trước khi vận hành

Trong môi trường có quyền truy cập Nginx, kiểm tra binary, cấu hình và đường dẫn thực tế:

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` giúp nhận diện phiên bản và module liên quan; `nginx -t` kiểm tra cú pháp và một số điều kiện mở file; `nginx -T` in các file cấu hình đã include. **`nginx -t` thành công không chứng minh backend đã phát header đúng, file private đã tồn tại hay quyền download an toàn.**

Đầu ra `nginx -T` có thể lộ địa chỉ nội bộ hoặc dữ liệu nhạy cảm trong cấu hình; cần giữ trong phạm vi thích hợp. Không chạy thử các lệnh reload/thay đổi cấu hình production chỉ để thực hành bài này.

Danh sách kiểm tra thực tế:

- **Đối với streaming:** backend flush dữ liệu, `X-Accel-Buffering` không bị ignore ngoài ý muốn, proxy/filter khác không buffer, cache phù hợp, thời gian giữa các event nhỏ hơn timeout khi cần.
- **Đối với private download:** backend xác thực/phân quyền, URI nội bộ được tạo từ dữ liệu đã kiểm soát, location có `internal`, `alias` đúng thư mục và đủ quyền đọc, truy cập trực tiếp bị chặn, response cuối và tên file đúng.
- **Đối với vận hành:** log Nginx và backend có correlation ID, phân biệt status ứng dụng với status cuối, kiểm tra độ trễ và tài nguyên Nginx, không ghi bí mật ra log.

## 14. Kết luận

Hai header có tên gần nhau nhưng giải quyết hai bài toán độc lập:

**`X-Accel-Buffering` là tín hiệu về cách chuyển response body.** Nó giúp backend báo cho Nginx rằng một phản hồi cụ thể cần truyền dần, đặc biệt hữu ích cho SSE; nó không tạo request mới và không điều khiển chiều request body.

**`X-Accel-Redirect` là tín hiệu chuyển xử lý nội bộ.** Nó cho phép ứng dụng đưa ra quyết định quyền truy cập trước, sau đó giao Nginx phục vụ file hoặc tài nguyên qua location được bảo vệ; nó không phải HTTP 302 và không thay thế kiểm tra quyền ở ứng dụng.

Điểm chung là **Nginx chỉ nên tin các response header điều khiển từ backend được thiết kế và kiểm soát phù hợp**. Khi phân biệt đúng buffering, internal redirect, quyền tài nguyên và cache, hệ thống reverse proxy có thể vừa truyền dữ liệu đúng thời điểm vừa phục vụ file lớn hiệu quả mà không làm suy yếu ranh giới bảo mật.
