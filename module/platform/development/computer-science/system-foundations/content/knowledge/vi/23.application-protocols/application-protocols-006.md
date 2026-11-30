# Cache HTTP: độ mới, kiểm tra lại và vô hiệu hóa

HTTP cache lưu bản sao của response để phục vụ request sau nhanh hơn, giảm tải cho origin server và tiết kiệm băng thông. Trình duyệt, reverse proxy và CDN đều có thể đóng vai trò cache. Tuy nhiên, một bản sao chỉ có thể được dùng an toàn khi cache hiểu response đó áp dụng cho request nào, còn mới hay đã cũ, có cần hỏi lại origin hay không và khi nào phải loại bỏ bản sao.

Ba khái niệm cốt lõi là:

- **Freshness (độ mới):** khoảng thời gian response có thể được tái sử dụng mà không cần kiểm tra lại với origin, nếu các điều kiện khác đều phù hợp.
- **Revalidation (kiểm tra lại):** gửi request có validator để hỏi origin xem representation đã lưu có còn tương đương hay không. Origin có thể trả `304 Not Modified` hoặc một response mới như `200 OK`.
- **Invalidation (vô hiệu hóa):** đánh dấu một response đã lưu không còn được dùng, chẳng hạn sau khi cache quan sát một request ghi dữ liệu thành công hoặc nhận lệnh purge từ CDN control plane.

Một response hết hạn không nhất thiết đã sai; nó chỉ không còn đủ điều kiện để dùng như một response fresh. Ngược lại, một response có thể bị invalidated trước khi hết hạn nếu dữ liệu nguồn đã thay đổi. Phân biệt hai trường hợp này giúp thiết kế cache đúng và tránh phục vụ dữ liệu cũ ngoài ý muốn.

## 1. HTTP cache nằm ở đâu trong đường đi của request?

Một request có thể đi qua nhiều tầng cache trước khi tới origin:

```mermaid
flowchart LR
    U[Browser / client] --> B[Browser cache]
    B -->|Cache miss hoặc cần revalidate| C[CDN / shared cache]
    C -->|Cache miss hoặc cần revalidate| P[Reverse proxy]
    P -->|Cache miss hoặc cần revalidate| O[Origin server]
    O --> P
    P --> C
    C --> B
    B --> U
```

- **Private cache:** dành riêng cho một người dùng hoặc client, thường là browser cache.
- **Shared cache:** được nhiều người dùng chia sẻ, ví dụ forward proxy, reverse proxy hoặc CDN.
- **Origin server:** nguồn tạo response có thẩm quyền cho tài nguyên.

Mỗi cache có thể lưu một response và quyết định dùng lại response đó theo HTTP caching semantics. Cache ở gần client thường giảm latency; cache ở CDN có thể giảm số request tới origin trên phạm vi địa lý rộng.

HTTP cache không đồng nghĩa với database cache hay application cache. HTTP cache tuân theo request/response metadata như `Cache-Control`, `Date`, `Age`, `ETag` và `Vary`; application cache có thể dùng key, TTL và invalidation riêng.

## 2. Cache key: response được lưu cho request nào?

Cache cần xác định request mới có thể dùng response đã lưu hay không. Khái niệm đó được gọi là **cache key**.

Một HTTP cache thông thường bắt đầu bằng ít nhất method và target URI, trong đó URI gồm scheme, authority/host, path và query. Trong thực tế, nhiều cache chủ yếu lưu response cho `GET`; `HEAD` có quy tắc liên hệ với representation `GET` theo chuẩn.

Ví dụ hai URI sau thường là hai cache key khác nhau:

```text
https://example.test/products?page=1
https://example.test/products?page=2
```

Query string có thể làm thay đổi nội dung representation, vì vậy bỏ query khỏi cache key khi ứng dụng thực sự dùng query để lọc dữ liệu có thể khiến cache trả nhầm nội dung.

### Vary mở rộng cách so khớp cache

Response có thể khai báo:

```http
Vary: Accept-Encoding, Accept-Language
```

Điều này cho biết representation phụ thuộc vào các request header `Accept-Encoding` và `Accept-Language`. Cache phải phân biệt các request có giá trị header tương ứng khác nhau khi tìm response đã lưu.

Ví dụ:

| Request | `Accept-Language` | Representation phù hợp |
| --- | --- | --- |
| A | `vi` | Nội dung tiếng Việt |
| B | `en` | Nội dung tiếng Anh |
| C | `vi` | Có thể dùng lại bản tiếng Việt nếu các điều kiện cache khác phù hợp |

Nếu origin tạo nội dung khác nhau theo một header nhưng không khai báo `Vary` tương ứng, cache có thể dùng một representation cho request không phù hợp. Đây là lỗi correctness và đôi khi tạo rủi ro rò rỉ dữ liệu.

`Vary: *` không khớp với request tiếp theo theo cách thông thường, vì vậy response đó không thể được tái sử dụng bằng phép so khớp cache key thông thường.

