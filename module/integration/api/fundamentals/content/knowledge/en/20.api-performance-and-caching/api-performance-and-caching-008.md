# ETag, Last-Modified và request có điều kiện khi đọc dữ liệu

Giả sử một ứng dụng đối tác đồng bộ danh mục sản phẩm bằng cách gọi `GET /v1/products` mỗi phút. Phần lớn thời gian danh mục không đổi, nhưng API vẫn gửi lại hàng trăm kilobyte JSON. Client tiếp tục tải, parse và ghi đè dữ liệu giống hệt lần trước. Nếu có hàng nghìn client, những lần đọc không cần thiết này làm tăng băng thông, độ trễ, CPU và tải lên hệ thống.

**HTTP conditional request** cho phép client hỏi: **“Biểu diễn tài nguyên tôi đang giữ có còn hợp lệ không?”**. Server có thể gắn một dấu kiểm tra phiên bản, thường là **`ETag`** hoặc **`Last-Modified`**, vào phản hồi `200 OK`. Khi cần kiểm tra lại, client gửi **`If-None-Match`** hoặc **`If-Modified-Since`**. Nếu selected representation chưa thay đổi theo điều kiện được áp dụng, server trả **`304 Not Modified`**, không gửi lại body; client/cache tái sử dụng biểu diễn đã lưu.

Bài thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module **INTEGRATION_API_FUNDAMENTALS**. Trong mục tiêu xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, bài học kết nối request-response, HTTP, lỗi, khả năng tương thích, quyền truy cập và các cân nhắc bảo mật, độ tin cậy, hiệu năng.

Sau bài học, người học có thể giải thích vòng đời conditional GET/HEAD; phân biệt ETag mạnh/yếu; hiểu ưu tiên giữa `If-None-Match` và `If-Modified-Since`; chọn cache policy an toàn; tạo validator không gây 304 sai; và kiểm thử các trường hợp CDN, phân trang, biến thể representation và dữ liệu riêng tư.

## 1. Lợi ích thực sự: giảm truyền tải, không phải phép màu giảm mọi chi phí

Một API trả body 400 KiB cho 2.000 request mỗi phút. Nếu giả định chưa nén và bỏ qua overhead, lượng body là:

\[
400\ \mathrm{KiB}\times 2{,}000=800{,}000\ \mathrm{KiB/phút}.
\]

Nếu 90% lần kiểm tra lại có thể dùng bản cũ, số byte body phải gửi giảm mạnh. Tuy nhiên, **server vẫn nhận các request revalidation** và cần quyết định xem biểu diễn hiện tại có khớp validator hay không.

| Loại chi phí | GET luôn trả 200 | Conditional GET trả 304 |
|---|---|---|
| Body truyền qua mạng | Toàn bộ biểu diễn | Không truyền body |
| Client parse JSON mới | Thường có | Dùng lại body đã có |
| Header, TLS, mạng | Có | Vẫn có |
| Authentication/authorization | Vẫn cần | **Vẫn cần** |
| Truy vấn DB và serialization | Tùy thiết kế | Có thể giảm **nếu validator được xác định rẻ** |
| Request origin khi cache còn fresh | Có thể không có tùy cache | Không cần revalidate khi cache được phép dùng bản fresh |

Điều quan trọng là **304 tiết kiệm body, nhưng không tự giảm số request đến origin**. Nếu muốn giảm cả request, cần kết hợp freshness từ `Cache-Control` và các cache trung gian đúng chính sách.

## 2. Resource, representation và validator không đồng nghĩa

Một resource có URI như `/v1/products/sku_101`. Nhưng những người gọi khác nhau có thể nhận nhiều *selected representations*:

- JSON tiếng Việt và JSON tiếng Anh theo `Accept-Language`.
- Biểu diễn nén gzip và không nén theo `Accept-Encoding`.
- Response có tập field khác nhau theo quyền/role.
- Endpoint danh sách khác nhau theo filter, sort, page và limit.
- Response theo trạng thái nguồn dữ liệu ở thời điểm đọc.

**Validator là dấu nhận diện một selected representation**, không nhất thiết là version của một hàng DB hoặc của toàn bộ resource bất kể cách biểu diễn.

Ví dụ:

```text
GET /v1/products/sku_101
Accept-Language: vi
→ {"id":"sku_101","name":"Áo khoác"}

GET /v1/products/sku_101
Accept-Language: en
→ {"id":"sku_101","name":"Jacket"}
```

Cả hai cùng resource nhưng khác representation. Khi tạo ETag/cache key, phải xét các chiều chọn biểu diễn.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Resource | URI định danh đối tượng gì? | `/v1/products/sku_101` |
| Selected representation | Server chọn dữ liệu/định dạng nào cho request này? | JSON tiếng Việt |
| Validator | Biểu diễn đang giữ còn phù hợp không? | `ETag: "sku-101-vi-v7"` |
| Freshness lifetime | Cache được dùng bản đã lưu không cần hỏi lại trong bao lâu? | `Cache-Control: max-age=60` |
| Revalidation | Khi cần hỏi origin, client xác nhận ra sao? | `If-None-Match: "sku-101-vi-v7"` |

Một validator đúng chưa có nghĩa cache được phép chia sẻ cho mọi người; đó là quyết định khác của **cache policy và quyền truy cập**.

## 3. Chu trình hoàn chỉnh: 200 → 304 → 200

Hãy xét một API danh mục **công khai** trả JSON tiếng Việt.

### 3.1. Lượt đầu tiên: GET bình thường

```http
GET /v1/products?category=apparel HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

Server gửi:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:00:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "catalog-vi-v42"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT

{
  "items": [
    {"id": "sku_1", "name": "Áo khoác", "priceMinor": 490000},
    {"id": "sku_2", "name": "Áo sơ mi", "priceMinor": 280000}
  ]
}
```

Client/cache lưu body cùng metadata cần thiết: URI có query, các yếu tố chọn biến thể, ETag, Last-Modified, Cache-Control và thời điểm cache response. Header `Vary: Accept-Language` chỉ rõ ngôn ngữ request ảnh hưởng tới selected representation.

### 3.2. Bản cũ hết freshness: gửi If-None-Match

Sau 60 giây, một cache thường cần revalidate trước khi dùng lại bản stale, trừ khi chính sách khác cho phép. Request:

```http
GET /v1/products?category=apparel HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "catalog-vi-v42"
```

