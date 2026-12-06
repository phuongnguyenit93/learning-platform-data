# Phân biệt kiểm tra sức khỏe chủ động với phát hiện lỗi qua lưu lượng thực trong Nginx

Trong chương **Khả dụng và thử lại** của module **NETWORK_PROXY_NGINX**, Nginx thường đứng trước một nhóm backend để phục vụ web, API hoặc ứng dụng thời gian thực. Khi một backend lỗi, câu hỏi không chỉ là **“Nginx có chuyển request sang máy khác không?”** mà còn là: **Nginx phát hiện máy lỗi bằng cách nào, vào lúc nào và dựa trên bằng chứng nào?**

Hai cơ chế quan trọng cần phân biệt:

1. **Phát hiện lỗi thụ động (passive health checking/failure detection):** quan sát kết quả của **request thật** đang được Nginx chuyển tới backend. Những lần kết nối, đọc response hoặc phản hồi lỗi được cấu hình là thất bại sẽ tác động đến trạng thái khả dụng của upstream peer.
2. **Kiểm tra sức khỏe chủ động (active health checking):** một bộ kiểm tra **tự gửi request thăm dò định kỳ** tới backend, dù lúc đó không có request người dùng. Kết quả thăm dò được dùng để xác định backend khỏe hay không, nếu bộ kiểm tra có khả năng tích hợp trực tiếp vào quyết định routing.

Bài học phục vụ mục tiêu của module: thực hành Nginx như web server và reverse proxy qua virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi backend. Trọng tâm là **khả dụng và khả năng thử lại**, không phải chỉ sao chép vài directive.

Sau bài này, bạn có thể:

- Mô tả điểm khác nhau giữa health check chủ động và phát hiện lỗi từ lưu lượng thực.
- Giải thích `max_fails`, `fail_timeout`, trạng thái `down` và giới hạn của passive detection.
- Hiểu mối quan hệ giữa `proxy_next_upstream`, số lần thử lại và việc Nginx đánh dấu peer lỗi.
- Biết trường hợp `health_check` tích hợp trong Nginx Plus hay một giải pháp/module tương đương được sử dụng, và không nhầm nó với khả năng mặc định của mọi bản Nginx.
- Thiết kế endpoint `/live` và `/ready` có ý nghĩa, tránh nhận diện nhầm “cổng TCP mở” thành “ứng dụng sẵn sàng”.
- Xác minh bằng các request kiểm thử, `$upstream_addr`, `$upstream_status`, error log và trạng thái backend.
- Phân tích các rủi ro của retry, trạng thái session cục bộ, độ trễ phát hiện lỗi và hệ thống có ít lưu lượng.

## 1. Nginx làm load balancer đứng trước nhiều backend

Giả sử ứng dụng có ba backend HTTP:

```mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N --> A["Backend A<br/>127.0.0.1:9001"]
    N --> B["Backend B<br/>127.0.0.1:9002"]
    N --> D["Backend C<br/>127.0.0.1:9003"]
```

Một cấu hình cơ bản:

```nginx
http {
    upstream app_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
```

Với Round Robin mặc định, Nginx chọn peer từ nhóm `app_pool` theo thuật toán và trạng thái khả dụng của từng peer.

Nếu backend B dừng process, Nginx có thể gặp lỗi như:

```text
connect() failed (111: Connection refused) while connecting to upstream
```

Nhưng nếu process B vẫn chấp nhận TCP và trả HTTP 503 vì phụ thuộc cơ sở dữ liệu bị lỗi, câu chuyện sẽ khác. **TCP kết nối thành công chưa chắc ứng dụng đã sẵn sàng**.

Khi một node lỗi, hệ thống cần quyết định:

- Có thử node khác ngay cho request hiện tại không?
- Từ lúc nào ngừng chọn node lỗi cho request mới?
- Khi nào thử cho node đó tham gia trở lại?
- Nếu node vẫn trả HTTP 200 nhưng nội dung sai hoặc hệ thống không sẵn sàng, cơ chế nào phát hiện được?
- Nếu không có request thật trong nhiều phút, trạng thái backend có được cập nhật không?

Những câu hỏi đó là lý do ta cần phân biệt active và passive health checking.

## 2. Passive detection: phát hiện lỗi nhờ request thật

**Passive detection** không tạo traffic thăm dò độc lập. Nginx nhận request thật, chọn upstream peer và quan sát kết quả của lần giao tiếp với peer.

Ví dụ:

```text
T1: Client A → Nginx → Backend B → connection refused
T2: Client B → Nginx → Backend C → HTTP 200
T3: Nginx tiếp tục tránh B trong một khoảng thời gian nếu B đã đạt ngưỡng lỗi
T4: Sau thời gian đánh dấu không khả dụng, B có thể được thử lại khi có traffic
```

Quyết định tạm coi peer không khả dụng thường liên quan đến cấu hình `max_fails` và `fail_timeout` của dòng `server` trong `upstream`.

### 2.1. `max_fails`: ngưỡng lần thử liên lạc thất bại

```nginx
upstream app_pool {
    server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
}
```

Ý nghĩa thực hành: nếu một backend có **2 lần thử liên lạc bị xem là thất bại trong khoảng 10 giây**, nó có thể bị coi là tạm không khả dụng theo cơ chế upstream.

Không hiểu `max_fails=2` là “backend chỉ được trả tối đa 2 lỗi HTTP bất kỳ”. **Loại sự kiện nào được coi là unsuccessful attempt** phụ thuộc vào cơ chế proxy và cấu hình `proxy_next_upstream`, không chỉ vào mã HTTP.

Mặc định thường dùng của `max_fails` là `1`. Đặt `max_fails=0` làm mất hiệu lực việc thống kê lần thất bại theo cơ chế này; không nên dùng để “sửa nhanh” khi backend thực sự có lỗi.

### 2.2. `fail_timeout` có hai vai trò

```nginx
server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
```

`fail_timeout=10s` được dùng cho:

1. **Cửa sổ ghi nhận thất bại:** trong khoảng thời gian này cần đạt số lần lỗi `max_fails`.
2. **Khoảng coi peer tạm không khả dụng** sau khi đạt ngưỡng.

Nó **không** đồng nghĩa “mỗi request chờ tối đa 10 giây”. Các timeout kết nối/gửi/đọc upstream được điều khiển bởi những directive khác như `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout`.

Nếu một backend lỗi tại thời điểm ít traffic, khoảng thời gian thực tế trước khi Nginx phát hiện lỗi có thể **dài hơn nhiều** so với `fail_timeout`, vì cơ chế passive cần request thật để cung cấp bằng chứng.

### 2.3. Một backend duy nhất là trường hợp đặc biệt

```nginx
upstream single_backend {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=10s;
}
```

Đối với nhóm chỉ có **một server**, Nginx thông thường không coi server duy nhất này là không khả dụng theo `max_fails`/`fail_timeout`; các tham số đó về cơ bản bị bỏ qua cho cơ chế đánh dấu peer lỗi.

Điều này hợp lý ở mức routing: nếu loại node duy nhất khỏi nhóm, Nginx không còn peer nào để thử. Tuy nhiên, điều đó **không làm backend khỏe**. Request vẫn có thể nhận 502/504 hoặc lỗi ứng dụng.

