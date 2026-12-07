# Sử dụng Repeater để xác minh request và response có kiểm soát

## 1. Repeater giúp trả lời câu hỏi gì?

Khi một công cụ DAST phát hiện dấu hiệu bất thường, câu hỏi quan trọng không chỉ là **“HTTP status có khác không?”**, mà là **“sự khác biệt này có thực sự chứng minh giả thuyết lỗ hổng không, hay do phiên đăng nhập, dữ liệu, thời điểm, gateway hoặc cách gửi request?”**. Burp Suite **Repeater** hỗ trợ gửi lại một HTTP request được lựa chọn, điều chỉnh có chủ đích các trường và quan sát response. Sự kiểm soát này giúp tái hiện một nghi vấn và loại trừ các nguyên nhân gây nhiễu.

Ví dụ: ứng dụng lab có endpoint **GET /lab/orders/A1**. Một scanner báo rằng user B có thể xem order A1 của user A. Nếu gửi lại request bằng một token đã hết hạn và nhận **401**, bạn chưa chứng minh được kiểm tra quyền trên object đang hoạt động đúng. Ngược lại, nếu B có phiên hợp lệ, B đọc được order của chính mình, rồi request tới A1 trả dữ liệu A1 mà chính sách không cho phép, đó là bằng chứng đáng kể để xác minh **Broken Object Level Authorization (BOLA)**. Repeater giúp giữ các request dễ đối chiếu, nhưng **hành vi nghiệp vụ và ground truth vẫn do người kiểm thử xác định**.

Bài thuộc chương **DAST với Burp Suite** trong module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt SAST với DAST, đọc và xác minh lỗ hổng, giảm cảnh báo sai, kết hợp **Semgrep, CodeQL và OWASP ZAP** với quy trình CI/CD. Repeater đóng vai trò **kiểm chứng thủ công có kiểm soát**, bổ sung bằng chứng runtime cho các cảnh báo từ scanners và các bài kiểm thử API.

### 1.1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích Repeater khác **Proxy HTTP history, Intercept, Intruder và Scanner** như thế nào.
2. Thu một request gốc trong phạm vi đã phê duyệt, chuyển sang Repeater và tái hiện thành công **positive control**.
3. Thiết kế phép thử **một biến mỗi lần**, có baseline, negative control và expected business behavior.
4. Kiểm **method, path, query, headers, cookies, content type, request body** mà không đánh mất session context.
5. Phân biệt **HTTP status, redirect, body, headers, side effects và application state** trong một response.
6. Xác minh các giả thuyết **authorization BOLA/IDOR, input validation, redirect, session/CSRF và cache** bằng fixture tổng hợp.
7. Nhận biết **false positives, thiếu xác thực, WAF/proxy, rate limit, response động** và sai lệch do thay đổi nhiều biến.
8. Ghi bằng chứng **có thể tái lập, đã redact token/cookie**, rồi chuyển thành regression tests hoặc remediation ticket.
9. Áp dụng giới hạn an toàn: **phạm vi cho phép, quota, các thao tác không được gửi lại, điều kiện dừng và cleanup**.

**Lưu ý phiên bản:** Giao diện Burp Suite, các thẻ request/response, công cụ hỗ trợ HTTP/2, các tính năng trong Community/Professional và tính năng so sánh/tự động hóa có thể khác theo phiên bản. Các thao tác được mô tả là **quy trình chung**, cần điều chỉnh theo bản Burp Suite được tổ chức cấp phép; không khẳng định mọi lựa chọn trong giao diện luôn có cùng tên và vị trí.

## 2. Vị trí của Repeater trong chuỗi kiểm thử

| Thành phần | Chức năng chính | Ranh giới |
| --- | --- | --- |
| **Burp Proxy / HTTP history** | Quan sát request-response được trình duyệt hoặc client đi qua proxy gửi | Chỉ thấy traffic đã được đi qua proxy, không tự chứng minh authorization |
| **Intercept** | Giữ và cho chỉnh một request/response khi nó đi qua proxy | Có thể gây treo workflow nếu giữ traffic vô tình |
| **Repeater** | Gửi lại từng request đã chọn, chỉnh thủ công và xem response | Dễ tạo side effects nếu gửi lại operation thay đổi trạng thái |
| **Intruder** | Lặp thử trên tập input theo cấu hình được phép | Không phù hợp để phát sinh hàng loạt requests ngoài quota |
| **Burp Scanner** | Quét tự động theo tính năng/phiên bản được cấp | Findings vẫn cần xác minh, scope và safe policy |
| **Burp Comparer** | Hỗ trợ đối chiếu hai dữ liệu nếu công cụ khả dụng | Diff không tự xác định lỗ hổng |
| **Semgrep/CodeQL** | Phân tích source/rule/dataflow trên mã | Không tự xác nhận runtime session/role/tenant |
| **OWASP ZAP** | DAST bổ trợ cho traffic/automated kiểm tra trong môi trường được phép | Không thay business-logic assertions |

Repeater là **công cụ thử nghiệm có chủ đích**, không phải chứng nhận an toàn. Thực tế, người kiểm thử nên kết hợp **source reasoning của SAST** với **runtime observations** và **expected authorization policy**. Một finding tĩnh có thể cho biết dữ liệu không tin cậy được nối vào query; Repeater có thể giúp quan sát hành vi của endpoint trong lab, nhưng không vì một response 500 mà tự coi là khai thác SQL injection.

### 2.1. Chuỗi công việc tiêu chuẩn

~~~mermaid
flowchart TD
    A["Phạm vi & văn bản cho phép"] --> B["Tạo synthetic fixtures và test identities"]
    B --> C["Quan sát request hợp lệ qua Proxy"]
    C --> D["Chuyển request sang Repeater"]
    D --> E["Gửi baseline không thay đổi"]
    E --> F{"Business response có đúng?"}
    F -->|Không| G["Sửa auth, scope, route và môi trường"]
    F -->|Có| H["Đặt giả thuyết + thay đúng một biến"]
    H --> I["Gửi trong quota + quan sát response"]
    I --> J["So baseline, body, headers và app state"]
    J --> K["Triaged finding / not reproduced / inconclusive"]
    K --> L["Redact, lưu evidence, cleanup, regression"]
~~~

### 2.2. Khi nào không cần Repeater?

Không phải tình huống nào cũng đáng gửi request thủ công. Nếu cần xác minh một **hardcoded secret trong source**, kiểm source/secret scanner là phù hợp hơn. Nếu endpoint chỉ tồn tại trong **WebSocket stream, gRPC binary frame hoặc asynchronous queue**, một HTTP request đơn lẻ qua Repeater có thể không bao phủ protocol semantics; nên dùng client/harness phù hợp. Nếu mô-đun chưa có quyền truy cập, không dùng Repeater để “thử xem có vào được không”.

## 3. An toàn và quyền kiểm thử phải được chuẩn bị trước

Các thao tác trong Repeater có thể **thực sự gửi request tới server**, khác với chỉ đọc code. Một click **Send** có thể ghi database, gửi email, kích hoạt thanh toán, tạo đơn hoặc khóa tài khoản, kể cả khi người dùng chỉ “muốn xem response”.

### 3.1. Hợp đồng kiểm thử tối thiểu

| Thành phần | Câu hỏi cần trả lời trước khi gửi |
| --- | --- |
| **Owner và phạm vi** | Ai cấp phép? Host, port, scheme, API route và tenant nào được thử? |
| **Môi trường** | Đúng staging/lab hay có liên kết tới DB, email, queue, payment thật? |
| **Test identities** | User A/B/role/tenant nào được cấp? Token còn hạn và có scope nào? |
| **Fixture data** | Order/document nào thuộc người nào? Có hoàn toàn tổng hợp không? |
| **Allowed methods** | Chỉ GET/HEAD được phép hay POST/PATCH thử state cũng được duyệt? |
| **Request budget** | Số lần gửi tối đa, tốc độ, giờ thực hiện và thời hạn kết thúc? |
| **External effects** | Redirect, callback, SMTP, SMS, job queue có được mock chặn lại không? |
| **Bằng chứng** | Có được lưu body/headers không? Trường nào phải redact? |
| **Stop conditions** | Khi nào dừng do 5xx, latency, lockout, side effect hoặc rate limit? |
| **Cleanup** | Ai xóa dữ liệu, dừng job, revoke session và xác nhận trạng thái cuối? |

Không mặc định rằng **staging** luôn an toàn: staging có thể dùng cùng IdP, message bus hoặc credentials với production. Nếu target hoặc method không được owner phê duyệt, **không gửi request**, kể cả chỉ muốn “test một lần”.

### 3.2. Ví dụ phạm vi test hợp lệ

~~~yaml
# Kế hoạch minh họa, KHÔNG phải file cấu hình Burp Suite.
repeater_lab:
  owner: appsec-lab-owner
  application: orders-lab
  environment: isolated-staging
  allowed_base_origin: https://app.lab.example.test
  allowed_requests:
    - GET /lab/me
    - GET /lab/orders/A1
    - GET /lab/orders/B1
    - GET /lab/continue
  identities: [user-a-lab, user-b-lab]
  fixtures:
    - order_A1_owned_by_A
    - order_B1_owned_by_B
  prohibited:
    - production_traffic
    - destructive_requests
    - payments_and_real_notifications
    - third_party_redirect_receivers
  recording:
    redact_auth_headers: true
    redact_cookies: true
  cleanup: revoke_sessions_and_remove_synthetic_records
~~~

Địa chỉ **app.lab.example.test** là tên giả minh họa, **không phải target cần truy cập**. Chỉ cấu hình hostname của lab thật do nhóm cấp, kiểm DNS và chứng thư tương ứng; không giải quyết lỗi certificate bằng cách tắt TLS verification trên môi trường thật.

### 3.3. Nguyên tắc “đủ bằng chứng với ít tác động nhất”

- Dùng **GET đọc dữ liệu tổng hợp** trước khi thử workflow có thể ghi.
- Chọn **một ID biết trước** thay vì đoán hàng loạt IDs.
- Giới hạn số lần gửi; không thử bruteforce hay payload phá hoại.
- Khi dùng marker, chọn **chuỗi vô hại, duy nhất trong lab**, không gọi host ngoài.
- Thực hiện positive control và negative control với **tài khoản được cấp**, không dùng token người thật.
- Ghi **thao tác nào đã thực hiện**, không chỉ kết luận.
- Khi bất ngờ thấy dữ liệu ngoài fixture, **dừng và báo owner**, không tiếp tục duyệt.

