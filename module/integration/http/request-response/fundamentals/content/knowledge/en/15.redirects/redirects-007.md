# Giới hạn số lần chuyển hướng và phát hiện vòng lặp

Một người dùng mở **https://shop.example.com/account**. Trình duyệt chuyển sang **/login**, rồi lại quay về **/account**. Sau một lúc, browser báo *Too many redirects* thay vì hiển thị trang. Một HTTP client khác có thể trả về response **302 Found** cuối cùng, hoặc báo đã vượt số lần chuyển hướng cho phép.

~~~text
GET /account
  |
  | 302 Location: /login
  v
GET /login
  |
  | 302 Location: /account
  v
GET /account
  |
  | 302 Location: /login
  v
... lặp tiếp nếu không được ngăn
~~~

Hai response **302** riêng lẻ có thể hoàn toàn hợp lệ về cú pháp. Sự cố nằm ở **quan hệ giữa các response trong cả chuỗi**: request không tiến tới một kết quả kết thúc, mà quay lại các trạng thái cũ. Điều quan trọng không chỉ là phát hiện hai URL giống nhau; còn phải có **ngân sách số lần redirect, thời gian và chính sách kết nối** để bảo vệ client trước những chuỗi không bao giờ kết thúc, kể cả khi mỗi hop có URL khác nhau.

Bài học **“Giới hạn số lần chuyển hướng và phát hiện vòng lặp”** thuộc chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Chủ đề này nối các mảnh ghép **URL, HTTP methods, status codes, Location header, body, phiên bản giao thức và kết nối**, đồng thời giúp phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client-server đúng ngữ nghĩa.

**Mục tiêu sau bài học:**

- Mô tả chính xác **redirect hop**, **redirect chain**, **redirect loop** và **maximum redirects**.
- Phân biệt **phát hiện URL lặp lại** với **giới hạn ngân sách redirects**; hiểu vì sao cần cả hai.
- Theo dõi **status + Location + target URI + method + trạng thái liên quan** ở từng hop.
- Nhận ra các kiểu loop từ **HTTPS/reverse proxy**, canonical hostname, trailing slash, đăng nhập, ngôn ngữ, gateway và cache.
- Giải đúng Location tương đối/tuyệt đối; nhận diện URI có **query tăng mãi**, fragment, percent-encoding và thay đổi origin.
- Cấu hình và kiểm tra giới hạn bằng **curl, Java HttpClient**, và xây server demo bằng **Spring MVC**.
- Xác định hành vi khi chạm giới hạn: **dừng**, trả response hoặc báo lỗi phù hợp; không coi đó là lỗi server 3xx riêng biệt.
- Áp dụng các giới hạn nhằm giảm **SSRF, rò rỉ credentials, chi phí kết nối, vòng lặp tải body** và sự cố vận hành.

## 1. Một chuỗi redirect hoạt động như thế nào?

Client gửi một HTTP request và nhận response thuộc loại redirect, thường là **301, 302, 303, 307 hoặc 308** với trường **Location** chỉ URI đích. Nếu client chọn theo, nó tạo **request mới** tới URI đó.

~~~text
Client                                Server
  |                                     |
  | GET /legacy                         |
  |------------------------------------>|
  |                                     |
  | 301 Location: /v2/                  |
  |<------------------------------------|
  |                                     |
  | GET /v2/                            |
  |------------------------------------>|
  |                                     |
  | 302 Location: /v2/home              |
  |<------------------------------------|
  |                                     |
  | GET /v2/home                        |
  |------------------------------------>|
  |                                     |
  | 200 OK                              |
  |<------------------------------------|
~~~

Chuỗi trên có **ba request HTTP**, trong đó client **theo hai redirect**. Nó kết thúc bằng **200 OK** nhưng hoàn toàn có thể kết thúc bằng 204, 404, 500 hoặc một status khác. **Theo Location không bảo đảm kết quả cuối thành công.**

### 1.1. Thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Hop** | Một bước request đến URI đích sau khi theo Location của response trước |
| **Redirect response** | Response hướng client sang URI khác, ví dụ 302 + Location |
| **Redirect chain** | Chuỗi nhiều request-response liên tiếp do các redirect tạo ra |
| **Redirect count** | Số lần client thực sự **theo** Location, không đồng nghĩa số HTTP requests |
| **Redirect limit** | Ngân sách số lần chuyển hướng client cho phép trong một chuỗi |
| **Cycle/loop** | Một chuỗi quay lại cùng trạng thái hoặc diễn biến tuần hoàn, không kết thúc |
| **Visited set** | Tập các trạng thái hoặc URI đã gặp để hỗ trợ phát hiện lặp |
| **Final response** | Response khi client dừng vì đã đến đích, vì policy hoặc vì giới hạn |

Một response **304 Not Modified** cũng thuộc nhóm status 3xx theo chữ số hàng trăm, nhưng **không phải redirect cần theo Location**: nó phục vụ conditional request/cache validation. Cũng không được coi **201 Created + Location** là lệnh redirect chỉ vì có header Location.

### 1.2. Có phải cứ 3xx là tự theo?

**Không.** Client có thể cấu hình không theo redirect, từ chối URL đích vì chính sách hoặc không thể phát lại request body. Khi đó chuỗi kết thúc ngay tại response 3xx.

Ví dụ:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /upload-node-b
Content-Length: 0
~~~

Một HTTP client có chế độ **không tự follow** có thể trả nguyên response này cho ứng dụng; nó không phải một vòng lặp và cũng không tiêu tốn thêm redirect hops.

### 1.3. Đếm đúng số hop

~~~text
Request 1: GET /a    -> 301 Location: /b
Request 2: GET /b    -> 302 Location: /c
Request 3: GET /c    -> 200 OK
~~~

Ở đây:

- Tổng request = **3**.
- Số redirect đã theo = **2**.
- Có **2 response redirect** và **1 response cuối**.

Với **giới hạn tối đa 2 lần follow**, chuỗi này có thể hoàn tất. Với giới hạn **1 lần follow**, client có thể dừng khi nhận 302 ở **/b**, dù Location vẫn tồn tại.

**Mỗi thư viện có thể định nghĩa cách báo số hops hơi khác trong API/log**, vì vậy phải đọc tài liệu của client, không chỉ dựa vào một biến mang tên *redirectCount*.

## 2. Vì sao redirect loop nguy hiểm?

Một vòng lặp không chỉ gây ra một trang trắng; nó lặp lại các thao tác mạng và xử lý:

- **Tăng latency:** mỗi hop thường thêm một vòng trao đổi request-response.
- **Tăng lưu lượng:** request/response headers, DNS, TLS và content có thể được truyền thêm.
- **Tăng tải backend:** gateway, app, authentication middleware và cache phải xử lý nhiều requests.
- **Tăng chi phí retry/replay:** với **307/308**, POST/PUT body có thể được gửi lại qua nhiều hops nếu client hỗ trợ.
- **Kéo dài hoặc vượt timeout:** nhiều hops có thể ăn hết thời gian dành cho nghiệp vụ.
- **Rò rỉ dữ liệu:** Location đổi origin hoặc scheme có thể khiến request/credentials bị gửi tới nơi không được phép nếu client triển khai kém.
- **Làm lỗi khó định vị:** response ở mỗi hop trông hợp lệ, trong khi nguyên nhân nằm ở hai quy tắc server hoặc proxy mâu thuẫn.

Ví dụ request POST 50 MB gặp chuỗi **307**:

~~~text
POST /uploads-a  (50 MB)
  -> 307 /uploads-b
POST /uploads-b  (50 MB)
  -> 307 /uploads-a
POST /uploads-a  (50 MB)
  -> ...
~~~

Nếu body có thể replay và client cứ theo, có thể gây băng thông rất lớn mà **không hoàn thành upload**. Giới hạn redirect giúp dừng trước khi chuỗi làm cạn tài nguyên.

**HTTP 3xx không thay thế timeout, retry budget hoặc chính sách an toàn.** Cần đặt giới hạn ở nhiều lớp.

## 3. Vòng lặp redirect cơ bản: A → B → A

Ví dụ dễ thấy:

~~~http
GET /a HTTP/1.1
Host: example.com
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: /b
Content-Length: 0
~~~

Request thứ hai:

~~~http
GET /b HTTP/1.1
Host: example.com
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: /a
Content-Length: 0
~~~

Client sắp quay về **GET /a**. Nếu trạng thái và phản hồi liên quan không thay đổi, đây là một **chu trình hai đỉnh**.

~~~text
   +-------------+
   |             |
   v             |
 /a --302--> /b  |
  ^           |  |
  +---302-----+  |
   |             |
   +-------------+
~~~

Một cách phát hiện là lưu **URI/method đã gặp**, rồi khi URI/method xuất hiện lại, coi đó là tín hiệu mạnh về vòng lặp.

### 3.1. Self-redirect: A → A

~~~http
HTTP/1.1 301 Moved Permanently
Location: /a
~~~

được trả cho:

~~~http
GET /a HTTP/1.1
Host: example.com
~~~

Nếu URI sau resolution vẫn là **http://example.com/a** và method giữ GET, client có thể nhận ra vòng lặp **ngay từ lần redirect đầu**.

### 3.2. Chu trình ba đỉnh

~~~text
/a --301--> /b
/b --302--> /c
/c --307--> /a
~~~

Các status khác nhau không ngăn loop. Một request GET thường tiếp tục là GET qua cả ba mã; nếu client theo, nó quay lại **/a**.

### 3.3. Không cần hai URI y hệt để chuỗi vô hạn

~~~text
/next?step=1  -> 302 /next?step=2
/next?step=2  -> 302 /next?step=3
/next?step=3  -> 302 /next?step=4
...
~~~

**Mỗi URI đều khác**, nên visited set chỉ lưu URL sẽ không phát hiện chu kỳ bằng equality. Đây là lý do phải có **giới hạn số redirects độc lập với phát hiện URL lặp lại**.

### 3.4. Vòng lặp có thể xen kẽ nhiều origin

