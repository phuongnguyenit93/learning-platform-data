# Phân chia lịch quét theo mức quan trọng và tốc độ thay đổi

## Mục tiêu và phạm vi bài học

Một tổ chức có hàng chục dịch vụ không thể coi **mọi phép quét bảo mật đều phải chạy cùng thời điểm, cùng tần suất và cùng cấu hình**. Một API thanh toán có dữ liệu nhạy cảm, phơi lộ Internet và được deploy nhiều lần mỗi ngày cần một chế độ kiểm thử khác một website tài liệu nội bộ hầu như không đổi. Tuy vậy, chạy ít hơn không được đồng nghĩa với **bỏ quên tài sản**, và tăng tần suất kiểm tra cũng không tự chứng minh an toàn nếu scanner lỗi, không có quyền truy cập hoặc không kiểm tra đúng mã/build.

Bài thuộc chương **Tối ưu vận hành**, module **DEVSECOPS_SAST_DAST**. Trong phạm vi học tập này, người học cần **phân biệt SAST với DAST; đọc và xác minh lỗ hổng; kết hợp Semgrep, CodeQL và OWASP ZAP trong CI/CD**. Chủ đề trọng tâm là thiết kế **lịch quét dựa trên mức độ quan trọng của tài sản, tốc độ thay đổi và các sự kiện làm tăng rủi ro**, đồng thời cân bằng độ bao phủ, thời gian phản hồi, chi phí runner, tác động lên môi trường và trách nhiệm xử lý kết quả.

Sau bài, người học có thể:

1. Phân biệt **mức quan trọng (criticality)**, **tần suất thay đổi**, **phơi lộ**, **khả năng khai thác**, **rủi ro tồn dư** và **mức nghiêm trọng của một finding**.
2. Tạo **danh mục tài sản có owner, scope, deployment, dữ liệu và lịch sử thay đổi** làm đầu vào lập lịch.
3. Thiết kế chính sách kết hợp **quét theo sự kiện** (PR, merge, release, dependency/rule update, incident) với **quét định kỳ**.
4. Chọn độ sâu của **Semgrep, CodeQL, ZAP passive/baseline, authenticated DAST và active scan** phù hợp rủi ro và quyền được cấp.
5. Xây ma trận **criticality × change velocity**, tính toán lịch, ngân sách quét, capacity và xử lý quá hạn.
6. Tách rõ **quét đã lên lịch, quét thực sự chạy, kiểm tra hợp lệ, độ bao phủ, findings và quyết định phát hành**.
7. Tối ưu độ trễ PR mà vẫn duy trì full scan, catch-up scan, test fixtures và regression phù hợp.
8. Giám sát các chỉ số vận hành, quản lý ngoại lệ, tự động kích hoạt kiểm tra khi rủi ro thay đổi và thực hiện một PoC có thể nghiệm thu.

> **Nguyên tắc an toàn:** Mọi host, dữ liệu, dịch vụ, lịch và policy trong bài là **ví dụ tổng hợp**. Chỉ chạy DAST/crawler/active scan trên môi trường được chủ sở hữu cho phép, theo Rules of Engagement (ROE), giới hạn request, thời lượng, role và dữ liệu giả. Không tạo tải gây gián đoạn production hoặc kiểm thử dữ liệu người khác. Các lệnh Semgrep/CodeQL/ZAP phụ thuộc phiên bản, mode và quyền CI; mọi đoạn YAML/script dưới đây đều được chú thích là **minh họa**, không phải một workflow đã được chạy hay xác nhận trên hệ thống thật.

## 1. Vì sao cần phân chia lịch quét?

### 1.1. Hai cách cực đoan đều gây vấn đề

**Cách A — Quét tất cả tài sản ở mỗi commit:** một codebase lớn chạy CodeQL full database analysis, Semgrep full ruleset và ZAP active scan trên mọi PR. Hậu quả có thể gồm:

- PR feedback quá chậm, developer tìm cách né hoặc tắt checks.
- CI runners và staging quá tải.
- Scanner tạo trùng findings/tickets, gây **alert fatigue**.
- DAST active scan gây side effects nếu chạy trên routes có trạng thái.
- Mọi chi phí tập trung vào những phần không đổi, trong khi một service critical vẫn có **blind spots**.

**Cách B — Chỉ quét hàng tháng:** CI xanh nhanh, nhưng một thay đổi auth middleware có thể vào production trước khi được kiểm tra; một dependency/rule update giúp phát hiện lỗ hổng mới nhưng không được chạy cho đến kỳ quét kế tiếp.

Phương án vận hành phù hợp là **quét đúng lúc, đúng mục tiêu, đúng độ sâu và có chính sách tối thiểu không được bỏ qua**.

### 1.2. “Lịch quét” không chỉ là cron

Một lịch bảo mật hoàn chỉnh gồm:

~~~text
Asset + owner + criticality + change signals
    ↓
Policy: scan type / trigger / interval / depth
    ↓
Queue and approved execution window
    ↓
Tool execution and scope validation
    ↓
Raw findings + coverage + diagnostics
    ↓
Triage / remediation / exception / release decision
    ↓
Metrics + next due date + escalation
~~~

Một cron job đã tạo lịch nhưng **không biết scan có thực sự chạy đúng scope không** là lịch vận hành chưa hoàn chỉnh.

### 1.3. Ba mục tiêu cần tối ưu cùng lúc

| Mục tiêu | Câu hỏi | Ví dụ đo lường |
| --- | --- | --- |
| **Độ kịp thời** | Sau một thay đổi nguy hiểm, khi nào có security signal? | Time from PR/merge/deploy to valid assessment |
| **Độ bao phủ** | Đã đánh giá đúng source, routes, roles và queries chưa? | Planned vs validly evaluated modules/cases |
| **Chi phí và độ an toàn** | Scanner dùng bao nhiêu runner, traffic, tài khoản và gây ảnh hưởng gì? | CPU-minutes, DAST request budget, incidents |

Tối ưu không phải tối thiểu hóa số phút quét bất chấp coverage. Một scan 30 giây nhưng không tải được query pack **không tốt hơn** scan 10 phút hoàn chỉnh.

### 1.4. Không dùng findings count làm thước đo rủi ro duy nhất

Một service có 0 alerts có thể do:

- Code đã được khắc phục thật.
- Rule pack bị thay hoặc tắt.
- Scanner không phân tích được một module.
- ZAP chỉ quét trang login.
- Report bị mất hoặc lấy từ commit cũ.
- Lỗi logic nghiệp vụ chưa có SAST/DAST rule phù hợp.

Lịch quét phải dùng **asset/change metadata độc lập với finding count**. Finding hiện có là **một trong nhiều yếu tố tăng ưu tiên**, không phải yếu tố duy nhất.

## 2. Tách các khái niệm rủi ro để tránh chấm điểm sai

### 2.1. Criticality của tài sản

**Criticality** trả lời: *Nếu chức năng hoặc dữ liệu này bị xâm phạm, tác động tới tổ chức sẽ lớn đến mức nào?* Có thể xét:

- Dữ liệu tài chính, thanh toán, danh tính, PII hoặc bí mật.
- Vai trò xác thực, ủy quyền, quản trị, logging/audit trọng yếu.
- Ảnh hưởng tới tính **bí mật, toàn vẹn, khả dụng**.
- Phạm vi khách hàng, tenants, doanh thu và dịch vụ phụ thuộc.
- Khả năng lan truyền/bán kính ảnh hưởng (blast radius).
- Ràng buộc pháp lý/hợp đồng và yêu cầu SLA.
- Hệ thống có quyền production hoặc khóa ký/credential mạnh.

Criticality **không thay đổi chỉ vì có một commit mới**. Nó là thuộc tính nghiệp vụ/kỹ thuật của tài sản, cần owner xác nhận và review định kỳ.

### 2.2. Tốc độ thay đổi (change velocity)

Change velocity không đơn giản là **số dòng code**. Nó có thể gồm:

- Số PR/merge vào source hoặc config có ảnh hưởng bảo mật.
- Số lần deploy **thành công** tới staging/production.
- Các thay đổi ở auth, authorization, API schema, secrets, routing, dependencies.
- Thay đổi ở thư viện dùng chung, API gateway hoặc IaC/CI config.
- Mức churn của routes và dữ liệu.
- Feature flag mới bật dù source không đổi.

Một thay đổi **một dòng** trong middleware bỏ kiểm quyền có thể quan trọng hơn 3.000 dòng chỉnh sửa nội dung tài liệu. Vì vậy **số commit là tín hiệu**, còn **loại thay đổi** phải được xét riêng.

### 2.3. Exposure không đồng nghĩa criticality

Một app nội bộ xử lý dữ liệu nhạy cảm có thể rất critical nhưng chỉ truy cập qua mạng hạn chế. Một landing page công khai có exposure cao nhưng impact thấp. Cả hai cần bảo vệ, nhưng cấu hình và lịch quét **có thể khác**.

| Tài sản | Criticality | Exposure | Thay đổi | Hệ quả lập lịch |
| --- | --- | --- | --- | --- |
| Payment API | Rất cao | Public | Nhiều/ngày | PR checks, periodic deep scan, DAST staging ưu tiên |
| IAM/auth service | Rất cao | Internal + trust core | Ít nhưng nhạy cảm | Gate mạnh cho mọi auth change, full scan thường kỳ |
| Public marketing site | Vừa/thấp tùy dữ liệu | Public | Rất nhiều content changes | Lightweight checks theo commit; selective deep scan |
| Internal HR application | Cao vì PII | Internal | Hàng tuần | Authenticated coverage và data controls |
| Archived docs | Thấp | Internal | Hầu như không | Baseline tối thiểu, scan sau relevant changes |

**“Nội bộ” không có nghĩa “không rủi ro”**. Lateral movement và tài khoản nội bộ bị xâm phạm vẫn có thể làm ứng dụng nội bộ thành mục tiêu.

### 2.4. Threat/incident signal có thể vượt qua lịch định kỳ

Ví dụ sự kiện cần **re-prioritize ngay**, không chờ cron:

- Công bố lỗ hổng nghiêm trọng ảnh hưởng dependency/service đang dùng.
- Phát hiện credential bị lộ hoặc hành vi đáng ngờ.
- Thay đổi authentication, authorization, API gateway hoặc CORS.
- Thêm public endpoint hoặc tăng exposure.
- Phát hành hotfix security khẩn cấp.
- Thay đổi query/rule pack giúp phát hiện class lỗi mới.
- Scanner/ruleset trước đó hỏng khiến coverage của một giai đoạn không đáng tin.

Không tự suy “có CVE mới ⇒ phải active scan production ngay”. Trước hết xác minh **asset affected**, chọn **SAST/SCA/config review hoặc DAST staging được phép**, và đặt hạn xử lý theo quy trình ứng phó.

### 2.5. Severity của finding khác priority của scan

| Khái niệm | Đơn vị | Ví dụ |
| --- | --- | --- |
| Asset criticality | Dịch vụ/tài sản | Payment service = critical |
| Scan priority | Assessment được lên lịch | Re-scan payment after auth change = P0 |
| Finding severity | Một vấn đề cụ thể | SQL injection candidate = High theo rule |
| Technical verdict | Kết quả review | Confirmed / FP / Needs investigation |
| Risk disposition | Quyết định xử lý | Fix / accepted risk / mitigation |
| Release decision | Commit/build cụ thể | Allow / block / review |

**Đừng tự nâng mọi raw alert của tài sản critical thành confirmed critical vulnerability.** Ngược lại, một finding medium trên hệ thống chứa PII có thể được ưu tiên khắc phục cao hơn khi exposure/impact có căn cứ.

## 3. Quét theo sự kiện và quét định kỳ phải bổ trợ nhau

### 3.1. Trigger theo sự kiện (event-driven)

Các trigger phổ biến:

| Trigger | Scan/action thường phù hợp | Cần kiểm tra |
| --- | --- | --- |
| PR mở/cập nhật | Semgrep fast SAST, CodeQL PR mode theo khả năng | Đúng source SHA, changed scopes, query/rule revisions |
| Merge vào main | Full/expanded SAST nếu policy | Build đúng, files/modules đủ |
| Build image/release candidate | Dependency/config scan và approved SAST results | Source→artifact provenance |
| Deploy staging | ZAP baseline/passive và approved authenticated routes | Đúng image digest, test accounts và ROE |
| API route/auth middleware đổi | Targeted AuthN/AuthZ regression + SAST | Role/object matrix, not just spider |
| Dependency/security advisory | Affected inventory, rerun relevant analysis | Applicable component/version; urgency |
| Query/rule pack update | Regression fixtures, rebaseline impacted assets | Drift và newly detected issues |
| Incident/hotfix | Targeted retest và impact assessment | Phê duyệt, time budget và evidence |
| Service thay owner/exposure | Recompute scan tier and schedule | CMDB/asset mapping updated |

**Event-driven không thay thế periodic scans**: không có commit mới vẫn có thể có advisory mới, rule update, exposed service config drift hoặc một job bị bỏ sót.

### 3.2. Trigger định kỳ (time-driven)

Periodic scan cần:

- **Tần suất tối thiểu** theo criticality/change tier.
- **Due date**, không chỉ “cron hàng tháng”.
- Cơ chế **catch-up** khi runner downtime/maintenance.
- **Completion validity check**, không chỉ job status.
- Review lại scope/rules/fixtures khi hệ thống đổi.
- Exemption/waiver nếu không thể chạy trong hạn.

Ví dụ một critical service có PR SAST mọi thay đổi vẫn có thể cần **full-repository CodeQL weekly** vì PR diff feedback không bao phủ mọi code paths.

### 3.3. Ba đồng hồ khác nhau

~~~text
Clock A: Since last relevant code/config change
Clock B: Since last valid full assessment
Clock C: Since last validated runtime deployment scan
~~~

Ba giá trị này **không thể thay thế nhau**. Quét SAST 5 phút trước không chứng minh ZAP đã kiểm tra deployment mới; DAST sau deploy cũng không chứng minh CodeQL đã chạy đủ query packs.

### 3.4. Một sơ đồ điều phối mẫu

~~~mermaid
flowchart TD
    A["Asset catalog: owner, criticality, exposure"] --> D["Scheduling policy"]
    B["Events: PR, merge, release, advisory, incident"] --> D
    C["Timers: full-scan due dates, waiver expiry"] --> D
    D --> E{"Approved scan type and target?"}
    E -->|SAST| F["Semgrep/CodeQL on trusted source revision"]
    E -->|DAST| G["ZAP on approved staging artifact"]
    E -->|Cannot run| H["NOT_EVALUATED + owner/escalation"]
    F --> I["Execution + coverage + findings"]
    G --> I
    I --> J{"Valid assessment for planned scope?"}
    J -->|Không| K["QUALITY_GAP: retry/fix/waiver"]
    J -->|Có| L["Triage, security gate, evidence"]
    K --> M["Update ledger and next due"]
    L --> M
~~~

Đây là kiến trúc **khái niệm**. Policy/scheduler không được tạo URL targets mới ngoài ROE hoặc tự chạy active scan từ một notification advisory.

## 4. Dữ liệu nền: danh mục tài sản phải đáng tin

### 4.1. Thiếu inventory thì lịch có thể tối ưu sai mục tiêu

Một scheduler không biết **payment API đã đổi team** hoặc **admin endpoint mới được public** có thể tiếp tục xem tài sản như internal low-risk. Cần một source of truth phù hợp tổ chức (service registry/CMDB/git deployment inventory) với **owner cập nhật**.

