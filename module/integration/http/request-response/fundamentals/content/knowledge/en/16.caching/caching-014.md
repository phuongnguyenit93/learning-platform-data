# Tham số query, cookie và chính sách lưu đệm của hệ thống trung gian

Khi client gửi `GET /products?category=book&page=2`, trình duyệt có thể lấy một bản response đã lưu, hoặc gửi request qua proxy/CDN trước khi tới origin server. Nếu cùng URL được yêu cầu bởi hai người dùng, hệ thống trung gian có thể **dùng lại một response** để giảm độ trễ và tải backend. Điều đó chỉ đúng khi response thực sự tương đương cho cả hai request.

Hai nguồn gây nhầm lẫn thường gặp:

- **Query string** chứa các tham số tạo ra nội dung khác nhau, nhưng cũng có tham số chỉ dùng để theo dõi chiến dịch. Bỏ qua nhầm tham số có ý nghĩa trong khóa cache (*cache key*) có thể trả sai dữ liệu; giữ mọi tham số không quan trọng làm giảm tỷ lệ cache hit.
- **Cookie** có thể chỉ chứa cài đặt ít ảnh hưởng, nhưng cũng có thể nhận diện phiên đăng nhập, giỏ hàng, loại giá hoặc tenant. Nếu CDN dùng chung response phụ thuộc cookie mà không phân biệt người dùng, hậu quả có thể là **lộ dữ liệu cá nhân**.

Bài học này nằm trong chủ đề **Bộ nhớ đệm** của hành trình HTTP request–response. Mục tiêu là đọc đúng URL, request header và response header, hiểu cache nào được phép lưu, cách hệ thống trung gian chọn response để tái sử dụng, và tự chẩn đoán các lỗi về tính mới, tính đúng và quyền riêng tư.

## 1. Ba quyết định độc lập của một HTTP cache

Khi một request đi qua proxy hoặc CDN, hệ thống trung gian thường phải giải quyết ba quyết định khác nhau:

1. **Có được lưu response không?** Dựa trên ngữ nghĩa HTTP, method, status, header như `Cache-Control`, và chính sách thực thi của hệ thống trung gian.
2. **Response đã lưu ứng với request nào?** Dựa vào cache key: thông thường gồm method và target URI; với các biến thể nội dung có thể thêm chiều chọn lọc do `Vary` và chính sách CDN quy định.
3. **Response đã lưu có còn dùng được không?** Dựa vào độ mới (*freshness*), `Age`, `max-age`, `s-maxage` hoặc cơ chế xác thực lại bằng `ETag`/`Last-Modified`.

```mermaid
flowchart TD
    A["Client GET /products?category=book&page=2<br/>Cookie: session=..."] --> B["Browser HTTP cache"]
    B -->|"Không dùng được bản lưu"| C["Proxy / CDN"]
    C --> D{"Có được dùng<br/>bản response đã lưu?"}
    D -->|"Cache hit, còn fresh"| E["Trả response từ CDN"]
    D -->|"Miss / cần xác thực lại"| F["Origin application"]
    F --> G["Đọc dữ liệu, tạo HTTP response"]
    G --> C
    E --> B
    C --> B
    B --> H["Client nhận response"]
```

Một **cache hit** ở CDN không bảo đảm dữ liệu đúng. Nếu khóa không phân biệt một tham số ảnh hưởng tới body, hoặc response của tài khoản A bị xem như public, cache có thể trả nhanh nhưng trả **sai**.

Ngược lại, một cache miss không phải lỗi: với dữ liệu riêng tư hoặc dữ liệu thay đổi nhanh, cố ý không cache ở shared cache là quyết định đúng.

## 2. Query string tham gia nhận diện tài nguyên như thế nào?

URI đích bao gồm phần đường dẫn và phần query sau dấu `?`. Theo ngữ nghĩa HTTP caching, cache key thông thường dựa vào **request method và target URI**; query là một phần của URI. Các hệ thống CDN có thể cung cấp cấu hình chuẩn hóa hoặc chọn tham số để xây cache key riêng, vì thế hành vi thực tế phải được kiểm tra.

Ví dụ:

```http
GET /products?category=book&page=1 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

và

```http
GET /products?category=book&page=2 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Đây là hai target URI khác nhau. Nếu `page` quyết định danh sách sản phẩm, phải giữ `page` trong logic phân biệt nội dung. Một response `page=1` không thể thay cho `page=2`.

