# Cấu hình điều kiện thử upstream khác bằng proxy_next_upstream

Một Nginx reverse proxy nhận request `GET /products/42` và chuyển đến backend A. Backend A từ chối kết nối, hoặc trả HTTP 502, hoặc phản hồi chậm. Nginx có nên thử backend B? Nếu client đang gửi `POST /payments` và backend A đã tạo giao dịch nhưng kết nối đứt trước khi trả kết quả, thử lại ở backend B có thể khiến khách hàng bị tính tiền hai lần. Cả hai tình huống đều liên quan đến **retry**, nhưng cách xử lý an toàn không thể giống nhau.

Trong Nginx HTTP reverse proxy, directive **`proxy_next_upstream`** xác định **những loại lỗi/trạng thái nào cho phép chuyển request sang một upstream server khác**. Việc chuyển tiếp còn phụ thuộc các giới hạn về số lần thử, thời gian, tình trạng các peer, phương thức HTTP, khả năng phát lại request body và thời điểm response đã được gửi tới client.

Bài thuộc chương **Khả dụng và thử lại** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung còn liên quan đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **chọn điều kiện retry bằng `proxy_next_upstream` sao cho tăng khả dụng mà không nhân đôi tác dụng phụ hoặc tạo bão request lên hệ thống đang lỗi**.

Sau khi học, bạn có thể:

- Phân biệt lỗi kết nối, timeout, response header không hợp lệ và các HTTP status 500/502/503/504/429/403/404 trong quyết định retry.
- Giải thích cú pháp `proxy_next_upstream`, giá trị mặc định, `off` và các tham số `non_idempotent`.
- Giới hạn vòng retry bằng `proxy_next_upstream_tries` và `proxy_next_upstream_timeout`, khác với connect/read/send timeout của từng attempt.
- Nhận biết khi nào retry không thể thực hiện vì **đã gửi response cho client** hoặc đã **bắt đầu chuyển request body theo luồng**.
- Đánh giá ảnh hưởng của request idempotency, rate limit, passive upstream failure, session state và retry storm.
- Tạo lab Nginx gồm nhiều backend, dùng `curl` và log `$upstream_addr`/`$upstream_status` để kiểm tra số lần thử thực tế.

## 1. Điều gì xảy ra khi proxy tới một nhóm upstream?

Cấu hình cơ bản:

```nginx
upstream app_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;
    }
}
```

`upstream` chứa **những backend có thể được lựa chọn**. Giả sử Nginx ban đầu chọn `127.0.0.1:9001`. Nếu attempt này gặp một lỗi mà `proxy_next_upstream` cho phép thử lại, Nginx có thể chọn một peer khác còn khả dụng, chẳng hạn `127.0.0.1:9002`.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx reverse proxy
    participant A as Backend A
    participant B as Backend B
    C->>N: GET /products/42
    N->>A: Attempt 1
    A-->>N: HTTP 502
    Note over N: Có http_502 trong proxy_next_upstream?
    N->>B: Attempt 2 (nếu cho phép)
    B-->>N: HTTP 200 + body
    N-->>C: HTTP 200 + body của B
```

**Client thường thấy một HTTP response cuối cùng** chứ không thấy mọi attempt upstream. Nếu không có retry hoặc tất cả attempt đều lỗi, client có thể thấy phản hồi lỗi. Nếu attempt thứ hai thành công, response cuối có thể là 200 dù upstream A trước đó đã trả 502.

Tuy nhiên, **có nhiều backend không đồng nghĩa Nginx tự retry mọi lỗi**, và có khai `proxy_next_upstream` cũng không bảo đảm request sẽ được gửi lại. Nginx cần một peer khác có thể dùng và còn thỏa các giới hạn retry.

## 2. proxy_next_upstream điều khiển điều kiện nào?

Cú pháp trong HTTP proxy module:

```nginx
proxy_next_upstream error timeout;
```

Giá trị này là **mặc định** theo tài liệu Nginx: cho phép xét chuyển sang upstream server khác khi xảy ra **error** hoặc **timeout** thuộc các giai đoạn được chỉ định.

Một cấu hình mở rộng:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_next_upstream error timeout invalid_header
                        http_500 http_502 http_503 http_504;
}
```

Các tham số quan trọng:

| Tham số | Trường hợp Nginx xét thử upstream khác | Ghi chú |
| --- | --- | --- |
| `error` | Lỗi khi thiết lập kết nối upstream, gửi request hoặc đọc response header | Gồm nhiều lỗi mạng/I/O, không đồng nghĩa HTTP 500 |
| `timeout` | Hết thời gian khi kết nối, gửi request hoặc đọc response header | Timeout của từng giai đoạn có directive riêng |
| `invalid_header` | Upstream trả response header trống/không hợp lệ | Liên quan định dạng HTTP/header, không phải “JSON body sai” |
| `http_500` | Upstream trả HTTP 500 | **Không được retry mặc định** nếu không chỉ định |
| `http_502` | Upstream trả HTTP 502 | Phải khai báo mới được retry dựa trên **HTTP 502 từ upstream** |
| `http_503` | Upstream trả HTTP 503 | Có thể là quá tải/bảo trì; cần tránh khuếch đại tải |
| `http_504` | Upstream trả HTTP 504 | Không phải mọi timeout đều an toàn để phát lại request |
| `http_429` | Upstream trả HTTP 429 Too Many Requests | Cẩn trọng: chuyển sang node khác có thể vô hiệu chủ đích rate limit |
| `http_403` | Upstream trả HTTP 403 Forbidden | Có thể cấu hình xét retry, **nhưng không được tính là unsuccessful attempt để đánh dấu peer lỗi** |
| `http_404` | Upstream trả HTTP 404 Not Found | Tương tự 403; phần lớn API **không nên retry** khi không tìm thấy tài nguyên |
| `non_idempotent` | Cho phép xét retry request method không idempotent sau khi request đã được gửi tới upstream | **Nguy cơ gửi lặp một thao tác có side effect** |
| `off` | Tắt chuyển request sang upstream khác theo cơ chế này | Không có nghĩa backend ngừng trả lỗi hoặc upstream health check bị tắt |

```nginx
# Ví dụ: không chuyển request sang peer khác.
location /must-fail-directly/ {
    proxy_pass http://app_pool;
    proxy_next_upstream off;
}
```

Mặc định, `proxy_next_upstream` **không bật** `http_500`, `http_502`, `http_503`, `http_504` hoặc `http_429`. Vì vậy có sự khác nhau giữa:

- Kết nối đến upstream bị từ chối → có thể thuộc `error` và được retry mặc định.
- Upstream **đã trả phản hồi HTTP 502 hợp lệ** → cần `http_502` để được retry theo status.
- Nginx tự trả 502 khi không kết nối được tới upstream → là hậu quả của lỗi upstream; quyết định có thử peer khác được thực hiện theo **lỗi mạng** trước khi gửi response cuối.

**Không đánh đồng “response code cuối là 502” với “directive đã nhận sự kiện `http_502` từ backend”.** Muốn biết chuyện gì xảy ra, kiểm tra cả upstream status, error log và danh sách attempts.

### 2.1. Những thời điểm khác nhau của error và timeout