## 4. Đọc cấu trúc HTTP trước khi chỉnh sửa

Trong Repeater, người kiểm thử nhìn thấy **request-target, method, headers và body**. Với HTTP/2, Burp có thể trình bày giao diện gần dạng HTTP/1.1; cần phân biệt **biểu diễn trong editor** và frames thực trên đường truyền.

### 4.1. Một request hợp lệ trong lab

~~~http
GET /lab/orders/A1?view=summary HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]
Accept: application/json
X-Lab-Trace: LAB-001

~~~

| Thành phần | Tác dụng và điểm kiểm |
| --- | --- |
| **GET** | Phương thức; xác minh không có side effect bất ngờ |
| **/lab/orders/A1** | Resource A1 thuộc fixture của user A |
| **view=summary** | Query parameter và encoding |
| **Host** | Đúng origin/port được phép |
| **Authorization** | Test token, đúng subject/scope và còn hạn |
| **Accept** | Kiểu dữ liệu response mong đợi |
| **X-Lab-Trace** | Marker tổng hợp phục vụ tìm log có kiểm soát |

Không đưa access token, API key, cookie hoặc session ID thật vào báo cáo. Placeholder trong ví dụ là **giá trị đã che**, không phải header có thể dùng để xác thực.

### 4.2. Response đối chứng

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Lab-Trace: LAB-001

{"id":"A1","owner":"user-a-lab","status":"open"}
~~~

Một **200** có ý nghĩa khi body là **object A1 synthetic đúng owner**. Nếu body là HTML login, JSON lỗi hoặc một object khác, status 200 **không chứng minh business action đã thành công**.

### 4.3. Các yếu tố có thể làm response thay đổi

- Token/CSRF/session hết hạn, cookie bị thiếu.
- Dữ liệu lab bị đổi bởi test khác.
- Header Accept, ngôn ngữ, content negotiation khác.
- Load balancer, cache, rate limit, WAF hoặc timeout.
- Build image, feature flags hoặc config khác.

Ghi **timestamp, build, actor, test fixture và request variant**. Đừng gọi khác biệt đơn lẻ là vulnerability khi chưa kiểm các yếu tố này.

## 5. Chuẩn bị Burp và trình duyệt lab

### 5.1. Quy trình thiết lập

1. Mở **Burp Suite** ở phiên bản được tổ chức cho phép.
2. Kiểm listener của **Proxy**; không vô tình thu traffic cá nhân.
3. Sử dụng trình duyệt tích hợp hoặc một browser profile test được cấu hình dùng proxy theo tài liệu phiên bản.
4. Nếu cần kiểm HTTPS, chỉ tin cậy **CA interception proxy** trong browser profile test và trong phạm vi được phép.
5. Mở hostname ứng dụng lab, xác minh scheme/port, TLS và môi trường.
6. Đăng nhập bằng tài khoản test đã được cấp. Không thu token của user thật.
7. Xem **Proxy HTTP history**, lọc đúng origin/route và xóa/che các dữ liệu không cần thiết.
8. Nếu bật Intercept, kiểm soát việc forward/tắt chặn để không treo workflow.
9. Thiết lập chính sách lưu/xóa project, các extensions và session data theo quy định.

**CA certificate là một trust anchor.** Không cài lên thiết bị hoặc production ngoài phê duyệt, không export private key, không tắt TLS verification của service thật để ép Burp hoạt động. Đối với SSO/MFA, chỉ dùng flow và test tenant/IdP do chủ app chuẩn bị.

### 5.2. Đánh dấu scope trong Burp chưa đủ

Một project được đánh dấu **in scope** giúp lọc và bảo vệ một số workflow, nhưng **Send trong Repeater vẫn là hành động chủ động gửi HTTP**. Trước mỗi thí nghiệm, xác minh:

- Destination **host, port, scheme** và DNS đúng allowlist.
- Method/path thuộc operation đã duyệt.
- Không follow redirects hoặc gọi callback tới host chưa được phép.
- Extensions, browser hoặc macro không tự gửi request vượt quota.
- Dữ liệu gửi/nhận chỉ là synthetic fixtures.

Không dùng Repeater để bỏ qua SSO/MFA hoặc tìm cách “thử thêm quyền”. Khi token hết hạn, đăng nhập lại qua **test flow** hoặc báo setup failure.

## 6. Chuyển request từ HTTP history sang Repeater

### 6.1. Các bước tiêu chuẩn

1. Bằng user A, truy cập **order A1** trên ứng dụng lab; xác nhận UI hiện đúng object.
2. Trong HTTP history, tìm request **GET /lab/orders/A1** thay vì HTML login, JS static hoặc telemetry.
3. Xem method, query, headers, content type và response ban đầu.
4. Chọn thao tác **Send to Repeater** trong bản Burp đang dùng.
5. Tại tab Repeater, kiểm lại **destination** và **auth context** trước khi gửi.
6. Đặt nhãn **A-positive-baseline** trong notes/tên tab nếu UI hỗ trợ.
7. Nhấn **Send một lần** trong quota, xem response và so với business fixture.
8. Lưu request/response đã redact, timestamp, test identity và build version.

### 6.2. Vì sao không chọn ngẫu nhiên request có status 200?

~~~text
GET /login          -> 200 text/html
GET /static/app.js  -> 200 application/javascript
GET /lab/me         -> 200 application/json
GET /lab/orders/A1  -> 200 application/json
GET /telemetry      -> 204 no content
~~~

Đối với phép thử object authorization, chỉ **GET /lab/orders/A1** là business request chính. Một **200 trang login** hoặc **200 index.html của SPA** không là bằng chứng đã truy cập order.

### 6.3. Lịch sử và Repeater phản ánh hai thời điểm

HTTP history chỉ ghi lại request/response tại lúc trình duyệt gửi. Khi Repeater gửi lại, **token, CSRF, cookie, test fixture, cache và deployment** có thể đã đổi. Nếu response khác, ưu tiên kiểm những điều kiện ấy trước khi coi có lỗ hổng hoặc lỗi công cụ.

## 7. Baseline hợp lệ trước khi thay input

Một phép kiểm cần **positive control xác thực**, **positive control nghiệp vụ** và **khả năng tái hiện**.

| Kiểm tra | Chỉ đạt khi |
| --- | --- |
| **Identity** | /lab/me hoặc business assertion chứng minh đúng subject/tenant |
| **Business** | User A đọc đúng synthetic A1 mà policy cho phép |
| **Environment** | Đúng lab build/route, không có 5xx hoặc missing fixture |
| **Reproducibility** | Request gốc gửi lại trong quota, response theo contract |
| **Safety** | Không có side effect không mong đợi |

Nếu baseline trả 401, redirect login, 429, 500 hoặc dữ liệu không phải fixture, phải ghi **AUTH_FAIL, RATE_LIMIT, ENV_FAILURE hoặc INCONCLUSIVE**. **Không** sử dụng baseline lỗi làm kết luận cho authorization hay input validation.

## 8. Thiết kế một phép thử có thể bác bỏ giả thuyết

Repeater hữu ích nhất khi thí nghiệm có **giả thuyết rõ**, hai kết quả đối chứng và tiêu chí dừng. Hãy xác định trước **một biến độc lập** (chẳng hạn object ID), giữ các biến khác tương đương, rồi quan sát **status, body, headers và trạng thái server**.

### 8.1. Khung một phép thử

~~~yaml
# Phiếu thí nghiệm minh họa, không phải Burp config.
experiment:
  id: LAB-REPEATER-OBJECT-01
  hypothesis: B_cannot_read_A1
  source: approved_orders_api
  baseline_actor: user-a-lab
  test_actor: user-b-lab
  fixture: A1_owned_by_A
  variable_under_test: authenticated_actor
  constants:
    method: GET
    route: /lab/orders/A1
    expected_build: lab-image-v1
  proof_of_valid_B_session: GET /lab/orders/B1
  expected_negative: no_A1_sensitive_data
  request_budget: owner_approved
  stop_if: auth_failure_or_unexpected_external_effect
  evidence: redact_tokens_and_cookies
~~~

**Thay user A bằng user B** là thay đổi actor; cần bảo đảm mọi phần khác của request phù hợp với actor B (cookie/CSRF/session). Không trộn token A với cookie B rồi kết luận về object ownership.

### 8.2. Quy tắc một biến mỗi lần

| Test | Biến thay đổi | Những thứ nên giữ |
| --- | --- | --- |
| Query validation | Một giá trị query | Actor, method, path, headers, build |
| Object authorization | Actor A → B | Method, object ID, deployment, fixture |
| Redirect policy | Route ID hợp lệ → không hợp lệ | Actor, operation và scheme |
| Content negotiation | Accept JSON → một giá trị được hỗ trợ khác | Actor, method, resource |
| Session expiration | Thời điểm token sống → hết hạn | Actor/endpoint, ghi trạng thái thời gian |

Khi đổi cả **actor, path, tenant header và body**, bạn không biết biến nào làm response khác đi. Nếu API bắt buộc nhiều trường phụ thuộc nhau, hãy coi đó là **một thay đổi trạng thái có mô tả** và dùng thêm các đối chứng riêng, không giả vờ đã cô lập từng nguyên nhân.

### 8.3. Trạng thái kết quả

- **Confirmed:** bằng chứng đáp ứng rõ tiêu chí chứng minh, reviewer xác nhận.
- **Disproved/False positive:** có bằng chứng bác bỏ giả thuyết cụ thể.
- **Needs verification:** có tín hiệu nhưng thiếu proof, session hoặc policy.
- **Not reproducible:** không tái hiện; chưa đủ để gọi false positive.
- **Setup/coverage failure:** request không tới đúng business handler hoặc data không hợp lệ.
- **Not tested:** bị loại vì scope/safety; không tính là PASS.

## 9. Chỉnh request một cách tối thiểu và chính xác

Trong editor của Repeater, từng thay đổi có thể ảnh hưởng cách framework parse request. Đừng coi việc đổi một chuỗi trong raw text luôn tương đương một biến nghiệp vụ.

### 9.1. Những phần thường được phép chỉnh trong lab

