# CORS và trường hợp cho phép nguồn hoặc thông tin xác thực không phù hợp

Khi một ứng dụng web dùng frontend tại **https://app.staging.example.test** và API tại **https://api.staging.example.test**, trình duyệt thường coi hai địa chỉ này là **khác origin**, dù cùng thuộc một sản phẩm. Để JavaScript trên frontend đọc phản hồi API theo chính sách trình duyệt, API có thể sử dụng **Cross-Origin Resource Sharing (CORS)**. Việc cấu hình CORS quá rộng, phản chiếu Origin tùy ý, cho phép thông tin xác thực hoặc hiểu sai vai trò của preflight có thể làm lộ dữ liệu người dùng hay dẫn tới quyết định bảo mật không chính xác.

Tuy nhiên, CORS cũng là một trong những chủ đề dễ bị báo nhầm: header **Access-Control-Allow-Origin: \*** trên tài nguyên công khai có thể hoàn toàn hợp lý; header này đi kèm **Access-Control-Allow-Credentials: true** không tự động làm cho browser đọc được response có credentials, vì trình duyệt từ chối kết hợp wildcard ấy. Lỗi nghiêm trọng hơn là **cho phép một origin không đáng tin được đọc response nhạy cảm trong bối cảnh browser có thể gửi credential của người dùng**. Việc xác minh luôn cần xem **Origin, credentials mode, cookie policy, phản hồi CORS và hành vi browser thực tế**.

Bài thuộc chương **Bảo mật trình duyệt** của mô-đun **DEVSECOPS_SAST_DAST**, nơi người học phân biệt **SAST** (phân tích mã nguồn) với **DAST** (kiểm thử ứng dụng đang chạy), chọn kỹ thuật theo lỗ hổng, đọc và xác minh findings, xử lý false positive, rồi tích hợp **Semgrep, CodeQL và OWASP ZAP** vào CI/CD. Trọng tâm ở đây là **CORS và trường hợp cho phép nguồn hoặc thông tin xác thực không phù hợp**, bao gồm cách nhận diện, thử nghiệm an toàn và cấu hình sửa lỗi.

**Mục tiêu học tập:**

- Giải thích **same-origin policy**, **origin**, **site**, **CORS**, **preflight**, **credentials mode** và điểm khác với CSRF/authorization.
- Đọc các header **Origin**, **Access-Control-Allow-Origin (ACAO)**, **Access-Control-Allow-Credentials (ACAC)**, **Access-Control-Allow-Methods**, **Access-Control-Allow-Headers**, **Access-Control-Expose-Headers**, **Access-Control-Max-Age** và **Vary**.
- Phân biệt **CORS hợp lệ cho tài nguyên công khai** với cấu hình gây rủi ro: **Origin reflection**, origin allowlist quá rộng, **null**, regex/suffix sai, subdomain bị chiếm quyền và cache cấu hình không đúng.
- Hiểu tác động của **Cookie SameSite**, **Secure**, chính sách chặn third-party cookies, **fetch credentials** và **preflight** tới một phép kiểm.
- Cấu hình CORS theo allowlist hữu hạn trong **Java/Spring Security** và triển khai proxy/gateway; tránh thêm header trùng hoặc bảo vệ sai tầng.
- Thiết kế ma trận kiểm thử browser + API, dùng ZAP đọc HTTP mà không nhầm ZAP/curl với thực thi chính sách của browser.
- Đánh giá kết quả SAST/DAST, false positive/false negative, coverage và quality gate trong CI/CD.

> **Nguyên tắc an toàn:** Chỉ dùng origin, API, cookie và tài khoản thử nghiệm được cấp quyền trên staging cô lập. Các hostname **.test** là địa chỉ minh họa. Không tạo trang độc hại trên Internet, không sử dụng phiên production, không thu thập response nhạy cảm của người thật và không thực hiện giao dịch có side effect ngoài kịch bản đã duyệt.

## 1. Same-Origin Policy và nguồn gốc của CORS

**Same-Origin Policy (SOP)** là chính sách trình duyệt giới hạn khả năng JavaScript ở một origin đọc dữ liệu từ origin khác. Một **origin** thông thường là bộ ba:

~~~text
origin = (scheme, hostname, effective port)
~~~

So sánh:

| Trang nguồn | Đích | Cùng origin? | Ghi chú |
|---|---|---|---|
| https://app.example.test | https://app.example.test/api | Có | Cùng scheme/host/port mặc định |
| https://app.example.test | https://api.example.test | Không | Khác subdomain |
| https://app.example.test | http://app.example.test | Không | Khác scheme |
| https://app.example.test | https://app.example.test:8443 | Không | Khác port |
| https://app.example.test:443 | https://app.example.test | Thường có | Port HTTPS mặc định được chuẩn hóa |
| http://localhost:3000 | http://localhost:8080 | Không | Khác port, dù cùng máy |

**CORS** là cơ chế HTTP cho server bày tỏ **origin nào được browser cho JavaScript đọc một số tài nguyên cross-origin**, theo những điều kiện nhất định. CORS không làm mất SOP; nó tạo ra **ngoại lệ có kiểm soát** do server quyết định và browser thực thi.

### 1.1. CORS không phải cơ chế đăng nhập hoặc phân quyền

CORS **không thay**:

- Xác thực người gọi bằng session, cookie, OAuth/OIDC hoặc token.
- Kiểm quyền trên từng user, tenant, object, field và action.
- CSRF defense cho các request thay đổi trạng thái.
- Chính sách mạng, firewall, xác minh DNS hoặc egress.
- Giới hạn request rate, kiểm đầu vào, output encoding hay Content Security Policy (CSP).

Một API có **ACAO chỉ cho phép frontend nội bộ** vẫn có thể trả dữ liệu tenant B cho user A nếu backend thiếu authorization. Browser hạn chế **script cross-origin đọc response**, nhưng các client không phải browser có thể gửi request HTTP trực tiếp tới API; API phải tự xác thực và phân quyền.

### 1.2. Cross-origin khác cross-site

**Origin** gồm scheme, host và port. **Site**, theo cách tính cookie hiện đại, thường xét **scheme** và **registrable domain** (eTLD+1).

Ví dụ:

- **https://app.example.test → https://api.example.test**: cross-origin, nhưng có thể **same-site** nếu cả hai dùng cùng scheme và cùng registrable domain.
- **https://app.example.test → https://other-lab.test**: cross-origin và cross-site.
- **https://app.example.test → http://app.example.test**: cross-origin và, với cách tính schemeful same-site, khác site.

Điều này quan trọng vì **CORS dùng origin**, trong khi **SameSite của cookie dựa vào site**. Hai subdomain cùng site không đồng nghĩa được phép cross-origin đọc dữ liệu; đồng thời cookie SameSite=Lax có thể vẫn được gửi trong request cross-origin nhưng same-site nếu các điều kiện cookie khác thỏa.

### 1.3. Điều gì xảy ra khi không bật CORS?

Giả sử JavaScript tại **https://untrusted-origin.test** gọi **https://api.staging.example.test/account**. Server có thể vẫn nhận request và trả HTTP 200, nhưng nếu CORS headers không cấp quyền đọc cho origin ấy, browser sẽ **không cung cấp response body cho JavaScript gọi**.

**Không đồng nghĩa “request không gửi tới server”.** Với các request không cần preflight, server có thể xử lý request và thay đổi trạng thái trước khi browser áp quy tắc không cho script đọc response. Đây là lý do CORS không thay CSRF defense.

~~~mermaid
sequenceDiagram
    participant J as JavaScript ở origin X
    participant B as Browser
    participant S as API origin Y
    J->>B: fetch(API Y)
    B->>S: HTTP request với Origin: X
    S-->>B: HTTP response + CORS headers
    B->>B: So khớp ACAO, ACAC, credentials mode
    alt Origin được cho phép
        B-->>J: Cung cấp response theo chính sách
    else Origin không được cho phép
        B-->>J: Chặn JavaScript đọc response
    end
~~~

## 2. Mô hình đe dọa: bảo vệ khả năng đọc dữ liệu từ web khác

Một phiên đăng nhập bằng cookie có thể tạo **ambient authority**: browser tự gửi cookie phù hợp với host/path và chính sách SameSite. Nếu một website khác được server cấp quyền CORS quá rộng, script trên website đó có thể đọc dữ liệu được trả cho phiên người dùng **nếu cookie thực sự được gửi, response có ACAO/ACAC hợp lệ và browser không chặn theo chính sách khác**.

Ví dụ tài nguyên cần bảo vệ:

- **GET /api/me** trả email, tài khoản, vai trò.
- **GET /api/invoices** trả hóa đơn của người dùng.
- **GET /api/tenants/{id}/reports** trả dữ liệu doanh thu.
- **GET /api/profile/settings** trả thông tin cấu hình riêng.
- **GET /api/export/download** trả nội dung export được cấp quyền.

**Điều rủi ro cần xác minh không chỉ là header sai**, mà là khả năng JavaScript trên một origin không đáng tin **đọc nội dung không dành cho origin đó** khi thực hiện request trong phiên có quyền.

### 2.1. Ba điều kiện cho một rò rỉ cross-origin dựa vào cookie

1. **Dữ liệu nhạy cảm được server trả** cho một request có authentication hợp lệ và không phụ thuộc thêm vào bảo vệ khác làm vô hiệu kịch bản.
2. **Browser gửi được credential** theo cookies, SameSite, Secure, third-party cookie policy và fetch credentials mode.
3. **CORS của server cho phép origin không đáng tin đọc response**, ví dụ trả chính xác origin đó trong ACAO và ACAC=true.

Thiếu một điều kiện, bài test có thể không tái hiện được rò rỉ; nhưng vẫn cần đánh giá cấu hình và phòng vệ lâu dài.

### 2.2. CORS sai với Bearer token có tự làm lộ token không?

**Không tự động.** Nếu API yêu cầu **Authorization: Bearer ...** và token chỉ nằm trong bộ nhớ của frontend tin cậy, JavaScript ở một website khác **không mặc nhiên có token** để gửi header. Với token được gắn thủ công, request có Authorization thường cần preflight, và server vẫn phải xác thực token.

Tuy vậy CORS quá rộng vẫn là policy yếu khi:

- Endpoint hỗ trợ **cookie/session authentication** bổ sung.
- Một số endpoint trả nội dung nhạy cảm không cần token mà đáng lẽ chỉ được chia sẻ với origin tin cậy.
- Một origin được allowlist có thể bị chiếm quyền hoặc chứa script không đáng tin.
- Cơ chế browser credentials khác đang được dùng.

**Đừng khẳng định “ACAC=true làm lộ Bearer token” mà không chứng minh được credential path.**

## 3. Những header CORS cần đọc và ý nghĩa thực tế

