# Vô hiệu hóa bộ nhớ đệm sau thao tác thay đổi dữ liệu

Một HTTP cache làm ứng dụng nhanh hơn bằng cách tái sử dụng response của những request trước. Khi dữ liệu ở server thay đổi, bản response đã lưu có thể trở nên **cũ** (*stale*). Nếu không thiết kế cơ chế vô hiệu hóa (*invalidation*), người dùng có thể sửa sản phẩm thành công nhưng tải lại trang vẫn thấy giá cũ, xóa một mục nhưng danh sách vẫn còn mục đó, hoặc đăng xuất nhưng giao diện tiếp tục hiển thị thông tin phiên trước.

Trong hành trình HTTP request–response, cần phân biệt rõ:

- **Invalidation (vô hiệu hóa):** đánh dấu hoặc loại bỏ bản cache để không tiếp tục dùng nó như một response hợp lệ mà không kiểm tra lại.
- **Expiration (hết độ mới):** bản lưu vượt thời gian được phép coi là *fresh* theo `Cache-Control` và các quy tắc HTTP. Bản lưu stale vẫn có thể tồn tại để được xác thực lại.
- **Revalidation (xác thực lại):** cache dùng điều kiện như `If-None-Match`/`ETag` hoặc `If-Modified-Since`/`Last-Modified` hỏi phía server xem có thể tiếp tục dùng bản cũ không.
- **Purge/eviction (xóa bản lưu):** chủ động xóa một hoặc nhiều entry khỏi CDN, proxy, cache ứng dụng hoặc cache phía client.
- **Refresh (nạp lại):** tải phiên bản mới để thay thế dữ liệu cũ; có thể thực hiện sau invalidation hoặc khi bản cũ hết hạn.

Không có một thao tác “xóa cache” nào mặc nhiên áp dụng cho mọi browser, CDN, service worker, Redis và database cùng lúc. Phải xác định **bản nào đang được lưu, ở đâu, key là gì, thành phần nào chứng kiến việc cập nhật, và người dùng cần thấy dữ liệu mới nhanh đến mức nào**.

## 1. Một kịch bản gây nhầm lẫn: cập nhật thành công nhưng GET vẫn cũ

Giả sử một API sản phẩm cho phép đọc và sửa giá:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=180
ETag: "product-42-v3"

{"id":42,"name":"Bình giữ nhiệt","price":250000}
```

Một cache có thể giữ response này; browser được phép dùng bản *fresh* trong 60 giây theo `max-age`, còn shared cache như CDN có thể áp dụng 180 giây theo `s-maxage` nếu các điều kiện caching khác thỏa mãn.

Người quản trị đổi giá từ 250.000 thành 260.000. Database đã ghi giá mới, nhưng hai nơi vẫn có thể giữ response cũ:

```text
Browser của người A: GET /api/products/42 -> response v3
CDN vùng X:          GET /api/products/42 -> response v3

