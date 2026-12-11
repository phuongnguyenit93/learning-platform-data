# ETag, Last-Modified và conditional GET

Một dịch vụ tích hợp gọi API đối tác để đồng bộ danh mục sản phẩm mỗi 30 giây. Bình thường representation JSON dài 2 MiB nhưng chỉ thay đổi vài lần trong ngày. Nếu client luôn gửi GET đầy đủ, cả hai bên lãng phí băng thông, CPU, bộ nhớ và connection time. Ngược lại, nếu client lưu response vào cache mà không kiểm tra lại, dữ liệu cũ có thể được sử dụng sau khi giá hoặc trạng thái hàng tồn kho đã thay đổi.

HTTP có sẵn cơ chế **conditional GET**: lưu một representation cùng validator như `ETag` hoặc `Last-Modified`, sau đó gửi `If-None-Match` hoặc `If-Modified-Since`. Nếu bản được chọn vẫn phù hợp với validator, server có thể trả **`304 Not Modified` không mang representation body**; client tiếp tục dùng body đã lưu, đồng thời cập nhật metadata theo quy tắc cache. Nếu bản đã đổi, server trả `200 OK` với representation mới.

Bài thuộc chương **Cookie và cache** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, nơi chúng ta xây dựng HTTP client tin cậy với URI, header, phương thức, response, xác thực, timeout, retry, connection pooling và kiểm thử mạng bất thường. Trọng tâm ở đây không phải tạo bộ nhớ đệm chung cho mọi request: ta cần **đảm bảo cache đúng resource, đúng representation variant và đúng principal/tài khoản**, rồi dùng conditional GET để giảm truyền tải mà không đánh đổi tính đúng đắn.

> **Nguyên tắc:** `304` là tín hiệu **tái sử dụng một stored response đã phù hợp với request hiện tại**, không phải dữ liệu JSON rỗng hay một thành công có body mới. Nếu không tìm được stored representation hợp lệ, client không được tự dựng nội dung từ `304`; phải lấy lại một response đầy đủ hoặc báo cache inconsistency.

Các hostname `*.example`, ETag, ngày tháng và hạn mức bên dưới là ví dụ. Chính sách cache cần được phê duyệt cho từng endpoint, nhất là khi dùng Authorization, cookies hoặc trả dữ liệu theo tenant.

## 1. Bài toán: tiết kiệm dữ liệu nhưng không trộn phiên bản

Xét API:

```http
GET /v1/catalog/products?page=1 HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Authorization: Bearer <access-token>
```

Server trả lần đầu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "products-page1-v17"
Last-Modified: Thu, 10 Dec 2026 08:00:00 GMT
Vary: Accept-Encoding

{"items":[{"sku":"SKU-1","price":129000}]}
```

Client lưu body, validator và metadata. Sau khi response hết fresh theo policy, client kiểm tra:

```http
GET /v1/catalog/products?page=1 HTTP/1.1
Host: catalog.partner.example
Accept: application/json
If-None-Match: "products-page1-v17"
Authorization: Bearer <access-token>
```

Nếu bản hiện tại chưa thay đổi:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 11 Dec 2026 08:02:00 GMT
ETag: "products-page1-v17"
Cache-Control: private, max-age=60
Vary: Accept-Encoding
```

Client lấy **body đã lưu** cho chính URL, tenant và representation variant đó, rồi cập nhật metadata/cache lifetime theo những trường hợp RFC 9111 cho phép. Trên lần kiểm tra tiếp theo, nếu server đã đổi danh mục:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "products-page1-v18"
Cache-Control: private, max-age=60

{"items":[{"sku":"SKU-1","price":134000}]}
```

Client thay thế bản v17 bằng v18 sau khi đọc/kiểm tra response mới đúng giới hạn. Không append body mới vào body cũ, không giữ ETag cũ với nội dung mới và không trả dữ liệu của tenant khác chỉ vì URL trùng.

### Ba câu hỏi khác nhau

1. **Bản nào?** Request nào đã chọn representation này: URI, query, method, `Vary` và identity/account?
2. **Còn fresh không?** Cache policy cho phép dùng bản lưu mà không cần kiểm tra mạng trong bao lâu?
3. **Có thay đổi không?** Khi phải revalidate, validator `ETag`/`Last-Modified` giúp server trả 304 hay 200.

**Validator không đồng nghĩa freshness**: một response có ETag nhưng `Cache-Control: no-store` không được đem lưu chỉ vì có validator; một response còn fresh có thể được dùng không cần conditional GET nếu policy và semantics cho phép.

## 2. Mô hình representation, validator và cache entry

HTTP resource là một khái niệm xác định bởi target URI; server có thể tạo nhiều **selected representations** cho resource đó, ví dụ:

- JSON tiếng Việt hoặc tiếng Anh theo `Accept-Language`.
- JSON và CSV theo `Accept`.
- Dữ liệu đã mã hóa gzip so với identity theo `Accept-Encoding`.
- Danh mục khác nhau theo tenant, workspace, bearer token hoặc cookie phiên.
- Kết quả phân trang theo query string `?page=1&size=100`.

Một cache entry đáng tin cần lưu đủ **body + metadata + identity của representation**.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Method + canonical target URI | `GET https://catalog.partner.example/v1/products?page=1` | Xác định resource/request |
| Provider, environment, tenant/account và authorization scope | `partner-catalog/prod/t-42/account-A` | Không trộn dữ liệu qua trust boundary |
| Selection headers được `Vary` nêu | `Accept-Encoding: identity` | Phân biệt representation variants |
| Response status và body đã kiểm tra | `200` + JSON ≤2 MiB | Nội dung được phép tái sử dụng |
| `ETag` | `"v17"` hoặc `W/"v17"` | Validator của selected representation |
| `Last-Modified` | HTTP-date | Validator dựa trên thời gian sửa đổi |
| `Cache-Control`, `Date`, `Age`, `Expires` | Metadata thời gian/cache | Tính freshness và yêu cầu revalidation |
| Content type/encoding và policy revision | `application/json`, `identity` | Tránh parse/sử dụng sai định dạng |
| Thời điểm stored và kích thước | Observed metadata | LRU/TTL/quota; không phải validator |
| Integrity/validation result | Schema/hash nếu contract có | Chỉ publish entry sau khi đọc đầy đủ |

Sơ đồ logic:

```mermaid
flowchart TD
    A["GET requested"] --> B["Check identity/URI/Vary-aware cache key"]
    B --> C{"Usable stored representation?"}
    C -->|No| D["Unconditional GET"]
    C -->|Yes| E{"Still fresh and policy allows reuse?"}
    E -->|Yes| F["Return stored body"]
    E -->|No| G["Conditional GET using ETag or Last-Modified"]
    G --> H{"Status"}
    H -->|304| I["Update matching cache metadata; return stored body"]
    H -->|200| J["Validate body + headers; atomically replace entry"]
    H -->|Other| K["Error or explicitly permitted stale policy"]
    D --> J
```

Một HTTP cache đúng RFC 9111 phải xét **cả** request directives, response directives, Vary, Authorization và status eligibility. Các ví dụ Java phía dưới chủ đích triển khai **một application-level private cache cho một endpoint cụ thể**, không nhận là HTTP cache tổng quát đầy đủ RFC.

## 3. ETag là gì? Strong và weak validators khác nhau thế nào?

`ETag` là *entity tag* do origin server tạo để định danh một **selected representation**. Giá trị là opaque: client không được tự suy luận cấu trúc, không tự bỏ dấu nháy hoặc coi nó nhất thiết là SHA-256.

```http
ETag: "product-42-rev7"
```

```http
ETag: W/"catalog-rev7"
```

- **Strong ETag** không có tiền tố `W/`: dùng khi server muốn chứng minh representation data đủ tương đương ở mức byte theo quy tắc strong validator.
- **Weak ETag** có tiền tố `W/`: server nói hai representations có thể được coi là tương đương cho những ngữ cảnh như cache validation, dù bytes có thể khác.
- **Opaque tag** bên trong dấu nháy không nên bị client parse như timestamp, database ID hay checksum nếu contract không nói rõ.

