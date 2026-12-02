# Khóa lưu đệm: phương thức, địa chỉ đích và các chiều được lựa chọn

Hai người cùng gọi `GET /catalog`. Người thứ nhất yêu cầu tiếng Việt, người thứ hai yêu cầu tiếng Anh. Nếu máy chủ trả hai nội dung khác nhau nhưng CDN chỉ lưu theo path `/catalog`, người thứ hai có thể nhận nhầm bản tiếng Việt. Một trường hợp nguy hiểm hơn: hai người gọi `GET /account`, máy chủ tạo JSON theo phiên đăng nhập, nhưng shared cache dùng chung một khóa `/account`. Khi đó cache có thể phát dữ liệu của người A cho người B.

**Vấn đề không phải lúc nào cũng nằm ở TTL hay việc cache đã lưu đúng cách. Vấn đề có thể nằm ở khóa dùng để *chọn* một response đã lưu.**

Trong HTTP caching, **cache key (khóa lưu đệm)** biểu thị những thông tin dùng để tìm và phân biệt stored responses. Theo mô hình giao thức, *primary cache key* gắn với **request method và target URI**; khi response khai báo `Vary`, các **request header fields được chọn** còn tham gia phân biệt representations. Một CDN có thể có custom cache keys và partitions riêng, nhưng mọi tối ưu phải bảo toàn ngữ nghĩa request và ranh giới bảo mật.

Bài thuộc chương **Bộ nhớ đệm**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Khi tìm hiểu hành trình HTTP request–response, ta cần đọc cả URL, method, headers, status, content, redirect, content negotiation, HTTP/1.1–HTTP/3 và connection. Bài này đi sâu vào đề tài **“Khóa lưu đệm: phương thức, địa chỉ đích và các chiều được lựa chọn”**: một response được tìm bằng khóa nào, khi nào `Vary` tạo thêm chiều lựa chọn, những tối ưu normalization nào có thể gây sai dữ liệu, và làm thế nào kiểm chứng trên hệ thống thực.

## 1. Mục tiêu và mô hình khái niệm

Sau khi học, bạn có thể:

1. Nêu rõ **primary key** của HTTP cache theo mô hình method + target URI, và **secondary selection** do `Vary` ảnh hưởng.
2. Giải thích tại sao **scheme, authority/host, port, path và query** đều có thể quan trọng; URL fragment không tới origin qua HTTP.
3. Phân biệt việc **lưu một response** với **chọn đúng response đã lưu** và **quyết định có được reuse hay chưa**.
4. Phân tích `Vary: Accept-Language`, `Vary: Accept-Encoding`, `Vary: Accept` và `Vary: *`, cùng ảnh hưởng của content negotiation.
5. Đánh giá custom cache keys: query parameter filtering/sorting, header allowlists, cookie/tenant partitions, path normalization, redirects và cache poisoning.
6. Phân biệt **tăng hit ratio có lợi** với **gộp nhầm các requests không tương đương**.
7. Thực hành đối chiếu response headers, ETag/conditional GET bằng `curl` và một Java HTTP server mô phỏng các biến thể.
8. Dùng checklist để điều tra cache MISS, sai ngôn ngữ/encoding, lộ dữ liệu giữa users và origin load không giảm.

### 1.1. Khóa lưu đệm là gì?

Một HTTP response cache muốn tái sử dụng content phải giải quyết ba câu hỏi theo thứ tự:

| Quyết định | Câu hỏi | Yếu tố quan trọng |
| --- | --- | --- |
| **Store eligibility** | Response mới có được lưu ở cache này không? | Method, status, `Cache-Control`, shared/private scope, `Authorization` |
| **Stored response selection** | Request mới tương ứng với entry/variant nào? | Method, target URI, `Vary`, cache partition và policy phù hợp |
| **Reuse eligibility** | Entry đã tìm thấy có được dùng để đáp request lúc này không? | Freshness, `Age`, `no-cache`, request directives, validation `ETag`/`304`, access-control |

**Có cache key phù hợp chưa đủ để trả response.** Một stored response có thể đã stale hoặc phải validate; ngược lại một entry còn fresh nhưng **khóa/variant sai** thì không được dùng cho request mới.

### 1.2. Mô hình primary key và secondary matching

```mermaid
flowchart TD
    A["Request mới"] --> B["Xác định method + target URI"]
    B --> C{"Có ứng viên stored response?"}
    C -- "Không" --> MISS["MISS: gọi upstream"]
    C -- "Có" --> D["So khớp headers do Vary chỉ định"]
    D --> E{"Có variant phù hợp?"}
    E -- "Không" --> MISS
    E -- "Có" --> F{"Được reuse theo freshness/directives?"}
    F -- "Fresh, hợp lệ" --> HIT["Cache HIT: trả stored representation"]
    F -- "Cần validation" --> V["Conditional request / xử lý upstream"]
    V --> G{"Upstream response"}
    G -- "304 hợp lệ" --> H["Giữ body cũ + cập nhật metadata"]
    G -- "200/khác" --> I["Xét lưu response mới"]
```

Ví dụ cùng URI:

```text
Primary candidate:
  method = GET
  target URI = https://api.example.com/catalog

Stored variants:
  Accept-Language: vi → tiếng Việt
  Accept-Language: en → tiếng Anh

Điều kiện reuse:
  đúng variant + đủ fresh hoặc đã revalidate đúng
```

`Vary` không nhất thiết làm cache tạo một chuỗi ký tự composite key giống nhau ở mọi sản phẩm. Đây là **ngữ nghĩa chọn stored response**: nếu field nằm trong `Vary` của stored response, request mới phải matching theo quy tắc trước khi reuse.

### 1.3. Vì sao không nên đồng nhất key với “một hash bất kỳ”?

Các implementations có thể hash method/URL/header dimensions để lookup hiệu quả. Nhưng **hash value chỉ là cách lưu trữ nội bộ**. Những điều quyết định tính đúng là:

- Những **input nào** được dùng để phân biệt resources/representations?
- Những **input nào bị chuẩn hóa hoặc bỏ đi**?
- Một entry có thể được **reuse giữa users/tenants** hay không?
- Có tôn trọng `Vary` và những điều kiện HTTP caching khác không?
- Nếu có collision hoặc key normalization sai, nó có thể trả **sai body/status** cho một request khác không?

Không nên gọi `ETag` là cache key. `ETag` thường là **validator của một selected representation**, dùng trong revalidation, không thay thế method, URI hay các chiều `Vary`.

## 2. Primary cache key: method + target URI

### 2.1. Target URI không chỉ là path

Theo ngữ nghĩa HTTP, **target URI** xác định tài nguyên mà request nhắm tới. Một URI tuyệt đối có thể được hình dung:

```text
scheme://authority/path?query#fragment
  |        |       |    |      |
 https   host:port path query   fragment
```

Trong HTTP request target, fragment `#fragment` **không được gửi tới origin như một phần của target URI được yêu cầu**. Ngược lại, scheme, authority (host và port khi có), path và query có thể ảnh hưởng đến resource và representation.

| Thành phần | Ví dụ | Vì sao quan trọng với cache? |
| --- | --- | --- |
| Scheme | `http` / `https` | Hai URIs không mặc nhiên là cùng resource; HTTPS cũng gắn trust boundary |
| Host/authority | `api.example.com` / `other.example.com` | Virtual hosts/tenants có thể trả content khác |
| Port | `443` / `8443` | Có thể định vị origin/service khác |
| Path | `/catalog` / `/offers` | Thường chọn resource/route khác |
| Query | `?page=1` / `?page=2` | Có thể thay đổi filtering, sorting, identity, signature |
| Fragment | `#reviews` | Thường chỉ phục vụ navigation client; không tham gia HTTP request target |

Ví dụ:

```http
GET /catalog?page=1 HTTP/1.1
Host: api.example.com

```

Không được tái sử dụng tùy tiện cho:

```http
GET /catalog?page=2 HTTP/1.1
Host: api.example.com

```

vì application có thể trả hai trang dữ liệu khác nhau. **“Cùng path” không đồng nghĩa “cùng target URI”.**

### 2.2. HTTP/1.1 và HTTP/2/HTTP/3 biểu diễn target khác nhau

Trong HTTP/1.1 origin-form, request line thường chứa path/query và `Host` cung cấp authority:

```http
GET /v1/products?sort=price HTTP/1.1
Host: shop.example.com

```

Trong HTTP/2 và HTTP/3, các **pseudo-header fields** biểu diễn các thành phần như:

```text
:method: GET
:scheme: https
:authority: shop.example.com
:path: /v1/products?sort=price
```

Không được lấy mỗi `:path` làm khóa toàn cục bỏ qua authority. Hai hosts cùng trỏ tới một IP/CDN edge vẫn có thể là hai origins khác nhau. Tương tự, các tên `:scheme`/`:authority` là fields ở wire representation, **không phải HTTP headers bình thường mà ứng dụng có thể thay tùy ý**.

HTTP/2 HPACK và HTTP/3 QPACK nén **header blocks** trên đường truyền, không tự thay đổi semantics của target URI và HTTP cache key.

### 2.3. Method khác nhau không được gộp tùy tiện

`GET /orders/42` yêu cầu retrieval; `DELETE /orders/42` yêu cầu xóa theo semantics. Một cache chỉ nhìn URI rồi dùng GET `200` cũ để “đáp” DELETE sẽ **không thực hiện mutation**.

| Request method | Vai trò khi xét cache |
| --- | --- |
| **GET** | Trường hợp retrieval và cached response reuse phổ biến nhất |
| **HEAD** | Có thể sử dụng/đánh giá cached metadata theo điều kiện; response không có content |
| **POST** | Có điều kiện caching theo HTTP nhưng không mặc định như GET; không dùng response GET để giả lập POST |
| **PUT/DELETE** | Unsafe methods; cache phải xét invalidation và không dùng GET body để trả thay mutation |
| **PATCH** | Semantics update; cacheability không tự có chỉ vì trả `200` |
| **OPTIONS** | Semantics riêng; không coi như GET để chọn representation |

Một số HTTP caching implementations có thể tối ưu handling của GET/HEAD theo quy tắc, nhưng **không được bỏ phân biệt method vô điều kiện**.

