# Quan sát lưu lượng và phân tích cảnh báo thụ động

## 1. Quan sát lưu lượng là nền tảng của DAST với OWASP ZAP

**OWASP ZAP (Zed Attack Proxy)** là một công cụ kiểm thử bảo mật ứng dụng web có thể đóng vai trò **proxy trung gian**, quan sát các HTTP request/response từ trình duyệt hoặc API client tới một ứng dụng đang chạy. Khác với **SAST**, nơi Semgrep hoặc CodeQL đọc mã nguồn mà không cần triển khai ứng dụng, ZAP phân tích **hành vi HTTP trong một môi trường cụ thể**: URL nào thực sự được gọi, cookie nào được gửi, header nào trả về và nội dung response có dấu hiệu cấu hình bảo mật đáng chú ý không.

Trong ZAP, **passive scanning (quét thụ động)** là hoạt động phân tích **những thông điệp đã được quan sát**. Scanner có thể đọc request/response và đưa ra alerts về các mẫu có rủi ro mà **không cần gửi payload tấn công riêng chỉ để kiểm tra rule thụ động**. Tuy vậy, **việc duyệt web, crawl bằng spider, đăng nhập, chạy API tests hay dùng một script ZAP Baseline vẫn có thể phát sinh HTTP requests tới target**. “Passive” mô tả **phép phân tích trên thông điệp**, không phải bảo đảm rằng toàn bộ workflow hoàn toàn không tạo lưu lượng hoặc không có side effects.

Ví dụ, khi một tài khoản test mở trang đơn hàng qua ZAP, History có thể ghi một response không đặt `Cache-Control` phù hợp hoặc session cookie thiếu một thuộc tính bảo vệ. Một passive rule có thể đánh dấu response đó. Người kiểm thử phải tiếp tục xác minh **đó là session cookie thật hay cookie phụ**, **nội dung có nhạy cảm không**, **HTTPS và browser context ra sao**, rồi mới đánh giá rủi ro.

Trong mô-đun **DEVSECOPS_SAST_DAST**, bài này thuộc chương **DAST với ZAP** và tập trung vào **quan sát lưu lượng, đọc cảnh báo thụ động, phân biệt evidence với giả định, giảm false positives và tích hợp kết quả có điều kiện vào CI/CD**. Mọi hoạt động thực hành chỉ thực hiện trên **ứng dụng/môi trường do nhóm sở hữu hoặc được cấp phép**, với dữ liệu và tài khoản tổng hợp.

## 2. Kết quả học tập mong đợi

Sau bài học, người đọc có thể:

1. Mô tả đúng vai trò **intercepting proxy**, HTTP History, Sites tree, Context và Passive Scan.
2. Cấu hình trình duyệt hoặc API client đi qua ZAP, hiểu yêu cầu **TLS trust/CA** trong phòng lab.
3. Quan sát và đối chiếu method, URL, headers, cookies, body, response code và redirects.
4. Phân biệt **passive scanner**, **traditional/AJAX spider**, **active scanner** và **manual replay**.
5. Đọc cấu trúc alert: rule, risk, confidence, evidence, parameter, request/response và phạm vi đã quan sát.
6. Phân tích cảnh báo liên quan **cookie, HSTS, CSP, MIME/nosniff, cache, CORS và information disclosure** mà không tự suy mức impact.
7. Xác minh **false positive, false negative, duplicate, thiếu authentication/coverage** bằng positive/negative controls.
8. Chạy ZAP Baseline có giới hạn, lưu reports, hiểu cảnh báo trong CI/CD và nguyên tắc **fail closed khi scan chưa hoàn tất**.
9. Kết hợp kết quả DAST với **Semgrep/CodeQL** và regression tests để sửa **nguyên nhân gốc** thay vì chỉ giấu alert.

## 3. SAST và DAST nhìn cùng ứng dụng qua hai lăng kính

| Câu hỏi | SAST: Semgrep/CodeQL | DAST: ZAP passive scanning |
|---|---|---|
| **Đầu vào phân tích** | Source code, cấu trúc cú pháp, dataflow và build model | HTTP requests/responses đã được proxy/crawler/client quan sát |
| **Có cần ứng dụng đang chạy?** | Thường không; CodeQL có thể cần build/extraction | Có, phải có HTTP target hoạt động |
| **Có biết code không?** | Có, theo ngôn ngữ và model | Không cần source; nhìn được hành vi giao thức |
| **Ví dụ bằng chứng** | Source→sink raw SQL, unsafe DOM call | Response thiếu header, cookie attributes, thông tin lộ ra response |
| **Giới hạn chính** | Không tự biết runtime deployment, auth/session thực | Không thấy route chưa được gọi hoặc code chưa deploy |
| **Đo coverage bằng gì?** | Module/files/language/rules/build path | Host/path/method/actor/session/API state đã thấy |
| **Có chứng minh BOLA không?** | Cần policy và review, không tự mặc định | Passive scan không tự so quyền hai actor; cần API negative tests |
| **Có tạo request để dò sâu không?** | Không | **Passive rule** không tự tấn công; spider/active/manual replay có thể gửi request |

**Một báo cáo không có ZAP alert không có nghĩa ứng dụng an toàn**: nếu trình duyệt chỉ truy cập `/login`, ZAP chưa quan sát `/api/orders` có đăng nhập. Tương tự, Semgrep/CodeQL không nhìn thấy response header của đúng reverse proxy staging nếu chỉ phân tích repository.

## 4. Cơ chế proxy và passive scan trong một vòng tương tác

```mermaid
flowchart LR
    A["Trình duyệt / API client (test account)"] -->|"HTTP(S) qua proxy"| B["ZAP local proxy"]
    B -->|"Forward normal requests"| C["Ứng dụng staging được cấp phép"]
    C -->|"HTTP(S) responses"| B
    B -->|"Original responses"| A
    B --> D["History / Sites tree"]
    D --> E["Passive scan queue + rules"]
    E --> F["Alerts: risk, confidence, evidence"]
    F --> G["Reviewer: kiểm raw HTTP, policy, context"]
    G --> H["Fix / exception / test lại"]
```

Trong một proxy workflow thông thường, ZAP giữ bản ghi giao thức trong **History** và sắp xếp endpoint trong **Sites tree**. Các **passive scan rules** xem xét những thông điệp đã đi qua proxy. Những công cụ khác trong ZAP, chẳng hạn spider, active scanner, fuzzer, request editor hoặc script, có thể **tự tạo request**; không được đánh đồng chúng với passive analysis.

### 4.1. Các mốc cần ghi trong lab

Trước khi quan sát, lưu **origin, ứng dụng/build digest, môi trường, ZAP version/add-ons, tài khoản/role, proxy settings và thời điểm**. Sau khi quan sát, ghi **tập routes/methods đã thấy**, trạng thái session, số alerts và kết quả triage. Không gộp các alerts của nhiều phiên/bản triển khai thành một phép đo không có provenance.

## 5. Quy tắc an toàn và phạm vi được phép kiểm thử

**Được phép thực hiện khi:**

- Target là ứng dụng thử nghiệm do nhóm sở hữu hoặc có phạm vi kiểm thử được phê duyệt.
- Có host/origin, đường dẫn, tài khoản, role, thời gian và giới hạn request đã thống nhất.
- Dữ liệu test tổng hợp, không lưu PII, bearer tokens hoặc cookie phiên thật trong artifact chia sẻ.
- Có phương án reset fixtures nếu duyệt/chạy API thay đổi state.
- Người thực hiện hiểu rằng **GET không phải lúc nào cũng vô hại** ở ứng dụng triển khai sai; việc crawl tự động có thể chạm route có side effects.
- Có giới hạn về request rate, timeout, API budget, kích thước response và outbound network.

**Không được suy** “ZAP ở chế độ passive nên có quyền quét mọi host”. Passive analysis của thông điệp đã quan sát khác với quyền tự ý phát sinh request tới production, service nội bộ hay bên thứ ba.

### 5.1. Môi trường demo đề xuất

Giả sử target `https://staging.example.test` là địa chỉ **minh họa**, không phải website đang được bài học quét. Các actors tổng hợp:

| Actor | Tenant | Quyền giả định | Marker dữ liệu |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | Xem order của Alice | `SYNTHETIC_ORDER_A` |
| `bob-blue` | `tenant-blue` | Xem order của Bob | `SYNTHETIC_ORDER_B` |
| `carol-red` | `tenant-red` | Xem order của Carol | `SYNTHETIC_ORDER_C` |
| `anonymous` | Không có | Chỉ xem trang công khai | Không có dữ liệu nhạy cảm |

Các actor này phục vụ **kiểm tra coverage/authentication và negative tests riêng**, không có nghĩa ZAP passive scan tự phát hiện BOLA chỉ từ một session.

## 6. HTTP message là đơn vị quan sát quan trọng

Một HTTP exchange gồm **request và response**. ZAP có thể hiển thị cả hai, bao gồm:

| Thuộc tính | Ví dụ | Điều cần lưu ý |
|---|---|---|
| HTTP method | `GET`, `POST`, `PUT`, `PATCH` | Method ảnh hưởng kỳ vọng về side effects |
| Scheme/origin/path | `https://staging.example.test/api/orders` | Đúng host và API version không? |
| Request headers | `Accept`, `Origin`, `Authorization` | Dữ liệu nhạy cảm cần redact |
| Request body | JSON/form data | Có PII/secrets hoặc quyền thay state không? |
| Response status | `200`, `302`, `401`, `403`, `500` | Không xem mọi `200` là thành công nghiệp vụ |
| Response headers | `Set-Cookie`, `Cache-Control`, `CSP` | Các security controls thực đang được gửi |
| Response body | HTML/JSON/JS/text | Có chứa dữ liệu nhạy cảm hoặc lỗi stack trace? |
| Timing và redirects | Latency/Location | Context theo session và route |

### 6.1. Một request/response **minh họa** đã làm sạch

```http
GET /api/orders/order-a HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: SESSION=<REDACTED_TEST_COOKIE>

HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
X-Content-Type-Options: nosniff

{"id":"order-a","reference":"SYNTHETIC_ORDER_A"}
```

Đây là một exchange **giả định** để luyện đọc, không phải response được thu thật. `Cache-Control: no-store` thể hiện chính sách không lưu cache của response; `Secure; HttpOnly; SameSite=Lax` là các thuộc tính riêng của cookie. Việc chúng xuất hiện không tự chứng minh **authorization** đúng cho mọi order ID.

### 6.2. Ghi nhận request không có nghĩa nên lưu mọi giá trị

History có thể chứa URL query parameters, request bodies, bearer tokens, session IDs, CSRF tokens và response dữ liệu cá nhân. Một **session file/Har/report ZAP** có thể là artifact nhạy cảm; bảo vệ quyền truy cập, hạn lưu, mã hóa và xử lý dữ liệu theo chính sách. Khi tạo bài tập hoặc ticket, dùng **headers đã redact, case IDs và synthetic markers** thay vì chia sẻ raw traces thật.