### 4.2. Bộ trường tối thiểu

~~~yaml
# Internal asset catalog example; không phải native Semgrep/CodeQL/ZAP config.
asset:
  id: "svc-payments"
  display_name: "Payments API"
  repository: "payments-service"
  owner: "payments-team"
  security_owner: "appsec-platform"
  tier: "T0"
  business_impact: "critical"
  exposure: "public"
  data_class: "regulated-financial"
  code_languages: ["java-kotlin"]
  build_artifact: "container-image-digest-from-ci"
  deployment:
    production: "payments-prod"
    approved_dast: "payments-isolated-staging"
  known_interfaces:
    - "GET /api/v1/payments/{id}"
    - "POST /api/v1/payments"
  approved_scanning:
    sast: ["semgrep", "codeql"]
    dast: ["zap-passive-staging", "targeted-authorized-tests"]
    active_dast: "requires separate ROE approval"
  last_owner_review: "example-review-date"
~~~

Không lưu token/credential trong catalog. Một field `tier: T0` cần định nghĩa chung; không để từng team hiểu mức độ khác nhau.

### 4.3. Ba định danh phải khớp

~~~text
Source revision (commit)
    → Build artifact (image/package digest)
    → Deployed runtime (staging/production release)
~~~

Một CodeQL scan của commit A và ZAP scan của staging build B **không tạo bằng chứng SAST+DAST cho cùng bản phát hành**, trừ khi provenance chứng minh quan hệ tương ứng.

### 4.4. Catalog cần chứa cả “không được quét”

Các trường quan trọng:

- Forbidden hosts/routes và destructive methods.
- DAST environment do service owner phê duyệt.
- Account fixtures/roles **dưới dạng references tới secret manager**, không phải credentials.
- Thời gian maintenance/bảo trì/giới hạn tải.
- Data retention và quyền xem reports.
- Required languages/query suites và important API operations.
- Owner xác minh remediation/waivers.

**Không suy từ repository có public URL trong README rằng URL đó là scope được phép cho ZAP.**

### 4.5. Service dependencies làm thay đổi bán kính ảnh hưởng

Một internal auth gateway có thể ít deploy nhưng ảnh hưởng 40 services. Khi thay auth policy, có thể cần:

1. SAST targeted tới gateway/shared libraries.
2. Regression trên một số downstream services có rủi ro cao.
3. API auth behavior tests trên staging.
4. Full tests theo lịch cho consumers.

Không chỉ quét chính repo gateway rồi tuyên bố mọi consumer đã an toàn. Cần **dependency/consumer inventory và phạm vi ảnh hưởng**, không fan-out vô hạn.

### 4.6. Kiểm tra độ tươi metadata

Nếu catalog ghi owner đã rời team hoặc exposure không được xác minh sau thay đổi lớn:

~~~text
Asset score quality: INCOMPLETE
Action: security owner review or conservative tier
Do not silently downgrade because field is blank
~~~

Một scheduler thiếu dữ liệu nên **escalate/assign conservative default**, không tự xếp low-risk để giảm tải.

## 5. Mô hình đánh giá hai chiều: criticality × change velocity

### 5.1. Bắt đầu với thang điểm ít cấp, giải thích được

Ví dụ thang **criticality C** (không phải chuẩn CVSS):

| C | Ý nghĩa | Ví dụ tiêu chí |
| ---: | --- | --- |
| **4** | Critical | Payment, identity/auth, production admin, sensitive multi-tenant core |
| **3** | High | Customer PII API, high-business-impact backend |
| **2** | Medium | Public content site có form liên hệ, internal operational tool |
| **1** | Low | Nội dung tĩnh không nhạy cảm, service đã cô lập với tác động thấp |

Thang **change velocity V**, đo trong **rolling window do tổ chức chọn**:

| V | Tín hiệu minh họa trong 30 ngày | Ý nghĩa |
| ---: | --- | --- |
| **4** | Deploy gần như hằng ngày hoặc nhiều relevant security changes | Rapid |
| **3** | Deploy nhiều lần mỗi tuần | Frequent |
| **2** | Một vài deploy/changes mỗi tháng | Moderate |
| **1** | Gần như không đổi; có kiểm chứng không phát sinh relevant change | Rare |

Mốc thời gian là **ví dụ policy**, không phải số tuyệt đối phù hợp mọi team. Với auth-critical code, một change nhỏ vẫn cần **event-triggered scan** dù V=1.

### 5.2. Vì sao một công thức duy nhất không đủ?

Có thể bắt đầu với:

\[
P_{\text{baseline}} = w_C \cdot C + w_V \cdot V,
\]

trong đó `w_C`, `w_V` do tổ chức chọn, ví dụ `w_C = 2` và `w_V = 1` để ưu tiên impact. Tuy nhiên:

- C×V không phản ánh **exposure tăng đột ngột**.
- Một shared auth library có V thấp nhưng **change quan trọng**.
- Lỗi auth open có thể buộc re-scan sau fix.
- Quá hạn (staleness) phải tăng urgency theo **time-since-valid-scan**.
- Một system không có scan evidence cần ưu tiên kiểm tra chất lượng pipeline.

Vì vậy **ma trận hai chiều là baseline**, còn **security override events** và **minimum cadence** mới làm lịch an toàn hơn.

### 5.3. Ma trận xếp tầng minh họa

Các ô là **tầng ưu tiên tương đối**, không trực tiếp là thời lượng:

| Criticality \\ Velocity | V1 – hiếm | V2 – vừa | V3 – thường xuyên | V4 – rất nhanh |
| --- | --- | --- | --- | --- |
| **C4 – Critical** | P1 | P1 | **P0** | **P0** |
| **C3 – High** | P2 | P1 | P1 | **P0** |
| **C2 – Medium** | P3 | P2 | P2 | P1 |
| **C1 – Low** | P3 | P3 | P2 | P2 |

Ở đây `P0` cần chú ý hàng đầu, `P3` vẫn **không được bỏ quét vĩnh viễn**. Tổ chức có thể thay ngưỡng cho phù hợp threat model, regulations, CI budget.

### 5.4. Áp dụng override khi có sự kiện

Một policy minh họa:

~~~text
Base priority = matrix(C, V)

Raise to urgent / apply separate response plan if:
  - exploited-in-the-wild advisory affects asset
  - exposed auth or payment code changed
  - new externally reachable endpoint
  - confirmed critical finding is fixed and requires verification
  - scan was invalid or overdue beyond allowed SLA

Keep a minimum full-scan cadence for every asset.
Allow lowering priority only with documented owner/security review.
~~~

**Không cộng điểm advisory một cách máy móc** nếu không biết affected component/version. Xác minh applicability trước khi kích hoạt tool.

### 5.5. Tránh false precision

Nếu C4V3 cho ra “risk score = 97.43”, con số có vẻ chính xác nhưng có thể không có cơ sở. Thay vì tin số thập phân:

- Dùng các **bậc minh bạch**.
- Ghi **vì sao** một tài sản thuộc tầng đó.
- Test những ví dụ phản trực giác: public login low deploy rate, internal PII high change rate.
- Có người duyệt exceptions và score changes.
- So schedule policy với **incident/coverage outcomes thực tế**.

Đo lường hữu ích nhất là **giảm khoảng thời gian có rủi ro không được đánh giá** trong phạm vi có chứng cứ, không tô điểm điểm số.

## 6. Từ tầng ưu tiên đến lịch quét cụ thể

### 6.1. Gắn tầng ưu tiên với loại phép kiểm

Thay vì chỉ viết “P0 quét hằng ngày”, hãy mô tả:

| Tier | SAST theo thay đổi | Full SAST định kỳ | DAST staging trong ROE | Coverage review |
| --- | --- | --- | --- | --- |
| **P0** | Mọi PR liên quan với fast rules và risk-specific checks; gate bắt buộc | Ví dụ hằng tuần | Baseline/passive khi approved deployment; authenticated targeted tests sau major changes; deep scan theo ROE | Mỗi kỳ và sau major changes |
| **P1** | PR liên quan với ruleset bắt buộc | Ví dụ 2 tuần/lần | Baseline khi deploy đáng kể; authenticated scan định kỳ | Theo sprint |
| **P2** | Fast PR/merge checks theo policy | Ví dụ hằng tháng | Baseline sau relevant release; targeted tests nếu risk trigger | Hằng tháng |
| **P3** | Lightweight checks sau changes | Ví dụ mỗi quý | Approved baseline sau release/exposure change nếu có runtime target | Hằng quý |

**Đây là lịch minh họa, không phải tiêu chuẩn bắt buộc từ OWASP/NIST hoặc bảo đảm đáp ứng quy định ngành.** Các hệ thống có nghĩa vụ pháp lý/khách hàng có thể cần thời hạn ngắn hơn. **Ưu tiên cao không tự cấp quyền chạy ZAP active scan trên production**.

### 6.2. Tách “tần suất” và “độ sâu”

Một dịch vụ P0 không nhất thiết cần toàn bộ CodeQL database analysis và ZAP active sau mỗi thay đổi README. Chiến lược hợp lý có thể:

- **Fast PR SAST:** tín hiệu sớm, ruleset có mục tiêu, feedback trong SLA PR.
- **Deep SAST định kỳ:** full-repository Semgrep/CodeQL với modules và query suites đã phê duyệt.
- **DAST baseline:** spider/passive trên staging đã được phép.
- **DAST authenticated:** browser/API flows cho roles, objects và protected routes.
- **DAST active:** chỉ trong approved window/ROE, với fixtures/stop conditions.
- **Regression sau fix:** kiểm tra lại confirmed issue trên fix artifact, không chờ kỳ định kỳ.

Một lịch tốt phải nêu **những gì được đánh giá và những gì chưa được đánh giá** cho từng lớp.

### 6.3. Chu kỳ tối thiểu không thay thế sự kiện khẩn

Ví dụ một critical service có full scan 7 ngày/lần:

~~~text
Monday: scheduled full SAST valid
Wednesday: affected dependency advisory confirmed
Wednesday: targeted assessment triggered; no wait for Monday
Thursday: fix commit + required regression and SAST gate
Next Monday: full assessment still due unless policy formally adjusts
~~~

**Targeted advisory scan không tự reset full-scan clock**. Chỉ một assessment đáp ứng đủ yêu cầu full mới được cập nhật `last_valid_full_scan`.

### 6.4. Due date phải dựa trên lần quét hợp lệ

~~~yaml
# Normalized scheduling ledger, KHÔNG phải native CodeQL/Semgrep/ZAP config.
due_item:
  asset_id: "svc-payments"
  assessment_type: "CODEQL_FULL"
  priority: "P0"
  cadence_days: 7
  last_valid_at: "2026-11-30T02:00:00Z"
  due_at: "2026-12-07T02:00:00Z"
  status: "DUE"
  owner: "payments-team"
  overdue_policy: "escalate and schedule catch-up"
~~~

Các ngày là ví dụ. **`last_valid_at` khác `last_job_started_at`**. Nếu scan hôm nay crash, lịch chưa được thực hiện.

### 6.5. Cách tính due date

\[
\text{Next due time}=\text{Last valid full assessment time}+\text{allowed interval}.
\]

Risk event có thể tạo một due item riêng **ngay lập tức**. Không thực hiện logic sai:

~~~text
last_started_at = today
next_due = today + 30 days
~~~

nếu scanner hôm nay fail; điều đó tạo **false freshness** và kéo dài thời gian không được kiểm tra.

### 6.6. Trạng thái defer, skip và fail phải có nghĩa riêng

| Tình huống | Ghi đúng |
| --- | --- |
| Staging bảo trì | `DEFERRED_BY_APPROVED_WINDOW` + due/owner |
| Scanner engine lỗi | `SCANNER_FAILED`, tạo catch-up |
| Target trả 429 theo ROE | `PARTIAL_SAFE_STOP` |
| Có waiver được duyệt | `WAIVER_APPROVED_WITH_GAP` + expiry |
| PR chỉ sửa docs và deep CodeQL chưa scheduled | `NOT_SCHEDULED_BY_POLICY` |
| Host không hỗ trợ SARIF upload | `HOST_INGESTION_UNAVAILABLE`, chọn evidence path khác |

Không trường hợp nào trên được chuyển thành “0 vulnerabilities” hoặc một `PASS` ngầm.

## 7. Phân lớp Semgrep, CodeQL và ZAP vào lịch

### 7.1. Các công cụ tạo tín hiệu khác nhau

| Công cụ/mode | Input | Vai trò lịch | Giới hạn |
| --- | --- | --- | --- |
| **Semgrep fast rules** | Source/relevant files | PR feedback | Pattern/taint/engine/ruleset coverage theo version |
| **Semgrep expanded/full** | Full repo/source | Merge, scheduled SAST | File exclusions, rule drift |
| **CodeQL CLI/action** | Code database và approved queries | Deep SAST PR/full | Build/extraction, query versions, SARIF |
| **ZAP passive/baseline** | Authorized HTTP traffic | Staging deployment | Không thay authenticated business tests |
| **ZAP authenticated/browser** | Test identities và staging runtime | Role/API change, periodic DAST | ROE, session, crawler coverage, side effects |
| **ZAP active scan** | Approved payload testing | Separate security testing window | Không tự động theo mọi commit |

**SAST và DAST không thay thế nhau**. Semgrep/CodeQL xem source/data flow; ZAP xem runtime. BOLA, tenant boundaries hay business logic thường cần **API/integration assertions** có fixtures A/B.

### 7.2. Fast feedback không phải full assessment

~~~text
PR #184:
  Semgrep fast: completed on changed Java/API files
  CodeQL full: scheduled on main
  ZAP DAST: scheduled after approved staging deployment

Correct:
  "No new blocking Semgrep findings in evaluated PR scope."

Incorrect:
  "Complete SAST and DAST passed."
~~~

Đặt tên check gắn **phạm vi và mode thực**. Tránh một check `Security PASS` đại diện các phép kiểm chưa chạy.

### 7.3. CodeQL full assessment có điều kiện về extraction

Một due item `CODEQL_FULL` với Java/Spring phải có:

- Source SHA/branch, language và build mode được version hỗ trợ.
- Expected modules, actual database extraction coverage.
- Approved query suite/revision.
- Analysis/diagnostics, SARIF validity, ingestion outcome.
- Query/engine drift so với baseline.

**Một SARIF rỗng không reset full scan due date nếu database thiếu module bắt buộc.**

### 7.4. ZAP lịch theo deployment chứ không theo source riêng lẻ

~~~text
Source SHA -> Build artifact digest
           -> Staging deployment digest
           -> ZAP context/scope/user/ROE
           -> HTTP observations, coverage, findings
~~~

Nếu staging chưa deploy bản mới, ZAP report bản cũ không đại diện release mới. Tách **SAST PR clock** và **DAST deployment clock**.

### 7.5. DAST baseline không tự đủ protected API coverage

ZAP baseline có thể spider các public pages và passive scan theo mode/version, nhưng không tự đi qua SSO/role/tenant flows. Một service critical có thể cần:

- Baseline trên approved deployment.
- Authenticated scripted journeys cho các routes trọng yếu.
- Role/object/tenant matrix.
- Chỉ active scan trong ROE/maintenance window riêng.

Nếu `GET /api/orders` chỉ trả login redirect, báo **AUTH_COVERAGE_FAILED**, không báo “ZAP clean”.

