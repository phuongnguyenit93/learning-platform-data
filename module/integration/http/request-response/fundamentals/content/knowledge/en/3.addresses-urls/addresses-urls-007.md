# Fragment và phần URL không được gửi trong yêu cầu HTTP thông thường

Khi đọc tài liệu trực tuyến, bạn có thể gặp hai liên kết:

~~~text
https://docs.example.com/http/guide.html#request
https://docs.example.com/http/guide.html#response
~~~

Hai địa chỉ đưa người dùng đến những phần khác nhau của tài liệu. Nhưng nếu browser cần tải tài liệu từ server, **hai URL này thường tạo cùng một HTTP request target**: **/http/guide.html**. Phần đứng sau dấu **#** được gọi là **fragment**. Nó giúp phần mềm phía client xác định vị trí hoặc nội dung con bên trong tài nguyên đã nhận, chứ không tự động trở thành tham số gửi cho HTTP server.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Chúng ta sẽ theo dõi fragment qua URL, HTTP request-response, browser navigation, redirect, Java, cache và những tình huống debug thường gặp. Cần hiểu cả phần **không truyền đi** lẫn các ngoại lệ thực tế: JavaScript có thể *chủ động* gửi dữ liệu fragment trong một request khác, nhưng đó không phải hành vi mặc định của việc tạo HTTP request từ URL.

**Sau bài học, bạn có thể:**

- Xác định fragment và phân biệt nó với **path**, **query** và HTTP request body.
- Giải thích vì sao **#intro** không xuất hiện trong request line HTTP/1.1 hoặc pseudo-header **:path** của HTTP/2/HTTP/3.
- Mô tả việc browser xử lý fragment trong HTML, SPA hash routing và các loại representation khác.
- Phân biệt fragment được *kế thừa* trong một số HTTP redirect với fragment *gửi đến server*.
- Hiểu tác động của fragment đối với cache, log, referrer và dữ liệu nhạy cảm.
- Đọc fragment bằng Java, mã hóa đúng dấu **#** nếu cần nó làm dữ liệu, và giải các tình huống thực hành.

## 1. Vị trí của fragment trong cấu trúc URL

Với HTTP(S), URL phổ biến có dạng:

~~~text
scheme://authority/path?query#fragment
~~~

Ví dụ:

~~~text
https://docs.example.com:8443/guide/http.html?lang=vi#headers

scheme    = https
host      = docs.example.com
port      = 8443
path      = /guide/http.html
query     = lang=vi
fragment  = headers
~~~

Các phần giữ vai trò khác nhau:

| Thành phần | Vị trí | Vai trò trong giao tiếp HTTP |
|---|---|---|
| **Scheme** | Trước dấu hai chấm đầu URL | Chọn HTTP hay HTTPS và cơ chế kết nối tương ứng |
| **Authority** | Sau **//**, trước path | Chứa host và port tùy chọn, hỗ trợ chọn đích |
| **Path** | Sau authority, trước query/fragment | Xác định mục tiêu yêu cầu |
| **Query** | Sau dấu **?**, trước **#** | Bổ sung dữ liệu cho mục tiêu yêu cầu |
| **Fragment** | Sau dấu **#** | Hướng dẫn xử lý tham chiếu bên trong biểu diễn ở phía client |

**Ký tự # là dấu phân cách**, không phải một phần của tên fragment. Nếu URL là **https://example.com/page#section-2** thì fragment có giá trị **section-2**, không phải **#section-2**.

### Fragment có bắt buộc phải có không?

Không. Một URL HTTP(S) có thể không có fragment, có fragment không rỗng hoặc có fragment rỗng:

~~~text
https://example.com/page        -> không có fragment
https://example.com/page#       -> có fragment rỗng
https://example.com/page#intro  -> fragment là "intro"
~~~

**Không có fragment** và **fragment rỗng** là hai cấu trúc URI khác nhau về mặt cú pháp, mặc dù ứng dụng có thể xử lý giống nhau. Cũng cần phân biệt dấu **#** của fragment với dấu **?** của query:

~~~text
https://example.com/search?q=java#result-1
   path: /search
   query: q=java
   fragment: result-1

https://example.com/page#section?tab=one
   path: /page
   query: không có
   fragment: section?tab=one
~~~

Ở URL thứ hai, dấu **?** xuất hiện **sau khi fragment đã bắt đầu**, nên nó thuộc nội dung fragment, không mở query mới.

## 2. Tại sao fragment không được đưa vào HTTP request target?

