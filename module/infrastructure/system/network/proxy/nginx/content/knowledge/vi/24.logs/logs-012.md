# Che dữ liệu nhạy cảm và hạn chế ghi token, cookie hoặc query bí mật

Log của Nginx giúp xác định request nào đi tới virtual host, location hoặc upstream nào, mất bao lâu và kết thúc với status gì. Nhưng access log và error log cũng có thể trở thành nơi rò rỉ credential nếu cấu hình ghi nguyên request line, query string hoặc header. Một dòng log chứa access token, cookie session, API key hay mã reset password có thể được sao chép sang hệ thống tập trung, dashboard, bản export và bản sao lưu với thời gian lưu lâu hơn nhiều so với request ban đầu.

Nguyên tắc quan trọng là **chỉ ghi dữ liệu cần cho vận hành, ưu tiên allowlist trường an toàn và không ghi giá trị bí mật**. Nginx cung cấp log_format, biến request, map, điều kiện access_log và các chế độ escape để xây dựng log có cấu trúc. Tuy nhiên, việc bỏ query string khỏi access log không tự động che mọi nơi: error log, debug log, upstream, ứng dụng, CDN, tracing và hệ thống thu thập log cũng cần được kiểm soát.

Bài thuộc chương **Nhật ký** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **che dữ liệu nhạy cảm và hạn chế ghi token, cookie hoặc query bí mật trong log**.

Sau khi học, bạn có thể:

- Nhận diện vị trí Nginx có thể ghi request URI, query string và header.
- Phân biệt `$request`, `$request_uri`, `$uri`, `$args` và `$arg_name`.
- Thiết kế `log_format` theo allowlist và dùng `escape=json`.
- Dùng `map` để ghi trạng thái có/không có credential thay vì ghi giá trị.
- Chuẩn hóa route để không ghi token hoặc ID nhạy cảm nằm trong path.
- Lọc health check và endpoint đặc biệt mà vẫn giữ yêu cầu audit.
- Nhận biết giới hạn của access log redaction đối với error/debug log.
- Kiểm soát log ở upstream, ứng dụng, CDN, APM và log collector.
- Vận hành rotation, retention, quyền truy cập và kiểm thử rò rỉ dữ liệu.

## 1. Vì sao log có thể làm lộ bí mật?

Một request HTTP thường chứa nhiều thông tin hữu ích cho chẩn đoán, nhưng một số thông tin có thể cấp quyền truy cập hoặc nhận diện người dùng. Khi được ghi nguyên văn, log trở thành một bản sao của dữ liệu nhạy cảm.

### 1.1. Các loại dữ liệu cần tránh ghi

| Dữ liệu | Ví dụ | Rủi ro khi ghi log |
| --- | --- | --- |
| Access token | Authorization: Bearer eyJ... | Người đọc log có thể sử dụng token như credential |
| Session cookie | Cookie: session=... | Có thể chiếm phiên đăng nhập nếu cookie còn hiệu lực |
| API key | X-API-Key: ... | Cho phép gọi API dưới danh tính dịch vụ/client |
| Refresh token | refresh_token=... | Có thể cấp phiên truy cập dài hạn |
| Password | password=... | Làm lộ thông tin xác thực trực tiếp |
| Reset/verification token | /reset/abc123... hoặc ?code=... | Có thể chiếm quyền đổi mật khẩu/xác minh |
| OAuth authorization code | ?code=... | Có thể bị dùng để đổi token nếu còn hiệu lực và điều kiện phù hợp |
| Chữ ký URL | ?signature=...&expires=... | Có thể cấp quyền tải file hoặc truy cập tài nguyên |
| Dữ liệu cá nhân | email, số điện thoại, địa chỉ, mã định danh | Tăng rủi ro riêng tư và phạm vi sự cố |
| Nội dung request body | thông tin thanh toán, form, dữ liệu cá nhân | Có thể làm lộ dữ liệu lớn và nhạy cảm |

Không phải mọi trường đều là secret, nhưng dữ liệu cá nhân vẫn cần tối thiểu hóa và giới hạn retention. Một ID đơn lẻ có thể không phải credential nhưng khi kết hợp với thời gian, IP và route có thể nhận diện người dùng.

### 1.2. Vì sao log nguy hiểm hơn request ngắn hạn?

Một credential trong request có thể hết hạn hoặc chỉ được dùng trong một phiên. Khi được ghi vào log, bản sao có thể tồn tại ở nhiều nơi:

- File access/error log trên từng Nginx node.
- Container stdout/stderr và log runtime.
- Agent thu thập log trên máy.
- Hệ thống log tập trung, index và bản export.
- Alert, dashboard, ticket, chat hoặc ảnh chụp màn hình.
- Snapshot, backup và bản lưu trữ dài hạn.
- Log ứng dụng, tracing, APM hoặc WAF phía trước/sau Nginx.

Vì vậy, che dữ liệu ở một dashboard không giải quyết việc secret đã được ghi vào file nguồn và chuyển tới collector. Phải ngăn ghi ngay tại nơi tạo log, sau đó kiểm tra cả các tầng tiếp nhận.

### 1.3. Log vận hành cần trả lời câu hỏi gì?

Thông thường, để chẩn đoán reverse proxy, người vận hành cần:

- Thời điểm request.
- Request ID để tương quan giữa Nginx và backend.
- Virtual host hoặc server name.
- Route đã chuẩn hóa, không chứa token/path secret.
- HTTP method và status.
- Thời gian xử lý tại Nginx và upstream.
- Số byte gửi/nhận.
- Upstream được chọn và status upstream nếu cần.
- Trạng thái limiter/cache hoặc một số header kỹ thuật đã được chọn lọc.

Hầu hết câu hỏi này có thể trả lời mà không cần ghi Authorization, Cookie, API key hoặc toàn bộ query string. Hãy xác định mục đích của từng trường trước khi thêm nó vào log format.

## 2. Những biến Nginx có thể chứa query hoặc header bí mật

Nginx cung cấp nhiều biến tiện lợi, nhưng một số biến chứa toàn bộ dữ liệu do client gửi. Chọn sai biến trong log_format là nguyên nhân phổ biến làm lộ token.

