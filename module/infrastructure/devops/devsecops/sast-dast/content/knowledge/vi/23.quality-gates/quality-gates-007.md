# Thiết kế ngoại lệ tạm thời với thời hạn và phê duyệt

## 1. Vì sao cần ngoại lệ nhưng không được biến quality gate thành hình thức?

Một đội phát triển sắp phát hành phiên bản mới. **Semgrep** phát hiện dòng mã nối chuỗi trong truy vấn SQL ở module import cũ. **CodeQL** cảnh báo một luồng dữ liệu chưa tin cậy dẫn tới sink nhạy cảm. **OWASP ZAP** lại nhận nhiều phản hồi `401` vì phiên test hết hạn; đồng thời một cảnh báo header được xác minh chỉ liên quan cookie tùy chọn giao diện.

Trưởng nhóm muốn merge để kịp lịch, rồi bổ sung vào pipeline:

```yaml
# VÍ DỤ KHÔNG NÊN ÁP DỤNG:
security_scan:
  allow_failure: true
  ignore_all_high: true
```

Cách này có thể biến một tình huống cần **quản lý rủi ro có trách nhiệm** thành **mất toàn bộ chức năng cổng chất lượng**. Nó cho phép bỏ qua những cảnh báo mới, giấu lỗi xác thực của DAST, làm sai KPI và không bảo đảm ai chịu trách nhiệm sửa sau khi release.

Một cơ chế tốt hơn là **ngoại lệ tạm thời (time-bound exception)**: chỉ cho phép vượt qua **đúng một điều kiện chất lượng đã xác định**, với phạm vi, lý do, bằng chứng, người chịu trách nhiệm, người phê duyệt độc lập và thời điểm hết hạn cụ thể. Khi hết hạn, thiếu bằng chứng hoặc phát sinh điều kiện mới, cổng chất lượng phải đánh giá lại.

Bài thuộc chương **Cổng chất lượng** của module **DEVSECOPS_SAST_DAST**. Module nhằm phân biệt **SAST** (Semgrep, CodeQL) với **DAST** (OWASP ZAP), hiểu và xác minh findings, phân biệt cảnh báo sai, rồi tích hợp kiểm tra vào CI/CD. Trong bài này, mục tiêu là thiết kế một **quy trình ngoại lệ minh bạch, ngắn hạn, có thể kiểm tra bằng máy và có quyết định của con người**, không dạy cách vô hiệu hóa bảo mật để qua gate.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **false positive**, **risk acceptance**, **temporary waiver**, **triage pending**, **scan error** và **coverage gap**.
2. Thiết kế ngoại lệ giới hạn theo **finding, rule, component, asset, môi trường, phiên bản và kịch bản rủi ro**.
3. Xác định owner, reviewer, risk approver, thời hạn và bằng chứng độc lập.
4. Đặt chính sách hết hạn dựa trên thời gian UTC, điều kiện thay đổi và risk tier; tránh ngoại lệ vĩnh viễn.
5. Mô tả compensating controls và kế hoạch sửa gốc có test hồi quy.
6. Xử lý ngoại lệ SAST/DAST riêng với việc scanner mất xác thực hoặc không quét được.
7. Đưa policy vào CI/CD theo hướng **fail closed**, có audit, thông báo trước hạn và cơ chế gia hạn có kiểm soát.
8. Đánh giá một hồ sơ ngoại lệ và quyết định nên **approve, reject, request evidence hay block release**.

## 2. Quality gate là gì và ngoại lệ tác động vào đâu?

**Quality gate** là một bước kiểm tra trong quy trình thay đổi phần mềm; nó dựa trên bằng chứng để **cho phép, tạm dừng hoặc chặn** một hành động như merge/deploy. Trong bảo mật ứng dụng, các tín hiệu đầu vào có thể gồm:

- Semgrep/CodeQL findings theo source/version/ruleset.
- Kết quả ZAP passive/active scanning trên đúng build đang chạy.
- API contract tests, xác thực, phân quyền user/tenant/object.
- Scanner execution status, số file/operation bị skip và mức độ coverage.
- Chính sách severity, exploitability, exposure và yêu cầu remediation.
- Trạng thái exception đã được phê duyệt và còn hiệu lực.

Một quality gate nên tách **hai loại điều kiện**:

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| **Finding gate** | Không có verified security issue thuộc nhóm bắt buộc chặn. | Quyết định về rủi ro đã phát hiện. |
| **Evidence/health gate** | Scanner chạy thành công, đúng scope/auth và đủ test coverage yêu cầu. | Quyết định liệu có **đủ bằng chứng để đánh giá** không. |

Nếu ZAP trả hàng loạt `401` vì mất token, finding gate có thể không thấy cảnh báo High, nhưng **health gate phải FAIL/INCOMPLETE**. Không được dùng exception cho một finding cụ thể để bỏ qua lỗi vận hành của toàn scan.

### 2.1. Cổng chất lượng không đồng nghĩa “không có rủi ro”

PASS nghĩa là **những điều kiện đã công bố** được đáp ứng trong phạm vi và bằng chứng của pipeline; không chứng minh phần mềm có **0 lỗ hổng**. Một ngoại lệ được phê duyệt có thể khiến gate cho phép một release có **rủi ro tồn dư đã được biết và chấp nhận có điều kiện**. Báo cáo phải phản ánh điều đó thay vì đổi finding thành “fixed” hoặc “false positive”.

### 2.2. Trạng thái gợi ý

```text
PASS_NO_EXCEPTION
PASS_WITH_APPROVED_EXCEPTION
BLOCK_VERIFIED_ISSUE
BLOCK_EXPIRED_EXCEPTION
BLOCK_INVALID_EXCEPTION
BLOCK_UNAPPROVED_EXCEPTION
BLOCK_SCAN_ERROR
BLOCK_REQUIRED_COVERAGE_MISSING
REVIEW_REQUIRED
```

Đây là **nhãn nội bộ đề xuất**; không phải enum mặc định của GitHub Actions, GitLab, Semgrep, CodeQL hoặc ZAP.

## 3. Những khái niệm dễ bị nhầm

| Khái niệm | Định nghĩa | Xử lý phù hợp |
|---|---|---|
| **False positive (FP)** | Rule/scanner kết luận sai khi xét bằng chứng và chính sách cụ thể. | Ghi kết quả triage, có thể điều chỉnh/suppress đúng phạm vi rule/instance. |
| **True/verified finding** | Vấn đề bảo mật hoặc cấu hình đã có bằng chứng phù hợp. | Sửa; nếu chưa thể sửa, cân nhắc risk acceptance tạm thời. |
| **Temporary exception / waiver** | Cho phép một vi phạm gate xác định tiếp tục tồn tại **đến mốc hoặc điều kiện** đã duyệt. | Có phạm vi, TTL, owner, approver, mitigation, audit và recheck. |
| **Risk acceptance** | Chủ thể có thẩm quyền chấp nhận rủi ro tồn dư theo policy. | Ghi rủi ro thực; **không** xóa finding hoặc ghi FP. |
| **Triage pending** | Có tín hiệu nhưng chưa đủ bằng chứng xác nhận/loại bỏ. | Điều tra theo hạn; không tự coi như chấp nhận rủi ro. |
| **Scan error** | Scanner/parser/network/proxy/credentials khiến run không hợp lệ. | Sửa môi trường chạy hoặc chạy lại; không báo security PASS. |
| **Not covered** | Operation/role/code path/rule bắt buộc chưa được kiểm tra. | Công bố gap và kế hoạch test thay thế theo policy. |
| **Baseline debt** | Các finding tồn tại từ trước trên một snapshot đã thống nhất. | Theo dõi và giảm dần, không mặc định cho phép finding mới. |
| **Permanent configuration policy** | Một quy tắc sản phẩm đã phê duyệt lâu dài (ví dụ cookie theme cần JavaScript). | Quản lý như policy/false-positive model, không lạm dụng ngoại lệ ngắn hạn. |

### 3.1. Ví dụ phân biệt

- **Semgrep báo thiếu HttpOnly trên cookie `theme`** và policy cho JS sửa theme: có thể là FP, cần bằng chứng mục đích cookie.
- **CodeQL phát hiện nối SQL trong code production** nhưng chưa thể sửa trước release: đó là rủi ro cần khắc phục, nếu ngoại lệ thì **time-bound risk acceptance**, không ghi FP.
- **ZAP không vào được tài khoản A** nên không kiểm thử BOLA: đó là **AUTH_NOT_READY/NOT_COVERED**, không phải finding đã xác minh và cũng không thể trở thành “security green” nhờ suppress mọi alert.
- **Một operation không thể active scan vì có side effect**: cần test có thiết kế hoặc coverage exception riêng, không đổi thành “đã test an toàn”.

