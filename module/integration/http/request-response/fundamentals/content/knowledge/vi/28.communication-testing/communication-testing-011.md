# Kiểm thử qua trung gian thay vì chỉ gọi trực tiếp máy chủ

Một HTTP request hiếm khi đi thẳng từ ứng dụng người dùng đến chương trình xử lý cuối cùng. Trên đường đi có thể có **forward proxy, CDN, WAF, load balancer, reverse proxy, API gateway** hoặc proxy trong mạng dịch vụ. Vì vậy, kiểm thử thành công khi gọi trực tiếp máy chủ gốc (*origin*) **chưa chứng minh** rằng client ngoài thực tế sẽ nhận đúng kết quả.

Ví dụ: gọi `http://origin.internal:8080/v1/products/7` được `200 OK`, nhưng gọi `https://api.example.test/api/products/7` lại nhận `504 Gateway Timeout`. Hai phép thử sử dụng đường đi, tên miền, TLS, cách định tuyến, giới hạn thời gian và chính sách cache khác nhau. Muốn kiểm chứng giao tiếp HTTP request-response, cần quan sát cả **đầu vào bên ngoài**, **các chặng trung gian** và **đầu ra thật sự đến client**.

Bài học này thuộc chủ đề **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**: hiểu hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; từ đó kiểm thử đúng ngữ nghĩa của cache, redirect, content negotiation và lỗi truyền tải.

## 1. Vì sao các tầng trung gian làm thay đổi kết quả?

Sơ đồ minh họa một hành trình phổ biến:

```mermaid
flowchart LR
    C["Client / trình duyệt"] --> E["CDN / WAF"]
    E --> G["Reverse proxy / API gateway"]
    G --> L["Load balancer / proxy nội bộ"]
    L --> O["Origin / ứng dụng"]
    O --> L
    L --> G
    G --> E
    E --> C
```

Mỗi điểm trung gian có thể:

- **Chọn đích đến:** dựa vào `Host`, đường dẫn, method, cookie, header hoặc phiên bản API.
- **Sửa request:** thêm/xóa header, đổi tiền tố URL, giải nén hoặc đệm body theo cấu hình.
- **Tự trả response:** phục vụ từ cache, chặn request, chuyển hướng, giới hạn tốc độ hoặc phát sinh trang lỗi; request không nhất thiết đến origin.
- **Sửa response:** đổi header, nén, cache, viết lại `Location`, thêm cookie, hoặc thay đổi cách truyền body.
- **Tạo thêm điểm lỗi:** DNS, TLS, hết thời gian chờ upstream, giới hạn kích thước, mất kết nối, pool kết nối cạn.

### Phân biệt một số vai trò

| Thành phần | Thường nằm ở đâu? | Điều cần kiểm thử |
|---|---|---|
| **Forward proxy** | Phía client, do tổ chức hoặc người dùng cấu hình | Client thực sự đi qua proxy, quyền truy cập, `CONNECT` khi dùng HTTPS, timeout và lỗi proxy |
| **Reverse proxy** | Trước origin, nhận request bằng tên miền công khai | Host, định tuyến path, TLS termination, header chuyển tiếp, giới hạn body |
| **API gateway** | Cửa vào tập hợp API | Authentication, phân quyền, quota, biến đổi request, mapping status và timeout |
| **CDN / HTTP cache** | Gần client, thường trước gateway | Cache hit/miss, TTL, `Vary`, tái xác thực và không lộ dữ liệu cá nhân |
| **WAF** | Tại edge hoặc gateway | Quy tắc chặn, phản hồi lỗi, request hợp lệ bị chặn nhầm |
| **Load balancer / service proxy** | Trước hoặc giữa các dịch vụ | Chọn backend, health check, retry, keep-alive và hành vi khi một node hỏng |

Các vai trò có thể cùng tồn tại trong một sản phẩm; tên gọi thiết bị không cho biết chính xác nó đã làm gì với HTTP. Kiểm thử phải dựa trên **cấu hình và đường đi đang chạy**.

### Hai mức ngữ nghĩa cần tách bạch