Origin database:     product 42         -> dữ liệu v4
```

Lúc này cần đặt hai câu hỏi khác nhau:

1. **Có cách nào buộc cache đã biết về thao tác sửa phải bỏ bản v3?** HTTP có quy tắc vô hiệu hóa một số URI khi cache chứng kiến request bằng phương thức thay đổi dữ liệu và response không báo lỗi.
2. **Các cache khác, vốn không hề chứng kiến lần sửa, biết dữ liệu v4 bằng cách nào?** Cần TTL, revalidation, purge, đổi URL phiên bản hoặc cơ chế cập nhật riêng.

Đây là cốt lõi của invalidation: **một mutation ở origin không tự truyền tín hiệu xóa mọi bản cache trên Internet**.

## 2. HTTP tự vô hiệu hóa những gì sau phương thức không an toàn?

Trong HTTP, method được chia theo ngữ nghĩa:

| Method | An toàn (*safe*)? | Kỳ vọng về thay đổi dữ liệu | Ảnh hưởng trực tiếp đến invalidation |
|---|---|---|---|
| `GET` | Có | Chỉ đọc; không dùng để thực hiện thay đổi trạng thái được yêu cầu. | Không tự kích hoạt quy tắc invalidation vì là method an toàn. |
| `HEAD` | Có | Lấy metadata của biểu diễn, không nhận body. | Có quy tắc cập nhật/đánh giá response cache riêng, nhưng không phải mutation. |
| `POST` | Không | Thực hiện hành động, tạo tài nguyên hoặc xử lý dữ liệu. | Cache thấy response không lỗi của request này phải xử lý invalidation theo HTTP. |
| `PUT` | Không | Tạo/thay thế trạng thái tài nguyên đích theo ngữ nghĩa PUT. | Tương tự POST. |
| `PATCH` | Không | Sửa một phần tài nguyên. | Tương tự nếu cache xử lý method và response đó. |
| `DELETE` | Không | Xóa liên kết giữa tài nguyên đích và chức năng hiện tại của nó. | Tương tự nếu cache xử lý method và response đó. |

**Safe** không đồng nghĩa **idempotent**. Ví dụ `PUT` và `DELETE` là phương thức không an toàn nhưng có ngữ nghĩa idempotent; `POST` và `PATCH` không được mặc nhiên coi là idempotent. Đặc tính này quan trọng khi client thử lại mutation, nhưng đều phải được xem xét với cache sau khi dữ liệu thay đổi.

### Quy tắc invalidation chuẩn của HTTP cache

Theo ngữ nghĩa HTTP caching, **một cache nhận được response có status không lỗi (nhóm 2xx hoặc 3xx) cho request dùng phương thức không an toàn** phải vô hiệu hóa các bản lưu phù hợp với:

1. **Target URI của request**: URI mà request POST/PUT/PATCH/DELETE đang nhắm tới.
2. **URI trong header `Location`**, nếu có.
3. **URI trong header `Content-Location`**, nếu có.

Với URI lấy từ `Location` hoặc `Content-Location`, cache **không được** vô hiệu hóa URI có origin khác với origin của target URI; đây là giới hạn để tránh dùng một response làm ảnh hưởng tùy ý tới cache của website khác.

Cần hiểu chính xác các giới hạn:

- Quy tắc áp dụng cho **cache thực sự quan sát và xử lý response của request không an toàn**. Một CDN chỉ nhận GET, còn PATCH đi trực tiếp đến origin theo đường khác, không thể biết mutation đó qua quy tắc HTTP này.
- Invalidation của target URI **không suy rộng thành xóa mọi URI có dữ liệu liên quan**. Sửa `/products/42` không tự vô hiệu hóa `/products?page=1`, `/search?q=bottle` hay `/recommendations`.
- Response nhóm **4xx/5xx** không tự kích hoạt quy tắc trên; không thể suy ra dữ liệu đã đổi chỉ vì server nhận request không an toàn.
- Hệ thống có cache key, proxy routing hoặc chính sách edge tùy chỉnh vẫn cần kiểm tra triển khai thực tế; không giả định mọi CDN đều chứng kiến/tuân thủ cùng đường request.
- `Location` thường được dùng trong response tạo tài nguyên hoặc redirect. Nó không phải danh sách tùy ý các khóa cache để purge nhiều tài nguyên.

Đừng thay `POST`/`PATCH` thành `GET` chỉ để “dễ gọi API”: một hành động thay đổi dữ liệu qua GET có thể bị browser, crawler hoặc proxy coi như đọc an toàn, làm phát sinh hành vi không mong muốn và mất cơ chế invalidation đúng ngữ nghĩa.

## 3. Theo dõi cụ thể một chuỗi GET → PATCH → GET

### Bước A: đọc và cache sản phẩm

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=180
ETag: "product-42-v3"

{"id":42,"name":"Bình giữ nhiệt","price":250000}
```

Browser hoặc CDN có thể lưu biểu diễn v3 theo chính sách HTTP.

### Bước B: cập nhật bằng phương thức không an toàn

Client gửi request thay đổi trạng thái cùng target URI:

```http
PATCH /api/products/42 HTTP/1.1
Host: shop.example.com
Content-Type: application/merge-patch+json
If-Match: "product-42-v3"

{"price":260000}
```

Server xử lý, ghi dữ liệu thành công và trả:

```http
HTTP/1.1 204 No Content
ETag: "product-42-v4"
Cache-Control: no-store
```

`204 No Content` là response thành công, **không có body**. Header `If-Match` trên request PATCH giúp bảo vệ khỏi cập nhật dựa trên phiên bản đã cũ: nếu validator hiện tại không còn phù hợp, server có thể trả `412 Precondition Failed` thay vì chấp nhận ghi đè. Đây là **kiểm soát đồng thời khi ghi**, khác với việc cache dùng `If-None-Match` để xác thực lại khi đọc.

Khi browser HTTP cache xử lý cặp PATCH/204 này, nó phải vô hiệu hóa biểu diễn đã lưu cho target URI `/api/products/42` theo quy tắc HTTP. Một shared cache cũng xử lý như vậy **nếu chính nó nhìn thấy request/response PATCH đó**. Tuy nhiên, một CDN khác hoặc browser của người dùng khác không biết gì về sự kiện này thì vẫn có thể giữ v3.

### Bước C: đọc lại

Client gửi:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
```

Nếu cache đã bị vô hiệu hóa, hoặc không còn bản phù hợp để dùng, request phải được lấy từ nguồn mới hơn theo đường xử lý của hệ thống. Origin có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=180
ETag: "product-42-v4"

{"id":42,"name":"Bình giữ nhiệt","price":260000}
```

