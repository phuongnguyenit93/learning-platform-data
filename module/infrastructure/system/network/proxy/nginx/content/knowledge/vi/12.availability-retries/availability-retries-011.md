# Thiết kế trang lỗi và phương án dự phòng không che giấu lỗi gốc

Nginx đứng trước nhiều backend có thể giúp hệ thống tiếp tục phục vụ khi một upstream chậm hoặc gặp sự cố. Một website có thể hiển thị trang lỗi dễ hiểu thay vì thông báo thô; API có thể trả JSON nhất quán; proxy có thể thử một backend khác hoặc phục vụ bản cache cũ cho nội dung công khai. Nhưng một cấu hình fallback thiếu kiểm soát cũng dễ gây tác hại: **trả HTTP 200 dù dịch vụ đã lỗi**, làm mất mã 502/503/504, che giấu sự cố trong giám sát, trả dữ liệu lỗi thời mà không có dấu hiệu, hoặc retry một giao dịch đã thực hiện.

Trong phần **Khả dụng và thử lại** của module **NETWORK_PROXY_NGINX**, bài học này tập trung vào nguyên tắc **cải thiện trải nghiệm người dùng nhưng giữ nguyên khả năng chẩn đoán nguyên nhân gốc**. Kiến thức áp dụng với Nginx làm web server, reverse proxy, virtual host/location, upstream cân bằng tải, TLS/HTTPS, cache, logging và cả những endpoint đặc biệt như WebSocket/gRPC.

Sau bài học, bạn có thể:

- Phân biệt lỗi **Nginx tự tạo** với **status lỗi upstream trả về**, cùng mã mà client cuối cùng nhận được.
- Dùng `error_page` và `proxy_intercept_errors` để thay **nội dung trình bày** nhưng không tùy tiện đổi **ngữ nghĩa HTTP**.
- Thiết kế trang lỗi HTML, phản hồi JSON và cơ chế backup upstream/cached stale cho đúng loại request.
- Giới hạn retry, tránh xử lý trùng tác vụ, ngăn fallback tạo vòng lặp hoặc rò rỉ dữ liệu.
- Ghi đủ log và chỉ số để nhận biết lỗi thật ngay cả khi client nhận trang lỗi đẹp hoặc bản cache còn dùng được.
- Kiểm tra 502, 503, 504, 404, 401, 429 bằng các phép thử có chủ đích, không đánh đồng mọi lỗi thành “dịch vụ đang bảo trì”.

## 1. Trang lỗi đẹp và phương án dự phòng là hai chức năng khác nhau

### 1.1. Ba mục tiêu không nên đánh đổi mù quáng

Một thiết kế tốt cùng lúc cân nhắc:

| Mục tiêu | Ví dụ | Rủi ro nếu làm sai |
|---|---|---|
| Trải nghiệm người dùng | Trang `/50x.html` rõ ràng, không hiện stack trace | Trang lỗi trả 200 khiến browser, bot và monitoring tưởng ứng dụng hoạt động |
| Khả dụng của dịch vụ | Thử upstream dự phòng hoặc dùng cache đã kiểm tra | Retry lặp, dữ liệu stale quá lâu, che lỗi backend chính |
| Quan sát và xử lý sự cố | Giữ status đúng, log upstream, request ID, cache state | Sự cố kéo dài nhưng alert không kích hoạt vì mọi request đều “200” |

**Nguyên tắc:** nếu backend không thể phục vụ request và fallback chỉ là một **thông báo lỗi**, response vẫn phải có status lỗi thích hợp. Nếu một **dịch vụ dự phòng thực sự hoàn thành request** với kết quả đúng, response có thể là 2xx và cần đồng thời ghi nhận upstream chính đã thất bại. Nếu phục vụ **bản cache cũ**, status 200 có thể chính đáng đối với representation còn dùng được nhưng phải có giới hạn độ cũ và chỉ số quan sát sự cố.

Không phải mọi lỗi đều cần fallback. Ví dụ 400 do client gửi sai request, 401 do chưa đăng nhập, 403 do bị cấm, 404 do thiếu tài nguyên và 429 do bị rate-limit thường cần được xử lý riêng; không nên biến chúng thành 503 hoặc một trang “hệ thống gặp sự cố”.

### 1.2. Nguồn phản hồi có thể thay đổi trên đường đi

~~~mermaid
flowchart TD
    A["Client gửi request"] --> B["Nginx chọn server/location"]
    B --> C{"Nginx đã tự từ chối hoặc trả nội dung?"}
    C -->|"Có"| D["Response Nginx / local error_page"]
    C -->|"Không"| E["Chọn upstream hoặc cache"]
    E --> F{"Cache hợp lệ?"}
    F -->|"HIT"| G["Phục vụ bản cache"]
    F -->|"MISS / cần xác minh"| H["Gửi request đến upstream"]
    H --> I{"Upstream thành công?"}
    I -->|"Có"| J["Chuyển response hợp lệ"]
    I -->|"Không"| K{"Có retry/fallback hợp lệ?"}
    K -->|"Có"| L["Thử upstream dự phòng hoặc stale cache"]
    K -->|"Không"| M["Giữ status lỗi, chọn body lỗi an toàn"]
    D --> N["Log status cuối và nguyên nhân quan sát được"]
    G --> N
    J --> N
    L --> N
    M --> N
~~~

Sơ đồ mang tính khái niệm: cache, lựa chọn upstream, retry và error interception được Nginx áp dụng theo các giai đoạn/module riêng. Mỗi request có thể gặp nhiều lần thử upstream, thay đổi location do internal redirect hoặc được xử lý hoàn toàn tại Nginx.

## 2. Những mã lỗi nào phải được phân biệt?

### 2.1. Ý nghĩa của 502, 503 và 504

| HTTP status | Ý nghĩa điển hình | Ví dụ trong hệ thống Nginx |
|---|---|---|
| `502 Bad Gateway` | Gateway nhận response không hợp lệ hoặc không giao tiếp thành công với upstream phù hợp | Backend từ chối kết nối, đóng kết nối trước khi trả header hợp lệ, trả header hỏng |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng, có thể do quá tải/bảo trì | Backend chủ động trả 503; Nginx có thể chủ động trả 503 khi bảo trì |
| `504 Gateway Timeout` | Gateway không nhận được response đúng lúc từ upstream | Quá thời gian kết nối hoặc chờ backend gửi dữ liệu theo cấu hình |

Đây là các cách diễn giải phổ biến, không phải phép chẩn đoán tự động từ một status. Backend có thể **tự trả 502 hoặc 504**, còn Nginx cũng có thể **tự tạo** các mã đó sau lỗi kết nối/timeout. Một status 503 cũng có thể đến từ proxy trước Nginx hoặc ứng dụng. Để xác định nguồn phát sinh phải xem log.

### 2.2. Không biến lỗi người dùng thành lỗi hạ tầng

