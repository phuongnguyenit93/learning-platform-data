# Triển khai cổng theo giai đoạn để giảm nhiễu và bảo đảm khả thi

Hãy hình dung một nhóm vừa bật Semgrep, CodeQL và OWASP ZAP trong CI/CD. Tuần đầu, scanner báo 420 kết quả từ các module cũ; vài rule phát hiện trùng cùng một đường SQL, còn ZAP thường bị chuyển về trang đăng nhập nên lúc có 0 alerts, lúc có hàng chục phản hồi bất thường. Nếu nhóm lập tức cấu hình **“bất kỳ cảnh báo nào cũng chặn merge”**, developer không thể làm việc, đội bảo mật không đủ sức review và mọi người có động lực tắt rule. Nhưng nếu chỉ chạy scanner để có biểu tượng xanh mà không xử lý finding, cổng chất lượng không giúp giảm rủi ro.

Giải pháp không phải bỏ cổng hoặc cố định một ngưỡng severity cho mọi ứng dụng. Cần **triển khai theo giai đoạn (phased rollout)**: trước tiên đo độ tin cậy của công cụ và tạo đường tiếp nhận kết quả; sau đó cảnh báo có bối cảnh; tiếp theo chặn một tập **phát hiện mới, đáng tin cậy và có thể sửa**; cuối cùng mở rộng cổng theo rủi ro, loại dịch vụ, đường dẫn kiểm thử và năng lực xử lý của tổ chức.

Trong module **DEVSECOPS_SAST_DAST**, **SAST** như Semgrep và CodeQL phân tích mã nguồn, luồng dữ liệu và mẫu cấu trúc; **DAST** như OWASP ZAP quan sát ứng dụng đang chạy. Hai kỹ thuật có loại nhiễu và điểm mù khác nhau. Chủ đề thuộc chương **Cổng chất lượng**: thiết kế chính sách và quy trình CI/CD để **giảm cảnh báo sai, giữ tốc độ phát triển và không đánh đổi chất lượng bằng cách bỏ quét hoặc che bằng chứng**.

> **Giới hạn thực hành:** ví dụ chỉ dùng repository/ứng dụng lab và staging được phép, các host `*.example.test`, dữ liệu giả và tài khoản kiểm thử. Không chạy active DAST ngoài phạm vi đã duyệt, không tự gửi payload gây hại vào production. Các ngưỡng số trong bài là **minh họa cách ra quyết định**, không phải tiêu chuẩn bắt buộc cho mọi tổ chức.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao cổng chất lượng cần xét **tính hợp lệ của lượt quét, finding, độ bao phủ và ngoại lệ**, chứ không chỉ tổng số alerts.
2. Thiết kế các giai đoạn **inventory/observe, advisory, narrow blocking, expanded risk-based blocking và continuous tuning**.
3. Lập baseline có version, nhận diện **finding mới so với tồn đọng** mà không biến baseline thành cách chấp nhận rủi ro vĩnh viễn.
4. Chọn tiêu chí chặn dựa trên **độ tin cậy, khả năng tác động, vị trí mã thay đổi, mức độ khẩn cấp, khả năng sửa và owner**.
5. Xây quy trình triage **confirmed, false positive, needs review, accepted risk, not tested** có evidence, approval và expiry.
6. Chọn mức kiểm thử DAST theo môi trường, tính chất endpoint, session/fixture và rủi ro side effect.
7. Viết policy-as-code và tích hợp gate vào CI/CD với trạng thái **PASS, WARN, BLOCK, INCOMPLETE và EXCEPTION** được phân biệt.
8. Đo tỷ lệ nhiễu, thời gian triage, tỷ lệ finding mới, độ bao phủ, mức fail-open và tác động developer để điều chỉnh ngưỡng.
9. Phân biệt **giai đoạn quan sát** với việc cho phép vô điều kiện; xác định thời điểm phải chuyển sang blocking hoặc áp dụng biện pháp bù.
10. Lập kế hoạch rollout/rollback chính sách mà không xóa các finding bảo mật đã có hoặc làm mất bằng chứng.

## 2. Cổng chất lượng là một quyết định theo chính sách

### 2.1. Cổng không phải màn hình số cảnh báo

Một cổng chất lượng (*quality gate*) là bước **đánh giá điều kiện xác định trước** rồi trả quyết định cho một hành động: có được merge PR, tạo release, promote sang staging, triển khai production hay yêu cầu người có thẩm quyền review.

Ví dụ:

```text
Source PR: fix/C-042
Semgrep: completed, 2 raw alerts
CodeQL: completed, 1 raw result
DAST: not scheduled at PR stage

Normalized finding:
  F-017: new SQL concatenation at a reachable server sink
  confidence: confirmed by reviewer
  policy: block new confirmed high-risk injection findings

Decision:
  PR_GATE = BLOCK
  reason = F-017 violates the new-code policy
```

Gate chặn **vì một điều kiện cụ thể**, không phải vì có ba alerts. Nếu cả ba alerts cùng mô tả một root cause, có thể là **một logical finding** có nhiều nguồn; vẫn phải bảo toàn cả ba bản report gốc.

### 2.2. Bốn trục khác nhau của một lần chạy

| Trục | Câu hỏi | Ví dụ trạng thái |
| --- | --- | --- |
| **Execution** | Scanner/process đã chạy và kết thúc theo plan? | COMPLETED, FAILED, TIMED_OUT |
| **Analysis validity** | Có quét đúng commit/build, rule, route, role và dữ liệu? | VALID, PARTIAL, INVALID |
| **Security assessment** | Finding nào có bằng chứng và còn mở? | CONFIRMED, NEEDS_REVIEW, FALSE_POSITIVE |
| **Policy decision** | Hành động tiếp theo được phép theo chính sách? | PASS, WARN, BLOCK, INCOMPLETE, EXCEPTION |

Một run có thể **execution COMPLETED, analysis VALID nhưng gate BLOCK** do có SQL injection đã xác nhận. Một run khác **0 alerts nhưng analysis INVALID** vì CodeQL database không được trích xuất hoặc ZAP chỉ thấy trang login: gate phải thể hiện **INCOMPLETE**, không gọi là an toàn.

### 2.3. SAST và DAST không có cùng kiểu “đã kiểm tra”

SAST cần biết **source commit, ngôn ngữ, module, rulepack/query suite, parser/extraction**. Một `results: []` của SARIF không chứng minh toàn repository đã được phân tích nếu database CodeQL được tạo từ commit khác hoặc chỉ trích xuất một module.

DAST cần biết **deployed build/image digest, host, ingress, account/role/tenant, session state, business fixture, route và scan mode**. Một ZAP alert count bằng 0 không chứng minh endpoint bảo vệ an toàn nếu scanner nhận `302 /login` rồi `200 text/html` thay vì đi vào API.

Gate phải hiểu **preconditions và độ bao phủ** trước khi đánh giá findings. Phần này là điều kiện bắt buộc ngay từ giai đoạn đầu, không nên trì hoãn đến lúc bật chặn lỗi bảo mật.

### 2.4. Trạng thái cổng nên diễn đạt chính xác

| Gate status | Ý nghĩa nên dùng |
| --- | --- |
| **PASS** | Các điều kiện bắt buộc của policy được đáp ứng trong scope và thời điểm đã xác minh |
| **WARN** | Có dữ liệu đáng review nhưng policy giai đoạn hiện tại không chặn; cần owner/action |
| **BLOCK** | Có điều kiện cấm hoặc rủi ro vượt ngưỡng đã xác nhận, hoặc lỗi bắt buộc theo policy |
| **INCOMPLETE** | Không đủ điều kiện đánh giá: scanner lỗi, thiếu coverage, sai build, thiếu artefact |
| **APPROVED_EXCEPTION** | Quyết định có thẩm quyền cho ngoại lệ giới hạn scope, thời hạn và biện pháp bù |
| **NOT_APPLICABLE** | Loại phép kiểm tra không áp dụng theo kiến trúc/phạm vi và có lý do được duyệt |

**WARN không đồng nghĩa false positive.** **INCOMPLETE không đồng nghĩa không có lỗi.** **APPROVED_EXCEPTION không đồng nghĩa đã sửa.** Tách các nhãn này từ đầu giúp giảm tranh cãi và cho phép mở rộng chính sách mà không phải tái diễn giải dữ liệu cũ.

## 3. Vì sao bật blocking hàng loạt thường phản tác dụng?

### 3.1. Nhiễu có nhiều nguồn

Không phải mọi alert gây phiền là false positive. Có thể gặp:

1. **True positive tồn đọng:** điểm yếu thật có từ lâu nhưng chưa có owner/capacity sửa.
2. **False positive:** rule sai về một hypothesis do thiếu model của sanitizer/framework hoặc ngữ cảnh.
3. **Duplicate:** Semgrep và CodeQL cùng chỉ vào một sink; ZAP báo nhiều biến thể cùng root cause.
4. **Low-actionability:** cảnh báo chung thiếu vị trí/đường tái hiện/khuyến nghị xử lý.
5. **Unstable scan:** rule/query thay đổi làm cùng PR lúc pass lúc fail.
6. **Invalid DAST:** session hết hạn, target trả 429, scanner vào login hoặc dùng fixture không tồn tại.
7. **Scope drift:** pipeline bất ngờ quét thêm/generated code hoặc mất các module cũ.
8. **Policy mismatch:** một informational finding đang bị xử lý như lỗi release-blocking.

**Phải phân loại được nguồn nhiễu trước khi quyết định cách giảm.** Tắt tất cả alerts để có CI xanh làm giảm tín hiệu cùng với nhiễu và có thể che finding quan trọng.

### 3.2. Đường phản hồi khi cổng gây gián đoạn

```mermaid
flowchart TD
    A[Bật chặn tất cả alerts] --> B[PR liên tục đỏ vì backlog và false positives]
    B --> C[Reviewer quá tải / developer chờ]
    C --> D[Áp lực disable rule, exclude module, suppress rộng]
    D --> E[Giảm coverage và mất khả năng quan sát]
    E --> F[Dashboard xanh nhưng rủi ro không giảm]
```

Đây không phải lý do để không chặn một lỗ hổng đã xác nhận với mức tác động không chấp nhận được. Nó là lý do **chọn tập blocking đầu tiên nhỏ, chính xác, có người hỗ trợ sửa và có điều kiện mở rộng rõ ràng**.

### 3.3. Đo tiếng ồn bằng nhiều chỉ số

| Chỉ số | Định nghĩa gợi ý | Giới hạn |
| --- | --- | --- |
| **False-positive review rate** | Số finding được reviewer bác bỏ có căn cứ / số finding đã review | Phụ thuộc bộ mẫu và năng lực reviewer |
| **Duplicate ratio** | Raw alerts được gộp hợp lệ / tổng raw alerts | Cao không có nghĩa rules vô ích |
| **Untriaged backlog** | Findings chưa được gán owner/đánh giá | Không phản ánh severity nếu không phân nhóm |
| **Triage lead time** | Từ tạo finding đến quyết định có evidence | Cần theo loại lỗi/priority |
| **PR gate interruption** | PR bị chặn bởi security policy trên tổng PR phù hợp | Tỷ lệ chặn thấp không tự chứng minh chất lượng |
| **Appeal overturn rate** | Quyết định BLOCK bị hủy khi có bằng chứng mới | Cần xem lý do: rule hay policy |
| **Scan validity rate** | Run hợp lệ / run có kế hoạch | Không phản ánh số lỗ hổng |
| **Verified fix rate** | Findings được retest trên đúng artifact / findings dự kiến đóng | “No longer detected” chưa đủ xác minh |

Không thưởng cho nhóm chỉ vì **giảm alert count bằng cách bỏ quét**. Mỗi chỉ số cần đi cùng **coverage và ruleset version**, nếu không dashboard rất dễ “cải thiện” giả tạo.

## 4. Xây baseline trước khi chặn mã mới

### 4.1. Baseline để quản lý tồn đọng, không để hợp thức hóa nó

Baseline là snapshot các findings đã biết ở một commit/build/ruleset/scope và thời điểm. Khi policy giai đoạn đầu là **“không tạo thêm finding loại X”**, baseline cho phép phân biệt một lỗi cũ với lỗi mới mà không khiến mọi PR đỏ ngay lập tức.