Đây là kết quả mong muốn **nếu nguồn dữ liệu mà origin đọc cũng đã mới**. Nếu tầng backend có cache ứng dụng cũ, GET vẫn có thể trả v3 dù HTTP cache đã invalidated đúng.

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as HTTP cache thấy PATCH
    participant S as Origin
    participant D as Dữ liệu
    A->>C: GET /products/42
    C->>S: GET (miss)
    S->>D: Đọc v3
    D-->>S: v3
    S-->>C: 200 + ETag v3
    C-->>A: 200 v3 (lưu cache)
    A->>C: PATCH /products/42 (If-Match v3)
    C->>S: Chuyển PATCH
    S->>D: Ghi v4
    D-->>S: Thành công
    S-->>C: 204 No Content
    Note over C: Vô hiệu hóa bản lưu của URI đích
    C-->>A: 204
    A->>C: GET /products/42
    C->>S: GET (miss / cần lấy mới)
    S->>D: Đọc v4
    D-->>S: v4
    S-->>C: 200 + ETag v4
    C-->>A: 200 v4
```

Sơ đồ có một cache minh họa trên đường đi. Trong hệ thống thật, có thể có nhiều cache độc lập; việc cache này thấy PATCH không có nghĩa mọi cache khác cũng thấy.

## 4. Một thao tác ghi thường ảnh hưởng đến nhiều URL

Khi sửa giá sản phẩm 42, thay đổi có thể xuất hiện ở nhiều response:

```text
GET /api/products/42                  -> chi tiết sản phẩm 42
GET /api/products?page=1             -> danh sách sản phẩm
GET /api/products?category=drinkware  -> danh mục liên quan
GET /api/search?q=bottle              -> kết quả tìm kiếm
GET /api/home                        -> sản phẩm nổi bật
GET /api/cart                         -> giỏ hàng tùy người dùng
```

Quy tắc invalidation theo target URI của PATCH chỉ giải quyết được phần trực tiếp. Nó **không tự suy ra đồ thị phụ thuộc nghiệp vụ** giữa các URL. Đối với những response còn lại, ứng dụng phải xây dựng một trong các cơ chế:

- **TTL ngắn:** chấp nhận dữ liệu cũ trong một khoảng có giới hạn bằng freshness lifetime hợp lý.
- **Revalidation:** dùng `ETag`/`Last-Modified` để cache kiểm tra lại khi hết hạn hoặc khi được yêu cầu.
- **CDN purge theo URL/cache key/tag:** chủ động xóa các bản lưu liên quan khi có sự kiện cập nhật.
- **URL phiên bản:** thay URL khi nội dung bất biến theo phiên bản, thường thích hợp cho CSS/JS/ảnh tạo sẵn hơn là API danh sách động.
- **Cập nhật cache phía client:** xóa hoặc làm mới state của ứng dụng sau mutation; vẫn phải xử lý trường hợp người dùng khác hoặc tab khác giữ dữ liệu cũ.

Ví dụ một sự kiện nghiệp vụ `ProductUpdated(id=42)` có thể tương ứng với:

| Dữ liệu thay đổi | HTTP response chịu ảnh hưởng | Chiến lược gợi ý |
|---|---|---|
| Thông tin chi tiết sản phẩm | `/products/42` | Invalidated URI đích nếu cache thấy mutation; có thể purge CDN hoặc revalidation. |
| Trang danh sách có sản phẩm | `/products?page=1` và các biến thể khác | TTL ngắn, purge theo cache tag/danh sách URL hoặc version tài nguyên. |
| Kết quả tìm kiếm | `/search?q=...` | TTL chấp nhận được hoặc invalidation theo index/tag nếu cần cập nhật nhanh. |
| Giỏ hàng cá nhân | `/cart`, `/api/me/cart` | Tránh shared-cache; cập nhật state riêng của người dùng và xét chính sách private cache. |
| Dữ liệu tồn kho để chốt đơn | Endpoint kiểm tra tồn kho | Không dựa vào cache cũ làm nguồn quyết định giao dịch; xác minh ở nguồn đủ mới. |

Một danh sách có nhiều query (`page`, `sort`, `filter`) có thể tạo hàng trăm biến thể trong CDN. Xóa riêng `/products?page=1` không nhất thiết xóa `/products?page=2`. API purge của nhà cung cấp cũng có thể dùng URL đầy đủ, prefix, surrogate key/tag hoặc quy tắc đặc biệt; phải xem hợp đồng và cấu hình thực tế.

## 5. TTL không đồng nghĩa invalidation ngay

Giả sử lúc 10:00, response `GET /products/42` được lưu với:

```http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "product-42-v3"
```

Lúc 10:01, dữ liệu đổi thành v4. Nếu không có purge hoặc invalidation nhìn thấy được, một CDN có bản v3 còn *fresh* theo `s-maxage=300` có thể tiếp tục trả v3 trong thời hạn của nó. `max-age=60` ở browser không ép CDN phải làm mới mỗi 60 giây khi shared cache có `s-maxage` dài hơn.

Phân biệt hai câu sau:

- **“Bản lưu sẽ hết fresh sau X giây.”** Đây là chính sách freshness do thời hạn cache.
- **“Người dùng sẽ thấy dữ liệu mới ngay sau mutation.”** Đây là yêu cầu về tính nhất quán cần cơ chế invalidation/refresh xuyên các lớp.

Một TTL dài giúp tăng cache hit nhưng tăng cửa sổ hiển thị dữ liệu cũ nếu không có purge. TTL quá ngắn gây thêm request đến origin và có thể giảm lợi ích cache. TTL nên được chọn theo mức độ chấp nhận stale của từng tài nguyên, không theo một con số chung cho tất cả endpoint.

### Đừng nhầm các chỉ dẫn Cache-Control

| Cơ chế/header | Nó làm gì? | Điều nó không bảo đảm |
|---|---|---|
| `Cache-Control: no-store` (response) | Yêu cầu cache tuân thủ chuẩn không lưu response/request đó. | Không xóa hồi tố mọi bản cũ đã được lưu trước khi header mới xuất hiện. |
| `Cache-Control: no-cache` (response) | Cho phép lưu nhưng phải xác thực lại trước khi dùng bản lưu. | Không bảo đảm backend sẽ bỏ qua cache ứng dụng. |
| `Cache-Control: max-age=0` | Đặt freshness lifetime bằng 0 cho response. | Không đồng nghĩa xóa bản lưu; có thể còn revalidation. |
| `Cache-Control: private` | Cấm shared cache lưu response; private cache có thể lưu nếu điều kiện khác cho phép. | Không cấm cache trong trình duyệt. |
| `Cache-Control: must-revalidate` | Hạn chế việc dùng response stale khi chưa xác thực lại theo quy tắc. | Không khiến một bản còn fresh tự cập nhật sau mutation ở nơi khác. |
| `ETag` + `If-None-Match` | Cho phép xác thực lại biểu diễn đã lưu và có thể nhận `304`. | Không tự phát hiện thay đổi nếu origin so sánh với dữ liệu ứng dụng đã cũ. |
| CDN purge | Xóa/đánh dấu stale bản lưu trong vùng áp dụng theo API/chính sách CDN. | Không tự xóa cache browser, Redis, mọi CDN khác hoặc state JavaScript. |

Một request:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
Cache-Control: no-cache
```