### Phân loại tham số theo tác động lên response

| Tham số minh họa | Có thể làm thay đổi response? | Ý nghĩa với cache key |
|---|---|---|
| `category=book` | Có: lọc danh mục. | Phải phân biệt theo giá trị nếu response phụ thuộc nó. |
| `page=2`, `limit=20` | Có: phân trang. | Phải phân biệt; kiểm soát giá trị tối đa để tránh tạo vô số biến thể. |
| `sort=price_asc` | Có: đổi thứ tự. | Phải phân biệt nếu server áp dụng sort. |
| `lang=vi`, `currency=VND` | Có: bản dịch và tiền tệ. | Phải phân biệt hoặc đưa các chiều này vào URL/path theo thiết kế. |
| `utm_source=email` | Thường chỉ phục vụ đo lường. | *Có thể* bỏ khỏi khóa nếu chắc chắn không ảnh hưởng status, body và header quan trọng. |
| `ref=partnerA` | Có thể chỉ đo lường, nhưng cũng có thể đổi hoa hồng hoặc nội dung. | Không tự giả định có thể bỏ; phải kiểm tra nghiệp vụ. |
| `coupon=SAVE20` | Có thể ảnh hưởng giá hoặc quyền được hưởng ưu đãi. | Không được bỏ nếu response phụ thuộc coupon; cân nhắc không shared-cache nội dung riêng. |
| `token=...`, `signature=...` | Có thể là thông tin quyền truy cập hoặc URL có ký. | Cần thiết kế giới hạn quyền và chính sách cache riêng, tránh rò rỉ qua logs/cache. |

Không có quy tắc phổ quát rằng “mọi query phải cache” hoặc “có query thì không được cache”. HTTP caching hiện đại **không mặc nhiên cấm lưu response chỉ vì URL có dấu `?`**.

### Những URL trông giống nhau chưa chắc tương đương

Xét:

```text
/products?page=1&sort=price
/products?sort=price&page=1
/products?page=01&sort=price
/products?page=1&page=2
/products?page=1&sort=Price
/products?page=1&sort=price&utm_source=mail
```

Ở tầng ứng dụng, hai dòng đầu *có thể* được xử lý giống nhau nếu parser xem thứ tự tham số là không quan trọng. Tuy nhiên, thứ tự query, viết hoa, tham số trùng lặp, giá trị rỗng, dấu mã hóa phần trăm và quy tắc giải mã đều có thể ảnh hưởng cách server diễn giải URL.

**Không được chuẩn hóa hay loại tham số theo trực giác.** Việc sắp xếp query, xóa dấu phân cách dư, quy đổi `01` thành `1` hoặc chọn giá trị đầu/cuối khi tham số bị lặp chỉ an toàn khi origin và cache **diễn giải giống hệt nhau**.

Đặc biệt nguy hiểm là trường hợp CDN chọn `page` đầu tiên làm cache key trong khi ứng dụng chọn `page` cuối cùng để tạo nội dung. Kẻ tấn công có thể tạo một response khác với ý nghĩa mà cache gắn cho URL.

### Chuẩn hóa query có kiểm soát

Một chiến lược ổn định cho API danh mục công khai có thể là:

1. Định nghĩa rõ tập tham số có ảnh hưởng đến dữ liệu: `category`, `page`, `sort`, `lang`.
2. Chuẩn hóa giá trị theo một quy tắc **thống nhất tại CDN và origin**: ví dụ `page` là số nguyên dương, `sort` chỉ nhận các giá trị trong danh sách cho phép.
3. Loại khỏi cache key những tham số đo lường đã được xác minh là không làm thay đổi nội dung, status hoặc chính sách response.
4. Bảo đảm query bị thiếu, giá trị không hợp lệ và tham số trùng lặp được xử lý giống nhau ở các tầng.
5. Thử các giá trị biên và đối chiếu response thật trước khi áp dụng trên CDN.

Ví dụ cấu hình **minh họa**, không phải cú pháp riêng của một CDN:

```text
Route: GET /products
Eligible for shared cache: response công khai hợp lệ
Cache key:
  scheme + host + path
  + category (sau chuẩn hóa)
  + page     (sau chuẩn hóa)
  + sort     (sau chuẩn hóa)
  + lang     (sau chuẩn hóa)
Ignored for key:
  utm_source, utm_medium
Bypass cache:
  authorization hoặc nội dung cá nhân hóa
```

