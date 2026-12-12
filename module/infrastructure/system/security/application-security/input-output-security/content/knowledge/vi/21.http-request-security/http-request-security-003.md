# Content-Length, transfer encoding và request smuggling

## Mục tiêu và phạm vi

HTTP request không chỉ có method, path và header; server còn phải xác định chính xác body kết thúc ở byte nào để biết request tiếp theo bắt đầu từ đâu trên cùng một kết nối. Với HTTP/1.1, `Content-Length` và `Transfer-Encoding` là hai cơ chế liên quan trực tiếp tới cách xác định ranh giới message body. Nếu reverse proxy, load balancer, WAF và backend diễn giải chúng khác nhau, một chuỗi byte có thể được chia thành các request khác nhau ở từng tầng. Sự lệch ranh giới này được gọi là HTTP request smuggling hoặc request desynchronization.

Request smuggling có thể làm request của người dùng khác bị ghép nhầm, vượt qua một số lớp kiểm soát ở proxy, đầu độc cache, làm sai lệch định tuyến hoặc khiến response trên kết nối dùng chung bị gắn nhầm với request. Rủi ro đặc biệt đáng chú ý khi hệ thống có nhiều proxy, chuyển đổi HTTP/2 sang HTTP/1.1 hoặc tái sử dụng kết nối upstream.

Bài học thuộc chương **HTTP request security** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Trong phạm vi này, cần hiểu framing của HTTP, xử lý nhất quán `Content-Length` và `Transfer-Encoding`, đồng thời cấu hình các tầng proxy/backend để không có hai cách diễn giải cùng một request.

Nguyên tắc cốt lõi:

- Mỗi HTTP request phải có đúng một cách diễn giải ranh giới body trên toàn đường đi.
- Không gửi đồng thời `Content-Length` và `Transfer-Encoding`; ở ranh giới nhận, nên từ chối request mơ hồ hoặc không hợp lệ.
- Proxy và backend phải dùng parser, phiên bản, cấu hình và quy tắc chuẩn hóa tương thích.
- Khi framing lỗi, đóng kết nối theo quy tắc giao thức; không tái sử dụng connection có trạng thái parser không chắc chắn.
- Kiểm thử trên đúng chuỗi gateway → proxy → backend, không chỉ kiểm tra riêng một ứng dụng.

## 1. HTTP message framing là gì?

Message framing là cách HTTP xác định phần header kết thúc ở đâu, body dài bao nhiêu và request/response kế tiếp bắt đầu từ đâu. Với HTTP/1.1, các request thường được truyền nối tiếp trên một TCP connection; một connection có thể phục vụ nhiều request tuần tự hoặc pipelined. Vì vậy mọi bên phải thống nhất ranh giới của từng message.

Một request HTTP/1.1 có dạng khái quát:

```text
Request line
Header fields
CRLF
Message body (nếu có)
```

Trong HTTP/1.1, `Content-Length` và `Transfer-Encoding` có vai trò khác nhau:

| Header | Vai trò | Ví dụ sử dụng |
| --- | --- | --- |
| `Content-Length` | Khai báo độ dài message body tính bằng octet (byte) | Body có độ dài đã biết trước. |
| `Transfer-Encoding` | Khai báo transfer coding áp dụng cho message trong HTTP/1.1 | `chunked` cho phép truyền body theo từng chunk khi chưa biết trước tổng độ dài. |
| `Content-Encoding` | Mô tả encoding của representation, ví dụ gzip hoặc br | Nội dung JSON được nén trước khi truyền. |
| `TE` | Request field thông báo transfer coding mà client có thể nhận; trong HTTP/2 chỉ cho phép giá trị `trailers` | Không phải cách khai báo framing body. |

Không nhầm `Transfer-Encoding` với `Content-Encoding`. Transfer coding thuộc cơ chế truyền message và framing của HTTP/1.1; content coding mô tả cách representation được mã hóa/nén. Một body có thể được gzip rồi truyền bằng chunked; mỗi header mô tả một lớp khác nhau.

