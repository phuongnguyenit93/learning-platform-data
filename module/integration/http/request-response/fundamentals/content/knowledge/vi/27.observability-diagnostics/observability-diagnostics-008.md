# Dùng curl để xem trường, nội dung, mã trạng thái và thời gian

Một người dùng báo: “API không trả dữ liệu”. Nhóm client nói đã gọi `GET /v1/orders/812`, nhóm backend nói API trả `200 OK`, còn gateway ghi một số yêu cầu `504 Gateway Timeout`. Trước khi kết luận bên nào sai, cần trả lời những câu hỏi có thể đo được: **request thực sự đi đến URL nào, dùng method nào, các trường header nào được gửi và nhận, HTTP status cuối là gì, body có được truyền đủ không, thời gian nằm ở DNS, kết nối, TLS, chờ response hay tải nội dung?**

`curl` là một công cụ dòng lệnh hữu ích để quan sát các khía cạnh đó. Nó không tự chứng minh nguyên nhân gốc, nhưng giúp tạo ra **mẫu request có thể tái hiện và tập bằng chứng nhỏ, rõ ràng** để đối chiếu với log, metrics và traces của server.

Ví dụ đầu tiên:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} http=%{http_version} total=%{time_total}s\n' \
  --max-time 10 \
  'https://api.example.test/v1/orders/812'
```

Kết quả giả định:

```text
status=200 http=2 total=0.184s
```

Ta biết phía cURL đã nhận HTTP status 200 trong khoảng thời gian đo được và báo HTTP/2 cho transfer. Nhưng **chưa thể biết** JSON có hợp lệ, order có thực sự tồn tại trong database nào, CDN có phục vụ từ cache hay origin dùng HTTP/1.1 ở chặng sau. Muốn biết điều đó cần thu thêm bằng chứng, không suy diễn từ một dòng output.

Bài **“Dùng curl để xem trường, nội dung, mã trạng thái và thời gian”** thuộc chương **Quan sát và chẩn đoán**, trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module hướng tới hiểu hành trình HTTP request–response qua **URL, method, status code, header, body, phiên bản giao thức và kết nối**, thực hành **cache, redirect, content negotiation và lỗi truyền tải**. Bài này cung cấp phương pháp sử dụng cURL để quan sát từng lớp và đọc kết quả theo ngữ nghĩa HTTP.

Toàn bộ miền `example.test`, các mã yêu cầu, token mẫu, kết quả in ra và response bodies là **dữ liệu minh họa**. Các lệnh không phải yêu cầu người học thực hiện trên hệ thống thật. Khi thực hành, dùng sandbox/endpoint được cho phép; không gửi request gây side effect đến tài khoản hoặc dữ liệu production.

> **Quy tắc ưu tiên:** Tách **HTTP status** khỏi **cURL exit code** và **lỗi nghiệp vụ trong body**; tách **headers** khỏi **body** và **timing**; tách **kết nối do cURL quan sát** khỏi các kết nối CDN/gateway–origin. Không đăng raw `Authorization`, `Cookie`, `Set-Cookie`, signed URL hoặc trace chứa dữ liệu nhạy cảm lên ticket/chat.

## 1. cURL quan sát được gì và giới hạn ở đâu?

### 1.1. cURL và libcurl

`curl` là ứng dụng dòng lệnh sử dụng thư viện `libcurl` để thực hiện transfer qua các protocol được hỗ trợ. Trong bài học, trọng tâm là HTTP/HTTPS. Cần phân biệt:

- **Request được tạo:** URL, method, headers và body/coding do options quyết định.
- **HTTP response được nhận:** status, headers, message content và actual version.
- **Transfer result:** cURL exit code, lỗi DNS/TCP/TLS/timeout/framing, số bytes và thời gian.
- **Application interpretation:** parse JSON, kiểm tra schema, trạng thái nghiệp vụ; các bước này thường cần công cụ hoặc logic khác.

Các tính năng/tùy chọn có thể phụ thuộc **phiên bản cURL** và cách binary được build (TLS backend, HTTP/2, HTTP/3, Brotli, Zstandard). **Không giả định máy nào cũng hỗ trợ mọi option.**

### 1.2. Dấu hiệu cần thu thập tối thiểu

| Nhóm | Điều cần ghi | Cách quan sát sơ bộ |
|---|---|---|
| Request | Method, scheme, host, port, route template | Lệnh gọi và `--verbose` đã lọc, contract |
| Response | HTTP status | `--write-out '%{http_code}'` |
| Protocol | HTTP version thực nhận từ phía cURL | `%{http_version}` |
| Headers | `Content-Type`, `Content-Encoding`, `Location`, `ETag`, `Retry-After` | `--include`/`--dump-header` |
| Body | Độ dài, type, sự hoàn tất | `--output`, `%{size_download}`, exit code |
| Timing | DNS, connect, TLS, first byte, total | `--write-out` với các `time_*` |
| Redirect | Số lần, URL cuối, status cuối | `--location`, `%{num_redirects}`, `%{url_effective}` |
| Proxy | CONNECT status, proxy policy | `%{http_connect}` nếu được hỗ trợ |
| Error | cURL process exit code, stderr | Shell `$?` ngay sau lệnh, loại lỗi được báo |

**Nhớ:** cách hiển thị các header fields phụ thuộc tool và protocol, không phải lúc nào cũng là các dòng raw HTTP/1.1 trên dây. Với HTTP/2/3, cURL có thể dựng một dạng text dễ đọc từ binary frames.

### 1.3. Một request không nhất thiết chỉ có một response/hop

```mermaid
flowchart LR
    A["cURL client"] --> B{"DNS / proxy / TLS"}
    B --> C["CDN / gateway"]
    C --> D["Origin HTTP server"]
    D --> E["Business service / DB"]
    C --> F["Cache hoặc redirect"]
    F --> A
    D --> C
    C --> A
```

Một lệnh cURL có thể qua proxy CONNECT, nhận HTTP informational response, redirect đến URL khác, thực hiện nhiều attempts hoặc được CDN cache. Phải ghi rõ **status nào ở hop nào** để không coi `200 Connection Established` của proxy là `200 OK` của API.

### 1.4. Những điều cURL một mình không chứng minh

Một `HTTP 200` không xác nhận business workflow hoàn tất; một `504` không chứng minh POST chưa commit. `%{http_version}` mô tả transfer cURL quan sát, **không xác nhận version ở mọi upstream hop**. Một `%{time_starttransfer}` lớn không tự chứng minh database chậm: có thể có DNS, proxy, gateway, retries, queue hoặc other transport factors.

**Bằng chứng chẩn đoán tốt** ghép dữ liệu từ cURL với request ID, gateway logs, origin traces và business operation records mà không làm lộ credentials.

## 2. Kiểm tra binary và cấu trúc lệnh cURL

### 2.1. Phiên bản và những thư viện có sẵn

```bash
curl --version
```

Output ví dụ:

```text
curl 8.x.x ...
Features: ... HTTP2 ... SSL ...
Protocols: ... http https ...
```

Đây là ví dụ **đã rút gọn**, không phải output nguyên văn của một cURL build cụ thể. Quan sát danh sách features/protocols và các thư viện build. Nếu HTTP/3/Brotli/Zstandard không được hỗ trợ, không coi lỗi khi yêu cầu chúng là lỗi server.

Trợ giúp:

```bash
curl --help
curl --help all
curl --manual
```

`--manual` có thể dài; tra tài liệu phù hợp với chính phiên bản cURL đang dùng trước khi sử dụng một write-out variable mới.

### 2.2. Cú pháp cơ bản

```bash
curl [options] 'https://api.example.test/v1/orders/812'
```

**Phải phân biệt shell:** ví dụ trong bài dùng syntax của shell kiểu Bash/Zsh và dấu `\` để nối dòng. Trong **Windows PowerShell**, dấu nối dòng thông thường là backtick; `$TOKEN`, quoting và alias `curl` (đặc biệt Windows PowerShell 5.1 có thể map sang `Invoke-WebRequest`) không hoàn toàn giống Bash. Dùng `curl.exe` nếu cần gọi binary thật trên Windows, và đổi cú pháp biến môi trường/quote tương ứng. Những ví dụ `--output /dev/null` theo Unix cần đổi thành thiết bị bỏ output thích hợp như `--output NUL` với curl.exe trên Windows.

Trước khi làm việc với API thật, có thể kiểm tra:

```powershell
curl.exe --version
```

Không copy nguyên lệnh Bash nhiều dòng vào PowerShell rồi kết luận cURL sai khi shell đã biến đổi arguments.

### 2.3. Quote URL để bảo vệ query khỏi shell

```bash
curl 'https://api.example.test/v1/search?q=java&limit=20'
```

Dấu `&` có ý nghĩa đặc biệt với shell nếu URL không được quote. Dấu `?`, `*` hoặc dấu ngoặc cũng có thể ảnh hưởng expansion. Tuy nhiên quote URL **không làm cho secret trong query an toàn**: URL vẫn có thể xuất hiện trong process arguments, proxy/access logs và shell history.

Khi URI có giá trị từ người dùng, dùng **URL encoding đúng contract** thay vì tự nối raw strings tùy tiện.

### 2.4. Timeouts nên được đặt ngay từ đầu

```bash
curl --connect-timeout 3 --max-time 12 \
  --silent --show-error \
  'https://api.example.test/v1/orders/812'
```

- `--connect-timeout` hạn chế thời gian thiết lập connection (theo định nghĩa cURL, bao gồm các pha cần để kết nối).
- `--max-time` giới hạn thời gian tổng transfer, trong đó có thể có redirect/retry theo cách cURL áp dụng.
- Nếu timeout xảy ra, cURL có thể **không nhận được HTTP status**, hoặc có thể đã nhận headers rồi body bị dở; phải kiểm tra thêm output/phase.
- Không đặt timeout quá thấp rồi gọi dịch vụ “chậm” khi network path tự mất nhiều thời gian.

### 2.5. Một lệnh chẩn đoán không nên luôn in toàn bộ body

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  'https://api.example.test/v1/orders/812'
```

`--output /dev/null` bỏ response content khỏi màn hình; `--write-out` vẫn in metadata. Đây là cách bắt đầu an toàn hơn khi chưa rõ body chứa gì.

**Lưu ý:** đây là **GET thật**, vẫn có thể làm tăng counter, query, audit events hoặc rate quota; `GET` được định nghĩa safe về HTTP semantics nhưng không có nghĩa được phép stress-test hệ thống ngoài thẩm quyền.

## 3. Xem HTTP status và phân biệt với lỗi của cURL

### 3.1. Xem status gọn bằng --write-out

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out '%{http_code}\n' \
  --max-time 10 \
  'https://api.example.test/v1/orders/812'
```

Output có thể là:

```text
200
```

Trong lệnh này:

- `--silent` tắt progress meter và một số thông báo.
- `--show-error` giữ thông báo lỗi dù ở silent mode.
- `--output /dev/null` bỏ response body khỏi stdout.
- `--write-out` hiển thị status sau transfer theo data cURL có được.
- `%{http_code}` mô tả **HTTP response code được ghi nhận**, thường là final status sau redirect nếu đã bật follow.

`%{response_code}` cũng được cURL hiện đại hỗ trợ như tên tương đương; sử dụng `http_code` rộng rãi trong các ví dụ.

### 3.2. HTTP status khác exit code

| Quan sát | Nghĩa | Điều cần làm |
|---|---|---|
| `HTTP 200`, exit 0 | Transfer thành công ở cấp cURL | Kiểm tra Content-Type/body/business result nếu cần |
| `HTTP 404`, exit 0 theo mặc định | Server trả 404 hợp lệ, cURL vẫn nhận response được | Xử lý HTTP 404, không gọi transport error |
| `HTTP 500`, exit 0 theo mặc định | Có HTTP 500, cURL đã đọc response | Xem response emitter, request ID, origin/gateway logs |
| `HTTP 000`, exit 6 | Thường DNS resolution failure | Kiểm tra hostname/resolver/proxy; 000 không phải HTTP status |
| `HTTP 000`, exit 7 | Thường connect failure | Kiểm tra target IP/port/proxy/firewall |
| `HTTP 000`, exit 28 | Timeout trước response hoặc pha chưa rõ | Kiểm tra phase/timings/headers đã nhận chưa |
| `HTTP 200` nhưng exit không 0 | Có thể lỗi về sau trong transfer/ghi output | Không coi body chắc đã hoàn chỉnh |

**Không dùng riêng exit 0 để khẳng định HTTP 2xx.** Theo mặc định cURL không coi các HTTP status 4xx/5xx là lỗi transport. Muốn một script coi chúng là nonzero exit, xem `--fail` và `--fail-with-body` ở phần sau.

### 3.3. Cách đọc exit status trong Bash

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code}\n' \
  --max-time 10 \
  'https://api.example.test/v1/orders/812'
rc=$?
printf 'curl_exit=%s\n' "$rc"
```

Lấy `$?` **ngay sau cURL**; nếu chạy lệnh khác trước thì `$?` đã đổi. Script ở PowerShell cần lấy process exit status qua `$LASTEXITCODE` với binary thật.

Một `curl_exit=0` chỉ cho biết transfer kết thúc theo tiêu chí của cURL, **không đảm bảo user được cấp quyền hoặc database cập nhật đúng**.

### 3.4. --fail và --fail-with-body

```bash
curl --fail --silent --show-error \
  'https://api.example.test/v1/orders/812'
```

`--fail` thường khiến cURL trả error code **22** khi HTTP status >= 400 và không xuất body lỗi như mặc định. Có một số caveat (đặc biệt auth/proxy challenges) theo tài liệu cURL, nên không dùng nó làm cơ chế classification duy nhất.

Từ cURL 7.76.0, có `--fail-with-body`:

