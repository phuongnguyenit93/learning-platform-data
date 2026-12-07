# So sánh độ chính xác và thời gian quét trên dữ liệu đại diện

## 1. Vấn đề lựa chọn công cụ: “nhanh” và “phát hiện nhiều” chưa đủ

Khi chọn công cụ kiểm thử bảo mật cho CI/CD, hai câu hỏi quen thuộc là: **công cụ nào tìm đúng lỗ hổng hơn** và **công cụ nào quét nhanh hơn**? Nếu không thiết kế phép đo đúng, câu trả lời rất dễ sai. Một scanner báo 300 cảnh báo không nhất thiết tốt hơn scanner báo 50: 300 có thể bao gồm nhiều false positive, trong khi 50 có thể bỏ sót các lỗi nghiêm trọng. Một công cụ chạy 40 giây trên ba file cũng không thể so trực tiếp với công cụ chạy 12 phút trên toàn bộ ứng dụng. Hơn nữa, **Semgrep, CodeQL và OWASP ZAP không cùng quan sát một loại đối tượng**.

Trong mô-đun **DEVSECOPS_SAST_DAST**, cần phân biệt:

- **SAST — phân tích mã nguồn/tạo database tĩnh:** tìm dấu hiệu hoặc luồng dữ liệu nguy hiểm **trước khi chạy ứng dụng**. Semgrep mạnh ở rule/pattern và một số kiểu taint analysis tùy phiên bản, rule và gói sản phẩm; CodeQL dùng mô hình semantic/dataflow và query packs theo ngôn ngữ/framework.
- **DAST — kiểm thử ứng dụng đang chạy:** quan sát phản hồi HTTP/browser và phát hiện hành vi/cấu hình trong **môi trường triển khai cụ thể**. OWASP ZAP có spider, passive scanning và các khả năng active testing theo chế độ được cấp quyền.
- **Kiểm thử phân quyền/nghiệp vụ:** đôi khi cần API/browser tests tùy biến với hai account/tenant và oracle trước–sau; không thể suy mọi lỗi BOLA hay giá thanh toán từ một scan mặc định.

Mục tiêu là **so sánh công bằng trên dữ liệu đại diện**, thiết lập nhãn đúng/sai có bằng chứng, đo thời gian trong điều kiện có thể tái hiện, rồi đưa ra quyết định phù hợp với **rủi ro, hệ công nghệ, ngân sách CI và chi phí triage** — không chọn scanner chỉ vì một benchmark quảng cáo.

**Sau bài học, người đọc có thể:**

1. Lập bộ dữ liệu đánh giá đại diện cho codebase và runtime thực tế, không chỉ một tập mã chứa lỗi mẫu dễ nhận diện.
2. Định nghĩa **ground truth**, đơn vị finding, TP/FP/FN/TN, precision, recall, F1 và giới hạn đo.
3. Phân biệt **khả năng phát hiện**, **độ bao phủ**, **khả năng tái hiện bằng chứng** và **thời gian người review**.
4. Thiết kế phép đo **full scan, incremental/PR scan, cold/warm start, database creation và DAST crawl/scan**.
5. Diễn giải số liệu minh họa Semgrep–CodeQL–ZAP mà không xếp hạng sai vì khác tập thử.
6. Xây ma trận chọn công cụ và quy trình hiệu chỉnh/giám sát trong CI/CD với chất lượng cổng bảo mật phù hợp.

## 2. “Độ chính xác” gồm nhiều khía cạnh, không chỉ một phần trăm

| Khía cạnh | Câu hỏi | Ví dụ cần kiểm tra |
|---|---|---|
| **Correctness of finding** | Alert có mô tả vấn đề thật theo policy không? | SQL query dùng input raw hay đã bind parameter? |
| **Precision** | Trong alerts được đánh giá, bao nhiêu thực sự đúng? | 68 TP trên 82 cảnh báo đã ánh xạ |
| **Recall/sensitivity** | Trong lỗi thực đã biết của bộ mẫu, scanner tìm được bao nhiêu? | Tìm 68 trong 100 lỗi có nhãn |
| **Localization** | Alert chỉ đúng file, hàm, source–sink, endpoint? | CodeQL trace tới sink SQL cần sửa |
| **Severity/risk calibration** | Nhãn High của scanner có phù hợp tài sản/điều kiện không? | Thiếu CSP trên trang công khai khác đọc chéo tenant |
| **Reproducibility** | Cùng input/ruleset/tool có cho kết quả tương đương? | Fingerprint không đổi do cache hoặc checkout khác |
| **Coverage** | Phần mã/API/role/route nào đã được kiểm tra? | ZAP chỉ tới /login hay cả API xác thực? |
| **Actionability** | Người sửa có biết phải đổi gì không? | SQLi source, sink, call chain, quy tắc bind |
| **Time to triage** | Reviewer mất bao lâu để xác minh alerts? | Alert pattern rộng có thể rẻ khi quét nhưng đắt khi review |

**Precision trong machine learning khác “accuracy” thông thường.** Nếu một bài báo nói “95% accuracy” nhưng không định nghĩa **đơn vị kiểm tra và tập âm tính**, con số đó không đủ để chọn SAST. Với quét bảo mật, các vùng code an toàn rất nhiều; phép đo kiểu `(TP + TN) / tất cả` có thể cao giả tạo vì TN áp đảo. Vì vậy thường ưu tiên **precision, recall, F1 và mức độ bao phủ theo lớp lỗi**, đồng thời xem **rủi ro của false negatives**.

### 2.1. “Cảnh báo được xác minh” không đồng nghĩa “đã bị khai thác”

Một alert SAST có thể **đúng theo định nghĩa unsafe pattern/source–sink**, nhưng điều kiện chạy hiện tại có thể không đạt. Một DAST finding có thể chứng minh header thiếu, nhưng chưa chứng minh một account bị chiếm. Phải ghi **nhãn đúng ở tầng nào**: vi phạm chính sách cấu hình, nguồn–sink có thể tới được, hành vi runtime đã xác nhận hay tác động nghiệp vụ.

## 3. Trước khi benchmark: xác định câu hỏi và quyết định cần đưa ra

Không đo chỉ để tạo bảng xếp hạng. Một thí nghiệm phải phục vụ một quyết định cụ thể.

| Câu hỏi của đội | Phép đo liên quan | Gợi ý cách triển khai |
|---|---|---|
| “Công cụ nào chặn SQLi mới ở Java/Spring tốt hơn?” | Recall/precision của SQLi trên Java và thời gian PR | Semgrep vs CodeQL trên cùng bộ Java labeled |
| “Có nên chạy cả hai SAST mỗi PR?” | Incremental unique TP, false-positive burden, p95 CI | Chạy song song cùng source SHA, đo bổ sung giữa công cụ |
| “ZAP có phù hợp làm gate trước release?” | Runtime coverage, reproducibility, scan duration, side effects | Staging cô lập, auth fixtures, passive + các test được phép |
| “Công cụ nào nên chạy nightly?” | Full-scan recall, total wall time và chi phí | Quét main định kỳ, có giới hạn tài nguyên |
| “Có thể chặn High chỉ từ scanner confidence?” | Precision theo severity, khả năng xác minh, triage SLA | Policy thử trên sample đã gắn nhãn |
| “Quét nhanh hơn có làm mất coverage?” | Findings/coverage theo thời gian và timeout | Các time budgets cố định, so tập routes/files thực sự đã tới |

**Giả thuyết mẫu:** “Trên các module Java/Spring chứa luồng input–SQL, CodeQL có recall cao hơn Semgrep nhưng p95 full scan dài hơn; chạy Semgrep ở PR và CodeQL ở bước pre-merge/nightly có thể đạt mục tiêu rủi ro với độ trễ CI chấp nhận được.” Đây là **giả thuyết phải kiểm chứng**, không phải kết luận phổ quát.

## 4. Công bằng: SAST và DAST không dùng chung một mẫu số

SAST kiểm tra **mã hoặc mô hình build**; DAST kiểm tra **application behavior và cấu hình runtime**. Do đó không được lấy:

```text
Semgrep: 85 alerts / 5 phút
CodeQL: 60 alerts / 18 phút
ZAP: 20 alerts / 3 phút

=> “Semgrep chính xác nhất vì có nhiều alerts.”
```

Số alerts phụ thuộc rules, framework, scope, false positives, version, độ sâu scan và có đăng nhập hay không. Đánh giá đúng:

1. **SAST panel:** cùng repository/commit, ngôn ngữ và một bộ **lỗi mã nguồn đã gắn nhãn**, chạy Semgrep và CodeQL ở cấu hình được phê duyệt.
2. **DAST panel:** cùng application build, fixtures/roles, target scope và một bộ **vi phạm có thể quan sát ở runtime**, chạy ZAP ở chế độ xác định; kết hợp API/browser tests khi cần.
3. **Joint operational panel:** đo kết quả **kết hợp** SAST, DAST và reviewer trong pipeline, nhưng không cộng cảnh báo thô như thể cùng “số lỗi phát hiện”.

### 4.1. Phải báo “không áp dụng” thay vì 0 khi công cụ không có khả năng đó

Ví dụ ZAP Baseline passive scan **không mặc nhiên kiểm tra BOLA theo hai tenant**. Nếu mẫu test BOLA không được tích hợp qua authenticated API tests, không tính ZAP `0 TP` rồi kết luận công cụ dở trong một tác vụ nó **không được cấu hình để thực hiện**. Có thể ghi `NOT_APPLICABLE` ở phép so theo capability, hoặc đo **end-to-end pipeline** gồm các kịch bản API riêng — miễn là diễn giải đúng đơn vị và chi phí.

## 5. Dữ liệu đại diện: cấu trúc kho mã và bề mặt ứng dụng

Một benchmark tốt nên phản ánh **ngôn ngữ, framework, cấu hình, đường triển khai, loại đầu vào và mức độ phức tạp** thật của đội, nhưng **không cần dùng dữ liệu khách hàng thật**.

