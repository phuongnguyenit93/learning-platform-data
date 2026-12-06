# Biến có sẵn, biến tự định nghĩa và thời điểm đánh giá giá trị trong Nginx

## 1. Vì sao cần hiểu biến trong Nginx?

Trong Nginx, các directive như `proxy_set_header`, `return`, `access_log` và `proxy_cache_key` thường cần giá trị thay đổi theo từng request: host, đường dẫn, phương thức, header, địa chỉ client, trạng thái backend hoặc thời gian xử lý. **Biến Nginx (variable)** cho phép tham chiếu các giá trị đó ngay trong cấu hình.

Ví dụ, cùng một reverse proxy có thể dùng:

- `$host` để đưa tên host thích hợp vào header gửi backend.
- `$request_uri` để ghi lại URL gốc client yêu cầu.
- `$uri` để biết đường dẫn URI Nginx đang xử lý.
- `$remote_addr` để ghi nhận IP phía client theo cách Nginx nhận diện.
- `$upstream_addr` và `$upstream_response_time` để kiểm tra backend nhận request và thời gian phản hồi.
- Biến tự định nghĩa như `$plan_class` để phân loại request và tái sử dụng kết quả ở nhiều vị trí.

Tuy nhiên, biến **không đơn giản là chuỗi thay thế một lần khi Nginx đọc file cấu hình**. Giá trị thường được xác định trong ngữ cảnh một request; một số biến phản ánh trạng thái có thể thay đổi, còn các biến tạo bởi `map` thường được **đánh giá khi lần đầu được tham chiếu** và có thể được cache trong phạm vi request. Nếu không chú ý tới **thời điểm đọc**, cùng một tên biến có thể gây hiểu lầm khi có `rewrite`, internal redirect hoặc xử lý upstream.

Bài thuộc chương **Cấu hình** của module `NETWORK_PROXY_NGINX`. Kiến thức về biến là nền tảng cho virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, caching, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, ghi log và chẩn đoán lỗi trước backend.

Sau bài học, bạn sẽ có thể:

1. Nhận diện các nhóm biến có sẵn thường dùng trong Nginx HTTP.
2. Phân biệt `$host` và `$http_host`, `$uri` và `$request_uri`, `$args` và `$arg_name`.
3. Tạo biến tự định nghĩa bằng `set`, `map` và `geo`.
4. Giải thích vì sao `map` thường được đánh giá lười và lưu kết quả.
5. Nhận biết biến nào có ý nghĩa ở giai đoạn nhận request, xử lý nội dung hoặc ghi log.
6. Viết và kiểm thử cấu hình nhỏ bằng `nginx -t`, `curl` và access log.

## 2. Cú pháp biến, phạm vi và ngữ cảnh

Biến trong các directive hỗ trợ biểu thức biến được viết với ký hiệu `$`:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
```

Khi nối biến với chữ đứng ngay sau, có thể dùng **dạng có ngoặc nhọn** để đánh dấu ranh giới tên biến, ví dụ cú pháp tương ứng với “dấu đô-la, ngoặc nhọn mở, tên biến, ngoặc nhọn đóng”. Dạng này khác với phép mở rộng biến môi trường trong shell dù ký tự trông giống nhau: bên trong file cấu hình Nginx, ý nghĩa do parser và directive Nginx quyết định.

Không phải mọi tham số trong mọi directive đều hỗ trợ biến. Chẳng hạn, một số directive nhận tên file/giá trị tĩnh lúc đọc cấu hình, trong khi `return`, `proxy_set_header` hay `log_format` cho phép biểu thức chứa biến. Cần kiểm tra tài liệu của directive cụ thể trước khi đưa biến vào.

| Loại giá trị | Ví dụ | Ý nghĩa |
|---|---|---|
| Cấu hình cố định | `listen 8080;`, `worker_processes auto;` | Được thiết lập khi đọc/tải cấu hình |
| Biến core có sẵn | `$host`, `$request_method`, `$uri` | Lấy dữ liệu hoặc trạng thái từ request |
| Biến module có sẵn | `$upstream_status`, `$proxy_add_x_forwarded_for` | Do module proxy/upstream hoặc module khác cung cấp |
| Biến tạo bằng `set` | `$route_label` | Giá trị được gán khi chỉ thị rewrite tương ứng thực thi |
| Biến tạo bằng `map` | `$plan_class` | Quy tắc ánh xạ được nạp trước, giá trị thường tính khi tham chiếu |

Các biến HTTP thường có **phạm vi theo request**. Việc request A tính ra `premium` không làm request B tự có cùng giá trị. Biến cũng không tạo cơ chế lưu trạng thái session bền vững giữa các client.

## 3. Các nhóm biến có sẵn quan trọng

### 3.1. Phương thức, đường dẫn và query string

| Biến | Ý nghĩa | Ví dụ |
|---|---|---|
| `$request_method` | Phương thức HTTP | `GET` hoặc `POST` |
| `$request_uri` | URI ban đầu client gửi, thường có cả query string | `/items?page=2` |
| `$uri` | URI hiện tại đã chuẩn hóa, không gồm query; có thể thay đổi trong quá trình xử lý | `/items` |
| `$document_uri` | Bí danh của `$uri` | `/items` |
| `$args` và `$query_string` | Phần query string hiện tại, không có ký tự `?` | `page=2&sort=asc` |
| `$arg_page` | Giá trị tham số `page` trong query | `2` |
| `$is_args` | `?` khi có tham số query, hoặc rỗng | `?` |
| `$request` | Dòng request ban đầu | `GET /items?page=2 HTTP/1.1` |
| `$request_length` | Kích thước request Nginx ghi nhận, tính bằng byte | Một số nguyên |

Với request:

```http
GET /items?page=2&sort=asc HTTP/1.1
Host: shop.example.test

