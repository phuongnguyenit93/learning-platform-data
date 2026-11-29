# Kiểm tra mã trạng thái cùng ý nghĩa dữ liệu phản hồi

Một client gọi `POST /v1/orders` và nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"OUT_OF_STOCK"}
```

Bài kiểm thử chỉ có `assert status == 200` nên báo **PASS**, dù nghiệp vụ không tạo được đơn. Ở một tình huống khác, provider trả `201 Created` và JSON có `id`, nhưng `Location` lại trỏ sang một đơn hàng khác. Hoặc CDN trả `304 Not Modified` với một JSON body mới, trái semantics của `304`. **Một HTTP status đứng riêng không đủ để kết luận response đúng**: cần đọc **method, mục tiêu URL, status, response fields, body, quá trình xử lý và kết quả nghiệp vụ** như một tổ hợp.

Đây là chủ đề của bài **“Kiểm tra mã trạng thái cùng ý nghĩa dữ liệu phản hồi”**, thuộc chương **Kiểm thử giao tiếp** của module **HTTP request–response fundamentals**. Bài tập trung đọc và xác minh thông điệp HTTP từ client tới server qua URL, method, status code, header, body, các phiên bản/kết nối; đồng thời xét cache, redirect, content negotiation, lỗi truyền tải và tương thích giữa consumer/provider.

Mục tiêu không phải học thuộc bảng status code. Mục tiêu là trả lời được: **“Với request và trạng thái hệ thống này, status có diễn đạt đúng kết quả hay không; nếu có, dữ liệu phản hồi có nhất quán với ý nghĩa ấy không?”**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại các nhóm `1xx`, `2xx`, `3xx`, `4xx`, `5xx` mà không đơn giản gộp mọi `2xx` thành “đã hoàn tất nghiệp vụ”.
2. Liên kết **request method, target URI, tài nguyên hiện tại, status, headers và representation body** vào cùng bộ assertions.
3. Phân biệt đúng `200 OK`, `201 Created`, `202 Accepted`, `204 No Content`, `205 Reset Content`, `206 Partial Content` và `207 Multi-Status` khi có extension hỗ trợ.
4. Kiểm tra các response **không có content**: các thông điệp `1xx`, `204`, `205`, `304`, cùng response của `HEAD`.
5. Kiểm tra `3xx Location`, `304` cache revalidation, `ETag`, `If-None-Match`, `Vary` và điều kiện redirect đúng method.
6. Phân biệt `400`, `401`, `403`, `404`, `405`, `406`, `409`, `410`, `412`, `413`, `415`, `416`, `422`, `428`, `429` theo tình huống.
7. Phân biệt `500`/`501`/`502`/`503`/`504` và nguồn phát sinh lỗi ở origin hoặc gateway.
8. Kiểm tra **error representation** như `application/problem+json` theo RFC 9457, không nhầm `status` trong JSON với status HTTP thật.
9. Kiểm tra media type, charset, content coding, Content-Length, body completeness và checksum phù hợp.
10. Phân loại lỗi **DNS/TCP/TLS/QUIC/timeout/reset** không có HTTP status, và response có status nhưng body bị cắt.
11. Thực hành kiểm tra bằng `curl`, Java 17 `HttpClient`, JUnit 5, Jackson và Spring MockMvc khi thích hợp.
12. Thiết kế test matrix, dữ liệu fixture, negative cases, concurrency/retry và checklist CI cho response semantics.

## 2. Một status code không phải toàn bộ kết quả

Một response hợp lệ với yêu cầu của ứng dụng cần ít nhất ba lớp xác minh.

```mermaid
flowchart TB
    Q["Request: method + URL + headers + body"] --> S["HTTP response status"]
    S --> H["Response fields: Content-Type, Location, ETag..."]
    H --> B["Body: schema, giá trị, business invariants"]
    B --> O["Đối chiếu trạng thái hệ thống/side effects"]
    O --> D{"Đúng toàn bộ hợp đồng?"}
    D -->|"Có"| P["PASS"]
    D -->|"Không"| F["FAIL / điều tra"]
```

Ví dụ:

| Status | Chỉ nhìn status nói được gì? | Còn phải kiểm |
| --- | --- | --- |
| `200` | Request được xử lý thành công theo HTTP semantics | Body đại diện đúng tài nguyên? Content-Type hợp lệ? |
| `201` | Resource đã được tạo theo semantics | Location/ID trỏ đúng resource? Tạo một lần hay hai lần? |
| `202` | Đã chấp nhận request để xử lý | Kết quả **chưa nhất thiết hoàn thành**; có resource/trạng thái theo dõi không? |
| `204` | Thành công, không có response content | Body phải rỗng; intended state effect có xảy ra? |
| `206` | Content là partial response | `Content-Range` và bytes có đúng `Range` không? |
| `304` | Representation được xác định là không sửa đổi theo điều kiện | Không body; ETag/Vary và stored representation phù hợp? |
| `400` | Client request bị xem là sai | Error model đúng, không có side effect ngoài ý muốn? |
| `409` | Có conflict với trạng thái tài nguyên | Business state/context có tương ứng conflict? |
| `422` | Nội dung được hiểu nhưng không xử lý theo semantics | Trường nào invalid? Error path/code ổn định? |
| `503` | Service tạm không sẵn sàng | Client có được hướng dẫn retry an toàn; data có bị commit không? |

**Một HTTP response có thể có status “đúng số” nhưng body sai dữ liệu; ngược lại, một body nhìn hợp lý không sửa được status sai.**

### 2.1. Vì sao phải xem request trước?

`200` là bình thường cho `GET /products/42`, nhưng `200` cho `POST /orders` có thể khác hợp đồng đã công bố nếu API yêu cầu `201`. `304` chỉ có ý nghĩa khi xử lý conditional request/cache validation đúng điều kiện. `412` có nghĩa khác `409` khi request mang `If-Match`.

Muốn assert đúng status, test phải biết:

- Method và target resource.
- Request fields như `Accept`, `Content-Type`, `Authorization`, `If-Match`/`If-None-Match`.
- Request body có hợp lệ không.
- Tài nguyên tồn tại, phiên bản hiện tại và quyền truy cập.
- Provider có thực sự commit, queue, update, delete hay fail.
- Proxy/cache có thể đã tạo response trên đường đi.

### 2.2. Status class chỉ là khung định hướng

| Class | Ý nghĩa rộng | Điều không nên suy |
| --- | --- | --- |
| `1xx` Informational | Thông tin tạm thời trong exchange | Đây là final response hoặc có response content |
| `2xx` Successful | Request được xử lý thành công theo loại status | Mọi thay đổi nghiệp vụ đã hoàn tất (ví dụ `202`) |
| `3xx` Redirection | Cần hành động/điều kiện khác liên quan representation/resource | Tất cả `3xx` đều phải có `Location` redirect |
| `4xx` Client Error | Request có vấn đề hoặc không được đáp ứng theo semantics | Mọi `4xx` đều do JSON syntax sai |
| `5xx` Server Error | Server/gateway không hoàn thành yêu cầu | Mọi `5xx` đều do một bug trong controller origin |

Mã ba chữ số có semantics quy chuẩn và extension. Không tạo test chỉ kiểm `status / 100 == 2` rồi bỏ qua ý nghĩa riêng của `201`, `202`, `204` hay `206`.

## 3. API minh họa xuyên suốt bài

Hệ thống bán hàng giả định có các operations:

| Operation | Điều kiện | Status dự kiến theo hợp đồng mẫu |
| --- | --- | --- |
| `GET /v1/products/42` | Product tồn tại, Accept JSON | `200` + product representation |
| `GET /v1/products/999999` | Product không tồn tại | `404` + error representation |
| `HEAD /v1/products/42` | Product tồn tại | `200` + metadata, không body |
| `POST /v1/orders` | JSON hợp lệ, hàng còn, auth đúng | `201` + Location + order |
| `POST /v1/orders` | Hàng không đủ | `409` + conflict detail |
| `POST /v1/orders` | Quantity ngoài range | `422` + validation detail |
| `POST /v1/orders/async` | Chấp nhận xử lý nền | `202` + tracking resource |
| `GET /v1/jobs/{id}` | Job đang xử lý | `200` + trạng thái `PENDING` |
| `DELETE /v1/orders/{id}` | Hủy thành công, không response content | `204` |
| `GET /v1/products/42` + `If-None-Match` | Validator khớp current representation | `304`, không body |
| `GET /v1/reports/7` + `Range` | Hỗ trợ bytes range | `206` + partial bytes |
| `PUT /v1/products/42` + `If-Match` stale | Precondition không thỏa | `412` |

Tất cả đây là **API contract thiết kế để học**, không phải mỗi REST provider bắt buộc chọn y hệt `409` hay `422`. Người học cần phân biệt **HTTP protocol semantics** (ví dụ `204` không có content) và **business contract** (ví dụ hết hàng được biểu diễn bằng `409`).

### 3.1. Fixture dùng cho các tests

```text
Product:
  id = 42
  name = "Bút bi"
  priceMinor = 15000
  currency = "VND"
  stock = 10
  ETag = "p42-v3"     (giá trị giả định, opaque)

Product 999999:
  không tồn tại

User A:
  có quyền tạo/đọc order của A

User B:
  không có quyền đọc order của A

Order:
  ID được cấp động, không cố định là 9001
```

Fixture phải được seed/reset hoặc tạo có kiểm soát để test chạy độc lập, song song và không ảnh hưởng production.

## 4. HTTP `1xx`: provisional response không phải kết quả cuối

`1xx` là informational; client có thể nhận **một hoặc nhiều informational responses** trước final response. Đừng lưu `100` hay `103` thành result của toàn exchange rồi dừng đọc response.

### 4.1. `100 Continue`

Một client có thể gửi `Expect: 100-continue` để hỏi server về việc gửi request content:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/json

```

Server có thể đáp:

```http
HTTP/1.1 100 Continue

```

Client tiếp tục gửi body, và server còn phải trả **final response**, chẳng hạn `201`, `400` hoặc `415` theo request.

**Assertions:** `100` không có response content, không được đánh dấu operation thành công chỉ vì đã nhận `100`. Không có nghĩa mọi server đều phải gửi `100` cho mọi request có `Expect`.

### 4.2. `103 Early Hints`

`103` có thể truyền gợi ý sớm (ví dụ `Link` preload) trước final response:

```http
HTTP/1.1 103 Early Hints
Link: </static/app.css>; rel=preload; as=style

HTTP/1.1 200 OK
Content-Type: text/html

<html><body>...</body></html>
```

Ví dụ text gộp hai message để minh họa, thực tế HTTP/1.1 có CRLF framing. **`103` không phải final status**, không có response content và không quyết định rằng response cuối là `200`.

### 4.3. `101 Switching Protocols`

`101` có ý nghĩa protocol switch theo HTTP/1.1 khi cơ chế upgrade hợp lệ được dùng. Nó không phải response JSON thành công thông thường; sau switch, parsing trao đổi có thể chuyển sang protocol khác. HTTP/2/H3 không sử dụng H1 `101 Upgrade` như một bước bình thường để bật H2/H3.

## 5. `200 OK`: thành công cần đúng representation

Một GET hợp lệ:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bút bi","priceMinor":15000,"currency":"VND","available":true}
```

### 5.1. Một bài test đủ ý nghĩa

1. Status thực là `200`.
2. `Content-Type` là JSON phù hợp contract, không phải `text/plain`.
3. Body parse được JSON object hợp lệ.
4. `id` là integer dương và đúng target product.
5. `name` là string, `priceMinor` là integer không âm, `available` boolean.
6. `Content-Language` phù hợp representation nếu API hỗ trợ language negotiation.
7. `ETag`/`Cache-Control`/`Vary` đúng khi API công bố caching behavior.
8. Response body đã được nhận **hoàn chỉnh**, không chỉ response headers.
9. GET không được chủ đích tạo order hoặc mutation ngoài semantics.

### 5.2. `200` với `{"success":false}` có phải HTTP-invalid?

Không nhất thiết **vi phạm cú pháp HTTP**: provider có thể trả `200` cùng application-level result object. Tuy nhiên nếu API đã cam kết business failure được báo bằng `409`/`422`, thì đây là **contract violation**. Nếu dùng `200` cho mọi lỗi, generic HTTP clients, retries, monitoring, caches và gateways có thể phân loại sai.

Trong thực hành, cần thiết kế HTTP status diễn đạt outcome phù hợp và error model có machine-readable code; không khẳng định mọi `success:false` đều bị chuẩn HTTP cấm.

### 5.3. Empty collection không tự là error

`GET /v1/products?category=unknown` trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"total":0}
```

