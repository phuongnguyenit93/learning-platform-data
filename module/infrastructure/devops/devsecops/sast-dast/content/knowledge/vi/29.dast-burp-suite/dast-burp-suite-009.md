# Chuẩn bị báo cáo và quy trình tích hợp tự động theo khả năng công cụ

Một nhóm AppSec kiểm ứng dụng Spring Boot bằng **Burp Suite**. Sau buổi kiểm thử thủ công, kỹ sư gửi một file HTML chứa 25 issues cho đội phát triển. Hôm sau, một nhóm khác muốn đặt lệnh “Burp scan” vào GitHub Actions và tự động chặn pull request nếu có issue mức High. Họ gặp ba câu hỏi: **file HTML có phải dữ liệu đủ chuẩn để ra quyết định CI**, **bản Burp hiện có có hỗ trợ scan tự động theo API hay không**, và **25 issues có bao nhiêu lỗi thực đã xác minh, bao nhiêu trùng nhau hoặc không thuộc phạm vi release**?

Nếu chỉ trả lời “Burp đã có báo cáo, cứ parse và chặn build” thì rất dễ tạo quality gate sai: báo cáo có thể đến từ bản build cũ; scanner chưa quét được các API cần xác thực; người đọc nhầm *confidence* với *severity*; một phần finding chỉ là nghi vấn; hoặc bản Burp đang dùng **không có năng lực automation như nhóm giả định**.

Bài **“Chuẩn bị báo cáo và quy trình tích hợp tự động theo khả năng công cụ”** thuộc chương **DAST với Burp Suite**, module **DEVSECOPS_SAST_DAST**. Module hướng đến phân biệt **SAST** và **DAST**, đọc/xác minh lỗ hổng và tích hợp **Semgrep, CodeQL, OWASP ZAP** với **CI/CD**. Burp Suite bổ sung góc nhìn về kiểm thử web/API có giao diện proxy và các khả năng scan/report tùy **sản phẩm, edition, phiên bản và license**.

Bài này tập trung vào **chuẩn bị báo cáo đáng tin** và **chuyển một quy trình kiểm thủ công hoặc tự động thành workflow có thể kiểm toán**, không phải hướng dẫn bật scanner đại trà hay cung cấp payload khai thác. Các ví dụ lệnh/API/schema ở đây là **mô tả hoặc mô phỏng**, trừ khi ghi rõ; phải xác minh tài liệu sản phẩm/giấy phép/endpoint của bản Burp thực đang dùng trước khi vận hành. Những số liệu đều là **giả định đào tạo**, không phải kết quả scan thật.

> **Nguyên tắc:** “Có Burp Suite” không đồng nghĩa “có scanner headless/API/CI”; “có report” không đồng nghĩa “scan hoàn tất đúng phạm vi”; “có issue” không đồng nghĩa “đã xác minh lỗ hổng”. Mỗi quyết định release cần **đúng nguồn bằng chứng, đúng bản build, đúng phạm vi, đúng thẩm quyền và đúng khả năng công cụ**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Burp Suite Community Edition**, **Burp Suite Professional** và dòng **Burp Suite DAST** (tên gọi/triển khai có thể thay theo giai đoạn sản phẩm) về mục đích, reporting và automation.
2. Chọn quy trình phù hợp: **kiểm thử thủ công có báo cáo**, **scanner có người giám sát**, hoặc **DAST orchestration có API/CI integration**.
3. Xây báo cáo gồm executive summary, scope, phương pháp, coverage, findings, bằng chứng, limitations, remediation và retest.
4. Chuẩn hóa **severity, confidence, CWE, evidence, affected assets, remediation, status** mà không gán sai thang mức độ từ công cụ.
5. Phân biệt raw issues, duplicate alerts, false positives, true positives, inconclusive và not-applicable.
6. Thiết kế redaction, retention, quyền truy cập, mã hóa và audit cho báo cáo có request/response, cookies, tokens và dữ liệu nhạy cảm.
7. Kiểm **scan completion, phiên bản mục tiêu, trạng thái auth, phạm vi API và tính toàn vẹn của report** trước khi chạy gate.
8. Thiết kế workflow CI/CD **theo khả năng edition**, tránh bịa lệnh headless hay API không có trong giấy phép.
9. Xử lý công việc quét bất đồng bộ: job ID, polling, retries, timeout, cancellation, report export và cleanup.
10. Đặt quality gate có chính sách rõ, giữ ngoại lệ/accepted risk có phê duyệt, không dùng tổng số issue làm quyết định.
11. Liên kết kết quả Burp với **ZAP, Semgrep, CodeQL** qua root cause và asset, không cộng trùng findings.
12. Thực hành lab offline với JSON/YAML giả lập và bài tập xây report/CI decision record.

## 1. Burp Suite đóng vai trò gì trong hệ thống DAST?

Burp Suite thường được biết đến như một bộ công cụ để:
- Chặn/quan sát HTTP(S) qua **Proxy** trong phạm vi hợp pháp.
- Khám phá bề mặt ứng dụng và kiểm trạng thái request/response.
- Dùng **Repeater** gửi lại request có kiểm soát để xác minh hành vi.
- Kiểm đầu vào, session, role và workflow với sự tham gia của người kiểm thử.
- Phân tích các vấn đề do scanner phát hiện **nếu sản phẩm/license có Burp Scanner**.
- Tạo artifacts cho báo cáo và trao đổi với developer.
- Ở các giải pháp DAST được thiết kế cho đội nhóm, điều phối scan, quản lý target, users, schedules và tích hợp automation **theo năng lực được cấp phép**.

Burp Suite **không thay thế** toàn bộ SAST/SCA/API business regression. DAST nhìn hành vi một ứng dụng đang chạy và thường chỉ biết những requests/operations được cung cấp hoặc khám phá đúng auth.

### 1.1. Các thành phần được dùng trong báo cáo

| Thành phần/khả năng | Vai trò đối với evidence | Lưu ý |
| --- | --- | --- |
| Proxy / HTTP history | Ghi request/response thực | Dễ chứa token, cookie, PII |
| Repeater | Kiểm lại một request có kiểm soát | Có thể gửi mutation, phải có quyền |
| Site map / target scope | Mô tả bề mặt đã thấy | Discovered không đồng nghĩa tested |
| Scanner issues (nếu edition hỗ trợ) | Danh sách nghi vấn từ automated checks | Cần triage theo confidence, scope |
| Manual observations | Bằng chứng cho business/auth logic | Không tự là automated-scanner coverage |
| Report/export | Bản trình bày findings cho đội khác | Định dạng có thể thiếu scan-integrity metadata |
| Project/session data | Ngữ cảnh buổi thử | Nhạy cảm, cần quyền/retention |
| Scan orchestration/API (nếu hỗ trợ) | Khởi tạo/đọc trạng thái/tải kết quả theo workflow | Phải xác minh product/edition/API thực tế |

### 1.2. Cốt lõi: khác biệt giữa một request và một kết luận

Một request `GET /api/orders/B2` với session buyer A có thể nhận response 200. Điều này **chưa chứng minh BOLA** nếu nội dung không phải dữ liệu của tenant B, hoặc API được thiết kế cho phép public access. Reviewer cần đối chiếu:
- Danh tính A và tenant A.
- Object B2 thực sự thuộc B.
- Expected authorization policy.
- Positive control A đọc A1, B đọc B2.
- Response body, cache headers, backend logs trong staging.
- Có leak hoặc side effect trái quyền thật không.

Burp giúp **ghi và kiểm HTTP**, nhưng **business oracle** do bài test xác định. Không gán một manual verification thành “Burp Scanner tự phát hiện” nếu không có alert tương ứng.

## 2. Nhận diện đúng sản phẩm và khả năng trước khi thiết kế tự động hóa

Hệ sinh thái Burp gồm các sản phẩm/edition có **mô hình sử dụng khác nhau**. Tên sản phẩm, giá bán, chức năng CI/API, độ mở rộng, khả năng xuất reports và điều khoản license thay đổi theo thời gian. Quyết định thực phải dựa trên **bản đang triển khai**, không phỏng đoán từ một hướng dẫn của edition khác.

### 2.1. Khung phân biệt ở mức nguyên tắc

| Khía cạnh | Community Edition | Professional | Burp Suite DAST / giải pháp doanh nghiệp |
| --- | --- | --- | --- |
| Trọng tâm | Kiểm thủ công/công cụ cơ bản | Kiểm thủ công chuyên sâu và scanner tùy license | Quản lý quét DAST cho nhiều tài sản/đội nhóm |
| Intercept/HTTP review | Có các chức năng proxy cơ bản | Có | Theo mô hình sản phẩm |
| Automated vulnerability scanner | **Không nên giả định có** | Có năng lực scanner theo edition/phiên bản | Có năng lực automated DAST theo cấu hình/license |
| Reports | Có thể cần tổng hợp manual hoặc xuất từ công cụ theo khả năng thực | Có workflow tạo báo cáo issues theo phiên bản | Có cơ chế báo cáo/quản lý findings theo triển khai |
| Headless CI/scan API | **Không mặc định có** | **Không mặc định có remote DAST scheduling API** chỉ vì có GUI scanner | Là nhóm sản phẩm cần kiểm API/CI scheduling/features thực tế |
| Central asset/scan management | Không phải mục tiêu chính | Thường local/analyst-centric | Được thiết kế cho team/DAST orchestration |
| Đường triển khai | Manual security review | Analyst-led testing và xuất report | Automated pipeline nếu API, license và permissions cho phép |

**Chú ý tên gọi:** Tài liệu cũ có thể nhắc *Burp Suite Enterprise Edition*; các dòng sản phẩm/tên mới có thể khác. Hãy kiểm chính xác **tên sản phẩm trong hợp đồng, license và tài liệu phiên bản**. Không coi những thuật ngữ cũ và mới luôn hoàn toàn tương đương về API.

### 2.2. Bảng câu hỏi xác định capability

Trước khi viết workflow, trả lời bằng evidence:
1. Tên sản phẩm, edition, version/build, platform hiện tại?
2. License còn hiệu lực; số concurrent scans/agents/targets được phép?
3. Có scanner automation hay chỉ proxy/manual testing?
4. Có API chính thức cho **start scan**, **get status**, **list issues**, **export report** không?
5. API authorization và role model là gì?
6. Có CLI/CI/CD integration được vendor hỗ trợ cho đúng bản không?
7. Có agent/worker/on-prem deployment hoặc cloud endpoint cần network access không?
8. Scan có cần manual configuration của context/auth/login sequences không?
9. Có metadata giúp map scan với **commit/image/build ID** không?
10. Report export cho phép định dạng nào, độ ổn định schema/version ra sao?
11. Có cách **cancel scan** và quan sát completion/failure trạng thái rõ?
12. Có thể cấu hình scan scope/exclusions/scan settings theo policy được phê duyệt không?
13. API quotas/rate limits và retention policies là gì?
14. Có cơ chế BChecks/custom checks, extension hoặc integration khác thực sự được cấp phép không?
15. Đội có quyền chạy DAST trên staging/target cụ thể chưa?

Nếu câu trả lời cho “API để start scan” là **không/unknown**, **không dựng một URL API tưởng tượng** rồi tuyên bố Burp tự động chạy trong CI. Hãy chọn workflow manual/assisted hoặc sản phẩm được hỗ trợ.

### 2.3. Câu hỏi chọn quy trình theo năng lực

```mermaid
flowchart TD
    A["Xác định Burp product/version/license"] --> B{"Có API/CI scan orchestration chính thức?"}
    B -- "Có và được cấp quyền" --> C["Pilot automated DAST với trusted runner"]
    B -- "Không/chưa rõ" --> D{"Có Burp Scanner với analyst supervision?"}
    D -- "Có" --> E["Manual/assisted scan + reviewed export"]
    D -- "Không" --> F["Manual proxy/repeater evidence + report"]
    C --> G["Integrity, scope, auth, risk policy, cleanup"]
    E --> G
    F --> G
    G --> H["Normalized findings + decision record"]
```

**Bản miễn phí không bị xem là vô dụng**: với manual verification và quyền scope rõ, analyst vẫn có thể tạo bằng chứng chất lượng. Tuy nhiên, nó không được trình bày như một scanner CI không có thật.

## 3. Khác biệt giữa xuất báo cáo và tích hợp pipeline

**Xuất báo cáo** là hành động lưu một snapshot của findings/evidence tại thời điểm kiểm. **Tích hợp CI** là quy trình tự kiểm tình trạng một build hoặc deployment, liên kết results với version, xác minh completion và đưa decision có thể audit.

| Tiêu chí | Báo cáo thủ công | Scan automation CI/CD |
| --- | --- | --- |
| Kích hoạt | Analyst/kiểm thử có lịch | Pipeline event, schedule, deployment gate |
| Evidence source | HTTP history, manual notes, scanner issues nếu có | Scan job ID, reports, execution metadata |
| Scope | Analyst xác định và ghi thủ công | Trusted scan config + versioned target inventory |
| Authentication | Analyst tự quản session hoặc test user | Managed secrets + healthcheck + rotation |
| Completion | Reviewer ghi lúc kết thúc | Poll task/job status; xử lý timeouts/errors |
| Report | Human-readable | Human + machine-readable nếu API/schema hỗ trợ |
| Triage | Người xác minh | Tự động ingest rồi human verify theo policy |
| Gate | Sign-off của AppSec/service owner | Trusted evaluator dựa trên dữ liệu đủ tin |
| Limitations | Không tự chạy lại cho mỗi commit | Phải quản runner, quotas, auth, cleanup |
| Failure mode | Evidence thiếu, nhầm build | Green gate giả khi API/parse không hoàn tất |

Một file `report.html` đẹp **không tự chứng minh** scanner đã chạy xong, đúng revision, đúng role hoặc đã quét mọi operation.

### 3.1. Ba mức trưởng thành

**Mức 1 — Manual evidence:** Analyst dùng Burp quan sát/test trong scope, tạo findings có proof và review. Kết quả gắn ticket/release, không có lời hứa automation.

**Mức 2 — Assisted reporting:** Một scanner/analyst xuất issues theo format được hỗ trợ; script **chuẩn hóa kết quả có kiểm soát** rồi tạo báo cáo/ticket. Tự động hóa ở **khâu xử lý báo cáo**, không tuyên bố tự khởi chạy scan nếu không có API.

**Mức 3 — Orchestrated DAST:** Sản phẩm/license hỗ trợ scheduling/API; pipeline được phép tạo scan target, chờ hoàn thành, lấy report, thực thi risk policy và cleanup.

Đừng diễn giải “có script xử lý XML” thành “Community Edition có khả năng Burp DAST full automation”.

## 4. Một báo cáo DAST cần trả lời những câu hỏi nào?

Một báo cáo nên giúp ít nhất bốn người:
- **Kỹ sư:** tìm đúng root cause, reproduction an toàn, fix và regression.
- **AppSec reviewer:** kiểm evidence, true/false positive, severity và scope.
- **Product/risk owner:** hiểu business impact và quyết định remediate/accept.
- **CI/platform owner:** biết scanner/report có đúng build/analysis và điều kiện gate không.

Tối thiểu báo cáo phải chỉ ra:
1. Đã kiểm ứng dụng/bản build nào?
2. Ai cho phép và ai thực hiện?
3. Trong thời gian nào, ở environment nào?
4. Những hosts, roles, routes, methods nào thực sự kiểm?
5. Dùng Burp sản phẩm/edition/version và chính sách scan nào?
6. Có phần nào chỉ manual, passive hoặc active?
7. Có những issues nào, confidence nào, risk gì?
8. Findings nào đã được review/confirmed?
9. Những vấn đề nào chưa thể xác nhận?
10. Có hạn chế do auth, side effects, network, version, edition không?
11. Evidence đã được che dữ liệu thế nào?
12. Sửa gì, ai chịu trách nhiệm, hạn nào và kiểm lại ra sao?