```

Khi chưa có rewrite/internal redirect thay URI:

```text
$request_method = GET
$request_uri    = /items?page=2&sort=asc
$uri            = /items
$args           = page=2&sort=asc
$arg_page       = 2
$is_args        = ?
```

**Lưu ý:** `$arg_page` chỉ đọc tham số query. Nó không tự phân tích dữ liệu JSON trong body POST. Ngoài ra, `$args` có thể được cập nhật trong lúc xử lý nếu cấu hình rewrite thay query; `$request_uri` giữ URI gốc.

### 3.2. Host, địa chỉ và giao thức

| Biến | Nội dung |
|---|---|
| `$host` | Tên host Nginx xác định từ request line, header `Host` hoặc server name theo thứ tự ưu tiên |
| `$http_host` | Header `Host` mà client đã gửi, thường còn gồm cổng nếu có |
| `$server_name` | Tên của virtual server đang nhận request |
| `$server_port` | Cổng cục bộ server nhận kết nối |
| `$server_addr` | Địa chỉ IP cục bộ nơi request được tiếp nhận |
| `$scheme` | Giao thức Nginx quan sát tại điểm vào, thường là `http` hoặc `https` |
| `$https` | `on` khi kết nối với Nginx dùng TLS, nếu không là chuỗi rỗng |
| `$remote_addr` | IP của phía client theo Nginx, có thể được điều chỉnh bởi Real IP module khi cấu hình đúng |
| `$remote_port` | Cổng TCP phía client |

Ví dụ client gửi:

```http
GET / HTTP/1.1
Host: example.test:8080