### 7.6. Tool capabilities phải được kiểm chứng

Không giả định Semgrep có cùng engine/PR integrations trên mọi plan; CodeQL hỗ trợ mọi build mode/language/host; GitHub/GitLab/Jenkins đều ingest SARIF; hay ZAP image nào cũng có AJAX Spider/browser driver. Một required scan không được môi trường hỗ trợ phải là `NOT_EVALUATED/CONFIGURATION_GAP`, có owner và kế hoạch xử lý.

### 7.7. Các lớp đánh giá bổ trợ nhau

~~~mermaid
flowchart LR
    A["PR"] --> B["Semgrep fast"]
    A --> C["Risk-specific source/authorization tests"]
    D["Main / scheduled"] --> E["Semgrep expanded + CodeQL"]
    F["Staging deployment"] --> G["ZAP passive / baseline"]
    F --> H["Authenticated targeted DAST"]
    I["Separate ROE/window"] --> J["ZAP active if approved"]
    B --> K["Shared evidence and coverage ledger"]
    C --> K
    E --> K
    G --> K
    H --> K
    J --> K
    K --> L["Quality gate + security/release decision"]
~~~

Đây là một **kiến trúc tham khảo**, không phải lời khuyên dùng mọi tool/mode ở mọi môi trường.

## 8. Triggers theo loại thay đổi: không phải mọi commit giống nhau

### 8.1. Change classification

Một PR có thể được gắn nhiều nhãn:

~~~text
DOCS_ONLY
UI_PRESENTATION
API_ROUTE_OR_CONTRACT
AUTHN_OR_SESSION
AUTHZ_OR_TENANT_POLICY
PAYMENT_OR_FINANCIAL_FLOW
DEPENDENCY_OR_BUILD
INFRA_EDGE_OR_NETWORK
SECURITY_RULES_OR_CI_POLICY
FEATURE_FLAG_OR_RUNTIME_CONFIG
SECURITY_FIX
UNKNOWN_HIGH_IMPACT
~~~

Classifier tự động qua paths/owners/tags cần được review; tác giả PR không được tự chọn nhãn “docs-only” để né required gate.

### 8.2. Mapping từ loại thay đổi sang checks

| Thay đổi | Kiểm tra tối thiểu minh họa | Vì sao |
| --- | --- | --- |
| Docs-only thật | Lightweight policy checks; giữ full clock | Không đổi runtime nhưng vẫn có metadata/supply-chain risks |
| UI rendering/input | Semgrep JS/TS; browser DAST sau deploy nếu cần | DOM/XSS/input |
| Thêm API route | SAST + contract tests + staging discovery | Tăng attack surface |
| Auth/session | Deep SAST + auth regression + targeted DAST | Identity/session risks |
| Object/tenant policy | A/B fixtures integration tests + SAST | BOLA thường khó suy từ rule |
| Payment flow | SAST + approved functional security tests | Side effects và business impact |
| Dependencies | SCA/advisory evaluation + affected code tests | Component vulnerability |
| Edge/CORS/TLS/config | IaC/config checks + runtime verification | Source không chứng minh actual headers |
| CI/ruleset config | Positive/negative rule fixtures + gate integrity | Ngăn tự vô hiệu scanner |
| Feature flag bật endpoint | Staging auth/route DAST | Runtime thay đổi dù source không đổi |
| Fix confirmed issue | Targeted regression, re-scan same build | Verifiable remediation |

Đừng chỉ nhìn file extension: thay đổi Helm values, feature flags hoặc `application.yml` có thể mở một endpoint nhạy cảm.

### 8.3. Một dòng thay đổi có thể rất nghiêm trọng

~~~java
// Ví dụ guard được thiết kế bảo vệ dữ liệu A/B.
if (currentActor.isAdmin()
        || order.ownerId().equals(currentActor.id())) {
    return order;
}
~~~

Nếu PR bỏ guard chủ sở hữu, số dòng đổi rất ít nhưng cần **urgent authorization regression**. Không chỉ dựa churn metrics để quyết định scan depth.

### 8.4. Tín hiệu ngoài Git

Asset có thể đổi về exposure/behavior mà không merge code:

- Feature flags, routing/ingress/WAF.
- Cloud IAM permissions, certificate/TLS config.
- Dependency/base image updates, secret rotation.
- API gateway configurations, data migrations.
- Runtime rollouts hoặc rollback.

Scheduler cần **tín hiệu có provenance đáng tin**, không chỉ cron/commit count; tuyệt đối không tự kích hoạt active scan trên production.

### 8.5. Khi classifier thiếu chắc chắn

~~~text
Change: shared-auth library lockfile
Classification: AMBIGUOUS_SECURITY_IMPACT
Action:
  owner review + minimum mandatory SAST
  impact analysis of dependent services
  do not auto-skip auth regression
~~~

**Dữ liệu thiếu hoặc mơ hồ dẫn tới review/tier bảo thủ**, không tự giảm kiểm tra.

### 8.6. Event storms và debounce

Khi 15 commits vào một PR trong 10 phút, scheduler có thể cancel **pending obsolete SHA scans** để giảm tải nếu policy cho phép. Nhưng:

- Head SHA mới nhất phải có valid checks.
- Không dùng report của SHA cũ cho SHA mới.
- Debounce có **max wait**, không trì hoãn vô hạn.
- Evidence ở những security fix revisions quan trọng được giữ.
- Không bỏ chạy full scan đã overdue chỉ vì PR event storms.

Queue optimization phải giữ nguyên **security obligations** và source provenance.

## 9. Đặt lịch ở từng giai đoạn CI/CD

### 9.1. PR, main, staging và release có nghĩa vụ khác nhau

| Giai đoạn | Mục tiêu | Trigger | Kết luận giới hạn |
| --- | --- | --- | --- |
| Local/pre-commit | Developer feedback sớm | Developer action | Không authoritative cho release |
| PR | New-risk feedback và required checks | Relevant changes + override | Đúng SHA, thường subset |
| Merge/main | Broad SAST coverage | Merge hoặc main policy | Đúng main revision |
| Nightly/weekly | Deep SAST/new rules/debt | Tier due date | Phải chứng minh full scope |
| Staging deploy | Runtime API/auth/headers | Approved deployment | Đúng image digest và ROE |
| Release candidate | Tổng hợp evidence | Trước release theo policy | Không dùng stale hoặc partial scans |
| Production monitoring | Drift/advisory signals | Monitoring triggers | Không mặc định active DAST |

Không lấy một check `Security PASS` đại diện mọi assessment nếu một số chưa scheduled hoặc chỉ chạy một phần.

### 9.2. Pseudopolicy của PR

~~~yaml
# POLICY PSEUDOCONFIG, không phải syntax GitHub/GitLab/Jenkins.
pull_request:
  triggers: ["opened", "synchronize", "reopened"]
  mandatory:
    - scanner: "semgrep"
      mode: "approved-fast-ruleset"
      scope: "relevant changed source"
      quality:
        - "scanner completed"
        - "rules successfully loaded"
        - "planned files actually evaluated"
        - "results match latest SHA"
  conditional:
    - if: "auth_or_payment_change"
      add: ["authorization-regression", "approved-codeql-analysis"]
    - if: "public_api_route_changed"
      add: ["api-contract-tests", "authorized-staging-DAST-followup"]
  decision:
    quality_failure: "BLOCK_OR_REVIEWED_WAIVER"
    confirmed_blocking_issue: "BLOCK"
    urgent_untriaged: "REVIEW_REQUIRED"
~~~

Muốn triển khai thật phải chuyển sang CI host syntax, security token scope và Semgrep/CodeQL modes/version được hỗ trợ. Workflow từ untrusted PR không được tự thay policy/ruleset để bỏ checks.

### 9.3. Full scan không chỉ là job tên “nightly”

Một obligation `FULL_SAST` cần:

1. Có due date theo tier và runner capacity.
2. Chạy trên đúng source SHA/branch với rules/queries revision.
3. Extract/evaluate đúng modules/languages/files.
4. Có report/diagnostics hợp lệ, không bỏ query errors.
5. Lưu raw candidate findings và triage.
6. Cập nhật `last_valid_at` **chỉ khi assessment hợp lệ**.
7. Ghi lý do nếu chỉ xử lý latest SHA thay vì mọi obsolete commits trong queue.

Một CodeQL result rỗng do Java module bị skip không làm mới full-scan freshness.

### 9.4. Không được fallback sang production khi staging chưa sẵn sàng

~~~text
Required DAST target: staging-R12
Target ready: no
State: DAST_TARGET_NOT_READY
Action: bounded retry, owner escalation, preserve due obligation
Forbidden: redirect scanner to production.
~~~

Criticality cao không mở rộng ROE. Nếu production read-only verification thật sự cần, phải có **approval, scope và request/safety controls riêng**.

### 9.5. Release gate nhìn tất cả nghĩa vụ

~~~mermaid
flowchart TD
    A["Release candidate"] --> B["Required assessments by tier"]
    B --> C{"Source/build/deploy mapping valid?"}
    C -->|Không| D["BLOCK_PROVENANCE"]
    C -->|Có| E{"Valid assessments current?"}
    E -->|Không| F["BLOCK_QUALITY / reviewed waiver"]
    E -->|Có| G{"Confirmed findings exceed policy?"}
    G -->|Có| H["BLOCK_SECURITY / valid risk acceptance"]
    G -->|Không| I{"Urgent unreviewed signals?"}
    I -->|Có| J["REVIEW_REQUIRED"]
    I -->|Không| K["ALLOW_IN_EVALUATED_SCOPE"]
    D --> L["Audit all reasons and owners"]
    F --> L
    H --> L
    J --> L
    K --> L
~~~

Một hệ thống có thể đồng thời thiếu coverage và có confirmed SQL injection. **Không xóa vulnerability chỉ vì một scanner khác bị lỗi**.

### 9.6. Exit code không tự là security verdict

~~~text
CLI/process result
 -> database, ruleset and scope quality
 -> report provenance and integrity
 -> raw findings
 -> TP/FP/unknown triage
 -> release policy
~~~

Không dùng `|| true` hoặc `continue-on-error` để che lỗi. Nếu collector cần chạy sau scanner fail để lưu evidence, vẫn cần **required validation step** phân biệt crash với alert.

## 10. Hạn mức, capacity và fairness của lịch quét

### 10.1. Chi phí gồm cả tài nguyên và con người

- CI CPU/RAM/disk, image pulls, dependency caches.
- CodeQL Java build/extraction và query compute.
- Semgrep/CodeQL artifacts, query pack network.
- ZAP staging requests, browser instances, target load.
- API upload quotas, storage/retention.
- Triage hours để xác minh TP/FP và remediation.

Một lịch “deep SAST daily” vô nghĩa nếu queue luôn quá hạn hoặc findings không ai triage.

### 10.2. Dự toán runner-minutes một tuần

Số giả định:

| Workload | Runs/tuần | Runner-phút/run | Runner-phút/tuần |
| --- | ---: | ---: | ---: |
| Semgrep expanded | 12 | 8 | 96 |
| CodeQL full | 6 | 35 | 210 |
| ZAP baseline staging | 8 | 15 | 120 |
| Authenticated targeted DAST | 4 | 40 | 160 |
| **Tổng** | | | **586** |

Chưa tính PR bursts, startup, retries, queue hoặc manual analyst time. **ZAP runner-minutes không phản ánh toàn bộ HTTP load**: cần request budget riêng.

### 10.3. Utilization là chỉ số gần đúng

\[
\text{Utilization} =
\frac{\text{Demand per period}}{\text{Effective capacity per period}}.
\]

Với capacity 800 runner-phút/tuần:

\[
U=\frac{586}{800}\times100\%=73{,}25\%.
\]

Đó là **trung bình giả định**. CodeQL RAM peak, queue bursts hoặc staging maintenance có thể gây trễ ngay cả khi U = 73,25%. Cần reserve cho incidents, retries và downtime.

### 10.4. Fairness và tránh starvation

~~~text
P0: incident, critical auth change, overdue release requirement
P1: high-risk full scan, near-due assessment
P2: medium scheduled scans
P3: low-tier periodic baseline
~~~

Nếu chỉ xử lý P0 mãi, P3 có thể không bao giờ chạy. Cần **due-date escalation, priority aging, per-service concurrency, capacity reservation** và minimum scan cadence cho mọi tier. Priority cao không cho phép DAST vượt ROE.

### 10.5. Hạn mức DAST tách khỏi compute pool

~~~yaml
# Example ROE budget, không phải ZAP native config.
scan_window:
  target: "isolated staging"
  max_requests: 600
  concurrency_limit: 1
  max_duration_minutes: 20
  allowed_paths: ["/help", "/app/orders", "/api/v1/orders/**"]
  forbidden_paths: ["/logout", "/api/v1/payments", "/admin/destructive"]
  stop_on: ["repeated_429", "unexpected_5xx", "out_of_scope", "unplanned_mutation"]
  cleanup_owner: "qa-staging"
~~~

Mọi số là giả định. Đừng tự tăng request budget chỉ vì service là P0; staging owner và ROE phải đồng ý.

### 10.6. Stagger để tránh “bão quét” thứ Hai

- Jitter/stagger deep scans trong cửa sổ due SLA.
- Per-asset locks và idempotent job IDs.
- Giới hạn parallel CodeQL memory-intensive builds.
- Không chạy nhiều browser DAST cùng sửa bộ fixtures.
- Tôn trọng staging maintenance windows.
- Giữ due-date monitor độc lập scheduler.

Jitter không được kéo P0 quá SLA; mỗi nghĩa vụ có deadline rõ.

### 10.7. Khi scan fail nên retry gì?

| Lỗi | Hành động |
| --- | --- |
| Query pack/registry timeout | Bounded retry cùng revision |
| Ruleset syntax invalid | Sửa config, không retry vô hạn |
| CodeQL thiếu Java module | Sửa build/extraction rồi re-run |
| ZAP nhận 429 | Stop/defer theo ROE, giảm tải |
| Browser driver không có | Sửa image/add-on/runner |
| SARIF upload timeout | Retry ingestion của report valid |
| Finding được sửa | Test fix artifact, không nhầm transport retry |
| Report thuộc old SHA | Reject, schedule assessment đúng |

**Job retry không tự làm mới `last_valid_scan`**. Ghi attempt IDs, nguyên nhân và bằng chứng phục hồi.

## 11. Incremental scans không thay thế full coverage

### 11.1. Diff-only scan có lợi và có giới hạn

Fast Semgrep trên changed files giúp PR feedback nhanh, nhưng một vulnerability có flow qua shared library **không đổi** có thể không được nhận diện nếu scanner không phân tích đủ context. Với CodeQL, độ bao phủ phụ thuộc **code database, query pack, tool mode**, không phải đơn giản vào `git diff`.

Do đó cần **ghi scope rõ** thay vì áp một thuật ngữ “incremental” cho mọi SAST engine/version. Một cache hit cũng không chứng minh database đã phản ánh source revision mới.

### 11.2. Mô hình fast PR + periodic full

~~~text
PR:
  fast SAST + rules trọng yếu + change-sensitive tests
Main:
  expanded analysis as approved policy requires
Weekly/monthly:
  complete intended scope + deep query suites
Ruleset upgrade:
  rule fixtures + rebaseline impacted findings
Confirmed security fix:
  immediate regression/retest on fix artifact