Nhưng baseline **không phải danh sách allow vĩnh viễn**. Mỗi finding tồn đọng vẫn cần phân loại, owner, mức ưu tiên, biện pháp bù nếu thích hợp và thời hạn xử lý theo chính sách.

### 4.2. Metadata của baseline cần có

```yaml
# Ví dụ cấu trúc nội bộ, không phải chuẩn bắt buộc của Semgrep/CodeQL.
baseline_id: "security-baseline-demo-01"
created_at_utc: "2026-12-07T03:00:00Z"
source_commit: "<full-commit-sha>"
service: "orders-api"
scope:
  modules: ["service/orders", "service/customers"]
  exclusions: ["generated-code"]
scanners:
  semgrep:
    engine_version: "<captured-version>"
    ruleset_digest: "<actual-config-digest>"
  codeql:
    engine_version: "<captured-version>"
    query_pack_ref: "<pinned-pack>"
    extraction: "VALID"
findings_ref: "<restricted-finding-inventory-id>"
review_owner: "security-triage-team"
policy_version: "phased-gates-v1"
```

Giá trị trong ví dụ là placeholder, không phải một baseline đã đo thật. Để so sánh cần ghi đúng **rulepack, scope, exclusions, extractor và cách định danh finding**. Baseline không đáng tin nếu được tạo từ một lần Semgrep parse fail hoặc CodeQL không build được.

### 4.3. “Finding mới” không đơn giản là số dòng mới

Một finding có thể đổi file/line khi refactor hoặc rename, rule có thể tạo fingerprint mới khi query pack cập nhật. Ngược lại, một lỗi cũ có thể lan tới một callsite mới gây ảnh hưởng khác. Cần matching strategy có phiên bản dựa trên:

- tool-native rule ID, fingerprint nếu có, và giới hạn độ ổn định của nó;
- source/sink/callsite, normalized path, code flow;
- affected component, entry point, sink và security boundary;
- first-seen/last-seen commits, dữ liệu triage;
- thay đổi ruleset/extraction và scope giữa hai run.

**Một finding biến mất khỏi scanner sau rename không tự là verified fixed.** Tương tự, finding được matcher gắn vào baseline nhưng xuất hiện ở đường gọi mới có thể phải review lại tác động.

### 4.4. Quy tắc phân biệt backlog và regression

| Trường hợp | Cách xử lý ở giai đoạn đầu |
| --- | --- |
| Finding cũ, có owner và kế hoạch sửa | Không tự chặn mọi PR không liên quan; tiếp tục theo dõi SLA |
| Finding cũ nhưng sửa code làm tăng reachability/impact | Triage như thay đổi rủi ro, có thể yêu cầu blocking |
| Finding mới ở mã PR thay đổi, có sink và tác động rõ | Ưu tiên blocking khi đúng policy |
| Finding “mới” do cập nhật scanner/rulepack | Review rule drift; chưa mặc định quy trách nhiệm cho PR |
| Finding không còn do exclude module | **Coverage regression**, không ghi “resolved” |
| Finding đã sửa và retest đúng build | Đánh dấu verified fixed có evidence |
| Finding bị suppress ở file riêng nhưng không có approval | Needs review, không tự hợp lệ |

Khi chọn chính sách “new code only”, cần định nghĩa **new theo nhánh đích/merge base/commit** phù hợp. Một commit được cherry-pick giữa release branches hoặc một PR thay đổi cấu trúc file lớn có thể khiến đơn vị “line touched” không còn phản ánh vùng bị tác động; có cơ chế reviewer override **có lịch sử**, không dùng mã so khớp mơ hồ để khóa cả nhóm.

## 5. Lộ trình triển khai theo giai đoạn

Một lộ trình thường gồm **năm pha vận hành**, có thể lồng nhau cho service có mức rủi ro khác nhau. Ví dụ service payment sandbox có thể đạt blocking sớm hơn một kho tài liệu nội bộ; không bắt buộc tất cả dự án cùng chuyển giai đoạn vào một ngày.

| Giai đoạn | Hành vi gate mặc định | Mục đích | Điều kiện chuyển tiếp |
| --- | --- | --- | --- |
| **0. Inventory & safety** | Không tuyên bố security PASS; fail setup nguy hiểm | Xác lập scope, owner, tool validity, secret protection | Scan run đủ tin cậy và có dữ liệu đo |
| **1. Observe / measure** | Advisory/WARN, không chặn bởi phần lớn findings | Đo nhiễu, phân loại baseline, tìm false positives | Reviewer/owner triage hoạt động, coverage ổn định |
| **2. Narrow blocking** | Chặn **finding mới, rủi ro cao, có evidence** ở mã thay đổi | Ngăn tăng nợ bảo mật mà vẫn khả thi | Tỷ lệ sai thấp, thời gian xử lý và appeal ổn định |
| **3. Risk-based expansion** | Mở rộng theo loại finding/service/độ bao phủ và kết quả retest | Giảm backlog và các điểm yếu runtime | Có khả năng xử lý, DAST staging ổn định |
| **4. Continuous governance** | Duy trì, chỉnh rule/policy có kiểm soát; kiểm tra định kỳ | Chống drift, hồi quy và suppress quá hạn | Đo chất lượng liên tục, không bao giờ “triển khai xong rồi bỏ” |

Các pha không phải chứng chỉ hay chuẩn pháp lý. Một tổ chức có thể đặt tên khác hoặc thêm pha **shadow evaluation** trước khi bật chặn. Quan trọng nhất là **có tiêu chí vào/ra, owner, phạm vi, điều kiện đảo chiều và bằng chứng đo lường**.

### 5.1. Những điều không nên chờ đến pha 3

Dù ở pha quan sát, không nên bỏ qua:

- kho raw report có token/cookie bị mở cho mọi người;
- runner PR không tin cậy có secret production;
- active DAST có thể quét host ngoài allowlist;
- scanner process lỗi nhưng CI tự ghi “all checks passed”;
- finding đã xác nhận có nguy cơ khẩn cấp theo chính sách ứng phó sự cố.

Đây là **điều kiện an toàn và tính trung thực của hệ thống**, khác với việc chưa bắt developer sửa ngay mọi warning cũ. Một “observe-only gate” không phải giấy phép tiếp tục triển khai khi có sự cố cần xử lý khẩn.

### 5.2. Thiết kế đường đi của một finding

```mermaid
flowchart TD
    A[Scanner tạo raw alert] --> B[Validate run + coverage + provenance]
    B --> C{Run hợp lệ?}
    C -->|Không| X[INCOMPLETE + repair collector/setup]
    C -->|Có| D[Normalize và match baseline]
    D --> E{Finding mới và thuộc blocking policy?}
    E -->|Không| F[WARN/backlog + owner + SLA]
    E -->|Có| G[Triage confidence/impact và evidence]
    G --> H{Đã xác nhận hoặc rule high-confidence được policy duyệt?}
    H -->|Có| I[BLOCK + remediation or authorized exception]
    H -->|Chưa| J[NEEDS_REVIEW + thời hạn/đường appeal]
    I --> K[Fix → SAST/DAST retest → decision]
    F --> K
```

Không nhất thiết mỗi finding đều phải chờ người review mới chặn: **một số rule đã được thử nghiệm với độ chính xác đủ cao** có thể block tự động, với cơ chế appeal nhanh. Tuy nhiên phải phân biệt **confidence do rule khai báo**, **confidence do reviewer xác nhận** và **severity/priority**.

## 6. Pha 0 — Xây nền đo lường và điều kiện an toàn

Ở pha này, đừng vội điều chỉnh số alerts để được CI xanh. Mục đích là **bảo đảm pipeline có thể tạo dữ liệu đáng tin** và biết chính xác những gì chưa chạy.

### 6.1. Inventory tài sản và mức ảnh hưởng

Với mỗi service/repository, thu:

- owner kỹ thuật, nhóm security reviewer và release approver;
- môi trường PR, integration, staging, production và mối liên hệ artifact;
- loại ứng dụng: web/API/CLI/job nền; phần nào phù hợp SAST và DAST;
- stack/language và build mode CodeQL, cấu hình Semgrep phù hợp;
- các route nhạy cảm: login, thay đổi quyền, dữ liệu cá nhân, thanh toán giả lập, quản trị;
- proxy/gateway, test user roles/tenants, fixture có thể reset;
- SLA/khả năng phản ứng của team và khung giờ không được phép active scan;
- chính sách giữ/secrets/logs và nơi lưu bằng chứng có quyền.

Không suy từ việc service sử dụng Java rằng **mọi module Java đều được CodeQL extract**. Cũng không suy từ việc ZAP import một OpenAPI rằng **mọi operation, role và tenant đã được thử**.

### 6.2. Thiết lập preflight trước khi kiểm tra findings

| Công cụ | Preflight tối thiểu | Khi không đạt |
| --- | --- | --- |
| **Semgrep** | CLI/rulepack xác định, config load, planned files/languages, parse errors được ghi | Ghi SCAN_INVALID hoặc PARTIAL, không gọi 0 findings |
| **CodeQL** | Source commit, database creation/extraction, build mode, query pack, module coverage | Ghi EXTRACTION_FAILED/PARTIAL |
| **ZAP** | Đúng staging build/host, app khỏe, scope, auth canary, role/tenant/fixture, run profile | Không chạy active test phụ thuộc điều kiện hỏng |
| **Collector** | Có quyền an toàn, run IDs, raw/derived separation, status capture | Không publish “audit ready” khi thiếu dữ liệu |
| **Policy engine** | Policy version, input schema validation, deny unknown status | INCOMPLETE, không tự mặc định PASS |

Một preflight có thể **chặn job do không đủ điều kiện thử**, ngay cả trong pha chỉ cảnh báo findings. Điều này không mâu thuẫn: cổng đang **chặn việc tuyên bố sai** hoặc hành động không an toàn, chứ chưa chặn developer vì mọi cảnh báo tồn đọng.

### 6.3. Lược đồ dữ liệu để triển khai dần mà không phá tương thích

```json
{
  "run_id": "gates-demo-001",
  "service": "orders-api",
  "revision": "<full-source-commit>",
  "deployed_digest": "<only-if-dast>",
  "scanner": "semgrep",
  "execution": "COMPLETED",
  "analysis_validity": "VALID",
  "coverage_ref": "coverage-orders-demo-001",
  "raw_artifact_ref": "raw-semgrep-demo-001",
  "policy_stage": "OBSERVE",
  "gate": "WARN",
  "reasons": ["BASELINE_TRIAGE_PENDING"]
}
```

Các giá trị là minh họa. Nên bảo đảm mỗi công cụ có **một record về run**, và policy evaluator nhận **bộ record hợp lệ** chứ không lấy status cuối của một lệnh làm đại diện cho mọi thứ.

### 6.4. Cơ chế “không đủ dữ liệu” ngay từ đầu

Hệ thống nên có nhãn:

```text
NOT_EXECUTED: step không chạy do policy/lịch/scope
FAILED: process hoặc configuration lỗi
PARTIAL: có một số evidence hợp lệ nhưng không đủ plan
INVALID_TARGET: sai commit/build/environment
MISSING_EVIDENCE: không thu được raw/status cần thiết
VALID_NO_FINDINGS: quét hợp lệ, không có alert khớp trong checks
VALID_WITH_FINDINGS: quét hợp lệ, có alert cần triage/policy
```

Đừng hiển thị tất cả các trạng thái đầu thành “N/A”. Cổng **có thể chưa chặn merge** trong pha 0, nhưng dashboard và release owner phải nhìn thấy chính xác tình trạng.

### 6.5. Điều kiện thoát pha 0

Ví dụ tiêu chí do đội tự duyệt:

1. Tất cả các repo thí điểm có owner, run metadata, target scope.
2. Kết quả Semgrep/CodeQL được lưu với exit status, parser/extraction details.
3. Staging DAST có deployment check, positive/auth canary và stop policy.
4. Raw reports được lưu đúng classification; không lộ cookie/secrets ra PR artifact.
5. Có dashboard phân biệt run incomplete và finding.
6. Đã diễn tập ít nhất một ca scanner lỗi và một ca ZAP login failure.

Không cần đạt một tỷ lệ số học tự chọn ở mọi nơi. Điều quan trọng là **đã biết, đo được và có người xử lý** những vấn đề cản trở gate.