Để có khả năng chuyển tiếp sang node khác khi sự cố, cần có ít nhất một **peer thay thế thực sự hoạt động** và cơ chế retry phù hợp.

## 3. Những sự kiện nào được xem là thất bại?

Không phải bất kỳ HTTP status ngoài 200 nào cũng khiến Nginx coi một backend bị lỗi.

Trong HTTP proxy, `proxy_next_upstream` xác định các trường hợp Nginx **được phép cân nhắc thử một upstream khác** và liên quan đến việc đánh giá unsuccessful attempts.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout;
}
```

Trong cấu hình này:

- `error`: lỗi khi thiết lập kết nối, truyền request hoặc đọc response từ upstream.
- `timeout`: timeout trong những thao tác tương ứng.

Các sự kiện `error`, `timeout` và `invalid_header` được tài liệu Nginx coi là unsuccessful attempts theo quy tắc tương ứng, ngay cả khi cách cấu hình retry có khác. Các response HTTP 500, 502, 503, 504, 429 chỉ được tính theo cơ chế này khi được cấu hình trong `proxy_next_upstream`; HTTP 403 và HTTP 404 **không** được xem là unsuccessful attempts của upstream theo cơ chế này.

### 3.1. Bảng phân loại cần nhớ

| Sự kiện từ upstream | Có thể được xem là unsuccessful attempt? | Ghi chú |
|---|---|---|
| Không kết nối được tới backend | Có | `error` |
| Kết nối hoặc đọc upstream bị timeout | Có | `timeout` |
| Header response upstream không hợp lệ | Có | `invalid_header` |
| Upstream trả HTTP 500 | Có nếu chọn `http_500` | Không mặc nhiên tính chỉ vì mã 500 |
| Upstream trả HTTP 502 | Có nếu chọn `http_502` | Tùy cấu hình |
| Upstream trả HTTP 503 | Có nếu chọn `http_503` | Quan trọng với backend dùng 503 khi chưa ready |
| Upstream trả HTTP 504 | Có nếu chọn `http_504` | Tùy cấu hình |
| Upstream trả HTTP 429 | Có nếu chọn `http_429` | Cẩn thận: 429 có thể là chính sách rate limit hợp lệ |
| Upstream trả HTTP 404 | Không theo cơ chế này | 404 có thể là response ứng dụng hợp lệ |
| Upstream trả HTTP 403 | Không theo cơ chế này | 403 có thể là từ chối truy cập hợp lệ |
| Upstream trả 200 với JSON sai nghiệp vụ | Thường không | Passive HTTP proxy không tự hiểu business correctness |

Bảng mô tả chính sách HTTP upstream proxy, **không phải một định nghĩa chung cho mọi loại health check**.

### 3.2. `proxy_next_upstream` ảnh hưởng cả retry và tín hiệu sức khỏe

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
}
```

Khi peer trả HTTP 503, Nginx có thể cân nhắc thử peer khác, nếu các điều kiện retry cho phép. Response 503 cũng có thể được tính vào thống kê unsuccessful attempts của peer theo quy tắc module.

Điểm đánh đổi:

- Nếu HTTP 503 nghĩa là backend thực sự **không sẵn sàng**, tính nó là lỗi để chọn node khác có thể hợp lý.
- Nếu HTTP 503 được ứng dụng dùng để báo một chính sách có chủ đích hoặc lỗi toàn hệ thống, retry sang nhiều node có thể làm tăng tải và không cải thiện kết quả.
- Nếu HTTP 429 là tín hiệu client bị rate limit, coi đó là lỗi backend có thể dẫn đến lựa chọn node khác và làm méo chính sách giới hạn.

Đừng thêm mọi mã status vào `proxy_next_upstream` mà không xác định **ngữ nghĩa thực tế** của status đó.

## 4. Passive detection mạnh và yếu ở đâu?

### 4.1. Ưu điểm

- Không tạo thêm request kiểm tra định kỳ.
- Phát hiện được các lỗi giao tiếp thật đang tác động tới user: connection refused, timeout, reset hoặc response lỗi được cấu hình.
- Có thể dùng trên các bản Nginx phổ thông với upstream và HTTP proxy tiêu chuẩn.
- Phối hợp với retry để chuyển request sang peer khác trong một số trường hợp.

### 4.2. Hạn chế

- **Không có request thật thì không có bằng chứng mới.**
- Node lỗi có thể vẫn nằm trong danh sách lựa chọn cho đến khi đủ request thất bại.
- Một backend vẫn trả HTTP 200 cho `/api/health` nhưng chức năng nghiệp vụ hỏng có thể không bị phát hiện.
- Khi đã hết thời gian loại trừ tạm thời, Nginx có thể cần thử traffic thật để biết peer hồi phục hay vẫn lỗi.
- Nếu cả cụm lỗi cùng lúc, retry có thể làm số lần thử kết nối lớn hơn mà không có node khỏe để phục vụ.
- Khi dùng nhiều worker và không chia sẻ trạng thái upstream phù hợp, thông tin lỗi có thể khác nhau giữa các worker, tùy cấu hình/phiên bản.

### 4.3. Ví dụ node lỗi trong lúc không có traffic

```text
12:00:00  Backend B dừng.
12:00:01  Không có request đi vào Nginx.
12:05:00  Vẫn không có request.
12:06:00  Request mới đến và Nginx thử B.
12:06:00  Kết nối thất bại mới tạo tín hiệu passive.
```

Trong khoảng sáu phút không có traffic, passive detection không tự gửi probe để phát hiện B dừng. Khi request quay lại, người dùng đầu tiên có thể chịu một lần thử lỗi hoặc độ trễ, dù có thể được retry sang backend khác.

**Điểm mấu chốt:** Cơ chế passive phát hiện lỗi theo **cơ hội mà lưu lượng thực mang lại**, không theo lịch đồng hồ độc lập.

## 5. Active health checking: kiểm tra ngay cả khi không có client

**Active health check** định kỳ gửi request thăm dò đến backend. Ví dụ Nginx hoặc một bộ kiểm tra tích hợp có thể gửi:

```http
GET /ready HTTP/1.1
Host: backend.internal
```

Backend trả:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

ready
```

hoặc:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain

not ready
```

Bộ kiểm tra dựa trên status, timeout hoặc điều kiện match đã cấu hình để quyết định peer có được nhận traffic ứng dụng hay không.

```mermaid
flowchart TD
    T["Bộ health checker chạy định kỳ"] --> P["Gửi probe /ready tới backend"]
    P --> R{"Kết quả thỏa điều kiện?"}
    R -->|Có| S["Tăng số lần pass liên tiếp"]
    R -->|Không| F["Tăng số lần fail liên tiếp"]
    S --> A{"Đủ ngưỡng passes?"}
    F --> B{"Đủ ngưỡng fails?"}
    A -->|Có| H["Đánh dấu healthy"]
    B -->|Có| U["Đánh dấu unhealthy"]
    H --> T
    U --> T
```

Tùy sản phẩm và cấu hình, checker có thể thêm/bỏ backend khỏi danh sách chọn peer **mà không chờ request thật**. Đây là ưu điểm lớn nhất trong hệ thống có ít traffic hoặc cần xác minh trạng thái readiness trước khi đưa node mới vào phục vụ.

### 5.1. Không đánh đồng active check bên ngoài với active check tích hợp

Có hai tình huống khác nhau:

1. **Bộ kiểm tra tích hợp với load balancer:** trạng thái probe được dùng trực tiếp để quyết định backend nào nhận request.
2. **Hệ thống monitoring bên ngoài:** Prometheus blackbox exporter, script `curl` hoặc một dịch vụ giám sát thăm dò endpoint và gửi cảnh báo.

Một script chạy `curl /ready` mỗi 5 giây **chưa có nghĩa Nginx tự động bỏ backend lỗi khỏi nhóm upstream**. Để có tác dụng routing, cần một cơ chế tích hợp/điều phối được thiết kế rõ ràng, chẳng hạn load balancer hỗ trợ active checks, service discovery hoặc bộ điều khiển cập nhật membership hợp lệ.

### 5.2. Điều active check có thể biết thêm

Nếu endpoint `/ready` của backend phản ánh tình trạng thực sự xử lý request, active checking có thể phát hiện:

- Process còn sống nhưng application chưa load xong.
- Mất kết nối tới một dependency bắt buộc.
- Ứng dụng đang **draining** hoặc bảo trì và không muốn nhận request mới.
- Node vừa khởi động nhưng chưa sẵn sàng.
- Kết nối thành công nhưng response không đúng status hoặc điều kiện kiểm tra.

Ngược lại, nếu `/ready` luôn trả 200 bất kể ứng dụng hỏng, active check chỉ tạo **cảm giác an toàn giả**. Giá trị của active check phụ thuộc độ tin cậy của endpoint và cấu hình đánh giá kết quả.

## 6. Khả năng `health_check` theo bản Nginx/module

Đây là điểm cần xác định **trước khi sao chép cấu hình**.

Trong nhiều bản **NGINX Open Source tiêu chuẩn**, passive failure detection bằng `max_fails`/`fail_timeout` sẵn có, nhưng directive tích hợp `health_check` không nằm trong tập tính năng mặc định. **NGINX Plus** có cơ chế active health check và cú pháp `health_check`; những bản phân phối/module/bộ điều khiển khác có thể cung cấp giải pháp của riêng mình.

Không kết luận mọi cài đặt Nginx đều hỗ trợ `health_check` chỉ vì một tài liệu hoặc ví dụ trên Internet có dòng đó.

### 6.1. Ví dụ cấu hình active health check cho NGINX Plus

**Ví dụ có điều kiện: chỉ áp dụng nếu bản Nginx đang chạy hỗ trợ tích hợp active health check tương ứng.**

```nginx
http {
    upstream app_pool {
        zone app_pool 64k;

        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;

            # NGINX Plus hoặc build/module hỗ trợ tương ứng:
            health_check interval=5s fails=2 passes=2 uri=/ready;
        }
    }
}
```

Ý nghĩa các phần quan trọng:

- `zone app_pool 64k;` tạo vùng nhớ chia sẻ cho nhóm upstream, phục vụ việc quản lý trạng thái theo cơ chế hỗ trợ.
- `health_check` khai báo trong HTTP `location` đang proxy đến upstream.
- `uri=/ready` là đường dẫn thăm dò backend.
- `interval=5s` là chu kỳ dự kiến giữa các lần probe.
- `fails=2` yêu cầu ngưỡng các lần probe thất bại trước khi đánh dấu unhealthy theo cơ chế checker.
- `passes=2` yêu cầu ngưỡng các lần thành công trước khi đánh dấu healthy trở lại.

Không xem các tham số trên là định nghĩa chung cho mọi bộ kiểm tra từ nhà cung cấp khác. Phải kiểm tra **phiên bản, license, module và tài liệu sản phẩm**.

Với bản Nginx không hỗ trợ, `nginx -t` có thể báo lỗi như:

```text
unknown directive "health_check"
```

Đó là vấn đề khả năng/module, **không** phải lý do để thay `health_check` bằng một directive “tương tự” chưa rõ hành vi.

### 6.2. Active check không phải mọi request ứng dụng

Với ví dụ trên, bộ checker gửi probe riêng tới `/ready`. Một probe thành công không có nghĩa mọi endpoint như `/api/orders` hoặc `/api/reports` chắc chắn thành công.

Mức độ kiểm tra được thiết kế theo hợp đồng health endpoint. Có thể kiểm tra trạng thái HTTP, header hoặc body theo cơ chế sản phẩm hỗ trợ, nhưng một probe càng sâu càng có chi phí và nguy cơ tạo false negative.

### 6.3. Health checking gRPC và các giao thức khác

HTTP `health_check` trong ví dụ không mặc nhiên áp dụng y hệt cho `grpc_pass`, WebSocket frames hoặc TCP/UDP `stream`.

Với gRPC có thể cần kiểm tra sức khỏe gRPC bằng cơ chế/module tương ứng (chẳng hạn `grpc_health_check` trên bản hỗ trợ). Với stream TCP/UDP, khả năng active checks và phương thức probe thuộc module/giải pháp stream, không phải HTTP `health_check`.

**Luôn xác định đúng giao thức và khả năng phiên bản trước khi lựa chọn health checker.**

## 7. So sánh active và passive theo tiêu chí vận hành

| Tiêu chí | Passive detection | Active health checking |
|---|---|---|
| Nguồn tín hiệu | Request người dùng thật | Probe định kỳ do checker tạo |
| Phát hiện khi không có traffic | Không tự có tín hiệu mới | Có thể nếu checker đang hoạt động |
| Chi phí probe | Không tạo traffic riêng | Có request/connection kiểm tra bổ sung |
| Phát hiện lỗi TCP/timeout khi phục vụ | Trực tiếp từ request thật | Có thể nếu probe cũng kiểm tra kênh đó |
| Phát hiện readiness ứng dụng | Chỉ khi traffic/status thực tế bộc lộ | Có thể nếu endpoint kiểm tra đúng |
| Tác động lên request đầu sau lỗi | Request thật có thể là phép thử đầu tiên | Có thể loại node trước khi request đầu đến |
| Quy tắc phục hồi | Sau thời gian tạm loại, cần request/thử mới | Checker có thể chủ động đo hồi phục |
| Sai số khi health endpoint quá đơn giản | Không cần health endpoint | Có thể đánh dấu healthy sai |
| Sai số khi traffic không đại diện | Có thể bỏ sót endpoint chưa được gọi | Probe có thể không đại diện workload thật |
| Tính năng Nginx | Passive có trong nhiều bản OSS | Tùy sản phẩm/module; NGINX Plus có hỗ trợ |
| Kết hợp retry | Có, tùy chính sách | Vẫn cần xử lý lỗi request thật và retry an toàn |

Hai cơ chế **bổ sung**, không loại trừ nhau. Một node có thể vừa vượt qua probe cách đây vài giây nhưng lại lỗi ngay khi request thật đến. Active check giúp định hướng chọn peer sớm, passive detection vẫn quan trọng để phản ứng với lỗi thực tế.

## 8. Độ trễ phát hiện và phục hồi

### 8.1. Passive: phụ thuộc tốc độ request

Nếu `max_fails=2` và `fail_timeout=10s`:

- Có đủ request lỗi phù hợp trong 10 giây: peer có thể sớm bị coi không khả dụng.
- Chỉ có một request sau mỗi 30 giây: các thất bại có thể không đủ để đạt ngưỡng trong một cửa sổ.
- Không có request: không có cơ sở để cập nhật tình trạng.
- Peer được thử lại sau khoảng thời gian đánh dấu không khả dụng; nó có thể tiếp tục lỗi và bị loại tiếp.

