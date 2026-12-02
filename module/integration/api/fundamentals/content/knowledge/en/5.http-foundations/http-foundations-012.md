# Đọc và diễn giải thông điệp HTTP thô với công cụ dòng lệnh

## 1. Vì sao người thiết kế API cần đọc được thông điệp HTTP?

Một API không chỉ là hàm nhận JSON và trả JSON. Giữa hai hệ thống tích hợp còn có **phương thức HTTP, đích request, phiên bản giao thức, header, nội dung body, mã trạng thái, proxy, TLS, timeout và các quy tắc truyền tải**. Những chi tiết này quyết định hai bên hiểu đúng hợp đồng hay không.

Ví dụ client gọi API tạo đơn và nhận **415 Unsupported Media Type**. Payload JSON có thể hoàn toàn đúng về cú pháp, nhưng client quên gửi **Content-Type: application/json**. Nếu chỉ nhìn đối tượng trong SDK, lập trình viên dễ đi tìm lỗi trong dữ liệu đơn hàng dù vấn đề nằm ở header. Hoặc client nhìn thấy timeout sau POST và tự gửi lại đơn, trong khi server đã commit trước khi response bị thất lạc.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Khả năng quan sát và diễn giải thông điệp HTTP giúp xác minh hợp đồng ấy qua các góc độ: request-response, dữ liệu trao đổi, lỗi, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng.

**Sau bài học, người học có thể:**

1. Phân tích request line, status line, header, body và quy tắc phân định thông điệp HTTP/1.1.
2. Dùng **curl** để xem request, response, redirect, status, thời gian và nội dung truyền.
3. Tự dựng một request HTTP/1.1 dạng văn bản tới máy chủ thử nghiệm bằng công cụ dòng lệnh.
4. Phân biệt thông điệp HTTP/1.1 dạng chữ với HTTP/2, HTTP/3 và dữ liệu đã mã hóa bởi TLS.
5. Tìm nguyên nhân phổ biến của lỗi 400, 401, 403, 404, 405, 406, 409, 412, 415, 422, 429, 502, 503 và 504 từ bằng chứng trao đổi.
6. Ghi nhận kết quả điều tra có thể lặp lại mà không làm lộ token hoặc dữ liệu nhạy cảm.

**Phạm vi:** Ví dụ raw request/status line ở đây chủ yếu áp dụng cho **HTTP/1.1**. Với HTTP/2 và HTTP/3, dòng lệnh vẫn hữu ích nhưng định dạng thực trên đường truyền **không còn là các dòng văn bản HTTP/1.1**.

## 2. Trước khi mở terminal: phân biệt bốn lớp quan sát

Một lời gọi API có thể đi qua những lớp sau:

~~~text
Ứng dụng / SDK
   |
   |  Gọi "getOrder(id)" hoặc xây dựng payload
   v
HTTP client (curl, thư viện, browser)
   |
   |  Phương thức, URI, header, body; mã hóa HTTP
   v
TLS / kết nối / proxy / gateway
   |
   |  Byte mã hóa, framing, định tuyến, kết nối
   v
API server
   |
   |  Parse HTTP, xác thực, validate, xử lý nghiệp vụ
   v
Response quay lại theo các lớp tương ứng
~~~

| Lớp quan sát | Thấy gì? | Không tự chứng minh được điều gì? |
| --- | --- | --- |
| **SDK / code** | Hàm gọi, đối tượng request/response, exception | Byte HTTP thực tế có giống đối tượng đã tạo không |
| **curl -v / -i** | HTTP method/target/header, status/header/body theo cách curl trình bày | Chắc chắn đây là byte nguyên trạng trên mạng ở mọi phiên bản HTTP |
| **Packet capture** | Gói TCP/UDP và byte truyền; với HTTPS thường là dữ liệu TLS đã mã hóa | Nội dung HTTP ở dạng rõ nếu chưa có giải mã phù hợp |
| **Log gateway/server** | Những gì thành phần đó nhận, phân tích và trả | Client đã nhận đầy đủ response hoặc downstream chắc chắn chưa commit |

**Một cách xem không thay thế các cách khác.** Chẳng hạn một gateway có thể thay đổi header, giải nén hoặc trả 502 thay backend. Khi cần khẳng định “server đã nhận gì”, hãy đối chiếu góc nhìn caller với log gateway và server, giữ cùng request ID hoặc trace ID.

## 3. Cấu trúc cơ bản của HTTP/1.1 request

Một HTTP/1.1 request dạng văn bản thường có ba phần: **request line**, **header section**, **dòng trống**, rồi **body nếu có**.

~~~http
GET /v1/orders/ord_42?include=items HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-Id: req-42

~~~

Sơ đồ:

~~~text
GET /v1/orders/ord_42?include=items HTTP/1.1
|   |                                |
|   |                                +-- Phiên bản HTTP
|   +-- Request target: đường dẫn và query
+-- Method

Host: api.example.test                <-- Header field
Accept: application/json              <-- Header field
X-Request-Id: req-42                  <-- Header field
                                      <-- Dòng trống kết thúc headers
[Body nếu phương thức và hợp đồng có sử dụng]
~~~

### 3.1. Request line

Cấu trúc thông thường:

~~~text
METHOD SP request-target SP HTTP-version CRLF
~~~

Trong đó:

- **METHOD:** phương thức như GET, POST, PUT, PATCH, DELETE, HEAD.
- **request-target:** phần đích được gửi trong request line. Thường là **đường dẫn + query** khi gửi trực tiếp đến origin server bằng HTTP/1.1.
- **HTTP-version:** ví dụ **HTTP/1.1**.
- **SP:** dấu cách ASCII; **CRLF:** hai byte **\r\n** kết thúc dòng.

Ví dụ **GET /v1/orders?status=paid&pageSize=50 HTTP/1.1** có query được ngăn bởi dấu **?**; hai cặp tham số được nối bằng **&**. Ký tự như khoảng trắng và chữ có dấu trong URI phải được mã hóa phù hợp; đừng chèn khoảng trắng thô vào request target.

Khi làm việc với proxy HTTP, dạng **absolute-form** của request target có thể xuất hiện, chẳng hạn **GET http://example.test/path HTTP/1.1**. Lệnh **CONNECT** có dạng request target đặc biệt để thiết lập tunnel. Vì vậy không nên kết luận mọi HTTP/1.1 request đều chỉ chứa đường dẫn.

### 3.2. Headers

Các dòng header có dạng **field-name: field-value**.

| Header | Vai trò trong API tích hợp |
| --- | --- |
| **Host** | Xác định tên host/authority đích trong HTTP/1.1; quan trọng khi nhiều dịch vụ chung địa chỉ IP |
| **Accept** | Những kiểu biểu diễn response mà client chấp nhận |
| **Content-Type** | Kiểu biểu diễn của body đang gửi, ví dụ **application/json** |
| **Authorization** | Chứng thực của request, thường chứa thông tin nhạy cảm |
| **Content-Length** | Độ dài body theo byte trong trường hợp dùng cơ chế này |
| **Transfer-Encoding** | Cách mã hóa truyền tải của message body trong HTTP/1.1, ví dụ **chunked** |
| **Content-Encoding** | Cách mã hóa nội dung biểu diễn, ví dụ **gzip** |
| **If-Match** | Điều kiện sửa tài nguyên dựa trên entity tag để chống ghi đè nhầm |
| **If-None-Match** | Kiểm tra điều kiện cache hoặc thao tác có điều kiện |
| **Idempotency-Key** | Header ứng dụng thường dùng để nhận diện cùng một ý định ghi, nếu server hỗ trợ |
| **traceparent / X-Request-Id** | Thông tin liên kết lời gọi để quan sát, theo chuẩn hoặc quy ước tương ứng |

Tên trường HTTP **không phân biệt chữ hoa/thường**; **content-type** và **Content-Type** được hiểu cùng tên. Tuy nhiên, **giá trị** có thể có quy tắc phân biệt hoa/thường tùy header, và **không được tùy tiện gộp các header trùng tên**. Ví dụ, nhiều trường **Set-Cookie** cần được xử lý theo quy tắc riêng.

