# Xác thực, TLS, timeout và lỗi khi gọi API

Jaeger v2 cung cấp Query service để tìm trace, lấy chi tiết một trace và truy vấn metadata như service, operation hoặc dependency. Các API này thường được gọi từ Jaeger UI, công cụ vận hành hoặc ứng dụng nội bộ. Khi đưa Query API vào môi trường dùng chung hoặc production, cần bảo vệ endpoint, mã hóa kết nối, giới hạn thời gian chờ và xử lý lỗi theo từng lớp.

Một điểm kiến trúc cần nhớ: Jaeger Query tập trung vào truy vấn trace và metadata; không nên mặc định rằng việc bật Query service đồng nghĩa API đã có cơ chế xác thực người dùng và phân quyền theo service/tenant. Nhiều triển khai đặt reverse proxy, API gateway hoặc ingress có xác thực ở phía trước Jaeger, đồng thời giới hạn mạng truy cập trực tiếp đến Query. Hãy xác minh tính năng bảo mật có sẵn của đúng Jaeger release và storage/tenancy setup trước khi quyết định điểm thực thi authentication và authorization.

## 1. Các API thường được bảo vệ

Jaeger Query HTTP API cung cấp các endpoint phổ biến sau (đường dẫn và khả năng cụ thể cần đối chiếu phiên bản đang chạy):

| Endpoint | Mục đích | Dữ liệu nhạy cảm có thể lộ |
|---|---|---|
| `GET /api/services` | Liệt kê service có trace | Tên service và cấu trúc hệ thống |
| `GET /api/operations` | Liệt kê operation theo service | Route, tên tác vụ và chức năng nội bộ |
| `GET /api/traces` | Tìm trace theo service, operation, tag, thời gian và duration | Span, attributes, lỗi và metadata request |
| `GET /api/traces/{traceID}` | Lấy chi tiết trace theo ID | Toàn bộ span và attributes được lưu cho trace |
| `GET /api/dependencies` | Truy vấn quan hệ phụ thuộc giữa service trong khoảng thời gian | Topology và các kết nối nội bộ |

Trace có thể chứa URL, query parameters, SQL, user ID, email, exception message, tenant identifier hoặc dữ liệu nghiệp vụ. Ngay cả endpoint chỉ liệt kê service cũng có thể tiết lộ tên hệ thống nội bộ. Vì vậy, nên bảo vệ toàn bộ Query API thay vì chỉ bảo vệ endpoint trả về trace detail.

## 2. Phân biệt authentication, authorization và network access

Ba lớp kiểm soát này giải quyết ba câu hỏi khác nhau:

- **Authentication:** client là ai? Ví dụ user đăng nhập qua OIDC, service dùng bearer token, hoặc client chứng minh danh tính bằng certificate mTLS.
- **Authorization:** danh tính đó được phép làm gì? Ví dụ chỉ nhóm on-call được truy vấn trace production, còn nhóm khác chỉ được truy cập staging.
- **Network access:** client có thể kết nối đến Query endpoint hay không? Ví dụ chỉ gateway trong namespace quan sát được phép truy cập port Query.

TLS mã hóa đường truyền và có thể xác thực client nếu dùng mTLS, nhưng TLS server thông thường không tự quyết định user được xem trace nào. Tương tự, NetworkPolicy chỉ giới hạn kết nối mạng; nó không thay thế xác thực danh tính ở tầng HTTP.

Một kiến trúc phổ biến:

```text
Người dùng / service client
          |
          | HTTPS + OIDC/Bearer token
          v
Ingress / API Gateway / Reverse Proxy
  - xác thực danh tính
  - kiểm tra quyền
  - rate limit / request size / timeout
          |
          | TLS nội bộ hoặc mTLS
          v
       Jaeger Query
          |
          v
       Trace storage
```

Gateway là điểm kiểm soát truy cập bên ngoài. Query chỉ nên nhận traffic từ gateway hoặc các client nội bộ được phép. Không expose trực tiếp port Query ra Internet nếu chưa có lớp xác thực và kiểm soát truy cập phù hợp.