## 7. HTTPS và chứng chỉ của ZAP khi làm intercepting proxy

Với HTTPS, trình duyệt gửi CONNECT qua proxy; để **xem plaintext HTTP request/response** trong phiên kiểm thử, ZAP thường sử dụng một **root CA do ZAP quản lý** nhằm tạo/chứng thực chứng chỉ cho kết nối test. Trình duyệt/API client phải tin CA đó trong **môi trường kiểm thử có kiểm soát**.

### 7.1. Nguyên tắc bắt buộc

1. Tốt nhất dùng **browser profile riêng do ZAP launch/quản lý**, không thay trust store toàn máy nếu không cần.
2. Nếu phải import ZAP CA, chỉ import vào **test browser/test truststore**, phạm vi và thời gian giới hạn.
3. Không cài CA proxy kiểm thử cho thiết bị production hoặc thiết lập dùng chung với nhiều người.
4. Không dùng “Disable certificate verification” như cách sửa mặc định cho lỗi chứng chỉ.
5. Không đẩy ZAP CA private key, certificates hoặc session artifacts lên repository.
6. Sau lab, đóng profile, thu hồi trust tùy quy trình và xóa dữ liệu nhạy cảm.

**HTTPS interception là hoạt động nhạy cảm**: một proxy được tin cậy có thể đọc request/response phiên test. Việc quản trị CA, quyền truy cập máy, log và token quan trọng ngang với bản thân cấu hình scanner.

### 7.2. Nếu HTTPS không xuất hiện trong History?

Kiểm tra lần lượt: browser có dùng proxy đúng host/port không, có proxy bypass cho localhost/domain nội bộ không, có certificate/TLS error, client certificate, certificate pinning hoặc HTTP/3/QUIC path không qua proxy? **Không tự tắt bảo vệ ứng dụng production** để ép traffic qua ZAP; thay vào đó dùng test client và môi trường được phép.

## 8. Thiết lập ZAP desktop proxy và browser thử nghiệm

Một quy trình UI phổ biến (tên mục có thể khác theo phiên bản/add-ons):

1. Khởi chạy ZAP, chọn cách lưu **session** phù hợp mức nhạy cảm; tránh lưu credential thật.
2. Kiểm tra địa chỉ proxy listener mặc định hoặc được cấu hình, ví dụ `127.0.0.1:8080`.
3. Dùng chức năng **Launch Browser** của ZAP nếu có, hoặc cấu hình manual proxy của browser profile test trỏ về host/port đã xác minh.
4. Với HTTPS, cấu hình trust cho ZAP CA trong test browser/profile theo mục 7.
5. Mở một route công khai của `staging.example.test`; quan sát exchange mới trong **History**.
6. Chọn request và response, xem nguyên vẹn headers/status và các trường đã redact.
7. Chỉ sau khi xác nhận proxy và target đúng mới thực hiện workflow đăng nhập test, dùng tài khoản tổng hợp.
8. Xác nhận **breakpoints/intercept pause** không đang chặn các request và làm kịch bản timeout ngoài ý muốn.

### 8.1. Port 8080 là ví dụ, không phải giá trị bắt buộc

Nếu port đã bị chiếm hoặc runner dùng container/network namespace, cấu hình proxy địa chỉ khác và đặt trong client tương ứng. Không mặc định `127.0.0.1` trong một container tương đương `127.0.0.1` trên máy host; network routing phải được thử bằng một HTTP request test. Cổng proxy không nên mở public hoặc cho mọi máy truy cập khi không có yêu cầu.

## 9. Context, Sites và Scope: giới hạn đúng ứng dụng cần quan sát

ZAP có khái niệm **Sites tree** và **Contexts** để tổ chức/giới hạn những URLs, authentication và users trong workflow. Một context là tập URL nằm trong **include/exclude rules** cùng những thông tin phiên/actor có liên quan. **Scope** cho các thao tác tự động cần được hiểu đúng; một URL xuất hiện trong History không có nghĩa nó đã được phê duyệt cho mọi kiểu scan.

| Khái niệm | Dùng để | Không nên suy |
|---|---|---|
| **Sites tree** | Xem host/path đã thấy, cấu trúc ứng dụng | Tất cả route thực đều xuất hiện |
| **History** | Chuỗi request/response đã được quan sát | Tất cả bản ghi đều là test an toàn và hợp lệ |
| **Context include** | Mô tả tập URLs thuộc ứng dụng kiểm thử | Mọi URL đúng regex đều có quyền active attack |
| **Context exclude** | Loại URL ngoài scope/nhạy cảm theo workflow | Không cần ghi lý do loại |
| **In-scope status** | Hỗ trợ filter/control các thao tác của ZAP | Không thay authorization từ chủ sở hữu target |
| **Authentication/session config** | Hỗ trợ duy trì actor test | Một status 200 chứng minh session còn hiệu lực |

### 9.1. Gợi ý giới hạn phạm vi

Trong lab, chỉ cho phép `https://staging.example.test` và những path đã xác định. Loại endpoints logout, destructive actions, payment callbacks hoặc một số route có side effects khỏi crawler nếu chưa được phê duyệt. Không coi regex là **cơ chế cấp phép độc lập**: cần thỏa thuận scope bên ngoài công cụ.

**Quan trọng:** proxy có thể quan sát HTTP của browser tới bên thứ ba (font, CDN, analytics, SSO) nếu người dùng mở chúng qua profile test. **Không đưa chúng vào scan tự động** chỉ vì chúng xuất hiện trong Sites tree.

## 10. Một buổi quan sát có kiểm soát bắt đầu thế nào?

Nên đi theo một kịch bản cố định:

```text
Preflight:
  đúng staging origin, build digest, proxy host/port, ZAP version
  tài khoản synthetic và test fixture được reset

Observation:
  1. Mở /health hoặc trang public an toàn đã được cấp quyền
  2. Xác minh exchange trong ZAP History
  3. Đăng nhập bằng test user được phê duyệt
  4. Mở một trang/list/API dự kiến
  5. Mở tài nguyên test thuộc chính user đó
  6. Đăng xuất/cleanup theo test plan (tránh crawl tự động logout)

Postflight:
  xác minh danh sách routes/methods thấy trong History
  đợi passive queue hoàn tất
  export report đã redact và scan identity
  không tự coi routes chưa ghé là clean
```

### 10.1. Positive control của phiên đăng nhập

Trước khi nói “ZAP đã quan sát response bảo vệ cho customer role”, cần một **positive control**: chính customer test gọi route thuộc quyền và nhận đúng marker tổng hợp. Nếu mọi request vào `/api/orders` đều trả `302 /login` hoặc `401`, ZAP đã quan sát **luồng chưa xác thực**, không phải response API có dữ liệu cần đánh giá.

## 11. Sites tree, History và Alerts phục vụ ba câu hỏi khác nhau

| Vùng ZAP | Câu hỏi chính | Ví dụ |
|---|---|---|
| **History** | Request/response nào thực sự đi qua proxy? | `GET /api/orders/order-a` trả `200` |
| **Sites tree** | Những URLs/paths nào đã xuất hiện? | `/api/orders`, `/api/profile` |
| **Alerts** | Passive/active rule phát hiện dấu hiệu gì trên các messages? | Missing `X-Content-Type-Options` |
| **Request/Response viewer** | Raw evidence là gì? | `Set-Cookie` thiếu `HttpOnly` |
| **Passive Scan status/queue** | Messages đã được rule xử lý hết chưa? | Còn nhiều items pending |
| **Context/Users** | Những routes/user sessions nào thuộc test? | Authenticated customer context |

**Sites tree không phải API inventory toàn diện.** API ở feature flag tắt hoặc chỉ được gọi qua WebSocket, mobile client, scheduled background tasks có thể không xuất hiện. Người kiểm thử cần so coverage thực với route inventory từ tài liệu, telemetry hoặc nguồn đã được phê duyệt (không cần mở tài liệu ngoài phạm vi bài viết này).

## 12. Quan sát một chuỗi login và API request mà không lộ token

Một workflow có thể gồm:

```http
POST /auth/login HTTP/1.1
Host: staging.example.test
Content-Type: application/json

{"username":"alice-blue","password":"<REDACTED_SYNTHETIC_SECRET>"}

HTTP/1.1 200 OK
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Sau đó:

```http
GET /api/orders/order-a HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<REDACTED>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"orderId":"order-a","marker":"SYNTHETIC_ORDER_A"}
```

**Đây là các message giả định đã làm sạch**, không phải capture thật. Hãy quan sát **cookie có được browser gửi đúng scope không, status/redirect có đúng, response có marker test, cache rules theo data classification**. Tránh chụp màn hình History với secret chưa redact; các trường thậm chí trong URL query cũng có thể chứa token.

## 13. Passive scanning diễn ra trong ZAP như thế nào?

Sau khi request/response được ghi nhận, ZAP có thể đưa message vào **passive scan queue** để các quy tắc phân tích theo ngữ cảnh. Một passive rule có thể xem một hoặc nhiều thuộc tính:

- Response headers, ví dụ CSP, HSTS, cookie attributes, content type.
- Response body, ví dụ thông tin framework/version hoặc stack trace hiện ra.
- Request/response metadata như URL, method, status, redirect và kích thước.
- Bối cảnh MIME/scheme/path; các quy tắc có thể chọn chỉ áp cho HTML, HTTPS hoặc loại cookie phù hợp.
- Script/HTML/JavaScript có thể làm lộ thông tin hoặc pattern đáng review.

**Passive scan không chủ động thao tác payload để xác nhận SQLi, XSS reflected hoặc SSRF** như active scanning có thể làm. Nó chỉ suy ra những dấu hiệu **nhìn thấy trong traffic**. Từng rule có thể có giới hạn phiên bản/add-on, ngưỡng và cách diễn giải; không khẳng định mọi bản ZAP có cùng rule set.

### 13.1. Kết quả chưa đủ nếu queue vẫn đang xử lý

Đặc biệt trong batch automation, browser/crawler có thể kết thúc gửi requests khi passive scanner vẫn còn pending messages. Nếu export report ngay, có thể thiếu alerts. Cần chờ **passive scan queue được xử lý xong hoặc có kết quả timeout/incomplete rõ ràng**, không đánh dấu PASS khi chưa có evidence về trạng thái này.

## 14. Phân biệt bốn hoạt động thường bị gọi chung là “quét ZAP”

| Hoạt động | Tự tạo HTTP requests? | Phân tích/ảnh hưởng điển hình | Phê duyệt |
|---|---|---|---|
| **Proxy observation** | Browser/API client gửi traffic bình thường qua ZAP | ZAP lưu và xem messages | Phạm vi thao tác người dùng |
| **Passive Scan rules** | **Không gửi thêm payload riêng chỉ vì passive rule** | So headers/body/meta của messages đã thấy | Kiểm dữ liệu và quyền quan sát |
| **Spider/AJAX Spider** | **Có thể gửi rất nhiều HTTP requests** | Khám phá links/routes, đôi khi kích hoạt state | Cần scope, method/path safety và budget |
| **Active Scan/Fuzzer/Manual replay** | **Có** | Thử payload/biến đổi request, có thể có side effects | Phê duyệt riêng, cô lập và cleanup |

**ZAP Baseline** thường kết hợp bước **spider/crawl để lấy traffic** và **passive scanning để phân tích**. Vì vậy gọi Baseline là “chỉ passive scan, hoàn toàn không tạo request” là sai. Phần passive không chủ động tấn công; **crawling vẫn có thể tác động đến ứng dụng**.

### 14.1. Browser hoạt động bình thường cũng có side effects

Khi bạn bấm “Lưu thông tin”, ứng dụng có thể ghi database. ZAP passively quan sát request đó, nhưng **request vẫn thay đổi state** vì trình duyệt gửi nó. Kịch bản thực hành nên chỉ dùng các thao tác đã được cấp quyền và dữ liệu có thể reset; không ấn nút hay replay để cố tạo alerts nếu chưa rõ hậu quả.

## 15. Trạng thái “scan health” trước khi đọc alerts

Mọi báo cáo nên trả lời các câu hỏi:

1. ZAP đã khởi động đúng version/add-ons và lắng nghe proxy chưa?
2. Có nhìn thấy request/response từ đúng **target origin** và build không?
3. Các routes cần kiểm tra có được browser/crawler truy cập thành công không?
4. Đăng nhập có hiệu lực không; `200` có phải dữ liệu API hay HTML login?
5. Cookie/session/CSRF test có còn đúng và không bị hết hạn giữa runs?
6. Passive queue có hoàn thành trước khi export không?
7. Có rule/config bị disable, report bị lỗi hoặc lỗi parser không?
8. Run có bị timeout/throttle và bỏ qua response lớn không?
9. Có endpoints WebSocket/SPA/GraphQL chỉ xuất hiện khi user interaction mà chưa được kích hoạt không?
10. Có source SHA/artifact digest của deployment được kiểm thử không?

**Nếu bắt buộc một vùng và run chưa quan sát được vùng đó, trạng thái là `NOT_ASSESSED` hoặc `BLOCKED`**, không phải `0 vulnerabilities`.

## 16. Cấu trúc một alert ZAP phải được đọc đầy đủ

Thông tin thường thấy trong UI/report (tên trường có thể thay đổi theo phiên bản/add-on):

| Trường | Cách đọc | Bẫy thường gặp |
|---|---|---|
| **Alert name / rule ID** | Loại dấu hiệu security được rule đánh dấu | Không thay kết luận exploit |
| **Risk** | Mức ưu tiên do rule gán, ví dụ High/Medium/Low/Informational | Không đồng nhất CVSS hoặc business impact |
| **Confidence** | Mức tin cậy rule đặt trên cách phát hiện | Không đồng nghĩa confirmed exploit |
| **URL / Method** | Request liên quan finding | Host/route đã đúng scope chưa? |
| **Parameter** | Header, cookie hoặc input được rule chỉ ra | Có thực sự là parameter nhạy cảm không? |
| **Evidence** | Header/body fragment mà rule thấy | Có đúng response hiện tại/actor không? |
| **Attack** | Giá trị thử nếu có trong loại alert thích hợp | Passive alert có thể không có payload |
| **Other Info / Description** | Điều kiện, lời khuyên và giới hạn | Có template generic không phù hợp case này? |
| **Solution / References** | Hướng xử lý và tài liệu | Cần kiểm với framework/threat model |
| **CWE/WASC/tags** | Metadata phân loại nếu rule cung cấp | Không bảo đảm mapping luôn chính xác |
| **Occurrences/instances** | Các URL/messages cùng loại alert | Đừng đếm raw instances là số lỗ hổng logic |

Một passive alert chứa `evidence="Set-Cookie: SESSION=..."` thường hỗ trợ kết luận **thuộc tính cookie có/không có trên response đó**. Nó không tự chứng minh attacker đã chiếm phiên hay cookie được dùng trong mọi route.

## 17. Risk khác confidence, và cả hai khác impact

**Risk** thường là phân loại ưu tiên của alert theo rule. **Confidence** biểu thị mức chắc chắn của detector về dấu hiệu nó nhận diện. **Impact cuối** cần bối cảnh tài sản, dữ liệu, actor, browser và chính sách.

| Tình huống | Alert evidence | Điều vẫn phải xác minh |
|---|---|---|
| Cookie thiếu `Secure` | `Set-Cookie` không chứa flag | Cookie có là session/secret, HTTPS/HSTS, scope? |
| Trang HTML thiếu CSP | Response HTML không có CSP header | Trang có sensitive sinks/inline scripts/threat model nào? |
| Response thiếu `X-Content-Type-Options` | Không có `nosniff` | Content-Type thực, khả năng sniffing trong browser? |
| API response thiếu `Cache-Control` | Headers hiện tại không có | Response có private/confidential data không? |
| Server banner lộ version | `Server` hay `X-Powered-By` | Version có chính xác/sensitive không? |

Một passive rule confidence cao có thể chỉ xác nhận **header vắng trên một response**. Điều đó **không tự biến finding thành critical breach**. Ngược lại, một alert Low trên route xuất dữ liệu nhiều tenant có thể cần review nhanh hơn vì bối cảnh nhạy cảm.

### 17.1. Mẫu câu kết luận đúng

Thay vì “ZAP đã chứng minh ứng dụng bị session hijacking”, nên ghi:

> Trên response `POST /auth/login` của build test, ZAP quan sát cookie `SESSION` không có thuộc tính `Secure`. Cần xác định cookie có dùng để xác thực, HTTPS enforcement và chính sách cookie của ứng dụng; sau đó sửa và xác minh header trên đúng bản triển khai.

Kết luận này phân biệt **bằng chứng trực tiếp** với **rủi ro còn cần kiểm**.

## 18. Đọc raw HTTP trước khi chấp nhận alert

Giả sử một request và response:

```http
GET /account HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<REDACTED>

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: SESSION=<REDACTED>; Path=/; HttpOnly
Cache-Control: private

<html><body>Account dashboard - SYNTHETIC_USER_A</body></html>
```

Người review có thể thấy `Secure` thiếu trên `Set-Cookie` của response HTTPS. Nhưng cũng phải kiểm:

- Có đúng là **HTTPS exchange**, không phải response HTTP trong mock fixture?
- Có cookie `SESSION` khác được set ở path/domain khác, hoặc proxy rewrite?
- Cookie này dùng để auth hay chỉ giữ tuỳ chọn UI?
- `Cache-Control: private` có phù hợp trang nhạy cảm hay cần `no-store` theo policy?
- Response có trộn `Set-Cookie` nhiều lần không; ZAP có hiển thị đúng instance?
- Trang/account có chứa PII thật hay chỉ marker tổng hợp?

**Không đánh giá chỉ từ tên alert.** Mở raw response, kiểm cookie/header cụ thể và lưu bản đã redact.

## 19. Phân tích cookie flags và scope theo ngữ cảnh

| Thuộc tính | Ý nghĩa chính | Cách review |
|---|---|---|
| `Secure` | Browser chỉ gửi cookie qua kết nối bảo mật phù hợp | Session cookie nhạy cảm nên dùng trên HTTPS |
| `HttpOnly` | Giới hạn truy cập cookie qua JavaScript client | Cần với auth/session cookies khi app không yêu cầu JS đọc chúng |
| `SameSite` | Giới hạn gửi cookie ở ngữ cảnh cross-site theo policy | Chọn `Lax`/`Strict`/`None` theo workflow/CSRF threat model |
| `Domain` | Cookie áp dụng cho domain/host nào | Tránh mở rộng không cần tới các subdomains |
| `Path` | Cookie gửi cho đường nào | Không coi Path là boundary authorization |
| `Max-Age/Expires` | Thời hạn tồn tại client cookie | Phù hợp timeout và session rotation không? |
| Cookie name | `SESSION`, `csrfToken`, `theme` | Phân biệt cookie bí mật với preference |

### 19.1. SameSite không thay CSRF protection

`SameSite=Lax` giảm một số ngữ cảnh gửi cookie cross-site, nhưng không tự bảo vệ mọi request thay state và không thay **CSRF token/origin checks** theo threat model. `SameSite=None` thường yêu cầu `Secure` trong browser hiện đại để được chấp nhận; nếu ứng dụng SSO/cross-site embed cần `None`, phải có CSRF defense đúng thay vì chỉ đổi để ZAP hết báo.

### 19.2. Không tự gán rủi ro bằng mọi cookie

Cookie `theme=dark` thiếu `HttpOnly` không tương đương session cookie `SESSION=<secret>` thiếu `HttpOnly`. Có trường hợp client JavaScript phải đọc một cookie không nhạy cảm. Khi triage, ghi **mục đích cookie, dữ liệu, lifetime và browser behavior** trước khi quyết định false positive hay policy violation.

## 20. HSTS: chỉ có ý nghĩa khi xem đúng HTTPS origin

`Strict-Transport-Security` thông báo browser chỉ dùng HTTPS cho host trong một khoảng thời gian (và có thể áp subdomains nếu được cấu hình). Header ví dụ:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Các điểm cần kiểm:**

- Header HSTS được browser tiếp nhận trên **HTTPS**; không dựa vào HSTS header gửi qua HTTP.
- `max-age` và `includeSubDomains` ảnh hưởng phạm vi; lựa chọn phải theo khả năng HTTPS của toàn bộ subdomains.
- `preload` là quyết định vận hành dài hạn có thêm điều kiện và tác động; **không tự bật để làm scanner xanh**.
- `localhost`, IP hoặc staging non-public domain có browser behavior/triage khác production hostname.
- Reverse proxy có thể thêm HSTS ở edge; source app không có header nhưng response runtime có, hoặc ngược lại.

Nếu ZAP báo “HSTS header not set”, hãy mở **response HTTPS cụ thể** và kiểm redirect chain/origin. Kết quả trên môi trường lab không tự cho biết chính sách ở production.

## 21. Content Security Policy: quan sát policy, không suy đã chặn XSS

`Content-Security-Policy` (CSP) là cơ chế browser hạn chế nguồn tài nguyên và một số kiểu thực thi script. Ví dụ minh họa:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

ZAP passive rules có thể cảnh báo **CSP thiếu, policy yếu hoặc một cấu hình đáng review** tùy version/add-on. Khi đọc:

1. Response đó là **HTML document** hay JSON API không được browser parse thành page?
2. Policy có ở header thật, hay chỉ `Content-Security-Policy-Report-Only` (chưa enforce)?
3. Có `unsafe-inline`, wildcard/allowlisted origins hoặc script injection exceptions không?
4. Có dùng nonces/hashes hợp lệ trong ứng dụng thật không?
5. `frame-ancestors` và clickjacking policy có phù hợp nhu cầu embed không?
6. Browser nào được hỗ trợ, có policy override ở reverse proxy không?

### 21.1. CSP và output encoding là hai lớp khác nhau

Một ứng dụng trả dữ liệu do client kiểm soát vào `innerHTML` có thể vẫn có DOM XSS hoặc hành vi ngoài dự kiến khi policy sai hoặc thay đổi. **CSP bổ trợ**, không thay thế contextual output encoding, sanitizer và DOM sinks an toàn. Alert CSP thụ động là **dấu hiệu chính sách browser**, không phải bằng chứng đầy đủ một exploit XSS.

### 21.2. X-Frame-Options và frame-ancestors

`X-Frame-Options` và CSP `frame-ancestors` đều liên quan khả năng nhúng trang trong frame, nhưng có semantics, hỗ trợ browser và phạm vi khác nhau. Không mặc định “thiếu `X-Frame-Options` = clickjacking confirmed” nếu CSP `frame-ancestors` có hiệu lực phù hợp; ngược lại, không chỉ thấy một header rồi bỏ qua kiểm soát thực.

## 22. Content-Type và X-Content-Type-Options: nosniff

`X-Content-Type-Options: nosniff` giúp trình duyệt hạn chế MIME sniffing trong những ngữ cảnh tải tài nguyên nhất định. Một response:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
X-Content-Type-Options: nosniff
```