### 2.1. Phân biệt request và URI variables

| Biến | Nội dung | Có thể chứa query string? |
| --- | --- | --- |
| `$request` | Request line, ví dụ GET /items?token=abc HTTP/1.1 | Có |
| `$request_uri` | Original request URI, giữ nguyên query string | Có |
| `$uri` | URI hiện tại đã được normalize, không gồm query string | Không |
| `$args` | Query string hiện tại | Có |
| `$arg_name` | Giá trị query parameter tên name | Có, chính là giá trị tham số |
| `$request_method` | HTTP method | Không |
| `$server_name` | Server name cấu hình | Không, thường ổn định hơn $host |
| `$host` | Host lấy từ request line/Host header hoặc server name | Không có query nhưng là dữ liệu client cung cấp |

Ví dụ request:

```http
GET /v1/orders/123?access_token=secret&view=full HTTP/1.1
Host: api.example.com
```

Giá trị minh họa:

- `$request` chứa cả request line, bao gồm query.
- `$request_uri` là /v1/orders/123?access_token=secret&view=full.
- `$uri` là /v1/orders/123.
- `$args` là access_token=secret&view=full.
- `$arg_access_token` là secret.

Nếu log format có `$request` hoặc `$request_uri`, token query có thể bị ghi trực tiếp. Nếu log `$args` hoặc `$arg_access_token`, secret cũng bị ghi.

### 2.2. Header variables

Nginx cung cấp biến `$http_name` cho request header tương ứng. Ví dụ:

- `$http_authorization`
- `$http_cookie`
- `$http_x_api_key`
- `$http_proxy_authorization`
- `$http_x_forwarded_for`
- `$http_referer`
- `$http_user_agent`

Một số header thường chứa credential hoặc dữ liệu nhạy cảm. Không đưa toàn bộ `$http_*` vào log chỉ vì thuận tiện. `$http_referer` cũng có thể chứa URL và query của trang nguồn; User-Agent có thể chứa thông tin thiết bị hoặc định danh do ứng dụng thêm.

Cookie có thể có nhiều giá trị, trong đó một cookie session là đủ để chiếm phiên. Không log một phần cookie bằng cách cắt chuỗi rồi giả định phần còn lại an toàn; tên cookie, cấu trúc và độ dài vẫn có thể tiết lộ dữ liệu.

### 2.3. Response header variables

Biến `$sent_http_*` đọc header Nginx gửi về client, ví dụ `$sent_http_set_cookie`. Không log toàn bộ Set-Cookie vì có thể chứa session ID, CSRF token hoặc thuộc tính riêng tư. Nếu cần xác nhận cookie có được gửi hay không, hãy log trạng thái có/không hoặc tên cookie đã được allowlist, không ghi giá trị.

### 2.4. $uri an toàn hơn $request_uri, nhưng không tuyệt đối an toàn

`$uri` loại query string, do đó tránh được secret đặt trong query. Tuy nhiên, ứng dụng có thể đặt token trong path:

- /password-reset/<token>
- /invite/<secret>
- /download/<signed-id>
- /users/<email>

Với các route này, log `$uri` vẫn có thể làm lộ bí mật. Cần ánh xạ URI sang route template/route name đã chuẩn hóa hoặc bỏ log chi tiết cho endpoint nhạy cảm theo chính sách được phê duyệt.

### 2.5. Không log request body tại Nginx như một cách chẩn đoán mặc định

Access log chuẩn không ghi body. Không bật module hoặc middleware ghi body tùy tiện để debug, vì body có thể chứa password, dữ liệu thanh toán, thông tin cá nhân và file upload. Nếu phải điều tra body, hãy dùng môi trường thử nghiệm, dữ liệu giả lập, quyền truy cập hạn chế và quy trình phê duyệt riêng; không biến body logging thành cấu hình production mặc định.

## 3. Thiết kế log format theo allowlist

Một log format an toàn bắt đầu từ câu hỏi “trường nào thực sự cần?” thay vì thêm mọi biến có sẵn. Hãy đưa vào danh sách cho phép các trường có mục đích rõ ràng, sau đó loại bỏ các trường không cần.

### 3.1. Tránh combined log format khi cần kiểm soát dữ liệu

Một cấu hình đơn giản có thể dùng:

```nginx
access_log /var/log/nginx/access.log combined;
```

Format combined thường ghi `$remote_addr`, `$remote_user`, `$time_local`, `$request`, `$status`, `$body_bytes_sent`, `$http_referer` và `$http_user_agent`. Điểm cần chú ý là `$request` có thể chứa query string; `$remote_user` cũng có thể chứa username sau Basic authentication.

Khi hệ thống có token/query secret, hãy định nghĩa format riêng và tránh các biến request/header không cần thiết.

### 3.2. Log JSON tối thiểu

Ví dụ:

```nginx
http {
    log_format safe_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"server":"$server_name",'
        '"method":"$request_method",'
        '"route":"$uri",'
        '"status":"$status",'
        '"bytes_sent":"$body_bytes_sent",'
        '"request_time":"$request_time",'
        '"upstream_status":"$upstream_status",'
        '"upstream_time":"$upstream_response_time"}';

    access_log /var/log/nginx/access-safe.jsonl safe_json;
}
```

Format này không ghi `$request`, `$request_uri`, `$args`, `$arg_*`, `$http_authorization` hoặc `$http_cookie`. JSON escape giúp các giá trị biến được escape theo quy tắc JSON, tránh phá vỡ cấu trúc log khi dữ liệu có dấu quote hoặc ký tự điều khiển.

Các giá trị được đặt trong chuỗi để những biến có thể rỗng hoặc chứa dấu gạch ngang vẫn tạo JSON hợp lệ. Pipeline phân tích có thể ép kiểu status, bytes_sent và timing thành số khi ingest.

Biến `$request_id` có từ Nginx 1.11.0; tùy chọn `escape=json` của `log_format` có từ Nginx 1.11.8. Kiểm tra phiên bản binary trước khi triển khai; nếu đang dùng bản cũ, cần chọn format/collector tương thích thay vì bỏ escape mà không đánh giá nguy cơ log injection.

### 3.3. Vì sao dùng server_name thay cho host?

