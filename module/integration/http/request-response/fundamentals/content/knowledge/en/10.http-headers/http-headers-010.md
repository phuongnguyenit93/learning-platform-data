# Connection và các trường chỉ có ý nghĩa trên một chặng

Một HTTP request có thể đi thẳng từ client tới server, nhưng cũng có thể lần lượt qua forward proxy, reverse proxy, gateway, load balancer hoặc CDN. Những thành phần trung gian này không nhất thiết dùng chung **một kết nối HTTP**. Vì thế, ta cần phân biệt thông tin dành cho **bên xử lý thông điệp cuối cùng** với thông tin chỉ có ý nghĩa đối với **hai bên đang trao đổi trên kết nối hiện tại**.

Trong HTTP/1.1, trường `Connection` là cơ chế quan trọng để chỉ ra **tùy chọn kết nối** và **tên những trường chỉ dành cho một chặng (hop-by-hop)**. Một proxy không được vô tư chuyển tiếp các tùy chọn ấy sang chặng kế tiếp. Mặt khác, nếu coi tất cả trường liên quan truyền tải là hop-by-hop và xóa tùy tiện, proxy cũng có thể làm hỏng framing, cache hoặc xác thực.

Bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, nhằm hiểu đầy đủ hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối. Kiến thức về `Connection` sẽ giúp bạn đọc đúng HTTP/1.1, phân tích lỗi proxy, xử lý khác biệt HTTP/2–HTTP/3 và nhận diện các rủi ro như request smuggling.

Sau bài học, bạn có thể:

- Phân biệt **hop**, **kết nối**, **request–response** và **thông tin end-to-end**.
- Giải thích cú pháp và phạm vi hiệu lực của `Connection`, `close`, `keep-alive` và tên trường được liệt kê trong `Connection`.
- Nêu cách proxy phải xử lý các trường connection-specific trước khi chuyển tiếp message.
- Phân biệt `Keep-Alive`, `Upgrade`, `TE`, `Transfer-Encoding`, `Trailer`, `Content-Length` và `Content-Encoding`.
- So sánh cơ chế kết nối HTTP/1.1 với HTTP/2 và HTTP/3, gồm ngoại lệ `TE: trailers`.
- Áp dụng nguyên tắc framing an toàn khi gặp `Transfer-Encoding` cùng `Content-Length` hoặc các giá trị mâu thuẫn.
- Thực hành đọc/trích xuất connection options bằng Java và giải các tình huống proxy thực tế.

## 1. “Một chặng” trong HTTP là gì?

Hãy hình dung luồng sau:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTP connection A"| P["Reverse proxy"]
    P -->|"HTTP connection B"| O["Origin server"]
    O -->|"Response trên B"| P
    P -->|"Response trên A"| C
~~~

Trong sơ đồ, client kết nối với proxy qua **kết nối A**; proxy kết nối origin qua **kết nối B**. Đây là hai chặng HTTP khác nhau, dù hai message có thể đại diện cho cùng một hoạt động nghiệp vụ.

- Trên chặng A, proxy là **bên nhận** request từ client.
- Trên chặng B, proxy trở thành **bên gửi** request tới origin.
- Ở chiều response, origin trả qua chặng B, rồi proxy tạo/chuyển response qua chặng A.
- Mỗi chặng có thể dùng phiên bản giao thức và cơ chế kết nối khác nhau: chẳng hạn client ↔ proxy dùng HTTP/2, còn proxy ↔ origin dùng HTTP/1.1.

Một **hop** không đồng nghĩa với một gói TCP hay một lần đọc byte từ socket. Một kết nối HTTP/1.1 có thể chở nhiều request–response tuần tự; HTTP/2 và HTTP/3 có khả năng multiplex nhiều stream. Cũng không nên coi toàn bộ hệ thống có một “kết nối từ trình duyệt tới backend” nếu proxy đã kết thúc giao thức ở giữa.

### 1.1. End-to-end và hop-by-hop

| Tiêu chí | Thông tin end-to-end | Thông tin hop-by-hop / connection-specific |
|---|---|---|
| Đối tượng sử dụng chính | Bên có vai trò xử lý nội dung hoặc ngữ nghĩa thông điệp qua nhiều hop | Hai đầu của kết nối HTTP **hiện tại** |
| Mục đích | Mô tả request, response, representation, cache, xác thực... | Điều khiển tùy chọn kết nối, transfer coding, nâng cấp giao thức ở chặng đó |
| Khi có proxy | Giữ nguyên ngữ nghĩa theo quy tắc HTTP và vai trò của proxy; một số trường có thể được xử lý/biến đổi hợp lệ | Không chuyển tiếp nguyên trạng sang hop khác |
| Ví dụ | `Accept`, `Content-Type`, `ETag`, `Cache-Control` | `Connection`, tùy chọn được nó nêu, và các trường connection-specific như `Keep-Alive`, `Upgrade` |

**“End-to-end” không có nghĩa proxy bị cấm đụng vào trường đó trong mọi trường hợp.** Ví dụ proxy/cache có thể xử lý `Cache-Control` hoặc biến đổi representation khi được phép. Ý chính là chúng **không bị loại chỉ vì liên quan kết nối hiện tại**. Ngược lại, `Connection` không phải metadata của tài nguyên mà origin phải nhận nguyên văn từ client.

## 2. `Connection`: cú pháp, connection option và phạm vi

Theo HTTP/1.1, `Connection` có giá trị là **danh sách các connection options**, cách nhau bằng dấu phẩy:

~~~http
Connection: close
~~~

~~~http
Connection: keep-alive, X-Hop-Trace
X-Hop-Trace: edge-17
~~~

Các mục `close`, `keep-alive`, `X-Hop-Trace` là **token**. Tên option được xử lý **không phân biệt hoa–thường**; `Connection: Close` và `Connection: close` mang cùng tên option. Tuy vậy, không nên hạ chữ mọi giá trị của mọi HTTP field: các credentials, entity tag và một số tham số có quy tắc riêng.

Hai dạng cần phân biệt trong `Connection`:

1. **Tùy chọn kết nối có ngữ nghĩa xác định**, ví dụ `close`.
2. **Tên một trường chỉ dành cho hop hiện tại**; sender nêu tên đó để recipient/intermediary biết phải loại nó khi chuyển tiếp, ví dụ `X-Hop-Trace`.

Trong ví dụ trên, `X-Hop-Trace` **không tự trở thành một chuẩn HTTP**. Đây chỉ là một field minh họa được sender chủ động đánh dấu là riêng của kết nối hiện tại.

### 2.1. Connection liệt kê tên field, không chép giá trị của field

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Debug-Hop, close
X-Debug-Hop: edge-only
Accept: application/json

~~~

`Connection` chứa **tên `X-Debug-Hop`**, còn giá trị `edge-only` nằm trong dòng field riêng. Khi proxy xử lý việc forward, nó phải nhận biết tên được chỉ định và loại trường tương ứng. Không thể hiểu `Connection` là danh sách “các giá trị cần forward”.

