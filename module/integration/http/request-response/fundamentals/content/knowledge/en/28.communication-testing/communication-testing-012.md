# Tách kiểm thử giao thức, kiểm thử nghiệp vụ và kiểm thử tải

## 1. Vì sao phải tách ba lớp kiểm thử giao tiếp?

Một client gửi `GET /v1/products/P-42` tới server, nhận `HTTP/1.1 200 OK` và một JSON body. Có thể nói tích hợp đã đúng chưa? **Chưa đủ**:

- HTTP message có thể **đúng giao thức**: status, headers, framing, content coding và kết thúc response hợp lệ.
- JSON có thể parse được nhưng **sai nghiệp vụ**: sản phẩm P-42 có giá 120.000 VND mà server trả 12.000 VND.
- Dữ liệu có thể chính xác khi chỉ một người dùng gọi, nhưng hệ thống **suy giảm khi tải tăng**: p95 latency vượt mục tiêu, gateway trả timeout hoặc pool connection bị cạn.

Ba câu hỏi chính:

1. **Kiểm thử giao thức (protocol/conformance testing):** client và server có trao đổi HTTP đúng các quy tắc URL, method, status, headers, body, framing, phiên bản và kết nối không?
2. **Kiểm thử nghiệp vụ (business/functional testing):** response và side effects có đúng quy tắc sản phẩm, đơn hàng, phân quyền, trạng thái và invariant của hệ thống không?
3. **Kiểm thử tải (load/performance testing):** khi lượng người dùng, request rate và concurrency tăng theo workload được định nghĩa, hệ thống có giữ được latency, throughput, error rate, resource usage và tính đúng đắn không?

> **Nguyên tắc:** Một bài kiểm thử có thể chạm cả ba lớp, nhưng phải **định nghĩa rõ mục tiêu và assertion cho từng lớp**. `200 OK` không chứng minh giá tiền đúng; giá tiền đúng không chứng minh response HTTP framing hợp lệ; cả hai đúng với một request cũng không chứng minh hệ thống đủ sức phục vụ 1.000 request/giây.

Bài thuộc chương **Kiểm thử giao tiếp**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại một test case theo **mục tiêu chính**: giao thức, nghiệp vụ hoặc tải, tránh lẫn coverage.
- Thiết kế test oracle: expected HTTP message, expected business state và expected SLO/performance riêng.
- Tạo ma trận kết hợp method/status/headers/framing/cache/redirect/negotiation với các nghiệp vụ sản phẩm–đơn hàng.
- Tạo test data cô lập, có thể khôi phục, không để state giữa tests làm kết quả giả.
- Biết lúc nào nên dùng unit, component, integration, contract, end-to-end và load test.
- Viết các phép thử Java `HttpClient`/`curl` có assertions rõ ràng.
- Thiết kế workload đọc/ghi, tốc độ đến, concurrency, warm-up, p95/p99, error budget và resource monitoring.
- Phân biệt lỗi HTTP, lỗi nghiệp vụ, lỗi mạng, lỗi timeout, lỗi test harness và bottleneck hạ tầng.

## 2. Một ví dụ xuyên suốt: tra cứu sản phẩm và tạo đơn hàng

Giả định API chạy trên **localhost/sandbox riêng** trong các ví dụ; `api.shop.example` là tên miền minh họa, không phải endpoint đang tồn tại.

### 2.1. Tra cứu sản phẩm

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

Contract kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "p42-v7"
Content-Length: 62

{"id":"P-42","price":120000,"currency":"VND","available":true}
```

*Đây là bản hiển thị dễ đọc, không phải raw byte dump:* HTTP/1.1 thực sử dụng CRLF cho các dòng. Body JSON ASCII trong ví dụ có đúng **62 byte**, nên CL là 62; khi thay đổi content/charset/coding, phải tính lại **bytes content thực**, không lấy số ký tự Markdown.

### 2.2. Tạo đơn hàng

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-test-001
Content-Length: 33

{"productId":"P-42","quantity":2}
```

Ví dụ final response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/O-501
Content-Type: application/json
Content-Length: 65

{"id":"O-501","total":240000,"currency":"VND","status":"CREATED"}
```

Quy tắc nghiệp vụ của **case study này**, không phải quy tắc của mọi cửa hàng:

- Sản phẩm `P-42` tồn tại, giá **120.000 VND**, trạng thái còn hàng.
- `quantity` là số nguyên **1–10** cho một đơn.
- Tổng tiền trước thuế/khuyến mãi trong môi trường test = `price × quantity`.
- Tạo đơn thành công trả `201`, `Location` trỏ tới đơn mới, và trạng thái ban đầu là `CREATED`.
- `quantity=0` bị từ chối với `422 Unprocessable Content` theo contract đang kiểm thử.
- Nếu API hỗ trợ `Idempotency-Key`, lặp lại cùng key và payload có outcome không tạo đơn trùng theo chính sách do server công bố.

Những giả định này tạo **test oracle** rõ ràng. Nếu contract của hệ thống thực khác, phải lấy expected từ contract thực; đừng cố áp các giá trị minh họa vào production.

## 3. Ba lớp kiểm thử nhìn trên cùng một request

| Câu hỏi | Kiểm thử giao thức | Kiểm thử nghiệp vụ | Kiểm thử tải |
|---|---|---|---|
| `GET /v1/products/P-42` | GET đúng method/URI, 200, JSON media type, body framing complete | Trả đúng P-42, giá 120.000 VND và còn hàng | 100 req/s trong 5 phút có giữ p95 dưới ngưỡng giả định không? |
| `POST /v1/orders` | Content-Type, request length, 201, Location, response JSON parse được | Tổng tiền 240.000 VND, tạo **một** đơn, trạng thái CREATED | Tốc độ đặt hàng ổn định, DB/queue không quá tải |
| `If-None-Match` | 304 no-body, ETag/validator đúng semantics | Client hiển thị dữ liệu cache đúng phiên bản | Cache-hit ratio, origin offload, latency dưới workload |
| Upload body thiếu byte | Parser phát hiện incomplete CL/chunked | Không tạo đơn từ request chưa hoàn chỉnh | Tỷ lệ timeout/reset khi upload đồng thời |
| 429 rate limit | Status/Retry-After hợp lệ khi triển khai | Không tính request bị từ chối là đơn đã tạo | 429 có phù hợp policy và được tính riêng trong capacity tests? |
| Redirect 307 | Client theo Location, bảo toàn method/body đúng semantics | Không tạo thêm đơn ngoài ý muốn | Phần latency do redirects/gateway khi đông user |

**Cùng endpoint không đồng nghĩa cùng tiêu chí pass.** Một load test đo p95 response 200 mà **không kiểm tra JSON** có thể báo thành công dù server đã trả giá sai. Một business test có thể đúng khi server mock HTTP framing, nhưng vẫn cần protocol test trên stack thật.

## 4. Mục tiêu kiểm thử và “oracle” của từng lớp

**Test oracle** là nguồn để biết kết quả nào là đúng. Không phải mọi kỳ vọng đều lấy trực tiếp từ HTTP status.

| Lớp | Input của test | Oracle | Những thứ có thể đo/so |
|---|---|---|---|
| Giao thức | Raw request/HTTP client options và network conditions | HTTP semantics, API wire contract, version constraints | Header grammar, status, no-body, length, chunk end, redirects, content coding |
| Nghiệp vụ | Test fixture + trạng thái hệ thống đã chuẩn bị | Business rules, domain specification, DB/event state | Giá, tổng, quyền, tồn kho, transition, idempotency, side effects |
| Tải | Workload mix, arrival rate, concurrency, duration, dataset, environment | SLO/SLA/ngưỡng thử nghiệm đã thống nhất | p50/p95/p99, goodput, HTTP/network error, 5xx, saturation |

### “Đã nhận 201” là oracle nào?

- Là một assertion **giao thức/contract response** nếu method tạo resource có quy định trả 201.
- Chưa phải assertion **nghiệp vụ** rằng đơn có tổng đúng và chỉ tạo một lần.
- Chưa phải assertion **tải** nếu chỉ chạy một lần không có workload, không có thời gian hay resource data.

### Có nhất thiết ba test suites hoàn toàn tách code không?

Không. Có thể dùng chung HTTP client, fixture factory, correlation ID và schema validators. Điều cần tách là **mục đích, assertions, test ownership, thời điểm chạy và báo cáo lỗi**. Đừng trộn tất cả trong một script khó điều tra.

## 5. Ma trận phân loại: test nào thuộc lớp nào?

| Test case | Lớp chính | Lớp bổ trợ |
|---|---|---|
| Header `Content-Length` mâu thuẫn với bytes body | Giao thức | Security, gateway integration |
| Chunked H1 không có last chunk | Giao thức | Failure recovery |
| HTTP/2 stream reset trước END_STREAM | Giao thức | Resilience |
| `304` không chứa body | Giao thức | Cache/client state |
| `Content-Encoding: gzip` giải nén được | Giao thức/representation | Load CPU |
| Sản phẩm P-42 giá đúng theo fixture | Nghiệp vụ | Response contract |
| Đặt 2 sản phẩm có tổng 240.000 VND | Nghiệp vụ | JSON schema |
| Đơn của user A không được đọc bởi user B | Nghiệp vụ/security | 403/404 response semantics |
| Retry POST với cùng idempotency key không tạo trùng | Nghiệp vụ | Transport failure/retry |
| 300 concurrent users vẫn đạt p95 mục tiêu | Tải | 2xx/body validation |
| Cache cold/warm tác động p95 | Tải | Cache semantics |
| Burst làm pool DB đầy, xuất hiện 503 | Tải/capacity | HTTP error semantics |
| Client retry 3 lần khi gateway timeout | Nhiều lớp | Protocol + business + load amplification |

**Nhiều lớp** không phải một lỗi thiết kế test; chỉ cần có **nhãn mục tiêu** và tránh nhầm một kết quả PASS ở lớp này thành bằng chứng phủ hết lớp khác.

## 6. Thiết kế test case theo Given–When–Then và độ sâu assertion

Ví dụ giao thức:

> **Given:** Response có `Content-Length: 100`.
>
> **When:** server chỉ gửi 70 byte rồi đóng connection.
>
> **Then:** HTTP client nhận lỗi/incomplete body; không đánh dấu download hoàn chỉnh.

Ví dụ nghiệp vụ:

> **Given:** P-42 giá 120.000 VND, quantity 2 và user có quyền đặt hàng.
>
> **When:** client gọi POST tạo đơn.
>
> **Then:** chỉ tạo một đơn, total 240.000 VND, trạng thái CREATED và có thể tra cứu theo Location.

Ví dụ tải:

> **Given:** sandbox riêng, seed dataset 100.000 sản phẩm và workload 100 req/s GET trong 5 phút.
>
> **When:** nguồn tải giữ arrival rate đúng theo kịch bản.
>
> **Then:** p95 và error rate đạt **ngưỡng giả định được phê duyệt**, không phá business consistency hoặc gây saturation không chấp nhận được.

**Không được đổi Given/fixture hoặc expected âm thầm theo kết quả thực tế.** Nếu business rule đổi, test oracle được review và cập nhật như một phần của thay đổi contract.

## 7. Ranh giới quan trọng: HTTP validity, API contract, domain invariant

Ba khái niệm dễ bị dồn làm một:

- **HTTP protocol validity:** message hợp lệ theo RFC semantics, ví dụ `204` không có content, H1 chunked kết thúc đúng, header field syntax hợp lệ.
- **API contract validity:** endpoint của hệ thống cam kết trả schema, status, field names, media type hay error format cụ thể. RFC không quy định `/v1/orders` bắt buộc trả `201` hoặc có field `total`.
- **Domain invariant:** business không được sai, ví dụ không bán số lượng âm, tổng đúng, không truy cập đơn của người khác, không tạo trùng khi retry có key được hỗ trợ.

Một test suite tốt phân biệt rõ các tầng:

```mermaid
flowchart TD
    A["HTTP request / response"] --> B{"Protocol semantics hợp lệ?"}
    B -- "Không" --> P["Protocol failure"]
    B -- "Có" --> C{"API contract match?"}
    C -- "Không" --> Q["Contract failure"]
    C -- "Có" --> D{"Domain invariant giữ đúng?"}
    D -- "Không" --> R["Business failure"]
    D -- "Có" --> E["Functional transaction PASS"]
    E --> F["Vẫn phải đo behavior dưới workload khi cần"]