`$server_name` phản ánh tên server trong cấu hình Nginx. `$host` có thể bắt nguồn từ request do client gửi. Nếu mục tiêu là phân nhóm theo virtual host đã cấu hình, `$server_name` thường ổn định và dễ kiểm soát hơn.

Nếu cần ghi hostname mà client yêu cầu, hãy đánh giá xem có thực sự cần không; hostname không phải credential nhưng vẫn là input không tin cậy. Dùng `escape=json` và không dùng giá trị đó để tạo truy vấn log hoặc lệnh shell mà không xử lý an toàn.

### 3.4. Ghi route template thay cho path thô

Có thể dùng `map` trong context `http` để ánh xạ URI sang route label:

```nginx
http {
    map $uri $log_route {
        default "[unclassified]";
        ~^/api/v1/users/[0-9]+$ "/api/v1/users/{id}";
        ~^/api/v1/orders/[0-9]+$ "/api/v1/orders/{id}";
        ~^/password-reset/[^/]+$ "/password-reset/{token}";
        ~^/invite/[^/]+$ "/invite/{token}";
        /healthz "/healthz";
    }

    log_format safe_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"route":"$log_route",'
        '"method":"$request_method",'
        '"status":"$status"}';
}
```

Với route reset password hoặc invite, log chỉ ghi template và không lưu token trong path. Route template nên được đồng bộ với router ứng dụng để tránh tạo quá nhiều nhãn hoặc phân loại sai.

Nếu map chỉ nhận một số route và trả [unclassified] cho phần còn lại, log sẽ giảm rủi ro path chứa dữ liệu cá nhân nhưng cũng giảm chi tiết chẩn đoán. Hãy cân nhắc thêm route label an toàn theo nhu cầu vận hành.

### 3.5. Log sự hiện diện của credential, không log giá trị

Trong một số tình huống, người vận hành cần biết request có gửi Authorization, cookie hoặc API key hay không. Dùng map để biến giá trị thành trạng thái:

```nginx
http {
    map $http_authorization $auth_state {
        default "present";
        "" "absent";
    }

    map $http_cookie $cookie_state {
        default "present";
        "" "absent";
    }

    map $http_x_api_key $api_key_state {
        default "present";
        "" "absent";
    }

    map $arg_access_token $query_token_state {
        default "present";
        "" "absent";
    }

    map $arg_code $oauth_code_state {
        default "present";
        "" "absent";
    }

    log_format safe_json escape=json
        '{"request_id":"$request_id",'
        '"auth":"$auth_state",'
        '"cookie":"$cookie_state",'
        '"api_key":"$api_key_state",'
        '"query_token":"$query_token_state",'
        '"oauth_code":"$oauth_code_state"}';
}
```

Map chỉ xuất ra present hoặc absent; giá trị token/cookie không được đưa vào log. Nếu ứng dụng có tên tham số bí mật khác như signature, session, refresh_token hoặc password, hãy đánh giá và thêm trạng thái tương ứng khi cần.

Không log giá trị sau khi đã hash nếu không có mục đích rõ ràng. Hash token vẫn có thể cho phép tương quan người dùng, kiểm tra từ điển với secret yếu hoặc liên kết dữ liệu giữa hệ thống. Ưu tiên trạng thái hiện diện hoặc request ID không mang ý nghĩa xác thực.

### 3.6. Escape JSON không phải redaction

escape=json bảo vệ cấu trúc JSON và xử lý ký tự đặc biệt trong giá trị log. Nó **không che** token, cookie, email hay query string. Nếu log $http_authorization, JSON escape chỉ biến nó thành một chuỗi JSON hợp lệ nhưng secret vẫn nguyên vẹn.

Redaction phải được thực hiện bằng cách không chọn biến bí mật, ánh xạ sang giá trị an toàn hoặc bỏ log trường/route đó. Escape và redaction giải quyết hai vấn đề khác nhau.

### 3.7. Không ghi toàn bộ request header

Tránh các format kiểu:

```nginx
# Không dùng trong production:
log_format unsafe '$request $http_authorization $http_cookie $args';
```

Một số hệ thống log middleware hoặc custom module còn ghi tất cả request headers/body. Hãy kiểm tra cấu hình Nginx, ứng dụng, WAF, tracing agent và reverse proxy phía trước để bảo đảm không có tầng nào ghi lại credential sau khi Nginx đã che.

## 4. Xử lý query string và URL chứa secret

Query string thường được dùng cho filter, phân trang và tracking, nhưng cũng hay bị lạm dụng để truyền token, mã xác minh hoặc chữ ký URL. URL có thể xuất hiện trong access log, error log, browser history, Referer và telemetry.

### 4.1. Không đưa credential vào query string

Ưu tiên gửi credential trong header Authorization hoặc cookie với các thuộc tính phù hợp, thay vì URL query. URL có thể bị sao chép, bookmark, cache, ghi trong proxy log và lan truyền qua Referer.

Không đưa các giá trị sau vào query string nếu có thể tránh:

- Access/refresh token.
- API key hoặc session ID.
- Password hoặc mã OTP.
- OAuth authorization code.
- Password reset/invitation token.
- Signed URL hoặc chữ ký cấp quyền truy cập.
- Dữ liệu cá nhân không cần thiết.

Nếu một giao thức bắt buộc sử dụng query parameter có chữ ký, hãy giảm thời hạn hiệu lực, giới hạn quyền, tránh log URL đầy đủ và bảo đảm hệ thống CDN/analytics cũng che tham số đó.

### 4.2. Không log $args hoặc $request_uri

Trong log format production, tránh:

```nginx
# Tránh:
log_format unsafe '$request_uri';
log_format unsafe_args '$args';
```

Dùng $uri hoặc route label đã chuẩn hóa:

```nginx
log_format safer '$time_iso8601 "$request_method $uri" $status';
```

Tuy vậy, $uri vẫn có thể chứa dữ liệu nhạy cảm trong path. Với route chứa token, hãy dùng map để log route template hoặc không ghi path chi tiết.

### 4.3. Query parameter phục vụ chẩn đoán

Nếu cần log một số query parameter không nhạy cảm như page hoặc sort, chỉ chọn những tham số có schema rõ ràng và giới hạn giá trị:

```nginx
http {
    map $arg_page $safe_page {
        default "other";
        ~^[0-9]{1,4}$ $arg_page;
    }

    map $arg_sort $safe_sort {
        default "default";
        "created_at" "created_at";
        "name" "name";
    }

    log_format safe_json escape=json
        '{"route":"$log_route",'
        '"page":"$safe_page",'
        '"sort":"$safe_sort",'
        '"status":"$status"}';
}
```

Map chỉ cho phép số trang có tối đa bốn chữ số và hai giá trị sort được biết trước. Những giá trị khác bị thay bằng nhãn mặc định.

Không thêm các tham số tự do như q, search, email, code, token hoặc filter vào log chỉ vì chúng hữu ích khi debug; chúng có thể chứa thông tin cá nhân hoặc secret.

### 4.4. Tránh log URL đầy đủ trong error messages và telemetry

Ngay cả khi access log dùng `$uri`, một số error log có thể ghi request line hoặc URI trong thông điệp lỗi, ví dụ lỗi upstream hoặc lỗi xử lý request. Application exception, tracing span name và APM URL capture cũng có thể lưu URL đầy đủ. Nginx access log chuẩn không ghi request body; body logging thường đến từ module, middleware hoặc debug instrumentation bổ sung.

Hãy cấu hình từng tầng để chuẩn hóa route hoặc xóa query parameter nhạy cảm. Nếu không thể redaction ở error log của Nginx, cách bền vững là không gửi secret trong URL ngay từ ứng dụng và hạn chế quyền/retention của error log.

## 5. Che header Authorization, Cookie và API key

Nginx không có một directive chung tự động xóa mọi secret khỏi tất cả log format. Cách rõ ràng nhất là không tham chiếu giá trị header trong log format và chỉ ghi trạng thái hoặc metadata đã được cho phép.

### 5.1. Authorization

Không log:

```nginx
# Không an toàn:
log_format unsafe '$http_authorization';
```

Nếu cần biết request có xác thực hay không:

```nginx
map $http_authorization $auth_state {
    default "present";
    "" "absent";
}
```

Ghi `$auth_state` vào access log. Không ghi Bearer token, Basic credentials hoặc raw authorization scheme/value.

### 5.2. Cookie và session

Không log:

```nginx
# Không an toàn:
log_format unsafe '$http_cookie';
```

Dùng trạng thái hiện diện:

```nginx
map $http_cookie $cookie_state {
    default "present";
    "" "absent";
}
```

Nếu cần biết một cookie cụ thể có được gửi không, Nginx có biến `$cookie_name`. Chỉ dùng biến này để map thành present/absent, không ghi giá trị:

```nginx
map $cookie_session $session_cookie_state {
    default "present";
    "" "absent";
}
```

Không ghi session cookie dạng rút gọn hoặc một phần prefix. Một phần token vẫn có thể hỗ trợ correlation hoặc khai thác khi kết hợp dữ liệu khác.

### 5.3. API key và custom credential headers

Các header như X-API-Key, X-Auth-Token, X-Internal-Key hoặc header do tổ chức tự đặt cần được xử lý như credential. Map chúng sang trạng thái hoặc loại credential:

```nginx
map $http_x_api_key $api_key_state {
    default "present";
    "" "absent";
}

map $http_x_internal_key $internal_key_state {
    default "present";
    "" "absent";
}
```

Đừng giả định chỉ có header Authorization mới chứa bí mật. Lập danh sách header nhạy cảm theo API contract và cập nhật khi ứng dụng bổ sung cơ chế xác thực.

### 5.4. Forwarded headers và địa chỉ client

X-Forwarded-For, Forwarded, X-Real-IP và Referer có thể chứa dữ liệu client gửi. IP có thể là dữ liệu cá nhân theo chính sách tổ chức; Referer có thể mang query string từ trang nguồn.

Chỉ ghi địa chỉ client nếu có mục đích bảo mật/vận hành và retention phù hợp. Khi Nginx đứng sau load balancer, cấu hình Real IP chỉ tin proxy đã biết. Không dùng raw X-Forwarded-For làm danh tính đáng tin cậy hoặc ghi toàn bộ chuỗi proxy nếu không cần.

### 5.5. Request body và response headers

Nginx access log chuẩn không ghi body. Giữ nguyên nguyên tắc này trong production. Tránh bật debug module hoặc custom script để dump body vào error log.

Tương tự, không log Set-Cookie, response authorization headers hoặc dữ liệu response tùy ý. Nếu cần biết ứng dụng đã tạo session cookie, chỉ ghi một cờ set_cookie=present sau khi kiểm tra cơ chế log ở tầng có thể xử lý an toàn; không ghi giá trị cookie.

## 6. Lọc route và request không cần log chi tiết

Một số request có thể được bỏ khỏi access log hoặc chỉ ghi ở mức route label, nhưng cần cân nhắc yêu cầu audit, bảo mật và khả năng điều tra.

### 6.1. Bỏ health check khỏi access log

Health check có tần suất cao và ít giá trị chẩn đoán ở mức từng request. Có thể dùng map và điều kiện access_log:

```nginx
http {
    map $uri $loggable {
        default 1;
        /healthz 0;
        /readyz 0;
    }

    log_format safe_json escape=json
        '{"time":"$time_iso8601","route":"$uri","status":"$status"}';

    server {
        access_log /var/log/nginx/access.jsonl safe_json if=$loggable;
    }
}
```

Điều kiện if= của access_log có từ Nginx 1.7.0 và chỉ quyết định có ghi access log hay không. Nó không chặn request, không thay đổi response và không tắt error log.

Nếu health check cần audit hoặc cần theo dõi uptime, có thể giữ metric/monitor chuyên biệt thay vì ghi từng dòng access log.

### 6.2. Route nhạy cảm: dùng route template

Ví dụ map:

```nginx
map $uri $log_route {
    default "[unclassified]";
    ~^/api/v1/users/[^/]+$ "/api/v1/users/{id}";
    ~^/password-reset/[^/]+$ "/password-reset/{token}";
    ~^/invite/[^/]+$ "/invite/{token}";
}
```