### 2.2. Tên trường có thể viết hoa–thường khác nhau

~~~http
Connection: x-debug-hop
X-Debug-Hop: edge-only
~~~

Hai cách viết vẫn trỏ tới **cùng một field name**. Nếu proxy chỉ tìm chuỗi `"x-debug-hop"` bằng phép so sánh phân biệt hoa–thường, nó có thể bỏ sót trường cần loại. Tên trường HTTP không phân biệt hoa–thường ở cả HTTP/1.1 lẫn ngữ nghĩa HTTP/2/3; riêng HTTP/2/3 yêu cầu **truyền tên trường bằng chữ thường**.

### 2.3. Nhiều field line Connection

Trong HTTP/1.1, `Connection` có cú pháp danh sách:

~~~http
Connection: keep-alive
connection: X-Hop-Trace, TE
~~~

Một parser/gateway phải xem xét **toàn bộ giá trị Connection hợp lệ**, không chỉ lấy `firstValue` của một dòng. Với Connection token list, parser có thể tách theo dấu phẩy và kiểm tra từng token theo ngữ pháp; việc đó **không** có nghĩa mọi HTTP header đều có thể tách bằng dấu phẩy. Chẳng hạn `Set-Cookie` có ngoại lệ quan trọng.

### 2.4. Không được dùng Connection để đánh dấu tùy tiện field end-to-end

Sender **không được tạo** connection option trùng với tên field vốn dành cho mọi recipient của thông điệp, chẳng hạn `Content-Type`, `Authorization` hoặc `Host` trong một request bình thường.

Ví dụ đáng ngờ:

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN

~~~

Đây **không phải mẫu request nên tạo**. Nó có thể gây xử lý không nhất quán khi một proxy loại `Authorization` nhưng tầng khác vẫn tính rằng request đã được xác thực. Gateway nên áp dụng validation chặt và **từ chối message bất thường** thay vì tự xây quy tắc “ưu tiên giữ/bỏ tùy hứng” đối với trường bảo mật.

## 3. Quy tắc quan trọng nhất: intermediary phải làm gì trước khi forward?

Đối với HTTP/1.1, khi một intermediary chuyển tiếp message, nó phải thực hiện theo ngữ nghĩa `Connection`:

1. **Đọc và parse `Connection`** của message nhận vào, kể cả khi có nhiều field line.
2. **Xác định mọi connection option** trong danh sách và các tên field mà chúng nêu.
3. **Loại các field có tên được liệt kê**, cùng với trường `Connection` nhận được, trước khi chuyển tiếp.
4. **Xử lý các trường connection-specific đã được biết** và cách đóng khung ở hop nhận, không đơn giản sao chép chúng sang hop kế tiếp.
5. Nếu cần gửi các tùy chọn kết nối mới, **tạo lại cho hop đầu ra** theo phiên bản và khả năng của hai bên trên hop đó.

### 3.1. Ví dụ loại field qua reverse proxy

Message client → proxy:

~~~http
GET /inventory HTTP/1.1
Host: api.example
Connection: X-Trace-Hop, keep-alive
X-Trace-Hop: edge-17
Accept: application/json
User-Agent: LessonClient/1.0

~~~

Một request **có thể** được proxy gửi tới origin như:

~~~http
GET /inventory HTTP/1.1
Host: api.example
Accept: application/json
User-Agent: LessonClient/1.0

~~~

`Connection` và `X-Trace-Hop` đã bị bỏ vì chúng dành cho kết nối client–proxy. `Accept` vẫn có ý nghĩa đối với biểu diễn client muốn nhận. `Host` ở ví dụ được giữ theo cách cấu hình gateway cụ thể; một reverse proxy khác có thể phải sinh lại authority đúng cho upstream theo quy tắc định tuyến. **Không dùng ví dụ để suy proxy luôn copy nguyên `Host`.**

### 3.2. Vì sao phải loại cả tên Connection?

Giả sử proxy bỏ `X-Trace-Hop` nhưng vẫn chuyển tiếp:

~~~http
Connection: X-Trace-Hop
~~~

Origin hoặc proxy kế tiếp có thể hiểu connection option ấy là tùy chọn dành cho **kết nối mới**, mặc dù nó vốn chỉ áp dụng cho kết nối trước. Đây là lỗi **rò rỉ metadata hop**. Vì vậy proxy phải loại `Connection` nhận được rồi tự phát sinh field thích hợp nếu giao thức đầu ra cần.

### 3.3. Không được chỉ “xóa Transfer-Encoding” rồi forward nguyên byte

Giả sử đầu vào HTTP/1.1 là chunked. Proxy nhận:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

~~~

Nếu proxy đơn giản xóa dòng `Transfer-Encoding` nhưng vẫn giữ các byte `5`, `0` và CRLF của chunked ở đầu ra không khai báo chunked, bên nhận có thể hiểu sai content hoặc ranh giới thông điệp.

Intermediary phải **parse framing đầu vào**, khôi phục content theo quy tắc, rồi **tạo framing hợp lệ cho hop đầu ra**. Việc lọc header và việc chuyển đổi byte/framing là hai thao tác liên quan nhưng **không thể thay thế nhau**.

## 4. Quản lý kết nối HTTP/1.1: mặc định persistent và tùy chọn close

### 4.1. Một kết nối, nhiều request–response

HTTP/1.1 mặc định dùng **persistent connection** khi điều kiện giao thức cho phép, nhờ vậy nhiều request–response có thể chia sẻ cùng kết nối transport mà không cần thiết lập lại cho mỗi request.

~~~text
Client                         Server
  |------ GET /a ------------->|  Connection A
  |<----- 200 /a --------------|
  |------ GET /b ------------->|  Vẫn Connection A
  |<----- 200 /b --------------|
  |------ GET /c ------------->|  Có thể vẫn A
  |<----- 200 /c --------------|
~~~

Điều kiện quan trọng: các bên phải biết **message hiện tại kết thúc ở đâu**. Nếu một response không có cách phân định content rõ ràng ngoài việc đóng kết nối, kết nối đó không thể được giữ để đọc response tiếp theo như bình thường.

### 4.2. `Connection: close` nói gì?

Request:

~~~http
GET /reports HTTP/1.1
Host: api.example
Connection: close

~~~

hoặc response:

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 5

hello
~~~

`close` báo rằng **kết nối hiện tại sẽ không được duy trì cho các request bổ sung sau message tương ứng**. Bên nhận không nên gửi request mới trên kết nối đã được báo sẽ đóng. Nó không có nghĩa phải ngắt kết nối ngay lập tức trước khi gửi/đọc hết body; vẫn phải truyền message đúng framing.

Một response có `Connection: close` cũng không có nghĩa “đóng phiên đăng nhập” hay “xóa cookie”: quản lý **kết nối HTTP** khác quản lý **session ứng dụng**.