yêu cầu các HTTP cache không dùng lại bản lưu khi chưa xác thực lại thành công. Đây là công cụ **kiểm tra freshness**, không phải một lệnh xóa Redis hay purge toàn bộ CDN.

## 6. Xác thực lại bằng ETag sau khi dữ liệu thay đổi

Khi response đã stale hoặc client yêu cầu revalidation, cache có thể gửi:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
If-None-Match: "product-42-v3"
```

Nếu biểu diễn hiện tại vẫn là v3, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v3"
Cache-Control: public, max-age=60
```

`304` không chứa body tài nguyên mới; cache cập nhật metadata cho bản đã lưu phù hợp. Nếu biểu diễn đã là v4, origin cần trả nội dung mới:

```http
HTTP/1.1 200 OK
ETag: "product-42-v4"
Content-Type: application/json
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt","price":260000}
```

Validator phải phản ánh **biểu diễn** mà HTTP gửi cho client. Nếu response phụ thuộc ngôn ngữ, định dạng hoặc các biến thể khác, thiết kế ETag và `Vary` cần nhất quán để một validator không bị dùng sai cho các biểu diễn khác nhau.

**Cảnh báo về dữ liệu nguồn:** nếu origin dùng Redis cache phiên bản v3 để trả lời `If-None-Match: "v3"`, server có thể trả `304` dù database đã có v4. HTTP cache làm đúng phần việc revalidation, nhưng hệ thống backend đã cung cấp validator lỗi thời. Vì vậy invalidation app cache và validator HTTP phải cùng bám vào nguồn/version đáng tin cậy.

### If-Match và If-None-Match giải quyết hai vấn đề khác nhau

| Header điều kiện | Trường hợp phổ biến | Mục đích |
|---|---|---|
| `If-None-Match: "v3"` với `GET` | Cache/client đang có v3 và muốn đọc lại. | Tránh tải body nếu chưa đổi; có thể nhận `304`. |
| `If-Match: "v3"` với `PATCH` hoặc `PUT` | Client muốn sửa dựa trên version v3. | Ngăn ghi đè thay đổi của người khác; có thể nhận `412` nếu version không khớp. |