```bash
curl --fail-with-body --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

`--fail-with-body` giữ khả năng nhận body lỗi trong transfer nhưng trả nonzero exit cho HTTP >= 400. Lệnh trên vẫn **cố ý bỏ body ra /dev/null** để tránh lộ thông tin trong môi trường thực hành. Muốn xem body Problem Details có kiểm soát phải dùng sandbox/endpoint được phép.

### 3.5. Không nhầm ba loại status

```text
curl process exit code: 22
HTTP response status:     403
Business response code:   "ORDER_ACCESS_DENIED"
```

Chúng đến từ ba lớp khác nhau:

- Exit 22: CLI policy xử lý một HTTP response khi bật fail option.
- HTTP 403: server/intermediary từ chối theo semantics HTTP.
- Business code: chi tiết domain/API contract có thể nằm trong response body.

Để viết metrics và retry policy, cần giữ cả status/exceptions và safe business reason codes riêng, không gộp thành “curl failed”.

### 3.6. 401, 403, 404, 409 và 422 cần hành động khác nhau

| HTTP status | Cách hiểu chung trong API | Bằng chứng nên xem |
|---|---|---|
| `401 Unauthorized` | Credential chưa được chấp nhận | `WWW-Authenticate`, issuer/audience/expiry policy |
| `403 Forbidden` | Không được phép hoặc bị WAF/gateway policy chặn | Safe policy decision, response source |
| `404 Not Found` | Không thấy tài nguyên, đôi khi che giấu resource ngoài quyền | Route match, trusted object visibility |
| `405 Method Not Allowed` | Method không được resource hỗ trợ | `Allow` header |
| `409 Conflict` | Resource/business state conflict | Version/state transition, safe problem code |
| `412 Precondition Failed` | Conditional request/ETag sai | `If-Match`, current version |
| `415 Unsupported Media Type` | Request representation/coding không hỗ trợ | Content-Type/Content-Encoding |
| `422 Unprocessable Content` | Nội dung hiểu được nhưng semantic validation thất bại | Field/business validation code |
| `429 Too Many Requests` | Quota/rate limit | Retry-After, request rate, retry count |

**Không tự refresh access token khi nhận 409/415/422 hoặc 429.** Đọc status, response headers và API contract để xác định đúng lớp lỗi.

## 4. Xem các trường HTTP response: -i, -I, -D và -v

### 4.1. Dùng --include (-i): response headers cùng body

```bash
curl --include --max-time 10 \
  'https://api.example.test/v1/health'
```

Output minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: req-2c91

{"status":"UP"}
```

`-i`/`--include` đưa response headers vào output cùng response body; không biến request thành HEAD. Khi response được nén/binary, trộn headers và body vào terminal có thể gây rối hoặc rò nội dung.

**Dùng `-i` khi nào?** Chỉ nên dùng với response text nhỏ, không nhạy cảm, ở sandbox. Với production troubleshooting, ưu tiên lấy metadata có kiểm soát và loại bỏ body.

### 4.2. Dùng --head (-I): gửi method HEAD

```bash
curl --head --max-time 10 \
  'https://api.example.test/v1/health'
```

Output:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 15

```

`-I`/`--head` thường khiến cURL **gửi HEAD request**, không phải “gửi GET rồi chỉ in headers”. Theo HTTP semantics, HEAD response **không có body**, dù Content-Length có thể mô tả representation của GET tương ứng.

**Bẫy thường gặp:** GET có thể là `200` nhưng HEAD nhận `405` nếu router chưa hỗ trợ/contract khác. Đừng dùng status của HEAD để khẳng định GET luôn có status giống hệt trong mọi triển khai.

### 4.3. Dùng --dump-header (-D): tách headers ra một đích

```bash
curl --dump-header - \
  --output /dev/null \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

`--dump-header -` đưa headers ra stdout, còn response body đi `/dev/null`. Đây vẫn là GET thật, nên phù hợp hơn `-I` nếu đang điều tra headers của **GET**.

Khi lưu headers ra file:

```bash
curl --dump-header response-headers.txt \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

**Chỉ làm trong sandbox và kiểm soát file đầu ra**: header dump có thể chứa `Set-Cookie`, `Location` với signed URL, CORS metadata hoặc challenge details. Không upload file này lên ticket trước khi redact.

### 4.4. So sánh -i, -I, -D, -v

| Option | Request method mặc định | Output | Dùng tốt nhất khi |
|---|---|---|---|
| `-i` / `--include` | GET | Response headers **kèm** body | Response text nhỏ, sandbox |
| `-I` / `--head` | HEAD | Response headers, không body | Kiểm tra HEAD semantics/metadata |
| `-D -` / `--dump-header -` | GET | Headers ra stdout; body theo `-o` | Cần GET nhưng không muốn in body |
| `-v` / `--verbose` | GET | Thêm diagnostics ra stderr | TLS/proxy/redirect, chỉ với data an toàn |
| `-sS -o /dev/null -w ...` | GET | Chỉ status/timing tùy format | Triage tự động, ít lộ thông tin |

**Tuyệt đối không thay `-I` bằng `-X HEAD` rồi mặc định có behavior giống nhau.** `-X/--request` chủ yếu thay method token; các thiết lập nhận/đọc body có thể không tương ứng. Dùng `-I` để thực hiện HEAD.

### 4.5. Verbose (-v) in gì?

```bash
curl --verbose --max-time 10 \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

Thông tin verbose có thể bao gồm:

- DNS/proxy/connect và TLS/ALPN negotiation.
- Request method, request target và các trường headers cURL gửi.
- Response status và headers.
- Reuse connection, redirect/connection close.
- Một số cảnh báo protocol hoặc certificate.

Thông thường dữ liệu diagnostic đi **stderr**, response body đi stdout hoặc tới `-o`. Nhưng stdout/stderr có thể được redirect/gộp ở shell, và verbose có thể chứa **Authorization/Cookie/Proxy-Authorization, URL và các giá trị nhạy cảm**. Không gọi `-v` với token thật rồi chép log nguyên văn. Dùng sandbox credentials, redaction có kiểm soát hoặc logs ở gateway đã làm sạch.

### 4.6. Trường header cần đọc theo mục tiêu

| Header | Ý nghĩa cần kiểm tra | Ví dụ câu hỏi |
|---|---|---|
| `Content-Type` | Media type của body/representation | Đây là JSON hay HTML login? |
| `Content-Length` | Độ dài content theo HTTP semantics | Body có bị cắt? |
| `Content-Encoding` | Content coding của representation | Client cần gzip/br decoder? |
| `Location` | URI liên quan 201/3xx | Redirect có đổi host/scheme/method? |
| `Cache-Control` | Chính sách cache | Có private/no-store/max-age? |
| `ETag` | Validator của representation | 304/If-Match có nhất quán? |
| `Vary` | Headers tham gia chọn variant | gzip/identity có bị cache lẫn? |
| `Age` | Thời gian response đã nằm trong cache theo semantics | Dữ liệu cũ có thể do CDN? |
| `WWW-Authenticate` | Challenge của origin/protected resource | Vì sao 401? |
| `Proxy-Authenticate` | Challenge của forward proxy | Vì sao CONNECT 407? |
| `Retry-After` | Gợi ý thời gian retry | Có hợp deadline/idempotency? |
| `Allow` | Methods resource hỗ trợ | Tại sao 405? |
| `Access-Control-Allow-*` | Chính sách CORS | Vì sao browser chặn actual request? |
| `Content-Range` | Byte range trả về | Vì sao 206/416? |
| `X-Request-ID`/trace fields | Tương quan qua hops | Có khớp gateway logs không? |

Một tên header được hiển thị không tự chứng minh chính xác **bên nào** tạo ra header, vì intermediary có thể thay/sinh/xóa field. Cần đối chiếu logs hoặc response source tin cậy.

### 4.7. HTTP/2 và HTTP/3 không có status line văn bản trên wire

Với HTTP/1.1, output giống:

```http
HTTP/1.1 200 OK
Content-Type: application/json

```

HTTP/2/3 dùng pseudo-header `:status: 200` và các binary frames/streams. cURL/verbose/header dump có thể trình bày một dạng **text dễ đọc**, không phải raw wire encoding. Không kết luận HTTP/2 dùng HTTP/1.1 wire format chỉ vì một tool in dòng mô tả HTTP version/status.

### 4.8. Response có nhiều header blocks

Request có thể gặp:

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Location: /v1/orders/813
Content-Type: application/json

{"orderId":813}
```

`100 Continue` là **informational response**, `201 Created` là final response. Một header dump có thể chứa nhiều header blocks cho informational + final; nếu qua proxy CONNECT, có thể còn header block của CONNECT. Nếu follow redirect, sẽ có headers của từng hop.

**Đừng lấy dòng HTTP đầu tiên của toàn output làm final status khi có 1xx/proxy/redirect.** Dùng `%{http_code}` để lấy final result cURL ghi nhận và đối chiếu từng header block theo thứ tự.

### 4.9. 204 và 304 có headers nhưng không có content

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: max-age=60

```

Hai response này có thể có headers hữu ích, nhưng không chứa response content theo semantics. Không yêu cầu curl “hiển thị JSON 304” hoặc kết luận body bị cắt vì `-i` không in nội dung sau headers.

## 5. Xem response body đúng cách: text, JSON và binary

### 5.1. Body mặc định có thể ra stdout

```bash
curl --max-time 10 \
  'https://api.example.test/v1/health'
```

Nếu server trả JSON, cURL có thể in:

```json
{"status":"UP"}
```

Nhưng **không phải mọi body là text**. Tệp PDF, ảnh, dữ liệu protobuf, gzip bytes, binary stream hoặc dữ liệu nhạy cảm không nên đưa lên terminal/log. Ưu tiên `--output /dev/null` trong triage ban đầu.

### 5.2. Tách body vào file trong sandbox

```bash
curl --silent --show-error \
  --output response-body.json \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

Đây chỉ là ví dụ cho **public/non-sensitive sandbox response**. File có thể chứa body lỗi HTML hoặc Problem Details dù tên có đuôi `.json`; kiểm tra HTTP status và Content-Type trước khi parse.

Đừng lưu response nhạy cảm ra thư mục chia sẻ hoặc commit vào repository. Không dùng response body của resource protected làm bằng chứng chat mặc định.

### 5.3. Content-Type khác Accept

Request:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Response giả định:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8

<html><body>Blocked by gateway</body></html>
```

`Accept: application/json` thể hiện ưu tiên của client, nhưng response có thể vẫn là HTML (ví dụ gateway-generated error page) tùy implementation/semantics. **Đọc Content-Type thực nhận trước khi parse JSON.**

### 5.4. Gzip: --compressed và giải nén tự động

```bash
curl --compressed \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

`--compressed` yêu cầu content codings mà build cURL có thể xử lý và **tự giải nén** response được chọn. Nếu server gửi `Content-Encoding: gzip`, body hiển thị cho người dùng thường là **dữ liệu sau giải nén**, không phải gzip bytes trên network.

Muốn xem bytes đúng trên wire để điều tra, cần một phương pháp đo **ở ranh giới trước decoder** được hỗ trợ; không mặc định output của curl sau `--compressed` là raw compressed bytes. Dùng sandbox, không chia sẻ packet/TLS dumps nhạy cảm.

### 5.5. Chỉ đặt header Accept-Encoding không giống --compressed

```bash
curl --header 'Accept-Encoding: gzip' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

Yêu cầu gzip bằng `-H` không nhất thiết bật auto-decompression giống option `--compressed`. Đừng tự thêm header mà thiếu decoder rồi nói JSON “bị lỗi”.

### 5.6. Response body có thể bị cắt sau khi nhận HTTP 200

```text
Response headers:
  HTTP/1.1 200 OK
  Content-Type: application/json
  Content-Length: 10000

Client:
  Received 1300 bytes
  Connection reset / unexpected EOF
```

cURL có thể báo transfer error khi dữ liệu chưa đủ theo framing, dù status đã là 200. Khi đó cần ghi:

- HTTP status đã nhận.
- Declared Content-Length (nếu có).
- Received bytes và loại exit/error.
- `Content-Encoding`.
- Stream/connection completion và gateway/origin logs.

**Một lỗi parse JSON tại cuối body có thể chỉ là hậu quả của transfer chưa hoàn chỉnh.** Không coi 200 trong headers là chứng minh “body OK”.

### 5.7. Dạng response problem+json

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Conflict","status":409,"code":"ORDER_STATE_CONFLICT"}
```

Với API chọn Problem Details, `status` trong body là advisory; status thực của response ở status line/`:status` vẫn là căn cứ cho xử lý HTTP. Field `code` ở đây là extension theo API contract, không phải field bắt buộc của RFC 9457.

Không in `detail` vào log nếu chứa customer data, raw SQL, credential hoặc nội dung riêng của object ngoài quyền.

### 5.8. Byte ranges và tải một phần

```bash
curl --header 'Range: bytes=0-999' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} bytes=%{size_download}\n' \
  'https://files.example.test/v1/manual.pdf'
```

Nếu server hỗ trợ và chọn trả range, response có thể là `206 Partial Content` kèm `Content-Range`. Nếu range ngoài giới hạn có thể trả `416 Range Not Satisfiable`. Lệnh không in file binary ra terminal.

Với `Content-Encoding`, byte ranges áp dụng cho **selected encoded representation**, không mặc nhiên là decoded bytes. Cần giữ Range/ETag/coding nhất quán khi resume.

### 5.9. Một response từ cache không cho biết tình trạng origin ngay lúc đó

```http
HTTP/1.1 200 OK
Age: 45
ETag: "catalog-v8"
Cache-Control: public, max-age=60
Content-Type: application/json

{"version":8}
```

`Age` có thể cho thấy response đã nằm trong shared cache; `200` là thành công từ góc nhìn client, nhưng không nhất thiết origin vừa xử lý request ấy. Để xác định nguồn, cần cache-status/edge logs và request ID; không chỉ suy từ `Age`.

## 6. Đo thời gian với --write-out (-w)

### 6.1. Những mốc quan trọng

cURL cung cấp các biến timing thường gặp:

| Biến `-w` | Ý nghĩa khái quát | Nên dùng để kiểm tra |
|---|---|---|
| `%{time_namelookup}` | Thời gian từ đầu tới hoàn tất phân giải tên | DNS/resolver/proxy DNS behavior |
| `%{time_connect}` | Thời gian từ đầu tới hoàn tất kết nối TCP hoặc pha kết nối tương ứng | Connect path/route/firewall |
| `%{time_appconnect}` | Thời gian tới khi hoàn tất handshake bảo mật/application connect phù hợp | TLS handshake, proxy tunnel; giải thích theo tool/version |
| `%{time_pretransfer}` | Thời gian đến khi bắt đầu transfer ở trạng thái sẵn sàng | TLS/proxy protocol setup |
| `%{time_starttransfer}` | Thời gian từ đầu đến khi nhận byte đầu tiên của response | TTFB, có thể gồm connect/queue/server wait |
| `%{time_total}` | Tổng thời gian hoàn tất transfer | Trải nghiệm từ phía cURL |
| `%{time_redirect}` | Thời gian dành cho các redirect trước transfer cuối, nếu có | Chi phí redirect chain |
| `%{size_download}` | Số bytes download theo định nghĩa cURL | Transfer size, cần xét content decoding |
| `%{speed_download}` | Tốc độ download đo được | Body throughput, phụ thuộc kích thước/timing |

Các `time_*` thường là **các mốc tích lũy tính bằng giây từ đầu transfer**, không phải từng pha độc lập. Chi tiết có thể khác với connection reuse, proxy, protocol version, redirects và cách cURL xây dựng transfer. Luôn ghi **curl --version** khi so sánh môi trường.

### 6.2. Lệnh đo sáu mốc

```bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 \
  --max-time 12 \
  --write-out 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ready=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/v1/orders/812'