## 4. Các nguyên tắc bất biến của ngoại lệ tạm thời

Một hệ thống ngoại lệ đáng tin phải tuân thủ:

1. **Cụ thể:** chỉ áp đúng rule/finding hoặc nghĩa vụ coverage được nêu.
2. **Có chủ sở hữu:** một owner chịu trách nhiệm thực hiện remediation/đánh giá.
3. **Có người duyệt độc lập:** người yêu cầu không tự duyệt theo cùng danh tính/quyền.
4. **Có thời hạn:** expiry chính xác, không có “until further notice”.
5. **Có lý do và bằng chứng:** mô tả tác động, reachability, prerequisites và điều kiện hiện tại.
6. **Có kiểm soát bù đắp:** nếu rủi ro đáng kể, mitigation phải thực thi và được kiểm tra.
7. **Có kế hoạch sửa:** ticket, mốc, regression acceptance criteria và người thực hiện.
8. **Có truy vết:** yêu cầu, thay đổi, approve, revoke, expire và gate decisions được ghi audit.
9. **Không phủ nhận rủi ro:** finding vẫn xuất hiện trong report với trạng thái ngoại lệ, không biến mất.
10. **Đánh giá lại khi thay đổi:** thay build, route, asset, role, deployment hoặc severity có thể làm ngoại lệ không còn hợp lệ.

### 4.1. Thiết kế fail closed

Nếu registry ngoại lệ bị lỗi, schema sai, không xác thực được approval, hết hạn hoặc không thể khớp finding an toàn, **không tự động bypass gate**. Policy cần quyết định xử lý sự cố registry riêng (block hoặc chuyển sang luồng manual break-glass được kiểm soát), không mặc định tất cả scanner findings đều được bỏ qua.

## 5. Định nghĩa phạm vi ngoại lệ: hẹp nhất có thể

Một ngoại lệ không nên có nghĩa “bỏ qua mọi High ở module Orders”. Phạm vi cần rõ:

| Trường | Ví dụ | Vì sao quan trọng? |
|---|---|---|
| Tool/rule family | Semgrep rule `java.lang.security.audit.sql-injection` | Tránh dùng exception một rule cho mọi loại finding. |
| Finding ID/fingerprint | `fpr:orders-query-17` | Tránh bỏ qua instance mới. |
| Repository/project | `org/orders-api` | Không lan sang service khác. |
| Component/path | `src/main/java/.../LegacyImport.java` | Hạn chế vùng mã được áp. |
| Environment | `staging` hoặc `production` với đánh giá riêng | Không lấy staging mitigation để mặc định phủ production. |
| Affected build/version | `orders-demo-17`, commit/digest có căn cứ | Tránh giữ ngoại lệ sau thay đổi mã không được review. |
| Entrypoint/operation | `POST /api/v1/imports` | Tách route admin, internal và public. |
| Identity/role | Partner-test, non-admin, tenant fixture | Không suy diễn quyền Admin sang user bình thường. |
| Data/asset | Bộ dữ liệu test hoặc loại dữ liệu bị ảnh hưởng | Cần đánh giá mức thiệt hại. |
| Control conditions | WAF rule ID, feature flag off, egress policy | Biện pháp thay đổi thì ngoại lệ phải được đánh giá lại. |

**Không phải trường nào cũng nên là điều kiện cứng để khớp.** Ví dụ commit SHA thay đổi khi sửa README không nhất thiết tạo finding mới, nhưng **thay affected function hoặc đường gọi** phải tái đánh giá. Cần mô hình liên kết giữa **fingerprint ổn định** và **deployment evidence hiện hành**.

### 5.1. Tránh wildcard quá rộng

```yaml
# KHÔNG NÊN:
exceptions:
  - rule: "*"
    path: "**/*"
    severity: ">= high"
    expires: never
    reason: "Release deadline"
```

Mẫu này thực chất tắt cổng chất lượng. Với trường hợp cần emergency release, cần **break-glass độc lập**, thời hạn rất ngắn, phê duyệt thích hợp và hậu kiểm bắt buộc; không dùng wildcard vĩnh viễn.

## 6. Chọn fingerprint thế nào để không mở rộng ngoại lệ

Scanner có thể sinh identifier theo rule ID, path, dòng code hoặc các đặc trưng khác. Những yếu tố như **line number** thay đổi khi thêm dòng; path có thể đổi do refactor; cùng rule có thể sinh hàng trăm instances.

### 6.1. Hai lỗi trái ngược

- **Quá cứng:** lưu `file.java:112` nên việc thêm một dòng làm exception mất hiệu lực dù issue cũ chưa sửa.
- **Quá rộng:** chỉ lưu `rule: sql-injection` khiến mọi SQLi mới cũng được bỏ qua.

Cách tiếp cận an toàn:

1. Dùng **finding ID/fingerprint do engine cung cấp** nếu nó có ngữ nghĩa và tính ổn định phù hợp.
2. Gắn thêm **repository, component, rule, sink/operation và owner**.
3. Dùng source snippet/trace hoặc semantic identity làm **bằng chứng hỗ trợ**, không đưa raw secret vào fingerprint.
4. Khi rule version/taint model thay đổi, xem exception còn khớp vấn đề ban đầu không.
5. Với finding được gộp, xác minh không có **instance mới** vô tình nằm trong phạm vi.
6. Nếu match ambiguous, đưa vào **REVIEW_REQUIRED** thay vì tự áp exception.

### 6.2. Ví dụ hai findings cùng rule

```text
SAST F-101: SQLi / LegacyImport.search / src/.../LegacyImport.java
SAST F-102: SQLi / NewOrders.search / src/.../OrdersController.java

Exception E-17: chỉ cho F-101 theo fingerprint, component,
                 entrypoint và mitigation đã phê duyệt.

F-102: vẫn BLOCK; không kế thừa E-17.
```

Đây là quy tắc chống **exception creep**: ngoại lệ cũ không biến thành giấy phép cho lỗ hổng tương tự ở code mới.

## 7. Định lượng rủi ro trước khi chấp thuận

Không nên dùng **severity scanner** là dữ liệu duy nhất. Ít nhất cần:

- **Exposure:** public Internet, partner/VPN, internal worker hay offline artifact?
- **Reachability:** actor có vào được handler/sink trong bản deploy không?
- **Prerequisites:** cần login, role, object, state, file, user interaction hoặc thời điểm đặc biệt?
- **Impact:** confidentiality, integrity, availability, blast radius.
- **Exploit evidence:** đã có behavior trái policy trong lab, advisory hay tín hiệu từ SAST?
- **Control effectiveness:** WAF/egress/authz/feature flag có chứng minh được trong đúng môi trường không?
- **Uncertainty:** thông tin nào chưa biết; có nguy cơ đáng kể dù chưa test không?
- **Fix complexity/time:** nguyên nhân và lộ trình khắc phục, khả năng rollback và test hồi quy.
- **Business context:** release nào, dữ liệu khách hàng nào, yêu cầu pháp lý/chính sách nào?
- **Risk owner:** ai có thẩm quyền chấp nhận rủi ro tồn dư trên tài sản đó?

### 7.1. Phân biệt “không khai thác được trong test” và “không áp dụng”

Nếu ZAP bị WAF chặn trước backend, đó là bằng chứng **WAF đã chặn một request**, không phải chứng cứ SQL sink đã hết nguy hiểm. Nếu CodeQL cho thấy code nằm trong build production nhưng scanner không có token hợp lệ, cần giữ mức uncertainty và kế hoạch test/sửa. Một ngoại lệ có thể được xem xét với mitigation đã xác minh, nhưng phải **ghi rõ giới hạn của bằng chứng**.

### 7.2. Không bịa CVSS/EPSS

Nếu tổ chức dùng CVSS hoặc EPSS, hãy nêu **phiên bản, nguồn, ngày và phạm vi áp dụng**. Điểm số của một CVE không tự cho biết deployment đã reachable, cũng không tự quyết định phê duyệt. Khi thiếu thông tin, ghi **UNKNOWN/NEEDS_REVIEW** thay vì tự đặt một số để làm đẹp biểu mẫu.

