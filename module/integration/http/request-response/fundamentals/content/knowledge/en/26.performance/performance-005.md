# Bộ nhớ đệm, tái kiểm tra và giảm lượng nội dung truyền

Trong hành trình HTTP request–response, một yêu cầu nhanh không nhất thiết phải khiến máy chủ gửi lại toàn bộ dữ liệu. Nếu trình duyệt, ứng dụng hoặc một cache trung gian đã có bản biểu diễn của tài nguyên, HTTP có thể **tái sử dụng bản còn mới (fresh)**, **hỏi máy chủ xem bản cũ đã thay đổi chưa (revalidation)** hoặc **chỉ truyền những byte thật sự cần thiết**. Đây là ba cơ chế quan trọng giúp giảm độ trễ, băng thông và tải cho máy chủ mà vẫn giữ đúng ngữ nghĩa của dữ liệu.

Ví dụ, một ứng dụng tải tệp JavaScript 800 KB và gọi API danh mục 50 KB mỗi lần mở trang. Tệp JavaScript có tên chứa mã băm và không đổi giữa các lần phát hành có thể được dùng trực tiếp từ cache. Danh mục thay đổi theo thời gian thì có thể lưu ngắn hạn; khi hết hạn, client gửi điều kiện kiểm tra và chỉ nhận phản hồi **304 Not Modified** nếu dữ liệu chưa đổi. Ngay cả khi phải tải nội dung mới, nén phản hồi cũng làm giảm số byte truyền qua mạng.

## 1. Mục tiêu học tập và bức tranh tổng thể

Sau bài này, bạn có thể:

- Phân biệt cache ở trình duyệt, cache dùng chung (proxy/CDN) và máy chủ gốc; giải thích cache key, thời gian còn mới và lý do một phản hồi được hoặc không được tái sử dụng.
- Đọc các header **Cache-Control**, **Expires**, **Age**, **ETag**, **Last-Modified**, **If-None-Match**, **If-Modified-Since** và **Vary** trong một trao đổi HTTP.
- Phân biệt **cache hit**, **revalidation thành công (304)** và **tải lại nội dung (200)**.
- Chọn cách giảm dữ liệu truyền: cache, nén phần thân, yêu cầu một khoảng byte, hoặc thiết kế payload phù hợp.
- Phát hiện các lỗi thường gặp như cache nhầm dữ liệu riêng tư, dùng **no-cache** sai ý nghĩa, thiếu **Vary** hoặc nhầm **Content-Encoding** với **Transfer-Encoding**.

Một lượt đọc tài nguyên có thể đi qua nhiều tầng:

~~~text
Client (trình duyệt / ứng dụng)
  | 1. Có bản phù hợp và còn fresh? -> dùng ngay, không gọi mạng
  v
Cache trung gian (proxy / CDN)
  | 2. Có bản phù hợp và còn fresh? -> trả từ cache
  v
Origin server
     3. Trả 200 + nội dung, hoặc 304 nếu điều kiện xác nhận bản cũ còn đúng
~~~

Cache có thể giúp tránh hoàn toàn chuyến đi mạng. Nếu phải tái kiểm tra, nó vẫn có thể tiết kiệm phần lớn dung lượng phần thân; tuy nhiên, một yêu cầu mạng và thời gian chờ vẫn tồn tại.

## 2. HTTP cache lưu và dùng lại điều gì?

**Cache** lưu một phản hồi HTTP để phục vụ các yêu cầu tiếp theo khi điều kiện tái sử dụng được thỏa mãn. Một mục cache thường gồm trạng thái, các header liên quan, phần thân phản hồi và thông tin thời gian.

Có hai loại cần đặc biệt phân biệt:

| Loại cache | Ai sử dụng? | Ví dụ | Điều cần quan tâm |
|---|---|---|---|
| **Private cache** | Một người dùng hoặc một client | Cache của trình duyệt | Có thể lưu tài nguyên dành riêng cho client nếu chính sách cho phép. |
| **Shared cache** | Nhiều client | Reverse proxy, CDN, proxy của tổ chức | Phải ngăn việc dùng lại phản hồi chứa dữ liệu riêng của người dùng này cho người khác. |