~~~text
https://www.example.com/
  -> 301 https://example.com/
  -> 302 https://www.example.com/
  -> ...
~~~

Không thể phát hiện bằng cách chỉ so path **/**. Phải tính **scheme, host, effective port, path, query và method** trong trạng thái được quan sát.

## 4. Giới hạn tối đa số lần chuyển hướng

**Maximum redirects** là ngân sách do client hoặc ứng dụng đặt cho số lần **thực sự theo** response redirect trong một tác vụ HTTP.

Ví dụ với ngân sách **3 redirects**:

~~~text
GET /start
  | 301 Location: /one     [follow #1]
  v
GET /one
  | 302 Location: /two     [follow #2]
  v
GET /two
  | 307 Location: /three   [follow #3]
  v
GET /three
  | 302 Location: /four    [sắp follow #4]
  X
DỪNG: sẽ vượt maxRedirects=3
~~~

Client đã gửi **4 HTTP requests** (từ **/start** đến **/three**), đã theo **3 redirects**, và không gửi GET **/four**.

### 4.1. Không có con số tối đa cố định cho mọi HTTP client

HTTP Semantics khuyến nghị client phát hiện và can thiệp khi có vòng lặp, nhưng **không định ra một giá trị max redirects duy nhất bắt buộc mọi browser hoặc thư viện phải dùng**. Defaults và cách cấu hình tùy implementation.

Trong API client tự quản lý, **3–10 hops** có thể là một dải *để cân nhắc qua đo kiểm* cho hệ thống có chuỗi ngắn; **đó không phải ngưỡng chuẩn từ RFC**. Chọn giới hạn dựa trên topology, latency, compatibility và mức độ tin cậy của target.

### 4.2. Không reset bộ đếm ở mỗi hop

Sai:

~~~text
GET /a -> 302 /b (tạo request mới count=0)
GET /b -> 302 /c (lại count=0)
GET /c -> 302 /a (lại count=0)
...
~~~

Đúng là giữ ngân sách **xuyên suốt redirect chain của một tác vụ**. Nếu mỗi request tự tạo bộ đếm mới, một vòng lặp có thể tiếp diễn không giới hạn.

### 4.3. Số response 3xx không nhất thiết bằng số lần đã theo

Với **maxRedirects = 2**:

~~~text
GET /a -> 301 /b     [follow #1]
GET /b -> 302 /c     [follow #2]
GET /c -> 308 /d     [không follow #3]
~~~

Client đã có **3 response redirect**, nhưng chỉ theo **2 redirects**. Nó có thể trả 308 cuối hoặc báo lỗi, tùy API. Đừng suy ra số requests bằng một công thức khi chưa hiểu semantics tham số/thống kê client.

### 4.4. Max redirects khác với timeout và retry budget

Một chuỗi 2 redirects vẫn có thể chậm vì DNS, TLS, server delay hoặc body transfer. Vì vậy nên có đồng thời:

- **Connect timeout** cho thiết lập kết nối.
- **Request/operation deadline** giới hạn tổng thời gian.
- **Redirect limit** chặn chuỗi quá nhiều hops.
- **Response size/body limit** tránh nhận dữ liệu quá lớn.
- **Retry budget** và deadline chung nếu còn chính sách retry.

Nếu mỗi retry lại được theo nhiều redirects, số request tổng cộng có thể cao hơn tưởng tượng. Ví dụ 3 retries, mỗi lần theo 3 redirects, không còn là “tối đa bốn requests” cho toàn nghiệp vụ.

### 4.5. Hành vi khi chạm giới hạn

Client nên **dừng trước khi tạo request vượt giới hạn**. Thư viện có thể trả lỗi “too many redirects”, ném exception hoặc trả response 3xx cuối chưa được theo.

**Không có một HTTP status code phổ quát mà client phải tổng hợp khi vượt giới hạn.** Lỗi browser hiển thị không đồng nghĩa origin server đã trả một response HTTP 4xx/5xx mới.

## 5. Hai lớp bảo vệ: cycle detection và hop cap

~~~text
                  3xx + Location
                        |
                        v
                Resolve URI đích
                        |
                        v
             Policy/security checks
                        |
                        v
              Có cycle đáng tin?
                  /       \
                Có        Không
                |           |
              DỪNG          v
                       Hết hop budget?
                        /         \
                      Có          Không
                      |             |
                    DỪNG           Follow
~~~

**Visited-state detection** nhận ra sớm vòng lặp đơn giản như **A → B → A**.

**Hop cap** dừng chuỗi **/step/1 → /step/2 → /step/3 → ...** mà các URL đều khác nhau.

Hai cơ chế bổ sung cho nhau. Một client chỉ lưu visited URLs không chặn được tất cả chuỗi vô hạn; một client chỉ đợi max redirects có thể lãng phí nhiều requests cho vòng lặp rất ngắn.

**Không bỏ bảo vệ chỉ vì server đáng tin.** Gateway, cache hoặc middleware của chính mình vẫn có thể cấu hình sai.

## 6. URI xuất hiện lại chưa chắc là cùng trạng thái request

Điều khó của cycle detection là định nghĩa **“trạng thái đã gặp”**. Nếu chỉ lưu URL, client có thể chặn nhầm chuỗi hợp lệ có thay đổi method hoặc session.

### 6.1. POST → 303 → GET cùng URL không phải loop

~~~text
POST https://example.com/action
  -> 303 Location: /action
GET https://example.com/action
  -> 200 OK
~~~

Hai request có **cùng target URI**, nhưng **method khác nhau**. Client đã chuyển từ một thao tác ghi sang retrieval; không tạo vòng lặp.

Một visited set chỉ dùng URL sẽ thấy **/action** đã gặp và có thể kết luận sai. **Method là một phần quan trọng của trạng thái redirect.**

### 6.2. 307 tự redirect với cùng method là dấu hiệu mạnh

~~~text
POST /upload
  -> 307 Location: /upload
POST /upload
  -> 307 Location: /upload
...
~~~

URI và method không đổi. Nếu headers/session/body không thay đổi theo cách có ý nghĩa, đây là dấu hiệu rất mạnh của cycle. Nếu body không thể replay, client còn có thể dừng sớm hơn.

### 6.3. Cookie hoặc authentication state có thể thay đổi

Một flow đăng nhập có thể tạo ra:

~~~text
GET /dashboard (chưa đăng nhập)
  -> 302 Location: /login

GET /login
  -> 302 Location: /dashboard
     Set-Cookie: session=...

GET /dashboard (session mới)
  -> 200 OK
~~~

**GET /dashboard** xuất hiện hai lần nhưng trạng thái cookie/session đã thay đổi, khiến server trả response khác. Một cycle detector chỉ so **(method, URL)** có nguy cơ dừng nhầm.

Điều này **không có nghĩa phải log toàn bộ cookie hoặc token**. Tùy môi trường, cycle detector có thể xét dấu hiệu auth state thay đổi, còn hop cap vẫn giữ làm hàng rào cuối.

### 6.4. Request-state có thể gồm gì?

Một mô hình hữu ích cho debug:

~~~text
Request-state =
  method
  resolved URI excluding fragment
  relevant auth/session/negotiation state
  body replay state (nếu có)
~~~

Không có một khóa visited-state duy nhất phù hợp cho mọi client. Headers như **Cookie, Authorization, Accept-Language, Accept** có thể ảnh hưởng response, nhưng việc lưu chúng nguyên văn gây rủi ro bảo mật.

**Nguyên tắc thiết kế:** Với trình tải GET tài liệu đơn giản, visited theo **(method, normalized URI)** thường hữu ích; với login/session phải thận trọng trước khi dừng ngay ở URL trùng. Với thao tác ghi, ưu tiên giới hạn thấp, kiểm soát replay và URI đích. Luôn có **hop cap và total deadline** độc lập.

### 6.5. Không chuẩn hóa URI quá mức khi so trạng thái

Các URI sau có thể được server/router hiểu khác nhau:

~~~text
/files/a%2Fb
/files/a/b

/search?a=1&b=2
/search?b=2&a=1

/docs
/docs/
~~~

Không mặc định:

- Decode **%2F** thành dấu slash phân cách path rồi coi hai URL là cùng tài nguyên.
- Sắp xếp lại query parameters và cho rằng server luôn xem chúng tương đương.
- Bỏ dấu slash cuối hoặc lowercase path khi ứng dụng phân biệt.
- Bỏ query chỉ vì path giống nhau.

Với scheme/host, một số normalization an toàn được chuẩn URL quy định (ví dụ hostname không phân biệt chữ hoa/thường, default port). Nhưng cần dùng thư viện URI/URL chuẩn, không tự sáng tạo quy tắc làm đổi resource.

**Cycle key là cách quan sát, không phải một lý do để tự thay đổi URI request thật.**

## 7. Location và URI resolution trong phát hiện vòng lặp

**Location là URI reference**, không nhất thiết là absolute URL. Nếu chỉ so raw Location strings, client có thể không phát hiện ra hai reference khác nhau thực ra cùng trỏ một đích.

### 7.1. Raw Location khác nhau nhưng resolved URI giống nhau

Base request:

~~~text
https://example.com/docs/a
~~~

Các Location:

~~~text
Location: /docs/b
Location: b
Location: ./b
~~~

Đều có thể resolve tới:

~~~text
https://example.com/docs/b
~~~

Do đó, visited check nên diễn ra **sau khi parse + resolve Location** theo URI của request nhận response, thay vì so raw strings.

### 7.2. Dấu slash cuối có thể tạo loop

~~~text
GET /docs
  -> 301 Location: /docs/
GET /docs/
  -> 302 Location: /docs
GET /docs
  -> ...
~~~

Hai URL khác nhau chỉ ở dấu slash cuối. Nếu server hoặc proxy đều muốn canonicalize theo hướng riêng, chúng sẽ tạo vòng lặp.

### 7.3. Query có thể gây loop khó nhìn

~~~text
GET /reports?lang=vi
  -> 302 Location: /reports?lang=en
GET /reports?lang=en
  -> 302 Location: /reports?lang=vi
~~~

Nếu log chỉ ghi path **/reports** mà không có query, hai request sẽ trông giống nhau và nguyên nhân bị che giấu. Trong debug nên ghi **query đã được lọc bí mật**, hoặc ghi hash/phân loại tham số an toàn theo chính sách.

### 7.4. Query tăng mãi khiến visited-set thuần túy vô dụng

~~~text
/work?n=1 -> /work?n=2 -> /work?n=3 -> ...
~~~

Mỗi target URI đều mới. Chỉ có **max redirects**, total deadline hoặc logic nhận diện pattern mới dừng được. Không nên cố giải bài toán tổng quát bằng cách gộp bỏ toàn bộ query vì làm sai tính chính xác của URI.

### 7.5. Fragment không đi vào HTTP request target

User agent điều hướng:

~~~text
https://example.com/page#intro
~~~

Request HTTP/1.1 thực tế:

~~~http
GET /page HTTP/1.1
Host: example.com
~~~

**#intro** không được gửi trong request target. Nếu server trả 302 chỉ thay fragment:

~~~http
HTTP/1.1 302 Found
Location: /page#next
~~~

thì HTTP target URI của một request GET tiếp theo, nếu client thực sự gửi, vẫn là **/page**. Browser có thể xử lý fragment navigation trong document mà không gửi thêm request; hành vi cụ thể phụ thuộc điều hướng và cache.

**Đừng dựa vào các fragment khác nhau để nghĩ rằng nhiều HTTP redirects đã tiến triển**. Khi debug vòng lặp ở tầng mạng, so sánh target URI **không có fragment**, đồng thời ghi chú state của browser navigation nếu cần.

### 7.6. Kế thừa fragment trên redirect 3xx

Nếu user mở **https://example.com/old#section**, server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
~~~

User agent theo quy tắc HTTP 3xx có thể điều hướng đến **https://example.com/new#section** vì Location không chỉ định fragment. Nếu Location là **/new#overview**, nó dùng fragment mới; **/new#** có fragment rỗng tường minh.

Việc kế thừa fragment là một bước của client, không phải server đã nhìn thấy fragment. Với loop detection ở tầng HTTP, không nên coi fragment inherited như một endpoint server khác.

### 7.7. Network-path reference đổi hostname

~~~http
HTTP/1.1 302 Found
Location: //login.example.net/session
~~~

Nếu base dùng HTTPS, đích là **https://login.example.net/session**. Đây là thay authority, không phải path trên hostname cũ. Một loop có thể chạy xuyên qua nhiều domains và có hậu quả bảo mật/cookie riêng.

### 7.8. Mỗi hop dùng base URI của request hiện tại

~~~text
Request 1: https://example.com/old
Response 1: 301 Location: /a/

Request 2: https://example.com/a/
Response 2: 302 Location: next

Request 3: https://example.com/a/next
~~~

Location **next** được resolve theo **/a/** của request thứ hai, không theo **/old** ban đầu. Nếu log tính resolved target sai, cycle detection và kết luận root cause cũng sai.

### 7.9. URI không hợp lệ, thiếu Location hoặc scheme không cho phép

Nếu response 307 không có Location usable, client không thể đoán đích. Nếu Location trỏ tới scheme không được phép, client nên từ chối theo thay vì cố gửi request.

Không xây URL bằng phép nối **base + Location** hoặc decode percent escapes nhiều lần trước khi kiểm tra; hãy dùng parser chuẩn, rồi áp chính sách scheme/host/port.

## 8. Method và status thay đổi trạng thái redirect ra sao?

Không phải mọi hop đều giữ nguyên HTTP method. Nếu cycle detection chỉ lưu URI, nó có thể chặn sai một luồng hợp lệ; nếu chỉ so method, nó có thể bỏ qua các chuỗi luân phiên URL.

| Status | Ngữ nghĩa | Method của request theo redirect |
|---|---|---|
| **301 Moved Permanently** | URI mới mang tính lâu dài | Với POST, user agent **có thể** đổi sang GET |
| **302 Found** | URI tạm thời | Với POST, user agent **có thể** đổi sang GET |
| **303 See Other** | Xem tài nguyên khác để lấy phản hồi gián tiếp | Thường dùng GET (hoặc HEAD thích hợp) |
| **307 Temporary Redirect** | Tạm thời, giữ method | **Không được tự đổi method** |
| **308 Permanent Redirect** | Lâu dài, giữ method | **Không được tự đổi method** |

### 8.1. POST → 303 → GET có thể quay lại cùng URI

~~~text
POST /orders
  -> 303 Location: /orders
GET /orders
  -> 200 OK
~~~

URI **/orders** xuất hiện hai lần, nhưng method đã đổi từ POST sang GET. Đây là mẫu hoàn toàn có thể hợp lệ, vì POST tạo resource còn GET xem danh sách.

### 8.2. 301/302 có thể làm method thay đổi giữa chain

~~~text
POST /checkout
  -> 302 Location: /confirmation
GET /confirmation
  -> 302 Location: /login
GET /login
  -> 200 OK
~~~

Khi user agent chọn POST→GET sau 302, request state thay đổi. **Không được kết luận một POST chain phải tiếp tục POST ở mọi hop.**

### 8.3. 307/308 có thể khiến loop tốn nhiều body uploads

~~~text
PUT /upload-a (body 100 MB)
  -> 307 Location: /upload-b
PUT /upload-b (body 100 MB)
  -> 307 Location: /upload-a
~~~

Nếu body replayable, client có thể gửi cùng lượng dữ liệu nhiều lần. Trường hợp này cần **giới hạn redirects thấp**, hạn chế việc tự theo, timeout tổng và logic vận hành tránh redirect upload quá muộn.

**Giữ method không có nghĩa body luôn replay được**. Nếu client không thể tạo lại content, nó có thể dừng và trả lỗi thay vì tự đổi PUT thành GET.

### 8.4. Redirect không phải retry

~~~text
Redirect: nhận 3xx + Location, quyết định gửi request tới URI mới
Retry:    gửi lại do timeout, 429/503 theo policy hoặc lỗi truyền tải
~~~

Một retry có thể **bắt đầu lại chuỗi redirect**. Vì vậy cần ngân sách tổng đủ chặt, không đếm 307 như một retry rồi cho phép thêm redirects không giới hạn.

### 8.5. Idempotency khi xử lý loop của POST

Một loop 307/308 không bảo đảm request POST ban đầu chưa gây side effect. Nếu ứng dụng tự động retry hoặc replay, nguy cơ tạo hai giao dịch có thể xuất hiện khi trạng thái backend không rõ.

Đối với thao tác quan trọng như thanh toán hoặc tạo đơn, nên có **idempotency key/transaction guard nếu contract hỗ trợ**, đồng thời không để client gửi lại body vô hạn chỉ để đạt response 2xx.

## 9. Những nguyên nhân tạo redirect loop thường gặp

Một vòng lặp có thể bắt nguồn từ nhiều tầng cùng tác động lên URL: backend, framework, load balancer, reverse proxy, CDN, browser cache hoặc middleware xác thực.

### 9.1. Canonical hostname: www ↔ non-www

Một tầng muốn chuyển hostname sang bản có **www**:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://www.example.com/docs
~~~

Tầng khác lại muốn bỏ **www**:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/docs
~~~

Chuỗi:

~~~text
https://example.com/docs
    -> https://www.example.com/docs
    -> https://example.com/docs
    -> ...
~~~

**Cách sửa:** Chọn một hostname canonical, đảm bảo DNS/TLS/routing của cả hai host phù hợp, và cấu hình mọi tầng theo cùng chính sách. Kiểm tra raw Location của từng hop để xác định chính xác tầng phát response.

### 9.2. HTTP ↔ HTTPS sau TLS termination

Browser gọi:

~~~text
https://api.example.com/account
~~~

Gateway terminate TLS, gửi request HTTP nội bộ đến backend:

~~~text
http://account-service:8080/account
~~~

Backend thấy scheme **http**, trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/account
~~~

Browser gọi lại cùng public HTTPS URL; gateway lại chuyển HTTP nội bộ và backend lại trả 308.

~~~text
Browser HTTPS -> Gateway -> Backend HTTP
     ^                         |
     |                         | 308 to same public HTTPS
     +-------------------------+
~~~

**Nguyên nhân:** backend xác định nhầm **scheme của chặng upstream** là scheme public của client.

**Cách sửa:** Thống nhất tầng chịu trách nhiệm HTTP→HTTPS redirect; dùng **Forwarded/X-Forwarded-Proto** từ proxy **đáng tin** hoặc cấu hình public base URL, không tin headers do client bên ngoài tự gửi.

### 9.3. Trailing slash: /docs ↔ /docs/

~~~text
Gateway: /docs  -> 301 /docs/
App:     /docs/ -> 302 /docs
~~~

Hai tầng canonicalize path theo quy tắc ngược nhau. Cần chọn một dạng path và áp dụng nhất quán, hoặc phục vụ cả hai URI khi phù hợp contract.

**Không tự sửa bằng cách bỏ slash khi cycle detection**: điều đó có thể che dấu nguyên nhân và làm sai URI nếu endpoint có ý nghĩa khác nhau.

### 9.4. Prefix rewrite ở reverse proxy

Public:

~~~text
https://api.example.com/v1/orders
~~~

Upstream:

~~~text
http://orders-service:8080/orders
~~~

Backend trả **Location: /orders**, khiến client GET/POST tới **https://api.example.com/orders**. Gateway có thể chuyển về **/v1/orders**, backend lại redirect, tạo chuỗi loop.

**Cách sửa:** Xác định **public target URI** và prefix **/v1** trong Location, thay vì xây absolute/relative redirect từ path nội bộ.

### 9.5. Authentication: /private ↔ /login

~~~text
GET /private (chưa login)
  -> 302 /login
GET /login (middleware nghĩ phải có session)
  -> 302 /private
GET /private
  -> ...
~~~

Một login page cần được truy cập khi chưa xác thực. Nếu chính trang login cũng bị middleware bắt xác thực, sẽ sinh vòng lặp.

**Cách sửa:** Xác định public routes, auth guard và callback URL rõ ràng; kiểm tra Set-Cookie, cookie scope, session state và quyền ở từng request.

### 9.6. Cookie không được gửi sau redirect

Một server login thành công:

~~~http
HTTP/1.1 303 See Other
Location: https://account.example.net/dashboard
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Nếu cookie có phạm vi host không bao gồm **account.example.net**, request GET tới dashboard có thể vẫn bị coi là chưa đăng nhập, dẫn đến redirect ngược về login.

**Không dùng Location để tự chuyển credentials.** Kiểm tra Domain, Path, Secure, SameSite và origin của request mới theo cookie policy.

### 9.7. Ngôn ngữ và content negotiation

~~~text
GET /docs
  -> 302 /vi/docs
GET /vi/docs
  -> 302 /docs
~~~

Một middleware dựa vào **Accept-Language** chọn ngôn ngữ, tầng khác lại redirect mọi đường dẫn quốc tế hóa về URL gốc. Kết quả là loop.

**Cách sửa:** Có chính sách thống nhất cho URI locale, request headers, cookie tùy chọn người dùng và canonical routes. Nếu Location thay đổi theo Accept-Language, cần xem **Vary** và cache policy phù hợp.

### 9.8. CDN/proxy cache lưu 301/308 cũ

Trước đây:

~~~text
/old -> 301 /new
~~~

Sau migration, server mới lại cấu hình:

~~~text
/new -> 302 /old
~~~

Nếu CDN hoặc browser vẫn giữ **301 /old → /new**, một vòng lặp có thể tiếp tục dù origin đã đổi một trong các rules.

**Cách sửa:** Kiểm tra redirect response từ từng lớp, Cache-Control/Expires, freshness, CDN invalidation và client cache. Đừng kết luận lỗi chỉ nằm ở source code hiện tại.

### 9.9. Điều kiện URL bị chuẩn hóa không đồng nhất

~~~text
App A: /files/a%2Fb -> /files/a/b
App B: /files/a/b   -> /files/a%2Fb
~~~

Nếu hai tầng có quy tắc percent-encoding/decoding khác nhau, vòng lặp có thể hình thành hoặc path bị đổi nghĩa. Cần thống nhất URI parsing và routing, không decode nhiều lần một cách tùy tiện.

### 9.10. Chuyển origin giữa các vùng dữ liệu

~~~text
Region A: /resource -> 307 Region B
Region B: /resource -> 307 Region A
~~~

Các health checks, sticky routing, geo policies hoặc trạng thái replication mâu thuẫn có thể tạo loop giữa hai origins. Với POST có body, đây còn có thể tạo nhiều lần truyền dữ liệu lớn.

**Cách sửa:** Thống nhất nguồn sự thật về region owner, giới hạn hops và có fallback hợp lý; không cho mỗi vùng đẩy request ngược lại vùng còn lại vô hạn.

## 10. Thiết kế redirect-following client có giới hạn

Một redirect-following client cần kết hợp **đúng ngữ nghĩa HTTP** với **ngân sách tài nguyên và chính sách an toàn**. Dưới đây là trình tự tư duy, **không phải bản triển khai production** cho mọi HTTP method.

### 10.1. Trạng thái tối thiểu của một tác vụ

~~~text
currentRequest:
  targetUri
  method
  requestHeaders
  bodySource / replayPolicy

redirectsFollowed = 0
maxRedirects = N
visitedStates = set()
operationDeadline = ...
allowedOrigins / schemes / IPPolicy = ...
~~~

Trong đó **visitedStates** là một công cụ hỗ trợ, còn **maxRedirects và deadline** là giới hạn cứng.

### 10.2. Pseudocode theo từng bước

~~~text
function executeWithRedirects(initialRequest, maxRedirects):
    request = initialRequest
    followed = 0
    visited = emptySet()

    loop:
        checkTotalDeadline()
        checkTargetPolicy(request.uri)

        stateKey = safeCycleKey(request)
        if isStrongRepeatedState(stateKey, visited):
            stop("suspected redirect loop")
        add visited stateKey

        response = sendOneRequestWithoutAutoFollow(request)

        if not isFollowableRedirectStatus(response.status):
            return response

        if missingOrInvalid(response.Location):
            return response or failAccordingToPolicy()

        nextUri = resolve(response.requestTargetUri, response.Location)
        checkTargetPolicy(nextUri)

        if followed >= maxRedirects:
            stop("redirect limit exceeded")

        nextMethod = methodForStatus(
            request.method, response.status, clientPolicy
        )
        nextBody = bodyForRedirect(
            request.body, request.method, nextMethod, response.status
        )
        if bodyCannotBeReplayed(nextBody):
            stop("request body not replayable")

        nextHeaders = rebuildHeadersFor(
            nextUri, nextMethod, nextBody, credentialPolicy
        )

        request = newRequest(nextUri, nextMethod, nextHeaders, nextBody)
        followed += 1
~~~

Các hàm trong pseudocode là **khái niệm**, không phải thư viện có sẵn. Muốn triển khai production cần xem RFC 9110, ngữ nghĩa credentials, URI resolution, proxy/DNS và hành vi body publishers thực tế.

### 10.3. Vì sao kiểm tra target policy ở mọi hop?

Một request ban đầu có thể an toàn:

~~~text
https://public.example.net/start
~~~

nhưng response Location có thể đổi sang:

~~~text
http://internal-service.local/admin
~~~

Nếu chỉ kiểm tra URL đầu, client có thể truy cập mạng nội bộ trái policy. Vì thế **mỗi hop** cần được kiểm tra trước khi gửi request.

### 10.4. Vì sao không xây request tiếp theo bằng cách copy request cũ?

Các yếu tố phải được quyết định lại:

- **Method:** 301/302 có tương thích lịch sử POST→GET; 303 dùng retrieval; 307/308 giữ method.
- **Body:** không phát lại POST body cũ trên GET nếu method được chuyển sang GET; với 307/308 cần nguồn body replayable.
- **Host/authority:** phải là origin của URI mới.
- **Authorization/Cookie:** phải theo credential scope và policy.
- **Content-specific headers:** phải khớp body được gửi thật.
- **Connection/framing:** HTTP/1.1, HTTP/2, HTTP/3 có cơ chế truyền khác nhau.

### 10.5. Chọn cycle key theo loại ứng dụng

Với một **GET-only crawler** đơn giản:

~~~text
key = (GET, normalizedResolvedTargetUriWithoutFragment)
~~~

có thể đủ để nhận ra nhiều chu trình.

Với **client có session**, một repeated URI có thể trả nội dung khác sau **Set-Cookie**, nên dùng cycle key thận trọng và vẫn phải có hop cap.

Với **POST/PUT**, nên ưu tiên chặn việc replay nguy hiểm: không theo nếu origin ngoài allowlist, request body không replayable hoặc trạng thái nghiệp vụ không cho phép.

### 10.6. Không tự coi redirect chain là một transaction

Nếu client theo 307 từ POST **/create** sang POST **/new-create**, nó không tự biết endpoint cũ đã commit dữ liệu chưa. Việc chặn loop và giới hạn hops chỉ giúp giảm số request; **không thay thế server-side idempotency/transaction logic**.

## 11. Bảo mật và giới hạn redirect

### 11.1. Redirect như một nguồn SSRF

Một backend truy cập URL do user cung cấp:

~~~text
GET https://news.example.net/feed
  -> 302 Location: http://127.0.0.1:8080/admin
~~~

Nếu tự theo Location và backend có quyền truy cập loopback, một attacker có thể dùng redirect để vượt kiểm tra URL ban đầu.

Phòng tránh cần:

1. Chỉ cho phép các **scheme, host, port** theo use case.
2. Kiểm tra **mọi URI sau resolution**, trước khi tạo request mới.
3. Kiểm tra địa chỉ IP đích thực sự được kết nối theo policy, kể cả thay đổi DNS.
4. Cấm private, loopback, link-local hoặc metadata endpoints nếu không thuộc phạm vi được phép.
5. Áp **hop cap, deadlines, response size limit**.
6. Không sao chép credentials hoặc request body bí mật sang origin chưa được cho phép.

**Hop limit là một hàng rào giảm thiểu, không phải một biện pháp chống SSRF đầy đủ**: chỉ một redirect sang URI cấm cũng đủ gây sự cố.

### 11.2. Redirect cross-origin và rò rỉ Authorization

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: https://untrusted.example.net/private
~~~

Không được tự động copy **Authorization: Bearer ...** sang host mới. Browser/các HTTP client có policies khác nhau; khi tự viết redirect engine, phải chủ động bảo vệ credentials.

Nếu 307/308 yêu cầu giữ POST body nhạy cảm, cần kiểm tra thêm **dữ liệu có được phép gửi tới origin đích không**. Giữ method không đồng nghĩa cho phép gửi nội dung tới bất kỳ nơi nào.

### 11.3. Scheme downgrade HTTPS → HTTP

~~~text
https://api.example.com/a
  -> 301 Location: http://api.example.com/b
~~~

Hop mới có thể không được bảo vệ bởi TLS. Browser và HTTP clients có thể từ chối hoặc xử lý theo chính sách/HSTS. Không để client tự động downgrade khi tải dữ liệu nhạy cảm.

**Redirect limit không thay thế quy tắc không downgrade**: ngay hop đầu đã có thể là nguy cơ.

### 11.4. Network-path reference và userinfo

Hai kiểu dễ làm sai host check:

~~~text
Location: //evil.example.net/path
Location: https://trusted.example@evil.example.net/path
~~~

Với base HTTPS, reference đầu dẫn tới **evil.example.net**; URI thứ hai có **userinfo** ở trước **@**, host thực cũng là **evil.example.net**.

Đừng kiểm tra bằng **startsWith("https://trusted.example")** hoặc chỉ chặn Location bắt đầu bằng **http://**. Hãy parse/resolve rồi so host/scheme/port thực.

### 11.5. Redirect loops có thể gây DoS ở tầng ứng dụng

Một URL luôn tạo redirect mới:

~~~text
/n?step=1 -> /n?step=2 -> /n?step=3 -> ...
~~~

có thể làm một crawler hoặc backend fetcher tiêu tốn tài nguyên nếu không giới hạn. Cần đặt cap và timeout ngay cả với domain allowlisted.

Đối với một server public, cũng nên tránh tạo Location từ tham số đầu vào không được kiểm soát để làm client lặp lại vô hạn hoặc đi tới host ngoài.

### 11.6. Không log bí mật để chẩn đoán loop

Khi debug, người ta thường bật verbose logging. Raw URL/query, Authorization, Cookie hoặc request body có thể chứa token, session hay dữ liệu cá nhân.

Thay vì ghi toàn bộ:

~~~text
https://example.com/reset?token=super-secret
~~~

nên ghi thông tin phù hợp:

~~~text
host = example.com
path = /reset
queryKeys = [token]
tokenValue = [REDACTED]
~~~

Nếu cần xác định hai URI khác nhau hay không, có thể dùng **hash có chính sách phù hợp** hoặc logging trong môi trường kiểm soát; không mặc định ghi full URL vào hệ thống telemetry chung.

## 12. Cache và redirect loop

### 12.1. Một cached redirect vẫn là một hop

Giả sử browser đã cache response:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Cache-Control: max-age=3600
~~~

cho **/old**. Nếu truy cập **/old** và cache sử dụng response này, client vẫn xử lý redirect tới **/new**, dù không thấy một request mạng mới tới origin **/old**.

Khi đếm và debug redirects, cần phân biệt **logic redirect được theo** với **số network requests thực sự tới origin**. DevTools, CDN logs và application logs có thể hiển thị những góc nhìn khác nhau.

### 12.2. Cache có thể duy trì một rule cũ gây loop

~~~text
Client cache: /old -> 301 /new
Origin mới:  /new -> 302 /old
~~~

Client theo cả hai và lặp lại, dù origin hiện tại không còn phát 301 của **/old** nữa.

**Cách điều tra:** Thử phân biệt browser cache/CDN/proxy cache; kiểm tra response headers, Age, Cache-Control và response tại origin khi có quyền. Không chỉ sửa route mới rồi mặc định mọi client lập tức nhận.

### 12.3. 301/308 có thể được cache khác với 302/307

**301** và **308** là các redirect mang tính permanent, có thể được cache theo quy tắc HTTP, gồm khả năng heuristic freshness trong các điều kiện thích hợp.

**302** và **307** mang tính temporary nhưng **cũng có thể cache** nếu metadata freshness và các điều kiện HTTP cho phép. Không suy “temporary không cache bao giờ”, hoặc “permanent cache vô hạn”.

Nếu Location phụ thuộc người dùng/locale, cần thiết kế cache policy, **Vary** và cache key đúng contract để tránh trả redirect của người này cho người khác.

### 12.4. Cache redirect khác cache response cuối

~~~text
GET /old -> 301 /new      [response A]
GET /new -> 200 body      [response B]
~~~

Response A và B có target URI và metadata cache riêng. Việc cache A không tự nghĩa đã có B trong cache. Khi B lại trả redirect, chuỗi có thể kéo dài ngoài dự kiến.

## 13. Dùng curl để quan sát redirects và vòng lặp

**curl** cho phép nhìn từng response **3xx**, header **Location**, request target mới và giới hạn số lần theo redirect.

Trong các lệnh sau, **localhost:8080** là địa chỉ của **test server bạn tự chạy** (mẫu Spring ở phần tiếp theo), không phải endpoint mặc định tồn tại sẵn.

### 13.1. Xem response đầu, chưa theo redirect

~~~bash
curl -i -v 'http://localhost:8080/demo/a'
~~~

Nếu server trả 302:

~~~http
HTTP/1.1 302 Found
Location: /demo/b
~~~

Lệnh này giúp nhìn **raw Location** từ hop đầu. Nếu chưa bật tự theo, curl không tiếp tục tự tạo request đến **/demo/b**.

### 13.2. Theo redirect có giới hạn

~~~bash
curl -L -v \
  --max-redirs 4 \
  --max-time 10 \
  --connect-timeout 3 \
  'http://localhost:8080/demo/a'
~~~

| Tùy chọn | Tác dụng |
|---|---|
| **-L / --location** | Cho curl theo HTTP redirects theo policy của nó |
| **-v / --verbose** | In thông tin request, response, Location và kết nối |
| **--max-redirs 4** | Giới hạn số redirects được theo |
| **--max-time 10** | Đặt giới hạn thời gian tối đa cho transfer theo cách curl áp dụng |
| **--connect-timeout 3** | Giới hạn thời gian cho bước kết nối |
| **-i** | In response headers kèm output body |

Nếu server cấu hình **/demo/a ↔ /demo/b**, curl có thể báo vượt giới hạn redirects sau một số hops. Không cần để curl chạy lâu mới có bằng chứng.

### 13.3. Xem redirect count và URL cuối

~~~bash
curl -L -sS \
  --max-redirs 4 \
  --max-time 10 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} url=%{url_effective} status=%{http_code}\n' \
  'http://localhost:8080/demo/a'
~~~

Biến **num_redirects** cho biết số lần redirect curl thực hiện; **url_effective** là URL hiệu lực ở điểm dừng; **http_code** là mã HTTP response liên quan kết quả gần nhất. Nếu curl dừng vì vượt giới hạn, **đừng coi thông tin status cuối là bằng chứng tác vụ thành công**: phải xét exit code/error message.

Trong Bash, **-o /dev/null** bỏ phần body khỏi output. Trên Windows, có thể dùng **-o NUL** khi gọi curl.exe; cú pháp xuống dòng khác giữa các shells.

### 13.4. Kiểm thử chuỗi có URI khác nhau mãi

~~~bash
curl -L -v \
  --max-redirs 5 \
  'http://localhost:8080/demo/step/1'
~~~

Với server demo trả:

~~~text
/demo/step/1 -> /demo/step/2
/demo/step/2 -> /demo/step/3
...
~~~

visited set chỉ so URL sẽ không bắt được hai URI giống nhau, nhưng **--max-redirs 5** vẫn dừng. Đây là phép thử trực tiếp giá trị của hop cap.

### 13.5. Curl với HEAD có thể cho chain khác GET

~~~bash
curl -I 'http://localhost:8080/demo/a'
~~~

**-I** thường gửi **HEAD**. Server/framework có thể xử lý HEAD khác GET, nên không dùng nó làm bằng chứng duy nhất rằng GET có hay không có loop.

Tương tự, với POST/PUT và redirect 307/308, phải kiểm tra method/body thật của từng hop. **Không ép -X POST tùy tiện** rồi suy rằng behavior redirect mặc định của curl giống một browser.

### 13.6. Curl qua nhiều origin

Nếu Location đổi hostname, curl có thể thiết lập kết nối mới. Khi debug, quan sát:

- URL và status của từng hop.
- Authority/Host đích.
- Thay đổi scheme HTTP/HTTPS.
- TLS certificate và DNS của host mới.
- Chính sách credentials khi cross-origin.

**Không bật các chế độ chuyển credentials tới các host khác chỉ để vượt lỗi redirect.** Verbose logs cũng có thể ghi Authorization/Cookie; cần lọc dữ liệu bí mật trước khi chia sẻ.

### 13.7. Vì sao cùng lệnh vẫn có thể ra kết quả khác?

Lỗi vòng lặp đôi khi phụ thuộc Cookie, User-Agent, Accept-Language, header Origin, proxy cache hoặc thời điểm server deploy. Vì thế một request **curl** không có session chưa chắc tái hiện được lỗi trong browser đã đăng nhập.

Để so sánh, tạo một ma trận test với headers/cookies được bảo vệ và các target URIs cụ thể; không copy nguyên token từ browser vào log công khai.

## 14. Spring MVC: server demo tạo loop có kiểm soát

Để quan sát redirect limit, ta tạo một server Spring Boot 3 / Spring MVC trên **localhost:8080** với:

1. **/demo/a → /demo/b → /demo/a**: vòng lặp hai URI.
2. **/demo/self → /demo/self**: self-redirect.
3. **/demo/step/{n} → /demo/step/{n+1}**: URI khác nhau mỗi hop.
4. **/demo/ok**: endpoint trả 200 để đối chiếu luồng kết thúc.

### 14.1. Controller mẫu

~~~java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RedirectLoopDemoController {

    @GetMapping("/demo/a")
    public ResponseEntity<Void> a() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/b"))
            .build();
    }

    @GetMapping("/demo/b")
    public ResponseEntity<Void> b() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/a"))
            .build();
    }

    @GetMapping("/demo/self")
    public ResponseEntity<Void> self() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/self"))
            .build();
    }

    @GetMapping("/demo/step/{n}")
    public ResponseEntity<Void> step(@PathVariable long n) {
        if (n >= 1000) {
            return ResponseEntity.ok().build();
        }
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/step/" + (n + 1)))
            .build();
    }

    @GetMapping("/demo/ok")
    public ResponseEntity<String> ok() {
        return ResponseEntity.ok("finished");
    }
}
~~~

