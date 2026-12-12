# Giới hạn header count, length và duplicated header

HTTP header mang thông tin định tuyến, xác thực, nội dung, cache và cách diễn giải request. Header được gửi từ client, đi qua proxy hoặc gateway rồi đến web server và ứng dụng. Một request có thể chứa quá nhiều field, một field có giá trị rất dài hoặc cùng một tên field xuất hiện nhiều lần. Nếu các tầng áp dụng giới hạn hay quy tắc gộp khác nhau, hệ thống có thể tiêu tốn tài nguyên quá mức hoặc hiểu request theo những cách khác nhau.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **HTTP request security** và tập trung vào ba nhóm kiểm soát: số lượng header, độ dài header và cách xử lý header trùng lặp. Mục tiêu là giới hạn chi phí parse, ngăn request nhập nhằng, giữ nhất quán giữa proxy và origin server, đồng thời bảo vệ các quyết định về routing, authentication, content framing và authorization.

## 1. Vì sao header cần giới hạn riêng?

Giới hạn kích thước body không giới hạn kích thước phần header. Một request có thể có body rỗng nhưng vẫn mang hàng nghìn header hoặc một giá trị header rất dài. Trước khi ứng dụng xử lý body, các tầng HTTP đã phải đọc, parse, lưu trữ và có thể giải nén header.

Rủi ro thường gặp:

- **Header flooding:** quá nhiều field làm tăng CPU, memory, allocation và thời gian parse.
- **Oversized field:** một tên hoặc giá trị header rất dài làm tăng bộ nhớ, chi phí copy, logging và xử lý chuỗi.
- **Header ambiguity:** cùng một field xuất hiện nhiều lần nhưng proxy và origin gộp hoặc chọn giá trị khác nhau.
- **Request smuggling:** các tầng không thống nhất cách xác định ranh giới body, đặc biệt khi Content-Length và Transfer-Encoding có giá trị xung đột hoặc nhập nhằng.
- **Authentication confusion:** các header như Authorization hoặc cookie bị lặp, bị gộp hoặc bị chọn giá trị khác nhau giữa gateway và ứng dụng.
- **Routing confusion:** Host, :authority hoặc forwarded headers không nhất quán có thể khiến request đến sai virtual host hoặc policy.
- **Log amplification:** header quá lớn hoặc lặp lại làm log tăng nhanh, đồng thời có thể chứa token hoặc dữ liệu nhạy cảm.

Header hợp lệ về cú pháp vẫn có thể vượt ngân sách tài nguyên hoặc vi phạm hợp đồng của endpoint. Vì vậy, cần giới hạn ở lớp HTTP trước khi chuyển request vào business logic.

## 2. Ba chiều giới hạn cần định nghĩa

Không chỉ đặt một giới hạn tổng rồi bỏ qua từng field. Một policy thường cần ít nhất các giới hạn sau:

| Loại giới hạn | Đo lường | Mục đích |
|---|---|---|
| Tổng header bytes | Tổng byte của header section theo quy tắc của server | Giới hạn bộ nhớ và thời gian đọc/parse. |
| Header field count | Số field line hoặc field sau khi parser giải mã | Ngăn request có quá nhiều field nhỏ. |
| Field name length | Độ dài tên từng header | Ngăn tên field bất thường hoặc cực dài. |
| Field value length | Độ dài giá trị từng header | Giới hạn một field riêng lẻ. |
| Tổng decoded field-section size | Kích thước header sau giải nén trong HTTP/2 hoặc HTTP/3 | Giới hạn chi phí sau HPACK/QPACK decompression. |
| Trailer count/size | Số lượng và kích thước trailer nếu hỗ trợ | Tránh đưa dữ liệu không giới hạn vào cuối message. |
| Read time / rate | Thời gian và tốc độ nhận header | Giảm slow-header hoặc slowloris-style exhaustion. |

Đơn vị phải được ghi rõ trong cấu hình và tài liệu vận hành. Độ dài có thể được tính theo byte trên wire, byte sau decode hoặc cách parser cụ thể tính field section. Không so sánh một ngưỡng byte của HTTP/1.1 với một ngưỡng kích thước đã giải nén của HTTP/2 mà không hiểu cách tính.

