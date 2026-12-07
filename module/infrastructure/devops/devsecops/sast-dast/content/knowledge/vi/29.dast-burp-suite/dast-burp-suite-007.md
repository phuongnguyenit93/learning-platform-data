# Đọc và kiểm chứng phát hiện tự động bằng ngữ cảnh thực tế

Một báo cáo từ **Burp Scanner** cho biết một tham số URL có dấu hiệu phản chiếu đầu vào và gắn mức độ rủi ro. Có phải ứng dụng đã có XSS? Chưa chắc. Có thể giá trị chỉ được hiển thị bằng **text đã escape**; có thể kết quả đến từ trang đăng nhập do session của scanner hết hạn; hoặc có thể ứng dụng thật sự đưa đầu vào vào HTML sink không an toàn. Cùng một thông báo tự động, ba trường hợp đòi hỏi ba quyết định khác nhau.

Một tình huống khác: Burp báo “SQL injection” dựa trên phản hồi khác biệt hoặc độ trễ. Người review cần kiểm tra response có ổn định không, server có đang bị giới hạn lưu lượng hay không, query có nhận giá trị qua prepared statement không, và phép đo có lặp được trên dữ liệu giả. **Nhìn vào severity hoặc confidence rồi tự động kết luận exploitable là chưa đủ.**

Bài **“Đọc và kiểm chứng phát hiện tự động bằng ngữ cảnh thực tế”** thuộc chương **DAST với Burp Suite** của module **DEVSECOPS_SAST_DAST**. Đây là bài thực hành tư duy triage: đọc findings từ Burp, đối chiếu chứng cứ HTTP, xác minh trong phạm vi được phép và liên hệ với **SAST Semgrep/CodeQL** cùng **OWASP ZAP** để tìm nguyên nhân, xử lý cảnh báo sai và thiết kế quality gates CI/CD có thể tin cậy.

**Sau bài học, bạn có thể:**

1. Phân biệt tín hiệu **scanner báo** với lỗ hổng **đã xác minh** và rủi ro thực tế đối với một tài sản.
2. Đọc **issue type, severity, confidence, Advisory, Request/Response, Path to issue, audit activity** trên các giao diện Burp tương ứng.
3. Tìm **đúng scan, deployment, origin, actor, input parameter và business state** trước khi tái hiện.
4. Dùng Burp Proxy/HTTP history, Repeater và các phép so sánh response **một cách an toàn**, không phát tán session tokens.
5. Thiết kế **positive control, negative control và failure control** để phân biệt lỗi thật, false positive và phép quét thiếu coverage.
6. Xác minh các tình huống **XSS/HTML injection, SQLi nghi vấn, cookie/session, CORS, CSRF, redirect, SSRF, TLS, thông tin tiết lộ và authorization/BOLA**.
7. Phân loại **Confirmed, Needs verification, False positive, Accepted risk, Fixed candidate, Fixed verified** với bằng chứng.
8. Tối ưu scope, auth, crawling, audit insertion points, retry và scan settings mà không làm mất chỗ cần kiểm.
9. Chuẩn hóa findings, tránh issue trùng, bảo vệ raw evidence và phản ánh scan health trong CI/CD.
10. Thực hành một case study Spring Boot + React/REST API có nhiều tài khoản/tenant bằng **dữ liệu giả**.

> **Điều kiện an toàn:** Chỉ xem, gửi lại hoặc thay đổi request trên hệ thống, tài khoản, dữ liệu và thời gian kiểm thử đã được ủy quyền. Các ví dụ sử dụng `app.example.test`, `orders-api` và tài khoản giả. Chạy Burp Scanner hay Repeater vẫn **gửi request thật**; với `POST`, `PATCH`, `DELETE`, payment, email, approval hoặc webhook, phải có staging cô lập và kế hoạch reset. Không dùng các phép thử phá hoại, không suy đoán ID người dùng thật, không lấy dữ liệu nhạy cảm và không gửi Burp raw project/HTTP logs tới nơi rộng quyền.

## 1. Bản chất của automated finding trong Burp Scanner

Burp Scanner phân tích bề mặt HTTP ứng dụng **đang chạy**. Tùy loại kiểm tra, nó có thể quan sát passive traffic, thu thập và gửi active audit requests tại các vị trí chèn dữ liệu (**insertion points**), rồi suy luận về vấn đề dựa trên phản hồi, hành vi browser, time differences hoặc các kỹ thuật tương ứng.

```mermaid
flowchart LR
    A["Staging deployment + scope"] --> B["Crawler / supplied requests"]
    B --> C["HTTP requests + insertion points"]
    C --> D["Scanner checks / observations"]
    D --> E["Automated issue candidate"]
    E --> F["Human review: context + controls"]
    F --> G{"Evidence sufficient?"}
    G -->|Có lỗi| H["Confirmed → fix"]
    G -->|An toàn| I["False positive / not applicable"]
    G -->|Chưa| J["Needs verification + test"]
    H --> K["Regression + rescan"]
    I --> L["Record rationale + recheck trigger"]
    J --> F
```

**Burp Scanner không hiểu đầy đủ mọi business invariant.** Nó có thể cho thấy tham số `orderId` bị sửa và server phản hồi khác thường, nhưng việc xác định **buyer B có được phép đọc đơn hàng của buyer A hay không** phụ thuộc dữ liệu fixture, roles, tenant rules và trạng thái nghiệp vụ do nhóm cung cấp.

### Bốn loại chứng cứ cần phân biệt

| Nguồn | Chứng minh được gì | Chưa chứng minh được gì |
|---|---|---|
| Issue type + Advisory | Scanner nhận diện mẫu rủi ro và hướng dẫn chung | Lỗ hổng thực sự xảy ra trong sản phẩm hiện tại |
| HTTP request/response | Server phản ứng ra sao với thông điệp nhất định | Đúng identity/state, hậu quả hay root cause |
| Browser/runtime reproduction | UI/DOM/session behavior trong điều kiện test | Mọi role/route khác cũng có lỗi hoặc cũng an toàn |
| Source/config review | SAST và developer chỉ ra nơi input được xử lý | Mọi exploit path đều reachable trên deployment |

Một kết luận đáng tin thường phối hợp **ít nhất hai nguồn** khi có dữ kiện chưa rõ, đặc biệt với issue có tác động cao.

## 2. Burp Suite Professional và Burp Suite DAST: đừng nhầm giao diện

**Burp Suite Professional** là bộ công cụ desktop cho kiểm thử và triage tương tác; **Burp Suite DAST** là sản phẩm phục vụ vận hành quét ứng dụng theo quy mô và có workflows quản lý kết quả. **Burp Scanner** là công nghệ phân tích đứng sau những chế độ quét phù hợp. Các tính năng/giấy phép, trạng thái, tên tab và cách export phụ thuộc **edition/phiên bản**.

| Mục đích | Desktop Professional (tùy phiên bản) | Burp Suite DAST (tùy triển khai) |
|---|---|---|
| Xem vấn đề phát hiện | Dashboard, Scanner Issues, audit result details | Scans → Issues, site/folder/global issues |
| Chi tiết issue | Advisory, Request, Response, Path to issue nếu có | Advisory, issue details, request evidence, timeline theo chế độ xem |
| Thay đổi/so sánh request | **Repeater**, Proxy HTTP history, Comparer | Dùng desktop/đường tích hợp khi cần replay thủ công |
| Quản trị finding | Thêm comment, thay severity/confidence hoặc xử lý issue theo khả năng UI | Status như False positive, Accepted risk, Verified risk, Fixed (unconfirmed) tùy instance |
| Kiểm tra tiến độ scan | Crawl/audit tasks, issues, errors, insertion points | Scan Dashboard, Discovered URLs, statistics, issue history |
| CI/CD/reporting | Phụ thuộc tích hợp được duyệt | Scan/report/API/issue management theo khả năng triển khai |

**Lưu ý:** Một issue được mở từ **bản snapshot của một lượt scan** có thể không hiển thị cùng timeline như issue record ở cấp site/global. Khi cần audit trạng thái, mở đúng vị trí quản lý issue của Burp Suite DAST.

### Quy tắc thực hành

Trong bài, nếu một tab hoặc nút không có ở phiên bản của nhóm, dùng mục đích tương ứng **“xem advisory → evidence request/response → replay có kiểm soát → ghi kết luận”**, không bịa tên nút hoặc tự cài extension ngoài quyền.

## 3. Severity, confidence và risk thực tế là ba đại lượng khác nhau

Burp Scanner có thể gắn **severity** như High/Medium/Low/Information và **confidence** như Certain/Firm/Tentative tùy issue và sản phẩm. Đây là **thông tin để ưu tiên điều tra**, không phải bản án cuối.

| Đại lượng | Trả lời câu hỏi | Sai lầm phổ biến |
|---|---|---|
| **Severity của scanner** | Nếu issue đúng trong mô hình của rule, hậu quả điển hình đáng kể đến đâu? | Coi severity là tác động đã chứng minh với sản phẩm |
| **Confidence của scanner** | Scanner tự tin đến đâu về suy luận từ tín hiệu thu được? | Coi Certain = mọi bước khai thác đã được tái hiện thực |
| **Likelihood thực tế** | Attacker có thể đến source/sink trong điều kiện deploy, role, rate limits không? | Bỏ qua network/role restrictions hoặc dựa vào “nội bộ” như miễn trừ |
| **Impact thực tế** | Dữ liệu/quyền/đối tượng nào bị ảnh hưởng? | Gán critical chỉ vì tên rule, không xác định tài sản |
| **Triage confidence** | Reviewer có bằng chứng nào để xác nhận quyết định? | Gộp scanner confidence và human verification thành một |

### Ba mức confidence dùng để điều phối review

- **Certain:** dấu hiệu mạnh theo kiểm tra của Burp; vẫn xác nhận đúng scope/artifact và tác động.
- **Firm:** có bằng chứng khá rõ nhưng có thể cần đối chiếu ngữ cảnh/controls.
- **Tentative:** tín hiệu chưa chắc; cần kiểm tra thêm, đặc biệt với phản hồi không ổn định hoặc kỹ thuật blind.

**Không “hạ” confidence chỉ để một CI gate xanh.** Khi có false positive, ghi điều kiện và bằng chứng, đồng thời phân biệt tool rating gốc với triage decision.

### Ma trận ưu tiên đơn giản

| Scanner severity | Confidence | Bước tiếp theo |
|---|---|---|
| High + Certain | High | Triage ngay: scan health, impact, root cause, fix |
| High + Tentative | High | Kiểm chứng nhanh, không tự xác nhận hoặc tự bác bỏ |
| Low + Certain | Low | Xem data class/asset; ghi backlog theo policy |
| Information | N/A/tùy rule | Có thể hữu ích cho discovery; không mặc nhiên vulnerability |

**Severity cuối cùng** có thể khác scanner severity vì business context, exposure và controls. Quyết định thay đổi severity cần người có quyền, audit trail và căn cứ.

## 4. Đọc một issue từ trên xuống, không nhảy ngay đến “Remediation”

Một lượt triage có cấu trúc nên đọc:

1. **Scan metadata:** scan ID, start/end time, site/origin, branch/deploy digest, profile.
2. **Issue identity:** issue type, rule/plugin check, URL và input parameter/insertion point.
3. **Scanner assessment:** severity, confidence, category/CWE nếu có, issue description.
4. **Advisory:** vì sao phát hiện là đáng chú ý, điều kiện, hướng sửa chung và các vấn đề đã biết.
5. **Request evidence:** method, path, headers, body, host, authentication, parameter được đánh dấu.
6. **Response evidence:** status, location, reflection, headers, body, differences, timing khi được cung cấp.
7. **Path to issue / audit sequence:** các bước scanner đã làm, điều kiện trước đó nếu có.
8. **Scan health:** request có được gửi đúng nơi không? có timeout, WAF block, login redirect?
9. **Context:** code path, actor, tenant, feature flag, trust boundary, data class.
10. **Controls:** validation, encoding, parameter binding, authZ, CSRF, network policy.
11. **Safe verification:** positive/negative/failure controls với fixture được cấp quyền.
12. **Decision:** confirmed, FP, needs verification, root cause, owner và regression.

