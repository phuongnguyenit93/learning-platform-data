# Kiểm thử chuyển hướng, thay đổi phương thức và giới hạn vòng lặp

Một HTTP request không phải lúc nào cũng kết thúc tại URL đầu tiên. Server có thể trả mã trạng thái **3xx** cùng header `Location` để hướng client sang một URI khác. Trong quá trình đó, client có thể cần đổi phương thức từ POST sang GET, giữ nguyên body của request, gửi lại một số header, hoặc dừng lại nếu chuỗi chuyển hướng lặp vô hạn. Nếu chỉ kiểm tra status cuối cùng là 200, bài test có thể bỏ qua một POST bị gửi lặp, một token bị chuyển sang origin khác, hay một client đã đi qua quá nhiều bước chuyển hướng.

Bài thuộc chương **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong phạm vi hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, chúng ta sẽ đọc từng lần trao đổi, kiểm tra ngữ nghĩa redirect, cache, thay đổi phương thức và giới hạn vòng lặp để client–server giao tiếp chính xác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `301`, `302`, `303`, `307` và `308`; dự đoán khi nào method và request body phải được giữ nguyên.
2. Kiểm tra `Location` dạng tuyệt đối, tương đối, có query string hoặc fragment; xử lý đúng URI đích qua nhiều bước.
3. Thiết kế kiểm thử luồng **POST → 303 → GET** và **POST/PUT → 307 hoặc 308 → cùng method, cùng nội dung**.
4. Phân biệt redirect logic của server với hành vi tự động của HTTP client, proxy và trình duyệt.
5. Đặt giới hạn số lần redirect, phát hiện chu kỳ và kiểm tra trường hợp chuỗi không lặp URL nhưng kéo dài vô hạn.
6. Phát hiện lỗi liên quan đến header xác thực, cookie, HTTPS, body không thể gửi lại và cache của redirect vĩnh viễn.
7. Thực hành bằng `curl` và Java `HttpClient`/JUnit 5.

## 2. Redirect là một chuỗi HTTP request–response

Ví dụ khi người dùng gửi một biểu mẫu xác nhận:

~~~http
POST /orders/42/confirm HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 2

{}

HTTP/1.1 303 See Other
Location: /orders/42
Cache-Control: no-store

GET /orders/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"status":"confirmed"}
~~~

Ví dụ minh họa **hai lượt trao đổi riêng biệt**; các header dùng để đóng khung HTTP/1.1 đã được lược bớt cho dễ đọc. Server trả `303` ở lượt đầu, còn **client quyết định** có đi theo `Location` hay không. Nếu đi theo, nó tạo request thứ hai đến `/orders/42` bằng GET. Một hệ thống thật có thể có thêm proxy, chuyển host, cookie và các response trung gian khác.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /orders/42/confirm + body
    S-->>C: 303 See Other / Location: /orders/42
    Note over C: Đổi sang GET theo ngữ nghĩa 303
    C->>S: GET /orders/42
    S-->>C: 200 OK + representation
~~~

Hai cách quan sát khác nhau:

- **Không tự động follow:** test nhận trực tiếp response 3xx; có thể xác minh status, `Location`, `Cache-Control` và metadata của mỗi bước.
- **Tự động follow:** thư viện gửi thêm request; kết quả thấy từ API client thường là status cuối cùng, ví dụ 200. Muốn khẳng định redirect đúng cần kiểm tra **đường đi, method, body, header và số bước**, không chỉ status cuối.

Server không thể ép mọi client phải follow. Nếu `Location` vắng mặt, hỏng hoặc chính sách client từ chối đích đến, client có thể giữ nguyên response 3xx hoặc báo lỗi. Một response chuyển hướng cũng có thể có body mô tả liên kết cho người dùng; không nên mặc định mọi 3xx đều có body rỗng.

## 3. Bảng ngữ nghĩa 301, 302, 303, 307, 308

| Status | Ý nghĩa | Khi request ban đầu là POST | Method/body khi follow | Ghi chú kiểm thử |
| --- | --- | --- | --- | --- |
| **301 Moved Permanently** | URI đích mới được xem là chuyển vĩnh viễn | Client **có thể** đổi POST thành GET theo tương thích lịch sử | Không được mặc định mọi client giữ POST; kiểm tra policy cụ thể | Thường được cache theo quy tắc HTTP nếu không có ràng buộc khác |
| **302 Found** | Tài nguyên tạm thời ở URI khác | Client **có thể** đổi POST thành GET theo tương thích lịch sử | Hành vi POST không hoàn toàn đồng nhất giữa các client | Đừng dùng 302 khi hợp đồng yêu cầu chắc chắn giữ POST |
| **303 See Other** | Xem kết quả ở resource khác | Follow bằng **GET** | Không chuyển body POST sang GET | HEAD vẫn tiếp tục bằng HEAD |
| **307 Temporary Redirect** | Chuyển tạm thời và **không đổi method** | Giữ **POST** | Giữ method và request content khi phát lại | Test cả dữ liệu/byte và header liên quan |
| **308 Permanent Redirect** | Chuyển vĩnh viễn và **không đổi method** | Giữ **POST** | Giữ method và request content khi phát lại | Lưu ý cache, cập nhật URI trong client |

