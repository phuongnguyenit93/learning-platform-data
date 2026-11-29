# 307 và 308: bảo toàn phương thức cùng nội dung khi chuyển hướng

Một API nhận yêu cầu tải tệp:

~~~http
PUT /uploads/42 HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Server muốn client gửi yêu cầu đó đến một URI khác vì hệ thống vừa thay vị trí lưu trữ. Nếu server trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/uploads/42
Content-Length: 0
~~~

thì **nếu client chọn theo redirect**, nó **không được tự đổi PUT thành GET**. Request tiếp theo cần tiếp tục mang ngữ nghĩa của **PUT với content tương ứng**, hướng tới URI mới:

~~~http
PUT /storage/uploads/42 HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Đoạn request thứ hai minh họa một client **có khả năng phát lại nội dung**. Trong thực tế, body có thể đến từ stream chỉ đọc một lần hoặc một nguồn không thể tái tạo; khi đó client có thể **không theo redirect**. Đây là điểm phân biệt cốt lõi: **307/308 yêu cầu bảo toàn method khi theo, nhưng không bảo đảm mọi client có thể tự động phát lại body trong mọi hoàn cảnh**.

Bài học **“307 và 308: bảo toàn phương thức cùng nội dung khi chuyển hướng”** thuộc chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request-response, nó kết nối **URL, method, status code, header, body, HTTP versions, kết nối, redirect, cache và các lỗi truyền tải** để giúp thiết kế giao tiếp client-server đúng ngữ nghĩa.

**Mục tiêu học tập:**

- Phân biệt chính xác **307 Temporary Redirect** và **308 Permanent Redirect**.
- Giải thích ràng buộc **không thay đổi request method khi tự động chuyển hướng**, và hệ quả đối với request content.
- Hiểu giới hạn giữa **phải giữ method**, **có khả năng replay body** và **an toàn để thực hiện thao tác lần nữa**.
- Chọn đúng 307/308 so với **301, 302, 303, 201 và 304**.
- Giải đúng URI đích từ **Location** tuyệt đối/tương đối và theo dõi nhiều redirect hops.
- Đánh giá tác động của **cache, origin, authentication, CORS, TLS, reverse proxy và streaming uploads**.
- Thực hành với **Java HttpClient, Spring MVC, curl** và quan sát request thực tại đích.
- Gỡ lỗi các tình huống POST biến thành GET, body không được phát lại, request trùng, redirect loop hoặc lộ dữ liệu.

## 1. Bản chất redirect: response 3xx không tự sửa request trước đó

Một chuỗi chuyển hướng HTTP có **ít nhất hai trao đổi** khi client theo redirect:

~~~text
Client                                 Server / Gateway
   |                                           |
   | PUT /uploads/42                           |
   | Content: hello                            |
   |------------------------------------------>|
   |                                           |
   | 307 Location: /storage/uploads/42         |
   |<------------------------------------------|
   |                                           |
   | Client kiểm tra Location, policy, body    |
   |                                           |
   | PUT /storage/uploads/42                   |
   | Content: hello                            |
   |------------------------------------------>|
   |                                           |
   | 200/201/204 hoặc response khác            |
   |<------------------------------------------|
~~~

Response **307** là response của request **PUT /uploads/42**. Chỉ sau khi nhận response và quyết định theo redirect, client mới tạo request thứ hai.

**Không được suy rằng server đã tự chuyển request nội bộ.** Internal proxy forwarding và HTTP redirect là hai cơ chế khác nhau. Với redirect, client thấy 3xx + Location và có thể phải gửi lại content qua mạng.

| Thành phần | Request ban đầu | Request sau 307/308 nếu theo |
|---|---|---|
| Target URI | URI cũ | URI mới tính từ **Location** |
| Method | PUT, POST, PATCH,... | **Giữ nguyên method** |
| Request content | Có thể có hoặc không | Phải duy trì ý nghĩa nội dung cần gửi; client cần có khả năng replay |
| Content-specific headers | Mô tả content ban đầu | Phải tiếp tục mô tả đúng content thực gửi |
| Host/authority | Origin ban đầu | Tính theo **origin đích** |
| Authorization/Cookie | Theo request ban đầu | **Xét lại** theo scope và chính sách đích |
| Kết nối | HTTP/1.1, HTTP/2, HTTP/3... | Có thể tái sử dụng hoặc mở kết nối khác phù hợp |
| Response cuối | Chưa biết | Không bảo đảm 2xx; có thể 3xx/4xx/5xx |

### Nếu client không theo redirect?

Một HTTP client được cấu hình tắt redirect hoặc không thể replay body có thể trả thẳng:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/uploads/42
~~~

cho code ứng dụng. **307/308 không buộc mọi client phải tự động tạo request thứ hai**. Ràng buộc bảo toàn method áp dụng **nếu user agent thực hiện automatic redirection**.

## 2. 307 Temporary Redirect: giữ method, đích tạm thời

**307 Temporary Redirect** thông báo tài nguyên tạm thời có thể được truy cập ở URI khác. Client nên tiếp tục sử dụng URI nguồn trong các yêu cầu tương lai, trừ khi có thông tin mới.

Ví dụ API tạm điều phối yêu cầu tới một vùng xử lý:

~~~http
POST /v1/uploads HTTP/1.1
Host: uploads.example.com
Content-Type: application/json

{"fileId":"f-42","size":500}
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v1/uploads-region-b
Cache-Control: no-store
Content-Length: 0
~~~

Một client theo redirect và có khả năng gửi lại content sẽ tiếp tục:

~~~http
POST /v1/uploads-region-b HTTP/1.1
Host: uploads.example.com
Content-Type: application/json

{"fileId":"f-42","size":500}
~~~

Ở đây:

- **307 là temporary:** URI nguồn **/v1/uploads** vẫn là điểm vào công khai ưu tiên.
- **Không chuyển POST thành GET:** không làm thay đổi kiểu thao tác của API.
- **Location** cung cấp URI đích.
- **no-store** minh họa một lựa chọn cache policy khi route đích thay đổi nhanh.

### 2.1. Khi nào 307 phù hợp?

- Một endpoint ghi dữ liệu được chuyển **tạm thời** trong một đợt vận hành, mà client phải giữ method.
- Upload request cần được gửi tới URI khác trong thời gian ngắn và **client đã được thiết kế hỗ trợ body replay**.
- Một API chuyển đường dẫn tạm trong quá trình rollout nhưng không muốn client đổi vĩnh viễn URI chính.

**Lưu ý:** Nếu gateway đã nhận một upload lớn, trả 307 muộn có thể khiến client phải tải lại toàn bộ tệp. Việc redirect hợp lệ về HTTP không tự bảo đảm đây là một thiết kế vận hành hiệu quả.

### 2.2. “Temporary” không có nghĩa chỉ vài giây

Một 307 có thể được triển khai trong nhiều giờ hoặc nhiều ngày của một đợt chuyển vùng. Nó vẫn là **temporary** nếu URI công khai cũ được coi là địa chỉ nên tiếp tục dùng.

### 2.3. 307 và 302 đều tạm thời, nhưng khác method

| Hành vi | **302 Found** | **307 Temporary Redirect** |
|---|---|---|
| URI nguồn | Tiếp tục là URI nên dùng về sau | Tiếp tục là URI nên dùng về sau |
| POST khi theo | User agent **có thể** đổi POST → GET | **Không được đổi POST** |
| PUT/PATCH | Cần kiểm chứng method policy của client; đừng dựa vào 302 để diễn đạt giữ method | Không được đổi method khi theo |
| Tình huống có body | Dễ gây nhầm lẫn nếu client chuyển method | Rõ về method nhưng cần khả năng phát lại content |
| Cache | Có thể cache khi được phép theo điều kiện HTTP | Có thể cache khi được phép theo điều kiện HTTP |

**Nếu mục đích là giữ method, 307 diễn đạt ý định rõ ràng hơn 302.**

## 3. 308 Permanent Redirect: giữ method, đích lâu dài

**308 Permanent Redirect** thông báo tài nguyên đã được gán URI mới mang tính lâu dài, đồng thời **không cho phép user agent tự đổi method** khi theo redirect.

Ví dụ migration API:

~~~http
PUT /api/v1/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "version-7"

{"status":"paid"}
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders/42
Content-Length: 0
~~~

Nếu client theo và content có thể replay, request mới vẫn là **PUT**:

~~~http
PUT /api/v2/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "version-7"

{"status":"paid"}
~~~

Đây là **ví dụ về ý định giữ request**. Trong hệ thống thực tế, **If-Match** với ETag/version ở API v1 chưa chắc có giá trị tại API v2. Redirect không tự chuyển đổi ETag, schema, authorization hoặc hợp đồng phiên bản API.

### 3.1. Khi nào 308 phù hợp?

- Chuyển **URI endpoint POST/PUT/PATCH/DELETE** lâu dài và đích mới vẫn hiểu cùng request contract.
- Thay đường dẫn API canonical khi bắt buộc **không thay đổi method**.
- Chuyển hostname/path lâu dài cho một tài nguyên mà request method cần được giữ.

### 3.2. Permanent không có nghĩa “bất biến vĩnh viễn”

Quản trị viên vẫn có thể đổi routing sau khi đã phát hành 308. Tuy nhiên, client, browser, proxy và CDN có thể cache hoặc ghi nhớ redirect này, khiến việc rollback phức tạp. Cần lập kế hoạch migration và cache trước khi công bố 308 cho lượng truy cập lớn.

### 3.3. 308 và 301 đều lâu dài, nhưng khác POST

| Hành vi | **301 Moved Permanently** | **308 Permanent Redirect** |
|---|---|---|
| Quan hệ URI | Lâu dài | Lâu dài |
| POST khi theo | User agent có thể chuyển POST → GET | Giữ POST |
| PUT/PATCH/DELETE | Không nên dựa vào 301 để diễn đạt bảo toàn request trong mọi client | Giữ nguyên method khi theo |
| Cache | Có thể cache/áp heuristic freshness theo điều kiện | Có thể cache/áp heuristic freshness theo điều kiện |
| Tình huống tiêu biểu | Đổi URL tài liệu chủ yếu GET | Migration endpoint có thao tác ghi |