| Mã | Nguồn thường gặp | Có nên hiện trang 50x hoặc dùng backup? |
|---|---|---|
| `400` | Request sai cú pháp/validation | Không; sửa request hoặc trả validation detail phù hợp |
| `401` | Thiếu/chưa hợp lệ thông tin xác thực | Không; giữ `WWW-Authenticate` nếu giao thức yêu cầu |
| `403` | Không đủ quyền, ACL hoặc WAF | Không; đừng dùng fallback để bỏ qua kiểm soát truy cập |
| `404` | Route/tài nguyên không tồn tại | Thường không; trang 404 riêng là trải nghiệm khác |
| `408` | Hết thời gian đọc request từ client | Không đồng nghĩa upstream lỗi |
| `429` | Giới hạn lưu lượng | Không; giữ ngữ nghĩa rate limit và thông tin retry nếu có |
| `500` | Lỗi nội bộ Nginx hoặc backend | Có thể trình bày trang chung, vẫn cần giữ nguyên nguyên nhân |
| `502/503/504` | Gateway/availability/timeout | Ứng viên cho trang lỗi hoặc fallback có giới hạn |

Đừng cấu hình `error_page 400 401 403 404 429 500 502 503 504 =200 /index.html;` chỉ vì muốn một SPA luôn render. Một phản hồi 200 cho lỗi 401/403 còn có thể tạo ra vấn đề an ninh/caching và làm hệ thống giám sát mất tín hiệu.

### 2.3. Mã cuối khác mã upstream

Ví dụ request thử hai backend:

~~~text
GET /api/items
    Nginx → backend-A: 503 Service Unavailable
    Nginx → backend-B: 200 OK
    Nginx → client:    200 OK
~~~

Trong trường hợp này `$status=200` là đúng vì request cuối cùng đã được phục vụ thành công; **thất bại của A vẫn phải quan sát được** bằng `$upstream_status`, `$upstream_addr` và metrics.

Ngược lại, nếu backend trả 503 và Nginx thay nội dung lỗi bằng HTML/JSON, status cuối có thể **vẫn là 503**. Khi một cấu hình dùng `return 200` hoặc `error_page ... =200` để thay lỗi, status cuối thành 200 và sai lệch này phải là một quyết định có lý do, không phải tình cờ.

## 3. `error_page`: thay body nhưng có thể giữ status gốc

### 3.1. Cú pháp và nguyên tắc quan trọng

Directive `error_page` cho phép xử lý một số lỗi bằng cách chuyển nội bộ đến URI khác:

~~~nginx
error_page 500 502 503 504 /50x.html;
~~~

Nếu không dùng toán tử `=mã_mới`, khi Nginx dùng trang lỗi này, mã response lỗi **được giữ theo mã ban đầu** trong trường hợp thông thường. Chẳng hạn, lỗi 502 có thể hiển thị body `50x.html` nhưng response vẫn là `502 Bad Gateway`.

Cách làm này đáp ứng đúng hai mục tiêu: người dùng nhận thông báo thân thiện và client tự động/monitoring nhận đúng mã HTTP.

### 3.2. Trang lỗi HTML tĩnh có điều kiện truy cập

Một ví dụ bên trong một `server`:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    # Trang lỗi gọn nhẹ, không phụ thuộc backend chính.
    error_page 500 502 503 504 /__errors/gateway.html;

    location = /__errors/gateway.html {
        internal;
        alias /srv/nginx-errors/gateway.html;
        default_type text/html;
        add_header Cache-Control "no-store" always;
        add_header X-Request-ID $request_id always;
    }

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Giả định file `/srv/nginx-errors/gateway.html` **đã tồn tại**, Nginx worker có quyền đọc và đường dẫn được triển khai độc lập với backend. Bài học không tự tạo file đó; đây là mã mẫu để người học thực hành trong một môi trường riêng.

Ý nghĩa:

1. Client yêu cầu một route tại `/` và Nginx chuyển đến backend.
2. Nếu Nginx gặp lỗi 502/504 từ việc gọi backend, `error_page` có thể chuyển nội bộ tới URL `/__errors/gateway.html`.
3. `internal` ngăn client truy cập trực tiếp đường dẫn đặc biệt ấy như một trang web bình thường.
4. `alias` trỏ đến tệp tĩnh, không cần upstream chính để tạo trang lỗi.
5. Response giữ mã lỗi gốc, nhưng body được trình bày thống nhất và có request ID để hỗ trợ liên hệ bộ phận vận hành.

**Ngoại lệ phải hiểu:** khi backend **đã trả một response lỗi HTTP hợp lệ** như 503, muốn Nginx chủ động thay body của response ấy, thường cần thêm `proxy_intercept_errors on;` ở location proxy. Mục tiếp theo làm rõ khác biệt.

### 3.3. Không làm mất mã bằng `=200` hay `return 200`

Một cấu hình dễ gây sai lệch:

~~~nginx
# Ví dụ KHÔNG phù hợp nếu đang muốn biểu diễn backend lỗi:
error_page 502 503 504 =200 /index.html;
~~~

Dù backend down, client có thể thấy HTTP 200 với body HTML. Hậu quả:

- Health check kiểm tra mỗi status có thể báo ứng dụng vẫn khỏe.
- Dashboard tỷ lệ HTTP 5xx giảm giả tạo dù upstream đang hỏng.
- Bot, search engine hoặc cache có thể xem trang lỗi là nội dung thành công.
- Client/API SDK có thể cố parse HTML như JSON hợp lệ.
- Sự cố không hiển thị rõ trong chuỗi cảnh báo.

Nếu cố tình trả fallback 200 cho **dữ liệu hợp lệ đã có trong cache** hoặc một route công khai có tính năng degraded nhưng vẫn đáp ứng hợp đồng API, đó là trường hợp khác. Cần ghi rõ loại fallback, giới hạn độ cũ và quan sát backend chính; không biến trang thông báo lỗi thành dữ liệu thành công.

### 3.4. Lỗi trang lỗi cũng cần có phương án kết thúc

Nếu chính file `gateway.html` không tồn tại, Nginx có thể lại trả lỗi khác hoặc rơi vào một chuỗi internal redirect khó hiểu. Do đó:

- Đảm bảo file lỗi luôn được đóng gói/deploy cùng Nginx và có quyền đọc.
- Giữ trang lỗi đơn giản, hạn chế JavaScript và tài nguyên cần backend đang lỗi.
- Không cho trang lỗi tự `proxy_pass` về chính backend đã hỏng.
- Tránh `error_page` trỏ vào URI mà handler của nó lại redirect về cùng URI/lỗi trước đó.
- Kiểm tra trang lỗi trong cả trường hợp backend và static assets cùng không sẵn sàng.

Một trang lỗi HTML thân thiện thường có thông báo ngắn, hành động thử lại khi phù hợp và mã hỗ trợ/request ID; không hiển thị IP nội bộ, đường dẫn file, SQL stack trace hoặc credential.

## 4. `proxy_intercept_errors`: quyết định giữ hay thay body upstream

### 4.1. Hành vi mặc định

Trong nhiều cấu hình proxy, `proxy_intercept_errors` mặc định là `off`:

~~~nginx
location /api/ {
    proxy_intercept_errors off;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nếu backend trả:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 30

{"error":"maintenance"}
~~~

Nginx thường chuyển status 503 và body JSON cho client nếu không có xử lý khác. Cách này rất phù hợp khi backend API đã có định dạng lỗi, header cần thiết và logging nghiệp vụ.

### 4.2. Intercept khi muốn một trang lỗi thống nhất

Cấu hình chỉ dùng để thay body cho một số status:

~~~nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_intercept_errors on;
        error_page 502 503 504 /__errors/api-unavailable.json;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://127.0.0.1:9000;
    }

    location = /__errors/api-unavailable.json {
        internal;
        alias /srv/nginx-errors/api-unavailable.json;
        default_type application/json;
        add_header Cache-Control "no-store" always;
        add_header X-Request-ID $request_id always;
    }
}
~~~

Giả định nội dung file có dạng:

~~~json
{
  "error": "upstream_unavailable",
  "message": "Dịch vụ tạm thời không sẵn sàng",
  "request_id_hint": "Xem header X-Request-ID"
}
~~~

Nginx không tự thay động giá trị trong tệp JSON tĩnh; header `X-Request-ID` giúp liên hệ log theo từng request. Không nên viết literal giả như `"request_id":"$request_id"` vào file rồi mong Nginx tự nội suy biến.

Với `error_page 502 503 504 /...` không có `=200`:

- Backend trả 503: Nginx có thể thay body lỗi bằng JSON tĩnh, nhưng status vẫn là 503.
- Không kết nối được backend: Nginx có thể tạo 502, dùng cùng body tĩnh và giữ 502.
- Backend không trả kịp: Nginx có thể tạo 504, dùng cùng body và giữ 504.

Lưu ý: body chung dùng `error="upstream_unavailable"` cho ba mã, nhưng **status** vẫn phân biệt tính chất lỗi. Nếu hợp đồng API cần mã lỗi JSON riêng cho 502/503/504, hãy thiết kế các tệp/handler riêng. Việc xử lý qua `error_page` có thể làm mất các header của response lỗi backend ban đầu (chẳng hạn `Retry-After` hoặc `Set-Cookie`), nên cần xác định rõ header cần giữ/tái tạo, không chỉ kiểm tra body.

### 4.3. Phạm vi ảnh hưởng của interception

`proxy_intercept_errors on` cho phép các HTTP response upstream có mã **từ 300 trở lên** được Nginx xét xử lý bằng `error_page` khi có quy tắc tương ứng. Nó không tự động đổi tất cả 3xx/4xx/5xx thành một trang lỗi.

Ví dụ chỉ cấu hình `error_page 502 503 504 ...` thì một 404 từ API thường vẫn được chuyển tiếp theo cách thông thường, nếu không có quy tắc khác thay thế. Tránh thêm 401, 403 hay 429 vào danh sách intercept chỉ để dùng “một định dạng lỗi chung”, vì chúng có ngữ nghĩa quyền, xác thực và giới hạn riêng.

Ngoài ra, các module có cơ chế interception riêng. Cấu hình `proxy_intercept_errors` thuộc **HTTP proxy module**; khi dùng FastCGI/gRPC, phải xem directive và hành vi của module đó, không mặc định sao chép nguyên.

## 5. Trang lỗi cho website và API cần tách chính sách

### 5.1. Website: thân thiện nhưng giữ lỗi máy

Website có thể cần:

~~~nginx
error_page 404 /__errors/not-found.html;
error_page 500 502 503 504 /__errors/gateway.html;
~~~

Trang 404 có thể hướng dẫn tìm nội dung khác; trang 50x thông báo hệ thống tạm gián đoạn. Khi file và cách xử lý hợp lệ, status 404 và 5xx tương ứng vẫn được giữ.

Không nên dùng một trang lỗi 50x với HTTP 200 để tránh trình duyệt hiện thông báo “có lỗi”. Cách đúng là **đổi giao diện lỗi** chứ không xóa dấu hiệu lỗi.

Để bảo vệ trải nghiệm:

- Viết tiếng Việt dễ hiểu, không quy lỗi cho người dùng.
- Nêu “Hãy thử lại sau” khi thao tác an toàn để thử lại; với giao dịch đã gửi, yêu cầu kiểm tra trạng thái trước.
- Có link về trang chủ nếu trang chủ độc lập và sẵn sàng.
- Không tải CSS/JS/phông từ chính ứng dụng backend đang hỏng nếu không cần.
- Không tiết lộ chi tiết nội bộ trong body.
- Không đặt `Cache-Control` khiến một trang lỗi bị giữ quá lâu trên browser/CDN.

### 5.2. API: giữ JSON và ngữ nghĩa hợp đồng

Đối với API, client thường quyết định retry/hiển thị dựa trên **HTTP status** và schema body. Một response hợp lý khi backend lỗi:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: example-request-id

{"error":"service_unavailable","message":"Try again later"}
~~~

Đây là **response minh họa**; `X-Request-ID` thực tế phải lấy từ một ID thật, không tự đặt literal “example-request-id” cho tất cả request.

Nếu hệ thống có thời gian phục hồi dự kiến hoặc chính sách retry rõ ràng, có thể trả thêm header `Retry-After` cho response 503 theo chuẩn HTTP. Không thêm `Retry-After: 1` chỉ để client thử lại tức thì khi backend đang quá tải; nó có thể gây retry storm. Client nên có giới hạn số lần thử, exponential backoff và jitter.

Với endpoint tạo đơn hàng/thanh toán, ngay cả khi client thấy 502/503/504, **không thể suy ra side effect chưa thực hiện**. Hợp đồng API cần idempotency key hoặc khả năng truy vấn trạng thái.

### 5.3. Tránh đổi toàn bộ lỗi thành một mã 503

Ví dụ:

~~~nginx
# Có chủ ý chuyển mọi lỗi trong danh sách thành một 503 mới:
error_page 502 503 504 = @maintenance;

location @maintenance {
    default_type text/plain;
    return 503 "Dich vu tam thoi khong san sang\n";
}
~~~

Vì named handler chủ động trả 503, client không còn phân biệt 502/504 so với 503 ban đầu. Điều này **có thể hợp lý** nếu gateway public có contract chỉ trả 503 cho cả nhóm sự cố, nhưng nó làm mất khác biệt ở lớp client và yêu cầu log nguyên nhân upstream đáng tin cậy hơn.

Trong bài học này, cách mặc định được ưu tiên là **giữ status gốc**, chỉ thay body. Nếu cần ánh xạ status, phải ghi rõ đó là một chính sách API có chủ đích, kiểm thử và theo dõi cả status ban đầu.

## 6. Upstream dự phòng: chỉ trả 200 khi thực sự có kết quả

### 6.1. Backup server và `proxy_next_upstream`

Một nhóm upstream có thể có server chính và backup:

~~~nginx
upstream app_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=10s;
    server 127.0.0.1:9002 backup;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 12s;

        proxy_pass http://app_pool;
    }
}
~~~

Ý nghĩa:

- Server `9001` là primary, `9002` được đánh dấu `backup`.
- Nginx có thể thử backup nếu primary không được xem là sẵn sàng theo trạng thái upstream và các điều kiện thử lại.
- `proxy_next_upstream` liệt kê những trường hợp được phép thử server tiếp theo.
- `proxy_next_upstream_tries` và `proxy_next_upstream_timeout` giới hạn việc thử tiếp, giúp tránh retry không kiểm soát.
- `max_fails` và `fail_timeout` ảnh hưởng cách upstream bị xem là không sẵn sàng khi có các lần thất bại được tính.