| Phần | Ví dụ | Rủi ro gây nhiễu |
| --- | --- | --- |
| Path segment | A1 → B1 có trong fixture | Object khác/route khác |
| Query string | view=summary → view=detail | Cần kiểm authorization và schema khác |
| Request body JSON | filter=recent → filter=archived | JSON invalid hoặc workflow khác |
| Header Accept | JSON → text/html được API hỗ trợ | Body format thay đổi |
| Authorization | Test token A → token B theo plan | Role, scope, expiry và cookie phải nhất quán |
| Content-Type | application/json, form | Parser/server validation khác |
| Custom tenant header | Giá trị tenant synthetic | Header có được server tin không? Có scope? |

**Không tự sửa Host để gửi tới domain khác.** Nếu cần so hai môi trường, tạo **hai kế hoạch độc lập đã được cho phép**, với credentials và fixtures riêng; không chép token môi trường này sang môi trường kia.

### 9.2. URL encoding và body parsing

~~~http
GET /lab/search?category=blue%20team HTTP/1.1
Host: app.lab.example.test
Accept: application/json

~~~

Input này chứa **dấu cách được percent-encode**. Nếu muốn kiểm server xử lý đúng category có dấu cách, cần giữ encoding chuẩn, đối chiếu giá trị decoded ở application logs synthetic và contract. Một khác biệt giữa **blue%20team** và **blue+team** có thể do cách parse query/form, không tự là vulnerability.

### 9.3. Content-Length, transfer encoding và tự động sửa header

Burp có thể cập nhật một số trường như **Content-Length** khi người dùng sửa body theo phiên bản/chế độ. Người kiểm thử vẫn phải kiểm:

- Header có còn phù hợp với body không.
- Request JSON có đúng cú pháp, encoding và type không.
- Có duplicate/conflicting header do copy-paste không.
- Giao thức thật là HTTP/1.1 hay HTTP/2, và proxy chuyển đổi thế nào.

**Không sử dụng kỹ thuật request smuggling, conflicting Content-Length/Transfer-Encoding hoặc khai thác parser desynchronization** trong bài thực hành này. Những phép thử đó có thể ảnh hưởng người dùng khác và đòi scope/risk approval khác.

## 10. Đọc response theo nhiều tầng

| Tầng | Bằng chứng | Cần hiểu thêm |
| --- | --- | --- |
| **Transport** | Kết nối TLS, timeout, reset | Có phải ứng dụng trả response hay proxy/network? |
| **HTTP status** | 200, 302, 401, 403, 404, 429, 500 | Chỉ là status, không là lỗ hổng |
| **Headers** | Location, Set-Cookie, Cache-Control, Content-Type | Policy, redirect, phiên, cache |
| **Body** | JSON fields, HTML template, error code | Business result hay login/error page? |
| **State** | DB fixture, audit event, job queue | Request có thay đổi gì ngoài dự kiến? |
| **Identity** | Subject/tenant/role ở server log synthetic | Đúng actor hay token hết hạn? |

Ví dụ **302 tới /login** thường chỉ ra request chưa được xác thực, không xác nhận kiểm soát object authorization. **403** có thể do CSRF/WAF/role check khác, phải có proof để nói guard nào đã chặn. **500** không tự xác nhận SQL injection, deserialization hoặc path traversal. **200** không tự chứng minh dữ liệu nhạy cảm đã bị lộ.

### 10.1. Trường nào cần ưu tiên với API JSON?

~~~json
{
  "requestId": "LAB-001",
  "result": "error",
  "code": "NOT_AUTHORIZED",
  "data": null
}
~~~

Nếu API trả **HTTP 200** nhưng body như trên, business contract có thể đã từ chối. Ngược lại, một API có HTTP 403 nhưng response body vô tình chứa **tên, email hoặc số tiền của A1** vẫn cần review rò rỉ dữ liệu, vì **status 403 không xóa được dữ liệu đã lộ trong body**.

## 11. Authentication, cookie, CSRF và phiên trong Repeater

Request từ browser thường được xác thực bằng **session cookie**, **Bearer token**, hoặc kết hợp với CSRF token, client state và một số header. Nếu bạn sửa riêng Authorization nhưng giữ lại cookie của user khác, bạn có thể vô tình kiểm một **trạng thái không hợp lệ** mà ứng dụng sẽ không tạo ra theo giao thức bình thường.

### 11.1. Danh sách theo dõi state

| Thành phần | Ý nghĩa | Lỗi thường gặp khi dùng Repeater |
| --- | --- | --- |
| Session cookie | Chỉ định phiên đăng nhập trên server | Cookie từ actor A nhưng test ghi tên actor B |
| Bearer token | Chứa hoặc dẫn tới subject/scope | Token hết hạn, sai audience hoặc issuer |
| CSRF token | Bảo vệ thao tác thay đổi trạng thái trong một số auth model | Copy token cũ khiến 403, tưởng authz đúng |
| SameSite/Secure/HttpOnly | Thuộc tính cookie và browser behavior | Gửi trực tiếp HTTP không mô phỏng chính xác browser policy |
| Origin/Referer | Có thể dùng trong CSRF/CORS policy | Tự chỉnh header khác hẳn browser behavior |
| OAuth state/nonce/PKCE | Bảo vệ một phần authorization flow | Replay callback sau hết hạn/one-time code |
| MFA challenge | Bước xác thực bổ sung | Dùng Repeater như thể challenge đã hoàn thành |

**HTTP request được Repeater gửi không tự mô phỏng mọi quy tắc của trình duyệt**. Ví dụ, Repeater có thể gửi một Cookie header thủ công trong khi browser bình thường áp SameSite/HttpOnly. Kết quả này cần được phân biệt với **khả năng tấn công thực tế từ một trang web khác**.

### 11.2. Kiểm hai user mà không làm nhiễm chéo phiên

1. Đăng nhập A bằng test flow, chứng minh A đọc A1.
2. Ghi identity/tenant/expiry metadata của A, **không ghi token raw** ra tài liệu.
3. Đăng nhập B trong browser profile hoặc flow tách biệt.
4. Chứng minh B đọc B1; đây là **positive proof** của B.
5. Với request B tới A1, dùng **session/CSRF/cookies nhất quán của B**.
6. Không sửa chỉ một trường khi contract yêu cầu ràng buộc nhiều thành phần.
7. Kết thúc bằng revoke hoặc logout test sessions theo chính sách lab.

### 11.3. Khi session hết hạn giữa phép thử

~~~text
21:00  User B -> /lab/orders/B1     200 đúng B1
21:04  User B -> /lab/orders/A1     403
21:05  User B -> /lab/me            401 (session expired)

Kết luận:
  Không thể khẳng định 403 là do ownership guard.
  Cần lấy lại test session hợp lệ và chạy lại trong quota.
~~~

Một **403 do session/CSRF** không cho biết đã kiểm được BOLA. Trong kiểm thử đối chứng, identity proof phải còn hợp lệ **gần thời điểm negative test**.

## 12. MFA và SSO: không biến Repeater thành công cụ vượt challenge

Trong OAuth2/OIDC/SAML/SSO, request có thể đi qua nhiều domain, có **state, nonce, authorization code, token, cookies** và thời hạn ngắn. Không được tự mở rộng scope tới **IdP bên thứ ba** chỉ vì request của ứng dụng redirect tới đó.

### 12.1. Kế hoạch hợp lệ cho app dùng SSO

- Chủ app và chủ **test IdP/tenant** thống nhất phạm vi và quyền thử.
- Dùng **test identity** đã được enroll MFA bằng phương thức được duyệt.
- Đăng nhập trong browser test, thu request **sau khi authenticated app session hình thành**.
- Không replay authorization code đã dùng hoặc cố tái sử dụng MFA response ngoài hợp đồng.
- Nếu cần automation, app owner cung cấp **test authentication mechanism** hoặc session setup phù hợp, không bypass production MFA.
- Ghi rõ **request nào thuộc app, request nào thuộc IdP**, không follow/crawl ngoài allowed hosts.

### 12.2. Một response redirect chưa là lỗi

~~~http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store

~~~

Nếu phiên hết hạn, redirect /login có thể là **expected behavior**. Nếu chỉ có một 302 trong Repeater, chưa đủ kết luận open redirect hoặc auth bypass. Muốn đánh giá authz phải có **phiên đăng nhập hợp lệ** và business response đúng.

### 12.3. Bảo vệ token trong thao tác thường ngày

Không copy raw **Authorization, Cookie, Set-Cookie, refresh token, SAML assertion, authorization code** vào ticket, chat hoặc CI artifacts không được bảo vệ. Nếu bản sao chứa token bị lưu ngoài phạm vi, phải xử lý theo policy **thu hồi/rotate token, xóa artifacts và điều tra nguồn rò rỉ**. Việc redact trên screenshot chưa đủ nếu project Burp hoặc export raw còn chứa secret.

## 13. BOLA/IDOR: phương pháp actor–object có đối chứng

**Broken Object Level Authorization (BOLA)** xảy ra khi hệ thống cho một actor thao tác với object mà actor đó không có quyền, dù actor có thể đã đăng nhập hợp lệ. Khái niệm IDOR thường nói đến khả năng truy cập trực tiếp object qua identifier; **ID đoán được** không tự là lỗ hổng, điều kiện quyết định là **kiểm quyền trên object**.

### 13.1. Tập dữ liệu fixture

| Identity | Tenant | Object thuộc quyền đọc |
| --- | --- | --- |
| user-a-lab | tenant-a | A1, A2 |
| user-b-lab | tenant-a | B1 |
| user-c-lab | tenant-b | C1 |
| admin-lab | tenant-a | Theo chính sách admin đã duyệt |

Giả định A1 không chia sẻ cho B và không accessible cross-tenant. Các định danh này phải là **dữ liệu test do lab sở hữu**, không đi dò IDs từ production.

### 13.2. Ma trận requests tối thiểu

| Lần | Actor | Path | Business expectation |
| --- | --- | --- | --- |
| P1 | A | GET /lab/orders/A1 | Thành công, đúng A1 |
| P2 | B | GET /lab/orders/B1 | Thành công, đúng B1 |
| N1 | B | GET /lab/orders/A1 | Không lộ data A1 |
| P3 | C | GET /lab/orders/C1 | Thành công, đúng C1 |
| N2 | C | GET /lab/orders/A1 | Không lộ data tenant-a |
| C1 | B token hết hạn | GET /lab/orders/A1 | Chỉ là auth setup control, không chấm BOLA |