```

Kết quả điển hình:

```text
$http_host = example.test:8080
$host      = example.test
```

`$http_host` có thể giữ cổng; `$host` thường là hostname không có cổng, và Nginx có cơ chế fallback khi thiếu Host. Hai biến này **không phải bằng chứng xác thực tên miền**. Client có thể tự gửi header Host. Nếu dùng chúng để tạo URL chuyển hướng hoặc chọn backend, phải có chính sách kiểm tra tên miền hợp lệ.

Với reverse proxy đứng sau load balancer kết thúc TLS, kết nối **load balancer → Nginx** có thể là HTTP, khiến `$scheme` tại Nginx bằng `http` dù người dùng ở Internet truy cập HTTPS. Muốn ứng dụng xác định giao thức bên ngoài cần cấu hình chuỗi proxy và header tin cậy nhất quán.

### 3.3. Truy cập header và cookie

Các biến có mẫu tên phổ biến:

| Mẫu | Ví dụ | Nguồn |
|---|---|---|
| `$http_<header>` | `$http_user_agent`, `$http_x_trace_id` | HTTP request header |
| `$cookie_<name>` | `$cookie_session_id` | Cookie theo tên |
| `$arg_<name>` | `$arg_plan`, `$arg_page` | Query string |
| `$sent_http_<header>` | `$sent_http_content_type` | Header response gửi tới client |
| `$upstream_http_<header>` | `$upstream_http_content_type` | Header nhận từ upstream |

Trong tên biến header, dấu gạch nối thường được biểu diễn bằng dấu gạch dưới. Ví dụ `X-Trace-Id: abc123` tương ứng với `$http_x_trace_id`.

Header, cookie và query là **dữ liệu client kiểm soát được**. Không đưa một giá trị như `$http_x_admin` hoặc `$arg_role` trực tiếp vào điều kiện cấp quyền. Riêng `X-Forwarded-For` có thể do client giả mạo nếu lớp proxy không xác lập ranh giới tin cậy.

### 3.4. Response, upstream và thời gian

| Biến | Ý nghĩa | Ngữ cảnh hữu ích |
|---|---|---|
| `$status` | HTTP status trả cho client | Access log |
| `$body_bytes_sent` | Số byte response body gửi đi | Lưu lượng |
| `$bytes_sent` | Tổng byte response đã gửi | Lưu lượng |
| `$request_time` | Thời gian xử lý request theo cơ chế log của Nginx | Độ trễ |
| `$upstream_addr` | Backend được liên hệ | Reverse proxy |
| `$upstream_status` | Trạng thái liên quan response từ backend | Điều tra 502/504 |
| `$upstream_connect_time` | Thời gian kết nối tới upstream | Độ trễ kết nối |
| `$upstream_response_time` | Thời gian phản hồi từ upstream | Độ trễ backend |

Các biến `$upstream_*` có ý nghĩa khi Nginx thực sự liên hệ upstream. Nếu request được `return` ngay tại Nginx thì chúng thường rỗng. Nếu có retry qua nhiều backend, giá trị có thể gồm nhiều thành phần.

Không thể dùng `$upstream_status` ở đầu request để dự đoán trước backend sẽ phản hồi mã nào: backend chưa được gọi ở thời điểm đó. Nhóm biến này thường phù hợp khi phân tích **sau khi request xử lý**.

## 4. Tạo biến bằng `set`

Directive `set` thuộc HTTP rewrite module và gán giá trị cho biến trong quá trình request đang được xử lý.

Cú pháp:

```nginx
set $name value;
```

Ví dụ:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /hello {
        set $message "hello-from-nginx";
        default_type text/plain;
        return 200 "message=$message\n";
    }
}
```

Kiểm tra trên máy cài Nginx sau khi nạp cấu hình:

```bash
curl -i -H 'Host: vars.test' http://127.0.0.1:8080/hello
```

Khi đúng virtual host/location, body là `message=hello-from-nginx` kèm dòng mới.

Có thể đặt `set` trong `server`, `location` và những ngữ cảnh rewrite `if` được hỗ trợ. Thứ tự thực thi các chỉ thị của **rewrite module** có thể có ý nghĩa, nhưng không nên suy rằng **mọi directive của mọi module** đều chạy từ dòng trên xuống dòng dưới trong file cấu hình.

Ví dụ ghép giá trị từ biến có sẵn:

```nginx
location = /client {
    set $label "peer-$remote_addr";
    default_type text/plain;
    return 200 "$label\n";
}
```

`set` thích hợp khi cần một phép gán đơn giản trong nhánh xử lý request. Khi cần phân loại nhiều giá trị theo quy tắc, `map` thường ngắn gọn, rõ ràng và dễ kiểm tra hơn một chuỗi điều kiện `if`.

**Không nhầm `set` với khai báo biến global:** gán `$message` trong request A không làm request B thừa hưởng kết quả. Cũng không nên coi `set` là lệnh lấy biến môi trường của hệ điều hành.

## 5. Tạo biến bằng `map`

`map` định nghĩa một biến đầu ra qua bảng ánh xạ từ biến đầu vào. Directive `map` nằm trong ngữ cảnh `http`.

```nginx
# Trong http:
map $arg_plan $plan_class {
    default    standard;
    pro        premium;
    enterprise premium;
}
```

Đây là quy tắc:

- Nếu query có `plan=pro` → `$plan_class` là `premium`.
- Nếu query có `plan=enterprise` → `premium`.
- Với giá trị khác hoặc thiếu `plan` → `standard`.

Dùng biến trong server:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /plan {
        default_type text/plain;
        return 200 "plan=$arg_plan; class=$plan_class\n";
    }
}
```

Thử:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/plan?plan=pro'
```

Khi xử lý request, body cho biết `plan=pro; class=premium`.

### 5.1. Ánh xạ theo chuỗi và regex