### 4.3. `Connection: keep-alive` có bắt buộc trong HTTP/1.1?

Không. **HTTP/1.1 đã mặc định persistent** trong điều kiện hợp lệ, nên client không cần thêm `Connection: keep-alive` cho từng request để yêu cầu duy trì kết nối.

~~~http
GET /items HTTP/1.1
Host: api.example

~~~

Request trên vẫn có thể được xử lý trên một kết nối persistent. `Connection: keep-alive` là dấu vết thường thấy từ các cơ chế tương thích HTTP/1.0 và một số triển khai cũ. Không suy “không thấy keep-alive → mỗi request sẽ có một TCP connection”.

### 4.4. `Keep-Alive`: tham số thời gian/số request mang tính tương thích

Một số hệ thống HTTP/1.x gửi:

~~~http
Connection: keep-alive
Keep-Alive: timeout=5, max=100
~~~

Những tham số này là **thông tin theo cơ chế triển khai/lịch sử**, không phải lời hứa chung được mọi HTTP/1.1 client/server bắt buộc tuân thủ. Kết nối vẫn có thể bị đóng bởi server, proxy, network, idle timeout, restart, hoặc policy bảo mật.

`Keep-Alive` được xem là connection-specific và không được chuyển nguyên vào HTTP/2/3. Đừng dùng giá trị `timeout=5` để suy browser sẽ tồn tại đúng năm giây hay request thứ 101 chắc chắn thất bại.

### 4.5. HTTP/1.0 khác ở điểm nào?

HTTP/1.0 lịch sử thường đóng kết nối sau mỗi response trừ khi đôi bên thỏa thuận cơ chế giữ kết nối tương thích. Các triển khai và proxy HTTP/1.0 cũ không phải lúc nào cũng hiểu đầy đủ `Connection`, nên việc truyền các tùy chọn keep-alive qua trung gian cần cẩn trọng.

Đối với hệ thống mới, hãy dựa trên đặc tả giao thức và hành vi của client/server thực dùng, thay vì áp đặt cách tối ưu kết nối cũ cho HTTP/2/3.

## 5. Những field thường gặp quanh Connection

Các trường sau hay xuất hiện trong việc điều khiển một chặng hoặc mô tả quá trình truyền:

| Field/giá trị | Vai trò chính | Ghi chú khi có proxy hoặc đổi phiên bản |
|---|---|---|
| `Connection` | Khai báo connection options và tên field connection-specific | Chỉ HTTP/1.x; phải loại khi forward sang hop khác |
| `Connection: close` | Đề nghị chấm dứt duy trì kết nối sau message hiện tại | Không phải thời hạn sống của user session |
| `Keep-Alive` | Tham số giữ kết nối trong một số cơ chế HTTP/1.x | Không phải header end-to-end; không hợp lệ trong HTTP/2/3 |
| `Proxy-Connection` | Header tương thích **phi chuẩn** từng được một số client/proxy sử dụng | Không dựa vào nó để thay `Connection`; nên loại ở gateway |
| `Upgrade` | Đề nghị nâng cấp protocol trên kết nối HTTP/1.1 | Cần `Connection: Upgrade` trong trao đổi liên quan; không chuyển nguyên sang HTTP/2/3 |
| `TE` | Client nói về transfer-coding/trailer mà nó có thể chấp nhận trong ngữ cảnh giao thức | Connection-specific ở HTTP/1.1; HTTP/2/3 chỉ cho ngoại lệ request `TE: trailers` |
| `Transfer-Encoding` | Các transfer coding áp dụng để truyền content HTTP/1.1, ví dụ `chunked` | Phải xử lý framing; `Transfer-Encoding: chunked` bị cấm ở HTTP/2/3 |
| `Trailer` | Khai báo **tên field dự kiến trong phần trailer** | **Không đồng nghĩa** với `TE` hoặc bản thân trailer section; xử lý theo quy tắc trailer riêng |

**Tránh một kết luận sai:** “Hễ field có liên quan HTTP transport thì cứ xóa nó”. `Content-Length` cũng phục vụ framing nhưng không được xử lý như một tùy chọn connection-specific có thể bỏ đi mà không xét body. `Content-Encoding` mô tả **representation coding** và thường cần được giữ để client giải mã content đúng.

### 5.1. `Proxy-Connection` không thay thế Connection của chuẩn

Ví dụ có thể thấy ở môi trường cũ:

~~~http
Proxy-Connection: keep-alive
~~~

`Proxy-Connection` là cách làm ngoài chuẩn từng xuất hiện trong hệ sinh thái proxy. **Đừng tự tạo** nó trong client hiện đại như một phần của HTTP chuẩn. Gateway cần xử lý an toàn những field connection-specific lỗi thời, không để chúng lọt qua tới origin như dữ liệu ứng dụng.

### 5.2. `Proxy-Authorization` và `Proxy-Authenticate` cần xử lý theo scope xác thực

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="forward-proxy"
Content-Length: 0

~~~

Với proxy yêu cầu xác thực, client có thể dùng `Proxy-Authorization` theo scheme của proxy. Đây là cơ chế **xác thực với proxy**, khác `Authorization` dành cho origin.

Đừng giản lược thành quy tắc “hai field proxy-auth lúc nào cũng nằm trong `Connection` và chỉ cần xóa”. Một chuỗi proxy phối hợp có thể có quy tắc chuyển tiếp credential/challenge riêng theo đặc tả authentication. Nguyên tắc quan trọng là **không vô tình chuyển proxy credentials sang bên nhận không được phép** và không mặc định một header được tin chỉ vì nó có chữ `Proxy`.

## 6. `Upgrade`: đổi giao thức trên kết nối HTTP/1.1

HTTP/1.1 có cơ chế đề nghị đổi protocol trên kết nối hiện tại. Trường `Upgrade` gắn với một kết nối cụ thể; do đó nó đi cùng connection option `Upgrade`:

~~~http
GET /chat HTTP/1.1
Host: server.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Nếu chấp nhận handshake WebSocket theo quy tắc tương ứng, server có thể trả:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

Đây là một **ví dụ handshake WebSocket HTTP/1.1** theo các giá trị minh họa chuẩn. Sau `101` hợp lệ, hai phía chuyển sang xử lý byte của protocol mới theo handshake đã thỏa thuận.

Chú ý:

- `Upgrade` **không phải** `Location`: nó không yêu cầu client gửi request mới tới một URI khác.
- `Connection: Upgrade` xác định `Upgrade` là field có phạm vi trên **hop hiện tại**.
- Intermediary không được forward `Upgrade` nguyên trạng qua một kết nối không hỗ trợ nâng cấp; nếu nó chủ động tham gia bridge/nâng cấp phải thực hiện đúng giao thức tương ứng.
- WebSocket trên HTTP/2 có cơ chế khác (mở rộng `CONNECT` khi được hỗ trợ), không phải sao chép handshake HTTP/1.1 chứa `Connection` và `Upgrade`.