Theo mô hình URI, fragment là thành phần giúp tham chiếu một **phần thứ cấp** (*secondary resource*) của tài nguyên chính. Để lấy representation qua HTTP, client trước hết xác định **target URI không có fragment**. Sau đó, phần mềm sử dụng fragment và nội dung/kiểu biểu diễn đã nhận để điều hướng hoặc chọn nội dung con phù hợp.

Xét:

~~~text
URL người dùng mở:
https://docs.example.com/guide.html?lang=vi#security

Target URI cho HTTP:
https://docs.example.com/guide.html?lang=vi
~~~

Trong trường hợp kết nối trực tiếp origin server bằng HTTP/1.1, request có thể là:

~~~http
GET /guide.html?lang=vi HTTP/1.1
Host: docs.example.com
Accept: text/html
~~~

Bạn **không** thấy **#security** trong request line. Browser có thể dùng nó sau khi nhận và xử lý HTML.

### Những gì vẫn được gửi

Đừng nhầm quy tắc “fragment không được gửi” với “mọi thứ sau hostname đều không được gửi”. **Path và query vẫn là một phần của HTTP target**:

~~~text
https://api.example.com/books/42?include=author#summary

Phần liên quan đến HTTP target:
/books/42?include=author

Phần không nằm trong HTTP target:
#summary
~~~

Trong URL trên, **include=author** vẫn có thể ảnh hưởng server và response; **summary** không trở thành một tham số HTTP chỉ vì nó xuất hiện trong URL.

### Fragment có bị loại ở cả HTTP/2 và HTTP/3 không?

Có. Ví dụ thông điệp logic HTTP/2 cho cùng URL:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /books/42?include=author
accept: application/json
~~~

Pseudo-header **:path** chứa path và query, **không** chứa fragment. HTTP/3 áp dụng ngữ nghĩa HTTP tương ứng dù vận chuyển qua QUIC. Với HTTP/1.1 khi dùng forward proxy và dạng request target absolute-form, URL tuyệt đối xuất hiện trong request line cũng **không mang fragment**.

> Quy tắc tổng quát: **HTTP request target định danh tài nguyên chính để yêu cầu server xử lý; fragment thuộc tham chiếu phía client, không tự động được đưa vào request target ở bất kỳ phiên bản HTTP thông thường nào.**

## 3. Fragment hoạt động thế nào trong tài liệu HTML?

Một cách sử dụng quen thuộc là liên kết đến phần tử HTML theo **id**.

Giả sử tài liệu tại **https://docs.example.com/guide.html** có nội dung:

~~~html
<h1>Hướng dẫn HTTP</h1>
<h2 id="request">HTTP Request</h2>
<p>Client gửi method, target, headers và body nếu có.</p>

<h2 id="response">HTTP Response</h2>
<p>Server trả status, headers và body nếu có.</p>

<a href="#response">Đến phần response</a>
~~~

Khi người dùng mở:

~~~text
https://docs.example.com/guide.html#response
~~~

browser có thể định vị và cuộn đến phần tử **id="response"** sau khi tải và phân tích tài liệu. HTTP server không cần nhận chuỗi **response** để phục vụ trang HTML; cùng một representation có thể có rất nhiều vị trí fragment.

### Điều hướng fragment trong cùng tài liệu

Nếu trang **/guide.html** đã được tải và người dùng chọn liên kết **#request** rồi **#response**, trình duyệt thường có thể:

1. Giữ nguyên document đang hiển thị.
2. Cập nhật fragment trong URL trên thanh địa chỉ và lịch sử điều hướng phù hợp.
3. Cuộn hoặc cập nhật vị trí đích trong document.
4. Không cần gửi một HTTP GET mới **chỉ vì fragment thay đổi**.

Không nên diễn đạt “mọi lần đổi fragment đều tuyệt đối không có network traffic”. Trình duyệt có thể tải tài nguyên khác theo hành vi của trang, và JavaScript có thể gọi API khi hash thay đổi. **Quy tắc chắc chắn ở cấp giao thức** là fragment không được tự động chép vào HTTP request target.

### Fragment không nhất thiết phải trùng id

Nếu URL là **/guide.html#missing-section** nhưng tài liệu không có đích tương ứng, HTTP GET vẫn có thể thành công với **200 OK**. Client chỉ có thể không tìm được vị trí cần cuộn; server không tự động trả **404** vì thiếu một phần tử HTML có id phù hợp.

Một số cơ chế khác của HTML có thể xác định đích điều hướng hoặc điều kiện nhắm mục tiêu theo đặc tả, nên **id là ví dụ phổ biến**, không phải cách diễn giải bắt buộc cho mọi fragment thuộc mọi loại tài liệu.

