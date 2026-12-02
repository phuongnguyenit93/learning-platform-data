# Chọn theo chuyển hướng tự động hay để ứng dụng quyết định

Một HTTP client gọi:

~~~http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Server phản hồi:

~~~http
HTTP/1.1 302 Found
Location: /v2/catalog
Content-Length: 0
~~~

Nếu client được cấu hình **tự động theo redirect** (*automatic redirect following*), nó có thể gửi tiếp **GET /v2/catalog** và trả kết quả cuối cùng cho ứng dụng. Code nghiệp vụ chỉ thấy JSON, không cần tự đọc status 302 hay Location.

Nhưng khi cùng client gửi:

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Authorization: Bearer <token>
Content-Type: application/json

{"orderId":"42","amount":100000}
~~~

và nhận:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://payments.partner.example.net/charge
~~~

thì theo redirect **không còn là quyết định thuần túy về sự tiện lợi**. Client có được gửi lại body chứa giao dịch đến host mới không? Có được tái sử dụng token? Body có thể phát lại không? Endpoint đầu đã tạo side effect chưa? Nếu ứng dụng muốn kiểm toán, xin phép hoặc từ chối host lạ, nó phải có quyền **quyết định trước khi request tiếp theo được gửi**.

Đó là vấn đề của bài **“Chọn theo chuyển hướng tự động hay để ứng dụng quyết định”**, thuộc chương **Chuyển hướng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request-response, lựa chọn này liên kết **URL, method, status code, headers, body, HTTP versions, kết nối, cache, content negotiation và lỗi truyền tải** để bảo đảm client-server trao đổi đúng ngữ nghĩa.

**Mục tiêu học tập**

- Phân biệt **automatic follow**, **manual redirect handling** và **reject/stop on redirect**.
- Hiểu cách các HTTP 3xx (**301/302/303/307/308**) tác động lên method, body và URI của request tiếp theo.
- Lựa chọn chính sách dựa trên **loại API, dữ liệu nhạy cảm, origin, authentication, idempotency, khả năng replay và độ tin cậy của Location**.
- Biết điều gì còn và mất khi thư viện tự follow: status trung gian, Location, auth headers, response cuối, cookie, caching và quan sát lỗi.
- Xây **decision matrix**, redirect budget và bộ kiểm tra an toàn cho mỗi hop.
- Thực hành **Java HttpClient, browser Fetch, curl, Spring MVC** với cả hai chiến lược.
- Chẩn đoán những lỗi phổ biến như **POST biến thành GET, body không phát lại, token lộ, CORS, HTTPS downgrade và redirect loop**.

## 1. Ba cách phản ứng khi nhận HTTP redirect

Một response 3xx kèm Location là **thông tin về URI đích**. Nó không buộc mọi user agent tự động phát sinh request mới.

~~~text
                    HTTP response 3xx + Location
                                |
              +-----------------+-----------------+
              |                 |                 |
              v                 v                 v
         AUTO FOLLOW       MANUAL DECIDE      REJECT / STOP
              |                 |                 |
       Thư viện kiểm tra    Ứng dụng xem       Không tạo request
       policy rồi gửi      response + target    tới URI đích
       request tiếp        trước khi follow     theo policy
              |                 |                 |
              +-----------------+-----------------+
                                |
                                v
                  Final response hoặc lỗi
~~~

### 1.1. Tự động theo (*automatic follow*)

Một HTTP client được thiết lập auto-follow:

~~~text
Application                     HTTP client                 Server
    |                               |                         |
    | GET /old                      |                         |
    |------------------------------>| GET /old                |
    |                               |------------------------>|
    |                               | 302 Location: /new      |
    |                               |<------------------------|
    |                               | GET /new                |
    |                               |------------------------>|
    |                               | 200 JSON                |
    |                               |<------------------------|
    | HttpResponse(final=200)       |                         |
    |<------------------------------|                         |
~~~

Application thường nhận **response cuối**, nhưng một số thư viện có API xem redirect history hoặc previous responses. Cách xử lý **301/302, 307/308, authentication và body** tùy thư viện và cấu hình; auto-follow không có nghĩa client bỏ hết mọi kiểm tra bảo mật.

### 1.2. Ứng dụng tự quyết định (*manual handling*)

Client tắt auto-follow và ứng dụng:

1. Đọc **status 3xx**, **Location** và URI của request đang nhận response.
2. Resolve URI reference thành **URI đích**.
3. Kiểm tra **scheme, host, effective port, trust policy, credentials, method và body**.
4. Nếu hợp lệ, tạo request tiếp theo; nếu không, **dừng**, báo lỗi hoặc chuyển response cho caller.

~~~text
GET /old -> HTTP 302 Location: /new
                    |
                    v
            Application decision
             /                \
            /                  \
       Follow /new         Không follow
            |                  |
         GET /new         Trả 302 / lỗi
~~~

**Manual không đồng nghĩa luôn follow.** Giá trị chính của manual là **quyền từ chối trước khi gửi request mới**.

### 1.3. Từ chối mọi redirect (*redirect = error / never*)

Một số nghiệp vụ yêu cầu endpoint phải trả response trực tiếp. Ví dụ một client gửi credentials tới **một API origin đã được pin**; nếu server bất ngờ trả 302 sang hostname khác, ứng dụng có thể coi đây là **contract mismatch** hoặc sự kiện cần điều tra.

~~~text
POST https://trusted.example.com/operation
    -> 302 Location: https://unrecognized.example.net/operation
    -> STOP: unexpected redirect target
~~~

Kết quả “không follow” có thể là:

- Nhận nguyên HTTP response 3xx với Location để ứng dụng xử lý.
- Ném một exception hoặc trả lỗi phía client.
- Thông báo “redirect not permitted” trong chính sách nghiệp vụ.

**Không có một status HTTP bắt buộc client phải tự tổng hợp** khi nó quyết định dừng. Đó là hành vi của thư viện và ứng dụng.

### 1.4. So sánh nhanh

| Tiêu chí | Tự động theo | Ứng dụng tự quyết định | Chặn redirect |
|---|---|---|---|
| Code ứng dụng | Gọn | Nhiều logic hơn | Rõ contract, ít logic |
| Nhìn thấy response 3xx | Có thể bị ẩn; phụ thuộc client | Có | Có hoặc nhận lỗi |
| Kiểm tra từng Location trước khi gửi | Chỉ theo policy do client cung cấp | Ứng dụng kiểm soát được | Không cần vì không follow |
| Method/body | Thư viện áp quy tắc/status | Ứng dụng phải xử lý đúng | Không có request mới |
| Auth/cookies | Thư viện/cookie jar xử lý | Ứng dụng cần policy rõ | Không chuyển sang đích |
| Redirect loop/budget | Theo giới hạn thư viện | Cần tự giới hạn | Không hình thành chain do follow |
| Chi phí bảo trì | Thường thấp | Cao hơn; phải kiểm thử | Thấp |
| Use case | GET tài liệu/API tin cậy | API nhạy cảm, custom policy, SSRF risk | Endpoint cố định, signed operations |

### 1.5. Không đánh đồng auto-follow với “bảo đảm luôn tới 200”

~~~text
GET /old -> 301 /new
GET /new -> 401
~~~

Auto-follow có thể trả **401**, không phải 200. Tương tự, nó có thể dừng vì DNS/TLS failure, CORS, redirect loop, timeout, body không replay được hoặc policy không cho phép URI đích.

## 2. Quy tắc HTTP: chỉ follow các status phù hợp

Các status cần phân biệt khi làm redirect handler:

| HTTP status | Ý nghĩa trong bài | Đặc điểm request sau nếu follow |
|---|---|---|
| **301 Moved Permanently** | URI chuyển lâu dài | Với POST, user agent **có thể** chuyển thành GET |
| **302 Found** | URI chuyển tạm thời | Với POST, user agent **có thể** chuyển thành GET |
| **303 See Other** | Xem một resource khác để có phản hồi gián tiếp | Thường tạo retrieval **GET/HEAD** |
| **307 Temporary Redirect** | Tạm thời; giữ request method | **Không được đổi method** khi auto-follow |
| **308 Permanent Redirect** | Lâu dài; giữ request method | **Không được đổi method** khi auto-follow |
| **304 Not Modified** | Cache validation | **Không phải** redirect sang target mới |
| **300 Multiple Choices** | Nhiều lựa chọn representations | Không nên tự suy chắc có một Location duy nhất cần follow |
| **201 Created** | Tài nguyên đã được tạo, có thể có Location | **Không phải** redirect chỉ vì có Location |
| **305/306** | Mã lịch sử/deprecated/reserved | Không dùng làm đường redirect thông thường |

### 2.1. Status code, không chỉ Location, quyết định ngữ nghĩa

Sai:

~~~text
if response.headers.has("Location"):
    follow(Location)
~~~

Vì:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
~~~

là response tạo tài nguyên, **không phải yêu cầu client tự gọi GET /orders/42**.

Đúng hơn:

~~~text
if status in {301,302,303,307,308}:
    decideWhetherToFollow()
else:
    handleResponseNormally()
~~~

Đây là tập status **thường gặp và được demo hỗ trợ**, không phải tuyên bố rằng mọi mã HTTP 3xx khác đều hoàn toàn vô nghĩa.

### 2.2. POST qua 301/302 có thể trở thành GET

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sku":"JAVA-42"}
~~~

Nếu nhận:

~~~http
HTTP/1.1 302 Found
Location: /orders/new
~~~

một user agent có thể gửi:

~~~http
GET /orders/new HTTP/1.1
Host: api.example.com
~~~

**Không được mặc định mọi thư viện sẽ giữ POST qua 302.** Nếu endpoint đích bắt buộc POST, server nên phát **307/308** tùy tính tạm/lâu dài, rồi client vẫn phải xét body replay và policy.

### 2.3. 303 là lựa chọn khi ứng dụng muốn GET kết quả

~~~text
POST /orders
  -> server xử lý tạo đơn #42
  -> 303 Location: /orders/42/receipt
GET /orders/42/receipt
  -> 200 OK
~~~

Đây là **Post/Redirect/Get (PRG)**. Với browser navigation, tự follow 303 thường là hành vi mong muốn. Với backend client, ứng dụng vẫn có thể chọn manual nếu cần ghi nhận **303 và Location** làm một phần workflow riêng.

### 2.4. 307/308 không có nghĩa luôn tự phát lại body

~~~text
POST /upload (stream 2 GB)
  -> 307 Location: /upload-node-b
~~~

Nếu client follow, nó không được đổi POST thành GET. Nhưng **stream đã tiêu thụ có thể không đọc lại được**, khiến auto-follow dừng hoặc lỗi. Lựa chọn manual giúp ứng dụng có thể cấp upload destination mới, mở lại file phù hợp hoặc từ chối.

## 3. Ra quyết định: tự động, thủ công hay từ chối?

Không có một cấu hình redirect đúng cho mọi ứng dụng. Hãy phân tích **mức độ tin cậy của nguồn Location**, **tác động nghiệp vụ của request**, **khả năng gửi lại nội dung** và **nghĩa vụ kiểm soát từng hop**.

### 3.1. Ma trận lựa chọn theo use case