### 2.1. Giới hạn tổng và giới hạn từng field

Giới hạn tổng ngăn nhiều field nhỏ cộng lại vượt ngân sách. Giới hạn từng field ngăn một giá trị đơn lẻ quá lớn. Cả hai đều cần thiết:

- Request có 200 field, mỗi field 100 byte có thể vượt count limit dù tổng byte chưa lớn.
- Request có 2 field, một field dài vài megabyte có thể vượt field-value limit và total bytes.
- Một header block HTTP/2 có thể nhỏ trên wire nhờ compression nhưng lớn sau khi giải nén.

Ngoài ra, cần giới hạn số field theo endpoint nếu có thể. Endpoint công khai thường không cần hàng trăm header tùy ý; tuy nhiên phải tính đến header do browser, proxy, tracing, authentication và infrastructure thêm vào.

### 2.2. Chọn ngưỡng theo nhu cầu

Không có một con số đúng cho mọi hệ thống. Hãy đo request hợp lệ thực tế, xác định header do proxy và middleware thêm vào, sau đó đặt ngân sách có khoảng dự phòng hợp lý. Ví dụ một policy minh họa có thể giới hạn tổng header section ở vài chục kilobyte, số field ở vài chục đến một trăm field, đồng thời đặt giới hạn riêng cho mỗi field. Đây chỉ là điểm khởi đầu để benchmark; không sao chép con số nếu traffic, giao thức hoặc hạ tầng khác.

Ngưỡng quá thấp có thể làm hỏng request hợp lệ chứa cookie, tracing metadata hoặc authentication context. Ngưỡng quá cao làm giảm hiệu quả bảo vệ. Hãy ghi nhận lý do của từng ngưỡng, owner cấu hình và cách theo dõi khi cần thay đổi.

## 3. Header field name và value có quy tắc khác nhau

Tên field HTTP không phân biệt chữ hoa/chữ thường. Ví dụ Content-Type và content-type là cùng một tên field theo semantics HTTP. Khi so sánh, ứng dụng và proxy phải chuẩn hóa theo quy tắc case-insensitive; không coi hai cách viết khác case là hai header độc lập.

Tên field phải tuân thủ cú pháp token của HTTP. Khoảng trắng trước dấu hai chấm không hợp lệ trong HTTP/1.1 field line; parser nên từ chối thay vì tự sửa vì các parser khác có thể diễn giải khác nhau. Giá trị field có quy tắc riêng theo từng field; không được giả định mọi giá trị đều là chuỗi tùy ý hoặc đều có thể trim, split và join giống nhau.

### 3.1. Kiểm tra tên field

- Từ chối tên field rỗng hoặc chứa ký tự ngoài tập token được HTTP cho phép.
- Không chấp nhận khoảng trắng trước dấu hai chấm trong HTTP/1.1.
- So sánh tên field không phân biệt hoa/thường.
- Giới hạn độ dài tên field.
- Không cho client tự định nghĩa tên header có thể ghi đè metadata nội bộ như identity, tenant, role hoặc routing nếu ứng dụng không có hợp đồng rõ.

### 3.2. Kiểm tra giá trị field

- Áp dụng giới hạn độ dài riêng cho từng giá trị.
- Từ chối CR hoặc LF nằm trong giá trị field theo quy tắc HTTP; không cho phép tạo thêm field line bằng dữ liệu.
- Xử lý whitespace theo grammar của field, không trim tùy tiện mọi giá trị.
- Không log toàn bộ giá trị nhạy cảm như Authorization, Cookie, Set-Cookie hoặc token.
- Với field có định dạng cấu trúc, parse theo grammar chuyên biệt và từ chối dữ liệu nhập nhằng.

Không dùng một hàm validation chuỗi chung cho mọi header. Content-Type, Accept, Authorization, Cookie, Host và Content-Length có semantics khác nhau. Parser HTTP nên xử lý framing và cú pháp cơ bản; application middleware tiếp tục kiểm tra policy theo từng field.

## 4. Duplicate header không có một quy tắc chung cho mọi field