**Nếu chuyển một API POST mà endpoint mới đòi POST, dùng 301 có thể khiến một số client gọi GET và nhận 405.** Nếu client cần giữ POST, 308 cho biết ý định rõ hơn.

## 4. Ma trận 301/302/303/307/308

Chọn status nên xét **hai trục**: quan hệ URI lâu dài hay tạm thời, và client có phải giữ method hay chuyển sang một request đọc kết quả.

| Status | Ý nghĩa chính | Có giữ method khi theo? | POST điển hình |
|---|---|---|---|
| **301** | Chuyển URI lâu dài | Không bảo đảm giữ POST | Có thể thành GET |
| **302** | Chuyển URI tạm thời | Không bảo đảm giữ POST | Có thể thành GET |
| **303** | Xem tài nguyên khác để nhận phản hồi gián tiếp | Không nhằm giữ request ghi | Thường GET tới kết quả |
| **307** | Chuyển URI tạm thời | **Có** | POST vẫn là POST |
| **308** | Chuyển URI lâu dài | **Có** | POST vẫn là POST |

~~~text
                     Muốn client gửi lại cùng method?
                                 |
                   +-------------+-------------+
                   |                           |
                  Có                          Không
                   |                           |
         URI mới lâu dài?               Muốn xem kết quả khác?
            /         \                    /       \
           Có         Không               Có        Không
           |            |                 |           |
          308          307               303      Cân nhắc 301/302
                                                     theo độ bền URL
~~~

**Đừng chọn 307/308 chỉ vì số lớn hơn hoặc vì muốn “redirect mạnh hơn”.** Nếu sau POST thành công bạn muốn browser GET trang biên nhận, **303** mới mô tả rõ ý định; 307/308 sẽ giữ POST, có thể gửi POST tới một route chỉ hỗ trợ GET.

### 4.1. 201 Created + Location không phải redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123}
~~~

201 nói rằng tài nguyên được tạo; Location có thể chỉ resource chính vừa tạo. Nó **không phải lệnh tự động gửi request mới**. Không thay 201 bằng 308 chỉ vì muốn có Location.

### 4.2. 304 Not Modified không phải đi tới URI mới

~~~http
HTTP/1.1 304 Not Modified
ETag: "v7"
~~~

304 phục vụ **cache validation**; không thuộc nhóm redirect sang target URI khác chỉ vì chữ số đầu là 3.

## 5. “Bảo toàn phương thức cùng nội dung” cần hiểu chính xác

Cụm từ **“bảo toàn method và content”** thường được dùng để nói về 307/308, nhưng cần tách ra ba vấn đề độc lập:

1. **Ràng buộc của status:** Khi tự động theo 307/308, user agent **MUST NOT** đổi request method theo ý muốn.
2. **Ngữ nghĩa của request mới:** Nếu mục đích là chuyển cùng một thao tác có content tới URI khác, client phải tạo request mới với nội dung thích hợp để giữ đúng ý nghĩa thao tác.
3. **Khả năng kỹ thuật:** Client có thể **không theo redirect** nếu content không thể phát lại, target bị cấm hoặc chính sách ngăn chuyển hướng.

Vì vậy, phát biểu **“307 luôn gửi lại body 100% trong mọi trường hợp” là sai**. Câu đúng là: **307/308 không cho phép tự đổi method khi theo; với request có content, việc thực sự gửi lại nội dung phụ thuộc khả năng tái tạo request và chính sách client.**

### 5.1. Method không được âm thầm biến thành GET

Nếu yêu cầu gốc:

~~~http
PATCH /profiles/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"displayName":"Lan"}
~~~

Server trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/profiles/42
~~~

Một client theo redirect **không được biến thành GET /v2/profiles/42** chỉ để tránh gửi body. Nếu không thể gửi PATCH tương ứng, client nên dừng/fail theo chính sách thay vì làm sai nghiệp vụ.

### 5.2. Giữ content về ngữ nghĩa không có nghĩa giữ nguyên toàn bộ bytes trên wire

Nếu request gốc mang chuỗi JSON, request mới cần biểu diễn content phù hợp với cùng thao tác. Nhưng một số yếu tố của thông điệp trên đường truyền có thể khác:

- HTTP/1.1 có thể dùng **Content-Length** hoặc cơ chế framing khác theo quy tắc áp dụng.
- HTTP/2/HTTP/3 truyền content qua framing riêng, không dùng request line hoặc chunked transfer coding như HTTP/1.1.
- Một số headers do client/proxy xây lại theo kết nối, URI và HTTP version.
- **Host** hoặc **:authority** thay đổi khi URI đích khác origin.

Do đó, **không so sánh byte-for-byte toàn bộ raw HTTP messages** để kết luận body đã được bảo toàn. Hãy so sánh **method, nội dung thực, content coding/metadata có ý nghĩa và hợp đồng nghiệp vụ**.

### 5.3. Những headers nào liên quan content?

| Header / field | Ý nghĩa | Khi theo 307/308 |
|---|---|---|
| **Content-Type** | Media type của content | Cần mô tả đúng content gửi lại |
| **Content-Encoding** | Content coding nếu có | Phải nhất quán với bytes/content coding thực |
| **Content-Length** | Độ dài content nếu được dùng | Phải đúng độ dài request mới; có thể được client tái tính |
| **Content-Digest** | Digest content theo field hiện hành nếu dùng | Cần đúng với content thực được gửi |
| **If-Match** | Điều kiện dựa trên validator của resource | Có thể cần đánh giá hợp đồng URI/ETag ở đích |
| **Authorization** | Credentials của request | Không tự sao chép sang origin ngoài chính sách |
| **Cookie** | Cookie phù hợp target | Tính lại theo Domain/Path/Secure/SameSite |
| **Host / :authority** | Authority của target | Phải tương ứng URI đích |

**Không có quy tắc “copy tất cả request headers”**. Giữ request method và content là một yêu cầu khác với việc mang nguyên credentials, hop-by-hop fields hoặc metadata gắn với origin trước đó.

### 5.4. Kiểm tra body bằng digest

Khi thử nghiệm, có thể dùng một digest như SHA-256 để kiểm tra body bytes mà endpoint đích thực sự nhận:

~~~text
Request A:
  PUT /old
  Body bytes SHA-256 = H

Response A:
  307 Location: /new

Request B:
  PUT /new
  Body bytes SHA-256 = H
~~~

Nếu cùng method và digest của body bytes bằng nhau, phép thử cho bằng chứng mạnh rằng **cùng nội dung bytes** đã tới đích trong tình huống test đó. Tuy nhiên:

- Server có thể cần kiểm tra **media type**, content encoding và các headers khác.
- Digest bằng nhau không chứng minh request chỉ được xử lý **một lần**.
- Không nên log body bí mật chỉ để so sánh; hash có thể hỗ trợ debug nhưng vẫn phải tuân chính sách dữ liệu.

### 5.5. Không tự bỏ body để “theo redirect cho thành công”

Một client tự viết kiểu:

~~~text
Nếu 3xx:
    nextUri = resolve(Location)
    send(GET, nextUri)
~~~

là sai với 307/308 nếu request gốc là POST/PUT/PATCH. Với request có content, cũng sai nếu:

~~~text
Nếu 307:
    nextUri = resolve(Location)
    send(POST, nextUri, emptyBody)
~~~

trong khi hợp đồng API yêu cầu payload gốc. Nếu body không còn khả dụng, hãy báo/đánh giá lỗi, cung cấp nguồn đọc lại hoặc dùng một protocol khác thay vì biến một thao tác có content thành thao tác rỗng.

## 6. Body replay: giới hạn kỹ thuật quan trọng nhất

Một HTTP client có thể tạo request body bằng nhiều nguồn:

| Nguồn body | Khả năng phát lại | Lưu ý |
|---|---|---|
| String/byte array còn trong bộ nhớ | Thường tái tạo được | Cẩn thận dữ liệu nhạy cảm và kích thước |
| File có thể mở lại | Có thể phát lại nếu file còn/không đổi, quyền đọc hợp lệ | Không mặc định file bất biến |
| Stream chỉ đọc một lần | Thường không phát lại được tự động | Cần supplier có thể tạo stream mới hoặc cách khác |
| Dữ liệu sinh trực tiếp từ thiết bị | Có thể không tái tạo được | Không nên tự động theo redirect ghi dữ liệu |
| Multipart body gồm file và field | Tùy implementation của multipart encoder | Boundary và content length có thể thay đổi giữa lần tạo |
| Publisher bất đồng bộ / reactive stream | Phụ thuộc khả năng subscribe lại và giữ nguyên dữ liệu | Cần kiểm thử client cụ thể |

### 6.1. Ví dụ stream một lần

~~~text
Client bắt đầu gửi POST /uploads
  - đọc lần lượt từng chunk từ camera / pipe
  - stream không hỗ trợ rewind

Server trả 307 Location: /uploads-new

Client:
  - không còn các chunks đã đọc
  - không thể tạo cùng body request ở đích mới
  - có thể không theo 307, trả response/error cho application
~~~

**Đây có thể là hành vi đúng**: không theo redirect còn tốt hơn gửi một payload sai hoặc âm thầm chuyển POST thành GET.

### 6.2. Expect: 100-continue giúp gì?

HTTP/1.1 có cơ chế:

~~~http
POST /uploads HTTP/1.1
Host: files.example.com
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 1000000
~~~

Client có thể chờ phản hồi trước khi gửi toàn bộ content. Server có thể trả 307 sớm, giúp client **tránh gửi body lớn tới URI cũ** trong một số trường hợp.