## 7. Pha 1 — Observe/WARN và đo chất lượng tín hiệu

### 7.1. Shadow gate: tính quyết định nhưng chưa chặn vì đa số findings

Trong một số sprint thí điểm (khoảng thời gian **do tổ chức ấn định**), policy engine chạy như thể đã bật blocking nhưng chỉ xuất:

```text
Proposed policy decision: BLOCK
Enforced decision: WARN
Reason: stage=OBSERVE, pending false-positive calibration
Owner: security-triage
Targeted feedback: rule/sql-concat, new server-side path
Action: review before transition to enforcement
```

Hai quyết định này phải được ghi tách biệt. Không được viết “PASS” vì **chưa enforce**; cũng không hiển thị như PR đã bị chặn nếu thực tế chỉ cảnh báo.

### 7.2. Ưu tiên các rule có tín hiệu tốt

Nên chọn một số nhóm rule phù hợp stack:

- SQL concatenation tại query execution sink, path traversal tới file IO;
- hardcoded credential với xác minh **mẫu giả và xác suất lộ bí mật**;
- dangerous template/DOM output sink với mô hình framework đã kiểm;
- object-level authorization ở API có identity/tenant semantics rõ;
- secret exposure qua build/config;
- một số cấu hình bảo mật thiết yếu có thể kiểm chứng bằng contract test.

Đây là **ứng viên để triage**, không phải khẳng định bất cứ pattern nào cũng có exploit. Với framework đặc thù, false positive có thể cao; hãy chọn test cases thực tế trước khi bật auto-block.

### 7.3. Chọn mẫu review để tránh “chỉ xem các ca dễ”

Nếu nhóm chỉ review alerts rất rõ, tỷ lệ false positive trông thấp hơn thực tế. Có thể lấy mẫu phân tầng theo:

- tool (Semgrep/CodeQL/ZAP);
- rule ID / category / language;
- severity và confidence do tool khai báo;
- finding mới, tồn đọng và duplicate;
- code path có/không có framework-specific barrier;
- service/owner và tính tiếp cận runtime;
- findings được developer appeal.

Lưu **denominator** của mỗi nhóm; ví dụ 18/20 findings đã review trong nhóm rule A có căn cứ là true positive không có nghĩa 90% của **mọi rule**. Đừng áp con số độ chính xác một nhóm cho nhóm khác.

### 7.4. Chu trình phản hồi cho developer

Trong PR, một cảnh báo hữu ích nên chỉ rõ:

```text
Rule: java/sql-query-concat
Status: WARN (observe phase)
Source: ReportController.keyword
Sink: JdbcTemplate query text construction
Suggested safe primitive: SQL value binding
Why not blocking yet: baseline/calibration stage
Reviewer/appeal channel: security-triage
Evidence: sanitized code-flow reference + run ID
```

Không chỉ thả một bản SARIF dài hàng megabyte vào comment; developer cần **rule, lý do liên quan, đường sửa và người hỏi**. Comment không nên chứa secrets hoặc full HTTP session.

### 7.5. Kết quả học được từ pha WARN

Pha này cần cho biết:

1. **Rule nào có thể chặn tự động**, dựa trên kiểm thử đủ mẫu?
2. Rule nào cần mô hình wrapper/sanitizer của codebase?
3. Duplicate cần nhóm thế nào để tránh chặn ba lần cùng lỗi?
4. Các repo nào chưa có owner hoặc thiếu cách sửa/appeal?
5. Scan nào bị flaky do môi trường, rate, session hoặc extraction?
6. Mốc thời gian/nguồn lực nào là hợp lý cho review và sửa?
7. Những phát hiện cũ nào có risk quá cao phải xử lý ngay thay vì chờ pha kế tiếp?

Nếu không thể trả lời, chuyển sang hard-block sẽ làm nổi lại các vấn đề chưa xử lý.

### 7.6. Điều kiện thoát pha 1

Một **mẫu tiêu chí, không phải con số quy định**:

- các rule định đưa vào blocking có bộ test positive/negative và reviewer agreement;
- có baseline version hóa, backlog có owner và kế hoạch;
- PR annotations hoạt động, links tới chứng cứ đúng và không lộ secret;
- tỷ lệ scan hợp lệ đạt ngưỡng do tổ chức đặt sau khi đo dữ liệu thực;
- có kênh appeal và thời gian phản hồi phù hợp nhịp phát triển;
- đã thử ở chế độ shadow: những PR nào *sẽ bị block*, vì sao, và bao nhiêu trường hợp bị reviewer bác bỏ;
- đủ người/nguồn lực xử lý blocker khi bật enforcement.

**Chuyển giai đoạn theo sự sẵn sàng, không chỉ theo lịch.** Nếu mỗi tuần vẫn có hàng chục quyết định shadow bị đảo vì false positives, nên sửa rule/policy thay vì ép deadline.

## 8. Pha 2 — Chặn hẹp: finding mới và rõ ràng

### 8.1. Chọn một “blocking slice” có thể quản lý

Thay vì bật chặn mọi severity, chọn các điều kiện giao nhau:

```text
candidate_block =
  scan_valid
  AND finding_is_new_or_risk_worsened
  AND finding_is_in_approved_blocking_category
  AND confidence_meets_policy_threshold
  AND target_is_owned_and_in_scope
  AND no_valid_exception
```

Ví dụ chặn một **đường server-side SQL injection mới**, có source→sink xác định và rule đã được triage tốt, trong module đang thay đổi. Không chặn hàng chục warnings cũ chỉ vì developer sửa README. **Bản vá có thể phải mở rộng scope** nếu nó làm tăng độ tiếp cận hoặc tác động của backlog finding.

### 8.2. Severity không phải confidence

| Khía cạnh | Câu hỏi | Sai lầm nếu dùng làm một |
| --- | --- | --- |
| **Severity/impact** | Nếu sai, ảnh hưởng tài sản và người dùng ra sao? | “High” không bảo đảm alert đúng |
| **Confidence** | Bằng chứng có ủng hộ hypothesis đến đâu? | “High confidence” không có nghĩa impact cao |
| **Reachability** | Điều kiện nào để tới sink trong đúng build? | Không biết runtime ≠ tự an toàn |
| **Exploitability context** | Control bù, quyền yêu cầu, môi trường, chuỗi điều kiện nào? | Không đồng nhất dễ khai thác với critical severity |
| **Age** | Finding mới hay tồn đọng; SLA đã quá hạn? | Lỗi cũ không tự ít nghiêm trọng |
| **Actionability** | Owner có cách sửa và test rõ không? | Chặn không có đường xử lý sẽ kéo dài vòng đời PR |

Nếu dùng CVSS, CWE, EPSS hoặc các thang điểm khác trong chính sách, phải ghi **phiên bản, phạm vi áp dụng và cách diễn giải**; không coi điểm số là bằng chứng scanner đã đúng hay target reachable. Một điểm yếu critical đã xác nhận có thể cần chặn ngay theo quy trình incident, dù nó không “mới”.

### 8.3. Chặn “new code” không có nghĩa bỏ nợ cũ

Một cơ chế thực tế là **ratchet**: không để số/độ nghiêm trọng của findings mới tăng trong khi tồn đọng được xử lý theo backlog kế hoạch. Điều này phù hợp khi baseline lớn nhưng vẫn cần release; tuy nhiên có điều kiện:

- không suppress/bỏ rule để làm baseline nhẹ đi;
- không miễn trừ các findings cũ trở thành **nghiêm trọng hơn do thay đổi mới**;
- finding tồn đọng có owner/priority và SLA;
- có lối escalation nếu backlog vượt ngưỡng được duyệt;
- policy review định kỳ để tăng phạm vi chặn.

Ví dụ: PR thay một response DTO không cần bị chặn bởi một warning SQL cũ ở module không chạm tới; nhưng nếu PR thêm một route không xác thực gọi tới SQL helper cũ, **risk worsened** và phải review.

### 8.4. PR annotation cần có hướng sửa và đường appeal

Một thông báo BLOCK tốt:

```text
Gate: BLOCK (stage=NARROW_ENFORCEMENT)
Finding: F-NEW-042
Rule: java/sql-query-concat
Reason: new tainted SQL text reaches JDBC execution sink
Location: service/report/ReportService.java (affected callsite)
Source revision: <full-commit-sha>
Confidence basis: tested rule + code-flow evidence
How to fix: bind SQL values; allowlist identifiers if dynamic
Safe retest: unit/integration + SAST rerun on fix commit
Appeal: owner/security reviewer; preserve audit rationale
```

Không gửi bản scan chứa source secrets hoặc session cookie vào một comment rộng. Nếu có thông tin bị coi là nhạy cảm, cung cấp **link restricted** và mô tả tối thiểu.

### 8.5. Khi nào cần human review trước khi chặn?

Có thể dùng quy tắc:

- **High-confidence, tested rule + clear new source→sink**: block tự động ở tập được duyệt, có appeal.
- **Ambiguous framework barrier hoặc finding chỉ có heuristic**: `NEEDS_REVIEW` với SLA, chưa kết luận đã có exploit.
- **DAST alert có evidence request nhưng auth/fixture chưa đầy đủ**: INCOMPLETE hoặc NEEDS_REVIEW, không khẳng định vulnerability.
- **Known urgent confirmed issue**: áp chính sách blocking/incidents kể cả ngoài giai đoạn.

**Không tự chuyển một alert khó xác minh thành false positive** để tránh chặn PR. Thiếu evidence là trạng thái có thật cần owner xử lý.

### 8.6. Điều kiện thoát pha 2

Theo dõi trong một số chu kỳ release do tổ chức chọn:

- số PR bị block đúng/nhầm theo rule;
- thời gian từ block tới fix hoặc decision;
- các ca appeal bị đảo và lý do;
- scanner validity và flaky rate;
- tình trạng backlog/SLA và số exception quá hạn;
- khả năng hỗ trợ của security team;
- lợi ích: finding mới thuộc blocking slice có giảm mà không giảm coverage?

Chỉ mở rộng phạm vi khi **tín hiệu đáng tin, quy trình appeal vận hành và thời gian giải quyết chấp nhận được**. Không dùng “0 PR blocked” làm mục tiêu duy nhất; có thể vì rule không chạy.

## 9. Pha 3 — Mở rộng theo rủi ro, bề mặt tấn công và DAST hợp lệ

### 9.1. Phân tầng dịch vụ thay vì áp cùng một gate

| Nhóm môi trường/dịch vụ | Đặc điểm | Gợi ý mở rộng |
| --- | --- | --- |
| API truy cập dữ liệu nhạy cảm | AuthN/AuthZ, BOLA, PII | Security regression theo role/tenant, gating findings verified |
| Web app dùng browser | DOM, template, CSP, sessions | XSS/CSRF/browser checks có baseline |
| Service quản trị | Quyền cao, số người dùng ít | Gate chặt với authZ và config, kiểm tra theo role |
| Background jobs | Không có HTTP endpoint phù hợp | SAST + integration/contract tests; không ép ZAP DAST vô nghĩa |
| Public API có nhiều version | Legacy routes và gateway | Route inventory, auth/retirement contract tests |
| Service phụ thuộc nhiều thư viện | Supply chain risk và build | Dependency/source policy + build verification phù hợp |

Không khuyến nghị cho DAST quét **mọi endpoint POST** bằng active scanner không giới hạn. Với state-changing operations, phải có fixture giả, rollback/reset, rate limits và phạm vi được owner duyệt.

### 9.2. DAST theo ba tầng kiểm tra

Một phương án gia tăng:

1. **Smoke/contract trên mỗi build staging:** đúng artifact, app khỏe, authenticated canary, positive journey; không phải active attack scan.
2. **Passive DAST và targeted safe checks trên PR/release candidate:** ZAP quan sát traffic đã xác minh qua proxy, ít tác động; kiểm tra có giới hạn những route cần thiết.
3. **Broader active checks theo lịch/release và scope được duyệt:** có cửa sổ test, sandbox/fixture, stop policy, role/tenant coverage, postflight health.

Một service đơn giản có thể không cần đủ cả ba ở mỗi PR; điều này phải là **chính sách được xác định**, không phải scanner tùy lúc chạy tùy lúc không rồi dashboard vẫn báo PASS.