Không nên đưa mọi request header vào `Vary` một cách tùy tiện. Điều đó tạo rất nhiều biến thể cache, làm giảm cache hit ratio và có thể khiến cache gần như không tái sử dụng được.

## 3. Freshness lifetime và thời điểm response hết hạn

Một response **fresh** có thể được cache dùng lại mà không cần revalidate với origin. Một response **stale** đã vượt quá freshness lifetime; cache thường phải revalidate trước khi dùng lại, trừ khi có directive hoặc extension cho phép phục vụ stale trong điều kiện cụ thể.

Freshness lifetime có thể được xác định bằng các response header:

- `Cache-Control: max-age=N`: response fresh trong N giây kể từ thời điểm tạo response theo cách tính tuổi của HTTP cache.
- `Cache-Control: s-maxage=N`: freshness lifetime cho shared cache; có ưu tiên cao hơn `max-age` và `Expires` đối với shared cache.
- `Expires: <HTTP-date>`: thời điểm tuyệt đối mà response hết hạn.
- Heuristic freshness: cache có thể ước lượng freshness khi response không cung cấp freshness lifetime rõ ràng và điều kiện chuẩn cho phép.

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=300
Content-Type: application/json

{"service":"catalog","version":3}
```

`max-age=300` cho phép cache coi response fresh trong 300 giây, nếu không có điều kiện khác buộc phải revalidate hoặc ngăn reuse.

### Thứ tự ưu tiên freshness

Đối với shared cache, `s-maxage` có ưu tiên nếu được cung cấp. Nếu không có, `max-age` được dùng trước `Expires`. Nếu không có freshness lifetime rõ ràng, cache có thể dùng heuristic theo quy tắc cho phép.

`Expires` là ngày/giờ tuyệt đối. `max-age` là thời lượng tương đối và thường dễ vận hành hơn vì không phụ thuộc trực tiếp vào đồng hồ của client như một mốc tuyệt đối. Tuy vậy, HTTP age calculation vẫn phải xử lý `Date`, `Age` và thời gian truyền nhận.

## 4. Date, Age và cách cache tính tuổi response

`Date` cho biết thời điểm tạo message theo đồng hồ của sender. `Age` cho biết ước lượng số giây response đã tồn tại kể từ khi được tạo hoặc xác thực lại tại origin. Khi response đi qua nhiều cache, `Age` giúp cache phía sau không hiểu nhầm response vừa mới được tạo chỉ vì nó vừa nhận response từ cache phía trước.

Ví dụ:

```http
Date: Sun, 29 Nov 2026 10:00:00 GMT
Age: 120
Cache-Control: max-age=300
```

Response đã có tuổi xấp xỉ 120 giây. Nếu không có yếu tố thời gian khác, nó chỉ còn khoảng 180 giây freshness, không phải 300 giây mới tính từ lúc cache hiện tại nhận response.

HTTP caching tính tuổi chính xác hơn bằng cách xét tuổi suy ra từ `Date`, giá trị `Age` nhận được, thời gian request/response đi qua mạng và thời gian response nằm trong cache. Một mô hình khái quát:

\[
\text{current age} \approx \text{corrected initial age} + \text{resident time}
\]

Trong đó `resident time` là thời gian response đã nằm trong cache hiện tại. Vì vậy, không nên chỉ lấy thời điểm hiện tại trừ `Date` rồi bỏ qua `Age` hoặc độ trễ truyền nhận.

Nếu `Age` đã bằng hoặc lớn hơn freshness lifetime, response đã stale ngay khi cache nhận nó. Cache có thể lưu response để revalidate sau, nhưng không được coi nó là fresh chỉ vì vừa nhận xong.

## 5. Heuristic freshness

Nếu response không có `max-age`, `s-maxage` hoặc `Expires`, một cache đôi khi có thể tự ước lượng freshness lifetime. Đây là **heuristic freshness**.

Một heuristic thường được nhắc tới là lấy một tỷ lệ nhỏ của khoảng thời gian từ `Last-Modified` tới `Date` (ví dụ 10%). Tuy nhiên, đây chỉ là ví dụ về heuristic có thể được triển khai, không phải một TTL cố định bắt buộc cho mọi cache. Mỗi cache có thể áp dụng quy tắc riêng trong phạm vi HTTP cho phép.

Ví dụ:

```http
Date: Sun, 29 Nov 2026 10:00:00 GMT
Last-Modified: Sun, 22 Nov 2026 10:00:00 GMT
```

Nếu cache dùng heuristic 10%, khoảng thời gian bảy ngày có thể tạo freshness lifetime xấp xỉ 0,7 ngày. Cache khác có thể chọn chính sách khác hoặc không dùng heuristic cho response đó.

Đối với nội dung thường xuyên thay đổi hoặc dữ liệu nhạy cảm, ứng dụng nên gửi chỉ thị cache rõ ràng thay vì dựa vào heuristic. Heuristic không phù hợp để thay thế thiết kế freshness có chủ đích.

## 6. Cache-Control: các directive quan trọng

`Cache-Control` là header chính để điều khiển hành vi cache. Một response có thể chứa nhiều directive, phân tách bằng dấu phẩy.

| Directive | Ý nghĩa chính |
| --- | --- |
| `max-age=N` | Freshness lifetime tối đa N giây cho cache nói chung. |
| `s-maxage=N` | Freshness lifetime cho shared cache; ghi đè `max-age` và `Expires` tại shared cache. |
| `public` | Cho phép shared cache lưu response trong các trường hợp mà nếu không có chỉ thị này có thể bị hạn chế. |
| `private` | Response chỉ dành cho private cache; shared cache không được lưu response đó. |
| `no-cache` | Có thể lưu response nhưng phải revalidate trước khi dùng lại. |
| `no-store` | Cache không được lưu request/response theo phạm vi directive. |
| `must-revalidate` | Khi response stale, cache phải revalidate trước khi reuse; không được tự ý phục vụ stale. |
| `proxy-revalidate` | Quy tắc revalidate khi stale áp dụng cho shared cache. |
| `immutable` | Extension báo representation không thay đổi trong thời gian còn fresh; mức hỗ trợ phụ thuộc cache. |
| `stale-while-revalidate=N` | Extension cho phép phục vụ stale trong một khoảng giới hạn trong khi revalidate nền. |
| `stale-if-error=N` | Extension cho phép dùng stale trong một khoảng giới hạn khi origin gặp lỗi phù hợp. |

`s-maxage` còn có hiệu lực như `proxy-revalidate`: shared cache phải xác thực lại response sau khi nó stale trước khi reuse. Vì vậy, không nên hiểu `s-maxage` chỉ là một TTL riêng cho CDN; nó cũng đặt yêu cầu về việc không tự ý phục vụ stale từ shared cache.

### `no-cache` không có nghĩa là không lưu

`Cache-Control: no-cache` thường bị hiểu nhầm là cấm cache. Ý nghĩa chính là cache phải kiểm tra lại với origin trước khi reuse response đã lưu. Cache vẫn có thể lưu body và validator để lần sau thực hiện conditional request.

### `no-store` khác `no-cache`

`Cache-Control: no-store` yêu cầu cache không lưu request hoặc response theo directive. Dùng nó cho dữ liệu nhạy cảm khi không muốn HTTP cache lưu bản sao. Tuy nhiên, `no-store` không phải bảo đảm xóa mọi bản sao ở mọi nơi và không thay thế mã hóa, kiểm soát truy cập, chính sách log hoặc bảo vệ thiết bị.

### `private` khác `no-store`

`private` cấm shared cache lưu response nhưng private cache như browser cache có thể lưu nếu các điều kiện khác cho phép. `no-store` yêu cầu cache không lưu response.

Ví dụ response riêng tư nhưng có thể lưu trong browser cache:

```http
Cache-Control: private, max-age=60
```

Ví dụ response không nên được lưu trong HTTP cache:

```http
Cache-Control: no-store
```

## 7. Chọn directive theo loại nội dung

Các cấu hình dưới đây là ví dụ định hướng; ứng dụng cần chọn TTL và phạm vi phù hợp với dữ liệu thực tế.

### Tài nguyên tĩnh có version trong URL

```http
Cache-Control: public, max-age=31536000, immutable
```

Có thể dùng thời gian dài nếu URL thay đổi khi nội dung thay đổi, ví dụ `app.8f31c2.js`. Khi phát hành nội dung mới, ứng dụng tạo URL mới để client tải representation mới. `immutable` là extension và không thay thế việc version hóa URL.

### HTML thay đổi thường xuyên

```http
Cache-Control: no-cache
ETag: "page-v42"
```

Browser có thể lưu HTML và validator, nhưng cần revalidate trước khi dùng lại. Nếu nội dung không đổi, origin có thể trả `304` để tiết kiệm truyền body.

### API công khai có thể chia sẻ

```http
Cache-Control: public, max-age=30, s-maxage=120
```

Browser có freshness lifetime 30 giây; shared cache có thể dùng 120 giây theo `s-maxage`. Cần bảo đảm response thực sự giống nhau giữa các người dùng trong cache key/Vary tương ứng.

### API chứa dữ liệu cá nhân

```http
Cache-Control: private, no-cache
```

Response có thể được private cache lưu nhưng phải revalidate trước khi reuse. Nếu chính sách yêu cầu không lưu dữ liệu trong HTTP cache, dùng `no-store` thay vì chỉ `private` hoặc `no-cache`.

## 8. Validator: ETag và Last-Modified

Khi response stale, cache có thể hỏi origin xem representation đã thay đổi chưa. Để làm điều đó hiệu quả, response nên cung cấp **validator**.

Hai validator phổ biến:

- **ETag:** mã định danh phiên bản representation do server tạo.
- **Last-Modified:** thời điểm server cho biết representation được sửa lần cuối.

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: max-age=60
ETag: "catalog-v17"
Last-Modified: Sun, 29 Nov 2026 09:55:00 GMT
Content-Type: application/json

{"items":["keyboard","mouse"]}
```

