# Hành vi khi một phần hoặc toàn bộ upstream ngừng hoạt động trong Nginx

## 1. Reverse proxy còn hoạt động không có nghĩa ứng dụng còn khả dụng

Giả sử Nginx công khai API ở `https://api.example.test` và chuyển request tới hai bản sao ứng dụng:

~~~nginx
# Khối này được đặt bên trong context http.
upstream api_pool {
    server 10.42.0.11:8080;
    server 10.42.0.12:8080;
}

server {
    listen 8088;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Khi **API-A** ngừng hoạt động nhưng **API-B** vẫn phục vụ, Nginx có cơ hội gửi request sang API-B. Tuy nhiên, kết quả còn phụ thuộc loại lỗi, thời điểm phát hiện lỗi, cấu hình thử lại và việc request đã được gửi đi bao nhiêu dữ liệu.

Khi **cả API-A và API-B** không thể phục vụ, Nginx vẫn có thể lắng nghe trên cổng công khai, trả một trang tĩnh hoặc báo tình trạng của chính Nginx. Điều đó không đồng nghĩa endpoint `/api/` còn hoạt động: không còn backend phù hợp để xử lý nghiệp vụ.

Trong module **NETWORK_PROXY_NGINX**, đây là kiến thức nền tảng khi triển khai reverse proxy, virtual host, upstream, cân bằng tải, TLS/HTTPS, WebSocket, gRPC, cache, rate limit, logging và chẩn đoán lỗi trước nhiều backend.

**Sau bài học**, người học có thể:

1. Phân biệt mất một phần thành viên upstream với mất toàn bộ nhóm.
2. Giải thích cơ chế phát hiện lỗi thụ động qua `max_fails` và `fail_timeout`.
3. Dự đoán khi nào `proxy_next_upstream` có thể thử backend khác và khi nào không.
4. Phân biệt các tình huống thường dẫn tới 502, 503, 504 và response lỗi do ứng dụng trả.
5. Thiết kế cách thử nghiệm từng trạng thái, quan sát `$upstream_addr`, `$upstream_status` và bảo vệ nghiệp vụ trước retry không an toàn.

## 2. Bốn trạng thái của một nhóm upstream

Một upstream có tên là **nhóm ứng viên backend**. Nó không phải một máy chủ tự chữa được mọi lỗi. Với hai thành viên A và B:

| Trạng thái | Ví dụ | Hành vi có thể thấy |
| --- | --- | --- |
| **Cả hai khỏe** | A, B chấp nhận kết nối và xử lý route | Request được phân phối theo thuật toán và khả năng phục vụ |
| **Một thành viên lỗi** | A không thể kết nối, B khỏe | Một số request ban đầu gặp lỗi hoặc chậm; request có thể được thử sang B nếu đủ điều kiện |
| **Tất cả thành viên lỗi** | A, B đều không thể xử lý | Request cần upstream thất bại; Nginx trả lỗi gateway hoặc chuyển sang fallback đã cấu hình |
| **Thành viên hồi phục** | A bắt đầu phục vụ trở lại | Nginx có thể đưa A trở lại luồng chọn backend sau thời gian đánh giá lỗi, nhưng request mới vẫn cần được kiểm chứng |

**Lưu ý:** "ngừng hoạt động" cần được mô tả cụ thể. Một backend có thể:

- Tắt hoàn toàn nên kết nối bị từ chối.
- Không có đường mạng nên kết nối bị timeout.
- Chấp nhận kết nối nhưng không gửi response đúng thời gian.
- Gửi response HTTP `503 Service Unavailable` có chủ đích.
- Trả `200 OK` cho một route nhưng phụ thuộc database đã hỏng.
- Có lỗi ở một API endpoint trong khi những endpoint khác vẫn chạy.

Nginx không mặc nhiên biết tất cả những trạng thái nghiệp vụ này. Phần lớn cơ chế failover HTTP upstream thông thường quan sát **lỗi giao tiếp và các điều kiện HTTP được cấu hình**, chứ không kiểm tra đầy đủ sức khỏe của hệ thống ứng dụng.

### Luồng xử lý khái niệm

~~~mermaid
flowchart TD
    C["Client yêu cầu /api/..."] --> N["Nginx chọn location và upstream"]
    N --> P{"Có backend phù hợp?"}
    P -->|"Có"| B["Thử một backend"]
    P -->|"Không"| E["Không thể proxy; lỗi gateway/fallback"]
    B --> R{"Kết quả backend"}
    R -->|"Response hợp lệ"| S["Chuyển response tới client"]
    R -->|"Lỗi kết nối/timeout hoặc status được cấu hình thử lại"| T{"Retry còn được phép?"}
    T -->|"Có"| B2["Thử backend khác"]
    T -->|"Không"| F["Trả kết quả lỗi cuối"]
    B2 --> R2{"Kết quả tiếp theo"}
    R2 -->|"Thành công"| S
    R2 -->|"Vẫn lỗi"| F
~~~

Sơ đồ đơn giản hóa các phase thực thi. Trong thực tế, request body, response headers đã gửi, timeout, phương thức HTTP, số lần retry và trạng thái chọn backend đều ảnh hưởng khả năng chuyển sang thành viên khác.

## 3. Khi chỉ một phần upstream ngừng hoạt động

### 3.1. Ví dụ hai backend, một backend bị tắt

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080;
    server 10.42.0.12:8080;
}
~~~

Giả sử A (`10.42.0.11`) dừng tiến trình ứng dụng, còn B (`10.42.0.12`) phục vụ bình thường. Nếu Nginx chọn A cho request tiếp theo, kết nối tới A có thể bị từ chối. Tùy `proxy_next_upstream` và điều kiện request, Nginx có thể thử B.

Quan sát trên client có thể khác nhau:

| Tình huống | Kết quả khả dĩ |
| --- | --- |
| Chọn B ngay | Request có thể thành công không có độ trễ do A |
| Chọn A, lỗi được phép retry, sau đó chọn B | Client có thể vẫn nhận 200 nhưng thời gian phản hồi tăng |
| Chọn A, retry bị cấm hoặc không còn ứng viên | Client có thể nhận lỗi 502/504 |
| Backend A trả status ứng dụng không thuộc nhóm retry | Nginx thường chuyển response từ A thay vì tự chọn B |