| Thành phần mẫu | Chức năng | Nhóm lỗi/cấu hình cần đưa vào thử |
|---|---|---|
| `orders-api` Java/Spring | REST CRUD và query database | JDBC/JPQL injection, BOLA, mass assignment |
| `billing-api` Java/Spring | Pricing, thanh toán giả lập | Authorization, state transitions, secrets/config |
| `customer-ui` TypeScript/SPA | Browser routes, DOM, session | Unsafe DOM sinks, XSS/CORS/CSP, cookies |
| `gateway` | Reverse proxy và response policies | Cache-Control, redirects, headers, rate limits |
| `file-service` | Upload/download synthetic files | Path traversal, unsafe content handling |
| `report-worker` | Background jobs và reporting | Resource quotas, source–sink qua queue |
| `test-fixtures` | Account `alice-blue`, `bob-blue`, `carol-red` | Cross-owner/cross-tenant negative controls |

**Một bộ benchmark chỉ có “vulnerable code snippets” không đủ đại diện.** Cần thêm:

- Những đoạn code **an toàn nhưng trông giống nguy hiểm**: PreparedStatement, output encoding đúng ngữ cảnh, server-side owner check, allowlist.
- Các đường **liên thủ tục**, wrapper, dependency, reflection hoặc service boundary.
- Code “chết” hoặc chỉ dùng trong tests; trạng thái feature flag khác nhau.
- Code generated/vendor có chính sách exclude rõ ràng.
- Mẫu sử dụng thực tế: login, paging, file download, AJAX/SPA, redirects, API authenticated.
- Mã có nhiều lỗi tồn đọng để kiểm thử khả năng **triage, baseline và diff**.

### 5.1. Dùng dữ liệu tổng hợp và môi trường có quyền

Các tài khoản, token và order IDs phải là **fixtures tổng hợp** có lifecycle/cleanup. DAST nên chạy trên **staging cô lập được cấp quyền**, không phải production. Nếu tạo trường hợp cố ý không an toàn để huấn luyện, giới hạn egress, quyền database, CPU/memory, request budget và không cho endpoint đó tiếp xúc Internet ngoài phạm vi thử.

## 6. Ma trận lớp lỗi theo năng lực phát hiện

| Lớp lỗi | Semgrep / CodeQL có thể giúp | ZAP / API/browser tests có thể giúp | Bằng chứng quyết định |
|---|---|---|---|
| **SQL/JPQL injection** | Source–sink, query construction, parameter binding | HTTP behavior an toàn trên fixture, response/DB state | Query text và parameterization, runtime oracle |
| **XSS/DOM injection** | Taint vào HTML/DOM sinks tùy mô hình | Browser behavior, policy/header, inert marker | Sink context, DOM và browser guard |
| **BOLA/IDOR** | Tìm đường lookup/guard đáng review; custom rule có thể hữu ích | Hai account/tenant + positive/negative controls | Policy owner/tenant và marker không rò |
| **Mass assignment** | DTO/map-to-entity patterns, field mapping | Body overposting, persisted state before–after | Fields không được phép không thay đổi |
| **Hardcoded secrets** | Static patterns/secret analysis nếu rules hỗ trợ | Không phù hợp để “dò” secret từ runtime | Credential lifecycle và source policy |
| **CORS/CSP/cookie headers** | Config and middleware review | Passive headers, browser requests có kiểm soát | Header thực và threat model |
| **SSRF** | Input URL → HTTP client, validation/egress guard | Chỉ thử endpoint sở hữu, mạng cô lập | Destination policy và network controls |
| **Availability** | Tìm resource limits/complexity đáng ngờ | Bounded runtime tests; không gây quá tải | Guard, quota, timeout, resource recovery |
| **Business workflow** | Rule/guard/state-machine review | Integration/API negative controls theo quy trình | DB/events, approval rules, side effects |

Không công cụ nào tự hiểu đầy đủ mọi rule nghiệp vụ. **Coverage theo lớp lỗi** là một tiêu chí quan trọng khi chọn công cụ; không nên ép các công cụ so cùng mục tiêu mà chúng không được thiết kế hoặc cấu hình để kiểm tra.

## 7. Định nghĩa bộ dữ liệu có nhãn (ground truth)

**Ground truth** là danh sách các đơn vị kiểm thử được phân loại **có/không có điểm yếu theo tiêu chí cụ thể**, với bằng chứng và reviewer. Một đơn vị có thể là **logical vulnerability tại một source–sink/route/policy boundary**, không phải một dòng code đơn lẻ.

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `case_id` | `SQL-013` | ID ổn định trong benchmark |
| `module/language` | `orders-api/java` | Kiểm soát tính đại diện |
| `class` | SQL Injection | Phân tầng kết quả |
| `security_invariant` | Input không được biến thành cấu trúc SQL | Oracle cho đúng/sai |
| `label` | `POSITIVE`/`NEGATIVE` | Có vi phạm thật trong phạm vi |
| `preconditions` | User có phiên, route bật | Điều kiện reachability |
| `evidence_refs` | Code review, integration test | Lý do reviewer gắn nhãn |
| `reviewers` | Hai người đọc độc lập khi cần | Giảm thiên lệch nhãn |
| `source_sha` | Commit của fixture | Mã không thay đổi giữa phép thử |
| `expected_tool_eligibility` | SAST Java support, active/passive profile | Không gán lỗi vô lý cho tool |

Một số ca có thể là `UNKNOWN/CONTESTED` trong lần review đầu. **Không tự đổi UNKNOWN thành NEGATIVE** để tăng mẫu số; hoặc đẩy tất cả unknown vào TP để cải thiện recall. Cần adjudication hoặc báo cáo chúng riêng.

### 7.1. Nguồn nhãn tốt

Một ca `POSITIVE` có thể được xác nhận từ:

1. Code review chỉ ra source–sink thiếu kiểm soát và invariant rõ ràng.
2. Unit/integration test trên fixture cố ý có lỗi với oracle chính xác.
3. DAST/API negative test trên staging khi điều kiện đủ.
4. Review của domain owner cho lỗi authorization hoặc business logic.

Một ca `NEGATIVE` cần chứng minh các guard hoặc output semantics liên quan **đúng trong phạm vi mẫu**; **không phải chỉ vì scanner không báo**. Reviewer không nên dùng chính alert của công cụ đang đánh giá làm bằng chứng duy nhất để gắn ground truth, vì sẽ tạo **circular validation**.

## 8. Chống thiên lệch dữ liệu: positive, negative và hard negatives

Một benchmark toàn lỗi dễ tìm sẽ cho recall nhìn có vẻ cao; một benchmark toàn code an toàn sẽ khiến accuracy vô nghĩa. Nên thiết kế các tầng:

| Nhóm | Nội dung | Mục đích |
|---|---|---|
| **Positive straightforward** | SQL string concat rõ ràng, DOM sink raw | Bảo đảm công cụ tìm được mẫu cơ bản |
| **Positive complex** | Source–sink liên hàm, dynamic query, wrapper | Đo khả năng phân tích thực |
| **Negative straightforward** | Bind parameter, output textContent, guard owner | Kiểm tra rule không báo nhầm |
| **Hard negatives** | Tên hàm `execute` nhưng không thực thi lệnh, constant `innerHTML`, validated allowlist | Đánh giá false-positive burden |
| **Framework-specific** | Spring security, JPA, template engine, SPA routing | Đo tương thích stack |
| **Changed-exposure** | Hàm cũ nguy hiểm được PR gọi từ route mới | Đánh giá diff/PR coverage |
| **Not deployed / blocked paths** | Feature flag tắt hoặc test thiếu auth | Kiểm tra phân biệt code risk và runtime behavior |

**Điều kiện mẫu phải phản ánh hệ thống thật.** Nếu production gồm 80% Java/Spring và 20% TypeScript, benchmark toàn JavaScript sẽ làm méo lựa chọn. Tuy vậy, vẫn nên có số lượng tối thiểu theo lớp lỗi hiếm nhưng nghiêm trọng; chỉ dùng tỷ lệ xuất hiện tự nhiên có thể không đủ để đo recall đối với SQLi hoặc authz.

## 9. Lấy mẫu có phân tầng thay vì lấy 100 cảnh báo đầu tiên

Trình tự đề xuất:

1. Lập **inventory** ngôn ngữ, module, route, độ nhạy dữ liệu, role và lớp lỗi.
2. Xác định nhóm bắt buộc: SQLi, XSS, path traversal, SSRF, authorization, cấu hình HTTP và secrets tùy phạm vi.
3. Lấy mẫu **có phân tầng** theo class, complexity, module, positive/negative và hot paths.
4. Giữ một tập **holdout** không dùng để tuning rules nhằm hạn chế overfitting.
5. Ghi cách chọn mẫu, seed (nếu random), inclusion/exclusion và số mẫu theo tầng.
6. Khóa ground-truth revision cho một vòng benchmark; khi sửa nhãn phải ghi phiên bản và lý do.

### 9.1. Ví dụ phân bố bộ SAST giả định

| Nhóm kiểm thử SAST | Positive cases | Negative cases | Ghi chú |
|---|---:|---:|---|
| SQL/JPQL injection | 30 | 30 | JDBC, native query, JPQL dynamic |
| XSS/server & client sinks | 25 | 30 | HTML context, DOM, sanitization |
| Path/file handling | 20 | 20 | Filename, path boundaries, hard negatives |
| SSRF/URL handling | 15 | 20 | Allowlist, redirects và egress policy |
| Secrets/config anti-patterns | 10 | 20 | Synthetic fake secrets, config states |
| **Tổng** | **100** | **120** | **220 case IDs**, không phải 220 alerts |

Đây là **bộ số minh họa**. Một lần đánh giá tool thực phải ghi phần nào **eligible/covered** bởi query packs đang dùng; một rule không tồn tại cho lớp lỗi nào là **capability gap** cần báo, không che bằng cách loại toàn bộ lớp đó khỏi số đo rồi tự tuyên bố tool chính xác 100%.

