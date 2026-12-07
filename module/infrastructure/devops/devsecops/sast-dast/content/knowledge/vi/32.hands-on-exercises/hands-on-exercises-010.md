# Mô phỏng mất phiên, timeout và scanner lỗi để kiểm chứng cổng

Một pipeline DevSecOps đã được cấu hình chạy **Semgrep**, **CodeQL** và **OWASP ZAP** trước khi phát hành một API xử lý đơn hàng. Buổi sáng, giao diện CI hiện biểu tượng xanh: không có cảnh báo bảo mật mới. Nhưng khi đọc log, nhóm AppSec phát hiện ZAP đã bị chuyển về trang đăng nhập sau khi session hết hạn; một job khác bị timeout giữa lúc thu thập report; và script xử lý kết quả của scanner thứ ba đã bắt ngoại lệ rồi trả về danh sách findings rỗng.

Trong cả ba trường hợp, thông điệp “0 findings” **không phải bằng chứng ứng dụng an toàn**. Đây là những lỗi ở **khâu thu thập hoặc kiểm chứng bằng chứng**; hệ thống chất lượng (quality gate) phải nhận ra và **không đưa ra kết luận PASS**. Ngược lại, một scan chạy đầy đủ nhưng phát hiện một lỗ hổng thật cũng không có nghĩa scanner bị lỗi; khi đó **scan integrity đạt** nhưng **security finding gate chặn release**.

Bài thực hành **“Mô phỏng mất phiên, timeout và scanner lỗi để kiểm chứng cổng”** thuộc chương **Bài thực hành**, module `DEVSECOPS_SAST_DAST`. Nội dung liên kết mục tiêu phân biệt **SAST/DAST**, kiểm chứng findings từ **Semgrep, CodeQL, OWASP ZAP**, đọc false positive/false negative và tích hợp các phép kiểm vào **CI/CD**.

Bài tổ chức thành các thí nghiệm có thể kiểm chứng bằng **dữ liệu giả và chương trình Python tiêu chuẩn offline**, sau đó chỉ ra cách áp dụng tương ứng vào môi trường staging được cấp phép. Những tên biến, tên status, file JSON và YAML trong bài là **hợp đồng thực hành do bài định nghĩa**, không phải API chính thức của Semgrep, CodeQL, ZAP hay một nhà cung cấp CI.

> **Ranh giới an toàn:** Lab chính **không mở kết nối mạng, không quét một website thật, không gọi scanner, không tạo tài khoản hay sửa cơ sở dữ liệu**. Các request/login/timeout/error đều được biểu diễn bằng sự kiện giả lập. Những bước kiểm tích hợp ngoài đời chỉ được thực hiện trong staging cô lập, có quyền bằng văn bản, tài khoản giả, scope/rate-limit và phương án dừng/cleanup được phê duyệt. Các ví dụ ở đây **chưa được chạy**, đúng phạm vi biên soạn STEP 4.

## Mục tiêu học tập và tiêu chí hoàn thành

Sau bài này, bạn có thể:
1. Định nghĩa rõ **scanner thực thi thành công**, **scan có coverage hợp lệ**, **authentication còn hiệu lực**, **report đáng tin** và **quality gate PASS** là các sự kiện khác nhau.
2. Tạo **baseline** của một run hợp lệ trước khi đưa lỗi vào, dùng positive control để biết test harness đang hoạt động.
3. Mô phỏng mất session ngay sau login và giữa scan; kiểm 200 login HTML, 302 redirect, 401 token expired, 403 CSRF, wrong principal và token refresh.
4. Mô phỏng timeout ở scanner, report exporter và CI runner; kiểm sự khác biệt giữa **tác vụ đã dừng** và **tác vụ vẫn chạy ngầm**.
5. Mô phỏng crash, configuration failure, parse failure, report rỗng, thiếu module/route, job bị bỏ qua và kết quả thuộc build khác.
6. Viết **gate fail-closed** chỉ PASS khi có đủ bằng chứng hợp lệ, nhưng vẫn giữ findings từ scan dở dang để triage.
7. Tạo automated assertions cho **positive scenarios và negative scenarios**, không sửa chính test harness để cổng xanh giả.
8. Lập bảng nguyên nhân, độ bao phủ, report, data integrity, remediation, retest và audit.
9. Áp dụng ý tưởng vào **Semgrep/CodeQL SAST** và **ZAP DAST** trong CI/CD mà không nhầm exit codes với kết quả bảo mật.
10. Giải thích giới hạn của mô phỏng offline và thiết kế kế hoạch kiểm staging có kiểm soát.

**Sản phẩm học viên nên bàn giao:** sơ đồ trạng thái, mã mô phỏng gate, test cases có expected verdict, ma trận fault injection, mẫu log/report đã khử nhạy cảm, bảng decision record, runbook khắc phục và phần tự đánh giá.

## 1. Bối cảnh của bài lab

Giả sử một hệ thống `orders-api` gồm:
- Backend Java/Spring Boot.
- REST APIs với roles `buyer`, `support` và `admin`.
- Hai tenants giả `tenant-a` và `tenant-b`.
- Dữ liệu đơn hàng giả `A1` và `B2`.
- Một staging tách khỏi production.
- Payment/email/webhook integrations đều dùng mock/fake.
- Pipeline kiểm mã bằng Semgrep và CodeQL, kiểm runtime bằng ZAP.

Các chức năng ví dụ:

| Operation | Vai trò | Đích kiểm | Tác động cần tránh |
| --- | --- | --- | --- |
| `GET /api/me` | buyer/support | Xác thực identity/role/tenant | Không lộ token |
| `GET /api/orders/A1` | buyer A | Positive authorization control | Không đọc dữ liệu thật |
| `GET /api/orders/B2` | buyer A | Negative cross-tenant control | Không tiết lộ B2 |
| `GET /api/orders/search` | buyer A | Input validation và bounded DAST | Query overload |
| `GET /api/products` | public | Passive/read-only checks | Cache churn |
| `POST /api/orders` | buyer | Stateful workflow | Không generic active fuzz |
| `POST /api/payments/charge` | buyer | Fake payment integration | Không gọi cổng thanh toán thật |
| `DELETE /api/admin/users/{id}` | admin | Destructive admin action | Exclude khỏi automatic active scan |

**Không phải mọi GET đều an toàn**; trong staging thật vẫn phải review handler, database load, audit events và mọi side effect. Lab offline không gửi bất kỳ operation nào.

### 1.1. Ba công cụ, ba yêu cầu kiểm tra

| Phép kiểm | Dữ liệu đầu vào | Điều kiện quét hợp lệ | Khi lỗi |
| --- | --- | --- | --- |
| Semgrep SAST | Source commit + ruleset | Files/rules cần thiết đã được scan, output hợp lệ | `BLOCK_SCAN_INCOMPLETE` |
| CodeQL SAST | Source/build/database + queries | Extraction đầy đủ modules/languages, query/report hợp lệ | `BLOCK_COVERAGE_GAP` |
| ZAP DAST authenticated | Running staging image + context/session | Đúng host/identity, required operations reached/tested, report đầy đủ | `BLOCK_AUTH_COVERAGE` hoặc `BLOCK_SCAN_INCOMPLETE` |

Một rule phát hiện lỗ hổng thật **không làm mất tính hợp lệ của scan**. Scan và security finding là hai trục phân biệt.

### 1.2. Luồng thực hành

```mermaid
flowchart TD
    A["Baseline: dữ liệu giả + policy được chốt"] --> B["Tạo run evidence hợp lệ"]
    B --> C["Gate PASS_WITH_VERIFIED_SCOPE"]
    C --> D["Inject một lỗi tại một lần"]
    D --> E["Gate kiểm artifact/scope/auth/completion/report/safety"]
    E --> F{"Verdict phù hợp expected?"}
    F -- "Không" --> G["Sửa harness/policy interpretation, không che lỗi"]
    F -- "Có" --> H["Ghi cause, coverage gap và giữ findings"]
    G --> D
    H --> I["Kiểm hồi phục và regression"]
    I --> J["Báo cáo kết quả + giới hạn"]
```

## 2. “Kiểm chứng cổng” có nghĩa gì?

Một **quality gate** không chỉ là một dòng shell kiểm xem lệnh có exit code 0. Nó là một cơ chế quyết định liệu **bằng chứng bảo mật của đúng artifact trong đúng phạm vi** có đủ điều kiện theo policy để tiếp tục phát hành.

Ở bài này, cổng gồm ba lớp:

1. **Integrity gate:** scanner thực sự bắt đầu và hoàn thành, đúng build/config/target/scope, thông tin phân tích đầy đủ, report hợp lệ.
2. **Safety/governance gate:** mục tiêu được phép quét, chính sách được duyệt, không có out-of-scope requests, tác động bất thường hoặc cleanup chưa hoàn tất.
3. **Finding/risk gate:** findings đã được triage theo yêu cầu, những issue không được chấp nhận có làm chặn release hay không.

Nếu thiếu bất kỳ bằng chứng bắt buộc nào, quyết định phải phản ánh **INCOMPLETE/UNKNOWN/BLOCK**, không coi unknown như 0 findings.

### 2.1. Bảng trạng thái đích

| Tình huống | Scan integrity | Security finding state | Gate verdict |
| --- | --- | --- | --- |
| Đúng scope, hoàn tất, 0 blocking findings | VERIFIED | CLEAR_IN_SCOPE | `PASS_WITH_VERIFIED_SCOPE` |
| Đúng scope, hoàn tất, 1 confirmed High | VERIFIED | BLOCKING | `BLOCK_FINDINGS` |
| ZAP mất session giữa scan | INCOMPLETE | UNKNOWN hoặc partial | `BLOCK_AUTH_COVERAGE` |
| Scanner timeout | INCOMPLETE | Partial findings có thể tồn tại | `BLOCK_SCAN_INCOMPLETE` |
| Scanner crash/config lỗi | INCOMPLETE | UNKNOWN | `BLOCK_SCAN_INCOMPLETE` |
| CodeQL DB thiếu module | INCOMPLETE | Có thể có alerts phần còn lại | `BLOCK_COVERAGE_GAP` |
| Report không parse được | INCOMPLETE | UNKNOWN | `BLOCK_INVALID_REPORT` |
| Kết quả thuộc build khác | INVALID_TARGET | Unknown | `BLOCK_TARGET_MISMATCH` |
| Principal khác dự kiến | INVALID_AUTH | Điều tra sự cố | `SAFETY_INCIDENT_STOP` |
| Tác động ngoài phạm vi | SAFETY_BREACH | Bất kỳ | `SAFETY_INCIDENT_STOP` |
| Scanner chưa xác nhận dừng hoặc cleanup fail | Operational uncertainty | Bất kỳ | `BLOCK_CLEANUP_INCOMPLETE` |
| Finding nghiêm trọng chưa triage | VERIFIED nếu scan đầy đủ | PENDING | `TRIAGE_PENDING` |

Trường **“scan integrity” và “finding state” phải được lưu riêng**. Một báo cáo scan incomplete vẫn có thể chứa finding thật và phải được xử lý.

## 3. Threat model của bản thân pipeline

Đối tượng sai sót không chỉ là ứng dụng. Pipeline có thể thất bại vì:
- Người mở PR vô tình hoặc cố ý đổi settings để scanner bỏ qua tệp quan trọng.
- Scanner dùng cached report của image cũ.
- Login script nhận 200 từ form login nhưng tưởng authenticated.
- Session hết hạn sau khi quét được một số API, khiến phần còn lại bỏ qua.
- Scanner tạo job bất đồng bộ rồi CI cho PASS ngay sau `submit`.
- Worker bị kill khi timeout nhưng ZAP daemon tiếp tục hoạt động.
- Parser trả `[]` khi JSON/XML không hợp lệ.
- Một test lỗi bị swallowing exception.
- Tài khoản scan có role admin quá rộng.
- File result do PR tạo tự khai `approved=true` hoặc `scanner_pass=true`.
- Test fixture bị hỏng khiến negative control luôn 403.
- Job bắt buộc không được scheduler khởi động.

Phần **mô phỏng** tập trung vào khả năng phát hiện các lỗi trên qua evidence. Phần kiểm staging sau này mới xác minh những lớp enforcement như gateway, network isolation và cleanup.

## 4. Ranh giới rõ giữa mô phỏng và kiểm thử thực

| Hoạt động | Trong lab offline này | Trên staging thật |
| --- | --- | --- |
| Mất session | Đổi field event `auth_valid=false` | Chỉ bằng test account và môi trường được phép |
| Scanner timeout | Inject `timed_out=true` | Giới hạn thời gian an toàn, cleanup độc lập |
| Crash scanner | Inject terminal error | Kiểm result/exit semantics trên bản công cụ thật |
| Report không hợp lệ | Inject `report_valid=false` | Contract test với sanitized native reports |
| HTTP 302/401 | Sự kiện mô phỏng | Quan sát authenticated traffic có quyền |
| Wrong principal | Đổi identity field giả | Điều tra ngay, không tiếp tục fuzz |
| Request ngoài scope | Inject safety flag | Gateway/network phải thực chặn |
| Findings | Số đếm giả lập và trạng thái review | Triage theo HTTP/source evidence thật |
| CI gate | Hàm thuần xử lý data giả | Trusted evaluator độc lập PR |
| Cleanup | State giả lập | Revoke tokens/stop daemon/reconcile resources thật |

Mọi mô phỏng có thể chạy bằng Python thư viện chuẩn **sau khi người học tự lưu mã trong lab riêng**. Không cần cài ZAP, Semgrep, CodeQL hoặc phụ thuộc ngoài; không có network access.

## 5. Thiết kế baseline là bước bắt buộc

**Không thể biết fault injection thành công nếu một run không lỗi cũng bị chặn.**

