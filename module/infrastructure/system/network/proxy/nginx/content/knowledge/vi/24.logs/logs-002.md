# Thiết kế log_format chứa trường cần thiết cho vận hành

Khi Nginx phục vụ website hoặc đứng trước nhiều backend, access log là một trong những nguồn dữ liệu quan trọng nhất để trả lời các câu hỏi vận hành: request đi vào virtual host nào, client nhận status gì, Nginx mất bao lâu để trả response, backend nào đã xử lý request, cache có được sử dụng không và request có bị giới hạn hay không.

Một log format tốt phải giúp điều tra sự cố mà vẫn dễ đọc, dễ phân tích bằng công cụ và không thu thập dữ liệu nhạy cảm không cần thiết. Ghi quá ít trường khiến không đủ dữ kiện để khoanh vùng; ghi mọi header và URL đầy đủ có thể làm log phình lớn, khó phân tích và vô tình lưu token, cookie hoặc thông tin cá nhân.

Bài học này hướng dẫn cách chọn trường, tổ chức log format dạng văn bản hoặc JSON, liên kết request giữa Nginx và backend, đọc các chỉ số upstream, cache, TLS và rate limit, đồng thời quản lý quyền truy cập và vòng đời log.

## 1. Access log giúp trả lời câu hỏi nào?

Access log ghi lại thông tin của từng HTTP request mà Nginx xử lý. Khi thiết kế format, hãy bắt đầu từ các câu hỏi cần trả lời trong vận hành:

| Câu hỏi | Nhóm trường cần có |
|---|---|
| Request đến từ đâu và vào website nào? | Client address, host, server name, scheme |
| Người dùng yêu cầu tài nguyên nào? | Method, URI đã chuẩn hóa, HTTP version |
| Request kết thúc ra sao? | Status, số byte gửi, request completion |
| Nginx mất bao lâu để phục vụ? | Request time |
| Backend nào đã được gọi và phản hồi thế nào? | Upstream address, status và các mốc thời gian |
| Request được trả từ cache hay backend? | Upstream cache status |
| Kết nối HTTPS dùng cấu hình nào? | TLS protocol, cipher, session reuse |
| Request có bị giới hạn không? | Limit request status, limit connection status |
| Các log của Nginx và backend có cùng một mã tham chiếu không? | Request ID được chuyển tiếp tới upstream |

Không phải mọi ứng dụng đều cần toàn bộ trường trên. Ví dụ, một máy chủ chỉ phục vụ file tĩnh có thể không cần các trường upstream; một máy chủ không kết thúc TLS có thể không có thông tin TLS của kết nối phía client. Hãy chọn format theo vai trò thực tế của Nginx.

## 2. Phân biệt access log và error log

Nginx có hai loại log chính với mục đích khác nhau:

- **Access log** ghi kết quả của request: client, URI, status, byte gửi, thời gian và thông tin upstream. Format được định nghĩa bằng directive **log_format** và gắn với file bằng **access_log**.
- **Error log** ghi sự kiện và lỗi trong quá trình Nginx hoạt động: lỗi kết nối upstream, timeout, lỗi cấu hình, quyền truy cập file, lỗi TLS và các thông báo chẩn đoán khác. Mức chi tiết được điều khiển bằng **error_log**.

Ví dụ:

~~~nginx
http {
    error_log /var/log/nginx/error.log warn;
}
~~~

Các mức log phổ biến, từ ít nghiêm trọng đến nghiêm trọng hơn, gồm **debug**, **info**, **notice**, **warn**, **error**, **crit**, **alert** và **emerg**. Mức được chọn sẽ ghi các thông báo ở mức đó và nghiêm trọng hơn. Mức debug cần Nginx được build với hỗ trợ debug; không nên bật rộng trên hệ thống tải cao nếu chưa đánh giá dung lượng và chi phí ghi log.

Access log không thay thế error log. Ví dụ, status 502 trong access log cho biết client nhận lỗi gateway, còn error log thường có thêm nguyên nhân như kết nối upstream bị từ chối hoặc upstream đóng kết nối sớm. Khi điều tra, hãy đối chiếu hai loại log theo thời gian và request ID nếu có.

## 3. Chọn các trường cần thiết

### 3.1. Nhận diện client và virtual host

Các biến thường dùng:

| Biến | Nội dung | Khi nào hữu ích |
|---|---|---|
| **$remote_addr** | Địa chỉ client mà Nginx đang nhận diện | Phân tích nguồn request, giới hạn lưu lượng và điều tra truy cập |
| **$host** | Host được Nginx xác định từ request | Phân biệt hostname mà client yêu cầu |
| **$server_name** | Tên server block đang xử lý request | Xác định virtual host được chọn |
| **$scheme** | Scheme của request tại Nginx, thường là http hoặc https | Phân biệt kết nối tại lớp Nginx |
| **$server_protocol** | Phiên bản giao thức HTTP của request | Điều tra khác biệt giữa HTTP/1.1, HTTP/2 hoặc giao thức khác |
| **$remote_user** | Người dùng nếu request đã được xác thực bằng cơ chế hỗ trợ | Chỉ ghi khi có nhu cầu và chính sách bảo vệ dữ liệu phù hợp |

Nếu Nginx đứng sau load balancer hoặc CDN, **$remote_addr** có thể là địa chỉ proxy trung gian. Chỉ dùng module Real IP với danh sách địa chỉ proxy đáng tin cậy và header được thống nhất. Không lấy trực tiếp X-Forwarded-For do client gửi làm địa chỉ chuẩn, vì client có thể tự giả mạo header này.

Ví dụ cấu hình Real IP chỉ nên tin một mạng proxy đã được xác minh:

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

Dải 192.0.2.0/24 là dải dành cho tài liệu minh họa; thay bằng CIDR thật của load balancer hoặc CDN. Sau khi cấu hình đúng, **$remote_addr** phản ánh địa chỉ client đã được Nginx xác định theo chuỗi proxy tin cậy. Nếu cần lưu cả chuỗi proxy, có thể bổ sung trường X-Forwarded-For để điều tra, nhưng phải coi đó là dữ liệu header đầu vào và hiểu rõ thứ tự các proxy.

### 3.2. Nhận diện request

| Biến | Nội dung | Lưu ý |
|---|---|---|
| **$request_method** | Method như GET, POST, PUT hoặc DELETE | Hữu ích để nhóm hành vi API |
| **$uri** | URI hiện tại đã chuẩn hóa, không gồm query string | Có thể thay đổi khi rewrite hoặc internal redirect |
| **$request_uri** | URI gốc của request, gồm query string | Có thể chứa token hoặc dữ liệu nhạy cảm |
| **$args** | Query string | Không nên ghi mặc định nếu có thể chứa thông tin bí mật |
| **$request_length** | Tổng kích thước request line, header và body đã đọc | Hữu ích khi điều tra request upload lớn |
| **$request** | Dòng request đầy đủ, gồm method, URI và protocol | Có thể ghi cả query string; cần cân nhắc quyền riêng tư |

Trong log vận hành thông thường, **$request_method**, **$uri** và **$server_protocol** thường đủ để xác định endpoint mà không ghi query string. Nếu đang điều tra rewrite, có thể tạm bổ sung **$request_uri** trong một log format hạn chế quyền truy cập và thời gian lưu giữ.

Không ghi toàn bộ request body vào access log mặc định. Body có thể chứa mật khẩu, thông tin thanh toán, dữ liệu cá nhân hoặc nội dung bí mật của API.

### 3.3. Kết quả và dung lượng response

| Biến | Nội dung |
|---|---|
| **$status** | HTTP status code Nginx gửi cho client |
| **$body_bytes_sent** | Số byte body response đã gửi, không gồm response header |
| **$bytes_sent** | Tổng số byte gửi cho client, gồm cả response header |
| **$request_completion** | Giá trị OK khi request hoàn tất; rỗng nếu request chưa hoàn tất theo cách bình thường |

Một số status đáng chú ý:

- **2xx:** request được xử lý thành công ở tầng HTTP.
- **3xx:** redirect hoặc phản hồi chuyển hướng.
- **4xx:** request có vấn đề từ góc nhìn client hoặc bị chính sách từ chối, ví dụ 400, 401, 403, 404, 429.
- **5xx:** lỗi phía server hoặc gateway, ví dụ 500, 502, 503, 504.
- **499:** mã nội bộ thường thấy trong access log Nginx khi client đóng kết nối trước khi Nginx hoàn tất response; đây không phải status chuẩn mà client nhận từ Nginx.

Status 200 không luôn có nghĩa nghiệp vụ thành công. Với API, response có thể mang lỗi nghiệp vụ trong JSON; với gRPC, HTTP status có thể là 200 trong khi trạng thái RPC ở metadata/trailer thể hiện lỗi. Cần kết hợp log ứng dụng hoặc telemetry theo giao thức.