**Đầu-cuối (end-to-end)** là điều client được hứa hẹn: URL công khai nhận method và dữ liệu nào, trả status, header và nội dung gì, mất bao lâu, có thể redirect hay cache không.

**Từng chặng (hop-by-hop)** là giao tiếp giữa hai nút kề nhau: kết nối TCP/QUIC, phiên TLS, phiên bản HTTP, timeout, cách chia khung body và các header chỉ áp dụng cho một kết nối. Client có thể dùng HTTP/3 đến CDN trong khi CDN dùng HTTP/2 đến gateway và gateway dùng HTTP/1.1 đến origin. Không được suy phiên bản HTTP tại origin từ phiên bản client nhìn thấy.

Các header như `Connection` và các header được liệt kê trong nó chỉ có nghĩa ở một chặng, phải được xử lý ở ranh giới proxy. HTTP/2 và HTTP/3 không cho phép phần lớn header đặc thù kết nối của HTTP/1.1. Ngược lại, `Content-Type`, `Cache-Control`, `ETag` và phần lớn biểu diễn tài nguyên mang ý nghĩa ở tầng ứng dụng, nhưng vẫn có thể bị trung gian thay đổi hợp lệ theo chính sách.

## 2. Xác định “điểm đo” trước khi thử

Giả sử hệ thống mẫu có quy ước:

- **URL công khai:** `https://api.example.test/api/products/7?lang=vi`.
- **Gateway:** chuyển `/api/products/7` thành `/v1/products/7`.
- **Origin chỉ truy cập trong môi trường kiểm thử:** `http://origin.internal:8080/v1/products/7?lang=vi`.
- **Hợp đồng API:** trả sản phẩm số 7 bằng JSON, status `200`, nội dung tiếng Việt khi `lang=vi`.

Ba điểm quan sát có mục tiêu khác nhau:

| Điểm kiểm thử | Câu hỏi cần trả lời | Giới hạn |
|---|---|---|
| **Gọi thẳng origin** | Handler có xử lý request và trả đúng dữ liệu không? | Bỏ qua CDN, TLS công khai, gateway và các luật ở edge |
| **Gọi qua một proxy/gateway xác định** | Proxy có định tuyến, chuyển header/body, xử lý lỗi đúng không? | Chưa thể hiện toàn bộ tuyến thực của client |
| **Gọi URL công khai từ client thật** | Người dùng nhận kết quả gì qua đầy đủ chuỗi? | Cần log/trace từng chặng để khoanh vùng nguyên nhân |

Nên giữ **cả kiểm thử origin và kiểm thử qua trung gian**: kiểm thử origin giúp định vị lỗi ứng dụng; kiểm thử qua trung gian chứng minh hợp đồng đối với client. Một bộ kiểm thử chỉ chạy trên `localhost` có thể bỏ sót lỗi tên miền, cookie, CORS, TLS, cache và routing.

Trước khi chạy, xác nhận môi trường staging có cấu hình gần với thực tế; có quyền truy cập origin nếu cần; biết route, chứng chỉ, chính sách cache và timeout; có log tại edge/gateway/origin; dùng dữ liệu và token kiểm thử. Dùng cùng request logic để so sánh, nhưng ghi nhận những khác biệt được cấu hình chủ ý như tiền tố path.

## 3. Những gì phải quan sát trên mỗi request-response

Ghi lại các thông tin sau tại **cửa vào công khai** và, nếu có thể, tại từng hop:

| Nhóm | Dữ liệu cần ghi/đối chiếu | Lỗi điển hình |
|---|---|---|
| URL và routing | Scheme, host, port, path, query string, upstream được chọn | Sai backend, rơi mất query, thêm hoặc bỏ sai prefix |
| Method | `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` | Proxy chỉ cho phép `GET`, rewrite hoặc chặn method ngoài dự kiến |
| Status code | Status cuối cùng và nơi phát sinh status | Origin trả `200` nhưng gateway trả `502`/`504`; edge tự trả `403` |
| Request header | `Host` / `:authority`, `Accept`, `Content-Type`, `Authorization`, correlation ID | Mất auth, sai virtual host, mất thông tin thương lượng nội dung |
| Request body | Dữ liệu, kiểu nội dung, kích thước và khả năng streaming | Truncation, `413`, chờ body đến timeout |
| Response header | `Content-Type`, `Location`, `Set-Cookie`, `Cache-Control`, `Vary`, `ETag` | Redirect sai host, cookie không được trình duyệt gửi lại, cache nhầm biến thể |
| Response body | Nội dung và mã hóa truyền tải | JSON bị thay bằng HTML của gateway, body bị cắt, nén sai |
| Kết nối | DNS, TLS, ALPN, phiên bản HTTP, keep-alive, timeout | Lỗi chứng chỉ, giao thức không tương thích, kết nối bị cắt |
| Thời gian | Tổng thời gian, connect/TLS, time to first byte, upstream duration | Chậm tại edge khác với chậm tại origin |

Một response lỗi có thể **không do origin tạo ra**. Ví dụ, `502 Bad Gateway` thường cho thấy gateway nhận phản hồi upstream không hợp lệ hoặc không kết nối được theo cách nó kỳ vọng; `504 Gateway Timeout` cho thấy gateway không nhận phản hồi upstream kịp thời. `503 Service Unavailable` có thể do origin hoặc một thành phần trung gian tạo ra. Chỉ nhìn status không đủ để kết luận thành phần nào hỏng.

## 4. Thực hành với `curl`: cùng API, khác đường đi

Các tên miền `example.test` và `origin.internal` dưới đây là **giả định**, cần thay bằng địa chỉ staging có quyền kiểm thử. Lệnh dùng cú pháp shell phổ biến; điều chỉnh dấu nháy và đường dẫn file nếu chạy trong PowerShell. Không đưa token, cookie thật hoặc dữ liệu nhạy cảm vào trace công khai.

### 4.1. Thiết lập đường cơ sở từ origin

```bash
curl --verbose --include \
  -H 'Accept: application/json' \
  'http://origin.internal:8080/v1/products/7?lang=vi'
```

Kiểm tra response status, `Content-Type`, nội dung JSON và thời gian. Đây là **đường cơ sở ứng dụng**, không phải bằng chứng tuyến công khai đúng.

### 4.2. Gửi cùng yêu cầu qua tên miền công khai

```bash
curl --verbose --include \
  -H 'Accept: application/json' \
  'https://api.example.test/api/products/7?lang=vi'
```

Đối chiếu status, dữ liệu có nghĩa, `Content-Type` và các header hợp đồng. Không nhất thiết đòi byte-for-byte giống nhau: edge có thể nén body, thêm `Age`, đổi cách framing hoặc đưa ra representation khác theo `Accept-Encoding`. Đối chiếu **ngữ nghĩa mà client quan sát**, không lấy header kết nối của origin làm chuẩn tuyệt đối.

Nếu muốn kiểm thử một reverse proxy nằm ở IP staging cụ thể nhưng vẫn giữ tên miền công khai, SNI và kiểm tra chứng chỉ, dùng `--resolve`:

```bash
curl --verbose --include \
  --resolve api.example.test:443:192.0.2.10 \
  'https://api.example.test/api/products/7?lang=vi'
```

`192.0.2.10` là IP tài liệu mẫu; thay bằng IP của edge staging. Chỉ đổi `Host` bằng `-H 'Host: ...'` khi gọi HTTPS **không đủ** để mô phỏng đúng SNI và xác thực certificate. Không tắt xác thực TLS chỉ để làm cho bài test “xanh”.

### 4.3. Kiểm thử forward proxy đúng cách

```bash
curl --verbose --include \
  --proxy 'http://127.0.0.1:3128' \
  --noproxy '' \
  'https://api.example.test/api/products/7?lang=vi'
```

Với HTTPS qua HTTP forward proxy thông thường, client yêu cầu `CONNECT api.example.test:443` rồi thiết lập TLS qua tunnel. Dòng `200 Connection established` (nếu xuất hiện) là **phản hồi của proxy cho CONNECT**, không phải status của API. Khi proxy chỉ tạo tunnel, nó không đọc được nội dung HTTPS bên trong; nếu doanh nghiệp dùng TLS inspection, hành vi sẽ khác và phải có chuỗi tin cậy chứng chỉ phù hợp.

