# Đặt tiêu chí chấp nhận và kiểm tra hồi quy sau thay đổi cấu hình

Trong module **NETWORK_PROXY_NGINX**, một thay đổi cấu hình có thể ảnh hưởng đồng thời tới virtual host, thứ tự khớp location, URI chuyển tới backend, header proxy, TLS, timeout, cache, access control và logging. Cấu hình vượt qua kiểm tra cú pháp vẫn có thể định tuyến nhầm request, làm lộ endpoint nội bộ, bỏ header cần thiết hoặc khiến một nhóm client nhận 502/504.

Vì vậy, trước khi sửa Nginx cần xác định **tiêu chí chấp nhận có thể đo được** và tập kiểm tra hồi quy tương ứng. Tiêu chí phải mô tả hành vi mong đợi từ góc nhìn client, backend và vận hành: host nào được phục vụ, path nào đi tới upstream nào, status/header/body ra sao, TLS có xác minh đúng certificate không, lỗi backend được xử lý thế nào và log có đủ dữ liệu chẩn đoán mà không lộ secret hay không.

Quy trình đáng tin cậy có ba lớp: kiểm tra cấu hình bằng đúng binary/version, kiểm thử hành vi trên môi trường cô lập với request đại diện, rồi xác minh sau khi rollout trên instance thực tế. **nginx -t chỉ kiểm tra cấu hình và các tài nguyên Nginx cần mở; nó không chứng minh route, backend, TLS handshake hoặc policy nghiệp vụ hoạt động đúng.** Một bộ regression test cần bao phủ cả luồng thành công, luồng bị từ chối và lỗi upstream.

Bài học tập trung vào **đặt tiêu chí chấp nhận và kiểm tra hồi quy sau thay đổi cấu hình**, gồm test strategy, test matrix, virtual host/location/proxy_pass, header, TLS, access control, timeout/retry, cache, logging, hiệu năng, kiểm thử cấu hình ứng viên, rollout gate và rollback. Nội dung gắn với Nginx web server/reverse proxy, upstream, TLS/HTTPS, rate limiting và observability.

Sau bài này, bạn có thể:

- Chuyển yêu cầu cấu hình thành tiêu chí chấp nhận rõ ràng, có thể kiểm chứng.
- Phân biệt syntax validation, config test, integration test và end-to-end test.
- Lập regression matrix theo loại thay đổi và phạm vi ảnh hưởng.
- Kiểm tra virtual host, default server và location matching.
- Kiểm tra URI mapping và semantics của proxy_pass có/không có URI suffix.
- Xác minh request/response headers, status, body và upstream selection.
- Kiểm tra TLS certificate, SNI, chain, hostname và upstream verification.
- Kiểm thử access control, rate limiting, cache, timeout và retry.
- Đo latency/error rate và so sánh với baseline/SLO.
- Tự động hóa assertion bằng curl, shell và JSON parser.
- Kiểm thử candidate config trong instance cô lập trước rollout.
- Xác minh sau reload và thực hiện rollback khi tiêu chí không đạt.

## 1. Tiêu chí chấp nhận là hợp đồng hành vi

### 1.1. Từ yêu cầu sang kết quả quan sát được

Một yêu cầu như “thêm route API qua backend mới” chưa đủ để kết luận thành công. Cần viết thành những điều có thể kiểm thử:

- Request tới host api.example.test và path /api/v1/orders được chuyển tới upstream API.
- Backend nhận đúng URI, Host và các forwarded headers đã thống nhất.
- Request hợp lệ nhận status/body theo API contract.
- Host không được khai báo không truy cập được virtual host nội bộ.
- Khi upstream không sẵn sàng, client nhận status lỗi dự kiến trong deadline đã định.
- Access log ghi request ID, status và upstream timing.
- Không có Authorization, cookie hoặc query token trong log.
- Latency p95 không vượt ngưỡng SLO trong test profile đã thống nhất.

Mỗi tiêu chí cần chỉ ra đầu vào, kết quả mong đợi và cách thu bằng chứng.

### 1.2. Tiêu chí phải có phạm vi

Xác định rõ tiêu chí áp dụng cho:

- Tất cả virtual host hay một hostname.
- Mọi path hay một location.
- Mọi method hay chỉ GET/POST.
- Mọi backend hay một upstream group.
- Client bên ngoài, mạng nội bộ hay trusted proxy.
- HTTP, HTTPS, WebSocket hoặc gRPC.
- Môi trường test, staging hay production.

Nếu tiêu chí không có phạm vi, người viết test dễ kiểm tra thiếu hoặc vô tình áp dụng policy quá rộng.

### 1.3. Phân biệt bắt buộc và theo dõi

| Loại | Ví dụ | Quyết định |
|---|---|---|
| Must pass | Không có route private truy cập công khai | Deploy bị chặn nếu fail |
| Performance gate | p95 dưới SLO với tải đã định | Deploy bị chặn nếu vượt ngưỡng |
| Observability | Log có request ID và upstream status | Deploy bị chặn nếu thiếu field thiết yếu |
| Informational | Số request cache MISS trong lần warm-up | Ghi nhận, không nhất thiết chặn |
| Environment-specific | TLS chain hợp lệ ở production hostname | Bắt buộc trước khi chuyển traffic production |

Không dùng một kết quả informational làm điều kiện chặn nếu chưa thống nhất; cũng không hạ một security requirement thành cảnh báo đơn thuần.

### 1.4. Tiêu chí phải có bằng chứng

Mỗi test nên lưu:

- Mã test và mô tả.
- Version Nginx/image/config được kiểm thử.
- Environment và hostname/port.
- Request/method/header cần thiết.
- Expected status/header/body.
- Actual result.
- Thời điểm và request ID.
- Log/metric liên quan.
- PASS/FAIL và người chịu trách nhiệm xử lý.

Không đưa secret, private key, token hoặc dữ liệu cá nhân vào test report.

## 2. Xác định phạm vi regression theo thay đổi

Không phải thay đổi nào cũng cần chạy mọi bài test với cùng mức độ. Hãy đánh giá thành phần bị ảnh hưởng và các đường đi có thể bị tác động gián tiếp.