`error` và `timeout` liên quan đến nhiều giai đoạn:

```mermaid
flowchart TD
    A["Nginx chọn backend"] --> B["Kết nối TCP/TLS tới upstream"]
    B --> C["Gửi request headers/body"]
    C --> D["Chờ và đọc response headers"]
    D --> E["Đọc response body, gửi tới client"]
    B --> F["error/timeout: có thể xét retry"]
    C --> F
    D --> F
    E --> G["Đã bắt đầu response tới client?<br/>Có thể không còn retry được"]
```

Một request có thể lỗi do:

- **Connection refused**, reset hoặc sự cố kết nối trước khi backend nhận request.
- **Connect timeout** do backend không bắt tay kịp.
- **Send timeout** khi Nginx không gửi request upstream theo tiến độ cần thiết.
- **Read timeout** trong lúc đợi response headers.
- **HTTP status** từ backend sau khi backend đã xử lý request.

Mức an toàn khác nhau: lỗi kết nối **trước khi gửi request** thường ít nguy cơ nhân đôi side effect hơn timeout **sau khi backend đã nhận và xử lý**. Tuy vậy, việc Nginx phát hiện lỗi ở giai đoạn nào chưa phải chứng cứ chắc chắn backend **không làm gì**.

## 3. Hai khái niệm thường bị nhầm: retry và đánh dấu backend lỗi

`proxy_next_upstream` vừa mô tả trường hợp cho phép chuyển request sang peer khác, vừa ảnh hưởng việc Nginx phân loại một **unsuccessful attempt** dùng trong thống kê lỗi thụ động của upstream.

Không phải mọi HTTP status được phép thử lại đều làm Nginx coi peer đã “thất bại” theo bộ đếm thụ động.

| Điều kiện | Có thể dùng để retry nếu cấu hình cho phép? | Được coi là unsuccessful attempt khi đánh giá lỗi peer? |
| --- | --- | --- |
| `error` | Có | Có, ngay cả khi không liệt kê rõ trong `proxy_next_upstream` |
| `timeout` | Có | Có, ngay cả khi không liệt kê rõ |
| `invalid_header` | Có | Có, ngay cả khi không liệt kê rõ |
| `http_500`/`http_502`/`http_503`/`http_504` | Có, nếu được liệt kê | Chỉ khi được liệt kê |
| `http_429` | Có, nếu được liệt kê | Chỉ khi được liệt kê |
| `http_403`/`http_404` | Có, nếu được liệt kê | **Không bao giờ** được tính là unsuccessful attempt cho cơ chế này |

**Hệ quả:** bạn có thể cấu hình thử backend khác khi nhận HTTP 404, nhưng không nên suy ra rằng 404 sẽ đưa backend vào trạng thái unhealthy như một lỗi kết nối. Đây là điểm quan trọng khi đọc các tham số `max_fails` và `fail_timeout`.

### 3.1. max_fails và fail_timeout của upstream server

Ví dụ:

```nginx
upstream app_pool {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
}
```

Với nhóm có nhiều peer, `max_fails=2` và `fail_timeout=10s` dùng để theo dõi số unsuccessful attempts trong một khoảng thời gian và có thể tạm coi server là không khả dụng theo cơ chế passive failure. Những attempt nào được tính phụ thuộc phân loại ở bảng trên.

Cần phân biệt:

- **Retry của request hiện tại:** thử một peer khác theo `proxy_next_upstream` và giới hạn attempts.
- **Passive failure tracking:** ghi nhận lỗi để tạm tránh một peer trong những request tiếp theo.
- **Active health check:** gửi probe chủ động tới backend nếu phiên bản/sản phẩm/hệ thống triển khai có hỗ trợ; không phải hệ quả tự động của một dòng `proxy_next_upstream`.

Với upstream chỉ có **một server**, việc chọn “server khác” không có ý nghĩa; các tham số passive fail có ngoại lệ theo tài liệu Nginx cho nhóm chỉ có một peer. Luôn kiểm tra đúng phiên bản/cấu hình của môi trường chạy.

### 3.2. Retry không luôn đồng nghĩa có một peer khỏe thay thế

Nếu tất cả backend đều lỗi, retry có thể chỉ tốn thêm thời gian. Nếu backend A trả 503 vì hệ thống database chung quá tải, chuyển sang B cũng có thể trả 503 và làm tổng tải nặng hơn. Không dùng retry như một phép chữa mọi lỗi logic hoặc sự cố hạ tầng chia sẻ.

## 4. Thiết lập chính sách retry cho GET và HEAD

Với endpoint đọc dữ liệu, có thể bắt đầu từ cấu hình **có giới hạn**:

```nginx
upstream read_api_pool {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

server {
    listen 8080;
    server_name api.example.test;

    location /catalog/ {
        proxy_pass http://read_api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 8s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 12s;
    }
}
```

Giải thích:

1. `error` và `timeout` cho phép xét thử peer khác khi lỗi trong các giai đoạn tương ứng.
2. `http_502`/`http_503`/`http_504` cho phép xét retry khi **upstream trả các HTTP status đó**.
3. `proxy_next_upstream_tries 2` đặt giới hạn **tối đa hai attempts tổng cộng**, tính cả lần ban đầu, nếu có đủ peer.
4. `proxy_next_upstream_timeout 12s` giới hạn khoảng thời gian được dùng cho việc thử các upstream theo cơ chế này; **không** thay cho các timeout của từng giai đoạn.
5. `proxy_read_timeout 8s` liên quan thời gian chờ giữa các lần đọc response upstream, không phải toàn bộ một attempt phải kết thúc trong đúng tám giây.
6. `max_fails`/`fail_timeout` tác động khả năng chọn peer theo thời gian, không thay thế `proxy_next_upstream_tries`.

Đây là **ví dụ chính sách** cho endpoint đọc; không nên sao chép nguyên 2s/5s/8s/12s vào production nếu chưa đo latency, SLO, timeout của app và các hop khác.

### 4.1. Vì sao không bật mọi mã HTTP 5xx?

Một response HTTP 500 có thể xuất phát từ lỗi lập trình hoặc dữ liệu đầu vào; gửi lại cùng request tới backend khác thường cũng lỗi. HTTP 503 có thể do dịch vụ bảo trì hoặc quá tải có chủ đích. HTTP 429 có thể là tín hiệu hạn chế lưu lượng toàn hệ thống, không phải dấu hiệu “chỉ node này bị lỗi”.

Chọn status được retry dựa trên **hợp đồng endpoint và tính chất lỗi**:

| Loại response | Ví dụ nguyên nhân | Cân nhắc |
| --- | --- | --- |
| 502/504 từ backend gateway | Backend phía trong gateway lỗi tạm thời | Retry giới hạn có thể giúp nếu các peer độc lập |
| 503 từ một node đang bảo trì | Node không nhận thêm request | Retry hợp lý khi còn node khác đủ công suất |
| 500 do lỗi logic chung | Cùng phiên bản app trên mọi node đều lỗi | Retry thường tăng tải mà không nâng tỷ lệ thành công |
| 429 do quota tài khoản | Client vượt quota trên toàn hệ thống | Retry sang node khác có thể phá chủ đích quota |
| 403 do quyền truy cập | Request không được phép | Thông thường phải trả 403, không tiếp tục dò node |
| 404 do tài nguyên không tồn tại | API trả hợp lệ | Thông thường phải trả 404, không retry |