Nếu ETag hiện tại vẫn khớp, server trả:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:01:05 GMT
ETag: "catalog-vi-v42"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language
```

**304 không chứa response body**. Client/cache dùng lại body đã lưu từ lần `200` trước đó, đồng thời cập nhật metadata cache theo quy tắc HTTP. Không được diễn giải 304 như JSON rỗng, danh sách sản phẩm trống hoặc thao tác thất bại.

### 3.3. Danh mục thay đổi: trả 200 mới

Giá sản phẩm thay đổi và ETag trở thành `"catalog-vi-v43"`. Client vẫn gửi tag cũ sẽ nhận:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 10:03:00 GMT
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "catalog-vi-v43"
Last-Modified: Fri, 27 Nov 2026 10:02:30 GMT

{
  "items": [
    {"id": "sku_1", "name": "Áo khoác", "priceMinor": 510000},
    {"id": "sku_2", "name": "Áo sơ mi", "priceMinor": 280000}
  ]
}
```

Khi nhận 200, client thay body và validator cũ bằng dữ liệu mới. Đó là logic cơ bản của conditional GET.

```mermaid
sequenceDiagram
  participant C as Client / HTTP Cache
  participant A as Origin API
  C->>A: GET /products
  A-->>C: 200 + JSON + ETag v42
  Note over C: Lưu body + metadata
  C->>A: GET + If-None-Match v42
  A-->>C: 304, không body
  Note over C: Tái dùng JSON đã lưu
  Note over A: Dữ liệu thay đổi thành v43
  C->>A: GET + If-None-Match v42
  A-->>C: 200 + JSON mới + ETag v43
```

## 4. ETag: cú pháp, strong và weak validator

**ETag** (*entity tag*) là giá trị opaque có cú pháp theo HTTP. Ví dụ:

```http
ETag: "product-rev-17"
```

Dạng yếu:

```http
ETag: W/"product-rev-17"
```

Dấu nháy kép là một phần cú pháp entity-tag. Tiền tố `W/` chỉ **weak validator**. Server có thể chọn chuỗi giá trị bên trong; client không được mặc định đó là timestamp, hash, version số hay dữ liệu có ý nghĩa nghiệp vụ.

### 4.1. Strong ETag

Strong ETag đáp ứng mức so sánh chặt cho representation data. Khi cùng strong ETag, hai representation phải tương đương ở mức cần thiết cho strong comparison, không chỉ “cùng ý nghĩa tổng quát”.

Ví dụ:

```http
ETag: "sha256-6ab41..."
```

Một strong tag có thể là hash bytes của representation hoặc revision nội bộ **nếu cách sinh revision bảo đảm không tái sử dụng cùng strong tag cho representation data khác nhau**.

Nếu nội dung đã đổi mà strong ETag không đổi, server có thể trả **304 sai**. Đây là vấn đề tính đúng đắn chứ không chỉ cache miss. Nếu strong ETag đổi dù bytes không đổi, cache có thể tải lại body không cần thiết nhưng ít nhất không dùng nhầm body mới/cũ do validator không hợp lệ.

### 4.2. Weak ETag

Weak ETag chấp nhận một quan hệ tương đương yếu hơn. Hai phiên bản JSON có thể khác khoảng trắng hoặc thứ tự field nhưng được server coi là tương đương ngữ nghĩa cho mục đích revalidation.

```http
ETag: W/"summary-rev-18"
```

Weak ETag hữu ích khi API không muốn hoặc không thể bảo đảm byte-identical representation nhưng vẫn muốn xác nhận dữ liệu không thay đổi theo mức cần thiết.

**Weak không có nghĩa kém an toàn hay không được dùng với conditional GET.** `If-None-Match` dùng **weak comparison** và có thể nhận weak ETag. Tuy nhiên, strong comparison trong `If-Match` yêu cầu **cả hai tag mạnh**.

### 4.3. So sánh weak và strong

| ETag client | ETag hiện tại | Weak comparison | Strong comparison |
|---|---|---|---|
| `"v7"` | `"v7"` | Khớp | Khớp |
| `W/"v7"` | `"v7"` | Khớp | Không |
| `"v7"` | `W/"v7"` | Khớp | Không |
| `W/"v7"` | `W/"v7"` | Khớp | Không |
| `"v7"` | `"v8"` | Không | Không |

Vì vậy:

- `If-None-Match: W/"v7"` có thể khớp selected representation với strong ETag `"v7"`.
- `If-Match: W/"v7"` không thỏa strong comparison với strong ETag `"v7"`.
- Không nên tự xóa tiền tố `W/` trước khi thực hiện mọi phép kiểm tra; loại điều kiện quyết định cách so sánh.

## 5. If-None-Match: request có điều kiện theo ETag

Một request có thể gửi một tag:

```http
If-None-Match: "v7"
```

Hoặc danh sách:

```http
If-None-Match: "v6", W/"v7", "other-version"
```

Với `GET` hoặc `HEAD`, khi một tag được so sánh yếu và **khớp** selected representation hiện tại, server thường trả **304** nếu request khác điều kiện lẽ ra thành công. Nếu không có tag nào khớp, server trả representation hiện hành, thường là **200**.

### 5.1. Wildcard

```http
If-None-Match: *
```

Ký tự `*` kiểm tra **có representation hiện tại** của resource đích hay không, không phải tìm một ETag có giá trị dấu sao. Trên GET/HEAD với representation tồn tại, điều kiện không thỏa nên có thể dẫn đến 304.

Trên phương thức có ý định ghi, ví dụ tạo tài nguyên **chỉ nếu chưa tồn tại**, `If-None-Match: *` giúp tránh ghi đè; nếu đã tồn tại, điều kiện không thỏa thường dẫn tới **412 Precondition Failed**. Không áp quy tắc “If-None-Match trùng = 304” cho mọi method.

### 5.2. Đừng tự viết parser ETag bằng so chuỗi đơn giản

Ví dụ sau không đầy đủ:

```javascript
// Không đủ cho HTTP thực tế.
if (request.headers["if-none-match"] === currentEtag) {
  return response304();
}
```

Nó không xử lý danh sách nhiều tag, weak comparison, wildcard, nhiều điều kiện HTTP hoặc header không hợp lệ.

Nên dùng parser HTTP/conditional request đã được kiểm thử. Nếu framework không có sẵn, cần tuân RFC và có bộ test bao phủ danh sách tag, weak/strong, ký tự opaque, wildcard và precedence.

## 6. Last-Modified và If-Modified-Since

**Last-Modified** là một validator dựa trên thời điểm server xác định selected representation được sửa gần nhất:

```http
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
```

Một client có thể hỏi:

```http
GET /v1/products/sku_1 HTTP/1.1
Host: api.example.test
If-Modified-Since: Thu, 26 Nov 2026 08:10:00 GMT
```