```

Output giả định:

```text
dns=0.010s tcp=0.045s tls=0.120s ready=0.122s ttfb=0.850s total=0.910s
```

Từ đó, nếu đây là **một HTTPS connection mới, trực tiếp, không redirect và không proxy**, có thể xấp xỉ:

```text
DNS                         ~ 0.010 s
TCP connect                 ~ 0.045 - 0.010 = 0.035 s
TLS after TCP               ~ 0.120 - 0.045 = 0.075 s
Ready-to-first-byte delay   ~ 0.850 - 0.122 = 0.728 s
Body receive interval       ~ 0.910 - 0.850 = 0.060 s
```

Đây là **ước tính từ các mốc cURL**, không phải tách latency theo distributed trace hoàn chỉnh. `ready-to-first-byte` còn có thể bao gồm request upload, gateway queue, application compute, upstream wait và network transfer. **Không đồng nhất khoảng 0.728 s với thời gian database query**.

### 6.3. TTFB khác tổng thời gian

Ví dụ:

```text
TTFB=0.100 s, total=12.000 s
```

Server hoặc intermediary gửi headers/byte đầu sớm nhưng body transfer lâu, hoặc response là streaming. Cần xem:

- Số bytes body.
- Download duration/throughput.
- Chunked/HTTP/2/HTTP/3 stream completion.
- Backpressure/flow control.
- Client consumer, proxy buffer, network retransmissions.

Ngược lại:

```text
TTFB=8.000 s, total=8.050 s
```

thì phần lớn thời gian xảy ra **trước khi có byte đầu**, có thể do gateway queue, origin compute, dependency hoặc các pha thiết lập connection. So sánh gateway/origin spans để tách nguyên nhân.

### 6.4. Connection reuse làm timing khác

Nếu cURL hoặc libcurl tái sử dụng kết nối đang mở, DNS/TCP/TLS mới có thể **không xảy ra** cho request tiếp theo. Một số biến timing có thể bằng 0 hoặc thể hiện mốc khác mong đợi.

```text
Operation A: new TLS connection
Operation B: reused TLS connection

Expected:
  A may spend time on DNS/TCP/TLS.
  B may avoid all or some setup.
```

Không kết luận B “không dùng TLS” vì `time_appconnect=0`. Để xác nhận reuse cần diagnostics từ tool hoặc connection telemetry, không suy từ một biến đơn lẻ.

### 6.5. Redirects làm tổng thời gian tăng

```bash
curl --location --max-redirs 5 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} redirects=%{num_redirects} redirect_time=%{time_redirect}s total=%{time_total}s\n' \
  'https://old.example.test/v1/catalog'
```

Một kết quả:

```text
http=200 redirects=2 redirect_time=0.300s total=0.850s
```

cho biết có hai redirects được theo sau. **Không tự nói hai redirects đều do origin**: edge/CDN/WAF/auth service có thể tạo một hop. Thời gian cuối có thể gồm DNS/connect/TLS lại vì đổi origin.

### 6.6. Đo một response streaming không như API JSON ngắn

Với `text/event-stream`, long polling hoặc chunked stream, `time_total` có thể rất lớn **theo thiết kế**, trong khi TTFB thấp. Cần phân biệt:

```text
Response headers received = true
First event received        = true
Stream completed            = no (connection intentionally remains open)
```

Không gán stream chưa đóng sau 60 giây là server “kẹt” nếu contract yêu cầu stream dài. Cần xem streaming protocol, heartbeat/idle timeout và cancellation.

### 6.7. Tốc độ tải và kích thước không chỉ do network

Nếu response có `Content-Encoding: gzip`, bytes trước và sau giải nén khác nhau. Nếu cURL có auto decompression, cần hiểu số size được báo và cách library đo. Nếu kết nối có HTTP/2/3 framing, TLS overhead cũng không tương đương content bytes.

Một báo cáo tốt ghi:

```text
HTTP status: 200
HTTP version: 2
Content-Type: application/json
Content-Encoding: gzip
Encoded bytes: unknown unless measured at an appropriate boundary
Decoded bytes: unknown unless measured after decoder
time_starttransfer: 0.850 s
time_total: 0.910 s
Body completed: yes/no/unknown
```

Không suy `Content-Length = String.length()` hoặc rằng `size_download` luôn là số bytes JSON giải nén ở Java/Browser.

### 6.8. p95/p99 không thể tính đáng tin từ một cURL sample

Một request 50 ms **không chứng minh** production p99 tốt. Để tìm tail latency, cần sample count có ý nghĩa, phân vùng theo route/version/zone, histograms ở telemetry và controls để tránh warming/cache/retry bias.

Không dùng vòng lặp cURL tạo tải lớn vào production khi chưa được cho phép; performance testing cần ngân sách request, rate limit, dữ liệu an toàn và phối hợp vận hành.

### 6.9. Đồng hồ máy và mốc UTC

`%{time_total}` là elapsed duration; để ghép request với gateway logs cần thêm **timestamp UTC có timezone**, request ID và định danh route. Nếu nhiều máy lệch đồng hồ, trừ raw timestamps có thể cho latency âm. Ưu tiên monotonic elapsed đo tại một process cho thời lượng.

## 7. Dùng --write-out để xây bản ghi chẩn đoán gọn

### 7.1. Một định dạng một dòng an toàn

```bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --write-out 'http=%{http_code} protocol=%{http_version} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

Ưu điểm: output không có body, ít khả năng chép nhầm PII. Tuy nhiên bản ghi này **không thu Content-Type, Content-Encoding hoặc request ID**; muốn kết luận codec/representation vẫn cần headers đã lọc ở các công cụ/hops thích hợp.

### 7.2. Khai báo template để dễ đọc trong Bash

```bash
format='http=%{http_code} version=%{http_version} ttfb=%{time_starttransfer} total=%{time_total}\n'
curl --silent --show-error \
  --output /dev/null \
  --write-out "$format" \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

`%{...}` là cú pháp **cURL write-out**, không phải biến shell; dùng single quotes cho template nếu không cần shell interpolation. Trong shell script có nhiều lần gọi, cần tách kết quả và exit code cho từng attempt.

### 7.3. URL cuối cùng sau redirect

```bash
curl --location --max-redirs 5 \
  --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} final=%{url_effective} redirects=%{num_redirects}\n' \
  'https://old.example.test/v1/catalog'
```

`%{url_effective}` **có thể chứa query secrets**, signed URLs hoặc authorization callback parameters. Chỉ dùng trên public/sandbox URLs đã kiểm soát; trong incident logs nên ghi final origin/route template **đã redact**, không lưu raw URL.

### 7.4. Ghi HTTP status và exit code riêng

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  --max-time 10 \
  'https://api.example.test/v1/health'
rc=$?
printf 'curl_exit=%s\n' "$rc"
```

Nếu response `404` và không bật `--fail`, kết quả có thể là:

```text
http=404 total=0.078
curl_exit=0
```

Đó không phải bug: cURL nhận response thành công ở cấp transport/HTTP message; **API không tìm thấy tài nguyên** theo semantics 404.

### 7.5. Write-out JSON nếu công cụ hỗ trợ

Một số phiên bản cURL mới hỗ trợ các trường tổng hợp như `%{json}` trong `--write-out`:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out '%{json}\n' \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

**Chú ý:** tập fields và phiên bản hỗ trợ thay đổi; JSON tổng hợp có thể chứa **URL hiệu lực, IP hoặc thông tin không phù hợp để chia sẻ**. Chỉ dùng trong sandbox và lọc/allowlist trước khi xuất ra logs. Không coi mọi trường trong output JSON là an toàn tự động.

### 7.6. Không dùng write-out để “biến” status thành kết luận

Một format:

```text
http=200 version=2 total=0.120
```

không trả lời:

- Response body có parse JSON thành công không?
- Token có scope phù hợp không?
- Gateway có phục vụ từ cache không?
- Order có business state PENDING không?
- Request đã qua bao nhiêu HTTP/1.1 connections phía upstream?

Phải ghi **evidence gaps** và chọn thêm công cụ/nguồn dữ liệu thay vì viết kết luận vượt mức phép đo.

## 8. Tạo request đúng method, URL, headers và body

### 8.1. GET mặc định

```bash
curl --silent --show-error \
  --header 'Accept: application/json' \
  'https://api.example.test/v1/catalog'
```

Với một URL HTTP(S), cURL mặc định gửi GET khi không có option thay method. Header `Accept` có thể yêu cầu JSON theo content negotiation. **Không phải mọi endpoint trả JSON chỉ vì có `Accept: application/json`**; xem Content-Type/status thực.

### 8.2. Request header tùy chỉnh với -H

```bash
curl --silent --show-error \
  --header 'Accept: application/json' \
  --header 'X-Demo-Client: learning-sandbox' \
  --output /dev/null \
  --write-out 'status=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`-H`/`--header` thêm hoặc thay request headers theo cách cURL xử lý. Đừng tự thêm `Host`/`Content-Length`/`Transfer-Encoding`/`Connection` khi chưa hiểu message framing, host validation và proxy behavior; cURL/HTTP stack thường quản lý những trường đó.

### 8.3. Query parameters với --get và --data-urlencode

```bash
curl --get \
  --data-urlencode 'q=Xin chào' \
  --data-urlencode 'limit=20' \
  --silent --show-error \
  'https://api.example.test/v1/search'
```

`--get` chuyển dữ liệu tạo từ `--data*` thành query string cho GET, còn `--data-urlencode` giúp encode giá trị theo form/query rules mà cURL hỗ trợ.

**Ranh giới bảo mật:** query parameters có thể được ghi trong URL/history/access logs. Không dùng `--get` để đưa password, token, session ID hoặc mã xác thực vào URI.

### 8.4. Gửi JSON với --data

```bash
curl --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --data '{"name":"Demo order","quantity":2}' \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/sandbox/orders'
```

`--data`/`-d` thường làm cURL chọn method POST (nếu không có override) và gửi body theo các options. Nếu không đặt Content-Type, cURL thường mặc định `application/x-www-form-urlencoded` cho `--data`; **khi gửi JSON, đặt Content-Type phù hợp**.

Đừng chạy lệnh POST trên production nếu không được phép; ví dụ tạo record chỉ dành cho sandbox. Một POST thành công có thể trả `201 Created` và `Location`, không phải luôn `200`.

### 8.5. --json phụ thuộc phiên bản

cURL 7.82.0 trở lên có option `--json` giúp gửi JSON với các headers phù hợp:

```bash
curl --json '{"name":"Demo","quantity":2}' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/orders'
```

`--json` hỗ trợ công việc cấu hình Content-Type/Accept và body, **không tự đảm bảo JSON schema, business rules hay server hỗ trợ endpoint**. Trên bản cURL cũ, dùng `--data` + `-H` và kiểm tra binary version.

### 8.6. PUT, PATCH và DELETE

```bash
curl --request PATCH \
  --header 'Content-Type: application/json' \
  --data '{"displayName":"Demo"}' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/profile'

curl --request DELETE \
  --silent --show-error \
  --output /dev/null \
  --write-out 'delete_status=%{http_code}\n' \
  'https://api.example.test/v1/sandbox/items/demo-123'
```

Những method này có thể thay đổi dữ liệu, nên chỉ dùng sandbox hoặc được phép rõ ràng. `DELETE` thường được định nghĩa idempotent về HTTP semantics, nhưng response status giữa attempts có thể khác và backend vẫn có side effects/phụ thuộc contract.

### 8.7. Không nhầm -X với hành vi đầy đủ của method

`-X`/`--request` chỉ định method string, nhưng **không biến mọi option khác thành semantics chuẩn của method ấy**. Ví dụ:

```bash
# Không nên dùng để mô phỏng HEAD:
curl --request HEAD 'https://api.example.test/v1/health'
```

Với HEAD, dùng `-I`/`--head`. Với POST JSON, dùng `--data`/`--json` và content-type phù hợp. Với GET query, dùng `--get`/`--data-urlencode` thay vì gắn body tùy ý để rồi suy server sai.

### 8.8. Form-urlencoded khác JSON

```bash
curl --data-urlencode 'username=demo' \
  --data-urlencode 'note=Xin chào' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/forms'
```

Đây là request form-urlencoded theo cURL options, không phải JSON. Không đưa password thật vào lệnh/terminal history để thực hành. Nếu API chỉ nhận JSON mà bạn gửi form, có thể nhận `415 Unsupported Media Type` theo contract.

### 8.9. Multipart/form-data và upload

```bash
curl --form 'description=sample document' \
  --form 'file=@sample.txt' \
  --max-time 10 \
  'https://api.example.test/v1/sandbox/uploads'
```

`--form`/`-F` xây multipart/form-data với boundary do cURL quản lý. **Chỉ upload file sandbox không nhạy cảm**. Không tự đặt header `Content-Type: multipart/form-data` thiếu boundary rồi cho rằng server multipart parser bị lỗi.

Với request có file upload lớn, cần theo dõi `size_upload`/upload timing, server body size limits, `Expect: 100-continue` khi có, proxy buffering và timeouts. Không in file contents khi verbose/debug.

### 8.10. Upload raw binary và --data-binary

```bash
curl --request POST \
  --header 'Content-Type: application/octet-stream' \
  --data-binary '@sample.bin' \
  --max-time 10 \
  'https://api.example.test/v1/sandbox/raw-upload'