Nhưng:

- Không phải mọi proxy/server/client đều phối hợp y hệt.
- Có trường hợp content đã được gửi một phần trước khi 307 đến.
- 100 Continue không thay thế policy replay, redirect hoặc xác thực.

**Expect: 100-continue có thể giảm lãng phí băng thông, không bảo đảm loại bỏ mọi lần gửi trùng body.**

### 6.3. Request đã được xử lý một phần thì sao?

Khi một intermediary hoặc server trả 307, ứng dụng cần biết side effects ở endpoint cũ đã xảy ra hay chưa. Không được dùng 307 như lời hứa tự động rằng **request ban đầu chắc chắn không gây bất kỳ tác động nào**.

Một thiết kế tốt thường trả redirect **trước khi thực hiện thao tác nghiệp vụ**, nhưng client vẫn phải có chiến lược đối phó lỗi mạng, timeout hoặc trường hợp trạng thái request không rõ.

### 6.4. Phát lại tệp lớn và chi phí truyền tải

~~~text
Client upload 2 GB tới /upload
  -> gần xong
  -> server 307 tới /upload-node-2
  -> client phải upload lại 2 GB
~~~

307 không hề tiết kiệm băng thông trong flow này. Nếu bắt buộc redirect tới vị trí upload khác, nên cân nhắc:

- Client lấy **upload destination** hoặc pre-signed URL trước khi gửi dữ liệu lớn.
- Gateway route/forward nội bộ thay vì buộc client tải lại.
- Upload nhiều phần hoặc resumable upload protocol.
- Trả redirect sớm trước request body khi stack hỗ trợ.
- Phát hiện và xử lý client không hỗ trợ replay body.

### 6.5. Idempotency và replay là hai khái niệm khác nhau

**Replayable:** client có thể tái tạo method/content.

**Idempotent:** thực hiện nhiều lần cùng request có *tác động dự định* như một lần, theo ngữ nghĩa của thao tác; không có nghĩa không tạo log, không tính phí mạng hay không có mọi tác dụng phụ.

**Exactly-once nghiệp vụ:** một yêu cầu giao dịch chỉ tạo ra một kết quả thực về nghiệp vụ, thường cần cơ chế ở backend.

307/308 **không tự tạo idempotency**. Chúng chỉ xác định ngữ nghĩa redirect và method.

## 7. POST thanh toán, retry và nguy cơ tạo giao dịch trùng

Với một request quan trọng:

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Content-Type: application/json
Idempotency-Key: payment-request-42

{"amount":100000,"currency":"VND"}
~~~

Nếu server trả 307 hoặc 308, client có thể gửi POST tương ứng tới target mới. Nhưng để tránh **thu tiền hai lần**, cần trả lời thêm:

1. Endpoint đầu có thực sự chưa xử lý thanh toán?
2. Endpoint mới có cùng dữ liệu/idempotency store hay không?
3. Client có phát lại cùng key và cùng nội dung một cách hợp lệ không?
4. Khi request trước đã thành công nhưng response mất, server có nhận biết lần gửi lại không?
5. Có quyền chuyển thông tin thanh toán đến origin mới không?

### 7.1. Idempotency-Key không tự động có ý nghĩa với mọi API

**Idempotency-Key** trong ví dụ là một cơ chế cần **hợp đồng và triển khai thực tế của server**, không phải một hiệu ứng được 307/308 tự cung cấp. Một backend không hỗ trợ key có thể bỏ qua nó.

Khi dùng nhiều server hoặc vùng địa lý, hệ thống phải có chiến lược phân vùng, đồng bộ và phạm vi key. Không tự giả định hai origin sẽ nhận diện cùng một request.

### 7.2. Redirect và retry không giống nhau

| Khái niệm | Trigger | Request tiếp theo |
|---|---|---|
| **HTTP redirect** | Response 3xx + Location | URI mới do Location cung cấp, method theo status |
| **Retry** | Timeout/lỗi kết nối/chính sách ứng dụng | Có thể cùng URI, không nhất thiết có Location |
| **Replay** | Cần gửi lại content cho redirect hoặc retry | Phải có khả năng tái tạo content |

Một client có thể vừa xử lý redirect vừa retry khi lỗi mạng xảy ra ở một hop. Nếu không ghi trace và request ID, rất khó phân biệt **hai POST vì redirect** với **hai POST vì retry**.

### 7.3. PUT và DELETE không hoàn toàn “không có rủi ro”

PUT, DELETE được thiết kế là idempotent về **tác động dự định** theo HTTP Semantics. Nhưng:

- Có thể có kiểm soát phiên bản/ETag khác ở URI đích.
- Server có thể ghi audit log hoặc kích hoạt quy trình khác.
- Có thể có lỗi triển khai hoặc contract không đúng chuẩn.
- Replay vẫn tiêu tốn dữ liệu, kết nối và tài nguyên.

Vì thế, **giữ method không thay thế việc kiểm tra đúng endpoint và quyền xử lý**.

## 8. Tình huống nên dùng 303 thay vì 307/308

Giả sử server xử lý thành công POST tạo đơn rồi muốn browser hiển thị biên nhận:

~~~text
POST /orders
  -> tạo đơn #123
  -> 303 Location: /orders/123/receipt
GET /orders/123/receipt
  -> 200 OK
~~~

Đây là **Post/Redirect/Get (PRG)**. Nếu đổi 303 thành 307 hoặc 308:

~~~text
POST /orders
  -> 307 Location: /orders/123/receipt
POST /orders/123/receipt
  -> có thể 405 Method Not Allowed
~~~

Vì 307/308 giữ POST, chúng không tự phù hợp với trang biên nhận chỉ hỗ trợ GET.

**Quy tắc chọn:** Nếu client cần **thực hiện cùng thao tác ở URI khác**, cân nhắc 307/308. Nếu thao tác đã được xử lý và client cần **đọc kết quả**, cân nhắc 303.

## 9. Location: cách xác định chính xác URI đích

Status 307/308 quyết định **method có được đổi hay không**. Nhưng URI đích đến từ **Location**, và field này có thể chứa **URI reference** tuyệt đối hoặc tương đối.

Giả sử client gửi:

~~~text
PUT https://api.example.com/v1/orders/42?view=detail
~~~

Server trả **307** với một trong những Location sau:

| Location | URI đích sau resolution |
|---|---|
| **/v2/orders/42** | https://api.example.com/v2/orders/42 |
| **43** | https://api.example.com/v1/orders/43 |
| **../43** | https://api.example.com/v1/43 |
| **?view=summary** | https://api.example.com/v1/orders/42?view=summary |
| **//orders.example.net/v2/42** | https://orders.example.net/v2/42 |
| **https://other.example.net/order/42** | https://other.example.net/order/42 |
| **#section** | https://api.example.com/v1/orders/42?view=detail#section |

Các kết quả trên là **URI resolution**, không phải bảo đảm client sẽ theo Location. Đặc biệt với **Location: #section**, request HTTP mới nếu có sẽ không gửi fragment trong target; không nên tạo 307/308 chỉ đổi fragment cho thao tác ghi dữ liệu, vì dễ dẫn tới redirect tự tham chiếu hoặc logic không rõ ràng.

### 9.1. Base URI là URL của request ngay trước đó

~~~text
Request A: PUT https://api.example.com/old/42
Response A: 308 Location: /v2/orders/

Request B: PUT https://api.example.com/v2/orders/
Response B: 307 Location: 43

Request C: PUT https://api.example.com/v2/orders/43
~~~

Location ở response B được resolve theo **URI request B**, không phải request A. Nếu code tự viết vẫn dùng URI ban đầu sau nhiều hops, có thể gửi request sai path.

### 9.2. Dấu slash cuối làm đổi kết quả path tương đối

~~~text
Base:     https://example.com/api/orders
Location: next
Resolved: https://example.com/api/next

Base:     https://example.com/api/orders/
Location: next
Resolved: https://example.com/api/orders/next
~~~

Nếu client dùng 307/308 để gửi lại một **POST tạo resource**, tính sai path do slash cuối có thể gửi nội dung đến endpoint không đúng, thậm chí một endpoint có side effects khác.

### 9.3. Query-only Location thay toàn bộ query cũ

~~~text
Base:     https://example.com/tasks?type=export&page=1
Location: ?page=2
Resolved: https://example.com/tasks?page=2
~~~

Resolution hoạt động trên **query component**, không tự gộp các tham số. **type=export** không được giữ lại trừ khi Location bao gồm nó. Nếu query chứa authorization token hoặc thông tin nhạy cảm, không tự sao chép nó sang URI mới chỉ vì API muốn giữ method.

### 9.4. Fragment inheritance của HTTP 3xx

URL điều hướng có fragment:

~~~text
https://docs.example.com/old#install
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /new
~~~

Nếu Location không có fragment component, user agent phải xử lý như thể URI đích **kế thừa fragment** của reference đã được dùng để tạo request target, nếu có:

~~~text
https://docs.example.com/new#install
~~~

Nếu Location là **/new#overview**, fragment mới ghi đè fragment cũ. Nếu Location là **/new#**, fragment rỗng tường minh không kế thừa fragment cũ.

**Fragment không được gửi trong HTTP request target**. Vì vậy server không tự thấy **#install** từ request HTTP; đây là hành vi của user agent. Với redirect cross-origin, việc kế thừa fragment còn có thể ảnh hưởng dữ liệu mà JavaScript của trang đích đọc được.

### 9.5. Percent-encoding và dot segments

~~~text
Location: /files/a%2Fb
Location: /files/a/b
~~~

