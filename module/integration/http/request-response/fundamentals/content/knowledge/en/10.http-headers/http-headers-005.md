# Host, Date, Server và User-Agent: vai trò và giới hạn tin cậy

Trong HTTP, một trường header có thể hữu ích để **định tuyến request**, **ghi nhận thời điểm tạo thông điệp**, hoặc **cho biết phần mềm đang tham gia trao đổi**. Tuy nhiên, việc một giá trị xuất hiện trong header không đồng nghĩa giá trị đó đã được xác thực. Bốn trường `Host`, `Date`, `Server` và `User-Agent` là những ví dụ điển hình: chúng phục vụ những mục đích khác nhau và có **giới hạn tin cậy** khác nhau.

Bài này thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Để hiểu trọn vẹn hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, bạn cần đọc đúng vai trò của từng trường, đánh giá chúng cùng bối cảnh của proxy/cache/redirect và tránh quyết định bảo mật dựa trên dữ liệu không được kiểm chứng.

Sau bài học, bạn sẽ có thể:

- Giải thích `Host` chỉ định authority đích của request HTTP/1.1, phân biệt với URL, TLS SNI và các trường được proxy chuyển tiếp.
- Phân biệt `Date` (thời điểm tạo thông điệp) với `Last-Modified`, `Expires` và `Age`; hiểu sai lệch đồng hồ ảnh hưởng đến việc phân tích cache như thế nào.
- Hiểu `Server` là thông tin tự khai báo về phần mềm phía xử lý response, không phải bằng chứng xác thực máy chủ hoặc phiên bản thực tế.
- Hiểu `User-Agent` là thông tin nhận dạng phần mềm phía client tự khai báo, không phải danh tính người dùng, quyền truy cập hay bằng chứng một request là bot.
- Đọc và kiểm tra các trường ở HTTP/1.1, HTTP/2 và HTTP/3; phát hiện tình huống thiếu/sai/trùng giá trị trong luồng client → proxy → origin.

## 1. Đặt bốn trường cạnh nhau

| Trường | Thường được gửi bởi | Vai trò chính | Có bắt buộc không? | Có thể tin ở mức nào? |
|---|---|---|---|---|
| `Host` | Client trong request HTTP/1.1 | Chỉ authority (host và có thể có port) của request | **Bắt buộc** trong request HTTP/1.1 hợp lệ; phải có đúng một dòng | Là dữ liệu request cần **xác thực và đối chiếu cấu hình đích**, không phải chứng cứ người gọi có quyền với hostname |
| `Date` | Server hoặc thành phần phát sinh message, thường trong response | Thời điểm thông điệp được tạo theo giờ UTC | Có quy tắc gửi tùy vai trò/status/đồng hồ; không mặc định mọi response đều có | Là thời gian do bên gửi khai báo; có thể sai đồng hồ hoặc bị trung gian thêm/sửa |
| `Server` | Server trong response | Gợi ý phần mềm đã xử lý request và tạo response | **Không bắt buộc** | Chỉ là metadata tự khai báo; có thể được ẩn, sửa hoặc do reverse proxy thêm |
| `User-Agent` | Client trong request | Gợi ý tên/phiên bản phần mềm tạo request | **Không bắt buộc** | Client tự đặt; có thể giả mạo hoặc bỏ trống, không chứng minh danh tính |

Chỉ `Host` liên quan trực tiếp đến việc xác định **authority đích** của request HTTP/1.1. Ba trường còn lại chủ yếu cung cấp **thông tin mô tả**. Dù một số trường có thể được dùng khi ghi log, xử lý cache hoặc phân tích tương thích, không nên coi chúng là nguồn xác thực danh tính.

Ví dụ trao đổi giả định:

~~~http
GET /health HTTP/1.1
Host: api.example
User-Agent: TrainingClient/1.0
Accept: application/json

HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Server: ExampleGateway/2.1
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

Đây là **hai thông điệp được ghép để minh họa**, không phải một khối dữ liệu một chiều trên đường truyền: client gửi request ở phần đầu, server trả response ở phần sau. Body `{"ok":true}` dài 11 byte ASCII, khớp với `Content-Length: 11`.

Trong ví dụ:

1. `Host` cho biết đích mà client muốn yêu cầu ở cấp HTTP/1.1.
2. `User-Agent` nói client **tự khai báo** là phần mềm `TrainingClient/1.0`.
3. `Date` nói phía tạo response **khai báo** thời điểm phát sinh thông điệp.
4. `Server` nói bên gửi response **tự khai báo** phần mềm `ExampleGateway/2.1`.

Không trường nào trong bốn trường trên tự chứng minh người dùng đã đăng nhập, request được ủy quyền, hoặc server đang thực sự chạy đúng phần mềm/phiên bản được ghi trong `Server`.

## 2. Host: authority đích của request HTTP/1.1

### 2.1. Vì sao cần Host?

Một địa chỉ IP có thể phục vụ nhiều website hoặc API. Khi request đến một endpoint chung, server cần biết client đang nhắm tới **host logic** nào để chọn virtual host, ứng dụng hay route phù hợp.

~~~http
GET /catalog HTTP/1.1
Host: shop.example

~~~

Nếu trên cùng hạ tầng còn có `admin.example` thì chỉ nhìn IP đích chưa chắc biết client yêu cầu host nào. `Host` mang authority liên quan đến target URI của request. Giá trị có thể kèm port:

~~~http
Host: api.example:8443
~~~

Với địa chỉ IPv6 dạng literal, cần dùng dấu ngoặc vuông để phân biệt dấu hai chấm thuộc địa chỉ với dấu hai chấm của port:

~~~http
Host: [2001:db8::10]:8443
~~~

**`Host` không phải URL đầy đủ.** Nó không chứa scheme `https://`, path `/catalog` hay query `?page=2`. Trong HTTP/1.1, request target ở start-line cùng với `Host` (và ngữ cảnh kết nối) góp phần xác định target URI.

### 2.2. Khi nào Host bắt buộc và trường hợp nào phải từ chối?

Theo HTTP/1.1, client **MUST** gửi `Host` trong mọi request HTTP/1.1 và server phải từ chối bằng `400 Bad Request` nếu:

- Thiếu `Host`.
- Có **nhiều dòng `Host`**, kể cả khi viết khác chữ hoa–thường (ví dụ `Host` và `host`).
- Giá trị `Host` không hợp lệ theo cú pháp yêu cầu.

Ví dụ request không hợp lệ:

~~~http
GET /profile HTTP/1.1
Host: api.example
host: admin.example

~~~

Đừng chọn “dòng đầu thắng” hoặc “dòng cuối thắng”. Cả hai dòng đều là cùng field name vì tên trường HTTP **không phân biệt hoa–thường**. Với nhiều dòng `Host`, hành vi đúng của HTTP/1.1 server là từ chối request.

Tương tự, giá trị `Host: https://api.example/path` sai kiểu dữ liệu vì `Host` phải mang host/port theo cú pháp authority phù hợp, không phải một URI đầy đủ.

### 2.3. Cần phân biệt Host với request target, Origin và Referer

Xét:

~~~http
GET /v1/items?limit=10 HTTP/1.1
Host: api.example
Origin: https://portal.example
Referer: https://portal.example/dashboard

~~~

| Thành phần | Câu hỏi nó trả lời |
|---|---|
| Request target `/v1/items?limit=10` | Client đang yêu cầu path/query nào trên đích? |
| `Host: api.example` | Authority đích của request HTTP/1.1 là gì? |
| `Origin: https://portal.example` | Request phát sinh từ origin nào theo ngữ cảnh trình duyệt/CORS? |
| `Referer: https://portal.example/dashboard` | Client đang khai báo trang/tham chiếu nào dẫn đến request? |

`Origin` và `Referer` có thể do client quyết định, bị lược bỏ hoặc thay đổi theo chính sách; chúng **không thay thế `Host`** để xác định host đích, cũng không phải bằng chứng người gọi đã được xác thực.

### 2.4. HTTP/1.1 proxy nhận absolute-form request

Khi client dùng một forward proxy HTTP/1.1, request-target có thể là **absolute-form**:

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: wrong.example

~~~

Theo HTTP/1.1, proxy nhận absolute-form **phải lấy authority từ request-target tuyệt đối**, bỏ qua `Host` nhận được để xác định host đích, và tạo lại `Host` phù hợp khi chuyển tiếp. Ví dụ này được dùng để cho thấy vì sao proxy phải có một quy tắc nhất quán; không phải một mẫu request tốt để ứng dụng cố tình gửi.

Phía origin xử lý request target thường ở dạng origin-form như `/items` và `Host: api.example:8080`. Proxy/gateway cần tuân thủ quy tắc của từng dạng request-target khi chuyển giao thông điệp.

## 3. Giới hạn tin cậy của Host và nguy cơ Host header injection

**Host có thể ảnh hưởng tới định tuyến, nhưng vẫn là dữ liệu do bên gửi request cung cấp.** Người gửi có thể tự dựng HTTP request, bỏ qua các giả định của UI trình duyệt. Vì vậy, ứng dụng không được coi giá trị này là hostname đã được xác thực hoặc là địa chỉ đáng tin để xây liên kết cho người dùng.

### 3.1. Một tình huống tạo URL tuyệt đối nguy hiểm

Giả sử API tạo đường dẫn khôi phục mật khẩu bằng logic sai:

~~~text
resetLink = "https://" + request.headers["Host"] + "/reset?token=" + token
~~~

Kẻ gửi request có thể cố tình đưa một hostname khác vào `Host`. Nếu hệ thống không xác thực authority mà lấy nguyên dữ liệu này để tạo link và gửi cho người dùng, link có thể trỏ đến tên miền do bên thứ ba kiểm soát. Đây là **Host header injection / poisoning** ở tầng ứng dụng.

Cách tiếp cận phù hợp:

1. Định nghĩa **hostname hợp lệ (allowlist)** cho từng service/tenant ở gateway và ứng dụng; kiểm tra host và port theo quy tắc rõ ràng.
2. Với các URL tuyệt đối nhạy cảm (khôi phục tài khoản, OAuth callback, email giao dịch), ưu tiên **public base URL đã cấu hình** hoặc cơ chế tenant routing đã được xác thực.
3. Không nội suy trực tiếp dữ liệu `Host` vào response header `Location`, HTML, link gửi email hoặc callback khi chưa xác thực.
4. Đảm bảo reverse proxy và origin thống nhất cách xác định authority, xử lý các trường trùng, giá trị không hợp lệ, định dạng port và trường chuyển tiếp.

**Lưu ý:** Việc một request đi qua HTTPS không tự làm giá trị `Host` trở thành một hostname mà người gửi có quyền sở hữu. TLS bảo vệ kênh đến TLS peer theo cơ chế xác thực chứng chỉ, còn header do client chọn vẫn phải được kiểm tra ở tầng HTTP.

### 3.2. Host, TLS SNI và Forwarded là ba nguồn khác nhau