~~~

Mỗi report mang scope tag. Nếu periodic full scan fail, các PR fast scans không tự cộng lại thành full coverage.

### 11.3. Cache an toàn

- Tool version/query pack revision và source SHA trong cache key.
- Invalidation khi JDK/build/CI config hoặc affected sources thay.
- Per-run immutable artifact ID, tránh đọc `latest-successful.sarif` sai run.
- Không dùng CodeQL database từ commit khác nếu chưa có cơ chế hợp lệ.
- Không chia privileged caches/secrets với untrusted PR.
- Có tests khi đổi config/ruleset/engine.

**Cache chỉ tối ưu execution; validity vẫn cần được chứng minh ở mỗi required assessment.**

### 11.4. Tránh để full scan bị trì hoãn mãi

~~~text
Semgrep PR checks: pass on 50 recent PRs
Last valid full CodeQL analysis: 60 days ago
Approved full cadence: 7 days
Verdict: OVERDUE_FULL_ASSESSMENT
~~~

Tăng ưu tiên, cấp reserved capacity, hoặc dùng approved exception có expiry. Không nói full SAST complete vì PR checks đều xanh.

### 11.5. So sánh alerts cần giữ “cùng điều kiện”

| Yếu tố thay đổi | Hệ quả |
| --- | --- |
| Semgrep rules/engine | Số matches và FP có thể đổi |
| CodeQL query packs/models | Data-flow sensitivity/precision đổi |
| Source include/exclude | Modules/files thực được đánh giá đổi |
| ZAP context/auth/roles | Runtime coverage đổi |
| Staging deployment | Behavior/headers khác |
| CLI/parser version | Extraction/results có thể khác |
| Normalizer/fingerprints | Case matching/dedup đổi |

Một run giảm từ 20 xuống 5 findings không có nghĩa 15 vulnerabilities được sửa. Phải phân biệt **RULE_DRIFT, COVERAGE_CHANGE, SOURCE_FIX, NEWLY_DETECTED**.

### 11.6. Chỉ gọi FIXED_VERIFIED khi có phép thử phù hợp

1. Fix commit đúng và source/build/deployment có provenance.
2. Relevant rule/query/testcase còn enabled và comparable.
3. Modules, roles, routes/HTTP handlers được đánh giá đúng.
4. Positive vulnerable fixture vẫn được detector nhận, nếu đang dùng rule controls.
5. Fixed case có negative regression trên artifact mới.
6. Evidence/reviewer và remaining risk được ghi.

Không tự đóng case vì SARIF `results: []` hoặc ZAP không còn thấy route trong khi scanner/baseline đã thay đổi.

## 12. DAST cần lịch an toàn theo môi trường và ROE

### 12.1. Active DAST không nên là trigger mặc định

Active scan có thể gửi payloads, thay đổi session/state, tạo emails, phát sinh request tải lớn hoặc kích hoạt actions với dữ liệu test. Một lịch chạy thường xuyên nhưng vượt quyền có thể **gây sự cố vận hành và bảo mật**.

Trước khi chọn active DAST, cần **approved staging, explicit ROE, allowlist, role/test fixtures, budget, stop conditions và cleanup/rollback**. Không bật active scan trên production chỉ vì tài sản ở tầng P0.

### 12.2. Ba lớp DAST và yêu cầu riêng

| Lớp | Tình huống | Điều kiện |
| --- | --- | --- |
| **Passive/baseline** | Sau approved deploy | Scope, spider có thể gây side effects |
| **Authenticated targeted** | Auth/API changes, critical routes, periodic control | User/tenant fixtures, handler và session validity |
| **Active security scan** | Approved deep-test window | Separate ROE, mutations controlled, stop/rollback |

**Baseline không mặc định read-only**: ngay cả spider/crawler cũng có thể follow destructive GET hoặc submit forms tùy application/engine.

### 12.3. Role và route inventory

~~~text
Public:      GET /help
Customer-A:  GET /api/v1/orders
Customer-B:  GET /api/v1/orders
Support:     GET /api/v1/tickets
Admin:       GET /admin/audit (only if explicitly permitted)
~~~

Coverage matrix phải chứa method, route/operation, principal, target revision, expected fixture, response và **application handler reached**. Một `403 WAF` không chứng minh app AuthZ. Một `302 /login` không tính authenticated coverage.

### 12.4. DAST theo deployment/route change

~~~text
Deployment R8:
  baseline/passive completed on approved staging

Deployment R9:
  new customer API route
  -> authorized staging discovery + authenticated tests required

Deployment R10:
  CSS-only change (verified)
  -> baseline as scheduled
  -> deep authenticated rerun only if required by risk/due policy
~~~

Nếu classifier không thể chứng minh “CSS-only”, chọn review hoặc minimum conservative tests. Không dựa vào tên PR để giảm scope.

### 12.5. Test account/fixture hygiene

Mỗi authenticated scheduled scan nên có:

- Accounts tách A/B/roles/tenants; sessions tách riêng.
- Secret manager reference, không hard-code credentials.
- Owned test objects với data reset/cleanup.
- Auth/CSRF/session renewal đúng flow.
- Positive allowed tests và negative denied tests theo business policy.
- Staging owner, operation window, stop conditions.
- Không dùng data khách hàng hoặc production sessions.

Chỉ thực hiện IDOR/BOLA negative cases trên **synthetic objects được chủ sở hữu cho phép**.

### 12.6. Khi ZAP job không đạt điều kiện

| Điều kiện | Phân loại |
| --- | --- |
| Browser driver thiếu | `BROWSER_SETUP_FAILED` |
| Staging chưa deploy | `TARGET_NOT_READY` |
| Session hết hạn | `AUTH_COVERAGE_PARTIAL` |
| WAF challenge | `APPLICATION_NOT_REACHED` |
| 429/5xx tăng | `SAFE_STOP_PARTIAL` |
| Out-of-scope action | `ROE_VIOLATION_STOP` |
| Report thiếu/corrupt | `REPORT_INVALID_OR_MISSING` |

Đây là **nhãn nội bộ**, không phải code ZAP bắt buộc. Không retry để vượt rate limit hoặc đổi target sang production. Runs thiếu evidence không thể đáp ứng due obligation.

## 13. Một kỳ quét “hợp lệ” phải có bằng chứng gì?

### 13.1. Tách lịch, thực thi, bao phủ và kết luận

Một scan obligation có thể ở các trạng thái:

~~~text
PLANNED
  → QUEUED
  → STARTED
  → COMPLETED / FAILED / CANCELLED
  → VALIDATED_COMPLETE / VALIDATED_PARTIAL / INVALID
  → TRIAGED / REVIEW_PENDING
  → CLOSED_FOR_PERIOD / CATCH_UP_REQUIRED
~~~

**`COMPLETED` chỉ nói process đã kết thúc**, không chứng minh scope được quét đầy đủ. `VALIDATED_COMPLETE` cần đối chiếu expected files/modules/routes/roles và report provenance.

### 13.2. Quality contract cho từng scanner

| Scanner | Tiêu chí quality bắt buộc theo scan type | Nếu thiếu |
| --- | --- | --- |
| Semgrep | CLI, ruleset, file scope, diagnostics, report valid, commit | `RULES_OR_SCOPE_INVALID` |
| CodeQL | Database create/extraction, query pack, analyzed languages/modules, SARIF valid, commit | `EXTRACTION_OR_ANALYSIS_PARTIAL` |
| ZAP | Target staging revision, ROE, scope, auth baseline, route/role coverage, passive completion, report | `DAST_ASSESSMENT_PARTIAL` |
| Security policy tests | Fixture, identity/expected denial, build revision, test result | `CONTROL_NOT_VERIFIED` |

Một Semgrep report có finding thật nhưng query một file khác fail: **giữ finding để review**, đồng thời ghi overall quality partial. Không xóa findings vì scan fail giữa chừng.

### 13.3. Một normalized assessment record

~~~yaml
# Internal schema, không phải output trực tiếp của scanner.
assessment:
  id: "ASSESS-2026-041"
  asset_id: "svc-payments"
  schedule_id: "P0-CODEQL-FULL"
  trigger: "periodic_due"
  scope: "required-java-modules"
  source_revision: "abc1234"
  tool: "codeql"
  tool_version: "pinned-version"
  rule_or_query_revision: "Q12"
  execution:
    state: "COMPLETED"
    start: "example-start"
    finish: "example-finish"
  coverage:
    planned_modules: ["api", "domain", "payments"]
    extracted_modules: ["api", "domain", "payments"]
    state: "COMPLETE"
  report:
    format: "SARIF"
    integrity: "VALID"
    artifact_ref: "restricted/run041/codeql.sarif"
    upload: "COMPLETED"
  findings:
    raw: 3
    triage: "IN_PROGRESS"
  due_satisfaction: "YES_FOR_PLANNED_SCOPE"
  gate: "REVIEW_REQUIRED"
~~~

Đây là **record khái niệm**. Trong hệ thống thật, commit, execution statuses, query suites, tool capabilities và coverage proof phải được lấy từ nguồn đáng tin, không hard-code dựa vào kết quả “job xanh”.

### 13.4. Độ bao phủ có nhiều đơn vị

| Chiều | Mẫu số | Tử số hợp lệ |
| --- | --- | --- |
| Source files/modules | Planned in-scope files/modules | Files/modules thực được analyzer evaluate |
| Query/rule coverage | Required rule/query list | Rules/queries load/run thành công |
| Runtime routes | Planned method/route cases | Requests tới handler đúng deployment |
| Roles/tenants | Planned role/object cases | Principal đúng và assertions thực được kiểm |
| Schedule obligations | Required assessments due | Valid assessments đúng hạn |

Không cộng **500 files + 20 routes + 5 roles** vào một mẫu số giả `525 endpoints`. Báo riêng các chiều và critical gaps.

### 13.5. Tính coverage cho đúng scope

Giả sử planned source modules là 8, CodeQL extract được 7:

\[
\text{Extracted module coverage} = \frac{7}{8}\times100\%=87{,}5\%.
\]

Điều đó không chứng minh “87,5% lỗ hổng đã được tìm thấy”. Một module còn thiếu có thể chứa **toàn bộ payment handlers**. Vì vậy matrix/tỷ lệ cần kèm **weighted critical gaps**, không chỉ một phần trăm đẹp.

### 13.6. Cập nhật `last_valid_at` cần kiểm tra cùng scope

Một run `CODEQL_TARGETED_SQL` chỉ áp vào những Java SQL files được phê duyệt. Nếu due item là `CODEQL_FULL_JAVA`, không cho:

~~~text
Targeted scan valid -> full scan due satisfied
~~~

Chỉ khi policy cho phép **equivalent full coverage** và evidence chứng minh, mới có thể thỏa due obligation. Mọi trường hợp khác ghi targeted completed nhưng full vẫn due.

### 13.7. Lỗi upload/report UI và lỗi phân tích phải tách

Semgrep/CodeQL có thể quét hợp lệ và lưu JSON/SARIF nhưng upload PR/code scanning thất bại. Khi đó:

- Giữ **local valid findings** và quality evidence.
- Ghi **feedback/ingestion incomplete**.
- Retry upload bằng quyền/cơ chế hợp lệ, không dùng stale artifact.
- Gate quyết định theo policy: có thể cần chặn nếu PR feedback là mandatory.

Một dashboard “0 visible alerts” **không chứng minh** 0 actual findings khi ingest failed.

## 14. Lập lịch gắn với phát hiện, triage và sửa lỗi

### 14.1. “Quét nhiều hơn” chưa chắc “xử lý nhanh hơn”

Nếu scanner phát 500 duplicates mỗi ngày mà không có người xác minh, việc tăng cadence có thể làm backlog lớn thêm. Tối ưu vận hành phải phối hợp:

1. Stable finding identity và dedup.
2. TP/FP/unknown triage.
3. Owner mapping/SLAs.
4. Remediation/exception workflow.
5. **Re-scan đúng fix artifact**.
6. Feedback loop sửa query/ruleset nếu FP quá cao.

Thời gian scanner chiếm một phần; **time to verified remediation** mới phản ánh khép kín vòng sửa lỗi.

### 14.2. Triage statuses nên tách technical verdict và risk disposition

| Technical verdict | Disposition | Lịch tiếp theo |
| --- | --- | --- |
| `CONFIRMED` | `OPEN` | Prioritized remediation, regression when fixed |
| `CONFIRMED` | `ACCEPTED_RISK` | Review exception expiry và controls |
| `FALSE_POSITIVE` | `CLOSED_FP` | Rule tuning/negative fixture, verify when model changes |
| `NEEDS_INVESTIGATION` | `TRIAGE_PENDING` | Prioritize review by risk |
| `CONFIRMED` | `FIX_PENDING_VERIFY` | Targeted retest immediately |
| `CONFIRMED` | `FIXED_VERIFIED` | Regular scans continue |

Không đánh FP vì deadline gấp hoặc suppress một confirmed finding để CI xanh. Accepted risk vẫn là **lỗi thật**, không phải “fixed”.

### 14.3. Một finding có thể kích hoạt scan khác

Ví dụ CodeQL thấy tainted input tới SQL sink:

- Source review xác minh code flow.
- Test regression kiểm chứng prepared statement fix.
- Nếu cần, staging DAST/API test theo ROE.
- Sau fix commit, targeted CodeQL/Semgrep rerun.
- Scheduled full scan vẫn theo tier.

Ngược lại, một ZAP passive header warning có thể dẫn đến **config/IaC review** hoặc runtime recheck thay vì chạy thêm một CodeQL full scan không liên quan.

### 14.4. Dedup kết quả nhiều công cụ

~~~yaml
# Canonical case registry example, không phải scanner report.
canonical_case:
  id: "SEC-PAY-SQL-042"
  component: "payments-service"
  root_cause: "unsafe SQL construction"
  technical_verdict: "CONFIRMED"
  observations:
    - "SEMGREP-RUN041-RESULT03"
    - "CODEQL-RUN042-RESULT01"
  owner: "payments-team"
  remediation:
    fix_commit: "fix-commit-placeholder"
    verification: "PENDING"
~~~

Hai scanners báo cùng root cause **không đương nhiên là hai lỗ hổng**. Nhưng hai SQL sinks khác nhau cùng file cũng **không được gộp** chỉ vì title giống. Dùng source/sink/call path và reviewer evidence.

### 14.5. Một finding biến mất không làm issue tự đóng

Các lý do:

- Fix code thật.
- Scope/rule pack bị thu hẹp.
- CodeQL extraction thiếu module.
- ZAP session mất auth.
- Query engine timeout.
- Report upload thất bại.
- Source/deployment mismatch.

Đóng `FIXED_VERIFIED` chỉ sau **valid retest + ground truth regression**, và ghi scan/rule/commit/role evidence.

### 14.6. Scan SLA và remediation SLA phải riêng

Ví dụ policy nội bộ:

~~~text
P0 critical auth PR: required SAST must complete before merge
P0 full SAST due: every 7 days (illustrative)
Confirmed critical bug: fix/mitigate per incident security SLA
False positive review: rule owner within triage SLA
Scanner outage: platform owner within assessment restoration SLA
~~~

Không dùng “scanner ran within 7 days” để nói confirmed vulnerability đã được xử lý. Cần cả **scan schedule SLO** và **security remediation SLO**.

## 15. Quản trị exceptions và thay đổi chính sách