Log route label thay vì path gốc. Nếu route có token ở path, template phải thay token bằng nhãn cố định.

### 6.3. Khi nào dùng access_log off?

Có thể tắt access log cho location chứa dữ liệu đặc biệt khi đã có một kênh audit an toàn khác:

```nginx
location = /internal/secret-callback {
    access_log off;
    proxy_pass http://callback_backend;
}
```

Nhưng access_log off chỉ tắt access log ở scope đó. Error log vẫn có thể ghi thông tin request khi xảy ra lỗi. Việc tắt access log cũng làm giảm khả năng điều tra và có thể xung đột yêu cầu audit. Không dùng nó như giải pháp duy nhất cho secret nằm trong URL; hãy sửa thiết kế truyền dữ liệu và bảo đảm log ở mọi tầng được xử lý.

### 6.4. Conditional logging không phải redaction

Điều kiện access_log ... if=$loggable chỉ chọn ghi hoặc không ghi một dòng. Nó không xóa token khỏi dòng log khi điều kiện đúng. Redaction vẫn phải nằm trong log format/map hoặc tầng xử lý log được thiết kế riêng.

### 6.5. Kế thừa access_log

Nếu location khai báo access_log, cấu hình ở cấp cha có thể không còn được kế thừa theo quy tắc Nginx. Khi dùng nhiều file log hoặc điều kiện lọc, kiểm tra nginx -T để bảo đảm location không vô tình bật lại format không an toàn hoặc bỏ mất audit log quan trọng.

## 7. Error log, debug log và các tầng khác

Access log có thể được thiết kế allowlist, nhưng error log được tạo bởi Nginx theo ngữ cảnh lỗi và không dùng cùng cơ chế log_format. Vì vậy, không thể giả định redaction trong access log cũng che được error log.

### 7.1. Error log có thể chứa request details

Một số lỗi upstream hoặc request có thể ghi:

- Client address.
- Server name.
- Request line hoặc URI.
- Upstream address.
- Host.
- Thông tin lỗi đọc/ghi request/response.

Nếu token nằm trong query hoặc path, một thông điệp error có thể vô tình chứa URL đó. Hãy tránh đưa secret vào URL và hạn chế quyền truy cập/retention của error log.

### 7.2. Không bật debug log kéo dài

Debug log có thể chứa nhiều chi tiết hơn đáng kể so với error log thông thường. Một số bản build cần tùy chọn `--with-debug` và có thể bật theo địa chỉ client qua `debug_connection`.

Chỉ bật debug trong khoảng thời gian ngắn, giới hạn nguồn truy cập, dùng dữ liệu thử nghiệm và tắt ngay sau điều tra. Không bật debug log rộng trên production có traffic thật chứa credential.

### 7.3. Không thể dùng map access log để che error log

Map tạo biến dùng trong cấu hình; nó không sửa nội dung error message do Nginx sinh ra. Không giả định map `$request_uri` sang route template sẽ thay đổi request URI trong error log.

Nếu error log có thể chứa URL nhạy cảm, giải pháp ưu tiên là loại bỏ secret khỏi URL ở phía client/API. Có thể áp dụng lọc/redaction trong pipeline collector như lớp phòng vệ bổ sung, nhưng không dựa vào collector để biến một thiết kế gửi secret trong URL thành an toàn.

### 7.4. Kiểm tra log của upstream và ứng dụng

Nginx có thể chuyển request tới backend; backend có thể ghi lại request URI, Authorization, cookie hoặc query string. Cấu hình access log an toàn ở gateway không ngăn ứng dụng ghi secret.

Rà soát các nơi sau:

- Framework HTTP access log.
- Middleware request/response logging.
- Exception stack trace và error handler.
- ORM/SQL query log có parameter nhạy cảm.
- APM agent và distributed tracing span attributes.
- WAF, API gateway, CDN và load balancer.
- Log collector, index pipeline, alert và dashboard.

Đặt redaction tại nguồn nếu công cụ hỗ trợ. Tắt capture header/body không cần thiết trong APM và tracing.

### 7.5. Header forwarding không phải redaction

`proxy_set_header` điều khiển header gửi tới upstream. Nó không tự động xóa header khỏi access log và cũng không che header trong log của ứng dụng.

Nếu backend cần Authorization để xác thực, vẫn chuyển tiếp header theo contract, nhưng không ghi giá trị đó vào log. Không xóa credential khỏi request chỉ để làm sạch log nếu điều đó phá vỡ xác thực.

### 7.6. Nếu secret đã xuất hiện trong log

Khi phát hiện credential trong log:

1. Xác định secret nào, ở hệ thống và khoảng thời gian nào.
2. Thu hẹp quyền truy cập và ngừng phát tán bản export/dashboard chứa secret.
3. Thu hồi hoặc rotate credential nếu còn hiệu lực và có nguy cơ bị truy cập.
4. Xác định file/index/backup/replica đã nhận dữ liệu.
5. Làm theo quy trình xử lý dữ liệu/incident của tổ chức để xóa hoặc hết hạn các bản lưu theo chính sách.
6. Sửa cấu hình ở mọi tầng tạo log và kiểm tra bằng dữ liệu giả lập.
7. Theo dõi lại sau deploy để bảo đảm secret không còn xuất hiện.

Không chỉ xóa một dòng khỏi dashboard rồi kết luận sự cố đã được xử lý; các bản sao và index có thể vẫn tồn tại.

## 8. Log pipeline, rotation và quyền truy cập

Bảo vệ log cần bao gồm cả quá trình từ Nginx ghi ra đĩa tới nơi lưu trữ và người đọc.

### 8.1. File permissions

File log nên chỉ cho user/group vận hành cần thiết đọc. Tránh quyền world-readable hoặc chia sẻ file log vào thư mục web root. Thư mục log cũng cần quyền phù hợp để người dùng không có quyền ghi có thể thay thế/symlink file.

Kiểm tra owner, group và mode sau khi cài đặt hoặc thay đổi log path. Với container, kiểm tra quyền volume mount và user chạy worker.

### 8.2. Log rotation

Nginx giữ file descriptor tới log đang mở. Khi logrotate đổi tên file, cần yêu cầu master/worker mở lại log file mới:

```bash
nginx -s reopen
```

Dùng đúng config/pid file của instance đang chạy. Nếu rotate mà không reopen, Nginx có thể tiếp tục ghi vào file đã được đổi tên, khiến collector đọc nhầm file hoặc dung lượng không giảm như mong đợi.

Một logrotate rule cần có postrotate gửi USR1 tới master process theo cách phù hợp với hệ thống. Không dùng copytruncate như lựa chọn mặc định nếu có thể dùng rename + reopen; copytruncate có thể mất hoặc nhân đôi dữ liệu trong lúc copy.

### 8.3. Container và orchestrator

Trong container, một mô hình phổ biến là ghi access/error log ra stdout/stderr để runtime hoặc node agent thu thập. Tránh vừa ghi file lớn trong container vừa thu stdout nếu không có kế hoạch quản lý hai bản sao.

Kiểm tra chính sách rotation của Docker/container runtime, Kubernetes node logging agent và log backend. Giới hạn dung lượng và retention để log không làm đầy disk của node.

### 8.4. Retention và deletion

Đặt retention theo mục đích vận hành, yêu cầu bảo mật và quy định của tổ chức. Không giữ log vô thời hạn chỉ vì storage rẻ. Xác định riêng thời hạn cho access log, error log, security event và audit log nếu mục tiêu khác nhau.

Khi cần xóa log chứa secret, xác định cả index, replica, export, backup và archive. Quy trình xóa phải phù hợp với chính sách dữ liệu và khả năng lưu trữ thực tế.

### 8.5. Truyền log an toàn

Nếu gửi log tới hệ thống tập trung:

- Dùng TLS/mTLS hoặc cơ chế bảo vệ transport của nền tảng.
- Xác thực agent/collector.
- Giới hạn quyền đọc theo nhóm và môi trường.
- Không cho dashboard public truy cập raw log.
- Ghi audit việc truy cập/export log nếu cần.
- Kiểm tra redaction tại collector như lớp phòng vệ thứ hai.
- Không gửi log chứa credential vào ticket/chat/email để nhờ điều tra.

### 8.6. Buffering và mất log

Nginx có thể buffer access log để giảm số lần ghi đĩa:

```nginx
access_log /var/log/nginx/access.jsonl safe_json buffer=32k flush=5s;
```

Buffering có thể cải thiện hiệu năng ghi log nhưng một phần dữ liệu trong buffer có thể mất nếu process dừng đột ngột trước khi flush. Chọn flush interval theo yêu cầu độ bền và tải. Không dùng buffering nếu hệ thống yêu cầu từng record phải được đẩy ngay lập tức mà chưa đánh giá hành vi.

## 9. Lab: tạo log an toàn và kiểm tra không lộ secret

Lab tạo Nginx riêng trên loopback. Endpoint minh họa nhận query token và Authorization/cookie giả; access log chỉ ghi route template và trạng thái credential. Mục tiêu là xác minh log không chứa giá trị bí mật dù request vẫn được xử lý.

Lab chạy trên Linux VM/container có Nginx và curl. Chỉ dùng token giả, không dùng credential thật.

### 9.1. Tạo thư mục và file log

```bash
mkdir -p safe-log-lab/logs
```

### 9.2. Tạo cấu hình Nginx

Tạo file `safe-log-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log warn;

events {
    worker_connections 256;
}

http {
    map $uri $log_route {
        default "[unclassified]";
        ~^/api/v1/users/[^/]+$ "/api/v1/users/{id}";
        ~^/password-reset/[^/]+$ "/password-reset/{token}";
        /healthz "/healthz";
    }

    map $http_authorization $auth_state {
        default "present";
        "" "absent";
    }

    map $http_cookie $cookie_state {
        default "present";
        "" "absent";
    }

    map $http_x_api_key $api_key_state {
        default "present";
        "" "absent";
    }

    map $arg_access_token $query_token_state {
        default "present";
        "" "absent";
    }

    map $uri $loggable {
        default 1;
        /healthz 0;
    }

    log_format safe_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"server":"$server_name",'
        '"route":"$log_route",'
        '"method":"$request_method",'
        '"status":"$status",'
        '"auth":"$auth_state",'
        '"cookie":"$cookie_state",'
        '"api_key":"$api_key_state",'
        '"query_token":"$query_token_state",'
        '"request_time":"$request_time"}';

    server {
        listen 127.0.0.1:18087;
        server_name localhost;

        access_log logs/access-safe.jsonl safe_json if=$loggable;

        location / {
            default_type text/plain;
            return 200 "ok\n";
        }
    }
}
```

Cấu hình chỉ bind loopback. Log không chứa `$request`, `$request_uri`, `$args`, `$http_authorization`, `$http_cookie`, `$http_x_api_key` hoặc `$arg_access_token`; chỉ ghi trạng thái hiện diện.

### 9.3. Kiểm tra và khởi động Nginx lab

Từ thư mục cha chứa `safe-log-lab`:

```bash
nginx -p "$PWD/safe-log-lab/" -c nginx.conf -t
nginx -p "$PWD/safe-log-lab/" -c nginx.conf
```

Chỉ tiếp tục khi `nginx -t` báo cấu hình hợp lệ. Nếu Nginx yêu cầu prefix tuyệt đối, dùng đường dẫn tuyệt đối tới thư mục lab.

### 9.4. Gửi request có query token giả

```bash
curl -i 'http://127.0.0.1:18087/password-reset/secret-path-token?access_token=FAKE_QUERY_TOKEN&view=full' \
  -H 'Authorization: Bearer FAKE_BEARER_TOKEN' \
  -H 'Cookie: session=FAKE_SESSION_COOKIE' \
  -H 'X-API-Key: FAKE_API_KEY'
```

Nginx trả 200 OK. Đọc log:

```bash
cat safe-log-lab/logs/access-safe.jsonl
```

Log mong đợi có route `/password-reset/{token}` và các trạng thái `present`. Nó không được chứa `FAKE_QUERY_TOKEN`, `FAKE_BEARER_TOKEN`, `FAKE_SESSION_COOKIE`, `FAKE_API_KEY` hoặc giá trị token nằm trong path.

