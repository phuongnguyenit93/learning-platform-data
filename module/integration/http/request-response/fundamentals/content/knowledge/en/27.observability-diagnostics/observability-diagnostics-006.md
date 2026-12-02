# Đọc access log, log lỗi và thông tin do gateway bổ sung

Khi một HTTP request trả về `504 Gateway Timeout`, câu hỏi đầu tiên thường là “server nào bị chậm?”. Tuy nhiên, mã `504` mà client nhìn thấy có thể do API gateway tự sinh khi chờ upstream quá lâu; service ứng dụng thậm chí có thể chưa gửi một response HTTP hoàn chỉnh. Ngược lại, request trả `200 OK` rất nhanh có thể được phục vụ từ cache, không hề chạy vào service trong lượt gọi đó.

Muốn chẩn đoán chính xác, cần kết hợp **access log**, **error log** và **metadata do proxy/gateway ghi thêm**, rồi nối các mốc đó với đúng request. Bài này thuộc chương **Quan sát và chẩn đoán** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, sử dụng kiến thức về URL, method, status code, header, body, cache, redirect, content negotiation, phiên bản HTTP và kết nối trong toàn bộ hành trình client–server.

## 1. Ba loại thông tin, ba góc nhìn khác nhau

### Access log: điều gì đã xảy ra với request?

**Access log** thường ghi một bản ghi cho một HTTP request mà thành phần đó xử lý: thời điểm, URL/route, method, mã status trả về, số byte, thời gian và thông tin kết nối. Các web server và reverse proxy phổ biến thường ghi access log **khi xử lý request kết thúc**, dù thời điểm chính xác và những trường được lưu phụ thuộc cấu hình.

Một gateway có thể ghi rằng nó đã gửi `504` cho client. Bản ghi này mô tả **kết quả tại gateway**, chưa nói chắc origin có gửi `504` hay không.

### Error log: vì sao có bất thường?

**Error log** mô tả sự kiện nội bộ: không kết nối được upstream, timeout khi đọc response header, client đóng kết nối, lỗi TLS, bộ nhớ hoặc cấu hình. Một dòng error log có thể giúp giải thích access log, nhưng không phải mọi `4xx`/`5xx` đều đi kèm error log; ngược lại, một warning không nhất thiết biến response cuối thành lỗi.

### Gateway metadata: điều gì xảy ra ở chặng trung gian?

API gateway, ingress, load balancer, CDN hoặc reverse proxy có thể ghi/đính kèm thông tin bổ sung như:

- **upstream/service/cluster** mà request được định tuyến tới;
- **upstream status**, thời gian kết nối, thời gian chờ header, thời gian nhận response;
- **số lần thử lại (retry)** và nguyên nhân thất bại;
- **cache HIT/MISS/BYPASS**, WAF/rate-limit decision;
- **request ID/trace ID** dùng để đối chiếu log nhiều chặng.

Tên trường và cách tính do mỗi sản phẩm quy định. Không coi mọi gateway đều có cùng một bộ trường hoặc cùng ngữ nghĩa thời gian.

```mermaid
flowchart LR
    C["Client"] --> E["CDN / WAF / edge"]
    E --> G["API gateway / reverse proxy"]
    G --> A["Ứng dụng"]
    A --> D["Database / API khác"]
    E -.-> L1["Edge access / event log"]
    G -.-> L2["Gateway access + error log"]
    A -.-> L3["App access / application log"]
    D -.-> L4["Dependency log / trace"]
```

**Cùng một hành trình có thể sinh nhiều bản ghi**, không có quy tắc “một thao tác người dùng = một dòng log”. Redirect tạo request mới; retry có thể tạo nhiều upstream attempt; một trang web có thể song song tải HTML, JavaScript và API.

## 2. Đọc một dòng access log theo đúng ranh giới đo

Ví dụ một gateway xuất log JSON theo **schema giả định** (các trường này minh họa, không phải chuẩn bắt buộc):