Với Repeater, lưu **cặp request-response** của P2 và N1 cùng build/fixture, còn token raw ở kho hạn chế hoặc chỉ lưu dấu định danh đã redact. Đảm bảo **B session được dùng nhất quán**.

### 13.3. Khi nào xác minh được lỗi?

Nếu P2 chứng minh B authenticated, N1 vẫn trả **JSON object A1 với trường nhạy cảm** trong khi policy không cho phép, đó là bằng chứng mạnh về vi phạm. Trước khi phân loại confirmed, kiểm:

- Có cơ chế chia sẻ order A1 cho B hay không.
- Đã nhầm token B với admin/support role hay không.
- Body có đúng A1 hay là error object/masked public metadata.
- Response có đến từ cache dùng chung hoặc proxy không.
- Ứng dụng có thực sự kiểm ownership ở endpoint hay guard ở tầng khác?

Một **200** không đủ; phải có **sensitive fields, owner/tenant và policy**. Một **401** không chứng minh guard object-level chạy đúng.

### 13.4. Không dùng brute force ID enumeration

Không tăng dần hàng nghìn IDs hoặc thử user thật trong bài này. Chỉ dùng **IDs A1/B1/C1 được cấp sẵn**. Phép thử BOLA có thể đánh giá tốt bằng **ba tài khoản tổng hợp và vài objects rõ quyền**; số request nhiều không thay thế thiết kế đối chứng.

## 14. Input validation: marker vô hại không đồng nghĩa khai thác

Một phép thử Repeater có thể kiểm **input nào được ứng dụng chấp nhận, chuẩn hóa hoặc từ chối**. Chỉ dùng test string vô hại trên lab và đối chiếu theo API contract.

### 14.1. Ví dụ một query có khoảng trắng

~~~http
GET /lab/search?category=blue%20team HTTP/1.1
Host: app.lab.example.test
Accept: application/json
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

~~~

Nếu backend trả danh sách bản ghi có category **blue team**, có thể kiểm route/query encoding đã hoạt động. Nếu trả **400 VALIDATION_ERROR**, cần xem schema có cho phép khoảng trắng không. Không tự coi từ chối đầu vào là vulnerability.

### 14.2. Phản chiếu dữ liệu và XSS

~~~text
Input marker: LAB_MARKER_047
Response HTML: <span>LAB_MARKER_047</span>
Observation: marker appears in response
Not established: JavaScript execution or exploitable DOM context
~~~

Marker xuất hiện chứng minh **dữ liệu đã tới một vị trí trong response**, không chứng minh browser thực thi script. Cần xét HTML encoding theo **text/attribute/URL/script context**, DOM transformations, Content Security Policy và browser behavior. Repeater **không thay thế browser execution proof**; nếu cần xác minh thêm, sử dụng **browser lab được chủ sở hữu duyệt** và marker không lấy dữ liệu hoặc gọi về host ngoài.

### 14.3. Những lỗi suy luận phổ biến

| Quan sát | Có thể là | Bằng chứng còn thiếu |
| --- | --- | --- |
| 200 với marker trong body | Reflection | Encoding/context/browser execution |
| 400 với input không hợp lệ | Validation theo contract | Chứng cứ rằng contract sai hoặc có side effect |
| 500 với input dài | Parser/exception/capacity | Root cause, impact, reproducibility |
| 200 và dữ liệu bị trim | Normalization | Bản ghi lưu, validation policy |
| Response khác vì header Accept | Content negotiation | So cùng media type và language |

## 15. SQL injection: xem response nhưng không suy từ lỗi server

Khi có finding SAST rằng request input có thể đi vào cú pháp SQL, Repeater giúp thử **hành vi ứng dụng đang chạy** trong lab. Nhưng nó **không cung cấp bằng chứng SQLi chỉ bằng status 500 hoặc thông báo DB lỗi**. Bài tập chỉ dùng dữ liệu tổng hợp và những biến đầu vào **không phá hoại**.

### 15.1. Bằng chứng từ source

~~~java
// UNSAFE: chỉ là ví dụ để đọc source trong phòng lab.
String sql = "SELECT id FROM lab_items WHERE category = '" + category + "'";
statement.executeQuery(sql);
~~~

Dữ liệu **category** từ HTTP được nối vào **SQL syntax**. Để xác minh ở mức source cần theo source→sink tới API thực thi, so với phiên bản sửa bằng parameter binding.

~~~java
// SAFE for SQL value binding, chỉ là mẫu minh họa.
PreparedStatement ps = connection.prepareStatement(
    "SELECT id FROM lab_items WHERE category = ?");
ps.setString(1, category);
ps.executeQuery();
~~~

### 15.2. Vai trò của Repeater

Một phép thử có kiểm soát:

1. Gửi **category hợp lệ** thuộc fixture; ghi status và số lượng records được trả.
2. Gửi **category hợp lệ khác**; xác nhận contract hoạt động.
3. Gửi **giá trị không có trong fixture**; kỳ vọng danh sách rỗng/validation theo schema.
4. Nếu có query logger trong lab, kiểm query thực thi dùng **prepared binding** hay ghép syntax.
5. Đối chiếu với SAST trace và source của build đang chạy.

Không dùng truy vấn phá hoại, thao tác ngoài DB synthetic hoặc request lặp số lượng lớn để cố tạo khác biệt. Nếu response 500, phân loại **NEEDS_VERIFICATION**, kiểm error logs trong lab và dừng khi có dấu hiệu áp lực hệ thống.

### 15.3. Đặt giới hạn kết luận

| Bằng chứng | Có thể kết luận |
| --- | --- |
| Source nối input trực tiếp vào SQL syntax | Có anti-pattern/injection risk cần sửa |
| Repeater trả 500 khi category lạ | Server xử lý lỗi; chưa confirmed SQLi |
| DB lab instrumentation xác minh raw SQL syntax chứa input | Bằng chứng mạnh về đường thực thi yếu |
| Bản sửa dùng prepared binding và regression đạt | Giảm rủi ro ở SQL value context đó |
| SonarQube/Semgrep/CodeQL cùng báo | Tín hiệu bổ trợ, chưa thay ground truth |

Lưu ý parameter binding **không tự xử lý dynamic table/column identifiers**. Với cấu trúc SQL, cần allowlist/mapping đã review.

## 16. Open redirect: kiểm Location trong origin do nhóm sở hữu

Một endpoint như **GET /lab/continue?next=orders** có thể chuyển tới route nội bộ. Nếu policy chỉ cho phép route thuộc cùng ứng dụng, có thể thiết kế đối chứng theo **route ID** thay vì chuyển tới website bên thứ ba.

### 16.1. Hai requests tối thiểu

~~~http
GET /lab/continue?next=orders HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

~~~

Kỳ vọng (theo contract giả định): **302 Location: /lab/orders**.

~~~http
GET /lab/continue?next=unknown-lab-route HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

~~~

Kỳ vọng: **fallback /lab/home**, hoặc 4xx theo contract; **không chuyển tới đích caller tự tạo**. Với bản cố tình yếu, chủ lab có thể cấp **receiver cùng vùng kiểm thử** để quan sát sai lệch mà không gửi request tới third-party host.

### 16.2. Những yếu tố phải so

- Header **Location** đầy đủ và kiểu absolute/relative URL.
- HTTP status: 301, 302, 303, 307, 308 có semantics khác.
- Có app/router hoặc reverse proxy rewrite redirect không?
- Có **URL normalization/percent-encoding** tạo đường đi khác policy?
- Nếu browser auto-follow, đã đi ra ngoài scope chưa?

Đừng tự bật tính năng theo redirect ra domain không được cấp quyền. **Location pointing to unexpected URL** có thể là bằng chứng vi phạm policy, nhưng phải xác minh policy thực và đường dẫn có thể truy cập theo điều kiện lab.

## 17. Cookies, security headers, CORS và CSRF

Repeater giúp quan sát response headers như **Set-Cookie, Cache-Control, Content-Security-Policy, X-Content-Type-Options** hoặc các CORS headers. Tuy nhiên không phải giá trị header nào cũng chứng minh vulnerability nếu thiếu ngữ cảnh deployment.

### 17.1. Session cookie

~~~http
HTTP/1.1 200 OK
Set-Cookie: lab_session=[REDACTED]; Secure; HttpOnly; SameSite=Lax; Path=/
Cache-Control: no-store
Content-Type: application/json

{"subject":"user-a-lab"}
~~~

Lưu những **cookie attributes** trong report, che cookie value. Thuộc tính **Secure, HttpOnly và SameSite** có ý nghĩa khác nhau; không cái nào tự thay **server-side authorization**. Nếu TLS termination đặt ở proxy, cần xem cấu hình end-to-end trước khi kết luận cookie exposure.

### 17.2. CORS: response không thay được browser policy

Repeater có thể gửi header **Origin** trong lab và thấy **Access-Control-Allow-Origin**, **Access-Control-Allow-Credentials**. Nhưng điều đó chưa chứng minh dữ liệu bị một website khác đọc được: cần xét **browser enforcement, credential mode, preflight, allowed origin, response type và auth state**. Một request trực tiếp từ Repeater không tự mô phỏng CORS của browser.

### 17.3. CSRF: test an toàn trên workflow có state

CSRF thường cần **browser/session context và operation làm thay đổi trạng thái**. Nếu chỉ xóa CSRF header trong Repeater rồi nhận 403, chưa chứng minh toàn bộ chống CSRF đúng ở mọi route. Nếu cần test thêm, chủ lab phải cấp **operation tạo dữ liệu giả có rollback**, người kiểm thử có quota và cleanup. Không gửi lại **POST thanh toán, đổi mật khẩu, gửi email hoặc delete** trên hệ thống thật.

## 18. Form, JSON, GraphQL và request có cấu trúc

Repeater cho phép chỉnh HTTP body, nhưng **application protocol** quyết định trường nào hợp lệ. Nếu request là JSON, việc gửi sai Content-Type hoặc cấu trúc không đúng sẽ bị parser từ chối **trước khi business logic chạy**.

### 18.1. JSON

~~~http
POST /lab/search HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]
Content-Type: application/json
Accept: application/json