### 3.4. Thời gian xử lý request

Biến **$request_time** biểu thị thời gian từ khi Nginx đọc byte đầu tiên của request từ client đến khi ghi log sau khi đã gửi xong response. Giá trị được ghi theo giây với độ chính xác mili giây.

Ví dụ:

~~~nginx
log_format simple '$time_iso8601 $remote_addr '
                  '"$request_method $uri $server_protocol" '
                  'status=$status bytes=$body_bytes_sent '
                  'request_time=$request_time';
~~~

Request time có thể bao gồm thời gian Nginx đọc request từ client, chờ upstream, xử lý nội bộ và gửi response cho client. Với client tải chậm hoặc upload chậm, chỉ số này có thể cao dù backend xử lý nhanh. Vì vậy, không nên dùng riêng request time để kết luận backend chậm.

### 3.5. Thông tin upstream và cân bằng tải

Với reverse proxy, các trường upstream giúp xác định backend nào đã nhận request và mất bao lâu để phản hồi.

| Biến | Nội dung |
|---|---|
| **$upstream_addr** | Địa chỉ upstream được chọn |
| **$upstream_status** | Status code nhận từ upstream |
| **$upstream_connect_time** | Thời gian thiết lập kết nối tới upstream; với upstream HTTPS, thời gian này có thể bao gồm TLS handshake |
| **$upstream_header_time** | Thời gian nhận response header từ upstream |
| **$upstream_response_time** | Thời gian nhận response từ upstream |
| **$upstream_bytes_sent** | Số byte request gửi tới upstream |
| **$upstream_bytes_received** | Số byte response nhận từ upstream |

Các biến thời gian upstream giúp khoanh vùng:

- **Connect time cao:** kiểm tra mạng giữa Nginx và backend, tình trạng backend, giới hạn socket hoặc TLS handshake nếu upstream dùng HTTPS.
- **Header time cao:** backend mất nhiều thời gian trước khi trả header; kiểm tra hàng đợi, xử lý ứng dụng, DB và các dịch vụ phụ thuộc.
- **Response time cao:** kiểm tra thời gian backend truyền response, kích thước dữ liệu và tốc độ truyền giữa upstream với Nginx.
- **Request time cao nhưng upstream time thấp:** xem thời gian client gửi request, nhận response, buffering, kích thước response và đường truyền phía client.

Một request có thể được thử lại trên nhiều upstream. Khi đó, các biến upstream có thể chứa nhiều giá trị được phân tách bằng dấu phẩy hoặc dấu hai chấm theo cách Nginx biểu diễn các lần thử và nhóm upstream. Hãy lưu chúng dưới dạng chuỗi và không giả định luôn chỉ có một địa chỉ hoặc một con số.

Nếu không có upstream, các biến tương ứng có thể rỗng hoặc mang dấu gạch ngang tùy biến và ngữ cảnh. Công cụ phân tích log cần xử lý được những giá trị này.

### 3.6. Cache, TLS và các tính năng khác

Một log format phục vụ Nginx có cache có thể thêm:

- **$upstream_cache_status:** trạng thái cache như HIT, MISS, BYPASS, EXPIRED, STALE, UPDATING hoặc REVALIDATED. Giá trị có thể rỗng nếu request không dùng cache.
- **$ssl_protocol:** phiên bản TLS của kết nối client tới Nginx.
- **$ssl_cipher:** cipher suite được dùng.
- **$ssl_session_reused:** cho biết TLS session có được tái sử dụng hay không.
- **$http_upgrade:** header Upgrade của request, hữu ích khi điều tra WebSocket.
- **$upstream_http_upgrade:** header Upgrade nhận từ upstream nếu có.
- **$connection** và **$connection_requests:** số nhận diện kết nối nội bộ và số request trên kết nối đó.

Thông tin TLS chỉ mô tả kết nối mà Nginx trực tiếp kết thúc. Nếu TLS được kết thúc tại CDN hoặc load balancer rồi mới chuyển HTTP tới Nginx, các biến SSL tại Nginx không phản ánh phiên TLS giữa trình duyệt và edge. Khi cần thông tin đó, phải lấy từ log của edge hoặc header do proxy tin cậy chuyển tiếp.

Với WebSocket, status 101 và các header Upgrade có thể giúp xác định handshake đã được nâng cấp. Request thường chỉ được ghi access log khi kết nối kết thúc; log này không ghi từng message trong phiên WebSocket.