## 10. “Đại diện” không đồng nghĩa dữ liệu thật hoặc dữ liệu ngẫu nhiên

Tập dữ liệu đại diện phải giữ **tính đa dạng về cơ chế bảo mật**, không cần sao chép khách hàng/PII. Dùng:

- Orders giả chứa `SYNTHETIC_ORDER_A`, `SYNTHETIC_ORDER_B` và `SYNTHETIC_ORDER_C`.
- Tài khoản `alice-blue`, `bob-blue`, `carol-red` với quyền/tenant rõ.
- Token chỉ là credentials test ngắn hạn, không lưu raw trong report.
- Fake credentials có marker rõ ràng, không phải secrets thật.
- Payload hiển thị HTML vô hại và query values được xử lý như dữ liệu.
- Dataset database nhỏ, fixed seed, mọi thứ được reset giữa các DAST runs.

**Không cần tấn công production hoặc thu thập thông tin thật để benchmark.** Mục tiêu là chứng minh hành vi đúng/sai theo policy trong một môi trường an toàn, có giới hạn và có thể tái tạo.

## 11. Quy trình gắn nhãn độc lập để tránh “scanner dạy đáp án”

```mermaid
flowchart TD
    A["Chọn mẫu source/runtime có phân tầng"] --> B["Tạo case ID + invariant + fixture"]
    B --> C["Reviewer 1 đánh giá độc lập"]
    B --> D["Reviewer 2 đánh giá độc lập"]
    C --> E{"Hai nhãn đồng thuận?"}
    D --> E
    E -- "Không" --> F["Adjudication theo code/runtime evidence"]
    E -- "Có" --> G["Freeze ground truth revision"]
    F --> G
    G --> H["Chạy Semgrep / CodeQL / ZAP theo panels"]
    H --> I["Normalize, match alerts tới case IDs"]
    I --> J["Tính TP/FP/FN và coverage theo strata"]
    J --> K["Đo scan latency + triage cost"]
    K --> L["Selection decision + CI/CD rollout"]
```

Reviewer nên nhận **case và invariant** trước khi xem scanner output để không vô thức tin nhãn của một tool. Khi reviewer bất đồng, ghi `CONTESTED`, lưu phân tích guard/actor/route và quyết định cuối. Nếu không thể kết luận, để case ngoài mẫu số chính **nhưng báo số lượng unknown**, không coi unknown là safe.

## 12. Đơn vị đo: finding occurrence khác logical vulnerability

Một lỗi có thể bị báo lặp:

```text
Logic thực:
  OrderRepository.searchByReference(...)
  → SQL text ghép input thiếu binding  (1 root cause)

Semgrep:
  alert A tại dòng 42
  alert B tại dòng 48

CodeQL:
  alert C, call path HTTP controller → repository → Statement
```

Nếu chỉ đếm raw alerts, Semgrep “phát hiện 2” còn CodeQL “phát hiện 1”, mặc dù cả hai nhận ra **một logical problem**. Vì vậy phải quyết định trước:

- **Case-level detection:** một logical vulnerability có được tool nhận ra không? Dùng cho recall theo issue.
- **Occurrence-level precision:** alert cụ thể đúng hay sai? Dùng để đo burden reviewer.
- **Localization quality:** công cụ có chỉ đúng source, sink và remedy không?

Không cộng trộn các mẫu số giữa những metric này. Có thể báo **cả ba** nhưng cần ghi rõ cách deduplicate.

### 12.1. Matching quy tắc cần minh bạch

Không chỉ match `ruleId + file:line`; code refactor đổi số dòng, rule khác nhau có thể chỉ cùng một sink. Quy trình nên dùng **case ID, rule/class, path/symbol, source–sink, method/route, và reviewer**. Các alert không match bất kỳ case nào vẫn phải được xem xét: có thể là **false positive mới** hoặc **lỗi thật ngoài tập đã gắn nhãn**, không được lặng lẽ loại bỏ.

## 13. Ma trận nhầm lẫn (confusion matrix) trong benchmark bảo mật

| Nhãn ground truth / dự báo tool | Tool báo finding | Tool không báo |
|---|---|---|
| **Positive: có vấn đề theo invariant** | **TP** — true positive | **FN** — false negative |
| **Negative: an toàn theo invariant** | **FP** — false positive | **TN** — true negative |

Ví dụ: một query raw SQL có thực sự đưa untrusted input vào query structure trong đường được kiểm tra hay không? Reviewer xác định dựa trên code flow và oracle; scanner output được match tới case. Nếu đúng và có alert phù hợp → TP; nếu có lỗi nhưng scanner không báo → FN.

### 13.1. Các trường hợp không được ép vào bốn ô

- **NOT_ASSESSED:** scanner không được chạy với ngôn ngữ/query/scope cần thiết hoặc DAST thiếu role/route.
- **BLOCKED:** job bị lỗi, timeout, CodeQL database thiếu module, ZAP login thất bại.
- **INCONCLUSIVE/CONTESTED:** ground truth chưa được xác định hoặc matcher mơ hồ.
- **NOT_APPLICABLE:** tình huống nằm ngoài năng lực/phạm vi declared của detector.

Các trường hợp trên **không được tự chuyển thành TN**. Nếu đưa chúng vào FN trong một phép đo end-to-end pipeline, phải nói rõ đó là **coverage failure**, không phải detection failure của một rule đã thực thi.

## 14. Các chỉ số precision, recall và F1

Với các case có nhãn và được đánh giá hợp lệ:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{F1}=\frac{2\,\mathrm{Precision}\,\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}
=\frac{2TP}{2TP+FP+FN}.
\]

Nếu có một tập âm tính được xác định đầy đủ:

\[
\mathrm{Specificity}=\frac{TN}{TN+FP},\qquad
\mathrm{False\ Positive\ Rate}=\frac{FP}{FP+TN}.
\]

**Lưu ý về mẫu số:**

- Nếu `TP + FP = 0` (scanner không báo alert nào), **precision không xác định**, không tự đặt bằng 100%.
- Nếu `TP + FN = 0` (không có positive case nào), **recall không xác định**.
- `F1` chỉ có ý nghĩa khi phép đo cùng định nghĩa đơn vị và mẫu số.
- `TN` phụ thuộc **negative opportunity universe** đã được khai báo; trong quét source tự do, số “không có alert” không hiển nhiên là số TN.
- Accuracy hoặc FPR không nên báo khi không có tập negative cases được kiểm chứng.

### 14.1. Weighted metrics cần minh bạch trọng số

Micro-average gộp số TP/FP/FN qua strata nên bị nhóm đông chi phối. Macro-average tính trung bình theo các lớp lỗi, nhấn mạnh các lớp ít mẫu. Weighted-average phản ánh tỷ trọng được chọn. Không dùng trọng số bí mật để chọn công cụ thắng; báo **per-class** trước, sau đó nêu logic trọng số dựa trên rủi ro và phân bố stack.

## 15. Ví dụ tính toán SAST minh họa trên cùng 100 positive cases

Giả sử Semgrep và CodeQL được cấu hình với các security rules/query packs tương ứng, quét **cùng 220 case IDs** đã được adjudicate. Kết quả **giả định**, không phải benchmark thật:

| SAST tool | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| **Semgrep** | 68 | 14 | 32 | 82,9% | 68,0% | 74,7% |
| **CodeQL** | 78 | 10 | 22 | 88,6% | 78,0% | 83,0% |

Tính Semgrep:

\[
P_{\mathrm{Semgrep}}=\frac{68}{68+14}\approx82{,}9\%,\quad
R_{\mathrm{Semgrep}}=\frac{68}{68+32}=68\%,\quad
F1_{\mathrm{Semgrep}}=\frac{136}{136+14+32}\approx74{,}7\%.
\]

Tính CodeQL:

\[
P_{\mathrm{CodeQL}}=\frac{78}{78+10}\approx88{,}6\%,\quad
R_{\mathrm{CodeQL}}=\frac{78}{78+22}=78\%,\quad
F1_{\mathrm{CodeQL}}=\frac{156}{156+10+22}\approx83{,}0\%.
\]

**Không được kết luận “CodeQL luôn tốt hơn”.** Bảng chỉ có nghĩa trên **bộ dữ liệu, phiên bản, ruleset, matching policy và điều kiện đo giả định** này. Thực tế Semgrep có thể mạnh hơn với custom rules cụ thể; CodeQL có thể không hỗ trợ một lớp framework/flow của dự án; chi phí time-to-fix cũng có thể khác. Kết quả phải được phân tầng theo SQLi/XSS/SSRF/... và kiểm tra độ bất định trước khi ra quyết định.

### 15.1. Một cách kết luận sai

“CodeQL recall 78% so với 68%, nên bỏ Semgrep.” **Sai về lập luận** vì chưa biết 10 TP bổ sung tập trung ở loại lỗi nào, Semgrep có  TP độc quyền không, và CodeQL có đủ thời gian PR không. Có thể **kết hợp** nếu hai công cụ bổ sung cho nhau, nhưng phải đo union/overlap theo logical findings và phần FP tăng thêm.

## 16. Không dùng số liệu DAST chung mẫu số với SAST

Một **panel runtime khác** có 40 positive cases và 60 negative cases về **các vi phạm cấu hình HTTP có thể quan sát bằng passive checks** trên staging. Giả sử ZAP chạy đúng context và tạo:

| Runtime panel | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| **ZAP passive policy findings (minh họa)** | 28 | 7 | 12 | 80,0% | 70,0% | 74,7% |

\[
P=\frac{28}{28+7}=80\%,\quad
R=\frac{28}{28+12}=70\%,\quad
F1=\frac{56}{56+7+12}\approx74{,}7\%.
\]