Nếu selected representation chưa được sửa **sau** thời điểm này theo validator đáng tin, server có thể trả:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:01:05 GMT
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
Cache-Control: public, max-age=60
```

Nếu biểu diễn đã thay đổi sau thời điểm gửi, hoặc không thể xác định điều kiện một cách đáng tin, server thường trả 200 với body mới khi request được phép.

### 6.1. HTTP-date và độ phân giải

Last-Modified dùng **HTTP-date**, thường biểu diễn tới **giây**. Đó là một giới hạn quan trọng:

```text
10:00:00.120  Price đổi từ 100 thành 120
10:00:00.840  Price đổi từ 120 thành 150

Cả hai có thể được biểu diễn ở HTTP-date: 10:00:00 GMT.
```

Nếu chỉ dùng mốc này mà không có bảo đảm thích hợp, server có thể không phân biệt hai lần cập nhật trong cùng một giây và trả 304 sai. ETag theo revision đủ tin cậy phù hợp hơn với dữ liệu thay đổi nhanh.

Các lưu ý:

- Nguồn timestamp phải đại diện cho selected representation, không phải chỉ cho một bảng.
- Định dạng theo HTTP-date và GMT, không đưa ISO 8601 tùy ý vào header.
- Đồng hồ giữa nhiều server có thể lệch; tránh dùng thời gian local của từng instance như một revision.
- Nếu không có mốc sửa đáng tin, **không bắt buộc** công bố Last-Modified.
- Thay đổi quyền truy cập hoặc dữ liệu join từ dịch vụ khác có thể làm representation thay đổi dù `updatedAt` của resource chính giữ nguyên.

### 6.2. Last-Modified khác freshness

`Last-Modified` nói về **thời điểm sửa**, không phải **thời điểm cache hết hạn**. Một tài nguyên sửa từ tháng trước vẫn có thể trả `Cache-Control: no-cache` để buộc revalidation trước mỗi lần dùng. Tài nguyên vừa sửa vẫn có thể có `max-age=60` nếu nghiệp vụ cho phép cache dùng bản fresh trong 60 giây.

## 7. Ưu tiên If-None-Match so với If-Modified-Since

Client/cache có thể gửi cả hai:

```http
GET /v1/products?category=apparel HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-vi-v42"
If-Modified-Since: Thu, 26 Nov 2026 08:10:00 GMT
```

**Quy tắc chuẩn:** Nếu `If-None-Match` xuất hiện, server phải **bỏ qua `If-Modified-Since`** khi đánh giá precondition này.

Giả sử selected representation có:

```text
Current ETag         = "catalog-vi-v43"
Current Last-Modified= Thu, 26 Nov 2026 08:10:00 GMT

Client If-None-Match = "catalog-vi-v42"
Client If-Modified-Since = Thu, 26 Nov 2026 08:10:00 GMT
```

ETag **khác**. Dù Last-Modified trùng, server không dùng mốc thời gian để kết luận “không thay đổi”; request GET thành công phải nhận 200 cùng representation mới. Quy tắc này giúp tránh một số trường hợp timestamp không đủ phân giải.

### 7.1. Bảng quyết định GET/HEAD

| Request | Validator hiện tại | Kết quả thường phù hợp |
|---|---|---|
| Không có precondition | — | `200`, GET có body |
| `If-None-Match: "v7"` | `"v7"` | `304`, không body |
| `If-None-Match: "v7"` | `"v8"` | `200`, body mới |
| `If-None-Match: W/"v7"` | `"v7"` | `304`, weak match |
| Danh sách nhiều tag | Một tag weak match | `304` |
| `If-None-Match: *` | Representation tồn tại | `304` với GET/HEAD |
| `If-Modified-Since: T`, không có If-None-Match | Chưa thay đổi sau T | `304` nếu đủ căn cứ |
| `If-Modified-Since: T`, không có If-None-Match | Đã thay đổi sau T | `200` |
| Có cả hai header | ETag khác, date trùng | `200`; bỏ qua date |
| Có cả hai header | ETag khớp, date khác | `304`; bỏ qua date |
| Header điều kiện không hợp lệ | Không thể đánh giá hợp lệ | Theo RFC/framework; không tạo 304 thiếu căn cứ |

Bảng giả định resource tồn tại, caller được phép đọc, và request **nếu bỏ điều kiện** sẽ có response thành công. Nếu thiếu quyền hoặc không có tài nguyên, không được trả 304 để che lỗi `401`/`403`/`404`.

## 8. Status 304: không body, cập nhật cache metadata

**`304 Not Modified`** là phản hồi của một conditional GET/HEAD cho phép client/cache dùng bản đã lưu. Nó **không** phải một JSON response mới, không phải HTTP error và không phải cách server báo “không có sản phẩm”.

Một số quy tắc thực tế:

- Không gửi JSON body, kể cả `{}` hay `[]`.
- Client phải có body cache thích hợp để tái sử dụng; nếu không có, cần lấy lại representation đầy đủ.
- Cache cập nhật metadata trên response đã lưu theo quy tắc HTTP.
- 304 khác `204 No Content`: 204 báo kết quả thành công không có content, 304 xác thực lại representation.
- Conditional HEAD cũng có thể nhận 304, dù HEAD vốn đã không có body.

Server tạo 304 cần gửi các header metadata có liên quan mà nó sẽ gửi ở 200, theo HTTP Semantics, ví dụ `Cache-Control`, `Content-Location`, `Date`, `ETag`, `Expires` và `Vary` khi áp dụng.

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 10:01:05 GMT
ETag: "catalog-vi-v42"
Cache-Control: public, max-age=60
Vary: Accept-Language
```

Không tự xem `Content-Length: 0` là bắt buộc cho 304. Quy định HTTP đối với `Content-Length` của 304 khác với response mang body thông thường; nên để framework/proxy tuân chuẩn xử lý.

### 8.1. Client không nên parse JSON trên 304

Một anti-pattern:

```javascript
// Sai: 304 không có JSON body.
const res = await http.get(url, {
  headers: { "If-None-Match": cachedEtag }
});
const data = await res.json();
```

Một luồng xử lý minh họa:

```javascript
async function loadCatalog(url, cacheEntry) {
  const headers = {};

  if (cacheEntry?.etag) {
    headers["If-None-Match"] = cacheEntry.etag;
  }

  const response = await http.get(url, { headers });

  if (response.status === 304) {
    if (cacheEntry?.body) {
      updateCacheMetadata(cacheEntry, response.headers);
      return cacheEntry.body;
    }
    // Không có representation để dùng với 304.
    return getFullRepresentationWithoutConditions(url);
  }

  if (response.status === 200) {
    const body = await response.json();
    storeRepresentationWithMetadata(url, body, response.headers);
    return body;
  }

  throw mapHttpError(response);
}
```