```json
{
  "timestamp": "2026-11-29T09:00:00.210Z",
  "request_id": "req-7c91",
  "client_ip": "198.51.100.24",
  "method": "GET",
  "scheme": "https",
  "host": "api.example.test",
  "path": "/v1/products",
  "protocol": "HTTP/2",
  "status": 200,
  "duration_ms": 185,
  "response_body_bytes": 9216,
  "cache_status": "MISS",
  "upstream": "catalog-service",
  "upstream_status": 200,
  "upstream_duration_ms": 149
}
```

Ta chỉ có thể kết luận chắc từ bản ghi này rằng gateway **ghi nhận request GET**, trả `200` cho client và đo toàn lượt xử lý của nó là **185 ms**; nó ghi upstream `catalog-service` trả `200` trong một khoảng **149 ms** theo cách đo của gateway. Chênh lệch 36 ms **không đồng nghĩa chính xác với độ trễ mạng**: còn có thể là đọc request từ client, chờ tài nguyên, xử lý middleware, ghi response hoặc sai khác ranh giới đo.

### Các trường nên hiểu khi đọc log

| Nhóm | Trường thường gặp | Cần kiểm tra |
|---|---|---|
| Định danh | `request_id`, `trace_id`, `span_id` | ID do hop nào tạo; có được truyền sang upstream không? |
| Thời gian | `timestamp`, `duration`, `request_time` | UTC hay múi giờ khác; timestamp đầu hay cuối request; giây hay mili giây? |
| Request | `method`, `scheme`, `host`, `path`, `query` | URL gốc, URL sau rewrite, query đã được ẩn bớt chưa? |
| Giao thức | `protocol`, `connection`, `tls_version` | Client dùng HTTP/1.1, HTTP/2 hay HTTP/3; upstream có thể dùng giao thức khác |
| Kết quả | `status`, `response_bytes`, `content_type` | Status gateway gửi client hay upstream trả? Byte đo body hay cả headers? Có nén không? |
| Upstream | `upstream_addr`, `upstream_status`, `upstream_time` | Có route tới upstream không; có retry/nhiều upstream không? |
| Cache/chính sách | `cache_status`, `rate_limit`, `waf_action` | HIT, MISS, BYPASS, bị chặn trước upstream hay không? |
| Liên hệ | `referer`, `user_agent`, client IP | Có thể do client cung cấp hoặc do proxy tin cậy thêm; không mặc định là sự thật |

Chú ý **`status`** trong access log tại gateway thường là status **nó đã gửi về client**; `upstream_status` thường là status lấy/nhận từ upstream. Chúng có thể khác nhau nếu gateway sinh trang lỗi, chặn WAF, dùng cache, chuyển đổi lỗi hoặc timeout. Với một số sản phẩm, trường “upstream status” còn có thể mang giá trị quy ước khi kết nối thất bại. Luôn tra tài liệu và cấu hình thực tế trước khi quy trách nhiệm cho ứng dụng.

### Phân biệt `-`, `null`, `0` và trường vắng mặt

Trong nhiều mẫu log, dấu `-` hoặc `null` có nghĩa **không có giá trị**, không phải “0 ms” hoặc “upstream trả status 0”. Tình huống gateway đã trả cache HIT hoặc chặn request trước khi proxy có thể khiến trường upstream vắng mặt. Nhưng bản ghi thiếu upstream cũng có thể do cấu hình logging, lỗi thu thập hoặc sampling.

Ví dụ `body_bytes_sent=0` không đủ để suy ra response lỗi: response cho `HEAD`, `204 No Content` hoặc `304 Not Modified` thường không có body. Số byte sau nén cũng có thể khác kích thước JSON ban đầu.

## 3. Phân biệt access log và error log bằng một sự cố