### Nhìn thấy request là khởi điểm, không phải kết luận

Một HTTP request có vẻ hợp lý nhưng response là trang `/login` hoặc generic error do deployment chưa sẵn sàng có thể khiến scanner đo hành vi **không phải endpoint mục tiêu**. Ngược lại, một HTTP `200` không đảm bảo server đã chặn dữ liệu trái quyền, vì response body có thể chứa trường nhạy cảm.

### Tab và bằng chứng có thể không tồn tại

Một số issues không có request được đánh dấu hoặc không có path-to-issue phức tạp. Đó có thể là phát hiện passive (ví dụ header) hoặc khác biệt trong cách rule ghi evidence. Reviewer cần ghi **“evidence not provided / requires separate test”** thay vì tự dựng một đường đi không tồn tại.

## 5. Những thông tin môi trường phải kiểm tra trước khi xác minh

Nhiều false positives và false negatives xuất phát từ **môi trường quét**, không phải rule logic.

### Mẫu kiểm kê một lần scan

```yaml
# Manifest tổ chức, không phải Burp configuration.
scan_id: BURP-REVIEW-007
service: orders-api
source_commit: "approved-source-sha"
deployment_digest: "approved-staging-image"
target_origin: "https://app.example.test"
environment: "isolated-staging"
scan_product: "Burp Suite Professional or Burp Suite DAST"
scanner_version: "record-installed-version"
scan_profile_ref: "approved-scan-config"
scope:
  allowed_paths: ["/api/catalog", "/api/orders", "/account/settings"]
  forbidden_paths: ["/payments/charge", "/admin/delete", "/logout"]
identities:
  - anonymous
  - buyer-A
  - buyer-B
auth_health: NEEDS_VERIFICATION
crawl_health: NEEDS_VERIFICATION
audit_health: NEEDS_VERIFICATION
report_integrity: NEEDS_VERIFICATION
active_testing_authorized: false
evidence_storage: restricted
```

**Các dữ liệu trên là minh họa.** Không tự đổi `active_testing_authorized` thành true. Địa chỉ `app.example.test` không phải đích để quét từ bài viết.

### Checklist scan context

- Target có đúng scheme/host/port và origin không?
- Application có trỏ staging sang production DB hoặc external services không?
- Scan chạy trước hay sau khi app deploy hoàn tất?
- Profile giới hạn crawl/audit có loại mất route/parameter quan trọng không?
- Có dùng API definition đúng version không? `servers` có trỏ nhầm host?
- Có test user, login workflow, session renewal và request ALLOW hợp lệ?
- Có request quota/throttling được phê duyệt?
- Có proxy/CDN/WAF biến đổi response làm sai suy luận?
- Scanner đã thực audit insertion point hay bỏ qua vì limits/filters?
- Raw reports có chứa secrets và ai được quyền đọc?

**Nếu scan health FAIL, không được dùng kết quả “không thấy issue” để kết luận code an toàn.** Có thể giữ issue đã phát hiện để điều tra, nhưng không khẳng định lần quét đã đạt phạm vi.

## 6. Tái hiện phải có đối chứng: base, control và probe

Một issue tự động nên được thử dưới **điều kiện được phép**, thường bằng ba nhóm request.

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| **Base/ALLOW** | Chứng minh endpoint thực hoạt động và test actor có quyền | Buyer-A đọc đơn của A |
| **Negative control** | Chứng minh điều không hợp lệ bị chặn/escape | Buyer-B không được đọc đơn A; marker render text |
| **Probe an toàn** | Kiểm tra một giả thuyết nhỏ về input/context | Marker vô hại trong search field |
| **Failure control** | Đảm bảo môi trường lỗi không bị hiểu là “DENY an toàn” | Token hết hạn → `AUTH_FAILURE` |
| **Regression** | Chứng minh bản sửa trên artifact mới | Same test ID khi query đã parameterized |

### Tránh thiên lệch “chỉ thử ca báo lỗi”

Nếu reviewer chỉ lấy request của scanner và thấy một sự khác biệt, rất khó biết nó do lỗ hổng hay do app phản hồi khác nhau tự nhiên. **Request đối chứng** cho phép loại trừ các yếu tố như cache, CSRF token rotation, rate limits, random IDs, lỗi mạng và dữ liệu chưa seed.

### Một ví dụ nguyên tắc

Giả sử Burp báo header `Access-Control-Allow-Origin` quá rộng ở endpoint có dữ liệu user. Reviewer phải có:

- Base: một request hợp lệ với origin được phép, đúng actor.
- Negative: origin không được phép, cùng endpoint và actor.
- Failure: mất session phải báo auth failure, không được “qua mặt” phép kiểm.
- Browser assertion: JavaScript từ origin không được phép có thật sự được cấp quyền đọc response theo browser CORS model không?
- Server-side authZ: dù CORS chặn đọc ở browser, server vẫn phải kiểm soát quyền.

Đừng rút kết luận chỉ từ một header của một request `OPTIONS`.

## 7. Repeater là công cụ đối chiếu, không phải giấy phép gửi request tùy ý

Trong **Burp Repeater**, reviewer có thể gửi một request từ Proxy/Issues sang Repeater, xem message và gửi lại với các thay đổi nhỏ. Đây là cách hữu ích để kiểm tra findings tự động, nhưng Repeater **gửi request thật**.

### Quy trình Repeater an toàn

1. Chọn request ở Burp issue hoặc HTTP history **trong scope**.
2. Ghi lại scan ID, testcase ID, expected behavior và request mục tiêu.
3. Kiểm tra `Host`, SNI, scheme, path, method **đúng staging**.
4. Loại/thay tất cả dữ liệu thật bằng synthetic fixture.
5. Kiểm tra session test còn hiệu lực trước khi gửi.
6. Chỉ thay **một yếu tố mỗi lần**, ví dụ giá trị marker trong trường text.
7. Gửi với tần suất thấp và giới hạn đã phê duyệt.
8. Đọc status/headers/body/redirect và side effects, không chỉ một từ khóa.
9. So với base control và negative control.
10. Ghi bằng chứng **đã giảm dữ liệu nhạy cảm**, không copy full bearer/cookie.
11. Nếu gặp error rate/`429`/`503`, dừng theo runbook.
12. Reset fixtures và khóa/đóng bằng chứng theo policy.

### Khi nào không dùng Repeater ngay?

- Request tạo thanh toán, gửi mail thật, đổi mật khẩu hoặc xóa tài khoản.
- Có URL đưa tới host ngoài scope.
- Request lấy từ production session có dữ liệu người dùng thật.
- Chưa rõ token là bearer secret hay có quyền quá rộng.
- Test cần oracle state trước/sau nhưng chưa có cách rollback.
- Một issue chỉ xảy ra trên WebSocket/protocol-specific flow chưa có phương án test an toàn.

**Không cần “khai thác cho bằng được” để xác minh mọi alert.** Đôi khi source/config review và regression test là đủ, an toàn hơn tái tạo một side effect.

## 8. So sánh request/response đúng cách: thay đổi một biến tại một thời điểm

Hai response khác nhau không tự chứng minh có lỗ hổng. Những trường thay đổi bình thường gồm:

- `Date`, request ID, trace/span ID, request duration.
- `Set-Cookie` mới, CSRF token được xoay vòng.
- Items được sắp xếp ngẫu nhiên, phân trang hoặc timestamps.
- Load balancer chọn backend khác.
- Cache hit/miss, CDN headers hoặc rate-limiting counters.
- Frontend error code thay theo locale/feature flag.
- WAF challenge hoặc maintenance page.
- Dữ liệu fixture bị thay đổi bởi request trước.

### Mô hình đối chiếu

```text
Baseline A: login/session hợp lệ, input = "BLUE_MARKER_001"
Control  B: cùng session, input = "BLUE_MARKER_002"
Repeat   A: cùng điều kiện và data snapshot, input = "BLUE_MARKER_001"

Ghi:
  deployment_digest: đã đối chiếu
  route/method: giống nhau
  HTTP status: quan sát
  content-type: quan sát
  parser context: HTML text / JSON / attribute / redirect ...
  normalized body: bỏ volatile fields theo contract
  side effects: không có ngoài fixture
  result: consistent / inconsistent / needs more evidence
```

Các chuỗi `BLUE_MARKER` là **marker vô hại** không gây thực thi. Khi cần so sánh bằng Burp Comparer hoặc diff script nội bộ, **phải hiểu những phần đã được normalize**; nếu lọc bỏ field chứng minh lỗ hổng thì phép so sánh mất giá trị.

### Cách ghi kết luận tốt

> “Trên cùng artifact và buyer-A fixture, ba request đối chứng trả cùng route/Content-Type, marker được phản chiếu dưới dạng text đã escape. Không quan sát DOM element ngoài contract. Cảnh báo HTML injection trên đường này chưa được xác nhận; cần xem thêm consumer dùng raw HTML nếu có.”

Không kết luận “không có XSS ở toàn ứng dụng”, vì phép thử chỉ bao phủ một context.

## 9. Phân loại kết quả sau triage

Các trạng thái nội bộ dưới đây giúp nhóm tránh nhầm **status scanner** với **decision bảo mật**.

| Trạng thái chuẩn hóa | Khi nào dùng | Hành động tiếp |
|---|---|---|
| `DETECTED_UNVERIFIED` | Burp tạo issue mới | Gán reviewer/test |
| `NEEDS_VERIFICATION` | Evidence thiếu hoặc không nhất quán | Có owner, hạn và câu hỏi cần làm rõ |
| `CONFIRMED` | Có bằng chứng vi phạm invariant | Ưu tiên và sửa |
| `FALSE_POSITIVE` | Detector không đúng trong context đã chứng minh | Ghi lý do, scope, review trigger |
| `EXPECTED_BEHAVIOR` | Behavior đúng contract nhưng scanner nêu rủi ro chung | Ghi controls và contract |
| `NOT_APPLICABLE` | Rule không áp dụng loại tài sản/phần mềm hiện tại | Ghi phạm vi, không dùng che true issue |
| `MITIGATED` | Rủi ro được giảm nhờ kiểm soát bù | Theo dõi root cause còn không |
| `ACCEPTED_RISK` | Rủi ro thật được người có quyền chấp thuận có hạn | Scope, expiry, compensating controls |
| `FIX_CANDIDATE` | Patch có nhưng chưa test đủ | Run regression/scan đúng artifact |
| `FIXED_VERIFIED` | Fix được chứng minh trên artifact mới | Đóng theo policy, theo dõi regression |
| `SCAN_INCOMPLETE` | Auth/crawl/audit/coverage không đủ | Sửa scan setup, không xem là TN |

**Không đồng nhất nhãn này với menu của mọi phiên bản Burp.** Trong Burp Suite DAST, những status như **False positive, Accepted risk, Verified risk, Fixed (unconfirmed)** có ý nghĩa/workflow riêng; mapping sang canonical finding state phải được định nghĩa và kiểm tra.

### Vì sao “Fixed (unconfirmed)” không phải “Fixed verified”?

Một developer có thể báo đã sửa, nhưng scanner chưa quét lại hoặc regression chưa chạy. Quy trình tin cậy chỉ chuyển sang **FIXED_VERIFIED** khi xác nhận cả **nguyên nhân đã sửa** và **điều kiện tái hiện đã được thử trên artifact đúng**.

## 10. Burp Suite DAST: status và phạm vi áp dụng quyết định