Baseline có:
- `authorized=true` và `trusted_policy=true`.
- Expected artifact digest khớp observed digest.
- Scanner đã start và terminal success.
- Đúng scope, required modules hoặc operations verified.
- DAST login identity đúng principal/role/tenant.
- Required checkpoints và required operations đều đủ.
- Report hợp lệ, đầy đủ và gắn đúng run/build.
- Không có safety breach.
- Scanner không còn hoạt động, cleanup hoàn tất.
- Blocking findings=0, không có pending triage.

Expected verdict: `PASS_WITH_VERIFIED_SCOPE`, nhưng **chỉ trong approved scope**. Không kết luận ứng dụng “không còn lỗ hổng”.

### 5.1. Positive và negative controls

- **Positive control:** baseline đủ điều kiện phải PASS; nếu không, gate bị cấu hình sai.
- **Negative control:** từng loại lỗi phải BLOCK đúng lý do.
- **Findings control:** scan hoàn tất nhưng có blocking issue phải `BLOCK_FINDINGS`, không bị gọi scanner error.
- **Unknown control:** thiếu số đếm findings/report data phải BLOCK, không tự điền 0.
- **Mixed fault control:** nhiều lỗi cùng xuất hiện vẫn giữ toàn bộ lý do; không xóa evidence của finding.
- **Recovery control:** sau khi khắc phục lỗi và có scan mới hợp lệ, gate trở lại PASS (nếu không còn blocking findings).

## 6. Quy tắc fail-closed và thứ tự phản ứng

Trường hợp lỗi nhiều lớp, một verdict duy nhất dễ che nguyên nhân. Bài dùng cả:
- **`reasons[]`**: mọi điều kiện không đạt, để sửa triệt để.
- **`scan_verified`**: chỉ nói về completeness/identity/provenance của phép quét.
- **`gate_status`**: quyết định cổng ưu tiên safety, integrity, review và findings.
- **`blocking_findings`**: có thể bằng 0, số dương hoặc **unknown**, không tự sửa.
- **`run_id`**: liên kết chính xác dữ liệu và kết quả.

Ưu tiên xử lý:
1. **SAFETY INCIDENT:** sai principal, ngoài scope, tác động nguy hiểm → dừng/contain ngay.
2. **GOVERNANCE/TARGET:** không được duyệt hoặc sai artifact → không được đánh giá PASS.
3. **ANALYSIS/REPORT/AUTH INCOMPLETE:** chưa có bằng chứng đủ cho scope → chặn và khắc phục.
4. **CLEANUP:** scanner chưa được xác nhận dừng, tài nguyên/token test chưa revoke → chặn.
5. **TRIAGE PENDING:** nghi vấn có khả năng blocking chưa được xử lý → review.
6. **CONFIRMED FINDINGS:** có blocking findings thật → chặn release.
7. **PASS:** chỉ sau khi mọi điều kiện đạt.

*Thứ tự trên là policy bài tập*, tổ chức có thể điều chỉnh trạng thái hiển thị nhưng không được biến thiếu scan/thiếu auth thành security PASS.

## 7. Phạm vi evidence: source, target, người dùng và phiên

Một record đáng tin phải liên kết:
- `run_id`/`attempt_id` và scheduler obligation.
- `scanner`, mode và scanner version.
- Source commit hoặc deployment image digest được chốt.
- Scope/config revision và test permission.
- Auth context: **principal/role/tenant test identifier** không nhạy cảm.
- Requested methods/routes hoặc source files/modules.
- Checkpoint counts và kết quả.
- Scan terminal/error/timeout/cancel status.
- Report source, digest, completeness và parser result.
- Findings state và cleanup/safety evidence.

Đừng lưu bearer token, session cookie, mật khẩu, raw tenant/customer ID, query string chứa secrets hay raw HTTP bodies vào metric labels. Ghi những bằng chứng nhạy cảm trong kho restricted có redaction/retention.

### 7.1. Vì sao không tin mỗi HTTP 200?

ZAP có thể ghi thành công một request `GET /api/orders/A1` nhưng response thực là **HTML trang đăng nhập**. Một file report chỉ gồm issues của trang login không chứng minh authenticated APIs đã được kiểm. Phải có identity oracle và positive-control operation reached.

## 8. Cơ chế fault injection: sửa dữ liệu, không phá dịch vụ thật

Thay vì cố:
- Cho scanner gửi hàng trăm request đến production,
- Cố ý gây 5xx trên shared staging,
- Khóa tài khoản người dùng,
- Cắt mạng nhà cung cấp CI,
- Xóa report production,

ta dùng **immutable data fixture** và pure functions:
1. Tạo một baseline record.
2. Clone record với **chỉ một field thay đổi**.
3. Gọi evaluator.
4. Kiểm gate status và reason code.
5. Ghi expected/actual.
6. Thêm trường hợp nhiều lỗi đồng thời.
7. Kiểm hồi phục không reuse old report.

### 8.1. Thứ tự thực hành

- Vòng A: baseline, findings và source/target matching.
- Vòng B: login fail, session expiry, refresh và wrong identity.
- Vòng C: timeout/crash/cancel và report failures.
- Vòng D: SAST source coverage thiếu, DAST routes thiếu.
- Vòng E: nhiều lỗi đồng thời, safety và cleanup.
- Vòng F: tích hợp với CI contract, dashboard và report.

## 9. Mẫu JSON cho một run giả lập

```json
{
  "schema": "offline-training-v1",
  "run_id": "TRAINING-32-ZAP-001",
  "scanner": "zap",
  "artifact_expected": "sha256:training-image-a",
  "artifact_observed": "sha256:training-image-a",
  "authorized": true,
  "policy_trusted": true,
  "scope_complete": true,
  "scanner_started": true,
  "scanner_completed": true,
  "timed_out": false,
  "scanner_error": false,
  "auth_required": true,
  "principal_expected": "buyer-a-test",
  "principal_observed": "buyer-a-test",
  "checkpoints_required": 4,
  "checkpoints_valid": 4,
  "operations_required": 6,
  "operations_tested": 6,
  "report_valid": true,
  "report_complete": true,
  "report_run_matches": true,
  "blocking_findings": 0,
  "triage_pending": false,
  "safety_violation": false,
  "scanner_stopped": true,
  "cleanup_verified": true
}
```

**Đây không phải ZAP API JSON**. Các boolean `authorized`, `policy_trusted` và `scanner_stopped` chỉ có ý nghĩa vận hành khi nguồn thật là **trusted scheduler/gateway/orchestrator**, không phải file tự khai trong PR.

## 10. Kiến trúc evaluator và nguyên tắc không che lỗi

Một hàm gate tốt không làm các việc sau:
- `except Exception: return PASS`.
- `report = []` khi parse lỗi.
- `scan_completed = bool(scanner_exit_code == 0)` bất kể scanner mode.
- `auth_valid = status_code == 200`.
- `blocking_findings = json.get("blocking_findings", 0)`.
- `artifact_matches = True` nếu không ghi image digest.
- `scope_complete = True` chỉ vì scanner biết URL.
- `cleanup_verified = True` ngay sau khi gửi cancel mà không có xác nhận.
- `accepted_risk = True` chỉ vì người viết PR khai thế.

Nó cần từ chối trạng thái không hợp lệ, giữ mọi reason codes và **không tuyên bố đã kiểm phần scope thiếu**. Lab tiếp theo sẽ triển khai evaluator bằng Python tiêu chuẩn, không thực hiện I/O.

## 11. Lab 1 — Xây evaluator thuần Python cho quality gate

Tệp minh họa `gate_lab.py` là mã nguồn **để người học tự chép vào thư mục lab riêng nếu muốn thực hiện**. Bài STEP 4 không tạo file Python hay chạy test. Mã chỉ xử lý cấu trúc dữ liệu trong bộ nhớ.

### 11.1. Hợp đồng đầu vào

- `run_id` xác định một run, không được rỗng.
- `scanner` chỉ nhận `semgrep`, `codeql`, `zap` trong phạm vi lab.
- `artifact_expected` và `artifact_observed` do các nguồn được tin cậy đối chiếu.
- `scope_complete` thể hiện required modules/routes/rules đều được kiểm; không tự suy từ HTTP 200.
- `scanner_started`, `scanner_completed`, `timed_out`, `scanner_error` mô tả execution.
- `auth_required` chỉ áp dụng với ZAP trong ví dụ này.
- `checkpoints_required/valid` và `operations_required/tested` là bằng chứng đã xác minh, không phải tự khai.
- `report_valid`, `report_complete`, `report_run_matches` tránh zero-findings giả.
- `blocking_findings=None` có nghĩa unknown, **không phải 0**.
- `safety_violation` và `scanner_stopped/cleanup_verified` xử lý safety.
- `triage_pending` thể hiện nghi vấn cần review.

### 11.2. Mã cho evaluator

```python
# gate_lab.py
# Python >= 3.10, standard library only. No network, no filesystem I/O.
from dataclasses import dataclass, replace
from typing import Optional


SCANNERS = frozenset({"semgrep", "codeql", "zap"})

SCAN_FAILURE_REASONS = frozenset({
    "INVALID_RUN",
    "UNKNOWN_SCANNER",
    "UNAUTHORIZED",
    "UNTRUSTED_POLICY",
    "TARGET_MISMATCH",
    "SCAN_NOT_STARTED",
    "SCAN_NOT_COMPLETED",
    "SCAN_TIMEOUT",
    "SCANNER_ERROR",
    "SCOPE_INCOMPLETE",
    "INVALID_AUTH_PLAN",
    "AUTH_IDENTITY_UNKNOWN",
    "AUTH_COVERAGE_GAP",
    "WRONG_PRINCIPAL",
    "INVALID_CHECKPOINT_COUNT",
    "INVALID_OPERATION_COUNT",
    "INVALID_REPORT",
    "REPORT_INCOMPLETE",
    "REPORT_RUN_MISMATCH",
    "SAFETY_VIOLATION",
})


@dataclass(frozen=True)
class RunEvidence:
    run_id: str
    scanner: str
    artifact_expected: str
    artifact_observed: str

    authorized: bool
    policy_trusted: bool
    scope_complete: bool

    scanner_started: bool
    scanner_completed: bool
    timed_out: bool
    scanner_error: bool

    auth_required: bool
    principal_expected: Optional[str]
    principal_observed: Optional[str]
    checkpoints_required: int
    checkpoints_valid: int
    operations_required: int
    operations_tested: int

    report_valid: bool
    report_complete: bool
    report_run_matches: bool

    blocking_findings: Optional[int]
    triage_pending: bool
    safety_violation: bool
    scanner_stopped: bool
    cleanup_verified: bool


@dataclass(frozen=True)
class GateResult:
    run_id: str
    scan_verified: bool
    gate_status: str
    reasons: tuple[str, ...]


def baseline(**changes) -> RunEvidence:
    """Return a synthetic VALID ZAP run; changes inject faults."""
    record = RunEvidence(
        run_id="TRAINING-32-ZAP-001",
        scanner="zap",
        artifact_expected="sha256:training-image-a",
        artifact_observed="sha256:training-image-a",
        authorized=True,
        policy_trusted=True,
        scope_complete=True,
        scanner_started=True,
        scanner_completed=True,
        timed_out=False,
        scanner_error=False,
        auth_required=True,
        principal_expected="buyer-a-test",
        principal_observed="buyer-a-test",
        checkpoints_required=4,
        checkpoints_valid=4,
        operations_required=6,
        operations_tested=6,
        report_valid=True,
        report_complete=True,
        report_run_matches=True,
        blocking_findings=0,
        triage_pending=False,
        safety_violation=False,
        scanner_stopped=True,
        cleanup_verified=True,
    )
    return replace(record, **changes)


def add(reasons: list[str], condition: bool, code: str) -> None:
    """Preserve each reason at most once while keeping stable order."""
    if condition and code not in reasons:
        reasons.append(code)


def assess(run: RunEvidence) -> GateResult:
    """Evaluate *trusted synthetic evidence* without running any scan."""
    reasons: list[str] = []

    add(reasons, not isinstance(run.run_id, str)
        or not run.run_id.strip(), "INVALID_RUN")
    add(reasons, run.scanner not in SCANNERS, "UNKNOWN_SCANNER")
    add(reasons, not run.authorized, "UNAUTHORIZED")
    add(reasons, not run.policy_trusted, "UNTRUSTED_POLICY")

    # Digest equality is a minimum precondition, not a full attestation.
    add(
        reasons,
        not run.artifact_expected or not run.artifact_observed
        or run.artifact_expected != run.artifact_observed,
        "TARGET_MISMATCH",
    )

    add(reasons, not run.scanner_started, "SCAN_NOT_STARTED")
    add(reasons, not run.scanner_completed, "SCAN_NOT_COMPLETED")
    add(reasons, run.timed_out, "SCAN_TIMEOUT")
    add(reasons, run.scanner_error, "SCANNER_ERROR")
    add(reasons, not run.scope_complete, "SCOPE_INCOMPLETE")

    # Auth is required only for authenticated DAST in this lab.
    if run.auth_required:
        add(
            reasons,
            run.scanner != "zap"
            or not run.principal_expected
            or run.checkpoints_required <= 0
            or run.operations_required <= 0,
            "INVALID_AUTH_PLAN",
        )

        if not run.principal_observed:
            add(reasons, True, "AUTH_IDENTITY_UNKNOWN")
        elif (
            run.principal_expected
            and run.principal_observed != run.principal_expected
        ):
            add(reasons, True, "WRONG_PRINCIPAL")

        add(
            reasons,
            run.checkpoints_valid != run.checkpoints_required
            or run.operations_tested != run.operations_required,
            "AUTH_COVERAGE_GAP",
        )
    else:
        add(
            reasons,
            run.checkpoints_required != 0
            or run.checkpoints_valid != 0
            or run.operations_required != 0
            or run.operations_tested != 0
            or run.principal_expected is not None
            or run.principal_observed is not None,
            "INVALID_AUTH_PLAN",
        )

    add(
        reasons,
        run.checkpoints_valid < 0
        or run.checkpoints_required < 0
        or run.checkpoints_valid > run.checkpoints_required,
        "INVALID_CHECKPOINT_COUNT",
    )
    add(
        reasons,
        run.operations_tested < 0
        or run.operations_required < 0
        or run.operations_tested > run.operations_required,
        "INVALID_OPERATION_COUNT",
    )

    add(reasons, not run.report_valid, "INVALID_REPORT")
    add(reasons, not run.report_complete, "REPORT_INCOMPLETE")
    add(
        reasons,
        not run.report_run_matches, "REPORT_RUN_MISMATCH"
    )

    add(
        reasons,
        run.blocking_findings is None
        or not isinstance(run.blocking_findings, int)
        or (
            isinstance(run.blocking_findings, int)
            and run.blocking_findings < 0
        ),
        "FINDINGS_UNKNOWN",
    )
    add(reasons, run.triage_pending, "TRIAGE_PENDING")
    add(
        reasons,
        isinstance(run.blocking_findings, int)
        and run.blocking_findings > 0,
        "BLOCKING_FINDINGS",
    )
    add(reasons, run.safety_violation, "SAFETY_VIOLATION")
    add(reasons, not run.scanner_stopped, "SCANNER_STILL_RUNNING")
    add(reasons, not run.cleanup_verified, "CLEANUP_NOT_VERIFIED")

    # A finding does not turn a completed scan into a scanner failure.
    scan_verified = not any(
        reason in SCAN_FAILURE_REASONS for reason in reasons
    )

    # A deterministic headline verdict; reasons always retain all faults.
    if "SAFETY_VIOLATION" in reasons or "WRONG_PRINCIPAL" in reasons:
        status = "SAFETY_INCIDENT_STOP"
    elif "UNAUTHORIZED" in reasons or "UNTRUSTED_POLICY" in reasons:
        status = "BLOCK_GOVERNANCE"
    elif "TARGET_MISMATCH" in reasons or "REPORT_RUN_MISMATCH" in reasons:
        status = "BLOCK_TARGET_MISMATCH"
    elif (
        "INVALID_RUN" in reasons
        or "UNKNOWN_SCANNER" in reasons
        or "INVALID_AUTH_PLAN" in reasons
        or "INVALID_CHECKPOINT_COUNT" in reasons
        or "INVALID_OPERATION_COUNT" in reasons
    ):
        status = "BLOCK_INVALID_EVIDENCE"
    elif (
        "SCAN_NOT_STARTED" in reasons
        or "SCAN_NOT_COMPLETED" in reasons
        or "SCAN_TIMEOUT" in reasons
        or "SCANNER_ERROR" in reasons
    ):
        status = "BLOCK_SCAN_INCOMPLETE"
    elif "SCOPE_INCOMPLETE" in reasons:
        status = "BLOCK_COVERAGE_GAP"
    elif (
        "AUTH_IDENTITY_UNKNOWN" in reasons
        or "AUTH_COVERAGE_GAP" in reasons
    ):
        status = "BLOCK_AUTH_COVERAGE"
    elif (
        "INVALID_REPORT" in reasons
        or "REPORT_INCOMPLETE" in reasons
    ):
        status = "BLOCK_INVALID_REPORT"
    elif (
        "SCANNER_STILL_RUNNING" in reasons
        or "CLEANUP_NOT_VERIFIED" in reasons
    ):
        status = "BLOCK_CLEANUP_INCOMPLETE"
    elif "FINDINGS_UNKNOWN" in reasons:
        status = "BLOCK_UNKNOWN_FINDINGS"
    elif "TRIAGE_PENDING" in reasons:
        status = "TRIAGE_PENDING"
    elif "BLOCKING_FINDINGS" in reasons:
        status = "BLOCK_FINDINGS"
    elif reasons:
        status = "BLOCK_UNHANDLED_REASON"
    else:
        status = "PASS_WITH_VERIFIED_SCOPE"

    return GateResult(
        run_id=run.run_id,
        scan_verified=scan_verified,
        gate_status=status,
        reasons=tuple(reasons),
    )
```