```

**Contract test** thường là cầu nối giữa hai lớp đầu: nó kiểm tra các lời hứa HTTP/API ở ranh giới client–server, còn domain tests đi sâu vào trạng thái và side effects bên dưới.

## 8. Không trộn environment và dữ liệu test của ba lớp

Các test dễ can thiệp lẫn nhau nếu chạy trên cùng database:

| Test suite | Môi trường nên dùng | Rủi ro nếu dùng chung vô kỷ luật |
|---|---|---|
| Unit/domain | Process nội bộ, fixtures cố định | Phụ thuộc network không cần thiết |
| Protocol edge | Local HTTP server/controlled proxy | Đưa malformed HTTP vào production |
| Contract/integration | Test environment với API/gateway thật, seed riêng | Fixtures bị thay bởi test khác |
| End-to-end business | Sandbox có user roles và DB isolation | Đơn tạo trùng, không cleanup |
| Load/performance | **Dedicated controlled environment** gần production về sizing/config | Tạo traffic phá các test khác, kết quả nhiễu |

**Không chạy load hoặc malformed framing tests trên API ngoài quyền kiểm thử**. Nên dùng localhost trong bài học; với hạ tầng công ty, cần lịch chạy và giới hạn được phê duyệt, tài khoản thử nghiệm, quotas, cleanup và observability.

### Nhận diện một test flaky

Nếu test tạo đơn dựa vào “P-42 luôn còn tồn kho”, load test khác mua hết P-42 thì test có thể fail lúc được lúc không. Đây là vấn đề **fixture isolation**, không chứng minh giao thức HTTP sai.

## 9. Bộ tiêu chí giao thức: request đúng ngay từ URL, method và headers

Những điều nên kiểm:

1. **URL/URI và percent-encoding:** đường dẫn, query, Unicode, reserved characters, normalization và routing.
2. **Method semantics:** GET/HEAD không vô tình tạo side effect; POST/PUT/PATCH/DELETE theo contract; không giả định tất cả methods đều idempotent.
3. **Request headers:** Host/authority, Accept, Content-Type, Authorization, conditional headers, field syntax và giới hạn.
4. **Body framing:** CL, H1 chunked, H2/H3 DATA/stream end; không tạo ambiguous HTTP/1.1 length.
5. **Content encoding:** gzip/br nếu được hỗ trợ; size encoded khác size decoded.
6. **No-body rules:** HEAD, 1xx, 204, 205, 304, CONNECT.
7. **Connection behavior:** persistent connection reuse, timeout, cancellation, disconnect giữa body.
8. **Intermediary behavior:** gateway/CDN có thể chuyển HTTP version, reframe, buffer hoặc transcode.

### Các phép thử URL tiêu biểu

| Input | Kỳ vọng HTTP/API |
|---|---|
| `/v1/products/P-42` | Match route của sản phẩm |
| `/v1/products/P%2F42` | Không nhầm encoded slash với delimiter sau khi các tầng decode khác nhau; route policy cần rõ |
| `/v1/products/P-42?lang=vi` | Query có thể thay representation theo contract |
| URL sai encoding | Trả lỗi phù hợp, không crash parser |
| Path traversal style input | Normalize/route an toàn; không truy cập file ngoài vùng được phép |

**Không phải mọi biến thể đều có một expected status chung trong HTTP.** API/router contract quyết định 400/404/redirect khi phù hợp; HTTP protocol test kiểm tra không có parser ambiguity hoặc lệch định tuyến giữa gateway và origin.

## 10. Kiểm thử status code: status có đúng ngữ nghĩa không?

| Status | Case tiêu biểu | Assertion cần thiết |
|---|---|---|
| `200 OK` | Tra cứu thành công | Có body hợp lệ nếu contract cần; không tự coi giá đúng |
| `201 Created` | Tạo đơn | Có Location khi API cam kết; đơn thực sự tồn tại |
| `202 Accepted` | Tạo report job | Không hiểu là job đã hoàn tất |
| `204 No Content` | Thành công không có content | Không cố parse JSON body |
| `301/302/303/307/308` | Redirect | Location, method rewriting/preservation đúng theo status/client |
| `304 Not Modified` | Conditional GET | Không có body, dùng cached representation hợp lệ |
| `400 Bad Request` | Request malformed | Lỗi an toàn và không tạo side effect |
| `401/403` | Authentication/authorization | Không lộ dữ liệu riêng; challenge cho 401 phù hợp |
| `404 Not Found` | Product/resource không có hoặc bị che | Không tiết lộ resource cấm |
| `409 Conflict` | State/version conflict | Không commit trạng thái trái contract |
| `412 Precondition Failed` | If-Match không thỏa | Không cập nhật tài nguyên |
| `415 Unsupported Media Type` | Request format không hỗ trợ | Không xử lý body sai loại |
| `422 Unprocessable Content` | Dữ liệu hợp lệ cú pháp nhưng sai rule | Error schema và không tạo đơn |
| `429 Too Many Requests` | Rate limit | Xử lý Retry-After nếu có; không ghi đơn như thành công |
| `500/502/503/504` | Lỗi server/gateway | Phân biệt tầng lỗi và retry policy |

### Lỗi phổ biến: assert “status dưới 500 là PASS”

`422`, `403` hoặc `429` có thể là **behavior đúng** của một negative test, nhưng **không phải success** của test mua hàng. Test result được xác định bằng expected của case, không bằng một predicate chung cho mọi request.

## 11. Kiểm thử HTTP message framing và body completeness

Một message được đọc đến EOF không nhất thiết đầy đủ. Những testcase framing nên dùng **HTTP server/proxy test có kiểm soát**, vì HTTP client mức cao thường tự xử lý raw bytes trước khi trả application body.

| Case giao thức | Cách kích thích trên test server | Kết quả mong đợi |
|---|---|---|
| H1 response `Content-Length: 100` nhưng chỉ gửi 70 bytes | Đóng connection khi thiếu 30 bytes | Client báo **incomplete**, không coi status 200 là full success |
| H1 chunked có last chunk đúng | Chia thành chunks bất kỳ, kết thúc `0\\r\\n\\r\\n` | Client nhận đúng content sau dechunk |
| H1 chunked thiếu last chunk | Ngắt trước terminal chunk | **Incomplete**; không dùng EOF thay last chunk |
| H1 `Transfer-Encoding` cùng `Content-Length` | Tạo input malformed tại edge test | Từ chối/xử lý ambiguity an toàn |
| H1 request không CL/TE | POST header-only | Theo framing request body dài **0** |
| H1 response close-delimited | Không CL/TE, close sau content | Framing có thể complete; business completeness riêng |
| H2 stream reset trước `END_STREAM` | Stream reset | Không đánh dấu full response |
| H3 QUIC request stream reset | Simulate stream error | Không đánh dấu full response |
| Gzip bytes đủ nhưng decoder lỗi | Encoded content hỏng | Framing có thể PASS, **representation FAIL** |
| NDJSON hợp lệ nhưng thiếu footer/count | Kết thúc HTTP hợp lệ trước record cuối | **Business incomplete**, không gán cho framing |

### Bộ ba test phân biệt lỗi

1. **CL thiếu:** HTTP parser biết còn thiếu bytes.
2. **JSON thiếu dấu đóng nhưng CL đúng:** HTTP parser hoàn tất, JSON parser lỗi.
3. **JSON đúng cú pháp nhưng thiếu đơn hàng:** HTTP và JSON đều PASS, business invariant FAIL.

Đây là ba **lớp failure khác nhau**. Dashboard chỉ có một nhãn “request failed” sẽ làm debugging chậm; nên giữ class `HTTP_INCOMPLETE`, `REPRESENTATION_INVALID` và `BUSINESS_MISMATCH` (các nhãn chỉ là quy ước minh họa).

## 12. Kiểm thử content negotiation và content coding

Server có thể chọn representation khác nhau theo `Accept`, `Accept-Language` hoặc coding theo `Accept-Encoding`:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip, br

```

### Protocol/API assertions

- Nếu trả `Content-Type: application/json`, bytes sau decoding phải là JSON hợp lệ theo contract.
- Nếu `Content-Encoding: gzip`, decoder phải đọc đúng gzip content, không đọc compressed bytes như JSON thô.
- `Content-Length`, nếu có, mô tả **encoded content bytes**, không phải `String.length()` của JSON.
- Nếu selection của cached representation phụ thuộc `Accept-Encoding`, cần xét `Vary: Accept-Encoding` theo cache semantics.
- Nếu media type được yêu cầu không có lựa chọn phù hợp, server có thể dùng `406 Not Acceptable` tùy semantics; **không mặc định 406 cho mọi Accept header khác**.
- Request `Content-Encoding: gzip` là thông tin **coding của request body**, không phải vì client viết `Accept-Encoding: gzip`.

### Business assertions

Một giá P-42 đọc từ identity JSON phải **tương đương về ý nghĩa** với cùng selected resource khi gzip/br được hỗ trợ. Không so byte string encoded với decoded text; hãy so domain fields sau decode/parse.

### Load assertions

Gzip/br có thể giảm egress bytes nhưng tốn CPU/memory, thay đổi p95 latency. Cần benchmark cả **identity và encoded variants** trong kịch bản hợp lệ, không suy “nén luôn nhanh hơn”.

## 13. Kiểm thử conditional requests, ETag và cache

Ví dụ quy trình:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
ETag: "p42-v7"
Cache-Control: private, max-age=60
Content-Type: application/json
Content-Length: 62

{"id":"P-42","price":120000,"currency":"VND","available":true}
```

Khi client có stored representation và muốn revalidate:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v7"

```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: private, max-age=60

```

**Test giao thức:** `304` không có response content; headers validators/cache được xử lý theo HTTP caching rules. **Test nghiệp vụ:** client kết hợp metadata 304 với stored representation **đúng phiên bản**, không hiển thị giá cũ khi server đã đổi ETag/giá. **Test tải:** đo cache hit/revalidation rate và mức giảm số lần origin phải phục vụ body.

### Một test quan trọng khi thay đổi sản phẩm

1. Seed P-42 version `v7`, giá 120.000.
2. Client cache representation tương ứng.
3. Trong sandbox, update P-42 sang version `v8` và giá khác theo fixture.
4. Gửi `If-None-Match: "p42-v7"`.
5. Không được trả `304` nếu selected representation đã thay đổi theo validator đúng semantics.

**Đừng benchmark cache với dữ liệu luôn 304 rồi kết luận business throughput tăng** nếu sản phẩm thực tế luôn bị update. Phải mô tả rõ tỷ lệ cold, warm và invalidated keys trong workload.

## 14. Redirect: giữ đúng method và không nhân đôi side effect

Mỗi redirect là một HTTP response riêng và có thể làm client gửi request tiếp theo:

| Status | Quan điểm kiểm thử quan trọng |
|---|---|
| `301/302` | Một số client và ngữ cảnh có thể chuyển POST thành GET theo semantics/hành vi được cho phép; phải kiểm tra client đang dùng |
| `303 See Other` | Thường dùng GET tới resource kết quả (đối với các method không phải HEAD) |
| `307 Temporary Redirect` | **Giữ method và request body** khi follow |
| `308 Permanent Redirect` | **Giữ method và request body** khi follow |

### Protocol case

```text
POST /v1/orders
  ← 307 Temporary Redirect; Location: /v2/orders
POST /v2/orders (same method + body, theo redirect policy)
  ← 201 Created