Trong giao diện Burp Suite DAST có thể cho phép reviewer chọn **False positive, Accepted risk, Verified risk, Fixed (unconfirmed)** hoặc quay về trạng thái scanner, kèm **note/timeline**. Một số lựa chọn có thể áp dụng cho **một issue**, **cùng loại issue ở URL**, hoặc **cùng loại trên cả site**.

### Không áp trạng thái quá rộng

| Phạm vi đánh dấu | Ưu điểm | Nguy cơ |
|---|---|---|
| Một occurrence | Chính xác theo evidence đã xem | Cần review thêm các occurrence khác |
| Cùng issue type tại một URL | Có thể giảm duplicate nếu chung root cause | Các parameter/role khác có thể không an toàn |
| Cùng issue type toàn site | Giảm backlog nhanh | Có thể che lỗ hổng thật ở endpoint khác, nhất là tương lai |

**Ví dụ:** Một cookie thiếu `HttpOnly` nhưng chỉ là UI preference cookie ở `/public/catalog` không là căn cứ để đánh dấu **mọi cookie issue trên site** là False positive. Trang `/account` có thể dùng session cookie nhạy cảm với cùng loại alert.

### Rủi ro CI/CD

Một số cấu hình Burp Suite DAST có thể **không tính false positives và accepted risks vào điều kiện fail pipeline**. Do đó phạm vi suppress/accepted risk quá rộng không chỉ làm dashboard giảm số cảnh báo, mà còn **có thể làm thay đổi release gate**. Mọi quyết định phải có người duyệt, scope, lý do và expiry tương ứng.

### Mẫu ghi quyết định

```yaml
review:
  issue_ref: BURP-ISSUE-SEC-017
  site: orders-staging
  occurrence_scope: "one issue at GET /api/catalog"
  scanner_severity: Medium
  scanner_confidence: Tentative
  decision: FALSE_POSITIVE
  justification: "Public data; expected header behavior verified"
  evidence_ref: "restricted-test-BURP-SEC-017"
  reviewer: "authorized-reviewer"
  reviewed_artifact: "approved-image-digest"
  date: "YYYY-MM-DD"
  recheck_on: "session or routing contract changes"
```

**Dữ liệu giả.** Không coi hồ sơ này là đã được review thực khi `evidence_ref` chưa trỏ tới phép kiểm có thật.

## 11. Case A — Phản chiếu input, HTML injection và XSS

Một Burp issue liên quan reflected input hoặc potential XSS phải được đọc theo **đúng response context**.

### Ví dụ cùng input, hai output khác nhau

```html
<!-- Backend/SSR: context HTML text, nên encode text. -->
<p th:text="${searchTerm}">Search result</p>

<!-- LAB ONLY: raw HTML output cần kiểm soát rõ. -->
<div th:utext="${searchTerm}"></div>
```

Ở Spring/Thymeleaf, `th:text` dùng để render text với escaping; `th:utext` có thể tạo raw HTML. Nếu `searchTerm` do người dùng điều khiển, raw HTML sink cần đánh giá nghiêm túc.

### Marker vô hại

```text
<em data-security-probe="burp-case-a">TEST_ONLY</em>
```

Nếu trường input chỉ được hiển thị như text, expected:

- Marker xuất hiện dưới dạng chữ, không sinh element `em[data-security-probe="burp-case-a"]`.
- Browser ở đúng route và đã đăng nhập nếu route protected.
- Không có side effect.
- Response `Content-Type`/DOM context phù hợp contract.
- Cảnh báo không được suy từ trang lỗi/login thay vì trang cần kiểm.

Nếu DOM tạo element `em` trái contract, đã có bằng chứng về **HTML injection trong text-only sink**, nhưng marker này **không chứng minh JavaScript execution**. Để kết luận XSS cần kiểm soát context và các bằng chứng bổ sung theo chương trình kiểm thử được phép.

### Điểm cần xem khi Burp có browser/DOM evidence

- Dữ liệu từ URL, JSON response hoặc DOM source nào?
- Nơi nhận dữ liệu: `textContent`, `innerHTML`, template raw output, attribute hay JavaScript string?
- Có sanitizer rich HTML đúng ngữ cảnh không?
- CSP có giảm tác động không? CSP **không thay fix root cause**.
- Có context khác như modal, error toast, locale/role-specific view?
- Source có phải trusted constant được server kiểm soát hoàn toàn không?

### Khi chuyển sang Semgrep/CodeQL

Nếu Burp chứng minh input tạo HTML không mong muốn, dùng Semgrep ruleset/CodeQL dataflow để lần source → sink và nhận diện vị trí sửa. Nếu SAST không báo, kiểm tra wrapper/parser/ruleset; **SAST im lặng không bác bỏ một runtime behavior đã xác minh**.

## 12. Case B — SQL injection được báo bằng phản hồi khác biệt

Burp có thể nhận diện nghi vấn SQL injection qua error messages, boolean/differential response, time-based behavior hoặc các tín hiệu khác tùy scan check. Không phải tín hiệu nào cũng có mức tin cậy giống nhau.

### Tình huống giả

API tìm kiếm đơn hàng trong staging:

```http
GET /api/orders/search?q=BLUE_MARKER_001 HTTP/1.1
Host: app.example.test
Accept: application/json
Cookie: SESSION=REDACTED_TEST_ONLY
```

Đây là **request minh họa**, không chứa payload khai thác. Nếu Burp báo SQLi tại `q`, cần hỏi:

1. Request có đến đúng handler `search` hay bị proxy/WAF redirect?
2. Những response khác biệt là body thật của API hay trang lỗi chung?
3. Có tình trạng `429`/`503`/load spike làm sai các phép đo?
4. Các request đối chứng có cùng session/tenant/fixture không?
5. Dữ liệu input có đi vào SQL syntax hay được bind thành parameter?
6. Có database backend/ORM mà Burp rule assumptions phù hợp không?
7. Có code path khác nhau theo filter/feature flag không?
8. Có bằng chứng lặp lại mà không tạo side effects không?

### Đối chiếu source (chỉ dành cho lab)

```java
// LAB ONLY - nguy cơ nếu request input nối trực tiếp vào SQL.
String sql =
    "SELECT id FROM orders WHERE name = '" + userInput + "'";
return jdbcTemplate.queryForList(sql);
```

```java
// Giá trị từ user được bind, không trở thành cú pháp SQL.
return jdbcTemplate.queryForList(
    "SELECT id FROM orders WHERE name = ?",
    userInput
);
```

Khi có **raw SQL concatenation**, reviewer đã có cơ sở tìm nguyên nhân trong source, không cần cố gửi payload phá hoại để chứng minh tác động trên production. Với prepared statement, cần đọc đúng overload và việc parameter binding được thực hiện thật, không chỉ tên hàm.

### Trạng thái kết luận

- **Confirmed:** evidence từ scanner + source/runtime context cho thấy input thay đổi SQL syntax không được phép.
- **Needs verification:** Burp dựa trên sự khác biệt chưa được lặp lại hoặc có nhiễu môi trường.
- **False positive:** query được bind an toàn và phản hồi khác do lý do đã chứng minh.
- **Scan incomplete:** handler không reachable, all-401, backend không ổn định.
- **Fixed verified:** chuyển sang parameter binding, unit/integration tests và scan trên artifact mới đều phù hợp.

## 13. Case C — Blind/time-based findings: tránh kết luận từ một độ trễ

Một số phát hiện chỉ dựa trên tín hiệu **blind**, ví dụ server chậm hơn khi một kiểm tra nào đó xảy ra. Đây là loại finding cần **kiểm soát nhiễu và sai số** đặc biệt kỹ.

### Các nguyên nhân gây thời gian khác nhau mà không phải lỗ hổng

- Cold start hoặc Java JIT warmup.
- Database query cache hit/miss, connection pool cạn.
- Autoscaler điều chỉnh replicas, GC pauses.
- WAF challenge hoặc network congestion.
- Upstream service timeout.
- Rate limits/anti-automation.
- Tác vụ bất đồng bộ khác nhau theo fixture.
- Kết quả lần sau phụ thuộc request lần trước.

### Cách đánh giá an toàn

1. Xác nhận đúng artifact, route, role/session.
2. Xem raw timing evidence và scan audit retries (nếu có) trong report restricted.
3. Ghi điều kiện tải của staging/test window.
4. Có request đối chứng không gây hành vi nguy hiểm.
5. Quan sát sự ổn định qua nhiều lần **trong rate budget được duyệt**.
6. Kiểm tra `429`/timeouts, WAF và backend traces đã giảm dữ liệu.
7. Xem source/sink bằng Semgrep/CodeQL khi phù hợp.
8. Nếu không đủ bằng chứng, để `NEEDS_VERIFICATION` thay vì cố tạo payload sâu hơn.

### Không dùng “làm scan nhiều hơn” như một giải pháp mặc định

Burp có các tùy chọn **audit accuracy** điều chỉnh mức độ lặp phép thử; tăng số lần có thể giúp giảm false positives nhưng cũng tăng tải, mất thời gian hoặc làm hành vi ứng dụng thay đổi. Phải cân bằng **FP/FN, request budget và chính sách môi trường**. Một phép đo delay đẹp không được bù cho việc session đã hết hạn hoặc backend trả trang lỗi.

## 14. Case D — Authentication, session và BOLA/IDOR

Một scanner generic thường không biết object nào thuộc user nào. Kiểm chứng quyền truy cập yêu cầu **actor, object, operation, state** cụ thể.

### Fixture minh họa

```text
tenant: TEST_T1
buyer-A: owns order-test-A
buyer-B: owns order-test-B
support-S: read-only support role

Operations:
  GET /api/orders/{id}
  PATCH /api/orders/{id}/note
  POST /api/orders/{id}/submit

ALLOW control:
  A reads A -> expected 200 with synthetic A record
  B reads B -> expected 200 with synthetic B record

DENY control:
  B reads A -> expected 403/404 per contract
  B changes A -> expected no data change / no side effect

Failure control:
  B session expired -> 401 AUTH_FAILURE, NOT evidence of safe BOLA
```

**Không đoán ID người dùng thật**. Dùng đối tượng và tài khoản do test fixture tạo, trên staging đã được cấp phép. Chỉ kiểm thử mutating operations khi có cơ chế rollback.

### Mấu chốt khi đọc issue liên quan access control

- Có đủ request từ **hai user độc lập** không?
- Session token/cookie có bị trộn giữa Repeater tabs không?
- `403` do authorization hay do CSRF/authentication failure?
- `404` do object không tồn tại hay do resource hiding policy?
- Response `200` có trả dữ liệu A hay chỉ metadata công khai?
- Request đã thay state trước khi trả deny?
- Có policy “support role xem tất cả tenant” được mô tả rõ?
- Đã kiểm tra own-object ALLOW trong cùng run?
- Có service mesh/gateway check trước backend và có bypass path không?
- Nếu Burp không phát hiện vấn đề, có API regression test cho role matrix không?

Một request đơn lẻ `GET /api/orders/123` không chứng minh BOLA dù `123` giống ID của người khác; phải có **ownership oracle đã biết**. Không xem scanner “0 access-control alerts” là xác nhận mọi đối tượng có phân quyền đúng.

## 15. Case E — CSRF: có token không đồng nghĩa control hoạt động

Một issue **cross-site request forgery (CSRF)** liên quan request gây thay đổi trạng thái cần phân biệt **browser tự gửi credentials** với các cơ chế xác thực khác.

### Khi nào cần xem CSRF?

- Endpoint thực hiện `POST`, `PATCH`, `PUT`, `DELETE` hoặc hành động mutation qua method khác.
- Browser có thể tự gửi cookie/session authentication.
- App có cơ chế cho phép thao tác theo state của user đang đăng nhập.
- Có hoặc không có CSRF token, same-site policy, origin/referer checks.
- Cross-origin request có thể tới endpoint trong bối cảnh browser không?
- Operation có là trạng thái nhạy cảm như đổi email, gửi đơn, chuyển tiền?