Do đó, **"còn một backend khỏe" không đồng nghĩa "client không bao giờ nhìn thấy lỗi"**. Cũng không thể chỉ nhìn tỷ lệ response 200 rồi kết luận không có backend nào đã gặp sự cố.

### 3.2. Thất bại thụ động và thời điểm đánh giá

Nginx thông thường không biết A hỏng ngay tại thời điểm tiến trình A tắt. Một số request phải thử đến A rồi gặp lỗi thì cơ chế **passive failure detection** mới có thông tin.

Điều đó có hai hệ quả:

1. Request đầu tiên hoặc những request trong khoảng chuyển trạng thái có thể phải chịu timeout/kết nối lỗi.
2. Khi backend vừa hồi phục, Nginx có thể phải đợi cơ chế đánh giá và những request tiếp theo mới xác nhận backend thực sự dùng được.

Mức độ ảnh hưởng còn phụ thuộc thuật toán cân bằng tải, số worker, nhóm upstream có shared zone không, cấu hình retry và trạng thái các thành viên khác.

## 4. `max_fails` và `fail_timeout`: đánh giá lỗi thụ động

Một cách cấu hình phổ biến:

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 max_fails=2 fail_timeout=10s;
}
~~~

Hai tham số có ý nghĩa:

| Tham số | Ý nghĩa |
| --- | --- |
| `max_fails=2` | Số lần thử không thành công được phép xảy ra trong khoảng `fail_timeout` trước khi đánh giá backend không khả dụng |
| `fail_timeout=10s` | Khoảng thời gian dùng để đếm những lần không thành công và khoảng thời gian backend được coi là không khả dụng sau khi vượt ngưỡng |

Đây **không phải** cam kết "mỗi 10 giây Nginx chủ động gọi health check đúng hai lần". Nginx dựa trên các request thực và các điều kiện thất bại mà HTTP upstream module coi là không thành công.

### 4.1. Một HTTP status có luôn được coi là thất bại không?

Không. Cần phân biệt **response xấu đối với nghiệp vụ** với **lần thử không thành công để đánh giá upstream**.

Theo cơ chế upstream HTTP:

- `error`, `timeout` và `invalid_header` là những loại lỗi đáng chú ý; chúng được coi là unsuccessful attempts theo quy tắc của Nginx.
- Các status như `http_500`, `http_502`, `http_503`, `http_504`, `http_429` tham gia điều kiện unsuccessful attempts khi được liệt kê theo chính sách `proxy_next_upstream` tương ứng.
- `http_403` và `http_404` không được dùng làm tiêu chí đánh giá một backend chết theo quy tắc unsuccessful attempts đó.

Ví dụ ứng dụng trả 404 vì khách hàng tìm một đơn hàng không tồn tại: đó không phải lý do để loại backend khỏi nhóm. Nếu cấu hình tự gắn trạng thái "backend hỏng" cho mọi 4xx, hệ thống sẽ hiểu sai các lỗi bình thường của API.

### 4.2. Trường hợp upstream chỉ có một backend

~~~nginx
upstream single_api {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
}
~~~

Với **upstream chỉ có một server**, Nginx xử lý đặc biệt: các tham số `max_fails` và `fail_timeout` được bỏ qua và server đó không bị đánh dấu unavailable theo cách thông thường. Không có backend thứ hai để failover, nên cấu hình này **không tạo tính sẵn sàng cao**.

Muốn có khả năng chuyển lưu lượng khi một backend mất kết nối, trước hết cần nhiều backend thực sự có khả năng xử lý cùng workload, hoặc một phương án dự phòng phù hợp.

### 4.3. Nhiều worker và shared state

~~~nginx
upstream api_pool {
    zone api_pool 64k;
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 max_fails=2 fail_timeout=10s;
}
~~~

`zone` cấp một vùng nhớ chia sẻ để các worker dùng chung cấu hình và trạng thái runtime của upstream. Cơ chế này hữu ích khi muốn nhiều worker cùng nhìn thấy trạng thái thành viên; các chi tiết khả dụng phụ thuộc phiên bản và cấu hình Nginx.

Không nên suy đoán số lần request gặp lỗi chỉ từ `max_fails` nếu không biết số worker, thuật toán chọn backend và trạng thái shared zone thực tế.

### 4.4. Những điều tham số này không giải quyết

Chúng không tự:

- Gọi `GET /ready` mỗi vài giây.
- Kiểm tra kết nối database, hàng đợi hay phụ thuộc nghiệp vụ.
- Xác minh backend triển khai đúng phiên bản API.
- Phát hiện mọi response trả 200 nhưng dữ liệu sai.
- Ngăn một request POST bị thực thi hai lần khi client hoặc proxy thử lại.

Nginx Open Source thông thường dựa chủ yếu vào **kiểm tra thụ động** trong upstream HTTP. Các hình thức health check chủ động có thể cần phiên bản/sản phẩm/module cụ thể hoặc hệ thống giám sát/điều phối bên ngoài; không nên mặc định một directive health-check bất kỳ có sẵn trên mọi bản Nginx.

## 5. `proxy_next_upstream`: khi nào chuyển sang backend khác?

Directive này quy định **các điều kiện mà Nginx được phép thử upstream tiếp theo** khi một lần thử hiện tại có vấn đề.

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_connect_timeout 2s;
    proxy_send_timeout 15s;
    proxy_read_timeout 15s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
~~~

Trong cấu hình trên:

- `error`: một số lỗi kết nối, gửi request hoặc đọc response từ upstream có thể cho phép chuyển sang máy khác.
- `timeout`: các timeout phù hợp khi giao tiếp upstream có thể cho phép retry.
- `http_502 http_503 http_504`: khi backend trả những HTTP status này, Nginx có thể coi đó là điều kiện chuyển sang một backend khác.
- `proxy_next_upstream_tries 2;`: giới hạn tổng số lần thử kết nối upstream cho request này ở mức hai, thay vì thử vô hạn.
- `proxy_next_upstream_timeout 5s;`: giới hạn cửa sổ thời gian dành cho việc thử các upstream theo cơ chế này.