### 4.1. Báo cáo thiếu coverage rất dễ gây hiểu nhầm

Một nhóm xuất báo cáo 0 findings nhưng chỉ kiểm `/login` có thể tạo cảm giác an toàn giả cho API `/orders/**`. Hãy đặt **Scope & Coverage** cạnh Executive Summary, không giấu ở phụ lục.

### 4.2. Không chọn nội dung báo cáo chỉ theo số lượng alert

Một scanner có thể phát ra 30 raw issues cùng root cause, một analyst có thể xác minh thêm 2 lỗi business logic mà scanner không biết. Báo cáo cần cả:
- **Raw count** để theo dõi tải review.
- **Unique verified root causes** để phản ánh vấn đề thực.
- **Affected endpoints/roles** để phản ánh bề mặt.
- **Not tested / inconclusive** để phản ánh giới hạn.
- **Remediation status** để phản ánh công việc còn lại.

## 5. Cấu trúc báo cáo khuyến nghị

### 5.1. Trang tóm tắt

- Tên dịch vụ, môi trường và **artifact/commit identity**.
- Ngày/phạm vi quyền kiểm thử.
- Burp product/edition/version và loại workflow manual/auto.
- Mức coverage của host/operation/auth/role.
- Tổng raw findings, unique confirmed issues, FP/duplicates/pending.
- Số issues cần xử lý theo risk priority.
- Những giới hạn lớn (không test payment, scan auth fail...).
- Quyết định khuyến nghị và người chịu trách nhiệm.

### 5.2. Phương pháp và dữ liệu

- Target allowlist, excludes.
- Seed traffic/crawling và scan modes.
- Các tài khoản test, role/tenant được dùng.
- Rules/checks có mặt và mức coverage xác minh được.
- Timeouts, rate budget, scan completion.
- Cách xác minh TP/FP, business oracle.
- Cách nhóm issues thành root causes.
- Các manual tests và automated checks được tách riêng.
- Công cụ bổ sung (ZAP/Semgrep/CodeQL/API tests) nếu có.

### 5.3. Chi tiết từng finding

Mỗi finding nên có:
- Stable finding ID và root cause ID.
- Title và category/CWE khi có căn cứ.
- Asset, method, path, parameter hoặc component.
- Ngữ cảnh role/tenant và trạng thái ứng dụng.
- Tool-reported severity/confidence, **risk priority đã review**.
- Bằng chứng request/response **đã redaction**.
- Hướng xác minh an toàn, expected/actual behavior.
- Root cause và remediation guidance phù hợp.
- Verification status, reviewer, timestamp.
- Link ticket/commit/retest.
- Exception/accepted risk (nếu được duyệt, có thời hạn).

### 5.4. Phần kết và phụ lục

- Những operation không được test và lý do.
- Known gaps của scanner/edition/auth/crawl.
- Decision gate dựa trên evidence, không phải số alert.
- Kế hoạch sửa và retest.
- Bản raw report lưu an toàn, checksum/version.
- Thời hạn lưu, quyền xem, người tạo và người phê duyệt.

## 6. Phân biệt Risk, Confidence và Priority trong Burp report

Trong một số workflows/reporting của Burp, issues có thể có metadata **severity** và **confidence**. Tên/giá trị cụ thể phải đối chiếu version, không tự chuyển thang giữa sản phẩm.

- **Severity/Risk từ tool:** mức độ tác động mà rule đánh giá theo assumptions.
- **Confidence từ tool:** mức độ chắc chắn của dấu hiệu theo phương pháp phát hiện.
- **CVSS (nếu có):** hệ thống điểm với phiên bản/vector/context riêng, không suy từ severity label.
- **Business priority:** quyết định của tổ chức theo exposure, dữ liệu, khả năng khai thác, control bù, SLA.
- **Triage status:** finding đã xác minh, sai, không áp dụng, trùng hoặc chưa kết luận.

### 6.1. Vì sao High không tự đồng nghĩa Critical trong policy?

Một alert về cấu hình HTTP có thể được Burp gắn mức High theo rule, nhưng để đánh giá risk cần:
- Endpoint public hay internal?
- Dữ liệu nào bị ảnh hưởng?
- Xác thực và authorization thực?
- Control bù trên proxy/network?
- Có exploitable path trong deployment?
- Có ghi nhận từ test độc lập?

**Không được hạ severity tùy tiện để qua gate**, nhưng cũng không nên dùng raw severity như chân lý duy nhất.

### 6.2. Vì sao confidence thấp không phải “bỏ qua”?

Confidence thấp có thể là **nghi vấn cần xác minh**, nhất là nếu asset nhạy cảm. Nếu chưa có bằng chứng loại trừ, ghi `INCONCLUSIVE` với owner và deadline; không tự đổi thành `FALSE_POSITIVE` chỉ vì một reviewer chưa tái hiện được.

## 7. Mẫu một finding đủ bằng chứng

Giả sử ứng dụng học tập có endpoint chỉ thuộc staging:

```yaml
# Mẫu dữ liệu nội bộ, KHÔNG phải Burp-native report schema.
finding:
  id: "DAST-TRAINING-001"
  source: "burp-manual-or-scanner-recorded-explicitly"
  run_id: "run-2026-training-001"
  root_cause_id: "RC-ORDER-OWNER-001"

  target:
    service: "orders-api"
    environment: "isolated-staging"
    image_digest: "record-actual-image-digest"
    operation: "GET /api/orders/{id}"
    role: "buyer-a-test"
    tenant: "synthetic-tenant-a"

  weakness:
    category: "Broken object-level authorization"
    cwe: "CWE-639"
    tool_severity: "record-if-provided"
    tool_confidence: "record-if-provided"
    reviewed_priority: "P1"
    priority_reason: "other-tenant-order-data"

  verification:
    state: "CONFIRMED"
    oracle: "buyer A must not read B order"
    positive_control: "buyer A may read A1"
    negative_control: "buyer A must not read B2"
    observed_behavior: "synthetic B2 data appeared in A response"
    reviewer: "appsec-reviewer"
    evidence_ref: "restricted-redacted-evidence-location"

  remediation:
    approach: "enforce object ownership in service/query layer"
    owner: "orders-service-team"
    retest: "A1 allowed, B2 denied, list/export covered"
    ticket: "TRAINING-ISSUE-001"
```

Một bản ghi có `CONFIRMED` chỉ hợp lệ khi **bằng chứng thật đã được reviewer kiểm**. Trong ví dụ trên, các tên reviewer, run ID và kết luận là **dữ liệu giả cho học tập**, không chứng nhận đã thực hiện test nào.

### 7.1. Bằng chứng request/response tối thiểu

Không cần đính nguyên bearer token hoặc response chứa thông tin khách hàng. Một evidence record có thể giữ:
- HTTP method + normalized path/asset ID dạng giả.
- Test principal/tenant (không phải credential).
- Expected authorization result.
- Actual status và **đoạn response đã mask** đủ chứng minh chênh lệch.
- Request correlation ID (nếu không chứa secret).
- Target image/branch, thời điểm.
- Link raw evidence trong kho hạn chế truy cập nếu cần.

**Không đăng payload hoặc dữ liệu thật chỉ để làm báo cáo hấp dẫn.**

## 8. Báo cáo phải có “kết quả âm” và “chưa kiểm” đúng nghĩa

Sự khác biệt giữa:
- **`NO_FINDING_IN_TESTED_SCOPE`:** đã kiểm đúng phạm vi, không tìm thấy vấn đề theo những checks đã chạy.
- **`AUTH_COVERAGE_GAP`:** scanner chỉ thấy redirect/login.
- **`NOT_TESTED_SAFETY_CONSTRAINT`:** không quét payment hoặc DELETE vì side effect.
- **`SCANNER_UNAVAILABLE`:** edition hoặc license không cho scan tự động.
- **`ANALYSIS_INCOMPLETE`:** timeout/cancel/query/report lỗi.
- **`TRIAGE_PENDING`:** có findings chưa xác minh.
- **`CLEANUP_INCOMPLETE`:** tài nguyên/tài khoản còn sót sau scan.
- **`UNSUPPORTED_CHECK`:** scanner/rule không kiểm được lớp vấn đề.

Các trạng thái này **không được ghi là 0 vulnerabilities** một cách thiếu giải thích.

### 8.1. Một câu kết luận tốt

> “Trong phiên kiểm thử được cấp phép, chúng tôi kiểm các operations GET của buyer A trên staging image X. Các yêu cầu xem dữ liệu của tenant khác được kiểm bằng fixture A/B; các operations thanh toán và xuất dữ liệu không được active scan. Có hai findings đã xác minh và ba nghi vấn cần review. Không đưa ra kết luận về các routes ngoài scope.”

### 8.2. Một câu kết luận không đủ điều kiện

> “Burp đã kiểm xong ứng dụng, không còn lỗ hổng.”

Câu này thiếu scope, phương pháp, auth, scan status, giới hạn và evidence. Đặc biệt, **không có report issues không chứng minh ứng dụng an toàn**.

## 9. Tạo báo cáo khi dùng Community Edition hoặc kiểm thử hoàn toàn thủ công

Với một phiên bản **không có scanner tự động được cấp phép**, mục tiêu là tạo **bằng chứng thủ công có cấu trúc**. Không nên tuyên bố hệ thống “đã hoàn tất automated DAST” chỉ vì analyst dùng Proxy/Replayer.

### 9.1. Quy trình thủ công có thể kiểm toán

1. Xác nhận **permission/scope**, môi trường và accounts.
2. Ghi product/edition/version, thời gian và danh tính analyst.
3. Ghi source commit và staging image nếu biết.
4. Dựng danh sách operations cần kiểm từ API spec/route inventory.
5. Tạo session bằng test accounts, seed dữ liệu giả.
6. Quan sát requests qua Burp Proxy trong phạm vi đã duyệt.
7. Với nghi vấn, kiểm lại bằng **Repeater trong sandbox** và positive/negative controls.
8. Ghi expected/actual behavior; tránh replay POST/DELETE nếu không có quyền.
9. Chuẩn hóa findings vào form/report nội bộ; gắn HTTP evidence đã redaction.
10. Xác minh với service owner và AppSec reviewer.
11. Tạo remediation ticket/retest cases, giữ lịch sử và scope limitations.
12. Revoke temporary test credentials và dọn fixtures.

### 9.2. Tại sao không nên đưa toàn bộ HTTP history vào báo cáo?

HTTP history chứa cả request không liên quan issue, có thể có:
- Cookies, `Authorization` và CSRF tokens.
- Email, địa chỉ, user IDs, payment details.
- Responses từ host/tenant ngoài scope.
- Internal headers, API keys, backend stack information.
- Payloads/attachments quá lớn.
- Tài khoản của analyst hoặc session đã hết hạn nhưng vẫn nhạy cảm.

Báo cáo nên dùng **evidence đã lựa chọn** và che dữ liệu, không xuất toàn bộ proxy traffic gửi qua ticket.

### 9.3. Manual coverage là gì?

Ghi chính xác:
- Những method/path được gọi.
- Account/role dùng.
- Những assertions đã kiểm.
- Request/response samples.
- Những routes chưa thấy.
- Những test được bỏ vì side effects hoặc thiếu quyền.
- Thời gian và version.

Manual verification có thể tìm BOLA hoặc workflow bug mà scanner tổng quát không tự phát hiện; nhưng **không cung cấp scan-completion status tự động** theo một job ID nếu workflow không có scanner job.

## 10. Báo cáo từ Professional: khả năng tạo issue report và giới hạn

**Burp Suite Professional** hỗ trợ analyst trong kiểm thử và thường có **Burp Scanner** theo sản phẩm/license. Các bản Professional có thể cung cấp workflow tạo báo cáo từ scanner issues với **các định dạng như HTML/XML** tùy phiên bản/chức năng. Tuy nhiên:
- UI, template, evidence fields và export format có thể đổi theo bản.
- Không giả định mọi install có tất cả export types.
- Không giả định XML từ Professional có schema giống API kết quả từ Burp Suite DAST.
- Không giả định mỗi Burp issue đã được analyst xác minh.
- Không giả định quá trình xuất report hoàn tất đồng nghĩa scan coverage đủ.
- Không giả định Professional GUI có REST API tạo remote scans/CI integrations như dòng sản phẩm DAST.

### 10.1. Quy trình tạo báo cáo có supervision

1. Chọn **đúng project/session và target scope**.
2. Xác minh scan/crawl state và auth context.
3. Chỉ chọn issues thuộc run/release cần báo cáo.
4. Review issues để loại duplicate/NA có evidence.
5. Ghi severity/confidence đúng nguyên bản.
6. Chọn định dạng report có sẵn trong bản đang dùng.
7. Review report preview để chắc không lộ secret hoặc hostname ngoài scope.
8. Export vào vị trí an toàn.
9. Đính kèm **metadata bổ sung** không có trong report (commit, image, coverage, approval, limitations).
10. Tạo summary/risk decision và phê duyệt.
11. Chuyển issues vào tracker bằng workflow được phép.
12. Retest và so root cause sau fix, không chỉ file line.

### 10.2. HTML là cho người; machine data cần hợp đồng schema

HTML thuận tiện cho stakeholder nhưng thường khó parse ổn định vì:
- CSS/layout/template đổi.
- Tên headings/labels thay.
- Một issue có nhiều locations.
- Evidence có HTML-escaping.
- Severity/confidence mapping không chuẩn.
- Một report có thể thiếu job metadata.

Nếu edition có XML hoặc format machine-readable phù hợp, nên **giữ raw export** và tạo **adapter có version/schema tests**. Tuy nhiên, chỉ xem export data đáng tin khi nguồn là **chính file đã được xuất trong run** và scan integrity đã được xác minh.

### 10.3. Không tự tìm cách “headless” Professional bằng macro thiếu kiểm soát

Điều khiển UI desktop bằng macro/automation không được hỗ trợ chính thức có thể:
- Chọn sai target scope.
- Lấy report từ tab khác.
- Không biết scanner job còn chạy hay không.
- Lộ API session/token.
- Kẹt ở dialog hoặc UI update.
- Phụ thuộc desktop đang mở.
- Không có API idempotency hoặc audit.

Nếu tổ chức cần tự động hóa DAST quy mô lớn, hãy đánh giá **sản phẩm/gói được thiết kế cho orchestration**, hoặc dùng công cụ có automation interface phù hợp như **ZAP** theo policy. Không coi một macro là equivalent với API của Burp Suite DAST.

## 11. Burp Suite DAST: tự động hóa khi đúng sản phẩm và quyền

Một tổ chức sử dụng **Burp Suite DAST** (hoặc nền tảng DAST doanh nghiệp có quyền/API tương ứng) có thể triển khai workflow điều phối:
- Định nghĩa assets/sites/targets được phê duyệt.
- Quản lý scan configurations và schedules theo khả năng sản phẩm.
- Thiết lập authentication và scope.
- Khởi tạo scans theo lịch hoặc trigger từ CI, nếu API hỗ trợ.
- Lấy job IDs, trạng thái tiến trình, kết quả.
- Triage issues trên console hoặc qua API/export.
- Gửi findings vào issue tracker/SIEM/reporting.
- Kết hợp với quality gate policy của tổ chức.

**Không có một endpoint cố định áp dụng cho mọi bản.** Hãy lấy tên API, auth scheme, resource model và sample commands từ **tài liệu chính thức của đúng phiên bản/tenant** rồi thử trong sandbox.

### 11.1. Những năng lực cần đánh giá trước khi mua/thiết kế CI