| Tình huống | Hướng khởi đầu thường phù hợp | Lý do / điều kiện |
|---|---|---|
| Tải một trang GET công khai trên browser | **Auto-follow** | Browser đã có URL, cookie, HTTPS và redirect policies |
| Backend GET tài liệu từ API cùng trust boundary | **Auto-follow có giới hạn** | Giảm code, nhưng cần kiểm tra origin, TLS, timeout và redirect budget |
| Crawler tải URL do người dùng nhập | **Manual / kiểm tra từng hop** | SSRF, DNS rebinding, scheme, port và IP ranges |
| GET đến API có Bearer token/audience cụ thể | **Manual hoặc auto có policy đủ chặt** | Không gửi token đến host ngoài |
| POST/PUT/PATCH gửi dữ liệu nhạy cảm | **Manual hoặc từ chối unexpected redirect** | Chặn replay ngoài ý muốn, kiểm tra method/body/auth |
| POST kết thúc bằng 303 tới trang biên nhận | **Browser auto; backend tùy contract** | PRG thường cần GET, nhưng backend có thể chỉ cần biết Location |
| Upload streaming lớn | **Manual / đàm phán đích trước upload** | One-shot stream có thể không replay; 307 có thể gây truyền lại dữ liệu |
| Presigned URL / signed HTTP request | **Thường kiểm tra manual** | Chữ ký có thể phụ thuộc method, host, path, headers |
| Giao dịch thanh toán hoặc tạo đơn | **Manual hoặc policy cụ thể rất chặt** | Idempotency, audit, retries, phí nghiệp vụ |
| Login/SSO/OIDC browser navigation | **Browser xử lý theo protocol** | Redirect là phần của flow nhưng phải xác minh state/redirect_uri |
| Webhook outbound của backend | **Thường chặn hoặc allowlist/manual** | Không phát request payload/secret tới host ngoài contract |
| API endpoint “không được redirect” | **NEVER / error** | Một 3xx là dấu hiệu deploy/configuration sai hợp đồng |
| Redirect chuyển host HTTP→HTTPS GET công khai | **Có thể auto** | Cần đánh giá first-hop HTTP, TLS, HSTS và URL đích |

**Các lựa chọn trên là định hướng thiết kế, không phải quy tắc bắt buộc của HTTP.** Một thư viện có thể đủ hooks/policies để auto-follow an toàn hơn việc tự viết một redirect engine chưa được kiểm thử.

### 3.2. Năm câu hỏi trước khi bật auto-follow

1. **Đích có thể rời trust boundary không?** Location có thể đổi hostname, scheme hoặc port.
2. **Request có tác động ghi dữ liệu không?** POST/PATCH/DELETE có thể kích hoạt side effects hoặc lỗi retry.
3. **Có credentials hoặc payload nhạy cảm không?** Bao gồm Authorization, Cookie, X-API-Key, token trong query.
4. **Body có thể phát lại an toàn không?** String/byte array khác live stream/file thay đổi.
5. **Có cần nhìn thấy 3xx và Location như một kết quả nghiệp vụ không?** Ví dụ nhận upload URL hoặc chuyển giao approval flow.

Nếu câu trả lời cho bất kỳ câu nào làm thay đổi **quyền được gửi request mới**, nên xem xét manual handling hoặc một thư viện có policy tương đương được thực thi **trước** khi follow.

### 3.3. Chọn auto-follow không có nghĩa để mặc định vô hạn

Auto-follow vẫn cần:

- **Số hop tối đa** hoặc giới hạn tương đương.
- **Connect/request timeout**, deadline toàn tác vụ và retry budget.
- **Scheme/hostname/port policy** nếu client cho phép cấu hình.
- **Kiểm soát HTTPS downgrade**.
- **Cookie jar và authentication configuration** đúng scope.
- **Kiểm thử thực tế trên client/version** đang triển khai.

Nếu thư viện không cho ứng dụng can thiệp **trước** khi chuyển sang đích ngoài policy, đừng cố kiểm tra ở **response cuối**: có thể dữ liệu đã được gửi.

### 3.4. Chọn manual cũng có chi phí và rủi ro

Tự viết redirect logic đòi:

- Áp đúng quy tắc **method conversion** và body khi theo 301/302/303/307/308.
- Resolve URI reference theo **target URI của hop hiện tại**.
- Xử lý **cookies, authentication challenges, request headers, proxy connections** và HTTP versions.
- Giới hạn vòng lặp, deadline và kích thước dữ liệu.
- Chống **SSRF, open redirect, credential leakage và HTTPS downgrade**.
- Phân biệt lỗi DNS/TLS/timeout với response HTTP cuối.

**Manual không tự an toàn hơn** nếu code copy toàn bộ headers, không kiểm tra IP hoặc cứ tăng redirect counter vô hạn. Giá trị của manual là **có cơ hội thực thi policy đúng**.

### 3.5. Mô hình hybrid: auto cho GET, manual cho request nhạy cảm

Một ứng dụng có thể quản lý hai clients:

~~~text
publicDocsClient:
  GET-only
  followRedirects = NORMAL / bounded
  allowlisted public docs hosts

sensitiveApiClient:
  no automatic redirects
  HTTPS only
  pin API origins / auth audiences
  manual decision on 3xx
  no transparent POST replay
~~~

Phân tách clients giúp tránh phải bật một cấu hình quá rộng cho mọi endpoint. Nhưng đừng chỉ kiểm tra method; một **GET có Authorization** hoặc GET đến URL do attacker kiểm soát cũng có thể nhạy cảm.

## 4. Location: phải resolve trước khi quyết định

**Location có thể là URI tuyệt đối hoặc tương đối.** Kiểm tra raw text như một string chưa đủ để biết đích có cùng origin, có an toàn hay có phải redirect loop không.

Giả sử request ban đầu:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

| Location nhận được | URI đã resolve | Ý nghĩa policy |
|---|---|---|
| **/v2/orders/42** | https://api.example.com/v2/orders/42 | Cùng origin |
| **43** | https://api.example.com/v1/orders/43 | Cùng origin, relative path |
| **../43** | https://api.example.com/v1/43 | Dot segment được loại |
| **?view=summary** | https://api.example.com/v1/orders/42?view=summary | Query được thay |
| **//files.example.net/upload** | https://files.example.net/upload | Đổi host |
| **http://api.example.com/v2/orders/42** | http://api.example.com/v2/orders/42 | HTTPS→HTTP downgrade |
| **https://api.example.com:8443/v2/orders/42** | HTTPS cổng 8443 | Port khác, origin khác |
| **https://login.example.net/authorize** | https://login.example.net/authorize | Cross-origin, có thể là flow SSO |

### 4.1. Network-path reference bắt đầu bằng //

~~~http
Location: //evil.example.net/receive
~~~

Nếu request base là HTTPS, đích là **https://evil.example.net/receive**. **Không coi string bắt đầu bằng "/" là bảo đảm đường dẫn nội bộ**; hai slash đầu có thể thay authority.

### 4.2. Userinfo và phép kiểm tra host sai

~~~text
https://trusted.example@untrusted.example/receive
~~~

Host thực là **untrusted.example**, còn **trusted.example** là phần userinfo. Phép kiểm tra:

~~~text
target.startsWith("https://trusted.example")
~~~

không đủ bảo mật. Dùng URI parser và so **scheme/host/port** đã chuẩn hóa theo quy tắc thư viện, không so prefix chuỗi.

### 4.3. Mỗi hop có base URI mới

~~~text
GET https://api.example.com/old
  -> 301 Location: https://docs.example.net/guides/
GET https://docs.example.net/guides/
  -> 302 Location: next
GET https://docs.example.net/guides/next
~~~

Location **next** được resolve theo URL **https://docs.example.net/guides/** ở hop thứ hai, không phải URL đầu ở api.example.com.

### 4.4. Path và query không được normalize quá mức

~~~text
/files/a%2Fb
/files/a/b

/search?a=1&b=2
/search?b=2&a=1

/docs
/docs/
~~~

Những cặp này **có thể khác ngữ nghĩa** theo router/server. Không tự decode encoded slash, sắp xếp query hay bỏ slash cuối để coi hai target “như nhau”. Policy phải dựa trên URI parser/contract và không làm thay đổi URI định gửi.

### 4.5. Fragment không đi vào HTTP request target

~~~text
https://docs.example.com/old#install
 -> 301 Location: /new
https://docs.example.com/new#install
~~~

Theo HTTP 3xx semantics, fragment ban đầu có thể được kế thừa nếu Location không chứa fragment component; fragment không được gửi trong HTTP request target.

Khi redirect cross-origin, fragment có thể xuất hiện trong URL mà script trang đích đọc được. **Không coi fragment là vùng cất bí mật khi đích redirect có thể ngoài vùng tin cậy.**

### 4.6. Location thiếu hoặc không hợp lệ

Nếu response 307 không có Location usable, client không thể suy ra đích mới. Manual policy có thể **trả nguyên 307 cho caller** hoặc báo lỗi; auto-follow cũng có thể dừng.

**Không tự đoán URI**, và không chuyển POST thành GET nhằm “khắc phục” Location sai.

## 5. Cross-origin, TLS và scope của credentials

Với HTTP(S), origin thường được xác định bởi **(scheme, hostname, effective port)**. Khi theo redirect đổi origin, HTTP client phải xây request mới theo URI đích và ranh giới quyền truy cập.

| Từ | Đến | Cùng origin? |
|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Có |
| https://api.example.com/a | https://api.example.com:443/b | Có |
| https://api.example.com/a | https://api.example.com:8443/b | Không |
| https://api.example.com/a | https://auth.example.com/b | Không |
| https://api.example.com/a | http://api.example.com/b | Không |

### 5.1. Authorization/Bearer token

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <api-token>
~~~

Sau 302 tới **https://files.example.net/private**, không thể mặc định Authorization dành cho api.example.com được phép gửi tiếp. Token có thể ràng buộc **audience/scope/tenant** và việc gửi sang host mới gây rò rỉ credentials.

Một số HTTP clients tự bỏ Authorization ở cross-origin redirect; **behavior cụ thể phụ thuộc implementation và cách gán header**. Một redirect engine tự viết không nên copy headers không phân biệt.

### 5.2. Header bí mật tùy chỉnh

~~~http
X-API-Key: <secret>
~~~

Thư viện HTTP có thể không nhận biết X-API-Key là credential cần loại bỏ. Nếu application tự sao chép mọi headers khi follow, key có thể đến host không được phép. Chính sách phải áp dụng **tất cả header nhạy cảm**, không chỉ Authorization.

### 5.3. Cookie jar và SameSite

Cookie mới thường được chọn dựa trên target URL:

- **Domain / host-only**: host nào được nhận cookie.
- **Path**: request path nào phù hợp.
- **Secure**: yêu cầu secure transport context theo cookie policy.
- **SameSite**: liên quan schemeful site và navigation/request context, không đồng nghĩa same-origin.
- **HttpOnly**: ngăn JavaScript đọc cookie qua những API thuộc phạm vi bảo vệ; không tự ngăn browser gửi cookie phù hợp.

Không dùng manual handler để copy header **Cookie** từ request A sang host B. Dùng cookie jar được cấu hình đúng hoặc ngừng gửi cookie khi chưa có contract.

### 5.4. HTTPS→HTTP downgrade

~~~http
HTTP/1.1 302 Found
Location: http://api.example.com/private
~~~

Nếu request ban đầu dùng HTTPS, Location trên là **downgrade** sang HTTP, có nguy cơ lộ dữ liệu/headers hoặc bị sửa trên đường truyền. Browser/HTTP clients có thể chặn theo HSTS, mixed-content policy hoặc cấu hình.

Một policy ứng dụng cho dữ liệu nhạy cảm nên **từ chối HTTPS→HTTP**; không xem “cùng hostname” là lý do bỏ qua khác biệt scheme.

### 5.5. HTTP→HTTPS không bảo vệ ngược request đầu

Nếu client **POST mật khẩu qua HTTP** rồi nhận 308 HTTPS, request đầu đã đi không có TLS. Redirect sau đó **không thể mã hóa dữ liệu đã gửi**.

Thiết kế đúng là **dùng HTTPS URL ngay từ đầu**, dùng HSTS cho browser khi phù hợp và kiểm thử TLS certificate của target.

### 5.6. DNS, TLS và request authority ở đích

Redirect đổi host có thể đòi DNS lookup, connection mới, TLS handshake và certificate validation. HTTP/1.1 dùng **Host**; HTTP/2/3 có pseudo-headers như **:scheme/:authority**. Không copy Host/authority cũ sang target khác.

Một URI mới đúng ngữ nghĩa vẫn có thể thất bại vì DNS, firewall, certificate hoặc timeout. **Đó là lỗi truyền tải/kết nối**, không phải 3xx tự bảo đảm tới đích.

## 6. Replay request body và side effects: điểm quyết định của POST/PUT/PATCH

Tự động theo redirect không chỉ là “gửi lại request line”; với **request có content**, client cần biết **body có thể được tái tạo và gửi hợp lệ hay không**.

### 6.1. Phân biệt ba khái niệm