`101 Switching Protocols` cần được đọc cùng `Upgrade` và điều kiện handshake, không phải mọi request có `Upgrade` đều thành công.

## 7. `TE`, `Transfer-Encoding` và `Trailer`: ba khái niệm khác nhau

Các tên này gần giống nhau nhưng tác động lên ba phần khác nhau của việc truyền HTTP.

| Trường/khái niệm | Ý nghĩa | Câu hỏi nó trả lời |
|---|---|---|
| `TE` | Request field nói bên nhận chấp nhận transfer coding/trailer theo quy tắc của hop | “Ở chặng này bên nhận hỗ trợ gì?” |
| `Transfer-Encoding` | Thông báo transfer coding **đang được dùng** khi truyền message HTTP/1.1 | “Message được đóng khung/chuyển qua hop này như thế nào?” |
| `Trailer` | Nêu **tên các field dự kiến** ở trailer section | “Sau content có thể có những field nào?” |
| **Trailer section** | Phần field nằm **sau content** theo cấu trúc message áp dụng | “Metadata nào xuất hiện sau content?” |
| `Content-Encoding` | Content coding áp dụng lên **biểu diễn** như gzip/Brotli | “Muốn đọc dữ liệu biểu diễn phải giải mã gì?” |

### 7.1. Request dùng TE trong HTTP/1.1

~~~http
GET /stream HTTP/1.1
Host: api.example
Connection: TE
TE: trailers

~~~

`TE: trailers` nói client sẵn sàng chấp nhận các trailer fields theo ngữ nghĩa của `TE`. Trong HTTP/1.1, sender dùng `TE` cũng phải gửi connection option `TE` để ngăn thông tin này bị các proxy không hiểu chuyển tiếp nhầm sang hop khác.

**Không nhầm `TE: trailers` với `Transfer-Encoding: chunked`:** một trường nói về khả năng/chấp nhận, trường kia thông báo phương thức truyền thực tế ở HTTP/1.1. `TE` cũng không phải `Accept-Encoding`, vì `Accept-Encoding` nói về content coding của biểu diễn, không phải transfer coding của hop.

### 7.2. Response HTTP/1.1 truyền chunked và trailer

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Example-Checksum

5
hello
0
Example-Checksum: demo123

~~~

Đây là **biểu diễn văn bản của message chunked**; trên wire, các dòng được phân cách bằng CRLF đúng cú pháp HTTP/1.1. Body logic là năm byte ASCII `hello`. Giá trị `5` là chunk-size, `0` chấm dứt các chunk; `Example-Checksum` là một trailer field minh họa, **không phải checksum chuẩn đã được xác minh**.

Phân biệt:

1. `Transfer-Encoding: chunked` báo cách đóng khung byte trên hop HTTP/1.1 này.
2. `Trailer: Example-Checksum` báo tên field dự kiến ở phần trailer.
3. `Example-Checksum: demo123` nằm **sau chunk kích thước 0**; ứng dụng có thể diễn giải theo hợp đồng riêng.
4. Một proxy chuyển đổi sang HTTP/2/3 phải dùng cấu trúc message/stream hợp lệ của phiên bản đích, **không** giữ nguyên chunk markers.

Không được dùng trailer để âm thầm gửi các field quan trọng cho framing, routing, authentication hoặc quyết định cách xử lý content khi protocol không cho phép. Đặc biệt, không đặt `Content-Length`, `Host` hoặc `Authorization` vào trailer rồi mong hệ thống coi chúng như field ở đầu message.

### 7.3. `Trailer` không phải lúc nào cũng là “hop-only header”

`Trailer` là field **khai báo tên field dự kiến xuất hiện trong trailer section**. Nó có ngữ nghĩa riêng và không giống `Connection`; không thể suy rằng tất cả header về trailer đều là connection-specific và phải xóa vô điều kiện.

Khi proxy hỗ trợ trailer, nó cần xử lý và chuyển tiếp trailer theo quy tắc và khả năng của hop đích. Khi chuyển đổi phiên bản hoặc không hỗ trợ, gateway phải quyết định rõ việc giữ/bỏ metadata phù hợp tiêu chuẩn; tuyệt đối không nhập nhằng trailer với các field quyết định framing/auth đã được xử lý ở đầu message.

## 8. `Transfer-Encoding` và `Content-Length`: điều gì quyết định ranh giới message?

**Message framing** nói về cách recipient biết byte nào thuộc thông điệp hiện tại. Trong HTTP/1.1, điều này đặc biệt quan trọng vì cùng một kết nối có thể tiếp tục mang thông điệp kế tiếp.

### 8.1. Content-Length

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

Với `200` thông thường và không có transfer coding, `Content-Length: 5` xác định số byte content là 5. Nó **không đếm** status line, headers hoặc CRLF giữa header và body.

`Content-Length` không phải trường “chỉ có ý nghĩa trên một chặng” theo kiểu tên field nằm trong `Connection`. Nếu intermediary biến đổi body, nó phải đảm bảo `Content-Length` và framing đầu ra **phù hợp byte thực gửi**. Nếu message không có content theo method/status, quy tắc `Content-Length` có ngoại lệ riêng; ví dụ response `204 No Content` không được chứa `Content-Length`.

### 8.2. Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

~~~

Ở đây ranh giới content được xác định bằng chunked coding của HTTP/1.1, chứ không phải `Content-Length`. Một intermediary phải giải mã/đọc đúng các chunk rồi tạo framing đầu ra phù hợp.

**Không phát sinh `Transfer-Encoding: chunked` trong HTTP/2 hoặc HTTP/3.** Giao thức mới dùng DATA frames/streams để vận chuyển content.

### 8.3. Cả Transfer-Encoding và Content-Length trong cùng message

Một message đáng ngờ:

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

5
hello
0

~~~

Sender **không được** tạo message có cả `Transfer-Encoding` và `Content-Length`. Đây là dấu hiệu quan trọng của khả năng **HTTP request smuggling hoặc response splitting**: một proxy có thể xác định ranh giới theo chunked trong khi origin khác lại theo Content-Length.

Theo quy tắc HTTP/1.1, `Transfer-Encoding` có mức ưu tiên về framing khi cả hai xuất hiện, nhưng **không nên diễn giải đó là “cứ chấp nhận bình thường”**. Message có nguy cơ nên bị coi là lỗi; intermediary nào vẫn chọn xử lý/forward phải tuân thủ quy tắc loại `Content-Length` nhận được, xử lý transfer coding và tạo framing nhất quán. Một gateway an toàn thường **từ chối message không rõ ràng** thay vì chuyển tiếp với hai cách hiểu cạnh tranh.

### 8.4. Content-Encoding không phải framing

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 34
~~~

Đây chỉ là các field ví dụ; nếu response thực có 34 byte gzip thì `Content-Length` mô tả độ dài **byte content đã mã hóa** trong ngữ cảnh hợp lệ. `Content-Encoding: gzip` nói muốn parse JSON phải giải nén gzip trước. Nó không cho biết kết nối có giữ lại, chunked hay đóng sau response.