| Thay đổi | Kiểm thử trực tiếp | Regression cần mở rộng |
|---|---|---|
| server_name/listen | Host routing, default server, HTTP/HTTPS | TLS SNI, redirect, catch-all host |
| location/order | Exact/prefix/regex matching | Static files, API, private paths, rewrite |
| proxy_pass | URI mapping, upstream response | Query string, trailing slash, retry, headers |
| upstream membership | Backend selection, health/failover | Capacity, timeout, passive failure |
| forwarded headers | Host/proto/client IP | Trusted proxy, spoofing, redirect URL, audit log |
| TLS certificate/protocol | SAN, chain, SNI, expiry | HTTP redirect, upstream TLS, client compatibility |
| access control | Allow/deny/auth result | Public/private path overlap, OPTIONS, static file |
| rate limiting | Rate/burst/status | NAT, trusted client IP, health checks, retry |
| cache | HIT/MISS/BYPASS and TTL | Authorization/cookie variation, purge, stale content |
| timeout/retry | 502/503/504 and latency | POST idempotency, backup load, client deadline |
| logging | Schema/parser/fields | Privacy, disk, rotation, collector |
| worker/process settings | Reload and connection behavior | WebSocket, gRPC, long request, graceful shutdown |

### 2.1. Phân tích dependency

Một thay đổi tưởng như nhỏ có thể ảnh hưởng nhiều lớp:

- Đổi server_name có thể làm thay virtual host được chọn và certificate SNI.
- Thêm regex location có thể chiếm request trước location prefix thông thường.
- Đổi dấu slash cuối của proxy_pass có thể thay URI backend nhận.
- Đổi real IP trust có thể thay rate-limit key và access log client address.
- Đổi cache key có thể làm hai user nhận chung response.
- Đổi timeout có thể làm client timeout trước Nginx hoặc làm retry storm.
- Đổi access_log ở location con có thể làm mất log được kế thừa.

Trước khi sửa, xác định các directive liên quan, context kế thừa và route được match. Đọc cấu hình đang chạy bằng nginx -T trong môi trường có kiểm soát; output có thể chứa thông tin nội bộ nên không đẩy nguyên văn vào ticket/CI log công khai.

### 2.2. Baseline trước thay đổi

Ghi nhận hành vi hiện tại:

- Nginx version, build modules và image digest.
- Config revision hoặc checksum.
- Host/path/method được hỗ trợ.
- Status/header/body của các luồng quan trọng.
- Upstream address/status và latency.
- TLS certificate serial/SAN/expiry.
- Error rate, p95/p99 và request rate.
- Log schema và collector health.

Baseline giúp phân biệt regression mới với lỗi đã tồn tại trước thay đổi.

## 3. Các lớp kiểm thử Nginx

### 3.1. Syntax/config validation

Dùng đúng binary và config path:

```bash
nginx -t -c /etc/nginx/nginx.conf
```

Kiểm tra:

- Cú pháp directive.
- Context hợp lệ.
- Module/directive có trong binary.
- File certificate, key, include và các tài nguyên cần mở có tồn tại/đọc được.
- Các lỗi cấu hình được Nginx phát hiện khi test.

nginx -t không gửi HTTP request, không gọi upstream để xác nhận API và không kiểm tra client có tin certificate hay không.

### 3.2. Cấu hình hiệu lực

```bash
nginx -T -c /etc/nginx/nginx.conf
```

nginx -T in cấu hình sau khi mở rộng include. Dùng để review thứ tự, context, duplicate server/listen và kế thừa directive.

Cấu hình có thể chứa hostname nội bộ, path, topology hoặc secret bị hardcode. Chỉ lưu output trong vùng kiểm soát; không paste toàn bộ vào log công khai.

### 3.3. Config-level tests

Kiểm tra những thuộc tính có thể suy ra từ cấu hình:

- Tất cả server block có listen/server_name phù hợp.
- Default server được khai báo rõ.
- Không có duplicate directive ngoài ý muốn.
- Location exact/prefix/regex được sắp xếp có chủ đích.
- Upstream có member và policy phù hợp.
- TLS certificate/key path đúng.
- Security headers và access control được gắn đúng context.
- Logging không ghi credential.
- Include file tồn tại và không bị ghi đè ngoài ý muốn.

Config review không thay thế HTTP behavior test.

### 3.4. Integration tests

Gửi request thật qua Nginx tới backend test:

- Host và URI đúng.
- Request headers được chuyển tiếp như dự kiến.
- Backend response status/body/header đúng.
- Upstream failover/retry đúng điều kiện.
- Timeout và client abort cho kết quả dự kiến.
- Access/error log phản ánh request.

### 3.5. End-to-end tests

Kiểm tra từ client tới endpoint qua DNS/load balancer/TLS/Nginx/backend. Kiểm thử end-to-end phát hiện lỗi mà local integration không thấy, ví dụ DNS, firewall, SNI, certificate chain, proxy phía trước hoặc forwarded header bị thay đổi.

### 3.6. Performance và resilience tests

Dùng profile tải có kiểm soát để đo latency, throughput, 5xx, active connections, CPU/memory và backend saturation. Chạy fault test riêng cho upstream chậm, reset và unavailable. Không suy ra hiệu năng production từ một curl đơn lẻ.

## 4. Thiết kế test case và test matrix

### 4.1. Cấu trúc một test case

Một test case tốt có:

1. **ID:** ví dụ NGX-ROUTE-004.
2. **Mục tiêu:** xác minh /api/ tới API backend.
3. **Precondition:** Nginx config revision, backend fixture healthy.
4. **Request:** method, host, path, headers, body.
5. **Expected:** status, response field, upstream, headers.
6. **Evidence:** curl output, access log, backend log.
7. **Cleanup:** xóa fixture hoặc dừng process test.

### 4.2. Positive, negative và boundary cases

- Positive: request hợp lệ đi đúng backend và nhận response mong đợi.
- Negative: host lạ, path bị cấm, method không hỗ trợ, token thiếu.
- Boundary: path có slash, encoded character, URI dài, body ở giới hạn, rate ngay dưới/trên ngưỡng.
- Failure: backend refused, timeout, invalid header, certificate lỗi.
- Recovery: backend trở lại, reload thành công, cache hết TTL, rollback.

### 4.3. Ma trận route mẫu