### 15.1. Hai ngoại lệ khác nhau

**Accepted risk**: đã xác nhận vulnerability, nhưng risk owner chấp nhận có giới hạn với controls/expiry.

**Assessment waiver**: phép kiểm bắt buộc không thể hoàn thành, nên release với **rủi ro chưa được quan sát đầy đủ** chỉ khi policy cho phép và có approver/expiry.

Một waiver scanner outage **không tự chấp nhận** confirmed SQL injection đã biết. Một accepted risk cũng **không sửa** việc CodeQL full scan thiếu module.

### 15.2. Hồ sơ một scan waiver

~~~yaml
# Mẫu quản trị nội bộ.
waiver:
  id: "WAIVER-SAST-2026-041"
  asset_id: "svc-payments"
  obligation: "CODEQL_FULL_JAVA"
  gap: "payments module extraction failed on required run"
  impact: "not assessed by planned query suite"
  approver: "authorized-security-risk-owner"
  owner: "build-platform"
  mitigations:
    - "approved targeted review of impacted code"
    - "restricted deployment conditions"
  expires_at: "example-future-expiry"
  recovery_action: "fix extraction and rerun full analysis"
  release_reference: "release-candidate-placeholder"
~~~

Các trường không phải native CodeQL. Approval phải **ngoài quyền của job tự sinh report**; CI không được tự tạo waiver để vượt gate.

### 15.3. Không đổi criticality chỉ để tiết kiệm compute

Một team có thể đề nghị hạ P0→P3 vì CodeQL full chạy chậm. Cách đánh giá đúng:

1. Xác minh business impact/exposure có thực sự thay không.
2. Xem exploit history/controls/sensitive data.
3. Tối ưu build/cache/query architecture trước khi thay risk tier.
4. Nếu đề xuất tier change, yêu cầu approver và audit.
5. Giữ nghĩa vụ scan hiện tại đến khi policy mới được duyệt.

Criticality là **đặc tính rủi ro**, không phải nút giảm tải CI.

### 15.4. Ruleset/scheduler policy phải được review

Một PR có thể cố:

- Tắt Semgrep/CodeQL jobs.
- Xóa query packs hoặc thêm `ignore` mọi file.
- Đổi cron từ daily thành yearly.
- Chuyển ZAP staging target sang host không có API.
- Cho collector parse lỗi thành results rỗng.
- Tự gia hạn `last_valid_at` khi job fail.
- Đổi asset tier về low.

Cần **CODEOWNERS/branch protection/required checks hoặc trust controls tương đương**, versioned policy, approval/audit và tests cho failure paths.

### 15.5. Khi môi trường không đáp ứng tính năng

Ví dụ GitLab/Jenkins chỉ lưu CodeQL SARIF như artifact, không có native code-scanning UI. Không gắn `NOT_SUPPORTED` thành scanner failed nếu local valid analysis vẫn chạy; ghi:

~~~text
Analysis: VALID
SARIF export: VALID
Native PR ingestion: NOT_AVAILABLE_IN_TESTED_ENVIRONMENT
Fallback: restricted artifact + approved tracker/check summary
Decision: according to feedback delivery requirement
~~~

Ngược lại, nếu policy bắt buộc PR inline feedback thì còn **integration gap** và phải có kế hoạch xử lý; không nói đã tích hợp đầy đủ.

### 15.6. Exception expiry là một scheduling trigger

Một waiver có expiry nhưng không có reminder/owner dễ trở thành miễn kiểm thử vĩnh viễn. Scheduler nên có:

~~~text
On waiver expiry approaching:
  schedule recovery check and notify owner

On waiver expired:
  mark exception invalid
  evaluate release gate per approved policy

Never:
  silently extend waiver or mark scan PASS.
~~~

**Khi ngoại lệ hết hạn, nghĩa vụ gốc vẫn tồn tại**. Một completed workaround không tự thỏa full scan obligation.

## 16. Provenance, timestamps và sự đúng đắn của scheduler

### 16.1. Ba thời điểm dễ bị nhầm

| Thời điểm | Nghĩa |
| --- | --- |
| Scheduled at | Planner tạo due item |
| Started/finished at | Process thực thi |
| Validated at | Evidence được xác minh có thể dùng |

Một scan completed lúc 01:00 nhưng validation phát hiện wrong commit lúc 01:05 **không trở thành last valid**. Report age/freshness nên dùng **thời điểm assessment hợp lệ** theo chính sách, gắn cả source/artifact identity.

### 16.2. Scan artifact là đối tượng có identity

~~~text
assessmentId = immutable run identity
toolVersion = pinned observed version
ruleRevision = reviewed pack/suite
sourceRevision = SHA or equivalent
buildDigest = immutable artifact identifier
deploymentDigest = observed runtime target
plannedScope = exact modules/routes/roles
actualCoverage = verified performed scope
qualityVerdict = COMPLETE / PARTIAL / INVALID
~~~

Không chỉ lưu `last_scan: yesterday`. Nếu source mới deploy trong ngày, một DAST run hôm qua có thể stale dù vừa được chạy “gần đây”.

### 16.3. Timestamp/clock và time zones

- Lưu machine timestamps ở UTC (ISO 8601) khi phù hợp.
- Hiển thị giờ địa phương theo team/maintenance window.
- Không so string ngày tháng mơ hồ `12/07/26`.
- Khi chạy weekly cron, xét DST ở nơi áp dụng.
- `last_valid_at` không được forward nếu run thất bại.
- Due calculation phải xử lý clock skew/idempotency.

Một maintenance window có thể dùng giờ địa phương, nhưng audit timestamps nên đủ thông tin múi giờ để tránh chạy trùng/bỏ chạy.

### 16.4. Scheduler idempotency và concurrency control

Nếu webhook PR và cron cùng yêu cầu một scan:

~~~text
Obligation: svc-payments / SEMGREP_FULL / source abc1234 / ruleset R7
Request A: merge event
Request B: scheduled timer

Expected:
  1 authoritative assessment or controlled reused valid result
  2 trigger records linked to that obligation
  no duplicate tickets or false due advancement
~~~

Một job khác version/ruleset/source **không được gộp nhầm** vì cùng service. Dùng idempotency key hợp đồng scan, locks/leases và audit.

### 16.5. Không ưu tiên scheduled jobs hơn security incident một cách máy móc

Nếu P3 job gần due và một P0 auth incident xuất hiện:

- Thực hiện triage/incident response ngay với nguồn lực được phê duyệt.
- Có thể preempt/suspend queue jobs chưa chạy, không đánh chúng completed.
- Preserve P3 due item và reschedule với aging.
- Giữ run IDs/cancellation reasons cho audit.
- Không mở ZAP active production chỉ vì incident nghiêm trọng.

Ưu tiên linh hoạt phải đi cùng **đúng trạng thái obligation và an toàn của target**.

### 16.6. Mismatch source vs runtime không được giấu

~~~text
CodeQL: scanned source abc1234
Semgrep: scanned source abc1234
ZAP: ran on staging image from def5678
Candidate release: image from abc1234

Conclusion:
  source SAST evidence can be assessed for abc1234,
  runtime DAST evidence does not prove release abc1234.
~~~

Cần deploy matching artifact rồi thực hiện authorized DAST nếu policy yêu cầu, hoặc ghi **PROVENANCE_GAP** với exception thuộc quyền.

## 17. KPI và SLO: đo chất lượng lịch quét, không chỉ số scans

### 17.1. Những số đếm dễ đánh lạc hướng

“500 scans/tháng” có thể vô nghĩa khi:

- 200 runs là retry cùng một job lỗi.
- 100 runs chỉ quét trang login.
- 50 runs có CodeQL database thiếu module.
- 100 runs là Semgrep fast subset nhưng được gọi full SAST.
- 50 runs còn lại xuất report malformed.

Một dashboard tốt phải tách **scheduled obligations, execution attempts, valid assessments và coverage**.

### 17.2. Nhóm KPI đáng theo dõi

| KPI | Định nghĩa | Tác dụng |
| --- | --- | --- |
| **On-time valid assessment rate** | Obligations có valid assessment đúng hạn / obligations đến hạn | Chất lượng lịch |
| **Required scan completion** | Runs hoàn tất / runs đã lên lịch | Reliability phần execution |
| **Valid coverage rate** | Planned scope được đánh giá hợp lệ / planned scope | Lỗ hổng bao phủ |
| **Overdue obligation count/age** | Số/khoảng quá hạn theo priority | Backlog và rủi ro tồn đọng |
| **Time to first PR signal** | Từ event đến valid initial feedback | Developer speed |
| **P95 full SAST duration** | Khoảng 95th percentile của runs phù hợp | Budget/capacity |
| **DAST request budget compliance** | Runs không vượt ROE / DAST runs | Safety |
| **Authentication-valid DAST ratio** | Runs có correct principal baseline / required auth runs | Coverage chất lượng |
| **Tool failure rate** | Scanner/config errors / required runs | Platform reliability |
| **Ingestion delivery rate** | Valid reports được host nhận / reports phải publish | PR feedback |
| **Confirmed finding triage latency** | Từ raw finding đến technical verdict | Review throughput |
| **Time to fix verified** | Từ confirmed đến fix retested | Remediation |
| **Waiver expiry compliance** | Waivers đã được re-review trước expiry / due waivers | Governance |

Đừng gọi một scanner success ratio là “% ứng dụng an toàn”. Nó chỉ đo **độ tin cậy của quá trình đo**, không phải độ hoàn hảo của hệ thống.

### 17.3. Bài toán mẫu: số scan chạy xong và số hợp lệ khác nhau

Trong tháng có **80 obligations** bắt buộc theo catalog:

- 74 runs kết thúc về mặt kỹ thuật.
- 68 runs có planned source/roles được đánh giá đúng và report valid.
- 62 runs đạt yêu cầu **đúng hạn**.
- 6 valid runs trễ hạn.
- 6 technical completions nhưng thiếu coverage/invalid report.
- 6 obligations chưa hoàn thành execution.

Khi đó:

\[
\text{Execution completion} = \frac{74}{80}\times100\%=92{,}5\%.
\]

\[
\text{Valid coverage obligation rate}
=\frac{68}{80}\times100\%=85\%.
\]

\[
\text{On-time valid rate}
=\frac{62}{80}\times100\%=77{,}5\%.
\]

**80/80 jobs được schedule** không đồng nghĩa 80 valid assessments. Các chỉ số phải tính theo **obligations** chứ không nhân số retry attempts để tăng tỷ lệ.

### 17.4. Phân tầng KPI theo criticality

Một hệ thống có thể đạt 95% on-time overall nhưng thất bại cả 2 obligations P0. Do đó báo riêng:

~~~text
P0: 8/10 valid on time    -> 80%
P1: 22/25 valid on time  -> 88%
P2: 21/25 valid on time  -> 84%
P3: 11/20 valid on time  -> 55%
Overall: 62/80           -> 77.5%
~~~

Đây là ví dụ số học minh họa. P0 missed scans cần **escalation có ưu tiên**, ngay cả khi overall dashboard có màu xanh.

### 17.5. Đo thời gian phơi lộ không được đánh giá

Một metric hữu ích:

\[
\text{Assessment lag}
=\text{time of valid result}-\text{relevant risk event time}.
\]

Ví dụ auth change merged 09:00, required targeted SAST + regression valid lúc 10:30 ⇒ lag 90 phút. Nếu scanner fail 09:20 rồi valid 15:00, lag là **6 giờ**, không phải 20 phút.

**Lag không phải “thời gian tồn tại lỗ hổng”**; nó chỉ biểu thị độ trễ có bằng chứng để đánh giá relevant change.

### 17.6. Guardrail về false positive và confidence

Theo dõi FP rate trong **mẫu đã review**:

\[
\text{FP rate among reviewed}
=\frac{\text{reviewed FP}}{\text{reviewed TP}+\text{reviewed FP}}.
\]

Không đưa findings chưa triage vào mẫu số để làm precision trông cao hơn. Một ruleset nhiều FP có thể giảm developer trust; nên tune với positive/negative fixtures thay vì tắt toàn bộ lớp phát hiện quan trọng.

### 17.7. Báo cáo trend phải giải thích thay đổi phạm vi

Nếu tuần trước 10 services được quét full, tuần này 6 services vì runner outage, số alerts giảm không đủ để nói mức rủi ro giảm. Dashboard nên hiển thị:

- Planned vs valid assessment count.
- Source/rule/query coverage differences.
- Newly detected due to rule update.
- Confirmed vs pending vs FP.
- Overdue/stale evidence.
- Tool/ingestion outages.

Trend không normalize theo scope có thể dẫn tới **quyết định sai về bảo mật**.

## 18. Sự cố vận hành và catch-up: làm gì khi lịch không được thực hiện?

### 18.1. Một sự cố tool có thể tạo rủi ro assurance

Giả sử CodeQL full dành cho 5 services P0 fail vì registry outage. Không có evidence rằng source nguy hiểm, nhưng cũng **không có evidence rằng required SAST đã chạy**. Đây là **assessment gap**:

- Tạo incident cho platform owner.
- Giữ due obligations và ảnh hưởng tới release.
- Fix dependency/credential/registry theo hướng an toàn.
- Retry bounded trên đúng source/query scope.
- Không phát report `0 issues` giả.

### 18.2. Tách nguyên nhân vận hành

| Nguyên nhân | Nhóm | Hành động |
| --- | --- | --- |
| Runner pool thiếu RAM | Capacity | Điều phối resource/concurrency |
| Query pack không tải | Config/network | Restore source/pin revision |
| CodeQL thiếu classpath | Extraction quality | Fix build |
| Semgrep parse lỗi | Tool/config | Fix ruleset/input |
| ZAP browser driver fail | Runtime setup | Fix add-on/driver |
| Staging rate limited | DAST safety | Stop/defer, review ROE |
| Code scanning upload 403 | Ingestion | Fix permissions/trust model |
| Finding confirmed | Application security | Owner remediation |
| Risk waiver expired | Governance | Review/revoke, enforce due |

Không đưa mọi trường hợp lên tracker dưới nhãn `Critical vulnerability`: cần **owner và quy trình khác nhau**.

### 18.3. Circuit breaker cho DAST khi target bất thường

Một DAST executor có thể có stop conditions:

~~~text
if out_of_scope_target:
  STOP + incident
if repeated_429 or elevated_5xx:
  STOP + notify staging owner
if unexpected_data_mutation:
  STOP + cleanup/investigate
if auth_baseline_lost:
  STOP + mark protected coverage invalid
if max_time_or_requests_reached:
  STOP + report partial coverage
~~~

Đây là logic khái niệm, không phải script đã chạy. **Circuit breaker là biện pháp an toàn**, không phải thất bại cần bị “vô hiệu để scan tiếp”.

### 18.4. Quá hạn do maintenance

Một staging được bảo trì 2 ngày có thể khiến DAST P1 trễ. Cần:

- Ghi approver/window và reason.
- Giữ due item pending.
- Catch-up khi target valid và được phép.
- Báo release gate về coverage gap.
- Có exception được review nếu business cần release trước.
- Không tự thay approved interval từ 14 lên 90 ngày.

### 18.5. Ưu tiên catch-up sau outage lớn

Khi có 100 jobs overdue, nên xếp:

1. P0/critical due và services có affected advisories.
2. Services đang chuẩn bị release.
3. P1 và overdue lớn.
4. P2/P3 theo aging để tránh starvation.