Không thể tính thời gian phát hiện passive chỉ từ hai tham số nếu chưa biết traffic rate, thuật toán chọn peer và điều kiện được tính là unsuccessful attempt.

### 8.2. Active: phụ thuộc lịch probe và ngưỡng

Giả sử checker hỗ trợ:

```text
interval = 5 giây
fails    = 2
passes   = 2
```

Nếu backend dừng ngay sau một lần probe thành công, bộ kiểm tra sẽ cần những probe thất bại kế tiếp để xác nhận. Trong mô hình đơn giản, thời gian phát hiện có thể ở mức vài chu kỳ probe, **cộng thêm thời gian timeout và lịch thực thi**.

Không nên viết chính xác “sau 10 giây chắc chắn loại node”: thời điểm lỗi xảy ra trong chu kỳ, network jitter, timeout và chính sách của checker ảnh hưởng thời gian thực.

Tương tự, khi backend hồi phục, cần đủ lần probe đạt điều kiện healthy theo `passes`. Nếu quá trình startup mất 30 giây, active check không biến node sẵn sàng sớm hơn.

### 8.3. Đánh đổi tốc độ và độ ổn định

Probe quá thường xuyên có thể:

- Tạo thêm tải CPU, DB hoặc network.
- Dễ đánh dấu node lỗi khi có nhiễu ngắn.
- Gây dao động healthy/unhealthy (flapping).
- Làm nhiều node đồng thời bị loại nếu shared dependency có sự cố thoáng qua.

Probe quá thưa hoặc ngưỡng quá cao có thể phát hiện lỗi chậm. Thiết kế hợp lý cần dựa trên **SLO, thời gian startup, chi phí probe và mức chấp nhận lỗi của người dùng**.

## 9. Liveness, readiness và startup không giống nhau

Health check không chỉ là request HTTP 200. Phải biết **endpoint trả 200 nói lên điều gì**.

### 9.1. Liveness — process còn hoạt động?

Ví dụ:

```http
GET /live HTTP/1.1
Host: backend.internal
```

`/live` có thể trả 200 khi process/event loop vẫn có khả năng xử lý request căn bản. Nó hữu ích cho hệ thống điều phối quyết định có cần restart process hay không.

Nếu biến `/live` thành một kiểm tra sâu của mọi dependency, một lỗi DB ngắn có thể làm các backend tự liên tục bị restart, khiến sự cố nặng hơn.

### 9.2. Readiness — node đã sẵn sàng nhận request?

`/ready` nên phản ánh khả năng phục vụ **loại request mà load balancer sắp gửi tới nó**:

```text
200  nếu backend sẵn sàng nhận request mới
503  nếu backend đang khởi động, draining hoặc thiếu dependency bắt buộc
```

Một readiness endpoint có thể kiểm tra:

- Server đã khởi tạo xong cấu hình và connection pools.
- Đã hoàn tất migration/loading dữ liệu bắt buộc.
- Các dependency thiết yếu đủ khả năng phục vụ.
- Node chưa vào chế độ bảo trì/draining.

Nhưng không nên thử mọi dependency tùy chọn hay một truy vấn cực nặng trên mỗi probe. Một health endpoint quá đắt có thể trở thành nguồn gây quá tải.

### 9.3. Startup — ứng dụng cần thời gian làm nóng

Một ứng dụng lớn có thể cần nhiều giây hoặc phút để tải model, cache hoặc schema. Trong giai đoạn này:

- Liveness vẫn có thể báo process sống.
- Readiness nên báo chưa sẵn sàng cho đến khi khởi tạo xong.
- Hệ thống điều phối có thể dùng chính sách startup riêng để tránh restart quá sớm.

Nginx active health checker muốn loại node khỏi routing nên thường cần **readiness** hơn là một endpoint chỉ xác nhận TCP mở.

### 9.4. Đừng check Nginx thay vì backend

Ví dụ:

```nginx
location = /health {
    return 200 "nginx is alive\n";
}
```

Endpoint này xác nhận Nginx đã nhận request và tạo response. Nó **không chứng minh** backend trong `app_pool` còn khỏe. Nếu dùng URL của front proxy để đánh giá sức khỏe backend, bộ kiểm tra có thể nhận 200 ngay cả khi cả nhóm backend đang lỗi.

Để kiểm tra từng backend, probe phải hướng tới backend cụ thể hoặc được tích hợp với thành phần có thể xem trạng thái từng peer.

## 10. Retry: hai câu hỏi tách biệt với health check

Nhiều người dùng lẫn:

- **Health:** backend nào nên được đưa vào tập lựa chọn?
- **Retry:** request **đang xử lý** gặp lỗi thì có nên thử peer khác không?

Ví dụ:

```nginx
http {
    upstream app_pool {
        server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;

            proxy_connect_timeout 2s;
            proxy_read_timeout 15s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
        }
    }
}
```

Trong cấu hình này:

1. Passive detection đánh giá lỗi khi Nginx giao tiếp với peer.
2. Nếu một lỗi thuộc danh sách `proxy_next_upstream` và còn khả năng thử, Nginx có thể chọn peer khác.
3. `proxy_next_upstream_tries 2;` giới hạn số lần thử upstream theo cơ chế directive.
4. Nếu backend A luôn lỗi, request tiếp theo có thể tránh A trong thời gian nó bị đánh dấu tạm không khả dụng.
5. Dù có active health checking, **request thật vẫn có thể lỗi bất ngờ**; retry/timeout vẫn cần thiết trong các tình huống phù hợp.

### 10.1. Retry không phải lúc nào cũng thực hiện được

Nginx chỉ có thể chuyển sang peer khác nếu chưa gửi phần response làm việc thử lại không còn khả thi tới client. Nếu đã gửi một phần body, Nginx không thể xóa những byte mà client đã nhận rồi thay bằng response mới như chưa có chuyện gì.

Với request có body, việc retry còn chịu các ràng buộc của streaming/request buffering và việc request đã được gửi tới upstream.

### 10.2. Non-idempotent request là rủi ro lớn

`POST /orders` hoặc `POST /payments` có thể tạo trạng thái mới. Nếu backend A đã tạo đơn hàng nhưng kết nối bị ngắt trước khi Nginx nhận response, retry sang B có thể tạo đơn hàng trùng.

Theo hành vi HTTP proxy, Nginx thường không retry những request non-idempotent như POST/PATCH/LOCK sau khi request đã được gửi tới upstream, trừ khi điều kiện/cấu hình cho phép rõ ràng; `non_idempotent` là một tùy chọn phải sử dụng cực kỳ thận trọng.

Để thử lại các thao tác có tác dụng phụ một cách an toàn, ứng dụng cần cơ chế như **idempotency key**, transaction boundary và hợp đồng API rõ ràng. Health check không cung cấp những bảo đảm này.

### 10.3. Retry có thể khuếch đại quá tải

Giả sử cụm có ba node, tất cả đang chậm do DB chung:

```text
Client request → A timeout
               → B timeout
               → C timeout
```

Một request người dùng có thể tạo nhiều lần thử tới backend. Nếu mọi client đều retry, hệ thống có thể nhận **nhiều upstream attempts hơn số request gốc**, làm shared dependency càng quá tải.