```

`--data-binary` giữ bytes từ file theo semantics của option, khác các xử lý của `--data` đối với một số inputs. Nếu file lớn, cân nhắc cách streaming/upload phù hợp; mọi request này cần endpoint kiểm thử an toàn.

### 8.11. If-Match và idempotency khi có side effect

```bash
curl --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'If-Match: "profile-v3"' \
  --data '{"displayName":"Demo"}' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/profile'
```

`If-Match` giúp optimistic concurrency; nếu validator không khớp có thể nhận `412 Precondition Failed`. Nó không thay authorization. Với POST tạo payment/booking, server có thể hỗ trợ idempotency key theo contract, nhưng **không mặc định mọi API hỗ trợ**.

## 9. Theo dõi redirect: Location, -L và từng HTTP hop

### 9.1. Theo mặc định cURL không nhất thiết follow redirects

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'first_status=%{http_code}\n' \
  'https://old.example.test/v1/catalog'
```

Nếu response:

```http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.test/v1/catalog
Content-Length: 0

```

thì output status sẽ là `301` cho hop đó. Đọc `Location` để biết target **nhưng đừng tự chép signed URL hoặc callback URI có token vào logs**.

### 9.2. Bật --location (-L)

```bash
curl --location --max-redirs 5 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'final_status=%{http_code} redirects=%{num_redirects} total=%{time_total}\n' \
  'https://old.example.test/v1/catalog'
```

Nếu redirect thành công tới resource cuối, status có thể là 200; `num_redirects` cho biết số redirects được theo sau trong transfer. `--max-redirs` giới hạn chain, tránh loop vô tận.

**Không bật `-L` khi mục tiêu là quan sát hop đầu**; `-L` có thể che 301/302 ban đầu nếu chỉ nhìn final status.

### 9.3. Quan sát chain với headers

```bash
curl --location --max-redirs 5 \
  --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://old.example.test/v1/catalog'
```

Output có thể có nhiều header blocks:

```http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.test/v1/catalog

HTTP/2 200
Content-Type: application/json

```

Đây là **dạng trình bày có tính minh họa**, không phải raw HTTP/2 wire syntax. Chặng đầu có thể dùng HTTP/1.1, chặng sau HTTP/2; cURL chỉ thấy các chặng mà nó trực tiếp kết nối, không có nghĩa origin phía sau CDN dùng cùng version.

### 9.4. Redirect có thể thay method

Các status:

| Status | Ý nghĩa liên quan tới chuyển hướng |
|---|---|
| `301 Moved Permanently` | Chuyển resource theo semantics lâu dài; client behavior với POST có lịch sử đổi method |
| `302 Found` | Chuyển tạm thời; nhiều clients có behavior đổi POST→GET |
| `303 See Other` | Theo dõi bằng retrieval request như GET theo semantics |
| `307 Temporary Redirect` | Giữ method và body |
| `308 Permanent Redirect` | Giữ method và body |

Vì vậy với POST/PATCH có side effect, **không tự bật follow và replay body** sang origin khác khi chưa xét request đã được xử lý chưa, body replayable không, Authorization/Cookie có bị forward không và idempotency.

### 9.5. -X có thể làm redirect khó đoán

Nếu dùng:

```bash
curl --location --request POST \
  --data '{"ok":true}' \
  'https://api.example.test/v1/sandbox/submit'
```

thì cURL có chính sách redirect riêng và `--request POST` có thể giữ/customize method token qua redirects theo cách không giống mong đợi. Không dùng tổ hợp này làm “mẫu mặc định”. Để chẩn đoán chính xác, xem actual method ở từng hop; khi gửi POST có body, không dùng auto-follow nếu chưa hiểu behavior/risks.

### 9.6. Cross-origin redirects và credentials

```text
Request:
  GET https://api.example.test/private
  Authorization: Bearer <TOKEN>

Response:
  302 Location: https://other.example.test/data
```

Access token có audience cho API ban đầu **không được mặc định chuyển sang origin khác**. cURL có các hành vi bảo vệ credential khi redirect và tùy chọn như `--location-trusted` làm giảm bảo vệ; **không dùng `--location-trusted` với credentials thật chỉ để “sửa 401 sau redirect”**.

Hãy ghi destination origin/scheme, redirect status/method, token audience và safe source logs; không log token.

### 9.7. Final 200 HTML có thể chỉ là trang login

```text
GET /v1/orders/812 -> 302 Location: /login
GET /login          -> 200 Content-Type: text/html
```

Nếu bật `--location`, `%{http_code}` báo final 200. Nhưng API client mong JSON, nên người học cần kiểm tra:

- `num_redirects` và `Location` từng hop.
- URL cuối **đã redact**.
- Final `Content-Type`.
- Session/authentication flow.

Không coi final 200 HTML là Order API thành công chỉ vì mã HTTP là 200.

## 10. Dùng curl kiểm tra cache và conditional requests

### 10.1. Quan sát Cache-Control, Age và ETag

```bash
curl --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://api.example.test/v1/catalog'
```

Output mẫu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v7"
Age: 20
Vary: Accept-Encoding

```

Ý nghĩa:

- `Cache-Control` mô tả cache directives.
- `Age` là một thông tin liên quan tới độ tuổi representation trong cache.
- `ETag` là validator opaque do server cung cấp.
- `Vary` chỉ ra request fields ảnh hưởng đến lựa chọn representation.

**Không tự khẳng định cache hit** chỉ từ Age/headers nếu chưa kiểm tra cache status hoặc logs. Một intermediary có thể sinh/sửa các fields.

### 10.2. Gửi If-None-Match để kiểm tra revalidation

```bash
curl --header 'If-None-Match: "catalog-v7"' \
  --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://api.example.test/v1/catalog'
```

Khi validator phù hợp và conditions cho phép, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: public, max-age=60

```

`304` **không có response content**. Client/cache cần stored representation hợp lệ để sử dụng. cURL gọi trực tiếp 304 không tự hiển thị JSON body của cached representation; đừng ghi “server gửi JSON rỗng”.

### 10.3. ETag và If-Match cho cập nhật

Nếu API yêu cầu optimistic concurrency:

```http
PATCH /v1/orders/812 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/json

{"note":"demo"}
```

Một validator cũ có thể dẫn đến `412 Precondition Failed`. Với endpoint cụ thể, có thể còn `428 Precondition Required` nếu thiếu precondition bắt buộc.

**ETag không cấp quyền.** Người dùng vẫn cần authentication/authorization trên resource; không dùng ETag hợp lệ để bypass tenant/owner checks.

### 10.4. Cache và gzip variants

Hai requests khác `Accept-Encoding` có thể dẫn đến hai variants:

```text
Request A: Accept-Encoding: gzip
Response A: Content-Encoding: gzip

Request B: Accept-Encoding: identity
Response B: Content-Encoding absent
```

Nếu CDN cache không phân biệt variants phù hợp, một client nhận gzip bytes mà không có decoder có thể lỗi JSON. Cần đối chiếu `Accept-Encoding`, `Content-Encoding`, `Vary`, strong/weak ETag semantics và cache key.

Một strong ETag không được dùng để khẳng định byte-level equivalence của two representations có bytes khác nhau theo cách vi phạm validator semantics. Không sửa bằng cách tắt cache cho toàn hệ thống khi chưa xác minh phạm vi.

### 10.5. Cache phải cô lập dữ liệu riêng

Với URL order riêng cho Alice:

```http
Cache-Control: private, no-store
```

đó là ví dụ một policy hạn chế lưu trữ; yêu cầu cụ thể tùy dữ liệu. Với requests mang `Authorization`, shared caches chịu các restrictions theo RFC 9111; với cookies/custom API keys, cần đánh giá cache key/isolation rõ.

Nếu CDN phục vụ body Alice cho Bob chỉ vì cùng URI, đây là **sự cố phân quyền/cô lập cache**, không chỉ là một lỗi cURL. Không dùng real tokens hoặc body riêng để trình diễn sự cố cho cộng đồng.

### 10.6. 206/416 khi làm partial transfer

```bash
curl --header 'Range: bytes=0-999' \
  --dump-header - --output /dev/null \
  'https://files.example.test/v1/manual.pdf'
```

Response hợp lệ có thể là:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-999/5000
Content-Length: 1000
Content-Type: application/pdf

```

Đây là headers minh họa; `--output /dev/null` không in 1000 bytes binary. Nếu resource chỉ có 5000 bytes và client yêu cầu một range không hợp lệ, server có thể trả 416 với `Content-Range: bytes */5000`.

### 10.7. Không coi cache là lớp duy nhất gây “dữ liệu cũ”

Cũng có thể:

- Origin đang đọc replica trễ.
- Client/browser Service Worker đang giữ local state.
- Gateway phục vụ stale response theo policy.
- Client đã follow redirect sang environment khác.
- Application response body có business state chậm cập nhật.

**Bằng chứng:** cache-status/headers, origin version, ETag, read replica metrics, request IDs, final URL và timestamps.

## 11. Content negotiation: Accept, Content-Type, Accept-Encoding

### 11.1. Accept chọn media type

```bash
curl --header 'Accept: application/json' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} type=%{content_type}\n' \
  'https://api.example.test/v1/catalog'
```

Nếu nhận:

```text
status=200 type=application/json
```

thì media type cuối được báo là JSON. Nhưng không chứng minh body parse thành công hoặc đúng schema. Nếu response `406 Not Acceptable`, cần xem server variants và `Accept` thực.

### 11.2. Accept-Encoding chọn content coding

```bash
curl --compressed \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} downloaded=%{size_download}\n' \
  'https://api.example.test/v1/catalog'
```

Tùy build, cURL hỗ trợ gzip/br/zstd/deflate và có thể tự giải nén. Nếu server chọn `identity`, response không nhất thiết có `Content-Encoding`. **`--compressed` không đồng nghĩa bắt server nén mọi response**; server có thể dùng ngưỡng kích thước hoặc type policy.

### 11.3. Charset và UTF-8

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Xin chào
```

Số bytes UTF-8 có thể khác số ký tự hiển thị. Nếu text thành `Xin chÃ o`, cần kiểm tra encoder/decoder và charset, không suy ngay HTTP/2 hoặc gzip sai.

JSON trao đổi giữa các hệ thống theo RFC 8259 dùng UTF-8, còn một số legacy endpoints có charset khác. cURL không phải JSON validator đầy đủ; xem Content-Type và parse bytes bằng decoder/JSON parser đúng contract trong sandbox.

### 11.4. 406 khác 415

| Status | Tập trung vào | Ví dụ |
|---|---|---|
| `406 Not Acceptable` | Response representation không đáp ứng acceptability | Client chỉ nhận XML, server chỉ cung cấp JSON |
| `415 Unsupported Media Type` | Request representation/coding không được endpoint hỗ trợ | Client POST XML tới API chỉ nhận JSON; hoặc unsupported compressed request |

Chẩn đoán bằng `Accept`, `Accept-Encoding` **ở request** và `Content-Type`, `Content-Encoding` **ở response**, cùng request `Content-Type/Content-Encoding` khi có body.

### 11.5. Gzip không phải encryption

Một HTTP response gzip qua plain HTTP vẫn có thể bị đọc sau giải nén bởi bên quan sát đường truyền. Muốn bảo vệ dữ liệu trên network, dùng HTTPS/TLS có certificate verification đúng. Không dùng gzip, Base64 hoặc `Accept-Encoding` như giải pháp bảo mật.

### 11.6. Nén ảnh hưởng thời gian nhưng không luôn có lợi

Một JSON body nén còn 20% kích thước có thể download nhanh hơn, nhưng CPU nén/giải nén và TTFB tăng. Nếu response rất nhỏ, compression overhead có thể cao hơn lợi ích.

Đo **encoded/decoded bytes ở đúng boundaries**, TTFB, total time, CPU và error rates theo codec/version; đừng suy compression ratio chỉ từ `size_download` khi chưa hiểu auto decompression.

## 12. Quan sát HTTP/1.1, HTTP/2, HTTP/3 thực sự được dùng

### 12.1. HTTP/1.1

```bash
curl --http1.1 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'actual=%{http_version} http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

Một output như `actual=1.1` xác nhận **cURL đã dùng HTTP/1.1 trên transfer được quan sát**, không bảo đảm CDN tới origin cũng dùng HTTP/1.1.

### 12.2. HTTP/2

```bash
curl --http2 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'actual=%{http_version} http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--http2` cần cURL build có HTTP/2 support, và HTTPS thường dùng ALPN để thương lượng `h2`. Nếu actual là `1.1` hoặc cURL báo option unsupported, không được tự kết luận origin broken; kiểm tra binary, proxy, TLS ALPN, server và route.

### 12.3. HTTP/3

```bash
curl --http3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'actual=%{http_version} http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--http3` cần build hỗ trợ QUIC/HTTP/3, hạ tầng edge hỗ trợ và đường UDP phù hợp. Tùy phiên bản cURL, có thể thử HTTP/3 rồi fallback về phiên bản khác; `--http3-only` có semantics khác khi được hỗ trợ.

**Luôn xem actual version**, đừng coi flag `--http3` hoặc `Alt-Svc: h3=":443"` là bằng chứng request đã dùng HTTP/3.

### 12.4. So sánh actual protocol bằng một bảng

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request line trên wire | `GET /path HTTP/1.1` | Pseudo-headers | Pseudo-headers |
| Response status trên wire | `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| Headers | Textual fields | HPACK | QPACK |
| Body framing | Content-Length/chunked/close theo rules | DATA frames/streams | HTTP/3 frames/QUIC streams |
| Transport HTTPS | TCP/TLS | TCP/TLS | QUIC/TLS 1.3 |
| Client diagnostics | Status/framing/connection | Stream reset/GOAWAY | QUIC/H3 connection/stream errors |
| Content-Type/Encoding | HTTP semantics chung | Không đổi | Không đổi |

**HTTP version khác nhau không làm JSON thay đổi charset hay status semantics.** Một 404 vẫn là 404; một 200 vẫn có thể có body bị cắt sau headers.

### 12.5. Cùng URL qua nhiều HTTP versions

```text
curl --http2 -> CDN incoming h2
CDN -> gateway outgoing h1
gateway -> service outgoing h2
origin log says HTTP/2
```

Không mâu thuẫn. Phải ghi version theo **từng hop**, nơi TLS termination và request IDs. Cột `%{http_version}` chỉ phản ánh phía cURL, không đo trực tiếp kết nối CDN–origin.

### 12.6. HTTP/2 stream reset trước/sau headers

```text
Case A:
  h2 stream reset before :status
  No HTTP status known to client