Đồng thời xét **tính khả thi**, staging windows và per-service locks. Không chạy 100 ZAP active scans đồng loạt để “trả nợ”.

### 18.6. Re-scan không phải lúc nào cũng cần mọi revision đã bỏ lỡ

Nếu một service đã merge 50 commits trong outage, scan latest main có thể hợp lý cho **current code assurance** và tiết kiệm runner. Nhưng:

- Giữ historical gap/incident record.
- Release artifacts cũ đã phát hành có thể cần **separate impact analysis**.
- Security regression được fix rồi revert có thể không thấy ở latest; audit/git history vẫn có giá trị.
- Policy cần quy định khi nào phải đánh giá historical release versions.

Không xoá lịch sử “50 commits chưa được quét” chỉ vì latest branch scan đã thành công.

### 18.7. Fail-closed không có nghĩa luôn dừng mọi hoạt động

Một required security gate fail có thể chặn merge/release theo policy. Tuy nhiên:

- DAST scheduled scan không dành cho mọi PR có thể là asynchronous obligation.
- Tooling outage có thể có **waiver chính thức** dưới người chịu trách nhiệm.
- Prioritization team vẫn có thể xử lý incidents/critical fix branch theo quy trình đặc biệt.

Điều cốt lõi: **không trình bày gap như success**. Các lựa chọn phát hành/waiver thuộc quyền risk owner, có evidence và expiry.

## 19. Runbook 12 bước: thiết kế lịch quét cho một danh mục dịch vụ

### Bước 1 — Chốt mục tiêu và phạm vi

Xác định:

~~~text
Included repos/services/environments:
Authorized source scanning tools:
Authorized DAST targets and ROE:
Required release controls:
Target PR latency:
CI runner and staging budgets:
Security/compliance requirements:
Owner and approval roles:
~~~

Không tự thêm production endpoints hoặc tài sản của đơn vị khác vì “quét sẽ giúp an toàn”.

### Bước 2 — Xây danh mục tài sản với owner

Với từng service: business owner, technical owner, sensitive data, exposure, deployed paths, source repo, runtime environments, critical dependencies.

Đánh dấu `UNKNOWN` khi thiếu dữ liệu; owner xác nhận trước khi quyết định hạ tier.

### Bước 3 — Phân criticality

Áp các tiêu chí business impact, privacy, auth trust, blast radius. Ghi **rationale**; một T4/internal high-PII service không nên bị xếp low chỉ vì không public.

### Bước 4 — Đo change velocity

Chọn rolling window, ví dụ 30 ngày. Thu merges/deploys/security-sensitive changes; loại commit noise nhưng không tự bỏ change type auth/config. Đặt V1–V4 với ngưỡng tổ chức đã duyệt.

### Bước 5 — Xác định overrides

Event triggers: new public API, auth policy, security fix, affected advisory, source/CI rule changes, configuration exposure, compliance deadline. Cơ chế override phải có audit.

### Bước 6 — Tạo ma trận ưu tiên

Gán P0–P3 dựa C×V và overrides. Lấy mẫu các service phản trực giác để kiểm tra policy không quá “commit-count-centric”.

### Bước 7 — Chọn scanner và độ sâu

Với mỗi tier ghi fast Semgrep PR, CodeQL full, ZAP baseline, authenticated DAST, active theo ROE, và các tests ngoài scanner như BOLA regression.

### Bước 8 — Đặt interval và due item

Thiết lập min cadence, SLA event-triggered, last valid, next due, catch-up rules. Không reset due vì scanner đã start mà fail.

### Bước 9 — Tính capacity và an toàn

Ước lượng runner-minutes, analyst hours, staging windows, concurrency, ZAP request budget. Kiểm tra bursts và reserve cho critical incidents.

### Bước 10 — Triển khai bằng policy-as-code có review

Gắn CI triggers, artifact provenance, context/ROE allowlists, required gate và record schema. Ruleset/scheduler changes cần protected review.

### Bước 11 — Inject failure paths

Mô phỏng: scanner missing, CodeQL extraction partial, ZAP auth lost, invalid report, wrong SHA, API upload fail, runner outage, waiver expired. Expected: **không false PASS, due không bị reset**.

### Bước 12 — Vận hành và điều chỉnh định kỳ

Theo dõi P0/P1 overdue, valid coverage, PR latency, FP triage và DAST safety. Sau incident/rule update/onboarding service, review risk tier/thresholds và capacity. Không tự động hạ tier khi budget vượt.

## 20. Ví dụ pseudocode cho scheduler có kiểm tra trách nhiệm

### 20.1. Tạo nghĩa vụ từ policy

~~~python
# Pseudocode giáo dục, không chạy production.
# schedule_policy, event_store, owner approval và evidence APIs chưa triển khai.
def desired_assessments(asset, events, policy):
    tier = policy.base_tier(asset["criticality"], asset["velocity"])
    tier = policy.apply_verified_risk_overrides(asset, events, tier)

    items = policy.periodic_obligations(asset, tier)
    for event in events:
        if policy.is_relevant_and_trusted(event, asset):
            items += policy.event_obligations(asset, event, tier)
    return policy.deduplicate_obligations(items)
~~~

Điểm quan trọng: **events phải đáng tin**; một PR tác giả tự khai low-risk không nên thay automatic decision không qua review.

### 20.2. Chọn những obligations đến hạn

~~~python
def choose_due_items(obligations, now, policy):
    due = []
    for item in obligations:
        if item["state"] == "VALID_COMPLETE":
            continue
        if item["due_at"] <= now or item.get("urgent_trigger"):
            due.append(item)

    return sorted(
        due,
        key=lambda x: (
            policy.urgency_rank(x["priority"]),
            x["due_at"],
            x["asset_id"]
        )
    )
~~~

Đây chỉ là **sort giản lược**, không xử lý starvation, budget, approvals, locks, recurring windows hoặc fair scheduling. Một implementation thực cần scheduling constraints và **aging priority**.

### 20.3. Chặn cập nhật freshness khi evidence thiếu

~~~python
def is_valid_for_due_obligation(run, obligation):
    return all([
        run.get("execution") == "COMPLETED",
        run.get("report_integrity") == "VALID",
        run.get("provenance") == "MATCHED",
        run.get("coverage") == "COMPLETE_FOR_REQUIRED_SCOPE",
        run.get("assessment_type") == obligation["type"],
        run.get("ruleset_or_query_revision") == obligation["revision"],
        run.get("scope_id") == obligation["scope_id"],
    ])

def update_obligation_if_valid(run, obligation):
    if is_valid_for_due_obligation(run, obligation):
        obligation["last_valid_at"] = run["validated_at"]
        obligation["state"] = "VALID_COMPLETE"
    else:
        obligation["state"] = "INCOMPLETE_NEEDS_ACTION"
    return obligation
~~~

Đây là **mẫu logic**, không phải thuật toán đầy đủ. Với ZAP, predicate phải thêm auth/context/ROE/handler/target revision; với CodeQL là database extraction; với Semgrep là rule/file scope. Actual policy có thể chấp nhận equivalent version/scope, nhưng phải **chứng minh tính tương đương**.

### 20.4. Xử lý nhiều lỗi đồng thời

~~~yaml
# One assessment may have multiple independent reasons.
result:
  asset: "svc-payments"
  execution: "COMPLETED"
  report_integrity: "VALID"
  provenance: "MATCHED"
  coverage: "PARTIAL"
  confirmed_findings:
    - "SEC-PAY-SQL-042"
  quality_reasons:
    - "PAYMENTS_MODULE_NOT_EXTRACTED"
  security_reasons:
    - "CONFIRMED_SQL_INJECTION_OPEN"
  gate: "BLOCK_SECURITY_AND_QUALITY"
  update_last_valid_full: false
~~~

**Không return sớm làm mất confirmed finding** vì scanner khác thiếu coverage. Các reason categories phục vụ hai owner: application remediation và CI/scanner platform.

### 20.5. Khi policy được thay đổi

Một thay đổi từ `cadence_days: 7` sang `30` phải:

1. Được review bởi risk owner.
2. Có lý do và effective date.
3. Giữ audit lịch cũ và missed due items.
4. Tính lại due date theo policy migration đã duyệt.
5. Không xóa hidden backlog/waiver.

Chỉ đổi cron string mà không tính nghĩa vụ quá hạn có thể làm hệ thống **báo sai compliance**.

## 21. Case study: tối ưu lịch cho sáu dịch vụ

### 21.1. Bối cảnh giả định

Một tổ chức có sáu dịch vụ, CI hỗ trợ Semgrep và CodeQL, ZAP chỉ được chạy ở **staging đã phê duyệt**:

1. `checkout-api`: public payment service dùng Java/Spring.
2. `identity-gateway`: auth/token validation dùng chung.
3. `customer-profile`: API chứa PII.
4. `marketing-web`: public frontend thay đổi liên tục.
5. `internal-analytics`: dashboard dữ liệu tổng hợp.
6. `docs-archive`: tài liệu nội bộ ít thay đổi.

Có **800 runner-minutes/tuần** cho periodic security jobs, chưa kể mọi PR tests. Staging có request limits, test accounts và maintenance windows riêng. Mục tiêu là **đáp ứng critical assessments đúng hạn, giảm độ trễ PR nhưng không bỏ coverage**.

### 21.2. Criticality, velocity và tier

| Service | C | V | Exposure/data | Tier | Lý do |
| --- | ---: | ---: | --- | --- | --- |
| Checkout | 4 | 4 | Public, financial | **P0** | Impact cao, thay đổi nhanh |
| Identity gateway | 4 | 1 | Shared auth, ít deploy | **P1** | Trust core, cần override khi auth đổi |
| Customer profile | 3 | 3 | PII API | **P1** | Nhạy cảm, thay đổi thường |
| Marketing web | 2 | 4 | Public UI | **P1** | JS/input changes liên tục |
| Internal analytics | 2 | 2 | Internal, aggregated data | **P2** | Moderate impact/churn |
| Docs archive | 1 | 1 | Stable internal | **P3** | Impact/churn thấp |

Kết quả theo **ma trận baseline** ở phần 5. `identity-gateway` có thể được **override P0** ngay khi có authentication/session change. Tần suất thấp không có nghĩa auth changes được phép chờ hai tuần.

### 21.3. Lịch sơ bộ cho từng dịch vụ

| Service | PR/source | Full SAST | DAST staging |
| --- | --- | --- | --- |
| Checkout | Fast Semgrep relevant PR; deep tests cho payment/auth | Ví dụ 7 ngày | Baseline sau approved deploy; targeted authenticated tests |
| Identity | SAST+auth regression với mọi relevant change | Ví dụ 14 ngày | Auth flow tests sau relevant change |
| Customer profile | Semgrep PR + tenant tests | Ví dụ 14 ngày | Authenticated role/tenant cases |
| Marketing | Fast JS/TS rules | Ví dụ 14 ngày | Browser/passive khi relevant deploy |
| Internal analytics | Lightweight PR checks | Ví dụ 30 ngày | Staging targeted theo policy |
| Docs archive | Change-triggered checks | Ví dụ 90 ngày | Approved hosting/runtime baseline khi cần |

**Mọi interval chỉ minh họa** và phải so với tiêu chuẩn ngành/hợp đồng/quy định riêng của tổ chức. Không tự bật ZAP active scan trên production.

### 21.4. PR latency và full scan khác nhau

Số giả định:

~~~text
Checkout fast Semgrep PR: p95 ≈ 2 minutes
Checkout CodeQL full: 38 minutes
ZAP approved staging baseline: 12 minutes
~~~

Không loại bỏ CodeQL chỉ vì nó dài hơn PR fast scan; cân nhắc **build caching, scheduled capacity, query selection theo rủi ro và full cadence**. Fast PR signal không thay thế deep scan data flow trong module quan trọng.

### 21.5. Một thay đổi auth nhỏ gây override

Ngày thứ Ba, `identity-gateway` sửa session validator:

~~~text
Baseline: C4 V1 -> P1
Event: AUTHN_OR_SESSION
Override: P0 targeted assessment now
Required:
  SAST on correct source SHA
  approved CodeQL queries where applicable
  session/auth regression tests
  authorized staging behavior verification
  affected downstream consumer review
~~~

Không đợi periodic full scan. Nếu shared gateway ảnh hưởng nhiều services, lựa chọn downstream tests theo **dependency impact mapping**, không tự fan-out vô hạn.

### 21.6. CodeQL báo zero dù thiếu module

Full CodeQL checkout:

~~~text
Execution: COMPLETED
Planned Java modules: api, domain, payments
Extracted modules: api, domain
SARIF: valid, results=[]
Upload: accepted
Assessment coverage: PARTIAL
Full obligation satisfied: NO
~~~

**Không có findings trong 2 modules đã quét không chứng minh payments sạch**. Giữ due item chưa thỏa; build owner sửa task graph/extraction, chạy lại đúng source/query pack.

### 21.7. Coverage được sửa tạo newly detected finding

Sau khi CodeQL trích xuất đủ 3 modules, một candidate SQL injection xuất hiện trong payments. Đây là **NEWLY_DETECTED_AFTER_COVERAGE_REPAIR**, chưa chứng minh source vừa bị làm xấu đi. Reviewer đọc input→sink, xác minh TP/FP, thực hiện fix/verification hoặc rule tuning có evidence.

Không tự gắn trách nhiệm cho người mở PR gần nhất hoặc đánh FP để đưa pipeline về xanh.

### 21.8. ZAP bị rate limit trên staging

~~~text
Target: isolated staging
ROE: max 500 requests, concurrency 1
Observed: repeated 429 after 180 requests
Action: STOP
Assessment: PARTIAL_SAFE_STOP
Next: staging owner review rate limits and fixtures
~~~

Không tăng threads hoặc đổi mục tiêu sang production. DAST due chưa thỏa, nhưng evidence hợp lệ ở phần đã được thăm có thể lưu lại **với giới hạn coverage rõ ràng**.

### 21.9. Rule pack upgrade làm alerts tăng

Semgrep R8 có 18 alerts so với R7 có 10. Có thể do **query/rule behavior thay** chứ không chỉ có 8 vulnerabilities mới:

1. Chạy positive/negative fixtures trên R8.
2. So cùng source/scope nếu có thể.
3. Phân loại newly detected do rule change.
4. Triage TP/FP với owner.
5. Giữ versioned original reports và điều chỉnh baseline policy.

Không dùng tổng alerts để đánh giá độc lập mức an toàn.

### 21.10. KPI sau khi cân bằng

Số liệu giả định:

| Chỉ số | Trước | Sau | Diễn giải |
| --- | ---: | ---: | --- |
| P95 PR feedback | 18 phút | 4 phút | Developer nhận tín hiệu sớm hơn |
| P0 valid on-time | 7/10 | 10/10 | Lịch đáng tin hơn |
| Overdue full assessments | 9 | 2 | Backlog giảm |
| DAST safety stops | 1 | 1 | Safety control vẫn hiệu lực |
| Duplicate PR tickets | 20 | 3 | Dedup cải thiện |
| Fixes verified đúng artifact | 4 | 7 | Vòng remediation cải thiện |

Không cố đưa số safety stops về 0 bằng cách tắt circuit breaker. Một stop đúng khi staging 429 là **điều kiện an toàn được thực thi**.

### 21.11. Docs từ internal sang public

`docs-archive` C1V1=P3 được gateway cấu hình thành public:

~~~text
Event: exposure internal -> public
Action:
  owner/security review and tier recompute
  hosting/TLS/headers/exposed-content checks
  authorized runtime baseline update
  preserve prior P3 audit history
~~~

Source không đổi nhưng exposure tăng, nên có thể cần immediate assessment. **V1 không đồng nghĩa không có risk events**.

### 21.12. Báo cáo cuối không chỉ là một tỷ lệ pass

~~~yaml
# Internal program review example.
program:
  services: 6
  tier_distribution: {P0: 1, P1: 3, P2: 1, P3: 1}
  urgent_events:
    - "auth gateway session change"
    - "payments CodeQL extraction gap"
    - "docs archive became public"
  outstanding:
    - "full CodeQL rerun after extraction repair"
    - "ZAP approved rerun after safe stop"
  security_findings: "tracked separately with technical verdicts"
  decision: "review each obligation by quality and risk"
~~~

Không kết luận “6/6 dịch vụ an toàn”. Phải báo **nghĩa vụ nào đã thỏa, gap nào chưa xử lý, ai chịu trách nhiệm và hạn khắc phục**.

## 22. PoC 12 bước: triển khai lịch quét dựa trên rủi ro và thay đổi

PoC phải chứng minh hai việc: **scheduler tạo đúng loại nghĩa vụ từ criticality/change events**, và **assessment không được coi là hợp lệ khi tool chạy sai hoặc scope thiếu**. Mọi dữ liệu và scanner traffic chỉ dùng trên **synthetic repositories/staging được cấp quyền**.

### Bước 1 — Xác định phạm vi PoC

~~~yaml
# Test manifest, KHÔNG phải file cấu hình của công cụ cụ thể.
poc:
  name: "risk-and-change-based-security-schedule"
  assets:
    - "synthetic-payment-api"
    - "synthetic-internal-dashboard"
    - "synthetic-static-docs"
  approved_tools:
    sast: ["semgrep", "codeql"]
    dast: ["zap-on-isolated-staging"]
  target_ci: "authorized test CI"
  source: "synthetic repo with positive/negative security fixtures"
  out_of_scope:
    - "production DAST"
    - "live customer data"
    - "unapproved active scanning"
  required_evidence:
    - "asset and change classifications"
    - "due ledger"
    - "scan outputs and quality"
    - "coverage and gate decisions"
~~~

Trước khi chạy, ghi **người phê duyệt ROE, test account/host allowlist và request budget**. Nếu staging chưa được phép, PoC vẫn có thể thử **scheduler logic và SAST fixtures**, còn DAST phải ghi `NOT_EVALUATED`.

### Bước 2 — Tạo 3 tài sản với ground truth

Ví dụ:

| Asset | C | V | Expected tier | Tính chất |
| --- | ---: | ---: | --- | --- |
| Payment | 4 | 4 | P0 | Public, financial |
| Internal dashboard | 2 | 2 | P2 | Internal, moderate churn |
| Static docs | 1 | 1 | P3 | Stable, lower impact |

Các trường `owner, source repo, deployment, approved scan types, expected modules/routes` phải có. Test một asset thiếu owner/exposure để bảo đảm **không tự xếp P3**.

### Bước 3 — Thiết lập policy có version

~~~yaml
# Policy model minh họa, KHÔNG phải native scheduler syntax.
schedule_policy:
  version: "reviewed-policy-R1"
  baseline:
    P0: {full_sast_days: 7, pr_fast_sast: true}
    P1: {full_sast_days: 14, pr_fast_sast: true}
    P2: {full_sast_days: 30, pr_fast_sast: true}
    P3: {full_sast_days: 90, pr_fast_sast: "when_relevant"}
  overrides:
    - "auth_or_tenant_policy_change"
    - "affected_exploited_advisory"
    - "new_public_endpoint"
    - "confirmed_finding_fix_needing_verification"
  full_scan_freshness: "only_after_valid_required_scope"
  waiver: "approval-and-expiry-required"
~~~

Chu kỳ chỉ là số thử nghiệm. Không tự dùng file này để chứng minh tuân thủ quy định ngành hoặc làm workflow production.

### Bước 4 — Inject change events

| Event | Asset | Expected |
| --- | --- | --- |
| E01: docs text change | Docs | Lightweight change checks, full clock unchanged |
| E02: API auth filter change | Payment | Immediate high-priority SAST + auth regression |
| E03: feature flag enables endpoint | Dashboard | Reclassify exposure/route, targeted tests |
| E04: approved full scan due | Payment | Queue full SAST |
| E05: query pack update | All affected | Controlled rebaseline, not “all bugs newly introduced” |
| E06: affected security advisory | Payment | Prompt scoped reassessment |
| E07: P3 full due amid P0 incident | Docs | Due retained with aging; not lost |

Phải test events **có source/trust metadata**. Một PR author tự khai `docs-only` trong khi sửa auth library là case **classifier ambiguity**.

### Bước 5 — Tạo due ledger và xác minh thời hạn

~~~text
asset          obligation         due           last valid
payment        CODEQL_FULL        today         7 days ago
dashboard      SEMGREP_FULL       later         10 days ago
docs           SEMGREP_BASELINE   next week     80 days ago
~~~

Tính due dựa **last valid**, không dựa last job attempt. Test trạng thái `FAILED`, `PARTIAL`, `SKIPPED` không làm thay đổi last-valid timestamp.

### Bước 6 — Chạy approved fast SAST trên PR fixture

Chạy Semgrep trong test repository/runner đã được cấp quyền và pinned ruleset; ghi:

- Source SHA.
- Rule IDs/revision/config.
- Planned files, actual evaluated files.
- Process and report integrity.
- Raw findings và triage status.
- Policy outcome.

Nếu scanner không cài hoặc ruleset không load, expected là **ASSESSMENT_INVALID**, không phải `0 findings`. Không nhất thiết phải dùng một CLI flag nhất định nếu version/mode khác; kiểm chứng theo tài liệu tool đã pin.

### Bước 7 — Full CodeQL trên Java fixture

Với fixture Java có `api` và `payments` modules:

1. Chọn JDK/build mode đúng version CodeQL.
2. Tạo code database đúng source commit.
3. Xác minh cả hai modules được extract.
4. Chạy approved query pack có positive/negative SQL fixtures.
5. Kiểm tra SARIF, query errors, file/line.
6. Ghi analysis quality riêng ingestion status.

Fault injection: cố ý làm build chỉ extract `api`. Expected `COVERAGE_PARTIAL`, **full due không được thỏa** dù `SARIF results: []`.

### Bước 8 — ZAP discovery trong isolated staging

Chỉ khi đã có ROE:

- Deploy đúng fixture image digest.
- Dùng ZAP baseline/passive trên approved safe paths.
- Với protected API, dùng account A/B và session control.
- Ghi planned vs handler-confirmed requests, not just URL count.
- Đặt timeout, request/rate limits, logout/destructive exclusions.
- Không bật active scan ngoài phê duyệt riêng.

Fault injection: mock staging trả `429`, hoặc browser mất session. Expected **SAFE_STOP_PARTIAL/AUTH_SETUP_FAILED**, không là security PASS.

### Bước 9 — Chứng minh scheduler idempotent và không starve

Inject cùng một event hai lần:

~~~text
PR merge event #41
PR merge event #41 (redelivered webhook)

Expected:
  one authoritative assessment obligation
  two event records / dedup link
  no duplicate scanner storm
~~~

Sau đó inject P0 jobs liên tục và P3 overdue, kiểm tra **aging/reserved capacity** giữ minimum scan cadence của P3, không để nó bị bỏ vĩnh viễn.

### Bước 10 — Test các failure paths của gate

| Test ID | Fault injection | Expected |
| --- | --- | --- |
| F01 | Semgrep binary missing | Tool setup failed |
| F02 | Ruleset path invalid | Config/scan invalid |
| F03 | CodeQL database incomplete | Full obligation still due |
| F04 | Query suite update drops finding | Rule drift, not auto-fixed |
| F05 | SARIF wrong SHA | Provenance invalid |
| F06 | SARIF upload 403 | Ingestion failed; findings preserved |
| F07 | ZAP login redirects | Authenticated scope not evaluated |
| F08 | ZAP rate limit 429 | Safe stop and partial evidence |
| F09 | Required job skipped | Assessment not evaluated |
| F10 | Scanner timeout | No last-valid refresh |
| F11 | Waiver expired | Release gate requires re-review |
| F12 | Valid confirmed finding + partial other scanner | Keep security and quality reasons |
| F13 | PR webhook repeated | No duplicate obligations |
| F14 | Tier owner/metadata unknown | Conservative review, not downgrade |

Các faults chỉ dùng **mocks/fixtures/test CI**, không gây sự cố lên production hay dịch vụ bên thứ ba.

### Bước 11 — Chứng minh việc sửa và re-scan đúng artifact

Một SQL injection fixture:

1. CodeQL/Semgrep báo candidate với rule/query revision.
2. Reviewer xác minh TP trên source path.
3. Developer sửa parameterized query.
4. Targeted rerun đúng fix commit, full scanner controls vẫn hoạt động.
5. Integration test chạy trên build mới nếu cần runtime.
6. Finding chuyển `FIXED_VERIFIED` sau evidence.
7. Scheduled full due vẫn giữ nếu targeted scan không equivalent full.

Nếu finding biến mất vì query pack bị tắt, gate phải **fail quality/control test**, không gọi fixed.

### Bước 12 — Báo cáo kết quả PoC và giới hạn

~~~text
Scope, owners, ROE:
Asset catalog and versioned policy:
Risk/velocity classification tests:
Event override test results:
Due ledger and last-valid behavior:
PR fast SAST correctness:
Full CodeQL coverage/extraction validity:
Authorized ZAP staging run outcomes:
Runner-minutes and staging request budget:
Queue fairness and idempotency:
Report integrity/provenance:
Triage/fix verification:
Failure-path test IDs:
Approved exceptions/expiry:
Decision: SELECT / CONDITIONAL / REVIEW / REJECT
Known gaps and owners:
~~~

Một PoC chỉ chạy scanner một lần mà không thử **missed due, invalid report hoặc source mismatch** chưa đủ để khẳng định lịch quét vận hành an toàn.

## 23. Bài tập tình huống và đáp án gợi ý

Tất cả tình huống đều là **mô phỏng**. Với mỗi case, hãy trả lời **(1) tier và trigger gì? (2) loại phép kiểm nào cần chạy khi được cấp quyền? (3) thế nào là valid result? (4) scheduler/gate nên báo gì?**

### Tình huống A — Payment API thay đổi mỗi ngày

Một API thanh toán public, C4V4, deploy trung bình 2 lần/ngày. Team đề nghị CodeQL full và ZAP active ở mọi commit.

**Gợi ý:** Baseline P0; chọn **fast PR SAST**, deep/full scan theo cadence và high-risk change overrides, staging DAST theo approved deployments. Active ZAP chỉ trong **ROE riêng**, không mặc định mỗi commit. Tính capacity và side effects.

### Tình huống B — Identity gateway ít thay đổi

Auth gateway có C4V1, không deploy trong 3 tháng. Team muốn bỏ mọi scan đến khi có commit mới.

**Gợi ý:** P1 baseline theo ma trận nhưng **impact rất cao**; vẫn cần periodic full checks/advisory monitoring. Một auth change phải tạo **urgent override**. No commit không đồng nghĩa không có CVE/config drift.

### Tình huống C — Docs-only thay đổi thật

Một PR chỉ sửa nội dung trang help, không đổi dependency/CI/config. Full CodeQL của cùng source vẫn còn 2 ngày mới đến hạn.

**Gợi ý:** Lightweight PR checks theo policy, không cần ép full deep analysis nếu không có risk trigger; **giữ full due clock**, không tự gia hạn vì PR fast pass.

### Tình huống D — Một dòng xóa tenant guard

PR chỉ xóa một điều kiện `tenantId` trong service method, classifier gắn “small change”.

**Gợi ý:** **AUTHZ_OR_TENANT_POLICY** override. Chạy SAST và A/B integration tests với owned fixtures; không dùng lines-changed thấp để downgrade scan. Không khẳng định BOLA chỉ theo pattern match.

### Tình huống E — Public endpoint được bật qua feature flag

Không có commit, nhưng config bật `/api/v1/reports` trên public gateway.

**Gợi ý:** Runtime exposure change cần reclassification và targeted approved staging DAST/API auth tests. Git-only scheduler sẽ bỏ sót sự kiện này.

### Tình huống F — Semgrep fast PR pass, CodeQL full quá hạn

50 PR liên tiếp có fast checks hợp lệ; last valid full CodeQL 40 ngày trước trong khi cadence 7 ngày.

**Gợi ý:** `OVERDUE_FULL_ASSESSMENT`, gate theo release policy. Fast PR không thỏa full. Cần capacity/owner/catch-up và có thể waiver có hạn nếu policy cho phép.

### Tình huống G — CodeQL quét thiếu module

Database tạo được, SARIF `results: []`, nhưng payments module không được extract.

**Gợi ý:** `COVERAGE_PARTIAL`; last valid full không update. Fix build/extraction, giữ due và rerun. Không gọi zero findings là full PASS.

### Tình huống H — Semgrep ruleset không tải

Registry timeout; job wrapper ghi `[]` và exit 0 nhờ `|| true`.

**Gợi ý:** `SCANNER_CONFIG_DOWNLOAD_FAILED`, report không thể xác thực. Required gate fail/review; bounded retry cùng revision; không parse failure thành zero findings.

### Tình huống I — ZAP staging trả 429

Critical service sau deployment, browser crawler gửi quá nhiều requests và bị rate limit.

**Gợi ý:** Stop theo ROE, ghi `PARTIAL_SAFE_STOP`, không tăng tốc/scan production. Giữ DAST due; coordination với staging owner để sửa budget/fixtures.

### Tình huống J — DAST chỉ thấy trang login

Public baseline thành công, nhưng protected API requests đều redirect login vì session expired.

**Gợi ý:** Đúng scope public, **AUTHENTICATED_COVERAGE_FAILED**. Test principal positive control và chạy lại approved user context. Không báo protected DAST clean.

### Tình huống K — Upload SARIF 403

CodeQL extraction/query hoàn tất và có 2 findings, nhưng host code scanning upload bị từ chối.

**Gợi ý:** Giữ local findings/quality evidence, đánh `INGESTION_FAILED`. Kiểm tra permissions/plan/event, retry upload an toàn. Nếu PR feedback là requirement bắt buộc, release/merge gate có thể cần block quality.

### Tình huống L — Query pack đổi, alerts giảm

Không sửa code, R7 có 20 issues; R8 còn 5.

**Gợi ý:** Không tự đóng 15 issues. So cùng source/scope, query tests và rule changes, ghi `RULE_DRIFT`; chỉ fixed sau valid code remediation test.

### Tình huống M — Scan chỉ chạy trên old commit

PR head vừa đổi sang commit B, nhưng scheduler reuse valid Semgrep artifact từ commit A.

**Gợi ý:** `PROVENANCE_MISMATCH`. Không thỏa due for B, phải scan đúng revision theo policy. Có thể cancel obsolete pending tasks nhưng không reuse kết luận sai.

### Tình huống N — Tháng nhiều commit, tuần ít commit

Marketing site C2 có 70 content commits/tuần, identity gateway C4 có 1 auth change. Team xếp marketing ưu tiên cao hơn identity.