## 8. Phân công vai trò và chống tự phê duyệt

Một quy trình tối thiểu có thể phân nhiệm vụ như sau:

| Vai trò | Trách nhiệm | Không nên làm một mình |
|---|---|---|
| **Requester** | Mô tả finding, tác động release, mitigation, kế hoạch sửa. | Tự phê duyệt ngoại lệ của mình. |
| **Technical owner** | Xác nhận code path, môi trường, fix ETA và regression. | Tự quyết định chấp nhận rủi ro vượt thẩm quyền. |
| **Security reviewer** | Thẩm định bằng chứng, severity, coverage, mitigations và scope. | Phê duyệt thay risk owner khi policy không cho phép. |
| **Risk/business owner** | Chấp nhận rủi ro tồn dư và điều kiện release theo phân cấp. | Ký dựa trên mô tả “scanner false positive” không có chứng cứ. |
| **CI/platform owner** | Thiết lập policy engine, quyền, audit và cưỡng chế expiry. | Tự xóa audit hoặc cho phép override trái quy trình. |
| **Independent approver (nếu cần)** | Kiểm soát bốn mắt cho ngoại lệ nhạy cảm/emergency. | Ký cho chính thay đổi thiếu separation of duties. |

### 8.1. Phân cấp phê duyệt theo tác động

Một chính sách **minh họa**, không phải ngưỡng bắt buộc:

| Loại tình huống | Người duyệt tối thiểu gợi ý | Quyết định |
|---|---|---|
| FP có chứng cứ rõ, không có security impact | Người review kỹ thuật/nhóm security theo quy định. | Điều chỉnh rule/triage, không cần mượn risk waiver nếu policy đã rõ. |
| Medium risk có mitigation, fix trong sprint | Security reviewer và owner theo ngưỡng được ủy quyền. | Có thể phê duyệt TTL ngắn. |
| High impact, public exposure hoặc dữ liệu nhạy cảm | Security lead và risk owner đủ thẩm quyền. | Cần cân nhắc block, mitigation mạnh và escalation. |
| Verified critical issue đang bị khai thác hoặc có nguy cơ khẩn cấp | Quy trình incident/risk governance cấp cao. | Thông thường không dùng ngoại lệ thường kỳ; ưu tiên giảm exposure/rollback. |
| Scanner/coverage không chạy | Owner pipeline/security assurance. | Sửa job hoặc phê duyệt quy trình kiểm thử thay thế; không đổi “no evidence” thành “safe”. |

**Approval trong trường YAML không phải chữ ký đáng tin.** Danh tính người duyệt phải được xác minh từ nền tảng PR review/workflow approval/risk registry hoặc hệ thống định danh được tổ chức tin cậy.

## 9. Vòng đời của một ngoại lệ

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> UnderReview: Có đủ hồ sơ
    Requested --> Rejected: Không đủ điều kiện
    UnderReview --> Approved: Risk owner + reviewer duyệt
    UnderReview --> Rejected: Không chấp nhận rủi ro
    Approved --> Active: Chính sách/policy engine xác minh
    Active --> Expired: Đến deadline
    Active --> Revoked: Biện pháp không còn đúng
    Active --> Resolved: Fix đã triển khai + regression PASS
    Active --> ReReview: Phạm vi/impact/owner thay đổi
    ReReview --> Approved: Phê duyệt lại
    ReReview --> Revoked: Không được gia hạn
    Expired --> Requested: Nộp yêu cầu mới
    Resolved --> [*]
    Rejected --> [*]
    Revoked --> [*]
```

### 9.1. Trạng thái và phép chuyển

- **REQUESTED:** hồ sơ mới, chưa được phép bypass gate.
- **UNDER_REVIEW:** đủ thông tin nhưng chưa có phê duyệt cuối.
- **APPROVED:** quyết định phê duyệt hợp lệ được lưu trong hệ thống được tin cậy; có thể còn chờ effective time.
- **ACTIVE:** nằm trong scope, trong khoảng thời gian hiệu lực và các điều kiện hiện tại còn đúng.
- **EXPIRED:** quá `expires_at`; gate phải xử lý finding theo policy gốc.
- **REVOKED:** thu hồi trước hạn khi điều kiện thay đổi hoặc phát sinh rủi ro mới.
- **RESOLVED:** đã sửa và kiểm tra hồi quy đạt; ngoại lệ phải đóng/không được áp.
- **REJECTED:** yêu cầu không đạt và không tạo bypass.

Không dùng một cờ `enabled: true` mà thiếu vòng đời và audit.

## 10. Thời hạn: tuyệt đối, có múi giờ và bị ràng buộc bởi policy

Một ngoại lệ “đến cuối tháng” gây mơ hồ: múi giờ nào, ngày nào, có hiệu lực tới thời điểm nào?

Dùng timestamp có offset rõ ràng, tốt nhất là UTC:

```yaml
requested_at: "2026-12-07T09:00:00Z"
approved_at: "2026-12-07T11:00:00Z"
effective_at: "2026-12-07T11:00:00Z"
expires_at: "2026-12-14T11:00:00Z"
```

Các mốc chỉ là **dữ liệu bài tập**. Ví dụ, nếu chính sách định nghĩa khoảng hiệu lực `[effective_at, expires_at)`, ngoại lệ **không còn hợp lệ từ đúng 11:00 UTC ngày 14/12/2026**.

### 10.1. Ba loại deadline cần phân biệt

| Mốc | Mục đích |
|---|---|
| **expires_at** | Khi ngoại lệ hết quyền bypass gate. |
| **remediation_due_at** | Hạn owner phải triển khai bản sửa. |
| **review_at** | Mốc kiểm tra tiến độ/mitigation trước khi hết hạn. |

Một exception có thể hết hạn **trước** deadline sửa nếu policy yêu cầu đánh giá lại định kỳ; không được dùng remediation due date để tự kéo dài ngoại lệ.

### 10.2. Quy tắc kỹ thuật cho expiry

1. Parser chấp nhận format ISO 8601 có múi giờ; normalize sang UTC.
2. So sánh bằng **thời gian hệ thống tin cậy của CI/service**, không lấy giờ do PR tự gửi.
3. Định nghĩa rõ dấu biên: `now < expires_at` mới còn hiệu lực.
4. Đặt **max TTL** theo risk tier và tài sản; không cho một người nộp ngoại lệ 10 năm nếu policy chỉ cho 7 ngày.
5. Gửi nhắc trước hạn, nhưng reminder không tự gia hạn.
6. Nếu registry/trusted clock không khả dụng, chuyển sang policy fail closed/manual escalation; không thêm ngày bằng cách sửa YAML âm thầm.
7. Dù chưa đến hạn, thay đổi exposure/role/build/mitigation có thể **thu hồi** hiệu lực.
8. Sau khi fix đã được xác minh, đóng exception sớm, không chờ đến deadline.

## 11. Gia hạn không được trở thành ngoại lệ vĩnh viễn

Ngoại lệ sống qua nhiều lần gia hạn liên tục là một dấu hiệu debt không được xử lý. Policy nên yêu cầu:

- Gia hạn là **yêu cầu mới** liên kết đến exception cũ, không chỉ sửa `expires_at`.
- Owner cung cấp lý do chưa sửa, tiến độ thật, thay đổi tác động và cập nhật mitigation.
- Người phê duyệt xem lại source, build, asset, operation và evidence mới.
- Mỗi vòng gia hạn có **giới hạn thời gian và số lần** theo risk policy.
- Với lỗ hổng nghiêm trọng hoặc lặp nhiều lần, escalation tới cấp cao hơn.
- Có mốc sửa gốc và regression được định nghĩa, không chỉ ghi “next sprint”.
- Hệ thống báo số lần gia hạn, tổng ngày rủi ro đã được chấp nhận và chủ sở hữu.

### 11.1. Ví dụ phản mẫu

```text
E-014 v1: approved 7 ngày.
E-014 v2: sửa expires_at thêm 30 ngày, không có review.
E-014 v3: đổi lại ngày và giữ reviewer cũ trong text.
E-014 v4: đổi rule từ 1 file thành toàn repository.

