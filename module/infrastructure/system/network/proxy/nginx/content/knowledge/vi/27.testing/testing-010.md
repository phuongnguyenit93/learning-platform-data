# Kiểm thử cache, CORS, xác thực và giới hạn lưu lượng

Một cấu hình Nginx có thể vượt qua kiểm tra cú pháp nhưng vẫn làm lộ dữ liệu qua cache, chặn nhầm trình duyệt bằng CORS, cho phép truy cập khi xác thực sai hoặc giới hạn nhầm người dùng. Những lỗi này thường chỉ xuất hiện khi kiểm thử theo nhiều request, nhiều trạng thái người dùng, nhiều origin và tải đồng thời.

Bài kiểm thử cần xác nhận **hành vi quan sát được từ phía client và backend**. Với cache, phải chứng minh response nào được lưu, được dùng lại và được tách biệt giữa người dùng. Với CORS, phải xác nhận preflight và actual response có đúng header cho origin được phép. Với xác thực, phải kiểm tra cả trường hợp được phép, bị từ chối, token hết hạn và đường đi phụ. Với rate/concurrency limit, phải xác định request nào được chấp nhận, trì hoãn hoặc từ chối khi tải tăng.

Bài học thuộc chương **Kiểm thử** của module **NETWORK_PROXY_NGINX**. Bạn sẽ xây dựng test plan cho bốn nhóm tính năng thường được cấu hình ở Nginx reverse proxy: proxy cache, Cross-Origin Resource Sharing (CORS), authentication và rate/concurrency limiting. Nội dung dùng ví dụ Nginx, curl, trình duyệt và công cụ tạo tải trong môi trường lab; các ngưỡng và hostname minh họa cần được thay bằng giá trị của hệ thống thực tế.

Sau bài học, bạn có thể:

- Phân biệt cache MISS, HIT, BYPASS, EXPIRED, STALE và các trạng thái liên quan.
- Kiểm tra cache key, query string, host, cookie, Authorization và dữ liệu riêng tư.
- Kiểm thử CORS preflight, actual request, origin không được phép và credential.
- Phân biệt CORS với authentication/authorization.
- Kiểm thử Basic Auth hoặc xác thực qua auth_request.
- Kiểm tra rate limit, burst, delay, nodelay và concurrent connection limit.
- Đọc access log/header để xác định lý do request được phục vụ hoặc bị từ chối.
- Thiết kế test matrix, kiểm thử tải và checklist regression trước khi phát hành.

## 1. Phạm vi và nguyên tắc kiểm thử

### 1.1. Bốn nhóm tính năng và câu hỏi cần trả lời

| Nhóm | Câu hỏi trọng tâm | Bằng chứng cần thu thập |
|---|---|---|
| Cache | Response có được lưu và dùng lại đúng đối tượng không? | `X-Cache-Status`, response body/header, upstream hit count, cache log |
| CORS | Trình duyệt có được phép đọc response từ origin dự kiến không? | Preflight response, actual response headers, browser console |
| Authentication | Request thiếu/sai/hết hạn thông tin xác thực có bị chặn không? | Status code, `WWW-Authenticate`, auth service log, backend access log |
| Rate/concurrency limit | Request vượt ngưỡng có bị delay/reject đúng policy không? | Status code, response time, limit log/variable, request count |

Một request trả HTTP 200 chưa đủ chứng minh cấu hình đúng. Ví dụ response 200 có thể đến từ cache của user khác, CORS header có thể cho phép origin quá rộng, hoặc backend vẫn nhận request dù auth service đã từ chối.

### 1.2. Kiểm thử ở nhiều lớp

Một test case nên đối chiếu tối thiểu ba điểm:
1. **Client:** status, response headers, body và thời gian.
2. **Nginx:** access/error log, cache status, upstream status và timing.
3. **Backend/auth service:** request có tới backend không, user/context nào được nhận và backend trả gì.

Với CORS, thêm trình duyệt thật vì curl không thực thi chính sách same-origin của browser. Với rate limit, thêm phép đo theo thời gian và concurrency. Với cache, quan sát cả response body lẫn số lần backend được gọi.

### 1.3. Môi trường lab an toàn

Dùng hostname và backend thử nghiệm riêng, ví dụ:
- `proxy.test.example`: Nginx reverse proxy.
- `app.test.example`: frontend.
- `api.test.example`: API backend.
- `auth.test.example`: authentication service.

Tạo dữ liệu test có thể nhận biết, chẳng hạn `X-Origin-Instance`, `X-Test-User` hoặc một request counter do backend lab trả về. Không đưa token thật, cookie thật, dữ liệu cá nhân hoặc response riêng tư vào bài kiểm thử.

Không chạy load test, cache purge, credential brute force hoặc cấu hình cố ý gây quá tải trên production. Nếu phải kiểm thử production, cần test window, traffic profile và ngưỡng dừng đã được phê duyệt.

### 1.4. Chuẩn bị thông tin trước khi chạy test

Ghi lại:
- Nginx version và module được build.
- Virtual host/location đang kiểm thử.
- Cache zone, cache key và policy bypass/no-cache.
- Danh sách origin được phép.
- Cơ chế xác thực và nguồn identity.
- Rate key, rate, burst, connection limit và trạng thái dry-run.
- Proxy/load balancer phía trước và cấu hình Real IP.
- Log format, request ID và cách quan sát backend.

Các directive cần đặt đúng context. Ví dụ `proxy_cache_path`, `limit_req_zone`, `limit_conn_zone` và `map` thường khai báo trong `http`; các directive áp dụng request có thể nằm trong `server` hoặc `location`. Kiểm tra cấu hình thực tế bằng `nginx -T` thay vì chỉ đọc một file include.

## 2. Chuẩn bị công cụ và dữ liệu kiểm thử

### 2.1. Công cụ HTTP cơ bản

`curl` hữu ích để gửi request có header, cookie, method và body tùy chỉnh:

~~~bash
curl -i https://proxy.test.example/api/items
curl -i -H 'Origin: https://app.test.example' https://proxy.test.example/api/items
curl -i -X OPTIONS \
  -H 'Origin: https://app.test.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  https://proxy.test.example/api/items
~~~

Dùng `-i` để xem response headers; `-v` khi cần quan sát request/connection; `-w` để ghi thời gian; `-o` để lưu body. Trên Windows PowerShell, gọi `curl.exe` để tránh alias `curl` của PowerShell.

### 2.2. Trình duyệt

Dùng browser DevTools:
- Network: xem OPTIONS preflight và actual request.
- Headers: so sánh request Origin, Access-Control-Request-* và response Access-Control-*.
- Console: đọc lỗi CORS mà browser báo.
- Application/Storage: kiểm tra cookie, SameSite, Secure và credential.
- Disable cache: tắt cache phía browser khi đang đo proxy cache để không nhầm browser cache với Nginx cache.

`curl` có thể gửi header Origin nhưng không tự chặn JavaScript đọc response. Vì vậy, test CORS bằng curl chỉ kiểm tra header server trả về; phải có browser test để xác nhận hành vi của trình duyệt.

### 2.3. Công cụ tạo tải

Có thể dùng `hey`, `wrk`, `vegeta` hoặc `k6` để tạo request đồng thời và đo latency/status distribution. Chọn công cụ đã có trong lab, cố định số worker, concurrency, duration và request rate để kết quả có thể lặp lại.

Không dùng số lượng kết nối rất lớn ngay từ đầu. Bắt đầu với tải thấp, tăng dần và theo dõi CPU, memory, file descriptor, connection, backend load và error rate. Dừng test nếu hệ thống vượt ngưỡng bảo vệ đã đặt.

### 2.4. Backend quan sát được