| Capability | Vì sao cần |
| --- | --- |
| Create/update target | Chạy đúng staging host, không đụng production |
| Create/start scan | CI trigger khi release candidate được deploy |
| Get scan status | Biết queued/running/failed/completed chính xác |
| Fetch issues/export | Tạo machine-readable findings và human report |
| Associate build metadata | Gắn scan với commit/image/branch |
| Cancel scan | Dừng khi SLA/side-effect budget bị vi phạm |
| Credential management | Không lộ token/password trong config |
| API permissions | CI runner chỉ có quyền cần thiết |
| Rate/concurrency quotas | Tránh quét đồng thời quá sức staging |
| Site/scan configuration | Policy được duyệt và versioned |
| Webhooks/callbacks nếu có | Giảm polling và cải thiện event handling |
| Retention/audit | Biết ai xem/sửa/acknowledge findings |
| API pagination/versioning | Không bỏ issues ở trang tiếp |
| Error/status semantics | Phân biệt failed, partial, zero findings |

Nếu một capability thiếu, thiết kế **fallback có giải thích**, không tự gán khả năng đó cho sản phẩm.

### 11.2. Không đồng nhất “scheduled scan” và “release gate”

Scheduled scan chạy mỗi đêm có thể hữu ích cho trending, nhưng release build sáng nay có thể khác image scan tối qua. Nếu dùng để chặn release:
- Ràng kết quả với **immutable deployment/image identity**.
- Có scan window hợp lý.
- Không reuse result khi target/image đã thay.
- Có acceptance policy về scan completeness.
- Quy định liệu nightly result có được dùng cho PR không.
- Báo khi re-scan vì config/auth thay đổi.

Một report “latest” có thể là báo cáo **cũ nhất về mặt áp dụng cho release** nếu ứng dụng liên tục deploy.

## 12. Phân loại workflow theo “khả năng công cụ” thay vì hãng công cụ

Một bảng thiết kế gợi ý:

| Điều kiện thực tế | Workflow khả thi | Mức tự động hóa có thể tuyên bố |
| --- | --- | --- |
| Community, chỉ manual Proxy/Repeater | Analyst evidence + standardized report | Reporting/triage, **không automated scanner** |
| Professional với scanner nhưng không có orchestration API | Analyst-led scan, issue export, signed report | Partial reporting automation |
| Burp Suite DAST có API/start/status/export | Trusted pipeline orchestration | Automated DAST nếu cấu hình/scan hoàn tất |
| DAST API không hỗ trợ target tagging | Wrapper giữ out-of-band mapping + immutable artifact ID | Tự động có giới hạn, cần provenance bổ sung |
| Tool export chỉ HTML | Human review + adapter có schema tests (nếu cần) | Không nên hard-rely vào HTML scraping |
| API không cho cancel scan | Hạn chế bằng network/lease/gateway và runbook | Automation phải có safety controls độc lập |
| Scanner không hỗ trợ business oracle | Manual/API integration tests | Complementary coverage |
| Không có quyền scan target | **Không scan** | Không có kết quả hợp lệ |

### 12.1. Một architecture có thể phát triển dần

```mermaid
flowchart LR
    A["Source & image build"] --> B["Deploy isolated staging"]
    B --> C["Trusted run manifest & auth"]
    C --> D{"Burp edition/API capability"}
    D -- "Manual/Pro assisted" --> E["Analyst scan & reviewed export"]
    D -- "DAST API supported" --> F["CI starts authorized scan"]
    F --> G["Poll completed status + download reports"]
    E --> H["Normalize and redact"]
    G --> H
    H --> I["Validate provenance, coverage, integrity"]
    I --> J["Triage + deduplicate root causes"]
    J --> K["Trusted policy evaluator"]
    K --> L["Human-readable report + release decision"]
    M["Semgrep / CodeQL / ZAP / API tests"] --> J
```

Đường từ manual sang CI có thể chỉ tự động từ bước **ingest report** trở đi. Đừng dùng cùng nhãn `scanner_complete=true` cho các luồng không có scanner job.

## 13. Chuẩn hóa định dạng báo cáo: raw evidence và normalized records

Không được làm mất thông tin nguồn khi chuyển đổi format. Dùng hai tầng:

1. **Raw source artifact**: HTML/XML/JSON hoặc object export do Burp thực tạo, lưu restricted và gắn source/version/digest.
2. **Normalized finding model**: schema nội bộ có field kiểm soát để kết hợp tools và làm ticket/gate.

### 13.1. Tại sao cần hai tầng?

Khi adapter xuất lỗi, giữ raw artifact giúp:
- Kiểm có bao nhiêu issues thật.
- So labels severity/confidence.
- Điều tra parser version/regression.
- Chứng minh evidence không bị chỉnh sửa.
- Chạy lại normalization có review.
- Tránh parser bỏ qua unknown fields rồi báo 0 findings.

**Không lưu raw HTTP evidence không giới hạn**. Raw report vẫn cần data protection và retention đúng mức.

### 13.2. Một schema normalized có provenance

```json
{
  "schema_version": "training-normalized-v1",
  "run": {
    "run_id": "dast-lab-29",
    "tool": "Burp Suite",
    "product_edition": "record-real-edition",
    "tool_version": "record-real-version",
    "run_mode": "manual-or-automated",
    "source_revision": "record-commit",
    "target_image_digest": "record-image",
    "scope_revision": "approved-scope-v1",
    "scan_completed": false
  },
  "finding": {
    "source_finding_id": "record-native-id-if-available",
    "normalized_id": "DAST-29-001",
    "root_cause_id": "RC-29-001",
    "title": "Example security finding",
    "category": "record-if-supported",
    "cwe": null,
    "severity_raw": "record-original-label",
    "confidence_raw": "record-original-label",
    "business_priority": null,
    "verification_status": "INCONCLUSIVE",
    "asset": "GET /api/example",
    "role": "synthetic-user-a",
    "evidence_ref": "restricted-redacted-location",
    "reviewer": null,
    "remediation_owner": null
  }
}
```

Đây là **schema do bài học đề xuất**, không phải Burp Suite API JSON hay SARIF. Các field `scan_completed=false` và `INCONCLUSIVE` nêu rõ ví dụ chưa chạy/xác minh.

### 13.3. Adapter không nên biến missing fields thành “an toàn”

Nếu raw export thiếu severity, scanner status hoặc source revision:
- Không bịa `severity=Low`.
- Không bịa `scan_completed=true`.
- Không bịa timestamp/target build.
- Không tự loại finding chỉ vì không map CWE được.
- Ghi `UNKNOWN/UNMAPPED` và chuyển sang human review hoặc integrity blocker.
- Giữ source ID và schema version.
- Báo thống kê dropped/unmapped records.

Một converter **“parse không được thì trả []”** là lỗi an ninh nghiêm trọng trong automated quality gate.

## 14. XML, HTML và machine-readable exports: chọn theo mục đích

Các định dạng được hỗ trợ thay theo edition/version. Giả sử bản Professional cho phép xuất HTML và XML từ một tập issues:

| Định dạng | Phù hợp | Nguy cơ |
| --- | --- | --- |
| HTML | Báo cáo cho stakeholder, đọc remediation | Dễ lộ embedded evidence, khó parse ổn định |
| XML | Chuẩn hóa theo parser/schema riêng | Các element/encoding/schema đổi, XXE nếu parser cấu hình sai |
| JSON từ API (nếu hỗ trợ) | Automation ingest/job state | Pagination/auth/version drift |
| CSV (nếu workflow hỗ trợ) | Tracking triage summary | Mất evidence/nested locations; CSV formula injection nếu mở bằng spreadsheet |
| PDF được chuyển đổi hợp lệ | Ký/archival human report | Không phải source data để scoring |
| SARIF qua adapter | Hợp nhất code scanning theo hệ thống tiêu thụ | **Không giả định Burp native SARIF**; mất semantics runtime nếu mapping sai |

### 14.1. XML parsing phải an toàn

Một parser dùng trong CI không được cho XML external entities tự tải file/network chỉ để đọc report. Chỉ nhận report từ nguồn tin cậy, đặt size limit, tắt entity resolution, kiểm encoding, schema và số lượng issues.

**Không phụ thuộc vào XML structure do bạn tưởng tượng**. Đọc schema thực từ Burp version, viết golden fixtures của chính output đó và test adapter.

### 14.2. CSV formula injection trong báo cáo

Nếu một finding title/URL/path chứa chuỗi bắt đầu bằng `=`, `+`, `-` hoặc `@`, một spreadsheet app có thể hiểu thành công thức. Khi export CSV cho người mở trong spreadsheet:
- Có chính sách neutralize formula-like cells.
- Lưu raw string trong artifact restricted riêng nếu cần.
- Kiểm encoding và control characters.
- Không để attacker-controlled response thành spreadsheet formula được thực thi.

Dù bài này không yêu cầu tạo file bảng tính, đây là rủi ro **khi xuất dữ liệu DAST** chứa input/URL ngoài kiểm soát.

## 15. Chuẩn hóa severity không được biến tool label thành CVSS

Một pipeline có Burp, ZAP, Semgrep và CodeQL không nên làm như sau:

> Burp “High” = ZAP “High” = Semgrep “ERROR” = CodeQL “security severity 9.0”.

Đó là các hệ thống metadata/rules khác nhau. Có thể tạo **policy mapping nội bộ**, nhưng phải có:
- Rule classification và nguồn phát hiện.
- Business asset exposure.
- Lớp data bị ảnh hưởng.
- Exploitability và evidence.
- Existing controls.
- CVSS version/vector nếu thực sự áp dụng.
- Reviewer và policy version.
- Unknown/unsupported mappings.

### 15.1. Ma trận triage mẫu

| Source | Raw field | Normalized field | Lưu ý |
| --- | --- | --- | --- |
| Burp issue | Severity / confidence (khi có) | Raw + priority pending review | Không tự khẳng định exploitability |
| ZAP | Risk / confidence | Raw + priority pending review | Different scale/contexts |
| Semgrep | Rule severity/metadata | Raw + source applicability | Source pattern khác runtime |
| CodeQL | Query metadata/SARIF | Raw + code path review | Dataflow chưa tự xác nhận runtime |
| Manual API test | Expected/actual policy | Confirmed business weakness nếu oracle đầy đủ | Không phải auto-scanner result |

### 15.2. Tại sao normalization có thể phá hỏng quyết định?

Nếu adapter map “unknown” thành Low và gate chỉ chặn High/Critical, những finding mới thuộc loại chưa nhận diện **vượt cổng**. Nếu adapter map mọi thứ thành Critical, đội bị noise không xử lý nổi. Cần:
- Mapping explicit theo source/version.
- Test unknown values.
- Default **REVIEW/INCOMPLETE** cho unsupported types.
- Theo dõi raw vs normalized distributions.
- Không hạ priority bằng sửa một file do PR tự kiểm.

## 16. DAST scan bất đồng bộ: submission không phải completion

Trong các hệ thống quét theo API, một request thành công để tạo job thường chỉ có nghĩa **scan được ghi nhận/đưa vào hàng đợi**, chưa có nghĩa đã kiểm xong target.

Một workflow chuẩn phải tách:
- **SUBMITTED:** request tạo scan đã được tiếp nhận.
- **QUEUED:** job đang chờ worker/resources.
- **RUNNING:** scanner đang kiểm và có thể tạo traffic.
- **COMPLETED:** quét hoàn tất theo semantics API.
- **FAILED:** tool/backend lỗi, kết quả không đủ.
- **CANCELLED:** job bị hủy; cần cleanup và coverage assessment.
- **TIMED_OUT:** không có completion hợp lệ trong SLA.
- **PARTIAL:** có evidence một phần nhưng thiếu scope/stages.
- **UNKNOWN:** trạng thái không map được, không tự coi complete.

Tên status thực từ API có thể khác. Bài học dùng tên trên cho **state machine nội bộ**; **không phải Burp DAST API enum chính thức**.

### 16.1. State machine

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> QUEUED
    SUBMITTED --> RUNNING
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    QUEUED --> CANCELLED
    RUNNING --> TIMED_OUT
    COMPLETED --> REPORT_VALIDATION
    REPORT_VALIDATION --> TRIAGE
    REPORT_VALIDATION --> INVALID_REPORT
    TRIAGE --> GATE_DECISION
    FAILED --> INVESTIGATION
    CANCELLED --> CLEANUP
    TIMED_OUT --> STOP_AND_CLEANUP
```

**Cơ chế xử lý thực phải đối chiếu API version**, đặc biệt có những states thành công nhưng còn hậu xử lý report, hoặc kết quả scan có error/coverage gap dù task đã kết thúc.

### 16.2. Quy tắc tránh “green gate” giả

Không viết logic:

```python
# Phản ví dụ: KHÔNG dùng trong CI.
response = submit_scan()
if response.get("ok"):
    print("Security scan passed!")
```

Một API trả HTTP 200/201/202 khi tạo scan thành công chỉ nói **lệnh submit thành công**. Phải chờ trạng thái cuối, download results hợp lệ và kiểm report/coverage/risk policy.

### 16.3. Không polling vô hạn

Khi có API status:
- Xác định overall deadline và retry budget.
- Dùng khoảng poll/backoff phù hợp API rate limit.
- Xử lý 429/5xx/network errors rõ ràng.
- Phân biệt request timeout và scan timeout.
- Không gửi start-scan mới sau mỗi poll fail.
- Liên kết mỗi poll với **scan ID** của run.
- Không log bearer token/API key.
- Nếu deadline hết, yêu cầu cancel khi sản phẩm hỗ trợ và **ngắt traffic độc lập** nếu cần.
- Trả `ANALYSIS_INCOMPLETE` cho gate; không tự tính zero findings.

## 17. Idempotency và race conditions khi CI tự chạy DAST

Một pipeline có thể restart job, webhook được gửi lại, hoặc workflow bị re-run. Nếu mọi lần retry đều tạo scan mới:
- Target bị quét song song không dự kiến.
- Session/fixture bị dùng chung.
- Tăng request load và chi phí.
- Report của run A bị ghép nhầm vào build B.
- Một scan hoàn tất cũ được đọc thành scan mới.
- Cleanup của run trước xóa tài nguyên run sau.

### 17.1. Định danh chạy

Một `evaluation_run_id` nên gắn:
- Repository, branch/PR, commit SHA.
- Build artifact/image digest.
- Deployment namespace.
- Target/site ID được phê duyệt.
- Trusted scan policy revision.
- Burp product/version/API integration adapter version.
- Role/identity fixture set.
- Scanner job/scan ID từ API (nếu có).
- Thời điểm bắt đầu/kết thúc.
- CI workflow/run attempt.
- Cleanup lease ID.

### 17.2. Idempotent start: thiết kế ngoài API nếu cần

Nếu API hỗ trợ idempotency key thì dùng theo tài liệu chính thức. Nếu không, orchestrator nên:
1. Dùng **trusted durable store** giữ mapping `run_id → scan_id`.
2. Acquire lock/lease theo target và scan policy.
3. Kiểm job hiện tại trước khi tạo job mới.
4. Tạo scan đúng một lần trong lease.
5. Ghi scan ID atomically hoặc có reconciliation logic.
6. Sau network failure, kiểm tồn tại job trước khi retry.
7. Khi completed/cancelled, giải phóng lease và xác nhận cleanup.

Không lưu mapping trong một file mutable của PR rồi dùng làm authority. **Không giả định Burp DAST API có endpoint tìm theo idempotency key** nếu chưa kiểm.

### 17.3. Race giữa deploy và quét

Nếu staging deployment thay image khi scanner đang chạy:
- Scan có thể kiểm cả hai versions.
- Report không có một identity đáng tin.
- Risk gate có thể nhầm findings đã sửa.
- Auth/session có thể thay.
- Coverage bị ngắt giữa chừng.

Cách xử lý:
- Mỗi run có ephemeral staging namespace/image immutable.
- Hoặc giữ deployment lock cho toàn scan.
- Xác minh image digest ở đầu và cuối.
- Nếu target drift, báo `TARGET_CHANGED_DURING_SCAN`, không dùng PASS.

## 18. Tích hợp CI theo edition: các mẫu workflow không nên trộn

### 18.1. Manual/Professional workflow

Một pipeline có thể:
- Tự build và deploy staging.
- Chạy SAST/automated API regressions.
- Tạo một **security review request** cho analyst dùng Burp.
- Chờ **human sign-off** kèm report đã kiểm và run metadata.
- Không tuyên bố Burp auto-scan cho mỗi PR.
- Chỉ release khi human approval/conditions đã được thỏa thuận.
- Lưu report restricted, không public artifact.

Cơ chế approval có thể nằm ở môi trường CI, issue tracker hoặc release management system. **Không dùng một file text do PR thay đổi để giả chữ ký AppSec**.

### 18.2. Burp Suite DAST API workflow (nếu capability được xác minh)

Một trusted runner có thể:
1. Deploy staging image có digest.
2. Lấy approval và scan policy từ trusted registry.
3. Kiểm target/scope/auth và egress limit.
4. Gọi API chính thức của Burp Suite DAST để tạo scan.
5. Lưu scan ID, request/response metadata (không giữ token trong logs).
6. Poll/webhook trạng thái cho đến khi terminal.
7. Xác minh stages, auth, reachable operations và completion.
8. Download báo cáo qua API format được hỗ trợ.
9. Kiểm response/schema/pagination và đối chiếu issue counts.
10. Redact, normalize và preserve raw artifact restricted.
11. Triage findings và mapping risk policy.
12. Cleanup test assets/tokens, revoke gateway lease.
13. Báo verdict có scope/limitations; FAIL/REVIEW khi thiếu bằng chứng.

**Không đặt một endpoint cứng kiểu `/api/v1/scans` vào tài liệu rồi tự tuyên bố đó là Burp API.** Endpoint, phương thức xác thực và JSON schema phải được lấy từ tài liệu của **đúng sản phẩm/bản**.

### 18.3. Không có API? Tích hợp ở tầng báo cáo

Nếu Professional cho phép xuất issue XML bằng workflow manual, vẫn có thể:
- Đặt folder/kho upload report restricted.
- Đòi analyst cung cấp source revision và scope.
- Kiểm file size, parser schema, hash và antivirus theo quy trình.
- Tạo tickets/summary từ normalized fields.
- Dùng manual approval làm release condition.
- Retest theo lịch.

Điều này có ích nhưng là **reporting automation**, không được gắn nhãn “unattended Burp Scanner CI integration”.

## 19. Pseudocode API adapter: cố ý không có endpoint vendor

Đoạn mã dưới đây mô tả **contract cho một adapter**. Các phương thức `start_scan`, `get_status`, `download_report` là **interface do đội tự thiết kế**, không có nghĩa Burp thật có tên method/endpoint này.

```python
# Sơ đồ giả lập: không chạy, không gọi mạng, không phải Burp SDK.
from dataclasses import dataclass
from typing import Protocol, Mapping, Any