**Host** là header HTTP, còn **TLS SNI** được sử dụng trong quá trình thiết lập TLS để thông báo tên máy chủ đích. Chúng thường tương ứng nhưng nằm ở **hai lớp khác nhau**; khi chẩn đoán định tuyến sai, phải xem cả URL, Host, proxy và SNI.

### 3.3. Dòng trống và body

Trong HTTP/1.1, mỗi dòng header kết thúc bằng **CRLF**. **Một dòng CRLF rỗng** kết thúc header section:

~~~text
Host: api.example.test\r\n
Accept: application/json\r\n
\r\n
[body bắt đầu ở đây nếu có]
~~~

Các chuỗi **\r\n** trên là **ký hiệu mô tả byte**, không phải bốn ký tự in ra trong request thật. Một terminal thường không hiện rõ sự khác nhau giữa CRLF và chỉ LF; khi cần xem chính xác, dùng công cụ hiển thị byte/hex.

Không phải mọi request đều có body. GET thông thường không mang body và ngữ nghĩa của nội dung trong GET không được định nghĩa chung như một cách lọc dữ liệu; tham số tìm kiếm thường ở URI. POST/PUT/PATCH thường mang body nhưng **nội dung và ý nghĩa cụ thể do hợp đồng API quy định**, không chỉ do tên method.

## 4. Cấu trúc HTTP/1.1 response

Một response có **status line**, **headers**, **dòng trống**, sau đó là **body nếu quy tắc cho phép**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: private, no-store
Content-Length: 42

{"id":"ord_42","status":"PAID","items":[]}
~~~

Body JSON ở ví dụ là **42 byte ASCII**, phù hợp **Content-Length: 42**. Với nội dung tiếng Việt hoặc có mã hóa/nén, số byte phải đo theo biểu diễn thực, không đếm “ký tự nhìn thấy”.

### 4.1. Status line

~~~text
HTTP-version SP status-code SP reason-phrase CRLF
~~~

Ở HTTP/1.1, **200** là mã trạng thái; **OK** là cụm mô tả truyền thống (*reason phrase*). Khi máy xử lý response, hãy dựa vào **mã số**, không phân tích chuỗi **OK**, **Not Found** hay bản dịch của chúng. HTTP/2 và HTTP/3 không sử dụng status line dạng văn bản như HTTP/1.1.

Các nhóm status:

| Nhóm | Ý nghĩa tổng quát | Ví dụ |
| --- | --- | --- |
| **1xx** | Thông tin trong quá trình xử lý | 100 Continue |
| **2xx** | Thành công theo semantics của thao tác | 200, 201, 202, 204 |
| **3xx** | Chuyển hướng hoặc xử lý điều kiện | 301, 302, 304, 307, 308 |
| **4xx** | Vấn đề với request/điều kiện phía client | 400, 401, 403, 404, 409, 412, 415, 429 |
| **5xx** | Server/gateway không thể hoàn tất yêu cầu | 500, 502, 503, 504 |

Không phải mọi status đều mang response body. Ví dụ response của **HEAD** không có body, các response **1xx**, **204** và **304** cũng không mang content body theo semantics HTTP. Vì vậy đừng kết luận thiếu body luôn là lỗi, và cũng đừng suy ra body phải có chỉ từ **Content-Type**.

### 4.2. Headers liên quan đến representation, cache và điều kiện

Trong response ví dụ:

- **Content-Type: application/json** cho client biết body thuộc kiểu JSON.
- **ETag: "order-v7"** là validator do server tạo, có thể dùng với **If-Match** hoặc **If-None-Match** theo quy tắc.
- **Cache-Control: private, no-store** diễn đạt chính sách cache của ví dụ, không nên suy ra mọi API đều cấm cache.
- **Content-Length: 42** mô tả độ dài phần nội dung theo quy tắc HTTP/1.1 ở ví dụ.

Client cần kiểm tra **status, Content-Type, body và hợp đồng nghiệp vụ**. Trả HTTP 200 không tự chứng minh JSON đúng schema hoặc thao tác nghiệp vụ phụ đã hoàn tất.

## 5. Chuẩn bị công cụ và môi trường thử

Công cụ cơ bản:

| Công cụ | Dùng để làm gì? | Ghi chú |
| --- | --- | --- |
| **curl** | Gửi HTTP request, xem request/response, trace, thời gian | Có trên nhiều hệ điều hành; tùy bản build hỗ trợ HTTP/2/3 |
| **jq** | Đọc/chọn trường trong JSON response | Tùy chọn, không cần để xem HTTP thô |
| **nc / netcat** | Tạo kết nối TCP và gửi các dòng HTTP/1.1 do mình viết | Chỉ thích hợp với HTTP thuần hoặc lab nội bộ; không tự xử lý TLS |
| **openssl s_client** | Mở kết nối TLS thử nghiệm, gửi HTTP/1.1 bằng tay | Cần thiết lập SNI, chứng thư và ALPN phù hợp |
| **hexdump / xxd** | Hiển thị byte khi cần kiểm tra CRLF hoặc body nhị phân | Tên/lệnh có thể khác theo OS |

Trong các lệnh minh họa, **https://api.example.test** là **endpoint giả định** cho hợp đồng lớp học, không phải dịch vụ công khai có thể gọi ngay. Hãy thay bằng endpoint được phép sử dụng trong môi trường thử nghiệm. Với lệnh cần một host công khai đơn giản, dùng **https://example.com/** chỉ để quan sát HTTP và TLS; status/header thực tế có thể thay đổi.

**Windows PowerShell 5.1:** tên **curl** có thể là alias của **Invoke-WebRequest**, không phải chương trình curl. Dùng **curl.exe** để chạy đúng các tùy chọn bên dưới. Trên Linux/macOS hoặc các shell có bản curl chuẩn, dùng **curl**.

### 5.1. Xác minh công cụ hiện có

~~~bash
curl --version
~~~

Trên PowerShell:

~~~powershell
curl.exe --version
~~~

Kết quả cho biết phiên bản và các tính năng như **HTTP2**, **HTTP3**, **OpenSSL/Schannel** tùy bản build. Đừng mặc định một tùy chọn HTTP/3 hay HTTP/2 được hỗ trợ trên mọi máy chỉ vì curl đã cài.

## 6. Thực hành đầu tiên: xem status và body bằng curl

### 6.1. Lệnh cơ bản

~~~bash
curl -i --http1.1 https://example.com/
~~~

Các tùy chọn:

- **-i** hoặc **--include:** in header của response cùng với body.
- **--http1.1:** yêu cầu curl sử dụng HTTP/1.1 cho kết nối HTTP, giúp ví dụ status line dạng văn bản dễ nhận biết.
- Nếu không đặt **-X**, curl thường dùng GET cho yêu cầu đọc này.

Đầu ra (rút gọn, **chỉ minh họa**):

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Length: 1256

<!doctype html>
<html>...</html>
~~~

Đừng học thuộc **Content-Length** hoặc status của một website bên ngoài từ đoạn minh họa: các giá trị thực phụ thuộc máy chủ, CDN, thời điểm, nén và những thay đổi của dịch vụ.

Khi dùng **-i**, cần nhận biết nơi kết thúc header section và nơi body bắt đầu. Với redirect hoặc response trung gian như **100 Continue**, có thể có **nhiều khối header** trong cùng một lần gọi curl.

### 6.2. Chỉ xem response headers

~~~bash
curl -I --http1.1 https://example.com/
~~~

**-I / --head** thường khiến curl thực hiện **HEAD**, chỉ nhận headers. Một số server có thể xử lý HEAD khác GET; không dùng kết quả HEAD để kết luận chính xác body của GET.

Nếu muốn **thực hiện GET thật nhưng chỉ ghi headers ra terminal**, dùng:

~~~bash
curl -sS -D - -o /dev/null --http1.1 https://example.com/
~~~