HTTP field name không phân biệt case, nên các dòng có tên khác hoa/thường vẫn có thể là cùng một field. Một số field cho phép xuất hiện nhiều lần hoặc được kết hợp thành một danh sách phân tách bằng dấu phẩy; một số field cần giữ riêng; một số field nhạy cảm nên bị từ chối nếu lặp trong hợp đồng ứng dụng.

Không áp dụng quy tắc “lấy dòng đầu”, “lấy dòng cuối” hoặc “nối bằng dấu phẩy” cho tất cả header. Cách xử lý phải theo định nghĩa của từng field và phải thống nhất trên toàn tuyến.

### 4.1. Field dạng list

Một số field có grammar dạng danh sách, ví dụ Accept hoặc Cache-Control. Nhiều field line có thể được kết hợp thành một danh sách theo quy tắc của field. Khi parse, cần giữ đúng dấu phân cách, thứ tự và semantics; không split bằng dấu phẩy một cách mù quáng nếu grammar cho phép quoted string hoặc cấu trúc phức tạp.

### 4.2. Field không được gộp tùy ý

Set-Cookie là trường hợp đặc biệt: nhiều Set-Cookie field line thường cần được giữ thành nhiều giá trị riêng. Gộp bằng dấu phẩy có thể làm hỏng cấu trúc vì thuộc tính Expires có thể chứa dấu phẩy. Không dùng generic comma-join cho Set-Cookie.

Các field như Authorization, Content-Type và Host thường nên có một giá trị hiệu lực duy nhất theo hợp đồng của ứng dụng. Nếu xuất hiện lặp, lựa chọn an toàn thường là từ chối request thay vì đoán giá trị nào được ưu tiên. Quyết định cụ thể cần theo RFC, framework và chính sách của endpoint.

### 4.3. Cookie và các field forwarded

Cookie có cú pháp riêng và một số giao thức trung gian có thể chia hoặc gộp Cookie field theo quy tắc chuyên biệt. Không áp dụng comma-join thông thường cho Cookie. Dùng parser cookie đáng tin cậy, giới hạn số cookie và kích thước tổng, đồng thời xử lý tên cookie trùng theo chính sách rõ ràng.

Các header như Forwarded, X-Forwarded-For, X-Forwarded-Host và X-Forwarded-Proto có thể chứa chuỗi giá trị từ nhiều proxy. Chỉ tin chúng khi request đến từ proxy nằm trong trust boundary và cấu hình proxy đã loại bỏ hoặc ghi đè giá trị do client tự gửi. Không lấy giá trị đầu/cuối tùy ý để xác định IP, host hoặc scheme tin cậy.

## 5. Các header đặc biệt cần xử lý nghiêm ngặt

| Header | Rủi ro khi lặp hoặc nhập nhằng | Chính sách nên áp dụng |
|---|---|---|
| Host (HTTP/1.1) | Định tuyến sai virtual host hoặc khác biệt giữa proxy và origin. | Yêu cầu một authority hợp lệ; từ chối nhiều Host hoặc giá trị xung đột. |
| :authority (HTTP/2/3) | Xác định authority của request; duplicate pseudo-header không hợp lệ. | Yêu cầu đúng số lượng và thứ tự theo giao thức; kiểm tra nhất quán với Host nếu Host được gửi. |
| Content-Length | Nhiều giá trị khác nhau làm nhập nhằng body framing. | Từ chối giá trị không hợp lệ hoặc xung đột; xử lý giá trị lặp giống nhau theo quy tắc HTTP đã chọn. |
| Transfer-Encoding | Có thể xung đột với Content-Length hoặc khác biệt giữa parser. | Chỉ chấp nhận coding hợp lệ theo giao thức; xử lý nghiêm ngặt khi đồng thời có Content-Length. |
| Authorization | Nhiều credential có thể khiến gateway và app chọn khác nhau. | Thường từ chối nếu có nhiều giá trị; không tự chọn một giá trị. |
| Content-Type | Nhiều media type có thể làm các tầng parse body khác nhau. | Chỉ chấp nhận một giá trị hiệu lực theo hợp đồng. |
| Cookie | Gộp/split sai có thể làm thay đổi session hoặc tên cookie trùng. | Dùng parser cookie; giới hạn số lượng và kích thước; quy định duplicate cookie. |
| Connection | Chỉ định hop-by-hop field; có thể làm trung gian xử lý header khác nhau. | Tuân thủ hop-by-hop semantics và không chuyển tiếp field bị Connection liệt kê. |
| Set-Cookie (response) | Comma-join làm hỏng Expires và cookie boundary. | Giữ mỗi Set-Cookie là một field riêng. |