**Khuyến nghị vận hành:** bắt đầu hẹp, đo thực tế, chỉ thêm một điều kiện khi có bằng chứng rằng lỗi ấy là tạm thời và có peer thay thế có xác suất thành công đáng kể.

## 5. proxy_next_upstream_tries và proxy_next_upstream_timeout

Hai directive quan trọng nhất để ngăn retry không giới hạn:

```nginx
proxy_next_upstream_tries 2;
proxy_next_upstream_timeout 5s;
```

### 5.1. tries là tổng số lần thử, không phải số lần retry bổ sung

Trong cách áp dụng thông thường:

| Giá trị | Giải thích thực hành |
| --- | --- |
| `proxy_next_upstream_tries 1;` | Chỉ một attempt, không có lần chuyển sang peer khác |
| `proxy_next_upstream_tries 2;` | Tối đa một lần thử ban đầu và một lần thử thêm |
| `proxy_next_upstream_tries 3;` | Tối đa ba attempts, nếu có peer khác và điều kiện cho phép |
| `proxy_next_upstream_tries 0;` | Không đặt giới hạn bằng directive này; vẫn chịu các giới hạn khác và số peer có thể dùng |

`0` là giá trị mặc định cho `proxy_next_upstream_tries` theo tài liệu, **không phải “không retry”**. Muốn tắt cơ chế chuyển sang peer khác, dùng `proxy_next_upstream off;` hoặc cấu hình giới hạn phù hợp.

Đừng nhầm `proxy_next_upstream_tries 2;` với `max_fails=2`:

- `tries` giới hạn tổng attempts **của một request client**.
- `max_fails` theo dõi unsuccessful attempts **của một upstream peer trong một khoảng thời gian**.

### 5.2. timeout là cửa sổ retry, không phải toàn bộ timeout HTTP

`proxy_next_upstream_timeout 5s;` đặt giới hạn thời gian cho việc chuyển request đến upstream tiếp theo. Giá trị `0` mặc định **tắt giới hạn thời gian retry riêng này**, không vô hiệu connect/read/send timeout.

Có thể hình dung:

```text
Client request
    |
    +-- Attempt 1: connect + send + read headers
    |        |
    |        +-- timeout/error được phép xét retry
    |
    +-- Attempt 2: chỉ khi còn thời gian trong retry window,
    |              còn tries, còn peer khả dụng và request retry được
    |
    +-- Response cuối hoặc lỗi
```

Không nên thiết kế dựa vào phép cộng thời gian quá đơn giản. Các mốc thực còn phụ thuộc timeout từng thao tác, peer selection, thời điểm gửi response và scheduler/transport. Để bảo vệ latency phía client, cần phối hợp **end-to-end deadline** của ứng dụng và các tầng proxy.

### 5.3. Connect/send/read timeout khác nhau

```nginx
proxy_connect_timeout 2s;
proxy_send_timeout 5s;
proxy_read_timeout 10s;
```

| Directive | Chặn việc chờ nào? | Không đồng nghĩa với |
| --- | --- | --- |
| `proxy_connect_timeout` | Chờ thiết lập kết nối tới upstream | Tổng thời gian backend thực hiện business logic |
| `proxy_send_timeout` | Chờ giữa các thao tác gửi request tới upstream | Deadline chung cho toàn request body |
| `proxy_read_timeout` | Chờ giữa các thao tác đọc dữ liệu response upstream | Toàn bộ response phải kết thúc trong khoảng này |
| `proxy_next_upstream_timeout` | Cửa sổ thời gian dành cho chuỗi thử upstream khác | Một timeout riêng của từng socket |
| `proxy_next_upstream_tries` | Số attempts upstream tối đa | Số request người dùng hoặc số backend hiện có |

Một backend phát SSE hoặc response streaming có thể gửi dữ liệu định kỳ lâu hơn `proxy_read_timeout` mà không vi phạm khoảng im lặng. Việc retry giữa luồng lại bị giới hạn bởi **response đã gửi cho client hay chưa**, sẽ phân tích ở mục sau.

## 6. Chỉ retry được khi chưa gửi dữ liệu response đến client

Một nguyên tắc kỹ thuật rất quan trọng của Nginx: **chuyển request sang server khác chỉ khả thi khi chưa gửi dữ liệu response cho client** theo cách không thể rút lại.

```mermaid
flowchart TD
    A["Request từ client"] --> B["Attempt 1 tới backend A"]
    B --> C{"Đã bắt đầu gửi response tới client?"}
    C -->|Chưa| D{"Lỗi nằm trong danh sách retry?<br/>Còn peer/tries/time?"}
    D -->|Có| E["Attempt tiếp theo tới backend B"]
    D -->|Không| F["Trả lỗi/response hiện có"]
    C -->|Rồi| G["Không thể thu hồi byte đã gửi"]
    G --> H["Hoàn tất/đóng stream theo lỗi thực tế"]
    E --> I["Gửi response cuối tới client"]
```

Ví dụ:

- Backend A chưa gửi header, kết nối reset → Nginx có thể thử B nếu điều kiện được phép.
- Backend A trả `HTTP 503` và Nginx **chưa chuyển response** cho client → có thể thử B nếu bật `http_503`.
- Backend A đã gửi `HTTP 200` và một phần SSE, rồi chết → Nginx **không thể âm thầm thay nửa response đang gửi bằng body từ backend B** để giả vờ đây vẫn là một luồng nhất quán.

Tương tự với download file lớn và response HTML được stream: byte đã gửi đến client là không thể “thu hồi”. Cần thiết kế **resume/reconnect** ở ứng dụng nếu muốn phục hồi khi luồng bị đứt.

### 6.1. Response buffering ảnh hưởng thời điểm dữ liệu rời Nginx

Khi `proxy_buffering on`, Nginx có thể đọc trước một phần response từ upstream. Điều này đôi khi tạo một khoảng cơ hội khác để xử lý lỗi trước khi chuyển response. Tuy nhiên, buffering **không biến mọi lỗi sau khi backend đã bắt đầu trả response thành request retry an toàn**, và không có lời hứa rằng Nginx sẽ đợi toàn bộ body trước khi gửi client.

Khi `proxy_buffering off` (SSE, một số API streaming), Nginx thường chuyển dữ liệu sớm hơn; sau khi client nhận byte đầu, retry minh bạch gần như không còn phù hợp. Cần xử lý lỗi trong stream và reconnect theo giao thức ứng dụng.

### 6.2. WebSocket và gRPC streaming cũng cần xử lý riêng

- **WebSocket:** sau khi HTTP Upgrade thành công, kết nối trở thành tunnel. Không thể đổi backend giữa một tunnel đã thiết lập chỉ nhờ `proxy_next_upstream`.
- **gRPC:** sử dụng `grpc_pass` và các directive `grpc_next_upstream`/giới hạn tương ứng theo module gRPC khi được hỗ trợ; không coi `proxy_next_upstream` là công tắc chung cho mọi protocol.
- **SSE:** request HTTP có thể được thử lại trước khi stream bắt đầu trong một số trường hợp, nhưng khi event đã tới client, ứng dụng cần cơ chế replay, event ID hoặc reconnect nếu muốn phục hồi.