**Chỉ dùng ví dụ trên trong môi trường phát triển hoặc kiểm thử.** Nó cố ý tạo vòng lặp HTTP; không expose ra Internet mà không có giới hạn/rate limiting hoặc dùng như routing production.

### 14.2. Kỳ vọng khi chạy curl

| URL bắt đầu | Response đầu | Kết quả khi curl -L với giới hạn nhỏ |
|---|---|---|
| **/demo/a** | 302 tới /demo/b | Dừng vì loop/limit theo policy client |
| **/demo/b** | 302 tới /demo/a | Dừng vì loop/limit |
| **/demo/self** | 302 tới chính nó | Dừng vì cycle/limit |
| **/demo/step/1** | 302 tới /demo/step/2 | Dừng theo hop cap nếu chưa đến step 1000 |
| **/demo/ok** | 200 OK | Không cần theo redirect |

**Đây là kết quả dự kiến**, không phải output từ các lệnh đã chạy. Các thư viện có thể phát hiện loop sớm hoặc chỉ dừng khi đủ budget.

### 14.3. Test loop do framework route, không phải do curl

Nếu curl báo *too many redirects* khi truy cập **/demo/a**, nguyên nhân xuất phát từ hai handlers trong server đang tự dẫn tới nhau. Tăng **--max-redirs** chỉ gửi thêm requests, **không khắc phục logic route**.