=> Ngoại lệ đã biến thành bypass không được kiểm soát.
```

Cách đúng là mỗi lần thay scope hoặc TTL phải qua **review mới**, có audit và chính sách chặn khi vượt ngưỡng.

## 12. Compensating controls phải có bằng chứng, không chỉ mô tả

Một ngoại lệ cho finding thật thường cần giảm exposure/tác động trong khi sửa gốc. Nhưng câu “đã có WAF” chưa đủ.

| Finding | Mitigation tạm có thể cân nhắc | Cách xác minh |
|---|---|---|
| SQL sink trong API | Tạm giới hạn route/role, WAF rule và read-only DB role khi phù hợp. | Gateway/WAF event, DB permissions, route inventory và tests. |
| BOLA có dữ liệu riêng | Chặn chức năng bị ảnh hưởng hoặc áp policy check ở tầng đáng tin. | Positive A→A và negative B→A trên fixture, backend trace. |
| SSRF ở worker | Egress allowlist, tạm tắt preview hoặc cô lập worker. | Egress test tới collector do team sở hữu, config và log. |
| Cookie session thiếu flag | Sửa cấu hình phát cookie qua proxy/BFF; rút ngắn session TTL nếu cần. | `Set-Cookie` tại public origin và test login/logout. |
| Parser dependency có CVE | Tắt xử lý kiểu input bị ảnh hưởng, nâng phiên bản/sandbox. | Kiểm tra build, feature flag, parser invocation và fixture vô hại. |
| DAST chưa kiểm thử mutation | Tạo sandbox/fixtures và test chuyên biệt thay active scan đại trà. | Case ID, trạng thái readback, cleanup và coverage report. |

**Mitigation không tự biến finding thành FP.** Một WAF chặn request ở edge có thể giảm rủi ro nhưng không chứng minh backend đã sạch lỗi. Nếu tầng bù đắp bị đổi hoặc route khác không đi qua nó, ngoại lệ phải đánh giá lại.

### 12.1. Điều kiện thu hồi sớm

Có thể đặt các điều kiện:

- WAF rule bị disable hoặc không còn deploy.
- Endpoint được mở public hoặc thêm phiên bản API mới.
- Role/tenant access rộng hơn giả định lúc phê duyệt.
- Scan xác minh được tác động nghiêm trọng hơn.
- Có dấu hiệu khai thác thực tế hoặc dữ liệu bị lộ.
- Build thay đổi code path làm risk assessment cũ hết giá trị.
- Owner rời team mà không có người nhận trách nhiệm.

Không cần chờ `expires_at` nếu điều kiện an toàn không còn.

## 13. Một hồ sơ ngoại lệ phải có những trường gì?

Tối thiểu:

| Nhóm | Trường bắt buộc gợi ý |
|---|---|
| **Identity** | `exception_id`, loại, ngày tạo, version/schema. |
| **Scope** | Tool/rule/finding fingerprint, repository, component/route, environment và asset. |
| **Risk** | Severity reported, mức ưu tiên được triage, exposure, impact, evidence và unknowns. |
| **Decision** | Lý do cần ngoại lệ, quyết định phê duyệt, điều kiện và policy reference. |
| **Ownership** | Requester, technical owner, risk owner, reviewer/approver được xác minh. |
| **Time** | Requested, effective, expires, review/remediation due. |
| **Mitigation** | Compensating controls, kiểm chứng hiệu lực và kế hoạch rollback. |
| **Remediation** | Ticket, fix plan, người thực hiện, regression acceptance criteria. |
| **Audit** | Request/review IDs, quyết định và thời điểm do hệ thống tin cậy ghi. |
| **Gate mapping** | Rule kiểm tra nào được phép bypass; những gates nào **không** được bypass. |

Một ngoại lệ có thể chứa link tới tài liệu rủi ro đã redacted thay vì sao chép toàn bộ payload/log. Không lưu access token, session cookie, PII thật hoặc raw request trong manifest ngoại lệ.

## 14. Ví dụ manifest YAML: đầy đủ nhưng không tự cấp quyền

```yaml
# MÔ HÌNH DỮ LIỆU HỌC TẬP, không phải cú pháp mặc định của
# Semgrep, CodeQL, ZAP, GitHub Actions hay công cụ waiver cụ thể.
schema_version: "1.0"
exception_id: "SEC-EXC-017"
type: "TEMPORARY_RISK_ACCEPTANCE"
status: "APPROVED"
scope:
  repository: "example/orders-api"
  environment: "staging"
  tool: "Semgrep"
  rule_id: "java.lang.security.audit.sql-injection"
  finding_fingerprint: "fpr:legacy-import-query-017"
  component: "src/main/java/example/LegacyImport.java"
  entrypoint: "POST /api/v1/imports"
  asset: "staging import fixtures"
risk:
  reported_severity: "HIGH"
  triaged_priority: "P1"
  summary: "Legacy import builds SQL using untrusted input"
  exposure: "partner-only route, service behind gateway"
  impact: "potential unauthorized reads if path is exploitable"
  verified: ["affected code present in staging build"]
  unknowns: ["reachability of specific sink under all inputs"]
mitigation:
  - control: "Import feature restricted to test partner role"
    evidence: "staging-gateway-policy-review-017"
  - control: "DB identity has minimum table access"
    evidence: "staging-db-role-review-017"
remediation:
  ticket: "SEC-421"
  plan: "Use parameterized query and regression tests"
  due_at: "2026-12-12T12:00:00Z"
  owner: "team-orders"
decision:
  requester: "engineer-example"
  risk_owner: "service-owner-example"
  approval_record_id: "RISK-APPROVAL-017"
  reviewer_record_id: "SEC-REVIEW-017"
  approved_at: "2026-12-07T12:00:00Z"
  effective_at: "2026-12-07T12:00:00Z"
  expires_at: "2026-12-14T12:00:00Z"
conditions:
  re_review_on:
    - "public route exposure changes"
    - "control disabled"
    - "affected code path changes"
    - "new evidence of greater impact"
  allowed_gate_override: "block-this-specific-finding"
  disallowed_gate_overrides:
    - "scan-error"
    - "coverage-missing"
    - "new-unmatched-findings"