có thể hoàn toàn hợp lệ: collection tồn tại, query không có phần tử. `404` cũng có semantics riêng với target resource; không tự dùng `404` chỉ vì mảng kết quả rỗng nếu contract nói `200`.

## 6. `201 Created`: resource đã được tạo

`201` diễn đạt request đã được đáp ứng và một hay nhiều resources mới đã được tạo. Với API mẫu, contract thêm yêu cầu response `Location` trỏ tới order vừa tạo:

```http
HTTP/1.1 201 Created
Location: /v1/orders/9001
Content-Type: application/json
Cache-Control: no-store

{"id":9001,"productId":42,"quantity":2,"status":"CREATED"}
```

### 6.1. Điều nào là HTTP semantics, điều nào là API convention?

- **HTTP `201`**: resource creation đã xảy ra theo semantics.
- **`Location`**: nếu có, xác định primary resource được tạo theo rules. `Location` không bắt buộc tuyệt đối trong mọi `201` theo HTTP; tuy nhiên **API này công bố bắt buộc**, nên test phải kiểm.
- **JSON body**: không phải mọi `201` đều phải trả JSON. Trong contract mẫu, response JSON được yêu cầu.
- **Resource URI**: có thể là relative reference hoặc absolute URI theo hợp đồng; client resolve an toàn.
- **Business persistence**: test cần query lại resource hoặc kiểm storage event/state trong môi trường được phép, không chỉ tin chuỗi `id`.
- **Concurrency**: cùng idempotency key trong scope được hỗ trợ không tạo hai order logic.

### 6.2. Một status đúng nhưng Location sai

```http
HTTP/1.1 201 Created
Location: /v1/orders/7007
Content-Type: application/json

{"id":9001,"productId":42,"quantity":2,"status":"CREATED"}
```

Nếu `7007` không phải resource được tạo, contract **FAIL** dù status và schema JSON đều đúng. Test không nhất thiết hardcode `9001`; nó có thể trích `id` rồi đối chiếu location path/GET resource.

### 6.3. POST có thể trả 200/204 không?

Có, tùy semantics và contract. Không phải mọi POST đều **tạo resource**: POST có thể xử lý một action và trả `200` hoặc `204` hợp lệ khi thiết kế thích hợp. Chỉ khi hợp đồng `POST /v1/orders` đã cam kết `201` cho create success thì đó là kỳ vọng cần enforce.

## 7. `202 Accepted`: nhận xử lý, chưa có bảo đảm hoàn thành

Giả sử việc xuất báo cáo mất vài phút:

```http
POST /v1/reports/exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"range":"last_30_days"}
```

Server trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-47
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-47","state":"PENDING"}
```

**`202` không cam kết công việc đã thành công hoặc cuối cùng chắc chắn thành công.** Job có thể tiếp tục, thất bại hoặc bị hủy.

### 7.1. Hai tầng kết quả cần kiểm thử

**Tầng HTTP submission:**

- `202` đúng theo contract.
- Có tracking URI/ID nếu API cam kết.
- Body/state hợp lệ, ví dụ `PENDING`/`QUEUED`.
- Không ngụ ý report file đã tồn tại ngay.

**Tầng operation lifecycle:**

- `GET /v1/jobs/job-47` trả state progression hợp lệ.
- Khi `SUCCEEDED`, có result URI/metadata đúng.
- Khi `FAILED`, có machine-readable failure code.
- Không polling vô hạn; có timeout/backoff và auth/ownership.
- Retry submission phải xem idempotency, không tạo nhiều export jobs ngoài ý muốn.

### 7.2. Mẫu polling response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-47","state":"RUNNING","progress":55}
```

và cuối cùng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-47","state":"SUCCEEDED","result":"/v1/reports/files/47"}
```

`GET` trả `200` vì job status resource được đọc thành công; giá trị `state` mới biểu đạt tiến độ async operation. Đây là hợp đồng ứng dụng, không phải một HTTP `200` riêng cho “job đã hoàn thành”.

## 8. `203 Non-Authoritative Information` và nguồn response

`203` cho biết successful response có thông tin đã được sửa đổi bởi transforming proxy so với origin response theo semantics liên quan. Nó **không đồng nghĩa** `200` bị lỗi hoặc origin đã gửi dữ liệu sai. Trong hệ thống qua CDN/reverse proxy:

- Cần biết proxy nào transform representation.
- `Content-Type`/`Content-Encoding`/`Content-Length`/`ETag`/digest metadata phải phù hợp representation thực.
- Cache/integrity rules vẫn áp dụng.
- Không đặt test cứng rằng mọi proxy transformation đều bắt buộc `203`; behavior phụ thuộc protocol semantics, proxy và contract.

Trọng tâm bài kiểm thử vẫn là **representation client nhận có đúng yêu cầu và status có đúng contract không**.

## 9. `204 No Content`: thành công nhưng **không có response content**

Ví dụ hủy order thành công:

```http
DELETE /v1/orders/9001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-mau>

```

Response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Điểm kiểm thử:

1. Status `204`.
2. Không có response content; **không phải JSON `{}`, `null`, `"ok"` hoặc một byte newline ngoài body**.
3. Có thể có response metadata phù hợp khi HTTP semantics/contract cho phép.
4. Đơn hàng được hủy/xóa theo ý nghĩa nghiệp vụ.
5. Retry `DELETE` đúng idempotent intended effect; lần gọi thứ hai có thể nhận `404` hay `204` tùy contract.
6. Không mặc định `204` luôn buộc connection đóng; H1 persistence có thể tiếp tục nếu hợp lệ.
7. Không đòi `Content-Length: 0`: với `204`, server **không được gửi Content-Length** theo HTTP semantics.

### 9.1. Vì sao không trả `204` kèm JSON?

`204` kết thúc ở cuối header section theo framing rules; thêm JSON body có thể làm client/proxy parse sai hoặc làm hỏng exchange kế tiếp ở H1. Nếu cần trả representation chứa result/error data, chọn status phù hợp và contract rõ, ví dụ `200` với body.

### 9.2. Xác nhận side effect

Một server trả `204` nhưng order vẫn active nếu hợp đồng là xóa/hủy tức thời thì test phải **FAIL**. Có những DELETE APIs mang semantics async hoặc soft-delete; xác minh đúng invariant mà API đã công bố.

## 10. `205 Reset Content`: không có content, yêu cầu reset view

`205` mô tả server đã đáp ứng request và muốn user agent reset document view (theo semantics). Giống `204` về khía cạnh **không tạo response content**, nhưng ý định dành cho user agent khác.

Một test đúng cần:

- Status `205` ở scenario mà UI interaction contract có lý do sử dụng.
- Không có response content; framing phải thể hiện zero-length theo cách được chuẩn cho phép.
- Không đòi payload JSON chứa chỉ thị reset.
- Không nhầm `205` với “xóa dữ liệu” hoặc “server restarted”.

**`205` hiếm gặp trong JSON service APIs**; không nên gán cho mọi POST thành công khi chưa có yêu cầu tương ứng.

## 11. `206 Partial Content`: trả đúng một phần của representation

Client muốn tải một phần file:

```http
GET /v1/files/report.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-4
Accept: application/octet-stream

```

Server **có hỗ trợ byte ranges** có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-4/12
Content-Length: 5

hello
```

Giả định toàn bộ representation dài 12 octets và 5 bytes đầu là ASCII `hello`.

### 11.1. Assertions của 206

- Request thực sự có `Range` hợp lệ trên `GET`.
- Status `206`, không nhầm `200` full content.
- `Content-Range` biểu thị start/end/complete length đúng.
- Response content bytes thực có length 5 và bằng đoạn tương ứng.
- `Content-Length` nếu có nhất quán với content bytes được truyền.
- Content coding, validator, `If-Range` và file version được xử lý phù hợp.
- Nếu range request không được đáp ứng, server **có thể bỏ qua Range và trả `200` toàn representation** theo HTTP rules; test phải theo hợp đồng hỗ trợ range cụ thể, không khẳng định mọi `Range` luôn được `206`.

### 11.2. Multiple ranges

Nếu client yêu cầu nhiều byte ranges, provider có thể trả `multipart/byteranges` theo rules, mỗi part có Content-Range riêng. Test phải parse multipart boundary, kiểm từng range/bytes. Không giả định mọi `206` đều có **một** `Content-Range` ở response top-level.

### 11.3. `416 Range Not Satisfiable`

Khi range không thể đáp ứng với representation hiện tại:

```http
GET /v1/files/report.bin HTTP/1.1
Host: api.example.test
Range: bytes=999-1000

```

Có thể nhận:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */12

```

Kiểm status `416` và `Content-Range` trong trường hợp phản hồi dạng byte-range hỗ trợ thông báo complete length; đừng chờ 2 bytes dữ liệu. Với invalid range syntax và các điều kiện khác, phản ứng có thể khác theo quy tắc/hợp đồng.

## 12. `207 Multi-Status`: thành công HTTP chưa nói từng phần thành công

`207` chủ yếu được định nghĩa bởi **WebDAV** cho kết quả nhiều resources/operations. Một response status `207` có thể bao gồm **nhiều trạng thái bên trong representation**, không thể coi “mọi item đều OK” chỉ vì nó thuộc 2xx.

```text
Mẫu giải thích ý tưởng (không phải format WebDAV chuẩn):
  overall HTTP status: 207
  results:
    /files/a → 200
    /files/b → 404
```

Một WebDAV contract test cần parse **format theo WebDAV specification**, không suy `207` là JSON list chuẩn. Trong API batch tự thiết kế, nếu dùng một status tương tự, phải công bố rõ body schema, per-item result và phần nào đã commit.

### 12.1. Batch success không đồng nghĩa atomicity

`200`/`207`/`202` ở batch endpoint **không tự bảo đảm** tất cả item thành công hoặc transaction atomic. Contract phải nói rõ failure model, partial success, rollback và response codes.

## 13. Những response **không có content** và HEAD

Một test thường sai là “mọi status 2xx phải có JSON body”. Bảng sau hữu ích hơn:

| Trường hợp | Response content? | Ghi chú |
| --- | --- | --- |
| `100 Continue`, `103 Early Hints` | **Không** | Informational, không phải final result |
| `101 Switching Protocols` | Không theo normal HTTP response content | Protocol switch semantics |
| `204 No Content` | **Không** | Không gửi body; không Content-Length |
| `205 Reset Content` | **Không** | Framing zero-length theo rules |
| `304 Not Modified` | **Không** | Validator/cache metadata có thể có |
| Response cho `HEAD` | **Không** | Status/headers có thể mô tả GET representation |
| `200` cho GET | Có thể có content theo operation | Không bắt buộc luôn JSON |
| `201` cho POST | Có thể có content | API mẫu yêu cầu JSON |
| `202` cho POST | Có thể có content | Trạng thái async, không cam kết hoàn tất |
| `206` | Có partial content | Phụ thuộc Range/multipart |

### 13.1. `Content-Length` không đồng nghĩa luôn có body

- Một response cho `HEAD` **có thể** có `Content-Length` mô tả độ dài content nếu GET tương ứng được trả (theo rules), nhưng **không truyền body**.
- `304` có thể có `Content-Length` trong điều kiện cụ thể, nếu bằng length của `200` response tương ứng; `304` **vẫn không có content**.
- `204` **không được** có `Content-Length`.
- `1xx` thông thường không có content; rules cho Content-Length riêng.
- Đừng hardcode assertion `Content-Length == 0` cho mọi no-content response.

### 13.2. BodyHandlers.ofString và empty content

`HttpResponse<String>.body()` có thể là chuỗi rỗng cho no-content response, tùy body handler; nhưng với stream-based handlers API hành vi khác. Test tốt kiểm **HTTP semantics** và cách library expose content, không giả định mọi runtime trả JSON `null` cho `204`.

## 14. `3xx`: redirect hay cache validation?

`3xx` có nhiều semantics. Trong HTTP giao tiếp thường gặp:

| Status | Ý nghĩa chủ đạo | Response fields/body cần xét |
| --- | --- | --- |
| `300 Multiple Choices` | Có nhiều representation choices | Cơ chế selection theo server/agent, không mặc định Location |
| `301 Moved Permanently` | Redirect lâu dài | `Location` khi có; historical POST→GET behavior cần lưu ý |
| `302 Found` | Redirect tạm | `Location` khi có; historical POST→GET |
| `303 See Other` | Chỉ tới resource khác, thường follow GET | `Location` khi có; phù hợp POST-redirect-GET |
| `304 Not Modified` | Conditional GET/HEAD cache revalidation | **Không content; không phải Location redirect** |
| `307 Temporary Redirect` | Redirect tạm **không đổi method/body** khi follow | `Location`, request body replayability |
| `308 Permanent Redirect` | Redirect lâu dài **không đổi method/body** khi follow | `Location`, auth/scope |

**Không viết một test “mọi `3xx` là redirect với JSON body”**.

### 14.1. Redirect 303 sau POST

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: POST /v1/orders (JSON)
    S-->>C: 303 See Other, Location /v1/orders/9001
    C->>S: GET /v1/orders/9001
    S-->>C: 200 OK + order representation
```