| Khái niệm | Câu hỏi nó trả lời |
|---|---|
| **Replayable body** | Client có khả năng cung cấp lại cùng content cho request mới không? |
| **Idempotent method/operation** | Nhiều lần thực hiện có *tác động dự định* tương đương một lần không? |
| **Exactly-once business effect** | Backend có bảo đảm tạo một kết quả nghiệp vụ duy nhất dù nhận nhiều request không? |

**307/308 giữ method nếu client theo**, nhưng không tự đảm bảo **body replayable, idempotency hoặc exactly-once**.

### 6.2. Body nguồn string/bytes

~~~text
POST /upload
Body: "hello" (5 bytes trong memory)
  -> 307 Location: /upload-new

POST /upload-new
Body: "hello" (có thể xây lại)
~~~

Với body đơn giản được giữ trong bộ nhớ, nhiều clients có thể phát lại. Nhưng vẫn phải kiểm tra origin đích, Content-Type, Authorization, các header phụ thuộc content và số hops.

### 6.3. Body nguồn file

~~~text
PUT /files/report.csv
BodyPublisher: đọc file report.csv
  -> 308 Location: /archive/report.csv
~~~

Một implementation có thể mở lại file để gửi tiếp, nhưng việc đó chỉ hợp lệ nếu:

- File còn tồn tại, không đổi nội dung và có quyền đọc.
- Client/BodyPublisher hỗ trợ phát lại.
- Endpoint đích nhận cùng method và content contract.
- Việc gửi lại không gây side effects trái mong đợi.

**Không mặc định mọi file-backed publisher luôn replay được trong mọi thư viện.**

### 6.4. Body dạng live/one-shot stream

~~~text
POST /video-stream
  -> chunks đọc trực tiếp từ camera
  -> 307 Location: /video-stream-b
~~~

Những chunks đã được đọc có thể **không thể tạo lại**. Nếu client tự follow bằng một stream đã hết dữ liệu, request thứ hai có thể rỗng hoặc lỗi. Client đúng cần **dừng thay vì âm thầm đổi POST thành GET hay gửi payload thiếu**.

Vì vậy, với upload streaming, nên chủ động xác định **đích upload trước khi gửi** hoặc dùng giao thức resumable phù hợp, thay vì buộc client follow một 307 muộn.

### 6.5. Expect: 100-continue có thể giúp, không phải bảo đảm

~~~http
POST /upload HTTP/1.1
Host: files.example.com
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 1000000
~~~

Client có thể chờ phản hồi trước khi gửi toàn bộ content. Nếu server trả 307 sớm, nó **có thể giảm** số bytes gửi sai đích. Nhưng proxies/clients khác nhau, hoặc body đã bắt đầu truyền, nên cơ chế này **không bảo đảm không cần replay**.

### 6.6. 307/308 không hứa endpoint cũ chưa xử lý gì

~~~text
POST /payments
  -> server A đã ghi một record nhưng response cuối không tới client
  -> client gặp retry/redirect hoặc trạng thái mơ hồ
~~~

Không dùng việc nhận 307/308 như bằng chứng chắc chắn rằng không có side effect ở endpoint trước. Backend nên phát redirect **trước khi thực hiện hành động nghiệp vụ** khi thiết kế flow như vậy; client và backend vẫn cần cơ chế chống trùng phù hợp.

### 6.7. Idempotency-Key là hợp đồng riêng

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Content-Type: application/json
Idempotency-Key: payment-42

{"amount":100000}
~~~

Một số APIs định nghĩa **Idempotency-Key** để server nhận diện retry/replay của cùng thao tác. Tuy nhiên, **redirect status không tự kích hoạt xử lý idempotency key**; cả các hosts/vùng xử lý phải có contract và storage/co-ordination phù hợp.

**Không khuyên auto-follow POST thanh toán chỉ vì thấy có Idempotency-Key.** Phải xem nơi token/key được chấp nhận, server A có thể đã commit hay không, và tình huống timeout.

### 6.8. Retry khác redirect

| Cơ chế | Trigger | URI request mới |
|---|---|---|
| **Redirect** | Response 3xx + Location | Theo Location đã resolve |
| **Retry** | Lỗi mạng, timeout hoặc policy cho response nhất định | Có thể cùng URI; không cần Location |
| **Replay body** | Cần gửi lại content do redirect/retry | Nguồn content phải tái tạo được |

Một client có thể retry sau khi đã follow redirect. Nếu cả retry và redirects đều có budgets riêng nhưng không có **deadline tổng**, số request thực có thể tăng nhanh.

## 7. Signed requests, presigned URLs và webhooks: khi không nên follow mù quáng

### 7.1. Chữ ký có thể phụ thuộc target URI

Giả sử ứng dụng ký một HTTP request dựa trên:

~~~text
signatureInput =
  method
  path
  query
  selected headers
  content digest
~~~

Nếu Location đổi:

~~~text
POST /v1/upload?part=1
  -> 307 Location: /v2/upload?part=1
~~~

thì chữ ký cũ có thể không còn đúng ở URI mới, dù method và body được giữ. Một redirect handler không nên tự **copy Authorization hoặc signature** rồi hy vọng server đích chấp nhận.

**Cách tiếp cận đúng:** Chỉ redirect sang target được phép theo hợp đồng ký; nếu cần, tạo **request mới và ký lại** bằng khóa/thuật toán phù hợp, nhưng không tự dùng secret cho một origin không được ủy quyền.

### 7.2. Presigned upload URLs

Một dịch vụ upload có thể cung cấp cho client một **URL đã ký trước**:

~~~json
{
  "uploadUrl": "https://uploads.example.net/object/42?signature=...",
  "method": "PUT",
  "expiresInSeconds": 300
}
~~~

Đây là một **response dữ liệu theo API contract**, không phải HTTP redirect chỉ vì nó chứa một URL. Client phải gửi PUT trực tiếp tới **uploadUrl** theo các headers và thời hạn hợp đồng, sau khi kiểm tra nguồn và scope của đích.

Với upload lớn, nhận trước upload URL có thể an toàn/hiệu quả hơn:

~~~text
POST /create-upload-session -> 200 JSON {uploadUrl}
PUT <uploadUrl> với body
~~~

thay vì:

~~~text
PUT /upload-large-body -> 307 <new-host>
PUT <new-host> tải lại toàn bộ body
~~~

### 7.3. Không lộ signed URLs qua logs

Một presigned URL có thể chứa signature/token trong query. Nếu Location hoặc response JSON được log nguyên URL, người khác có thể sử dụng URL trong thời hạn còn hiệu lực.

Vì vậy, **manual redirect logging** cần redaction, không mặc định ghi raw Location với query nhạy cảm vào hệ thống telemetry chung.

### 7.4. Webhook outbound

Ứng dụng gửi webhook:

~~~http
POST /events HTTP/1.1
Host: partner.example.net
X-Webhook-Signature: <signature>
Content-Type: application/json

{"event":"payment.completed"}
~~~

Partner trả 307 sang hostname khác. Nếu client auto-follow và gửi lại body/signature đến host mới mà không kiểm tra, nó có thể:

- Tiết lộ payload chứa thông tin cá nhân.
- Gửi chữ ký và headers sang origin không tin cậy.
- Gây retry/side effect trùng khi hai endpoints xử lý cùng event.
- Làm sai chữ ký nếu chuỗi canonical request đổi host/path.

**Hướng thiết kế phổ biến:** Chỉ gửi webhook tới destinations đã được phê duyệt; chặn unexpected redirects hoặc manual follow dựa trên allowlist contract.

### 7.5. Authentication callback và approval flow

Trong SSO/OIDC hoặc approval flow, redirect URL có thể là một **kết quả nghiệp vụ** cần được trình bày cho người dùng hoặc điều hướng qua browser. Backend tự follow tới trang login HTML **không tương đương hoàn tất authentication**.

Ví dụ:

~~~text
Backend gọi protected API
  -> 302 Location: https://identity.example.net/login
Backend auto-follow
  -> 200 HTML login page
Backend mong đợi JSON và parse lỗi
~~~

Ứng dụng nên đọc status/Location, nhận diện **authentication required**, rồi thực hiện flow chuẩn hoặc trả 401/authorization URL phù hợp cho caller. Không copy API token vào identity URL ngoài chính sách.

## 8. Bảo vệ client: ngân sách redirect, deadline và response history

### 8.1. Giới hạn số hops

~~~text
GET /a -> 301 /b      [follow #1]
GET /b -> 302 /c      [follow #2]
GET /c -> 307 /d      [sắp follow #3]
~~~

Nếu ngân sách **2 redirects**, client không gửi GET **/d**. Nó đã gửi **3 requests** và theo **2 redirects**; có thể nhận thêm response 307 chưa được theo.

Một số thư viện trả lỗi khi chạm giới hạn; số lượt mặc định và cách báo response cuối khác nhau. Không khẳng định HTTP có **một con số max redirects bắt buộc** cho mọi client.

### 8.2. Vòng lặp đơn giản và chuỗi không lặp URI

~~~text
Loop: /a -> /b -> /a -> ...
No repeated URI: /next?n=1 -> /next?n=2 -> /next?n=3 -> ...
~~~

Visited-state detection có thể phát hiện chu trình A↔B sớm. Nhưng trường hợp query tăng liên tục cần **hop cap** hoặc deadline. Dùng cả hai tốt hơn chỉ một.

### 8.3. Cùng URL xuất hiện lại chưa chắc là vòng lặp

~~~text
POST /orders
  -> 303 Location: /orders
GET /orders
  -> 200 OK
~~~

URL giống nhau nhưng method khác. Tương tự, Set-Cookie/authorization state thay đổi có thể làm lần GET thứ hai tới cùng URL trả kết quả khác.

Vì vậy, visited set chỉ dựa vào URL có thể **dừng nhầm**. Cần xét method/trạng thái phù hợp, vẫn giữ hard cap để chặn chain quá dài.

### 8.4. Timeout, kích thước dữ liệu và retries

Ngay cả chỉ hai redirects cũng có thể chậm vì DNS/TLS/response delay. Nên kiểm soát:

- **Connect timeout**.
- **Request/operation deadline tổng**.
- **Redirect hop cap**.
- **Response body size và headers limits** theo use case.
- **Retry count/backoff và overall budget**.
- **Streaming/replay policy**.

Không reset mọi ngân sách ở mỗi hop rồi kết luận thao tác chỉ có vài HTTP requests.

### 8.5. Quan sát lịch sử redirects

Khi auto-follow, ứng dụng nên xem liệu thư viện có cung cấp:

- URI cuối.
- Status cuối.
- Previous response chain / redirect history.
- Số hops đã theo.
- Method và URI của request ở các hops (nếu hỗ trợ).
- Lỗi authentication, DNS, TLS hoặc body replay.

**Response cuối 200 không đủ chứng minh request an toàn**: một client có thể đã gửi credentials/payload tới một origin ngoài policy trước khi có 200. Các kiểm tra an toàn phải diễn ra **trước mỗi hop**, không chỉ kiểm toán sau.

## 9. Java HttpClient: ba chế độ redirect rõ ràng

Java **java.net.http.HttpClient** cung cấp **HttpClient.Redirect.NEVER, NORMAL, ALWAYS**. Ứng dụng có thể bật auto-follow khi phù hợp hoặc đặt NEVER để tự đọc status/Location.

| Java Redirect policy | Ý nghĩa |
|---|---|
| **NEVER** | Không tự theo redirect |
| **NORMAL** | Tự theo redirect theo chính sách Java nhưng **không theo HTTPS→HTTP** |
| **ALWAYS** | Chính sách tự theo rộng hơn NORMAL, vẫn có giới hạn và kiểm tra thư viện |

Không suy từ chữ **ALWAYS** rằng thư viện bỏ qua certificate validation, tự copy credentials tới mọi host hay luôn phát lại one-shot streams. Hành vi chính xác có thể phụ thuộc Java version, body publisher, auth configuration và request.

### 9.1. Auto-follow cho GET đơn giản

Ví dụ server Spring ở phần sau chạy tại **localhost:8080**, trả 302 từ **/demo/get-start** sang **/demo/get-result**.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class AutoFollowGetDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/get-start")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());
        System.out.println("Body: " + response.body());
        response.previousResponse().ifPresent(previous -> {
            System.out.println(
                "Previous status: " + previous.statusCode()
            );
            System.out.println("Previous URI: " + previous.uri());
        });
    }
}
~~~

Kỳ vọng khi server demo chạy:

~~~text
Final status: 200
Final URI: http://localhost:8080/demo/get-result
Body: Catalog v2
Previous status: 302
Previous URI: http://localhost:8080/demo/get-start
~~~

Đây là **output dự kiến**, không phải kết quả lệnh thực sự đã chạy. Với **previousResponse()**, Java có cơ chế đọc lại response trước trong một chain auto-follow thành công; đây là hỗ trợ quan sát sau khi requests đã được gửi.

### 9.2. NEVER: ứng dụng nhìn thấy 302 trước khi quyết định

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
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/get-start")
            )
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Original URI: " + response.uri());

        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = response.uri().resolve(location);
                System.out.println("Raw Location: " + location);
                System.out.println("Next URI: " + next);
            });
    }
}
~~~