Trong đó:

- **-sS:** tắt tiến trình/hiển thị thông thường nhưng vẫn báo lỗi.
- **-D -:** xuất headers của response ra stdout.
- **-o /dev/null:** bỏ body trên Linux/macOS; trên Windows có thể dùng **-o NUL** khi chạy curl.exe.

Đây là cách hữu ích để kiểm tra header của **GET** mà không làm terminal ngập HTML/JSON.

### 6.3. Tách headers và body để kiểm tra

~~~bash
curl -sS --http1.1 \
  -D response-headers.txt \
  -o response-body.html \
  https://example.com/
~~~

Sau khi chạy, kiểm tra hai tệp bằng công cụ văn bản phù hợp. Tệp **response-headers.txt** có các khối headers mà curl nhận; **response-body.html** chứa body đã được curl lưu, có thể đã được xử lý theo lựa chọn giải mã/giải nén.

**Chỉ lưu dữ liệu của endpoint được phép kiểm tra.** Headers có thể chứa cookie, token hoặc thông tin nội bộ. Không commit các tệp debug có dữ liệu nhạy cảm vào repository.

## 7. Xem request và response bằng chế độ verbose

Lệnh quan trọng nhất cho việc đọc hợp đồng HTTP:

~~~bash
curl --http1.1 -v https://example.com/ -o /dev/null
~~~

Chế độ **-v / --verbose** in thông tin chẩn đoán, thường ra **stderr**, gồm DNS, kết nối, TLS, dòng request và dòng response được curl diễn giải. Các dòng bắt đầu bằng dấu **>** chỉ phần request, dấu **<** chỉ phần response. Dấu **\*** thường là thông báo chẩn đoán của curl.

Ví dụ rút gọn:

~~~text
* Connected to example.com (...) port 443
* SSL connection using TLSv1.3 ...
> GET / HTTP/1.1
> Host: example.com
> User-Agent: curl/...
> Accept: */*
>
< HTTP/1.1 200 OK
< Content-Type: text/html
< Content-Length: ...
<
~~~

Đây là **đầu ra chẩn đoán đã định dạng**, không phải bản chụp nguyên trạng mọi byte trên mạng. TLS khiến các byte HTTP thực được truyền đi ở dạng mã hóa; curl hiển thị dữ liệu trước khi mã hóa hoặc sau khi giải mã ở vị trí phù hợp.

### 7.1. Cách diễn giải từng dòng

| Dòng | Cách đọc |
| --- | --- |
| **Connected to ... port 443** | Curl đã thiết lập kết nối đến đích theo đường mạng/proxy tương ứng |
| **SSL connection using TLSv1.3** | Phiên TLS đã được thương lượng; cần xem thêm xác minh chứng thư nếu có lỗi |
| **> GET / HTTP/1.1** | Phương thức, request target và phiên bản request được curl trình bày |
| **> Host: example.com** | Authority/host dùng cho HTTP/1.1 |
| **> Accept: */*** | Client chấp nhận các media type theo biểu thức wildcard |
| **< HTTP/1.1 200 OK** | Response status được nhận |
| **< Content-Type: text/html** | Kiểu biểu diễn body mà server công bố |

Nếu terminal chỉ có **\*** và không có dòng **< HTTP/...**, có thể request chưa nhận được response HTTP hoàn chỉnh. Cần đọc lỗi thực tế của curl và phân biệt vấn đề DNS, TCP, TLS hay timeout.

### 7.2. Bẫy thường gặp khi đọc -v

- Curl có thể kết nối qua **proxy** nên phần output có thông báo CONNECT/tunnel.
- **-v** có thể hiển thị **Authorization**, **Cookie**, **Set-Cookie** hoặc URL có dữ liệu nhạy cảm. Không chia sẻ log nguyên trạng.
- Một số bản curl có thể tự chọn **HTTP/2** khi server hỗ trợ nếu không dùng **--http1.1**; lúc đó cách hiển thị header khác.
- Nội dung body có thể không xuất hiện nếu dùng **-o /dev/null**; đây là lựa chọn của lệnh, không chứng minh response không có body.
- Lỗi HTTP **404/500** không mặc định làm curl trả exit code khác 0. Cần phân biệt mã HTTP với exit code của chương trình.

## 8. Trace chi tiết: byte ứng dụng và thời gian

### 8.1. Trace dạng ASCII

~~~bash
curl --http1.1 --trace-ascii - https://example.com/ -o /dev/null
~~~

**--trace-ascii -** gửi nhật ký trace tới stdout, có thể bao gồm dữ liệu gửi/nhận và thông tin kết nối. Dấu **-** ở đây chỉ stdout của file trace theo cú pháp curl.

Để có mốc thời gian:

~~~bash
curl --http1.1 --trace-ascii - --trace-time \
  https://example.com/ -o /dev/null
~~~

Muốn xem dạng có byte hex trong trace, có thể dùng **--trace -** thay **--trace-ascii -**. Không bật cả hai rồi kỳ vọng hai bản trace độc lập; chúng là các chế độ chẩn đoán thay thế.

**Lưu ý rất quan trọng:** trace của curl thường ghi dữ liệu tại **tầng ứng dụng của curl**, không phải packet capture chứng minh từng byte TLS/TCP hoặc từng HTTP/2 frame đúng như phát trên dây. Khi dùng HTTPS, dữ liệu HTTP hiện trong trace có thể đã giải mã; đây là tính năng debug nhưng cũng là **rủi ro lộ bí mật**.

### 8.2. Kiểm tra độ dài và ký tự xuống dòng

HTTP/1.1 dùng **CRLF** để ngăn dòng phần đầu thông điệp. Nếu cần xác minh body có byte lạ hoặc ký tự xuống dòng, lưu body và xem theo hex.

~~~bash
curl -sS --http1.1 -o body.bin https://example.com/
hexdump -C body.bin
~~~

Trên hệ thống có **xxd**, có thể dùng:

~~~bash
xxd body.bin
~~~

**Không thể khẳng định byte header HTTP/1.1 từ body.bin**, vì lệnh trên chỉ lưu body mà curl chuyển ra. Muốn chẩn đoán CRLF ở phần header, dùng trace phù hợp hoặc thực hành kết nối HTTP/1.1 có kiểm soát bằng netcat như phần 13.

Với response có gzip hoặc HTTP/2, thao tác lưu và giải mã có thể khác byte trên mạng. Vì vậy phải ghi rõ **đang đo byte của representation, body đã giải mã hay byte truyền tải**.

## 9. Đọc một request có JSON body

Giả sử API thử nghiệm hỗ trợ:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: demo-intent-42
Content-Length: 15

{"id":"ord_42"}
~~~

Dòng **Content-Length: 15** chính xác với chuỗi ASCII **{"id":"ord_42"}** trong ví dụ. Một request thật còn có thể chứa nhiều header do client/gateway tạo.

### 9.1. Gửi bằng curl

~~~bash
curl --http1.1 -i \
  -X POST 'https://api.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-intent-42' \
  --data-binary '{"id":"ord_42"}'
~~~

Mục đích từng thành phần:

- **-X POST** chỉ định phương thức (trong ví dụ này có thể không cần vì dùng **--data-binary** thường khiến curl chọn POST).
- **-H** đặt header cần thiết theo hợp đồng.
- **--data-binary** gửi dữ liệu được cung cấp theo dạng byte, thuận tiện khi cần giữ nguyên xuống dòng/byte của payload.
- **-i** hiện status và header của response.

Nếu muốn dùng tệp JSON, dùng:

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary @order.json \
  https://api.example.test/v1/orders
~~~

Với **--data-binary @order.json**, curl đọc nội dung tệp; số byte thực tế có thể khác ví dụ nếu tệp có newline cuối, UTF-8 nhiều byte hoặc khoảng trắng. Không tự khai báo **Content-Length: 15** trong lệnh dùng tệp khi chưa đo đúng kích thước. Curl sẽ tự quản lý framing cần thiết.

### 9.2. Vì sao -d khác --data-binary?