**Không hiểu nhầm:** cấu hình trên không tự thực hiện active health check liên tục theo kiểu một dịch vụ giám sát riêng. Nginx open source thường sử dụng **passive failure detection** cho nhiều kiểu upstream. Trạng thái thực tế phụ thuộc số lượng server, loại lỗi, cấu hình, phiên bản và số request đã đi qua. Cơ chế `backup` cũng không tạo kết quả thành công nếu bản thân backup đã hỏng.

Nếu client cuối nhận 200 từ backup, đó có thể là kết quả đúng vì backup **đã thực sự trả nội dung**. Nhưng log/metrics cần ghi rằng primary gặp lỗi và số request chuyển sang backup đang tăng.

### 6.2. Khi nào không nên retry?

| Request | Retry qua proxy có thể an toàn? | Lý do |
|---|---|---|
| `GET /catalog/items` không có tác dụng phụ | Thường có thể, trong ngân sách latency | Kết quả có thể lấy từ backend khác |
| `HEAD /health` | Có thể phù hợp | Không nhằm tạo thay đổi nghiệp vụ |
| `POST /payments` | Cần thận trọng cao | Backend cũ có thể commit trước khi kết nối đứt |
| `POST /emails/send` | Cần idempotency key/duy nhất | Retry có thể gửi hai email |
| Upload body lớn đang stream | Thường hạn chế | Body có thể đã gửi một phần, khó phát lại chính xác |
| WebSocket đã nâng cấp 101 | Không retry theo request HTTP thông thường | Kết nối tunnel đã hình thành |
| gRPC có RPC không idempotent | Phụ thuộc giao thức/SDK/app | HTTP/2 stream và grpc-status có ngữ nghĩa riêng |

Nginx có các giới hạn retry đối với request **không idempotent đã gửi tới upstream**. Không bật `proxy_next_upstream non_idempotent` một cách máy móc. Hãy thiết kế idempotency ở ứng dụng trước khi cho phép nhiều lớp proxy/client tự thử lại.

### 6.3. Retry không phải hứa hẹn “chắc chắn thành công”

Nginx chỉ có thể thử upstream khác **khi chưa bắt đầu gửi response tới client**. Nếu backend đã trả header và một phần body, sau đó kết nối đứt, status/body đã gửi không thể được Nginx rút lại để thay bằng status mới. Client có thể nhận response thiếu dữ liệu, còn Nginx log lỗi ở giai đoạn gửi body.

Retry cũng cần ngân sách độ trễ. Nếu client/load balancer đặt timeout 5 giây nhưng Nginx thử hai backend mỗi backend 10 giây, client có thể bỏ request trước khi fallback kết thúc; thêm retry không làm tăng khả dụng cảm nhận được.

### 6.4. Khi backup khác nội dung hoặc phiên bản

Một backup chỉ có ý nghĩa nếu nó đáp ứng **cùng hợp đồng** như primary: route tương thích, dữ liệu đủ mới, tính nhất quán chấp nhận được và quyền truy cập giống nhau. Nếu backup là môi trường thử nghiệm hoặc dữ liệu sao chép trễ, trả 200 từ backup có thể còn nguy hiểm hơn trả 503 minh bạch.

Cần xác định rõ các tiêu chí chuyển đổi:

- Backend có cùng schema và phiên bản API được hỗ trợ?
- Backup có đủ dữ liệu để phục vụ yêu cầu hay chỉ một phần?
- Có session state hoặc transaction dở dang gắn riêng với primary không?
- Cần bảo toàn sticky session hay dùng shared session store?
- Việc dùng backup có làm tăng nguy cơ ghi dữ liệu ở hai nơi không?

Không dùng backup chỉ vì muốn dashboard không có 5xx.

## 7. Cache stale: phương án dự phòng hữu ích nhưng phải công khai trạng thái

### 7.1. Phục vụ nội dung đã cache khi upstream lỗi

Với dữ liệu công khai có thể chấp nhận độ trễ cập nhật, Nginx có thể dùng bản cache cũ khi upstream gặp lỗi.

Ví dụ tại ngữ cảnh `http`:

~~~nginx
proxy_cache_path /var/cache/nginx/public
    levels=1:2
    keys_zone=public_cache:10m
    max_size=256m
    inactive=30m;
~~~

Và tại một `server`:

~~~nginx
location /public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 60s;

    # Dùng bản đã lưu nếu backend lỗi, timeout hoặc đang cập nhật.
    proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;

    add_header X-Cache-Status $upstream_cache_status always;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Trong một tình huống điển hình:

1. Request đầu tiên tới `/public/news` thành công và Nginx lưu response 200 có thể cache.
2. Sau khi response hết thời hạn tươi (freshness), backend gặp sự cố.
3. Nginx có thể gửi lại **bản cũ** nếu vẫn nằm trong phạm vi cache và policy cho phép.
4. Client có thể nhận HTTP 200 vì đang được cung cấp một bản representation hợp lệ đã có.
5. Biến `$upstream_cache_status` có thể ghi `STALE` hoặc trạng thái liên quan; log/metrics upstream cho biết nguyên nhân không lấy được bản mới.

**Tính đúng đắn phụ thuộc tính chất dữ liệu.** Với tin tức công khai, nội dung cũ vài phút có thể chấp nhận. Với số dư tài khoản, quyền truy cập hoặc kết quả thanh toán, trả stale 200 có thể hoàn toàn sai.

### 7.2. Stale cache không đồng nghĩa ẩn lỗi

Không phải mọi request `/public/` đều có cache để dùng. Khi cache MISS và backend down, Nginx vẫn có thể trả 502/503/504 hoặc trang lỗi được cấu hình. Cần giám sát cả:

- Tỷ lệ `HIT/MISS/STALE/UPDATING`.
- Số lỗi kết nối, timeout và HTTP 5xx từ upstream chính.
- Tuổi nội dung được phục vụ, TTL và yêu cầu về tính nhất quán.
- Thời gian backend ngừng hoạt động dù client phần lớn vẫn nhận 200.
- Tỷ lệ request không đủ điều kiện dùng cache phải nhận lỗi.

Header `X-Cache-Status` thuận tiện trong môi trường test; ở production có thể quyết định ẩn bớt thông tin nội bộ khỏi public response nhưng vẫn giữ metrics đầy đủ ở hệ thống giám sát.

### 7.3. Cảnh giác với cache dữ liệu cá nhân và lỗi

Không dùng stale cache cho những response riêng tư nếu chưa có thiết kế bảo vệ nghiêm ngặt. Cache key và các header `Authorization`, `Cookie`, `Set-Cookie`, `Cache-Control: private/no-store`, `Vary` có thể ảnh hưởng khả năng lưu và phân phối.

Không cố ép cache mọi thứ bằng `proxy_ignore_headers Cache-Control Set-Cookie;` mà chưa đánh giá rủi ro. Một bản 200 của người dùng A được trả cho người dùng B là lỗi nghiêm trọng hơn outage tạm thời.

Lưu ý: `proxy_cache_use_stale` chỉ có tác dụng khi **đã có đối tượng cache phù hợp** và điều kiện sử dụng stale thỏa mãn; nó không thay thế backup upstream, job queue hoặc trang lỗi cho những request chưa từng được cache.