Hai reference này có thể mang ngữ nghĩa path khác nhau vì **%2F** là escaped slash còn **/** là separator thô. Không decode/re-encode URI tùy tiện trước khi kiểm tra quyền hoặc định tuyến.

~~~text
Base:      https://example.com/a/b/c
Location:  ../d
Resolved:  https://example.com/a/d
~~~

Đối với **..** là dot segment, URI resolution còn phải merge path và loại dot segments. **Không dùng phép nối chuỗi** giữa base URL và Location để tạo request mới.

### 9.6. Location thiếu hoặc sai cú pháp

Nếu response 307/308 không có Location usable, client không có URI đích để tự theo. Nó có thể trả response cho ứng dụng hoặc báo lỗi. **Không tự đoán URL đích**, và không biến request ghi dữ liệu thành GET chỉ để xử lý một response không hợp lệ.

## 10. Cache: 307 tạm thời và 308 lâu dài

Khác biệt về **permanent/temporary** có hệ quả quan trọng cho HTTP cache, khả năng ghi nhớ redirect và kế hoạch rollout.

### 10.1. 308 có thể được cache và có khả năng heuristic freshness

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders/42
Cache-Control: public, max-age=3600
Content-Length: 0
~~~

**max-age=3600** thể hiện freshness 3.600 giây theo quy tắc caching khi response đủ điều kiện. Ngoài ra, 308 thuộc nhóm status mà HTTP caching có thể áp dụng heuristic freshness trong những điều kiện thích hợp.

Do đó, một client/proxy có thể tái sử dụng redirect 308 mà không hỏi origin mỗi lần. **Permanent không nghĩa là cache mãi mãi**, nhưng 308 sai có thể tồn tại lâu trong browser/CDN và khó rollback.

### 10.2. 307 có thể được cache khi có freshness phù hợp

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /api/orders-region-b
Cache-Control: private, max-age=60
Content-Length: 0
~~~

Đây là redirect tạm thời, nhưng có thông tin freshness **60 giây**. Nó có thể được cache khi đáp ứng điều kiện HTTP caching; **temporary không đồng nghĩa không cache**.

Nếu URI đích được chọn dựa trên tình trạng node thay đổi nhanh:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /api/orders-node-b
Cache-Control: no-store
Content-Length: 0
~~~

**no-store** yêu cầu cache không lưu response, phù hợp trong những tình huống không muốn khách hàng tiếp tục dùng định tuyến cũ.

### 10.3. Cache status không được thay thế lựa chọn method

Nếu client nhận được một 308 từ cache khi truy cập URL cũ, nó vẫn cần xử lý ngữ nghĩa redirect và tạo request mới đúng method. Không được vì response đến từ cache mà tự đổi một POST thành GET.

Tuy nhiên, cache method/URI và khả năng lưu response cho POST có quy tắc riêng. **Không suy rằng một cache entry của GET có thể được dùng tùy tiện cho POST cùng path**, hoặc một CDN sẽ tự cache mọi response redirect của POST theo default.

### 10.4. Response redirect và response cuối là hai response

~~~text
PUT /v1/orders/42
    |
    | 308 Location: /v2/orders/42
    | Cache metadata của response 308 (nếu được phép)
    v
PUT /v2/orders/42
    |
    | 204 No Content
    v
Hoàn thành ở endpoint mới
~~~

**308 và 204 không phải một đối tượng cache**; target URI, method, headers và các điều kiện cache khác nhau. Từ một response 308 được cache không thể kết luận PUT cuối đã thành công hay được cache.

### 10.5. Vary và Location phụ thuộc request headers

Server có thể chọn nơi xử lý dựa trên header request như một đặc tính của sản phẩm/phiên bản:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/region-a/orders
Vary: X-Api-Region
Cache-Control: private, max-age=30
~~~

Khi response có điều kiện cache phù hợp, **Vary** có thể tác động đến việc chọn cached response cho các request có header khác nhau. Không dùng cache key chỉ theo path nếu Location thay đổi theo query, vùng xử lý, người dùng hoặc headers.

### 10.6. 308 và kế hoạch rollback

Giả sử phát hành nhầm:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://wrong.example.net/orders
~~~

Ngay khi origin được sửa, một số cache/client vẫn có thể nhớ redirect cũ. Đối với API có POST, hậu quả còn nghiêm trọng hơn GET đọc tài liệu: client có thể gửi dữ liệu đến host không mong muốn.

Trước khi rollout 308, cần kiểm tra URI target, cache headers, DNS/TLS, policy cross-origin, khả năng hỗ trợ của clients và kế hoạch rollback/duy trì endpoint mới.

## 11. 307/308 với HTTP/1.1, HTTP/2 và HTTP/3

Ngữ nghĩa redirect là một phần của **HTTP Semantics**, áp dụng bất kể cách HTTP message được mã hóa trên kết nối.

### 11.1. Request HTTP/1.1

~~~http
POST /v1/uploads HTTP/1.1
Host: files.example.com
Content-Type: application/json

{"fileId":"f-42"}
~~~

Response HTTP/1.1:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/uploads
Content-Length: 0
~~~

### 11.2. Request HTTP/2

Trong HTTP/2, target và method thường được biểu diễn bằng pseudo-headers:

~~~http
:method: POST
:scheme: https
:authority: files.example.com
:path: /v2/uploads
content-type: application/json

{"fileId":"f-42"}
~~~

Một client theo 307/308 phải giữ method ở mức HTTP semantics, nhưng framing transport của HTTP/2 **không giống** HTTP/1.1. HTTP/3 dựa trên QUIC cũng dùng cùng ý nghĩa status/method.

### 11.3. Kết nối có thể thay đổi

Nếu Location chuyển hostname/port hoặc scheme, client có thể cần:

1. Resolve hostname bằng DNS.
2. Thiết lập hoặc tái sử dụng kết nối được phép theo origin/connection pooling policy.
3. Thực hiện TLS handshake và kiểm tra certificate nếu dùng HTTPS.
4. Chọn phiên bản HTTP/giao thức truyền được hỗ trợ.
5. Tạo HTTP request mới với method và content phù hợp.

**307/308 không yêu cầu giữ nguyên TCP connection, HTTP version, chunk boundaries hoặc cách truyền DATA frames.** Điều cần giữ là ngữ nghĩa request khi theo redirect.

## 12. Reverse proxy và gateway: redirect khác với chuyển tiếp nội bộ

Một hệ thống đặt sau gateway có thể có:

~~~text
Public URL:   https://api.example.com/v1/uploads
Upstream URL: http://upload-service:8080/uploads
~~~

Nếu backend trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: http://upload-service:8080/uploads-region-b
~~~

thì client Internet có thể không phân giải được hostname **upload-service** và không truy cập được port 8080. Server đã tạo một **URI nội bộ**, không phải URI public phù hợp cho client.

### 12.1. Location phải được xây theo public contract

Nếu gateway công bố tài nguyên ở prefix **/v1**, Location phù hợp có thể là:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v1/uploads-region-b
~~~

Client resolve:

~~~text
https://api.example.com/v1/uploads-region-b
~~~

Ngược lại, nếu backend trả **Location: /uploads-region-b**, client sẽ resolve thành **https://api.example.com/uploads-region-b**. URI đó có thể sai route do thiếu **/v1**, dù status 307 và method của request tiếp theo đều đúng.

### 12.2. Forwarded metadata cần được tin cậy có điều kiện

Proxy có thể gửi:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Những giá trị này có thể giúp backend tạo absolute URL/public prefix, nhưng chỉ được tin khi **proxy đáng tin cậy kiểm soát, lọc/ghi đè headers từ client**.

Nếu một người dùng tự cung cấp **X-Forwarded-Host: attacker.example**, ứng dụng không nên lấy nó làm cơ sở tạo Location nhạy cảm. Đây là nguy cơ **host header injection/open redirect**.

### 12.3. Vòng lặp HTTPS khi proxy terminate TLS

~~~text
Browser HTTPS /upload
  -> Gateway terminate TLS
  -> Backend nhận HTTP /upload
  -> Backend thấy "http", trả 308 Location HTTPS /upload
  -> Browser lại gọi HTTPS /upload
  -> Gateway lại chuyển HTTP /upload
  -> ...
~~~

Loop xảy ra vì backend **nhận diện sai scheme public**, không phải vì HTTP 308 có vấn đề. Đổi 308 thành 307 không sửa nguyên nhân; có thể chỉ thay đổi behavior caching.

### 12.4. Proxy routing có thể hiệu quả hơn client redirect

Giả sử gateway đã nhận 800 MB request body. Nếu trả 307, client có thể phải upload lại tới origin khác. Trong một số hệ thống, tốt hơn nên:

- Chọn upstream **trước khi** proxy đọc/đẩy toàn bộ body.
- Forward request nội bộ mà không buộc client tạo HTTP request thứ hai.
- Trả URI upload session/pre-signed URL **trước khi bắt đầu upload lớn**.
- Dùng resumable upload nếu cần chuyển máy chủ giữa chừng.

**Client redirect không thay thế reverse proxy routing**. Chúng khác nhau về luồng dữ liệu, latency và nơi chính sách bảo mật được thực thi.

### 12.5. Cẩn thận với canonical slash trên POST

Giả sử middleware trả:

~~~text
POST /orders  -> 308 Location: /orders/
~~~

Điều này bảo toàn POST tốt hơn 301 nếu muốn canonicalize URL có dấu slash cuối. Nhưng client vẫn phải theo 308 và phát lại body; vì vậy một hợp đồng API chấp nhận cả hai URI hoặc trả hướng dẫn chính xác cho client có thể tránh thêm vòng mạng.

## 13. Bảo mật: giữ content không đồng nghĩa được phép gửi content đi bất cứ đâu

Một 307/308 có thể chuyển request sang **host, scheme hoặc port mới**. Với POST/PUT/PATCH có body, rủi ro **rò rỉ dữ liệu** thường lớn hơn một GET đơn giản.

### 13.1. Cùng origin và khác origin

Origin của URI HTTP(S) dựa trên bộ **(scheme, hostname, effective port)**:

| Base | Location sau resolution | Cùng origin? |
|---|---|---|
| https://api.example.com/old | https://api.example.com/new | Có |
| https://api.example.com/old | https://api.example.com:443/new | Có |
| https://api.example.com/old | https://api.example.com:8443/new | Không |
| https://api.example.com/old | https://auth.example.com/new | Không |
| https://api.example.com/old | http://api.example.com/new | Không |

Nếu một POST chứa JSON cá nhân nhận:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example.net/ingest
~~~

thì client không nên tự động gửi lại content đến origin mới nếu chính sách của ứng dụng không cho phép. **Giữ method là yêu cầu ngữ nghĩa khi theo, không phải quyền bỏ qua security policy để gửi dữ liệu**.

### 13.2. Authorization và API keys

Request đầu:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
Content-Type: application/json

{"item":"BOOK-42"}
~~~

Nếu response 307 Location tới hostname ngoài, không được tùy tiện copy:

~~~http
Authorization: Bearer <token>
~~~

sang host mới. Nhiều HTTP clients có cơ chế bỏ hoặc điều chỉnh credentials khi cross-origin redirect, nhưng **behavior cụ thể cần được kiểm chứng với thư viện và cấu hình đang dùng**.

### 13.3. Cookies và SameSite

Browser tính cookies của request mới theo URL đích, Domain, Path, Secure, SameSite và các chính sách liên quan. Một cookie host-only của **api.example.com** không tự gửi đến **other.example.net**.

Nếu Location đổi từ HTTPS sang HTTP, cookie **Secure** không được gửi qua kết nối không an toàn theo cookie policy. Redirect có thể dẫn đến **401 Unauthorized** hoặc luồng login khác, không phải vì 307 “mất body”.

### 13.4. HTTPS → HTTP là downgrade

~~~http
HTTP/1.1 308 Permanent Redirect
Location: http://api.example.com/v2/orders
~~~

Nếu client theo, hop mới dùng HTTP không được TLS bảo vệ theo cách HTTPS bảo vệ. Browser/Java clients có thể từ chối hoặc nâng cấp theo HSTS/policy.

Không dùng 307/308 để chuyển payload nhạy cảm sang HTTP. Một HTTP client an toàn cần explicit policy về scheme và downgrade.

### 13.5. CORS và Fetch trong browser

Trong browser, JavaScript **fetch()** còn phải tuân thủ **Fetch redirect mode** và CORS. Một POST/PATCH có thể kích hoạt preflight; nếu gặp 307/308 sang origin khác, browser có thể:

- Từ chối theo redirect do chính sách.
- Không gửi request mới nếu request body streaming không thể replay.
- Chặn JavaScript đọc response cuối do CORS.

Việc server đã trả 307 hợp lệ **không buộc browser phải bỏ qua CORS hoặc preflight**.

### 13.6. Open redirect và dấu // ở đầu

Một server cho phép user đưa giá trị **next** vào Location:

~~~text
POST /submit?next=//untrusted.example.net/ingest
~~~

Sau đó server trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: //untrusted.example.net/ingest
~~~

Với base HTTPS, URI đích là **https://untrusted.example.net/ingest**. Nếu client theo và replay POST body, dữ liệu có thể đến host không tin cậy.

Để tránh open redirect:

1. Parse/resolve Location hoặc input **next** thành URI hoàn chỉnh.
2. Kiểm tra scheme, hostname, effective port, path theo allowlist.
3. Ưu tiên đường dẫn nội bộ được xác thực; không chỉ kiểm tra chuỗi **startsWith("/")** vì **//** đổi authority.
4. Không tin userinfo trong URI: **https://trusted.example@other.example/** có host thực là **other.example**.
5. Không redirect request có nội dung nhạy cảm đến một origin ngoài hợp đồng.

### 13.7. SSRF qua redirect chain

Một backend tải URL do user nhập:

~~~text
POST https://public.example.net/submit
  -> 307 Location: http://internal-service.local/admin
  -> (client có thể gửi lại POST với body tới mạng nội bộ)
~~~

Nếu backend chỉ kiểm tra URL đầu rồi auto-follow mọi redirect, attacker có thể khai thác **Server-Side Request Forgery**. Phải kiểm tra **mỗi URL sau redirect và địa chỉ kết nối thực tế**, scheme, host, port, DNS, IP ranges theo chính sách; giới hạn redirect hops và timeout.

Với 307/308, SSRF còn có thể dẫn tới **gửi lại body**, không chỉ đọc một URL nội bộ. Cần xem xét cả phương thức được phép và quyền truy cập của nội dung.

### 13.8. CSRF không được giải quyết bởi redirect

Nếu browser bị lừa gửi POST tới endpoint dùng session cookie, server trả 307 không làm request POST ban đầu trở thành an toàn. CSRF protection phải được áp tại endpoint ghi dữ liệu, có thể gồm CSRF tokens, cookie policies và kiểm tra quyền phù hợp.

### 13.9. Fragment inheritance và token

Với redirect 3xx, một fragment có thể được kế thừa khi Location không có fragment component, kể cả chuyển sang origin khác. Fragment không tự gửi trong HTTP request target, nhưng JavaScript của trang đích có thể đọc nó.

**Không đặt bí mật trong fragment** với giả định redirect không thể đưa fragment đó sang một trang khác.

## 14. Phản hồi lỗi và trường hợp không nên redirect

Một request không thành công **không tự động có nghĩa nên trả 307/308**.

| Tình huống | Status nên cân nhắc theo contract |
|---|---|
| Upload thành công ở URI hiện tại | **200**, **201** hoặc **204** phù hợp |
| Validation thất bại | **400** hoặc **422** theo contract |
| Resource không tồn tại | **404** |
| Method không được hỗ trợ | **405 Method Not Allowed**, thường kèm Allow |
| Chưa có quyền truy cập | **401/403** theo nghĩa cụ thể |
| Dịch vụ tạm thời không sẵn sàng | **503** + Retry-After nếu phù hợp |
| URI chuyển tạm thời, cần giữ method | **307** |
| URI chuyển lâu dài, cần giữ method | **308** |
| POST thành công và muốn GET biên nhận | **303** |

### 14.1. 503 không đồng nghĩa 307

Nếu server không có endpoint thay thế để xử lý cùng request:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
~~~

có thể diễn đạt tình trạng bảo trì tốt hơn một 307 trỏ đến route không xử lý được. Client cần hiểu liệu nên thử lại sau khoảng thời gian hay chuyển request tới URI mới.

### 14.2. 405 sau redirect có thể là mismatch contract

~~~text
POST /old
  -> 308 Location: /new
POST /new
  -> 405 Allow: GET
~~~

Không phải 308 đổi method sai; chính **endpoint /new chỉ hỗ trợ GET**. Nếu business intent là đọc kết quả, cân nhắc 303; nếu intent là chuyển POST, endpoint mới phải được xây để nhận POST.

### 14.3. 401/403 ở đích mới

Khi redirect sang origin khác, credentials có thể không hợp lệ hoặc không được gửi. Một **401/403** sau 307/308 có thể là hệ quả của authentication/authorization mới, không phải lỗi URI resolution hay body replay.

## 15. Spring MVC: tạo server kiểm tra method và body sau redirect

Một cách học hiệu quả là tạo endpoint đầu trả **307 hoặc 308**, rồi để endpoint đích phản hồi **method, số byte và SHA-256 của body** mà nó nhận được.

Ví dụ dưới đây dùng **Java 17+**, **Spring Boot 3/Spring MVC** và một ứng dụng web đã có dependencies phù hợp.

### 15.1. Controller minh họa

~~~java
import java.net.URI;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PreserveMethodRedirectController {

    @RequestMapping(
        path = "/demo/start-307",
        method = {
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH
        }
    )
    public ResponseEntity<Void> temporary() {
        return ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/demo/target"))
            .build();
    }

    @RequestMapping(
        path = "/demo/start-308",
        method = {
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH
        }
    )
    public ResponseEntity<Void> permanent() {
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT)
            .location(URI.create("/demo/target"))
            .build();
    }

    @RequestMapping(
        path = "/demo/target",
        method = {
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH
        },
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public Map<String, Object> target(
        HttpServletRequest request,
        @RequestBody(required = false) byte[] body
    ) throws NoSuchAlgorithmException {
        byte[] bytes = (body == null) ? new byte[0] : body;
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(bytes);

        return Map.of(
            "methodReceived", request.getMethod(),
            "bytesReceived", bytes.length,
            "sha256", HexFormat.of().formatHex(digest)
        );
    }
}
~~~

Đây là **demo đọc nội dung và trả digest**, không phải API upload/đặt hàng thật. Không có database, authorization, CSRF configuration, giới hạn upload hoặc xử lý giao dịch. Trên production, không dùng một handler nhận byte array vô hạn như ví dụ này cho file lớn; phải giới hạn kích thước và dùng streaming/storage phù hợp.

Annotation **@RequestMapping** trên mỗi endpoint khai báo tường minh các method được phép thử. Nhờ đó, người học có thể kiểm tra riêng POST, PUT và PATCH sau redirect, thay vì chỉ thử GET.

### 15.2. Dùng curl gửi POST qua 307

Khi Spring demo chạy tại localhost:8080:

~~~bash
curl -L -v \
  -H 'Content-Type: text/plain' \
  --data-binary 'hello' \
  'http://localhost:8080/demo/start-307'
~~~

Một trace dự kiến:

~~~text
> POST /demo/start-307 HTTP/1.1
> Content-Type: text/plain
>
> hello

< HTTP/1.1 307 Temporary Redirect
< Location: /demo/target

> POST /demo/target HTTP/1.1
> Content-Type: text/plain
>
> hello

< HTTP/1.1 200 OK
< Content-Type: application/json
~~~

Response JSON đích sẽ cho biết **methodReceived = POST**, **bytesReceived = 5** và digest của **hello**. Đây là **kỳ vọng minh họa**, không phải kết quả của một lệnh đã chạy.

### 15.3. Đổi 307 thành 308