Không áp dụng máy móc chính sách retry của GET JSON ngắn cho **luồng dữ liệu dài**.

## 7. Idempotency: nguy cơ nhân đôi thao tác khi retry

Một request **idempotent** là request mà thực hiện nhiều lần có cùng hiệu ứng trạng thái mong muốn như thực hiện một lần, theo ngữ nghĩa phương thức hoặc hợp đồng ứng dụng. Điều này khác với “chỉ có một response thành công”.

Nhóm phương thức thường được phân biệt:

| Method | Idempotent theo ngữ nghĩa HTTP? | Điều cần kiểm tra |
| --- | --- | --- |
| `GET` | Có | Đừng thiết kế GET gây side effect nguy hiểm; request có thể kích hoạt đếm/log phụ |
| `HEAD` | Có | Không có response body; vẫn có thể lỗi tạm thời |
| `PUT` | Có theo ngữ nghĩa chuẩn | Ứng dụng phải triển khai đúng, không nên giả định mọi PUT thực tế đều vô side effect |
| `DELETE` | Có theo ngữ nghĩa chuẩn | Kết quả/status lần thứ hai có thể khác, nhưng hiệu ứng trạng thái mong muốn vẫn idempotent |
| `POST` | Không mặc định | Thường tạo đơn hàng/thanh toán; retry có thể nhân đôi |
| `PATCH` | Không mặc định | Một số patch có thể được thiết kế idempotent, nhưng không phải mọi patch |
| `LOCK` | Không mặc định trong nhóm method mà Nginx kiểm soát retry | Cần xác minh ngữ nghĩa ứng dụng |

**Nginx không thể tự hiểu một POST `/payments` có idempotency key hay không.** Vì vậy mặc định Nginx tránh chuyển tiếp một số phương thức không idempotent sang upstream khác **sau khi request đã được gửi tới một upstream**.

### 7.1. Điều kiện non_idempotent thay đổi rào chắn

```nginx
# ĐÂY LÀ MINH HỌA CÓ RỦI RO, không dùng bừa trên route ghi dữ liệu:
proxy_next_upstream error timeout http_502 http_503 non_idempotent;
```

Thêm `non_idempotent` cho phép xét thử request với method không idempotent **ngay cả khi request đã được gửi tới upstream**, nếu các điều kiện khác cũng cho phép.

Ví dụ nguy cơ:

```text
Client POST /payments (order=123)
    |
    v
Backend A nhận POST, ghi thanh toán vào database
    |
    +-- Lỗi kết nối trước khi response tới Nginx
    |
    v
Nginx retry sang Backend B (khi cho phép non_idempotent)
    |
    v
Backend B ghi thanh toán lần nữa
```

**Không phải lỗi mạng nào cũng có nghĩa backend chưa xử lý request.** Timeout đọc response có thể xảy ra sau khi backend đã commit giao dịch. Nếu chỉ nhìn status 502/504 để tự động retry POST, có nguy cơ nhân đôi side effect.

### 7.2. Retry an toàn cho POST cần hợp đồng phía ứng dụng

Nếu bắt buộc thử lại một thao tác tạo dữ liệu, nên thiết kế:

1. **Idempotency key** do client sinh hoặc hệ thống cấp, ổn định cho cùng một thao tác logic.
2. **Kho dedup dùng chung** giữa mọi backend, không phải biến cục bộ của một worker.
3. **Ràng buộc giao dịch** để chỉ một request được thực thi side effect, những lần lặp trả kết quả đã ghi.
4. **TTL, phạm vi người dùng và request fingerprint** cho idempotency key nhằm tránh key trùng tình cờ hoặc bị tái sử dụng sai mục đích.
5. **Retry budget/deadline** và khả năng xử lý response “không biết giao dịch đã hoàn tất hay chưa”.
6. **Test lỗi sau commit nhưng trước response** — kịch bản nguy hiểm nhất.

Ngay cả khi có idempotency key, **Nginx không tự tạo và không tự thực thi hợp đồng dedup**. Backend, database và hệ thống thanh toán/queue phải bảo đảm tính đúng đắn.

### 7.3. PUT/DELETE không có nghĩa mọi retry đều vô hại

Theo HTTP Semantics, PUT và DELETE là idempotent về **hiệu ứng trạng thái mong muốn**. Nhưng handler tự viết có thể gửi email, gọi dịch vụ bên ngoài, tăng counter hoặc tạo event không được dedup. Retry vẫn có thể tạo thêm side effect ngoài hợp đồng.

Vì vậy phải kiểm tra **thiết kế endpoint**, không chỉ tên method, trước khi mở rộng retry trên các request ghi dữ liệu.

## 8. Request body buffering quyết định khả năng phát lại

Ngoài method, một giới hạn khác là **Nginx còn có thể phát lại request body hay không**.

Với cấu hình mặc định `proxy_request_buffering on`, Nginx thường đọc và buffer request body trước khi gửi upstream. Điều này giúp Nginx có cơ hội gửi lại body sang peer khác, **nếu việc retry được phép bởi các điều kiện khác**.

```nginx
location /imports/ {
    proxy_pass http://app_pool;

    proxy_request_buffering on;
    proxy_next_upstream error timeout http_502;
    proxy_next_upstream_tries 2;
}
```

Ngược lại, với upload streaming:

```nginx
location /upload-stream/ {
    proxy_pass http://app_pool;
    proxy_http_version 1.1;

    # Chuyển request body trong khi client đang tải lên.
    proxy_request_buffering off;

    # Có thể KHÔNG chuyển được sang peer khác
    # sau khi đã bắt đầu gửi request body.
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
```

Khi `proxy_request_buffering off` và Nginx **đã bắt đầu gửi request body tới upstream**, Nginx có thể **không thể chuyển request đó sang server tiếp theo** dù cấu hình `proxy_next_upstream` cho phép loại lỗi tương ứng. Đây là giới hạn thực tế của streaming request body: dữ liệu có thể chưa được giữ đầy đủ để phát lại.

Một số tổ hợp transfer encoding/phiên bản upstream HTTP còn khiến request buffering diễn ra dù đã đặt `off`. Vì vậy nên kiểm thử với client và version Nginx thật.

**Đừng nghĩ `non_idempotent` giải quyết được mọi trường hợp không thể replay body.** `non_idempotent` mở rào chắn theo method khi request đã gửi, **không tạo lại những byte body đã mất** hay đảm bảo giao dịch không lặp.

### 8.1. Bảng kết hợp method và buffering