Khi dùng **Redirect.NEVER**, client **chỉ nhận 302**, không gửi request GET tới **/demo/get-result**. **URI.resolve() không tự follow**; nó chỉ tính URI đích để application đánh giá.

### 9.3. Khi ứng dụng cần status 303 và Location như kết quả

Giả sử backend gọi một API tạo báo cáo:

~~~http
POST /reports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"month":"2026-11"}
~~~

Nhận:

~~~http
HTTP/1.1 303 See Other
Location: /reports/job-42
~~~

Ứng dụng có thể muốn **lưu lại URL báo cáo**, cập nhật trạng thái công việc hoặc trả location cho frontend, thay vì tự GET ngay. Trong trường hợp đó, **manual** giữ response 303 như một đối tượng nghiệp vụ.

Tuy nhiên, không được giả định **303 luôn mang nghĩa “job đã tạo xong”**. Hợp đồng server có thể dùng Location cho mục tiêu retrieval khác; cần kiểm tra tài liệu API.

### 9.4. BodyPublisher quyết định khả năng replay

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
    .POST(HttpRequest.BodyPublishers.ofString("hello"))
    .build();
~~~

Body dạng String thường dễ tạo lại trong ví dụ. Với file:

~~~java
HttpRequest.BodyPublisher body =
    HttpRequest.BodyPublishers.ofFile(
        java.nio.file.Path.of("report.bin")
    );
~~~

Cần kiểm tra file còn đọc được/không bị thay đổi khi redirect. Với live InputStream hoặc publisher chỉ cung cấp dữ liệu một lần, automatic replay có thể thất bại. **Manual handler không được gọi lại publisher cũ tùy tiện**.

### 9.5. Cẩn thận với Authenticator, Authorization và custom headers

Java client có thể quản lý credentials qua **Authenticator**, CookieHandler hoặc caller tự đặt header. Khi đổi origin, mỗi nguồn credentials có behavior riêng; không suy rằng những trường nhạy cảm như **X-API-Key** tự động được bảo vệ giống Authorization.

Với ứng dụng có secrets hoặc URL không tin cậy, dùng **NEVER + policy rõ ràng** hoặc một client library hỗ trợ destination validation **trước khi request mới được gửi**.

## 10. Viết bộ theo redirect thủ công cho GET-only có giới hạn

Một cách thực hành an toàn là bắt đầu bằng **GET-only client** và chỉ cho phép origin local được xác định sẵn. Không cần xử lý POST replay, credentials, CORS hay các origin ngoài Internet.

Đoạn code sau minh họa:

- **Redirect.NEVER** để mỗi request chỉ tạo **một hop**.
- Follow các mã thường gặp **301/302/303/307/308**.
- Parse + resolve Location theo URI hiện tại.
- Chặn Location ngoài **http://localhost:8080**.
- Ngừng khi gặp **cycle** hoặc vượt **maxRedirects**.
- Trả response cuối khi không còn redirect cần theo.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

public class ManualBoundedGetDemo {
    private static final int MAX_REDIRECTS = 3;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        URI current = URI.create(
            "http://localhost:8080/demo/get-start"
        );
        Set<String> visited = new HashSet<>();
        int followed = 0;

        while (true) {
            requireLocalDemoUri(current);
            String key = "GET " + current.toASCIIString();
            if (!visited.add(key)) {
                throw new IllegalStateException(
                    "Repeated GET target: " + current
                );
            }

            HttpRequest req = HttpRequest.newBuilder(current)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                req, HttpResponse.BodyHandlers.ofString()
            );

            int status = response.statusCode();
            System.out.println(
                "GET " + current + " -> HTTP " + status
            );

            if (!isRedirect(status)) {
                System.out.println(
                    "Final body: " + response.body()
                );
                break;
            }

            String rawLocation = response.headers()
                .firstValue("Location").orElse(null);
            if (rawLocation == null) {
                System.out.println("Stop: no Location");
                break;
            }

            URI next = current.resolve(URI.create(rawLocation));
            requireLocalDemoUri(next);

            String nextKey = "GET " + next.toASCIIString();
            if (visited.contains(nextKey)) {
                System.out.println(
                    "Stop: next request repeats " + next
                );
                break;
            }

            if (followed >= MAX_REDIRECTS) {
                System.out.println("Stop: max redirects reached");
                break;
            }

            current = next;
            followed++;
        }

        System.out.println("Redirects followed: " + followed);
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 ||
               status == 303 || status == 307 ||
               status == 308;
    }

    private static void requireLocalDemoUri(URI uri) {
        String scheme = uri.getScheme();
        String host = uri.getHost();

        if (scheme == null ||
            !"http".equalsIgnoreCase(scheme) ||
            host == null ||
            !"localhost".equals(host.toLowerCase(Locale.ROOT)) ||
            uri.getPort() != 8080 ||
            uri.getRawUserInfo() != null ||
            uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                "Only http://localhost:8080 without " +
                "userinfo/fragment is allowed: " + uri
            );
        }
    }
}
~~~

### 10.1. Vì sao kiểm tra Location trước khi đếm follow?

Nếu response chỉ sang **URI ngoài policy**, client phải dừng **trước khi gửi request mới**. Một hop chưa được gửi không nên được gọi là “đã theo redirect”.

Trong demo, code kiểm tra target trước, rồi mới tăng **followed** khi thực sự chuẩn bị chuyển sang request tiếp theo.

### 10.2. Vì sao đây chỉ là demo GET-only?

Nó chưa phải một redirect engine hoàn chỉnh cho production:

- Không hỗ trợ POST→GET ở 301/302/303 hoặc bảo toàn body 307/308.
- Chỉ cho phép local demo; không có kiểm tra DNS/IP chống SSRF cho Internet.
- Không có credential management hoặc cookie jar tùy chỉnh.
- Không xử lý đầy đủ các tình huống URI/URL/browser fragment policy.
- Dùng timeout từng request nhưng chưa áp **deadline tổng cho toàn chain**.
- Visited key chỉ là **GET + raw URI string**, có thể có false positive/negative khi state thay đổi.
- Đọc response body thành String, không phù hợp tải binary lớn.

**Không copy ví dụ này rồi chỉ thay localhost bằng một URL do user nhập để triển khai proxy/fetcher Internet.**

### 10.3. Nếu cần manual POST thì phải bổ sung gì?

Ít nhất:

1. Status policy cho 301/302/303/307/308.
2. Nguồn body có thể tái tạo hoặc cơ chế báo lỗi.
3. Kiểm tra **idempotency, outcome của request trước** và có cần hỏi lại không.
4. Headers content phù hợp với request mới.
5. Authentication/cookie policy cho mỗi origin.
6. Scheme, DNS/IP, port, hostname, TLS và hop/deadline limits.
7. Kiểm thử end-to-end request **thực tới server đích**.

Đó là lý do nên sử dụng thư viện HTTP có hành vi đã được kiểm định khi nó đáp ứng security policy; **manual không nên đồng nghĩa tự triển khai lại toàn bộ HTTP stack**.

## 11. Browser Fetch: follow, error và manual không giống Java

Trong browser, **fetch()** thường tự theo redirects theo quy tắc **WHATWG Fetch** và còn chịu **CORS, credentials mode, mixed-content policy, streaming body rules**.

### 11.1. redirect: "follow"