### 9.3. DAST preflight là gate kỹ thuật độc lập

Ví dụ một lộ trình kiểm tra:

```text
Deployment identity: expected image digest = deployed digest
Approved host: orders.staging.example.test
Readiness: PASS, database fixture loaded
Auth canary: /api/me returns expected subject/role/tenant
Positive request: GET /api/orders/ORDER-A returns expected JSON
ZAP context/user: matching role and session
Target inventory: 12 planned route/method/role targets
Safe profile: selected passive + approved active jobs
Stop policy: app unhealthy, 429 rate, unexpected state changes
```

Nếu `/api/me` nhận `302 /login → 200 HTML` hoặc `GET /api/orders/ORDER-A` trả 404 vì fixture không tồn tại, không đủ điều kiện nói “đã kiểm thử lỗ hổng trong route”. Ghi **AUTH_FAILURE/INVALID_BASELINE**, sửa setup trước; một scan không hợp lệ không được phép gán `0 alerts = secure`.

### 9.4. Coverage là vector, không chỉ một số phần trăm

Cần đo các chiều liên quan:

```text
Coverage unit =
  (host + API version + method + normalized route
   + auth role/tenant + fixture state + security check)
```

Nếu có 12 targets nhưng chỉ 9 đạt positive/auth preflight và security checks, ghi **9/12 target được kiểm tra hợp lệ trong plan**. Đây không phải “75% an toàn”. Nếu các 3 target thiếu nằm ở admin hoặc reset password, mức ưu tiên xử lý có thể cao hơn nhiều so với 3 route public ít nhạy cảm.

Mỗi policy mở rộng phải định nghĩa **đơn vị coverage, mẫu số và nhóm critical journeys**. Không đánh đồng 1.000 request tới homepage với việc kiểm tra authentication/authorization toàn ứng dụng.

### 9.5. Mở rộng blocking theo security invariants

Ở giai đoạn cao hơn, không chỉ chặn alert từ tool mà có thể gate trên **bất biến an toàn đã test**:

- Alice đọc được ORDER-A; Bob/tenant B **không đọc được** ORDER-A.
- POST thay đổi trạng thái hợp lệ thành công khi có CSRF token; thiếu/sai token không đổi state.
- URL reset giả được xây bằng canonical origin, không từ Host chưa tin cậy.
- API đã retired thực sự từ chối mọi route/method thuộc chính sách retirement.
- Server áp output encoding đúng context trong luồng browser được thử.
- Security headers, cookie attributes và CORS policy được xác minh tại ingress đã duyệt.

Đây là **regression tests có oracle rõ**, thường đáng tin hơn các heuristic alerts chung. SAST/DAST findings vẫn bổ sung những vấn đề chưa có test; không vì có test cụ thể mà bỏ quét khám phá.

### 9.6. Cách mở rộng mà không gây “ngập” reviewer

Mỗi đợt mở rộng chỉ thêm một **phân lớp**:

1. một nhóm rule/category có tín hiệu đã được review;
2. một nhóm service có owner hỗ trợ và test fixtures đáng tin;
3. một nhóm critical routes có DAST canary và coverage đo được;
4. một điều kiện backlog/SLA có kế hoạch xử lý;
5. một policy mới cho exceptions hoặc verified fixes.

Đo tác động và khả năng hỗ trợ **trước khi thêm lớp tiếp theo**. Nếu mở rộng làm tăng tỷ lệ false blocks hoặc scanner invalid, tạm dừng mở rộng và sửa cơ chế, không âm thầm bỏ hàng loạt kiểm soát.

## 10. Pha 4 — Duy trì và điều chỉnh chính sách liên tục

### 10.1. Policy version và thay đổi có kiểm soát

Một bản thay đổi gate có thể ảnh hưởng hàng chục repository. Cần:

- ID/version của policy và người phê duyệt;
- changelog: rule mới, ngưỡng mới, exemptions, coverage requirements;
- phân tích **shadow impact** của policy mới trên các runs gần đây;
- nhóm thí điểm/canary trước khi bật toàn bộ;
- ngày hiệu lực và cách rollback policy;
- giới hạn quyền ai có thể sửa rules/thresholds/allowlists;
- theo dõi sau release: số block, appeal, fix time, coverage và audit gaps.

Không nên cho bất kỳ contributor nào sửa `security-gate.yml` trong chính PR của họ để tự miễn chặn. Việc điều chỉnh policy cần luồng review có quyền độc lập và lịch sử.

### 10.2. Scanner và rule drift có thể làm ngưỡng cũ mất ý nghĩa

Khi update Semgrep ruleset hoặc CodeQL query pack, số alerts có thể tăng vì **phát hiện thêm loại đường đi**, không phải code vừa xấu đi. Khi update ZAP/add-ons, behavior crawling/alert logic có thể thay đổi. Cần:

1. Chạy đối chứng trên một tập revision/fixtures được phép.
2. So sánh **findings và coverage** dưới rulepack cũ/mới.
3. Phân loại finding mới do code change hay detector change.
4. Kiểm tra false positives, false negatives đã biết và policy coverage.
5. Công bố phiên bản có hiệu lực, dự kiến ảnh hưởng và hướng appeal.
6. Tránh chặn toàn bộ PR vì rule update chưa được hiệu chuẩn.

Một rule update có thể là thay đổi security quan trọng và vẫn cần xử lý nhanh; “do rule drift” chỉ nói nguồn gốc biến động, **không có nghĩa tất cả findings mới là giả**.

### 10.3. Rollback policy khác rollback security fix

Nếu gate gây gián đoạn bất thường, có thể rollback **một rule hoặc ngưỡng mới** về pha WARN có thời hạn, nhưng cần:

- ghi rõ thời điểm, owner và điều kiện phải bật lại;
- tiếp tục scan và thu raw evidence;
- giữ xử lý riêng cho findings đã xác nhận nguy hiểm;
- không xóa events/alerts để làm dashboard xanh;
- đưa rule vào test suite calibration trước khi enforce lại.

Rollback policy không làm lỗ hổng trong source biến mất. Ngược lại, rollback deployment có thể đưa code lỗi trở lại dù gate lúc review bản vá đã PASS; cần theo dõi **artifact thực đang phục vụ** và mở lại finding khi phù hợp.

### 10.4. Governance của exception/suppression

Một suppression có thể hợp lý cho detector false positive nhưng phải **hẹp, có bằng chứng và được review lại** khi rule/framework đổi. Một accepted-risk exception khác hẳn: finding **được xác nhận còn tồn tại** nhưng tổ chức chấp nhận theo quyền, scope, thời hạn và biện pháp bù.

Đừng dùng cùng flag `ignore=true` cho:

- false positive có căn cứ;
- known backlog chưa sửa;
- accepted risk;
- not applicable;
- scanner invalid/not tested.

Những trạng thái này mang ý nghĩa khác nhau; gộp chúng khiến gate không thể phân biệt “chưa có bằng chứng”, “không áp dụng” và “đã duyệt rủi ro”.

### 10.5. Điều gì làm pha liên tục thực sự có giá trị?

Một chương trình đã trưởng thành không có nghĩa **mọi pipeline luôn xanh**. Đó là chương trình trong đó:

- blocker có lý do rõ và cơ chế sửa/appeal đáng tin;
- công cụ chạy ổn định, **không được công bố PASS khi incomplete**;
- findings có owner và decision history;
- các high-risk regressions bị ngăn trước release khi thuộc policy;
- backlog thực sự giảm theo bằng chứng verified fixes;
- DAST không vượt scope hoặc gây side effects không kiểm soát;
- những exception/suppression không tồn tại vô hạn;
- nhóm liên tục cập nhật controls khi kiến trúc và rủi ro thay đổi.

## 11. Mô hình hóa chính sách cổng bằng dữ liệu và mã

### 11.1. Tách config policy khỏi báo cáo scanner

Policy-as-code nên là **nguồn cấu hình có version và người phê duyệt**, không phải một đoạn script lọc text tùy ý. Một mẫu YAML **mang tính lược đồ nội bộ minh họa**, không phải file Semgrep/CodeQL/ZAP hay chuẩn sản phẩm:

```yaml
schema_version: "phased-quality-gate-v1"
policy_id: "orders-api-security-gate"
policy_version: "v2-demo"
stage: "NARROW_ENFORCEMENT"
scope:
  services: ["orders-api"]
  source_branches: ["main", "release/*"]
  environments: ["pull-request", "staging"]
required_evidence:
  sast:
    semgrep: true
    codeql: true
    require_complete_analysis: true
    require_matching_source_commit: true
  dast:
    required_on: ["staging-release-candidate"]
    require_deployed_digest: true
    require_auth_canary_for_protected_routes: true
    require_target_coverage_ref: true
blocking:
  new_findings_only: true
  categories:
    - "SQL_INJECTION"
    - "COMMAND_INJECTION"
    - "BROKEN_OBJECT_AUTHORIZATION"
  minimum_confidence: "POLICY_APPROVED_HIGH"
  include_confirmed_risk_worsening: true
exceptions:
  trusted_approval_source: "security-decisions-service"
  require_scope: true
  require_expiry: true
  require_reason: true
failure_handling:
  invalid_required_scan: "INCOMPLETE"
  missing_evidence: "INCOMPLETE"
  unauthorized_dast_target: "BLOCK"
  redaction_failure: "BLOCK"
reporting:
  preserve_raw: true
  emit_proposed_decision: true
  include_policy_version: true
```

Các enum/field và con số trong ví dụ do bài học đặt ra; hệ thống thật cần **schema validator** và mapping đúng scanner. Không giả định một field `minimum_confidence` tồn tại sẵn ở mọi tool. Một developer không được tự tạo giá trị `POLICY_APPROVED_HIGH` trong kết quả raw để vượt gate.

### 11.2. Hai lớp chính sách: độ tin cậy của run và xử lý finding

```text
if target_is_unauthorized:
    return BLOCK("out-of-scope target")

if required_scanner_missing_or_invalid:
    return INCOMPLETE("scan/coverage cannot be trusted")

if raw_artifacts_cannot_be_secured:
    return BLOCK_OR_INCOMPLETE("evidence/data-handling failure")

if confirmed_urgent_incident_condition:
    return BLOCK("urgent policy rule")

blocking_candidates = findings.filter(
    is_new_or_risk_worsened
    AND in_enforced_category
    AND confidence_or_review_meets_policy
    AND not_covered_by_valid_exception
)

if blocking_candidates not empty:
    return BLOCK("new blocking findings", refs=blocking_candidates)

if stage in ["OBSERVE", "ADVISORY"]:
    return WARN("observations recorded; no finding blocking at this stage")

return PASS("all required conditions met within tested scope")
```

Đây là pseudocode để giải thích **thứ tự đánh giá**. Trong thực tế cần xử lý nhiều loại scanner, các môi trường, policy exception, logic không áp dụng và việc lưu decision event. Trạng thái `INCOMPLETE` phải **không được tiêu thụ như PASS** bởi workflow promote, dù hệ thống dùng exit code riêng để biểu diễn.

### 11.3. Phân biệt finding-level và build-level decisions

Một logical finding có thể được phân loại:

```text
Finding F-017:
  classification: CONFIRMED
  first_seen: commit C1
  affected_sink: SQL execution
  priority: HIGH
  owner: reports-team
  exception: NONE

Build C2:
  finding_delta: UNCHANGED
  policy: block NEW critical/high in changed code
  decision: may be WARN for this finding
  backlog: still OPEN with remediation plan
```

Không được hiểu `WARN` của build C2 là **finding đã được chấp nhận rủi ro** hoặc đã sửa. Đó chỉ là **quyết định có điều kiện của cổng trên hành động cụ thể**, trong khi finding vẫn cần theo dõi/SLA và có thể làm chặn một release khác theo policy mạnh hơn.

### 11.4. Nguồn dữ liệu đầu vào có thể không tin cậy

Một policy engine nên biết dữ liệu nào có thể bị tác động bởi PR:

- source code, suppression comments, config từ branch PR;
- raw SARIF/JSON hoặc custom script do code PR tạo;
- test report có thể chứa fixture giả hoặc output giả mạo;
- metadata commit/build và quyền runner được CI control plane cung cấp;
- reviewer decision và risk acceptance từ workflow có xác thực.