Một proxy bỏ `Content-Encoding` nhưng vẫn giữ byte gzip có thể khiến client báo lỗi parse JSON. Ngược lại, proxy giải nén rồi giữ `Content-Length` cũ cũng có thể làm hỏng framing. Cả hai là lỗi khác với việc loại bỏ `Connection`.

## 9. HTTP/2 và HTTP/3: không mang Connection của HTTP/1.1

HTTP/2 và HTTP/3 giữ nhiều ngữ nghĩa HTTP quen thuộc (method, status, `Content-Type`, `Cache-Control`, `Authorization`...) nhưng dùng **field blocks, stream và frame** riêng.

| Vấn đề | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Start line | Request line/status line bằng text | Pseudo-header như `:method` và `:status` | Pseudo-header tương tự |
| Framing | `Content-Length` hoặc `Transfer-Encoding: chunked` và các quy tắc khác | DATA frames và stream | DATA frames và QUIC stream |
| Multiplex | Không multiplex stream độc lập như H2/H3 trên một kết nối | Có nhiều stream độc lập trên kết nối | Có nhiều QUIC streams trên kết nối |
| `Connection` | Dùng để khai báo connection options | **Bị cấm** trong field block | **Bị cấm** trong field block |
| `Keep-Alive`, `Proxy-Connection`, `Upgrade` | Có/được gặp trong các cơ chế H1 tương ứng | Các connection-specific fields kiểu H1 **bị cấm** | Tương tự |
| `Transfer-Encoding` | Có thể dùng transfer coding như chunked | **Bị cấm** | **Bị cấm** |
| `TE` | Connection-specific theo ngữ nghĩa H1 | Chỉ cho phép trong **request** với giá trị `trailers` | Cùng ngoại lệ request `trailers` |
| `Content-Encoding` | Representation metadata, có thể dùng gzip/br | Vẫn có thể dùng | Vẫn có thể dùng |

Ví dụ field block logic trong HTTP/2:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
accept: application/json
te: trailers
~~~

`:method` và `:authority` là **pseudo-headers**, không phải dòng start-line HTTP/1.1. `te: trailers` là ngoại lệ được cho phép; không có `connection: TE` vì `Connection` bị cấm.

### 9.1. Ví dụ HTTP/2 không hợp lệ

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
connection: keep-alive
transfer-encoding: chunked
~~~

Đây là **field block sai giao thức**. HTTP/2 endpoint phải coi message chứa các trường connection-specific bị cấm là malformed theo quy tắc HTTP/2; không “chấp nhận rồi cố chạy như HTTP/1.1”. Với HTTP/3 cũng không được gửi các trường đó.

### 9.2. Kết nối H2/H3 vẫn được quản lý, nhưng bằng cơ chế khác

Không có `Connection` không có nghĩa HTTP/2/3 không quản lý kết nối:

- HTTP/2 dùng các frame/stream, thông điệp điều khiển và cơ chế như `GOAWAY` để dừng tạo stream mới khi phù hợp.
- HTTP/3 chạy trên QUIC, quản lý connection/streams bằng giao thức riêng và các tín hiệu điều khiển tương ứng.
- Một kết nối có thể phục vụ nhiều request stream; lifetime của connection **không** được thương lượng bằng `Connection: keep-alive`.

Gateway HTTP/1.1 ↔ HTTP/2/3 phải **dịch thông điệp theo ngữ nghĩa**, lọc field bị cấm và tạo cách vận chuyển mới; không copy nguyên các dòng header của HTTP/1.1 vào field block của HTTP/2.

## 10. Proxy, security và nguy cơ xử lý không nhất quán

Sự khác biệt nhỏ trong cách proxy và origin đọc header có thể dẫn tới lỗi hoặc lỗ hổng. Cần nghĩ về ranh giới tin cậy ở **mỗi hop**, không chỉ ở client cuối.

### 10.1. Request smuggling do framing bất đồng

~~~mermaid
flowchart LR
    A["Attacker / Client"] --> B["Front proxy: cách đọc framing A"]
    B --> C["Origin: cách đọc framing B"]
    C --> D["Request kế tiếp"]
~~~

Nếu proxy A hiểu ranh giới request theo `Transfer-Encoding`, còn origin B lại tin `Content-Length` trong cùng message mâu thuẫn, dữ liệu dư có thể bị diễn giải như request tiếp theo. Đây là nguyên lý chung của nhiều dạng HTTP request smuggling.

Cách phòng vệ:

1. **Parse thông điệp đúng RFC**, từ chối các giá trị framing không hợp lệ hoặc xung đột.
2. Thống nhất cách xử lý `Content-Length` trùng/mâu thuẫn, `Transfer-Encoding`, chunked và trailer giữa các tầng.
3. Không forward byte chưa được phân định rõ, không “sửa header” nhưng giữ body encoding cũ.
4. Khi chuyển phiên bản giao thức, xử lý lại framing theo protocol đích; tránh tình huống downgrade không an toàn.
5. Kiểm thử sự đồng nhất giữa edge proxy, load balancer, gateway và origin, đặc biệt khi nâng cấp phiên bản.

### 10.2. Lạm dụng connection option để khiến proxy bỏ header nhạy cảm

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN

~~~

Đây là **request bất thường**, không phải kỹ thuật sử dụng hợp lệ của sender: `Authorization` vốn mang ngữ nghĩa tới origin. Một proxy triển khai thiếu kiểm soát có thể bỏ credentials trước khi forward, trong khi một tầng khác đưa ra quyết định dựa trên bản request ban đầu. Lỗi có thể dẫn tới kết quả không nhất quán về xác thực hoặc policy.

**Nguyên tắc:** Không dựa vào vị trí duy nhất trong pipeline để “cứu” mọi header mâu thuẫn. Gateway nên **phát hiện và từ chối** những cấu hình connection option sai chuẩn hoặc liên quan field nhạy cảm, đồng thời áp dụng quy tắc loại hop-by-hop khi thực sự forward message hợp lệ.

### 10.3. Host, Authorization, Cookie và Cache-Control không phải connection options mặc định

Những trường này có thể cần đi qua nhiều hop để origin/cache hoạt động đúng:

- `Host` / `:authority` xác định đích request; gateway có thể xử lý/rewrite theo định tuyến nhưng không được loại tùy tiện như `X-Hop-Trace`.
- `Authorization` chứa credentials cho origin; không biến thành field hop-only chỉ vì đi qua proxy.
- `Cookie` chứa cookie request phù hợp; vẫn chịu ranh giới bảo mật, nhưng không mặc định mang tính connection-specific.
- `Cache-Control` chứa chỉ thị caching theo ngữ nghĩa request/response; không phải thời hạn sống của TCP connection.