Một hạ tầng có thể thấy:

- **TLS SNI**: tên server client đưa ra trong quá trình thiết lập TLS để phía nhận chọn chứng chỉ/ngữ cảnh TLS. SNI không phải một HTTP header.
- **Host** hoặc **`:authority`**: authority mà HTTP request nhắm tới. Nó có thể không trùng với SNI trong một số cấu hình hoặc tình huống bất thường.
- **`Forwarded: host=...`** hoặc **`X-Forwarded-Host`**: thông tin proxy trung gian tuyên bố về host gốc.

Các giá trị `Forwarded` và `X-Forwarded-Host` cũng có thể được client bên ngoài giả mạo nếu tầng biên không loại/ghi lại chúng. Ứng dụng chỉ nên dùng chúng khi **nguồn request là proxy tin cậy**, các proxy được cấu hình rõ ràng và có chính sách chuẩn hóa số hop, port và host hợp lệ. Không coi mọi header có tiền tố `X-Forwarded-` là do proxy đáng tin đã tạo.

### 3.3. Chênh lệch giữa proxy và origin

~~~mermaid
flowchart LR
    A[Client] --> B[Reverse proxy]
    B --> C[Origin application]
~~~

Nếu proxy chọn route bằng một hostname nhưng origin tạo link bằng hostname khác hoặc đọc hai `Host` theo quy tắc khác, người dùng có thể gặp redirect sai, cache key sai hoặc kiểm soát truy cập không nhất quán. Hãy kiểm tra **giá trị hiệu lực tại mỗi hop** và xác định ở đâu có bước chuẩn hóa/trust quyết định.

Không dựa riêng vào `Host` để chứng minh danh tính người dùng, chủ thể API hay quyền truy cập tài nguyên: hãy dùng **authentication và authorization** độc lập.

## 4. Date: thời điểm tạo thông điệp, không phải dấu thời gian tuyệt đối đáng tin

### 4.1. Date mang nghĩa gì?

`Date` là trường thời gian liên quan đến **thời điểm thông điệp được tạo**. Trong response, bên tạo response cung cấp một dấu thời gian để các hệ thống khác hiểu ngữ cảnh thời gian của thông điệp. Ví dụ:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Content-Type: text/plain
Content-Length: 2

OK
~~~

Giá trị trên dùng dạng chuẩn **IMF-fixdate** của HTTP-date với ký hiệu `GMT`, thể hiện giờ UTC. Một ví dụ tiêu chuẩn khác:

~~~http
Date: Sun, 06 Nov 1994 08:49:37 GMT
~~~

Không ghi theo múi giờ địa phương như `GMT+7` hoặc tự đổi ngày thành `29/11/2026 16:00` trong field `Date`. Khi xuất thời gian HTTP, bên gửi phải dùng cú pháp ngày HTTP chuẩn; bên nhận có thể cần nhận biết một số định dạng ngày cũ để tương thích theo chuẩn.

`Date` thường có trong response, nhưng không nên diễn giải nó như “chỉ response mới có trường này”; trong những ứng dụng đặc thù, user agent cũng có thể gửi `Date` trong request khi việc này có ý nghĩa đối với server.

### 4.2. Date khác Last-Modified, Expires và Age

| Trường | Dữ liệu nói về gì? | Mẹo phân biệt |
|---|---|---|
| `Date` | Thời điểm thông điệp được tạo | “Response được tạo lúc nào?” |
| `Last-Modified` | Thời điểm origin tin rằng biểu diễn tài nguyên được sửa lần cuối | “Biểu diễn này đã thay đổi lúc nào?” |
| `Expires` | Mốc thời gian tuyệt đối mà cache có thể dùng khi xác định thời điểm response hết tươi | “Đến mốc nào thì có thể coi không còn fresh?” |
| `Age` | Ước tính tuổi của response tính bằng giây, thường do cache trung gian cung cấp | “Bản response đã có tuổi bao nhiêu trong hệ thống cache?” |
| `Cache-Control` | Các chỉ thị như `max-age`, `no-cache`, `no-store` | “Được phép lưu và tái sử dụng như thế nào?” |

Ví dụ cùng một response:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Fri, 27 Nov 2026 11:30:00 GMT
Cache-Control: public, max-age=120
ETag: "guide-v3"
~~~

Điều này **không mâu thuẫn**: tài nguyên có thể được sửa lần cuối ngày 27/11 nhưng response mới được tạo ngày 29/11. `max-age=120` nói về tuổi fresh tối đa theo mô hình cache; nó không phải lời tuyên bố tài nguyên sẽ không đổi trong 120 giây.

### 4.3. Liên hệ với caching

Cache không nên lấy thời gian máy hiện tại trừ thẳng `Date` rồi coi kết quả đó luôn chính xác. Cơ chế tính tuổi và freshness theo HTTP Caching còn xét các thông tin như:

- `Age` do cache trung gian cung cấp, nếu có.
- Thời điểm nhận/gửi response được ghi lại tại cache.
- Đồng hồ các hệ thống có thể lệch nhau.
- `Cache-Control`, `Expires`, `Vary`, validator và điều kiện tái sử dụng.

Nếu `Date` ở tương lai so với đồng hồ cache, không có nghĩa response thực sự được tạo ở tương lai; hai đồng hồ có thể sai hoặc giá trị có thể do trung gian thêm/sửa. Một response cache hợp lệ cần được xử lý bằng thuật toán tuổi và độ tươi của HTTP, không chỉ bằng “Date mới = đáng tin”.