~~~bash
curl -L -v \
  -H 'Content-Type: text/plain' \
  --data-binary 'hello' \
  'http://localhost:8080/demo/start-308'
~~~

Nếu curl theo redirect được phép và body có thể replay, endpoint đích cũng nhận **POST** với nội dung **hello**. Khác biệt quan trọng giữa hai phép thử không nằm ở method/body, mà ở **307 tạm thời** và **308 lâu dài**.

### 15.4. Thử PUT qua redirect

~~~bash
curl -L -v \
  -T sample.txt \
  'http://localhost:8080/demo/start-307'
~~~

**-T** khiến curl thực hiện upload bằng phương thức phù hợp (thông thường là PUT cho HTTP). Để thử, cần có tệp **sample.txt** mà bạn tạo trong môi trường của mình.

Khi theo 307, endpoint đích phải nhận **PUT**, và content phụ thuộc nội dung của tệp. Không thể ghi sẵn digest nếu chưa biết file thực tế.

### 15.5. Kiểm tra PATCH

~~~bash
curl -L -v \
  -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"displayName":"Lan"}' \
  'http://localhost:8080/demo/start-308'
~~~

Vì PATCH cần đặt custom method trong một số cú pháp curl thông dụng, ví dụ này dùng **-X PATCH** có chủ đích. Khi debug, hãy quan sát **request line thực tế** và body ở từng hop; không suy ra behavior chỉ từ command flags.

### 15.6. Nếu client dừng ở response 307/308

Không phải mọi client sẽ theo. Nếu bạn bỏ **-L**:

~~~bash
curl -i \
  --data-binary 'hello' \
  'http://localhost:8080/demo/start-307'
~~~

bạn sẽ quan sát **response 307 với Location** thay vì nhận JSON từ endpoint đích, trong trường hợp demo server đang chạy và trả response như mô tả. Đây không phải lỗi của server: client chưa được yêu cầu follow.

### 15.7. Bảo toàn body không đồng nghĩa bảo toàn Authorization

Nếu thay URI đích thành một hostname khác, test server ở đó có thể nhận **method/body** mà không được nhận **Authorization** của origin cũ. Đây là behavior có thể hợp lý về bảo mật. Không thêm credentials thủ công cho mọi redirect chỉ để “làm bài kiểm tra pass”.

## 16. Java HttpClient: follow redirect và khả năng phát lại content

Java **java.net.http.HttpClient** cung cấp redirect policy và BodyPublisher. Cần phân biệt:

- **Redirect.NEVER/NORMAL/ALWAYS:** client có tự theo redirect hay không, trong phạm vi policy.
- **BodyPublisher:** cách content được cung cấp cho request và khả năng tái tạo content khi cần.
- **response.uri()/previousResponse():** thông tin để quan sát request-response chain.

### 16.1. Không tự theo redirect để đọc status gốc

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class InspectRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/start-307")
            )
            .header("Content-Type", "text/plain")
            .POST(HttpRequest.BodyPublishers.ofString("hello"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = response.uri().resolve(location);
                System.out.println("Location: " + location);
                System.out.println("URI next: " + next);
            });
    }
}
~~~

Nếu server demo trả 307, Java client với **Redirect.NEVER** dừng ở response đó. **URI.resolve() chỉ tính URI đích**, không tự gửi POST mới hoặc quyết định có được phép gửi lại body không.

### 16.2. Bật tự động follow

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class FollowRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/start-308")
            )
            .timeout(Duration.ofSeconds(15))
            .header("Content-Type", "text/plain")
            .POST(HttpRequest.BodyPublishers.ofString("hello"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());
        System.out.println("Final body: " + response.body());
        response.previousResponse().ifPresent(previous ->
            System.out.println(
                "Previous status: " + previous.statusCode()
            )
        );
    }
}
~~~

Đoạn code có request mạng tới **localhost:8080**, cần chạy demo server để thử. **BodyPublishers.ofString("hello")** cung cấp content từ một string dễ tái tạo trong ví dụ, nhưng bạn vẫn phải xác minh behavior auto-follow với Java version/client cụ thể.

| Redirect policy | Ý nghĩa |
|---|---|
| **NEVER** | Không tự động theo redirects |
| **NORMAL** | Theo redirects theo policy Java, không theo HTTPS → HTTP |
| **ALWAYS** | Cho phép chính sách rộng hơn, nhưng vẫn có các ràng buộc thư viện/protocol |

**ALWAYS không có nghĩa** bỏ kiểm tra TLS, bỏ giới hạn redirect hoặc tự gửi lại mọi stream chỉ đọc một lần.

### 16.3. BodyPublisher đọc từ nguồn không thể tạo lại

~~~java
import java.io.InputStream;
import java.net.http.HttpRequest;

// Minh họa ý tưởng: một stream chỉ được trả đúng một lần.
InputStream oneShot = obtainOneShotStream();
HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofInputStream(() -> oneShot);
~~~

Đoạn trên **không phải chương trình độc lập có thể chạy ngay** vì **obtainOneShotStream()** là placeholder. Nó minh họa thiết kế nguy hiểm: supplier luôn trả **cùng một stream**, vốn có thể đã được đọc hết khi redirect xảy ra.

Một supplier được thiết kế tốt cho nội dung có thể replay cần **tạo nguồn đọc mới cho mỗi lần gọi khi cần**, ví dụ mở lại một file ổn định. Tuy nhiên, mở lại file cũng đòi hỏi file còn tồn tại và **nội dung không thay đổi** trong lúc gửi.

### 16.4. BodyPublishers.ofFile()

Java có API gửi content từ file:

~~~java
import java.net.http.HttpRequest;
import java.nio.file.Path;

HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofFile(
        Path.of("sample.txt")
    );
~~~

Khả năng phát lại thực tế phụ thuộc HTTP client, quyền truy cập và nguồn dữ liệu. Không tự hứa rằng mọi file-backed upload sẽ thành công sau bất kỳ chuỗi redirects nào.

### 16.5. Kiểm tra request thực ở server đích

Đừng chỉ xem:

~~~text
Final status: 200
Final URI: /demo/target
~~~

để khẳng định POST và body được giữ. Hãy kiểm tra JSON từ endpoint đích:

~~~json
{
  "methodReceived": "POST",
  "bytesReceived": 5,
  "sha256": "..."
}
~~~

Với cùng input body, có thể tính SHA-256 ở client rồi đối chiếu giá trị trả về. Dấu **...** trong ví dụ là placeholder; không phải digest thật.

### 16.6. Khi phải xử lý redirect thủ công

Một client thủ công cần:

1. Kiểm tra status thực là **307/308** và Location hợp lệ.
2. Resolve Location theo **URI request của hop hiện tại**.
3. Xác định origin/scheme/port mới được phép hay không.
4. Chỉ theo nếu có thể giữ **method** và tái tạo content phù hợp.
5. Không sao chép toàn bộ Authorization/Cookie/hop-by-hop headers.
6. Giới hạn hops/timeouts, phát hiện loop.
7. Kiểm tra SSRF ở từng hop nếu URL do user hoặc nguồn ngoài kiểm soát.
8. Quan sát response mới; không mặc định thành công chỉ vì client đã theo 308.

## 17. Browser fetch() và 307/308

Đối với JavaScript trong browser, redirect do **Fetch Standard** xử lý. Một browser không được tự đổi method khi theo 307/308 theo ngữ nghĩa redirect, nhưng **việc request có thực sự được gửi lại hay không** còn phụ thuộc redirect mode, CORS, body và các chính sách trình duyệt.

### 17.1. Fetch thông thường với body string