Case B:
  :status 200 received
  Stream reset during DATA
  Body incomplete
```

Với Case A, không tự gán HTTP 500; với Case B, không tự khẳng định JSON hoàn chỉnh chỉ từ status 200. cURL có thể trả nonzero exit vì stream error, cần đối chiếu reset/GOAWAY và gateway/origin telemetry.

### 12.7. HTTP/3 QUIC failure khác HTTP 503

Nếu QUIC handshake thất bại trước response, chưa có `:status` nên **không có HTTP 503 từ origin được quan sát**. Nếu actual HTTP/3 response chứa `:status: 503`, đó là HTTP status đúng nghĩa. Ghi riêng transport error và HTTP result.

### 12.8. X-Forwarded-Proto không phải HTTP version

Header `X-Forwarded-Proto: https` thường mô tả **scheme** được quan sát ở một trust boundary, không phải version HTTP/1.1/2/3. Nó có thể do client tự gửi nếu gateway không strip/overwrite, nên không dùng như chứng cứ tin cậy về topology.

## 13. Quan sát DNS, kết nối, TLS và forward proxy

### 13.1. cURL exit code giúp khoanh lớp trước HTTP

| Exit code thường gặp | Ý nghĩa khái quát | Bằng chứng tiếp theo |
|---|---|---|
| `6` | Không phân giải được host | URL hostname, DNS resolver/answer, proxy selection |
| `7` | Kết nối tới host/port thất bại | IP/port, firewall, LB, proxy |
| `28` | Timeout | Pha DNS/connect/TLS/first byte/body, deadline |
| `35` | TLS/SSL connect error | Certificate/ALPN/TLS error category, proxy interception |
| `47` | Quá nhiều redirects | Redirect chain, Location, loop |
| `52` | Empty reply from server | Server/intermediary close, response headers absent |
| `56` | Lỗi receive network data | Reset, stream/peer close, proxy logs |
| `60` | Certificate authentication/verification problem | Chain/hostname/trust/time |
| `22` | HTTP error khi bật fail option | HTTP response code 4xx/5xx |

Mô tả là hướng phân loại cơ bản, không thay thế tài liệu của cURL version thực tế. **cURL exit code không phải HTTP status code**. Nếu cURL đã nhận response headers rồi lỗi ở body, có thể tồn tại HTTP status cùng exit nonzero.

### 13.2. Timeout khi DNS/connect không giống 504

```text
curl_exit=28
http_code=000
time_connect=0
```

Kết quả này gợi ý lỗi trước response, nhưng chỉ dựa vào một số `time_connect=0` vẫn chưa chứng minh chính xác pha nào. Cần stderr error type, actual proxy routing, resolver/connect telemetry.

Ngược lại:

```text
curl_exit=0
http_code=504
time_starttransfer=8.000
```

Đó là **HTTP 504 Gateway Timeout** đã nhận. Gateway có thể không nhận upstream kịp; origin có thể tiếp tục chạy sau khi gateway trả 504.

### 13.3. Không vô hiệu hóa TLS verification

**Không dùng:**

```bash
# CỐ Ý KHÔNG KHUYẾN NGHỊ
curl --insecure 'https://api.example.test/v1/health'
```

`--insecure`/`-k` bỏ một số xác minh certificate, có thể làm lộ Bearer token/cookie tới endpoint giả mạo. Nếu certificate error:

- Kiểm tra hostname và SNI.
- Certificate SAN/validity/chain.
- Hệ thống trust store/CA.
- Proxy TLS interception và corporate CA policy.
- Đồng bộ đồng hồ, môi trường và zone.

Sửa cấu hình trust/certificate theo chính sách bảo mật; không coi “bỏ validation thì chạy” là giải pháp.

### 13.4. Custom CA khi được tổ chức cung cấp

Trong môi trường sandbox/corporate có CA tin cậy theo chính sách:

```bash
curl --cacert /path/to/approved-ca.pem \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--cacert` chỉ định CA bundle theo TLS backend hỗ trợ. File CA được tổ chức phê duyệt phải là **certificate/trust material đúng**, không phải private key. Đừng tạo CA giả rồi import toàn máy để “hết lỗi”.

### 13.5. Ghi nhận TLS negotiation bằng verbose an toàn

```bash
curl --verbose --max-time 10 \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

Verbose có thể giúp thấy TLS backend, ALPN offerings/selection, certificate/connection metadata và protocol result. Nhưng **không có output format bất biến** giữa TLS backends/cURL versions. Không parse human-readable verbose output bằng regex như API được cam kết ổn định.

Nếu dùng credentials thật, không thu raw verbose. Dùng test endpoint và redaction.

### 13.6. Forward proxy khác reverse proxy

Một forward proxy có thể nhận:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

và trả:

```http
HTTP/1.1 200 Connection Established

```

Sau CONNECT, cURL có thể tạo TLS session tới origin trong tunnel. `200 Connection Established` là **status của proxy tunnel**, không phải status API GET.

Trong khi reverse proxy/CDN thường là endpoint mà client kết nối như origin URL. Nó có thể tạo 502/504 hoặc 403 trước khi request tới application server, nhưng client không cần cấu hình `--proxy` để gặp reverse proxy.

### 13.7. Theo dõi CONNECT status bằng http_connect

```bash
curl --proxy 'http://proxy.example.test:3128' \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{http_connect} api=%{http_code} total=%{time_total}\n' \
  --max-time 12 \
  'https://api.example.test/v1/health'
```

Trên các bản cURL hỗ trợ `http_connect`:

- `connect=200`: proxy chấp nhận tunnel, chưa chứng minh origin GET 200.
- `connect=407`: proxy yêu cầu authentication.
- `api=401` sau CONNECT 200: origin/gateway API yêu cầu credential.

Không trộn `Proxy-Authenticate` và `WWW-Authenticate`.

### 13.8. NO_PROXY và environment khác nhau

cURL có thể chịu ảnh hưởng bởi environment variables proxy như `HTTPS_PROXY`/`https_proxy`, `HTTP_PROXY`/`http_proxy`, `ALL_PROXY` và `NO_PROXY` tùy semantics/platform. Hai máy cùng gọi URL có thể đi qua các proxy khác nhau.

Khi lỗi chỉ xảy ra ở CI/container:

```text
Laptop: direct TLS to api.example.test
CI: HTTPS via corporate forward proxy

Symptoms:
  laptop GET -> 200
  CI CONNECT -> 407
```

Đây là proxy authentication/routing difference, không đủ bằng chứng nói origin Orders API sai. Không in proxy URL nếu có credential embedded; ghi host/port và policy identifiers an toàn.

### 13.9. --resolve để kiểm tra endpoint được cho phép

Trong một sandbox được kiểm soát:

```bash
curl --resolve 'api.example.test:443:192.0.2.10' \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--resolve` cung cấp mapping hostname:port → IP cho cURL, có thể giúp chẩn đoán khác biệt DNS/edge trong môi trường thử nghiệm. Địa chỉ `192.0.2.10` thuộc dải **TEST-NET-1 chỉ để minh họa**, không phải server thật. Nó không tự bỏ TLS hostname verification.

**Không dùng bypass DNS/edge/WAF trên production khi chưa được phép**; direct-to-origin có thể vi phạm network/security policy và tạo kết luận không đại diện đường đi user thực.

### 13.10. --connect-to cũng không phải chứng minh root cause

`--connect-to` có thể thay endpoint kết nối trong khi giữ semantics của URL theo option. Tùy mục đích, nó hữu ích để thử một endpoint đã phê duyệt, nhưng **không đồng nghĩa thay Host/SNI/authority tùy ý là an toàn**. Khi dùng trong sandbox phải ghi rõ actual destination, certificate/hostname behavior, proxy selection và vì sao phép thử khác đường production.

### 13.11. HTTP status 502/504 ở gateway và upstream evidence

```text
Client curl:
  HTTP 504
  time_starttransfer=8.0s

Gateway:
  upstream_timeout=8s

Origin:
  request handler completed after 10s
```

Với bằng chứng này có thể kết luận gateway timeout trước khi origin xong. Nếu request là POST payment, origin có thể đã commit — **không retry blind**; cần idempotency record hoặc status lookup.

## 14. Authorization, cookies và CORS khi chẩn đoán bằng cURL

### 14.1. Gửi Bearer token đúng chỗ

Trong sandbox có token được cấp cho API:

```bash
curl --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header 'Accept: application/json' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

Lệnh là ví dụ Bash. Dùng environment variable có thể giảm nhu cầu gõ literal token vào history, nhưng **expanded command-line arguments/process inspection, logs và crash reports vẫn là rủi ro**. Với production nên dùng credential provider/secret handling được tổ chức phê duyệt. Không chép lệnh sau khi biến đã expand vào ticket.

### 14.2. 401 với WWW-Authenticate

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

401 ở protected resource gắn với authentication challenge. Các lỗi có thể liên quan token hết hạn, signature/audience/issuer/purpose hoặc không có credential. **Không tự kết luận chính xác từ 401 nếu thiếu challenge và verifier logs**, không in raw token để “debug”.

### 14.3. 403 không có nghĩa token hết hạn

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Length: 0

```

Token có thể hợp lệ nhưng thiếu `orders:cancel` hoặc user không được phép truy cập tài nguyên. Có thể có 403 do WAF/edge policy, không phải authorization của app; xem response source và safe reason code.

### 14.4. Basic authentication minh họa

cURL có `--user` để tạo Basic auth tùy cơ chế/flags:

```bash
# Chỉ là placeholder, không chạy với password thật trong history.
curl --user 'demo-user:demo-password' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/basic-protected'
```

**Không đặt password thật vào command line** để thực hành. Basic credentials chỉ Base64-encode username/password trong HTTP representation, không encryption; phải dùng TLS và secret handling phù hợp. Một số cách truyền `--user` qua CLI/process list vẫn có nguy cơ lộ.

### 14.5. Cookie authentication khác Bearer

Cookie có thể được gửi bằng header hoặc cookie jar options, nhưng raw `Cookie` và `Set-Cookie` chứa session IDs phải được bảo vệ. **Không dump cookie jar ra ticket**, không commit vào Git.

Nếu API dựa trên cookie session và ghi dữ liệu, server cần CSRF controls thích hợp. cURL **không thực thi browser CSRF/CORS policy như browser**, nên một POST thành công từ cURL không chứng minh browser cross-origin request an toàn.

### 14.6. cURL không thực thi CORS

Một browser có thể báo “blocked by CORS” trong khi:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

trả 200. Không phải mâu thuẫn: CORS là browser-enforced policy, cURL không áp dụng chính sách đó.

Để điều tra, mô phỏng **một preflight tương ứng** trong sandbox:

```bash
curl --request OPTIONS \
  --header 'Origin: https://app.example.test' \
  --header 'Access-Control-Request-Method: GET' \
  --header 'Access-Control-Request-Headers: authorization' \
  --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://api.example.test/v1/orders/812'
```

Kết quả mong đợi tùy CORS policy, có thể là:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

**Lưu ý:** Lệnh cURL chỉ quan sát HTTP response của OPTIONS; nó không tái hiện toàn bộ browser CORS enforcement/cookie/credentials mode. Phải đối chiếu DevTools/Console của browser, actual GET có được gửi không và headers/cookies được expose thế nào.

### 14.7. Preflight 204 không cấp quyền nghiệp vụ

Nếu OPTIONS trả 204 với allow headers, đó chỉ là CORS response. GET/POST thật vẫn phải authentication/authorization/business validation. Không để origin controller bỏ kiểm tra quyền vì “CORS đã PASS”.

### 14.8. Không log raw security fields

Không chép nguyên:

```text
Authorization: Bearer <REAL_TOKEN>
Cookie: __Host-session=<SESSION_ID>
Set-Cookie: __Host-session=<SESSION_ID>; Secure; HttpOnly
Proxy-Authorization: Basic <SECRET>
```

Có thể ghi:

```json
{
  "route": "GET /v1/orders/{orderId}",
  "status": 401,
  "challengeScheme": "Bearer",
  "safeAuthReason": "invalid_token",
  "requestId": "req-2c91",
  "tokenValueCollected": false
}
```

Đây là event minh họa. Chỉ dùng safe reason codes từ authentication middleware/gateway tin cậy, không tự decode hoặc log credential.

## 15. Timeout, retry, rate limit và side effects

### 15.1. Connect timeout khác overall timeout

```bash
curl --connect-timeout 2 \
  --max-time 10 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  'https://api.example.test/v1/health'
```

Nếu mất hơn 2 giây để kết nối, connect timeout có thể xảy ra. Nếu đã kết nối nhưng server chờ lâu hoặc body transfer dài vượt 10 giây, overall max-time có thể kích hoạt. **Cùng exit code 28**, cần phân pha bằng timings và exception messages/logs.

### 15.2. --retry và phạm vi được phép

cURL có `--retry` cho một số tình huống được coi là transient theo cURL version/policy:

```bash
curl --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 10 \
  --silent --show-error \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

Lệnh trên chỉ minh họa một GET sandbox. Các flags `--retry-connrefused`, `--retry-all-errors` hoặc `--retry-max-time` thay đổi policy; **không bật `--retry-all-errors` cho POST payment/booking**.

**HTTP method safe/idempotent semantics vẫn cần API contract cụ thể**. GET có thể retry bounded khi read operation đúng thiết kế; POST side effects có thể xảy ra dù response thất bại.

### 15.3. Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

`Retry-After` có thể là **delay-seconds** hoặc **HTTP-date** theo HTTP grammar. Đọc đúng cú pháp, kết hợp với overall deadline và retry budget. Đừng đổi account/token để lách quota. Cũng không tự retry mọi `503` khi origin có thể đang overload và nhiều tầng cùng retry.

### 15.4. 504 không chứng minh POST chưa commit

```text
Client POST /v1/payments -> 504 after 8s
Origin may finish at 9s and commit.
```

Nếu user muốn “thử lại thanh toán”, cần **idempotency key và business operation status lookup** theo contract. Một key mới trong retry có thể tạo operation mới; không gọi POST cURL lặp tùy tiện chỉ vì thấy 504.

### 15.5. Stable Idempotency-Key theo API contract

Ví dụ minh họa request:

```http
POST /v1/sandbox/payments HTTP/1.1
Host: api.example.test
Idempotency-Key: "operation-812-demo-key"
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