**Cache key** tối thiểu gắn với URI đích và phương thức phù hợp; cache còn phải xét các trường được chỉ ra bởi **Vary** cùng những quy tắc chọn phản hồi. Vì thế, hai request tới cùng đường dẫn chưa chắc dùng chung một mục cache. Query string là một phần của URI: **/items?page=1** và **/items?page=2** không phải cùng tài nguyên đích.

Không phải mọi response đều được lưu tùy ý. Cache phải xét phương thức, mã trạng thái, các chỉ thị cache, quy tắc xác thực và khả năng tái sử dụng. **GET** là trường hợp điển hình; **HEAD** cũng có các quy tắc cache. Một số mã trạng thái như **200**, **301** và **404** có thể được cache khi đáp ứng quy tắc; không được suy ra rằng “chỉ 200 mới cache” hoặc “mọi GET đều cache”. Phản hồi từ request có **Authorization** bị hạn chế tái sử dụng trong shared cache, trừ các ngoại lệ do quy tắc HTTP cho phép. Phản hồi cá nhân nên có chính sách tường minh thay vì trông chờ cache tự nhận biết dữ liệu nhạy cảm.

### Fresh, stale và revalidation

- **Fresh**: mục cache vẫn trong thời gian được phép dùng lại; cache có thể trả nội dung mà không hỏi origin.
- **Stale**: thời gian fresh đã qua; thông thường cache phải tái kiểm tra hoặc lấy phản hồi mới, trừ khi có quy tắc cho phép phục vụ bản stale.
- **Revalidation**: cache đưa validator của bản đang lưu vào một request có điều kiện. Origin trả **304** nếu bản đó vẫn hợp lệ, hoặc trả phản hồi mới (thường là **200**) nếu đã thay đổi.

Một nội dung **stale** chưa chắc đã khác với nội dung mới nhất. “Stale” nói về **thời hạn tin cậy của cache**, còn “changed” nói về **trạng thái thực tế của tài nguyên**. Revalidation giúp xác định sự khác biệt đó.

## 3. Các header điều khiển cache

**Cache-Control** là cách chính để origin và client mô tả chính sách lưu/tái sử dụng. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
ETag: "style-7e4c"

/* nội dung CSS */
~~~

Các chỉ thị thường dùng:

| Chỉ thị | Ý nghĩa thực tế |
|---|---|
| **max-age=60** | Thời gian fresh tối đa là 60 giây, tính theo tuổi của phản hồi; không phải “60 giây kể từ mỗi lần được đọc lại từ cache”. |
| **s-maxage=300** | Trong shared cache, dùng thời gian fresh 300 giây, ghi đè **max-age** hoặc **Expires** cho cache đó. |
| **public** | Cho phép shared cache lưu phản hồi khi các điều kiện khác thỏa mãn; bản thân nó không bảo đảm cache hit. |
| **private** | Shared cache không được lưu phản hồi; private cache có thể lưu nếu không có chỉ thị khác cấm. |
| **no-store** | Cache không được lưu request/response thuộc phạm vi chỉ thị; phù hợp khi cần hạn chế lưu dữ liệu nhạy cảm. |
| **no-cache** | **Có thể lưu**, nhưng không được dùng lại mà chưa xác thực với origin. Tên gọi dễ gây nhầm với **no-store**. |
| **must-revalidate** | Khi mục đã stale, cache phải xác thực trước khi dùng lại theo quy tắc áp dụng; không được tùy tiện phục vụ bản stale. |
| **immutable** | Thông báo nội dung không đổi trong thời gian fresh, hữu ích cho URL chứa mã phiên bản hoặc mã băm. |
| **stale-while-revalidate=30** | Nếu cache hỗ trợ, có thể tạm trả nội dung stale trong cửa sổ cho phép trong khi tái kiểm tra. |
| **stale-if-error=60** | Nếu cache hỗ trợ, có thể tạm dùng bản stale trong giới hạn khi gặp lỗi tương ứng từ origin/đường truyền. |