### 2.4. Phân biệt key với request body

Một câu hỏi thường gặp: “Cùng `POST /search` nhưng body query khác nhau, vậy cache key có tự bao gồm body không?”

**Không nên giả định HTTP cache chuẩn tự dùng JSON request body làm primary key.** Primary lookup dựa trên method và target URI; caching của POST có điều kiện riêng và yêu cầu thiết kế rõ. Nếu dùng caching đặc thù cho response POST, hệ thống có thể xây custom key dựa vào request body hash được chuẩn hóa **trong phạm vi implementation có kiểm soát**, nhưng đó là thiết kế ngoài cách lookup phổ biến của GET caches. Không được tái sử dụng response POST của body A cho body B chỉ vì URL giống nhau.

**Nếu search filters cần được cache qua HTTP**, một API GET với query parameters được định nghĩa rõ có thể dễ bảo đảm matching hơn — nhưng URL length, dữ liệu nhạy cảm trong query, semantics và chính sách API vẫn phải được cân nhắc.

## 3. Query string là một phần của resource identity

### 3.1. Query ảnh hưởng nội dung phải nằm trong phân biệt key

Ví dụ:

```text
GET /products?category=phone&page=1
GET /products?category=phone&page=2
GET /products?category=laptop&page=1
GET /products?category=phone&page=1&sort=price
```

Nếu server dùng các parameters ấy để chọn data, **gộp tất cả dưới `/products` sẽ trả sai kết quả**, dù hit ratio có vẻ tăng.

### 3.2. Tracking parameters có thể được loại khỏi custom key không?

Đôi khi một CDN cho phép bỏ `utm_source`, `utm_campaign` hoặc parameters chỉ dùng analytics khỏi **cache key**, để nhiều URL variants dùng cùng stored body.

Điều này **chỉ an toàn** khi:

1. Origin thực sự **không thay đổi representation** theo parameter bị loại.
2. Parameter không ảnh hưởng authorization, locale, experiment assignment, redirect, rate limiting logic hoặc signed URL.
3. Query normalization/forwarding giữa CDN và origin nhất quán; request forwarded vẫn không dẫn đến những biến thể nội dung khác.
4. Có tests về giá trị lạ, thiếu/vượt số lần parameter, encoding và thứ tự.
5. Cache policy được áp cho đúng endpoint, không dùng quy tắc bỏ query toàn cục.

**Không dùng danh sách “tracking parameter” đoán mò** khi một tham số hiện ảnh hưởng response content hoặc quyền truy cập.

### 3.3. Thứ tự, lặp lại và encoding của parameters

Các URIs sau nhìn “gần giống” nhưng **có thể** được application diễn giải khác:

```text
/search?tag=a&tag=b
/search?tag=b&tag=a
/search?tag=a
/search?tag=a&tag=a
/search?q=a+b
/search?q=a%20b
/search?q=%2F
/search?q=/
```

Một số frameworks coi thứ tự các `tag` có ý nghĩa; một số giữ first/last duplicate value; dấu `+` và `%20` có thể được diễn giải khác tùy parsing context. Percent-encoding, Unicode normalization và case sensitivity cũng có ranh giới riêng.

**Đừng sort, deduplicate, lower-case hoặc decode query tùy tiện trước khi tạo cache key** trừ khi contract application xác nhận những biến thể được chuẩn hóa sẽ tạo **cùng representation** và cùng quyền truy cập.

### 3.4. Signed URLs và token trong query

Một URL như:

```text
/download?id=42&expires=...&signature=...
```

có thể chứa parameters quyết định **quyền đọc hoặc hạn dùng**. CDN loại `signature`/`expires` khỏi key một cách không kiểm soát có thể làm tài nguyên được dùng chung qua các requests không tương đương.

Cần thiết kế:

- Xác minh chữ ký/quyền trước khi cache hoặc trước mỗi lần reuse theo contract.
- Giới hạn phạm vi nội dung được chia sẻ và TTL không vượt các ràng buộc quyền truy cập.
- Không ghi token/signed URLs nhạy cảm nguyên văn vào logs, dashboards hoặc học liệu.
- Có cách revoke/invalidate rõ ràng nếu quyền có thể bị thu hồi.

**Một custom key có thể đúng về mặt hiệu năng nhưng sai về mặt bảo mật.** Kết quả phải đánh giá theo cả hai.
## 4. `Vary`: các chiều lựa chọn của secondary cache key

Target URI thường chưa đủ để nhận diện **representation**. Cùng `GET /catalog`, server có thể trả JSON/HTML khác nhau, ngôn ngữ khác nhau hoặc content được nén theo cách khác. **`Vary`** là response header thông báo **những request header fields ảnh hưởng lựa chọn representation**, để cache chỉ dùng stored response với request matching phù hợp.

### 4.1. Ngôn ngữ là một ví dụ dễ quan sát

Request đầu:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
ETag: "catalog-vi-v7"

{"title":"Danh mục"}
```

Request sau:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: en

```

Nếu cache chỉ có variant vi, **không được dùng nó làm matching representation** cho request en theo `Vary`. Cache có thể tìm variant en khác; nếu không có, nó phải xử lý MISS/forward theo policy.

```mermaid
sequenceDiagram
    participant V as Browser vi
    participant E as CDN shared cache
    participant O as Origin
    participant N as Browser en
    V->>E: GET /catalog, Accept-Language: vi
    E->>O: MISS: GET vi
    O-->>E: 200 + Vary: Accept-Language + body vi
    E-->>V: 200 + body vi
    N->>E: GET /catalog, Accept-Language: en
    E->>E: Stored variant vi không matching
    E->>O: GET en
    O-->>E: 200 + body en + Vary
    E-->>N: 200 + body en
    V->>E: GET vi lần nữa
    E-->>V: Fresh HIT + body vi
```

Sơ đồ giả định một CDN hỗ trợ storing cả hai variants và entries còn fresh; không có nghĩa tất cả CDN implementations tự động cấu hình `Vary` giống nhau trong mọi trường hợp.

### 4.2. Những headers thường được dùng làm chiều `Vary`

| Request header | Chiều lựa chọn | Response cần khớp theo nguyên tắc |
| --- | --- | --- |
| `Accept-Encoding` | `gzip`, `br`, `identity` | Content coding mà client chấp nhận |
| `Accept-Language` | `vi`, `en`, ... | Ngôn ngữ representation |
| `Accept` | `application/json`, `text/html` | Media type representation |
| `User-Agent` (nếu origin thực sự chọn theo nó) | Biến thể dựa theo client | Cần cân nhắc cardinality cực lớn và chính sách an toàn |
| Custom request header theo contract | Device type, API feature variant... | Chỉ dùng nếu server xác định rõ semantics, trust và key behavior |
| `Authorization` hoặc `Cookie` | Có thể ảnh hưởng body theo identity | **Không dùng `Vary` đơn độc thay việc chặn shared caching dữ liệu riêng tư** |

**Không thêm `Vary` tràn lan.** Một field có nhiều giá trị (ví dụ raw `User-Agent`) có thể làm số lượng variants phình to và hit ratio thấp. Chỉ nên đưa field vào `Vary` khi nó thực sự ảnh hưởng representation hoặc bắt buộc phân biệt theo contract.

### 4.3. `Vary` nằm trên response, dùng để xét request sau

Response:

```http
Vary: Accept-Language, Accept-Encoding
```

Có nghĩa cache cần xét các request fields đó của request mới so với request gắn với stored response khi chọn representation. **Không phải** một yêu cầu client phải tự gửi header `Vary` trên request, và không phải một thông điệp “origin tự cache response”.

Ví dụ có hai biến thể:

```text
GET /article
  Accept-Language: vi
  Accept-Encoding: gzip
→ stored representation A

GET /article
  Accept-Language: en
  Accept-Encoding: br
→ stored representation B
```

Hai request giống path nhưng khác **hai chiều secondary matching**. Một cache chỉ key theo path có thể trả sai ngôn ngữ, hoặc trả compressed bytes mà client không hỗ trợ.

### 4.4. `Vary: *` là trường hợp đặc biệt

```http
Vary: *
```

Giá trị `*` chỉ rằng không thể xác định matching dựa trên một danh sách request headers có thể so sánh đơn giản. Theo HTTP caching, **stored response có `Vary: *` không được chọn để thỏa một request mới theo lựa chọn thông thường**.

**Không hiểu `Vary: *` là “tạo một biến thể cho mọi header” hoặc “lưu cả request body vào cache key”.** Nó không thay thế `no-store` và cũng không phải chỉ dẫn CDN bỏ qua quyền truy cập.

### 4.5. Header matching phải theo semantics, không phải chuỗi bytes thô

HTTP cho phép một cache chuẩn hóa các request fields được `Vary` chỉ định **khi nó hiểu semantics của field đó**. Ví dụ trường có danh sách có thể có khác biệt thứ tự/whitespace tương đương; một số giá trị token case-insensitive; các trường khác có semantics đặc thù.

**Sai lầm thứ nhất:** so sánh `Accept-Language`/`Accept-Encoding` bằng raw string rồi mặc định mọi khác biệt bytes đều là representation khác, khiến hit ratio bị phân mảnh.

**Sai lầm thứ hai — nguy hiểm hơn:** chuẩn hóa thô bằng lower-case/sort/strip mọi fields khi semantics không cho phép, dẫn đến gộp requests không tương đương và **trả sai content**.

Một cache implementation chuyên dụng phải tuân semantics và quy tắc `Vary` của HTTP; lab đơn giản chỉ so khớp một giá trị minh họa **không phải** full parser chuẩn.

### 4.6. Thiếu header khác với có header rỗng?

Một request không có `Accept-Language` và request có `Accept-Language: en` không thể mặc nhiên được xem là cùng variant khi `Vary: Accept-Language` áp dụng. Đối với những fields mà luật matching coi absence/empty khác nhau, phải tôn trọng.

Ứng dụng có thể chọn một **default representation** cho request không gửi header, nhưng đó vẫn là một lựa chọn cần được phản ánh đúng trong cache key/variant handling, đặc biệt khi một số clients/SDK không gửi content negotiation headers.

## 5. Content negotiation không tách rời cache key

