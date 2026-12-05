# Xác thực lại bằng ETag và If-None-Match

Một người dùng mở trang sản phẩm lúc 10:00 và mở lại lúc 10:01. Nếu thông tin sản phẩm **không thay đổi**, việc gửi lại toàn bộ JSON có thể lãng phí băng thông, CPU serialization và thời gian truyền. Nhưng nếu trang chỉ giữ bản cũ theo TTL rất dài, người dùng có thể **không thấy những cập nhật mới**. HTTP giải quyết phần quan trọng của bài toán bằng **xác thực lại có điều kiện (conditional request)**: client giữ bản nội dung cũ cùng một **ETag**; lần sau gửi `If-None-Match` để hỏi server liệu biểu diễn ấy còn phù hợp không.

Nếu validator vẫn khớp, server có thể trả **`304 Not Modified` không kèm response body**, cho phép client/cache tiếp tục sử dụng bản đã lưu. Nếu biểu diễn thay đổi, server trả **`200 OK` cùng nội dung mới và ETag mới**. Cách này không đồng nghĩa với việc một hệ thống đã tự giảm số lần đọc PostgreSQL: để quyết định 304, origin vẫn phải biết trạng thái hiện hành của dữ liệu. Vì vậy, thiết kế đúng cần nối **HTTP revalidation** với **Caffeine, Redis, TTL, invalidation, dữ liệu phiên bản và giám sát hiệu quả**.

Bài **“Xác thực lại bằng ETag và If-None-Match”** thuộc chương **Cache HTTP** của module **DATA_CACHING**. Mục tiêu là hiểu chính xác semantics của ETag/conditional GET, phân biệt **strong và weak validators**, triển khai an toàn trong Spring, tổ chức HTTP cache kết hợp cache ứng dụng, xử lý quyền và đa tenant, rồi đo hiệu quả về **độ trễ, băng thông, tải nguồn và độ mới**. Không có yêu cầu đặc biệt bổ sung cho bài học.

## 1. Vấn đề: gửi lại payload không thay đổi

Giả sử endpoint:

```http
GET /api/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

Trả về:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: private, max-age=30
ETag: "product-v3-vi-r42"
Vary: Accept-Language

{"id":"p-42","name":"Balo","priceMinor":250000}
```

Ở đây:

- `200 OK` kèm **biểu diễn** của một sản phẩm.
- `ETag` là một **entity tag** đại diện cho phiên bản biểu diễn được server chọn.
- `Cache-Control: private, max-age=30` cho phép một cache riêng tư giữ response và coi nó còn mới theo quy tắc HTTP freshness trong một khoảng tương ứng.
- `Vary: Accept-Language` cho biết ngôn ngữ request ảnh hưởng tới biểu diễn, nên cache không thể dùng tùy tiện bản tiếng Việt cho request tiếng khác.

Nếu người dùng yêu cầu lại sau khi bản response trở nên stale, client có thể dùng ETag đã lưu:

```http
GET /api/products/p-42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
If-None-Match: "product-v3-vi-r42"
```

Nếu server xác định **biểu diễn hiện hành vẫn khớp**:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v3-vi-r42"
Cache-Control: private, max-age=30
Vary: Accept-Language
Date: Sat, 05 Dec 2026 03:00:30 GMT

```

Response **không có message body**. Client/cache có thể kết hợp metadata mới với **bản body đã lưu trước đó**, thay vì tải lại JSON. Giá trị ETag và thời gian ở ví dụ là minh họa; không phải dữ liệu từ API đang hoạt động.

**Điểm cần nhớ:** `304` chỉ hữu ích để tái sử dụng một bản đã có. Một client **không giữ bản nội dung gốc** thì chỉ nhận `304` không đủ để hiển thị sản phẩm.

## 2. ETag là gì và không phải là gì?

**ETag** là HTTP response header chứa một **opaque validator**: một chuỗi do server quyết định, dùng để kiểm tra một biểu diễn hiện hành có phù hợp với biểu diễn đã biết hay không.

Ví dụ hợp lệ về cú pháp:

```http
ETag: "rev-42"
ETag: "sha256-opaque-abcdef"
ETag: W/"rev-42"
```

ETag **không nhất thiết là hash nội dung**. Nó có thể được sinh từ content hash, revision của read model hoặc một version identifier khác, **miễn là bảo đảm ngữ nghĩa validator phù hợp với biểu diễn**.

ETag không tự:

- Là mã xác minh chữ ký số hay bảo đảm tính toàn vẹn chống kẻ tấn công.
- Chứng minh dữ liệu mới nhất từ database đã được đọc.
- Thực hiện authentication/authorization.
- Đặt TTL, eviction policy hoặc memory budget.
- Là một distributed lock hay optimistic transaction của PostgreSQL.
- Tạo cache hit trong Caffeine/Redis nếu ứng dụng chưa thiết kế.
- Bảo đảm hai định dạng/ngôn ngữ/compression variant có cùng bytes.

### Yêu cầu quan trọng nhất khi tạo validator

Nếu server trả `304` dù **biểu diễn thực tế đã đổi**, client có thể hiển thị bản cũ. Do đó, hệ thống **không được tái sử dụng cùng một ETag cho hai biểu diễn không tương đương theo semantics validator đã công bố**.

Ngược lại, nếu server tạo ETag mới mặc dù body không đổi, client có thể nhận `200` thừa: lãng phí hiệu năng nhưng thường không nghiêm trọng về tính đúng đắn như **false 304**.

## 3. ETag mạnh và ETag yếu

HTTP định nghĩa hai loại entity tag.

| Loại | Cú pháp | Ý nghĩa khái quát |
| --- | --- | --- |
| **Strong ETag** | `"rev-42"` | Validator cho biểu diễn **đủ mạnh về sự tương đương byte của representation data** |
| **Weak ETag** | `W/"rev-42"` | Biểu diễn được coi là tương đương về mặt ngữ nghĩa theo chính sách của server, nhưng không cam kết byte-for-byte |
| **Không có ETag** | Không gửi header | Client không thể dùng entity tag do response này cấp để revalidate |

Ví dụ:

```http
ETag: "product-v3-vi-r42"
ETag: W/"product-v3-vi-r42"
```

`W/` **phải đứng ngoài dấu nháy kép**. Header `ETag: "W/rev42"` không phải weak ETag; nó chỉ là một strong tag chứa ký tự `W/` bên trong chuỗi.

### Strong không đơn giản là “có revision DB”

Một revision nguồn chỉ làm strong validator nếu **mọi thay đổi ảnh hưởng bytes của biểu diễn được phát ra** đều làm validator đổi theo. Những yếu tố cần xét:

- DTO/schema version và projection.
- Locale/dịch nội dung.
- Formatting thời gian/tiền tệ.
- Chính sách ẩn field theo quyền.
- Media type/representation.
- Content-Encoding như gzip so với identity.
- Các dữ liệu dẫn xuất không nằm trong row revision gốc.

Nếu cùng `product.revision=42` nhưng hai lần JSON serialization cho bytes khác nhau, việc dùng cùng một **strong ETag** có thể sai. Có thể chọn **hash của serialized representation thực tế** hoặc version bao phủ đầy đủ representation variant.

### Khi nào weak phù hợp?

Weak validator hữu ích khi các thay đổi byte không quan trọng với **ngữ nghĩa biểu diễn**, ví dụ khác biệt formatting không ảnh hưởng nội dung đang cung cấp. Nhưng không được đánh đồng weak ETag với một lời hứa **luôn mới**, và không dùng weak validator để thay thế điều kiện ghi cần **strong comparison**.

## 4. `If-None-Match` dùng phép so sánh nào?

Với phương thức **`GET` và `HEAD`**, server dùng **weak comparison** khi đánh giá `If-None-Match`. Nghĩa là hai ETag có cùng opaque tag có thể được coi là khớp kể cả khi một bên có `W/`.

Minh họa:

| ETag hiện hành | Header client | Khớp với `If-None-Match` trong GET? |
| --- | --- | --- |
| `"r42"` | `"r42"` | Có |
| `"r42"` | `W/"r42"` | Có |
| `W/"r42"` | `"r42"` | Có |
| `W/"r42"` | `W/"r42"` | Có |
| `"r43"` | `"r42"` | Không |

**Weak comparison không có nghĩa server được trả `304` tùy ý cho bản đã đổi.** Nó chỉ quy định cách so **hai validator đã được sinh đúng**.

### Danh sách nhiều ETag

Client có thể gửi:

```http
If-None-Match: "r40", W/"r41", "r42"
```

Server kiểm tra liệu **một trong các tag được gửi** khớp với entity tag hiện hành theo phép so sánh thích hợp. Không được xử lý header như một string đơn nhất rồi so ký tự 1:1 với `ETag` đang gửi.

**Không tự parse bằng `split(",")` và `replace("\"", "")`** trong ứng dụng production. Ngữ pháp HTTP entity-tag và header list có những quy tắc riêng; ưu tiên HTTP framework/API parser đã hỗ trợ đúng.

## 5. `If-None-Match: *` là một trường hợp riêng

Ngoài danh sách tag, request có thể gửi:

```http
If-None-Match: *
```

Dấu `*` có nghĩa khác: điều kiện là **không tồn tại một biểu diễn hiện hành của tài nguyên đích** theo ngữ nghĩa HTTP.

- Với `GET` hoặc `HEAD`, nếu có biểu diễn hiện hành và các điều kiện khác phù hợp, điều kiện `If-None-Match: *` **không thỏa**, và kết quả conditional có thể là `304 Not Modified` thay vì gửi biểu diễn.
- Nếu không có biểu diễn hiện hành, điều kiện không cản trở xử lý request theo logic thông thường; endpoint vẫn có thể trả `404`.
- Với **phương thức không phải GET/HEAD**, điều kiện thất bại có thể dẫn tới `412 Precondition Failed`, không phải `304`.

Ví dụ tạo mới nếu chưa tồn tại:

```http
PUT /api/products/p-42 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"name":"Balo"}
```

Nếu tài nguyên đã tồn tại, server có thể từ chối bằng `412`. Đây là **precondition cho thao tác ghi**, không phải chiến lược cache GET.

**Không dùng Redis cache miss để kết luận có thể CREATE.** Khi ghi, sự tồn tại phải được kiểm tra bằng cơ chế nguyên tử tại nguồn có thẩm quyền, tránh hai writer cùng thấy cache miss rồi đều tạo dữ liệu.

## 6. `If-None-Match` khác `If-Match` ở mục đích

Tên hai header rất giống nhau nhưng thường giải bài toán khác:

| Header | Thường dùng khi | So sánh entity tag | Nếu không thỏa |
| --- | --- | --- | --- |
| `If-None-Match` | GET/HEAD tái xác thực, hoặc create-if-absent | **Weak comparison** | GET/HEAD thường `304`; phương thức khác thường `412` |
| `If-Match` | PUT/PATCH/DELETE tránh ghi đè bản đã thay đổi | **Strong comparison** | Thường `412 Precondition Failed` |
| `If-Modified-Since` | GET/HEAD revalidation theo mốc sửa đổi | So thời gian theo HTTP date | Có thể `304` |
| `If-Unmodified-Since` | Ràng buộc ghi theo thời gian | So thời gian | Có thể `412` |

Ví dụ optimistic update:

```http
PUT /api/products/p-42 HTTP/1.1
If-Match: "product-v3-vi-r42"
Content-Type: application/json