Một backend lab hữu ích có thể trả:
- Tên instance xử lý request.
- Bộ đếm số lần request tới backend.
- User/test identity từ header đã xác thực.
- Một response public và một response private.
- Response chậm hoặc body lớn có thể kiểm soát.
- Header Cache-Control, Vary, Set-Cookie theo test case.

Dữ liệu động nên có marker để phát hiện cache. Ví dụ backend tăng `X-Origin-Count` mỗi lần được gọi; nếu Nginx trả cùng marker qua nhiều request thì có thể response được cache. Kết hợp với `$upstream_cache_status` để tránh suy luận chỉ từ body.

## 3. Ma trận tổng thể và tiêu chí đạt

### 3.1. Test matrix

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Cache | Request đầu MISS, request sau HIT | Backend được gọi ở lần đầu; lần sau được phục vụ từ cache |
| Cache | Query string hoặc Host khác | Cache key tách biệt theo policy |
| Cache | Authorization/cookie private | Response không bị chia sẻ giữa user |
| Cache | Bypass/no-cache | Request bypass lookup hoặc không lưu theo đúng cấu hình |
| Cache | Expire/revalidate/stale | Hành vi khớp TTL và stale policy |
| CORS | Origin allowlist | ACAO trả đúng origin được phép |
| CORS | Origin không được phép | Không có ACAO hợp lệ; browser chặn JavaScript đọc response |
| CORS | Preflight OPTIONS | Status và allow-method/header/max-age đúng |
| CORS | Credentials | Origin cụ thể, credentials header và cookie policy hợp lệ |
| Auth | Không credential/sai credential | 401 hoặc 403 theo cơ chế |
| Auth | Credential hợp lệ/hết hạn | Được phép hoặc bị từ chối đúng |
| Auth | Đường dẫn bypass/public | Chỉ endpoint dự kiến public |
| Limit | Dưới rate | Request được xử lý bình thường |
| Limit | Vượt rate trong burst | Delay hoặc reject theo cấu hình |
| Limit | Vượt connection limit | Request/connections vượt ngưỡng bị từ chối |
| Limit | Sau thời gian hồi phục | Request lại được chấp nhận |
| Limit | Nhiều replica/proxy | Hành vi phù hợp phạm vi shared zone từng instance |

### 3.2. Điều kiện PASS

Một nhóm test chỉ PASS khi:
- Status/header/body đúng policy.
- Backend được gọi đúng số lần và đúng identity.
- Không rò dữ liệu giữa host, tenant, user hoặc origin.
- Log cho phép giải thích kết quả.
- Hành vi lặp lại được khi chạy lại.
- Các test âm tính (deny/bypass/limit) cũng được kiểm tra.

Ghi rõ test case nào chạy trên standalone và test case nào chạy qua Ingress Controller nếu kiến trúc có cả hai. Không giả định controller dùng cùng annotation hoặc semantics với cấu hình Nginx trực tiếp.

## 4. Kiểm thử proxy cache

### 4.1. Hiểu các trạng thái cache

Nginx cung cấp biến `$upstream_cache_status` để quan sát trạng thái cache của request:

| Trạng thái | Ý nghĩa khi kiểm thử |
|---|---|
| `MISS` | Không tìm thấy object phù hợp; Nginx gọi upstream để lấy response |
| `HIT` | Response được lấy từ cache |
| `BYPASS` | Request bỏ qua cache lookup theo điều kiện cấu hình |
| `EXPIRED` | Object đã hết hạn; Nginx cần kiểm tra lại/lấy response từ upstream |
| `STALE` | Nginx phục vụ object cũ theo stale policy |
| `UPDATING` | Có thể phục vụ object cũ trong khi một request khác cập nhật cache |
| `REVALIDATED` | Object được xác nhận còn hợp lệ qua cơ chế revalidation |

Trạng thái quan sát được phụ thuộc cấu hình, cache metadata và tình huống request. Không suy luận chỉ từ status 200; hãy ghi `$upstream_cache_status` vào response header lab và access log.

### 4.2. Cấu hình cache mẫu cho nội dung public

Khai báo cache zone trong context `http`:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:20m
        max_size=1g
        inactive=60m
        use_temp_path=off;

    upstream api_backend {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
        keepalive 32;
    }

    server {
        listen 80;
        server_name proxy.test.example;

        location /public/ {
            proxy_cache api_cache;
            proxy_cache_key "$scheme|$request_method|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 1m;
            proxy_cache_lock on;

            add_header X-Cache-Status $upstream_cache_status always;

            proxy_set_header Host $host;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_pass http://api_backend;
        }
    }
}
~~~

Ví dụ dùng TTL minh họa. Thư mục cache phải tồn tại/được Nginx tạo theo quyền phù hợp và có dung lượng đủ. Trong production, đánh giá filesystem, eviction, cache key, upstream headers và nội dung có được phép chia sẻ hay không.

`proxy_cache_methods` mặc định cache GET và HEAD. Chỉ thêm method khác khi đã thiết kế semantics an toàn; không cache POST chỉ vì muốn tăng hit ratio. Cache key phải phân biệt các request có thể trả nội dung khác nhau.

### 4.3. Test MISS rồi HIT

Chạy cùng một request hai lần:

~~~bash
curl -si https://proxy.test.example/public/catalog | findstr /I "HTTP X-Cache-Status"
curl -si https://proxy.test.example/public/catalog | findstr /I "HTTP X-Cache-Status"
~~~

Kết quả dự kiến nếu response đủ điều kiện cache:
- Lần đầu: `X-Cache-Status: MISS`; Nginx gọi backend.
- Lần hai: `X-Cache-Status: HIT`; backend không cần tạo response mới.
- Body và các header có thể cache phải giống nội dung lần đầu trong thời gian TTL.

Nếu cả hai lần đều MISS, kiểm tra upstream `Cache-Control`, `Expires`, `Set-Cookie`, `Vary`, status code, `proxy_cache_valid`, cache key, quyền thư mục và cache zone. Cũng kiểm tra có `proxy_cache_bypass` hoặc `proxy_no_cache` đang kích hoạt không.

Nếu cả hai lần đều HIT, cache có thể đã được làm nóng bởi test trước. Dùng một key duy nhất chưa từng gọi, ví dụ query test ngẫu nhiên, hoặc xóa cache trong lab theo quy trình kiểm soát. Không purge cache production chỉ để làm một test đơn lẻ.

### 4.4. Kiểm thử cache key

Cache key phải chứa mọi yếu tố có thể làm thay đổi response. Test lần lượt:
- Hai host khác nhau nếu cùng Nginx phục vụ nhiều virtual host.
- Hai path khác nhau.
- Cùng path nhưng query string khác.
- Method khác nhau nếu policy cho phép cache method ngoài GET/HEAD.
- Header/ngôn ngữ khác nhau nếu backend dùng `Vary`.
- Scheme HTTP và HTTPS nếu response phụ thuộc scheme.

Với ví dụ key ở trên, `$host`, `$request_method` và `$request_uri` được đưa vào key. `$request_uri` gồm path và query string. Nếu cố ý bỏ query string hoặc một thành phần khỏi key để tăng hit ratio, phải chứng minh thành phần đó không ảnh hưởng nội dung, quyền truy cập hoặc tenant.

Không dùng cache key rút gọn theo cách làm hai user/tenant nhận chung response riêng tư. Cache key chứa `$host` cũng không thay thế kiểm thử Host header validation; hãy chỉ nhận các hostname hợp lệ ở server block.

### 4.5. Kiểm thử dữ liệu riêng tư và cache bypass

Một cấu hình bảo thủ có thể bỏ qua cache khi request có Authorization hoặc cookie session:

~~~nginx
location /api/ {
    proxy_cache api_cache;
    proxy_cache_key "$scheme|$request_method|$host|$request_uri";

    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache $http_authorization $cookie_session $upstream_http_set_cookie;

    proxy_cache_valid 200 5m;
    add_header X-Cache-Status $upstream_cache_status always;

    proxy_pass http://api_backend;
}
~~~