**-d / --data** có những quy tắc xử lý dữ liệu đầu vào; khi đọc từ tệp bằng **@file**, nó có thể xử lý/xóa một số ký tự CR/LF trước khi gửi. **--data-binary** giúp giữ nguyên byte từ tệp trong tình huống cần đối chiếu chính xác.

Nếu dùng **-d** mà không đặt **Content-Type**, curl thường chọn **application/x-www-form-urlencoded** cho request body. Khi gửi JSON, phải khai báo **Content-Type: application/json** theo hợp đồng.

Không nhầm:

- **Content-Type:** “body **tôi gửi** đang được biểu diễn như thế nào?”
- **Accept:** “response **tôi muốn nhận** có kiểu biểu diễn nào?”

Đặt **Accept: application/json** không tự làm request body trở thành JSON.

### 9.3. Ví dụ lỗi Content-Type

Request có body JSON nhưng khai báo kiểu khác:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"id":"ord_42"}
~~~

Nếu endpoint chỉ hỗ trợ **application/json**, server có thể trả:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
~~~

Cùng body có thể thành công khi **Content-Type** đúng và validation đạt. Mã **415** thường chỉ vấn đề **kiểu media/content encoding không được hỗ trợ**, không phải chứng minh JSON bên trong sai cú pháp.

## 10. Dùng công cụ dòng lệnh để gửi query và header có điều kiện

### 10.1. URI encoding cho query parameter

Với ký tự cách hoặc tiếng Việt, không ghép URL tùy ý bằng chuỗi có khoảng trắng:

~~~bash
curl --http1.1 -G \
  --data-urlencode 'q=áo sơ mi' \
  --data-urlencode 'pageSize=20' \
  'https://api.example.test/v1/products'
~~~

**-G** đưa các tham số dữ liệu vào query thay vì request body; **--data-urlencode** mã hóa tham số phù hợp. Khi xem **-v**, bạn có thể thấy request target có các chuỗi phần trăm **%XX**.

Không nên giả định mã hóa query, path segment, form data và JSON string có thể dùng chung cách nối chuỗi đơn giản. Khi kiểm tra lỗi **400**, hãy so sánh URL được công cụ gửi với URL bạn định gửi.

### 10.2. Thao tác cập nhật có điều kiện bằng ETag

Client đọc tài nguyên:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ord_42","status":"NEW"}
~~~

Khi sửa trạng thái, client gửi validator đã nhận:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "order-v7"

{"status":"PAID"}
~~~

Curl tương ứng:

~~~bash
curl --http1.1 -i \
  -X PATCH 'https://api.example.test/v1/orders/ord_42' \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "order-v7"' \
  --data-binary '{"status":"PAID"}'
~~~

Nếu tài nguyên đã được người khác cập nhật, điều kiện **If-Match** có thể thất bại và server trả **412 Precondition Failed**. Đừng diễn giải 412 là “mạng chậm” hoặc tự bỏ If-Match rồi retry: đó có thể làm mất thay đổi của người khác.

**ETag là validator do server tạo**; client không nên dự đoán hoặc tự tăng giá trị của nó.

### 10.3. Conditional GET và cache

Client có thể gửi:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
If-None-Match: "order-v7"

~~~

Nếu representation chưa đổi và điều kiện được áp dụng, server có thể trả **304 Not Modified** không kèm content body. Cần phân biệt:

- **304**: kết quả của kiểm tra điều kiện cache.
- **404**: không tìm thấy tài nguyên theo semantics endpoint.
- **412**: tiền điều kiện không thỏa, thường gặp với thao tác cập nhật dùng If-Match.

Không nên parse một body JSON từ response **304** khi không có body.

## 11. Đọc redirect mà không nhầm response cuối

Ví dụ redirect:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://api2.example.test/v1/orders/ord_42

~~~

**Location** cho biết URL đích của redirect. Các mã **301, 302, 303, 307, 308** có semantics khác nhau; đặc biệt **307** và **308** yêu cầu giữ nguyên phương thức khi tự động chuyển hướng theo HTTP, trong khi **303** thường dẫn đến GET để lấy tài nguyên khác.

Với curl:

~~~bash
curl -i --http1.1 https://example.com/
~~~

Nếu có redirect và không bật theo dõi, bạn có thể thấy response 3xx cùng **Location**. Muốn theo dõi:

~~~bash
curl -i -L --http1.1 https://example.com/
~~~

**-L / --location** khiến curl theo redirect, nên kết quả có thể gồm **nhiều khối response headers**. Khi điều tra, phải xác định status 3xx trung gian và status cuối.

**Bảo mật:** không tùy tiện theo redirect tới host khác khi request chứa token, cookie hoặc thông tin nhạy cảm. Không bật các tùy chọn chuyển tiếp credential không hạn chế; nên kiểm tra chính sách curl/proxy, origin đích và tính hợp lệ của redirect. Với POST có tác dụng phụ, hãy kiểm tra semantics redirect và hành vi client cụ thể trước khi cho phép tự động gửi lại.

## 12. Phân định độ dài body: Content-Length, chunked và connection close

Trong HTTP/1.1, sau header section, phía nhận phải biết **body kết thúc khi nào**. Một số cơ chế phổ biến:

| Cơ chế | Dấu hiệu | Cần hiểu |
| --- | --- | --- |
| **Content-Length** | Header khai báo số byte body | Đọc đúng số byte, không tính theo số ký tự |
| **Transfer-Encoding: chunked** | Chia body thành các chunk với độ dài riêng | Chỉ thuộc cơ chế HTTP/1.1; phải decode các chunk |
| **Kết thúc kết nối** | Một số response không có cách phân định độ dài khác | Thân response kết thúc khi connection đóng; kém rõ ràng nếu kết nối lỗi |
| **Semantics không có body** | HEAD response, 1xx, 204, 304 và một số trường hợp đặc biệt | Không đọc body chỉ vì thấy header metadata |

### 12.1. Content-Length là số byte

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 15

{"id":"ord_42"}
~~~

Nếu bạn sửa body, chèn ký tự tiếng Việt hoặc thêm newline cuối nhưng vẫn giữ **Content-Length: 15**, server có thể đọc sai ranh giới dữ liệu, chờ thêm byte hoặc coi phần dư là đầu thông điệp kế tiếp. Khi dùng công cụ HTTP client bình thường, **để client tính Content-Length** trừ khi bạn đang làm bài lab có kiểm soát.

### 12.2. Chunked transfer coding

Ví dụ body văn bản **Wikipedia** truyền thành hai chunk:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

4
Wiki
5
pedia
0

~~~

Đây là bản **trình bày trên từng dòng cho dễ đọc**; trên đường truyền HTTP/1.1, các dòng kích thước chunk và ranh giới chunk dùng CRLF. **4** và **5** là kích thước **hệ thập lục phân**, ở ví dụ này cũng bằng số byte tương ứng; **0** đánh dấu chunk cuối, theo sau là phần kết thúc/trailer nếu có.

**Chunked** là cách phân định truyền tải, **không phải một media type nghiệp vụ**. Ứng dụng có thể nhận được body đã được HTTP stack ghép lại thành **Wikipedia**, không thấy các số 4/5/0.

Không gửi header **Content-Length** và **Transfer-Encoding** mâu thuẫn trong cùng một request. Các ranh giới diễn giải khác nhau giữa proxy và backend là rủi ro bảo mật/độ tin cậy nghiêm trọng; nên để thư viện HTTP và reverse proxy đáng tin cậy xử lý framing theo chuẩn.

### 12.3. Content-Encoding không phải Transfer-Encoding

Một response có thể khai báo:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 256

[binary gzip-compressed body]
~~~

**Content-Encoding: gzip** nói về mã hóa representation. **Content-Length** (khi dùng) đo số byte body như được truyền theo cơ chế này, **không phải** số byte JSON sau giải nén.

Với curl:

~~~bash
curl --compressed --http1.1 -i https://example.com/
~~~