Để sửa:

~~~text
/demo/a -> 302 /demo/b
/demo/b -> 200 OK
~~~

thì **/demo/b** phải trả representation/kết quả thay vì redirect ngược lại **/demo/a**.

### 14.4. Bài học về vận hành từ demo

Một server có thể tạo chuỗi redirects vô hạn chỉ bằng các response HTTP hợp lệ về cú pháp. **Client-side limit bảo vệ client**, còn **server-side root cause** cần sửa trong routing/application logic. Hai việc không thay thế nhau.

## 15. Java HttpClient: quan sát chain và giới hạn

**java.net.http.HttpClient** (Java 11 trở lên) có các chế độ redirect khác nhau, giúp kiểm soát việc user agent có tự theo Location hay không.

| Chế độ | Ý nghĩa |
|---|---|
| **HttpClient.Redirect.NEVER** | Không tự theo redirect |
| **HttpClient.Redirect.NORMAL** | Theo redirects theo policy Java HttpClient, nhưng không theo HTTPS → HTTP |
| **HttpClient.Redirect.ALWAYS** | Policy rộng hơn, vẫn chịu các giới hạn/protocol và kiểm tra của thư viện |

Các chế độ này **không phải tham số trực tiếp đặt một số max redirects tùy ý** trên mọi phiên bản Java. Nếu cần ngân sách riêng theo ứng dụng, có thể xử lý thủ công từng response với **Redirect.NEVER** hoặc dùng một wrapper/thư viện có cơ chế cấu hình phù hợp.