Đây **không phải** bảo đảm tổng thời gian request luôn nhỏ hơn 5 giây: các giai đoạn đọc request từ client, gửi response về client hoặc hành vi timeout khác có thể ảnh hưởng thời gian toàn bộ.

### 5.1. Phân biệt lỗi transport và response nghiệp vụ

| Kết quả ở backend thứ nhất | Cấu hình ví dụ có thể retry? | Bình luận |
| --- | --- | --- |
| Không kết nối được | Có thể | Phụ thuộc request còn cho phép chuyển tiếp |
| Kết nối hoặc đọc upstream bị timeout | Có thể | Bị ràng buộc bởi timeout, số lần thử và trạng thái đã gửi |
| Backend trả HTTP 502 | Có thể | Vì đã liệt kê `http_502` |
| Backend trả HTTP 503 | Có thể | Vì đã liệt kê `http_503` |
| Backend trả HTTP 504 | Có thể | Vì đã liệt kê `http_504` |
| Backend trả HTTP 500 | Không theo phần status trong ví dụ | `http_500` chưa được liệt kê |
| Backend trả HTTP 404 | Không theo chính sách ví dụ | Thường là kết quả route/resource |
| Backend trả HTTP 409 | Không | Xung đột nghiệp vụ không phải lỗi upstream |
| Backend trả 200 nhưng dữ liệu sai | Không tự phát hiện | Cần kiểm tra logic ứng dụng và monitoring |

Nếu ứng dụng trả 503 vì bảo trì có chủ đích, retry có thể giúp khi backend khác sẵn sàng. Nhưng nếu **tất cả backend** cùng quá tải, việc retry có thể tăng tổng số request mà các backend phải xử lý. Hãy giới hạn số lần thử, thời gian và đánh giá tải thực.

### 5.2. Điều kiện quan trọng: response đã gửi cho client chưa?

Nginx không thể âm thầm thay một response đã bắt đầu gửi body cho client bằng một response đầy đủ từ backend khác. Vì vậy retry upstream có thể không xảy ra nếu việc truyền response tới client đã bắt đầu.

Ví dụ SSE có connection kéo dài: backend đã gửi các sự kiện và client đã nhận chúng. Nếu backend chết giữa luồng, proxy không thể đơn giản gửi lại đầu luồng từ một backend khác mà giả vờ dữ liệu liên tục. Cần cơ chế nối lại stream ở client và ứng dụng, có thể dựa trên event ID hoặc replay phù hợp.

### 5.3. Tránh tăng tải bằng retry không kiểm soát

Giả sử nhận 1.000 request/giây trong lúc cả hai backend chậm. Nếu mỗi request được thử hai lần, backend có thể phải chịu gần 2.000 lần thử trong tình huống xấu. Đây là ví dụ minh họa, không phải dự báo chính xác số kết nối trên mọi cấu hình.

Thiết kế đáng tin cậy cần phối hợp:

- Số lần và thời gian retry hữu hạn.
- Timeout kết nối/đọc hợp lý.
- Hạn chế lưu lượng bất thường trước khi proxy.
- Giám sát backlog, số kết nối, tỉ lệ lỗi và năng lực xử lý thực tế.
- Backoff và circuit breaker ở tầng phù hợp khi nhiều hệ thống cùng retry.
- Phân biệt request đọc dữ liệu và request có tác dụng phụ.

## 6. Khi toàn bộ upstream không còn khả dụng

Giả sử cả A và B đều ngừng phục vụ. Nginx vẫn đang chạy và chấp nhận HTTP connection từ client. Sau đó:

1. Nginx chọn `location /api/`.
2. Nginx tìm một backend trong `api_pool` phù hợp để thử.
3. Nếu không có backend còn khả dụng hoặc tất cả lần thử phù hợp đều thất bại, Nginx không thể lấy response hợp lệ từ ứng dụng.
4. Client nhận lỗi gateway/timeout, hoặc một response dự phòng **nếu đã cấu hình rõ**.

### 6.1. Mã status quan sát được có thể khác nhau

| Dấu hiệu | Thường gợi ý điều gì? |
| --- | --- |
| HTTP `502 Bad Gateway` | Kết nối backend bị từ chối/đóng sớm, phản hồi không hợp lệ, hoặc Nginx không còn upstream dùng được |
| HTTP `504 Gateway Timeout` | Nginx không nhận kết quả upstream đúng thời hạn trong một giai đoạn chờ |
| HTTP `503 Service Unavailable` | Có thể do ứng dụng trả 503, do Nginx chủ động `return 503`/cấu hình khác; không mặc định mọi upstream chết đều thành 503 |
| HTTP `500 Internal Server Error` | Có thể do Nginx gặp lỗi nội bộ/chu trình internal redirect, hoặc ứng dụng tự trả 500 |
| HTTP `200 OK` từ trang tĩnh | Chỉ cho thấy route tĩnh vẫn phục vụ được, không chứng minh API khỏe |

**Không gán cứng "một backend chết = 502, hai backend chết = 503".** Cùng một sự cố toàn phần có thể biểu hiện 502 hoặc 504 tùy lỗi thực tế; một upstream cũng có thể trả 503 có chủ đích và được Nginx chuyển tiếp.

Trong error log, Nginx có thể ghi thông báo tương tự:

~~~text
connect() failed (111: Connection refused) while connecting to upstream
upstream timed out (110: Connection timed out) while reading response header from upstream
no live upstreams while connecting to upstream
~~~

Đây là **các dạng thông báo minh họa**, không phải log được lấy từ một máy cụ thể. Kết hợp log này với địa chỉ upstream và thời gian request để xác định lỗi đang ở kết nối, đọc response hay trạng thái nhóm không còn backend sống.

### 6.2. Tại sao health endpoint của Nginx có thể vẫn trả 200?