Nếu branch PR được phép sửa cả script tạo status và ngưỡng gate rồi tự chạy với secret của publisher, cổng rất dễ bị vô hiệu. Cần tách **untrusted build/scan**, **trusted result validator**, **policy/approval source** và **release action** theo mức rủi ro.

### 11.5. Quyết định phải có reason codes

```json
{
  "run_id": "gate-run-demo-042",
  "policy_version": "v2-demo",
  "policy_stage": "NARROW_ENFORCEMENT",
  "proposed_decision": "BLOCK",
  "enforced_decision": "BLOCK",
  "reason_codes": [
    "NEW_CONFIRMED_SQL_INJECTION"
  ],
  "finding_refs": ["F-NEW-042"],
  "analysis_validity": "VALID",
  "coverage_ref": "coverage-demo-042",
  "required_owner_action": "FIX_OR_APPROVED_EXCEPTION",
  "evaluated_at_utc": "2026-12-07T03:15:00Z"
}
```

Khi gate trả `INCOMPLETE`, reason codes có thể là `CODEQL_EXTRACTION_FAILED`, `ZAP_AUTH_CANARY_FAILED`, `TARGET_BUILD_MISMATCH` hoặc `EVIDENCE_UPLOAD_FAILED`. Những mã này giúp dashboard biết **ai phải làm gì tiếp**, không tạo cảm giác tất cả lỗi là “vulnerability”.

## 12. Thiết kế các lane CI/CD và quyền chặn khác nhau

### 12.1. Không bắt mọi scanner vào cùng thời điểm

| Lane | Trigger | Loại kiểm tra | Gate phù hợp theo giai đoạn |
| --- | --- | --- | --- |
| **Developer local / pre-commit** | Dev chủ động | Semgrep rule nhanh, unit security tests | Thường advisory, giúp sửa sớm |
| **PR** | Push/update PR | Semgrep + CodeQL hoặc phần phân tích được hỗ trợ, changed-code checks | WARN → block narrow new findings |
| **Merge/main** | Commit đã được duyệt | SAST full planned modules, build artifact, integration tests | Chặn regressions và incomplete scans |
| **Staging release candidate** | Artifact deploy đúng digest | Auth/health canary, ZAP scoped passive/active, business assertions | Block critical behavior và coverage gaps theo policy |
| **Scheduled comprehensive** | Theo cadence được duyệt | Rộng hơn: rulesets, roles, API versions, broader DAST | Tạo findings/backlog, escalation risk theo thời hạn |
| **Production promotion** | Quyết định release | Xác minh artifact, evidence và approvals từ các lane | Chỉ promote khi policy thỏa, không tự active attack scan |

Không phải tổ chức nào cũng có quyền/capacity chạy CodeQL full analysis trên mỗi PR. Có thể chọn kết hợp **fast PR gate + full protected branch/release gate**, miễn là vị trí đặt các bước bắt buộc rõ ràng. Việc một kiểm tra “scheduled” chưa tới hạn **khác** với việc nó lỗi nhưng dashboard vẫn coi hoàn tất.

### 12.2. Thiết kế job DAG để thu report khi scanner fail

```mermaid
flowchart TD
    PR[PR / build revision] --> S[Semgrep job]
    PR --> Q[CodeQL extraction + analyze]
    PR --> B[Build artifact]
    B --> ST[Deploy staging]
    ST --> PRE[Health/auth/fixture preflight]
    PRE --> Z[Approved ZAP checks]
    S --> COL[Collector + validity evaluation]
    Q --> COL
    Z --> COL
    COL --> POL[Trusted policy engine + evidence refs]
    POL --> DEC{Gate decision}
    DEC -->|PASS| OK[Allow next action]
    DEC -->|WARN| W[Advisory / owner action]
    DEC -->|BLOCK| NO[Block action]
    DEC -->|INCOMPLETE| INC[Hold and repair scan setup]
```

Các đường đến collector trong sơ đồ thể hiện **dữ liệu/diagnostics**, không hứa các job fail vẫn có output hoàn chỉnh. Trong CI thật, phải cấu hình `always-run/finally/needs` phù hợp, đồng thời có một observer khi runner bị kill trước khi ghi file.

### 12.3. Script minh họa trạng thái Semgrep nhưng không quyết định policy

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p evidence/raw-restricted evidence/status

if semgrep scan \
    --config .semgrep/security.yml \
    --json --output evidence/raw-restricted/semgrep.raw.json . \
    > evidence/raw-restricted/semgrep.stdout.log \
    2> evidence/raw-restricted/semgrep.stderr.log; then
  scan_rc=0
else
  scan_rc=$?
fi

printf '{"scanner":"semgrep","exit_code":%d}\n' "$scan_rc" \
  > evidence/status/semgrep-exec.json

# Collector đọc exit + JSON + rule/config/parse coverage;
# không sử dụng mã 0 thay cho policy pass.
exit "$scan_rc"
```

**Đây là ví dụ kỹ thuật về giữ exit status**, không phải một runner production hoàn chỉnh. Với scanner phiên bản/cấu hình khác, exit code cho findings và lỗi setup có thể khác. Cần lấy bản Semgrep thực được pin và test trong pipeline, không suy từ script rằng `0 = không phát hiện`. Bước collector/validator phải được CI gọi **kể cả khi script trả lỗi**, còn final gate đánh giá dữ liệu riêng.

### 12.4. Ví dụ GitHub Actions: shadow vs enforced stage

```yaml
# Khung minh họa; không có các script thu artefact/policy thật.
name: Phased security gate demo
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast-observation:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      # Giả định đã cài tool và rulepack đã được review.
      - name: Run scanner but preserve original outcome
        id: sast
        continue-on-error: true
        run: ./ci/run-pinned-sast.sh

      - name: Collect scanner evidence and evaluate proposed decision
        if: always()
        env:
          SAST_OUTCOME: ${{ steps.sast.outcome }}
          SOURCE_SHA: ${{ github.sha }}
        run: |
          # Placeholder: cần thực thi collector và policy evaluator đáng tin.
          echo "Collect restricted evidence + read original scanner status"

      - name: Enforce evaluated policy
        if: always()
        run: |
          # Placeholder: trong production phải thực sự kiểm tra
          # signed/validated policy-decision và exit nonzero
          # khi BLOCK hoặc INCOMPLETE theo policy.
          echo "Never treat advisory step success as gate success"
```

Lưu ý:

- `continue-on-error: true` chỉ để **không bỏ qua bước thu diagnostic**; ở GitHub Actions, thông tin original `outcome` và `conclusion` của step có thể khác nhau. Final gate phải dùng original status và validator, không dựa vào overall job xanh.
- `if: always()` không bảo đảm script chạy nếu runner bị mất đột ngột. Cần observer/TTL và trạng thái `UNKNOWN/CANCELLED`.
- `actions/checkout@v4` là shorthand trong ví dụ; sử dụng thực tế cần pin/review third-party actions theo supply-chain policy và quyền tối thiểu.
- Không upload raw ZAP session/HAR vào PR artifact mở rộng. Cổng cần restricted evidence storage.
- Các lệnh `echo` là **placeholder**, không được coi workflow đã triển khai security enforcement chỉ bằng cách copy đoạn này.

### 12.5. Tách “shadow policy” khỏi “enforced policy”

Một policy evaluator có thể xuất đồng thời:

```json
{
  "policy_stage": "OBSERVE",
  "would_block": true,
  "proposed_decision": "BLOCK",
  "enforced_decision": "WARN",
  "reason": "new high-risk finding, calibration not complete",
  "owner": "security-triage"
}
```

Khi nâng giai đoạn, chỉ đổi **policy version được phê duyệt** và quyết định enforcement của engine; không sửa raw scanner reports. Trước khi đổi, dùng kết quả shadow để đo **số PR sẽ chặn, độ tin cậy, reviewer workload và thời gian sửa**.

### 12.6. Release gate phải gắn với chính build đã được kiểm tra

Nếu PR gate PASS ở commit `C_fix` nhưng staging release candidate lại chạy image `D_old`, việc promote không được dùng PASS của C_fix làm bằng chứng DAST đã kiểm tra bản mới. Nên có evidence chain:

```text
source commit C_fix
  → trusted build ID and immutable image digest D_fix
  → verified staging deployment D_fix
  → valid auth/fixture/ZAP scan for D_fix
  → policy decision for release candidate D_fix
```

Rolling deployments với nhiều replicas có thể cần evidence rollout controller, image digest inventory hoặc trace ID; một HTTP response có build marker **không tự đại diện toàn bộ fleet**.

## 13. Quy trình triage, appeal và ngoại lệ giúp gate khả thi

### 13.1. Tại sao chỉ tăng tốc scanner chưa đủ

Thời gian developer chờ thường nằm ở **không biết ai quyết định, cách chứng minh false positive và ai có quyền cấp ngoại lệ** hơn là thời gian Semgrep chạy. Cần quy trình nhất quán:

1. Scanner phát hiện và pipeline đính metadata/run ID.
2. Policy xác định đây là finding mới/backlog/unknown với risk và confidence.
3. Developer nhận giải thích và remediation pattern, không chỉ score.
4. Reviewer có quyền xem raw/derived evidence cần thiết và mã.
5. Quyết định có trạng thái, lý do, scope, reviewer, timestamp.
6. Nếu yêu cầu fix, retest trên đúng commit/build và test oracle.
7. Nếu false positive, lưu bằng chứng bác bỏ **hypothesis cụ thể**.
8. Nếu accepted risk, phải có approver có thẩm quyền, scope, biện pháp bù và expiry.

Không cần họp phê duyệt mỗi low-confidence info alert. Tự động hóa routing và annotation giúp tập trung thời gian con người vào những quyết định khó.

### 13.2. Mẫu triage có bằng chứng

```text
Finding ID:
Tool/rule ID, version and raw reference:
Source/sink or HTTP endpoint and parameter:
Source commit / deployed build:
Security hypothesis:
Valid positive control / negative control:
Relevant barrier and implementation evidence:
Confidence (tool vs reviewer separately):
Potential impact and business context:
Classification: CONFIRMED / FALSE_POSITIVE / NEEDS_REVIEW
Decision: FIX / EXCEPTION / NOT_APPLICABLE / RETEST
Owner, reviewer and timestamp UTC:
Exception scope/approver/expiry (if applicable):
New tests and retest run ID:
```

Một **false positive** cần chứng minh vì sao dữ liệu không tới sink nguy hiểm hoặc đã được xử lý an toàn; “ZAP không báo” không bác bỏ CodeQL nếu ZAP chưa vào route. Một **false negative** chỉ có cơ sở khi có điểm yếu được chứng minh nhưng detector được kỳ vọng nhận diện lại không báo; còn quét không vào được path là **coverage incomplete**, không thể tự gán false negative của vulnerability cụ thể.

### 13.3. Exception cần nhỏ hơn finding, không bao trùm rule toàn bộ

Một accepted-risk record có thể mô tả:

```yaml
exception_id: "risk-demo-021"
finding_id: "F-LEGACY-007"
service: "orders-api"
affected_builds: ["release-demo-2026-12"]
allowed_action: "staging-release-review"
approved_by: "<authorized-risk-owner-reference>"
approved_at_utc: "2026-12-07T05:00:00Z"
expires_at_utc: "<approved-expiry>"
rationale_ref: "<risk-analysis-and-compensating-control>"
next_review_ref: "<scheduled-review-id>"
```

Đây là mẫu dữ liệu **không có approval thật**. Không được cho contributor tự tạo file YAML trong PR rồi gate coi `approved_by` là bằng chứng. Approval phải lấy từ **nguồn workflow đáng tin** với kiểm tra danh tính/quyền và audit trail. Khi hết hạn hoặc scope/build thay đổi, exception phải được review lại.

### 13.4. Suppression kỹ thuật khác accepted risk

| Trường hợp | Bản chất | Điều kiện |
| --- | --- | --- |
| False-positive suppression | Bác bỏ detector hypothesis tại đường cụ thể | Test/code evidence, rule/version, reviewer |
| Not applicable | Một rule không liên quan thiết kế/loại asset | Scope/kiến trúc và lý do |
| Accepted risk | Điểm yếu tồn tại được chấp nhận có điều kiện | Risk owner, impact, expiry, control bù |
| Temporary pending review | Chưa đủ bằng chứng để kết luận | Owner, hạn điều tra, chưa được gọi PASS |
| Scope exclusion | Chủ động không quét phần xác định | Lý do/owner, coverage gap và alternative checks |

Một comment `# nosemgrep` có thể phục vụ suppression hẹp trong một số cách sử dụng, nhưng tổ chức cần **policy kiểm soát ai thêm, lý do, rule ID và review**. Đừng lạm dụng inline suppressions trên toàn module hoặc dùng `codeql.exclude` tương đương một cách tùy tiện để cải thiện tỷ lệ CI xanh.