Test nên tách **response của POST** với **response GET sau redirect**; nếu client auto-follow, final `200` có thể che `303` ban đầu. Có thể dùng cấu hình không tự follow để assert từng hop.

### 14.2. Redirect 307/308 giữ method

Nếu `POST` nhận `307` hoặc `308` và client follow, nó **không được âm thầm đổi thành GET**. Tuy nhiên việc replay streaming request body có thể không khả thi hoặc không an toàn; client cần policy rõ cho redirects, trust boundary và credentials.

### 14.3. Location đổi origin

Một `Location: https://files.example.test/...` có thể tạo request mới với DNS/TLS/connection và cookie/auth scope khác. Test phải kiểm redirect không làm lộ `Authorization` hoặc cookies trái policy. `Location` có thể là relative URI-reference, không phải luôn absolute URL.

## 15. `304 Not Modified`: body không có, cache mới kết hợp thành representation

Client/cache từng lưu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bút bi"}
```

Sau khi stale, client/cache revalidate:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v3"
Accept-Language: vi

```

Nếu representation thích hợp chưa đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Cache-Control: public, max-age=60
Vary: Accept-Language

```

### 15.1. Điều nào cần assert?

1. Conditional GET/HEAD có precondition phù hợp.
2. Status `304` chỉ khi representation không sửa đổi theo conditions.
3. Không có response content.
4. `ETag`/`Vary`/cache metadata nhất quán.
5. Cache/client có thể **kết hợp** representation đã lưu theo quy tắc; `304` tự nó **không phải full JSON product response**.
6. Khi resource đổi, validator cũ không còn match, server phải đáp ứng theo semantics (thường `200` representation mới).
7. Nếu response thay đổi theo language/coding, `Vary` và cache key ngăn dùng nhầm variants.

### 15.2. `304` không tương đương `204`

`204` là success no-content theo operation. `304` là một **cache validation outcome**, có liên kết với previously stored representation. Client không nên coi `304` là “resource không tồn tại” hoặc “JSON body rỗng thành công”.

### 15.3. Conditional request không đúng thứ tự dễ tạo test giả

Nếu fixture cập nhật resource giữa lần GET đầu và lần revalidation, `ETag` có thể đổi và `304` không còn đúng. Hãy khóa/seed state test hoặc dùng deterministic version; không assert 304 trong môi trường production có concurrent writes không kiểm soát.


## 16. `400 Bad Request` và `422 Unprocessable Content`: cú pháp với ngữ nghĩa

Một API nhận JSON có thể phân biệt:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":
```

Body này là JSON không hoàn chỉnh. Provider có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/invalid-json","title":"Invalid JSON","status":400}
```

Còn request có JSON parse được nhưng giá trị không hợp lệ:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":0}
```

API mẫu chọn:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/validation","title":"Invalid order","status":422,"errors":[{"field":"quantity","code":"OUT_OF_RANGE"}]}
```

### 16.1. Có bắt buộc validation phải là 422?

**Không.** HTTP cho phép nhiều cách lựa chọn error status tùy điều kiện; một API có thể công bố `400` cho cả JSON syntax và schema validation. Test phải theo **hợp đồng đã công bố**, không mặc định một framework cụ thể.

Điều quan trọng là:

- Bad input không gây `500` do exception không được xử lý.
- Error status đúng với **loại lỗi** mà API đã định nghĩa.
- Error body có machine-readable type/code và field path khi contract yêu cầu.
- **Không có side effect không mong muốn**: order không được commit sau validation fail.
- Không rò stack trace, tên bảng DB, credential hoặc PII.

### 16.2. `400` không phải tên chung của mọi request fail

`401`, `403`, `404`, `405`, `406`, `409`, `412`, `415`, `422` đều có semantics riêng. Nếu mapping tất cả thành `400`, consumer không phân biệt auth cần làm mới, resource không tồn tại, conflict cần sửa state hay content type cần đổi.

## 17. `401 Unauthorized`, `403 Forbidden` và `404 Not Found`

### 17.1. Chưa có authentication hợp lệ: 401

```http
GET /v1/orders/9001 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Nếu API bảo vệ route và thiếu credential:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

**Khi server tạo `401`, HTTP semantics yêu cầu `WWW-Authenticate` chứa ít nhất một challenge phù hợp.** Test không chỉ assert status, mà còn đọc authentication challenge đúng scheme, và không lộ token trong error details.

Tên `Unauthorized` dễ gây nhầm: `401` chủ yếu liên quan **authentication credentials chưa đủ/hợp lệ**, không đồng nghĩa người dùng đã xác thực nhưng bị cấm.

### 17.2. Có authentication nhưng không đủ quyền: 403

User B có token hợp lệ nhưng không được xem order của user A:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/access-denied","title":"Forbidden","status":403}
```

**`403`** biểu diễn server hiểu request nhưng từ chối đáp ứng. Cần kiểm **không trả order data**, dù status `403` đã đúng. API có thể dùng **`404` để không tiết lộ sự tồn tại của một tài nguyên bị cấm truy cập** theo security policy.

### 17.3. Resource không tồn tại hoặc không được tiết lộ: 404

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/not-found","title":"Not Found","status":404}
```

`404` không chứng minh một product **vĩnh viễn không tồn tại**. Nó cho biết server không tìm thấy hoặc không muốn tiết lộ target resource ở thời điểm request theo semantics.

Test nên phân biệt fixture:

- ID chưa được tạo → `404` theo contract.
- ID tồn tại nhưng user không được quyền xem → `403` hoặc concealment `404` theo policy.
- ID sai cú pháp → có thể `400` hay `404` tùy route contract.
- Resource từng tồn tại nhưng đã bị xóa vĩnh viễn → có thể `410 Gone` nếu server biết và muốn biểu đạt tính lâu dài.

### 17.4. Bảo mật phải được kiểm cùng body

Một `404` nhưng JSON chứa `"ownerEmail":"a@example.test"` là **rò dữ liệu**. Một `403` với stack trace/SQL query cũng có thể lỗi. Status đúng không thay privacy/security invariants.

## 18. `405 Method Not Allowed` và `Allow`

Một endpoint chấp nhận `GET` và `HEAD` nhưng không cho `DELETE`:

```http
DELETE /v1/products/42 HTTP/1.1
Host: api.example.test

```

Có thể trả:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Type: application/problem+json

{"type":"about:blank","title":"Method Not Allowed","status":405}
```

**`405` yêu cầu `Allow` field** liệt kê các methods hiện được hỗ trợ đối với target resource theo HTTP semantics. Test phải xác minh giá trị phù hợp API thay vì chỉ “Allow tồn tại nhưng rỗng/sai”.

So sánh:

| Status | Điều kiện chính |
| --- | --- |
| `405` | Method được server hiểu nhưng **không được phép** trên target resource |
| `501 Not Implemented` | Server không có chức năng hỗ trợ method ấy theo semantics |
| `403` | Server từ chối yêu cầu vì chính sách/quyền, không thuần method mapping |
| `404` | Target resource không có hoặc không được tiết lộ |

Một reverse proxy/security filter có thể chặn request trước controller; test muốn kiểm method mapping phải setup auth và test tier đúng.

## 19. `406 Not Acceptable` và `415 Unsupported Media Type`

Hai status hay bị đảo ngược vì đều liên quan content type.

### 19.1. `406`: consumer yêu cầu representation không đáp ứng được

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/xml

```

API chỉ có JSON và **hợp đồng chọn từ chối**:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/not-acceptable","title":"Not Acceptable","status":406}
```

Không phải mọi server bắt buộc trả `406` khi không có representation khớp; HTTP cho phép những cách phản ứng khác tùy negotiation. Trong contract mẫu, behavior đã được công bố nên test phải giữ.

### 19.2. `415`: consumer gửi request content format không hỗ trợ

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

productId=42,quantity=2
```

Provider chỉ chấp nhận JSON → `415 Unsupported Media Type` theo contract.

### 19.3. Kiểm đủ request và response fields

- `Content-Type` mô tả **request/response content hiện có**.
- `Accept` nói consumer muốn nhận **response representation** nào.
- `Content-Encoding` mô tả representation coding, có thể gây `415` nếu request content coding không hỗ trợ.
- `Accept-Encoding` nêu coding consumer chấp nhận; nó **không bắt server phải nén**.
- `Vary: Accept`/`Vary: Accept-Encoding` có vai trò khi cache lưu variants được chọn theo các field đó.

**Không kết luận `406`/`415` chỉ từ một field** nếu auth/routing layer đã tạo response khác trước.

## 20. `409 Conflict`, `412 Precondition Failed` và `428 Precondition Required`

Các status này thường gặp trong cập nhật tài nguyên có state hoặc optimistic concurrency.

### 20.1. `409`: business/resource state xung đột

Giả sử user tạo order `quantity=20` trong khi stock=10:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/stock-conflict","title":"Insufficient stock","status":409,"available":10}
```

Đây là **contract của API mẫu**, không phải mọi hệ thống hết hàng đều bắt buộc trả `409`. Test cần kiểm stock vẫn nhất quán, không tạo order thành công nếu business policy nói reject.

### 20.2. `412`: HTTP precondition đánh giá false

Hai clients cùng đọc `ETag: "p42-v3"`. Client A update và ETag đổi; client B gửi:

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
If-Match: "p42-v3"
Content-Type: application/json

{"name":"Bút bi xanh","priceMinor":15000}
```

Server đánh giá `If-Match` với resource state mới, precondition false:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/stale-etag","title":"Precondition Failed","status":412}
```

Assertions:

- Status `412`, không update tài nguyên bằng stale ETag.
- Không đòi exact ETag string theo công thức; ETag là **opaque validator**.
- `If-Match` dùng **strong comparison** theo HTTP semantics.
- Nếu current ETag match, request có thể tiếp tục đến business validation và trả status khác.

### 20.3. `428`: provider yêu cầu conditional request

Một API có thể quy định updates **phải** mang `If-Match` để tránh lost update. Nếu thiếu:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/precondition-required","title":"Precondition Required","status":428}
```

`428` là một lựa chọn policy phù hợp trong trường hợp server yêu cầu precondition, không phải status bắt buộc của mọi PUT. Test cần phân biệt **thiếu precondition** (`428` theo hợp đồng) với **precondition có nhưng false** (`412`).

## 21. `408 Request Timeout`, `413 Content Too Large`, `431 Request Header Fields Too Large`

### 21.1. `408` phải thực sự là HTTP response

`408 Request Timeout` biểu đạt server không nhận được complete request đúng thời gian mà nó sẵn sàng chờ. Nhưng **server đóng TCP idle connection không bắt buộc gửi `408`**. Nếu client nhận socket reset/timeout mà không có HTTP response, không được log “HTTP 408” tự suy.

### 21.2. `413` là giới hạn request content

Khi request content vượt giới hạn server/proxy chấp nhận, provider có thể trả `413 Content Too Large`. Kiểm:

- Status đúng khi kích thước vượt policy.
- Request không được commit ngoài dự kiến.
- Không dùng body error response quá lớn hoặc leak server internals.
- `Retry-After` có thể xuất hiện khi giới hạn là tạm thời theo semantics.

### 21.3. `431` liên quan request field section

`431 Request Header Fields Too Large` khác `413`: nguyên nhân nằm ở **request headers/fields** quá lớn. Test robustess trong lab có quyền có thể thử oversize headers, nhưng gateway có thể reject trước origin controller hoặc đóng connection trước khi có status. Không mặc định mọi header-too-large đều chắc chắn tạo `431` cho client.

### 21.4. Status ở proxy có thể khác status ở origin

Nếu ingress giới hạn body=1 MiB còn origin cho 10 MiB, request 2 MiB có thể bị ingress trả `413` mà origin **không nhìn thấy**. Bài test phải ghi nó đang xác minh **gateway contract** hay **origin contract**.

## 22. `429 Too Many Requests` và phản hồi rate limit

`429` cho biết client gửi quá nhiều requests trong một khoảng/quota context theo policy.

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
Cache-Control: no-store