### 4.4. Có phải mọi response phải có Date?

HTTP Semantics quy định khi nào origin server nên/phải gửi `Date` dựa trên khả năng có đồng hồ đáng tin và loại response. Không thể lấy một ví dụ không có `Date` để kết luận ngay rằng request đã bị tấn công; một số response hoặc môi trường có ngoại lệ, và thành phần trung gian có thể thêm `Date` khi phù hợp.

**Date không phải chứng chỉ timestamp.** Bên gửi có thể sai đồng hồ hoặc ghi một thời điểm không đúng; proxy có thể tái tạo response, hệ thống CDN có thể phục vụ bản cache đã lưu. Hãy dùng hệ thống log và đồng bộ thời gian đã kiểm soát khi cần audit, thay vì xem header `Date` là bằng chứng thời gian độc lập.

## 5. Server: thông tin phần mềm phía tạo response

### 5.1. Server thể hiện điều gì?

`Server` là trường trong response cho biết thông tin về phần mềm được bên gửi mô tả là đã xử lý request và tạo response. Ví dụ:

~~~http
HTTP/1.1 200 OK
Server: ExampleWebServer/4.2
Content-Length: 0

~~~

Thông tin có thể gồm product token, phiên bản hoặc ghi chú; mức chi tiết do hệ thống chọn. `Server` **không bắt buộc** và nhiều hệ thống chỉ cung cấp thông tin tối thiểu hoặc bỏ hoàn toàn.

Một số trường hợp quan sát thực tế:

- Response đi qua load balancer có thể hiển thị token của **gateway** chứ không phải ứng dụng origin.
- Reverse proxy có thể **thêm, thay, bỏ** field `Server` khi chuyển tiếp.
- Server có thể trả một token chung, không tiết lộ stack triển khai.
- Một hệ thống có nhiều tầng phần mềm, vì vậy một chuỗi `Server` không thể mô tả toàn bộ hạ tầng xử lý request.

### 5.2. Không suy ra danh tính và tình trạng bảo mật từ Server

Giả sử response có:

~~~http
Server: ExampleProxy/2.0
~~~

Điều này **không chứng minh**:

1. Phần mềm thực sự ở phía sau là `ExampleProxy`.
2. Phiên bản được ghi đúng với binary đã triển khai.
3. Server đang có một lỗ hổng tương ứng phiên bản đó.
4. Response thuộc một origin được bạn tin cậy nếu chưa kiểm tra đích kết nối và cơ chế xác thực tương ứng.

Ngay cả khi `Server` nêu tên sản phẩm/phần mềm có thật, bản build có thể đã được vá, tái đóng gói hoặc nằm sau một tầng khác. Nếu đánh giá bảo mật hoặc hỗ trợ vận hành, cần xác nhận bằng **nguồn thông tin hệ thống đáng tin**: inventory, deployment metadata, logs, cấu hình, kết quả kiểm tra có thẩm quyền.

### 5.3. Vì sao hạn chế tiết lộ phiên bản?

Thông tin sản phẩm/phiên bản quá chi tiết có thể giúp người ngoài thu thập dấu vết công nghệ. Vì vậy, triển khai thực tế thường cân nhắc giảm chi tiết trường `Server`. Tuy nhiên, **ẩn `Server` không phải biện pháp vá lỗi**: dịch vụ vẫn cần cập nhật bản sửa lỗi, cấu hình phù hợp và kiểm soát truy cập.

Để giám sát phiên bản ứng dụng nội bộ, đừng lấy `Server` công khai làm nguồn duy nhất. Có thể dùng telemetry hoặc metadata triển khai có kiểm soát, tránh đưa thông tin không cần thiết ra bên ngoài.

## 6. User-Agent: nhận dạng phần mềm client tự khai báo

### 6.1. User-Agent dùng làm gì?

`User-Agent` thường được client gửi trong request để mô tả phần mềm tạo request:

~~~http
GET /api/items HTTP/1.1
Host: api.example
User-Agent: TrainingClient/1.0 (lesson-example)
Accept: application/json

~~~

Ứng dụng có thể dùng thông tin này để:

- Phân tích tương thích và các lỗi chỉ xuất hiện ở một nhóm client.
- Điều chỉnh hướng dẫn/chẩn đoán khi hỗ trợ người dùng.
- Quan sát phân bố client trong log hoặc telemetry nếu xử lý dữ liệu phù hợp.

`User-Agent` **không bắt buộc**; client có thể không gửi, gửi giá trị rất đơn giản, hoặc sử dụng một chuỗi trông giống trình duyệt. Tên sản phẩm/phiên bản và comment trong chuỗi không có quyền năng xác thực.

### 6.2. User-Agent có thể bị giả mạo

Một client tùy biến có thể gửi:

~~~http
User-Agent: ExampleBrowser/99.0
~~~

dù hoàn toàn không sử dụng browser đó. Server không có cách nào từ **riêng trường `User-Agent`** để chứng minh phần mềm thật hoặc người dùng thật ở phía bên kia.

Vì vậy:

- Không dùng `User-Agent` như **authentication** hay **authorization**.
- Không coi một chuỗi “crawler” là bằng chứng request đến từ bot có danh tính đã xác thực.
- Không dựa vào `User-Agent` làm cơ chế chống gian lận, rate limit hoặc cho phép truy cập duy nhất.
- Khi cần xác định khả năng định dạng, hãy dùng **content negotiation** (`Accept`, `Accept-Encoding`, v.v.) hoặc capability negotiation do giao thức/ứng dụng định nghĩa thay vì đoán từ tên sản phẩm.