Hai directive có vai trò khác nhau:
- `proxy_cache_bypass`: không đọc response từ cache cho request thỏa điều kiện.
- `proxy_no_cache`: không lưu response upstream vào cache cho request thỏa điều kiện.

Đối với nội dung cá nhân, thường cần cả hai: nếu chỉ ngăn lưu nhưng vẫn đọc cache thì user có thể nhận response đã được lưu trước đó; nếu chỉ bypass đọc mà vẫn lưu thì response riêng tư có thể được lưu cho request sau. Kiểm tra cả header/cache policy do upstream trả về và không dùng `proxy_ignore_headers` để vô tình bỏ qua chỉ thị bảo mật.

### 4.6. Test cách ly user và tenant

Tạo hai danh tính test có nội dung khác nhau:
1. User A gọi endpoint private với Authorization/cookie A.
2. Xác nhận backend trả marker A và response không bị cache.
3. User B gọi cùng URL với Authorization/cookie B.
4. Xác nhận backend trả marker B.
5. User A gọi lại và vẫn nhận marker A.
6. Request không có credential phải bị auth layer từ chối.

PASS khi không có response của A được trả cho B hoặc ngược lại, và log cho thấy cache bypass/no-cache đúng policy. Chỉ kiểm tra status 200 là chưa đủ; phải so sánh body/marker và backend identity.

### 4.7. Kiểm thử Cache-Control, Set-Cookie và Vary

Nginx cache có thể xét các header response từ upstream như `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` và `X-Accel-Expires`. Tạo backend test trả lần lượt:
- `Cache-Control: public, max-age=60`.
- `Cache-Control: private` hoặc `no-store`.
- `Set-Cookie`.
- `Vary: Accept-Language`.
- `Vary: *`.

Quan sát response có được cache, TTL thực tế và key variant. Đừng mặc định `proxy_cache_valid` cho phép lưu mọi response bất kể chỉ thị upstream; cũng không tắt xử lý các header này khi chưa đánh giá rủi ro. Nếu response có `Set-Cookie` hoặc dữ liệu private, xác nhận chính sách cache rõ ràng trước khi cho phép chia sẻ.

### 4.8. Kiểm thử EXPIRED, revalidation và stale

Đặt TTL ngắn trong lab để test:
- Request đầu MISS, request sau HIT.
- Chờ quá TTL rồi gọi lại: quan sát EXPIRED và request upstream.
- Nếu upstream hỗ trợ ETag/Last-Modified, kiểm tra revalidation và trạng thái REVALIDATED khi phù hợp.
- Khi upstream tạm lỗi, kiểm tra `proxy_cache_use_stale` chỉ phục vụ stale cho điều kiện được phép.
- Nếu dùng background update, xác nhận request được phục vụ stale trong lúc cập nhật và lần sau nhận object mới.

Ví dụ policy stale:

~~~nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
proxy_cache_background_update on;
proxy_cache_revalidate on;
~~~

Stale có thể cải thiện availability nhưng không phù hợp cho mọi dữ liệu. Không phục vụ stale cho dữ liệu số dư, quyền truy cập hoặc thông tin cần tính mới nếu nghiệp vụ không cho phép. Kiểm thử TTL, stale window và nội dung trả về khi upstream phục hồi.

### 4.9. Kiểm thử cache stampede và cache lock

Khi nhiều client cùng yêu cầu một key vừa hết hạn, nhiều request có thể đồng thời tới upstream nếu không có cơ chế phối hợp. Với `proxy_cache_lock on`, một request được phép đi lấy object trong khi request khác chờ hoặc theo policy lock timeout.

Tạo một endpoint backend chậm, xóa/làm lạnh key trong lab rồi gửi nhiều request cùng URL. Quan sát:
- Backend nhận bao nhiêu request.
- Request chờ cache lock mất bao lâu.
- Response status/body có giống nhau không.
- `proxy_cache_lock_timeout` và `proxy_cache_lock_age` có làm request rơi vào upstream riêng hay không.

Không dùng cache lock để che backend quá chậm; theo dõi cả latency phía client và upstream.

## 5. Kiểm thử CORS

### 5.1. CORS giải quyết vấn đề gì?

CORS là cơ chế browser kiểm soát việc JavaScript từ một origin đọc response của origin khác. Origin gồm scheme, host và port. Ví dụ `https://app.test.example` và `https://api.test.example` là hai origin khác nhau dù cùng domain gốc.

CORS không phải authentication hoặc authorization:
- CORS không xác minh user là ai.
- CORS không chặn mọi client ngoài browser; curl hoặc server-to-server client vẫn có thể gửi request.
- CORS chủ yếu quyết định browser có cho script đọc response cross-origin hay không.
- Backend vẫn phải xác thực danh tính và quyền truy cập dữ liệu.

### 5.2. Simple request và preflight

Một số request cross-origin có thể được gửi mà không cần preflight nếu đáp ứng điều kiện của Fetch/CORS. Những request dùng method/header/content type không thuộc nhóm simple thường khiến browser gửi OPTIONS preflight trước.

Preflight thường có:
- `Origin`: origin của trang gọi API.
- `Access-Control-Request-Method`: method mà browser muốn dùng.
- `Access-Control-Request-Headers`: danh sách header mà request thật muốn gửi.

Server cần phản hồi bằng các header Access-Control-* phù hợp. Nếu preflight không được chấp nhận, browser thường không gửi actual request.

### 5.3. Cấu hình allowlist origin

Dùng `map` trong context `http` để chỉ phản hồi các origin đã cho phép:

~~~nginx
http {
    map $http_origin $cors_allow_origin {
        default "";
        "~^https://app\.test\.example$"   $http_origin;
        "~^https://admin\.test\.example$" $http_origin;
    }

    server {
        listen 443 ssl;
        server_name api.test.example;

        location /api/ {
            if ($request_method = OPTIONS) {
                return 204;
            }

            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Methods "GET, POST, PUT, DELETE, OPTIONS" always;
            add_header Access-Control-Allow-Headers "Authorization, Content-Type, X-Request-ID" always;
            add_header Access-Control-Max-Age 600 always;
            add_header Vary Origin always;

            proxy_pass http://api_backend;
        }
    }
}
~~~

`map` tạo giá trị ACAO chỉ khi Origin khớp allowlist. Với origin không khớp, biến rỗng nên header `Access-Control-Allow-Origin` không được gửi. OPTIONS được trả 204 ở ví dụ; origin không được phép vẫn không nhận ACAO hợp lệ nên browser không cho JavaScript tiếp tục flow cross-origin.

Ví dụ này là skeleton để kiểm thử, không phải policy hoàn chỉnh cho mọi ứng dụng. Cần xác minh method/header thực tế, authentication, cookie và `add_header` inheritance trong cấu hình đầy đủ.

### 5.4. Kiểm thử preflight bằng curl

~~~bash
curl -i -X OPTIONS https://api.test.example/api/items \
  -H 'Origin: https://app.test.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type,x-request-id'
~~~

Với origin được phép, kiểm tra:
- Status preflight thành công theo policy, ví dụ 204.
- `Access-Control-Allow-Origin` đúng chính xác `https://app.test.example`.
- `Access-Control-Allow-Methods` có POST.
- `Access-Control-Allow-Headers` cho phép Authorization, Content-Type và X-Request-ID.
- `Access-Control-Max-Age` đúng giới hạn mong muốn.
- `Vary: Origin` được giữ để cache trung gian không dùng response CORS sai origin.

Nếu browser gửi một requested header không nằm trong allowlist, preflight phải không cho phép header đó. Không phản chiếu mù quáng mọi giá trị `Access-Control-Request-Headers` từ client.