@dataclass(frozen=True)
class ScanRequest:
    run_id: str
    target_id: str
    expected_image_digest: str
    trusted_policy_revision: str


class AuthorizedBurpAdapter(Protocol):
    def start_scan(self, request: ScanRequest) -> str:
        """Return a vendor scan ID after authorized submission."""
        ...

    def get_status(self, scan_id: str) -> Mapping[str, Any]:
        """Return a source-specific status payload."""
        ...

    def download_report(self, scan_id: str) -> bytes:
        """Download source report with the vendor's supported format."""
        ...

    def cancel_scan(self, scan_id: str) -> None:
        """Cancel if the product/API supports it."""
        ...


def orchestrate(
    adapter: AuthorizedBurpAdapter,
    request: ScanRequest,
    trusted_registry,
    scan_monitor,
):
    # Pseudocode only. Real code needs polling, backoff, deadline,
    # auth refresh, telemetry, report parser and cleanup.
    if not trusted_registry.approved(request):
        return "BLOCK_UNAUTHORIZED"

    scan_id = adapter.start_scan(request)
    trusted_registry.record_scan_id(request.run_id, scan_id)

    # The fact that a scan ID exists does NOT prove completion.
    return "SCAN_SUBMITTED_NOT_YET_EVALUATED"
```

### 19.1. Bất biến khi triển khai adapter thật

- Không khởi tạo scan nếu không có scope approval.
- Không trả PASS sau submit.
- Không ghi secrets vào log/exceptions.
- Không dùng URL arbitrary được cung cấp bởi PR.
- Không suy default `status=COMPLETED` từ thiếu field.
- Không bỏ qua unknown terminal status.
- Không để pagination/partial response mất issues.
- Không kết luận scan clean nếu report export lỗi.
- Không dùng report của build/scan khác.
- Không cho user/role không được phép override policy.
- Không tự tăng scan concurrency vì retry.

### 19.2. Tại sao pseudocode cố ý dừng ở SUBMITTED?

Bất đồng bộ và API semantics khác nhau theo edition. Một mẫu “chạy được” nhưng bịa endpoint sẽ nguy hiểm hơn một contract rõ giới hạn. Khi triển khai thật, lấy tài liệu API chính thức và viết **integration tests trên sandbox** trước khi dùng cho release gate.

## 20. Healthcheck xác thực trước khi chạy DAST

Ngay cả Burp DAST có API đầy đủ vẫn có thể **không kiểm được endpoint** nếu:
- Credential hết hạn.
- SSO/MFA flow chưa cấu hình.
- CSRF token sai.
- Role không được vào handler.
- Session bám sang account khác.
- Application đổi login route.
- Scanner nhận login page 200 thay vì dữ liệu API.
- Target đã đổi image/config.

### 20.1. Positive/negative controls

Với ứng dụng `orders-api`:
1. Buyer A đăng nhập test và gọi `GET /api/me`, xác nhận principal A/tenant A.
2. Buyer A đọc order A1 (positive).
3. Buyer B đọc order B2 (positive).
4. Buyer A thử đọc B2 (negative); expected deny theo policy.
5. Kiểm body không có B2 và cache không leak.
6. Ghi session health và CSRF state.
7. Dừng scan nếu A→A1 cũng bị deny vì harness lỗi.
8. Không dùng admin user để có “full coverage” nếu không có phê duyệt.

### 20.2. Scan coverage cần nhiều trạng thái

| Trạng thái | Nghĩa |
| --- | --- |
| Listed | Operation trong API spec/target inventory |
| Discovered | Burp biết URL/operation |
| Reached | Request vào đúng handler với auth hợp lệ |
| Tested | Quy tắc/kiểm thử đã thực hiện theo plan |
| Alerted | Tool tạo finding |
| Verified | Reviewer xác minh đúng/sai theo oracle |

**Discovered ≠ tested**; có trong sitemap hoặc request history không chứng minh scanner đã kiểm đầy đủ.

### 20.3. BOLA không nên gán cho auto-scanner nếu không có oracle

Nếu analyst dùng Burp Repeater với A/B object IDs và tìm ra data leak, ghi `finding_origin=manual-authorization-test`. Đừng tự gán `origin=BurpScanner` nếu scanner không tự đưa cảnh báo/không có evidence ấy.

## 21. Scan settings, active test và kiểm soát tác động

Burp Suite có thể gửi nhiều request thăm dò khi active scanning. Trước khi auto-scan hoặc manual replay, cần:
- Quyền scan đúng target.
- Staging cô lập, synthetic data.
- Không dùng payment/email/webhook thật.
- Route/method/role allowlist.
- Exclude dangerous operations.
- Input-vector constraints khi được hỗ trợ.
- Request rate, concurrency và total budget.
- Stop-on-error/side-effect policy.
- Test accounts có least privilege.
- Cleanup lease/TTL và incident contact.
- Ghi limitation cho các routes không kiểm.

### 21.1. Ví dụ phân loại operation

| Operation | Risk khi auto-scan | Kế hoạch |
| --- | --- | --- |
| `GET /api/products` | DB load/caching | Bounded targeted checks nếu read-only được xác minh |
| `GET /api/orders/{id}` | Data privacy/BOLA | Auth A/B oracle, bounded scan |
| `POST /api/orders` | Tạo orders | Exclude generic active; integration test với fixture |
| `POST /api/payments/charge` | Financial | Không scan nếu chưa mock/approval |
| `POST /api/exports` | Queue fan-out | Fake worker + dedicated test |
| `DELETE /api/admin/users/{id}` | Destructive | Exclude automatic scans |
| `GET /logout` | Session mutation | Tránh spider/replay tự động |
| `GET /api/health` | Low cost | Passive/limited active trong budget |

**HTTP GET không tự bảo đảm không có side effect**. Một GET có thể tạo export, làm cache churn hoặc kích hoạt workflow ở thiết kế sai.

### 21.2. “Scan timeout” không thay network stop

Nếu runner CI cancel, Burp DAST scan ở môi trường khác có thể tiếp tục chạy. Cần:
- API cancel nếu có và được phép.
- Gateway chặn requests khi lease hết.
- Token credentials có TTL.
- Independent cleanup/reconciler.
- Monitoring requests và side effects.
- Runbook liên hệ owner.

Một report có findings thật từ scan đã bị hủy vẫn cần triage; **không được dùng phần report thiếu để chấm release PASS**.

## 22. Hard limits và safety: policy không chỉ nằm trong Burp UI

Một policy scan phải được enforce bởi nhiều thành phần:

| Control | Nơi có thể thực hiện | Cần xác minh |
| --- | --- | --- |
| Host/port allowlist | Trusted orchestrator + network | Không request sang third party |
| Route/method allowlist | Gateway/API proxy | Chặn writes/destructive endpoints |
| Request budget | Gateway/load-balancer | Actual request count, not estimated |
| Rate/concurrency | Gateway + scan settings | Service không quá tải |
| Auth scope | Test identity provider | Không dùng admin/production credentials |
| Data isolation | Ephemeral staging | Không truy cập dữ liệu thật |
| External side effects | Fake payment/email/webhook | Không phát delivery thật |
| Scanner cancel | Product API/console nếu hỗ trợ | Scan ID thực sự dừng |
| Runner cancellation | CI controls | Không để daemon/scan chạy ngoài kiểm soát |
| Cleanup | TTL/reconciler/owner tags | Không còn test assets sau scan |
| Report redaction | Secure processing pipeline | Không lộ token/PII/HTTP bodies |
| Evidence provenance | Trusted registry/attestation | Đúng image/run/config/policy |

### 22.1. Ngưỡng dừng

Ví dụ (phải điều chỉnh theo baseline thật):
- Requests vượt budget của run.
- 5xx tăng liên tục hoặc p95 latency vượt mức được duyệt.
- Account bị lockout hoặc SSO login storm.
- DB connection pool/queue backlog quá ngưỡng.
- Request tới host/operation ngoài scope.
- Phát sinh payment, email, webhook thật.
- Xuất hiện unexpected write.
- Scanner không còn auth hợp lệ.
- Target image đổi giữa scan.
- Có dấu hiệu leak token/PII trong report.

**Một request duy nhất** vẫn có thể gây sự cố không chấp nhận, dù tổng requests dưới cap. Khi có safety breach: dừng, containment, bảo toàn bằng chứng, incident handling và cleanup; không tiếp tục scan chỉ để đủ thống kê.

## 23. Quality gate nhiều lớp: kết quả DAST không chỉ là “High count = 0”

Một gate cho release cần tối thiểu ba quyết định riêng:
1. **Integrity gate:** Có thực sự chạy đúng scan trên đúng artifact, hoàn tất đủ scope và báo cáo hợp lệ?
2. **Governance/safety gate:** Scope, policy, identity, quyền, quotas và exceptions có được phê duyệt không?
3. **Finding gate:** Những findings đã xác minh/đang review có vi phạm ngưỡng rủi ro release không?

Một hệ thống có thể có **0 High findings** nhưng không đạt integrity vì scanner không đăng nhập, hoặc không đạt safety vì quét nhầm production.

### 23.1. Bảng quyết định

| Integrity | Safety/governance | Findings | Verdict |
| --- | --- | --- | --- |
| Hoàn tất/đúng scope | Đạt | Không blocking theo policy | `PASS_WITH_SCOPE` |
| Hoàn tất/đúng scope | Đạt | Có blocking | `BLOCK_FINDINGS` |
| Partial/unknown | Đạt hoặc unknown | 0 visible | `BLOCK_INCOMPLETE` |
| Hoàn tất | Policy trái phép | Bất kỳ | `BLOCK_POLICY_INTEGRITY` |
| Hoàn tất | Có side effects/out-of-scope | Bất kỳ | `SAFETY_INCIDENT_STOP` |
| Report không hợp lệ | Đạt | Không tính được | `BLOCK_INVALID_REPORT` |
| Auth session không đến handler | Đạt | 0 visible | `BLOCK_AUTH_COVERAGE` |
| Hoàn tất | Đạt | Unreviewed potentially blocking issue | `TRIAGE_PENDING` |
| Hoàn tất | Cleanup không đủ | Bất kỳ | `BLOCK_CLEANUP_INCOMPLETE` |

**Sự kiện có findings đã xác minh** và **việc release phải dừng** có thể xảy ra đồng thời; phải lưu cả hai. Một fail do scanner outage không phải xác nhận có vulnerability, nhưng cũng không phải giấy phép nói hệ thống sạch.

### 23.2. Gate không được tự đọc một trường `pass=true` trong PR

Trusted evaluator phải lấy:
- API scan state từ nguồn được phép.
- Scan/job/run ID đã map vào CI build.
- Target image digest từ deployment controller.
- Profile/scope revision từ policy registry.
- Request counts/safety status từ gateway.
- Normalized findings từ parser đã kiểm schema.
- Triage/accepted-risk approvals từ authority độc lập.
- Cleanup completion từ reconciler.

Không tin một JSON/YAML trong source PR tự khai `approved=true` hay `scan_complete=true`.

### 23.3. Quality gate có thể dùng báo cáo manual không?

Có thể đặt **manual approval gate** cho release, nhưng đó là **human-controlled security sign-off**. Nó khác với automated scanner gate:
- Có reviewer và approval identity.
- Có report/target revision.
- Có SLA retest và expiry.
- Có quy định khi report quá cũ.
- Không giả “tự động scan trên mỗi PR” khi chưa thực hiện.

## 24. Phân biệt “đã thấy issue” với “đã xác minh issue”

Một danh sách Burp issues cần quy trình triage:
1. Đối chiếu issue với target/source revision và scan mode.
2. Đọc mô tả rule và evidence.
3. Kiểm method/path, parameter, content type, principal.
4. Kiểm business behavior/source if needed.
5. Tái hiện bằng **safe fixtures/requests** trong phạm vi cho phép.
6. Phân loại `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `DUPLICATE` hoặc `INCONCLUSIVE`.
7. Ghi root cause và affected operations.
8. Xác định impact, priority, owner và deadline.
9. Tạo remediation và retest oracle.
10. Reviewer độc lập phân xử bất đồng.

### 24.1. False positive không phải “không tái hiện ngay”

Có thể do:
- Auth hết hạn.
- Không có cùng test data/feature flag.
- WAF/proxy chặn một tình huống khác.
- Browser context thay đổi.
- Parameter được encode bởi frontend.
- Issue chỉ xảy ra ở state sau login.
- Report đến từ image cũ.
- Scanner evidence chưa đủ hoặc vulnerability thật có control bù.

Nếu chưa chắc, giữ `INCONCLUSIVE` và nêu verification plan. Đừng tự xem unavailable evidence là FP để giảm số issue.

### 24.2. Các trạng thái không nên ép vào binary true/false