### Trường hợp an toàn khác nhau

| Thiết kế | Điều cần kiểm chứng |
|---|---|
| Cookie session + form mutation | CSRF token/Origin checks và SameSite theo threat model |
| API dùng bearer trong header do JS gửi chủ động | Cách lấy/giữ token và CORS/XSS; không mặc nhiên giống cookie session |
| Public read-only GET | Endpoint thực sự không đổi trạng thái |
| “GET” tạo đơn do thiết kế sai | Side effect, browser navigation và CSRF risk |
| Form có hidden token | Token gắn session, kiểm tra server-side, không chỉ có field trong HTML |

### Phương pháp xác minh không phá dữ liệu

Dùng **staging có fixture** và API operation được phép. Ghi baseline ALLOW request hợp lệ; đối chứng request **thiếu/không hợp lệ thành phần bảo vệ** trong chính sách test, sau đó kiểm tra **trạng thái trước–sau** của fixture. Một response `403` có thể là CSRF, auth/session failure hoặc lỗi validation; phân biệt bằng session health và server evidence.

**Không dùng một alert CSRF là căn cứ tự động kết luận “mọi form không bảo vệ”.** Có thể framework kiểm tra origin, SameSite hoặc có một token khác trong header; ngược lại, có hidden input nhưng server không kiểm tra thì control vẫn sai.

## 16. Case F — CORS: header phải được diễn giải trong browser và auth context

Burp có thể phát hiện phản hồi CORS bất thường như **reflected origin** hoặc một tổ hợp header có vẻ cho phép origin ngoài chính sách. Muốn kết luận cần biết dữ liệu và credentials được bảo vệ gì.

### Những câu hỏi bắt buộc

1. `Access-Control-Allow-Origin` là dấu `*`, origin cụ thể hay phản chiếu từ `Origin`?
2. `Access-Control-Allow-Credentials` có cho phép credentials không?
3. Server có xác thực/ủy quyền trước khi trả dữ liệu nhạy cảm không?
4. Request là simple cross-origin, preflight hay opaque/browser-limited context?
5. Response dữ liệu công khai hay chứa PII/session-specific fields?
6. Có `Vary: Origin` và cache/CDN tương tác ra sao?
7. Origin được allowlist theo scheme/host/port đúng không?
8. Browser có thật sự cấp phép **JS ở origin ngoài policy đọc response** không?
9. API có behavior khác giữa local/staging/prod không?
10. CORS được dùng nhầm như phương thức authorization server-side không?

### Một cấu hình cần review

```java
// LAB ONLY: chỉ minh họa điểm cần review theo data exposure.
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOriginPatterns(List.of("*"));
cors.setAllowCredentials(true);
```

Tổ hợp pattern rộng với credentials **có thể gây rủi ro**, nhưng kết luận phụ thuộc framework thực, response headers, origin, cookie policy và dữ liệu trả về. Không diễn giải `setAllowedOrigins("*")` và `setAllowedOriginPatterns("*")` là hai API có semantics hoàn toàn giống nhau trong mọi Spring version.

### Đối chứng an toàn

| Test | Origin | Actor | Expected |
|---|---|---|---|
| `CORS-A` | Frontend origin được duyệt | Buyer-A | CORS headers hợp lệ và data theo authZ |
| `CORS-B` | Origin ngoài allowlist | Buyer-A | Browser không được đọc private response |
| `CORS-C` | Origin được phép | Buyer-B truy cập order A | Deny theo authZ |
| `CORS-F` | Invalid session | Buyer-A alias | `AUTH_FAILURE`, không là kiểm chứng CORS |

**CORS không chặn mọi HTTP client gửi request**. Đừng dùng một request Repeater/curl đọc được response để tuyên bố browser cross-origin exfiltration đã xảy ra. Browser test trong lab hoặc phân tích headers theo tiêu chuẩn là cần thiết.

## 17. Case G — Cookie flags và session handling

Burp Scanner có thể báo cookie thiếu `Secure`, `HttpOnly`, `SameSite` hoặc cấu hình scope chưa phù hợp. **Không phải mọi cookie có cùng ý nghĩa.**

### Ba loại cookie

| Loại | Ví dụ mục đích | Điều cần đánh giá |
|---|---|---|
| **Session/auth cookie** | Duy trì đăng nhập, quyền user | `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path`, expiry |
| **CSRF-related cookie/token** | Hỗ trợ anti-CSRF design | Mô hình double-submit, JS-access nếu đúng design, integrity |
| **UI preference** | Ngôn ngữ/theme không nhạy cảm | Không tự coi thiếu `HttpOnly` là exploitable session leak |

### Triage từng bước

1. Xác nhận cookie thực sự thuộc ứng dụng và được gửi ở response nào.
2. Kiểm tra `Set-Cookie` khi **HTTPS**, proxy terminates TLS và host.
3. Xác định nó chứa session ID/bearer-like secret hay dữ liệu công khai.
4. Đối chiếu `Secure`, `HttpOnly`, `SameSite`, domain/path theo policy.
5. Kiểm tra cookie có được JavaScript đọc với mục đích hợp lệ không.
6. Kiểm tra session rotation khi login/logout và invalidation (nếu issue đề cập).
7. Kiểm tra log/report có lộ giá trị cookie không.
8. Dùng một canary/fixture, **không** in cookie thật vào ticket.
9. Kết luận theo data class và trust boundary.
10. Nếu đã lộ credential, theo incident response/rotation; sửa flag không thu hồi bản sao đã rò rỉ.

### Không đọc thiếu flag như “đã bị đánh cắp”

Thiếu `HttpOnly` tăng nguy cơ khi có XSS; nó **không chứng minh** XSS đã tồn tại. Thiếu `Secure` có ý nghĩa trong điều kiện vận chuyển và cookie scope; cần phân biệt staging HTTP giả với production HTTPS. **Severity thực tế** phải dựa trên cookie dùng để làm gì và kiến trúc bảo vệ.

## 18. Case H — Security headers, caching và information disclosure

Những alerts thường gặp khác gồm CSP, frame options, MIME sniffing, caching và thông tin phiên bản/framework.

### Bảng kiểm

| Tín hiệu | Bối cảnh có thể quan trọng | Khi cần cẩn trọng |
|---|---|---|
| Thiếu `Content-Security-Policy` | Trang render HTML/JS, có nguy cơ script injection | CSP không thay escaping và không phải mọi JSON API cần cùng policy |
| Thiếu `X-Content-Type-Options` | Browser xử lý sai MIME content | Xem response type và resource context |
| Thiếu anti-framing controls | Trang nhạy cảm dễ bị clickjacking | Kiểm tra `frame-ancestors` và hành vi browser |
| Cache headers không phù hợp | Response chứa PII/session data có thể bị cache ngoài ý định | Public static assets có chính sách cache khác |
| Server/version banner | Lộ stack/version | Không tự đồng nghĩa có CVE exploitable |
| Stack trace trong error | Tiết lộ file paths/internal details | Kiểm tra ai truy cập được, response có production stack không |
| Debug endpoint | Có thể phơi lộ config/secrets | Kiểm chứng authZ và deployment profile |
| Cookie flags | Session/auth protection | Data class cụ thể của cookie |

### Vì sao một missing header có thể tạo nhiều issues?

Một reverse proxy cấu hình thiếu CSP/anti-framing trên 80 pages có thể tạo hàng chục Burp occurrences nhưng **root cause chỉ ở proxy template**. Khi dedupe, cần giữ **affected routes** và những ngoại lệ thật, chứ không biến 80 lines thành 80 tickets hoặc lờ đi 79 đường bị ảnh hưởng.

### Triage thứ tự

1. Xác định header/status/content-type trên response **đúng route**.
2. Phân biệt response công khai, đã đăng nhập, error, redirect và static content.
3. Xác minh origin/proxy/gateway nơi phát sinh header.
4. Tìm security invariant phù hợp với loại content.
5. Kiểm tra controls khác và interaction (CSP + escaping; frame policy).
6. Đề xuất sửa ở layer **chung** nếu root cause dùng chung.
7. Test lại response đại diện nhiều role/routes sau fix.
8. Giữ canary/fixture chứ không xuất raw PII.

## 19. Case I — SSRF và bằng chứng ngoài băng (out-of-band)

Một ứng dụng có chức năng fetch remote image, import webhook hoặc kiểm tra URL có thể cho server gửi request tới một địa chỉ do client ảnh hưởng. Burp Scanner có thể phát hiện dấu hiệu tương tác server-side, và một số kỹ thuật dùng **out-of-band interactions**.

**Không thực hiện request tới metadata service, địa chỉ nội bộ nhạy cảm hoặc hệ thống bên thứ ba ngoài quyền** để “chứng minh SSRF”. Những đích đó có thể gây lộ credential hoặc tác động ngoài phạm vi.

### Bằng chứng hợp lệ trong lab

- Server nhận một URL test thuộc **domain kiểm thử được sở hữu/ủy quyền**.
- Egress chỉ tới host canary do nhóm quản lý và mạng staging cho phép.
- Log/telemetry cho thấy request có nguồn từ server component được test.
- Không gửi token/password/headers nhạy cảm tới canary.
- Có baseline **server-controlled allowlist URL** hoạt động đúng.
- Có negative control cho URL ngoài allowlist, expected reject.
- Có proof service **không truy cập internal/private IP ranges** theo policy.
- Có cơ chế ngăn redirects hoặc validate lại sau redirect theo thiết kế.

### Out-of-band evidence cần hiểu

Một callback tới endpoint test có thể cho thấy server hoặc một intermediary gửi request. Nó **chưa tự chứng minh** attacker có thể đọc response, gửi tới mọi IP hay khai thác metadata service. Phải kiểm tra nguồn request, scope, rate, data leakage và business impact.

### Kiểm soát sửa

- Server-side URL/scheme/host allowlist.
- DNS/IP address resolution và network restrictions đúng khi redirects xảy ra.
- Egress segmentation và deny private/metadata destinations.
- Không gửi credentials/header mặc định tới host ngoài quyền.
- Giới hạn redirects, response size, timeout và content types.
- Tách service fetcher khỏi private network nếu có thể.

**Đừng cố tái hiện blind SSRF bằng outbound host bất kỳ** khi chưa có sự cho phép của owner/network team. Nếu không có canary/evidence được phê duyệt, ghi `NEEDS_VERIFICATION`.

## 20. Case J — Open redirect và URL construction

Một issue **open redirect** cần phân biệt client-controlled redirect với navigation theo danh sách hợp lệ.

### URL đầu vào và output

```java
// LAB ONLY - raw redirect target từ query cần review.
@GetMapping("/continue")
String nextPage(@RequestParam String next) {
    return "redirect:" + next;
}
```

```java
// Lựa chọn route theo enum/allowlist do server định nghĩa.
String nextPageSafe(String target) {
    return switch (target) {
        case "orders" -> "redirect:/orders";
        case "profile" -> "redirect:/profile";
        default -> "redirect:/home";
    };
}
```

### Cần kiểm gì ở evidence?

- `Location` header hay JavaScript navigation?
- URL do user toàn quyền nhập hay map tới server-defined route?
- Có scheme/host/port allowlist và parsing/normalization?
- Redirect chain có bị follow ra outside scope không?
- URL có chứa auth code/token/query secret hoặc có thể gây phishing?
- Đó là redirect sau login/OAuth và có yêu cầu exact redirect URI không?
- Một context khác là **server-side fetch URL** (SSRF), không chỉ open redirect.

### Xác minh bằng destination giả do nhóm sở hữu

Chỉ dùng một test origin được phê duyệt, không đưa target ngoài scope. Có thể đủ bằng chứng từ source + response `Location` mà không cần follow browser redirect tới origin khác. **Không gửi token thật** trong URL làm ví dụ.

## 21. Case K — Upload, path handling và deserialization