Giải thích chính xác về thay đổi method:

- Đối với `301` và `302`, lịch sử triển khai cho phép user agent đổi **POST → GET** trong quá trình tự động redirect. Chúng không quy định rằng **mọi** client bắt buộc đổi; việc kiểm thử phải dựa trên kỳ vọng đã được chọn cho client và hợp đồng API.
- `303` thường dùng sau POST để trả về trang kết quả qua GET (**Post/Redirect/Get**). Khi tự động follow `303`, user agent thực hiện request retrieval bằng GET hoặc HEAD nếu request ban đầu là HEAD; nó không gửi lại POST body như một POST mới.
- `307` và `308` được đưa vào để tách bạch rõ: client **không được đổi request method** khi tự động redirect. Với POST hoặc PUT, phải kiểm tra khả năng gửi lại nội dung request tại đích.
- GET vốn là GET nên phần lớn bảng sẽ trông giống nhau nếu chỉ test GET. Muốn thấy khác biệt giữa 302/303/307/308 cần có các test POST và, khi phù hợp, PUT/PATCH.
- `HEAD` là trường hợp riêng: follow không được tự ý tạo response body cho HEAD. Với `303`, HEAD tiếp tục là HEAD.

**Các mã khác:** `300 Multiple Choices` nói về các lựa chọn representation và không nên mặc định xử lý như mọi chuỗi 301/302; `304 Not Modified` thuộc nhóm 3xx nhưng dùng cho **cache revalidation**, không phải chuyển đến `Location` để lấy resource mới. `305 Use Proxy` đã bị loại bỏ khỏi cách sử dụng thông thường và `306` không dùng. `308` khác `304` hoàn toàn.

## 4. Những luồng cần kiểm thử ở cấp độ request

### 4.1. POST → 303 → GET: kết quả được đọc qua URL khác

~~~http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100}

HTTP/1.1 303 See Other
Location: /payments/receipt/42

GET /payments/receipt/42 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":42,"status":"accepted"}
~~~

Assertion quan trọng:

1. Request đầu tiên dùng POST và body đúng.
2. Response đầu tiên đúng `303`, `Location` được resolve thành URI đích mong đợi.
3. Request thứ hai dùng GET, không chuyển JSON body của POST sang GET; các header liên quan body POST được xử lý đúng.
4. Response cuối có status và representation theo hợp đồng, ví dụ 200 JSON.
5. Đếm số lần thực thi thao tác tạo thanh toán: **một POST** được xử lý, sau đó chỉ đọc kết quả qua GET.

Post/Redirect/Get giúp tránh một số tình huống trình duyệt gửi lại biểu mẫu khi người dùng refresh trang kết quả, nhưng **không tự bảo đảm POST là idempotent**. Nếu mạng đứt sau khi server đã xử lý POST nhưng trước khi client nhận 303, việc client thử lại POST vẫn có thể lặp tác vụ. Bài test về idempotency key hoặc retry policy là một chủ đề riêng.

### 4.2. POST → 307 → POST và PUT → 308 → PUT

~~~http
POST /ingest HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"event":"created"}

HTTP/1.1 307 Temporary Redirect
Location: /ingest/v2

POST /ingest/v2 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"event":"created"}
~~~

Điểm quyết định là server đích phải thấy **đúng method** và **cùng dữ liệu body**, ở cùng dạng content coding nếu hệ thống giữ coding. Ví dụ chuyển PUT sang 308 cũng phải giữ PUT; không được biến PUT thành GET hoặc âm thầm bỏ body.

Một số request body được tạo từ stream chỉ đọc một lần. Khi tự follow 307/308, client cần khả năng **phát lại** body. Nếu không thể phát lại an toàn, client có thể từ chối redirect hoặc báo lỗi theo API của thư viện; test không được giả định mọi luồng streaming đều gửi lại được. Với thao tác không idempotent, test cũng cần phát hiện việc tự follow qua một đích không đáng tin cậy hoặc khiến server ghi dữ liệu hai lần.

### 4.3. POST → 301 hoặc 302: quyết định của chính sách client

Với request POST ban đầu, cả kết quả **GET ở đích** và **POST ở đích** đều có thể xuất hiện tùy user agent trong khuôn khổ tương thích lịch sử. Vì thế, bài test tích hợp cần công bố kỳ vọng rõ ràng:

- Nếu hợp đồng muốn client luôn chuyển sang GET để đọc kết quả, server nên dùng **303**, không trông chờ 302.
- Nếu hợp đồng muốn chắc chắn giữ nguyên method và nội dung, dùng **307** hoặc **308**, không trông chờ 301/302.
- Nếu dự án phải dùng 301/302 cũ, ghi nhận và khóa policy của client trong test (ví dụ thư viện có tùy chọn giữ POST); kiểm thử hậu quả khi thay phiên bản client.

## 5. Kiểm thử Location và cách resolve URI