Cần cân nhắc số lần thử, tổng thời gian, circuit breaker ở tầng phù hợp, rate limiting và sự phối hợp retry giữa client, gateway, Nginx và backend.

## 11. Chuyển hướng request sau khi backend bị loại

Giả sử:

```nginx
upstream api_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=1 fail_timeout=10s;
}
```

Backend B bị lỗi kết nối và đủ điều kiện để Nginx đánh dấu không khả dụng. Trong khoảng fail timeout, Nginx có thể chọn A cho những request mới thay vì tiếp tục thử B.

Khi B hồi phục về mạng:

- Passive detection không nhất thiết có một probe riêng để thông báo B đã khỏe.
- Sau khoảng đánh dấu không khả dụng, B có thể được thử trở lại bằng traffic thật.
- Nếu lần thử đó thành công, peer có thể tiếp tục phục vụ.
- Nếu vẫn thất bại, peer có thể lại bị loại theo cơ chế configured.

Với active checker tích hợp, một probe thành công đủ ngưỡng có thể đưa B trở lại tập healthy **trước khi có request ứng dụng mới**.

### 11.1. `down` là thao tác thủ công, không phải health check tự động

```nginx
upstream api_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002 down;
}
```

`down` đánh dấu một peer không tham gia chọn theo cấu hình. Nó không đồng nghĩa `max_fails` và cũng không tự biết khi nào node đã sẵn sàng để xóa `down`.

Trong một quy trình bảo trì, có thể dùng `down` hoặc cơ chế draining tương ứng để ngừng chuyển request mới tới node trước khi cập nhật. Cần lập kế hoạch để không làm mất kết nối dài đang tồn tại hoặc trạng thái phiên.

### 11.2. Một backend trả 200 nhưng không xử lý được nghiệp vụ

Nếu B trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"ready":false}
```

thì passive HTTP proxy sẽ không tự phân tích JSON này như một chỉ báo lỗi. Active checker cũng có thể coi nó thành công nếu chỉ yêu cầu status 2xx/3xx.

Nếu ứng dụng cần diễn đạt chưa sẵn sàng, nên dùng **HTTP 503 phù hợp** hoặc một điều kiện kiểm tra body/header được active checker hỗ trợ, thay vì gửi 200 rồi kỳ vọng load balancer tự hiểu nội dung.

## 12. Lab độc lập: quan sát passive detection

Bài lab dùng **một Nginx instance thử nghiệm** với hai backend giả lập và một front proxy:

- Backend A ở `127.0.0.1:19081` trả HTTP 200.
- Backend B ở `127.0.0.1:19082` trả HTTP 503.
- Front proxy ở `127.0.0.1:18080` gửi request qua upstream `lab_pool`.
- Trên front proxy, `proxy_next_upstream http_503` cho phép đánh giá 503 là unsuccessful attempt và cân nhắc retry sang A.

Lab cố ý **không sử dụng `health_check`**, nên có thể minh họa passive detection trên Nginx hỗ trợ HTTP upstream proxy thông thường.

### 12.1. Sơ đồ

```mermaid
flowchart LR
    C["curl /api/item"] --> F["Front Nginx: 18080"]
    F --> A["A: 19081 trả 200"]
    F --> B["B: 19082 trả 503"]
    B -. "503 được cấu hình là unsuccessful attempt" .-> F
    F -. "Có thể retry" .-> A
```

### 12.2. Chuẩn bị thư mục log riêng

Trên Linux thử nghiệm:

```bash
mkdir -p /tmp/nginx-health-lab/logs
```

Không thực hiện lab trên các cổng/PID hoặc thư mục log đang dùng cho production. Kiểm tra Nginx worker có quyền ghi vào thư mục đã tạo.

### 12.3. Cấu hình đầy đủ

Lưu tại `/tmp/nginx-health-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-health-lab/nginx.pid;
error_log /tmp/nginx-health-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format health_trace
        '"$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /tmp/nginx-health-lab/logs/access.log health_trace;

    upstream lab_pool {
        server 127.0.0.1:19081 max_fails=1 fail_timeout=10s;
        server 127.0.0.1:19082 max_fails=1 fail_timeout=10s;
    }

    # Backend A khỏe.
    server {
        listen 127.0.0.1:19081;
        server_name backend-a.test;
        default_type text/plain;

        location = /ready {
            return 200 "A ready\n";
        }

        location /api/ {
            return 200 "response from A\n";
        }
    }

    # Backend B đang chưa sẵn sàng.
    server {
        listen 127.0.0.1:19082;
        server_name backend-b.test;
        default_type text/plain;

        location = /ready {
            return 503 "B not ready\n";
        }

        location /api/ {
            return 503 "backend B unavailable\n";
        }
    }

    # Front reverse proxy.
    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location /api/ {
            proxy_pass http://lab_pool;

            # Tính HTTP 503 là unsuccessful attempt và có thể retry.
            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
        }
    }
}
```

Trong lab, tất cả các server nằm trong cùng Nginx instance. Đây là mô phỏng **hành vi HTTP và upstream selection**, không mô phỏng failure domain độc lập: việc dừng Nginx lab sẽ làm cả A, B và front cùng dừng.

### 12.4. Kiểm tra và chạy instance thử

```bash
nginx -t \
  -c /tmp/nginx-health-lab/nginx.conf \
  -p /tmp/nginx-health-lab/
```

`nginx -t` chỉ kiểm tra cấu hình, **không tự khởi chạy** Nginx. Nếu các cổng còn trống và đã chuẩn bị quyền truy cập phù hợp, khởi động instance riêng:

```bash
nginx \
  -c /tmp/nginx-health-lab/nginx.conf \
  -p /tmp/nginx-health-lab/