Với gRPC, status HTTP và thời gian upstream vẫn hữu ích nhưng không phản ánh đầy đủ trạng thái RPC. Trạng thái gRPC thường nằm trong metadata hoặc trailer. Cần dùng instrumentation hoặc log ở ứng dụng gRPC để ghi nhận mã trạng thái RPC và thông tin method.

## 4. Thiết kế một log format JSON

JSON thuận tiện cho hệ thống thu thập log như Fluent Bit, Vector, Logstash hoặc nền tảng quản lý log tập trung. Mỗi request được ghi thành một dòng JSON, dễ parse và truy vấn theo field.

Directive **log_format** được khai báo trong context **http**. Ví dụ:

~~~nginx
http {
    log_format ops_json escape=json
        '{'
            '"time":"$time_iso8601",'
            '"request_id":"$request_id",'
            '"remote_addr":"$remote_addr",'
            '"host":"$host",'
            '"server_name":"$server_name",'
            '"scheme":"$scheme",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"protocol":"$server_protocol",'
            '"status":$status,'
            '"body_bytes_sent":$body_bytes_sent,'
            '"request_length":$request_length,'
            '"request_time":$request_time,'
            '"request_completion":"$request_completion",'
            '"connection":"$connection",'
            '"connection_requests":"$connection_requests",'
            '"upstream_addr":"$upstream_addr",'
            '"upstream_status":"$upstream_status",'
            '"upstream_connect_time":"$upstream_connect_time",'
            '"upstream_header_time":"$upstream_header_time",'
            '"upstream_response_time":"$upstream_response_time",'
            '"upstream_cache_status":"$upstream_cache_status",'
            '"ssl_protocol":"$ssl_protocol",'
            '"ssl_cipher":"$ssl_cipher",'
            '"ssl_session_reused":"$ssl_session_reused",'
            '"limit_req_status":"$limit_req_status",'
            '"limit_conn_status":"$limit_conn_status",'
            '"user_agent":"$http_user_agent"'
        '}';

    access_log /var/log/nginx/access.json ops_json;
}
~~~

Giải thích các quyết định trong format:

- **escape=json** giúp escape các ký tự đặc biệt trong biến để log vẫn là JSON hợp lệ. Tùy chọn này có từ Nginx 1.11.8; nếu dùng phiên bản cũ, cần nâng cấp hoặc thiết kế cách escape phù hợp.
- **$request_id** tạo mã nhận diện request tại Nginx; biến này có từ Nginx 1.11.0. Có thể dùng mã này để nối log proxy với log ứng dụng.
- **$uri** được chọn thay vì ghi toàn bộ **$request_uri** để tránh lưu query string có thể chứa token hoặc dữ liệu cá nhân.
- Các giá trị thời gian upstream được đặt trong chuỗi vì có thể chứa nhiều lần thử hoặc giá trị không có sẵn.
- Các trường số như status, body_bytes_sent và request_time được ghi không có dấu ngoặc kép để hệ thống phân tích có thể hiểu là số.
- Các trường TLS và cache có thể rỗng khi request không sử dụng tính năng tương ứng.
- Các biến trạng thái giới hạn lưu lượng cần phiên bản Nginx hỗ trợ và module tương ứng; nếu phiên bản cũ báo unknown variable, hãy bỏ trường chưa được hỗ trợ hoặc nâng cấp có kế hoạch.

Nếu format cần hỗ trợ nhiều loại Nginx khác nhau, có thể duy trì một format cơ sở với các biến phổ biến rồi bổ sung field theo phiên bản đã chuẩn hóa của hệ thống. Không để một biến không tồn tại làm Nginx không khởi động được.

### 4.1. Dùng request ID để nối log Nginx và backend

Request ID giúp theo dõi một request qua reverse proxy và ứng dụng. Có thể chuyển mã do Nginx tạo tới upstream:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_set_header X-Request-ID $request_id;
}
~~~

Ứng dụng cần đọc header X-Request-ID và ghi cùng giá trị vào log của nó. Khi điều tra, tìm cùng request ID trong access log Nginx và log backend để biết request đã đi qua lớp nào, backend xử lý ra sao và có phát sinh lỗi ở đâu.