Mã giả chưa bao gồm đầy đủ cache key theo `Vary`, nhận diện tài khoản, concurrency, freshness, response không lưu được và lỗi mạng. Một browser/HTTP library có cache tuân chuẩn có thể tự hợp nhất 304 với representation đã lưu; ứng dụng không cần tự quản lý nếu stack đã làm đúng.

## 9. Freshness, stale và revalidation

Có hai cơ chế khác nhau:

1. **Freshness:** Trong một khoảng phù hợp theo `Cache-Control`, cache có thể đáp ứng từ bản lưu mà **không hỏi origin**.
2. **Revalidation:** Khi không còn fresh hoặc policy yêu cầu xác nhận, cache gửi request có điều kiện; origin trả 304 hoặc 200.

```mermaid
flowchart TD
  A["Client cần GET"] --> B{"Cache có bản được phép dùng?"}
  B -->|Không| C["GET bình thường tới origin"]
  C --> D["200 + body + validator"]
  B -->|Có| E{"Đang fresh theo chính sách?"}
  E -->|Có| F["Dùng body cache, không gọi origin"]
  E -->|Không| G["Conditional GET tới origin"]
  G --> H{"HTTP status?"}
  H -->|304| I["Dùng body cũ, cập nhật metadata"]
  H -->|200| J["Dùng body mới, thay cache entry"]
  H -->|Lỗi| K["Xử lý lỗi hoặc stale policy cụ thể"]
```

### 9.1. Cache-Control thường dùng

| Chỉ thị | Ý nghĩa chính | Quan hệ với validator |
|---|---|---|
| `public` | Response có thể được shared cache lưu khi các điều kiện khác cho phép | Phù hợp tài nguyên thật sự công khai |
| `private` | Response chỉ dành cho private cache, không cho shared cache dùng chung | Thích hợp một số dữ liệu cá nhân |
| `max-age=60` | Freshness lifetime 60 giây | Hết fresh thường cần revalidation |
| `no-cache` | Cache phải xác thực lại thành công trước khi tái sử dụng | Vẫn có thể lưu body và dùng ETag |
| `no-store` | Cache không được lưu response theo quy định | Không còn body để revalidate theo cách cache thông thường |
| `must-revalidate` | Ràng buộc việc dùng stale response | Không thay thế ETag |
| `stale-while-revalidate` | Có thể phục vụ stale trong khoảng được phép và xác thực lại nền | Cần đánh giá sai số dữ liệu, hạ tầng và policy |

**`no-cache` không nghĩa là “không được lưu”**. Một response có `Cache-Control: no-cache` cùng ETag có thể được lưu và kiểm tra lại trước khi tái sử dụng. Nếu dữ liệu rất nhạy cảm và chính sách yêu cầu không lưu, `no-store` phù hợp hơn.

### 9.2. Tài nguyên có max-age vẫn có thể thay đổi ở origin

Nếu response `max-age=300` và origin thay đổi sau 10 giây, một cache đang giữ bản fresh **có thể tiếp tục phục vụ bản cũ** trong freshness lifetime theo chính sách. Đó là trade-off freshness/hiệu năng, không phải lỗi ETag. Nếu nghiệp vụ yêu cầu xác nhận mỗi lần, dùng policy phù hợp hơn như revalidation bắt buộc.

## 10. Nguồn tạo ETag: hash hay revision?

Các cách sinh validator thường gặp:

| Cách tạo ETag | Ưu điểm | Rủi ro |
|---|---|---|
| Hash của bytes serialized response | Gắn với dữ liệu được truyền thực tế | Vẫn phải tính/serialize body trước khi biết có thể 304 |
| Version/revision của DB row | Rẻ, dễ đọc metadata | Có thể thiếu thay đổi ở bảng liên quan |
| Revision của collection/materialized view | Có thể kiểm tra nhanh danh sách lớn | Phải tăng revision khi membership/sort thay đổi |
| Hash được tính/lưu trước theo nội dung | Tiết kiệm tính lại mỗi GET | Quy trình cập nhật hash cần nguyên tử, đúng |
| Last-Modified từ timestamp nguồn | Dễ triển khai nếu timestamp đã có | Độ phân giải và vấn đề đồng hồ |

ETag không bắt buộc là hash. Nếu một version tăng mỗi khi dữ liệu hiển thị thay đổi và server bảo đảm strong equivalence, có thể dùng revision làm thành phần tag.

### 10.1. Mọi trường hiển thị phải tham gia revision

Giả sử response:

```json
{
  "id": "sku_1",
  "name": "Áo khoác",
  "priceMinor": 490000,
  "availability": "in_stock"
}
```

`name` và `priceMinor` đến từ product DB, nhưng `availability` đến từ inventory service. Nếu ETag chỉ dựa trên `products.version`, thay đổi tồn kho có thể không làm đổi tag mặc dù body khác.

Cách giải quyết:

1. Tách endpoint hoặc data freshness theo nghiệp vụ.
2. Tạo revision tổng hợp từ các dependency nếu có thể nhất quán.
3. Materialize representation/aggregate version rồi cache.
4. Tính ETag từ body thực tế khi hiệu năng chấp nhận được.
5. Không công bố validator thiếu độ tin cậy chỉ để có tỷ lệ 304 cao.

**Không trả 304 khi không biết chắc selected representation còn tương ứng với validator.**

### 10.2. Collection, filter và phân trang

Với `GET /v1/products?category=apparel&sort=price&offset=50&limit=25`, body có thể đổi khi:

- Một sản phẩm mới được thêm trước vị trí offset 50.
- Một sản phẩm bị xóa hoặc đổi category.
- Giá một item khiến thứ tự sort đổi.
- Quyền xem item thay đổi.
- Field response từ một service khác thay đổi.

Không thể chỉ dựa vào `MAX(updatedAt)` của 25 item hiện đang ở trang để khẳng định toàn bộ representation không thay đổi. Membership và vị trí của các item cũng quan trọng.

Cần revision bao phủ **tập kết quả được chọn và thứ tự**, hoặc tính validator từ snapshot kết quả thực tế. Và nhớ rằng **ETag không biến quét offset nhiều trang thành một snapshot nhất quán**: mỗi request có thể quan sát dữ liệu ở thời điểm khác.

### 10.3. ETag ổn định qua nhiều instance