| Status | Cách giải thích | Có thể đưa vào gate thế nào? |
| --- | --- | --- |
| CONFIRMED | Có weakness đã xác minh | Theo risk priority và SLA |
| FALSE_POSITIVE | Evidence chứng minh rule sai ở path này | Giữ audit, test rule/adapter |
| NOT_APPLICABLE | Không thuộc artifact/deployment đang xét | Ghi version/assumptions và tái đánh giá khi thay |
| DUPLICATE | Cùng root cause với issue khác | Link root cause; đừng đóng nhầm affected route |
| INCONCLUSIVE | Chưa có chứng cứ kết luận | Triage pending hoặc block khi High impact possible |
| ACCEPTED_RISK | Có approval hợp lệ, expiry và rationale | Theo policy, không tự chấp nhận vĩnh viễn |
| REMEDIATED | Root cause đã được sửa | Đòi retest verified, không chỉ “developer said fixed” |

### 24.3. “Accepted risk” không phải false positive

Một lỗi thật được risk owner chấp nhận có thời hạn vẫn là **lỗi thật**. Nếu đổi trạng thái thành FP, metric precision và backlog sẽ méo, đồng thời làm mất audit khi exception hết hạn.

## 25. Duplicate findings: chuẩn hóa theo root cause và bề mặt

Một lỗi “thiếu owner check” có thể xuất hiện:
- Trên `GET /orders/{id}`.
- Trên `GET /orders/{id}/export`.
- Qua `GraphQL order(id:)`.
- Dưới nhiều principals.
- Từ manual Repeater và một scanner issue.
- Từ ZAP/API regression.

**Đếm hai hướng song song:**
- **Unique root causes** để xác định remediation.
- **Affected entrypoints/roles** để xác minh phạm vi leak và regression.

Nếu chỉ giữ một dòng “BOLA vulnerability”, có thể quên export vẫn leak sau khi sửa REST GET.

### 25.1. Fingerprinting và migration

Một fingerprint có thể dựa:
- CWE/weakness class.
- Service/component/route template.
- Rule/query/source type.
- Root cause location.
- Parameter/input vector.
- Role/tenant context.
- Deployment scope.
- Reviewer mapping.

Không dùng mỗi `URL + line number` vì line numbers dễ đổi và parameter query có thể chứa dữ liệu nhạy cảm. Một issue trên nhiều URLs có thể cần nhiều retest cases.

### 25.2. Không tự loại duplicate vì tool khác cũng báo

Nếu Burp và ZAP cùng báo missing `HttpOnly` ở một session cookie, đó có thể là **một issue** với **hai nguồn evidence**. Giữ hai source references và đối chiếu:
- Cùng cookie name/domain/path?
- Cùng target image?
- Cùng auth route?
- Cùng proxy behavior?
- Cùng remediation owner?

Nếu khác cookies hoặc host thì có thể là **hai vấn đề** dù rule title giống.

## 26. Liên kết Burp với Semgrep, CodeQL và ZAP không làm mất ngữ nghĩa

Module `DEVSECOPS_SAST_DAST` yêu cầu nhìn cả source và ứng dụng đang chạy. Một hệ thống findings thống nhất có thể:
- Nhận **Semgrep**: source pattern/taint rule với location.
- Nhận **CodeQL**: query/dataflow path với source/sink.
- Nhận **Burp**: HTTP evidence, manual/automated web findings tùy edition.
- Nhận **ZAP**: active/passive runtime alerts.
- Nhận **API regression**: expected/actual role/object/state.
- Nhận **SCA**: dependency/advisory applicability.

### 26.1. Ví dụ mapping một weakness

Một code path tạo SQL query từ request parameter:
- Semgrep báo rule ở `SearchRepository`.
- CodeQL báo source→sink qua `SearchController` đến database call.
- Burp Professional scanner/analyst có nghi vấn runtime ở `GET /search`.
- ZAP có một alert tương tự hoặc không.

Sau xác minh, có thể map cùng root cause `RC-SQL-001`; nhưng phải giữ:
- Mỗi tool's raw finding ID.
- Scope/commit/image.
- Evidence, confidence.
- Detected vs not detected.
- Số entrypoints thực ảnh hưởng.
- Retest ownership.

**Không tính mỗi alert là một vulnerability độc lập**, cũng không xóa evidence phụ vì “đã dedup”.

### 26.2. Trường hợp Burp tìm vấn đề mà SAST không báo

Ví dụ missing runtime cookie flag do reverse proxy:
- Burp/ZAP quan sát `Set-Cookie` thực.
- Source backend không quyết định final header.
- SAST có thể chỉ cho gợi ý config.
- Fix có thể nằm ở proxy/ingress.

Đây là **giá trị bổ sung của DAST**, không chứng minh SAST vô dụng.

### 26.3. Trường hợp SAST tìm vấn đề mà Burp không báo

CodeQL thấy unsafe source→sink trong một feature path chưa deploy ở staging. Burp không reached path, nên không có alert. Cần ghi:
- Source finding có evidence.
- Runtime applicability chưa được xác minh.
- DAST coverage gap vì feature flag.
- Remediation/test plan theo release context.

**Không dùng “Burp report sạch” để tự đóng một SAST finding có bằng chứng.**

### 26.4. Cộng điểm coverage sai cách

Nếu Burp 12 issues, ZAP 8 và Semgrep 25, không kết luận “tìm 45 lỗ hổng”. Có thể có duplicates, FP, distinct weakness classes và không cùng ground truth. Đánh giá:
- Unique confirmed root causes.
- Coverage tăng thêm của từng kỹ thuật.
- Critical classes vẫn chưa kiểm.
- Triage/maintenance cost.
- Scan safety và reproducibility.

## 27. Bảo vệ report: redaction, quyền truy cập và retention

Một DAST report có thể chứa thông tin nhạy cảm hơn source findings vì nó ghi **request/response runtime**.

### 27.1. Nội dung cần che

- Authorization headers, session cookies, CSRF tokens.
- API keys, login passwords, secrets/refresh tokens.
- Customer names, email, phone, address và identifiers.
- Internal hostnames/path nhạy cảm theo policy.
- Full request bodies chứa business/private data.
- Raw response excerpts có tài khoản/financial data.
- Webhook URLs mang secret.
- Evidence ngoài scope (third-party sites, tenant khác).

### 27.2. Chiến lược tối thiểu hóa

1. Thu chỉ dữ liệu cần cho oracle.
2. Dùng account/test fixture giả thay PII thật.
3. Che raw logs trước khi upload ticket.
4. Giữ raw evidence trong kho restricted với retention ngắn khi cần.
5. Tách report public-ish tóm tắt với private evidence.
6. Quản lý quyền đọc theo project/need-to-know.
7. Dùng hashing/digests cho integrity, tránh log secret trong checksum inputs hiển thị.
8. Kiểm parser/export không vô tình lưu raw HTTP từ source.
9. Tạo quy trình xóa/revoke nếu report leak.
10. Ghi evidence custody/approver khi phục vụ audit.

### 27.3. Redaction bằng regex đơn giản không đủ

Một token có thể nằm:
- Header với casing khác nhau.
- Cookies trong `Set-Cookie`.
- JSON body lồng nhiều lớp.
- URL query/fragment.
- Multipart upload.
- HTML report chứa encoded data.
- Base64 hoặc escape sequences.

Nên dùng **schema-aware redaction** khi có cấu trúc, thêm detectors/negative tests và sampling review. Nếu không thể che an toàn, **không upload raw artifact lên hệ thống ít bảo vệ**.

### 27.4. Bảo vệ integrity của bản report

- Ghi hash của artifact sau export/redaction theo quy trình trusted.
- Gắn run ID, target artifact digest, parser version.
- Bảo vệ against tampering.
- Phân biệt raw restricted với normalized/redacted reports.
- Không cho PR sửa severity/approved status thông qua một file kết quả tự tạo.
- Khi report bị chỉnh sau triage, lưu revision/audit chứ không ghi đè nguồn.

## 28. Report ingestion: giới hạn kích thước, parser và hostile content

Một Burp report có thể chứa **dữ liệu từ ứng dụng đang kiểm**; nội dung HTTP request/response đó có thể bị người khác kiểm soát. Khi xây pipeline ingest:
- Giới hạn kích thước file/response.
- Chỉ chấp nhận format đã allowlist.
- Phân biệt text, HTML, XML, JSON.
- Không dùng `eval`/deserialize object không an toàn.
- Không execute HTML/JS của report trong hệ thống privileged.
- XML parser tắt external entities.
- Sanitize text trước rendering vào dashboard.
- Kiểm Unicode/encoding bất thường.
- Không tải URLs liên kết trong evidence tự động.
- Kiểm số issues và phân trang.
- Quarantine report không hợp lệ.

### 28.1. Không để một issue title trở thành command

Một issue title/URL có thể chứa shell metacharacters. Không làm:
- Ghép vào shell command không escape.
- Dùng làm file path không canonicalize.
- Gửi vào HTML bằng innerHTML không escape.
- Gửi vào SQL command bằng string concatenation.
- Hiển thị như spreadsheet formula khi xuất CSV.

**Báo cáo là dữ liệu không tin cậy**, ngay cả khi xuất từ một scanner được công ty sử dụng, vì một số nội dung đến từ target/request.

### 28.2. Giữ unknown findings

Nếu parser không hiểu issue type mới:
- Lưu raw source.
- Đưa `UNMAPPED_RULE` hoặc `REVIEW_REQUIRED`.
- Không tự vứt đi finding.
- Không coi count=0 khi parse lỗi.
- Báo lỗi adapter/compatibility trước gate.
- Có test khi nâng Burp version/export format.

## 29. Bản ghi quyết định: nguồn lực và quyền phê duyệt

Một DAST report tốt chỉ ra **quyết định và owner**, không chỉ issue list.

| Nhóm vai trò | Trách nhiệm |
| --- | --- |
| Security analyst | Xác minh finding, ghi safe evidence, remediation |
| AppSec owner | Quản policy severity/triage/scan quality |
| Service owner | Business impact, fix owner, xác nhận scope |
| Platform/CI owner | Pipeline, runner, secrets, provenance, cleanup |
| DAST platform admin | API permissions, sites, scan configurations |
| Risk approver | Duyệt accepted risk theo phạm vi/thời hạn |
| Auditor | Kiểm lịch sử, nguồn chứng cứ và exceptions |

### 29.1. Phân quyền để tránh “sửa policy cho gate xanh”

Người mở PR có lỗi security không nên được:
- Tự mở rộng exclusions và mark policy approved.
- Tự hạ severity mapping.
- Tự ghi accepted-risk approval.
- Tự thay root scan ID để dùng report cũ.
- Tự sửa file scanner JSON trước ingest.
- Tự cấp scanner admin token cho untrusted workflow.

Ngược lại, việc AppSec yêu cầu xem báo cáo không đồng nghĩa AppSec có quyền tự phê duyệt rủi ro kinh doanh của mọi service. **Tách trách nhiệm và dấu vết**.

### 29.2. Exception có thời hạn

Một accepted-risk record nên có:
- Finding/root cause ID.
- Scope, environment, affected artifact.
- Business impact và mitigating controls.
- Requested-by và approver khác.
- Approval timestamp và expiry.
- Điều kiện mở lại (asset exposure đổi, code đổi, version nâng).
- Retest/monitoring obligations.
- Link đến quyết định có thẩm quyền.

Khi hết hạn, exception không được tự tiếp tục làm gate PASS.

## 30. Báo cáo mức điều hành và báo cáo kỹ thuật cần khác nhau

**Executive summary** hướng tới quyết định:
- Số issue **đã xác minh** theo business priority.
- Những lớp rủi ro còn mở.
- Scope và coverage limitations quan trọng.
- Trạng thái remediation.
- Tình hình readiness/release risk.
- Điểm cần quyết định và deadline.

**Technical findings** hướng tới khắc phục:
- HTTP request/response sau redaction.
- Root cause, affected endpoint/role.
- Verification oracle.
- CWE hoặc technical category.
- Reproduction trong sandbox có kiểm soát.
- Fix advice và code ownership.
- Retest status/commit.

### 30.1. Một tóm tắt điều hành mẫu

> “Đợt kiểm staging `orders-api` theo scope A đã xác minh ba root causes: một object authorization và hai input-handling/configuration issues. Một finding được đề xuất xử lý trước release, hai finding được giao remediation theo SLA. Các POST payment/export không nằm trong generic active scope và đã được kiểm bằng integration tests riêng. Kết luận chỉ áp dụng cho image và roles được ghi trong phụ lục; ba nghi vấn còn chờ review.”

Các số là **ví dụ đào tạo**, không phải kết quả kiểm thật. Không viết “25 issues” mà không cho biết 25 raw alerts hay 25 root causes đã xác minh.

## 31. Retest sau remediation: xác minh root cause đã đóng

Một việc thường bị bỏ quên là **đóng finding bằng ticket status** thay vì retest.

### 31.1. Quy trình retest

1. Ghi root cause và affected operations.
2. Developer sửa code/config/proxy.
3. Build artifact mới có commit/image identity rõ.
4. Unit/integration regression tests chạy trong pipeline riêng.
5. DAST retest trong staging hợp lệ với cùng oracle/scope hoặc phạm vi được phê duyệt cập nhật.
6. Dùng test accounts/fixture đúng state.
7. Kiểm **expected behavior an toàn**; ví dụ A→A1 allowed, A→B2 denied.
8. Xác minh các entrypoints khác cùng root cause.
9. Ghi report mới và link issue history.
10. Đóng finding chỉ sau khi owner/reviewer xác nhận điều kiện phù hợp.

### 31.2. Không lấy “finding biến mất” làm điều kiện đủ

Finding có thể biến mất vì:
- Scanner không đăng nhập.
- Rule bị tắt.
- API route không reached.
- Input vector bị exclude.
- Report parser lỗi.
- Target image khác.
- Scan timeout.
- Severity filter chỉ giữ một subset.

Do đó retest phải có **coverage integrity và positive controls**. Một report rỗng nhưng không có evidence test endpoint **không chứng minh đã sửa lỗi**.

## 32. Lab Python offline: chuẩn hóa report mà không đánh rơi findings

Lab này **không đọc báo cáo thật từ Burp, không gọi API, không truy cập network và không chạy scanner**. Nó dùng **schema đào tạo nội bộ** để minh họa:
- Không chấp nhận report sai schema.
- Không im lặng bỏ issues thiếu ID.
- Không biến severity lạ thành Low.
- Không đếm duplicate như root cause mới.
- Không coi false positive/unknown là confirmed.
- Không coi report rỗng là hợp lệ nếu thiếu thông tin run.
- Có thể tính tổng raw, confirmed, triage pending và unique roots **sau khi validation**.

### 32.1. Dữ liệu thử nội bộ

```json
{
  "schema_version": "training-report-v1",
  "run_id": "dast-lab-29",
  "source": "Burp-reviewed-export",
  "issues": [
    {
      "id": "issue-1",
      "root_cause": "RC-1",
      "severity": "High",
      "verification": "CONFIRMED"
    },
    {
      "id": "issue-2",
      "root_cause": "RC-1",
      "severity": "High",
      "verification": "DUPLICATE"
    },
    {
      "id": "issue-3",
      "root_cause": "RC-2",
      "severity": "Medium",
      "verification": "INCONCLUSIVE"
    }
  ]
}
```

Đây **không phải Burp native JSON**. Một adapter thực cần map format sản phẩm được hỗ trợ sang schema nội bộ, rồi thực hiện validation độc lập với scan status.

### 32.2. Mô hình parse/normalize