Một API nên quyết định riêng cơ chế đọc có điều kiện và cơ chế cập nhật có điều kiện. `304` không xác nhận rằng thao tác ghi đã thành công; `412` không tự giải quyết cách purge các bản cache của URL liên quan.

## 7. Purge CDN: khi nào cần và phạm vi ra sao?

Khi yêu cầu nghiệp vụ là “sau khi chỉnh sửa phải sớm thấy nội dung mới trên toàn bộ vùng CDN”, chỉ chờ TTL có thể không đủ. Ứng dụng có thể gọi API invalidation của CDN sau khi thay đổi dữ liệu.

Các phương án thường gặp:

| Cách vô hiệu hóa | Phạm vi điển hình | Đánh đổi |
|---|---|---|
| **Purge theo URL chính xác** | Một tài nguyên/đường dẫn và các biến thể theo hợp đồng CDN. | Dễ hiểu, nhưng cần biết query/header nào thuộc cache key. |
| **Purge theo prefix/path** | Một nhóm đường dẫn, nếu CDN hỗ trợ. | Tiện cho danh mục nhưng có thể xóa quá rộng. |
| **Purge theo tag/surrogate key** | Mọi response gắn tag như `product-42`. | Chính xác với đồ thị phụ thuộc, nhưng phải gắn tag nhất quán khi tạo response. |
| **Purge toàn bộ zone** | Phần lớn/toàn bộ cache trong một phạm vi lớn. | Rủi ro tạo tải đột biến đến origin; ít phù hợp cho mỗi lần cập nhật thông thường. |
| **Soft purge** | Đánh dấu bản lưu là stale, có thể giữ để tái xác thực hoặc phục vụ theo chính sách. | Có thể vẫn thấy nội dung stale trong vài điều kiện; phụ thuộc CDN. |

Các tên gọi và semantics cụ thể khác nhau theo nhà cung cấp. Không có một method HTTP `PURGE` chung được tất cả trình duyệt/proxy/CDN tự động hỗ trợ như GET/POST. Nhiều CDN dùng API quản trị có xác thực và giới hạn tốc độ.

### Dùng cache tag cho quan hệ một-nhiều

Ví dụ các response sau cùng chứa sản phẩm 42:

```text
GET /products/42
  Cache tag: product-42

GET /products?category=drinkware&page=1
  Cache tag: product-42, category-drinkware

GET /home
  Cache tag: product-42, home-featured
```

Khi sản phẩm đổi, một lệnh purge theo tag `product-42` có thể vô hiệu hóa những bản lưu đã được đánh tag, **nếu CDN hỗ trợ và nhận tag này từ response**. Trong thiết kế, phải tránh để lộ metadata nhạy cảm qua tag/header dùng để quản trị cache; chi tiết triển khai phụ thuộc nền tảng.

### Thứ tự thao tác an toàn

Một trình tự minh họa cho cập nhật sản phẩm:

```text
1. Xác thực và phân quyền request PATCH/PUT.
2. Kiểm tra điều kiện ghi (ví dụ If-Match) và validate payload.
3. Ghi vào nguồn dữ liệu chính, commit giao dịch.
4. Vô hiệu hóa hoặc cập nhật cache ứng dụng chịu ảnh hưởng.
5. Phát sự kiện ProductUpdated và purge/đánh dấu stale response CDN liên quan.
6. Làm mới trạng thái ở frontend đang thao tác; phản ánh kết quả hoặc chính sách chờ đồng bộ.
7. Theo dõi kết quả purge và kiểm tra các đường GET chịu ảnh hưởng.
```

Thực tế, bước 4–5 có thể cần sự kiện sau commit, transactional outbox hoặc cơ chế retry để tránh tình huống **database đã commit nhưng thông báo purge bị mất**. Một số hệ thống chọn thực hiện invalidation đồng bộ trước khi báo thành công để đạt yêu cầu đọc-sau-ghi; những hệ thống khác chấp nhận cập nhật eventual consistency có giới hạn và thông báo rõ cho client.

Không được giả định một lệnh purge đã gửi là **đã hoàn tất trên mọi edge**. Cần đọc kết quả, trạng thái propagation và độ trễ theo hợp đồng của CDN đang dùng.

## 8. Hai cuộc đua dễ khiến cache cũ quay trở lại

### Cuộc đua 1: nạp bản cũ sau khi xóa cache

```text
T0  Request đọc A miss cache, bắt đầu tải sản phẩm v3 từ nguồn chậm.
T1  Request ghi B cập nhật sản phẩm thành v4.
T2  B xóa key product:42 trong cache ứng dụng.
T3  A hoàn tất với dữ liệu v3 và ghi v3 vào cache lần nữa.
T4  Request đọc C hit v3 -> dữ liệu cũ xuất hiện lại.
```