## 8. Các fallback khác: khi nào nên và không nên dùng?

### 8.1. Maintenance mode có chủ đích

Khi đội vận hành biết trước một khoảng bảo trì, có thể chủ động trả 503 cùng body thân thiện:

~~~nginx
server {
    listen 8080;
    server_name maintenance.example.test;

    error_page 503 /__errors/maintenance.html;

    location / {
        return 503;
    }

    location = /__errors/maintenance.html {
        internal;
        alias /srv/nginx-errors/maintenance.html;
        default_type text/html;
        add_header Cache-Control "no-store" always;
    }
}
~~~

Ví dụ phục vụ một virtual host bảo trì riêng. Không cần proxy đến backend đang bảo trì, và client thấy đúng 503. Nếu biết thời gian quay lại và có chính sách phù hợp, cân nhắc `Retry-After`; không cung cấp thời điểm giả.

Trong ứng dụng production, nên tổ chức maintenance mode sao cho các endpoint liveness/monitoring được xử lý theo chính sách riêng và không báo thành công giả về khả năng ứng dụng phục vụ người dùng.

### 8.2. Trang “offline” cho nội dung đọc được

Một website tài liệu chỉ đọc có thể dùng bản tĩnh khi hệ thống rendering động bị lỗi. Nếu bản tĩnh đã được kiểm tra, nội dung còn đúng và không chứa dữ liệu riêng tư, trả 200 có thể hợp lý.

Tuy nhiên, phải trả lời:

- Đang trả nội dung thật hay chỉ một banner “site đang lỗi”?
- Bản offline có chứa đúng URL và dữ liệu không?
- Cần header/cảnh báo nào để khách hàng biết nội dung có thể cũ?
- Sự cố của renderer chính được ghi nhận và alert ra sao?
- Khi renderer phục hồi, fallback có tự nhường đường chính không?

Đừng sửa mọi route thành một trang HTML 200: cách ấy thường trở thành **soft 404/soft 500**, làm các API, công cụ tìm kiếm và hệ thống kiểm tra hiểu sai.

### 8.3. Redirect sang website dự phòng

Có thể chuyển hướng người dùng sang một domain khác khi chủ động migrate hoặc khi ứng dụng có một endpoint dự phòng đã được xác minh. Nhưng redirect 301/302/307/308 là **request mới do client thực hiện**, không phải proxy failover trong suốt.

Hệ quả:

- Client API có thể không tự đi theo.
- POST có thể thay đổi method/body tùy status và client.
- Cookie, session, CORS, TLS certificate và hostname có thể khác.
- Nếu website dự phòng lại redirect về domain chính, sẽ tạo vòng lặp.
- Redirect 301/308 sai có thể bị cache lâu.

Với sự cố backend ngắn hạn, backup upstream nội bộ thường ít gây bất ngờ cho client hơn redirect sang hostname khác. Với chuyển đổi site có chủ đích, cần kiểm tra từng loại client.

## 9. Logging: phải ghi lại lỗi gốc dù có fallback thành công

### 9.1. Bộ biến quan trọng nhất

| Biến | Thông tin | Vì sao cần |
|---|---|---|
| `$status` | Status cuối mà Nginx ghi cho request | Cho biết client/gateway nhìn thấy kết quả gì |
| `$upstream_status` | Status các lần upstream được liên hệ; có thể là danh sách | Có thể thấy 503 ở primary rồi 200 ở backup |
| `$upstream_addr` | Địa chỉ các upstream đã thử | Phân biệt lỗi của primary, backup và địa chỉ không thể kết nối |
| `$upstream_connect_time` | Thời gian kết nối tới upstream | Phân tích lỗi mạng/backend chưa nhận kết nối |
| `$upstream_header_time` | Thời gian đến khi có response header | Điều tra backend chậm trước khi trả status |
| `$upstream_response_time` | Thời gian xử lý/trả response ở upstream | Phát hiện backend chậm, nhiều lần thử |
| `$request_time` | Tổng thời gian request được Nginx ghi nhận | So với timeout client/LB |
| `$upstream_cache_status` | HIT/MISS/STALE... khi dùng cache | Phát hiện degraded service được cache che phủ |
| `$sent_http_content_type` | Content-Type ở response cuối | Xác nhận JSON/HTML theo hợp đồng |
| `$sent_http_location` | Header Location gửi client nếu có redirect | Phát hiện redirect/fallback sai |
| `$request_id` | ID hỗ trợ correlation | Liên hệ sự kiện Nginx với backend |

Không phải mọi biến đều có giá trị trong mọi request. Ví dụ `/health` được Nginx trả trực tiếp có thể không có upstream; cache HIT không cần gọi backend; lỗi kết nối trước header có thể không có status HTTP thật từ ứng dụng. Không suy rằng `$upstream_status=-` luôn chứng minh backend chưa làm gì trong một mọi hệ thống: phải xem stage, cache, retry và log ứng dụng.

### 9.2. Log format đầy đủ cho gateway

Khai báo tại `http`:

~~~nginx
log_format availability_audit
    'rid=$request_id host="$host" request="$request" '
    'status=$status upstream_status="$upstream_status" '
    'upstream="$upstream_addr" '
    'u_connect="$upstream_connect_time" '
    'u_header="$upstream_header_time" '
    'u_response="$upstream_response_time" '
    'cache="$upstream_cache_status" '
    'sent_type="$sent_http_content_type" '
    'location="$sent_http_location" '
    'request_time=$request_time';
~~~

Áp dụng:

~~~nginx
access_log /var/log/nginx/availability.log availability_audit;
error_log  /var/log/nginx/error.log warn;
~~~

Log access giúp nhìn chuỗi upstream và status cuối. Error log giải thích lỗi kết nối, DNS, header không hợp lệ, timeout, không đọc được file trang lỗi hoặc vòng lặp internal redirect.

Khi cần correlation với backend, gửi:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Backend ghi ID cùng thời điểm nhận request, xử lý và commit. Nếu một request được thử lại sang backend khác, cùng request ID có thể giúp xác định cùng một request Nginx đã đi qua nhiều upstream. Một request retry mới ở client lại có thể nhận request ID mới; dùng **idempotency key nghiệp vụ** nếu cần nối kết quả các lần retry.

### 9.3. Ví dụ đọc log có fallback thành công

~~~text
rid=abc123 request="GET /public/news HTTP/1.1"
status=200 upstream_status="503, 200"
upstream="127.0.0.1:9001, 127.0.0.1:9002"
cache="-" request_time=0.120
~~~

Client nhận 200, nhưng log cho thấy backend-A gặp 503 rồi backend-B trả 200. Vận hành không nên coi request này là “không có lỗi”; cần theo dõi tỷ lệ lỗi/tăng tải ở A và số lần chọn backup.

Ví dụ cache stale:

~~~text
rid=xyz999 request="GET /public/news HTTP/1.1"
status=200 upstream_status="503"
upstream="127.0.0.1:9001" cache="STALE"
request_time=0.015
~~~