{"name":"Balo mới"}
```

Nếu phiên bản tương ứng không còn là bản hiện hành, server thường trả `412`. **Việc đánh giá precondition phải gắn với thao tác ghi có thẩm quyền**; một `GET` ETag rồi `UPDATE` SQL không có CAS/transaction vẫn có race.

### Không dùng weak ETag cho `If-Match`

`If-Match` dùng **strong comparison**. Một weak validator `W/"r42"` không thỏa strong comparison với `"r42"`. Khi cần concurrency control, nên cấp strong ETag phản ánh nguồn/biểu diễn hoặc dùng revision token phù hợp, rồi kiểm tại DB transaction.

Trong bài này, trọng tâm là **`If-None-Match` cho HTTP cache**, còn `If-Match` được nhắc để tránh nhầm mục đích.

## 7. Luồng conditional GET và những mã trạng thái

```mermaid
flowchart TD
    A[Client gửi GET /products/p-42] --> B[Xác thực và kiểm tra quyền]
    B -->|Không hợp lệ| ERR[401/403 hoặc policy response]
    B -->|Hợp lệ| C[Chọn representation: tenant, media type, language]
    C --> D{Tài nguyên tồn tại?}
    D -->|Không| NF[404 theo hợp đồng API]
    D -->|Có| E[Tính hoặc lấy current ETag đúng representation]
    E --> F{If-None-Match có mặt?}
    F -->|Không| FULL[200 + body + ETag]
    F -->|Có| G{Có tag khớp?}
    G -->|Có| NOTMOD[304 + metadata, không body]
    G -->|Không| FULL
```

Đây là luồng điển hình đơn giản cho GET. Trong HTTP thật, còn có phương thức, trạng thái response nếu không có điều kiện, các precondition khác và quy tắc ưu tiên. Điều quan trọng là **không trả `304` cho yêu cầu không được phép truy cập** và **không lấy một Redis `MISS` làm bằng chứng tài nguyên không tồn tại**.

### Các kết quả phải phân biệt

| Trạng thái | Ý nghĩa | Client nên làm gì? |
| --- | --- | --- |
| `200 OK` + body + ETag | Gửi biểu diễn hiện hành | Cập nhật body và validator đã lưu |
| `304 Not Modified` | Biểu diễn client có vẫn thích hợp | Dùng lại body đã lưu, cập nhật metadata |
| `404 Not Found` | Tài nguyên không có/không được tiết lộ theo policy | Xử lý thiếu tài nguyên; không tự hiểu là cache miss |
| `401/403` | Authentication/authorization không đạt | Không dùng body của user khác để che lỗi |
| `412 Precondition Failed` | Precondition của request không thỏa | Xử lý theo method/contract, nhất là thao tác ghi |
| `5xx` / timeout | Server/nguồn lỗi | Không biến thành `304` hoặc `404` giả |

Một browser có thể hiển thị nội dung cũ sau một `304` vì browser **tự ghép từ cache**, nhưng **response mạng 304 không mang JSON body**. Với một client tự viết, phải giữ body trước đó để tái sử dụng.

## 8. `304 Not Modified` thực sự trả những gì?

Một `304` là response **không có message body**. Nó không phải:

- `200` với body rỗng.
- `204 No Content`.
- “Không có sản phẩm”.
- “Redis trả null”.
- Lỗi của backend.
- Bằng chứng server không truy cập database.

Ví dụ:

```http
HTTP/1.1 304 Not Modified
Date: Sat, 05 Dec 2026 03:01:00 GMT
ETag: "product-v3-vi-r42"
Cache-Control: private, max-age=30
Vary: Accept-Language

```

Theo semantics HTTP, origin cần gửi các header thích hợp của biểu diễn hiện hành trong `304`, bao gồm những field như `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location` và `Vary` **khi chúng thuộc các header mà server sẽ gửi trong response 200 tương ứng theo quy tắc protocol**.

Không gửi một JSON status `{"notModified":true}` cùng 304 rồi mong client đọc body. Nếu muốn trả một cấu trúc JSON riêng, đó là **hợp đồng API khác** và không nên giả danh HTTP 304.

### Sau 304, cache xử lý thế nào?

Một HTTP cache chuẩn có thể cập nhật metadata của response đã lưu bằng các header phù hợp từ 304, rồi dùng **body cũ** để đáp ứng request hiện hành hoặc request tiếp theo theo quy tắc cache. Không phải mọi browser/library đều phơi bày raw 304 lên tầng application; công cụ network/proxy có thể quan sát 304 trong khi API client nhìn thấy một response đã được cache tổng hợp.

**Một proxy/CDN có thể tự revalidate với origin rồi trả 200 cho người dùng cuối từ bản đã lưu.** Do đó, đo cả hành vi tại origin và từng lớp cache.

## 9. Freshness và revalidation: TTL không phải ETag

HTTP caching có hai câu hỏi:

1. **Freshness:** response đã lưu có còn được phép sử dụng mà không hỏi lại origin hay không?
2. **Revalidation:** nếu cần hỏi lại, origin có đồng ý rằng biểu diễn đã lưu vẫn còn phù hợp không?

`Cache-Control` điều khiển nhiều khía cạnh freshness; `ETag` cung cấp validator để thực hiện revalidation.

```mermaid
flowchart TD
    A[Cache có bản response đã lưu] --> B{Còn fresh theo HTTP policy?}
    B -->|Có, không có yêu cầu bắt buộc revalidate| C[Trả cached body, thường không gọi origin]
    B -->|Stale hoặc bắt buộc revalidate| D[GET + If-None-Match nếu có ETag]
    D --> E{Origin response}
    E -->|304| F[Cập nhật metadata; dùng cached body]
    E -->|200| G[Thay body, ETag và metadata]
    E -->|Error| H[Xử lý fallback/stale chỉ khi được phép]