Một hệ thống load-balanced không nên sinh ETag từ random number mỗi request hoặc từ tên instance. Nếu API A trả `"A-v42"`, API B trả `"B-v42"` cho cùng representation, client sẽ nhận 200 dư thừa.

Nguy hiểm hơn, nếu hai instance trả cùng strong ETag dù serialize body khác nhau, client có thể dùng cache sai. Cần thống nhất version, serialization/representation variation và cách sinh validator giữa các instance.

## 11. Race condition giữa lấy validator và tạo body

Một race tinh vi:

```text
T0: Handler đọc revision = 42.
T1: Transaction khác cập nhật product sang revision = 43.
T2: Handler xây body từ dữ liệu mới của revision 43.
T3: Handler trả body revision 43 cùng ETag "v42".
```

Client lưu representation mới với validator cũ, làm lần revalidation tiếp theo sai hoặc khó dự đoán. Để tránh:

- Dùng DB snapshot/transaction có tính nhất quán đủ cho cả metadata và body.
- Tính tag từ đúng bytes sau serialization.
- Dùng bản materialized immutable theo revision.
- Nếu phát hiện version thay đổi giữa hai bước, đọc lại theo retry budget phù hợp.
- Với aggregator nhiều service, định nghĩa rõ điểm nhất quán có thể bảo đảm.

Cũng cần tránh race ngược: trả 304 dựa trên version cũ ngay trước khi một cập nhật commit. Câu hỏi là **selected representation được xem là hiện hành tại điểm đánh giá nào** và có hợp đồng nhất quán phù hợp hay không. Không thể đòi toàn bộ thế giới đứng yên sau khi server đã đưa ra response, nhưng phải tránh ghép body/validator từ các snapshot khác nhau.

## 12. Vary, Content-Encoding và ngôn ngữ

Cache cần phân biệt representation theo các header mà server dùng để lựa chọn.

```http
Vary: Accept-Language, Accept-Encoding
```

Nếu server trả JSON tiếng Việt hoặc tiếng Anh, cần tách các variant. Với content encoding, strong validator phải phù hợp representation data.

### 12.1. Strong ETag và gzip

Hai response có cùng nội dung logic nhưng khác bytes do content coding:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "product-v15-gzip"
```

Và:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "product-v15-identity"
```

Suffix trong tag chỉ là ví dụ; không bắt buộc theo chuẩn. Điều cần đảm bảo là **strong tag không được gán giống nhau cho representation data khác nhau**. Weak tag có thể được dùng chung cho các biến thể tương đương ngữ nghĩa theo quy tắc weak validator.

### 12.2. Query, tenant và authorization

Path/query là một phần của URI được cache phân biệt, nhưng **quyền caller** có thể phụ thuộc server-side principal chứ không hiện thành một header dễ thêm vào `Vary`.

Ví dụ `GET /v1/me/profile` luôn là cùng URL nhưng trả dữ liệu khác theo account đang đăng nhập. Không thể chia sẻ cùng cache entry giữa hai người chỉ vì ETag giống nhau hoặc đều có `Authorization`. Cần policy `private`/`no-store`, hoặc tự xây cache theo identity/tenant/scope với invalidation đáng tin nếu thật sự cần.

**`Vary: Authorization` không phải giải pháp phân quyền tự động.** Vary chỉ là cơ chế chọn cache response theo header; người dùng mất quyền vẫn cần bị chặn, và shared cache không được vô tình phục vụ dữ liệu riêng tư.

## 13. Phân quyền phải được kiểm tra trước khi trả 304

Request:

```http
GET /v1/accounts/acc_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
If-None-Match: "acc-204-v7"
```

Nếu token sai, hết hạn hoặc người gọi không có quyền xem `acc_204`, server phải trả `401`/`403`/`404` theo chính sách, **không trả 304 chỉ vì tag khớp**.

Lý do:

1. 304 có thể làm lộ thông tin “bản ghi tồn tại và có cùng version”.
2. Client có thể dùng lại body chứa dữ liệu không còn được phép đọc.
3. Quyền ở cấp trường có thể thay đổi representation dù dữ liệu nghiệp vụ không thay đổi.
4. Cache key theo tenant/role có thể bị sai nếu dựa vào header do client tự khai.

### 13.1. Cache cho dữ liệu riêng tư

| Dữ liệu | Hướng thiết kế |
|---|---|
| Danh mục công khai | `public` và freshness/ETag hợp lý |
| Profile riêng tư nhưng cho phép client lưu | `private, no-cache` hoặc chính sách tương đương nếu revalidate mỗi lần |
| Giao dịch/tài chính nhạy cảm | `no-store` nếu chính sách không cho phép lưu cache |
| Tài nguyên theo tenant và role | Kiểm tra scope ở mỗi request; tránh shared cache sai key |
| Endpoint hỗ trợ có quyền tạm thời | Chú ý thu hồi quyền, cache invalidation và stale representation |

`private` ngăn shared cache sử dụng theo ngữ nghĩa HTTP, nhưng không tự đảm bảo ứng dụng đã tách đúng session khi một thiết bị/browser thay tài khoản. Với dữ liệu nhạy cảm, cần đánh giá lifecycle và quyền riêng tư chứ không tối ưu chỉ theo tỷ lệ 304.

## 14. Luồng server xử lý conditional GET

Một luồng cơ bản:

```mermaid
flowchart TD
  A["GET hoặc HEAD"] --> B["Authentication và authorization"]
  B --> C{"Có quyền và resource tồn tại?"}
  C -->|Không| X["401/403/404 theo policy"]
  C -->|Có| D["Chọn representation/variant"]
  D --> E["Lấy validator hiện hành đáng tin"]
  E --> F{"Có If-None-Match?"}
  F -->|Có| G{"Weak comparison khớp?"}
  G -->|Có| H["304, không body, trả metadata"]
  G -->|Không| I["200, representation mới"]
  F -->|Không| J{"Có If-Modified-Since hợp lệ?"}
  J -->|Có| K{"Chưa sửa sau thời điểm đó?"}
  K -->|Có| H
  K -->|Không| I
  J -->|Không| I
```

Đây là sơ đồ **rút gọn** cho GET/HEAD khi không có các precondition khác. HTTP còn có `If-Match`, `If-Unmodified-Since` và `If-Range` với thứ tự xử lý riêng. Không dùng sơ đồ rút gọn để thay thế toàn bộ conditional request evaluator trong framework.

### 14.1. Mã giả backend