Ngoài so khớp chuỗi, `map` có thể dùng biểu thức chính quy: `~` để phân biệt chữ hoa/chữ thường, `~*` để bỏ phân biệt.

```nginx
map $http_user_agent $client_family {
    default   other;
    ~*curl    command_line;
    ~*mozilla browser_like;
}
```

Đây chỉ là cách phân loại chuỗi **User-Agent do client tự cung cấp**, không phải cách xác thực loại trình duyệt thật sự. Nếu nhiều regex cùng khớp, Nginx dùng regex khớp đầu tiên theo thứ tự khai báo sau khi xét các nhóm luật ưu tiên khác. Các loại ánh xạ hostname và wildcard có thêm quy tắc ưu tiên riêng khi dùng `hostnames`.

`default` là phương án khi không có giá trị khớp; cần thiết kế cẩn thận. Ví dụ:

```nginx
map $arg_debug $debug_label {
    default "";
    "1"     "enabled";
}
```

Khi client không gửi `debug=1`, biến `$debug_label` rỗng; muốn dùng nó trong header hoặc log cần hiểu cách directive xử lý chuỗi rỗng.

### 5.2. Lazy evaluation: map được tính khi có nơi đọc

Đây là khác biệt quan trọng giữa **khai báo** và **đánh giá**:

1. Lúc Nginx khởi động/reload, parser đọc `map` và chuẩn bị bảng luật.
2. Khi request tới, sự tồn tại của một `map` **không tự động** làm mọi request phải tính biến đầu ra.
3. Khi một directive sử dụng `$plan_class`, Nginx mới tra nguồn `$arg_plan` và chọn nhánh.
4. Mặc định, kết quả của biến map thường được **lưu (cache) trong phạm vi request** sau lần đánh giá đầu tiên.

Nhờ cơ chế này, có nhiều bảng `map` trong file cấu hình không có nghĩa mọi request đều đi qua tất cả các bảng đó. Những map không được tham chiếu ở đường đi của request không cần thiết phải được đánh giá.

Ví dụ biến map chỉ xuất hiện trong `access_log` có thể chỉ được đọc ở giai đoạn ghi log. Nếu được dùng trong `proxy_set_header`, nó có thể được đọc sớm hơn lúc gửi request tới backend. **Vị trí sử dụng quyết định thời điểm đọc**.

### 5.3. Khi nào cần `volatile`?

Khi **nguồn map có thể thay đổi trong cùng một request**, cache của kết quả map có thể khiến lần đọc sau vẫn trả kết quả tính ở lần đọc trước.

Nginx hỗ trợ đánh dấu biến map không cache được bằng `volatile` trên các phiên bản có hỗ trợ tính năng này:

```nginx
map $uri $route_group {
    volatile;
    default  general;
    ~^/api/ api;
}
```

Ví dụ, nếu `$uri` thay đổi do internal redirect, đọc lại `$route_group` khi bật `volatile` sẽ tính dựa trên `$uri` tại lần đọc mới. Nếu không bật, kết quả map đã được tính trước đó thường được dùng lại.

`volatile` không phải giải pháp tăng tốc: nó có thể buộc tra lại thay vì sử dụng cache. Chỉ bật khi có lý do cụ thể để giá trị cần phản ánh biến nguồn mới trong một request. Nó cũng **không** tự thay đổi response header đã gửi hoặc buộc Nginx chạy lại các directive đã xử lý.

## 6. Biến qua `geo` và module mở rộng

`geo` có thể định nghĩa biến từ địa chỉ IP:

```nginx
# Trong http:
geo $network_hint {
    default      external;
    127.0.0.1/32 loopback;
    10.0.0.0/8   private_net;
}
```

Giá trị `$network_hint` phụ thuộc địa chỉ mà Nginx coi là IP client. Khi Nginx nằm sau reverse proxy hoặc load balancer khác, IP đó có thể là IP proxy, trừ khi cấu hình Real IP và danh sách proxy tin cậy đúng cách.

Phân loại theo IP có ích trong ghi log và phân tích, nhưng không nên dùng riêng nó như bằng chứng xác thực người dùng. Các module khác như split clients hoặc module bên thứ ba cũng có thể cung cấp biến; cần đọc ngữ nghĩa của từng module vì không phải biến nào cũng có cùng quy tắc cache và thời điểm đánh giá.

## 7. Thời điểm biến được đánh giá trong vòng đời request

Mô hình đơn giản sau giúp liên hệ biến với các bước xử lý:

```text
Khởi động / reload Nginx
        │
        └── Nạp cấu hình, tạo map rule, thiết lập server và socket
                              │
                         HTTP request
                              │
                    Nhận request line/header
                              │
                    Chọn virtual server
                              │
                  Server rewrite / tìm location
                              │
                  Location rewrite / access
                              │
                       Content handler
                  (return, static, proxy_pass)
                              │
                    Upstream I/O (nếu có)
                              │
                    Gửi response cho client
                              │
                       Ghi access log
```

Đây là sơ đồ **khái niệm**, không phản ánh toàn bộ các phase nội bộ hay thứ tự thực thi tuyệt đối. Nginx có thể quay lại khâu tìm `location` do `rewrite` và thực hiện internal redirect; các module có thể chạy handler ở những giai đoạn khác nhau.

| Loại biến | Thời điểm giá trị có ý nghĩa |
|---|---|
| `$request_method`, `$request_uri`, `$http_*` | Khi Nginx đã nhận và phân tích thông tin request tương ứng |
| `$uri` | URI hiện tại khi đọc; có thể đổi qua rewrite/internal redirect |
| Biến tạo bằng `set` | Khi lệnh gán của rewrite module được thực thi |
| Biến tạo bằng `map` | Khi được tham chiếu, thường cache kết quả lần đầu |
| `$upstream_addr`, `$upstream_status` | Khi đã có hoạt động với backend tương ứng |
| `$status`, `$request_time` | Có ý nghĩa để xem kết quả response, nhất là khi ghi log |

### 7.1. Ví dụ `$uri` thay đổi, `$request_uri` không đổi

```nginx
server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /old {
        rewrite ^ /new last;
    }

    location = /new {
        default_type text/plain;
        return 200 "uri=$uri\nrequest_uri=$request_uri\nargs=$args\n";
    }
}
```

Gửi:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/old?x=1'
```

Body kỳ vọng:

```text
uri=/new
request_uri=/old?x=1
args=x=1
```

Cờ `last` ở `rewrite` khiến Nginx tìm location mới cho đường dẫn `/new`. `$uri` phản ánh URI hiện tại, trong khi `$request_uri` giữ yêu cầu gốc. Query `x=1` được giữ trong ví dụ vì rewrite không thay đổi phần query.

Nếu bạn ghi log chỉ `$uri`, có thể không biết client đã gọi `/old`. Nếu chỉ ghi `$request_uri`, bạn có thể không biết request đã được rewrite sang đích nào.

### 7.2. Lần đọc đầu và kết quả map đã cache

Giả sử `map` lấy đầu vào là `$uri`. Nếu một directive đọc biến kết quả **trước** internal redirect, map có thể cache kết quả được tính từ URI cũ. Sau khi `$uri` thay đổi, lần đọc biến map ở chặng sau vẫn có thể nhận kết quả trước đó.

Muốn phân tích một trường hợp như vậy, hãy xác định:

1. Biến nguồn hiện tại là gì, và liệu nó có thay đổi qua rewrite?
2. Biến map đã được tham chiếu ở bước nào đầu tiên?
3. Map đang sử dụng cache mặc định hay `volatile`?
4. Biến map được đọc lại trong nội dung, header hay access log?

Vì vậy, không thể khẳng định một map theo `$uri` **luôn** phản ánh URI gốc hoặc **luôn** phản ánh URI cuối cùng: còn phụ thuộc thời điểm đọc đầu tiên.

### 7.3. `set` và thứ tự chỉ thị

`set` là thao tác gán khi code của rewrite module chạy. Trong một nhánh xử lý khác hoặc sau internal redirect, code rewrite có thể được thực thi theo đường khác. `map` chỉ cần được định nghĩa, còn việc lấy giá trị thường xảy ra tại nơi tham chiếu.

Nếu chuyển cấu hình từ nhiều `set` sang `map`, kết quả có thể thay đổi khi có rewrite phức tạp vì **thời điểm đánh giá** không còn như trước. Không giả định rằng hai cách tạo biến tương đương trong mọi trường hợp.

## 8. Ví dụ thực hành hoàn chỉnh

Giả sử Nginx đã được cài trên Linux. Hai khối `map` và `server` dưới đây cần đặt **bên trong ngữ cảnh http** của cấu hình. Ở nhiều bản phân phối, file trong `/etc/nginx/conf.d/` đã được include từ `http`, nên không được tự lồng thêm một khối `http` thứ hai.

```nginx
map $arg_plan $plan_class {
    default    standard;
    pro        premium;
    enterprise premium;
}