Một alert liên quan file path, upload content hoặc deserialization có thể ảnh hưởng hệ thống nặng hơn missing header; xác minh phải dựa vào **dataflow và side effects** chứ không gửi file nguy hiểm.

### File upload

- Server chấp nhận file types nào? MIME/extension có được kiểm tra và phát lại không?
- File có được lưu dưới tên do user chỉ định hay dùng generated name?
- Có nằm trong vùng web có thể thực thi code?
- Có antivirus/content validation khi chính sách yêu cầu?
- Có thể upload rồi public-serve trong một origin có session cookies không?
- Có giới hạn kích thước và quarantine?
- Có kiểm chứng access control trên object tải lên?

**Kiểm thử an toàn** dùng file text canary nhỏ (`TEST_ONLY_FILE`) và fixture namespace; không dùng malware hoặc web shell.

### Path traversal

- Input từ path/query/body/header có đi tới file-system API?
- Có dùng canonical path/normalize rồi buộc ở **approved base directory**?
- Server có chặn symbolic links và các trường hợp đặc thù platform khi cần?
- Endpoint có xác thực owner/tenant trước khi đọc file?
- Có thể đánh giá qua source và directory fixture không chứa secrets?

Không đọc file thật ngoài phạm vi chỉ để chứng minh traversal. Một test có thể sử dụng **hai file giả trong sandbox** với expected access policy.

### Deserialization

- Input bytes/JSON/XML được parse theo type allowlist nào?
- Có hiện thực native/object deserialization không?
- Có dùng signed/trusted message hay dynamic type metadata từ client?
- Parser XML có external entities/network capabilities được kiểm soát không?
- Có unit tests chứng minh disallowed types/constructs bị reject?

Với nhóm lỗi này, **SAST CodeQL/Semgrep và code review** thường hữu ích để xác định API/permission; DAST kiểm thử bằng fixture an toàn khi có chương trình phê duyệt. Không gửi payload có khả năng thực thi/hủy hoại lên hệ thống thật.

## 22. API, GraphQL và single-page application: vấn đề nằm ở coverage

Một Burp scan có thể đã crawl phần HTML nhưng bỏ REST API hoặc GraphQL fields. **Một URL `/graphql` không tương đương đã kiểm đủ mọi operation và quyền của resolver.**

### Khi ứng dụng dùng REST/OpenAPI

Cần kiểm:

- Spec có tương ứng deployment đang scan?
- HTTP methods/path templates nào thực sự được audit?
- Required parameters và request bodies có được tạo hợp lệ?
- Endpoint có cần workflow seed trước không?
- Response 400/401/404 có khiến scan bỏ qua input cần test?
- Có GET list/pagination nhưng bỏ operation chi tiết không?
- Có test với authenticated roles khác nhau?
- Các operations mutating có bị loại khỏi active scan theo safety policy?

### Khi dùng GraphQL

- Query/mutation nào thực sự được gọi?
- Variables có đi tới resolver source/sink?
- Field-level authorization và object-level access có được test?
- Nested queries tạo load/complexity có bị giới hạn?
- Introspection/schema có sẵn trong staging được phép?
- Response errors có thực sự liên quan security hay chỉ validation schema?
- Scanner có bảo đảm không tự chạy mutation side effects?

### SPA và DOM paths

Một crawl thấy `/dashboard` chưa chắc đã kích hoạt modal, lazy routes, error toast hoặc admin page. Kiểm tra browser-driven traffic và **UI state-specific test cases** khi relevant. Một Burp issue từ error toast có thể chỉ xuất hiện sau thao tác nghiệp vụ cụ thể; phải ghi sequence.

### Điểm cuối cùng

**Coverage theo `method + normalized path + actor + state + parameter`**, không theo số URL scanner đếm. Đếm 300 dynamic URLs từ pagination không thay việc kiểm tra 12 critical API operations.

## 23. Business logic và workflow: vấn đề Burp không thể tự đoán

Nhiều lỗ hổng có bản chất nghiệp vụ, ví dụ:

- Buyer dùng discount code trái điều kiện.
- Support đọc object thuộc tenant ngoài phạm vi.
- Order đã approved vẫn bị sửa ở endpoint cũ.
- API cho phép gửi request trùng gây double-submit.
- File download hợp lệ nhưng vượt giới hạn owner.
- Password reset link còn dùng được sau khi hoàn tất.
- Một mutation vượt quota theo sai thứ tự workflow.

Những trường hợp này đòi **expected state machine** từ product/service owner.

### Ma trận workflow giả

| Actor | Object state | Operation | Expected |
|---|---|---|---|
| Buyer-A owner | Draft | Add note | ALLOW |
| Buyer-A owner | Submitted | Add note | Theo business rule |
| Buyer-B non-owner | Draft của A | Add note | DENY |
| Support-S đúng tenant | Submitted | Read | Theo support policy |
| Anonymous | Bất kỳ | Read/private | DENY |
| Buyer-A owner | Approved | Submit lại | DENY hoặc idempotent theo contract |

Một scanner có thể tạo request cho mỗi endpoint, nhưng **không biết** business rule “Approved không sửa được” nếu không có oracle. Vì vậy, Burp là nguồn evidence runtime và API/test harness là nơi phát biểu expected/actual state.

### Kiểm chứng side effect

Đừng chỉ xem HTTP status. Với thao tác mutation fixture, kiểm tra object state **trước/sau**, event queues/mocks và downstream actions có đúng không. Một `403` trả sau khi đã ghi database có thể vẫn là lỗi authorization.

## 24. Scan health: issue có thể đúng nhưng báo cáo vẫn thiếu

Trước khi tổng hợp kết quả, phải biết **scanner đã làm được gì**. Một issue đúng trên `/catalog` không có nghĩa phần `/account` đã được quét.

### Ma trận health

| Tầng | Kiểm tra | Trạng thái thiếu |
|---|---|---|
| Target | Đúng origin, artifact, environment | `TARGET_MISMATCH` |
| Authentication | Test identity hoạt động, không login loop | `AUTH_FAILURE` |
| Discovery | Critical routes/operations được tới | `DISCOVERY_GAP` |
| Audit | Insertion points bắt buộc được kiểm | `AUDIT_GAP` |
| Request safety | Không vượt scope/rate/side effects | `SCOPE_VIOLATION` |
| Error tolerance | Timeouts/aborts không khiến scan bỏ phần bắt buộc | `SCAN_INCOMPLETE` |
| Reporting | Issues/evidence/export parse được | `REPORT_UNVERIFIED` |
| Publication | Không lộ raw secrets/PII | `PUBLICATION_BLOCKED` |

Các trạng thái trong bảng là **enum minh họa của tổ chức**, không phải output nguyên văn của Burp.

### Tín hiệu “scan xanh giả”

- 0 issues sau khi thay scan scope chỉ còn public home page.
- 0 issues sau khi login fail, crawler nhìn toàn `/login`.
- Không có alert SQLi vì audit checks liên quan bị tắt.
- New code deploy nhưng scanner vẫn chạy trên staging image cũ.
- Burp Scanner không audit một insertion point do limit hoặc rule filter.
- WAF trả `403` cho hầu hết các probes.
- Timeouts vượt ngưỡng khiến Burp skip request/audit item.
- API spec imported nhưng không có valid bodies và mọi request `400`.
- SSO redirects ra outside scope khiến crawler không đạt authenticated content.
- Report builder lỗi nhưng artifact cũ vẫn được upload.

**Không gọi “false negative của Burp” trước khi chứng minh target/identity/parameter thực sự đã được audit.**

## 25. Insertion points: nguồn của coverage và false negatives

**Insertion point** là nơi Burp Scanner nhận ra có thể thay đổi dữ liệu input để kiểm tra các vấn đề liên quan. Chúng có thể là query/body parameters, cookies, HTTP headers, URL path components hoặc nested parameters, tùy scan config.

### Vì sao cần xem trạng thái insertion points?

- Input có mặt trong request nhưng scanner **không audit** vì type bị exclude.
- Một parameter bị skip do limits/timeout.
- Parameter lặp lại nhiều lần nên scanner tối ưu hóa.
- Các nested JSON fields không được phân tích theo profile.
- Request chỉ có input sau khi một workflow hoàn tất; crawler không tới được.
- Input nằm trong extension/custom protocol mà scanner không hỗ trợ.
- Scan profile fast cố ý giới hạn checks.

Theo tài liệu PortSwigger hiện hành, một số giao diện audit items hiển thị insertion points với trạng thái **Skipped** kèm lý do như vượt limit, loại tham số không được bật, hoặc kiểm tra chưa được kích hoạt. Phải dựa trên **dữ liệu của run/edition thực**, không tự suy từ HTTP history.

### Ma trận điều tra

| Bằng chứng | Diễn giải đúng |
|---|---|
| Request chứa `q` | Chỉ chứng minh parameter có tồn tại |
| Burp phát hiện `q` là insertion point | Chỉ chứng minh scanner nhận diện điểm vào |
| Insertion point có audited checks | Có thể đánh giá kết quả của checks đã chạy |
| `q` skipped vì max limits | `COVERAGE_GAP`, không là TN |
| Query disabled | `RULE_COVERAGE_GAP` |
| Scanner timeout tại `q` | `SCAN_INCOMPLETE`/retry theo policy |
| Audit hoàn tất, không alert | Không phát hiện trong phạm vi checks/model, không bảo đảm an toàn |

### Không tăng mọi limit vô điều kiện

Audit kỹ hơn có thể tăng request volume, timeouts và side effects. Thay đổi scan settings cần owner approval, request budget và một target lab phù hợp; không dùng production để giải quyết vấn đề coverage thiếu.

## 26. Khi scanner gặp WAF, 429, lỗi mạng hoặc thay đổi phiên

### WAF/anti-automation làm nhiễu

Một WAF có thể chặn request audit. Nếu các probes trả cùng trang block, scanner có thể bỏ lỡ lỗi hoặc suy khác response thành tín hiệu security. Không vượt WAF bằng cách tăng tải hay lách chính sách; làm việc với owner để thiết lập **test-safe allowlist/scan window** trên staging.

### Rate limit

`429 Too Many Requests` có thể là kiểm soát hợp lệ. Khi gặp nhiều 429, giảm số lượng request/concurrency và coi phần chưa audit là **incomplete**, không lấy 429 làm “proof application secure”. Nếu cần làm test rate limiting, dùng hợp đồng tải/attempts riêng.

### Connection errors/timeouts

Một vài lỗi mạng có thể xảy ra bình thường. Nhưng khi lỗi lặp, Burp có thể skip audit checks/insertion points/requests, thậm chí dừng scan tùy policy. Kiểm tra **scan errors** và phần nào bị bỏ thay vì chỉ xem issues.

### Session expiry

Nếu session hết hạn giữa scan, phần đầu của run có thể authenticated còn phần sau chỉ nhìn login. Vì vậy, **scan time window và auth verification phải được theo dõi liên tục**, không chỉ kiểm tra trước khi scan.

### Version/profile drift

Sau nâng Burp Scanner, scan speed, accuracy, crawl strategy hoặc rule coverage có thể thay đổi. Nếu alerts tăng/giảm, so **profile, version, source/deploy digest và scope** trước khi tuyên bố regression hoặc fixed.

## 27. Kết luận một finding: mẫu quyết định có kiểm chứng

Mọi finding được chuyển tới backlog nên có các trường đủ để reviewer khác có thể đánh giá lại.