Đây là **header theo contract ứng dụng/provider**, không phải mọi server hỗ trợ tự động. Muốn retry an toàn cần server dedupe atomic, bound key tới logical operation/payload/user, kiểm tra authorization và lưu/tra trạng thái transaction. cURL không tự bổ sung những bảo đảm này.

### 15.6. Tổng retries có thể nhân lên nhiều tầng

```text
Client SDK:      up to 3 attempts
API Gateway:     up to 3 attempts per client attempt
Downstream SDK:  up to 3 attempts per gateway attempt
Upper bound in an aligned scenario: 3 × 3 × 3 = 27 calls
```

27 là kịch bản biên khi mọi tầng dùng hết attempts, không phải số requests chắc chắn xảy ra. Thu **attempt count, retry reason, backoff, deadline, status sequence, idempotency key** thay vì chỉ nhìn request rate ở origin. Retry amplification có thể gây 429/503 dù số user không tăng.

### 15.7. Long-running streaming không phù hợp max-time quá ngắn

Một `text/event-stream` có thể được thiết kế mở nhiều phút/giờ. `--max-time 10` sẽ dừng transfer sau 10 giây, không chứng minh server lỗi nếu stream vẫn hoạt động đúng contract. Phân biệt connect timeout, idle timeout, expected stream duration, heartbeats và cancellation.

### 15.8. --limit-rate chỉ giới hạn tốc độ transfer của client

```bash
curl --limit-rate 100K \
  --output /dev/null \
  --max-time 15 \
  'https://files.example.test/v1/demo.bin'
```

Lệnh giới hạn download/transfer speed từ phía client theo cURL behavior. Nếu TTFB và total thay đổi, đó có thể là **do cURL throttling tự đặt**, không phải production network issue. Không dùng kết quả đo với rate limiting flag để kết luận throughput server tự nhiên.

### 15.9. Bảo vệ connection pool và body consumption

Khi cURL đọc response body vào `/dev/null`, transfer vẫn có thể tiêu thụ bytes theo pipeline để hoàn tất theo policy. Trong Java/SDK khác, phải đọc hết hoặc close/cancel stream đúng để giải phóng tài nguyên/flow-control. Không chỉ nhận headers rồi bỏ dangling streams trong một client load test.

## 16. Bảng chẩn đoán nhanh từ output cURL

### 16.1. Trước khi có HTTP response

| Output hoặc triệu chứng | Lớp nghi vấn đầu tiên | Bằng chứng thu tiếp | Điều chưa được chứng minh |
|---|---|---|---|
| `curl: (6) Could not resolve host` | DNS/hostname/proxy DNS | URL host, resolver, zone, proxy env | Origin trả 500 |
| `curl: (7) Failed to connect` | Connect/port/firewall/LB | IP/port, connect timing, listener/route | Token sai |
| `curl: (28) Operation timed out` | Deadline ở một trong nhiều pha | Mốc DNS/connect/TLS/TTFB/body, request ID | HTTP 504 nhất định được nhận |
| `curl: (35) SSL connect error` | TLS/ALPN/peer | TLS error category, SNI, supported versions | JSON parser lỗi |
| `curl: (60) certificate problem` | Trust/PKI/hostname | Certificate SAN/chain, clock, approved CA | Có thể tắt verification an toàn |
| `HTTP=000` | cURL không có valid final HTTP response code | cURL exit/status, stderr, phase | Server gửi HTTP 000 |
| CONNECT `407` | Proxy auth | Proxy-Authenticate, proxy account policy | Origin Bearer token hết hạn |
| QUIC handshake fail | HTTP/3/QUIC/UDP/TLS | Actual protocol, QUIC errors, fallback path | Origin trả HTTP 503 |
| H2 stream reset trước headers | H2 stream/intermediary | RST_STREAM code, GOAWAY, gateway logs | Có HTTP status 500 |

**Cách diễn giải:** nếu cURL báo exit 28, đừng ghi trong incident là “server returned 504” nếu `%{http_code}` không cho thấy 504. Một **HTTP 504** khác một **client timeout**.

### 16.2. Có HTTP 3xx/4xx

| Output | Lớp nghi vấn | Bằng chứng nên xem |
|---|---|---|
| `301/302/307/308` | Redirect/origin/gateway | Location, method, host/scheme, chain, auth forwarding |
| `401` | Authentication | WWW-Authenticate, safe validator reason, issuer/audience |
| `403` | Authorization/WAF/policy | Response emitter, rule decision, tenant/owner scope an toàn |
| `404` | Routing/not found/masked privacy | Actual route, resource visibility; không lộ owner |
| `405` | Method contract | Method và Allow |
| `406` | Content negotiation | Accept, supported representations |
| `407` | Forward proxy authentication | Proxy-Authenticate và CONNECT |
| `408` | Server timeout receiving request | Request upload timing, framing, read deadline |
| `409` | Business state | Version/state transition/reason code |
| `412` | Preconditions | If-Match/ETag, resource version |
| `413` | Content/body size policy | Upload bytes, ingress limits |
| `415` | Media type/content coding | Content-Type/Content-Encoding |
| `416` | Range | Range/Content-Range/current length |
| `421` | Misdirected Request | Host/:authority, SNI, connection reuse |
| `422` | Semantic validation | Field/business rules |
| `425` | Early data/replay protection | TLS early data, method/replay policy |
| `428` | Precondition policy | Required If-Match/If-Unmodified-Since |
| `429` | Throttling/rate limit | Retry-After, attempts, quota key an toàn |
| `431` | Headers quá lớn | Header counts/sizes, cookies/token bloat (không raw values) |

**Không dùng HTTP status làm chứng cứ độc lập xác định response emitter.** Một `403` có thể do WAF, origin auth policy hoặc proxy policy. Tham chiếu trusted logs và request ID.

### 16.3. HTTP 5xx và trạng thái intermediaries

| Status/triệu chứng | Giả thuyết đáng ưu tiên | Bằng chứng |
|---|---|---|
| `500 Internal Server Error` | Exception app/framework/dependency | Safe exception category, origin span, request ID |
| `501 Not Implemented` | Server không hỗ trợ functionality | Method/protocol capability |
| `502 Bad Gateway` | Gateway không nhận upstream response hợp lệ | Upstream connect/reset/parser errors |
| `503 Service Unavailable` | Overload, maintenance, admission control, dependency | Retry-After, pool/queue/circuit breaker |
| `504 Gateway Timeout` | Gateway chờ upstream quá deadline | Gateway timeout, origin completion, dependency spans |
| Non-standard `499` trong proxy log | Proxy/vendor convention thường liên quan client close | Vendor semantics, client timeout/cancel |
| Vendor `52x` | Provider-specific error | Vendor documentation và edge diagnostics |

Các mã vendor không có semantics chung của RFC 9110; không mô tả là status origin đã phát nếu chúng chỉ ở gateway log.

### 16.4. HTTP 2xx nhưng ứng dụng vẫn lỗi

| Triệu chứng | Giả thuyết | Bằng chứng |
|---|---|---|
| `200` + JSON parse EOF | Body bị cắt, invalid JSON hoặc codec sai | Content-Length, Content-Encoding, bytes, stream completion |
| `200` + HTML login page | Followed redirect/SSO/cookie session | Final Content-Type, redirect chain, auth flow |
| `200` + business `PENDING` | Workflow còn chạy | Job/business status endpoint |
| `201` + Location | Resource được tạo | Location đã lọc, auth/permissions cho GET tiếp |
| `202` + job QUEUED | Async accepted | Job/queue state; chưa khẳng định done |
| `204` + client parse JSON | Client hiểu sai bodyless status | Status trước parse |
| `206` + file corrupt khi resume | Range/coding/validator mismatch | Content-Range, ETag, stored bytes |
| `304` + no JSON body | Đúng HTTP revalidation semantics | Stored representation, ETag/cache key |
| HEAD `200` + no body | Đúng HTTP HEAD semantics | Method và headers |
| `200` + data stale | Cache/replica/client state | Age/Cache-Control/ETag, cache hit, origin version |

### 16.5. Timing triage

| Dữ liệu cURL | Giả thuyết | Bằng chứng phân biệt |
|---|---|---|
| time_namelookup rất cao | DNS/resolver | DNS answer/zone/proxy selection |
| time_connect cao | TCP route/target | IP/port/firewall/LB metrics |
| time_appconnect cao | TLS/proxy handshake | SNI/ALPN/certificate/proxy logs |
| time_starttransfer cao | Request/upload, gateway queue, origin/dependency wait | Gateway ingress/upstream spans và request body size |
| time_total cao nhưng TTFB thấp | Body transfer/streaming/backpressure | Bytes, encoded/decoded size, stream status |
| only p99 cao, sample cURL nhanh | Tail issues/zone/route/version | Histograms, traces lỗi, controlled samples |
| time_redirect lớn | Redirect chain overhead | Number of hops, sanitized Location, DNS/TLS per origin |
| time_appconnect=0 trên reused connection | Không mở TLS handshake mới | Connection reuse metadata; không tự nói plaintext |

### 16.6. Ranh giới của bảng triage

Mỗi dòng là **giả thuyết để kiểm tra**, không phải kết luận. Nếu `TTFB=8s`, phần lớn delay có thể ở CDN queue hoặc upstream chứ không nhất thiết database. Nếu `200` với JSON lỗi, có thể client đã nhận body HTML sau redirect. Cần **trước–sau, request ID, headers, status và scope ảnh hưởng**.

## 17. Runbook thu thập bằng chứng với cURL

### Bước 1 — Xác định một request mẫu an toàn

Chọn sandbox GET/HEAD hoặc endpoint không thay đổi dữ liệu được cho phép:

```text
Environment: staging
Method: GET
Route: /v1/orders/{orderId}
Origin: https://api.example.test
Time (UTC): 2026-11-29T10:00:00Z
User impact: only order summary retrieval
Request ID: req-2c91, nếu đã có
```

Không ghi full URL/query chứa token hoặc order ID thật trong ticket nếu không cần.

### Bước 2 — Kiểm tra cURL version và proxy environment

```bash
curl --version
```

Ghi binary version/features, OS/shell, HTTP2/3 codec support và proxy selector theo dữ liệu được phép. Không dump environment variables chứa proxy password, API key, client secret.

### Bước 3 — Chạy phép đo status và timing không in body

```bash
curl --connect-timeout 3 --max-time 12 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} version=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/v1/health'
```

Ghi exit code riêng ngay sau lệnh. Nếu không có response, ưu tiên DNS/connect/TLS/proxy theo error category.

### Bước 4 — Chỉ khi cần mới xem headers

```bash
curl --dump-header - \
  --output /dev/null \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

Chỉ chép **allowlisted headers**: status, Content-Type/Encoding/Length (không cần raw values khi nhạy cảm), Location đã lọc, Cache-Control/Age/ETag, Retry-After và request ID đã validate.

### Bước 5 — Tách redirect/authorization/cache

Nếu nhận 301/302:

- Đọc hop đầu và Location.
- Nếu cần, bật `--location --max-redirs 5` trên sandbox.
- Quan sát method, status/content type và origin cuối.

Nếu nhận 401/403:

- Kiểm tra challenge/policy reason code an toàn.
- Không paste token vào verbose/ticket.

Nếu nhận 304/200 cũ:

- Kiểm tra validators, `Vary`, cache status, origin version.

### Bước 6 — Tách protocol và content coding

Khi lỗi chỉ xảy ra ở một client:

```text
Try safely:
  curl --http1.1 vs curl --http2
  (curl --http3 only when supported)
  Accept-Encoding identity vs --compressed

Record:
  actual version
  actual response Content-Encoding
  status and final origin
  transfer completion
```

Không xem một phép so sánh h1/h2 với khác cache path là bằng chứng codec bug chắc chắn. Giữ payload, status, auth state và network path càng tương đồng càng tốt.

### Bước 7 — Đối chiếu gateway, origin và downstream

Từ request ID/time/route:

- Gateway: ingress status, upstream status/duration/attempts, response source.
- Origin: handler log, safe exception/business code, response completion.
- Downstream: DB pool/slow query/circuit breaker, queue.
- Client: actual status/exit code, headers, bytes/timings.

Không tự nói “origin không nhận request” chỉ vì thiếu trace — có thể sampling/propagation/log ingestion gaps.

### Bước 8 — Viết kết luận theo mức bằng chứng

```text
Observed:
  GET /v1/health from sandbox
  curl_exit=0; HTTP=504; total=8.1s

Supporting evidence:
  Gateway requestId req-2c91
  upstream deadline 8s reached

Unknown:
  Whether origin handler completed afterwards

Next action:
  Correlate origin trace/DB spans, compare deadline settings
  Do not retry POST payment based on this GET sample