```python
# training_burp_report.py
# Python >= 3.10; standard library only.
from dataclasses import dataclass
import unittest


KNOWN_SEVERITIES = frozenset(
    {"High", "Medium", "Low", "Information"}
)
KNOWN_STATES = frozenset(
    {"CONFIRMED", "FALSE_POSITIVE", "DUPLICATE", "INCONCLUSIVE"}
)


@dataclass(frozen=True)
class Finding:
    issue_id: str
    root_cause: str
    raw_severity: str
    normalized_severity: str
    verification: str


@dataclass(frozen=True)
class ReportSummary:
    run_id: str
    raw_alerts: int
    confirmed_issue_records: int
    unique_confirmed_roots: int
    duplicate_records: int
    false_positive_records: int
    inconclusive_records: int
    unmapped_severities: int
    findings: tuple[Finding, ...]


def validate_report(payload: object) -> ReportSummary:
    if not isinstance(payload, dict):
        raise ValueError("report must be object")

    if payload.get("schema_version") != "training-report-v1":
        raise ValueError("unsupported internal schema")

    run_id = payload.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("missing run ID")

    raw_issues = payload.get("issues")
    if not isinstance(raw_issues, list):
        raise ValueError("missing issues list")

    findings: list[Finding] = []
    ids: set[str] = set()
    confirmed_roots: set[str] = set()

    for raw in raw_issues:
        if not isinstance(raw, dict):
            raise ValueError("issue must be object")

        issue_id = raw.get("id")
        root = raw.get("root_cause")
        severity = raw.get("severity")
        status = raw.get("verification")

        if not isinstance(issue_id, str) or not issue_id.strip():
            raise ValueError("issue without stable ID")

        if issue_id in ids:
            raise ValueError("duplicate issue ID")
        ids.add(issue_id)

        if not isinstance(root, str) or not root.strip():
            raise ValueError("missing root-cause mapping")

        if not isinstance(severity, str) or not severity.strip():
            raise ValueError("missing raw severity")

        if status not in KNOWN_STATES:
            raise ValueError("unknown verification state")

        normalized = (
            severity if severity in KNOWN_SEVERITIES else "UNMAPPED"
        )

        findings.append(Finding(
            issue_id, root, severity, normalized, status
        ))

        if status == "CONFIRMED":
            confirmed_roots.add(root)

    return ReportSummary(
        run_id=run_id,
        raw_alerts=len(findings),
        confirmed_issue_records=sum(
            x.verification == "CONFIRMED" for x in findings
        ),
        unique_confirmed_roots=len(confirmed_roots),
        duplicate_records=sum(
            x.verification == "DUPLICATE" for x in findings
        ),
        false_positive_records=sum(
            x.verification == "FALSE_POSITIVE" for x in findings
        ),
        inconclusive_records=sum(
            x.verification == "INCONCLUSIVE" for x in findings
        ),
        unmapped_severities=sum(
            x.normalized_severity == "UNMAPPED" for x in findings
        ),
        findings=tuple(findings),
    )


def issue(
    issue_id="i1", root="RC-1",
    severity="High", state="CONFIRMED",
):
    return {
        "id": issue_id,
        "root_cause": root,
        "severity": severity,
        "verification": state,
    }


def report(issues=None, run_id="run-1"):
    return {
        "schema_version": "training-report-v1",
        "run_id": run_id,
        "issues": [] if issues is None else issues,
    }


class ReportValidationTests(unittest.TestCase):
    def test_one_confirmed_finding(self):
        summary = validate_report(report([issue()]))
        self.assertEqual(summary.raw_alerts, 1)
        self.assertEqual(summary.unique_confirmed_roots, 1)

    def test_duplicate_does_not_add_root_cause(self):
        summary = validate_report(report([
            issue("i1", "RC-1", state="CONFIRMED"),
            issue("i2", "RC-1", state="DUPLICATE"),
        ]))
        self.assertEqual(summary.raw_alerts, 2)
        self.assertEqual(summary.unique_confirmed_roots, 1)
        self.assertEqual(summary.duplicate_records, 1)

    def test_two_confirmed_same_root_count_once(self):
        summary = validate_report(report([
            issue("i1", "RC-1"),
            issue("i2", "RC-1"),
        ]))
        self.assertEqual(summary.confirmed_issue_records, 2)
        self.assertEqual(summary.unique_confirmed_roots, 1)

    def test_false_positive_not_confirmed(self):
        summary = validate_report(report([
            issue(state="FALSE_POSITIVE"),
        ]))
        self.assertEqual(summary.unique_confirmed_roots, 0)
        self.assertEqual(summary.false_positive_records, 1)

    def test_inconclusive_not_confirmed(self):
        summary = validate_report(report([
            issue(state="INCONCLUSIVE"),
        ]))
        self.assertEqual(summary.unique_confirmed_roots, 0)
        self.assertEqual(summary.inconclusive_records, 1)

    def test_unmapped_severity_kept_for_review(self):
        summary = validate_report(report([
            issue(severity="VendorNewLevel"),
        ]))
        self.assertEqual(summary.unmapped_severities, 1)
        self.assertEqual(
            summary.findings[0].raw_severity, "VendorNewLevel"
        )
        self.assertEqual(
            summary.findings[0].normalized_severity, "UNMAPPED"
        )

    def test_reject_missing_issue_id(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(issue_id="")]))

    def test_reject_missing_root_cause(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(root="")]))

    def test_reject_missing_raw_severity(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(severity="")]))

    def test_reject_unknown_verification_status(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(state="MAGIC_APPROVED")]))

    def test_reject_duplicate_issue_ids(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue("same"), issue("same")]))

    def test_reject_missing_issues_field(self):
        with self.assertRaises(ValueError):
            validate_report({
                "schema_version": "training-report-v1",
                "run_id": "run-1",
            })

    def test_reject_wrong_schema(self):
        raw = report([issue()])
        raw["schema_version"] = "unknown"
        with self.assertRaises(ValueError):
            validate_report(raw)

    def test_reject_missing_run_id(self):
        with self.assertRaises(ValueError):
            validate_report(report(run_id=""))

    def test_reject_non_object_issue(self):
        with self.assertRaises(ValueError):
            validate_report(report(["invalid"]))

    def test_empty_issue_list_is_valid_structure_only(self):
        summary = validate_report(report([]))
        self.assertEqual(summary.raw_alerts, 0)
        # Completion and target coverage are checked by a separate gate.
        self.assertEqual(summary.unique_confirmed_roots, 0)


if __name__ == "__main__":
    unittest.main()
```

Nếu người học lưu file trong **lab riêng**, có thể chạy:

```bash
python -m unittest -v training_burp_report
```

**Không chạy code trong STEP 4.** Test mô phỏng **16 cases**, và parser chỉ hiểu schema đào tạo, không phải XML/JSON native của Burp. Muốn triển khai thực cần:
- Thông số/schema export của đúng edition/version.
- Bảo vệ parser XML/JSON và size limit.
- Mapping source issue IDs, content/evidence fields.
- Authenticated download/retention.
- Security review cho unknown severity/status.
- Mô hình root-cause matching thực tế.
- Validation từ scan/integrity gate độc lập.
- Unit/contract tests trên sanitized genuine export fixtures.
- Pagination/duplicates/incomplete API response handling.

### 32.3. Tại sao report([]) không có nghĩa scan sạch?

`validate_report(report([]))` chỉ chứng minh **cấu trúc nguồn đào tạo có mảng issues rỗng**. Nó chưa biết:
- Run đã thực sự bắt đầu?
- Scanner edition có năng lực scan?
- Auth có hợp lệ?
- Scope thực sự reached?
- Report đã lấy hết pages?
- Tool có timeout không?
- Policy có bị thay?
- Có suppressions không?

Đó là nhiệm vụ của **gate ở lab tiếp theo**.

## 33. Lab Python offline: phân biệt manual sign-off với automated DAST gate

Lab thứ hai chỉ tính **quyết định từ evidence giả**, không gọi Burp API, không tạo scan và không chạy CI thật.

Có hai chế độ rõ:
- `MANUAL`: không đòi API start/status nhưng **bắt buộc human approval**, scope/evidence và report integrity.
- `AUTOMATED`: bắt buộc có API capability được xác minh, scan started, terminal success, coverage và full report download.

### 33.1. Gate function

```python
# training_burp_gate.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class Evidence:
    mode: str
    authorized: bool
    trusted_policy: bool
    correct_target: bool
    valid_report: bool
    evidence_redacted: bool
    scope_covered: bool
    cleanup_complete: bool
    safety_breach: bool
    blocking_findings: Optional[int]
    high_risk_review_pending: bool
    human_signoff: bool
    api_capability_verified: bool
    scan_started: bool
    terminal_scan_success: bool
    all_pages_downloaded: bool


def decision(e: Evidence) -> str:
    if e.safety_breach:
        return "SAFETY_INCIDENT_STOP"

    if not e.authorized or not e.trusted_policy:
        return "BLOCK_GOVERNANCE"

    if not e.correct_target:
        return "BLOCK_TARGET_MISMATCH"

    if e.mode not in {"MANUAL", "AUTOMATED"}:
        return "BLOCK_UNKNOWN_MODE"

    if e.mode == "AUTOMATED":
        if not e.api_capability_verified:
            return "BLOCK_UNSUPPORTED_AUTOMATION"
        if not e.scan_started or not e.terminal_scan_success:
            return "BLOCK_SCAN_INCOMPLETE"
        if not e.all_pages_downloaded:
            return "BLOCK_REPORT_INCOMPLETE"

    if e.mode == "MANUAL" and not e.human_signoff:
        return "BLOCK_HUMAN_SIGNOFF_REQUIRED"

    if not e.scope_covered:
        return "BLOCK_SCOPE_COVERAGE"

    if not e.valid_report or not e.evidence_redacted:
        return "BLOCK_REPORT_INTEGRITY"

    if e.blocking_findings is None or e.blocking_findings < 0:
        return "BLOCK_UNKNOWN_FINDINGS"

    if e.high_risk_review_pending:
        return "TRIAGE_PENDING"

    if not e.cleanup_complete:
        return "BLOCK_CLEANUP_INCOMPLETE"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    if e.mode == "MANUAL":
        return "HUMAN_APPROVED_WITH_SCOPE"

    return "AUTOMATED_PASS_WITH_VERIFIED_SCOPE"


def valid_evidence(**changes) -> Evidence:
    fields = dict(
        mode="AUTOMATED",
        authorized=True,
        trusted_policy=True,
        correct_target=True,
        valid_report=True,
        evidence_redacted=True,
        scope_covered=True,
        cleanup_complete=True,
        safety_breach=False,
        blocking_findings=0,
        high_risk_review_pending=False,
        human_signoff=False,
        api_capability_verified=True,
        scan_started=True,
        terminal_scan_success=True,
        all_pages_downloaded=True,
    )
    fields.update(changes)
    return Evidence(**fields)


class BurpGateTests(unittest.TestCase):
    def test_complete_automated_can_pass(self):
        self.assertEqual(
            decision(valid_evidence()),
            "AUTOMATED_PASS_WITH_VERIFIED_SCOPE",
        )

    def test_manual_with_signoff_can_approve(self):
        e = valid_evidence(
            mode="MANUAL", human_signoff=True,
            api_capability_verified=False,
            scan_started=False, terminal_scan_success=False,
            all_pages_downloaded=False,
        )
        self.assertEqual(decision(e), "HUMAN_APPROVED_WITH_SCOPE")

    def test_manual_without_signoff_blocks(self):
        self.assertEqual(
            decision(valid_evidence(mode="MANUAL", human_signoff=False)),
            "BLOCK_HUMAN_SIGNOFF_REQUIRED",
        )

    def test_auto_without_api_capability_blocks(self):
        self.assertEqual(
            decision(valid_evidence(api_capability_verified=False)),
            "BLOCK_UNSUPPORTED_AUTOMATION",
        )

    def test_auto_submitted_but_not_complete_blocks(self):
        self.assertEqual(
            decision(valid_evidence(terminal_scan_success=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_auto_not_started_blocks(self):
        self.assertEqual(
            decision(valid_evidence(scan_started=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_report_pagination_incomplete_blocks(self):
        self.assertEqual(
            decision(valid_evidence(all_pages_downloaded=False)),
            "BLOCK_REPORT_INCOMPLETE",
        )

    def test_wrong_target_blocks(self):
        self.assertEqual(
            decision(valid_evidence(correct_target=False)),
            "BLOCK_TARGET_MISMATCH",
        )

    def test_unauthorized_scope_blocks(self):
        self.assertEqual(
            decision(valid_evidence(authorized=False)),
            "BLOCK_GOVERNANCE",
        )

    def test_untrusted_policy_blocks(self):
        self.assertEqual(
            decision(valid_evidence(trusted_policy=False)),
            "BLOCK_GOVERNANCE",
        )

    def test_safety_incident_always_stops(self):
        self.assertEqual(
            decision(valid_evidence(safety_breach=True)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_invalid_report_blocks(self):
        self.assertEqual(
            decision(valid_evidence(valid_report=False)),
            "BLOCK_REPORT_INTEGRITY",
        )

    def test_unredacted_evidence_blocks(self):
        self.assertEqual(
            decision(valid_evidence(evidence_redacted=False)),
            "BLOCK_REPORT_INTEGRITY",
        )

    def test_scope_missing_blocks(self):
        self.assertEqual(
            decision(valid_evidence(scope_covered=False)),
            "BLOCK_SCOPE_COVERAGE",
        )

    def test_unknown_findings_not_zero(self):
        self.assertEqual(
            decision(valid_evidence(blocking_findings=None)),
            "BLOCK_UNKNOWN_FINDINGS",
        )

    def test_negative_count_invalid(self):
        self.assertEqual(
            decision(valid_evidence(blocking_findings=-1)),
            "BLOCK_UNKNOWN_FINDINGS",
        )

    def test_pending_review_is_not_pass(self):
        self.assertEqual(
            decision(valid_evidence(high_risk_review_pending=True)),
            "TRIAGE_PENDING",
        )

    def test_cleanup_incomplete_blocks(self):
        self.assertEqual(
            decision(valid_evidence(cleanup_complete=False)),
            "BLOCK_CLEANUP_INCOMPLETE",
        )

    def test_confirmed_blocking_findings_block(self):
        self.assertEqual(
            decision(valid_evidence(blocking_findings=2)),
            "BLOCK_FINDINGS",
        )

    def test_unknown_mode_rejected(self):
        self.assertEqual(
            decision(valid_evidence(mode="UNKNOWN")),
            "BLOCK_UNKNOWN_MODE",
        )


if __name__ == "__main__":
    unittest.main()
```

Nếu người học lưu file trong lab riêng:
```bash
python -m unittest -v training_burp_gate
```

**Các test trên chưa chạy trong STEP 4.** Đoạn mẫu có **20 tests**, tất cả input đều là giả. Nó **không đủ dùng làm một production security gate** vì những boolean có thể bị PR giả mạo. Trong triển khai thật, trusted evaluator phải xác minh:
- Human approval từ hệ thống có quyền.
- API capability/scan status từ đúng edition.
- Target identity từ deployment.
- Full report pagination từ API.
- Scope reached qua authenticated healthcheck/scan telemetry.
- Data redaction từ xử lý đáng tin.
- Safety từ gateway/monitoring.
- Cleanup từ orchestrator/reconciler.
- Findings review từ nguồn có audit.

### 33.2. Thứ tự ưu tiên và policy thực tế

Trong ví dụ này, `SAFETY_INCIDENT_STOP` được ưu tiên trước các lỗi khác. Trong vận hành thực, **cùng một run có thể có nhiều blockers**. Nên lưu một cấu trúc `blocking_reasons[]` để giữ đầy đủ:
- Safety incident.
- Auth scope gap.
- Scanner incomplete.
- Findings.
- Cleanup failure.

Một giá trị trả về đơn lẻ chỉ minh họa quyết định cấp cao, không thay audit trail.

## 34. Unit tests không phải integration tests Burp API