{"type":"https://api.example.test/problems/rate-limit","title":"Too Many Requests","status":429}
```

### 22.1. Kiểm gì ngoài 429?

- Limiter có thực sự kích hoạt đúng quota/scope (user, token, IP, route...)?
- Không leak rate-limit state của người khác.
- `Retry-After` nếu được công bố có cú pháp hợp lệ (delay-seconds hoặc HTTP-date), không chỉ giả định integer.
- Business operation có bị commit khi provider công bố reject vì rate-limit không?
- Client có backoff/upper bound/retry budget hay spam ngay lập tức?
- Khi quota reset, request hợp lệ được phục vụ lại.
- Nếu gateway tạo `429`, origin có thể không nhận request.

`Retry-After` là hướng dẫn; consumer cần áp dụng chính sách an toàn, không đảm bảo retry sau đúng mốc sẽ thành công.

### 22.2. `429` khác `503`

`429` tập trung rate limitation trên requester/scope; `503` tập trung service đang không sẵn sàng/tạm quá tải/bảo trì. Có hệ thống dùng những status này theo policy khác nhau; test cần đọc **ngữ nghĩa và metadata**, không gom chung “thử lại luôn”.

### 22.3. Không tạo DoS để kiểm rate limit

Không chạy hàng chục nghìn requests vào production để ép status `429`. Dùng test environment, controllable quota/clock hoặc test hooks, giới hạn lưu lượng và cleanup.

## 23. `500`, `501`, `502`, `503`, `504` và nơi lỗi xảy ra

| Status | Semantics | Trọng tâm kiểm |
| --- | --- | --- |
| `500 Internal Server Error` | Server gặp điều kiện bất ngờ khiến không đáp ứng request | Error model không leak internals, alerting |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần để hoàn thành request (thường method) | Không nhầm với `405` |
| `502 Bad Gateway` | Proxy/gateway nhận response không hợp lệ từ upstream | Hop nào tạo `502`, có upstream HTTP response hợp lệ không? |
| `503 Service Unavailable` | Tạm không phục vụ do quá tải/bảo trì | Retry-After nếu áp dụng, không khẳng định đã/ chưa commit |
| `504 Gateway Timeout` | Proxy/gateway không nhận upstream response kịp thời | Upstream timeout khác client TCP connect timeout |
| `505 HTTP Version Not Supported` | Server không hỗ trợ HTTP major version trong request | Protocol support, không nhầm API path `/v1` |

### 23.1. Gateway failure minh họa

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Origin

    C->>G: GET /v1/products/42
    G->>O: Forward GET
    Note over O: Không trả response đúng deadline upstream
    G-->>C: HTTP 504 Gateway Timeout + error body
    Note over C: Có HTTP status do gateway tạo, không phải origin 504
```

Nếu gateway tự tạo `504`, origin controller **có thể chưa từng trả HTTP response `504`**. Test phải phân biệt **response status trên client-facing hop** với root-cause transport/upstream.

### 23.2. `503` không tự chứng minh POST chưa commit

Một server/gateway có thể gặp lỗi response sau khi origin đã commit side effect, nhất là trong distributed workflow. Nếu `POST /orders` gặp `503` hoặc connection loss, đừng tự retry vô điều kiện. Cần idempotency key theo **server-backed contract**, read-after-write reconciliation hoặc transaction result query.

### 23.3. 5xx body vẫn phải an toàn

Một `500` cùng `{"password":"...","sql":"SELECT ..."}` là security regression. Error model nên ổn định (type/code/trace reference), redacted, không chứa user secrets hoặc internal infrastructure topology.

## 24. `application/problem+json`: dữ liệu lỗi là một representation thực

RFC 9457 mô tả **Problem Details for HTTP APIs**. Ví dụ:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-quantity",
  "title": "Invalid quantity",
  "status": 422,
  "detail": "quantity must be from 1 to 99",
  "instance": "/v1/orders",
  "errors": [
    {"field": "quantity", "code": "OUT_OF_RANGE"}
  ]
}
```

Các thành phần quan trọng:

| Member | Vai trò |
| --- | --- |
| `type` | Định danh loại vấn đề; `about:blank` có semantics mặc định |
| `title` | Tóm tắt dễ đọc về loại vấn đề |
| `status` | HTTP status code cho problem occurrence khi được đưa vào body |
| `detail` | Giải thích cho lần xảy ra cụ thể, có thể thay đổi/ngôn ngữ |
| `instance` | Reference xác định occurrence theo quy tắc |
| Extension fields | Ví dụ `errors[]`, `traceId` nếu contract công bố |

### 24.1. HTTP status line / :status vẫn là thông tin chính

Nếu HTTP response thực là `422` nhưng JSON chứa `"status":200`, test phải phát hiện **bất nhất**. Body `status` **không thay thế** HTTP status thực; không cần giả định mọi error response đều có member `status` vì RFC 9457 không yêu cầu mọi field đều phải xuất hiện.

### 24.2. Title/detail có thể localize

Nếu request `Accept-Language: vi`, provider có thể chọn Vietnamese descriptions. Consumer không nên parse tự nhiên `detail` thành business logic. Hãy dựa vào stable `type`/extension `code` đã công bố và test các trường bắt buộc.

### 24.3. Response 404 không phải Problem Details mặc định

Một API có thể có error envelope riêng:

```json
{"error":{"code":"PRODUCT_NOT_FOUND","message":"Không tìm thấy sản phẩm"}}
```

Nếu contract dùng format này thì test schema đó. **Không bắt mọi HTTP `4xx`/`5xx` bắt buộc trả Problem Details**; RFC 9457 là định dạng được chuẩn hóa, không phải yêu cầu tổng quát của HTTP status.

### 24.4. Error response không được biến thành success chỉ vì có JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"error":{"code":"INSUFFICIENT_STOCK"}}
```

Nếu API cam kết hết hàng là `409`, đây là **status/representation mismatch**. Ngược lại, một `409` với malformed JSON/invalid Content-Type cũng không đạt contract.

## 25. Body schema và business invariants: test sâu hơn JSON parse

Một body:

```json
{"id":42,"name":"Bút bi","priceMinor":"15000","currency":"VND","available":true}
```

parse JSON thành công nhưng **`priceMinor` là string**, sai contract integer.

### 25.1. Phân biệt các lớp đúng sai

| Lớp | Ví dụ lỗi |
| --- | --- |
| Syntax | `{"id":42,` không là JSON hợp lệ |
| Data type | `"priceMinor":"15000"` thay integer |
| Presence | Thiếu `id` required |
| Nullability | `"name":null` khi chỉ cho string |
| Range | `priceMinor=-1` khi min 0 |
| Domain | `currency:"ZZZ"` khi chưa hỗ trợ |
| Referential | `GET /products/42` nhưng body `id=43` |
| State consistency | `POST /orders` trả `201` nhưng DB không có order |
| Security | `GET /orders/A` lộ dữ liệu của B |
| Temporal | Async job báo `SUCCEEDED` nhưng result chưa tồn tại, trái contract |
| Cache | `ETag` giữ nguyên dù representation thay đổi cần invalidation |
| Compression | `Content-Encoding:gzip` nhưng bytes không giải nén được |

### 25.2. JSON object property order

```json
{"id":42,"available":true}
```

và:

```json
{"available":true,"id":42}
```

thường tương đương về object semantics. Test nên parse và kiểm fields/types, không so raw JSON string để fail chỉ vì property order/whitespace.

### 25.3. Không khóa cứng IDs và timestamps ngẫu nhiên

Nếu `POST` tạo order ID mới, test cần kiểm ID type/format, Location khớp, truy vấn được; không bắt luôn `9001`. `Date`/`createdAt` có thể kiểm presence/format/expected tolerance với controlled clock. Snapshot hardcoded dễ flaky.

### 25.4. Nullable khác missing

`{"discountPercent":null}` khác `{}`. Nếu response schema nói field optional nhưng khi có chỉ nhận number, `null` có thể sai. Khi validate, phải phân biệt field present với null value.

## 26. Content-Type, Content-Language, Content-Encoding và byte-level integrity

### 26.1. Content-Type nói representation được trả

`Content-Type: application/json; charset=utf-8` và `Content-Type: application/problem+json` có ý nghĩa khác nhau. Một API success JSON có thể yêu cầu `application/json`; một error có thể yêu cầu `application/problem+json` theo contract.

Test nên parse media type và parameters theo HTTP grammar, không dùng exact string compare `"application/json"` nếu parameters hợp lệ được cho phép.

### 26.2. Content-Language đi cùng language negotiation

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi

```

Nếu provider có variants theo language, test status `200` + `Content-Language: vi` và body tên tiếng Việt, đồng thời kiểm `Vary: Accept-Language` khi representation phụ thuộc field đó và shared cache cần phân biệt.

### 26.3. Content-Encoding khác Transfer-Encoding

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| `Content-Encoding` | `gzip`, `br` | Coding của representation content |
| `Transfer-Encoding` | `chunked` | HTTP/1.1 transfer/message framing |
| HPACK | H2 headers | Nén field section, không nén body |
| QPACK | H3 headers | Nén field section, không nén body |
| `Content-Length` | `1234` | Độ dài content octets khi khai báo theo rules |
| `Content-Digest` | Hash digest theo structured field semantics | Integrity metadata nếu sử dụng đúng RFC/contract |

Một JSON string dài 100 Java UTF-16 code units không nhất thiết có 100 UTF-8 bytes. Nếu gzip, wire content bytes còn khác hơn. Không tự so `Content-Length` với `String.length()`.

### 26.4. Không đòi gzip chỉ vì Accept-Encoding cho phép

`Accept-Encoding: gzip` bày tỏ khả năng nhận gzip. Server có thể chọn identity khi được phép. Test phải theo negotiation semantics/contract; nếu server thật sự gửi `Content-Encoding: gzip` thì body phải giải nén được và metadata/chosen representation đúng.

## 27. Khi status là 200 nhưng body bị cắt: response **chưa hoàn thành**

Một HTTP client có thể nhận headers:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 100000

```

rồi TCP connection reset sau 40000 bytes. HTTP status `200` đã xuất hiện nhưng **content chưa nhận đủ**.

### 27.1. Điều phải kiểm đối với download/stream

1. Đã đọc tới **HTTP message completion**, không chỉ headers.
2. Nếu `Content-Length` có giá trị hợp lệ thì received content bytes khớp theo protocol semantics.
3. Với HTTP/1.1 chunked, nhận đúng terminating chunk và trailers nếu có.
4. Với HTTP/2, nhận `END_STREAM` theo stream framing.
5. Với HTTP/3, nhận QUIC request stream FIN theo message framing.
6. Nếu có checksum/digest/application signature, validate phù hợp.
7. Nếu client bị hủy giữa stream hoặc timeout, test phải phân loại transfer failure.
8. Không trả file incomplete cho user như một download thành công.

### 27.2. `200` response header không đảm bảo success ở tầng app

Một server streaming CSV 1 GiB có thể gửi `200` rồi giữa chừng mất DB connection. Lúc ấy không thể đơn giản thay status đã gửi thành `500`. Application phải định nghĩa cách client phát hiện truncated stream, checksum, retry ranges hoặc job-level result states.

### 27.3. Content-Length có thể không có

Streaming chunked/H2/H3 responses có thể không biết length trước. Test không được mặc định thiếu `Content-Length` là lỗi. Cần dựa vào **framing/message completion** và integrity contract.

## 28. Status HTTP và network/protocol errors: không đánh đồng

| Tình huống | Có HTTP status? | Test nên làm gì |
| --- | --- | --- |
| Origin trả `503` kèm body | Có | Assert 503/error schema, retry policy |
| Gateway tạo `504` | Có nếu gửi được downstream | Assert 504 và xác định hop tạo response |
| DNS lookup fail | Không | Report name-resolution failure |
| TCP connect refused/timeout | Không | Report connect failure; chưa có HTTP exchange |
| TLS certificate/handshake fail | Không | Report TLS failure |
| QUIC handshake/path fail | Không | Report QUIC/transport failure |
| HTTP/2 `RST_STREAM` | Không tự tạo HTTP status | Stream error; có thể đã có headers trước |
| HTTP/2 `GOAWAY` | Không tự là HTTP status | Connection drain/lifecycle |
| HTTP/3 `CONNECTION_CLOSE` | Không tự là HTTP status | QUIC transport event |
| HTTP `200` headers rồi truncated content | Có status, **transfer không hoàn chỉnh** | Fail download, reconcile if side effect |
| Pool acquire timeout trước send | Không bắt buộc có status | Client queue/resource error |

### 28.1. Status 0 là quy ước của SDK, không phải HTTP

Một browser API/SDK có thể dùng `status=0` khi network failure. **HTTP không có status code 0**. Telemetry nên có các nhóm riêng `HTTP_RESPONSE`, `NETWORK_ERROR`, `TIMEOUT`, `PROTOCOL_ERROR` và `INCOMPLETE_RESPONSE`.

### 28.2. TLS/ALPN và HTTP versions là thuộc tính từng hop