### 4.4. Quan sát redirect từng bước

```bash
curl --include --verbose \
  'http://api.example.test/api/products/7?lang=vi'

curl --include --location --max-redirs 5 \
  'http://api.example.test/api/products/7?lang=vi'
```

Lệnh đầu xem response redirect đầu tiên và `Location`; lệnh thứ hai theo tối đa năm bước để xem đích cuối. Kiểm tra redirect giữ đúng scheme, hostname, path và query cần thiết; có bị vòng lặp hay vô tình lộ địa chỉ `origin.internal` không.

Với method có body, cần phân biệt ngữ nghĩa: `303` hướng client thực hiện request truy xuất (thường `GET`); `307` và `308` yêu cầu giữ method/body khi redirect. Các client có thể chuyển `POST` thành `GET` sau `301`/`302` vì hành vi lịch sử. Vì vậy, cần kiểm tra client cụ thể thay vì giả định mọi redirect đều giữ method.

### 4.5. Kiểm thử thương lượng nội dung và cache

```bash
curl --include \
  -H 'Accept-Language: vi' \
  -H 'Accept: application/json' \
  'https://api.example.test/api/products/7'

curl --include \
  -H 'Accept-Language: en' \
  -H 'Accept: application/json' \
  'https://api.example.test/api/products/7'

curl --include --compressed \
  'https://api.example.test/api/products/7'
```

Nếu response thật sự phụ thuộc `Accept-Language`, shared cache cần phân biệt các biến thể, ví dụ bằng `Vary: Accept-Language`. Nếu response phụ thuộc `Accept` hoặc `Accept-Encoding`, cần xét cả các trường đó. Tùy hệ thống, dùng query `lang=` cũng có thể quyết định ngôn ngữ; khi ấy test chính xác khóa biến thể mà API dùng.

`--compressed` gửi khả năng nhận nội dung nén và để `curl` giải nén khi hiển thị; đừng lấy kích thước body đã giải nén để kết luận `Content-Length` trên đường truyền sai. `Age` hoặc `X-Cache` có thể hỗ trợ nhận biết cache nhưng là tín hiệu phụ thuộc sản phẩm; không phải cache nào cũng phát ra chúng.

### 4.6. Kiểm thử request mang body và header

```bash
curl --include --verbose \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"productId":7,"quantity":1}' \
  'https://api.example.test/api/cart/items'
```

Do `--data`, `curl` gửi `POST`. Xác minh gateway cho phép method, giữ JSON body và header cần thiết, không ghi trùng giao dịch, trả đúng status và lỗi validation. Với body lớn hơn giới hạn cấu hình, cần xác định **tầng nào** trả `413 Content Too Large`, response có hợp đồng lỗi phù hợp không và origin có nhận request hay chưa.