```

### Bảng các directive thường gặp

| Directive | Hiệu quả khái quát |
| --- | --- |
| `max-age=60` | Định nghĩa freshness lifetime 60 giây theo quy tắc HTTP age |
| `no-cache` | Có thể lưu, nhưng phải **xác thực lại** trước khi tái sử dụng |
| `no-store` | Không được lưu response theo chính sách HTTP cache |
| `must-revalidate` | Khi stale, không được dùng lại nếu chưa revalidate thành công theo quy tắc liên quan |
| `private` | Dành cho cache riêng tư; shared cache không được lưu response theo chỉ thị này |
| `public` | Cho phép shared cache lưu khi các điều kiện protocol khác được đáp ứng |
| `stale-while-revalidate=N` | Cho phép phục vụ stale trong cửa sổ N trong những điều kiện được chỉ định, đồng thời revalidate |
| `stale-if-error=N` | Có thể cho phép phục vụ stale trong giới hạn N khi xảy ra lỗi phù hợp |

**`no-cache` không có nghĩa `no-store`.** Đây là một trong những nhầm lẫn phổ biến nhất. `no-cache` vẫn có thể đi cùng ETag và tận dụng 304; `no-store` hướng tới không lưu response để tái sử dụng.

### `max-age=0` không phải ETag

`max-age=0` khiến response trở nên stale gần như ngay, thường kéo theo revalidation nếu cache muốn dùng nó trở lại. Nhưng nó **không tự tạo validator**; nếu không có ETag/Last-Modified hữu ích, lần sau có thể phải tải lại toàn body.

### `must-revalidate` không có nghĩa “mọi lần GET đều gọi origin”

Khi response vẫn fresh, cache có thể tiếp tục dùng nó nếu không có điều kiện khác. `must-revalidate` chủ yếu ràng buộc việc **tái sử dụng response đã stale**, không bắt mọi GET fresh đi qua origin.

## 10. Ví dụ thời gian: TTL 30 giây với ETag

Giả sử response được lưu lúc T=0:

```text
T=0    GET -> 200, ETag "r42", max-age=30, lưu body
T=10   GET -> cache còn fresh -> trả body cũ (không cần origin)
T=29   GET -> cache còn fresh -> trả body cũ
T=35   GET -> stale -> If-None-Match: "r42"
T=35   Origin thấy vẫn r42 -> 304, cache cập nhật metadata
T=40   GET -> có thể dùng lại body từ cache
T=70   GET -> revalidate; origin giờ r43 -> 200 + body mới + ETag "r43"
```

Các mốc là **đơn giản hóa** (HTTP age tính từ Date/Age, transport và thời điểm response, không luôn trùng đồng hồ T tuyệt đối). Ý tưởng là:

- **Không phải request nào cũng gửi `If-None-Match`.**
- Cache dùng freshness policy để quyết định có cần gửi conditional request.
- Sau 304, metadata có thể được cập nhật theo quy tắc.
- Nếu biểu diễn đã đổi, 200 tải body mới.

### Nếu dữ liệu đổi ở T=5 thì sao?

Với `max-age=30`, một cache có bản cũ vẫn fresh có thể phục vụ đến gần T=30 mà không hỏi origin, tùy request directives và chính sách. ETag **không làm browser tự biết DB vừa commit ở T=5**.

Do đó, yêu cầu **độ mới tối đa** phải được thiết kế bằng freshness lifetime, invalidation/revalidation triggers, event propagation hoặc bypass khi cần. Một ETag hoàn hảo cũng không thể cải thiện freshness nếu cache **không bao giờ liên hệ origin** trong cửa sổ được cho phép.

## 11. `If-None-Match` và `If-Modified-Since` cùng xuất hiện

HTTP có hai loại validator phổ biến:

- **ETag**: token cho biểu diễn.
- **Last-Modified**: thời điểm sửa đổi biểu diễn, thường độ phân giải theo giây.

Một request có thể gửi cả hai:

```http
GET /api/products/p-42 HTTP/1.1
If-None-Match: "product-v3-vi-r42"
If-Modified-Since: Sat, 05 Dec 2026 03:00:00 GMT
```

Khi `If-None-Match` có mặt, recipient phải ưu tiên điều kiện entity tag và **bỏ qua `If-Modified-Since` khi đánh giá precondition theo quy tắc HTTP**. Không nên tự viết logic `if (etagMatch || lastModifiedNotLater) return 304`; nếu ETag khác nhưng timestamp cùng giây, cách làm đó có thể trả **304 sai**.

### Ưu/nhược điểm của Last-Modified

```http
Last-Modified: Sat, 05 Dec 2026 03:00:00 GMT
```

Ưu điểm: đơn giản, tương thích rộng. Hạn chế:

- Có thể không phân biệt hai cập nhật trong cùng một giây.
- Dễ sai khi hệ thống có đồng hồ lệch hoặc timestamp không biểu diễn đúng read model.
- Có thể không phản ánh locale/projection/serialization change.
- Một tài nguyên được tổng hợp từ nhiều bảng có thể không có một `updated_at` đủ chính xác.

ETag thường cho phép validator chi tiết hơn, nhưng chỉ nếu **cách sinh tag thực sự bao phủ thay đổi của biểu diễn**.

## 12. Một ETag phải ứng với đúng representation variant

Một URL có thể có nhiều biểu diễn:

```text
GET /products/p-42, Accept-Language: vi
GET /products/p-42, Accept-Language: en
GET /products/p-42, Accept-Encoding: gzip
GET /products/p-42, Accept-Encoding: identity
GET /products/p-42, Accept: application/json
GET /products/p-42, Accept: application/problem+json
```

Không được gán cùng strong ETag một cách tùy tiện nếu bytes của representation data khác nhau.

### Locale và `Vary`

```http
HTTP/1.1 200 OK
Content-Language: vi
ETag: "p42-v3-vi-r42"
Vary: Accept-Language
```

```http
HTTP/1.1 200 OK
Content-Language: en
ETag: "p42-v3-en-r42"
Vary: Accept-Language
```

`Vary` hướng dẫn cache chọn **stored response phù hợp với request headers**, tránh dùng nhầm biến thể. ETag giúp revalidate **biểu diễn đã chọn**. Cả hai cần đúng; `Vary` không thay ETag, và ETag không thay `Vary`.

### Compression và strong ETag

`gzip` và `identity` là các content-coded representation có bytes khác nhau. Nếu dùng **strong ETag**, cần bảo đảm tag phù hợp với representation data thực tế của từng content-encoding. Có thể dùng tag khác nhau cho gzip/identity hoặc chọn một chính sách weak validator đúng semantics. CDN/reverse proxy tự nén body cần được kiểm tra để **không làm strong validator sai nghĩa**.

Không nhất thiết đưa toàn bộ `Accept-Encoding` header thô vào ETag; điều cần là **biểu diễn đã chọn** và consistency của nó.

## 13. Thiết kế ETag từ content hash hoặc version

Hai chiến lược chính:

### Cách A — Hash của representation đã sinh

```text
DTO + negotiated locale/media type
  -> serialization ổn định thành bytes
  -> hash
  -> ETag phù hợp content coding
```

Ưu điểm: nếu hash được tính từ representation bytes và không có collision thực tế theo thiết kế, strong validator sát nội dung. Nhược điểm:

- Muốn biết ETag có thể phải **serialize toàn bộ body**.
- Nếu nguồn DB phải được nạp để tạo body, 304 **không tiết kiệm công việc tạo biểu diễn** ở origin.
- Dạng JSON có thứ tự field/format không ổn định có thể tạo ETag khác dù logic dữ liệu tương đương.
- Phải xét Content-Encoding và mọi byte/variant phù hợp.

### Cách B — Version/revision của read model

```text
tenant + productId + schemaVersion + locale
  + publishedRevision
    -> ETag "p3-vi-r42"
```

Ưu điểm: kiểm tra nhanh nếu revision có sẵn trong cache metadata/index. Nhược điểm: phải chứng minh **mọi thay đổi có thể làm representation khác** sẽ khiến validator thay đổi.

Nếu product name thay đổi nhưng revision không tăng; hoặc view v3 bổ sung field mới nhưng dùng lại ETag v2, server có thể trả 304 sai. Vì vậy:

- Đưa **representation/schema version** vào validator hoặc namespace.
- Bao phủ thay đổi từ join/derived data.
- Tránh dùng `updatedAt` không đầy đủ cho bản tổng hợp.
- Có policy khi source record bị delete/recreate.
- Dùng bản metadata **cùng snapshot** với body được trả nếu có race.

### Một nguyên tắc thiết kế

\[
\text{Biểu diễn đã đổi theo nghĩa validator}
\Rightarrow \text{ETag phải đổi}
\]

Điều ngược lại không bắt buộc: ETag đổi có thể khiến tải body không cần thiết nhưng thường an toàn về correctness hơn.

## 14. False 304: lỗi nghiêm trọng hơn false 200

**False 304:** server trả “không thay đổi” dù biểu diễn mới thực sự khác bản client giữ.

```text
T0 Client lưu {"priceMinor":250000} với ETag "r42"
T1 DB cập nhật giá thành 270000
T2 ETag generator vẫn trả "r42" vì chỉ nhìn product.nameRevision
T3 Client gửi If-None-Match: "r42"
T4 Server trả 304
T5 Client tiếp tục hiển thị 250000 dù nguồn đã 270000
```

Một sai sót ở validator **che giấu cập nhật**. Trong khi đó, false 200 chỉ tải lại body dù không cần, chủ yếu lãng phí tài nguyên.

### Những nguyên nhân false 304

- Tag dựa trên một bảng trong khi representation join nhiều bảng.
- Không tăng revision khi background enrichment hoặc localization thay đổi.
- Không version schema/serializer.
- Dùng strong ETag cũ sau khi proxy nén/biến đổi nội dung.
- Trả ETag tính từ cache metadata stale thay vì source view hiện hành.
- Nếu object ID được tái sử dụng, revision reset về giá trị cũ mà không có generation.
- Bỏ qua tenant/role/locale khi chọn representation.
- Dùng timestamp với độ phân giải quá thô.

**ETag là một phần của hợp đồng tính đúng đắn, không phải chỉ một tối ưu networking.**

## 15. Tách “ETag khớp” khỏi “dữ liệu nguồn hiện hành”

Một vấn đề tinh vi:

```text
Redis giữ ProductCard rev17 + ETag "r17"
PostgreSQL đã COMMIT rev18
Redis chưa nhận invalidation

GET If-None-Match: "r17"
Server chỉ đọc Redis rev17
-> trả 304 "r17"
```

Về mặt **cache entry đang có**, tag khớp. Nhưng nếu hợp đồng yêu cầu phản ánh DB commit rev18 nhanh hơn, origin vừa xác thực lại dựa trên **một tầng dữ liệu stale**. HTTP protocol tự nó không phát hiện vấn đề consistency nguồn.

### Xác thực đúng cần “current representation” theo contract

Một origin chỉ được quyết định `304` dựa trên **biểu diễn mà nó có quyền coi là hiện hành** theo freshness/consistency policy.

Có thể chọn:

1. Đọc metadata/version từ nguồn có thẩm quyền.
2. Dùng Redis version metadata được cập nhật đáng tin qua event/CDC, với giới hạn stale rõ.
3. Dùng cached snapshot khi nghiệp vụ **cho phép stale** tới hard deadline.
4. Bypass cache ứng dụng cho endpoint quyết định giao dịch cần strong consistency.

Không có đáp án chung. Điều quan trọng là **không nâng lời hứa “Redis còn key” thành “DB chắc chắn chưa đổi”**.

## 16. Spring MVC: ví dụ conditional GET chuẩn đường HTTP

Một controller có thể dùng `WebRequest.checkNotModified(etag)` để Spring kiểm tra precondition HTTP thay vì tự parse `If-None-Match`.

Ví dụ:

```java
import java.time.Duration;
import java.util.Locale;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
class ProductHttpController {
    private final ProductQueryFacade facade;

    ProductHttpController(ProductQueryFacade facade) {
        this.facade = facade;
    }

    @GetMapping("/api/products/{id}")
    public ResponseEntity<ProductDto> get(
        @PathVariable UUID id,
        Locale locale,
        WebRequest request) {

        // Đường facade đã xác thực/kiểm tra quyền và chọn snapshot
        // có version phù hợp; ví dụ này chưa tối ưu DB I/O.
        ProductSnapshot snapshot = facade.readAuthorizedSnapshot(id, locale);

        String etag = "\"product-v3-"
            + locale.toLanguageTag()
            + "-r" + snapshot.revision() + "\"";

        CacheControl policy = CacheControl.maxAge(
            Duration.ofSeconds(30)).cachePrivate();

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .eTag(etag)
                .cacheControl(policy)
                .varyBy("Accept-Language")
                .build();
        }

        ProductDto dto = mapToDto(snapshot, locale);