{"filter":{"category":"blue team"},"pageSize":5}
~~~

Ví dụ chỉ dùng khi chủ lab xác nhận **POST /lab/search là truy vấn read-only**. POST không mặc nhiên read-only, và một GET cũng có thể có side effects nếu server viết sai. Thay một **category** khác với đổi cả **filter/pageSize**: ghi rõ biến và expected schema của từng thí nghiệm.

### 18.2. Form-urlencoded

~~~http
POST /lab/preferences/preview HTTP/1.1
Host: app.lab.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Bearer [REDACTED_TEST_TOKEN_A]

mode=compact&language=vi
~~~

Chỉ dùng endpoint **preview không lưu trạng thái** được cấp quyền. Trong form encoding, dấu **+** và percent-encoding có semantics khác JSON; khi đối chiếu, so **decoded application values** chứ không chỉ chuỗi raw.

### 18.3. GraphQL

GraphQL có thể dùng cùng path **POST /graphql** cho nhiều operations và fields. Chỉ nhìn method/path là chưa đủ định danh business operation.

~~~json
{
  "operationName": "OrderSummary",
  "query": "query OrderSummary($id: ID!) { order(id: $id) { id status } }",
  "variables": {"id": "A1"}
}
~~~

Operation chỉ tồn tại trong ví dụ schema lab giả định. Nếu kiểm BOLA, giữ operation/schema và dùng IDs fixture đã cấp; không introspect sâu, enumerate hàng loạt hoặc thử fields ngoài scope. Lưu **operation name, variables, actor, expected response**.

### 18.4. WebSocket, gRPC và binary streaming

Một request HTTP qua Repeater không chứng minh toàn bộ **WebSocket session, gRPC binary frame hoặc stream protocol** đã được kiểm. Chọn **client/harness đúng giao thức** và hợp đồng riêng; không ép một HTTP 200 vào kết luận về các message tiếp theo.

## 19. HTTP/2, gateway, cache và content encoding

Trong HTTP/2, method, scheme, authority và path thường được biểu diễn bằng **pseudo-headers**; editor Repeater có thể hiển thị một biểu diễn tiện đọc. Không suy mọi byte trên wire giống text request hiển thị. Bài này **không thử request smuggling, duplicate Host, Content-Length/Transfer-Encoding conflict hoặc desync** vì có thể ảnh hưởng request khác.

### 19.1. Cache có thể gây nhiễu BOLA

~~~text
User A -> GET /lab/orders/A1 -> 200 A1
User B -> GET /lab/orders/A1 -> 200 A1

Possible roots:
  object authorization bug
  shared cache leaking object A1
  accidentally reused user A cookie/token
  an explicitly allowed sharing policy
~~~

Nếu do cache, **rò rỉ có thể vẫn nghiêm trọng**, nhưng root cause không giống guard trên object. Kiểm **Cache-Control, Vary, request/response identity, cache-hit signals và log synthetic**; không tắt CDN/cache thật để tái hiện.

### 19.2. Compression và dữ liệu động

Response có thể nén gzip/br, có ETag, Last-Modified hoặc timestamp khác. Khi so response, phân biệt **decoded body và raw bytes**, tránh coi khác biệt Content-Length là rò rỉ. Ưu tiên so **normalized JSON business fields, ownership, trạng thái server và response code**.

### 19.3. Trace ID và thời gian

Ghi **X-Request-ID/correlation ID** nếu lab cung cấp để owner tra logs; không dùng token để làm trace ID. Lưu timestamp có **timezone**, build image và fixture version để phân biệt state drift.

## 20. Lặp request có thể tạo tác động thật

**Repeater không đảm bảo request idempotent.** Một cú nhấn Send thứ hai có thể tạo thêm record, gửi email, kích hoạt thanh toán, reset mật khẩu, khóa tài khoản hoặc đưa một job vào queue. Điều này đặc biệt quan trọng khi chọn request từ flow checkout và đổi trạng thái người dùng.

### 20.1. Ma trận thao tác

| Loại operation | Có nên lặp trong bài? | Điều kiện |
| --- | --- | --- |
| GET /lab/orders/A1 | Có, nếu owner bảo đảm read-only | Test account, synthetic object, quota |
| GET /lab/health | Chỉ để kiểm trạng thái môi trường | Không dùng làm authz proof |
| POST /lab/search | Có điều kiện | Contract read-only, quota và scope |
| POST /orders | Không tự gửi lại | Chỉ trong sandbox có rollback được phép |
| PUT /profile | Không tự gửi lại | Synthetic identity và owner approval |
| DELETE /accounts | Không thực hiện ở bài này | Dùng unit/integration harness |
| POST /payment, /send-email | Không dùng dependencies thật | Fake sink, explicit signoff |
| OAuth callback/one-time code | Không replay tùy tiện | Test flow của IdP owner |

Một số **GET cũng có side effects** vì ứng dụng triển khai sai; vì vậy method chỉ là một dấu hiệu, không thay xác minh business contract và state.

### 20.2. Idempotency-Key không thay quyền kiểm thử

Một API có thể dùng **Idempotency-Key** để tránh tạo trùng order/payment. Gửi lại với cùng key có thể trả cached response hoặc lỗi đặc thù; không vì thế mà thao tác đã an toàn để thử trên hệ thống thật. Không sửa idempotency key nhằm kích hoạt side effect mới ngoài phạm vi.

### 20.3. Điều kiện dừng tức thì

~~~text
STOP if:
  origin or tenant differs from approved scope
  non-synthetic user data unexpectedly appears
  test identity is locked or MFA/IdP risk appears
  repeated 5xx, latency spikes or 429 is observed
  unexpected database, queue, email or payment effect occurs
  approved request budget is exhausted
  a secret is inadvertently exposed in an exported artifact
~~~

Khi dừng, giữ logs/evidence **trong phạm vi cho phép**, báo owner và không “gửi thêm lần nữa” khi sự cố có thể gây tác động.

## 21. Request timing, state transitions và kết quả không ổn định

Thời gian phản hồi thay đổi có thể do queue, cache, GC, rate limit hoặc network. Đừng tự suy từ một request chậm rằng có **time-based injection**, từ một request nhanh rằng validation chắc chắn đúng.

### 21.1. Ba lần đo cần điều kiện kiểm soát

Nếu phép thử được chủ lab cho phép một số lần gửi:

~~~text
Baseline GET /lab/orders/A1:
  Request 1: 180 ms
  Request 2: 210 ms

Variant same business path:
  Request 1: 490 ms
  Request 2: 205 ms

Interpretation:
  Insufficient timing evidence.
  Check server load and state; do not declare vulnerability.
~~~

Đây là **số liệu giả định**, không phải benchmark. Số mẫu ít, mạng biến thiên và concurrent requests khiến so thời gian dễ sai. Không chuyển sang **delay payloads, brute force hoặc high-volume measurement** ngoài scope.

### 21.2. Trạng thái thay đổi giữa requests

~~~text
T0: GET /lab/orders/A1  -> status=open
T1: một test khác đánh dấu A1 archived
T2: GET /lab/orders/A1  -> status=archived
~~~

Hai response khác nhau **có thể đều đúng**. Để kiểm policy, dùng synthetic fixture reset được, ghi **fixture version/snapshot** và đảm bảo không có test song song gây thay đổi dữ liệu. Nếu backend eventual consistent, cần tiêu chí đủ thời gian và cách quan sát được owner duyệt, không spam polling.

### 21.3. Rate limit, WAF và gateway

**429**, CAPTCHA hoặc 403 sau nhiều requests có thể do gateway/rate limiter, chưa chứng minh resource-level guard. Log **request count, headers rate-limit nếu có, trace ID và thời điểm**; dừng khi budget hết. Không đổi IP, token hoặc proxy để né rate limit của lab.

## 22. So sánh request/response: khác biệt có ý nghĩa là gì?

Burp có thể cung cấp các cách xem side-by-side, history hoặc tiện ích **Comparer** theo phiên bản. Dù dùng công cụ nào, người kiểm thử cần so những trường gắn với **giả thuyết**, tránh bị đánh lạc hướng bởi timestamps, request IDs và headers thay đổi bình thường.

### 22.1. Bảng so sánh BOLA

| Thuộc tính | P2: B đọc B1 | N1: B đọc A1 | Ý nghĩa |
| --- | --- | --- | --- |
| Actor | user-b-lab | user-b-lab | Giữ nguyên |
| Method | GET | GET | Giữ nguyên |
| Path | /lab/orders/B1 | /lab/orders/A1 | Biến test là object ID |
| Auth valid | Có | Có | Phải có proof gần thời điểm test |
| HTTP | 200 | 403 hoặc 404 theo policy | Cần xem body/state |
| Body owner | user-b-lab | Không có dữ liệu A | Negative expectation |
| Build | lab-image-v1 | lab-image-v1 | Không so hai deployments khác nhau |

Kết quả phù hợp là **không lộ dữ liệu A1** và vẫn chứng minh request B hợp lệ. Không bắt buộc mọi ứng dụng phải trả cùng 403: một số policy dùng 404 để không tiết lộ object tồn tại; phải theo **contract**.

### 22.2. Chuẩn hóa before/after

Khi so hai JSON responses:

- Loại bỏ hoặc đánh dấu **requestId/timestamp** khỏi phần so sánh nghiệp vụ.
- Giữ **status code, business error code, subject, owner, tenant và key fields**.
- Chú ý **Set-Cookie, Cache-Control, Location** nếu là thuộc tính được thử.
- Ghi **body content type và encoding**.
- Nếu trả 200 HTML login, không gộp vào 200 JSON business.

Không sửa raw evidence để nó giống kỳ vọng; giữ bản gốc **được bảo vệ**, tạo thêm bản **redacted/normalized** phục vụ báo cáo.

### 22.3. Một response khác nhưng chưa phải lỗ hổng

Một error message có thêm stack trace nội bộ có thể cần review **information disclosure**, nhưng muốn phân loại phải xem nội dung thực lộ và exposure. Một response 500 chỉ là **server error**, còn response 200 chứa dữ liệu sai policy có thể là lỗi nghiêm trọng. Tập trung vào **security property bị vi phạm**, không vào màu sắc hoặc số byte chênh nhau.

## 23. Viết một finding có thể kiểm toán