### 13.5. Con đường appeal không được biến thành bypass vô hạn

Khi developer không đồng ý một blocker, cần:

- một địa chỉ/queue/nhóm reviewer rõ;
- quy định evidence tối thiểu và thời gian phản hồi tương xứng mức ưu tiên;
- cơ chế `NEEDS_REVIEW` tạm thời có chủ sở hữu;
- chỉ approver phù hợp mới thay đổi decision hoặc cấp exception;
- lưu history nếu quyết định bị đảo;
- theo dõi appeal overturn rate để cải thiện rule/policy.

Không nên yêu cầu developer tự đánh dấu `false_positive=true` trong file từ nhánh PR rồi CI tin ngay. Đồng thời, cũng không nên từ chối mọi appeal: việc sửa false positive chính là **một phần giảm nhiễu cần thiết** để tăng adoption.

## 14. Điều kiện fail-safe và những trường hợp không nên áp “warn only”

### 14.1. Điểm bắt buộc giữ ngay trong pha quan sát

Pha rollout dành cho **policy findings**, không cho phép bỏ qua các điều kiện an toàn nền:

| Tình huống | Vì sao cần xử lý tức thời? | Hành động |
| --- | --- | --- |
| DAST được cấu hình tới host ngoài scope | Vi phạm phạm vi/khả năng gây tác động | **Không chạy**, sửa plan/network control |
| CI phát tán session token vào artifact công khai | Rủi ro dữ liệu | Cô lập, rotate khi cần, xử lý incident |
| Required scanner fail nhưng CI báo PASS | Bằng chứng không trung thực | INCOMPLETE/BLOCK để sửa pipeline |
| CodeQL database stale dùng làm bằng chứng sửa lỗi | Sai đối tượng phân tích | Invalid run và rerun đúng revision |
| ZAP chạy active khi app unhealthy | Có thể gây tác động vận hành | Stop theo policy, postflight |
| Finding critical đã xác nhận theo kịch bản khẩn | Rủi ro vượt ngưỡng chấp nhận | Incident/emergency gate theo thẩm quyền |
| Risk exception quá hạn nhưng gate vẫn bypass | Bỏ kiểm soát governance | Block/review lại theo policy |

Không nhất thiết một lỗi an toàn dữ liệu và một lỗi bảo mật ứng dụng dùng cùng mã trạng thái. Điều quan trọng là hệ thống **không tiếp tục một hành động nguy hiểm hoặc không đưa ra lời kết luận sai**.

### 14.2. Fail closed về quyết định, vẫn thu diagnostic an toàn

Nếu Semgrep parse config lỗi, policy engine nên trả `INCOMPLETE`, nhưng có thể tiếp tục thu stderr và metadata **trong vùng được bảo vệ** để debug. Điều này khác với “fail closed = ngừng thu mọi thông tin”. Tương tự, nếu ZAP auth canary fail, nên **dừng active checks phụ thuộc session** nhưng vẫn ghi health, canary result và coverage gap.

Một runner bị kill có thể không kịp chạy collector. Cần cơ chế control plane/job observer để đánh dấu `CANCELLED/UNKNOWN` và TTL cho fixture/session; không hứa `finally` sẽ chạy khi mất điện hoặc mất mạng.

### 14.3. Cân bằng tính sẵn sàng với an toàn

Một policy quá chặt có thể tạo **availability regression của quy trình phát hành**, nhất là khi scanner bên thứ ba gặp sự cố. Có thể thiết kế:

- nhiều lớp kiểm tra độc lập: PR SAST, integration tests, staging DAST;
- retry có giới hạn cho lỗi mạng/thời gian, không retry active scan vô hạn;
- degraded mode có approval và evidence khi công cụ mất khả dụng nhưng không có finding mới;
- thời hạn và điều kiện khôi phục policy chuẩn;
- cơ chế emergency release được kiểm soát, tách khỏi việc tùy tiện bỏ gate.

**Emergency exception không được che thay đổi release**: owner/approver, scope, rủi ro, control bù và thời điểm đánh giá lại phải được ghi. Với lỗi bảo mật khẩn đã xác nhận, quyết định có thể vẫn là không phát hành dù scanner không hoạt động.

### 14.4. Không tự tạo metric “mọi repository 100% gated”

Một repository chỉ có job tên `security-scan` nhưng scanner skip module thì **không được tính đạt coverage**. Tương tự, nếu ZAP chạy guest mà ứng dụng chứa toàn API bảo vệ, không thể gọi “DAST enabled” như bằng chứng kiểm thử phù hợp. Đo **valid scan và các security invariants đã thử** quan trọng hơn việc đếm số repo có nút check màu xanh.

## 15. Bộ chỉ số điều hành: nhiễu, chất lượng tín hiệu và khả năng xử lý

Không có một metric duy nhất cho biết gate đã thành công. Cần xem **an toàn đạt được**, **chi phí gây gián đoạn** và **độ tin cậy của phép đo**.

### 15.1. Nhóm reliability và coverage

| Chỉ số | Cách đo có ý nghĩa | Cách diễn giải sai |
| --- | --- | --- |
| **Scan completion** | Runs hoàn tất theo plan / runs dự kiến | Chỉ nhìn process exit code |
| **Valid SAST scope** | Modules/files/languages được phân tích đúng source + rule set / planned | Tính một file `SARIF results=[]` là 100% |
| **Valid DAST targets** | Route/method/role/fixture/security check có positive/auth/health controls / planned | Đếm số requests |
| **Target revision agreement** | Runs có commit/image verified / runs cần verification | Chỉ hiển thị branch name |
| **Evidence capture** | Runs có raw/status/manifest hợp lệ và lưu đúng quyền / runs dự kiến | Chỉ xem upload succeeded |
| **Flaky check rate** | Cùng revision/scope đổi decision khi không có thay đổi có ý nghĩa | Coi mọi alert khác là code mới |
| **Secret handling failures** | Sự kiện rò dữ liệu/vi phạm classification theo kỳ, xử lý riêng | Giảm báo cáo sự cố để cải thiện KPI |

Khi cải thiện, cần xem **thước đo không đổi và số trường hợp bị loại**. Nếu scanner fails bị xóa khỏi mẫu số, “validity rate” có thể tăng giả.

### 15.2. Nhóm signal và triage

| Chỉ số | Ý nghĩa | Cảnh báo khi áp KPI |
| --- | --- | --- |
| **Precision trong mẫu review** | Confirmed / reviewed findings trong nhóm rule cụ thể | Mẫu không đại diện làm sai suy luận |
| **False-positive rate theo rule** | False positives có evidence / các findings đã quyết định | Không đánh đồng tool-native “confidence” với kết luận reviewer |
| **Duplicate ratio** | Raw alerts được nhóm theo nguyên nhân khi hợp lệ | Không ép gộp các đường độc lập |
| **Time-to-triage** | Từ alert xuất hiện đến decision có người chịu trách nhiệm | Đẩy “false positive” nhanh để đẹp số |
| **Time-to-fix/verify** | Từ confirmed đến verified fixed trên đúng artifact | “Merged” chưa phải verified |
| **Overturned blocks** | Blocking decisions bị appeal thành công / decisions đã review | Cần xem rule, policy hay evidence lỗi |
| **Backlog age by risk** | Finding mở theo nhóm rủi ro và SLA | Không gộp mọi severity vào một số trung bình |
| **Expired exceptions** | Ngoại lệ quá hạn chưa được review | Không xóa lịch sử để đạt 0 |

Một rule có số false positives cao có thể cần **narrow scope, thêm model sanitizer, đổi severity hoặc chuyển WARN**. Nhưng nếu nó phát hiện một nguy cơ rất lớn ít gặp, quyết định loại hoàn toàn cần đánh giá **tác động và phương án kiểm thử bổ sung**, không dựa mỗi precision.

### 15.3. Nhóm developer experience

- median và phân vị cao của **PR gate latency**;
- số PR bị block do finding thật so với lỗi scanner;
- thời gian developer chờ reviewer hoặc exception approval;
- tỷ lệ fixes được developer hoàn thành ngay trên PR đầu tiên;
- số lần rerun do flaky tool hoặc DAST auth setup;
- phản hồi về thông điệp gate: có xác định được rule, sink và đường sửa không;
- tỷ lệ trường hợp cần manual override và lý do.

Nếu gate mất nhiều thời gian, giải pháp có thể là **lane nhanh/chậm** hoặc tăng cache, không phải bỏ mọi check. Nếu đội security quá tải, cần ưu tiên những rule có bằng chứng mạnh và cải tiến workflow/sampling thay vì yêu cầu tất cả alerts đều phải phê duyệt thủ công ngay.

### 15.4. Ví dụ KPI thí điểm có mẫu số

Giả sử trong một kỳ thử nghiệm minh họa:

```text
PRs in scope: 80
Planned SAST runs: 80
Valid SAST runs: 76  => 95% valid (not "95% secure")

Proposed new-code blockers: 24
Reviewed blockers: 20
Confirmed actionable: 17
False positives: 3
Pending review: 4

Valid DAST staging target checks: 45 / 60 planned
  Coverage = 75% of planned targets, NOT 75% secure
  Missing = 15 (auth/fixture)

Median time to resolve a confirmed PR blocker: 1 business day
Approved exceptions: 2, each with owner and expiry
```

Với 20 blockers đã review, 17/20 là tỷ lệ confirmed **trong mẫu reviewer quyết định**, không tự là precision của mọi rule/app. Bốn blockers chưa review phải hiển thị riêng. 15 DAST target thiếu không biến mất chỉ vì tổng request count lớn.

### 15.5. Đặt điều kiện mở rộng dựa trên số liệu

Ví dụ bảng quyết định của nhóm:

| Tín hiệu | Khi ổn định | Khi suy giảm |
| --- | --- | --- |
| False blocks của rule được enforce | Giữ chặn và thêm rules cùng nhóm | Chuyển rule mới về WARN, cải thiện model/test |
| SAST validity | Mở rộng module scope có kiểm soát | Sửa extraction/parser trước |
| DAST canary + fixture validity | Thêm route/role và scoped checks | Dừng mở rộng active checks |
| Reviewer time-to-triage | Tăng enforcement slice | Đơn giản hóa workflow hoặc thêm capacity |
| Backlog risk by age | Mở rộng scope hoặc rút SLA | Escalate rủi ro/owner, không che baseline |
| Developer appeal overturn | Rule/policy đủ đáng tin | Sửa thông điệp/logic matching |

Các ngưỡng phần trăm/giờ phải do tổ chức đặt sau khi đo dữ liệu và rủi ro thực. Không có con số “false positive dưới 5%” áp dụng mặc định cho mọi hệ thống hoặc loại lỗi; **phân bố theo rule, asset và môi trường** quan trọng hơn một tỷ lệ tổng.

## 16. Ví dụ triển khai có kiểm soát cho một nhóm nhiều dịch vụ

### 16.1. Bối cảnh và phạm vi giả định

Một đội sở hữu ba service trong lab:

| Service | Đặc điểm | Trạng thái ban đầu |
| --- | --- | --- |
| **orders-api** | Spring Boot, API có user/tenant/đơn hàng giả | Semgrep/CodeQL đã chạy; ZAP staging có auth canary |
| **admin-web** | Frontend browser và các form quản trị test | SAST JavaScript và browser flows; thiếu test role admin |
| **report-worker** | Job chạy định kỳ, không expose HTTP trực tiếp | SAST và integration test; ZAP HTTP không áp dụng |

Những tên này chỉ là ví dụ. Mục tiêu không phải ép mọi service vào cùng scanner matrix, mà bảo đảm **mỗi service có lý do chọn kỹ thuật** và nhận cùng tiêu chuẩn trung thực về evidence.