```yaml
finding_id: SEC-ORD-017
source_tool: BurpScanner
original_issue_ref: "restricted-burp-issue-ref"
scan_ref: "BURP-REVIEW-007"
issue_category: "Potential reflected HTML injection"
original_severity: Medium
original_confidence: Tentative
service: orders-api
environment: isolated-staging
artifact_ref: approved-deploy-digest
route_template: "GET /api/orders/search"
method: GET
parameter: q
actor: buyer-A
test_fixture: "TEST_T1 / synthetic order data"
expected_behavior: "Plain text output; no HTML parsing"
observed_behavior: "PENDING"
control_tests:
  allow: "HTTP-BASE-01"
  negative: "HTTP-NEG-01"
  failure: "AUTH-FAIL-01"
review:
  state: NEEDS_VERIFICATION
  risk: UNRATED
  rationale: "Awaiting controlled browser/DOM comparison"
  reviewer: appsec-reviewer
  reviewed_at: "YYYY-MM-DD"
remediation:
  owner: orders-team
  target_date: PENDING
  fixed_verified: false
evidence:
  raw_ref: "restricted-artifact-only"
  public_summary: "no raw requests/cookies"
```

**Đây là dữ liệu giả.** Các trường `PENDING` không được tự biến thành `CONFIRMED`. Không lưu literal token/cookie/email thật vào report. Mọi field chứa URI hoặc source path có thể lộ thông tin nội bộ phải được kiểm soát trước khi publish.

### Viết rationale thế nào?

**Không đạt:** “Không thấy nguy hiểm, false positive.”

**Có giá trị:** “Trong bản build X, `q` từ request buyer-A được đưa qua Thymeleaf `th:text` (HTML text escaping); browser fixture marker hiển thị nguyên dạng, không sinh element; test `NEG-01` PASS, control ALLOW PASS, session healthy. Kết luận không xác nhận HTML injection ở route này. Review lại nếu thay `th:utext`/template hoặc dùng dữ liệu trong JS/attribute context.”

**Cần sửa:** “Một route authenticated lấy `q` và dùng `th:utext` cho plain-text contract; DOM fixture xác nhận element ngoài contract. Chuyển sang text escaping và thêm regression test; không đóng fixed trước deploy verify.”

## 28. Quản trị issue trong Burp Suite DAST: tránh “đánh dấu hàng loạt” thiếu căn cứ

Khi có nhiều alerts giống nhau, người review có thể bị cám dỗ chọn **False positive everywhere**. Điều này nguy hiểm vì cùng loại scanner rule có thể đúng ở một đường, sai ở đường khác.

### Quy trình quản lý sau scan

1. Chọn đúng **scan snapshot** và mở chi tiết issue.
2. Đọc Advisory/Request/Response và **Timeline** ở issue record nếu có.
3. Xác minh actor, URL, type và root cause.
4. Nếu cần chỉnh severity/status, ghi vì sao impact khác tool mặc định.
5. Xác định phạm vi áp dụng: **một issue** trước, mở rộng chỉ khi có evidence đủ.
6. Ghi comment không có secret và link restricted evidence.
7. Với accepted risk, liên kết approval/expiry ngoài scanner.
8. Tạo remediation ticket/owner/target date khi risk thật.
9. Kiểm tra effect lên CI/CD status và dashboards.
10. Khi scan lần sau, kiểm tra issue mới, issue không còn và regression theo **artifact**.

### Những trạng thái không nên đồng nhất

- **False positive:** detector không mô tả lỗ hổng theo evidence đã xác minh.
- **Accepted risk:** lỗ hổng còn thật nhưng được chấp nhận **có hạn**.
- **Verified risk:** được reviewer xác minh; không nhất thiết đã fixed.
- **Fixed (unconfirmed):** có thông tin đã sửa nhưng chưa scanner/QA xác minh.
- **Fixed verified (policy nội bộ):** sửa xong và regression trên đúng deployment.

**Không tự biến “False positive” thành “code an toàn mãi mãi”.** Khi route, role, session model hoặc source/sink thay đổi, review cần được mở lại. Với issue-wide rules, phải kiểm tra rằng rule không suppression các findings mới có cùng type trên URL khác.

## 29. Dedupe: một cấu hình sai có thể sinh hàng trăm occurrences

### Ba loại trùng lặp

1. **Cùng root cause, nhiều URL:** missing header ở reverse proxy.
2. **Cùng code sink, nhiều scanner:** Burp/XSS issue và Semgrep/CodeQL báo raw HTML trong cùng component.
3. **Cùng issue type nhưng root cause khác:** cookie flags ở session cookie và preference cookie.

### Chọn khóa chuẩn hóa

Một canonical finding có thể dùng:

- Service và root cause owner.
- Issue type/CWE, affected component/layer.
- Route template/method/actor **khi tác động khác nhau**.
- Source sink/helper/config reference (restricted).
- First seen, last verified, artifact refs.
- Remediation ticket và regression tests.

**Không dùng toàn bộ raw URL chứa query token làm identifier.** Line number và dynamic IDs cũng không ổn định. Dedupe phải giữ **các đường tác động khác nhau**, không gom mọi SQLi toàn site thành một ticket nếu có nhiều sinks độc lập.

### Ví dụ

Burp báo thiếu `X-Content-Type-Options` tại 40 endpoints, source/config review cho thấy API gateway chưa set header chung. Một ticket cấu hình gateway có thể phù hợp, kèm test nhiều response types. Ngược lại, `/admin/report` có một yêu cầu cache/headers riêng, nên giữ test/context riêng thay vì tự coi gateway fix giải quyết mọi route.

## 30. Sửa đúng nguyên nhân và chứng minh “Fixed verified”

Một issue đã confirmed không tự được đóng chỉ vì developer sửa một dòng và **alert biến mất khỏi dashboard**. Có thể alert biến mất vì phiên scanner thay đổi, scope bị loại, tài khoản mất quyền hoặc một endpoint không còn reachable.

### Chu trình xác minh sửa

```mermaid
flowchart TD
    A["Confirmed issue + artifact X"] --> B["Tìm root cause trong code/config"]
    B --> C["Tạo patch + security regression test"]
    C --> D["Code review / build artifact Y"]
    D --> E["Test baseline ALLOW"]
    E --> F["Re-run negative/probe test"]
    F --> G["SAST + DAST profile tương thích"]
    G --> H{"Scope/health đạt và lỗi không còn?"}
    H -->|Không| I["Investigate and reopen"]
    I --> B
    H -->|Có| J["FIXED_VERIFIED + evidence"]
    J --> K["Monitor regression"]
```

### Điều phải giữ cố định khi so trước/sau

- Đúng rule/issue type hoặc ghi rõ rule version migration.
- Cùng route/method/actor/fixture và state.
- Cùng hoặc tương đương scanner audit profile, insertion points.
- Cùng expected behavior/security invariant.
- Đúng build/deploy digest sau fix.
- Không thay auth/CORS/network config ngoài ý muốn.
- Không thay scope để “làm finding biến mất”.

### Ví dụ “fix không đủ”

| Issue | Patch yếu | Fix và test đáng tin |
|---|---|---|
| SQLi | Blacklist dấu quote | Parameter binding + regression |
| Reflected/DOM XSS | Chỉ bật CSP | Context encoding/safe DOM + DOM assertion |
| BOLA | Ẩn nút frontend | Object authorization server-side + role matrix |
| Session cookie thiếu flag | Sửa ở local nhưng proxy prod override | Test `Set-Cookie` trên deploy profile |
| SSRF | Chặn một hostname đã biết | Allowlist/network egress/redirect checks |
| Open redirect | URL-encode raw target | Server-controlled route/origin allowlist |
| Sensitive log | Che output trong UI | Không ghi secret + incident assessment |
| CSRF | Thêm hidden input | Server verify token/origin và state check |

**Không bắt buộc phải tái diễn kỹ thuật khai thác gây hại** để đóng finding: code review, unit tests và runtime tests trên fixture có thể đủ, tùy loại issue và risk.

## 31. Đối chiếu Burp với Semgrep, CodeQL và ZAP

Một Burp finding có thể **chỉ ra behavior** nhưng chưa tìm được chính xác file sửa. SAST bù phần tìm nguyên nhân; ZAP/bộ API tests có thể tái kiểm để đối chiếu trong môi trường khác.

| Nhu cầu | Burp Suite/Burp Scanner | Semgrep | CodeQL | OWASP ZAP / API tests |
|---|---|---|---|---|
| Chứng minh response có cookie flag | Quan sát HTTP response | Config/code pattern tùy rules | Config/API misuse queries tùy model | Passive HTTP evidence |
| SQLi trên Java/Spring | HTTP behavior trong staging | Pattern/taint raw query | Source-to-sink dataflow | DAST/API test fixture |
| XSS/HTML injection | Browser/response evidence | Unsafe template/DOM sink | Dataflow vào sink khi model hỗ trợ | Browser DOM assertions |
| BOLA cross-owner | Traffic/replay theo fixture | Custom auth rules giới hạn | Custom models có thể hỗ trợ | API ALLOW/DENY oracle |
| SSRF | HTTP/OOB behavior được phép | URL construction patterns | Source-to-sink vào HTTP client | Network egress/canary test |
| Open redirect | `Location`/navigation response | Redirect API patterns | Path analysis khi có query | HTTP location test |
| Secret logging | DAST có thể không thấy internal logs | Sensitive logger patterns | Dataflow vào log sinks | Unit/integration log canary |
| Scan completeness | Crawl/audit/auth diagnostics | Target/parser/rule diagnostics | Extraction/query diagnostics | Discovery/auth/scan health |

**Không suy từ bảng rằng mỗi tool luôn hỗ trợ mọi hàng.** Detector phụ thuộc version, edition, ruleset, query pack và app architecture. SAST không thay runtime evidence; DAST không thay source review hoặc business logic assertions.

### Phối hợp theo tình huống

1. Burp báo XSS Tentative tại search route.
2. Reviewer xác nhận Burp đã tới đúng authenticated page.
3. Browser fixture cho thấy HTML element trái text contract.
4. Semgrep/CodeQL tìm helper dùng raw template output.
5. Developer sửa sang text escaping; unit/DOM regression PASS.
6. Burp/ZAP test lại trên artifact mới, không còn behavior sai.
7. Tạo canonical finding với links restricted và trạng thái `FIXED_VERIFIED`.

**Không tạo ba issue riêng cho một root cause** chỉ vì ba scanners cùng báo. Nhưng không gộp mọi HTML sinks về một chỗ nếu các input, routes và controls khác nhau.

## 32. Đưa kết luận vào CI/CD: scanner status khác policy gate

Burp Suite DAST có thể tích hợp với hệ thống CI/CD, nhưng một scan hoàn thành và một release đáp ứng security policy là **hai bước khác nhau**.

### Tầng 1 — Scan integrity gate

- Có authorization cho origin/paths, scan mode và time window.
- Đúng artifact/deployment đã quét.
- Auth khỏe, có protected ALLOW control.
- Crawl chạm critical routes/operations và role/state.
- Audit kiểm các insertion points cần thiết.
- Không có lỗi timeout/WAF gây bỏ vùng bắt buộc.
- Scan results/report parse được theo version.
- Evidence/issue statuses đến từ nguồn có quyền.
- Không phát tán raw credentials, cookies, requests.

### Tầng 2 — Finding policy gate

- Có **confirmed new** high/critical violation?
- Có regressed finding đã fixed?
- Có issue Tentative nhưng ảnh hưởng tài sản trọng yếu cần reviewer?
- Có backlog confirmed quá SLA?
- Accepted risk còn hiệu lực, phạm vi/approver đúng?
- False positive được review đúng occurrence hay đã apply quá rộng?
- Có scanner/rule version thay đổi khiến issue “mới” chỉ do detector?
- Có kết quả full scan gần nhất còn tươi cho release candidate?

### Trạng thái đề xuất

