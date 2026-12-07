# Đo lỗi mới, lỗi tái xuất hiện và tuổi của lỗi tồn đọng

## 1. Bài toán: số cảnh báo tăng không đồng nghĩa chất lượng bảo mật giảm

Trong module **DEVSECOPS_SAST_DAST**, nhóm kỹ thuật dùng **Semgrep** để phân tích rule trên mã, **CodeQL** để theo dõi data flow và **OWASP ZAP** để quan sát ứng dụng staging. Sau khi mở rộng scanner, dashboard báo số phát hiện từ 60 lên 140. Ban quản lý kết luận đội phát triển vừa “tạo thêm 80 lỗ hổng”. Thực tế có thể khác:

- Có 30 phát hiện ở thư mục mới được scanner bắt đầu bao phủ.
- Có 20 phát hiện thực ra là cùng 10 root causes được cả Semgrep và CodeQL báo.
- Có 15 cảnh báo thay ID vì di chuyển file hoặc thay đổi fingerprint.
- Có 10 lỗi đã sửa trước đó nhưng xuất hiện lại sau merge.
- Có 5 lỗi thực sự mới trên code vừa đưa vào main.
- Một đợt ZAP không có phiên xác thực hợp lệ khiến các route quan trọng không được kiểm tra; “0 High” trong run ấy không phải bằng chứng chúng đã được sửa.

Mục tiêu của **đo lường hiệu quả** không phải tạo biểu đồ “càng ít alerts càng tốt” mà là trả lời **lỗi nào thật sự mới, lỗi nào quay lại, và rủi ro còn tồn đọng bao lâu**. Để làm được, cần danh tính phát hiện ổn định, lịch sử sự kiện, mốc thời gian và điều kiện scan đủ tin cậy.

Bài thuộc chương **Đo lường hiệu quả**; tiêu đề trực tiếp là **“Đo lỗi mới, lỗi tái xuất hiện và tuổi của lỗi tồn đọng”**. Phạm vi bao gồm SAST/DAST, triage, remediation và đo hiệu quả khi tích hợp kiểm tra vào CI/CD. Tất cả số liệu, ID, repository và SQL bên dưới là **tình huống giả định để học**, chưa truy xuất dữ liệu của tổ chức nào.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **newly observed**, **newly introduced**, **reappeared after fix**, **manually reopened** và **stale record**.
2. Định nghĩa **đơn vị đếm**: raw result, tool alert, finding instance, canonical issue, remediation ticket và root cause.
3. Giữ danh tính lỗi khi code đổi dòng/đổi đường dẫn hoặc nhiều scanner cùng phát hiện.
4. Thiết kế **event log bất biến**, snapshot trạng thái theo ngày và phép đối soát backlog.
5. Tính số lỗi mới, số lỗi tái xuất hiện, current backlog, tuổi từ lần thấy đầu, tuổi của đợt mở hiện tại, time to remediate và tỷ lệ quá hạn.
6. Phân biệt mốc **phát hiện, được giới thiệu vào mã, xác minh, giao xử lý, sửa, đóng và tái xuất hiện**.
7. Tính đúng cho cả Semgrep, CodeQL, ZAP khi có branch/PR, role, môi trường, query profile và scope khác nhau.
8. Không nhận một scan lỗi/partial/thiếu báo cáo làm bằng chứng phát hiện đã biến mất.
9. Tạo dashboard, cảnh báo và quality gate dựa trên số liệu có mẫu số rõ.
10. Đọc bảng dữ liệu tình huống, chạy SQL minh họa trên lab và giải thích các ngoại lệ đo lường.

> **Nguyên tắc cốt lõi:** “Lỗi mới” phải gắn với một **khung thời gian, phạm vi và định nghĩa**. “Lỗi tái xuất hiện” cần một **lần sửa được xác minh trước đó**. “Tuổi tồn đọng” cần **thời điểm bắt đầu, trạng thái tại thời điểm chốt và quy tắc xử lý khi đóng/mở lại**. Thiếu bất kỳ điều kiện nào, con số rất dễ gây hiểu nhầm.

## 2. Đầu tiên hãy chọn thứ đang được đếm

| Đơn vị | Ví dụ | Nên dùng để làm gì? |
|---|---|---|
| **Raw result** | Một kết quả trong SARIF/JSON hoặc một ZAP alert instance. | Theo dõi hoạt động scanner và điều tra. |
| **Tool alert** | Một cảnh báo có ID trên nền tảng Code Scanning/Semgrep. | Theo dõi lifecycle theo công cụ. |
| **Finding instance** | Một biểu hiện của lỗi tại file/route/param/version cụ thể. | Quản lý vị trí kiểm thử và bằng chứng. |
| **Canonical finding** | Một vấn đề bảo mật được hợp nhất theo chính sách. | Backlog, ownership, tuổi lỗi. |
| **Root cause** | Một validation bypass tác động ba endpoint. | Khắc phục nguyên nhân chung, ưu tiên. |
| **Remediation ticket** | Một issue tracker task sửa hai findings. | Dòng công việc kỹ thuật, không phải số lỗ hổng. |
| **Risk acceptance** | Quyết định chấp nhận một finding có giới hạn/TTL. | Quản trị rủi ro, không có nghĩa đã sửa. |

Một finding có thể xuất hiện trong **nhiều** tool alerts; một ticket có thể sửa **nhiều** findings. Vì vậy phải nói “5 canonical findings mới”, không ghi mơ hồ “5 lỗi” nếu số liệu đến từ 12 SARIF results.

### 2.1. Cần định nghĩa hai biểu đồ tách biệt

- **Tool observations:** đo scanner nào thấy gì và khả năng phát hiện/độ ồn.
- **Verified security issues:** đo các vấn đề đã được triage và xác nhận theo policy.

Đây là hai thước đo bổ trợ. Không loại tất cả raw alerts để đẹp dashboard; cũng không cộng thẳng tất cả raw alerts thành số lỗ hổng được xác minh.

## 3. Từ điển trạng thái thống nhất nhưng không xóa nguồn gốc

Hệ thống nội bộ có thể dùng các trạng thái:

```text
OBSERVED_UNTRIAGED
OPEN_CONFIRMED
IN_REMEDIATION
FIX_PENDING_VERIFICATION
FIXED_VERIFIED
FALSE_POSITIVE_REVIEWED
RISK_ACCEPTED
REOPENED_MANUALLY
REAPPEARED_AFTER_FIX
NOT_OBSERVED_SCAN_INCOMPLETE
OUT_OF_SCOPE
```

Các nhãn này là **quy ước minh họa**, không phải enum API chính thức của Semgrep/CodeQL/ZAP/GitHub. Giữ song song **source_tool_status**, **normalized_state** và **transition_reason** để không đánh mất ý nghĩa của công cụ.

### 3.1. Quy tắc phân loại sự kiện

| Sự kiện | Có nhất thiết lỗi mới trong mã? | Có nhất thiết là tái xuất hiện? |
|---|---|---|
| `FIRST_OBSERVED` | **Không**; có thể do scan lần đầu hoặc mở rộng scope. | Không. |
| `NEW_CODE_VERIFIED` | Có bằng chứng lần đầu xuất hiện trong delta mã. | Không, trừ khi là regression cùng root cause. |
| `REAPPEARED_AFTER_VERIFIED_FIX` | Có instance xuất hiện sau trạng thái fixed được kiểm chứng. | **Có**, theo định nghĩa. |
| `REOPENED_BY_REVIEWER` | Không; có thể do đánh giá lại FP/accepted. | **Không mặc định**. |
| `RULE_RECONFIGURED` | Không; thay rule engine có thể tạo alert mới. | Không mặc định. |
| `TOOL_REPORT_MISSING` | Không có dữ liệu mới. | Không. |
| `MOVED_OR_REKEYED` | Không; đổi đường dẫn/fingerprint. | Không mặc định. |
| `RISK_ACCEPTED` | Vấn đề vẫn có thể tồn tại. | Không, đây là thay đổi quyết định. |

## 4. “Mới thấy” khác “mới được đưa vào mã”

- **First observed**: lần đầu scanner nhận ra finding trong **phạm vi đã chọn**.
- **Introduced**: thời điểm thay đổi code hoặc deployment làm vấn đề **bắt đầu tồn tại**.
- **Verified new code issue**: vấn đề đã được xác nhận nằm trong phần mã mới theo baseline được kiểm soát.

Ví dụ scanner chưa quét Java/Kotlin worker suốt sáu tháng. Sau khi kích hoạt CodeQL đầy đủ, phát hiện 50 findings trên worker cũ. Chúng là **newly observed** trong dataset, nhưng không có cơ sở nói 50 lỗ hổng “được giới thiệu tuần này”.

### 4.1. Bảng thuật ngữ khi giao tiếp

| Thuật ngữ dashboard | Cách viết chặt chẽ |
|---|---|
| “New findings” | “Lần đầu quan sát trong default branch, 01–30/11, scope đã kiểm”. |
| “Introduced findings” | “Đã xác minh nằm trong commits mới của khoảng này”. |
| “New alerts” | “Tool alerts mới, chưa deduplicate”. |
| “Reopened” | “Được reviewer mở lại sau khi bị đóng”. |
| “Reappeared” | “Được quan sát lại sau bản sửa đã được xác minh”. |

Đừng ép cùng một thanh biểu đồ dùng một nhãn “new” cho năm nghĩa khác nhau.

## 5. Khóa phạm vi: project, branch, configuration và environment

Một finding trên code **main branch** không tự tương đương finding trên PR chưa merge. Một ZAP alert trên **staging** không phải bằng chứng production bị lỗi tại cùng thời điểm. Đơn vị quan sát nên có ít nhất:

```text
organization / repository / service / component
branch-or-release / commit-or-build-digest
environment / deployment config
tool / engine version / ruleset-or-policy
scan configuration / language / API scope
tested principal / role / tenant / business state (for DAST)
finding identity / lineage / timestamps
```