Trong ví dụ này, invalidation đã chạy nhưng một thao tác nạp dữ liệu chậm **ghi đè bản mới bằng bản cũ**. Có thể xử lý bằng versioned key, compare-and-set theo version, tránh cache kết quả quá cũ hoặc đồng bộ có kiểm soát theo key. Mức độ nhất quán yêu cầu quyết định lựa chọn kỹ thuật.

### Cuộc đua 2: purge chạy trước khi nguồn dữ liệu mới sẵn sàng

```text
T0  Yêu cầu cập nhật bắt đầu.
T1  CDN purge /products/42.
T2  Một GET mới vào CDN, miss rồi gọi origin.
T3  Origin vẫn đọc được v3 do database chưa commit hoặc replica/app cache chưa cập nhật.
T4  CDN lưu response v3 với TTL mới.
T5  Giao dịch cập nhật v4 mới hoàn tất.
```

Kết quả là một bản v3 vừa được “làm mới” TTL. Thứ tự commit, invalidation cache ứng dụng, đồng bộ replica và purge CDN phải phù hợp yêu cầu đọc-sau-ghi; với nhiều replica, có thể cần đọc từ nguồn nhất quán hơn trong giai đoạn chuyển tiếp.

Đây cũng là lý do không nên xem “xóa cache một lần” là đủ khi có nhiều cache hoặc các nguồn dữ liệu cập nhật bất đồng bộ.

### Tránh cache stampede sau purge

Nếu purge một tài nguyên được truy cập hàng triệu lần, nhiều request có thể đồng thời miss và dồn về origin. Tùy mức độ chấp nhận stale, có thể dùng:

- Request coalescing/single-flight ở CDN hoặc ứng dụng để gộp các lần nạp cùng key.
- TTL có phân tán (*jitter*) và cơ chế làm mới chủ động.
- `stale-while-revalidate` hoặc phục vụ stale có kiểm soát khi nghiệp vụ cho phép; không dùng với dữ liệu bắt buộc phải mới ngay.
- Warmup một số URL quan trọng và rate limiting để tránh dồn tải vào nguồn.

Nên ưu tiên purge phạm vi hẹp theo key/tag thay vì xóa toàn bộ cache khi chỉ một sản phẩm đổi.

## 9. Browser cache, service worker và cache phía frontend

Ngay cả khi CDN đã purge thành công, người dùng có thể vẫn thấy bản cũ do:

- Browser HTTP cache đang giữ response còn fresh.
- Service worker lưu response trong Cache Storage theo chiến lược riêng.
- Thư viện dữ liệu frontend giữ object trong memory (query cache/client state).
- Một tab khác đã tải dữ liệu trước khi thay đổi và chưa đồng bộ trạng thái.
- Ứng dụng hiển thị nội dung từ render phía client mà không gửi lại request.

HTTP cache và **Cache Storage API của service worker** là hai cơ chế khác nhau. Một response ở Cache Storage có thể được trả theo code service worker dù TTL HTTP của CDN đã hết; phải xét logic service worker để cập nhật/xóa mục đã lưu.

### Sau mutation, frontend nên làm gì?

Ví dụ một SPA sửa sản phẩm:

```javascript
async function updateProduct(id, patch, etag) {
  const response = await fetch("/api/products/" + id, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": etag
    },
    body: JSON.stringify(patch)
  });

  if (response.status === 412) {
    throw new Error("Sản phẩm đã thay đổi, cần tải lại trước khi sửa");
  }
  if (!response.ok) {
    throw new Error("Không thể cập nhật sản phẩm");
  }

  // Sau khi cập nhật thành công, làm mới nguồn dữ liệu mà UI đang dùng.
  // Ví dụ: queryClient.invalidateQueries({ queryKey: ["product", id] });
}
```

Dòng chú thích cuối chỉ ra trách nhiệm ứng dụng: sau khi PATCH thành công, **invalidate/refetch client query cache** cho sản phẩm và những danh sách liên quan. Nếu gọi lại `fetch` với `cache: "no-store"`, trình duyệt sẽ bỏ qua việc sử dụng/lưu HTTP cache cho request Fetch đó theo chế độ được hỗ trợ; điều này **không tương đương purge CDN hay xóa cache ứng dụng**.

Muốn những người dùng khác nhìn thấy cập nhật ngay, cần chiến lược server/CDN và có thể thêm polling, WebSocket, Server-Sent Events hoặc thông báo thay đổi phù hợp. Refetch trong tab của Alice không tự refresh tab của Bob.

## 10. Đừng đánh đổi quyền riêng tư để lấy dữ liệu mới