| Header | Ai gửi? | Chức năng | Sai lầm thường gặp |
|---|---|---|---|
| **Origin** | Browser → server | Origin của request cross-origin | Tin như danh tính người dùng; coi curl Origin là chứng minh browser |
| **Access-Control-Allow-Origin** | Server → browser | Origin nào được phép đọc response | Phản chiếu Origin tùy ý |
| **Access-Control-Allow-Credentials** | Server → browser | Cho phép JavaScript đọc credentialed response nếu các điều kiện khác đúng | Coi ACAC=true là lệnh browser tự gửi cookie |
| **Access-Control-Allow-Methods** | Server → browser | Các method được preflight cho phép | Coi là authorization của server |
| **Access-Control-Allow-Headers** | Server → browser | Các request header được preflight cho phép | Nhầm với response headers |
| **Access-Control-Expose-Headers** | Server → browser | Response headers bổ sung được JS đọc | Nhầm với quyền đọc body hoặc Set-Cookie |
| **Access-Control-Max-Age** | Server → browser | Thời gian cache kết quả preflight | Coi như cache dữ liệu API |
| **Access-Control-Request-Method** | Browser → server | Method của actual request trong preflight | Hiểu nhầm đây là actual method đã chạy |
| **Access-Control-Request-Headers** | Browser → server | Request headers sẽ dùng trong actual request | Cho phép mọi header không kiểm |
| **Vary: Origin** | Server → cache/browser | CORS headers/response có thể phụ thuộc Origin | Bỏ Vary khi phản hồi ACAO theo allowlist động |

### 3.1. Access-Control-Allow-Origin (ACAO)

Ba dạng thường gặp:

~~~http
Access-Control-Allow-Origin: https://app.staging.example.test
~~~

~~~http
Access-Control-Allow-Origin: *
~~~

~~~http
Access-Control-Allow-Origin: null
~~~

ACAO phải phù hợp cơ chế browser: **một origin cụ thể hoặc \*** đối với tài nguyên cho phép wildcard trong bối cảnh không có credentials. **Không truyền danh sách nhiều origin bằng dấu phẩy** và trông đợi browser hiểu; nếu có nhiều origin tin cậy, server có thể **chọn đúng một origin** từ allowlist cho mỗi request.

Đối với dữ liệu nhạy cảm cần credentials, nên có **origin allowlist hữu hạn**, kiểm chính xác scheme/hostname/port, và chỉ phản hồi ACAO cho origin đã được duyệt.

### 3.2. Access-Control-Allow-Credentials (ACAC)

~~~http
Access-Control-Allow-Credentials: true
~~~

Giá trị có ý nghĩa theo chuẩn là **true**. Nếu không cần credentials trong cross-origin, **bỏ header này**, thay vì trả giá trị **false** rồi trông đợi mọi client hiểu như policy. ACAC là **tuyên bố phía server** về credentialed CORS response; browser/client vẫn phải yêu cầu gửi credentials và cookie policy vẫn áp dụng.

### 3.3. Access-Control-Allow-Methods và -Headers

Trong preflight, server thông báo method và request header được phép dùng cross-origin. Những giá trị này cần phù hợp chức năng:

~~~http
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
~~~

**Chúng không cấp quyền API**. Dù trả **Access-Control-Allow-Methods: DELETE**, server vẫn phải từ chối DELETE khi user không có permission. Với credentialed CORS, tránh wildcard cho các header/method mà trình duyệt cần so khớp rõ; Spring có hành vi chuyển wildcard sang danh sách từ preflight trong một số cấu hình, nhưng một allowlist hữu hạn vẫn dễ kiểm toán hơn.

### 3.4. Access-Control-Expose-Headers

Response headers không phải tất cả đều đọc được qua **Response.headers** ở JavaScript cross-origin. Với những custom headers hữu ích như **X-Request-ID** hoặc **X-RateLimit-Remaining**:

~~~http
Access-Control-Expose-Headers: X-Request-ID, X-RateLimit-Remaining
~~~

Không mở Expose-Headers chỉ vì frontend báo lỗi nếu header đó không cần. **Set-Cookie là forbidden response-header name**, JavaScript không thể đọc giá trị này chỉ bằng việc thêm nó vào Expose-Headers.

### 3.5. Vary: Origin

Nếu server chọn ACAO động theo request Origin nằm trong allowlist, response phải có chính sách cache phù hợp, thường gồm:

~~~http
Vary: Origin
~~~

Với preflight phản hồi khác nhau theo method/request headers, cũng xem xét:

~~~http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

**Vary không tự chặn origin không tin cậy**. Nó giúp cache phân biệt biến thể đúng. Với response mang dữ liệu riêng của user, cần **Cache-Control: private/no-store** và chính sách CDN/cache-key phù hợp, không phụ thuộc duy nhất Vary: Origin.

## 4. Simple request: server có thể xử lý trước khi browser kiểm quyền đọc

Một request đủ điều kiện **CORS-safelisted** thường không có preflight. Các đặc điểm cơ bản: method GET, HEAD hoặc POST; request headers nằm trong danh sách cho phép; Content-Type nếu được đặt chỉ thuộc nhóm phù hợp như **application/x-www-form-urlencoded**, **multipart/form-data**, **text/plain**, với các điều kiện cụ thể của chuẩn Fetch.

Ví dụ một GET thông thường:

~~~http
GET /api/v1/me HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Accept: application/json
Cookie: SESSION=[TEST_SESSION]
~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.staging.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store

{"userId":"test-user-A","role":"viewer"}
~~~

Giả định browser fetch sử dụng **credentials: include**, cookie được gửi hợp lệ và origin khớp ACAO, frontend có thể đọc response. Trường hợp này **có thể là cấu hình đúng**, nếu **app.staging.example.test** là frontend được tổ chức tin cậy và endpoint có authorization đầy đủ.

### 4.1. Khi ACAO không cho phép nguồn

Nếu request đến từ **https://untrusted-origin.test**, server có thể trả response cho request HTTP nhưng **không gửi ACAO** cho origin ấy. Browser sẽ không cho JavaScript từ nguồn đó đọc body. Trong DevTools có thể thấy HTTP request/response mạng nhưng script nhận lỗi CORS.

**Đừng suy rằng server đã không nhận request chỉ vì fetch bị reject.** Với GET chỉ đọc, nguy cơ thay đổi trạng thái thường thấp; với một POST dạng simple request có side effect, phải có CSRF và authorization phù hợp.

## 5. Preflight: hỏi quyền trước một số actual request

Browser tự gửi **OPTIONS preflight** khi request có những đặc điểm như method PATCH/DELETE hoặc custom headers/Content-Type không thuộc tập safelisted. Mục đích là hỏi server có chấp nhận cross-origin request với **method và request headers** dự kiến hay không.

### 5.1. Ví dụ với PATCH và X-CSRF-Token

Origin frontend thử nghiệm:

~~~text
https://app.staging.example.test
~~~

API:

~~~text
https://api.staging.example.test/api/v1/profile
~~~

Request preflight:

~~~http
OPTIONS /api/v1/profile HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Response hợp lệ theo policy minh họa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.staging.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Khi preflight được browser chấp nhận, browser mới gửi actual request:

~~~http
PATCH /api/v1/profile HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Content-Type: application/json
X-CSRF-Token: [TEST_CSRF_TOKEN]
Cookie: SESSION=[TEST_SESSION]

{"displayName":"Sample User"}
~~~

Actual response cũng cần ACAO/ACAC phù hợp nếu script được phép đọc; **preflight thành công không thay authorization hoặc CSRF validation của PATCH**.

### 5.2. Preflight và credentials

Theo chuẩn, **CORS preflight không gửi Cookie/credential của actual request**. Browser kiểm preflight với Origin, desired method và headers; sau đó actual request mới có thể gửi credentials nếu client yêu cầu và cookie policy cho phép.

Do đó backend/Spring Security cần xử lý **OPTIONS preflight** bằng CORS layer **trước cơ chế yêu cầu phiên đăng nhập** phù hợp. Nếu security filter chặn OPTIONS vì thiếu cookie, frontend có thể bị lỗi CORS dù endpoint có authentication hoạt động tốt khi gọi trực tiếp.

**Không mở toàn bộ OPTIONS như một API không cần bảo vệ mà bỏ kiểm CORS**. Tách preflight negotiation khỏi việc cho phép các actual methods và bảo đảm actual request vẫn cần authn/authz/CSRF.

### 5.3. Max-Age và caching

**Access-Control-Max-Age** kiểm cache kết quả preflight trong browser; các browser có thể giới hạn giá trị tối đa khác nhau. Đây **không phải cache của response dữ liệu tài khoản**.

Khi thử thay cấu hình CORS mà browser không phát OPTIONS mới, cần cân nhắc preflight cache; không tự cho rằng policy mới chưa hiệu lực. Tái hiện trên profile test sạch, hoặc làm mới theo cách kiểm thử được phê duyệt.

## 6. Credentials mode và cookie thực sự được gửi khi nào?

JavaScript Fetch API có thuộc tính **credentials**:

| Mode | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| **omit** | Không gửi credentials cho request | Không tự cho phép đọc mọi response |
| **same-origin** | Mặc định cho fetch; gửi credentials với cùng origin | Cross-origin không tự gửi cookie theo mặc định |
| **include** | Yêu cầu gửi credentials cả khi cross-origin | Cookie/SameSite/third-party rules vẫn áp dụng |

Ví dụ frontend tin cậy:

~~~javascript
const response = await fetch(
  "https://api.staging.example.test/api/v1/me",
  {
    method: "GET",
    mode: "cors",
    credentials: "include"
  }
);

if (!response.ok) {
  throw new Error("Request did not succeed");
}

const profile = await response.json();
console.log(profile.userId); // Chỉ với dữ liệu test
~~~

**credentials: include** không bảo đảm browser gửi Cookie. Browser còn xét **Domain/Path**, **Secure**, **SameSite**, hết hạn, chính sách third-party cookies và trạng thái đăng nhập. Không được dùng JavaScript để đọc HttpOnly cookie làm cách kiểm; HttpOnly hạn chế JS đọc cookie nhưng cookie vẫn có thể được gửi qua HTTP theo policy.

### 6.1. SameSite và CORS có thể kết hợp thế nào?

| Cookie | Tình huống | Hệ quả thường gặp |
|---|---|---|
| **SameSite=Strict** | Request cross-site | Không gửi cookie trong các tình huống bị chặn theo Strict |
| **SameSite=Lax** | Cross-site fetch/XHR | Thường không gửi cookie cho fetch cross-site |
| **SameSite=None; Secure** | Cross-site fetch với credentials include | Có thể gửi nếu browser/third-party policy cho phép |
| **SameSite=Lax/Strict** | Cross-origin nhưng same-site subdomains | Có thể gửi cookie nếu các điều kiện khác thỏa |
| **Secure** | HTTPS | Giới hạn cookie về kênh an toàn theo quy tắc browser |
| **HttpOnly** | Browser JavaScript | JS không đọc cookie qua document.cookie; không tự ngăn HTTP gửi cookie |

**CORS kiểm origin, SameSite kiểm site.** Một cấu hình allowlist origin tốt vẫn cần cookie policy phù hợp; một cookie Strict không tự chứng minh CORS config đúng. Khi đánh giá rò dữ liệu giữa các origin **cùng site**, không nên suy từ SameSite=Lax rằng cookie chắc chắn bị chặn.

### 6.2. Third-party cookie restrictions

Một số browser/profile hoặc cài đặt người dùng chặn third-party cookies, chia vùng storage hoặc áp policy riêng. Khi test từ origin ở site khác, cookie có thể không được gửi dù **SameSite=None; Secure** và **credentials: include**.

