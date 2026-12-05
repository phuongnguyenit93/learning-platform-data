# Xác thực lại bằng Last-Modified và If-Modified-Since

> **Chương:** Cache HTTP  
> **Module:** `DATA_CACHING`

## 1. Tại sao một phản hồi `304 Not Modified` lại hữu ích?

Một ứng dụng bán hàng có endpoint công khai:

```http
GET /api/catalog/products/P42 HTTP/1.1
Host: shop.example
Accept-Language: vi
```

Server trả một representation của sản phẩm, ví dụ JSON, kèm thời điểm nội dung được sửa gần nhất:

```http
HTTP/1.1 200 OK
Date: Mon, 15 Jun 2026 08:10:05 GMT
Content-Type: application/json
Cache-Control: public, max-age=30
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Vary: Accept-Language

{"id":"P42","name":"Bàn học","version":8}
```

Trình duyệt hoặc cache trung gian có thể giữ **cả body lẫn metadata** trong thời hạn cho phép. Khi bản sao đã stale và cần xác thực lại, client gửi một yêu cầu có điều kiện:

```http
GET /api/catalog/products/P42 HTTP/1.1
Host: shop.example
Accept-Language: vi
If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT
```

Nếu representation được chọn **chưa thay đổi kể từ thời điểm được hỏi**, server có thể trả:

```http
HTTP/1.1 304 Not Modified
Date: Mon, 15 Jun 2026 08:11:00 GMT
Cache-Control: public, max-age=30
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Vary: Accept-Language

```

**`304` không có response body.** Client/cache giữ bản JSON đã lưu trước đó, cập nhật metadata/freshness theo quy tắc HTTP caching và dùng lại bản sao hợp lệ. Nếu sản phẩm đã đổi, server trả **`200 OK` với representation mới**, kèm `Last-Modified` mới.

Lợi ích chính là **giảm bytes truyền qua mạng và công việc tạo body**, chứ không mặc định loại bỏ mọi request tới origin. Một lần revalidation vẫn có thể phải kiểm tra metadata ở server/DB.

Trong module **DATA_CACHING**, chúng ta học cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và Caffeine/Redis/Spring Cache. **HTTP conditional requests** nằm ở ranh giới client/CDN–server: chúng có thể phối hợp với cache trong JVM hoặc Redis để giảm độ trễ và tải nguồn, nhưng phải giữ đúng **tính đúng đắn, độ mới và phạm vi người được đọc**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò **`Last-Modified`**, **`If-Modified-Since`**, `200` và `304`.
2. Mô tả quan hệ giữa **freshness** (`Cache-Control`) và **revalidation** (conditional request).
3. Áp dụng so sánh ngày sửa đổi theo **giây, UTC và representation được chọn**.
4. Biết khi nào server phải **bỏ qua `If-Modified-Since`**, đặc biệt khi có `If-None-Match`.
5. Phân biệt **`Last-Modified`** với `ETag`, nhận diện cập nhật nhiều lần trong một giây.
6. Xử lý `Vary`, nội dung theo tenant/ngôn ngữ và dữ liệu nhạy cảm.
7. Triển khai/kiểm thử GET có điều kiện trong **Spring MVC**, tránh tạo body không cần thiết.
8. Kết hợp metadata nguồn với **Caffeine/Redis** mà không trả nhầm `304` cho dữ liệu đã đổi.
9. Thiết kế metric, ma trận kiểm thử và vận hành cache nhiều tầng.

## 2. Hai vai trò: validator và điều kiện gửi từ client

### 2.1. `Last-Modified` là metadata trong response

`Last-Modified` mô tả thời điểm origin server cho rằng **representation được chọn** đã được thay đổi gần nhất.

```http
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
```

Những điều cần nhớ:

- Giá trị là **HTTP-date**, thường được xuất ở định dạng IMF-fixdate, dùng `GMT`.
- Độ phân giải được biểu diễn là **giây**, không phải nanosecond/millisecond.
- Đây là timestamp cho **representation**, không nhất thiết là thời điểm record chính được ghi lần cuối.
- Server phải lấy timestamp từ nguồn có thể giải thích/kiểm chứng; **không thay bằng `Instant.now()` mỗi lần trả HTTP response**.
- Có thể thiếu `Last-Modified` nếu không xác định được thời điểm thay đổi đáng tin cậy.

### 2.2. `If-Modified-Since` là điều kiện trong request

`If-Modified-Since` có nghĩa đại ý: *“Tôi có một mốc thời gian của bản sao. Hãy gửi lại body nếu representation hiện tại đã đổi sau mốc đó; nếu chưa, có thể trả 304.”*

```http
If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT
```

Trong ngữ cảnh revalidation thông thường, client gửi giá trị này dựa trên `Last-Modified` nhận được trước đó. Trường này **không phải lệnh yêu cầu server đổi dữ liệu**, không phải expiry time, cũng không phải chứng minh client đang giữ đúng một body.

### 2.3. Bảng so sánh

| Thành phần | Chiều truyền | Mục đích |
| --- | --- | --- |
| `Last-Modified` | Server → client | Cung cấp thời điểm sửa cuối làm validator |
| `If-Modified-Since` | Client → server | Đề nghị trả body nếu representation mới hơn thời điểm đã biết |
| `Cache-Control: max-age` | Server → cache | Định nghĩa thời gian bản sao được xem là fresh theo policy |
| `ETag` | Server → client | Validator bằng opaque entity tag |
| `If-None-Match` | Client → server | Revalidation qua ETag, **ưu tiên hơn If-Modified-Since khi cùng có** |
| `Vary` | Server → cache | Xác định những request fields ảnh hưởng lựa chọn representation |
| `Date` | Server → client | Mốc thời gian phát sinh message giúp cache tính tuổi |

**Freshness và validity là hai câu hỏi khác nhau**. Một bản sao được phép dùng trong 30 giây không có nghĩa dữ liệu gốc chắc chắn không đổi trong 30 giây; đó là một **cửa sổ stale có thể chấp nhận theo chính sách**. Khi hết hạn freshness, validator giúp kiểm tra **có thay đổi hay không** mà không cần tải lại body nếu chưa đổi.

## 3. Luồng hoạt động từ `200` tới `304`

```mermaid
sequenceDiagram
    participant U as Browser / client
    participant C as Browser cache / CDN
    participant S as Origin Spring API
    participant DB as Data source
    U->>C: GET /products/P42
    C->>S: GET /products/P42 (cache miss)
    S->>DB: Đọc representation + metadata v8
    DB-->>S: v8, lastModified=08:10:00
    S-->>C: 200 + body + Last-Modified + max-age
    C-->>U: Body v8
    Note over C: Sau max-age, bản sao trở thành stale
    U->>C: GET /products/P42
    C->>S: GET + If-Modified-Since 08:10:00
    S->>DB: Kiểm tra metadata representation
    DB-->>S: Vẫn v8, modified=08:10:00
    S-->>C: 304, không body
    Note over C: Cập nhật metadata; tái sử dụng body v8
    C-->>U: Body v8 từ cache (theo semantics cache)
```

### 3.1. Ba ngả kết quả

1. **Fresh cache hit:** cache có thể phục vụ bản sao mà **không gọi origin**, tùy request/cache directives.
2. **Stale, revalidation thành công:** có request tới origin; origin trả **`304` không body**; cache dùng lại representation đã lưu.
3. **Stale, nội dung thay đổi:** origin trả **`200` và body mới**; cache thay bản sao và validator.

Nếu **không có bản sao body hợp lệ**, một client nhận `304` sẽ không có gì để render dù server đã giảm bytes. Vì vậy luồng phổ biến là client/cache có sẵn representation. Một HTTP client gửi thủ công `If-Modified-Since` mà không giữ body phải chủ động xử lý tình huống nhận `304`.

### 3.2. `304` không phải “response body rỗng do sản phẩm không tồn tại”

- `304 Not Modified`: validator cho representation còn dùng lại được; **không truyền body**.
- `200 OK` với JSON `[]`: body thật sự là một danh sách rỗng.
- `204 No Content`: ngữ nghĩa không có content cho request thành công.
- `404 Not Found`: server không tìm thấy target resource trong context hiện tại.
- `503 Service Unavailable`: nguồn/service có lỗi, **không phải** not-modified.

Không đưa lỗi database, timeout hoặc thiếu quyền vào nhánh `304` chỉ để tránh tạo response body.

## 4. So sánh thời gian: khi nào `200`, khi nào `304`?

Với request GET/HEAD hợp lệ chỉ có `If-Modified-Since`, server so sánh **thời điểm sửa đổi cuối của representation hiện tại** với thời điểm trong request.

Mô hình đơn giản:

```text
Nếu lastModified <= ifModifiedSince:
    representation không mới hơn mốc client → 304
Ngược lại:
    representation có thay đổi sau mốc → 200 + body (với GET)
```

Đây là sơ đồ nhánh cho **representation tồn tại và được phép phục vụ**. Nó không bỏ qua các bước authentication, content negotiation, điều kiện request khác, lỗi nguồn hoặc semantics HTTP khác.

### 4.1. Timeline minh họa

Giả sử `If-Modified-Since` = `Mon, 15 Jun 2026 08:10:00 GMT`:

| `Last-Modified` hiện tại | So với thời điểm client | Kết quả thông thường |
| --- | --- | --- |
| 08:09:59 GMT | Trước | `304` |
| 08:10:00 GMT | Bằng | `304` |
| 08:10:01 GMT | Sau | `200` + body mới |
| Không xác định đáng tin | Không có cơ sở so sánh | Đừng tùy tiện trả `304`; tạo response đầy đủ hoặc validator khác |

**Không so Java `LocalDateTime` của hai timezone rồi giả định là một mốc.** Nên lưu `Instant` hoặc một nguồn thời gian chuẩn hóa UTC; chuyển thành HTTP-date ở ranh giới giao thức.

### 4.2. Ví dụ với đơn vị giây

```text
t0 = 08:10:00.120: P42 v7 được lưu
t1 = 08:10:00.820: P42 được cập nhật thành v8

Last-Modified biểu diễn HTTP-date:
  v7 → 08:10:00 GMT
  v8 → 08:10:00 GMT
```

Nếu client có v7 và gửi `If-Modified-Since: 08:10:00 GMT`, so sánh chỉ theo giây có thể coi v8 “không mới hơn” và trả `304` — **sai về mặt dữ liệu thực tế**.

**Đây là giới hạn cốt lõi của timestamp validator:** HTTP-date chỉ có độ chính xác **đến giây**. Nếu cùng representation có thể thay đổi nhiều lần trong một giây, `Last-Modified` không đủ để nhận diện mọi cập nhật; dùng `ETag`/version thích hợp hoặc buộc server trả `200` khi không thể khẳng định chưa đổi.

### 4.3. Không lấy thời điểm response làm mốc sửa đổi

Sai:

```java
return ResponseEntity.ok()
    .lastModified(Instant.now())
    .body(view);
```

Mỗi request tạo một validator mới dù nội dung không thay đổi, khiến revalidation hiếm khi trả `304` và làm cache hoạt động khó đoán. `Last-Modified` phải phản ánh **thay đổi của representation**, không phải **thời điểm xử lý request**.

## 5. Representation khác bản ghi database

Giả sử một response JSON được ghép từ:

```text
product: tên / mô tả
price: giá niêm yết
category: nhãn danh mục
locale: bản dịch tiếng Việt/tiếng Anh
promotion: chương trình đang hiệu lực
```

Nếu endpoint trả toàn bộ dữ liệu này, dùng riêng `product.updatedAt` làm `Last-Modified` có thể sai:

- Giá đổi nhưng `product.updatedAt` không đổi.
- Danh mục đổi tên và ảnh hưởng JSON.
- Bản dịch `vi` đổi nhưng timestamp chỉ theo bản `en`.
- Khuyến mãi bắt đầu/kết thúc theo lịch nhưng không ghi lại `updatedAt` của product.
- Permission/context thay đổi làm representation của caller khác đi.

### 5.1. Chọn mốc theo representation đã chọn

Một cách mô hình hóa:

```text
lastModified(view) = max(
    product.changedAt,
    price.changedAt,
    category.changedAt,
    localeTranslation.changedAt,
    policyChangedAt
)
```

**Chỉ dùng công thức max nếu tất cả thành phần có mốc chính xác, cập nhật khi thay đổi, đồng hồ thống nhất và dependency set hoàn chỉnh.** Với logic theo thời gian như giảm giá bắt đầu đúng 00:00 không cập nhật record, timestamp nguồn có thể không phản ánh **thời điểm representation chuyển trạng thái**. Khi đó cần mô hình dependency/version/validity interval rõ ràng hoặc dùng ETag.

### 5.2. Không đưa dữ liệu không cùng phiên bản vào một response

Một race:

```text
t1: đọc metadata lastModified của v7
t2: writer commit v8
t3: đọc body v8
t4: trả body v8 nhưng Last-Modified của v7
```

Cache có thể lưu validator **không tương ứng body**. Cần transaction snapshot, sourceVersion và check trước khi publish, hoặc đọc metadata/body từ cùng một immutable version. Nếu chọn tách metadata để tránh tải body khi `304`, phải xử lý race giữa hai lần đọc; tối ưu tốc độ không được làm sai validator.

### 5.3. Không chắc chắn → không trả `304` một cách mù quáng

Nếu metadata/version store lỗi hoặc không thể chứng minh representation chưa đổi, **không trả `304` dựa vào timestamp cũ đang có trong Caffeine L1** cho dữ liệu đòi độ mới mạnh. Trả response đầy đủ sau khi đọc nguồn có thẩm quyền, hoặc lỗi có kiểm soát, là lựa chọn an toàn hơn tùy hợp đồng.

## 6. Freshness với `Cache-Control` khác revalidation

Hai headers này thường đi cùng:

```http
Cache-Control: public, max-age=30
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
```

- `max-age=30`: cache có thể xem response fresh trong thời gian tương ứng theo quy tắc HTTP (tính tuổi từ metadata liên quan).
- `Last-Modified`: khi cần revalidate, cache có thể tạo request có điều kiện.
- `304`: cập nhật/khẳng định lại tính hợp lệ của bản sao đã lưu theo protocol; **không truyền body mới**.

### 6.1. Timeline đơn giản

```text
08:10:05  Nhận 200, Cache-Control max-age=30
08:10:10  Cache vẫn fresh → thường phục vụ từ local/shared cache
08:10:40  Đã stale → gửi conditional GET
08:10:40  Nếu chưa đổi → 304, dùng lại body đã lưu
08:10:40  Nếu đã đổi → 200, thay body + validator
```

Đây là ví dụ dễ hiểu, không tính chi tiết `Age`, `Date`, request directives, proxy delays và caches trên nhiều hop. Trong thực tế, freshness calculation của HTTP caches dựa trên quy tắc protocol, không chỉ lấy giờ wall-clock của client trừ lúc nhận `200`.

### 6.2. Các cache directives cần hiểu

| Directive | Ý nghĩa chính | Lưu ý |
| --- | --- | --- |
| `public` | Có thể cho phép shared caches lưu nếu các điều kiện khác thỏa | Không dùng tùy tiện với dữ liệu cá nhân |
| `private` | Response dành cho private cache; shared cache không được lưu response hoàn chỉnh theo directive | Không thay thế authorization |
| `max-age=N` | Thời hạn freshness cho HTTP cache | Không tự giữ origin data đúng trong N giây |
| `s-maxage=N` | Freshness riêng cho shared caches khi áp dụng | Chỉ dùng nếu biết CDN/proxy policy |
| `no-cache` | Cho phép lưu nhưng **phải revalidate trước khi tái sử dụng** | **Không đồng nghĩa no-store** |
| `no-store` | Yêu cầu cache không lưu response | Dùng cho dữ liệu rất nhạy cảm khi phù hợp |
| `must-revalidate` | Khi stale, không tự phục vụ stale nếu chưa validate theo rules | Cần xét offline/error scenario |

**Không có `Last-Modified` không có nghĩa cache không hoạt động.** Cache có thể phục vụ response khi fresh. Nhưng khi stale, thiếu validator thì không có cơ chế timestamp revalidation này; cache có thể phải tải lại representation đầy đủ.

### 6.3. `Last-Modified` không phải TTL của Caffeine/Redis

```text
HTTP browser cache: max-age=30 seconds
Caffeine metadata L1: expireAfterWrite=2 seconds
Redis response L2: TTL=60 seconds
```

Ba thời lượng là **ba policy ở ba tầng khác nhau**. Không thể nói “Redis TTL 60s nên Last-Modified đúng trong 60s”. Nếu cached validator ở Redis stale so với DB, server có thể trả `304` sai cho dù backend HTTP cache vừa hết `max-age`.

## 7. Khi có cả `If-None-Match` và `If-Modified-Since`

HTTP có một validator khác: **`ETag`**.

```http
HTTP/1.1 200 OK
ETag: "product-P42-v8-vi"
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Cache-Control: public, max-age=30
```

Client có thể gửi:

```http
GET /api/catalog/products/P42 HTTP/1.1
If-None-Match: "product-P42-v7-vi"
If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT
```

Nếu representation hiện tại có ETag `"product-P42-v8-vi"`, `If-None-Match` **không khớp** nên với GET/HEAD server trả `200`, **dù timestamp trông giống nhau**.

**Quy tắc rất quan trọng:** khi request có `If-None-Match`, origin server phải **bỏ qua `If-Modified-Since`** để xác định conditional outcome theo thứ tự tiền điều kiện HTTP. Đừng viết code kiểm tra IMS trước rồi trả `304` mặc dù ETag đã khác.

### 7.1. Vì sao ETag hữu ích hơn khi cập nhật nhanh?

| Tình huống | Last-Modified | ETag theo version/representation |
| --- | --- | --- |
| Không đổi từ ngày hôm qua | Có thể xác nhận chưa đổi | Cũng có thể |
| Đổi nhiều lần trong cùng giây | Có thể bỏ sót | Version/hash được cập nhật phù hợp có thể phát hiện |
| JSON phụ thuộc nhiều bảng | Cần tính timestamp tổng hợp chính xác | Có thể tính từ version tổng hợp hoặc representation |
| Hai biến thể ngôn ngữ | Cần mốc riêng theo biến thể | Cần ETag riêng theo biến thể |
| Cần đồng bộ optimistic write | IMS không phải header phù hợp | Dùng `If-Match` với ETag thích hợp, theo API contract |

**ETag cũng phải được thiết kế đúng.** Một entity tag chỉ dựa vào `productId` sẽ không thay đổi khi nội dung đổi. Một ETag lấy version DB nhưng bỏ qua locale, currency hoặc transformation có thể không đại diện đầy đủ cho response.

### 7.2. Weak và strong ETag

`ETag: "v8"` là strong entity tag theo cú pháp; `ETag: W/"v8"` là weak entity tag. Việc một ETag có thực sự đủ mạnh phải phù hợp với representation và yêu cầu so sánh, không chỉ bỏ `W/`.

`If-None-Match` sử dụng ngữ nghĩa so sánh thích hợp cho revalidation; các preconditions cho update như `If-Match` có ngữ nghĩa khác. Đừng lấy một version ETag không phản ánh bytes của variant rồi gắn nhãn “strong” một cách tùy tiện.

### 7.3. Nếu client chỉ có `If-Modified-Since`

Nếu request không có `If-None-Match` và IMS hợp lệ cho GET/HEAD, server có thể dùng `Last-Modified` để quyết định `304`/`200`. Không bắt buộc mọi endpoint phải có ETag; nhưng nếu dữ liệu có khả năng đổi nhiều lần trong một giây hoặc dependency phức tạp, cân nhắc ETag thay cho chỉ timestamp.

## 8. Khi nào phải bỏ qua `If-Modified-Since`?

Một implementation HTTP đúng không phải chỉ `parse date → compare` bất kể request.

| Tình huống | Hành vi đúng về mặt ý tưởng |
| --- | --- |
| GET/HEAD, IMS hợp lệ, không có `If-None-Match` | Có thể đánh giá IMS với representation hiện tại |
| Request có `If-None-Match` | **Bỏ qua IMS**, dùng ETag precondition theo HTTP |
| IMS sai định dạng HTTP-date | **Bỏ qua IMS**; xử lý request bình thường |
| IMS có dữ liệu không thể phân tích hợp lệ | Không nên cố “đoán ngày” từ chuỗi tùy ý |
| Method không phải GET/HEAD | Không áp IMS để quyết định `304` như GET |
| Dữ liệu không tồn tại/không được phép | Xử lý `404/403` và security trước khi khẳng định `304` |
| Không có trusted last-modified metadata | Không dựa vào timestamp suy đoán để trả `304` |
| Có điều kiện request khác | Tuân thứ tự và phạm vi áp dụng preconditions HTTP |

### 8.1. Conditional GET không phải conditional update

Nếu client muốn chỉ **ghi khi resource chưa thay đổi**, một API thường dùng `If-Match` với ETag, hoặc `If-Unmodified-Since` khi phù hợp.

```http
PUT /api/catalog/products/P42 HTTP/1.1
If-Match: "product-P42-v8-vi"
Content-Type: application/json

{"name":"Tên mới"}
```

Khi điều kiện update không thỏa, response thường liên quan **`412 Precondition Failed`** (hoặc semantics concurrency khác theo giao thức), **không phải `304 Not Modified`**.

`If-Modified-Since` không được dùng như optimistic lock cho transaction nguồn, và `Last-Modified` có độ chính xác một giây khiến conditional writes dựa hoàn toàn vào mốc đó dễ bỏ sót concurrent update.

### 8.2. Request header không đáng tin nếu thiếu kiểm soát

Client có thể tự gửi:

```http
If-Modified-Since: Fri, 01 Jan 2100 00:00:00 GMT
```

Không được coi giá trị request là bằng chứng dữ liệu có thể công khai, rằng user có quyền, hoặc nguồn chưa đổi. Theo protocol cần parse/đánh giá đúng điều kiện hợp lệ; với giá trị bất thường, không trả `304` một cách mù quáng từ một chuỗi ngày do client gửi.

## 9. `Vary`: validator phải thuộc đúng biến thể representation

Một resource URL có thể có nhiều representation:

```http
GET /api/catalog/products/P42
Accept-Language: vi
```

và:

```http
GET /api/catalog/products/P42
Accept-Language: en
```

Nếu body tiếng Việt và tiếng Anh khác nhau, cache phải nhận biết request header ảnh hưởng lựa chọn representation. Server có thể trả:

```http
Vary: Accept-Language
```

### 9.1. Cùng URL không đồng nghĩa cùng validator

| Biến thể | Body | Validator hợp lệ |
| --- | --- | --- |
| `Accept-Language: vi` | `"Bàn học"` | Mốc sửa/ETag cho bản vi |
| `Accept-Language: en` | `"Study desk"` | Mốc sửa/ETag cho bản en |
| `Accept-Encoding: gzip` | Representation content-coded | Header negotiation/ETag phải phù hợp semantics |

Nếu dùng `Last-Modified` chỉ dựa trên `product.updatedAt` và bỏ qua thay đổi bản dịch, client vi có thể nhận `304` khi bản vi đã đổi.

### 9.2. `Vary` không thay thế quyền truy cập

Một endpoint trả dữ liệu cá nhân:

```http
GET /api/me/orders
Authorization: Bearer ...
```

**Không** biến response này thành `public, max-age=3600` chỉ vì đã thêm `Vary: Authorization`. Shared caching của authenticated/sensitive content có các điều kiện riêng; cách an toàn thường là `private` hoặc `no-store` tùy độ nhạy, kèm authentication/authorization ở server.

Ngay cả khi cache private, giá trị validator cũng không nên làm lộ version/timestamp nhạy cảm cho người không được phép. Trước khi quyết định `304`, route phải có **quyết định quyền truy cập đúng scope**.

## 10. `304` cần trả những metadata nào?

Một response `304 Not Modified` **không có message body**, nhưng không nên bỏ mọi header.

Những thông tin quan trọng của response `200` có thể cần xuất hiện/cập nhật trong `304`:

- `Date` để HTTP caches tính tuổi theo quy tắc.
- `Cache-Control` và `Expires` khi phù hợp.
- `ETag` nếu endpoint dùng entity tag.
- `Vary` khi content negotiation thay đổi key của cache.
- `Content-Location` nếu response `200` tương ứng sẽ gửi.
- `Last-Modified` khi server có validator này và có thể giữ nhất quán.

Theo quy định của HTTP, một số trường như `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location` và `Vary` có những yêu cầu cụ thể đối với `304` nếu chúng sẽ có trong `200`. Hãy để **HTTP framework/proxy tuân chuẩn** tạo response, thay vì tự viết chuỗi `"HTTP/1.1 304"` rồi quên metadata.

### 10.1. Đừng biến `304` thành response chứa JSON rỗng

Sai:

```http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{}
```

`304` không được mang response content. Nếu bạn muốn trả `{}` như một representation mới, đó là **`200` kèm body**, không phải `304`.

### 10.2. Đừng đặt lại Last-Modified bằng thời điểm revalidate

Nếu content chưa đổi, server trả `304` với `Date` mới nhưng `Last-Modified` vẫn tương ứng **lần sửa nội dung cũ**. Cập nhật `Last-Modified = now` sau mỗi `304` sẽ làm thông tin validator mất ý nghĩa.

## 11. Giảm truyền body khác giảm tải nguồn

Giả sử:

```text
10.000 HTTP GET /products/P42 trong một phút
Response body ~50 KiB
Sau khi stale, 40% requests được revalidate và nhận 304
```

Trong mô hình cực kỳ đơn giản, nếu 4.000 revalidations **lẽ ra trả đủ body** nhưng nay trả `304`, bytes payload tránh được xấp xỉ:

```text
4.000 × 50 KiB = 200.000 KiB ≈ 195,3 MiB
```

Phép tính bỏ qua headers, compression, CDN fan-out và HTTP/2 multiplexing. **Không đồng nghĩa tiết kiệm 4.000 DB queries**: origin có thể vẫn đọc metadata 4.000 lần để xác định có sửa hay không.

### 11.1. Tách hai tối ưu

- **HTTP revalidation:** tránh trả body khi client đã có bản giống.
- **Server-side caching:** Caffeine/Redis có thể tránh tính toán representation/đọc DB khi metadata hoặc body phù hợp còn hợp lệ.

Một hệ thống tối ưu tốt có thể:

1. Dùng cache metadata/version đáng tin cậy để trả `304` nhanh.
2. Khi trả `200`, dùng Caffeine/Redis cache của đúng representation nếu còn hợp lệ.
3. Khi có write, invalidate/advance version sau commit.
4. Kiểm tra TTL, source QPS, p99 và tính nhất quán qua các JVM.

**Nhưng bước 1 nguy hiểm nếu metadata cache stale**: validator v7 được trả khi origin đã có v8 có thể khiến client giữ mãi bản cũ qua nhiều lượt `304`.

## 12. Spring MVC: implement conditional GET qua `WebRequest`

Spring MVC hỗ trợ kiểm tra conditional requests bằng `WebRequest.checkNotModified(...)`. Cách này hữu ích khi ta có thể kiểm tra **metadata đáng tin trước**, tránh đọc/serialize body nếu đã đủ điều kiện trả `304`.

### 12.1. Mô hình dữ liệu của endpoint

```java
import java.time.Instant;

// DTO và service là contract do ứng dụng định nghĩa.
record ProductMeta(
    Instant lastModified,
    String sourceVersion,
    String etag
) {}

record ProductView(
    String id,
    String displayName,
    String sourceVersion
) {}

interface ProductHttpService {
    ProductMeta metadata(String productId, java.util.Locale locale);

    // Nạp đúng phiên bản đã được metadata chọn; nếu dữ liệu đổi,
    // báo conflict/retry có kiểm soát thay vì trả metadata của v7
    // kèm body của v8.
    ProductView loadVersion(
        String productId, java.util.Locale locale, String sourceVersion);
}
```

`sourceVersion` và `etag` là khái niệm minh họa; repository/adapter thực tế phải định nghĩa cách đọc metadata và body **cùng một snapshot**. Nếu không có ETag, `etag` có thể là `null`; server vẫn có thể dùng Last-Modified nếu đủ tin cậy.

### 12.2. Controller dùng metadata trước body

```java
import jakarta.servlet.http.HttpServletResponse;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.util.Locale;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/api/catalog/products")
class ProductHttpController {
    private final ProductHttpService service;

    ProductHttpController(ProductHttpService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProductView> find(
            @PathVariable String id,
            Locale locale,
            WebRequest request,
            HttpServletResponse servletResponse) {

        // Phải áp dụng authentication/authorization, representation
        // selection và lựa chọn locale trước bước revalidation.
        ProductMeta meta = service.metadata(id, locale);
        if (meta == null) {
            return ResponseEntity.notFound()
                .cacheControl(CacheControl.noStore())
                .build();
        }

        long modifiedMillis = meta.lastModified()
            .truncatedTo(ChronoUnit.SECONDS)
            .toEpochMilli();

        // Cả 200 và 304 cần có cache metadata nhất quán.
        servletResponse.setHeader(
            HttpHeaders.CACHE_CONTROL, "public, max-age=30");
        servletResponse.setHeader(
            HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE);

        // Framework xét ETag nếu có và Last-Modified theo
        // thứ tự preconditions HTTP phù hợp.
        if (request.checkNotModified(meta.etag(), modifiedMillis)) {
            return null;  // Spring MVC đã xử lý conditional response.
        }

        ProductView view =
            service.loadVersion(id, locale, meta.sourceVersion());

        ResponseEntity.BodyBuilder response = ResponseEntity.ok()
            .lastModified(modifiedMillis)
            .cacheControl(
                CacheControl.maxAge(Duration.ofSeconds(30)).cachePublic())
            .varyBy(HttpHeaders.ACCEPT_LANGUAGE);
        if (meta.etag() != null) {
            response.eTag(meta.etag());
        }
        return response.body(view);
    }
}
```

**Phạm vi ví dụ:** đây là mẫu Spring MVC Servlet stack với `WebRequest`; không phải code đầy đủ cho authentication, 404 domain mapping, version conflict hoặc global error handler. Trong Spring MVC, khi `checkNotModified` trả true, controller có thể trả `null` để framework hoàn tất conditional response mà không serialize body. Cần integration test để xác minh status/header với đúng Spring version.

### 12.3. Các quyết định quan trọng trong code

1. **Metadata đi trước body:** nếu nhận `304`, không chạy `loadVersion`/JSON serialization.
2. **Chọn locale trước:** `Last-Modified` và ETag phải áp dụng cho representation tiếng Việt/tiếng Anh đúng yêu cầu.
3. **Last-Modified được đưa về giây:** bảo toàn định dạng HTTP-date; không ngầm đảm bảo nhận ra hai phiên bản cùng giây.
4. **Truyền cả ETag và timestamp** khi có cả hai: để framework xét đúng ưu tiên `If-None-Match`.
5. **Header `Cache-Control/Vary` nhất quán** ở cả đường `304` và `200`; tự build response `304` mà thiếu các trường này dễ phá proxy caching.
6. **Không dùng metadata ngoài quyền truy cập:** một bản sao của user khác không được sử dụng chỉ vì timestamp trùng.
7. **Body theo sourceVersion:** tránh ghép body của phiên bản khác với validator, nhưng adapter phải thực sự hỗ trợ versioned load.
8. **Không đưa `public` vào API private:** ví dụ `/api/catalog` là dữ liệu công khai. Endpoint có session/account riêng phải có policy khác.

### 12.4. Nếu chỉ hỗ trợ Last-Modified, không có ETag

Có thể dùng overload:

```java
if (request.checkNotModified(modifiedMillis)) {
    return null;
}
```

Với endpoint **không phát ETag**, đó là cách trực tiếp để kiểm tra `If-Modified-Since`. Nhưng nếu sau này bổ sung ETag, hãy **đổi sang overload nhận cả ETag và Last-Modified**: việc tự kiểm tra IMS trước ETag dễ tạo `304` sai khi representation đã đổi nhiều lần cùng giây.

### 12.5. Nếu phải đọc body trước metadata?

Một cách đơn giản hơn là đọc snapshot đầy đủ rồi trả `ResponseEntity` kèm `lastModified`:

```java
ProductSnapshot snapshot = service.loadSnapshot(id, locale);

return ResponseEntity.ok()
    .lastModified(snapshot.lastModified().toEpochMilli())
    .cacheControl(CacheControl.maxAge(Duration.ofSeconds(30)).cachePublic())
    .body(snapshot.view());
```

Khi Spring MVC/framework xử lý conditional response, body có thể không được ghi ra mạng. Nhưng **DB query và object mapping đã diễn ra** trước khi ResponseEntity được trả. Cách này giảm **network bytes**, nhưng không tự giảm chi phí tải representation tại server.

**Đổi từ cách đơn giản sang metadata-first chỉ khi có nguồn metadata nhanh, chính xác và bảo đảm consistency phù hợp.** Một query metadata không đúng còn nguy hiểm hơn việc phải gửi lại vài KiB body.

## 13. Kiểm thử Spring MVC bằng MockMvc

Test phải xác nhận cả **trạng thái HTTP** lẫn **đường gọi service**. Chỉ assert `304` mà vẫn gọi `loadVersion` thì tối ưu “tránh xây body” có thể chưa đạt.

### 13.1. Trường hợp không đổi: trả `304` và không tải body

Một phác thảo JUnit 5 + Spring MVC Test:

```java
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.Instant;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class ConditionalGetTest {
    private final ProductHttpService service =
        mock(ProductHttpService.class);
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new ProductHttpController(service))
        .build();

    @Test
    void notModifiedSkipsBodyLoad() throws Exception {
        Instant modified = Instant.parse("2026-06-15T08:10:00Z");
        when(service.metadata(eq("P42"), any(Locale.class)))
            .thenReturn(new ProductMeta(modified, "v8", null));

        mvc.perform(get("/api/catalog/products/P42")
                .locale(Locale.forLanguageTag("vi"))
                .header(HttpHeaders.IF_MODIFIED_SINCE,
                    "Mon, 15 Jun 2026 08:10:00 GMT"))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE));

        verify(service, never())
            .loadVersion(eq("P42"), any(Locale.class), anyString());
    }
}
```

Đây là **một test method minh họa**, có thể bổ sung assertion `Cache-Control`/`Last-Modified`, negative cases và context wiring. Dùng `MockMvcBuilders.standaloneSetup` không tự kiểm thử toàn bộ security filters, CDN hoặc Redis; với permission/locale thực phải có integration test trên Spring application context.

### 13.2. Trường hợp đã sửa: trả `200`

```text
Arrange:
  metadata(P42, vi) = lastModified 08:10:01 GMT, version=v9
  body(P42, vi, v9) = JSON mới

Request:
  If-Modified-Since: 08:10:00 GMT

Assert:
  status = 200
  body chứa version v9
  Last-Modified = 08:10:01 GMT
  loadVersion(P42, vi, v9) được gọi đúng một lần
```

### 13.3. Kiểm tra precedence của ETag

```text
Current representation:
  ETag: "P42-v9-vi"
  Last-Modified: 08:10:00 GMT

Request:
  If-None-Match: "P42-v8-vi"
  If-Modified-Since: 08:10:00 GMT

Expected:
  200 + body v9
```

Đây là test **rất quan trọng**: timestamp giống nhau nhưng ETag khác; server phải **ưu tiên If-None-Match** thay vì trả `304` theo IMS.

### 13.4. Phân biệt integration và unit test

| Lớp test | Kiểm tra |
| --- | --- |
| Unit test metadata policy | Tính lastModified khi product/price/locale đổi |
| MockMvc | Status, headers, body skip/return, method GET/HEAD |
| Spring context test | Security, locale resolver, exception advice, cache interceptor |
| Redis/Caffeine integration | Metadata TTL, eviction, invalidation, version race |
| CDN/browser test | `Vary`, revalidation, proxy header preservation, cache partition |
| Load test | Bytes, origin QPS, p95/p99 và số conditional requests |

## 14. HEAD request: không có body nhưng vẫn cần semantics đúng

HTTP `HEAD` trả metadata tương ứng với một `GET`, nhưng **không có response body**. Với `If-Modified-Since` và validator hợp lệ, server có thể xử lý conditional HEAD và trả `304` nếu chưa đổi; nếu đã đổi thì trả `200` của HEAD (vẫn không body).

Không dùng test “`HEAD` không có body” để chứng minh `304` đúng; **cả `200 HEAD` và `304` đều không có body**, nhưng status/validator khác nhau. Kiểm tra mã trạng thái, `Last-Modified`, ETag và Vary riêng.

### 14.1. Spring cần xử lý HEAD đúng đường

Spring MVC có hỗ trợ HEAD cho nhiều GET mappings trong điều kiện tương ứng, nhưng phải kiểm chứng đường controller/filter và response metadata của endpoint thực, nhất là khi có:

- Interceptor tính last modified từ DB.
- Compression/content negotiation.
- Security filter.
- CDN/proxy tự xử lý HEAD.

Không mặc định mọi `@GetMapping`/custom response writer trong mọi version đều giữ semantics chính xác nếu code tự stream body hoặc ghi raw servlet response.

## 15. Xác thực lại ở đâu: browser, CDN, API gateway hay origin?

```mermaid
flowchart TD
    B[Browser cache] --> C[CDN / shared cache]
    C --> G[API gateway / edge]
    G --> O[Spring origin API]
    O --> L1[Caffeine metadata/body L1]
    L1 --> L2[Redis L2]
    L2 --> DB[(Database / source)]
```

Một yêu cầu HTTP có thể đi qua **nhiều lớp cache**:

- Browser có thể giữ response riêng của người dùng.
- CDN có thể giữ response công khai theo URL, Vary và policy.
- API gateway có thể áp caching/proxy headers.
- Spring origin dùng Caffeine/Redis để tăng tốc đọc metadata/body.

**Không có bảo đảm request sẽ đi tới origin ở mọi lần GET.** Nếu browser/CDN vẫn fresh, origin không thấy request. Nếu stale, CDN có thể tự conditional GET với origin rồi phục vụ lại body từ edge.

### 15.1. Tác động tới origin request rate

```text
100.000 lượt GET từ browser
  ↓
80.000 lượt được browser/CDN phục vụ fresh
  ↓
20.000 lượt tới origin/revalidation
  ↓
12.000 trả 304; 8.000 trả 200
```

Trong ví dụ này:

- **80.000** requests có thể tránh origin hoàn toàn.
- **12.000** origin requests vẫn xảy ra nhưng không trả body đầy đủ.
- **8.000** cần representation mới hoặc full response.

Không đồng nhất `304 ratio` với `origin avoidance ratio`. Cần instrument ở edge/client và origin theo cùng phạm vi/cửa sổ, không cộng các counters đã chồng lắp.

### 15.2. `304` từ origin không luôn là `304` tới người dùng cuối

Một CDN nhận `304` từ origin có thể dùng lại body đã lưu và phục vụ client dưới dạng `200` (hoặc xử lý conditional request của client riêng). Vì vậy log của Spring và log trình duyệt có thể có **mã trạng thái khác nhau cho cùng phiên sử dụng cache** mà đều hợp lệ.

Khi đo, ghi rõ tầng nào phát `304`, không quy mọi `304` trong origin log thành “người dùng nhận response rỗng”.

## 16. Caffeine/Redis có thể cache metadata gì?

Một read model metadata hợp lý có thể chứa:

```java
record RepresentationMeta(
    String scopedResourceKey,
    String representationVersion,
    Instant lastModified,
    String etag
) {}
```

Trong đó `scopedResourceKey` phải xét representation variant, ví dụ tenant, locale, format và quyền truy cập nếu output phụ thuộc các yếu tố ấy.

### 16.1. Caffeine L1 metadata cache

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<RepresentationKey, RepresentationMeta> metaCache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(2))
        .recordStats()
        .build(repository::readRepresentationMeta);
```

`RepresentationKey` và `repository` là khái niệm của ứng dụng. **TTL 2 giây chỉ là ví dụ**, nghĩa là một thay đổi có thể chưa được L1 nhận ra trong một cửa sổ stale nếu không có invalidation/version check.

Với tài nguyên công khai chấp nhận eventual consistency tối đa vài giây, có thể cân nhắc metadata caching ngắn. Với response yêu cầu **freshness mạnh**, không tự cho rằng timestamp trong cache local là nguồn đáng tin cho `304` ngay sau write từ JVM khác.

### 16.2. Redis L2 metadata

Redis có thể chia sẻ metadata giữa nhiều JVM, nhưng vẫn có:

- TTL/eviction hoặc key bị xóa.
- Replication lag và read-from-replica stale.
- Redis outage/timeout không chắc metadata có đúng.
- Race giữa loader cũ và invalidation từ DB write.
- Khác version schema/serializer giữa các deployments.

**Cùng Redis key không tự bảo đảm metadata mới nhất sau DB commit.** Nếu Redis lưu v7 sau khi DB đã lên v8, HTTP origin có thể trả `304` sai cho client giữ v7.

### 16.3. Không trả `304` trên một metadata cache hit chỉ vì “cache hit”

```text
L1 metadata = lastModified(v7) = 08:10:00
DB đã commit v8     = 08:10:01
Client IMS          = 08:10:00

Nếu không xác minh nguồn:
  L1 hit v7 → 304 SAI

Nếu metadata đúng/đã invalidate:
  lastModified(v8) = 08:10:01 → 200 mới
```

Cache entry còn TTL không có nghĩa origin đã không đổi. **Hợp đồng về độ mới phải quy định rõ thời gian stale tối đa, thời điểm invalidation và trường hợp bắt buộc bypass**.

## 17. Invalidation sau write: bài toán khó hơn một câu SQL

Một thao tác thay đổi sản phẩm:

```text
Transaction DB:
  UPDATE product P42 v7 → v8
  COMMIT

Cache:
  invalidate body cache P42
  invalidate metadata validator P42
  invalidate variant caches (locale/format) liên quan
```

### 17.1. Evict trước DB commit có thể gây re-populate cũ

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Metadata/body cache
    participant R as Revalidator
    W->>C: Evict P42 (trước commit)
    R->>C: Metadata miss
    R->>DB: Read P42 (v7 chưa commit v8)
    DB-->>R: v7
    R->>C: Put validator v7
    W->>DB: COMMIT v8
    Note over C: Cache có thể giữ validator v7
```

Eviction **sau commit** giảm rủi ro đó, nhưng mở một cửa sổ ngắn DB đã commit mà cache chưa xóa.

### 17.2. Process crash và invalidation bị mất

```text
t1: DB COMMIT v8 thành công
t2: Application crash
t3: Chưa gửi event/invalidation cho Redis và L1
t4: Client revalidate, origin đọc metadata v7 từ cache
```

Đối với dữ liệu cần nhất quán sau commit, cân nhắc:

- **Transaction synchronization/after-commit** để không invalidate trước commit.
- **Transactional outbox** hoặc cơ chế durable event/replay nhằm không mất invalidation sau crash.
- **sourceVersion/generation** trong cached metadata, từ chối overwrite bằng bản cũ.
- **Read-your-writes/min-version** cho client vừa ghi.
- Bypass cache khi cần kiểm tra nguồn có thẩm quyền.

`@CacheEvict`/`@CachePut` của Spring Cache không tự tạo distributed transaction giữa PostgreSQL, Caffeine L1, Redis L2 và HTTP cache.

### 17.3. Last-Modified một giây vẫn là giới hạn

Ngay cả invalidation hoàn hảo cũng không sửa được vấn đề hai lần write trong cùng giây nếu chỉ dùng timestamp validator. Cần **version/ETag hoặc trả full response** khi không thể chắc representation chưa đổi.

## 18. Bảo mật: tránh 304 vượt quyền và shared-cache leak

Với một endpoint cá nhân:

```http
GET /api/account/statement
Authorization: Bearer ...
```

Một response chứa sao kê có thể thay đổi theo user/session, quyền và dữ liệu nhạy cảm. Trước khi xét `If-Modified-Since`:

1. Xác thực caller.
2. Kiểm tra quyền xem **resource cụ thể**.
3. Chọn đúng representation theo scope của caller.
4. Chọn `Cache-Control` phù hợp, thường `private` hoặc `no-store` theo yêu cầu.
5. Chỉ sau đó mới đánh giá validator trên representation được phép.

### 18.1. Vì sao `304` cũng có thể rò rỉ thông tin?

Một request `304` không gửi body, nhưng mã trạng thái, `Last-Modified`, ETag và thời gian phản hồi có thể tiết lộ thông tin về việc resource có tồn tại/đã đổi. Vì thế **“không có body” không có nghĩa không cần authorization**.

### 18.2. Không trộn namespace public và private

Cache key Caffeine/Redis chỉ dùng `resourceId` có thể làm metadata của tenant A bị dùng cho tenant B. Cần key scope đầy đủ và policy invalidation tương ứng.

`Vary` giúp HTTP caches chọn representation theo request header, **không phải ACL**. Không biến một endpoint private thành public chỉ vì đã khai báo `Vary: Authorization`.

## 19. Khi nào nên dùng `ETag` thay vì chỉ `Last-Modified`?

| Tiêu chí | Chỉ Last-Modified | ETag theo representation/version |
| --- | --- | --- |
| Độ phức tạp triển khai | Thấp nếu có trusted timestamp | Cần tạo tag và quản lý variant |
| Phát hiện nhiều update trong một giây | **Không đáng tin** | Có thể nếu version/hash đổi theo mọi update |
| Response ghép nhiều nguồn | Timestamp tổng hợp dễ thiếu dependency | ETag từ aggregate version dễ kiểm soát hơn khi thiết kế đúng |
| CPU tạo validator | Rẻ nếu metadata có sẵn | Hash body có thể tốn CPU; dùng version thay hash khi hợp lệ |
| Điều kiện optimistic write | IMS không phù hợp | `If-Match`/ETag theo API contract |
| Client cũ chỉ hỗ trợ timestamp | Có ích | Có thể phát cả hai |

### 19.1. Phát cả hai validators

```http
ETag: W/"catalog-P42-vi-v8"
Last-Modified: Mon, 15 Jun 2026 08:10:00 GMT
Cache-Control: public, max-age=30
Vary: Accept-Language
```

Cách này cung cấp lựa chọn cho clients, nhưng **If-None-Match vẫn được ưu tiên khi client gửi cả hai**. `W/` thể hiện weak validator; không giả định value với cùng version là byte-for-byte giống nhau trong mọi content encoding.

### 19.2. Khi không thể tạo validator đáng tin

Không bắt buộc phải tạo `Last-Modified` chỉ để “đạt 304 rate”. Nếu content phụ thuộc trạng thái real-time không được version hóa, trả response `200` với policy freshness/bypass phù hợp **tốt hơn trả `304` sai**.

## 20. Observability: 304 nhiều chưa chắc tối ưu

### 20.1. Các metric gợi ý

```text
http_response_total{endpoint,status=200|304|404|5xx}
http_conditional_request_total{endpoint,validator=ims|inm|both|none}
http_revalidation_total{endpoint,outcome=not_modified|modified|error}
http_response_body_bytes{endpoint,status}
http_revalidation_duration_seconds{endpoint}
http_selected_representation_version_mismatch_total{endpoint}
cache_metadata_lookup_total{tier,result=hit|miss|error}
cache_body_lookup_total{tier,result=hit|miss|error}
origin_metadata_read_total{source}
origin_body_read_total{source}
cache_invalidation_delay_seconds{resource_class}
api_request_duration_seconds{endpoint}
```

Đây là **gợi ý metric tự instrument**, không phải Spring, Caffeine, Redis và CDN tự xuất đầy đủ các tên này. Nhãn endpoint phải là **route template**, không chứa raw product ID, query tùy ý hoặc user ID.

### 20.2. Phân biệt bốn tỷ lệ

| Tỷ lệ | Mẫu số | Dùng để |
| --- | --- | --- |
| HTTP cache fresh hit | Requests tới client/edge cache | Bao nhiêu lượt không tới origin? |
| Revalidation `304` rate | Conditional requests **đã tới origin** | Có bao nhiêu revalidation tiết kiệm body? |
| Caffeine metadata hit | Lookups thực sự tới Caffeine metadata cache | L1 có giảm metadata source calls? |
| Redis body hit | Lookups thực sự tới Redis body cache | L2 có giảm body source calls? |

Không cộng các hit rates có mẫu số khác nhau. Một `304` có thể vẫn làm DB metadata query; một browser fresh hit thì origin thậm chí không thấy request.

### 20.3. Metric “valid 304”

Đếm 304 không đủ. Cần kiểm chứng một số lượt revalidation bằng **sourceVersion/ETag** hoặc sampling để phát hiện **false not-modified** — trả `304` dù representation đã đổi. Tỷ lệ lỗi rất thấp có thể vẫn nghiêm trọng khi ảnh hưởng giá, quyền hoặc dữ liệu giao dịch.

### 20.4. Cache stampede do revalidation

Một CDN có nhiều PoPs hoặc nhiều browsers hết freshness cùng lúc có thể tạo nhiều conditional GET cho một hot resource. Mỗi request vẫn cần xác minh metadata, có thể gây spike ở origin.

Cân nhắc:

- Hợp đồng TTL phù hợp và cache coalescing tại edge nếu provider hỗ trợ.
- Metadata lookup nhanh nhưng đáng tin, với version/invalidation.
- Single-flight per-key và bulkhead ở source.
- Throttle prewarm/revalidation spikes và timeout budgets.
- Theo dõi origin metadata QPS và p99 sau khi tăng traffic.

**ETag/Last-Modified chỉ giúp tránh gửi body**, không tự ngăn hàng nghìn lần đọc metadata hoặc requests dồn cùng một lúc.

## 21. Ma trận kiểm thử HTTP conditional requests

| Trường hợp | Request/thiết lập | Kỳ vọng |
| --- | --- | --- |
| Không có validator | GET bình thường | `200` có body và metadata nếu hợp lệ |
| IMS bằng Last-Modified | GET conditional | `304`, không body |
| IMS mới hơn last-modified | GET conditional với date hợp lệ | Thông thường `304` khi không có điều kiện khác |
| IMS cũ hơn Last-Modified | GET conditional | `200` với body mới |
| IMS sai định dạng | GET có date không parse được | Bỏ qua IMS, không trả 304 chỉ vì chuỗi đó |
| Cả INM và IMS, ETag khớp | GET | `304` dựa theo INM |
| Cả INM và IMS, ETag không khớp | GET | `200` dù IMS bằng last-modified |
| Thay đổi 2 lần trong 1 giây | Chỉ IMS cùng giây | Test phơi bày giới hạn; dùng ETag/version |
| Last-Modified không đổi nhưng price đổi | Composite representation | Không được trả 304 sai |
| Chỉ bản vi thay đổi | `Accept-Language: vi/en` | Validator theo đúng variant, `Vary` được giữ |
| HEAD conditional, chưa đổi | HEAD + IMS | `304`, không body |
| HEAD chưa có IMS | HEAD | `200` HEAD, không body |
| POST/PUT có IMS | Method không phù hợp | Không sử dụng IMS để sinh 304 như GET |
| Resource không tồn tại | GET + IMS | `404`/appropriate status, không suy 304 |
| Chưa authorized | GET + IMS | Không vượt qua auth/authorization |
| DB metadata timeout | GET + IMS | Không dùng stale metadata để 304 trái hợp đồng |
| `304` qua CDN | Edge nhận 304 từ origin | Edge dùng lại body/headers theo HTTP caching rules |
| TTL cache metadata còn nhưng DB đã đổi | GET + IMS | Invalidation/version/bypass chặn false 304 |
| Spring response đã load body trước check | Conditional GET | Có thể giảm bytes nhưng không giảm body build cost |
| Version đổi giữa metadata và body | GET | Snapshot check/retry không ghép metadata v7 với body v8 |
| Caffeine/Redis failover | Conditional GET | Không che lỗi thành 304 sai |
| Nhiều instance khác cache states | GET lặp qua JVM A/B | Validator không mâu thuẫn vượt consistency budget |

### 21.1. Test sát độ chính xác một giây

```text
08:10:00.100 → v7, Last-Modified 08:10:00
08:10:00.900 → v8, Last-Modified 08:10:00
Client IMS = 08:10:00
```

Test phải chứng minh lựa chọn:

- Có ETag/sourceVersion khác ⇒ dùng ETag để trả `200` mới khi cần.
- Không có reliable validator ⇒ không kết luận `304`.
- Chỉ dùng timestamp không đổi ⇒ có khả năng **false not-modified**, phải nhận biết/khắc phục trước production nếu hợp đồng yêu cầu.

### 21.2. Test nhận dạng variant

```text
1. GET P42 với Accept-Language: vi → lưu body tiếng Việt + validator vi
2. GET P42 với Accept-Language: en → lưu body tiếng Anh + validator en
3. Thay đổi translation tiếng Việt
4. Conditional GET vi → phải nhận bản mới/được revalidate đúng
5. Conditional GET en → có thể 304 nếu bản en không thay đổi
```

Không chỉ kiểm tra khác body; còn cần `Vary: Accept-Language` và cache key scope đúng trên client/CDN lẫn Caffeine/Redis.

### 21.3. Test lỗi và concurrency

Chèn DB write giữa `metadata()` và `loadVersion()` bằng latches/barriers; xác minh body/version consistent hoặc trả lỗi có kiểm soát. Trong Redis outage, thử cache error handler, fallback giới hạn và không tự giả định timestamp cached là đúng. Không dùng `Thread.sleep` dài để “hy vọng bắt được race”.

## 22. Thực hành với cURL và endpoint test

Giả sử test server có endpoint `http://localhost:8080/api/catalog/products/P42`.

### 22.1. Lượt đầu tiên

```bash
curl -i \
  -H 'Accept-Language: vi' \
  http://localhost:8080/api/catalog/products/P42
```

Ghi lại `Last-Modified`/`ETag` nếu có và `Cache-Control`/`Vary`.

### 22.2. Yêu cầu conditional khi chỉ dùng IMS

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT' \
  http://localhost:8080/api/catalog/products/P42
```

Nếu thời điểm thực trong test metadata bằng mốc trên và endpoint không thay đổi representation, mong đợi `304` **không body**. Nếu metadata thực khác, đáp án có thể là `200`; không hardcode assertion dựa vào một timestamp không khớp nguồn.

### 22.3. Yêu cầu có cả ETag và IMS

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "product-P42-v7-vi"' \
  -H 'If-Modified-Since: Mon, 15 Jun 2026 08:10:00 GMT' \
  http://localhost:8080/api/catalog/products/P42
```

Nếu ETag hiện tại là `"product-P42-v8-vi"`, kỳ vọng `200` dù IMS trông bằng nhau. Test xác minh framework/controller không ưu tiên ngày sửa đổi sai thứ tự.

### 22.4. Không dùng `-I` để thay GET khi muốn đo body

Trong cURL, `-I` tạo HEAD request. HEAD không có body **ngay cả khi là 200**. Muốn kiểm tra `304` trong conditional **GET**, dùng `curl -i -H ...` như ví dụ. Đừng kết luận status `304` chỉ vì output không có JSON khi đã dùng HEAD.

### 22.5. Quan sát ba lớp metrics

Ghi trước/sau thử nghiệm:

- `status=200/304` tại origin và ở client nếu có proxy.
- Bytes response body và compression ratio.
- Số lần `metadata` và `loadVersion` chạy.
- DB/Redis/Caffeine lookup counters.
- API p95/p99, source QPS, Redis errors và cache invalidation delay.

Nếu `304` xuất hiện nhiều mà DB metadata QPS không giảm, bài test vẫn đạt mục tiêu **tiết kiệm bytes**, nhưng chưa đạt mục tiêu **giảm đọc nguồn**. Hai tối ưu cần được báo cáo riêng.

## 23. Những sai lầm thường gặp

**Sai lầm 1: “`Last-Modified` là TTL.”** Nó là thời điểm thay đổi representation; freshness được điều khiển bởi `Cache-Control` và HTTP caching rules.

**Sai lầm 2: “`If-Modified-Since` do server gửi.”** Server gửi `Last-Modified`; client gửi IMS.

**Sai lầm 3: “`304` chứa JSON rỗng.”** `304` không có response body; cache/client dùng representation đã lưu.

**Sai lầm 4: “`304` chứng minh không hề có request tới origin.”** Revalidation có thể gọi origin; fresh hit mới có thể tránh origin hoàn toàn.

**Sai lầm 5: “`Last-Modified = Instant.now()` cho mọi response.”** Validator thay đổi dù content không đổi, làm mất lợi ích và tính ổn định.

**Sai lầm 6: “HTTP-date giữ millisecond nên mọi update đều phát hiện.”** Độ chính xác được biểu diễn theo giây; nhiều update cùng giây có thể gây false 304.

**Sai lầm 7: “Chỉ dùng `product.updatedAt` là đủ cho JSON ghép nhiều bảng.”** Giá, bản dịch, danh mục hoặc policy có thể thay đổi response.

**Sai lầm 8: “Có cả INM và IMS thì cứ so IMS trước.”** Phải ưu tiên `If-None-Match` theo HTTP precondition semantics.

**Sai lầm 9: “`Vary` không quan trọng khi URL giữ nguyên.”** Locale/encoding và những yếu tố chọn representation có thể tạo body khác nhau.

**Sai lầm 10: “Thêm `Vary: Authorization` rồi có thể cache response cá nhân dưới dạng public.”** Vary không phải ACL; cần privacy/caching directives đúng.

**Sai lầm 11: “Không có quyền nhưng request IMS bằng timestamp cũ thì trả 304.”** Authorization phải được kiểm tra cho selected representation.

**Sai lầm 12: “Metadata trong Caffeine còn TTL thì chắc nguồn chưa đổi.”** L1 có thể stale sau DB commit từ instance khác.

**Sai lầm 13: “`@Cacheable` tự xử lý HTTP `304`.”** Spring Cache là abstraction key/value; HTTP conditional handling cần web layer/protocol support.

**Sai lầm 14: “`ResponseEntity.lastModified` chắc chắn tránh DB load.”** Nếu body được tính trước, 304 chỉ có thể tránh truyền body.

**Sai lầm 15: “Evict trước commit chắc chắn làm dữ liệu mới xuất hiện.”** Loader khác có thể điền lại bản DB cũ trước commit.

**Sai lầm 16: “Sau commit invalidate Redis là đủ cho mọi Caffeine L1.”** Các JVM giữ L1 độc lập; cần event/version/TTL theo hợp đồng.

**Sai lầm 17: “Khi DB timeout, cứ 304 để client dùng bản cũ.”** Không được khẳng định not-modified nếu không có bằng chứng và chính sách thích hợp; lỗi nguồn phải được xử lý tường minh.

**Sai lầm 18: “HEAD không có body chứng tỏ server trả 304.”** HEAD 200 cũng không có body; phải xem status/headers.

**Sai lầm 19: “304 rate cao chứng minh cache đúng.”** Cần kiểm tra false-not-modified, freshness, scope quyền và origin QPS.

**Sai lầm 20: “Cache-Control no-cache nghĩa tuyệt đối không lưu.”** `no-cache` cho phép lưu nhưng yêu cầu revalidate; `no-store` mới là chỉ thị không lưu.

**Sai lầm 21: “ETag đơn giản cứ bằng ID sản phẩm là đủ.”** Validator phải đổi khi selected representation đổi và xử lý variant đúng.

**Sai lầm 22: “Nếu client đưa IMS rất xa trong tương lai, chỉ cần trả 304.”** Đầu vào không tự chứng minh dữ liệu chưa đổi, không thay thế authentication/protocol validation.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Vai trò khác nhau của `Last-Modified` và `If-Modified-Since` là gì?

*Gợi ý:* Một trường response cung cấp mốc sửa, một trường request hỏi liệu representation mới hơn mốc đó không.

**Câu 2.** Tại sao `Cache-Control: max-age=30` và `Last-Modified` có thể xuất hiện cùng nhau?

*Gợi ý:* Freshness trong 30 giây và validator để revalidate khi cần.

**Câu 3.** Nếu lastModified 08:10:00 và IMS 08:10:00, response GET thường là gì nếu không có ETag/điều kiện khác?

*Gợi ý:* `304 Not Modified`, không body.

**Câu 4.** Nếu lastModified 08:10:01 và IMS 08:10:00, response là gì?

*Gợi ý:* `200` với representation mới.

**Câu 5.** Vì sao hai updates ở 08:10:00.100 và 08:10:00.900 khó phân biệt chỉ bằng Last-Modified?

*Gợi ý:* HTTP-date biểu diễn giây, không có millisecond.

**Câu 6.** Khi request có cả `If-None-Match` và `If-Modified-Since`, trường nào được ưu tiên?

*Gợi ý:* `If-None-Match`; IMS bị bỏ qua trong đánh giá điều kiện.

**Câu 7.** Nếu `product.updatedAt` không đổi nhưng `price.updatedAt` đổi, có thể dùng product.updatedAt làm Last-Modified cho response JSON chứa price không?

*Gợi ý:* Không đáng tin; validator phải bao gồm các dependency của representation.

**Câu 8.** Vì sao `Vary: Accept-Language` quan trọng với sản phẩm có bản dịch?

*Gợi ý:* Vi/en là các selected representations khác nhau.

**Câu 9.** Có nên trả `304` cho caller chưa được xác thực nếu timestamp trùng?

*Gợi ý:* Không; auth và scope quyền vẫn cần thực hiện.

**Câu 10.** Vì sao origin trả `304` không đồng nghĩa tiết kiệm một DB query?

*Gợi ý:* Server vẫn có thể đọc metadata để xác minh sửa đổi.

**Câu 11.** Trong Spring MVC, vì sao `WebRequest.checkNotModified(...)` trước khi tải body có thể hữu ích?

*Gợi ý:* Có thể trả 304 mà không gọi loader/serializer body.

**Câu 12.** Nếu metadata và body được đọc hai lần không đồng bộ, race nào có thể xảy ra?

*Gợi ý:* Metadata v7 nhưng body v8, hoặc trả 304 từ metadata stale.

**Câu 13.** Caffeine metadata cache có TTL 5 giây; điều đó có bảo đảm không trả 304 sai sau DB write không?

*Gợi ý:* Không; có thể stale đến khi invalidation/version check.

**Câu 14.** `304` có nên kèm body `{}` không? Vì sao?

*Gợi ý:* Không; 304 không có message body.

**Câu 15.** `Cache-Control: no-cache` và `no-store` khác nhau thế nào?

*Gợi ý:* Lưu rồi buộc revalidate vs không lưu.

**Câu 16.** Vì sao `@Cacheable` không tự tạo conditional GET/304?

*Gợi ý:* Nó là abstraction backend key/value, không phải HTTP validator protocol.

**Câu 17.** Một CDN nhận `304` từ origin có thể trả gì cho browser?

*Gợi ý:* Có thể dùng body đã lưu để trả representation theo request/cache semantics, không bắt buộc browser nhìn thấy 304.

**Câu 18.** Nếu nhiều browsers revalidate cùng hot key, Last-Modified có tự chống cache stampede ở origin không?

*Gợi ý:* Không; nhiều requests vẫn có thể đồng thời đọc metadata.

**Câu 19.** Với API có giá nhạy cảm, nên làm gì khi không xác định được version/lastModified đáng tin?

*Gợi ý:* Không trả 304 theo suy đoán; kiểm tra nguồn có thẩm quyền hoặc trả lỗi/bypass phù hợp.

**Câu 20.** Ba chỉ số quan trọng để đánh giá revalidation ngoài `304 rate` là gì?

*Gợi ý:* Bytes saved, origin metadata/body QPS, p95/p99 và stale/false-304 rate.

## Ghi nhớ

**`Last-Modified` là thời điểm sửa gần nhất của representation do server gửi; `If-Modified-Since` là điều kiện client gửi để xin xác thực lại bản sao.** Với GET/HEAD hợp lệ, khi representation **không mới hơn** thời điểm client đã biết, origin có thể trả **`304 Not Modified` không body**; khi đã đổi, trả **`200` với representation mới**. `Cache-Control` quyết định freshness, còn conditional request giúp tránh tải lại body sau khi cần revalidation. Nếu có `If-None-Match`, phải **ưu tiên ETag và bỏ qua IMS** trong đánh giá điều kiện.

**Độ chính xác của HTTP-date chỉ tới giây**, vì vậy `Last-Modified` có thể bỏ sót nhiều updates trong cùng một giây; với dữ liệu có version/variant phức tạp, dùng ETag/version hoặc trả full response khi không chắc. `Vary`, authorization và selected representation phải đúng; `304` không phải cách che lỗi nguồn. Trong **DATA_CACHING**, Caffeine/Redis có thể tăng tốc metadata/body nhưng TTL local **không tự chứng minh nguồn chưa đổi**. Hãy kiểm thử Spring conditional GET/HEAD, invalidation sau DB commit, sourceVersion, CDN/browser behavior, **bytes saved, origin QPS, p95/p99 và false-not-modified** để giảm tải và độ trễ **mà không giữ bản sao sai**.