Các mở rộng như **stale-while-revalidate** và **stale-if-error** phụ thuộc hỗ trợ của từng cache; không thể mặc định mọi client và CDN xử lý giống nhau.

Header **Expires** chỉ định thời điểm hết fresh theo ngày giờ HTTP, ví dụ:

~~~http
Date: Sun, 29 Nov 2026 10:00:00 GMT
Expires: Sun, 29 Nov 2026 10:05:00 GMT
~~~

Khi cùng có **Cache-Control: max-age**, chỉ thị **max-age** được ưu tiên hơn **Expires**. Header **Age** do cache trung gian thêm/cập nhật cho biết ước lượng tuổi của phản hồi tính bằng giây; **Date**, **Age** và thời gian đã lưu ảnh hưởng đến việc tính phản hồi còn fresh bao lâu. Không nên tự tính freshness chỉ từ đồng hồ ở trình duyệt.

### Chọn chính sách theo tính chất tài nguyên

**Tài nguyên tĩnh có tên chứa mã băm**: nếu đổi nội dung thì URL cũng đổi, có thể cache dài hạn.

~~~http
GET /assets/app.7e4c19.js HTTP/1.1
Host: static.example.com

HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: text/javascript
ETag: "7e4c19"
~~~

**Dữ liệu công khai thay đổi định kỳ**: có thể dùng fresh ngắn và tái kiểm tra. Shared cache có thể giữ lâu hơn private cache nếu phù hợp yêu cầu cập nhật.

~~~http
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-v12"
~~~

**Dữ liệu tài khoản, giỏ hàng, thông tin nhạy cảm**: nên chủ động giới hạn lưu. Với dữ liệu không muốn cache lưu, dùng:

~~~http
Cache-Control: private, no-store
~~~

Lưu ý: **private** một mình vẫn cho phép private cache lưu; **no-store** yêu cầu không lưu. **Set-Cookie** tự nó không phải cơ chế bảo đảm response không bị shared cache lưu. Với nội dung cá nhân, hãy đặt chính sách cache rõ ràng và kiểm tra cấu hình CDN/proxy.

## 4. ETag, Last-Modified và yêu cầu có điều kiện

Khi mục cache đã stale, một client có thể hỏi: “Tôi đang có phiên bản này; nó đã thay đổi chưa?”. HTTP giải quyết bằng **validator**.

### 4.1. ETag và If-None-Match

**ETag** định danh một phiên bản biểu diễn tài nguyên do máy chủ phát hành. Client giữ ETag cùng nội dung đã nhận; khi cần tái kiểm tra với GET, nó gửi **If-None-Match**.

**Lần đầu — nhận nội dung:**

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
ETag: "catalog-v12"
Content-Type: application/json

{"version":12,"items":[{"id":1,"name":"Sách"}]}
~~~

**Sau khi hết thời gian fresh — kiểm tra lại:**

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: public, max-age=60
ETag: "catalog-v12"
~~~

Trong ví dụ này, origin xác nhận bản tương ứng với ETag chưa thay đổi. Phản hồi **304 không chứa phần thân nội dung**. Cache cập nhật metadata thích hợp rồi dùng phần thân đã lưu để phục vụ request; vì vậy người dùng vẫn xem được JSON mặc dù origin không gửi lại JSON. Nếu nội dung đã đổi, origin thường gửi **200 OK** cùng phần thân và ETag mới.

Có hai dạng ETag:

- **Strong ETag**, ví dụ **"catalog-v12"**: dùng cho so sánh mạnh của một biểu diễn; phù hợp khi cần đảm bảo byte tương ứng, như kiểm tra phạm vi dữ liệu.
- **Weak ETag**, ví dụ **W/"catalog-v12"**: thể hiện hai biểu diễn tương đương về ngữ nghĩa dù byte có thể khác. Có thể dùng cho tái kiểm tra GET với **If-None-Match**, nhưng không dùng thay strong validator trong các tình huống yêu cầu so khớp byte chính xác.

ETag là giá trị **opaque** đối với client: không tự suy diễn nó là checksum, thời gian sửa hay phiên bản theo thứ tự. Nếu nén tạo ra các biểu diễn có byte khác nhau, strong ETag của từng biểu diễn phải phù hợp với khác biệt đó.