**--compressed** thường gửi thông tin chấp nhận các content encoding mà bản curl hỗ trợ và cho phép curl **giải nén response**. Body hiện ra có thể là nội dung đã giải nén, còn header vẫn thể hiện cách server gửi. Để phân tích khác biệt kích thước mạng, representation và nội dung sau giải mã, cần biết chế độ curl đang dùng; không lấy chiều dài body đã giải nén rồi mặc định trùng **Content-Length**.

## 13. Tự gửi HTTP/1.1 request bằng netcat

Để quan sát định dạng dòng của HTTP/1.1, có thể gửi chính xác một request dạng văn bản tới **máy chủ HTTP không TLS của môi trường lab**. Ví dụ cần có một server thử nghiệm đang lắng nghe ở **127.0.0.1:8080**.

Trên Linux/macOS với **nc**:

~~~bash
printf 'GET /health HTTP/1.1\r\nHost: 127.0.0.1:8080\r\nConnection: close\r\n\r\n' | nc 127.0.0.1 8080
~~~

Điều này gửi:

~~~text
GET /health HTTP/1.1\r\n
Host: 127.0.0.1:8080\r\n
Connection: close\r\n
\r\n
~~~

**Ý nghĩa:** sau dòng request và các header là **hai cặp CRLF liên tiếp**, gồm CRLF kết thúc header cuối và CRLF của dòng rỗng. Nếu thiếu dòng trống, server có thể tiếp tục chờ header, khiến client tưởng server không phản hồi.

Lệnh phụ thuộc biến thể netcat và cách nó xử lý kết thúc stdin; một số bản cần tùy chọn như **-N** hoặc **-q 0** để đóng nửa kết nối sau khi gửi. Không sử dụng các cờ này một cách máy móc vì cú pháp khác nhau giữa các phiên bản **nc**. Nếu kết nối không đóng sau response, hãy kiểm tra hành vi server và phiên bản netcat thay vì suy ra request sai.

**Giới hạn:** netcat dạng này không tự xử lý HTTPS/TLS. Không gửi credential hoặc dữ liệu thật qua HTTP không mã hóa để phục vụ bài lab.

### 13.1. Gửi POST raw vào máy chủ lab

Body ASCII **{"id":"ord_42"}** có 15 byte. Một request đúng framing có thể được dựng như sau:

~~~bash
printf 'POST /v1/orders HTTP/1.1\r\nHost: 127.0.0.1:8080\r\nContent-Type: application/json\r\nContent-Length: 15\r\nConnection: close\r\n\r\n{"id":"ord_42"}' | nc 127.0.0.1 8080
~~~

Lệnh chỉ phục vụ minh họa cách ghép request; endpoint **/v1/orders** và kết quả còn phụ thuộc ứng dụng lab. Nếu server không có route này, response 404/405 vẫn có thể là một tín hiệu hữu ích rằng request đã tới tầng HTTP.

### 13.2. Khi nào không nên dùng netcat?

Đừng dùng netcat để thay thế HTTP client hoàn chỉnh cho hoạt động thật. Nó không tự xác minh chứng thư TLS, không xử lý HTTP/2/3, proxy, nén, redirect, authentication, content negotiation hoặc retry như thư viện chuyên dụng. Dùng nó để **học HTTP/1.1 text format** trong môi trường kiểm soát.

## 14. Gửi HTTP/1.1 qua TLS bằng openssl s_client

Nếu muốn gõ hoặc pipe một request HTTP/1.1 trực tiếp vào một kết nối TLS thử nghiệm, **openssl s_client** có thể hữu ích.

Ví dụ trên Linux/macOS với một host công khai để quan sát:

~~~bash
printf 'GET / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n' |
  openssl s_client -connect example.com:443 \
    -servername example.com \
    -alpn http/1.1 \
    -verify_hostname example.com \
    -verify_return_error \
    -quiet
~~~

Giải thích:

- **-connect example.com:443:** kết nối TCP tới cổng HTTPS.
- **-servername example.com:** gửi tên máy chủ trong TLS SNI.
- **-alpn http/1.1:** yêu cầu thương lượng HTTP/1.1 để phần văn bản gửi thủ công đúng giao thức.
- **-verify_hostname** và **-verify_return_error:** cấu hình kiểm tra hostname/chứng thư ở những bản OpenSSL hỗ trợ các tùy chọn này.
- **-quiet:** giảm thông tin chẩn đoán của OpenSSL.

Server có thể trả response HTTP/1.1 hoặc từ chối/đóng kết nối theo cấu hình. Output của **s_client** và cách xử lý EOF phụ thuộc phiên bản/cấu hình; ví dụ này chỉ dùng trong môi trường được phép. Nếu cần đối chiếu HTTP request-response thực tế của dịch vụ, **curl là lựa chọn tiện lợi và ít sai sót hơn**.

**TLS handshake thành công không có nghĩa API nghiệp vụ thành công.** Nó chỉ cho biết một phần kết nối bảo mật đã được thiết lập. Vẫn có thể nhận 401, 403, 404, 429 hoặc 500 sau đó.

## 15. HTTP/2 và HTTP/3: điều gì thay đổi khi đọc “thô”?

### 15.1. HTTP/1.1 là giao thức thông điệp dạng dòng

Với HTTP/1.1, request line và headers dùng cú pháp văn bản có CRLF. Bài thực hành netcat cho phép quan sát tương đối trực tiếp phần đó trong môi trường HTTP không TLS.

### 15.2. HTTP/2 dùng khung nhị phân và pseudo-header

HTTP/2 không gửi request/status line dạng văn bản HTTP/1.1. Thay vào đó, header được mã hóa trong khung giao thức, và những thông tin tương ứng method, scheme, authority, path, status được biểu diễn qua **pseudo-header fields** như:

~~~text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/ord_42
~~~

Response thường có pseudo-header **:status**:

~~~text
:status: 200
content-type: application/json
~~~

Các dòng trên là **biểu diễn logic đã giải mã để giải thích**, không phải byte HTTP/2 thực tế trên dây. HTTP/2 dùng framing nhị phân và nén header **HPACK**, có nhiều stream trên một kết nối. Vì vậy không thể lấy một request HTTP/1.1 rồi chỉ thay chữ **HTTP/1.1** thành **HTTP/2** để gửi bằng netcat.

Dùng curl để quan sát việc thương lượng:

~~~bash
curl --http2 -v https://example.com/ -o /dev/null
~~~

**--http2** yêu cầu dùng HTTP/2 khi khả dụng; kết quả thật tùy khả năng của curl, TLS ALPN, proxy và server. Đọc log để xác nhận **HTTP/2 đã được sử dụng**, không chỉ nhìn thấy cờ trong lệnh. Curl có thể hiển thị các dòng header ở dạng thân thiện, không phải bản sao khung nhị phân.

### 15.3. HTTP/3 dùng QUIC, không phải HTTP/1.1 text

HTTP/3 sử dụng **QUIC** trên UDP với framing và nén header phù hợp, khác cơ chế HTTP/1.1 trên TCP. Một số bản curl hỗ trợ tùy chọn HTTP/3; nếu bản build không hỗ trợ, phải dùng công cụ phiên bản phù hợp. Không nên đọc output debug của HTTP/3 như thể là raw TCP stream.

**Điều giữ nguyên giữa các phiên bản:** semantics ở tầng HTTP như method, status, target URI và phần lớn ý nghĩa headers. **Điều thay đổi:** cách mã hóa, framing, truyền tải và một số quy tắc header. Khi điều tra lỗi, cần biết **đang nói về nghĩa hợp đồng hay byte cụ thể của một phiên bản giao thức**.

## 16. Phân biệt lỗi mạng, lỗi HTTP và lỗi nghiệp vụ bằng curl

### 16.1. Exit code của curl khác mã trạng thái HTTP

Lệnh:

~~~bash
curl -sS -i https://api.example.test/v1/orders/unknown
~~~