### 5.1. `Accept`: JSON và HTML có thể là hai representations của cùng URI

Client A:

```http
GET /docs HTTP/1.1
Host: api.example.com
Accept: text/html

```

Client B:

```http
GET /docs HTTP/1.1
Host: api.example.com
Accept: application/json

```

Nếu origin thực sự chọn HTML cho A và JSON cho B, response thường cần:

```http
Vary: Accept
```

Một cache chỉ theo URL `/docs` có nguy cơ gửi HTML tới API client đang chờ JSON. Trường hợp này có thể dẫn tới parse error, không phải nhất thiết lỗi HTTP `406`.

**`406 Not Acceptable`** là một status có thể được origin chọn khi không có representation đáp ứng negotiation; nó khác với việc cache chọn sai variant và phát một response `200` không phù hợp.

### 5.2. `Accept-Encoding` và content coding

```http
GET /api/items HTTP/1.1
Host: api.example.com
Accept-Encoding: gzip, br

```

Response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: public, max-age=300

...bytes Brotli-encoded JSON...
```

Client khác chỉ hỗ trợ gzip hoặc identity không được tự nhận body Brotli đã lưu nếu nó không chấp nhận content coding ấy.

**Phân biệt rõ:**

- `Content-Encoding` mô tả **body representation coding**.
- `Accept-Encoding` là request preference/capability.
- `Vary: Accept-Encoding` cho phép chọn stored variants đúng coding.
- HTTP/2 **HPACK** và HTTP/3 **QPACK** nén **header blocks**, không nén JSON body và không thay thế `Vary`.

Một CDN có thể có tính năng compression/transformation theo chính sách riêng. Nếu CDN chuyển đổi representation giữa gzip/br/identity, nó phải giữ metadata, ETag/validation và header semantics đúng; không thể tùy tiện dùng lại `Content-Length` của một coding cho bytes của coding khác.

### 5.3. `Accept-Language` và fallback

`Accept-Language` có thể chứa danh sách ưu tiên và quality weights, ví dụ:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Origin có thể chọn tiếng Việt. Một request sau chỉ có `Accept-Language: vi` có thể cũng nhận tiếng Việt, nhưng HTTP cache không được tự coi chúng matching trừ khi normalization/selection theo `Vary` và field semantics cho phép.

**Nếu CDN muốn gom các giá trị ngôn ngữ vào các buckets**, ví dụ `vi` và `en`, phải có một cơ chế chuẩn hóa được tin cậy **trước khi origin tạo response**, hoặc một policy proven-safe rằng các request gộp sinh cùng representation. Tránh CDN dùng bucket vi nhưng origin vẫn tùy ý trả vi-VN và vi khác nhau.

### 5.4. Không phải mọi request header phải nằm trong `Vary`

Các headers như `User-Agent`, `Referer`, `Cookie`, `Authorization`, custom feature flags có thể có mặt trong request. **Nếu chúng không ảnh hưởng representation**, không tự động thêm tất cả vào `Vary`; làm vậy gây nhiều variants và bỏ lỡ caching.

Nhưng nếu một field **thực sự ảnh hưởng response**, bỏ nó khỏi cache matching có thể gây sai dữ liệu. Có những trường hợp **không nên dùng shared HTTP cache** thay vì thêm header vào key, ví dụ profile theo bearer token hoặc nội dung session-specific.

### 5.5. Request `Content-Type` và response `Content-Type` không phải cùng vấn đề

Với POST/PUT, `Content-Type` mô tả **loại request content** mà server nhận; lỗi `415 Unsupported Media Type` xảy ra khi server không hỗ trợ kiểu gửi lên. Với GET, `Accept` thường liên quan **loại response** mong muốn. Cả hai là HTTP headers, nhưng không được lẫn với caching key:

- Thay `Content-Type` của POST có thể ảnh hưởng processing, **không biến POST thành GET**.
- Response `Content-Type: application/json` không tự tạo secondary key; `Vary` liên quan request field mà server dùng để chọn response.
- Một response `200` JSON hay HTML vẫn phải thỏa **storage và reuse conditions** trước khi cache trả lại.

## 6. “Đúng khóa” chưa đủ: freshness, validation và policy

Sau khi chọn một candidate matching method/URI/`Vary`, cache vẫn phải quyết định có thể **reuse** hay không.

### 6.1. Freshness theo `Cache-Control`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Date: Sun, 29 Nov 2026 09:00:00 GMT
ETag: "catalog-vi-v7"
Vary: Accept-Language

{"title":"Danh mục"}
```

Trong điều kiện caching hợp lệ:

- Browser/private cache xét `max-age=60`.
- CDN/shared cache có thể xét `s-maxage=300` theo ngữ nghĩa ưu tiên của shared cache.
- `Age` và `Date` là một phần của tính **current age**; response không reset tuổi ở mỗi hop.
- `Expires` có thể xác định thời hạn freshness khi không bị chỉ thị ưu tiên tương ứng lấn át.
- Heuristic freshness được phép trong một số trường hợp, **không phải TTL mặc định chung cho mọi `200`**.

```http
Age: 90
```

Nếu CDN phát response có `Age: 90` và `max-age=60`, browser có thể coi entry stale ngay khi nhận, dù CDN vẫn đủ fresh theo `s-maxage=300`. Đây không phải lỗi do có hai content bodies, mà là **cùng representation với hai quy tắc freshness ở hai cache tiers**.

### 6.2. `no-store`, `private` và `no-cache` ảnh hưởng bước khác nhau

| Response directive | Store eligibility | Reuse eligibility |
| --- | --- | --- |
| `no-store` | Không được lưu trong HTTP caches tuân thủ | Không có stored response hợp lệ để reuse |
| `private` | Private cache có thể lưu; shared cache không được lưu toàn response theo quy tắc | Private cache vẫn phải matching/fresh/validated |
| `public` | Có thể cho shared caching khi điều kiện phù hợp | Không tự đảm bảo fresh hoặc matching |
| `no-cache` | Có thể lưu nếu điều kiện khác cho phép | **Phải validate thành công trước reuse** |
| `max-age=N` | Thường là explicit freshness metadata, không tự override `no-store` | Giúp quyết định fresh/stale theo tuổi |
| `s-maxage=N` | Chính sách shared cache với điều kiện tương ứng | Freshness cho shared cache, không áp lên private cache như browser |

**`no-cache` không có nghĩa “không được lưu”.** Một response `public, no-cache, ETag: "v7"` vẫn có thể được lưu, nhưng cache phải validate trước khi dùng cho request sau.

### 6.3. ETag là validator, không phải primary cache key

Ví dụ cache đã lưu `GET /catalog` bản vi với:

```http
ETag: "catalog-vi-v7"
Vary: Accept-Language
```

Nếu entry cần revalidate, cache có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi
If-None-Match: "catalog-vi-v7"

```

Nếu origin xác nhận representation chưa đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-vi-v7"
Cache-Control: public, max-age=60
Vary: Accept-Language
Date: Sun, 29 Nov 2026 09:02:00 GMT

```

`304` **không có response content**. Cache cập nhật metadata cho stored response phù hợp và dùng lại body cũ khi các điều kiện thỏa mãn. **Không dùng ETag của variant vi để khẳng định variant en vẫn giống nhau** chỉ vì hai URLs trùng path.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog, Accept-Language: vi
    K->>K: Vary match, nhưng entry stale
    K->>O: GET vi + If-None-Match: "catalog-vi-v7"
    O-->>K: 304 Not Modified
    K->>K: Revalidate matching stored response
    K-->>C: 200 + stored Vietnamese JSON
```

### 6.4. Weak và strong validators

`"catalog-v7"` là dạng ETag strong syntactically; `W/"catalog-v7"` là weak ETag. `If-None-Match` sử dụng weak comparison theo quy tắc của HTTP validation. Nhưng những trường hợp đòi byte identity nghiêm ngặt (ví dụ `If-Range` với ETag) có quy định riêng; **không dùng weak ETag như bằng chứng binary bytes giống nhau**.

Khi content coding khác nhau, strong validator cần tôn trọng việc representations có bytes khác nhau theo semantics; nếu origin/CDN chuyển đổi content, phải xử lý validators chính xác. Không dùng một strong ETag duy nhất để vô tình ghép các byte streams khác nhau.

### 6.5. `304` có thể nằm ở hop khác với response client nhìn thấy

Origin có thể trả `304` cho CDN, trong khi CDN **trả `200` cùng cached body** cho browser không có stored copy. Hoặc browser đã giữ body rồi tự nhận `304` sau conditional GET. Khi điều tra logs, phải phân biệt **upstream status** và **downstream status**.

Một CDN fresh HIT còn có thể đáp conditional request của browser theo representation nó đang giữ, khi đủ điều kiện; không mặc định mỗi `If-None-Match` đều phải đến origin.

### 6.6. Stale không tự hợp lệ vì key matching

Nếu entry matching nhưng đã stale, cache phải xử lý theo HTTP directives:

- `must-revalidate` hạn chế sử dụng stale nếu chưa successful validation.
- Request `Cache-Control: no-cache` có thể buộc validation cho request hiện tại.
- `stale-while-revalidate` và `stale-if-error` là các cơ chế cho phép stale trong giới hạn và khi hỗ trợ/policy không cấm.
- Không trả stale nội dung thanh toán hoặc phân quyền nếu không có hợp đồng cho phép.

**Key match là bước lựa chọn; freshness và validation mới quyết định thời điểm được dùng.**
## 7. Custom cache key ở CDN/proxy: tối ưu có kiểm chứng

Nhiều CDN và reverse proxies cho phép người vận hành **tùy chỉnh cache key**, thay vì luôn dùng toàn bộ URI/raw headers một cách máy móc. Chúng có thể chọn các query parameters, normalize host/path, tạo các buckets ngôn ngữ hoặc thiết bị, thêm cache partitions và bỏ qua parameters chỉ mang tính tracking.

**Đó là một khả năng triển khai, không phải giấy phép bỏ qua ngữ nghĩa HTTP.** Cache có thể tối ưu cấu trúc lookup nhưng không được làm mất những khác biệt khiến response thay đổi hoặc khiến quyền sử dụng response khác nhau.

### 7.1. Mô hình trước và sau khi tùy chỉnh

Giả sử origin có endpoint:

```text
GET /catalog?category=phone&page=2&utm_source=mail
GET /catalog?category=phone&page=2&utm_source=social
```

Nếu `utm_source` chỉ phục vụ một cơ chế analytics **không làm thay đổi response content, redirects, permissions hoặc policy**, CDN có thể được cấu hình để xem hai requests tương đương khi lookup.

```text
Input request
   │
   ├── Validate hostname, route, credentials và query
   ├── Xác định những chiều thực sự ảnh hưởng content
   ├── Chuẩn hóa hoặc loại những chiều được chứng minh không ảnh hưởng
   └── Key candidate = method + canonical URI + selected dimensions
                                           │
                              Chọn stored response theo Vary/policy
                                           │
                              Kiểm tra freshness và reuse eligibility