### 4.2. Last-Modified và If-Modified-Since

Origin cũng có thể cung cấp thời điểm sửa đổi gần nhất:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 08:30:00 GMT
Cache-Control: public, max-age=60
~~~

Khi tái kiểm tra:

~~~http
GET /docs/http HTTP/1.1
Host: docs.example.com
If-Modified-Since: Fri, 27 Nov 2026 08:30:00 GMT
~~~

Nếu không có thay đổi kể từ thời điểm tương ứng, origin có thể trả **304**. **Last-Modified** có độ phân giải thời gian hạn chế (thường đến giây), nên có thể không phân biệt chính xác các cập nhật gần nhau hoặc gặp vấn đề đồng hồ. **ETag** thường là validator được ưu tiên khi server hỗ trợ đúng.

Nếu client gửi đồng thời **If-None-Match** và **If-Modified-Since**, **If-None-Match** được ưu tiên theo ngữ nghĩa HTTP. **If-Match** và trạng thái **412 Precondition Failed** phục vụ nhóm bài toán điều kiện khác, chẳng hạn tránh cập nhật đè lên một phiên bản đã thay đổi; không nên nhầm với quy trình GET trả **304**.

### 4.3. Phân biệt 200, 304 và cache hit

| Tình huống | Trao đổi qua mạng | Phần thân tài nguyên gửi từ origin? | Ý nghĩa |
|---|---|---|---|
| Cache có bản fresh hợp lệ | Có thể không cần request tới origin | Không | Tiết kiệm cả round trip đến origin và dung lượng. |
| Cache stale, validator vẫn khớp | GET có điều kiện → **304** | Không | Tốn một lần kiểm tra và các header, nhưng tránh gửi lại body. |
| Cache thiếu bản phù hợp hoặc tài nguyên đã đổi | GET → **200** | Có | Truyền biểu diễn mới và cập nhật cache nếu được phép. |
| Cần một đoạn nội dung | GET + **Range** → **206** nếu được chấp nhận | Chỉ phần được yêu cầu | Hữu ích cho tải tiếp/tìm vị trí trong nội dung lớn. |

**304 không đồng nghĩa “không có phản hồi”**. Nó là phản hồi HTTP thật, có status line và header, chỉ không có body. **304 cũng khác 204 No Content**: **204** biểu thị thao tác thành công nhưng không có nội dung trả về, còn **304** xác nhận điều kiện tái sử dụng một biểu diễn đã có.

### 4.4. Luồng quyết định của cache

~~~mermaid
flowchart TD
    A["Client cần GET một tài nguyên"] --> B{"Cache có bản phù hợp và được phép dùng?"}
    B -- "Không" --> C["Gửi GET đến origin"]
    C --> D["Nhận phản hồi mới, thường 200"]
    B -- "Có" --> E{"Bản còn fresh?"}
    E -- "Có" --> F["Dùng bản cache ngay"]
    E -- "Không" --> G{"Có validator?"}
    G -- "Không" --> C
    G -- "Có" --> H["GET có If-None-Match hoặc If-Modified-Since"]
    H --> I{"Origin trả gì?"}
    I -- "304" --> J["Cập nhật metadata, dùng body đã lưu"]
    I -- "200 hoặc phản hồi khác" --> K["Xử lý phản hồi mới theo HTTP"]
~~~

Sơ đồ mô tả luồng thông thường; các chỉ thị cho phép phục vụ bản stale, xử lý lỗi, hoặc chính sách đặc biệt của cache có thể thay đổi một số nhánh.

## 5. Vary và content negotiation: tránh cache nhầm phiên bản

Cùng một URI có thể có nhiều **biểu diễn (representation)** tùy request header. Ví dụ, máy chủ hỗ trợ body nén gzip, Brotli hoặc không nén; hoặc trả nội dung theo ngôn ngữ.

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
Accept-Language: vi
Accept-Encoding: br, gzip

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: br
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300
~~~