Giả sử client gửi:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-8b42
```

Gateway có thể ghi access log:

```json
{
  "timestamp": "2026-11-29T09:05:02Z",
  "request_id": "req-8b42",
  "method": "GET",
  "path": "/v1/orders",
  "status": 504,
  "duration_ms": 2050,
  "upstream": "orders-service",
  "upstream_attempts": 1,
  "upstream_status": null
}
```

Và error/event log:

```text
2026-11-29T09:05:02Z gateway ERROR request_id=req-8b42
upstream=orders-service phase=waiting_response_headers
reason=upstream_response_timeout timeout_ms=2000
```

Diễn giải thận trọng:

1. Gateway ghi nhận **kết quả gửi client là 504** sau khoảng 2050 ms.
2. Gateway đã thử liên lạc `orders-service` và **hết hạn chờ response header** theo error log.
3. `upstream_status=null` ở schema minh họa biểu thị gateway **không nhận được HTTP status hợp lệ từ upstream trong lượt đo này**.
4. Không đủ bằng chứng để nói ứng dụng “không nhận request” hoặc “đã xử lý thất bại”. Có thể ứng dụng đã bắt đầu xử lý rồi phản hồi quá muộn, bị kẹt trước khi trả header hoặc kết nối bị mất; cần đọc log/trace của service cùng thời điểm.

Lưu ý trong thực tế **timeout không phải lúc nào cũng được mã hóa thành `504`**. Nó có thể trở thành `502`, lỗi ở client, đóng kết nối hoặc mã riêng tùy thành phần. Nhiều công cụ ghi error log khi handshake TCP/TLS lỗi **trước khi có HTTP request hoàn chỉnh**, nên sự kiện đó có thể không có một access log HTTP tương ứng.

### Mã HTTP gợi ý bước tra cứu, không tự xác định thủ phạm

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| `301/302/307/308` | `Location` do edge, ứng dụng hay IdP sinh? Client đã đi theo redirect và đổi method chưa? |
| `304` | Đây là kết quả revalidation cache, không phải redirect; đối chiếu `ETag`, `If-None-Match`, `If-Modified-Since` |
| `401/403` | Phân biệt chính sách tại gateway/WAF với kiểm tra quyền trong ứng dụng |
| `404` | URL/route đã được rewrite đúng chưa? Gateway hay ứng dụng trả 404? |
| `429` | Rate limiter ở edge, gateway hay ứng dụng? Có `Retry-After` không? |
| `499` (ở một số hệ thống như NGINX) | Mã log **không chuẩn HTTP**, thường biểu thị client đóng kết nối trước khi server hoàn thành response |
| `502` | Kết nối/response upstream không hợp lệ, upstream lỗi, hoặc lỗi do một lớp trung gian tạo; cần error log |
| `503` | Quá tải, bảo trì, không có backend khả dụng hoặc chính service chủ động trả `503` |
| `504` | Gateway hoặc proxy timeout trong khi chờ upstream; xác nhận pha timeout bằng log |

Các trường hợp **TCP reset, timeout kết nối, TLS handshake fail hoặc lỗi HTTP/2 stream** có thể không đi kèm status code HTTP vì client chưa nhận được response hợp lệ. Không nên ép mọi sự cố truyền tải vào bảng status `4xx/5xx`.

## 4. Đọc thông tin gateway bổ sung vào log và response header

Một số gateway tạo các trường nội bộ rất hữu ích, nhưng không nhất thiết đưa chúng vào response của client. Cần phân biệt **thông tin phục vụ quan sát** với **thông tin thực sự đi trên HTTP wire**.

### Các trường có giá trị khi chẩn đoán

- **Route hoặc upstream cluster:** `route_name`, `upstream_cluster`, `upstream_addr` giúp biết gateway chọn backend nào. Đây là tên nội bộ, có thể khác hoàn toàn host trong URL mà client gọi.
- **Cache decision:** `HIT` thường gợi ý dữ liệu được phục vụ từ cache; `MISS` là lookup không có bản dùng được; `BYPASS` là không dùng cache theo quy tắc. Sản phẩm có thể có `STALE`, `EXPIRED`, `REVALIDATED`; phải kiểm tra định nghĩa cụ thể.
- **Các khoảng thời gian:** upstream connect, đợi upstream header, upstream response, downstream send. Nhiều khoảng này **lồng nhau**, không nên cộng bừa.
- **Retries:** số attempt, lý do retry, backend được chọn ở từng attempt. Một request client có thể gọi origin nhiều lần.
- **Policy:** WAF action, auth decision, quota/rate limit, circuit-breaker state. Những quyết định này có thể chặn request **trước khi ứng dụng nhận được**.

### Các header thường gặp trên response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Status: "edge"; hit
Age: 42
Via: 1.1 edge.example.test
Server-Timing: edge;dur=7, origin;dur=120
```