## 4. Ngữ nghĩa fragment phụ thuộc representation

Fragment được định nghĩa trong ngữ cảnh của tài nguyên/representation được truy cập. Nó **không mặc định** có nghĩa là “cuộn tới phần tử HTML có id”.

| Dạng tài nguyên | Cách fragment có thể được diễn giải |
|---|---|
| **HTML** | Vị trí/đích trong tài liệu, thường theo id |
| **SVG** | Định danh hoặc cách hiển thị một phần nội dung SVG theo quy tắc liên quan |
| **Tài liệu PDF** | Một số trình xem PDF hỗ trợ tham số điều hướng như trang, vị trí, mức zoom; hành vi tùy phần mềm |
| **Media** | Một số user agent/định dạng hỗ trợ Media Fragments, chẳng hạn định vị theo thời gian |
| **SPA** | Ứng dụng JavaScript có thể tự diễn giải fragment như trạng thái điều hướng |

Ví dụ mang tính minh họa:

~~~text
https://docs.example.com/guide.html#examples
https://static.example.com/manual.pdf#page=12
https://media.example.com/lesson.mp4#t=30
~~~

**#page=12** và **#t=30** chỉ có ý nghĩa nếu trình xem/loại media hỗ trợ cách diễn giải tương ứng. HTTP server không đương nhiên nhận **page=12** hay **t=30** làm query parameter. Một trình phát media có thể chủ động gửi các **Range requests** để lấy vùng dữ liệu cần thiết, nhưng những request đó được xây riêng; fragment không trở thành một phần của request target.

### Content negotiation có liên quan không?

Có, theo nghĩa **cách diễn giải fragment phụ thuộc biểu diễn được chọn**, còn việc chọn biểu diễn có thể dựa vào **Accept**, **Accept-Language** hoặc quy tắc của ứng dụng:

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: vi
~~~

Server có thể trả HTML tiếng Việt hoặc một biểu diễn khác theo khả năng của nó. **#overview** trong URL ban đầu không được HTTP gửi tự động để tham gia content negotiation. Client giải nghĩa fragment với representation mà nó thực sự nhận được.

Không nên giả định một fragment luôn có cùng ý nghĩa qua mọi media type: quy tắc xử lý trong một tài liệu HTML có thể không phù hợp với JSON hay một biểu diễn khác.

## 5. Fragment và query: giống hình thức, khác vị trí và đường đi

So sánh hai URL:

~~~text
A. https://example.com/search?q=http
B. https://example.com/search#q=http
~~~

Chúng khác nhau về ý nghĩa HTTP:

| Đặc điểm | A: query **?q=http** | B: fragment **#q=http** |
|---|---|---|
| Vị trí | Sau dấu **?**, trước **#** nếu có | Sau dấu **#** |
| HTTP request target | **/search?q=http** | **/search** |
| Server nhận tham số tìm kiếm tự động? | Có thể, nếu server hỗ trợ quy ước query | **Không** |
| Có thể thay đổi URL trong browser? | Có | Có |
| Có thể được JavaScript đọc? | Có | Có |
| Tác động trực tiếp đến khóa cache HTTP thông thường? | Có thể, vì target URI thay đổi | Không, vì fragment không thuộc target URI |

### Dấu ? sau # không tạo query HTTP

~~~text
https://app.example.com/#/orders/42?tab=history
~~~

Ở đây:

~~~text
HTTP path:   /
HTTP query:  không có
Fragment:    /orders/42?tab=history
~~~

Đoạn **?tab=history** là một phần của fragment do ứng dụng client xử lý. Ngược lại:

~~~text
https://app.example.com/?lang=vi#/orders/42
~~~

có **HTTP query lang=vi**, còn **/orders/42** nằm trong fragment.

Đây là bẫy phổ biến khi xem log gateway: bạn thấy URL trong browser có vẻ chứa **/orders/42**, nhưng request đầu tiên trên server vẫn chỉ là **GET /**.

## 6. SPA hash routing: dùng fragment để điều hướng trên client

Một số single-page application (SPA) dùng fragment làm nơi lưu route giao diện:

~~~text
https://app.example.com/#/dashboard
https://app.example.com/#/orders/42
https://app.example.com/#/orders/42?tab=payments
~~~

Khi tải ứng dụng từ server, browser có thể gửi:

~~~http
GET / HTTP/1.1
Host: app.example.com
Accept: text/html
~~~

Sau đó JavaScript đọc phần fragment và quyết định màn hình nào cần hiển thị. Ứng dụng có thể dùng một HTTP API riêng:

~~~http
GET /api/orders/42 HTTP/1.1
Host: app.example.com
Accept: application/json
~~~

Điểm cần phân biệt:

1. Fragment **#/orders/42** không được gửi tự động trong request lấy HTML.
2. JavaScript **đã đọc fragment** và **chủ động tạo** request API tới **/api/orders/42**.
3. Request API thứ hai có path riêng do ứng dụng xây dựng; không phải bằng chứng fragment ban đầu được truyền trong request target đầu tiên.