`Location` là một **URI reference**. Nó có thể là absolute URI, đường dẫn bắt đầu từ gốc, đường dẫn tương đối, query-only reference hoặc reference có fragment. Việc dựng URL đích phải theo quy tắc URI, không ghép chuỗi thủ công.

Giả sử request ban đầu là:

`https://api.example.test/v1/orders/42?view=short`

| `Location` từ server | URI đích được resolve | Điểm cần kiểm thử |
| --- | --- | --- |
| `https://api.example.test/v2/orders/42` | `https://api.example.test/v2/orders/42` | Absolute URI thay toàn bộ địa chỉ |
| `/orders/42` | `https://api.example.test/orders/42` | Đường dẫn từ root của origin |
| `../receipts/42` | `https://api.example.test/v1/receipts/42` | Xử lý `..` từ thư mục hiện tại |
| `receipt` | `https://api.example.test/v1/orders/receipt` | Thay segment cuối của path hiện tại |
| `?view=full` | `https://api.example.test/v1/orders/42?view=full` | Giữ path, **thay** query |
| `//cdn.example.test/report/42` | `https://cdn.example.test/report/42` | Network-path reference đổi host, giữ scheme hiện tại |
| `https://other.example.test/orders/42` | `https://other.example.test/orders/42` | Chuyển sang origin khác, cần kiểm tra an toàn |

Fragment là tình huống cần kiểm tra riêng. Nếu URI gốc có `#section-a` và `Location` **không chứa fragment**, HTTP yêu cầu user agent xử lý redirect như thể fragment cũ được kế thừa. Nếu `Location` chứa fragment mới, dùng fragment mới. Fragment không được gửi trong request target trên wire; nó là thông tin phía user agent để điều hướng nội dung.

Điều cần tránh:

- Dùng nối chuỗi `baseUrl + location`: có thể tạo sai path, query, fragment hoặc làm lộ dữ liệu trên một origin không mong muốn.
- Giả định `Location` luôn bắt đầu bằng `http://` hoặc `https://`.
- Tự copy query cũ vào URI mới khi `Location` đã chỉ định query rõ ràng.
- Theo redirect với URI không thể parse/resolve: client cần có hành vi lỗi xác định, không treo hay gửi request đến URI ngẫu nhiên.
- Chỉ nhìn `Location` gốc trong response; một chuỗi nhiều bước phải resolve **mỗi bước dựa trên URI của request vừa tạo ra response đó**.

Việc một response 3xx có `Location` hợp lệ chưa đủ chứng minh đích có thể truy cập. Test cần kiểm tra URL đích trả 200, 204, 404, 5xx hoặc một 3xx khác theo fixture; một redirect thành công về mặt giao thức vẫn có thể dẫn đến lỗi ứng dụng.

## 6. Client tự động follow và client kiểm thử thủ công

Hai chế độ có giá trị khác nhau:

| Chế độ | Kiểm thử tốt nhất | Rủi ro cần biết |
| --- | --- | --- |
| **Manual / không follow** | Từng status 3xx, `Location`, `Cache-Control`, body/metadata của redirect | Chưa chứng minh hành vi method và body ở request kế tiếp |
| **Auto-follow** | Method cuối, body cuối, số hop, policy redirect và khả năng replay body | Status trung gian có thể bị ẩn nếu không truy cập lịch sử response |
| **HTTP capture hoặc server recorder** | Method, byte body, header và URI của **mỗi** request trong chuỗi | Cần bảo vệ trace nếu có cookie hoặc credential |

Ví dụ một test chỉ viết:

~~~java
assertEquals(200, response.statusCode());
~~~

thì không phát hiện trường hợp request ban đầu POST, server trả 302 và client đổi thành GET ngoài ý muốn. Có thể cần thêm assertion từ server recorder:

~~~text
Hop 0: POST https://api.example.test/ingest    body=18 bytes
Hop 1: POST https://api.example.test/ingest/v2 body=18 bytes
Final:  200 OK
~~~

Đối với Java `HttpClient`, nên cấu hình redirect rõ ràng:

- `HttpClient.Redirect.NEVER`: không tự follow, thích hợp đọc response từng hop.
- `HttpClient.Redirect.NORMAL`: tự follow nhưng không theo chuyển hướng từ HTTPS xuống HTTP.
- `HttpClient.Redirect.ALWAYS`: tự follow kể cả chuyển hướng HTTPS → HTTP; chỉ dùng khi chính sách bảo mật thực sự cho phép.

Đừng suy luận hành vi từ tên API một cách hoàn toàn máy móc: số hop tối đa, xử lý body không replay được và cách gửi header có thể phụ thuộc phiên bản thư viện. Kiểm tra trên đúng runtime được triển khai.

## 7. Giới hạn redirect và vòng lặp

### 7.1. Hai dạng vòng lặp

**Chu kỳ quay về URL cũ:**

~~~text
GET /loop/a  → 302 Location: /loop/b
GET /loop/b  → 302 Location: /loop/a
GET /loop/a  → ...
~~~

**Chuỗi không lặp URI nhưng không kết thúc:**