```

**Điểm nguy hiểm:** CDN có thể bỏ `utm_source` khỏi key nhưng vẫn forward giá trị ấy tới origin. Nếu origin hiển thị một banner hoặc thay giá theo campaign, body thực tế **đã khác nhau** trong cùng key. Đây là lỗi contract phải sửa trước khi bật rule.

### 7.2. Một bảng quyết định chọn hoặc loại dimensions

| Input | Có thể bỏ khỏi key? | Điều phải chứng minh |
| --- | --- | --- |
| `utm_source` chỉ dùng thống kê ngoài response | **Có thể** | Không đổi body, status, headers quan trọng, redirect hay access policy |
| `page`, `sort`, `filter` | Thường **không** | Nếu bỏ, mọi giá trị tạo cùng representation thật |
| `Accept-Language` | Thường cần phân biệt nếu chọn ngôn ngữ | Có `Vary` hoặc normalization theo contract |
| `Accept-Encoding` | Cần xử lý variant/content coding đúng | Cache hỗ trợ encoding variants hoặc transformation đúng semantics |
| User/tenant identity | Không gộp giữa scopes khác quyền | Auth đã xác thực, partition/eligibility chặt; thường không shared-cache |
| `Authorization`/session cookie | Không coi là “noise” | Dữ liệu theo identity phải được bảo vệ; tốt nhất private/no-store nếu thích hợp |
| Signed URL `expires`/`signature` | **Không bỏ tùy tiện** | Validation và TTL/revocation không bị bypass |
| `Host` / `:authority` | Không gộp tùy tiện | Virtual host, tenant, routing và origin trust boundary vẫn đúng |
| `User-Agent` | Có thể loại nếu body không phụ thuộc | Nếu origin chọn mobile/desktop thì cần bucket/variant hợp lệ |
| Feature flag header | Tùy contract | Flag có thể thay content, API version hoặc permission |
| `Origin` khi response CORS khác nhau theo request | Cần xét nếu headers/body thay đổi theo nó | `Vary: Origin` hoặc policy đáp ứng khác; không đưa credential CORS response cho origin không phù hợp |

**Lựa chọn bỏ dimension là một giả định về ứng dụng.** Mỗi thay đổi code hoặc cấu hình origin có thể làm giả định cũ trở nên sai; phải có regression tests.

### 7.3. Ví dụ key normalization cho ngôn ngữ

Một website có thể cho phép `vi` và `en` là hai ngôn ngữ thực tế, trong khi request `Accept-Language` có rất nhiều chuỗi:

```text
vi-VN,vi;q=0.9,en;q=0.5
vi;q=1.0
en-US,en;q=0.9
en;q=1.0
```

Cách thiết kế có kiểm soát:

1. Tại edge hoặc application, **chuẩn hóa** thành một field/internal bucket đáng tin `lang=vi` hoặc `lang=en`.
2. Đảm bảo origin **chọn representation dựa trên bucket đó**, không dùng raw `Accept-Language` theo một thuật toán khác.
3. CDN lưu theo **same canonical bucket**, đồng thời phát `Content-Language` và `Vary`/cache policy nhất quán với cách các clients được phục vụ.
4. Test fallback và requests không gửi Accept-Language.
5. Test nội dung khác nhau theo regional locale nếu `vi-VN` và `vi` có phân biệt thật.

Không nên chỉ sửa CDN cache key thành `vi` rồi tiếp tục forward raw header khiến origin tạo nhiều variants khác nhau nằm chung bucket.

### 7.4. Query sorting và parameter allowlist

Nếu origin xác định `/catalog?a=1&b=2` tương đương `/catalog?b=2&a=1`, CDN **có thể** chuẩn hóa thứ tự để giảm phân mảnh. Nhưng **đừng** làm điều đó khi origin xử lý query theo thứ tự, có duplicate names, hoặc signed query yêu cầu nguyên thứ tự/encoding.

Đối với một allowlist, ví dụ chỉ giữ `category`, `page` và `sort` trong custom key, cần test tất cả parameters còn lại. Khi một parameter mới `currency` được phát triển để thay response, rule key cũ có thể gây **trả giá sai đơn vị tiền tệ** cho các clients.

### 7.5. Path normalization giữa proxy và app

Những đường dẫn sau có thể bị diễn giải khác nhau tùy router, filesystem và proxy:

```text
/a/b
/a//b
/a/./b
/a/%2e%2e/b
/a/%2F/b
/A/b
/a/b/
```

Không tự định nghĩa rằng chúng cùng resource. Nếu CDN canonicalize khác origin, những requests **được gộp thành cùng key** có thể được origin xử lý thành routes khác nhau. Đây là một họ rủi ro dẫn tới **cache deception** hoặc **cache poisoning**.

Nên chuẩn hóa **một lần và nhất quán**, kiểm tra routing thực tế; không có thuật toán “decode tất cả và lowercase” nào an toàn cho mọi application.

### 7.6. Invalidations phải nhắm đúng key/variants

Một CDN có thể có nhiều stored entries cho cùng path do `Vary`, host, query, thiết bị hoặc geography. Khi origin cập nhật:

- Purge chỉ `/catalog?page=1` có thể **không xóa** các variants/ngôn ngữ khác.
- Purge một region có thể chưa ảnh hưởng edge regions khác.
- Purge CDN không xóa được **private browser cache** đã fresh.
- Nếu thay cách tính cache key, stored entries theo key cũ có thể còn tồn tại cho tới khi bị evict/purge theo platform.

Một kế hoạch deploy/change key cần kiểm tra purge scope, validator correctness và quan sát sau thay đổi, không chỉ update một rule ở edge.

## 8. Rủi ro bảo mật khi key thiếu hoặc thừa dimensions

### 8.1. Cache poisoning vì “unkeyed input”

**Unkeyed input** là một đầu vào làm thay đổi response nhưng **không được cache key phân biệt** đúng. Ví dụ:

```text
Key CDN: GET https://shop.example.com/home
Origin response: HTML chứa absolute links tạo từ X-Forwarded-Host
```

Nếu edge cho client tùy ý gửi forwarded header và origin tin nó, một request có thể tạo body chứa host sai. CDN lưu body ấy dưới một key dùng chung, rồi phát cho các clients khác.

Biện pháp phòng thủ:

- Chỉ tin `Forwarded`/`X-Forwarded-Host` từ trusted proxy được cấu hình rõ.
- Validate `Host`/`:authority` và nguồn của route.
- Kiểm soát inputs ảnh hưởng response, đồng thời bảo đảm cache key/`Vary` hoặc bypass caching khi cần.
- Test response khác nhau dưới các headers/query inputs mà cache không phân biệt.
- Không dùng raw user inputs làm phần nội dung cacheable công khai khi chúng chưa được validate/sanitize.

### 8.2. Cross-user leak: cùng URL, hai identities

Một endpoint:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer <demo-user-a>

```

trả JSON của người dùng A. Nếu shared CDN cache theo `GET + https://api.example.com/v1/me` mà không tuân response `private`/`no-store` và authorization constraints, user B có thể nhìn thấy dữ liệu A.

**Đây là lỗi cả về quyền được lưu lẫn việc chọn entry**, không chỉ “quên thêm một header vào key”.

Các biện pháp:

- Endpoint riêng tư nên phát `Cache-Control: private` hoặc `no-store` tùy yêu cầu giữ dữ liệu tại client.
- Shared cache phải tôn trọng quy tắc Authorization và response directives.
- Không bật `Cache-Control: public` cho dữ liệu cá nhân để tăng HIT.
- Không dùng `Vary: Authorization` như **thay thế authentication/authorization**.
- Kiểm thử hai users, hai tenants, hai sessions và logout, không chỉ một user.
- Khi rò rỉ, dừng cached route/purge và điều tra scope ảnh hưởng.

### 8.3. Cookies và `Set-Cookie`

Request `Cookie` có thể làm thay đổi personalized HTML. Response `Set-Cookie` có thể đi kèm session management. **Không có luật HTTP tổng quát rằng mọi response có `Set-Cookie` đều bị cấm cache**, dù nhiều CDN implementations có vendor defaults thận trọng.

Nếu response cá nhân, **đừng dựa vào vendor mặc định**. `Cache-Control: no-store` hoặc `private` rõ ràng và proper authorization cần được áp dụng.

**`Vary: Cookie`** có thể làm key cardinality cực lớn và vẫn không thay thế access control. Khi dữ liệu tùy session, thường hợp lý hơn **không shared-cache response**.

### 8.4. CORS, `Origin` và cache key

Một số servers phản hồi khác nhau theo request `Origin`, ví dụ thay `Access-Control-Allow-Origin` khi origin nằm trong allowlist. Nếu shared cache lưu một response rồi phát cùng CORS headers cho origin khác, nó có thể tạo lỗi CORS hoặc hành vi sai.

Ví dụ khi server quyết định `Access-Control-Allow-Origin` **dựa trên request `Origin`**, response thường cần `Vary: Origin` khi cache được và các điều kiện áp dụng. Tuy nhiên:

- `Vary: Origin` **không tự là security policy**.
- CORS khác authorization ở backend; `Access-Control-Allow-Origin` không có nghĩa user được xem mọi dữ liệu.
- `Access-Control-Allow-Credentials` và wildcard có quy tắc browser riêng, không nên dùng mẹo cache key để bypass.
- Nếu response chứa dữ liệu theo user, vẫn cần private/no-store thích hợp.