Kết luận cần phân biệt:

- **Server cấu hình origin allowlist quá rộng** — vấn đề kiểm soát chính sách.
- **Browser thử nghiệm không gửi cookie** — điều kiện tái hiện chưa có credentials.
- **Browser cho đọc response nhạy cảm** — bằng chứng cụ thể về impact trong môi trường test.

Không kết luận một lỗ hổng là false positive chỉ vì một profile hiện tại chặn cookie; nhưng cũng không khẳng định đã đọc được dữ liệu nếu thực tế browser không gửi credentials.

## 7. Lỗi 1 — Phản chiếu Origin tùy ý kèm credentials

Mẫu đáng nghi:

~~~http
GET /api/v1/me HTTP/1.1
Host: api.staging.example.test
Origin: https://untrusted-origin.test
Cookie: SESSION=[TEST_SESSION]
~~~

Server phản hồi:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://untrusted-origin.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"userId":"test-user-A","email":"test-only@example.test"}
~~~

**Đây là dấu hiệu cho phép origin không đáng tin đọc credentialed response.** Để coi là rò dữ liệu qua browser đã xác minh, cần chứng minh bằng test được phép rằng:

1. **Origin đó không nằm trong tập được tổ chức cho phép**.
2. Browser gửi Cookie/session hợp lệ hoặc credentials có ý nghĩa trong trường hợp test.
3. Browser thực sự cung cấp JSON nhạy cảm cho script ở origin test ấy.
4. Server không kiểm chặn bằng một cơ chế khác áp dụng cho test.
5. Nội dung response là dữ liệu riêng, không phải tài nguyên công khai.

### 7.1. Vì sao phản chiếu nguy hiểm?

Code sai về mặt chính sách có thể giống:

~~~javascript
// Phản ví dụ, không dùng cho API chứa dữ liệu riêng:
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Một origin do website khác kiểm soát trở thành **được phép**, nếu request Origin có mặt. **Vary: Origin** chỉ sửa biến thể cache; nó **không biến phản chiếu Origin tùy ý thành an toàn**.

### 7.2. Phân biệt Origin reflection hợp lệ với không hợp lệ

Một ứng dụng có nhiều frontend đáng tin có thể làm:

~~~text
if requestedOrigin ∈ exactTrustedOrigins:
    ACAO = requestedOrigin
else:
    omit ACAO
~~~

Việc **trả lại đúng Origin sau khi kiểm allowlist** có thể hợp lệ. Điểm sai là **cho phép tất cả** hoặc match lỏng. Khi triage, đọc implementation và kiểm **origin ngoài danh sách có được trả lại hay không**.

## 8. Lỗi 2 — Wildcard ACAO với credentials: sai cấu hình, nhưng browser không đọc được

Cấu hình:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Với request mà browser coi là **credentialed**, chuẩn CORS **không cho phép ACAO wildcard**. Browser chặn việc JavaScript đọc response, báo lỗi dạng **Credential is not supported if the CORS header Access-Control-Allow-Origin is '*'**.

**Kết luận đúng:**

- Đây là cấu hình **không tương thích với credentialed CORS** và cần sửa theo hợp đồng API.
- **Không tự chứng minh lộ dữ liệu cookie-authenticated cho mọi website**. Browser thực thi đúng sẽ chặn response trong trường hợp có credentials.
- Tuy nhiên server **có thể đã nhận và xử lý request**; với hành động có side effect, phải xét **CSRF/authorization** riêng.
- Nếu endpoint trả dữ liệu công khai, **ACAO: \*** và **không bật ACAC** có thể là cấu hình phù hợp.

### 8.1. Bảng kiểm kết hợp ACAO/ACAC

| ACAO | ACAC | Request credentials mode | JavaScript cross-origin đọc được? | Đánh giá |
|---|---|---|---|---|
| **\*** | Không có | omit | Có nếu các điều kiện CORS khác thỏa | Hợp lý cho public API |
| **\*** | true | include | **Không** theo browser CORS | Sai cấu hình cho credentialed CORS, không phải bằng chứng lộ body |
| Origin tin cậy chính xác | true | include | Có, khi cookie/token thật sự được gửi và các kiểm khác hợp lệ | Hợp lý nếu origin được tin |
| Origin không tin cậy chính xác | true | include | Có thể có | Rủi ro cao khi dữ liệu riêng và credential flow hợp lệ |
| Origin tin cậy chính xác | Không có | include | Không trong credentialed CORS | Cấu hình thiếu ACAC hoặc client mode sai |
| Không ACAO | Không có | include/omit | Không cho JS cross-origin đọc | Thường đúng nếu API không hỗ trợ CORS |
| **null** | true | include | Có thể có trong origin opaque/null tương ứng | Không nên cho phép cho dữ liệu nhạy cảm |
| Nhiều origin trong một header | true hoặc không | Bất kỳ | Không phải cú pháp ACAO hợp lệ cho browser | Cần chọn một origin |

**Ngoài ACAO/ACAC**, preflight, response headers, cookie và browser policy vẫn có thể khiến đọc thất bại. Bảng mô tả điều kiện chính, không thay thực nghiệm.

## 9. Lỗi 3 — Cho phép Origin: null

Một số môi trường browser tạo **opaque origin**, được biểu diễn trong request bằng giá trị:

~~~http
Origin: null
~~~

Ví dụ có thể liên quan sandboxed iframe, **file:** hoặc những bối cảnh được tạo với origin opaque. Nếu server trả:

~~~http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
~~~

thì nó có thể cho nhiều bối cảnh **không cùng một danh tính nguồn website ổn định** đọc dữ liệu nếu credential flow hợp lệ. **Đừng coi null là localhost hoặc một origin tin cậy đơn lẻ**.

### 9.1. Test cần kiểm

- Origin null có nằm trong allowlist không?
- Server có trả ACAO null với ACAC true cho endpoint riêng tư không?
- Browser test trong sandbox do đội kiểm thử sở hữu có đọc được nội dung giả không?
- Cookie có thực sự được gửi không?
- Có một use case sản phẩm đặc biệt cần null không? Nếu có, lựa chọn thiết kế khác có an toàn hơn không?

**Khuyến nghị mặc định:** không allow **null** cho API mang dữ liệu riêng. Nếu sản phẩm có yêu cầu đặc biệt, cần threat model và đánh giá độc lập thay vì coi null như một domain.

## 10. Lỗi 4 — Allowlist sai vì so chuỗi, regex hoặc subdomain

### 10.1. So chuỗi con không đủ

Phản ví dụ:

~~~javascript
// Phản ví dụ:
if (origin.includes("trusted.example.test")) {
  allow(origin);
}
~~~

Điều kiện này có thể khớp Origin có tên miền khác nhưng chứa chuỗi ấy. Tương tự, kiểm **endsWith("example.test")** không có ranh giới chấm hoặc kiểm một hostname nhưng bỏ qua scheme/port có thể cho phép nguồn không như dự định.

**Không nên cho phép:**

~~~text
https://trusted.example.test.untrusted.test
https://nottrusted-example.test
http://trusted.example.test
https://trusted.example.test:8443
~~~

trừ khi từng nguồn được đánh giá và nằm trong danh sách cho phép riêng. Những chuỗi chỉ nhằm minh họa lỗi so khớp; không phải đích kiểm thử thực tế.

### 10.2. So allowlist theo origin chính xác

Cho một cấu hình hữu hạn:

~~~text
Allowed:
  https://app.staging.example.test
  https://admin.staging.example.test

Denied:
  http://app.staging.example.test
  https://app.staging.example.test:8443
  https://app.staging.example.test.untrusted.test
  https://untrusted-origin.test
  null
~~~

**Cần kiểm scheme + host + effective port**, không chỉ tên miền. Nếu tổ chức dùng domain quốc tế (IDN), parser/normalization cần thống nhất với origin serialization của browser, không dùng regex tùy tiện cho từng dạng ký tự.

### 10.3. Wildcard subdomain cũng có rủi ro

Một cấu hình như:

~~~text
https://*.example.test
~~~

có thể trông hợp lý nhưng cần hỏi:

- Mọi subdomain có thuộc quyền quản lý tin cậy như nhau không?
- Có subdomain dành cho **khách hàng tự host nội dung**, user-upload hoặc trang blog?
- Có DNS trỏ tới dịch vụ bên thứ ba dễ bị **subdomain takeover**?
- Có hệ staging, sandbox, deprecated host ít được cập nhật?
- Có iframe/worker/script ở origin ấy do bên không tin cậy điều khiển?

Nếu một subdomain **được allowlist nhưng chứa mã do attacker điều khiển**, CORS đã trao cho mã đó quyền đọc tài nguyên theo phạm vi allowlist. Đối với credentialed API nhạy cảm, dùng **danh sách origin chính xác và có owner** thường an toàn hơn wildcard subdomain.

### 10.4. Redirect không tự tạo quyền tin cậy

Khi browser fetch theo redirect, origin ban đầu, URL cuối, preflight và browser policy đều có thể ảnh hưởng kết quả; mức hỗ trợ redirect sau preflight khác nhau giữa browser/phiên bản. **Không kết luận Origin allowlist đúng chỉ vì một redirect tới trang login hoặc URL mới**.

Trong DAST, kiểm mọi đích redirect **trong scope**. Không follow hoặc active scan đích ngoài quyền.

## 11. Tài nguyên công khai và API riêng tư cần chính sách khác nhau

Không phải mọi tài nguyên đều cần hạn chế CORS như nhau.

| Tài nguyên | Chính sách gợi ý | Lý do |
|---|---|---|
| Font hoặc ảnh public phục vụ nhiều site | ACAO: \* nếu phù hợp | Nội dung công khai |
| API tra cứu dữ liệu công khai không xác thực | ACAO: \*, không ACAC | Cross-origin đọc public là chủ đích |
| API /me, /profile, invoices | Origin allowlist hữu hạn, ACAC khi thật sự cần | Dữ liệu user-specific |
| API admin | Hạn chế frontend tin cậy, nhưng **authz vẫn bắt buộc** | Tránh cross-origin đọc dữ liệu quản trị |
| Endpoint login/logout | CORS theo workflow thực, không mở tùy tiện | Cookie và CSRF/redirect phức tạp |
| API server-to-server | Thường **không cần CORS** | CORS là browser policy |
| Webhook receiver | Không dựa vào CORS | Kiểm chữ ký, mTLS, auth hay secret phù hợp |
| Public OpenAPI/docs | Tùy dữ liệu có công khai | Không phải mọi tài liệu API đều nhạy cảm |

**CORS phải theo nhu cầu đọc dữ liệu của browser**, không phải một công tắc “bật cho toàn bộ service” để giải quyết lỗi frontend.

### 11.1. Một API có thể có nhiều CORS policy

Ví dụ:

- **/public/** cho phép wildcard, không credentials.
- **/api/** chỉ cho phép frontend ứng dụng cụ thể.
- **/admin/** chỉ cho phép giao diện quản trị được quản lý riêng.
- **/internal/** không phát CORS headers, vẫn có network/auth controls.

Khi triển khai ở gateway/Spring Security, cần chắc **path matching** đúng và **response lỗi 401/403/5xx** không vô tình nhận policy rộng hơn thành công. Kiểm cả path rewrite và ingress.

## 12. CORS không thay CSRF: khác nhau ở điều gì?

**Cross-Site Request Forgery (CSRF)** liên quan đến việc browser thực hiện một hành động không được người dùng chủ động cho phép trong bối cảnh có credentials tự động gửi. **CORS** chủ yếu kiểm việc **script cross-origin đọc response** và trong một số trường hợp yêu cầu preflight trước actual request.

### 12.1. Vì sao “browser báo CORS error” không chứng minh chống CSRF?

Một POST dạng simple request từ origin khác có thể **được gửi tới server và được xử lý** trước khi browser từ chối cấp response cho JavaScript. Nếu server dùng cookie-authenticated session nhưng không kiểm CSRF token/Origin/SameSite theo chính sách, một action có thể vẫn xảy ra.

~~~mermaid
sequenceDiagram
    participant X as Trang cross-origin test
    participant B as Browser
    participant A as API cookie-authenticated
    X->>B: Gửi simple POST đã cấp phép thử
    B->>A: Request có thể tới server
    A->>A: Kiểm CSRF, authn và authz
    A-->>B: Response, có thể thiếu ACAO
    B-->>X: Không cho JS đọc nếu CORS thất bại
    Note over A: Nếu bỏ CSRF check, side effect có thể đã xảy ra
~~~

**Test chống CSRF phải kiểm side effect**, không chỉ “fetch bị TypeError”. Một CORS response bị chặn vẫn có thể che giấu việc server đã cập nhật dữ liệu.

### 12.2. Các lớp phòng vệ phù hợp cho cookie-based API

- **CSRF token** hoặc cơ chế chống CSRF đúng theo Spring Security và kiến trúc.
- **SameSite** phù hợp với luồng đăng nhập, không thay CSRF khi threat model còn đường khác.
- Kiểm **Origin/Referer** hoặc Fetch Metadata khi phù hợp, với chính sách và xử lý trường hợp header vắng mặt.
- Bắt buộc authentication và authorization ở mọi endpoint thay đổi trạng thái.
- Không dùng GET để tạo side effect.
- Kiểm session lifetime và việc chuyển role/tenant.

### 12.3. Bật CORS không cho phép vượt login

Một origin được ACAO cấp quyền **không có nghĩa user được đăng nhập**. Nếu API trả 401 vì không có cookie, browser có thể đọc response 401 khi CORS cho phép, nhưng không được đọc dữ liệu của một tài khoản khác. **CORS là quyền đọc cross-origin ở phía browser, không phải quyền truy cập dữ liệu nghiệp vụ ở phía server**.

## 13. CORS cũng không phải CSP, CORP hoặc COEP

Các cơ chế browser liên quan nhưng mục đích khác nhau:

| Cơ chế | Vai trò | Không thay thế |
|---|---|---|
| **SOP** | Giới hạn script cross-origin đọc dữ liệu | Backend authorization |
| **CORS** | Cho phép một số đọc cross-origin theo headers | CSRF, authn, authz |
| **CSP connect-src** | Hạn chế endpoint mà script của **trang được CSP bảo vệ** được kết nối | CORS response policy trên API khác |
| **CORP** | Điều khiển cách browser tải resource theo chính sách resource | CORS cho fetch có credentials |
| **COEP/COOP** | Chính sách cross-origin isolation của tài liệu và tài nguyên | API-level authorization |
| **SameSite cookie** | Giới hạn cookie theo site và loại request | Origin allowlist |
| **Fetch Metadata** | Tín hiệu quan hệ request và đích (Sec-Fetch-*) | Mọi kịch bản authz |

Chẳng hạn CSP trên frontend tin cậy có thể ngăn script kết nối đích lạ, nhưng **không sửa việc API trả ACAO/ACAC quá rộng cho một frontend bên ngoài**. Ngược lại, CORS đúng không xóa lỗ hổng XSS đã tồn tại trong frontend được allowlist.

## 14. Kiến trúc CORS trong Java/Spring: bảo vệ tại đúng lớp

### 14.1. Spring MVC, Spring Security và thứ tự xử lý

Trong hệ thống Spring, CORS có thể được áp dụng tại:

- **@CrossOrigin** ở controller/method.
- **WebMvcConfigurer.addCorsMappings** cho các route.
- **CorsFilter** và **CorsConfigurationSource**.
- **Spring Security filter chain** thông qua CORS integration.
- **API gateway/reverse proxy/CDN** thêm headers ở tầng ngoài.

**Không nên cấu hình nhiều nơi mâu thuẫn** rồi để mỗi nơi thêm một ACAO khác. Browser yêu cầu ACAO có dạng hợp lệ; nhiều lớp có thể gây duplication hoặc ghi đè sai. Chọn **chủ sở hữu chính sách** rõ ràng, kiểm response cuối sau gateway.

### 14.2. Cấu hình Spring Security với allowlist chính xác

Ví dụ cho Spring MVC/Spring Security hiện đại, với frontend staging đã được tin cậy và API dùng cookie/session. Dùng chính sách khác cho production; hostname chỉ là ví dụ:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.filter.CorsFilter;

@Configuration
public class ApiCorsConfiguration {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        // Chỉ những origin được sở hữu và kiểm toán.
        cors.setAllowedOrigins(List.of(
            "https://app.staging.example.test",
            "https://admin.staging.example.test"
        ));

        // Chỉ bật khi frontend thực sự cần gửi cookie/session.
        cors.setAllowCredentials(true);

        cors.setAllowedMethods(List.of("GET", "POST", "PATCH"));
        cors.setAllowedHeaders(List.of(
            "Content-Type",
            "X-CSRF-Token",
            "Authorization"
        ));

        cors.setExposedHeaders(List.of("X-Request-ID"));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Và Spring Security chain (phần authorization minh họa, chưa phải ứng dụng hoàn chỉnh):

~~~java
import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .cors(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated()
            );

        // Với cookie-based mutating endpoints, cấu hình CSRF
        // theo kiến trúc và client; không tắt CSRF vì có CORS.
        return http.build();
    }
}
~~~

**Điều kiện và giới hạn của ví dụ:**

- **Allowed origins** là tập chính xác; không truyền Origin từ request vào allowlist.
- **AllowCredentials=true** chỉ khi ứng dụng thật sự có credentialed CORS use case.
- **"/api/**"** chỉ áp cho API; route khác cần review riêng.
- **.cors(withDefaults())** cho Spring Security phối hợp với cấu hình CORS. CORS preflight cần được xử lý trước xác thực session phù hợp.
- Tùy phiên bản Spring/Security, nhiều SecurityFilterChain hoặc nhiều **CorsConfigurationSource** có thể cần liên kết bean/chains rõ ràng, tránh dùng autoconfiguration mơ hồ.
- **CSRF chưa được tắt** ở ví dụ; chính sách thực tế phải có token hoặc biện pháp tương đương đúng ngữ cảnh.
- Mỗi endpoint vẫn cần authorization theo user/resource/tenant. Cấu hình CORS không tự cấp quyền nghiệp vụ.
- Nên kiểm response cuối cùng từ staging sau ingress/gateway, không chỉ unit test bean.

### 14.3. Vì sao @CrossOrigin mặc định có thể quá rộng?

Trong Spring, **@CrossOrigin** có các giá trị mặc định cho phép nhiều origin, header và method theo mapping; **allowCredentials không bật mặc định**. Với API public không có dữ liệu riêng, điều đó có thể hợp lý. Nhưng khi dùng với API chứa dữ liệu theo người dùng, cần chính sách nguồn cụ thể và hiểu đầy đủ cách Spring Security phối hợp.

Ví dụ dễ cần review:

~~~java
@CrossOrigin
@GetMapping("/api/v1/me")
Profile me() { ... }
~~~

**Không vội gọi confirmed data leak**, vì chưa biết ACAC, cookie flow, gateway, response và threat model. Tuy nhiên việc khai báo rộng trong controller dữ liệu riêng nên được kiểm về policy và các lớp còn lại.

### 14.4. allowedOriginPatterns có thể khớp rộng hơn mong muốn

Trong Spring, **allowedOrigins("*")** không được phép kết hợp với **allowCredentials=true** theo cách trả wildcard cho credentialed requests; framework có kiểm tra. **allowedOriginPatterns** hỗ trợ match pattern và có thể trả **matched origin cụ thể** ngay cả khi credentials được cho phép.

Điều này có nghĩa:

~~~java
// Phản ví dụ về trust boundary quá rộng:
cors.setAllowedOriginPatterns(List.of("*"));
cors.setAllowCredentials(true);
~~~

**Không phải cấu hình tương đương với ACAO:\*** mà browser sẽ chặn: nó có thể khiến server trả **origin cụ thể của người gọi**, kèm ACAC=true, tạo rủi ro tương tự phản chiếu Origin tùy ý. Hãy dùng **allowedOrigins** hữu hạn khi có thể; nếu thật sự dùng patterns, phải xác minh ownership từng miền được match và test case âm tính.

### 14.5. Không giải quyết lỗi CORS bằng cách tắt Spring Security

Một lỗi OPTIONS 401/403 không nên dẫn đến việc:

- Tắt toàn bộ security filter chain.
- Cho mọi endpoint **permitAll()**.
- Bỏ CSRF trên toàn bộ ứng dụng có cookie session.
- Cho phép mọi origin, mọi method, mọi header và credentials cùng lúc.
- Bật CORS trên các endpoint admin hoặc internal không cần cross-origin access.

Sửa **thứ tự xử lý CORS/preflight**, policy và cấu hình frontend đúng, giữ các kiểm tra authn/authz/CSRF cho actual requests.

## 15. Gateway/reverse proxy/CDN: phản hồi cuối cùng mới có hiệu lực

Một request có thể đi qua:

~~~mermaid
flowchart LR
    B["Browser"] --> G["CDN / reverse proxy"]
    G --> S["Spring Security / CORS layer"]
    S --> A["Controller / data access"]
    A --> S
    S --> G
    G --> B
    G -. "Có thể thêm/ghi đè ACAO" .-> B
~~~

Các trường hợp thường gặp:

- Spring chỉ cho phép frontend A, nhưng gateway lại **thêm ACAO tùy ý**.
- Gateway cho phép origin chính xác, nhưng backend tự thêm wildcard dẫn đến **header trùng**.
- CDN cache response của origin A rồi trả cho origin B vì thiếu **Vary: Origin** hoặc cache policy.
- Reverse proxy rewrite path khiến **/admin/** chịu policy **/public/**.
- Error pages/redirect có CORS headers khác với response 200.
- CORS policy ở staging khác production do biến môi trường, cần test riêng.

**Kiểm response trên wire qua DevTools/ZAP**, không chỉ suy từ config ở một lớp. Một request với Origin không nằm trong allowlist không nên được gateway sửa ACAO thành chính Origin đó.

### 15.1. Không dùng CORS để chặn service-to-service

Một service backend, curl, mobile client hoặc script server-side **không bị browser CORS enforcement** theo cách JavaScript trang web bị hạn chế. Nếu API internal cần hạn chế truy cập, dùng **authentication, authorization, network segmentation, mTLS, API gateway policies** và logging phù hợp.

### 15.2. Cache dữ liệu riêng phải tách theo user/tenant

**Vary: Origin** không thay cache isolation theo session/user/tenant. Với response chứa dữ liệu riêng, cân nhắc:

~~~http
Cache-Control: private, no-store
Vary: Origin
~~~

Cấu hình thực tế phụ thuộc chính sách cache và nội dung. Nếu response được cache bởi CDN dùng chung, phải kiểm **cache key**, điều kiện cache và dữ liệu theo identity; CORS header đúng trên response cache sai vẫn không giải quyết mọi rủi ro.

## 16. Kế hoạch thử nghiệm CORS an toàn với hai origin giả

Sử dụng staging sandbox gồm:

- **Frontend được tin cậy:** https://app.staging.example.test.
- **Frontend quản trị được tin cậy:** https://admin.staging.example.test.
- **Origin thử nghiệm không tin cậy:** https://untrusted-origin.test, do tổ chức sở hữu trong sandbox.
- **API thử nghiệm:** https://api.staging.example.test.
- **Tài khoản:** test-user-A, test-admin, session có dữ liệu giả.
- **Endpoint read-only:** GET /api/v1/me hoặc /api/v1/public/info.
- **Endpoint có side effect:** chỉ test riêng nếu được phê duyệt, có CSRF token và rollback.

**Không thử trên website của bên thứ ba**. Đừng tạo trang ngoại vi thu dữ liệu thật; chỉ cần một origin test do đội kiểm thử kiểm soát.

### 16.1. Ma trận mục tiêu

| Case | Resource | Origin | Credentials | Kỳ vọng |
|---|---|---|---|---|
| C01 | /api/v1/public/info | trusted | omit | Đọc thành công |
| C02 | /api/v1/public/info | untrusted | omit | Có thể được phép nếu API public dùng wildcard |
| C03 | /api/v1/me | trusted | include, cookie test | Đọc được profile test |
| C04 | /api/v1/me | untrusted | include | Không cho script đọc dữ liệu riêng |
| C05 | /api/v1/me | untrusted | omit | Không có auth/không được đọc riêng |
| C06 | /api/v1/me | Origin: null | include | Không cho đọc riêng |
| C07 | /api/v1/me | near-match subdomain | include | Không cho đọc riêng |
| C08 | /api/v1/me | trusted HTTP thay HTTPS | include | Không cho cross-origin đọc |
| C09 | /api/v1/me | trusted port khác | include | Không cho cross-origin đọc |
| C10 | /api/v1/profile PATCH | trusted, preflight | include | CORS preflight đúng + actual action được quyền |
| C11 | /api/v1/profile PATCH | untrusted, preflight | include | Preflight không cấp quyền; actual không chạy bởi browser nếu bị chặn |
| C12 | simple POST test | untrusted | include nếu được phép thử | CSRF defense bảo vệ side effect, dù CORS chặn read |
| C13 | /api/v1/me | trusted, session hết hạn | include | Authentication từ chối |
| C14 | /api/v1/me | trusted, role thấp | include | Authorization đúng object/field |
| C15 | /api/v1/me | trusted | include, cache warm | Không lẫn response origin/user khác |

### 16.2. Kỳ vọng security vs functionality

Một bài kiểm tốt gồm cả:

- **Positive:** frontend hợp lệ đọc được response đúng theo hợp đồng.
- **Negative:** origin không tin cậy không đọc được response riêng qua browser.
- **Preflight:** method/header hợp lệ được cấp phép, không làm vô hiệu actual authorization.
- **CSRF:** request thay đổi trạng thái trái ý người dùng bị chặn tại server.
- **Cache:** request từ origin A không làm lộ response sang B.
- **Regression:** khi thay đổi cấu hình, những use case hợp lệ vẫn hoạt động.

**Không nên đóng finding chỉ bằng “untrusted origin fetch thất bại”** nếu thất bại do hết session, thiếu cookie hoặc tài nguyên không còn tồn tại. Cần baseline và xác minh preconditions.

## 17. Kiểm tra CORS bằng HTTP client: hữu ích nhưng có giới hạn

Có thể dùng curl trong staging để **quan sát server trả những CORS headers nào** theo một Origin nhất định:

~~~bash
# Chỉ chạy với hostname staging do tổ chức sở hữu.
curl -i \
  -H "Origin: https://app.staging.example.test" \
  https://api.staging.example.test/api/v1/public/info
~~~

So với origin không tin cậy giả lập:

~~~bash
curl -i \
  -H "Origin: https://untrusted-origin.test" \
  https://api.staging.example.test/api/v1/public/info
~~~

Với preflight:

~~~bash
curl -i -X OPTIONS \
  -H "Origin: https://app.staging.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token" \
  https://api.staging.example.test/api/v1/profile
~~~

**Giới hạn:** curl có thể tự đặt **Origin** tùy ý và **không thực thi CORS như browser**. Nó có thể đọc HTTP response dù response thiếu ACAO hoặc có ACAO sai. Vì vậy curl test **phản hồi header của server**, không tự chứng minh script ở origin không tin cậy đọc được dữ liệu bằng browser.

### 17.1. Không gửi Cookie thật trong CLI test

Nếu cần test authenticated response, dùng cookie/token sandbox được quản lý qua secret store và kênh chạy kiểm thử an toàn; không đặt literal token vào script, command history hoặc report. Chỉ dùng tài khoản giả, dữ liệu giả và endpoint read-only.

### 17.2. Vì sao Origin có thể vắng mặt?

Không phải mọi request HTTP đều có Origin header. Browser gửi Origin trong các trường hợp theo Fetch/CORS; một request điều hướng bình thường hoặc client không phải browser có thể khác. **Không thấy Origin trên một GET không đủ kết luận CORS lỗi**. Ngược lại, backend không được dùng sự hiện diện của Origin như bằng chứng user đã xác thực.

## 18. Kiểm tra trong browser: đây mới là quyết định CORS thật

Một trang thử nghiệm đặt tại **origin do đội kiểm thử sở hữu** có thể chạy JavaScript fetch tới API staging. Browser DevTools Network/Console cho biết:

- Preflight có được gửi không?
- Request có Cookie hay không (phần DevTools hiển thị theo chính sách)?
- API trả header ACAO/ACAC nào?
- JavaScript nhận được **Response** hay Promise reject với lỗi CORS?
- Body mà JS thật sự có thể đọc chứa dữ liệu nào?
- Có redirect/401/403/cache khiến test vô nghĩa không?

### 18.1. Mẫu script read-only trên trang được cấp phép

~~~javascript
async function checkCorsReadOnly() {
  const target =
    "https://api.staging.example.test/api/v1/me";

  try {
    const response = await fetch(target, {
      method: "GET",
      mode: "cors",
      credentials: "include",
      cache: "no-store"
    });

    // Không đưa body/PII/token vào console chung.
    return {
      readable: true,
      status: response.status,
      contentType: response.headers.get("content-type")
    };
  } catch (err) {
    return {
      readable: false,
      errorClass: err?.name ?? "Error"
    };
  }
}
~~~

**Quan trọng:** Promise reject có thể do **DNS/TLS/network/abort**, không riêng CORS. Đọc DevTools, kiểm baseline và correlation ID trước khi kết luận. Khi đánh giá rò dữ liệu, có thể dùng một **marker giả cố định do test tạo**, không in dữ liệu cá nhân hoặc JSON đầy đủ ra log.

### 18.2. Mã test có Origin không tin cậy

Cùng hàm trên được chạy ở **https://untrusted-origin.test** trong sandbox. Test kỳ vọng **không readable** đối với **/api/v1/me**, với điều kiện:

1. Trình duyệt đã login test-user-A vào API hợp lệ.
2. Browser cookie policy được ghi nhận, không giả vờ credentials gửi nếu không có.
3. Tài nguyên /me có dữ liệu giả mà chỉ phiên user A được thấy.
4. Script chạy ở origin test thật, không chỉ cài Origin header thủ công.
5. Không thực hiện POST/PATCH hay ghi dữ liệu trong phép thử read-only.

Nếu response readable ở origin không đáng tin với user-specific data, có cơ sở **CORS misconfiguration thực sự có tác động**. Nếu không readable vì cookie bị chặn, cần ghi kết quả là **không tái hiện được trong cấu hình browser hiện tại**, tiếp tục xem policy.

## 19. Kiểm thử bằng OWASP ZAP proxy và DAST có điều kiện

ZAP có ích khi người kiểm thử muốn:

- Xem request/response và các header CORS trong **History**.
- Chặn/sửa **Origin** ở request để xem server phản ứng.
- Gửi một request với Origin hợp lệ và một request với Origin không hợp lệ.
- Xác minh **OPTIONS preflight**, ACAO/ACAC, status/redirect.
- Kiểm xem gateway/backend có thêm ACAO trùng lặp không.
- Liên hệ finding SAST về cấu hình backend với hành vi runtime.

**Nhưng ZAP/curl không phải browser CORS enforcement engine.** Khi ZAP resend một request, nó nhận được response HTTP dù browser sẽ chặn JavaScript đọc response đó. Muốn khẳng định browser readable, cần bước kiểm trong browser test thật.

### 19.1. Quy trình thủ công có kiểm soát

1. Xác nhận Scope ZAP chỉ có host staging và các origin thử nghiệm do tổ chức sở hữu.
2. Tạo tài khoản test và xác nhận /api/me trả profile giả cho browser tin cậy.
3. Mở browser test qua ZAP, lưu baseline request/response đã che secret.
4. Ghi lại CORS headers khi Origin là frontend hợp lệ.
5. Gửi request tương đương với Origin không hợp lệ bằng công cụ test được cho phép.
6. So ACAO/ACAC và Vary; xác định server phản chiếu Origin tùy ý hay kiểm allowlist.
7. Nếu có dấu hiệu rủi ro, dùng **browser origin test** với credentials hợp lệ để chứng minh hành vi đọc.
8. Kiểm CSRF riêng nếu request thay đổi trạng thái được duyệt; quan sát side effect server.
9. Phân loại finding theo mức bằng chứng; thêm regression test.

### 19.2. ZAP alert 40040

Tài liệu ZAP có **CORS Header (Scan Rule ID 40040)**, các biến thể bao gồm **CORS Misconfiguration**. Ở tài liệu được kiểm tra, rule này thuộc **Active Scan Rules beta**, với các biến thể như **40040-1**, **40040-2**, **40040-3** và mức risk khác nhau.

**Hệ quả:**

- Không mặc định **Baseline Scan** đã chạy rule 40040, vì Baseline chủ yếu sử dụng spider/passive scan.
- Cần xác nhận add-on/rule 40040 có được cài, bật trong policy và thuộc quyền active testing hay không.
- Một alert có thể mô tả CORS header không chặt, nhưng **mức tác động cần xem dữ liệu, credentials mode và browser behavior**.
- Không có alert có thể do **rule chưa chạy, endpoint chưa được khám phá, auth fail hoặc không có response phù hợp**.
- Không tự nâng toàn bộ findings CORS thành high risk nếu API chỉ cung cấp dữ liệu công khai không credentials.