~~~text
GET /page?n=1 → 302 Location: /page?n=2
GET /page?n=2 → 302 Location: /page?n=3
GET /page?n=3 → ...
~~~

Chỉ kiểm tra tập URL đã ghé thăm có thể phát hiện loại thứ nhất mà **không phát hiện** loại thứ hai. Vì vậy mọi client có thể tự follow cần **giới hạn số hop**. Giá trị cụ thể (ví dụ 5 hoặc 10 redirect) là lựa chọn của sản phẩm/client, không phải một con số HTTP bắt buộc chung.

### 7.2. Thiết kế thuật toán bounded redirect

Pseudo-code cho một client có chính sách follow:

~~~text
current = initialRequest
visited = set()
maxRedirects = 5
redirectCount = 0

while true:
    response = sendWithoutAutoFollow(current)
    if response is not a redirect that policy permits following:
        return response

    location = response.header("Location")
    if location is missing or invalid:
        return or report error according to policy

    if redirectCount >= maxRedirects:
        raise TooManyRedirects

    nextUri = resolve(current.uri, location)
    nextRequest = applyRedirectSemantics(
        current, response.status, nextUri,
        methodAndBodyRules, credentialAndSchemePolicy)

    if cycleDetectionEnabled and signature(nextRequest) in visited:
        raise RedirectCycle

    visited.add(signature(nextRequest))
    current = nextRequest
    redirectCount += 1
~~~

Ký hiệu `signature` có thể bao gồm URI, method và các đặc điểm khác ảnh hưởng đến request; chỉ so sánh chuỗi URL thô có thể sai nếu query/path được biểu diễn tương đương theo các cách khác nhau. **Giới hạn hop vẫn là lớp bảo vệ bắt buộc** dù có kiểm tra chu kỳ.

Khi hết giới hạn, HTTP client thường báo exception hoặc trả response trung gian theo hợp đồng thư viện. Không tự khẳng định rằng server phải trả **508 Loop Detected**: status 508 có ngữ nghĩa riêng cho trường hợp server phát hiện vòng lặp trong xử lý request (được định nghĩa trong WebDAV), còn client tự dừng follow thường là **lỗi phía client**.

### 7.3. Bài test về số hop

Chuẩn bị một fixture:

- `/chain/0` → `302 Location: /chain/1`.
- `/chain/1` → `302 Location: /chain/2`.
- ...
- `/chain/4` → `200 OK`.

Nếu policy tối đa 5 redirect thì chuỗi có **4 lần redirect** ở ví dụ trên cần hoàn tất. Dựng thêm chuỗi có **6 lần redirect** phải bị dừng đúng ngưỡng, không thực hiện các hop vượt giới hạn. Nên kiểm tra count tại server recorder, vì mỗi thư viện có thể diễn giải “max redirects” và “total requests” khác nhau.

Hãy thêm ca cho vòng lặp hai URL, vòng lặp tại chính URL đang gọi, chuỗi tăng query không lặp, URI sai cú pháp và redirect thiếu `Location`. Timeout tổng thể cũng cần được ràng buộc để việc dựng fixture lỗi không làm bài test treo vô hạn.

## 8. Method, body và header qua nhiều hop

### 8.1. Header cần giữ, đổi hoặc bỏ

Không nên sao chép toàn bộ header request ban đầu vào mọi URL mới:

- Header đại diện nội dung như `Content-Type` và `Content-Encoding` cần phù hợp với **body thực sự được gửi ở hop tiếp theo**. Khi POST chuyển sang GET sau 303, không chuyển body POST hoặc các metadata body cũ như thể GET vẫn đang gửi nội dung.
- `Host` hoặc trường `:authority` ở HTTP/2/3 phải khớp authority đích, do stack HTTP quản lý; không giữ nguyên host cũ sau khi đổi origin.
- `Authorization` và các credential tự đặt trong header có nguy cơ lộ sang máy chủ khác. Khi chuyển **origin** (scheme, host hoặc port khác), phải áp chính sách credential rõ ràng; không chuyển tiếp token tùy tiện.
- `Cookie` nên được xác định lại theo domain/path/secure policy của cookie jar cho URI mới; không copy nguyên header `Cookie` bất kể domain.
- Các header có ý nghĩa theo request, như `Accept`, thường có thể giữ khi phù hợp, nhưng kiểm thử cũng phải xét trường hợp đích chỉ hỗ trợ representation khác.
- `Referer` và metadata điều hướng có thể thay đổi theo referrer policy, đặc biệt với chuyển origin và HTTPS → HTTP.

### 8.2. HTTPS → HTTP và chuyển origin

Test ít nhất ba trường hợp:

1. **Cùng origin:** `https://api.example.test/a` → `https://api.example.test/b`. Cần kiểm tra method, body và policy cookie/auth trong phạm vi cùng origin.
2. **Khác origin:** `https://api.example.test/a` → `https://files.example.test/b`. Cần đảm bảo credential không được tự động chuyển sang host khác khi không có chủ đích.
3. **Hạ cấp HTTPS → HTTP:** `https://api.example.test/a` → `http://api.example.test/b`. Thông thường nên chặn tự động follow trong client gửi dữ liệu nhạy cảm; Java `Redirect.NORMAL` đã chặn hướng này.