Khi response hết hạn, cache có thể gửi một conditional request dùng ETag hoặc Last-Modified.

### Strong ETag và weak ETag

Strong ETag thường có dạng:

```http
ETag: "asset-abc123"
```

Weak ETag có tiền tố `W/`:

```http
ETag: W/"page-v17"
```

Strong validator thể hiện dữ liệu representation giống nhau theo yêu cầu so sánh byte-level của HTTP. Weak validator cho phép server coi hai representation là tương đương về ngữ nghĩa dù không nhất thiết giống từng byte.

`If-None-Match` dùng weak comparison khi đánh giá điều kiện GET/HEAD, nên một weak ETag có thể dùng để revalidate cache. `If-Match` dùng strong comparison; `If-Range` cũng cần validator mạnh nếu dùng ETag. Vì vậy, weak ETag phù hợp cho revalidation cache thông thường nhưng không phù hợp cho mọi điều kiện ghi hoặc range operation.

ETag không bắt buộc phải là hash nội dung. Server có thể tạo nó từ version, metadata hoặc một cách định danh representation khác, miễn là validator có ngữ nghĩa đúng và không bị tái sử dụng sai.

### Last-Modified có độ phân giải hạn chế

`Last-Modified` là thời điểm HTTP-date, thường có độ phân giải một giây. Nếu nội dung thay đổi nhiều lần trong cùng một giây, validator này có thể không phân biệt được mọi phiên bản. ETag thường phù hợp hơn khi cần kiểm tra phiên bản chính xác.