Invalidation có thể sai cả về **độ mới** lẫn **quyền truy cập**. Đặc biệt chú ý các endpoint dựa vào `Cookie` hoặc `Authorization`:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"u123","displayName":"An"}
```

Với thông tin tài khoản, đặt chính sách tránh shared cache (thường `no-store` hoặc `private` tùy yêu cầu), đồng thời kiểm soát state/cache riêng theo người dùng, tenant và quyền. Đăng xuất, thu hồi phiên hoặc đổi quyền là những sự kiện cần xử lý sâu hơn TTL: **không được dựa vào bản cache cũ như bằng chứng người dùng vẫn được phép truy cập**.

Nếu hệ thống đang dùng chung response cá nhân hóa sai cách, chỉ purge một key không đủ. Cần sửa chính sách lưu ở shared cache, rà soát cache key và xóa các bản đã lưu sai. Những response cá nhân hóa từ trước có thể còn ở các edge khác hoặc browser nên cần xác định phạm vi ảnh hưởng.

Với URL ký (*signed URL*), một response còn fresh ở edge không được bỏ qua các điều kiện xác thực/ủy quyền mà hệ thống yêu cầu tại thời điểm truy cập. Cần thiết kế việc kiểm tra chữ ký/hạn sử dụng cho cả cache hit theo cơ chế CDN hỗ trợ.

## 11. Chẩn đoán khi dữ liệu sau cập nhật vẫn cũ

Để xác định nguyên nhân, trước tiên **theo dõi một lần ghi đã thành công** rồi lần đọc tiếp theo. Ghi lại URI, status, response headers, thời điểm commit, request ID và phiên bản dữ liệu ở từng lớp.

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng hữu ích |
|---|---|---|
| PATCH trả `204` nhưng GET cùng URI từ browser vẫn hiển thị v3. | Browser cache không thấy mutation, service worker/client state giữ dữ liệu hoặc HTTP cache ở lớp khác vẫn fresh. | DevTools Network, nguồn response, service worker, `Age` và log CDN. |
| GET sau sửa có `Age: 120` và CDN báo HIT. | Shared cache chưa bị purge hoặc vẫn còn fresh. | Cache status theo CDN, `s-maxage`, key, vùng edge và trạng thái purge. |
| Origin nhận GET nhưng trả `ETag: "v3"` sau khi DB đã v4. | Cache ứng dụng/replica cũ hoặc logic validator sai. | Log lookup Redis, nguồn đọc, version dữ liệu và trace repository. |
| CDN đã purge nhưng vẫn thấy v3 được cache trở lại. | Purge chạy trước commit/đồng bộ hoặc có race giữa đọc và ghi cache. | Timeline sự kiện, thời điểm lưu cache, version ở origin. |
| Chi tiết v4 nhưng danh sách `/products?page=1` còn v3. | Chỉ invalidated target URI; danh sách dùng URL/cache key khác. | Danh sách cache key/tags và đường phụ thuộc nghiệp vụ. |
| Một số vùng thấy v4, vùng khác thấy v3. | CDN nhiều vùng hoặc propagation purge chưa hoàn tất. | Cache status, POP/region, thời gian purge và request ID. |
| Đổi header sang `no-store` vẫn có người thấy bản cũ. | Cache đã lưu từ trước còn tồn tại hoặc proxy có policy ghi đè. | Header của bản cache cũ, cấu hình edge và yêu cầu purge. |
| User A thấy dữ liệu của user B sau cập nhật. | Cache key/chính sách shared cache sai với dữ liệu cá nhân hóa. | `Cache-Control`, `Vary`, Cookie/Authorization và các key riêng tư. |

### Đọc request/response bằng công cụ

Ví dụ trên môi trường thử nghiệm do bạn kiểm soát:

```bash
# Đọc tài nguyên và xem header Cache-Control, Age, ETag.
curl -i 'https://staging.example.com/api/products/42'

# Sau khi thực hiện thao tác cập nhật hợp lệ, yêu cầu xác thực lại HTTP cache.
curl -i -H 'Cache-Control: no-cache' \
  'https://staging.example.com/api/products/42'

# Kiểm tra cơ chế conditional GET với validator đang quan sát được.
curl -i -H 'If-None-Match: "product-42-v3"' \
  'https://staging.example.com/api/products/42'