## 6. Content-Length, Transfer-Encoding và request smuggling

Body framing là khu vực đặc biệt nhạy cảm. Nếu reverse proxy và origin server không thống nhất nơi request body kết thúc, byte được xem là phần body ở tầng này có thể bị xem là request tiếp theo ở tầng khác. Request smuggling thường khai thác sự khác biệt đó.

### 6.1. Content-Length lặp

Content-Length khai báo số octet của message body. Nếu có nhiều giá trị Content-Length:

- Nếu tất cả giá trị hợp lệ và giống hệt nhau, RFC HTTP/1.1 cho phép recipient từ chối request hoặc chuẩn hóa thành một Content-Length hợp lệ trước khi xác định độ dài body.
- Nếu giá trị không hợp lệ hoặc khác nhau, đây là lỗi framing không thể phục hồi an toàn; phải từ chối.
- Không để proxy chọn giá trị đầu còn origin chọn giá trị cuối.

Ví dụ minh họa hai field xung đột:

~~~http
Content-Length: 12
Content-Length: 40
~~~

Một request có các giá trị như vậy phải bị từ chối. Không tự chọn một giá trị để tiếp tục xử lý. Khi framing không rõ, đóng hoặc reset kết nối theo hành vi của giao thức/server để tránh byte còn lại bị diễn giải như request khác.

### 6.2. Transfer-Encoding cùng Content-Length

Sender không được gửi đồng thời Transfer-Encoding và Content-Length. Với HTTP/1.1, khi cả hai cùng xuất hiện, Transfer-Encoding có precedence trong việc xác định framing theo quy tắc giao thức; recipient nên coi đây là lỗi và đóng kết nối sau khi phản hồi vì có thể là dấu hiệu request smuggling. Proxy cần loại bỏ hoặc xử lý nhất quán Content-Length theo đúng RFC khi chuyển tiếp.

Không cấu hình proxy và origin để một bên ưu tiên Content-Length còn bên kia ưu tiên Transfer-Encoding. Không tự viết parser framing nếu server HTTP đã cung cấp parser được duy trì và kiểm tra bảo mật.

### 6.3. Chuỗi proxy và origin

Kiểm tra framing ở một tầng chưa đủ nếu request đi qua nhiều tầng. Cần xác minh:

- Proxy có parse và tái tạo request theo một biểu diễn canonical không?
- Proxy có loại bỏ header framing mâu thuẫn trước khi chuyển tiếp không?
- Origin có dùng cùng semantics với proxy không?
- Kết nối keep-alive có bị giữ lại sau lỗi framing không?
- HTTP/2 hoặc HTTP/3 được chuyển đổi sang HTTP/1.1 ở đâu, và header được ánh xạ thế nào?

Kiểm thử end-to-end qua đúng đường production. Không chỉ gửi request trực tiếp đến origin nếu kiến trúc thực tế luôn có CDN hoặc reverse proxy.

## 7. HTTP/2 và HTTP/3 có giới hạn header riêng

HTTP/2 và HTTP/3 truyền header dưới dạng field section được nén bằng HPACK hoặc QPACK. Kích thước trên wire có thể nhỏ hơn đáng kể so với kích thước sau giải nén. Vì vậy, giới hạn byte của frame hoặc compressed block không đủ để kiểm soát tổng dữ liệu parser phải tạo ra.

Các điểm cần kiểm soát:

- Giới hạn tổng kích thước field section sau giải nén theo cấu hình server.
- Giới hạn số field và độ dài từng field.
- Giới hạn tài nguyên cho bảng nén động và xử lý header block.
- Từ chối pseudo-header trùng hoặc sai thứ tự; pseudo-header phải xuất hiện trước regular header theo quy tắc giao thức.
- Không chấp nhận connection-specific header trong HTTP/2/3 theo quy định giao thức; trường TE chỉ được phép với giá trị trailers trong HTTP/2.
- Khi chuyển đổi HTTP/2/3 sang HTTP/1.1, chuẩn hóa và kiểm tra lại duplicate, framing và authority.