### 1.1. Content-Length tính bằng byte, không phải ký tự

`Content-Length` là số octet của message body. Với văn bản UTF-8, số byte có thể lớn hơn số ký tự nhìn thấy. Ví dụ một ký tự tiếng Việt có thể chiếm nhiều byte. Nếu ứng dụng tính độ dài theo số ký tự nhưng gửi body UTF-8, header có thể không khớp với body thực tế.

Khi tự tạo request, hãy để HTTP client/library tính độ dài sau khi serialize và encode body. Không tự tính `Content-Length` từ độ dài string trong ngôn ngữ lập trình trừ khi đã chuyển chính xác sang byte array theo encoding cuối cùng.

### 1.2. Ranh giới header và body

HTTP/1.1 dùng dòng trống CRLF để kết thúc phần header. Sau đó parser xác định body theo quy tắc framing. Nếu parser A dừng body sớm hơn parser B, các byte còn lại có thể được A xem là request mới trong khi B vẫn xem là một phần body hiện tại.

Đây là điều kiện nền của request desynchronization: cùng một luồng byte nhưng hai parser không đồng thuận về nơi một message kết thúc.

## 2. Content-Length

`Content-Length` khai báo độ dài message body theo byte. Nếu request có body đã biết độ dài, client thường gửi một giá trị hợp lệ:

```http
POST /api/profile HTTP/1.1
Host: app.example
Content-Type: application/json
Content-Length: 18

{"active":true}
```

Số trong ví dụ chỉ minh họa vị trí header; khi triển khai, client library phải tính độ dài đúng theo byte body thực tế. Nếu body không có độ dài như đã khai báo, server có thể chờ thêm dữ liệu hoặc đọc nhầm byte tiếp theo.

### 2.1. Quy tắc xử lý giá trị

Giá trị `Content-Length` phải là độ dài hợp lệ, không âm, biểu diễn bằng chữ số thập phân và nằm trong giới hạn parser/ứng dụng. Cần từ chối các trường hợp:

- Giá trị không phải số nguyên thập phân hợp lệ.
- Giá trị âm, tràn số hoặc vượt giới hạn body của endpoint.
- Nhiều giá trị `Content-Length` mâu thuẫn.
- Danh sách giá trị có phần tử sai định dạng.
- Header có whitespace hoặc cú pháp bất thường khiến các tầng parse khác nhau.

RFC 9112 cho phép recipient xử lý một số trường hợp có nhiều giá trị `Content-Length` giống hệt nhau bằng cách chuẩn hóa thành một giá trị; recipient cũng có thể từ chối. Với hệ thống nhiều proxy/backend, chính sách an toàn và dễ kiểm toán thường là từ chối duplicate `Content-Length` tại edge để loại bỏ khác biệt parser.

Nếu header có nhiều giá trị không giống nhau hoặc không hợp lệ, message framing không thể được xác định an toàn. Server phải coi đây là lỗi không thể khôi phục, trả lỗi phù hợp và đóng kết nối.

### 2.2. Không tin Content-Length từ ứng dụng gửi thủ công

Client hoặc middleware có thể tạo body sau khi đã đặt header. Nếu body được serialize, nén hoặc chuyển mã sau đó, `Content-Length` cũ có thể không còn chính xác. Hãy để HTTP stack sở hữu việc tính framing; tránh sửa header thủ công sau khi client đã tạo request.

Ở server, không lấy một trường do client gửi trong JSON hoặc query làm độ dài body thực tế. Chỉ HTTP parser mới xác định framing. Ứng dụng vẫn phải áp dụng giới hạn kích thước riêng, vì một body có framing hợp lệ vẫn có thể quá lớn.

## 3. Transfer-Encoding và chunked

HTTP/1.1 hỗ trợ transfer coding `chunked`, cho phép body được gửi thành các chunk mà không cần biết trước tổng số byte. Mỗi chunk có độ dài riêng; message kết thúc bằng chunk cuối theo cú pháp chunked encoding.