## 3. Chọn mô hình xác thực

Tùy hạ tầng, có thể chọn một hoặc kết hợp các cơ chế sau:

| Cơ chế | Cách hoạt động | Phù hợp khi |
|---|---|---|
| OIDC/OAuth2 tại gateway | User đăng nhập qua identity provider; gateway xác minh session/token | Jaeger UI dành cho nhiều người dùng nội bộ |
| Bearer token | Client gửi access token trong `Authorization` header | Service-to-service hoặc script tự động |
| Basic authentication | Client gửi username/password qua HTTPS | Công cụ nội bộ đơn giản hoặc môi trường hạn chế; cần quản lý password chặt |
| mTLS | Client trình certificate; gateway hoặc Query xác minh CA và identity | Workload-to-workload trong hạ tầng có PKI |
| Network allowlist | Chỉ cho phép CIDR, namespace hoặc workload đã xác định | Lớp phòng thủ bổ sung cho gateway/service nội bộ |

Không nên nhúng user/password dài hạn vào mã nguồn, URL hoặc query string. Token phải có audience, issuer, thời hạn và scope phù hợp. Nếu gateway xác thực OIDC rồi chuyển tiếp request, cần quyết định rõ header identity nào được tin cậy và phải xóa các header cùng tên do client tự gửi để tránh giả mạo danh tính.

### Jaeger Query có tự cung cấp phân quyền người dùng không?

Không nên giả định Jaeger Query mặc định cung cấp user directory, login flow, RBAC đầy đủ hoặc policy theo từng service. Trong nhiều triển khai, authentication/authorization được thực hiện ở ingress, reverse proxy hoặc API gateway. Nếu phiên bản Jaeger hoặc thành phần tenancy được triển khai có hỗ trợ cơ chế bổ sung, hãy xác minh cấu hình và giới hạn của nó trong tài liệu đúng phiên bản.

Đặc biệt, nếu mọi người dùng đi qua cùng một gateway identity đến cùng một Query/storage backend, gateway chỉ xác thực user chưa chắc đã tạo được cách ly dữ liệu theo tenant. Cần có policy thực sự ràng buộc danh tính với tenant/backend/index hoặc lớp query; không chỉ dựa vào việc thêm một header `X-Tenant-ID` do client tự chọn.

## 4. Bảo vệ Jaeger UI và API cùng một chính sách

Jaeger UI thường gọi Query API từ trình duyệt. Nếu chỉ bảo vệ một số endpoint nhưng để các endpoint khác truy cập trực tiếp, người dùng vẫn có thể thu thập metadata hoặc trace qua API chưa được bảo vệ.

Khi đặt UI sau gateway:

1. Bảo vệ trang UI và toàn bộ đường dẫn API bằng cùng cơ chế xác thực.
2. Đảm bảo request XHR/fetch của UI gửi credential theo cách mà gateway hỗ trợ.
3. Giữ các API route như `/api/*` đi qua cùng host/gateway policy.
4. Nếu UI chạy dưới subpath, cấu hình base path và proxy rewrite nhất quán cho UI lẫn API.
5. Không để đường dẫn Query nội bộ có thể truy cập vòng qua gateway.
6. Kiểm tra cả endpoint health/metrics; chỉ công khai những endpoint thực sự cần thiết.

Nếu OIDC gateway dùng cookie session, cần cấu hình SameSite, Secure, CSRF và logout phù hợp. Nếu dùng bearer token cho API, không đặt token vào URL vì URL thường xuất hiện trong access log, browser history và telemetry.

## 5. TLS cho kết nối client đến Query

TLS bảo vệ dữ liệu trên đường truyền và xác thực server bằng certificate. Client phải xác minh certificate chain và hostname/SAN; tắt xác minh certificate để “chạy cho được” làm mất phần quan trọng của bảo vệ TLS.

Có hai cách triển khai phổ biến:

- **TLS termination tại ingress/gateway:** trình duyệt hoặc client kết nối HTTPS đến gateway; gateway chuyển request đến Query qua mạng nội bộ. Có thể dùng TLS hoặc mTLS tiếp tục ở hop nội bộ.
- **TLS trực tiếp tại Query server:** chỉ dùng khi HTTP server của Jaeger v2 release và cấu hình extension đang chạy hỗ trợ TLS theo schema tương ứng. Kiểm tra tài liệu và sample config của đúng phiên bản; không sao chép khóa TLS của receiver OTLP sang Query một cách máy móc.

Với production, nên dùng HTTPS cho cả client bên ngoài lẫn kết nối nội bộ qua các network boundary. Nếu gateway và Query chạy cùng cluster, TLS nội bộ hoặc mTLS giúp giảm nguy cơ một workload khác trong cluster nghe lén hoặc giả mạo service.

### Ví dụ reverse proxy Nginx

Ví dụ tối giản minh họa TLS termination tại Nginx và proxy đến Jaeger Query nội bộ:

```nginx
server {
    listen 443 ssl;
    server_name tracing.example.internal;

    ssl_certificate     /etc/nginx/tls/tls.crt;
    ssl_certificate_key /etc/nginx/tls/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://jaeger-query.observability.svc:16686;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

Đoạn cấu hình trên chỉ minh họa TLS và proxy timeout. Nó **chưa cấu hình authentication**; cần thêm OIDC/auth_request, mTLS hoặc cơ chế xác thực phù hợp trước khi dùng. Không expose Nginx route công khai khi chưa có policy truy cập. Backend service name, port, certificate và timeout phải được điều chỉnh theo deployment thực tế.

## 6. mTLS cho service-to-service

Với mTLS, gateway hoặc client và Query xác thực lẫn nhau bằng certificate. Mô hình này phù hợp khi API được gọi bởi automation, internal portal hoặc workload trong cluster.

Các bước thiết kế:

1. Chọn CA tin cậy để cấp certificate cho gateway và Query service.
2. Certificate server phải có SAN khớp DNS name mà client dùng.
3. Client certificate phải gắn với workload identity có thể nhận diện.
4. Cấu hình server yêu cầu và xác minh client certificate nếu muốn bắt buộc mTLS.
5. Cấp quyền theo identity ở gateway hoặc lớp authorization tương ứng.
6. Rotate certificate trước khi hết hạn và theo dõi lỗi handshake.

Nếu TLS kết thúc tại gateway, Query không nhìn thấy client certificate gốc trừ khi gateway chuyển identity qua một kênh tin cậy. Không tin header client tự gửi để đại diện certificate identity. Gateway phải loại bỏ header giả từ bên ngoài và tự tạo header đã xác minh, đồng thời chỉ cho gateway truy cập Query.

## 7. Bearer token và quản lý credential

Với API client, bearer token thường được gửi qua HTTP header:

```http
GET /api/services HTTP/1.1
Host: tracing.example.internal
Authorization: Bearer <access-token>
Accept: application/json
```

Ví dụ gọi bằng curl:

```bash
curl --fail-with-body \
  --connect-timeout 3 \
  --max-time 15 \
  --header "Authorization: Bearer ${JAEGER_QUERY_TOKEN}" \
  --header "Accept: application/json" \
  "https://tracing.example.internal/api/services"