```

**Cảnh báo quan trọng:** trường `status: APPROVED` và các tên reviewer/risk owner do người viết YAML nhập **không phải bằng chứng đã phê duyệt**. Policy engine phải đối chiếu `approval_record_id` với một **nguồn danh tính và quyết định đáng tin**, bảo đảm đúng người, đúng scope/expiry và không bị revoke.

### 14.1. Những thứ manifest không tự bảo đảm

- File có thể được sửa bởi PR untrusted.
- Người khai `approved_at` có thể tự ghi giờ.
- Fingerprint có thể không còn match sau refactor.
- Evidence có thể lỗi thời hoặc thuộc build khác.
- Mitigation có thể bị tắt trong production.
- Scope từ staging có thể không dùng được cho release production.

Vì thế **manifest là dữ liệu đầu vào**, còn **phê duyệt có thẩm quyền và tình trạng hiện hành** phải do bước kiểm tra độc lập xác minh.

## 15. Nguồn chân lý cho phê duyệt và audit

### 15.1. Những cách lưu approval

- Risk registry/ticketing system có workflow approval, identity, timestamp, audit trail.
- Protected environment deployment approvals.
- Pull request review với CODEOWNERS/security approver và chính sách chống tự duyệt.
- Một hệ thống policy-as-code có chứng cứ/attestation do trusted workflow ký.
- Kết hợp manifest trong Git để review nội dung và approval record ngoài Git.

Không có mô hình nào tự an toàn nếu người yêu cầu có thể **sửa manifest và giả lập danh tính approver** trong cùng nhánh code mà gate tin ngay.

### 15.2. Các quy tắc xác minh

1. Requester và approver là **hai principal khác nhau** theo hệ thống định danh.
2. Approver thuộc nhóm/chức danh được phép theo loại tài sản và risk tier.
3. Quyết định còn hiệu lực, không bị revoke, chưa hết hạn.
4. Approval record ràng buộc **chính xác exception ID, version/digest, scope và expiry**.
5. Không cho PR thay thế fingerprint/expiry mà dùng lại một approval cũ.
6. Tài khoản bot hoặc CI token không được tự giả là risk owner nếu không có thiết kế authority rõ.
7. Lưu audit không thể bị người yêu cầu xóa/sửa đơn phương.
8. Mọi thay đổi scope, mitigation hoặc thời hạn kích hoạt **reapproval**.

### 15.3. Giới hạn của PR review

Một comment “LGTM” trong PR không tự chứng minh người review **được ủy quyền chấp nhận rủi ro của khách hàng**. Tổ chức cần quy định rõ khi nào đủ code review và khi nào cần risk owner/security approval riêng.

## 16. Ngoại lệ cho Semgrep: phải hẹp hơn một rule toàn repository

Semgrep thường phát cảnh báo dựa trên pattern hoặc phân tích sâu hơn theo rule/product configuration. Đánh giá ngoại lệ nên theo:

- Rule ID và phiên bản rulepack.
- File/component chính xác, sink/source và call path liên quan.
- Finding fingerprint hoặc khả năng match ổn định.
- Build và code branch chứa finding.
- Lý do FP/risk accepted và thời hạn.
- Ảnh hưởng tới những findings mới cùng rule.

### 16.1. Vì sao suppress trong source là lựa chọn nhạy cảm?

Một comment suppression gần dòng code có thể phù hợp với **false positive đã xác minh** hoặc ngoại lệ được quản lý chặt. Nhưng nó có thể tồn tại rất lâu, không có expiry và vượt qua review nếu policy không theo dõi.

```java
// KHÔNG NÊN DÙNG NHƯ CƠ CHẾ CHẤP NHẬN RỦI RO TỰ ĐỘNG:
// nosemgrep: java.lang.security.audit.sql-injection
String sql = "SELECT * FROM orders WHERE id = '" + id + "'";
```

Comment này chỉ minh họa **nguy cơ suppress một cảnh báo có thể thật**; không được copy vào code production để cho qua gate. Cách tốt hơn cho finding thật chưa sửa là lưu **exception trong registry có TTL/phê duyệt**, tiếp tục thu scan output và giữ code cần sửa hiển thị.

### 16.2. Trường hợp FP thật

Ví dụ rule báo “secret in source” vì một chuỗi sentinel kiểm thử không có giá trị truy cập bất kỳ hệ thống nào. Sau khi reviewer kiểm tra provenance, owner và policy, có thể đưa ra quyết định FP đúng **chính xác instance**, có reason/audit; không suppress cả thư mục secrets hoặc toàn bộ rule. Nếu pattern sentinel mới xuất hiện ở file khác, nó vẫn phải được phân tích độc lập.

## 17. Ngoại lệ cho CodeQL: bảo toàn tính truy vết của data flow

CodeQL findings có thể chứa đường source → propagation → sink cùng rule ID và location. Một exception hợp lý cần giữ:

- Query ID/rule, version query pack khi có.
- Source không tin cậy, sink nhạy cảm và data-flow path quan trọng.
- Artifact/commit liên quan.
- Tài sản/runtime exposure đang được đánh giá.
- Fingerprint/ID ổn định từ result processing, với xử lý biến động line numbers.
- Review của người hiểu model/query và business policy.

### 17.1. Không đồng nhất không tái hiện với FP

Nếu CodeQL tìm đường dữ liệu đi tới SQL sink nhưng DAST chưa tới được vì ZAP mất token, đó là **DAST NOT_COVERED**, không đủ để loại bỏ SAST finding. Nếu WAF chặn request, ghi **mitigation có hiệu lực cho case thử** và tiếp tục sửa code; không sửa nhãn CodeQL thành false positive chỉ vì HTTP 403.

### 17.2. Query/config đổi có thể ảnh hưởng mapping

Một lần nâng query pack có thể làm fingerprint khác, tách/gộp paths, sửa severity hoặc cho thêm nguồn. Policy engine không được tự match mọi finding mới theo tên rule. Với những finding không match chính xác ngoại lệ cũ, **yêu cầu triage/approval mới** theo policy.

## 18. Ngoại lệ cho ZAP/DAST: phân biệt rule alert và bằng chứng kiểm thử

ZAP có thể báo các vấn đề về HTTP headers, cookie policy, phản chiếu input và các dạng runtime signal. Ngoại lệ cho một alert phải có:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| ZAP plugin/rule | `Cookie Without HttpOnly Flag` | Loại tín hiệu cần triage. |
| Target environment | `staging` | Không mặc định áp cho production. |
| URL/method/cookie/param | `GET /preferences`, `theme` | Nhắm đúng instance. |
| Evidence HTTP | `Set-Cookie` đã redacted | Cho thấy vấn đề nào thực sự được tool nhìn thấy. |
| Policy rationale | Cookie chứa preference, không có session secret | Có thể chứng minh FP theo ngữ cảnh. |
| Owner | Team web/gateway/IdP | Ai kiểm soát nơi phát response. |
| Time/approval | Với waiver risk, có expiry/approver | Phân biệt triage FP với chấp nhận rủi ro thật. |

### 18.1. Một vấn đề trên nhiều URL

Một alert “Missing CSP” có thể xuất hiện trên HTML login và trên response JSON API. Không nên suppress toàn host vì trong khi JSON response có bối cảnh khác, HTML login có thể cần CSP theo chính sách. Review phải xét **response Content-Type, nguồn phát header, path và rule instance**.

### 18.2. Scanner không bao phủ không được miễn trừ bằng suppression

Nếu ZAP trả `401`/`302` cho mọi protected endpoint, không có evidence rằng scanner đã kiểm thử logic sau authentication. Một ngoại lệ “ZAP has no High alerts” **không giải quyết** coverage gap đó. Cần sửa auth context, test harness hoặc có luồng kiểm thử thay thế được phê duyệt; nếu bắt buộc không đạt, gate phải giữ trạng thái chưa đạt.

## 19. Ngoại lệ cho thiếu coverage: quy trình riêng, không giả PASS

Đôi khi một operation **không thể active-scan an toàn** vì tạo lệnh thanh toán, gửi email hàng loạt hoặc xóa dữ liệu. Đây không phải “false positive của scanner”. Cần một quy trình quyết định **coverage waiver** riêng:

1. Chỉ ra operation/role/state bị thiếu, vì sao không thể scan trong môi trường hiện tại.
2. Mô tả **rủi ro của việc không có bằng chứng** và những rủi ro side effect của active scan.
3. Xác định test thay thế (unit/integration/contract/API tests trên sandbox) và điều nó bao phủ.
4. Có owner/test plan và deadline tạo fixture/mocks/cleanup.
5. Risk owner và security assurance reviewer phê duyệt phạm vi release nếu policy cho phép.
6. Báo cáo công khai trạng thái **PARTIAL_COVERAGE_WITH_APPROVED_WAIVER**, không gọi full coverage.
7. Không sử dụng coverage waiver để chấp nhận một **verified security issue** mà không có risk acceptance riêng.

### 19.1. Ví dụ

```text
Operation: POST /api/v1/payments
Problem: active scan có nguy cơ tạo giao dịch và webhook thật
Coverage hiện tại: contract tests + authorization unit tests trên sandbox
Chưa bao phủ: end-to-end negative cases qua payment gateway
Waiver: phạm vi staging, 7 ngày, có owner/phê duyệt
Kế hoạch: mock gateway, tạo cleanup ledger, kiểm thử hồi quy
Release report: PARTIAL_COVERAGE, không tuyên bố "tested all"
```

**Đây là giả định học tập**, không có chuẩn thời hạn 7 ngày áp dụng cho mọi hệ thống.

## 20. Bộ kiểm tra policy: hiệu lực ngoại lệ phải được xác định bằng máy

Một gate có thể đánh giá ngoại lệ theo tuần tự:

```mermaid
flowchart TD
    A["Nhận scanner results + build + coverage"] --> B{"Scan health/coverage bắt buộc đạt?"}
    B -- "Không" --> C["BLOCK / separate coverage waiver review"]
    B -- "Có" --> D["Đối chiếu findings với exception registry"]
    D --> E{"Finding khớp chính xác phạm vi?"}
    E -- "Không" --> F["Áp policy gốc: block/review"]
    E -- "Có" --> G{"Approval hợp lệ, đúng authority?"}
    G -- "Không" --> H["BLOCK_INVALID_EXCEPTION"]
    G -- "Có" --> I{"Giờ UTC < expires_at?"}
    I -- "Không" --> J["BLOCK_EXPIRED_EXCEPTION"]
    I -- "Có" --> K{"Mitigation và điều kiện còn đúng?"}
    K -- "Không" --> L["REVOKE / REVIEW_REQUIRED"]
    K -- "Có" --> M["PASS_WITH_EXCEPTION + evidence"]