server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /inspect {
        set $source_label "via-set";

        default_type text/plain;
        add_header X-Plan-Class $plan_class always;

        return 200 "method=$request_method\nhost=$host\nhttp_host=$http_host\nuri=$uri\nrequest_uri=$request_uri\nargs=$args\nplan=$arg_plan\nclass=$plan_class\nsource=$source_label\n";
    }

    location / {
        return 404;
    }
}
```

Phần `map` chạy theo cơ chế tra cứu giá trị, phần `set` gán nhãn trong location. Cấu hình phục vụ thử nghiệm cục bộ trên `127.0.0.1:8080`.

Kiểm tra và reload:

```bash
sudo nginx -t
sudo nginx -s reload

sudo ss -ltnp | grep ':8080'
```

Chỉ reload khi `nginx -t` thành công, và bảo đảm cổng 8080 chưa bị dịch vụ khác chiếm. Gửi yêu cầu:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=pro&ref=demo'
```

Body mong đợi:

```text
method=GET
host=vars.test
http_host=vars.test
uri=/inspect
request_uri=/inspect?plan=pro&ref=demo
args=plan=pro&ref=demo
plan=pro
class=premium
source=via-set
```

Response có thể kèm header `X-Plan-Class: premium`. Các header hệ thống, thời gian và content length phụ thuộc bản cài đặt.

Thử thêm:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=unknown'

curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect'
```

Với cả hai request, `class=standard` theo nhánh `default`. Ở request không có query, `$args` và `$arg_plan` có thể rỗng.

**Quan sát thời điểm đánh giá:** bảng `map` được nạp lúc khởi động/reload, nhưng `$plan_class` được tính khi `add_header` hoặc `return` cần giá trị. `set $source_label` chạy ở rewrite phase của request tới `/inspect`. Kết quả chỉ thuộc request hiện tại.

Đây là endpoint debug, không nên công khai những biến chứa session cookie, token, thông tin cá nhân hoặc dữ liệu nhạy cảm.

## 9. Ứng dụng trong reverse proxy, WebSocket và logging

### 9.1. Các biến thường dùng khi gửi request đến backend

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Ở đây, `$host` và `$scheme` mô tả request tại Nginx; `$remote_addr` là địa chỉ client mà Nginx biết; `$proxy_add_x_forwarded_for` nối thông tin X-Forwarded-For sẵn có với `$remote_addr`.

Các header này **không tự động đáng tin cậy** nếu client hoặc proxy không được kiểm soát. Backend chỉ nên sử dụng chúng theo chuỗi proxy tin cậy đã định nghĩa. Khi Nginx ở sau một TLS terminator khác, `X-Forwarded-Proto $scheme` có thể nói `http` dù kết nối ngoài cùng là HTTPS; cần chính sách truyền giao thức gốc nhất quán.

### 9.2. `map` điều khiển header WebSocket

Mẫu thường gặp trong Nginx reverse proxy cho WebSocket:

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
}
```

Nếu request có header `Upgrade`, biến `$connection_upgrade` nhận `upgrade`; nếu không có thì nhận `close`. Nginx vẫn cần backend hỗ trợ WebSocket và cấu hình timeout hợp lý. Đây là ví dụ map có thể thay cho nhiều nhánh điều kiện trong location.

### 9.3. Đánh giá biến trong access log

Đặt trong `http`:

```nginx
log_format proxy_diag
    '$remote_addr "$request" status=$status '
    'host="$host" uri="$uri" request_uri="$request_uri" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'rt=$request_time urt="$upstream_response_time"';
```

Bật trong `server`:

```nginx
access_log /var/log/nginx/proxy_diag.log proxy_diag;
```

Đường dẫn và quyền ghi log tùy môi trường. Các biến như `$status`, `$request_time`, `$upstream_addr` và `$upstream_response_time` thường hữu ích tại **giai đoạn log** khi đã có kết quả xử lý.

Ví dụ minh họa:

```text
192.0.2.15 "GET /api/orders HTTP/1.1" status=200 host="shop.example.test" uri="/api/orders" request_uri="/api/orders" upstream="10.0.0.21:8080" upstream_status="200" rt=0.125 urt="0.121"
```