Đừng giả định HTTP/2 hoặc HTTP/3 loại bỏ rủi ro header flooding. Header compression giảm byte truyền nhưng có thể tạo chi phí giải nén, allocation và parser work. Đặt giới hạn decoded field section và kiểm thử với server/proxy đang dùng.

## 8. Trailer không phải nơi ghi đè header quan trọng

HTTP trailer xuất hiện sau body trong một số message framing. Trailer có thể mang metadata bổ sung nhưng không nên được dùng để thay thế thông tin cần thiết trước khi xử lý body, như Content-Length, Host, Authorization hoặc các field định tuyến và xác thực. Server cần kiểm tra trailer theo quy tắc giao thức, giới hạn số lượng/kích thước và chỉ chấp nhận field được phép trong trailer.

Không hợp nhất trailer vào header ban đầu theo cách khiến ứng dụng hiểu trailer như một field đã có trước khi body được xử lý. Nếu ứng dụng hỗ trợ checksum hoặc metadata trong trailer, định nghĩa rõ field được phép, thời điểm xác minh và cách xử lý khi trailer thiếu hoặc sai.

## 9. Áp dụng giới hạn tại gateway và origin

Giới hạn cần được thực thi càng sớm càng tốt, thường ở CDN/load balancer/reverse proxy hoặc HTTP server trước khi request đến application middleware. Ứng dụng vẫn cần kiểm tra các quy tắc theo semantics nghiệp vụ và không được tin rằng mọi đường vào đều đi qua cùng gateway.

Một cấu hình nhiều tầng nên xác định:

1. **Edge/gateway:** tổng header bytes, timeout nhận header, field count và giới hạn field value.
2. **HTTP server:** parser strict, giới hạn header section và hành vi từ chối malformed/duplicate framing.
3. **Framework/application:** kiểm tra duplicate theo từng field, allowlist header được sử dụng và giới hạn cookie/authentication metadata.
4. **Downstream service:** nhận dữ liệu đã canonicalize; không parse lại raw header theo một quy tắc khác.

Không nhất thiết mọi tầng phải có cùng một con số nội bộ, nhưng phải có một hợp đồng end-to-end: request được chấp nhận ở edge không được trở thành request nhập nhằng hoặc vượt ngân sách ở origin. Có thể đặt edge limit thấp hơn origin để bảo vệ tổng thể, miễn là không tạo cách diễn giải khác nhau.

### 9.1. Ví dụ middleware kiểm tra header ở application layer

Ví dụ Node.js minh họa kiểm tra chính sách trên header đã được HTTP server parse:

~~~js
function validateRequestHeaders(req) {
  const rawHeaders = req.rawHeaders;
  const maxFieldLines = 80;
  const maxNameChars = 128;
  const maxValueChars = 8_192;

  if (rawHeaders.length / 2 > maxFieldLines) {
    throw new Error("Quá nhiều header field");
  }

  for (let index = 0; index < rawHeaders.length; index += 2) {
    const name = rawHeaders[index];
    const value = rawHeaders[index + 1];

    if (name.length > maxNameChars || value.length > maxValueChars) {
      throw new Error("Header field vượt giới hạn");
    }
  }
}
~~~

Đây chỉ là lớp kiểm tra bổ sung sau khi Node.js HTTP parser đã đọc header. rawHeaders lưu các cặp tên/giá trị mà parser cung cấp, nhưng không đại diện chính xác cho mọi byte trên wire và không thay thế giới hạn ở HTTP server/proxy. Các ngưỡng trong ví dụ là minh họa; cần đo traffic và cấu hình theo endpoint. Không tự dùng middleware này để xử lý Content-Length/Transfer-Encoding framing; việc đó thuộc parser HTTP.

### 9.2. Kiểm tra duplicate theo field cụ thể

Với field nhạy cảm cần duy nhất một giá trị, ứng dụng có thể đếm số lần xuất hiện trong raw header representation mà server cung cấp rồi từ chối nếu lặp. Ví dụ logic khái niệm:

~~~js
function countHeaderOccurrences(rawHeaders, expectedName) {
  const expected = expectedName.toLowerCase();
  let count = 0;

  for (let index = 0; index < rawHeaders.length; index += 2) {
    if (rawHeaders[index].toLowerCase() === expected) {
      count += 1;
    }
  }
  return count;
}

function requireSingleHeader(req, name) {
  if (countHeaderOccurrences(req.rawHeaders, name) !== 1) {
    throw new Error("Header phải xuất hiện đúng một lần");
  }
}
~~~

Chỉ dùng kiểu kiểm tra này cho field mà hợp đồng thực sự yêu cầu một giá trị, chẳng hạn một số ứng dụng chọn chính sách strict cho Authorization hoặc Content-Type. Không áp dụng requireSingleHeader cho mọi field: Accept, Cache-Control hoặc các field dạng list có thể hợp lệ khi xuất hiện nhiều lần; Set-Cookie ở response phải giữ nhiều dòng riêng. Server có thể đã chuẩn hóa hoặc từ chối một số trường hợp trước khi middleware chạy.

## 10. Xử lý header từ client và tạo header đầu ra

Không tin header chỉ vì tên của nó trông như metadata nội bộ. Client có thể tự gửi X-Forwarded-For, X-User-Role hoặc X-Tenant-ID. Chỉ dùng giá trị do proxy đáng tin cậy ghi đè và xác minh danh tính proxy theo trust boundary. Không dùng header do client kiểm soát làm căn cứ authorization nếu không có xác thực server-side.

Khi ứng dụng tạo response header từ dữ liệu động:

- Không nối dữ liệu không tin cậy vào header value nếu chưa kiểm tra CR, LF và ký tự điều khiển theo quy tắc.
- Dùng API response header của framework để đặt tên và giá trị, không tự tạo raw response line.
- Validate URL trong Location theo policy redirect.
- Giới hạn kích thước Set-Cookie và số cookie được tạo.
- Không đưa token, password hoặc dữ liệu cá nhân vào header không cần thiết.
- Không ghi giá trị nhạy cảm vào log hoặc trace.

Kiểm soát header đầu ra giúp tránh response splitting và rò rỉ dữ liệu. Đây là phần bổ sung cho kiểm soát request header; cả hai cần tuân thủ cùng một hợp đồng về field syntax và kích thước.

## 11. Phản hồi khi header vượt giới hạn hoặc sai cấu trúc

Chọn phản hồi phù hợp với giao thức và mức độ lỗi:

- Header section quá lớn: HTTP 431 Request Header Fields Too Large là status phù hợp trong nhiều HTTP API.
- Request có cú pháp header sai hoặc duplicate field bị cấm: thường trả 400 Bad Request.
- Lỗi framing hoặc nghi ngờ request smuggling: từ chối và đóng/reset kết nối theo hành vi của HTTP server; không tái sử dụng kết nối với byte còn lại chưa được xác định.
- Quá thời gian nhận header: server có thể timeout và đóng kết nối theo cấu hình.

Không trả stack trace, parser internals hoặc toàn bộ header đã nhận. Thông báo cho client nên ngắn và ổn định; chi tiết vận hành ghi trong log có kiểm soát.

Log nên ghi loại lỗi, endpoint, correlation ID, giao thức, tầng phát hiện và số lượng/kích thước quan sát được. Redact Authorization, Cookie, Set-Cookie, proxy credentials và token. Giới hạn số byte log, số dòng và tần suất ghi lỗi để header flooding không kéo theo log flooding.

## 12. Kiểm thử header count, length và duplicate