Không nên tin trực tiếp một request ID tùy ý do client gửi nếu mục đích là định danh nội bộ đáng tin cậy. Nếu hệ thống có chuẩn trace ID riêng, hãy thống nhất cách sinh, xác thực hoặc chuyển tiếp mã đó với đội ứng dụng và hệ thống tracing.

### 4.2. Gắn access_log vào virtual host hoặc location

Ví dụ:

~~~nginx
http {
    log_format ops_json escape=json
        '{"time":"$time_iso8601","request_id":"$request_id",'
        '"host":"$host","server_name":"$server_name",'
        '"method":"$request_method","uri":"$uri",'
        '"status":$status,"request_time":$request_time}';

    upstream app_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 443 ssl;
        server_name app.example.com;

        access_log /var/log/nginx/app-access.json ops_json;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Request-ID $request_id;
        }

        location = /healthz {
            access_log off;
            return 200 "ok\n";
        }
    }
}
~~~

Ở ví dụ này, access log được gắn tại server block và location health check tắt access log. Cần lưu ý quy tắc kế thừa: directive **access_log** ở cấp cha được kế thừa nếu cấp hiện tại không khai báo access_log riêng. Khi một location khai báo access_log, nó có thể thay thế cấu hình được kế thừa từ server block. Nếu muốn ghi vào nhiều đích, có thể khai báo nhiều access_log ở cùng context.

Không nên tắt log mọi endpoint health check theo thói quen. Nếu health check là dữ liệu cần theo dõi để phát hiện lỗi hoặc kiểm toán, hãy giữ log hoặc chỉ lọc các probe có tần suất cao đã được nhận diện rõ.

## 5. Tùy chỉnh log theo mục đích vận hành

### 5.1. Log riêng cho upstream chậm

Có thể tạo một access log riêng cho các request có request time vượt ngưỡng, dùng map để quyết định có ghi hay không:

~~~nginx
http {
    map $request_time $slow_request {
        default 0;
        ~^[1-9][0-9]* 1;
        ~^0\.[5-9] 1;
    }

    log_format slow_json escape=json
        '{"time":"$time_iso8601","request_id":"$request_id",'
        '"uri":"$uri","status":$status,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_response_time":"$upstream_response_time"}';

    server {
        access_log /var/log/nginx/slow-access.json slow_json if=$slow_request;
    }
}
~~~

Ví dụ này chỉ minh họa ý tưởng lọc log theo thời gian, không phải bộ phân loại số học đầy đủ cho mọi giá trị thập phân. Regex có thể không bao phủ chính xác mọi giá trị và ngưỡng. Trong môi trường thật, nên dùng hệ thống metrics/APM hoặc cách phân loại đã được kiểm thử để xác định slow request; access log đầy đủ vẫn là nguồn đối chiếu khi cần.

Một lựa chọn đơn giản hơn là ghi toàn bộ access log và lọc theo request_time trong hệ thống phân tích log. Cách này tránh bỏ sót request chậm do điều kiện lọc sai.

### 5.2. Log riêng cho cache

Nếu đang dùng proxy cache, có thể tạo format ngắn để theo dõi cache status:

~~~nginx
log_format cache_audit
    '$time_iso8601 host=$host uri=$uri '
    'status=$status cache=$upstream_cache_status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'rt=$request_time urt=$upstream_response_time';
~~~

Một số trạng thái cache thường gặp:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| HIT | Response được lấy từ cache |
| MISS | Không có response phù hợp trong cache, thường phải lấy từ upstream |
| BYPASS | Chính sách yêu cầu bỏ qua cache |
| EXPIRED | Bản cache đã hết hạn và cần xử lý lại |
| STALE | Nginx dùng bản cũ trong điều kiện cho phép |
| UPDATING | Bản cache đang được cập nhật |
| REVALIDATED | Bản cache được xác thực lại với upstream |

Không phải mọi request đều có giá trị cache status. Khi cache không áp dụng, trường có thể rỗng. Hãy đối chiếu cache status với cấu hình cache key, điều kiện bypass, header upstream và response thực tế.

### 5.3. Log cho rate limit và access control

Nếu cấu hình limit request hoặc limit connection, có thể thêm **$limit_req_status** và **$limit_conn_status** vào access log để phân biệt request được thông qua, trì hoãn hay từ chối.

Các giá trị trạng thái thường gặp của limit_req gồm PASSED, DELAYED, REJECTED, DELAYED_DRY_RUN và REJECTED_DRY_RUN; limit_conn thường có PASSED, REJECTED và REJECTED_DRY_RUN. Các biến này có từ những phiên bản Nginx tương ứng (thường là 1.17.6 trở lên); cần kiểm tra phiên bản thực tế.