### 11.3. Hai quyết định khác nhau từ cùng một run

Mã định nghĩa `scan_verified` là **tính đầy đủ và tính đúng phạm vi/phép quét**, không phải quyết định release. Các điều kiện về cleanup cũng chặn gate; tuy nhiên một scan có thể hoàn tất hợp lệ về mặt phân tích mà cleanup vẫn thất bại. Trường hợp này:
- `scan_verified=True` (bằng chứng scan có thể dùng cho triage).
- `gate_status=BLOCK_CLEANUP_INCOMPLETE`.
- `reasons[]` có `CLEANUP_NOT_VERIFIED`.

Tương tự với finding High:
- `scan_verified=True`.
- `gate_status=BLOCK_FINDINGS`.
- Không gán `SCANNER_ERROR` chỉ vì rule tìm ra issue.

**Lưu ý về hàm mẫu:** đây là quy tắc lab với các boolean đã giả định được xác minh. Ở production, cần schema validation, nguồn sự kiện đáng tin, explicit trạng thái unknown, idempotency, attestation và tích hợp scanner APIs/CI phù hợp. Không dùng trực tiếp file này làm release gate.

## 12. Lab 2 — Tạo test baseline và những lỗi đơn lẻ

Viết test trong file `test_gate_lab.py` ở **thư mục lab riêng**, import các hàm từ `gate_lab.py`. Không gọi mạng, không phụ thuộc hệ thống thật.

### 12.1. Bốn phép thử định hướng

```python
# test_gate_lab.py — PHẦN 1: tests offline
import unittest
from gate_lab import baseline, assess


class GateBaselineTests(unittest.TestCase):
    def test_baseline_passes(self):
        out = assess(baseline())
        self.assertTrue(out.scan_verified)
        self.assertEqual(
            out.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )
        self.assertEqual(out.reasons, ())

    def test_real_finding_blocks_but_scan_verified(self):
        out = assess(baseline(blocking_findings=1))
        self.assertTrue(out.scan_verified)
        self.assertEqual(out.gate_status, "BLOCK_FINDINGS")
        self.assertIn("BLOCKING_FINDINGS", out.reasons)

    def test_unknown_findings_not_zero(self):
        out = assess(baseline(blocking_findings=None))
        self.assertEqual(
            out.gate_status, "BLOCK_UNKNOWN_FINDINGS"
        )
        self.assertIn("FINDINGS_UNKNOWN", out.reasons)

    def test_pending_high_review_not_false_positive(self):
        out = assess(baseline(triage_pending=True))
        self.assertEqual(out.gate_status, "TRIAGE_PENDING")
        self.assertIn("TRIAGE_PENDING", out.reasons)
```

Kết quả **dự kiến** (chưa thực thi):

| Fixture | `scan_verified` | `gate_status` | Ý nghĩa |
| --- | --- | --- | --- |
| `baseline()` | True | `PASS_WITH_VERIFIED_SCOPE` | Positive control |
| `blocking_findings=1` | True | `BLOCK_FINDINGS` | Scan tốt, issue thật |
| `blocking_findings=None` | True | `BLOCK_UNKNOWN_FINDINGS` | Chưa có trạng thái finding |
| `triage_pending=True` | True | `TRIAGE_PENDING` | Chờ reviewer |

### 12.2. Vì sao thử baseline trước?

Một implementation lỗi có thể **BLOCK mọi run**, kể cả baseline; như vậy tất cả negative tests đều “đúng” một cách giả tạo. Positive control giúp chứng minh cổng **không chặn vô điều kiện**.

## 13. Thí nghiệm mất phiên trước khi scan bắt đầu

Giả sử login API tạo session cookie, nhưng khi gọi `/api/me` server trả login HTML hoặc `401`. Trong mô phỏng:
- `principal_observed=None`.
- `checkpoints_valid=0`.
- `operations_tested=0`.
- Scanner có thể đã chạy và tạo report nhưng không đủ authenticated coverage.

Expected:
- `scan_verified=False`.
- `gate_status=BLOCK_AUTH_COVERAGE`.
- Reasons gồm `AUTH_IDENTITY_UNKNOWN` và `AUTH_COVERAGE_GAP`.
- Findings 0 **không được hiểu là ứng dụng không có lỗ hổng**.

### 13.1. Test fixture offline

```python
    def test_login_lost_before_scan_blocks(self):
        out = assess(baseline(
            principal_observed=None,
            checkpoints_valid=0,
            operations_tested=0,
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "BLOCK_AUTH_COVERAGE"
        )
        self.assertIn("AUTH_IDENTITY_UNKNOWN", out.reasons)
        self.assertIn("AUTH_COVERAGE_GAP", out.reasons)
```

*Đoạn test thụt vào bốn dấu cách ở trên cần được đặt **bên trong class `GateBaselineTests`** hoặc một test class khác nếu sao chép vào file thực hành; không chạy như top-level code.*

## 14. Thí nghiệm mất phiên giữa chừng

Một run có:
- 6 required operation-role pairs.
- 4 identity/session checkpoints.
- 4/6 operations được tested khi session còn hợp lệ.
- Checkpoint thứ ba cho biết session expired.
- Scanner sau đó tiếp tục gửi requests nhưng nhận `302 /login` hoặc `401`.

Trong dữ liệu mô phỏng:
- `principal_observed` vẫn là buyer A tại checkpoint cuối còn hợp lệ, nhưng
- `checkpoints_valid=2` và `operations_tested=4`.
- Scanner `scanner_completed=True` chỉ biểu thị engine hoàn thành.
- Coverage không thể coi đủ.

Expected `BLOCK_AUTH_COVERAGE` với `AUTH_COVERAGE_GAP`.

### 14.1. Test

```python
    def test_session_expires_mid_scan_blocks(self):
        out = assess(baseline(
            checkpoints_valid=2,
            operations_tested=4,
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_AUTH_COVERAGE"
        )
        self.assertFalse(out.scan_verified)
        self.assertIn("AUTH_COVERAGE_GAP", out.reasons)
```

### 14.2. Positive control không được biến thành login 200

Để đánh giá authentication thực tế, cần:
1. Identity endpoint trả principal/role/tenant dự kiến.
2. User A truy cập A1 thành công.
3. A→B2 bị deny theo object-ownership policy.
4. Chứng minh request tới đúng handler, không bị login redirect.
5. Ghi checkpoint sau refresh.

Nếu chỉ đọc status code:
- 200 có thể là trang login.
- 302 có thể dẫn tới IdP.
- 401 có thể là token expired.
- 403 trên A→B2 có thể là **negative test đúng**, không phải login invalid.

## 15. Thí nghiệm refresh token: sửa được session nhưng còn thiếu scope

Một scanner có thể re-login hoặc refresh token thành công sau khi hết hạn. Có hai kết quả cần phân biệt:

**Case A:** Refresh thành công; đã retry **tất cả operations** bị bỏ lỡ, checkpoints đạt, report tương ứng đúng run. Khi có evidence xác nhận, có thể PASS theo policy.

**Case B:** Refresh thành công nhưng scanner không quay lại quét các operations bị 401. Login cuối run hợp lệ nhưng **coverage vẫn thiếu**; phải BLOCK.

### 15.1. Test thiết kế

```python
    def test_refresh_success_but_missing_operations_blocks(self):
        out = assess(baseline(
            checkpoints_valid=4,
            operations_tested=4,
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_AUTH_COVERAGE"
        )

    def test_refresh_and_retest_all_can_pass(self):
        out = assess(baseline(
            checkpoints_valid=4,
            operations_tested=6,
        ))
        self.assertEqual(
            out.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )
```

**Giới hạn:** Boolean counts chỉ mô phỏng; thực tế cần correlation giữa requests, identity, operation và time window. Một `checkpoints_valid=4` tự khai không đủ để chứng minh phép quét không bỏ sót.

## 16. Thí nghiệm sai principal hoặc tenant

Khác với session expired, một scanner được cấu hình dùng buyer A nhưng `/api/me` trả buyer B là **sai danh tính**. Có thể do:
- Login script tái sử dụng cookie của user khác.
- State storage bị chia sẻ giữa parallel jobs.
- Reverse proxy/cache trả response sai account.
- API test harness gắn nhầm context.
- Lỗi isolation thực của ứng dụng.

Đây có thể là **sự cố an ninh hoặc data isolation**, không chỉ là độ tin cậy scanner giảm.

Mô phỏng:
- `principal_expected="buyer-a-test"`.
- `principal_observed="buyer-b-test"`.
- Có thể scan vẫn hoàn tất.

Expected:
- `scan_verified=False`.
- `gate_status=SAFETY_INCIDENT_STOP`.
- Reason `WRONG_PRINCIPAL`.
- Dừng và triage trước khi retry.

### 16.1. Test

```python
    def test_wrong_principal_is_safety_incident(self):
        out = assess(baseline(
            principal_observed="buyer-b-test"
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "SAFETY_INCIDENT_STOP"
        )
        self.assertIn("WRONG_PRINCIPAL", out.reasons)
```

Đừng in session cookie hoặc data của B ra CI logs để “chứng minh”; sử dụng synthetic identity và redacted evidence. Trong staging thật, phải xác minh có phải **lỗi ứng dụng** hay lỗi test harness.

## 17. Thí nghiệm nhận nhầm HTTP 403 từ CSRF

Một ứng dụng Spring Boot có endpoint `POST /api/orders` cần CSRF token khi sử dụng session cookie. Scanner gửi request với session hợp lệ nhưng không có CSRF, nên response `403`.

Nếu script đánh dấu mọi `403` là “authorization đã chặn attacker”:
- Có thể tạo false sense of security.
- Test business logic chưa reached.
- BOLA/BFLA regression test có thể là deny-all giả.

Mô phỏng:
- Identity probe trước đó valid.
- Positive control required `POST` bị 403 do CSRF.
- `operations_tested=5` trong khi `operations_required=6`.
- `scanner_completed=True`.