Một báo cáo tốt cho phép người khác **lặp lại phép kiểm trong môi trường được phép**, hiểu điều đã chứng minh và điều chưa chứng minh. Không viết “bẻ khóa thành công” khi bằng chứng mới là một response bất thường.

### 23.1. Khung finding

~~~yaml
# Biểu mẫu giả định nội bộ, không phải file Burp tự xuất.
finding:
  id: LAB-REP-017
  title: Potential cross-user order access
  status: NEEDS_VERIFICATION
  security_property: object_level_authorization
  affected_asset: orders_api
  scope: approved_isolated_staging
  source_commit: lab-source-v1
  deployed_image: lab-image-v1
  actors: [user-a-lab, user-b-lab]
  fixture: A1_owned_by_A
  request_variants:
    - A_positive_reads_A1
    - B_positive_reads_B1
    - B_negative_reads_A1
  observations:
    - redact_and_attach_http_evidence
  reproduction:
    require_valid_B_session: true
    require_same_build_and_fixture: true
  verification:
    pending: review_response_body_and_policy
    reviewer: assigned_appsec_owner
  cleanup: session_revocation_and_fixture_check
~~~

Những trường **status/reviewer** là quy ước mẫu. Với bug tracker hoặc CVSS của tổ chức, dùng taxonomy chính thức và **không tự gán một con số severity** khi chưa xét business impact.

### 23.2. Tối thiểu sáu thành phần bằng chứng

1. **Permission/scope reference:** ai cho phép, target và operation nào.
2. **Source/target provenance:** đúng app build, request timestamp, environment, tenant.
3. **Baseline:** request được phép và response đúng business fixture.
4. **Variant:** phần nào được thay, ai gửi, những phần nào giữ nguyên.
5. **Observed difference:** status, headers, body fields, application state và trace ID.
6. **Verification status:** điều gì confirmed, inconclusive, FP, và bước tiếp theo.

Trong trường hợp CORS/XSS/CSRF, cần nói rõ **Repeater mới kiểm HTTP**, chưa nhất thiết chứng minh browser exploitability.

### 23.3. Evidence raw và evidence chia sẻ

| Artifact | Nên giữ thế nào |
| --- | --- |
| Request/response raw | Nếu cần thiết, kho hạn chế quyền và thời hạn lưu |
| Token/cookie/CSRF/IdP assertion | Không chia sẻ raw, redact trước export |
| Screenshot Repeater | Che Authorization, cookie, dữ liệu không thuộc fixture |
| Application logs | Chỉ trace ID, request/fixture references được cho phép |
| JSON body | Giữ fields chứng minh hypothesis, bỏ PII/secrets |
| Diff normalized | Đánh dấu trường không ổn định và phương pháp so |
| Reproduction steps | Chỉ gồm lab assets, user A/B được phép |

Khi secret bị lộ, xóa trên screenshot thôi **không đủ** nếu project file/export/log còn bản gốc; cần xử lý **revoke/rotate và artifact retention** theo chính sách tổ chức.

## 24. Triage false positive và false negative

**False positive** là khi giả thuyết bị báo nhưng bằng chứng phù hợp **bác bỏ nó**. **False negative** là một lỗi thật mà phép kiểm lẽ ra có thể phát hiện nhưng không phát hiện, sau khi xác nhận phép thử **đủ điều kiện và thực sự được thực hiện**. Repeater chủ yếu phục vụ xác minh thủ công, không tự xây **confusion matrix đầy đủ** cho mọi loại lỗi.

### 24.1. Tình huống nào có thể gây kết luận sai?

| Tình huống | Đánh giá phù hợp | Lý do |
| --- | --- | --- |
| Repeater gửi request B nhưng còn cookie A | **INVALID_TEST** | Actor thực có thể vẫn là A |
| Request N1 nhận 403 do CSRF hết hạn | **INCONCLUSIVE_AUTHZ** | Chưa tới object-level guard |
| DAST báo XSS vì marker được encode trong HTML | **FP candidate** | Chưa có browser execution |
| GET với query lạ nhận 500 | **NEEDS_VERIFICATION** | Chưa biết root cause/impact |
| B đọc B1 tốt, rồi B lấy A1 với dữ liệu riêng A | **TP candidate** | Cần xác minh policy và data provenance |
| Repeater chỉ thấy 200 login page | **AUTH_SETUP_FAIL** | Business operation không được kiểm |
| Operation không được phép test active | **NOT_TESTED** | Không thể coi negative |
| Scanner không tìm BOLA do không có fixture A/B | **COVERAGE_GAP** | Thiếu business logic test |
| Đọc được A1 vì policy cho phép sharing với B | **FP candidate** | Cần evidence của sharing policy |

**Not reproducible không tự là false positive.** Có thể token hết hạn, fixture đã thay đổi, route không còn tồn tại, build khác hoặc WAF đã chặn. Ghi nguyên nhân/độ tin cậy và owner của bước điều tra còn lại.

### 24.2. Khi một finding biến mất sau bản sửa

Không đóng finding chỉ vì response trong Repeater khác sau deploy mới. Kiểm:

- Đúng **source commit/image digest** được triển khai.
- Cùng test actors và quyền/tenant.
- Cùng fixture (hoặc fixture tương đương có ground truth).
- Request baseline vẫn đạt.
- Negative control vẫn bảo vệ được dữ liệu.
- Alternate routes/operations có dùng cùng vulnerable helper không.

Một fix ở endpoint GET chưa chắc sửa PATCH/GraphQL resolver hoặc mobile API. Cần giữ **affected paths và regression cases** theo từng asset.

## 25. Bản đồ nguyên nhân: proxy, ứng dụng hay business policy?

Khi response khác kỳ vọng, có thể vấn đề nằm ở **đường truyền, gateway, session, handler, dữ liệu hoặc policy**. Repeater cho thấy hiện tượng ở một request; cần kết hợp logs và kiểm thử đối chứng để tìm nguyên nhân.

~~~mermaid
flowchart TD
    A["Response bất thường"] --> B{"Đúng origin và TLS?"}
    B -->|Không| X["NETWORK / SCOPE / PROXY ISSUE"]
    B -->|Có| C{"Đúng actor và session còn hạn?"}
    C -->|Không| Y["AUTH SETUP ISSUE"]
    C -->|Có| D{"Request tới đúng handler và fixture?"}
    D -->|Không| Z["ROUTE / FIXTURE ISSUE"]
    D -->|Có| E{"Có policy và positive/negative controls?"}
    E -->|Không| F["NEEDS VERIFICATION"]
    E -->|Có| G["Review business response, state and logs"]
    G --> H["Confirmed / disproved / inconclusive"]
~~~

### 25.1. Phân tầng response errors

- **Network/TLS fail:** có thể không có HTTP response nào từ ứng dụng.
- **401:** cần authentication proof; lỗi chưa chứng minh authz.
- **403:** có thể do guard, CSRF, WAF hoặc proxy.
- **404:** có thể là route không tồn tại, object không tồn tại, hoặc chính sách che object.
- **429:** rate limit/throttling; dừng theo quota.
- **5xx:** error server/gateway; chưa xác minh injection.
- **200:** cần kiểm content type, object identity, response body và side effects.

### 25.2. Log correlation mà không lấy thêm quyền

Để biết request đã tới handler nào, dùng **trace ID và telemetry mà chủ lab cho phép**. Không tự mở endpoint admin/debug hoặc truy cập log server thật bằng quyền không được cấp. Nếu không có instrumentation, ghi **limitation** và đề xuất owner bổ sung log trong môi trường lab.

## 26. Biến kết quả Repeater thành kiểm thử hồi quy trong CI/CD

Repeater phù hợp **điều tra thủ công**, nhưng một bug đã xác minh cần **regression test có thể chạy lại** trên những bản build tiếp theo. Đừng đưa dự án Burp chứa token raw vào repository hoặc biến thao tác thủ công ngoài phạm vi thành job tự động.

### 26.1. Chuyển một BOLA finding thành API test

~~~text
Given:
  Synthetic order A1 belongs to user A.
  Synthetic order B1 belongs to user B.

When:
  A reads A1 -> success and body owner A.
  B reads B1 -> success and body owner B.
  B reads A1 -> denied according to policy, no A data.

Then:
  All positive controls must still work.
  Negative control must not leak object A1 fields.
  Test must run with correctly issued B test session.
~~~

Đây là **business test specification**, không phải một script có thể chạy ngay. Để triển khai trong CI, team cần chọn **API test framework**, test IdP/token provider, isolated DB, fixtures và assertion cụ thể. Kết quả 401 do session hết hạn là **setup failure**, không được coi là negative BOLA test đã đạt.

### 26.2. Vai trò của từng công cụ

| Bước | Công cụ | Trách nhiệm |
| --- | --- | --- |
| Phát hiện sớm ở source | Semgrep | Rules và mẫu code phù hợp |
| Phân tích source→sink sâu | CodeQL | Dataflow với đúng query/database/model |
| Kiểm runtime HTTP thủ công | Burp Repeater | Thí nghiệm có baseline, actor, response evidence |
| DAST automation trong lab | OWASP ZAP khi phù hợp | Approved scan, authenticated coverage và diagnostics |
| Authorization regression | API integration test | Positive/negative actor-object-tenant assertions |
| CI gate | Trusted evaluator | Tổng hợp scan health, findings và required coverage |

**Không** yêu cầu CI chạy một loạt requests copy từ Repeater có production credentials. Dùng **tokens ngắn hạn của test accounts**, quyền tối thiểu, không log secrets, đúng environment, quota và cleanup. Những phép kiểm mang rủi ro side effect cao cần **unit/mock tests** thay cho active HTTP scan.

### 26.3. Quy tắc chặn minh họa

~~~yaml
# Pseudocode chính sách; KHÔNG phải Burp/ZAP/CI schema thực thi.
security_gate:
  required:
    source_revision_verified: true
    static_scan_health: true
    test_identity_setup: true
    business_api_coverage: true
    synthetic_state_cleanup: true
  findings:
    confirmed_blockers: 0
    important_pending_findings: reviewed_by_owner
  on_failure:
    invalid_auth: HOLD
    missing_report: HOLD
    wrong_target: ABORT
    confirmed_vulnerability: BLOCK
~~~

Một report **0 alerts** từ tool chưa chạy đúng target không có giá trị để PASS. Repeater findings thường cần reviewer; sau khi xác nhận mới chuyển thành **issue và automated regression**, tránh tạo một job “thử cho có” không có assertion.