Đây là một **ví dụ độc lập** về cách header có thể xuất hiện, không phải thông số chung của mọi gateway. Đọc như sau:

- `Cache-Status` (chuẩn hóa theo RFC 9211) có thể mô tả thao tác cache; ví dụ `hit` cho biết cache chọn bản đã lưu ở hop báo cáo. Một response có thể chứa nhiều cache hop.
- `Age` mô tả tuổi ước tính của response được cache gửi ra, không phải tổng thời gian request đang chạy.
- `Via` chỉ một phần đường đi qua các trung gian; không nhất thiết hiển thị mọi hop.
- `Server-Timing` có thể giúp chia nhỏ thời gian do server/gateway công bố, nhưng `edge;dur=7` và `origin;dur=120` **không mặc định cộng thành 127 ms**, vì cách đo và quan hệ giữa các số đo có thể khác nhau.
- Header riêng như `X-Cache`, `X-Request-ID`, `X-Envoy-Upstream-Service-Time` là quy ước/tính năng của hệ thống cụ thể, có thể bị sửa hoặc bỏ. Không suy ra chúng luôn có mặt.

**Ví dụ cần tra lại log:** Gateway access log ghi `cache_status=HIT, status=200, upstream_status=-`. Ứng dụng không có access log cùng request. Giả thuyết hợp lý là cache đã phục vụ response mà không liên lạc origin trong lượt này. Muốn kết luận vững, kiểm tra cache metadata và logging coverage; đừng đánh dấu “origin bị mất log” chỉ từ việc không thấy log ứng dụng.

### Header phản ánh client thật cần cấu hình tin cậy

`Forwarded` và các header thường dùng như `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host` có thể được proxy thêm vào. Tuy nhiên, client cũng có thể tự gửi những header này. Chỉ dùng thông tin **đã qua chuỗi proxy tin cậy và quy tắc chuẩn hóa** để xác định IP gốc, protocol hay host bên ngoài. `Host` và `User-Agent` cũng có thể do client điều khiển.

Đôi khi client kết nối tới gateway bằng HTTP/2 hoặc HTTP/3 nhưng gateway kết nối với ứng dụng bằng HTTP/1.1. Vì thế `protocol=HTTP/2` trong edge log và `protocol=HTTP/1.1` ở origin **không tự chứng minh có lỗi giao thức**; đó có thể là thiết kế proxy bình thường.

## 5. Nối các bản ghi của cùng một request

Muốn biết chính xác gateway có chuyển request tới service không, ưu tiên định danh ổn định thay vì ghép bản ghi bằng cảm giác.