```

Đừng báo “database down” khi mới đo gateway 504. Một kết luận chưa đủ dữ liệu vẫn có giá trị nếu nêu đúng **đã thấy gì, chưa thấy gì, kiểm tra tiếp ở đâu**.

### Bước 9 — Kiểm chứng sau thay đổi

Sau khi sửa, kiểm tra trên:

- Cùng method/route và một sample lỗi cũ có kiểm soát.
- Client/cURL versions khác nhau.
- HTTP/1.1, HTTP/2 và HTTP/3 khi có hỗ trợ/ý nghĩa.
- Cache hit/miss và redirects.
- 401/403/409/415/429 cases ở môi trường test.
- Body completion và content negotiation.
- Error rate/p95/p99 và attempt counts theo metrics.

**Một cURL sample 200 không chứng minh toàn bộ incident đã khắc phục**, đặc biệt khi lỗi chỉ ở một zone/tenant/client hoặc ở tail latency.

## 18. Mười ca điều tra tích hợp bằng cURL

### Ca 1 — API trả 200 nhưng trình duyệt báo lỗi

**Quan sát:**

```text
curl GET -> HTTP 200, JSON body
Browser fetch -> TypeError: Failed to fetch
Browser Network: OPTIONS preflight 401
```

**Giả thuyết đúng hướng:** browser CORS preflight bị chặn trước actual GET. cURL không thực thi CORS. **Bằng chứng:** OPTIONS status/allow headers, Origin, actual GET có được gửi không, gateway policies.

**Không nên làm:** refresh Bearer token của GET hoặc đổi JSON serializer trước khi kiểm tra preflight.

### Ca 2 — HTTP 200 nhưng SDK báo Unexpected end of JSON

```text
HTTP headers received: 200
Content-Length: 10000
Downloaded: 1200 bytes
curl exit: transfer/receive error
```

**Giả thuyết:** body bị cắt do connection/stream close trước khi nhận đủ. **Bằng chứng:** declared/received bytes, origin flush, gateway reset/timeout, Content-Encoding.

**Không nên làm:** khẳng định JSON schema sai chỉ từ message của parser.

### Ca 3 — 200 là trang login, không phải API JSON

```text
GET /v1/orders/812 -> 302 /login
-L followed -> final 200 text/html
Client JSON parser fails
```

**Giả thuyết:** session/login redirect. **Bằng chứng:** Location từng hop, final Content-Type, cookie presence an toàn, redirect count.

**Không nên làm:** coi final 200 là order success.

### Ca 4 — curl exit 28 và HTTP=000

```text
curl exit: 28
http_code: 000
time_connect: unknown or not completed
```

**Giả thuyết:** transport deadline, có thể DNS/connect/TLS/request wait. **Bằng chứng:** phase timings, DNS/proxy selection, stderr và gateway ingress logs.

**Không nên làm:** viết “server returned HTTP 504” khi không có HTTP response đó.

### Ca 5 — Proxy 407 nhưng origin health check vẫn tốt

```text
curl via corporate proxy: CONNECT -> 407
Direct sandbox network: GET -> 200
```

**Giả thuyết:** proxy authentication/routing policy. **Bằng chứng:** proxy hostname/port, Proxy-Authenticate scheme, egress account status.

**Không nên làm:** đưa API Bearer token vào Proxy-Authorization.

### Ca 6 — CDN trả dữ liệu cũ

```text
Client response: 200, Age 55, ETag "v7"
Origin latest representation: ETag "v8"
Cache hit observed at edge
```

**Giả thuyết:** cache freshness/invalidation/variant selection. **Bằng chứng:** Cache-Control/Vary/cache key, origin version, edge logs.

**Không nên làm:** quy lỗi database transaction khi origin đã có v8.

### Ca 7 — HTTP/2 yêu cầu nhưng actual 1.1

```text
curl --http2 ...
write-out actual=1.1
Corporate proxy selected
```

**Giả thuyết:** negotiation/fallback/proxy path. **Bằng chứng:** `curl --version`, ALPN, proxy config, actual response version.

**Không nên làm:** kết luận attack/downgrade mà chưa có chứng cứ.

### Ca 8 — 429 tăng do retry amplification

```text
User traffic stable
Client release adds --retry-all-errors to POSTs
Gateway requests per operation triple
429 rises
```

**Giả thuyết:** retries khuếch đại tải; POST có nguy cơ duplicate side effects. **Bằng chứng:** attempts per operation, idempotency keys, Retry-After, rate-limit logs.

**Không nên làm:** xoay API keys để vượt quota hoặc tăng retry hơn nữa.

### Ca 9 — 504 của gateway nhưng origin commit

```text
Client POST payment -> HTTP 504 at 8s
Origin transaction commits at 9s
Client wants to POST again
```

**Giả thuyết được xác nhận bởi dữ liệu ca:** gateway deadline ngắn hơn origin work, business outcome **đã commit** dù client nhận 504.

**Hành động:** reconciliation/status lookup, stable idempotency key theo contract; không tự gửi lại POST với key mới.

### Ca 10 — Gzip chỉ lỗi ở một client

```text
Browser GET -> Content-Encoding br, parsed JSON OK
Java GET -> Content-Encoding br, JSON parser sees binary
curl --compressed GET -> readable body
```

**Giả thuyết:** browser/cURL có auto-decompression mà Java path chưa có decoder tương ứng; cũng có thể các clients nhận variants/caches khác nhau.

**Bằng chứng:** actual Accept-Encoding/Content-Encoding per client, SDK decoder config, compressed/decoded bytes, cache status, stream completion.

**Không nên làm:** tắt TLS, thay JSON schema hoặc mặc định server sai khi chưa xác minh decoding boundary.

## 19. Bài tập thực hành có đáp án: đọc đúng cURL và HTTP

Mỗi bài yêu cầu mô tả **đã biết**, **chưa biết**, và **lệnh hoặc dữ liệu cần thu thêm**. Các lệnh/URL ví dụ chỉ dùng cho sandbox; không thực hiện request thay đổi dữ liệu ngoài phạm vi được phép.

### A — Xem HTTP status mà không in body

**Yêu cầu:** Với `GET https://api.example.test/v1/health`, viết lệnh cURL in status và bỏ body.

### B — HEAD hay GET?

```bash
curl -I 'https://api.example.test/v1/orders/812'
```

**Hỏi:** Lệnh này có gửi GET rồi bỏ body không? Nếu server trả 405 có chứng minh GET cũng 405 không?

### C — Headers của GET

**Yêu cầu:** Muốn xem response headers của **GET**, không in body, có thể dùng tổ hợp nào thay vì `-I`?

### D — Status và exit code

```text
http_code=404
curl_exit=0
```

**Hỏi:** Có mâu thuẫn không? Làm thế nào để script coi HTTP 4xx/5xx là nonzero exit?

### E — HTTP=000 và exit 6

```text
http_code=000
curl_exit=6
```

**Hỏi:** Server có trả HTTP 000 không? Cần kiểm tra lớp nào?

### F — HTTP=000 và exit 28

```text
http_code=000
curl_exit=28
time_total=10.000
```

**Hỏi:** Có thể kết luận HTTP 504 chưa?

### G — 200 sau fail-with-body?

```bash
curl --fail-with-body \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

**Hỏi:** Option nào quyết định exit code khi HTTP >= 400? Có nhất thiết in body lỗi không?

### H — -v có an toàn?

**Tình huống:** Support yêu cầu gửi raw `curl -v` output kèm Bearer token thật.

**Hỏi:** Có nên làm không? Thu gì thay thế?

### I — Accept vs Content-Type

```http
GET /orders/812 HTTP/1.1
Accept: application/json

HTTP/1.1 403 Forbidden
Content-Type: text/html
```

**Hỏi:** Có nên parse body như JSON chỉ vì Accept?

### J — 204 No Content

```text
POST /orders/812/cancel -> 204
Client calls JSON parser and reports EOF.
```

**Hỏi:** Lỗi ở phía HTTP server hay client response handling?

### K — 304 Not Modified

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
```

**Hỏi:** cURL có phải hiển thị JSON body không?

### L — 100 Continue rồi 201

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Location: /orders/813
```

**Hỏi:** Response nào là final?

### M — Redirect 301

```text
GET old.example.test -> 301 api.example.test
```

**Yêu cầu:** Lệnh nào xem status **đầu tiên**? Lệnh nào follow và giới hạn redirects?

### N — Final 200 HTML login

```text
Initial API request: 302 /login
Final after -L: 200 text/html
```

**Hỏi:** Có thể kết luận API trả JSON thành công không?

### O — Method sau redirect

**Tình huống:** POST tạo payment nhận 307 tới một host khác.

**Hỏi:** Có nên tự động follow và chuyển body/token không? Vì sao?

### P — Gửi JSON body

**Yêu cầu:** Khi dùng `--data '{"x":1}'`, cần đặt header nào để API hiểu JSON?

### Q — --json có trên mọi cURL không?

**Hỏi:** Muốn dùng `curl --json` thì cần kiểm tra gì trước?

### R — GET query tiếng Việt

**Yêu cầu:** Gọi route search với `q=Xin chào` mà không tự nối ký tự UTF-8/thô vào URL, dùng options nào?

### S — Content-Length của tiếng Việt

**Tình huống:** Server gửi UTF-8 `Xin chào`.

**Hỏi:** Body dài bao nhiêu bytes và có thể lấy Java String.length() làm Content-Length không?

### T — Gzip response

```text
Content-Encoding: gzip
Body looks binary when printed.
```

**Hỏi:** Nên dùng option nào để cURL yêu cầu coding được hỗ trợ và tự decompress?

### U — -H Accept-Encoding khác --compressed

**Hỏi:** Nếu chỉ thêm `-H 'Accept-Encoding: gzip'`, có chắc cURL tự decompress body không?

### V — time_starttransfer rất cao

```text
dns=0.010
connect=0.045
tls=0.120
ttfb=5.000
total=5.050
```

**Hỏi:** Có thể quy database chậm từ các số này không? Bằng chứng cần thêm?

### W — time_total cao, TTFB thấp

```text
ttfb=0.050
total=20.000
Content-Type: text/event-stream
```

**Hỏi:** Có thể đây là hành vi bình thường không?

### X — time_appconnect bằng 0

**Tình huống:** Một GET trên connection reuse báo `time_appconnect=0`.

**Hỏi:** Có chứng minh request không dùng TLS không?

### Y — DNS vs connect timeout

**Yêu cầu:** Phân biệt exit 6 (DNS) với exit 7 (connect) bằng hai loại bằng chứng.

### Z — TLS certificate error

```text
curl_exit=60
Certificate hostname mismatch.
```

**Hỏi:** Có nên dùng `-k`/`--insecure` như giải pháp không?

### AA — Proxy CONNECT 407

```text
http_connect=407
http_code=000
```

**Hỏi:** Lớp nào cần điều tra? Có nên refresh origin Bearer token không?

### AB — CONNECT 200, API 401

```text
http_connect=200
http_code=401
```

**Hỏi:** 200 và 401 có mâu thuẫn không?

### AC — HTTP/2 preference

```text
curl --http2
http_version=1.1
```

**Hỏi:** Flag hay kết quả đo nào là bằng chứng actual protocol?

### AD — HTTP/3 Alt-Svc

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"
```

**Hỏi:** Response hiện tại đã dùng HTTP/3 chưa?

### AE — DevTools h3, origin log h1

**Hỏi:** Có mâu thuẫn không, và cần đo versions ở đâu?

### AF — HTTP/2 RST_STREAM sau 200

```text
:status=200
Received DATA=1000 bytes
RST_STREAM before END_STREAM
```

**Hỏi:** Ghi body completed=true được không?

### AG — HTTP/3 QUIC handshake failure

**Hỏi:** Có thể dùng HTTP 503 làm status của failure khi chưa nhận `:status` không?

### AH — Cache Age và ETag

```http
HTTP/1.1 200 OK
Age: 55
ETag: "catalog-v7"
```

**Hỏi:** Có thể kết luận origin vừa trả v7 không?

### AI — Cache trả gzip sai variant

**Tình huống:** Client chỉ chấp nhận identity, CDN trả gzip bytes.

**Hỏi:** Cần xem request/response headers và cache configuration nào?

### AJ — Range

```http
Range: bytes=0-999
```

**Hỏi:** Status/headers nào phản ánh range thành công? Nếu out of range có thể nhận mã nào?

### AK — 405 Method Not Allowed

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
```

**Hỏi:** `Allow` có cấp quyền GET cho mọi user không?

### AL — 429 Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

**Hỏi:** Có nên đổi token và gọi lại ngay để vượt giới hạn không?

### AM — 504 payment

**Tình huống:** Client POST payment nhận 504, origin có thể đã commit.

**Hỏi:** Có được thử lại bằng key mới vô điều kiện không?

### AN — CORS preflight và curl

**Tình huống:** cURL GET 200, browser OPTIONS 401 và không gửi GET.

**Hỏi:** Có kết luận GET của browser đã bị origin API từ chối không?

### AO — HAR và credential

**Tình huống:** Người hỗ trợ muốn raw HAR/cURL verbose của request có session cookie.

**Hỏi:** Có thể chia sẻ ngay không? Chỉ nên giữ các trường nào?

### AP — một lần curl 50 ms

**Tình huống:** Một cURL GET trả 200 trong 50 ms, production p99 vẫn 8 giây.

**Hỏi:** Điều gì còn thiếu để bác bỏ incident latency?

### AQ — 202 Accepted

```http
HTTP/1.1 202 Accepted
Location: /jobs/42

{"state":"QUEUED"}
```

**Hỏi:** Có thể kết luận job đã hoàn thành không?

### AR — cURL exit 0, business code lỗi

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"ORDER_STATE_CONFLICT"}
```

**Hỏi:** Nên phân biệt những lớp nào?

### AS — Request ID thiếu ở origin log

**Tình huống:** Gateway có request ID và 502, origin tìm không thấy trace.

**Hỏi:** Có thể chắc chắn request chưa tới origin không?

### AT — Header Content-Encoding và nén hai lần

**Tình huống:** cURL tự decompress response, script lại gọi gzip decoder.

**Hỏi:** Có thể xảy ra lỗi gì? Cần kiểm tra thông tin nào?

### Đáp án và giải thích