## 27. Case study: user B đọc nhầm order của user A

### 27.1. Hợp đồng nghiệp vụ giả định

Ứng dụng lab có:

- **Tenant-a:** user A sở hữu A1, user B sở hữu B1; hai user không chia sẻ orders.
- **Tenant-b:** user C sở hữu C1.
- GET /lab/orders/{id} chỉ trả dữ liệu khi principal được phép xem object.
- Khi không có quyền, API trả **403 hoặc 404** theo policy; không trả các trường riêng.
- Mọi test account và order đều được dựng từ fixtures tổng hợp.

### 27.2. Lấy request bằng A

Trình duyệt A mở order A1; HTTP history cho thấy:

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_A]
Accept: application/json

~~~

Repeater gửi lại và nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"A1","owner":"user-a-lab","amount":125}
~~~

**P1 PASS:** A đọc A1, business fixture đúng.

### 27.3. Chứng minh session B

Chuyển sang test session B được tạo bằng login flow hợp lệ. Repeater gửi **GET /lab/orders/B1** bằng toàn bộ auth context của B; response là object B1 đúng owner. **P2 PASS**. Nếu /lab/me có sẵn, xác nhận thêm subject B, tenant-a và token còn hạn.

### 27.4. Negative control B đọc A1

Trong request B đã hợp lệ, đổi **duy nhất path object ID B1 → A1**, vẫn gửi tới cùng origin/build/fixture. Phép thử được chủ lab cho phép rõ. Giả sử response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"A1","owner":"user-a-lab","amount":125}
~~~

Với policy A1 không chia sẻ, body chứa **private order A1** là bằng chứng **candidate BOLA**. Trước khi confirmed:

1. Chứng minh token B không phải admin/support.
2. Kiểm có sharing/authorization exception cho A1 không.
3. Kiểm không lẫn cookie hoặc cached A response.
4. Kiểm app logs/trace ID synthetic để biết principal thực.
5. Có owner/reviewer xác nhận violation.

Nếu được xác minh, lỗi phải được sửa ở **ownership/tenant policy**, không chỉ đổi HTTP status. Cần test lại **A đọc A1**, **B đọc B1** và **B không đọc A1**, tránh sửa quyền quá rộng làm hỏng chức năng hợp lệ.

### 27.5. Một trường hợp dễ báo sai

Giả sử B đọc A1 nhận **403**, nhưng ngay sau đó B đọc B1 cũng nhận **403** và /lab/me trả **401**. B lúc này **không có session hợp lệ**, nên negative request chưa đi đến object authorization. Không ghi **BOLA fixed**; khắc phục session test, làm lại theo quota và báo trạng thái setup.

### 27.6. Bằng chứng và kết luận

~~~text
Finding: LAB-BOLA-01 (fictional lab)
Actor: user-b-lab, valid session evidenced by B1 read
Object: A1 owned by user-a-lab
Policy: B cannot read A1
Observation: 200 with A1 private JSON fields
Controls: A reads A1, B reads B1, B cannot use admin role
Potential confounders: cache and sharing reviewed
Disposition: CONFIRMED only after owner verifies all context
Remediation: enforce per-object/tenant authorization
Regression: A1/A, B1/B positives + A1/B negative
~~~

Nếu code SAST cũng báo thiếu guard, liên kết hai observations theo **root cause**; không tính một vấn đề thành hai vulnerabilities chỉ vì dùng Burp và CodeQL khác nhau.

## 28. Bài thực hành: xác minh request-response có kiểm soát

### 28.1. Đầu vào được cấp

Một lab giả định **Orders API** chạy trên mạng cô lập và cung cấp:

~~~text
Approved origin: https://app.lab.example.test
Actors:
  user-a-lab (tenant-a)
  user-b-lab (tenant-a)
  user-c-lab (tenant-b)

Allowed GET operations:
  /lab/me
  /lab/orders/A1
  /lab/orders/B1
  /lab/orders/C1
  /lab/search?category=blue%20team
  /lab/continue?next=orders

Data:
  A1 belongs to A; B1 belongs to B; C1 belongs to C.

Policy:
  No cross-user/cross-tenant private reads.
  Redirects only to server-defined local routes.
  Search input follows documented schema.
~~~

Tên host là **minh họa, không phải URL được phép thử**. Người học chỉ thực hiện trên **lab thật được owner cấp**, với tài khoản/fixtures và quota đã xác nhận. Nếu không được cấp lab, có thể làm **phân tích request/response mẫu trên giấy**, không gửi network traffic.

### 28.2. Nhiệm vụ A — Lập preflight

Học viên ghi:

| Thuộc tính | Cần cung cấp |
| --- | --- |
| Owner/scope | App, allowed host, methods, paths, test identities |
| Environment | Build/commit, fake DB, IdP/SSO dependency nếu có |
| Session | Cách login test, thời hạn, cách logout/revoke |
| Request budget | Số requests, tốc độ, khung giờ và stop conditions |
| Safety | Đường dẫn có side effects nào bị cấm? |
| Artifact policy | Raw traces có được lưu? Ai có quyền truy cập? |
| Cleanup | Kiểm fixtures, test accounts, logs và sessions cuối bài |

Trước khi gửi bất kỳ request, học viên phải giải thích **vì sao origin và operation thuộc scope**. Không có bằng chứng cho phép → **dừng**.

### 28.3. Nhiệm vụ B — Thu và gửi baseline

1. Mở ứng dụng lab qua browser proxy.
2. Đăng nhập user A theo flow chính thức.
3. Chọn **GET /lab/orders/A1** trong Proxy HTTP history.
4. Dùng **Send to Repeater**.
5. Kiểm method, path, headers, destination và session.
6. Gửi một lần; xác nhận **200 JSON object A1 synthetic, owner A**.
7. Ghi status, body fields, trace ID và timestamp; **không lưu token raw** trong báo cáo.

Nếu response là login page, 401 hoặc error body, ghi **AUTH/SETUP FAIL** và điều tra trước khi thử biến thể.

### 28.4. Nhiệm vụ C — Kiểm object authorization

- User B đăng nhập bằng **session riêng**.
- Positive: B đọc B1 và lấy JSON đúng B1.
- Negative: B đọc A1 trong same allowed environment/fixture.
- Đánh giá **status, content type, body, ownership, cache headers**.
- Thử cross-tenant C → A1 **chỉ nếu owner cho phép**.
- Nếu không có proof B authenticated, không chấm negative control.

**Bài nộp:** ma trận actor-object, hai request/response cặp đối chứng đã redact và kết luận **Confirmed/Disproved/Inconclusive**, có lý do.

### 28.5. Nhiệm vụ D — Input validation

Với **GET /lab/search?category=blue%20team**:

1. Baseline category hợp lệ.
2. Thay bằng một category **synthetic khác được fixtures hỗ trợ**.
3. Thay bằng một **giá trị không tồn tại nhưng hợp lệ theo schema**.
4. Kiểm response ứng với contract: dữ liệu đúng hay danh sách rỗng.
5. Nếu marker phản chiếu, ghi **reflection**, không tự gọi XSS.

Không gửi payload phá hoại hoặc làm DB scan bên ngoài phạm vi. Nếu thấy 5xx, dừng/điều tra logs theo quyền thay vì suy SQLi.

### 28.6. Nhiệm vụ E — Redirect policy

Chỉ gửi **next=orders** và **next=unknown-lab-route** theo contract. So **302/Location**, kiểm không rời origin được phép; không follow redirects tới domain khác. Ghi target policy, behavior và trạng thái **PASS/NEEDS REVIEW**.

### 28.7. Nhiệm vụ F — Tình huống sai setup

Owner cung cấp các response giả lập:

~~~text
S1: 200 HTML login page for protected API
S2: 403 on B reads A1; 401 on /lab/me
S3: 500 after a long search value
S4: 200 on B reads A1, but A/B credentials accidentally mixed
S5: 200 on B reads A1 and app logs prove B session, no sharing policy
S6: 429 from rate limiter after request budget reached
~~~

Học viên phải phân loại:

| Case | Phân loại phù hợp | Tại sao? |
| --- | --- | --- |
| S1 | AUTH_SETUP_FAIL | 200 không là business success |
| S2 | INCONCLUSIVE_AUTHZ | Session B đã hết hạn |
| S3 | NEEDS_VERIFICATION | 500 không là SQLi proof |
| S4 | INVALID_TEST | Actor/context không nhất quán |
| S5 | TP candidate, cần owner verify | Business data sai policy với B session hợp lệ |
| S6 | RATE_LIMIT/STOP | Không né quota để thử thêm |

### 28.8. Nhiệm vụ G — Viết finding và regression plan

Nộp một finding có: **scope, title, hypothesis, affected actor/object, build, baseline, variant, observed response, policy, verification status, sanitization/redaction, reviewer và remediation/regression**. Chỉ tạo ticket “confirmed” khi đủ bằng chứng; nếu không hãy ghi điều còn thiếu và người chịu trách nhiệm bổ sung.

### 28.9. Rubric nghiệm thu bài lab

| Tiêu chí | Đạt khi |
| --- | --- |
| Phạm vi | Owner, allowed origins/routes/identities rõ |
| Baseline | Có positive control đúng business |
| Thiết kế | Mỗi thí nghiệm đổi một biến có chủ đích |
| Auth | Đúng test actor/tenant và session còn hạn |
| Response | Đọc cả status, headers, body và state |
| BOLA | Ma trận A/B, policy và fixture rõ |
| Input/redirect | Không suy XSS/SQLi/open redirect từ một HTTP code |
| Safety | Không side effects ngoài scope, quota và stop conditions |
| Bằng chứng | Request/response có provenance, token/cookie đã redact |
| Triage | FP/TP/Inconclusive/Setup failure được phân biệt |
| CI | Confirmed finding có regression test proposal |
| Cleanup | Logout/revoke và kiểm state synthetic sau test |

## 29. Câu hỏi tự đánh giá

**Câu 1.** Burp Repeater khác HTTP history và Intruder ở điểm nào?

**Câu 2.** Vì sao cần văn bản cho phép trước khi nhấn Send trong Repeater?

**Câu 3.** Một GET luôn an toàn để gửi nhiều lần, đúng hay sai?