## 9. Conditional request với If-None-Match

Khi cache có ETag của response đã lưu, nó có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"
```

Origin so sánh validator với representation hiện tại:

- Nếu representation vẫn phù hợp với validator, origin trả `304 Not Modified`.
- Nếu representation đã thay đổi, origin trả response mới, thường là `200 OK`, kèm body và validator mới.

`304 Not Modified` không chứa representation body. Cache giữ body đã lưu và cập nhật metadata theo response 304 cùng quy tắc HTTP, sau đó có thể dùng representation đã lưu như response vừa được xác thực lại.

Ví dụ:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: max-age=60
ETag: "catalog-v17"
```

Luồng đơn giản:

```mermaid
sequenceDiagram
    participant C as Browser / Cache
    participant O as Origin
    C->>O: GET /catalog + If-None-Match: "catalog-v17"
    O->>C: 304 Not Modified (không có body)
    Note over C: Giữ body đã lưu, cập nhật metadata và freshness
    C->>C: Trả representation đã lưu cho ứng dụng
```

`304` giúp tiết kiệm băng thông vì không cần gửi lại body, nhưng vẫn có chi phí request/round trip tới origin hoặc cache upstream.

## 10. Conditional request với If-Modified-Since

Nếu response có `Last-Modified`, cache có thể gửi:

```http
GET /manual.pdf HTTP/1.1
Host: docs.example.test
If-Modified-Since: Sun, 29 Nov 2026 09:55:00 GMT
```

Nếu representation chưa được sửa sau thời điểm đó, server có thể trả `304 Not Modified`. Nếu đã sửa, server trả representation mới.

Khi request có cả `If-None-Match` và `If-Modified-Since`, `If-None-Match` có ưu tiên trong việc đánh giá điều kiện theo quy tắc HTTP; server không nên coi `If-Modified-Since` là điều kiện thay thế khi ETag đã có mặt.

`If-Modified-Since` phù hợp cho revalidation GET/HEAD nhưng kém chính xác hơn ETag do độ phân giải thời gian và khả năng sai lệch đồng hồ hoặc timestamp.

## 11. Khi nào dùng 304 và khi nào trả 200?

| Tình huống | Response từ origin | Việc cache thực hiện |
| --- | --- | --- |
| Validator còn khớp | `304 Not Modified` | Giữ body đã lưu, cập nhật metadata và freshness. |
| Representation thay đổi | `200 OK` cùng body mới | Thay representation cũ bằng response mới. |
| Không có validator | Thường gửi request đầy đủ | Nhận response mới nếu origin trả representation. |
| Validator không hợp lệ hoặc không thể xử lý | Tùy điều kiện và phương thức | Có thể nhận response đầy đủ hoặc lỗi tương ứng. |

`304` là kết quả của conditional GET/HEAD phù hợp. Nó không phải response lỗi và cũng không có body mới để thay thế nội dung cache.

Nếu origin trả `200 OK` sau revalidation, cache phải xử lý response mới theo cache directives, validator, `Vary` và các quy tắc lưu trữ. Không được mặc định rằng response mới luôn có thể lưu: `no-store`, `private`, status code, authorization và các điều kiện khác vẫn có hiệu lực.

## 12. Revalidation không đồng nghĩa với tải lại toàn bộ dữ liệu

Revalidation kiểm tra tính hợp lệ của bản sao đang lưu. Nếu representation không đổi, `304` cho phép tái sử dụng body. Nếu representation thay đổi, cache nhận response mới.

Có thể yêu cầu revalidation bằng các cách:

- Response `Cache-Control: no-cache`: cache phải revalidate trước khi reuse.
- Request `Cache-Control: no-cache`: yêu cầu cache không dùng response đã lưu mà không revalidate trong request đó.
- Request `Cache-Control: max-age=0`: giới hạn freshness chấp nhận ở mức 0, thường dẫn tới revalidation nếu có response lưu.

`Pragma: no-cache` là cơ chế tương thích cũ được một số client/proxy hỗ trợ; với HTTP hiện đại nên dùng `Cache-Control`.

Revalidation có thể kết thúc tại một cache upstream thay vì origin nếu cache upstream có response phù hợp và có thể xác thực nó. Vì vậy, “revalidate” không nhất thiết luôn đồng nghĩa request đi thẳng tới application server cuối cùng.

## 13. Request Cache-Control directives

Client cũng có thể đưa directive trong request để điều khiển cách cache xử lý request:

| Request directive | Ý nghĩa khái quát |
| --- | --- |
| `no-cache` | Không dùng response đã lưu nếu chưa revalidate. |
| `no-store` | Yêu cầu cache không lưu request và response liên quan. |
| `max-age=N` | Client chỉ chấp nhận response có tuổi không vượt quá N giây. |
| `min-fresh=N` | Client yêu cầu response còn ít nhất N giây freshness. |
| `max-stale=N` | Client cho phép nhận response stale tối đa N giây nếu các quy tắc khác cho phép. |
| `max-stale` không có giá trị | Client có thể chấp nhận response stale với bất kỳ tuổi stale nào, trừ khi directive bắt buộc khác ngăn việc đó. |
| `only-if-cached` | Client muốn cache trả response đã lưu; nếu không đáp ứng được thì cache có thể trả `504 Gateway Timeout`. |

Request directive không xóa bỏ mọi yêu cầu bảo mật hoặc directive bắt buộc ở response. Ví dụ, `max-stale` không cho phép cache bỏ qua `must-revalidate`, `proxy-revalidate` hoặc yêu cầu revalidation của `s-maxage` tại shared cache.

## 14. Invalidation: khi nào bản sao phải bị vô hiệu hóa?

Freshness và invalidation giải quyết hai câu hỏi khác nhau:

- Freshness: bản sao còn trong thời gian có thể dùng mà không hỏi lại origin không?
- Invalidation: có sự kiện nào khiến bản sao không còn được phép dùng, dù TTL chưa hết không?

Một HTTP cache nhận được request dùng phương thức không an toàn (unsafe method) và nhận response không lỗi từ origin phải invalidate response đã lưu cho target URI theo quy tắc HTTP. Ví dụ các phương thức có thể làm thay đổi trạng thái là `PUT`, `POST`, `PATCH` và `DELETE`; phương thức nào thực sự thay đổi dữ liệu phụ thuộc ứng dụng.

Ví dụ:

```http
DELETE /products/42 HTTP/1.1
Host: api.example.test
```

Nếu cache quan sát response thành công cho request này, nó phải invalidate response đã lưu cho URI đích theo quy tắc invalidation. Cache có thể invalidate thêm URI trong `Location` hoặc `Content-Location` nếu cùng origin và đáp ứng điều kiện chuẩn.

`GET` và `HEAD` là safe methods theo ngữ nghĩa HTTP; cache không tự suy ra rằng một GET đã thay đổi tài nguyên chỉ vì server có side effect ngoài ý muốn. API nên tuân thủ semantics của method.

### Invalidation qua một cache không xóa mọi cache khác

HTTP invalidation chỉ có hiệu lực với cache nhận được request unsafe và response liên quan. Browser cache, CDN ở vùng khác hoặc proxy không nằm trên đường request có thể không quan sát được thao tác ghi.

Do đó, nếu ứng dụng cập nhật dữ liệu qua API nhưng muốn nội dung đã cache ở CDN thay đổi ngay, thường cần một cơ chế purge/invalidation riêng của CDN hoặc thiết kế URL versioned. Không nên giả định một `DELETE` tới origin sẽ tự xóa mọi bản sao phân tán.

## 15. Purge và invalidation ở CDN

CDN thường cung cấp API hoặc control plane để purge cache theo:

- URL cụ thể.
- Prefix hoặc nhóm URL theo quy tắc của nhà cung cấp.
- Cache tag/surrogate key gắn với nhiều representation.
- Toàn bộ zone hoặc namespace cache trong trường hợp cần thiết.

Ví dụ quy trình ở mức khái niệm:

1. Người dùng cập nhật sản phẩm `42`.
2. Backend lưu thay đổi thành công.
3. Backend hoặc hệ thống event phát tín hiệu purge cho URL `/products/42` hoặc tag `product-42`.
4. CDN loại bỏ hoặc đánh dấu stale các object phù hợp.
5. Request tiếp theo tới CDN lấy representation mới từ origin hoặc cache upstream.

API purge và cache tag không thuộc HTTP caching core; cú pháp và semantics phụ thuộc nhà cung cấp CDN. Cần xử lý retry, quyền xác thực, giới hạn rate và thứ tự event.