~~~nginx
server {
    listen 8088;
    server_name api.example.test;

    location = /edge-health {
        return 200 "nginx-ready\n";
    }

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Khi toàn bộ backend chết, `/edge-health` vẫn có thể trả 200 vì nó không liên hệ backend. Endpoint này **chỉ kiểm tra khả năng trả response của edge**, không phải health check của API.

Với điều phối container hoặc load balancer, nên phân biệt:

- **Liveness của Nginx:** tiến trình Nginx còn đáp ứng không?
- **Readiness của ứng dụng:** backend có đủ điều kiện xử lý request mới không?
- **Readiness của toàn tuyến:** request đầu-cuối có đi qua TLS, Nginx, upstream, ứng dụng và phụ thuộc quan trọng không?

Liveness không nhất thiết phải yêu cầu database hoạt động; readiness của dịch vụ lại có thể cần xét một tập phụ thuộc cần thiết. Mỗi endpoint cần mô tả đúng điều nó kiểm tra để hệ thống giám sát không nhận tín hiệu khỏe giả.

### 6.3. Dự phòng bằng trang lỗi: tránh che giấu sự cố

Có thể thiết kế fallback tĩnh cho request đọc, chẳng hạn trang bảo trì:

~~~nginx
server {
    listen 8088;
    server_name api.example.test;

    location /api/ {
        proxy_intercept_errors on;
        error_page 502 503 504 = @maintenance;
        proxy_pass http://api_pool;
    }

    location @maintenance {
        default_type application/json;
        return 503 '{"code":"SERVICE_UNAVAILABLE","message":"Vui lòng thử lại sau"}';
    }
}
~~~

Đây là **mẫu tùy biến response**: client nhận JSON thống nhất `503` trong các trường hợp đã định. `proxy_intercept_errors on` cho phép Nginx intercept một số status từ upstream theo `error_page`; vì thế nó cũng có thể thay thông điệp JSON 503 do ứng dụng trả. Cần cân nhắc hợp đồng API trước khi áp dụng.

Không được thay lỗi 502/504 bằng `200 OK` chỉ để dashboard trông xanh. Trạng thái HTTP đúng giúp client, hệ thống monitoring và retry policy hiểu đây là trường hợp tạm không phục vụ.

## 7. Request body, POST và giới hạn failover

Một request GET đọc dữ liệu và một POST tạo đơn hàng **không có cùng rủi ro retry**.

### 7.1. GET thường có thể retry hơn

Đối với route chỉ đọc và không có tác dụng phụ, thử sang backend khác có thể giảm lỗi nhìn thấy từ client. Nhưng với các API đọc dữ liệu có trạng thái nhất quán chậm (eventual consistency), hai backend có thể trả dữ liệu khác nhau. Vì vậy backend thay thế phải **cùng hỗ trợ route và cùng hợp đồng dữ liệu**, không chỉ cùng mở cổng 8080.

### 7.2. POST có thể đã tạo tác dụng phụ trước khi mất kết nối

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    C->>N: POST /api/orders
    N->>A: Chuyển request
    A->>A: Ghi đơn hàng thành công
    Note over A,N: Kết nối mất trước khi response về Nginx
    N-->>C: 502/504 hoặc lỗi kết nối
    C->>N: Client tự gửi lại POST
    N->>B: Gửi POST lần nữa
    Note over B: Có nguy cơ tạo đơn thứ hai
~~~

Nginx không thể biết chắc backend A đã commit giao dịch hay chưa chỉ từ lỗi kết nối. Vì thế **lỗi gateway không chứng minh nghiệp vụ thất bại**.

Theo quy tắc retry của Nginx HTTP proxy, những phương thức không idempotent như POST, LOCK, PATCH thường không được chuyển sang backend tiếp theo sau khi request đã được gửi tới upstream, trừ khi cấu hình điều kiện `non_idempotent` một cách chủ động. Không nên bật `non_idempotent` như cách tăng HA mặc định.

Ngay cả khi Nginx không retry POST, client/mobile SDK/load balancer phía trước vẫn có thể thử lại sau lỗi. Ứng dụng nên có **idempotency key**, kiểm tra trùng request và ràng buộc duy nhất hoặc giao dịch phù hợp với tính chất nghiệp vụ.

### 7.3. Khi đã bắt đầu stream request body

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://api_pool;
}
~~~

Khi `proxy_request_buffering off`, Nginx có thể bắt đầu gửi body lên backend trước khi nhận hết body từ client. **Sau khi đã bắt đầu truyền request body lên upstream, không thể đơn giản phát lại request sang backend tiếp theo** nếu kết nối đó hỏng.

Ngay cả khi request buffering bật, retry vẫn phải xét method, việc request đã gửi đi, trạng thái response và các điều kiện `proxy_next_upstream`. Không coi buffering là cơ chế bảo đảm exactly-once.

### 7.4. Tại sao một response streaming không thể failover vô hình?

SSE, response trả theo từng phần hoặc long download giữ kết nối lâu. Nếu client đã nhận 50% file hay 12 event rồi backend chết, Nginx không thể ghép tùy tiện nửa response từ backend B để giả làm một response liên tục.

Để có khả năng tiếp tục, cần thiết kế ở cấp giao thức/ứng dụng:

- **Download:** hỗ trợ byte ranges nếu file và nguồn dữ liệu cho phép, client có thể yêu cầu tiếp phần còn thiếu.
- **SSE:** event ID, khả năng nối lại luồng và replay các event còn thiếu.
- **WebSocket:** client reconnect và đồng bộ trạng thái ứng dụng.
- **gRPC streaming:** cơ chế retry/resume dựa trên API và status/trailers, không mặc định dựa vào HTTP proxy retry.

## 8. Một cấu hình Nginx lab có chính sách failover rõ ràng

Ví dụ dưới đây mô tả một Nginx HTTP gateway trước hai backend tương đương. Hai IP chỉ mang tính minh họa; trước khi thực hành phải dùng những backend thật và không áp dụng trực tiếp trên production.