```

Không được áp ngoại lệ cho một **finding mới không match** chỉ vì cùng rule và severity. Không được cho ngoại lệ finding riêng vượt qua **lỗi scanner execution** trừ khi có một quy trình coverage waiver độc lập đáp ứng policy.

### 20.1. Thuật toán minh họa (offline)

```javascript
// Pseudocode minh họa policy gate, không phải SDK/CI tool hoàn chỉnh.
// Các trường isApproved, scopeMatch và controlsVerified chỉ được true
// sau khi kiểm tra nguồn registry và logs đáng tin cậy phía server.
function evaluateException(finding, exception, nowMs) {
  if (!exception || exception.status !== "ACTIVE") {
    return "NO_VALID_EXCEPTION";
  }
  if (!exception.isApproved || !exception.approvalAuthorityVerified) {
    return "BLOCK_UNAPPROVED_EXCEPTION";
  }
  if (!exception.scopeMatch || exception.fingerprint !== finding.fingerprint) {
    return "NO_MATCH"; // Finding mới vẫn chịu gate gốc.
  }
  if (exception.revoked || !exception.controlsVerified) {
    return "REVIEW_OR_BLOCK";
  }

  const effective = Date.parse(exception.effective_at);
  const expiry = Date.parse(exception.expires_at);
  if (!Number.isFinite(effective) || !Number.isFinite(expiry)) {
    return "BLOCK_INVALID_TIMESTAMP";
  }
  if (effective >= expiry || nowMs < effective || nowMs >= expiry) {
    return "BLOCK_INACTIVE_OR_EXPIRED";
  }
  return "APPROVED_TIME_BOUND_EXCEPTION";
}

// Scan health và required coverage phải được kiểm tra TRƯỚC hàm này.
// Không dùng Date.parse hay boolean lấy trực tiếp từ YAML untrusted
// làm bằng chứng phê duyệt/mitigation trong hệ thống thực.
```

### 20.2. Những điều một hàm đơn giản còn thiếu

- Verify approval record thật với trusted identity service/risk registry.
- Xác minh risk tier và giới hạn TTL theo policy.
- Kiểm tra source/tool/rule/component/environment/build và change triggers.
- Xác minh latest mitigation attestation ở đúng deployment.
- Ngăn sửa dữ liệu ngoại lệ từ untrusted branch/artifact.
- Ghi audit quyết định và link tới exceptions đã dùng.
- Chống time-of-check/time-of-use khi release xảy ra sau gate.
- Xác định rõ khi nào một finding đã được fix và phải tự đóng exception.

Vì vậy đây là **mô hình giải thích**, không phải code an toàn để chèn trực tiếp vào pipeline production.

## 21. Thiết kế tích hợp vào GitHub Actions/GitLab CI

### 21.1. Tách job quét khỏi job quyết định

```mermaid
flowchart LR
    SRC["PR / protected commit"] --> SAST["Semgrep + CodeQL results"]
    DEPLOY["Approved staging build"] --> DAST["ZAP + API tests"]
    SAST --> POLICY["Trusted gate evaluator"]
    DAST --> POLICY
    REG["Exception registry + trusted approvals"] --> POLICY
    POL["Versioned policy + risk thresholds"] --> POLICY
    POLICY --> OUT{"Gate decision"}
    OUT --> PASS["PASS / PASS_WITH_EXCEPTION"]
    OUT --> BLOCK["BLOCK / REVIEW"]
    PASS --> RELEASE["Protected release approval"]
```

**Không cho untrusted PR sửa cấu hình evaluator, threshold hoặc registry đang áp trong chính job bảo mật đặc quyền.** Nếu security policies được version hóa trong Git, cần protected branch/CODEOWNERS và nguồn artifacts đáng tin; approval record vẫn phải có danh tính và điều kiện độc lập.

### 21.2. Ví dụ job gate mang tính cấu trúc

```yaml
# GitHub Actions fragment mang tính minh họa, không copy-run:
# 'policy-evaluator' là công cụ giả định của tổ chức.
permissions:
  contents: read

jobs:
  security-gate:
    runs-on: ubuntu-latest
    environment: security-gate-protected
    steps:
      - name: Verify inputs and evaluate policies
        run: |
          policy-evaluator \
            --sast-result "$SAST_RESULT" \
            --dast-result "$DAST_RESULT" \
            --coverage "$COVERAGE_RESULT" \
            --exception-registry "$TRUSTED_REGISTRY_REF" \
            --fail-closed \
            --output gate-decision.json
```

Đây **không phải workflow chạy được ngay**: những biến, kết quả, registry, quyền truy cập và evaluator phải được team định nghĩa. Job phải dựa trên artifact có provenance/digest xác nhận, không nhận đường dẫn tùy ý từ input PR rồi thực thi nội dung. Một kết quả `PASS_WITH_EXCEPTION` phải có danh sách exception IDs, scope, owner và expiry trong output.

### 21.3. Vì sao không dùng `continue-on-error: true` cho toàn bộ scanner?

Đặt `continue-on-error: true` một cách thiếu kiểm soát có thể khiến pipeline tiếp tục sau lỗi quét hoặc phát hiện. Nếu có nhu cầu tách **collect results** và **policy evaluation**, phải giữ raw exit status, scan health, findings và coverage một cách đáng tin rồi cho **trusted evaluator** quyết định. Không được dùng “job xanh” do ignore exit code làm bằng chứng chất lượng.

### 21.4. GitLab và Jenkins áp dụng cùng nguyên tắc

Đối với GitLab CI, Jenkins hoặc hệ thống khác, dùng protected variables, approval gates, runner isolation, security policy và immutable artifacts tương ứng. Không phụ thuộc vào tên cú pháp; trọng tâm là **một job có quyền đọc kết quả không được tự cấp quyền chấp nhận rủi ro**, và approval không thể được giả bằng dữ liệu do requester kiểm soát.

## 22. Làm sao ngăn bypass ngoại lệ bằng pull request?

Một số đường bypass cần thiết kế chặn ngay:

| Đường bypass | Biện pháp |
|---|---|
| PR sửa `expires_at` trực tiếp | Trusted evaluator ràng buộc approval vào version/digest; thay đổi phải reapprove. |
| PR thay rule ID thành wildcard | Validate schema/allowlist; reject broad scope theo policy. |
| PR thêm tên approver giả | Đối chiếu identity/approval record từ trusted platform. |
| PR sửa script để trả PASS | Chạy gate từ protected source/artifact độc lập với PR. |
| PR xóa file exception để che issue | Scan findings vẫn phải tồn tại; không cho thiếu registry thành PASS. |
| PR giả scanner success với empty report | Verify tool completion/coverage/provenance và output schema. |
| PR chỉnh severity trong SARIF/JSON | Không tin severity từ artifact không xác minh; dựa nguồn scanner đáng tin + policy. |
| PR tái dùng approval cho finding khác | Bind decision đến fingerprint/scope/version. |
| PR nhét script vào comment/evidence | Coi text/evidence là dữ liệu, không chạy shell/eval. |
| DAST job dùng report từ untrusted artifact | Kiểm chứng provenance, permissions và cách ly runner/source. |

Một workflow có `permissions: contents: read` vẫn có thể bị thao túng nếu **policy logic lấy từ branch PR** được quyền quyết định pass/fail. Least privilege bao gồm cả **quyền thay đổi quy tắc ra quyết định**.

## 23. Emergency exception: break-glass không phải mặc định

Có tình huống khẩn cấp như bản vá khắc phục gián đoạn đang ảnh hưởng người dùng, nhưng một gate chặn vì một finding chưa kịp sửa. Khi đó có thể cần **break-glass**; đây là quy trình riêng với mức kiểm soát cao hơn, không phải nút “skip security”.

Một phương án governance có thể yêu cầu:

1. Incident/change ID và lý do khách quan không thể trì hoãn.
2. Phân tích tác động của việc không release so với rủi ro security còn lại.
3. Phạm vi release và finding/coverage nghĩa vụ cụ thể.
4. Biện pháp tạm thời để giảm exposure; điều kiện rollback.
5. Hai cấp phê duyệt hoặc risk owner có thẩm quyền theo mức nguy cơ.
6. TTL **rất ngắn** theo chính sách, không vượt quy định.
7. Audit và thông báo cho nhóm trực/on-call.
8. Post-release verification và bắt buộc post-incident review.
9. Fix plan đã được gán owner và thời hạn cụ thể.
10. Tự động thu hồi break-glass sau hạn hoặc khi điều kiện thay đổi.

### 23.1. Những trường hợp không nên dùng ngoại lệ thường kỳ

- Verified lỗ hổng nghiêm trọng đang có dấu hiệu bị khai thác, chưa có mitigation chấp nhận được.
- Không có bằng chứng ứng dụng đã được scan vì tool luôn lỗi/mất auth.
- Không biết asset/owner của finding nhưng muốn skip cho kịp lịch.
- Mở rộng scope tới production/tenant khác khi chỉ có phê duyệt cho staging.
- Phê duyệt bị giả, reviewer không đủ thẩm quyền hoặc không có audit.

Quyết định release trong tình huống khẩn cần tuân thủ **risk policy và incident governance** của tổ chức; người viết pipeline không tự thay thế thẩm quyền đó.

## 24. Ngoại lệ và việc xử lý finding mới sau bản release

Ví dụ: E-17 cho SQL sink trong LegacyImport đã được phê duyệt đến thứ Hai. Thứ Bảy, developer thêm một controller khác có cùng rule SQLi.

| Tình huống | Có dùng E-17? | Lý do |
|---|---|---|
| Cùng finding cũ, scope/build vẫn phù hợp, controls còn đúng, chưa hết hạn | Có thể có. | Đúng chính sách/điều kiện được duyệt. |
| Finding SQLi mới ở controller khác | **Không.** | Fingerprint/entrypoint khác. |
| Cùng file nhưng thay method tạo sink khác | Không mặc định. | Phải đánh giá lại data flow/fingerprint. |
| Gateway mở route từ partner sang public | **Không giữ nguyên.** | Exposure tăng, approval cũ hết ngữ cảnh. |
| WAF control bị disable | **Thu hồi/đánh giá lại.** | Điều kiện mitigation không còn. |
| Tool đổi rule pack và gộp findings | Review. | Không gộp match bằng rule name duy nhất. |
| Finding cũ được sửa và regression PASS | Đóng E-17. | Không cần giữ bypass đang hoạt động. |
| Đúng thời điểm hết hạn `now >= expires_at` | **Không.** | Hết hiệu lực theo chính sách. |

### 24.1. Chặn “tái sinh dưới tên mới”

Một số scan tool cho fingerprint mới sau refactor. Đừng tự biến finding có ID mới thành **mặc định BLOCK vĩnh viễn** nếu đã chứng minh cùng root cause và approval vẫn trong scope; cũng đừng auto-approve chỉ vì giống tên. Workflow nên hỗ trợ **manual remapping có audit**, xác nhận bằng source/sink, reviewer và policy.

## 25. Theo dõi, dashboard và báo cáo release

### 25.1. Báo cáo gate cần nói rõ gì?

Một báo cáo gợi ý:

```text
Build: orders-demo-17
Gate state: PASS_WITH_APPROVED_EXCEPTION