Việc thiếu `nosniff` có thể bị ZAP báo theo rule. Nhưng cần xem **Content-Type thực**, kiểu response, browser consumption context và upload/download policy:

- Trả JSON từ API nên dùng `application/json`, không đánh dấu bừa `text/html`.
- Trang HTML trả HTML đúng MIME, escaping/output policy phù hợp.
- File do user upload cần lưu và phục vụ với content disposition/type và isolation phù hợp.
- `nosniff` không kiểm chứng magic bytes của upload hoặc chữa file-path traversal.
- Một response vô hại như `204 No Content` có thể cần triage khác tài nguyên có body.

**Không lấy số lượng alerts thiếu nosniff trên mọi static asset làm số lỗ hổng độc lập.** Có thể là một cấu hình response middleware/edge chung cần sửa một lần.

## 23. Cache-Control và nội dung có tính riêng tư

Một passive rule có thể nhận diện các response thiếu cache directives hoặc có cấu hình đáng review. Ví dụ:

```http
GET /api/profile HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<REDACTED>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"name":"SYNTHETIC_USER_A","balance":100}
```

Đối với response chứa dữ liệu tài khoản hoặc token nhạy cảm, `no-store` thường là lựa chọn phù hợp để hạn chế lưu cache tại client/intermediaries. Nhưng **không phải mọi response cần no-store**: CSS/JS đã versioned có thể hưởng lợi từ cache an toàn; dữ liệu công khai không cùng policy với profile cá nhân.

| Cache directive | Ý nghĩa liên quan triage | Lưu ý |
|---|---|---|
| `no-store` | Yêu cầu cache không lưu response | Phù hợp cho nhiều response nhạy cảm |
| `no-cache` | Cache có thể lưu nhưng phải revalidate trước reuse | **Không đồng nghĩa no-store** |
| `private` | Response dành cho private caches, không shared cache | Browser vẫn có thể lưu |
| `public` | Cho phép shared caching khi phù hợp | Nguy hiểm nếu response personalized mà không tách key |
| `max-age` | Quy định thời hạn freshness | Phải gắn với độ nhạy và invalidation |
| `Vary` | Ảnh hưởng cache key theo request headers | Không tự giải quyết mọi leak giữa users |

### 23.1. False positive thường gặp

Một URL công khai `/assets/app.4f2a.js` thiếu `Cache-Control: no-store` không phải lỗi dữ liệu riêng tư. Một rule baseline báo chung về cache có thể cần policy exception hoặc tuning khi business/security invariant khác. Trước khi dismiss, xác nhận **response không có thông tin theo user/session** và cache keys/vary không gây trộn tenant.

## 24. CORS: đọc response headers với Origin và credentials

**Cross-Origin Resource Sharing (CORS)** là cơ chế browser quyết định script từ origin khác có thể đọc response hay không. ZAP có thể ghi `Origin` của request và các headers `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Vary` trong response.

```http
GET /api/public-catalog HTTP/1.1
Host: staging.example.test
Origin: https://app.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"catalog":"synthetic-public"}
```

### 24.1. Các câu hỏi reviewer phải tự trả lời

1. API có trả **public data** hay private response phụ thuộc cookie/token?
2. `Access-Control-Allow-Origin` là origin allowlist cố định, wildcard hay phản chiếu input?
3. `Access-Control-Allow-Credentials` có bật và client có gửi credentials không?
4. Có `Vary: Origin` khi response vary theo Origin và cache layer có tôn trọng không?
5. Preflight `OPTIONS` và allowed methods/headers có phù hợp theo policy không?
6. Origin nguy hiểm có thực sự đọc được response trong browser test hay chỉ thấy header?
7. Authn/authz được thực thi trên server chưa, ngay cả khi CORS không cho browser đọc?

**CORS không phải cơ chế xác thực hoặc phân quyền**. Việc browser chặn script đọc cross-origin response không ngăn client trực tiếp gọi API. Một ZAP passive alert về CORS không tự chứng minh dữ liệu đã bị rò; cần kiểm credential mode, origin matching, cache và dữ liệu response. Không dùng arbitrary Origin reflection trên API riêng tư rồi chỉ dựa vào SameSite như lớp bảo vệ duy nhất.

## 25. Information disclosure: banner, stack trace, path và token trong response

Passive rules có thể quan sát **thông tin cấu hình hoặc nội dung nhạy cảm** được trả về HTTP. Một số tín hiệu đáng review:

| Dấu hiệu | Evidence có thể thấy | Giới hạn kết luận |
|---|---|---|
| Framework/server banner | `Server`, `X-Powered-By` | Giá trị có thể do reverse proxy thay hoặc cố ý che |
| Stack trace trên lỗi `500` | Tên class, package, đường dẫn tệp, query | Chưa chứng minh attacker có quyền thực hiện thao tác khác |
| API debug info | JSON chứa `debug`, `environment`, internal URLs | Cần xác định có thuộc dữ liệu được phép công khai không |
| Token/secret pattern | Chuỗi trông giống API key trong body/script | Có thể là token giả/placeholder/test value |
| Tên endpoint/admin route | Link hoặc JS bundle chứa đường dẫn | Biết đường dẫn không tự vượt authentication |
| Error messages quá chi tiết | Internal DB/table/service names | Severity phụ thuộc route và thông tin lộ |

### 25.1. Response lỗi minh họa

```http
GET /api/orders/unknown HTTP/1.1
Host: staging.example.test

HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "error": "Unexpected error",
  "debug": "OrderRepositoryException at com.example.orders.OrderDao:142",
  "traceId": "synthetic-trace-0001"
}
```

Response ví dụ chứa tên class/line number có thể nên tránh xuất ra client. Tuy nhiên, **`traceId` ngẫu nhiên không chứa secret** có thể là cách hỗ trợ support an toàn. Fix điển hình là trả **mã lỗi ổn định và trace ID vô hại**, ghi chi tiết stack trace vào logging có quyền truy cập riêng. Không “xóa toàn bộ logging” để scanner hết thấy.

### 25.2. Header banner và version fingerprinting

Giảm thông tin không cần thiết trên `Server`/`X-Powered-By` có thể là defense-in-depth. Nhưng **ẩn banner không vá thư viện lỗi thời**. Nên quản lý dependency/patching và cấu hình runtime thật; một passive alert về banner không thay inventory và vulnerability management của các dependency.

## 26. HTML/JavaScript/response body: nhìn được gì và không nhìn được gì?

Khi browser tải HTML, script bundle hoặc JSON qua proxy, ZAP có thể quan sát:

- URL được tải, response MIME, security headers.
- HTML forms, links, inline scripts và những đoạn nội dung không nên xuất hiện.
- Một số dấu hiệu token/config trong JavaScript hoặc comments.
- Cấu hình browser policy như CSP, caching và referrer policy.
- Mẫu request/response có liên quan session nếu kịch bản thực sự đi qua proxy.

**Không nên suy** rằng vì ZAP đã nhận `app.js` thì nó đã thực thi mọi nhánh JavaScript hoặc khám phá được mọi API được JS gọi lúc runtime. Một SPA có route chỉ xuất hiện sau user gesture, feature flag hoặc dữ liệu từ server. Tùy add-ons và cách trình duyệt hoạt động, các transport như **WebSocket**, service workers hoặc các giao thức khác có thể cần cấu hình/kiểm thử riêng.

### 26.1. Tiết lộ token trong client bundle

Một chuỗi `API_KEY_EXAMPLE` trong JS có thể là **placeholder không dùng được**; một access token thật được nhúng trong code public là vấn đề nghiêm trọng hơn. Để xác minh, cần xem **vòng đời credential, scope quyền, có thể truy cập công khai không và hệ thống chấp nhận token đó không**. Không đăng token thật vào ticket để chứng minh; chỉ ghi fingerprint đã che, vị trí và quy trình revoke/rotate được phê duyệt.

## 27. Evidence trực tiếp, kết luận của rule và giả thuyết tác động

Một quy trình triage tốt tách ba lớp:

```mermaid
flowchart TD
    A["HTTP request/response được quan sát"] --> B["Evidence trực tiếp: header/body/status"]
    B --> C["Passive rule nhận diện điều kiện"]
    C --> D["ZAP alert: name, risk, confidence"]
    D --> E{"Reviewer xác minh ngữ cảnh"}
    E --> F["Finding hợp lệ theo policy"]
    E --> G["False positive / không áp dụng"]
    E --> H["Thiếu bằng chứng: NEEDS_REVIEW"]
    F --> I["Đánh giá impact + root cause"]
    I --> J["Fix + retest đúng build"]
    G --> K["Reason, scope và review record"]
    H --> L["Thêm quan sát/test an toàn"]
```

**Ví dụ:**

- **Evidence:** response `/account` thiếu `Cache-Control` và body có `SYNTHETIC_USER_A`.
- **Kết luận của rule:** có dấu hiệu response nhạy cảm không có cache directives thích hợp.
- **Giả thuyết tác động:** dữ liệu có thể bị lưu ở vị trí không mong muốn, phụ thuộc client/shared cache config.
- **Xác minh:** xem dữ liệu thực, CDN/reverse proxy, cache key, policy, user session và response headers sau sửa.