### 5.5. Kiểm thử origin không được phép

~~~bash
curl -i -X OPTIONS https://api.test.example/api/items \
  -H 'Origin: https://evil.test.invalid' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization'
~~~

Kết quả cần xác nhận:
- Không có ACAO hợp lệ cho origin lạ.
- Không phản chiếu origin lạ vào response.
- Browser không gửi actual request sau preflight bị từ chối.
- API vẫn thực thi authentication/authorization độc lập nếu client gọi trực tiếp.

Một response OPTIONS 204 không tự có nghĩa CORS được cho phép. Browser kiểm tra các Access-Control-* headers mới quyết định có tiếp tục hay không.

### 5.6. Kiểm thử actual request

Gửi request có Origin:

~~~bash
curl -i https://api.test.example/api/items \
  -H 'Origin: https://app.test.example'
~~~

Kiểm tra actual response cũng có `Access-Control-Allow-Origin` phù hợp. Chỉ thêm CORS header vào OPTIONS mà quên response GET/POST là lỗi phổ biến: preflight thành công nhưng JavaScript vẫn không đọc được response thật.

Thực hiện thêm browser test:
1. Mở trang từ `https://app.test.example`.
2. Gọi API ở `https://api.test.example`.
3. Kiểm tra Network xem OPTIONS và actual request có xuất hiện.
4. Kiểm tra Console và response headers.
5. Lặp lại từ origin không được phép.

### 5.7. Kiểm thử credentials và cookie

Nếu browser gửi credential như cookie hoặc HTTP authentication:
- Response cần `Access-Control-Allow-Credentials: true`.
- `Access-Control-Allow-Origin` phải là origin cụ thể, không dùng `*`.
- Cookie phải đáp ứng thuộc tính Domain/Path/Secure/SameSite và chính sách third-party cookie của browser.
- Frontend phải bật chế độ credentials tương ứng, ví dụ `fetch(..., { credentials: "include" })`.

Ví dụ header response cho credentialed request:

~~~nginx
add_header Access-Control-Allow-Origin $cors_allow_origin always;
add_header Access-Control-Allow-Credentials "true" always;
add_header Vary Origin always;
~~~

Không trả `Access-Control-Allow-Credentials: true` cùng `Access-Control-Allow-Origin: *`. Nếu allowlist động, kiểm tra origin được phản hồi chính xác và `Vary: Origin` được giữ. CORS không thay thế kiểm tra session/token ở backend.

### 5.8. Kiểm thử CORS kết hợp authentication

Preflight OPTIONS thường không mang cookie/Authorization theo cách actual request sử dụng, vì vậy auth middleware có thể vô tình trả 401 cho OPTIONS. Kiểm tra:
- OPTIONS được xử lý trước auth gate khi policy yêu cầu.
- Actual GET/POST vẫn bắt buộc xác thực.
- Origin lạ không được nhận ACAO dù preflight endpoint trả 204.
- Không có route private nào vô tình được mở chỉ vì cho OPTIONS đi qua.
- Auth service không được gọi cho preflight nếu thiết kế không yêu cầu.

Một pattern là trả lời OPTIONS ở location phù hợp trước khi áp dụng `auth_request`, nhưng phải bảo đảm response preflight chỉ công bố đúng method/header/origin được phép. Test cả request trực tiếp từ client ngoài browser để chứng minh backend vẫn yêu cầu xác thực.

### 5.9. Vary và cache trung gian

Nếu response CORS thay đổi theo Origin, cache HTTP trung gian phải biết response phụ thuộc Origin. Dùng `Vary: Origin` và kiểm tra CDN/shared cache có tôn trọng Vary hay không. Nếu cache cả preflight OPTIONS, response có thể phụ thuộc thêm `Access-Control-Request-Method` và `Access-Control-Request-Headers`; cần thiết kế Vary/cache key tương ứng hoặc không cache preflight ở shared cache.

Kiểm tra CORS cả khi response là cache HIT và cache MISS. Một response được cache với ACAO của origin A không được dùng để cấp ACAO cho origin B. Cấu hình cache và CORS phải được kiểm thử như một hệ thống phối hợp.

### 5.10. Lưu ý về add_header inheritance

Trong Nginx, `add_header` ở cấp thấp hơn có quy tắc kế thừa: các directive `add_header` từ cấp trên chỉ được kế thừa khi cấp hiện tại không khai báo `add_header` nào. Khi thêm CORS header trong `location`, các header bảo mật khai báo ở `server` có thể không còn được kế thừa như mong đợi.

Kiểm tra response thực tế sau mọi thay đổi. Nếu cần header bảo mật ở nhiều location, tổ chức include/cấu hình nhất quán và kiểm tra version hỗ trợ `add_header_inherit` nếu định dùng directive đó. Đừng giả định một header có trong cấu hình cha chắc chắn xuất hiện ở mọi response.

## 6. Kiểm thử authentication

### 6.1. Phân biệt authentication và authorization

- **Authentication:** xác minh danh tính, ví dụ Basic Auth, session cookie, bearer token hoặc external identity provider.
- **Authorization:** quyết định danh tính đó được phép thực hiện hành động nào trên tài nguyên.
- **Access control ở Nginx:** có thể chặn theo IP, method, path hoặc kết quả từ auth subrequest; backend vẫn cần kiểm tra quyền nghiệp vụ.

Test cần xác nhận request bị từ chối ở đúng lớp và backend không nhận request khi edge đã quyết định deny. Nếu Nginx chỉ proxy request tới backend rồi backend tự trả 401, đó là một luồng khác với việc Nginx chặn trước proxy.

### 6.2. Kiểm thử Basic Auth

Cấu hình lab:

~~~nginx
server {
    listen 443 ssl;
    server_name proxy.test.example;

    location /private/ {
        auth_basic "Restricted area";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://app_backend;
    }
}
~~~

File password nên được tạo bằng công cụ phù hợp như `htpasswd`, dùng hash scheme được Nginx/OpenSSL hỗ trợ. Không lưu plaintext password hoặc commit file credential vào repository. Basic Auth chỉ gửi an toàn qua TLS; không dùng trên HTTP công khai.

### 6.3. Test allow và deny cho Basic Auth

Chạy các ca:

~~~bash
# Không gửi credential
curl -si https://proxy.test.example/private/report

# Gửi credential hợp lệ của tài khoản lab
curl -si -u labuser:lab-password https://proxy.test.example/private/report

# Gửi credential sai
curl -si -u labuser:wrong-password https://proxy.test.example/private/report
~~~

Kết quả dự kiến:
- Không credential: 401 và có `WWW-Authenticate`.
- Credential hợp lệ: request được proxy tới backend, trả response theo ứng dụng.
- Credential sai: 401; backend không nhận request private.

Không đặt password thật trong script, CI log hoặc lịch sử shell. Dùng secret injection của test runner và tài khoản lab có quyền tối thiểu.

### 6.4. Kiểm thử auth_request

Với external auth service, Nginx có thể gửi subrequest tới endpoint xác thực trước khi proxy request chính:

~~~nginx
location /private/ {
    auth_request /_auth;
    auth_request_set $auth_user $upstream_http_x_authenticated_user;
    proxy_set_header X-Authenticated-User $auth_user;
    proxy_pass http://app_backend;
}

location = /_auth {
    internal;
    proxy_pass http://auth_backend/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Original-URI $request_uri;
    proxy_set_header X-Original-Method $request_method;
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Cookie $http_cookie;
}
~~~

Endpoint `/_auth` được đánh dấu internal nên client không gọi trực tiếp qua URL. Auth service trả 2xx để cho phép; 401 hoặc 403 để từ chối; các status khác thường được xem là lỗi xác thực và có thể làm request chính thất bại. Kiểm tra module `auth_request` có trong build Nginx bằng `nginx -V` và kiểm tra đúng endpoint/method mà auth service yêu cầu.