Nếu redirect xuất phát từ một giá trị do người dùng kiểm soát, backend client cần xác thực đích trước khi follow để tránh SSRF (gửi request đến endpoint nội bộ ngoài dự kiến). Một kiểm thử đúng không chỉ quan sát 3xx cuối cùng mà còn xác nhận **client đã không gửi request** tới đích bị cấm.

### 8.3. Request body gửi lại được và không gửi lại được

Một `BodyPublisher` hoặc stream đọc một lần có thể đã tiêu thụ dữ liệu ở hop đầu. Với `307`/`308`, client cần replay đúng bytes để giữ ngữ nghĩa. Với upload lớn, body là file hoặc stream, nên có test riêng cho:

- Stream có thể tạo lại, hai hop nhận cùng số byte và hash.
- Stream chỉ đọc một lần, client dừng với lỗi rõ ràng thay vì gửi body rỗng ở đích.
- Timeout/ngắt kết nối giữa hai hop; server không nên bị cập nhật ngoài ý muốn vì policy retry ẩn.
- Content coding (ví dụ gzip) và `Content-Type` được giữ nhất quán khi chuyển cùng method và body.

## 9. Ma trận kiểm thử redirect

Giả sử hệ thống có fixture:

- `GET /redirect/301`, `/redirect/302`, `/redirect/303`, `/redirect/307`, `/redirect/308` trả đúng status và `Location: /inspect`.
- `/inspect` trả JSON hoặc văn bản chứa method, độ dài byte body và SHA-256 của body nhận được.
- `/loop/a` ↔ `/loop/b` và `/increment?n=1` → `/increment?n=2` để tạo vòng lặp hoặc chuỗi không kết thúc.
- Hai origin thử nghiệm độc lập dùng để kiểm tra header và redirect HTTP/HTTPS.

Các endpoint trên là **hợp đồng fixture minh họa**, không phải URL thực đã tồn tại. Ma trận có thể được chỉnh cho API dự án:

| ID | Request / điều kiện | Kỳ vọng kiểm thử | Lỗi muốn phát hiện |
| --- | --- | --- | --- |
| RD01 | GET → 301 → GET | URI đích và status cuối đúng; nhận được 301 trung gian | Chỉ quan sát 200, bỏ qua location sai |
| RD02 | GET → 302 → GET | Giữ method GET, theo đích tạm thời | Resolve URL sai |
| RD03 | POST → 303 → /inspect | Request tiếp theo GET, không mang body POST | Gửi lặp POST |
| RD04 | HEAD → 303 → /inspect | Follow bằng HEAD, response không có body | HEAD bị đổi GET hoặc xuất body |
| RD05 | POST → 307 → /inspect | Vẫn POST, body giống byte ban đầu | Đổi POST thành GET, mất body |
| RD06 | PUT → 308 → /inspect | Vẫn PUT, body giống byte ban đầu | Đổi method, mất content |
| RD07 | POST → 301/302 | Theo policy client đã công bố, kiểm tra method thực nhận | Dựa vào hành vi mặc định không ổn định |
| RD08 | `Location: /target` | Dựng đúng path trên origin hiện tại | Nối chuỗi base/path sai |
| RD09 | `Location: ../target?x=1` | Resolve đúng path và query | Sai xử lý `..` hoặc query |
| RD10 | Location thiếu fragment khi URI gốc có fragment | Kế thừa fragment theo quy tắc; fragment không gửi lên wire | Mất điều hướng fragment |
| RD11 | Chuyển sang origin khác | Không tự gửi credential ngoài policy | Lộ `Authorization`/cookie |
| RD12 | HTTPS → HTTP | Bị từ chối theo policy an toàn đã cấu hình | Hạ cấp giao thức ngoài dự kiến |
| RD13 | Chuỗi 3 redirect → 200 | Số hop, từng status và URI đúng | Bỏ qua redirect trung gian |
| RD14 | A → B → A | Dừng bởi cycle detection hoặc hop limit | Lặp vô hạn |
| RD15 | `?n=1` → `?n=2` → ... | Dừng tại maxRedirects dù không lặp URL | Chỉ kiểm tra URL trùng |
| RD16 | Thiếu `Location` trên 302 | Trả 3xx hoặc lỗi rõ theo policy | Follow đến URL rác |
| RD17 | `Location` sai cú pháp | Không gửi request đến URI không hợp lệ | Parser/URL resolution lỗi |
| RD18 | Redirect đến 404/500 | Status cuối phản ánh đích, lịch sử vẫn truy được | Che mất lỗi đích |
| RD19 | Redirect đến 204 | Kết thúc với 204, không cố parse body | Cố parse body JSON của 204 |
| RD20 | Body streaming không replay được qua 307/308 | Gửi lại đúng dữ liệu hoặc báo lỗi rõ | Gửi body 0 byte âm thầm |
| RD21 | 301/308 có cache policy | Client/cache tuân theo policy và URI chuyển vĩnh viễn | Tiếp tục dùng redirect cũ sau cập nhật |
| RD22 | Conditional GET → 304 | Xử lý revalidation, không follow như Location redirect | Nhầm 304 với 308 |
| RD23 | Request với cookie và redirect nhiều host | Cookie đúng domain/path/secure ở từng hop | Copy nhầm cookie sang host khác |
| RD24 | Redirect từ server không đáng tin cậy tới mạng nội bộ | Client backend chặn đích theo allowlist/policy | SSRF qua `Location` |