```

Kiểm tra target URL, redirect count, method preservation, authorization forwarding policy, loop detection và request body replay capability. Với cross-origin redirect, không chuyển credentials trái chính sách.

### Business case

Request tạo đơn không được tạo **hai** đơn vì client đã gọi lại khi redirect hoặc retry. Đối với POST không replay được body, client có thể cần trả lỗi thay vì tự theo; đó không tự là bug của HTTP standard.

### Load case

Một request logic có thể tạo **2 HTTP requests** khi redirect. Phải phân biệt `logical_transactions_per_second` và `network_http_requests_per_second`; latency end-to-end phải tính cả chặng redirect nếu UX thực sự chịu nó.

## 15. Kiểm thử connection reuse, cancellation và phiên bản HTTP

HTTP không chỉ là status + JSON: transport connection có thể phục vụ nhiều exchanges, hoặc nhiều streams trong H2/H3.

### HTTP/1.1

- Response có CL/chunked hoàn chỉnh có thể cho phép keep-alive reuse khi mọi điều kiện hợp lệ.
- Connection với framing ambiguity, body chưa được đọc đầy đủ hoặc EOF sớm **không được tái sử dụng như một connection sạch**.
- Nếu server trả final sớm khi request body chưa gửi/đọc đủ, cần drain/discard hoặc đóng connection an toàn.

### HTTP/2 và HTTP/3

- Multiplex nhiều streams trên một connection.
- Stream reset/cancellation cần chỉ ảnh hưởng stream đúng mức khi có thể.
- Một DATA frame không tương đương một JSON/NDJSON record.
- Flow control, stream limits và connection errors có thể ảnh hưởng latency/tải; không giả định HTTP/2 luôn nhanh hơn mọi trường hợp HTTP/1.1.

### Tests đáng làm

| Tình huống | Assertion |
|---|---|
| 100 GET tuần tự trên một HttpClient | Không có response trộn body, correct resource mỗi lần |
| Một response bị incomplete rồi request kế tiếp | Không có desynchronization; connection hỏng bị loại |
| Client cancel upload giữa chừng | Không tạo business object hoàn chỉnh từ partial body |
| H2 nhiều streams đồng thời và một stream reset | Các streams khác không bị sai payload |
| H2/H3 gateway downgrade sang H1 | CL/chunked framing hợp lệ trên từng hop |
| Server idle timeout | Client phân loại timeout thay vì gán 500 khi chưa có response |

**Không phải mọi framework cho phép quan sát connection ID trực tiếp**. Dùng network traces/connection metrics khi cần, đừng lấy số lần gọi API làm số lượng TCP connections.

## 16. Negative protocol tests cần chạy ở ranh giới được phép

Các tests dạng malformed HTTP chỉ chạy trong **test server/proxy mà đội ngũ có quyền kiểm thử**. Không gửi request smuggling payload vào hạ tầng công khai.

| Nhóm | Ví dụ case | Expected ở cấp phân loại |
|---|---|---|
| Header grammar | Header name sai token, line quá dài | Từ chối an toàn theo parser/limits |
| Length conflicts | Multiple CL mâu thuẫn, CL + TE | Không cho request desynchronization |
| Framing incomplete | Chunked thiếu last chunk, CL thiếu bytes | Báo incomplete, không commit |
| Request timeout | Headers/body gửi quá chậm | Timeout có giới hạn, cleanup |
| Invalid media type/coding | Header khai gzip nhưng body sai | Error/unsupported/decoder failure theo contract |
| URL ambiguity | Encoded slash/path traversal | Route normalization nhất quán |
| Unexpected/no-body content | 204/304 cố mang body | Phân định message đúng, không parse body giả |
| Redirect loops | A→B→A liên tục | Client dừng theo redirect limits |
| Oversized body | Payload vượt quota actual bytes | Từ chối/cancel an toàn, resource bounded |

**Test oracle không nhất thiết là một mã HTTP cố định.** Khi connection đứt hoặc message malformed, một client có thể nhận transport exception mà không có response status. Điều quan trọng là không vượt kiểm soát, không xử lý dữ liệu sai và có logs.

## 17. Kiểm thử nghiệp vụ: không chỉ JSON đúng schema

Business assertions đi sâu vào **ý nghĩa** của dữ liệu và side effects.

### Với GET sản phẩm

- ID trong body phải đúng P-42 được yêu cầu, không phải một bản ghi khác.
- Giá từ fixture 120.000 VND, currency VND, `available=true`.
- User không có quyền xem sản phẩm riêng tư **không** được nhận dữ liệu dù response có schema hợp lệ.
- ETag/selected representation thay đổi khi version dữ liệu đổi theo contract.

### Với POST đơn hàng

- `quantity=2` và giá 120.000 cho `total=240000` khi không có thuế/giảm giá.
- Trạng thái khởi tạo đúng `CREATED`; không được nhảy thẳng sang `PAID` nếu chưa thanh toán.
- Chỉ một đơn được tạo cho một operation idempotent theo contract.
- `quantity=0` hoặc vượt 10 phải bị từ chối, không tạo đơn hoặc làm mất tồn kho.
- ID của đơn ở `Location` khớp ID của response body và resource đọc lại.

### Hậu kiểm side effect

```mermaid
flowchart TD
    A["POST /v1/orders, quantity=2"] --> B["HTTP 201 + JSON"]
    B --> C["GET Location để đọc lại đơn"]
    C --> D["So total, status, productId, owner"]
    D --> E["Kiểm tra DB/event/outbox qua API hoặc test hooks"]
    E --> F["Assert đúng một business transaction"]
```

**Nếu chỉ assert response body, một bug ghi DB sai nhưng echo lại input vẫn có thể PASS.** Hậu kiểm nên dùng một nguồn quan sát đáng tin, không chỉ “GET lại cùng cache” nếu cache có thể trả dữ liệu cũ.

## 18. Business test fixtures: trạng thái trước, sau và isolation

Trước test, cần xác định dữ liệu:

```text
Product P-42
  unit price: 120000 VND
  availability: true
  version: v7

User U-100
  role: BUYER
  permissions: create orders, read own orders

Order data
  no existing order with idempotency key order-test-001
```

Sau test cần:

- Xác nhận tạo đúng resource và invariants.
- Xóa/quarantine orders do test tạo hoặc rollback transaction (nếu fixture/test environment hỗ trợ).
- Không để test kế tiếp dùng lại idempotency key đã tiêu thụ hoặc sản phẩm có số lượng tồn thay đổi.
- Bảo đảm **unique run ID** cho các dữ liệu ghi để song song không đụng nhau.

### Nguyên tắc độc lập

Một business test không nên cần chạy “test A rồi test B” để có state. Dùng setup fixture hoặc test data factory rõ ràng; nếu workflow phụ thuộc bước trước, nhóm thành **một test scenario có thứ tự được kiểm soát** thay vì các tests độc lập nhưng ngầm dựa nhau.

### Không dùng production customer data trong load test

Nếu dùng dữ liệu thật mà không có phép, test có thể gây lộ thông tin và tác động kinh doanh. Dùng dữ liệu tổng hợp/đã ẩn danh theo chính sách, tài khoản thử nghiệm, credentials có hạn và lifecycle cleanup.

## 19. Phân quyền và negative business flows

Các trường hợp sau cần phân biệt **authn (bạn là ai)** và **authz (bạn được làm gì)**:

| Case | Kỳ vọng theo hợp đồng | Side effect |
|---|---|---|
| Không có token, endpoint yêu cầu login | `401` với challenge thích hợp | Không đọc/trả đơn riêng |
| Token hợp lệ nhưng user A cố xem đơn user B | `403` hoặc `404` theo privacy contract | Không lộ dữ liệu B |
| User BUYER tạo đơn của chính mình | `201` nếu request hợp lệ | Tạo resource owner=A |
| User thiếu role phù hợp cố admin operation | `403` | Không đổi quyền/dữ liệu |
| Product ID không tồn tại | `404` theo contract | Không tạo đơn trỏ tới resource không hợp lệ |
| Quantity=0 | `422` theo case study | Không tạo đơn |
| Quantity vượt stock lúc commit | `409`/`422` tùy contract | Không tạo oversell |
| Idempotency key replay cùng request | Stable outcome theo hợp đồng | Không tạo duplicate |
| Cùng key nhưng payload khác | `409` hoặc lỗi contract định nghĩa | Không silently reuse kết quả khác payload |

**Không chỉ đo mã lỗi**. Với auth/privacy, cần kiểm tra **không có dữ liệu nhạy cảm rò rỉ** trong body, headers, logs và side effects của request bị từ chối.

## 20. Business state machine và cạnh tranh đồng thời

Một đơn có thể đi qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> CREATED: tạo đơn
    CREATED --> PAID: thanh toán thành công
    CREATED --> CANCELLED: hủy trước thanh toán
    PAID --> FULFILLED: bàn giao hàng
    PAID --> REFUND_PENDING: yêu cầu hoàn tiền
    REFUND_PENDING --> REFUNDED: hoàn tiền hoàn tất
    FULFILLED --> [*]
    CANCELLED --> [*]
    REFUNDED --> [*]
```

**Đây là state machine giả định cho bài học**, không phải workflow áp dụng cho mọi hệ thống.

### Những tests quan trọng

1. Tạo đơn mới chỉ ở `CREATED`.
2. Không cho `CANCELLED → PAID` nếu business rule cấm.
3. Một payment callback lặp không nhân đôi thanh toán.
4. Hai người cùng mua sản phẩm tồn kho 1: không thể cả hai tạo đơn giữ stock mà không xử lý xung đột.
5. Replayed `POST` cùng idempotency key không tạo một đơn mới.
6. Concurrent updates với `If-Match`/version có thể nhận `412 Precondition Failed` khi validator không thỏa.

### Tách business race khỏi performance

Hai requests đồng thời làm **tồn kho âm** là **business consistency failure**, dù p95 latency rất tốt. Load test có thể **phát hiện** bug này, nhưng bài test correctness nên tái hiện nó với concurrency nhỏ và state kiểm soát được trước khi bàn đến hàng nghìn users.

## 21. Idempotency, retries và kết quả nghiệp vụ chưa rõ

Giả sử client tạo đơn:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /v1/orders + key order-test-001
    S->>DB: Commit O-501
    DB-->>S: Commit OK
    S--xC: Response 201 bị mất
    Note over C: Client không biết chắc outcome
    C->>S: Retry với cùng key theo contract
    S-->>C: Trả outcome đã ghi nhận / xử lý replay
    Note over C,DB: Không tạo O-502 chỉ vì response cũ mất
```

**Protocol test:** connection reset/body error xảy ra, client phân loại đúng và không coi partial response hoàn chỉnh. **Business test:** retry không tạo đơn trùng, total không đổi, trạng thái lưu chính xác. **Load test:** retry storm có làm tăng traffic và DB contention khi backend đang chậm không?

### Oracle cho idempotency

Server phải **thực sự hỗ trợ** idempotency key và có chính sách scope/TTL/request equivalence. Test có thể:

1. Tạo order với key độc nhất cho test run.
2. Phát lại cùng key và payload.
3. Xác nhận chỉ có **một** order thật được tạo.
4. So sánh resource ID, total, status theo contract.
5. Gửi **cùng key nhưng payload khác** để kiểm tra conflict policy.
6. Thử hai requests đồng thời cùng key để phát hiện race trong dedup store.

**Không tự thêm header rồi kết luận idempotent** nếu server chưa định nghĩa nó. Một mock server “lặp request chỉ trả cùng JSON tĩnh” cũng không chứng minh database không ghi trùng.

## 22. Business tests cho nghiệp vụ dài, bất đồng bộ và eventual consistency

Một API có thể trả `202 Accepted` rồi xử lý đơn qua queue:

```text
POST /v1/orders
  ← 202 Accepted, Location: /v1/jobs/J-42

GET /v1/jobs/J-42
  ← 200, {"state":"PENDING"}

GET /v1/jobs/J-42
  ← 200, {"state":"DONE","orderId":"O-501"}