### Race giữa update và purge

Nếu purge xảy ra trước khi dữ liệu mới được commit, request tiếp theo có thể nạp lại dữ liệu cũ rồi cache nó. Vì vậy, thứ tự an toàn thường là commit dữ liệu trước, sau đó mới phát purge. Với hệ thống phân tán, event có thể tới trễ hoặc lặp; cần thiết kế idempotency và cơ chế retry.

## 16. Stale response và các extension phục vụ stale

Một response stale thường cần revalidate trước khi reuse. Tuy nhiên, trong một số hệ thống, phục vụ dữ liệu hơi cũ vẫn tốt hơn trả lỗi hoặc làm người dùng chờ lâu.

### stale-while-revalidate

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Sau khi response hết 60 giây freshness, cache có thể phục vụ bản stale trong tối đa 30 giây trong khi thực hiện revalidation nền, nếu cache hỗ trợ extension này và các điều kiện áp dụng cho phép.

### stale-if-error

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

Nếu origin gặp lỗi phù hợp trong thời gian cho phép, cache có thể phục vụ response stale trong tối đa 300 giây theo extension này. Nó giúp tăng khả năng sẵn sàng cho nội dung mà độ cũ có thể chấp nhận.

Các extension stale không có nghĩa mọi response stale đều an toàn để phục vụ. Không nên áp dụng cho dữ liệu quyền truy cập, số dư tài chính, trạng thái giao dịch hoặc nội dung cần nhất quán mạnh nếu sản phẩm không chấp nhận dữ liệu cũ.

`must-revalidate` và các yêu cầu tương ứng có thể hạn chế việc dùng stale. Cần kiểm tra tương tác giữa directive, loại cache và extension mà nền tảng thực sự hỗ trợ.

## 17. Cache cho response có Authorization, Cookie và dữ liệu cá nhân

Shared cache cần đặc biệt cẩn thận với response phụ thuộc danh tính người dùng.

### Authorization

Theo HTTP caching rules, shared cache không được reuse response cho request có `Authorization` trừ khi response có chỉ thị rõ ràng cho phép shared caching, chẳng hạn `public`, `s-maxage` hoặc `must-revalidate` theo điều kiện chuẩn. Nếu API trả dữ liệu cá nhân, không nên bật `public` chỉ để tăng cache hit ratio.

### Cookie và Set-Cookie

Sự hiện diện của `Cookie` trong request hoặc `Set-Cookie` trong response không tự động là một lệnh HTTP cấm cache trong mọi trường hợp. Tuy nhiên, nếu representation phụ thuộc session hoặc user identity, hệ thống phải cấu hình cache key và directives đúng. Nhiều ứng dụng chọn `private` hoặc `no-store` cho response cá nhân.

Không nên đưa toàn bộ `Cookie` vào cache key mà không đánh giá, vì cookie có thể có nhiều giá trị thay đổi theo tracking hoặc session và làm cache fragmentation. Nếu nội dung phụ thuộc cookie cụ thể, cần thiết kế vary/key một cách có chủ đích và bảo đảm không rò rỉ dữ liệu giữa người dùng.

### Các header khác

Nếu response thay đổi theo `Origin`, `Accept-Language`, `Accept-Encoding` hoặc một request header khác, cần cân nhắc `Vary` tương ứng. Nếu cache tùy biến bỏ qua header ảnh hưởng nội dung, có thể trả nhầm representation.

## 18. Cache poisoning và sai lệch cache key

**Cache poisoning** xảy ra khi kẻ tấn công khiến cache lưu một response không phù hợp với request mà người dùng khác sẽ gửi, thường do cache key không phản ánh đầy đủ các đầu vào làm thay đổi response.

Ví dụ, origin tạo nội dung dựa trên một header `X-Forwarded-Host`, nhưng CDN không đưa header đó vào cache key hoặc không chuẩn hóa nó đúng cách. Kẻ tấn công có thể gửi giá trị độc hại để response bị cache và phục vụ cho request sau.

Các biện pháp giảm rủi ro:

- Chỉ tin các forwarding header được proxy tin cậy ghi đè; không tin tùy tiện giá trị client gửi.
- Đảm bảo cache key/Vary phản ánh mọi header có ảnh hưởng tới representation.
- Chuẩn hóa host, path, query và header nhất quán giữa CDN, reverse proxy và origin.
- Không cache response lỗi hoặc response chứa dữ liệu người dùng nếu chính sách không cho phép.
- Kiểm tra các khác biệt trong cách parse URL, query parameter và header giữa các tầng.
- Giới hạn hoặc loại bỏ các header không cần thiết trước khi chuyển tới origin.

Cache key sai không chỉ làm giảm correctness mà còn có thể tạo cache poisoning, cache deception hoặc rò rỉ nội dung riêng tư.

## 19. Ví dụ thực hành với curl

### Xem response header

```bash
curl -sS -D - -o /dev/null https://example.test/assets/app.js
```

`-D -` in response headers ra stdout; `-o /dev/null` bỏ body để dễ quan sát cache metadata.