Khi xây fixture, nên lưu dấu vết ở từng hop: thời gian, URL, method, độ dài và hash body, status, `Location` và tập header đã được lọc dữ liệu nhạy cảm. Với request tạo tài nguyên, đếm số lần cập nhật ở server để phát hiện tác dụng phụ lặp.

## 10. Thực hành bằng curl

Giả sử các endpoint thử nghiệm đang chạy ở `http://localhost:8080`, có đường `/inspect` phản hồi method và body thực nhận. Lệnh dưới dùng shell POSIX.

~~~bash
BASE=http://localhost:8080

# 1. Xem đúng response 3xx đầu tiên (curl không tự follow).
curl -i "$BASE/redirect/302"

# 2. Follow tối đa 5 redirect và hiện cả header trung gian.
curl -sS -i --location --max-redirs 5 \
  "$BASE/redirect/301"

# 3. Theo POST -> 303 -> GET theo chính sách mặc định của curl.
curl -sS -i --location --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data-binary '{"amount":100}' \
  "$BASE/redirect/303"

# 4. Theo POST -> 307 -> POST, giữ lại body.
curl -sS -i --location --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data-binary '{"event":"created"}' \
  "$BASE/redirect/307"

# 5. Xem từng hop và request method trong trace.
curl --http1.1 -v --location --max-redirs 5 \
  "$BASE/redirect/302" -o /dev/null

# 6. Test giới hạn vòng lặp A <-> B.
curl -i --location --max-redirs 3 \
  "$BASE/loop/a"
~~~

Các ghi chú thực hành:

- `-L`/`--location` bật tự follow. `--max-redirs 3` cho phép tối đa ba lần chuyển hướng theo cơ chế curl; kết quả nếu vượt giới hạn là lỗi của curl, **không mặc định là response 508 từ server**.
- `-i` in header response, gồm các header trung gian khi curl follow; `-v` hiển thị trao đổi request/response để quan sát method được gửi. Khi làm việc với cookie/token, trace có thể chứa dữ liệu nhạy cảm; chỉ dùng fixture an toàn và lọc log.
- Với curl, **không dùng `-X POST` kèm `-L` để chứng minh tự động đổi method**: ép chuỗi method có thể tạo hành vi khác với policy redirect mặc định và gây nhầm trong thử nghiệm POST → 303.
- Các tùy chọn `--post301`, `--post302`, `--post303` thay đổi policy chuyển POST thành GET của curl; chỉ dùng khi bạn muốn kiểm tra rõ một biến thể policy, không dùng để “chữa” hợp đồng redirect thiếu chính xác.
- Với `307`/`308` và body gửi từ stdin/stream, xác minh curl có thể phát lại nội dung; nếu không thì cần fixture hỗ trợ replay hoặc kỳ vọng lỗi, không khẳng định request thứ hai luôn giống request đầu chỉ vì status cuối 200.

## 11. Ví dụ tích hợp bằng Java HttpClient và JUnit 5

Giả sử fixture `http://localhost:8080` cung cấp:

| Endpoint | Hành vi của fixture |
| --- | --- |
| `/redirect/303` | Trả 303 và `Location: /inspect` |
| `/redirect/307` | Trả 307 và `Location: /inspect` |
| `/redirect/308` | Trả 308 và `Location: /inspect` |
| `/inspect` | Trả 200, `Content-Type: text/plain`, body dạng `METHOD|payload`; phần payload chính là body UTF-8 nhận được |
| `/loop/a` | Trả 302 và `Location: /loop/b` |
| `/loop/b` | Trả 302 và `Location: /loop/a` |