### 15.1. Nhận response đầu tiên để thấy Location

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/a")
            )
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("URI: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = response.uri().resolve(location);
                System.out.println("Raw Location: " + location);
                System.out.println("Resolved Location: " + next);
            });
    }
}
~~~

Nếu demo server trả **302 Location: /demo/b**, code trên chỉ quan sát response đầu; nó **không gửi GET /demo/b** vì đã cấu hình **Redirect.NEVER**.

### 15.2. Bật auto-follow, xem previousResponse()

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class AutoFollowDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/ok")
            )
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Final URI: " + response.uri());
        System.out.println("Final status: " + response.statusCode());

        HttpResponse<Void> step = response;
        while (step.previousResponse().isPresent()) {
            step = step.previousResponse().orElseThrow();
            System.out.println(
                "Previous URI/status: " +
                step.uri() + " / " + step.statusCode()
            );
        }
    }
}
~~~

Với **/demo/ok**, response dự kiến là 200 không có redirect, nên **previousResponse()** rỗng. Nếu thay URI thành một route có chuỗi redirects hữu hạn và client theo thành công, **previousResponse()** giúp xem các responses trước. Với demo loop, thư viện có thể **báo lỗi vì vượt giới hạn**, nên không được suy rằng luôn có response cuối để truy vết.

### 15.3. Manual GET-only client có hop cap và visited set

Đoạn Java tiếp theo minh họa một công cụ **chỉ để kiểm tra các GET redirects trong demo local**. Nó cố ý **không** hỗ trợ POST, body replay, cookies, cross-origin, redirects ra Internet hoặc mọi URI syntax corner case. Mục đích là làm rõ việc dừng trước khi gửi hop tiếp theo.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;

public class BoundedLocalGetRedirects {
    private static final int MAX_REDIRECTS = 4;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        URI current = URI.create("http://localhost:8080/demo/a");
        Set<String> visited = new HashSet<>();
        int followed = 0;

        while (true) {
            URI target = withoutFragment(current);
            checkLocalOrigin(target);

            String key = "GET " + target.toASCIIString();
            if (!visited.add(key)) {
                System.out.println("Cycle suspected: " + target);
                break;
            }

            HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

            HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding()
            );

            int status = response.statusCode();
            System.out.println(
                "GET " + target + " -> HTTP " + status
            );

            if (!isRedirect(status)) {
                System.out.println("Stop: not a followed redirect");
                break;
            }

            String location = response.headers()
                .firstValue("Location").orElse(null);
            if (location == null) {
                System.out.println("Stop: missing Location");
                break;
            }

            URI next = withoutFragment(
                target.resolve(URI.create(location))
            );
            checkLocalOrigin(next);

            String nextKey = "GET " + next.toASCIIString();
            if (visited.contains(nextKey)) {
                System.out.println("Stop: next URI repeats " + next);
                break;
            }

            if (followed >= MAX_REDIRECTS) {
                System.out.println("Stop: redirect limit reached");
                break;
            }

            followed++;
            current = next;
        }

        System.out.println("Redirects followed: " + followed);
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 ||
               status == 303 || status == 307 || status == 308;
    }

    private static URI withoutFragment(URI uri) {
        String value = uri.toASCIIString();
        int index = value.indexOf('#');
        return URI.create(index < 0 ? value : value.substring(0, index));
    }

    private static void checkLocalOrigin(URI uri) {
        if (!"http".equalsIgnoreCase(uri.getScheme()) ||
            !"localhost".equalsIgnoreCase(uri.getHost()) ||
            uri.getPort() != 8080) {
            throw new IllegalArgumentException(
                "Only http://localhost:8080 is allowed: " + uri
            );
        }
    }
}
~~~

**Tính chất của demo:**

- Chỉ gửi **GET**, nên không phải quyết định POST→GET hay phát lại request body.
- Không tự theo redirect ở HttpClient; **mỗi lần gửi request do code quyết định**.
- Chỉ cho phép origin **http://localhost:8080** nhằm tránh vô tình gửi request đến host khác trong lúc thử.
- Đọc status, Location và resolve target URI; nếu gặp URI/method đã xử lý, dừng với thông báo cycle.
- Nếu có chuỗi URI khác nhau dài, sẽ dừng trước hop vượt **MAX_REDIRECTS**.
- Đây là công cụ giáo dục, **không phải redirect handler production**: chưa xét đầy đủ cookie-changing states, origin policies, DNS rebinding, URI corner cases, redirects có fragment navigation hoặc retries của thư viện.

### 15.4. Test cycle A ↔ B

Nếu chạy từ **/demo/a**, vòng:

~~~text
GET /demo/a -> 302 Location: /demo/b
GET /demo/b -> 302 Location: /demo/a
~~~

Khi code chuẩn bị theo Location của response từ **/demo/b** để gửi GET **/demo/a** lần nữa, visited set phát hiện key đã gặp và dừng **trước khi theo hop lặp**. Trong demo này, code thực sự đã theo **1 redirect** từ **/demo/a** sang **/demo/b**, không gửi request thứ ba.

### 15.5. Test chuỗi URI tăng dần

Đổi URI khởi tạo thành:

~~~java
URI current = URI.create(
    "http://localhost:8080/demo/step/1"
);
~~~

Mỗi URI khác nhau; visited set không tìm được key lặp, nhưng code dừng theo **MAX_REDIRECTS** khi chuẩn bị bước tiếp theo vượt giới hạn.

### 15.6. Không mang nguyên mẫu GET-only sang POST production

Nếu thay **.GET()** bằng **.POST()** mà không xây lại method/body/header/credential policy, bạn có thể làm sai HTTP semantics, mất dữ liệu hoặc gây thao tác trùng. Một production client phải có hợp đồng rõ ràng cho 301/302/303/307/308 và xử lý body replay an toàn.

## 16. Chẩn đoán redirect loop từ một HTTP trace

Khi người dùng nói “trang bị redirect mãi”, hãy bắt đầu từ **sự kiện cụ thể trong HTTP trace**, không bắt đầu bằng việc tăng giới hạn redirects.

### 16.1. Bảng log nên có gì?

| Trường | Mục đích |
|---|---|
| **requestId/correlationId** | Liên kết các request cùng một flow khi thích hợp |
| **hopIndex** | Xác định thứ tự request trong chain |
| **requestMethod** | Phát hiện POST→GET hoặc 307/308 giữ method |
| **targetUri** | URL của request thực được gửi, không phải raw Location |
| **status** | 301, 302, 303, 307, 308 hoặc response kết thúc |
| **locationRaw** | Giá trị Location trước URI resolution |
| **locationResolved** | URI sau resolution theo target URI hiện tại |
| **origin** | Nhận ra thay scheme/host/port |
| **cacheStatus / cacheHeaders** | Phân biệt redirect từ cache và origin |
| **proxy/upstream identity** | Tìm tầng thực sự phát response 3xx |
| **elapsed / deadline remaining** | Phát hiện độ trễ và thời gian còn lại |
| **bodyReplayState** | Quan trọng với POST/PUT/PATCH qua 307/308 |

**Không ghi raw credentials hoặc full query chứa token**. Với body, có thể log số byte/digest theo chính sách, thay vì lưu nội dung nhạy cảm.

### 16.2. Trace: vòng lặp hostname

~~~text
Hop 1
  GET https://example.com/docs
  301 Location: https://www.example.com/docs

Hop 2
  GET https://www.example.com/docs
  301 Location: https://example.com/docs

Hop 3
  Sắp GET https://example.com/docs
  Cycle detected
~~~

**Chẩn đoán:** Hai tầng có canonical hostname policy trái ngược. Kiểm tra web server config, CDN page rules, reverse proxy redirects và hostname canonical của ứng dụng.

### 16.3. Trace: lặp do query tăng liên tục