Một response **HTTP 404** có thể vẫn khiến quá trình curl kết thúc với **exit code 0** nếu việc trao đổi HTTP diễn ra theo cách curl cho là thành công ở tầng truyền. Exit code 0 **không đồng nghĩa API trả 2xx**.

Muốn curl trả nonzero khi nhận các HTTP status lỗi trong những trường hợp phù hợp, có thể dùng:

~~~bash
curl -sS --fail-with-body -i \
  https://api.example.test/v1/orders/unknown
~~~

**--fail-with-body** có trên các phiên bản curl hỗ trợ tính năng này và cho phép giữ nội dung body lỗi trong khi báo lỗi HTTP. Khác với **-f / --fail**, tùy chọn này được thiết kế để không bỏ body lỗi. Khi dùng công cụ cũ, kiểm tra **curl --version**.

Một số exit code curl thường gặp:

| Curl exit code | Ý nghĩa thường gặp | Hướng điều tra |
| --- | --- | --- |
| **0** | Curl hoàn tất thao tác theo cách nó đánh giá thành công | Vẫn phải xem HTTP status và body |
| **6** | Không phân giải được host | DNS, tên miền, proxy |
| **7** | Không kết nối được đến host/port | Đích, firewall, network, service listening |
| **22** | Lỗi HTTP khi bật chế độ fail phù hợp | Đọc status và error response |
| **28** | Timeout | Xác định timeout ở pha nào; không suy ra POST chưa commit |
| **35** | Vấn đề khi thiết lập kết nối TLS | TLS version, handshake, proxy |
| **60** | Không xác minh được chứng thư peer theo cấu hình xác minh | Trust chain, hostname, chứng thư hết hạn |

Danh sách trên chỉ là một số mã phổ biến; ý nghĩa chi tiết và hành vi có thể phụ thuộc phiên bản curl/SSL backend.

### 16.2. Đọc 401 và 403

Response ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

**401** thường chỉ request chưa có thông tin chứng thực hợp lệ; header **WWW-Authenticate** mô tả thử thách chứng thực. **403 Forbidden** thường cho thấy server từ chối quyền truy cập trong ngữ cảnh hiện tại. Không nên kết luận client đã xác thực thành công chỉ dựa trên status 403; chính sách server có thể cố ý không tiết lộ chi tiết.

Khi debug, xác minh token có được gửi đúng **Authorization** hay không, có bị gateway xóa không, audience/scope/expiry có đúng không; nhưng **không in token ra report**.

### 16.3. Đọc 406 và 415

| Mã | Câu hỏi trọng tâm |
| --- | --- |
| **406 Not Acceptable** | Client yêu cầu representation qua **Accept** mà server không cung cấp được theo điều kiện thương lượng? |
| **415 Unsupported Media Type** | Server không hỗ trợ **Content-Type** hoặc **Content-Encoding** của request body? |

Một client gửi JSON đúng nhưng khai báo **text/plain** có thể gặp 415. Một client chỉ chấp nhận định dạng mà server không hỗ trợ có thể gặp 406. Hợp đồng cụ thể và cách server hiện thực quyết định kết quả cuối.

### 16.4. Đọc 400, 409, 412 và 422

- **400 Bad Request:** request lỗi cú pháp hoặc không đáp ứng điều kiện của endpoint.
- **409 Conflict:** xung đột với trạng thái tài nguyên/ nghiệp vụ, ví dụ đơn đã tồn tại.
- **412 Precondition Failed:** điều kiện HTTP như **If-Match** không đúng.
- **422 Unprocessable Content:** server hiểu kiểu media và cú pháp body nhưng không xử lý được chỉ thị vì ngữ nghĩa/validation theo hợp đồng.

Không mặc định mỗi API phải dùng cùng tổ hợp mã; hãy dựa vào **error contract** công bố và mã lỗi ổn định trong body.

### 16.5. Đọc 429, 502, 503 và 504

| Status | Cách hiểu | Hành động thường phù hợp |
| --- | --- | --- |
| **429 Too Many Requests** | Vượt hạn mức request theo chính sách | Giảm tốc, chờ **Retry-After** nếu có |
| **502 Bad Gateway** | Gateway/proxy nhận response không hợp lệ từ upstream | Xác định upstream/gateway, không đoán backend chưa xử lý |
| **503 Service Unavailable** | Tạm thời không thể xử lý do quá tải/bảo trì hoặc nguyên nhân khác | Backoff, giới hạn retry, cân nhắc Retry-After |
| **504 Gateway Timeout** | Gateway không có response upstream kịp thời | Với lệnh ghi, tra cứu kết quả trước retry |

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

**Retry-After: 3** mang nghĩa khoảng chờ tối thiểu được server gợi ý (giây) trước khi thử lại, không phải bảo đảm quota đã phục hồi sau đúng 3 giây. Client cần phối hợp hạn mức tổng, backoff và jitter, đặc biệt khi nhiều máy cùng retry.

## 17. Đo thời gian từng giai đoạn request với curl

Để xem tổng thời gian và những mốc mạng tương đối:

~~~bash
curl -sS -o /dev/null \
  -w 'http=%{http_code}\ndns=%{time_namelookup}\nconnect=%{time_connect}\ntls=%{time_appconnect}\nttfb=%{time_starttransfer}\ntotal=%{time_total}\n' \
  https://example.com/
~~~

Các giá trị thời gian thông thường được curl báo theo **giây**. Diễn giải:

| Trường | Mốc đo | Điều không được suy ra |
| --- | --- | --- |
| **time_namelookup** | Thời gian từ đầu đến khi phân giải tên xong | Mọi chậm trễ đều ở DNS nếu dùng proxy/cache |
| **time_connect** | Thời gian từ đầu đến khi kết nối được thiết lập | Đã hoàn tất TLS hay nhận response |
| **time_appconnect** | Thời gian từ đầu đến khi hoàn tất handshake ứng dụng như TLS, nếu có | Có thể cộng trực tiếp vào time_connect để ra tổng |
| **time_starttransfer** | Thời gian đến byte đầu tiên của response theo cách curl đo | Thời gian backend thuần túy; còn mạng/proxy |
| **time_total** | Tổng thời gian thực hiện transfer theo curl | Một mốc đo riêng cho mỗi downstream hay DB |

Các mốc thường tính từ **cùng thời điểm bắt đầu**, nên **không cộng tất cả chúng lại**. Muốn xấp xỉ khoảng giữa hai mốc thì có thể lấy hiệu trong điều kiện đo phù hợp. Tốc độ thấp có thể do DNS, TLS, đợi upstream, kích thước body hoặc đường truyền; cần đo thêm và đối chiếu log server trước khi kết luận nút cổ chai.

Cũng nên đo **số byte upload/download**, HTTP version thực tế và số lần redirect nếu phiên bản curl hỗ trợ các biến tương ứng của **-w**.

## 18. Debug timeout: đủ bằng chứng rồi mới quyết định retry

Dùng timeout có kiểm soát:

~~~bash
curl --http1.1 \
  --connect-timeout 2 \
  --max-time 5 \
  -i \
  https://api.example.test/v1/orders/ord_42
~~~

- **--connect-timeout 2:** giới hạn thời gian cho pha kết nối theo cách curl định nghĩa.
- **--max-time 5:** giới hạn tổng thời gian của thao tác curl.
- Lỗi timeout có thể xuất hiện với exit code **28**.

Với **GET** thông thường, retry có thể chấp nhận trong phạm vi quota và chính sách. Với **POST tạo đơn** hoặc **PATCH sửa dữ liệu**, timeout **không tự chứng minh request chưa được server xử lý**. Có thể server đã commit rồi response mới bị mất.

Ví dụ minh họa:

~~~mermaid
sequenceDiagram
    participant C as Client (curl/SDK)
    participant A as API
    participant D as Database
    C->>A: POST /orders (Idempotency-Key: K)
    A->>D: Ghi đơn
    D-->>A: Commit thành công
    A--xC: 201 Created bị mất/trễ
    Note over C: Timeout; outcome chưa biết
    C->>A: GET /operations/K hoặc retry cùng K
    A-->>C: Trạng thái đơn đã tạo