### 4.7. Đo thời gian và ghi dấu chẩn đoán

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/api/products/7'
```

Các chỉ số của `curl` là thời gian quan sát từ client. `time_starttransfer` chứa cả thời gian mạng và xử lý phía server/edge nên **không bằng** thời gian thực thi handler. Đối chiếu với số đo tại proxy và origin để tìm chặng gây chậm. Trên Windows, thay `/dev/null` bằng đích bỏ dữ liệu phù hợp shell nếu cần.

Có thể thêm `X-Request-ID` riêng cho môi trường test nếu hệ thống hỗ trợ, hoặc dùng `traceparent` theo quy ước distributed tracing. Ghi ID này ở các access log để nối một request qua nhiều hop. Không mặc nhiên cho rằng CDN luôn chuyển tiếp mọi header tùy ý; cấu hình phải được kiểm tra.

## 5. Ma trận kiểm thử bắt buộc qua tuyến thật

Mỗi hàng dưới đây nên có ít nhất một phép thử vào **URL công khai**; thêm phép thử trực tiếp origin khi cần cô lập lỗi.

| ID | Tình huống | Kết quả mong đợi / điều phải chứng minh |
|---|---|---|
| **CT-01** | `GET`, `HEAD`, query và route có prefix | Đúng backend; giữ phần query theo hợp đồng; `HEAD` trả metadata phù hợp mà không có response body |
| **CT-02** | `POST`/`PUT`/`PATCH` gửi JSON, upload lớn | Method và body không bị đổi ngoài thiết kế; giới hạn kích thước và lỗi nhất quán |
| **CT-03** | `404`, `405`, `400` từ ứng dụng | Client nhận status có nghĩa; proxy không tùy tiện biến lỗi ứng dụng thành `200` hoặc HTML không đúng contract |
| **CT-04** | `Authorization`, cookie, thông tin client IP | Header cần thiết đến đúng nơi; quyền truy cập được kiểm tra; dữ liệu nhạy cảm không bị cache dùng chung |
| **CT-05** | `Accept`, `Accept-Language`, `Accept-Encoding` | Đúng representation hoặc `406` khi thiết kế yêu cầu; `Content-Type`, `Content-Encoding` và `Vary` nhất quán |
| **CT-06** | Cache miss, hit, hết hạn, `If-None-Match` | Response đúng với TTL; `ETag` và `304 Not Modified` được xử lý đúng; không dùng biến thể cache sai |
| **CT-07** | HTTP → HTTPS, redirect đường dẫn | `Location` trỏ tên miền/scheme công khai, không lặp; method sau redirect theo mã status |
| **CT-08** | TLS/certificate, HTTP/1.1 và HTTP/2 hoặc HTTP/3 nếu hỗ trợ | SNI/certificate hợp lệ; client kết nối được; khác biệt giao thức giữa các hop không phá hỏng nội dung |
| **CT-09** | Origin chậm, chết hoặc đóng kết nối giữa chừng | Gateway trả lỗi/timeout có dự kiến; phân biệt `502`/`503`/`504` theo nguồn tạo lỗi; không treo vô hạn |
| **CT-10** | Retry, rate limit và request có tác dụng phụ | `429`/`503` và `Retry-After` khi được dùng có ý nghĩa; không thực thi trùng tác vụ không an toàn |
| **CT-11** | Streaming, SSE, download hoặc WebSocket nếu hệ thống dùng | Proxy không buffer vô hạn; client nhận dữ liệu dần và nhận biết kết thúc/ngắt kết nối |
| **CT-12** | Browser gửi request cross-origin | `OPTIONS` preflight và header CORS đúng với origin, method, headers thực tế; kiểm thử bằng browser chứ không chỉ `curl` |

Không phải mọi hệ thống đều cần toàn bộ CT-11 hoặc HTTP/3. Tập case cụ thể phải phản ánh giao thức và tính năng sản phẩm đang công bố; các case còn lại là khung kiểm tra rủi ro.

## 6. Các bẫy HTTP cần nhận ra khi kiểm thử proxy

### 6.1. Cache làm thay đổi nơi trả response

`GET /api/products/7` có thể được CDN trả từ cache mà **không gửi request mới đến origin**. Do đó, số request ở origin ít hơn số request của client chưa chắc là lỗi. Cần xác định đúng cache key (scheme, hostname, path, query và thành phần `Vary`), TTL, `Cache-Control`, `ETag` và hành vi tái xác thực.

Khi có `If-None-Match`, CDN có thể tự trả `304 Not Modified` hoặc hỏi lại origin. Nếu response cá nhân hóa theo cookie/tài khoản, phải kiểm tra chính sách cache chia sẻ đặc biệt cẩn thận; ví dụ dữ liệu giỏ hàng thường cần `Cache-Control: private` hoặc `no-store` theo yêu cầu bảo mật. Dùng `Cache-Control: no-transform` nếu hợp đồng yêu cầu intermediary không biến đổi representation.

**Tình huống lỗi:** Client A gọi với `Accept-Language: vi`, edge lưu response tiếng Việt nhưng cache key bỏ qua ngôn ngữ; client B yêu cầu tiếng Anh lại nhận tiếng Việt. Origin có thể luôn trả đúng khi gọi riêng. Bài test phải gửi hai biến thể qua **cùng edge** và so sánh nội dung cùng `Vary`, không chỉ kiểm tra từng request độc lập tại origin.

### 6.2. Scheme, host, client IP và ranh giới tin cậy

Proxy có thể chấm dứt TLS ở edge rồi gửi HTTP nội bộ đến origin. Nếu ứng dụng suy link tuyệt đối từ scheme của kết nối nội bộ, nó có thể tạo:

```http
HTTP/1.1 302 Found
Location: http://origin.internal:8080/login
```

Trong khi client mong đợi URL HTTPS công khai. Hệ thống thường dùng `Forwarded` (chuẩn) hoặc `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-For` (phổ biến nhưng không phải một chuẩn thống nhất) để truyền thông tin tuyến ngoài.

**Chỉ tin các giá trị do proxy thuộc vùng tin cậy xác lập**. Client Internet có thể tự gửi header tên `X-Forwarded-For` hoặc `Forwarded`. Gateway phải áp chính sách ghi đè/thêm theo chuỗi proxy tin cậy trước khi ứng dụng dùng chúng cho audit, URL, auth hoặc rate limit. Tương tự, kiểm tra `Host`/`:authority` công khai khớp route và không bị chuyển thành host nội bộ trong redirect/cookie.

### 6.3. HTTP version và cách truyền body không giữ nguyên từng byte

Ở HTTP/1.1, body có thể dùng `Content-Length` hoặc `Transfer-Encoding: chunked`. Ở HTTP/2/3, framing khác; proxy có thể đổi lại cách chia khối và quản lý kết nối. Việc mất header `Transfer-Encoding` ở phía client HTTP/2 **không tự nó là lỗi**. Hãy xác nhận **toàn bộ nội dung và ngữ nghĩa** được chuyển đúng, response không bị cắt hoặc chờ vô hạn.

Nếu dùng `Expect: 100-continue`, client có thể chờ phản hồi tạm thời trước khi gửi body lớn; proxy có thể xử lý interim response tại hop của nó. Kiểm thử upload lớn và trường hợp server từ chối sớm để phát hiện treo kết nối, nhân đôi body hoặc sai timeout.

### 6.4. Retry không được tạo thao tác lặp ngoài ý muốn

Proxy có thể thử lại khi upstream lỗi, nhưng với request có tác dụng phụ như tạo đơn hàng, lặp `POST` có thể tạo hai đơn nếu upstream đã xử lý xong nhưng response bị mất. Chỉ bật retry phù hợp với ngữ nghĩa method và bảo đảm idempotency của thao tác; nếu API hỗ trợ, dùng `Idempotency-Key` và kiểm tra cùng key không tạo kết quả trùng. `GET` theo ngữ nghĩa phải an toàn; `PUT` và `DELETE` có tính idempotent theo định nghĩa HTTP, nhưng vẫn cần kiểm thử hệ thống triển khai thực tế.

Giới hạn retry, thời gian tổng và tác động tải lên upstream. Với `429 Too Many Requests` hoặc `503 Service Unavailable`, nếu server dùng `Retry-After`, test client diễn giải đúng thời điểm hoặc số giây chờ.

### 6.5. Streaming và lỗi ngắt kết nối

SSE hoặc download dài có thể hoạt động khi gọi thẳng origin nhưng bị proxy **buffer** đến hết response, hết idle timeout hoặc đóng stream giữa chừng. Cần kiểm tra **thời điểm chunk đầu tiên đến client**, nhịp dữ liệu tiếp theo và trạng thái sau khi client hủy kết nối. Với WebSocket trên HTTP/1.1, kiểm tra handshake nâng cấp giao thức (thường `101 Switching Protocols`) và thời gian sống kết nối; HTTP/2/3 có cơ chế khác nên không áp cứng kỳ vọng `101` cho mọi phiên bản.

Log của một số reverse proxy (ví dụ Nginx) có mã nội bộ `499` khi client đóng kết nối trước. Đây **không phải status chuẩn mà HTTP client nhất thiết nhận được**. Cần phân biệt giá trị log và response thực trên dây.

### 6.6. Browser có quy tắc riêng

`curl` gửi request cross-origin vẫn đọc được response; trình duyệt có thể chặn JavaScript truy cập nếu thiếu header CORS hợp lệ. Với request cần preflight, kiểm tra `OPTIONS` qua edge, `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, và `Access-Control-Allow-Credentials` khi dùng credential. Cần thử từ origin thật của ứng dụng. Cookie còn phụ thuộc `Secure`, `SameSite`, `Domain` và `Path`; một bài test bằng `curl` không thay thế hành vi browser.