Ví dụ khái niệm:

```text
HTTP/1.1 request headers
Transfer-Encoding: chunked

chunk size
chunk data
chunk size
chunk data
terminal chunk
optional trailers
```

Parser phải giải mã chunked framing đúng cú pháp, bao gồm độ dài chunk, CRLF, chunk cuối và trailer. Không tự viết parser chunked bằng cách tìm chuỗi con hoặc tách body bằng regex.

### 3.1. Quy tắc Transfer-Encoding

Trong HTTP/1.1, khi request có `Transfer-Encoding` và coding cuối cùng là `chunked`, độ dài body được xác định bằng cách giải mã chunked framing. Nếu request có `Transfer-Encoding` nhưng coding cuối cùng không phải `chunked`, server không thể xác định ranh giới request theo cách thông thường; RFC 9112 yêu cầu server trả `400 Bad Request` và đóng kết nối.

`chunked` phải xuất hiện ở vị trí cuối cùng của danh sách transfer coding để xác định kết thúc message. Server/proxy không hỗ trợ một transfer coding được yêu cầu cần xử lý theo chuẩn và chính sách hỗ trợ; không tự bỏ qua một coding rồi tiếp tục parse như thể body không thay đổi.

### 3.2. Content-Length cùng Transfer-Encoding

Một sender không được gửi cả `Content-Length` và `Transfer-Encoding` trong cùng một message. Theo RFC 9112, nếu recipient nhận được cả hai, `Transfer-Encoding` có ưu tiên khi xác định framing; tuy nhiên sự xuất hiện đồng thời là dấu hiệu của message có thể liên quan tới request smuggling. Recipient nên coi đây là lỗi, và sau khi xử lý response phải đóng connection. Intermediary có thể loại bỏ `Content-Length` trước khi chuyển tiếp trong một số trường hợp theo chuẩn, nhưng hệ thống phòng thủ nên từ chối request mơ hồ tại ranh giới thay vì cố đoán ý định sender.

Không dựa vào giả định rằng mọi proxy đều chọn cùng một header. Chính sự khác biệt đó tạo ra nguy cơ desynchronization.

### 3.3. Trailer

Chunked transfer coding có thể mang trailer fields sau chunk cuối. Trailer không phải header ban đầu và chỉ được dùng cho các field được phép theo giao thức. Không đưa thông tin framing, routing, authentication hoặc quyết định quyền vào trailer nếu tầng trước/sau không xử lý chúng nhất quán.

Parser cần kiểm tra trailer theo allowlist, giới hạn kích thước và số lượng; không nhập trailer vào header thông thường một cách tùy tiện.

## 4. Request smuggling hình thành như thế nào?

Request smuggling xảy ra khi hai HTTP parser trên cùng đường truyền xác định ranh giới request khác nhau. Trường hợp điển hình là reverse proxy hoặc load balancer đứng trước backend:

```text
Client
  │
  ▼
Front-end proxy / WAF
  │  parser A xác định body boundary
  ▼
Backend server
     parser B xác định body boundary khác
```

Nếu front-end nghĩ request đầu tiên đã kết thúc nhưng backend vẫn cho rằng body còn tiếp tục, hoặc ngược lại, phần byte còn lại có thể bị hiểu thành request tiếp theo ở một tầng. Khi connection được tái sử dụng, dữ liệu của request sau có thể bị ghép nhầm với request trước.

### 4.1. CL.TE và TE.CL là gì?

Các nhãn này mô tả parser nào ưu tiên cơ chế nào; chúng không phải hai loại header mới:

| Nhãn | Khác biệt diễn giải | Hệ quả có thể xảy ra |
| --- | --- | --- |
| CL.TE | Front-end dùng `Content-Length`, backend dùng `Transfer-Encoding` | Hai tầng có thể chọn hai điểm kết thúc body khác nhau. |
| TE.CL | Front-end dùng `Transfer-Encoding`, backend dùng `Content-Length` | Một tầng có thể xem phần dữ liệu còn lại là request mới trong khi tầng kia chưa kết thúc body. |
| TE.TE | Hai tầng đều hỗ trợ `Transfer-Encoding` nhưng khác cách xử lý cú pháp, coding hoặc header bất thường | Một tầng có thể nhận diện coding còn tầng kia bỏ qua hoặc chuẩn hóa khác. |