### Hash routing và history routing

| Cách điều hướng | URL ví dụ | Request tới server khi tải trực tiếp |
|---|---|---|
| **Hash routing** | **https://app.example.com/#/orders/42** | Thông thường target path là **/** |
| **History/path routing** | **https://app.example.com/orders/42** | Target path là **/orders/42** |

Với history routing, server hoặc gateway thường cần được cấu hình trả ứng dụng web cho những path tương ứng khi người dùng tải trực tiếp trang. Với hash routing, phần route nằm ở fragment và không được gửi trong HTTP request đầu tiên. Hai cách có khác biệt rõ ràng đối với log, cấu hình server và deep link.

### Sự kiện hashchange

Trong browser, có thể quan sát sự thay đổi của fragment:

~~~javascript
window.addEventListener("hashchange", () => {
  console.log(window.location.hash);
});
~~~

Đây là code chạy **ở client**, không phải code server. Việc xử lý **hashchange** không tự đồng nghĩa với việc phát sinh HTTP request mới; hành vi phát sinh request hay không phụ thuộc logic mà ứng dụng viết.

## 7. Fragment và HTTP redirect: một ngoại lệ dễ hiểu nhầm

Server **có thể gửi URL chứa fragment trong response**, ví dụ trong header **Location** của redirect. Điều đó khác với việc fragment được gửi **từ client lên server** như một phần của request target.

### 7.1. Location có fragment tường minh

Giả sử client truy cập:

~~~text
https://docs.example.com/old#intro
~~~

Server có thể trả response:

~~~http
HTTP/1.1 302 Found
Location: /new#overview
Content-Length: 0
~~~

User agent theo redirect sẽ giải Location thành URL tương ứng, với fragment **overview** (nếu cơ chế điều hướng hỗ trợ). Request mới đến server dùng target **/new**, không mang **#overview**.

### 7.2. Location không có fragment có thể kế thừa fragment cũ

Trong ngữ nghĩa redirect HTTP, nếu giá trị **Location** của một response 3xx **không có thành phần fragment**, user agent xử lý redirect như thể nó kế thừa fragment từ URI reference ban đầu đã dẫn tới request, nếu reference đó có fragment.

Ví dụ:

~~~text
URL ban đầu người dùng mở:
https://docs.example.com/old#intro

Server phản hồi:
HTTP/1.1 308 Permanent Redirect
Location: /new

URL sau redirect ở phía user agent:
https://docs.example.com/new#intro

HTTP request target tiếp theo:
/new
~~~

**Server không cần biết fragment intro** để xảy ra hành vi kế thừa này: nó chỉ gửi **Location: /new**. Client giữ ngữ cảnh fragment của hành trình điều hướng.

### 7.3. Fragment rỗng tường minh khác không có fragment

~~~text
Location: /new    -> không có fragment; có thể kế thừa fragment cũ
Location: /new#   -> có fragment rỗng; không kế thừa fragment cũ
Location: /new#x  -> dùng fragment x
~~~

Sự khác biệt nhỏ ở ký tự **#** có thể ảnh hưởng hành vi điều hướng, mặc dù request target HTTP tới **/new** vẫn không bao gồm fragment.

### 7.4. Redirect có thể thay path/query và sinh request mới

Fragment không đi vào request target, nhưng redirect có thể thay đổi tài nguyên HTTP đích:

~~~text
URL gốc: https://example.com/old?lang=vi#intro
Location: /new?lang=en
URL mới: https://example.com/new?lang=en#intro
HTTP request target mới: /new?lang=en
~~~

Phần **lang=en** trong query của Location được gửi theo request mới; **intro** vẫn là fragment phía client. HTTP 301/302/303/307/308 còn có quy tắc riêng về method và việc theo redirect, không thể chỉ nhìn fragment để suy method cuối.

## 8. Fragment tác động thế nào đến HTTP cache?

Theo ngữ nghĩa HTTP caching, khóa cache chính thường dựa trên **method** cùng **target URI**, có thể thêm các trường request header cho biến thể theo **Vary**. Vì fragment không là thành phần của HTTP target URI, hai URL khác nhau chỉ ở fragment có thể dùng chung response được cache cho tài nguyên chính.