1. **Sinh hoặc chuẩn hóa ID ở ranh giới tin cậy.** Gateway có thể tạo `request_id` mới và chuyển nó tới upstream. Không mù quáng tin giá trị `X-Request-ID` do client tùy ý cung cấp: nó có thể trùng, bị giả mạo hoặc chứa nội dung không hợp lệ.
2. **Ghi ID xuyên suốt các log.** Gateway access log, gateway error log, ứng dụng và phụ thuộc cần cùng một khóa hoặc mapping ID. Một proxy có thể tạo ID nội bộ khác ID downstream; hãy ghi cả hai nếu cần.
3. **Nếu dùng distributed tracing**, truyền W3C `traceparent` để các span của gateway, service và database cùng một trace. **Trace ID** có thể chung trong một trace, còn **span ID** phải định danh từng span riêng.
4. **Theo dõi attempt khi retry.** Ghi `attempt_no` hoặc upstream request ID cho từng lần thử. Không gộp hai lần gọi backend thành một response duy nhất khi phân tích side effect.
5. **Đối chiếu thời gian có ranh giới rõ.** Chuẩn hóa timezone và đơn vị; duration nên đo bằng đồng hồ monotonic trong từng tiến trình. Timestamp từ hai máy khác nhau có thể lệch do clock skew.

Ví dụ cùng một request, với log giả định:

```text
edge    ts=09:10:00.000Z request_id=g-102 path=/v1/products status=200
        cache=MISS upstream=api-gw duration_ms=196
gateway ts=09:10:00.011Z request_id=g-102 route=catalog
        upstream=catalog-service status=200 upstream_status=200 duration_ms=176
app     ts=09:10:00.025Z request_id=g-102 route=/v1/products
        status=200 duration_ms=146 db_duration_ms=91
```

Các mốc thời gian đủ để lần theo nơi xử lý **nếu đồng hồ đã được đồng bộ đáng tin cậy**; duration độc lập có thể dùng ngay trong mỗi hệ thống. Thời gian ứng dụng **146 ms** có thể đã nằm trong thời gian upstream của gateway, nên **không** lấy `196 + 176 + 146 = 518 ms` làm tổng client latency. Nếu có span của nhiều dịch vụ chạy song song, phải đọc **đường găng (critical path)** thay vì cộng mọi span.

Đối với **redirect**, mỗi URL trong chuỗi thường là một HTTP request riêng và có request ID riêng. Đừng giả định trace context sẽ tự được bảo toàn qua redirect của trình duyệt. Hãy đối chiếu `Location`, final URL và chuỗi request trong DevTools/HAR rồi liên hệ từng ID nếu cần.

## 6. Ví dụ điều tra điển hình

### Tình huống A — Client nhận `200` nhưng origin không có log

Gateway ghi:

```json
{"request_id":"g-201","method":"GET","path":"/v1/catalog","status":200,
 "cache_status":"HIT","upstream_status":null,"duration_ms":8}
```

**Giả thuyết:** cache trả response trực tiếp. Cần kiểm tra `Age`, `Cache-Status` hoặc cache log. Không dùng status `200` để khẳng định service catalog đã chạy. Với `Vary: Accept-Language` hoặc `Vary: Accept-Encoding`, các biến thể representation có thể làm cache HIT/MISS khác nhau; vì vậy kiểm tra cả request headers liên quan khi so sánh.

### Tình huống B — `504` sau khoảng hai giây

```text
gateway access: req=g-202 route=orders status=504 duration_ms=2051
                upstream=orders-service upstream_attempts=1
gateway error:  req=g-202 reason=upstream_response_timeout
                phase=waiting_response_headers
app access:    req=g-202 not found in available logs
```

**Giả thuyết ưu tiên:** gateway hết hạn chờ upstream trước khi có response headers. Bước tiếp là xem app event/trace, health, queue, connection pool và độ phủ log. “Không tìm thấy app access log” **chưa chứng minh app không nhận request**, vì access log có thể chỉ ghi ở cuối request, bị sampling, bị mất hoặc request không hoàn tất. Nếu upstream có thao tác ghi dữ liệu, **không tự động phát lại POST** trước khi xác định kết quả và cơ chế idempotency.

### Tình huống C — Gateway lâu, handler nhanh