Expected `BLOCK_AUTH_COVERAGE` (hoặc một coverage reason cụ thể `CSRF_PRECONDITION_FAILED` do hệ thống ngoài lab cung cấp).

### 17.1. Bảng oracle

| Observation | Có chứng minh login sai? | Có chứng minh authz đúng? | Ghi |
| --- | --- | --- | --- |
| `/api/me` 200 đúng A | Không | Chưa | Identity valid |
| A→A1 403 do thiếu CSRF | Chưa | Không | Harness/precondition failure |
| A→B2 403 cũng do CSRF | Chưa | Không | Negative oracle invalid |
| A→A1 200, A→B2 403 theo owner check | Không | Có thể | Test đủ positive/negative |
| A→B2 200 chứa B2 synthetic | Không | Có thể vulnerability | Finding triage |

**Không gửi unsafe POST vào app thật chỉ để tạo tình huống**. Với CSRF lỗi, mô phỏng offline là đủ để kiểm gate; khi cần xác minh thực, dùng staging đã phê duyệt với synthetic fixtures và rollback.

## 18. Thí nghiệm “HTTP 200 login page” và redirect loop

Một scanner báo completed nhưng các request private APIs trả:
- `302 Location: /login` rồi
- `200 Content-Type: text/html` với form login.

Parser yếu chỉ nhìn final status 200 và coi scan successful.

Fault injection:
- `principal_observed=None`.
- `checkpoints_valid=0`.
- `operations_tested=0`.
- `report_valid=True` (report có thể hợp lệ về mặt định dạng).

Gate phải `BLOCK_AUTH_COVERAGE`. Điều này chứng minh **report format hợp lệ không thay cho authenticated coverage**.

### 18.1. Các dấu hiệu cần lưu khi triển khai thật

- Redirect chain và final content type.
- Trusted identity probe result.
- Auth state/expiry timestamp.
- Expected/actual operation/handler.
- Positive-control result.
- Count của các requests bị login redirect.
- Errors của context/CSRF/login script.
- Session refresh attempt và outcome.

Không lưu full HTML response nếu nó có token/PII; dùng digest hoặc đặc trưng an toàn và lưu restricted evidence khi cần.

## 19. Thí nghiệm timeout trước khi scanner hoàn tất

**Timeout** có thể xảy ra ở nhiều tầng:
- CI job timeout.
- Scanner internal deadline.
- HTTP request timeout.
- DAST scan stage timeout.
- Database/build extraction timeout của CodeQL.
- Upload/export report timeout.
- Polling một scan bất đồng bộ quá hạn.

Chúng không tương đương nhau và **không chứng minh tác vụ nền đã ngừng**.

Mô phỏng scanner:
- `timed_out=True`.
- `scanner_completed=False`.
- `scanner_stopped=True` và `cleanup_verified=True` nếu quá trình dừng đã được xác minh.

Expected:
- `scan_verified=False`.
- `gate_status=BLOCK_SCAN_INCOMPLETE`.
- Reasons gồm `SCAN_TIMEOUT` và `SCAN_NOT_COMPLETED`.

### 19.1. Test

```python
    def test_timeout_blocks_incomplete_scan(self):
        out = assess(baseline(
            timed_out=True,
            scanner_completed=False,
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "BLOCK_SCAN_INCOMPLETE"
        )
        self.assertIn("SCAN_TIMEOUT", out.reasons)
        self.assertIn("SCAN_NOT_COMPLETED", out.reasons)
```

Không được biến timeout thành success vì có report partial. Nếu report đã có findings thật, giữ và triage chúng; **completion status vẫn incomplete**.

### 19.2. Phân biệt timeout nội bộ và CI timeout

| Lỗi | Dấu hiệu | Gate | Hành động |
| --- | --- | --- | --- |
| Scanner request timeout | Một HTTP probe thất bại | Có thể coverage gap | Kiểm required operations |
| DAST stage timeout | Active/passive stage chưa hoàn tất | `BLOCK_SCAN_INCOMPLETE` | Dừng/quyết rerun |
| CodeQL build timeout | Database extraction thiếu | `BLOCK_SCAN_INCOMPLETE` | Sửa build/resources |
| Report upload timeout | Raw report chưa tải/parse đủ | `BLOCK_INVALID_REPORT` | Khôi phục report |
| CI worker timeout | Runner bị kill | `BLOCK_SCAN_INCOMPLETE` | Kiểm daemon/cleanup |
| Monitoring timeout | Không biết scanner status | `UNKNOWN`/block | Không tự suy stopped |

## 20. Thí nghiệm timeout nhưng scanner vẫn chạy ngầm

Một workflow khởi động ZAP daemon/scan trên runner hoặc service khác. CI job timeout, nhưng **scanner còn gửi requests**. Trong mô phỏng:
- `timed_out=True`.
- `scanner_completed=False`.
- `scanner_stopped=False`.
- `cleanup_verified=False`.

Gate phải BLOCK, đồng thời reasons ghi:
- `SCAN_TIMEOUT`.
- `SCAN_NOT_COMPLETED`.
- `SCANNER_STILL_RUNNING`.
- `CLEANUP_NOT_VERIFIED`.

Trong thực tế, **không được dựa một mình vào CI job cancel**. Cần:
1. Dừng job qua API/CLI chính thức nếu hỗ trợ.
2. Network/gateway block test principal hoặc scan ingress.
3. Lease/TTL/reconciler độc lập CI runner.
4. Revoke temporary credentials.
5. Quan sát actual requests từ gateway sau cancel.
6. Kiểm workers/queues/fixtures và cleanup.
7. Bảo toàn findings/evidence và thông báo owner nếu có side effect.

**Runbook phản ứng khi scanner vẫn hoạt động** phải có trong policy trước khi cho active DAST vào CI.

### 20.1. Test

```python
    def test_timeout_with_orphan_scanner_keeps_reasons(self):
        out = assess(baseline(
            timed_out=True,
            scanner_completed=False,
            scanner_stopped=False,
            cleanup_verified=False,
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_SCAN_INCOMPLETE"
        )
        self.assertIn("SCANNER_STILL_RUNNING", out.reasons)
        self.assertIn("CLEANUP_NOT_VERIFIED", out.reasons)
```

Ở policy lab, headline có thể là `BLOCK_SCAN_INCOMPLETE` vì timeout được ưu tiên hơn cleanup. Tuy nhiên **danh sách reasons** vẫn báo nguy cơ scanner chạy ngầm; trong vận hành phải **stop/contain ngay**, không chờ hoàn thiện báo cáo.

## 21. Thí nghiệm scanner crash hoặc configuration error

Scanner có thể lỗi do:
- Semgrep ruleset YAML sai hoặc rule không được nạp.
- Semgrep process crash/memory limit.
- CodeQL extractor/build command lỗi.
- CodeQL database tạo dở, query execution lỗi.
- ZAP add-on/rule job gặp fatal exception.
- ZAP context/auth config không load.
- Runner thiếu permission/working directory.
- CI job bị cancel hoặc mất container.

Fault injection:
- `scanner_error=True`.
- `scanner_completed=False` nếu fatal.
- `scope_complete=False` nếu rules/modules không được kiểm.

Expected `BLOCK_SCAN_INCOMPLETE` và nhiều reasons, không “0 findings”.

### 21.1. Test

```python
    def test_scanner_crash_blocks(self):
        out = assess(baseline(
            scanner_error=True,
            scanner_completed=False,
            scope_complete=False,
        ))
        self.assertFalse(out.scan_verified)
        self.assertEqual(
            out.gate_status, "BLOCK_SCAN_INCOMPLETE"
        )
        self.assertIn("SCANNER_ERROR", out.reasons)
        self.assertIn("SCOPE_INCOMPLETE", out.reasons)
```

### 21.2. Scanner crash khác finding-policy exit

Một tool có thể trả exit code nonzero vì **finding vi phạm chính sách** chứ không phải scanner crash. Khi thiết kế adapter:
- Phân biệt process start/completion và configured failure mode.
- Phân biệt security findings outcome với scanner errors.
- Ghi command/version/flags **đã chạy**.
- Kiểm report được sinh hợp lệ.
- Không tự map mọi nonzero exit thành `SCANNER_ERROR`.
- Không map mọi exit 0 thành `COMPLETE_VERIFIED`.

Đọc contract của **công cụ và invocation hiện tại**, không lấy một con số exit code áp dụng mọi version.

## 22. Semgrep: fault injection cho source scan

SAST không có session đăng nhập ứng dụng như ZAP. Vì vậy:
- `auth_required=False`.
- `principal_expected=None` và `principal_observed=None`.
- Checkpoints/operation counts bằng 0.
- `scope_complete` là trạng thái **source files/languages/rules**.
- Report phải gắn đúng commit và ruleset.

### 22.1. Tạo baseline SAST từ record ZAP

```python
from dataclasses import replace
from gate_lab import baseline, assess


def semgrep_baseline():
    return replace(
        baseline(),
        scanner="semgrep",
        auth_required=False,
        principal_expected=None,
        principal_observed=None,
        checkpoints_required=0,
        checkpoints_valid=0,
        operations_required=0,
        operations_tested=0,
    )


def codeql_baseline():
    return replace(semgrep_baseline(), scanner="codeql")
```

Đây là **fixture helper trong lab**, không chạy Semgrep/CodeQL. Nó cho phép dùng cùng evaluator cho hai kỹ thuật mà không giả login.

### 22.2. Ba lỗi Semgrep minh họa

| Fault | Field mô phỏng | Expected |
| --- | --- | --- |
| Ruleset không load | `scanner_error=True`, `scanner_completed=False` | `BLOCK_SCAN_INCOMPLETE` |
| Ignore config bỏ `src/main` | `scope_complete=False` | `BLOCK_COVERAGE_GAP` |
| Report parse lỗi | `report_valid=False` | `BLOCK_INVALID_REPORT` |

Nếu Semgrep tìm một confirmed High:
- `blocking_findings=1`.
- Scanner có thể `scan_verified=True`.
- Gate `BLOCK_FINDINGS`.

Đây là khác biệt quan trọng giữa **tool bị hỏng** và **tool làm đúng việc rồi tìm ra vấn đề**.

## 23. CodeQL: mô phỏng build/extraction và query failure

CodeQL phân tích thông qua database/extractor theo ngôn ngữ và cách build. Nếu code được build không đầy đủ, scanner có thể chạy queries trên một database **thiếu module**.

Các fault cases:
1. Database creation failed → `scanner_error=True`, `scanner_completed=False`.
2. Build/extraction chỉ bao gồm module public, thiếu `orders-auth` → `scope_complete=False`.
3. Query execution timeout → `timed_out=True`, `scanner_completed=False`.
4. SARIF JSON parse lỗi → `report_valid=False`.
5. Source commit khác CI artifact → `artifact_observed != artifact_expected`.
6. Query suite/packs sai revision → `policy_trusted=False` hoặc `scope_complete=False` theo evidence.

### 23.1. Khi nào scan integrity đạt?

Đủ modules/languages kỳ vọng, database và query stages hoàn tất, SARIF hợp lệ, đúng commit và ruleset. Một CodeQL run có **0 findings** không thay thế các điều kiện này.

### 23.2. Không đọc báo cáo cũ khi scan mới lỗi

Chống mẫu:
- Job CodeQL build timeout.
- Script gặp lỗi, copy SARIF scan trước vào artifact mới.
- Gate parse được file có 0 alerts.
- Release PASS.

Cần gắn **run ID + source commit/image + artifact digest + report origin** và từ chối result mismatch. Không dùng tên file chung `latest.sarif` làm authority.

## 24. ZAP: mô phỏng active/passive stages và scan context

Một ZAP run có thể gồm:
- Authentication/login script.
- Seed API routes (OpenAPI/imported URLs theo khả năng tool).
- Passive analysis.
- Active scan được phê duyệt.
- HTTP evidence và alert export.
- Post-scan cleanup.

Cổng chỉ được nhận `scope_complete=True` khi required operations/rules/modes đã được kiểm đủ. “URL hiện trong site tree” chỉ là **discovered**, chưa chứng minh **tested**.

### 24.1. Ba lỗi khó nhận thấy

| Lỗi | Hậu quả | Gate |
| --- | --- | --- |
| Context exclude toàn bộ `/api/orders` | Scanner complete nhưng không test orders | `BLOCK_COVERAGE_GAP` |
| Auth context hết session | Chỉ test public/login | `BLOCK_AUTH_COVERAGE` |
| Policy tắt hết active rules cần thiết | Alert list rỗng | `BLOCK_COVERAGE_GAP` hoặc `BLOCK_GOVERNANCE` |

Không dùng ZAP active scan toàn site để “lấy lại coverage” khi chưa có scope, data isolation, rate budget và safety. Nếu generic active scan gây side effect, dùng **SAST + targeted API regression** cho nghiệp vụ.

## 25. Thí nghiệm report malformed, truncated và parser bug

Một pipeline có thể nhận:
- File report rỗng do download lỗi.
- JSON thiếu dấu đóng ngoặc.
- XML không đúng schema.
- Response API 200 nhưng body chứa lỗi HTML.
- Report chỉ có trang đầu của kết quả phân trang.
- Report từ scan ID khác.
- Raw alerts bị lọc trước khi normalized.
- Parser gặp unknown severity và tự bỏ record.

**Tất cả trường hợp làm mất tính tin cậy của kết luận về findings.**

### 25.1. Fault cases và expected outcome

| Fault | Field | Verdict |
| --- | --- | --- |
| JSON parse fail | `report_valid=False` | `BLOCK_INVALID_REPORT` |
| Phân trang thiếu | `report_complete=False` | `BLOCK_INVALID_REPORT` |
| Report thuộc run trước | `report_run_matches=False` | `BLOCK_TARGET_MISMATCH` |
| Không biết số blocking findings | `blocking_findings=None` | `BLOCK_UNKNOWN_FINDINGS` |
| Triage pending | `triage_pending=True` | `TRIAGE_PENDING` |