| Host | Path | Expected location/policy | Expected result |
|---|---|---|---|
| app.test | /health | Exact health endpoint | 200 |
| app.test | /assets/app.css | Static prefix | 200 + cache header |
| app.test | /api/v1/items | API proxy | Backend response |
| app.test | /private/report | Access denied | 403 |
| app.test | /unknown | App/default route | 404 hoặc behavior đã định |
| unknown.test | / | Default virtual host | 404/444 theo policy |
| api.test | /v1/items | API virtual host | API backend |
| app.test | /api | Slash boundary | Kết quả được định nghĩa rõ |

Test cả /api và /api/. Một location prefix /api/ không nhất thiết match path /api theo cách người cấu hình mong muốn. Nếu cần redirect/canonical path, khai báo và kiểm thử riêng.

### 4.4. Không chỉ test một URL

Với mỗi route, kiểm tra các dimension cần thiết:

- Host đúng và host lạ.
- Method GET/HEAD/POST/OPTIONS.
- Path có/không trailing slash.
- Query string.
- Header cần thiết/thiếu/sai.
- Body rỗng/đúng format/quá giới hạn.
- Authenticated/unauthenticated.
- Backend healthy/unhealthy.

Không phải mọi tổ hợp đều cần test đầy đủ; chọn pairwise hoặc risk-based coverage để tránh ma trận quá lớn nhưng vẫn bao phủ rủi ro.

## 5. Kiểm thử virtual host và location matching

### 5.1. Virtual host selection

Nginx chọn server block dựa trên listen address/port và server name matching. Test:

- Hostname chính.
- Alias hostname.
- Wildcard/server name regex nếu dùng.
- Host không khớp.
- Default server.
- HTTP và HTTPS.
- SNI khi TLS.

Không chỉ gọi IP bằng browser rồi kết luận virtual host đúng. Gửi Host header hoặc dùng curl --resolve để test hostname cụ thể.

### 5.2. Default server

Default server xử lý request không khớp server_name trên listen socket. Tiêu chí cần quy định rõ: từ chối, trả 404, redirect hoặc phục vụ trang mặc định.

Test host lạ để chắc request không rơi vào application private hoặc virtual host đầu tiên ngoài ý muốn.

### 5.3. Thứ tự location

Nginx location matching có thứ tự và quy tắc riêng:

- Exact match location = /path được ưu tiên.
- Prefix match chọn prefix dài nhất.
- ^~ trên prefix phù hợp ngăn regex location được xét tiếp.
- Nếu không bị ^~ chặn, regex location được xét theo thứ tự khai báo; regex đầu tiên khớp được chọn.
- Nếu không có regex match, Nginx dùng prefix match đã chọn.

Test route overlap, ví dụ /api/admin/, /api/, /assets/, regex file extension và path có dấu chấm. Không dựa vào thứ tự trực quan của file config.

### 5.4. Test path traversal và encoded path

Kiểm tra path có %2e, %2f, dấu chấm, slash lặp và encoded characters theo behavior chuẩn hóa của Nginx và backend. Xác minh protected path không thể truy cập qua một cách viết URI khác.

Không tự giả định Nginx và application normalize URI giống nhau. Test end-to-end cho route nhạy cảm và để application tiếp tục enforce authorization.

### 5.5. Method và OPTIONS

Nếu API có CORS hoặc chỉ cho phép một số method, test GET, HEAD, POST, PUT, PATCH, DELETE và OPTIONS theo contract. Cấu hình proxy không nên vô tình cho method không được phép tới backend.

## 6. Kiểm thử proxy_pass và URI mapping

### 6.1. Không có URI suffix

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

Với cấu hình này, URI request được chuyển tiếp theo URI hiện tại (có xét các rewrite/normalization đã thực hiện). Ví dụ /api/v1/items thường được upstream nhận là /api/v1/items.

### 6.2. Có URI suffix

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

Khi proxy_pass có URI /, phần URI khớp location prefix được thay bằng URI được khai báo trong proxy_pass. Ví dụ /api/v1/items có thể tới upstream dưới dạng /v1/items.

Sự khác biệt dấu slash có thể phá route backend. Test path thực tế và log path ở backend sau mỗi thay đổi.

### 6.3. Rewrite và break

Nếu dùng rewrite, try_files hoặc named location, test URI cuối cùng mà upstream nhận. Không chỉ kiểm tra status 200; hai route khác nhau có thể cùng trả 200 nhưng tới sai resource.

### 6.4. Query string

Kiểm tra query string được giữ, thay hoặc bỏ theo ý định. Query có thể chứa token/PII; test logging để đảm bảo không ghi dữ liệu nhạy cảm.

### 6.5. Trailing slash

Test cả /api, /api/, /api/v1/items và /api/v1/items/. Nếu route cần canonical redirect, kiểm tra status 301/308, Location header và method/body behavior. Redirect POST có semantics khác nhau tùy status; chọn status phù hợp contract.

## 7. Kiểm thử headers và response contract

### 7.1. Request headers

Backend có thể phụ thuộc vào:

- Host.
- X-Forwarded-For.
- X-Forwarded-Proto.
- X-Real-IP.
- X-Request-ID.
- Authorization hoặc identity headers từ gateway tin cậy.

Test giá trị được Nginx tạo/ghi đè và giá trị được chuyển tiếp. Không tin forwarded header từ client tùy ý.

### 7.2. Response headers

Kiểm tra các header liên quan:

- Content-Type.
- Cache-Control.
- Location.
- Strict-Transport-Security trên HTTPS nếu policy yêu cầu.
- X-Content-Type-Options.
- CORS headers.
- Request/correlation ID nếu contract yêu cầu.

Header cần được kiểm tra cả khi response là 2xx lẫn error response nếu directive có/không dùng always.

### 7.3. Status và body

Một route trả 200 nhưng body sai vẫn là regression. Kiểm tra schema, content type, response version và dữ liệu đại diện. Với API JSON, dùng parser thay vì grep chuỗi tùy tiện.

### 7.4. Header hop-by-hop

Connection, Keep-Alive, Transfer-Encoding và một số header khác thuộc hop-by-hop semantics. Không chuyển tiếp tùy tiện header do client gửi. Với WebSocket, Nginx cần cấu hình Upgrade/Connection phù hợp; test handshake 101 và reconnect behavior.

## 8. Kiểm thử TLS/HTTPS

### 8.1. Certificate và SNI

Với mỗi hostname:

- Certificate có SAN phù hợp.
- Chain đầy đủ.
- Certificate chưa hết hạn và đã có hiệu lực.
- SNI chọn đúng certificate.
- TLS protocol/cipher phù hợp policy.
- HTTP redirect sang HTTPS đúng host/path/query theo yêu cầu.