### 8.5. Cache deception khi path được phân loại sai

Một edge rule giả định URLs kết thúc bằng `.css`, `.js` hoặc `.png` đều public static. Nhưng application có thể xử lý một URL dạng đó bằng một route dynamic trả dữ liệu theo user.

**Đường dẫn trông như static không chứng minh content public.** Phân loại route, path normalization và response policy cần thống nhất giữa edge và origin; thử cả redirects, rewrites và encoded paths.

### 8.6. Signed URLs và quyền truy cập thay đổi

Ngay cả một response từng được phép truy cập, quyền của URL có thể hết hạn/revoke. Cache key và freshness policy phải bảo đảm reuse **không vượt qua ràng buộc quyền**. Tối ưu gộp query token hoặc giữ TTL dài hơn effective authorization lifetime có thể tạo rò rỉ.

**Không ghi bearer tokens, cookies hoặc signed URLs thực vào học liệu, logs hoặc cache diagnostics không được bảo vệ.** Lab dùng token giả lập; đối với production cần chính sách logging/redaction và authorization đầy đủ.

## 9. Độ rộng của khóa, hit ratio và tải origin

Một cache key càng nhiều chiều không cần thiết thì càng có **nhiều variants**, làm giảm khả năng reuse. Nhưng bỏ chiều có nghĩa sẽ tăng HIT bằng cách **trả sai response**. Tối ưu phải cân bằng theo **tính tương đương thực sự của requests**.

### 9.1. Cardinality tăng theo tổ hợp dimensions

Giả sử một public endpoint có:

- 4 ngôn ngữ.
- 3 content codings được lưu riêng.
- 2 media types.
- 10 giá trị `User-Agent` patterns nhưng **origin không đổi body theo User-Agent**.

Nếu cache key vô tình bao gồm cả bốn chiều, số variants tiềm năng:

```text
4 × 3 × 2 × 10 = 240 variants
```

Nếu chứng minh `User-Agent` không ảnh hưởng representation và bỏ chiều này:

```text
4 × 3 × 2 = 24 variants
```

Giảm từ 240 xuống 24 variants có thể tăng hiệu quả storage/hit ratio. **Nhưng nếu User-Agent thực sự chọn body mobile/desktop**, bỏ chiều bừa bãi có thể phát nhầm content. Việc gom variants chỉ đúng khi response **thật sự tương đương**.

### 9.2. Hit ratio cao nhưng sai key là kết quả thất bại

Ví dụ CDN có HIT 99,9% vì dùng key chung `/v1/me` cho mọi user. Đây **không phải tối ưu thành công**, mà có thể là lỗ hổng nghiêm trọng.

Một metric hiệu năng chỉ có ý nghĩa sau khi xác minh:

1. Response được phép **store** tại cache tier đó.
2. Stored entry **matching request** theo method/URI/`Vary`/scope.
3. Response được phép **reuse** theo freshness/directives/validation.
4. Không có **cross-user, cross-tenant hoặc content-coding leak**.

### 9.3. Origin offload khác request hit ratio

Nếu browser cache HIT, request có thể không đến CDN. Nếu CDN cache HIT, request vẫn đến CDN nhưng không đến origin. Nếu CDN revalidate và origin trả `304`, response body bytes origin ít hơn, nhưng vẫn **có origin request**.

| Trường hợp | Có request tới CDN? | Có request tới origin? | Có full body từ origin? |
| --- | --- | --- | --- |
| Browser local fresh HIT | Thường không | Không | Không |
| Browser MISS, CDN fresh HIT | Có | Không | Không |
| CDN stale, revalidation trả `304` | Có | Có | Không |
| CDN MISS, origin trả `200` | Có | Có | Có |
| Personalized `no-store` đi qua CDN | Có | Thường có (trừ routing layer khác) | Có khi origin tạo representation |

**Request hit ratio cao không đồng nghĩa byte hit ratio cao.** 900 icon 2 KB HIT và 100 báo cáo 20 MB MISS cho request hit ratio 90%, nhưng origin vẫn gửi phần lớn bytes cho 100 MISS lớn. Tối ưu key cần xem **hit ratio, byte offload, TTFB p50/p95/p99, error rate và tính đúng**.

### 9.4. Phân tích các nguyên nhân MISS

| Dấu hiệu | Có thể do | Kiểm tra |
| --- | --- | --- |
| Một URL luôn MISS | `no-store`, private, Authorization, vendor bypass, TTL quá ngắn | Eligibility/policy và cache logs |
| URI giống path nhưng query khác | Query nằm trong primary key, làm variants nhiều | Query parameters nào thật sự ảnh hưởng content |
| Nhiều MISS theo language | `Vary: Accept-Language` rộng, raw header values phong phú | Origin selection và normalization policy |
| Nhiều MISS theo encoding | `Vary: Accept-Encoding`, capability khác nhau | Content coding/edge transformations |
| Một số clients nhận ngôn ngữ sai | `Vary` thiếu hoặc key normalization sai | So response origin/edge theo two request headers |
| CDN HIT nhưng users không thấy nhanh | RTT client–edge, file lớn, network chậm | TTFB vs total download và bytes |
| HIT giảm sau deploy | Key rules đổi, ETag/TTL/`Vary` đổi, cache cold, purge | So headers/config trước và sau |
| Origin spike lúc TTL hết | Stampede/revalidation burst | Request collapsing/refresh coordination |
| Response trả sai user | Shared-cache leak, missing partition, app data cache bug | Disable cached route, điều tra quyền ngay |

### 9.5. Khi nào nên bớt dimensions?

Chỉ sau khi chứng minh được requests gộp **tương đương theo tất cả đầu ra có ảnh hưởng**, bao gồm body, status, redirects, response headers như CORS/cookies, authorization và freshness. Sau đó:

- Thiết kế canonical input rõ ràng.
- Test normalization với edge cases.
- Bảo đảm CDN và origin hiểu giống nhau.
- Rollout theo nhóm nhỏ với logs và cảnh báo mismatch.
- Chuẩn bị purge/rollback.
- Không tối ưu shared cache cho dữ liệu riêng tư chỉ để giảm MISS.

Mục tiêu không phải **“ít key nhất”** mà là **“key đúng, loại bỏ các chiều thật sự không liên quan”**.
## 10. Quy trình chọn key và entry trong cache thực tế

Đây là **checklist để lập luận**, không phải bản sao implementation của một CDN cụ thể.

### 10.1. Bước 1 — xây candidate primary lookup

1. Nhận **method** thực tế; không đổi POST/DELETE thành GET chỉ vì path giống nhau.
2. Xác định **target URI** gồm scheme, authority, path và query.
3. Validate authority, host routing và trusted forwarded headers.
4. Xác định cache partition/tenant context có căn cứ tin cậy.
5. Chỉ dùng custom canonicalization đã chứng minh không thay đổi representation hoặc quyền.

### 10.2. Bước 2 — matching secondary dimensions

Nếu có stored response theo method/target URI, xem `Vary` trong **stored response** và những request headers được chọn ở request ban đầu và request hiện tại.

```text
Primary candidate:
  GET https://api.example.com/catalog?page=1

Stored variant A:
  Vary: Accept-Language, Accept-Encoding
  request headers: vi / gzip
  body: Vietnamese + gzip

Stored variant B:
  Vary: Accept-Language, Accept-Encoding
  request headers: en / gzip
  body: English + gzip

Request hiện tại: vi / gzip
→ A có thể matching; B không matching.
```

Nếu request hiện tại chỉ chấp nhận `identity`, không lấy tùy tiện gzip body từ A/B. Cần matching variant khác hoặc xử lý upstream/transformation theo đúng rules.

### 10.3. Bước 3 — reuse eligibility

Với entry matching, kiểm tra `Cache-Control` trong request/response, `current_age`, `max-age`/`s-maxage`, `no-cache`, `must-revalidate`, auth constraints, preconditions/Range và stale exceptions. Nếu bắt buộc validation, dùng validator thuộc **selected representation**, không dùng một ETag tùy ý của variant khác.

```mermaid
flowchart TD
    R["HTTP request"] --> P["Method + target URI + trusted partition"]
    P --> C{"Có stored candidate?"}
    C -- "Không" --> M["MISS / upstream"]
    C -- "Có" --> V["Matching fields trong Vary"]
    V --> D{"Đúng variant?"}
    D -- "Không" --> M
    D -- "Có" --> F["Freshness + directives + access policy"]
    F --> E{"Được reuse trực tiếp?"}
    E -- "Có" --> H["HIT: dùng stored response"]
    E -- "Không" --> K["Revalidate hoặc fetch mới"]
    K --> N{"304 cho selected entry?"}
    N -- "Có" --> U["Update metadata, giữ cached body"]
    N -- "Không" --> S["Xử lý response mới và xét STORE lại"]
```

### 10.4. Bước 4 — log đúng dữ liệu, không lộ credentials

Một cache có thể ghi:

```text
request_id, cache_tier, method
scheme, trusted_authority, normalized_path, redacted_query
vary_fields, selected_variant, freshness_state
store_policy, bypass_reason, hit_miss_or_revalidate
upstream_status, downstream_status, bytes, ttfb
```

Không log raw `Authorization`, session cookies, signed query tokens hoặc PII. Để điều tra mismatch theo user/tenant, dùng opaque identifiers/redacted fingerprints theo security policy.

### 10.5. Bước 5 — khi upstream trả response mới

Sau cache MISS hoặc conditional GET thay đổi representation, **đánh giá lại điều kiện store** dựa trên method/status/directives, không giả định response mới có cùng cacheability như entry cũ. `304` không có body mới; metadata chỉ được áp vào stored response(s) matching theo rules. Nếu origin đổi `Vary` hoặc negotiation logic, cần kiểm tra lưu và chọn biến thể sau thay đổi.

**Primary/secondary key trả lời “đúng bản nào”; freshness, directives và authorization trả lời “được dùng lúc này không”.**

## 11. Lab Java: cùng URL, nhiều representations theo `Vary`

Lab triển khai **origin HTTP server**, không phải một HTTP cache/CDN. Nó tạo responses khác nhau theo `page` (query), `Accept-Language`, `Accept-Encoding` và `Authorization`, phát `Vary`/ETag để bạn thử bằng `curl`.