Hai lab vừa qua chỉ chứng minh:
- Adapter không tự vứt dữ liệu.
- Status unknown không thành PASS.
- Quy trình manual không được gắn nhãn automated.
- Report pagination phải hoàn tất.
- Wrong target hoặc scope fail không được xem là an toàn.

Chúng **không** chứng minh:
- Burp DAST API thực có endpoint được giả định.
- Scanner thật quét đúng methods/roles.
- Target image đúng trong hạ tầng.
- Report XML/JSON native được parse đúng.
- CI runner giữ secret an toàn.
- Gateway stop/cleanup hoạt động.
- Positive/negative DAST fixtures phản ánh lỗ hổng.
- Rate limit trên production được kiểm.
- License hoặc scan quota đủ.

Trước khi dùng CI thật, bổ sung **contract tests với sanitized native reports và sandbox API**, rồi integration tests trên staging được cấp phép.

## 35. Mẫu bảng kiểm versioned adapter cho Burp DAST

| Hạng mục | Phải kiểm từ chính bản sản phẩm | Cách thử |
| --- | --- | --- |
| Authentication | API key/session/role scheme | Sandbox token scope |
| Target creation | Endpoint và body chính thức | Tạo target staging dummy |
| Start scan | Return status/job identifier | Submit một canary scan |
| Get status | Terminal states, errors | Complete/fail/cancel fixtures |
| Poll limits | Retry-After/rate limits | 429 mock, backoff test |
| Export findings | Format, pagination, field semantics | Native sanitized reports |
| Scan provenance | Target/site/build metadata | Cross-check CI image |
| Cancel | Supported operations/permissions | Controlled early-stop sandbox |
| Report consistency | Issues count/duplicates | Compare UI vs API/pages |
| Webhook (nếu có) | Signature/replay/ordering | Negative signature tests |
| Config changes | Settings/rule policy version | Trusted registry/diff |
| Retention | Report lifecycle và deletion | Verify policy and access |
| API version upgrade | Backward compatibility | Golden fixtures and rollout |
| Failed request behavior | 4xx/5xx/timeout parsing | Fault injection in test adapter |

### 35.1. Một anti-pattern

> “Nếu API trả lỗi, pipeline lấy file report lần trước để khỏi block deployment.”

Điều này rất nguy hiểm. Report lần trước có thể thuộc **code khác, identity khác hoặc scope khác**. Nếu API failure không thể được xử lý trong budget, verdict nên là **ANALYSIS_INCOMPLETE/REVIEW** với điều kiện release exception độc lập, không tự dùng report cũ.

### 35.2. Cách sử dụng kết quả cache có kiểm soát

Có thể cache **raw artifacts** để review hoặc so sánh trend, nhưng gate dùng cache chỉ khi:
- Target image/build/scope/policy/run identity khớp chính xác.
- Cache integrity và expiry đã được kiểm.
- Workflow cho phép reuse theo policy.
- Không có stateful changes làm kết quả hết hiệu lực.
- Người duyệt hiểu kết quả không có scan mới.

Với dynamic DAST, **“cùng source commit” chưa chắc “cùng runtime configuration”**; proxy, feature flags và test data có thể đổi.

## 36. Tình huống A–H: sai lầm khi chuẩn bị báo cáo Burp

### A. Professional export 40 issues, đội quản lý nói “40 lỗ hổng”

Một report HTML chứa 40 issues, trong đó 15 duplicate paths, 8 not-applicable sau review và 5 inconclusive.

**Cách xử lý:** Giữ raw 40 issues, mapping unique root causes; tách CONFIRMED/FP/NA/DUPLICATE/INCONCLUSIVE. Báo số đã xác minh và limitations. Không sửa HTML để “chỉ còn 12” rồi mất raw evidence.

### B. Community Edition được giới thiệu là “đã scan toàn bộ site”

Analyst chỉ dùng Proxy và Repeater trên bốn requests rồi xuất ghi chú.

**Cách xử lý:** Đây là **manual security assessment** của bốn operations, không phải automated scanning toàn site. Có thể có findings rất hữu ích, nhưng trình bày đúng capability, methods và coverage.

### C. Một XML export bị parser đọc thành 0 issues

Burp xuất file ở version mới có namespace/field khác, adapter cũ tìm sai tag.

**Cách xử lý:** `INVALID_REPORT_SCHEMA` hoặc `PARSER_INCOMPATIBLE`. Không trả `[]` như “clean”; giữ raw, cập nhật adapter và test với sanitized native fixtures.

### D. Evidence chứa session cookie của analyst

Report được gửi qua ticket cho nhiều nhóm, cookie chưa bị xóa.

**Cách xử lý:** Hạn quyền, thu hồi token/session nếu cần, thực hiện incident/privacy workflow; tạo report redacted, truy vết ai đã truy cập. Không chỉ sửa formatting rồi coi không có sự cố.

### E. Scanner issue High nhưng reviewer không thể tái hiện ngay

Issue có request/response, nhưng staging đã deploy image mới và session expired.

**Cách xử lý:** `INCONCLUSIVE` đến khi có cùng build/test state hoặc evidence đủ; không tự gán FP. Giữ target identity và reviewer follow-up.

### F. Một finding thiếu CWE nhưng có bằng chứng rõ

Báo cáo có verified sensitive-data exposure nhưng không có CWE mapping chính xác.

**Cách xử lý:** Giữ finding và impact; CWE là metadata bổ sung, không phải điều kiện tồn tại vulnerability. Đừng tự điền một CWE không có cơ sở để parser bớt báo lỗi.

### G. Burp và ZAP cùng báo missing cookie flag

Hai tools kiểm cùng route, cookie và image, đều có response `Set-Cookie` thiếu `HttpOnly`.

**Cách xử lý:** Có thể một root cause, hai nguồn evidence. Giữ cả source IDs; so cookie scope và image trước khi dedup. Retest response sau fix.

### H. Một finding từ manual API test bị gắn `origin=automated-scan`

Analyst dùng Repeater với user A và B, phát hiện BOLA; scanner issue list không có entry đó.

**Cách xử lý:** Sửa source attribution sang manual API authorization test. Vẫn là finding thật nếu oracle xác minh đủ. Không tăng số true positives của automated Burp Scanner.

## 37. Tình huống I–P: sai lầm khi tích hợp CI/CD

### I. API tạo scan trả HTTP 201, pipeline lập tức PASS

CI dùng response của lệnh tạo scan làm success status.

**Đánh giá:** `SUBMITTED != COMPLETED`. Phải đợi terminal state, validation, coverage, findings và cleanup.

### J. API không có start-scan nhưng đội tự dùng GUI macro

Macro mở nhầm tab, chọn target production và xuất report lần trước.

**Đánh giá:** Không được coi là supported API/CI integration. Phải đánh giá edition/license, dùng manual sign-off hoặc chọn DAST platform có orchestration được hỗ trợ; cần safety/provenance controls.

### K. Scan bị timeout nhưng parser vẫn lấy issues đang có

Có ba findings xác minh được, nhưng scanning mới tới 10% routes.

**Đánh giá:** Giữ ba findings để triage; verdict scan là `ANALYSIS_INCOMPLETE`. Không vì có findings mà tự coi coverage đủ.

### L. CI download trang đầu, bỏ trang hai của API issues

API trả phân trang 100 records; wrapper chỉ đọc response đầu và thấy không có High.

**Đánh giá:** `REPORT_INCOMPLETE`, không PASS. Parser phải theo pagination semantics, kiểm total/page count và adapter tests.

### M. Scan job mới bị map với image cũ

Pipeline deploy image Y nhưng query `latestReport` lấy kết quả image X.

**Đánh giá:** `TARGET_MISMATCH`. Gắn scan ID, deployment digest và run ID; không dùng mutable latest như authority.

### N. Hai CI re-runs tạo hai scan song song

Cả hai dùng same test account, request quota vượt và session bị lockout.

**Đánh giá:** Idempotency/durable lease/target lock; cần concurrency controls và cleanup; nếu auth fail, coverage invalid.

### O. Burp DAST API trả 429, script cứ retry start scan

Mỗi lần request timeout, client tạo job mới hoặc bị server ghi nhận một phần, dẫn tới scan storm.

**Đánh giá:** Retry phải phân biệt submit vs get status, có idempotency/reconciliation. Respect rate limits, không tăng request count vô hạn.

### P. Gate nhìn issue severity High nhưng bỏ qua FP review backlog

Một finding High chưa được reviewer xác minh; script coi “High từ tool” là chắc chắn đúng hoặc hạ Low vì thiếu confidence.

**Đánh giá:** Cần triage policy: review pending, blocking if high potential risk. Raw risk/confidence giữ nguyên, không ép một quyết định thiếu evidence.

## 38. Tình huống Q–X: giới hạn phạm vi, rủi ro và quản trị

### Q. Quét toàn bộ role admin để “đủ coverage”

Role admin có operations delete/refund, active scan có thể tạo side effects.

**Đánh giá:** Least-privilege role-specific runs, explicit allowlist, fake integrations, request budget. Không lấy quyền admin làm shortcut.

### R. DAST report có 0 alerts vì auth session lỗi

Mọi API request redirect login, scanner vẫn báo job terminal completed.

**Đánh giá:** Terminal status không bảo đảm **required authenticated coverage**. `AUTH_COVERAGE_GAP`; không PASS.

### S. PR giảm mức rủi ro policy để chặn ít hơn

Người sửa code vừa tự sửa threshold mapping và đánh dấu “approved”.

**Đánh giá:** `BLOCK_POLICY_INTEGRITY`. Đưa policy/approval về nguồn trusted, phân quyền AppSec/risk approver độc lập.

### T. Report HTML tải một ảnh tham chiếu ngoài tổ chức

Khi reviewer mở report, trình duyệt gửi request đến host ngoài scope hoặc resource bên ngoài.

**Đánh giá:** Static/sanitized report, restricted viewer/CSP, chặn remote resources; xem nội dung report là untrusted.

### U. Accepted risk hết hạn nhưng issue vẫn bị suppression

Một finding thật được chấp nhận trong một tháng, ba tháng sau vẫn tự động ẩn.

**Đánh giá:** Expiry và reapproval bắt buộc; giữ issue/owner, không làm accepted risk thành false positive.

### V. DAST report chứa một số request headers của tenant B ngoài scope

Báo cáo được xuất từ session làm việc khác hoặc Proxy history rộng.

**Đánh giá:** Data privacy/scope incident. Loại/redact ngoài scope theo audit, xác minh report source project/session, kiểm account isolation.

### W. Một fix làm issue biến mất nhưng API không còn accessible

Sau release, request vào endpoint cho `404` vì route disabled chứ không sửa logic; route sẽ bật lại sau feature flag.

**Đánh giá:** Cần phân biệt not-reachable vs remediated; gắn scope và release intent, test source/feature rollout, không đóng root cause vô điều kiện.

### X. SAST tìm unsafe source path, Burp không phát hiện

Route chưa được deploy staging hoặc scanner không đạt authentication.

**Đánh giá:** Giữ SAST finding, ghi DAST applicability/coverage gap. Không dùng Burp report “sạch” để bác bỏ source evidence.

## 39. Bài thực hành: thiết kế báo cáo và CI cho `orders-api`

Một tổ chức vận hành:
- Backend Java/Spring Boot và PostgreSQL.
- Frontend web/API, gateway xử lý cookies/headers.
- User buyer/support/admin, tenants A và B.
- Staging được cấp phép, dùng dữ liệu giả.
- Payment, email và export worker được mock.
- CI chạy Semgrep/CodeQL.
- Một nhóm AppSec có Burp Suite Professional.
- Nhóm nền tảng đang cân nhắc Burp Suite DAST để orchestration.

### 39.1. Danh sách test opportunities

| ID | Test objective | Phương pháp thích hợp | Ràng buộc |
| --- | --- | --- | --- |
| O1 | Login cookie flags | Burp/ZAP passive HTTP checks | Không log cookie thật |
| O2 | Reflected input in search | Source review + controlled DAST | Search rate budget |
| O3 | SQL query dataflow | Semgrep/CodeQL + integration | Không thử payload nguy hiểm trong prod |
| O4 | Buyer A đọc order B2 | Burp manual/API authorization test | Positive A1 và B2 ownership |
| O5 | Admin delete user | Source/integration mock | Không generic active scan |
| O6 | Export job cross tenant | Worker/API regression | Fake queue/data |
| O7 | SSRF outbound URL | SAST + fake outbound fixture | Egress deny |
| O8 | CORS config | Burp/ZAP runtime observation | Origin policy review |
| O9 | Weak auth session lifecycle | Controlled manual/integration | Account lockout cap |
| O10 | Vulnerable library CVE | SCA/SBOM | Dependency applicability |
| O11 | Production-only feature flag | Source/config review | Staging not representative |
| O12 | Remediation of BOLA | API regression and reviewed retest | Same role/object/tenant oracle |

### 39.2. Hai tình huống edition

**Trường hợp A — Chỉ có Professional:**
- Analyst lập test plan.
- Scanner có supervision khi edition/licensing hỗ trợ, phạm vi giới hạn.
- Analyst xác minh findings, xuất report theo format hiện có.
- CI yêu cầu **human-approved report/sign-off** gắn đúng release.
- Reporting automation có thể xử lý export, tạo tickets; **không giả API create-scan**.

**Trường hợp B — Có Burp Suite DAST API phù hợp:**
- CI deploy staging và build identity.
- Trusted runner tạo scan từ scan config đã duyệt.
- Poll API, download kết quả, kiểm pagination/schema.
- Coverage/auth/integrity phải được chứng minh.
- Issues normalize/triage và risk gate.
- Cleanup, revoke credentials, report quyết định.

### 39.3. Nhiệm vụ học viên

1. Lập bảng capability theo edition đang có.
2. Viết `scope` gồm hosts/roles/methods/routes, exclusions.
3. Phân loại manual vs automated test cho O1–O12.
4. Thiết kế report executive và technical sections.
5. Lập normalized schema ghi severity, confidence, verification state.
6. Đặt rules để không parse sai schema thành “0 issues”.
7. Định nghĩa API orchestration contract không bịa vendor endpoints.
8. Đặt cách map scan ID với CI build/image digest.
9. Thiết kế retry/idempotency và timeout/stop.
10. Định nghĩa quality gate có integrity/governance/findings.
11. Thiết kế redaction cho HTTP request/response.
12. Giải thích Burp–ZAP–SAST overlap và khoảng trống.
13. Tạo accepted-risk workflow với approver/expiry.
14. Viết retest plan cho O4 và O12.
15. Đề xuất cách xử lý scanner license/API unavailable.
16. Chuẩn bị decision record và một trang limitations.

### 39.4. Đáp án định hướng

- O1/O8 cần runtime evidence từ Burp/ZAP; source analysis có thể gợi ý nhưng proxy có thể thay response.
- O2 có thể controlled DAST trong read-only staging, nhưng phải kiểm sink/context.
- O3 ưu tiên SAST/query và integration trước khi chọn DAST probes.
- O4/O6/O12 cần business oracle với user/tenant/state; có thể dùng Burp manual hoặc API tests.
- O5 không generic active scan; kiểm sandbox integration.
- O7 cần egress isolation, không gửi callback ra Internet không được phép.
- O9 có nguy cơ lockout; giới hạn attempts và users giả.
- O10 là SCA/SBOM, không lấy DAST scanner làm dependency inventory.
- O11 không tuyên bố DAST staging đã kiểm tính năng chỉ bật production.
- Với Professional, CI có thể chờ **human sign-off**, không phải vendor API automation.
- Với DAST API, phải kiểm **api capability/status/schema** của đúng license/version.
- Những case chưa test phải ghi rõ, không tự là TN hoặc “không có vấn đề”.