Có thể kiểm tra bằng:

```bash
openssl s_client -connect 127.0.0.1:18444 \
  -servername app.test -showcerts </dev/null
```

### 8.2. Client verification

Dùng curl với CA trust phù hợp:

```bash
curl --cacert ./test-ca.pem \
  --resolve app.test:18444:127.0.0.1 \
  https://app.test:18444/health
```

Không dùng -k để kết luận TLS đạt tiêu chí. -k bỏ qua certificate verification và chỉ hữu ích khi chẩn đoán một endpoint lab self-signed.

### 8.3. Upstream TLS

Nếu Nginx proxy tới HTTPS backend, kiểm tra proxy_ssl_verify bật theo policy, trusted CA đúng, proxy_ssl_server_name và proxy_ssl_name đúng, certificate backend có SAN phù hợp, expiry/chain backend hợp lệ và mTLS client certificate/key đúng nếu cần.

### 8.4. Negative TLS tests

Trong staging, test certificate sai hostname, thiếu intermediate hoặc CA không tin cậy. Kết nối upstream phải thất bại theo policy; không hạ verify để làm test xanh.

## 9. Kiểm thử access control và bảo mật

### 9.1. Test ma trận quyền

| Request | Kết quả mong đợi |
|---|---|
| Public route, không auth | Được phép |
| Private route, không auth | 401/403 theo contract |
| Private route, credential hợp lệ | Được phép |
| Credential sai/hết hạn | 401 |
| User không đủ quyền | 403 |
| Method không cho phép | 405/403 theo policy |
| Host không tin cậy | Bị từ chối/default route |

Phân biệt authentication (xác minh danh tính) với authorization (kiểm tra quyền). Nginx access control không thay thế kiểm tra quyền nghiệp vụ ở backend.

### 9.2. Allow/deny và internal locations

Test IP allowlist/denylist từ cả nguồn được phép và không được phép. Nếu dùng internal, gọi URI đó trực tiếp từ client phải bị từ chối, trong khi internal redirect/subrequest hợp lệ vẫn hoạt động.

### 9.3. Forwarded client IP

Nếu Nginx sau load balancer, test client IP được khôi phục chỉ từ trusted proxy. Thử gửi X-Forwarded-For giả từ client; nó không được làm thay đổi identity/IP policy.

### 9.4. Rate limiting

Test dưới rate, đúng ngưỡng, vượt rate, burst, nhiều client/IP, nhiều user sau NAT, key thiếu hoặc identity không hợp lệ và HTTP status 429 theo policy.

Không dùng một vòng curl tuần tự làm bằng chứng duy nhất cho concurrency hoặc fairness.

### 9.5. Security headers và file exposure

Kiểm tra header bắt buộc, directory listing, dotfiles, backup files, .env, source maps và file config. Xác minh path nhạy cảm không bị static location phục vụ.

## 10. Kiểm thử upstream, timeout và retry

### 10.1. Backend healthy

Xác minh request tới đúng upstream và response contract. Nếu load balancing nhiều server, xác nhận phân phối theo thuật toán trong mẫu đủ lớn và không giả định round-robin tuyệt đối trong mọi tình huống.

### 10.2. Backend unavailable

Mô phỏng connection refused/reset. Kiểm tra 502, upstream_addr/status và behavior failover.

### 10.3. Backend slow

Tách test chậm kết nối, chậm header và chậm body. Kiểm tra proxy_connect_timeout, proxy_send_timeout và proxy_read_timeout theo đúng semantics.

### 10.4. Retry

Kiểm tra condition, số lần thử và tổng thời gian retry. Đảm bảo response chưa bắt đầu gửi tới client khi chuyển upstream. Test riêng GET và thao tác có side effect; xác minh idempotency key ở application nếu có retry.

### 10.5. Client abort

Dùng client timeout ngắn hơn backend để mô phỏng abort. Kiểm tra Nginx log status 499 và backend có dừng công việc hay tiếp tục. Không quy lỗi 499 tự động cho backend.

## 11. Kiểm thử cache và nội dung tĩnh

### 11.1. Cache HIT/MISS

Gửi request lần đầu để tạo MISS, sau đó request lại để kiểm tra HIT nếu policy cho phép. Kiểm tra Cache-Control, Age hoặc biến cache status trong log tùy cấu hình.

### 11.2. Cache key và user separation

Nếu response phụ thuộc Authorization, Cookie, Host, language hoặc query, test cache key/vary policy để tránh user nhận nội dung của user khác. Không cache response riêng tư chỉ vì backend trả 200.

### 11.3. Bypass và no-cache

Test các điều kiện bypass/no-cache, request có Authorization, cookie, query thay đổi và response Set-Cookie. Xác minh cache không lưu response nhạy cảm ngoài ý muốn.

### 11.4. TTL và invalidation

Test nội dung trước/sau TTL, purge/invalidation nếu có và behavior khi backend unavailable. Nếu dùng stale cache, xác minh chính sách stale phù hợp yêu cầu dữ liệu.

### 11.5. Static content

Test MIME type, cache headers, gzip/brotli nếu bật, ETag/Last-Modified, conditional GET và 404. Kiểm tra alias/root không expose file ngoài document root.

## 12. Kiểm thử hiệu năng và capacity

### 12.1. So sánh với baseline

Chạy cùng test profile trước và sau thay đổi: cùng Nginx version/resource limit, số client/concurrency, request mix/payload, backend dataset, warm/cold cache state, thời gian đo và network path.

So sánh p50/p95/p99, throughput, 4xx/5xx, connection errors, CPU/memory và backend saturation.

### 12.2. Đặt ngưỡng theo SLO

Ví dụ tiêu chí có thể là:

- p95 latency của API dưới 300 ms ở concurrency 50.
- 5xx dưới 0,1% trong test window.
- Không tăng 502/504 so với baseline ngoài ngưỡng cho phép.
- CPU Nginx dưới 70% trong tải mục tiêu.
- Không tăng connection queue hoặc memory leak qua test soak.

Đây chỉ là ví dụ. Dùng SLO và capacity thực tế của service; không áp các con số này cho mọi endpoint.

### 12.3. Kiểm tra burst và soak