        return ResponseEntity.ok()
            .eTag(etag)
            .cacheControl(policy)
            .varyBy("Accept-Language")
            .body(dto);
    }
}
```

Đây là **ví dụ minh họa**: `ProductQueryFacade`, `ProductSnapshot`, `ProductDto`, `mapToDto`, lookup 404 và authorization là các thành phần cần được dự án triển khai. Không sao chép nguyên snippet và bỏ qua trường hợp resource missing hoặc lỗi nguồn.

### Cần hiểu đúng code mẫu

- `WebRequest.checkNotModified(etag)` thực hiện kiểm tra precondition theo Spring/WebRequest, tránh tự so raw header.
- Ví dụ **đọc snapshot trước khi kiểm tra ETag**. Nó có thể giảm **body serialization và băng thông**, nhưng chưa chắc giảm DB query.
- `facade.readAuthorizedSnapshot` phải đánh giá quyền **trước khi quyết định 304**.
- Cần bảo đảm `snapshot.revision()` bao phủ các field mà `mapToDto` phát ra cho locale này.
- Nếu response thay đổi theo quyền/feature flag, key/validator và cache policy cần phản ánh điều đó.
- Spring/proxy/filter có thể tự xử lý conditional response ở một số cấu hình; kiểm thử raw HTTP để tránh header/status bị đặt hai lần.

**Không coi việc controller chạy thành công là bằng chứng browser/edge cache đang dùng ETag.** Phải quan sát request `If-None-Match` thật và response `304` thật.

## 17. Lỗi phổ biến: tự so nguyên chuỗi `If-None-Match`

Một đoạn code không đầy đủ:

```java
String incoming = request.getHeader("If-None-Match");
if (etag.equals(incoming)) {
    return ResponseEntity.status(304).build();
}
```

Nó sai hoặc thiếu vì:

- Header có thể chứa **danh sách nhiều tag**.
- Weak vs strong comparison phải đúng theo method.
- Có trường hợp `*`.
- Có thể có precondition khác có thứ tự ưu tiên.
- Có thể resource không tồn tại hoặc authorization không đạt.
- 304 cần metadata hợp lệ, không chỉ status.
- Client có thể gửi validator được quote/escape theo cú pháp chuẩn.

**Nên dùng API kiểm tra điều kiện của Spring hoặc thư viện HTTP đã hỗ trợ protocol**, thay vì viết một parser vài dòng dựa trên string equality. Nếu yêu cầu framework không có sẵn, cần test một bộ case HTTP precondition đầy đủ theo tiêu chuẩn.

## 18. Spring `ShallowEtagHeaderFilter`: dễ bật nhưng không xóa mọi chi phí

Trong Spring MVC có cơ chế như **`ShallowEtagHeaderFilter`** có thể tạo ETag từ response content mà ứng dụng sinh ra. Nó hữu ích khi muốn bổ sung conditional caching mà không tự triển khai logic cho từng controller.

Nhưng điểm rất quan trọng: **shallow ETag được tính sau khi response body đã được render/buffer theo cơ chế filter**. Do đó, dù client nhận 304 thay vì body, origin vẫn có thể đã:

- Chạy controller/service.
- Truy vấn PostgreSQL.
- Serialize JSON.
- Giữ/buffer response body để tính validator.
- Tiêu thụ CPU/RAM tương ứng.

Vì vậy:

| Mục tiêu | Shallow ETag có thể giúp? |
| --- | --- |
| Giảm bytes truyền tới client khi representation không đổi | Có thể |
| Giảm mọi DB query ở origin | **Không mặc định** |
| Bỏ qua việc render JSON của controller | **Không mặc định** |
| Kiểm soát TTL | Cần Cache-Control riêng |
| Kiểm soát tenant/authorization | Vẫn là trách nhiệm ứng dụng |
| Bảo đảm version đúng sau DB commit | Cần thiết kế nguồn/invalidation riêng |

Nếu nguồn đắt, cách hiệu quả hơn có thể là **metadata/version-first** để trả 304 trước khi nạp body lớn, nhưng chỉ khi metadata đủ tin cậy và consistency được giữ.

### Có nên dùng filter cho mọi response?

Không. Cân nhắc kích thước body, streaming, compression, authorization và yêu cầu bộ nhớ. Một response streaming lớn không nên được buffer vô tội vạ chỉ để hash ETag. Nếu đã có ETag mạnh do ứng dụng tạo, kiểm tra cấu hình để tránh filter thay thế/chồng lấn validator.

## 19. Tối ưu metadata-first: tiết kiệm cả body generation

Đường cơ bản:

```text
GET -> DB lấy ProductSnapshot đầy đủ
    -> tính ETag từ snapshot
    -> nếu match, trả 304
```

Giúp giảm network nhưng vẫn đọc DB snapshot.

Đường tối ưu:

```text
GET + If-None-Match
    -> authorization
    -> đọc published metadata/version ít tốn chi phí
    -> so validator
    -> nếu match, trả 304 mà không nạp body
    -> nếu không match, lấy snapshot đúng version
    -> trả 200
```

### Điều kiện để metadata-first an toàn

**Một vấn đề race:**

```text
T0 Đọc metadata: rev42
T1 DB writer COMMIT rev43
T2 Đọc body: rev43
T3 Response 200 body rev43 nhưng ETag "rev42"
```

Lần sau client gửi `If-None-Match: "rev42"`, nếu server lại tính metadata rev42 từ cache stale thì có thể đưa ra một quyết định sai. Để tránh, có thể:

- Đọc metadata và body trong **cùng snapshot transaction** khi cần.
- Dùng **version-addressed immutable body**, ví dụ `loadAtRevision(key, 42)`.
- Nếu body revision khác metadata, **tính lại ETag theo body thật** hoặc retry có giới hạn.
- Dùng generation/source revision phù hợp với mọi derived representation.
- Tách lỗi metadata unavailable khỏi kết luận “không có thay đổi”.

**Không nhất thiết phải đọc body để xác thực nếu revision đáng tin**, nhưng phải chứng minh revision có nghĩa **đúng với body mà endpoint đang cấp**.

## 20. HTTP cache kết hợp Caffeine/Redis: ba lớp có mục tiêu khác

Một kiến trúc phổ biến:

```mermaid
flowchart LR
    B[Browser HTTP cache] --> CDN[CDN / reverse proxy]
    CDN --> API[Spring API]
    API --> L1[Caffeine L1]
    L1 --> L2[Redis L2]
    L2 --> DB[(PostgreSQL)]
```

Mỗi tầng có **một loại hit khác nhau**:

| Tầng | Hit nghĩa là gì? | Có thể tránh gì? |
| --- | --- | --- |
| Browser | Dùng response HTTP đã lưu, còn fresh | Tránh request mạng tới origin/edge |
| CDN/reverse proxy | Dùng representation phù hợp cho client | Tránh request tới Spring origin |
| HTTP 304 | Xác nhận lại bản đã lưu còn hợp lệ | Tránh gửi **body mới**, không nhất thiết tránh origin lookup |
| Caffeine L1 | Value có trong cache của JVM | Tránh Redis/DB lookup tùy thiết kế |
| Redis L2 | Value có trong remote shared cache | Tránh DB lookup khi value đủ mới |
| PostgreSQL | Nguồn có thẩm quyền | Định nghĩa dữ liệu thực hiện hành |

**`ETag` không tự sinh một entry trong Redis**, và `@Cacheable` không tự làm browser dùng ETag. Đây là **hai cache protocol khác nhau**:

- Browser/CDN theo **HTTP headers**.
- Ứng dụng theo **Caffeine/Redis API và key/value/TTL**.

### Một đường tối ưu

```text
Request tới Spring cùng If-None-Match
  -> authorize + chọn representation
  -> đọc metadata/revision từ Caffeine hoặc Redis hợp lệ
  -> nếu validator khớp: 304
  -> nếu không: đọc cached body hoặc DB, trả 200
```

Chỉ dùng metadata cache để quyết định 304 nếu **độ mới của metadata** đáp ứng hợp đồng. Một version cache không được invalidate đúng có thể khiến ETag che mất thay đổi từ DB.

## 21. Đừng reset tuổi nguồn khi copy giữa các tầng

Giả sử:

```text
T=0   DB xác nhận product rev42; Redis L2 lưu
      validatedAt=T0, hardExpiresAt=T60

T=55  Spring API đọc L2, promote vào Caffeine L1
      expireAfterWrite=30s

T=60  Dữ liệu không còn đạt hard freshness từ nguồn
T=70  L1 vẫn còn entry vật lý
```

Nếu controller tính ETag `"rev42"` từ L1 mà không xét `hardExpiresAt`, nó có thể trả 304 cho client đến T=85 dù policy nguồn chỉ cho phép đến T=60.

Một envelope hỗ trợ nhiều tầng:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "variant": {
    "locale": "vi",
    "view": "productCard-v3"
  },
  "payload": {
    "id": "p-42",
    "name": "Balo"
  }
}
```

Khi copy L2→L1, **không thay `validatedAt` thành thời điểm copy**. Với hard deadline, kiểm tra mốc logic khi phục vụ hoặc giới hạn L1 physical TTL theo phần còn lại (xét clock skew khi nhiều JVM).

**Được trả 304 không có nghĩa được gia hạn hạn dữ liệu nguồn thêm vô hạn.** HTTP `max-age` có thể được làm mới khi revalidation thành công, nhưng revalidation phải dựa trên một **current representation đáng tin theo policy**.

## 22. Invalidation sau commit và ETag của dữ liệu cập nhật

Một writer cập nhật product:

```mermaid
sequenceDiagram
    participant C as Client giữ ETag rev42
    participant API as Spring API
    participant DB as PostgreSQL
    participant W as Writer
    participant R as Redis/Caffeine
    W->>DB: UPDATE product rev43; COMMIT
    W->>R: Event invalidation hoặc nâng version floor
    C->>API: GET If-None-Match "rev42"
    API->>R: Đọc phiên bản đã biết
    R-->>API: rev43
    API->>DB: Lấy body rev43 nếu cần
    DB-->>API: Product rev43
    API-->>C: 200 + body + ETag "rev43"
```

Đây là **luồng lý tưởng**. Trong thực tế còn có:

- Redis invalidation đến chậm hoặc bị bỏ lỡ.
- Caffeine L1 ở JVM khác còn rev42.
- Reader cũ đã đọc rev42 trước commit nhưng cache put sau event.
- DB read replica còn rev42 dù primary đã rev43.
- Product list/search page phụ thuộc nhiều row và có version riêng.
- CDN có response vẫn fresh nên chưa gọi Spring.

### Ba lớp độ mới phải xét

1. **Nguồn/DB:** revision đã commit và cách đọc primary/replica.
2. **Ứng dụng Caffeine/Redis:** invalidation, version guard, hard deadline.
3. **HTTP browser/CDN:** `Cache-Control`, `Vary`, ETag/conditional revalidation.

Một lớp tươi mới không tự làm hai lớp còn lại tươi mới.

### Mục tiêu đo được

Định nghĩa:

\[
\text{commit-to-visible}
= t_{\text{client thấy representation mới}}
- t_{\text{DB commit}}
\]

Cần quy định cách đo request được gửi ở thời điểm nào, cache policy và đối tượng thử. Nếu freshness SLO là 10 giây nhưng browser `max-age=60` và không có cơ chế purge, ngay cả ETag mạnh nhất cũng không giải quyết được.

## 23. Stale fill: loader cũ làm ETag “hồi sinh”

Một race cache-aside:

```text
T0 Loader A đọc product rev42 từ DB
T1 Writer COMMIT rev43
T2 Consumer DEL Redis entry rev42
T3 Loader A hoàn tất và PUT rev42 vào Redis
T4 Client gửi If-None-Match "rev42"
T5 API đọc Redis rev42 và trả 304
```

Lỗi không nằm ở cú pháp ETag, mà ở việc **value rev42 được đưa lại vào tầng cache sau khi bản mới đã commit**.

### Bảo vệ phù hợp

- **Version-aware put**: chỉ ghi nếu candidate revision không thấp hơn mốc đã biết.
- **Version floor/generation** còn hiệu lực ngay cả khi value key bị DEL.
- **After-commit invalidation** có retry/durability phù hợp.
- **TTL/hard deadline** cho phép stale có giới hạn khi nghiệp vụ chịu được.
- **Read-your-writes token** nếu actor vừa ghi cần nhìn bản ít nhất rev43.
- **Bypass cache** khi quyết định transactional đòi nguồn có thẩm quyền.

Một so sánh `GET revision` rồi `SET payload` trong hai Redis command **không nguyên tử**. Có thể dùng Lua/CAS với cùng-slot keys trong Redis Cluster, nhưng đó vẫn không thay DB transaction và không tự bảo đảm state Redis bền vững qua mọi failover.

**ETag chỉ phản ánh phiên bản mà origin đã chọn**; đảm bảo origin chọn đúng phiên bản là trách nhiệm của kiến trúc dữ liệu.

## 24. Quyền truy cập: 304 cũng phải qua authorization

Một rủi ro nghiêm trọng:

```text
User A có quyền xem product:42 -> nhận ETag "r42"
User A bị thu hồi quyền
User A gửi GET If-None-Match "r42"
Server chỉ so ETag rồi trả 304 trước khi kiểm tra quyền
Client tiếp tục dùng body nhạy cảm đã cache
```

**Không được dùng ETag để bỏ qua kiểm tra quyền.** Cần đánh giá authentication/authorization tại ranh giới luôn chạy, **trước khi quyết định 304**.

### Cache shared hay private?

| Dữ liệu | Policy cần cân nhắc |
| --- | --- |
| Tài liệu công khai, không đổi theo user | Có thể `public` cùng TTL phù hợp |
| Product view chung nhưng chỉ dùng cho tenant A | `private` hoặc CDN cache partition/authorization design được kiểm chứng |
| Giỏ hàng, hồ sơ cá nhân | Thường `private` hoặc `no-store` theo yêu cầu bảo mật |
| Token, bí mật, response rất nhạy cảm | Thường `no-store`; ETag không thay bảo mật |
| Response có `Set-Cookie` hoặc auth scope | Không được tự động đánh dấu `public` nếu chưa phân tích shared-cache rules |

**`private` không xóa body đã lưu trong browser của một user ngay khi quyền bị thu hồi.** Nó ngăn shared cache lưu theo directive, nhưng vẫn cần freshness/revalidation và chính sách dữ liệu nhạy cảm phù hợp. Với dữ liệu không được lưu sau logout/thu hồi quyền, cân nhắc `no-store` và các biện pháp bảo mật ở client.

### Đa tenant và role

Một ETag như `"r42"` có thể trùng giữa nhiều tenant; trùng **chuỗi tag** tự nó không gây rò dữ liệu nếu representation selection, authorization và cache partition đều đúng. Tuy nhiên, **không được sử dụng tag của tenant A để xác nhận representation của tenant B**. Nếu dữ liệu phụ thuộc tenant/actor/role, validator và cache key/variant logic phải được scoped đúng.

Không nhét raw JWT, email, số điện thoại hoặc quyền bí mật vào ETag; header ETag có thể xuất hiện trong logs, browser storage và middleboxes.

## 25. ETag có thể trở thành tracking identifier

Một server có thể vô tình tạo một ETag rất bền và riêng biệt cho mỗi browser/user, rồi nhận lại qua `If-None-Match` trong các request sau. Điều này có thể tạo cơ chế **theo dõi người dùng** qua cache validator nếu bị lạm dụng.

Thiết kế bảo vệ:

- Không biến ETag thành mã định danh người dùng kéo dài vô hạn.
- Với nội dung personalized, phân tích `private`/`no-store` và retention.
- Không đưa secret hoặc PII vào token.
- Nếu cần validator riêng một representation, sinh từ **version/value scoped đúng**, không từ tracking ID.
- Đảm bảo logging hạn chế thu thập ETag cá nhân nếu không cần.
- Tuân thủ chính sách privacy/security của hệ thống.

ETag được dùng để **đánh giá sự tương đương của biểu diễn**, không phải để làm session token hay authentication identifier.

## 26. CDN/reverse proxy: nơi 304 có thể phát sinh

Một CDN có thể:

1. Nhận request từ browser.
2. Trả body ngay khi response tại edge còn fresh.
3. Khi stale, gửi `If-None-Match` từ edge đến origin.
4. Nhận `304` từ origin và tiếp tục dùng cached body ở edge.
5. Trả response tới browser, có thể dưới dạng `200` được xây lại từ body cache.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN Edge
    participant O as Spring Origin
    B->>E: GET /products/p-42
    E->>E: Stored response stale
    E->>O: GET If-None-Match "r42"
    O-->>E: 304 + cache headers
    E->>E: Refresh metadata, giữ stored body
    E-->>B: Response với body từ edge cache
```

Cần cấu hình đúng:

- `Cache-Control` policy cho shared cache.
- `Vary` cho language/encoding/representation.
- Authorization/cookie/tenant scope.
- Tách public và private data.
- Purge/invalidation khi freshness SLO cần nhanh hơn TTL.
- Kiểm tra edge có sửa `Content-Encoding`/ETag không đúng.
- Quan sát hit/miss/revalidation tại **edge và origin**.

**Một browser không thấy raw 304 không đồng nghĩa ETag không hoạt động**: revalidation có thể đã diễn ra giữa CDN và origin. Ngược lại, nhiều response 304 ở origin không chứng minh người dùng đã được giảm p99 nếu cache edge vẫn phải chờ origin thường xuyên.

## 27. Conditional HEAD: cùng validator, không có body

`HEAD` trả metadata tương ứng GET mà không gửi response body. Client/proxy có thể dùng nó để kiểm tra metadata/validator mà không tải representation.

```http
HEAD /api/products/p-42 HTTP/1.1
If-None-Match: "product-v3-vi-r42"
```

Nếu điều kiện khớp, server có thể trả `304` theo quy tắc cho GET/HEAD; nếu không khớp, response HEAD phù hợp vẫn **không có body**.

**Lưu ý triển khai Spring:** nếu chọn hỗ trợ HEAD tự động từ GET mapping hoặc viết handler riêng, cần test headers/status và tránh làm việc nặng không cần thiết. Không suy luận rằng HEAD luôn miễn phí: ứng dụng có thể vẫn đọc DB/render metadata. Kiểm tra response metadata không tương đương việc download body hoặc xác thực tính đúng đắn của nguồn.

## 28. Nếu client không có body mà chỉ có ETag?

Một tình huống:

```text
Client lưu ETag "r42"
Nhưng body cache bị xóa, mất hoặc không giải mã được
Client gửi If-None-Match: "r42"
Server trả 304
Client không có ProductCard để hiển thị
```

**Client phải có representation body phù hợp để tái sử dụng** khi dùng validator cho revalidation. Nếu body không còn:

- Gửi một GET **không kèm `If-None-Match`** để lấy biểu diễn mới.
- Hoặc dùng cơ chế HTTP cache của browser/framework để nó tự quản lý body+validator như một đơn vị.
- Không đưa 304 vào business logic rồi trả `null`/empty JSON như thể đó là product không tồn tại.

Đặc biệt với ứng dụng tự viết network cache, **đừng lưu ETag và body ở hai store không có cơ chế đồng bộ mà không có recovery path**.

### Request điều kiện có làm đổi trạng thái DB không?

GET/HEAD phải theo semantics an toàn của HTTP; một conditional request không nên được dùng để kích hoạt side effect nghiệp vụ bắt buộc (trừ các side effect quan sát như log/metrics được phép). Nếu một API GET còn thực hiện cập nhật tồn kho hoặc trừ quota nghiệp vụ, cache/revalidation có thể làm side effect bị bỏ qua hoặc gọi ở thời điểm khác. Sửa phương thức và hợp đồng API trước khi tối ưu ETag.

## 29. `304` và negative caching của `404`

ETag/304 thường được dùng để tái sử dụng một representation trước đó. Một **`404 Not Found`** có thể được cache trong những điều kiện HTTP nhất định, nhưng đó là một câu chuyện **negative caching** với freshness/invalidation riêng.

Không đồng nhất:

```text
Redis MISS -> không có entry cache
HTTP 304 -> client đã có representation phù hợp
HTTP 404 -> tài nguyên không tìm thấy/không được tiết lộ theo policy
HTTP 204 -> request thành công, không có response content
JSON []   -> truy vấn danh sách thành công nhưng rỗng
DB timeout -> nguồn không sẵn sàng
```

Nếu một tài nguyên trước đây không tồn tại được tạo mới, cached 404 có thể khiến client không thấy resource trong thời hạn freshness cho phép. Chọn negative TTL ngắn, và nếu cần cập nhật sớm hơn hãy dùng purge/invalidation phù hợp.

Một ETag của cached 404 response không chứng minh tài nguyên vẫn không tồn tại nếu origin không kiểm tra trạng thái hiện hành. Dù `If-None-Match` có mặt, phải xử lý đúng status precondition theo resource và response semantics, không tự trả 304 chỉ vì string giống nhau trong một negative-cache marker.

## 30. HTTP cache headers với tài nguyên thay đổi thường xuyên

Một chính sách cho API public:

```http
Cache-Control: public, max-age=20
ETag: "catalog-v3-r42"
Vary: Accept-Language, Accept-Encoding
```

Một chính sách cho response theo tài khoản:

```http
Cache-Control: private, no-cache
ETag: "account-view-v5-r42"
Vary: Accept-Language
```

Một chính sách cho response cực nhạy cảm:

```http
Cache-Control: no-store
```

Ví dụ chỉ có tính minh họa. Trong thực tế phải xem:

- Data classification và auth scope.
- Browser/shared cache thực sự lưu được response nào.
- Độ mới tối đa chấp nhận.
- Có cần purge CDN sau writer commit hay không.
- Origin có đủ khả năng phục vụ revalidation QPS không.
- Cách xử lý mất kết nối hoặc stale response.
- Có thể dùng `stale-while-revalidate` hay không theo nghiệp vụ.

**Đừng gắn `public, max-age=3600` lên response chứa thông tin cá nhân** chỉ để nâng CDN hit rate.

## 31. `304` giảm bandwidth nhưng không tự giảm database load

Giả sử body JSON của endpoint có kích thước trung bình **40 KiB**, còn response 304 gồm status/headers khoảng **0,5 KiB** theo giả định minh họa.

Với 1.000 lượt revalidation khớp ETag:

\[
B_{200}=1.000\times40=40.000\text{ KiB}
\]

\[
B_{304}\approx1.000\times0{,}5=500\text{ KiB}
\]

\[
\Delta B\approx39.500\text{ KiB}\approx38{,}57\text{ MiB}
\]

Đây là ước lượng **network payload + headers đơn giản hóa**, không tính TLS/TCP/HTTP2/3 framing, gzip, CDN hay cache headers thực tế. Trong một workload, body có thể nén mạnh và tiết kiệm thấp hơn dự đoán.

Nhưng giả sử mỗi lần revalidate vẫn gọi DB một query:

```text
1.000 conditional GET
1.000 responses 304
1.000 DB metadata queries
```

Bandwidth giảm đáng kể, **DB QPS chưa giảm**. Để giảm DB loads, có thể cần:

- Version metadata được cập nhật qua invalidation/CDC và cache đúng freshness.
- Caffeine/Redis giữ snapshot/revision để phục vụ conditional logic.
- Origin/edge response freshness tránh gửi request.
- Coalescing khi cùng key bị revalidate đồng thời.
- Precomputed/published read model.
- Query index phù hợp khi buộc kiểm version nguồn.

**Một dashboard có 304 rate cao không tự chứng minh cache đã giảm source load.**

## 32. Dùng ETag sao cho tiết kiệm CPU origin

Tối ưu hiệu năng có thể có ba mức:

| Mức | Cách làm | Lợi ích/giới hạn |
| --- | --- | --- |
| **A: hash sau render** | Tạo full body rồi hash, nếu khớp trả 304 | Giảm network, origin vẫn render |
| **B: snapshot metadata-first** | Đọc revision đủ tin cậy, khớp thì 304 trước render | Giảm serialization, có thể vẫn cần metadata query |
| **C: cached authoritative-enough version** | Đọc version từ Caffeine/Redis đã được duy trì đúng policy | Có thể giảm DB read, nhưng tăng yêu cầu invalidation/consistency |

Mức C không tự “tốt nhất”: nếu version cache stale, nó có thể tạo false 304. Chọn theo **freshness SLO**, không chỉ theo benchmark tốc độ.

### Một ETag có thể gây chi phí cao

Nếu để tính ETag phải hash một payload 15 MiB ở mỗi request (ngay cả khi trả 304), CPU/memory/GC có thể tăng. Có thể precompute validator khi materialize snapshot, lưu kèm body trong Redis, hoặc dựa trên revision của read model đã bảo đảm đúng.

**Đừng hash body hai lần** (một lần ở controller, một lần ở filter) khi không cần. Kiểm tra ETag có bị sinh lại bởi CDN/reverse proxy sau compression hay không.

## 33. Revalidation đồng thời và cache stampede

Một hot key có 5.000 request cùng stale tại thời điểm refresh:

```text
Client/CDN A -> If-None-Match "r42"
Client/CDN B -> If-None-Match "r42"
Client/CDN C -> If-None-Match "r42"
...
Origin phải kiểm tra current version
```

**304 không tự gộp hàng nghìn lượt kiểm tra version**. Nếu mỗi conditional GET chạy cùng một truy vấn DB, origin vẫn có stampede dù response body nhỏ.

Các biện pháp:

- **Caffeine `Cache.get(key, loader)`/LoadingCache** gộp lookup version trong một JVM.
- **Redis L2** chia sẻ version hoặc snapshot giữa nhiều JVM.
- **Distributed single-flight** khi source query đắt và nhiều JVM cùng miss.
- **Soft refresh / TTL jitter** để tránh mọi key stale đồng thời.
- **Origin request coalescing** ở CDN/proxy nếu platform hỗ trợ và contract phù hợp.
- **Bulkhead/rate limit** cho DB/metadata source.
- **Bounded retry** khi loader/Redis lỗi.

Nếu có 20 JVM, mỗi JVM gộp same-key hoàn chỉnh, một wave miss vẫn có thể tạo **khoảng 20 lượt load nguồn**, không nhất thiết 1. ETag và `If-None-Match` không tạo distributed lock.

### Không gia hạn stale vô hạn chỉ vì refresh thất bại

Nếu nghiệp vụ có hard freshness deadline, khi metadata source không thể kiểm chứng và deadline đã qua, **không được tự trả 304** chỉ vì cache local vẫn giữ ETag cũ. Dùng degraded/error hoặc stale policy đã công bố, có giới hạn thời gian rõ.

## 34. HTTP `Vary` và explosion số variant trong cache

Nếu response thay đổi theo ba chiều:

```text
Locale: 3 ngôn ngữ
Content-Encoding: 2 dạng
Product view: 4 cấp representation
```

Số biến thể lý thuyết cho một resource có thể tới:

\[
3\times2\times4=24
\]

Với 10.000 sản phẩm, có thể có **240.000 stored variants** nếu cache tất cả. Đây là **ước lượng tối đa theo tổ hợp**, không có nghĩa CDN luôn lưu đủ mọi biến thể.

### Tác động tới thiết kế key/ETag

- HTTP shared cache phân biệt variant theo `Vary` và các điều kiện khác.
- Caffeine/Redis key ứng dụng phải chứa **chiều ảnh hưởng payload**.
- ETag phải phù hợp với selected representation.
- Không thêm `Vary: User-Agent` tùy tiện nếu làm tăng cardinality khổng lồ.
- Tránh Vary theo cookie không chuẩn hóa khi có thể partition rõ response public/private.
- Chỉ cache biến thể thực sự được tái sử dụng (admission).
- Đo hit rate theo locale/variant, không chỉ trung bình.

**Nếu ETag đúng nhưng key Redis sai scope, origin vẫn có thể trả sai nội dung.** Nếu key đúng mà `Vary` thiếu, CDN/browser vẫn có thể trộn response giữa các request.

## 35. Spring WebFlux và phản ứng: kiểm tra trước khi trả 304

Trong WebFlux, phương thức có thể trả `Mono<ResponseEntity<ProductDto>>` hoặc reactive return type khác. Nguyên tắc HTTP giống MVC:

1. **Authorization**.
2. Chọn representation/variant.
3. Lấy metadata/revision hiện hành phù hợp.
4. Đánh giá `If-None-Match` bằng API HTTP framework phù hợp.
5. Khớp → `304` không body.
6. Không khớp → lấy/sinh body, trả `200`.

### Phác thảo reactive flow

```java
// Pseudocode thiết kế WebFlux, không phải controller hoàn chỉnh.
Mono<ResponseEntity<ProductDto>> read(
    UUID productId, Locale locale, ServerWebExchange exchange) {

    return authorization.assertCanRead(productId)
        .then(revisionService.current(productId, locale))
        .flatMap(rev -> {
            String tag = etagFor(rev, locale);

            // Dùng API conditional request chính thức của framework.
            if (exchange.checkNotModified(tag)) {
                return Mono.just(
                    ResponseEntity.status(304)
                        .eTag(tag)
                        .varyBy("Accept-Language")
                        .build());
            }

            return productService.readAtRevision(productId, rev)
                .map(body -> ResponseEntity.ok()
                    .eTag(etagFor(body.revision(), locale))
                    .varyBy("Accept-Language")
                    .body(toDto(body, locale)));
        });
}
```

Đây là **pseudocode định hướng**, không phải ví dụ compile-ready: phải khớp type `Mono<Void>` của authorization, `ServerWebExchange` version, `ProductDto`, handling 404, `Cache-Control` và định nghĩa snapshot revision thực. Việc gọi `exchange.checkNotModified(...)` cần được đặt **trước khi response đã committed**, theo contract framework.

### Cảnh báo với Reactor Context

Thông tin tenant/actor trong Reactor Context có thể chưa sẵn ở thời điểm Java method được gọi. Nếu `@Cacheable` dùng key chỉ là productId và authorization nằm bên trong Mono được trả, một cache hit có thể bỏ qua việc tạo publisher kiểm tra quyền. Tách façade authorization **thực thi trên mỗi subscription** khỏi cached reader và tạo key chứa scope đầy đủ.

**WebFlux không làm SQL blocking tự biến thành nonblocking.** Nếu cần kiểm tra revision qua JDBC, phải dùng executor phù hợp, timeout và bulkhead; không chặn event loop.

## 36. Kiểm thử thủ công bằng `curl`

Một kịch bản kiểm tra quan sát raw response:

### Bước 1 — GET không điều kiện

```bash
curl -i \
  -H 'Accept-Language: vi' \
  'https://api.example.test/api/products/p-42'
```

Xác nhận response có:

```http
HTTP/1.1 200 OK
ETag: "product-v3-vi-r42"
Cache-Control: private, max-age=30
Vary: Accept-Language
```

### Bước 2 — Gửi đúng ETag

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "product-v3-vi-r42"' \
  'https://api.example.test/api/products/p-42'
```

Nếu bản hiện hành khớp và request được phép, kỳ vọng:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v3-vi-r42"
Vary: Accept-Language
```

**Không kỳ vọng có JSON body trong response 304.** `curl` không tự là browser cache giữ body; cần lưu riêng body từ bước 1 nếu muốn tái sử dụng.

### Bước 3 — Gửi ETag cũ

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "product-v3-vi-r41"' \
  'https://api.example.test/api/products/p-42'
```

Nếu biểu diễn hiện hành là r42, dự kiến `200 OK` với body và ETag r42.

### Bước 4 — Thử weak validator

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: W/"product-v3-vi-r42"' \
  'https://api.example.test/api/products/p-42'
```

Với GET, weak comparison cho phép tag khớp. Nếu không có kiểm tra quyền bổ sung thất bại và representation hiện hành vẫn r42, server có thể trả `304`.

**Endpoint `api.example.test` là giả định**, không phải dịch vụ thật. Trong môi trường có CDN, có thể cần thử **trực tiếp origin** bằng đường đã được phép để phân biệt 304 do edge hay do Spring.

## 37. Integration test trong Spring MVC

Có thể kiểm tra HTTP status/body/header bằng `MockMvc`.

Mẫu:

```java
@Test
void returns304WhenEtagMatchesCurrentRepresentation() throws Exception {
    UUID id = UUID.randomUUID();

    // Test fixture đảm bảo snapshot rev42 cho locale vi.
    stubProductSnapshot(id, "vi", 42L, "Balo");

    mockMvc.perform(get("/api/products/{id}", id)
            .header("Accept-Language", "vi"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "ETag", "\"product-v3-vi-r42\""))
        .andExpect(jsonPath("$.name").value("Balo"));

    mockMvc.perform(get("/api/products/{id}", id)
            .header("Accept-Language", "vi")
            .header("If-None-Match", "\"product-v3-vi-r42\""))
        .andExpect(status().isNotModified())
        .andExpect(header().string(
            "ETag", "\"product-v3-vi-r42\""))
        .andExpect(content().string(""));
}
```

Đây là **test fixture minh họa**; các static imports từ Spring Test/JUnit, đối tượng `mockMvc` và `stubProductSnapshot` cần được dự án cung cấp. Nếu app dùng JWT/CSRF hoặc authorization, test phải thiết lập security context hợp lệ; đừng disable security rồi kết luận 304 không thể bypass quyền.

### Những test quan trọng khác

- Sai ETag → 200 + body hiện hành.
- Weak ETag khớp với strong tag hiện hành khi GET → 304.
- Danh sách ETag có một tag khớp → 304.
- `If-None-Match: *` với resource tồn tại → xử lý theo GET precondition.
- Hai locale có representation khác nhau → tag/body/Vary chính xác.
- Resource 404 → không trả 304 chỉ vì client gửi một tag cũ.
- User mất quyền → trả 401/403 hoặc policy response, **không trả 304 dựa trên cached tag**.
- DB update rev43 → ETag đổi và GET với rev42 trả 200.
- Caffeine/Redis còn rev42 → xử lý theo freshness policy, không false 304 ngoài SLO.
- GET và HEAD có metadata phù hợp, **không có body cho 304**.

## 38. Ma trận test protocol và consistency

| Tình huống | Kết quả mong đợi |
| --- | --- |
| GET không có `If-None-Match` | 200 + body + ETag nếu resource hợp lệ |
| GET tag trùng hoàn toàn | 304 khi biểu diễn hiện hành khớp |
| GET weak tag `W/"r42"` với strong `"r42"` | 304 nếu được phép và cùng opaque tag |
| GET tag khác | 200 + body hiện hành |
| GET danh sách `"r41", "r42"` | Có thể 304 nếu r42 hiện hành |
| GET `If-None-Match: *`, resource tồn tại | 304 theo precondition |
| GET `If-None-Match: *`, resource không tồn tại | Không giả 304; xử lý resource thiếu |
| PUT `If-None-Match: *`, resource tồn tại | 412 khi precondition thất bại |
| PUT có `If-Match` strong không khớp | 412, không ghi đè bản mới |
| GET có cả ETag và If-Modified-Since | Ưu tiên `If-None-Match` khi đánh giá precondition |
| Response 304 | Không có message body; metadata thích hợp |
| Client mất stored body nhưng còn ETag | Unconditional GET/recovery, không hiển thị rỗng giả |
| ETag từ hash của body, response gzip | Strong validator phản ánh đúng coded representation |
| Locale vi/en | Cache variant và ETag/Vary không bị trộn |
| Schema v3→v4 | ETag/namespace phù hợp với representation mới |
| DB commit rev43, Redis metadata còn rev42 | Không trả false 304 ngoài freshness SLO |
| Reader rev42 ghi cache sau invalidation rev43 | Version guard hoặc policy stale có giới hạn |
| Caffeine L1 copy L2 lúc gần hard deadline | Không kéo dài tuổi nguồn vô điều kiện |
| 20 JVM cùng stale một hot key | Có coalescing/bulkhead, không giả one-loader toàn cụm |
| CDN revalidate origin, browser thấy 200 | Edge/origin metrics xác nhận đúng |
| Redis timeout khi kiểm version | Không giả 304/404; fallback hoặc error đúng |
| User bị thu hồi quyền | Authorization vẫn chạy trước quyết định 304 |
| Response personalized gắn `public` | Test bảo vệ không cho shared-cache leak |
| `no-cache` với ETag | Được lưu nhưng revalidate trước reuse |
| `no-store` | Không cho phép cache lưu response theo policy |
| `must-revalidate` khi entry còn fresh | Không bắt origin mỗi lần chỉ vì directive này |
| Shallow ETag filter | 304 có thể tiết kiệm bandwidth nhưng source vẫn bị gọi |
| Strong ETag tái sử dụng cho hai body khác bytes | Test phát hiện validator sai nếu không có semantics phù hợp |
| 304 nhưng không gửi Vary/Cache-Control thích hợp | Test fail, tránh update metadata sai |
| Cùng URL, quyền/tenant khác | Không tái sử dụng validator/body sai scope |

Test cần đi qua **HTTP stack thực tế** (Spring MVC/WebFlux, serializer, security, proxy/CDN nếu có) để thấy headers sau middleware/filter. Một test chỉ gọi `etagFor(revision)` không chứng minh end-to-end revalidation đúng.

## 39. Metrics: đo 304 và cả công việc nguồn

Nếu chỉ có `http_304_total`, hệ thống có thể che giấu DB load và freshness regression.

| Metric/tín hiệu | Câu hỏi |
| --- | --- |
| `http_responses_total{status="200/304/404/412"}` | Tỷ lệ response theo status ra sao? |
| `http_conditional_requests_total` | Bao nhiêu request có `If-None-Match`? |
| `http_etag_match_total` | Bao nhiêu validator khớp? |
| `http_response_bytes` theo status/route | Body bandwidth tiết kiệm bao nhiêu? |
| `http_request_duration_seconds` p95/p99 | 304 có giảm user latency không? |
| `cdn_hit_ratio` và revalidation rate | Edge giảm request tới origin chưa? |
| `origin_etag_metadata_load_total` | Mỗi lần 304 có phải query DB không? |
| `source_db_qps`, query latency/pool wait | DB có thực sự được giảm tải? |
| `caffeine_l1_hit`, `redis_l2_hit` | Cache ứng dụng có hiệu quả không? |
| `cache_invalidation_lag` | Event sau commit tới cache chậm bao lâu? |
| `cache_revision_gap` / false-304 sampling | Có revalidate từ metadata quá cũ không? |
| `commit_to_visible_lag` | Người dùng thấy bản mới sau commit bao lâu? |
| `etag_variant_cardinality` có giới hạn | Locale/encoding/schema tạo bao nhiêu biến thể? |
| JVM heap/GC, Redis memory/eviction | Chi phí cache/value/validator bao nhiêu? |

Không đưa **raw ETag, product ID, user ID hoặc tenant ID** làm metric label không giới hạn. Có thể log request IDs có kiểm soát và dùng sampled tracing cho hot keys, nhưng bảo vệ privacy.

### Revalidation success rate

Một tỷ lệ minh họa:

\[
R_{304}=
\frac{N_{304}}
{N_{\text{eligible conditional GET/HEAD}}}
\]

Mẫu số phải được định nghĩa rõ: chỉ GET/HEAD có precondition hợp lệ và request được phép, không trộn 401/403/404/5xx. Nếu tăng `R_{304}`, cần xem **source QPS và độ trễ** có thật giảm hay chỉ chuyển chi phí từ truyền body sang metadata lookup.

### Bandwidth saved

Có thể so tổng bytes body thực gửi với một baseline 200 payload hợp lý, nhưng không lấy mọi 304 làm **tiết kiệm đúng bằng kích thước body hiện tại** nếu CDN/browser compression và dynamic variants thay đổi. Đo network thực tế ở từng hop sẽ chính xác hơn.

## 40. Sự cố thường gặp và cách điều tra

### 40.1. Không bao giờ thấy 304

Kiểm tra:

1. Response 200 có ETag không?
2. Browser/CDN có lưu body và ETag không?
3. `Cache-Control: no-store` có ngăn lưu không?
4. Cache còn fresh nên **không gửi request tới origin** hay không?
5. Client có gửi `If-None-Match` không?
6. ETag có thay đổi mỗi lần do timestamp ngẫu nhiên/JSON field order?
7. Locale/encoding/header `Vary` có khiến chọn representation khác?
8. Middleware/proxy có strip/rewrite ETag không?
9. Request có bị authorization/redirect xử lý trước điều kiện không?
10. Có đang quan sát browser response đã tổng hợp thay vì raw origin không?

**Không thấy 304 không tự đồng nghĩa cache HTTP không có tác dụng.** Nếu cache luôn hit khi fresh, origin có thể không nhận request nào.

### 40.2. Thấy 304 nhưng PostgreSQL vẫn quá tải

Có thể controller tải cả body rồi mới hash, hoặc shallow filter phải render toàn bộ response. Cần đo **metadata lookup query và loader invocation**. Cân nhắc version-first, Caffeine/Redis metadata cache với invalidation đúng, CDN fresh caching, coalescing và nguồn read model nhanh hơn.

### 40.3. Thấy 304 cho dữ liệu đã đổi

Đây là tình huống cần ưu tiên correctness:

- Kiểm tra logic tạo ETag có bao phủ mọi field/variant.
- Kiểm tra Redis/Caffeine invalidation.
- Kiểm tra DB replica lag.
- Kiểm tra schema/version update.
- Kiểm tra race old loader về sau commit.
- Kiểm tra ETag bị proxy rewrite/không phân biệt compression.
- Đánh giá client/CDN đang giữ stored body nào.
- Giảm hoặc tạm bỏ cache cho endpoint nhạy cảm cho tới khi bảo đảm đúng.

### 40.4. 304 bị hiểu thành body rỗng

Một client tự viết có thể làm:

```javascript
const response = await fetch(url, {headers});
const data = await response.json(); // Không an toàn nếu raw response 304.
```

`304` không có body. Browser Fetch có thể tự dùng HTTP cache và trình bày một response đã tổng hợp trong một số tình huống, nhưng không dựa vào hành vi đó như hợp đồng của **mọi HTTP client**. Nếu đang tự quản lý `If-None-Match`, phải có logic dùng **stored body** khi response thực sự là 304.

### 40.5. ETag chứa timestamp phiên bản mới mỗi request

Nếu ETag luôn mới dù dữ liệu không đổi, client không thể tái sử dụng bản đã lưu. Tách **request timestamp** khỏi **data revision** và ổn định serializer/variant. Không thêm random UUID để “chống cache” nếu mục tiêu là HTTP revalidation.

## 41. Runbook khi triển khai ETag cho một endpoint mới

### Trước khi viết code

- Xác định endpoint là GET/HEAD an toàn và representation có thể cache hay không.
- Phân loại public/private/sensitive, tenant/role scope.
- Xác định freshness SLO và thời hạn HTTP cache phù hợp.
- Xác định nguồn có thẩm quyền, primary/replica và revision model.
- Liệt kê mọi biến thể: locale, media type, encoding, view schema.
- Chọn strong/weak validator có ngữ nghĩa chính xác.
- Xác định cached body/ETag được lưu và cập nhật ở đâu.

### Khi triển khai

- Kiểm tra auth trước khi so validator.
- Dùng framework API đọc precondition và trả response.
- Gửi ETag trên 200 và 304 phù hợp.
- Gửi `Cache-Control`/`Vary`/`Date`/header khác theo protocol.
- Không gửi message body với 304.
- Giữ `hardExpiresAt` khi dùng L1/L2.
- Có invalidation/version guard khi read model đổi.
- Không làm JSON response serializer đổi strong ETag mà validator không đổi.

### Khi kiểm thử

- `curl -i` cho 200, 304, ETag cũ và weak tag.
- Test locale/encoding, auth revoked, 404, header list, wildcard.
- Test source commit khi metadata cache stale.
- Test concurrent revalidation và Redis/Caffeine cache miss.
- Test CDN/proxy behavior và performance.
- Test response không có body ở 304.
- Đo bytes, DB QPS, p95/p99, event lag.

### Khi rollout

- Bật theo canary/endpoint.
- Ghi nhận baseline body bytes, conditional request rate, DB QPS.
- Theo dõi false 304 sampling và commit-to-visible.
- Có phương án tắt conditional optimization hoặc dùng `no-store` cho endpoint nhạy cảm nếu phát hiện lỗi.
- Không đồng loạt purge mọi CDN/Caffeine/Redis cache khiến nguồn bị cold miss storm khi không cần.

## 42. Bài tập: thiết kế conditional GET cho catalog đa tenant

Một nền tảng thương mại có:

```text
20 Spring Boot API instances
Caffeine L1: local, TTL 10s
Redis L2: shared, TTL 60s
PostgreSQL: authoritative source

Endpoint:
  GET /api/products/p-42
  ProductCard JSON body: trung bình 40 KiB
  2 locale: vi, en
  Có cả identity và gzip encoding

Traffic:
  Hot product: 5.000 GET/s
  70% request có body đã lưu và ETag để revalidate
  25% revalidation đi đến origin là 304

Nghiệp vụ:
  ProductCard được phép stale trong giới hạn SLO công bố
  Giá chốt đơn phải xác minh tại nguồn
  Tenant A và B có thể dùng cùng product ID
  Người dùng có thể bị thu hồi quyền bất kỳ lúc nào

Sự kiện:
  T=0 Redis có product rev42
  T=10 Writer COMMIT rev43
  T=11 Invalidation event đến Redis
  T=12 Một loader cũ muốn ghi rev42 sau invalidation
  T=15 Browser gửi If-None-Match: "rev42"
```

### Câu hỏi

1. ETag có nhất thiết phải là SHA-256 của body không?
2. Nếu product revision thay đổi nhưng JSON không đổi, trả 200 với ETag mới có gây sai correctness không?
3. Nếu JSON đổi nhưng ETag không đổi, server trả 304 thì hậu quả là gì?
4. `If-None-Match: W/"r42"` có khớp với hiện hành `ETag: "r42"` trong GET không?
5. Khi nào server trả 304, khi nào trả 200, 404 và 412?
6. `If-None-Match: *` khác với `If-Match: "r42"` ở mục đích nào?
7. Cần `Vary` gì cho locale và encoding? Strong ETag phải lưu ý điều gì?
8. `max-age=60` có giúp browser biết một DB commit rev43 ở T=10 không?
9. Nếu user bị thu hồi quyền trước T=15, có được trả 304 trước authorization không?
10. Khi cache application còn rev42 nhưng DB rev43, có nên trả 304 ngay không? Phụ thuộc hợp đồng nào?
11. Nếu loader cũ ghi rev42 ở T=12 sau event invalidation, cần dùng cơ chế gì?
12. Nếu 304 tiết kiệm body 40 KiB nhưng origin vẫn query DB, thành quả nào đã có và chưa có?
13. `ShallowEtagHeaderFilter` có tự tránh truy vấn PostgreSQL không?
14. Nếu 20 JVM cùng revalidate một hot key, ETag có tự giảm thành một DB metadata query không?
15. Nếu browser mất body nhưng giữ ETag, phải làm gì khi nhận 304?
16. Nếu origin trả 304 cho CDN, browser có chắc nhìn thấy raw 304 không?
17. Nếu response chứa giá riêng từng tenant, có thể dùng `Cache-Control: public` một cách mặc định không?
18. Nếu L1 copy bản từ L2 ở T=55 trong khi hard deadline T=60, có thể phục vụ đến T=65 chỉ vì L1 TTL 10s không?
19. Metrics nào chứng minh vừa giảm bytes vừa giảm DB QPS mà không tăng stale read?
20. Khi nào nên chọn weak ETag, và vì sao không dùng weak tag cho `If-Match`?

### Gợi ý định lượng và thiết kế

Nếu **5.000 GET/s** và 70% request có validator để revalidate:

\[
Q_{\text{conditional}}\approx5.000\times0{,}70
=3.500\text{ requests/s}
\]

Giả sử **chỉ 25% trong số conditional GET thực sự tới origin** nhận 304 (và tạm bỏ qua browser/CDN fresh hit, request bị chặn hoặc không tới origin), con số minh họa:

\[
Q_{304}\approx3.500\times0{,}25
=875\text{ responses/s}
\]

Nếu mỗi 304 tránh khoảng **40 KiB body**, lượng body không phải gửi trong giả định:

\[
875\times40=35.000\text{ KiB/s}
\]

\[
35.000/1.024\approx34{,}18\text{ MiB/s}
\]

Đây chỉ là **bài toán ước lượng**; nếu nhiều conditional GET không tới origin hoặc body đã gzip, phải dùng traffic/byte size tại đúng hop và denominator thực tế. Quan trọng: 875 response 304 **không chứng minh 875 DB queries đã được tránh**.

**Thiết kế tính đúng đắn:** controller phải authorize trước 304, chọn representation đúng tenant/locale/encoding, tạo tag từ revision đủ nghĩa, bảo đảm invalidation rev43 và không để stale fill rev42 về sau. Với dữ liệu giá chốt đơn, không dùng HTTP 304 hay product cache làm quyết định giao dịch cuối.

### Checklist nghiệm thu

- [ ] Hiểu ETag là opaque validator, không bắt buộc là hash.
- [ ] Phân biệt strong `"tag"` và weak `W/"tag"`.
- [ ] Biết `If-None-Match` dùng weak comparison cho GET/HEAD.
- [ ] Hiểu danh sách tag và wildcard `*`.
- [ ] Không nhầm `If-None-Match` với `If-Match` cho update concurrency.
- [ ] Trả 304 không body, có metadata phù hợp.
- [ ] Client/cache giữ body để tái sử dụng khi 304.
- [ ] Cache-Control freshness và ETag revalidation được thiết kế riêng.
- [ ] Không nhầm `no-cache` với `no-store`.
- [ ] Không để `If-Modified-Since` ghi đè ưu tiên của `If-None-Match`.
- [ ] `Vary`/representation variant và ETag được sinh đúng.
- [ ] Không dùng strong ETag giống nhau cho coded representations khác bytes.
- [ ] Controller Spring dùng API conditional request phù hợp, không tự so raw string.
- [ ] Authorization/tenant scope chạy trước 304.
- [ ] Redis/Caffeine version metadata đủ mới theo SLO.
- [ ] Invalidation sau commit, stale-fill/version guard khi cần.
- [ ] Không reset hard freshness khi promote L2→L1.
- [ ] Có test GET, HEAD, 200, 304, 404, 412, wildcard, weak và locale.
- [ ] Có test CDN/origin riêng và quan sát raw HTTP headers.
- [ ] Đo body bytes tiết kiệm **và** source DB QPS.
- [ ] Có kiểm tra false-304, commit-to-visible và bảo mật.

## Kết luận

**ETag và `If-None-Match` cho phép HTTP cache xác thực lại một biểu diễn mà client đã lưu.** Với GET/HEAD, server so validator theo quy tắc thích hợp; **khớp thì có thể trả `304 Not Modified` không body**, không khớp thì trả **`200 OK` cùng biểu diễn mới** khi tài nguyên có thể được trả hợp lệ. Strong/weak ETag, danh sách/wildcard, `Vary`, `Cache-Control` và thứ tự precondition phải được thực hiện đúng để tránh **false 304** khiến người dùng tiếp tục nhìn dữ liệu cũ.

**Xác thực lại HTTP không thay cache ứng dụng và không tự giảm tải PostgreSQL**. Browser/CDN có thể tránh network hoặc body download; Caffeine/Redis có thể tránh source load; còn origin chỉ được tuyên bố “không đổi” khi metadata/version thực sự đáp ứng **freshness và consistency contract**. Với Spring, hãy dùng HTTP framework hỗ trợ conditional request, authorize trước 304, bảo vệ source revision/invalidation, giữ hard deadline xuyên L1/L2 và đo đồng thời **304 rate, response bytes, DB QPS, p95/p99 và commit-to-visible**. Một hệ thống DATA_CACHING tốt giảm chi phí truyền tải mà không hy sinh tính đúng đắn, quyền truy cập hoặc độ mới của dữ liệu.