## 7. Cách khoanh vùng khi hai đường đi cho kết quả khác nhau

Giả sử origin trả `200` trong 80 ms nhưng người dùng nhận `504` sau 30 giây:

1. **Chụp request công khai:** URL, method, các header liên quan, body dạng kiểm thử, timestamp, request/trace ID và response status. Tránh ghi token/mật khẩu vào log.
2. **Xác nhận client chạm đúng edge:** DNS có trỏ đúng, SNI/TLS hoàn tất, route công khai có khớp `Host` và path? Nếu sai từ bước này, chưa cần đọc log ứng dụng.
3. **Tìm dấu request tại từng chặng:** xem access log của CDN, gateway, load balancer, origin cùng request ID. Nếu origin không nhận request, tìm cache/chặn/routing/kết nối giữa các hop. Nếu origin nhận và đã trả, xem timeout hoặc lỗi đường trả response.
4. **So khớp request thực tế được gửi upstream:** method, path, query, `Content-Type`, auth, body length và forwarding headers. Request ở origin có thể khác bản gửi từ client vì rewrite.
5. **So khớp thời gian và nguồn status:** phân biệt thời gian tại client, gateway upstream response time và thời gian handler. Nếu gateway hết hạn trước khi origin xử lý xong, chỉ tăng timeout có thể che giấu vấn đề năng lực hệ thống; đánh giá cả deadline tổng.
6. **Lặp lại có kiểm soát:** dùng cùng payload qua origin và qua edge, tạm khoanh vùng một tầng trong staging nếu được phép, và kiểm tra lại sau khi điều chỉnh cấu hình.