### Gửi conditional request với ETag

```bash
curl -i https://api.example.test/catalog
```

Giả sử response có:

```http
ETag: "catalog-v17"
```

Gửi request tiếp theo:

```bash
curl -i \
  -H 'If-None-Match: "catalog-v17"' \
  https://api.example.test/catalog
```

Nếu representation chưa đổi và điều kiện khớp, origin có thể trả `304 Not Modified`.

### Yêu cầu revalidation

```bash
curl -i \
  -H 'Cache-Control: no-cache' \
  https://api.example.test/catalog
```

Đây là request yêu cầu cache không dùng response lưu mà chưa revalidate. Hành vi thực tế còn phụ thuộc các cache trên đường đi và cấu hình của chúng.

### Quan sát cache qua CDN

CDN có thể thêm header chẩn đoán riêng như `Age`, `Via`, `X-Cache`, `CF-Cache-Status` hoặc header tương tự. Các header này không có cùng semantics giữa nhà cung cấp. Dùng chúng để quan sát hit/miss/revalidation, nhưng không xem tên header riêng của một CDN là chuẩn HTTP chung.

## 20. Thiết kế chiến lược cache theo vòng đời dữ liệu

Một cách thiết kế thực tế là phân loại tài nguyên theo tần suất thay đổi và mức độ nhạy cảm:

| Loại nội dung | Chiến lược thường dùng | Lý do |
| --- | --- | --- |
| JS/CSS/image có hash trong URL | TTL dài, có thể `immutable` | URL mới đại diện cho nội dung mới. |
| HTML ứng dụng | `no-cache` kèm ETag | Browser lưu body nhưng kiểm tra lại khi dùng. |
| API công khai ít thay đổi | `max-age` và `s-maxage` phù hợp | Chia sẻ được giữa client và CDN. |
| API công khai thay đổi nhanh | TTL ngắn, validator và purge | Giảm stale window và tiết kiệm body khi không đổi. |
| Response theo user/session | `private` hoặc `no-store` tùy yêu cầu | Tránh shared cache phục vụ nhầm dữ liệu. |
| Dữ liệu giao dịch cần mới | Revalidation nghiêm ngặt hoặc không cache | Tránh hiển thị trạng thái cũ gây quyết định sai. |

Khi thiết kế, cần trả lời:

1. Representation phụ thuộc vào URI và request header nào?
2. Ai được phép lưu: browser, proxy hay CDN?
3. Dữ liệu có thể cũ tối đa bao lâu?
4. Có validator nào để revalidate tiết kiệm băng thông?
5. Sự kiện cập nhật nào cần purge hoặc invalidation?
6. Khi origin lỗi, có được phục vụ stale không?
7. Cache key có tách biệt người dùng, ngôn ngữ, encoding và tenant đúng không?
8. Làm thế nào quan sát hit, miss, stale, revalidation và purge?

## 21. Những hiểu nhầm thường gặp

- **“Hết TTL nghĩa là dữ liệu sai.”** Hết freshness chỉ có nghĩa cache cần revalidate hoặc áp dụng chính sách stale hợp lệ; representation có thể vẫn chưa đổi.
- **“no-cache nghĩa là không lưu.”** `no-cache` cho phép lưu nhưng yêu cầu revalidate trước khi reuse.
- **“private nghĩa là không lưu.”** `private` cấm shared cache lưu; private cache vẫn có thể lưu nếu điều kiện khác cho phép.
- **“no-store xóa mọi bản sao trên Internet.”** Directive chỉ điều khiển hành vi HTTP cache trong phạm vi áp dụng; không thay thế bảo vệ thiết bị, log hay hệ thống khác.
- **“304 là response rỗng không có ích.”** Cache dùng body đã lưu và cập nhật metadata, nhờ đó tránh tải lại body.
- **“ETag luôn là hash nội dung.”** ETag là validator do server định nghĩa, không bắt buộc phải là content hash.
- **“Set-Cookie tự động cấm cache.”** Header này không phải directive cấm cache; cần cấu hình `private`/`no-store` và cache key phù hợp với dữ liệu cá nhân.
- **“DELETE tới origin tự purge mọi CDN.”** Cache chỉ invalidate theo những request/response mà nó quan sát; purge phân tán thường cần API riêng.
- **“Vary chỉ là metadata.”** `Vary` ảnh hưởng cách cache so khớp request và có thể quyết định có trả đúng representation hay không.
- **“stale-while-revalidate luôn an toàn.”** Chỉ dùng khi sản phẩm chấp nhận stale trong khoảng giới hạn và dữ liệu không yêu cầu nhất quán mạnh.
- **“Cache hit luôn tốt.”** Cache hit sai người dùng hoặc sai biến thể là lỗi correctness và có thể là sự cố bảo mật.

## 22. Quy trình chẩn đoán cache trả dữ liệu cũ

Khi client nhận nội dung cũ hoặc không thấy thay đổi vừa phát hành, có thể kiểm tra theo thứ tự:

1. Xác định response đang được phục vụ từ browser cache, service worker, reverse proxy hay CDN.
2. Xem `Cache-Control`, `Date`, `Age`, `Expires`, `ETag`, `Last-Modified` và `Vary`.
3. Tính response còn fresh hay đã stale; không chỉ nhìn TTL cấu hình ở origin.
4. Kiểm tra request có `If-None-Match` hoặc `If-Modified-Since` không và origin trả `304` hay `200`.
5. Kiểm tra cache key có chứa đúng host, path, query và các header được khai báo trong `Vary` không.
6. Xác nhận thao tác cập nhật dữ liệu đã commit trước khi purge.
7. Kiểm tra purge có tới đúng zone, URL, tag và mọi POP cần thiết theo chính sách nhà cung cấp không.
8. Kiểm tra có một cache upstream khác vẫn giữ response cũ không.
9. Nếu response phụ thuộc user/session, kiểm tra `private`, `no-store`, Authorization, Cookie và tenant isolation.
10. Sau khi sửa, kiểm tra cả request đầu tiên, request lặp lại, revalidation và các biến thể `Vary`.

Một lần `curl` từ một máy chưa chắc đại diện cho mọi POP CDN hoặc browser cache. Cần quan sát từ các vị trí và lớp cache liên quan.

## 23. Bài tập tự kiểm tra

### Bài 1: Freshness còn lại

Response có `Cache-Control: max-age=600` và khi cache nhận response có `Age: 240`. Nếu bỏ qua các yếu tố thời gian nhỏ khác, response còn khoảng bao nhiêu giây fresh?

**Lời giải:** (600 - 240 = 360) giây. Không bắt đầu lại 600 giây từ lúc cache nhận response.

### Bài 2: Chọn directive

Một file JavaScript có tên chứa content hash và URL thay đổi mỗi lần nội dung thay đổi. Có thể chọn chiến lược cache nào?

**Lời giải:** Có thể dùng TTL dài, ví dụ `Cache-Control: public, max-age=31536000, immutable`, nếu quy trình build bảo đảm URL mới cho nội dung mới và không ghi đè URL cũ.

### Bài 3: no-cache và no-store

Một trang HTML có thể lưu trong browser nhưng cần xác nhận nội dung mới nhất trước khi hiển thị lại. Nên cân nhắc directive nào?

**Lời giải:** `Cache-Control: no-cache` cùng ETag hoặc Last-Modified để browser revalidate. `no-store` sẽ yêu cầu cache không lưu response.

### Bài 4: Conditional request

Cache lưu body với `ETag: "v7"`. Request revalidation gửi `If-None-Match: "v7"`; origin xác nhận representation chưa đổi. Response phù hợp là gì và cache làm gì?

**Lời giải:** Origin trả `304 Not Modified` không có body. Cache giữ body đã lưu, cập nhật metadata/freshness và dùng lại representation đó.

### Bài 5: Vary

Origin trả nội dung theo `Accept-Language` nhưng không gửi `Vary: Accept-Language`. Có rủi ro gì?

**Lời giải:** Cache có thể coi response tiếng Việt và tiếng Anh là cùng biến thể rồi phục vụ sai ngôn ngữ. Cần khai báo `Vary` hoặc thiết kế cache key tương đương.

### Bài 6: Invalidation

Backend cập nhật sản phẩm trong database, sau đó client gọi `DELETE /products/42` tới origin. Có thể kết luận mọi CDN đã xóa cache sản phẩm không?

**Lời giải:** Không. Chỉ cache quan sát request unsafe và response liên quan mới thực hiện HTTP invalidation theo quy tắc. CDN ở nơi khác thường cần purge qua cơ chế riêng.

## Ghi nhớ

- HTTP cache dùng cache key để xác định response phù hợp với request; `Vary` mở rộng việc so khớp theo request header.
- Fresh response có thể được reuse mà không revalidate; stale response thường cần revalidate hoặc chính sách stale được phép.
- `max-age`, `s-maxage`, `Expires`, `Date` và `Age` quyết định freshness và tuổi response; `Age` không được bỏ qua khi cache nhận response từ upstream.
- `no-cache` cho phép lưu nhưng yêu cầu revalidate; `no-store` yêu cầu không lưu; `private` cấm shared cache lưu response.
- ETag và Last-Modified là validator; conditional request dùng `If-None-Match` hoặc `If-Modified-Since`.
- `304 Not Modified` không gửi body mới; cache giữ body cũ và cập nhật metadata sau khi xác thực lại.
- Invalidation sau unsafe method chỉ ảnh hưởng cache quan sát request/response; purge CDN thường cần cơ chế riêng.
- `stale-while-revalidate` và `stale-if-error` là extension cho phép dùng stale trong giới hạn; chỉ dùng khi dữ liệu chấp nhận được độ cũ.
- Response phụ thuộc user/session cần `private`, `no-store`, cache key và `Vary` phù hợp để tránh rò rỉ dữ liệu.
- Khi chẩn đoán dữ liệu cũ, kiểm tra từng tầng cache, freshness, validator, Vary, cache key, purge và thứ tự commit-update.