Đây là **dòng log minh họa** một trường hợp có thể gặp khi phát hiện backend lỗi và phục vụ bản stale. Trạng thái upstream/cache thực tế tùy giai đoạn và cấu hình, không phải mọi STALE đều ghi cùng một chuỗi upstream. Điều quan trọng là metrics phải phản ánh cả **dịch vụ đã suy giảm** và **kết quả client vẫn dùng được**.

### 9.4. Theo dõi hai bộ chỉ số tách biệt

Nên theo dõi ít nhất:

1. **Client-facing SLI:** tỷ lệ lỗi 5xx cuối, latency, availability mà khách hàng cảm nhận.
2. **Origin/upstream SLI:** lỗi kết nối, timeout, 5xx upstream, số lần retry, tỷ lệ dùng backup và stale cache.

Nếu chỉ nhìn client-facing 5xx, một hệ thống dùng cache stale/backup liên tục có thể trông như 100% khỏe trong khi dịch vụ chính đã hỏng từ lâu. Nếu chỉ nhìn upstream 5xx, có thể bỏ qua việc backup đang giảm tác động lên người dùng. Cần cả hai.

## 10. Thiết kế response và header khi có lỗi

### 10.1. Giữ Cache-Control đúng loại response

Trang lỗi HTML hoặc JSON tổng quát không nên vô tình được cache lâu, đặc biệt khi có thông tin liên quan request/user:

~~~nginx
location = /__errors/api-unavailable.json {
    internal;
    alias /srv/nginx-errors/api-unavailable.json;
    default_type application/json;
    add_header Cache-Control "no-store" always;
    add_header X-Request-ID $request_id always;
}
~~~

Đừng áp chung `Cache-Control: no-store` vào endpoint public đã thiết kế stale cache, nếu không sẽ phá cơ chế fallback nội dung cũ. Chính sách **trang lỗi** và chính sách **dữ liệu công khai có thể cache** phải được tách biệt.

### 10.2. `Retry-After` cần diễn giải đúng

Header `Retry-After` có thể xuất hiện với `503` và một số response khác, nhằm gợi ý thời gian đợi trước khi thử lại. Nó **không là cam kết** rằng dịch vụ chắc chắn phục hồi sau đúng số giây.

Ví dụ minh họa:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Cache-Control: no-store
Content-Type: application/json

{"error":"service_unavailable"}
~~~

Không thêm header này nếu backend bị lỗi không xác định và không có chính sách retry hợp lý. Một lượng lớn client cùng thử lại đúng sau 60 giây có thể tạo spike; client nên dùng backoff và jitter trong giới hạn định trước.

Nếu trang lỗi được tạo bằng `error_page` intercept, các header từ backend như `Retry-After` có thể **không tự được giữ lại**. Phải kiểm tra response cuối và cấu hình lại header khi phù hợp, tránh vô tình đánh mất thông tin quan trọng của API.

### 10.3. Security headers và lỗi 4xx/5xx

Các header bảo mật như `X-Content-Type-Options`, `Content-Security-Policy` hoặc HSTS ở HTTPS cần được xem xét cả khi trả trang lỗi. `add_header ... always` mở rộng các status được thêm header; quy tắc **kế thừa `add_header`** có thể khiến header ở cấp `server`/`http` không được mang vào location con nếu con có `add_header` riêng (phụ thuộc phiên bản/cấu hình).

Không chỉ thử response 200. Hãy dùng `curl -i` với 404, 502 và 503 để xác nhận status, Content-Type, Cache-Control và header bảo mật hiện diện đúng như thiết kế.

### 10.4. Không lộ chi tiết nội bộ hoặc token

Trang lỗi public không nên chứa:

- Địa chỉ upstream nội bộ như `10.0.0.12:9000`.
- Stack trace, câu SQL, đường dẫn hệ thống hoặc biến môi trường.
- Request body, token, cookie hoặc đầy đủ query string có dữ liệu nhạy cảm.
- Thông tin secret/danh sách backend nội bộ.
- Cấu trúc chi tiết đủ để hỗ trợ việc dò xét hạ tầng.

Dùng mã lỗi công khai ngắn và request ID, giữ chi tiết trong log có phân quyền. Ngay cả log cũng cần xem xét lưu trữ dữ liệu cá nhân, quyền truy cập và thời hạn giữ.

## 11. Tác động đến WebSocket, gRPC và streaming

### 11.1. WebSocket sau status 101

WebSocket thường bắt đầu bằng HTTP/1.1 Upgrade, backend trả `101 Switching Protocols` rồi proxy chuyển thành tunnel hai chiều. Sau khi handshake và dữ liệu bắt đầu truyền, **không thể thay thế tunnel đứt bằng một trang HTML 503** trên cùng kết nối như một request mới.

- Nếu backend từ chối ngay trong handshake, client có thể thấy response HTTP lỗi và một số xử lý `error_page` có thể áp dụng theo điều kiện thích hợp.
- Nếu tunnel đã nâng cấp rồi đứt, cần chính sách reconnect ở client, heartbeat/ping, và xử lý session/message.
- Không retry tự động một luồng WebSocket đã bắt đầu trao đổi message chỉ vì upstream đóng; message có thể đã được xử lý.

### 11.2. gRPC: HTTP status và grpc-status khác nhau

Một gRPC request qua HTTP/2 có thể nhận HTTP `:status=200` nhưng `grpc-status` khác 0 trong trailers, ví dụ `UNAVAILABLE`. Khi đó HTTP status 200 **không chứng minh RPC thành công**.

Nginx dùng `grpc_pass` trong cấu hình gRPC phù hợp, không phải `proxy_pass`. Cơ chế interception/error page của gRPC module có các directive riêng như `grpc_intercept_errors`; nó không đồng nghĩa với proxy HTTP thông thường. Một trang lỗi HTML có thể khiến gRPC client không hiểu response.

Với gRPC, cần thiết kế response lỗi theo giao thức, phân biệt lỗi kết nối/transport với lỗi RPC, và đọc grpc-status/trailers/log backend. Đối với retry, sử dụng quy tắc riêng của gRPC client/SDK, method idempotency và deadline, không mặc định chuyển 502 thành JSON.

### 11.3. SSE và response đã bắt đầu gửi

SSE thường trả `200` và giữ kết nối mở để truyền sự kiện. Nếu upstream đứt sau 10 sự kiện, header 200 có thể đã gửi; Nginx không thể thay status thành 502/503 trong cùng response. Client phải phát hiện stream bị đóng, reconnect với chính sách backoff và cơ chế event ID nếu ứng dụng hỗ trợ.

`proxy_buffering off` có thể giúp nhận sự kiện kịp thời hơn, nhưng khi response đã bắt đầu gửi, fallback HTML/JSON không còn áp dụng theo cách đơn giản của request ngắn. Muốn khả dụng cho stream dài, cần thiết kế **protocol-level reconnect và resumption**, không trông đợi mỗi `error_page`.

## 12. Bài lab: tạo lỗi có kiểm soát và quan sát nguyên nhân gốc

### 12.1. Mục tiêu và nguyên tắc

Dùng môi trường lab, không tự gây lỗi trên production. Mục tiêu là chứng minh:

- Khi backend mất kết nối, client nhận status lỗi đúng (thường 502) và body lỗi không lộ chi tiết nội bộ.
- Khi backend trả 503, việc intercept nếu bật chỉ thay body, không tùy tiện đổi status.
- Khi backend chậm quá timeout, client nhận lỗi 504 thích hợp và có log giải thích.
- Nếu có backup/cached stale, client có thể nhận 200 nhưng log/metrics cho thấy primary gặp sự cố.
- 404/401/429 không tự động biến thành 503 nếu chúng thuộc lỗi nghiệp vụ hoặc chính sách truy cập.

### 12.2. Cấu hình Nginx lab: response JSON giữ mã lỗi

Ví dụ `nginx.conf` độc lập trên cổng 8080 (đường dẫn file JSON phải được chuẩn bị sẵn):

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format failover_audit
        'rid=$request_id request="$request" status=$status '
        'upstream_status="$upstream_status" '
        'upstream="$upstream_addr" '
        'upstream_time="$upstream_response_time" '
        'cache="$upstream_cache_status" request_time=$request_time';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/failover-audit.log failover_audit;
        error_log  /var/log/nginx/failover-error.log warn;

        location = /health {
            default_type text/plain;
            return 200 "nginx alive\n";
        }

        location /api/ {
            proxy_connect_timeout 2s;
            proxy_read_timeout 3s;
            proxy_intercept_errors on;

            error_page 502 503 504 /__errors/api-unavailable.json;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }

        location = /__errors/api-unavailable.json {
            internal;
            alias /srv/nginx-errors/api-unavailable.json;
            default_type application/json;
            add_header Cache-Control "no-store" always;
            add_header X-Request-ID $request_id always;
        }
    }
}
~~~

Tệp `/srv/nginx-errors/api-unavailable.json` cần tồn tại và có nội dung JSON hợp lệ, ví dụ:

~~~json
{"error":"upstream_unavailable","message":"Dịch vụ tạm thời không sẵn sàng"}
~~~

Tệp này là một **điều kiện lab**; hướng dẫn Worker hiện tại chỉ cho phép ghi đúng Markdown/YAML được giao, vì vậy không tạo tệp lab thật trong workspace ở bước viết bài.

Ở đây `/health` cho biết **tiến trình Nginx có thể trả lời request**, không phải backend đã khỏe. Không dùng một endpoint health chỉ kiểm tra Nginx như chỉ số khẳng định toàn bộ ứng dụng sẵn sàng.

### 12.3. Kiểm tra cú pháp và response

Trước khi reload:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Nếu dùng systemd và cú pháp hợp lệ:

~~~bash
sudo systemctl reload nginx
~~~

Dùng Host tường minh:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/items
~~~

Sau đó tạo các kịch bản từ backend lab:

1. **Backend không chạy cổng 9000:** có thể dẫn đến 502; Nginx gửi JSON lỗi nhưng giữ status.
2. **Backend trả HTTP 503 cùng JSON riêng:** với interception đang bật và `error_page` phù hợp, client thấy JSON lỗi chung/status 503.
3. **Backend cố tình không trả header trong hơn 3 giây:** có thể dẫn tới 504; phân biệt với 502 trong error log.
4. **Backend trả 404 JSON hợp lệ:** do cấu hình chỉ intercept 502/503/504, client vẫn thấy 404 từ backend và JSON của nó.
5. **Backend trả 200 JSON hợp lệ:** client nhận bình thường.

Giữ dữ liệu test vô hại, không gửi POST có side effect thật chỉ để thử retry. Nếu chạy Nginx trong container hoặc trên máy không dùng systemd, phải thay lệnh reload và đường dẫn log tương ứng.

### 12.4. Kiểm tra body, header, log

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/items
~~~

`-D - -o /dev/null` in response header mà không in body. Dùng `curl -i` nếu cần đối chiếu JSON/HTML. Để chẩn đoán HTTPS và SNI, giữ hostname trong URL, có thể dùng `curl --resolve api.example.test:443:127.0.0.1 https://api.example.test/...` với chứng chỉ phù hợp.

Quan sát trong log:

| Kịch bản | `$status` cuối có thể thấy | `$upstream_status` | Cần xác nhận |
|---|---|---|---|
| Nginx tự trả `/health` | 200 | `-` | Chỉ kiểm tra proxy đang hoạt động |
| Backend trả 200 | 200 | 200 | Body/headers thành công |
| Backend trả 404 | 404 | 404 | Không intercept nhầm 404 |
| Không kết nối backend | 502 | Có thể ghi 502 hoặc thông tin attempt thất bại | Error log lý do `connect() failed` |
| Backend trả 503 | 503 | 503 | Body lỗi chung nhưng status nguyên vẹn |
| Upstream quá chậm | 504 | Có thể ghi timeout/504 theo cách module biểu diễn | Error log `upstream timed out` |
| Retry primary 503, backup 200 | 200 | Có thể `503, 200` | Primary gặp sự cố nhưng request thành công |
| Dùng cache stale 200 | 200 | Có thể có mã lỗi upstream hoặc trống | `$upstream_cache_status` cho biết degraded cache |

Các chuỗi `$upstream_status` có thể có nhiều thành phần hoặc không có mã HTTP thật từ backend; bảng chỉ mô tả những giá trị thường gặp, không phải một khuôn cố định.

## 13. Những lỗi thiết kế thường gặp

### 13.1. “Trang lỗi tốt là trang luôn trả 200”

Sai nếu body chỉ thông báo backend đang lỗi. Status 200 làm sai ý nghĩa phản hồi và có thể gây sai dashboard/SEO/cache. Trang lỗi HTML nên dùng `error_page` mà **giữ status**; API nên trả lỗi JSON với mã phù hợp.

### 13.2. “Đã có backup nên không cần alert primary”

Sai. Một backup hoạt động liên tục có thể cạn tài nguyên hoặc mất đồng bộ dữ liệu. Phải cảnh báo khi tỷ lệ chọn backup, timeout hoặc 5xx của primary tăng, kể cả client-facing SLI vẫn tốt.

### 13.3. “Bật retry thì POST lỗi sẽ được thử lại an toàn”

Không chắc. Kết nối đứt trước khi nhận response không chứng minh backend chưa commit. Cần idempotency, transaction và điều kiện retry theo method/nghiệp vụ; không bật `non_idempotent` bừa bãi.

### 13.4. “Cache stale là cách che 5xx không có giới hạn”

Không đúng. Stale chỉ phù hợp nội dung đã được cache và có mức độ cũ chấp nhận được. Với dữ liệu tiền, đơn hàng hoặc phân quyền, trả stale 200 sai có thể nghiêm trọng hơn trả lỗi tạm thời.

### 13.5. “error_page thay thế cả lỗi 401, 403, 429”

Không nên khi lỗi có ngữ nghĩa riêng. 401 cần giữ quy trình xác thực; 403 không được bỏ qua ACL; 429 liên quan hạn mức. Một trang lỗi chung có thể làm mất header và schema cần thiết.

### 13.6. “Proxy intercept body nhưng các header upstream vẫn được giữ nguyên”

Không mặc định. Internal redirect tới trang lỗi mới tạo response từ handler khác; header như `Retry-After`, `WWW-Authenticate` hoặc cookie có thể không còn như ở response gốc. Hãy kiểm tra header client nhận và giữ các thông tin thiết yếu đúng cách.