```

`curl` thông thường không có browser HTTP cache tự động qua nhiều lần gọi. Nếu vẫn nhận response cũ hoặc `Age`, cần xem CDN/proxy/origin. `Cache-Control: no-cache` trên request yêu cầu HTTP cache xác thực lại trước khi dùng bản lưu; **không trực tiếp xóa Redis**, không thay cho purge CDN và không chứng minh dữ liệu đã được commit vào database.

Đừng dùng lệnh PATCH/DELETE thử nghiệm trên dữ liệu production chỉ để kiểm tra caching. Có thể dùng test record ở staging và đối chiếu version trong database, app cache, CDN, browser.

### Các câu hỏi trong một lần điều tra

1. Mutation thật sự thành công chưa? Status gì, transaction đã commit chưa, có cập nhật vào đúng bản ghi/tenant không?
2. Cache nào có thể trả GET hiện tại: browser, service worker, CDN, proxy hay app cache?
3. Cache đó đã **nhìn thấy** request/response của phương thức thay đổi dữ liệu chưa, hay mutation đi đường khác?
4. Target URI mutation là gì? Những URI danh sách/tìm kiếm khác có liên quan nhưng không được tự invalidated không?
5. Response cũ còn fresh theo `Cache-Control`/`Age` không? Có `ETag`/`Last-Modified` và revalidation đúng không?
6. Nếu đã purge, phạm vi, cache key, query variants, tags, vùng CDN và thời gian hoàn thành có khớp không?
7. Origin tạo response từ dữ liệu mới hay từ app cache/replica cũ? Có race khiến bản cũ bị nạp lại không?
8. Sau khi sửa, đã kiểm tra cả người dùng/tab/vùng edge khác nhau chưa?

## 12. Ba bài tập tổng hợp

### Bài 1 — DELETE thành công, danh sách vẫn hiển thị mục đã xóa

Client gửi `DELETE /api/tasks/7` và nhận `204 No Content`. Ngay sau đó, `GET /api/tasks` trả danh sách vẫn có task 7. Có phải HTTP cache hoạt động sai?

**Phân tích:** Không thể kết luận như vậy. Quy tắc invalidation chuẩn liên quan đến target URI `/api/tasks/7`, **không mặc nhiên bao gồm `/api/tasks`**. Cache danh sách có thể vẫn fresh theo TTL và chưa thấy tín hiệu purge. Cần invalidation danh sách phía client, chiến lược TTL/revalidation hoặc purge CDN theo URL/tag liên quan. Nếu origin vẫn trả task 7, kiểm tra cả app cache và transaction.

### Bài 2 — PUT trả lỗi, bản cache có cần invalidated không?

Client gửi `PUT /api/products/42` với `If-Match: "v2"` nhưng bản hiện tại là v3. Server trả `412 Precondition Failed`.

**Phân tích:** `412` là status lỗi do tiền điều kiện không đạt, không phải tín hiệu cập nhật thành công để kích hoạt invalidation chuẩn cho phương thức không an toàn. Client cần tải version mới rồi quyết định có thử lại hay không. Không nên tự suy đoán database đã cập nhật từ việc request PUT từng được gửi.

### Bài 3 — Cập nhật đã xong, CDN trả 304 và UI vẫn cũ

Browser gửi `If-None-Match: "v3"`; CDN phải xác thực lại với origin. Origin vẫn có app cache v3 dù database v4 nên trả `304`. Browser giữ body v3.

**Phân tích:** Revalidation HTTP có thể hoàn toàn hợp lệ theo validator origin trả, nhưng validator đó được tính từ **nguồn dữ liệu stale**. Cần sửa cập nhật/invalidation app cache và quy trình tạo ETag trước khi chỉ tăng tần suất revalidation. Việc dùng `Cache-Control: no-cache` liên tục không giúp nếu origin cứ cho biết v3 vẫn là bản hiện tại.

## 13. Nguyên tắc thiết kế đáng ghi nhớ

| Yêu cầu | Cách thiết kế ưu tiên xem xét |
|---|---|
| Ảnh/CSS/JS bất biến theo phiên bản | URL có content hash/version và HTTP cache lâu; khi nội dung đổi, phát URL mới. |
| Danh mục công khai chấp nhận chậm vài phút | HTTP TTL hợp lý, revalidation, app cache TTL; purge chọn lọc khi cần. |
| Trang sản phẩm cần thấy chỉnh sửa gần như ngay | Mutation sau commit + invalidation app cache + purge/tag CDN + frontend refetch; đo propagation và race. |
| API thay đổi một tài nguyên nhưng ảnh hưởng nhiều danh sách | Mô hình hóa quan hệ phụ thuộc, dùng tag/keys hoặc TTL cho từng response liên quan. |
| Dữ liệu tài khoản nhạy cảm | Tránh shared cache; `private`/`no-store` đúng mục đích, phân quyền và invalidation phiên ở mọi lớp cần thiết. |
| Dữ liệu dùng để quyết định giao dịch | Không tin response/cache cũ làm nguồn xác nhận cuối; kiểm soát consistency tại backend và database. |

Với mỗi thao tác POST/PUT/PATCH/DELETE, hãy truy vết **target URI**, **những URL phụ thuộc**, **cache nào thấy response thành công**, **cache nào cần purge riêng**, **nguồn dữ liệu nào được đọc khi làm mới** và **bao lâu người dùng phải thấy thay đổi**. Khi tách những trách nhiệm này, hệ thống có thể vừa tận dụng cache HTTP, vừa tránh phục vụ dữ liệu cũ hoặc sai quyền truy cập sau khi cập nhật.