Các hệ thống bảo vệ chống bot có thể dùng nhiều tín hiệu, nhưng kết luận không nên dựa riêng vào giá trị `User-Agent`. Ngay cả thiết bị thật cũng có thể cho phép ứng dụng sửa chuỗi này.

### 6.3. User-Agent khác Accept, Origin và xác thực

| Field | Vai trò | Điều nó **không** chứng minh |
|---|---|---|
| `User-Agent` | Client tự khai báo phần mềm | Không chứng minh người dùng hoặc client là ai |
| `Accept` | Client nêu media type sẵn sàng nhận | Không chứng minh ứng dụng sử dụng tên phần mềm cụ thể |
| `Accept-Encoding` | Client nêu content coding chấp nhận | Không chứng minh bản browser/OS |
| `Origin` | Ngữ cảnh origin của request theo quy tắc áp dụng | Không tự chứng minh danh tính hoặc quyền truy cập |
| `Authorization` | Chứa credentials theo scheme xác thực | Phải được **kiểm tra** bởi cơ chế auth; sự tồn tại của header không tự cấp quyền |

Với API, một request có `User-Agent: ExampleBrowser/99.0` nhưng `Accept: application/json` vẫn thể hiện rằng client đang yêu cầu JSON. Đừng ghi đè quy tắc `Accept` chỉ vì User-Agent “trông giống browser”.

### 6.4. Khía cạnh riêng tư khi lưu User-Agent

Chuỗi User-Agent có thể tiết lộ thông tin cấu hình hoặc góp phần vào việc **fingerprinting** khi kết hợp nhiều tín hiệu khác. Khi log hay phân tích lưu lượng, nên giới hạn thời gian lưu, phạm vi truy cập và chi tiết cần thiết; không tự động biến mọi chuỗi User-Agent thành khóa theo dõi người dùng.

Nếu cần thống kê loại client, có thể tổng hợp theo nhóm phù hợp và tránh lưu trữ toàn bộ chuỗi trong những hệ thống không cần thiết.

## 7. Các ranh giới tin cậy khi cả bốn trường cùng xuất hiện

### 7.1. Điều gì có thể xác minh, điều gì chỉ là gợi ý?

Trong HTTPS:

- Kết nối TLS có thể xác thực **TLS peer** dựa trên chứng chỉ và cấu hình kiểm tra của client.
- `Host` hoặc `:authority` là **đích HTTP yêu cầu**; vẫn cần khớp chính sách host được phép tại tầng nhận.
- `Date` do bên tạo thông điệp khai báo; nó là tín hiệu thời gian và hỗ trợ quy trình cache, nhưng không phải dấu thời gian được ký số.
- `Server` và `User-Agent` mô tả phần mềm **tự khai báo** tại mỗi phía; không phải chứng cứ danh tính.

TLS không biến toàn bộ giá trị header thành sự thật khách quan. Kể cả khi byte được bảo vệ trên một chặng kết nối, bên gửi vẫn có thể gửi nội dung sai hoặc chủ động tự khai báo khác thực tế.

### 7.2. Vai trò của reverse proxy

Hệ thống thường có nhiều điểm chấm dứt TLS và nhiều hop HTTP:

~~~mermaid
flowchart LR
    C[Client] --> E[Edge / CDN]
    E --> P[Reverse proxy]
    P --> O[Origin application]
~~~

| Field | Điều proxy có thể ảnh hưởng | Điều ứng dụng cần kiểm tra |
|---|---|---|
| `Host` | Đặt lại hoặc chuẩn hóa authority khi forward theo cấu hình | Host được phép, port, virtual host/tenant routing và trust proxy |
| `Date` | Chuyển tiếp từ origin, thêm khi phù hợp hoặc phản hồi cache cũ | Không dùng làm log audit duy nhất; xét `Age`/cache |
| `Server` | Đổi token sang phần mềm gateway, bỏ/ẩn chuỗi cũ | Không đoán phiên bản origin từ response public |
| `User-Agent` | Có thể chuyển tiếp nguyên vẹn, log hoặc biến đổi tùy triển khai | Luôn coi là dữ liệu phía request, không làm nguồn phân quyền |

Khi debug, cần phân biệt **giá trị tại edge** và **giá trị tới origin**. Ví dụ browser gửi `Host: api.example` nhưng application log lại thấy `Host: api.internal` vì proxy đã viết lại authority cho kết nối nội bộ. Đây có thể là hành vi cấu hình đúng. Rủi ro nảy sinh khi ứng dụng dùng host nội bộ để dựng public URL hoặc tin một trường chuyển tiếp mà client có thể tự gán.

### 7.3. Trust của log và header khác nhau

Nếu sự cố đòi hỏi biết:

- **Host nào được định tuyến?** Xem cấu hình ingress/reverse proxy, SNI, authority đã xác thực/chuẩn hóa và log theo từng hop.
- **Response được tạo khi nào?** Xem đồng hồ hệ thống và log có kiểm soát; dùng `Date` như một mốc tham khảo bổ sung.
- **Phiên bản server là gì?** Xem deployment metadata/inventory; `Server` chỉ là gợi ý.
- **Ứng dụng client thực tế nào gửi request?** Dùng thông tin xác thực, phân phối ứng dụng và telemetry đáng tin khi có; `User-Agent` chỉ hỗ trợ chẩn đoán.

Không đưa dữ liệu bí mật như `Authorization` hoặc `Cookie` vào log chỉ để kiểm chứng bốn trường này.

## 8. HTTP/1.1 so với HTTP/2 và HTTP/3