### So sánh strong và weak theo RFC 9110

| ETag A | ETag B | Strong comparison | Weak comparison |
| --- | --- | --- | --- |
| `"x1"` | `"x1"` | Match | Match |
| `W/"x1"` | `"x1"` | Không match | Match |
| `W/"x1"` | `W/"x1"` | Không match | Match |
| `"x1"` | `"x2"` | Không match | Không match |

**`If-None-Match` sử dụng weak comparison**, kể cả khi client gửi strong ETag. Do đó weak ETag hoàn toàn có thể dùng cho conditional GET. Ngược lại, `If-Match` sử dụng strong comparison và `If-Range` không được gửi weak ETag; hai tình huống này cần tính chính xác cao hơn.

### Một ETag trên hai resources khác nhau không tạo quan hệ

Hai API có thể cùng trả `ETag: "7"` cho hai resources khác nhau. ETag **không có phạm vi toàn cầu** và không thể dùng làm khóa cache duy nhất. Ngay cả trên cùng endpoint, hai tenant có thể nhận cùng chuỗi validator nhưng bodies khác nhau.

Không được làm:

```java
// Sai: ETag là opaque validator, không phải cache key toàn cục.
Map<String, byte[]> cacheByEtag = new ConcurrentHashMap<>();
```

Chọn cache key bằng resource URI + representation variant + security context trước; ETag chỉ là metadata dùng để **revalidate entry tương ứng**.

### ETag và checksum khác nhau

Một provider có thể dùng hash nội dung làm ETag, nhưng API không bảo đảm như vậy. Đặc biệt với object storage và multipart uploads, ETag có thể không phải MD5 hoặc SHA-256 thuần. Nếu cần kiểm tra file/report không bị corrupt, phải dùng digest/signature theo contract, không chuyển ETag thành "expected checksum" khi chưa được cam kết.

## 4. Last-Modified và If-Modified-Since: sức mạnh và giới hạn

`Last-Modified` chứa thời điểm server xác định selected representation được thay đổi lần cuối, theo cú pháp **HTTP-date**, ví dụ:

```http
Last-Modified: Thu, 10 Dec 2026 08:00:00 GMT
```

Khi không có ETag, client có thể gửi:

```http
GET /v1/catalog/products?page=1 HTTP/1.1
Host: catalog.partner.example
If-Modified-Since: Thu, 10 Dec 2026 08:00:00 GMT
```

Nếu selected representation không mới hơn mốc đã nêu và precondition được áp dụng, server có thể trả `304 Not Modified` thay cho 200 với body. Nếu server đổi sau mốc, trả 200 cùng representation mới.

### Các bất lợi của validator theo thời gian

1. **Độ phân giải giây**: representation có thể đổi hai lần trong một giây, nhưng Last-Modified không thể biểu diễn phần giây → nguy cơ nhận 304 dù bytes khác nếu server dùng timestamp sai.
2. **Clock skew**: đồng hồ origin, cache hoặc CDN có thể lệch; metadata tương lai không có nghĩa resource bất biến.
3. **Deploy/restore**: timestamp có thể không tăng đơn điệu nếu dữ liệu được khôi phục từ backup hoặc backend tái triển khai.
4. **Nhiều phiên bản cùng mốc**: batch exports có thể tái tạo file trong cùng giây.
5. **Khác representation variants**: một timestamp có thể không đủ phân biệt gzip, ngôn ngữ hoặc quyền truy cập.
6. **API chưa chắc cung cấp Last-Modified**: không tự tạo header từ giờ hệ thống rồi cho là validator của server.

HTTP-date có cú pháp được chuẩn hóa, thông dụng là IMF-fixdate (GMT). Đừng dùng string so sánh từ vựng như `"Thu" > "Fri"`; nếu cần parse, dùng bộ parser chuẩn của framework hoặc `DateTimeFormatter.RFC_1123_DATE_TIME` với kiểm tra hợp lệ.

### Không tự suy ra strong validator từ Last-Modified

RFC 9110 cho phép Last-Modified đôi khi hoạt động như strong validator nếu đáp ứng tiêu chí cụ thể; không mặc định **mọi timestamp** đủ mạnh. Với conditional GET đọc danh mục thông thường, dùng If-Modified-Since là cơ chế tiết kiệm dữ liệu hợp lệ; với **resume file bằng byte ranges** cần strong validator hơn, thường là strong ETag.

## 5. Conditional GET có thể trả 200 hoặc 304, không phải "304 là JSON rỗng"

Trường hợp ưu tiên ETag:

```http
GET /v1/products/42 HTTP/1.1
Host: catalog.partner.example
If-None-Match: "product-42-v3"
Accept: application/json
```

Kết quả:

| Tình huống | Response | Client phải làm gì? |
| --- | --- | --- |
| Representation còn phù hợp với validator | `304 Not Modified`, không có body | Dùng **stored body** đúng key; cập nhật metadata |
| Representation đã đổi | `200 OK` + body mới + ETag mới | Validate, lưu/thay entry nguyên tử rồi trả body mới |
| Cache entry đã bị evict nhưng vẫn gửi validator cũ | Có thể nhận 304 | Không có body để dùng; refetch unconditional hoặc báo lỗi |
| Resource bị xóa | `404` hoặc `410` theo contract | Không biến thành 304; invalidate/cập nhật cache thích hợp |
| Lỗi server/gateway | `500/502/503/504` | Xử lý lỗi, stale chỉ khi được policy cho phép |
| API không hỗ trợ conditional headers | Có thể luôn 200 | Vẫn nhận body bình thường, không mặc định lỗi |
| Redirect sang host khác | 3xx | Không tự chuyển Authorization/cache metadata tới host lạ |

### 304 không phải 204

- `204 No Content` là kết quả của method, không mang representation body và không bảo "bản đã lưu vẫn đúng".
- `304 Not Modified` là kết quả đánh giá conditional GET/HEAD, cho biết client/cache có thể sử dụng stored representation phù hợp.
- `304` không phải một `200` có `Content-Length: 0` rồi parse thành `List.of()` hay `null`.
- Nếu client gọi `retrieve().body(Foo.class)` và nhận `304` mà không quản lý cache, có thể trả về `null` hoặc thiếu body tùy API; **đừng coi đó là Foo mới**.

### Response 304 có metadata quan trọng

Theo RFC 9110/9111, 304 có thể cung cấp `Date`, `ETag`, `Cache-Control`, `Expires`, `Vary` và những field dùng cập nhật stored response. Một cache phải hợp nhất metadata vào stored entries **đúng quy tắc**, không lấy toàn bộ headers cũ bất biến mãi. Ví dụ server đổi max-age trong 304, cache cần cập nhật freshness policy thay vì tiếp tục TTL cũ.

**Không được** dùng body của entry A với headers/validator của entry B. Việc chọn stored entries phù hợp để cập nhật có các quy tắc RFC 9111; implementation application-level nên chọn cách đơn giản, nghiêm ngặt: chỉ cập nhật đúng entry đã gửi validator và có representation key khớp.

### HTTP HEAD và 304

`If-None-Match` có thể áp dụng cho `HEAD`; server có thể trả 304 khi precondition không thỏa theo semantics của GET/HEAD. HEAD không chuyển body dù trả 200, nên không thể dùng HEAD làm nguồn nội dung JSON khi chưa lưu được representation. Nếu chỉ muốn biết metadata trước download, cần cẩn thận race giữa HEAD và GET; dùng conditional header trên **GET thực** để ràng buộc version khi đọc dữ liệu.


## 6. Ưu tiên precondition: `If-None-Match` so với `If-Modified-Since`

Khi origin gửi cả ETag và Last-Modified, client nên ưu tiên ETag. Một số cache gửi cả hai để tương thích với intermediaries cũ:

```http
GET /v1/catalog/products HTTP/1.1
If-None-Match: "cat-v9"
If-Modified-Since: Thu, 10 Dec 2026 08:00:00 GMT
```

**RFC 9110 quy định recipient phải bỏ qua `If-Modified-Since` nếu có `If-None-Match`.** Nếu tag đã đổi nhưng Last-Modified vẫn cùng giây, server không được trả 304 chỉ vì timestamp khớp.

| Request | Representation hiện tại | Kết quả khi các điều kiện được áp dụng |
| --- | --- | --- |
| `If-None-Match: "a"` | Strong ETag `"a"` | 304 với GET/HEAD |
| `If-None-Match: W/"a"` | Strong ETag `"a"` | 304 do weak comparison |
| `If-None-Match: "a"` | ETag `"b"` | 200 và body mới |
| Chỉ `If-Modified-Since: t` | Last-Modified ≤ t | Thường 304 |
| Chỉ `If-Modified-Since: t` | Last-Modified > t | 200 |
| Cả hai, ETag không match nhưng date match | ETag đổi | 200, bỏ qua If-Modified-Since |
| `If-None-Match: *` | Resource tồn tại | 304 với GET/HEAD, hoặc 412 với các method khác nếu precondition được đánh giá |

Preconditions không nhất thiết được đánh giá khi response bình thường là một lỗi khác (401, 404, v.v.). Một request bị từ chối authorization không thể biến thành cache hit chỉ bởi validator. `If-None-Match: *` còn được dùng cho các method ghi để ngăn tạo trùng tài nguyên; đó là use case khác conditional GET và không làm `POST` tự idempotent.

### Đừng nhầm `If-Range` và `If-None-Match`

`If-None-Match` được dùng để tránh chuyển representation **toàn bộ** khi cache đã đúng; `If-Range` ràng buộc **partial download** khi request có `Range`. `If-Range` không chấp nhận weak ETag; khi validator không khớp server thường bỏ Range và trả 200 full. Với việc chỉ cập nhật danh mục JSON, dùng `If-None-Match`, không cần Range.

## 7. Freshness và validation: `Cache-Control`, `Expires`, `Date` và `Age`

Cache dùng **freshness** để xác định khi nào được dùng lại stored response mà không cần mạng, và dùng **validation** khi phải kiểm tra với server.

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 09:00:00 GMT
Cache-Control: private, max-age=60
ETag: "catalog-v9"
```

Một private cache có thể dùng bản này trong thời gian fresh hợp lệ theo RFC. Khi stale, client gửi `If-None-Match: "catalog-v9"` để lấy 304 hoặc 200.

| Directive | Ý nghĩa | Sai lầm cần tránh |
| --- | --- | --- |
| `max-age=60` | Freshness lifetime 60 giây theo age calculation | Lấy 60 giây từ thời điểm đọc lần cuối bất kể Date/Age |
| `no-cache` | Có thể lưu, nhưng phải revalidate thành công **trước mỗi lần reuse** | Nhầm với no-store |
| `no-store` | Không được lưu response/request theo directive | Vẫn lưu body trong Redis |
| `private` | Shared cache không lưu whole response, private cache có thể lưu | Coi private là mã hóa |
| `public` | Nới điều kiện cho shared caching khi thỏa các yêu cầu khác | Áp cho dữ liệu nhạy cảm/user-specific |
| `must-revalidate` | Khi stale, không tái sử dụng nếu chưa validate hợp lệ | Dùng stale vô điều kiện lúc outage |
| `s-maxage` | Freshness policy cho shared cache | Áp như TTL riêng cho private cache |
| `Expires` | Metadata hết fresh nếu không bị directive ưu tiên ghi đè | Coi là Last-Modified |
| `Age` | Ước lượng thời gian response đã tồn tại trong cache/proxy | Quên Age dẫn đến kéo dài TTL |

RFC 9111 định nghĩa current_age và freshness_lifetime dựa trên `Date`, `Age`, delay và các trường hợp không có explicit freshness. Một application cache đơn giản không nên tự xưng compliant nếu chỉ có `Instant.now().plusSeconds(maxAge)`. Có thể dùng **policy bảo thủ**: luôn revalidate khi có stored validator và request cần freshness, hoặc dùng caching library có hỗ trợ HTTP semantics đầy đủ.

### 304 có thể cập nhật cache metadata

Lần đầu:

```http
HTTP/1.1 200 OK
ETag: "v9"
Cache-Control: private, max-age=30
Date: Fri, 11 Dec 2026 09:00:00 GMT
```

Lần kiểm tra tiếp theo:

```http
HTTP/1.1 304 Not Modified
ETag: "v9"
Cache-Control: private, max-age=120
Date: Fri, 11 Dec 2026 09:00:40 GMT
```

Cache giữ body v9 nhưng cập nhật headers được phép từ 304, và freshness mới có thể đổi. Không thay stored body bằng rỗng hoặc giữ TTL cũ mà bỏ qua metadata mới. Theo RFC 9111, cách xác định stored entries được cập nhật bởi 304 còn phụ thuộc validators và việc match representation, **không** được cập nhật mọi entries cùng URI một cách mù quáng.

### Khi origin lỗi có được dùng stale?

Không mặc định. Một số policy/extension hỗ trợ stale fallback (ví dụ `stale-if-error` theo RFC 5861) trong phạm vi cụ thể. Với nghiệp vụ cần tính nhất quán cao như số dư, tồn kho để xuất kho hoặc thanh toán, stale data có thể gây thiệt hại. Nếu cho phép fallback, phải có giới hạn tuổi stale, lỗi được phép, phản hồi có nhãn stale và metrics; không vi phạm các directives bảo mật/`must-revalidate`.

## 8. `Vary`: cùng URL chưa chắc cùng representation

`Vary` nêu các request headers ảnh hưởng đến việc chọn representation. Ví dụ:

```http
GET /v1/products/42 HTTP/1.1
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
```

Server:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding
ETag: "p42-vi-json-gzip-v7"
```

Client đổi sang `Accept-Language: en` thì cache không được dùng body tiếng Việt ngay cả khi URI trùng.

| Dimension | Ví dụ phân biệt |
| --- | --- |
| Target URI | `/products?page=1` khác `/products?page=2` |
| `Accept` | JSON khác CSV |
| `Accept-Language` | Tiếng Việt khác tiếng Anh |
| `Accept-Encoding` | gzip khác identity representation |
| API version header | Schema v1 khác v2 |
| Account/tenant/grant | Dữ liệu công ty A khác B, bất kể Vary thiếu hoặc sai |

`Vary: *` có nghĩa cache không thể khẳng định request sau chọn cùng representation chỉ bằng matching request headers, vì vậy không được reuse entry theo matching rules thông thường.

**Content coding và validator:** strong ETag của gzip bytes và identity bytes không tự hoán đổi được. Khi HTTP transport tự giải nén, code cần biết nó đang cache **representation bytes đã nén** hay **decoded object/body**. Không tự tính ETag từ decoded body rồi gửi nó tới origin nếu API không định nghĩa validator đó.

Ngay cả khi origin khai báo `Vary: Authorization` hay `Vary: Cookie`, ứng dụng vẫn nên phân vùng cache theo danh tính bảo mật riêng, không tin rằng Vary có thể thay thế kiểm tra ủy quyền.

## 9. Authorization, cookie và nguy cơ cache lẫn dữ liệu

Một gateway gọi `GET /v1/profile` cho hai tài khoản:

```http
GET /v1/profile HTTP/1.1
Authorization: Bearer <token-account-A>
```

```http
GET /v1/profile HTTP/1.1
Authorization: Bearer <token-account-B>
```

Nếu cache key chỉ là `GET:/v1/profile`, account B có thể nhận dữ liệu A mà không phát sinh lỗi HTTP. **Việc cache response chính xác về mặt ETag không cứu được sai sót cache-key security context.**

### Shared cache và private cache khác nhau

RFC 9111 hạn chế **shared caches**: response cho request có `Authorization` không được reuse trừ khi response chứa chỉ thị thích hợp cho shared caching (ví dụ `public`, `s-maxage` hoặc `must-revalidate`) và các điều kiện khác đều thỏa. Với dữ liệu nhạy cảm, ứng dụng nên chủ động đặt/cache theo policy nghiêm hơn.

| Dữ liệu | Policy gợi ý |
| --- | --- |
| Danh mục công khai không cá nhân hóa | Public cache nếu origin policy cho phép |
| Resource của một tenant/account | Private cache phân vùng hoặc no-store |
| Số dư, lệnh thanh toán, credential/token | Thường no-store theo chính sách bảo mật |
| Profile/session data kèm cookie | Không cache shared; private nếu được phê duyệt và có identity isolation |
| Response lỗi HTML của proxy | Không tự coi là bản representation hợp lệ để cache |

`Cache-Control: private` **không mã hóa** entry trong Redis/heap; dữ liệu riêng tư vẫn cần ACL, encryption, retention và xóa khi revoke/consent thay đổi.

### Cookie jar khác response cache

- Cookie jar giữ `Set-Cookie` rồi gắn `Cookie` phù hợp domain/path/security policy.
- HTTP cache lưu representation, validators, freshness metadata.
- Session cookie là credential; không dùng cookie jar chung cho nhiều người dùng/tenants nếu không có partitioning.
- Header `Set-Cookie` tự nó không luôn cấm caching theo HTTP semantics; vẫn phải xét `Cache-Control`/privacy.
- Trong service-to-service dùng OAuth bearer, có thể không cần tự lưu cookies nếu provider không yêu cầu.

**Kiểm tra authorization nội bộ phải xảy ra trước cache hit.** Khi user/account mất quyền, đừng phục vụ body cũ chỉ vì ETag chưa đổi. Invalidate entry liên quan và ngừng dùng token/cookie bị revoke.

## 10. Cấu trúc cache key và entry phù hợp với outbound client

```java
record CacheKey(
        String environment,
        String provider,
        String tenantId,
        String externalAccountId,
        String principalOrGrantId,
        java.net.URI canonicalUri,
        String method,
        String accept,
        String acceptLanguage,
        String acceptEncoding,
        String apiVersion) {}

record CachedBody(
        byte[] body,
        String contentType,
        String etag,
        String lastModified,
        String cacheControl,
        java.time.Instant storedAt) {

    CachedBody {
        body = body.clone(); // Không giữ mảng do caller còn có thể sửa.
    }

    @Override
    public byte[] body() {
        return body.clone();
    }
}
```

Đây là **mô hình application-private cache đơn giản**, không phải một HTTP cache engine đầy đủ RFC 9111. Caching tổng quát còn cần status, `Date`, `Age`, `Expires`, `Vary` và response directives để tính freshness và chọn entry chính xác. Không đặt raw bearer token/cookie vào key (rò rỉ logs/metrics); dùng identity/authorization context ID đã được xác minh.

Trước khi lưu entry:

1. Caller được phép sử dụng provider/account, và cache partition đúng tenant/grant.
2. Request/response thỏa `Cache-Control`, method/status eligibility, `Vary` và policy bảo mật.
3. Body đã đọc đủ, đúng Content-Type, nằm trong byte cap và parse/schema validation thành công.
4. Response không có no-store và không chứa dữ liệu cấm lưu theo compliance.
5. ETag/Last-Modified được giữ **nguyên cú pháp** cho chính selected representation.
6. Entry được publish **atomically**, không lộ body mới chỉ ghi một nửa.
7. Có quota memory/disk, TTL, eviction và xóa khi account revoke.
8. Trên 304, chỉ update metadata của matching entry; không lưu một body rỗng làm bản mới.

### Single-flight khi nhiều callers cùng thấy stale

Nhiều threads có thể đồng thời nhìn thấy entry hết hạn và gửi cùng một conditional GET. Thiết kế single-flight theo **cache key** để một request revalidate, những request khác chờ có timeout. Nếu lưu cache phân tán, cần compare-and-swap/fencing theo generation để response cũ trả về chậm không ghi đè phiên bản mới.

Không cache exceptions hay response 503 vào cùng "body slot" với representation 200. Error caching nếu có cần policy, status và thời gian riêng.


## 11. JDK `HttpClient`: conditional GET với cache riêng và giới hạn body

Java `HttpClient` cung cấp API HTTP, TLS, timeout và connection management; **nó không tự động cung cấp một HTTP response cache tổng quát như browser**. Để dùng `ETag`, ứng dụng cần lưu body/metadata và tự quyết định lúc nào gửi conditional GET, hoặc cấu hình một caching layer có semantics phù hợp.

Ví dụ sau minh họa **một cache riêng cho một endpoint JSON cố định và một approved account duy nhất**. Nó chủ động revalidate mỗi lần gọi, không tự tính fresh lifetime; cấu trúc `synchronized` tránh việc nhiều threads trong cùng instance đồng thời thay entry. Production nhiều instances cần single-flight/distributed CAS nếu dùng shared cache.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Arrays;
import java.util.Locale;

final class JdkConditionalCatalogClient {
    private static final int MAX_JSON_BYTES = 2 * 1024 * 1024;

    private final HttpClient http;
    private final URI approvedUri;
    private Snapshot cache;

    record Snapshot(
            byte[] body, String etag, String lastModified,
            String cacheControl) {
        Snapshot {
            body = body.clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    JdkConditionalCatalogClient(HttpClient http, URI approvedUri) {
        if (!"https".equalsIgnoreCase(approvedUri.getScheme())
                || !"catalog.partner.example".equalsIgnoreCase(
                        approvedUri.getHost())) {
            throw new IllegalArgumentException("Unapproved catalog origin");
        }
        this.http = http;
        this.approvedUri = approvedUri;
    }

    synchronized byte[] fetch() throws IOException, InterruptedException {
        Snapshot previous = cache;

        HttpRequest.Builder builder = HttpRequest.newBuilder(approvedUri)
                .GET()
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(5));

        if (previous != null) {
            if (previous.etag() != null) {
                builder.header("If-None-Match", previous.etag());
            } else if (previous.lastModified() != null) {
                builder.header("If-Modified-Since",
                        previous.lastModified());
            }
        }

        HttpResponse<InputStream> response = http.send(
                builder.build(), HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream input = response.body()) {
            int status = response.statusCode();
            String newCacheControl = response.headers()
                    .firstValue("Cache-Control").orElse("");

            if (status == 304) {
                if (previous == null) {
                    throw new IOException(
                            "304 without a matching stored representation");
                }
                String echoedTag = response.headers()
                        .firstValue("ETag").orElse(null);
                if (echoedTag != null && previous.etag() != null
                        && !echoedTag.equals(previous.etag())) {
                    throw new IOException("304 validator mismatch");
                }
                if (containsDirective(newCacheControl, "no-store")) {
                    cache = null;
                    throw new IOException(
                            "304 forbids continued response storage");
                }
                // Chỉ minh họa cập nhật Cache-Control nếu 304 có field.
                String updatedControl = newCacheControl.isEmpty()
                        ? previous.cacheControl() : newCacheControl;
                cache = new Snapshot(previous.body(),
                        previous.etag(), previous.lastModified(),
                        updatedControl);
                return previous.body();
            }

            if (status != 200) {
                throw new IOException(
                        "Unexpected upstream status: " + status);
            }

            String type = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!type.toLowerCase(Locale.ROOT)
                    .startsWith("application/json")) {
                throw new IOException("Expected JSON representation");
            }
            String encoding = response.headers()
                    .firstValue("Content-Encoding").orElse("identity");
            if (!"identity".equalsIgnoreCase(encoding)) {
                throw new IOException("Unexpected content coding");
            }

            byte[] bytes = readAtMost(input, MAX_JSON_BYTES);
            String etag = response.headers()
                    .firstValue("ETag").orElse(null);
            String modified = response.headers()
                    .firstValue("Last-Modified").orElse(null);

            if (containsDirective(newCacheControl, "no-store")) {
                cache = null;
            } else {
                cache = new Snapshot(
                        bytes, etag, modified, newCacheControl);
            }
            return bytes;
        }
    }

    private static byte[] readAtMost(InputStream stream, int maximum)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] chunk = new byte[8192];
        int count;
        while ((count = stream.read(chunk)) != -1) {
            if (count > maximum - output.size()) {
                throw new IOException("Upstream JSON exceeds byte cap");
            }
            output.write(chunk, 0, count);
        }
        return output.toByteArray();
    }

    private static boolean containsDirective(
            String value, String directive) {
        return Arrays.stream(value.split(","))
                .map(String::trim)
                .anyMatch(item -> item.equalsIgnoreCase(directive));
    }
}
```

Ví dụ tạo HTTP transport một lần, tắt automatic redirects để tránh chuyển Authorization sang host ngoài allowlist:

```java
HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

var catalog = new JdkConditionalCatalogClient(
        http, URI.create(
                "https://catalog.partner.example/v1/products?page=1"));

// Một instance catalog chỉ phục vụ đúng một authorized account.
// Tầng ngoài kiểm tra tenant/caller và gắn Bearer nếu cần.
byte[] json = catalog.fetch();
```

### Giới hạn và các điều kiện không được bỏ qua

- `cache` chỉ được dùng khi client instance **chỉ thuộc một account và một representation key cố định**. Không tái sử dụng instance cho hai tenants hoặc thay URI tùy ý.
- Ví dụ không xử lý toàn bộ `Vary`, `Date`/`Age`, cacheable statuses, HTTP-date validation, multiple ETags hay RFC 9111 header merging; nó **luôn revalidate** khi có cached entry và không phải full RFC-compliant HTTP cache.
- Response `no-cache` vẫn có thể được lưu, nhưng phải revalidate mỗi lần; ví dụ đáp ứng hướng đó. `no-store` thì không được lưu.
- Trong production, nếu `Vary: *`, `Vary: Cookie` hoặc server phụ thuộc headers động khác, **không cache** trừ khi key/selection matching được thiết kế đầy đủ.
- `Last-Modified` phải được validate là HTTP-date hợp lệ trước khi đưa vào header; đoạn mẫu giả định nguồn tin cậy theo contract. Cần fail closed hoặc bỏ validator sai định dạng.
- `HttpRequest.timeout` với `BodyHandlers.ofInputStream()` không nhất thiết là **full-body read deadline** khi application tự đọc stream. Cần thêm giới hạn thời gian/idle/cancellation ở tầng download/read.
- `readAtMost` giới hạn bytes trong stream mà JDK API trả. Nếu connector tự giải nén, đây là decoded cap; nếu không, đây là encoded cap. Cần test theo stack.
- Chỉ cache một body sau khi đọc đủ và schema validation thành công; ví dụ mới kiểm tra byte cap/content type. Có thể mở rộng bằng parser schema/JSON depth constraints trước cache commit.
- Một response 304 mất entry vì restart/cache eviction cần **unconditional GET mới**, không trả về `byte[0]`. Ví dụ ném `IOException` để tầng điều phối quyết định retry không điều kiện đúng một lần.

Một HTTP cache chuyên dụng còn phải xử lý eviction/quota, không cho một attacker dùng vô hạn query variations tạo vô hạn entries. Với dữ liệu nhạy cảm, phải áp chính sách no-store/retention theo contract cho dù code có khả năng lưu được.

## 12. Spring `RestClient`: phân nhánh `200` và `304` trước khi deserialize

Với Spring `RestClient`, dùng `exchange((request, response) -> ...)` cho nhánh cần kiểm soát metadata và body. Không gọi `retrieve().body(ProductDto.class)` rồi mặc định 304 tạo object mới.

Ví dụ bên dưới dùng một `RestClient` đã cấu hình **baseUrl, TLS, timeout, proxy, redirect và authentication đúng account**; sử dụng `readAtMost(...)` tương tự mục 11:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import org.springframework.web.client.RestClient;

final class SpringConditionalCatalogClient {
    record Entry(byte[] bytes, String etag, String modified) {
        Entry { bytes = bytes.clone(); }
        @Override public byte[] bytes() { return bytes.clone(); }
    }

    private final RestClient restClient;
    private Entry entry;

    SpringConditionalCatalogClient(RestClient restClient) {
        this.restClient = restClient;
    }

    synchronized byte[] fetchCatalog() {
        Entry previous = entry;
        return restClient.get()
                .uri("/v1/products?page=1")
                .headers(headers -> {
                    headers.set("Accept", "application/json");
                    headers.set("Accept-Encoding", "identity");
                    if (previous != null) {
                        if (previous.etag() != null) {
                            headers.set("If-None-Match",
                                    previous.etag());
                        } else if (previous.modified() != null) {
                            headers.set("If-Modified-Since",
                                    previous.modified());
                        }
                    }
                })
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();

                    if (status == 304) {
                        if (previous == null) {
                            throw new IOException(
                                    "304 without cached representation");
                        }
                        String etag = response.getHeaders().getETag();
                        if (etag != null && previous.etag() != null
                                && !etag.equals(previous.etag())) {
                            throw new IOException(
                                    "304 validator mismatch");
                        }
                        return previous.bytes();
                    }

                    if (status != 200) {
                        throw new IOException(
                                "Unexpected HTTP status: " + status);
                    }

                    byte[] bytes;
                    try (InputStream body = response.getBody()) {
                        bytes = bounded(body, 2 * 1024 * 1024);
                    }

                    String control = response.getHeaders()
                            .getFirst("Cache-Control");
                    boolean noStore = control != null
                            && Arrays.stream(control.split(","))
                                    .map(String::trim)
                                    .anyMatch(v ->
                                            v.equalsIgnoreCase("no-store"));

                    if (noStore) {
                        entry = null;
                    } else {
                        entry = new Entry(
                                bytes,
                                response.getHeaders().getETag(),
                                response.getHeaders()
                                        .getFirst("Last-Modified"));
                    }
                    return bytes;
                });
    }

    private static byte[] bounded(InputStream body, int limit)
            throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = body.read(buf)) != -1) {
            if (n > limit - out.size()) {
                throw new IOException("Response too large");
            }
            out.write(buf, 0, n);
        }
        return out.toByteArray();
    }
}
```

**Chú ý:** `exchange` không dùng status handlers cấu hình bởi `retrieve()` theo cách thông thường; callback tự chịu trách nhiệm phân loại status và đọc body. Ví dụ đã đóng stream bên trong callback thay vì trả `InputStream` ra bên ngoài vòng đời response.

Đây là ví dụ **riêng cho một URI/account**, chưa merge 304 Cache-Control/Date/Age/Vary và chưa áp policy no-store ở nhánh 304. Trong production cần tái sử dụng cache-management layer đã có các quy tắc đó hoặc mở rộng trước khi sử dụng. Nếu `Content-Type`, content coding hoặc `Vary` thay đổi, entry cũ cần được invalidated theo contract.

### Không mặc định RestClient tự lưu cache

`RestClient` là API gọi HTTP; việc có caching hay không phụ thuộc request factory/HTTP transport và những interceptors/cache layers được cấu hình. Một HTTP client pool và một HTTP cache là hai cơ chế khác nhau: keep-alive connection chỉ tái sử dụng **TCP/TLS connection**, không tái sử dụng representation body.

## 13. Spring `WebClient`: xử lý `304` trong reactive pipeline

Với `WebClient`, `retrieve()` rất tiện cho response body thông thường. Nhưng nếu cần conditional GET và 304, `exchangeToMono(...)` cho phép phân nhánh trên status/headers trước khi đọc body. Một `304` đúng nghĩa **không có response content**: khi nhận nó, trả stored body từ cache thích hợp.

Ví dụ dùng một private cache ở tầng service đã khóa theo account và URI, với giới hạn tổng dữ liệu. Đây là snippet cho một **cached entry không thay đổi trong thời gian thực hiện publisher**; concurrent revalidation cần single-flight/compare-and-swap riêng.

```java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record ReactiveEntry(byte[] body, String etag, String lastModified) {
    ReactiveEntry { body = body.clone(); }
    @Override public byte[] body() { return body.clone(); }
}

final class ReactiveConditionalCatalog {
    private final WebClient client;
    private final AtomicReference<ReactiveEntry> cache =
            new AtomicReference<>();

    ReactiveConditionalCatalog(WebClient client) {
        this.client = client;
    }

    Mono<byte[]> fetch() {
        return Mono.defer(() -> {
            ReactiveEntry snapshot = cache.get();

            return client.get()
                    .uri("/v1/products?page=1")
                    .headers(h -> {
                        h.set("Accept", "application/json");
                        h.set("Accept-Encoding", "identity");
                        if (snapshot != null) {
                            if (snapshot.etag() != null) {
                                h.set("If-None-Match", snapshot.etag());
                            } else if (snapshot.lastModified() != null) {
                                h.set("If-Modified-Since",
                                        snapshot.lastModified());
                            }
                        }
                    })
                    .exchangeToMono(response -> {
                        int status = response.statusCode().value();

                        if (status == 304) {
                            if (snapshot == null) {
                                return Mono.error(new IOException(
                                        "304 without cache entry"));
                            }
                            String etag = response.headers()
                                    .asHttpHeaders().getETag();
                            if (etag != null && snapshot.etag() != null
                                    && !etag.equals(snapshot.etag())) {
                                return Mono.error(new IOException(
                                        "304 with mismatched validator"));
                            }
                            return Mono.just(snapshot.body());
                        }

                        if (status != 200) {
                            return Mono.error(new IOException(
                                    "Unexpected HTTP status " + status));
                        }

                        return DataBufferUtils.join(
                                response.bodyToFlux(DataBuffer.class),
                                2 * 1024 * 1024)
                                .map(joined -> {
                                    byte[] bytes;
                                    try {
                                        bytes = new byte[
                                                joined.readableByteCount()];
                                        joined.read(bytes);
                                    } finally {
                                        DataBufferUtils.release(joined);
                                    }

                                    ReactiveEntry next = new ReactiveEntry(
                                            bytes,
                                            response.headers()
                                                    .asHttpHeaders()
                                                    .getETag(),
                                            response.headers()
                                                    .asHttpHeaders()
                                                    .getFirst(
                                                            "Last-Modified"));
                                    // Không cho stale response ghi đè
                                    // một entry đã đổi trong lúc fetch.
                                    cache.compareAndSet(snapshot, next);
                                    return bytes;
                                })
                                .doOnDiscard(
                                        DataBuffer.class,
                                        DataBufferUtils::release);
                    });
        });
    }
}
```

**Điểm cần biết khi triển khai:**

- `Mono.defer` đọc cache snapshot lúc subscription, phù hợp semantics reactive. `AtomicReference` chỉ tránh một số race cơ bản; **không thay** single-flight, lock/grant-based cache key, policy freshness và logic merge metadata 304.
- Khi response 200 có body **rỗng**, `DataBufferUtils.join` có thể hoàn tất rỗng và snippet không tạo entry; production cần xử lý trường hợp JSON rỗng theo schema/contract.
- Ví dụ chưa áp `no-store`/`Vary`, content-type checks, JSON parsing và revalidation metadata. **Không** dùng nguyên mẫu làm shared cache cho dữ liệu user.
- `DataBufferUtils.join(..., maxByteCount)` giới hạn bytes mà `WebClient` cung cấp ở tầng DataBuffer; không mặc định là encoded byte cap nếu connector tự decompress.
- Giải phóng pooled `DataBuffer` trong `finally`. Không tự `subscribe()` bên trong để bypass cancellation/backpressure.
- Trên status khác 200/304, code chỉ báo lỗi và không đọc body. Với `exchangeToMono`, Spring xử lý release unconsumed body theo lifecycle; nếu cần parse error body thì phải có limit riêng.
- Đặt deadline tổng cho cả revalidation, đọc body và retry nếu thêm `retryWhen`; không retry quota violation hay 304 cache mismatch vô hạn.

### `WebClient` không tự biến 304 thành một 200 có body

Một reactive HTTP client chỉ trả tín hiệu mạng. Dù caller mong `Mono<Product>`, 304 không có product payload. Nếu muốn transparent conditional GET caching, cần **cache filter/interceptor đúng HTTP semantics** hoặc service-layer cache với identity, validators và metadata như trên. Hãy đo cache hit, revalidation 304 và bytes saved, không âm thầm trả `Mono.empty()` như sản phẩm “không tồn tại”.


## 14. Conditional GET trong vận hành: lỗi, retry, quota và observability

Một conditional GET vẫn là HTTP request: nó dùng DNS, TLS, proxy, connection pool, credentials và chịu timeout. 304 tiết kiệm **response body bytes**, không loại bỏ hoàn toàn network latency hoặc API quota.

| Sự kiện | Cách xử lý |
| --- | --- |
| 304 + stored entry đúng security context/variant | Dùng stored body, merge metadata phù hợp |
| 304 + entry bị eviction hoặc mất sau restart | Không dựng JSON rỗng; gửi unconditional GET theo budget hoặc báo lỗi |
| 304 với validator không khớp entry | Không tái sử dụng; điều tra/refresh |
| 200 body/schema hợp lệ | Validate rồi atomically replace entry |
| 200 vượt byte/codec cap, JSON sai | Abort; không thay entry bằng nội dung hỏng |
| 401/403 | Kiểm tra grant/quyền; không dùng cache bypass authorization |
| 404/410 | Invalidate hoặc áp policy biến mất resource |
| 429/503 | Retry hữu hạn theo Retry-After và deadline; stale chỉ khi policy cho phép |
| 500/502/504 | Không cache error body như successful representation |
| Redirect sang host ngoài allowlist | Không forward Bearer/Cookie/cached metadata |
| Caller logout/revoke | Xóa/cấm đọc entry liên quan ngay |
| 304 với Cache-Control/Date/Age/Vary mới | Merge đúng matching stored entry theo RFC 9111 |

Khi retries cùng logical GET, giữ nguyên provider/account, selected representation headers và validator snapshot. Nếu đã quyết định bỏ entry vì 304 không có body tương ứng, request thử lại phải **bỏ conditional header**; nếu không nó có thể nhận 304 lặp vô hạn.

### Không biến cache lỗi thành một nguồn rò rỉ

- Giới hạn số entries, bytes mỗi entry, tổng RAM/disk, TTL, query variations và cache concurrency.
- Chỉ cache body đã được đọc đủ, kiểm tra Content-Type/coding và schema.
- Không log Bearer token, cookie session, presigned query, ETag hoặc raw URL thành metric label có cardinality rất cao.
- Nếu dùng `Vary` cùng user/tenant, cần cache partition riêng; không dựa vào headers do origin gửi như ranh giới bảo mật duy nhất.
- Khi origin fail, stale fallback cần policy chính xác, không áp cho thanh toán, quyền truy cập hoặc hàng tồn kho cần độ mới cao nếu không có approval.

### Những metric nên theo dõi

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `cache.hit_fresh` | Trả stored body không gọi mạng |
| `cache.miss` | Không tìm thấy entry hợp lệ |
| `cache.revalidation_304` | Không cần chuyển body mới |
| `cache.revalidation_200` | Resource/representation đã đổi |
| `cache.eviction` | Entry bị loại vì TTL/quota/revoke |
| `cache.validator_mismatch` | 304/ETag/metadata bất thường |
| `cache.stale_served` | Stale fallback có chính sách |
| `cache.bytes_saved_estimate` | Ước lượng body bytes tiết kiệm |
| `cache.cross_tenant_denied` | Từ chối truy cập sai security context |
| `http.client.conditional_get.duration` | Latency của revalidation |

Tên metric minh họa cho instrumentation nội bộ, không phải metric tự có ở mọi JDK/Spring client.

## 15. Kiểm thử 200/304 và ETag bằng MockWebServer

Dùng MockWebServer 4.x và JUnit Jupiter để kiểm tra **request thực** và response statuses. Test chỉ thấy 304 chưa đủ; caching-layer test phải xác nhận caller nhận **body lưu đúng account** chứ không nhận empty body.

### Ví dụ JUnit: 200 rồi 304

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ConditionalGetTest {
    @Test
    void getReturns304WhenEtagsMatch() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .addHeader("ETag", "\"v17\"")
                    .addHeader("Cache-Control", "private, max-age=0")
                    .setBody("{\"sku\":\"A1\",\"stock\":4}"));
            server.enqueue(new MockResponse()
                    .setResponseCode(304)
                    .addHeader("ETag", "\"v17\"")
                    .addHeader("Cache-Control", "private, max-age=120"));
            server.start();

            var http = HttpClient.newHttpClient();
            var uri = server.url("/v1/products/A1").uri();

            var first = http.send(
                    HttpRequest.newBuilder(uri).GET().build(),
                    HttpResponse.BodyHandlers.ofByteArray());
            assertEquals(200, first.statusCode());
            String etag = first.headers()
                    .firstValue("ETag").orElseThrow();
            byte[] cachedBody = first.body();

            var second = http.send(
                    HttpRequest.newBuilder(uri)
                            .header("If-None-Match", etag)
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(304, second.statusCode());
            assertEquals(0, second.body().length);
            assertEquals("{\"sku\":\"A1\",\"stock\":4}",
                    new String(cachedBody,
                            java.nio.charset.StandardCharsets.UTF_8));
            assertArrayEquals(first.body(), cachedBody);
            assertNull(server.takeRequest()
                    .getHeader("If-None-Match"));
            assertEquals("\"v17\"", server.takeRequest()
                    .getHeader("If-None-Match"));
        }
    }
}
```

Ở đây `BodyHandlers.ofByteArray()` chỉ dùng cho body mock nhỏ. Trên production cần bounded streaming, schema validation và cache management. Test trên minh họa HTTP behavior; riêng bài test của caching layer phải kiểm tra 304 **trả lại cachedBody**, cập nhật metadata `Cache-Control` và không lưu `byte[0]`.

### Test Last-Modified và thứ tự ưu tiên

- Server trả 200 có `Last-Modified: Thu, 10 Dec 2026 08:00:00 GMT`, không có ETag. Request thứ hai gửi `If-Modified-Since` với đúng HTTP-date; server trả 304 khi representation chưa đổi.
- Có cả If-None-Match và If-Modified-Since: origin thay ETag từ `"v17"` sang `"v18"` trong **cùng giây**. Server đúng chuẩn phải trả 200 v18, không dùng mốc thời gian để trả 304.
- Với weak tag `W/"v17"`, conditional GET có thể trả 304 vì If-None-Match dùng weak comparison.
- Nếu 304 mất validator hoặc metadata không nhất quán, cache chỉ update entry theo matching rules; application-private policy có thể fail closed và refetch.

**Quan trọng:** MockWebServer dùng `enqueue(new MockResponse(...))` không tự hiểu precondition; nó trả responses đã xếp hàng. Muốn test server implementation, dùng `Dispatcher` đọc request headers và tự đánh giá ETag/Last-Modified theo RFC hoặc dùng integration server thật. Không kết luận server tuân chuẩn chỉ vì một mock được cấu hình trả 304.

### Ma trận kiểm thử đầy đủ

| Kịch bản | Assertion chính |
| --- | --- |
| 200→304, đúng ETag | Header If-None-Match đúng, không có body mới, dùng stored body |
| 200→200, ETag đã đổi | Replace entry sau validation |
| Weak ETag và If-None-Match | Revalidate bằng weak comparison |
| Last-Modified fallback | Gửi HTTP-date, nhận 304/200 đúng |
| ETag thay đổi trong cùng giây | Ưu tiên If-None-Match hơn If-Modified-Since |
| Cache bị evict nhưng server trả 304 | Refetch unconditional hoặc báo inconsistency |
| 304 cập nhật max-age | Cache metadata thay đổi đúng entry |
| 200 có no-store | Không lưu dù có ETag |
| no-cache và max-age | Dùng đúng freshness/revalidation |
| Vary: Accept-Language hoặc gzip | Không lấy nhầm variant |
| Vary: * | Không dùng lại theo matching thông thường |
| Cùng URL/ETag, token A và token B | Cache partitions không rò dữ liệu |
| Cookie phiên A/B | Không gửi nhầm Cookie, không trả chéo body |
| Revoked account | Không được nhận cache hit |
| 401/403/404/503 | Không biến lỗi thành cached 200 |
| Concurrent revalidations | Không để response cũ ghi đè mới |
| JSON 200 bị cắt giữa body | Không lưu body chưa hoàn chỉnh |
| Redirect sang host lạ | Không forward credentials |
| Request no-store/private | Không vi phạm policy lưu |
| Cached entry lớn quá quota | Evict/fail an toàn |

Với test freshness, dùng fake `Clock` thay vì `Thread.sleep(60000)`; mock `Date` và `Age` để kiểm tra TTL. Sau revalidation failure nên thử một GET hợp lệ, chứng minh connection pool và cache không bị kẹt.

## 16. Case study: cùng URI, hai tenants nhưng giá khác nhau

Một gateway tích hợp nhà cung cấp bán sỉ có hai khách hàng:

```text
GET https://catalog.partner.example/v1/products?page=1
Tenant A: Authorization token-A, giá SKU-42 = 100
Tenant B: Authorization token-B, giá SKU-42 = 95
```

Lập trình viên triển khai cache:

```java
// Sai: cache key chỉ chứa URI, không có tenant/account/grant.
Map<String, CachedBody> byUri = new ConcurrentHashMap<>();
```

09:00 tenant A GET, gateway lưu ETag `"page-17"` và JSON giá 100. 09:01 tenant B GET cùng URI, gateway coi entry fresh rồi trả giá 100 **mà không gọi provider**. Thậm chí ETag của hai tenants có thể giống nhau vì provider định nghĩa phiên bản theo trang.

### Lỗi nằm ở đâu?

1. URI không định danh đầy đủ resource/selected representation cho **authorization context** khác nhau.
2. Việc trả từ cache đã bỏ qua check quyền tenant trước khi outbound request.
3. ETag không có nghĩa toàn cục; có thể trùng giữa resources/tenants.
4. `Cache-Control: private` không tự tạo tenant-partition cho application cache.
5. Nếu dùng cookie jar chung, request tới provider còn có thể mang session cookie của tenant khác.

### Thiết kế lại

- Trước cache lookup, kiểm tra caller có quyền trên approved external account.
- Dùng cache key chứa provider, tenant, external account, principal/grant, URI/query và representation headers.
- Lưu ETag/Last-Modified cùng cached body đúng key; không dùng biến token hoặc ETag toàn cục.
- Conditional GET của A gửi credentials A; conditional GET của B gửi credentials B.
- 304 chỉ refresh đúng entry; 200 mới được validate và replace; 401/403/revoke phải xử lý riêng.
- Áp no-store cho dữ liệu nhạy cảm và chỉ bật stale fallback nơi policy chấp nhận.
- Ghi metrics hit rate, 304/200 ratio, bytes saved và cross-tenant access denials không chứa token.

Tối ưu hóa hợp lệ là **giảm bytes tải về trong từng partition**. Hit rate 99% do trả nhầm dữ liệu giữa tenants là sự cố bảo mật, không phải cải thiện hiệu năng.


## 17. Câu hỏi tự kiểm tra

1. `ETag` đại diện cho resource hay **selected representation**? Vì sao không dùng ETag làm global cache key?
2. Strong ETag và weak ETag khác nhau như thế nào? Tại sao `If-None-Match: W/"x"` vẫn dùng được cho conditional GET?
3. Vì sao không được coi ETag là SHA-256 trừ khi provider cam kết theo API contract?
4. Khi chỉ có `Last-Modified`, client nên gửi header nào để xác minh response đã lưu?
5. Hai lần cập nhật diễn ra trong cùng một giây có thể gây vấn đề gì cho `If-Modified-Since`?
6. Nếu request có cả `If-None-Match` và `If-Modified-Since` nhưng ETag đã đổi, server phải ưu tiên điều kiện nào?
7. `304 Not Modified` có chứa một JSON representation mới không? Caller nên nhận nội dung ở đâu?
8. Client đã gửi ETag nhưng entry bị eviction trước khi response 304 về. Có được trả `byte[0]` không?
9. `Cache-Control: no-cache` khác `no-store` thế nào?
10. Một response có ETag và `Cache-Control: no-store` có được lưu trong cache để chờ 304 không?
11. Response 304 có thể cập nhật `Cache-Control` hay `Date` của entry cũ không? Vì sao không được cập nhật mọi entries cùng URI?
12. `max-age` có nghĩa tất cả nội dung sẽ bất biến trong số giây đó hay là freshness policy cho cache?
13. Vì sao cần xét `Age` khi một response được gửi qua CDN/shared cache?
14. `Vary: Accept-Language` yêu cầu cache kiểm tra những gì trước khi reuse response?
15. `Vary: *` có cho phép dùng lại entry khi URL giống nhau không?
16. Hai users gửi cùng URI nhưng Bearer tokens khác nhau. Vì sao cache key chỉ dùng URI là nguy hiểm?
17. Cookie jar và response cache khác nhau ở điểm nào? Một cookie phiên có nên được chia sẻ giữa nhiều tenants không?
18. Có nên tự phục vụ entry cũ sau khi user bị revoke vì ETag vẫn chưa thay không?
19. Tại sao `RestClient.retrieve().body(Foo.class)` không đủ để tự động quản lý 304?
20. Reactor `WebClient.exchangeToMono(...)` cần phân nhánh như thế nào giữa response 200 và 304?
21. Nếu WebClient trả JSON 200 quá lớn hoặc parser lỗi, có được replace cache entry trước khi validation hoàn tất không?
22. Thư viện HTTP client tái sử dụng connection có đồng nghĩa nó đã tự bật HTTP response cache không?
23. Khi origin 503, có được dùng stale data vô điều kiện không?
24. `If-Range` khác `If-None-Match` thế nào trong tình huống tải tiếp file?
25. Khi đo hiệu quả cache, cần bổ sung kiểm thử/metric nào ngoài hit rate để chắc không rò rỉ dữ liệu?

**Gợi ý trả lời:** (1) Selected representation; ETag chỉ có ý nghĩa trong ngữ cảnh resource/variant. (2) Strong đòi byte-equivalence mạnh hơn, If-None-Match dùng weak comparison. (3) Opaque validator. (4) If-Modified-Since. (5) Timestamp độ phân giải giây có thể không nhận ra update. (6) If-None-Match. (7) Không; dùng matching stored body. (8) Không, refetch hoặc fail. (9) No-cache cho phép store nhưng đòi revalidation trước reuse; no-store cấm store. (10) Không. (11) Có, đúng matching entry theo RFC 9111. (12) Freshness lifetime, không bảo đảm dữ liệu không bao giờ thay. (13) Để tính tuổi phản hồi thực. (14) So sánh request variant/language. (15) Không theo matching thông thường. (16) Cache chéo principal/account. (17) Cookie jar giữ session state, cache giữ response; không chia sẻ cookie thiếu partition. (18) Không. (19) 304 không có body và cần stored representation. (20) 200 đọc/validate/cache, 304 lấy đúng stored body. (21) Không. (22) Không. (23) Chỉ theo policy/HTTP directives có phép. (24) If-Range ràng buộc byte ranges, If-None-Match phục vụ conditional validation. (25) Tests cross-tenant isolation, validator mismatch, 200/304 ratio và số bytes tiết kiệm.

## 18. Checklist triển khai và tài liệu tham khảo

### Checklist cho một HTTP client dùng conditional GET

- [ ] Định nghĩa rõ endpoint/operation nào **được phép cache**; từ chối lưu response chứa thông tin bị cấm theo privacy/compliance.
- [ ] Phân biệt **resource URI, selected representation, ETag/Last-Modified validator và cache freshness**.
- [ ] Không dùng ETag đơn lẻ làm cache key; lưu cùng URI, headers chọn representation và security context.
- [ ] Giữ ETag **nguyên cú pháp**, kể cả dấu nháy và tiền tố `W/`; không biến ETag thành hash giả định.
- [ ] Dùng `If-None-Match` khi đã lưu ETag, nếu không có thì `If-Modified-Since` với HTTP-date hợp lệ.
- [ ] Biết khi cả hai header có mặt thì **If-None-Match được ưu tiên** theo RFC 9110.
- [ ] Hiểu If-None-Match dùng weak comparison, còn If-Match/If-Range có semantics khác.
- [ ] Trên `304`, dùng **stored body phù hợp**; không deserialize 304 thành JSON mới hoặc `null` thành dữ liệu hợp lệ.
- [ ] Nếu 304 không có matching entry do eviction/crash, refetch unconditional hoặc báo lỗi; không trả body rỗng.
- [ ] Merge metadata 304 (ETag, Date, Cache-Control, Expires, Vary...) đúng matching rules theo RFC 9111.
- [ ] Với `200`, đọc đủ body, kiểm tra Content-Type/Content-Encoding/schema/byte cap rồi mới replace cache atomically.
- [ ] Không lưu response `no-store`; phân biệt `no-cache`, `private`, `public`, `must-revalidate` và `s-maxage`.
- [ ] Tính freshness theo Date/Age/Expires và request/response directives; không dùng Last-Modified làm TTL.
- [ ] Áp `Vary`, bao gồm Accept/Accept-Language/Accept-Encoding; không reuse `Vary: *` theo matching bình thường.
- [ ] Luôn xác thực caller và external account **trước cache lookup** khi response có personalization hoặc quyền truy cập.
- [ ] Tách cache theo provider/tenant/principal/grant/account; không chia sẻ cookie jar phiên và cache lẫn giữa users.
- [ ] Trên logout/revocation/credential rotation, invalidate đúng namespace và ngừng serving cached private data.
- [ ] Không forward Authorization, Cookie hoặc presigned URLs qua redirects chưa được phê duyệt.
- [ ] Không mặc định JDK HttpClient, RestClient hoặc WebClient tự có HTTP cache chỉ vì reuse connection pool.
- [ ] Dùng single-flight theo cache key và CAS/fencing khi revalidation đồng thời để tránh stale overwrite.
- [ ] Đặt size cap, entry quota, TTL, bounded concurrency, read timeout, total deadline và retry budget.
- [ ] Chỉ phục vụ stale theo endpoint policy; không che 401/403 hoặc các lỗi cần fail closed.
- [ ] Ghi metric hits, misses, 304/200, validator mismatch, bytes saved và eviction; không log raw tokens/cookies.
- [ ] Test 200→304, ETag đổi, weak ETag, Last-Modified fallback, precedence, no-store, Vary, cache eviction và 304 metadata update.
- [ ] Test hai tenants cùng URI/ETag, cookie jars khác nhau, revoke, 401/403, body quá lớn và concurrent revalidation.
- [ ] Với endpoint tải file lớn, dùng Range/If-Range và strong validator theo bài riêng; không ghép 304 body vào file tải dở.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — ETag, Last-Modified, conditional requests, weak/strong comparison, If-None-Match và 304.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache storage, freshness, Vary, Authorization và cập nhật stored responses từ 304.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861) — stale-while-revalidate và stale-if-error.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265) — Cookie, Set-Cookie và cookie state.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP client API, connection management và headers.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — cách đọc body và streaming.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, request factories và exchange.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — xử lý ClientResponse, headers, HTTP status và reactive body.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — bộ đệm và đọc response có giới hạn.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — kiểm thử request headers và response statuses.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm tra session, caching và thông tin nhạy cảm trong HTTP responses.