```mermaid
flowchart LR
    B["Browser"] -->|"h3 QUIC/UDP"| C["CDN Edge"]
    C -->|"h2 TLS/TCP"| G["API Gateway"]
    G -->|"h1 TLS/TCP"| O["Java Origin"]
```

Browser có thể thấy `504` qua HTTP/3 do gateway H2→H1 upstream timeout. Không gán root-cause ở Java origin chỉ từ browser-facing protocol. Test business status/representation phải giữ semantics tương ứng; test transport version/ALPN riêng khi contract yêu cầu.

### 28.3. API /v1 khác HTTP/1.1

`/v1/orders` là version path của API. HTTP/1.1, HTTP/2, HTTP/3 là wire/transport versions. Một API `/v1` có thể được truy cập qua h3; kiểm thử không cần bắt protocol h1 nếu provider công bố hỗ trợ cả h2/h3.

## 29. Retry và outcome bất định: status có thể không giải đáp tất cả

Request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-K

{"productId":42,"quantity":2}
```

Sau đó client nhận network reset. Có khả năng:

1. Request chưa tới origin.
2. Origin đã nhận nhưng reject trước commit.
3. Origin đã commit order, response mất.
4. Gateway retry nội bộ và client không biết attempts.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /orders, Idempotency-Key K
    G->>O: Forward POST
    O->>D: COMMIT order
    D-->>O: committed
    Note over C,G: Response path reset trước khi client nhận status
    O-->>G: 201 Created
    Note over C: Không biết chắc outcome, không retry mù quáng
```

### 29.1. Idempotency-Key phải có server-backed contract

- Scope: cùng user/account/operation? Hãy công bố.
- Payload mismatch cùng key → reject/`409`/error theo policy.
- Same key/payload trong window → không tạo operation thứ hai.
- Concurrent duplicate requests → không tạo race double-commit.
- TTL/key expiry → hành vi sau expiry phải rõ.
- Retry response replay policy và Location/body consistency.
- Client có bounded retry/backoff/total deadline.

Header `Idempotency-Key` tự nó **không bảo đảm exactly-once execution** nếu provider không triển khai.

### 29.2. `Retry-After` không có nghĩa mọi method retry được

`429`/`503` có thể kèm `Retry-After`, nhưng client **không được hiểu là bảo đảm an toàn retry POST có side effects**. Trước khi retry, phải kiểm method semantics/idempotency/transaction status. `GET`/`HEAD` thường an toàn hơn nếu endpoint tuân HTTP safe semantics.

### 29.3. HTTP `202` không giải quyết exactly-once tự động

Một `202 Accepted` chỉ nói work đã được nhận xử lý, không bảo đảm queue durable exactly-once, job hoàn thành hay retry không trùng. Nếu async submit endpoint có retry, contract phải có deduplication/tracking.

## 30. Test fixture và ma trận trạng thái để tránh assert sai

Một status code phải được kiểm với **precondition** rõ ràng:

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Product found | Product #42 seed tồn tại | GET JSON | `200` + body đúng product |
| Product missing | ID không tồn tại | GET | `404` + error representation |
| Read after update | Product version v4 | GET | `200` + new ETag/body |
| Cache validator match | Version không đổi | If-None-Match current | `304` + no content |
| Cache validator stale | Version đã đổi | If-None-Match old | `200` + new representation |
| Create success | Auth, stock đủ, key mới | POST valid JSON | `201`, Location, record tồn tại |
| Create syntax invalid | Auth, invalid JSON | POST | `400`, no commit |
| Create out of range | Quantity=0 | POST | `422` mẫu, no commit |
| Stock conflict | Stock=0 | POST quantity=2 | `409` mẫu, no commit |
| Async submit | Job accepted | POST exports | `202`, trackable job ID |
| Async completed | Job completed | GET job | `200`, state SUCCEEDED |
| Delete success | Order active, authorized | DELETE | `204`, no body, state updated |
| Unauthorized | No token | GET protected | `401` + WWW-Authenticate |
| Forbidden | Auth user B, order A | GET/DELETE | `403` hoặc concealment `404` theo policy |
| Method unsupported | Existing route | Unsupported method | `405` + Allow |
| Wrong Accept | API JSON-only | GET Accept XML | `406` khi contract chọn từ chối |
| Wrong Content-Type | POST text/plain | POST | `415` |
| Stale If-Match | Resource v4, precondition v3 | PUT | `412`, no overwrite |
| No required precondition | Conditional update required | PUT no If-Match | `428` mẫu |
| Rate limit | Quota exhausted | GET/POST | `429`, valid Retry-After if used |
| Temporary downtime | Service maintenance | GET | `503`, error, Retry-After if used |
| Partial range | File length 12 | Range bytes=0-4 | `206`, Content-Range, 5 bytes |
| Unsatisfiable range | File length 12 | Range bytes=999-1000 | `416`, appropriate Content-Range |
| Redirect 303 | Order creation PRG | POST | `303` → GET final resource |
| Redirect 307 | Temporary preserve method | POST | `307` + Location; method preserved if followed |

### 30.1. Không hardcode status theo một framework ngoài contract

Spring, Express, ASP.NET, proxies và gateways có thể chọn default status khác nhau. Test là cách bảo vệ **API đã công bố**, không phải ép mọi API phải dùng bộ status của framework mà người viết quen thuộc.

### 30.2. Tránh kiểm status trên dữ liệu không ổn định

Nếu fixture stock=10 nhưng test khác chạy song song đã tạo order, kỳ vọng `201` có thể biến thành `409` hợp lý theo state thật. Setup test transaction/reset/isolated tenant và dùng deterministic clocks/rate-limit quotas khi cần.


## 31. Viết assertions theo “status → metadata → representation → outcome”

Một mẫu test dễ tái sử dụng:

```text
Given:
  fixture/resource state và quyền truy cập xác định

When:
  gửi method + target URL + request fields + body hợp lệ/sai có chủ đích

Then:
  1. Có HTTP response thật hay không?
  2. Final HTTP status đúng theo scenario?
  3. Response fields đúng và có ràng buộc hợp lệ?
  4. Response có được phép có content không?
  5. Nếu có content, type/schema/values/integrity đúng?
  6. Side effect / resource state có nhất quán với status?
  7. Security/cache/retry/redirect semantics có phù hợp?
```

### 31.1. Ví dụ ba kết quả khác nhau sau POST

| Kết quả thực | Status kỳ vọng theo contract mẫu | Body/side effect cần kiểm |
| --- | --- | --- |
| Tạo order thành công | `201` | `Location`, ID, persisted order |
| Hết stock | `409` | Error type `STOCK_CONFLICT`, không tạo order |
| JSON không parse được | `400` | Error type `INVALID_JSON`, không tạo order |

Nếu backend trả `201` cho cả ba kịch bản, status mapping đã sai. Nếu backend trả đúng `409` nhưng vẫn tạo order, **business invariant sai**.

### 31.2. Không chọn status theo “có data hay không”

`GET /products?filter=unknown` có thể trả `200` với `{"items":[]}`. Empty result không mặc định `404`. Ngược lại, `GET /products/999999` có thể `404` vì target resource không tồn tại. **Resource semantics khác giá trị rỗng của collection**.

## 32. Thực hành với `curl`: quan sát response trước khi tự động assert

Các lệnh sau dùng hostname **minh họa**; thay bằng API test bạn có quyền truy cập. Cú pháp status/headers/body sẽ thay đổi theo API contract.

### 32.1. Xem status + headers + content

```bash
curl --silent --show-error --include \
  --header 'Accept: application/json' \
  'https://api.example.test/v1/products/42'
```

Đọc:

- HTTP status ở dòng response/final stream.
- `Content-Type`/`Content-Encoding`.
- `ETag`/`Cache-Control`/`Vary`.
- Body JSON có đúng product 42 không.
- Nếu có proxy, các fields hiển thị ở **client-facing hop**; upstream có thể khác.

### 32.2. Lấy status mà không tải output lên terminal

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version} total=%{time_total}\n' \
  'https://api.example.test/v1/products/42'
```

`%{http_code}` biểu diễn status curl đã nhận khi có HTTP response; có network failures trong đó chưa có response. `%{http_version}` là negotiated version của **curl transfer**, không phải API `/v1` hay mọi hop ở backend.

### 32.3. Tạo resource và đọc Location

```bash
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'Idempotency-Key: test-order-unique-001' \
  --data '{"productId":42,"quantity":2}' \
  'https://api.example.test/v1/orders'
```

Chỉ chạy trên **test tenant**. Đọc `201`, `Location` và order body; xác minh ID trong Location khớp record mới. Không dùng literal ID 9001 làm assertion dài hạn.

### 32.4. Kiểm 304 và không có body

```bash
curl --silent --show-error --include \
  --header 'If-None-Match: "p42-v3"' \
  'https://api.example.test/v1/products/42'
```

Nếu test fixture ETag vẫn là `"p42-v3"`, contract mẫu kỳ vọng `304` với no content. Nếu fixture đã đổi hoặc cache/CDN can thiệp, cần xem lại preconditions thay vì tự tuyên bố provider sai.

### 32.5. HEAD không phải GET được bỏ in body

```bash
curl --silent --show-error --head \
  'https://api.example.test/v1/products/42'
```

`--head` gửi `HEAD` và hiển thị headers. Không kỳ vọng body JSON như GET. `Content-Length` nếu có có thể nói về content GET tương ứng, không có nghĩa HEAD truyền content.

### 32.6. Kiểm partial content

```bash
curl --silent --show-error --include \
  --header 'Range: bytes=0-4' \
  'https://api.example.test/v1/files/report.bin'
```

Nếu provider cam kết hỗ trợ byte-range GET cho fixture có bytes đầu `hello`, kỳ vọng `206`, `Content-Range: bytes 0-4/12` và 5 bytes content. Nếu provider hợp lệ bỏ qua range theo rules, có thể trả `200` full representation; phải có contract-specific assertion.

### 32.7. Đừng để auto redirect che response 3xx

```bash
# Mặc định curl không tự follow Location nếu không -L.
curl --silent --show-error --include \
  'https://api.example.test/v1/old-products/42'

# Theo redirect để kiểm final response; phải kiểm thêm chain.
curl --silent --show-error --location \
  'https://api.example.test/v1/old-products/42'
```

Với unsafe methods, phải hiểu `301`/`302`/`303`/`307`/`308` và chính sách curl. Không follow redirect cross-origin chứa credentials trong test nhạy cảm nếu chưa kiểm trust policy.

### 32.8. curl exit code không phải HTTP status

`curl` mặc định có thể exit code `0` khi HTTP transfer thành công dù server trả `422`. `--fail-with-body`, khi build hỗ trợ, coi HTTP status 400+ là failure của công cụ và vẫn cho body, nhưng vẫn cần đọc status/error schema.

**Không viết CI chỉ assert exit code 0, rồi kết luận contract pass.**

## 33. Java 17 `HttpClient`: một client kiểm status và content đúng tầng

JDK 17 có `java.net.http.HttpClient` cho HTTP/1.1 và HTTP/2. API chuẩn của JDK 17 không có `HTTP_3` enum. Ví dụ dưới đây yêu cầu một **test server thật** ở URI được cung cấp; nó không tạo server hoặc thay đổi production data.

### 33.1. GET + conditional GET

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class ProductStatusContractDemo {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ProductStatusContractDemo <baseURI>");
        }

        String base = args[0].replaceAll("/+$", "");
        URI uri = URI.create(base + "/v1/products/42");

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest get = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<byte[]> first = client.send(
            get, HttpResponse.BodyHandlers.ofByteArray());

        require(first.statusCode() == 200,
            "GET expected 200, got " + first.statusCode());

        String contentType = first.headers()
            .firstValue("Content-Type").orElse("");
        require(contentType.toLowerCase(Locale.ROOT)
                .startsWith("application/json"),
            "Expected JSON Content-Type, got " + contentType);

        require(first.body().length > 0,
            "GET 200 expected content under this API contract");

        String etag = first.headers()
            .firstValue("ETag")
            .orElseThrow(() -> new AssertionError("Missing ETag"));

        HttpRequest conditional = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .header("If-None-Match", etag)
            .GET()
            .build();

        HttpResponse<byte[]> second = client.send(
            conditional, HttpResponse.BodyHandlers.ofByteArray());

        require(second.statusCode() == 304,
            "Expected 304 on unchanged fixture");
        require(second.body().length == 0,
            "304 must not contain response content");

        System.out.println("Actual protocol = " + second.version());
        System.out.println("GET 200 + 304 contract smoke: PASS");
    }
}
```

### 33.2. Điều code này làm đúng và chưa làm

