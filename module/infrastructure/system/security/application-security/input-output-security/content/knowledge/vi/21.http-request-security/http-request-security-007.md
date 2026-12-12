# Đồng nhất parse giữa proxy và origin

Một request HTTP có thể đi qua nhiều thành phần trước khi tới ứng dụng: CDN, WAF, load balancer, reverse proxy, service mesh, API gateway và origin server. Mỗi thành phần có thể parse request, chuẩn hóa header, giải mã đường dẫn, xác định ranh giới body hoặc chuyển đổi HTTP version. Nếu proxy và origin hiểu cùng một byte stream theo hai cách khác nhau, một thành phần có thể nghĩ request đã kết thúc trong khi thành phần khác vẫn cho rằng body còn tiếp tục. Sự lệch pha này tạo ra request desynchronization và có thể dẫn đến HTTP request smuggling, vượt qua kiểm soát truy cập, làm sai lệch cache hoặc định tuyến request tới sai handler.

**Đồng nhất parse giữa proxy và origin** nghĩa là mọi hop trong chuỗi xử lý phải thống nhất cách xác định ranh giới request, diễn giải header, chuẩn hóa request target và chuyển đổi giao thức. Proxy phải gửi upstream một request có cấu trúc rõ ràng, không để origin tự diễn giải lại một biểu diễn mơ hồ theo quy tắc khác. Nếu một request không thể được diễn giải duy nhất và nhất quán, hệ thống nên từ chối request và đóng kết nối liên quan.

## 1. Vì sao khác biệt parser trở thành vấn đề bảo mật?

HTTP là giao thức dạng văn bản ở HTTP/1.1 và dạng frame ở HTTP/2. Một request có method, target, header và có thể có body. Proxy thường kết thúc kết nối từ client, parse request rồi tạo một kết nối khác tới origin. Hai kết nối này không nhất thiết dùng cùng HTTP version hoặc cùng thư viện parser.

Một lỗi nghiêm trọng xảy ra khi proxy và origin không thống nhất nơi request hiện tại kết thúc. Ví dụ, proxy dùng một quy tắc để xác định độ dài body, còn origin dùng quy tắc khác. Phần byte mà proxy xem là body có thể bị origin hiểu là request tiếp theo trên cùng kết nối. Khi đó request tiếp theo có thể bị ghép vào, tách ra hoặc gắn nhầm với request của người dùng khác.

Những hậu quả có thể gồm:

- Request smuggling và request queue desynchronization.
- Vượt qua WAF hoặc kiểm soát xác thực ở proxy vì origin nhận một request khác với request mà proxy đã kiểm tra.
- Cache poisoning hoặc cache key mismatch khi cache và origin chuẩn hóa URL khác nhau.
- Định tuyến sai tenant, virtual host hoặc backend service.
- Gắn nhầm request vào phiên kết nối dùng chung, gây rò rỉ dữ liệu hoặc sai lệch trạng thái.
- Bỏ qua giới hạn kích thước, phương thức hoặc chính sách nội dung do các hop kiểm tra trên các biểu diễn khác nhau.

Vấn đề cốt lõi là **một request logic phải có một cách diễn giải duy nhất trên toàn bộ đường đi**. Chỉ kiểm tra riêng proxy hoặc riêng origin là chưa đủ nếu request được chuyển tiếp qua nhiều parser.

## 2. HTTP/1.1 framing: xác định chính xác body kết thúc ở đâu

Trong HTTP/1.1, body của request có thể được xác định bằng `Content-Length` hoặc `Transfer-Encoding`. Đây là phần quan trọng nhất của request framing và cũng là nguồn phổ biến của request smuggling khi hai thành phần xử lý không nhất quán.

### 2.1. `Content-Length`

`Content-Length` khai báo số octet của message body. Parser phải đếm byte theo quy tắc giao thức, không đếm số ký tự Unicode sau khi decode thành chuỗi. Một body UTF-8 có số byte khác số code point hoặc số ký tự mà ngôn ngữ lập trình hiển thị.

Ví dụ một request có `Content-Length: 12` yêu cầu parser đọc đúng 12 octet body theo framing. Nếu proxy và origin chuyển đổi charset hoặc tính lại độ dài trên chuỗi đã decode thay vì byte gốc, ranh giới body có thể bị sai.

Các kiểm soát cần có:

- Parse giá trị theo grammar HTTP; không chấp nhận số âm, overflow, ký tự thừa hoặc định dạng không hợp lệ.
- Từ chối các giá trị `Content-Length` trùng lặp hoặc mâu thuẫn theo chính sách nghiêm ngặt ở edge; nếu hệ thống có chuẩn hóa giá trị lặp giống nhau, mọi hop phải áp dụng đúng cùng một quy tắc.
- Giới hạn kích thước body và áp dụng giới hạn trước khi buffer toàn bộ dữ liệu.
- Không tự tính lại `Content-Length` từ một chuỗi đã decode nếu body được forward dưới dạng byte khác.

### 2.2. `Transfer-Encoding: chunked`

Chunked transfer coding chia body thành các chunk có kích thước được biểu diễn trong message. Parser phải đọc đúng cú pháp chunk, phần dữ liệu, CRLF phân cách, chunk kết thúc và trailer nếu được hỗ trợ. Chỉ được hỗ trợ các transfer coding đã định nghĩa và được cấu hình rõ ràng.

Với request, nếu `Transfer-Encoding` có mặt nhưng coding cuối cùng không phải `chunked`, server không thể xác định ranh giới body theo cách thông thường; theo HTTP/1.1, cần từ chối request và đóng kết nối. Không tự suy đoán một độ dài thay thế.

Nếu proxy giải mã chunked rồi forward request mới, proxy phải tạo framing mới chính xác, xóa header framing cũ không còn phù hợp và không để origin nhận một tổ hợp header mâu thuẫn. Không forward một phần framing đã được proxy tiêu thụ cùng với phần body đã biến đổi.

### 2.3. Khi `Content-Length` và `Transfer-Encoding` cùng xuất hiện

Một request chứa cả hai cơ chế framing là tình huống mơ hồ và cần được xử lý nghiêm ngặt. Theo HTTP/1.1, `Transfer-Encoding` có ưu tiên khi xác định framing; tuy nhiên, sự hiện diện đồng thời của `Content-Length` là dấu hiệu có thể bị khai thác nếu các hop xử lý khác nhau. Một proxy có thể dùng độ dài, trong khi origin dùng chunked, hoặc ngược lại.

Chính sách an toàn ở edge là từ chối request có cả hai header và đóng kết nối upstream/client phù hợp. Nếu một hệ thống buộc phải chấp nhận và chuẩn hóa theo một quy tắc tương thích, nó phải parse hoàn chỉnh theo quy tắc đã chọn, loại bỏ header mâu thuẫn và tạo một request upstream mới với framing duy nhất. Không chuyển nguyên request mơ hồ cho origin.

### 2.4. Duplicate header và danh sách giá trị

HTTP cho phép một số field xuất hiện nhiều lần hoặc được biểu diễn bằng danh sách phân tách dấu phẩy, nhưng không phải mọi header đều có ngữ nghĩa như vậy. Không nên áp dụng một quy tắc nối chuỗi chung cho mọi header.

- Với header định danh authority như `Host` trong HTTP/1.1, nhiều giá trị hoặc giá trị không nhất quán cần bị từ chối.
- Với framing header như `Content-Length` và `Transfer-Encoding`, xử lý theo quy tắc HTTP cụ thể và chính sách strict parsing.
- Chỉ kết hợp các field line khi định nghĩa của chính header đó cho phép; giữ nguyên thứ tự nếu thứ tự có ý nghĩa.
- Một số header response như `Set-Cookie` không thể gộp thành một giá trị comma-separated thông thường. Header request `Cookie` có quy tắc riêng.

Các thư viện, proxy và ứng dụng phải dùng cùng semantics. Nếu proxy gộp duplicate header còn origin chọn một giá trị đầu tiên hoặc cuối cùng, request có thể được xác thực theo một giá trị nhưng thực thi theo giá trị khác.

## 3. Các dạng request smuggling và điểm cần kiểm soát

Tên kỹ thuật thường mô tả cách hai parser bất đồng về framing:

| Dạng lệch pha | Khác biệt thường gặp | Kiểm soát chính |
|---|---|---|
| CL.TE | Một hop dựa vào `Content-Length`, hop khác dựa vào `Transfer-Encoding` | Từ chối request có framing mâu thuẫn; chỉ forward request đã chuẩn hóa |
| TE.CL | Hai hop ưu tiên framing header theo thứ tự khác nhau | Dùng strict parser thống nhất; loại bỏ framing cũ khi chuyển tiếp |
| TE.TE | Các hop nhận diện hoặc xử lý `Transfer-Encoding` khác nhau do cú pháp/chuẩn hóa | Chỉ chấp nhận coding chuẩn; từ chối biến thể không hợp lệ hoặc không hỗ trợ |
| H2 downgrade/desync | Proxy chuyển HTTP/2 thành HTTP/1.1 nhưng tạo framing/header không tương đương | Kiểm tra mapping pseudo-header, body length và hop-by-hop header khi downgrade |
| Header/target ambiguity | Proxy và origin chọn khác giá trị Host, path hoặc header trùng | Parse một lần, canonicalize thống nhất, từ chối trường hợp mơ hồ |

Không dựa vào một danh sách chuỗi tấn công cố định để phòng thủ. Kẻ tấn công có thể khai thác khác biệt về whitespace, casing, duplicate fields, parser version, chunk extension, trailer hoặc cách chuyển đổi giao thức. Kiểm soát phải dựa trên grammar chuẩn, parser được cập nhật và kiểm thử differential giữa các hop.

## 4. Header parsing phải thống nhất

### 4.1. Tên header và khoảng trắng

Tên header HTTP không phân biệt chữ hoa/chữ thường theo ASCII. Parser cần chuẩn hóa cách tra cứu header mà không làm thay đổi giá trị theo một cách tùy tiện. Khoảng trắng quanh giá trị field có grammar cụ thể; không tự ý xóa mọi whitespace hoặc decode ký tự điều khiển.

Các dạng whitespace bất thường, ký tự điều khiển, NUL, CR hoặc LF nằm sai vị trí phải bị từ chối. Không sửa một header lỗi bằng cách xóa ký tự rồi tiếp tục, vì proxy và origin có thể sửa theo hai cách khác nhau.

### 4.2. Obsolete line folding

HTTP/1.1 cũ từng cho phép obs-fold trong một số trường hợp, nhưng cơ chế này đã bị loại bỏ khỏi cách tạo message thông thường. Một số parser cũ có thể diễn giải dòng tiếp theo bắt đầu bằng whitespace như phần tiếp nối của header trước, trong khi parser mới từ chối hoặc chuẩn hóa khác.

Ở public edge, nên từ chối obs-fold trong request. Không để proxy unfold header theo một cách rồi forward đến origin đang xử lý raw bytes theo cách khác. Nếu phải hỗ trợ hệ thống legacy, chuẩn hóa tại một điểm duy nhất và kiểm thử toàn bộ chuỗi.

### 4.3. Hop-by-hop header và `Connection`

Một số header chỉ có ý nghĩa trên một kết nối, không phải end-to-end. Trong HTTP/1.1, `Connection` có thể liệt kê các field cần được coi là hop-by-hop. Proxy phải loại bỏ các header được `Connection` chỉ định cùng các field hop-by-hop theo quy tắc giao thức, rồi tạo header phù hợp cho kết nối upstream.

Không forward mù quáng `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade` hoặc các field kết nối khác sang một hop có semantics khác. Với HTTP/2, các connection-specific header như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` và `Upgrade` không được dùng theo cách HTTP/1.1; `TE` chỉ có giá trị `trailers` trong ngữ cảnh được quy định.

### 4.4. Forwarded headers và trust boundary

Header như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host` và `X-Forwarded-Proto` thường được proxy dùng để truyền thông tin client ban đầu. Origin chỉ nên tin các giá trị được ghi lại bởi proxy nằm trong danh sách tin cậy. Edge proxy phải xóa hoặc ghi đè giá trị do client tự gửi, thay vì nối chúng vào một chuỗi không phân biệt nguồn.

Không dùng `X-Forwarded-Host` để xác định tenant hoặc URL tuyệt đối nếu không xác minh proxy và allowlist host. Nếu proxy và origin chọn phần tử đầu/cuối trong chuỗi forwarded khác nhau, quyết định định tuyến, redirect hoặc audit có thể không nhất quán.

## 5. HTTP/2 và chuyển đổi sang HTTP/1.1

HTTP/2 dùng frame và pseudo-header thay vì request line văn bản HTTP/1.1. Một reverse proxy có thể kết thúc HTTP/2 ở phía client rồi tạo request HTTP/1.1 tới origin. Quá trình chuyển đổi này là ranh giới cần kiểm soát chặt chẽ.

### 5.1. Pseudo-header và authority

Các pseudo-header như `:method`, `:scheme`, `:authority` và `:path` mang thông tin request. Chúng phải xuất hiện theo thứ tự và quy tắc của HTTP/2, trước regular header. Không cho pseudo-header trùng lặp hoặc cấu trúc sai.

Khi có `Host` cùng `:authority`, gateway phải áp dụng quy tắc nhất quán để xác định authority. Nếu hai giá trị xung đột, nên từ chối request thay vì để proxy route theo một giá trị và origin xử lý theo giá trị khác.

### 5.2. Body length và `Content-Length`

Trong HTTP/2, ranh giới body được xác định bởi DATA frames và kết thúc stream. Nếu `Content-Length` được gửi, giá trị phải khớp tổng độ dài nội dung DATA theo quy tắc HTTP/2. Gateway phải kiểm tra điều kiện này trước khi tạo request HTTP/1.1 upstream.

Không được tạo HTTP/1.1 `Content-Length` dựa trên số ký tự sau khi decode text. Nếu gateway biến đổi hoặc giải nén body, nó phải tính lại độ dài theo byte của representation thực sự được forward và bảo đảm không còn header cũ mâu thuẫn.

### 5.3. Không forward connection-specific header từ HTTP/2

HTTP/2 không dùng các header điều khiển kết nối kiểu HTTP/1.1. Gateway phải từ chối hoặc xử lý đúng các field bị cấm, không chuyển nguyên chúng sang backend. `Transfer-Encoding` không được dùng trong HTTP/2; `TE` chỉ được phép với giá trị `trailers` theo quy tắc giao thức.

Khi downgrade, gateway phải tạo một request HTTP/1.1 mới từ cấu trúc HTTP/2 đã parse, không chuyển tiếp một đoạn byte chưa được xác minh. Tạo request mới giúp framing, Host và connection semantics được xác định rõ ràng.

## 6. Request target và canonicalization thống nhất

Proxy thường định tuyến dựa trên request target, còn origin có thể tiếp tục giải mã hoặc chuẩn hóa đường dẫn. Nếu hai bên không thống nhất, WAF có thể kiểm tra một path trong khi ứng dụng xử lý một path khác.

Các nguồn sai lệch thường gặp:

- Percent-encoding được decode một lần ở proxy và lần nữa ở origin.
- Encoded slash hoặc backslash được coi là ký tự dữ liệu ở một hop nhưng là separator ở hop khác.
- Dot segment như `.` và `..` được loại bỏ ở một thành phần nhưng giữ lại ở thành phần khác.
- Unicode normalization hoặc case sensitivity của path khác nhau.
- Semicolon/path parameter, repeated slash hoặc trailing slash được router diễn giải khác nhau.
- Absolute-form request target được proxy xử lý theo authority trong URL, còn origin lại dùng `Host`.

### 6.1. Một biểu diễn canonical cho định tuyến và authorization

Hãy chọn một parser URL/request-target chuẩn ở edge hoặc một thư viện chung được dùng thống nhất. Xác định rõ:

- Request-target form được hỗ trợ: origin-form, absolute-form, authority-form cho CONNECT và asterisk-form cho OPTIONS.
- Khi nào percent-decoding diễn ra và có được decode lặp hay không.
- Quy tắc với encoded slash, backslash, dot segment, repeated slash và ký tự Unicode.
- Quy tắc phân biệt hoa/thường của path theo ứng dụng.
- Cách xác định authority, port, scheme và virtual host.

Tạo một canonical request representation và dùng cùng giá trị đó cho routing, authorization, cache key, rate limit và audit. Không để mỗi middleware tự decode hoặc normalize lại đường dẫn.

### 6.2. Không kiểm tra một path rồi thực thi path khác

Nếu WAF kiểm tra raw path nhưng router dùng decoded path, hoặc authorization dùng một canonical form khác với filesystem mapping, có thể xuất hiện bypass. Kiểm tra và thực thi phải dựa trên cùng biểu diễn đã chuẩn hóa.

Nếu ứng dụng dùng path để truy cập filesystem, cần áp dụng kiểm soát path traversal ở lớp filesystem riêng: canonicalize path theo quy tắc hệ điều hành, giới hạn trong thư mục gốc và xử lý symlink/race condition. URL path normalization không tự chứng minh filesystem path an toàn.

## 7. Body parsing, content encoding và giới hạn tài nguyên

Sau khi xác định đúng ranh giới body, các thành phần vẫn có thể khác nhau trong cách diễn giải nội dung.

- **Content-Type:** parse media type theo grammar, không dùng substring đơn giản. Từ chối hoặc xử lý rõ charset không hỗ trợ.
- **Charset:** xác định một charset được hỗ trợ; không để proxy và origin decode cùng byte stream theo hai charset khác nhau.
- **Content-Encoding:** nếu có gzip hoặc coding khác, giới hạn cả kích thước nén và kích thước sau giải nén, đồng thời giới hạn tỷ lệ nén và thời gian xử lý.
- **Multipart:** thống nhất parser boundary, header part, filename và xử lý duplicate field. Không để WAF kiểm tra một cách phân tách nhưng framework ứng dụng tạo part khác.
- **JSON/XML:** dùng parser chuẩn, giới hạn độ sâu/kích thước và từ chối cấu trúc mơ hồ. Với XML, tắt external entity nếu không cần.
- **Body size:** áp dụng giới hạn ở edge và origin; không để proxy cho phép body lớn hơn mức backend có thể xử lý.

Nếu proxy giải nén hoặc biến đổi body, nó phải tạo representation mới với `Content-Encoding`, `Content-Length` và các metadata liên quan chính xác. Không forward header mô tả representation cũ sau khi body đã thay đổi.

## 8. Chính sách proxy và origin nên phối hợp như thế nào?

Một kiến trúc an toàn thường có các nguyên tắc sau:

1. **Chọn parser chuẩn:** dùng implementation HTTP được duy trì và cấu hình strict; tránh nhiều lớp tự parse raw request bằng code riêng.
2. **Parse hoàn chỉnh ở edge:** xác định framing, header, target và protocol version trước khi áp dụng WAF/routing.
3. **Từ chối ambiguity:** duplicate Host, framing conflict, whitespace lỗi, CR/LF bất hợp lệ, obs-fold và request-target không được hỗ trợ phải bị từ chối rõ ràng.
4. **Tạo request upstream mới:** forward cấu trúc đã parse và chuẩn hóa; không chuyển tiếp raw bytes hoặc framing header mâu thuẫn.
5. **Đồng bộ cấu hình:** cùng giới hạn body, timeout, header size, parser version, path normalization và danh sách header được phép.
6. **Giữ kết nối an toàn:** nếu framing lỗi hoặc không thể xác định ranh giới, không tái sử dụng connection có trạng thái không chắc chắn; đóng kết nối theo quy tắc giao thức.
7. **Giới hạn trust:** origin chỉ nhận traffic từ proxy được tin cậy; không để client truy cập trực tiếp origin và bỏ qua edge policy nếu kiến trúc yêu cầu edge enforcement.
8. **Kiểm soát observability:** log request ID và canonical metadata, không log raw secrets hoặc body nhạy cảm; ghi nhận parser rejection và protocol downgrade.

Nếu có nhiều proxy nối tiếp, cần kiểm thử toàn bộ chuỗi. Một gateway có thể chuẩn hóa đúng nhưng service mesh hoặc sidecar phía sau lại parse lại theo cấu hình khác.

## 9. Kiểm thử differential giữa proxy và origin

Kiểm thử parser cần so sánh cách các thành phần hiểu cùng một request, không chỉ kiểm tra response status. Với mỗi ca, ghi nhận framing, header đã chuẩn hóa, target canonical, body length và request nào thực sự tới origin.

### 9.1. Ma trận kiểm thử

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Framing | Chỉ `Content-Length` hợp lệ | Proxy và origin nhận cùng số byte body |
| Framing | Chunked body hợp lệ | Hai bên thống nhất ranh giới chunk và kết thúc body |
| Framing conflict | `Content-Length` cùng `Transfer-Encoding` | Edge từ chối và đóng kết nối theo policy |
| Duplicate length | Nhiều `Content-Length` giống hoặc khác nhau | Hành vi strict, được tài liệu hóa và giống nhau ở mọi hop; ưu tiên từ chối duplicate |
| Transfer coding | Coding không hỗ trợ hoặc thứ tự không hợp lệ | Từ chối, không tự đoán framing |
| Header syntax | Tên header khác casing, whitespace bất thường, obs-fold, CR/LF lỗi | Cùng chuẩn hóa hoặc từ chối; không có cách hiểu khác nhau |
| Host/authority | Host trùng, thiếu hoặc xung đột với `:authority` | Từ chối trường hợp mơ hồ; route duy nhất |
| Path | Percent-encoding, encoded separator, dot segment, repeated slash | WAF, cache, router và origin dùng cùng canonical path |
| Protocol translation | HTTP/2 sang HTTP/1.1 | Mapping pseudo-header, body length và hop-by-hop header đúng |
| Content encoding | Nén, body lớn, decompression ratio cao | Giới hạn nén/giải nén thống nhất; không có resource exhaustion |
| Connection reuse | Request lỗi framing trên keep-alive connection | Connection không được tái sử dụng ở trạng thái không xác định |
| Multi-hop | CDN → WAF → gateway → service mesh → origin | Mọi hop có cùng request boundary và target semantics |

### 9.2. So sánh parser bằng telemetry có kiểm soát

Trong môi trường staging, có thể ghi nhận metadata parse ở từng hop:

- HTTP version nhận vào và version forward.
- Method, authority và canonical path.
- Danh sách header đã chuẩn hóa, loại bỏ giá trị nhạy cảm.
- Framing mode và số byte body được parser chấp nhận.
- Content-Encoding trước/sau chuyển đổi.
- Request ID xuyên suốt chuỗi.
- Lý do từ chối và parser implementation/version.

Không ghi raw Authorization, Cookie, token hoặc body cá nhân vào log. Mục tiêu là so sánh cấu trúc request, không sao chép toàn bộ dữ liệu bí mật.

### 9.3. Fuzzing và regression

Dùng test corpus và differential fuzzing để tạo các biến thể header, whitespace, duplicate field, request target, chunk boundary và protocol translation. Chạy corpus qua proxy và origin trong môi trường cô lập, so sánh kết quả parse. Khi nâng cấp proxy, HTTP library, WAF hoặc runtime, chạy lại regression suite trước khi triển khai.

Không chỉ kiểm thử một cặp phiên bản. Cần kiểm tra cấu hình production-like, gồm keep-alive, connection pooling, HTTP/2 negotiation, TLS termination, compression và các middleware đang hoạt động.

## 10. Ví dụ luồng chuẩn hóa an toàn

Pseudocode dưới đây mô tả cách một gateway nên xử lý request về mặt logic. API cụ thể phụ thuộc HTTP server/proxy được sử dụng:

```ts
async function handleIncomingRequest(rawConnection: Connection): Promise<void> {
  // Parser chuẩn xử lý byte stream và framing; không tự parse bằng regex.
  const parsed = await strictHttpParser.readRequest(rawConnection, {
    maxHeaderBytes: 32 * 1024,
    maxBodyBytes: 10 * 1024 * 1024,
    rejectDuplicateHost: true,
    rejectConflictingFraming: true,
    rejectObsoleteLineFolding: true,
    rejectInvalidWhitespace: true
  });

  // Parser trả về một representation có cấu trúc, duy nhất.
  const canonical = canonicalizeRequestTarget(parsed, {
    allowedForms: ['origin-form'],
    decodePercentEncodingOnce: true,
    rejectEncodedSeparators: true,
    rejectDotSegments: true
  });

  validateAuthority(canonical.authority, allowedHosts);
  validateHeaders(canonical.headers, headerPolicy);

  // Tạo request mới cho upstream; không forward raw framing mơ hồ.
  const upstreamRequest = buildUpstreamRequest(canonical, {
    removeHopByHopHeaders: true,
    setSingleBodyFraming: true,
    overwriteForwardedHeaders: true
  });

  await upstream.send(upstreamRequest);
}
```

Đây là pseudocode mô tả ranh giới trách nhiệm, không phải API cụ thể của một thư viện. Các option như `rejectConflictingFraming` hoặc `decodePercentEncodingOnce` phải được hiện thực bằng parser/router có semantics xác định. Không tự triển khai HTTP parser bằng regex hoặc dựa vào tên option giả định trong production. Với HTTP/2, parser phải xử lý frame và pseudo-header theo HTTP/2 trước khi tạo representation upstream.

## 11. Checklist triển khai

- [ ] Proxy và origin dùng parser HTTP được duy trì, có cấu hình strict và được kiểm thử cùng nhau.
- [ ] Ranh giới body được xác định nhất quán; xử lý rõ `Content-Length`, `Transfer-Encoding` và chunked.
- [ ] Request có cả `Content-Length` và `Transfer-Encoding` bị từ chối hoặc được chuẩn hóa theo một quy tắc duy nhất trước khi forward.
- [ ] Duplicate Host, duplicate framing header và header mơ hồ bị từ chối theo policy.
- [ ] Header syntax, whitespace, CR/LF và obs-fold được xử lý nhất quán.
- [ ] Hop-by-hop header được loại bỏ đúng; forwarded header chỉ được tin từ proxy được cấu hình.
- [ ] HTTP/2 pseudo-header, `:authority`, `Content-Length` và downgrade sang HTTP/1.1 được xác minh.
- [ ] Request target được canonicalize một lần; routing, WAF, authorization và cache dùng cùng biểu diễn.
- [ ] Content-Type, charset, Content-Encoding, multipart và body size có semantics/giới hạn thống nhất.
- [ ] Request lỗi framing không được tiếp tục trên connection có trạng thái không chắc chắn.
- [ ] Origin chỉ nhận traffic từ proxy tin cậy theo kiến trúc triển khai.
- [ ] Có differential test/fuzzing qua toàn bộ proxy chain và regression sau mỗi lần nâng cấp.
- [ ] Log có request ID và parse metadata cần thiết nhưng không chứa token, cookie hoặc body nhạy cảm.

Đồng nhất parse giữa proxy và origin là điều kiện để WAF, routing, cache, authentication và ứng dụng cùng bảo vệ một request logic. Hãy dùng parser chuẩn, từ chối framing và header mơ hồ, chuẩn hóa request target nhất quán, tạo request upstream mới sau khi parse và kiểm thử differential trên toàn bộ chuỗi. Khi mọi hop thống nhất ranh giới body và ý nghĩa của header/path, nguy cơ request desynchronization và request smuggling sẽ giảm đáng kể.