```

Không khởi chạy thêm instance nếu lab đã hoạt động. Khi cần sửa cấu hình, kiểm tra lại và reload đúng instance dùng PID/prefix riêng.

### 12.5. Quan sát backend trực tiếp

```bash
curl -i http://127.0.0.1:19081/ready
curl -i http://127.0.0.1:19082/ready
curl -i http://127.0.0.1:19081/api/item
curl -i http://127.0.0.1:19082/api/item
```

Kết quả dự kiến:

| Địa chỉ | Response | Điều được xác nhận |
|---|---|---|
| A `/ready` | 200 | Endpoint readiness mô phỏng thành công |
| B `/ready` | 503 | Endpoint readiness mô phỏng thất bại |
| A `/api/item` | 200 | Backend A phục vụ ứng dụng |
| B `/api/item` | 503 | Backend B trả status chưa sẵn sàng |

**Quan trọng:** Các lệnh trực tiếp đến A và B **không** khiến front upstream `lab_pool` tự cập nhật passive failure count. Passive detection của front cần những request đi **qua front proxy**.

### 12.6. Gửi traffic qua front

```bash
curl -i http://127.0.0.1:18080/api/item
curl -i http://127.0.0.1:18080/api/item
curl -i http://127.0.0.1:18080/api/item
curl -i http://127.0.0.1:18080/api/item
```

Với Round Robin, Nginx có thể thử A hoặc B theo thứ tự lựa chọn. Khi B được thử và trả 503:

1. `http_503` làm B có một unsuccessful attempt theo chính sách đã cấu hình.
2. Với `max_fails=1`, B có thể bị đánh dấu tạm không khả dụng.
3. Vì `proxy_next_upstream_tries 2` và A đang khỏe, front có thể thử A cho request hiện tại.
4. Những request mới trong khoảng B bị loại thường đi tới A.

**Không dự đoán rằng mọi request đều phải xuất hiện 503 ở client.** Nginx có thể retry thành công nên response cuối là 200, dù upstream B đã trả 503 ở một lần thử.

### 12.7. Đọc `$upstream_addr` và `$upstream_status`

```bash
tail -n 20 /tmp/nginx-health-lab/logs/access.log
tail -n 30 /tmp/nginx-health-lab/logs/error.log
```

Ví dụ một dòng access log:

```text
"GET /api/item HTTP/1.1" status=200 upstream="127.0.0.1:19082, 127.0.0.1:19081" upstream_status="503, 200" upstream_time="0.001, 0.001"
```

Đây là dữ liệu **minh họa**, không phải output cố định. Nó cho thấy **một HTTP request của client có thể có hai upstream attempts**:

- Thử B trước, nhận 503.
- Thử A sau, nhận 200.
- Client cuối cùng nhận 200.

Nếu chỉ đọc `$status=200`, bạn có thể bỏ qua tín hiệu B đã lỗi. Vì vậy, `$upstream_addr` và `$upstream_status` quan trọng khi điều tra retry.

### 12.8. Thử khác biệt khi không coi 503 là unsuccessful attempt

Trong front `location /api/`, thay:

```nginx
proxy_next_upstream error timeout http_503;
```

bằng:

```nginx
proxy_next_upstream error timeout;
```

Sau `nginx -t` và reload đúng instance thử nghiệm, request đến B có thể nhận response **503 trực tiếp** mà Nginx không retry sang A chỉ vì status 503. 503 khi đó cũng không thuộc nhóm status được cấu hình để tính unsuccessful attempt theo cơ chế tương ứng.

Các lần thử tiếp theo có thể tiếp tục chọn B nếu không có loại lỗi khác. Điều này cho thấy **phân loại lỗi theo status** là một phần của thiết kế passive detection.

### 12.9. Thử khôi phục node

Trong lab, sửa block B để `location /api/` và `location = /ready` cùng trả 200, sau đó kiểm tra `nginx -t` và reload. Quan sát sau khi khoảng `fail_timeout` trước đó kết thúc, các request mới có thể lại được phân phối tới B.

Không dựa vào lần reload như một phép mô phỏng chính xác toàn bộ thuật toán recovery. Với production, cần thử node thật bị mất kết nối, node trả 503 và node hồi phục mà không phải reload cả front proxy.

### 12.10. Dừng lab an toàn

```bash
nginx -s quit \
  -c /tmp/nginx-health-lab/nginx.conf \
  -p /tmp/nginx-health-lab/
```

Xác nhận instance dừng trước khi dọn thư mục lab. Không chạy lệnh stop với config hoặc PID production.

## 13. Thực hành active check ở tầng nào?

Một hệ thống hiện đại có thể có nhiều tầng:

```text
Client → CDN / Edge LB → Nginx ingress → API gateway → Backend → Database
```

Mỗi tầng có thể có health checker riêng:

- **CDN/Edge LB:** kiểm tra Nginx ingress có nhận và xử lý HTTP không.
- **Nginx hoặc controller quản lý upstream:** kiểm tra từng backend có nhận request ứng dụng không.
- **Orchestrator (ví dụ Kubernetes):** kiểm tra liveness/readiness của container/pod rồi quản lý endpoints.
- **Monitoring:** đo sức khỏe ở mức toàn hệ thống và cảnh báo.

Các tín hiệu này không tương đương. Ví dụ probe vào front Nginx `/health` có thể trả 200 trong khi một backend trả 503. Ngược lại, backend riêng lẻ có thể healthy nhưng firewall giữa Nginx và backend đang chặn kết nối.

### 13.1. Không tạo chuỗi health check vòng quanh

Nếu endpoint readiness của backend lại gọi qua public Nginx rồi chọn chính backend đó, bạn có thể tạo vòng lặp phụ thuộc hoặc đánh giá sai: request health được chuyển sang **peer khác** đang khỏe, làm backend bị lỗi vẫn bị xem là healthy.

Một health checker cho từng upstream peer cần xác định rõ **nó đang probe chính peer nào**.

### 13.2. Health endpoint nên chi phí thấp

Một probe 5 giây/lần trên 100 backend tương ứng khoảng 20 probe mỗi giây chỉ ở một bộ kiểm tra nếu mỗi node nhận một probe mỗi chu kỳ; nhiều instance checker có thể làm số probe tăng thêm. Nếu mỗi probe chạy truy vấn DB nặng, health checking có thể gây tải không cần thiết.

Thiết kế readiness nên đủ phản ánh khả năng phục vụ, đồng thời rẻ, có timeout hợp lý và tránh tác dụng phụ.

### 13.3. Startup và draining khi rollout

Trong deployment:

1. Node mới khởi động nhưng chưa ready → không nên nhận traffic thật.
2. Khi đã sẵn sàng → active check hoặc controller đưa node vào tập phục vụ.
3. Khi chuẩn bị thay node → có thể đánh dấu không ready, chờ request hiện hữu hoàn tất.
4. Sau đó mới dừng tiến trình.

Passive detection không phù hợp để làm **cơ chế duy nhất** cho rollout zero-downtime vì nó không tự dự báo node đang chuẩn bị dừng hoặc chờ startup xong.

## 14. Session, sticky routing và consistent hashing khi failover

Một số upstream dùng:

```nginx
upstream session_pool {
    hash $cookie_session_id consistent;

    server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
}
```

Consistent hashing cố giữ request cùng khóa trên cùng backend khi membership ổn định. Khi backend đó lỗi, health/failover có thể làm request được gửi sang node khác.

**Không có bảo đảm rằng node thay thế chứa session đang lưu trong RAM node cũ.** Để dịch vụ vẫn hoạt động sau failover, nên dùng shared session store, stateless signed tokens theo thiết kế phù hợp, replication hoặc cơ chế phục hồi session.

Nếu cookie `session_id` thiếu, nhiều request có thể dùng chung khóa rỗng và dồn về một node; khi node đó lỗi, một lượng lớn request có thể đột ngột chuyển sang node khác. Đây là lý do cần nhìn cả **phân bố traffic theo key** và trạng thái health, không chỉ tổng số peer healthy.

## 15. Health checks và WebSocket, SSE, gRPC

### 15.1. WebSocket

WebSocket thiết lập kết nối qua HTTP Upgrade rồi duy trì kênh hai chiều. Active HTTP readiness có thể kiểm tra **khả năng nhận kết nối mới**, nhưng không tự chuyển một WebSocket connection đang hoạt động sang backend khác khi node chết.

Nếu node ngắt, client thường cần reconnect, và ứng dụng phải thiết kế quản lý state, re-subscribe hoặc resume dữ liệu phù hợp. Passive failure detection trong HTTP handshake không bảo đảm phát hiện mọi hỏng hóc sau khi tunnel đã được thiết lập.

### 15.2. SSE và response streaming

Với Server-Sent Events, một request có thể kéo dài rất lâu. Nếu backend ngừng phát dữ liệu, Nginx có thể cần timeout/heartbeat và cơ chế reconnect của client để xử lý; health endpoint riêng không đo được mọi điều kiện của một stream hiện hữu.

Một backend có readiness tốt khi probe ngắn nhưng bị nghẽn khi phát hàng nghìn stream vẫn có thể gây lỗi thực tế. Cần theo dõi số active connections, tốc độ gửi, timeout và hàng đợi.

### 15.3. gRPC

gRPC dựa trên HTTP/2 với các cơ chế status/metadata riêng. Một HTTP GET `/ready` không tự chứng minh gRPC method tương ứng hoạt động. Nếu cần gRPC health checking, dùng giao thức/dịch vụ health gRPC và module/giải pháp hỗ trợ thích hợp.

Không giả định directive `proxy_next_upstream` của HTTP proxy và `health_check` cho HTTP có semantics y hệt `grpc_next_upstream` hoặc `grpc_health_check`; đối chiếu đúng tài liệu module.

## 16. Quan sát hệ thống: đừng chỉ nhìn `$status` cuối

Khi có retry, response cuối có thể là 200 dù một upstream đã lỗi trước đó. Một log phù hợp:

```nginx
http {
    log_format upstream_health
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-health.log upstream_health;
}
```

**Các biến:**

| Biến | Ý nghĩa |
|---|---|
| `$status` | HTTP status cuối gửi cho client |
| `$upstream_addr` | Địa chỉ peer đã được thử; có thể là danh sách khi retry |
| `$upstream_status` | Status các lần thử upstream theo quy tắc log |
| `$upstream_connect_time` | Thời gian kết nối tới upstream |
| `$upstream_response_time` | Thời gian xử lý response upstream |
| `$request_time` | Tổng thời gian request theo cách Nginx đo |

Không suy rằng mỗi phần tử trong các biến upstream luôn có status hợp lệ; connection failure có thể xuất hiện dưới dạng giá trị đặc biệt hoặc status do Nginx biểu diễn. Cần đọc toàn bộ dòng log cùng error log.

### 16.1. Tín hiệu nên giám sát

| Tín hiệu | Mục đích |
|---|---|
| Số peer healthy/unhealthy theo từng upstream | Biết khả năng phục vụ còn lại |
| Số request và retry mỗi peer | Phát hiện backend lỗi dù client vẫn nhận 200 |
| Tỷ lệ 502/503/504 từ Nginx | Theo dõi lỗi cuối |
| Tỷ lệ lỗi và timeout upstream | Xác định lỗi ở bước giao tiếp backend |
| `$upstream_connect_time` và `$upstream_response_time` | Tìm node chậm/không kết nối |
| CPU, memory, active connections, queue mỗi backend | Phát hiện bão retry hoặc quá tải |
| Thời gian backend từ restart đến ready | Điều chỉnh startup/readiness check |
| Số lần đổi healthy ↔ unhealthy | Nhận biết health check flapping |
| Số lần probe timeout | Phân biệt mạng, backend và health endpoint chậm |
| Số request non-idempotent bị retry | Kiểm soát nguy cơ side effects |

Một external monitoring system có thể đo các tín hiệu này và cảnh báo, nhưng việc dùng kết quả để tự loại peer khỏi Nginx vẫn đòi hỏi cơ chế tích hợp routing.

### 16.2. Kiểm tra config đang dùng

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
nginx -T
```