Ngữ nghĩa của các trường vẫn được bảo toàn ở cấp HTTP, nhưng cách xác định authority và biểu diễn trên đường truyền khác nhau.

| Khía cạnh | HTTP/1.1 | HTTP/2 và HTTP/3 |
|---|---|---|
| Đích request | Request target và `Host` | Thường dùng pseudo-header `:scheme`, `:authority`, `:path` và `:method` |
| Tên header | Có thể viết hoa/thường; so sánh không phân biệt hoa–thường | Field name truyền dạng chữ thường, ví dụ `user-agent` |
| `Date` | Có thể thấy ở response như dòng văn bản | Vẫn là trường ngữ nghĩa HTTP với tên `date` trong field block |
| `Server` | Dòng `Server: ...` trong response | Field `server` nếu bên gửi cung cấp |
| `User-Agent` | Dòng `User-Agent: ...` trong request | Field `user-agent` nếu client cung cấp |
| Quản lý kết nối/framing | `Connection`, `Transfer-Encoding` theo HTTP/1.1 | Không chuyển nguyên các field connection-specific của HTTP/1.1; dùng frame/stream |

Ví dụ **field block logic** của HTTP/2 (không phải byte đã nén trên wire):

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /health
user-agent: TrainingClient/1.0
accept: application/json
~~~

Một response tương ứng có thể chứa:

~~~text
:status: 200
date: Sun, 29 Nov 2026 09:00:00 GMT
server: ExampleGateway/2.1
content-type: application/json
~~~

`:authority` là **pseudo-header** được định nghĩa bởi HTTP/2/3; không phải một tên field thường với ký tự `:` hợp lệ để dùng tùy ý ở HTTP/1.1. Khi cùng có `Host` và `:authority`, client/gateway phải tuân thủ quy tắc nhất quán của phiên bản giao thức; không được coi hai giá trị xung đột là hai đích hợp lệ.

Trong HTTP/2 và HTTP/3, tên trường thông thường **bắt buộc viết thường trên đường truyền**, nhưng giá trị như product token của `User-Agent` hoặc chuỗi `Server` không vì thế mà phải chuyển hết thành lowercase.

## 9. Thực hành đọc header bằng Java (không gửi request mạng)

Java 11 trở lên có `java.net.http.HttpRequest` và `HttpHeaders` để làm việc với HTTP field. Ví dụ dưới đây minh họa một request do ứng dụng tạo và các field của response giả lập:

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;

public class HostDateAgentDemo {
    public static void main(String[] args) {
        URI target = URI.create("https://api.example/health");
        HttpRequest request = HttpRequest.newBuilder(target)
            .header("User-Agent", "TrainingClient/1.0")
            .header("Accept", "application/json")
            .GET()
            .build();

        // Đích HTTP là authority trong URI mà client dùng.
        System.out.println(request.uri().getHost()); // api.example
        System.out.println(request.headers()
            .firstValue("user-agent").orElse("(not set)"));

        // Giả lập response header, không kết nối mạng.
        HttpHeaders response = HttpHeaders.of(
            Map.of(
                "Date", List.of("Sun, 06 Nov 1994 08:49:37 GMT"),
                "Server", List.of("ExampleGateway/2.1")
            ),
            (name, value) -> true
        );

        // Field name không phân biệt chữ hoa–chữ thường.
        String dateText = response.firstValue("date").orElseThrow();
        String serverText = response.firstValue("SERVER").orElseThrow();

        // Parse một giá trị HTTP-date ở dạng IMF-fixdate.
        ZonedDateTime date = ZonedDateTime.parse(
            dateText, DateTimeFormatter.RFC_1123_DATE_TIME
        );

        System.out.println(date.toInstant());
        System.out.println(serverText);
    }
}
~~~

Lưu ý khi áp dụng trong chương trình thực tế:

1. `request.uri().getHost()` trả host của URI mà chương trình dự định truy cập; nó **không phải bằng chứng** bên kia là ứng dụng đáng tin nếu bỏ qua xác thực TLS/DNS/policy. Các HTTP client có thể tự sinh `Host` hoặc `:authority` và hạn chế quyền đặt thủ công chúng.
2. `HttpHeaders.firstValue` chỉ lấy một giá trị; nếu một field cho phép nhiều giá trị có ý nghĩa, hãy xét `allValues` và parser tương ứng. `Host` trùng trong HTTP/1.1 phải được xử lý ở tầng parser/server, không bằng cách lấy đại giá trị đầu tiên.
3. `DateTimeFormatter.RFC_1123_DATE_TIME` minh họa parse dạng ngày chuẩn như ví dụ; một HTTP parser đầy đủ có thể cần hỗ trợ thêm các định dạng `obs-date` để tương thích theo RFC 9110.
4. Tên `date`, `SERVER` hay `User-Agent` có thể tra cứu không phân biệt hoa–thường; **giá trị** của mỗi trường vẫn có ngữ pháp và ý nghĩa riêng.

Để sinh URL trong ứng dụng Java server, đừng ghép hostname từ header không được xác thực. Nên có một `publicBaseUri` đã cấu hình hoặc một bước chọn tenant/host tin cậy trước khi sử dụng giá trị đó.

## 10. Chẩn đoán bốn trường trong các sự cố thường gặp

### 10.1. Redirect trỏ tới domain không mong đợi

**Dấu hiệu:** Response `302` chứa `Location: https://wrong.example/login`. Request vào gateway có `Host: api.example`, nhưng origin nhận hoặc dùng giá trị `X-Forwarded-Host` khác.