~~~nginx
# Một cấu hình tham khảo đầy đủ về context; nếu đã có http
# trong nginx.conf, chỉ đưa các nội dung bên trong vào đó.
http {
    log_format upstream_trace
        'rid=$request_id "$request" status=$status '
        'uri="$request_uri" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    upstream api_pool {
        zone api_pool 64k;
        server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
        server 10.42.0.12:8080 max_fails=2 fail_timeout=10s;
        keepalive 32;
    }

    server {
        listen 127.0.0.1:8088;
        server_name api.example.test;

        access_log /var/log/nginx/upstream-trace.log upstream_trace;
        error_log /var/log/nginx/upstream-error.log warn;

        # Chỉ báo Nginx có thể trả response, không kiểm tra backend.
        location = /edge-health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 2s;
            proxy_send_timeout 15s;
            proxy_read_timeout 15s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://api_pool;
        }
    }
}
~~~

Giải thích những lựa chọn quan trọng:

1. **`upstream api_pool` có hai backend**: nếu một backend chết, còn ứng viên khác để Nginx có thể thử.
2. **`zone api_pool 64k`** chia sẻ thông tin upstream giữa worker; không biến lỗi nghiệp vụ thành lỗi mạng.
3. **`max_fails=2 fail_timeout=10s`** tạo chính sách đánh giá lỗi thụ động; không chủ động gọi endpoint readiness.
4. **`proxy_next_upstream...`** quy định điều kiện, số lần và cửa sổ thử backend khác; không bảo đảm mọi POST được replay.
5. **`proxy_pass http://api_pool;` không có URI ở cuối**, nên với prefix location thông thường `/api/users` tiếp tục tới backend theo URI `/api/users`.
6. **`$upstream_addr` và `$upstream_status`** giúp xác định request đã thử backend nào; một request có retry có thể ghi nhiều giá trị.
7. **`/edge-health` trả 200 dù toàn bộ backend chết**: phải có đánh giá riêng cho readiness ứng dụng.

`keepalive 32` là cache kết nối upstream nhàn rỗi trên mỗi worker, không giới hạn tổng số kết nối đang hoạt động ở mức 32. Việc reuse kết nối phụ thuộc HTTP và hỗ trợ của backend.

**Giới hạn của cấu hình mẫu:** chưa gồm TLS cổng công khai, WAF, yêu cầu xác thực, cơ chế triển khai backend, SLO và phương án dự phòng cho cơ sở dữ liệu. Chỉ dùng làm nền tảng để thảo luận và thử nghiệm ở môi trường cô lập.

## 9. `backup` và `down`: dự phòng chủ động trong cấu hình

### 9.1. Backend backup

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 backup;
}
~~~

Trong cấu hình này, B được đánh dấu là **backup server**, thường được chọn khi các server chính không còn khả dụng. Nó không nhận lưu lượng như một backend round robin bình thường trong điều kiện chính còn khỏe.

Điểm cần nhớ:

- Backend backup phải xử lý được cùng hợp đồng API và dữ liệu thích hợp.
- Backup cần đủ năng lực chịu tải khi lưu lượng đột ngột chuyển sang.
- Cơ chế không thay thế health check hay giải quyết phụ thuộc chung như database.
- Không phải mọi thuật toán cân bằng tải đều hỗ trợ tham số `backup` theo cùng cách; phải đối chiếu phiên bản Nginx và thuật toán đang dùng.

Đừng coi một server `backup` là phép bảo đảm không downtime. Khi backend chính lỗi, vẫn có thể có request gặp lỗi trước khi chính sách phát hiện và chuyển tải phát huy tác dụng.

### 9.2. Chủ động đánh dấu server ngừng tham gia

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 down;
    server 10.42.0.12:8080;
}
~~~

`down` loại A khỏi lựa chọn cân bằng tải theo cấu hình. Đây là lựa chọn hữu ích trong quá trình bảo trì, nhưng cần cập nhật và nạp lại cấu hình một cách có kiểm soát; nó **không tự hồi phục** chỉ vì tiến trình A đã chạy trở lại.

Trong một số chiến lược affinity, `down` giúp giữ ánh xạ tới các thành viên còn lại tốt hơn việc xóa khỏi danh sách, nhưng phải kiểm tra thuật toán và đặc tính triển khai thực tế.

## 10. Khi backend hồi phục, điều gì sẽ xảy ra?

Giả sử A đã bị coi là không khả dụng trong một khoảng `fail_timeout`. Sau đó dịch vụ A được khởi động lại.

Các điểm quan trọng:

- Nginx không cần giả định A khỏe ngay tại thời điểm tiến trình A tạo socket; trạng thái chọn backend còn phụ thuộc cơ chế upstream và khoảng thời gian đánh giá.
- Khi A được thử lại, request đầu tiên có thể thành công hoặc lại gặp lỗi nếu A chưa thực sự sẵn sàng.
- Backend có thể lắng nghe cổng nhưng chưa nạp cache, chưa kết nối database hoặc chưa chạy migration xong.
- Đưa A vào lại luồng nhận request phải gắn với **readiness**, không chỉ liveness.
- Khởi động A rồi gửi ngay toàn bộ lưu lượng tới A có thể làm tăng độ trễ và lỗi nếu ứng dụng có giai đoạn warm-up.

Với hệ thống lớn, nên để bộ điều phối/monitoring xác định thời điểm backend đủ điều kiện phục vụ và điều chỉnh membership/traffic theo cơ chế được hỗ trợ. Nginx Open Source không tự cung cấp mọi hình thức kiểm tra sức khỏe và slow-start; không dựa vào một tính năng chưa xác nhận có trên bản đang chạy.

## 11. Các trường hợp đặc biệt: DNS, keepalive, session và giao thức lâu dài

### 11.1. DNS backend thay đổi

~~~nginx
upstream api_pool {
    server api-a.internal.example:8080;
    server api-b.internal.example:8080;
}
~~~

Một tên DNS không đồng nghĩa Nginx tự động cập nhật địa chỉ ngay khi bản ghi thay đổi. Cơ chế phân giải lúc nạp cấu hình và cập nhật động phụ thuộc bản Nginx, tùy chọn như `resolver`/`resolve`, vùng shared memory và cách môi trường triển khai.