**Đừng chạy Full Scan chỉ để có alert CORS** khi chưa được cấp quyền active testing; có thể dùng kiểm tra header read-only và browser regression trước.

### 19.3. Tại sao sửa Origin ở ZAP chưa đủ cho kết luận?

Khi ZAP sửa **Origin: https://untrusted-origin.test** trên một request vốn được browser tạo từ frontend hợp lệ, server có thể phản chiếu origin ấy. Điều này cho thấy **server-side CORS policy có thể sai**, nhưng JavaScript của frontend vẫn chạy ở origin cũ. Browser test độc lập mới xác minh được script ở origin không tin cậy có đọc body hay không.

Vì vậy báo cáo nên tách:

~~~text
Server header observation:
  ACAO phản chiếu Origin không hợp lệ?

Browser enforcement observation:
  Origin test không tin cậy có đọc response?

Credential observation:
  Cookie/session thật sự được gửi? Có auth hợp lệ?

Data classification:
  Nội dung public hay user-specific/tenant-specific?
~~~

## 20. SAST: tìm cấu hình CORS nguy hiểm trước khi deploy

**SAST** có thể kiểm source/config nhằm phát hiện các dấu hiệu:

- **Access-Control-Allow-Origin** gán trực tiếp từ request **Origin** mà không có allowlist.
- **allowCredentials(true)** đi cùng **allowedOriginPatterns("*")**.
- Cấu hình **@CrossOrigin** quá rộng trên controller dữ liệu user-specific.
- Regex/so chuỗi **contains/endsWith** dùng để quyết định origin.
- Cấu hình CORS nhiều tầng (Spring + gateway) mâu thuẫn hoặc ghi đè.
- CORS policy vô tình áp lên **/admin**, **/internal** hoặc endpoint không cần browser cross-origin.
- Cache response động theo Origin thiếu Vary; dữ liệu riêng không có cache isolation.
- Các cấu hình khác nhau theo environment/profile không được kiểm.

**Không coi một pattern đơn lẻ là confirmed data exposure**. SAST thiếu thông tin về deployment, frontend origin thực, cookie và các lớp điều khiển ở gateway.

### 20.1. Semgrep rule review-only cho Spring

Một rule minh họa giúp kiểm kê nơi có thể dùng origin patterns rộng:

~~~yaml
rules:
  - id: java-review-broad-cors-origin-pattern
    languages: [java]
    severity: WARNING
    message: >
      Review wildcard CORS origin patterns and whether
      credentialed or sensitive APIs are exposed.
    pattern-either:
      - pattern: $C.addAllowedOriginPattern("*")
      - pattern: $C.setAllowedOriginPatterns(List.of("*"))
~~~

**Đây là rule học thuật phạm vi hẹp**, không bao phủ mọi Java syntax (Arrays.asList, Kotlin, property files, gateway, annotations) và không xác định có ACAC=true hay không. Rule cần được **semgrep --validate** và **semgrep --test** với fixtures trong CI trước khi dùng làm gate. Trên những bản/framework hợp lệ khác, pattern cần điều chỉnh.

### 20.2. Những ca false positive của rule trên

- Pattern được dùng cho API **công khai**, không nhận credentials và chỉ trả dữ liệu public.
- Origin patterns rộng được cấu hình trong **test profile** không được deploy.
- Có lớp gateway cuối cùng giới hạn ACAO chính xác đã được xác minh.
- Rule chỉ thấy một factory nhưng configuration đó không được dùng.

Dù vậy, nếu cùng config được dùng cho dữ liệu người dùng và ACAC=true, nên đánh giá kỹ browser credential flow. Không tự tắt rule toàn repository vì một ca không áp dụng.

### 20.3. CodeQL có thể giúp thế nào?

CodeQL hỗ trợ phân tích mã, cấu hình và luồng dữ liệu qua **custom queries/models** cho những pattern CORS cụ thể. **Không giả định có một truy vấn built-in duy nhất kiểm đầy đủ toàn bộ CORS của mọi framework, proxy và browser**. Khi dùng CodeQL, ghi rõ rule/query pack version, query id và những nguồn dữ liệu nó mô hình hóa.

Trong triage:

1. Xác định code nào thực sự tạo **ACAO/ACAC**.
2. Xác định nguồn **Origin** và policy allowlist.
3. Xem điều kiện credentials được bật.
4. Kiểm call path của middleware/controller và thứ tự thực thi.
5. Xem cấu hình gateway và environment profile mà SAST không thấy được.
6. Kiểm hành vi runtime ở ZAP/browser test.

**SAST tìm chỗ có thể sai; DAST/browser chứng minh chính sách thực tế.**

## 21. False positive, false negative và thiếu độ phủ

### 21.1. False positive điển hình

| Cảnh báo | Vì sao có thể chưa phải lỗ hổng | Cách xác minh |
|---|---|---|
| ACAO:\* trên public assets | Dữ liệu được thiết kế công khai | Xem classification và credentials |
| ACAO:\* + ACAC:true | Browser chặn credentialed response với wildcard | Test browser, xem side effects/CSRF riêng |
| Header phản chiếu Origin | Có thể chỉ phản chiếu sau allowlist đúng | Thử origin ngoài allowlist |
| @CrossOrigin không chỉ rõ origins | Mặc định Spring không bật credentials | Kiểm runtime/gateway và dữ liệu |
| Origin rộng ở test config | Không deploy vào production | Gắn build/profile, kiểm artifact |
| CORS error do OPTIONS 401 | Là lỗi cấu hình chức năng, không tự data leak | Kiểm preflight/security order |
| Access-Control-Expose-Headers có custom header | Header chỉ là request ID, không có secret | Kiểm dữ liệu và purpose |

### 21.2. False negative hoặc coverage gap

- Scanner chỉ test public endpoint, bỏ **/me** và API sau login.
- Không có **cookie/session** hoặc browser test đang chặn third-party cookies; không nhìn thấy kịch bản khác.
- ZAP Baseline không chạy rule active 40040.
- Policy nằm ở CDN/gateway ngoài repo, SAST không đọc được.
- Origin allowlist có wildcard subdomain nhưng scanner chưa thử những nguồn không tin cậy có thực.
- Response cache không được warm theo thứ tự origin/user để lộ sai.
- CORS khác nhau giữa response 200, 302, 401, 403 hoặc 500.
- API trả dữ liệu theo role/tenant, test chỉ dùng một tài khoản.
- Browser policy khác nhau theo profile, extension hoặc origin context.
- Route dùng method/header yêu cầu preflight nhưng test chỉ gọi GET.
- Một environment được cấu hình hẹp nhưng production profile mở quá rộng.

**Phân biệt:** một test chưa chạy hoặc thiếu cookie là **coverage gap/incomplete**; có tình huống sai thật được xác minh mà scanner bỏ sót mới là **false negative** đối với scanner ấy.

### 21.3. Nhãn triage

| Nhãn | Khi dùng | Bằng chứng |
|---|---|---|
| **Confirmed CORS exposure** | Origin không tin cậy thực sự đọc dữ liệu riêng qua browser | Cookie path + ACAO/ACAC + response marker |
| **Risky CORS policy / needs hardening** | Origin allowlist quá rộng nhưng impact chưa tái hiện | Config + Origin header comparison |
| **Functional CORS failure** | Trusted frontend bị chặn vì preflight/header | DevTools, request/response và policy |
| **False positive** | Rule hiểu sai public resource hoặc browser behavior | Code + runtime tests |
| **CSRF finding** | Hành động thay đổi trạng thái xảy ra trái policy | Server side effect, không chỉ CORS error |
| **Coverage gap** | Thiếu origin/role/endpoint/browser/session | Ma trận thiếu test |
| **Scanner incomplete** | Tool/add-on/auth/network lỗi | Job status, logs |
| **Accepted risk** | Ngoại lệ được chủ quyền phê duyệt | Owner, thời hạn, điều kiện xét lại |

## 22. Các tình huống cần xem kỹ trong ứng dụng SPA và microservices

### 22.1. SPA chỉ hoạt động trong development khi CORS rộng

Frontend dev thường ở **http://localhost:3000** còn backend staging ở HTTPS host riêng. Để sửa lỗi browser, nhóm có thể bật wildcard và allowCredentials. Vấn đề là config dev vô tình đi lên staging/prod.

**Giải pháp:** tách exact allowed origins theo environment, có test config profile và deployment artifact. Với cùng-origin production frontend/API, cân nhắc reverse proxy để tránh CORS không cần thiết.

### 22.2. API gateway quản lý CORS, nhưng backend cũng bật

Khi gateway và service cùng xuất ACAO, kết quả có thể là duplicate hoặc policy ghi đè. **Không chỉ đọc header ở Spring unit test**; kiểm response cuối của gateway. Cần phân công một nơi sở hữu chính sách hoặc bảo đảm merge chuẩn và kiểm được.

### 22.3. Microfrontend và tenant custom domains

Một SaaS có thể cần cho phép nhiều custom domains của khách hàng. Đừng tự dùng **Origin: * + credentials** hoặc wildcard subdomain quá rộng. Nên:

1. Quản lý domain theo tenant, có xác minh ownership.
2. Chỉ cho phép origin đã được đăng ký/duyệt cho đúng tenant và chức năng.
3. Không để một tenant đăng ký origin của tenant khác.
4. Kiểm phiên, membership và dữ liệu theo tenant ở server.
5. Có cơ chế thu hồi origin, xử lý domain hết hạn hoặc chuyển chủ.
6. Cache policy CORS theo origin/tenant đúng.
7. Test hai tenant A/B bằng origin giả và dữ liệu giả.

**CORS không thay tenant isolation**. Một origin được phép chỉ định kênh đọc qua browser; object-level authorization vẫn phải quyết định dữ liệu nào người đó được xem.

### 22.4. Private Network Access và browser feature mới

Một số phiên bản browser có cơ chế tăng kiểm soát các request từ website đến địa chỉ mạng riêng/localhost, đôi khi với preflight/header liên quan **Private Network Access**. Hành vi và hỗ trợ thay đổi theo browser.

**Không dùng cơ chế browser đang phát triển làm ranh giới bảo vệ duy nhất cho API nội bộ.** Hệ thống vẫn cần network controls, authn/authz và chính sách origin riêng, và bài test phải ghi browser version.

## 23. CI/CD: kiểm CORS bằng tests thay vì chỉ xem YAML

~~~mermaid
flowchart TD
    P["Pull request"] --> A["Unit tests / config validation"]
    A --> S["SAST: Semgrep/CodeQL review"]
    S --> D["Deploy staging cô lập"]
    D --> H["HTTP tests: Origin, preflight, ACAO/ACAC/Vary"]
    H --> B["Browser tests: trusted vs untrusted origins"]
    B --> C["Cookie/CSRF/authz & side effect checks"]
    C --> E{"Assertions và coverage đạt?"}
    E -- "Không" --> F["Sửa config/code + regression"]
    F --> P
    E -- "Có" --> Z["DAST/ZAP theo quyền, triage alerts"]
    Z --> G["Release quality gate + evidence"]
~~~

### 23.1. Phân chia nhiệm vụ