Đây là mã JUnit Jupiter 5 dùng JDK 17+. Hai client tách biệt để kiểm tra response trung gian và toàn bộ chuỗi. Các body mẫu là dữ liệu giả; test phải chạy với fixture đúng hợp đồng ở trên.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RedirectCommunicationTest {
    private static final URI BASE = URI.create("http://localhost:8080/");

    private final HttpClient manual = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private final HttpClient automatic = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private static HttpRequest get(String path) {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    private static HttpRequest post(String path, String data) {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofString(
                        data, StandardCharsets.UTF_8))
                .build();
    }

    @Test
    void canInspectRedirectWithoutFollowing() throws Exception {
        var response = manual.send(get("redirect/303"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(303, response.statusCode());
        assertEquals("/inspect",
                response.headers().firstValue("Location").orElseThrow());
    }

    @Test
    void post303BecomesGetWithoutPostBody() throws Exception {
        var response = automatic.send(post("redirect/303", "payload"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("GET|", response.body());
        assertTrue(response.previousResponse().isPresent());
        assertEquals(303, response.previousResponse().orElseThrow().statusCode());
    }

    @Test
    void post307KeepsMethodAndBody() throws Exception {
        var response = automatic.send(post("redirect/307", "payload"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("POST|payload", response.body());
        assertEquals(307, response.previousResponse().orElseThrow().statusCode());
    }

    @Test
    void post308KeepsMethodAndBody() throws Exception {
        var response = automatic.send(post("redirect/308", "payload"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("POST|payload", response.body());
        assertEquals(308, response.previousResponse().orElseThrow().statusCode());
    }

    @Test
    void manualLoopDetectionStopsAtRepeatedUri() throws Exception {
        URI current = BASE.resolve("loop/a");
        Set<URI> visited = new HashSet<>();
        boolean foundCycle = false;
        int maxRedirects = 5;

        for (int hops = 0; hops <= maxRedirects; hops++) {
            if (!visited.add(current)) {
                foundCycle = true;
                break;
            }
            var response = manual.send(
                    HttpRequest.newBuilder(current)
                            .timeout(Duration.ofSeconds(5)).GET().build(),
                    HttpResponse.BodyHandlers.discarding());
            assertEquals(302, response.statusCode());
            String location = response.headers()
                    .firstValue("Location").orElseThrow();
            current = current.resolve(location);
        }

        assertTrue(foundCycle);
        assertEquals(BASE.resolve("loop/a"), current);
    }
}
~~~

Điểm mạnh của test ở trên là assertion dựa vào **method và body mà `/inspect` nhận được**. Điều đó chứng minh redirect thật sự giữ hoặc đổi request đúng hơn việc chỉ thấy response 200. Với test 301/302, nên thêm case ghi nhận hành vi của đúng Java runtime được triển khai; do tiêu chuẩn cho phép client đổi POST sang GET, đừng diễn giải một kết quả cụ thể thành quy tắc bắt buộc cho tất cả HTTP client.

Để kiểm tra hop limit tổng quát, đặc biệt chuỗi `/increment?n=1` → `/increment?n=2`, cần một test khác đếm số request đã gửi đến fixture hoặc một wrapper tự follow có `maxRedirects` cấu hình được. Test tìm URL trùng ở trên chỉ phát hiện chu kỳ; nó không thay thế giới hạn hop.

## 12. Cache, proxy và nhiều tầng redirect

Một response redirect có thể được cache theo quy tắc HTTP:

- `301` và `308` là những status có thể được cache theo cơ chế heuristic khi điều kiện phù hợp, trừ khi cache control giới hạn. Vì thế nếu server thay đổi URL đích, một browser/proxy có thể tiếp tục dùng ánh xạ cũ.
- `302` và `307` cũng có thể được cache **khi có điều kiện cache rõ ràng**, nhưng không nên giả định chúng được cache heuristic như chuyển hướng vĩnh viễn.
- `Cache-Control`, trạng thái xác thực, method, các quy tắc về shared cache và `Vary` ảnh hưởng khả năng sử dụng lại response. Không dùng một test client không cache để kết luận toàn hệ thống không cache redirect.
- Redirect được cache có thể khiến request mới **không đến URL gốc**; test có proxy/cache cần kiểm tra hit/miss và cơ chế vô hiệu hóa.

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/items/42
Cache-Control: public, max-age=3600
~~~

Ví dụ này yêu cầu client/cache phù hợp có thể tái sử dụng redirect trong một giờ; hãy kiểm thử rằng sau khi hết thời gian hoặc bị vô hiệu hóa, hệ thống cập nhật mapping đúng. Không dùng redirect cache lâu cho endpoint có URL đích thay đổi liên tục mà chưa có chiến lược invalidation.

Proxy/CDN hoặc gateway có thể thực hiện redirect khác với origin server. Nếu browser thấy một chuỗi HTTP→HTTPS, www→apex, rồi /v1→/v2, số hop là **tổng của các lần đổi URI trên đường đi**. Do đó, kiểm thử cả đường đi từ client thật, không chỉ gọi trực tiếp origin nội bộ.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể xảy ra | Hướng xác minh |
| --- | --- | --- |
| POST về 200 nhưng dữ liệu không được tạo | POST → 302 → GET và đích chỉ xử lý GET | Ghi lại method từng hop; cân nhắc 307/308 nếu cần giữ POST |
| Bấm refresh trang kết quả lại gửi POST | Không dùng hoặc dùng sai pattern Post/Redirect/Get | Dùng 303 cho URL kết quả khi hợp đồng phù hợp |
| POST qua 307 đến đúng URL nhưng body rỗng | Client không thể replay stream hoặc middleware bỏ content | So byte/hash trước–sau redirect và kiểm tra khả năng tái phát |
| URL đích sai thư mục | Ghép chuỗi hoặc resolve đường dẫn tương đối sai | Resolve bằng URI API với URI của hop hiện tại |
| Mất query hoặc copy query cũ không mong muốn | Xử lý `Location: ?...` thủ công | Kiểm tra URI reference theo RFC 3986 |
| Authorization xuất hiện trên host khác | Copy toàn bộ header qua cross-origin | Kiểm tra chính sách redirection của client và recorder ở host đích |
| Browser gặp vòng lặp không kết thúc | Server redirect A ↔ B, cookie/session hoặc HTTPS rule mâu thuẫn | Ghi toàn bộ chuỗi, so URI/method và giới hạn hop |
| Hết giới hạn dù URL không trùng | Chuỗi query/path tăng mãi | Dùng maxRedirects ngay cả khi có visited set |
| Server vừa sửa location nhưng client vẫn theo URL cũ | 301/308 đã bị cache | Kiểm tra cache header và trạng thái cache/browser/CDN |
| HEAD redirect nhưng có body ở response cuối | Server xử lý HEAD sai | Kiểm tra method ở mỗi hop và quy tắc không có content của HEAD |
| Nhận 304 rồi client cố follow như 308 | Nhầm status cache và redirect | Phân biệt 304 revalidation với 301/302/303/307/308 |
| Không hiểu vì sao request cuối là GET | Client tự follow và ẩn response trung gian | Tắt follow để xem 3xx; bật trace/recorder để xem method |

Một bài test redirect hiệu quả cần phân biệt **server phát 3xx đúng** với **client xử lý redirect đúng**. Lỗi ở hai nơi có triệu chứng khác nhau và cần được tách bằng kiểm thử từng hop.

## 14. Checklist hoàn thiện

- [ ] Mọi redirect của API có status được chọn theo **ý nghĩa**: chuyển vĩnh viễn/tạm thời và giữ hay thay method.
- [ ] `Location` resolve đúng với absolute URL, path tương đối, query và fragment.
- [ ] POST → 303 thực sự thành GET; HEAD theo 303 vẫn là HEAD.
- [ ] POST/PUT qua 307/308 giữ method và request content; body không replay được được xử lý rõ ràng.
- [ ] POST qua 301/302 được test theo policy chính xác của client, không dựa vào một giả định áp cho mọi user agent.
- [ ] Có cả test không tự follow để xem response 3xx và test tự follow để xem request tiếp theo.
- [ ] Có giới hạn số hop cho chuỗi dài, kiểm thử cả vòng lặp URL trùng và chuỗi không trùng.
- [ ] Khi vượt giới hạn, client dừng theo hợp đồng; không đòi server tự trả 508.
- [ ] Có kiểm thử cross-origin, credential/cookie, HTTPS→HTTP và đích bị cấm cho backend client.
- [ ] Có ca redirect đến 404/5xx/204 và kiểm tra status cuối phù hợp.
- [ ] Có kiểm tra cache 301/308, policy hết hạn và chuỗi qua gateway/CDN nếu hệ thống sử dụng.
- [ ] Kiểm thử ghi method, URI, số hop và hash body; log đã lọc token/cookie.
- [ ] Nội dung của HEAD, 204, 304 được xử lý theo quy tắc body riêng, không parse nhầm như redirect có representation.

## 15. Câu hỏi tự kiểm tra

1. Một POST nhận `302` rồi client gửi GET. Client có sai chuẩn không? **Không nhất thiết**. POST → GET là hành vi được cho phép vì tương thích lịch sử với 301/302.
2. Nếu cần chắc chắn POST vẫn là POST tại URI đích, status phù hợp nhất là gì? **307** khi tạm thời hoặc **308** khi vĩnh viễn.
3. Khi POST nhận 303, client follow với method nào? **GET**; riêng HEAD tiếp tục bằng HEAD.
4. `Location: ../done` luôn là `/done` hay không? **Không**. Nó được resolve dựa trên URI của request hiện tại; kết quả phụ thuộc path gốc.
5. Vì sao visited set chưa đủ để ngăn loop? **Vì server có thể tạo URL mới ở mỗi hop** như `?n=1`, `?n=2`, ...; cần thêm giới hạn số redirect.
6. Server có phải trả 508 khi curl báo quá nhiều redirect không? **Không**. Client đạt giới hạn riêng có thể báo lỗi mà không có response 508.
7. `304 Not Modified` có nên tự follow theo `Location` như 308 không? **Không**. 304 là cơ chế xác thực cache, không phải thông báo chuyển URI.
8. Khi redirect sang origin khác, có thể gửi nguyên `Authorization` và `Cookie` cũ không? **Không tự động**. Phải áp chính sách credential, cookie scope và kiểm tra an toàn của đích.
9. Redirect 308 có thể được cache không? **Có** theo quy tắc cache HTTP; kiểm thử cache/invalidation quan trọng vì nó là chuyển hướng vĩnh viễn.

**Tài liệu chuẩn tham khảo:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (các status 3xx, `Location`, thay đổi method); [RFC 3986 – Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html) (resolve URI reference); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (cache redirect); [RFC 7538 – HTTP Status Code 308 (Permanent Redirect)](https://www.rfc-editor.org/rfc/rfc7538.html) (lịch sử chuẩn hóa 308).