**Gợi ý:** Change volume không thay **business impact**. C4 auth change có override P0 ngay; marketing có thể P1 baseline cho JS/input. Phân loại relevant security changes, không chỉ tổng commits.

### Tình huống O — Runner pool đầy lúc incident

Một vulnerability đang bị khai thác ảnh hưởng service P0, trong queue có 20 P3 scheduled scans.

**Gợi ý:** Preempt/reprioritize theo incident policy, **không mark P3 completed**. Đặt catch-up aging/reserved capacity và preserve due/owners. Không chạy DAST active ngoài ROE để tăng tốc.

### Tình huống P — P3 luôn bị starve

Mỗi tuần có P0 jobs mới, archived docs chưa được full baseline 9 tháng trong khi due 3 tháng/lần.

**Gợi ý:** Aging priority, reserved capacity hoặc deadline escalation. P3 là lower priority **không phải never scan**. Báo overdue count/age tách tier.

### Tình huống Q — Service không có owner

Asset catalog ghi repo hoạt động nhưng không rõ business/data owner, tự động xếp C1V1=P3.

**Gợi ý:** Metadata `UNKNOWN` phải review/conservative default. Không hạ risk chỉ vì thiếu dữ liệu. Assign owner và xác nhận exposure/sensitive data.

### Tình huống R — App nội bộ chứa dữ liệu bệnh nhân

Service internal, deploy ít nhưng có highly sensitive PII. Team cho C1 vì không public.

**Gợi ý:** Criticality khác exposure. Cần đánh giá impact/privacy/contract, có thể C3/C4 dù internal. Authenticated access controls và full cadence theo policy.

### Tình huống S — DAST production được “ủy quyền” bằng một chat message mơ hồ

Team muốn tự chạy ZAP full scan trên production vì đang quá hạn.

**Gợi ý:** Không chạy nếu không có **explicit ROE, owner, target paths, time, budget, prohibited actions, approval**. Dùng approved staging hoặc ghi gap/waiver; criticality không cấp phép.

### Tình huống T — Scanner fail nhưng last_scan_at đổi

Job CodeQL crash lúc 02:03, dashboard ghi full scan của service đã chạy “hôm nay” và đặt due +30 ngày.

**Gợi ý:** Lỗi model. Tách `last_started_at`, `last_completed_at` và `last_valid_at`; chỉ valid full assessment mới reset due. Cần retroactive fix ledger/overdue alert.

### Tình huống U — Hai triggers tạo hai runs

Merge event và weekly timer cùng yêu cầu Semgrep full cho source SHA A, query revision R7, tạo trùng scanner jobs.

**Gợi ý:** Idempotency key theo asset/assessment type/source/scope/rule revision và execution window. Có thể link nhiều trigger records vào một valid assessment; không gộp nếu scope/version khác.

### Tình huống V — Waiver scanner outage hết hạn

Security owner từng duyệt bỏ CodeQL full trong 7 ngày, giờ đã qua 10 ngày; scheduler tiếp tục cho merge.

**Gợi ý:** `WAIVER_EXPIRED`, re-review hoặc restore scan; gate theo policy. Không tự gia hạn waiver. Accepted vulnerability risk khác assessment waiver.

### Tình huống W — Dashboard báo “500 scans, 0 severe”

Một nửa là retries, nhiều reports không parse được và vài ZAP runs không login.

**Gợi ý:** KPI phải theo **required obligations và valid results**, không theo attempts. Báo execution/coverage/triage và stale evidence. Không suy code an toàn từ count.

### Tình huống X — CodeQL finding biến mất sau hotfix

Developer sửa bug, nhưng cùng PR cũng exclude package chứa SQL sink khỏi CodeQL config.

**Gợi ý:** Không gọi `FIXED_VERIFIED` cho đến khi quét lại đúng module/query và regression. Review config changes như risk-sensitive, giữ finding open nếu chưa đủ evidence.

### Tình huống Y — ZAP scan của staging build cũ

Release artifact B được quét SAST, nhưng ZAP report thuộc staging image A. Dashboard ghi “release B SAST+DAST passed”.

**Gợi ý:** `PROVENANCE_MISMATCH`. Link source→image digest→deployment→DAST. Quét đúng B trên approved staging hoặc ghi waiver/gap.

### Tình huống Z — Thay cadence 7 thành 90 ngày để giảm chi phí

Một team mở PR sửa scheduler YAML, đổi P0 full scan từ weekly sang quarterly, không có security approval.

**Gợi ý:** Governance violation. Protected policy file/review, owner approval, audit effective date, capacity investigation. Không cho job tự hạ tier/cadence hoặc xóa missed obligations để làm dashboard xanh.

## 24. Checklist vận hành

### 24.1. Asset catalog và risk tiers

- [ ] Có danh mục mọi repository, service, deployment và owner trong scope.
- [ ] Criticality xét business impact, dữ liệu nhạy cảm và blast radius.
- [ ] Exposure được ghi riêng, không đánh đồng với criticality.
- [ ] Change velocity dùng rolling window và loại thay đổi có ý nghĩa.
- [ ] C1–C4, V1–V4 và P0–P3 có định nghĩa, reviewer và rationale.
- [ ] Có override cho auth/tenant/payment/API/public exposure/advisory/incident.
- [ ] Asset thiếu owner/metadata không tự được xếp thấp.
- [ ] Dependency graph/shared services có owner review.
- [ ] Tier/policy changes có approval, effective date và audit trail.

### 24.2. Nghĩa vụ lịch quét

- [ ] Tách event-triggered và periodic scans.
- [ ] Có fast PR, full SAST, authorized staging DAST và regression tùy tier.
- [ ] Có due date, interval, scope và type riêng cho từng obligation.
- [ ] `last_valid_at` chỉ đổi sau valid completed assessment.
- [ ] Run failed/partial/skipped không xóa overdue obligation.
- [ ] Fast PR không làm mới full-scan clock nếu scope không tương đương.
- [ ] Có catch-up sau runner/network/staging outage.
- [ ] Waiver có approval, expiry, controls, recovery action.
- [ ] Feature flag, deployment và config-only changes tạo events khi có impact.
- [ ] SAST rule/query upgrade có test fixtures và rebaseline.

### 24.3. Semgrep và CodeQL

- [ ] Semgrep fast/full rulesets được phân biệt, ghi version/mode.
- [ ] Source SHA/ruleset revision/file coverage được ghi vào result.
- [ ] CodeQL database creation và build/extraction được xác minh.
- [ ] Required Java modules/languages thực được analyze.
- [ ] Query packs và SARIF output đúng version/environment.
- [ ] Empty results không được coi complete nếu query/config/module thiếu.
- [ ] Raw findings tồn tại độc lập với SARIF/PR ingestion outcome.
- [ ] Ruleset/CI config/ignore changes được protected review.
- [ ] Positive/negative security fixtures chạy khi rules/model đổi.
- [ ] Finding không tự `FIXED_VERIFIED` khi scanner scope thay đổi.

### 24.4. ZAP và an toàn DAST

- [ ] DAST chỉ chạy trên targets được chủ sở hữu cho phép và có ROE.
- [ ] ROE có hosts, paths, roles, methods, duration và request budget.
- [ ] Đúng staging image digest, không fallback production khi target fail.
- [ ] Passive/baseline, authenticated/active được phân biệt trong report.
- [ ] Active DAST chỉ chạy trong approved window với ROE riêng.
- [ ] Browser/user fixtures có session/CSRF baseline hợp lệ.
- [ ] Không dùng production credentials/customer data.
- [ ] Exclude destructive/payment/export endpoints nếu ROE cấm.
- [ ] 429/5xx, out-of-scope và unplanned mutations kích hoạt safe stop.
- [ ] Route/method/role/tenant coverage được xác minh bằng handler evidence.
- [ ] DAST scan kết thúc mà không tới app handler không tính complete.

### 24.5. Capacity và reliability

- [ ] Ước lượng runner-minutes, RAM, scanner startup và query cost.
- [ ] ZAP HTTP budget được quản lý độc lập CI compute.
- [ ] Có reserve cho urgent incidents/retries, không max out pool.
- [ ] Queue có priority aging và deadline escalation.
- [ ] Low-tier assets không bị starvation vĩnh viễn.
- [ ] Per-service locks, concurrency limits, idempotent event processing.
- [ ] Stagger/jitter không làm trễ critical due quá SLA.
- [ ] Retry hữu hạn theo nguyên nhân, không retry mãi config lỗi.
- [ ] Cache không tái sử dụng source/database/report khác revision.
- [ ] Runner outage tạo overdue/catch-up, không tạo false PASS.

### 24.6. Evidence, findings và release gate

- [ ] Mỗi assessment có immutable run/attempt ID.
- [ ] Source SHA, build/image digest và deployment được liên kết đúng.
- [ ] Planned và actual source/route/role/query coverage được ghi.
- [ ] Execution success khác validated-complete assessment.
- [ ] Missing/invalid report và skipped job không được chuyển thành zero alerts.
- [ ] Raw candidate khác confirmed/FP/needs investigation.
- [ ] Finding confirmed không bị xóa khi scanner khác lỗi.
- [ ] Quality gate và security gate giữ tất cả reasons độc lập.
- [ ] Fix verification kiểm tra lại code/artifact, positive/negative controls.
- [ ] Risk acceptance khác scanner outage waiver.
- [ ] Waiver có approver, scope, expiry và recovery plan.
- [ ] CI/ruleset/schedule changes không do untrusted PR tự bypass.
- [ ] Reports/HTTP history/SARIF có redaction và restricted access.

### 24.7. Metrics, quản trị và điều chỉnh

- [ ] On-time valid assessment rates tính theo obligations, không retries.
- [ ] Báo KPI riêng cho P0/P1/P2/P3, có overdue count/age.
- [ ] Planned vs valid coverage có mẫu số rõ ràng theo từng chiều.
- [ ] Đo PR p50/p95 latency, full SAST duration, staging DAST load.
- [ ] Phân biệt scanner configuration error, ingestion failure, app flaw.
- [ ] FP rate tính trong mẫu đã review, không hòa trộn unknown.
- [ ] Có time-to-triage và time-to-fix-verified.
- [ ] Alert trend được giải thích bằng rule/scope/asset drift.
- [ ] Waiver expiry và backlog có người sở hữu.
- [ ] Review tiers và policy sau incident/major architecture change.
- [ ] Không gọi scanner success rate là “tỷ lệ ứng dụng an toàn”.

## 25. Tài liệu tham khảo và lưu ý áp dụng theo môi trường

Các nguồn dưới đây giúp kiểm chứng **nguyên tắc bảo mật và tính năng công cụ theo phiên bản**. **Các mốc P0–P3, C1–C4, V1–V4, interval 7/14/30/90 ngày và thresholds trong bài chỉ là ví dụ**, không phải thời hạn được áp đặt bởi NIST, OWASP, CVSS hay EPSS.

1. [OWASP Software Assurance Maturity Model (SAMM)](https://owaspsamm.org/) — quản trị, thiết kế verification program và đo trưởng thành.
2. [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — chuẩn tham chiếu yêu cầu security controls, nhất là authorization.
3. [OWASP Web Security Testing Guide (WSTG)](https://owasp.org/www-project-web-security-testing-guide/) — phép kiểm thử web runtime, sessions, authentication, authorization.
4. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — đọc, xác minh và tìm root cause trong source.
5. [NIST Secure Software Development Framework, SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — thực hành bảo mật vòng đời phát triển và remediation.
6. [NIST Risk Management Framework](https://csrc.nist.gov/projects/risk-management) — cách tiếp cận có hệ thống khi đánh giá/quản trị rủi ro.
7. [FIRST CVSS](https://www.first.org/cvss/) — severity của lỗ hổng; không đồng nhất với asset criticality hoặc scan frequency.
8. [FIRST EPSS](https://www.first.org/epss/) — tín hiệu hỗ trợ ưu tiên lỗ hổng, không phải bảo đảm có khai thác ở một asset cụ thể.
9. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — đầu vào cho event override khi xác minh affected component.
10. [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rulepacks, integrations, modes và các giới hạn version/plan.
11. [CodeQL Documentation](https://codeql.github.com/docs/) — code database, query analysis, query suites, data-flow models.
12. [CodeQL CLI Manual (GitHub Docs)](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — tùy chọn phân tích và output theo version.
13. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — alerts, SARIF upload và PR feedback khi repository/plan phù hợp.
14. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — định dạng trao đổi static analysis.
15. [ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, spiders, scan modes và add-ons.
16. [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — cấu hình plan/jobs theo add-on version.
17. [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged scan behavior và các tùy chọn thay đổi theo bản.
18. [GitHub Actions](https://docs.github.com/en/actions) — event triggers, security token permissions, required checks, concurrency.
19. [GitLab CI/CD](https://docs.gitlab.com/ci/) — pipelines, scheduling, artifacts và rules.
20. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — workflow jobs, agents, archive, failures và retries.

### Khi triển khai cho tổ chức thật

- **Đối chiếu capability:** Semgrep/CodeQL/ZAP version, rule/query/engine modes, supported languages/build modes, ZAP add-ons/browser, host licensing, API upload và CI permission. Không tự mặc định mọi mode tồn tại.
- **Đối chiếu chính sách:** Mức criticality và cadence phải dựa vào threat model, nội quy, hợp đồng, yêu cầu pháp lý và hiệu quả kiểm thử thực tế. Đây không phải tài liệu chứng nhận tuân thủ.
- **Đối chiếu quyền:** DAST active và authenticated tests cần ROE cụ thể; priority P0 không mở rộng phạm vi được quét.
- **Đối chiếu chất lượng:** Mỗi valid assessment cần có expected/observed coverage và source/build/deployment identity; một report không thể thay bằng cron log.
- **Đối chiếu dữ liệu:** JSON/SARIF, ZAP HTTP histories, source snippets và scanner logs có thể mang secrets/PII; phải redact và quản lý ACL/retention.
- **Đối chiếu kết quả:** Query/rule/scope changes có thể tăng hoặc giảm alert count độc lập với security fixes; cần rebaseline và TP/FP verification.

## 26. Ghi nhớ

**Phân chia lịch quét theo mức quan trọng và tốc độ thay đổi là quản trị rủi ro dựa trên bằng chứng, không chỉ cấu hình cron.** Criticality mô tả **tác động khi tài sản bị xâm phạm**, change velocity mô tả **mức biến động**, còn exposure, authentication/authorization changes, advisories, incidents và quá hạn có thể **nâng ưu tiên ngay**. Kết hợp **fast Semgrep ở PR**, **full/deep Semgrep và CodeQL định kỳ hoặc theo sự kiện**, **ZAP passive/authenticated trên staging được phép**, và **active DAST chỉ theo ROE riêng**. Mỗi nghĩa vụ phải có **owner, scope, scanner/query revision, source/build/deployment identity, due date, expected coverage, compute/request budget và outcome**. Chỉ khi assessment **hợp lệ đúng phạm vi** mới cập nhật `last_valid_at`; scanner fail, report rỗng do missing module, ZAP login redirect, SARIF ingestion lỗi hoặc required job skipped **không được chuyển thành security PASS**. Giữ cả **findings thật và coverage gaps**, có queue fairness, overdue catch-up, TP/FP triage, fix verification và waivers có hạn, để quyết định **allow, block hay review** luôn gắn với đúng kết quả, đúng artifact và đúng rủi ro.