~~~

Nếu hợp đồng hỗ trợ **Idempotency-Key** và API tra cứu trạng thái, client nên dùng **cùng key gắn với cùng ý định nghiệp vụ** để chống tạo trùng và đối soát. Nếu hợp đồng chưa có cơ chế đó, phải thống nhất giải pháp trước khi tự động retry lệnh ghi.

Không tự động bật retry mọi lỗi rồi suy ra an toàn. Một request có side effect có thể đã thành công trước khi client thấy 500/502/503/504 hoặc mất kết nối.

## 19. Cẩn thận khi đọc dữ liệu qua proxy, gateway và cache

Một request từ client có thể bị trung gian thay đổi:

~~~text
Client                  Gateway                     API server
  |  GET + Accept        |                           |
  |--------------------->|  Kiểm tra auth/quota        |
  |                      |  Thêm correlation header   |
  |                      |-------------------------->|
  |                      |<--------------------------|
  |<---------------------|  Có thể thay header/status |
~~~

Các câu hỏi cần đặt ra khi debug:

- Request có thực sự đến origin server, hay bị trả ngay bởi CDN/gateway/cache?
- Có bị đổi đường dẫn, host, scheme, query hoặc bỏ header không?
- Có proxy/ingress tự thêm **X-Forwarded-For**, **Forwarded** hoặc request ID không, và server có biết tin ai?
- Có cache trả response cũ không; **Age**, **ETag**, **Cache-Control**, **Vary** giúp hiểu gì?
- Có redirect qua host khác hoặc chuyển HTTP sang HTTPS không?
- Có giải nén body, áp giới hạn dung lượng hay thay đổi cách framing không?
- Lỗi 413/429/502/504 phát sinh ở lớp nào?

Với nhiều tầng, **một dòng log “GET /orders 200” tại gateway** không tự chứng minh API đã truy vấn DB. Nếu cache trả kết quả, backend có thể không được gọi. Ngược lại, backend có thể trả 201 nhưng gateway mất kết nối, khiến client thấy lỗi khác.

### 19.1. Nhận diện thông tin bị trung gian viết lại

Chẩn đoán cần đối chiếu ít nhất: **thời điểm**, **request ID/trace ID**, **method**, **path**, **status phía client**, **status ở gateway**, **status ở backend**, và **độ dài body**. Dữ liệu liên kết này phải được thu thập theo chính sách bảo mật.

Các header như **Via**, **Server**, **X-Request-Id** có thể hữu ích nhưng không phải lúc nào cũng hiện diện hoặc đáng tin như một nguồn duy nhất. Không coi header do client tự gửi là chứng cứ phân quyền.

## 20. Bảo mật khi sử dụng công cụ dòng lệnh

Nhật ký HTTP thường chứa dữ liệu cần bảo vệ: **Authorization**, cookie phiên, API key, refresh token, mã định danh cá nhân, nội dung request, thông tin thanh toán hoặc đường dẫn nội bộ.

Nguyên tắc thực hành:

1. **Dùng endpoint lab hoặc môi trường được phép kiểm tra.** Không gửi dữ liệu thật đến các website công khai chỉ để thử curl.
2. **Không đưa token thực vào ví dụ chia sẻ, shell history, ảnh chụp terminal hoặc báo cáo lỗi.** Có thể lấy credential qua cơ chế quản lý bí mật phù hợp môi trường.
3. **Xử lý file trace như dữ liệu nhạy cảm.** **-v**, **--trace** và **--trace-ascii** có thể hiển thị header/body đã giải mã; hãy che/loại các phần cần thiết trước khi gửi cho người khác.
4. **Không dùng -k / --insecure để “sửa” lỗi TLS** trong quy trình tích hợp thật. Điều đó bỏ qua xác minh chứng thư; cần sửa CA chain, hostname, thời gian hoặc cấu hình trust.
5. **Đừng ghi body lớn/nhạy cảm vào log mặc định.** Ưu tiên lưu status, content type, kích thước, hash phù hợp, request ID và mã lỗi sau khi đã bảo đảm không tiết lộ bí mật.
6. **Không tin header tự khai báo từ client cho quyền truy cập.** Correlation ID chỉ hỗ trợ truy vết, không thay authorization.
7. **Giới hạn dung lượng và tốc độ request thử nghiệm.** Một bài thực hành không nên vô tình tạo tải cao cho dịch vụ sản xuất.

Chú ý: khi sao chép **curl command** từ console hoặc trình duyệt, command có thể chứa cookie, token và query nhạy cảm. Cần đọc và biên tập lại trước khi chạy hoặc chia sẻ.

## 21. Quy trình chẩn đoán một lỗi API bằng bằng chứng HTTP

Giả sử nhóm tích hợp báo: **“Tạo đơn thất bại”**. Hãy đi theo thứ tự dưới đây.

### Bước 1 — Ghi lại hợp đồng mong đợi

Ghi method, URL, Content-Type, Accept, schema body, điều kiện cập nhật, mã thành công và mã lỗi được công bố. Nếu request có tác dụng phụ, xác nhận **idempotency key và cơ chế tra cứu** trước khi phát lại.

### Bước 2 — Gọi lại trên môi trường kiểm thử

Ví dụ:

~~~bash
curl --http1.1 -i -v \
  -X POST 'https://api.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: investigation-demo-42' \
  --data-binary '{"id":"ord_42"}'
~~~

Đây là mẫu lệnh cho **môi trường thử nghiệm**. Không dùng nguyên key hoặc payload với hệ thống thật, và không gửi lại một nghiệp vụ sản xuất nếu chưa kiểm tra tính an toàn của thao tác.

### Bước 3 — Đọc từ ngoài vào trong

1. **Kết nối:** DNS, TCP, TLS có thành công không? Có proxy không?
2. **Request:** curl gửi method/target/Host gì? Header Content-Type/Accept có đúng? Body có dữ liệu đúng?
3. **Response:** có status HTTP không? Response từ gateway hay backend? Content-Type và các header quan trọng?
4. **Body:** lỗi là cú pháp JSON, schema, nghiệp vụ, quota, xung đột hay lỗi upstream?
5. **Tác dụng phụ:** server đã commit chưa; có operationId hoặc idempotency key để xác nhận?
6. **Truy vết:** ghép requestId/traceId giữa client, gateway và downstream; che dữ liệu nhạy cảm.

### Bước 4 — Đưa ra kết luận có giới hạn

Mẫu biên bản kỹ thuật ngắn:

~~~text
Thao tác: POST /v1/orders
Môi trường: staging
Request method/target: POST /v1/orders
HTTP version quan sát: HTTP/1.1
Content-Type gửi: text/plain
Accept gửi: application/json
HTTP status: 415
Mã lỗi: unsupported_media_type
Bằng chứng: curl -v thấy Content-Type: text/plain;
             endpoint chỉ nhận application/json.
Nguyên nhân: client cấu hình sai media type request.
Hướng sửa: gửi Content-Type: application/json,
           kiểm tra lại schema và test hợp đồng.
Mức chắc chắn về commit: server từ chối trước xử lý nghiệp vụ
                              theo log/contract staging.
~~~

Chỉ khẳng định “server từ chối trước commit” nếu có bằng chứng từ **log server hoặc hợp đồng triển khai**, không chỉ dựa vào status 415. Nếu chưa biết, ghi **“chưa xác minh được side effect”**.

## 22. Ma trận thực hành và kiểm thử đọc HTTP thô

Mỗi bài thử nên có đầu ra quan sát được và kết luận rõ ràng.