Với proxy được ủy quyền thực hiện authentication, có thể có xử lý credentials theo hợp đồng rõ ràng. Điều đó khác hoàn toàn việc tự nhận rằng một trường là hop-by-hop và xóa trước mọi backend.

### 10.4. Forwarded và X-Forwarded-* là một vấn đề tin cậy khác

`Forwarded` hoặc các trường phi chuẩn như `X-Forwarded-For`, `X-Forwarded-Host` có thể mô tả thông tin của client khi đã qua proxy. Chúng **không tự trở thành đáng tin** vì tên có chữ “Forwarded”, và cũng không mặc định là connection-specific giống `Connection`.

Ứng dụng chỉ nên tin giá trị do **proxy thuộc danh sách tin cậy** tạo/chuẩn hóa, sau khi loại giá trị do client bên ngoài có thể giả mạo. Đây là vấn đề **trust boundary**, không phải cú pháp token trong `Connection`.

## 11. Thực hành Java 11+: phân tích connection options (không forward mạng)

Ví dụ dưới đây mô phỏng một request HTTP/1.1 đã được parser chấp nhận; dùng `HttpHeaders` để tra cứu field name không phân biệt hoa–thường và nhận diện các field mà proxy cần loại trước khi forward.

> **Giới hạn:** Đây là minh họa **phân loại tên field**, không phải proxy có thể đưa vào production. Mã này **không thực hiện việc forward, giải mã chunked, kiểm tra Host/Content-Length/Transfer-Encoding, hay kiểm tra toàn bộ ngữ pháp HTTP**. Gateway thật phải thực hiện các bước đó trước khi phát message mới.

~~~java
import java.net.http.HttpHeaders;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class ConnectionOptionsDemo {
    public static void main(String[] args) {
        HttpHeaders incoming = HttpHeaders.of(
            Map.of(
                "Connection", List.of(
                    "keep-alive, X-Hop-Trace",
                    "TE"),
                "X-Hop-Trace", List.of("edge-17"),
                "TE", List.of("trailers"),
                "Accept", List.of("application/json"),
                "Content-Type", List.of("application/json")
            ),
            (name, value) -> true
        );

        // Các connection options được token hóa theo cú pháp danh sách.
        Set<String> connectionOptions = new LinkedHashSet<>();
        for (String line : incoming.allValues("connection")) {
            Arrays.stream(line.split(","))
                .map(String::trim)
                .filter(token -> !token.isEmpty())
                .map(token -> token.toLowerCase(Locale.ROOT))
                .forEach(connectionOptions::add);
        }

        // Các field connection-specific thường gặp ở HTTP/1.1.
        // Chỉ dùng để minh họa quyết định lọc tên field.
        Set<String> hopNames = new LinkedHashSet<>(
            Set.of("connection", "keep-alive", "proxy-connection",
                   "transfer-encoding", "upgrade", "te"));
        hopNames.addAll(connectionOptions);

        System.out.println("Connection options: " + connectionOptions);
        incoming.map().forEach((name, values) -> {
            String normalized = name.toLowerCase(Locale.ROOT);
            if (hopNames.contains(normalized)) {
                System.out.println("REMOVE / PROCESS: " + name);
            } else {
                System.out.println("NOT REMOVED AS HOP-ONLY: " + name);
            }
        });
    }
}
~~~

Trong ví dụ, `Connection` nêu `X-Hop-Trace` và `TE`, nên chúng được đánh dấu cần **loại/xử lý như thông tin của hop nhận**. `Accept` và `Content-Type` không nằm trong danh sách, nên **không bị loại chỉ vì là header**.

Đừng sao chép code trên vào proxy sản xuất:

- `String.split(",")` ở đây chỉ minh họa **danh sách token của `Connection`**; không dùng chung cho mọi HTTP field. Parser thật còn phải xác thực token, giới hạn kích thước và xử lý malformed input.
- `HttpHeaders.of` không chứng minh các byte wire đã được parse hợp lệ; dữ liệu đầu vào đang được mô phỏng.
- Khi incoming dùng `Transfer-Encoding`, gateway cần **giải mã framing** và **tái đóng khung**, không chỉ loại tên field.
- Khi message chứa `Connection: Authorization`, `Connection: Host` hoặc lựa chọn đáng ngờ khác, phải áp dụng validation/rejection bảo mật thay vì máy móc remove field end-to-end.
- Không tự gắn `Connection` vào request HTTP/2/3, và không chuyển danh sách option HTTP/1.1 sang field block phiên bản mới.

### 11.1. Không tự đặt Connection bằng Java HttpClient nếu không cần

Các HTTP client hiện đại quản lý connection pool, phiên bản HTTP và framing. Java `HttpClient` có thể hạn chế việc đặt thủ công những header như `Connection`, `Host`, `Content-Length` trong một số cấu hình/phiên bản. Đừng cố “lách” hạn chế để tối ưu keep-alive; hãy dùng cấu hình client, timeout và tài liệu JDK chính thức.

Một request thông thường chỉ cần thông tin ứng dụng:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example/items"))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

HTTP client sẽ lựa chọn cơ chế kết nối/framing theo giao thức đã thương lượng với server; code ứng dụng không cần gửi `Connection: keep-alive` cho mỗi lần gọi.

## 12. Quy trình debug sự cố kết nối và proxy

### 12.1. Những điểm cần quan sát

| Triệu chứng | Trường/cơ chế cần kiểm tra | Điều có thể đã xảy ra |
|---|---|---|
| HTTP/1.1 socket bị đóng sau response | `Connection: close`, thời gian idle, framing, server policy | Bên gửi không giữ kết nối hoặc buộc đóng do lỗi |
| Response nói `keep-alive` nhưng vẫn đóng | `Keep-Alive`, proxy, network timeout | Keep-alive không phải bảo đảm kết nối sống vô hạn |
| Trace của proxy không xuất hiện ở origin | `Connection: X-Hop-Trace` | Proxy làm đúng khi bỏ field chỉ dành cho hop |
| HTTP/2 báo malformed headers | `connection`, `keep-alive`, `transfer-encoding` | Field connection-specific H1 đã bị đưa vào H2 |
| Response gzip parse JSON lỗi | `Content-Encoding`, byte body | Nhầm content coding với transfer coding hoặc proxy sửa body |
| Chunk size xuất hiện như text ở client | `Transfer-Encoding: chunked`, gateway conversion | Đã bỏ header nhưng chưa dechunk body |
| Request bị treo khi reuse connection | `Content-Length`, transfer coding, kết thúc response | Recipient chưa biết message kết thúc ở đâu |
| Gateway báo request smuggling/400 | `Transfer-Encoding` và `Content-Length` xung đột | Message framing mơ hồ và bị từ chối |
| WebSocket handshake không thành công | `Upgrade`, `Connection: Upgrade`, `101`, proxy | Một hop không hỗ trợ hoặc không forward đúng handshake |
| `TE: trailers` bị phản đối ở HTTP/2 | Giá trị `TE` hoặc field khác đi kèm | H2 chỉ cho phép request TE đúng giá trị `trailers` |
| Header Authorization mất giữa gateway và origin | `Connection` bất thường, auth middleware, proxy config | Connection option sai chuẩn hoặc lọc credentials sai |
| Cache trả dữ liệu sai biến thể | `Vary`, `Cache-Control`, `Accept-Encoding` | Lỗi caching, **không** phải vì thiếu `Connection` |