Các routes:

| Method + URL | Dimensions ảnh hưởng body | Cache policy |
| --- | --- | --- |
| `GET /catalog?page=1` hoặc `page=2` | Query page, language, content coding | `public, max-age=30, s-maxage=120` + `Vary` |
| `GET /account` | Authorization token demo A/B | `private, max-age=20`; không shared-cache |
| Request method khác GET | Theo method | `405` + `no-store` |

Chỉ chạy localhost với JDK 11+, không có TLS, authentication thật, authorization, rate limit hoặc persistence. **`Bearer demo-a`/`demo-b` chỉ là chuỗi demo**. Server dùng parser rất đơn giản cho Accept-Language, Accept-Encoding và ETag; không sao chép vào production.

### 11.1. Tạo `CacheKeyLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.zip.GZIPOutputStream;

public class CacheKeyLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8094), 0);
        server.createContext("/", CacheKeyLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8094");
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set("Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"use_get\"}");
                return;
            }
            String path = x.getRequestURI().getPath();
            if ("/catalog".equals(path)) {
                catalog(x);
            } else if ("/account".equals(path)) {
                account(x);
            } else {
                x.getResponseHeaders().set("Cache-Control", "no-store");
                sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    static void catalog(HttpExchange x) throws IOException {
        // Chỉ chấp nhận đúng hai raw queries để đơn giản hóa lab.
        String rawQuery = x.getRequestURI().getRawQuery();
        int page;
        if ("page=1".equals(rawQuery)) page = 1;
        else if ("page=2".equals(rawQuery)) page = 2;
        else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 400, "{\"error\":\"use_page_1_or_2\"}");
            return;
        }

        String language = x.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = language != null
                && language.toLowerCase(Locale.ROOT).startsWith("vi");

        String encoding = x.getRequestHeaders()
                .getFirst("Accept-Encoding");
        boolean gzip = encoding != null
                && encoding.toLowerCase(Locale.ROOT).contains("gzip");

        String lang = vi ? "vi" : "en";
        String coding = gzip ? "gzip" : "identity";
        String etag = "\"cat-" + lang + "-p" + page
                + "-" + coding + "-v1\"";

        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30, s-maxage=120");
        x.getResponseHeaders().set(
                "Vary", "Accept-Language, Accept-Encoding");
        x.getResponseHeaders().set("Content-Language", lang);
        x.getResponseHeaders().set("ETag", etag);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        if (etag.equals(x.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            x.sendResponseHeaders(304, -1);
            System.out.println("304 " + x.getRequestURI()
                    + " " + lang + "/" + coding);
            return;
        }

        String json = "{\"page\":" + page + ",\"language\":\""
                + lang + "\",\"item\":\"demo\"}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        if (gzip) {
            body = compressGzip(body);
            x.getResponseHeaders().set("Content-Encoding", "gzip");
        }

        x.sendResponseHeaders(200, body.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(body);
        }
        System.out.println("200 " + x.getRequestURI()
                + " " + lang + "/" + coding);
    }

    static byte[] compressGzip(byte[] bytes) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(out)) {
            gz.write(bytes);
        }
        return out.toByteArray();
    }

    static void account(HttpExchange x) throws IOException {
        String token = x.getRequestHeaders().getFirst("Authorization");
        String user;
        if ("Bearer demo-a".equals(token)) user = "A";
        else if ("Bearer demo-b".equals(token)) user = "B";
        else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set(
                "Cache-Control", "private, max-age=20");
        x.getResponseHeaders().set("Vary", "Authorization");
        sendJson(x, 200, "{\"user\":\"" + user + "\"}");
    }

    static void sendJson(HttpExchange x, int status, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

### 11.2. Giới hạn của ví dụ Java

- `Accept-Language` chỉ xét prefix `vi`; không parse đầy đủ `q` weights, fallback hay regional locale.
- `Accept-Encoding` dùng kiểm tra chuỗi “gzip”, **không xử lý `gzip;q=0`, wildcard hoặc các lựa chọn phức tạp**. Những requests lab phải dùng giá trị đơn giản.
- `If-None-Match` chỉ so một ETag string chính xác; production phải xử lý danh sách validators, weak comparison, `*` và conditional precedence.
- ETag phân biệt language, page và coding trong demo; điều này làm rõ rằng **ETag là validator của representation được chọn**, không phải primary cache key.
- Compressed response có `Content-Encoding: gzip` và `Content-Length` tính từ **bytes đã nén**.
- `Vary: Authorization` không cho shared-cache trang account vì response có `Cache-Control: private`; còn authentication thực phải dùng cơ chế bảo mật riêng.
- Server không implement cache lookup, stored entry, LRU, freshness calculation hay proxy/CDN. Vì vậy lệnh curl luôn gửi request tới server lab.

### 11.3. Biên dịch và chạy

```bash
javac CacheKeyLab.java
java CacheKeyLab
```

Nếu môi trường Java modular yêu cầu, thêm `--add-modules jdk.httpserver` khi cần. Server chỉ bind `127.0.0.1:8094`; nếu port đang dùng, đổi code và URL thử. Không triển khai server lab lên mạng công cộng.
## 12. Thực hành curl: phân biệt từng chiều của cache key

Các lệnh dưới đây giả định Java lab đang chạy ở `127.0.0.1:8094`. Dùng `curl.exe` trên Windows PowerShell nếu `curl` là alias. Lab **không có caching proxy**, nên mọi HTTP requests trong các bài thử đều tới origin Java.

### 12.1. Khác query → khác resource

```bash
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'

curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=2'
```

Cả hai trả `200`, nhưng body `page` và ETag khác:

```text
page=1, vi, identity → "cat-vi-p1-identity-v1"
page=2, vi, identity → "cat-vi-p2-identity-v1"
```

Một CDN chỉ key theo `/catalog` có nguy cơ phát trang 1 cho request trang 2. **Path giống nhau không có nghĩa target URI giống nhau.**

### 12.2. Cùng URL nhưng `Vary: Accept-Language`

```bash
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'

curl -i -H 'Accept-Language: en' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'
```

Response có `Vary: Accept-Language, Accept-Encoding`, cùng primary key nhưng **variant vi/en khác**. Khi stored response đã có, cache phải dùng đúng variant matching.

### 12.3. Content coding gzip và identity

```bash
# Curl tự quảng bá coding được hỗ trợ và giải nén khi hiển thị.
curl --compressed -i -H 'Accept-Language: vi' \
  'http://127.0.0.1:8094/catalog?page=1'

# Yêu cầu identity, server demo không gzip body.
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'
```

Với `--compressed`, curl có thể gửi header chứa `gzip`, server lab chọn gzip và phát:

```http
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
ETag: "cat-vi-p1-gzip-v1"
```

`curl --compressed` giải nén body cho người đọc; `Content-Length` nếu hiện diện vẫn phản ánh **encoded bytes trên wire**, không nhất thiết bằng số byte của JSON hiển thị đã giải nén. Nếu curl version/advertised encodings khác, xem request thực để xác nhận server đã chọn gzip.

### 12.4. ETag phải khớp selected representation

```bash
# ETag khớp vi/page1/identity → 304 không body
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  -H 'If-None-Match: "cat-vi-p1-identity-v1"' \
  'http://127.0.0.1:8094/catalog?page=1'

# Validator vi không khớp variant en → 200 + body en
curl -i -H 'Accept-Language: en' -H 'Accept-Encoding: identity' \
  -H 'If-None-Match: "cat-vi-p1-identity-v1"' \
  'http://127.0.0.1:8094/catalog?page=1'
```

**`304 Not Modified` không có response body.** Một HTTP cache đúng đã giữ stored body và dùng lại sau successful validation; curl thủ công không tự lưu body giữa những lần gọi.

### 12.5. Hai users cùng `/account`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8094/account

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8094/account

curl -i http://127.0.0.1:8094/account
```

| Trường hợp | Status | Cache policy | Body minh họa |
| --- | --- | --- | --- |
| Bearer demo-a | `200` | `private, max-age=20` | `{"user":"A"}` |
| Bearer demo-b | `200` | `private, max-age=20` | `{"user":"B"}` |
| Không bearer | `401` | `no-store` | Error JSON |

`Vary: Authorization` tham gia variant matching khi private cache được phép lưu, **không làm response private hợp lệ để shared-cache**. Lab token không phải cơ chế auth thật.

### 12.6. Windows PowerShell tương đương

```powershell
curl.exe -i -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8094/catalog?page=1"
curl.exe -i -H "Accept-Language: en" -H "Accept-Encoding: identity" "http://127.0.0.1:8094/catalog?page=1"
curl.exe -i -H 'If-None-Match: "cat-vi-p1-identity-v1"' -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8094/catalog?page=1"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8094/account"
```

### 12.7. Đo response, nhưng đừng suy HIT từ `200`

```bash
curl -sS -o /dev/null \
  -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  'http://127.0.0.1:8094/catalog?page=1'
```

**Hai lần curl nhanh không chứng minh cache HIT**; có thể vì connection reuse, warm JVM hoặc network local. Muốn xem browser HTTP cache, mở DevTools Network và so nguồn “memory/disk cache” cùng request headers; muốn xem shared CDN/cache proxy HIT, cần provider/cache telemetry. `Cache-Status` (khi cache hỗ trợ) và vendor fields như `X-Cache` có thể hữu ích nhưng không có mặt đồng nhất ở mọi system.

### 12.8. Quy trình thử CDN custom key an toàn

Khi có staging CDN:

1. Chọn một endpoint **public** và tạo bảng các request variants có nội dung dự kiến giống/khác.
2. Xác định dimensions **bắt buộc phân biệt**: method, scheme/host, path/query và `Vary`.
3. Gửi từng request hai lần và thu headers/cache logs, đối chiếu origin.
4. Thử variants nguy hiểm: query duplicate/order/percent encoding, locale, encoding, authority và credentials giả lập.
5. Đo sau TTL hết, sau purge, sau rule change và khi edge cold.
6. Nếu phát hiện key collision hoặc data leak, **tắt cached route/purge**, không tăng TTL để che symptoms.

Không kiểm thử cache security trên dữ liệu khách hàng thật hoặc hệ thống không được phép; dùng tài khoản/tenant giả lập trong staging.
## 13. Case study: những lỗi key làm response sai

### 13.1. Bỏ tham số `page` để tăng hit ratio

CDN key chỉ theo `/products`, bỏ `?page=1`/`?page=2`. Số HIT tăng nhưng người xem trang 2 nhận body trang 1.

**Phân tích:** Target URI đã bị chuẩn hóa sai. Sửa key để phân biệt parameters thực sự ảnh hưởng content, invalidate entries sai và test URL variants. **Tăng hit ratio bằng cách gộp khác resource là thất bại.**

### 13.2. Đổi thứ tự query để gộp nhưng app xử lý duplicate khác

Một app hiểu `?tag=a&tag=b` theo thứ tự, còn CDN sort thành `?tag=b&tag=a` khi lookup.

**Phân tích:** Sort query không an toàn nếu thứ tự/duplicate values có nghĩa. Định nghĩa canonicalization dựa trên behavior thật của app, không dựa trên trực giác “query params là tập không thứ tự”.

### 13.3. `Vary: Accept-Language` bị bỏ qua

Origin trả tiếng Việt cho `vi`, tiếng Anh cho `en`. CDN có only URL key và không tôn trọng response `Vary`.

**Phân tích:** Trả sai ngôn ngữ dù entry fresh. Sửa vendor cache rule/variant selection, purge entries sai và test nhiều Accept-Language values.

### 13.4. Key bucket ngôn ngữ không thống nhất với origin

CDN gộp `vi-VN` và `vi` vào bucket `vi`, origin lại hiển thị giá/định dạng locale khác nhau theo raw header.

**Phân tích:** Cache key và representation selection không cùng contract. Đồng bộ normalization trước origin hoặc giữ variants cần thiết; không gộp những requests còn khác output.

### 13.5. Gzip response được trả cho client không hỗ trợ gzip

Origin phát `Content-Encoding: gzip` nhưng không có `Vary: Accept-Encoding` hoặc CDN rule bỏ qua chiều này.

**Phân tích:** Sai secondary matching. Cần `Vary`/content coding policy đúng; nếu edge tự chuyển đổi, kiểm tra `Content-Encoding`/`Content-Length`/ETag. Không dùng HPACK/QPACK để biện minh rằng gzip body có thể được gửi cho mọi clients.

### 13.6. `Vary: User-Agent` làm hàng nghìn MISS

Server phục vụ cùng public CSS cho mọi browsers nhưng khai báo `Vary: User-Agent`. CDN tạo rất nhiều variants.

**Phân tích:** Chiều không cần thiết làm key cardinality tăng. Nếu xác nhận response không đổi theo User-Agent, bỏ chiều ấy khỏi selection policy; nếu thực sự mobile/desktop khác nhau, dùng bucket nhất quán.

### 13.7. Cross-host collision vì chỉ key theo `:path`

CDN nhận `shop-a.example.com/home` và `shop-b.example.com/home` nhưng một custom key bỏ authority.

**Phân tích:** Hai virtual hosts không mặc nhiên tương đương. Khôi phục host/authority trong identity và kiểm tra route/tenant trust. Cùng IP hoặc cùng HTTP/3 connection provider không làm hai origins thành một.

### 13.8. Cache poisoning qua unkeyed forwarded header

Một origin dùng `X-Forwarded-Host` chưa được verify để render absolute URLs, trong khi CDN không phân biệt input ấy trong key.

**Phân tích:** Response có thể phụ thuộc untrusted input không keyed. Cần validate trusted proxy chain, authority và inputs có ảnh hưởng; không shared-cache response bị đầu vào chưa kiểm soát làm sai.

### 13.9. User B nhận cached profile của user A

Endpoint `/v1/me` được CDN cache theo URL bất chấp response `private` hoặc thiếu đúng authorization policy.

**Phân tích:** Sự cố bảo mật ở **điều kiện lưu lẫn điều kiện tái sử dụng**, không chỉ cache key. Dừng route/purge, rà soát dữ liệu ảnh hưởng, sửa access control và test nhiều principals/tenants. Không cho `public` chỉ để tăng HIT.

### 13.10. Signed query bị loại khỏi key

Một CDN bỏ `expires` và `signature` khỏi key của URL download trong khi quyền đọc phụ thuộc chúng.

**Phân tích:** Cache lookup có thể bypass validation/TTL của quyền truy cập. Thiết kế authorization đúng trước reuse; đừng biến signed URL thành public entry chỉ bằng query normalization.

### 13.11. CORS headers thay đổi theo `Origin` nhưng không có variant

Backend phản hồi `Access-Control-Allow-Origin` theo request `Origin`, nhưng shared cache chọn cùng response cho origins khác nhau.

**Phân tích:** Cần xem `Vary: Origin`/key policy phù hợp và bảo vệ CORS/credentials đúng. `Vary` vẫn không phải authorization backend.

### 13.12. Cached `404` cho file vừa được tạo

Client GET báo cáo trước khi worker tạo file, một CDN giữ `404` theo policy. Sau khi job xong, CDN vẫn trả 404 cho cùng URI.

**Phân tích:** Key đúng nhưng **freshness/invalidation** không đáp ứng business requirements. Dùng TTL phù hợp, purge hoặc job status endpoint; không sửa bằng cách bỏ query khác vô cớ.

### 13.13. Cached redirect dẫn tới destination cũ

Origin từng phát `308 Location: /old`, cache còn giữ response fresh dù origin hiện đã chuyển sang `/new`.

**Phân tích:** Redirect response cũng được chọn bằng method/URI và có cache semantics. Follow redirect tạo request mới. Cần policy/invalidation phù hợp, không xem đây chỉ là DNS hoặc routing bug.

### 13.14. POST thanh toán retry bị nhầm với HTTP cache key

Client POST mất response, gửi lại với body giống hệt. Team cho rằng “cùng URI nên cache sẽ ngăn duplicate”.

**Phân tích:** **HTTP response caching không thay thế idempotency của nghiệp vụ POST.** Server cần cơ chế idempotency key, transaction state và retry contract. Không dùng cached GET representation để đáp một POST mutation.

### 13.15. HTTP/3 nhanh nhưng `no-store`

Client tới CDN bằng QUIC, nhận response từ origin rất nhanh trên connection warm. Response có `Cache-Control: no-store`.

**Phân tích:** Transport tối ưu không làm response được cache; phải tách **connection reuse** và **response reuse**. `no-store` vẫn áp dụng trong HTTP/3.

### 13.16. Purge chỉ một variant hoặc region

Catalog có variants vi/en và nhiều edge regions. Deploy cập nhật tiếng Việt, operator purge một key/edge nhưng người dùng ở nơi khác còn thấy bản cũ.

**Phân tích:** Invalidation cần cover đúng **key/variant/region**. CDN purge không xóa browser local cache; dùng TTL/ETag/versioning và kế hoạch rollout/rollback phù hợp.

## 14. Câu hỏi tự kiểm tra

### Câu 1. Primary cache key theo mô hình HTTP là gì?

**Method và target URI.** `Vary` còn tham gia secondary response selection; các cache tiers có thể có partitions/custom keys nhưng không được bỏ ngữ nghĩa.

### Câu 2. Cùng `/catalog` nhưng hai host khác nhau có tự cùng cached body?

**Không.** Authority là một phần của target URI và có thể xác định resource/tenant khác.

### Câu 3. URL fragment `#section` có đến origin như một phần request target?

**Không.** Fragment thường được xử lý phía client; origin không dùng fragment trong HTTP request target để chọn representation.

### Câu 4. Bỏ query `page` khỏi key có luôn an toàn?

**Không.** Nếu page ảnh hưởng content, đó là gộp hai resources khác nhau.

### Câu 5. Có thể sort tất cả query parameters trước khi key lookup?

**Không mặc định.** Thứ tự, duplicate parameters, percent encoding và signatures có thể có ý nghĩa; phải xác minh application semantics.

### Câu 6. `Vary: Accept-Language` làm gì?

Nó yêu cầu cache matching request header field ấy khi chọn stored representation, tránh trả sai ngôn ngữ.

### Câu 7. `Vary: *` nghĩa cache phải lưu tất cả headers dưới dạng key?

**Không.** Nó ngăn chọn stored response như matching variant thông thường.

### Câu 8. `Accept-Encoding` và `Content-Encoding` khác nhau ở đâu?

`Accept-Encoding` là khả năng/ưu tiên client gửi; `Content-Encoding` mô tả coding của response body. `Vary: Accept-Encoding` giúp chọn đúng variant.

### Câu 9. HTTP/2 HPACK và HTTP/3 QPACK có thay `Vary: Accept-Encoding` không?

**Không.** HPACK/QPACK nén header fields trên wire, không thay content coding của representation.

### Câu 10. Một stored response key matching và fresh có luôn được reuse?

**Không.** Vẫn phải xét `no-cache`, authorization, request directives, preconditions và các constraints khác.

### Câu 11. `ETag` là primary cache key?

**Không.** Nó là validator của selected representation, giúp revalidation qua `If-None-Match`/`304`.

### Câu 12. `304 Not Modified` có JSON body mới?

**Không.** Cache cần body cũ matching để tái sử dụng sau validation hợp lệ.

### Câu 13. `Cache-Control: no-cache` có nghĩa không được store?

**Không.** Thông thường có thể store, nhưng phải successful validation trước reuse.

### Câu 14. `Cache-Control: private` và `public` khác gì về shared cache?

`private` ngăn shared cache lưu toàn response theo quy tắc; `public` có thể cho shared caching trong các điều kiện phù hợp, **không xác nhận nội dung thật sự được công khai**.

### Câu 15. Có `Vary: Authorization` thì có thể shared-cache mọi profile?

**Không.** Vary chỉ giúp matching, không thay authorization và shared-cache eligibility; personal data thường nên private/no-store.

### Câu 16. Cache key có cần tự bao gồm body POST JSON không?

**Không được giả định** HTTP cache chuẩn tự thêm request body vào primary key. Caching POST có điều kiện riêng; retry POST cần idempotency contract, không phải HTTP cache key.

### Câu 17. Response `Age: 90` với `max-age=60` có được bắt đầu lại TTL khi browser nhận?

**Không.** Current age phải xét tuổi đã có, `Date`/`Age` và thời gian chuyển/lưu.

### Câu 18. Hit ratio rất cao có tự chứng minh key đúng?

**Không.** Key gộp sai user/tenant có thể cho HIT cao nhưng gây leak. Đúng response và quyền truy cập quan trọng hơn performance.

### Câu 19. CDN HIT có nghĩa browser không dùng mạng?

**Không.** Browser vẫn gọi CDN và nhận body; browser local HIT mới có thể tránh network request cho resource.

### Câu 20. Cùng HTTP/3 connection có làm hai URLs thành cùng cache key?

**Không.** Connection transport không thay đổi resource identity/representation selection.

### Câu 21. `Set-Cookie` có tự cấm HTTP caching trong mọi trường hợp?

**Không có quy tắc HTTP chung tuyệt đối như vậy.** Phải xét vendor policy và dữ liệu theo session, đặt response directives phù hợp.

### Câu 22. Purge CDN có xóa mọi browser local cache không?

**Không.** Browser và CDN có lifecycle riêng; immutable assets nên dùng content-hashed URLs.

### Câu 23. Khi cache có stored response nhưng `Vary` không matching, nó có thể dùng body vì TTL còn?

**Không.** Freshness không làm một variant sai trở nên phù hợp.

### Câu 24. Vì sao `Vary: User-Agent` có thể giảm hit ratio?

Vì raw User-Agent có rất nhiều giá trị; nếu origin không khác content theo nó, tạo variants không cần thiết sẽ phân mảnh cache.
## 15. Checklist thiết kế cache key và xử lý sự cố

### 15.1. Trước khi bật hoặc thay custom key

1. **Phạm vi cache:** Browser/private, CDN/shared, reverse proxy hay application cache? Có data được phép share giữa users/tenants không?
2. **Primary identity:** Method, scheme, authority/port, path và query có được giữ đúng theo target URI và routing contract không?
3. **Query meaning:** Những parameters nào ảnh hưởng body, status, redirects, quyền, signatures, experiment assignments và API version?
4. **Canonicalization:** Sort, lowercase, percent-decode, remove trailing slash, duplicate parameter handling có thực sự tương đương tại origin không?
5. **Selected dimensions:** Response có `Vary` cho mọi request headers mà origin dùng để chọn representation không?
6. **Representation correctness:** `Accept`, `Accept-Language` và `Accept-Encoding` có được xử lý đúng media type/language/content coding không?
7. **Key cardinality:** Có field không liên quan như raw User-Agent tạo quá nhiều variants không? Bỏ nó có làm response khác nhau bị gộp không?
8. **Trust boundary:** `Host`/`:authority`, forwarded headers và tenant identity đã được validate chưa?
9. **Credentials:** Request có `Authorization`/`Cookie`, response có `Set-Cookie`, PII hay session-specific data không?
10. **Eligibility:** `no-store`, `private`, `public`, `no-cache`, shared caching constraints và method/status semantics được tôn trọng?
11. **Freshness:** `max-age`/`s-maxage`, `Date`/`Age`, validators, stale policies và `304` được xử lý đúng?
12. **Invalidation:** Purge có target đúng key/variant/region không? Browser local cache còn có thể fresh không?
13. **Observability:** Có thể phân biệt browser HIT, CDN HIT, revalidation, MISS và origin request bằng logs/`Cache-Status` không?
14. **Testing:** Đã có test matrix với nhiều queries, languages, encodings, hosts, users và status codes chưa?
15. **Rollback:** Nếu phát hiện key collision/data leak, có thể tắt cached route và purge nhanh, điều tra scope ảnh hưởng không?

### 15.2. Test matrix tối thiểu cho một endpoint public

| Cặp requests | Dự kiến được dùng cùng representation? | Điều cần xác minh |
| --- | --- | --- |
| `/catalog?page=1` vs `page=2` | **Không** nếu page làm body khác | Query nằm trong identity |
| `/catalog` vi vs en | **Không** khi body khác | `Vary: Accept-Language`/selection |
| Cùng URL/language: gzip vs identity | Không dùng nhầm encoded bytes | `Vary: Accept-Encoding`/Content-Encoding |
| `?utm_source=a` vs `b` | Có thể nếu origin không khác output | Parameter filtering thực sự safe |
| Same path, host A vs host B | Không mặc định | Authority/virtual host boundary |
| Browser A token vs browser B token | Không shared-cache nếu personalized | `private/no-store`, authorization |
| Same response, fresh vs stale | Khác quyền reuse ngay | `Age`/TTL/revalidation |
| Validator matches vs mismatches | `304` hoặc body mới theo condition | ETag thuộc selected variant |
| `GET` vs `DELETE` cùng URI | Không cùng operation | Method semantics/invalidation |
| CDN response vs origin direct | Phải tương đương theo đúng context | Cache key/policy mismatch |

### 15.3. Khi thấy sai response từ cache

```mermaid
flowchart TD
    A["Dấu hiệu: response sai"] --> B{"Sai user/tenant hoặc chứa dữ liệu nhạy cảm?"}
    B -- "Có" --> S["Ưu tiên sự cố bảo mật: bypass/purge, khoanh vùng"]
    B -- "Không" --> C["So origin direct với edge và browser"]
    C --> D{"Sai từ origin?"}
    D -- "Có" --> E["Sửa routing / content negotiation / authorization ở origin"]
    D -- "Không" --> F["Kiểm tra method + URI + Vary + custom key"]
    F --> G{"Entry phù hợp nhưng stale?"}
    G -- "Có" --> H["Điều tra freshness, validator, purge"]
    G -- "Không" --> I["Điều tra key collision, unkeyed input, transformations"]
    S --> J["Rà soát scope, rollback và regression tests"]
    E --> J
    H --> J
    I --> J
```

**Ưu tiên xử lý dữ liệu sai trước khi tối ưu hit ratio.** Với sự cố rò rỉ, cần chính sách báo cáo nội bộ và đánh giá ảnh hưởng, không chỉ purge rồi coi như xong.

### 15.4. Khi cache MISS nhiều nhưng chưa thấy sai dữ liệu

Điều tra theo thứ tự:

1. Response có được phép **store** không, và cache có thực sự lưu không?
2. Primary key có quá nhiều query variants/URL versions không?
3. `Vary` có những dimensions biến thiên quá nhiều, dù content không thay đổi?
4. Entries còn fresh hay đã stale, bị revalidate trên mỗi request vì `no-cache`?
5. Browser có Disable cache/reload semantics, CDN có bypass policy không?
6. Caching proxy có limits về size, capacity, `Set-Cookie`, Authorization hoặc status không?
7. HTTP/1.1–HTTP/3/connection reuse có làm các phép đo không so sánh được không?
8. Có request collapsing khi key hot hết TTL để tránh stampede không?
9. Sau khi sửa, **request hit ratio, byte hit ratio, origin offload và p95/p99** có cải thiện mà không có mismatch mới không?

### 15.5. Khi thay cache key trên production

Một quy trình thận trọng:

- Ghi rõ current key dimensions và proposed canonicalization.
- Dùng staging/traffic replay với dữ liệu không nhạy cảm để so **body/status/headers** của các request pairs muốn gộp.
- Thêm regression tests cho query order, duplicate parameters, encoding, host, language, content coding, tokens giả lập.
- Rollout một phần theo cache configuration/version và theo dõi mismatch/429/5xx/TTFB cùng origin request rate.
- Chuẩn bị purge key cũ, rollback rule mới và kiểm soát multi-region propagation.
- Không để thay đổi key phụ thuộc vào một cấu hình edge cũ mà origin team không biết.

## 16. Tổng kết: khóa đúng quan trọng hơn khóa nhỏ

**Khóa lưu đệm trong HTTP** bắt đầu từ **request method + target URI**. URI bao gồm scheme, authority, path và query khi có; URL fragment không được gửi trong HTTP request target. Khi origin tạo nhiều representations theo request headers, `Vary` cho biết **những chiều secondary matching** mà cache phải cân nhắc. CDN có thể tùy chỉnh key hoặc chuẩn hóa inputs, nhưng những requests được gộp **phải thật sự tương đương và được phép dùng chung response**.

Những điều cần nhớ:

- **Không key chỉ theo path nếu method, host, query hoặc representation dimensions làm thay đổi kết quả.**
- **`Vary: Accept-Language`, `Vary: Accept-Encoding` và `Vary: Accept`** giúp phân biệt nội dung theo negotiated headers; `Vary: *` không có nghĩa “cache tất cả”.
- **Key matching không tự chứng minh reuse hợp lệ**: còn phải xét freshness, request/response `Cache-Control`, authorization, `ETag`/`304` và status semantics.
- **`ETag` là validator, không phải primary cache key**; `304` không gửi response body mới.
- **Content-Encoding khác HTTP/2 HPACK và HTTP/3 QPACK**; transport/framing không thay ngữ nghĩa cache key.
- **Custom normalization phải có chứng cứ về tương đương**: sort/remove/decode query hoặc bucket headers sai có thể gây cache poisoning, cache deception hoặc sai dữ liệu.
- **Không dùng `Vary` đơn độc để bảo mật dữ liệu theo user**. Response nhạy cảm cần access control và `private/no-store` thích hợp.
- **Bỏ dimensions vô ích có thể tăng hit ratio**, nhưng gộp dimensions thực sự ảnh hưởng response có thể tạo sự cố bảo mật.
- **Đo HIT/MISS/bytes/offload ở đúng cache tier**; curl gửi conditional request không phải bằng chứng một cache đã HIT.
- **Purge phải đúng key/variant/region**, và không tự xóa browser private cache đã fresh.

Khi nhìn thấy một request được trả từ cache, hãy tự hỏi theo thứ tự: **“Method và target URI có đúng không?”, “Các chiều `Vary` được chọn có matching không?”, “Response có được phép lưu và tái sử dụng cho người gọi này ở thời điểm này không?”**. Trả lời đúng cả ba giúp bạn tối ưu HTTP caching để giảm độ trễ, giảm tải mà vẫn giữ chính xác ngữ nghĩa client–server.