Một flow chẩn đoán nhanh:

```mermaid
flowchart TD
    A["Client gặp lỗi qua URL công khai"] --> B{"Origin có thấy request?"}
    B -- "Không" --> C["Kiểm tra DNS/TLS, edge, cache, WAF, route và kết nối upstream"]
    B -- "Có" --> D{"Origin xử lý và trả đúng?"}
    D -- "Không" --> E["Xem auth/header/body đã được chuyển thế nào, log ứng dụng"]
    D -- "Có" --> F["Kiểm tra đường trả response, timeout, buffering, biến đổi và kết nối"]
    C --> G["Chạy lại qua URL công khai"]
    E --> G
    F --> G
```

Ví dụ, nếu client nhận `403` nhưng origin không có log, đó có thể là WAF/gateway từ chối; nếu client nhận HTML `502` thay cho JSON error đã được API công bố, cần sửa cách gateway tạo hoặc ánh xạ lỗi. Luôn tìm **nơi phát sinh phản hồi**, không quy toàn bộ mã lỗi cho origin.

## 8. Tự động hóa kiểm thử end-to-end bằng Java

Ví dụ JUnit 5 dưới đây kiểm tra **URL qua gateway công khai** (staging được cấu hình DNS/TLS hợp lệ), status và kiểu nội dung. Tắt theo redirect tự động để nếu gateway trả `302` ngoài dự kiến, test phát hiện ngay.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