## 40. Thiết kế một “report completeness checklist” được đánh dấu trước khi giao

| Nhóm | Cần kiểm | Failure nếu thiếu |
| --- | --- | --- |
| Product | Edition/version/license xác định | Không chọn đúng automation path |
| Scope | Target/allowlist/method/role/tenant | Không biết đã test gì |
| Version | Source commit/image digest/config | Report không gắn release |
| Authorization | Scope approval và test identity | Test không hợp lệ |
| Scan status | Terminal state / manual approval | Incomplete job |
| Coverage | Operations reached/tested, auth health | Zero findings gây hiểu nhầm |
| Report | Valid format và all records/pages | Dropped issues |
| Triage | TP/FP/inconclusive/NA/duplicate | Raw count bị phóng đại |
| Risk | Reviewed priority/impact | Tool label bị dùng sai |
| Evidence | Redacted HTTP snippets và oracle | Lộ thông tin hoặc thiếu reproduction |
| Findings | Root cause/owner/remediation | Không actionable |
| Safety | No destructive/external effects | DAST incident |
| Cleanup | Leases, tokens, fixtures reconciled | Residual risk |
| Governance | Policy revision/approval/expiry | Self-approval |
| Retest | Fix build và tested affected routes | False closure |
| Limitations | Unscanned operations/unknowns | Báo cáo quá mức |

### 40.1. Trường hợp không đạt checklist

Đừng xóa những findings đã thấy. Một trạng thái **report incomplete** nghĩa là **không thể đưa kết luận sạch/đủ cho release**, nhưng các confirmed issues vẫn cần owner và remediation. Báo cáo có thể đưa ra **partial findings with caveat** thay vì giả full report.

## 41. Mẫu decision record cho báo cáo và automation

Một tài liệu quyết định nên thể hiện **đã chứng minh gì, chưa chứng minh gì và điều kiện nào cho phép sử dụng kết quả**. Mẫu sau **không phải Burp native API schema, không phải GitHub Actions workflow**, chỉ là cấu trúc nội bộ cho ticket/CI audit.

```yaml
# Internal decision record; tất cả giá trị chỉ minh họa.
burp_dast_reporting_decision:
  document_revision: "training-v1"
  decision_id: "DAST-REPORT-029"
  state: "DRAFT_NOT_APPROVED"
  service: "synthetic-orders-api"

  tool:
    product: "Burp Suite"
    edition: "RECORD_ACTUAL_EDITION"
    version: "RECORD_ACTUAL_VERSION"
    api_or_ci_capability: "NOT_VERIFIED"
    supported_export_formats: []
    license_permission_verified: false

  target:
    environment: "isolated-staging"
    source_commit: "RECORD_ACTUAL_COMMIT"
    image_digest: "RECORD_ACTUAL_DIGEST"
    host_allowlist: ["staging.example.test"]
    policy_revision: "RECORD_TRUSTED_POLICY"
    authorization_ticket: "RECORD_APPROVED_TICKET"

  methodology:
    workflow: "MANUAL_OR_AUTOMATED_AFTER_VERIFICATION"
    scan_id: "NOT_SUBMITTED"
    manual_reviewer: "NOT_ASSIGNED"
    active_scan_allowed: false
    credentials: "synthetic-only"
    required_operations: []
    reached_operations: []
    excluded_operations:
      - operation: "POST /api/payments/charge"
        reason: "financial-side-effect"
        replacement_test: "fake-gateway-integration-test"

  execution:
    scan_started: false
    scan_terminal_complete: false
    auth_healthcheck_passed: false
    report_exported: false
    pagination_complete: false
    report_schema_valid: false
    raw_report_digest: null
    scanner_errors: ["NOT_EXECUTED"]
    coverage_gaps: ["NOT_ASSESSED"]

  triage:
    raw_issues: null
    confirmed_unique_roots: null
    false_positives: null
    duplicate_records: null
    inconclusive: null
    accepted_risks: []
    blocking_findings: null
    reviewed_by: "NOT_ASSIGNED"

  governance:
    data_redaction_verified: false
    source_permissions_verified: false
    policy_approved_by: "PENDING"
    release_risk_approver: "PENDING"
    exception_expiry_checked: false

  cleanup:
    temporary_credentials_revoked: false
    staging_resources_reconciled: false
    report_retention_policy: "NOT_APPLIED"

  decision:
    integrity: "NOT_VERIFIED"
    safety: "NOT_VERIFIED"
    findings: "NOT_EVALUATED"
    outcome: "BLOCK_INCOMPLETE"
    scope_limitation: "No Burp scan has run in this example"
```

Tại sao mẫu cố ý để nhiều giá trị `false`, `null` hoặc `PENDING`? Vì **chưa có scanner thật được chạy trong bài học**. Không nên phát hành một báo cáo giả được điền sẵn “scan passed” rồi dùng như evidence đào tạo.

### 41.1. Hai loại chữ ký/phê duyệt phải khác nhau

- **Approval to scan:** cho phép tool/analyst gửi traffic vào target, theo scope và safety plan.
- **Approval to accept risk/release:** cho phép tiếp tục release trong tình trạng findings/limitations theo policy.

Người được quyền cho phép scan không đương nhiên có thẩm quyền chấp nhận mọi vulnerability. Một analyst phê duyệt report accuracy cũng không nhất thiết có quyền accept business risk.

### 41.2. Báo cáo phát hành nên có hai trạng thái riêng

- **Technical completeness:** scanner/report/coverage/evidence đã hoàn tất trong phạm vi nào?
- **Risk acceptance:** những vấn đề còn lại có đạt policy và approval không?

Nếu technical completeness không đạt, không thể “bù” bằng cách hạ issue count. Nếu risk acceptance chưa có, report hoàn tất cũng chưa chắc release được.

## 42. Câu hỏi tự kiểm cuối bài

1. Vì sao một file HTML Burp báo 0 issues không chứng minh ứng dụng an toàn?
2. Điều gì khác giữa Burp Suite Community, Professional và Burp Suite DAST về khả năng scan automation?
3. Tại sao không thể viết cùng một lệnh Burp “headless scan” rồi bảo đảm chạy trên mọi edition?
4. Khi analyst dùng Repeater tìm BOLA, nên ghi finding origin là gì?
5. Tại sao DAST scan submitted không được tính là completed?
6. CI nên làm gì nếu không có API scan status hoặc API trả terminal status lạ?
7. Vì sao một report export hợp lệ chưa đủ chứng minh coverage?
8. Một issue High confidence có tự trở thành CVSS Critical không?
9. Khi nào accepted risk khác false positive?
10. Một XML report không parse được, parser trả danh sách rỗng có nguy hiểm gì?
11. Vì sao phải kiểm pagination khi lấy issues qua API?
12. Làm sao map report với immutable image digest?
13. Tại sao cùng commit chưa chắc đủ cho DAST result reuse?
14. Khi nào cần human sign-off trong CI?
15. Burp manual/DAST và ZAP cùng báo thiếu cookie flag: đếm issue thế nào?
16. Source issue CodeQL có thể vẫn đúng nếu Burp DAST báo sạch không?
17. Một finding không có CWE mapping nên xử lý ra sao?
18. Tại sao không nên lưu toàn bộ HTTP history vào ticket?
19. Có thể tin một file JSON do PR sửa với `approved=true` không?
20. Thay accepted-risk expiration cần phê duyệt nào?
21. Nếu scan có finding thật nhưng bị timeout, cần làm gì với finding đó?
22. Vì sao Burp và Semgrep không thể so trực tiếp bằng raw alert counts?
23. Một operation thanh toán không active scan được nên kiểm bằng gì?
24. Lỗi CI fail nhưng script dùng report hôm qua có phải fallback hợp lệ?
25. Vì sao report phải chỉ rõ manual vs automated findings?
26. Retest “issue biến mất” có đủ để đóng vulnerability không?
27. DAST evidence có thể gây CSV/HTML/XML security problems như thế nào?
28. Khi data protection chưa đạt, có thể upload report để reviewer xem “tạm” không?

### 42.1. Đáp án định hướng

1. Có thể tool không chạy, auth/scope thiếu, report lỗi; không tìm thấy không chứng minh không có.
2. Community chủ yếu manual, Professional có scanner/analyst workflow, DAST enterprise-oriented có khả năng orchestration tùy product/API/license.
3. API/CLI/permissions khác; không giả endpoint hoặc tính năng không được hỗ trợ.
4. `manual-authorization-test`, giữ evidence và scanner origin nếu thực có.
5. Submit chỉ là tạo job, còn cần terminal status và coverage.
6. Trả `INCOMPLETE/REVIEW`, không tự PASS.
7. Report hợp lệ có thể chỉ chứa issues của một route.
8. Không; cần business impact và thang score/vector phù hợp.
9. Accepted risk vẫn là lỗi thật có approval, FP là kết luận cảnh báo sai.
10. Làm gate giả báo không có findings.
11. Tránh bỏ issues ở trang sau và report incomplete.
12. Liên kết scan/run ID với deployment controller và CI metadata.
13. Runtime proxy/config/data/feature flags có thể khác.
14. Khi quy trình là manual/assisted, không có trusted automation completion.
15. Một root cause nếu same cookie/route/image, giữ hai nguồn evidence.
16. Có; Burp có thể không reached path hoặc feature chưa deploy.
17. Giữ finding, để CWE unknown và review, không tự tạo nhãn.
18. Lộ credentials, PII, data ngoài scope và tăng retention risk.
19. Không; trusted approval registry phải xác minh.
20. Risk approver theo quyền, có expiry và audit.
21. Giữ để triage, ghi scan incomplete, không làm sạch report.
22. Khác technique, scope, duplicates, ground truth.
23. Integration với mock payment và business oracle; staged/manual scope riêng nếu cần.
24. Không, trừ policy tái sử dụng kết quả được xác minh nghiêm ngặt và đúng artifact/scope.
25. Giải thích năng lực công cụ và nguồn findings trung thực.
26. Không; cần đủ auth/coverage và positive controls trong bản fix.
27. Report có HTML/script, XML entities, CSV formula, URL độc hại.
28. Không; xử lý redaction/quyền lưu trước.

## 43. Checklist bàn giao báo cáo và tích hợp vào CI/CD

### A. Trước khi dùng Burp

- [ ] Xác định product/edition/version/license thực.
- [ ] Kiểm Burp Scanner và chức năng report/export hiện được hỗ trợ.
- [ ] Kiểm có hay không **API start/status/export**, không suy từ brand.
- [ ] Có quyền và scope target.
- [ ] Có scan policy/rules/version được duyệt.
- [ ] Có staging test accounts, synthetic data và fake integrations.
- [ ] Có operation inventory và exclusions theo side effects.
- [ ] Có request/rate/concurrency budgets và stop switch.
- [ ] Có owner và rollback/cleanup plan.
- [ ] Không chạy automated active scan nếu chưa được cấp phép.

### B. Khi tạo báo cáo

- [ ] Report gắn đúng project/session, commit, image và target.
- [ ] Ghi nguồn manual/scanner và scan completion tách biệt.
- [ ] Có HTTP evidence đã redaction.
- [ ] Ghi risk/confidence raw và priority đã review riêng.
- [ ] Ghi CWE/category khi có căn cứ.
- [ ] Có root cause và affected operations.
- [ ] Có FP/duplicate/not-applicable/inconclusive labels đúng.
- [ ] Có scope coverage, role/tenant và những routes không test.
- [ ] Có remediation owner, fix advice và retest oracle.
- [ ] Không upload raw cookies, tokens, PII lên ticket.
- [ ] File/report format được xác minh, có source/digest/retention.
- [ ] Báo rõ limitations, chưa khẳng định “all vulnerabilities eliminated”.

### C. Khi xử lý machine-readable report

- [ ] Dùng format/schema thực của edition/version.
- [ ] Kiểm parser lỗi phải fail/review, không trả list rỗng.
- [ ] Không tự hạ severity unknown.
- [ ] Có size/encoding/schema/pagination checks.
- [ ] Có XML entity/HTML/CSV injection protections theo định dạng.
- [ ] Giữ raw source riêng khỏi normalized model.
- [ ] Có parser/adapter version, contract tests với fixtures.
- [ ] Dedupe theo root cause có review; không xóa affected routes.
- [ ] Giữ source finding IDs cho truy xuất.
- [ ] Không sử dụng file kết quả do PR tự chỉnh như authority.

### D. Khi tự động hóa CI/CD

- [ ] Kiểm edition/API capability và license.
- [ ] Có trusted target/policy registry.
- [ ] Không cho PR tự sửa host, risk threshold hoặc approval.
- [ ] Gắn build/image digest với scan ID.
- [ ] Có durable run ID/idempotency và concurrency limits.
- [ ] Scan submitted không tự thành completed.
- [ ] Poll/webhook có deadline, backoff, error handling.
- [ ] Cần terminal success + completed coverage + full report.
- [ ] Auth healthcheck và required operations reached.
- [ ] Safety/out-of-scope checks độc lập.
- [ ] Report invalid/partial/unknown không thành PASS.
- [ ] Có cleanup, revoke credentials và lease reconciliation.
- [ ] Quality gate chia integrity/governance/findings.
- [ ] Human sign-off sử dụng đúng cho workflow manual.
- [ ] Accepted risk có approver/expiry rõ.
- [ ] Retest trên đúng build sau fix, không reuse stale report.

### E. Khi phối hợp công cụ

- [ ] Semgrep/CodeQL findings có source context và severity mapping riêng.
- [ ] Burp/ZAP runtime issues có HTTP context, scan coverage rõ.
- [ ] Không cộng raw alerts thành tổng lỗ hổng.
- [ ] BOLA/logic nghiệp vụ có role/object/state oracle riêng.
- [ ] SCA xử lý dependency CVE, không gán cho Burp Scanner.
- [ ] Có link source→runtime evidence khi cùng root cause.
- [ ] Có danh sách critical risk classes vẫn chưa được kiểm.
- [ ] Có owners để cập nhật rule/query/scanner adapter.
- [ ] Có triggers đánh giá lại khi app stack hoặc API đổi.

## 44. Tổng kết: chọn quy trình báo cáo và tự động hóa theo năng lực thực

- **Burp Suite không đồng nhất một API hoặc feature set** trên mọi edition. Community và Professional có thể hữu ích cho kiểm thủ công/analyst-led work; Burp Suite DAST cần được kiểm capability/license trước khi dùng orchestration.
- **Báo cáo có giá trị khi gắn với đúng artifact, scope, identity, methodology, scan status, evidence và reviewer**, không phải chỉ có file HTML hay số issue.
- **Raw severity/confidence không thay kết luận rủi ro**; true/false positives, duplicates, not-applicable và inconclusive cần được phân loại có evidence.
- **Reporting automation khác scanning automation**. Xử lý XML/HTML/JSON export tự động không chứng minh scanner đã tự chạy.
- **Scan submitted không đồng nghĩa scan completed**. Một pipeline DAST cần status, pagination, target provenance, auth coverage và report validity.
- **Cấu hình CI/CD phải fail-closed** với wrong build, scan incomplete, untrusted policy, unknown severity, data leak hoặc cleanup failure.
- **Burp findings có thể kết hợp ZAP, Semgrep, CodeQL và API regression** khi giữ đúng nguồn, scope và mapping root causes.
- **Không tìm thấy issue trong phạm vi đã kiểm không phải chứng nhận không có lỗ hổng**. Luôn ghi rõ giới hạn.
- **Một quy trình thành công cần owner, permission, remediation và retest**, chứ không dừng ở thời điểm xuất báo cáo.
- **Lựa chọn tốt nhất là workflow được hỗ trợ bởi edition đang có, có thể tái hiện, có bằng chứng, an toàn và phù hợp chi phí**, không phải lời hứa “tự động hóa” chưa được kiểm chứng.