**Không xếp hạng** ZAP `F1=74,7%` ngang Semgrep `74,7%` rồi kết luận hai công cụ tương đương. Chúng được chấm trên **hai tập nhiệm vụ khác nhau**. Trong cùng một phép đo, baseline passive scan có thể phát hiện thiếu header/cookie policies nhưng **không tự chứng minh SQLi, BOLA, XSS exploit hoặc mọi business-impact**. Nếu muốn so active DAST, phải thiết kế **panel riêng**, phê duyệt target/traffic và oracle an toàn.

## 17. Phân tầng kết quả theo lớp lỗi, framework và độ khó

Một giá trị precision/recall tổng có thể che sự thật quan trọng:

| Stratum | Semgrep illustrative recall | CodeQL illustrative recall | Cách diễn giải |
|---|---:|---:|---|
| JDBC SQL concatenation đơn giản | 90% | 90% | Hai công cụ đều tốt trên mẫu rõ |
| SQL/JPQL dataflow liên hàm | 60% | 85% | Query/model khác nhau; cần kiểm tra build và sinks |
| DOM XSS trong SPA | 80% | 70% | Phụ thuộc JS/TS model, version và rules |
| SSRF URL wrappers | 55% | 75% | Phụ thuộc source–sink, redirect/guard |
| Hard negatives với sanitizer | FP nhiều hơn ở rule rộng | FP ít hơn nếu mô hình phù hợp | Đo triage burden riêng |

**Các tỷ lệ ở bảng này cũng chỉ là tình huống giả định** và không được suy ra từ bảng tổng phần 15 (không phải một phép phân rã số học chính thức). Trong báo cáo thật, phải cung cấp **TP/FP/FN và n theo từng stratum** sao cho số liệu có thể cộng/đối soát; không chỉ ghi phần trăm.

### 17.1. Kỹ thuật phân tích misses

Với từng FN, ghi:

- Tool không có rule/query cho lớp lỗi?
- Lỗi nằm ngoài files/DB/build?
- Source hoặc sink chưa được mô hình hóa?
- Guard được đánh giá sai như sanitizer?
- Dataflow xuyên service/queue không hỗ trợ?
- Alert có xuất hiện nhưng matcher không nhận đúng case?
- Scan timed out hoặc output không hợp lệ?

**Không gộp “không quét được” với “đã quét nhưng không phát hiện”** khi chọn cải tiến.

## 18. Đo false positives và chi phí triage thực tế

Một tool có **precision 90%** nhưng giải thích alert khó đọc có thể tốn thời gian hơn tool precision thấp hơn với đường source–sink rất rõ. Cần đo:

| Thước đo | Đơn vị | Lưu ý |
|---|---|---|
| **FP per 1.000 LOC hoặc per PR** | Số alert đã review | Có thể bị lệch khi ruleset/complexity khác |
| **Median triage time** | Phút/alert | Đo từ lúc reviewer nhận alert đến disposition có bằng chứng |
| **p95 triage time** | Phút/alert | Quan trọng cho backlog khó |
| **Time to first actionable finding** | Phút | Không chỉ scan hoàn thành |
| **Reviewer agreement rate** | % hoặc inter-rater metric | Phân biệt dễ/khó xác minh |
| **Duplicate occurrence rate** | % alerts trùng logical issue | Phải xác định dedup rules |
| **Reopen rate** | % issues tưởng đã xử lý nhưng quay lại | Có thể do fingerprint/coverage/fix sai |

### 18.1. Ví dụ chi phí công việc

Giả sử một tuần có 60 PR, mỗi PR tạo trung bình 3 alerts cần review và reviewer cần 6 phút cho một alert. Ước lượng:

\[
60 \times 3 \times 6 = 1080\text{ phút} = 18\text{ giờ triage/tuần}.
\]

Đây là **giả định minh họa** chưa tính batching, alert trùng, review song song hoặc false-negative cost. Việc giảm số alerts vô ích có thể cải thiện năng suất ngay cả khi scanner có thêm vài phút full scan. Không đặt trọng số thời gian reviewer về 0 chỉ vì quét chạy trong máy.

## 19. Measuring recall: phải tìm lỗi bị bỏ sót một cách chủ động

Nếu chỉ xem những alerts scanner xuất rồi đếm “đúng/sai”, bạn có thể đo **precision** trên alerts đã review, nhưng **không biết recall** vì những lỗi scanner **không báo** chưa được tìm.

Để đo recall:

1. Xây ground-truth positive cases **độc lập** trước khi quét.
2. Đảm bảo có các trường hợp tool đáng lẽ có thể xử lý hoặc ghi capability gap rõ.
3. Chạy các scanners đã pin trên đúng fixture.
4. Với mỗi positive case, xem có alert được match không.
5. Phân loại **FN** nếu ca được quét hợp lệ mà tool bỏ sót; **BLOCKED/NOT_ASSESSED** nếu thiếu coverage.
6. Kiểm tra những positive cases khó bằng người review/khả năng test runtime.

**Không viết “recall 100%” khi chỉ dùng chính alerts của tool để tạo gold labels.** Cách đó loại bỏ mọi lỗi tool không nhìn thấy và làm kết quả tròn trịa một cách sai lệch.

## 20. Tách confidence của scanner khỏi nhãn đúng/sai

Một scanner có thể xuất `confidence` hoặc metadata tương tự. Nhưng để benchmark:

- **True positive** là finding **đúng theo oracle đã định**, không phải scanner ghi `High confidence`.
- **False positive** là cảnh báo được **chứng minh không thỏa định nghĩa lỗi** trong scope test; chưa tái hiện vì thiếu phiên chưa chắc là FP.
- **Risk impact** là bối cảnh dữ liệu/tài khoản/nghiệp vụ; không tự suy từ tên rule hoặc confidence.
- **Policy violation** như thiếu `HttpOnly` trên session cookie có thể được xác nhận chắc chắn, nhưng **ATO** không được suy ra chỉ từ missing flag.

Một đánh giá tốt còn chia precision theo **scanner severity/confidence** để xem liệu những cảnh báo được ưu tiên thực sự có chất lượng cao không. Nếu mức `Critical` có nhiều FP, cần tuning rule và gate triage; không có nghĩa cứ hạ mọi Critical xuống Low.

## 21. Đo thời gian: ít nhất bốn loại latency

Không nên ghi duy nhất `duration=120s` khi hai scanner có pipeline khác nhau.

| Loại thời gian | Định nghĩa | Quyết định được hỗ trợ |
|---|---|---|
| **Cold full-scan wall time** | Từ chuẩn bị môi trường sạch tới report hoàn chỉnh | Scheduled/nightly capacity |
| **Warm full-scan wall time** | Dùng cache hợp lệ, cùng source/ruleset | Hiệu quả khi chạy thường xuyên |
| **Incremental/PR wall time** | Thời gian job quét trên commit/merge-base phù hợp | Feedback latency cho developer |
| **End-to-end security gate latency** | Checkout → scanner → normalization → triage/approval → decision | PR/release time budget |
| **Time to first actionable alert** | Từ khi job bắt đầu tới khi có finding đủ dùng | Khả năng phản hồi sớm |
| **CPU time/memory peak** | Tài nguyên sử dụng, không phải thời gian thực | Runner sizing và chi phí |
| **DAST target runtime** | Crawl/passive/active, session/preflight/cooldown | Tác động tới staging và lịch release |

**Wall time** là thời gian người dùng/pipeline phải chờ; **CPU time** có thể lớn hơn wall time khi nhiều threads chạy song song. Cần đo cả khi dự toán chi phí runner.

### 21.1. Không bỏ qua khởi tạo tốn thời gian của CodeQL

Một phép đo CodeQL có thể gồm:

```text
checkout/restore dependencies
→ CodeQL database creation (build/extraction nếu cần)
→ database analyze (query packs)
→ SARIF export/import
→ triage/gate
```

Nếu so `Semgrep scan end-to-end = 6 phút` với `CodeQL analyze-only = 5 phút` nhưng database creation mất 14 phút, phép so **không cùng ranh giới thời gian**. Có thể báo **analyze-only** để tối ưu nội bộ, nhưng để quyết định CI phải báo **total elapsed** của cả job và ghi cache.

## 22. Warm vs cold cache: kiểm soát biến nhiễu

| Yếu tố | Ảnh hưởng | Cách kiểm soát |
|---|---|---|
| Dependencies/cache | Build/code extraction nhanh hơn khi cache nóng | Đo cold và warm riêng |
| Filesystem cache | Reads khác giữa lượt đầu và lượt sau | Định nghĩa warm-up và chạy xen kẽ |
| Network downloads | Query packs/rules có thể tải chậm | Pin/cache versions; đo download riêng |
| CPU contention | Shared runner ảnh hưởng p95 | Dedicated runner hoặc ghi runner load |
| RAM/IO limits | Tool có thể swap hoặc timeout | Ghi runner specs và throttling |
| Tool parallelism | Wall time giảm nhưng tổng CPU tăng | Ghi thread count/config |
| Compiler mode | CodeQL DB cần đúng build path | Chạy cùng build profile/lockfiles |
| Repository changes | Source tree khác tạo timing/alerts khác | Freeze source SHA |
| Scanner config | Rule pack khác thay độ sâu/time | Pin exact config digest |
| Staging performance | DAST latency phụ thuộc server/load | Isolated environment, fixed dataset |

Một cold scan phải xác định rõ **cái gì bị xóa/reset**. Không xóa các cache không thuộc phạm vi cho phép hoặc tác động máy dùng chung chỉ để làm benchmark. Các kết quả cần đủ điều kiện để người khác lặp lại.

## 23. Thiết kế thí nghiệm thời gian có lặp và đảo thứ tự

Một cách làm:

1. Chuẩn bị runner specs, version tool, source SHA, ruleset và datasets.
2. Chạy một lượt **warm-up không tính** nếu định đo warm mode.
3. Chạy nhiều lần độc lập cho từng công cụ (ví dụ **20 lần** ở pilot), không chỉ một lượt.
4. **Randomize/counterbalance order** của Semgrep và CodeQL để giảm ảnh hưởng cache/CPU nhiệt và thời gian hệ thống.
5. Tách cold vs warm; full vs PR/diff; ghi lỗi/timeout/partial, không xóa khỏi báo cáo.
6. Với DAST, **reset fixture, auth session, rate limits và target state** đúng cách, theo run budget.
7. Ghi `p50`, `p95`, min/max, biến thiên và n, cùng số runs không hoàn thành.
8. Nếu khác biệt gần ngưỡng, tăng mẫu/đánh giá khoảng tin cậy thay vì quyết định vội.

### 23.1. Sơ đồ tổ chức phép đo thời gian có kiểm soát

```mermaid
flowchart TD
    A["Freeze source SHA, ruleset, runner và fixtures"] --> B["Chọn profile: cold full / warm full / PR / DAST"]
    B --> C["Cân bằng thứ tự chạy và khởi tạo môi trường"]
    C --> D["Chạy lặp n lần, ghi wall/CPU/RAM"]
    D --> E{"Run hoàn tất với coverage hợp lệ?"}
    E -- "Không" --> F["Ghi FAILED/TIMEOUT/INCOMPLETE riêng"]
    E -- "Có" --> G["Lưu duration + report hash + findings"]
    G --> H["Tổng hợp p50/p95 và độ biến thiên theo profile"]
    F --> H
    H --> I["Ghép TP/FP/FN, triage cost và CI critical path"]
    I --> J["Review sai số, decision thresholds và re-benchmark"]
```

Sơ đồ cho thấy **latency không thể được chấp nhận tách rời scan health và coverage**. Thời gian của run bị timeout phải được báo như một kết quả thất bại hoặc giới hạn quan sát, không tự dùng nó làm bằng chứng công cụ quét nhanh.

### 23.2. Vì sao không chỉ lấy trung bình?

Một lần full scan có network cold start hoặc runner bị chia CPU sẽ kéo mean lên. **Median (p50)** diễn tả lượt điển hình; **p95** giúp ước lượng các lượt chậm đáng kể trong CI. Với `n=20`, p95 rất nhạy với vài điểm cuối; nên công bố **n và cách tính percentile**, không tuyên bố chắc chắn về tail latency từ số lần quá ít.

**Không loại các run chậm hoặc lỗi một cách tùy tiện**. Phải báo tỷ lệ timeout/partial riêng; một công cụ “nhanh” vì fail trước khi quét xong không tốt hơn công cụ mất thêm thời gian nhưng hoàn tất.

## 24. Full scan, diff scan và rule coverage phải đo riêng

**Semgrep** có thể chạy full scan và trong các cấu hình/phiên bản CLI hỗ trợ **diff-aware scan với baseline commit**. **CodeQL** phụ thuộc quá trình tạo/extract database và cách pipeline tái sử dụng cache; không thể mặc định CodeQL PR scan có semantics tương đương Semgrep diff-aware. Mục tiêu đo nên chia:

| Mode | Phép so có ý nghĩa | Cạm bẫy |
|---|---|---|
| **Cold full SAST** | So recall/precision trên cùng source và toàn scope | DB creation vs analyze-only |
| **Warm full SAST** | So throughput với cache hợp lệ | Cache che chi phí cold builds |
| **PR/incremental SAST** | So **new-finding detection** và turnaround | Miss risk ở hàm cũ có reachability mới |
| **Rule migration** | Chạy hai rulesets trên cùng commit | Newly detected không phải newly introduced |
| **DAST passive** | Runtime policy findings/route coverage/time | Không tự tìm lỗi active/business |
| **DAST active** | Chỉ trong lab được phép, setup/safety riêng | Có thể thay data/tiêu tài nguyên, không tùy tiện benchmark trên production |

Một diff scan chỉ xem code thay đổi có thể chạy rất nhanh nhưng bỏ qua sink cũ được gọi từ route mới. Trong lựa chọn tool, phải xem **mục tiêu an ninh** của PR gate và **full scan** hỗ trợ nhau thế nào.

## 25. Ví dụ chạy Semgrep có lưu report và thông tin cần gắn

```bash
# Minh họa ở repository test đã xác nhận clean checkout.
# Cấu hình rules/security.yml đã được phê duyệt và pin version.
git rev-parse HEAD
semgrep scan --config rules/security.yml \
  --json --output semgrep-full.json .
```

Nếu phiên bản CLI được chọn hỗ trợ `--baseline-commit`:

```bash
# Đòi hỏi Git history chứa merge base thực.
semgrep scan --config rules/security.yml \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr.json .
```

Cần ghi **Semgrep version, config digest, include/exclude scope, source SHA, exit status, report hash, thời điểm và wall time**. Các flags/format/exit behavior có thể khác theo phiên bản và loại chạy; benchmark phải sử dụng CLI/ruleset thực tế đã pin, không dựa vào cú pháp giả định của bản khác.

### 25.1. Không dùng `|| true` để “lấy số liệu”

```bash
# Anti-pattern: làm mất phân biệt scanner error với scan có findings.
semgrep scan --config rules/security.yml . || true
```

Nếu tool crash nhưng script vẫn báo success, timing có thể rất đẹp vì **scan dừng sớm**. Giải pháp là capture exit status **và xác thực report/scope**; quy tắc quyết định security finding được xử lý riêng.

## 26. Ví dụ CodeQL: đo database creation và analysis tách biệt

Một codebase Java thường cần CodeQL database được tạo từ đúng source/build. Ví dụ phân tích một database **đã được tạo hợp lệ**:

```bash
# Cần một CodeQL database phù hợp source/build và query suite có thật.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-security.sarif
```

Thí nghiệm phải ghi **ít nhất**:

```text
source_sha
codeql_version, query_pack_revision, database_language
database_create_duration
analysis_duration
sarif_export_or_import_duration
total_wall_duration
database_build_status, module_coverage, report_sha256
peak_ram, cpu_time, cache_mode
```

Không tính CodeQL full scan là `PASS` nếu database thiếu module. Với build multi-language/monorepo, phải ghi các database và queries theo language, không chỉ lấy một SARIF rồi tuyên bố cả kho mã đã được xét.

## 27. Ví dụ ZAP: thời gian scan và coverage cùng lúc

Một ZAP Baseline có thể dùng để đo **khám phá link/HTTP passive findings** trong staging được cấp phép:

```bash
# Chỉ dùng trên staging có scope cho phép spider các GET an toàn.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

**Không hiểu sai `-m 2`:** đây là một **giới hạn thời gian spider theo phút trong workflow baseline**, không phải cam kết toàn bộ scan hoàn tất trong hai phút. Tool còn có thời gian startup, crawl/passive processing, report export và các bước khác. Giới hạn ngắn có thể tạo **coverage thấp**; không so precision/recall với run thời gian dài mà không ghi khác biệt.

### 27.1. Cần ghi coverage kèm latency

| Dữ liệu | Tại sao cần |
|---|---|
| Target origin, ZAP version/add-ons | Đúng tool và runtime |
| API/HTML routes yêu cầu kiểm tra | Denominator coverage |
| Methods, auth role, tenant | Không nhầm một `401` thành test phân quyền |
| Crawler/passive scan budget | So thời gian hợp lý |
| Số requests, rate limit, timeouts | Tránh ảnh hưởng staging và biết run bị throttle |
| Ứng dụng đang chạy digest/config gì | Không benchmark build cũ |
| Scan result + `unvisited_routes` | Không xem 0 alerts trên route không tới được là an toàn |
| DB/fixture reset và side-effect log | Giữ các run độc lập, có thể tái hiện |

ZAP Baseline không thay thế **active DAST** hoặc **API tests cho BOLA/logic nghiệp vụ**. Khi cần các test động có thay đổi state, phải được phê duyệt, dùng dữ liệu tổng hợp, giới hạn requests và cleanup.

## 28. Bảng thời gian benchmark minh họa

Sau 20 lần lặp trong môi trường runner cố định, có thể có bảng **giả định**:

| Công cụ/profile | p50 wall time | p95 wall time | Ghi chú |
|---|---:|---:|---|
| Semgrep cold full scan | 7,4 phút | 9,1 phút | Gồm setup và xuất JSON |
| CodeQL cold full scan | 22,8 phút | 27,6 phút | Gồm tạo database và analysis |
| Semgrep PR diff scan | 2,0 phút | 3,1 phút | Đúng merge-base, không thay full scan |
| CodeQL PR analysis workflow | 14,6 phút | 18,2 phút | Gồm build/extraction theo pipeline giả định |
| ZAP Baseline passive | 3,4 phút | 4,8 phút | Trên staging với scope cố định, không so trực tiếp SAST |

**Toàn bộ thời gian ở bảng là số giả định để luyện diễn giải**, không phải benchmark thực tế của Semgrep, CodeQL hay ZAP. Thời gian thực phụ thuộc repo, runner, query/ruleset, network, caches, framework, auth và cấu hình target.

### 28.1. Phân tích đúng kết quả

- Với ví dụ SAST, CodeQL có `F1` cao hơn nhưng cold full scan p95 dài hơn.
- Semgrep PR scan có turnaround ngắn nhưng phải xem **new-finding recall** trên bộ PR mới, không lấy full-scan recall áp sang diff scan.
- ZAP passive có mục tiêu và denominator khác: p95 nhỏ không làm nó thay SAST.
- Khi bổ sung triage time, overhead của CodeQL database, import SARIF và review manual, tổng chi phí vận hành có thể thay đổi.
- Không đưa quyết định lên production chỉ từ số liệu minh họa; tổ chức phải đo trên **chính source và target hợp lệ**.

## 29. Thời gian pipeline: song song khác tổng thời gian công cụ

Ví dụ hai job độc lập:

```text
Checkout + dependencies:  3 phút
Semgrep:                  7 phút
CodeQL:                  20 phút
Normalize/gate:           2 phút