```

**Protocol test:** 202 là final HTTP response của request hiện tại, không phải `100 Continue`; Location và JSON hợp lệ theo API contract. **Business test:** job cuối có đúng một order, tổng tiền và trạng thái hợp lệ. **Load test:** queue depth, job completion latency, stale jobs và throughput under sustained arrival.

### Không dùng `Thread.sleep(500)` rồi coi DONE là chắc chắn

Với eventual consistency, test cần **poll có deadline**, backoff hợp lý và assert trạng thái cuối cùng. Một test thất bại vì queue mất 700 ms thay vì 500 ms là flaky nếu contract cho phép tối đa vài giây; nhưng nếu không có deadline, test có thể treo mãi.

| Điều nên đo | Giao thức | Nghiệp vụ | Tải |
|---|---|---|---|
| Request tạo job | 202/Location đúng | Job liên kết user và payload | Time-to-accepted |
| Poll job | Cache/headers/status hợp lệ | State progression hợp lệ | Poll requests/s |
| Final result | Schema/response complete | Đơn đúng tổng/số lượng | End-to-end job p95/p99 |
| Timeout/expired job | HTTP error đúng | Cleanup/compensation đúng | Queue saturation/recovery |

## 23. Kiểm thử tải thật sự kiểm tra điều gì?

Kiểm thử tải không phải “gửi 10.000 requests càng nhanh càng tốt”. Nó phải có **workload model**, một hoặc nhiều mục tiêu **SLO/capacity**, môi trường và dữ liệu được kiểm soát.

### Các biến cần định nghĩa

- **Request rate / arrival rate:** bao nhiêu HTTP requests hoặc **logical transactions** bắt đầu mỗi giây?
- **Concurrency:** tại một thời điểm có bao nhiêu request/user/session đang hoạt động?
- **Think time:** người dùng thực dừng bao lâu giữa đọc sản phẩm và đặt hàng?
- **Workload mix:** tỷ lệ GET, POST, conditional GET, cache cold/warm, compressed/uncompressed.
- **Payload distribution:** body size, số dòng JSON, URI/cardinality, kích thước response.
- **Duration:** warm-up, steady-state, ramp-up, ramp-down và thời gian phục hồi.
- **Success criterion:** latency percentiles, error ratio, throughput, CPU/RAM/DB/connection pool và business correctness.
- **Environment:** phiên bản application, instance count, gateway/CDN/cache policy, DB size, network path, rate-limit config.

### Phân biệt các loại performance tests

| Loại | Câu hỏi | Hình dạng tải |
|---|---|---|
| Load | Ở tải dự kiến có đạt SLO? | Tải ổn định đã thống nhất |
| Stress | Hệ thống suy giảm ở điểm nào? | Tăng vượt tải dự kiến có kiểm soát |
| Spike | Xử lý tăng/giảm đột ngột thế nào? | Burst arrival rate |
| Soak/endurance | Sau nhiều giờ có leak/queue buildup? | Steady-state kéo dài |
| Capacity | Bền vững tối đa bao nhiêu? | Nhiều mức tải và giới hạn |
| Scalability | Thêm instance làm throughput/latency đổi ra sao? | So các topology/capacity |
| Failover/resilience under load | Khi mất một dependency có hồi phục? | Inject failure trong workload có phê duyệt |

**Số người dùng đồng thời không đồng nghĩa RPS**. Một user với think time 10 giây sinh ít requests hơn một user không chờ; một request có thể gọi nhiều API hoặc retry tự động.

## 24. Open-loop và closed-loop workload: tránh mô hình sai

### Closed-loop (virtual users)

Một số virtual users thực hiện:

```text
GET sản phẩm → đợi response → think time → POST đơn → đợi response → lặp
```

Khi server chậm, mỗi user **tự phát request ít hơn**. Vì thế arrival rate có thể giảm đúng lúc hệ thống đang nghẽn.

### Open-loop (arrival rate)

Tool lập lịch bắt đầu requests độc lập với tốc độ hoàn tất trước đó:

```text
Tại mỗi giây, bắt đầu ~100 request logic,
kể cả khi request trước còn đang xử lý.
```

Nếu server chậm, concurrency và queue tăng; đây thường phản ánh áp lực của một workload có tốc độ đến tương đối độc lập với latency.

| Mục tiêu | Mô hình đáng cân nhắc |
|---|---|
| Mô phỏng một số users chờ kết quả rồi mới thao tác tiếp | Closed-loop |
| Kiểm tra capacity dưới arrival rate cố định | Open-loop |
| Kiểm tra hành trình người dùng có think time | User sessions/closed-loop với distribution hợp lý |
| Kiểm tra queue dưới burst độc lập | Open-loop/rate-based |

**Không có mô hình duy nhất đúng mọi sản phẩm.** Chọn theo traffic thực, không chỉ theo tính tiện của công cụ; báo cáo phải nói rõ mô hình nào đã chạy.

## 25. Từ RPS đến concurrency: áp dụng Little's Law một cách thận trọng

Trong trạng thái tương đối ổn định, với hệ thống có arrival rate `λ` và thời gian một request ở trong hệ thống `W`, quan hệ gần đúng:

\[
L = \lambda W
\]

trong đó:

- `L`: số yêu cầu **đang ở trong hệ thống trung bình** (concurrency in-flight).
- `λ`: arrival/completion rate cân bằng trong trạng thái ổn định, đơn vị requests/s.
- `W`: thời gian request trong hệ thống trung bình, đơn vị giây.

Ví dụ nếu đo được **100 requests/s** và **latency trung bình 0,2 giây** trong một hệ thống ổn định:

\[
L = 100 \times 0{,}2 = 20
\]

Con số **20 in-flight requests trung bình** không có nghĩa “phải tạo đúng 20 virtual users”. Một user có think time, nhiều requests song song, retries và queueing có thể làm quan hệ giữa VUs và in-flight requests rất khác.

### Khi nào công thức không nên dùng trực tiếp?

- Arrival rate đang ramp rất nhanh hoặc queue chưa ổn định.
- Request sampling bias/timeout loại các requests chậm khỏi thống kê.
- Có retries làm actual HTTP RPS khác logical transaction rate.
- Dùng **p95** thay cho **average** trong công thức (không đúng phát biểu gốc).
- Không tính các requests bị reject hoặc vẫn đang chờ hoàn thành.

**Không lấy công thức này để chứng minh capacity**, chỉ dùng để kiểm tra tính nhất quán của mô hình/metrics.

## 26. Latency percentiles, error rate và goodput

Một load test cần định nghĩa metric đủ chính xác để so sánh:

| Metric | Định nghĩa cần chốt | Lỗi diễn giải |
|---|---|---|
| p50 | 50% requests có latency không vượt giá trị này theo tập mẫu | Chỉ xem median bỏ qua tail |
| p95 | 95% requests trong tập mẫu hoàn thành trong ngưỡng | Tính trên requests thành công mà loại timeout im lặng |
| p99 | Tail latency nhạy với outliers | So với trung bình như cùng ý nghĩa |
| Error rate | Số requests được phân loại lỗi / số attempts theo chuẩn đếm đã định | Bỏ 429, 5xx, network errors hoặc parser errors tùy tiện |
| HTTP RPS | Số HTTP requests được phát/hoàn thành mỗi giây | Nhầm với business transactions/s |
| Goodput | Số **business transactions hợp lệ** hoàn tất/s | Đếm mọi 200 là đơn hàng thành công |
| Throughput bytes/s | Content/encoded/wire bytes theo tầng đo | So encoded với decoded |
| Saturation | CPU, DB pool, queue depth, memory, disk, network | Chỉ nhìn p95 mà không biết bottleneck |

### Ví dụ Goodput

Trong 60 giây:

- Load generator gửi **6.000 GET attempts**.
- 5.700 nhận `200` hợp lệ và đúng product ID/price.
- 100 nhận `200` nhưng body sai schema.
- 100 bị timeout/network error.
- 100 nhận `503`.

Theo định nghĩa case này, **goodput = 5.700 / 60 = 95 GET đúng/s**. Không được báo “100 req/s thành công” chỉ vì tool đã phát 6.000 requests. Tỷ lệ **business-correct success = 5.700/6.000 = 95%**; các nhóm lỗi phải được báo riêng.

### Định nghĩa percentiles

Phải nêu tập mẫu: latency của tất cả completed attempts, của chỉ successful transactions, hay end-to-end logical transactions bao gồm retries? **Nếu chỉ tính những request nhanh thành công**, bạn có thể vô tình che timeout dài nhất. Nên báo **completion rate và timed-out requests** cạnh p95/p99.

## 27. Đặt SLO minh họa và tiêu chí pass/fail

Một SLO là mục tiêu đã được thống nhất cho một service/workload. Các con số dưới **chỉ là ví dụ dạy học**, không phải SLO mặc định cho bất kỳ hệ thống nào.

| Scenario | Mức tải giả định | Tiêu chí minh họa |
|---|---|---|
| Tra cứu sản phẩm | 100 logical GET/s trong 5 phút | p95 ≤ 300 ms; correctness ≥ 99,5%; HTTP/network error ratio ≤ 1% |
| Conditional GET với cache warm | 100 GET/s, 70% gửi validator | Cache/validator semantics đúng; p95 ≤ 180 ms |
| Tạo đơn trong sandbox | 10 logical POST/s trong 5 phút | p95 ≤ 800 ms; không duplicate; total đúng; error ratio ≤ 0,5% |
| Spike tra cứu | 100 → 300 → 100 GET/s | Không làm DB/connection pool không hồi phục |
| Soak đọc dữ liệu | 50 GET/s trong 2 giờ | Không có memory leak/queue depth tăng không hồi phục |

**Ngưỡng này phải được review theo sản phẩm, environment và UX.** Một môi trường test có 1/10 số instance của production không thể được suy trực tiếp là đạt/ngang production; còn cache đầy sẵn và DB có 100 bản ghi cũng không tương đương production với hàng triệu bản ghi.

### Một phép tính error budget

Với 6.000 attempts và mục tiêu error ratio ≤ 1%, tổng lỗi theo định nghĩa metric **không vượt 60 attempts**. Nhưng metric cần quyết định rõ 429 do rate-limit theo contract, cancellations do user và test harness errors có được tính trong error budget này hay báo ở bucket riêng.

Không thay đổi bucket lỗi sau khi thấy kết quả để “đạt SLO”. Chốt classification **trước khi chạy**.

## 28. Thiết kế workload mix giống hành vi thực

Không nên dùng mỗi GET P-42 từ một connection/cache rồi kết luận API order system có capacity cao. Một workload hợp lý có thể gồm:

| Nhóm request | Tỷ lệ ví dụ | Dữ liệu | Đặc điểm |
|---|---:|---|---|
| GET product detail | 70% | 1.000 product IDs đã seed | Read-heavy, cache hot/cold phân bố |
| GET product search | 15% | Query đa dạng có kiểm soát | Index/search DB behavior |
| POST tạo đơn | 10% | Key duy nhất, product stock sandbox | Write/transaction và idempotency |
| GET order status | 5% | Order IDs từ fixture/job | Read-after-write và eventual consistency |

**Tỷ lệ là giả định**, cần thay bằng traffic thực. Nếu chạy 1.000 requests/s với 10% POST, đó là **100 POST attempts/s**, có thể tạo **30.000 orders trong 5 phút** nếu tất cả thành công. Vì vậy phải lập kế hoạch cleanup/storage/DB quota **trước khi chạy**.

### Distribution quan trọng hơn tổng count

- Product IDs có thể có phân bố hot keys (một số sản phẩm được đọc thường xuyên).
- Payload sizes có thể là 1 KB, 10 KB, 1 MB tùy route.
- Authentication có thể cần token refresh, session cookies hoặc scopes khác.
- Write traffic có tính contention; không được dùng 100% unique products nếu production thường tranh cùng tồn kho.
- Một số GET đi qua cache/CDN, một số bypass; cần báo **cache hit/miss**.

**Không dựa vào POST random với quantity=0 để tạo 100% HTTP 422 rồi xem đó là load capacity của order creation.** Negative workload có ích cho rate-limit/error handling, nhưng không thay workload ghi dữ liệu thành công.

## 29. Warm-up, ramp-up, steady-state, recovery

```mermaid
flowchart LR
    A["Preflight: seed data, validate correctness"] --> B["Warm-up: JIT, pool, cache"]
    B --> C["Ramp-up: tăng dần arrival rate"]
    C --> D["Steady-state: giữ tải và thu metrics"]
    D --> E["Ramp-down: ngừng tạo requests mới"]
    E --> F["Recovery: queue/CPU/DB trở về mức ổn định"]
    F --> G["Cleanup: hủy test resources và báo cáo"]