class HttpViaGatewayTest {
    @Test
    void publicProductEndpointReturnsJson() throws Exception {
        try (var client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build()) {
            var request = HttpRequest.newBuilder(
                    URI.create("https://api.example.test/api/products/7?lang=vi"))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            var response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            var contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            assertTrue(contentType.toLowerCase().startsWith("application/json"));
            assertTrue(response.body().contains("7"));
        }
    }
}
```

Mã trên dùng cú pháp `try`-with-resources cho `HttpClient` ở **Java 21+**; ở Java cũ hơn, tạo client ngoài `try`. Assertion kiểm tra body chỉ là minh họa: test thực tế cần parse JSON và so khớp đúng schema, giá trị định danh, kiểu dữ liệu và quy tắc nghiệp vụ. Với endpoint có auth, dùng token kiểm thử và không in token vào báo cáo thất bại.

Nên kết hợp ba mức kiểm thử trong pipeline:

- **Unit/API tại origin:** handler, validation, mapping request-response.
- **Integration qua gateway hoặc edge staging:** path rewrite, header, body, auth, cache, timeout, error mapping.
- **Smoke qua tuyến gần với người dùng:** DNS, certificate, hostname, redirect, browser/CORS nếu áp dụng.

Không “mock” gateway trong phép thử dùng để chứng minh chính cấu hình gateway hoạt động. Mock phù hợp để tách lỗi đơn vị; bài test tuyến thật cần đi qua thành phần thật hoặc môi trường staging đại diện.

## 9. Bài tập vận dụng

**Tình huống A — nhận sai ngôn ngữ.** Origin trả tiếng Việt khi có `Accept-Language: vi`, tiếng Anh khi có `en`. Qua CDN, request thứ hai vẫn nhận tiếng Việt. Hãy nêu khả năng lỗi và phép thử xác nhận.

*Gợi ý:* Kiểm tra CDN cache key và `Vary`; lần lượt gọi qua CDN bằng hai header, quan sát cache hit/miss, body và log origin. Đừng kết luận logic i18n của ứng dụng sai khi phép thử trực tiếp origin đều đúng.

**Tình huống B — redirect về HTTP nội bộ.** Request HTTPS qua gateway nhận `Location: http://origin.internal:8080/login`. Hãy tìm điểm cần sửa.

*Gợi ý:* Xem cấu hình TLS termination, hostname công khai, `Forwarded`/`X-Forwarded-Proto` tin cậy và cách ứng dụng tạo URL tuyệt đối. Dùng `curl -i` qua public endpoint để xác nhận `Location` sau khi sửa.

**Tình huống C — tạo trùng đơn hàng.** Một `POST /orders` trả timeout, nhưng database có hai đơn với cùng payload. Hãy nêu các chặng cần kiểm tra.

*Gợi ý:* Xem retry tại gateway, client, hàng đợi và ứng dụng; dùng request ID và idempotency key để đối chiếu hai lần thực thi. Đánh giá đường mất response sau khi giao dịch đã commit và xác nhận retry an toàn.

## 10. Tiêu chí hoàn thành một bộ kiểm thử giao tiếp

Một bộ test qua trung gian có ý nghĩa khi trả lời được: **client thật đã gửi gì, thành phần nào nhận và có thể thay đổi gì, client cuối cùng thấy gì, và lỗi bắt đầu ở chặng nào**. Trước khi coi là hoàn tất, đối chiếu các tiêu chí sau:

- Đã kiểm thử **đường đi công khai** cùng với đường cơ sở tại origin, bao gồm đúng host, scheme, path, query và method.
- Đã kiểm tra **status, header, body** cùng redirect, thương lượng nội dung, cache và giới hạn request theo hợp đồng API.
- Đã phân biệt phản hồi do **origin** tạo với phản hồi do **proxy/CDN/gateway** tạo; có request ID/log/trace đủ để xác định nguồn lỗi.
- Đã xác minh TLS, phiên bản HTTP, timeout, retry và giới hạn kết nối của **từng chặng liên quan**, không đồng nhất chúng với nhau.
- Đã kiểm thử bằng **browser hoặc client thực tế** đối với các hành vi mà `curl` không cưỡng chế, đặc biệt là CORS, cookie và redirect.
- Các case thành công và thất bại có **kỳ vọng rõ ràng và chạy lại được** trong môi trường đại diện.

Điểm mấu chốt của kiểm thử HTTP request-response là **hợp đồng được bảo đảm ở điểm client sử dụng**, đồng thời mỗi chặng trung gian phải được quan sát đủ để chẩn đoán khi hợp đồng bị phá vỡ.