Khi backend nằm trong container hoặc hệ thống điều phối, cần xác nhận: IP có thay đổi khi pod restart không, nhóm upstream có cập nhật được không, Nginx có đang giữ kết nối tới địa chỉ cũ không và bản Nginx có hỗ trợ cơ chế discovery được sử dụng không. Không nên mặc định `server api-a.internal.example` có nghĩa "luôn tự theo DNS mới".

### 11.2. Kết nối keepalive trở nên cũ

Nginx có thể giữ kết nối HTTP tới backend trong upstream keepalive pool. Nếu backend restart, một kết nối nhàn rỗi trước đó có thể không còn hợp lệ. Request tái sử dụng kết nối cũ có thể gặp lỗi và kích hoạt cơ chế failover nếu đủ điều kiện.

Không nên xem một lỗi lẻ sau restart là bằng chứng thuật toán round robin sai. Đối chiếu error log, trạng thái TCP, thời điểm restart, keepalive timeout và request có được thử sang backend khác hay không.

### 11.3. Session được giữ ở một backend

Nếu ứng dụng giữ session trong RAM của A, khi Nginx chuyển request sang B, người dùng có thể bị đăng xuất hoặc gặp 401. Failover ở tầng proxy **không bảo đảm tính liên tục của session**.

Giải pháp thường là shared session store, token được xác minh nhất quán hoặc thiết kế stateless phù hợp. `ip_hash` chỉ là một kiểu affinity theo IP, không giải quyết triệt để khi backend chết, client đổi IP hoặc nhiều user dùng cùng NAT.

### 11.4. WebSocket

WebSocket là kết nối lâu dài sau HTTP Upgrade. Khi backend của một kết nối WebSocket đang mở ngừng hoạt động, Nginx không tự "chuyển" phiên WebSocket đang truyền sang backend khác mà giữ nguyên trạng thái. Client thường phải reconnect, còn ứng dụng phải đồng bộ trạng thái phòng/luồng sự kiện khi cần.

### 11.5. SSE và gRPC streaming

Với SSE, Nginx có thể chuyển response từng event; nếu upstream chết giữa response, client cần khả năng reconnect và tiếp tục từ event ID phù hợp. Với gRPC streaming, cần xem xét `grpc_pass`, HTTP/2 và gRPC status/trailers, không coi một đoạn HTTP proxy retry thông thường là cơ chế phục hồi stream.

Các stream dài đặt ra nhu cầu khác với request GET ngắn: timeout đọc, heartbeat, kết nối đồng thời, truyền lại dữ liệu, trùng sự kiện và idempotency phải được thiết kế ở cấp ứng dụng.

### 11.6. Một backend khỏe nhưng không hỗ trợ mọi route

Ví dụ A hỗ trợ `/api/v1/`, B chỉ hỗ trợ `/api/v2/`. Nếu đặt cả hai vào một upstream rồi cho hai route cùng dùng nhóm, failover có thể gửi request đến backend **không hiểu route**, gây 404/405 dù máy đó khỏe.

Một upstream phù hợp để failover phải chứa **những backend thay thế được cho nhau đối với các request mà nhóm nhận**. Khi phạm vi khả năng khác nhau, tách upstream theo dịch vụ/phiên bản API hoặc thống nhất khả năng backend.

## 12. Đo lường: upstream nào bị thử và client thấy gì?

### 12.1. Nên ghi những biến nào?

Ví dụ `log_format` ở cấp `http`:

~~~nginx
log_format failover_trace
    'request_id=$request_id method=$request_method '
    'request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time" '
    'request_time=$request_time';
~~~

Và trong HTTP `server`:

~~~nginx
access_log /var/log/nginx/failover-access.log failover_trace;
~~~

| Biến | Dùng để suy luận |
| --- | --- |
| `$status` | Mã HTTP cuối cùng Nginx trả client |
| `$upstream_addr` | Những địa chỉ upstream đã được liên hệ |
| `$upstream_status` | Status từ upstream hoặc kết quả ở các lần thử tương ứng |
| `$upstream_connect_time` | Thời gian kết nối từng upstream |
| `$upstream_header_time` | Thời gian đến header của upstream |
| `$upstream_response_time` | Thời gian nhận response upstream |
| `$request_time` | Thời gian xử lý request phía Nginx |
| `$request_id` | ID tương quan để tìm cùng request trong log ứng dụng |

Các biến upstream có thể chứa **nhiều giá trị** khi Nginx thử nhiều server hoặc chuyển qua những nhóm khác. Ví dụ minh họa, không phải log thực tế:

~~~text
request_id=abc123 method=GET request="GET /api/users HTTP/1.1" status=200 upstream_addr="10.42.0.11:8080, 10.42.0.12:8080" upstream_status="502, 200" connect_time="0.001, 0.002" header_time="-, 0.010" response_time="0.001, 0.011" request_time=0.015
~~~

Ý nghĩa: request được thử vào A, sau đó sang B và cuối cùng trả 200. **Client có thể không thấy 502**, nhưng access log tiết lộ một lần failover xảy ra. Định dạng thực và các giá trị `-` phụ thuộc kiểu lỗi/thời điểm đo.

### 12.2. Những số đo giúp hiểu sự cố

- **Tỷ lệ lỗi cuối:** bao nhiêu request client nhận 502/503/504.
- **Tỷ lệ backend lỗi:** bao nhiêu lần Nginx thử tới upstream và gặp lỗi, kể cả khi request cuối cùng trả 200.
- **Thời gian đến response:** p50/p95/p99 có tăng trong lúc chuyển tải không.
- **Số backend khả dụng:** từ monitoring hoặc readiness của từng app, không chỉ từ `/edge-health`.
- **Mức tải backend còn sống:** CPU, bộ nhớ, số kết nối, queue, độ trễ database.
- **Số lần retry trung bình:** đo từ nhiều upstream addresses/statuses hoặc tracing phù hợp; cảnh giác retry storm.

Không ghi cookie, token, mật khẩu, request body hay thông tin nhạy cảm vào log chỉ để phân tích failover.

## 13. Thực hành kiểm chứng bằng một môi trường cô lập

### 13.1. Chuẩn bị

Giả sử có:

- Nginx tại `127.0.0.1:8088`, host `api.example.test`.
- Backend A ở `10.42.0.11:8080`.
- Backend B ở `10.42.0.12:8080`.
- Cả A và B có endpoint `GET /api/ready` hoặc `GET /api/whoami` để xác minh backend đang xử lý.

Địa chỉ là ví dụ. Người học cần chuẩn bị bằng máy ảo/container hoặc backend test riêng; **không dừng các backend production** để thử failover.

### 13.2. Kiểm tra cấu hình trước khi chạy

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

Nếu Nginx lab chạy bằng `-p`/`-c` riêng, phải dùng **đúng tham số đó** khi kiểm tra. `nginx -t` chỉ chứng minh cấu hình qua được bước kiểm tra tương ứng; nó không chứng minh mọi backend có thể kết nối. `nginx -T` in cả nội dung cấu hình có thể chứa thông tin nội bộ, cần bảo vệ đầu ra.

### 13.3. Giai đoạn A: cả hai backend chạy

~~~bash
curl -i --resolve api.example.test:8088:127.0.0.1 \
  http://api.example.test:8088/api/ready
~~~

Gửi lặp lại request đọc trong môi trường thử nghiệm, xem `$upstream_addr` tại log. Nếu cả A và B sẵn sàng, request có thể được phân phối tới các máy theo thuật toán, nhưng **không có cam kết hai request liền kề nhất định đi đến hai máy khác nhau**.

### 13.4. Giai đoạn B: dừng riêng A

Dừng backend A bằng cơ chế quản lý dịch vụ của môi trường test. Sau đó gửi lại GET:

~~~bash
curl -i --resolve api.example.test:8088:127.0.0.1 \
  http://api.example.test:8088/api/ready
~~~

Quan sát:

1. Request có chọn A rồi retry B không?
2. Client nhận 200 hay 502/504?
3. Độ trễ có tăng trong lúc A vừa chết không?
4. Sau một khoảng thời gian, Nginx còn thử A với tần suất nào?
5. B có đủ khả năng xử lý toàn bộ tải không?

Đối chiếu `proxy_next_upstream`, `proxy_next_upstream_tries`, `max_fails` và `fail_timeout`. Không suy kết luận từ một request đơn lẻ.

### 13.5. Giai đoạn C: dừng cả A và B

Tiếp tục dừng B trong lab, gửi lại request `/api/ready` và `/edge-health`.

**Kỳ vọng cần kiểm chứng:** route `/api/` không có backend xử lý và có thể trả 502/504 (hoặc status dự phòng nếu cấu hình); route `/edge-health` vẫn trả 200 nếu Nginx khỏe. Đây là minh họa về ranh giới giữa khả dụng của edge và khả dụng của ứng dụng.

Sau đó khởi động lại B; chờ backend đạt readiness rồi quan sát request mới được phục vụ. Cuối cùng đưa A trở lại, ghi nhận khi nào Nginx bắt đầu chọn A một lần nữa.

### 13.6. Giai đoạn D: backend trả HTTP 503 nhưng vẫn chạy

Thiết lập một endpoint test cho phép backend A trả `503` một cách có chủ đích, trong khi B trả 200. Với cấu hình `proxy_next_upstream ... http_503`, quan sát xem Nginx có thể chuyển sang B và client chỉ thấy 200 không.

Sau đó thử một endpoint trả `404` nghiệp vụ; Nginx không nên đánh đồng nó với "backend chết". Trường hợp này minh họa khác biệt giữa một request lỗi vì dữ liệu và một backend mất khả năng phục vụ.

## 14. Bảng chẩn đoán sự cố thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Bước đầu tiên |
| --- | --- | --- |
| Một backend chết nhưng client đôi lúc vẫn nhận 502 | Retry không áp dụng cho request, timeout hoặc hết ứng viên | Xem `proxy_next_upstream`, request method, `$upstream_addr` |
| Client vẫn nhận 200 nhưng p99 tăng | Có thể có kết nối lỗi rồi failover sang backend khỏe | Đối chiếu nhiều giá trị upstream và thời gian kết nối |
| Tất cả backend chết, Nginx trả 502 | Không có upstream dùng được/kết nối bị từ chối | Error log: `no live upstreams`, `connect() failed` |
| Tất cả backend chậm, Nginx trả 504 | Timeout khi kết nối/đọc upstream | `proxy_connect_timeout`, `proxy_read_timeout`, app trace |
| Backend trả 503 nhưng request không được thử lại | `http_503` chưa được cấu hình, hoặc retry không còn hợp lệ | Kiểm tra chính sách retry và response đã gửi |
| POST tạo hai đơn sau lỗi 504 | Client hoặc một tầng khác gửi lại, thiếu idempotency | Trace theo request ID/idempotency key và giao dịch |
| Bật `max_fails` nhưng không thấy HA | Nhóm chỉ có một backend hoặc backend khác không xử lý route | Kiểm tra membership và tính tương đương workload |
| Backend hồi phục nhưng vẫn ít request tới | Fail timeout, trạng thái worker, thuật toán hoặc DNS | Xem `zone`, backend readiness, upstream membership |
| API trả HTML trang lỗi thay JSON | `proxy_intercept_errors`/`error_page` đang thay response | Kiểm tra response thực của app và cấu hình error page |
| Người dùng mất session khi failover | Session local ở một backend | Xem session store, token/config thống nhất |
| WebSocket/SSE đứt khi backend restart | Kết nối streaming không thể chuyển vô hình | Thiết kế reconnect/replay ở client và app |
| Một backend "khỏe" nhưng mọi request v2 trả 404 | Backend đó không hỗ trợ cùng API route | Chia nhóm upstream hoặc đồng nhất phiên bản triển khai |
| Nginx liveness 200 trong khi API chết | Health endpoint chỉ kiểm tra edge | Bổ sung readiness ứng dụng và synthetic end-to-end |

Khi gặp lỗi, đi theo chuỗi: **request → virtual host/location → policy retry → danh sách backend → kết quả từng lần kết nối → response cuối → trạng thái ứng dụng và phụ thuộc**. Tránh sửa `max_fails` hoặc tăng timeout trước khi biết chặng nào đang thất bại.