| Trạng thái | Điều kiện | Quyết định |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Integrity, coverage, publication và finding policy đạt | Có thể tiếp tục |
| `SCAN_FAILED` | Tool/runner/scan không hoàn tất | Không gắn security PASS |
| `SCAN_INCOMPLETE` | Auth/crawl/audit thiếu coverage | Sửa setup, quét lại |
| `REVIEW_REQUIRED` | Bằng chứng còn thiếu, triage chưa hoàn tất | Giao owner |
| `BLOCK_SECURITY` | Finding mới confirmed trái policy | Fix hoặc quyết định ngoại lệ có quyền |
| `EXCEPTION_EXPIRED` | Accepted risk hết hạn/ngoài scope | Risk review, không auto-pass |
| `PUBLICATION_BLOCKED` | Evidence chứa token/PII/schema không an toàn | Không publish |
| `SCOPE_VIOLATION` | Request ngoài quyền hoặc active chưa approve | Stop và điều tra |

Đây là **quy ước của tổ chức**, không phải enums nguyên văn của Burp.

### Vì sao không gate trực tiếp bằng severity của mọi issue?

- Severity do scanner đánh giá theo loại lỗi chung, chưa có business impact.
- Confidence của blind issues có thể thấp.
- Một số false positives đã được xác minh và quản lý hợp lệ.
- Một high-risk issue chưa được triage không nên bị im lặng bỏ qua; có thể cần `REVIEW_REQUIRED` với deadline.
- Một scan 0 issues nhưng auth fail là incomplete, không PASS.
- “Accepted risk” rộng toàn site có thể che issues mới; phải kiểm tra hiệu lực chính sách.

**Đừng dùng “chặn tất cả” hoặc “bỏ qua tất cả” làm cấu hình mặc định.** Gate tốt đi cùng scan health, evidence và thẩm quyền triage.

## 33. Báo cáo và bảo vệ chứng cứ: ít dữ liệu nhưng đủ tái kiểm

Raw Burp projects, HTTP history, raw requests/responses hoặc detailed reports có thể chứa thông tin cực kỳ nhạy cảm.

### Dữ liệu cần bảo vệ

- Session cookies, bearer/access/refresh tokens.
- Password reset URLs, API keys, OAuth codes, anti-CSRF values.
- Query parameter có email/PII hoặc object identifiers.
- Form bodies và JSON chứa hồ sơ người dùng.
- Customer addresses, payment metadata và internal hostnames.
- Screenshot/dashboard hoặc browser traces đã đăng nhập.
- Source snippets, stack traces và internal file paths.
- Một số report có thể ghi **actual probe values** vào evidence.

### Mô hình hai loại report

**Restricted evidence** (AppSec/service owner có quyền): request-response đã giảm secret, scanner issue ID, route, actor, scan ID và test steps đủ xác minh.

**Sanitized summary** (PR/release gate): service, category, count, severity đã được review, confidence/state, canonical finding ID, scan health và restricted link; không copy raw HTTP messages.

### Mẫu summary

```json
{
  "schema": "security-findings-summary-v1",
  "service": "orders-api",
  "scanner": "BurpScanner",
  "environment": "isolated-staging",
  "artifact": "approved-image-digest",
  "scan_health": "PASS",
  "required_operations": 18,
  "verified_operations": 17,
  "coverage": "INCOMPLETE",
  "findings": {
    "confirmed_high": 1,
    "needs_verification_high": 1,
    "false_positive_reviewed": 2
  },
  "overall_gate": "SCAN_INCOMPLETE",
  "restricted_evidence_ref": "approved-internal-reference"
}
```

**Dữ liệu giả.** Với 17/18 required operations, kết luận đúng là **coverage incomplete** nếu operation còn thiếu thuộc mandatory scope. Một scan tool healthy có thể không đạt coverage.

### Không dựa vào blacklist/regex xóa token

Một script chỉ thay `Authorization: Bearer` có thể bỏ sót cookies, token trong URL, JSON, snapshots hoặc lỗi encoding. **Tạo summary từ allowlist fields** và schema validation. Khi export lỗi hoặc có unknown fields, **block publication**, giữ raw artifacts trong khu vực bị hạn chế và báo người có quyền.

### Thời hạn và quyền

- Artifact retention theo data classification và pháp lý tổ chức.
- Chỉ service owner/AppSec review raw report.
- Hạn chế chia sẻ bằng links có phân quyền; không đính kèm raw evidence vào ticket công khai.
- Nếu token thật bị lộ, xử lý revoke/rotation/incident theo policy.
- Mọi status change và suppression cần audit trail.

## 34. Case study: 7 issue Burp trên dịch vụ đặt hàng

**Bối cảnh giả định:** Ứng dụng `orders-platform` dùng Spring Boot, React SPA và REST API. Có hai user thuộc hai tenants, một support role; staging cô lập với 18 required operations. Burp Scanner được chạy trong đúng scope được phép.

### Danh sách cảnh báo ban đầu

| ID | Scanner báo | Severity/confidence minh họa | Điều chưa biết |
|---|---|---|---|
| `B-01` | Reflected XSS possible tại `q` | Medium/Tentative | Dữ liệu được escape hay raw HTML? |
| `B-02` | SQL injection possible tại `filter` | High/Firm | Query có bind parameter? Phản hồi ổn định? |
| `B-03` | Cookie missing `HttpOnly` | Low/Certain | Session hay preference cookie? |
| `B-04` | Permissive CORS | Medium/Firm | Route public hay private? Browser đọc được không? |
| `B-05` | Open redirect ở `next` | Medium/Certain | Destination có allowlist? |
| `B-06` | Missing anti-framing header | Low/Certain | CSP `frame-ancestors` có tồn tại không? |
| `B-07` | Information disclosure stack trace | Medium/Firm | Error có trên production-like profile? |

**Các IDs và ratings đều giả**, chỉ giúp luyện cách không biến nhãn scanner thành kết luận.

### Giai đoạn 1 — Xác minh môi trường

- Scan ID, deploy digest, config profile đúng.
- Test account buyer-A đăng nhập, owner order A tồn tại.
- Browser route `/orders` và API `/api/orders/search` đều reachable.
- Scanner không bị WAF block hoặc timeout thường xuyên.
- Ghi số required operations thực được audit.
- Active tests được cấp phép trong chính staging này, ngoài ra không gọi endpoints mutating.

### Giai đoạn 2 — Đánh giá từng cảnh báo

**B-01 (XSS):** `q` được phản chiếu dưới dạng text; marker DOM không tạo element ngoài contract. Đối chiếu `th:text` hoặc React text interpolation, nhưng kiểm thêm error toast khác nếu có. **Có thể False positive/expected behavior trong context kiểm**, ghi bằng chứng; không tuyên bố mọi UI an toàn.

**B-02 (SQLi):** response có khác biệt không ổn định khi backend đang bị rate limit. Chưa đủ xác nhận; kiểm lại source. Nếu repository dùng prepared statement thật thì có thể FP; nếu dùng raw concatenation thì cần sửa. **Giữ Needs verification** khi chưa rõ.

**B-03 (cookie):** nếu cookie chỉ lưu theme không nhạy cảm, JavaScript cần đọc để đổi giao diện, có thể phù hợp policy. Nhưng nếu là session cookie thì phải đánh giá lại. Cần xem `Set-Cookie` tại đúng route, không suppress toàn site.

**B-04 (CORS):** `/public/catalog` có public data và không dùng credentials; CORS mở có thể là chủ ý. `/account` có private data; nếu có cùng policy thì tác động khác. **Tách occurrences theo route và data class.**

**B-05 (redirect):** `next` được ánh xạ tới fixed server routes; kiểm source và `Location`. Nếu raw external URL được phép, phải theo allowlist và business flow; không follow redirect ngoài scope chỉ để “chứng minh”.

**B-06 (anti-framing):** một số trang đã được bảo vệ bằng CSP `frame-ancestors` phù hợp; xem response trong browser context. Không đánh giá chỉ bằng một header đơn lẻ và không bỏ qua trang đặc thù có frame policy khác.

**B-07 (stack trace):** error response trong lab có details được cho phép cho developer, nhưng production deployment profile không được expose. Cần chứng minh đúng config/build và test response trên production-like staging, không sao chép stack trace chứa secret vào issue.

### Giai đoạn 3 — Kết quả học tập

```yaml
case_study: BURP-REVIEW-LAB-007
status: EXERCISE_NOT_EXECUTED
findings:
  B-01: FALSE_POSITIVE_CANDIDATE
  B-02: NEEDS_VERIFICATION
  B-03: DEPENDS_ON_COOKIE_CLASS
  B-04: REVIEW_SEPARATELY_BY_ROUTE
  B-05: NEEDS_URL_POLICY_REVIEW
  B-06: NEEDS_BROWSER_POLICY_CHECK
  B-07: NEEDS_DEPLOYMENT_PROFILE_CHECK
scan_integrity: NOT_VERIFIED
security_gate: NOT_EVALUATED
evidence: restricted-only
```

Đây là **các hướng triage dự kiến**, không phải findings đã xác minh. Người học phải nộp expected/observed controls từ lab được phép, không tự chuyển hết thành `CONFIRMED` hoặc `FALSE_POSITIVE`.

## 35. Bài thực hành tổng hợp: tự kiểm chứng một issue tự động

### Nhiệm vụ 1 — Chọn finding

Chọn một issue loại **reflected input/XSS**, **cookie flag** hoặc **CORS** trên app lab thuộc quyền. Không bắt đầu bằng SSRF/internal metadata, destructive upload hoặc blind exploit trong môi trường chia sẻ.

### Nhiệm vụ 2 — Ghi đầy đủ ngữ cảnh

```yaml
lab_id: BURP-TRIAGE-007
project: orders-platform
target: isolated-staging
artifact_ref: approved-lab-deployment
burp_product: "record-edition-and-version"
scan_ref: "record-scan-id"
issue_ref: "record-issue-id"
issue_type: "record-actual-type"
scanner_severity: "record-original-severity"
scanner_confidence: "record-original-confidence"
route_template: "GET /api/orders/search"
actor: buyer-A
tenant: TEST_T1
source_parameter: q
sink_or_response_context: "HTML_TEXT"
initial_review_state: DETECTED_UNVERIFIED
```

### Nhiệm vụ 3 — Kiểm tra phép quét có hợp lệ

- Xác nhận target origin/scan date/deployment digest.
- Kiểm tra scanner authentication bằng ALLOW test.
- Xem issue Request/Response/Advisory và các steps nếu có.
- Kiểm tra insertion point có được audit hoặc bị skipped.
- Ghi route coverage/status errors.
- Kiểm tra không có out-of-scope request hoặc side effects.

### Nhiệm vụ 4 — Tạo ca đối chứng

| ID | Nội dung | Expected |
|---|---|---|
| `BASE-01` | Input hợp lệ, buyer-A session alive | Route thực trả dữ liệu fixture |
| `NEG-01` | Marker HTML vô hại trong text field | Marker không tạo DOM element |
| `FAIL-01` | Session expired | `AUTH_FAILURE`, không tính DENY security |
| `CHECK-01` | Đối chiếu config/source code | Control phù hợp invariant |
| `FIX-01` | Regression sau patch nếu cần | Same contract trên artifact mới |

### Nhiệm vụ 5 — Sử dụng Repeater hoặc API test harness có kiểm soát

- Chỉ dùng target/fixture trong phê duyệt.
- Kiểm tra target host và session.
- Thay duy nhất trường cần kiểm.
- Không gửi mutation ngoài scope.
- So raw response và normalized comparison, ghi khác biệt có ý nghĩa.
- Không copy bearer/cookie/PII vào báo cáo.

### Nhiệm vụ 6 — Phân loại kết quả

Chọn **Confirmed / False positive / Needs verification / Scan incomplete** và giải thích bằng evidence. Nếu thiếu một test bắt buộc, không tự chuyển sang False positive.

### Nhiệm vụ 7 — Phối hợp SAST nếu cần

Nếu có sink code, xem Semgrep/CodeQL findings cho cùng commit; đối chiếu source-to-sink và loại trừ false positives. Không xem SAST im lặng là phủ định runtime evidence đã kiểm chứng.

### Nhiệm vụ 8 — Ghi risk/remediation