```text
gateway: request_id=g-203 status=200 duration_ms=1680
         upstream_status=200 upstream_duration_ms=135
app:     request_id=g-203 status=200 handler_duration_ms=122
client:  upload_bytes=12000000 download_bytes=3000
```

**Giả thuyết:** thời gian chênh có thể nằm ở upload từ client, buffering ở proxy, hàng đợi, xử lý trước khi gọi upstream, mạng hoặc downstream write. Kiểm tra waterfall `Request sent`, upload throughput, proxy request buffering và các mốc tại gateway. Không tuyên bố `1680 - 135 = 1545 ms` hoàn toàn là network latency.

### Tình huống D — Client mong JSON nhưng nhận HTML đăng nhập

```text
edge: request=e-304 path=/api/me status=302
      location=https://id.example.test/login
idp:  request=i-305 path=/login status=200
      content_type=text/html
```

Với client đã đi theo redirect, HTTP status cuối là `200`, nhưng body là HTML chứ không phải JSON. Cần xem chuỗi `Location`, `Accept`, `Content-Type`, cookie và chính sách CORS/redirect của loại client. Hai request không nhất thiết cùng ID. Gateway không phải tự biến JSON thành HTML; có thể flow xác thực đã đưa client sang endpoint khác.

## 7. Ví dụ cấu hình ghi access log bằng NGINX

Trong một hệ thống dùng NGINX làm reverse proxy, có thể cấu hình log JSON với các trường đủ để chẩn đoán (mẫu học tập; cần điều chỉnh cho môi trường thực):

```nginx
http {
    log_format api_observe escape=json
      '{"time":"$time_iso8601",'
      '"request_id":"$request_id",'
      '"client_addr":"$remote_addr",'
      '"method":"$request_method",'
      '"host":"$host",'
      '"path":"$uri",'
      '"protocol":"$server_protocol",'
      '"status":$status,'
      '"request_time_sec":"$request_time",'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status",'
      '"upstream_response_time_sec":"$upstream_response_time",'
      '"cache":"$upstream_cache_status",'
      '"body_bytes_sent":$body_bytes_sent}';

    access_log /var/log/nginx/access_observe.json api_observe;
    error_log  /var/log/nginx/error.log warn;
}
```

Trong mẫu này:

- `$request_time` của NGINX đo **giây** từ lúc đọc được những byte đầu tiên của request đến khi ghi log khi request hoàn tất; bao gồm hơn thời gian handler của backend. Đuôi `_sec` trong tên trường giúp tránh nhầm với mili giây.
- `$upstream_response_time` đo thời gian nhận response từ upstream theo NGINX. Các biến upstream có thể chứa **nhiều giá trị** nếu NGINX thử nhiều server; chuỗi có thể phân tách bằng dấu phẩy hoặc dấu hai chấm tùy nhóm upstream. Không ép nó thành một số đơn nếu chưa parse đúng.
- `$upstream_status` và `$upstream_addr` có thể bằng `-` khi không có giá trị phù hợp; đây không phải số `0`.
- `$uri` là URI path sau chuẩn hóa hoặc rewrite nội bộ; nó có thể **khác đường dẫn request gốc**. Dùng có chủ đích; `$request_uri` chứa query string gốc có thể lộ token và dữ liệu riêng tư.
- `$remote_addr` chỉ IP của peer kết nối trực tiếp với NGINX, có thể là proxy khác. Muốn lấy IP client thực phải cấu hình trust proxy/real-IP thích hợp.
- `escape=json` giúp escape các biến thành chuỗi JSON hợp lệ, nhưng **không tự biến dữ liệu nhạy cảm thành an toàn để log**.

Để nối log với ứng dụng, reverse proxy cần truyền request ID đã chuẩn hóa (ví dụ `proxy_set_header X-Request-ID $request_id;` tại location thực sự proxy đi) và ứng dụng phải ghi lại ID đó. Khi triển khai, kiểm tra thứ tự tạo ID, header được phép nhận từ client và chính sách ghi đè. Không xuất cấu hình này như một cơ chế bảo mật thay thế xác thực.