**Không ghi “đã rò dữ liệu”** chỉ từ việc header vắng, nếu chưa có bằng chứng về lưu trữ/truy xuất sai. Nhưng cũng không dismiss như FP chỉ vì một cache test chưa thành công trong môi trường không tương đương production.

## 28. Quy trình tám bước phân tích một passive alert

1. **Chọn đúng run:** ZAP version, passive rule ID, report/session, target origin và build digest.
2. **Kiểm scope:** URL/method/actor có nằm trong phạm vi được phép và cần đánh giá không?
3. **Đọc raw HTTP:** xem request và response đã redact, không chỉ alert title.
4. **Xác định evidence:** header, cookie, parameter hoặc response fragment cụ thể mà rule dựa vào.
5. **Hiểu security invariant:** chính sách yêu cầu gì cho loại response/asset này?
6. **Đánh giá context:** authenticated/public, content type, dữ liệu nhạy cảm, reverse proxy, browser và cache.
7. **Phân loại:** confirmed policy violation, false positive, not applicable hoặc needs review, ghi lý do.
8. **Giao hành động:** owner, fix/regression test, severity theo impact, retest và thời hạn.

### 28.1. Mẫu note reviewer

```yaml
# Triage record nội bộ minh họa, KHÔNG phải schema gốc của ZAP.
finding_id: DAST-PASSIVE-023
tool: OWASP_ZAP
mode: passive
scan_run_id: zap-staging-1042
target_origin: "https://staging.example.test"
artifact_digest: "sha256:<SYNTHETIC_ARTIFACT_DIGEST>"
method: GET
path: /api/orders/order-a
actor: alice-blue
alert:
  name: "Missing cache protection for private response"
  risk_from_rule: Medium
  confidence_from_rule: Medium
  evidence_summary: "Response contains synthetic private order marker"
review:
  security_invariant: "Private order details must not be stored by shared caches"
  raw_evidence_ref: "secure-evidence/zap-1042-redacted"
  disposition: NEEDS_REVIEW
  missing_evidence: "CDN cache policy and response-specific headers"
  owner: orders-api-team
  next_action: "Confirm edge/cache policy and add regression assertion"
```

**Đây là một ví dụ thiết kế record, không phải alert ZAP thực và không thay thế dữ liệu HTTP gốc có kiểm soát.** Không lưu token/cookie raw trong record công khai. `risk_from_rule` và `confidence_from_rule` chưa phải risk rating đã được AppSec duyệt.

## 29. False positive: một cảnh báo đúng về cú pháp vẫn có thể sai về rủi ro

**False positive (FP)** là cảnh báo không thỏa định nghĩa security issue trong phạm vi đã chứng minh. Một số lý do:

| Alert | Tình huống có thể là FP hoặc không áp dụng | Điều phải chứng minh |
|---|---|---|
| Missing `HttpOnly` | Cookie `theme` bắt buộc JS đọc, không chứa secret | Cookie thật sự không phải credential/session |
| Missing `no-store` | Asset static công khai đã versioned | Không personalized, cache config đúng |
| Missing CSP | Endpoint trả `application/json`, không render thành HTML | MIME/browser context và mục tiêu policy |
| Missing HSTS | Response trên lab hostname chỉ có HTTP test đặc biệt | Chính sách HSTS yêu cầu với môi trường nào |
| Version disclosure | Header là giá trị không phản ánh version thật | Không có thông tin nhạy cảm theo policy |
| Insecure redirect | Route chỉ redirect tới path được server chọn | Có allowlist/guard hợp lệ và test |
| CORS concern | Public API cho phép đọc công khai và không gửi credentials | Data classification và browser request behavior |

### 29.1. “Không tái hiện được” không đủ chứng minh false positive

Nếu ZAP báo thiếu header trên một response, nhưng reviewer test lại **route khác, actor khác hoặc image mới**, kết quả không mâu thuẫn với alert cũ. Để xác minh, cần **cùng origin/path/method/response type, auth context và artifact version**. Nếu điều kiện ban đầu không tái tạo được, ghi **INCONCLUSIVE/NEEDS_REVIEW** thay vì tự xóa finding.

### 29.2. Không tắt toàn bộ passive rule chỉ vì một endpoint hợp lệ

Một rule “cookie without HttpOnly” có thể tạo FP cho cookie giao diện nhưng vẫn hữu ích cho session cookies. Khi chấp nhận ngoại lệ, ưu tiên **scope nhỏ: tên cookie + path + host + lý do + reviewer + expiry/review trigger**. Tắt rule toàn server để tránh một alert gây nguy cơ bỏ sót các session cookies mới.

## 30. False negative: không có alert vì không thấy đúng message

**False negative (FN)** của pipeline có thể đến từ **coverage**, không chỉ rule detection:

1. Browser chưa đăng nhập nên chỉ thấy `302 /login` thay vì API response.
2. Trang SPA không kích hoạt route cần kiểm tra.
3. API gọi theo WebSocket/method khác không được proxy ghi nhận theo profile.
4. HTTPS client không dùng ZAP proxy hoặc certificate pinning làm mất interception.
5. Route bị loại bởi scope, traffic filter hoặc crawler policy.
6. Passive rule bị tắt hoặc add-on không được cài/cấu hình.
7. Passive queue chưa hết trước khi report được xuất.
8. Response có thông tin trong compressed/encoded body mà rule không xử lý theo cấu hình.
9. Session hết hạn giữa scan, trả `401` trong các bước sau.
10. Lỗ hổng cần phép thử chủ động hoặc so sánh nhiều account, ngoài khả năng passive scanning.

### 30.1. Tách “detector miss” và “không có cơ hội quan sát”

Nếu ZAP **chưa thấy `/api/billing`**, không thể gán từng route an toàn là true negative. Ghi `NOT_ASSESSED`. Nếu ZAP đã thấy một response chứa rõ cookie `SESSION` thiếu `HttpOnly` nhưng rule đúng phạm vi không báo, đó có thể là **detector false negative** cần xem rule/version/filters. Hai lỗi có cách sửa khác nhau.

## 31. Kiểm tra authenticated coverage theo actor, route và state

Một ứng dụng có thể có cùng endpoint nhưng trả response khác theo role, tenant hoặc session. Đừng chỉ ghi “/api/orders đã được crawl”; hãy ghi **actor + method + status + marker + build**.

| Actor/route | Expected status & marker | Quan sát ZAP | Kết luận coverage |
|---|---|---|---|
| Anonymous `GET /health` | `200` public | `200` | Public endpoint observed |
| Alice `GET /api/orders/order-a` | `200`, marker A | `200`, A | Authenticated owner flow observed |
| Alice `GET /api/orders/order-c` | Denied, no C | Chưa thử | Authorization **NOT_ASSESSED** |
| Carol `GET /api/orders/order-c` | `200`, marker C | `302 /login` | Authentication **FAILED** |
| Admin `GET /api/admin` | Theo policy admin | Chưa thử | Admin route **NOT_ASSESSED** |

**ZAP passive scan không tự chạy cross-tenant negative controls**. Với BOLA/IDOR, cần kịch bản API/browser được cấp quyền và oracle: Alice không nhìn thấy marker C, không thay state, status/side effects đúng. Passive alerts từ traffic đó có thể bổ sung chứng cứ HTTP, không thay quyết định phân quyền.

### 31.1. Dấu hiệu session bị mất

Nếu response đột ngột đổi từ JSON order sang login HTML, dù HTTP status `200`, cần kiểm **body/marker/content type**, không chỉ status. CSRF token thay đổi, cookie hết hạn, redirects và SSO cross-origin đều có thể khiến scanner ghi nhận một tình huống khác kỳ vọng.

## 32. SPA, AJAX, GraphQL và WebSocket: coverage có điều kiện

Trong ứng dụng hiện đại:

- **SPA (React/Vue/Angular):** các route và API chỉ xuất hiện sau browser render hoặc user interaction; traditional spider có thể không truy cập được hết.
- **AJAX API:** XHR/fetch được proxy thấy khi browser thực sự gửi; passive rules phân tích responses nhưng không tự xây toàn bộ state machine.
- **GraphQL:** một endpoint `/graphql` có thể phục vụ nhiều operations; HTTP path count không đo đầy đủ operation coverage.
- **WebSocket:** data frames và rules phụ thuộc ZAP support/add-ons; không giả định passive HTTP scanner bao phủ toàn bộ frames.
- **Service workers/offline caches:** browser có thể phục vụ tài nguyên không tạo request qua proxy trong một số tình huống.
- **Mobile clients/certificate pinning:** proxy capture đòi test build và trust phù hợp; không bypass production controls.

### 32.1. Coverage nên dùng “tập hành vi bắt buộc”

Inventory tối thiểu có thể gồm **origin, route, method, operation, role, tenant, auth state, content type và state transition**. Trong lab có 20 HTTP paths nhưng chỉ 2 paths quan trọng được quan sát bằng session đúng, độ bao phủ thực tế thấp hơn con số “20 URLs visited”.

## 33. Dedup alerts: một root cause có thể tạo hàng trăm instances

Nếu reverse proxy thiếu `X-Content-Type-Options: nosniff` trên mọi response, ZAP có thể ghi nhiều URLs/instances. Điều đó không tự nghĩa là 200 root causes. Ngược lại, hai vấn đề cookie trên **hai domains khác nhau** có thể cần owner và fix riêng.

| Đơn vị | Ví dụ | Dùng để |
|---|---|---|
| **Raw alert occurrence** | Header thiếu tại `GET /account` trong run X | Dẫn chứng cụ thể |
| **Rule finding group** | 20 occurrences cùng ZAP rule ID | Báo cáo quy mô |
| **Logical root cause** | Shared response filter không gắn header | Giao remediation cho một owner |
| **Security invariant** | Private data không được shared cached | Regression suite và policy |
| **Release gate item** | Một issue chưa xử lý mức chặn | Quyết định ship/hold |

### 33.1. Dedup không làm mất evidence

Khi gộp findings theo root cause, giữ ít nhất một hoặc vài **representative exchanges** và danh sách phạm vi affected endpoints. Nếu header chỉ thiếu ở response lỗi `500` còn `200` đã đầy đủ, fix có thể nằm ở **error handler/proxy** khác. Gộp quá sớm có thể che mất điều kiện quan trọng.

## 34. Tinh chỉnh passive rules và alert filters có trách nhiệm

Tùy phiên bản/add-ons, ZAP cho phép xem các **passive scan rules**, thay đổi bật/tắt/threshold hoặc filter các alerts. Nguyên tắc:

1. Chụp **ZAP version, add-on versions, scan configuration** trước mọi điều chỉnh.
2. Tạo **positive/negative fixtures** độc lập cho từng policy quan trọng.
3. Xác minh rule thay đổi không làm mất finding thật trên cookie/session/private response.
4. Nếu chỉ một endpoint được miễn policy, ưu tiên scope-limited exception và có owner.
5. Phân biệt **rule không chạy**, **rule có chạy nhưng không match**, **alert được filter sau scan**.
6. Đánh giá false-positive burden và ảnh hưởng của rule tuning lên recall/coverage.
7. Không lặng lẽ loại các alert Critical/High vì CI red.

### 34.1. Passive rule configuration không phải sửa ứng dụng

Nếu scanner tạo alert về header, thao tác “disable rule” chỉ thay **khả năng quan sát**. Fix đúng là cấu hình response header/cookie/cache policy theo yêu cầu. Sau sửa, chạy lại trên đúng build và kiểm raw HTTP. Nếu rule thực sự FP, có disposition và điều kiện áp dụng thay vì đổi status thành “đã sửa”.

## 35. Baseline scan: workflow thực tế khác passive-only proxy session

**ZAP Baseline Scan** là một wrapper phổ biến chạy một phiên tự động: khám phá một tập URLs bằng spider và phân tích thụ động những messages đã ghi. Tùy version/options, nó có thể tạo HTML/JSON/XML reports và dùng cấu hình xử lý WARN/FAIL/IGNORE cho các rules.

Ví dụ:

```bash
# Chỉ chạy trên staging có giấy phép và giới hạn crawl/GET rõ ràng.
# Paths trong volume phải thuộc working directory test.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

**Điểm bắt buộc khi đọc lệnh:**

- `-t` là target URL; phải đúng scope và không phải production ngoài quyền.
- `-m 2` là **giới hạn thời gian spider theo phút** trong workflow Baseline, **không phải thời gian toàn scan**, càng không cam kết đã bao phủ hết routes.
- `-r` và `-J` là ví dụ xuất HTML/JSON report theo script profile hỗ trợ; version/policy có thể khác.
- Việc spider gửi HTTP GET cũng **có thể gây side effect trên app thiết kế sai**; phải kiểm an toàn route trước.
- Report chỉ có ý nghĩa nếu job hoàn tất, passive queue xử lý xong và đủ authenticated route coverage theo mục tiêu.
- Tag `stable` chỉ là ví dụ, **pipeline tái hiện nên pin image digest hoặc release được tổ chức kiểm chứng**, không dựa vào mutable tag.

### 35.1. Không coi “Baseline” là kiểm thử mọi lỗ hổng web

Baseline không tự thực hiện đầy đủ active checks, multi-user BOLA, business workflow tampering hoặc các API flows đòi nhiều request/state. Nó hữu ích để quan sát **HTTP response policy** nhanh ở staging, nhưng phải bổ sung **authenticated browser/API tests** và SAST cho những rủi ro khác.

## 36. Baseline rule config: WARN/FAIL/IGNORE và nghĩa của exit code

Một số phiên bản Baseline script hỗ trợ **tạo file cấu hình rule** và sử dụng các action như WARN/FAIL/IGNORE. Tuy nhiên cần **lấy file template do đúng phiên bản công cụ tạo** rồi chỉnh thay vì tự bịa rule ID/syntax. Các trạng thái là **chính sách xử lý cảnh báo của script**, không chứng nhận security impact.

| Action mong muốn | Ý nghĩa vận hành | Kiểm soát cần bổ sung |
|---|---|---|
| **WARN** | Ghi alert để review, thường chưa tự chặn | Owner và triage SLA |
| **FAIL** | Cảnh báo thuộc policy blocking có thể khiến job fail | Chỉ với rules đã review + quality threshold hợp lý |
| **IGNORE** | Không dùng loại alert đó cho quyết định theo cấu hình | Phạm vi/lý do/expiry và không xóa evidence tùy chính sách |
| **ERROR/INCOMPLETE** | Lỗi tool, scope, timeout hoặc report | **BLOCKED**, không coi không có alerts là PASS |

### 36.1. Đừng đồng nhất mã thoát của wrapper với số lỗ hổng

Các mã thoát và cách xử lý cảnh báo của ZAP Baseline có thể phụ thuộc **version/flags/report config**. Một status WARN khác process error; job failure do DNS/auth/crawl timeout không phải security finding High. **Pipeline phải phân tích health, report validity, required coverage và policy decision riêng**; không chỉ kiểm `exit_code == 0` và coi là an toàn.

### 36.2. Vì sao không dùng `|| true`?

```bash
# Anti-pattern: lệnh thất bại vẫn cho job shell thành công.
zap-baseline.py -t https://staging.example.test || true
```

Nếu target không truy cập được, report có thể rỗng hoặc chưa được tạo mà CI vẫn xanh. Thay vào đó, wrapper CI cần **capture status và phân loại: scanner error/coverage incomplete → BLOCKED; policy FAIL → FAIL; findings nonblocking → REVIEW/WARN; đủ điều kiện → PASS**.

## 37. Automation Framework: cách mô tả scan được phép và chờ queue

ZAP có **Automation Framework** với các job khác nhau, phụ thuộc phiên bản và add-ons. Một số workflows có job cho **spider**, **passiveScan-wait**, **report** và exit status. Không copy một YAML bất kỳ rồi giả định nó chạy trên mọi ZAP release.

Đây là **sơ đồ YAML minh họa hợp đồng công việc**, **không phải cấu hình Automation Framework chạy trực tiếp**:

```yaml
workflow: zap-passive-observation-staging
authorization:
  target_origin: "https://staging.example.test"
  scope_document: "approved-staging-scope-v3"
  active_scan_allowed: false
steps:
  - name: preflight
    require_target_digest: true
    require_synthetic_account: true
    require_proxy_and_tls_checks: true
  - name: observe
    client: authorized_test_browser_or_api_client
    routes: ["/", "/api/orders/order-a"]
    limits:
      max_requests: 120
      no_destructive_workflows: true
  - name: passive_scan
    wait_for_queue_empty: true
    require_ruleset_revision: true
  - name: report
    output: redacted_alerts_with_evidence
    require_route_and_auth_coverage: true
  - name: gate
    on_tool_error: BLOCKED
    on_incomplete_coverage: BLOCKED
    on_new_blocking_finding: FAIL
    on_unresolved_alerts: NEEDS_REVIEW
```

**Đây không phải schema được ZAP hiểu tự động**. Để chạy thực, phải chuyển nó thành **cấu hình chính thức** của Automation Framework cho phiên bản đã pin, cấu hình contexts/users/jobs/report, wrappers kiểm report, và CI gate. Các trường như `require_target_digest` và `on_incomplete_coverage` chỉ diễn đạt **policy của tổ chức**, không phải native ZAP flags.

### 37.1. PassiveScan-wait không thay việc đạt coverage

Một queue có thể rỗng vì **không có request nào**. Vì vậy phải kiểm **queue drained** **và** **visited route set/auth success**. Một job run quá nhanh vì không đến được target hoặc chỉ thấy `/login` là **INCOMPLETE**, dù passive wait trả success.

## 38. Phát hiện queue trạng thái chưa hoàn tất qua ZAP API

Trong một số bản ZAP, API cung cấp thông tin số messages **đang chờ passive scan** (chẳng hạn view tương ứng `pscan/recordsToScan`). Cách dùng phải tôn trọng ZAP API key/access restrictions:

```text
ZAP API (conceptual local query):
  GET /JSON/pscan/view/recordsToScan/

Response example (illustrative):
  {"recordsToScan": "0"}
```

**Không giả định endpoint/response shape luôn giống nhau**; xem API docs của ZAP version hiện dùng. ZAP API thường nên chỉ lắng nghe ở **localhost/trusted network**, bảo vệ bằng API key khi yêu cầu, không public unauthenticated. Nếu CI cần kiểm queue, sử dụng client/ZAP Automation Framework được hỗ trợ và không ghi key vào logs.

### 38.1. Điều kiện kết thúc an toàn

Một job passive được coi là **đủ bằng chứng kỹ thuật** khi:

- Browser/crawler đã hoàn thành các bước trong scope và không còn request pending bất thường.
- Passive scan queue đạt trạng thái hoàn tất theo API/job logs.
- Báo cáo xuất được và metadata xác minh đúng target/build/config.
- Các routes/actors **bắt buộc** đã được quan sát thành công, không chỉ trả lỗi auth.
- Không có parser error/timeouts bị che hoặc missing add-ons bắt buộc.

Nếu bất kỳ phần bắt buộc nào thiếu, phải ghi `BLOCKED` hoặc `NOT_ASSESSED` theo policy trước khi tranh luận về số lượng alerts.

## 39. Đọc JSON/HTML report: trường nào tin và trường nào kiểm lại?

Một passive finding có thể xuất ở **Alerts UI** lẫn HTML/JSON report. Các field trong báo cáo có thể gồm name, risk, confidence, URL, parameter, evidence, solution, references, CWE tags và instances. **Tên/structure JSON thay đổi theo ZAP version và lựa chọn report**, nên ví dụ sau là **schema minh họa**, không phải output ZAP thật:

```json
{
  "scanRunId": "zap-staging-1042",
  "target": "https://staging.example.test",
  "mode": "passive-observation",
  "appDigest": "sha256:<SYNTHETIC_DIGEST>",
  "visitedRoutes": [
    "GET /",
    "POST /auth/login",
    "GET /api/orders/order-a"
  ],
  "queueState": "complete",
  "alerts": [
    {
      "ruleId": "<PINNED_PASSIVE_RULE_ID>",
      "name": "Session cookie missing Secure attribute",
      "risk": "Medium",
      "confidence": "Medium",
      "method": "POST",
      "path": "/auth/login",
      "parameter": "SESSION",
      "evidence": "Set-Cookie: SESSION=<REDACTED>; Path=/; HttpOnly",
      "triage": "NEEDS_REVIEW"
    }
  ]
}
```

Trước khi dùng làm gate, phải **validate actual report schema**, nhóm instances một cách hợp lệ, lưu report hash và đối chiếu route/build. **Không lấy các values minh họa này làm số liệu đo thật**.

### 39.1. Tối thiểu phải có manifest

| Trường | Tại sao |
|---|---|
| `scanRunId` | Liên kết kết quả và logs |
| `targetOrigin` | Chống nhầm host |
| `sourceSha/artifactDigest` | Chống scan image cũ |
| `zapVersion/addons` | Ruleset và behavior thay theo phiên bản |
| `context/actor` | Không nhầm public vs authenticated |
| `visitedRoutes/methods` | Biết coverage |
| `passiveQueueStatus` | Không export sớm |
| `reportHash` | Kiểm tra báo cáo không bị thay |
| `timeout/errorCount` | Không fail-open |
| `triagePolicyRevision` | Tái hiện PASS/FAIL decision |

## 40. CI/CD: trộn passive findings vào security gate đúng cách

Một workflow khả dĩ cho mô-đun DevSecOps:

```mermaid
flowchart TD
    A["Source SHA + immutable build artifact"] --> B["Deploy isolated staging"]
    B --> C["Verify target digest, account và fixture"]
    C --> D["Authorized browser/API traffic hoặc bounded spider"]
    D --> E["ZAP History + Passive Scan"]
    E --> F{"Queue, report và route coverage hoàn tất?"}
    F -- "Không" --> X["BLOCKED / NOT_ASSESSED"]
    F -- "Có" --> G["Normalize alerts + dedup + triage evidence"]
    G --> H{"New blocking policy violation?"}
    H -- "Có" --> I["FAIL + remediation"]
    H -- "Chưa xác minh" --> J["NEEDS_REVIEW + owner"]
    H -- "Không" --> K["PASS cho passive DAST stage"]
    K --> L["Combine Semgrep/CodeQL + API authz tests"]
    L --> M["Release decision with audit evidence"]