1. **A:** `curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' 'https://api.example.test/v1/health'`. Không in body; vẫn gửi GET.
2. **B:** `-I` gửi **HEAD**, không phải GET rồi bỏ body. HEAD 405 không tự chứng minh GET 405; thử GET an toàn với `-D - -o /dev/null`.
3. **C:** Dùng `curl --dump-header - --output /dev/null URL`. Nó gửi GET và hiển thị response headers, không in body.
4. **D:** Không mâu thuẫn. cURL mặc định có thể exit 0 khi nhận HTTP 404. Dùng `--fail`/`--fail-with-body` theo phiên bản và vẫn giữ HTTP status riêng.
5. **E:** 000 không phải HTTP status. Exit 6 thường là DNS resolution failure; kiểm tra hostname, resolver, proxy selection và môi trường.
6. **F:** Không. Exit 28 là timeout do cURL; nếu không thấy status 504, không ghi “gateway returned 504”. Xác định pha DNS/connect/TLS/TTFB/body.
7. **G:** `--fail-with-body` yêu cầu nonzero exit khi HTTP error; `--output /dev/null` vẫn bỏ body khỏi màn hình. Option được hỗ trợ từ cURL 7.76.0.
8. **H:** Không. Verbose có thể lộ token, cookies, signed URLs. Dùng sandbox token, safe HTTP status, request ID, headers allowlist và metadata ở gateway.
9. **I:** Không. `Accept` của request không bảo đảm Content-Type cuối là JSON; 403 HTML có thể do gateway/WAF. Xem response source và content type.
10. **J:** 204 theo HTTP không có response content; client không nên parse JSON body. Lỗi có thể nằm ở client response handling.
11. **K:** Không. 304 không có body; cần stored representation hợp lệ theo cache revalidation rules.
12. **L:** 201 Created là final response; 100 Continue chỉ informational. Không coi 100 là kết quả tạo order.
13. **M:** Không `-L` để xem hop đầu, ví dụ `curl -o /dev/null -w '%{http_code}\n' URL`. Follow có giới hạn: `curl -L --max-redirs 5 ...`.
14. **N:** Không. Final 200 là trang login HTML. Xem redirect chain, Content-Type, session/cookie policy, không parse như order JSON.
15. **O:** Không tự follow POST 307. 307 giữ method/body, có nguy cơ replay side effect và chuyển credential tới origin khác; kiểm tra audience/idempotency/policy.
16. **P:** `Content-Type: application/json`; có thể kèm `Accept: application/json`. `--data` tự chọn POST khi không override nhưng mặc định media type thường là form-urlencoded.
17. **Q:** Kiểm tra `curl --version`; `--json` xuất hiện từ cURL 7.82.0. Không coi option này tự xác thực JSON schema.
18. **R:** `curl --get --data-urlencode 'q=Xin chào' 'https://api.example.test/v1/search'`. Không đưa token trong query.
19. **S:** `Xin chào` là 9 UTF-8 bytes, không phải 8 UTF-16 units; HTTP length phải theo bytes sau các codings phù hợp.
20. **T:** `--compressed` để cURL quảng bá coding được hỗ trợ và tự giải nén response được chọn; vẫn kiểm tra headers và build capabilities.
21. **U:** Không chắc. Header thủ công khác việc bật cURL auto-decompression. Xác định body bytes sau HTTP stack và decoder config.
22. **V:** Chưa thể quy database chậm. TTFB gồm kết nối, upload, gateway queue và origin/dependencies. Cần gateway/origin spans, request IDs, network/proxy timings.
23. **W:** Có thể. `text/event-stream` thường mở lâu có chủ đích; tổng thời gian lớn có thể là lifecycle stream. Xem heartbeat/contract/cancel policy.
24. **X:** Không. Connection reuse có thể không làm TLS handshake mới nên time_appconnect 0 không chứng minh plaintext.
25. **Y:** Exit 6: resolver/hostname/DNS result. Exit 7: connect tới IP/port/proxy/firewall/LB. Thu phase, environment và routing.
26. **Z:** Không. Cần sửa certificate SAN/chain/trust/SNI/clock hoặc cấu hình proxy được phép, không bỏ TLS verification.
27. **AA:** CONNECT 407 thuộc forward proxy authentication. Kiểm tra Proxy-Authenticate và proxy account/config, không refresh origin Bearer token.
28. **AB:** Không mâu thuẫn: proxy đã mở tunnel, origin/protected API trả 401 yêu cầu credential theo WWW-Authenticate.
29. **AC:** `--http2` là yêu cầu/preference; `%{http_version}=1.1` là actual version cURL quan sát. Xem ALPN/proxy/server/build support.
30. **AD:** Chưa. HTTP/1.1 status line xác nhận response ấy ở h1; Alt-Svc chỉ quảng bá khả năng HTTP/3 cho request phù hợp.
31. **AE:** Có thể hoàn toàn hợp lệ. Đo client–CDN, CDN–gateway và gateway–origin bằng per-hop logs/trace IDs.
32. **AF:** Không. Headers đã đến nhưng body chưa hoàn tất; ghi response status 200 và bodyCompleted=false, RST_STREAM reason.
33. **AG:** Không. QUIC handshake failure trước HTTP response không có status `:status: 503`, nên không bịa HTTP 503.
34. **AH:** Không. Edge/cache có thể trả bản v7. Cần Age/Cache-Control/cache-status, origin version và ETag/validators.
35. **AI:** So `Accept-Encoding` request, `Content-Encoding` response, `Vary: Accept-Encoding`, ETag/cache key/hit và CDN transform config.
36. **AJ:** Khi range hợp lệ có thể là 206 và `Content-Range: bytes 0-999/total`; không thỏa có thể 416.
37. **AK:** Không. `Allow` liệt kê methods resource hỗ trợ, không cấp permission user; authentication/authorization vẫn cần.
38. **AL:** Không. 429 là rate-limit; áp Retry-After/deadline/budget, không xoay credential để lách quota.
39. **AM:** Không. POST trước có thể đã commit; cần idempotency stable key/status lookup/reconciliation theo contract trước retry.
40. **AN:** Không. Browser OPTIONS preflight 401 có thể chặn actual GET; cURL không thực thi CORS policy.
41. **AO:** Không chia sẻ raw HAR/verbose khi có cookies/token. Thu route template, timestamp, request ID, status, safe challenge, content type, timing, actual version; redact PII.
42. **AP:** Một mẫu không phản ánh p99; cần histograms theo route/zone/version, load/time window, errors, attempts và traces của slow requests.
43. **AQ:** Chưa. 202 nghĩa accepted, job QUEUED; cần job status/queue/worker evidence, không coi workflow đã hoàn tất.
44. **AR:** Phân biệt cURL transfer exit 0, HTTP 200 và business error JSON. Với API, contract chọn status/body phải được diễn giải riêng.
45. **AS:** Chưa. Trace sampling, propagation lỗi, ingress mismatch hoặc logs trễ có thể khiến không thấy; đối chiếu gateway upstream failure phase và metrics.
46. **AT:** Có thể báo `Not in GZIP format` hoặc decoder error vì double-decompression. Kiểm tra Content-Encoding và vị trí SDK auto-decompress so với application decoder.

## 20. Checklist dùng cURL để chẩn đoán HTTP an toàn

### 20.1. Chuẩn bị và quyền truy cập

1. **Xác nhận URL/endpoint và môi trường được phép gọi.**
2. **Không thực hành POST/PATCH/DELETE trên production nếu chưa được cho phép.**
3. **Kiểm tra cURL version và features** trước khi dùng các options mới.
4. **Phân biệt Bash/Zsh, PowerShell và curl.exe** khi copy lệnh.
5. **Đặt URL trong quotes** để shell không xử lý ký tự đặc biệt ngoài ý muốn.
6. **Không đưa credential, callback code hoặc signed token vào URL/query.**
7. **Thiết lập connect timeout và overall max time hợp lý.**
8. **Đặt request budget/rate-limit cho mọi phép thử lặp.**

### 20.2. HTTP status và cURL exit code

9. **Dùng `-w '%{http_code}'` để đọc HTTP status** khi có response.
10. **Không coi `HTTP=000` là HTTP status do server gửi.**
11. **Đọc cURL exit code riêng**, nhất là DNS/connect/TLS/timeout.
12. **Không dùng exit 0 làm bằng chứng HTTP 2xx.**
13. **Hiểu `--fail`/`--fail-with-body`** và phiên bản hỗ trợ.
14. **Tách 401/403/404 khỏi 409/412/415/422 và 429.**
15. **Tách client timeout khỏi HTTP 504 của gateway.**
16. **Tách HTTP status khỏi business status trong JSON.**
17. **Không coi status 200 chứng minh response body hoàn chỉnh.**
18. **Xác định response emitter** bằng gateway/origin logs khi cần.

### 20.3. Các trường và body

19. **Dùng `-i` cho GET response headers + body**, chỉ với dữ liệu test không nhạy cảm.
20. **Dùng `-I` cho HEAD**, không coi nó là GET headers mặc định.
21. **Dùng `-D - -o /dev/null` để xem headers của GET** và bỏ body.
22. **Không copy raw `-v`/`--trace` output** khi có token/cookie.
23. **Kiểm tra Content-Type trước khi parse JSON.**
24. **Kiểm tra Content-Encoding và auto-decompression** trước khi xử lý bytes.
25. **Không gán charset/JSON parser lỗi nếu body đã bị cắt.**
26. **Đọc Content-Length như bytes, không số ký tự.**
27. **Đối với HEAD/204/304, không mong response content.**
28. **Dùng `--output /dev/null` làm mặc định khi chỉ cần metadata.**
29. **Không lưu response private dưới dạng file log/báo cáo công khai.**
30. **Đọc final headers và informational/redirect header blocks riêng.**

### 20.4. Thời gian và transfer

31. **Đo time_namelookup, time_connect, time_appconnect.**
32. **Đo time_pretransfer, time_starttransfer và time_total.**
33. **Hiểu time_* thường là mốc tích lũy**, không cộng bừa các mốc.
34. **Không quy toàn bộ TTFB cho database** khi thiếu server traces.
35. **Phân biệt TTFB cao với body download chậm.**
36. **Phân biệt streaming lâu đúng contract với timeout thực.**
37. **Nhận biết connection reuse** có thể bỏ qua DNS/TLS handshake mới.
38. **Đo redirect count/time và actual final URL có kiểm soát.**
39. **Không lấy một cURL sample làm production p99.**
40. **Gắn UTC timestamp/request ID và phân vùng theo route/zone/version.**

### 20.5. Request và negotiation

41. **Dùng GET mặc định khi đang đo endpoint đọc.**
42. **Dùng `-H` để gửi Accept/Content-Type đúng contract.**
43. **Dùng `--get --data-urlencode` cho query cần encode.**
44. **Không dùng `-X HEAD` thay cho `-I`.**
45. **Với JSON POST, đặt Content-Type: application/json.**
46. **Biết `--json` là tùy chọn có yêu cầu phiên bản.**
47. **Với multipart, để cURL quản lý boundary.**
48. **Phân biệt Accept với Content-Type và Accept-Encoding.**
49. **Không mặc định `--compressed` chứng minh server đã nén response.**
50. **Không coi gzip/Base64 là encryption bảo mật.**

### 20.6. Cache, redirect và giao thức

51. **Ghi từng redirect hop**: status, Location đã lọc, method, protocol.
52. **Dùng `--max-redirs` khi bật `--location`.**
53. **Không tự follow cross-origin POST với credential/body secret.**
54. **Không dùng `--location-trusted` để lách redirect auth policy.**
55. **Kiểm tra Cache-Control/Age/ETag/Vary** khi dữ liệu cũ.
56. **Hiểu 304 revalidation không có response body.**
57. **Giữ Range/Content-Range/ETag/coding nhất quán khi resume.**
58. **Cache protected/private data phải cô lập đúng user/tenant.**
59. **Đọc actual `%{http_version}`**, không suy từ `--http2`/`--http3` flags.
60. **Phân biệt protocol client–CDN với CDN–origin.**
61. **Không gán h2 stream reset hoặc QUIC handshake failure thành HTTP 500/503 khi chưa có status.**

### 20.7. Proxy, bảo mật và retry

62. **Phân biệt proxy CONNECT 200/407 với final API response.**
63. **Không gửi Bearer token của origin cho forward proxy.**
64. **Không tắt TLS certificate verification bằng `-k`/`--insecure`.**
65. **Không log Authorization, Proxy-Authorization, Cookie, Set-Cookie hoặc raw HAR.**
66. **Không dùng cURL GET success làm bằng chứng browser CORS success.**
67. **Kiểm tra OPTIONS preflight riêng khi browser chặn request.**
68. **Không bật `--retry-all-errors` cho POST gây side effect** nếu chưa có idempotency contract.
69. **Phân biệt cURL exit 28, HTTP 429 và gateway 504.**
70. **Không xoay token để lách rate limit hoặc policy denial.**
71. **Dùng stable idempotency/reconciliation trước khi retry payment/booking.**
72. **Đối chiếu client measurements với logs/metrics/traces** bằng request ID/timestamps.
73. **Nêu giả thuyết cạnh tranh và bằng chứng còn thiếu**, không bịa root cause.
74. **Sau thay đổi, kiểm tra lại error rate, latency, redirect/cache/proxy paths và business correctness.**

### 20.8. Bảng lệnh nhớ nhanh

| Mục tiêu | Lệnh/cú pháp cốt lõi |
|---|---|
| Xem HTTP status, bỏ body | `curl -sS -o /dev/null -w '%{http_code}\n' URL` |
| Xem GET response headers, bỏ body | `curl -D - -o /dev/null URL` |
| Gửi HEAD | `curl -I URL` |
| Headers kèm body | `curl -i URL` |
| Verbose chẩn đoán kết nối (sandbox) | `curl -v -o /dev/null URL` |
| Đo tổng thời gian | `curl -sS -o /dev/null -w '%{time_total}\n' URL` |
| Đo TTFB | `curl -sS -o /dev/null -w '%{time_starttransfer}\n' URL` |
| In actual HTTP version | `curl -sS -o /dev/null -w '%{http_version}\n' URL` |
| Theo redirect có giới hạn | `curl -L --max-redirs 5 URL` |
| Content decompression theo cURL build | `curl --compressed URL` |
| Gửi GET query đã encode | `curl -G --data-urlencode 'q=abc' URL` |
| JSON POST trong sandbox | `curl -H 'Content-Type: application/json' -d '{"x":1}' URL` |
| TLS trust từ CA approved | `curl --cacert /path/to/ca.pem URL` |

Với bảng lệnh ngắn, **thay URL bằng sandbox**, đặt timeouts phù hợp và không dùng lệnh hiển thị body với nội dung nhạy cảm. Các tổ hợp ở bảng nhằm nhớ cú pháp; quy trình điều tra thực tế còn cần request ID, headers, stream completion và sources ở các hop liên quan.

**Kết luận:** cURL giúp người học nhìn thấy **mã trạng thái HTTP**, **request/response headers**, **nội dung**, **phiên bản kết nối được quan sát** và **các mốc thời gian DNS–connect–TLS–TTFB–total** mà không phải đoán từ một thông báo “API lỗi”. Bắt đầu bằng `-sS -o /dev/null -w` để lấy metadata ít rủi ro; dùng `-D -` cho headers của GET, `-I` khi chủ động muốn HEAD, `-i`/`-v` chỉ trên dữ liệu test được phép; đọc Content-Type/Encoding, redirect/cache/proxy semantics, body completion và HTTP/1.1–3 thực tế. Tách cURL exit code khỏi HTTP status, đừng biến 200 thành bảo đảm business success hoặc 504 thành kết luận POST chưa commit. Khi bằng chứng cURL chưa đủ, liên hệ request ID với gateway, origin và dependency logs/traces, ghi rõ điều còn chưa xác định và kiểm chứng lại sau khi sửa.