Không cần có một parser hoàn toàn sai chuẩn mới tạo ra rủi ro. Một parser có thể từ chối header bất thường trong khi parser khác cố phục hồi; hoặc proxy có thể xóa, gộp, viết lại header theo cách backend hiểu khác.

### 4.2. Vì sao connection reuse làm tăng tác động

HTTP/1.1 thường dùng persistent connection để giảm chi phí thiết lập TCP/TLS. Nếu parser đã lệch trạng thái, request kế tiếp trên cùng connection có thể bị gắn với body hoặc response trước đó. Điều này có thể dẫn đến:

- Một request được gửi vào backend mà front-end không nhận diện như một request riêng.
- Request của người dùng sau bị diễn giải trong context của người dùng trước.
- Response bị lệch thứ tự hoặc gắn nhầm với request đang chờ.
- Cache hoặc proxy lưu response không tương ứng với URL/key mà nó nghĩ đã gửi.

Connection reuse không phải lỗi tự thân; nó chỉ trở nên nguy hiểm khi một message có framing không chắc chắn vẫn được phép tiếp tục qua connection đó.

### 4.3. Tác động bảo mật

Tùy kiến trúc, request smuggling có thể hỗ trợ:

- Bypass một số quy tắc WAF hoặc routing ở front-end.
- Đầu độc cache bằng cách làm cache và backend không đồng thuận request nào tạo ra response.
- Vượt qua ranh giới authentication hoặc authorization nếu các tầng gắn request identity khác nhau.
- Can thiệp request của người dùng khác trên kết nối upstream dùng chung.
- Gây response queue desynchronization, lỗi ngẫu nhiên, timeout hoặc rò rỉ nội dung.
- Tiếp cận endpoint nội bộ thông qua request được backend diễn giải khác front-end.

Không phải mọi hệ thống có proxy đều khai thác được mọi tác động. Rủi ro phụ thuộc topology, connection pooling, cache, cách proxy tái tạo request và hành vi parser cụ thể.

## 5. HTTP/2 và chuyển đổi sang HTTP/1.1

HTTP/2 dùng frame và stream ID để phân định message, thay vì dùng cách nối request theo byte stream như HTTP/1.1. Body được truyền trong DATA frames và kết thúc stream bằng trạng thái kết thúc tương ứng. Điều này loại bỏ một số dạng mơ hồ framing của HTTP/1.1 ở hop HTTP/2 thuần, nhưng không loại bỏ rủi ro khi gateway chuyển đổi giữa hai phiên bản.

### 5.1. Quy tắc liên quan trong HTTP/2

- HTTP/2 không dùng `Transfer-Encoding: chunked`; header `Transfer-Encoding` bị cấm trong HTTP/2.
- Header `TE` chỉ được phép với giá trị `trailers` theo quy tắc HTTP/2.
- Nếu có `Content-Length`, giá trị phải khớp tổng số octet của content trong DATA frames; mismatch làm message không hợp lệ.
- HTTP/2 dùng framing theo frame/stream; không được mang nguyên cách diễn giải chunked của HTTP/1.1 sang HTTP/2.

### 5.2. Rủi ro khi downgrade

Một edge server có thể nhận HTTP/2 từ client rồi chuyển request thành HTTP/1.1 tới backend. Khi đó edge phải tạo lại framing HTTP/1.1 chính xác. Nếu nó chuyển tiếp header hoặc body theo cách không nhất quán, backend có thể nhận một message khác với message mà edge đã xác thực.

Các lỗi cần tránh:

- Chuyển tiếp `Transfer-Encoding` không hợp lệ sang HTTP/1.1 backend.
- Giữ `Content-Length` không khớp body sau khi edge giải mã, lọc hoặc biến đổi nội dung.
- Tái sử dụng header hop-by-hop hoặc connection-specific từ HTTP/2.
- Diễn giải `TE` như `Transfer-Encoding`.
- Cho phép một tầng tính body length theo frame trong khi tầng sau tính theo header cũ.

Gateway phải kết thúc HTTP/2 parsing, xác minh stream/body, rồi serialize một request HTTP/1.1 mới với framing duy nhất và chính xác. Không copy nguyên bộ header từ HTTP/2 sang HTTP/1.1.

## 6. Header bất thường và parser differential

Request smuggling không chỉ liên quan hai header framing. Bất đồng giữa các parser cũng có thể xuất phát từ header syntax và normalization:

- Header trùng lặp hoặc tên header viết khác hoa/thường.
- Whitespace trước dấu `:` hoặc khoảng trắng không chuẩn quanh giá trị.
- Obsolete line folding (obs-fold) hoặc dòng header bị ngắt bất thường.
- Nhiều trường `Transfer-Encoding` hoặc danh sách coding có thứ tự khác nhau.
- Chunk size, extension hoặc trailer sai định dạng.
- Header quá dài, quá nhiều field hoặc giá trị vượt giới hạn.
- Ký tự điều khiển, CR/LF không hợp lệ hoặc byte ngoài ASCII được diễn giải khác nhau.

HTTP field name không phân biệt hoa/thường, nhưng parser phải tuân thủ grammar. RFC 9112 yêu cầu server từ chối request có whitespace giữa field name và dấu colon. Với obs-fold trong request, recipient nên từ chối hoặc xử lý theo quy tắc chuẩn trước khi chuyển tiếp; chính sách nhất quán và fail closed dễ kiểm soát hơn.

Không tự chuẩn hóa header bằng cách cắt khoảng trắng, gộp dòng hoặc loại bỏ ký tự tùy tiện ở một tầng nếu tầng sau vẫn nhận phiên bản raw khác. Chuẩn hóa phải được thực hiện tại một điểm sở hữu rõ ràng, sau đó chỉ chuyển tiếp một biểu diễn canonical.

## 7. Phòng chống ở reverse proxy và backend

Phòng chống hiệu quả đòi hỏi mọi hop có cùng cách diễn giải hoặc một hop chuẩn hóa hoàn toàn message trước khi chuyển tiếp. Các biện pháp quan trọng:

### 7.1. Từ chối framing mơ hồ tại edge

- Từ chối request chứa đồng thời `Content-Length` và `Transfer-Encoding` theo chính sách edge.
- Từ chối duplicate `Content-Length`, kể cả các giá trị giống nhau, nếu hệ thống chọn chính sách nghiêm ngặt để loại parser ambiguity.
- Từ chối `Content-Length` sai định dạng, âm, tràn số hoặc vượt body limit.
- Từ chối `Transfer-Encoding` không hợp lệ, coding không hỗ trợ hoặc `chunked` không ở vị trí cuối.
- Từ chối chunk framing lỗi, trailer không hợp lệ và header syntax bất thường.
- Không cố sửa một request mơ hồ rồi chuyển tiếp nếu không thể chứng minh mọi tầng sau sẽ hiểu cùng một message.

### 7.2. Chuẩn hóa và tái tạo request

Proxy nên parse request hoàn chỉnh, áp dụng policy, rồi tạo một request mới với một cách framing duy nhất. Khi chuyển tiếp:

- Loại bỏ header hop-by-hop và connection-specific theo quy tắc HTTP.
- Không forward đồng thời hai nguồn framing mâu thuẫn.
- Nếu dùng `Content-Length`, tính từ đúng byte body cuối cùng sẽ gửi tới upstream.
- Nếu dùng chunked, tạo chunked framing hợp lệ và không giữ header length cũ.
- Không chuyển tiếp header bị client kiểm soát mà proxy/backend diễn giải khác nhau nếu header đó ảnh hưởng tới routing hoặc identity.
- Bảo đảm body không bị thay đổi sau khi tính framing.

Không chỉ xóa `Content-Length` hoặc `Transfer-Encoding` bằng một regex ở WAF. Phải dùng HTTP parser/serializer chuẩn và xác minh request sau chuyển tiếp có một ranh giới duy nhất.

### 7.3. Đồng bộ cấu hình giữa các tầng

- Dùng phiên bản proxy, gateway, WAF và server đã được vá; theo dõi security advisory của vendor.
- Cấu hình các tầng cùng chính sách về duplicate header, chunked, body size, whitespace và malformed request.
- Tránh đưa một backend trực tiếp ra Internet nếu nó chỉ an toàn khi nằm sau proxy có kiểm soát.
- Nếu có nhiều loại backend hoặc giao thức, kiểm thử từng đường đi và từng pool connection.
- Hạn chế connection pooling xuyên qua các trust boundary; đóng upstream connection khi có framing error hoặc trạng thái không chắc chắn.

### 7.4. Đóng connection khi framing không hợp lệ

Khi server nhận request có framing không hợp lệ, không tiếp tục đọc request kế tiếp trên cùng connection như thể parser có thể tự đồng bộ lại. Trả lỗi thích hợp và đóng connection để byte còn lại không bị hiểu thành request mới.

Proxy cũng cần loại bỏ upstream connection nếu request gửi đi hoặc response nhận về bị lỗi framing. Không đưa connection đó trở lại pool. Việc tái sử dụng một connection đã desynchronize có thể ảnh hưởng request của client khác.

## 8. Content-Length, transfer coding và giới hạn tài nguyên

Framing đúng không thay thế resource limits. Một request được đóng khung hợp lệ vẫn có thể gây cạn tài nguyên:

- Đặt maximum body size ở CDN/WAF, reverse proxy và ứng dụng; các giới hạn cần tương thích.
- Đặt read timeout, idle timeout và giới hạn tốc độ nhận body để tránh slow request.
- Giới hạn số header, tổng kích thước header và số trailer.
- Giới hạn chunk size và tổng body sau khi giải mã transfer coding.
- Nếu có `Content-Encoding: gzip` hoặc br, giới hạn cả kích thước truyền và kích thước sau giải nén.
- Dùng streaming/backpressure thay vì buffer không giới hạn.
- Giới hạn số request đang xử lý, connection và queue theo năng lực backend.

`Content-Length` là metadata framing, không phải quota bảo mật. Không cấp phát trước một buffer lớn chỉ vì client khai báo một con số; kiểm tra giới hạn trước, đọc có kiểm soát và xử lý body theo stream khi phù hợp.

## 9. Logging và giám sát desynchronization

Request smuggling có thể tạo lỗi khó tái hiện: response sai request, request timeout không rõ nguyên nhân, backend nhận request không thấy ở edge hoặc connection bị đóng bất thường. Cần log/metrics ở nhiều tầng nhưng tránh lưu raw payload nhạy cảm.

Theo dõi:

- Tỷ lệ request bị từ chối vì `Content-Length`, `Transfer-Encoding`, duplicate header hoặc malformed chunk.
- HTTP 400, 408, 413, 421, 431, 502/503 và connection reset/early close theo hop.
- Số upstream connection bị loại khỏi pool sau parse error.
- Chênh lệch request count giữa edge và backend.
- Request latency bất thường, response correlation mismatch và queue wait.
- HTTP version ở client-facing hop và backend-facing hop; số request được downgrade.
- Body size nhận được, body size sau giải nén và thời gian đọc/parse.

Dùng request ID xuyên suốt các hop và ghi lại quyết định parser ở dạng metadata: framing mode, body byte count, header error code và upstream connection ID theo chính sách. Không log toàn bộ authorization header, cookie, body JSON hoặc dữ liệu cá nhân.

Không dùng header do client kiểm soát làm metric label tùy ý vì cardinality có thể tăng không giới hạn. Ghi loại lỗi theo enum hữu hạn và giữ thông tin chẩn đoán nhạy cảm trong log có kiểm soát truy cập.

## 10. Kiểm thử an toàn trong môi trường staging

Kiểm thử request smuggling phải được thực hiện trên hệ thống được phép và cô lập, vì test framing bất thường có thể làm lệch trạng thái connection hoặc ảnh hưởng request kế tiếp. Không chạy thử trên production hoặc dịch vụ bên thứ ba nếu chưa có phê duyệt và kế hoạch kiểm soát tác động.

### 10.1. Kiểm thử parser và cấu hình

- Xác minh edge và backend dùng phiên bản đã vá, cùng quy tắc framing.
- Kiểm tra request chỉ có `Content-Length` hợp lệ.
- Kiểm tra request chỉ có `Transfer-Encoding: chunked` hợp lệ.
- Kiểm tra duplicate/conflicting `Content-Length` bị từ chối theo policy.
- Kiểm tra request đồng thời có `Content-Length` và `Transfer-Encoding` bị từ chối tại edge.
- Kiểm tra transfer coding không hỗ trợ, coding order không hợp lệ và chunk framing lỗi bị từ chối.
- Kiểm tra header whitespace/obs-fold và header duplicate được xử lý nhất quán.
- Kiểm tra body UTF-8 và body đã nén vẫn có framing đúng sau mọi transformation.

### 10.2. Kiểm tra end-to-end qua nhiều hop

Trong staging có topology giống production:

1. Gửi test request qua edge proxy/WAF tới một backend canary không có dữ liệu thật.
2. Ghi nhận số request mà edge nhận, số request backend parse và byte body ở mỗi hop.
3. Dùng request ID riêng cho từng request và xác minh response correlation.
4. Sau một test bị từ chối, xác nhận connection được đóng hoặc loại khỏi pool theo policy.
5. Gửi request hợp lệ tiếp theo trên connection mới và xác nhận không có dữ liệu tồn dư.
6. Lặp lại trên từng đường HTTP/1.1 trực tiếp và HTTP/2 downgrade.

Không chỉ dựa vào response status. Một test có thể nhận response bình thường ở edge nhưng vẫn để backend connection lệch trạng thái. Cần xác minh cả request count, upstream connection lifecycle và response mapping.

### 10.3. Differential testing và fuzzing

Có thể dùng bộ test parser differential hoặc fuzzer được thiết kế cho HTTP framing để tìm khác biệt giữa phiên bản proxy và backend. Thực hiện trong môi trường test riêng, giới hạn tốc độ, dùng canary endpoint, không có tài khoản hoặc dữ liệu thật và có khả năng reset connection/pool sau mỗi ca.

Ưu tiên test corpus được vendor hoặc nhóm security nội bộ duy trì. Khi phát hiện khác biệt, lưu lại case tối thiểu trong môi trường cô lập, xác định parser nào vi phạm contract và sửa cấu hình/nâng cấp. Không biến payload kiểm thử thành dữ liệu production hay tài liệu hướng dẫn khai thác dịch vụ bên ngoài.

## 11. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Proxy dùng `Content-Length`, backend dùng `Transfer-Encoding` | Hai tầng có thể kết thúc request ở byte khác nhau. | Chuẩn hóa framing tại edge và đồng bộ parser. |
| Chấp nhận cả `Content-Length` và `Transfer-Encoding` | Tạo ambiguity cho các tầng trung gian. | Từ chối request có cả hai theo policy nghiêm ngặt. |
| Cho phép duplicate `Content-Length` không nhất quán | Proxy và backend có thể chọn giá trị khác. | Từ chối duplicate/conflicting length tại edge. |
| Bỏ qua `Transfer-Encoding` không hỗ trợ | Tầng sau có thể vẫn xử lý coding đó. | Từ chối coding không hỗ trợ; không chuyển tiếp mơ hồ. |
| Sửa header bằng regex hoặc string manipulation | Có thể tạo một request khác với request parser đã xác thực. | Dùng parser/serializer HTTP chuẩn. |
| Tính Content-Length theo số ký tự | UTF-8 body có thể có số byte khác số ký tự. | Tính từ byte cuối cùng sau serialization. |
| Tiếp tục dùng connection sau framing error | Byte còn lại có thể làm lệch request tiếp theo. | Trả lỗi và đóng/loại connection khỏi pool. |
| Downgrade HTTP/2 mà giữ nguyên header framing | HTTP/1.1 backend có thể nhận framing sai. | Parse HTTP/2 rồi serialize HTTP/1.1 mới với framing duy nhất. |
| Chỉ kiểm tra riêng backend hoặc proxy | Không phát hiện parser differential giữa các hop. | Test end-to-end toàn tuyến. |
| Chỉ dựa vào WAF signature | WAF không thể sửa mọi khác biệt parser và connection state. | Vá parser, chuẩn hóa framing và đóng connection lỗi. |
| Không giới hạn body/chunk/timeout | Request hợp lệ về framing vẫn có thể gây DoS. | Resource limits, streaming và backpressure. |
| Log toàn bộ request để điều tra | Có thể lộ token, cookie, PII hoặc payload nhạy cảm. | Log metadata, request ID và error code có kiểm soát. |

## 12. Checklist review

- [ ] Đã xác định toàn bộ đường đi HTTP: CDN, WAF, load balancer, reverse proxy, service mesh và backend.
- [ ] Mọi hop dùng phiên bản HTTP parser đã vá và cấu hình framing tương thích.
- [ ] Request HTTP/1.1 không được gửi đồng thời `Content-Length` và `Transfer-Encoding`.
- [ ] Duplicate/conflicting `Content-Length` bị từ chối hoặc được chuẩn hóa nhất quán theo chuẩn; policy edge được ghi rõ.
- [ ] `Transfer-Encoding` được parse đúng; `chunked` ở vị trí cuối và coding không hỗ trợ bị từ chối.
- [ ] Invalid length, overflow, chunk syntax lỗi, trailer bất thường và malformed header bị từ chối.
- [ ] Whitespace trước colon, obs-fold và header duplicate được xử lý nhất quán.
- [ ] Content-Length được tính bằng octet của body cuối cùng, không phải số ký tự.
- [ ] Proxy tạo lại request upstream với đúng một framing mode và loại bỏ hop-by-hop header phù hợp.
- [ ] HTTP/2 không chứa `Transfer-Encoding`; `TE` chỉ được xử lý theo quy tắc HTTP/2.
- [ ] HTTP/2 downgrade tạo request HTTP/1.1 mới với body length/chunked framing chính xác.
- [ ] Khi framing lỗi, response được gửi phù hợp và connection bị đóng/loại khỏi pool.
- [ ] Body, header, trailer, chunk, timeout, decompressed size, concurrency và queue có giới hạn.
- [ ] Có request ID và metrics để so sánh edge/backend mà không log secret hoặc raw body.
- [ ] Có staging tests cho CL-only, chunked-only, ambiguity, malformed framing, parser differential và connection reuse.
- [ ] Test xác minh response correlation, backend request count và connection lifecycle, không chỉ status code.

## Kết luận

`Content-Length` xác định body theo số byte; `Transfer-Encoding: chunked` xác định body bằng cấu trúc chunk của HTTP/1.1. Request smuggling xuất hiện khi proxy và backend không đồng thuận về framing, thường do xử lý khác nhau với hai cơ chế này hoặc với header bất thường. Hãy từ chối request mơ hồ, parse và serialize lại request ở một ranh giới có thẩm quyền, đồng bộ parser giữa các hop, xử lý HTTP/2 downgrade đúng chuẩn và đóng connection khi framing lỗi. Kết hợp body/time/concurrency limits, telemetry theo request ID và kiểm thử end-to-end trong staging giúp ngăn desynchronization lan sang request khác.