**Kiểm tra:** Lấy mẫu request/response tại từng hop; so sánh `Host`, authority, cấu hình trusted proxy, cách tạo `Location` và public base URL. Không mặc định `X-Forwarded-Host` do proxy tạo.

**Hướng xử lý:** Kiểm tra hostname hợp lệ tại biên; cấu hình một nguồn canonical public URL; chỉ tin forwarded fields từ hop được cho phép.

### 10.2. Cache trả kết quả bất thường

**Dấu hiệu:** Response có `Date` cách xa giờ hiện tại, `Age` cao hoặc `Cache-Control` không phù hợp; một số client nhận bản cũ.

**Kiểm tra:** Kiểm tra `Date`, `Age`, `Cache-Control`, `Expires`, `Vary`, validator và đồng hồ hệ thống. Đừng kết luận lỗi chỉ dựa vào `Date`.

**Hướng xử lý:** Dùng quy tắc HTTP caching để tính tuổi và độ tươi; xác nhận cấu hình proxy/CDN; kiểm tra độ lệch đồng hồ.

### 10.3. Tưởng origin chạy sai phiên bản phần mềm

**Dấu hiệu:** `Server` trong response public nói `ExampleGateway/2.1`, còn deployment inventory nói ứng dụng backend là `ApiService/5.0`.

**Giải thích:** Header có thể phản ánh **gateway** hoặc chuỗi được viết lại, không phải backend. So sánh với metadata triển khai đã kiểm soát thay vì tự kết luận version mismatch hoặc lỗ hổng.

### 10.4. API phân biệt client dựa trên User-Agent

**Dấu hiệu:** Server trả JSON cho một số User-Agent nhưng HTML cho chuỗi khác, mặc dù cả hai request đều có `Accept: application/json`.

**Kiểm tra:** Logic content negotiation có dựa vào `User-Agent` quá mức không? Client có thực sự chỉ chấp nhận JSON không? Response có `Vary` phù hợp với request fields thực sự tham gia chọn biến thể không?

**Hướng xử lý:** Ưu tiên các trường `Accept*` và capability negotiation rõ ràng; tránh biến `User-Agent` thành nguồn phân quyền hoặc quy tắc phát hiện bot duy nhất.

## 11. Bảng lỗi thường gặp và cách khắc phục

| Cách hiểu hoặc triển khai sai | Rủi ro | Nguyên tắc đúng |
|---|---|---|
| Tin mọi `Host` có trong request | Redirect/link bị nhiễm hostname, sai tenant hoặc route | Xác thực authority theo cấu hình host hợp lệ và trust boundary |
| Chấp nhận hai `Host` trong HTTP/1.1 rồi tự chọn một | Các tầng xử lý có thể định tuyến khác nhau | Request nhiều `Host` phải bị từ chối `400` |
| Coi `Origin`/`Referer` là `Host` | Sai đích hoặc sai logic CORS và routing | Phân biệt authority đích và nguồn/ngữ cảnh request |
| Tin mọi `X-Forwarded-Host` | Client có thể giả mạo host gốc | Chỉ tin trường do proxy được cấu hình kiểm soát |
| Coi `Date` là lúc client nhận response | Sai khi có mạng chậm, cache, lệch đồng hồ | Date liên quan thời điểm tạo message; đối chiếu với log/`Age` |
| Coi `Date` bằng `Last-Modified` | Hiểu sai thời điểm sửa tài nguyên và validator | Hai trường mô tả hai sự kiện khác nhau |
| Dùng `Server` để xác thực máy chủ | Dễ bị giả mạo, proxy thay giá trị | Xác thực kết nối/đích bằng cơ chế phù hợp |
| Dùng `Server` để kết luận chính xác CVE/patch | Có thể sai phiên bản, binary hoặc origin | Đối chiếu inventory, config và kiểm tra có thẩm quyền |
| Dùng `User-Agent` làm bằng chứng danh tính | Giả mạo dễ dàng, mất kiểm soát truy cập | Dùng authentication/authorization độc lập |
| Chọn định dạng nội dung chỉ dựa trên User-Agent | Response không khớp nhu cầu thực tế | Dùng `Accept`, `Accept-Encoding` và thông tin negotiation |
| Ghi mọi chi tiết User-Agent vào log vô hạn | Tăng rủi ro fingerprinting/privacy | Giới hạn thu thập, truy cập và thời gian lưu |
| Tự đặt `Host` trong HTTP/2 như cú pháp HTTP/1.1 bất chấp `:authority` | Trường xung đột, vi phạm quy tắc giao thức | Dùng API client/gateway tuân thủ HTTP/2/3 |

## 12. Bài tập thực hành có lời giải

### Tình huống A — Virtual host và kiểm tra request

~~~http
GET /orders HTTP/1.1
Host: shop.example
HOST: admin.example

~~~

**Câu hỏi:** Server có thể chọn `shop.example` vì đó là dòng đầu không?

**Lời giải:** Không. Đây là **hai dòng cùng tên `Host`** trong HTTP/1.1. Server phải từ chối bằng `400 Bad Request`. Khác biệt hoa–thường không tạo ra hai trường độc lập.

### Tình huống B — Host và Origin

~~~http
POST /api/payment HTTP/1.1
Host: payments.example
Origin: https://store.example
Content-Length: 0

~~~

**Câu hỏi:** Request được gửi tới host nào theo HTTP/1.1? `Origin` có nghĩa request phải được định tuyến đến `store.example` không?