- `nginx -v`: phiên bản binary.
- `nginx -V`: build/options/module; chú ý binary đang dùng có thể khác process service.
- `nginx -t`: kiểm tra cú pháp và một số tài nguyên cấu hình.
- `nginx -T`: hiển thị nội dung cấu hình được nạp cùng các file include.

`nginx -T` có thể in những thông tin nhạy cảm. Khi rà soát production, giữ output trong phạm vi được phép và che dữ liệu cần bảo vệ.

Sau khi sửa cấu hình và `nginx -t` thành công, sử dụng phương thức reload phù hợp với **đúng Nginx instance**, sau đó gửi request kiểm chứng và quan sát log. **Cú pháp hợp lệ không chứng minh backend đã được kiểm tra hoặc failover an toàn.**

## 17. Các lỗi hiểu sai thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`max_fails=2` nghĩa là cứ hai HTTP 404 thì node bị loại.” | HTTP 404 không được xem là unsuccessful attempt theo cơ chế upstream proxy |
| “`fail_timeout=10s` là timeout của request.” | Nó là cửa sổ thống kê lỗi và thời gian tạm coi peer không khả dụng |
| “Nginx tự probe `/health` khi có `max_fails`.” | Passive detection quan sát request thật, không tự phát health probe |
| “Không có traffic thì passive cũng kiểm tra được recovery.” | Không có request thì không có phép thử thực tế mới |
| “`health_check` chắc chắn chạy trên mọi Nginx.” | Phụ thuộc sản phẩm/phiên bản/module, ví dụ NGINX Plus |
| “Bộ monitoring gọi `curl /ready` sẽ tự bỏ node khỏi upstream.” | Chỉ khi tích hợp trạng thái monitoring với cơ chế routing |
| “Cổng TCP mở là backend ready.” | Process có thể trả lỗi ứng dụng dù TCP chấp nhận |
| “Front Nginx trả 200 ở `/health` nghĩa là các backend khỏe.” | Response 200 có thể chỉ do Nginx trả trực tiếp |
| “Trả 200 với `ready=false` là đủ.” | Checker chỉ xét HTTP status có thể coi node khỏe |
| “Response cuối là 200, không có backend nào lỗi.” | Nginx có thể đã retry sau một attempt thất bại |
| “Active check phát hiện mọi request hỏng.” | Probe không bao phủ hết business path, dữ liệu, tải hoặc trạng thái stream |
| “Consistent hashing bảo vệ session khi node chết.” | Định tuyến không tự sao chép session/data |
| “Retry POST không có rủi ro.” | Có thể tạo side effects trùng nếu backend đã xử lý |
| “Cứ tăng số lần retry sẽ tăng availability.” | Retry quá nhiều có thể khuếch đại sự cố và quá tải |

## 18. Bài tập vận dụng có đáp án

### Bài 1. Phân biệt cơ chế

Một backend dừng lúc 02:00 khi không có request. Đến 02:30 mới có client đầu tiên. Passive detection có thể chắc chắn đã đánh dấu backend unhealthy từ 02:00 không?

**Đáp án:** Không. Passive detection cần request thật để nhận lỗi; có thể chỉ phát hiện khi request lúc 02:30 thử vào backend. Active checker tích hợp, nếu hoạt động và có probe thất bại, có thể phát hiện trước đó.

### Bài 2. Đọc `max_fails` và `fail_timeout`

```nginx
server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
```

Hai lần lỗi phù hợp xảy ra cách nhau 3 giây, trong nhóm có backend thay thế. Điều gì có thể xảy ra?

**Đáp án:** Nếu hai sự kiện được tính là unsuccessful attempts, peer có thể bị coi tạm không khả dụng trong khoảng fail_timeout. Đây không phải khẳng định mọi HTTP status đều được tính lỗi.

### Bài 3. HTTP 503 có tự làm node unhealthy?

```nginx
location / {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout;
}
```

Backend B trả 503 cho request thật. Nginx có tự động coi 503 này là unsuccessful attempt theo cấu hình trên không?