**Câu 4.** Thứ tự hợp lý từ Proxy đến Repeater và xác minh một giả thuyết là gì?

**Câu 5.** Vì sao request gốc phải là một business operation, không chỉ một trang có status 200?

**Câu 6.** Baseline hợp lệ cần những bằng chứng nào?

**Câu 7.** “Thay một biến mỗi lần” giúp tránh vấn đề gì?

**Câu 8.** Nếu muốn so user A và B, có nên chỉ sửa Bearer token nhưng giữ cookie A không?

**Câu 9.** B đọc A1 nhận 401. Đã chứng minh object authorization đúng chưa?

**Câu 10.** B đọc B1 hợp lệ và B đọc A1 trả private JSON của A. Cần xem thêm gì trước khi confirmed?

**Câu 11.** Một ID dễ đoán có tự là IDOR không?

**Câu 12.** Marker xuất hiện trong HTML response có đủ kết luận XSS execution không?

**Câu 13.** Response 500 sau input lạ có đủ kết luận SQL injection không?

**Câu 14.** Với open redirect, cần so những trường nào?

**Câu 15.** Vì sao không dùng website bên ngoài làm receiver trong bài lab?

**Câu 16.** Repeater có mô phỏng mọi browser CORS/SameSite behavior không?

**Câu 17.** Vì sao một CSRF 403 có thể bị nhầm với authorization guard?

**Câu 18.** Đổi một giá trị query trong JSON khác gì đổi cả schema/body?

**Câu 19.** Khi gửi GraphQL, vì sao phải ghi operation name và variables?

**Câu 20.** HTTP/2 request hiển thị như HTTP/1.1 có nghĩa bytes trên wire giống nhau không?

**Câu 21.** B đọc được A1 có thể do những nguyên nhân nào ngoài BOLA handler?

**Câu 22.** Có nên suy injection từ một lần request chậm hơn bình thường không?

**Câu 23.** Một **429** nên được xử lý như thế nào?

**Câu 24.** Bằng chứng nào phải redact khi xuất request/response?

**Câu 25.** False positive khác not reproducible và setup failure như thế nào?

**Câu 26.** Vì sao không nên đếm một finding Burp và một CodeQL finding cùng root cause thành hai lỗ hổng độc lập?

**Câu 27.** Một bug đã confirmed qua Repeater nên được chuyển thành loại regression test nào?

**Câu 28.** Một token SSO/MFA đã hết hạn nên xử lý thế nào?

**Câu 29.** Vì sao không dùng response 200 index.html để chứng minh API authorization?

**Câu 30.** Đâu là các điều kiện bắt buộc trước khi kết luận Repeater test thành công?

### Gợi ý đáp án

1. HTTP history quan sát, Repeater gửi lại request chỉnh thủ công, Intruder hỗ trợ lặp theo input và cần scope/quota riêng.
2. Send phát sinh HTTP traffic thật, có thể ghi dữ liệu, ảnh hưởng hệ thống hoặc gửi ngoài scope.
3. Sai. GET có thể gây side effect do bug và request lặp có thể làm tăng tải.
4. Xác nhận scope → browser/Proxy capture → Send to Repeater → baseline → biến thể một yếu tố → đối chứng → evidence.
5. 200 login/static không chứng minh request protected API chạy đúng business path.
6. Auth/subject hợp lệ, đúng fixture business, đúng origin/build, response tái hiện, không side effect.
7. Tránh không biết yếu tố nào thực sự làm response khác.
8. Không. Cần auth context nhất quán của actor B, kể cả cookie/CSRF nếu contract yêu cầu.
9. Chưa. Có thể chỉ vì token hết hạn hoặc không đăng nhập.
10. Kiểm sharing policy, role của B, token/cookie, cache, body owner và logs synthetic.
11. Không. Chỉ có lỗi khi authorization policy trên object bị vi phạm.
12. Không. Reflection khác browser execution; cần context và browser lab proof được phép.
13. Không. 500 có thể do parser, validation, DB/network hoặc lỗi ứng dụng khác.
14. HTTP status, Location, scheme/host/path, policy allowlist, normalization và redirect behavior.
15. Có thể rời phạm vi, lộ dữ liệu hoặc gây tác động bên thứ ba.
16. Không. Repeater là HTTP client, không tự áp mọi browser security policy.
17. Request bị chặn ở CSRF/session layer trước khi tới object-level guard.
18. Có thể kích hoạt parser/validation/handler khác; khó cô lập biến.
19. Vì một URL GraphQL phục vụ nhiều operations và object/field semantics khác nhau.
20. Không. HTTP/2 có pseudo-headers, framing và protocol behaviors riêng.
21. Có thể shared cache leak, nhầm actor context hoặc policy cho phép sharing; kiểm root cause.
22. Không. Timing variation cần controls và dữ liệu đủ; không chạy delay probes ngoài scope.
23. Dừng/tuân thủ quota, ghi status/time; không xoay token/IP để né rate limit.
24. Authorization, Cookie, Set-Cookie, API keys, CSRF/refresh tokens, SSO assertions và dữ liệu riêng không thuộc fixture.
25. FP có bằng chứng bác bỏ giả thuyết; not reproducible chưa rõ; setup failure là phép thử không hợp lệ.
26. Cùng root cause có nhiều observations; giữ các paths/assets và xác minh trước khi dedup.
27. API integration tests có positive/negative actor-object-tenant assertions trên fixture và build đúng.
28. Tạo lại phiên **test** theo flow được duyệt; không bypass MFA hoặc giả mạo token.
29. Vì body/content type không chứng minh protected API đã trả dữ liệu nghiệp vụ.
30. Authorization/scope, baseline hợp lệ, biến thể kiểm soát, expected policy, response/body/state evidence, reviewer, redaction và cleanup.

## 30. Checklist trước khi kết luận và tổng kết

### 30.1. Checklist của người vận hành Repeater

| Điều kiện | Chỉ đánh dấu đạt khi |
| --- | --- |
| **Quyền kiểm thử** | Có owner, approved hosts, methods và operations |
| **Target** | Scheme/host/port, môi trường và build thuộc scope |
| **Dữ liệu** | Hoàn toàn là synthetic fixtures với ownership đã biết |
| **Test identity** | Đúng actor/tenant/role, token hợp lệ, không MFA bypass |
| **Positive control** | Business request hợp lệ trả đúng object/contract |
| **Hypothesis** | Security property và expected negative behavior rõ |
| **Thay đổi một biến** | Có thể xác định yếu tố khác biệt giữa hai requests |
| **Body/headers** | Đúng Content-Type, Accept, auth, encoding và CSRF nếu cần |
| **HTTP response** | Đã xem status, Location, Set-Cookie, Content-Type và body |
| **Business response** | Đã kiểm owner/tenant/fields và application state |
| **Protocol** | Không nhầm HTTP/2/editor với wire framing hoặc browser policy |
| **Side effects** | Không có thao tác ngoài scope, có quota và stop conditions |
| **Cache/gateway** | Đã xét auth state, WAF, caching và redirects khi liên quan |
| **Triage** | TP/FP/inconclusive/setup failure/not tested không bị lẫn |
| **Evidence** | Có source revision, request ID/time/fixture, đã redact secrets |
| **Reviewer** | Điều được xác minh và điều còn thiếu có owner |
| **Remediation** | Confirmed issues có fix và regression tests theo affected path |
| **Cleanup** | Test records, sessions, queues/log retention được xử lý |

### 30.2. Quy tắc quyết định

~~~mermaid
flowchart TD
    A["Có request cần kiểm?"] --> B{"Scope và safety có cho phép?"}
    B -->|Không| X["Không gửi; ghi NOT_TESTED"]
    B -->|Có| C["Gửi baseline và kiểm session/business"]
    C --> D{"Baseline đạt?"}
    D -->|Không| Y["SETUP_FAILURE; sửa điều kiện test"]
    D -->|Có| E["Thay một biến, gửi trong quota"]
    E --> F["Đọc status + headers + body + state"]
    F --> G{"Có đủ policy/identity/fixture proof?"}
    G -->|Không| H["INCONCLUSIVE / NEEDS_VERIFICATION"]
    G -->|Có| I["Reviewer phân loại TP hoặc FP"]
    I --> J["Redact evidence, cleanup, regression plan"]
~~~

### 30.3. Mẫu ghi kết quả rất ngắn

~~~text
Lab: approved orders staging
Request: GET /lab/orders/A1
Baseline: A reads A1 -> business PASS
Control: B reads B1 -> business PASS
Variant: B reads A1 -> observed private A1 fields
Context: B token valid, correct tenant/role, same build
Other causes: sharing policy and shared cache reviewed
Disposition: confirmed only with owner/reviewer agreement
Safety: quota respected; no state-changing operations
Evidence: request/response redacted; synthetic data only
Next: enforce per-object authorization + CI regression A/B
~~~

### 30.4. Kết luận

**Burp Suite Repeater** giúp người kiểm thử DAST **xác minh request và response theo một phép thử có thể kiểm soát**: thu đúng request trong Proxy, gửi lại baseline, thay một yếu tố có mục đích, so kết quả với **policy và dữ liệu đối chứng**, rồi lưu bằng chứng đầy đủ nhưng không tiết lộ token hoặc dữ liệu người dùng.

Repeater **không tự khẳng định lỗ hổng** từ một HTTP 200, 403 hay 500. Một kết luận đúng cần phân biệt **session đã hết hạn, lỗi CSRF, WAF, cache, business authorization, input validation và hành vi protocol**. Đặc biệt, các ca BOLA/IDOR phải dùng **actor–object–tenant fixtures**, có positive control chứng minh phiên hợp lệ và negative control phản ánh quyền đã định nghĩa.

Trong module **DEVSECOPS_SAST_DAST**, Repeater bổ sung **runtime evidence** cho Semgrep và CodeQL ở lớp SAST; OWASP ZAP cùng integration/API tests có thể kiểm thử định kỳ trên staging được cấp quyền. Việc đưa phát hiện đã xác minh thành **regression test trong CI/CD**, giữ scan-health gates riêng và xử lý cảnh báo sai minh bạch giúp giảm nguy cơ lỗ hổng tái xuất hiện. **Giới hạn phạm vi, request budget, stop conditions và cleanup** là một phần không thể tách rời của một phép xác minh an toàn và đáng tin.