```

### Vì sao cần warm-up?

- Java JIT compilation, class loading và connection pool có thể làm cold-start chậm.
- Cache cold và cache warm có đặc tính khác nhau.
- TLS session/connection reuse, HTTP/2 multiplex và DNS caching ảnh hưởng latency.
- Database plan cache và thread pools có thể chưa ổn định.

Không âm thầm loại bỏ cold-start nếu UX thực tế cần đáp ứng cold-start; có thể **báo riêng** cold-start test và steady-state test. Điều sai là trộn hai loại rồi diễn giải một p95 như thể chúng giống nhau.

### Cần theo dõi recovery

Một hệ thống vẫn phục vụ được 100 RPS ở cuối test nhưng có queue 2 triệu messages và DB backlog tăng liên tục **không thể coi bền vững**. Sau ramp-down, đo queue drain time, resource recovery, error count và stalled jobs.

## 30. Coordinated omission, retries và cách số liệu bị đẹp giả

**Coordinated omission** xảy ra khi load generator **ngừng phát requests đúng lúc server chậm** (đặc biệt trong closed-loop) nhưng báo latency dựa trên các requests đã phát/hoàn thành, che mất độ chờ mà arrival schedule thực tế đáng lẽ có.

Ví dụ:

- Mục tiêu hệ thống nhận 100 requests/s đều đặn.
- Server bị stall 5 giây.
- Closed-loop 10 workers đều đang chờ nên **không phát 500 requests mới** trong 5 giây.
- Kết quả load tool có thể không phản ánh đầy đủ backlog/latency của traffic open-loop giả định.

### Hướng xử lý

1. Chọn load model phù hợp thực tế (open arrival rate hoặc closed user sessions).
2. Có metrics **scheduled vs started vs completed** requests.
3. Nếu tool hỗ trợ, dùng correction/coordinated-omission-aware latency histograms và nói rõ phương pháp.
4. Ghi timeout, dropped/queued starts, saturation cùng p95/p99.
5. Bảo đảm load generator không phải bottleneck CPU/network của chính nó.

### Retry amplification

Nếu 100 logical operations/s mỗi cái trung bình retry thêm 2 lần khi 503, upstream có thể thấy **300 HTTP requests/s**. Load test phải đo cả:

- **Logical transaction arrival rate**.
- **Actual HTTP attempt rate** sau redirects/retries.
- Success/error/cost theo transaction **và** theo attempt.

Không tự động retry POST vô hạn để kéo goodput lên; có thể khiến DB ghi trùng hoặc hệ thống đang nghẽn tệ hơn.

## 31. Java: dựng server fixture trên localhost cho cả protocol và business tests

Để test **không phụ thuộc dịch vụ bên ngoài**, dùng `com.sun.net.httpserver.HttpServer` thuộc module JDK `jdk.httpserver`. Ví dụ dưới chủ yếu minh họa HTTP contract và idempotency trong **sandbox 127.0.0.1:8115**; đây **không phải** implementation thương mại đã có authentication, persistence hay transaction thật.

Endpoints:

| Endpoint | Mục đích | Response |
|---|---|---|
| `GET /v1/products/P-42` | Seeded product | `200` JSON, `ETag` |
| GET trên với `If-None-Match: "p42-v7"` | Conditional cache | `304` no body |
| `POST /v1/orders` payload hợp lệ | Tạo order theo key | `201`, `Location` và JSON |
| Cùng idempotency key + payload | Replay | Cùng order ID, không tạo thêm |
| Cùng key + payload khác | Conflict | `409` |
| `quantity=0` | Negative business case | `422`, không ghi order |
| `GET /v1/orders/{id}` | Read-after-write | `200` JSON với ID tương ứng |

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ShopFixtureServer {
    private static final String PRODUCT_JSON =
        "{\"id\":\"P-42\",\"price\":120000," +
        "\"currency\":\"VND\",\"available\":true}";
    private static final String VALID_ORDER =
        "{\"productId\":\"P-42\",\"quantity\":2}";
    private static final String INVALID_ORDER =
        "{\"productId\":\"P-42\",\"quantity\":0}";
    private static final Map<String, Order> ORDERS =
        new ConcurrentHashMap<>();
    private static final AtomicInteger NEXT = new AtomicInteger(501);

    private static final class Order {
        final String id;
        final String payload;
        Order(String id, String payload) {
            this.id = id;
            this.payload = payload;
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8115), 0);
        server.createContext("/v1/products/P-42",
            ShopFixtureServer::product);
        server.createContext("/v1/orders",
            ShopFixtureServer::orders);
        server.start();
        System.out.println("Fixture: http://127.0.0.1:8115");
        System.out.println("Stop with Ctrl+C");
    }

    private static void product(HttpExchange ex) throws IOException {
        try {
            if (!ex.getRequestMethod().equals("GET")) {
                ex.getResponseHeaders().set("Allow", "GET");
                respond(ex, 405, "", "text/plain");
                return;
            }
            String accept = ex.getRequestHeaders()
                .getFirst("Accept");
            if (accept != null &&
                !accept.contains("application/json") &&
                !accept.contains("*/*")) {
                respond(ex, 406, "", "text/plain");
                return;
            }
            ex.getResponseHeaders().set("ETag", "\"p42-v7\"");
            ex.getResponseHeaders().set("Cache-Control",
                "private, max-age=60");
            if ("\"p42-v7\"".equals(ex.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                ex.sendResponseHeaders(304, -1);
                return;
            }
            respond(ex, 200, PRODUCT_JSON,
                "application/json; charset=utf-8");
        } finally {
            ex.close();
        }
    }

    private static void orders(HttpExchange ex) throws IOException {
        try {
            String path = ex.getRequestURI().getPath();
            if (path.startsWith("/v1/orders/")) {
                if (!ex.getRequestMethod().equals("GET")) {
                    respond(ex, 405, "", "text/plain");
                    return;
                }
                String id = path.substring("/v1/orders/".length());
                for (Order order : ORDERS.values()) {
                    if (order.id.equals(id)) {
                        respond(ex, 200, orderJson(order),
                            "application/json; charset=utf-8");
                        return;
                    }
                }
                respond(ex, 404, "", "text/plain");
                return;
            }
            if (!path.equals("/v1/orders") ||
                    !ex.getRequestMethod().equals("POST")) {
                respond(ex, 405, "", "text/plain");
                return;
            }
            String type = ex.getRequestHeaders()
                .getFirst("Content-Type");
            if (type == null ||
                !type.toLowerCase().startsWith("application/json")) {
                respond(ex, 415, "", "text/plain");
                return;
            }
            String key = ex.getRequestHeaders()
                .getFirst("Idempotency-Key");
            if (key == null || key.isBlank() || key.length() > 120) {
                respond(ex, 400, "", "text/plain");
                return;
            }
            byte[] bytes;
            try (InputStream in = ex.getRequestBody()) {
                bytes = in.readNBytes(2049); // Bounded demo body.
            }
            if (bytes.length > 2048) {
                respond(ex, 413, "", "text/plain");
                return;
            }
            String body = new String(bytes, StandardCharsets.UTF_8);
            if (body.equals(INVALID_ORDER)) {
                respond(ex, 422, "", "text/plain");
                return;
            }
            if (!body.equals(VALID_ORDER)) {
                respond(ex, 400, "", "text/plain");
                return;
            }
            Order prior = ORDERS.get(key);
            if (prior == null) {
                Order candidate = new Order(
                    "O-" + NEXT.getAndIncrement(), body);
                Order raced = ORDERS.putIfAbsent(key, candidate);
                prior = raced == null ? candidate : raced;
            }
            if (!prior.payload.equals(body)) {
                respond(ex, 409, "", "text/plain");
                return;
            }
            ex.getResponseHeaders().set(
                "Location", "/v1/orders/" + prior.id);
            respond(ex, 201, orderJson(prior),
                "application/json; charset=utf-8");
        } finally {
            ex.close();
        }
    }

    private static String orderJson(Order order) {
        return "{\"id\":\"" + order.id + "\"," +
            "\"total\":240000,\"currency\":\"VND\"," +
            "\"status\":\"CREATED\"}";
    }

    private static void respond(HttpExchange ex, int status,
            String text, String type) throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", type);
        if (bytes.length == 0) {
            ex.sendResponseHeaders(status, -1);
        } else {
            ex.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        }
    }
}
```

### Giới hạn của fixture server

- Chỉ hoạt động trong JVM process, **không lưu DB**; sau khi restart, state mất.
- Parser “JSON” chỉ so **hai chuỗi fixture cố định**; trong production phải dùng JSON parser và schema validation thật.
- Không có auth, TLS, audit, input hardening, persistent storage, business transaction hay distributed idempotency.
- Header `Accept` được kiểm tra đơn giản, không phải thuật toán content negotiation tổng quát.
- Một order ID bị **nhảy số** do hai requests race trước `putIfAbsent` không phải đơn hàng trùng; fixture chỉ dùng để minh họa key uniqueness.
- Endpoint `/v1/orders/...` không bảo vệ quyền truy cập; **không đưa code này ra ngoài localhost**.
- HTTP server nhận request path qua URI đã parse; không dùng nó để kiểm tra raw URL ambiguities, malformed chunked hoặc HTTP/2/H3 wire protocol.

**Mục đích sư phạm:** test code có thể gửi requests thật tới một HTTP endpoint ổn định, nhưng **phạm vi assertions và ý nghĩa PASS vẫn phải được ghi rõ**.

## 32. Java 11+ HttpClient: protocol smoke tests và business assertions

Chạy fixture server ở mục 31, sau đó chạy client test độc lập trong cùng máy:

```bash
javac --add-modules jdk.httpserver ShopFixtureServer.java
java --add-modules jdk.httpserver ShopFixtureServer
```

Ở terminal khác, lưu lớp sau thành `LayeredApiChecks.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class LayeredApiChecks {
    private static final String ROOT = "http://127.0.0.1:8115";
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    public static void main(String[] args) throws Exception {
        HttpRequest product = HttpRequest.newBuilder()
            .uri(URI.create(ROOT + "/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET().build();
        HttpResponse<String> p = CLIENT.send(
            product, HttpResponse.BodyHandlers.ofString());

        // Protocol/API-contract assertions.
        check(p.statusCode() == 200, "GET must return 200");
        check(p.headers().firstValue("Content-Type")
            .orElse("").startsWith("application/json"),
            "JSON media type required");
        check(p.headers().firstValue("ETag")
            .orElse("").equals("\"p42-v7\""), "ETag");

        // Demo business assertion. Production: parse JSON by schema.
        check(p.body().contains("\"id\":\"P-42\""),
            "Wrong product id");
        check(p.body().contains("\"price\":120000"),
            "Wrong price");
        check(p.body().contains("\"currency\":\"VND\""),
            "Wrong currency");

        HttpRequest conditional = HttpRequest.newBuilder()
            .uri(product.uri())
            .timeout(Duration.ofSeconds(5))
            .header("If-None-Match", "\"p42-v7\"")
            .GET().build();
        HttpResponse<byte[]> cached = CLIENT.send(
            conditional, HttpResponse.BodyHandlers.ofByteArray());
        check(cached.statusCode() == 304, "Expected 304");
        check(cached.body().length == 0, "304 must have no body");

        String requestJson =
            "{\"productId\":\"P-42\",\"quantity\":2}";
        String key = "lesson-" + System.nanoTime();
        HttpRequest order = HttpRequest.newBuilder()
            .uri(URI.create(ROOT + "/v1/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", key)
            .POST(HttpRequest.BodyPublishers.ofString(requestJson))
            .build();
        HttpResponse<String> created = CLIENT.send(
            order, HttpResponse.BodyHandlers.ofString());
        check(created.statusCode() == 201,
            "Expected Created");
        String location = created.headers()
            .firstValue("Location")
            .orElseThrow(() -> new AssertionError(
                "Missing Location"));
        check(location.startsWith("/v1/orders/O-"),
            "Bad Location");
        check(created.body().contains("\"total\":240000"),
            "Wrong order total");
        check(created.body().contains("\"status\":\"CREATED\""),
            "Wrong initial order status");

        HttpResponse<String> replay = CLIENT.send(
            order, HttpResponse.BodyHandlers.ofString());
        check(replay.statusCode() == 201,
            "Replay outcome changed");
        check(replay.headers().firstValue("Location")
            .orElse("").equals(location),
            "Duplicate order created on replay");

        HttpRequest readBack = HttpRequest.newBuilder()
            .uri(URI.create(ROOT + location))
            .timeout(Duration.ofSeconds(5))
            .GET().build();
        HttpResponse<String> read = CLIENT.send(
            readBack, HttpResponse.BodyHandlers.ofString());
        check(read.statusCode() == 200, "Read-after-write");
        check(read.body().equals(created.body()),
            "Persisted order mismatch");

        HttpRequest badQuantity = HttpRequest.newBuilder()
            .uri(order.uri())
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "bad-" + System.nanoTime())
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"productId\":\"P-42\",\"quantity\":0}"))
            .build();
        HttpResponse<String> rejected = CLIENT.send(
            badQuantity, HttpResponse.BodyHandlers.ofString());
        check(rejected.statusCode() == 422,
            "Quantity 0 must be rejected");

        System.out.println("PROTOCOL checks: PASS");
        System.out.println("BUSINESS checks: PASS");
        System.out.println("LOAD checks: NOT RUN");
    }
}
```

Chạy:

```bash
javac LayeredApiChecks.java
java LayeredApiChecks
```

### Vì sao ví dụ không báo “LOAD PASS”?

Chương trình chỉ thực hiện một số requests tuần tự để minh họa:

- Kiểm tra status/media type/ETag/304/no-body, có tính **giao thức/contract**.
- Kiểm tra ID, total, state, idempotency và đọc lại order, có tính **nghiệp vụ**.
- **Không tạo workload có lịch, concurrency, duration hoặc SLO**: tuyệt đối không thể coi là load test.

Vì server fixture dùng chuỗi JSON cố định và không có DB thật, **đây là smoke test tự chứa** chứ không phải bằng chứng rằng service production xử lý đúng mọi schema/transaction. Trong production hãy dùng JSON parser, independent domain data oracle, auth và test environment có persistence thật.

### Về `status 304` trong `HttpClient`

Java HttpClient trả final response `304` và body rỗng; bản thân ví dụ không có HTTP cache đầy đủ. Ứng dụng thực phải gắn validator với **stored representation đúng variant**, xử lý headers mới và expiration theo cache rules. Test `304` không chứng minh hệ thống cache đang hoạt động end-to-end.

## 33. `curl`: tách một protocol assertion khỏi business assertion

Với fixture server đang chạy ở `127.0.0.1:8115`:

```bash
# 1) Nhìn status, Content-Type và ETag:
curl --http1.1 -i http://127.0.0.1:8115/v1/products/P-42

# 2) Conditional GET: test status 304 và không body:
curl --http1.1 -i \
  -H 'If-None-Match: "p42-v7"' \
  http://127.0.0.1:8115/v1/products/P-42

# 3) Tạo đơn với key do test cấp:
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-001' \
  --data-binary '{"productId":"P-42","quantity":2}' \
  http://127.0.0.1:8115/v1/orders

# 4) Gửi lại cùng key + payload: kiểm tra Location không đổi.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-001' \
  --data-binary '{"productId":"P-42","quantity":2}' \
  http://127.0.0.1:8115/v1/orders

# 5) Quantity 0: negative business test.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-invalid-001' \
  --data-binary '{"productId":"P-42","quantity":0}' \
  http://127.0.0.1:8115/v1/orders
```