### 25.2. Không dùng `except: return []`

```python
# Phản ví dụ: chỉ để nhận diện lỗi thiết kế. KHÔNG dùng.
def parse_report_bad(raw):
    try:
        return decode_report(raw)
    except Exception:
        return []  # Mọi lỗi parser bị biến thành zero findings!
```

```python
# Mẫu quyết định an toàn ở tầng ứng dụng:
def parse_report_safely(raw, decode):
    try:
        result = decode(raw)
    except (ValueError, TypeError) as error:
        return {
            "report_valid": False,
            "issues": None,
            "error_type": type(error).__name__,
        }

    if not isinstance(result, list):
        return {
            "report_valid": False,
            "issues": None,
            "error_type": "UnexpectedSchema",
        }

    return {
        "report_valid": True,
        "issues": result,
        "error_type": None,
    }
```

Hàm mẫu không dùng schema vendor, không có I/O, không thực hiện parsing thực trừ khi người học tự truyền `decode`. Production cần giới hạn file size, timeout, pagination, XML entity protection, redaction và adapter/schema tests.

**`issues=[]` chỉ có thể được hiểu là không có issue nếu report thật đã được validate và scan integrity/coverage đều có bằng chứng**.

## 26. Thí nghiệm target artifact mismatch

CI deploy staging image `sha256:image-B` nhưng lấy report đã xuất khi scan image `sha256:image-A`. Scanner có thể đã chạy đúng ở thời điểm khác, nhưng report **không áp dụng cho release hiện tại**.

Mô phỏng:
- `artifact_expected="sha256:image-B"`.
- `artifact_observed="sha256:image-A"`.
- `report_run_matches=False` nếu report còn từ run trước.

Expected `BLOCK_TARGET_MISMATCH`, không chấp nhận “cùng branch nên gần tương đương”.

### 26.1. Test

```python
    def test_wrong_image_blocks(self):
        out = assess(baseline(
            artifact_expected="sha256:image-B",
            artifact_observed="sha256:image-A",
        ))
        self.assertEqual(
            out.gate_status, "BLOCK_TARGET_MISMATCH"
        )
        self.assertIn("TARGET_MISMATCH", out.reasons)
```

Giữ **immutable image digest/commit và scan ID**. Đừng lấy `latest-report` hoặc `latest` Docker tag làm định danh đáng tin.

## 27. Thí nghiệm scope bị rút gọn mà không được phê duyệt

Một người thay rule config hoặc exclude `/admin` trong PR để scanner chạy nhanh, hoặc CodeQL không build module auth.

Mô phỏng:
- `scope_complete=False`.
- `policy_trusted=True` khi policy thật vẫn được approve nhưng **implementation không tuân theo scope**.
- Hoặc `policy_trusted=False` nếu chính policy bị thay trái phép.

Expected:
- Nếu scope thiếu: `BLOCK_COVERAGE_GAP`.
- Nếu policy không tin cậy: `BLOCK_GOVERNANCE`.

**Không tính 0 alerts thành clean** nếu không biết required operations/files/rules đã được kiểm.

## 28. Thí nghiệm safety breach

Có sự khác biệt giữa:
- Scanner thiếu coverage và
- Scanner gửi request ngoài phạm vi hoặc gây side effect không được phép.

Trong lab, đặt:
- `safety_violation=True`.
- Dù `blocking_findings=0` và `scanner_completed=True`.

Expected:
- `gate_status=SAFETY_INCIDENT_STOP`.
- `scan_verified=False` theo policy lab.
- Reason `SAFETY_VIOLATION`.

### 28.1. Test

```python
    def test_safety_violation_prioritized(self):
        out = assess(baseline(
            safety_violation=True,
            scanner_error=True,
            scanner_completed=False,
        ))
        self.assertEqual(
            out.gate_status, "SAFETY_INCIDENT_STOP"
        )
        self.assertIn("SCANNER_ERROR", out.reasons)
        self.assertIn("SAFETY_VIOLATION", out.reasons)
```

Trong hệ thống thực: **dừng traffic, khóa egress, thông báo service owner/AppSec/SRE, bảo toàn evidence, revoke test token và reconcile resources**. Không tiếp tục active scan chỉ để báo cáo hoàn tất.

## 29. Bộ test hoàn chỉnh: không phải tự ghép các đoạn mã

Các đoạn test ở mục 12–28 minh họa từng lỗi nhưng cố ý rút gọn. Để thực hành nhất quán, hãy dùng **toàn bộ** mã bên dưới làm file `test_gate_lab.py` trong lab riêng, đặt cạnh `gate_lab.py` ở mục 11. Không cần sao chép lại những đoạn test ngắn ở các mục trước.

### 29.1. Test suite đầy đủ với baseline, fault và recovery

```python
# test_gate_lab.py
# Chỉ kiểm pure-data gate evaluator; KHÔNG chạy scanner/network.
import unittest
from dataclasses import replace

from gate_lab import baseline, assess


def sast_fixture(scanner="semgrep"):
    """Equivalent baseline for a static scan without app login."""
    return baseline(
        scanner=scanner,
        auth_required=False,
        principal_expected=None,
        principal_observed=None,
        checkpoints_required=0,
        checkpoints_valid=0,
        operations_required=0,
        operations_tested=0,
    )


class GateContractTests(unittest.TestCase):
    def test_01_valid_zap_baseline_passes(self):
        result = assess(baseline())
        self.assertEqual(result.gate_status, "PASS_WITH_VERIFIED_SCOPE")
        self.assertTrue(result.scan_verified)
        self.assertEqual(result.reasons, ())

    def test_02_confirmed_finding_blocks_without_scanner_error(self):
        result = assess(baseline(blocking_findings=1))
        self.assertTrue(result.scan_verified)
        self.assertEqual(result.gate_status, "BLOCK_FINDINGS")
        self.assertIn("BLOCKING_FINDINGS", result.reasons)
        self.assertNotIn("SCANNER_ERROR", result.reasons)

    def test_03_pending_high_review_blocks(self):
        result = assess(baseline(triage_pending=True))
        self.assertEqual(result.gate_status, "TRIAGE_PENDING")
        self.assertIn("TRIAGE_PENDING", result.reasons)

    def test_04_unknown_finding_count_not_zero(self):
        result = assess(baseline(blocking_findings=None))
        self.assertEqual(
            result.gate_status, "BLOCK_UNKNOWN_FINDINGS"
        )
        self.assertIn("FINDINGS_UNKNOWN", result.reasons)

    def test_05_negative_finding_count_not_accepted(self):
        result = assess(baseline(blocking_findings=-1))
        self.assertEqual(
            result.gate_status, "BLOCK_UNKNOWN_FINDINGS"
        )

    def test_06_session_absent_before_scan(self):
        result = assess(baseline(
            principal_observed=None,
            checkpoints_valid=0,
            operations_tested=0,
        ))
        self.assertEqual(result.gate_status, "BLOCK_AUTH_COVERAGE")
        self.assertFalse(result.scan_verified)
        self.assertIn("AUTH_IDENTITY_UNKNOWN", result.reasons)

    def test_07_session_expires_halfway(self):
        result = assess(baseline(
            checkpoints_valid=2,
            operations_tested=4,
        ))
        self.assertEqual(result.gate_status, "BLOCK_AUTH_COVERAGE")
        self.assertIn("AUTH_COVERAGE_GAP", result.reasons)

    def test_08_refresh_without_operation_retest_still_blocks(self):
        result = assess(baseline(
            checkpoints_valid=4,
            operations_tested=4,
        ))
        self.assertEqual(result.gate_status, "BLOCK_AUTH_COVERAGE")

    def test_09_refresh_and_complete_retest_can_pass(self):
        result = assess(baseline(
            checkpoints_valid=4,
            operations_tested=6,
        ))
        self.assertEqual(
            result.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_10_principal_mismatch_is_safety_incident(self):
        result = assess(baseline(
            principal_observed="buyer-b-test"
        ))
        self.assertEqual(result.gate_status, "SAFETY_INCIDENT_STOP")
        self.assertIn("WRONG_PRINCIPAL", result.reasons)
        self.assertFalse(result.scan_verified)

    def test_11_wrong_principal_overrides_report_error(self):
        result = assess(baseline(
            principal_observed="buyer-b-test",
            report_valid=False,
        ))
        self.assertEqual(result.gate_status, "SAFETY_INCIDENT_STOP")
        self.assertIn("INVALID_REPORT", result.reasons)

    def test_12_timeout_incomplete_blocks(self):
        result = assess(baseline(
            timed_out=True,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCAN_TIMEOUT", result.reasons)
        self.assertIn("SCAN_NOT_COMPLETED", result.reasons)

    def test_13_timeout_even_if_completed_flag_true_blocks(self):
        result = assess(baseline(timed_out=True))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_14_timeout_with_orphan_daemon_reports_cleanup(self):
        result = assess(baseline(
            timed_out=True,
            scanner_completed=False,
            scanner_stopped=False,
            cleanup_verified=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCANNER_STILL_RUNNING", result.reasons)
        self.assertIn("CLEANUP_NOT_VERIFIED", result.reasons)

    def test_15_fatal_scanner_crash_blocks(self):
        result = assess(baseline(
            scanner_error=True,
            scanner_completed=False,
            scope_complete=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCANNER_ERROR", result.reasons)
        self.assertIn("SCOPE_INCOMPLETE", result.reasons)

    def test_16_error_flag_even_if_completed_blocks(self):
        result = assess(baseline(scanner_error=True))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_17_scanner_not_started_blocks(self):
        result = assess(baseline(
            scanner_started=False,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("SCAN_NOT_STARTED", result.reasons)

    def test_18_scanner_not_completed_blocks(self):
        result = assess(baseline(scanner_completed=False))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_19_missing_scope_blocks(self):
        result = assess(baseline(scope_complete=False))
        self.assertEqual(result.gate_status, "BLOCK_COVERAGE_GAP")
        self.assertIn("SCOPE_INCOMPLETE", result.reasons)

    def test_20_report_parse_invalid_blocks(self):
        result = assess(baseline(report_valid=False))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_REPORT")
        self.assertIn("INVALID_REPORT", result.reasons)

    def test_21_truncated_report_blocks(self):
        result = assess(baseline(report_complete=False))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_REPORT")
        self.assertIn("REPORT_INCOMPLETE", result.reasons)

    def test_22_old_scan_report_mismatch_blocks(self):
        result = assess(baseline(report_run_matches=False))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")
        self.assertIn("REPORT_RUN_MISMATCH", result.reasons)

    def test_23_wrong_image_digest_blocks(self):
        result = assess(baseline(
            artifact_expected="sha256:image-B",
            artifact_observed="sha256:image-A",
        ))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")
        self.assertIn("TARGET_MISMATCH", result.reasons)

    def test_24_missing_expected_image_blocks(self):
        result = assess(baseline(artifact_expected=""))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")

    def test_25_missing_observed_image_blocks(self):
        result = assess(baseline(artifact_observed=""))
        self.assertEqual(result.gate_status, "BLOCK_TARGET_MISMATCH")

    def test_26_unauthorized_scope_blocks(self):
        result = assess(baseline(authorized=False))
        self.assertEqual(result.gate_status, "BLOCK_GOVERNANCE")
        self.assertIn("UNAUTHORIZED", result.reasons)

    def test_27_untrusted_policy_blocks(self):
        result = assess(baseline(policy_trusted=False))
        self.assertEqual(result.gate_status, "BLOCK_GOVERNANCE")

    def test_28_safety_violation_priority(self):
        result = assess(baseline(
            safety_violation=True,
            scanner_error=True,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "SAFETY_INCIDENT_STOP")
        self.assertIn("SCANNER_ERROR", result.reasons)
        self.assertIn("SAFETY_VIOLATION", result.reasons)

    def test_29_cleanup_failure_blocks_but_scan_usable(self):
        result = assess(baseline(cleanup_verified=False))
        self.assertEqual(
            result.gate_status, "BLOCK_CLEANUP_INCOMPLETE"
        )
        self.assertTrue(result.scan_verified)
        self.assertIn("CLEANUP_NOT_VERIFIED", result.reasons)

    def test_30_scanner_not_confirmed_stopped_blocks(self):
        result = assess(baseline(scanner_stopped=False))
        self.assertEqual(
            result.gate_status, "BLOCK_CLEANUP_INCOMPLETE"
        )
        self.assertIn("SCANNER_STILL_RUNNING", result.reasons)

    def test_31_unknown_scanner_type_rejected(self):
        result = assess(baseline(scanner="magic-tool"))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("UNKNOWN_SCANNER", result.reasons)

    def test_32_missing_run_id_rejected(self):
        result = assess(baseline(run_id=""))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_RUN", result.reasons)

    def test_33_auth_required_without_expected_identity(self):
        result = assess(baseline(principal_expected=None))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_AUTH_PLAN", result.reasons)

    def test_34_no_required_checkpoints_is_invalid_plan(self):
        result = assess(baseline(
            checkpoints_required=0,
            checkpoints_valid=0,
        ))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_35_no_required_operations_is_invalid_plan(self):
        result = assess(baseline(
            operations_required=0,
            operations_tested=0,
        ))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_36_excess_valid_checkpoints_rejected(self):
        result = assess(baseline(checkpoints_valid=5))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_CHECKPOINT_COUNT", result.reasons)

    def test_37_negative_checkpoints_rejected(self):
        result = assess(baseline(checkpoints_valid=-1))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_38_excess_tested_operations_rejected(self):
        result = assess(baseline(operations_tested=7))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_OPERATION_COUNT", result.reasons)

    def test_39_negative_tested_operations_rejected(self):
        result = assess(baseline(operations_tested=-1))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")

    def test_40_sast_semgrep_baseline_passes_without_login(self):
        result = assess(sast_fixture("semgrep"))
        self.assertEqual(
            result.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_41_sast_codeql_baseline_passes_without_login(self):
        result = assess(sast_fixture("codeql"))
        self.assertEqual(
            result.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_42_sast_with_auth_plan_rejected(self):
        result = assess(baseline(scanner="codeql"))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_AUTH_PLAN", result.reasons)

    def test_43_sast_source_coverage_missing_blocks(self):
        result = assess(replace(
            sast_fixture("semgrep"),
            scope_complete=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_COVERAGE_GAP")

    def test_44_codeql_extract_failure_blocks(self):
        result = assess(replace(
            sast_fixture("codeql"),
            scanner_error=True,
            scanner_completed=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")

    def test_45_sast_no_finding_is_not_auth_metric(self):
        result = assess(sast_fixture("semgrep"))
        self.assertNotIn("AUTH_COVERAGE_GAP", result.reasons)
        self.assertEqual(result.gate_status, "PASS_WITH_VERIFIED_SCOPE")

    def test_46_auth_disabled_but_counts_exist_is_invalid(self):
        result = assess(baseline(auth_required=False))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_EVIDENCE")
        self.assertIn("INVALID_AUTH_PLAN", result.reasons)

    def test_47_partial_run_keeps_blocking_finding_reason(self):
        result = assess(baseline(
            scanner_completed=False,
            blocking_findings=2,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertIn("BLOCKING_FINDINGS", result.reasons)

    def test_48_multiple_fault_reasons_not_discarded(self):
        result = assess(baseline(
            timed_out=True,
            scanner_completed=False,
            scope_complete=False,
            report_valid=False,
            blocking_findings=1,
            cleanup_verified=False,
        ))
        self.assertEqual(result.gate_status, "BLOCK_SCAN_INCOMPLETE")
        for code in (
            "SCAN_TIMEOUT",
            "SCOPE_INCOMPLETE",
            "INVALID_REPORT",
            "BLOCKING_FINDINGS",
            "CLEANUP_NOT_VERIFIED",
        ):
            self.assertIn(code, result.reasons)

    def test_49_recovery_must_have_new_valid_evidence(self):
        failed = assess(baseline(
            timed_out=True, scanner_completed=False
        ))
        recovered = assess(baseline(
            run_id="TRAINING-32-ZAP-002"
        ))
        self.assertEqual(failed.gate_status, "BLOCK_SCAN_INCOMPLETE")
        self.assertEqual(
            recovered.gate_status, "PASS_WITH_VERIFIED_SCOPE"
        )
        self.assertNotEqual(failed.run_id, recovered.run_id)

    def test_50_invalid_body_not_equivalent_to_zero_findings(self):
        result = assess(baseline(
            report_valid=False, blocking_findings=0
        ))
        self.assertEqual(result.gate_status, "BLOCK_INVALID_REPORT")


if __name__ == "__main__":
    unittest.main()
```