| Lớp test | Điều kiểm được | Điểm mù |
|---|---|---|
| **Static config tests** | Allowlist, credentials flags, path mapping | Chưa thấy gateway runtime |
| **Semgrep/CodeQL** | Pattern phản chiếu, origins rộng, source→header | Thiếu browser/cookie context |
| **HTTP integration tests** | Header theo từng Origin, preflight và error responses | Không thực thi SOP/CORS |
| **Browser E2E tests** | JS có đọc response hay bị browser chặn | Phụ thuộc browser/cookie profile |
| **ZAP manual/active theo quyền** | HTTP evidence, tìm origin policy bất thường | Không tự hiểu dữ liệu nhạy cảm/CSRF |
| **Security unit tests** | Authn/authz/CSRF/tenant isolation | Không thay browser test |
| **CDN/gateway tests** | Header cuối và cache behavior | Chỉ đúng môi trường được test |

### 23.2. Regression matrix tối thiểu

~~~text
Origins:
  trusted-app
  trusted-admin
  untrusted-external
  near-match-host
  null
  different-scheme
  different-port

Resources:
  public-info
  authenticated-profile
  user-specific-invoice
  admin-report
  mutating-profile-update

Credentials:
  omit
  include + valid test session
  include + expired test session

Requests:
  simple GET
  preflighted PATCH
  simple POST for separate CSRF test

Assertions:
  exact ACAO or absent ACAO as appropriate
  ACAC only where required
  Vary and cache policy correct
  browser readable only for approved origin
  authorization independent of CORS
  no unintended side effect
~~~

### 23.3. Chặn release theo điều gì?

- **FAIL:** browser origin không tin cậy đọc được dữ liệu riêng trong điều kiện được phép thử; hoặc test CSRF/authz xác minh side effect không được phép.
- **FAIL/REVIEW theo policy:** config dự kiến bảo mật nhưng dùng reflection/wildcard pattern rộng cho credentialed API.
- **INCOMPLETE:** browser test không có session, bị network error, không verify được cookie, staging khác production config, tool lỗi.
- **COVERAGE_GAP:** chưa thử origin null, custom-domain tenant, admin route, error responses hoặc CDN cache.
- **PASS:** những kịch bản trong scope đạt assertions, scan health đầy đủ.
- **ACCEPTED_EXCEPTION:** ngoại lệ có owner, lý do, phạm vi và thời hạn.

**Không dùng “ZAP 0 alerts = PASS”** nếu chưa kiểm rule hoạt động, auth, origin matrix và dữ liệu thực sự được phép đọc.

### 23.4. Bằng chứng cần lưu

- Commit/build và environment.
- Frontend/API origins, allowed origins policy và người sở hữu.
- Browser/version, cookie policy, test account role.
- Request Origin, method, headers CORS, status và content type.
- JS readable/unreadable result với marker giả; không lưu PII/token.
- Preflight request/response và cache Vary.
- CSRF test side effect nếu có.
- ZAP/rule version, SAST rule ID và false positive triage.
- Danh sách coverage gaps, người phụ trách, thời hạn.

## 24. Phương pháp báo cáo finding CORS có tác động

Một report nên tách **cấu hình**, **bằng chứng browser** và **tác động**:

~~~text
Finding: CORS-TEST-001
Environment: isolated staging
Build: commit-placeholder

API:
  GET /api/v1/me
  Sensitive response: test user's profile marker only

Trusted frontend origin:
  https://app.staging.example.test

Untrusted test origin:
  https://untrusted-origin.test
  Controlled by: authorized security test team

Observed server behavior:
  ACAO: [actual value]
  ACAC: [actual value]
  Vary: [actual value]

Browser test:
  Browser/version: [actual]
  credentials mode: include
  Cookie sent: [yes/no/unknown; no secret value]
  Script could read test marker: [yes/no/incomplete]

Assessment:
  confirmed exposure / risky policy / not reproducible / false positive

Remediation:
  exact allowlist for credentialed API
  no arbitrary Origin reflection
  authn/authz and CSRF separately verified
  cache Vary/Cache-Control checked

Evidence:
  sanitized request/response IDs, screenshots if allowed
  owner, date, regression test ID
~~~

**Đừng điền “script could read: yes” chỉ vì curl trả body**. Trạng thái đọc được phải dựa trên browser thật hoặc một test môi trường thực thi CORS tương đương đã được xác minh.

## 25. Những lỗi cấu hình và cách gỡ rối

| Triệu chứng | Nguyên nhân có thể | Cách kiểm an toàn |
|---|---|---|
| Fetch rejected, server trả 200 | ACAO thiếu/sai, ACAC thiếu, Origin không match | So DevTools response CORS |
| Credentials include với ACAO:\* bị chặn | Browser không cho wildcard với credentials | Dùng explicit allowlist nếu cần credentials |
| OPTIONS trả 401 | Security filter chặn preflight không cookie | CORS processing trước auth session |
| OPTIONS trả 405 | Gateway/router chưa xử lý preflight | Kiểm route/CorsFilter |
| Preflight PASS, actual request 403 | Authorization hoặc CSRF từ chối | Kiểm authn/authz/CSRF, không mở origin |
| Browser không gửi cookie | SameSite, Secure, Domain/Path, third-party policy, credentials mode | DevTools cookie reasoning, profile |
| curl đọc được response nhưng browser lỗi | curl không thực thi CORS | Browser test với origin thật |
| Origin untrusted được phản chiếu | Allowlist sai hoặc gateway ghi ACAO | Kiểm cuối đường response và code |
| Một số origin trả dữ liệu lẫn nhau | CDN/cache thiếu Vary hoặc partition | Test cache với marker giả |
| Origin null được chấp nhận | Policy quá rộng | Tắt null nếu không cần |
| Subdomain không tin cậy match allowlist | Wildcard/regex/suffix sai | So exact origins, review ownership |
| SPA dev hoạt động nhưng prod lỗi | Origin scheme/port/profile khác | Config theo môi trường, test build |
| ACAO xuất hai lần | Backend và gateway đều thêm | Phân công policy owner |
| JS không đọc custom header | Thiếu Access-Control-Expose-Headers | Expose đúng header cần dùng |
| Browser vẫn không preflight sau đổi policy | Preflight cache Max-Age | Profile test mới/kiểm cache |
| Tạo action nhưng fetch báo lỗi CORS | CORS chặn read sau khi action đã chạy | CSRF/side effect tests |
| ZAP không báo CORS | Rule 40040 active beta chưa chạy hoặc endpoint thiếu | Kiểm add-on/policy/coverage |
| ZAP báo CORS nhưng endpoint public | Chưa chắc impact | Xem data classification/credentials |
| CORS thay đổi giữa 200/401 | Middleware/gateway handling lỗi | Test error responses |
| Một origin login được nhưng user khác lộ dữ liệu | Authz/tenant isolation khác CORS | Test policy object-level |

## 26. Các ngộ nhận thường gặp

**Ngộ nhận 1: CORS có thể chặn mọi HTTP request từ nguồn khác.** Sai: CORS chủ yếu là browser enforcement cho cross-origin đọc, và preflight một số loại request. Backend phải tự bảo vệ các thao tác.

**Ngộ nhận 2: ACAO:\* cộng ACAC:true luôn làm lộ cookie data.** Sai: browser chặn credentialed response với wildcard. Cấu hình sai nhưng không tự bằng một vụ rò dữ liệu đã xác nhận.

**Ngộ nhận 3: Phản chiếu Origin là hợp lệ vì server trả đúng Origin đã gửi.** Chỉ đúng nếu origin đó **được kiểm allowlist chặt**. Phản chiếu không kiểm là nguy cơ.

**Ngộ nhận 4: SameSite=Lax làm cookie không bao giờ đi qua cross-origin.** Sai: cross-origin và cross-site khác nhau; same-site subdomains có thể gửi cookie theo policy.

**Ngộ nhận 5: Bật ACAC=true khiến trình duyệt tự gửi cookie.** Sai: client credentials mode và browser cookie policy quyết định việc gửi.

**Ngộ nhận 6: OPTIONS phải yêu cầu login như GET/POST.** Preflight chuẩn không mang cookie authentication; phải xử lý CORS trước session auth, nhưng actual requests vẫn phải xác thực và phân quyền.

**Ngộ nhận 7: CORS preflight thành công chứng minh endpoint cho phép PATCH.** Sai: đó là phép kiểm cross-origin về method/header, không phải quyền nghiệp vụ.

**Ngộ nhận 8: Nếu browser không đọc được response thì CSRF không thể xảy ra.** Sai: server có thể xử lý simple request trước khi browser chặn read.

**Ngộ nhận 9: CORS lỗi có nghĩa dữ liệu server không trả.** Sai: HTTP response có thể có body nhưng browser không expose cho script.

**Ngộ nhận 10: curl với Origin header giống một website thật.** Sai: curl không bị SOP/CORS chặn và tự tạo Origin tùy ý.

**Ngộ nhận 11: @CrossOrigin ở Spring tự bật credentials.** Không phải mặc định; phải kiểm allowCredentials và lớp gateway.

**Ngộ nhận 12: CSP connect-src trên frontend đủ sửa CORS API.** Sai: CSP của một trang không kiểm soát mọi origin khác đã được API cho phép.

**Ngộ nhận 13: Cho phép mọi subdomain của tổ chức là an toàn.** Cần xem user-controlled hosting, subdomain takeover, staging và domain lifecycle.

**Ngộ nhận 14: Vary: Origin làm phản chiếu Origin an toàn.** Không: Vary liên quan cache, không phải phép kiểm origin.

**Ngộ nhận 15: Một lỗi SAST hoặc ZAP về CORS luôn là rò rỉ nghiêm trọng.** Phải kiểm dữ liệu nhạy cảm, credential flow, browser behavior và phạm vi thực.

## 27. Bài tập thực hành và đáp án

### Bài A — ACAO wildcard và credentials

**Tình huống:** Server trả ACAO:\* và ACAC:true. Browser fetch từ origin khác với credentials: include bị TypeError, nhưng curl đọc được JSON.

**Hỏi:** có thể ghi “origin khác đọc được dữ liệu có Cookie” không?

**Đáp án:** **Không.** Curl không áp CORS; browser chặn wildcard trong credentialed CORS. Ghi sai cấu hình và kiểm CSRF/actual side effect riêng; chưa có bằng chứng browser exposure.

### Bài B — Server phản chiếu Origin

**Tình huống:** GET /me với Origin không tin cậy trả ACAO bằng chính Origin ấy và ACAC:true. Browser sandbox dùng test session có Cookie gửi đi, script đọc được marker riêng của user.

**Hỏi:** kết luận?

**Đáp án:** Có cơ sở **confirmed credentialed CORS exposure** đối với dữ liệu giả và endpoint/điều kiện đã test. Sửa allowlist, test mọi response và cookie flow.

### Bài C — Origin null

**Tình huống:** API private trả ACAO:null và ACAC:true; browser sandbox origin null đọc được profile test.

**Hỏi:** rủi ro?

**Đáp án:** Server tin một nhóm origin opaque/null không đại diện domain riêng cụ thể. Nên từ chối null cho API riêng, kiểm lại yêu cầu thiết kế.