Chạy tuần tự: 3 + 7 + 20 + 2 = 32 phút
Chạy song song SAST: 3 + max(7,20) + 2 = 25 phút
```

**Đây là mô hình lý tưởng minh họa**, không bao gồm queue time, giới hạn runner, shared cache locks hoặc cross-job dependencies. Nếu CodeQL cần build riêng, checkout/setup riêng hoặc môi trường khác, cần đo **actual CI critical path** thay vì cộng thời gian theo công thức đơn giản.

### 29.1. Chi phí song song không miễn phí

Hai job chạy song song có thể tăng **runner-minutes**, CPU/RAM và peak concurrency. Khi chọn công cụ, nên tối ưu **feedback latency** và **tổng chi phí** theo ngân sách. Cũng cần xem khả năng người review xử lý alerts đúng hạn; pipeline tự động cực nhanh không có tác dụng nếu queue triage bị nghẽn.

## 30. Đánh đổi precision, recall và latency bằng đường Pareto

Một cấu hình nằm trên **Pareto frontier** nếu không có cấu hình khác **vừa tốt hơn ở ít nhất một mục tiêu, vừa không tệ hơn ở mọi mục tiêu còn lại** (ví dụ tăng recall, giảm false-positive burden và giảm p95 latency). Trong thực tế có thể tồn tại nhiều lựa chọn hợp lý:

- **Semgrep lean ruleset:** nhanh, dễ tác động tới PR, có thể bỏ sót flow phức tạp.
- **Semgrep extended ruleset + taint:** độ bao phủ khác, chi phí có thể tăng; cần đo.
- **CodeQL security pack:** có thể cung cấp trace liên thủ tục tốt cho những framework được model, cần DB/build và runner phù hợp.
- **Semgrep + CodeQL:** có thể tăng unique TP, nhưng FP và runtime có thể tăng; cần đo union.
- **ZAP passive + custom API authorization tests:** runtime evidence bổ sung, không thay SAST.

**Không có cấu hình thắng tuyệt đối trong mọi mục tiêu.** Chọn các ngưỡng tối thiểu theo rủi ro, ví dụ recall lớp lỗi ưu tiên, độ trễ PR ở p95, mức FP reviewer xử lý được, và coverage bắt buộc.

### 30.1. Không dùng điểm tổng hợp không giải thích

Một điểm kiểu `score = 0.4 × F1 + 0.4 × speed + 0.2 × cost` cần chuẩn hóa units, chứng minh trọng số và xử lý safety thresholds. Nếu không, kết quả có thể khuyến khích một scanner nhanh nhưng bỏ sót lỗi Critical. **Hard gate về coverage hoặc risk không nên bị điểm tổng bù trừ**.

## 31. Đo phần bổ sung giữa hai SAST tools

Khi chạy hai công cụ, báo những tập:

| Tập logic | Định nghĩa | Vì sao hữu ích |
|---|---|---|
| `TP_Semgrep_only` | Ground-truth positives chỉ Semgrep phát hiện | Giá trị độc quyền của Semgrep |
| `TP_CodeQL_only` | Positives chỉ CodeQL phát hiện | Giá trị độc quyền của CodeQL |
| `TP_both` | Positives cả hai tìm thấy | Trùng lặp hữu ích cho confidence |
| `FP_Semgrep_only` | False alarms chỉ Semgrep báo | Burden tăng khi thêm Semgrep |
| `FP_CodeQL_only` | False alarms chỉ CodeQL báo | Burden tăng khi thêm CodeQL |
| `FP_both` | Cùng issue bị báo sai ở hai công cụ | Có thể dedupe triage |

Nếu `TP_Semgrep_only=12`, `TP_CodeQL_only=22`, `TP_both=56` thì union TP = `12 + 22 + 56 = 90` trên tập 100 positives. Hai scanner khi đó bổ sung nhau dù CodeQL standalone TP 78 và Semgrep TP 68, **phù hợp về số học với ví dụ phần 15**.

\[
\mathrm{Recall_{union}}=\frac{90}{100}=90\%.
\]

Tuy nhiên, **union precision** còn phụ thuộc tổng FP sau dedup và cảnh báo nằm ngoài bộ mẫu; không tự suy nó bằng max(precision hai tool) hoặc lấy trung bình. Muốn đánh giá có đáng chạy cả hai không, đo cả **incremental recall**, **incremental FP**, **wall time p95** và **time-to-triage**.

## 32. Python pseudocode tính precision/recall từ case IDs

Đoạn dưới minh họa **case-level scoring** sau khi alerts đã được reviewer hoặc matcher đáng tin ánh xạ sang **case IDs**. Không dùng để tự kết luận lỗ hổng trước khi xác thực nhãn.

```python
def score_cases(cases, alerted_case_ids):
    """
    cases: {case_id: "POSITIVE" | "NEGATIVE"}
           Chỉ chứa cases đã gắn nhãn và được quét hợp lệ.
    alerted_case_ids: set case IDs có >=1 alert đúng phạm vi match.
    Những alert không match case nào cần được review và báo riêng.
    """
    valid_labels = {"POSITIVE", "NEGATIVE"}
    assert all(label in valid_labels for label in cases.values())
    assert alerted_case_ids <= set(cases)

    positives = {cid for cid, label in cases.items()
                 if label == "POSITIVE"}
    negatives = set(cases) - positives
    tp = len(positives & alerted_case_ids)
    fp = len(negatives & alerted_case_ids)
    fn = len(positives - alerted_case_ids)
    tn = len(negatives - alerted_case_ids)

    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (2 * tp / (2 * tp + fp + fn)
          if (2 * tp + fp + fn) else None)
    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": precision, "recall": recall, "f1": f1,
    }
```

**Giới hạn:** hàm không đếm alerts **không thuộc hoặc không match** bộ cases và mặc định một case có nhiều occurrences được gộp. Trong benchmark thực, lưu chúng vào `unmapped_alerts` để review, có thể làm mẫu lớn hơn; nếu không, precision sẽ bị **tăng giả**. `BLOCKED/NOT_ASSESSED/CONTESTED` phải được thống kê riêng, không lặng lẽ loại rồi không công bố.

### 32.1. Đầu vào mẫu và kiểm tra số học

```python
# Fixture nhỏ chứng minh công thức, không phải số liệu công cụ thực.
cases = {
    "SQL-1": "POSITIVE",
    "SQL-2": "POSITIVE",
    "XSS-1": "POSITIVE",
    "SAFE-1": "NEGATIVE",
    "SAFE-2": "NEGATIVE",
}
reported = {"SQL-1", "SQL-2", "SAFE-1"}
result = score_cases(cases, reported)