~~~text
Hop 1: GET /next?i=1 -> 302 /next?i=2
Hop 2: GET /next?i=2 -> 302 /next?i=3
Hop 3: GET /next?i=3 -> 302 /next?i=4
Hop 4: GET /next?i=4 -> 302 /next?i=5
...
~~~

**Chẩn đoán:** Không có URL trùng nhưng server tiếp tục tạo Location mới. Cần hop limit; tại backend kiểm tra điều kiện kết thúc, logic pagination, cursor hoặc mã routing tạo **i+1**.

### 16.4. Trace: sai scheme qua load balancer

~~~text
Hop 1: GET https://app.example.com/
       -> 308 Location: https://app.example.com/
Hop 2: Sắp GET https://app.example.com/ (trùng URI)
~~~

**Chẩn đoán:** Self-redirect ở public URL; có thể backend thấy upstream HTTP và luôn ép HTTPS, còn gateway đã terminate TLS. Kiểm tra forwarded proto từ nguồn tin cậy, không tiếp tục tăng redirect limit.

### 16.5. Trace: login session thật sự thay đổi

~~~text
Hop 1: GET /dashboard [unauthenticated]
       -> 302 /login
Hop 2: GET /login
       -> Set-Cookie: session=...
       -> 302 /dashboard
Hop 3: GET /dashboard [new authenticated session]
       -> 200
~~~

**Chẩn đoán:** URL trùng nhưng state có thể đã thay đổi hợp lệ. Nếu bộ phát hiện cycle chỉ so URL và dừng trước hop 3, nó có thể gây false positive. Ngược lại, nếu cookie/session không thực sự thay đổi, flow có thể lặp vô hạn.

### 16.6. Trace: POST→GET không phải vòng lặp

~~~text
POST /submit
  -> 303 Location: /submit
GET /submit
  -> 200
~~~

**Chẩn đoán:** Cùng URL, method khác; đây có thể là PRG hợp lệ. Không đặt rule “nếu URL xuất hiện lại thì lỗi” mà không quan sát method.

### 16.7. Trace: 307 và body lớn

~~~text
POST /upload-a (body 500 MB)
  -> 307 /upload-b
POST /upload-b (body 500 MB)
  -> 307 /upload-a
~~~

**Chẩn đoán:** Loop giữa hai upload endpoints. Cần chặn replay ngay khi target sắp lặp; tốt hơn điều chỉnh proxy routing hoặc cấp upload URL trước khi truyền dữ liệu lớn.

### 16.8. Bảng triệu chứng và hướng điều tra

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| Browser báo *too many redirects* | URL/status/Location của từng hop trong network trace |
| Curl dừng vì max redirects | Raw Location, resolved URI và số hops thực |
| Chỉ xảy ra sau login | Session cookie, SameSite/Domain/Path, auth guard |
| Chỉ xảy ra trên HTTPS | TLS termination, Forwarded/X-Forwarded-Proto, HSTS |
| Chỉ xảy ra trên một hostname | www/non-www, CDN rules và TLS/DNS |
| Chỉ xảy ra với slash cuối | /path ↔ /path/, framework route matching |
| Chỉ xảy ra ở một locale | Accept-Language, locale cookie và URL canonicalization |
| Chỉ xảy ra ở một khu vực | Geo routing, region owner, health/failover policy |
| Sau khi deploy vẫn loop | Cached 301/308 ở browser/CDN/proxy |
| Tăng limit chỉ làm chậm hơn | Server vẫn đang tạo cyclic/không kết thúc redirect |
| POST thành GET rồi 405 | Status 301/302/303 và policy method conversion |
| Upload gửi lại nhiều lần | Chuỗi 307/308 và body replay |
| CORS sau redirect | Origin mới, Fetch policy và preflight |
| Lỗi DNS/TLS ở hop mới | Host/scheme/port target sau resolution |
| Truy cập host lạ | Open redirect, SSRF và allowlist origin |

## 17. Checklist triển khai an toàn cho một HTTP client

### 17.1. Giới hạn ngân sách

- Đặt **max redirects** cho một tác vụ.
- Đặt **total deadline** và connect/read timeouts thích hợp.
- Nếu có retries, tính cả tổng số requests phát sinh.
- Giới hạn kích thước response/headers/body theo use case.
- Đừng reset redirect count ở mỗi hop.

### 17.2. URI và method

- Chỉ theo các status được xác định rõ như **301/302/303/307/308**; không tự theo 304.
- Resolve Location theo **request target URI của hop hiện tại**.
- Không xây URI bằng phép nối chuỗi hoặc normalize quá mức.
- Xem **method**, kể cả POST→303→GET hợp lệ.
- Kiểm tra body replay trước khi theo 307/308.
- Không tự gửi GET thay POST/PUT/PATCH chỉ để tránh khó khăn với body.

### 17.3. An toàn và vòng lặp

- Phát hiện self-redirect và các cycles rõ ràng.
- Chỉ xem repeated URL là một tín hiệu nếu session/method khác nhau.
- Giữ **hop cap** cho các chuỗi URLs luôn mới.
- Kiểm tra scheme, origin, port và địa chỉ kết nối **ở từng hop**.
- Không chuyển Authorization, Cookie hoặc body bí mật sang origin ngoài policy.
- Chặn HTTPS→HTTP downgrade nếu policy yêu cầu.
- Không tự follow URL người dùng cung cấp nếu chưa có SSRF protection.

### 17.4. Vận hành

- Ghi trace có **hopIndex, status, raw/resolved Location, method, thời gian**.
- Loại bỏ dữ liệu bí mật trong log.
- Phân biệt browser cache/CDN/proxy cache và origin.
- Kiểm tra canonical hostname/path/scheme giữa các tầng.
- Tạo test cases cho loop A↔B, self, query tăng dần và auth state thay đổi.
- Sửa root cause ở server; client cap chỉ là hàng rào an toàn.

## 18. Bài tập thực hành có đáp án

Các bài dưới đây tập trung vào **tính đúng đắn của số hop, URI resolution, phát hiện vòng lặp và chính sách an toàn**. URL trong đề là minh họa; khi đề không nói khác, giả sử client chọn theo redirect và request không bị policy chặn trước khi đến giới hạn.

### Bài 1 — Đếm số redirects

Chuỗi:

~~~text
GET /a -> 301 /b
GET /b -> 302 /c
GET /c -> 200
~~~

Có bao nhiêu HTTP requests và bao nhiêu redirects đã theo?

**Đáp án:** **3 requests**, **2 redirects đã theo**. Response 200 cuối không tính là redirect.

### Bài 2 — Giới hạn bằng 1

Với chuỗi ở Bài 1 và **maxRedirects=1**, client có thể gửi GET **/c** không?

**Đáp án:** **Không**, theo semantics ngân sách được dùng trong bài. Nó đã theo một redirect **/a → /b**; nếu nhận thêm 302 ở **/b**, bước sang **/c** sẽ vượt giới hạn.

### Bài 3 — Giới hạn bằng 2

Với cùng chuỗi **/a → /b → /c (200)** và maxRedirects=2, kết quả?

**Đáp án:** Có thể theo hai redirects và nhận **200** ở **/c**, miễn không bị timeout hoặc policy khác chặn.

### Bài 4 — Response 3xx cuối có tính đã theo không?

Client có maxRedirects=2, đã theo A→B và B→C; tại C nhận 302 Location D rồi dừng. Có thể nói nó đã theo 3 redirects không?

**Đáp án:** **Không.** Nó đã **nhận 3 response redirect** nhưng chỉ **theo 2 redirects**. Nó chưa gửi request đến D.

### Bài 5 — Self-redirect

GET **https://example.com/a** nhận 301 Location **/a**. Đây là loại vòng lặp gì?

**Đáp án:** **Self-redirect**, target URI giải ra trùng request trước. Với cùng method/state, client có thể dừng ngay trước request tiếp theo.

### Bài 6 — Loop hai đỉnh

~~~text
/login -> 302 /account
/account -> 302 /login
~~~

Nếu không thay đổi auth/session state, đây là gì?

**Đáp án:** **Redirect cycle hai đỉnh**. Sửa auth/routing guard hoặc policy URL; không chỉ tăng giới hạn số hops.

### Bài 7 — URI luôn khác nhau

~~~text
/next?n=1 -> /next?n=2 -> /next?n=3 -> ...
~~~

Tại sao visited set chỉ lưu URL không đủ?

**Đáp án:** Không có URL nào lặp đúng bằng nhau. Cần **hop cap** hoặc deadline; có thể bổ sung nhận diện pattern nhưng không thay thế ngân sách cứng.

### Bài 8 — POST → 303 → GET cùng URL

~~~text
POST /action -> 303 Location: /action
GET /action -> 200
~~~

Có phải cứ URI lặp là loop không?

**Đáp án:** **Không.** Method đã đổi từ POST sang GET; có thể là một Post/Redirect/Get hợp lệ. Cycle detector cần xét method và state.

### Bài 9 — Cookie state thay đổi

GET **/dashboard** chưa login nhận 302 tới **/login**. Login trả Set-Cookie rồi 302 về **/dashboard**, lần này thành 200. Vì sao chỉ so URI có thể báo false positive?

**Đáp án:** Request tới cùng URI/method nhưng **session state đã thay đổi**, nên server xử lý khác. Chỉ so URL không phản ánh trạng thái đủ để kết luận.

### Bài 10 — Không log cookie để làm cycle key

Vì sao không nên ghi toàn bộ cookie/session token vào log để phân biệt hai lần GET **/dashboard**?

**Đáp án:** Có nguy cơ rò rỉ credentials và dữ liệu cá nhân. Nên dùng tín hiệu trạng thái được bảo vệ/ẩn danh phù hợp và vẫn dựa trên hop cap.

### Bài 11 — Dấu slash cuối

~~~text
GET /docs -> 301 /docs/
GET /docs/ -> 302 /docs
~~~

Đâu là root cause?

**Đáp án:** Hai quy tắc canonicalize dấu slash cuối **mâu thuẫn**. Phải thống nhất routing ở proxy/app; tăng redirect limit không sửa loop.