Đối với kiểm soát truy cập bằng allow/deny hoặc xác thực, status 403, 401 và 429 có thể là dấu hiệu chính sách đang tác động. Tuy nhiên, status code không cho biết đầy đủ lý do nghiệp vụ. Hãy kết hợp error log, log xác thực và log ứng dụng để phân biệt request bị chặn có chủ đích với lỗi cấu hình.

## 6. Bảo vệ dữ liệu trong log

Log có thể chứa địa chỉ IP, hostname, đường dẫn nội bộ, User-Agent, thông tin tài khoản và chi tiết hoạt động của người dùng. Trước khi thêm một trường, hãy tự hỏi liệu nó có cần thiết cho một câu hỏi vận hành cụ thể hay không.

### 6.1. Không ghi bí mật

Tránh ghi mặc định các giá trị sau:

- Header Authorization chứa bearer token, API key hoặc thông tin Basic Authentication.
- Cookie phiên đăng nhập hoặc cookie định danh.
- Query string có token reset mật khẩu, mã xác thực, email hoặc dữ liệu cá nhân.
- Request body chứa mật khẩu, dữ liệu thanh toán hoặc nội dung riêng tư.
- Header tùy chỉnh chứa thông tin định danh nhạy cảm.

Biến **$request** và **$request_uri** có thể chứa query string. Nếu URL có thể mang dữ liệu bí mật, hãy dùng **$uri** hoặc tạo cơ chế loại bỏ/che dữ liệu ở ứng dụng trước khi ghi log. Không đưa **$http_authorization**, **$http_cookie** hay toàn bộ header vào log chỉ để tiện debug.

### 6.2. Giới hạn dữ liệu và quyền truy cập

Một chính sách log an toàn nên quy định:

1. Trường nào được phép ghi và mục đích sử dụng của từng trường.
2. Ai được đọc log và thông qua hệ thống nào.
3. Thời gian lưu giữ theo nhu cầu vận hành, bảo mật và quy định tổ chức.
4. Cách mã hóa khi truyền log tới hệ thống tập trung và khi lưu trữ.
5. Cách xóa hoặc ẩn danh dữ liệu khi hết thời hạn.
6. Cách xử lý quyền truy cập khẩn cấp và kiểm toán người đã truy cập log.

Hạn chế quyền đọc file log ở mức hệ điều hành. Không đặt access log trong thư mục public mà web server có thể phục vụ trực tiếp. Nếu gửi log tới hệ thống tập trung, dùng kết nối được bảo vệ và xác thực collector.

### 6.3. Giảm log nhiễu có kiểm soát

Health check tần suất cao có thể tạo nhiều dòng log giống nhau. Có thể dùng map và tham số if của access_log để bỏ qua đúng endpoint probe:

~~~nginx
http {
    map $uri $loggable {
        default 1;
        =/healthz 0;
    }

    access_log /var/log/nginx/access.log combined if=$loggable;
}
~~~

Chỉ áp dụng khi endpoint đó không cần log riêng để giám sát. Có thể giữ metrics health check ở hệ thống giám sát thay vì access log. Không bỏ qua toàn bộ request 4xx/5xx hoặc request bị từ chối vì chúng thường là dữ liệu quan trọng cho điều tra.

## 7. Buffering, ghi log và xoay vòng log

### 7.1. Buffer access log

Nginx có thể gom log vào buffer trước khi ghi file:

~~~nginx
access_log /var/log/nginx/access.json ops_json buffer=32k flush=5s;
~~~

- **buffer=32k** đặt kích thước buffer.
- **flush=5s** yêu cầu ghi buffer ra file khi đã đến thời gian flush, kể cả khi buffer chưa đầy.

Buffering có thể giảm số lần ghi file nhỏ liên tục, nhưng dữ liệu chưa flush có thể chưa xuất hiện ngay khi tail file. Khi điều tra sự cố, hãy tính đến độ trễ này. Nếu cần log xuất hiện ngay, có thể bỏ buffer hoặc chọn flush ngắn hơn, đồng thời đánh giá chi phí I/O.

Nginx hỗ trợ nén access log khi cấu hình phù hợp; chỉ bật khi collector có thể giải nén và lợi ích dung lượng lớn hơn chi phí CPU.

### 7.2. Xoay vòng log