# TP=2, FP=1, FN=1, TN=1
# precision=2/3, recall=2/3, F1=2/3.
```

Mọi phép đo production nên có **automated tests cho matcher, denominator và báo cáo UNASSESSED** trước khi dùng làm bằng chứng chọn công cụ.

## 33. Kiểm tra độ ổn định của kết quả và bất định thống kê

Số liệu trên bộ nhỏ có thể dao động lớn. Ví dụ tool phát hiện 8/10 lỗi không đủ để khẳng định recall thực luôn 80%. Cần:

- Công bố **n positive và n negative** theo từng class, không chỉ percentages.
- Với tỷ lệ precision/recall, dùng **confidence intervals** phù hợp khi đủ điều kiện; cân nhắc cluster theo module/repository thay vì coi mọi occurrence độc lập.
- Khi so hai công cụ trên cùng cases, dùng **paired comparison** thay vì coi hai bộ mẫu độc lập; xem discordant cases.
- Với thời gian, dùng nhiều runs và xem **median/p95, biến thiên, timeout rate**; bootstrap có thể hữu ích nhưng cần n và sampling assumptions.
- Test độ nhạy khi thay trọng số module, ruleset, cache mode và lớp lỗi.
- Đặt holdout và đo lại sau tuning để tránh chọn cấu hình “học thuộc” dataset.

Một chênh lệch 1–2 điểm phần trăm trên vài chục cases có thể **không đủ cơ sở** để chọn một công cụ dài hạn; cân nhắc thêm khả năng tích hợp, support stack, cost và phản hồi người sửa.

## 34. Khả năng duy trì theo thời gian: benchmark một lần không đủ

Khi công cụ hoặc ứng dụng thay đổi:

| Thay đổi | Ảnh hưởng tới phép so | Việc cần làm |
|---|---|---|
| Nâng Semgrep ruleset | New findings trên code cũ, FP profile khác | Re-benchmark, phân loại newly detected |
| Nâng CodeQL packs/models | Dataflow đổi, thời gian DB/analyze đổi | Re-run labeled fixtures, ghi pack revisions |
| Refactor Java/Spring | Call paths/annotations khác | Update case mapping, giữ lịch sử |
| UI chuyển sang SPA | Crawler passive bỏ nhiều route | Thêm browser/API coverage |
| Auth/tenant model đổi | Tác động BOLA và preflight khác | Cập nhật synthetic actors/oracles |
| Runner upgrade | Timing khác do CPU/RAM/cache | Cắm mốc phần cứng/version mới |
| Repo tăng gấp đôi | Full scan duration đổi | Đo scaling và phân vùng job |
| Security policy thay | Ngưỡng chặn/risk tiers đổi | Shadow evaluation, audit các decision deltas |

Một công cụ “tốt nhất” trên fixture năm trước có thể không còn tốt khi stack đổi. Theo dõi **drift** là một phần chi phí vận hành lựa chọn công cụ.

## 35. Ma trận quyết định công cụ theo mục tiêu DevSecOps

Một bảng quyết định không nên chỉ có cột “điểm số”. Gợi ý:

| Tiêu chí | Semgrep | CodeQL | OWASP ZAP |
|---|---|---|---|
| **Primary target** | Source patterns/taint tùy rules/config | Semantic/dataflow queries trên DB | Runtime HTTP/browser behavior |
| **Best fit** | Rule review nhanh, custom patterns, PR SAST | Điều tra source–sink sâu, scheduled/pre-merge SAST | Staging passive scan, approved DAST |
| **Setup dependency** | Languages/rules/config đúng | Build/extract DB và query packs | Deployed target, scope/auth, test accounts |
| **Quality evidence** | Rule ID, locations, taint trace nếu có | Code flows, locations, SARIF | HTTP findings, request/response và runtime context |
| **Latency concern** | Scan/ruleset size, filesystem | Database build/extraction/query compute | Spider coverage, server latency, auth workflows |
| **False-positive concern** | Broad patterns, missing sanitizer context | Incomplete models, guard semantics | Header/context interpretation, business impact |
| **Key coverage gap** | Unmodeled paths/rules/unsupported language | Missing DB module, framework query limits | Unvisited/auth routes, passive-only limitations |
| **CI/CD placement** | PR/full scan theo đo đạc | PR/pre-merge/nightly theo budget | Staging/release/periodic authorized |
| **Không thay thế** | Runtime behavior | Runtime behavior | Static source coverage |

**Bảng là khung lựa chọn**, không phải xếp hạng tuyệt đối. Nếu pipeline cần kiểm chứng BOLA, bổ sung **API authorization tests với hai account/tenant**, chứ không chờ một scanner tự suy quy tắc owner. Để test secret management, cân nhắc rule/quy trình phù hợp và không dùng DAST để “dò” secret.

### 35.1. Áp các ngưỡng lựa chọn minh bạch

Một hội đồng kỹ thuật có thể đặt:

1. **Bắt buộc:** coverage cho module và ngôn ngữ trọng yếu; không chấp nhận scanner fail-open.
2. **Bắt buộc:** recall tối thiểu cho các lớp lỗi ưu tiên trên dataset đã duyệt, với các giới hạn thống kê.
3. **Vận hành:** p95 PR security feedback nằm trong budget, reviewer có khả năng triage.
4. **Rủi ro:** findings mới mức chặn phải có đường xác minh, không phụ thuộc scanner một cách mù quáng.
5. **Chi phí:** runner time, scan platform, license/maintenance, rule authoring, training và remediation.
6. **Evidence:** report format, versioning, fingerprints, source/build binding và audit integration.

Nếu hai công cụ đều đạt ngưỡng bắt buộc, sử dụng Pareto/cost trade-offs; **không cho điểm tốc độ bù trừ một thiếu hụt coverage Critical chưa có kế hoạch kiểm soát**.

## 36. Kịch bản lựa chọn triển khai theo từng giai đoạn

Giả sử nhóm có monorepo Java/Spring + TypeScript và PR cần phản hồi sớm:

**Giai đoạn 1 — nhanh nhưng có kiểm soát:** chạy Semgrep với approved ruleset trên PR, lưu JSON/SARIF, xác minh source SHA/coverage và triage new High. Các đường auth, SQL/JPQL và config thay đổi phải có review và negative tests.

**Giai đoạn 2 — bổ sung chiều sâu tĩnh:** chạy CodeQL với database extraction chính xác cho Java/TypeScript ở pre-merge hoặc nightly tùy p95 CI thực tế, kiểm tra những TP/FN độc quyền. Không cho module CodeQL build thất bại tự thành PASS.

**Giai đoạn 3 — xác minh runtime:** triển khai artifact bất biến tới staging cô lập, chạy ZAP Baseline cho bề mặt passive phù hợp và API/browser tests theo role/tenant; DAST active chỉ khi đã phê duyệt và giới hạn.

**Giai đoạn 4 — tối ưu:** dùng labeled benchmark theo lớp lỗi, đo false positives và review latency, điều chỉnh ruleset; không suppress chỉ để đạt target time. Kiểm soát cập nhật policy, exceptions và báo cáo phát hành.

**Giai đoạn 5 — định kỳ đánh giá lại:** khi thêm framework, nâng scanner, thay auth model, đổi phần cứng runner hoặc mở endpoint mới, re-benchmark; ghi rõ dữ liệu lịch sử không còn so trực tiếp nếu scope/version đổi.

### 36.1. Một kiến trúc pipeline có thể diễn giải

```mermaid
flowchart TD
    A["PR: exact source SHA + policy revision"] --> B["Semgrep PR scan + unit tests"]
    B --> C{"Coverage và report hợp lệ?"}
    C -- "Không" --> X["BLOCKED, không tự PASS"]
    C -- "Có" --> D["PR risk/triage gate"]
    D --> E["CodeQL deeper scan theo budget"]
    E --> F["Build immutable artifact digest"]
    F --> G["Deploy isolated staging + auth fixtures"]
    G --> H["ZAP passive / approved checks + API/browser tests"]
    H --> I{"Runtime identity, route và role coverage đạt?"}
    I -- "Không" --> Y["BLOCKED / NEEDS_REVIEW"]
    I -- "Có" --> J["Release gate theo risk + evidence"]
    K["Periodic full SAST benchmark + metrics"] --> L["Ruleset/selection adjustment có review"]
    L --> A
```

Không xem sơ đồ trên là cấu hình chạy: mỗi stage cần runner, quyền, scripts và output validations phù hợp. Với công cụ không hỗ trợ tổ chức hoặc ngôn ngữ, điều chỉnh profile nhưng vẫn giữ **mục tiêu phát hiện và phép đo**.

## 37. Báo cáo benchmark tối thiểu để người khác kiểm chứng

Một manifest/tóm tắt **giáo dục**, không phải schema chính thức của Semgrep/CodeQL/ZAP:

```yaml
benchmark_id: sast-dast-tools-2026-12
dataset:
  revision: labeled-cases-v3
  source_commit: "<FULL_SOURCE_SHA>"
  positive_cases_sast: 100
  negative_cases_sast: 120
  positive_cases_dast: 40
  negative_cases_dast: 60
  labeling_protocol_ref: "review-protocol-v2"
  unresolved_cases: 0
environment:
  runner_profile: "dedicated-linux-medium"
  cpu_and_memory_ref: "<RUNNER_SPEC_VERSION>"
  cache_profiles: [cold, warm]
  runs_per_profile: 20
  staging_target_digest: "sha256:<SYNTHETIC_STAGING_DIGEST>"
  staging_fixture_revision: "synthetic-actors-v4"
tools:
  semgrep:
    version: "<PINNED_SEMGREP_VERSION>"
    ruleset_digest: "<SEMGREP_RULESET_DIGEST>"
    report_ref: "reports/semgrep.json"
    report_sha256: "<SEMGREP_REPORT_HASH>"
  codeql:
    version: "<PINNED_CODEQL_VERSION>"
    query_pack_ref: "<CODEQL_PACK_REVISION>"
    report_ref: "reports/codeql.sarif"
    report_sha256: "<CODEQL_REPORT_HASH>"
  zap:
    version: "<PINNED_ZAP_VERSION>"
    scan_context: "<APPROVED_CONTEXT_REVISION>"
    mode: passive_baseline
    report_ref: "reports/zap.json"
    report_sha256: "<ZAP_REPORT_HASH>"
methodology:
  matching_revision: "logical-issue-matcher-v2"
  negative_case_policy: "explicit_adjudicated_cases"
  not_assessed_reported_separately: true
  time_profiles: [cold_full, warm_full, pr_incremental]
  measure: [TP, FP, FN, precision, recall, F1, p50_wall, p95_wall]
review:
  owner: appsec-evaluation-team
  approved_policy_ref: "tool-selection-policy-v4"
```

**Các version, số liệu và đường dẫn ở đây chỉ là ví dụ thiết kế**. Khi dùng trong tổ chức, báo cáo phải dẫn tới report và raw observations **đã redact**, có nguồn/nhãn độc lập, hash và quyền truy cập phù hợp. Đừng chỉ lưu số % trong slide rồi không còn cách tính lại.

## 38. Case study: vì sao phép so “năm phút so với hai mươi phút” sai?

Một nhóm thử:

```text
Semgrep:
  chạy trên Java và TypeScript, scope 90% modules
  runtime quan sát: 5 phút
  75 alerts

CodeQL:
  chạy Java, database chỉ chứa orders-api
  analysis-only: 20 phút (DB create chưa tính)
  40 alerts

ZAP:
  chạy baseline không có session đăng nhập
  crawl được /login và public homepage
  runtime quan sát: 3 phút
  0 alerts