**Ghi chú:** Sau khi chạy lại server process, bộ nhớ idempotency key được reset. Nếu muốn chạy nhiều lượt trong cùng process mà dữ liệu test độc lập, dùng key mới/unique test run. Đừng dùng key của người dùng thật.

### Assertion khác nhau dù dùng cùng output

Với POST thành công:

- **Giao thức/API contract:** status 201, `Location` là path thích hợp, `Content-Type: application/json` và response body parse được.
- **Nghiệp vụ:** `total=240000`, status CREATED, một order ID, đọc lại resource khớp.
- **Tải:** hoàn toàn chưa được kiểm tra nếu chỉ gọi một lần bằng curl.

### Khi cần xuất status để script đọc

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'http_code=%{http_code}\n' \
  http://127.0.0.1:8115/v1/products/P-42
```

Trên Windows PowerShell có thể dùng `curl.exe`; `/dev/null` ở ví dụ shell Unix cần thay bằng thiết bị/đường dẫn phù hợp trên Windows. **Không đồng nhất HTTP code với exit status của curl**: một response 404 có thể không làm curl exit nonzero nếu không có tùy chọn xử lý error, còn lỗi connection có thể không có HTTP status.

### Không dùng `curl -I` để kiểm tra body GET

`curl -I` gửi HEAD. HEAD **không có response content**, dù `Content-Length` có thể biểu thị hypothetical GET. Muốn test body/JSON/full framing phải dùng GET thực và đọc body.

## 34. Kịch bản tải có giới hạn bằng k6: đo read path và business correctness

Đây là ví dụ cho một công cụ load testing phổ biến, chỉ chạy khi **k6 đã được cài trong môi trường thử nghiệm**. Bài học **không yêu cầu** tải/cài hoặc chạy lệnh vào hệ thống ngoài quyền kiểm thử.

Để tránh sinh hàng chục nghìn orders trong fixture, workload đầu tiên **chỉ đọc sản phẩm** với arrival rate thấp và giới hạn rõ:

```javascript
import http from "k6/http";
import { check } from "k6";
import { Rate } from "k6/metrics";

const businessOk = new Rate("business_ok");

export const options = {
  scenarios: {
    product_reads: {
      executor: "constant-arrival-rate",
      rate: 20,                  // 20 scheduled iterations / second
      timeUnit: "1s",
      duration: "30s",
      preAllocatedVUs: 5,
      maxVUs: 25,
      gracefulStop: "5s"
    }
  },
  thresholds: {
    http_req_duration: ["p(95)<300"],
    http_req_failed: ["rate<0.01"],
    business_ok: ["rate>0.995"]
  }
};

const url = "http://127.0.0.1:8115/v1/products/P-42";

export default function () {
  const response = http.get(url, {
    headers: { Accept: "application/json" },
    timeout: "3s",
    tags: { route: "product_detail" }
  });

  let data = null;
  try {
    data = response.json();
  } catch (_) {
    // Parse error được tính business failure, không bỏ qua.
  }
  const mediaType =
    response.headers["Content-Type"] || "";
  const valid = response.status === 200 &&
    mediaType.includes("application/json") &&
    data !== null &&
    data.id === "P-42" &&
    data.price === 120000 &&
    data.currency === "VND" &&
    data.available === true;

  check(response, {
    "HTTP status 200": r => r.status === 200,
    "product business fields correct": () => valid
  });
  businessOk.add(valid);
}
```

Chỉ chạy sau khi **Java fixture server đã được khởi động**, trong môi trường địa phương được phép:

```bash
k6 run load-products.js
```

### Vì sao script này chưa chứng minh service production chịu tải?

- Chỉ chạy **localhost** trên cùng máy, với dữ liệu trả từ memory.
- Chỉ có **một sản phẩm** và gần như không có DB, cache/edge thực, auth, TLS, nhiều kích thước payload hay phân bố hot keys.
- Duration 30 giây quá ngắn để kiểm tra soak/leaks.
- Arrival rate 20/s và p95 300 ms là **giá trị minh họa**, không phải SLO production.
- k6 cần đủ VUs; khi capacity của **load generator** không đủ, metric về dropped iterations/độ trễ start phải được báo.
- Script kiểm tra JSON và giá, nhưng không xác minh toàn bộ logic inventory/order creation.

**Do đó chỉ có thể kết luận:** fixture GET path đáp ứng bài test **trong điều kiện đã ghi rõ**, nếu thresholds và assertions đạt. Không suy ra concurrency/capacity production.

### Lưu ý về Docker và loopback

Nếu chạy k6 trong container riêng, `127.0.0.1` của container **không phải** máy host chạy Java server. Cần cấu hình networking phù hợp trong môi trường được phép; không sửa URL sang một endpoint công khai chỉ để test “chạy được”.

## 35. Load test cho POST phải kiểm soát side effects và dữ liệu

Mở rộng workload sang tạo đơn không phải chỉ đổi `http.get` thành `http.post`:

1. **Mỗi logical order cần key riêng**, trừ khi cố ý test replay.
2. Product inventory/stock phải được seed theo khối lượng POST dự kiến.
3. Account/token sandbox phải có quyền hợp lệ nhưng không dùng credentials thật.
4. DB/storage capacity phải đủ để không tạo artefact quá hạn hoặc phá các tests khác.
5. Test phải xác nhận **total/status/order ID**, không chỉ status 201.
6. Cần kiểm tra **dedup/idempotency** dưới concurrency.
7. Sau test, đếm orders thực so với successful logical transactions và cleanup.
8. Với retry/timeout, phân biệt operation chưa rõ kết quả và request đã thất bại.

### Một đoạn mẫu POST nhỏ có unique key

```javascript
// Mảnh mã k6 minh họa, dùng trong một scenario write được phép.
// Không dùng để bắn tải vào production.
const key = "load-" + __VU + "-" + __ITER;
const payload = JSON.stringify({
  productId: "P-42",
  quantity: 2
});
const res = http.post(
  "http://127.0.0.1:8115/v1/orders",
  payload,
  {
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": key
    }
  }
);
// Phải validate status/Location, JSON, total và đối soát DB/state
// trước khi công bố business-goodput.
```

`__VU`/`__ITER` là các biến bối cảnh k6 hữu ích cho demo, nhưng unique key thật cần gắn thêm **run ID** khi có nhiều runs hoặc agents, vì cùng VU/iteration có thể lặp ở lần chạy khác. Nếu chạy phân tán, dùng ID generation phù hợp toàn cụm.

### Kiểm tra áp lực hệ thống downstream

Một POST thành công có thể tạo:

- Transaction DB.
- Message/outbox event.
- Thao tác inventory lock/update.
- Audit log, search index hoặc notification asynchronous.

**Response 201 nhanh không chứng minh toàn bộ side effects đã xử lý xong**, đặc biệt khi queue tích backlog. Cần đo eventual consistency lag, queue age, failures/DLQ và đối chiếu số orders đã commit.

## 36. Quan sát performance và định vị bottleneck theo tầng

```mermaid
flowchart LR
    U["Load generator"] --> C["Client/HTTP stack"]
    C --> E["Edge/CDN"]
    E --> G["Gateway / API"]
    G --> S["Business service"]
    S --> D["Database / cache / queue"]
```

| Vị trí | Metrics/telemetry nên có | Lỗi dễ nhầm |
|---|---|---|
| Generator | Scheduled/started/completed, CPU, network, dropped iterations | Generator nghẽn nhưng đổ lỗi server |
| Client HTTP | DNS/connect/TLS, time to headers, body read time, timeouts, retries | Chỉ đo response headers, không đọc body |
| Edge/CDN | Cache-hit/miss, compression, 304, 429, request size | Cache nóng khiến origin hầu như không chịu tải |
| Gateway | Route, upstream latency, 502/504, connection pools, request buffering | Trộn gateway error với business 500 |
| App service | p95/p99, thread/event loop, GC, CPU, heap, connection queue | Latency thấp nhưng callback/queue chưa xử lý xong |
| Database | Query p95, locks, pool wait, deadlocks, CPU/IO | Dồn contention vào một product ID |
| Queue/worker | Enqueue/dequeue rate, queue age/depth, DLQ | HTTP 202/201 nhanh nhưng backlog tăng |
| Business store | Orders created, duplicate count, inventory consistency | Throughput cao nhưng dữ liệu sai |

### Dùng correlation ID

Một logical transaction có thể gồm GET, redirect, POST, retries, DB transaction và events. Gắn **correlation ID** vào logs/traces để đối chiếu nguyên nhân. Không log token/cookie hoặc raw đơn hàng nhạy cảm để “làm rõ”.

### So sánh cold/warm, H1/H2 và gzip/identity phải có kiểm soát

Chỉ đổi **một biến chính mỗi lần** nếu muốn so quan hệ nhân–quả. Thay cache hit ratio, HTTP version, số instance và dataset cùng lúc có thể tạo khác biệt latency nhưng không xác định nguyên nhân.

## 37. Test pipeline: chạy lớp nào lúc nào?

Một pipeline có thể tổ chức như sau:

```mermaid
flowchart TD
    A["Commit / PR"] --> B["Unit domain rules + static checks"]
    B --> C["Component API / protocol smoke"]
    C --> D["Contract/integration tests trên sandbox"]
    D --> E["End-to-end business flows ít ca nhưng sâu"]
    E --> F{"Release candidate?"}
    F -- "Có" --> G["Controlled load / capacity tests"]
    F -- "Không" --> H["PR gate hoàn tất"]
    G --> I["Review SLO, correctness, resource, changes"]
    I --> J["Decision / deploy gate theo chính sách"]
```

### Ví dụ phân bổ

| Giai đoạn | Tests chính | Tần suất gợi ý |
|---|---|---|
| Local developer | Unit/domain + fast HTTP smoke | Mỗi thay đổi |
| Pull request | Protocol invariants + business contract + focused integration | Mỗi PR |
| Nightly | Nhiều edge cases, redirect/cache, concurrency correctness | Theo lịch team |
| Release candidate | Load steady-state, spike, cold/warm caches, resource monitoring | Trước release quan trọng |
| Post-deploy | Synthetic probes có tải nhẹ, health và business smoke | Có kiểm soát |
| Production observability | SLO/error/latency/goodput traces | Liên tục, **không phải load tấn công production** |

**Không nhất thiết chạy load 2 giờ trong mọi pull request.** Một smoke test protocol/business nhanh nên chặn lỗi cơ bản sớm; performance tests nặng cần dedicated environment và quy trình riêng để tránh flaky/noisy gating.

### Khi nào load test “pass” nhưng vẫn không release?

Ví dụ p95=200 ms đạt ngưỡng 300 ms, nhưng:

- Có 2 orders trùng do retry.
- 304 trả sai version và làm cache hiển thị giá cũ.
- Tỷ lệ 5xx tăng đột biến sau ramp-down.
- Queue depth tăng không hồi phục.

**Một gate tổng thể** cần kiểm tra **correctness + error budget + capacity + security** theo chính sách; không chỉ một percentile.

## 38. Phân loại failure để tìm đúng lớp nguyên nhân

Một kết quả lỗi nên ghi được **test intent, observed result, expected result và vị trí đầu tiên phát hiện lỗi**.

| Quan sát | Lớp phát hiện đầu tiên thường là | Bước chẩn đoán |
|---|---|---|
| HTTP 200 nhưng CL khai 100, chỉ nhận 70 bytes | Giao thức/transport | Kiểm tra HTTP framing, origin/proxy disconnect |
| HTTP 200, body đúng length nhưng gzip lỗi | Representation/content coding | Kiểm tra encoded bytes, decoder, gateway transcoding |
| HTTP 200, JSON parse được, giá P-42 sai | Nghiệp vụ | Fixture/version/DB cache, không đổ lỗi chunked |
| HTTP 201, tạo hai orders với cùng key | Nghiệp vụ/idempotency | Dedup store, concurrent race, retry policy |
| HTTP 304 có body | Giao thức | Conditional response handling |
| GET trả stale product vì dùng cache cũ | Business/cache contract | ETag invalidation, selected representation |
| p95 1.200 ms ở tải mục tiêu 100/s | Tải | CPU/DB/network/queue/generator metrics |
| p95 đẹp nhưng 30% requests timeout không được đếm | Load measurement | Sampling, timeout bucket, coordinated omission |
| 503 tăng khi cache bypass | Tải/capacity | Cache miss/origin saturation |
| Post-load DB backlog tăng liên tục | Tải/operational recovery | Queue, worker throughput và resource leak |
| User B xem được order A | Nghiệp vụ/security | Authz, object ownership, data exposure |
| Curl nhận no status và connection reset | Transport/protocol | Không bịa HTTP 500 khi chưa có final response |
| Redirect POST tạo hai orders | Protocol/client follow + business | Request replay, idempotency, redirects |
| Load generator CPU 100% rồi dropped iterations | Test harness | Scaling generator, không suy service đã đạt max capacity |

### Một flow chẩn đoán thực dụng

```mermaid
flowchart TD
    A["Test thất bại"] --> B{"Có HTTP final response hợp lệ và body complete?"}
    B -- "Không" --> C["Kiểm tra network, framing, status, proxy và timeout"]
    B -- "Có" --> D{"Response media type/schema/contract đúng?"}
    D -- "Không" --> E["Protocol/API contract mismatch"]
    D -- "Có" --> F{"Business invariant và side effects đúng?"}
    F -- "Không" --> G["Domain/business correctness"]
    F -- "Có" --> H{"Có workload và SLO đã định nghĩa?"}
    H -- "Không" --> I["Functional PASS; chưa kết luận load"]
    H -- "Có" --> J{"Latency, goodput, errors, saturation đạt?"}
    J -- "Không" --> K["Performance/capacity issue"]
    J -- "Có" --> L["PASS trong điều kiện thử đã ghi"]