Nếu muốn xem nhanh một bản ghi access log tại terminal, trước hết đảm bảo có quyền truy cập và biết nó được ghi ở gateway hay origin. Với log JSON, có thể lọc request ID thay vì chỉ `grep 504`; với log văn bản, cần biết format thực tế trước khi tách cột. Không chia sẻ log chứa `Authorization`, `Cookie`, dữ liệu cá nhân hoặc query nhạy cảm.

## 8. Quy trình chẩn đoán theo từng lớp

| Bước | Thao tác | Bằng chứng mong đợi |
|---:|---|---|
| 1 | Ghi nhận URL, method, thời gian, status, protocol, response header/body và hiện tượng người dùng | Có request cụ thể cần điều tra, tránh nhầm với request khác |
| 2 | Kiểm tra client Network waterfall và redirect/retry chain | Biết request nào thực được gửi, final URL, TTFB, download, lỗi kết nối |
| 3 | Tra access log tại lớp đầu tiên nhận request (CDN/edge/gateway) | Tìm `request_id`, route, status gửi client, cache/policy, duration |
| 4 | Nối gateway access log với error log của **cùng ID** | Xác định lỗi/timeout thuộc pha connect, send, waiting headers hay downstream |
| 5 | Đọc upstream fields, cache status và số attempt | Biết gateway có gọi origin không, có retry hoặc trả cache/chặn policy không |
| 6 | Tra access/application log và distributed trace ở origin bằng ID/trace | Xác định origin đã bắt đầu/hoàn tất gì, thời gian handler, DB, dependency |
| 7 | Kết luận với mức chứng cứ, tái hiện và đo lại sau thay đổi | Chỉ ra hop, status và nguyên nhân đã xác minh, hoặc giữ giả thuyết cần đo thêm |

**Không có access log ở lớp đầu tiên** chưa đủ để kết luận “request không đến hệ thống”: có thể sai instance, sai time window/timezone, bị sampling, logging tắt, log bị delay hoặc lỗi xảy ra trước khi HTTP request được ghi nhận. Kiểm tra TLS, connection, WAF và hệ thống thu thập log tương ứng. Đối với lỗi có tính chu kỳ hoặc chỉ ảnh hưởng một tỷ lệ request, phân tích theo route, instance, vùng, protocol, cache status và percentile (p50/p95/p99), thay vì nhìn mỗi giá trị trung bình.

### Một bảng quyết định nhanh

| Quan sát kết hợp | Bước tiếp theo hợp lý |
|---|---|
| Client thấy `504`, gateway error có `upstream_response_timeout` | Kiểm tra app trace, queue, DB, dependency và deadline timeout |
| Gateway `403`, WAF action `block`, không có upstream attempt | Kiểm tra WAF/rule/policy ở edge |
| Gateway `200`, cache `HIT`, không có upstream attempt | Kiểm tra cache key, TTL, `Vary` và tính mới của dữ liệu |
| Gateway `502`, upstream log ghi connection reset | Tra nguyên nhân đóng kết nối, health/backend restart, keepalive hoặc cấu hình proxy |
| Client thấy `200 HTML`, request gốc có `302` đến login | Điều tra auth/redirect flow và content type cuối |
| Gateway `200`, upstream nhanh, client download lâu | Kiểm tra kích thước/nén/streaming response, mạng client và downstream write |

## 9. Những bẫy cần tránh khi kết luận từ log