### 6.5. Test các trạng thái auth subrequest

| Kết quả auth service | Kết quả mong đợi ở request chính |
|---|---|
| 2xx | Cho phép request đi tiếp tới backend |
| 401 | Từ chối; client cần xác thực |
| 403 | Từ chối; danh tính không có quyền |
| 5xx hoặc timeout | Xử lý như lỗi auth dependency; không được âm thầm cho qua |

Chạy test với token hợp lệ, token sai chữ ký, token hết hạn, thiếu token, session bị thu hồi và auth service không khả dụng. Đối chiếu:
- Status client nhận.
- Số lần auth service được gọi.
- Backend có nhận request hay không.
- Header identity có được chuyển tiếp đúng không.
- Error log có phân biệt auth denial với auth service failure không.

Không cấu hình fail-open cho endpoint private nếu chưa có threat model và quyết định nghiệp vụ rõ ràng. Khi auth service down, fail-closed thường bảo vệ dữ liệu tốt hơn nhưng có thể làm giảm availability; phải thiết kế dependency và alert tương ứng.

### 6.6. Kiểm thử public path và bypass

Nếu có endpoint public như `/health` hoặc static asset, chỉ bỏ auth tại location cụ thể:

~~~nginx
location = /health {
    auth_basic off;
    auth_request off;
    return 200 "ok";
}

location /private/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/.htpasswd;
    proxy_pass http://app_backend;
}
~~~

Test:
- `/health` được truy cập theo policy.
- `/private/report` vẫn yêu cầu credential.
- `/private/../health`, encoded path, trailing slash và path gần giống không tạo đường bypass.
- Rewrite/internal redirect không vô tình chuyển request private sang location public.

Không dùng một điều kiện rộng kiểu `if` hoặc prefix dễ nhầm để mở toàn bộ route. Kiểm tra location matching và normalization bằng `nginx -T` cùng request thực tế.

### 6.7. Kiểm thử kết hợp auth và cache

Đối với response private, mặc định không chia sẻ cache giữa user. Test hai user cùng gọi một URI và xác nhận body/identity không bị lẫn. Nếu có lý do cache authenticated response, phải thiết kế cache key theo identity đã được xác thực và kiểm soát lưu trữ/TTL/invalidation rất chặt.

Không dùng raw bearer token hoặc session ID làm metric label. Nếu cần cache theo user, đánh giá rủi ro dữ liệu, quyền đọc cache, logout/revocation, invalidation và khả năng token rotation. Thường an toàn hơn là bypass/no-cache cho request có Authorization hoặc session cookie.

### 6.8. Ma trận authentication regression

| Test | Input | Kết quả cần xác nhận |
|---|---|---|
| No credential | Không Authorization/cookie | 401 hoặc policy deny |
| Invalid credential | Password/token sai | 401; backend không nhận request private |
| Expired credential | Token hết hạn/session hết hạn | Deny theo policy |
| Revoked session | Session đã logout/revoke | Deny; không dùng auth cache cũ |
| Valid identity | Credential hợp lệ | Cho qua và truyền identity đúng |
| Insufficient permission | User hợp lệ nhưng không có quyền | 403 hoặc backend authorization deny |
| Auth service unavailable | Timeout/5xx | Fail-closed hoặc policy đã phê duyệt |
| Public endpoint | Health/static route được chọn | Chỉ endpoint dự kiến public |
| Private endpoint variants | Encoded path, trailing slash, method khác | Không có bypass |
| CORS preflight | OPTIONS không credential | Preflight theo policy; actual request vẫn cần auth |

## 7. Kiểm thử rate limiting và connection limiting

### 7.1. Phân biệt rate limit và connection limit

- **Rate limiting** giới hạn tốc độ request theo một key, ví dụ số request/giây trên mỗi client IP.
- **Connection limiting** giới hạn số kết nối/request đồng thời theo key.
- Một client có thể gửi nhiều request tuần tự với rate cao nhưng ít connection đồng thời; ngược lại, nhiều request chậm có thể giữ nhiều connection dù request rate thấp.

Không dùng `limit_conn` để thay thế `limit_req` hoặc ngược lại. Chọn loại giới hạn theo tài nguyên cần bảo vệ: request processing, worker connection, upstream capacity hoặc backend concurrency.

### 7.2. Cấu hình limit_req và limit_conn mẫu