Đừng bỏ `utm_source` nếu origin thực sự thay banner, redirect, `Set-Cookie` hoặc header dựa vào nó; trong trường hợp đó hai response không còn chắc chắn tương đương.

## 3. Cookie ảnh hưởng đến nội dung và cache key ra sao?

HTTP cookie được server cấp qua `Set-Cookie` và gửi lại qua header `Cookie` khi các điều kiện trình duyệt thỏa mãn. Ví dụ:

```http
GET /home HTTP/1.1
Host: shop.example.com
Cookie: session=s_alice; locale=vi; experiment=B
```

Response của `GET /home` có thể phụ thuộc:

- `session`: hiển thị tên, giỏ hàng hoặc trạng thái đăng nhập của Alice.
- `locale`: đổi ngôn ngữ của giao diện.
- `experiment`: chọn biến thể A/B.
- Các cookie đo lường: có thể không thay đổi HTML trả về.

Nếu CDN dùng chung một response `/home` cho Alice và Bob trong khi body có tên hoặc thông tin của Alice, đó là lỗi thiết kế cache **nghiêm trọng**.

### Điều quan trọng về header Cookie và Set-Cookie

- **Có header `Cookie` trong request không tự động cấm HTTP cache lưu hoặc tái sử dụng response.** Quyết định còn phụ thuộc header response và chính sách cache.
- **Có `Set-Cookie` trong response không tự động biến response thành không được cache theo ngữ nghĩa HTTP.** Nhiều CDN có hành vi mặc định/thiết lập riêng với `Set-Cookie`, nhưng không nên dựa vào một giả định chung.
- `HttpOnly` và `Secure` giúp bảo vệ cookie theo mục đích của chúng, **không thay thế chính sách chống shared-cache dữ liệu cá nhân**.
- `SameSite` quyết định một số điều kiện trình duyệt gửi cookie khi tương tác liên site; nó **không quyết định** CDN có lưu response hay không.
- Cookie là một cách truyền trạng thái; response còn có thể cá nhân hóa bởi `Authorization`, query, host, header tùy biến hoặc thông tin suy ra từ request.

### Bốn chính sách thực tế đối với cookie

| Mẫu xử lý | Khi có thể dùng | Rủi ro/cần kiểm tra |
|---|---|---|
| **Bypass shared cache khi có cookie xác thực** | Trang cá nhân, giỏ hàng, API profile. | Đúng tên cookie phiên; đừng để một cookie lạ tự động thay đổi chính sách mà không hiểu lưu lượng. |
| **Cache nội dung công khai, bỏ qua cookie không liên quan** | CSS, ảnh, trang danh mục không phụ thuộc phiên. | Origin phải thật sự trả nội dung giống nhau bất kể cookie bị bỏ qua; không vô tình lưu `Set-Cookie` của người dùng. |
| **Tạo biến thể theo một cookie không nhạy cảm** | Giao diện theo ngôn ngữ `locale` hoặc thử nghiệm A/B công khai. | Key chỉ gồm giá trị hợp lệ; phải giới hạn cardinality và không chứa thông tin nhận diện cá nhân. |
| **Vary theo toàn bộ Cookie** | Chỉ trong trường hợp kiểm soát rất chặt và có lý do cụ thể. | Cookie thay đổi thường xuyên, dễ nổ số lượng biến thể, giảm cache hit; không phải bảo đảm an toàn cho nội dung cá nhân. |