### 9.5. Kiểm tra tự động không có secret giả trong log

```bash
if grep -E 'FAKE_QUERY_TOKEN|FAKE_BEARER_TOKEN|FAKE_SESSION_COOKIE|FAKE_API_KEY|secret-path-token' safe-log-lab/logs/access-safe.jsonl; then
    echo "FAIL: secret value found in access log"
    exit 1
else
    echo "PASS: no test secret found in access log"
fi
```

Nếu kiểm tra thất bại, tìm biến hoặc log format đang ghi raw request/URI/header. Chỉ tiếp tục sau khi xác định và sửa nguyên nhân.

### 9.6. Kiểm tra health check bị bỏ khỏi access log

```bash
curl -i http://127.0.0.1:18087/healthz
wc -l safe-log-lab/logs/access-safe.jsonl
```

Health check vẫn trả response nhưng không thêm dòng vào access log theo `if=$loggable`. Error log vẫn hoạt động; đây không phải cách tắt toàn bộ logging.

### 9.7. Kiểm tra cấu trúc JSON

Đọc file JSONL bằng công cụ kiểm tra JSON của môi trường hoặc pipeline ingest. Mỗi dòng phải là một JSON object hợp lệ. `escape=json` xử lý dấu quote/ký tự đặc biệt trong các giá trị được log; nó không thay thế redaction.

Trong lab, các trường động đã được giới hạn vào route label, method, status, request ID và các trạng thái present/absent. Nếu thêm User-Agent hoặc header tùy chỉnh để debug, hãy đánh giá dữ liệu và áp dụng allowlist/escape trước khi log.

### 9.8. Dừng lab

Dừng Nginx lab:

```bash
nginx -p "$PWD/safe-log-lab/" -c nginx.conf -s quit
```

Chỉ xóa thư mục lab sau khi xác nhận đúng đường dẫn và không còn log cần giữ.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Access log có token query | Format chứa `$request`, `$request_uri` hoặc `$args` | Chuyển sang route label hoặc `$uri` sau khi đánh giá path |
| Access log có Bearer token | Format chứa `$http_authorization` | Xóa biến raw; map thành present/absent |
| Access log có session cookie | Format chứa `$http_cookie` hoặc `$cookie_*` raw | Map trạng thái cookie; không ghi giá trị |
| Token không xuất hiện ở access log nhưng có trong error log | Error message ghi request URI | Tránh secret trong URL; giới hạn error log và collector |
| Log JSON bị hỏng | Dữ liệu client chứa quote/newline và format không escape | Dùng `escape=json`; vẫn redaction dữ liệu nhạy cảm |
| `$uri` vẫn lộ token | Token được đặt trong path | Map sang route template hoặc không ghi path chi tiết |
| `access_log off` nhưng log vẫn có request | Error log vẫn hoạt động hoặc location khác ghi access log | Kiểm tra cả access/error log và `nginx -T` |
| Map đã che nhưng log collector vẫn có secret | Secret được ghi ở tầng khác hoặc collector nhận raw header/body | Kiểm tra ứng dụng, WAF, CDN, APM, tracing và pipeline |
| Log có present nhưng vẫn lộ secret | Có format thứ hai ghi raw header | Tìm tất cả `access_log`, include và log middleware |
| Rotate log nhưng file cũ tiếp tục tăng | Nginx chưa reopen file | Gửi `nginx -s reopen` đúng instance/pid |
| File log bị đọc bởi user không liên quan | Owner/mode/group quá rộng | Sửa permissions và quyền truy cập collector |
| Log volume tăng đột biến | Ghi health check hoặc debug quá nhiều | Dùng điều kiện log, retention, sampling phù hợp và tắt debug |
| Không thấy access log ở container | Log đi stdout/stderr hoặc runtime collector | Kiểm tra cấu hình output và node agent |
| Secret đã vào backup/index | Redaction được thêm sau khi ingest | Thực hiện quy trình incident, rotate credential và xử lý bản sao |

### 10.1. Trình tự kiểm tra khi nghi ngờ log leak

1. Xác định secret và loại dữ liệu đã xuất hiện.
2. Kiểm tra `log_format` đang dùng và mọi `access_log` trong cấu hình hợp nhất.
3. Tìm `$request`, `$request_uri`, `$args`, `$arg_*`, `$remote_user`, `$http_authorization`, `$http_cookie` và `$http_*` khác.
4. Kiểm tra error log/debug log, upstream/app, CDN/WAF, APM và collector.
5. Thay raw fields bằng allowlist, route label hoặc presence state.
6. Dùng token giả để gửi request có query/header/path secret.
7. Tìm giá trị giả trong file log, error log và collector test.
8. Rotate/thu hồi credential nếu secret thật có nguy cơ bị lộ.
9. Kiểm tra quyền truy cập, retention, backup và export.

## 11. Checklist triển khai production

1. **Data inventory:** liệt kê token, cookie, API key, password, reset code, signed URL và dữ liệu cá nhân.
2. **Allowlist:** chỉ ghi trường cần cho vận hành; không log toàn bộ request/header.
3. **Request line:** không dùng `$request` nếu query có thể chứa secret.
4. **URI:** không dùng `$request_uri` hoặc `$args` trong log production khi chưa redaction.
5. **Path:** đánh giá `$uri`; thay token/ID nhạy cảm bằng route template.
6. **Headers:** không ghi `$http_authorization`, `$http_cookie`, `$http_x_api_key` hoặc custom credential headers.
7. **Cookie:** nếu cần, chỉ ghi trạng thái hiện diện; không ghi một phần giá trị.
8. **Query:** không log token, code, signature, password hoặc tham số tự do chứa dữ liệu cá nhân.
9. **JSON:** dùng `escape=json` cho JSON log; nhớ escape không phải redaction.
10. **Server identity:** ưu tiên `$server_name` cho virtual host đã cấu hình.
11. **Request ID:** dùng `$request_id` để tương quan; không dùng nó làm credential hay limiter key.
12. **Health check:** chỉ bỏ access log nếu monitoring/audit khác đáp ứng mục tiêu.
13. **Error log:** đánh giá khả năng chứa URI/request details; hạn chế debug log.
14. **Upstream:** kiểm tra framework/middleware có log raw URL, cookie, authorization hoặc body không.
15. **APM/WAF/CDN:** tắt capture không cần thiết và áp dụng redaction tại nguồn.
16. **Collector:** dùng redaction bổ sung, quyền truy cập hạn chế và transport an toàn.
17. **Rotation:** dùng rename + reopen, kiểm tra collector và filesystem.
18. **Retention:** đặt thời hạn lưu theo mục đích, không giữ vô thời hạn.
19. **Permissions:** giới hạn quyền file, dashboard, export và backup.
20. **Verification:** kiểm thử bằng secret giả, tìm trong access/error log và collector, xác nhận không có giá trị nhạy cảm.