**Vary** thông báo rằng khi tra cache, phải xét các trường request tương ứng. Cache không được lấy nhầm phiên bản tiếng Việt, Brotli để trả cho một request không hỗ trợ Brotli hoặc đang yêu cầu biểu diễn khác. **Vary: Accept-Encoding** đặc biệt quan trọng khi nén và không nén cùng tồn tại.

**Content negotiation** là quá trình chọn biểu diễn theo những header như **Accept**, **Accept-Language**, **Accept-Encoding**. **Vary** mô tả các chiều lựa chọn đó cho cache; nó **không tự tạo ra** nhiều phiên bản và cũng **không thay thế** kiểm soát truy cập.

Không nên dùng **Vary: Authorization** như giải pháp duy nhất để bảo vệ dữ liệu của từng người dùng; chính sách **private/no-store** hoặc kiểm soát lưu ở shared cache vẫn là phần cốt lõi. **Vary: \*** báo rằng một cached response không thể được chọn để tái sử dụng cho request tiếp theo theo cách so khớp thông thường.

## 6. Giảm byte bằng nén nội dung phản hồi

Cache giảm số lần phải gửi body; **nén** giảm kích thước body khi vẫn phải gửi. Client thông báo các cách mã hóa nội dung chấp nhận được qua **Accept-Encoding**. Server chọn cách hỗ trợ và báo kết quả qua **Content-Encoding**.

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
Accept-Encoding: br, gzip

HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 2140

[2140 byte JSON đã nén gzip]
~~~

Nếu một JSON ban đầu khoảng 10 KB nén còn 2,1 KB thì số byte body truyền đi giảm đáng kể. **Content-Length**, khi xuất hiện, mô tả kích thước body được truyền trong biểu diễn đã mã hóa tương ứng; không nên đọc nó như kích thước JSON sau khi giải nén.

Một số điểm cần nhớ:

- **gzip** và **br (Brotli)** thường hữu ích cho HTML, CSS, JavaScript, JSON, XML và nội dung văn bản. Kết quả thực tế tùy loại nội dung, kích thước và cấu hình.
- JPEG, PNG, MP4 và nhiều định dạng nhị phân đã nén sẵn; nén lần nữa có thể ít lợi ích và tốn CPU.
- Với payload rất nhỏ, chi phí xử lý/metadata có thể khiến lợi ích không đáng kể. Hãy đo kích thước thực tế và độ trễ.
- **Content-Encoding** biểu thị mã hóa của representation (ví dụ gzip). **Transfer-Encoding: chunked** trong HTTP/1.1 chỉ là cơ chế đóng khung truyền tải, không phải gzip và không tồn tại theo cùng cách ở HTTP/2 hoặc HTTP/3.
- Nếu client không chấp nhận một kiểu mã hóa, server không được tùy tiện gửi body theo kiểu đó. Thông tin chất lượng **q** trong **Accept-Encoding** giúp mô tả mức ưu tiên/chấp nhận.

HTTP/2 dùng **HPACK** và HTTP/3 dùng **QPACK** để nén **header field**, giúp giảm overhead của header giữa các trao đổi. Đây là cơ chế khác với gzip/Brotli nén **phần thân**. Khả năng ghép nhiều stream trên một kết nối của HTTP/2 và HTTP/3 có thể giảm chi phí chờ/thiết lập trong nhiều tình huống, nhưng không thay thế Cache-Control, validator hay Content-Encoding.

## 7. Chỉ tải phần cần thiết với Range

Với tệp lớn như video hoặc gói tải xuống, client có thể chỉ cần một đoạn byte hoặc cần tải tiếp phần bị gián đoạn. HTTP hỗ trợ **Range** và phản hồi **206 Partial Content**.

~~~http
GET /files/archive.bin HTTP/1.1
Host: download.example.com
Range: bytes=0-999

HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-999/1000000
Content-Length: 1000
Content-Type: application/octet-stream

[1000 byte đầu của tệp]
~~~