| Tình huống | Có thể xét retry? | Điều còn phải thỏa |
| --- | --- | --- |
| GET, lỗi connect trước khi gửi request | Thường có | `error`, còn peer, tries, thời gian |
| GET, upstream trả HTTP 503, response chưa gửi client | Có nếu bật `http_503` | Còn peer, budget, không bị giới hạn khác |
| POST, lỗi trước khi Nginx gửi request tới upstream | Có thể | Loại lỗi cho phép và có peer khác |
| POST, upstream đã nhận request, không bật `non_idempotent` | Thông thường bị chặn | Không retry chỉ vì status hoặc timeout |
| POST, đã gửi request, bật `non_idempotent` | Có thể được xét | Rất rủi ro nếu side effect chưa được dedup |
| Upload với `proxy_request_buffering off`, đã truyền một phần body | Thường không thể phát lại sang peer khác | Giới hạn replay body độc lập với HTTP method |
| SSE GET, client đã nhận event | Không thể âm thầm thay backend để tiếp tục cùng response | Cần client reconnect/resume |
| Nginx đã gửi response headers/body | Không thể thay response đã gửi | Phải xử lý stream failure |

## 9. Cấu hình mẫu: giới hạn retry cho endpoint đọc, bảo vệ endpoint ghi

Trong một API, không phải mọi `location` cần cùng chính sách.

```nginx
upstream api_pool {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

server {
    listen 8080;
    server_name api.example.test;

    # Ví dụ API đọc không có side effect quan trọng.
    location /public/catalog/ {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 8s;
    }

    # Route tạo thanh toán: không chuyển request sang peer khác.
    location /payments/ {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_next_upstream off;
    }
}
```

Tại `/payments/`, `off` **không** làm hệ thống thanh toán tự có độ tin cậy cao; nó chỉ tránh một kiểu retry tự động của Nginx. Ứng dụng vẫn cần idempotency, cơ chế xử lý bất định sau timeout, transactional outbox khi phù hợp và retry có kiểm soát ở nơi hiểu logic nghiệp vụ.

Tại `/public/catalog/`, cấu hình áp dụng cho **mọi method đi vào location**, không chỉ GET. Với quy tắc mặc định của Nginx về non-idempotent, nhiều request ghi sẽ không retry **sau khi đã được gửi**, nhưng có thể có retry nếu lỗi xảy ra trước khi gửi. Nếu một endpoint hỗ trợ cả GET và POST với tác dụng phụ khác nhau, cần phân chia route/ứng dụng, hoặc áp chính sách đúng theo contract; đừng cho rằng tên location tự hạn chế HTTP method.

### 9.1. Header chuyển tiếp và host không giải quyết retry

`proxy_set_header Host $host;` và `X-Request-ID` hữu ích cho backend/trace, nhưng không ảnh hưởng trực tiếp lựa chọn điều kiện `proxy_next_upstream`. Nếu reverse proxy đứng sau một proxy khác, phải chuẩn hóa Host/IP/`X-Forwarded-*` theo trust boundary riêng; không dựa vào header do client tự gửi để quyết định retry.

Các directive `proxy_set_header` có **kế thừa theo nhóm**. Khi location định nghĩa bất kỳ `proxy_set_header` nào, nó không tự kế thừa toàn bộ bộ header từ context cha. Kiểm tra đầy đủ các header upstream cần thiết trong handler cuối.

## 10. http_403, http_404 và http_429: vì sao cần đặc biệt cẩn trọng?

### 10.1. Không phải lỗi hợp lệ nào cũng là lỗi backend

`403 Forbidden` thường biểu thị quyền truy cập không được phép. `404 Not Found` thường cho biết tài nguyên không tồn tại. Retry sang peer khác có thể:

- Tăng tải vô ích.
- Che lỗi dữ liệu giữa các replica, khiến lúc trả 404 lúc trả 200.
- Làm khác nhau về quyền nếu các node có policy không nhất quán.
- Che vấn đề triển khai/synchronization thay vì giải quyết.

Nếu cấu hình:

```nginx
proxy_next_upstream http_403 http_404;
```

Nginx có thể xét chuyển sang upstream khác khi gặp status tương ứng (với các điều kiện còn lại), nhưng **hai status này không được tính là unsuccessful attempts để đánh dấu peer không khả dụng**. Vì vậy “retry theo 404” và “backend bị coi là hỏng theo 404” là hai mệnh đề khác nhau.

### 10.2. 429 thường là tín hiệu rate limit, không phải server failure

`429 Too Many Requests` có thể kèm `Retry-After` từ ứng dụng. Khi client đã vượt quota toàn hệ thống, chuyển sang backend B thay vì A **không làm request hợp lệ hơn**. Nếu mọi backend cùng báo 429, Nginx retry có thể khuếch đại số request downstream và làm hệ thống quá tải.

Chỉ cân nhắc `http_429` khi rate limiting thật sự theo từng node và chính sách cho phép một node khác xử lý mà **không vượt qua quota bảo mật/nghiệp vụ**. Thông thường hãy để client nhận 429, tôn trọng thông tin retry và áp dụng backoff ở cấp có thể hiểu quota.

### 10.3. Retry không thay thế circuit breaker hoặc capacity planning

Với backend đang quá tải, việc lập tức thử lại có thể làm tổng số attempts gần gấp đôi request hợp lệ nếu bật hai lần thử. Điều đó có thể khiến:

- Hàng đợi upstream tăng.
- CPU và kết nối đang lỗi bị chiếm thêm.
- Tail latency p95/p99 tăng mạnh.
- Database/queue chung chịu tải lớn hơn.
- Một sự cố nhỏ lan sang các node vốn đang khỏe.

Giới hạn attempts, timeout và concurrency; theo dõi retry rate và availability. Tăng khả dụng bằng retry phải được đánh giá cùng **retry storm protection**, load shedding và degradation policy.

## 11. Lab Nginx: một backend trả 502, một backend trả 200

Lab này cho phép quan sát **upstream status được cấu hình retry hay không**. Không cần chạy app bên ngoài, vì hai backend được giả lập bằng chính Nginx ở các cổng loopback.

**Giả định lab:**

- `127.0.0.1:19001` là backend A, trả HTTP 502 cho một route test.
- `127.0.0.1:19002` là backend B, trả HTTP 200.
- `127.0.0.1:18080` là reverse proxy trước hai backend.
- Cấu hình nằm trong context `http` của **một instance lab riêng**; các port phải còn trống.
- Test qua loopback, không phơi endpoint chẩn đoán ra Internet.

### 11.1. Hai backend giả lập

```nginx
server {
    listen 127.0.0.1:19001;
    server_name backend-a;
    default_type text/plain;

    location / {
        add_header X-Backend "A-failing" always;
        return 502 "backend A: simulated failure\n";
    }
}

server {
    listen 127.0.0.1:19002;
    server_name backend-b;
    default_type text/plain;

    location / {
        add_header X-Backend "B-healthy" always;
        return 200 "backend B: success\n";
    }
}
```

Backend A **trả HTTP 502 hợp lệ**; đây không phải thử nghiệm connect timeout hoặc connection refused. Vì vậy muốn Nginx chuyển sang backend khác **dựa trên status 502 từ upstream**, cần cấu hình `http_502` trong `proxy_next_upstream`.

### 11.2. Upstream và hai location đối chứng