- Kiểm `statusCode()` thật của hai responses.
- Kiểm `Content-Type` và `ETag` theo contract mẫu.
- Kiểm `304` không có content.
- Giữ cùng `Accept`/`Accept-Language` cho cả hai requests để không vô tình đổi cache variant.
- Tắt auto redirect để status trung gian không bị che.
- `HttpClient.Version.HTTP_2` là preference; `response.version()` báo **actual transfer version**.

**Chưa kiểm đầy đủ** JSON schema, property types, resource name/price, `Vary` và cache behavior ở CDN. Ngoài ra `304` test chỉ ổn định nếu fixture **không thay đổi giữa hai requests** và endpoint có semantics conditional GET đúng như hợp đồng.

### 33.3. Tại sao dùng `byte[]`?

`BodyHandlers.ofByteArray()` cho phép kiểm empty body theo byte length và tránh phụ thuộc số ký tự Unicode khi kiểm content length. Tuy nhiên với file lớn, thu toàn bộ body vào RAM không nên dùng; thay bằng streaming/file handler, byte limit và checksum.

### 33.4. Phân biệt IOException và HTTP error status

`client.send(...)` có thể throw `IOException` khi DNS/connect/TLS/reset/transfer failure, `InterruptedException` khi bị interrupt. Đó **không phải** HTTP status `500` do server gửi. Một `HttpResponse` với `statusCode()==503` là trường hợp khác: đã nhận HTTP response.

## 34. Java: kiểm 201/204/422 bằng asserts gắn nghĩa

Ví dụ dưới đây mô tả cách viết test với Java 17 client, **chỉ chạy ở môi trường fixture cô lập** vì các request tạo/xóa tài nguyên.

### 34.1. Tạo đơn và đối chiếu Location/body

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class OrderCreateStatusDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass test baseURI");
        }

        String base = args[0].replaceAll("/+$", "");
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(base + "/v1/orders"))
            .timeout(Duration.ofSeconds(8))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", "test-order-run-unique-001")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"productId\":42,\"quantity\":2}"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 201) {
            throw new AssertionError(
                "Expected 201; got " + response.statusCode());
        }

        String location = response.headers()
            .firstValue("Location")
            .orElseThrow(() -> new AssertionError("Location missing"));

        URI resource = URI.create(base + "/v1/orders").resolve(location);

        if (!resource.getPath().matches("/v1/orders/[0-9]+")) {
            throw new AssertionError("Bad resource URI: " + resource);
        }

        // Dùng JSON parser/schema validator ở bước tiếp theo để xác minh
        // response.id khớp ID trong Location, status và dữ liệu thực.

        System.out.println("Created URI = " + resource);
    }
}
```

Giải thích:

- `Location` có thể là relative reference hoặc absolute URI; nên resolve theo **response target URI** đúng rules, không ép string bắt đầu `/v1` trong mọi API.
- Ví dụ không tự chứng minh order được persist, cũng không verify JSON; cần thêm GET/DB fixture assertion.
- `Idempotency-Key` phải **duy nhất theo mỗi logical operation**, không reuse cố định giữa các test runs nếu môi trường server giữ key. String demo chỉ minh họa cú pháp.
- Khi chạy thực tế, nên kiểm Location cùng-origin/allowlist theo security policy trước khi tự follow.
- Với URI chứa path prefix khác root hoặc query, cần giải quyết URI đúng hợp đồng; regex chỉ phù hợp API minh họa.

### 34.2. 204 phải không có content

```java
static void assert204NoContent(
        java.net.http.HttpResponse<byte[]> response) {
    if (response.statusCode() != 204) {
        throw new AssertionError("Expected 204");
    }
    if (response.body().length != 0) {
        throw new AssertionError("204 must not contain content");
    }
    if (response.headers().firstValue("Content-Length").isPresent()) {
        throw new AssertionError("204 must not send Content-Length");
    }
}
```

Đây là hàm assertion với contract không có body; nó không tự gửi `DELETE`. Lưu ý các frameworks/test adapters có thể xử lý malformed responses trước khi trả đối tượng `HttpResponse`, nên cần network-level/provider conformance tests nếu muốn xác minh raw framing tuyệt đối.

### 34.3. 422 phải có error type nhất quán

```java
static void assert422Error(
        java.net.http.HttpResponse<String> response) {
    if (response.statusCode() != 422) {
        throw new AssertionError("Expected 422");
    }
    String mediaType = response.headers()
        .firstValue("Content-Type")
        .orElse("");
    if (!mediaType.toLowerCase(java.util.Locale.ROOT)
            .startsWith("application/problem+json")) {
        throw new AssertionError("Expected Problem Details media type");
    }
    // Parse JSON và kiểm type/code/status bằng Jackson/JSON Schema,
    // không dùng String.contains làm contract validator.
}
```

## 35. JUnit 5 + Spring MockMvc: kiểm provider semantics không cần HTTP network

Ví dụ theo **Spring Framework 6 / Spring Boot 3** với `org.springframework.test.web.servlet.MockMvc`, JUnit 5 và Jackson trên classpath. Nó giúp test **controller mapping, serialization và response status** trong môi trường kiểm soát; nó **không thay thế network/proxy/CDN/ALPN tests**.

### 35.1. Controller lab đơn giản

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class StatusLabController {
    private static final String ETAG = "\"p42-v3\"";

    @GetMapping(
        value = "/v1/products/42",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<?> getProduct(
            @RequestHeader(value = "If-None-Match",
                           required = false) String ifNoneMatch) {
        if (ETAG.equals(ifNoneMatch)) {
            return ResponseEntity.status(304).eTag(ETAG).build();
        }

        return ResponseEntity.ok()
            .eTag(ETAG)
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "id", 42,
                "name", "Bút bi",
                "priceMinor", 15000,
                "currency", "VND",
                "available", true));
    }

    @PostMapping(
        value = "/v1/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<?> createOrder(
            @RequestBody Map<String, Object> request) {
        Object pid = request.get("productId");
        Object quantity = request.get("quantity");

        if (!(pid instanceof Integer)
                || !(quantity instanceof Integer)
                || ((Integer) pid) < 1
                || ((Integer) quantity) < 1
                || ((Integer) quantity) > 99) {

            return ResponseEntity.unprocessableEntity()
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of("code", "INVALID_ORDER"));
        }

        // Chỉ là lab: ID cố định và không có database/idempotency.
        return ResponseEntity.created(
                URI.create("/v1/orders/9001"))
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "id", 9001,
                "productId", pid,
                "quantity", quantity,
                "status", "CREATED"));
    }

    @DeleteMapping("/v1/orders/9001")
    ResponseEntity<Void> deleteOrder() {
        return ResponseEntity.noContent().build();
    }
}
```

Đây là **đoạn lab** không đáp ứng mọi contract production:

- Không có auth/persistence/order state/idempotency.
- `GET` chỉ có product #42, không có error representation cho #404.
- Validation dùng `Map` và type checks đơn giản; production nên có DTO/Bean Validation/JSON Schema.
- `422` lab dùng JSON envelope `{"code":"INVALID_ORDER"}`, không phải Problem Details; test phải theo **format lab thực sự công bố**.
- `304` conditional code chỉ so một ETag; test production cần HTTP precondition rules đầy đủ.
- ID `9001` cố định để test dễ hiểu; không làm vậy cho API tạo đơn thật.