Có thể gặp:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=60
Vary: Cookie
Content-Type: text/html
```

`Vary: Cookie` yêu cầu HTTP cache khi chọn response phải xem xét header `Cookie` của request phù hợp. Tuy vậy, **không nên xem đây là giải pháp thay thế `private` hoặc `no-store`** cho dữ liệu tài khoản. Cấu hình CDN có thể bỏ qua hoặc xử lý `Vary` theo cách riêng, còn toàn bộ chuỗi Cookie có thể tạo ra rất nhiều khóa vô ích. Với response riêng tư, ngăn shared cache lưu ngay từ đầu thường rõ ràng và an toàn hơn.

Nếu trang danh mục chỉ đổi ngôn ngữ, có thể chuẩn hóa về query `lang=vi` hoặc một header có `Vary: Accept-Language`; luôn khớp với cách origin thực sự chọn ngôn ngữ. Không tự đưa mọi cookie vào khóa khi một biến thể nhỏ và hữu hạn là đủ.

## 4. Chính sách lưu đệm ở hệ thống trung gian

Cần phân biệt **trình duyệt** (private HTTP cache) với **CDN/proxy** (shared HTTP cache). Một chỉ dẫn có thể cho phép lưu ở trình duyệt nhưng cấm lưu tại CDN.

| Response header | Ý nghĩa với HTTP cache | Khuyến nghị thường gặp |
|---|---|---|
| `Cache-Control: public, max-age=60` | Cho phép cache phù hợp lưu response công khai và xem là fresh trong 60 giây. | Dữ liệu công khai, nội dung không phụ thuộc tài khoản. |
| `Cache-Control: public, max-age=30, s-maxage=120` | Shared cache áp dụng thời hạn 120 giây theo `s-maxage`; private cache áp dụng `max-age=30`. | Khi CDN nên cache lâu hơn trình duyệt. |
| `Cache-Control: private` | Shared cache không được lưu; private cache có thể lưu nếu không bị giới hạn thêm. | Response thuộc người dùng nhưng được phép cache trong trình duyệt. |
| `Cache-Control: no-store` | Cache tuân thủ chuẩn không lưu request/response để tái sử dụng. | Login, dữ liệu tài khoản hoặc phản hồi nhạy cảm. |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải xác thực lại trước khi sử dụng response đã lưu. | Khi cần kiểm tra phiên bản tại origin; khác `no-store`. |
| `Cache-Control: must-revalidate` | Cache không được tùy tiện tái sử dụng response stale nếu chưa xác thực lại theo yêu cầu của chỉ dẫn. | Khi freshness đã hết và cần bảo đảm xử lý stale nghiêm ngặt. |
| `Vary: Accept-Language` | Phân biệt các response theo request header `Accept-Language`. | Response thực sự có biến thể theo ngôn ngữ. |
| `ETag: "v7"` | Validator cho revalidation; client/cache có thể gửi `If-None-Match`. | Tài nguyên có phiên bản biểu diễn xác định được. |

**Ba lớp cấu hình phải được đối chiếu:** header mà origin gửi, chính sách CDN dùng để quyết định cache/bypass/key, và header cuối cùng client nhìn thấy. Một quy tắc cache ở edge có thể được cấu hình khác với kỳ vọng từ response gốc; cần biết chính xác CDN có tuân theo hay ghi đè chính sách nào.

### Ví dụ response public và response private

Danh mục công khai:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-book-page2-v18"

{"category":"book","page":2,"items":[{"id":42,"name":"HTTP Fundamentals"}]}
```