~~~text
https://docs.example.com/guide.html#intro
https://docs.example.com/guide.html#examples
~~~

Nếu chúng dẫn đến cùng target HTTP **/guide.html**, cache có thể tái sử dụng cùng representation theo các quy tắc cache hiện hành. Điều đó không bảo đảm không có request nào khác xảy ra: JavaScript, tài nguyên phụ, revalidation, cache directives hoặc ứng dụng có thể dẫn tới hành vi mạng riêng.

Ngược lại:

~~~text
https://docs.example.com/guide.html?lang=vi#intro
https://docs.example.com/guide.html?lang=en#intro
~~~

có **query khác nhau**, vì vậy target URI khác nhau. Hai response có thể khác về nội dung, cache key và các header liên quan. **Fragment intro giống nhau** không làm hai request HTTP trở thành một target.

### Fragment không tạo 404 từ server khi không tìm thấy đích HTML

Giả sử server trả cùng trang HTML với status **200 OK**. Một link **#details** không có phần tử tương ứng không làm status response biến thành 404. Việc tìm và cuộn đến phần tử là nhiệm vụ phía client; nếu ứng dụng JavaScript muốn hiển thị thông báo “không tìm thấy section”, đó là logic giao diện riêng.

## 9. Fragment có xuất hiện trong log, Referer hay công cụ mạng không?

Cần xác định rõ **log ở đâu**:

- **Access log HTTP server/gateway:** theo request target thông thường, không thấy fragment vì nó không được gửi trong target.
- **Thanh địa chỉ, lịch sử browser, bookmark, ảnh chụp màn hình:** có thể chứa fragment.
- **JavaScript phía client:** có thể đọc **location.hash** hoặc phân tích URL đầy đủ mà nó có quyền truy cập.
- **Analytics/telemetry phía client:** nếu ứng dụng chủ động thu thập full URL, fragment có thể bị ghi nhận.
- **Một HTTP request khác do ứng dụng chủ động tạo:** có thể chứa dữ liệu *lấy từ fragment* trong query, body hoặc header do code quyết định.

### Referer có tự gửi fragment không?

Trong mô hình referrer của web, **fragment không được đưa vào giá trị Referer thông thường**. Browser cũng áp dụng **Referrer-Policy** để giới hạn những phần URL và trường hợp gửi referrer. Không nên dùng sự vắng mặt của fragment trong Referer để kết luận fragment không bao giờ bị lộ bằng bất kỳ con đường nào.

Ví dụ một trang JavaScript có thể cố ý gửi nội dung hash lên API:

~~~javascript
const fragment = window.location.hash.slice(1);

// Ví dụ minh họa: ứng dụng CHỦ ĐỘNG gửi dữ liệu đọc từ fragment.
fetch("/api/navigation", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ fragment })
});
~~~

Ở đây server có thể nhận dữ liệu fragment trong **request body của một request mới**, vì **ứng dụng tự gửi**; quy tắc HTTP về việc loại bỏ fragment khỏi request target ban đầu không bị thay đổi.

### Có nên để access token hoặc mật khẩu trong fragment?

**Không nên coi fragment là nơi lưu bí mật an toàn.** Dù không tự được gửi trong HTTP request target, nó vẫn có thể bị truy cập bởi code client, lưu trong lịch sử, ghi vào telemetry, xuất hiện trong ảnh chụp màn hình hoặc bị chuyển tiếp bằng logic ứng dụng.

Một số luồng xác thực web trong lịch sử từng đưa token vào fragment, nhưng điều đó không làm fragment trở thành vùng lưu trữ bí mật có thể tin cậy. Với ứng dụng hiện đại, cần dùng luồng xác thực được khuyến nghị và bảo vệ token theo mô hình đe dọa cụ thể.

## 10. Dấu # là dữ liệu thì phải xử lý thế nào?

Giả sử người dùng cần tìm đúng từ khóa:

~~~text
C# HTTP
~~~

Nếu ghép trực tiếp:

~~~text
https://example.com/search?q=C# HTTP
~~~

thì dấu **#** bắt đầu fragment; **q=C** là phần query còn ** HTTP** sau dấu # nằm trong fragment (chưa kể dấu cách thô không hợp lệ theo cú pháp URI chuẩn). Server không nhận được từ khóa như ý định.

Cách phù hợp khi giá trị query được mã hóa theo UTF-8 là:

~~~text
https://example.com/search?q=C%23%20HTTP
~~~

Tương tự, nếu **#** là một ký tự dữ liệu trong **path segment**:

~~~text
Ý định: tên tài nguyên a#b
Path có thể mã hóa: /files/a%23b
~~~