Ở đây tài nguyên dài 1.000.000 byte; server chỉ gửi 1.000 byte từ vị trí 0 đến 999 (hai đầu mút đều được tính). Header **Accept-Ranges: bytes** là tín hiệu server hỗ trợ range, nhưng client vẫn phải xử lý các tình huống server bỏ qua Range và trả **200** toàn bộ nội dung. Nếu phạm vi không thỏa mãn, có thể nhận **416 Range Not Satisfiable**.

Khi tải tiếp nội dung có thể thay đổi, **If-Range** với **strong ETag** hoặc ngày sửa đổi đủ điều kiện giúp tránh ghép các đoạn của hai phiên bản khác nhau. Nếu validator không khớp, server thường gửi toàn bộ biểu diễn qua **200**, thay vì trả đoạn **206**. Range áp dụng cho byte của biểu diễn được chọn; khi có **Content-Encoding**, cần đặc biệt chú ý phạm vi byte thuộc dạng đã mã hóa.

Không cần dùng Range để tối ưu mọi API nhỏ. Nó phù hợp khi client thực sự cần một phần của một biểu diễn lớn; còn phân trang, chọn trường và thiết kế API là những quyết định ở tầng ứng dụng.

## 8. Kết hợp cache, nén và thiết kế payload

Ba kỹ thuật có tác dụng ở các tình huống khác nhau:

| Kỹ thuật | Tiết kiệm chính | Đổi lại / giới hạn |
|---|---|---|
| **Fresh cache hit** | Không tải lại body và thường không cần round trip tới origin | Cần chính sách freshness đúng với mức chấp nhận dữ liệu cũ. |
| **Revalidation bằng 304** | Không gửi lại body nếu phiên bản chưa đổi | Vẫn có request, response header và thời gian mạng. |
| **Nén gzip/br** | Ít byte body hơn khi tải mới | Tốn CPU và chỉ hiệu quả với nội dung phù hợp. |
| **Range / 206** | Chỉ tải đoạn byte cần thiết | Phải xử lý phiên bản, phạm vi, thứ tự và khả năng hỗ trợ. |
| **Payload gọn / phân trang** | Tránh tạo và truyền dữ liệu không cần | Đòi hỏi thiết kế API, hợp đồng dữ liệu và hành vi client rõ ràng. |

Một cấu hình hợp lý có thể dùng đồng thời nhiều cơ chế: URL ảnh và JS có hash cache dài hạn; API dữ liệu công khai trả ETag và cho cache ngắn hạn; JSON/HTML bật nén đúng loại; danh sách dài dùng phân trang; nội dung tải lớn hỗ trợ Range.

**Không có một thời gian max-age tối ưu cho mọi endpoint.** Hãy cân bằng ba tiêu chí: mức độ thay đổi của dữ liệu, mức chấp nhận độ cũ của client và chi phí gọi origin. Nếu nghiệp vụ đòi hỏi thấy thay đổi ngay, cần chính sách freshness ngắn hoặc cơ chế invalidation/cập nhật riêng, thay vì tăng thời gian cache tùy tiện.

### Khi dữ liệu được cập nhật

Khi xử lý các phương thức thay đổi tài nguyên như **POST**, **PUT**, **PATCH**, **DELETE**, cache theo HTTP có quy tắc vô hiệu hóa những response liên quan cho URI đích trong các trường hợp được xác định. Tuy nhiên, thao tác ghi **không bảo đảm mọi cache/CDN trên toàn hệ thống đã xóa ngay mọi bản liên quan**. Với hệ thống phân phối nội dung, có thể cần URL phiên bản mới, purge/invalidation theo nhà cung cấp hoặc chủ động đặt TTL nhỏ cho dữ liệu thay đổi thường xuyên.

Một lỗi phổ biến là cập nhật sản phẩm nhưng API danh sách vẫn bị cache lâu. Nếu endpoint danh sách và endpoint từng sản phẩm là các URI khác nhau, không thể mặc định một request cập nhật từng sản phẩm sẽ vô hiệu hóa mọi danh sách tổng hợp. Cần thiết kế phụ thuộc và chiến lược invalidation.

## 9. Đọc response và kiểm tra bằng công cụ