Verified findings: 1
  - SEC-F-101 / SQL sink / legacy import
    exception: SEC-EXC-017
    expires: 2026-12-14T12:00:00Z
    owner: team-orders
    mitigation: verified in staging
    remediation ticket: SEC-421

New unwaived findings: 0
Scan errors: 0
Required coverage gaps: 0
Exceptions expiring soon: 1
Scope: staging / documented operations and user roles
```

Dữ liệu là **ví dụ**. Nếu release production, không dùng một report staging làm bằng chứng đã test production trừ khi policy chỉ rõ loại bằng chứng chấp nhận được và các khác biệt môi trường đã review.

### 25.2. KPI hữu ích

| Chỉ số | Cần đo | Điều phải tránh |
|---|---|---|
| Active exceptions | Số ngoại lệ đang có hiệu lực theo risk tier/service. | Dùng tổng số giảm để tuyên bố bảo mật tốt lên nếu gate bị tắt. |
| Expired exceptions | Ngoại lệ quá hạn còn gắn findings. | Tự gia hạn để giảm số expired. |
| Average/median exception age | Tuổi ngoại lệ từ lúc được duyệt. | Bỏ ngoại lệ kéo dài/lặp lại khỏi báo cáo. |
| Reapproval count | Số lần gia hạn/sửa scope. | Đánh đồng mỗi gia hạn là rủi ro đã giảm. |
| Risk-weighted debt | Rủi ro còn lại theo asset/exposure/impact. | Chỉ đếm severity thô không xét context. |
| Remediation within promised time | Tỷ lệ sửa đúng hạn và regression PASS. | Đóng ticket khi chỉ suppress warning. |
| Scanner health/coverage | Độ tin cậy của bằng chứng đang bảo vệ gate. | Coi job xanh vì không chạy scanner là cải tiến. |
| Mitigation drift | Tỷ lệ control thay đổi làm exception phải thu hồi. | Xem WAF enabled là đủ mà không test. |

### 25.3. Nhắc trước hạn có ích khi có hành động cụ thể

Có thể gửi thông báo cho owner và approver trước expiry, kèm ID, finding, risk, mitigation, fix ETA và đường yêu cầu review. **Thông báo không tạo phê duyệt mới**; khi hết hạn, gate phải phản ánh trạng thái thực.

## 26. Kịch bản thực hành A: FP cookie hay waiver thật?

Một ZAP finding Medium xuất hiện trên response:

```http
HTTP/1.1 200 OK
Set-Cookie: preferred-theme=dark; Secure; Path=/; SameSite=Lax
Set-Cookie: __Host-session=<redacted>; Secure; HttpOnly; Path=/; SameSite=Lax
```

Rule nói cookie `preferred-theme` thiếu HttpOnly. Chủ sở hữu giải thích frontend cần JavaScript đọc giá trị dark/light và cookie **không chứa bí mật, không dùng xác thực hoặc CSRF token**.

### 26.1. Triage đúng

1. Kiểm tra **cookie được alert trỏ tới**; không gộp hai `Set-Cookie`.
2. Kiểm tra code/traffic mục đích `preferred-theme`.
3. Xác minh cookie session riêng có policy flags đúng.
4. Xem policy có cấm mọi cookie không HttpOnly hay chỉ cookie nhạy cảm.
5. Nếu detector cảnh báo không phù hợp policy trên **instance cụ thể**, ghi FP/accepted configuration theo quy định với evidence.
6. Nếu cookie chứa giá trị nhạy cảm khác trong flow khác, cần review riêng.
7. Không tạo **risk acceptance High không cần thiết** khi vấn đề chỉ là rule áp quá rộng; cũng không suppress cookie session cùng host.

### 26.2. Điểm học

Đây có thể là một **triage FP có kiểm soát**, không phải luôn cần temporary waiver. Nếu policy thực sự yêu cầu tất cả cookies đều HttpOnly, team phải thảo luận điều chỉnh kiến trúc/policy và xác minh UX; không mặc định giải quyết bằng suppression.

## 27. Kịch bản thực hành B: finding SQLi còn thật nhưng fix chưa kịp

### 27.1. Tình huống

CodeQL cho thấy dữ liệu từ job import của partner có thể được nối vào SQL. SAST xác nhận code ở bản deploy staging, nhưng DAST mới quan sát **403 từ WAF**, chưa chứng minh nhánh SQL đã chạy. Team cần phát hành một thay đổi UI độc lập trước khi sửa module import.

Yêu cầu waiver hợp lý có thể nêu:

- Affected component/entrypoint/fingerprint cụ thể.
- Risk đã được reviewer đánh giá dựa trên source, quyền DB và exposure.
- Partner-only route và DB role giới hạn đã được kiểm tra.
- Có phương án tạm **tắt import** nếu WAF hoặc route policy thay đổi.
- Ticket sửa parameterized query với owner, test hồi quy và ETA.
- Expiry ngắn, risk owner và security reviewer đã phê duyệt.
- Gate **không** miễn trừ findings mới, scanner errors và các coverage obligations khác.

### 27.2. Tại sao không ghi FP?

Vì `403` từ WAF không chứng minh code SQL an toàn. Có thể lựa chọn **chặn release** nếu impact không chấp nhận được, hoặc áp ngoại lệ đã được phê duyệt theo risk policy; nhưng không được thay đổi sự thật rằng **finding còn tồn tại/chưa sửa**.

### 27.3. Khi nào phải hủy ngoại lệ?

- Route import được mở cho user thường.
- DB role được nâng quyền.
- WAF rule bị tắt hoặc scan có bằng chứng impact cao hơn.
- Build thay đổi luồng dữ liệu hoặc có CVE/incident liên quan.
- Hết `expires_at`.
- Bản sửa đã được triển khai với test xác minh đạt.

## 28. Kịch bản thực hành C: DAST lỗi xác thực nhưng release gấp

ZAP đã được cấu hình user A/B, nhưng token hết hạn sau 15 phút. 70% các request tiếp theo trả `401` và không đi vào handler. Báo cáo không có alert High. Nhóm muốn tạo ngoại lệ:

```text
reason: "DAST returned no high alerts, approve release."
duration: 30 days
scope: all endpoints
```

Đề xuất này **không hợp lệ** vì thiếu bằng chứng test cho phần lớn API và scope quá rộng.

### 28.1. Cách xử lý phù hợp

1. Ghi `AUTH_NOT_READY` và `REQUIRED_COVERAGE_MISSING`.
2. Sửa session/token refresh của test harness hoặc chia scan thành những phiên có auth hợp lệ.
3. Chạy smoke với endpoint có kiểm tra **đúng principal**, không chỉ HTTP 200.
4. Chạy lại những role/endpoint bị thiếu.
5. Nếu thật sự không thể, đánh giá **coverage waiver riêng** có phạm vi nhỏ, lý do, test thay thế, approval và deadline theo chính sách.
6. Không đổi kết quả “chưa test” thành “không có lỗ hổng”.

Một pipeline có thể phân loại **NO_VERIFIED_FINDINGS_IN_OBSERVED_TRAFFIC** nhưng vẫn **BLOCK_REQUIRED_COVERAGE_MISSING**; hai sự thật không mâu thuẫn.

## 29. Bài thực hành: thiết kế quy trình phê duyệt

### 29.1. Đề bài

Một nhóm có bốn yêu cầu:

| ID | Yêu cầu | Bằng chứng | Vấn đề |
|---|---|---|---|
| E-101 | Suppress Semgrep rule cookie trên `theme` | Cookie không nhạy, JS cần đọc, session cookie khác. | Có thể là FP có scope. |
| E-102 | Bỏ qua CodeQL SQLi ở import worker trong 14 ngày | Code hiện có, WAF và DB permission đã review, fix đang mở. | Risk acceptance tạm thời. |
| E-103 | Tắt toàn bộ ZAP gate vì token hết hạn | 70% response 401. | Scan/coverage error, không phải finding waiver. |
| E-104 | Cho qua BOLA đã tái hiện trên public API | Customer B nhận đơn A từ fixture. | Verified unauthorized disclosure. |

### 29.2. Nhiệm vụ

1. Phân loại từng yêu cầu: FP, valid risk waiver, coverage problem hoặc finding phải ưu tiên khắc phục.
2. Với E-102, liệt kê **ít nhất mười trường** của hồ sơ ngoại lệ.
3. Chỉ ra hai người không được phép là cùng principal trong quy trình approve.
4. Thiết kế chính sách xác minh approval chống sửa `expires_at` từ PR.
5. Xác định khi nào E-102 bị revoke trước expiry.
6. Nếu nâng phiên bản CodeQL và fingerprint thay đổi, gate nên phản ứng ra sao?
7. Với E-103, đề xuất một test thay thế an toàn và cách báo cáo coverage.
8. Với E-104, khi nào phải block thay vì chấp nhận risk waiver?
9. Lập một dashboard showing exceptions active, expired, expiring soon và findings mới.
10. Nêu một positive control và một negative control để kiểm tra policy evaluator.

### 29.3. Gợi ý đáp án

| ID | Cách xử lý |
|---|---|
| E-101 | Review bằng chứng, có thể ghi FP đúng rule/instance; không suppress cookie session. |
| E-102 | Nếu policy cho phép, cần TTL rõ, approval độc lập, scope hẹp, mitigation và ticket fix; finding vẫn hiện trên report. |
| E-103 | Sửa auth/harness hoặc coverage waiver riêng có kiểm soát; không nhận “0 alerts” làm PASS. |
| E-104 | Verified BOLA trên public API là rủi ro cao; thường cần fix/giảm exposure khẩn, không dùng ngoại lệ thường kỳ để che lỗ hổng. |

**Positive control**: một exception hợp lệ, còn hạn, đúng fingerprint, mitigation còn hiệu lực và approval registry xác nhận → gate trả `PASS_WITH_APPROVED_EXCEPTION` cho **đúng finding đó**.

**Negative control**: thay fingerprint hoặc cho thời gian chạy bằng/qua `expires_at` → finding **không còn được bypass**, gate xử lý theo policy gốc. Thêm một negative test khác: không có approval record thực → `BLOCK_UNAPPROVED_EXCEPTION` dù YAML ghi `status: APPROVED`.

## 30. Checklist trước khi cho phép ngoại lệ

| Nhóm | Câu hỏi nghiệm thu |
|---|---|
| **Phân loại** | Đây là FP, valid finding, risk acceptance, scan error hay coverage gap? |
| **Source** | Tool/rule/version và source HTTP/code có đúng không? |
| **Build/environment** | Finding có trong bản release và môi trường được xem xét không? |
| **Scope** | Fingerprint, component, route, asset, role, tenant có được ràng buộc đủ hẹp? |
| **Severity/impact** | Exposure, reachability, prerequisites, CIA, blast radius đã review? |
| **Evidence** | Có nguồn minh chứng và những khoảng chưa biết được ghi rõ? |
| **Approval** | Requester khác approver; authority đã được registry xác nhận? |
| **Audit** | Approval ID/version/digest và thời điểm có thể truy vết không? |
| **Effective period** | ISO 8601 có offset/UTC, `now < expires_at`, TTL không vượt policy? |
| **Deadline** | Expiry, remediation due, review date có phân biệt? |
| **Mitigation** | Compensating controls thật sự hoạt động trên đúng môi trường không? |
| **Revocation** | Có trigger mở public route, rule thay đổi, mitigation tắt, impact tăng? |
| **Fix** | Ticket owner và test regression acceptance criteria cụ thể? |
| **Scan health** | Parser/auth/proxy/network/ruleset có chạy thành công? |
| **Coverage** | Các test bắt buộc có đạt; nếu thiếu có luồng waiver riêng không? |
| **New findings** | Fingerprint mới/rule mới vẫn chịu gate không? |
| **PR trust** | Untrusted PR không thể tự sửa evaluator, approval hoặc workflow bypass? |
| **Result labeling** | Finding còn hiển thị với `PASS_WITH_APPROVED_EXCEPTION`, không bị xóa? |
| **Notifications** | Owner/approver được nhắc trước expiry, không auto-renew? |
| **Artifacts** | Evidence đã redacted và giới hạn quyền/retention? |
| **Post-release** | Có recheck khi deploy/config/role/asset thay đổi? |
| **Closure** | Sau sửa có positive/negative regression, exception được đóng sớm? |

## 31. Tổng kết

**Ngoại lệ tạm thời là một quyết định quản lý rủi ro có điều kiện, không phải cách tắt security scanner**. Trong cổng chất lượng, phải tách **finding đã xác minh**, **false positive**, **scanner error** và **chưa đủ coverage** trước khi quyết định điều gì có thể được miễn trừ. Với finding thật chưa sửa, ngoại lệ cần giới hạn đúng **rule/fingerprint/asset/build/role**, nêu mitigation, owner, kế hoạch sửa, phê duyệt đáng tin và thời điểm hết hạn có múi giờ rõ. Hết hạn hoặc điều kiện thay đổi thì gate phải đánh giá lại, không tự cho qua.

Trong module **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** cung cấp bằng chứng từ mã nguồn, còn **OWASP ZAP và API tests** hỗ trợ xác minh runtime. Ngoại lệ không được làm mất dấu những bằng chứng đó, không biến WAF `403` thành chứng minh lỗi code đã hết, và không biến ZAP `401` do token hết hạn thành “0 lỗ hổng”. **Policy engine** phải kiểm tra nguồn phê duyệt độc lập, scope chính xác, TTL, mitigation và scan health; đồng thời lưu một báo cáo minh bạch như **PASS_WITH_APPROVED_EXCEPTION** thay vì xóa finding.

Khi ngoại lệ có **hạn ngắn, phê duyệt đúng thẩm quyền, trigger thu hồi, kiểm toán và regression tests trong CI/CD**, đội phát triển có thể quản lý những rủi ro chưa thể sửa tức thời mà không đánh mất ý nghĩa của cổng chất lượng: **giúp phát hành dựa trên bằng chứng và trách nhiệm, không dựa trên một nút bỏ qua cảnh báo**.