### Mã hóa %23 không mở fragment

~~~text
https://example.com/search?q=a%23b
~~~

Trong URL này, **%23** nằm **trong query** như dữ liệu được percent-encode. Nó không được parse thành dấu **#** phân cách trước khi xác định ranh giới thành phần. Khi server giải mã giá trị **q**, nó có thể nhận **a#b** theo quy ước query tương ứng.

Ngược lại:

~~~text
https://example.com/search?q=a#b
~~~

có query **q=a** và fragment **b**.

### Không tự encode hoặc decode toàn bộ URL

Percent-encoding phải phù hợp với **ngữ cảnh thành phần** (path segment, query value, fragment value...). Nếu encode cả chuỗi **https://...**, bạn có thể làm biến mất ranh giới scheme/path/query. Nếu decode quá sớm các ký tự reserved, giá trị dữ liệu có thể bị hiểu lại thành dấu phân cách.

Ví dụ trong query dạng form:

~~~text
Giá trị: a#b & c
Encoded: a%23b+%26+c
~~~

Dấu **+** trong form encoding biểu diễn dấu cách; trong cú pháp URI tổng quát, **+** không tự động có nghĩa là dấu cách. Java hoặc framework cần giải mã theo đúng quy ước của API.

## 11. Đọc fragment bằng Java, không nhầm nó với query

Java cung cấp **java.net.URI** để parse các thành phần URL mà không cần tạo kết nối mạng.

### 11.1. getFragment và getRawFragment

~~~java
import java.net.URI;

public class FragmentDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://docs.example.com/guide.html?lang=vi#request"
        );

        System.out.println("Scheme: " + uri.getScheme());
        System.out.println("Host: " + uri.getHost());
        System.out.println("Path: " + uri.getRawPath());
        System.out.println("Query: " + uri.getRawQuery());
        System.out.println("Fragment: " + uri.getFragment());
        System.out.println("Raw fragment: " + uri.getRawFragment());
    }
}
~~~

Kết quả:

~~~text
Scheme: https
Host: docs.example.com
Path: /guide.html
Query: lang=vi
Fragment: request
Raw fragment: request
~~~

**getFragment()** trả nội dung fragment đã được giải mã, **getRawFragment()** giữ lại dạng percent-encoded. Nếu URI không có fragment, cả hai có thể trả **null**; nếu có dấu # mà không có nội dung sau đó, fragment là chuỗi rỗng.

### 11.2. Phân biệt # trong query và fragment

~~~java
import java.net.URI;

URI a = URI.create("https://example.com/search?q=a%23b");
URI b = URI.create("https://example.com/search?q=a#b");

System.out.println(a.getRawQuery());     // q=a%23b
System.out.println(a.getRawFragment());  // null

System.out.println(b.getRawQuery());     // q=a
System.out.println(b.getRawFragment());  // b
~~~

**Lưu ý:** **getQuery()** trả query đã giải mã, không tự tách thành map tham số. Để parse các cặp key/value, cần làm việc theo đúng quy tắc của query format; tách query *sau khi decode* có thể nhầm **%26** đã giải mã thành **&** của dữ liệu với dấu phân cách thật.

### 11.3. Resolve fragment-only reference

~~~java
import java.net.URI;

URI base = URI.create(
    "https://docs.example.com/guide.html?lang=vi#intro"
);

URI next = base.resolve("#examples");
System.out.println(next);
// https://docs.example.com/guide.html?lang=vi#examples
~~~

Kết quả giữ scheme, authority, path và query của base, đồng thời thay fragment bằng **examples**.

### 11.4. Đọc fragment không phải gửi HTTP request

Các ví dụ Java trên chỉ parse/resolve URI; **không tạo kết nối mạng**. Khi dùng **HttpClient** để gọi endpoint, target HTTP nên được xác định theo URL **không gồm fragment**, còn phần fragment (nếu ứng dụng có giao diện) được xử lý ở client.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

URI httpTarget = URI.create(
    "https://docs.example.com/guide.html?lang=vi"
);

HttpRequest request = HttpRequest.newBuilder(httpTarget)
    .GET()
    .build();

System.out.println(request.uri());
// https://docs.example.com/guide.html?lang=vi
~~~

Đoạn code chỉ xây dựng **HttpRequest**, không gửi request. HTTP method và headers không phải thành phần của fragment, cũng không phụ thuộc vào việc browser muốn cuộn tới mục nào.

## 12. Lỗi thường gặp khi phân tích fragment