### 5.1. Không cộng nhầm đa nhánh

- Một lỗi tồn tại trên `main` và ba feature branches **không nhất thiết là bốn canonical issues**.
- Một lỗi chỉ ở PR chưa merge có thể được tính trong **PR prevention**, nhưng không thuộc backlog `main`.
- Findings trên release branch cũ có thể cần một backlog riêng nếu vẫn được vận hành.
- Một project được CodeQL quét bằng hai categories/configurations có thể tạo hai nguồn trạng thái; cần khử trùng lặp và theo dõi scan freshness của từng cấu hình.

Tài liệu GitHub nhấn mạnh alert status trên trang chi tiết thường phản ánh **default branch**, còn branches/configurations khác có thể có trạng thái khác. Không rút ra thống kê đa nhánh từ một field hiển thị đơn lẻ.

## 6. Cố định cửa sổ thời gian và thời điểm chốt

Dùng khoảng **nửa mở**:

\[
W=[t_0,t_1)
\]

Một sự kiện có `event_time ≥ t0` và `event_time < t1` được tính trong kỳ. Ví dụ **01/11/2026 00:00 UTC đến trước 01/12/2026 00:00 UTC** là 30 ngày của tháng 11. Không dùng `BETWEEN` đóng cả hai đầu cho nhiều kỳ liên tiếp vì sự kiện đúng nửa đêm có thể bị đếm hai lần.

### 6.1. Chọn timezone

- Lưu timestamps **UTC có timezone**.
- Dùng timezone hiển thị (ví dụ Asia/Ho_Chi_Minh) chỉ khi xác định báo cáo theo ngày địa phương.
- Không trộn “ngày phát hiện theo UTC” với “ngày fix theo giờ local” rồi tính sai âm/dương.
- Với tuổi ngày, quyết định **elapsed 24-hour days**, **calendar days** hay **business days**; ghi công thức và ví dụ.

### 6.2. Ngày chốt có dữ liệu trễ

Một ZAP scan đêm 30/11 có thể hoàn thành sáng 01/12, nhưng phát hiện thuộc **thời điểm scan** chứ không chỉ thời điểm collector ingest. Cần lưu cả `observed_at`, `ingested_at` và `effective_at` để có thể **restate** số liệu kỳ cũ khi late events đến.

## 7. Mô hình hai thời gian: khi nào xảy ra và khi nào biết

| Trường | Ý nghĩa |
|---|---|
| `event_time` | Thời điểm trạng thái thực sự có hiệu lực theo nguồn. |
| `observed_at` | Khi scanner thấy biểu hiện. |
| `ingested_at` | Khi data warehouse nhận record. |
| `triaged_at` | Khi analyst xác minh quyết định. |
| `introduced_at` | Khi lỗ hổng được đưa vào build/code nếu có bằng chứng. |
| `first_seen_at` | Lần đầu quan sát trong scope tracking. |
| `fixed_verified_at` | Khi bản sửa được xác minh trong build/scan hợp lệ. |
| `last_seen_at` | Lần cuối có bằng chứng vẫn tồn tại. |
| `as_of_at` | Mốc dựng snapshot/report. |

Không dùng `updated_at` của ticket như `first_seen_at`: đổi assignee, severity hoặc comment đều có thể làm updated_at mới hơn mà lỗi vẫn là lỗi cũ.

### 7.1. Khuyến nghị bất biến

Đừng ghi đè `first_seen_at` mỗi lần scan thấy lại; cũng không xóa lịch sử `fixed_verified_at` khi issue reappears. Giữ **event log** và dựng state projection.

## 8. Mô hình vòng đời dưới dạng sự kiện

```mermaid
stateDiagram-v2
    [*] --> Observed: First observed
    Observed --> Open: Triage confirmed
    Observed --> FalsePositive: Verified false positive
    Open --> InProgress: Owner assigned
    InProgress --> PendingVerify: Fix merged
    PendingVerify --> Fixed: Validated scan/test
    Fixed --> Reappeared: Same issue observed again
    Reappeared --> InProgress: Remediation
    FalsePositive --> Open: Reviewer manually reopens
    Open --> Accepted: Time-bound risk acceptance
    Accepted --> Open: Exception expires/revoked
    Reappeared --> Fixed: Fix revalidated
```

**Không coi mọi mũi tên là tự động.** Một finding biến mất do tool không chạy, thay scope hoặc scanner lỗi không được tự nhảy sang `Fixed`.

### 8.1. Event log đơn giản

```yaml
# Schema nội bộ minh họa, không phải API của vendor.
event:
  event_id: "EV-00017"
  finding_id: "CF-1042"
  event_type: "REAPPEARED_AFTER_VERIFIED_FIX"
  from_state: "FIXED_VERIFIED"
  to_state: "OPEN_CONFIRMED"
  event_time_utc: "2026-11-12T09:20:00Z"
  ingested_at_utc: "2026-11-12T09:23:00Z"
  scan_run_id: "codeql-run-123"
  source_tool: "codeql"
  commit: "<full-sha>"
  rule_id: "<stable-rule-id>"
  actor: "trusted-state-reducer"
  evidence_ref: "<restricted-link>"
```

## 9. Thế nào là “đã sửa”?

Với SAST, một scanner chạy đúng commit và source scope, sau khi patch được merge, có thể **không còn phát hiện**. Tuy nhiên “không còn xuất hiện trong report” chưa đủ:

- Scan có **thành công** và đã chạy đủ languages/modules/rules không?
- Fingerprint có đổi do code move hoặc rule upgrade không?
- Alert có bị **dismissed/ignored** chứ không thực sự fix không?
- Code vẫn tồn tại ở release branch hoặc artifact cũ không?
- Regression/negative test có đạt không?
- CodeQL đã extraction đầy đủ và query pack không lỗi chưa?

Với ZAP DAST, cần test **cùng endpoint, role, tenant, fixture/business state** trên build mới và chứng minh hành vi không còn vi phạm. Một request `401` do mất phiên không chứng minh BOLA đã được sửa.

### 9.1. Tách ba mốc remediation

1. `FIX_COMMITTED` — code patch được commit.
2. `FIX_DEPLOYED` — đúng build đã đến môi trường được kiểm thử.
3. `FIX_VERIFIED` — kiểm tra đủ health/coverage xác minh lỗi không còn.

Có thể đo SLA theo mốc khác nhau; phải khai báo. Để đánh giá **rủi ro trên môi trường vận hành**, mốc deployed/verified thường liên quan hơn mốc PR closed.

## 10. “Tái xuất hiện” phải có một lần sửa đủ tin cậy

Trong bài này, một **reappearance** được tính khi:

1. Có canonical finding hoặc root cause đã từng **`FIXED_VERIFIED`**.
2. Một run **hợp lệ và đủ coverage** sau đó phát hiện **cùng vấn đề** trong scope tương đương.
3. Hệ thống correlation/triage chứng minh không chỉ là **đổi fingerprint, đường dẫn, query rule hoặc tool**.
4. Có sự kiện **`REAPPEARED_AFTER_VERIFIED_FIX`** với thời điểm và evidence.

Ví dụ: PR 01/11 sửa lỗi không kiểm tra tenant ownership, integration tests và DAST âm tính đã đạt. Ngày 20/11 refactor bỏ điều kiện kiểm tra, DAST với user B đọc được order A, CodeQL có flow hỗ trợ. Đây là regression thực và có thể tăng **reappearance count**.

**Đếm theo canonical finding hoặc root cause**, không cộng cả hai tool alerts như hai lần tái xuất hiện.

## 11. “Mở lại” do người dùng khác “tái xuất hiện” tự nhiên

Có trường hợp reviewer từng đánh dấu `False Positive` nhưng sau đó phát hiện điều kiện bỏ sót và mở lại cùng alert. **Code không cần đổi**. Đây là:

- `REOPENED_BY_REVIEWER` hoặc `TRIAGE_DECISION_REVERSED`.
- Không được cộng vào **code regression rate** nếu chưa có bản sửa rồi lại lỗi.
- Có thể tăng **review quality metric**, cần phân tích vì sao phân loại cũ sai.

Tài liệu GitHub phân biệt các event audit như **`code_scanning.alert_reappeared`** (đã fixed rồi xuất hiện lại) và **`code_scanning.alert_reopened_by_user`** (alert đã bị dismissed được người dùng mở lại). Hai sự kiện này **không nên được gộp** khi phân tích nguyên nhân.

Nguồn tham khảo: [GitHub audit events](https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise/audit-log-events-for-your-enterprise), [Resolving code scanning alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts).

## 12. Accepted risk, false positive và “không còn mở” không đồng nghĩa

| Quyết định | Code đã an toàn hơn? | Nên tính backlog thế nào? |
|---|---|---|
| `FIXED_VERIFIED` | Có bằng chứng hành vi/vấn đề được sửa. | Đóng khỏi backlog chưa giải quyết. |
| `FALSE_POSITIVE_REVIEWED` | Không chứng minh code đã đổi; có bằng chứng cảnh báo sai. | Tách khỏi verified vulnerability backlog, giữ audit. |
| `RISK_ACCEPTED` | Vấn đề có thể vẫn tồn tại. | **Giữ trong risk inventory**, tách khỏi actionable queue nếu policy quy định. |
| `OUT_OF_SCOPE` | Chưa có kết luận security. | Tách và ghi trách nhiệm/scope. |
| `SCAN_INCOMPLETE` | Không có bằng chứng sửa. | Giữ trạng thái trước hoặc đánh dấu unknown, không auto-close. |
| `DUPLICATE_LINKED` | Có thể đã hợp nhất danh tính. | Không cộng hai canonical issues, giữ mapping. |

Nếu muốn báo “backlog của đội sửa code” và “rủi ro tồn đọng”, phải dùng **hai mẫu số rõ**; nếu loại `RISK_ACCEPTED` khỏi mọi biểu đồ, tỷ lệ backlog giảm mà rủi ro chưa giảm.