Burst test kiểm tra khả năng hấp thụ traffic tăng đột ngột. Soak test chạy đủ lâu để phát hiện file descriptor leak, memory growth, log disk growth, cache growth hoặc connection không được giải phóng.

### 12.4. Công cụ

Có thể dùng k6, wrk, vegeta hoặc hey để tạo tải; Prometheus/Grafana hoặc hệ thống metrics hiện có để quan sát. Giới hạn tải trong test environment và ghi lại command/profile để lần sau tái lập.

## 13. Kiểm thử logging và observability

### 13.1. Access log

Kiểm tra request ID, host, URI đã chuẩn hóa, method, status, request_time và upstream fields theo schema. Nếu JSON log, parse từng dòng bằng JSON parser.

### 13.2. Error log

Tạo một upstream failure có chủ đích và xác nhận error log có đủ chi tiết để chẩn đoán. Đưa log level về cấu hình vận hành sau test.

### 13.3. Không ghi secret

Gửi test request có query token giả và cookie fixture; xác minh các giá trị đó không xuất hiện trong access/error log hoặc CI artifact.

### 13.4. Log rotation

Rotate log trong môi trường test, gửi reopen đúng Nginx instance và xác minh record mới xuất hiện trong file mới. Kiểm tra collector không ghép multiline sai hoặc làm mất event.

### 13.5. Correlation

Gửi request qua Nginx tới backend, xác minh cùng request ID xuất hiện trong access log và backend log. Không dùng request ID làm identity hay authorization key.

## 14. Kiểm thử candidate config trong môi trường cô lập

### 14.1. Vì sao cần instance riêng?

Nếu chỉ chạy nginx -t trên candidate config rồi reload production, chưa kiểm tra được hành vi route/upstream. Nên khởi chạy candidate Nginx riêng với:

- Port loopback khác production.
- PID file riêng.
- Error/access log riêng.
- Config path và prefix riêng.
- Backend fixture riêng hoặc staging backend.
- Certificate test không chứa secret production.

### 14.2. Quy trình

1. Lưu config revision hiện tại và test baseline.
2. Tạo candidate config trong workspace/release directory.
3. Review diff và include graph.
4. Chạy nginx -t với đúng binary/config/prefix.
5. Khởi chạy candidate trên port lab.
6. Chạy functional, negative và security regression tests.
7. Chạy performance test nếu thay đổi có ảnh hưởng hiệu năng.
8. Lưu test report và config revision.
9. Chỉ promote candidate khi mọi gate bắt buộc PASS.

### 14.3. Không dùng cùng PID/listener

Nếu candidate và production dùng chung PID path hoặc listen port, test có thể tác động nhầm instance hoặc fail do port conflict. Tách hoàn toàn resource path và port.

### 14.4. Phiên bản và module phải tương thích

Candidate cần cùng Nginx version/build modules với production hoặc có lý do rõ ràng để test khác version. Một config dùng directive mới có thể pass trên máy dev nhưng fail trên production binary.

Kiểm tra:

```bash
nginx -V
```

So sánh version, configure arguments và dynamic modules. Với container, pin image digest hoặc version cụ thể trong test report; tag latest không đủ tái lập.

## 15. Lab: regression suite cho virtual host, location và reverse proxy

Lab dựng một Nginx độc lập và Python backend fixture. Test suite dùng curl và jq để kiểm tra status, body, header, URI mapping và forwarded metadata. Mọi listener chỉ bind loopback.

**Yêu cầu:** Linux lab có Nginx, Python 3, curl, jq và Bash. Dùng Nginx port 18084, backend port 19091. File lab nằm trong /tmp/nginx-regression-lab. Không dùng PID, config, port hoặc log path của Nginx production.

### 15.1. Tạo thư mục và static fixture

```bash
mkdir -p /tmp/nginx-regression-lab/logs
mkdir -p /tmp/nginx-regression-lab/www/assets
printf 'asset-fixture-v1\n' > /tmp/nginx-regression-lab/www/assets/app.txt
```

### 15.2. Tạo backend Python