```

**PASS cho passive DAST stage** chỉ xác nhận những điều kiện/route/rules đã kiểm. Nó **không** khẳng định active DAST, SQLi, SSRF, BOLA, business logic hoặc mọi đường code đã được kiểm tra. Release policy phải xem kết quả các lớp kiểm thử cần thiết.

## 41. Ma trận chính sách gate cho cảnh báo thụ động

| Tình huống | Nhãn nội bộ | Hành động |
|---|---|---|
| ZAP không kết nối được staging | **BLOCKED** | Sửa network/target, chạy lại |
| Proxy capture chạy nhưng customer session hết hạn | **NOT_ASSESSED/BLOCKED** | Làm lại auth preflight và capture |
| Passive queue còn 350 messages | **INCOMPLETE** | Đợi/điều tra timeout; không xuất kết luận final |
| Missing security header ở tài nguyên công khai, policy cho review | **WARN/NEEDS_REVIEW** | Giao owner, xác minh context |
| Session cookie thiếu `Secure` và policy xác nhận là session | **CONFIRMED** | Ưu tiên fix, có thể FAIL theo risk gate |
| Header lỗi chỉ ở asset generated do third-party CDN ngoài scope | **OUT_OF_SCOPE** | Không active-scan; ghi giới hạn và owner liên quan |
| Alert FP đã xác minh với evidence và reviewer | **FALSE_POSITIVE** | Scoped suppression/record và review trigger |
| Thiếu `no-store` trên private multi-tenant response có shared-cache risk | **CONFIRMED/FAIL** | Review impact và fix theo policy |
| Không có alerts trên các routes/actors bắt buộc đã quan sát đủ | **PASS (stage)** | Vẫn cần SAST, DAST khác và business tests |

### 41.1. Quality gate cần policy version và người sở hữu

Không sử dụng `alertRisk=High` trực tiếp như **business severity cuối** mà không có risk evaluation, nhất là khi confidence thấp hoặc route không nhạy cảm. Tuy nhiên, nếu pipeline buộc phải chặn mọi High mới, hãy mô tả rõ **điều kiện và exception approval**, không cho người tạo PR tự tắt ruleset hoặc đổi WARN thành IGNORE để merge.

## 42. Cách kiểm chứng bản sửa của một passive alert

Giả sử ZAP quan sát `Set-Cookie: SESSION` thiếu `Secure`:

1. **Trước fix:** lưu case ID, request/response đã redact, đúng route, test actor, origin, build digest.
2. **Xác định root cause:** cookie setter trong app, reverse proxy hay auth gateway? Có nhiều instances không?
3. **Viết regression assertion:** response đăng nhập qua HTTPS phải có đúng cookie flags theo policy.
4. **Thực hiện sửa ở lớp đúng:** app/session config hoặc reverse proxy, không chỉ hide alert trong ZAP.
5. **Build và deploy candidate mới** với source SHA/artifact digest đã xác minh.
6. **Reset test session**, đăng nhập lại tài khoản tổng hợp và capture request/response mới.
7. **Đợi passive queue** rồi kiểm header thực sự đã đổi, report không có same alert trong scope.
8. **Đối chiếu không làm hỏng workflow:** cookie still works; SSO/CSRF/origin/caching behavior theo policy.
9. Chỉ sau đủ evidence mới đặt `FIXED_VERIFIED`; nếu artifact chưa đúng hoặc route chưa thấy, ghi `BLOCKED`.

### 42.1. Ví dụ assertion HTTP trong integration test

Pseudocode trung lập nền tảng (không phải ZAP command):

```python
def assert_secure_session_cookie(login_response):
    # Login response trên HTTPS và bằng synthetic credentials.
    values = login_response.headers.get_all("Set-Cookie") or []
    session_cookies = [
        value for value in values
        if value.lstrip().startswith("SESSION=")
    ]
    assert session_cookies, "Missing SESSION cookie in expected response"
    for cookie in session_cookies:
        attributes = {
            part.strip().lower()
            for part in cookie.split(";")[1:]
        }
        assert "secure" in attributes
        assert "httponly" in attributes
        assert any(a.startswith("samesite=") for a in attributes)
```

**Pseudocode phải được điều chỉnh theo HTTP client, header API và cookie parser thực tế.** Tách `Set-Cookie` bằng dấu phẩy là không đáng tin trong nhiều trường hợp, còn kiểm `SameSite` cần **giá trị đúng policy**, không chỉ sự hiện diện. Mục đích là minh họa cách chuyển một alert thành regression kiểm chứng được.

## 43. Liên hệ Semgrep và CodeQL: tìm nguyên nhân của header/cookie alert

Passive alert cho biết **runtime response**. Muốn sửa nhanh, ta có thể dùng **SAST** để tìm nơi cấu hình:

| ZAP evidence | Việc tìm trong code | Công cụ/phương pháp |
|---|---|---|
| `SESSION` thiếu `Secure` | Session cookie setter/Spring Security/config reverse proxy | Code search, Semgrep config rule, review |
| Response thiếu `Cache-Control` | API middleware/filter và gateway policy | Static review, Spring filters/config, tests |
| `CSP` không xuất hiện | Security headers config và proxy overrides | Semgrep/CodeQL khi rule/model phù hợp |
| Stack trace lộ trong `500` | Exception handlers/debug flags | SAST và integration error tests |
| Reflected untrusted content ở HTML | Template/DOM sinks, source–sink dataflow | Semgrep taint/CodeQL và browser tests |
| CORS origin reflection | CORS config/response filter | Static config review, API/browser negative controls |

**Không phải mọi server header đều có trong source repository**: ingress controller, CDN, WAF, service mesh và reverse proxy có thể thêm/bỏ header. SAST sạch không phủ định ZAP evidence; ZAP thiếu alert không phủ định source-to-sink trace của CodeQL nếu route chưa được truy cập.

### 43.1. Hai lớp evidence cần cùng một artifact

Nếu Semgrep/CodeQL quét source commit `c2`, nhưng ZAP nhìn staging chạy image từ `c1`, không thể dùng DAST clean result để kết luận fix `c2` thành công. Lưu **source SHA, image digest, deployment config revision và report IDs**; có thể cần verification trên app/gateway/edge config cùng lúc.

## 44. Case study A: một cảnh báo cookie bị đánh giá sai

**Bối cảnh giả định:** ZAP Baseline trên staging trả ba alerts “Cookie No HttpOnly Flag”. Reviewer A muốn đặt toàn bộ High; Reviewer B muốn IGNORE tất cả vì ứng dụng chạy HTTPS.

Các response:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; SameSite=Lax
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; SameSite=Lax
Set-Cookie: XSRF-TOKEN=<REDACTED>; Path=/; Secure; SameSite=Lax
```

### 44.1. Phân tích

- `theme` là preference không nhạy cảm, client script có thể đọc; **thiếu HttpOnly không nhất thiết là một vulnerability**.
- `SESSION` là auth/session cookie, thiếu `HttpOnly` đáng ưu tiên review và sửa; HTTPS/`Secure` **không thay `HttpOnly`**.
- `XSRF-TOKEN` có thể **được thiết kế để JavaScript đọc và gửi lại** theo một CSRF mechanism hợp lệ; không tự yêu cầu HttpOnly nếu architecture cần JS truy cập, nhưng phải xem token binding, CSRF policy và XSS exposure.
- Cả ba `Set-Cookie` xuất hiện trong một response nhưng cần **phân loại theo chức năng**; không thể “all High” hoặc “all Ignore” theo cùng một tiêu chí.

### 44.2. Hành động đúng

Tạo các dispositions riêng: `theme` có thể safe/accepted policy, `SESSION` là finding cần remediation nếu policy yêu cầu, `XSRF-TOKEN` cần xác minh CSRF design. Giữ raw response đã redact, cookie names, version/owner; fix rồi test lại. **Không sửa bằng cách bật HttpOnly cho mọi cookie nếu app cần JS đọc XSRF token và workflow không hỗ trợ thay đổi đó**.

## 45. Case study B: báo cáo “0 alerts” nhưng authenticated route chưa quét

**Bối cảnh giả định:** job chạy ZAP Baseline và xuất:

```text
Target: https://staging.example.test
Spider visited:
  GET /                 -> 200
  GET /login            -> 200
  GET /api/orders       -> 302 Location: /login

Passive queue: 0 pending
Alerts after filters: 0
Build digest: d2
Expected mandatory route:
  GET /api/orders/order-a as alice-blue -> 200 with SYNTHETIC_ORDER_A
```

### 45.1. Vì sao đây không phải PASS?

1. `302 /login` cho biết **API authenticated flow chưa được quan sát**.
2. Passive queue rỗng chỉ chứng minh **đã xử lý những messages có sẵn**, không chứng minh route coverage.
3. `0 alerts` không chứa bằng chứng rằng order API có cache/cookie/response policy đúng.
4. Cần **auth preflight**: login cookie/session có hiệu lực, actor Alice đúng và positive control marker A.
5. Nếu target d2 không phải release candidate digest, cần sửa identity trước khi so findings.

**Kết luận:** `INCOMPLETE/BLOCKED` đối với security gate đòi authenticated order coverage. Làm lại phiên được cấp quyền, mở đúng route, chờ passive queue rồi đánh giá alerts. Nếu vẫn không có alert sau khi đủ coverage, chỉ được nói **“không phát hiện alert trong tập rules và traffic đã quan sát”**.

## 46. Lab thực hành: quan sát, đọc và triage trong ZAP

**Mục tiêu:** thực hiện một buổi quan sát an toàn bằng ZAP trên staging với tài khoản tổng hợp, tạo một hồ sơ passive alert có evidence và một kết luận coverage.

### 46.1. Chuẩn bị