```

Lệnh giả định token đã được cấp từ identity provider và lưu trong biến môi trường an toàn. Không bật `set -x`, không in token ra log và không đưa token vào shell history bằng cách gõ trực tiếp giá trị. Trong môi trường cần CA riêng, cấu hình trust store hoặc `--cacert /path/to/ca.crt`; không dùng `-k`/`--insecure` làm giải pháp production.

Token nên có thời hạn ngắn, audience giới hạn cho gateway/API và scope tối thiểu. Khi token hết hạn, client cần lấy token mới theo flow được phê duyệt; không tự retry vô hạn cùng token đã bị từ chối.

## 8. CORS khi UI và API khác origin

Nếu Jaeger UI và Query API có host khác nhau, browser áp dụng Same-Origin Policy. Gateway/API có thể cần CORS policy cho origin UI được phép. CORS không phải authentication: nó chỉ là chính sách mà browser dùng để quyết định JavaScript có được đọc response hay không; curl hoặc client server-to-server không bị CORS ngăn cản.

Khi cấu hình CORS:

- Chỉ allow origin cụ thể của Jaeger UI, không dùng `*` nếu có credential.
- Chỉ cho phép method cần thiết, thường là GET và OPTIONS cho API đọc.
- Chỉ cho phép header cần thiết như `Authorization` và `Content-Type`.
- Nếu dùng cookie, cấu hình `Access-Control-Allow-Credentials` cùng origin chính xác và chính sách CSRF.
- Trả lời preflight OPTIONS qua gateway mà không bỏ qua authentication policy cho request thực tế.

Tốt nhất, nếu kiến trúc cho phép, đặt UI và API dưới cùng origin để giảm độ phức tạp CORS và cookie.

## 9. Timeout là nhiều giới hạn ở nhiều lớp

Một request Query có thể đi qua browser/client, DNS, load balancer, ingress, gateway, Jaeger Query, storage plugin và database. Mỗi lớp có timeout riêng. Timeout ngắn nhất trên đường đi có thể kết thúc request trước khi lớp phía sau hoàn tất.

| Lớp | Timeout cần xem xét | Hệ quả khi quá hạn |
|---|---|---|
| DNS/connect | Thời gian phân giải tên và thiết lập TCP/TLS | Client không kết nối được đến gateway |
| Client total timeout | Tổng thời gian chờ response | Client dừng chờ, dù Query có thể vẫn đang xử lý |
| Gateway upstream connect | Thời gian gateway kết nối đến Query | Gateway trả lỗi kết nối/upstream |
| Gateway read/response | Thời gian chờ Query trả dữ liệu | Thường trả 504 hoặc đóng kết nối |
| Jaeger Query/server | Thời gian xử lý request nếu có giới hạn được cấu hình | Query hủy hoặc kết thúc xử lý theo deadline |
| Storage/backend | Search timeout, query timeout hoặc request timeout | Query có thể trả lỗi backend hoặc hết deadline |

Không đặt timeout client thấp hơn gateway một cách tùy tiện. Nếu client dừng sau 5 giây trong khi gateway và Query cho phép 30 giây, client có thể báo timeout dù server vẫn xử lý; retry ngay có thể tạo thêm truy vấn trùng và tăng tải.

Một quy tắc thiết kế là chọn timeout có thứ tự rõ ràng: connect timeout ngắn; client total timeout đủ cho request dự kiến; gateway upstream timeout dài hơn ngân sách xử lý của Query một khoảng hợp lý; backend timeout không nên khiến request vượt ngân sách tổng. Giá trị cụ thể phải dựa trên latency thực tế, loại truy vấn và SLO.

## 10. Chọn timeout theo loại truy vấn

Không phải mọi endpoint đều có chi phí giống nhau:

| Truy vấn | Đặc điểm | Hướng đặt timeout |
|---|---|---|
| Liệt kê services/operations | Thường trả metadata nhỏ, có thể cache | Timeout ngắn hơn, cảnh báo nếu chậm bất thường |
| Lấy trace theo ID | Kích thước phụ thuộc số span và attributes | Cho phép ngân sách lớn hơn metadata nhưng giới hạn response size |
| Search theo time range rộng | Có thể quét nhiều index và nhiều document | Giới hạn time range, filter và result limit; timeout phù hợp với backend |
| Dependencies | Có thể tổng hợp dữ liệu trên khoảng thời gian lớn | Giới hạn time range và tần suất refresh |
| Monitor/SPM | Có thể chạy aggregation trên storage hoặc metrics backend | Tách timeout và rate limit phù hợp với chi phí aggregation |

Nếu truy vấn thường xuyên timeout, đừng chỉ tăng timeout. Kiểm tra time range, result limit, index/retention, storage health, concurrency và query cardinality. Một truy vấn quá rộng có thể tiếp tục tiêu tốn CPU/heap sau khi client đã ngắt kết nối, tùy cách server và backend xử lý cancellation.

## 11. Ví dụ timeout cho curl và HTTP client

Với curl:

```bash
curl --fail-with-body \
  --connect-timeout 3 \
  --max-time 20 \
  --header "Authorization: Bearer ${JAEGER_QUERY_TOKEN}" \
  "https://tracing.example.internal/api/traces?service=checkout&lookback=15m&limit=20"