~~~javascript
const response = await fetch("/demo/get-start", {
  method: "GET",
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
console.log(await response.text());
~~~

Nếu web page ở cùng origin với demo server, endpoint trả 302 tới **/demo/get-result**, browser có thể tự theo và JavaScript nhận response cuối 200.

**Đây là fetch dữ liệu, không phải navigation.** URL trên thanh địa chỉ của trang không tự đổi chỉ vì fetch() đã theo redirect.

### 11.2. redirect: "error"

~~~javascript
try {
  await fetch("/demo/get-start", {
    redirect: "error"
  });
} catch (error) {
  console.error("Redirect rejected or fetch failed", error);
}
~~~

Ở chế độ này, gặp redirect làm fetch thất bại thay vì theo. Có thể dùng khi app không muốn gửi request tới Location mới.

Tuy nhiên, **Fetch error không bảo đảm tiết lộ chi tiết status/Location**; một lỗi CORS, network hoặc redirect policy có thể đều xuất hiện qua rejected promise hoặc network error từ góc nhìn JavaScript.

### 11.3. redirect: "manual" và opaque-redirect

~~~javascript
const response = await fetch("/demo/get-start", {
  redirect: "manual"
});

console.log(response.type);     // Có thể là "opaqueredirect"
console.log(response.status);   // Không mặc định là 302
console.log(response.headers.get("Location")); // Có thể null
~~~

Trong browser, manual redirect thường được phơi ra dưới dạng **opaque-redirect filtered response**: JavaScript có thể không đọc được status 302 hoặc header Location, kể cả khi mạng đã nhận chúng. **Đây là điểm khác rất quan trọng so với Java HttpClient Redirect.NEVER hoặc curl không -L**.

Vì thế, đừng xây flow browser theo giả định:

~~~javascript
// Cách suy nghĩ dễ sai với browser Fetch:
const response = await fetch(url, { redirect: "manual" });
const nextUrl = response.headers.get("Location");
// nextUrl không nhất thiết đọc được!
~~~

Nếu ứng dụng frontend **cần biết đích để hiển thị hoặc xác nhận**, API backend có thể trả **một response JSON theo contract**:

~~~json
{
  "nextAction": "openApprovalPage",
  "approvalUrl": "https://identity.example.net/authorize?..."
}
~~~

Đó là **trả dữ liệu chứa URL**, không phải HTTP redirect tự động. Frontend vẫn phải kiểm tra nguồn/đích và sử dụng flow ủy quyền an toàn.

### 11.4. response.redirected là thông tin sau khi đã xảy ra

~~~javascript
if (response.redirected) {
  console.log("Fetch đã qua một redirect");
}
~~~

Thuộc tính này xuất hiện **sau khi** một redirect đã được xử lý thành công. Nếu mục tiêu là **ngăn POST body đi tới host ngoài**, kiểm tra response.redirected lúc đó **quá muộn**: request tiếp theo có thể đã được gửi. Dùng redirect mode và thiết kế security policy ngay từ đầu.

### 11.5. Credentials mode không clone cookies sang mọi đích

~~~javascript
await fetch("https://api.example.com/data", {
  credentials: "include",
  redirect: "follow"
});
~~~

**credentials: "include"** không có nghĩa browser copy nguyên Cookie và Authorization của origin đầu sang bất kỳ host nào trong Location. Browser chọn cookies theo URL đích, cookie attributes, credential rules và CORS/FETCH restrictions.

Nếu script tự gắn Authorization, một cross-origin redirect còn chịu các bước xử lý headers nhạy cảm của Fetch. Không coi behavior của browser là hợp đồng chung cho Java, curl hoặc Node clients.

### 11.6. CORS có thể chặn response cuối

~~~text
Frontend: https://app.example.com
fetch:    https://api.example.net/data
          -> 302 https://cdn.example.org/data
          -> response cuối
~~~

Một redirect hợp lệ về HTTP không đảm bảo JavaScript đọc được response cuối; **CORS preflight, Access-Control-Allow-Origin, credentials và Fetch redirect policy** có thể chặn flow.

Một trang web mở được URL đích bằng navigation không chứng minh fetch() cross-origin cũng được quyền đọc.

### 11.7. Streaming request body

Một POST body từ ReadableStream có thể không được browser tự phát lại khi gặp 307/308. Fetch có các hạn chế để tránh follow khi body không tái tạo được.

**Manual Fetch cũng không cho phép JavaScript bỏ qua các giới hạn bảo mật của browser**. Nếu ứng dụng cần điều khiển upload phức tạp, hãy thiết kế API cấp upload destination trước khi truyền stream.

### 11.8. Browser navigation và form submit

Một HTML form:

~~~html
<form method="post" action="/orders">
  <button type="submit">Tạo đơn</button>
</form>
~~~

có thể được browser điều hướng qua **303 Location: /orders/42** và hiển thị trang kết quả. Đây là browser navigation, khác với fetch() được JavaScript dùng để nhận dữ liệu.

Nếu ứng dụng muốn người dùng xác nhận rời sang một website ngoài, việc kiểm soát luồng navigation phải được thiết kế **trước khi submit**, không chỉ đọc response.redirected sau khi browser đã điều hướng.

## 12. curl: so sánh không follow và tự follow

curl phù hợp cho thực hành vì có tùy chọn **--location/-L**, giới hạn redirects và verbose trace từng hop. Những ví dụ localhost bên dưới dùng Spring demo ở phần tiếp theo.

### 12.1. Mặc định đọc response đầu

~~~bash
curl -i -v 'http://localhost:8080/demo/get-start'
~~~

Nếu demo server đang chạy, response dự kiến:

~~~http
HTTP/1.1 302 Found
Location: /demo/get-result
~~~

Không dùng **-L**, curl thường không tự gửi GET mới sang **/demo/get-result**. Đây là cách tiện để **đọc Location trước**.

### 12.2. Auto-follow có giới hạn

~~~bash
curl -L -v \
  --max-redirs 3 \
  --max-time 10 \
  'http://localhost:8080/demo/get-start'
~~~

Kỳ vọng curl đi qua **302** và nhận nội dung **Catalog v2** từ endpoint GET cuối. Đây là **trace kỳ vọng**, không phải kết quả lệnh đã chạy.

**--max-redirs 3** giới hạn số lần follow; **--max-time 10** giới hạn thời gian theo quy tắc curl. Không tăng giới hạn để “sửa” loop ở server.

### 12.3. Xem redirect count và URL đích

~~~bash
curl -L -sS \
  --max-redirs 3 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} status=%{http_code} url=%{url_effective}\n' \
  'http://localhost:8080/demo/get-start'
~~~

Các biến write-out hữu ích để đo:

- **num_redirects**: số redirect curl đã theo.
- **http_code**: status response có sẵn ở điểm dừng.
- **url_effective**: URL hiệu lực cuối.

Nếu curl báo lỗi DNS/TLS/redirect limit, phải xem **exit code**; không chỉ nhìn status cuối và kết luận tác vụ đã thành công.

### 12.4. So POST qua 303 và 307

~~~bash
curl -L -v \
  --max-redirs 3 \
  --data-binary 'hello' \
  'http://localhost:8080/demo/post-303'
~~~

Demo trả 303 Location tới một GET result. Theo quy tắc 303, request tiếp theo là retrieval **GET** (đối với curl test POST thông thường); nội dung POST **hello** không được tự đưa vào GET.

~~~bash
curl -L -v \
  --max-redirs 3 \
  --data-binary 'hello' \
  'http://localhost:8080/demo/post-307'
~~~

Demo trả 307 tới **/demo/echo-post**. Với body nhỏ có thể phát lại, endpoint cuối dự kiến nhận **POST** cùng content.

**Không thêm -X POST vào mọi phép thử một cách máy móc**. Tùy chọn ép method có thể gây khác biệt trong cách curl kết hợp redirect và method selection; hãy quan sát request thực ở từng hop.

### 12.5. Giới hạn scheme được follow

Với một API dùng HTTPS thật:

~~~bash
curl -L -v \
  --max-redirs 4 \
  --proto-redir '=https' \
  'https://api.example.com/docs'
~~~

**--proto-redir '=https'** giúp ngăn follow sang scheme không được phép. Nó không có tác dụng **biến request HTTP ban đầu thành HTTPS**, vì vậy URL đầu nên dùng HTTPS khi có credentials.

### 12.6. Cẩn thận khi chuyển credentials

Không dùng:

~~~bash
curl -L --location-trusted \
  -H 'Authorization: Bearer REAL_SECRET' \
  'https://api.example.com/private'
~~~

như một mẹo xử lý 401 sau cross-host redirect. **--location-trusted** mở rộng cách curl chuyển credentials theo redirects, chỉ phù hợp khi **đã có trust contract tường minh**.

Curl có những hạn chế chuyển một số credentials khi đổi host theo chính sách; tuy nhiên **custom secret headers, cách cung cấp header và version** vẫn phải được kiểm thử. Đừng mặc định mọi header tự gắn sẽ được bảo vệ.

### 12.7. TLS certificate và -k

Nếu target sau redirect báo lỗi chứng chỉ, hãy sửa certificate chain/hostname hoặc trust store. **Không dùng -k/--insecure như giải pháp production** chỉ để vượt redirect.

### 12.8. PowerShell

~~~powershell
curl.exe -i -v 'http://localhost:8080/demo/get-start'
~~~

Trên Windows PowerShell, **curl.exe** là cách gọi rõ CLI curl. Các ví dụ nhiều dòng dùng dấu **\** là cú pháp shell kiểu Bash; trong PowerShell cần điều chỉnh.

## 13. Spring MVC: test server cho cả GET, 303 và 307

Ví dụ dùng **Java 17+, Spring Boot 3/Spring MVC** trong một ứng dụng web đã cấu hình dependencies phù hợp. Nó chỉ thực hiện phản hồi demo, **không ghi dữ liệu thật**.

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RedirectDecisionDemoController {

    @GetMapping("/demo/get-start")
    public ResponseEntity<Void> getStart() {
        return ResponseEntity
            .status(HttpStatus.FOUND)
            .location(URI.create("/demo/get-result"))
            .build();
    }

    @GetMapping("/demo/get-result")
    public ResponseEntity<String> getResult() {
        return ResponseEntity.ok("Catalog v2");
    }

    @PostMapping("/demo/post-303")
    public ResponseEntity<Void> postThenGet() {
        // Giả sử đã xử lý POST theo contract.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/demo/post-result"))
            .build();
    }

    @GetMapping("/demo/post-result")
    public ResponseEntity<String> postResult() {
        return ResponseEntity.ok("POST result page");
    }

    @PostMapping("/demo/post-307")
    public ResponseEntity<Void> preservePost() {
        // Không xử lý side effect; chỉ hướng POST đến target.
        return ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/demo/echo-post"))
            .build();
    }

    @PostMapping("/demo/echo-post")
    public ResponseEntity<Map<String, Object>> echoPost(
        @RequestBody(required = false) byte[] body
    ) {
        byte[] received = body == null ? new byte[0] : body;
        return ResponseEntity.ok(
            Map.of(
                "methodReceived", "POST",
                "bytesReceived", received.length,
                "bodyUtf8", new String(
                    received, java.nio.charset.StandardCharsets.UTF_8
                )
            )
        );
    }
}
~~~

### 13.1. Điều học viên cần quan sát

| Request | Response đầu | Auto-follow nếu đủ điều kiện | Manual/NEVER |
|---|---|---|---|
| GET /demo/get-start | 302 /demo/get-result | GET tiếp và nhận 200 | Nhận 302, kiểm tra Location |
| POST /demo/post-303 | 303 /demo/post-result | Thường GET result | Nhận 303, có thể lưu Location |
| POST /demo/post-307 | 307 /demo/echo-post | POST giữ method; body nếu replayable | Nhận 307, đánh giá replay trước |

### 13.2. Lưu ý về môi trường

- Demo giả định Spring chạy ở **http://localhost:8080**.
- Không có CSRF, authentication, database, idempotency hoặc kiểm soát data size như production.
- Endpoint echo ghi body dạng UTF-8 vào JSON response để minh họa; **không dùng mẫu này với secret/binary lớn**.
- Java/curl snippets ở trên là **hướng dẫn thử nghiệm**, không khẳng định đã chạy.
- Với production, thêm giới hạn request body, authorization và endpoint contract.

### 13.3. Vì sao nên có cả 303 và 307 trong bài lab?

Vì khi thấy **POST /demo/post-303** kết thúc bằng **GET /demo/post-result**, người học biết đó là **ngữ nghĩa mong đợi của 303**, không phải lỗi thư viện.

Khi thấy **POST /demo/post-307** kết thúc bằng **POST /demo/echo-post**, người học phân biệt được bảo toàn method với việc chỉ nhận một response cuối. Cả hai đều là redirects nhưng không thể thay thế nhau trong mọi flow.

## 14. Thiết kế một redirect decision policy cho ứng dụng thực tế

Không nhất thiết phải tự viết HTTP client từ đầu. Một ứng dụng có thể xây một lớp **policy** đứng giữa business code và client library:

~~~text
Business workflow
       |
       v
HTTP client / redirect policy
       |
       v
Send one request
       |
       v
Response 3xx?
   /         \
 Không       Có
   |          |
   |          v
   |    Parse Location + URI resolution
   |          |
   |          v
   |    Destination policy / SSL / origin
   |          |
   |          v
   |    Method + body + credentials policy
   |          |
   |          v
   |    Redirect budget / deadline
   |          |
   |     +----+----+
   |     |         |
   |    Allow     Deny
   |     |         |
   |  Next req   Error/3xx for caller
   |     |
   +-----+
         |
         v
    Final result
~~~

### 14.1. Phân loại mức độ nhạy cảm của request

Một cách tổ chức có thể dùng **ba nhóm**:

| Nhóm | Ví dụ | Gợi ý policy |
|---|---|---|
| **Public read** | GET tài liệu công khai | Auto-follow có max hops, HTTPS policy |
| **Authenticated read** | GET profile có Bearer token | Manual/hook kiểm tra host, auth audience, cookie policy |
| **Sensitive write** | POST payment, upload secret, DELETE | Tắt auto-follow mặc định; chỉ follow khi contract cho phép |

Nhóm chỉ là một **quyết định thiết kế ứng dụng**, không phải phân loại HTTP chính thức. Một GET vẫn có thể làm lộ dữ liệu qua Authorization hoặc query, và một POST tới endpoint tin cậy có thể được auto-follow an toàn nếu contract đủ chặt.

### 14.2. URI allowlist phải xét đúng các components

Không đủ:

~~~text
if location.contains("example.com"):
    allow()
~~~

Vì:

~~~text
https://example.com.evil.example/receive
https://example.com@evil.example/receive
//evil.example/receive
~~~

đều có thể đánh lừa string matching. Nên parse URL, normalize theo chuẩn và kiểm tra ít nhất:

- Allowed scheme, thường **https** cho Internet APIs.
- Hostname chính xác hoặc danh sách domains được phê duyệt.
- Effective port.
- Userinfo không được phép nếu contract không hỗ trợ.
- Đường dẫn hợp lệ nếu URL chỉ được phép dùng trong một namespace.
- Địa chỉ IP thực tế được kết nối nếu làm server-side fetch URL không tin cậy.

### 14.3. SSRF: phải kiểm tra mọi hop và địa chỉ kết nối

~~~text
GET https://public.example.net/start
  -> 302 Location: http://127.0.0.1:8080/admin
~~~

Nếu backend tự follow URL do user cung cấp, đây có thể là **Server-Side Request Forgery (SSRF)**. Chỉ kiểm tra URL ban đầu rồi bật auto-follow không đủ.

Cần:

1. Resolve Location tại từng hop.
2. Kiểm tra scheme/hostname/port.
3. Kiểm tra DNS/IP theo policy ở **kết nối thực sự**, bao gồm tình huống DNS thay đổi giữa kiểm tra và kết nối.
4. Chặn loopback, private, link-local, metadata services khi ngoài allowlist.
5. Giới hạn redirects, thời gian, response size.
6. Không chuyển secrets hoặc request body sang origin chưa được chấp thuận.

**Manual ở tầng Java không tự giải quyết DNS rebinding/race**. Một fetcher công khai có thể cần network-level egress controls hoặc client transport hỗ trợ kiểm tra địa chỉ kết nối thực.

### 14.4. Chính sách cho HTTPS downgrade

~~~text
Current: https://api.example.com/private
Location: http://api.example.com/private-v2
~~~

Ngay cả khi hostname giống nhau, đây là **origin khác** và downgrade. Với dữ liệu nhạy cảm, lựa chọn phù hợp thường là **DENY**, báo lỗi cấu hình hoặc security event. Không auto-follow vì thấy 301/302 có vẻ “bình thường”.

### 14.5. Khi cần human approval

Một thao tác có thể nhận redirect sang website của đối tác mà người dùng cần chấp thuận, ví dụ tạo một phiên đăng nhập hoặc xác nhận thanh toán. Application có thể:

~~~text
API response -> approval required -> present approved URL
User explicitly navigates -> external service
Callback -> validate state -> continue
~~~

Đừng để **backend tự follow HTML login page** rồi coi HTTP 200 là xác nhận thanh toán đã xong.

### 14.6. Pseudocode quyết định thủ công

~~~text
execute(request, maxRedirects, deadline):
    current = request
    followed = 0
    visitedStates = set()

    loop:
        checkDeadline(deadline)
        checkTargetPolicy(current.uri)

        if strongRepeatedState(current, visitedStates):
            stop("suspected redirect cycle")
        rememberState(current, visitedStates)

        response = sendOneRequestWithRedirectsDisabled(current)

        if status is not a followable redirect:
            return response

        rawLocation = response.headers["Location"]
        if missingOrInvalid(rawLocation):
            return response OR stop("invalid Location")

        nextUri = resolveUri(current.uri, rawLocation)
        checkTargetPolicy(nextUri)

        if followed >= maxRedirects:
            stop("redirect limit exceeded")

        nextMethod = chooseMethod(status, current.method)
        nextBody = chooseBody(status, current, nextMethod)
        if nextBody requires replay and cannotReplay:
            stop("body is not replayable")

        nextHeaders = rebuildHeadersFor(
            nextUri, nextMethod, nextBody, authPolicy, cookieJar
        )

        requireBusinessPermissionForReplay(current, nextUri)
        current = newRequest(
            nextUri, nextMethod, nextHeaders, nextBody
        )
        followed += 1
~~~

**Đây là pseudocode học thuật**. Những hàm như **chooseBody**, **checkTargetPolicy** và **strongRepeatedState** không tự tồn tại trong Java/JDK. Muốn production-grade handler phải xét chi tiết HTTP Semantics, redirect history, authentication scheme, connection/framing, proxy policy, cancellation và body publishers.

### 14.7. Tự động theo trong phạm vi được xác định sẵn

Nếu một library cung cấp hooks thực thi **before redirect** để kiểm tra URI/scheme/auth và request body, ứng dụng có thể dùng **auto-follow có chính sách** mà không cần tái triển khai state machine. Chỉ nên chọn manual nếu hooks không đáp ứng yêu cầu hoặc business cần xử lý 3xx tường minh.

### 14.8. Cần kiểm soát status cuối sau khi follow

Cho dù đã cho phép follow, không được xem response cuối là luôn thành công:

~~~text
POST /orders -> 307 /v2/orders
POST /v2/orders -> 409 Conflict
~~~

HTTP redirect chain đã kết thúc, nhưng business operation vẫn có thể thất bại. Code phải kiểm tra **final status, response media type, body và nghiệp vụ**, không chỉ **response.redirected**.

## 15. Cache, canonical URL và định tuyến qua gateway

### 15.1. 301/308 có thể được cache/ghi nhớ

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api-v2.example.com/orders
Cache-Control: public, max-age=3600
~~~

Một response đủ điều kiện có thể được cache trong khoảng freshness, và các status như **301/308** có thể có heuristic freshness theo quy tắc caching. Điều này khiến một Location cũ vẫn được client hoặc proxy sử dụng sau khi origin thay đổi cấu hình.

Với POST/authenticated requests, cacheability còn phụ thuộc method, directives và điều kiện khác; **không suy rằng mọi 308 từ POST sẽ được public cache như GET**.

### 15.2. 302/307 vẫn có thể cache với freshness phù hợp

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /region-b/orders
Cache-Control: private, max-age=60
~~~

Temporary mô tả quan hệ URI, **không có nghĩa tuyệt đối không thể cache**. Khi redirect target phụ thuộc region health hoặc session, cache TTL/Vary cần chính sách đúng.

### 15.3. Manual không tự bỏ qua cache

Một HTTP client tắt auto-follow vẫn có thể nhận 3xx từ cache nếu có cache layer phù hợp. Quyết định **NEVER** chỉ nói không tự tạo request tiếp theo; nó không tự làm response redirect đến từ origin hay không.

Muốn debug, phải phân biệt **browser cache, CDN, gateway cache và origin**.

### 15.4. Reverse proxy forwarding có thể thích hợp hơn redirect

~~~text
Client POST /uploads (1 GB)
      |
      v
Gateway chọn upstream phù hợp, forward nội bộ
      |
      v
Upload service xử lý
~~~

Khác với:

~~~text
Client POST /uploads (1 GB)
      |
      v
Gateway trả 307 Location /uploads-b
      |
      v
Client gửi lại POST body 1 GB
~~~

Nếu client không thể replay stream hoặc lưu lượng rất lớn, proxy forwarding nội bộ hoặc cấp upload URL trước là lựa chọn cần đánh giá. Không phải mọi thay đổi upstream đều nên được phơi ra thành HTTP 3xx.

### 15.5. TLS termination có thể tạo HTTPS redirect loop

~~~text
Browser HTTPS -> Gateway TLS termination -> Backend HTTP
Backend thấy upstream HTTP -> 308 HTTPS public URL
Browser lại HTTPS -> Gateway -> Backend HTTP -> ...
~~~

Đây là lỗi backend nhầm **scheme upstream** với **public scheme**. Sửa bằng trusted Forwarded/X-Forwarded-Proto hoặc chỉ giao một tầng chịu trách nhiệm HTTPS enforcement. Đổi auto-follow thành manual có thể giúp phát hiện, nhưng **không sửa lỗi ở server**.

### 15.6. SSO và content negotiation

Một API GET JSON có thể trả 302 tới **trang login HTML**. Nếu auto-follow:

~~~text
GET /api/report
  Accept: application/json
  -> 302 Location: /login
GET /login
  -> 200 text/html
~~~

Code ứng dụng mong JSON sẽ parse lỗi, dù final status là **200**. Manual handling có thể nhận diện 302 và chuyển thành **authentication required** theo contract.

Tương tự, Location chọn theo **Accept-Language**, cookies hoặc user có thể yêu cầu **Vary** và caching policy phù hợp; không suy rằng cùng URL luôn có cùng redirect cho mọi clients.

### 15.7. 201/202 + Location không phải redirect

~~~http
HTTP/1.1 201 Created
Location: /reports/42
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
Retry-After: 5
~~~

Các responses có thể chứa URL để client **chủ động truy vấn trạng thái/tài nguyên** theo API contract. Nhưng **201/202 không tự biến thành lệnh follow** chỉ vì có Location.

Đối với 202, thông tin về cách theo dõi tiến trình là **quy ước API riêng**; không tự coi Retry-After + Location là một workflow polling chuẩn giống nhau cho mọi APIs.

### 15.8. Meta refresh hoặc JavaScript navigation không phải HTTP 3xx

Một trang HTML có thể chứa:

~~~html
<meta http-equiv="refresh" content="0;url=/new">
~~~

hoặc JavaScript chuyển trang. Đây là **client-side navigation**, không phải một HTTP redirect response 301/302/303/307/308. Java HttpClient thường không thực thi HTML/JavaScript, dù auto-follow HTTP redirects đã bật.

Khi debug, kiểm tra xem response thực là **200 HTML** hay **3xx + Location**; hai cơ chế cần xử lý khác nhau.

## 16. Chẩn đoán: các lỗi khi chọn sai auto hoặc manual

### 16.1. Triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Khả năng xảy ra | Hướng điều tra |
|---|---|---|
| Code chỉ thấy 200, không thấy 302 | Auto-follow đã theo redirect | Xem final URI, history, previousResponse |
| POST thành GET ở target | 301/302 hoặc 303 theo client policy | Xem status từng hop, method thực ở server đích |
| 307/308 dừng khi upload | Body không replayable | Kiểm tra publisher/stream/file nguồn |
| Body sau redirect rỗng | Client manual copy request sai hoặc stream đã hết | So body bytes/content-type ở đích |
| Bearer token bị gửi tới host ngoài | App copy Authorization sai | Kiểm tra origin/credential policy từng hop |
| Custom X-API-Key xuất hiện ở host mới | Header tùy biến bị copy máy móc | Audit headers nhạy cảm và client behavior |
| Response cuối 200 nhưng parse JSON lỗi | Auto-follow tới login HTML | Kiểm tra Content-Type và Location trung gian |
| Java NEVER không gọi URI đích | Hành vi đúng của redirect disabled | Đọc status/Location và quyết định follow |
| Browser Fetch manual không thấy Location | Opaqueredirect filtered response | Dùng contract JSON/backend để đọc target |
| Fetch bị lỗi CORS sau redirect | Cross-origin/preflight/credentials | Network trace, policy, CORS response |
| GET 301 vẫn đi URI cũ/sai | Cached permanent redirect | Kiểm tra browser/CDN/proxy cache |
| HTTPS→HTTP bị chặn | Downgrade/HSTS/client policy | Sửa URL target, không bỏ TLS |
| TLS hostname mismatch sau Location | Certificate sai cho host mới | Xem TLS handshake/cert SAN |
| Max redirects exceeded | Loop hoặc chuỗi target không kết thúc | Ghi raw/resolved Location từng hop |
| Chỉ login loop trên browser | Cookies/SameSite/session/callback state | So Cookie/Set-Cookie và auth flow |
| URL đầu hợp lệ, target đến mạng nội bộ | Redirect-chain SSRF | Kiểm tra DNS/IP/host ở từng hop |
| 405 ở target sau 302 | POST đã đổi GET, route chỉ nhận POST | Dùng đúng status/contract |
| 409 sau 307 | Business conflict, không phải lỗi follow thuần | Đọc final response, idempotency |
| HTTP health check trả 308 | HTTPS enforcement đặt sai tầng | Kiểm tra gateway/backend/public scheme |
| Curl thành công nhưng Java thất bại | Client redirect/auth/TLS/body policy khác | So URL, headers, build/versions |

### 16.2. Ví dụ trace: 200 HTML thay vì JSON

~~~text
Hop 1
  GET https://api.example.com/orders
  Accept: application/json
  -> 302 Location: https://auth.example.net/login

Hop 2
  GET https://auth.example.net/login
  -> 200 OK
     Content-Type: text/html
~~~

Một auto-follow client có thể trả 200/HTML, dẫn đến lỗi JSON parser. Nếu application cần xử lý login, **manual/redirect disabled** có thể thích hợp; không nên xem final 200 là bằng chứng API GET orders thành công.

### 16.3. Ví dụ trace: POST đổi GET

~~~text
Hop 1
  POST /v1/submit, body {"id":42}
  -> 302 Location: /v2/submit

Hop 2
  GET /v2/submit
  -> 405 Method Not Allowed
     Allow: POST
~~~

**Root cause:** 302 cho phép user agent thay POST bằng GET theo tương thích lịch sử. Nếu server muốn chuyển nguyên POST, dùng 307/308 và đảm bảo endpoint mới hiểu cùng contract.

### 16.4. Ví dụ trace: origin mới và credentials

~~~text
Hop 1
  GET https://api.example.com/private
  Authorization: Bearer <api-token>
  -> 307 Location: https://files.example.net/private

Hop 2
  GET https://files.example.net/private
  Authorization: absent
  -> 401 Unauthorized
~~~

Một client có thể đã bỏ Authorization vì origin đổi. Đó có thể là **hành vi bảo mật đúng**. Cấp token riêng cho file service nếu API contract yêu cầu, không ép gửi api-token cũ chỉ để đạt 200.

### 16.5. Ví dụ trace: 308 tự trỏ tới cùng URL

~~~text
GET https://api.example.com/orders
  -> 308 Location: https://api.example.com/orders
  -> GET same URL
  -> 308 same Location
~~~

Đây là self-redirect loop. Tắt auto-follow giúp nhìn response 308 gốc; sửa rule phía server/gateway, không chỉ tăng maxRedirects.

### 16.6. Ví dụ trace: request lớn bị gửi lại

~~~text
POST /upload-a (body 500 MB)
  -> 307 Location: /upload-b
POST /upload-b (body 500 MB)
  -> 307 Location: /upload-a
~~~

Nếu client tự phát lại body, nó có thể nhân đôi/truyền nhiều lần dữ liệu lớn. Với flow upload, kiểm tra **nơi cấp URI**, điều kiện trả 307, replay policies và vòng lặp.

### 16.7. Ghi trace đủ thông tin, nhưng tránh lộ bí mật

Một log chẩn đoán tốt:

~~~text
operationId  = op-42
hopIndex     = 1
method       = POST
target       = https://api.example.com/upload
status       = 307
locationRaw  = /upload-node-b
locationUri  = https://api.example.com/upload-node-b
originChange = false
bodyBytes    = 1024
authPolicy   = same-origin
followed     = true

hopIndex     = 2
method       = POST
target       = https://api.example.com/upload-node-b
status       = 201
followed     = false
~~~

Nên ghi **số bytes, method, status, Location đã lọc**, source của response (cache/gateway/app) và thời gian. **Không ghi raw Authorization, Cookie, mật khẩu, URL query tokens, body nhạy cảm**. Nếu cần digest để so payload, áp chính sách bảo mật đối với log và dữ liệu thử.

### 16.8. So response cuối với response chain

Nếu auto-follow:

~~~text
finalUri=https://api.example.com/new
finalStatus=200
redirectHistory=[301 old->new]
~~~

Nếu manual:

~~~text
status=301
Location=/new
decision=APPROVE
nextRequest=GET /new
~~~

**Không so những thông tin ở hai chế độ như thể tương đương**, vì một response history chỉ có được **sau** khi requests đã theo; một decision log của manual có thể cho biết **đích bị từ chối trước khi gửi**.

## 17. Kiểm thử nhiều client, nhiều status và nhiều loại body

### 17.1. Ma trận test tối thiểu

| Bài test | Trạng thái đầu | Auto-follow cần quan sát | Manual cần kiểm tra |
|---|---|---|---|
| GET→302 same-origin | GET không auth | Theo tới URI GET cuối | Đọc 302 và resolve Location |
| GET→301 cross-host | GET public | DNS/TLS, final URI | Allowlist hostname/port |
| GET→302 HTTPS→HTTP | GET HTTPS | Policy có từ chối không | Từ chối downgrade |
| POST→303 | POST form | GET result, không replay POST | Quyết định GET hoặc lưu Location |
| POST→302 | POST JSON | Có chuyển thành GET không | Status choice/contract |
| POST→307 | POST string | POST/body được giữ nếu follow | Body replay, auth policy |
| PUT→308 | PUT file | Method giữ, file còn đọc được | Contract và nguồn file |
| POST→307 | One-shot stream | Có dừng/lỗi không | Không gửi body rỗng |
| GET→302 login HTML | GET Accept JSON | 200 HTML? Parse fail? | Xử lý auth required |
| GET→302 external | GET có Bearer | Token bị giữ/bỏ thế nào? | Không copy token tùy tiện |
| GET→301→302→200 | Multi-hop | Số hops, final URI | Base URI cho từng hop |
| GET→302→same GET | Self-loop | Redirect limit/error | Cycle detect |
| GET→302 next?n+1 | URI luôn khác | Max hops | Hop cap/deadline |
| GET→302 private IP | Backend fetch | Có SSRF risk không? | Block IP/policy mỗi hop |
| GET→201 Location | Created response | Không tự GET | 201 theo contract |
| GET→304 | Cache validation | Không theo như Location redirect | Không coi 304 là target switch |

### 17.2. Kiểm tra method ở target, không chỉ HTTP status cuối

Nếu request POST qua 307 và final status 200, vẫn cần xác minh endpoint đích nhận **POST với content phù hợp**. Server echo method/byte count hoặc test harness ghi nhận request là cách hữu ích.

Response cuối 200 không chứng minh:

- POST được giữ.
- Body bytes đầy đủ.
- Không có credentials lộ.
- Không xảy ra side effects ở hop trước.
- Không có request bị retry thêm.

### 17.3. Kiểm tra các lớp network và app

| Tầng | Cần xác minh |
|---|---|
| URI | Raw/resolved Location, path/query, fragment semantics |
| Connection | DNS, port, connection reuse, timeouts |
| TLS | Scheme, certificates, hostname validation |
| HTTP semantics | Status, method, body, headers |
| Authentication | 401 challenge, auth audience, cookies |
| Authorization | 403 hoặc policy resource đích |
| Browser | CORS, Fetch modes, cookies, navigation |
| Proxy | Forwarded headers, public host/prefix, cache |
| Business | Idempotency, transaction outcome, approval flow |

### 17.4. Cần thử cả chế độ không follow

Một bộ integration tests chỉ test auto-follow cuối 200 có thể bỏ lỡ Location sai hoặc 302→GET ngoài ý muốn. Khi có thể, kiểm tra **response 3xx trực tiếp** để xác nhận:

~~~text
Status expected: 307
Location expected: /v2/upload
Expected next method: POST
Allowed origin: https://uploads.example.com
Body replay contract: yes
~~~

### 17.5. Test cache và permanent redirects

Với 301/308, kiểm tra browser/CDN caches có thể giữ Location sau khi origin sửa. Manual client không tự thay đổi cache policy; cần so response trong điều kiện cache và khi bypass cache được ủy quyền.

### 17.6. Test idempotency dưới lỗi mạng

Một thanh toán có thể thành công nhưng response mất. Client retry, hoặc theo redirect rồi retry ở target khác. Cần test **idempotency store và business state**, không chỉ hành vi status 3xx.

Các phép thử nên chạy trên **môi trường sandbox/test**, không gửi yêu cầu thanh toán thực hoặc dữ liệu cá nhân.

## 18. Checklist chọn chính sách cho một HTTP integration

### 18.1. Trước khi xây HTTP client

- Xác định **target URI chính thức** và phạm vi trust của API.
- Xác định loại request: GET/HEAD retrieval, POST create/action, PUT/PATCH update, DELETE.
- Xác định có **credentials, signed headers, cookies, request body nhạy cảm** hay không.
- Biết API có công bố redirects trong contract không.
- Biết backend/client có cần nhận **3xx/Location** như kết quả nghiệp vụ không.
- Kiểm tra HTTPS, TLS và các hosts có thể xuất hiện.

### 18.2. Khi bật auto-follow

- Chọn redirect policy rõ ràng, không dựa vào default mơ hồ.
- Giới hạn số hops/timeout và retries.
- Không để client auto-follow ra ngoài trust boundary nếu không có pre-follow validation.
- Kiểm tra credentials và custom headers với từng loại redirect.
- Kiểm tra POST→GET và 307/308 body replay bằng integration test.
- Quan sát **final URI/status** và history nếu client hỗ trợ.
- Xử lý 4xx/5xx, HTML login, DNS/TLS errors độc lập.

### 18.3. Khi xử lý manual

- Chỉ nhận những redirect status **được hỗ trợ theo contract**.
- Parse/resolve Location với base là URI request ở hop hiện tại.
- Kiểm tra scheme, host, port, IP thực tế nếu cần và TLS.
- Quyết định **method/body** đúng theo 301/302/303/307/308.
- Rebuild headers, cookie và authentication cho target.
- Không tự phát lại one-shot stream hoặc transaction thiếu idempotency.
- Đặt **hop cap, cycle detection và total deadline**.
- Ghi decision log **không chứa secrets**.

### 18.4. Khi không follow

- Ghi lại **3xx status và Location đã lọc** để debug.
- Nếu contract không cho phép redirect, xem đây là lỗi tích hợp hoặc deployment.
- Trả lỗi đủ thông tin cho caller, không tự gán một HTTP status không tồn tại trên mạng.
- Nếu caller cần tiếp tục flow, cung cấp URI/next action qua **API contract an toàn**, không chuyển token hoặc cookie tùy tiện.

### 18.5. Một quy tắc chọn nhanh

~~~text
Chỉ đọc dữ liệu công khai, URI/hosts đáng tin,
method/body đơn giản và không cần xem 3xx?
    -> AUTO FOLLOW có giới hạn thường hợp lý.

Location ảnh hưởng quyền được gửi request mới?
Có token/body nhạy cảm, host không tin cậy,
signature/idempotency/human approval?
    -> MANUAL hoặc một thư viện có pre-follow policy.

Hợp đồng yêu cầu đúng một endpoint
hoặc mọi redirect là bất thường?
    -> NEVER/ERROR và xử lý 3xx như tín hiệu lỗi.
~~~

## 19. Bài tập thực hành có đáp án

Các bài tập dưới đây yêu cầu **ra quyết định**, không chỉ nhớ status code. Trong câu hỏi, **“client theo redirect”** nghĩa là client đã được policy cho phép theo, Location hợp lệ và body có thể tái tạo nếu cần; những ngoại lệ được ghi rõ ở từng đề.

### Bài 1 — Auto-follow cho GET

Một client tải JSON công khai từ API đáng tin. API dùng 302 chuyển path **/v1/items** sang **/v2/items** trong cùng origin; không có credentials và không cần biết response trung gian. Chọn mặc định nào hợp lý?

**Đáp án:** **Auto-follow có giới hạn** thường hợp lý. Vẫn cần max redirects, timeouts, TLS/host policy, kiểm tra final status và Content-Type.

### Bài 2 — API cần thấy Location

Một API tạo report trả **303 Location: /reports/42**. Backend caller chỉ muốn lưu URI để người dùng tự mở sau. Có cần auto-follow không?

**Đáp án:** **Không nhất thiết.** Manual/NEVER cho phép caller đọc 303 và Location rồi lưu target theo contract mà không tự GET ngay.

### Bài 3 — Redirect là lỗi contract

Một nội bộ API quy định **POST /settle** luôn trả 200/4xx và không bao giờ redirect. Nó bất ngờ trả 302. Nên làm gì?

**Đáp án:** Chọn **NEVER/error**, ghi nhận unexpected redirect và kiểm tra cấu hình. Không tự follow sang host khác chỉ vì server gửi Location.

### Bài 4 — 201 Created + Location

~~~http
HTTP/1.1 201 Created
Location: /orders/123
~~~

Một generic redirect handler có nên tự GET **/orders/123** không?

**Đáp án:** **Không.** 201 không phải redirect; Location mô tả resource theo ngữ nghĩa tạo tài nguyên. GET nếu có là quyết định theo API contract.

### Bài 5 — 202 Accepted + Location

API trả 202 với Location **/jobs/42**. Có thể suy rằng client phải tự follow giống 302 không?

**Đáp án:** **Không.** Đây là phản hồi accepted; polling/job status nếu cần do API contract quy định. Không coi mọi Location là redirect.

### Bài 6 — POST 302 sang GET

POST JSON tới **/v1/pay** nhận 302 Location **/v2/pay**, client tự theo bằng GET và nhận 405. Client nhất thiết sai chuẩn không?

**Đáp án:** **Không.** 302 cho phép user agent chuyển POST thành GET theo tương thích lịch sử. Nếu server cần giữ POST, dùng 307/308 tùy tính lâu dài/tạm thời.

### Bài 7 — 303 và PRG

Server tạo đơn thành công và muốn browser GET trang biên nhận. Nên dùng 303 hay 307?

**Đáp án:** **303 See Other** cho Post/Redirect/Get. 307 giữ POST, có thể gửi POST tới trang chỉ nhận GET.

### Bài 8 — 307 và method

POST **/upload** nhận **307 Location: /upload-new**. Client chọn follow nhưng đổi thành GET để tránh phát lại body. Có phù hợp không?

**Đáp án:** **Không.** 307 không cho phép tự đổi request method khi theo. Nếu không thể replay body, nên dừng/báo lỗi hoặc dùng thiết kế upload khác.

### Bài 9 — 308 và tính lâu dài

Endpoint PUT di chuyển lâu dài và phải giữ PUT. Status nào rõ ràng hơn: 301 hay 308?

**Đáp án:** **308 Permanent Redirect** vì không cho đổi method khi auto-follow. Cần cân nhắc cache, migration và body replay.

### Bài 10 — One-shot stream

POST streaming không thể đọc lại nhận 307. Auto-follow có chắc thành công không?

**Đáp án:** **Không.** Stream không replayable có thể khiến client dừng hoặc lỗi. Status 307 chỉ ràng buộc method nếu follow, không sinh lại nội dung đã mất.

### Bài 11 — Idempotency

POST thanh toán có header **Idempotency-Key** nhận 307 tới server khác. Có thể khẳng định không bao giờ thanh toán hai lần không?

**Đáp án:** **Không.** Key chỉ có ý nghĩa khi hệ thống có contract/idempotency storage và đồng bộ phù hợp. Redirect không tự tạo exactly-once.

### Bài 12 — Signed request

Request đã ký dựa trên method, path, query nhận Location đổi path. Có nên copy nguyên signature khi auto-follow không?

**Đáp án:** **Không mặc định.** Signature có thể không còn đúng. Cần kiểm tra target được phép và ký lại theo contract nếu cần; không chuyển secret sang origin ngoài.

### Bài 13 — Host khác

GET có Bearer token của **api.example.com** nhận 302 tới **files.example.net**. Auto-follow mù quáng có thể gây lỗi gì?

**Đáp án:** Có thể rò rỉ token nếu client copy credentials sai policy, hoặc nhận 401 nếu credentials bị bỏ tại target. Nên kiểm tra origin và auth audience/contract trước khi gửi.

### Bài 14 — Custom X-API-Key

Vì sao chỉ kiểm tra header **Authorization** khi manual follow chưa đủ?

**Đáp án:** **X-API-Key**, **X-Signature** hoặc header tự định nghĩa cũng có thể chứa secret. Nếu copy toàn bộ headers, vẫn có nguy cơ lộ dữ liệu sang origin mới.

### Bài 15 — Cookie scope

Một browser có cookie host-only của **shop.example.com**. Sau 302 tới **auth.example.net**, cookie đó có tự gửi sang host mới không?

**Đáp án:** **Không**, theo phạm vi host-only thông thường. Browser chọn cookies theo target Domain/Path/Secure/SameSite và chính sách hiện hành, không clone Cookie header cũ.

### Bài 16 — HTTPS downgrade

Client đang gửi request tới **https://api.example.com/private**, Location chuyển thành **http://api.example.com/private-v2**. Có an toàn vì hostname giống không?

**Đáp án:** **Không.** Scheme khác nên origin khác, đây là downgrade. Với credentials/dữ liệu nhạy cảm, nên từ chối và sửa target HTTPS.

### Bài 17 — Location bắt đầu bằng //

Base là **https://api.example.com/v1/orders**, Location **//untrusted.example.net/ingest**. URI đích là gì?

**Đáp án:** **https://untrusted.example.net/ingest**. Dấu **//** mở network-path reference thay authority; không phải path nội bộ.

### Bài 18 — Userinfo đánh lừa prefix check

URI **https://trusted.example@other.example/path** có hostname thực là gì?

**Đáp án:** **other.example**. **trusted.example** là userinfo; không dùng startsWith để kiểm tra origin.

### Bài 19 — URI resolution qua nhiều hops

~~~text
GET https://example.com/old
  -> 302 Location: /a/
GET https://example.com/a/
  -> 302 Location: next
~~~

Request tiếp theo tới đâu?

**Đáp án:** **https://example.com/a/next**. Location ở hop thứ hai resolve theo URI request thứ hai, không theo URI ban đầu.

### Bài 20 — Fragment và URL đích

Một user agent điều hướng **https://docs.example.com/old#guide**, server trả 301 Location **/new**. Fragment nào có thể nằm trong URL cuối?

**Đáp án:** **#guide** được kế thừa khi Location không có fragment component, theo HTTP redirect semantics. Fragment không gửi trong HTTP request target.

### Bài 21 — Java NEVER

Java HttpClient cấu hình **Redirect.NEVER** nhận 302 Location. Có tự gửi request mới tới target không?

**Đáp án:** **Không.** Ứng dụng có thể đọc status và Location rồi tự quyết định. URI.resolve() chỉ tính URI, không gửi request.

### Bài 22 — Java NORMAL

Java HttpClient dùng **Redirect.NORMAL** nhận HTTPS→HTTP redirect. Nó có tự follow downgrade theo chính sách NORMAL không?

**Đáp án:** **Không.** NORMAL không theo redirect từ HTTPS sang HTTP. Các điều kiện khác như TLS, body replay và credentials vẫn cần kiểm tra.

### Bài 23 — Browser Fetch manual

JavaScript trong browser gọi **fetch(url, {redirect:"manual"})**. Có chắc đọc được response.headers.get("Location") không?

**Đáp án:** **Không.** Browser Fetch có thể trả **opaqueredirect filtered response**, không phơi Location/status như Java HttpClient Redirect.NEVER.

### Bài 24 — response.redirected

Một script fetch POST rồi kiểm tra **response.redirected** để xem có gửi body tới host lạ không. Đây có phải một biện pháp chặn rò rỉ trước khi xảy ra?

**Đáp án:** **Không.** Giá trị này được quan sát sau khi Fetch đã xử lý redirect; body có thể đã gửi. Phải áp chính sách từ trước bằng redirect mode và thiết kế API.

### Bài 25 — Curl không -L

Muốn xem raw 302 và Location của server demo mà chưa follow, dùng lệnh nào?

**Đáp án:**

~~~bash
curl -i -v 'http://localhost:8080/demo/get-start'
~~~

Nếu demo server đang chạy, curl in response 302 đầu. Không có **-L** nên không tự GET /demo/get-result.

### Bài 26 — Curl giới hạn 3 hops

Muốn auto-follow GET trong demo, nhưng không quá ba redirects và có timeout, dùng lệnh gì?

**Đáp án:**

~~~bash
curl -L -v \
  --max-redirs 3 \
  --max-time 10 \
  'http://localhost:8080/demo/get-start'
~~~

Đây là giới hạn của curl cho transfer; không giải quyết tận gốc server redirect loop.

### Bài 27 — Redirect loop A → B → A

Một GET nhận 301 từ A sang B, rồi 302 B về A, lặp lại. Chỉ cần tăng maxRedirects là sửa được không?

**Đáp án:** **Không.** Tăng giới hạn chỉ phát thêm requests. Client nên phát hiện cycle/giới hạn hops; server/gateway cần sửa các quy tắc Location mâu thuẫn.

### Bài 28 — SSRF qua một hop

Backend tải URL do user nhập và nhận 302 tới **http://127.0.0.1:8080/admin**. Chỉ cấu hình maxRedirects=5 có đủ an toàn không?

**Đáp án:** **Không.** Chỉ một hop tới loopback đã có thể vi phạm policy. Cần kiểm tra URL và IP kết nối thực tế ở mọi hop, scheme/host/port, không chỉ số redirects.

### Bài 29 — 200 HTML sau redirect

Backend gọi API với **Accept: application/json**, auto-follow 302 tới trang login rồi nhận **200 text/html**. Tại sao code parse JSON lỗi dù status là 200?

**Đáp án:** Response cuối là HTML login, không phải JSON API resource. Cần xem redirect chain và Content-Type; manual handling có thể nhận diện 302 authentication flow sớm hơn.

### Bài 30 — Thiết kế policy cho ba ứng dụng

Chọn hướng mặc định cho:

~~~text
A. Crawler chỉ đọc GET nhưng URL đầu do người dùng nhập.
B. Browser form POST thành công, server 303 tới biên nhận.
C. Backend POST signed webhook với secret header tới đối tác.
~~~

**Đáp án:**

- **A:** Manual hoặc một client có kiểm tra destination **trước mỗi hop**, chống SSRF/DNS rebinding, max redirects/timeout. Không bật auto-follow tự do cho URL không tin cậy.
- **B:** Browser auto-follow **303** để GET trang biên nhận thường hợp lý, theo cookie/auth/navigation policy.
- **C:** Thường chặn unexpected redirect hoặc manual với allowlist/signature/idempotency contract. Không sao chép payload và secret header sang hostname mới vô điều kiện.

## 20. Tổng kết

~~~text
              Gửi request ban đầu
                       |
                       v
                 Nhận response
                       |
             +---------+----------+
             |                    |
          Không 3xx        301/302/303/307/308
             |                    |
             v                    v
        Xử lý status      Chính sách redirect?
                           /      |       \
                          /       |        \
                        AUTO    MANUAL     ERROR/NEVER
                         |        |           |
                         |        v           |
                         |  Resolve Location  |
                         |        |           |
                         |  Check origin/TLS  |
                         |  credentials/body  |
                         |  business policy   |
                         |        |           |
                         +--------+           |
                                  |           |
                         Cho phép theo?       |
                            /      \          |
                          Có       Không      |
                           |         |        |
                  Gửi request mới   Dừng      |
                           |         |        |
                           v         v        v
                     Response cuối / 3xx / lỗi
~~~

**Tám nguyên tắc cần nhớ:**

1. **Auto-follow** phù hợp khi request/đích được tin cậy và bạn không cần 3xx làm kết quả nghiệp vụ, nhưng vẫn cần giới hạn, TLS và kiểm tra final response.
2. **Manual handling** cho phép ứng dụng quyết định **trước khi gửi request mới**, rất quan trọng với URL không tin cậy, credentials, signed requests, side effects và body streaming.
3. **NEVER/error** là lựa chọn hợp lệ khi hợp đồng API không cho phép redirect hoặc mọi URI ngoài endpoint đã pin là bất thường.
4. **Method phải theo status:** 301/302 có thể đổi POST→GET; 303 hướng tới retrieval; 307/308 giữ method khi client theo. Body replay là yêu cầu riêng.
5. **Location phải được parse/resolve theo URI của hop hiện tại** và kiểm tra origin, scheme, host, effective port, đường dẫn và chính sách IP ở từng hop.
6. **Authorization, Cookie, API keys và signatures không được copy vô điều kiện** sang đích mới; auto-follow không có nghĩa mọi secrets luôn an toàn.
7. **Browser Fetch manual khác Java/curl manual:** opaque-redirect có thể không cho script đọc Location; response.redirected là thông tin sau khi follow.
8. **Redirect, retry và cache là các cơ chế khác nhau**; có max hops, total deadline, idempotency policy và test request thực tại đích.

Chọn chính sách redirect không chỉ là đặt một cờ **followRedirects=true/false**. Đó là quyết định xem **ai có quyền tạo request mới từ thông tin Location do server cung cấp**, với **method, body, identity, credentials và tác động nghiệp vụ** nào. Client tốt phải giữ đúng HTTP semantics và không đánh đổi ranh giới bảo mật lấy sự tiện lợi của một response cuối 200.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx, Location, method semantics, redirection và authentication.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability, freshness, Vary và cache key cho redirect responses.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, resolution, scheme/authority/path/query/fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-target, Host, header/message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): :method/:scheme/:authority/:path và framing.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics qua QUIC.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS và HTTPS upgrade trong browser.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie scope và Secure/Path/Domain.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): redirect modes, opaque-redirect, credentials, CORS và request body.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parser, origin, URL resolution.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): status differences và browser behavior.
- [MDN — Request.redirect](https://developer.mozilla.org/en-US/docs/Web/API/Request/redirect): follow, error, manual.
- [MDN — Response.redirected](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirected): nhận biết response đã qua redirect.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): NEVER/NORMAL/ALWAYS redirect policies.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): previousResponse(), uri(), statusCode().
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse và resolve URI.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): trả status/Location tường minh.
- [curl manual](https://curl.se/docs/manpage.html): --location, --max-redirs, --max-time, --proto-redir, --location-trusted.