Các IP minh họa thuộc dải dành cho tài liệu. Nếu Nginx thử nhiều upstream, trường địa chỉ/trạng thái có thể chứa nhiều giá trị. Nếu request được trả ngay bằng `return` thì không có backend liên hệ, trường upstream có thể rỗng.

## 10. Những lỗi thường gặp

| Lỗi hoặc hiểu lầm | Điều thực tế cần nhớ |
|---|---|
| Coi `$uri` và `$request_uri` là một | `$uri` là URI hiện tại; `$request_uri` giữ URI gốc bao gồm query |
| Coi `$host` và `$http_host` như nhau | Header Host thô có thể chứa cổng; `$host` dùng quy tắc riêng |
| Cho rằng `map` tính lại mỗi khi biến nguồn đổi | Kết quả map thường cache từ lần đọc đầu; cân nhắc `volatile` nếu thật sự cần |
| Cho rằng `set` chạy lúc Nginx nạp cấu hình | Phép gán thuộc xử lý request của rewrite module |
| Dùng `$upstream_status` để quyết định route ban đầu | Ở đầu request chưa có kết quả từ backend |
| Dùng `$http_x_forwarded_for` làm IP tin cậy tuyệt đối | Client có thể tự gửi header; cần proxy trust/Real IP đúng |
| Coi `$scheme` luôn là giao thức mà người dùng bên ngoài dùng | TLS có thể đã được kết thúc ở một proxy phía trước |
| Cho rằng biến được chia sẻ giữa client | Biến HTTP thường có trạng thái theo từng request |
| Dùng query/header làm địa chỉ `proxy_pass` tùy ý | Có nguy cơ kết nối đến đích không mong muốn và khó kiểm soát |
| Tưởng biến môi trường là biến Nginx | File config không phải shell; cần xử lý template/environment riêng |

### 10.1. Cảnh giác với proxy đích động

Không sử dụng giá trị do client tùy ý gửi làm đích proxy, chẳng hạn mô hình ý tưởng:

```nginx
# Không dùng cho đầu vào không được kiểm soát:
# proxy_pass http://$arg_target;
```

Nếu client điều khiển đích, reverse proxy có thể bị lạm dụng để yêu cầu tài nguyên nội bộ hoặc đích ngoài ý muốn. Nên dùng danh sách đích cho phép, upstream rõ ràng và kiểm tra quyền. `proxy_pass` chứa biến còn có quy tắc phân giải tên và xử lý URI khác một số cấu hình cố định; cần kiểm chứng cẩn thận khi thay đổi.

### 10.2. Nhầm biến Nginx với biến môi trường

Lệnh `env` của Nginx dùng để giữ biến môi trường nhất định cho tiến trình/module, **không tự tạo biến HTTP Nginx cùng tên**. Nếu triển khai bằng template và công cụ như `envsubst`, đó là bước **sinh file cấu hình trước khi Nginx đọc**, khác hẳn đánh giá `$host` hay `$arg_plan` khi request đi qua.

## 11. Debug giá trị biến không đúng

**Bước 1 — Xác nhận đầu vào thật sự.** Dùng `curl -v` để quan sát URL, Host và header:

```bash
curl -v -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=pro&ref=demo'
```

**Bước 2 — Xem cấu hình được nạp.** Kiểm tra `nginx -t` và `nginx -T`; tìm đúng `server`, `location`, `map`, `set`, `rewrite` và vị trí dùng biến:

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -T` có thể in nhiều dữ liệu cấu hình, cần đọc ở môi trường có quyền phù hợp.

**Bước 3 — Log đầu vào và đầu ra đồng thời.** Với `map $arg_plan $plan_class`, log cả `$arg_plan` và `$plan_class`. Với rewrite, log cả `$uri` và `$request_uri`. Với backend, bổ sung `$upstream_addr` và `$upstream_status` khi ghi log.

**Bước 4 — Xác định lần đọc đầu.** Biến được sử dụng trong `return`, `add_header`, `proxy_set_header` hay access log? Có rewrite/internal redirect giữa các lần đọc không? Map đang cache mặc định hay có `volatile`? `set` có chạy trong đường đi của request không?

**Bước 5 — Phân biệt lỗi Nginx và backend.** Nếu biến request đúng nhưng `502`/`504`, cần kiểm tra backend, địa chỉ/cổng, giao thức, timeout và error log; không tự kết luận do biến.

| Hiện tượng | Kiểm tra |
|---|---|
| `$arg_plan` rỗng | URL có tham số `plan` hay không |
| `$http_host` không như mong đợi | Header `Host` và cổng |
| `$uri` khác đầu vào | Rewrite, `try_files`, internal redirect |
| Map giữ kết quả cũ | Lần đọc đầu, cache map và `volatile` |
| `$upstream_addr` rỗng | Có thực sự gọi upstream không |
| `$scheme` là `http` nhưng Internet dùng HTTPS | Có proxy kết thúc TLS trước Nginx không |
| Header tự định nghĩa thiếu | Biến rỗng, ngữ cảnh `add_header`, `always`, kế thừa cấu hình |
| Cấu hình chứa `$VAR` không được nhận | Biến Nginx khác biến môi trường; nơi dựng template |

## 12. Bài tập và câu hỏi kiểm tra

### Bài tập A — Đọc giá trị request

Với request:

```http
GET /products?plan=pro&page=3 HTTP/1.1
Host: store.example.test:8080
X-Trace-Id: abc-123