1. **Nhầm thời gian:** một trường tính giây, trường khác mili giây; `request_time` bao gồm nhiều công việc, `upstream_response_time` có thể nằm trong nó. Không cộng các duration có phần chồng lấn.
2. **Nhầm HTTP status của các hop:** `status=504` ở gateway không tự chứng minh origin trả `504`. `status=200` có thể là cache, trang login hoặc HTML lỗi theo nghiệp vụ.
3. **Đọc thiếu retries/redirects:** nhiều upstream attempts hay nhiều client requests có thể tạo các log liên quan cùng một thao tác. Đặc biệt với `POST` ghi dữ liệu, retry có nguy cơ lặp side effect.
4. **Tin vào header client tự cung cấp:** `X-Forwarded-For`, `X-Request-ID`, `Host`, `User-Agent` và query có thể bị giả mạo. Dùng ranh giới proxy tin cậy, validation và ID nội bộ.
5. **Mặc định absence = failure:** thiếu log có thể do sampling, queue, clock skew, sai service/instance, cache, hoặc request chưa hoàn tất. Cần xem độ phủ telemetry trước khi khẳng định.
6. **Để lộ thông tin trong log:** không ghi nguyên vẹn `Authorization`, `Cookie`, `Set-Cookie`, access token, password, body cá nhân. Giảm hoặc loại bỏ query nhạy cảm; giới hạn quyền và thời gian lưu log. Với metric, ưu tiên route mẫu như `/orders/{id}` thay vì path chứa ID riêng.
7. **Đánh đồng lỗi truyền tải với HTTP error:** kết nối bị reset hoặc TLS handshake lỗi có thể không có status HTTP cuối; cần thêm error/connection log và số liệu ở client.

## 10. Tự kiểm tra

**Câu 1.** Gateway ghi `status=504`, `upstream_status=-`, error log ghi `upstream_response_timeout`. Có thể khẳng định “ứng dụng trả response HTTP 504” không?

**Đáp án:** Không. Gateway có thể tự phát `504` khi chờ upstream; cần log/trace ở origin và hiểu chính xác ngữ nghĩa `upstream_status` của gateway.

**Câu 2.** Access log gateway có `status=200`, `cache=HIT`, `upstream=-`; origin không có log. Giả thuyết đầu tiên là gì?

**Đáp án:** Gateway/cache có thể phục vụ bản lưu trực tiếp. Kiểm tra `Cache-Status`, `Age`, quy tắc cache và độ phủ logging trước khi kết luận.

**Câu 3.** Gateway đo `request_time=1.5 s`, `upstream_response_time=0.2 s`. Phần còn lại có chắc là `1.3 s` thời gian mạng không?

**Đáp án:** Không. Khoảng khác biệt có thể gồm thời gian client upload, gateway queue/buffering, xử lý trước upstream, ghi response xuống client, mạng và các phạm vi đo không hoàn toàn khớp.

**Câu 4.** Một ứng dụng có log chứa `X-Forwarded-For: 10.1.1.1`; có thể kết luận IP đó là client thật không?

**Đáp án:** Chưa. Header có thể do client giả mạo. Chỉ tin sau khi xác minh chuỗi proxy tin cậy, quy tắc thêm/ghi đè header và cấu hình real-IP.

**Câu 5.** Gateway ghi `upstream_status="502, 200"` và `status=200`. Cần đọc thế nào?

**Đáp án:** Một cách diễn giải khả dĩ là gateway đã thử upstream đầu thất bại rồi retry thành công và cuối cùng trả `200` cho client; phải xác nhận bằng cấu hình/gateway log của từng attempt. Không lấy một giá trị đầu làm final status và không bỏ qua retry khi điều tra hiệu ứng phụ.

**Ghi nhớ:** Khi đọc log HTTP, luôn trả lời **log thuộc hop nào, đang mô tả request nào, status nào là status gửi client, upstream có được gọi không, lỗi xảy ra ở pha nào và bằng chứng nào nối các hop với nhau**. Access log cho bức tranh kết quả, error log giải thích triệu chứng, còn gateway metadata giúp xác định đường đi và vị trí cần điều tra tiếp.