| Hiện tượng | Cách hiểu sai thường gặp | Hướng kiểm tra đúng |
|---|---|---|
| Server log không thấy **#intro** | “Proxy đã xóa mất tham số” | Fragment vốn không nằm trong HTTP request target |
| URL đổi từ **#a** sang **#b** nhưng không thấy GET | “Browser bỏ qua click” | Điều hướng cùng document có thể cập nhật fragment không cần fetch mới |
| Link **#section** không cuộn tới đâu | “HTTP 404 vì section không tồn tại” | Kiểm tra DOM, id, fragment processing của browser |
| API nhận **q=C** thay vì **q=C#** | “Server cắt bớt query” | Dấu # dữ liệu phải encode thành **%23** |
| Browser hiển thị **#/orders/42**, server chỉ log **GET /** | “Gateway làm sai route” | Đây có thể là hash routing ở client |
| Sau redirect URL vẫn có **#intro** | “Server đã biết và trả lại intro” | Có thể do quy tắc kế thừa fragment khi Location không có fragment |
| Đổi fragment nhưng dữ liệu UI khác | “Server dùng fragment làm cache key” | Kiểm tra JavaScript có chủ động gọi API/cập nhật state không |
| Fragment chứa token bị lộ qua log client | “Fragment luôn bí mật vì không gửi HTTP” | Kiểm tra client scripts, telemetry và lịch sử |

### Quy trình debug có hệ thống

1. **Parse URL chính xác:** phân biệt path, query, fragment; không tự tách theo dấu # sau khi đã percent-decode.
2. **Xác định HTTP target:** bỏ fragment khỏi request target; giữ lại path và query.
3. **Đọc Network panel hoặc log HTTP:** kiểm tra method, target URI, headers, response status và body; không mong đợi fragment trong request line.
4. **Kiểm tra browser/client:** với HTML, kiểm tra đích trong DOM; với SPA, kiểm tra hash router và code xử lý **hashchange**.
5. **Nếu có redirect:** kiểm tra từng status 3xx, header Location và fragment kế thừa/ghi đè.
6. **Nếu có HTTP cache:** phân biệt thay đổi query (đổi target URI) với thay đổi fragment (không đổi HTTP target).
7. **Nếu có dữ liệu nhạy cảm:** kiểm tra các luồng JavaScript, telemetry, bookmark và lịch sử, không chỉ access log server.

## 13. Bài tập có đáp án

### Bài 1 — Xác định fragment

Cho URL:

~~~text
https://example.com:9443/docs/http.html?lang=vi#status-codes
~~~

Hãy nêu path, query, fragment và port.

**Đáp án:** Path là **/docs/http.html**; query là **lang=vi**; fragment là **status-codes**; port là **9443**. Fragment không phải phần query hay path.

### Bài 2 — Viết HTTP/1.1 request đúng

URL người dùng:

~~~text
https://api.example.com/books/42?include=author#reviews
~~~

Hãy viết request line GET và header Host khi gọi trực tiếp origin server.

**Đáp án:**

~~~http
GET /books/42?include=author HTTP/1.1
Host: api.example.com
~~~

Không gửi **#reviews** trong request target.

### Bài 3 — Hai fragment có tạo hai HTTP target không?

So sánh:

~~~text
https://docs.example.com/guide.html#request
https://docs.example.com/guide.html#response
~~~

**Đáp án:** Không. Cả hai có cùng HTTP target URI **https://docs.example.com/guide.html**. Sự khác biệt fragment có thể ảnh hưởng điều hướng phía client.

### Bài 4 — Query hay fragment?

Cho:

~~~text
https://example.com/search#q=java?page=2
~~~

Query HTTP là gì?

**Đáp án:** **Không có query HTTP.** Toàn bộ **q=java?page=2** là fragment vì xuất hiện sau dấu **#**. HTTP request target là **/search**.

### Bài 5 — Encode dấu # trong giá trị tìm kiếm

Muốn gửi giá trị **C#** trong tham số **q** của **/search**, URL nào đúng?

~~~text
A. /search?q=C#
B. /search?q=C%23
~~~

**Đáp án:** **B**, vì **%23** là dấu # dữ liệu trong query. Trong A, dấu # mở fragment.

### Bài 6 — HTML không tìm thấy id

Browser mở **https://example.com/page.html#missing**, server trả **200 OK**, nhưng trang không có phần tử id **missing**. Server có phải đổi status thành **404** không?

**Đáp án:** Không. Server đã trả representation của **/page.html**; việc định vị phần tử trong representation được xử lý phía browser. HTTP response không tự đổi status vì fragment không có đích trong HTML.

### Bài 7 — SPA hash routing

Người dùng mở:

~~~text
https://app.example.com/#/orders/42?tab=items
~~~

Nếu server phục vụ SPA tại path **/**, request tải trang ban đầu thường có path/query nào?

**Đáp án:** HTTP path **/**, query **không có**. Phần **/orders/42?tab=items** là fragment mà router phía client có thể đọc và dùng để tạo request API riêng.

### Bài 8 — Fragment kế thừa sau redirect

Người dùng mở **https://example.com/old#intro**. Server trả **308 Permanent Redirect**, **Location: /new**. URL cuối cùng trong user agent theo quy tắc kế thừa fragment là gì?

**Đáp án:** **https://example.com/new#intro**. Request target tiếp theo đến server là **/new**, không có fragment.

### Bài 9 — Location có fragment rỗng

Giữ ví dụ Bài 8, nhưng server trả **Location: /new#**. Fragment **intro** có được kế thừa không?

**Đáp án:** **Không.** Location có thành phần fragment rỗng tường minh, khác với việc thiếu fragment. URL đích có fragment rỗng; request HTTP vẫn không truyền fragment.

### Bài 10 — Fragment và HTTP cache

Một cache đã giữ response cho **GET /manual.html**. Người dùng mở **/manual.html#chapter-1** rồi **/manual.html#chapter-2**. Chỉ khác fragment có bắt buộc tạo hai cache entry HTTP khác nhau không?

**Đáp án:** **Không.** Target URI của hai yêu cầu HTTP là như nhau; fragment không tham gia target URI/cache key chính. Việc browser tải lại hay gọi API khác còn phụ thuộc cache directives và code client.

### Bài 11 — Java đọc fragment được nhưng server không thấy

Java chạy:

~~~java
URI uri = URI.create("https://example.com/page#intro");
System.out.println(uri.getFragment()); // intro
~~~

Điều này có chứng minh HTTP server đã nhận **intro** không?

**Đáp án:** **Không.** **getFragment()** chỉ phân tích chuỗi URI đang nằm trong bộ nhớ Java, không gửi request. Fragment không tự trở thành HTTP request target.

### Bài 12 — Fragment có tuyệt đối không thể tới server?

Một SPA đọc **location.hash** rồi gửi giá trị đó bằng **fetch("/api/state", { method: "POST", body: ... })**. Backend có thể đọc giá trị fragment không?

**Đáp án:** **Có thể**, nhưng **chỉ vì ứng dụng đã chủ động đưa dữ liệu đọc từ fragment vào body của request khác**. Đây không phải hành vi mặc định của giao thức khi browser truy cập URL ban đầu.

### Bài 13 — Query khác, fragment giống

So sánh:

~~~text
https://example.com/guide?lang=vi#intro
https://example.com/guide?lang=en#intro
~~~

Hai URL có cùng HTTP target URI không?

**Đáp án:** **Không.** Query **lang=vi** và **lang=en** khác nhau nên target URI khác; fragment **intro** giống nhau không thay đổi kết luận.

## 14. Tóm tắt

Đọc URL từ trái sang phải:

~~~text
https://docs.example.com/guide.html?lang=vi#summary
        └── host ──┘ └── path ─┘ └query┘ └fragment┘

HTTP request target: /guide.html?lang=vi
Xử lý ở client:     #summary
~~~

**Fragment là thành phần sau dấu # dùng để tham chiếu nội dung con hoặc trạng thái điều hướng phía client.** Nó **không được tự động gửi trong HTTP request target**, dù browser có thể hiển thị nó trên thanh địa chỉ. Trong HTML, fragment thường định vị một phần tử; trong SPA, code JavaScript có thể dùng nó làm route; trong những media khác, cách giải nghĩa còn phụ thuộc loại biểu diễn và trình xem.

Khi phân tích HTTP request-response, hãy tách rõ **path/query** (dùng cho target URI, routing, caching và xử lý server) với **fragment** (không tự đi vào request target). Tuy nhiên, không xem fragment là nơi lưu bí mật: code client có thể đọc và chủ động gửi nó đi. Với redirect, fragment có thể được ghi đè hoặc kế thừa theo Location mà server không hề nhận fragment ở request ban đầu.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), mục 3.5 về fragment và các phần về URI reference.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), các phần về target URI và redirection/Location.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), các dạng request target.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), pseudo-headers gồm **:path**.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), quy tắc cache key.
- [HTML Living Standard](https://html.spec.whatwg.org/), xử lý fragment và điều hướng tài liệu.
- [MDN — URI fragment](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Fragment): fragment trong URL và browser.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): phương thức **getFragment()**, **getRawFragment()** và **resolve()**.