### 12.2. Thứ tự phân tích đề xuất

1. **Xác định hop đang quan sát:** client ↔ CDN, CDN ↔ gateway hay gateway ↔ origin?
2. **Xác định phiên bản HTTP mỗi hop:** HTTP/1.1, HTTP/2 hay HTTP/3? Có conversion/downgrade không?
3. **Đọc request line/status, URL và method** để hiểu ngữ cảnh; không suy tính chất message từ một header.
4. **Kiểm tra `Connection` và các option** trong HTTP/1.1; xác định field nào được nêu và phải loại.
5. **Xác minh framing đầu vào:** `Content-Length`, `Transfer-Encoding`, body bytes và trailer; từ chối mâu thuẫn nguy hiểm.
6. **Đối chiếu đầu ra của proxy:** hop-only fields đã bị loại; framing/content/authority đã được tái tạo hợp lệ?
7. **Kiểm tra lifecycle:** reuse, close, idle timeout, GOAWAY/QUIC shutdown, pool saturation.
8. **Đối chiếu các trường end-to-end:** `Content-Type`, `Content-Encoding`, `Authorization`, `Cache-Control` có giữ được ngữ nghĩa không?
9. **Ẩn credentials khi ghi log:** không in nguyên `Authorization`, `Cookie` hoặc token trong body để debug connection.

### 12.3. Đọc một transcript HTTP/1.1

~~~http
GET /products HTTP/1.1
Host: api.example
Connection: keep-alive, X-Edge-ID
X-Edge-ID: edge-3
Accept-Encoding: gzip

HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Connection: close
~~~

Đoạn này **ghép hai message và chỉ minh họa phần header của response**, chưa bao gồm content/framing hợp lệ. Phân tích:

- Request `Connection` nói về chặng mà client gửi tới; `X-Edge-ID` được đánh dấu hop-only.
- `Accept-Encoding: gzip` là sở thích **end-to-end về representation coding**, không phải tùy chọn connection.
- Response `Content-Encoding: gzip` nói byte content được mã hóa bằng gzip.
- Response `Connection: close` nói bên gửi không duy trì chặng kết nối hiện tại sau response theo ngữ nghĩa H1.
- Không thể suy browser sẽ mất session/cookie hoặc tài nguyên bị xóa chỉ từ `Connection: close`.

## 13. Bài tập tình huống có lời giải

### Bài A — Proxy nên bỏ những field nào?

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Debug-Hop
X-Debug-Hop: proxy-7
Accept: application/json

~~~

**Hỏi:** Proxy forward sang origin có giữ `X-Debug-Hop` và `Accept` không?

**Lời giải:** Nó phải loại `Connection` và `X-Debug-Hop` được Connection nêu. `Accept` vẫn mang ngữ nghĩa request end-to-end và không được bỏ chỉ vì có proxy.

### Bài B — Chữ hoa–thường trong Connection

~~~http
Connection: x-hop-id
X-Hop-ID: 123
~~~

**Hỏi:** Proxy có thể coi `x-hop-id` và `X-Hop-ID` là hai tên khác nhau không?

**Lời giải:** Không. Tên field HTTP và connection option token cần được xử lý không phân biệt hoa–thường, nên `X-Hop-ID` phải bị loại khi forward.

### Bài C — Không có Keep-Alive thì có reuse được không?

~~~http
GET /health HTTP/1.1
Host: api.example

~~~

**Hỏi:** Request này bắt buộc làm server đóng kết nối sau một response?

**Lời giải:** Không. HTTP/1.1 mặc định cho phép persistent connection khi framing/policy phù hợp. Không bắt buộc gửi `Connection: keep-alive`.

### Bài D — Connection: close có xóa phiên không?

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 5

hello
~~~

**Hỏi:** Client phải xóa cookie session sau response?

**Lời giải:** Không. `Connection: close` điều khiển **kết nối HTTP hiện tại**, không phải cookie hay phiên ứng dụng. Cookie/session tuân theo cơ chế riêng.

### Bài E — TE và Accept-Encoding

~~~http
GET /stream HTTP/1.1
Host: api.example
Connection: TE
TE: trailers
Accept-Encoding: gzip

~~~

**Hỏi:** `TE: trailers` có nghĩa client chấp nhận gzip content coding không?

**Lời giải:** Không. `TE` nói về transfer/trailer; `Accept-Encoding` mới nói về content coding gzip của biểu diễn response. Khi forward, proxy không được chuyển nguyên `Connection`/`TE` của hop này sang hop khác.

### Bài F — HTTP/2 có nhận Connection: close không?

~~~text
:status: 200
connection: close
content-type: application/json
~~~

**Hỏi:** Field block này hợp lệ không?

**Lời giải:** Không. `Connection` là field connection-specific HTTP/1.x và bị cấm trong HTTP/2 (cũng như HTTP/3). Đóng/thoát kết nối được quản lý bằng cơ chế riêng của phiên bản.

### Bài G — Ngoại lệ TE trong HTTP/2

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /stream
te: trailers
~~~

**Hỏi:** Có hợp lệ không, và có phải thêm `connection: TE` không?

**Lời giải:** `TE: trailers` là ngoại lệ được cho phép trong **HTTP/2 request**. Không thêm `Connection` vì H2 cấm field đó. Không thay giá trị `trailers` thành `gzip` để đề nghị content coding.

### Bài H — Bỏ Transfer-Encoding đã đủ chưa?

Client gửi HTTP/1.1 chunked; gateway chuyển sang HTTP/2 và chỉ xóa dòng `Transfer-Encoding` nhưng vẫn gửi các byte ASCII của chunk-size như nội dung.

**Hỏi:** Đúng hay sai?

**Lời giải:** Sai. Gateway phải **parse/dechunk** content từ HTTP/1.1 rồi gửi byte content trong H2 DATA frames theo ngữ nghĩa đúng. Không thể chuyển nguyên chunk markers thành application content.

### Bài I — Content-Length và Transfer-Encoding cùng có mặt

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100
~~~

**Hỏi:** Có nên chọn `Content-Length` để xử lý nếu origin không hỗ trợ chunked?

**Lời giải:** Không. Sender không được phát sinh message có cả hai. Đây là framing mơ hồ/nguy hiểm; gateway nên từ chối hoặc xử lý theo quy tắc RFC nghiêm ngặt, không tùy tiện chọn Content-Length. Sự bất đồng giữa proxy và origin có thể gây request smuggling.

### Bài J — Trailer khác TE

~~~http
Transfer-Encoding: chunked
Trailer: Example-Checksum
~~~