Khai báo zone trong context `http`:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip_rate:10m
        rate=5r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    server {
        listen 80;
        server_name proxy.test.example;

        location /api/ {
            limit_req zone=per_ip_rate burst=10 nodelay;
            limit_req_status 429;

            limit_conn per_ip_conn 20;
            limit_conn_status 429;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Trong ví dụ:
- `limit_req_zone` tạo shared memory zone tên `per_ip_rate`, với tốc độ cơ sở 5 request/giây cho mỗi key.
- `burst=10` cho phép một lượng request vượt tốc độ cơ sở được xử lý theo hàng đợi/burst policy.
- `nodelay` cho phép request nằm trong burst được chuyển tiếp ngay, thay vì trì hoãn để làm phẳng tốc độ.
- `limit_conn_zone` lưu bộ đếm kết nối theo key; `limit_conn` đặt ngưỡng đồng thời.
- `limit_req_status` và `limit_conn_status` đặt status trả về khi request bị giới hạn; ví dụ dùng 429.

Các giá trị 5r/s, burst 10 và 20 connection chỉ để minh họa. Chọn key, rate, burst và concurrency theo hành vi client hợp lệ, backend capacity và SLO.

### 7.3. Hiểu burst, delay và nodelay

`limit_req` dùng thuật toán leaky bucket để làm phẳng tốc độ:
- Request trong giới hạn cơ sở được xử lý bình thường.
- Request vượt rate nhưng còn trong burst có thể được trì hoãn để tuân thủ tốc độ.
- Khi vượt cả rate và burst, request bị từ chối.
- Với `nodelay`, request trong burst được xử lý ngay; lượng burst đã dùng vẫn ảnh hưởng khả năng chấp nhận các request tiếp theo cho tới khi bucket phục hồi.

Vì vậy, `burst=10 nodelay` không có nghĩa client được gửi vô hạn 10 request/giây miễn phí. Nó cho phép một cụm request ngắn đi qua ngay, sau đó bucket vẫn cần thời gian hồi phục. Kiểm thử theo chuỗi request có thời gian rõ ràng thay vì chỉ gửi một đợt rồi kết luận.

### 7.4. Kiểm thử dưới rate và vượt rate

Dùng một endpoint lab có thể nhận nhiều request nhanh:

~~~bash
# Gửi một request đơn
curl -si https://proxy.test.example/api/ping

# Gửi một chuỗi request để quan sát status và delay
for i in $(seq 1 30); do
  curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' \
    https://proxy.test.example/api/ping
done
~~~

Kết quả cần quan sát:
- Request dưới ngưỡng trả status của ứng dụng.
- Request trong burst có thể được delay nếu không dùng `nodelay`.
- Request vượt burst bị từ chối với status đã cấu hình, ví dụ 429.
- Sau khi chờ bucket hồi phục, request hợp lệ được chấp nhận trở lại.

### 7.5. Kiểm thử dry-run trước khi enforce

Nginx hỗ trợ chế độ dry-run cho limit request ở các phiên bản phù hợp:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=10;
            limit_req_dry_run on;
            limit_req_status 429;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Ở dry-run, request lẽ ra bị delay/reject được ghi nhận theo trạng thái dry-run nhưng không bị giới hạn thực tế. Dùng log/biến `$limit_req_status` để đánh giá false positive trên traffic quan sát được trước khi bật enforce. Kiểm tra Nginx version hỗ trợ directive này.

Sau khi ngưỡng ổn định:
1. Tắt dry-run trong thay đổi đã review.
2. Theo dõi 429, delay, backend load và client retry.
3. Điều chỉnh rate/burst nếu có nhóm client hợp lệ bị giới hạn nhầm.
4. Giữ lại dashboard để phát hiện thay đổi traffic pattern.

### 7.6. Kiểm thử limit_conn bằng request chậm

Để test concurrency, dùng endpoint backend cố ý chờ vài giây rồi mới trả response. Gửi nhiều request song song cùng key:
- Một số request được chấp nhận tới ngưỡng.
- Request vượt giới hạn đồng thời nhận status `limit_conn_status`.
- Khi request đang chạy hoàn tất, slot được giải phóng và request mới có thể được chấp nhận.

Nginx chỉ bắt đầu tính một kết nối sau khi đã đọc xong request header. Vì vậy, hãy gửi request có header hoàn chỉnh tới endpoint chậm; đừng nhầm các kết nối đang gửi header chậm với các request đã được tính vào limit_conn.

Không dùng một vòng lặp tuần tự nhanh để chứng minh `limit_conn`; nó chủ yếu kiểm tra request rate. Dùng công cụ concurrency như `hey`, `wrk` hoặc `k6`, đồng thời quan sát active connection, backend request count và access log.

### 7.7. Hiểu HTTP/2, HTTP/3 và keepalive

`limit_conn` đếm các request đồng thời theo semantics của Nginx; với HTTP/2 và HTTP/3, mỗi concurrent request được tính như một connection riêng cho mục đích limit này. Vì vậy, một TCP/TLS connection có thể multiplex nhiều request và vẫn tiêu thụ nhiều slot limit_conn.

Keepalive giữ connection nhàn rỗi giữa các request, còn `limit_conn` không đơn giản là đếm số socket TCP đang ESTABLISHED. Kiểm thử trên đúng protocol mà client sử dụng và đối chiếu tài liệu version Nginx.

### 7.8. Kiểm thử shared zone và nhiều replica

Shared memory zone được chia sẻ giữa worker của cùng một Nginx instance, nhưng không tự đồng bộ giữa nhiều Nginx instance/pod độc lập. Nếu load balancer phân phối client tới ba replica, mỗi replica có bộ đếm riêng; tổng rate có thể cao hơn rate cấu hình trên từng replica.

Kiểm thử:
- Gửi cùng một client qua một replica cố định nếu có thể.
- Gửi qua load balancer tới nhiều replica.
- So sánh trạng thái zone và tổng request được backend nhận.
- Xác định rate limit mong muốn là per-instance hay global.

Nếu cần quota toàn cluster, cần cơ chế rate limiting phân tán/shared service hoặc gateway hỗ trợ policy toàn cục. Không mô tả `limit_req_zone` cục bộ như một global quota.

## 8. Kiểm thử client IP và phạm vi giới hạn

### 8.1. Vì sao rate key theo IP có thể sai phía sau proxy?

Nếu Nginx đứng sau CDN hoặc load balancer, `$remote_addr` mặc định có thể là địa chỉ của proxy trước nó. Khi dùng `$binary_remote_addr` làm key, nhiều client có thể bị gom vào cùng một bucket nếu Real IP chưa được cấu hình đúng.

Ngược lại, tin `X-Forwarded-For` từ mọi nguồn cho phép client tự giả mạo IP để né giới hạn. Chỉ tin header/PROXY protocol từ proxy đã xác thực bằng network path và CIDR cụ thể.

### 8.2. Ví dụ trusted proxy

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    set_real_ip_from 2001:db8:100::/48;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client:10m
        rate=10r/s;
}
~~~

Các CIDR trong ví dụ là dải tài liệu dành cho minh họa; thay bằng địa chỉ proxy thực tế. Không thêm dải public rộng hoặc mạng không thuộc quyền kiểm soát. Nếu load balancer dùng PROXY protocol, cấu hình listener và Real IP theo đúng giao thức đó thay vì tự giả định `X-Forwarded-For`.

### 8.3. Test spoofing và client identity

Thực hiện ba ca:
1. Client gọi trực tiếp từ mạng không tin cậy và tự gửi `X-Forwarded-For: 198.51.100.10`.
2. Client đi qua load balancer tin cậy, LB ghi/append header theo policy.
3. Hai client khác nhau đi qua cùng LB và gọi cùng endpoint rate-limited.

PASS khi:
- Header do client trực tiếp giả mạo không làm thay đổi identity được Nginx tin.
- Client qua LB được nhận diện đúng theo trusted proxy chain.
- Hai client thực sự khác nhau có bucket riêng nếu policy là per-client.
- Một client không thể chọn tùy ý IP khác để né rate limit.

Ghi `$remote_addr`, `$realip_remote_addr` nếu cần điều tra và đảm bảo log không chứa dữ liệu nhạy cảm ngoài mục đích vận hành.

### 8.4. Test nhiều Nginx replica

Shared zone không được chia sẻ giữa các pod Nginx độc lập. Với N replica, tổng quota lý thuyết có thể tăng theo số instance nếu traffic phân phối đều và mỗi replica có cùng cấu hình. Thực tế còn phụ thuộc sticky routing, load balancing và trạng thái bucket từng instance.

Test cả:
- Ghim request tới một replica.
- Phân phối qua Service/load balancer.
- Thay đổi số replica trong lab.
- Restart một replica và quan sát bucket reset/khởi tạo.
- Gửi burst cùng client qua nhiều replica.

Nếu yêu cầu là giới hạn toàn hệ thống cho mỗi user/API key, cân nhắc một rate-limit service dùng state phân tán hoặc gateway có quota global. Không coi local shared memory là bộ đếm dùng chung toàn cluster.

## 9. Kiểm thử tích hợp giữa cache, CORS, auth và rate limit

### 9.1. Vì sao phải kiểm thử kết hợp?

Các tính năng có thể hoạt động riêng lẻ nhưng xung đột khi cùng nằm trong một location:
- Cache có thể trả response của origin/user khác nếu key và Vary không đúng.
- Auth có thể chặn OPTIONS trước khi browser gửi actual request.
- Rate limit có thể từ chối preflight hoặc làm browser không đọc được response 429 nếu thiếu CORS headers.
- Cache có thể giữ response sau khi user logout hoặc quyền truy cập bị thu hồi.
- Real IP sai có thể làm nhiều client bị gom vào một rate bucket.

### 9.2. Ma trận tích hợp

| Kết hợp | Test | Điều kiện PASS |
|---|---|---|
| Cache + auth | User A và B gọi cùng private URI | Không chia sẻ body/identity; private response bypass/no-cache |
| Cache + CORS | Origin A và B gọi cùng public URI | ACAO đúng origin; cache không phát response sai origin; Vary được giữ |
| CORS + auth | OPTIONS rồi actual request | Preflight hợp lệ; actual request vẫn cần credential |
| CORS + rate limit | Request bị trả 429 | Browser từ origin được phép có thể đọc error response theo policy |
| Auth + rate limit | Gửi nhiều credential sai | Rate policy bảo vệ auth/backend; không làm lộ thông tin xác thực |
| Real IP + rate limit | Nhiều client qua cùng LB | Bucket theo client đã xác thực, không phải IP của LB |
| Cache + stale + auth | Upstream/auth service lỗi | Không phục vụ stale private response ngoài policy |
| Tất cả cùng lúc | Cache public, auth private, CORS allowlist và rate limit | Không có bypass, data leak hoặc status/header mâu thuẫn |

### 9.3. Kiểm thử CORS trên response lỗi

Browser cần đọc được response cross-origin theo policy ngay cả khi API trả lỗi như 401, 403, 429 hoặc 5xx. Nếu CORS headers chỉ được thêm cho status 2xx, frontend có thể chỉ thấy lỗi CORS thay vì status thực tế.

Dùng `add_header ... always` cho header cần có trên response lỗi và kiểm tra:
- 401 từ auth layer có ACAO đúng origin.
- 403 authorization deny có ACAO đúng origin.
- 429 từ limit_req/limit_conn có ACAO đúng origin.
- 502/504 có ACAO đúng origin khi response được trả từ Nginx.
- Origin không được phép vẫn không có ACAO hợp lệ.

Không thêm `Access-Control-Allow-Origin: *` chỉ để frontend đọc được lỗi. Vẫn phải áp dụng allowlist và credential policy như response thành công.

### 9.4. Kiểm thử preflight và rate limiting

Xác định OPTIONS có bị áp dụng `limit_req` hay không. Nếu browser gửi nhiều preflight do `Access-Control-Max-Age` thấp hoặc request headers thay đổi, preflight có thể tiêu thụ rate bucket. Kiểm tra:
- OPTIONS hợp lệ được xử lý theo policy.
- Origin lạ không được cấp quyền CORS.
- Actual request vẫn chịu rate limit.
- Request 429 có header CORS cho origin được phép.
- Không tạo đường bypass rate limit bằng cách đổi method hoặc path.

Nếu loại trừ OPTIONS khỏi rate limit, chỉ làm vậy sau khi đánh giá khả năng lạm dụng preflight và giới hạn tài nguyên. CORS preflight không phải authentication; không cho phép actual request chỉ vì OPTIONS đã qua.

### 9.5. Kiểm thử cache sau logout hoặc thu hồi quyền

1. User A xác thực và gọi endpoint private.
2. Thực hiện logout hoặc thu hồi session.
3. Gọi lại cùng URI với session cũ.
4. Gọi cùng URI từ User B.
5. Quan sát cache status, auth service và backend.

PASS khi session bị thu hồi không tiếp tục nhận nội dung private do cache HIT. Nếu response private không được cache, request sau logout phải đi qua auth gate và bị từ chối. Nếu có cơ chế cache theo identity, test invalidation và TTL theo đúng security requirement.

## 10. Log, kết quả và chẩn đoán lỗi

### 10.1. Access log phục vụ kiểm thử

Có thể tạo format riêng trong context `http` để liên kết status, cache và trạng thái limit:

~~~nginx
http {
    log_format feature_test
        'time=$time_iso8601 '
        'request_id=$request_id '
        'host=$host uri="$uri" method=$request_method '
        'status=$status request_time=$request_time '
        'cache=$upstream_cache_status '
        'upstream_status="$upstream_status" '
        'limit_req=$limit_req_status '
        'limit_conn=$limit_conn_status';

    access_log /var/log/nginx/feature-test.log feature_test;
}
~~~

Các biến limit status phụ thuộc module/version. Xác nhận cấu hình Nginx hỗ trợ chúng và log format được khai báo đúng context. Không dùng request ID, full URL có ID, token, cookie hoặc raw Authorization làm metric label. Nếu cần log Origin để điều tra CORS, giới hạn retention và không biến origin tùy ý thành label cardinality cao.

### 10.2. Đọc log và đối chiếu backend

Với mỗi test case, ghi lại:
- Test ID và thời điểm.
- Host, route template, method và status.
- Cache status.
- Upstream address/status và timing nếu có.
- Limit request/connection status.
- Kết quả auth service.
- Backend hit count và test identity.
- Origin/preflight headers nếu test CORS.
- Response body marker và thời gian.

Không kết luận cache HIT chỉ vì upstream status không có giá trị; request có thể bị auth chặn hoặc Nginx trả response nội bộ. Đối chiếu cache status và response body.

### 10.3. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Cache luôn MISS | Response không đủ điều kiện, TTL/key thay đổi, bypass/no-cache đang bật | Xem cache status, upstream Cache-Control, Set-Cookie, Vary và key |
| Cache luôn HIT với nội dung cũ | TTL dài, stale policy hoặc cache key thiếu thành phần | Kiểm tra TTL, key, stale và marker backend |
| User A nhận response của B | Cache private dùng chung, key thiếu identity hoặc bypass/no-cache sai | Dừng cache private, kiểm tra key và test cách ly user |
| CORS preflight trả 401 | Auth chạy trước OPTIONS handler | Kiểm tra location/auth_request và test OPTIONS riêng |
| Preflight thành công nhưng browser vẫn báo CORS | Actual response thiếu ACAO hoặc header/method không khớp | Kiểm tra actual response trong Network |
| CORS lỗi chỉ trên 401/429/5xx | Header không được thêm cho status lỗi | Kiểm tra `always` và add_header inheritance |
| Credentialed CORS bị browser từ chối | ACAO là wildcard hoặc credentials header/cookie policy sai | Dùng origin cụ thể, kiểm tra credentials và cookie |
| Tất cả client cùng bị 429 | Rate key đang thấy IP của CDN/LB | Kiểm tra Real IP và trusted proxy |
| Client dễ né rate limit | Tin X-Forwarded-For không đúng trust boundary | Chỉ trust proxy CIDR và chặn direct path |
| limit_conn không phát hiện concurrency | Test đang tuần tự hoặc endpoint quá nhanh | Dùng endpoint chậm và concurrency thật |
| Auth request trả 500 | Auth service lỗi, module thiếu hoặc subrequest sai | Kiểm tra module, endpoint, timeout và auth logs |
| Nhiều replica có tổng rate cao | Zone chỉ shared trong một instance | Đánh giá quota per-instance/global và giải pháp phân tán |

### 10.4. Kiểm tra cấu hình trước và sau thay đổi

~~~bash
sudo nginx -t
sudo nginx -T
nginx -V
~~~

- `nginx -t`: kiểm tra cú pháp và khả năng mở file cấu hình.
- `nginx -T`: in cấu hình hiệu lực sau các include; kiểm tra directive nào thực sự áp dụng tại location.
- `nginx -V`: xem phiên bản và build options/modules.

Sau khi reload, chạy lại smoke test cho public route, private route, CORS preflight, cache MISS/HIT và rate-limit threshold. Không chỉ dựa vào việc reload thành công để kết luận feature hoạt động đúng.

## 11. Quy trình chạy regression test

### 11.1. Thứ tự thực hiện

Một lượt regression có thể chạy theo thứ tự sau:
1. Lưu baseline cấu hình, Nginx version, upstream topology và test data.
2. Chạy `nginx -t`; xác nhận không có lỗi cấu hình.
3. Chạy smoke test route public/private và ghi status/body.
4. Kiểm thử cache độc lập: MISS, HIT, bypass, private response và expiry.
5. Kiểm thử CORS: allowlist, denied origin, preflight, actual request và credentials bằng browser.
6. Kiểm thử authentication: thiếu/sai/hết hạn/hợp lệ/revoked và auth service failure.
7. Kiểm thử rate/connection limit: dưới rate, burst, vượt ngưỡng, recovery và nhiều replica.
8. Chạy tích hợp cache + CORS + auth + rate limit.
9. Đọc log, so sánh backend hit count và kiểm tra không có data leak.
10. Lưu kết quả, cấu hình và quyết định PASS/FAIL.

### 11.2. Smoke test cache

~~~bash
curl -si https://proxy.test.example/public/catalog
curl -si https://proxy.test.example/public/catalog
curl -si "https://proxy.test.example/public/catalog?variant=blue"
curl -si "https://proxy.test.example/public/catalog?variant=red"
~~~

Ghi lại X-Cache-Status, body marker và backend hit count. Nếu response không được phép cache, ghi rõ lý do và xác nhận BYPASS/no-cache theo policy.

### 11.3. Smoke test CORS và auth

~~~bash
curl -i -X OPTIONS https://api.test.example/api/items \
  -H 'Origin: https://app.test.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

curl -i https://api.test.example/api/items \
  -H 'Origin: https://app.test.example'

curl -si https://proxy.test.example/private/report
curl -si -u labuser:lab-password https://proxy.test.example/private/report
~~~

Sau các lệnh curl, mở frontend lab trên browser và lặp actual cross-origin request. Xác nhận browser đọc được response khi origin hợp lệ và từ chối script access khi origin không hợp lệ. Dùng tài khoản lab, không dùng credential production.

### 11.4. Smoke test rate và concurrency

~~~bash
hey -n 100 -c 20 https://proxy.test.example/api/ping
~~~

Bắt đầu với số request/concurrency thấp trong lab, sau đó tăng dần. Ghi status distribution, latency, số request backend nhận, trạng thái limit và tài nguyên. Với `limit_conn`, dùng endpoint giữ request mở đủ lâu để các request thực sự overlap.

### 11.5. Kết quả test cần lưu

| Trường | Ví dụ giá trị |
|---|---|
| Test ID | CACHE-01, CORS-03, AUTH-02, LIMIT-04 |
| Environment/version | lab, Nginx version, controller image |
| Route/host | route template và virtual host |
| Input | Origin, method, cookie/token test identity, request rate |
| Expected | Status, header, body marker, cache/limit state |
| Actual | Kết quả quan sát từ client |
| Backend evidence | Hit count, auth decision, identity |
| Log evidence | Request ID, cache status, upstream/limit status |
| Result | PASS/FAIL/BLOCKED |
| Notes | Sai khác, nguyên nhân, owner và follow-up |

Không lưu plaintext password, token, cookie hoặc dữ liệu riêng tư trong test report. Dùng danh tính test và che giá trị bí mật trước khi đính kèm log.

## 12. Checklist trước khi phát hành

### 12.1. Cache

1. Cache key phân biệt host, URI/query và các yếu tố làm thay đổi response?
2. GET/HEAD là các method được cache theo policy; method khác có được loại trừ?
3. Response private, Authorization, cookie session và Set-Cookie có bypass/no-cache đúng?
4. Cache-Control, Expires, Vary và X-Accel-Expires có được xử lý đúng?
5. MISS/HIT/BYPASS/EXPIRED/STALE được quan sát và giải thích được?
6. TTL, stale window, cache lock và filesystem có phù hợp?
7. Có test cách ly user/tenant và test sau logout/revocation?

### 12.2. CORS

1. Allowlist origin có chính xác scheme/host/port và không phản chiếu origin tùy ý?
2. Preflight cho phép đúng method/header và trả status/header cần thiết?
3. Actual response cũng có CORS headers?
4. Response 401/403/429/5xx có CORS header theo policy?
5. Credentialed request dùng origin cụ thể, không dùng wildcard?
6. `Vary: Origin` được giữ và cache trung gian được kiểm thử?
7. Browser test xác nhận hành vi; không chỉ dựa vào curl?
8. OPTIONS được phối hợp đúng với auth và rate limit?

### 12.3. Authentication

1. No credential, invalid, expired, revoked và valid credential đều được test?
2. 401/403 và `WWW-Authenticate` đúng cơ chế?
3. Backend không nhận request bị Nginx/auth service từ chối?
4. Auth service timeout/5xx được xử lý theo fail-open/fail-closed policy đã duyệt?
5. Public path chỉ được mở chính xác; encoded path/rewrite không tạo bypass?
6. Cache không làm sống lại response sau logout/revocation?
7. Secret/password/token không bị ghi vào log hoặc test report?

### 12.4. Rate và connection limit

1. Key có phản ánh đúng client/user sau CDN/load balancer?
2. Trusted proxy CIDR và Real IP đã được xác minh?
3. Rate, burst, nodelay/delay và connection threshold được thử?
4. Dry-run được dùng trước khi enforce nếu cần?
5. 429 được trả và ghi log đúng?
6. Backend không nhận request bị reject ở edge?
7. HTTP/2/HTTP/3 và request chậm được test cho concurrency?
8. Phạm vi shared zone per-instance/global được hiểu đúng?
9. Recovery sau khi bucket/connection slot được giải phóng đã được kiểm tra?

### 12.5. Regression và vận hành

- Cấu hình qua `nginx -t`; diff đã được review.
- Smoke test chạy sau reload/deploy.
- Access/error log có đủ dữ liệu để chẩn đoán nhưng không lộ secret.
- Dashboard thể hiện cache status, CORS errors, auth outcomes, 429 và backend health.
- Test được chạy trong lab hoặc test window đã phê duyệt.
- Có kết quả PASS/FAIL và bằng chứng để người khác lặp lại.
- Có kế hoạch rollback nếu cache leak, auth bypass hoặc rate policy chặn nhầm client.

## 13. Bài tập thực hành và tự kiểm tra

1. Phân biệt cache MISS, HIT, BYPASS, EXPIRED, STALE, UPDATING và REVALIDATED.
2. Thiết kế cache key cho API public có nhiều host và query parameter.
3. Vì sao cache key thiếu host hoặc query string có thể trả nhầm response?
4. Phân biệt vai trò của `proxy_cache_bypass` và `proxy_no_cache`.
5. Thiết kế test chứng minh response của User A không được trả cho User B.
6. Backend trả Cache-Control private/no-store hoặc Set-Cookie; cần kiểm tra điều gì trước khi cho cache?
7. Thiết kế test để phân biệt Nginx proxy cache với browser cache.
8. Vì sao cần kiểm thử cache HIT và MISS cùng lúc với CORS?
9. Origin gồm những thành phần nào? Vì sao hai subdomain khác nhau là hai origin?
10. Phân biệt simple request và preflight request.
11. Viết curl command mô phỏng OPTIONS preflight với POST và Authorization header.
12. Vì sao curl không thể thay thế browser test CORS?
13. Vì sao Access-Control-Allow-Origin wildcard không hợp lệ với credentialed CORS?
14. `Vary: Origin` bảo vệ điều gì khi response CORS đi qua shared cache?
15. Vì sao CORS không thay thế authentication và authorization?
16. Phân biệt Basic Auth và auth_request.
17. auth_request subrequest trả 2xx, 401, 403 và 5xx có ý nghĩa gì?
18. Thiết kế test cho token hết hạn, session revoked và auth service timeout.
19. Vì sao cần test public path cùng encoded path/trailing slash để phát hiện auth bypass?
20. Phân biệt limit_req và limit_conn.
21. Giải thích rate, burst và nodelay bằng một chuỗi request cụ thể.
22. Vì sao cần dùng endpoint chậm để kiểm thử limit_conn?
23. Vì sao shared memory zone của limit_req không phải quota global giữa nhiều Nginx pod?
24. Vì sao phải xác minh trusted proxy trước khi dùng client IP làm rate key?
25. Lập một regression plan phối hợp cache, CORS, authentication và rate limiting; nêu expected result, log evidence và điều kiện PASS.

Sau khi hoàn tất, lưu test report gồm **test ID**, **Nginx/controller version**, **route/host**, **input**, **expected/actual**, **cache status**, **CORS headers**, **auth decision**, **rate/connection outcome**, **backend evidence**, **log reference** và **PASS/FAIL**. Mục tiêu là chứng minh cấu hình bảo vệ đúng dữ liệu và tài nguyên trong cả tình huống bình thường lẫn khi request bị từ chối hoặc tải tăng.

## 14. Tài liệu tham khảo

- [NGINX proxy module — proxy cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX limit_req module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX limit_conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [NGINX auth_basic module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html)
- [NGINX auth_request module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
- [NGINX headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [MDN: Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN: HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching)
- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