```

- `--connect-timeout` giới hạn thời gian thiết lập kết nối.
- `--max-time` giới hạn tổng thời gian cho toàn bộ transfer.
- `--fail-with-body` giữ response body để có thể đọc lỗi HTTP nhưng trả exit code khác 0 với status lỗi.

Với ứng dụng, đặt cả connect timeout và request deadline/total timeout. Nếu dùng HTTP client có connection pool, theo dõi thêm thời gian chờ lấy connection từ pool. Đặt deadline theo từng request thay vì chỉ dựa vào timeout mặc định của thư viện.

## 12. Xử lý lỗi HTTP theo nhóm

Các status code thường gặp khi gọi API qua gateway:

| HTTP status | Ý nghĩa phổ biến | Hướng xử lý |
|---|---|---|
| `200` | Request thành công | Kiểm tra payload; kết quả rỗng vẫn có thể là 200 |
| `400` | Query parameter, trace ID hoặc request không hợp lệ | Sửa input; không retry cùng request không đổi |
| `401` | Thiếu hoặc credential không hợp lệ/hết hạn | Lấy token/credential mới; kiểm tra header và clock của client |
| `403` | Đã xác thực nhưng không có quyền | Kiểm tra policy, scope, role hoặc tenant; không retry liên tục |
| `404` | Route không tồn tại hoặc trace không tìm thấy tùy endpoint | Xác minh path, base path, trace ID và retention |
| `408` | Request timeout ở một lớp HTTP | Kiểm tra client/gateway deadline và thời gian xử lý |
| `429` | Rate limit hoặc quota bị vượt | Giảm concurrency, tôn trọng `Retry-After` nếu có |
| `500` | Lỗi nội bộ Query/gateway | Xem server log và correlation/request ID; retry có giới hạn nếu phù hợp |
| `502` | Gateway nhận response upstream không hợp lệ hoặc upstream lỗi | Kiểm tra Query endpoint, network và proxy |
| `503` | Service tạm thời không sẵn sàng | Kiểm tra readiness, overload, backend và retry có backoff |
| `504` | Gateway timeout khi chờ upstream | So sánh gateway timeout với Query/storage latency |

Ý nghĩa chính xác phụ thuộc nơi tạo response. Ví dụ `401` có thể do gateway, không phải Jaeger; `404` trên `/api/traces/{traceID}` có thể có nghĩa trace không có trong storage, còn `404` trên toàn bộ `/api/*` có thể do proxy rewrite sai. Luôn đọc response body, response headers và log ở lớp phát sinh lỗi.

Một response `200` với danh sách trace rỗng thường không phải lỗi HTTP. Có thể không có trace khớp service, operation, tag, time range hoặc dữ liệu đã hết retention/chưa được ghi. Hãy phân biệt “không tìm thấy dữ liệu” với “API không hoạt động”.

## 13. Retry an toàn và backoff

Query API chủ yếu dùng GET để đọc dữ liệu, vì vậy retry thường an toàn hơn so với request thay đổi trạng thái. Tuy nhiên, retry vẫn tiêu tốn tài nguyên và có thể làm storage quá tải nếu nhiều client cùng retry.

Nguyên tắc:

- Không retry `400`, `401` hoặc `403` nếu input/credential/policy chưa thay đổi.
- Với `429`, tôn trọng `Retry-After` và giảm tốc độ/concurrency.
- Với `502`, `503`, `504` hoặc lỗi mạng tạm thời, retry có giới hạn và exponential backoff kèm jitter.
- Đặt tổng retry budget nằm trong client deadline.
- Không retry vô hạn hoặc retry đồng loạt ngay sau outage.
- Với request có query rất rộng, giảm time range/limit trước khi thử lại.

Ví dụ lịch backoff có jitter:

```text
Lần 1: chờ ngẫu nhiên trong khoảng 0.5–1 giây
Lần 2: chờ ngẫu nhiên trong khoảng 1–2 giây
Lần 3: chờ ngẫu nhiên trong khoảng 2–4 giây
Sau giới hạn retry: trả lỗi cho caller và ghi nhận request ID
```

Không dùng retry để che giấu lỗi xác thực hoặc mapping/storage. Nếu gateway trả 504 do backend liên tục chậm, tăng retry sẽ làm số truy vấn đồng thời tăng và có thể khiến tình trạng tệ hơn.

## 14. Đọc response body và request ID khi lỗi

Khi API trả lỗi, lưu lại:

- HTTP status và response body đã được lọc dữ liệu nhạy cảm.
- `Content-Type`, `Retry-After` và request/correlation ID nếu có.
- Endpoint và query parameters sau khi loại token/secret.
- Thời gian bắt đầu, thời gian hoàn tất và timeout của client.
- Trace ID hoặc service/operation dùng trong truy vấn nếu không nhạy cảm.

Gateway nên tạo hoặc chuyển tiếp một request ID duy nhất để đối chiếu access log và Jaeger Query log. Không ghi `Authorization` header, cookie, access token hoặc toàn bộ trace attributes nhạy cảm vào log lỗi. Nếu cần debug payload, dùng môi trường thử nghiệm và dữ liệu đã redact.

## 15. Chẩn đoán lỗi theo từng lớp

| Dấu hiệu | Lớp cần kiểm tra trước | Cách kiểm tra |
|---|---|---|
| DNS không resolve hoặc connection refused | DNS, Service, network policy | Kiểm tra hostname, port, endpoint và readiness của Query |
| TLS handshake failure | Certificate, CA, hostname, protocol | Kiểm tra chain, SAN, thời hạn certificate và trust store |
| `401` | Gateway authentication | Kiểm tra token issuer/audience/expiry, cookie session và header |
| `403` | Authorization policy | Kiểm tra role/scope/tenant mapping và policy gateway |
| UI tải được nhưng API bị 404 | Proxy route/base path | Kiểm tra rewrite và đường dẫn `/api/*` |
| CORS error trên browser | CORS/preflight | Kiểm tra origin, allowed headers/methods và credentials |
| `502` hoặc `503` | Gateway upstream và Query readiness | Kiểm tra DNS nội bộ, port, Pod restart và health |
| `504` hoặc client timeout | Query/storage latency và timeout chain | So sánh thời gian ở gateway, Query và backend |
| `200` nhưng kết quả rỗng | Query filters, sampling, retention và ingestion | Thử time range rộng hơn, bỏ filter từng bước và kiểm tra trace ID |
| API hoạt động nhưng dữ liệu lộ giữa nhóm | Authorization/tenancy | Kiểm tra cách gateway ràng buộc identity với tenant/storage, không chỉ header client gửi |

Thứ tự điều tra hiệu quả là xác nhận network/TLS trước, authentication sau, authorization tiếp theo, rồi mới đến Query và storage. Điều này tránh việc điều tra trace backend khi request chưa hề đến Jaeger.

## 16. Rate limiting, request size và bảo vệ Query

Query API là dịch vụ đọc có thể tiêu tốn nhiều tài nguyên khi truy vấn time range lớn hoặc trả về trace có hàng nghìn span. Gateway nên áp dụng:

- Rate limit theo user/service identity.
- Giới hạn concurrency và connection count.
- Giới hạn request/response size phù hợp.
- Giới hạn time range và result limit theo chính sách vận hành.
- Timeout riêng cho Search, trace detail và aggregation.
- Access log có request ID nhưng không ghi credential.
- Circuit breaker hoặc load shedding khi Query/storage quá tải.

Rate limit phải đủ cho hoạt động điều tra hợp lệ. Nên có quota khác nhau cho UI người dùng, automation và tác vụ batch. Không để một dashboard polling liên tục hoặc script quét nhiều trace chiếm hết tài nguyên Query.

## 17. Bài thực hành: bảo vệ Query API qua HTTPS và kiểm tra lỗi

Thực hiện trong môi trường staging có Jaeger v2 và gateway:

1. Đặt Jaeger Query trong mạng nội bộ, chỉ cho gateway truy cập service/port Query.
2. Cấu hình HTTPS certificate hợp lệ trên gateway và xác minh hostname từ client.
3. Bật OIDC hoặc bearer token validation ở gateway; tạo một user/service identity có quyền đọc.
4. Gọi `GET /api/services` với token hợp lệ và xác nhận response thành công.
5. Gọi cùng endpoint không có token; xác nhận gateway trả `401`.
6. Dùng token hợp lệ nhưng thiếu quyền; xác nhận policy trả `403` nếu hệ thống có phân quyền.
7. Gọi API với query parameter sai và xác nhận lỗi `400` được ghi nhận rõ.
8. Tạo truy vấn có time range rộng trong môi trường test, đặt client/gateway timeout ngắn để quan sát timeout và request ID.
9. Kiểm tra gateway log và Jaeger Query log để xác định request có đến Query hay không.
10. Thử certificate hết hạn hoặc CA không tin cậy trong môi trường lab riêng; xác nhận client từ chối TLS.
11. Kiểm tra rate limit và `Retry-After` nếu gateway hỗ trợ.

Kết quả đạt yêu cầu khi client chỉ truy cập qua HTTPS, request không có credential bị từ chối, identity được phân quyền đúng, timeout có thể truy vết qua request ID và lỗi được phân biệt giữa gateway, Query và storage.

## 18. Checklist production

- [ ] Jaeger Query không được expose trực tiếp ra Internet khi chưa có lớp bảo vệ.
- [ ] Authentication và authorization được đặt tại gateway hoặc cơ chế đã xác minh của release.
- [ ] UI và toàn bộ Query API dùng chung policy truy cập.
- [ ] Có TLS, xác minh certificate chain và hostname.
- [ ] mTLS được dùng khi cần xác thực workload-to-workload.
- [ ] Token/cookie/secret không nằm trong URL, source code hoặc access log.
- [ ] Header identity do gateway tạo được bảo vệ khỏi spoofing từ client.
- [ ] Có phân quyền thực sự theo user/team/tenant nếu yêu cầu cách ly dữ liệu.
- [ ] Timeout được cấu hình theo lớp và phù hợp latency/SLO.
- [ ] Retry có giới hạn, backoff và jitter; tôn trọng `Retry-After`.
- [ ] Không retry vô hạn lỗi 400/401/403.
- [ ] Có rate limit, concurrency limit và giới hạn query time range/result size.
- [ ] Có request ID/correlation ID để đối chiếu gateway và Query logs.
- [ ] Log không chứa bearer token, cookie hoặc trace attributes nhạy cảm.
- [ ] Đã thử các trường hợp 401, 403, 404, 429, 502, 503 và 504 trong staging.
- [ ] Đã kiểm tra CORS/base path nếu UI và API khác origin hoặc dùng subpath.
- [ ] Có quy trình rotate certificate, token và credential.

Bảo vệ Jaeger Query API cần phối hợp authentication, authorization, TLS và network policy. Gateway thường là điểm phù hợp để xác thực user/service, trong khi Jaeger Query tập trung phục vụ truy vấn trace; hãy xác minh khả năng của đúng phiên bản thay vì giả định API đã có RBAC mặc định. Timeout phải được thiết kế xuyên suốt client, gateway, Query và storage; lỗi cần được phân loại theo nơi phát sinh. Khi có retry, rate limit và request ID rõ ràng, nhóm vận hành có thể điều tra sự cố mà không tạo thêm tải hoặc vô tình làm lộ dữ liệu trace.

## Tài liệu tham khảo

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Query service deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [OWASP - REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