1. Ghi target origin, scope được phép, build/artifact digest, phiên bản ZAP và policy revision.
2. Chuẩn bị một test browser profile riêng, địa chỉ ZAP proxy và CA trust được phê duyệt.
3. Chuẩn bị `alice-blue` và fixture `order-a` chứa marker tổng hợp.
4. Đảm bảo không có tự động active scan/fuzzer nào được bật trái kế hoạch.
5. Lập danh sách route bắt buộc: public homepage, login, order owner API, logout/cleanup nếu được phép.
6. Xác định request budget và những endpoints **không được crawler gọi**.

### 46.2. Quan sát

1. Mở trang public; xác nhận có HTTP message trong History.
2. Đăng nhập test user, quan sát `Set-Cookie` đã redact.
3. Mở API order của chính Alice, xác nhận marker A.
4. Mở raw request/response; ghi `Content-Type`, `Cache-Control`, CSP/HSTS/nosniff nếu có và cookie flags.
5. Quan sát các alerts được tạo sau khi passive queue hoàn tất.
6. **Không** thêm active-scan payload để “có thêm kết quả”.

### 46.3. Phân tích

1. Chọn một alert cookie/cache/header thật **nếu xuất hiện**; nếu không có, chọn một case giả định ở phần 44 và ghi rõ không phải finding thực.
2. Xác định rule, risk, confidence, method, URL, response evidence.
3. Đánh giá **security invariant** theo loại dữ liệu/public vs private.
4. Phân biệt **confirmed policy violation, false positive, needs review**.
5. Tìm root cause: app response filter, auth/session config, reverse proxy/gateway.
6. Đề xuất một regression test và remediation ngắn gọn; ghi owner.

### 46.4. Đầu ra cần có

| Artifact | Nội dung |
|---|---|
| Observation manifest | Target, build digest, ZAP version, scope, roles |
| Coverage matrix | Route/method/actor/expected marker/observed status |
| Passive queue evidence | Run complete hoặc reason incomplete |
| Redacted HTTP evidence | Header/body fragments đủ chứng minh |
| Alert triage | Rule ID, risk/confidence, invariant, disposition, owner |
| Fix/regression plan | Code/config change và phép kiểm sau deploy |
| CI decision | PASS/FAIL/NEEDS_REVIEW/BLOCKED với giải thích |

Không nộp ZAP session file chứa token thật. Nếu chỉ có dữ liệu giả lập, phải ghi **“hypothetical exercise”** thay vì tạo cảm giác đã scan và phát hiện lỗi trên sản phẩm.

## 47. Gherkin: điều kiện nghiệm thu cho quan sát và passive alerts

```gherkin
Feature: Quan sát HTTP và phân tích cảnh báo thụ động bằng OWASP ZAP

  Scenario: Nhìn thấy response đúng khi cấu hình browser proxy
    Given trình duyệt test sử dụng ZAP proxy được phê duyệt
    And target staging nằm trong phạm vi kiểm thử
    When test browser mở public route an toàn
    Then ZAP History ghi đúng request và response
    And không gửi credentials thật vào báo cáo chia sẻ

  Scenario: Không nhầm passive rules với spider
    Given một run ZAP Baseline có bật spider để khám phá URLs
    When pipeline đánh giá tác động tới target
    Then spider requests được tính vào traffic budget
    And passive rules không được mô tả là active attack payloads

  Scenario: Session cookie thiếu HttpOnly phải được phân loại theo chức năng
    Given response chứa SESSION cookie của ứng dụng thử nghiệm
    And cookie không có thuộc tính HttpOnly
    When reviewer phân tích passive alert
    Then reviewer xem cookie purpose, scope và browser behavior
    And không gắn nhãn exploited chỉ từ việc thiếu flag

  Scenario: Preference cookie không bị đánh đồng session cookie
    Given response có theme cookie không nhạy cảm được JavaScript đọc
    When ZAP báo thiếu HttpOnly
    Then reviewer được phép kết luận không áp dụng theo policy có bằng chứng
    And quyết định có owner, phạm vi và lý do

  Scenario: Passive queue chưa hoàn tất thì report chưa sẵn sàng
    Given HTTP capture đã có messages cần phân tích
    And passive scan queue còn pending messages
    When CI chuẩn bị lấy kết quả
    Then pipeline ghi INCOMPLETE hoặc chờ theo budget đã duyệt
    And không tự tuyên scan PASS vì chưa có alert

  Scenario: Thiếu authenticated route coverage không phải zero vulnerabilities
    Given API order yêu cầu phiên alice-blue
    And ZAP chỉ nhận response 302 chuyển hướng tới login
    When report không có passive alerts
    Then order API được ghi NOT_ASSESSED hoặc BLOCKED
    And CI không phát hành theo gate đòi route đó

  Scenario: Fix cookie flag phải được retest trên đúng artifact
    Given fix SESSION cookie nằm ở image digest d2
    And staging hiện chạy image digest d1
    When ZAP quan sát response có đầy đủ cookie flags
    Then không tự đánh dấu fix d2 là FIXED_VERIFIED
    And runtime retest của d2 bị BLOCKED cho tới khi deploy đúng artifact

  Scenario: Header absence không tự chứng minh impact nghiêm trọng
    Given ZAP báo thiếu Cache-Control ở một response
    When reviewer kiểm nội dung và cache context
    Then reviewer xác định dữ liệu có public hay private
    And chỉ đánh giá risk sau khi kiểm security invariant
```

**Gherkin là tiêu chí kiểm chứng**, chưa phải automated tests chạy được. Để triển khai cần step definitions, browser/API client, ZAP setup, scan manifest, report parser, test accounts, fixture reset và policy evaluator. Kịch bản không yêu cầu chủ động khai thác ứng dụng thật.

## 48. Checklist trước khi dùng passive scan làm bằng chứng DevSecOps

- [ ] Target, origin, build digest và môi trường staging đã được phê duyệt.
- [ ] Quyền kiểm thử, URL/method/actor scope và request budget rõ ràng.
- [ ] Không dùng dữ liệu khách hàng thật, token/cookie thật hoặc secret trong report chia sẻ.
- [ ] ZAP version, add-ons và passive ruleset/config được ghi rõ.
- [ ] Browser/API client thực sự gửi HTTP(S) qua ZAP proxy.
- [ ] ZAP CA chỉ được tin cậy trong test profile/truststore được cấp quyền.
- [ ] TLS errors được xử lý an toàn, không tắt verification ở production.
- [ ] Sites tree, History và Alerts không bị nhầm là cùng một loại dữ liệu.
- [ ] Có positive control xác minh session/user test còn hiệu lực.
- [ ] Context/include/exclude và scan scope không mở sang host bên thứ ba.
- [ ] Không bật active scan/fuzzer ngoài phê duyệt của lab.
- [ ] Browser click và spider requests có thể gây side effects nên đã được kiểm soát.
- [ ] ZAP Baseline được hiểu là có bước crawl tạo traffic, không phải “zero requests”.
- [ ] Report nêu URL/method/actor/route coverage, không chỉ đếm alerts.
- [ ] Passive queue được xử lý xong hoặc ghi rõ INCOMPLETE/BLOCKED.
- [ ] Những routes/roles không quan sát được bị ghi NOT_ASSESSED, không là safe.
- [ ] Mỗi alert có rule ID, risk, confidence, evidence, URL và response context.
- [ ] Risk của scanner được phân biệt với reviewer confidence và business impact.
- [ ] Header/cookie findings được phân loại theo **session vs preference, HTML vs JSON, private vs public**.
- [ ] Missing `Secure`, `HttpOnly` và `SameSite` được review riêng theo mục đích cookie.
- [ ] HSTS được đánh giá trên đúng HTTPS origin và subdomain policy.
- [ ] CSP/report-only/`frame-ancestors` được kiểm đúng browser context.
- [ ] `X-Content-Type-Options` và Content-Type được xem cùng response.
- [ ] Cache-Control được đánh giá theo data sensitivity và shared cache context.
- [ ] CORS được xem cùng Origin/credentials/Vary và authorization policy.
- [ ] Information disclosure alerts có bằng chứng thực, không chỉ regex generic.
- [ ] False positives có reviewer, reason, scope, expiry/review trigger.
- [ ] Không tắt toàn bộ rule chỉ vì một endpoint không áp dụng.
- [ ] Duplicate occurrences được nhóm theo root cause mà vẫn lưu HTTP evidence.
- [ ] API BOLA/field authorization được kiểm bằng actor/tenant tests riêng.
- [ ] SPA/GraphQL/WebSocket chưa bao phủ được nêu rõ trong residual risk.
- [ ] CI phân biệt tool failure, incomplete coverage, findings và policy gate.
- [ ] Không dùng `|| true` để che scanner error hoặc report missing.
- [ ] Report/parser format được validate theo đúng version, không dùng schema minh họa như output thật.
- [ ] SAST Semgrep/CodeQL và DAST findings liên kết bằng source/build identity.
- [ ] Fix được xác minh trên đúng image digest/config revision, không chỉ alert biến mất.
- [ ] Có owner, deadline, evidence refs và quyết định PASS/FAIL/NEEDS_REVIEW/BLOCKED.
- [ ] Dashboard “0 alerts” được diễn giải theo **rules và traffic đã quan sát**, không phải chứng nhận toàn bộ sản phẩm an toàn.

## 49. Tổng kết

**Quan sát lưu lượng và phân tích cảnh báo thụ động** với **OWASP ZAP** là kỹ năng đọc đúng **HTTP request/response** trước khi kết luận bảo mật. ZAP hoạt động như proxy để ghi History và Sites tree; **passive scanning** kiểm những messages đã được thấy để tạo alerts về cookie, headers, CSP, HSTS, MIME/nosniff, cache, CORS hoặc thông tin lộ ra response. Khi đánh giá, người kiểm thử phải xem **evidence gốc, URL/method/actor, loại dữ liệu, risk/confidence và quy tắc nghiệp vụ**, không coi alert name là exploit đã chứng minh.

Điều cốt lõi là **passive rule không tự phát sinh payload tấn công, nhưng browser/spider/baseline workflow vẫn có thể tạo requests và side effects**. Một báo cáo chỉ đáng tin nếu **đúng target/build, có authenticated coverage cần thiết, passive queue hoàn tất, report hợp lệ và không che scan errors**. Phân biệt false positive với không đủ evidence; ghi rõ routes chưa kiểm và không suy `0 alerts` đồng nghĩa `0 vulnerabilities`.

Trong **DEVSECOPS_SAST_DAST**, sử dụng ZAP để xác minh HTTP behavior trên môi trường được cấp phép, dùng **Semgrep/CodeQL** để tìm nguyên nhân từ mã nguồn và **API/browser regression tests** để kiểm chứng authorization/business logic mà passive scan không tự làm được. **Một buổi quét thụ động tốt không được đo bằng số cảnh báo, mà bằng khả năng quan sát đúng phạm vi, giải thích từng bằng chứng và dẫn tới bản sửa có thể xác minh trong CI/CD.**