## 15. Bài tập tình huống và lời giải

### Bài 1 — Một backend lỗi nhưng GET vẫn thành công

Hai backend A/B nằm trong một upstream. A tắt hoàn toàn; B khỏe. Nginx có:

~~~nginx
location /api/ {
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
    proxy_pass http://api_pool;
}
~~~

**Câu hỏi:** tại sao client vẫn có thể nhận 200, và 200 có chứng minh không có sự cố không?

**Đáp án:** Nginx có thể thử A, gặp lỗi, rồi chọn B để nhận response 200 nếu request còn được phép retry. Client chỉ nhìn thấy kết quả cuối, nhưng log upstream có thể ghi cả hai lần thử. 200 không chứng minh mọi backend khỏe.

### Bài 2 — Mất toàn bộ upstream

Nginx vẫn trả `200` cho `/edge-health`, nhưng `GET /api/users` trả `502` và error log có `no live upstreams`.

**Câu hỏi:** lỗi nằm ở đâu? Có nên đánh dấu ứng dụng "healthy" vì edge-health vẫn xanh?

**Đáp án:** nhóm backend phục vụ `/api/` không có ứng viên khả dụng trong thời điểm đó. Edge có thể vẫn hoạt động, nhưng **API không đáp ứng mục tiêu khả dụng**. Không dùng liveness của Nginx thay cho readiness của ứng dụng.

### Bài 3 — Nâng ngưỡng retry cho POST?

Backend A nhận `POST /api/payments`, ghi giao dịch rồi mất kết nối trước khi Nginx nhận response. Người vận hành đề xuất bật `non_idempotent` để luôn thử lại tại B.

**Đáp án:** nguy cơ ghi giao dịch trùng hoặc trừ tiền hai lần. Không bật retry POST mù quáng. Cần idempotency key, trạng thái giao dịch bền vững và cơ chế xác minh kết quả trước khi quyết định thử lại; kiểm tra cả retry từ client và các proxy khác.

### Bài 4 — Phân biệt 503 ứng dụng với 504 gateway

Backend A trả `503` có header `Retry-After` vì đang bảo trì; backend B trả 200. Một lần khác, A không phản hồi header quá `proxy_read_timeout`.

**Phân tích:** tình huống đầu là một **response hợp lệ từ ứng dụng**, có thể được Nginx thử sang B nếu cấu hình `http_503` và request phù hợp; nếu không, 503 được chuyển tới client. Tình huống sau là **upstream timeout**, có thể dẫn đến retry hoặc 504 tùy cấu hình và backend khác. Cần theo dõi `$upstream_status`, error log và `Retry-After` cuối cùng nếu client cần backoff.

### Bài 5 — Backup không cứu được hệ thống

Một upstream có backend chính A và backup B, nhưng cả hai cùng dùng một database. Database bị lỗi và cả A/B đều trả 500.

**Đáp án:** backend B không giải quyết được lỗi phụ thuộc chung. Cần phân tích khả dụng của database, giao dịch, data replication và kiến trúc phụ thuộc. Cân bằng tải/failover ở proxy không tự xử lý được lỗi toàn hệ thống.

### Bài 6 — Dự đoán lựa chọn từ cấu hình

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 backup;
}
~~~

**Câu hỏi:** khi A khỏe, backend nào thường nhận request? Khi A được đánh giá unavailable, backend nào có thể nhận?

**Đáp án:** A là backend chính và thường nhận lưu lượng khi khỏe; B là backup và có thể nhận khi backend chính không còn khả dụng. Nhưng nếu B cũng chết hoặc chưa sẵn sàng thì vẫn thất bại, và thời điểm failover phụ thuộc các request phát hiện lỗi cùng các tham số tương ứng.

### Bài 7 — Thời gian phản hồi tăng nhưng không có HTTP lỗi

Nginx ghi log:

~~~text
status=200
upstream_addr="10.42.0.11:8080, 10.42.0.12:8080"
upstream_status="502, 200"
~~~

**Đáp án:** request có hai lần thử upstream, A lỗi và B thành công. Nếu chỉ nhìn `$status` sẽ bỏ sót một lỗi backend đã được che bởi failover. Nên cảnh báo dựa trên cả số lần thử thất bại và độ trễ, không chỉ tỷ lệ response HTTP cuối là 5xx.

## 16. Nguyên tắc triển khai và kết luận

Để thiết kế failover đáng tin cậy, hãy tự hỏi:

1. **Các backend có thật sự thay thế được cho nhau?** Phải cùng hỗ trợ route, dữ liệu và cơ chế xác thực phù hợp.
2. **Nginx phát hiện lỗi bằng cách nào?** Passive failures, response status, timeout hay một health-check bên ngoài.
3. **Còn ứng viên nào khi một phần upstream hỏng?** Có bao nhiêu backend, backup và năng lực dự phòng thực tế.
4. **Có thể retry request này không?** Phương thức, request body, response đã gửi, idempotency và side effect quyết định.
5. **Nếu mọi backend đều hỏng, client nhận gì?** 502/503/504 hoặc fallback có chủ đích; không che giấu downtime bằng 200.
6. **Khi backend hồi phục, điều gì chứng minh nó đã sẵn sàng?** Không chỉ mở TCP socket; phải xét readiness và phụ thuộc.
7. **Có nhìn thấy lỗi bị failover che khuất không?** Log nhiều upstream, latency, tỷ lệ retry và các metric của ứng dụng.

Nginx có thể **giảm tác động của sự cố một phần** bằng cách chọn backend khác, nhưng không thể tự tạo khả dụng khi **toàn bộ upstream cùng mất năng lực xử lý**. Sự khác biệt giữa hai trường hợp đó phụ thuộc cơ chế đánh giá lỗi, chính sách thử lại, số lượng backend thật sự tương đương và tình trạng tài nguyên của ứng dụng. Kết hợp cấu hình upstream rõ ràng, retry hữu hạn, idempotency nghiệp vụ, readiness đúng nghĩa và quan sát xuyên các tầng mới giúp failover trở thành một cơ chế vận hành có thể tin cậy.