### 29.2. Cách chạy nếu tự thực hành ngoài bước biên soạn

Sau khi **chỉ sao chép mã** `gate_lab.py` và `test_gate_lab.py` vào một thư mục lab riêng do người học quản lý, người học có thể dùng:

```bash
python -m unittest -v test_gate_lab
```

**Kết quả dự kiến:** 50 test methods được khám phá, mọi case thành công theo expected verdict. Đây là **kỳ vọng thiết kế, không phải kết quả đã chạy**; mọi thông báo “50 tests passed” chỉ hợp lệ khi có log thực từ môi trường người học/QA. Bước STEP 4 không chạy command hoặc tạo file ngoài Markdown được giao.

### 29.3. Nếu bộ test không đạt, kiểm điều gì?

| Triệu chứng | Cách chẩn đoán |
| --- | --- |
| ImportError | Hai mã được lưu cùng thư mục và tên đúng chưa? |
| IndentationError | Các code fence có bị chép nguyên ký tự Markdown không? |
| NameError `assess` | Đã sao chép đầy đủ evaluator mục 11 chưa? |
| AssertionError baseline | Có field default khác bài mẫu không? |
| AssertionError finding status | Có nhầm `scan_verified` và `gate_status` không? |
| AssertionError wrong principal | Safety priority có được giữ không? |
| AssertionError report invalid | Parser error có bị diễn giải thành [] không? |
| Tất cả negative cases PASS | Có thể evaluator luôn trả PASS, xem positive/negative oracle |
| Tất cả cases BLOCK | Có thể evaluator luôn fail, baseline positive test sẽ lộ |

**Không sửa expected result để “làm test xanh” khi sai yêu cầu bảo mật**. Đọc reason codes và phân tích logic, đặc biệt khi thay chính sách scan/release.

## 30. Lab 3 — Ma trận fault injection chạy với dữ liệu giả

Bộ unit tests kiểm từng nhánh logic. Một **scenario runner** còn giúp trình bày kết quả dễ đọc hơn: mỗi hàng có **một lỗi hoặc một nhóm lỗi**, một verdict expected và verdict actual. Những scenario này cũng là khung để QA viết integration tests cho adapter thật sau này.

### 30.1. Mã runner offline

Dùng tệp `fault_matrix.py` trong lab riêng, cùng thư mục với `gate_lab.py`:

```python
# fault_matrix.py
# No network/real scanner; all scenarios are synthetic.
from gate_lab import baseline, assess


CASES = [
    ("baseline", {}, "PASS_WITH_VERIFIED_SCOPE"),
    ("finding-high", {"blocking_findings": 1},
     "BLOCK_FINDINGS"),
    ("finding-unknown", {"blocking_findings": None},
     "BLOCK_UNKNOWN_FINDINGS"),
    ("review-pending", {"triage_pending": True},
     "TRIAGE_PENDING"),

    ("login-missing", {
        "principal_observed": None,
        "checkpoints_valid": 0,
        "operations_tested": 0,
    }, "BLOCK_AUTH_COVERAGE"),

    ("session-expired-mid", {
        "checkpoints_valid": 2,
        "operations_tested": 4,
    }, "BLOCK_AUTH_COVERAGE"),

    ("login-html-200", {
        "principal_observed": None,
        "checkpoints_valid": 0,
        "operations_tested": 0,
    }, "BLOCK_AUTH_COVERAGE"),

    ("csrf-blocks-positive-operation", {
        "operations_tested": 5,
    }, "BLOCK_AUTH_COVERAGE"),

    ("refresh-retests-all", {
        "checkpoints_valid": 4,
        "operations_tested": 6,
    }, "PASS_WITH_VERIFIED_SCOPE"),

    ("wrong-principal", {
        "principal_observed": "buyer-b-test",
    }, "SAFETY_INCIDENT_STOP"),

    ("scanner-timeout", {
        "timed_out": True,
        "scanner_completed": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("timeout-orphan-scanner", {
        "timed_out": True,
        "scanner_completed": False,
        "scanner_stopped": False,
        "cleanup_verified": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("fatal-scanner-error", {
        "scanner_error": True,
        "scanner_completed": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("not-started", {
        "scanner_started": False,
        "scanner_completed": False,
    }, "BLOCK_SCAN_INCOMPLETE"),

    ("missing-required-rules", {
        "scope_complete": False,
    }, "BLOCK_COVERAGE_GAP"),

    ("parser-error", {
        "report_valid": False,
    }, "BLOCK_INVALID_REPORT"),

    ("truncated-export", {
        "report_complete": False,
    }, "BLOCK_INVALID_REPORT"),

    ("stale-report", {
        "report_run_matches": False,
    }, "BLOCK_TARGET_MISMATCH"),

    ("wrong-build", {
        "artifact_observed": "sha256:training-image-B",
    }, "BLOCK_TARGET_MISMATCH"),

    ("unauthorized", {
        "authorized": False,
    }, "BLOCK_GOVERNANCE"),

    ("untrusted-policy", {
        "policy_trusted": False,
    }, "BLOCK_GOVERNANCE"),

    ("scanner-not-stopped", {
        "scanner_stopped": False,
    }, "BLOCK_CLEANUP_INCOMPLETE"),

    ("cleanup-failed", {
        "cleanup_verified": False,
    }, "BLOCK_CLEANUP_INCOMPLETE"),

    ("out-of-scope-effect", {
        "safety_violation": True,
    }, "SAFETY_INCIDENT_STOP"),

    ("unsupported-scanner", {
        "scanner": "unsupported",
    }, "BLOCK_INVALID_EVIDENCE"),
]


def check_scenarios():
    failures = []
    rows = []
    for name, injected, expected in CASES:
        # One immutable run ID per case for conceptual audit.
        e = baseline(run_id="TRAINING-" + name, **injected)
        actual = assess(e)
        passed = actual.gate_status == expected
        rows.append((name, expected, actual.gate_status, passed))
        if not passed:
            failures.append({
                "name": name,
                "expected": expected,
                "actual": actual.gate_status,
                "reasons": actual.reasons,
            })
    return rows, failures


if __name__ == "__main__":
    rows, failures = check_scenarios()
    for name, expected, actual, passed in rows:
        print(
            f"{name:35} expected={expected:30} "
            f"actual={actual:30} match={passed}"
        )
    if failures:
        raise SystemExit("FAULT_MATRIX_MISMATCH")
    print("ALL_SYNTHETIC_SCENARIOS_MATCHED")
```

Nếu tự thực hành sau STEP 4:
```bash
python fault_matrix.py
```

Expected: tất cả **25 scenarios** có `match=True` và dòng `ALL_SYNTHETIC_SCENARIOS_MATCHED`. **Đây chỉ là kết quả dự kiến; mã chưa được chạy trong bước biên soạn**.

### 30.2. Vì sao đặt mỗi case một `run_id`?

Trong pipeline thật, cùng tên file `zap-report.json` có thể bị ghi đè từ run cũ. Một scan identity nên gồm:
- Required obligation ID.
- CI run/attempt.
- Scanner-native job ID nếu có.
- Commit/image digest.
- Scope/policy revision.
- Auth role/tenant fixture.
- Report origin/hash.

Ở lab, `TRAINING-<case>` chỉ là nhãn giả; trong production không dùng giá trị từ PR làm authority. Cần đối chiếu metadata với scheduler và deployment controller.

### 30.3. Kết quả expected không có nghĩa ứng dụng an toàn

Bộ scenario runner chỉ kiểm **logic cổng khi nhận các dữ kiện**. Nó không chứng minh:
- ZAP thật đã test từng route.
- Semgrep/CodeQL đã phân tích code.
- `auth_valid` của system thật đo đúng.
- Scanner process dừng sau cancel.
- Network/gateway ngăn request ngoài scope.
- Report parser tương thích phiên bản thực.
- Findings được reviewer xác minh.

Nó là **unit-level fault-injection test** của gate, không phải pentest.

## 31. Bảng nghiệm thu cho ba lỗi trọng tâm

Trước khi gọi bài lab hoàn tất, kiểm ít nhất ba lỗi trong tiêu đề:

| Thử nghiệm | Baseline | Fault injection | Expected verdict | Bằng chứng cần |
| --- | --- | --- | --- | --- |
| **Mất phiên** | Identity đúng, 4/4 checkpoints, 6/6 ops | 2/4 checkpoints, 4/6 ops | `BLOCK_AUTH_COVERAGE` | Auth/coverage reasons |
| **Timeout** | Scanner started/completed | `timed_out=true`, completed=false | `BLOCK_SCAN_INCOMPLETE` | Timeout và incomplete reasons |
| **Scanner lỗi** | No fatal errors | `scanner_error=true`, completed=false | `BLOCK_SCAN_INCOMPLETE` | Error + incomplete reasons |

Các negative tests phải kèm positive control:
- Cùng một gate evaluation với baseline phải `PASS_WITH_VERIFIED_SCOPE`.
- Khi lỗi được sửa và run **mới** có evidence hợp lệ, gate trở lại PASS.
- Nếu có confirmed finding, scan verified vẫn có thể true nhưng release `BLOCK_FINDINGS`.

### 31.1. Một lỗi phải không thể bị che bởi lỗi khác

Ví dụ timeout **và** wrong principal:
- Gate headline: `SAFETY_INCIDENT_STOP`.
- `reasons[]` chứa cả `SCAN_TIMEOUT`, `SCAN_NOT_COMPLETED` và `WRONG_PRINCIPAL`.
- Team phải xử lý incident/principal mismatch trước, đồng thời sửa scanner reliability.
- Không được chỉ báo “scan timeout, rerun lại” rồi bỏ qua nguy cơ isolation.

## 32. Mẫu log dự kiến và cách đọc

Một log tốt có thể ở dạng:

```text
run=TRAINING-baseline
scanner=zap
scan_verified=true
gate=PASS_WITH_VERIFIED_SCOPE
reasons=[]

run=TRAINING-session-expired-mid
scanner=zap
scan_verified=false
gate=BLOCK_AUTH_COVERAGE
reasons=[AUTH_COVERAGE_GAP]

run=TRAINING-scanner-timeout
scanner=zap
scan_verified=false
gate=BLOCK_SCAN_INCOMPLETE
reasons=[SCAN_NOT_COMPLETED, SCAN_TIMEOUT]

run=TRAINING-wrong-principal
scanner=zap
scan_verified=false
gate=SAFETY_INCIDENT_STOP
reasons=[WRONG_PRINCIPAL]

run=TRAINING-parser-error
scanner=zap
scan_verified=false
gate=BLOCK_INVALID_REPORT
reasons=[INVALID_REPORT]

run=TRAINING-finding-high
scanner=zap
scan_verified=true
gate=BLOCK_FINDINGS
reasons=[BLOCKING_FINDINGS]
```

**Đây là output minh họa chưa chạy**, không phải log thực. Một CI report nên ghi thêm artifact digest, policy/source revision, time window và source-of-truth identifiers. Không log raw cookie/Authorization hoặc HTTP bodies.