Kiểm thử phải đi qua đúng gateway, protocol termination và origin server. Test unit cho middleware không thể chứng minh proxy và backend thống nhất framing.

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Total size | Header section dưới ngưỡng, đúng ngưỡng và vượt một byte. | Chấp nhận trong ngân sách; từ chối vượt ngưỡng. |
| Field count | 0, giới hạn, giới hạn + 1 field. | Count được đếm đúng; request quá nhiều field bị từ chối. |
| Field name | Tên dài, rỗng, ký tự không hợp lệ, case khác nhau. | Từ chối syntax sai; tên được so sánh case-insensitive. |
| Field value | Giá trị rất dài, CR/LF hoặc control character không hợp lệ. | Từ chối trước khi vào business logic. |
| Duplicate list field | Accept hoặc Cache-Control xuất hiện nhiều dòng. | Parser giữ đúng semantics danh sách; không làm sai dấu phân cách. |
| Duplicate Set-Cookie | Nhiều cookie response. | Giữ thành nhiều field riêng, không comma-join. |
| Duplicate Authorization | Hai credential hoặc hai cách viết hoa/thường. | Chính sách strict từ chối; không chọn đầu/cuối tùy tầng. |
| Duplicate Host / :authority | Nhiều giá trị hoặc authority xung đột. | Request bị từ chối hoặc xử lý theo quy tắc giao thức thống nhất. |
| Content-Length | Giá trị lặp giống nhau, khác nhau, sai định dạng. | Xử lý đúng RFC; giá trị xung đột bị từ chối. |
| TE + CL | Cả Transfer-Encoding và Content-Length xuất hiện. | Phát hiện framing anomaly; không chuyển tiếp nhập nhằng. |
| HTTP/2/3 size | Header block nén nhỏ nhưng decoded size lớn. | Áp giới hạn sau giải nén và kiểm soát compression resource. |
| Pseudo-header | Duplicate, sai thứ tự hoặc thiếu pseudo-header bắt buộc. | Từ chối theo quy tắc HTTP/2/3. |
| Trailer | Trailer quá lớn hoặc chứa field không được phép. | Từ chối hoặc bỏ qua theo policy; không ghi đè header framing/auth. |
| Slow header | Header được gửi rất chậm hoặc từng byte. | Timeout/rate control ngăn giữ connection quá lâu. |
| Proxy differential | Cùng request qua edge và origin. | Cùng cách parse, canonicalize và quyết định chấp nhận/từ chối. |
| Logging | Header chứa token và giá trị dài. | Log được redact và giới hạn; không tạo log amplification. |

Với Content-Length và Transfer-Encoding, dùng bộ kiểm thử request framing do nhóm bảo mật phê duyệt trong môi trường cô lập. Không thử các request nhập nhằng trên hệ thống production hoặc hạ tầng dùng chung. Kiểm tra connection reuse sau lỗi để xác minh byte còn lại không bị diễn giải thành request khác.

## 13. Checklist thiết kế và review

1. Gateway và origin có giới hạn tổng header bytes không?
2. Có giới hạn field count, name length và value length riêng không?
3. Với HTTP/2/3, có giới hạn decoded field-section size sau HPACK/QPACK không?
4. Header parser có từ chối tên field sai cú pháp, whitespace bất hợp lệ và CR/LF trong value không?
5. Tên field có được so sánh case-insensitive không?
6. Duplicate policy có được định nghĩa theo từng field thay vì dùng một quy tắc chung không?
7. Host/:authority, Authorization, Content-Type, Cookie và forwarded headers có chính sách riêng không?
8. Content-Length lặp và Transfer-Encoding cùng Content-Length có được xử lý theo RFC, thống nhất giữa proxy và origin không?
9. HTTP/2/3 pseudo-header và trailer có được kiểm tra đúng quy tắc không?
10. Proxy có loại bỏ header client giả mạo trước khi thêm metadata tin cậy không?
11. Response header động có được kiểm tra CR/LF, URL và giới hạn kích thước không?
12. Log có redact secret, giới hạn dung lượng và tránh log amplification không?
13. Test có chạy qua toàn bộ proxy-to-origin path và bao gồm connection reuse không?

Giới hạn header count và length bảo vệ tài nguyên; duplicate policy bảo vệ tính nhất quán về ý nghĩa. Hãy định nghĩa ngưỡng cho tổng section, từng field và số field; sau đó xử lý duplicate theo grammar của từng header. Đặc biệt, framing headers như Content-Length và Transfer-Encoding phải được parse nghiêm ngặt và thống nhất giữa mọi tầng HTTP. Kiểm thử qua toàn tuyến proxy-to-origin giúp xác nhận request được chấp nhận ở một tầng sẽ có cùng cách hiểu ở tầng tiếp theo.