## 12. Bài tập vận dụng có đáp án

**Câu 1.** Biến nào thường chứa request line và query string?

**Đáp án:** `$request`.

**Câu 2.** Khác nhau giữa `$request_uri` và `$uri` là gì?

**Đáp án:** `$request_uri` giữ original URI và query string; `$uri` là URI hiện tại đã normalize, không gồm query string.

**Câu 3.** `$args` có thể chứa dữ liệu gì?

**Đáp án:** Toàn bộ query string, có thể gồm token, signature, code hoặc dữ liệu cá nhân.

**Câu 4.** Vì sao không nên log `$http_authorization`?

**Đáp án:** Vì có thể chứa Bearer token, Basic credentials hoặc credential khác có thể dùng để truy cập hệ thống.

**Câu 5.** Cách ghi nhận request có cookie mà không ghi giá trị?

**Đáp án:** Dùng `map $http_cookie` để chuyển thành present hoặc absent.

**Câu 6.** `escape=json` có che token không?

**Đáp án:** Không. Nó escape ký tự để tạo JSON hợp lệ; secret vẫn được ghi nguyên vẹn nếu format tham chiếu biến raw.

**Câu 7.** Vì sao `$uri` chưa chắc an toàn?

**Đáp án:** Vì token hoặc email có thể nằm trong path, ví dụ /password-reset/<token>.

**Câu 8.** Cách tránh log token trong path?

**Đáp án:** Map URI sang route template như /password-reset/{token} hoặc bỏ log path chi tiết theo policy.

**Câu 9.** `access_log off` có tắt error log không?

**Đáp án:** Không. Nó chỉ tắt access log ở scope tương ứng; error log vẫn có thể ghi thông tin request.

**Câu 10.** Vì sao không nên bật debug log kéo dài?

**Đáp án:** Debug log có thể ghi nhiều chi tiết request/connection, tăng log volume và có nguy cơ lộ dữ liệu nhạy cảm.

**Câu 11.** Nginx map có tự che request URI trong error log không?

**Đáp án:** Không. Map tạo biến mới cho cấu hình sử dụng; nó không thay đổi nội dung error message Nginx tự sinh.

**Câu 12.** Vì sao cần kiểm tra log ứng dụng và APM sau khi đã che access log Nginx?

**Đáp án:** Vì upstream, middleware, tracing hoặc collector có thể vẫn ghi raw URL/header/body.

**Câu 13.** Khi logrotate đổi tên file log, cần làm gì để Nginx mở file mới?

**Đáp án:** Gửi tín hiệu reopen, thường dùng `nginx -s reopen` hoặc USR1 tới master process đúng instance.

**Câu 14.** Vì sao không nên log token dạng hash theo mặc định?

**Đáp án:** Hash vẫn có thể hỗ trợ correlation, kiểm tra từ điển với secret yếu hoặc liên kết dữ liệu; trạng thái present/absent thường đủ cho vận hành.

**Câu 15.** Làm sao xác minh cấu hình không ghi token?

**Đáp án:** Gửi request dùng secret giả ở query/header/path, sau đó tìm chuỗi giả trong access log, error log và log collector thử nghiệm.

**Câu 16.** Nếu secret thật đã xuất hiện trong log, bước nào cần xem xét?

**Đáp án:** Xác định phạm vi bản sao, hạn chế truy cập, thu hồi/rotate credential khi cần, xử lý index/backup theo quy trình và sửa mọi tầng tạo log.

## 13. Ghi nhớ khi vận hành

```text
Client request
  |
  | URL, query, headers
  v
Nginx
  |
  +--> Request processing --> Upstream application
  |
  +--> Safe access log
         |
         +--> Allowlisted route/method/status/timing
         +--> Credential presence only
         +--> No raw query/token/cookie
         |
         v
     Log collector
         |
         +--> Access control
         +--> Retention and rotation
         +--> Secondary redaction
         +--> Audit of access/export

Error/debug logs and application/APM logs need separate review.
```

Ba điều cần giữ rõ:

- **Không ghi secret ngay từ nguồn:** tránh `$request`, `$request_uri`, `$args` và raw credential headers trong access log.
- **Allowlist và chuẩn hóa:** dùng `map`, route template và trạng thái present/absent; `escape=json` chỉ bảo vệ cấu trúc JSON.
- **Bảo vệ toàn pipeline:** rà soát error/debug log, upstream, ứng dụng, CDN, APM, collector, quyền truy cập và retention.

**Kết luận:** Log hữu ích không cần chứa toàn bộ request. Nginx có thể ghi route đã chuẩn hóa, method, status, timing và request ID trong khi chỉ ghi trạng thái hiện diện của Authorization, cookie hoặc API key. Hãy tránh secret trong URL, dùng log format theo allowlist, kiểm tra error/debug log và các tầng upstream, sau đó xác minh bằng dữ liệu giả trước khi triển khai rộng. Nếu credential đã bị ghi, cần xử lý cả các bản sao trong index, export và backup theo quy trình của tổ chức.

## Tài liệu tham khảo

- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — Core functionality: map](https://nginx.org/en/docs/http/ngx_http_map_module.html)
- [Nginx — Core functionality: error_log](https://nginx.org/en/docs/ngx_core_module.html#error_log)
- [Nginx — ngx_http_core_module: access_log](https://nginx.org/en/docs/http/ngx_http_log_module.html#access_log)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [RFC 9110 — HTTP Semantics: URI and sensitive information considerations](https://www.rfc-editor.org/rfc/rfc9110.html)