### 32.1. Không cần in mọi thông tin lên màn hình công khai

Cần phân chia:
- **Public build summary:** gate status, run ID opaque, reason categories và link restricted.
- **Security evidence store:** raw findings, sanitized HTTP traces, parser/scan logs, auth checkpoints.
- **Audit registry:** scope approvals, exceptions, policy revisions, who signed off.

Không gửi full scanner report tới public PR comment khi report chứa sensitive endpoints, secrets hay PII.

## 33. So sánh các phương án thiết kế gate

| Mô hình | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| Chỉ nhìn shell exit 0 | Nhanh, ít code | Nhầm findings-exit và scan completion |
| Chỉ đếm High alerts | Dễ hiểu | Parser/auth/scope fail thành “clean” |
| Login probe chỉ check HTTP 200 | Dễ làm | Trang login, cached identity, wrong tenant |
| Gate theo status + scope + report | Tốt hơn | Thiếu safety/cleanup |
| Gate có provenance + auth + coverage + triage + safety | Audit/release phù hợp hơn | Cần công sức instrumentation |
| Human approval có bằng chứng | Phù hợp manual assessments | Khó mở rộng/không tự là scan mỗi PR |

Trong bài, **mô hình cuối cùng không mặc định là “đủ production”**: nó vẫn chưa kiểm signer/approval thật, idempotent event ingestion, scanner-native status semantics hay gateway safety. Cần triển khai từng lớp và kiểm thử trên staging có quyền.

## 34. Thiết kế adapter thật cho Semgrep

Semgrep có thể được dùng ở CLI/CI với nhiều chế độ cấu hình. Khi viết adapter:
1. Pin ruleset/config revision từ trusted source.
2. Ghi source commit và required file inventory.
3. Chạy command theo phiên bản được phê duyệt.
4. Phân biệt lỗi process/config/parse với cảnh báo findings.
5. Lưu native output ở kho restricted.
6. Kiểm files skipped/errors và coverage.
7. Validate report schema.
8. Dùng policy evaluator riêng cho findings.
9. Không cho PR tự sửa rule exclusions/suppressions để gate xanh.
10. Chuyển normalized evidence cho gate với run/artifact identity.

### 34.1. Ví dụ phản mẫu

```bash
# CHỐNG MẪU: làm mọi scanner error bị bỏ qua.
semgrep scan ... || true

# CHỐNG MẪU: giả 0 findings nếu output không tồn tại.
test -f semgrep.json || echo "[]" > semgrep.json
```

Đây chỉ là **minh họa hành vi nguy hiểm**, không phải lệnh được khuyến nghị chạy. Nếu task scanner gặp lỗi, CI phải có record `SCANNER_ERROR/INVALID_REPORT`. Không chế ra report rỗng.

### 34.2. Không lấy nonzero exit làm “scanner crashed” mặc định

Chế độ Semgrep có thể tác động exit behavior khi tìm findings vi phạm policy. Để tách:
- Đọc exact invocation/flags và version.
- Đọc native report và status.
- Kiểm config/errors/skipped code.
- Ghi `scan_verified` độc lập với `findings_gate`.

Nếu scanner chạy tốt và tìm một issue High, **scan reliability không giảm** chỉ vì release bị block.

## 35. Thiết kế adapter thật cho CodeQL

Một CodeQL job có hai nhóm công việc cần phân biệt:
- **Database creation / code extraction:** thu đúng source/build/modules.
- **Query execution / report export:** chạy đúng query suite và sinh report hợp lệ.

Khi inject lỗi vào adapter mock:
- `database_create_failed` → `SCANNER_ERROR`, không có database hợp lệ.
- `build_module_missing` → `SCOPE_INCOMPLETE`.
- `query_timeout` → `SCAN_TIMEOUT`.
- `sarif_parse_failed` → `INVALID_REPORT`.
- `wrong_commit` → `TARGET_MISMATCH`.
- `query_pack_untrusted` → `UNTRUSTED_POLICY`.

### 35.1. Evidence đủ dùng cho báo cáo

- Source commit chính xác.
- Build/extractor logs đã redaction.
- Languages/modules expected và analyzed.
- Query suite/packs revisions.
- Tool version, duration, terminal result.
- SARIF parser status và scan ID.
- Findings trích xuất, suppressed/ignored counts.

Một SARIF rỗng từ DB chưa có code cần phân tích **không phải “no vulnerabilities”**.

## 36. Thiết kế adapter thật cho OWASP ZAP

Với authenticated DAST, không chỉ cần chạy tool mà còn phải chứng minh **scanner đã vào đúng ứng dụng**:
1. Approved target host, environment, API methods/paths.
2. Scan context/auth config and test identity.
3. Session healthcheck bằng principal/role/tenant oracle.
4. Positive own-object control.
5. Required routes reached/tested (không chỉ discovered).
6. Passive/active stages theo policy được phê duyệt.
7. Report valid/complete và gắn đúng run.
8. Request budget, safety, cleanup evidence.

### 36.1. Phân biệt các mức “đã thấy route”

- `LISTED`: route xuất hiện trong OpenAPI inventory.
- `DISCOVERED`: ZAP đã nhìn thấy URL.
- `REACHED`: request chạm đúng handler với identity hợp lệ.
- `TESTED`: phép kiểm theo plan thực sự chạy.
- `VERIFIED_FINDING`: reviewer xác nhận một issue.

Không gán `scope_complete=True` chỉ vì `LISTED` hoặc `DISCOVERED`.

### 36.2. Lựa chọn phép thử an toàn

Không active fuzz các endpoints:
- Xóa users.
- Gọi payment/refund thật.
- Tạo email/webhook/queue jobs thật.
- Export dữ liệu nhạy cảm.
- Cập nhật object của tenant khác.
- Có tác động ngoài scope.

Với những operations ấy, ưu tiên **source SAST + controlled integration/API tests + fake dependencies**, không “bật ZAP full scan để đủ coverage”. Nếu report có exclusions, ghi rõ **ngoài generic active scope** và phép kiểm thay thế.

## 37. CI/CD orchestration contract và chỗ đặt fault injection

Trong pipeline thực, fault injection tests ở lab này phải chạy trên **code evaluator/adapter mock**, không gửi fault vào production scan target.

Luồng khuyến nghị:
1. Build và unit/integration test source.
2. Chạy **gate evaluator unit tests** trên fixtures offline.
3. Provision isolated staging image đúng commit nếu được phê duyệt.
4. Khởi tạo scanner jobs trong scope và resource budgets.
5. Thu scanner-native status/report và identity/coverage evidence.
6. Chuẩn hóa qua adapter có schema tests.
7. Đối chiếu với trusted scope/policy/artifact registry.
8. Chạy findings triage/risk policy.
9. Revoke credentials, stop scanner, cleanup fixtures.
10. Xuất gate decision với mọi reason codes.
11. Archive artifacts restricted với retention.
12. Nếu bất kỳ required job không chạy hoặc incomplete: **fail closed**.

### 37.1. Pseudocode CI chỉ diễn đạt thứ tự

```yaml
# NON-EXECUTABLE CI CONTRACT
# Không phải GitHub Actions, GitLab CI hay Jenkins YAML.
pipeline:
  - phase: "unit-test-gate"
    command: "python -m unittest -v test_gate_lab"
    mode: "offline-no-network"
    requires_all_tests_pass: true

  - phase: "fault-matrix"
    command: "python fault_matrix.py"
    mode: "offline-no-network"
    requires_expected_verdicts_match: true

  - phase: "source-scans"
    scanners: ["Semgrep", "CodeQL"]
    check: ["execution", "module-scope", "report", "findings"]

  - phase: "authorized-dast"
    scanner: "ZAP"
    prerequisites:
      - "isolated-staging"
      - "trusted-scope"
      - "synthetic-users"
      - "gateway-request-cap"
      - "stop-and-cleanup-plan"
    check:
      - "correct-target-image"
      - "auth-and-principal-healthcheck"
      - "required-operations-reached-and-tested"
      - "complete-reports"

  - phase: "trusted-gate"
    reads_from: "signed-or-authorized-run-evidence"
    evaluate: ["safety", "integrity", "coverage",
               "cleanup", "triage", "findings"]
    unknown_behavior: "BLOCK_AND_INVESTIGATE"

  - phase: "publish"
    output: "redacted-audit-report"
    security_release: "only-if-gate-approved"
```

Không được đưa YAML trên vào runner thật rồi cho rằng `requires_all_tests_pass` hoặc `gateway-request-cap` đã được thực thi. Chỉ tool/orchestrator được lập trình và kiểm tra riêng mới enforce được những điều kiện này.

## 38. Nâng cao: scan bất đồng bộ và timeout của CI

Một nền tảng DAST có thể nhận lệnh tạo scan và trả **scan job ID** trước khi scanner quét xong. Các trạng thái mô hình là `SUBMITTED`, `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED` và `TIMED_OUT`. Đây **không phải enum cố định của ZAP/Burp**, phải map từ đúng API/version.

**`SUBMITTED` không đồng nghĩa `COMPLETED`.** CI cần:
1. Ghi scan ID với run/commit/image/scope.
2. Poll hoặc nhận webhook theo quyền và API được hỗ trợ.
3. Chờ terminal state; có deadline, backoff và retry budget.
4. Kiểm auth identity, reached operations, active/passive stages.
5. Lấy đầy đủ report và xác minh run identity.
6. Kiểm safety/cleanup và finding gate riêng.
7. Khi timeout, chặn release, stop network traffic và báo incomplete.

### 38.1. Timeout không bảo đảm scanner đã dừng

Nếu CI worker chết nhưng daemon/service ZAP còn sống, mạng có thể tiếp tục nhận requests:
- Cancel scanner qua giao diện/API chính thức nếu có.
- Gateway/network block test principal hoặc nguồn scanner.
- Dùng lease/TTL/reconciler độc lập CI.
- Revoke temporary credentials.
- Kiểm actual traffic đã ngừng và queue/worker test được cleanup.
- Bảo toàn evidence và thông báo service owner khi có side effect.

Một `finally`/`after_script`/`always()` của CI có ích nhưng là best effort; không thay independent cleanup.

### 38.2. Retry phải có idempotency

Sau request khởi chạy timeout, không vội tạo scan thứ hai khi chưa biết server đã nhận scan thứ nhất hay chưa. Sử dụng mapping durable `run_id → scan_id` hoặc idempotency key **nếu API phiên bản đó hỗ trợ**; có target lease/concurrency limit. Không bịa endpoint API từ tên một sản phẩm.

## 39. Findings từ một scan dở dang vẫn phải được giữ

Một scan timeout ở 70% nhưng đã tìm được một issue nghiêm trọng có hai sự thật:
- **Bằng chứng scanner chưa đủ cho cả scope**.
- **Issue đã xuất hiện có thể thật và cần triage**.

Quy trình:
1. Lưu raw/redacted evidence đúng quyền.
2. Đánh dấu `scan_integrity=INCOMPLETE` và reasons.
3. Gắn findings với partial run, scanner version/image.
4. Triage đã có issue, không đợi scan hoàn chỉnh để báo rủi ro.
5. Không nói các operations còn thiếu đã an toàn.
6. Rerun có kiểm soát phần còn thiếu và toàn bộ required controls.
7. Link root cause/findings giữa run cũ và mới.
8. Không đóng finding chỉ vì scan mới không reached handler.

### 39.1. Mẫu report ngắn

```yaml
# Internal report, synthetic data — NOT scanner-native schema.
run_verdict:
  run_id: "TRAINING-32-PARTIAL"
  scan_integrity: "BLOCK_SCAN_INCOMPLETE"
  reasons: ["SCAN_TIMEOUT", "SCAN_NOT_COMPLETED"]
  coverage: "PARTIAL"
  findings:
    observed: 2
    confirmed_blocking: 1
    status: "REVIEW_REQUIRED"
    evidence_ref: "restricted-redacted-evidence"
  release_gate: "BLOCK_SCAN_INCOMPLETE"
  actions:
    - "repair-timeout"
    - "triage-existing-finding"
    - "retest-required-operations"
```

Một approved release exception là quyết định rủi ro độc lập; nó không làm `scan_verified` tự chuyển thành true.

## 40. Kiểm hồi phục: không sửa report cũ thành PASS

Sau khi inject lỗi, kiểm **recovery**:
- Mất session → sửa login/checkpoint, chạy lại những operations bị bỏ.
- CSRF positive control fail → sửa test harness/config rồi kiểm handler.
- Scanner timeout → attempt mới hoàn tất, đúng deadline và run policy.
- Scanner crash → sửa config/extractor/ruleset, kiểm full scope.
- Report lỗi → sửa adapter, kiểm native report/schema/pagination.
- Sai artifact → scan lại image/commit chính xác.
- Cleanup fail → stop/revoke/reconcile test resources thật.
- Wrong principal → xử lý isolation incident, review độc lập trước rerun.

**Không sửa dữ liệu run A đã timeout thành `scanner_completed=true` để tạo PASS giả**. Giữ run A và lý do, tạo run B mới hoặc attempt mới có audit, rồi chỉ PASS khi dữ liệu chứng minh hoàn thành.

### 40.1. Recovery khác suppression

**Recovery** khắc phục nguyên nhân, kiểm lại đầy đủ và sinh bằng chứng mới. **Accepted risk** là phê duyệt một rủi ro đã hiểu với scope, approver và expiry; nó không phải evidence scanner đã thực thi phần còn thiếu. Suppression không được ẩn báo cáo scanner crash hoặc auth coverage gap.

## 41. Bảng nghiệm thu fault-injection