```

**Đây là phân luồng theo điểm quan sát, không khẳng định nguyên nhân gốc luôn nằm đúng layer.** Một proxy bug có thể làm lỗi business JSON; một DB deadlock có thể biểu hiện là HTTP 504. Khi triage, bắt đầu ở lớp phát hiện rồi đi qua traces tới root cause.

### Những thông tin cần kèm theo failure report

- Test ID, lớp chính, test run ID và environment/version.
- Request method, route, expected status/headers/schema/invariants.
- HTTP version, cache hit/miss, redirect count và status thực.
- Error type: `HTTP_INCOMPLETE`, `PARSER_ERROR`, `BUSINESS_MISMATCH`, `TIMEOUT`, `SLO_BREACH`...
- Correlation ID, timing, byte count và metrics liên quan.
- Nếu dưới tải: request rate, VUs/concurrency, duration, load model, error bucket, p95/p99 và generator health.
- Fixture state/version, cleanup status và khả năng tái hiện.

**Không đưa raw credentials hoặc dữ liệu khách hàng vào bug report để làm evidence.** Dùng synthetic payload, redacted traces và IDs không nhạy cảm.

## 39. Ma trận 36 tình huống thử nghiệm để thực hành phân lớp

Ký hiệu **P** = giao thức/API contract, **B** = nghiệp vụ, **L** = tải. Một dòng có thể liên quan nhiều lớp, nhưng cột **Mục tiêu chính** quyết định cách đánh giá PASS.

| ID | Mục tiêu chính | Bài thử | Assertion trọng tâm |
|---|---|---|---|
| T01 | P | GET P-42 | 200, JSON media type, body complete |
| T02 | B | GET P-42 | ID, price 120000, currency VND, available true |
| T03 | P | Conditional GET đúng ETag | 304 no body |
| T04 | B | ETag thay sau update | Không hiển thị stale price |
| T05 | P | HEAD product | Response không content, metadata phù hợp |
| T06 | P | POST không Content-Type đúng contract | 415/validation theo API |
| T07 | B | POST quantity=2 | Total=240000, state CREATED, một order |
| T08 | B | POST quantity=0 | 422, không tạo order |
| T09 | B | POST quantity>10 | Error theo rule, không tạo order |
| T10 | B | Replay same key + payload | Không duplicate order |
| T11 | B | Same key, payload khác | Conflict theo contract, không tạo outcome mới |
| T12 | P+B | POST 201 + Location | Path hợp lệ, GET resource khớp body |
| T13 | P | Redirect 307/308 | Preserve method/body khi follow |
| T14 | B | Redirect/retry POST | Không tạo hai orders cho một operation |
| T15 | P | GET `Accept: application/json` | Representation đúng format |
| T16 | P | GET gzip | Content decoding hợp lệ; CL ở encoded layer |
| T17 | P | H1 CL thiếu bytes | Incomplete body |
| T18 | P | H1 chunked thiếu terminal chunk | Incomplete framing |
| T19 | P | H2 reset trước END_STREAM | Không full success |
| T20 | P | H3 stream error | Không full success |
| T21 | P | CL + TE trong H1 malformed | Không message desync |
| T22 | P | `204`/`304` no body | Không parse content giả |
| T23 | B/security | User A đọc order user B | Bị từ chối, không lộ dữ liệu |
| T24 | B | Hai buyer tranh stock=1 | Không oversell/double reserve |
| T25 | B | Payment callback lặp | Không nhân đôi thanh toán |
| T26 | P+B | POST body bị ngắt | Không commit request incomplete |
| T27 | L | GET steady 100 req/s | p95/error/goodput đạt SLO minh họa |
| T28 | L | GET spike 100→300 req/s | Có chính sách degrade/recover |
| T29 | L | Cold cache vs warm cache | So p95 và origin rate có phân tầng |
| T30 | L | Read 50 req/s trong 2h | Không leak/queue buildup đáng kể |
| T31 | L+B | POST 10 operations/s | Goodput, totals, duplicate count và DB saturation |
| T32 | L | Retry under 503/timeout | Không amplification vô hạn |
| T33 | L | Generator VU/CPU saturation | Dropped starts được báo, không “đạt capacity” giả |
| T34 | P+L | Redirect under load | Đếm logical transaction vs HTTP attempts |
| T35 | B+L | Job 202, queue backlog | Job outcome đúng, completion latency/age |
| T36 | P+B+L | End-to-end order path với tải kiểm soát | HTTP complete + invariants + SLO đạt |

### Không phải chạy cả 36 trường hợp ở mỗi pull request

Lựa chọn bộ **smoke tests nhanh** cho PR, bộ contract/integration rộng hơn cho nightly, và các bài performance dài cho release/capacity review. Mỗi test phải có owner, expected, test data, timeout và môi trường phù hợp.

## 40. Những anti-patterns khi kiểm thử giao tiếp

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| Chỉ `assert status == 200` | Không biết body, business hay performance | Assertions theo từng lớp |
| Mọi status 2xx đều là business success | 202 chưa hoàn tất job, 204 không có body | Đọc semantics và contract |
| Mọi 4xx đều là protocol failure | Negative test 422 có thể expected | Oracle theo test case |
| Đọc `HEAD` như `GET` body | HEAD không có content | Test headers riêng |
| Coi 304 là JSON rỗng lỗi | 304 không có response body | Test cache behavior |
| So Content-Length với Java String length | UTF-8 và compression khác bytes/chars | So đúng byte layer |
| Chunked mỗi chunk là một NDJSON record | Framing khác record delimiters | Line parser tăng dần |
| Dùng mock trả JSON mà gọi là end-to-end | Bỏ qua HTTP gateway/DB thật | Ghi rõ phạm vi test |
| Hardcode order ID O-501 giữa runs | Fixture thay đổi/parallel gây flaky | Capture Location, unique run ID |
| Replay POST khác key rồi gọi là idempotency test | Có thể tạo resource mới hợp lệ | Replay cùng key/payload |
| Không cleanup order sau test | State leak, DB quá tải | Staging, TTL, cleanup |
| Dùng production account/data để load | Gây rủi ro an ninh/kinh doanh | Sandbox riêng |
| Gửi malformed framing tới dịch vụ bên ngoài | Rủi ro request smuggling/đứt hạ tầng | Controlled local test |
| Chạy 1 request rồi nói “p95 tốt” | Không có distribution/workload | Workload có duration, samples |
| Chỉ nhìn average latency | Không phản ánh tail | p50/p95/p99 và timeouts |
| Bỏ failed/timeouts khỏi latency báo cáo | Làm SLO đẹp giả | Error/completion rate đi kèm |
| Nhầm 100 VUs với 100 RPS | Think time/latency thay arrival | Báo VUs, arrival và actual HTTP RPS |
| Closed-loop nhưng báo chịu 1.000 req/s cố định | Rate giảm khi service chậm | Chọn arrival model đúng |
| Load script 100% GET cache-hot | Không kiểm tra DB/write path | Workload mix hợp lý |
| POST mỗi VU dùng cùng idempotency key | Thay 100 operations bằng một replay | Unique per intended operation |
| Ignore 429/503 vì “bình thường dưới tải” | Có thể che capacity failure | Chốt error bucket trước |
| Retry vô hạn để che errors | Amplification/duplicate | Bounded retry và idempotency |
| p95 đạt nhưng queue sâu tăng | Không bền vững | Resource + recovery metrics |
| Benchmark trên localhost rồi suy capacity production | Network, TLS, DB khác thực tế | Ghi environment và giới hạn |
| Đổi dataset/cache/instance cùng lúc | Không biết thay đổi nào ảnh hưởng | Controlled A/B có căn cứ |
| Load generator tự quá tải | Dữ liệu đo sai | Monitor generator và dropped starts |
| Thay ngưỡng SLO sau khi xem kết quả | Mất tính khách quan | Review/approve trước test |
| Treat “test flaky” bằng cách tăng sleep bừa | Che race và timeout design | Poll có deadline, isolation |

## 41. Tổ chức báo cáo kết quả sao cho ba lớp không lẫn nhau

Một báo cáo ngắn gọn có thể có mẫu:

```text
RUN ID: communication-2026-11-29-demo
ENV: sandbox, build X, seeded P-42 v7
PROTOCOL:
  - GET 200/Content-Type/ETag: PASS
  - Conditional 304 no body: PASS
  - H1 truncated response: NOT RUN (separate controlled harness)
BUSINESS:
  - P-42 price/currency: PASS
  - POST total=240000/state=CREATED: PASS
  - Idempotency replay: PASS
  - DB consistency after concurrent orders: NOT RUN
LOAD:
  - Model: constant-arrival-rate, 20 iterations/s, 30s
  - p95 threshold: < 300 ms (illustrative)
  - business_ok threshold: > 0.995 (illustrative)
  - HTTP error rate threshold: < 0.01 (illustrative)
  - Test execution/result: NOT RUN in this lesson
LIMITATIONS:
  - Local in-memory fixture, no auth/TLS/real DB/CDN
  - No claim of production capacity