Log cần được xoay vòng để tránh file tăng không giới hạn. Trên Linux, logrotate thường được dùng để đổi tên file theo ngày hoặc dung lượng, nén file cũ và xóa theo thời hạn lưu giữ.

Sau khi file log được đổi tên, Nginx có thể vẫn giữ file descriptor trỏ tới file cũ. Cần yêu cầu Nginx mở lại file log:

~~~bash
sudo nginx -s reopen
~~~

Hoặc dùng cơ chế gửi tín hiệu USR1 tới master process theo hướng dẫn của bản cài đặt. Không chỉ xóa file đang được Nginx mở rồi cho rằng log sẽ tự chuyển sang file mới. Hãy kiểm tra cấu hình logrotate và xác nhận log mới tiếp tục được ghi sau mỗi lần rotate.

### 7.3. Gửi log tới hệ thống tập trung

Trong hệ thống nhiều Nginx instance, log cục bộ giúp điều tra tại node nhưng khó tổng hợp toàn cụm. Có thể dùng agent như Fluent Bit hoặc Vector để đọc file và gửi tới hệ thống log tập trung.

Khi triển khai, cần bảo đảm:

- Mỗi dòng JSON là một event riêng và được parse đúng.
- Agent xử lý được log rotate mà không mất hoặc đọc lặp dữ liệu.
- Có nhãn môi trường, cluster, node hoặc instance để phân biệt nguồn.
- Đồng hồ các máy được đồng bộ để so sánh thời gian.
- Log có request ID để nối với backend.
- Collector có giới hạn buffer và chính sách retry khi mạng gián đoạn.

Không thêm mọi metadata vào từng dòng nếu có thể gắn nhãn tại agent. Giữ format ổn định giúp truy vấn và dashboard ít bị gãy khi cấu hình thay đổi.

## 8. Quy trình triển khai và kiểm tra log_format

Thực hiện thay đổi log theo từng bước:

1. **Xác định câu hỏi vận hành.** Ví dụ cần phân biệt lỗi kết nối upstream với backend xử lý chậm, hoặc xác định request được trả từ cache.
2. **Chọn trường tối thiểu.** Chọn nhóm nhận diện request, kết quả, thời gian, upstream và các tính năng đang sử dụng.
3. **Rà soát dữ liệu nhạy cảm.** Kiểm tra xem URI, query, header hoặc định danh có thể chứa bí mật không.
4. **Định nghĩa format trong context http.** Dùng JSON nếu cần hệ thống phân tích; dùng format văn bản ngắn nếu chỉ cần đọc thủ công.
5. **Gắn access_log vào đúng context.** Xác định rõ áp dụng toàn http, từng virtual host hay location; kiểm tra quy tắc kế thừa.
6. **Chuyển request ID tới backend.** Đảm bảo ứng dụng ghi lại cùng mã để đối chiếu.
7. **Kiểm tra cấu hình và reload.** Chạy nginx -t; chỉ reload khi hợp lệ.
8. **Tạo request kiểm thử.** Gọi một endpoint thành công, một endpoint 404, một request đi qua upstream và một request dùng cache hoặc rate limit nếu hệ thống có cấu hình đó.
9. **Parse log.** Với JSON, kiểm tra từng dòng bằng jq hoặc collector; xác nhận không có dấu phẩy thừa, giá trị bị escape sai hoặc trường số bị ghi thành dữ liệu không hợp lệ.
10. **Đối chiếu với error log và backend.** Dùng request ID, thời gian và upstream address để xác nhận các trường có ý nghĩa như mong đợi.
11. **Theo dõi dung lượng và chi phí.** Đo tốc độ sinh log, disk I/O, dung lượng lưu trữ và độ trễ collector.
12. **Ghi lại schema.** Lưu ý nghĩa field, đơn vị, phiên bản Nginx và quy tắc thay đổi để dashboard không hiểu sai.

### Ví dụ kiểm tra

Kiểm tra cú pháp:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Gửi request và xem header/status:

~~~bash
curl -sS -o /dev/null -w 'status=%{http_code} total=%{time_total}s\n' https://app.example.com/
~~~

Kiểm tra một dòng JSON mới nhất:

~~~bash
tail -n 1 /var/log/nginx/access.json | jq .
~~~

Nếu jq báo lỗi parse, kiểm tra format và các giá trị biến. Nếu file chưa xuất hiện dòng mới, xem access_log có bị tắt, request có vào đúng server/location hay buffer chưa tới thời gian flush.