```javascript
async function getProduct(request, principal) {
  // Authentication được thực thi ở middleware.
  const product = await repository.findVisible({
    id: request.params.id,
    tenantId: principal.tenantId
  });

  if (!product) return notFound();

  const selection = selectRepresentation(request, principal, product);
  const validators = await getValidatorsForSelection(selection);

  // Helper phải parse đúng If-None-Match list, wildcard, weak comparison.
  if (hasHeader(request, "If-None-Match")) {
    if (matchesIfNoneMatch(request, validators.etag)) {
      return notModifiedWithMetadata(selection, validators);
    }
  } else if (
    hasUsableIfModifiedSince(request) &&
    notModifiedSince(request, validators.lastModified)
  ) {
    return notModifiedWithMetadata(selection, validators);
  }

  // Dựng body và validator phải nhất quán với cùng snapshot.
  const body = await buildPermittedBody(selection, product);

  return json200(body, {
    etag: validators.etag,
    lastModified: validators.lastModified,
    cacheControl: selection.cacheControl,
    vary: selection.vary
  });
}
```

**Giới hạn:** Đây là pseudocode. Production code phải xử lý đầy đủ thứ tự preconditions, response header đúng chuẩn, HEAD, các status khác, concurrency và representation variants. `matchesIfNoneMatch` phải thực hiện weak comparison. Ngoài ra **phải đảm bảo validator và body thuộc cùng bản dữ liệu**; nếu dữ liệu đổi trong lúc xây body, cần snapshot/recheck hoặc tạo tag từ body thực tế.

### 14.2. Có thể giảm truy vấn DB không?

Nếu DB có `representation_version` đáng tin, server có thể đọc metadata nhỏ:

```sql
SELECT representation_version, last_modified
FROM product_representations
WHERE product_id = :product_id
  AND locale = :locale;
```

Nếu tag khớp và điều kiện cho phép, backend trả 304 mà không truy vấn toàn bộ body. Tuy nhiên query vẫn phải nằm trong phạm vi quyền và version phải cập nhật khi **mọi field hiển thị** thay đổi.

Hash trực tiếp toàn body đơn giản hơn về correctness cho nhiều tài nguyên nhỏ, nhưng có thể không giảm CPU/serialization. Tối ưu cần được đánh giá bằng metric thực tế.

## 15. HEAD và request có điều kiện

`HEAD` yêu cầu metadata giống GET cho resource tương ứng nhưng **không có response body**.

```http
HEAD /v1/reports/report_812 HTTP/1.1
Host: api.example.test
Accept: application/pdf
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
ETag: "report-812-v4"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
Cache-Control: private, max-age=60
```

Client có thể gửi `If-None-Match` trong HEAD. Nếu tag khớp, server có thể trả `304` theo HTTP conditional semantics. Vì HEAD vốn không có body, lợi ích chủ yếu là **xác nhận metadata và trạng thái biểu diễn**, không phải tiết kiệm body mà HEAD sẽ truyền.

HEAD vẫn phải kiểm tra authentication/authorization. Thậm chí ETag, timestamp và kích thước file có thể là metadata nhạy cảm.

## 16. Phân biệt kiểm tra khi đọc với precondition khi ghi

Các header conditional thường bị nhầm:

| Header | Ngữ nghĩa sử dụng | Kết quả khi điều kiện không thỏa |
|---|---|---|
| `If-None-Match` trên GET/HEAD | Tránh tải lại representation không đổi | `304` |
| `If-Modified-Since` trên GET/HEAD | Chỉ tải lại khi sửa sau mốc thời gian | `304` |
| `If-Match` trên PUT/PATCH/DELETE | Chỉ ghi nếu representation còn khớp validator mạnh | Thường `412 Precondition Failed` |
| `If-Unmodified-Since` trên thao tác ghi | Chỉ thực hiện nếu chưa đổi sau mốc đã biết | Thường `412` |
| `If-None-Match: *` khi tạo mới | Chỉ ghi nếu representation chưa tồn tại | Thường `412` nếu đã tồn tại |

Ví dụ optimistic concurrency:

```http
PATCH /v1/products/sku_1 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "prod-v42"

{"name":"Áo khoác mới"}
```

Nếu current strong ETag không khớp:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Dữ liệu đã thay đổi",
  "status": 412,
  "detail": "Hãy đọc lại phiên bản hiện tại trước khi cập nhật."
}
```

ETag phục vụ so khớp version representation. Nó **không phải idempotency key**: idempotency key nhận diện một ý định nghiệp vụ qua các lần retry; If-Match bảo vệ dữ liệu khỏi lost update khi các ý định khác nhau cùng sửa.

## 17. CDN, gateway, proxy và content transformation

Một tuyến production có thể gồm:

```text
Client
  ↓
CDN / HTTP Cache
  ↓
API Gateway / Reverse Proxy
  ↓
Origin API
  ↓