**Lời giải:** Authority đích là `payments.example` theo `Host` và request-target. `Origin` khai báo ngữ cảnh nguồn; nó không thay thế authority đích. Server vẫn cần áp dụng quy tắc bảo mật/CORS phù hợp, không tin `Origin` như xác thực người dùng.

### Tình huống C — Date và Last-Modified

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Fri, 27 Nov 2026 11:30:00 GMT
Cache-Control: max-age=120
~~~

**Câu hỏi:** Có mâu thuẫn vì `Last-Modified` sớm hơn `Date`? Có thể kết luận bản lưu luôn fresh trong 120 giây thực tế kể từ lúc thiết bị nhận được response không?

**Lời giải:** Không có mâu thuẫn: tài nguyên được sửa trước khi response được tạo. `max-age=120` là chỉ thị cache cần được áp dụng theo mô hình tuổi/freshness; phải cân nhắc `Date`, `Age`, thời điểm đo và các điều kiện khác, không lấy thời điểm nhận để kết luận giản đơn.

### Tình huống D — Server header có chứng minh phiên bản?

~~~http
HTTP/1.1 200 OK
Server: ExampleProxy/3.0
Content-Length: 0

~~~

**Câu hỏi:** Có thể kết luận origin ứng dụng chạy chính xác `ExampleProxy 3.0` và có một lỗi bảo mật của bản đó không?

**Lời giải:** Không. `Server` chỉ là dữ liệu tự khai báo ở response, có thể được proxy thay hoặc ẩn. Kiểm tra deployment inventory, patch level và hệ thống thực tế trước khi đưa ra kết luận.

### Tình huống E — User-Agent có xác thực người dùng không?

~~~http
GET /admin HTTP/1.1
Host: api.example
User-Agent: InternalAdminClient/1.0

~~~

**Câu hỏi:** Vì giá trị nói `InternalAdminClient`, server có thể bỏ xác thực không?

**Lời giải:** Không. Client có thể tự đặt chuỗi này. Quyền truy cập phải dựa vào cơ chế auth và authorization được kiểm tra, không dựa trên `User-Agent`.

### Tình huống F — Phiên bản HTTP thay đổi

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /health
user-agent: TrainingClient/1.0
~~~

**Câu hỏi:** Đây có phải header HTTP/1.1 thiếu `Host` không?

**Lời giải:** Không. Đây là biểu diễn logic của field block HTTP/2 hoặc HTTP/3; pseudo-header `:authority` mang thông tin authority theo quy tắc giao thức. Không áp đặt hình thức start-line/`Host` bắt buộc của HTTP/1.1 lên bản biểu diễn này.

### Tình huống G — Thời điểm đáng tin để đối soát

Một response đi qua CDN có `Date` là `09:00 GMT` và client nhận lúc `09:08 GMT`; `Age` cho biết `450` giây.

**Câu hỏi:** Có nên ghi response được tạo lúc `09:08 GMT` chỉ vì đó là thời điểm client nhận không?

**Lời giải:** Không. `Date` liên quan thời điểm tạo thông điệp, `Age` giúp ước tính tuổi ở cache, còn thời điểm nhận của client là sự kiện khác. Nếu cần audit, hãy sử dụng log có đồng bộ thời gian và dữ liệu hạ tầng đáng tin, đối chiếu cache theo quy tắc RFC 9111.

## 13. Checklist đọc nhanh bốn trường

Khi nhìn một request hoặc response trong browser developer tools, curl, proxy log hoặc Java HTTP client, hãy tự hỏi:

1. **`Host` / `:authority`:** Request dùng giao thức gì? Authority đích nào được yêu cầu? Có host/port trùng lặp, sai cú pháp hoặc không thuộc allowlist không? Proxy đã viết lại authority chưa?
2. **`Date`:** Đây là thời điểm **tạo** hay thời điểm **nhận**? Đồng hồ có đáng tin không? Có CDN/cache và `Age` không? Có đang nhầm với `Last-Modified` hoặc `Expires` không?
3. **`Server`:** Ai có thể đã thêm/sửa trường này? Nó mô tả proxy hay origin? Có chứng cứ độc lập về phần mềm/phiên bản không?
4. **`User-Agent`:** Giá trị là tự khai báo hay đã được chứng thực bằng một cơ chế khác? Logic ứng dụng có phụ thuộc vào nó cho auth, content negotiation hoặc bot detection không?
5. **Ngữ cảnh toàn thông điệp:** URL, method, status, các `Accept*`/`Content-*`, body, cache và phiên bản HTTP có khớp với diễn giải của bạn không?

**Điểm mấu chốt:** `Host` giúp HTTP tìm đúng đích nhưng vẫn là đầu vào cần xác thực; `Date` là tín hiệu thời gian hữu ích chứ không phải chứng thực thời gian; `Server` và `User-Agent` là thông tin phần mềm tự khai báo. Đọc chúng cùng request-target, status, representation, proxy, cache và lớp kết nối mới giúp phân tích request–response chính xác.

## 14. Tham chiếu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): quy tắc chung về HTTP fields, target URI, Date/Server/User-Agent, cache-related fields và ngữ nghĩa request–response.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): trường `Host`, request target dạng origin-form/absolute-form, định tuyến và kiểm tra request không hợp lệ.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `:authority`, pseudo-header, tên field chữ thường và ánh xạ ngữ nghĩa HTTP.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): biểu diễn field, pseudo-header và cách truyền trong HTTP/3.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Date`, `Age`, freshness, cache directives và cách tính tuổi response.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): tra cứu tên trường và tài liệu quy phạm tương ứng.