### 13.7. “502 là chắc chắn do backend ứng dụng trả”

Không phải. Nginx có thể tự tạo 502 khi kết nối bị từ chối hoặc response upstream không hợp lệ. Cần dùng error log, upstream address/status, thời điểm và log app để phân biệt.

### 13.8. “Nếu client đã thấy 200 thì không còn lỗi gốc để kiểm tra”

Không đúng với backup và stale. Log và metrics upstream vẫn thể hiện thất bại ban đầu. Cần theo dõi cả **status cuối** lẫn **attempts/cache outcomes**.

### 13.9. “Chỉ cần trang lỗi hiển thị đẹp là đủ”

Nếu trang lỗi phụ thuộc API, CSS động hoặc backend vừa bị lỗi thì chính nó có thể hỏng. Trang lỗi nên tối giản, tệp tĩnh sẵn sàng, status đúng và có đường hỗ trợ; kiểm tra file mất/quyền đọc không đủ cũng quan trọng.

## 14. Quy trình ra quyết định thiết kế fallback

Có thể dùng các câu hỏi sau khi review một location:

1. **Request là đọc hay ghi?** Có side effect, giao dịch, upload hoặc streaming không?
2. **Lỗi nào cần xử lý?** Kết nối lỗi, timeout, HTTP 503, dữ liệu không tồn tại, chưa xác thực hay rate limit?
3. **Có nguồn dự phòng thật không?** Backup cùng hợp đồng hay cache đã kiểm tra? Nếu không, giữ lỗi và làm đẹp body.
4. **Có thể gửi status nào trung thực?** Nếu vẫn phục vụ được dữ liệu đúng, 200 có thể hợp lý. Nếu chỉ là thông báo lỗi, giữ 5xx.
5. **Có thể thử lại an toàn không?** Phương thức HTTP, idempotency, request body và ngân sách thời gian có cho phép?
6. **Trang lỗi có phụ thuộc thành phần đang hỏng không?** Tệp tĩnh và quyền đọc có được đảm bảo?
7. **Headers có còn đúng không?** `Content-Type`, `Cache-Control`, `Retry-After`, security headers, CORS và cookie.
8. **Có che lỗi trong quan sát không?** Dashboard có upstream failures, backup usage, cache stale và trace ID không?
9. **Có vòng lặp không?** Internal redirect, proxy_redirect, redirect domain, fallback route hoặc nhiều tầng proxy có thể quay về đích cũ?
10. **Có tác động bảo mật nào không?** Fallback có vượt authentication, tiết lộ dữ liệu, cache response riêng tư hoặc tự mở endpoint nội bộ không?

Một thiết kế tốt không chỉ vượt qua phép thử “trang lỗi xuất hiện”, mà còn vượt qua **kiểm thử sự cố có kiểm soát**: client nhận status/body đúng, backend chính vẫn được đánh dấu hỏng và đội vận hành có thể xác định lý do từ log.

## 15. Bài tập thực hành và tự kiểm tra

1. Một backend không lắng nghe cổng 9000, Nginx trả 502. Thiết kế `error_page` hiển thị HTML nhưng giữ status 502. Vì sao không dùng `=200`?
2. Backend trả 503 JSON có header `Retry-After: 30`. So sánh response client khi `proxy_intercept_errors off` và khi bật với `error_page 503 /__errors/api-unavailable.json;`. Header nào có thể cần bổ sung lại?
3. Một API endpoint trả 404 khi ID không tồn tại. Vì sao không nên intercept 404 thành “Dịch vụ tạm không sẵn sàng”?
4. Với upstream primary `9001` và backup `9002`, primary trả 503 rồi backup trả 200. Hãy dự đoán `$status`, `$upstream_status`, `$upstream_addr` và alert cần có.
5. Nêu điều kiện khiến một request POST thanh toán không nên bị Nginx tự động thử lại khi kết nối upstream đứt. Idempotency key giải quyết rủi ro nào?
6. Vì sao Nginx không thể thử backend khác sau khi đã gửi một phần body response đến client?
7. Cấu hình `proxy_cache_use_stale error timeout http_503;` cho `/public/news`. Khi nào Nginx có thể trả 200 cũ, khi nào vẫn phải trả lỗi?
8. So sánh stale cache cho trang tin công khai với stale cache cho số dư tài khoản. Vì sao cùng một status 200 có thể có độ an toàn khác nhau?
9. Viết hai log format khác nhau: một cho client-facing status/latency, một cho upstream attempt/cache state. Vì sao chỉ nhìn `$status` là chưa đủ?
10. Một trang lỗi JSON tĩnh chưa tồn tại hoặc không có quyền đọc. Những lỗi phụ nào có thể xảy ra và bạn cần kiểm tra bằng lệnh/quan sát nào?
11. Một SPA được cấu hình `error_page 502 503 504 =200 /index.html;`. Hãy phân tích rủi ro với browser, API SDK, uptime check, search bot và cache.
12. Một backend tạo `Location: https://app.example.test/login` trong response 302; Nginx lại redirect đường đó về origin cũ. Giải thích vòng lặp có thể hình thành khi fallback dùng redirect thay vì proxy nội bộ.
13. Với gRPC, tại sao HTTP 200 không đủ khẳng định RPC thành công? Một error page HTML có thể làm client gRPC gặp vấn đề gì?
14. Với WebSocket/SSE đã bắt đầu truyền dữ liệu, vì sao không thể đơn giản thay phần đang gửi bằng trang lỗi 503 khi upstream rớt?
15. Một API trả 429 do `limit_req` ở Nginx. Tại sao không nên dùng backup upstream để “vượt qua” giới hạn đó?
16. Khi backend chính không khỏe nhưng backup trả đủ nội dung đúng, client nên nhận status gì? Những phép đo nào giúp đội vận hành biết đang chạy degraded?
17. Hãy thiết kế một trang bảo trì 503 có `Cache-Control: no-store` và header `Retry-After` chỉ khi có thời gian thử lại phù hợp. Nêu khác biệt với cache stale dữ liệu thành công.
18. Lập bảng test gồm backend 200, 404, 503, không kết nối được, timeout, backup 200 và stale cache 200; với mỗi trường hợp ghi status cuối, status upstream, cache status, body, request ID và nguyên nhân gốc.
19. Một CDN trả 504 cho client trong khi Nginx origin log 499 vì CDN đóng kết nối sớm. Những timeout/log nào cần so sánh trước khi thay trang lỗi?
20. Hãy kiểm tra một cấu hình trả trang lỗi đẹp theo năm tiêu chí: **status trung thực**, **body an toàn**, **không vòng lặp**, **header/cache phù hợp**, **lỗi upstream quan sát được**.

Trong quá trình thực hành, hãy tách hai câu hỏi: **“Client có nhận được kết quả hữu ích không?”** và **“Hệ thống phía sau có hoạt động bình thường không?”**. Một fallback tốt có thể cải thiện câu hỏi thứ nhất khi câu hỏi thứ hai đang có vấn đề, nhưng nó không bao giờ được làm đội vận hành mất khả năng trả lời câu hỏi thứ hai.