Database và services
```

CDN có thể trả bản fresh không qua origin, hoặc gửi conditional GET khi stale. Gateway có thể nén JSON, bỏ/thêm header hoặc chuyển đổi body. Nếu gateway làm thay đổi bytes của representation mà không giữ nhất quán strong ETag, client có thể nhận validator không còn đúng.

Cần xác định:

- Tầng nào tạo ETag và gắn cache policy?
- Tầng nào nén/transform representation?
- ETag có khác cho gzip và identity không?
- `Vary: Accept-Encoding`, `Accept-Language` có được chuyển đúng qua tất cả hop không?
- Proxy có xử lý `304` và metadata cache đúng không?
- CDN có được phép cache response mang `Authorization` không, theo policy hiện hành?
- Có nguy cơ tráo cache entry giữa các tenant hoặc người dùng không?

Không chỉ unit test ở origin. Kiểm tra qua **toàn tuyến** với cấu hình gần production mới phát hiện được những lỗi cache-key và content coding.

## 18. API danh sách, tổng hợp và dữ liệu thay đổi nhanh

Không phải endpoint nào cũng nên dùng cùng một chính sách.

| Endpoint | Đặc điểm | Lựa chọn có thể cân nhắc |
|---|---|---|
| `GET /v1/countries` | Dữ liệu ít đổi | Freshness tương đối dài, ETag/Last-Modified |
| `GET /v1/products/{id}` | Tài nguyên thay đổi vừa phải | ETag theo representation revision |
| `GET /v1/products?filter=...` | Membership và sort thay đổi | Validator collection/revision đúng hoặc hash kết quả |
| `GET /v1/stock/{sku}` | Tồn kho thay đổi nhanh | Cache ngắn hoặc không cache theo yêu cầu |
| `GET /v1/payment-jobs/{id}` | Job trạng thái tiến triển | ETag theo version job, polling có quota |
| `GET /v1/me/profile` | Dữ liệu riêng tư | Private/no-store, kiểm tra quyền trước 304 |
| `GET /v1/reports/{id}/download` | File immutable sau khi chốt | Strong ETag phù hợp, policy tải file theo quyền |
| `GET /v1/analytics/summary` | Tổng hợp nhiều nguồn | Snapshot revision/materialized view hoặc freshness rõ |

Một endpoint `GET /v1/payment-jobs/{id}` có thể trả 304 trong lúc job vẫn processing; điều đó chỉ nói **status representation chưa đổi kể từ lần trước**. Nó không chứng minh công việc đã hoàn tất, không tự hủy job và không thay thế cơ chế xác định trạng thái terminal.

### 18.1. Caching không tạo tính nhất quán xuyên nhiều request

Một client đọc 10 trang danh sách bằng offset có thể thấy tập dữ liệu thay đổi giữa các request. Dù mỗi trang có ETag/Last-Modified đúng, nó vẫn có thể bỏ sót hoặc gặp trùng item khi một item được thêm/xóa trước trang đang đọc. Nếu yêu cầu snapshot đầy đủ, cần cơ chế snapshot/cursor có hợp đồng riêng.

## 19. Đo hiệu năng trước và sau

Tỷ lệ 304 cao chưa chắc đồng nghĩa tối ưu có giá trị nếu mỗi lượt revalidation vẫn phải query DB nặng và serialize JSON để tính hash.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ `304` trên conditional requests | Mức độ reuse body |
| Fresh cache hit tại CDN/client | Số lần không cần đến origin |
| Byte response và egress bandwidth | Mức tiết kiệm truyền tải |
| p50/p95/p99 latency | Người dùng/client có nhận response nhanh hơn không? |
| CPU serialize/hash body | Có tốn chi phí để tạo validator? |
| DB query count/cost | ETag có giúp tránh truy vấn nặng không? |
| Origin revalidation RPS | Có nhiều client cùng hỏi origin một lúc không? |
| False cache miss | ETag đổi dù body thực chất tương đương |
| Stale/incorrect cache incidence | Có dữ liệu sai vì revision hoặc key không đúng không? |
| 304 theo tenant/role | Có sai phạm vi quyền hay rò rỉ metadata không? |

### 19.1. Revalidation stampede

Nếu hàng nghìn cache cùng hết hạn lúc 10:00:00, chúng có thể cùng gửi `If-None-Match` tới origin. Dù nhiều request nhận 304, origin vẫn có thể bị dồn tải.

Các biện pháp bổ trợ tùy stack:

- Cache freshness lifetime phù hợp.
- Coalescing/single-flight revalidation ở cache hoặc gateway.
- Background refresh của materialized data.
- Giới hạn concurrency, quota, backpressure.
- Stale policy có kiểm soát nếu nghiệp vụ chấp nhận.
- Giám sát origin RPS thay vì chỉ byte response.

Không kéo dài cache lifetime của dữ liệu tài chính, tồn kho hoặc quyền riêng tư vượt sai số chấp nhận được chỉ để tăng hit rate.

## 20. Bộ kiểm thử HTTP và bảo mật

| Ca kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| GET lần đầu | Không validator | `200`, body, ETag hợp lệ |
| ETag khớp | If-None-Match current tag | `304`, **không body** |
| ETag khác | If-None-Match old tag | `200`, body mới |
| Weak match | Client W/"v7", server "v7" | `304` với If-None-Match |
| Nhiều ETag | Một tag trong danh sách khớp | `304` |
| Wildcard | If-None-Match *, resource hiện có | `304` trên GET/HEAD |
| Last-Modified khớp | IMS bằng mốc cuối đáng tin | `304` nếu không đổi sau mốc |
| Last-Modified cũ | IMS trước lần cập nhật | `200` |
| Hai header điều kiện | ETag khác, timestamp trùng | `200` vì ETag ưu tiên |
| Hai header điều kiện | ETag khớp, timestamp khác | `304` vì ETag ưu tiên |
| Client mất body cache | Nhận 304 nhưng không có representation | Không parse JSON rỗng; lấy lại full body |
| HEAD bình thường | Request HEAD | Metadata, không body |
| HEAD có điều kiện | ETag khớp | `304`, không body |
| Không có quyền | Token hết hạn, thiếu quyền | `401/403/404` theo policy, **không 304** |
| Khác tenant | ETag của A dùng với B | Không match/trả dữ liệu chéo |
| Thu hồi quyền field | Caller mất quyền đọc email | Không hợp thức hóa body cũ chứa email |
| Dữ liệu private | Cache/CDN nhiều người dùng | Không phục vụ nhầm representation |
| Hai locale | VI và EN cùng URI | `Vary`/variant đúng |
| Compression | Gzip và identity | Strong ETag khác nếu bytes khác |
| Thêm item collection | Item mới làm thay page membership | Validator trang liên quan cập nhật |
| DB join thay đổi | Inventory đổi, product row giữ nguyên | Không trả 304 sai |
| Race body/version | DB đổi giữa hai query | Body và ETag cùng snapshot |
| Gateway compression | HTTP end-to-end | ETag/Vary đúng qua proxy |
| 304 metadata | Date, Cache-Control, ETag, Vary | Header đúng, body vắng mặt |
| Request không điều kiện | GET không validator | Không tự trả 304 |
| Lỗi nội bộ | DB không sẵn sàng | Không dùng ETag cũ để che 5xx thiếu căn cứ |
| If-Match weak | Weak tag trên PATCH | Không qua strong comparison |
| If-Match stale | Version bị đổi | `412`, không ghi |
| Nhiều update trong một giây | Last-Modified trùng giây | Tránh false 304 qua version/ETag |
| Đổi tài khoản tại browser | /me/profile cùng URL | Không dùng body của identity trước |

Sau test, xác minh **body cache và representation thật**, không chỉ mã HTTP. Một hệ thống có thể trả 304 đúng cú pháp nhưng sai variant/tenant, khiến client dùng dữ liệu lỗi thời hoặc trái quyền.

## 21. Những anti-pattern thường gặp

**“304 là API trả danh sách rỗng.”** Sai. 304 không có representation body; client dùng lại bản đã lưu.

**“ETag giống nhau vì updatedAt của một row giống nhau.”** Không đủ nếu body còn phụ thuộc bảng/nguồn khác.

**“Cứ có If-Modified-Since thì chỉ cần so timestamp.”** Sai khi If-None-Match cùng tồn tại; ETag ưu tiên.

**“Weak ETag không dùng được để GET.”** Sai; If-None-Match dùng weak comparison.

**“Weak ETag an toàn cho If-Match.”** Sai; If-Match yêu cầu strong comparison.

**“max-age=300 chứng minh origin không thay đổi trong 300 giây.”** Không; đó là chính sách freshness của cache, không khóa dữ liệu.

**“no-cache = no-store.”** Sai; no-cache cho phép lưu nhưng yêu cầu revalidate trước khi tái dùng.

**“Có Vary thì CDN tự phân quyền được.”** Vary phân biệt request headers, không kiểm tra identity/tenant.

**“Khớp ETag thì bỏ qua authorization.”** Sai; 304 có thể làm lộ metadata và hợp thức hóa representation trái quyền.

**“Mỗi instance tự tạo random ETag cũng được.”** Làm mất cache hit và có thể gây bất nhất.

**“Strong ETag của gzip và identity có thể dùng chung bất kể bytes.”** Không đúng strong representation equivalence.

**“Hash toàn body luôn giảm CPU.”** Có thể vẫn phải xây toàn bộ body để tính hash; lợi ích chủ yếu là network.

**“ETag giải quyết snapshot phân trang.”** Không; mỗi request vẫn thấy một thời điểm dữ liệu khác.

## 22. Tình huống thực hành

Nhóm phát triển cần tối ưu hai endpoint:

1. `GET /v1/catalog/products?locale=vi`, danh mục công khai cập nhật vài lần/ngày.
2. `GET /v1/me/billing-summary`, tài khoản thanh toán có dữ liệu nhạy cảm theo người gọi.

### Danh mục công khai

Hợp đồng minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "catalog-vi-rev-85"
Last-Modified: Thu, 26 Nov 2026 08:10:00 GMT
```