```

### 38.1. Các vấn đề trong phép thử

1. **Không cùng scope SAST:** CodeQL chỉ có `orders-api`, Semgrep có nhiều module hơn.
2. **Không cùng time boundary:** CodeQL chỉ đếm analysis, chưa đếm database build.
3. **Không có ground truth:** 75 và 40 alerts không cho biết TP/FP/FN.
4. **Không có negative cases:** không đo false-positive burden đầy đủ.
5. **DAST thiếu auth:** ZAP không thấy route quan trọng; `0 alerts` không chứng minh an toàn.
6. **Không có repeat runs:** một lượt không đủ ước lượng p95.
7. **Không có tool/ruleset/source identities:** không tái hiện được kết quả.
8. **Không có impact assessment:** chưa biết các lớp lỗi Critical có được tìm không.

### 38.2. Thiết kế lại

- Chụp source SHA và full module inventory, sửa CodeQL DB coverage.
- Dùng một panel SAST thống nhất, pin tool/rulesets và label độc lập.
- Tách cold/warm/full/PR time và đo total wall time.
- Seed staging tổng hợp, xác minh ZAP/API sessions và route coverage.
- Tính precision/recall/F1 theo lớp; ghi NOT_ASSESSED/BLOCKED riêng.
- Thêm reviewer triage time và chi phí runner.
- Chạy đủ lượt và tạo report có n, median/p95, unmatched alerts, FN analysis.
- Chọn tool/pipeline theo ngưỡng rủi ro và latency, không theo số alerts.

## 39. Bài tập: ra quyết định trên hai profile benchmark

Giả sử nhóm cần chính sách PR nhanh với Java/Spring và kiểm thử runtime trước release. Hai profile SAST có kết quả minh họa:

| Profile | TP | FP | FN | p95 PR wall time | Reviewer cost (ước lượng) |
|---|---:|---:|---:|---:|---|
| **A — Semgrep đã tuning** | 68 | 14 | 32 | 3,1 phút | 7 phút/FP |
| **B — CodeQL đã cấu hình** | 78 | 10 | 22 | 18,2 phút | 9 phút/FP |
| **A+B cùng dataset** | 90 TP (union) | Chưa đo sau dedup | 10 | Phụ thuộc critical path | Chưa đo |

**Câu hỏi:**

1. Tính precision, recall và F1 của A và B; kiểm tra với phần 15.
2. Tại sao chưa được tính precision union của A+B?
3. Nếu budget PR p95 là 10 phút, có nên bỏ B không? Xem xét pre-merge/nightly và risk threshold.
4. Nếu các 10 FN của union tập trung ở loại lỗi nguy hiểm, quyết định có thay đổi không?
5. Nếu A nhanh vì không quét `billing-api`, A có đạt điều kiện benchmark không?
6. Nếu người review dành nhiều giờ cho FP, điều chỉnh phương án thế nào?
7. ZAP 0 alerts nhưng không login được: status và hành động đúng?
8. Đề xuất một pipeline ba lớp với evidence, owner và release gate minh bạch.

### 39.1. Hướng giải

- **A:** precision `68/82≈82,9%`, recall `68%`, F1 `136/182≈74,7%`.
- **B:** precision `78/88≈88,6%`, recall `78%`, F1 `156/188≈83,0%`.
- **Union:** TP 90, FN 10; FP phải tính từ **logical false alarms sau dedup**, không cộng mù hai FP counts hoặc lấy precision trung bình.
- **Budget:** A phù hợp phản hồi PR nhanh theo giả định, B có thể chạy **pre-merge/nightly** hoặc song song tùy đường critical và policy. Nếu có lỗi Critical độc quyền của B, phải có điểm kiểm soát trước phát hành.
- **Coverage:** A không đủ nếu bỏ billing bắt buộc; phải `BLOCKED/NOT_ASSESSED` và bổ sung phép kiểm tương đương theo policy.
- **DAST:** ZAP không tới API là **INCOMPLETE/BLOCKED**, không được xem 0 alerts là PASS.

Đây không phải lời khuyên mua hay chốt công cụ từ dữ liệu thật, chỉ là **cách sử dụng số liệu để ra quyết định**.

## 40. Gherkin: điều kiện nghiệm thu benchmark và CI/CD

```gherkin
Feature: Chọn SAST/DAST bằng độ chính xác và thời gian quét có chứng cứ

  Scenario: Không dùng alert count để thay precision
    Given benchmark có 100 positive cases và 120 negative cases đã review
    And Semgrep tạo 68 matched TP và 14 matched FP
    And 32 positive cases không được Semgrep phát hiện
    When evaluator tính quality metrics
    Then precision xấp xỉ 82.9 phần trăm
    And recall bằng 68 phần trăm
    And F1 xấp xỉ 74.7 phần trăm

  Scenario: Không tính recall từ scanner output mà không có ground truth
    Given một scanner chỉ xuất danh sách alerts
    And không có nhãn cho các lỗi bị bỏ sót
    When hệ thống tạo bảng benchmark
    Then recall được đánh dấu UNKNOWN
    And không công bố recall là 100 phần trăm

  Scenario: Scanner thiếu coverage không được coi an toàn
    Given CodeQL database thiếu module billing-api bắt buộc
    When job xuất SARIF với không có finding trong module đó
    Then trạng thái module là NOT_ASSESSED hoặc BLOCKED
    And gate không tự PASS vì không có alert

  Scenario: Cold và warm scans được báo riêng
    Given source SHA và ruleset không đổi
    And benchmark có các run cold và warm
    When hệ thống tổng hợp timing
    Then p50 và p95 được tính riêng cho từng profile
    And số lượng runs và timeout được công bố

  Scenario: ZAP không đăng nhập được không chứng minh route an toàn
    Given DAST yêu cầu role CUSTOMER và marker tổng hợp
    And login preflight không xác minh được session
    When ZAP Baseline trả 0 alerts trên authenticated API
    Then API coverage là INCOMPLETE
    And release gate báo BLOCKED nếu coverage đó bắt buộc

  Scenario: Công cụ SAST bổ sung nhau phải đo union theo logical issues
    Given Semgrep và CodeQL có overlapping TP trên cùng labeled dataset
    When evaluator tính union recall
    Then một logical vulnerability được tính tối đa một TP
    And false alerts được deduplicate theo quy tắc đã duyệt
    And unmatched alerts không bị bỏ khỏi báo cáo

  Scenario: Thay ruleset cần benchmark lại
    Given tool version hoặc security ruleset thay đổi
    And current run có thêm findings trên source không đổi
    When hệ thống so kết quả benchmark
    Then findings được xem xét theo NEWLY_DETECTED
    And báo cáo lưu phiên bản source, tool, ruleset và scope
```

Các kịch bản Gherkin là **tiêu chí kiểm chứng**; để chạy cần step definitions, benchmark dataset/manifest, matcher, metrics calculator, scanner wrappers và CI assertions. Không tự coi viết Gherkin là đã có một benchmark tái hiện.

## 41. Checklist trước khi công bố bảng so sánh

- [ ] Đã viết câu hỏi quyết định: PR feedback, full scan, runtime gate hay cost optimization.
- [ ] Phân biệt SAST với DAST, không so F1 trên hai dataset khác loại.
- [ ] Dataset có repository/stack/role/tenant đại diện cho hệ thống cần chọn.
- [ ] Tất cả credentials/data trong benchmark là synthetic hoặc dữ liệu được cấp quyền.
- [ ] Có ground truth **độc lập với output scanner**, protocol gắn nhãn và reviewer.
- [ ] Tách POSITIVE, NEGATIVE, CONTESTED, NOT_ASSESSED và BLOCKED.
- [ ] Có hard negatives và cases liên hàm/framework-specific, không chỉ demo lỗi rõ ràng.
- [ ] Báo số cases mỗi class/module/complexity, không chỉ tỷ lệ tổng.
- [ ] Có holdout khi tuning rules, không đánh giá chỉ trên dữ liệu đã dùng để chỉnh rule.
- [ ] Match alerts tới logical cases bằng phương pháp rõ, không chỉ file:line.
- [ ] Duplicates và unmatched alerts được thống kê, không loại bỏ ngầm để tăng precision.
- [ ] TP/FP/FN/TN được định nghĩa theo cùng đơn vị; mẫu số precision/recall/F1 rõ.
- [ ] Không báo precision/recall khi mẫu số bằng 0 hoặc ground truth chưa biết.
- [ ] Báo per-class precision/recall và uncertainty nếu sample size hạn chế.
- [ ] Báo capability gaps và coverage riêng, không tự coi scanner không hỗ trợ là safe.
- [ ] Tool versions, Semgrep config, CodeQL query packs, ZAP addons/context được pin/ghi lại.
- [ ] Source SHA, CodeQL DB build context, image digest và staging config được xác minh.
- [ ] Đo **cold full**, **warm full** và **PR/incremental** thành những profile khác.
- [ ] Thời gian CodeQL bao gồm DB creation/build khi so end-to-end, không chỉ analysis.
- [ ] DAST đo cả auth preflight, route/method coverage, scan time và fixture reset.
- [ ] Có n, warm-up, randomized run order, median/p95 và timeout/partial counts.
- [ ] Shared runner CPU/network/cache là biến nhiễu đã kiểm soát hoặc ghi nhận.
- [ ] Có review time, false-positive burden, runner cost và time-to-first-actionable.
- [ ] Nếu chạy hai tool, đo overlap, unique TP, FP union và latency critical path.
- [ ] Không dùng số alert thô hoặc điểm tổng tùy ý để che thiếu coverage Critical.
- [ ] Không che scanner failure bằng `|| true`, không quy output rỗng thành 0 vulnerabilities.
- [ ] ZAP chỉ chạy trên target được phê duyệt, có scope, rate/time budgets và dữ liệu giả.
- [ ] Kết quả “nhanh” không được tạo bằng cách giảm required rules/scope không được duyệt.
- [ ] Đã kiểm tra data drift và lên kế hoạch benchmark lại khi thay ruleset/framework/hardware.
- [ ] Selection decision có owner, version, điều kiện chặn, monitoring và audit trail.
- [ ] Không dùng bảng số liệu minh họa trong bài này như performance claims của công cụ thực.

## 42. Tổng kết

**So sánh độ chính xác và thời gian quét trên dữ liệu đại diện** đòi hỏi thiết kế phép thử công bằng trước khi chạy công cụ. Cần có **ground truth và negative cases**, định nghĩa đơn vị logical finding, tính **TP/FP/FN, precision, recall, F1** cùng **coverage**, phân tích false negatives và chi phí triage. Về thời gian, phải so cùng ranh giới **cold/warm/full/PR**, tính cả CodeQL database creation và DAST runtime preflight, chạy lặp với runner/config có thể tái hiện, báo **p50/p95 và tỷ lệ incomplete**.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep và CodeQL** có thể bổ sung cho nhau ở static patterns và dataflow, còn **OWASP ZAP** cung cấp lớp bằng chứng động trên ứng dụng đang chạy. Không ép chúng so chung mẫu số, không coi `0 alerts` là “an toàn” khi không có coverage, và không chọn công cụ chỉ theo thời gian quét. **Công cụ phù hợp là công cụ đáp ứng những rủi ro cần kiểm soát với bằng chứng đúng, phạm vi rõ, thời gian/chi phí vận hành chấp nhận được và khả năng tích hợp vào CI/CD mà không tạo kết quả xanh giả.**