| # | Thao tác/thí nghiệm | Điều cần xác minh |
| --- | --- | --- |
| 1 | **curl -i** gọi GET hợp lệ | Phân biệt status line, headers, dòng trống và body |
| 2 | **curl -v --http1.1** | Đọc dấu **>**, **<**, **\*** và nhận biết thông tin TLS |
| 3 | **curl -I** so với GET kèm **-D -** | HEAD khác GET ở method và body |
| 4 | **curl --trace-ascii -** | Trace có thể lộ body/header; biết đây không phải packet capture nguyên trạng |
| 5 | GET có query tiếng Việt bằng **--data-urlencode** | Request target được mã hóa đúng |
| 6 | POST JSON có Content-Type phù hợp | Endpoint nhận đúng media type |
| 7 | POST JSON nhưng Content-Type sai | Nhận lỗi kiểu 415 nếu endpoint quy định |
| 8 | **Accept** không phù hợp | Quan sát 406 hoặc hành vi content negotiation được hợp đồng công bố |
| 9 | Thiếu/invalid Authorization | Quan sát 401/403 và WWW-Authenticate khi phù hợp |
| 10 | Request tài nguyên không tồn tại | Phân biệt 404 với lỗi kết nối |
| 11 | GET với **If-None-Match** phù hợp | Quan sát 304 không body khi server hỗ trợ |
| 12 | PATCH với **If-Match** cũ | Phân biệt 412 với lỗi mạng |
| 13 | Redirect 307/308 | Quan sát Location và method khi theo redirect theo chính sách |
| 14 | Response gzip với **--compressed** | Phân biệt Content-Encoding, byte truyền và body đã giải nén |
| 15 | Response chunked HTTP/1.1 | Hiểu ranh giới chunk và body logic sau khi ghép |
| 16 | Tự gửi GET bằng **nc** đến local lab | Phân biệt CRLF của header và dòng trống |
| 17 | Tự gửi POST body 15 byte bằng nc vào lab | Kiểm tra Content-Length và body |
| 18 | Kết nối TLS bằng **openssl s_client** | Phân biệt TLS handshake và HTTP status |
| 19 | **curl --http2 -v** | Quan sát HTTP version thực; không nhầm pseudo-header với HTTP/1.1 text |
| 20 | Gặp **429** với Retry-After | Client giảm tốc, không retry ngay dồn dập |
| 21 | POST gặp client timeout | Không mặc định chưa commit; đối soát qua operation ID/key |
| 22 | Body response bị cắt hoặc Content-Type sai | Không parse như JSON hợp lệ chỉ vì status 200 |
| 23 | Gateway trả 502/504 | Xác định nguồn phát lỗi và trạng thái backend chưa rõ |
| 24 | Lệnh curl trả exit code 0 nhưng HTTP 404 | Phân biệt exit code và HTTP status |
| 25 | Trace có token giả lập | Thực hành che thông tin trước khi chia sẻ log |

Lưu ý: không phải website nào cũng hỗ trợ tất cả kịch bản như **POST**, **PATCH**, ETag hoặc gzip. Hãy sử dụng **máy chủ lab có hợp đồng thử nghiệm** và không suy đoán một website công khai sẽ trả những status chính xác như ví dụ.

## 23. Bài tập tình huống: cùng một URL, ba lỗi khác nhau

Một lập trình viên nhận ba báo cáo cho **POST /v1/orders**:

**Trường hợp A:** curl cho biết kết nối TCP/TLS thành công, request được gửi và server trả **415 Unsupported Media Type**.

**Trường hợp B:** curl báo **exit code 28** sau 5 giây, không nhận được HTTP response hoàn chỉnh; API phía server có thể vẫn đang xử lý.

**Trường hợp C:** curl nhận **HTTP 201 Created**, body chứa **orderId**, nhưng một hệ thống quản lý tồn kho báo đồng bộ còn chậm.

Hãy trả lời:

1. Trường hợp nào nghi ngờ sai header **Content-Type** và phải xem dòng **> Content-Type**?
2. Trường hợp nào **không thể tự khẳng định tác dụng phụ chưa xảy ra**?
3. Trường hợp nào phải làm rõ **201 cam kết nghiệp vụ hoàn tất đến đâu** và tiến trình đồng bộ downstream?
4. Nếu muốn kiểm tra request target, method, header và TLS, công cụ/tùy chọn nào thích hợp?
5. Vì sao chụp màn hình **curl -v** có thể chứa dữ liệu cần che trước khi chia sẻ?
6. Nếu request được giao thức HTTP/2 mang đi, tại sao ví dụ request line **POST /v1/orders HTTP/1.1** không phải byte trên đường truyền?

**Gợi ý đối chiếu:** (1) A; (2) B, vì timeout chỉ mô tả việc hết thời gian chờ; (3) C; (4) curl **--http1.1 -v** hoặc trace theo nhu cầu; (5) token/cookie/body/URL nhạy cảm có thể xuất hiện; (6) HTTP/2 dùng framing nhị phân và pseudo-header, không dùng start line dạng chữ của HTTP/1.1.

## 24. Checklist khi đọc một thông điệp HTTP

Trước khi kết luận nguyên nhân lỗi tích hợp, hãy xác nhận:

1. **Thao tác và môi trường:** đúng URL, method, host, scheme, port, tenant và phiên bản API?
2. **Giao thức thực tế:** HTTP/1.1, HTTP/2 hay HTTP/3; TLS/proxy có đang tham gia?
3. **Request target:** path, query, percent encoding và dấu phân cách có đúng không?
4. **Headers:** Host, Accept, Content-Type, Authorization, điều kiện ETag, correlation và idempotency có đúng hợp đồng?
5. **Body:** có hay không; kiểu, byte, JSON/schema và encoding có đúng không?
6. **Framing:** Content-Length hoặc Transfer-Encoding có nhất quán, body có bị cắt hoặc giải nén không?
7. **Response status:** status đến từ gateway hay application; 1xx/2xx/3xx/4xx/5xx nào xuất hiện?
8. **Response headers/body:** Content-Type, Location, ETag, Retry-After, error code và khả năng parse?
9. **Client tooling:** dùng đúng **curl.exe** trên Windows nếu cần; exit code curl có bị nhầm với HTTP status không?
10. **Khả năng quan sát:** có request ID/trace ID để đối chiếu logs giữa các thành phần?
11. **Độ tin cậy:** khi timeout, side effect của lệnh ghi đã được xác minh hay vẫn unknown?
12. **Bảo mật:** trace/headers/body đã được che bí mật trước khi lưu/chia sẻ chưa?
13. **Tính lặp lại:** biết chính xác command, curl version, môi trường, thời điểm và những gì đã thay đổi?

## 25. Ghi nhớ

- Trong **HTTP/1.1**, request thường có **request line, headers, dòng trống, body**; response có **status line, headers, dòng trống, body khi phù hợp**. Các dòng phần đầu được ngăn bằng **CRLF**, và kích thước body cần hiểu theo **byte**.
- **curl -i** xem response header/body; **curl -v** xem request/response và kết nối ở dạng chẩn đoán; **--trace-ascii** và **--trace** xem chi tiết hơn. **curl -I** thường dùng HEAD, khác GET.
- **Content-Type** mô tả body được gửi; **Accept** mô tả representation client mong nhận. **Content-Length** khác **Content-Encoding** và **Transfer-Encoding**.
- **HTTP/2/3 không dùng dòng văn bản HTTP/1.1 trên wire**. Curl có thể hiển thị header đã giải mã ở dạng dễ đọc, nhưng đó không phải packet capture nguyên trạng.
- **HTTPS mã hóa dữ liệu trên mạng**. Trace trước/sau TLS vẫn có thể hiển thị token và body rõ; cần bảo vệ log.
- **HTTP status khác exit code của curl**; **timeout khác kết luận nghiệp vụ thất bại**. Đặc biệt với thao tác ghi, phải kiểm tra idempotency và trạng thái commit.
- Muốn chẩn đoán đúng, hãy kết hợp **request cụ thể, response cụ thể, dấu vết gateway/backend và hợp đồng nghiệp vụ** trước khi sửa code hoặc retry.

**Tài liệu tham khảo về semantics và framing:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114), [Tài liệu curl](https://curl.se/docs/). Các tiêu chuẩn này giúp kiểm chứng khi một công cụ, gateway hoặc thư viện có hành vi khác trực giác.