### Bài 12 — Raw Location khác nhưng cùng URI

Base URI **https://example.com/docs/a**. So sánh Location **/docs/b**, **b**, **./b**.

**Đáp án:** Cả ba resolve tới **https://example.com/docs/b** trong trường hợp này. Nên so **resolved URI**, không chỉ raw Location strings.

### Bài 13 — Query-only reference

Base **https://example.com/search?q=java&page=1**, Location **?page=2**. Đích?

**Đáp án:** **https://example.com/search?page=2**. Query mới thay toàn bộ query cũ; không tự giữ **q=java**.

### Bài 14 — Fragment-only loop

Server trả 302 Location **/page#next** cho GET **/page**. Có chắc mỗi fragment khác nhau tạo HTTP target mới?

**Đáp án:** **Không.** Fragment không nằm trong HTTP request target. Browser có thể xử lý fragment navigation phía client; nếu có GET tiếp theo ở tầng mạng, target vẫn là **/page**.

### Bài 15 — Network-path reference

Base **https://api.example.com/a**, Location **//login.example.net/b**. URL đích?

**Đáp án:** **https://login.example.net/b**. Scheme được kế thừa, authority/host thay đổi; cycle có thể qua nhiều origins.

### Bài 16 — WWW qua lại

Một CDN 301 từ **example.com** sang **www.example.com**; app lại 302 từ **www.example.com** về **example.com**. Giải pháp nào đúng?

**Đáp án:** Thống nhất **một canonical hostname**, cấu hình mọi tầng theo một chiều và kiểm tra TLS/DNS/Location. Không sửa bằng cách đặt maxRedirects=100.

### Bài 17 — TLS termination

Browser gọi HTTPS, backend nhận HTTP nội bộ và trả 308 tới **cùng URL public HTTPS**. Vì sao bị lặp?

**Đáp án:** Backend không nhận diện đúng scheme public; cần cấu hình gateway/proxy trust hoặc chỉ để một tầng phụ trách HTTPS redirect.

### Bài 18 — Cache 301 cũ

Client đã cache **/old → 301 /new**. Origin mới cấu hình **/new → 302 /old**. Tại sao loop có thể kéo dài ngay sau khi sửa origin?

**Đáp án:** Cache/client có thể tiếp tục dùng response 301 cũ của **/old**. Cần kiểm tra freshness, browser/CDN/proxy caching và invalidation.

### Bài 19 — Temporary redirect có được cache?

302 có **Cache-Control: max-age=60**. Có thể nói “temporary redirect không bao giờ cache được” không?

**Đáp án:** **Không.** 302 có thể được cache khi freshness và các điều kiện HTTP cho phép. Temporary không tự đồng nghĩa no-store.

### Bài 20 — 307 với body lớn

POST upload 500 MB nhận 307 A→B→A, body có thể replay. Rủi ro chính là gì?

**Đáp án:** Có thể gửi lại body nhiều lần, tốn băng thông/tài nguyên và có nguy cơ side effects nếu backend xử lý sai. Cần chặn cycle sớm, giới hạn hops và thiết kế upload routing thích hợp.

### Bài 21 — Body không replayable

Client dùng một one-shot stream, nhận 308 Location. Nó có được tự đổi POST thành GET để tránh lỗi không?

**Đáp án:** **Không.** 308 giữ method nếu theo; nếu body không thể tái tạo, client có thể dừng/báo lỗi hoặc cần một protocol khác.

### Bài 22 — Retry budget

Một client retry 3 lần, mỗi retry theo tối đa 4 redirects. Có đúng rằng cả tác vụ chỉ có tối đa 5 HTTP requests không?

**Đáp án:** **Không.** Retry có thể lặp lại cả chuỗi redirect. Cần deadline và ngân sách tổng của tác vụ để tránh số request vượt dự kiến.

### Bài 23 — Chạm giới hạn có phải HTTP 508?

Client phát hiện loop và dừng. Có bắt buộc origin server đã trả **508 Loop Detected** không?

**Đáp án:** **Không.** Đây có thể là **lỗi client-side** hoặc policy stop; **508** là một HTTP status có ngữ cảnh riêng (WebDAV) chứ không phải response bắt buộc khi user agent vượt max redirects.

### Bài 24 — Curl dùng gì để giới hạn?

Lệnh curl nào bật follow và giới hạn không quá 4 redirects?

**Đáp án:**

~~~bash
curl -L --max-redirs 4 -v 'http://localhost:8080/demo/a'
~~~

Trong bài lab cần có server demo; không nên chạy trên hệ thống lạ để tạo tải không cần thiết.

### Bài 25 — Curl -I

Vì sao **curl -I** không chứng minh chắc chắn GET hoặc POST thực sự có cùng loop?

**Đáp án:** **-I** thường gửi **HEAD**. Server có thể xử lý HEAD khác GET/POST; cần thử method đúng và ghi request line từng hop.

### Bài 26 — Java HttpClient Redirect.NEVER

Java client nhận 302 và có Location nhưng cấu hình **Redirect.NEVER**. Có gửi request mới không?

**Đáp án:** **Không tự động.** Ứng dụng có thể đọc status/Location và quyết định có follow theo policy riêng hay không.

### Bài 27 — Java previousResponse()

Java HttpClient tự theo một chain hữu hạn và trả response cuối. Có thể xem response các hop trước bằng cơ chế nào?

**Đáp án:** Có thể duyệt **HttpResponse.previousResponse()** khi client đã follow thành công. Nếu client ném lỗi vì loop/limit, không được mặc định luôn có response cuối để duyệt.

### Bài 28 — SSRF qua 302

Backend fetch URL public rồi nhận 302 sang **http://127.0.0.1:8080/admin**. Chỉ cần maxRedirects=5 là an toàn chưa?

**Đáp án:** **Chưa.** Chỉ một hop đến loopback đã có thể vi phạm policy. Cần kiểm tra URL/IP kết nối ở **từng hop**, scheme/host/port và SSRF protections, bên cạnh giới hạn số redirects.

### Bài 29 — Authorization sau cross-origin redirect

GET có Bearer token của **api.example.com** nhận Location sang **other.example.net**. Có được copy nguyên token để chain kết thúc không?

**Đáp án:** **Không.** Phải tuân policy credentials theo origin; sao chép token tùy tiện có thể làm lộ quyền truy cập.

### Bài 30 — Thiết kế bộ bảo vệ hoàn chỉnh

Một HTTP client nội bộ cần tải một URL qua nhiều redirects. Hãy đề xuất tối thiểu năm biện pháp để tránh loop và rủi ro đi kèm.

**Đáp án:** Kết hợp **max redirect hops**, phát hiện states lặp, **total/connect timeouts**, URI resolution đúng, kiểm tra **scheme/host/port/IP ở mỗi hop**, không copy credentials cross-origin, chính sách method/body replay, giới hạn retries và response size, logging có redaction. Chỉ visited URL hoặc chỉ tăng timeout là chưa đủ.

## 19. Tổng kết

~~~text
              Request hiện tại
                      |
                      v
            Response 3xx + Location?
                  /        \
                Không       Có
                 |          |
            Trả response    v
                         Resolve URI đích
                              |
                              v
                     Kiểm tra target policy
                              |
                              v
                    Method/body phù hợp?
                         /        \
                       Không       Có
                         |          |
                        Dừng        v
                              Cycle rõ ràng?
                                /        \
                              Có        Không
                               |           |
                              Dừng         v
                                      Hết hop budget?
                                       /        \
                                     Có        Không
                                      |           |
                                     Dừng         v
                                                Follow
                                                  |
                                                  v
                                         Request mới, cùng
                                         operation deadline
~~~

**Những nguyên tắc quan trọng nhất:**

1. **Không có con số redirects tối đa duy nhất cho mọi HTTP client.** Hãy định nghĩa và kiểm thử ngân sách theo nghiệp vụ.
2. **Visited-state detection và hop cap bổ sung cho nhau.** Vòng A↔B có thể dừng sớm; chuỗi URI thay đổi mãi cần ngân sách cứng.
3. **Một URL xuất hiện lại chưa chắc là loop.** POST→303→GET cùng URI hoặc session đã thay đổi có thể hợp lệ; kiểm tra method và trạng thái.
4. **Mỗi Location phải resolve theo target URI của request ở hop hiện tại**, không theo raw string hoặc hostname upstream.
5. **Timeout, retry budget, body replay và bảo mật phải được kiểm soát riêng**; redirect limit không ngăn được một hop SSRF hoặc việc lộ token.
6. **Sửa loop tại nguồn:** thống nhất canonical hostname, slash, HTTPS scheme, proxy prefix, authentication, locale và cache policy giữa mọi tầng.

Một redirect engine có thể xử lý đúng từng response 301/302/303/307/308 nhưng vẫn không hoàn thành tác vụ nếu các response tạo ra một chuỗi không kết thúc. Thiết kế tốt phải **giới hạn chi phí theo redirect chain, phát hiện dấu hiệu lặp sớm và tạo request tiếp theo đúng ngữ nghĩa HTTP**.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): các mã 3xx, Location, method semantics và can thiệp với cyclical redirects.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, URI resolution, path, query, fragment và dot segments.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability/freshness của 301/302/307/308, Vary và cache key.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp request/response, message framing, target URI.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers và HTTP semantics qua HTTP/2.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics được truyền tải qua QUIC.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): Forwarded header qua proxy.
- [RFC 5842 — WebDAV BIND Extensions](https://www.rfc-editor.org/rfc/rfc5842): ngữ cảnh của **508 Loop Detected**, phân biệt với lỗi client-side redirect limit.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): parsing và resolution URL trong browser.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser redirects, method/body và security policies.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): ví dụ redirect và tình huống lỗi.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Redirect.NEVER/NORMAL/ALWAYS.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): response.uri(), previousResponse() và statusCode().
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse và resolve URI references.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): tạo response 3xx với Location.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--max-redirs**, **--max-time**, **--connect-timeout**, **--write-out**.