Trình duyệt thường có mục **Network** trong Developer Tools. Khi phân tích, quan sát URL, method, status, kích thước transferred/resource, timing và các request/response header. Một response hiển thị body trong giao diện công cụ dù status **304** vẫn có thể là nội dung đã được trình duyệt ghép từ cache; hãy phân biệt body sẵn có ở client với body thực sự được gửi trên mạng.

Ví dụ lệnh **curl** (cú pháp minh họa cho shell POSIX; trên Windows PowerShell cũ có thể cần gọi **curl.exe** và chỉnh cách đặt dấu nháy):

~~~bash
# Xem header mà server trả cho HEAD (HEAD không nhận response body).
curl -I https://example.com/assets/app.js

# Xem header và body của GET, tự khai báo hỗ trợ nội dung nén.
curl -i --compressed https://example.com/api/catalog

# Chủ động gửi validator đã lấy được từ phản hồi trước.
curl -i -H 'If-None-Match: "catalog-v12"' https://example.com/api/catalog

# Kiểm tra một phạm vi byte (nếu server hỗ trợ).
curl -i -H 'Range: bytes=0-999' https://example.com/files/archive.bin
~~~

Kết quả tùy chính sách và nội dung thật của endpoint: lệnh có điều kiện **không bảo đảm nhận 304** nếu ETag không còn khớp, origin không áp dụng validator hoặc endpoint không hỗ trợ. **HEAD** hữu ích để nhìn header nhưng không thay thế hoàn toàn việc quan sát phản hồi GET, vì server/cache có thể xử lý hai phương thức khác nhau.

Khi đo, hãy so sánh ít nhất ba lượt: tải lần đầu (cold), tải lại khi còn fresh (warm) và tải lại khi đã stale với validator. Ghi nhận cả **số request đến origin**, **độ trễ**, **số byte truyền thực tế** và **độ mới dữ liệu**; chỉ nhìn vào kích thước hiển thị trong công cụ có thể dẫn đến kết luận sai.

### Tình huống chẩn đoán thường gặp

| Hiện tượng | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Trình duyệt luôn tải lại toàn bộ body | **no-store**, TTL bằng 0, thiếu validator hoặc cache không được phép lưu | Kiểm tra Cache-Control, response status, chính sách request và cache thực tế. |
| Mỗi lần đều có request mạng dù response không đổi | **no-cache** hoặc bản đã stale, cần revalidation | Nếu nghiệp vụ cho phép, dùng **max-age** phù hợp để giảm round trip. |
| Trả bản cũ lâu hơn mong đợi | **s-maxage**, **Age**, TTL ở CDN, cho phép stale hoặc invalidation chưa xảy ra | Quan sát từng tầng cache và quy tắc freshness thực tế. |
| Một người nhận nhầm dữ liệu của người khác | Shared cache lưu nội dung cá nhân hoặc cache key thiếu chiều phân biệt | Kiểm tra **private/no-store**, Authorization/cookie, cấu hình shared cache và phân quyền. |
| Nhận biểu diễn sai ngôn ngữ hoặc kiểu nén | Thiếu **Vary** hoặc cache key sai | Trả **Vary** đúng các header negotiation; thử nhiều biến thể request. |
| Có If-None-Match nhưng vẫn nhận 200 | Validator không khớp, representation đổi hoặc origin không hỗ trợ xử lý điều kiện | So sánh ETag, encoding, URL và nội dung thực tế; 200 có thể là hành vi đúng. |
| Phản hồi 304 nhưng người dùng vẫn thấy nội dung | Client dùng body đã lưu sau khi origin xác nhận | Kiểm tra cache entry và header đã cập nhật; đây là hành vi bình thường. |

**Cẩn thận khi thử nghiệm:** DevTools có tùy chọn **Disable cache**, chế độ tải lại mạnh hoặc extension can thiệp; các công cụ này có thể khiến request thực tế khác hành vi bình thường của người dùng. Hãy ghi rõ môi trường và chế độ cache khi đo.

## 10. Tình huống áp dụng

Một trang bán sách có ba nhóm tài nguyên:

1. **/assets/main.ab12cd.js** chỉ đổi khi phát hành phiên bản mới. Chọn **Cache-Control: public, max-age=31536000, immutable** và thay URL khi nội dung đổi. Người dùng không phải tải lại file cũ trong các lần mở tiếp theo.
2. **/api/books?category=java** là danh mục công khai cập nhật vài phút một lần. Có thể đặt **Cache-Control: public, max-age=30, s-maxage=120**, trả **ETag** và hỗ trợ **If-None-Match**. Client hoặc CDN dùng lại bản fresh; khi stale, có thể lấy **304** nếu dữ liệu không đổi. TTL chính xác phụ thuộc mục tiêu cập nhật thực tế.
3. **/api/me/orders** chứa đơn hàng từng người. Dùng **Cache-Control: private, no-store** nếu yêu cầu không lưu và không dùng shared cache. Việc nén JSON nếu phù hợp **không** thay thế bảo vệ cache và quyền truy cập.

Nếu API danh mục có 100.000 dòng, **304 chỉ tiết kiệm khi dữ liệu chưa thay đổi**. Khi dữ liệu thay đổi và phải trả 200, vẫn cần phân trang hoặc giới hạn trường trả về để tránh payload quá lớn. Nếu một tệp dài đang tải dở, **Range** hữu ích hơn việc gửi toàn bộ tệp lại. Chọn cơ chế dựa trên mẫu truy cập thực tế, không chỉ dựa vào tên header.

## 11. Tự kiểm tra

**Câu 1.** Một response trả **Cache-Control: no-cache** và **ETag: "v3"**. Client có thể lưu body không? Lần sau có dùng ngay mà không hỏi server không?

**Trả lời:** Có thể lưu nếu các quy tắc khác cho phép, nhưng không được tái sử dụng mà chưa xác thực. Client có thể gửi **If-None-Match: "v3"**; nếu còn khớp sẽ nhận **304**.

**Câu 2.** Client tải lần đầu một tài nguyên 600 KB. Sau 5 phút, client tái kiểm tra và nhận **304 Not Modified**. Origin đã gửi lại bao nhiêu byte body của tài nguyên trong phản hồi 304?

**Trả lời:** **0 byte body**; vẫn có chi phí request và response header. Client dùng body từ cache của chính nó.

**Câu 3.** CDN cache endpoint có **Cache-Control: public, max-age=20, s-maxage=90**. Mốc thời gian fresh áp dụng cho private cache và shared cache là gì?

**Trả lời:** Theo chỉ thị tương ứng, private cache dùng **max-age=20** giây; shared cache dùng **s-maxage=90** giây. Tuổi response thực tế còn phụ thuộc **Age** và quy tắc freshness, không đơn giản là cứ đọc cache thì đếm lại từ đầu.

**Câu 4.** Server trả tiếng Việt khi request có **Accept-Language: vi** và tiếng Anh khi là **en**. Server nên khai báo gì để cache chọn đúng bản?

**Trả lời:** **Vary: Accept-Language**; nếu còn lựa chọn kiểu nén, thêm **Accept-Encoding** khi thích hợp. Với tài nguyên riêng tư, vẫn phải có chính sách bảo vệ cache phù hợp.

**Câu 5.** Response có **Content-Encoding: gzip**, còn một bản HTTP/1.1 khác có **Transfer-Encoding: chunked**. Hai header có cùng mục đích không?

**Trả lời:** Không. **gzip** là mã hóa/nén representation body; **chunked** là cách đóng khung thông điệp trong HTTP/1.1. Chúng xử lý hai tầng khác nhau.

## Tài liệu tham khảo

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): quy tắc lưu, freshness, stale, revalidation và shared cache.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, validators, Content-Encoding, Vary, Range và status code.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate và stale-if-error.
- [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246): ý nghĩa của immutable.

**Ghi nhớ:** Cache fresh tránh gửi request đến origin; revalidation kiểm tra bản đã lưu và có thể nhận **304 không có body**; nén và Range giảm byte khi vẫn cần truyền dữ liệu. Muốn tối ưu đúng, luôn đọc chính sách cache cùng status, validator, Vary, cách mã hóa body và đặc điểm riêng tư của tài nguyên.