```nginx
upstream retry_demo_pool {
    # Trong lab, max_fails=0 tránh việc backend A
    # bị tạm loại khỏi nhóm bởi passive failure sau vài request,
    # để phép thử retry dễ quan sát hơn.
    server 127.0.0.1:19001 max_fails=0;
    server 127.0.0.1:19002 max_fails=0;
}

log_format retry_demo_log
    'uri="$request_uri" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_response_time="$upstream_response_time"';

server {
    listen 127.0.0.1:18080;
    server_name retry-lab.example;

    access_log /var/log/nginx/retry-demo.log retry_demo_log;

    # Đối chứng: không retry theo HTTP status.
    location /no-retry/ {
        proxy_pass http://retry_demo_pool;

        proxy_next_upstream off;
    }

    # Có thể chuyển sang peer khác nếu backend trả HTTP 502.
    location /with-retry/ {
        proxy_pass http://retry_demo_pool;

        proxy_next_upstream error timeout http_502;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
```

**Vì sao không hứa kết quả node A hay B cho từng request?** Nginx chọn peer ban đầu theo phương pháp cân bằng tải của upstream (ở đây là round robin). Một request có thể được gửi trực tiếp tới B, không cần retry. Nếu nó bắt đầu ở A rồi chuyển thành công sang B, log sẽ thể hiện **hai upstream attempts**. `max_fails=0` trong lab nhằm tránh A bị loại tạm thời khi cần lặp lại phép thử; **không** có nghĩa nên tắt passive failure trong production.

### 11.3. Chạy và kiểm thử bằng curl

Sau khi đặt file cấu hình lab vào đúng context và khởi động Nginx:

```bash
sudo nginx -t
sudo nginx -s reload
```

Gửi nhiều request tới hai tuyến:

```bash
# Không retry: một số lần có thể thấy HTTP 502 từ backend A.
curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/no-retry/test

curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/no-retry/test

# Bật http_502 và tối đa hai attempts.
curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/with-retry/test

curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/with-retry/test
```

Với upstream pool có một node luôn 502 và một node luôn 200, request đi vào `/with-retry/` có thể được chuyển sang B khi A là lựa chọn đầu tiên; nếu B được chọn ban đầu, trả 200 luôn. Trong điều kiện không có giới hạn khác và cả hai backend khỏe về mặt kết nối, **kết quả thường là 200 từ B**.

Trong tuyến `/no-retry/`, request bắt đầu ở A trả 502 và không sang B. Nếu request bắt đầu ở B, nó trả 200. Đây là minh họa trực tiếp cho khác biệt giữa `off` và `http_502`.

### 11.4. Quan sát hai attempts bằng access log

Ví dụ log minh họa (không phải dữ liệu chạy thật):

```text
uri="/no-retry/test" status=502 upstream_addr="127.0.0.1:19001" upstream_status="502" upstream_response_time="0.001"
uri="/no-retry/test" status=200 upstream_addr="127.0.0.1:19002" upstream_status="200" upstream_response_time="0.001"
uri="/with-retry/test" status=200 upstream_addr="127.0.0.1:19001, 127.0.0.1:19002" upstream_status="502, 200" upstream_response_time="0.001, 0.001"
uri="/with-retry/test" status=200 upstream_addr="127.0.0.1:19002" upstream_status="200" upstream_response_time="0.001"
```

Cần đọc **`$upstream_addr` và `$upstream_status` cùng nhau**, không chỉ `$status` cuối. Dòng thứ ba cho biết request ban đầu gặp 502 ở A, sau đó 200 ở B. Nếu chỉ nhìn access log status cuối = 200, ta có thể bỏ sót việc một backend đang liên tục trả lỗi.

Một số trường hợp có nhiều upstream group, internal redirect hoặc retry phức tạp có cách phân tách log khác; cần đối chiếu các biến và request cụ thể.

### 11.5. Thử thay đổi chính sách

Thực hành từng bước trên môi trường lab:

1. Bỏ `http_502`, chỉ giữ `error timeout` trong tuyến có retry. Đối chiếu khi A trả **HTTP 502 hợp lệ**.
2. Khôi phục `http_502`, đổi `proxy_next_upstream_tries 1;`. Quan sát request bắt đầu ở A không có attempt thứ hai.
3. Đổi thành `proxy_next_upstream_tries 2;`, quan sát log có tối đa hai attempts khi retry được phép.
4. Thêm một route backend trả `404` và thử `proxy_next_upstream http_404;`; phân biệt retry với unsuccessful attempt.
5. Cho backend A **không lắng nghe** ở một port thử nghiệm khác để tạo connection refused, rồi so với tình huống HTTP 502 đã được backend gửi.
6. Tăng độ trễ response headers của một backend và giảm `proxy_read_timeout` để quan sát `timeout`, sau đó kiểm tra tổng latency và budget.

Đừng chạy thử lỗi giả lập trong production, và đừng cấu hình retry POST có side effect chỉ để “xem Nginx chuyển được bao nhiêu lần”.

## 12. Log thực tế: muốn biết đã retry bao nhiêu lần, đọc gì?

Với upstream production, có thể định nghĩa log:

```nginx
log_format upstream_retries
    'request_id="$request_id" method=$request_method '
    'uri="$request_uri" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/upstream-retries.log upstream_retries;
```

| Biến | Dùng để quan sát | Lưu ý |
| --- | --- | --- |
| `$upstream_addr` | Peer nào đã được thử, theo thứ tự log thể hiện | Có thể có nhiều giá trị khi retry |
| `$upstream_status` | Status từng attempt/upstream | Phân biệt lỗi A với kết quả cuối B |
| `$upstream_connect_time` | Thời gian thiết lập kết nối đến từng upstream | Không phải total time của request |
| `$upstream_header_time` | Thời gian nhận response headers từ upstream | Hữu ích tìm timeout/slow first byte |
| `$upstream_response_time` | Thời gian response upstream của từng attempt | Có thể nhiều giá trị tương ứng |
| `$request_time` | Thời gian request được Nginx xử lý | Retry có thể làm tăng latency client |
| `$status` | HTTP status cuối | 200 có thể ẩn các attempts 5xx trước đó |
| `$request_id` | ID dùng đối chiếu các log | Cần truyền đến backend để trace end-to-end khi phù hợp |

Không có một biến chuẩn Nginx tên `$retry_count` luôn tự tăng để bạn mặc định sử dụng. Muốn đếm attempts, cần phân tích chuỗi `$upstream_addr`/`$upstream_status` hoặc dùng tracing/metrics đã được triển khai đúng. Trường nhiều giá trị có thể bao gồm dấu phẩy, dấu hai chấm hoặc cách biểu diễn khác theo tình huống internal redirect; không nên chỉ tách chuỗi một cách mù quáng trong hệ thống phân tích log.

### 12.1. Các metric cần theo dõi

Ít nhất nên quan sát:

- **Retry attempt rate:** số attempts upstream trên mỗi request client.
- **Retry success rate:** tỷ lệ request được cứu thành công nhờ peer tiếp theo.
- **Upstream failure rate theo node:** một node 502 liên tục có thể bị che bởi final status 200.
- **Tail latency:** p95/p99 tăng khi có nhiều attempts.
- **In-flight requests/connections:** retry storm có thể làm tăng tải và chiếm kết nối.
- **HTTP method:** phải phát hiện nếu POST/PUT/PATCH bị retry trái chính sách.
- **Lỗi client:** client disconnect, request deadline hết, timeout phía load balancer trước Nginx.
- **Thao tác trùng lặp:** metric/idempotency key tại ứng dụng cho các endpoint ghi dữ liệu.