**Hỏi:** `Trailer` đã chứa checksum thực tế chưa?

**Lời giải:** Chưa. `Trailer` nêu **tên field dự kiến** sau content. Giá trị `Example-Checksum` thực sự, nếu có và hợp lệ, xuất hiện trong trailer section theo framing được sử dụng.

### Bài K — Proxy-Connection

~~~http
Proxy-Connection: keep-alive
~~~

**Hỏi:** Đây có phải cơ chế chuẩn dùng để duy trì kết nối trên HTTP/2?

**Lời giải:** Không. `Proxy-Connection` là tên phi chuẩn/lịch sử, không nên sinh trong client mới; các connection-specific field kiểu HTTP/1.1 bị cấm trong HTTP/2/3.

### Bài L — Upgrade có phải redirect?

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
~~~

**Hỏi:** Client phải gửi request mới tới `Location` nào?

**Lời giải:** Không. `101` cùng handshake Upgrade nói về **đổi protocol trên kết nối hiện tại**, không phải redirect HTTP tới URI khác. Handshake thực phải thỏa các yêu cầu giao thức liên quan.

### Bài M — Connection chỉ định Authorization

~~~http
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN
~~~

**Hỏi:** Có nên dùng cách này để yêu cầu proxy không forward token tới origin?

**Lời giải:** Không. `Authorization` mang ngữ nghĩa cho origin, không phải field connection-specific tùy ý. Đây là cách tạo message sai chuẩn và dễ gây bất đồng xác thực giữa các tầng. Nếu muốn tránh gửi token, client phải thiết kế scope/endpoint/credential policy phù hợp, không lạm dụng `Connection`.

### Bài N — Content-Encoding có bị xóa khi proxy forward?

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Length: 40
~~~

**Hỏi:** Proxy có được xóa `Content-Encoding` chỉ vì đã loại `Transfer-Encoding` không?

**Lời giải:** Không. `Content-Encoding` là metadata của biểu diễn; nếu content vẫn là gzip, client cần biết điều đó. Nếu proxy được phép biến đổi/giải nén content, nó phải cập nhật metadata, framing và các điều kiện cache/validator tương ứng.

## 14. Checklist triển khai an toàn

### 14.1. Với HTTP client

1. Để HTTP library quản lý pooling/keep-alive thay vì tự thêm `Connection: keep-alive` khi không cần.
2. Không gửi connection-specific fields của HTTP/1.x vào HTTP/2/3.
3. Đọc response `Connection: close` nếu giao thức H1 yêu cầu, nhưng không gắn nó với cookie/session.
4. Hiểu `Accept-Encoding` và `Content-Encoding` độc lập với `TE`/`Transfer-Encoding`.
5. Giới hạn timeout, tổng thời gian, số kết nối và số lần retry; không coi `Keep-Alive` là cam kết tồn tại vô hạn.

### 14.2. Với reverse proxy/gateway

1. **Parse và kiểm tra** `Connection` của message HTTP/1.1 đầu vào.
2. **Loại đúng các field được liệt kê trong Connection**, không dựa trên chữ hoa–thường; không chuyển tiếp `Connection` cũ.
3. Xử lý các field connection-specific thông dụng như `Keep-Alive`, `Proxy-Connection`, `TE`, `Transfer-Encoding`, `Upgrade` theo giao thức nhận/gửi.
4. **Parse framing trước khi forward**; reject các trường hợp mâu thuẫn đáng ngờ, đặc biệt `Content-Length` cùng `Transfer-Encoding`.
5. Khi đổi phiên bản, tái đóng khung content; không copy chunk markers sang H2/H3.
6. Không làm mất ngữ nghĩa `Content-Type`, `Content-Encoding`, `Authorization`, `Cache-Control` hoặc `Vary` bằng cách “lọc tất cả header lạ”.
7. Không sử dụng `Connection` để đánh dấu field end-to-end nhạy cảm; từ chối message không hợp lệ.
8. Đo/ghi log theo từng hop, che credentials và kiểm tra ranh giới tin cậy của proxy.

### 14.3. Với origin/server

1. Từ chối request HTTP/1.1 có framing không hợp lệ hoặc mơ hồ.
2. Xử lý đúng `Host` và request target; không tin `Forwarded` từ nguồn không được xác thực.
3. Bảo đảm response có ranh giới content hợp lệ trước khi quyết định có giữ kết nối không.
4. Không gửi `Connection`/`Transfer-Encoding: chunked` trong HTTP/2/3.
5. Không dùng đóng kết nối thay cho quản lý session/logout hoặc thay cho application-level retry policy.

## 15. Tổng kết và tài liệu tham khảo

Có thể tóm tắt bằng ba nguyên tắc:

~~~text
THÔNG ĐIỆP HTTP/1.1
  Connection: X-Hop-Only, close
  X-Hop-Only: local
  Accept: application/json

KHI FORWARD QUA PROXY
  - Xử lý và loại Connection cùng X-Hop-Only
  - Giữ ý nghĩa Accept
  - Tái tạo framing/connection options cho hop mới nếu cần

SANG HTTP/2 / HTTP/3
  - Không còn Connection/Keep-Alive/Transfer-Encoding/Upgrade kiểu H1
  - Field end-to-end vẫn giữ ngữ nghĩa tương ứng
  - Kết nối được quản lý bằng frame/stream và giao thức transport
~~~

**`Connection` không mô tả tài nguyên và cũng không phải lệnh đóng mọi phiên của ứng dụng. Nó chỉ điều khiển những gì thuộc *kết nối HTTP/1.x hiện tại*.** Khi có intermediary, cần parse và loại các connection options đúng quy tắc; khi dùng HTTP/2–HTTP/3, phải dùng cơ chế kết nối của phiên bản đó. Quan trọng nhất, **không đánh đổi tính đúng đắn của framing hoặc xác thực để đổi lấy một mẹo lọc header đơn giản**.

Nguồn quy phạm và tài liệu nền:

- [RFC 9110 — HTTP Semantics, mục 7.6.1: Connection](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1): connection options, trách nhiệm của intermediary, loại field và giới hạn sử dụng.
- [RFC 9110 — HTTP Semantics, mục 6.5: Trailer Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-6.5): trailer section, trường `Trailer` và giới hạn ngữ nghĩa.
- [RFC 9110 — HTTP Semantics, mục 10.1.4: TE](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.4): transfer coding/trailers và cách biểu thị khả năng ở request.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, `Transfer-Encoding`, persistent connections, connection management và nâng cấp giao thức.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): connection-specific field restrictions, `TE: trailers`, streams, frames và `GOAWAY`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field sections, các hạn chế connection-specific và truyền qua QUIC.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket opening handshake với `Upgrade` ở HTTP/1.1.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): cơ chế WebSocket trên HTTP/2 khác với HTTP/1.1 Upgrade.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary` và cách các field mang ngữ nghĩa cache qua trung gian.