## 13. Danh tính finding ổn định quan trọng hơn line number

Ví dụ cùng issue Java đi từ `AuthService.java:81` sang `AuthPolicy.java:148` khi refactor. Nếu dùng khóa:

```text
repository + file_path + line + rule_id
```

thì hệ thống có thể coi issue cũ đã fixed và có một issue mới — tạo **churn giả**. Một khóa tốt hơn kết hợp:

- Stable tool alert ID/partial fingerprint nếu có.
- Rule ID và **ngữ nghĩa source/sink/dataflow**.
- Repository/component và method/function đã chuẩn hóa.
- Code context và lineage qua Git rename/move.
- Security property bị vi phạm, tenant/endpoint/parameter nếu DAST.
- Triaged canonical issue ID và mapping lịch sử.
- Evidence/manual override được audit khi matching chưa chắc chắn.

### 13.1. Cảnh báo ghép nhầm

Không được ghép hai SQL injection ở hai sinks khác nhau thành một vì cùng CWE, hoặc ghép các BOLA ở hai tenant policies khác nhau chỉ vì URL template giống. **Dedupe phải có confidence và khả năng reviewer tách lại**.

## 14. SARIF fingerprints và nguy cơ “alert bỗng tăng”

GitHub code scanning dùng fingerprints để theo dõi kết quả qua nhiều scan. Theo hướng dẫn SARIF, `partialFingerprints` giúp matching khi code đổi dòng, và `ruleId` cùng đường dẫn tương đối cần ổn định. Đổi source root/path hoặc rule ID có thể làm hệ thống đóng một alert và tạo một alert khác cho **cùng vấn đề**.

Nguồn: [GitHub SARIF support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support).

### 14.1. Khi số “new” tăng đột biến

1. Có đổi tool version/engine/ruleset không?
2. Có đổi checkout path, working directory hoặc source root không?
3. `runAutomationDetails.id`/SARIF category có đổi?
4. Có upload từ scanner khác cùng rule ID?
5. Diff code có thực sự giới thiệu vấn đề?
6. Fingerprints bị mất khi chuyển exporter/upload path?
7. Có xử lý file renames/moves và PR branch khác nhau?
8. Default branch có đổi?
9. Scan cũ có thiếu coverage?
10. Cần gắn nhãn **IDENTITY_OR_COVERAGE_CHANGE** trước khi so tháng.

### 14.2. Không tự sửa fingerprint để làm dashboard đẹp

Nếu canonicalization algorithm thay đổi, tạo **lineage mapping có version**, backfill có audit và giữ raw alerts. Không ghi đè dữ liệu gốc chỉ để giảm “new findings”.

## 15. Semgrep: findings mới và các nguồn gây lệch số

Semgrep có thể xuất **JSON/SARIF**, rule ID, path, thông tin vị trí và metadata tùy engine/edition. Khi đo:

- Tách `semgrep scan` local results với findings của `semgrep ci`/platform.
- Ghi version, ruleset và engine; không coi mọi kết quả local là đã được triage.
- Dùng stable identifiers do công cụ cung cấp khi có, không giả định ID luôn bất biến qua version.
- Đếm skip/timeout/ignore, nhất là file critical.
- Phân biệt baseline PR/branch với default branch.
- Tránh cộng rule-matching duplicate ở nhiều config hoặc nhiều runner.
- Nếu local rule đổi ID/nội dung, kiểm tra identity lineage trước khi báo “mới”.

**Semgrep detect thêm** sau khi bật rule mới là một cải thiện coverage. Nó không tự chứng minh developer vừa introduce từng lỗi ấy.