Một dashboard chỉ vẽ `$status` 200/500 sau Nginx có thể đánh giá quá lạc quan về sức khỏe các backend.

## 13. Các lỗi thường gặp khi cấu hình proxy_next_upstream

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| Backend trả HTTP 502 nhưng Nginx không thử node khác | Chỉ có `error timeout`, chưa bật `http_502` | Kiểm tra `$upstream_status` và `proxy_next_upstream` |
| Nginx tự trả 502 khi kết nối bị từ chối | Không có peer khác hoặc retry bị giới hạn; không nhất thiết thiếu `http_502` | Xem error log, `$upstream_addr` và danh sách peers |
| Đã cấu hình retry nhưng chỉ có một backend | Không tồn tại upstream peer khác | Bổ sung backend thật hoặc chấp nhận fail nhanh |
| `proxy_next_upstream_tries 2` nhưng chỉ có một attempt | Loại lỗi không cho phép, không còn peer, đã gửi response/body hoặc hết budget | Đối chiếu event, times và request method |
| POST không retry sau khi backend nhận request | Rào chắn mặc định với non-idempotent method | Không bật `non_idempotent` nếu chưa có dedup an toàn |
| Đã bật `non_idempotent` mà upload streaming không retry được | Body đã gửi một phần, không có bản sao phát lại | Kiểm tra `proxy_request_buffering` và kiến trúc upload |
| User bị tạo hai đơn hàng khi có retry | Side effect commit trước khi timeout, request bị phát lại | Dùng idempotency key và transactional dedup |
| HTTP 404 khiến request tốn thời gian hoặc trả kết quả không nhất quán | Bật `http_404` dù 404 là response nghiệp vụ bình thường | Trả 404 trực tiếp, sửa replica consistency nếu cần |
| HTTP 429 gây tăng tải thay vì giảm tải | Retry xuyên node vượt rate limit hoặc khuếch đại quá tải | Bỏ `http_429` trừ khi chính sách có lý do rõ |
| Retry thành công nhưng một node vẫn nhận traffic và lỗi liên tục | `max_fails`/`fail_timeout` không phù hợp, bị tắt hoặc lỗi không được tính | Kiểm tra passive failure và trạng thái peer |
| Node có vẻ bị đánh dấu down sau chuỗi timeout | Timeout/error được tính unsuccessful attempts | Xem max_fails, fail_timeout và time window |
| Đã gửi một phần SSE rồi backend chết, không có retry | Response đã gửi tới client | Thiết kế reconnect/replay, không trông đợi transparent retry |
| GET từ backend nhanh vẫn có latency cao | Attempt đầu timeout dài rồi mới chuyển peer | Giảm timeout dựa trên latency budget, không tùy tiện tăng tries |
| HTTP 500 lặp trên mọi backend | Lỗi logic hoặc database chung | Chữa nguyên nhân, tránh retry storm |
| Thêm `proxy_next_upstream` ở `server` mà location có rule riêng | Cấu hình scope/override không như dự đoán | `nginx -T` để xem directive có hiệu lực ở handler |
| Proxy request đã gửi về client nhưng upstream lỗi | Không thể rút lại response đã gửi | Log lỗi giữa luồng, client phục hồi ở tầng ứng dụng |

## 14. Thiết kế retry budget cho một dịch vụ thật

Thay vì “có hai backend thì thử hai lần”, thiết kế retry theo mục tiêu độ trễ và khả dụng.

Giả sử API đọc có mục tiêu phần lớn request kết thúc dưới 500 ms. Nếu `proxy_read_timeout` đặt 10 giây, attempt đầu chờ tới 10 giây rồi mới thử B, thì retry có thể **cứu kết quả nhưng phá vỡ SLO latency**. Một request thành công sau 10 giây không đáp ứng trải nghiệm người dùng mong muốn.

Cách lập kế hoạch:

1. Đo latency bình thường của backend và tail latency p95/p99.
2. Xác định loại lỗi có khả năng tự hết ở peer khác: connection error, timeout kết nối, một số 502/503/504.
3. Chọn **tối đa 2 attempts** khi mỗi attempt có xác suất thành công cao và tải tăng còn chấp nhận được; không coi con số này là chuẩn chung.
4. Giới hạn connect/read/send timeout của từng attempt theo SLO và hành vi thực tế.
5. Thiết lập `proxy_next_upstream_timeout` nếu cần giới hạn chuỗi retries.
6. Phối hợp deadline ở browser/API client, edge CDN và Nginx/backend; không để upstream vẫn làm việc lâu sau khi client đã bỏ request nếu có thể tránh.
7. Đánh giá retry storm khi nhiều client hoặc nhiều lớp proxy cùng retry.

### 14.1. Retry nhân bội giữa nhiều lớp

Nếu client SDK retry hai lần, CDN retry hai lần và Nginx cũng thử hai upstream, một thao tác logic có thể tạo nhiều attempts downstream hơn dự đoán.

```text
Client retry layer:       tối đa 2 requests
Edge retry layer:         tối đa 2 attempts / request
Nginx upstream attempts:  tối đa 2 attempts / edge attempt

Trần lý thuyết trong mô hình đơn giản:
2 × 2 × 2 = 8 backend attempts cho một thao tác logic
```

Không phải mọi request đều đạt trần này, nhưng đó là lý do cần **phân phối retry budget giữa các tầng** thay vì mỗi tầng tự thêm nhiều lần thử.

### 14.2. Circuit breaker, load shedding và backoff nằm ở đâu?

`proxy_next_upstream` cho phép chuyển peer, nhưng tự nó không đảm bảo:

- Exponential backoff cho một thao tác.
- Phân biệt lỗi phụ thuộc hạ tầng chung với lỗi riêng từng backend.
- Giới hạn số retry trên mỗi người dùng/tài khoản.
- Dedup transaction.
- Active health check mọi backend trong mọi phiên bản Nginx.
- Phục hồi stream giữa chừng.

Khi hệ thống cần chính sách phức tạp, có thể kết hợp upstream fail tracking, giới hạn kết nối/rate, circuit breaker ở gateway hoặc ứng dụng, và chiến lược client retry. Tất cả phải thống nhất một **ngân sách retry** để không khuếch đại sự cố.

## 15. Kiểm tra cấu hình và hành vi trước khi đưa vào production

Quy trình kiểm thử tối thiểu:

1. **Xác định route thực:** `server_name`/`location` nào xử lý request, `proxy_pass` đến upstream group nào.
2. **Đọc giá trị hiệu lực:** `proxy_next_upstream`, `_tries`, `_timeout`, connect/send/read timeout, `proxy_request_buffering`.
3. **Kiểm tra peers:** số backend, trọng số, `down`, `max_fails`, `fail_timeout` và tình trạng kết nối.
4. **Liệt kê trạng thái mô phỏng:** TCP refused/reset, timeout trước headers, HTTP 500/502/503/504/429/403/404, lỗi giữa response.
5. **Kiểm tra method:** GET/HEAD, POST có side effect, PUT/PATCH/DELETE theo hợp đồng.
6. **Kiểm tra request body:** body nhỏ buffered và upload streaming; không giả định retry hoàn toàn giống nhau.
7. **Đo kết quả cuối và các attempts:** `$status`, `$upstream_addr`, `$upstream_status`, thời gian từng attempt, request ID.
8. **Thử backend down, phục hồi và bảo trì:** request có chuyển đúng peer và health state có hồi phục không.
9. **Quan sát SLO:** latency, retry rate, CPU/connections của các node, ảnh hưởng đến traffic bình thường.
10. **Duyệt rủi ro nghiệp vụ:** mọi route có giao dịch phải có policy rõ; không mở `non_idempotent` hàng loạt.

Lệnh kiểm tra Nginx:

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T

# Chỉ reload đúng instance sau khi kiểm tra hợp lệ:
sudo nginx -s reload
```

`nginx -t` kiểm tra cú pháp và điều kiện nạp cấu hình; `nginx -T` cho thấy các file được include và directive đang được khai báo ở đâu. Cả hai **không chứng minh** route sẽ retry an toàn với lỗi thật: phải thử failure injection trong môi trường kiểm thử do mình quản lý.

## 16. Câu hỏi vận dụng có đáp án

**Câu 1.** Nginx có `proxy_next_upstream error timeout;`. Backend A trả HTTP 502 hợp lệ. Có tự retry sang B chỉ vì status 502 không?

**Đáp án:** Không. `error`/`timeout` không tự bao gồm **HTTP 502 do upstream trả**. Cần `http_502` nếu muốn retry theo status này.

**Câu 2.** Một upstream TCP connection bị từ chối, Nginx trả 502 cuối. Phải luôn thêm `http_502` để thử peer khác không?

**Đáp án:** Không. Connection refused thuộc nhóm lỗi kết nối (`error`), khác với một backend chủ động gửi HTTP 502. Kiểm tra peer khác và giới hạn tries/time.

**Câu 3.** `proxy_next_upstream_tries 2;` có nghĩa Nginx sẽ thử thêm hai backend sau lần đầu không?

**Đáp án:** Không. Nó giới hạn **hai attempts tổng cộng** trong trường hợp thường gặp, tức tối đa một lần thử thêm sau lần đầu.

**Câu 4.** Nếu `proxy_next_upstream_tries 0;`, có phải đã tắt retry không?

**Đáp án:** Không. `0` tắt giới hạn attempts của riêng directive này; điều kiện/peers và các giới hạn khác vẫn áp dụng. Dùng `proxy_next_upstream off;` để tắt chuyển sang peer khác.

**Câu 5.** HTTP 404 được cấu hình trong `proxy_next_upstream`. Nginx có đánh dấu backend đó unhealthy theo `max_fails` chỉ vì các 404 không?

**Đáp án:** Không. HTTP 403/404 không được tính là unsuccessful attempt cho cơ chế này, kể cả khi cấu hình cho phép retry theo status đó.

**Câu 6.** Nginx đã gửi HTTP 200 và ba SSE events tới client, sau đó backend A bị lỗi. Có thể dùng `proxy_next_upstream` để tiếp tục seamless từ B không?

**Đáp án:** Không. Không thể thu hồi response đã gửi. Cần cơ chế reconnect/replay hoặc xử lý lỗi in-band của ứng dụng.

**Câu 7.** POST `/payments` đã được backend A commit nhưng Nginx không nhận response. Nếu bật `non_idempotent`, điều nguy hiểm nào có thể xảy ra?

**Đáp án:** Nginx có thể gửi lại request tới B và tạo giao dịch lần nữa. Phải có idempotency key và dedup bền vững nếu được phép retry.

**Câu 8.** `proxy_request_buffering off;` được dùng cho upload lớn và Nginx đã gửi một phần body tới A. `proxy_next_upstream` có luôn phát lại body ở B được không?

**Đáp án:** Không. Khi request body đã bắt đầu truyền trong chế độ không buffering, Nginx có thể không chuyển được request tới peer khác, bất kể điều kiện retry khác.

**Câu 9.** Một API nhận 429 do quota toàn tài khoản. Có nên bật `http_429` để đổi backend đến khi gặp node trả 200 không?

**Đáp án:** Thông thường không. Retry qua node khác có thể làm vô hiệu quota và gây retry storm. Chỉ cân nhắc khi kiến trúc, phạm vi quota và tải đã được thiết kế rõ.

**Câu 10.** Một request cuối trả 200, nhưng log có `upstream_status="502, 200"`. Có thể kết luận backend A luôn khỏe không?

**Đáp án:** Không. Request đã gặp một unsuccessful attempt HTTP 502 trước khi được một peer khác cứu. Cần phân tích upstream per-node và retry rate, không chỉ status cuối.

**Câu 11.** Thêm `proxy_next_upstream_timeout 5s;` có biến `proxy_read_timeout 10s;` thành 5 giây không?

**Đáp án:** Không. Hai directive giới hạn các khía cạnh khác nhau: cửa sổ retry và khoảng đọc upstream. Cần đánh giá cả hai trong deadline end-to-end.

**Câu 12.** Vì sao retry HTTP 500 do lỗi database chung có thể làm hệ thống xấu đi?

**Đáp án:** Mọi backend có thể cùng phụ thuộc database lỗi. Retry tăng attempts, kết nối và tải, có thể kéo dài latency mà không cải thiện tỷ lệ thành công.

## 17. Ghi nhớ khi vận hành Nginx có nhiều upstream

Khi request lỗi, hãy đi theo câu hỏi:

1. **Lỗi thực chất là gì?** Kết nối, timeout, invalid header hay upstream HTTP status?
2. **`proxy_next_upstream` có cho phép loại lỗi ấy không?**
3. **Request có thể retry không?** Response chưa gửi client, request body phát lại được, method không vướng rào chắn non-idempotent?
4. **Còn budget và peer khác không?** Tries, retry timeout, trạng thái backend.
5. **Retry có đúng nghiệp vụ không?** GET đọc dữ liệu khác POST thanh toán; 429/403/404 thường có ý nghĩa riêng.
6. **Có quan sát được attempts không?** Dùng `$upstream_addr`/`$upstream_status` và thời gian, không chỉ `$status` cuối.

**Kết luận:** `proxy_next_upstream` giúp Nginx tăng khả dụng khi một peer lỗi tạm thời, nhưng chỉ an toàn khi cấu hình đúng **điều kiện, số lần thử, thời gian, phương thức HTTP và khả năng phát lại request**. Retry phải được xem như một phần của kiến trúc session, giao dịch, traffic management và error handling; không phải công tắc “càng thử nhiều càng tốt”.

## Tài liệu tham khảo

- [Nginx — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [Nginx — ngx_http_proxy_module: proxy_next_upstream_tries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_tries)
- [Nginx — ngx_http_proxy_module: proxy_next_upstream_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_timeout)
- [Nginx — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering)
- [Nginx — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Nginx — ngx_http_upstream_module: server / max_fails / fail_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
- [RFC 9110 — HTTP Semantics (idempotent methods)](https://www.rfc-editor.org/rfc/rfc9110)