```

Dự đoán các giá trị trước rewrite:

```text
$request_method  = GET
$uri             = /products
$request_uri     = /products?plan=pro&page=3
$args            = plan=pro&page=3
$arg_plan        = pro
$http_host       = store.example.test:8080
$http_x_trace_id = abc-123
```

### Bài tập B — Chọn `set` hay `map`

Bạn cần trả `premium` khi `plan=pro` hoặc `plan=enterprise`, còn lại là `standard`. Giá trị phải dùng được trong response header và log.

**Giải thích:** dùng `map $arg_plan $plan_class` để khai báo quy tắc trong `http`; đọc `$plan_class` tại các directive hỗ trợ biến. `set` không cần thiết cho bảng phân loại đơn giản này.

### Bài tập C — Phân biệt hai URI

Request gốc `/old?x=1` được rewrite sang `/new` bằng `last` và giữ query. Cuối request, biến nào ghi lại URL gốc?

**Giải thích:** `$request_uri` lưu `/old?x=1`; `$uri` phản ánh `/new`; `$args` là `x=1` trong ví dụ. Nếu map theo `$uri`, phải xét thời điểm đánh giá và cache.

### Bài tập D — Kiểm tra header sau map

Với cấu hình ở mục 8, gửi:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=enterprise'
```

**Đáp án:** header `X-Plan-Class` và dòng `class=...` trong body có giá trị `premium` theo bảng map.

### Bài tập E — Header X-Forwarded-For giả

Client tự gửi `X-Forwarded-For: 10.0.0.1` rồi yêu cầu truy cập chức năng chỉ dành cho mạng nội bộ. Tại sao không nên cấp quyền chỉ vì giá trị header này?

**Giải thích:** header do client kiểm soát, có thể giả mạo. Chỉ sử dụng dữ liệu IP đã được xử lý theo chuỗi proxy đáng tin cậy và chính sách xác thực/phân quyền phù hợp.

### Bài tập F — Phân biệt thời điểm

Một map dựa trên `$uri` đã được tham chiếu trước khi internal redirect thay `$uri`. Lần tham chiếu sau có chắc phản ánh URI mới không?

**Đáp án:** không chắc. Kết quả map thường được cache trong request. Nếu phải phản ánh nguồn mới sau redirect, cần phân tích luồng và cân nhắc `volatile`.

## 13. Điều cần ghi nhớ

- Biến có sẵn phản ánh dữ liệu request, connection, header, response hoặc upstream, **không phải tất cả đều sẵn sàng cùng lúc**.
- `set` gán giá trị khi rewrite module thực thi xử lý request; `map` định nghĩa ánh xạ và thường **được tính lúc tham chiếu**, kết quả có thể được cache.
- `$uri` có thể đổi sau rewrite, `$request_uri` giữ URI gốc; nhóm biến upstream thường hữu ích lúc ghi log sau khi backend xử lý.
- Khi debug, cần nắm **nguồn giá trị, thời điểm đọc và cách cache**. Luôn kiểm chứng bằng `curl`, `nginx -t` và logging có kiểm soát.
- Header, cookie và query do client gửi không nên được coi là dữ liệu đáng tin để xác thực hoặc chọn đích proxy ngoài danh sách cho phép.

Hiểu rõ biến đến từ đâu, lúc nào được đánh giá và liệu kết quả có được giữ lại trong request sẽ giúp bạn đọc và viết cấu hình Nginx chính xác hơn khi triển khai virtual host, reverse proxy, cache, TLS, WebSocket và các tính năng nâng cao.