Dữ liệu của tài khoản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"alice","orders":[{"id":"o-183"}]}
```

Nếu endpoint `/account` phụ thuộc cookie phiên, **không cấu hình edge cache công khai theo URL `/account`**. Chỉ đưa `session` vào cache key vẫn là giải pháp yếu vì có thể vô tình biến thông tin phiên thành phần của key/log, khó thu hồi và gây rò rỉ nếu có sai lệch giữa edge và origin.

Với request mang `Authorization`, shared cache còn chịu các hạn chế riêng theo HTTP caching; các chỉ dẫn cho phép rõ ràng như `public` hoặc `s-maxage` có thể thay đổi điều kiện. Đối với dữ liệu cá nhân, nên đặt chính sách không shared-cache một cách chủ động, không trông chờ sự hiện diện của một header xác thực.

### Khi header ở origin và policy ở CDN xung đột

Ví dụ origin trả `Cache-Control: private` cho `/account` nhưng có cấu hình ở CDN buộc lưu mọi response `200` theo path `/api/*`. Phải xem đây là một **rủi ro cấu hình** cần kiểm chứng và sửa: policy ở edge có thể đi ngược mục tiêu quyền riêng tư.

Ngược lại, origin trả `Cache-Control: public, max-age=3600` cho sản phẩm nhưng CDN đặt bypass khi gặp bất kỳ cookie nào. User đã đăng nhập có thể làm tỷ lệ cache hit giảm dù JSON của sản phẩm hoàn toàn công khai. Cần đo hit/miss và xác định liệu cookie đó thật sự ảnh hưởng response trước khi tinh chỉnh.

## 5. Cache key khác với điều kiện được phép cache

Một quy tắc thường gặp ở CDN là:

```text
IF method == GET
AND path starts_with "/products"
THEN cache by URL, ignore all query parameters
```

Quy tắc trên **sai** nếu `/products?page=1` và `/products?page=2` trả dữ liệu khác nhau. Dù response hợp lệ để cache, cache key đã gộp hai tài nguyên thành một.

Một sai lầm khác:

```text
IF path == "/dashboard"
THEN cache response by full URL, TTL = 10 min
```

Ngay cả khi khóa có đầy đủ query, nội dung `/dashboard` phụ thuộc session cookie của từng người. Khi đó **điều kiện được phép dùng chung** đã sai. Hai kiểu lỗi này có cách sửa khác nhau:

- **Sai khóa:** giữ những chiều đầu vào quyết định response hoặc tách resource; chuẩn hóa đồng nhất với origin.
- **Sai phạm vi lưu:** cấm shared cache đối với response riêng tư; dùng `private`/`no-store` và cấu hình bypass an toàn ở CDN.

### Ví dụ: cùng URL, cookie khác nhau

Giả sử:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=alice
```

Origin trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Cache-Control: private

<h1>Xin chào Alice</h1>
```

Một shared HTTP cache tuân thủ `private` không được lưu response này. Nếu edge bỏ qua chỉ dẫn và lưu theo `GET https://app.example.com/dashboard`, request của Bob có thể nhận nội dung của Alice. Không phải cứ thêm `Vary: Cookie` là hệ thống trở nên an toàn; phải sửa chính sách lưu đệm sai ngay tại edge.

### Ví dụ: chỉ một phần query ảnh hưởng nội dung

```text
Request A: /products?category=book&page=2&utm_source=email
Request B: /products?category=book&page=2&utm_source=social
```

Hai request **có thể** dùng chung response nếu origin không trả nội dung hay header khác theo `utm_source`. Ngược lại:

```text
Request C: /products?category=book&page=1
Request D: /products?category=book&page=2
```

Thông thường không thể dùng chung response nếu `page` phân trang. Cache key chọn lọc có thể cải thiện tỷ lệ hit, nhưng phải được kiểm chứng với các request thực.

## 6. Cache poisoning và rò dữ liệu từ các đầu vào bị bỏ quên

**Cache poisoning** xảy ra khi bên ngoài tác động vào một đầu vào mà origin dùng để tạo response, nhưng cache lại **không đưa đầu vào đó vào điều kiện phân biệt response**. Một response bị thay đổi theo cách không mong muốn có thể được lưu và đưa cho các người dùng sau.

Một số tình huống cần phòng tránh:

1. **Bỏ qua query có ý nghĩa:** CDN bỏ `lang` nhưng origin trả HTML tiếng Việt/tiếng Anh tùy `lang`.
2. **Bỏ qua header thay đổi nội dung:** origin dựng link tuyệt đối theo header từ client, còn CDN không phân biệt hoặc kiểm soát đầu vào đó.
3. **Khác cách phân tích query:** CDN dùng giá trị tham số đầu tiên, origin dùng giá trị cuối; request có tham số trùng lặp tạo sai lệch giữa key và body.
4. **Bỏ qua tenant hoặc session:** cùng `/reports` nhưng dữ liệu thuộc tổ chức/người dùng khác nhau.
5. **Gộp các phương thức hoặc host không tương đương:** cache key tùy biến không phân biệt đúng host/scheme hoặc method theo yêu cầu.

Không phải mọi lỗi cache key đều bị khai thác, nhưng các ví dụ này cho thấy cache key là **ranh giới đúng/sai và bảo mật** chứ không chỉ là mẹo tối ưu hiệu năng.

**Biện pháp kỹ thuật:**

- Xây cache key từ các đầu vào thực sự quyết định biểu diễn, với parser/canonicalization tương thích giữa edge và origin.
- Không cache shared response cá nhân hoặc có ràng buộc quyền truy cập; kiểm soát cookie, `Authorization`, tenant và session.
- Kiểm tra chính sách origin có trả response khác nhau theo header không nằm trong key; cân nhắc `Vary` đúng với biến thể.
- Không phản chiếu tùy ý input người dùng vào header/body được shared cache; xác thực host, query, redirect target và các giá trị động.
- Với endpoint bị thay đổi chính sách, purge những bản cache có thể đã được lưu theo khóa sai.
- Viết kiểm thử tích hợp theo cặp request chỉ khác một tham số/cookie và xác minh trường hợp phải giống hoặc khác nhau.

**Lưu ý:** kỹ thuật *cache deception* cũng có thể khiến response riêng tư bị lưu khi đường dẫn được hiểu khác nhau giữa origin và CDN (ví dụ một URL trông như file tĩnh nhưng route động trả dữ liệu cá nhân). Không chỉ query và cookie, sự nhất quán về định tuyến/path và phân loại nội dung cũng quan trọng.

## 7. CORS, Vary và response nhiều biến thể ở CDN

Một API có thể trả `Access-Control-Allow-Origin` tùy theo request `Origin`:

```http
GET /public-data?lang=vi HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"message":"Xin chào"}
```

`Vary: Origin` bảo cache rằng response header thay đổi theo origin của request. Nếu CDN bỏ qua `Origin` trong khóa khi response header cần biến thể, có thể trả sai `Access-Control-Allow-Origin` cho site khác. Đây là ví dụ **header cũng là một phần của response phải cache đúng**, kể cả khi body giống nhau.

Nhưng `Vary: Origin` **không bảo vệ dữ liệu riêng theo Cookie**. Với credentialed cross-origin response, `Access-Control-Allow-Origin: *` không cho JavaScript đọc nội dung cùng credentials; server phải cấu hình origin và credentials phù hợp. CORS quản lý việc JavaScript được đọc response, **không thay thế quyết định cache được phép dùng chung**.

Tương tự, `Vary: Accept-Language` có ích cho body theo ngôn ngữ, còn `Vary: Accept-Encoding` có thể dùng cho các biểu diễn nén. Hãy khai báo đúng chiều biến thể và tránh `Vary` không cần thiết khiến cache phân mảnh.

## 8. URL có token, signed URL và query nhạy cảm

Một số ứng dụng đặt quyền truy cập vào URL:

```text
/download/report.pdf?token=opaque-token
/media/image.jpg?expires=...&signature=...
/callback?code=one-time-code
```

Vấn đề không chỉ là cache key. Query string có thể xuất hiện trong lịch sử, log proxy, công cụ quan sát, bản ghi CDN hoặc nơi URL bị chia sẻ. Không nên đặt session token dài hạn hoặc thông tin cá nhân nhạy cảm vào URL nếu có cách thiết kế khác phù hợp hơn.

Với **signed URL**, CDN thường cần xác thực chữ ký và thời hạn theo quy trình được hỗ trợ, bảo đảm phạm vi truy cập trước khi phục vụ nội dung được cache. Nếu cache key bỏ qua `signature` hoặc `expires`, việc an toàn phụ thuộc rất lớn vào **kiểm tra quyền truy cập độc lập trước mỗi cache hit**; không được mặc định rằng cache tự xác minh quyền truy cập.

Với nội dung thực sự riêng tư như sao kê hoặc báo cáo tài khoản, ưu tiên phản hồi `Cache-Control: private` hoặc `no-store` tùy nhu cầu và yêu cầu bảo mật; tránh cache tại shared edge trừ khi có cơ chế phân quyền đã được thiết kế và kiểm chứng. Sau khi token hết hạn hoặc bị thu hồi, bản lưu còn fresh có thể trở thành điểm yếu nếu hệ thống trung gian không thực hiện kiểm tra quyền truy cập đúng thời điểm.

## 9. Đọc trace request–response qua CDN

Hãy tưởng tượng ba request đến một API danh mục công khai:

```text
T0  Alice  GET /products?category=book&page=1&utm_source=email
    CDN: MISS -> Origin trả 200; public, s-maxage=120
    CDN lưu theo key: /products?category=book&page=1

T1  Bob    GET /products?category=book&page=1&utm_source=social
    CDN: HIT -> dùng bản đã lưu nếu utm_source không ảnh hưởng response

T2  Carol  GET /products?category=book&page=2
    CDN: MISS -> cần response khác nếu page quyết định nội dung
```

Nếu request T2 lại là HIT vào bản `page=1`, phải kiểm tra ngay **cache key**. Nếu T1 nhận banner khuyến mãi riêng cho nguồn `email`, phải xem lại giả định `utm_source` không ảnh hưởng response.

Một trace khác, có cookie phiên:

```text
T0  Alice  GET /account
    Cookie: session=alice
    Origin: 200; Cache-Control: no-store

T1  Bob    GET /account
    Cookie: session=bob
    Shared CDN không được trả body của Alice từ cache
```

Ở trace thứ hai, mục tiêu không phải tăng hit rate; mục tiêu là **không lưu và không chia sẻ response nhạy cảm**.

### Những dấu hiệu nên tìm trong Network và log

| Dấu hiệu | Cách hiểu thận trọng |
|---|---|
| `Age: 47` | Cache báo tuổi ước tính của response theo giây; hữu ích để đánh giá bản lưu đã tồn tại bao lâu. |
| `Cache-Status` | Header theo chuẩn để ghi nhận trạng thái cache khi hệ thống hỗ trợ; xem chi tiết từng thành phần. |
| `X-Cache: HIT`, `CF-Cache-Status` hoặc header riêng | Header phụ thuộc nhà cung cấp; cần đối chiếu tài liệu của CDN đang dùng. |
| `Cache-Control`, `Vary` | Cho biết ý định caching/biến thể của response; cần kiểm tra thêm policy thực tế ở CDN. |
| `Set-Cookie` | Cho biết response có thể tác động cookie; không tự suy ra response đã hoặc chưa được cache. |
| `304 Not Modified` | Response phục vụ revalidation; không chứa body tài nguyên mới. |
| Không có log ở origin | Có thể do HTTP cache hit ở CDN hoặc vấn đề đo đạc/định tuyến; cần đối chiếu cùng request ID và thời gian. |

Dùng `curl` để kiểm tra:

```bash
# Kiểm tra response công khai và header cache.
curl -i 'https://shop.example.com/products?category=book&page=1'

# Đổi tham số có ảnh hưởng đến nội dung.
curl -i 'https://shop.example.com/products?category=book&page=2'

# Đổi tham số được cho là chỉ dùng đo lường.
curl -i 'https://shop.example.com/products?category=book&page=1&utm_source=email'

# Gửi cookie để kiểm tra việc edge có phân biệt response hay không.
curl -i -H 'Cookie: locale=vi' \
  'https://shop.example.com/products?category=book&page=1'

# Yêu cầu các HTTP cache xác thực lại trước khi dùng bản lưu.
curl -i -H 'Cache-Control: no-cache' \
  'https://shop.example.com/products?category=book&page=1'
```

`curl` mặc định không vận hành một browser HTTP cache giữa các lệnh. Tuy nhiên, request có thể đi qua **CDN**, nên vẫn có thể thấy response từ cache hoặc header `Age`. Request `Cache-Control: no-cache` không ép cache trong mã ứng dụng/Redis làm mới và không thay thế việc kiểm tra cache policy trên CDN.

Đối với endpoint nhạy cảm, không dán cookie phiên thật hoặc signed URL vào ví dụ, log hay công cụ chia sẻ công khai.

## 10. Quy trình thiết kế và kiểm thử chính sách ở CDN

Trước khi bật shared cache cho một route, có thể kiểm tra theo thứ tự:

1. **Mô tả response.** Phụ thuộc những tham số URL, header, cookie, tenant và trạng thái nào? Có nội dung riêng cho người dùng không?
2. **Quyết định quyền lưu.** Response dùng chung mới phù hợp với shared cache. Nội dung xác thực/cá nhân hóa cần `private`/`no-store` hoặc thiết kế chuyên biệt đã kiểm chứng.
3. **Thiết kế cache key.** Giữ mọi chiều làm thay đổi response; chuẩn hóa query nhất quán; chỉ bỏ qua tham số được chứng minh không liên quan; tránh cardinality quá lớn.
4. **Chọn TTL và revalidation.** Đặt `max-age`, `s-maxage`, `ETag`/`Last-Modified` khi phù hợp; mô tả cách purge/invalidation nếu dữ liệu đổi trước TTL.
5. **Đối chiếu header và policy tại edge.** Kiểm tra CDN xử lý `Cookie`, `Set-Cookie`, `Authorization`, `Vary` và các chỉ dẫn cache như thế nào.
6. **Kiểm thử cặp request.** So sánh nhiều người dùng, hai page, hai locale, có/không cookie, token hợp lệ/hết hạn, tham số trùng lặp, query đổi thứ tự.
7. **Quan sát sau triển khai.** Đo hit rate, `Age`, tỷ lệ stale, sai khác nội dung theo biến thể, request về origin và khả năng purge đúng phạm vi.

### Ma trận kiểm thử minh họa

| A và B khác nhau ở… | Kỳ vọng nếu endpoint thiết kế như mô tả | Điều cần xác minh |
|---|---|---|
| `utm_source` trên trang danh mục **không thay nội dung** | Có thể chung response. | Status, header và body thực sự tương đương; không bị `Set-Cookie` ngoài ý muốn. |
| `page=1` và `page=2` | Không dùng chung nếu danh sách khác. | Cache key có page và cache hit trả đúng dữ liệu. |
| `lang=vi` và `lang=en` | Không dùng nhầm biến thể. | Query/header variant, `Vary` và chính sách edge nhất quán. |
| Cookie phiên Alice và Bob trên `/account` | Không shared-cache. | Header `private`/`no-store` và không có bản dùng chung ở CDN. |
| Cookie đo lường trên asset tĩnh công khai | Có thể dùng chung response. | Origin không đổi asset, header nhạy cảm hoặc cookie theo request. |
| `token` hợp lệ và đã hết hạn trên URL có ký | Truy cập phải theo chính sách quyền hiện hành. | Kiểm tra chữ ký/thời hạn cả khi CDN hit. |
| Query có tham số trùng lặp | Không được xuất hiện khác biệt giữa CDN và origin. | Parser và normalization thống nhất, hoặc từ chối input không hợp lệ. |

## 11. Bài tập suy luận từ thông điệp HTTP

**Bài 1 — Bỏ qua toàn bộ query.** CDN cache `GET /items` theo path, không đưa query vào key. Origin trả danh sách khác nhau cho `?page=1` và `?page=2`. Người dùng nhận sai trang dữ liệu. **Cách sửa:** phân biệt `page` trong cache key; sau đó purge các response đã lưu theo khóa cũ và kiểm thử request ở nhiều trang.

**Bài 2 — Bỏ qua cookie phiên.** CDN dùng chung `GET /profile` dù origin trả tên/tài khoản theo cookie. **Cách sửa:** đặt response `Cache-Control: no-store` (hoặc `private` khi private caching thực sự phù hợp), cấu hình edge không shared-cache route này và vô hiệu hóa bản đã lưu sai. Chỉ thêm `Vary: Cookie` không giải quyết triệt để rủi ro thiết kế.

**Bài 3 — Tối ưu tham số đo lường.** `/products?category=book&utm_campaign=A` và `utm_campaign=B` có cùng response vì origin chỉ dùng `category`. **Giải pháp:** có thể chuẩn hóa key bỏ `utm_campaign`, nếu đã kiểm tra response thật và mọi đường đi đều không phụ thuộc tham số đó.

**Bài 4 — Hai request khác header Origin.** API công khai trả `Access-Control-Allow-Origin` theo origin cho phép; CDN cache body giống nhau nhưng header CORS khác nhau. **Giải pháp:** dùng `Vary: Origin` hoặc cấu hình edge tương đương để phân biệt đúng response headers; đồng thời kiểm tra allowlist tại origin.

**Bài 5 — Thay đổi dữ liệu nhưng response vẫn cũ.** Origin đã cập nhật sản phẩm, Redis đã hết hạn, nhưng CDN còn response fresh theo `s-maxage=300`. **Giải pháp:** sửa chiến lược TTL/purge hoặc URL version phù hợp; xóa Redis không tự xóa response đã nằm trong CDN hay trình duyệt.

Một cách đọc đúng request–response khi có cache là đi theo chuỗi: **URL/query nói gì? Cookie/Authorization xác định ai và trạng thái nào? Response có được chia sẻ không? Cache key có đủ chiều biến thể không? Response còn fresh hay cần revalidation?** Trả lời riêng từng câu hỏi giúp cải thiện hiệu năng mà vẫn giữ đúng ngữ nghĩa HTTP và ranh giới dữ liệu người dùng.