### 16.2. Đợt A — Quan sát và phân loại

Trong một chu kỳ do nhóm quyết định:

1. Chạy Semgrep/CodeQL trên modules dự kiến với phiên bản/policy được ghi.
2. Chạy smoke ZAP tại staging cho `orders-api` và `admin-web` khi có đúng session; **không chạy active scan khi role/fixture thiếu**.
3. Gom alerts trùng, lập baseline và phân loại theo source→sink.
4. Review sample theo rule/category, đo false-positive/appeal và thời gian sửa.
5. Lưu run IDs, raw reports đúng quyền, coverage và quyết định shadow.
6. Gán owner/priority/SLA cho nợ cũ.

Nếu `admin-web` chưa có fixture cho admin role, ghi **COVERAGE_INCOMPLETE**, không tạo “ZAP PASS” chỉ từ guest pages. `report-worker` được ghi **HTTP DAST NOT_APPLICABLE** với integration test plan thay thế, không coi nó là “DAST 100%”.

### 16.3. Đợt B — Chặn tập nhỏ dễ hành động

Chọn:

- `orders-api`: SQL source→sink mới, nguy cơ BOLA được chứng minh bởi test A/B, secret thực được phát hiện và phân loại an toàn;
- `admin-web`: các sink XSS rõ ràng, nếu rule đã hiệu chuẩn theo framework và browser test oracle;
- `report-worker`: đường process/SQL sink nguy hiểm mới, integration test cho job và không yêu cầu ZAP HTTP.

Với findings chưa đủ evidence, đặt `NEEDS_REVIEW` và giao reviewer. Với lỗi nhánh PR tạo ra nhưng scanner phiên bản cũ không hiểu, ưu tiên **code review và test có oracle** thay vì chờ rule báo.

### 16.4. Đợt C — Mở rộng tới release candidate

Khi pipeline ổn định:

```text
orders-api:
  PR: SAST + new high-confidence security invariants
  Staging: deployment digest + auth A/B + approved ZAP
  Release: block confirmed policy violations / incomplete critical routes

admin-web:
  PR: static DOM/template checks + component tests
  Staging: browser session, output context and CSP checks
  Release: require validated admin-role journeys or approved gap

report-worker:
  PR: Semgrep/CodeQL + command/query unit/integration assertions
  Staging: scheduled job test with synthetic data and cleanup
  Release: code/test evidence gate; HTTP ZAP N/A by design
```

Mỗi lane lưu bằng chứng **trên đúng commit hoặc artifact triển khai**, policy version và những phạm vi chưa test. Cổng release có thể khác PR gate vì nó có **nhiều bằng chứng hơn và tác động tới người dùng thực**.

### 16.5. Đợt D — Đánh giá sau rollout

Cuối kỳ, nhóm không chỉ hỏi “bao nhiêu PR xanh”. Cần rà:

1. New high-risk confirmed findings có giảm không?
2. Old high-risk backlog có được sửa theo SLA hay chỉ nằm trong baseline?
3. Những rules nào cần cải tiến vì false positive?
4. CodeQL extraction, Semgrep parse và ZAP auth canary có ổn định?
5. DAST có kiểm thử đúng API versions/role/tenant đã hứa?
6. Có exception/suppression hết hạn không?
7. Developer có nhận thông báo và đường appeal dễ dùng không?
8. Có release nào được promote khi `INCOMPLETE` bị hiểu nhầm là PASS không?

Nếu câu 8 là có, ưu tiên **sửa gating engine và hành vi CI** trước khi thêm hàng loạt rules; nếu không kết luận kiểm tra có thể tin cậy, tăng lượng alert không giúp bảo vệ.

### 16.6. Mẫu quyết định chuyển giai đoạn

```markdown
# Stage Transition Record — demo

Policy: phased-gates-v1 → phased-gates-v2
Scope: orders-api, main branch, staging release lane
Previous mode: WARN for new SQL-injection candidates
New mode: BLOCK for validated high-confidence new SQL sinks
Calibration runs: <run-ids>
Reviewed candidates / FP / unresolved: <actual-counts>
Tool/rule versions and coverage: <references>
Developer impact and appeal support: <measurement>
Backlog ownership and remediation plan: <reference>
Exception/rollback criteria: <documented-policy>
Effective date and approver: <authorized-record>
Post-change review point: <calendar/review-reference>
```

Đây là **mẫu hồ sơ**: không dùng placeholder để ký approval thật. Nếu phải rollback rule về WARN, tạo **sự kiện chuyển trạng thái mới** với lý do, không xóa record đã bật blocking.

## 17. Bài tập thực hành có đáp án

Tất cả bài dưới đây giả định ứng dụng, tài khoản và dữ liệu lab trong phạm vi được cấp quyền. Khi trả lời, nêu **giai đoạn áp dụng, loại bằng chứng, gate status và bước xử lý tiếp theo**. Không dùng “CI xanh” như lời giải chung.

### Bài 1 — Bật chặn toàn bộ cảnh báo trên hệ thống tồn đọng lớn

Repository có 260 Semgrep alerts từ code cũ, trong đó 40 đã được review, 12 bị bác bỏ có bằng chứng và 9 thuộc cùng một nguyên nhân. Lead đề xuất “chặn merge nếu có bất cứ alert nào”.

**Đáp án:** chưa có cơ sở để bật policy này ngay. Cần **baseline hợp lệ**, phân loại backlog với owner/SLA, nhóm duplicates đúng nguyên nhân, hiệu chuẩn rules và chạy pha **WARN/shadow**. Có thể chặn **new confirmed/high-confidence findings** trước. Các vấn đề khẩn đã xác nhận cần xử lý theo rủi ro ngay, không chờ đủ pha.

### Bài 2 — Rule mới làm alert count tăng

Semgrep rulepack được nâng cấp. Không có thay đổi source ở một service nhưng findings tăng từ 10 lên 34; developer bị block bởi điều kiện “số alert sau > số alert trước”.

**Đáp án:** đó có thể là **detector/ruleset drift**, chưa chứng minh mã mới tạo thêm 24 lỗ hổng. Lưu rulepack versions, chạy so sánh cùng source/ruleset nếu cần, triage những findings mới và điều chỉnh baseline/policy có approval. Finding mới do rule update **có thể thật** và cần xử lý; không tự suppress tất cả.

### Bài 3 — CodeQL không trích xuất module

CodeQL trả file SARIF có `results: []`, nhưng log database creation ghi Java module `payments` chưa được extract. Gate báo PASS vì “0 results”.

**Đáp án:** **ANALYSIS_INCOMPLETE** cho planned scope. Sửa build/extraction, thu provenance và chạy lại. Không dùng SARIF rỗng để nói module đã sạch; trạng thái phải chặn tuyên bố PASS ngay cả khi đang ở pha chỉ WARN findings.

### Bài 4 — ZAP có 0 alerts khi scanner chỉ thấy login

Staging yêu cầu login. ZAP báo 0 alerts và một status 200, nhưng Content-Type là HTML login, `/api/me` không xác nhận subject/role, 8 route bảo vệ chưa được truy cập.

**Đáp án:** **AUTH_FAILURE/COVERAGE_INCOMPLETE**, không phải DAST PASS. Cần sửa Context/user/session, seed fixture và chạy auth canary trước targeted scan; trong thời gian đó không tiếp tục active scan vô nghĩa. Ghi các route chưa test và owner.

### Bài 5 — Một lỗi SQL mới ở PR, baseline có nhiều lỗi cũ

PR thêm một endpoint nhận keyword rồi nối trực tiếp vào SQL text tại sink, được rule đã hiệu chuẩn và code review xác nhận. Ngoài ra repository còn 60 warnings tồn đọng không liên quan.

**Đáp án:** ở pha **NARROW_ENFORCEMENT**, chặn PR vì **finding mới có bằng chứng mạnh và thuộc blocking category**, không vì 60 warnings cũ. Cung cấp đường sửa bind parameter/test. Backlog vẫn có owner/SLA, không được xóa hoặc coi đã chấp nhận.

### Bài 6 — Một finding high severity nhưng low confidence

CodeQL tạo một path gợi ý dữ liệu tới SQL helper, song helper được đặt tên `safeQuery` và chưa ai kiểm tra implementation; ZAP chưa có session để tới route.

**Đáp án:** không thể khẳng định confirmed hoặc false positive. Đặt **NEEDS_REVIEW**, kiểm tra helper/driver và code flow, bổ sung runtime fixture nếu phù hợp. Severity dự đoán không thay thế confidence; tên hàm `safeQuery` không chứng minh an toàn.

### Bài 7 — Finding cũ bỗng dễ tiếp cận hơn

Một raw SQL concatenation đã nằm trong baseline, trước đây chỉ có admin nội bộ gọi. PR mới tạo public route gọi helper ấy mà không kiểm tra quyền phù hợp.

**Đáp án:** dù rule ID có thể match baseline cũ, **risk/reachability đã tăng** do thay đổi mới. Policy nên đánh giá `RISK_WORSENED` và có thể block theo ngưỡng, thay vì miễn trừ vì “finding không mới”.

### Bài 8 — Developer tự tạo file accepted risk

PR chứa `security-exceptions.yml` với `approved: true` do chính developer viết để bỏ qua một finding mới. Không có approver ID được xác minh hay expiry.

**Đáp án:** **không phải risk acceptance hợp lệ**. Approval phải đến từ workflow đáng tin với người có thẩm quyền, scope, impact, biện pháp bù, lý do và thời hạn. Gate không được tự tin một flag từ PR source.

### Bài 9 — Scanner timeout nhưng CI vẫn xanh

Job dùng `continue-on-error: true` cho Semgrep; scanner bị timeout. Job sau chỉ đọc overall status và ghi “security checks passed”.

**Đáp án:** đây là **fail-open**. Tiếp tục chạy collector là cần thiết, nhưng phải giữ **original outcome/exit status**, mark `INCOMPLETE` và không cho final gate PASS. Cơ chế timeout/cancel cũng cần observer nếu runner chết trước khi ghi status.

### Bài 10 — Tỷ lệ false positive 80% có nên tắt rule?

Trong 10 findings đã review của một rule, 8 là false positive do mô hình wrapper còn thiếu. Rule cũng phát hiện hai đường command execution nguy hiểm thật ở service có quyền cao.

**Đáp án:** không nên tắt vô điều kiện. Có thể **chuyển rule sang WARN có thời hạn, thu hẹp pattern, thêm model wrapper/test fixtures hoặc yêu cầu review thủ công cho đường có quyền cao**. Giữ các findings thật và control bù. Đánh giá **giá trị bảo mật và khả năng giảm nhiễu** theo rule/scope, không chỉ tỷ lệ tổng.

### Bài 11 — DAST phát hiện một hành vi đúng chính sách

ZAP báo redirect từ app sang IdP staging khác origin. Owner cho biết đó là redirect URI đã đăng ký, state/PKCE và allowlist hoạt động; kiểm tra ngoài allowlist bị từ chối.

**Đáp án:** có thể **false positive cho giả thuyết open redirect tự do**, nếu evidence cho thấy đích được phép và không có nguồn client tùy ý ghi đè. Ghi rule/request, registry/callback evidence, reviewer và scope; không tắt mọi rule redirect. Cross-origin tự nó không phải lỗ hổng.

### Bài 12 — Báo cáo 100% coverage do 1.000 request

ZAP tạo 1.000 GET vào homepage. Mười route API thay đổi dữ liệu cần auth và fixture chưa có traffic. Dashboard ghi “100% DAST coverage”.

**Đáp án:** sai đơn vị. Phải đo **host/version/method/route/role/fixture/check** theo plan; các route protected là `NOT_TESTED`. Có thể thêm targeted tests với data sandbox và stop policy hoặc ghi ngoại lệ có chủ đích, không dùng số request thay coverage.

### Bài 13 — Worker không có HTTP endpoint

Một batch job xử lý dữ liệu từ queue, không có web ingress. Chính sách chung yêu cầu “ZAP scan must pass” nên release job bị chặn.

**Đáp án:** cần xác nhận kiến trúc và ghi **HTTP DAST NOT_APPLICABLE** có phê duyệt, thay bằng SAST, unit/integration tests đối với SQL/process/file sinks và kiểm thử quyền vào queue. Không ép ZAP HTTP như một hình thức tuân thủ giả, nhưng cũng không bỏ qua bảo mật của worker.