Có owner, business impact, exposure, test IDs, target date, accepted risk reference nếu có và điều kiện fixed verified.

### Nhiệm vụ 9 — Đánh giá CI quality gate

Kiểm tra scan health, coverage, confirmed new findings và publication safety **trước** khi quyết định PASS/BLOCK/REVIEW.

### Nhiệm vụ 10 — Nộp báo cáo

```yaml
exercise_id: BURP-TRIAGE-007
status: DESIGN_ONLY
burp_scan: NOT_RUN
health:
  authorization: NOT_VERIFIED
  authentication: NOT_VERIFIED
  crawl: NOT_VERIFIED
  audit_insertion_points: NOT_VERIFIED
  critical_operations: NOT_VERIFIED
evidence:
  original_issue: NOT_CAPTURED
  baseline: NOT_RUN
  negative_control: NOT_RUN
  failure_control: NOT_RUN
  restricted_reference: null
triage:
  decision: NEEDS_VERIFICATION
  rationale: PENDING
  reviewer: PENDING
ci_gate: NOT_EVALUATED
owner: appsec-and-service-team
```

**`DESIGN_ONLY` không phải scan PASS.** Chỉ cập nhật `NOT_RUN`/`PENDING` bằng quan sát thật trên môi trường được cấp quyền.

## 36. Câu hỏi tự kiểm tra

1. **Burp Scanner báo High/Certain có tự động chứng minh exploitable trong mọi ngữ cảnh?** Không; còn scan health, deployment, source, controls và business impact.
2. **Severity và confidence có giống nhau?** Không. Một cái là tác động điển hình theo rule, một cái là độ chắc chắn của tín hiệu.
3. **Vì sao cần đọc Advisory?** Hiểu detector, điều kiện, remediation và giới hạn finding.
4. **Request evidence có tự chứng minh đúng actor?** Không; có thể dùng session hết hạn hoặc nhầm identity.
5. **HTTP 200 là bằng chứng authZ đúng?** Không; còn dữ liệu/side effect trong response.
6. **All 401 và 0 alerts có nghĩa an toàn?** Không; đó là AUTH_FAILURE hoặc SCAN_INCOMPLETE.
7. **Repeater có gửi request thật không?** Có, nên phải có phép và kiểm soát side effects.
8. **Đổi hai biến ở hai request rồi so có tốt?** Không; khó phân biệt nguyên nhân.
9. **Marker HTML tạo element chứng minh gì?** HTML injection trong context test, không tự chứng minh JS execution.
10. **Reflected input có phải luôn là XSS?** Không; có thể đã được escape đúng.
11. **Một response 500 chứng minh SQL injection?** Không; có thể là lỗi server khác.
12. **Một độ trễ dài chứng minh blind SQLi?** Không; cần kiểm soát nhiễu và source evidence.
13. **Prepared statement giúp chống SQLi thế nào?** Tách dữ liệu khỏi cú pháp SQL.
14. **Buyer-B nhận 403 khi chưa đăng nhập là BOLA an toàn?** Không; session-health fail.
15. **CSRF hidden token có tự chứng minh server validate?** Không; cần test theo contract.
16. **CORS ngăn mọi HTTP client gửi request?** Không; chủ yếu giới hạn browser cross-origin read.
17. **Mọi cookie thiếu HttpOnly đều là session credential leak?** Không; cần xác định cookie class.
18. **Missing CSP có tự chứng minh XSS?** Không; CSP là một defense layer.
19. **Một out-of-band callback có chứng minh SSRF đọc được mọi host?** Không; chỉ chứng minh điều kiện tương tác đã quan sát.
20. **Có thể thử SSRF trên internal metadata IP ngoài quyền?** Không.
21. **Open redirect và SSRF giống hệt nhau?** Không; browser redirect khác server fetch URL.
22. **Một upload scanner finding có nên dùng web shell để kiểm chứng trên production?** Không; dùng fixture và source/test hợp lệ.
23. **Một GraphQL URL nghĩa đã kiểm đủ operations?** Không; phải tính fields/queries/mutations/roles.
24. **Burp có thể tự biết mọi business rule?** Không; cần owner và API test oracle.
25. **Input xuất hiện trong HTTP history có nghĩa Burp audit nó?** Không; kiểm insertion point status.
26. **Skipped insertion point được tính là TN?** Không; coverage gap.
27. **WAF 403 trên mọi probe chứng minh application secure?** Không; scan may be incomplete.
28. **False positive khác accepted risk thế nào?** Một cái chứng minh alert không áp dụng, cái kia thừa nhận rủi ro còn thật.
29. **Bấm False positive cho cả site có thể ảnh hưởng CI?** Có; rộng quá có thể che issue mới.
30. **Một alert biến mất sau khi scope đổi có nghĩa fixed?** Không; cần regression trên artifact mới.
31. **Hai scanner báo cùng root cause cần hai tickets?** Không bắt buộc; canonical dedupe với nhiều evidence.
32. **Raw HTTP report có thể upload public artifact?** Không mặc định; có nguy cơ chứa secrets.
33. **Scan hoàn tất nhưng thiếu critical routes có thể PASS full scope?** Không.
34. **SAST im lặng bác bỏ Burp runtime finding?** Không nếu finding đã được xác minh.
35. **Điều gì cần trước khi đóng FIXED_VERIFIED?** Fix, expected/actual regression và scan health trên đúng artifact.
36. **Mục tiêu cuối cùng của triage là gì?** Quyết định có bằng chứng, đúng ngữ cảnh, có owner và an toàn dữ liệu.

## 37. Checklist rà soát Burp finding trước khi bàn giao

- [ ] Xác nhận Burp edition/version, scan ID, thời gian, origin, scope và artifact.
- [ ] Đọc issue type, original severity, confidence và Advisory.
- [ ] Có request/response/path-to-issue nếu scanner cung cấp; không tự dựng evidence.
- [ ] Kiểm tra `Host`, method, path, headers, auth, insertion point và status/body.
- [ ] Dùng đúng identity/tenant/role, có fixture ALLOW hợp lệ.
- [ ] Có baseline, negative và failure controls phù hợp.
- [ ] Không nhầm login redirect/all-401 thành authZ/CORS/CSRF evidence.
- [ ] Kiểm tra scanner đã crawl/audit critical operations và insertion points.
- [ ] Timeouts/WAF/rate limits/errors đã được ghi và đánh giá ảnh hưởng coverage.
- [ ] Mỗi phép thử Repeater có quyền và giới hạn request/side effects.
- [ ] Không dùng dữ liệu thật hoặc payload phá hoại để chứng minh.
- [ ] Phân biệt HTML text, attribute, JS/DOM, URL, SQL và header contexts.
- [ ] Không gọi reflection tự động là XSS hoặc 500 tự động là SQLi.
- [ ] Cookie được phân loại theo mục đích và auth/session sensitivity.
- [ ] CORS được đánh giá theo browser, origin, credentials và dữ liệu.
- [ ] CSRF được đánh giá theo browser-auth mechanism và state transition.
- [ ] SSRF dùng test canary được phép, không gọi internal targets ngoài scope.
- [ ] Open redirect được kiểm URL allowlist và follow-redirect boundaries.
- [ ] BOLA dùng actor/object ownership oracle, không đoán ID người thật.
- [ ] Có source/config review bằng Semgrep/CodeQL khi cần tìm root cause.
- [ ] Có canonical finding ID, severity/impact theo ngữ cảnh và owner.
- [ ] False positive có evidence và phạm vi đúng occurrence.
- [ ] Accepted risk có approver, expiry và compensating controls riêng.
- [ ] Không đổi severity/FP để làm gate xanh mà không có căn cứ.
- [ ] Không đóng fixed khi scanner chỉ không thấy nữa do đổi scope.
- [ ] Có regression test và deployment evidence để đóng FIXED_VERIFIED.
- [ ] Có scan health và coverage gate tách khỏi findings policy gate.
- [ ] Không tự upload raw Burp requests, cookies, bearer tokens hoặc PII.
- [ ] Summary được tạo từ allowlist fields và link restricted evidence.
- [ ] Review trigger được ghi khi framework/route/role/rule/version đổi.
- [ ] Scheduled scan freshness/backlog được theo dõi bởi owner.
- [ ] Bài này chưa qua Content QA học thuật STEP 6 và không thay phê duyệt kiểm thử.

## 38. Tài liệu chính thức nên đối chiếu

Những trang **PortSwigger** dưới đây giúp xác minh tên tab, workflow và điều kiện áp dụng theo **Burp Suite Professional/Burp Suite DAST** hiện hành:

- [Issues trong Burp Suite desktop](https://portswigger.net/burp/documentation/desktop/running-scans/results/issues): Advisory, Request, Response, Path to issue và thao tác trên issue.
- [Viewing scan results trong Burp Suite DAST](https://portswigger.net/burp/documentation/dast/user-guide/work-with-scan-results/viewing-scan-results): Dashboard, Issues, Discovered URLs, Scan statistics.
- [Viewing issue details](https://portswigger.net/burp/documentation/dast/user-guide/work-with-scan-results/viewing-issues): chi tiết issue/Advisory và Timeline.
- [Best practices for managing false positives](https://portswigger.net/burp/documentation/dast/user-guide/working-with-scans/false-positives-best-practice): confidence, xác minh loại issue.
- [Managing issues](https://portswigger.net/burp/documentation/dast/user-guide/work-with-scan-results/managing-issues): statuses, phạm vi áp dụng và ảnh hưởng workflow.
- [Burp Repeater](https://portswigger.net/burp/documentation/desktop/tools/repeater): gửi lại request và đối chiếu phản hồi.
- [Audit settings](https://portswigger.net/burp/documentation/scanner/scan-configurations/audit-settings): tốc độ/accuracy, insertion points, timeouts.
- [Viewing insertion points](https://portswigger.net/burp/documentation/desktop/running-scans/results/audit-items/insertion-points): lý do skip và giới hạn coverage.
- [Crawl settings](https://portswigger.net/burp/documentation/scanner/scan-configurations/crawl-settings): authentication, crawl limits và session.
- [Burp Scanner error reference](https://portswigger.net/burp/documentation/scanner/burp-scanner-error-reference): timeouts, failures và skips.
- [Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences): kiểm thử được workflows có xác thực phức tạp.
- [Burp Suite DAST reports](https://portswigger.net/burp/documentation/dast/user-guide/reference/reports): giới hạn báo cáo và evidence.
- [API scanning requirements](https://portswigger.net/burp/documentation/scanner/api-scanning-reqs): đầu vào và phạm vi API được hỗ trợ.

**Lưu ý:** Các tài liệu này thay đổi theo phiên bản/edition. Khi nội dung giao diện khác bài học, dùng **mục đích kiểm chứng và ngữ nghĩa evidence** làm chuẩn, đối chiếu release/instance thực, không tự phát minh tính năng hoặc quyền đã được cấp.

**Kết luận:** Đọc findings tự động từ Burp không phải bước “chấp nhận hoặc xóa cảnh báo”. Quy trình đáng tin là **xác nhận phạm vi và sức khỏe phép quét → đọc severity, confidence, Advisory và request/response → kiểm tra actor, tenant, state và security invariant → dùng đối chứng an toàn để tái hiện → xác định root cause bằng source/config khi cần → ghi quyết định có bằng chứng → sửa và kiểm thử hồi quy trên đúng artifact**. Burp cung cấp bằng chứng DAST hữu ích; **Semgrep/CodeQL** bổ sung phân tích mã, còn **ZAP/API/browser tests** giúp đối chiếu hành vi. Chỉ khi tách rõ **false positive, chưa đủ bằng chứng, scan incomplete và confirmed risk**, nhóm DevSecOps mới có thể dùng kết quả tự động để ra quyết định CI/CD mà không tạo sự tự tin sai hoặc làm lộ dữ liệu nhạy cảm.