Lưu /tmp/nginx-regression-lab/backend.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlsplit(self.path)
        body = json.dumps({
            "method": self.command,
            "path": parsed.path,
            "query": parsed.query,
            "host": self.headers.get("Host", ""),
            "forwarded_proto": self.headers.get("X-Forwarded-Proto", ""),
            "request_id": self.headers.get("X-Request-ID", "")
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Không ghi query string hoặc credential vào backend log.
        print("backend method=%s path=%s" %
              (self.command, urlsplit(self.path).path), flush=True)

ThreadingHTTPServer(("127.0.0.1", 19091), Handler).serve_forever()
```

Backend trả lại method/path/query và một số header để test proxy contract. Nó không ghi query string vào log server.

### 15.3. Chạy backend

Mở terminal riêng:

```bash
python3 /tmp/nginx-regression-lab/backend.py
```

Giữ terminal mở trong suốt lab.

### 15.4. Tạo Nginx candidate config

Lưu /tmp/nginx-regression-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-regression-lab/nginx.pid;
error_log /tmp/nginx-regression-lab/logs/error.log notice;

events {
    worker_connections 256;
}

http {
    log_format regression
        'time="$time_iso8601" host="$host" uri="$uri" '
        'status=$status request_time=$request_time '
        'upstream="$upstream_addr" upstream_status="$upstream_status"';

    access_log /tmp/nginx-regression-lab/logs/access.log regression;

    upstream app_backend {
        server 127.0.0.1:19091;
    }

    server {
        listen 127.0.0.1:18084 default_server;
        server_name _;
        return 404;
    }

    server {
        listen 127.0.0.1:18084;
        server_name app.test;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location ^~ /assets/ {
            alias /tmp/nginx-regression-lab/www/assets/;
            add_header Cache-Control "public, max-age=3600" always;
        }

        location ^~ /private/ {
            return 403;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }

        location / {
            default_type text/plain;
            return 200 "nginx-regression-lab\n";
        }
    }
}
```

Cấu hình có default virtual host, app virtual host, exact health location, static prefix, private prefix và API reverse proxy. proxy_pass không có URI suffix nên backend nhận URI có prefix /api/.

### 15.5. Kiểm tra candidate config

```bash
nginx -t \
  -c /tmp/nginx-regression-lab/nginx.conf \
  -p /tmp/nginx-regression-lab/
```

Chỉ tiếp tục khi exit code là 0. Nếu lỗi, đọc error log của lab và sửa candidate config.

### 15.6. Khởi động candidate Nginx

```bash
nginx \
  -c /tmp/nginx-regression-lab/nginx.conf \
  -p /tmp/nginx-regression-lab/
```

Xác nhận PID file nằm trong thư mục lab và port 18084 chỉ được dùng bởi instance này.

### 15.7. Tạo regression test script

Lưu /tmp/nginx-regression-lab/test.sh:

```bash
#!/usr/bin/env bash
set -euo pipefail

BASE="http://127.0.0.1:18084"
WORK="/tmp/nginx-regression-lab"
BODY="$WORK/response.body"
HEADERS="$WORK/response.headers"

fail() {
  printf 'FAIL: %s\n' "$1" >&2
  exit 1
}

request() {
  local path="$1"
  curl -sS -D "$HEADERS" -o "$BODY" \
    -w '%{http_code}' \
    -H 'Host: app.test' \
    "$BASE$path"
}

assert_status() {
  local expected="$1"
  local path="$2"
  local actual
  actual="$(request "$path")" || fail "curl failed for $path"

  if [[ "$actual" != "$expected" ]]; then
    fail "$path expected HTTP $expected, got $actual"
  fi
  printf 'PASS status %s %s\n' "$expected" "$path"
}

assert_body_contains() {
  local expected="$1"
  grep -Fq "$expected" "$BODY" || fail "body missing: $expected"
}

assert_header_contains() {
  local expected="$1"
  grep -Fqi "$expected" "$HEADERS" || fail "header missing: $expected"
}

assert_status 200 /health
assert_body_contains "ok"

assert_status 200 /assets/app.txt
assert_body_contains "asset-fixture-v1"
assert_header_contains "Cache-Control: public, max-age=3600"

assert_status 403 /private/report

assert_status 200 /
assert_body_contains "nginx-regression-lab"

API_BODY="$(curl -sS -H 'Host: app.test' \
  "$BASE/api/echo?case=regression")"

printf '%s' "$API_BODY" | jq -e \
  '.method == "GET" and
   .path == "/api/echo" and
   .query == "case=regression" and
   .host == "app.test" and
   .forwarded_proto == "http" and
   (.request_id | length > 0)' >/dev/null ||
  fail "API proxy contract mismatch"

UNKNOWN_STATUS="$(curl -sS -o "$BODY" -w '%{http_code}' \
  -H 'Host: unknown.test' "$BASE/")"

[[ "$UNKNOWN_STATUS" == "404" ]] ||
  fail "unknown host expected HTTP 404, got $UNKNOWN_STATUS"

printf 'PASS unknown virtual host rejected\n'
printf 'ALL REGRESSION TESTS PASSED\n'
```

Cấp quyền chạy:

```bash
chmod +x /tmp/nginx-regression-lab/test.sh
```

### 15.8. Chạy regression suite

```bash
/tmp/nginx-regression-lab/test.sh
```

Kết quả mong đợi:

- /health trả 200 và body ok.
- Static asset trả 200, đúng nội dung và Cache-Control.
- /private/report trả 403.
- Root route trả nội dung lab.
- /api/echo tới đúng backend với URI/query/Host/forwarded proto/request ID đúng.
- Host không khai báo trả 404 từ default server.
- Kết thúc bằng ALL REGRESSION TESTS PASSED.

### 15.9. Tạo thay đổi có chủ đích để kiểm tra regression

Trong môi trường lab, thử đổi proxy_pass http://app_backend; thành proxy_pass http://app_backend/;. Chạy lại suite.

Test JSON của API phải fail vì backend nhận path đã bị strip prefix /api/. Khôi phục cấu hình ban đầu, chạy nginx -t, reload lab và chạy lại suite để xác nhận PASS.

Bài tập này chứng minh một thay đổi dấu slash nhỏ có thể đổi contract URI dù request vẫn trả HTTP 200.

### 15.10. Kiểm tra log

```bash
tail -n 30 /tmp/nginx-regression-lab/logs/access.log
tail -n 30 /tmp/nginx-regression-lab/logs/error.log
```

Đối chiếu host, URI, status, upstream address và timing. Xác nhận request API có upstream, còn /health và static asset không cần upstream.

### 15.11. Dừng lab

```bash
nginx -s quit \
  -c /tmp/nginx-regression-lab/nginx.conf \
  -p /tmp/nginx-regression-lab/
```

Dừng Python backend trong terminal riêng. Xác nhận process lab đã thoát trước khi dọn thư mục. Không dùng lệnh stop mặc định để dừng Nginx production.

## 16. Acceptance gates trước và sau rollout

### 16.1. Gate trước rollout

Chỉ promote candidate khi:

- Config test PASS bằng đúng Nginx binary/version.
- Diff config đã review.
- Regression suite bắt buộc PASS.
- Negative/security tests PASS.
- TLS/chain/SNI PASS nếu thay đổi liên quan HTTPS.
- Upstream/timeout/retry tests PASS nếu thay đổi proxy behavior.
- Performance không vượt ngưỡng regression cho phép.
- Log/metrics đủ quan sát.
- Rollback artifact/config đã sẵn sàng.

### 16.2. Canary hoặc staged rollout

Nếu có thể, chuyển traffic theo từng bước. Mỗi bước kiểm tra 2xx/4xx/5xx theo route và version, 502/503/504, p95/p99 latency, upstream connection/read errors, CPU/memory/connection count, business success metrics và log ingestion delay/drop.

Dừng tăng traffic khi một tiêu chí bắt buộc fail. Rollback theo runbook đã chuẩn bị.

### 16.3. Gate sau rollout

Kiểm tra endpoint thực tế qua DNS/load balancer, không chỉ gọi loopback. Xác minh certificate serial, response header, backend version, request ID và metrics. Theo dõi đủ lâu để bao phủ traffic pattern quan trọng và cache warm-up.

### 16.4. Khi nào rollback?

Rollback khi route quan trọng trả status/body sai, host không tin cậy truy cập được endpoint nội bộ, TLS verification/hostname/chain fail, 5xx hoặc latency vượt ngưỡng SLO đã đặt, rate limit/access control bị bypass hoặc chặn nhầm nghiêm trọng, cache làm lộ dữ liệu giữa user, log thiếu field cần thiết hoặc chứa secret, hay Nginx reload/config state không xác định được.

Không chờ đủ mọi dashboard nếu phát hiện security regression nghiêm trọng.

## 17. Quản lý test suite và tránh flaky tests

### 17.1. Test độc lập và deterministic

Một test nên có kết quả ổn định với fixture kiểm soát được. Tránh phụ thuộc Internet, DNS công cộng, CA production hoặc backend dùng chung nếu không cần.

Dùng test hostname .test, loopback listener, dữ liệu cố định và cleanup rõ ràng.

### 17.2. Không phụ thuộc thứ tự

Mỗi test nên tự chuẩn bị state hoặc reset fixture. Nếu test cache phụ thuộc request trước đó, ghi rõ warm-up. Nếu test rate limit, dùng zone/key riêng hoặc reset instance giữa các case.

### 17.3. Tách dynamic fields

Request ID, timestamp, upstream ephemeral port và latency thay đổi giữa lần chạy. Không so sánh toàn bộ log byte-for-byte. Parse log và assert các field contract; bỏ qua field dynamic hoặc so trong range.

### 17.4. Retry không che lỗi

Test failover phải xác nhận cả attempt đầu và attempt sau. Nếu chỉ assert status 200 cuối cùng, backend primary hỏng có thể bị che giấu bởi backup.

### 17.5. Test theo risk

Ưu tiên test nhiều hơn cho public/private boundary, TLS termination và upstream TLS, rewrite/location precedence, identity/forwarded headers, cache key và authenticated response, retry của request có side effect, rate limit/trusted IP và thay đổi listener/worker/timeout/connection settings.

## 18. Troubleshooting khi regression test thất bại

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| nginx -t fail | Syntax/context/module/file permission | Error output, nginx -V, file path |
| nginx -t pass nhưng route sai | Location precedence hoặc server selection | Host header, nginx -T, test matrix |
| API trả 200 nhưng backend path sai | proxy_pass URI suffix/rewrite | Backend echo path, slash semantics |
| Host lạ vào app | Default server/listen không đúng | Test unknown Host trên từng listen socket |
| TLS sai certificate | SNI/server_name hoặc cert path | openssl s_client với -servername |
| TLS verify fail tới backend | CA/SAN/SNI không đúng | proxy_ssl_name, trusted CA, upstream cert |
| 403 ngoài dự kiến | allow/deny/auth/location match | Matched location, source IP, auth result |
| Private path bị public | Prefix/regex location hoặc static alias | Test encoded path, location precedence |
| Header không có | proxy_set_header/add_header context hoặc inheritance | Capture response, backend echo |
| Query/path bị đổi | rewrite hoặc proxy_pass URI | Echo backend path/query |
| Test status pass nhưng body sai | Chỉ assert status | Parse JSON/schema và fixture value |
| Test cache trả dữ liệu user khác | Cache key/Authorization/Cookie policy | Test hai identity và cache HIT |
| Rate limit test không ổn định | Shared key, burst, NAT hoặc state chưa reset | Dùng key riêng, reset lab |
| 502/504 tăng sau deploy | Backend, timeout, retry hoặc capacity | Upstream variables/error log |
| Test perf dao động | Load generator/resource/cache khác nhau | Chuẩn hóa test profile và baseline |
| Log parser fail | JSON escaping/schema/trailing comma | Parse từng dòng bằng JSON parser |
| CI output lộ cấu hình | In toàn bộ nginx -T hoặc secret | Redact/limit artifact access |
| Candidate chiếm port production | Không tách listener/PID | Dùng port, PID, prefix và logs riêng |
| Rollback nhưng lỗi vẫn còn | Instance/config khác chưa revert | Kiểm tra tất cả replicas và active config |
| Test flake do DNS | Dùng hostname public hoặc resolver không ổn định | --resolve/hosts fixture và loopback |

### 18.1. Thu thập evidence tối thiểu

Khi test fail, lưu test ID/request, expected/actual status, headers và body đã redact, Nginx version/config revision, access/error log tương ứng request ID, backend log và upstream timing, thời điểm/environment/test fixture version.

Không paste private key, token, cookie hoặc full environment vào bug report.

### 18.2. Xác minh instance đang test

Một nguyên nhân thường gặp là test gửi tới instance khác với instance vừa reload. Kiểm tra listener/PID/config path, container name, port mapping và version marker. Không coi command reload trả exit code 0 là bằng chứng endpoint đã nhận cấu hình mới.

## 19. Bài tập vận dụng có đáp án

### Bài 1. Syntax validation

nginx -t pass có chứng minh request /api/orders tới đúng backend không?

**Đáp án:** Không. Nó kiểm tra cấu hình và tài nguyên Nginx cần mở; cần integration test gửi request và kiểm tra backend nhận URI/headers.

### Bài 2. Acceptance criteria

Yêu cầu “API phải hoạt động nhanh” có đủ cụ thể không?

**Đáp án:** Không. Cần định nghĩa route, tải/concurrency, latency percentile, error rate và test window.

### Bài 3. Default server

Vì sao phải test Host không được khai báo?

**Đáp án:** Để xác nhận request không khớp virtual host không rơi vào application hoặc endpoint nội bộ ngoài ý muốn.

### Bài 4. Location precedence

Thêm regex location có thể làm thay đổi route prefix hiện tại không?

**Đáp án:** Có. Regex được xét theo thứ tự khai báo trừ trường hợp prefix ^~ chặn regex; cần test route overlap.

### Bài 5. proxy_pass slash

Vì sao đổi proxy_pass từ http://backend sang http://backend/ có thể phá API?

**Đáp án:** URI suffix / thay phần prefix khớp location trước khi chuyển tới upstream, làm backend nhận path khác.

### Bài 6. Status và body

Một test chỉ assert HTTP 200 có đủ kiểm tra response contract không?

**Đáp án:** Không. Cần kiểm tra Content-Type, body/schema, headers và dữ liệu đại diện.

### Bài 7. SNI

Gọi HTTPS bằng IP và không gửi SNI có thể bỏ sót lỗi gì?

**Đáp án:** Có thể không kiểm tra certificate/vhost đúng hostname. Dùng hostname và SNI rõ ràng.

### Bài 8. TLS verify

Dùng curl -k có thể làm test TLS verification PASS không?

**Đáp án:** Không. -k bỏ qua xác minh certificate. Dùng CA trust đúng và hostname verification.

### Bài 9. Forwarded header

Client tự gửi X-Forwarded-For. Test cần xác minh điều gì?

**Đáp án:** Chỉ trusted proxy được phép cung cấp client IP; header do client gửi không được làm giả IP/identity.

### Bài 10. Cache isolation

Hai user nhận cùng URL nhưng nội dung riêng tư. Cần test gì?

**Đáp án:** Test cache key và bypass theo Authorization/Cookie; đảm bảo response user này không được trả cho user kia.

### Bài 11. Retry

Test failover chỉ kiểm tra response 200 cuối cùng có đủ không?

**Đáp án:** Không. Phải xác nhận upstream attempt, primary failure, backup selection và không có side effect trùng.

### Bài 12. Performance

So sánh p95 trước/sau deploy nhưng dùng concurrency và cache state khác nhau có đáng tin không?

**Đáp án:** Không. Chuẩn hóa workload, dataset, cache state, resource và thời gian đo.

### Bài 13. Regression scope

Đổi real_ip_header có thể ảnh hưởng rate limiting không?

**Đáp án:** Có. Nếu rate-limit key dựa trên $binary_remote_addr, thay real IP processing có thể thay key và nhóm client.

### Bài 14. Config candidate

Vì sao candidate Nginx cần PID và port riêng?

**Đáp án:** Để không điều khiển nhầm production master hoặc tranh chấp listener khi chạy integration tests.

### Bài 15. Log schema

Có nên so sánh access log byte-for-byte qua hai lần test không?

**Đáp án:** Không nếu có timestamp/request ID/latency động. Parse và assert field contract, bỏ qua hoặc chuẩn hóa giá trị động.

### Bài 16. Security gate

Nếu private path bị truy cập công khai nhưng mọi API test khác PASS, có được promote không?

**Đáp án:** Không. Security acceptance criterion bắt buộc phải chặn rollout.

### Bài 17. Post-deploy

Sau reload, vì sao cần test qua public DNS/load balancer?

**Đáp án:** Để kiểm tra routing, certificate, proxy chain và endpoint thực tế; loopback test không chứng minh toàn bộ đường đi production đúng.

### Bài 18. Rollback

Rollback config file nhưng không xác minh mọi Nginx replica đã nhận bản cũ có đủ không?

**Đáp án:** Không. Cần kiểm tra active config/version trên từng replica và gửi request xác minh sau rollback.

## 20. Checklist acceptance và regression

### Trước khi sửa

- [ ] Ghi nhận Nginx version, image digest và modules.
- [ ] Lưu config revision/checksum hiện tại.
- [ ] Xác định host, path, method, upstream và policy bị ảnh hưởng.
- [ ] Ghi baseline status, latency, error rate và TLS metadata.
- [ ] Lập regression matrix theo risk.
- [ ] Viết expected status/header/body và evidence cho từng test.

### Kiểm tra cấu hình

- [ ] Chạy nginx -t bằng đúng binary/config/prefix.
- [ ] Review nginx -T trong môi trường được bảo vệ.
- [ ] Kiểm tra include, context, inheritance và duplicate listener.
- [ ] Review default server và virtual host.
- [ ] Review exact/prefix/regex location precedence.
- [ ] Review proxy_pass URI/rewrite semantics.
- [ ] Kiểm tra certificate/key paths và upstream trust.
- [ ] Kiểm tra access control, rate limit, cache và logging.

### Functional/security regression

- [ ] Test hostname chính, alias và unknown Host.
- [ ] Test path có/không trailing slash và route overlap.
- [ ] Test method và OPTIONS theo contract.
- [ ] Test backend nhận đúng URI/query/Host/forwarded headers.
- [ ] Test status, body, response headers và Content-Type.
- [ ] Test public/private path, auth và IP allow/deny.
- [ ] Test path traversal/encoded path cho route nhạy cảm.
- [ ] Test rate limit, cache isolation và cache bypass.
- [ ] Test upstream healthy/unavailable/slow/reset/retry.
- [ ] Test TLS SAN, chain, SNI và upstream certificate verification.
- [ ] Test request ID, access/error log và không lộ secret.

### Hiệu năng và rollout

- [ ] Test profile trước/sau có cùng workload.
- [ ] So sánh p50/p95/p99, throughput và 5xx.
- [ ] Đánh giá CPU, memory, connection và backend saturation.
- [ ] Candidate được test trên instance/port/PID/log riêng.
- [ ] Tất cả mandatory acceptance gates PASS.
- [ ] Có artifact/config rollback đã biết tốt.
- [ ] Canary/staged rollout có ngưỡng dừng rõ.
- [ ] Sau rollout test qua DNS/load balancer và xác minh mọi replica.
- [ ] Theo dõi metrics/log đủ lâu sau thay đổi.

## 21. Tổng kết

Một thay đổi Nginx chỉ nên được chấp nhận khi hành vi cần thiết đã được mô tả thành tiêu chí đo được và được kiểm tra bằng request thực. **nginx -t** là bước bắt buộc để kiểm tra cấu hình, nhưng không chứng minh virtual host, location, proxy_pass, backend, TLS hoặc access policy hoạt động đúng. Cần kết hợp config review, integration test, end-to-end test, security test và performance test theo phạm vi ảnh hưởng.

Regression matrix nên bao gồm host/path/method, URI mapping, forwarded headers, response contract, TLS/SNI, access control, cache, timeout/retry và logging. Test cả luồng thành công, bị từ chối, boundary và failure. Khi test upstream retry, xác minh attempt và side effect; khi test cache, xác minh dữ liệu không bị chia sẻ giữa user; khi test TLS, không bỏ qua certificate verification.

Trước rollout, chạy candidate config trong instance cô lập với port/PID/log riêng, cùng version/module với production. Chỉ promote khi các acceptance gates bắt buộc PASS và rollback artifact đã sẵn sàng. Sau reload, xác minh endpoint qua đường đi thực tế, kiểm tra từng replica, metrics và log. Test report cần lưu bằng chứng đủ để tái hiện nhưng không chứa secret hoặc dữ liệu nhạy cảm.

## Tài liệu tham khảo

- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html)
- [NGINX — Command-line parameters](https://nginx.org/en/docs/switches.html)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — Configuring HTTPS Servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Test::Nginx — OpenResty test framework](https://github.com/openresty/test-nginx)
- [curl — Command line tool and library](https://curl.se/docs/)
- [jq — Command-line JSON processor](https://jqlang.org/manual/)