**Đáp án:** Không, chỉ vì response có mã 503 thì chưa đủ. Cần xem `proxy_next_upstream http_503` và cơ chế upstream tương ứng; chính sách hiện tại không đưa 503 vào các status được tính theo mục đích đó.

### Bài 4. Một peer duy nhất

Một `upstream` chỉ có một server và `max_fails=1 fail_timeout=10s`. Có tự loại peer đó khỏi routing theo cơ chế passive như nhóm nhiều server không?

**Đáp án:** Thông thường không; Nginx không đánh dấu server duy nhất là unavailable theo các tham số này. Nhưng request vẫn có thể thất bại vì backend thực sự không hoạt động.

### Bài 5. Kiểm tra readiness

Backend đã mở TCP và `/live` trả 200, nhưng chưa kết nối xong tới database bắt buộc để phục vụ API. Health checker chọn URL nào hợp lý hơn để quyết định nhận traffic?

**Đáp án:** `/ready` được thiết kế phản ánh điều kiện phục vụ API. Liveness có thể chỉ cho biết process còn sống, chưa chứng minh sẵn sàng.

### Bài 6. Retry và kết quả cuối

Access log ghi:

```text
status=200 upstream_status="503, 200"
```

Có thể kết luận gì?

**Đáp án:** Request cuối thành công nhưng đã có một upstream attempt trả 503 trước khi retry thành công. Cần đối chiếu `$upstream_addr`, retry policy và error log để xác định peer gây lỗi.

### Bài 7. Active check bên ngoài

Một cronjob cứ 5 giây chạy `curl` tới `/ready` của từng backend và gửi cảnh báo Slack. Nginx OSS có tự ngừng chọn backend lỗi không?

**Đáp án:** Không chỉ vì cronjob tồn tại. Phải có cơ chế đưa kết quả probe vào trạng thái/membership của upstream hoặc sử dụng load balancer tích hợp active checks.

### Bài 8. Trạng thái phản hồi sai

Backend trả HTTP 200 với body `{"ready":false}`. Một active checker chỉ kiểm tra 2xx/3xx sẽ đánh giá ra sao?

**Đáp án:** Nó có thể đánh giá node healthy vì HTTP status vẫn 200. Nên dùng status phù hợp, ví dụ 503 khi chưa sẵn sàng, hoặc điều kiện match body/header được checker hỗ trợ.

### Bài 9. Retry POST

Một API thanh toán có thể đã xử lý POST nhưng mất kết nối trước khi trả response. Retry trên node khác có an toàn chỉ vì load balancer có ba backend không?

**Đáp án:** Không. Có thể xử lý giao dịch hai lần. Cần thiết kế idempotency key, lưu trạng thái giao dịch và retry policy cẩn trọng.

### Bài 10. Probe quá sâu

Mỗi active health probe chạy một truy vấn DB lớn; cụm có 200 backend và hàng chục checker. Vấn đề gì có thể xảy ra?

**Đáp án:** Probe tạo tải đáng kể và có thể gây lỗi lan truyền hoặc flapping. Cần health endpoint chi phí thấp, mức kiểm tra vừa đủ và chu kỳ phù hợp.

### Bài 11. Thay backend khi đang có WebSocket

Một WebSocket connection đang gắn vào backend A. A bị active checker đánh dấu unhealthy. Kết nối đó có tự động chuyển liền sang B không?

**Đáp án:** Không. Health checker thường ảnh hưởng đến lựa chọn cho kết nối/request mới; ứng dụng và client cần xử lý disconnect, reconnect và khôi phục state.

### Bài 12. Chọn giữa hai cơ chế

Ứng dụng chỉ nhận vài request mỗi giờ, nhưng yêu cầu backend chưa ready không được nhận request người dùng đầu tiên. Chỉ passive detection có đủ không?

**Đáp án:** Thường không đủ vì ít traffic làm phát hiện chậm. Cần active readiness checking tích hợp với routing hoặc cơ chế điều phối đảm bảo chỉ đưa peer đã ready vào upstream.

## 19. Checklist review availability và retry

Trước khi áp dụng một thay đổi lên production, hãy kiểm tra:

- [ ] Đã phân biệt **lỗi quan sát từ request thật** với **probe chủ động**.
- [ ] Biết bản Nginx/module nào thực sự hỗ trợ active health checking.
- [ ] Hiểu `max_fails`, `fail_timeout` và trường hợp chỉ một peer.
- [ ] Đã xác định các HTTP status nào được coi là unsuccessful attempts.
- [ ] Đã chọn `proxy_next_upstream`, `proxy_next_upstream_tries` và timeout phù hợp.
- [ ] Đã kiểm tra an toàn của retry cho POST/PATCH/LOCK và các thao tác có side effects.
- [ ] Có ít nhất một backend thay thế thực sự khỏe nếu muốn failover.
- [ ] Endpoint `/ready` phản ánh khả năng phục vụ ứng dụng, không chỉ TCP hay process sống.
- [ ] Health endpoint không tạo quá nhiều tải hoặc tác động phụ.
- [ ] Đã kiểm thử failure: connection refused, timeout, 503, HTTP 200 nhưng not-ready.
- [ ] Đã kiểm thử recovery: backend khởi động lại, readiness phục hồi, node vào lại tập phục vụ.
- [ ] Đã kiểm thử tải thấp và tải cao, tránh giả định passive sẽ phát hiện cùng tốc độ.
- [ ] Có giám sát upstream attempts, status cuối, độ trễ và số peer khỏe.
- [ ] Có cách xử lý khi **toàn bộ backend cùng unhealthy**.
- [ ] Các session/data không bị mất chỉ vì request chuyển node.
- [ ] Đã xác minh đúng Nginx instance, chạy `nginx -t` và thử request thực tế sau thay đổi.

## 20. Kết luận

**Passive detection** trả lời: *“Backend đã lỗi như thế nào trong những request Nginx thật sự thử gửi tới nó?”* Nó dựa vào `max_fails`, `fail_timeout` và quy tắc unsuccessful attempts liên quan đến `proxy_next_upstream`. Đây là cơ chế hữu ích và sẵn có trong nhiều bản Nginx, nhưng tốc độ phát hiện phụ thuộc traffic.

**Active health checking** trả lời: *“Nếu chưa có request người dùng, backend hiện có sẵn sàng nhận request mới không?”* Nó dùng probe định kỳ và trạng thái healthy/unhealthy dựa trên điều kiện được thiết kế. Khả năng tích hợp active check vào Nginx tùy sản phẩm/phiên bản/module; không mặc định mọi bản Nginx có directive `health_check`.

Trong một hệ thống đáng tin cậy, hai cơ chế thường bổ sung cho nhau: active readiness ngăn gửi request vào node chưa sẵn sàng, passive detection phản ứng với lỗi thật giữa các chu kỳ probe, còn retry xử lý request hiện tại **trong giới hạn an toàn của giao thức và nghiệp vụ**. Kết quả cuối cần được xác nhận bằng log, phép thử failure/recovery và việc backend thực sự phục vụ thành công.

## Tài liệu tham khảo

- [NGINX — ngx_http_upstream_module: server, max_fails, fail_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — ngx_http_proxy_module: proxy_next_upstream_tries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_tries)
- [NGINX — HTTP Health Checks (NGINX Plus)](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [NGINX — ngx_http_upstream_hc_module (NGINX Plus)](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html)
- [NGINX — Load Balancing](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/)