```

**Mẫu trên là kết quả minh họa về cách báo cáo**, không phải tuyên bố đã chạy Java/k6 trong quá trình soạn bài. Khi thực thi thực tế, thay PASS/FAIL/NOT RUN bằng số liệu có nguồn (tool report, traces, logs và fixture state) và ghi commit/build/config tương ứng.

### Có nên gộp thành một “quality score”?

Có thể có dashboard tổng quan, nhưng không được lấy trung bình của protocol PASS, business FAIL và p95 PASS để kết luận release “66% an toàn”. Một vi phạm nghiêm trọng về quyền xem đơn của người khác **không được bù bằng latency đẹp**. Các gates nên có quy tắc rõ và nhóm lỗi độc lập.

## 42. Bài tập phân loại kiểm thử và đáp án gợi ý

### Bài 1 — `200 OK`

Client nhận `200 OK` cho `GET /v1/products/P-42`. Điều này đã chứng minh gì, và còn thiếu hai nhóm xác minh nào?

**Đáp án:** Đã biết server trả final HTTP 200, nhưng chưa chứng minh body/framing/media type đúng, giá/availability đúng hay p95/error rate dưới workload. Cần giao thức/contract, nghiệp vụ và tải theo mục tiêu.

### Bài 2 — Phân loại test CL

Response khai `Content-Length: 100` rồi đóng kết nối sau 70 byte. Test thuộc lớp nào?

**Đáp án:** **Giao thức/transport completeness**. Client phải phát hiện incomplete body dù thấy status 200; đây chưa phải bài kiểm tra giá tiền hay SLO.

### Bài 3 — Phân loại test giá

Response 200, valid JSON, nhưng P-42 có `price: 12000` thay vì 120000. Lỗi lớp nào?

**Đáp án:** **Nghiệp vụ/contract**. HTTP message có thể hoàn toàn hợp lệ.

### Bài 4 — Phân loại test p95

Ở 100 GET/s trong 5 phút, p95=420 ms trong khi SLO giả định ≤300 ms, dữ liệu trả đúng. Điều gì fail?

**Đáp án:** **Kiểm thử tải/performance** đối với SLO được định nghĩa. Functional correctness có thể vẫn PASS.

### Bài 5 — Tổng đơn

P-42 giá 120.000 VND và `quantity=2`, không thuế/khuyến mãi. Tổng kỳ vọng?

**Đáp án:** **240.000 VND**. Assert trong **business test**, không chỉ nhìn status 201.

### Bài 6 — Quantity 0

Theo contract ví dụ, POST `quantity=0` trả 422 và không tạo đơn. Test có FAIL vì status không phải 2xx không?

**Đáp án:** **Không** nếu test này dự kiến 422 và xác nhận không có side effect. Đây là negative test **PASS** khi behavior đúng.

### Bài 7 — 304

Client gửi `If-None-Match: "p42-v7"` và server trả 304 cùng body JSON. Lỗi gì?

**Đáp án:** **Giao thức**: 304 không có response content. Phải kiểm tra no-body framing.

### Bài 8 — Cache stale

Server đổi sản phẩm sang v8, nhưng client vẫn hiển thị giá của v7 do cache không revalidate đúng. Phân loại?

**Đáp án:** **Business/cache correctness** và có thể có API/cache protocol contract issue; cần trace validators và selected representation.

### Bài 9 — Redirect 307

POST được redirect bằng 307. Client đổi thành GET rồi không tạo đơn. Vấn đề?

**Đáp án:** **Giao thức/client redirect handling**: 307 yêu cầu bảo toàn method/body khi follow; hậu quả tác động **nghiệp vụ**.

### Bài 10 — Hai đơn sau retry

Một POST commit nhưng response bị mất; client retry và tạo thêm đơn khác. Đây là lỗi gì?

**Đáp án:** **Nghiệp vụ/idempotency/retry policy**; transport error là tác nhân kích hoạt. Kiểm tra key contract, dedup và status lookup.

### Bài 11 — 100 virtual users

Một load tool có 100 VUs nhưng mỗi user đợi 10 giây giữa các requests. Có thể khẳng định đang tạo 100 requests/giây?

**Đáp án:** **Không**. Arrival rate phụ thuộc think time, request latency và số requests mỗi iteration; đo thực tế.

### Bài 12 — Little's Law

Workload ổn định 100 requests/s, mean time in system 0,2 giây. Average in-flight requests gần bao nhiêu?

**Đáp án:** **20**, từ `L = λW`. Không tự hiểu là 20 virtual users.

### Bài 13 — Goodput

Trong 60 giây có 6.000 GET attempts, chỉ 5.700 trả đúng status + schema + giá. Goodput theo định nghĩa là bao nhiêu?

**Đáp án:** **95 business-correct GET/s**; correctness success ratio **95%**.

### Bài 14 — Error budget

Với 6.000 attempts và giới hạn 1% lỗi theo metric đã thống nhất, cho phép tối đa bao nhiêu failed attempts?

**Đáp án:** **60**. Định nghĩa bucket lỗi phải chốt trước test.

### Bài 15 — POST workload

1.000 HTTP requests/s gồm 10% POST trong 5 phút, tất cả đều tạo một đơn thành công. Có khoảng bao nhiêu đơn được tạo?

**Đáp án:** **30.000 đơn** (100 POST/s × 300 giây). Cần sandbox capacity và cleanup trước khi chạy.

### Bài 16 — Retry amplification

100 logical operations/s, mỗi operation thêm hai lần retry. Upstream có thể thấy bao nhiêu HTTP attempts/s?

**Đáp án:** **300 HTTP attempts/s**, nếu mọi operation đều thực sự phát cả ba attempts.

### Bài 17 — Closed vs open loop

Muốn đánh giá backend khi 100 requests mới tới mỗi giây ngay cả lúc response chậm, dùng mô hình nào?

**Đáp án:** **Open-loop/arrival-rate** phù hợp hơn. Closed-loop clients tự chậm lại khi chờ response.

### Bài 18 — Coordinated omission

Khi server stall 5 giây, closed-loop workers đều chờ nên không phát requests mới; p95 nhìn vẫn đẹp. Cần báo điều gì?

**Đáp án:** **Scheduled/started/completed rates**, dropped starts, timeout và latency distribution theo mô hình thích hợp; không bỏ qua coordinated omission.

### Bài 19 — HTTP 503 under load

Test trả 503 với tỷ lệ cao nhưng status 503 hợp lệ về protocol. Có thể gọi bài tải PASS không?

**Đáp án:** Không nếu 503 vượt error budget/SLO. **Protocol legality** không bù cho **availability failure**.

### Bài 20 — Generator bottleneck

Load tool CPU 100% và dropped iterations tăng, còn server CPU chỉ 20%. Có thể kết luận server không chịu được arrival rate mục tiêu?

**Đáp án:** **Chưa**. Có thể generator không đủ sức phát tải; cần sửa mô hình/sizing và đo lại.

### Bài 21 — Business concurrency

Hai buyer mua sản phẩm tồn kho chỉ còn 1, cả hai orders đều được xác nhận giữ hàng. Thuộc lỗi gì?

**Đáp án:** **Business consistency/race**. Test concurrency nhỏ có thể tái hiện trước khi chạy load lớn.

### Bài 22 — HTTPS và Content-Length

Response gzip có CL=30.000 encoded bytes nhưng sau decode thành 100.000 JSON bytes. Đây có phải body length mismatch?

**Đáp án:** **Không** chỉ từ hai con số ấy; đang so **encoded và decoded bytes** ở hai tầng khác nhau.

### Bài 23 — Thời gian tới final business result

API `202 Accepted` trả sau 40 ms nhưng job mất 10 giây mới DONE. Metric nào phản ánh thời gian người dùng chờ kết quả?

**Đáp án:** **End-to-end job completion latency**, không chỉ latency của HTTP 202.

### Bài 24 — Quyền truy cập

User A nhận 200 valid JSON chứa đơn của user B. Giao thức có thể đúng không và đây là loại lỗi gì?

**Đáp án:** HTTP có thể đúng cú pháp/semantics, nhưng **nghiệp vụ/security authorization fail** nghiêm trọng.

### Bài 25 — Partial response

Client tải 600 dòng NDJSON rồi H2 stream reset. Có được commit toàn report khi 600 dòng đầu đều hợp lệ?

**Đáp án:** **Không**. HTTP stream chưa hoàn tất; nếu cần toàn dataset, dùng staging/rollback/end marker.

### Bài 26 — Idempotency test không thật

Mock luôn trả `{"id":"O-501"}` cho mọi POST. Như vậy có chứng minh DB không tạo duplicate không?

**Đáp án:** **Không**. Cần quan sát **side effect thật** hoặc store/state của hệ thống under test, không chỉ echo JSON cố định.

### Bài 27 — Caching trong load

Load test toàn bộ requests đến cùng P-42, CDN cache 100% hit. Có thể suy ra write path và DB search đã chịu tải không?

**Đáp án:** **Không**. Workload không đánh vào hai path đó. Cần traffic mix, cache metrics và dataset đủ đa dạng.

### Bài 28 — Chọn CI gate

Nên chạy soak 2 giờ cho mọi thay đổi một dòng code trong PR không?

**Đáp án:** Không bắt buộc. PR có thể dùng fast correctness/contract gates; load/soak nặng chạy theo lịch/release với môi trường riêng.

### Bài 29 — “p95 pass” nhưng business fail

Load test đạt p95=200 ms nhưng 1% orders bị sai total. Có được release?

**Đáp án:** Không được suy release an toàn. **Correctness gate** và performance gate độc lập; business mismatch cần xử lý theo chính sách.

### Bài 30 — Chọn test case

Một bug khiến gateway đổi POST sang GET sau redirect, tạo 0 đơn và làm p95 tăng. Hãy gán cả ba lớp?

**Đáp án:** Giao thức/client redirect sai là dấu hiệu kỹ thuật ban đầu; business không tạo đơn như kỳ vọng; load p95 chịu thêm latency/requests. Cần **tách các assertions** để điều tra và đánh giá.

## 43. Checklist xây bộ kiểm thử giao tiếp ba lớp

1. **Mục tiêu:** test đang nhắm giao thức, nghiệp vụ hay tải? Có ghi primary layer?
2. **Oracle:** expected lấy từ HTTP semantics, API contract, domain rules hay SLO được phê duyệt?
3. **Test fixture:** product/price/user/order version có được seed độc lập?
4. **Cô lập:** test chạy song song có tranh key, stock hoặc state ngoài dự kiến?
5. **Cleanup:** có dọn orders/files/jobs sau test và theo dõi phần cleanup thất bại?
6. **URL:** đường dẫn/query/encoding/normalization có ca positive/negative?
7. **Methods:** GET/HEAD/POST/PUT/PATCH/DELETE có đúng semantics contract?
8. **Status:** có phân biệt 1xx, 2xx, 3xx, 4xx, 5xx theo expected của từng case?
9. **Headers:** Content-Type, Accept, authorization, validators, ETag, cache policy có đúng?
10. **Body completeness:** H1 CL/chunked, H2/H3 stream end và connection errors được kiểm tra?
11. **Content coding:** gzip/br/UTF-8 được decode đúng, không so bytes với characters?
12. **No-body:** HEAD/1xx/204/304/205/CONNECT đã có test phù hợp?
13. **Cache:** conditional GET/304/Vary/ETag và invalidation có assertions riêng?
14. **Redirect:** 301/302/303/307/308 và method/body replay có test?
15. **Version conversion:** gateway H1↔H2↔H3 có giữ semantics/framing đúng?
16. **Error handling:** HTTP error body, timeout, reset, malformed response được phân loại?
17. **Business fields:** product ID, price/currency, quantity, total, order state được kiểm?
18. **Authz:** user A không thể truy cập resource B; logs/body không rò rỉ?
19. **State transition:** không cho các transition bị cấm, có test race?
20. **Idempotency:** retry same key/payload không tạo trùng; key conflict có quy tắc?
21. **Side effect:** đã xác nhận DB/events/outbox hoặc nguồn độc lập, không chỉ echo body?
22. **Async business:** 202/job cần poll có deadline và đo end-to-end completion?
23. **Workload model:** open/closed loop phù hợp thực tế, có think time nếu cần?
24. **Traffic mix:** GET/POST/search/status và cache hit ratio có được mô phỏng đúng?
25. **Dataset:** cardinality/hot keys/size/stock và permission đủ giống thực tế?
26. **Arrival/concurrency:** có đo scheduled, started, completed, RPS và in-flight separately?
27. **Duration:** warm-up/ramp/steady/recovery có ranh giới rõ?
28. **Latency:** p50/p95/p99 và timeouts có được báo cùng tập mẫu/định nghĩa?
29. **Errors:** HTTP 429/5xx, network, parse và business mismatch có bucket nhất quán?
30. **Goodput:** đếm **transactions đúng nghiệp vụ**/s, không chỉ HTTP attempts?
31. **Generator:** CPU/network/dropped iterations không thành bottleneck của phép đo?
32. **Resources:** app CPU/heap/GC, DB pool/locks, queue depth/age, cache/gateway metrics?
33. **Recovery:** backlog sau ramp-down có giảm về mức chấp nhận không?
34. **SLO:** ngưỡng được định nghĩa trước, phù hợp môi trường/tải, không sửa sau khi thấy kết quả?
35. **CI scheduling:** tests nhanh chạy PR, nặng chạy dedicated stage theo kế hoạch?
36. **Permission/safety:** chỉ load/malformed-test trên hệ thống được quyền kiểm thử, có rate limits?
37. **Observability:** correlation IDs, environment/build/config và triage data đầy đủ?
38. **Báo cáo:** ghi PASS/FAIL/NOT RUN cho **từng lớp** và nêu giới hạn kết luận?

### Mẫu quyết định cuối

| Protocol | Business | Load | Kết luận |
|---|---|---|---|
| PASS | PASS | NOT RUN | Đã có bằng chứng functional trong phạm vi test; **chưa** có kết luận capacity |
| PASS | FAIL | PASS | **Không đạt correctness**, p95 tốt không bù |
| FAIL | PASS | PASS | **Không đạt protocol**, có thể rủi ro interoperability |
| PASS | PASS | FAIL | Functional đúng ở môi trường/test case, **không đạt SLO tải** |
| PASS | PASS | PASS | Đạt **phạm vi và điều kiện đã kiểm thử**, không tự thành bằng chứng mọi tải/production |

**Điểm cần ghi nhớ:** hãy coi kiểm thử giao tiếp là **ba góc nhìn bổ sung nhưng không thay thế nhau**. Kiểm thử **giao thức** chứng minh HTTP request–response đúng ngữ nghĩa URL, method, status, header, body, cache, redirect, content negotiation, framing và kết nối; kiểm thử **nghiệp vụ** chứng minh dữ liệu và side effects đúng domain invariants; kiểm thử **tải** chứng minh latency, error rate, goodput và resource behavior đạt mục tiêu dưới workload đã mô tả. Dùng chung fixtures, traces và công cụ khi hữu ích, nhưng **tách oracle, assertions, báo cáo và tiêu chí PASS**. Không lấy một status 200 để thay kiểm tra giá/đơn hàng; không lấy vài functional requests để tuyên bố capacity; và không lấy p95 đẹp để bỏ qua dữ liệu sai.