Client cache body 300 giây theo quy tắc. Khi cần revalidate:

```http
GET /v1/catalog/products?locale=vi HTTP/1.1
If-None-Match: "catalog-vi-rev-85"
```

Server trả 304 nếu revision thực sự bao phủ **toàn selected representation**, kể cả sản phẩm thêm/xóa và thứ tự sort. Khi nội dung đổi, trả 200 mới.

### Billing summary riêng tư

Hợp đồng thận trọng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

Không bắt buộc có ETag nếu dữ liệu và policy không phù hợp cho lưu cache. Nếu sản phẩm thực sự cần private revalidation, phải giải quyết thêm: cache tách identity/session, quyền field, validator theo representation được phép, thu hồi quyền, và không phục vụ body cũ cho một tài khoản khác.

**Câu hỏi tự kiểm tra:**

1. Tại sao client không thể chỉ parse JSON khi nhận `304`?
2. Server có ETag `"v8"` nhưng client gửi `If-None-Match: "v7"` và `If-Modified-Since` khớp ngày sửa. Cần ưu tiên điều kiện nào?
3. Weak ETag dùng được với If-None-Match không? Với If-Match không?
4. ETag dựa vào version sản phẩm có thể sai thế nào nếu tồn kho nằm ở service khác?
5. Vì sao `private` không tự bảo vệ khỏi lỗi đổi account tại client?
6. Vì sao tỷ lệ 304 cao nhưng CPU của origin vẫn có thể cao?

**Gợi ý đáp án:** (1) 304 không có body; (2) If-None-Match, thường trả 200 mới; (3) có với weak comparison, không thỏa strong comparison; (4) body đổi nhưng version không đổi; (5) ứng dụng phải quản lý scope/session của cache; (6) backend có thể vẫn query và serialize toàn bộ body để tính ETag.

## 23. Checklist áp dụng ETag và Last-Modified

- [ ] Đã định nghĩa URI, query, headers và selected representation của endpoint.
- [ ] ETag có cú pháp đúng, opaque, ổn định và không chứa bí mật.
- [ ] Phân biệt strong/weak ETag và so sánh đúng loại.
- [ ] Không dùng cùng strong ETag cho content coding có representation bytes khác nhau.
- [ ] Last-Modified có mốc thời gian đáng tin, tính cả độ phân giải giây và clock.
- [ ] Nếu có If-None-Match thì bỏ qua If-Modified-Since.
- [ ] Conditional GET/HEAD trả 304 đúng điều kiện và không có body.
- [ ] 304 mang metadata cache cần thiết, không được dùng như một lỗi nghiệp vụ.
- [ ] 200 trả body và validators thuộc cùng snapshot của selected representation.
- [ ] Authentication, tenant/object/field authorization chạy trước khi trả 304.
- [ ] Cache-Control chọn public/private/no-cache/no-store theo policy.
- [ ] Vary bao phủ header chọn variant, không coi Vary là bảo mật thay auth.
- [ ] CDN/gateway xử lý compression/ETag/cache key nhất quán.
- [ ] Revision bao phủ joins, collection membership, sort, page và các field được trả.
- [ ] Client/cache giữ và tái sử dụng đúng body khi nhận 304, không parse JSON rỗng.
- [ ] HEAD, If-Match và các precondition khác tuân HTTP semantics.
- [ ] Có test update cùng giây, body/version race, multi-instance và proxy biến đổi body.
- [ ] Đã đo byte egress, origin RPS, serialization CPU, DB cost và latency.
- [ ] Dữ liệu nhạy cảm không bị chia sẻ hoặc xác nhận trái quyền chỉ để tăng cache hit.
- [ ] SDK/OpenAPI mô tả validator, Cache-Control và response 200/304 thích hợp.

**Kết luận:** ETag và Last-Modified giúp HTTP xác minh **biểu diễn đã lưu có còn phù hợp hay không**. Conditional GET/HEAD có thể giảm lớn băng thông khi dữ liệu không đổi, nhưng chỉ an toàn nếu validator đại diện đúng selected representation, 304 không có body, cache policy và `Vary` đúng, và phân quyền luôn được kiểm tra. Đây là cách nâng hiệu năng bằng **hợp đồng HTTP chính xác**, không phải mẹo bỏ qua truy vấn hoặc bảo mật.

### Tài liệu chuẩn để đối chiếu

- **RFC 9110 — HTTP Semantics**: Conditional Requests, ETag, Last-Modified, If-None-Match, If-Modified-Since, If-Match và 304. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9111 — HTTP Caching**: freshness, revalidation, Cache-Control và Vary. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 5861 — HTTP Cache-Control Extensions**: stale-while-revalidate và stale-if-error. https://www.rfc-editor.org/rfc/rfc5861
- **RFC 9457 — Problem Details for HTTP APIs**: cấu trúc lỗi precondition theo hợp đồng. https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**: mô tả headers và responses 200/304/412. https://spec.openapis.org/oas/v3.1.1.html
- **MDN — HTTP conditional requests**: ví dụ và tham khảo thực hành. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests
