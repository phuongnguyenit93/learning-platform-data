# Khả năng lưu đệm (cacheable) và quan hệ với phương thức

**Cacheable** trong HTTP nói đến **khả năng một response được lưu và sử dụng lại để đáp ứng request sau**, thay vì lần nào cũng phải chuyển request tới origin server và truyền lại toàn bộ representation. Tuy nhiên, cần phân biệt ba câu hỏi: **phương thức HTTP có ngữ nghĩa caching được định nghĩa không**, **response cụ thể có đủ điều kiện lưu không**, và **response đã lưu có còn đủ điều kiện được tái sử dụng cho request hiện tại không**. Chỉ trả lời “GET cacheable” là chưa đủ để thiết kế cache đúng.

Ví dụ, client gửi `GET /catalog/products/42` và nhận `200 OK` với `Cache-Control: public, max-age=60`. Một cache phù hợp có thể trả lại representation đã lưu cho GET tương ứng trong khoảng freshness hợp lệ. Nếu client gửi `PUT /catalog/products/42` làm thay đổi sản phẩm và cache quan sát response thành công, bản GET cũ cần bị **vô hiệu hóa** theo quy tắc HTTP caching. **Bản response của PUT không vì thế trở thành response cacheable**, dù PUT là phương thức idempotent.

Có hai điều dễ nhầm khác: **OPTIONS là safe và idempotent nhưng response không cacheable theo HTTP Semantics**, trong khi **POST không safe nhưng có một trường hợp response được cache theo điều kiện rất cụ thể**. PATCH cũng có ngoại lệ riêng trong RFC 5789. Để hiểu đúng, phải xem cả **method, URI, request headers, status, response headers, body, validator, cache key và luồng request qua proxy/CDN**.

Bài nằm trong chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo mục tiêu module, ta sẽ đi qua hành trình HTTP request-response với URL, method, status code, header, body, phiên bản HTTP và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client-server giao tiếp đúng ngữ nghĩa.

Sau bài học, bạn có thể:

- Phân biệt **method cacheability**, **response cacheability**, **freshness** và **khả năng reuse sau validation**.
- Đọc đúng quan hệ giữa cache và các method **GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS, TRACE, CONNECT**.
- Giải thích điều kiện đặc biệt để một response **POST/PATCH** được dùng cho **GET/HEAD** về sau mà **không tự động tái sử dụng cho POST/PATCH**.
- Sử dụng `Cache-Control`, `ETag`, `Last-Modified`, `If-None-Match`, `Age`, `Expires`, `Vary` và `Content-Location`.
- Hiểu vô hiệu hóa cache sau **unsafe method**, cùng các hạn chế khi có proxy/CDN hoặc nhiều tầng cache.
- Chẩn đoán `200`, `304`, `206`, `404`, `301/308` và các tình huống redirect, content negotiation, dữ liệu cá nhân hoặc lỗi kết nối.
- Thực hành với `curl`, ví dụ HTTP message và Java `HttpClient`.

## 1. Cache trong HTTP là gì và ai có thể giữ bản sao?

Một request HTTP thông thường đi từ client qua các thành phần trung gian đến origin server. **Cache** giữ các response đủ điều kiện để có thể trả lời request tương lai nhanh hơn hoặc tiết kiệm băng thông.

Các vị trí cache thường gặp:

- **Browser cache**: bản lưu của client trên thiết bị người dùng, có thể phục vụ resource mà không cần tải lại qua mạng.
- **Forward proxy/cache của mạng tổ chức**: có thể phục vụ nhiều client nếu chính sách cho phép.
- **Reverse proxy hoặc CDN**: cache đứng trước origin, phục vụ request từ nhiều người dùng.
- **Cache trong ứng dụng**: Redis, in-memory cache hay database query cache; có thể được thiết kế riêng nhưng **không tự động tuân thủ đầy đủ mọi quy tắc HTTP cache**.

Sơ đồ một GET cache hit:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant O as Origin
    C->>K: GET /catalog/products/42
    K->>O: GET /catalog/products/42
    O-->>K: 200 + Cache-Control + body
    K-->>C: 200 + body
    C->>K: GET /catalog/products/42 lần nữa
    K-->>C: 200 + bản đang fresh
    Note over O: Origin có thể không nhận GET thứ hai
```

**Cache hit**: đáp ứng request từ bản đã lưu. **Cache miss**: không có bản dùng được, cần liên hệ upstream/origin. **Revalidation**: có bản lưu nhưng cần hỏi origin xem nó còn dùng được không; thường thực hiện bằng conditional GET.

Cần tách hai trường hợp:

| Cơ chế | Có phải HTTP cache chuẩn? | Ví dụ |
|---|---|---|
| Browser/shared HTTP cache | Có, chịu các quy tắc HTTP caching và policy của triển khai | Lưu response GET có `Cache-Control` |
| CDN cache theo chuẩn HTTP | Có thể, nhưng thường có thêm quy tắc riêng | Cache GET, purge theo key |
| Cache business object trong Redis | Không tự động; phải do ứng dụng quản lý | Lưu `ProductDto` theo ID |
| CORS preflight cache của browser | **Cơ chế riêng**, không phải HTTP response cache thông thường | `Access-Control-Max-Age` cho OPTIONS preflight |

Nội dung bài tập trung vào **HTTP caching**. Các nguyên tắc vô hiệu hóa trong ứng dụng hoặc CDN không nhìn thấy request ghi cần được giải quyết bằng thiết kế triển khai riêng.

## 2. Bốn điều kiện khác nhau: có thể cache, được lưu, còn fresh, được reuse

Một response **có thể được lưu đệm** không có nghĩa mọi cache sẽ lập tức lưu hoặc có thể trả lại nó cho mọi request tương lai.

| Câu hỏi | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| **Method cho phép caching?** | HTTP có định nghĩa cách lưu/tái sử dụng response của method không? | GET, HEAD; điều kiện riêng POST/PATCH |
| **Response được lưu không?** | Bản này vượt qua các yêu cầu lưu trữ không? | Status cuối, directive như `no-store`, shared/private, authorization |
| **Response còn fresh không?** | Bản lưu có còn trong thời hạn sử dụng mà không phải revalidate? | `Cache-Control: max-age`, `s-maxage`, `Expires`, `Date`, `Age` |
| **Response có match request hiện tại không?** | Key và các biến thể có phù hợp? Có phải validation trước reuse? | Method, target URI, `Vary`, credentials, `If-None-Match` |

### 2.1. Một response đủ điều kiện lưu nhưng đã stale

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-v3"

{"id":42,"name":"Keyboard","stock":8}
```

Trong thời gian phù hợp, cache có thể phục vụ bản này mà không gọi origin. Khi bản hết freshness, cache **không mặc nhiên xóa nó**. Bản stale có thể được **revalidate** với `If-None-Match: "product-v3"`; nếu nhận `304 Not Modified`, cache có thể tiếp tục dùng body đã lưu theo quy tắc cập nhật metadata.

Đây là lý do **cacheable khác fresh**. Cũng không phải mọi response stale đều được phép phát lại trong lúc chờ origin: cần xem các directive và quy tắc dùng dữ liệu stale.

### 2.2. Không đồng nhất cache hit với “server đã chạy request”

Khi cache phục vụ GET từ bản lưu, origin có thể **không nhận request mới**. Vì vậy không thiết kế nghiệp vụ cần chạy mỗi lần người dùng xem trang ở một handler GET rồi kỳ vọng chắc chắn xảy ra; vừa sai tư duy cache, vừa dễ vi phạm thuộc tính safe nếu tác động đó là giao dịch nghiệp vụ.

## 3. Quan hệ giữa phương thức và cacheability

Các method có thuộc tính **safe**, **idempotent** và **cacheable** khác nhau. Đây là các khái niệm độc lập về ý nghĩa.

| Method | Safe? | Idempotent? | Khả năng cache của response |
|---|---|---|---|
| **GET** | Có | Có | **Có**, khi response đáp ứng các điều kiện lưu/tái sử dụng |
| **HEAD** | Có | Có | **Có**, dùng cho HEAD và có thể hỗ trợ cập nhật metadata GET lưu sẵn |
| **POST** | Không | Không mặc định | **Có điều kiện đặc biệt**: freshness rõ ràng + `Content-Location` bằng URI đích |
| **PUT** | Không | Có | **Không cacheable**; có thể làm mất hiệu lực response GET/HEAD cũ |
| **PATCH** | Không | Không mặc định | **Có điều kiện đặc biệt theo RFC 5789**: freshness rõ ràng + `Content-Location` bằng URI đích |
| **DELETE** | Không | Có | **Không cacheable**; có thể làm mất hiệu lực response GET/HEAD cũ |
| **OPTIONS** | Có | Có | **Không cacheable** theo HTTP Semantics |
| **TRACE** | Có | Có | **Không cacheable** theo HTTP Semantics |
| **CONNECT** | Không | Không mặc định | **Không cacheable**; response thành công chuyển sang tunnel |

Trong RFC 9110, các **caching semantics thông dụng** được định nghĩa cho **GET, HEAD và POST**; PATCH có định nghĩa cacheability bổ sung trong RFC 5789. Phương thức mở rộng chỉ được xem là cacheable khi ngữ nghĩa của nó cho phép và các điều kiện caching liên quan được thỏa mãn; **không tự suy từ việc có response body hoặc status 200**.

Ví dụ các kết luận sai:

- “GET safe nên mọi response GET đều cache được.” **Sai**: response có thể mang `no-store`, không phù hợp shared cache hoặc không đáp ứng các điều kiện khác.
- “PUT idempotent nên lưu response PUT để phục vụ GET.” **Sai**: response PUT không cacheable theo HTTP Semantics.
- “POST không safe nên tuyệt đối không thể có response cacheable.” **Sai**: tồn tại ngoại lệ với điều kiện chặt chẽ.
- “OPTIONS safe nên browser HTTP cache có thể dùng response OPTIONS.” **Sai**: CORS preflight có cache riêng, không biến response OPTIONS thành cacheable thông thường.
- “304 không có body nên không có gì để cache.” **Sai về cách hiểu**: 304 là một tín hiệu validation cho representation đã lưu; cache ghép metadata theo quy tắc.

**Tính an toàn** trả lời câu hỏi client có yêu cầu thay đổi trạng thái không. **Tính lũy đẳng** trả lời tác động của cùng request khi lặp lại. **Khả năng lưu đệm** trả lời việc một response có thể được lưu/tái sử dụng thế nào. Không dùng một thuộc tính để suy ra hai thuộc tính còn lại.

## 4. GET: trường hợp cache phổ biến nhất

`GET` yêu cầu lấy representation của tài nguyên. Đây là phương thức có ngữ nghĩa caching được sử dụng rộng rãi nhất.

Request:

```http
GET /catalog/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-v3"
Content-Length: 37

{"id":42,"name":"Keyboard","stock":8}
```

Trong ví dụ:

1. **`GET`** là method có thể có response cacheable.
2. **URI đích** xác định bản representation cần lưu.
3. **`200 OK`** là response thành công, có body JSON.
4. **`Content-Type`** cho biết media type của body.
5. **`Cache-Control: public, max-age=60`** chỉ dẫn freshness và khả năng sử dụng trong shared cache nếu các điều kiện khác thỏa.
6. **`ETag`** giúp validation khi bản lưu đã stale.
7. **`Content-Length`** là số byte ASCII của body mẫu; với ký tự Unicode, phải đo octet UTF-8, không đo số ký tự.

Cần lưu ý: response HTTP/1.1 thật còn có framing, `Date` do origin/proxy thêm và các metadata tùy implementation; ví dụ được rút gọn để tập trung vào cache.

### 4.1. Cache key: method + target URI + biến thể

Một cache phải xác định response nào tương ứng request nào. Theo RFC 9111, **primary cache key** gồm **request method và target URI**. `Vary` có thể mở rộng điều kiện so khớp sang một số request header đã ảnh hưởng việc chọn representation.

Ví dụ hai URI:

```text
GET /catalog/products/42
GET /catalog/products/42?currency=VND
```

là **hai target URI khác nhau**. Hai GET cùng URI nhưng khác `Accept-Language` có thể cần lưu biến thể riêng khi server trả `Vary: Accept-Language`. Nếu cache key bỏ qua một tham số ảnh hưởng dữ liệu, có nguy cơ phục vụ sai representation.

Đặc biệt: **URL fragment** như `#details` không được gửi tới HTTP origin như một phần request target; nó không phải khóa phân biệt representation HTTP tại server.

### 4.2. Không phải GET nào cũng được lưu

Ví dụ response riêng tư:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"u42","balance":1000}
```

`no-store` yêu cầu cache không lưu thông điệp theo quy tắc áp dụng. Đây vẫn là **GET**, method có ngữ nghĩa cacheability, nhưng **response cụ thể không đủ điều kiện lưu**. Phân biệt thuộc tính method với directive của từng response.

## 5. HEAD: metadata có thể được cache và giúp làm mới bản GET lưu sẵn

`HEAD` yêu cầu metadata tương ứng với GET nhưng **không nhận response content**. Ví dụ:

```http
HEAD /manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v8"
Cache-Control: public, max-age=300

```

`Content-Length: 5242880` có thể nói về kích thước body **GET tương ứng**, dù response HEAD không gửi 5 MiB PDF.

**Response HEAD cacheable** theo quy tắc HTTP. Một response HEAD có thể:

- Đáp ứng một request HEAD sau đó nếu bản lưu phù hợp và còn fresh.
- Cung cấp metadata và validator để **cập nhật một response GET đã lưu**, theo quy tắc “freshening responses with HEAD” của RFC 9111, khi các điều kiện so khớp được đáp ứng.
- Giúp client kiểm tra kiểu nội dung, kích thước hoặc phiên bản mà không tải body.

Tuy nhiên, **HEAD không tạo ra body GET còn thiếu**. Nếu cache chỉ có response HEAD, nó không được tự coi metadata ấy là một representation đầy đủ để trả cho GET. Nếu validator/metadata không khớp với body GET đã lưu, cache cần xử lý bản lưu theo quy tắc phù hợp, không ghép metadata của tài nguyên mới vào body cũ một cách mù quáng.

### 5.1. Ví dụ HEAD kiểm tra validator

```text
Cache từng lưu:
  GET /manual.pdf → body PDF + ETag "manual-v8"

Lúc khác cache nhận:
  HEAD /manual.pdf → ETag "manual-v8", metadata hợp lệ

Cache có thể dùng HEAD để cập nhật metadata của GET đã lưu
  theo điều kiện RFC 9111, nhưng không có PDF mới từ HEAD.
```

Đừng suy rằng gửi HEAD vào origin luôn làm mới mọi CDN cùng lúc. Cache chỉ có thể xử lý những message nó thực sự nhận được và quy tắc triển khai còn phụ thuộc vào key, validator và trạng thái bản lưu.

## 6. POST: response có thể cache trong điều kiện chặt chẽ

`POST` thường yêu cầu tài nguyên đích **xử lý nội dung request theo ngữ nghĩa riêng**. Nó **không safe** và **không idempotent mặc định**: ví dụ `POST /orders` lặp hai lần có thể tạo hai đơn. Tuy vậy, RFC 9110 có một ngoại lệ quan trọng:

> Response của POST **chỉ cacheable khi có freshness information rõ ràng và `Content-Location` bằng URI đích của POST**. Response đã cache như vậy có thể được dùng cho một **GET hoặc HEAD tương ứng sau này**, chứ **không dùng để tự trả lời POST tiếp theo**.

### 6.1. Ví dụ POST cập nhật bản tổng hợp và trả representation của URI đích

Giả sử một API cho phép yêu cầu xây lại báo cáo tại `/reports/summary` rồi trả về representation của chính tài nguyên ấy:

```http
POST /reports/summary HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 16

{"rebuild":true}
```

Nếu server thực sự trả representation hiện tại của **đúng URI đích**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /reports/summary
Cache-Control: public, max-age=60
ETag: "summary-v12"
Content-Length: 32

{"month":"2026-11","orders":250}
```

Điều kiện chính:

1. **Freshness rõ ràng**: ví dụ `Cache-Control: max-age=60`.
2. **`Content-Location` bằng URI đích**: `/reports/summary`, cho biết response được trình bày như representation của URI ấy, không phải một resource mới tùy ý.
3. **Thỏa các quy tắc caching còn lại**: không có `no-store`, không vi phạm shared-cache authorization, key và các điều kiện khác.

Khi đủ điều kiện, cache **có thể sử dụng representation này để đáp ứng GET/HEAD sau đó** tới `/reports/summary`. Điều này **không** có nghĩa mọi proxy đều triển khai tối ưu hóa đó, và càng **không** cho phép bỏ qua một POST tiếp theo chỉ vì request body giống nhau.

**Đặc biệt với POST có body mang tham số truy vấn**, phải bảo đảm representation trả về thật sự có nghĩa là representation của target URI. Nếu hai POST khác body nhưng cùng `/reports/summary` có thể trả những kết quả không tương ứng với GET cùng URI, việc tùy tiện đặt `Content-Location` bằng target sẽ gây sai semantics/cache key. Cân nhắc đưa dữ liệu định danh representation vào URI hoặc tắt caching nếu không thể bảo đảm nhất quán.

### 6.2. POST tạo đơn hàng và Location khác Content-Location

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sku":"KB-01","quantity":1}
```

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"CREATED"}
```

**`Location: /orders/123`** thường chỉ URI của tài nguyên được tạo. Nó **không đồng nghĩa** `Content-Location: /orders`. Không tự coi response POST tạo đơn là một cacheable response của `GET /orders/123` chỉ vì có Location.

Muốn hỗ trợ người dùng xem đơn, server có thể redirect bằng `303 See Other` để client gửi GET tới `/orders/123`. GET sau đó có cache policy riêng, phù hợp với quyền truy cập và dữ liệu của người dùng. **POST tạo đơn không tự được tái sử dụng để đáp ứng POST lặp**; nghiệp vụ chống trùng cần idempotency key hoặc cơ chế khác được API định nghĩa.

## 7. PATCH: ngoại lệ caching được định nghĩa trong RFC 5789

`PATCH` yêu cầu áp dụng tập thay đổi do **patch document** mô tả. Response PATCH **không được cache mặc định**, nhưng RFC 5789 cho phép một trường hợp cụ thể:

- Response có **freshness information rõ ràng**.
- Response có **`Content-Location` bằng Request-URI của PATCH**, thể hiện nội dung trả về là representation của tài nguyên đích.
- Các điều kiện HTTP caching khác cũng được thỏa mãn.
- Response PATCH lưu được **chỉ có thể dùng để đáp ứng GET/HEAD về sau**, **không dùng để đáp ứng PATCH khác**.

Ví dụ:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
Content-Length: 22

{"displayName":"Linh"}
```

Server áp dụng thành công và trả representation hiện tại của đúng tài nguyên:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /profiles/u42
Cache-Control: private, max-age=30
ETag: "profile-v8"
Content-Length: 33

{"id":"u42","displayName":"Linh"}
```

Vì dữ liệu hồ sơ riêng tư, ví dụ dùng `private` để phân biệt cache riêng của client với shared cache. Trong trường hợp API thực sự thỏa điều kiện RFC 5789/9111, response có thể là nguồn representation dùng cho GET/HEAD sau này. **Không suy rằng một response `204 No Content` có thể tạo body GET cacheable**: `204` không có content để tái sử dụng thành representation GET.

### 7.1. JSON Patch/JSON Merge Patch không quyết định caching một mình

| Nội dung PATCH | Media type | Hành vi patch | Có tự làm response cacheable không? |
|---|---|---|---|
| `[{"op":"replace","path":"/name","value":"Linh"}]` | `application/json-patch+json` | Thay một giá trị theo JSON Pointer | Không |
| `{"displayName":"Linh"}` | `application/merge-patch+json` | Áp dụng merge patch lên object | Không |

Media type mô tả **cách server thực hiện thay đổi**, không phải quyền được cache. Muốn cache PATCH response theo ngoại lệ, còn cần freshness và `Content-Location` khớp với URI đích.

### 7.2. Atomicity, idempotency và caching là ba chuyện khác nhau

Theo RFC 5789, một PATCH phải được áp dụng **nguyên tử** (tất cả thay đổi hoặc không gì). Nhưng method PATCH **không idempotent mặc định**: thao tác thêm phần tử mảng có thể tạo trùng khi lặp lại. Và response PATCH **chỉ cacheable có điều kiện**. Ba thuộc tính này không thay thế nhau.

## 8. PUT và DELETE: response không cacheable, nhưng có thể vô hiệu hóa cache cũ

`PUT` tạo/thay thế trạng thái tại URI đích; `DELETE` yêu cầu gỡ liên kết của tài nguyên đích với chức năng hiện tại. Cả hai đều **idempotent** theo ngữ nghĩa HTTP, nhưng **không safe**, và response của chúng **không cacheable**.

### 8.1. PUT không tạo một response GET cacheable

```http
PUT /catalog/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"id":42,"name":"Keyboard","stock":9}
```

Server thành công:

```http
HTTP/1.1 204 No Content
Cache-Control: max-age=600

```

**Không dùng `max-age=600` để biến response PUT thành bản GET cacheable**. Method PUT không có response caching semantics như GET. Header có thể xuất hiện trong response nhưng không trao cho cache quyền tái sử dụng PUT response như representation GET.

Mặt khác, một PUT thành công có thể khiến bản `GET /catalog/products/42` cache trước đó lỗi thời. HTTP cache quan sát response non-error cho unsafe method sẽ thực hiện **invalidation** theo RFC 9111.

### 8.2. DELETE cũng không có response cacheable

```http
DELETE /catalog/products/42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content

```

Sau một DELETE thành công, cache đã lưu response GET cho URI đích phải xử lý invalidation khi quan sát được request/response. Client GET sau đó có thể thấy `404 Not Found` hoặc `410 Gone`, **nhưng điều đó không chứng minh dữ liệu đã bị xóa vật lý khỏi backup**.

`404` và `410` được xem xét như **response của GET về sau**, với quy tắc caching riêng; chúng không biến response DELETE thành cacheable.

## 9. Unsafe methods và quy tắc cache invalidation

Theo [RFC 9111, mục 4.4](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4), cache quan sát **non-error response** cho một request với **unsafe method** phải vô hiệu hóa những stored responses liên quan đến **target URI** theo quy tắc chuẩn. Những URI chỉ bởi `Location` hoặc `Content-Location` có thể nằm trong phạm vi invalidation nếu thỏa điều kiện, đặc biệt không được gây invalidation tùy tiện sang host khác.

Các method thường gây invalidation:

- **POST** khi yêu cầu một thao tác có thể thay đổi trạng thái.
- **PUT** khi tạo hoặc thay thế representation.
- **PATCH** khi áp dụng thay đổi từng phần.
- **DELETE** khi gỡ quan hệ tài nguyên.
- Các **unsafe method mở rộng** được cache nhận biết là không an toàn.

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog/products/42
    K->>O: GET /catalog/products/42
    O-->>K: 200 + ETag "v3" + body cũ
    K-->>C: 200 + body cũ
    C->>K: PUT /catalog/products/42 + body mới
    K->>O: PUT /catalog/products/42
    O-->>K: 204 No Content
    Note over K: Invalidate bản GET lưu cho target URI
    K-->>C: 204 No Content
    C->>K: GET /catalog/products/42
    K->>O: GET /catalog/products/42 vì bản cũ đã bị invalidated
    O-->>K: 200 + ETag "v4" + body mới
    K-->>C: 200 + body mới
```

**Non-error response** nói đến response cho thấy request unsafe đã được xử lý ở mức không phải lỗi, theo quy tắc chuẩn. Đừng mặc định `500` luôn khiến cache invalidated, nhưng cũng **đừng suy `500` chứng minh server chưa commit**: có thể đã có một lỗi sau khi trạng thái bị thay đổi. Các hệ thống quan trọng cần cơ chế invalidation/đối soát nghiệp vụ đáng tin cậy bổ sung.

### 9.1. Cache chỉ invalidated những gì nó biết

Một điểm triển khai cực kỳ quan trọng: cache chỉ có thể tự thực thi quy tắc invalidation khi nó **quan sát được request/response** tương ứng hoặc được thông báo theo cơ chế riêng.

```text
Client ── GET ──► CDN ──► Origin
Client ── PUT ──────────► Origin (bỏ qua CDN)
```

Nếu PUT đi thẳng origin còn CDN không biết việc ghi, bản GET cũ tại CDN **có thể vẫn còn fresh theo timer của nó**. Đây là một lý do CDN thường cung cấp purge API, webhook invalidation, versioned URL hoặc chiến lược TTL giới hạn.

**Không suy rằng HTTP sẽ tự phát tán một sự kiện xóa cache đến mọi proxy/CDN trên Internet.** RFC 9111 quy định hành vi cache với những thông điệp cache thực sự xử lý; các tầng cache độc lập vẫn cần phối hợp.

### 9.2. URI khác nhau có thể chỉ cùng dữ liệu

`GET /products/42`, `GET /catalog?category=keyboard` và `GET /home` có thể đều hiển thị cùng sản phẩm. PUT/DELETE tới `/products/42` không có nghĩa HTTP chuẩn tự biết mọi URL phụ thuộc và invalidated tất cả. API cần quy hoạch key, purge theo tag, cập nhật dữ liệu dẫn xuất hoặc dùng TTL phù hợp.

## 10. Cache-Control: các directive hay gặp và những hiểu lầm

**`Cache-Control`** là response/request header quan trọng cho HTTP caching. Nó không tự thay đổi ý nghĩa method, nhưng cho cache biết cách lưu, validation và sử dụng bản lưu.

| Directive | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| `max-age=60` | Freshness lifetime được chỉ định là 60 giây | Còn phải xét tuổi hiện tại và các điều kiện khác |
| `s-maxage=120` | Freshness lifetime riêng cho **shared cache** | Có ưu tiên áp dụng trong shared cache so với `max-age` |
| `public` | Cho phép shared cache xem xét lưu trong các tình huống được chuẩn cho phép | Không vượt qua các điều kiện khác, không tự bỏ qua bảo mật |
| `private` | Response chỉ dành cho cache riêng, không cho shared cache lưu theo quy tắc | Phù hợp với nhiều dữ liệu cá nhân |
| `no-store` | Yêu cầu không lưu request/response liên quan theo quy tắc | Mạnh hơn `no-cache` về việc lưu |
| `no-cache` | **Có thể lưu**, nhưng phải revalidate thành công trước khi reuse | Không nghĩa là “không lưu” |
| `must-revalidate` | Khi stale phải revalidate thành công trước khi dùng lại theo quy tắc | Hữu ích khi không cho phục vụ stale tùy tiện |
| `max-age=0` trong request | Client yêu cầu bản tối đa 0 giây tuổi theo chỉ dẫn | Không đồng nhất mọi trường hợp với `no-store` |
| `only-if-cached` trong request | Client chỉ muốn cache trả lời, không truy cập upstream | Có thể dẫn tới `504 Gateway Timeout` nếu không có bản phù hợp |

### 10.1. no-cache khác no-store

Đây là lỗi hiểu phổ biến nhất:

```http
Cache-Control: no-cache
```

**Không có nghĩa “đừng bao giờ lưu”.** Cache có thể lưu response, nhưng trước khi dùng lại phải xác thực (revalidate) theo quy tắc. Ví dụ nếu có ETag, cache hỏi origin và nhận `304 Not Modified` rồi dùng body đã lưu.

Trong khi:

```http
Cache-Control: no-store
```

yêu cầu cache không lưu thông điệp theo các quy tắc áp dụng. Với dữ liệu cực nhạy cảm, cũng cần biện pháp bảo vệ ở ứng dụng và thiết bị; `no-store` là **chỉ dẫn HTTP**, không phải cơ chế xóa sạch mọi log, memory dump hoặc browser history.

### 10.2. private khác public

```http
Cache-Control: private, max-age=60
```

Response có thể được lưu trong **private cache** như browser của người dùng, nhưng không được shared cache lưu theo quy tắc. Điều này phù hợp với nhiều API trả dữ liệu tài khoản.

```http
Cache-Control: public, max-age=60
```

Chỉ nên dùng cho representation được phép chia sẻ rộng rãi. **Không đánh dấu dữ liệu riêng tư là public chỉ để CDN nhanh hơn**.

### 10.3. s-maxage và phân biệt cache riêng/chung

Trong một response có:

```http
Cache-Control: public, max-age=30, s-maxage=120
```

Browser/private cache thường xét `max-age=30`, trong khi shared cache có thể dùng `s-maxage=120` theo quy tắc. Không áp dụng máy móc nếu response còn những directive, authorization hoặc điều kiện khác ảnh hưởng khả năng lưu.

## 11. Freshness: max-age, Expires, Date và Age

**Freshness** mô tả khoảng thời gian cache có thể xem representation là mới đủ để dùng theo quy tắc, không hỏi origin mỗi lần. Nó không có nghĩa dữ liệu ở origin không thể đổi trong khoảng ấy.

Các header thường gặp:

| Header | Vai trò |
|---|---|
| `Date` | Thời điểm tạo HTTP response do server cung cấp |
| `Cache-Control: max-age=N` | Chỉ định freshness lifetime N giây |
| `Expires` | Thời điểm hết hạn tuyệt đối, nếu không bị directive ưu tiên ghi đè |
| `Age` | Ước tính thời gian response đã tồn tại trong các cache kể từ khi được tạo/validated |
| `ETag` / `Last-Modified` | Validator giúp kiểm tra bản stale còn dùng được không |

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=120
Age: 30
ETag: "catalog-v12"

```

Trong cách tính minh họa đơn giản, response đã có **ước tính tuổi 30 giây**, nên sẽ còn khoảng **90 giây** trong freshness lifetime 120 giây, trước khi xét các yếu tố tính tuổi và delay khác theo RFC 9111. Không coi phép trừ đơn giản này là thuật toán thay thế công thức tính `current_age` đầy đủ của chuẩn.

### 11.1. Expires so với max-age

```http
Cache-Control: max-age=120
Expires: Sun, 29 Nov 2026 11:00:00 GMT
```

Khi có `max-age` hợp lệ, nó thường có ưu tiên hơn `Expires` cho freshness lifetime. `Expires` vẫn hữu ích với các client/hệ thống cũ, nhưng không nên tạo hai giá trị mâu thuẫn mà không có lý do.

### 11.2. Heuristic freshness

Nếu response không có freshness rõ ràng, RFC 9111 cho phép **cache ước lượng freshness (heuristic)** trong những điều kiện giới hạn, đặc biệt với một số status cho phép heuristic caching. Cache có thể dựa trên `Last-Modified` và quy tắc triển khai.

**Không giả định “không có Cache-Control là tuyệt đối không cache” hoặc “không có Cache-Control thì được cache mãi”.** Kết quả tùy status, method, header, shared/private policy và các quy tắc mặc định. Với API nghiệp vụ quan trọng, nên gửi cache policy minh bạch, tránh dựa vào heuristic.

## 12. ETag, Last-Modified và 304: tái xác thực response đã lưu

Khi bản GET đã lưu stale, cache có thể gửi request **có điều kiện** để tránh tải lại toàn bộ body.

### 12.1. Conditional GET với If-None-Match

Giả sử cache có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-v12"
Cache-Control: public, max-age=60

{"count":42}
```

Khi cần kiểm tra:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

Nếu representation hiện tại vẫn khớp validator cho yêu cầu này:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60

```

**`304` không có response content.** Cache cập nhật metadata theo RFC 9111 và dùng representation body đã lưu khi phù hợp. Nó không cần server gửi JSON lần nữa.

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    Note over K: Đã lưu GET body + ETag v12, nay stale
    C->>K: GET /catalog
    K->>O: GET /catalog + If-None-Match v12
    O-->>K: 304 Not Modified + metadata
    Note over K: Cập nhật metadata, giữ body từ bản lưu hợp lệ
    K-->>C: 200 OK + body đã lưu
```

Một cache có thể đáp lại client bằng `200` cùng body đã lưu ngay cả khi nó vừa nhận `304` từ origin, vì **`304` phục vụ revalidation giữa cache và origin**, còn client nhận representation đầy đủ nếu cần. Nếu chính client gửi conditional GET với ETag, nó có thể trực tiếp nhận `304` và dùng bản lưu của mình.

### 12.2. If-Modified-Since và Last-Modified

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 09:30:00 GMT

```

Server có thể dùng `Last-Modified` để xác định representation có thay đổi không. So với ETag, mốc thời gian có thể có giới hạn độ phân giải và đồng hồ, vì vậy **ETag thường phù hợp hơn cho so sánh phiên bản chính xác**.

Trong conditional GET, khi cả `If-None-Match` và `If-Modified-Since` cùng có mặt, `If-None-Match` được ưu tiên theo quy tắc precondition. Không gộp hai cơ chế như thể chúng luôn được tính độc lập.

### 12.3. If-None-Match khác If-Match

| Header | Thường dùng khi | Ý nghĩa |
|---|---|---|
| `If-None-Match: "v12"` | GET/HEAD revalidation | Nếu representation không đổi, có thể nhận `304` |
| `If-Modified-Since` | GET/HEAD revalidation | Kiểm tra theo thời gian sửa đổi |
| `If-Match: "v12"` | PUT/PATCH/DELETE có điều kiện | Chỉ thực hiện nếu phiên bản hiện tại khớp ETag mạnh |
| `If-None-Match: *` | PUT create-only | Chỉ tạo khi target chưa có representation hiện tại, theo hợp đồng |

`If-Match` dùng **so sánh mạnh** của ETag; `If-None-Match` có **quy tắc so sánh yếu** cho điều kiện không khớp. Không dùng revalidation GET như một cách thay thế chống lost update cho thao tác ghi.

## 13. Vary và content negotiation: cùng URI chưa chắc cùng representation

Một URL có thể trả nhiều biến thể:

- `Accept: application/json` nhận JSON.
- `Accept: text/html` nhận HTML.
- `Accept-Language: vi` nhận tiếng Việt.
- `Accept-Language: en` nhận tiếng Anh.
- `Accept-Encoding: gzip` nhận body nén theo content coding được hỗ trợ.

Server có thể công bố:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language, Accept
Cache-Control: public, max-age=300

{"message":"Xin chào"}
```

**`Vary`** nói những request header nào đã tham gia lựa chọn representation. Cache phải áp dụng quy tắc so khớp các header được nêu khi chọn stored response cho một request mới.

Ví dụ:

```text
GET /greetings
  Accept-Language: vi
  → response tiếng Việt, Vary: Accept-Language

GET /greetings
  Accept-Language: en
  → response tiếng Anh

Nếu cache bỏ qua Vary, người dùng có thể nhận nhầm biến thể.
```

Không phải mọi trường hợp phân biệt user/tenant đều giải quyết được chỉ bằng `Vary`. Với dữ liệu riêng tư, vẫn cần authorization, cache key phù hợp và `Cache-Control: private` hoặc `no-store`. Không đưa mọi loại header vào `Vary` chỉ để “cho chắc”: nó làm phân mảnh cache và có thể gây hành vi không mong muốn.

### 13.1. Vary: * đặc biệt

`Vary: *` mang nghĩa không thể xác định điều kiện chọn representation bằng danh sách request header thông thường; cache không được dùng bản response ấy để đáp ứng request tiếp theo theo cách so khớp bình thường. Khi API cần cache có hiệu quả, nên thiết kế lựa chọn representation có thể mô tả bằng request header hữu hạn hoặc URI riêng.

### 13.2. Content-Type khác Accept

`Accept` là header request nói client muốn **response media type** nào. `Content-Type` trong request có body, ví dụ POST/PATCH, mô tả **media type của body gửi lên**. Response `Content-Type` mô tả body thực trả về. Không đánh đồng ba vai trò khi phân tích cache và content negotiation.

## 14. Status code nào thường đáng chú ý với cache?

Method không phải điều kiện duy nhất: **status** ảnh hưởng khả năng lưu và cách reuse response.

| Status | Quan hệ với cache |
|---|---|
| `200 OK` | Rất thường gặp với GET, có thể cache nếu các điều kiện thỏa |
| `203 Non-Authoritative Information` | Có quy tắc caching/heuristic theo chuẩn |
| `204 No Content` | Không có body, một số tình huống có thể cache theo method/status, nhưng không tạo representation body để đáp ứng GET đầy đủ |
| `206 Partial Content` | Có thể lưu/tái sử dụng **range response** theo quy tắc riêng |
| `301 Moved Permanently` | Thường cho phép heuristic caching theo chuẩn |
| `302 Found` | Có thể cache khi đủ điều kiện/freshness rõ ràng; không mặc định mọi trường hợp |
| `303 See Other` | Cần kiểm tra cache policy và ngữ nghĩa redirect; không mặc định như GET 200 |
| `304 Not Modified` | Dùng để làm mới metadata của response đã lưu; **không chứa body** |
| `307 Temporary Redirect` | Có thể cache theo điều kiện/freshness thích hợp |
| `308 Permanent Redirect` | Thường cho phép heuristic caching theo chuẩn |
| `404 Not Found` | **Có thể được cache**, thường gọi là negative caching, theo điều kiện |
| `405 Method Not Allowed` | Có các quy tắc heuristic caching của status, nhưng vẫn phải xét method và response |
| `410 Gone` | Có thể được cache theo điều kiện/status |
| `429 Too Many Requests` | Không được suy tự động cache từ status; xem directive và quy tắc áp dụng |
| `500/502/503/504` | Không tự kết luận “được cache vì có status”; xét rules và policy |

### 14.1. 404 không phải lúc nào cũng được hỏi origin lại ngay

Một response `GET /missing` trả `404 Not Found` có thể được cache. Do đó sau khi ứng dụng tạo một tài nguyên **đã từng bị 404**, client có thể còn nhận negative cache cũ nếu không có invalidation hoặc TTL thích hợp.

Ví dụ:

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=30

```

Một cache phù hợp có thể giữ response này trong khoảng freshness quy định. Khi debugging “vừa tạo xong nhưng GET còn 404”, hãy kiểm tra cache hit, TTL, URI và đường đi PUT/POST, không mặc định origin còn chưa tạo.

### 14.2. Redirect có thể bị cache

`301` và `308` có thể được lưu theo quy tắc, khiến client tiếp tục chuyển hướng đến URI mới ngay cả khi cấu hình origin thay đổi. `302` và `307` thường cần điều kiện freshness rõ ràng để được cache theo mong muốn. Thiết kế redirect cho tài nguyên cần xem xét thời gian hiệu lực, đặc biệt khi thay đổi hệ thống.

**Không kết luận rằng response 301/308 cacheable thì mọi method ở URI mới đều an toàn để retry.** Redirect có thể thay URI đích và đôi khi hành vi method khác nhau tùy status; caching redirect khác với idempotency của thao tác ghi.

## 15. Range requests: 206 Partial Content và việc ghép bản lưu

HTTP GET có thể yêu cầu một phần representation qua `Range`, hữu ích cho tải tệp lớn hoặc resume download.

```http
GET /videos/tutorial.mp4 HTTP/1.1
Host: media.example.com
Range: bytes=0-1023

```

Nếu server hỗ trợ range và đáp ứng:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 0-1023/8192
ETag: "video-v4"
Content-Length: 1024

...1024 octet đầu...
```

`206` **không phải một representation đầy đủ**. Cache có thể lưu partial response hoặc kết hợp nhiều range theo quy tắc của RFC 9111, nhưng phải xác minh validator và tính hợp lệ của các mảnh trước khi ghép. Không được lấy duy nhất 1024 byte đầu rồi trả như body đầy đủ cho một GET không có `Range`.

### 15.1. If-Range giúp tránh ghép phiên bản khác nhau

```http
GET /videos/tutorial.mp4 HTTP/1.1
Host: media.example.com
Range: bytes=1024-2047
If-Range: "video-v4"

```

`If-Range` yêu cầu server chỉ trả range nếu representation vẫn phù hợp validator; nếu không, server có thể trả toàn bộ representation mới theo quy tắc. Điều này giúp tránh ghép byte của hai phiên bản tệp khác nhau.

**Range là cơ chế đọc từng phần của GET**, không phải cho phép dùng `Content-Range` để ghi một phần bằng PUT thông thường. Hai chiều truyền dữ liệu có ngữ nghĩa khác nhau.

## 16. Redirect, cache và phương thức sau chuyển hướng

Một request GET có thể nhận redirect:

```http
GET /docs/latest HTTP/1.1
Host: docs.example.org

HTTP/1.1 301 Moved Permanently
Location: /docs/2026

```

Cache có thể lưu response chuyển hướng theo các điều kiện của status và cache policy. Client theo `Location` rồi gửi một GET mới tới URI đích; representation của URI mới có chính sách cache riêng.

| Redirect | Điều cần nhớ về method | Điều cần nhớ về cache |
|---|---|---|
| `301` | Di chuyển lâu dài; có ngoại lệ lịch sử khi chuyển POST thành GET ở một số client | Có thể cache theo quy tắc status |
| `302` | Tạm thời; một số client có hành vi chuyển POST thành GET theo lịch sử | Dùng freshness rõ ràng nếu cần cache |
| `303` | Thường dẫn client truy xuất kết quả bằng GET | Response ở URI kết quả có chính sách cache riêng |
| `307` | Theo redirect phải giữ method | Cache theo điều kiện thích hợp, không làm method ghi thành safe |
| `308` | Theo redirect phải giữ method | Có thể cache theo quy tắc status |

Một pattern quan trọng là **POST/Redirect/GET (PRG)**:

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 + response cache policy của đơn hàng
    Note over C: Refresh trang kết quả không tự lặp POST
```

**PRG không biến POST thành cacheable/idempotent.** Nó chỉ tách lệnh tạo/chỉnh sửa khỏi việc đọc kết quả bằng GET. Với dữ liệu đơn hàng cá nhân, GET response cần `private`/`no-store` hoặc policy phù hợp.

## 17. CORS preflight: OPTIONS có cache riêng nhưng không phải HTTP cache

Với request cross-origin từ trình duyệt, một số method/header yêu cầu **CORS preflight**. Browser có thể gửi:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

Server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Ở đây **`Access-Control-Max-Age`** hướng dẫn **CORS preflight cache** của browser theo Fetch Standard. Nó **không biến response OPTIONS thành cacheable theo HTTP Semantics** và không đồng nghĩa với `Cache-Control: max-age=600` của response GET.

| Cơ chế | Câu hỏi nó giải quyết | Header chính |
|---|---|---|
| HTTP cache GET | Có thể reuse representation của tài nguyên không? | `Cache-Control`, `ETag`, `Age`, `Vary` |
| CORS preflight cache | Browser có thể reuse kết quả kiểm tra chính sách cross-origin không? | `Access-Control-Max-Age` và CORS headers |
| Authorization của API | Caller có quyền đọc/ghi tài nguyên không? | Credentials, token, cookie và logic server |

**CORS preflight thành công không chứng minh PATCH thật đã cập nhật thành công**, và kết quả preflight cache không được dùng như một representation GET của tài nguyên.

## 18. HTTP/1.1, HTTP/2 và HTTP/3: cache semantics không đổi

Các phiên bản HTTP khác nhau về framing và kết nối, nhưng **ngữ nghĩa method, status, Cache-Control, ETag, Vary và caching cơ bản vẫn áp dụng**.

| Phiên bản | Hình thức thông điệp | Cache cần hiểu |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; framing bằng `Content-Length`, chunked hoặc quy tắc hợp lệ khác | Cache dựa vào method/URI/headers/status, không dựa vào một lần đọc TCP |
| **HTTP/2** | Pseudo-headers và HEADERS/DATA frames trên nhiều stream TCP | Cache dùng method `:method`, target `:scheme`/`:authority`/`:path` và response metadata |
| **HTTP/3** | HTTP trên QUIC streams/frames | Ngữ nghĩa caching giữ nguyên, không phụ thuộc packet QUIC |

Ví dụ request GET theo hình thức pseudo-header:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /catalog/products/42
accept = application/json
```

Response vẫn có `:status = 200` và các header caching tương ứng. HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked` của HTTP/1.1 để phân ranh giới body; thư viện HTTP nên xử lý framing.

### 18.1. TLS và proxy không tạo ra cache policy

HTTPS bảo vệ đường truyền, nhưng **không tự bảo đảm browser sẽ không lưu dữ liệu nhạy cảm**. Proxy không giải mã TLS end-to-end thông thường sẽ không thể áp dụng HTTP cache cho nội dung HTTPS bên trong tunnel, trừ khi có cơ chế chặn/giải mã hợp lệ; trong khi CDN/reverse proxy có thể kết thúc TLS ở edge rồi cache response theo cấu hình của hệ thống.

Một cache hit cũng không phải một lần request origin mới. Khi phân tích logs, cần đối chiếu tầng browser, CDN, reverse proxy và origin thay vì suy từ số lượng socket kết nối.

### 18.2. Lỗi kết nối khác status HTTP

- **DNS/TCP/QUIC/TLS/timeout trước response:** client không có HTTP status hợp lệ.
- **`304 Not Modified`:** có response HTTP, phục vụ revalidation, không có content.
- **`502/504` từ gateway:** có HTTP response từ intermediary; chưa đủ nói origin có hay không có representation mới.
- **Origin `200` nhưng CDN vẫn trả body cũ:** có thể do freshness, invalidation hoặc cache key cấu hình sai, không nhất thiết origin sai.

## 19. An toàn dữ liệu khi dùng shared/private cache

Cache có thể phục vụ nhiều người dùng. Sai cấu hình có thể làm dữ liệu của tài khoản A đến người dùng B, **dù GET là safe và idempotent**.

Các nguyên tắc:

1. **Dữ liệu công khai:** chỉ bật shared cache khi response được phép chia sẻ, cache key đầy đủ và headers phù hợp.
2. **Dữ liệu cá nhân:** cân nhắc `Cache-Control: private` hoặc `no-store`, và tránh cache chung chứa thông tin người dùng.
3. **Authorization:** shared cache nhận request có header `Authorization` phải tuân thủ các hạn chế lưu/tái sử dụng của RFC 9111; những directive cho phép chia sẻ có điều kiện không thay thế xác thực/phân quyền.
4. **Cookie:** sự có mặt của `Cookie` không tự động ngăn mọi HTTP cache theo chuẩn; endpoint vẫn phải xuất cache policy đúng để không lộ nội dung cá nhân.
5. **Vary và key:** dùng các điều kiện chọn representation thực sự cần thiết; đừng cache nhầm theo URI khi body phụ thuộc tenant, currency hoặc quyền.
6. **Query string:** URI có query parameter vẫn có thể được cache nếu đáp ứng quy tắc; đừng cho rằng query string tự bảo vệ dữ liệu nhạy cảm.
7. **Invalidation:** thao tác ghi cập nhật dữ liệu dùng chung có thể cần purge cả các trang danh sách, tổng hợp và biến thể, vượt phạm vi invalidation mặc định theo URI đích.
8. **Bảo vệ log:** cache header, URI và query có thể xuất hiện trong log; tránh nhúng password hoặc token vào URL.
9. **Kiểm tra Origin/CORS:** CORS điều khiển khả năng script cross-origin đọc response, **không thay thế** HTTP caching policy hay quyền truy cập.
10. **Giảm rủi ro stale:** với dữ liệu nhạy cảm về thời gian như số dư/giá giao dịch, quyết định TTL, revalidation và consistency theo hợp đồng nghiệp vụ.

### 19.1. Không coi no-store là giải pháp xóa dữ liệu vật lý

`Cache-Control: no-store` hướng dẫn cache không lưu theo HTTP. Nó **không yêu cầu** database, logging system, backup, browser download folder hoặc các thành phần ngoài HTTP cache xóa sạch dữ liệu vật lý. Nếu ứng dụng có chính sách xóa dữ liệu, cần triển khai và xác minh riêng.

## 20. Thực hành với cURL: quan sát status, cache headers và 304

Các domain `example.com`/`api.example.com` dưới đây chỉ để minh họa. Không giả định các endpoint tồn tại thật. Nên thử trên môi trường test được kiểm soát.

### 20.1. GET và quan sát response cache policy

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/catalog/products/42'
```

Đọc `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Date`, `Age` và status. **`-i` in headers và body**; nó không chuyển GET thành HEAD.

Để kiểm tra qua intermediary, có thể gọi hai lần và so sánh `Age` hoặc các header chẩn đoán mà CDN cung cấp theo triển khai. Tuy nhiên, **cURL thông thường không có browser HTTP cache tự động**, nên hai lệnh cURL độc lập có thể vẫn gửi hai request đến server/CDN dù response có `max-age`.

### 20.2. Conditional GET bằng ETag

```bash
# Giả sử GET trước đó trả ETag: "product-v3"
curl -i \
  -H 'If-None-Match: "product-v3"' \
  'https://api.example.com/catalog/products/42'
```

Nếu server nhận validator tương ứng với representation hiện tại, nó có thể trả `304 Not Modified` mà không có body. **cURL không tự có representation cached trước đó**, nên bạn phải tự giữ body từ GET trước nếu muốn quan sát nội dung.

### 20.3. HEAD chỉ đọc metadata

```bash
curl -I \
  'https://api.example.com/catalog/products/42'
```

`-I` gửi HEAD thật; `Content-Length` có thể mô tả body GET tương ứng, nhưng HEAD không tải body. Không nhầm với `curl -i`.

### 20.4. Request no-cache và no-store

```bash
curl -i \
  -H 'Cache-Control: no-cache' \
  'https://api.example.com/catalog/products/42'

curl -i \
  -H 'Cache-Control: no-store' \
  'https://api.example.com/catalog/products/42'
```

Đây là **request directives** do client gửi, không tự sửa response cache policy mà origin công bố. `no-cache` yêu cầu validation khi reuse theo quy tắc; `no-store` yêu cầu không lưu thông điệp liên quan. Kết quả cụ thể còn phụ thuộc cache, request path và cấu hình.

### 20.5. So sánh content negotiation

```bash
curl -i \
  -H 'Accept-Language: vi' \
  'https://api.example.com/greetings'

curl -i \
  -H 'Accept-Language: en' \
  'https://api.example.com/greetings'
```

Nếu origin chọn representation theo ngôn ngữ, kiểm tra `Vary: Accept-Language`. Nếu CDN/bộ cache dùng chung trả sai ngôn ngữ, nguyên nhân có thể là cache key hoặc `Vary` chưa được tôn trọng.

### 20.6. Debug đường đi và redirect

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/docs/latest'
```

`-v` giúp quan sát connection, request/response headers và redirect. Không mặc định `-L` khi cần phân tích từng response `3xx`; nếu theo redirect, xem URI mới và cache policy của cả redirect lẫn representation đích.

Trong Windows PowerShell 5.1, có thể dùng `curl.exe` để gọi cURL thực thay vì alias `curl`. Dấu `\` nối dòng trong ví dụ dùng shell Unix; với PowerShell, dùng cú pháp phù hợp hoặc viết lệnh thành một dòng.

## 21. Java HttpClient (Java 11+): conditional GET và reuse body đã lưu

`java.net.http.HttpClient` giúp gửi request, đọc response status/headers và điều kiện cache, nhưng **không nên giả định JDK HttpClient tự cung cấp một browser-like persistent HTTP cache cho ứng dụng**. Ví dụ dưới đây **tự giữ representation và ETag trong bộ nhớ** để minh họa revalidation.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ConditionalGetExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        URI uri = URI.create(
                "https://api.example.com/catalog/products/42");

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest initial = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                initial,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (first.statusCode() != 200) {
            System.out.println("GET thất bại: " + first.statusCode());
            return;
        }

        String storedBody = first.body();
        String etag = first.headers().firstValue("ETag").orElse(null);
        System.out.println("Initial body: " + storedBody);
        System.out.println("Cache-Control: "
                + first.headers().firstValue("Cache-Control").orElse("(absent)"));

        if (etag == null) {
            System.out.println("Không có ETag để gửi conditional GET.");
            return;
        }

        HttpRequest validation = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("If-None-Match", etag)
                .GET()
                .build();

        HttpResponse<String> next = client.send(
                validation,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (next.statusCode() == 304) {
            // 304 không có body; dùng lại bản đã lưu sau validation hợp lệ.
            System.out.println("Body giữ lại: " + storedBody);
        } else if (next.statusCode() == 200) {
            storedBody = next.body();
            System.out.println("Body mới: " + storedBody);
        } else {
            System.out.println("Status cần xử lý: " + next.statusCode());
        }
    }
}
```

**Giải thích:**

- `.GET()` chọn method GET, có ngữ nghĩa cacheability.
- ETag ở response đầu được dùng trong `If-None-Match` của request tiếp theo.
- `304` **không có JSON body mới**; ví dụ giữ `storedBody` đã lưu. Nếu nhận `200`, dùng body mới.
- `Redirect.NEVER` giúp quan sát redirect thay vì tự theo sang URI mới không được kiểm tra.
- `Cache-Control` được in để phân tích; ví dụ **chưa phải cache implementation đầy đủ**: nó không tự tính freshness, `Age`, `Vary`, authentication, `no-store` hoặc eviction. Với thực tế, phải có cache đúng chuẩn hoặc dùng thư viện/hệ thống phù hợp.
- Khi `client.send(...)` ném `IOException`/`InterruptedException` trước response, chưa có status HTTP để phân tích; không tự gọi đó là `500`.

Dùng domain `example.com` trong code chỉ để minh họa cú pháp; kết quả thực phụ thuộc một API do bạn kiểm soát. Không lưu dữ liệu nhạy cảm ở `storedBody` trên thực tế nếu cache policy không cho phép.

### 21.1. HEAD và phản hồi không có content

Nếu muốn quan sát HEAD bằng Java:

```java
HttpRequest head = HttpRequest.newBuilder()
        .uri(uri)
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<Void> meta = client.send(
        head, HttpResponse.BodyHandlers.discarding());

System.out.println(meta.statusCode());
System.out.println(meta.headers()
        .firstValue("ETag").orElse("(absent)"));
```

Đoạn này dùng lại biến `uri` và `client` từ ví dụ trên. Response HEAD không có body, nhưng vẫn có status và metadata. **Không lấy một response HEAD đơn lẻ để tạo body GET chưa từng được tải**.

## 22. Quy trình chẩn đoán cache theo method

Khi client phản ánh “dữ liệu cũ”, “không cache được” hoặc “cache nhầm người”, thực hiện các bước:

1. **Xác định method thật**: GET/HEAD hay POST/PUT/PATCH/DELETE/OPTIONS? Đừng suy method từ tên endpoint.
2. **Kiểm tra target URI và cache key**: scheme, authority, path, query có đúng không? Có biến thể theo `Vary`?
3. **Đọc status trước**: `200`/`206`/`304`/`404`/redirect? Body có thực sự đầy đủ không?
4. **Đọc response directives**: `Cache-Control` có `no-store`, `private`, `no-cache`, `max-age`, `s-maxage` không?
5. **Tính freshness đúng**: `Age`, `Date`, `Expires` và thời điểm phát sinh response có nghĩa gì? Có bị stale?
6. **Kiểm tra validators**: `ETag`, `Last-Modified`, `If-None-Match`; `304` có được ghép với đúng body đã lưu?
7. **Kiểm tra quyền và dữ liệu cá nhân**: shared cache có thấy `Authorization`/cookie? Có làm lộ representation của user khác?
8. **Nếu POST/PATCH được kỳ vọng cache**: có **freshness rõ ràng** và `Content-Location` **bằng URI đích**, response có thật sự là representation của URI ấy không?
9. **Nếu vừa có PUT/PATCH/POST/DELETE**: cache có quan sát response non-error và invalidated URI tương ứng? Có nhiều URL phụ thuộc hoặc nhiều CDN?
10. **Nếu có redirect**: có cache ở `301/308` cũ, URI mới, vòng redirect hoặc method đổi không?
11. **Nếu có proxy/CDN**: xác định cache layer nào trả kết quả, đường request ghi có đi qua layer đó không?
12. **Nếu lỗi kết nối**: có HTTP response chưa hay chỉ timeout/TLS? Không nhầm `502/504` của gateway với trạng thái ứng dụng của origin.

### Bảng lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra và khắc phục |
|---|---|---|
| GET trả bản cũ dù origin đã cập nhật | Cache còn fresh hoặc invalidation không tới CDN | Kiểm tra TTL, `Age`, purge, đường đi request ghi |
| GET luôn gọi origin | `no-store`, `no-cache`, stale/revalidation hoặc cache không hỗ trợ | Đọc response directives và thực tế cache hit/miss |
| Browser cache nhưng cURL gọi lại vẫn tải mạng | cURL không có browser cache tự động | Phân biệt browser cache với network/CDN cache |
| `304` mà client báo không có JSON | Client không giữ representation đã cache | Kết hợp 304 với body lưu hợp lệ hoặc lấy GET đầy đủ |
| `HEAD 200` bị hiểu là đã tải file | HEAD không có response content | Không parse body, chỉ đọc metadata |
| POST có `max-age` nhưng không dùng được cho GET | Thiếu/mismatch `Content-Location` hoặc không phải representation của target | Kiểm tra hai điều kiện đặc biệt và hợp đồng |
| PATCH trả `204` nhưng kỳ vọng cache body mới | `204` không có body | GET lại hoặc server trả representation theo hợp đồng |
| PUT response có `max-age` nhưng không cache được | PUT response không cacheable | Dùng GET/HEAD với cache policy phù hợp |
| OPTIONS preflight được browser reuse | Nhầm preflight cache với HTTP cache | Đọc `Access-Control-Max-Age` riêng |
| GET tiếng Anh nhận bản tiếng Việt | Thiếu hoặc bị bỏ qua `Vary: Accept-Language` | Sửa origin header/cache key |
| GET user B nhận dữ liệu user A | Shared cache lưu representation cá nhân | Sửa authorization, `private`/`no-store`, key và CDN config |
| GET sau tạo mới còn `404` | Negative caching của 404 trước đó | Kiểm tra TTL, purge/invalidation và origin |
| Download dùng `Range` nhận dữ liệu sai | Ghép partial responses khác phiên bản | Kiểm tra `206`, `Content-Range`, ETag/`If-Range` |
| Redirect vĩnh viễn vẫn trỏ URL cũ | `301/308` có thể được cache | Kiểm tra cache redirect và policy chuyển đổi |
| GET trả `504` khi `only-if-cached` | Không có stored response dùng được | Tìm bản phù hợp hoặc bỏ ràng buộc only-if-cached |
| Lỗi DNS/TLS bị gọi là HTTP 500 | Không có response HTTP từ server | Phân biệt transport error với HTTP status |

## 23. Tình huống tự kiểm tra

**Câu 1.** GET nhận `Cache-Control: no-store`. Có thể nói “method GET không cacheable” không?

*Đáp án:* Không. GET có ngữ nghĩa cacheability, nhưng **response cụ thể** có chỉ dẫn không lưu, nên cache không được lưu theo quy tắc.

**Câu 2.** Một response GET có `Cache-Control: no-cache`. Cache có được giữ nó trên đĩa không?

*Đáp án:* Có thể lưu, nhưng phải revalidate thành công trước khi dùng lại. `no-cache` không đồng nghĩa `no-store`.

**Câu 3.** HEAD trả `200`, `Content-Length: 5242880` và không có body. Có lỗi gì không?

*Đáp án:* Không. Content-Length có thể mô tả body GET tương ứng; response HEAD không gửi content. Cache không được dùng HEAD metadata đơn lẻ thay cho body GET.

**Câu 4.** PUT trả `204` kèm `Cache-Control: max-age=600`. Có thể cache PUT response để trả GET trong 10 phút không?

*Đáp án:* Không. Response PUT không cacheable theo HTTP Semantics. PUT thành công còn có thể vô hiệu hóa bản GET cache cũ ở URI đích.

**Câu 5.** POST trả `200` với `Cache-Control: max-age=60` nhưng không có `Content-Location`. Đủ điều kiện dùng response ấy cho GET không?

*Đáp án:* Không đủ điều kiện đặc biệt của POST. Cần freshness rõ ràng và `Content-Location` bằng target URI, cùng các quy tắc caching khác.

**Câu 6.** Response POST thỏa điều kiện cache riêng và đã lưu. Có thể dùng nó để bỏ qua POST thứ hai giống hệt không?

*Đáp án:* Không. Ngoại lệ cho phép dùng representation đã cache để đáp ứng **GET/HEAD sau này**, không cho phép tự đáp ứng POST lặp. POST không idempotent mặc định.

**Câu 7.** PATCH trả representation mới với `Content-Location` trùng URI đích và freshness rõ ràng. Cache có thể dùng representation ấy cho method nào?

*Đáp án:* GET hoặc HEAD sau đó theo điều kiện RFC 5789/9111, không dùng để đáp ứng một PATCH mới.

**Câu 8.** OPTIONS là safe/idempotent. Vậy browser HTTP cache có thể reuse OPTIONS response nhờ `Access-Control-Max-Age`?

*Đáp án:* Không theo cơ chế HTTP response cache. `Access-Control-Max-Age` điều khiển **CORS preflight cache riêng** theo Fetch, không biến OPTIONS thành cacheable theo HTTP Semantics.

**Câu 9.** GET nhận `304 Not Modified`, response không có body. Client có cần tải lại toàn bộ JSON không?

*Đáp án:* Nếu có representation lưu hợp lệ tương ứng validator, có thể dùng lại body đã lưu sau khi cập nhật metadata theo quy tắc; nếu không có bản body, không thể tạo JSON từ `304`.

**Câu 10.** Một response `GET /missing` là `404 Not Found`. Nó có thể được cache không?

*Đáp án:* Có thể, theo quy tắc/status và cache policy. Đó là **negative caching**; cần xét TTL/invalidation khi tài nguyên được tạo về sau.

**Câu 11.** Hai GET cùng URI nhưng có `Accept-Language` khác nhau. Cache có được trả cùng body không?

*Đáp án:* Chỉ khi representation phù hợp theo `Vary` và quy tắc chọn representation. Nếu server chọn nội dung theo ngôn ngữ và gửi `Vary: Accept-Language`, cache cần tôn trọng điều kiện này.

**Câu 12.** Một PUT cập nhật sản phẩm đi thẳng origin, nhưng GET được CDN cache. HTTP có tự thông báo mọi CDN toàn cầu phải purge không?

*Đáp án:* Không. Cache chỉ có thể tự invalidated theo request/response nó quan sát hoặc cơ chế purge riêng. Cần thiết kế phối hợp cache layers.

**Câu 13.** Một response có `Cache-Control: private, max-age=60`. Shared CDN có thể lưu cho nhiều user không?

*Đáp án:* Không theo quy tắc private; cache riêng có thể lưu nếu các điều kiện khác thỏa. Dữ liệu cá nhân cần chính sách quyền phù hợp.

**Câu 14.** `GET /video` trả `206 Partial Content` cho byte 0–1023. Có thể dùng 1024 byte đó để đáp ứng GET toàn bộ 8192 byte không?

*Đáp án:* Không. Chỉ là một phần representation; việc lưu/ghép range cần tuân thủ quy tắc validator và partial response.

**Câu 15.** Client gửi `GET` với `If-None-Match: "v12"`, origin trả `304`. Có thể kết luận origin vừa cập nhật trạng thái nghiệp vụ không?

*Đáp án:* Không. Đây là cache validation của phương thức đọc; `304` không chứa representation mới và không yêu cầu cập nhật nghiệp vụ.

**Câu 16.** Hai request GET giống URI, response khác nhau theo quyền user. Có thể dùng `Cache-Control: public` với một key chỉ gồm URI được không?

*Đáp án:* Không nên: có nguy cơ rò rỉ dữ liệu. Phải thiết kế authorization, private/shared policy và key/variant đúng với representation, hoặc dùng `no-store`.

**Câu 17.** Một response 301/308 có thể được cache, nhưng API vừa chuyển URL đích. Tại sao client vẫn dùng URL cũ?

*Đáp án:* Browser/cache có thể giữ redirect lâu dài theo freshness/heuristic. Cần kiểm tra cache redirect và chính sách thay đổi URI.

**Câu 18.** GET lỗi chứng chỉ TLS trước khi nhận HTTP response. Có thể gọi đó là `HTTP 500` rồi xử lý bằng HTTP cache policy không?

*Đáp án:* Không. Đây là lỗi bảo mật/kết nối trước response HTTP. Không có status HTTP hợp lệ để phân tích caching.

## 24. Ghi nhớ để áp dụng

**“Cacheable” không phải một công tắc bật/tắt chỉ phụ thuộc tên method.** GET và HEAD có ngữ nghĩa caching tiêu chuẩn; POST có ngoại lệ với **freshness rõ ràng và `Content-Location` bằng target URI**, còn PATCH có điều kiện tương tự theo RFC 5789. **PUT, DELETE, OPTIONS, TRACE và CONNECT không có response cacheable theo HTTP Semantics**; OPTIONS preflight có **cache riêng của CORS**, không phải HTTP cache thông thường.

Muốn biết một response được phục vụ từ cache hay không, đọc **method + target URI + status + Cache-Control + Age + ETag/Last-Modified + Vary + các điều kiện quyền**. Một bản lưu có thể còn fresh, đã stale nhưng revalidate được, hoặc không được lưu vì `no-store`/`private` hay các giới hạn khác. `304 Not Modified` không có body mà giúp tái sử dụng representation đã lưu; `404` và redirect cũng có những tình huống cache được.

Khi có request unsafe thành công như POST/PUT/PATCH/DELETE, cache **quan sát được request/response** phải invalidated những URI phù hợp theo RFC 9111, nhưng nhiều tầng CDN/ứng dụng có thể cần purge hoặc đồng bộ riêng. Đừng dùng tính safe/idempotent để suy cacheability; đừng dùng cache như cơ chế chống gửi trùng POST/PATCH; và đừng coi response GET cacheable là giấy phép lưu/chia sẻ dữ liệu cá nhân.

Trong hành trình client-server, caching là sự kết hợp của **HTTP method semantics**, **response metadata**, **trạng thái cache**, **quyền truy cập** và **kiến trúc đường truyền**. Thiết kế đúng giúp giảm latency và băng thông mà không đánh đổi tính đúng đắn hoặc an toàn thông tin.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, mục 9.2.3 Methods and Caching](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.3): phương thức và khả năng lưu response.
- [RFC 9110 — mục 9.3.1 GET](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.1), [mục 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2) và [mục 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3): GET/HEAD cacheability và điều kiện đặc biệt của POST.
- [RFC 9110 — mục 9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4), [mục 9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5) và [mục 9.3.7 OPTIONS](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.7): response không cacheable và method semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): điều kiện lưu, freshness, revalidation, Age, Vary, shared cache, invalidation.
- [RFC 9111 — mục 4.3 Validation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.3) và [mục 4.4 Invalidation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4): conditional GET/HEAD và unsafe-method invalidation.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): điều kiện cache đặc biệt của PATCH response.
- [RFC 7233 / RFC 9110 — Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14): range/`206 Partial Content` và validators.
- [Fetch Standard — CORS-preflight cache](https://fetch.spec.whatwg.org/): `Access-Control-Max-Age` và preflight cache riêng của browser.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cơ chế truyền không thay ngữ nghĩa cache của HTTP.