~~~javascript
const response = await fetch("/demo/start-307", {
  method: "POST",
  headers: { "Content-Type": "text/plain" },
  body: "hello",
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
~~~

Trong một ứng dụng demo cùng origin, nếu server trả 307 Location **/demo/target**, body có thể phát lại và browser theo redirect, endpoint đích sẽ nhận **POST** cùng nội dung cần gửi.

**fetch() không tự chuyển trang hoặc cập nhật thanh địa chỉ**. Nó thực hiện request mạng và trả response cho JavaScript; khác với một form navigation hoặc link click làm thay đổi tài liệu.

### 17.2. Streaming request body có thể khiến redirect không theo được

Browser Fetch có quy tắc nghiêm ngặt đối với request body streaming. Trong một số trường hợp request body dạng stream **không thể phát lại**, Fetch sẽ từ chối redirect thay vì âm thầm tạo POST mới không có body.

Đừng suy từ việc một string body nhỏ theo 307 thành công rằng **mọi upload streaming trong browser cũng follow được**.

### 17.3. redirect: "manual"

~~~javascript
const response = await fetch("/demo/start-308", {
  method: "POST",
  body: "hello",
  redirect: "manual"
});
~~~

Trong browser, manual redirect có thể hiện ra với JavaScript dưới dạng **opaqueredirect**; code không thể mặc định đọc **Location** từ response.headers như một Java backend client dùng Redirect.NEVER.

### 17.4. redirect: "error"

~~~javascript
await fetch("/demo/start-307", {
  method: "POST",
  body: "hello",
  redirect: "error"
});
~~~

Trong chế độ này, browser không tự đưa request tới Location; khi gặp redirect, request có thể thất bại theo quy tắc Fetch. Đây có thể là một lựa chọn phù hợp khi app không chấp nhận thay đổi target URI.

### 17.5. CORS và preflight

Một POST JSON cross-origin có thể tạo request **OPTIONS preflight**. Nếu server sau đó trả 307 tới origin khác, cần phân biệt:

~~~text
OPTIONS /api/upload  (preflight nếu cần)
POST    /api/upload  (request ứng dụng)
307    Location: https://other.example.net/api/upload
POST    /api/upload  (nếu browser cho phép theo)
~~~

**OPTIONS không phải method biến đổi từ POST do 307**; nó là một trao đổi CORS. Browser có thể không theo redirect nếu CORS/Fetch policy hoặc body streaming không cho phép.

### 17.6. Đừng kiểm tra an toàn chỉ sau khi fetch đã redirect

~~~javascript
if (response.redirected) {
  console.log("Request đã qua redirect");
}
~~~

Thuộc tính **response.redirected** được biết **sau khi** Fetch đã xử lý chuyển hướng thành công. Không dùng nó làm biện pháp duy nhất để chặn POST data tới một origin ngoài chính sách, vì request mới có thể đã được gửi. Cần kiểm soát đích/redirect mode ngay từ trước.

## 18. Bảng chẩn đoán và chiến lược kiểm thử

Một redirect có thể đúng status nhưng sai URI, body, policy, auth hoặc kết nối.

### 18.1. Triệu chứng thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng khắc phục |
|---|---|---|
| POST thành GET ở đích | Server dùng 301/302/303 hoặc client có logic riêng | Chọn **307/308** nếu cần giữ POST |
| 307 trả về cho app thay vì tự theo | Client tắt auto-follow | Xem redirect policy, không giả định luôn follow |
| Upload dừng ở 307 | Stream không replayable | Dùng nguồn body phát lại được hoặc thiết kế upload khác |
| Target nhận POST nhưng body rỗng | Client tự follow sai hoặc publisher hết dữ liệu | Xác minh body bytes, sửa redirect client |
| Target nhận PUT nhưng 405 | Endpoint mới không hỗ trợ PUT | Sửa contract/route, không đổi PUT thành GET |
| 308 bị ghi nhớ lâu | Cache/client đã lưu permanent redirect | Kiểm tra Cache-Control, CDN, browser cache, rollback |
| 307 tạm vẫn cache | Response có explicit freshness hoặc cấu hình cache | Xem cache policy và điều kiện HTTP |
| Location tới hostname nội bộ | Backend tạo URI từ upstream host | Dùng public base URL hoặc proxy metadata đáng tin |
| Thiếu prefix **/v1/** | Reverse proxy rewrite path | Tạo Location theo public path |
| Redirect loop | Slash policy, scheme HTTPS/proxy, 2 route đối nghịch | Ghi từng hop và sửa các rule mâu thuẫn |
| Token bị gửi sang origin lạ | Tự copy Authorization/headers | Áp credential policy theo origin |
| CORS error sau redirect | Origin mới bị Fetch/CORS chặn | Kiểm tra preflight, response CORS headers, policy |
| HTTPS → HTTP bị chặn | Client ngăn downgrade | Sửa Location dùng HTTPS phù hợp |
| Double charge | POST replay/retry thiếu idempotency | Thiết kế idempotency và nghiệp vụ chống trùng |
| Request tốn băng thông gấp đôi | 307 được gửi quá muộn sau upload lớn | Redirect sớm hoặc proxy route nội bộ |
| 404 sau redirect | URI resolution sai hoặc resource chưa tồn tại | Kiểm tra target URI sau resolution |
| 201 có Location bị follow như redirect | Client gộp mọi Location thành 3xx | Kiểm tra status trước khi follow |
| GET chỉ khác fragment | Fragment không vào request target | Kiểm tra fragment inheritance ở client |

### 18.2. Thu thập trace cho từng hop

Một trace gọn:

~~~text
requestId       = f42...
hop             = 1
method          = POST
requestUri      = https://api.example.com/v1/uploads
bodyBytes       = 1024
bodySha256      = ...
status          = 307
locationRaw     = /v2/uploads
resolvedUri     = https://api.example.com/v2/uploads

hop             = 2
method          = POST
requestUri      = https://api.example.com/v2/uploads
bodyBytes       = 1024
bodySha256      = ...
status          = 201
~~~

Nếu body digest và số byte tương ứng cùng method, trace gợi ý payload đã được phát lại đúng trong phép thử. Nhưng vẫn phải kiểm tra **content type, auth, outcome và idempotency**.

**Không log raw Authorization, Cookie, password, token, dữ liệu cá nhân hoặc toàn bộ file upload**. Digest/log metadata cũng cần phù hợp chính sách an toàn của hệ thống.

### 18.3. Một ma trận test tối thiểu

| Phép thử | Đầu vào | Điều cần xác minh |
|---|---|---|
| POST + 307 | String body nhỏ | Target nhận **POST** và body đúng |
| POST + 308 | String body nhỏ | Target nhận **POST** và body đúng |
| PUT + 307 | File có thể đọc lại | Target nhận PUT và content phù hợp |
| PATCH + 308 | JSON merge patch | Target nhận PATCH, content type phù hợp |
| POST + 302 | String body | Quan sát client có đổi GET không để so sánh |
| POST + 303 | Body form | Đích là retrieval request, không phát lại POST |
| POST + 307 | One-shot stream | Quan sát client từ chối/fail hoặc hành vi đặc thù |
| POST + 307 | Cross-origin | Credentials/body có được phép gửi không |
| POST + 308 | Host mới | DNS/TLS/auth và cache behavior |
| PUT + redirect loop | Hai Location qua lại | Client giới hạn redirects |
| POST + Location sai | Relative path/query | URI sau resolution có đúng không |
| Upload lớn | 307 sớm/muộn | Băng thông, timeouts và khả năng replay |

### 18.4. Quy trình quyết định có nên theo redirect

~~~text
Response có status 307 hoặc 308?
                |
                v
Location hợp lệ và resolve được?
         /              \
       Không            Có
         |               |
    Không follow         v
                  Scheme/host/port được phép?
                       /            \
                     Không          Có
                       |             |
                 Không follow         v
                               Method giữ nguyên được?
                                 /           \
                               Không         Có
                                 |            |
                            Không follow       v
                                      Body có thể replay?
                                         /       \
                                       Không     Có
                                         |        |
                                   Không follow   v
                                          Gửi request mới
                                          với headers phù hợp
                                               |
                                               v
                                          Xem response mới
~~~

Đây là checklist cho một HTTP client có chính sách rõ ràng, không phải thuật toán bắt buộc phải tự viết từ đầu trong mọi ứng dụng.

### 18.5. Không kết luận từ response cuối một mình

Ví dụ client nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

Sau một chuỗi redirects, chỉ status cuối **200** không chứng minh rằng:

- POST đã được giữ;
- file upload có đủ số byte;
- body không gửi tới host ngoài;
- request chỉ tạo một giao dịch;
- response 308 ban đầu không được cache.

Hãy kiểm tra **method và content ở target**, status/Location của từng hop, auth, TLS và kết quả nghiệp vụ.

## 19. Bài tập thực hành có đáp án

Các bài dưới đây dựa trên ngữ nghĩa HTTP 307/308 và những phép thử client-server có thể thực hiện. Khi đề ghi **“nếu client theo”**, giả sử redirect được chính sách cho phép và body có khả năng phát lại, trừ trường hợp bài tập yêu cầu xem xét giới hạn đó.

### Bài 1 — Nhận diện 307

Một PUT cần tạm chuyển từ **/uploads/42** sang **/storage/42** và phải giữ PUT. Status nào phù hợp hơn: 302 hay 307?

**Đáp án:** **307 Temporary Redirect**. Nó thông báo target tạm thời và không cho phép tự đổi request method khi client theo.

### Bài 2 — Nhận diện 308

API POST **/v1/orders** được thay bằng **/v2/orders** lâu dài, và endpoint mới chỉ chấp nhận POST. Status nào rõ ràng hơn: 301 hay 308?

**Đáp án:** **308 Permanent Redirect**. Nó vừa diễn đạt URI mới lâu dài vừa yêu cầu giữ POST khi theo; 301 cho phép một số user agent chuyển POST thành GET.

### Bài 3 — POST có body qua 307

POST gửi JSON **{"sku":"A"}**, nhận 307 Location tới **/new**. Client có thể theo và body có thể phát lại. Method của request kế tiếp phải là gì?

**Đáp án:** **POST**, không phải GET. Để thực hiện cùng thao tác, client cần gửi content tương ứng đúng contract; không được bỏ JSON để “theo redirect cho thành công”.

### Bài 4 — PATCH qua 308

PATCH có **Content-Type: application/merge-patch+json** nhận 308. Có được biến thành GET vì URI đích chỉ để lấy thông tin không?

**Đáp án:** **Không.** 308 giữ method PATCH nếu theo. Nếu resource đích chỉ hỗ trợ GET thì server đang chọn sai kiểu redirect hoặc sai URI đích.

### Bài 5 — 307 có bắt buộc client phải follow?

Một Java client dùng Redirect.NEVER nhận 307 Location. Nó có vi phạm HTTP vì không gửi request mới không?

**Đáp án:** **Không.** 307 quy định không được thay method khi **tự động theo**, không buộc mọi user agent phải theo redirect.

### Bài 6 — One-shot stream

POST truyền dữ liệu từ một stream chỉ đọc một lần, nhận 307. Có chắc client phát lại được body không?

**Đáp án:** **Không.** Nếu stream không replayable, client có thể dừng hoặc báo lỗi. 307 không tự sinh lại body.

### Bài 7 — Tính an toàn của replay

POST tạo thanh toán nhận 308. Client có body có thể phát lại, vậy có chắc không thu tiền hai lần không?

**Đáp án:** **Không.** Khả năng replay chỉ là kỹ thuật. Cần transaction/idempotency và biết trạng thái của request trước đó; 308 không tự bảo đảm exactly-once.

### Bài 8 — Phân biệt redirect và retry

Client gửi POST lần hai vì timeout nhưng **không nhận 3xx Location**. Đây là redirect hay retry?

**Đáp án:** **Retry**, không phải redirect. Redirect được kích hoạt bởi response 3xx và Location; retry do client quyết định khi gặp lỗi hoặc điều kiện retry.

### Bài 9 — 307 hay 303 sau tạo đơn?

Server đã tạo đơn #123 và muốn client GET trang biên nhận. Chọn 307 hay 303?

**Đáp án:** **303 See Other**; nó chỉ tài nguyên để đọc kết quả. 307 sẽ giữ POST, có thể POST tới trang biên nhận chỉ hỗ trợ GET.

### Bài 10 — 201 với Location

API tạo resource trả 201 Created cùng Location **/orders/123**. Client có tự coi đó là 308 redirect không?

**Đáp án:** **Không.** 201 thông báo tạo tài nguyên, không phải redirect. Client có thể đọc response 201 hoặc chủ động GET theo contract.

### Bài 11 — Dấu slash đầu trong Location

Base **https://api.example.com/v1/orders/42**, Location **/v2/orders/42**. URL đích?

**Đáp án:** **https://api.example.com/v2/orders/42**. Path-absolute reference thay path từ gốc authority.

### Bài 12 — Relative Location

Base **https://api.example.com/v1/orders/42**, Location **43**. URL đích?

**Đáp án:** **https://api.example.com/v1/orders/43**, vì relative path thay segment cuối của base.

### Bài 13 — Dot segments

Base **https://api.example.com/v1/orders/42**, Location **../43**. URL đích?

**Đáp án:** **https://api.example.com/v1/43**. Merge rồi loại **..** đi lên từ thư mục **/v1/orders/**.

### Bài 14 — Dấu slash cuối

Location **next** với base **https://example.com/api/orders** và **https://example.com/api/orders/** tạo hai URL nào?

**Đáp án:** Lần lượt **https://example.com/api/next** và **https://example.com/api/orders/next**. Dấu slash cuối thay đổi base directory.

### Bài 15 — Query-only

Base **https://example.com/tasks?type=export&page=1**, Location **?page=2**. Đích có giữ **type=export** không?

**Đáp án:** **Không.** URL đích là **https://example.com/tasks?page=2**. Query mới thay toàn bộ query cũ theo URI resolution.

### Bài 16 — Network-path reference

Base HTTPS, server trả **Location: //upload.example.net/ingest**. Có phải URI cùng hostname không?

**Đáp án:** **Không.** URI đích là **https://upload.example.net/ingest**, có hostname mới. Cần kiểm tra origin/credential policy trước khi gửi lại POST body.

### Bài 17 — Fragment inheritance

User agent đang điều hướng **https://docs.example.com/old#guide**, server trả 308 Location **/new**. Fragment nào được dùng sau redirect?

**Đáp án:** **#guide** được kế thừa vì Location không chứa fragment component, theo quy tắc HTTP 3xx. HTTP request target không chứa fragment.

### Bài 18 — Fragment rỗng tường minh

Nếu Location là **/new#** thay vì **/new**, fragment **#guide** có được kế thừa không?

**Đáp án:** **Không.** Location có fragment rỗng tường minh, khác với trường hợp thiếu fragment.

### Bài 19 — Encoded slash

Location **/files/a%2Fb** có chắc tương đương **/files/a/b** không?

**Đáp án:** **Không.** Escaped slash và separator thô có thể được router/proxy xử lý khác nhau; không decode URI toàn bộ rồi mặc định giống nhau.

### Bài 20 — Cache 308

Server từng trả 308 Location cũ. Đã sửa server nhưng browser vẫn đến URI mới trước đó. Cần xem gì?

**Đáp án:** Kiểm tra khả năng redirect permanent được cache hoặc ghi nhớ ở browser/CDN/proxy, freshness directives và URI client thực sự yêu cầu. 308 có thể được cache, không nhất thiết hỏi origin mỗi lần.

### Bài 21 — Cache 307

307 có **Cache-Control: private, max-age=60**. Có thể nói “temporary không bao giờ cache được” không?

**Đáp án:** **Không.** Response 307 có thể được cache khi có freshness phù hợp và đáp ứng các điều kiện HTTP caching.

### Bài 22 — HTTP/2 và method

Client theo 307 từ HTTP/1.1 sang origin hỗ trợ HTTP/2. Có phải do đổi protocol nên POST tự biến GET không?

**Đáp án:** **Không.** HTTP semantics của 307/308 không phụ thuộc cách framing. Trong HTTP/2, method ở request mới vẫn phải là POST nếu theo 307 hợp lệ.

### Bài 23 — Host header sau redirect

POST tới **api.example.com**, 307 Location sang **other.example.net**. Có nên giữ **Host: api.example.com** cho request mới không?

**Đáp án:** **Không.** Request target/authority phải phản ánh origin đích. Không sao chép Host cũ vào request mới.

### Bài 24 — Authorization header

Request đầu có Bearer token của **api.example.com**, 307 chuyển sang hostname ngoài. Có nên copy token vô điều kiện không?

**Đáp án:** **Không.** Phải áp policy credentials theo origin. Copy token sang host không tin cậy có thể rò rỉ quyền truy cập.

### Bài 25 — HTTPS downgrade

Một 308 từ HTTPS trỏ đến HTTP. Có được tự động xem đích an toàn vì status là permanent không?

**Đáp án:** **Không.** Đây là downgrade scheme có nguy cơ lộ dữ liệu; client nên áp chính sách từ chối hoặc xử lý bảo mật phù hợp.

### Bài 26 — SSRF và 307

Backend tự follow 307 từ một URL public tới URL nội bộ. Tại sao chỉ kiểm tra URL đầu không đủ?

**Đáp án:** Location có thể chuyển request (kể cả method và body) tới một máy nội bộ không được phép. Cần kiểm tra từng URL/hop và địa chỉ kết nối thực tế theo chính sách chống SSRF.

### Bài 27 — Public URL sau reverse proxy

Client POST **https://api.example.com/v1/uploads**, upstream xử lý tại **http://upload-service:8080/uploads**, trả Location **/uploads-b**. Client resolve thành gì?

**Đáp án:** **https://api.example.com/uploads-b**. URI này có thể thiếu prefix public **/v1**; client không dùng upstream URL nội bộ làm base.

### Bài 28 — Expect: 100-continue

Vì sao dùng **Expect: 100-continue** có thể hữu ích với upload được redirect?

**Đáp án:** Server có thể trả redirect trước khi client gửi toàn bộ request content, giảm truyền tải lãng phí trong một số trường hợp. Nhưng không bảo đảm không có bytes đã gửi hoặc mọi client/proxy hỗ trợ giống nhau.

### Bài 29 — Digest và số byte

Endpoint đích trả **methodReceived=POST**, **bytesReceived=5** và SHA-256 đúng với chuỗi **hello**. Điều này chứng minh gì và không chứng minh gì?

**Đáp án:** Cung cấp bằng chứng rằng trong test đích đã nhận POST và body bytes phù hợp. Nó không chứng minh request chỉ được xử lý một lần, credentials an toàn hay mọi client đều follow giống nhau.

### Bài 30 — Chọn 307/308/303

Chọn status phù hợp:

~~~text
A. Tạm thời gửi POST upload sang URI khác; bắt buộc giữ POST.
B. Chuyển endpoint PUT lâu dài; bắt buộc giữ PUT.
C. POST tạo đơn xong, cần GET trang biên nhận.
D. Chuyển một URL tài liệu chủ yếu GET lâu dài, không yêu cầu đặc biệt về POST.
~~~

**Đáp án:** A → **307**; B → **308**; C → **303**; D → **301** thường phù hợp (308 cũng có thể dùng). Trong A/B cần thiết kế body replay, endpoint đích và ranh giới bảo mật, không chỉ chọn status.

## 20. Tổng kết

~~~text
             HTTP request gốc
      method + URI + headers + body
                     |
                     v
        Response 307 hoặc 308
              Location: ...
                     |
                     v
      307 = tạm thời; 308 = lâu dài
      Cả hai: không được đổi method
                     |
                     v
       Resolve Location theo URI
       của request ở hop hiện tại
                     |
                     v
       Kiểm tra policy, origin, TLS,
       credentials, giới hạn redirect
                     |
                     v
            Body replayable?
              /         \
            Không        Có
              |           |
        Dừng/báo lỗi      v
                     Gửi request mới
                     GIỮ METHOD
                     CONTENT PHÙ HỢP
                          |
                          v
                    Response mới
                 (2xx/3xx/4xx/5xx)
~~~

**Sáu nguyên tắc ghi nhớ:**

1. **307 Temporary Redirect:** vị trí tạm thời, **không thay method** nếu client theo.
2. **308 Permanent Redirect:** vị trí lâu dài, **không thay method** nếu client theo; cân nhắc cache và kế hoạch migration.
3. **Giữ method không bảo đảm body có thể replay.** Nếu stream một lần đã tiêu thụ, client có thể không theo redirect. Framing/connection có thể khác, nhưng phải giữ request semantics.
4. **Replayable không đồng nghĩa idempotent hoặc exactly-once.** Thao tác ghi dữ liệu cần kiểm soát retry/idempotency và trạng thái nghiệp vụ.
5. **URI đích phải được resolve đúng từ Location**, với base là request target URI của hop hiện tại; kiểm tra path, query, origin, credentials, TLS và reverse proxy.
6. **303 phục vụ xem kết quả**, không phải chuyển tiếp cùng POST. Nếu muốn POST → GET biên nhận, hãy cân nhắc 303 thay vì 307/308.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 307 Temporary Redirect, 308 Permanent Redirect, Location, HTTP methods và redirect semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): heuristic freshness, cacheability, Cache-Control, Vary và cache key.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, relative resolution, query, fragment và dot-segment removal.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing HTTP/1.1, request target và message syntax.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, request content và framing HTTP/2.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): ánh xạ HTTP semantics qua QUIC.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): scheme/host metadata qua reverse proxy.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): parsing/serialization URL trong web platform.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): redirect mode, request body và CORS trong browser.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): so sánh các redirect codes.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): resolution URI references.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect policies.
- [Java SE 21 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): cách cung cấp request body.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): phát 307/308 với Location.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--data-binary**, **--upload-file**, **--max-redirs** và **--verbose**.