### Bài 14 — Pha shadow tạo hàng trăm proposed blockers

Thí điểm có 100 PR, policy mới đề xuất chặn 70 PR, trong đó reviewer đã xác minh 45 blockers là false positive hoặc duplicate.

**Đáp án:** **chưa nên bật enforcement toàn bộ**. Phân tích theo rule/framework, sửa matching/dedup, nâng chất lượng evidence và thử lại. Có thể tách một tập nhỏ blocker có độ chính xác cao để triển khai trước, trong khi phần còn lại vẫn WARN. Giữ shadow metrics theo mẫu số rõ.

### Bài 15 — Finding còn mở nhưng PR không liên quan

Một lỗ hổng XSS cũ tồn tại ở trang legacy được owner theo dõi với hạn sửa đã duyệt. PR này chỉ sửa bản dịch tài liệu, không thay đường XSS. Policy pha 2 chỉ chặn findings mới thuộc blocking slice.

**Đáp án:** PR có thể **không bị chặn bởi finding cũ này**, nếu không có chính sách release/emergency khác; finding vẫn OPEN với owner/SLA. Không xóa nó khỏi summary hoặc đánh dấu accepted risk chỉ vì PR PASS.

### Bài 16 — Ngoại lệ đã hết hạn

Một accepted-risk exception có expiry ngày hôm qua nhưng policy engine vẫn đọc `approved=true` không kiểm tra timestamp.

**Đáp án:** gate có lỗi governance. Exception đã hết hạn phải được **review/từ chối áp dụng** theo policy; cần status `EXCEPTION_EXPIRED`, owner/approver và kế hoạch sửa/biện pháp bù. Không coi record từng được phê duyệt là miễn trừ vĩnh viễn.

### Bài 17 — Một finding được báo bởi ba công cụ

Semgrep chỉ ra input nối vào SQL query; CodeQL cung cấp data flow tới cùng sink; ZAP có alert tại một endpoint thực sự gọi helper đó.

**Đáp án:** có thể là **một logical finding với ba nguồn evidence**, nếu reviewer xác minh chúng cùng root cause/build/sink. Không đếm máy móc là ba vulnerabilities, nhưng giữ **mọi raw tool-native result** và test coverage riêng. Nếu có nhiều callsites độc lập, phải phân loại từng tác động.

### Bài 18 — Không thể cleanup sau khi active DAST bị cancel

Runner bị kill khi ZAP đang thử trên staging và không chạy `finally`; một số đơn hàng giả vẫn tồn tại.

**Đáp án:** `SCAN_CANCELLED/PARTIAL`, không thể báo “cleanup PASS”. Cần control-plane job hoặc TTL/test fixture cleanup có quyền phù hợp, hậu kiểm trước khi thử lại, không tiếp tục active scan khi môi trường chưa khôi phục. Ghi trạng thái và side effects vào report.

### Bài 19 — Policy thay đổi nhưng bản summary cũ không đổi

Release candidate đã được review theo policy v1. Sau đó team tăng ngưỡng chặn trong policy v2 và dashboard đang tự đánh giá lại các run cũ nhưng không ghi version.

**Đáp án:** phải lưu snapshot **quyết định tại thời điểm đó với policy version**. Có thể chạy đánh giá giả định theo v2 trên dữ liệu cũ, nhưng đánh dấu là **re-evaluation/shadow analysis**, không sửa lịch sử để nói cổng v2 đã áp dụng cho release cũ.

### Bài 20 — Thiết kế rollout thực hành

Chọn một API lab hoặc repo do bạn được quyền quản lý và điền:

```text
Service/repository, criticality, owner, approved environments:
Semgrep/CodeQL versions, rulepack and extraction scope:
ZAP target/roles/fixture/health/active scan limits:
Baseline revision + scanner scope + inventory of known findings:
Top three noise sources and measurements:
Stage 0 entry/exit criteria:
Stage 1 shadow/WARN rules and review sampling:
Stage 2 new-code blocking categories and confidence:
Stage 3 DAST/security invariants + release gate:
Stage 4 policy/rule update and rollback process:
Policy-as-code version + decision source of truth:
False-positive appeal workflow and reviewers:
Accepted-risk exception workflow, scope and expiry:
Run status/coverage/evidence manifest:
Metrics: valid scans, blockers, overturns, triage time, backlog:
Next review date, owner, rollout/rollback conditions:
```

**Tiêu chí đạt:** chính sách chặn được những thay đổi bảo mật đã xác nhận mà **không phụ thuộc vào việc mọi finding tồn đọng đều phải biến mất ngay**, đồng thời không gọi những lượt quét không hợp lệ là PASS và có khả năng lý giải mỗi quyết định qua bằng chứng.

## 18. Checklist khi triển khai cổng chất lượng theo giai đoạn

### Định nghĩa policy và phạm vi

- [ ] Gate áp dụng cho **PR, merge, staging, release hay production promotion** đã được ghi rõ?
- [ ] Có service owner, reviewer, approver và kênh appeal?
- [ ] Đã định nghĩa `PASS/WARN/BLOCK/INCOMPLETE/APPROVED_EXCEPTION/NOT_APPLICABLE` riêng biệt?
- [ ] Có policy version, ngày hiệu lực, changelog và quyền sửa policy?
- [ ] Có điều kiện an toàn **bắt buộc ngay cả khi đang ở pha quan sát**?
- [ ] Không cho PR không tin cậy sửa gate hoặc tự tạo approval có quyền?
- [ ] Có đường xử lý khẩn với finding confirmed nghiêm trọng mà không chờ rollout?

### Preflight và độ tin cậy của scanner

- [ ] Semgrep có đúng source, engine/config, rulepack, parse result và target scope?
- [ ] CodeQL database/extraction đúng commit/build, modules và query suite?
- [ ] CodeQL/Semgrep status và errors được phân biệt với findings?
- [ ] ZAP có đúng staging host/deployment digest và profile được cấp quyền?
- [ ] ZAP có health/auth canary, role/tenant/fixture và positive control cho target bảo vệ?
- [ ] Có stop policy cho active DAST, rate/concurrency/time giới hạn và postflight?
- [ ] Scanner fail, timeout, no output hoặc sai build được ghi `INCOMPLETE/INVALID` thay vì PASS?
- [ ] Những targets N/A có lý do và kỹ thuật kiểm tra khác khi cần?

### Baseline và phân loại findings

- [ ] Baseline gắn commit, scanner/ruleset, scope, time và reviewer?
- [ ] Có stable finding references và matching strategy có version?
- [ ] Có tách **new, existing, risk-worsened, no-longer-detected và verified-fixed**?
- [ ] Baseline không dùng thay risk acceptance hoặc remediation SLA?
- [ ] Có giữ tool-native evidence khi deduplicate logical findings?
- [ ] Severity, confidence, reachability, exploitability và age được đánh giá riêng?
- [ ] False positive có bằng chứng bác bỏ hypothesis cụ thể?
- [ ] False negative có bằng chứng điểm yếu thực sự bị detector bỏ sót?
- [ ] Coverage gap không bị gọi false positive/false negative vô căn cứ?

### Pha observe và narrow blocking

- [ ] Pha shadow lưu **proposed vs enforced decision** rõ ràng?
- [ ] Có mẫu review đủ đại diện cho các rules/stack quan trọng?
- [ ] Đã đo noise, duplicate, appeal overturn và time-to-triage?
- [ ] Developer nhận thông báo có rule, source/sink, remediation và đường appeal?
- [ ] Chỉ enforce một blocking slice **có thể hành động và có bằng chứng**?
- [ ] Có kiểm tra rằng PR làm rủi ro tồn đọng **tăng** dù rule match baseline cũ?
- [ ] Có điều kiện chuyển từ WARN sang BLOCK dựa trên chất lượng thực, không chỉ hạn chót?
- [ ] Có cơ chế revert một rule gây false blocks mà **không xóa findings**?

### DAST và mở rộng theo rủi ro

- [ ] Critical journeys được định nghĩa theo route/method/role/fixture/state/check?
- [ ] DAST coverage có denominator và chỉ tính target có baseline hợp lệ?
- [ ] Không lấy `ZAP 0 alerts` của login-only/guest-only scan làm bằng chứng bảo vệ API?
- [ ] Có regression assertions cho BOLA/IDOR, XSS, CSRF, redirect và cấu hình liên quan?
- [ ] Các endpoint state-changing có dữ liệu giả, phạm vi, stop/cleanup policy?
- [ ] Không ép ZAP HTTP cho batch/queue job không có HTTP endpoint; có lý do N/A và test thay thế?
- [ ] Ngưỡng mở rộng khác nhau theo asset criticality và khả năng xử lý?

### Ngoại lệ, bảo vệ dữ liệu và audit

- [ ] Accepted risk có approval đáng tin, scope hẹp, impact, control bù, expiry?
- [ ] Suppression kỹ thuật có rule/path/reason/reviewer và được xem lại?
- [ ] Không dùng `ignore=true` chung cho false positive, accepted risk và not tested?
- [ ] Raw Semgrep/CodeQL/ZAP không bị sửa, có protected storage và manifest?
- [ ] Không đưa session cookies, API keys, JWT, reset links hoặc PII vào PR comment công khai?
- [ ] Collector/gate giữ evidence cả khi scanner lỗi, theo khả năng nền tảng?
- [ ] Có access audit, retention/TTL, cleanup và cách xử lý runner cancel?
- [ ] Decision records có reason codes, owner, timestamp, policy version và evidence links?

### Theo dõi và cải tiến

- [ ] Có đo valid scan rate, coverage, false-positive review, duplicate, triage time?
- [ ] Có theo dõi backlog theo risk/SLA và exceptions quá hạn?
- [ ] Không thưởng KPI bằng cách disable rule hoặc giảm scope?
- [ ] Có đo developer impact: PR latency, số block đúng/sai, thời gian appeal?
- [ ] Rulepack/scanner upgrades được thử shadow và quản lý baseline drift?
- [ ] Có review định kỳ khi service thêm route, role, tenant hoặc đổi proxy/framework?
- [ ] Có kế hoạch rollback policy với owner/thời hạn bật lại, không xóa history?
- [ ] Dashboard giải thích PASS là **đạt policy trong scope**, không phải “ứng dụng an toàn tuyệt đối”?

## 19. Kết luận

**Triển khai cổng theo giai đoạn để giảm nhiễu và bảo đảm khả thi** là cách đưa SAST/DAST vào quy trình phát triển mà không biến security thành một tập bước hình thức hoặc một loạt cảnh báo làm tắc nghẽn CI/CD. Giai đoạn đầu cần **đo được và tin được dữ liệu**, tiếp theo phân loại baseline và hiệu chuẩn rule; chỉ sau đó mới tăng dần mức chặn đối với **phát hiện mới có bằng chứng mạnh**, rồi mở rộng theo rủi ro, chức năng quan trọng và độ bao phủ hợp lệ.

Trong quá trình này, Semgrep và CodeQL hỗ trợ tìm đường nguy hiểm trong mã, còn ZAP và các phép kiểm thử runtime kiểm tra hành vi trên đúng deployment, session, role và fixture. Không được dùng `0 alerts` khi scanner chạy sai hoặc thiếu auth làm bằng chứng an toàn. Cũng không nên dùng một baseline tồn đọng hoặc suppression rộng để xóa nợ bảo mật khỏi tầm nhìn. **Finding, confidence, severity, coverage, run validity và quyết định gate là những thực thể khác nhau** cần được lưu và đánh giá riêng.

Một cổng chất lượng thực sự hiệu quả có **policy version và phạm vi rõ; preflight fail-safe; blocking slice đáng tin; đường triage/appeal và ngoại lệ có quyền; báo cáo gốc được bảo vệ; chỉ số tiếng ồn và tiến độ sửa; cơ chế shadow, rollback và mở rộng theo từng đợt**. Khi mỗi lần PASS, WARN, BLOCK hay INCOMPLETE đều giải thích được bằng bằng chứng, nhóm DevSecOps vừa bảo vệ các bản phát hành, vừa duy trì tốc độ làm việc và có cơ sở cải tiến chính sách theo rủi ro thực tế.