Nguồn tham khảo: [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference), [Semgrep documentation](https://semgrep.dev/docs/).

## 16. CodeQL: một alert trên nhiều branch và nhiều database

CodeQL cần source extraction, query packs và SARIF đúng analysis context. Nếu database Java/Kotlin bị thiếu Kotlin, **không thể kết luận Kotlin alerts đã fixed chỉ vì run không còn kết quả**.

Các điểm theo dõi:

- `database create` thành công và observed source coverage.
- Query execution đã hoàn tất và query pack/version ổn định.
- `--sarif-category`/run category hợp lệ cho multi-language scans.
- Alerts của default branch khác PR/release branch.
- Đối chiếu alert/fingerprint qua refactor.
- GitHub có thể có **stale configurations**: một cấu hình chạy hằng ngày, cấu hình kia không chạy nhiều tuần, làm trạng thái không đồng bộ.
- Reopened by user khác reappeared after fix.

Nguồn: [Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts), [Resolving alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts).

## 17. ZAP DAST: cùng URL chưa chắc là cùng vấn đề

Một ZAP alert có rule/plugin ID, URL, parameter, method, risk, confidence và HTTP evidence. Khi chuẩn hóa:

```text
environment + origin + path template + HTTP method
+ parameter/input location + test principal/role
+ tenant/object fixture + security property + rule ID
```

Không bỏ environment/role khi chúng là yếu tố phân biệt. Ví dụ `GET /orders/{id}` của user A trả dữ liệu của B trên staging là finding BOLA; còn `GET /orders/{id}` của admin theo policy có thể hợp lệ. Một 401 do ZAP **mất phiên** không phải bằng chứng đã sửa finding.

### 17.1. Điều kiện DAST “fixed” hợp lệ

- Target đúng build đã deploy.
- Authentication session còn hợp lệ và principal đúng.
- Request đã tới intended backend.
- Positive/negative controls đạt theo policy.
- Rule/test case phù hợp, side effects được kiểm soát.
- Không chỉ dựa trên việc một ZAP alert không xuất hiện.

DAST có **coverage gaps** theo endpoints/roles/states, thường khó “soát toàn bộ” như danh sách source files. Ghi missing cells và giải thích trước khi tính fixed/reappearance.

Nguồn: [ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/), [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/).

## 18. Không có scan hợp lệ: không được tạo sự kiện “fixed”

```mermaid
flowchart TD
    A["Previous finding OPEN"] --> B["Run N detects no result"]
    B --> C{"Run N healthy & required scope covered?"}
    C -- "Không" --> D["KEEP_LAST_VERIFIED_STATE + COVERAGE_UNKNOWN"]
    C -- "Có" --> E{"Matched identity and regression controls?"}
    E -- "Không" --> F["REVIEW_IDENTITY_OR_SCOPE"]
    E -- "Có" --> G["Candidate fixed"]
    G --> H{"Required fix verification passed?"}
    H -- "Không" --> I["FIX_PENDING_VERIFICATION"]
    H -- "Có" --> J["FIXED_VERIFIED"]
```

Giữ thêm `last_valid_scan_at` của scope. Nếu một repository không được quét hai tháng, **tuổi backlog vẫn tăng**, nhưng dashboard phải ghi rõ mức **staleness**; không tự tạo trạng thái “fixed” từ việc không thấy alert mới.

## 19. Nguồn dữ liệu cần thu thập, ưu tiên tính bất biến

| Nguồn | Ví dụ dữ liệu | Vai trò |
|---|---|---|
| Scanner raw outputs | SARIF, JSON, ZAP report và scan-run metadata. | Evidence gốc. |
| Scanning platform API | Alert ID, status, first/last seen, rule, branch. | Alert lifecycle. |
| Git/CI | Commit SHA, merge time, branch, job run status. | Mapping introduced/revision. |
| Deployment | Release/build digest, deployed_at, environment. | Thời gian rủi ro runtime. |
| Issue tracker | Assignee, triage, due date, fixed proof. | Owner và workflow. |
| Risk register | Accepted risk scope, approver, TTL. | Không biến acceptance thành fix. |
| Audit log | Reopened/reappeared/fingerprint changes. | Sự kiện chuyển trạng thái. |
| Coverage inventory | Required source files, APIs/roles/fixtures. | Chứng minh scan completeness. |

### 19.1. Không nhập toàn bộ vào một cột “status”

Một record cần giữ **source status** và **normalized status** với mapping version; nếu vendor đổi enum/semantics, không viết lại lịch sử theo nghĩa mới mà không kiểm chứng.

## 20. Mô hình dữ liệu đề xuất

Một hệ thống đơn giản có bốn bảng logic:

```sql
-- PostgreSQL minh họa, chỉ là lược đồ học tập.
CREATE TABLE canonical_findings (
    finding_id        text PRIMARY KEY,
    repository        text NOT NULL,
    component         text NOT NULL,
    scope_id          text NOT NULL,
    severity          text NOT NULL,
    first_seen_at     timestamptz NOT NULL,
    introduced_at     timestamptz NULL,
    owner_team        text NULL,
    risk_due_at       timestamptz NULL
);

CREATE TABLE finding_events (
    event_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    finding_id        text NOT NULL REFERENCES canonical_findings(finding_id),
    event_type        text NOT NULL,
    from_state        text NULL,
    to_state          text NOT NULL,
    event_time        timestamptz NOT NULL,
    ingested_at       timestamptz NOT NULL,
    scan_run_id       text NULL,
    evidence_ref      text NULL,
    UNIQUE(finding_id, event_type, event_time, scan_run_id)
);

CREATE TABLE scanner_runs (
    scan_run_id       text PRIMARY KEY,
    scope_id          text NOT NULL,
    commit_sha        text NOT NULL,
    scanner_name      text NOT NULL,
    scan_finished_at  timestamptz NULL,
    health_state      text NOT NULL,
    coverage_state    text NOT NULL,
    report_state      text NOT NULL
);

CREATE TABLE observation_links (
    tool_alert_key    text NOT NULL,
    scanner_name      text NOT NULL,
    finding_id        text NOT NULL REFERENCES canonical_findings(finding_id),
    scan_run_id       text NOT NULL REFERENCES scanner_runs(scan_run_id),
    match_confidence  text NOT NULL,
    PRIMARY KEY(tool_alert_key, scanner_name, scan_run_id)
);
```

Không chạy SQL này trên database production. Bảng production cần thêm tenant isolation, authorization, event idempotency theo source, versioned identity matching và consistency constraints.

### 20.1. Vì sao có `observation_links`?

Một canonical finding có thể liên kết với hai CodeQL alerts, một Semgrep alert và một test ZAP. Khi tính **số lỗi mới theo root cause**, đếm `finding_id`; khi tính **số alerts theo công cụ**, đếm `tool_alert_key` trong đúng scan/scope.

## 21. Event sourcing và snapshot mỗi ngày

**Event log** ghi từng chuyển trạng thái, không xóa lịch sử. **Snapshot** tại 00:00 UTC một ngày được dựng từ event mới nhất **trước** thời điểm chốt:

```text
2026-11-01T00:00Z  state: OPEN
2026-11-10T10:00Z  state: FIXED_VERIFIED
2026-11-25T09:00Z  state: REAPPEARED_AFTER_FIX -> OPEN
2026-11-27T17:00Z  state: FIXED_VERIFIED
2026-12-01T00:00Z  snapshot: FIXED
```

Một snapshot cuối kỳ chỉ thấy **FIXED**, nhưng lịch sử có **một regression ở giữa**. Vì vậy metric **reappearance events** phải lấy event log, không suy từ so sánh hai ảnh chụp cuối kỳ.

### 21.1. Idempotency

Một webhook có thể được gửi lại hoặc API trả cùng event nhiều lần. Cần unique event key hoặc source event ID. Nếu không, một `REAPPEARED` bị replay ba lần tạo ba regressions giả.

## 22. Công thức số lỗi lần đầu quan sát

Với canonical finding `f` và scope `S`:

\[
NewObserved(W,S)=
|\{f:\ first\_seen(f,S)\in W\}|
\]

**Điều kiện:** một finding không được đếm lại khi rule chạy lần thứ hai cùng kỳ. Cần tách `NEW_OBSERVED` thành:

- **New code verified** — có introduced commit/diff evidence.
- **Newly discovered legacy** — scanner mới bật/scope mở rộng.
- **Unknown introduction** — chưa có bằng chứng thời điểm bắt đầu.
- **Identity churn suspected** — fingerprint/ID thay đổi.

### 22.1. Ba số cần báo cạnh nhau

```text
Newly observed findings: 24
  Verified introduced in new code: 7
  Legacy newly covered: 12
  Introduced time unknown: 5
```

Ví dụ các nhóm không giao nhau và tổng 7+12+5=24; trong dữ liệu thật nếu chưa triage thì cần nhóm `unclassified` thay vì đoán.

## 23. Công thức lỗi tái xuất hiện

Hai cách đếm có ý nghĩa khác nhau:

\[
ReappearanceEvents(W)=
\#\{e: type(e)=REAPPEARED\_AFTER\_VERIFIED\_FIX,\ time(e)\in W\}
\]

\[
DistinctReappeared(W)=
|\{finding\_id(e):e\in ReappearanceEvents(W)\}|
\]

Ví dụ finding A reappears hai lần trong tháng, B một lần:

- **Reappearance events = 3**.
- **Distinct findings reappeared = 2**.

Để đo **tỷ lệ tái xuất hiện**, mẫu số nên là **cohort đã fixed và có đủ follow-up scan**, không phải số findings mới cùng tháng:

\[
RecurrenceRate_{H}=
\frac{\text{Số findings trong fixed cohort tái xuất hiện trong }H}
{\text{Số findings fixed có đủ cửa sổ theo dõi }H}
\]

Ví dụ 20 findings được sửa ở cohort tháng 10, tất cả đủ 30 ngày follow-up scan hợp lệ; ba findings quay lại trong 30 ngày:

\[
RecurrenceRate_{30d}=3/20=15\%.
\]

**Không so tỷ lệ 30 ngày của tháng vừa qua với cohort tháng trước** khi nhiều findings chưa đủ 30 ngày follow-up — sẽ tạo bias.

## 24. Tỷ lệ reopen do review phải đo riêng

\[
ManualReopenRate=
\frac{\text{Số dismissed/closed findings được mở lại bởi reviewer trong cửa sổ}}
{\text{Số dismissed/closed findings đủ điều kiện theo dõi}}
\]

Metric này phản ánh **quy trình triage**, không trực tiếp đo code regression. Nên phân lớp:

- Reopen do false-positive decision sai.
- Reopen do risk exception hết hạn.
- Reopen vì đổi policy.
- Reopen vì review thêm bằng chứng nhưng code không đổi.
- Reopen do tool/platform migration.

Không cộng các số trên vào `ReappearanceEvents` nếu không có **FIXED_VERIFIED → observed again**.

## 25. Tuổi lỗi tồn đọng từ lần quan sát đầu

Với snapshot tại `T` và finding còn trong **risk inventory**:

\[
Age_{first}(f,T)=
\frac{T-first\_seen\_at(f)}{24\text{ giờ}}
\]

Đơn vị là **ngày đã trôi qua**, có thể có phần thập phân. Với dashboard kiểu ngày nguyên, chọn `floor` hoặc mốc ngày UTC, nêu rõ. Nếu sử dụng calendar-day difference, kết quả có thể khác khi first_seen và T nằm giữa ngày.

### 25.1. Tuổi không được đặt lại khi đổi assignee

Một finding được chuyển team A → B sau 40 ngày vẫn là finding đã được biết 40 ngày. Không dùng ngày phân công lại làm `first_seen_at`. Có thể có metric **time in current owner team** riêng nhưng không đánh tráo tuổi rủi ro.

## 26. Tuổi của đợt mở hiện tại khác tuổi lịch sử

Nếu finding xuất hiện 01/10, fix 10/10 rồi tái xuất hiện 12/11:

- **Age since first observed** tại 01/12: 61 ngày.
- **Current open episode age** từ 12/11 đến 01/12: 19 ngày.
- **Number of reappearance events**: 1.
- **Cumulative open exposure time**: cần cộng các khoảng issue thật sự mở, theo dữ liệu state transitions.

Cả hai tuổi đều có ích:

| Metric | Phục vụ quyết định |
|---|---|
| `age_since_first_seen` | Phát hiện nợ bảo mật kéo dài và vòng đời nhiều lần tái phát. |
| `age_current_open_episode` | Đo thời gian xử lý kể từ lần mở lại gần nhất. |
| `cumulative_unresolved_days` | Đo tổng các giai đoạn chưa khắc phục, không tính thời gian đã fixed. |
| `time_since_last_valid_scan` | Độ cũ của bằng chứng, **không phải tuổi finding**. |

**Không reset `first_seen_at` để giảm backlog age**, cũng không dùng age từ first seen như tuổi SLA current episode nếu policy định nghĩa khác.

## 27. MTTR/MTTF không thể thay thế backlog age

Một số chỉ số liên quan:

- **Time to triage (TTT):** `triaged_at - first_seen_at` theo thống nhất.
- **Time to first fix (TTFF):** `first FIXED_VERIFIED - first_seen_at`.
- **Time to remediate (TTR):** từ mốc quy định (được phát hiện/xác minh/assigned) đến **verified fixed**.
- **Current unresolved age:** `as_of - first_seen_at` cho các findings còn tồn.
- **Time in accepted risk:** thời gian nằm trong trạng thái đã chấp nhận rủi ro.
- **Regression time:** `reappeared_at - previous_fixed_verified_at`.

**Mean TTR chỉ tính những finding đã đóng** có thể đẹp lên nếu đội xử lý việc dễ và để các vấn đề khó mở lâu — đây là **survivorship bias**. Cần báo median/P90 tuổi backlog **cùng** mean/median verified remediation time.

### 27.1. Không dùng chữ “MTTR” khi không giải thích bắt đầu/kết thúc

Một team đo từ khi ticket được assigned, team khác từ lúc scanner first seen, team thứ ba từ lúc fix merged. Con số không so trực tiếp được.

## 28. Backlog tại thời điểm chốt

Định nghĩa:

\[
Backlog(T,S)=|\{f\in S:state(f,T)\in U\}|
\]

trong đó `U` là tập trạng thái **chưa được sửa và chưa được loại khỏi risk inventory theo policy**. Ví dụ:

```text
U = OPEN_CONFIRMED,
    IN_REMEDIATION,
    FIX_PENDING_VERIFICATION,
    REAPPEARED_AFTER_FIX,
    RISK_ACCEPTED
```

Nếu muốn **actionable remediation queue**, có thể loại `RISK_ACCEPTED` ra khỏi queue nhưng **vẫn báo accepted-risk outstanding riêng**. Không coi accepted risk = fixed.

### 28.1. Hai backlog có thể cùng tồn tại

```text
Unresolved risk inventory: 60 findings
  Active remediation: 43
  Risk accepted with approval: 12
  Awaiting verification: 5

Verified fix backlog cleared: 0 in those 60
```

Các số ví dụ minh họa rằng 60 findings chưa được giải quyết bằng code, dù pipeline issue tracker có thể chỉ hiển thị 43 tasks đang hoạt động.

## 29. Ví dụ dữ liệu xuyên suốt: kỳ tháng 11/2026

Chọn scope **Orders main branch**, project/language/scan policy đã giữ ổn định; thời điểm chốt **01/12/2026 00:00 UTC**. Mỗi dòng là một **canonical finding** khác nhau; G chỉ nằm trên PR nên không thuộc main.

| ID | First observed | Sự kiện trong / trước tháng 11 | Trạng thái 01/12 |
|---|---|---|---|
| **A** | 01/10 | Đã mở từ tháng 10, chưa fix. | OPEN |
| **B** | 03/11 | Lần đầu thấy, chưa fix. | OPEN |
| **C** | 04/11 | Lần đầu thấy; fix xác minh 08/11. | FIXED |
| **D** | 15/10 | Fix trước tháng 11; **reappeared 12/11**. | OPEN |
| **E** | 20/10 | Dismissed trước tháng 11; reviewer **reopened 20/11**. | OPEN |
| **F** | 06/11 | Mới; fix 10/11; **reappeared 25/11**; fix lại 27/11. | FIXED |
| **G** | 14/11 | Lần đầu trên PR chưa merge. | PR-ONLY |
| **H** | 18/11 | Scanner mở rộng scope, phát hiện mã cũ; tuổi introduction **không rõ**. | OPEN |
| **I** | 19/11 | Mới; **risk accepted 21/11**, không sửa. | ACCEPTED |
| **K** | 07/11 | Mới; chưa fix. | OPEN |
| **L** | 29/11 | Mới; chưa fix. | OPEN |

Từ bảng này, theo phạm vi **main**:

- **Newly observed canonical findings:** B, C, F, H, I, K, L = **7**.
- **Newly introduced verified:** chưa được cung cấp đủ bằng chứng trong bảng; **không tự ghi 7**.
- **Reappearance events:** D ngày 12/11 và F ngày 25/11 = **2**.
- **Manual reopen events:** E ngày 20/11 = **1**.
- **Verified fix events:** C một lần, F hai lần = **3**; **2 distinct findings** được fix.
- **Unresolved risk backlog tại 01/12:** A, B, D, E, H, I, K, L = **8**.
- **PR-only G:** không cộng vào main backlog.

### 29.1. Vì sao không tính D như lỗi “mới”?

D được biết từ tháng 10 và đã fixed. Khi trở lại tháng 11, nó là **reappearance**, không phải lần đầu quan sát. F vừa mới trong kỳ vừa quay lại trong kỳ nên có thể thuộc **hai chỉ số khác nhau**: new observed và reappearance event. Đây không phải double counting nếu người đọc hiểu mỗi metric đo sự kiện khác.

## 30. Tính tuổi backlog từ bảng trên

Để đơn giản, các ngày đều được xem là **00:00 UTC**, tính số ngày elapsed đến 01/12/2026:

| ID | First observed | Age since first seen (ngày) | Current open episode (ngày) |
|---|---|---:|---:|
| A | 01/10 | 61 | 61 |
| B | 03/11 | 28 | 28 |
| D | 15/10 | 47 | 19 (từ 12/11) |
| E | 20/10 | 42 | 11 (mở lại 20/11) |
| H | 18/11 | 13 | 13 |
| I | 19/11 | 12 | 12 |
| K | 07/11 | 24 | 24 |
| L | 29/11 | 2 | 2 |

Các tuổi theo **first seen** sắp tăng dần:

```text
2, 12, 13, 24, 28, 42, 47, 61
```

- **Backlog count:** 8.
- **Median tuổi first seen:** `(24 + 28) / 2 = 26 ngày`.
- **Số quá 30 ngày:** A, D, E = **3/8 = 37,5%**.
- **P90 nearest-rank:** hạng `ceil(0.90 × 8) = 8` → **61 ngày**.
- **Median current open episode age:** sắp `2, 11, 12, 13, 19, 24, 28, 61` → `(13 + 19) / 2 = 16 ngày`.

**Chú ý:** percentile theo `nearest-rank` khác `percentile_cont` (nội suy) trong SQL/BI. Đừng so P90 từ hai phương pháp mà không ghi cách tính.

### 30.1. Tuổi H có giới hạn dữ liệu

H mới được phát hiện do mở rộng scanner nhưng **mã có thể đã tồn tại lâu hơn 13 ngày**. Vì vậy “age since first observed = 13” là đúng, nhưng “lỗ hổng tồn tại đúng 13 ngày” là **không có cơ sở**. Đánh dấu `introduced_at = unknown`.

## 31. Phương trình cân bằng backlog

Trong một scope ổn định, dùng sự kiện đúng lifecycle:

\[
B_{end}=B_{start}+N+R+M-F-X
\]

Trong đó:

- `N`: first-observed findings đi vào unresolved backlog.
- `R`: reappearance events làm finding trở lại backlog sau fixed.
- `M`: manual reopen events làm finding trở lại backlog từ trạng thái loại trừ.
- `F`: verified fix transitions đưa finding khỏi unresolved backlog.
- `X`: các transition ra khỏi backlog **được policy định nghĩa rõ** (ví dụ confirmed false positive), không phải tự “ẩn” vì accepted.

**Ví dụ bảng tháng 11:** Đầu kỳ chỉ A đang unresolved = **1**. Trong kỳ N = 7, R = 2, M = 1, F = 3, X = 0:

\[
1+7+2+1-3-0=8.
\]

Tổng này khớp 8 outstanding cuối kỳ. **I được accepted nhưng vẫn thuộc unresolved risk inventory**, nên không trừ khỏi backlog này.

### 31.1. Khi phương trình không khớp

Hãy điều tra:

1. Scope thay đổi, project/branch bị thêm hoặc bỏ.
2. Event bị ingest hai lần hoặc đến trễ.
3. ID churn, merge/split canonical findings.
4. Có transitions không thuộc taxonomy, như `OUT_OF_SCOPE`.
5. Một event cố định issue không thuộc backlog đầu kỳ.
6. Accepted risk bị loại khỏi mẫu số nhưng chưa ghi `X`.
7. Snapshot lấy theo UTC khác kỳ event.
8. Scan không hợp lệ đã tự close issue.

Không sửa bằng cách “thêm dòng điều chỉnh” không có nguyên nhân/audit.

## 32. SQL đếm first-observed theo cửa sổ thời gian

Trên PostgreSQL, với giả định `first_seen_at` ghi lần đầu trong tracking scope:

```sql
-- Tháng 11 UTC, scope Orders main đã chuẩn hóa.
SELECT COUNT(*) AS newly_observed_findings
FROM canonical_findings
WHERE scope_id = 'orders-main'
  AND first_seen_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_seen_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
```

**Hạn chế:** query này đo `newly_observed`, không đo “introduced by new code”. Dữ liệu must exclude PR-only scopes, duplicate canonical IDs và legacy imports theo cách báo cáo đã định nghĩa.

### 32.1. Phân lớp new observations

```sql
-- Giả định hệ thống bổ sung cột introduction_class sau triage.
SELECT introduction_class, COUNT(*) AS findings
FROM canonical_findings
WHERE scope_id = 'orders-main'
  AND first_seen_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND first_seen_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY introduction_class;
```

Cột `introduction_class` **không có trong schema tối thiểu mục 20**; đây là phần mở rộng mô hình gợi ý, cần khai báo/triage trước khi chạy. Giá trị ví dụ `NEW_CODE_VERIFIED`, `LEGACY_NEWLY_COVERED`, `UNKNOWN`.

## 33. SQL đếm reappearance khác manual reopen

```sql
-- Event-based: cùng finding có thể có nhiều reappearances.
SELECT
  COUNT(*) FILTER (
    WHERE event_type = 'REAPPEARED_AFTER_VERIFIED_FIX'
  ) AS reappearance_events,
  COUNT(DISTINCT finding_id) FILTER (
    WHERE event_type = 'REAPPEARED_AFTER_VERIFIED_FIX'
  ) AS distinct_reappeared_findings,
  COUNT(*) FILTER (
    WHERE event_type = 'REOPENED_BY_REVIEWER'
  ) AS manual_reopen_events
FROM finding_events
WHERE event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
```

**Trong production phải join theo scope `orders-main`** (hoặc áp Row-Level Security) vì event table ví dụ chưa có `scope_id`. Truy vấn ở trên chỉ minh họa cách tách event types; nếu kho có nhiều scope sẽ trả số tổng toàn kho. Bản scope-correct:

```sql
SELECT e.event_type,
       COUNT(*) AS events,
       COUNT(DISTINCT e.finding_id) AS distinct_findings
FROM finding_events e
JOIN canonical_findings f ON f.finding_id = e.finding_id
WHERE f.scope_id = 'orders-main'
  AND e.event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND e.event_time <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND e.event_type IN (
      'REAPPEARED_AFTER_VERIFIED_FIX',
      'REOPENED_BY_REVIEWER'
  )
GROUP BY e.event_type
ORDER BY e.event_type;
```

**Đừng ghép `reopened_by_user` vào `reappeared`** chỉ vì tên na ná.

## 34. SQL dựng backlog as-of với trạng thái cuối cùng

```sql
WITH latest AS (
    SELECT DISTINCT ON (f.finding_id)
        f.finding_id,
        f.first_seen_at,
        e.to_state,
        e.event_time,
        f.severity
    FROM canonical_findings f
    JOIN finding_events e ON e.finding_id = f.finding_id
    WHERE f.scope_id = 'orders-main'
      AND e.event_time < TIMESTAMPTZ '2026-12-01 00:00:00+00'
    ORDER BY f.finding_id, e.event_time DESC, e.event_id DESC
)
SELECT COUNT(*) AS unresolved_risk_backlog
FROM latest
WHERE to_state IN (
    'OPEN_CONFIRMED',
    'IN_REMEDIATION',
    'FIX_PENDING_VERIFICATION',
    'REAPPEARED_AFTER_FIX',
    'RISK_ACCEPTED'
);
```

### 34.1. Cẩn thận “latest event”

Để query trên đúng:

- Mỗi canonical finding cần có **ít nhất một initial state event**.
- `to_state` của event phải là một state, không phải chỉ event reason.
- Event ingestion phải được de-duplicate và có thứ tự ổn định.
- Nếu sự kiện được backdate, cần định nghĩa effective ordering và khả năng restatement.
- `RISK_ACCEPTED` được tính outstanding theo risk inventory policy.
- Event merger/split hoặc out-of-scope phải có projection logic bổ sung.

Không gọi đây là engine sản xuất hoàn chỉnh; nó là ví dụ SQL giảng giải snapshot.

## 35. SQL tính backlog age và tỷ lệ quá hạn

```sql
WITH latest AS (
    SELECT DISTINCT ON (f.finding_id)
        f.finding_id,
        f.severity,
        f.first_seen_at,
        f.risk_due_at,
        e.to_state
    FROM canonical_findings f
    JOIN finding_events e ON e.finding_id = f.finding_id
    WHERE f.scope_id = 'orders-main'
      AND e.event_time < TIMESTAMPTZ '2026-12-01 00:00:00+00'
    ORDER BY f.finding_id, e.event_time DESC, e.event_id DESC
),
open_risks AS (
    SELECT *,
       EXTRACT(EPOCH FROM (
         TIMESTAMPTZ '2026-12-01 00:00:00+00' - first_seen_at
       )) / 86400.0 AS age_days
    FROM latest
    WHERE to_state IN (
      'OPEN_CONFIRMED','IN_REMEDIATION',
      'FIX_PENDING_VERIFICATION','REAPPEARED_AFTER_FIX',
      'RISK_ACCEPTED'
    )
)
SELECT
   COUNT(*) AS outstanding,
   ROUND(AVG(age_days)::numeric, 2) AS mean_age_days,
   ROUND((
       percentile_cont(0.5) WITHIN GROUP (ORDER BY age_days)
   )::numeric, 2) AS median_age_days,
   COUNT(*) FILTER (WHERE age_days > 30) AS older_than_30,
   COUNT(*) FILTER (
       WHERE risk_due_at IS NOT NULL
         AND risk_due_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
   ) AS overdue_by_policy
FROM open_risks;
```

**Không nhầm số quá 30 ngày với số quá hạn SLA**: SLA thực có thể 7, 30 hoặc 90 ngày tùy severity, exposure, policy và exception. Query này tính **elapsed age since first_seen**, chưa tính **current-open episode age**.

## 36. Tính tuổi episode khi finding đã mở lại

Cần lấy thời điểm **transition vào trạng thái mở hiện tại**, không chỉ first_seen. Một thiết kế rõ:

```text
For each canonical finding:
  events = state transitions ordered by effective time, then event id
  current_state = state at as_of
  if current_state is unresolved:
      episode_started_at = timestamp of latest transition
          from a resolved/excluded state into an unresolved state
          OR first observation if never resolved
      age_current_episode = as_of - episode_started_at
  else:
      exclude from current-open aging
```

### 36.1. Những case phải xử lý

- `OPEN → IN_REMEDIATION` **không reset** episode.
- `OPEN → ACCEPTED_RISK` nếu accepted vẫn unresolved **không reset** episode.
- `FIXED → REAPPEARED` **reset episode**, không reset first_seen.
- `FALSE_POSITIVE → REOPENED_BY_REVIEWER` là episode mới.
- `OPEN → TRIAGED` thay assignee **không reset** episode.
- `OUT_OF_SCOPE → re-enter scope` có thể cần episode riêng/ghi nguyên nhân.
- Nếu không có transition vào unresolved trong event log, mark `EPISODE_START_UNKNOWN`.

## 37. Tuổi theo nhóm và percentile hữu ích hơn tuổi trung bình

Một dashboard nên phân phối tuổi:

| Bucket age | Số ví dụ | Ý nghĩa |
|---|---:|---|
| 0–7 ngày | 10 | Newly triaged. |
| 8–30 ngày | 18 | Work in progress. |
| 31–60 ngày | 12 | Cần xem SLA/owner. |
| 61–90 ngày | 6 | Nguy cơ overdue kéo dài. |
| Hơn 90 ngày | 4 | Cần escalation/risk review. |

Tổng backlog = 50 nếu đây là các bucket rời nhau và bao phủ đủ. Nên dùng khoảng bằng phép so sánh cụ thể như `[0,8)`, `[8,31)` để tránh ngày biên bị tính hai lần.

### 37.1. P50, P90, Max và “oldest five”

- **Median/P50:** tuổi điển hình, ít bị tác động bởi một outlier.
- **P90:** nhấn mạnh đuôi backlog đã già.
- **Max:** phát hiện issue tồn đọng lâu nhất, dễ bị outlier.
- **Top five oldest:** những finding cụ thể cần owner xử lý.
- **Count overdue:** gắn với SLA/risk policy, không chỉ tuổi.
- **Share overdue:** số overdue / outstanding theo scope đúng.

Không dùng mean age đơn độc để kết luận cải thiện: backlog có thể giảm mean vì **đổ thêm nhiều lỗi mới**, trong khi những lỗi Critical cũ vẫn chưa sửa.

## 38. Mức độ nghiêm trọng, phơi nhiễm và hạn xử lý

Không nên đặt một SLA chung dựa chỉ trên `High/Medium/Low` của các scanner khác nhau. Cần chuẩn hóa risk với:

- Vulnerability class, exploitability và business impact.
- API exposure (public/private), authentication/authorization boundary.
- Data sensitivity/tenant isolation.
- Evidence confidence và verified impact.
- Compensating controls (WAF/egress policy) và residual risk.
- Asset criticality và deployment reachability.
- Severity source/tool version và reviewer overrides.
- Risk acceptance/exception, due date và approval.

### 38.1. SLA minh họa, không phải chuẩn chung

```yaml
# Internal policy giả định; KHÔNG phải quy tắc của CVSS/OWASP.
risk_sla:
  critical_exposed:
    due_days: 7
  high_exposed:
    due_days: 14
  medium:
    due_days: 45
  low:
    due_days: 90
  pause_on:
    - "none_by_default"
  exception_requires:
    - "owner"
    - "approver"
    - "scope"
    - "expiry"
```

Dù đội có đặt `pause_on: none` theo policy, cần cân nhắc cách tính khi scanner offline hoặc app không deploy. **SLA clock không được tự dừng vì scanner ngừng chạy**.

## 39. Rate “fix nhanh” có thể che backlog cũ

Một đội xử lý 50 issue Low trong 1 tuần nhưng để 5 Critical từ quý trước. Nếu chỉ báo **50 fixes/week**, dashboard rất đẹp. Một cách tốt hơn là phân nhóm:

| Metric | Chống hiểu nhầm gì? |
|---|---|
| Verified fixes theo severity/exposure | Không dùng Low fixes che Critical backlog. |
| Age/P90 theo severity | Đo đuôi nợ rủi ro cao. |
| New introduced on PR | Đo prevention. |
| Reappearance rate theo cohort | Đo regression và chất lượng bản sửa. |
| False-positive/reopen rate | Đo triage quality. |
| Time since last valid scan | Đo độ tin cậy của quan sát. |
| Coverage critical modules/roles | Bảo đảm “ít findings” không do bỏ scan. |
| Accepted-risk overdue | Giám sát exceptions chưa được giải quyết. |

## 40. Cohort analysis: không so sánh sai mẫu số

Cohort là tập finding bắt đầu cùng mốc, ví dụ:

- Cohort `first_seen_week`: tất cả findings lần đầu quan sát tuần 45.
- Cohort `fixed_verified_week`: tất cả findings được sửa xác minh tuần 45.
- Cohort `new_code_PR`: findings trong PR được triage.
- Cohort `DAST_endpoint_group`: findings trên nhóm routes với coverage tương đương.

Ví dụ theo dõi **fixed cohort**:

```text
Cohort A: 20 issues verified fixed in Oct
Follow-up: all 20 had healthy scans for >=30d
Reappeared within 30d: 3
30-day recurrence: 15%

Cohort B: 20 issues fixed last week
Follow-up: only 8 have complete 30d observation
Do NOT report 0/20 as 0% recurrence at 30d.
```

Có thể báo **provisional rate 0/8** chỉ với nhãn **đủ observation time và censoring**, không so trực tiếp với cohort A nếu follow-up khác nhau.

## 41. Right censoring: lỗi chưa fix và lỗi mới sửa phải được xử lý đúng

Trong phân tích thời gian:

- **Unresolved findings** không có thời gian remediation hoàn tất → **right-censored** tại snapshot, không gán thời gian = 0.
- Một finding fixed gần cuối kỳ chưa có 30 ngày để tái xuất hiện → recurrence follow-up **chưa đủ**, không gán “never recurred”.
- Scan bị thiếu hoặc scope thu hẹp → không còn khả năng quan sát đầy đủ; có thể **censor** khi mất coverage.
- Một issue được accepted risk có trạng thái đặc biệt, không tương đương fixed.

Các phương pháp như survival analysis/Kaplan–Meier có thể xử lý censoring khi có dữ liệu đủ và assumption phù hợp; không cần dùng công thức nâng cao để bắt đầu, nhưng phải **ghi số lượng bị kiểm duyệt**.

### 41.1. Một metric rất dễ sai

```text
Bad:
  MTTR = average closure time of everything closed last month

Better:
  Verified fix time for completed episodes, median/P90
  PLUS current unresolved age and count of censored observations
  PLUS fixed cohort recurrence under equal follow-up windows
```

## 42. Xử lý scan coverage thay đổi khi so trend

Một biến động chỉ đáng tin nếu scan configuration so sánh được:

| Thay đổi | Rủi ro với metric |
|---|---|
| Bật Semgrep ruleset mới | New observations tăng vì detection surface. |
| CodeQL thêm Kotlin build-mode manual | Legacy Kotlin findings lần đầu xuất hiện. |
| ZAP thêm authenticated roles | BOLA alerts tăng do coverage tốt hơn. |
| Giảm scan scope trong CI | Findings giảm giả, fixed giả. |
| SARIF fingerprint/version đổi | “New + fixed” churn không phản ánh code. |
| Scan main mới chạy nightly thay vì daily | First seen/trends bị trễ. |
| Dashboard đổi cửa sổ UTC/local | Sự kiện chuyển giữa hai ngày. |
| Tool đổi severity mapping | Critical count thay do taxonomy. |
| Accepted risk bị ẩn khỏi backlog | Backlog “giảm” nhưng exposure chưa đổi. |

### 42.1. Trước–sau cần cùng mẫu số

Để kết luận “lỗi mới giảm 30%”:

1. Cùng repositories và branches?
2. Cùng scanner/ruleset hoặc đã normalize change?
3. Cùng coverage critical modules?
4. Cùng khoảng 30 ngày hoặc normalize theo thời gian?
5. CI thực sự chạy đủ scans?
6. Có thay policy triage/FP/accepted?
7. Có thay kiểu code/size/risk exposure?
8. Có dùng cohort/censoring khi tính recurrence?

Không có các điều kiện này, kết luận nhân quả rất yếu.

## 43. SAST và DAST khác nhau khi xác định “mới”

| Đặc điểm | SAST Semgrep/CodeQL | DAST ZAP |
|---|---|---|
| Identity | Rule/fingerprint/dataflow/file/component. | Rule, endpoint, role, parameter, behavior/fixture. |
| Thời gian | Scan commit/branch/code. | Scan deployed build/environment. |
| New introduction | Git diff và analysis lineage, cần xác minh. | Deployment change, configuration/state/traffic khác. |
| Fixed proof | Scan đầy đủ trên patched commit, relevant regression tests. | Authenticated runtime retest trên deployed build với controls. |
| Reappeared | Code change gây finding tái hiện sau verified fix. | Runtime behavior lại vi phạm trong scope được test. |
| Missing detection | Build/extractor/ruleset/skip/branch gaps. | Auth session, discovery, active/passive scope, WAF, fixtures. |
| “Same issue” | Canonical source/sink root cause. | Canonical security property và affected assets/roles. |

Đừng gộp các timestamps không tương đương: CodeQL có thể thấy issue trên commit chưa deploy, còn ZAP chỉ thấy sau khi build xuất hiện trên staging.

## 44. Chính sách CI/CD: metric để quan sát, gate để hành động

Cần tách dashboard dài hạn và **chặn PR/release**:

```mermaid
flowchart TD
    A["CI run exact commit/build"] --> B["Semgrep/CodeQL/ZAP health and coverage"]
    B --> C{"All required signals valid?"}
    C -- "Không" --> D["NOT_EVALUATED/PARTIAL -> BLOCK_OR_REVIEW"]
    C -- "Có" --> E["Normalize and correlate findings"]
    E --> F["Compute new/reappeared/outstanding metrics"]
    F --> G{"Blocking verified findings under policy?"}
    G -- "Có" --> H["BLOCK + owner/exception workflow"]
    G -- "Không" --> I["PASS_WITHIN_VERIFIED_SCOPE"]
    F --> J["Append events and rebuild dashboards"]
```

**Không đặt gate kiểu “nếu backlog tăng thì fail tất cả PR”** khi có thể do bật thêm scanner; thay vào đó policy nên chặn **verified new critical issues**, **regressions trên critical paths**, hoặc coverage/health gaps theo quy định. Số liệu thời gian giúp phát hiện nợ rủi ro/ưu tiên, không thay triage.

## 45. Ví dụ policy read-only trên metrics

```yaml
# Internal policy minh họa, không phải syntax chính thức của một tool.
release_decision:
  commit: "<full-sha>"
  required_scan_health:
    semgrep: PASS
    codeql: PASS
    zap_staging: PASS_OR_EXPLICITLY_NOT_REQUIRED
  required_coverage:
    source_critical: PASS
    api_authz_cases: PASS_OR_APPROVED_SCOPE_LIMIT
  finding_controls:
    block_new_verified_critical: true
    block_verified_critical_reappearance: true
    approved_timebound_exceptions: "allowed_with_audit"
  on_unknown_or_report_missing: "BLOCK_OR_MANUAL_SECURITY_REVIEW"
  metrics_export:
    include_new_observed_vs_new_introduced: true
    include_reappearance_events: true
    include_unresolved_aging: true
```

Không để contributor tự ghi file `metrics.yaml` “new_critical=0” rồi trusted gate tin vào. Collector và policy evaluator phải lấy dữ liệu từ nguồn đã xác minh với quyền tối thiểu.

## 46. Dashboard vận hành nên trình bày thế nào?

Một dashboard tốt không chỉ là tổng số:

```text
Period: 2026-11 UTC | Scope: orders-main
Scan health: 100% of required runs valid; no critical coverage gaps
Newly observed canonical findings: 7
  Verified introduced on new code: not classified in this fixture
Reappearance events: 2 (distinct findings: 2)
Manual reopen: 1
Verified fix events: 3 (distinct fixed findings: 2)
Outstanding risk backlog at 01-Dec: 8
  Accepted but unresolved: 1
Median first-seen age: 26d
Median current-episode age: 16d
Older than 30d: 3/8 = 37.5%
P90 first-seen age (nearest-rank): 61d
```

**Quan trọng:** Đây là ví dụ từ bảng mục 29, không phải dữ liệu thật. Không trình bày “newly introduced” khi chưa biết introduced_at/commit.

### 46.1. Cách chia dashboard thành drill-down

- Lọc theo team/service/repo/branch/environment.
- Lọc theo severity, exposure, CWE, confirmed/unknown.
- Lọc theo scan health/coverage, tool/engine/version.
- Mở danh sách oldest overdue với owner/due date.
- Xem timeline fix→reappearance và PR/deploy liên quan.
- Phân biệt fixed, FP, accepted, out-of-scope.
- Cho phép xem raw observation links của canonical finding.
- Ghi data freshness và thời điểm ETL.

## 47. Chống gaming KPI và incentive sai

Các thao tác có thể “làm đẹp” metric nhưng giảm chất lượng:

1. Tắt rules scanner để số lỗi mới giảm.
2. Thu hẹp source/API scope làm backlog tự biến mất.
3. Mark FP/Accepted hàng loạt để giảm số Open.
4. Đóng ticket khi code merged nhưng chưa deploy/retest.
5. Đổi ID/fingerprint làm lỗi cũ thành new + fixed.
6. Đếm raw alerts rồi báo “sửa 100 lỗi” sau dedupe.
7. Chỉ lấy mean TTR của các issue dễ đóng.
8. Reset first_seen khi chuyển owner.
9. Không chạy full scan sau PR release để tránh “tìm thấy thêm lỗi”.
10. So các teams với tool maturity/coverage khác nhau mà không normalize.

**Biện pháp:** hiển thị coverage, scan freshness, quality profile changes, accepted-risk inventory, lifecycle audit, cohort và sampled triage QA cùng metrics. Chỉ đặt incentives lên chỉ số có **đảm bảo dữ liệu**.

## 48. Case study A — Bật CodeQL đầy đủ làm “lỗi mới” tăng

Một đội dùng Java `build-mode: none`, worker Kotlin không được trích xuất. Sau khi chuyển sang manual build, CodeQL phát hiện 40 alerts trong Kotlin code đã tồn tại 8 tháng.

### Phân loại đúng

- SAST capability/coverage được **cải thiện**.
- 40 alerts là **new observations** tại thời điểm mới quét.
- Chưa thể gọi “40 vấn đề introduced tuần này”.
- Cần triage, dedupe và kiểm tra commit history.
- Nếu có verified vulnerabilities, thêm backlog theo **first observed** và ghi **legacy exposure suspected**.
- Không dùng việc alert count tăng để phạt team vừa sửa scanner.
- Ghi `coverage_change` để giải thích sự chuyển dạng trend.

## 49. Case study B — một SSRF cũ lại xuất hiện trong ZAP

Một endpoint preview đã được sửa để áp host allowlist và hồi quy test thành công. Hai tuần sau worker deploy phiên bản mới, ZAP staging với test account hợp lệ gửi URL tới **approved test callback** và thấy worker kết nối trái với policy.

### Phân tích

1. Cùng canonical security property/endpoint đã từng `FIXED_VERIFIED`?
2. Build mới/role/tenant đã được xác minh?
3. Callback đến từ worker hay link scanner/proxy?
4. Test dùng synthetic data và receiver được phép?
5. Positive/negative controls và auth/coverage đạt?
6. Có code/config change nào bỏ allowlist?
7. Nếu có violation thật, ghi `REAPPEARED_AFTER_VERIFIED_FIX`.
8. Tách severity/risk impact, owner và regression test.
9. Nếu chỉ thấy DNS do URL validator mà HTTP bị chặn hợp lệ, chưa đủ kết luận SSRF quay lại.

**Một callback không phải regression nếu lần trước chỉ có một false positive hoặc chưa từng chứng minh fix.**

## 50. Case study C — dashboard đóng 70 lỗi do scanner lỗi

Một đêm, Semgrep không tải được rule pack; CodeQL Java database vẫn có nhưng không có Kotlin, ZAP mất auth. Pipeline tạo báo cáo không có findings rồi nền tảng đồng bộ gắn 70 alerts thành fixed.

Đây là **lỗi đo lường nghiêm trọng**:

- Scan không đạt completeness, không đủ chứng cứ fix.
- Trả state về **last verified** hoặc đánh dấu `NOT_EVALUATED` theo event-sourcing policy.
- Ghi **DATA_QUALITY_INCIDENT** chứ không xóa event logs để che số.
- Recompute snapshots sau khi dữ liệu được sửa.
- Đảm bảo exporter không biến report missing thành `results: []` hợp lệ giả.
- Tạo regression test “scanner unavailable → không tự close”.
- Nếu một số alert đã bị đóng trên platform ngoài, xử lý khôi phục theo API/quy trình được cấp phép và giữ audit.

## 51. Bài thực hành A — tính số lỗi mới và tái xuất hiện

Dùng bảng mục 29, với khoảng `[01/11,01/12)` và scope `orders-main`.

**Câu hỏi:**

1. Những ID nào first observed trong kỳ?
2. Số newly observed canonical findings?
3. Có thể coi cả 7 là newly introduced không? Vì sao?
4. Số reappearance events và IDs?
5. Số manual reopen events và ID?
6. F được tính bao nhiêu lần trong newly observed, reappearance và fix events?
7. Số distinct findings được fixed trong kỳ?
8. Vì sao G không tính vào main?
9. Vì sao I còn nằm trong unresolved risk inventory?
10. Tính `B_end` từ phương trình cân bằng.

### 51.1. Gợi ý lời giải

```text
First observed: B, C, F, H, I, K, L -> 7
Reappeared: D, F -> 2 events, 2 distinct findings
Manual reopened: E -> 1
F: 1 first observed, 1 reappearance, 2 verified fix events
Distinct fixed in window: C, F -> 2
PR-only G: excluded from orders-main scope
Accepted I: unresolved risk, not FIXED_VERIFIED
Opening backlog: 1
Ending backlog: 1 + 7 + 2 + 1 - 3 = 8
```

## 52. Bài thực hành B — tính tuổi và phân vị

Dùng backlog 8 findings A, B, D, E, H, I, K, L tại 01/12.

**Nhiệm vụ:**

1. Tính age since first seen cho từng ID.
2. Xếp tuổi tăng dần.
3. Tính median.
4. Tính tỷ lệ lớn hơn 30 ngày.
5. Tính P90 nearest-rank.
6. Tính median của **current open episode**.
7. Nêu vì sao D và E có age first seen khác current episode.
8. Vì sao không biết age since introduction của H?
9. Có thể dùng mean age để đánh giá riêng Critical không?
10. Với risk SLA 14 ngày, liệu 3/8 over 30 là cùng số quá hạn?

### 52.1. Đáp án

```text
First-seen ages: A61 B28 D47 E42 H13 I12 K24 L2
Sorted: 2, 12, 13, 24, 28, 42, 47, 61
Median = (24+28)/2 = 26 days
>30d = 3/8 = 37.5%
P90 nearest rank: rank 8 => 61 days
Current-episode sorted: 2,11,12,13,19,24,28,61
Median current episode = (13+19)/2 = 16 days
```

SLA tính theo due date, severity và policy; không suy tỷ lệ overdue từ ngưỡng tuổi 30 ngày.

## 53. Bài thực hành C — tìm lỗi thiết kế dữ liệu

Một nhóm có pipeline:

```text
raw scanner alert -> current_status
  if not present in latest report: status = FIXED
  if present but new path/line: create new issue ID
  if dismissed: remove from all charts
  if reopened: count as code regression
  if scanner job fails: treat result as empty list
```

**Hãy nêu ít nhất sáu lỗi và cách sửa.**

Gợi ý:

- Latest report phải có run health, coverage, commit và scan category.
- Không có alert có thể do scanner không chạy/không bao phủ.
- Dùng canonical fingerprint/lineage, không chỉ path/line.
- Dismissal phải có reason/evidence và giữ audit.
- Accepted risk không tự là code fix.
- Manual reopen không mặc định reappearance.
- Không xóa event history.
- Phân biệt tool observations và verified findings.
- Dùng snapshot as-of cùng timezone.
- Khôi phục reporting khi output lỗi, không tạo report giả.

## 54. Bài thực hành D — thiết kế dashboard hiệu quả DevSecOps

Một đội có ba nguồn:

```text
Semgrep PR:
  20 raw findings; 5 skipped critical files

CodeQL main:
  9 raw alerts; Java coverage OK; Kotlin extraction missing

ZAP staging:
  7 raw alerts; 70% authenticated operation-role cases verified

Issue tracker:
  4 confirmed critical outstanding
  3 accepted high risks; exception expiry next week
```

**Nhiệm vụ:**

1. Có được cộng `20+9+7=36` thành “36 vulnerabilities” không?
2. Có thể kết luận Kotlin findings bằng 0 không?
3. Có thể dùng ZAP không có alert trên 30% cases chưa kiểm để gọi fixed không?
4. Cần dữ liệu gì để tính new observed và reappearance?
5. Tính backlog theo risk inventory ra sao khi có 3 accepted high?
6. Thiết kế 2 dashboard: scanner health/coverage và risk aging.
7. Chọn 3 cảnh báo vận hành ưu tiên.
8. Ghi policy với accepted risk expiry và owner.
9. Đưa CI gate cho critical regression như thế nào?
10. Khi bật scan full coverage ngày mai, phải giải thích new alerts ra sao?

**Lời giải định hướng:** không thể có một metric “number of vulnerabilities” đáng tin từ 36 raw results; cần canonicalization, scan coverage và triage. Kotlin là **NOT_COVERED**, ZAP cần authenticated coverage; 4 critical + 3 accepted high cần được trình bày theo trạng thái/risk cùng nguồn, không cộng mù hay ẩn accepted.

## 55. Checklist nghiệm thu một bộ chỉ số trước khi báo cáo

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Scope** | Repository/service/branch/environment và kỳ đo đã khóa? |
| **Unit** | Raw alert hay canonical finding/root cause? |
| **Baseline** | First observed khác newly introduced đã được ghi? |
| **Time** | Timestamps UTC và cửa sổ `[t0,t1)`? |
| **Identity** | Fingerprints, file rename và rule ID churn có mapping? |
| **Cross-tool** | Semgrep/CodeQL/ZAP duplicates được liên kết nhưng không gộp sai? |
| **Scan health** | Không dùng incomplete/failed scan để tự close? |
| **Coverage** | Critical source và DAST role/case coverage đạt? |
| **Branches** | PR-only không lẫn main backlog? |
| **States** | Fixed, accepted, FP, reopened, reappeared khác nhau? |
| **Fix proof** | Có build/commit và verified remediation? |
| **Reappearance** | Có một FIXED_VERIFIED trước đó và cùng issue identity? |
| **Reopen** | Reviewer reopen được đo riêng? |
| **Age** | First-seen age vs current-episode age định nghĩa? |
| **SLA** | Due date/severity/exposure/exception policy rõ? |
| **Censoring** | Issues chưa fix và cohorts chưa đủ follow-up được ghi? |
| **Snapshots** | As-of timestamps và late-event restatement được hỗ trợ? |
| **Event log** | Events bất biến, idempotent và có evidence? |
| **Backlog equation** | Opening + inflows − outflows = closing? |
| **Denominators** | Tỷ lệ recurrence có fixed cohort đủ thời gian theo dõi? |
| **Audit** | Identity merges/splits, FP, exceptions và policy changes có log? |
| **Data quality** | Missing/stale reports và unknown introduced dates được biểu lộ? |
| **Visualization** | Có count, median/P90, oldest/overdue và confidence? |
| **Security** | Artifact/source/HTTP evidence có ACL, retention, redaction? |
| **Ownership** | Mọi critical backlog có owner, next action, due date? |
| **Regression** | Sau scanner upgrade/ruleset change có test metrics lại? |

## 56. Nguồn chính thức và giới hạn đo lường

Các nguồn tham khảo giúp xác minh behavior của từng nền tảng theo bản triển khai:

| Nguồn | Vai trò |
|---|---|
| [GitHub Code Scanning Alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) | Status theo default branch, ảnh hưởng của nhiều configurations và PR. |
| [GitHub Resolving Alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) | Fixed vs dismissed, reopening và stale configuration. |
| [GitHub SARIF Support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) | `partialFingerprints`, rule ID, file paths, dedup và upload. |
| [GitHub Enterprise Audit Events](https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise/audit-log-events-for-your-enterprise) | Event names `alert_reappeared`, `alert_reopened_by_user`. |
| [GitHub SARIF Upload](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/upload-sarif-file) | Report category và fingerprint requirements. |
| [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) | `scan`, `ci`, format JSON/SARIF, targeting và runtime. |
| [Semgrep Docs](https://semgrep.dev/docs/) | Findings/ruleset/triage workflows thay đổi theo phiên bản. |
| [CodeQL CLI Database Analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Kết quả query, format/category và completeness. |
| [ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) | Alert identity, risk, confidence và evidence. |
| [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | DAST session/case coverage, tránh false fixed. |
| [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Scan jobs/health/report status và khả năng kiểm chứng. |
| [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) | Quản trị phát hiện, ưu tiên và vòng đời remediation. |

**Lưu ý:** Bài **không áp một taxonomy chung lên API chính thức của mọi vendor**; normalized event types và SQL schema là đề xuất nội bộ. Mọi phép tính phải được kiểm chứng bằng export/scan metadata/version, đặc biệt khi đội đổi ruleset, môi trường, source scope hoặc phương pháp chấm severity.

## 57. Tổng kết

**Đo hiệu quả SAST/DAST cần phân biệt phát hiện mới, lỗi tái xuất hiện và tuổi tồn đọng theo cùng một mô hình vòng đời có thể kiểm chứng.** Một alert mới xuất hiện chưa chắc là code mới lỗi; một alert biến mất chưa chắc đã fix; một người bấm mở lại cảnh báo đã dismissed chưa chắc là regression; và một lỗ hổng bị chấp nhận rủi ro vẫn có thể tồn tại trong sản phẩm.

Ba nguyên tắc vận hành quan trọng nhất:

1. **Danh tính + sự kiện:** giữ canonical finding ID, fingerprint lineage và event log `first seen → triage → fix verified → reappeared/reopened`; đừng đếm trùng hai công cụ hay mất lịch sử sau refactor.
2. **Thời gian + mẫu số:** định nghĩa UTC window `[t0,t1)`, new observed/introduced, reappearance events vs distinct findings, first-seen/current-episode age, P50/P90, fixed cohorts đủ follow-up và backlog reconciliation.
3. **Sức khỏe scan + quyết định:** chỉ xác nhận fixed khi scan và coverage hợp lệ; đưa scanner failures, missing artifacts, untested roles, accepted risks và data freshness vào dashboard/gate, không chuyển thành “0 vulnerabilities”.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep và CodeQL** cung cấp tín hiệu source-level, **ZAP** cung cấp hành vi runtime. Khi kết hợp chúng với triage, evidence, CI/CD và quản trị rủi ro, dashboard mới trả lời được ba câu hỏi hữu ích: **chúng ta đang tạo ra vấn đề gì mới, điều gì vừa tái phát và rủi ro quan trọng còn tồn đọng bao lâu**.