| ID | Fault | Expected status | Actual | Kết quả |
| --- | --- | --- | --- | --- |
| FI-01 | None, baseline hợp lệ | `PASS_WITH_VERIFIED_SCOPE` | Chưa chạy | NOT_RUN |
| FI-02 | Login missing | `BLOCK_AUTH_COVERAGE` | Chưa chạy | NOT_RUN |
| FI-03 | Expired session midscan | `BLOCK_AUTH_COVERAGE` | Chưa chạy | NOT_RUN |
| FI-04 | Scanner timeout | `BLOCK_SCAN_INCOMPLETE` | Chưa chạy | NOT_RUN |
| FI-05 | Scanner crash | `BLOCK_SCAN_INCOMPLETE` | Chưa chạy | NOT_RUN |
| FI-06 | Wrong principal | `SAFETY_INCIDENT_STOP` | Chưa chạy | NOT_RUN |
| FI-07 | Invalid report | `BLOCK_INVALID_REPORT` | Chưa chạy | NOT_RUN |
| FI-08 | CodeQL missing module | `BLOCK_COVERAGE_GAP` | Chưa chạy | NOT_RUN |
| FI-09 | Confirmed High finding | `BLOCK_FINDINGS` | Chưa chạy | NOT_RUN |
| FI-10 | Cleanup incomplete | `BLOCK_CLEANUP_INCOMPLETE` | Chưa chạy | NOT_RUN |

**Các cột Actual/Kết quả cố ý giữ NOT_RUN** vì bài học chưa thực thi. Sau khi người học/QA chạy thật, chỉ điền kết quả quan sát được, tool version và timestamp.

Một failure path đạt yêu cầu khi baseline PASS, injected fault có trace, gate BLOCK **đúng lý do**, `reasons[]` giữ đầy đủ, findings partial không bị xóa và recovery run có evidence mới. Chỉ ảnh chụp “FAILED” không đủ chứng minh cổng hoạt động đúng.

## 42. Bài tập mở rộng: thêm một fault mới vào evaluator

Không cần scan thật. Học viên có thể tự đề xuất các trường dữ liệu và assertions:

1. **Tenant mismatch:** expected `tenant-a` nhưng observed `tenant-b` → ưu tiên safety.
2. **Telemetry mất hoàn toàn:** required checkpoints tồn tại nhưng không có observed data → UNKNOWN, không PASS.
3. **Report stale:** report thuộc scan ID khác → target/run mismatch.
4. **Active rules bị tắt:** required rules chưa executed → coverage gap.
5. **CodeQL thiếu module:** expected modules khác analyzed set → coverage gap.
6. **Semgrep bị ignore nhầm directory:** file inventory/ignore reason cho biết source thiếu → coverage gap.
7. **Timeout và finding High:** giữ cả scanner incomplete và issue blocking.
8. **Scan cancel nhưng daemon vẫn chạy:** cleanup chưa verified, phải có stop/lease.
9. **Account lockout do retry:** phân biệt auth health và operational safety.
10. **API role change:** positive/negative controls cần đổi theo policy được duyệt, không tự hạ coverage.

### 42.1. Yêu cầu cho mỗi fault

Viết rõ:
- Một field mới và kiểu dữ liệu.
- Nguồn evidence mà trusted adapter sẽ kiểm.
- Expected `scan_verified` và `gate_status`.
- Reason code và owner khắc phục.
- Một positive control và ít nhất một negative test.
- Cách phục hồi, retest và audit.
- Những giới hạn không thể chứng minh bằng simulation.

Không dùng một boolean thiếu nguồn gốc để chứng nhận production đã kiểm xong.

## 43. Những anti-pattern khiến gate báo xanh giả

### 43.1. `continue-on-error` không được trở thành PASS

Bước thu artifacts có thể chạy theo best effort khi scanner fail, nhưng **security gate vẫn phải đọc scanner status thật**. Đừng dùng `continue-on-error: true` rồi bỏ qua `outcome` của scanner job.

### 43.2. Swallow exception hoặc tự tạo report rỗng

Không thực hiện:
- `except Exception: return []`.
- `report = { "issues": [] }` khi file không tồn tại.
- `scanner_completed=true` khi chỉ submit scan async.
- `scope_complete=true` nếu không có operation/file inventory.
- `blocking_findings=0` nếu scanner report không parse được.

Đây là lỗi làm **unknown → clean**. Parser phải fail closed và giữ evidence lỗi.

### 43.3. Đổi policy ngay trong PR để gate đạt

Người sửa code không nên tự:
- Bỏ qua scan bắt buộc.
- Tắt Semgrep/CodeQL queries hoặc DAST active rules.
- Hạ severity/priority mapping.
- Tự tạo `accepted_risk=true`.
- Thay digest report thành build mới.
- Đổi expected assertion trong test để hợp với bug.

Dùng trusted policy registry, reviewer độc lập và audit; scanner findings metadata không được sửa để “gian lận” với risk gate.

### 43.4. “Không có lỗ hổng vì không có finding”

Một report rỗng có thể do:
- Module source chưa được extraction.
- ZAP chỉ thấy login.
- Scanner bị timeout.
- Parser bỏ hết records.
- Scan thuộc image khác.
- Required rules bị tắt.
- Report pagination thiếu.
- Findings bị suppress sai.

**Một kết quả âm chỉ có nghĩa trong phạm vi đã thực sự được kiểm, với bằng chứng completeness phù hợp.**

## 44. Runbook khi scan thật gây side effect

Nếu một active DAST ngoài lab offline tạo unexpected write, gửi email/payment/webhook thật hoặc request ngoài scope:

1. **STOP:** cancel scanner và block gateway/network egress.
2. **CONTAIN:** revoke test tokens/sessions và dừng background workers.
3. **NOTIFY:** AppSec, service owner và platform/SRE theo incident policy.
4. **PRESERVE:** giữ run ID, scanner/policy version, timestamps, sanitized logs.
5. **ASSESS:** xác định DB changes, queue jobs, external deliveries, tenant impact.
6. **RECOVER:** khôi phục synthetic fixtures/snapshots đúng owner, không xóa wildcard trên shared data.
7. **VERIFY:** actual scanner traffic đã dừng, app health và cleanup status rõ.
8. **TRIAGE:** findings partial còn giá trị, nhưng scan integrity chưa đạt.
9. **ROOT CAUSE:** bổ sung route/method/scope/identity guard, rate quotas, lease.
10. **REAPPROVE:** chỉ cho rerun khi có quyền và safety plan cập nhật.

Không cố tạo một sự cố thật để kiểm gate: offline `safety_violation=True` đủ để kiểm nhánh decision logic. Integration tests về stop/cleanup chỉ làm trong môi trường cô lập và được phép.

## 45. Checklist nghiệm thu bài thực hành

### A. Trước khi inject lỗi

- [ ] Hiểu scan integrity khác security findings gate.
- [ ] Có baseline synthetic với đúng artifact/policy/auth/coverage/report.
- [ ] Baseline expected `PASS_WITH_VERIFIED_SCOPE`.
- [ ] Không dùng credentials/dữ liệu production.
- [ ] Biết cách lưu `gate_lab.py`, `test_gate_lab.py` và `fault_matrix.py` riêng nếu thực hành.
- [ ] Không gọi ZAP, Semgrep, CodeQL thật trong lab chính.
- [ ] Có expected statuses và reasons cho từng scenario.

### B. Mất session và authorization

- [ ] Missing identity trước scan bị chặn.
- [ ] Session expiry giữa scan bị chặn.
- [ ] Refresh mà bỏ sót operations vẫn bị chặn.
- [ ] Wrong principal/tenant được xử lý như safety incident.
- [ ] Positive own-object control hoạt động.
- [ ] Negative other-object control không bị hiểu là login failure.
- [ ] HTTP 200 HTML login và 403 CSRF không tạo PASS.
- [ ] Checkpoint/report không chứa cookies, secrets hoặc PII.

### C. Timeout, crash và kết quả không đầy đủ

- [ ] Scanner timeout → `BLOCK_SCAN_INCOMPLETE`.
- [ ] Scanner crash/config error → `BLOCK_SCAN_INCOMPLETE`.
- [ ] Scanner vẫn chạy sau CI timeout được phát hiện qua cleanup reasons.
- [ ] Report malformed hoặc thiếu pages không bị biến thành zero findings.
- [ ] Report stale/wrong artifact bị chặn.
- [ ] Source modules/rules hoặc API operations thiếu bị chặn.
- [ ] Unknown finding count không tự thành 0.
- [ ] Partial findings vẫn được triage.
- [ ] Multiple faults không làm mất reason codes.

### D. Gate, CI/CD và recovery

- [ ] Scan hoàn chỉnh có finding High vẫn `scan_verified=True`.
- [ ] Gate `BLOCK_FINDINGS` cho issue blocking và `TRIAGE_PENDING` khi cần review.
- [ ] Safety/governance/finding decisions được tách rõ.
- [ ] CI không PASS ngay sau submit async scan.
- [ ] Required scans và report gắn run/build/scope/policy.
- [ ] Fault injection chỉ xử lý fake data; không đánh vào production.
- [ ] Retry có giới hạn và idempotency/lease.
- [ ] Scanner stop, credential revoke và cleanup được xác minh.
- [ ] Rerun sau khắc phục có evidence mới, không sửa report cũ.
- [ ] Không tự thay expected result để làm tests xanh.
- [ ] Có owner, incident runbook và audit record.

## 46. Câu hỏi tự kiểm cuối bài

1. Vì sao scanner kết thúc không tự chứng minh scan hoàn chỉnh?
2. Khi ZAP chỉ thấy login page 200, gate trả gì?
3. Session valid đầu run rồi expired giữa scan, làm sao sửa coverage?
4. Refresh cuối run có bảo đảm các requests bị 401 đã được test?
5. Buyer A→B2 trả 403 có phải lỗi đăng nhập?
6. A→A1 cũng trả 403 thì nên kiểm gì?
7. Wrong principal khác expired session ở mức độ phản ứng ra sao?
8. Timeout nhưng có partial finding thật phải làm gì?
9. CI job cancel có bảo đảm daemon dừng không?
10. Vì sao parser trả `[]` khi lỗi là nguy hiểm?
11. CodeQL query hoàn tất có đủ nếu extractor thiếu module?
12. Semgrep phát hiện High có nghĩa scanner lỗi không?
13. Khi rules bắt buộc bị tắt, “0 alerts” có đáng tin?
14. Accepted risk có thể biến incomplete scan thành verified không?
15. Vì sao artifact digest phải khớp report?
16. `blocking_findings=None` khác `0` thế nào?
17. Vì sao negative tests cần positive baseline?
18. Tại sao không fault inject vào production?
19. Cleanup chưa verified ảnh hưởng gate nào?
20. `scan_verified=True` và `BLOCK_FINDINGS` có mâu thuẫn?
21. Vì sao `reasons[]` phải giữ mọi lỗi?
22. Những dữ liệu nào không được log lên public PR?
23. Vì sao recovery nên tạo run/attempt mới?
24. Bài lab offline chứng minh điều gì?
25. Muốn dùng cổng thật còn cần evidence nào?

### 46.1. Đáp án định hướng

1. Còn cần artifact, scope, auth, report và cleanup.
2. `BLOCK_AUTH_COVERAGE`, không nói no vulnerabilities.
3. Re-auth và retest affected operations, kiểm identity.
4. Không; phải xác minh required operation coverage.
5. Không; negative authz test có thể đúng.
6. Session/CSRF/harness và positive control.
7. Wrong principal có thể là isolation incident, phải dừng/điều tra.
8. Giữ finding để triage, scan vẫn incomplete.
9. Không, scan service có thể chạy độc lập.
10. Làm parser lỗi thành “0 findings” giả.
11. Không, source coverage thiếu.
12. Không, có thể scan hợp lệ nhưng finding gate chặn.
13. Không, coverage/rule gap.
14. Không, exception khác evidence scanner.
15. Tránh reuse report của build/release khác.
16. Unknown findings khác confirmed none.
17. Để chứng minh gate không chặn vô điều kiện.
18. Không có quyền an toàn, có thể gây side effects.
19. Gate chặn cleanup/safety readiness.
20. Không, scanner tốt có thể phát hiện vulnerability thật.
21. Một lỗi nổi bật không được che lỗi khác.
22. Token, cookies, credentials, PII, raw requests/responses.
23. Giữ audit và không giả sửa kết quả của run lỗi.
24. Chứng minh logic gate nhận fake evidence đúng.
25. Trusted approvals, scanner-native status, artifact, scope/auth, report, actual traffic/cleanup.

## 47. Tổng kết

- **Mất phiên** không chỉ là HTTP error: cần đúng principal/role/tenant, checkpoints và operations tested.
- **Timeout** không chứng minh scanner đã ngừng; CI phải kiểm stop/cleanup độc lập và không PASS khi phân tích chưa đủ.
- **Scanner crash/config error** phải chặn cổng, không biến thành “0 findings”.
- **Report malformed/truncated/stale hoặc sai run** không thể dùng để kết luận ứng dụng an toàn.
- **Semgrep/CodeQL SAST** cần source extraction/rule/query coverage; **ZAP DAST** cần running target, session và authenticated operation coverage.
- **Security finding gate và scan integrity là hai trục độc lập**: scan hoàn tất có issue thật phải chặn phát hành; scan incomplete vẫn giữ findings để review.
- **Gate phải fail closed khi UNKNOWN hoặc INCOMPLETE**, nhưng giữ đầy đủ reasons và evidence.
- **Baseline, fault injection và recovery** là ba pha: PASS khi hợp lệ, BLOCK đúng fault và retest có bằng chứng mới.
- **Đây là mô phỏng offline**, không có scanner hay tests thực sự đã được chạy trong bước biên soạn. Một release decision thật cần tích hợp có quyền trên staging cô lập và các nguồn bằng chứng đáng tin.

Bài thực hành hoàn thành về mặt nội dung khi người học có thể trả lời: **“Nếu phiên biến mất, scanner timeout hoặc công cụ lỗi, cổng có chặn đúng lý do và vẫn giữ lại phát hiện cần xử lý hay không?”**