## 9. Bài thực hành: tạo access log phục vụ chẩn đoán reverse proxy

**Tình huống:** Một Nginx virtual host chuyển request tới hai backend, sử dụng TLS, proxy cache và rate limit. Đội vận hành cần xác định request nào chậm ở Nginx, request nào chậm ở upstream, cache có HIT hay không và request có bị giới hạn hay không.

**Thực hiện:**

1. Xác định các câu hỏi vận hành và danh sách trường cần thiết: thời gian, request ID, client, host, URI, status, byte gửi, request time, upstream address/status/timings, cache status, TLS và limit status.
2. Khai báo một log_format JSON trong context http, dùng escape=json và không ghi query string hoặc thông tin xác thực.
3. Đặt access_log ở virtual host cần theo dõi; bảo đảm các location con không vô tình thay thế hoặc tắt log.
4. Thêm proxy_set_header X-Request-ID $request_id để backend ghi cùng mã request.
5. Tạo một request thành công, một request trả 404, một request cache HIT và một request bị rate limit trong môi trường thử nghiệm.
6. Kiểm tra log JSON bằng jq; xác nhận status, cache status, upstream timings và limit status phù hợp với từng tình huống.
7. Tìm request ID trong log ứng dụng để xác nhận khả năng đối chiếu hai tầng.
8. Đọc error log để xác minh các trường access log có thể khoanh vùng lỗi upstream.
9. Đánh giá dung lượng log, quyền truy cập, thời hạn lưu giữ và quy trình rotate.

Ví dụ format rút gọn cho bài thực hành:

~~~nginx
http {
    log_format proxy_ops escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"server":"$server_name",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect":"$upstream_connect_time",'
        '"upstream_header":"$upstream_header_time",'
        '"upstream_response":"$upstream_response_time",'
        '"cache":"$upstream_cache_status",'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status"}';

    upstream app_backend {
        server 127.0.0.1:3000;
        server 127.0.0.1:3001;
    }

    server {
        listen 443 ssl;
        server_name app.example.com;

        access_log /var/log/nginx/proxy-ops.json proxy_ops;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
~~~

Đây là format minh họa; khi triển khai cần bảo đảm biến limit status tồn tại trong phiên bản Nginx đang dùng và cấu hình cache/rate limit thực sự được bật nếu muốn các trường đó có giá trị.

**Tiêu chí hoàn thành:**

- Log có thể được parse thành JSON hợp lệ.
- Mỗi dòng có thông tin đủ nhận diện request và virtual host.
- Có thể phân biệt thời gian tổng với các mốc thời gian upstream.
- Có thể xác định upstream, cache status và trạng thái rate limit khi các tính năng được sử dụng.
- Request ID được ghi trong log Nginx và backend.
- Không ghi token, cookie hoặc query string nhạy cảm.
- Có chính sách quyền truy cập, rotate và lưu giữ log.

## 10. Câu hỏi tự kiểm tra

1. Vì sao access log và error log cần được dùng cùng nhau khi điều tra lỗi 502?
2. Khác biệt giữa $request_time và $upstream_response_time là gì?
3. Vì sao nên ghi cả $host và $server_name khi Nginx có nhiều virtual host?
4. Khi nào các biến upstream có thể chứa nhiều giá trị?
5. Vì sao log $request_uri có thể gây rủi ro bảo mật?
6. Nếu TLS kết thúc tại CDN, các biến $ssl_protocol và $ssl_cipher ở Nginx phía sau có phản ánh phiên TLS của trình duyệt không?
7. Với WebSocket, vì sao access log thường chỉ xuất hiện khi kết nối kết thúc?
8. Vì sao HTTP status 200 chưa đủ chứng minh một RPC gRPC thành công?
9. Làm thế nào để nối một dòng access log Nginx với log của backend?
10. Vì sao cần gửi tín hiệu reopen sau khi xoay vòng file log?

Một log format hữu ích bắt đầu từ câu hỏi vận hành, chọn trường có mục đích và giữ schema ổn định. Hãy kết hợp request identity, status, byte, request time, upstream timings và trạng thái tính năng đang dùng; đồng thời bảo vệ dữ liệu nhạy cảm, xác minh JSON và quản lý vòng đời file. Khi Nginx và backend cùng ghi request ID, đội vận hành có thể lần theo một request qua nhiều lớp và chẩn đoán sự cố dựa trên bằng chứng.