### 35.2. Provider tests bằng MockMvc

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class StatusLabContractTest {
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new StatusLabController())
        .build();

    @Test
    void get200HasProductRepresentation() throws Exception {
        mvc.perform(get("/v1/products/42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(header().string("ETag", "\"p42-v3\""))
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.priceMinor").value(15000))
            .andExpect(jsonPath("$.available").value(true));
    }

    @Test
    void matchingETagGets304WithoutBody() throws Exception {
        mvc.perform(get("/v1/products/42")
                .header("If-None-Match", "\"p42-v3\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string("ETag", "\"p42-v3\""))
            .andExpect(content().string(""));
    }

    @Test
    void create201HasLocationAndMatchingData() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/v1/orders/9001"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value(9001))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.status").value("CREATED"));
    }

    @Test
    void invalidQuantityReturns422WithError() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42,\"quantity\":0}"))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.code").value("INVALID_ORDER"));
    }

    @Test
    void delete204HasNoBody() throws Exception {
        mvc.perform(delete("/v1/orders/9001"))
            .andExpect(status().isNoContent())
            .andExpect(content().string(""));
    }

    @Test
    void methodNotAllowedMustHaveAllow() throws Exception {
        mvc.perform(put("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists("Allow"));
    }
}
```

### 35.3. Phạm vi test phải được nói rõ

`MockMvcBuilders.standaloneSetup` chủ yếu kiểm controller + MVC infrastructure tối thiểu. Nó không chạy security filter chain, real reverse proxy, TLS/ALPN hoặc database trừ khi bạn tự tích hợp. Hãy dùng `@WebMvcTest` hoặc `@SpringBootTest`/embedded server/provider verification nếu cần scope rộng hơn.

Một số mapping/exception handler behavior tùy Spring version/config; code trên là **minh họa cấu trúc kiểm thử**, không thay dự án thực tế có security, problem detail formatter và global exception handling.

## 36. Dùng Jackson kiểm body thay vì so raw JSON string

Ví dụ assertion cho product body (cần dependency Jackson Databind, không có trong standard JDK):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class ProductResponseAssertions {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    static void assertProduct(String json, long expectedId)
            throws Exception {
        JsonNode root = MAPPER.readTree(json);

        if (!root.isObject()) {
            throw new AssertionError("Expected JSON object");
        }
        if (!root.path("id").isIntegralNumber()
                || root.path("id").longValue() != expectedId) {
            throw new AssertionError("Wrong id");
        }
        if (!root.path("name").isTextual()
                || root.path("name").textValue().isBlank()) {
            throw new AssertionError("Missing/invalid name");
        }
        if (!root.path("priceMinor").isIntegralNumber()
                || root.path("priceMinor").longValue() < 0) {
            throw new AssertionError("Invalid priceMinor");
        }
        if (!root.path("currency").isTextual()) {
            throw new AssertionError("Invalid currency");
        }
        if (!root.path("available").isBoolean()) {
            throw new AssertionError("Invalid availability");
        }
    }
}
```

### 36.1. Ưu tiên JSON Schema cho full schema coverage

Code trên cố tình ngắn, không validate every possible condition như currency enum, unknown fields, numeric overflow hoặc price policy. JSON Schema Draft 2020-12 có thể diễn đạt required/types/minimum/enums/nested objects; OpenAPI 3.1 có thể mô tả response theo từng status.

### 36.2. Một response đúng schema vẫn có thể sai business

`{"id":43,"name":"...","priceMinor":15000}` có thể đúng schema nhưng sai target `GET /products/42`. Contract tests nên kiểm **semantic invariant** `body.id == requestedId` cùng validators/schema.

### 36.3. Một response có content không thuộc JSON

`206` trả binary range, `200` tải PDF hoặc SSE events; không ép chúng qua JSON parser. Test media type, byte length/content-range, checksum hoặc stream event framing đúng hợp đồng.

## 37. Kiểm thử async, range và stream bằng nhiều lớp

### 37.1. Async job `202`

```text
Test 1 - Submission:
  POST /exports → 202, jobId PENDING, tracking URI

Test 2 - Progress:
  GET /jobs/{id} → 200, state RUNNING, tiến độ hợp lệ

Test 3 - Completion:
  GET /jobs/{id} → 200, state SUCCEEDED, result URI tồn tại

Test 4 - Failure:
  Job thực sự thất bại → state FAILED, error code có nghĩa

Test 5 - Idempotency:
  Retry cùng logical submission không nhân đôi job ngoài policy
```

Không buộc mọi job chạy xong trong số mili-giây cố định; dùng deterministic worker/test hook hoặc eventual assertion có timeout để tránh flaky.

### 37.2. Download partial `206`

```text
Fixture:
  representation bytes = "hello world!"
  total length = 12

GET Range: bytes=0-4
  expect 206
  Content-Range: bytes 0-4/12
  content bytes = "hello"

GET Range: bytes=6-11
  expect 206
  Content-Range: bytes 6-11/12
  content bytes = "world!"

GET Range: bytes=999-1000
  expect 416 if unsatisfiable with supported range semantics
```

Nếu server có `Content-Encoding` hoặc transform response, cần định nghĩa range semantics theo **selected representation**. Không giả định characters/UTF-8 code points là byte range boundaries.

### 37.3. Download lớn/truncated content

Test trong lab có thể cố ý đóng upstream stream giữa chừng để kiểm client:

- Không ghi nhận file đã hoàn tất.
- Không cache representation incomplete như fresh success.
- Không dùng `200` headers làm đủ bằng chứng.
- Có resume/range/retry nếu contract và method cho phép.
- Giới hạn buffers/threads và không leak response streams.

## 38. Compatibility và CI: status là một phần của API contract

Một provider đổi code:

`POST /orders` trước đây trả `201` + `Location`, phiên bản mới trả `200` + body giống nhau. **Có thể là breaking change** nếu consumer dựa vào `201`/Location để phát hiện newly created resource.

| Thay đổi | Có thể gây lỗi vì |
| --- | --- |
| `201` → `200` khi contract yêu cầu create semantics | Client không nhận biết resource creation |
| `202` → `200` mà job chưa hoàn thành | Client hiểu sai outcome |
| `204` → `200` + JSON | Consumer kỳ vọng empty response |
| `304` → `200` full body | Cache behavior/performance thay đổi, conditional contract |
| `404` → `200` + error envelope | Monitoring/client error handling |
| `409` → `422` cho cùng stock conflict | Consumer branching theo error semantics |
| `503` → socket close không response | Error classification/retry khác |
| Error `type`/code thay đổi | Machine-readable client parser |
| `Content-Type` thay từ JSON sang text | Client parsing |
| `Location` bị xóa | Client không resolve created resource |
| `Retry-After` thay format không parse được | Rate-limit recovery |
| Thêm optional JSON field | Có thể breaking nếu consumer strict; policy quyết định |

### 38.1. Quy trình CI gợi ý

```mermaid
flowchart TD
    PR["Pull request: API code/spec"] --> Spec["Lint OpenAPI/JSON Schema"]
    Spec --> Diff["Diff status/field/schema contract"]
    Diff --> Unit["Provider unit + controller tests"]
    Unit --> Integration["HTTP integration tests với fixtures"]
    Integration --> Consumer["Verify consumer interactions"]
    Consumer --> Gateway["Proxy/cache/redirect/transport tests khi liên quan"]
    Gateway --> Gate{"Regression hoặc breaking change?"}
    Gate -->|"Có"| Fail["Fail hoặc yêu cầu migration/version plan"]
    Gate -->|"Không"| Deploy["Staged deploy + observability"]
```

- Test fixtures phải cô lập và khôi phục được.
- Không dùng production IDs/credentials.
- Có deterministic clock/ETag/resource version hoặc setup hooks phù hợp.
- Không cho retry test flaky che lỗi contract.
- Gateway/CDN cần integration suite riêng khi status/data có thể bị transform.
- Consumer-driven verification cần chạy với **provider implementation thật**, không chỉ mock.

### 38.2. Testing status mà không có side-effect verification là chưa đủ

Với POST/PUT/DELETE, status chính là một phát biểu về operation, nên test trạng thái cuối:

```text
Given: order #9001 is CREATED
When: DELETE /v1/orders/9001
Then:
  HTTP 204
  response content absent
  GET/query state không còn active theo contract
  repeated DELETE không gây unintended new side effects
```

Nếu hệ thống soft delete/asynchronous cancellation, hãy đổi invariant theo contract cụ thể.

## 39. Observability: biết status do ai tạo và body có hoàn chỉnh không

Một trace minh họa:

```text
trace_id:           demo-47
client_method:      GET
request_target:     /v1/products/42
client_http:        h3
edge_cache:         MISS
edge_upstream_http: h2
gateway_upstream:   HTTP/1.1
origin_status:      (none: timed out)
gateway_status:     504
client_status:      504
body_complete:      true
error_type:         UPSTREAM_TIMEOUT
```

Nó cho biết **gateway trả `504`**, origin không nhất thiết trả HTTP status. Một trace khác có origin `200`, gateway body truncation và client transfer failure; không được coi bằng nhau.

### 39.1. Metrics nên phân loại

| Nhóm | Quan sát |
| --- | --- |
| HTTP status | Status code/class per route/method/hop |
| Contract validation | Schema invalid, required fields missing, status-body mismatch |
| Representation | Content-Type, Content-Encoding, body bytes, completeness |
| Cache | HIT/MISS/revalidation, ETag/Vary variant |
| Redirect | Number/target/status of each hop |
| Timeouts | Pool acquire/connect/TLS/response/read/total |
| Protocol | H1/H2/H3 per hop, RST_STREAM, GOAWAY, QUIC close |
| Async work | Submission vs final job state |
| Business | Commit/no-commit, conflict, idempotency dedup |
| Security | 401/403/404 concealment, sensitive-data leakage checks |

### 39.2. Không log raw body để “debug cho đủ”

Đặc biệt với orders/payment/login, body/cookies/Authorization có thể chứa PII và secrets. Ưu tiên machine-readable error type, safe correlation ID, schema validation result và redaction. Không đưa API tokens vào `curl --verbose` logs chia sẻ công khai.

## 40. Playbook: khi client báo “response đúng status nhưng kết quả sai”

1. Ghi method và **target URI** chính xác (path/query/authority).
2. Xác định authentication/authorization và fixture resource state.
3. Kiểm request `Content-Type`, `Accept`, language/coding và body schema.
4. Có response HTTP cuối thật không, hay network/protocol error?
5. Status code/class đúng theo **scenario + contract** không?
6. Có informational `1xx` trước final response không?
7. Có redirect chain nào auto-follow che `3xx` ban đầu không?
8. Response có **được phép** có content không (`HEAD`/`204`/`205`/`304`)?
9. `Content-Type`/`Content-Encoding` đúng representation bytes thực không?
10. Body đã nhận hoàn chỉnh chưa, có truncated stream/reset không?
11. Body parse được và đúng JSON Schema/domain invariant không?
12. `Location` với `201`/`3xx` có đúng resource/authority không?
13. `ETag`/`Vary`/`304` đúng cache variant không?
14. `If-Match`/`412` có ngăn lost update không?
15. `Range`/`206`/`416` đúng byte offsets/content length không?
16. `401` có `WWW-Authenticate` phù hợp; `405` có `Allow` đúng không?
17. `429`/`503` có `Retry-After` hợp lệ nếu API công bố không?
18. `500`/`502`/`503`/`504` do hop nào tạo; origin có nhận request không?
19. Với write methods, outcome/commit có được đối chiếu an toàn trước retry không?
20. Dữ liệu error có leaked secrets, PII, stack trace không?
21. Test có bị cache/parallel fixture/stale ETag/clock làm sai không?
22. Đã thêm regression test và compatibility check trước deploy chưa?

### 40.1. Decision tree tổng quát

```mermaid
flowchart TD
    A["Consumer báo response sai"] --> B{"Có final HTTP status không?"}
    B -->|"Không"| N["DNS/TCP/TLS/QUIC/timeout/stream error"]
    B -->|"Có"| C{"Status đúng theo contract + fixture?"}
    C -->|"Không"| S["Sai status mapping / auth / routing / state"]
    C -->|"Có"| D{"Có cho phép response content?"}
    D -->|"Không"| E{"Body thực rỗng?"}
    E -->|"Không"| F["Vi phạm no-content semantics"]
    D -->|"Có"| G{"Media type/encoding/body complete?"}
    G -->|"Không"| H["Framing/truncation/content coding"]
    G -->|"Có"| I{"Schema và business invariant đúng?"}
    I -->|"Không"| J["Representation/side-effect regression"]
    I -->|"Có"| K["Kiểm cache/redirect/race/consumer assumptions"]
    E -->|"Có"| K
```

## 41. Các hiểu lầm thường gặp

- **“Status `200` là đủ để đánh dấu API test pass.”** Sai. Còn content, schema và state.
- **“Mọi `2xx` có nghĩa operation đã hoàn thành.”** Sai, `202` mới accepted.
- **“`201` luôn bắt buộc Location trên mọi API.”** Không phải điều kiện tuyệt đối của HTTP, nhưng có thể required theo contract.
- **“`201` + JSON ID là bằng chứng DB persist.”** Chưa đủ khi test business invariant.
- **“`202` là công việc đã chạy xong.”** Sai.
- **“`204` nên trả body `{}` để dễ parse.”** Sai, `204` không có content.
- **“`204` cần Content-Length: 0.”** Sai; không được gửi Content-Length với `204`.
- **“`205` là HTTP status xóa record.”** Sai, nó nói về reset document view.
- **“`206` luôn trả nguyên file.”** Sai, nó là partial content.
- **“Range là character positions.”** Sai, byte ranges là byte offsets của representation được chọn.
- **“`207` chắc chắn mọi item thành công.”** Sai, per-resource statuses có thể khác.
- **“`103` là final response.”** Sai, informational.
- **“`304` là redirect sang URL mới.”** Sai, cache validation.
- **“`304` cần gửi lại JSON body.”** Sai, không có response content.
- **“`HEAD` trả body giống GET.”** Sai.
- **“Empty collection phải trả 404.”** Không bắt buộc, phụ thuộc resource contract.
- **“Status `400` luôn là business validation.”** Không; 400 rộng, 422 tùy policy.
- **“`422` bắt buộc cho mọi invalid quantity.”** Sai, contract quyết định.
- **“`401` và `403` giống nhau.”** Sai, authentication vs forbidden semantics.
- **“`401` không cần WWW-Authenticate.”** Sai.
- **“`404` khẳng định resource vĩnh viễn không tồn tại.”** Sai.
- **“`405` không cần Allow.”** Sai.
- **“`406` do request JSON không parse được.”** Sai, response negotiation.
- **“`415` do client không nhận được JSON.”** Sai, request media type/content coding support.
- **“`409` luôn cùng nghĩa `412`.”** Sai, conflict vs conditional precondition false.
- **“`428` có nghĩa ETag đã stale.”** Không; 428 yêu cầu precondition.
- **“TCP idle close phải tạo HTTP 408.”** Sai.
- **“`429` bắt buộc có Retry-After trên mọi API.”** Không; nếu có phải parse đúng.
- **“Retry-After chứng minh POST retry an toàn.”** Sai.
- **“`502` nghĩa Java controller trả 502.”** Không nhất thiết; gateway có thể tạo.
- **“`504` là lỗi DNS của browser.”** Sai, gateway timeout semantics khác raw network failure.
- **“`503` chứng minh write chưa commit.”** Sai.
- **“Problem Details status trong body thay HTTP status.”** Sai.
- **“Mọi lỗi đều phải trả Problem Details.”** Không bắt buộc nếu API không dùng định dạng này.
- **“Error detail English text phải đúng từng ký tự.”** Thường không nên nếu có localization.
- **“JSON parse thành công là schema đúng.”** Sai.
- **“Content-Type phải đúng chữ hoa/thường khi HTTP/2 truyền.”** Sai, H2 field names lowercase.
- **“Content-Encoding gzip là HPACK.”** Sai; HPACK nén headers của H2.
- **“Content-Length bằng Java String.length.”** Sai, length tính theo octets và content coding.
- **“`200` headers đến nghĩa file download xong.”** Sai.
- **“`status=0` của SDK là HTTP status.”** Sai.
- **“API `/v1` nghĩa đang dùng HTTP/1.1.”** Sai.
- **“HTTP/3 dùng Connection: keep-alive như H1.”** Sai.
- **“Có gateway là status do origin tạo.”** Không chắc, có thể từ edge/cache/gateway.
- **“Auto-follow redirect rồi chỉ test final 200 là đủ.”** Chưa đủ với redirect semantics.
- **“Retry POST sau reset luôn an toàn.”** Sai, có thể origin đã commit.
- **“Một test hardcode order ID chứng minh tạo resource.”** Không đáng tin.
- **“Test chạy cùng production data thì luôn ổn định hơn.”** Sai, gây flaky và rủi ro.

## 42. Bài tập tự kiểm tra

**Tình huống A.** GET `/products/42` trả `200` nhưng body `{"id":43}`. Status đúng có đủ pass không?

**Tình huống B.** POST tạo order trả `201`, nhưng contract yêu cầu `Location` và field này bị thiếu. Kết quả test?

**Tình huống C.** Một API khác dùng POST để thực hiện action không tạo resource và trả `200`. Có tự vi phạm HTTP không?

**Tình huống D.** Submit job trả `202` và state `PENDING`. Có được đánh dấu job “đã chạy xong” không?

**Tình huống E.** `GET /jobs/47` trả `200`, body `{"state":"FAILED"}`. HTTP GET và business job outcomes khác gì?

**Tình huống F.** DELETE trả `204` nhưng body có ký tự `\n`. Có phù hợp không?

**Tình huống G.** Response `204` có `Content-Length: 0`. Có đúng HTTP semantics không?

**Tình huống H.** `205` dùng cho POST thành công. Provider có được gửi JSON reset instruction body không?

**Tình huống I.** GET gửi `Range: bytes=0-4` với fixture bytes `hello world!`. Nếu server hỗ trợ range và trả `206`, Content-Range/body phải là gì?

**Tình huống J.** Client yêu cầu unsatisfiable byte range của file dài 12 bytes. Status/Content-Range có thể là gì?

**Tình huống K.** Response `207` chứa một item `404`. Có thể tuyên bố toàn batch hoàn toàn thành công chỉ vì 207 là 2xx không?

**Tình huống L.** Client nhận `100 Continue` rồi chưa gửi body. Operation có hoàn tất không?

**Tình huống M.** Client nhận `103 Early Hints`. Có thể coi đây là final status của GET không?

**Tình huống N.** `GET /products?filter=unknown` trả `200` với danh sách rỗng. Có phải bắt buộc `404` không?

**Tình huống O.** `HEAD /products/42` trả `200`, `Content-Length: 100` nhưng không body. Có thể hợp lệ không?

**Tình huống P.** `304` response gửi JSON representation. Test nên làm gì?

**Tình huống Q.** `If-None-Match` khớp với current ETag và representation không đổi. Status `304` có ý nghĩa gì?

**Tình huống R.** Test nhận `304` trong khi ETag fixture đã đổi giữa hai requests. Có nên kết luận origin sai ngay không?

**Tình huống S.** `POST /orders` có JSON bị cắt giữa object. API mẫu kỳ vọng status gì?

**Tình huống T.** JSON hợp lệ với `quantity=0`, API mẫu đã quy định `422`. Provider trả `400`. Có pass theo contract không?

**Tình huống U.** User thiếu token khi GET order và server trả `401`. Ngoài status, field nào cần kiểm?

**Tình huống V.** User B có token hợp lệ nhưng không có quyền xem order A. Vì sao `403` hoặc concealment `404` có thể được chọn?

**Tình huống W.** `404` có nghĩa product sẽ không bao giờ tồn tại về sau không?

**Tình huống X.** Unsupported method trên resource có response `405` nhưng không có `Allow`. Kết luận?

**Tình huống Y.** Client yêu cầu `Accept: application/xml`, provider chỉ JSON và contract dùng `406`. Provider trả `200` JSON. Sai ở đâu?

**Tình huống Z.** Request POST gửi `Content-Type: text/plain` tới endpoint chỉ JSON. Status nào phù hợp?

**Tình huống AA.** Hết stock được API mô tả `409`; provider trả `201` và vẫn tạo order. Có mấy loại lỗi hợp đồng?

**Tình huống AB.** `If-Match` với ETag cũ, provider vẫn update và trả `200`. Lỗi gì?

**Tình huống AC.** API yêu cầu precondition update; client không gửi `If-Match`. `428` có ý nghĩa gì?

**Tình huống AD.** LB đóng idle TCP mà không có HTTP response. Client nên log HTTP 408 không?

**Tình huống AE.** Request body quá lớn nhưng headers nhỏ. Vì sao `413` thích hợp hơn `431`?

**Tình huống AF.** Gateway trả `429` với `Retry-After: 15`. Có chắc retry POST sau 15 giây không trùng side effect không?

**Tình huống AG.** Provider trả `503` trong maintenance. Điều gì phải kiểm thêm nếu API dùng Retry-After?

**Tình huống AH.** Browser nhận HTTP `504`, origin logs không có `504`. Có thể vì sao?

**Tình huống AI.** Provider trả `502` từ gateway. Có tự khẳng định origin code bug không?

**Tình huống AJ.** HTTP response thực `422` nhưng Problem Details JSON có `"status":200`. Test pass không?

**Tình huống AK.** API không dùng RFC 9457 mà dùng error envelope riêng. Có bắt buộc mọi lỗi phải đổi sang Problem Details không?

**Tình huống AL.** Error JSON có `"detail":"...stack trace..."` chứa password. Status `500` có đủ hợp lệ không?

**Tình huống AM.** Body `{"priceMinor":"15000"}` parse JSON thành công nhưng contract integer. Có pass không?

**Tình huống AN.** Một response `200` có `Content-Encoding: gzip`, client test coi raw body bytes là UTF-8 JSON. Sai ở đâu?

**Tình huống AO.** Response có Content-Length=100000 nhưng nhận 40000 bytes rồi TCP reset. Có được tính download success không?

**Tình huống AP.** HTTP/2 response có `:status=200` rồi RST_STREAM trước END_STREAM. Body complete chưa?

**Tình huống AQ.** HTTP/3 download có headers 200 nhưng QUIC stream bị reset trước FIN. Có thành công không?

**Tình huống AR.** Browser thấy H3 response `504`, Java origin dùng H1. Có mâu thuẫn protocol không?

**Tình huống AS.** API route `/v1/orders` chạy qua HTTP/2. Có phải API đã nâng cấp thành version 2 không?

**Tình huống AT.** `curl` exit code 0 khi server trả `422`. Vì sao test chỉ nhìn exit code có thể sai?

**Tình huống AU.** `curl --location` theo `303` và final nhận `200`. Nếu muốn kiểm `303` ban đầu, phải làm gì?

**Tình huống AV.** `307` sau POST được client follow bằng GET. Có đúng semantics không?

**Tình huống AW.** `POST` đã commit nhưng response mất; client muốn retry. Cần gì để tránh duplicate order?

**Tình huống AX.** Test yêu cầu order ID luôn bằng 9001. ID 9002 được tạo đúng. Test nào có vấn đề?

**Tình huống AY.** Response `200` có body hợp schema nhưng `Content-Type: text/plain` trong khi contract yêu cầu JSON. Có pass không?

**Tình huống AZ.** Product trả đúng `200` nhưng `Vary` thiếu dù representation đổi theo `Accept-Language` và shared cache đang lưu variants. Nguy cơ gì?

**Tình huống BA.** Conditional GET trả `304` body rỗng; test client đòi JSON object. Test nào sai?

**Tình huống BB.** Controller MockMvc tests pass nhưng CDN cache trả product sai ngôn ngữ. Thiếu kiểm thử gì?

### Gợi ý đáp án

1. **A:** Không. Body.id không khớp target resource; status đúng nhưng semantic invariant sai.
2. **B:** Fail API contract mẫu; `Location` được công bố bắt buộc.
3. **C:** Không tự vi phạm. POST không nhất thiết tạo resource; status phụ thuộc operation semantics.
4. **D:** Không. 202 accepted, chưa bảo đảm completion.
5. **E:** GET job resource thành công (HTTP 200) nhưng business job FAILED theo body.
6. **F:** Không. 204 không được có response content, kể cả một byte newline.
7. **G:** Không. 204 không được gửi Content-Length.
8. **H:** Không. 205 không tạo response content theo semantics.
9. **I:** `206`, `Content-Range: bytes 0-4/12`, content `hello` (5 bytes).
10. **J:** `416` với `Content-Range: bytes */12` trong trường hợp byte-range unsatisfiable phù hợp.
11. **K:** Không. `207` có per-resource results; cần đọc representation theo extension.
12. **L:** Không. 100 là provisional; chờ final response.
13. **M:** Không. 103 chỉ là informational.
14. **N:** Không. Empty collection có thể trả 200 nếu resource/query hợp lệ.
15. **O:** Có. HEAD không có content; Content-Length có thể mô tả GET tương ứng theo rules.
16. **P:** Fail. 304 không chứa response content.
17. **Q:** Cache có thể reuse stored representation theo validator/HTTP caching rules.
18. **R:** Chưa. Phải kiểm fixture/validator/representation version tại thời điểm đánh giá.
19. **S:** `400` theo contract mẫu cho invalid JSON syntax.
20. **T:** Không. API công bố 422 cho quantity out-of-range, provider mapping khác.
21. **U:** `WWW-Authenticate` challenge và no sensitive data leakage.
22. **V:** Security policy có thể chọn 403 hoặc 404 để conceal existence; cần nhất quán và không leak.
23. **W:** Không. 404 không khẳng định permanent absence; 410 có semantics khác.
24. **X:** Fail. 405 yêu cầu Allow field.
25. **Y:** Provider vi phạm content negotiation contract đã công bố.
26. **Z:** `415 Unsupported Media Type` phù hợp.
27. **AA:** Status mapping sai và unwanted side effect; body/data/business invariant cũng cần xét.
28. **AB:** Vi phạm conditional request; stale If-Match phải không overwrite, thường 412.
29. **AC:** `428` nói provider yêu cầu precondition cho request; khác precondition false 412.
30. **AD:** Không. TCP close không tự tạo HTTP 408.
31. **AE:** 413 liên quan request content quá lớn; 431 liên quan request fields quá lớn.
32. **AF:** Không. Retry-After là hint, POST cần idempotency/reconciliation.
33. **AG:** Cú pháp hợp lệ (seconds hoặc date), policy/backoff và response/error semantics.
34. **AH:** Gateway có thể tạo 504 vì upstream timeout; origin không trả status 504.
35. **AI:** Không. Gateway response có thể do upstream/mạng/protocol, cần trace từng hop.
36. **AJ:** Fail. Problem body status không nhất quán HTTP status thật.
37. **AK:** Không. Problem Details là một format chuẩn, API có thể dùng envelope riêng.
38. **AL:** Không. Lộ password/stack trace là security regression.
39. **AM:** Không. JSON parse OK nhưng schema type string khác integer.
40. **AN:** Cần giải nén/đọc Content-Encoding đúng trước khi parse representation JSON.
41. **AO:** Không. Transfer chưa hoàn chỉnh, Content-Length mismatch.
42. **AP:** Chưa. Status headers không chứng minh END_STREAM/body completion.
43. **AQ:** Không. QUIC stream bị reset trước khi hoàn tất.
44. **AR:** Không. Version theo từng hop: browser h3→edge, origin h1.
45. **AS:** Không. `/v1` là API path version; HTTP/2 là protocol version.
46. **AT:** Curl có thể exit 0 vì network transfer thành công dù HTTP 4xx; phải kiểm http_code.
47. **AU:** Tắt auto-follow/ghi nhận redirect chain và kiểm intermediate 303/Location.
48. **AV:** Không. `307`/`308` bảo toàn method/body khi follow.
49. **AW:** Server-backed idempotency key hoặc xác minh outcome trước retry; bounded attempts.
50. **AX:** Test overfit ID động; cần kiểm shape/Location/resource state.
51. **AY:** Không. Response field Content-Type sai hợp đồng.
52. **AZ:** Cache có thể trộn language variants và trả sai dữ liệu; cần Vary/key consistency.
53. **BA:** Test sai. 304 không có response content; cache kết hợp stored representation.
54. **BB:** Thiếu gateway/CDN cache/content-negotiation integration tests.

## 43. Tài liệu chuẩn để đối chiếu

| Tài liệu | Chủ đề |
| --- | --- |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | Status codes, methods, content, preconditions, negotiation, redirects/ranges |
| [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) | `304`, ETag, validators, Vary, freshness |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | Message framing, Content-Length, chunked, connection close |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | `:status`, DATA, END_STREAM, errors/streams |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | HTTP status on QUIC request streams, framing/FIN |
| [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) | `application/problem+json` and problem members |
| [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) | `428`, `429`, `431` |
| [RFC 4918 — WebDAV](https://www.rfc-editor.org/rfc/rfc4918) | `207 Multi-Status` và WebDAV response semantics |
| [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html) | Operation responses, headers, schemas, content |
| [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) | Schema validation of response representations |

Các RFC định nghĩa semantics giao thức; **kỳ vọng trạng thái nghiệp vụ và mẫu JSON phải căn cứ hợp đồng API cụ thể**. Ví dụ Java/Spring/curl cần được đối chiếu với phiên bản dependency và môi trường test thực tế. STEP 6 sẽ thực hiện vòng QA chuyên môn riêng; việc có tài liệu tham khảo không đồng nghĩa đã có runtime conformance verification.

---

**Ghi nhớ:** **Status HTTP và dữ liệu phản hồi phải kể cùng một câu chuyện về request đã xảy ra.** `200` không tự chứng minh body đúng schema; `201` chỉ có ý nghĩa tạo tài nguyên và cần đối chiếu ID/Location/state theo hợp đồng; `202` mới **chấp nhận xử lý**, không bảo đảm job hoàn tất; `204`/`205` và `304` không chứa response content; `206` chỉ đúng khi partial bytes/range metadata nhất quán. `401` cần authentication challenge phù hợp, `405` cần `Allow`, `409` khác `412`, `429` khác `503`, `502`/`504` có thể do gateway tạo. Khi lỗi, kiểm **HTTP status thật, response fields, media type/encoding, JSON schema, validator/cache/redirect semantics, body completion và business side effects**; đừng gộp DNS/TLS/TCP/QUIC failure vào HTTP status giả. Chạy provider verification bằng fixtures ổn định, kiểm consumer assumptions và compatibility trong CI; đặc biệt **không retry POST mù quáng** nếu kết quả giao dịch có thể đã commit.