### Bài D — Subdomain trông giống domain tin cậy

**Tình huống:** Backend dùng origin.includes("trusted.example.test") nên một hostname dài hơn vẫn được chấp nhận.

**Hỏi:** nên sửa thế nào?

**Đáp án:** Parse/so origin chính xác theo scheme, host, port; allowlist hữu hạn, không so substring. Test near-match âm tính.

### Bài E — SameSite và cross-origin

**Tình huống:** Frontend tại app.example.test, API tại api.example.test, đều HTTPS. Cookie SameSite=Lax vẫn được gửi với fetch credentials: include.

**Hỏi:** có mâu thuẫn không?

**Đáp án:** Không. Hai origin khác nhau nhưng có thể cùng site; SameSite không đồng nghĩa Same-Origin Policy. CORS vẫn cần đúng.

### Bài F — OPTIONS bị 401

**Tình huống:** PATCH từ frontend hợp lệ luôn lỗi CORS. DevTools thấy OPTIONS 401 vì Spring Security yêu cầu session.

**Hỏi:** có nên permitAll toàn API không?

**Đáp án:** Không. Cấu hình xử lý preflight trước session authentication bằng Spring CORS integration; actual PATCH vẫn phải authn/authz/CSRF.

### Bài G — CSRF và browser CORS error

**Tình huống:** Browser từ origin test gửi simple POST được phép thử, script không đọc được response vì thiếu ACAO; database sandbox vẫn thay đổi.

**Hỏi:** test nào đã thất bại?

**Đáp án:** Có nguy cơ **CSRF/authorization** nếu thay đổi là trái policy. CORS chặn đọc response không ngăn side effect. Cần kiểm CSRF token và identity.

### Bài H — Public font asset

**Tình huống:** Máy chủ tài nguyên public font trả ACAO:\*, không có ACAC.

**Hỏi:** có phải CORS data exposure không?

**Đáp án:** Không nếu tài nguyên thực sự public và không nhận dữ liệu riêng. Có thể là chính sách phù hợp.

### Bài I — ZAP 40040 không phát cảnh báo

**Tình huống:** CI chỉ chạy zap-baseline.py trên trang chủ public. Nhóm kết luận authenticated CORS an toàn.

**Hỏi:** đúng không?

**Đáp án:** Không. Rule 40040 thuộc active beta theo tài liệu kiểm tra; baseline không chạy active rule, lại chưa thấy endpoint auth. Ghi coverage gap và test origin/cookie riêng.

### Bài J — Gateway và backend đều cấu hình CORS

**Tình huống:** Spring chỉ cho app.staging.example.test, nhưng gateway phản chiếu bất kỳ Origin và gắn ACAC:true.

**Hỏi:** cần sửa ở đâu?

**Đáp án:** Định nghĩa policy owner thống nhất và kiểm response cuối. Gateway đang mở rộng trust boundary; Spring config đúng bên trong không đủ bảo vệ response cuối.

### Bài K — Bearer token API

**Tình huống:** API chỉ chấp nhận bearer token trong Authorization. Origin không tin cậy được ACAO cho phép nhưng script ở đó không có token.

**Hỏi:** đã xác nhận lộ dữ liệu người dùng chưa?

**Đáp án:** Chưa. Cần xem liệu có cookie auth, anonymous sensitive response, token leak từ chỗ khác hay origin đáng tin bị chiếm; không tự coi CORS rộng là cách lấy token.

### Bài L — CDN và Vary

**Tình huống:** API phản hồi ACAO theo allowlist nhưng CDN bỏ Vary: Origin. Người dùng thấy CORS lỗi ngẫu nhiên sau cache warm.

**Hỏi:** hành động?

**Đáp án:** Kiểm response cuối, Vary/caching policy, cache key và tình trạng response riêng theo identity. Sửa cache policy, test luân phiên origin A/B và user fixtures; không chỉ đổi ACAO.

## 28. Câu hỏi tự đánh giá

**Câu 1.** Origin gồm những thành phần gì?

**Đáp án:** Scheme, hostname và effective port.

**Câu 2.** CORS bảo vệ điều gì chính?

**Đáp án:** Quy định khi nào browser cho JavaScript đọc một số cross-origin responses, cùng preflight cho những request đủ điều kiện.

**Câu 3.** Khi nào ACAO:\* phù hợp?

**Đáp án:** Khi tài nguyên thực sự được phép công khai cho bất kỳ origin, thường không cần credentialed CORS; không dùng làm policy mặc định cho user-specific API.

**Câu 4.** Vì sao ACAO:\* với ACAC:true không chứng minh browser data exposure?

**Đáp án:** Browser từ chối credentialed cross-origin read khi ACAO wildcard.

**Câu 5.** Phản chiếu Origin và allowlist-based reflection khác nhau ra sao?

**Đáp án:** Allowlist chỉ phản chiếu origin đã xác minh tin cậy; reflection tùy ý cho mọi origin có thể được đọc.

**Câu 6.** Preflight có gửi Cookie session không?

**Đáp án:** Không theo CORS preflight chuẩn; actual request mới có thể gửi cookie theo credentials mode và browser policy.

**Câu 7.** SameSite=Lax có chặn mọi cross-origin fetch không?

**Đáp án:** Không, vì cross-origin khác cross-site. Phải xét schemeful site và cookie attributes.

**Câu 8.** Vary: Origin dùng để làm gì?

**Đáp án:** Giúp cache biết response thay đổi theo Origin; không xác thực origin hoặc user.

**Câu 9.** Vì sao curl đọc JSON không chứng minh JavaScript ở origin bất kỳ đọc được?

**Đáp án:** Curl không thực thi SOP/CORS của browser.

**Câu 10.** Vì sao CORS không thay CSRF token?

**Đáp án:** Một simple request có thể được server xử lý dù browser không cho JS đọc response.

**Câu 11.** ZAP 40040 trong tài liệu được kiểm tra thuộc loại quét nào?

**Đáp án:** Active Scan Rules beta; cần xác nhận rule/add-on có bật và đã quét endpoint đúng.

**Câu 12.** Cách xác minh một CORS finding về dữ liệu người dùng là gì?

**Đáp án:** Kiểm origin không đáng tin, request có credentials thật, ACAO/ACAC đúng, browser JS đọc được dữ liệu giả và policy không cho phép hành vi ấy.

## 29. Checklist trước khi kết luận CORS an toàn

- [ ] Đã xác định frontend/API origins theo **scheme + host + port**.
- [ ] Đã phân biệt same-origin với same-site và cookie implications.
- [ ] API public và API chứa dữ liệu riêng có policy khác nhau khi cần.
- [ ] Đã liệt kê mọi origin thật sự cần cho frontend đáng tin.
- [ ] Không phản chiếu Origin tùy ý vào ACAO.
- [ ] Không allow Origin null cho API private nếu không có lý do đặc biệt đã kiểm.
- [ ] Không dùng substring/regex/suffix match mơ hồ.
- [ ] Không allow subdomain wildcard có origin do người dùng/bên thứ ba điều khiển.
- [ ] ACAO là một origin hợp lệ hoặc wildcard trong trường hợp phù hợp, không có danh sách phân cách bằng dấu phẩy.
- [ ] ACAC:true chỉ bật với credentialed cross-origin use case đã được duyệt.
- [ ] Đã hiểu wildcard ACAO + credentials bị browser chặn, không báo leak giả.
- [ ] Cookie SameSite/Secure/Domain/Path và browser third-party policy đã được kiểm.
- [ ] Browser fetch credentials mode phù hợp; không suy Cookie được gửi từ chữ include.
- [ ] OPTIONS preflight được xử lý trước session auth nếu áp dụng, nhưng actual request vẫn được bảo vệ.
- [ ] Đã kiểm Access-Control-Allow-Methods/Headers không thay authorization.
- [ ] Access-Control-Expose-Headers chỉ liệt kê header frontend cần.
- [ ] Vary: Origin và cache policies đúng với response dynamic.
- [ ] CDN/gateway không ghi đè policy Spring hoặc sinh ACAO trùng.
- [ ] Response 200/30x/401/403/5xx có hành vi CORS phù hợp.
- [ ] Đã thử origin hợp lệ, không hợp lệ, near-match, null, khác scheme và khác port.
- [ ] Đã thử simple GET và preflighted method/header.
- [ ] Đã kiểm browser thực sự cho đọc response, không dùng curl/ZAP thay browser.
- [ ] Nếu test cookie-authenticated data, chỉ dùng account và marker giả.
- [ ] Nếu test action có state, đã xác minh CSRF/authorization và side effect riêng.
- [ ] SAST findings được triage theo origin/credentials/data classification.
- [ ] ZAP active 40040 chỉ được chạy khi có approval/add-on/rule và scope phù hợp.
- [ ] Đã phân biệt confirmed exposure, risky policy, functional failure, false positive và incomplete.
- [ ] Report che token/cookie/PII, ghi browser, config, commit và môi trường.
- [ ] Có regression matrix và CI/CD gate cho CORS, CSRF và authz.
- [ ] Không tăng quyền, mở wildcard hay tắt Spring Security chỉ để hết CORS console error.

## Tài liệu tham khảo

- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — SOP, preflight, credentialed requests, browser behavior.
- [MDN — CORS Configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CORS) — cách áp CORS theo mức độ nhạy cảm và allowlist.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin) — cú pháp, wildcard, null và Vary.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials) — cơ chế credentialed responses và giá trị true.
- [MDN — CORS Wildcard Credentials Error](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSNotSupportingCredentials) — vì sao wildcard không dùng được với credentials.
- [WHATWG — Fetch Living Standard](https://fetch.spec.whatwg.org/) — CORS protocol, fetch credentials mode và preflight.
- [Spring Framework — CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html) — @CrossOrigin, allowedOrigins, allowedOriginPatterns và allowCredentials.
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) — xử lý preflight trước authentication và CorsConfigurationSource.
- [OWASP — Cross Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF khác CORS.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm quyền server-side.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — quy trình kiểm thử bảo mật web.
- [OWASP ZAP — CORS Header Rule 40040](https://www.zaproxy.org/docs/alerts/40040/) — active beta rule về CORS và các biến thể.
- [OWASP ZAP — Alert Details](https://www.zaproxy.org/docs/alerts/) — đối chiếu risk/type/status của rule đang dùng.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — SAST/custom rules bổ sung cho DAST.

**Ghi nhớ:** CORS chỉ có ý nghĩa khi đặt trong quan hệ **Origin nào được browser cho phép đọc response nào, với credentials thực sự ra sao**. **ACAO:\*** có thể hợp lệ cho public API; **ACAO:\* + ACAC:true** bị browser chặn trong credentialed CORS, trong khi **phản chiếu Origin tùy ý + ACAC:true** có thể làm lộ dữ liệu nếu cookie và browser policy cho phép. Muốn đánh giá đúng, phải kiểm **Origin/allowlist, preflight, credentials mode, SameSite, cache, browser enforcement và authz/CSRF riêng**. SAST (Semgrep/CodeQL) tìm cấu hình đáng ngờ; DAST (ZAP) và browser tests xác minh response thật, rồi duy trì regression và coverage gates trong CI/CD.
