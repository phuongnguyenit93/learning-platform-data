# Kiểm chứng chính sách bằng bộ tình huống đạt, không đạt và không đủ bằng chứng

## 1. Vấn đề: một cổng chất lượng có thể “xanh” mà chưa hề kiểm tra an toàn

Trong pipeline DevSecOps, nhóm phát triển thường kết hợp **Semgrep**, **CodeQL**, **OWASP ZAP** và các kiểm thử ứng dụng. Sau đó CI/CD trả về một dấu tích xanh hoặc đỏ. Nhưng dấu tích ấy đang nói điều gì: *ứng dụng không vi phạm chính sách*, *scanner đã chạy thành công*, hay đơn giản *một job không trả mã lỗi*?

Ví dụ với API quản lý điểm của nền tảng học tập:

- Semgrep báo cáo không có finding mức High, nhưng file Java chứa controller nhạy cảm đã bị loại khỏi scope.
- CodeQL tạo database không đủ module vì bước build bị lỗi; dashboard vẫn hiển thị kết quả cũ.
- ZAP chạy xong nhưng request tới API được redirect về trang đăng nhập nên **không kiểm thử được authorization**.
- Job tổng hợp đọc file JSON rỗng từ một bước quét bị timeout rồi thông báo `PASS`.

Những tình huống này **không chứng minh ứng dụng an toàn**. Nhưng cũng không nhất thiết chứng minh đang có lỗ hổng. Chúng phải được biểu diễn bằng kết luận riêng: **KHÔNG ĐỦ BẰNG CHỨNG**.

Bài **“Kiểm chứng chính sách bằng bộ tình huống đạt, không đạt và không đủ bằng chứng”** thuộc chương **Cổng chất lượng** của module `DEVSECOPS_SAST_DAST`. Người học sẽ chuyển chính sách bảo mật thành **bộ tình huống kiểm thử (policy test suite)**, phân biệt SAST và DAST, xác minh finding/false positive và xây cổng CI/CD có **ba kết quả về bằng chứng** thay vì mặc định mọi lần không thấy cảnh báo đều là đạt.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Viết một chính sách quality gate có phạm vi, điều kiện áp dụng, ngưỡng rủi ro, yêu cầu bằng chứng và người có quyền quyết định.
2. Định nghĩa rõ **ĐẠT (PASS)**, **KHÔNG ĐẠT (FAIL)** và **KHÔNG ĐỦ BẰNG CHỨNG (INCONCLUSIVE)**.
3. Thiết kế **positive, negative và inconclusive test cases** để kiểm tra chính **bộ máy ra quyết định** của gate.
4. Tách trạng thái chạy của công cụ, độ bao phủ, kết quả xác minh lỗ hổng và quyền phát hành.
5. Thu thập bằng chứng đúng bản build, đúng route, vai trò, state và scanner ruleset.
6. Dùng ví dụ Semgrep/CodeQL/ZAP, kiểm thử Spring/API và workflow CI/CD để triển khai kiểm tra có điều kiện.
7. Phát hiện lỗi fail-open, skipped checks, test xanh giả, suppress quá rộng hoặc ngụy tạo báo cáo.
8. Xử lý ngoại lệ có phê duyệt mà không gọi một finding vẫn tồn tại là “đã an toàn”.

## 2. Ba kết luận cốt lõi: PASS, FAIL và INCONCLUSIVE

### 2.1. Định nghĩa không nhập nhằng

| Kết luận | Ý nghĩa bảo mật | Bằng chứng cần có | Hành động phát hành mặc định |
| --- | --- | --- | --- |
| **PASS – Đạt** | Trong **phạm vi và chính sách đã xác định**, các kiểm tra bắt buộc có bằng chứng hợp lệ và không thấy vi phạm chặn phát hành | Scan/test khỏe, đúng build, coverage đủ, finding được triage, assertion đáp ứng | Có thể tiếp tục bước tiếp theo **nếu các điều kiện phát hành khác cũng đạt** |
| **FAIL – Không đạt** | Có **ít nhất một vi phạm chính sách chặn** được xác minh; ví dụ regression BOLA trái quyền, finding P1 không có ngoại lệ hợp lệ | Request/response/DB state, code path hoặc cấu hình đã kiểm chứng | Chặn theo policy, sửa hoặc xử lý rủi ro |
| **INCONCLUSIVE – Không đủ bằng chứng** | Không thể kết luận đạt hay không đạt vì scan/test thiếu, lỗi, sai scope, sai build, auth thất bại hoặc finding quan trọng chưa triage | Lý do thiếu, nguồn ảnh hưởng, owner và kế hoạch khôi phục coverage | **Không tự động cho phát hành**; hoàn thiện bằng chứng hoặc xin quyết định có thẩm quyền |

Một **PASS trong phạm vi đã kiểm tra** không có nghĩa toàn hệ thống không còn lỗ hổng. Một **FAIL** không có nghĩa mọi kiểm tra khác đều sai. **INCONCLUSIVE không phải false positive**, vì chưa có đủ căn cứ để kết luận cảnh báo đúng hay sai.

Trong thực tế tổ chức có thể dùng tên `BLOCKED`, `UNKNOWN`, `NOT_EVALUATED` hoặc `NEEDS_REVIEW`; bài dùng ba kết luận chuẩn hóa để phân biệt **chất lượng bằng chứng** và **vi phạm được xác minh**. Có thể có thêm các trạng thái riêng của lifecycle như `SKIPPED` hoặc `NOT_APPLICABLE`, nhưng không tự đồng nhất chúng với `PASS`.

### 2.2. Cổng bảo mật khác quyết định chấp nhận rủi ro

Nếu gate xác nhận một finding chặn phát hành nhưng có ngoại lệ được phê duyệt, **finding vẫn tồn tại**. Báo cáo nên thể hiện:

```text
security_gate_result: FAIL
release_exception: APPROVED_UNTIL_2027-01-15
release_decision: ALLOWED_BY_AUTHORIZED_EXCEPTION
residual_risk: DOCUMENTED
```

Không thay `security_gate_result` thành `PASS` để làm báo cáo đẹp hơn. Tổ chức có thể quy định một số rủi ro không được ngoại lệ và phải đi theo quy trình incident; quyền chấp nhận rủi ro không phải quyền thay đổi sự thật kỹ thuật.

### 2.3. Từ “không có alert” đến “có đủ bằng chứng”

| Quan sát | Kết luận được phép |
| --- | --- |
| Semgrep chạy đủ, rule đúng, không có finding chặn trong module đã kiểm | Tín hiệu hỗ trợ `PASS` **cho phần SAST đã được bao phủ** |
| Semgrep không có finding nhưng job bị hủy | `INCONCLUSIVE`, không phải scan sạch |
| CodeQL không báo vì database thiếu package/service | `INCONCLUSIVE` cho phần CodeQL bắt buộc |
| ZAP trả `0 alerts` khi API bị redirect login | `INCONCLUSIVE` cho endpoint cần xác thực |
| Test A/B cho thấy Student A đọc được bài Student B trái policy | `FAIL` khi vi phạm đã xác minh |
| Một alert scanner bị triage là false positive có bằng chứng | Có thể loại alert đó khỏi tập vi phạm; vẫn phải kiểm tra coverage khác |
| Test không liên quan vì chức năng thật sự không tồn tại | `NOT_APPLICABLE` **nếu** có lý do/scope được phê duyệt; không phải scanner failed |

## 3. Chính sách phải có phạm vi, bất biến và ngưỡng cụ thể

### 3.1. Một chính sách đủ kiểm thử được cần gì?

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Policy ID/version** | Đang áp chính sách nào? | `SEC-GATE-v1.2` |
| **Scope** | Áp với repo, service, branch, asset, environment nào? | API Spring Boot, pull request vào `main` |
| **Protected assets** | Dữ liệu/chức năng nào trọng yếu? | Bài nộp, điểm, thông tin tài khoản |
| **Mandatory controls** | Semgrep/CodeQL/ZAP/API test nào là bắt buộc? | Authorization test cho mọi route điểm |
| **Applicability** | Khi nào một control không áp dụng? | Không có web deployment thì không chạy ZAP HTTP |
| **Coverage requirement** | Phải quét route, method, role/state nào? | `GET /api/grades/{id}`, student/teacher, cùng/khác chủ |
| **Risk threshold** | Finding nào chặn? | Confirmed P0/P1, secret leak có hiệu lực |
| **Evidence quality** | Cần build, scan ID, test assertion, fixture gì? | Commit SHA, authenticated session, endpoint reached |
| **Decision procedure** | FAIL/INCONCLUSIVE/PASS được ưu tiên thế nào? | Confirmed blocker → FAIL |
| **Owner và exception** | Ai triage, sửa, phê duyệt? | AppSec, service owner, risk authority |
| **Audit và lifecycle** | Kết quả lưu, hết hạn, review ra sao? | Run ID, artifact digest, exception expiry |

**Không có một ngưỡng phù hợp mọi tổ chức.** Chẳng hạn “không có confirmed P0/P1” là **ví dụ chính sách**; sản phẩm chịu yêu cầu hợp đồng hoặc dữ liệu nhạy cảm có thể chặn cả P2 ở một số trường hợp.

### 3.2. Chính sách như tập các bất biến

Ví dụ trong hệ thống học tập:

1. **AUTH-01:** Student không được đọc hoặc sửa bài nộp thuộc student khác, kể cả khi biết ID.
2. **AUTH-02:** Teacher chỉ được chấm bài của lớp mình phụ trách, trừ khi policy có quyền quản trị cụ thể.
3. **INPUT-01:** Các giá trị HTTP dùng trong truy vấn SQL phải được xử lý như dữ liệu, không làm thay đổi cấu trúc truy vấn trái quyền.
4. **BROWSER-01:** Trang nhạy cảm không được nhúng iframe trái policy; CSP/header hiệu lực ở response cuối.
5. **INFO-01:** Response lỗi public không trả stack trace, connection string, secret hoặc đường dẫn hệ thống nhạy cảm.
6. **UPLOAD-01:** File chưa qua kiểm tra không được công bố; worker không được chuyển từ `REJECTED` sang `COMPLETED` theo event cũ.
7. **PIPELINE-01:** Job thực thi mã PR chưa duyệt không nhận secret/credential deploy, kể cả qua runner IAM/OIDC.
8. **GATE-01:** Không báo `PASS` khi bắt buộc phải quét mà công cụ lỗi, auth bị chặn hoặc coverage thiếu.

**Bất biến** phải được gắn với test có thể tái hiện hoặc nguồn bằng chứng đủ rõ, thay vì viết “ứng dụng phải an toàn” rồi gate theo cảm tính.

## 4. Bốn trục độc lập trước khi kết luận gate

### 4.1. Execution health

```text
execution_status =
    COMPLETED
  | PARTIAL
  | TIMEOUT
  | CANCELED
  | TOOL_ERROR
  | NOT_STARTED
```

Một scanner có thể `COMPLETED` nhưng tìm thấy lỗ hổng; một scanner `TOOL_ERROR` có thể tạo file kết quả rỗng. Kiểm tra **mã thoát, metadata, artifact, thống kê tiến trình và lý do thất bại**, không chỉ kiểm tra có file `results.json` hay không.

### 4.2. Coverage

```text
coverage_status =
    SUFFICIENT
  | PARTIAL
  | AUTH_BLOCKED
  | SCOPE_MISMATCH
  | BUILD_MISMATCH
  | UNKNOWN
```

Độ bao phủ phải tính theo **không gian kiểm thử liên quan tới risk**: route × method × role × state đối với DAST/API; module/source/build/query pack đối với SAST; runtime profile/edge/management network đối với cấu hình.

### 4.3. Finding confidence và policy verdict

```text
finding_classification =
    CONFIRMED
  | SUSPECTED
  | FALSE_POSITIVE
  | NOT_APPLICABLE
  | DUPLICATE
  | NEEDS_INVESTIGATION

policy_verdict =
    BLOCKING_VIOLATION
  | NO_BLOCKING_VIOLATION_IN_SCOPE
  | NOT_DECIDABLE
```

Một finding `SUSPECTED` cần người triage và thời hạn. Nếu finding liên quan đường nguy hiểm chưa được xác minh trước hạn phát hành, chính sách có thể yêu cầu `INCONCLUSIVE` hoặc **chặn tạm thời theo ngưỡng thận trọng**. Không giả vờ rằng một alert heuristic chưa review là finding đã chứng minh, cũng không bỏ qua nó để gate xanh.

### 4.4. Release authorization

```text
release_decision =
    ELIGIBLE_FOR_NEXT_STAGE
  | BLOCKED_BY_CONFIRMED_VIOLATION
  | BLOCKED_PENDING_EVIDENCE
  | APPROVED_RISK_EXCEPTION
```

Quyết định release còn chịu các yêu cầu ngoài security gate: test chức năng, approvals, branch protection, change management. `security_gate_result=PASS` chỉ có nghĩa **cổng bảo mật đạt trong phạm vi được định nghĩa**; không phải lệnh triển khai production.

### 4.5. Sơ đồ ba kết luận

```mermaid
flowchart TD
    A["Bắt đầu đánh giá gate<br/>đúng policy version"] --> B["Kiểm tra bằng chứng đã nhận"]
    B --> C{"Có vi phạm BLOCKING<br/>đã xác minh?"}
    C -->|"Có"| F["FAIL<br/>giữ mọi coverage gap trong báo cáo"]
    C -->|"Không"| D{"Tất cả kiểm tra bắt buộc<br/>khỏe + đủ coverage + triage?"}
    D -->|"Không"| I["INCONCLUSIVE<br/>ghi owner và lý do thiếu"]
    D -->|"Có"| P["PASS trong scope<br/>chưa tự đồng nghĩa deploy"]
    F --> R["Release gate xét exception<br/>nếu chính sách cho phép"]
    I --> R
    P --> R
```

**Quy tắc ưu tiên trong mô hình này:** nếu có ít nhất một **confirmed blocking violation**, kết quả gate là `FAIL` ngay cả khi một phần scan khác còn thiếu; báo cáo **đồng thời** ghi coverage gaps. Nếu chưa có vi phạm chặn được xác minh, nhưng một điều kiện bắt buộc chưa đủ bằng chứng, kết quả `INCONCLUSIVE`. Chỉ khi mọi yêu cầu bắt buộc được chứng minh và không có blocker mới được `PASS`.

Không dùng quy tắc “INCONCLUSIVE luôn thắng FAIL” vì điều đó có thể che lỗi đã xác minh; cũng không dùng “FAIL do mọi timeout” trong bản ghi security finding nếu muốn phân biệt **công cụ lỗi** với **lỗ hổng thật**. Pipeline có thể **block ở cả hai trường hợp** nhưng phải ghi lý do khác nhau.

## 5. Bằng chứng hợp lệ phải xác minh được nguồn và ngữ cảnh

### 5.1. Bộ trường đề nghị

| Trường | Ý nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| `evidence_id` | ID của quan sát/test | Audit và deduplicate |
| `policy_version` | Bản chính sách được áp | Tránh đánh giá bằng rule khác |
| `commit_sha` | Commit đã scan/test | Không quét bản cũ rồi phát hành bản mới |
| `artifact_digest` | Artifact được dựng/triển khai | Liên hệ source và runtime |
| `environment` | PR sandbox, staging, production | Không trộn quyền và cấu hình |
| `tool/version` | Semgrep/CodeQL/ZAP/test framework và version | Dễ tái hiện khác biệt rule |
| `ruleset/query_pack` | Rule pack hoặc query scope | Một lần thiếu rule không phải pass |
| `execution_status` | Tool có hoàn tất không | Ngăn kết quả rỗng giả |
| `coverage` | File, route, method, role, state đã exercise | Ngăn scan sai scope |
| `assertions` | Những bất biến được kiểm tra | Không chỉ là request count |
| `findings` | Classification và risk đã triage | Có căn cứ để block |
| `owner/reviewer` | Ai xác nhận tính hợp lệ | Truy trách nhiệm |
| `timestamp` | Thời điểm test/độ tươi | Tránh bằng chứng stale |
| `evidence_ref` | Link đến artifact đã được bảo vệ | Không phát tán token/data thật |

Kết quả đến từ PR hoặc runner LOW TRUST là **dữ liệu chưa tin cậy**. Job đặc quyền không được chạy shell script, parse bằng `eval` hoặc tự động deploy artifact mà PR tạo, kể cả khi báo cáo đó tự ghi `passed: true`. Cần xác minh provenance từ run/commit/workflow được tin cậy và parse JSON/YAML bằng schema.

### 5.2. Độ tươi của bằng chứng

Một retest `PASS` trên commit A không mặc định áp dụng cho commit B. Nếu commit B thay đổi Service, Controller hoặc policy, gate phải có quy tắc tái kiểm tra. Một quy trình phù hợp:

1. Gắn test result với **commit SHA và build ID**.
2. Chỉ sử dụng evidence trong phạm vi policy cho phép, ví dụ exact SHA hoặc merge queue SHA.
3. Nếu kết quả đến từ nhánh khác hoặc workflow cũ, ghi `BUILD_MISMATCH`/`STALE_EVIDENCE`.
4. Nếu scanner config hoặc policy version thay đổi, đánh giá lại applicability.
5. Kiểm tra staging thực sự chạy đúng image digest trước khi dùng ZAP retest làm evidence cho release.

**Không dùng tên nhánh `main` như bằng chứng định danh duy nhất**, vì nội dung nhánh thay đổi theo thời gian.

### 5.3. Bằng chứng nhạy cảm

Không lưu raw secrets, session cookies, access tokens, file bài nộp thật hoặc hồ sơ học viên vào pipeline logs/ticket. Dùng tài khoản thử nghiệm và dữ liệu tổng hợp; mã hóa/giới hạn truy cập với artifact phải giữ để điều tra. Nếu scan phát hiện credential thật đã lộ, thực hiện **rotate/revoke/incident response** theo quy trình, không chỉ gắn một test `FAIL` rồi tiếp tục công việc bình thường.

## 6. Xây bộ tình huống: mỗi quy tắc cần đối chứng cả ba kết luận

### 6.1. Cấu trúc một test case của cổng

```yaml
case_id: "GATE-EXAMPLE-001"
policy_id: "SEC-GATE-v1.2"
description: "Healthy SAST and authorization tests with no blockers"
preconditions:
  target_build: "fixture-commit-A"
  mandatory_controls: ["semgrep", "codeql", "authz_api"]
inputs:
  execution: "completed"
  coverage: "sufficient"
  confirmed_blockers: 0
  unresolved_mandatory_findings: 0
expected:
  security_gate_result: "PASS"
  release_decision: "ELIGIBLE_FOR_NEXT_STAGE"
evidence:
  kind: "synthetic_policy_test_fixture"
  real_production_data: false
```

Đây là **fixture mô phỏng** để test policy engine, không phải chứng nhận một build thật. Cần tách test **logic ra quyết định** (input giả lập) khỏi test **tích hợp công cụ** (thật sự chạy Semgrep/CodeQL/ZAP). Cả hai đều quan trọng.

### 6.2. Đối chứng PASS

Một ca PASS hợp lệ cần chủ động chứng minh:

- Các công cụ bắt buộc đã chạy **và không lỗi**.
- Đúng module, đúng build, đúng ruleset và authenticated context.
- Mọi tình huống trọng yếu trong policy được thực thi và có assertion.
- Finding đã được triage; không còn blocker chưa có biện pháp xử lý theo policy.
- Các phần `NOT_APPLICABLE` có lý do được duyệt, không bị nhầm với skipped.
- Dữ liệu báo cáo có thể truy nguồn, chưa hết hạn và không bị tamper.

**Không đủ** nếu fixture chỉ gắn `confirmed_blockers: 0`. Một scanner không chạy cũng cho số không.

### 6.3. Đối chứng FAIL

Một test case **FAIL** phải đưa ra **vi phạm đã được xác minh**:

- API test chứng minh student A đọc/sửa tài nguyên B trái quyền.
- Build production được xác nhận chứa credential còn hiệu lực ở artifact public.
- SAST/Code review xác minh một source→sink nguy hiểm thỏa điều kiện chặn của policy.
- DAST xác nhận response công khai có nội dung nhạy cảm vượt policy.
- Job CI xử lý PR không tin cậy nhận cloud deploy identity trái `PIPELINE-01`.

Nếu chỉ có alert chưa triage hoặc 403 do sai credential trong test, chưa đủ điều kiện gọi là **confirmed security FAIL**, dù pipeline có thể chặn để điều tra.

### 6.4. Đối chứng INCONCLUSIVE

Bộ kiểm thử phải **cố ý tạo tình huống thiếu bằng chứng** để chứng minh gate không mở:

- Scanner timeout hoặc bị cancel.
- CodeQL database không chứa module Java bắt buộc.
- ZAP chỉ nhận trang đăng nhập thay vì API nhạy cảm.
- Test BOLA không seed tài nguyên B nên trả `404`.
- Scan chạy commit khác với build định deploy.
- Kết quả thiếu report hoặc report sai schema.
- Finding P1 `suspected` chưa xác minh trước thời hạn triage.
- Job bắt buộc bị `skipped` vì path filter cấu hình sai.

Gate phải ghi rõ **điều kiện nào còn thiếu, ai xử lý, cách tái chạy**, thay vì trả một lời mơ hồ “unknown error”.

## 7. Ma trận 18 ca nền tảng cho policy gate

Các case dưới đây dùng cùng một policy mẫu: nguồn Java/Spring cần Semgrep + CodeQL; API nhạy cảm đã triển khai staging cần authenticated API tests/DAST phù hợp; confirmed P0/P1 chặn; trường hợp thiếu điều kiện bắt buộc là INCONCLUSIVE nếu chưa có blocker xác minh.

| ID | Dữ liệu đầu vào / tình huống | Kết quả mong đợi | Điểm kiểm chứng |
| --- | --- | --- | --- |
| **GATE-01** | Tất cả scan/test bắt buộc hoàn tất, coverage đủ, không blocker | **PASS** | Control case sạch |
| **GATE-02** | Confirmed BOLA P1 với fixture A/B | **FAIL** | Không để kết quả tool khỏe che lỗi |
| **GATE-03** | Confirmed secret exposure P0 | **FAIL** | Điều phối xử lý khẩn, không chờ scan khác |
| **GATE-04** | Semgrep timeout, không có finding đã xác minh | **INCONCLUSIVE** | Timeout không phải sạch |
| **GATE-05** | CodeQL database thiếu module cần kiểm | **INCONCLUSIVE** | Coverage không đủ |
| **GATE-06** | ZAP chỉ quan sát trang login/302, API cần test chưa tới | **INCONCLUSIVE** | Authenticated reachability |
| **GATE-07** | DAST chạy đúng route nhưng không kiểm role B | **INCONCLUSIVE** | Coverage theo role |
| **GATE-08** | Test trả 404 vì resource fixture không tồn tại | **INCONCLUSIVE** | Thiếu precondition |
| **GATE-09** | Quét commit A nhưng phát hành commit B | **INCONCLUSIVE** | Evidence provenance |
| **GATE-10** | Có report rỗng do parser lỗi/schema sai | **INCONCLUSIVE** | Report validation |
| **GATE-11** | Finding đã chứng minh là FP, còn lại đủ coverage | **PASS** | FP có bằng chứng và đúng phạm vi |
| **GATE-12** | Finding mới `suspected P1`, chưa triage, quy định phải xác minh | **INCONCLUSIVE** | Không tự coi false positive |
| **GATE-13** | Confirmed blocker, đồng thời CodeQL timeout | **FAIL** + ghi coverage gap | Vi phạm xác minh có ưu tiên |
| **GATE-14** | Required test `skipped` do filter, không có blocker đã xác minh | **INCONCLUSIVE** | Skip không phải pass |
| **GATE-15** | Nguồn không có HTTP app, ZAP `NOT_APPLICABLE` có phê duyệt; SAST đủ | **PASS** | Applicability minh bạch |
| **GATE-16** | Confirmed P1 có risk exception đã duyệt | **FAIL** ở security finding; release decision theo exception | Giữ residual risk và expiry |
| **GATE-17** | Untrusted PR job có OIDC deploy role trái policy, các scan xanh | **FAIL** | Security của chính pipeline |
| **GATE-18** | Tool/test bị cancel do người dùng nhưng summary ghi `0 alerts` | **INCONCLUSIVE** | Mã thoát và run status |

**Cần kiểm tra hai chiều:** kết quả bảo mật và hành vi release. Ví dụ `GATE-16` vẫn là `FAIL` về nguyên nhân bảo mật đã xác minh; nếu có ngoại lệ hợp lệ thì báo cáo **một quyết định phát hành riêng**. Với `GATE-13`, không bỏ qua lỗi CodeQL timeout dù đã có P1: lưu đồng thời cả `FAIL` và `coverage_gap`.

### 7.1. Ma trận outcome độc lập với số alerts

| Scanner hoàn tất? | Coverage đủ? | Có confirmed blocker? | Finding bắt buộc còn thiếu triage? | Security gate |
| --- | --- | --- | --- | --- |
| Có | Có | Không | Không | **PASS** |
| Có | Có | Có | Không/Có | **FAIL** |
| Không | Bất kỳ | Có | Bất kỳ | **FAIL** + incomplete evidence |
| Không | Bất kỳ | Không | Bất kỳ | **INCONCLUSIVE** |
| Có | Không | Không | Bất kỳ | **INCONCLUSIVE** |
| Có | Có | Không | Có | **INCONCLUSIVE** |

Bảng chỉ là **logic mẫu**, chưa áp mọi ngoại lệ hay phụ thuộc giữa các controls. Nếu dữ liệu bị giả mạo hoặc không thể xác minh provenance, kết luận phải là `INCONCLUSIVE` hoặc cao hơn theo chính sách xử lý integrity, không được cho PASS dựa trên trường JSON tự khai.

## 8. Cơ chế ra quyết định: xác minh điều kiện trước, gom kết quả sau

### 8.1. Pseudocode dễ audit

```text
evaluate_security_gate(policy, evidence):
    if not policy.is_approved_and_current():
        return INCONCLUSIVE("policy version missing or unapproved")

    normalized = validate_and_normalize(evidence)
    gaps = check_required_controls_and_provenance(policy, normalized)
    blockers = verified_blocking_violations(policy, normalized)

    if blockers is not empty:
        return FAIL(
            reasons = blockers,
            coverage_gaps = gaps
        )

    if gaps is not empty:
        return INCONCLUSIVE(
            missing_evidence = gaps,
            owner = resolve_accountable_owner(policy, gaps)
        )

    if unresolved_mandatory_triage(normalized):
        return INCONCLUSIVE("required finding triage unfinished")

    return PASS("No blocking violation in verified policy scope")
```

Hàm `verified_blocking_violations` chỉ sử dụng finding có provenance và classification hợp lệ, không tin `severity` tự khai trong một artifact PR. Nếu report chứa một confirmed blocker nhưng format một phần khác lỗi, engine cần giữ bằng chứng đã xác minh qua kênh tin cậy; không cho parser exception làm mất toàn bộ findings rồi kết luận PASS.

### 8.2. Giữ chi tiết song song với kết luận

```yaml
gate_result: "FAIL"
reasons:
  - "Confirmed P1 BOLA: AUTH-REG-002"
execution_gaps:
  - "CodeQL database extraction incomplete"
coverage_gaps:
  - "Export endpoint not exercised with cross-tenant role"
release_decision: "BLOCKED_BY_CONFIRMED_VIOLATION"
```

Trường `gate_result` là phần tóm tắt, còn `reasons` và `gaps` là thông tin phải giữ. Không để **một nhãn đỏ duy nhất** làm đội sửa lỗi bỏ qua các vấn đề về test coverage trong lần chạy sau.

### 8.3. Không áp ba trạng thái cho dữ liệu không tương thích

`NOT_APPLICABLE` là quyết định **phạm vi** có thể được phê duyệt; `SKIPPED` là sự kiện thực thi; `FALSE_POSITIVE` là kết luận về một **finding**; `PASS` là quyết định của **gate**. Chúng thuộc các cấp khác nhau. Nếu tất cả đều được nhồi vào một field `status`, đội phát triển rất dễ viết điều kiện `status != FAIL => deploy` và vô tình **fail-open**.

## 9. Case PASS: minh chứng đủ điều kiện, không chỉ không có finding

### 9.1. Dữ liệu thử nghiệm

Giả sử API quản lý bài nộp có policy:

- Student A chỉ được đọc/sửa bài thuộc A.
- Student B đọc được bài thuộc B; Teacher chỉ được xem theo quan hệ khóa học.
- Dữ liệu tìm kiếm được bind parameter an toàn.
- Trang lỗi không lộ stack trace.
- Các bộ kiểm tra trên đúng build đang định phát hành.

Fixture PASS gồm:

```yaml
test_case: "GATE-01"
build:
  commit: "fixture-commit-001"
  scanner_target_commit: "fixture-commit-001"
  runtime_artifact: "fixture-image-001"
controls:
  semgrep:
    execution: "completed"
    coverage: "sufficient"
    blocking_findings: []
  codeql:
    execution: "completed"
    coverage: "sufficient"
    blocking_findings: []
  api_authz:
    execution: "completed"
    coverage: "sufficient"
    positive_tests_passed: true
    negative_tests_passed: true
  zap:
    execution: "completed"
    coverage: "sufficient"
    authenticated_context: "verified"
    confirmed_blocking_findings: []
expected_gate: "PASS"
```

Mẫu chỉ dùng các ID giả và không phải một kết quả test thực. Engine còn phải kiểm tra **danh sách controls bắt buộc do policy quyết định**: không được lấy danh sách do chính fixture tự khai làm bằng chứng rằng nó đã kiểm đủ.

### 9.2. Vì sao cần positive controls?

Nếu negative test chỉ `expect 403` khi Student A đọc bài B, API có thể trả `403` vì token sai hoặc cả hệ thống bị chặn. Điều đó **không chứng minh BOLA đã được sửa**. Cần case B đọc bài B được `200`, A đọc bài A được `200`, rồi A đọc bài B bị `403`/`404` theo policy và không lộ dữ liệu.

Nếu positive control thất bại, `authz_api.coverage` không nên ghi `sufficient`. Gate phải chuyển từ PASS sang `INCONCLUSIVE` hoặc `FAIL` về test tùy nguyên nhân đã xác minh; không được đánh giá bằng một assertion rời rạc.

## 10. Case FAIL: vi phạm policy đã được chứng minh

### 10.1. Ví dụ BOLA qua API

Một test A/B với dữ liệu thử nghiệm được phép:

```http
GET /api/submissions/TEST-B-42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Theo chính sách A không được xem bài của B. Nhưng response trên bản test:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"TEST-B-42","owner":"studentB","title":"Fixture only"}
```

Nếu tiền điều kiện đã được xác minh rằng `TEST-B-42` thuộc B, request được xử lý đúng build và không có quyền chia sẻ hợp lệ, đây là **confirmed BOLA**. Khi mức rủi ro vượt ngưỡng gate, kết luận là `FAIL` ngay cả nếu Semgrep/CodeQL không có cảnh báo nào.

### 10.2. Lỗi scanner không nhất thiết là lỗi ứng dụng

Ngược lại, `CodeQL database creation failed` không chứng minh có BOLA. Đây là một **bằng chứng không đầy đủ**. Nếu pipeline cần chặn merge khi CodeQL lỗi, có thể fail **CI job** nhưng phải ghi chính xác `security_gate=INCONCLUSIVE` và `release_decision=BLOCKED_PENDING_EVIDENCE`.

**Tách hai tầng “pipeline exit != 0” và “security vulnerability confirmed”** là yêu cầu quan trọng để giữ chất lượng dữ liệu và tránh triage nhầm.

## 11. Case INCONCLUSIVE: phân loại lý do thay vì gộp chung “lỗi kỹ thuật”

### 11.1. Các nguồn thiếu bằng chứng thường gặp

| Mã nguyên nhân | Tình huống | Vì sao không đủ bằng chứng? | Cách phục hồi |
| --- | --- | --- | --- |
| `TOOL_ERROR` | Semgrep/CodeQL/ZAP bị crash | Không biết tập kiểm tra nào đã hoàn tất | Sửa runner và chạy lại |
| `TIMEOUT` | DAST quá hạn và bị dừng | Một phần route chưa kiểm | Giảm scope hợp lý hoặc tăng tài nguyên đã phê duyệt |
| `AUTH_BLOCKED` | ZAP chỉ thấy login page | Không tới chức năng đã định | Sửa context/token test; xác minh `/api/me` |
| `SCOPE_MISMATCH` | Chỉ scan frontend trong khi backend bắt buộc | Mã Java nhạy cảm không nằm trong scan | Sửa include/exclude và module inventory |
| `BUILD_MISMATCH` | CodeQL scan commit cũ | Kết quả không áp vào artifact dự định | Scan/retest đúng commit/digest |
| `RULESET_MISMATCH` | Rule bắt buộc bị xóa hoặc thay config | Chính sách thực tế không được áp | Dùng ruleset được bảo vệ, ghi version |
| `TEST_SKIPPED` | Authorization regression có `@Disabled` | Không có assertion runtime | Bỏ skip, điều tra blocker |
| `NO_PRECONDITION` | Test BOLA dùng ID không tồn tại | 404 chưa chứng minh chặn trái quyền | Seed fixture/positive control |
| `NO_POSTCONDITION` | POST trả 403 nhưng DB đã ghi | Không chứng minh bảo toàn state | Thêm DB/event/file assertions |
| `PARSER_ERROR` | Report scanner sai schema | Không thể tin số findings | Validate, sửa serializer/parser |
| `EVIDENCE_STALE` | Scan từ build tuần trước | Không rõ thay đổi mới có gây lỗi không | Retest theo commit mới |
| `UNTRIAGED_FINDING` | Finding quan trọng chưa xác nhận | Chưa biết có blocker không | Giao owner, thời hạn triage |
| `UNTRUSTED_PROVENANCE` | PR tự gửi file “PASS” | Không xác minh nguồn sinh report | Trusted aggregator lấy từ run hợp lệ |
| `INCOMPLETE_ROLES` | Chỉ quét student A, không có student B | Không kiểm BOLA cross-account | Bổ sung test persona và ownership |
| `SERVICE_UNAVAILABLE` | Preview không khởi động | Không kiểm được runtime | Sửa môi trường và chạy lại |

**Không nên xử lý mọi trường hợp bằng một nút “Ignore”.** Mỗi mã cần owner, tiêu chí phục hồi và cách tái thử. Nếu có bằng chứng độc lập đã xác nhận vi phạm chặn, vẫn đánh `FAIL` theo quy tắc ưu tiên và ghi những `gaps` này bên cạnh.

### 11.2. “Không áp dụng” khác “không chạy được”

Ví dụ một thư viện thuần xử lý thuật toán không có HTTP endpoint. Theo chính sách được phê duyệt, ZAP HTTP có thể là `NOT_APPLICABLE`; các kiểm tra SAST, dependency, unit tests vẫn phải chạy. Điều kiện cần:

1. Có bằng chứng phạm vi sản phẩm thực sự **không có bề mặt HTTP** tương ứng.
2. Có người/phương pháp duyệt applicability.
3. Trạng thái `NOT_APPLICABLE` được ghi trong báo cáo và không che thiếu kiểm soát khác.
4. Khi sản phẩm thêm API, applicability được đánh giá lại.

Ngược lại, ứng dụng có HTTP API nhưng staging đang lỗi deployment là `INCONCLUSIVE`, **không phải** `NOT_APPLICABLE`. Đổi nhãn chỉ để gate xanh là sai lệch dữ liệu.

### 11.3. Tình huống scan thành công nhưng assertion không đủ

```http
GET /api/grades/GRADE-B-TEST HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Nếu API trả `404`, test chưa thể PASS khi không biết:

- Đã đăng nhập thành A thật chưa?
- Bản ghi `GRADE-B-TEST` có tồn tại và thuộc B không?
- B có thể đọc đúng bản ghi B không?
- 404 do policy che tài nguyên hay do route bị tắt?
- Có read-through cache, export hoặc đường thay thế vẫn lộ không?

Một suite bảo mật tốt yêu cầu **precondition + positive control + negative assertion**. Nếu thiếu một trong các bước bắt buộc, quality gate báo `INCONCLUSIVE` đối với thuộc tính BOLA, không “PASS vì nhận 404”.

## 12. Kiểm chứng với SAST: Semgrep và CodeQL

### 12.1. Ma trận riêng cho Semgrep

| Case | Tình huống | Kết luận cấp kiểm tra | Ảnh hưởng gate nếu bắt buộc |
| --- | --- | --- | --- |
| SG-01 | Scanner hoàn tất, ruleset đã duyệt, toàn bộ module trong scope, không blocker | Passed in scope | Có thể hỗ trợ **PASS** |
| SG-02 | Rule nhận diện nguy cơ injection; triage đã xác nhận và vượt ngưỡng | Confirmed violation | **FAIL** |
| SG-03 | Scanner không được cài hoặc không chạy | Tool missing | **INCONCLUSIVE** |
| SG-04 | `--exclude` bỏ sót package bắt buộc | Scope incomplete | **INCONCLUSIVE** |
| SG-05 | Chỉ báo cáo 0 findings nhưng rule config từ PR tự bỏ check | Untrusted config | **INCONCLUSIVE** hoặc **FAIL** nếu chứng minh vi phạm chính sách pipeline |
| SG-06 | Rule match nhưng code review chứng minh không có sink hoặc đường ảnh hưởng | False positive đã xác minh | Có thể PASS nếu điều kiện khác đủ |
| SG-07 | Test rule thiếu case dương nên rule có thể luôn trả rỗng | Rule coverage inadequate | **INCONCLUSIVE** cho policy kiểm tra rule |
| SG-08 | Scanner hoàn tất trên commit A, release commit B | Build mismatch | **INCONCLUSIVE** |

Chú ý **Semgrep rule và Semgrep CLI** có hành vi exit code khác nhau theo option, cấu hình và phiên bản; ví dụ `--error` có thể khiến findings vi phạm rule trở thành exit code khác 0. Bộ tổng hợp không được mặc định mọi nonzero = tool crash, nhưng cũng không được coi mọi zero = không có lỗ hổng. Phải parse **structured result + execution metadata** đúng với phiên bản wrapper được tổ chức sử dụng.

### 12.2. Ma trận riêng cho CodeQL

| Case | Tình huống | Kết luận cấp kiểm tra | Ảnh hưởng gate |
| --- | --- | --- | --- |
| CQ-01 | Database đầy đủ module, đúng commit/language, query suite bắt buộc chạy thành công | Valid analysis evidence | Hỗ trợ **PASS** trong scope |
| CQ-02 | Source→sink được reviewer xác minh là đường gây injection chặn | Confirmed violation | **FAIL** |
| CQ-03 | Extraction Java lỗi vì build script | Incomplete database | **INCONCLUSIVE** |
| CQ-04 | Query pack khác policy | Rule mismatch | **INCONCLUSIVE** |
| CQ-05 | Analysis thành công nhưng một module không được build | Coverage partial | **INCONCLUSIVE** |
| CQ-06 | Một finding ở dòng cũ biến mất sau refactor nhưng API test vẫn thất bại | Regression still present | **FAIL** khi behavior violation đã xác minh |
| CQ-07 | Finding thuộc dependency/test fixture không deploy và reviewer xác minh rõ | Not applicable/FP theo policy | Không chặn vì chính finding ấy |

CodeQL hữu ích để theo dõi **luồng dữ liệu mã nguồn** và các sink đã được model, nhưng không tự xác định toàn bộ network exposure, trạng thái cloud IAM hoặc business authorization đặc thù. Với vấn đề thuộc runtime cần thêm test phù hợp. Không gắn `PASS` cho toàn module chỉ vì một query không còn match sau khi database trích xuất thiếu class.

### 12.3. Bộ test cho rule mới

Nếu tổ chức viết custom Semgrep/CodeQL rule, cần có:

- **Positive fixture:** mẫu code chứa nguy cơ nằm trong phạm vi rule phải tạo finding.
- **Negative fixture:** code an toàn tương đương không bị flag sai.
- **Variant fixture:** helper/overload/alias/đa module quan trọng.
- **Failure fixture:** rule/parser không chạy được phải tạo trạng thái kiểm tra thất bại.
- **Rule-version check:** gate chỉ dùng ruleset đã phê duyệt, không cho PR tự sửa policy.

Một rule không bắt được ví dụ dương **không thể chứng minh** rằng absence of alerts của rule ấy là bằng chứng an toàn. Một rule quá rộng nhiều false positives cũng cần được chỉnh/test trước khi chuyển thành blocking gate.

## 13. Kiểm chứng với DAST/ZAP: cần đúng danh tính và trạng thái nghiệp vụ

### 13.1. Ma trận ZAP và API test

| Case | Điều kiện | Kết luận | Lý do |
| --- | --- | --- | --- |
| ZAP-01 | Import API, auth test đúng, route nhạy cảm reachable, scenario/assertion đạt | Có evidence hợp lệ | Có thể hỗ trợ PASS |
| ZAP-02 | Response xác nhận BOLA với fixture A/B | **FAIL** | Vi phạm cấp đối tượng |
| ZAP-03 | Chỉ quét login/redirect 302 | **INCONCLUSIVE** | Chưa tới route nghiệp vụ |
| ZAP-04 | Baseline chỉ quét trang chủ, nhưng gate yêu cầu API report/export | **INCONCLUSIVE** | Scope/coverage thiếu |
| ZAP-05 | Scanner bị timeout trong giai đoạn spider | **INCONCLUSIVE** | Chưa hoàn tất |
| ZAP-06 | ZAP báo thiếu header qua response của reverse proxy | Triage theo policy | Không tự biết impact/risk |
| ZAP-07 | Auth context đúng nhưng negative test thất bại, A đọc B | **FAIL** | Regression bảo mật xác nhận |
| ZAP-08 | Tất cả request trả 403 do session hết hạn | **INCONCLUSIVE** | Có thể test xanh giả |
| ZAP-09 | DAST không thấy worker async nhưng policy yêu cầu trạng thái `REJECTED` | **INCONCLUSIVE** nếu không có integration evidence | HTTP crawler không bao phủ worker |

Để kiểm tra ZAP thật sự ở đúng context, nên có một route kiểm tra danh tính (`/api/me` hoặc tương đương theo hợp đồng), dữ liệu A/B và response expected. Với API đa tenant, **GET thành công của user A không thay test user B khác tenant**.

### 13.2. Passive, active và kịch bản có hậu điều kiện

ZAP passive scan có thể đánh giá response/header mà không chủ động sinh nhiều thử nghiệm nguy hiểm. Nhưng nó **không đủ** để chứng minh một hành động bị từ chối ở DB, queue hoặc worker. Active scan có thể hỗ trợ thêm nhưng chỉ được chạy trong scope đã cho phép, có giới hạn request, thời gian, dữ liệu giả và kế hoạch cleanup.

Ví dụ với upload bất đồng bộ:

```text
Given:
  File thử nghiệm vô hại bị validator/scanner mock REJECTED
  Job ID và owner được seed trong staging cô lập

When:
  POST /api/uploads --> 202
  Poll GET /api/uploads/{jobId} tới terminal state
  GET /api/files/{fileId} trong vai user có quyền thử nghiệm

Then:
  State == REJECTED
  Không có signed URL/public artifact
  Không có side effect công bố sai
```

Nếu ZAP chỉ thấy `202` ở request đầu, tình huống **chưa được chứng minh**. Có thể dùng API/integration test kiểm tra worker và trích bằng chứng có kiểm soát rồi đưa vào gate; không ép ZAP phải thực hiện mọi kiểm tra mà công cụ không được thiết kế để quan sát.

### 13.3. Không đẩy tình huống DAST không an toàn lên production

Test negative với tệp lạ, race, retry, cancel, quota, SSRF hoặc thao tác ghi dữ liệu chỉ làm trong staging/sandbox đã được chủ hệ thống cho phép. Nếu không thể chạy dynamic test vì tác động nguy hiểm, cần có **bằng chứng thay thế được duyệt** (integration test, code review, cấu hình và postcondition) và ghi giới hạn; không tự đánh dấu `PASS` hay đòi tấn công hệ thống thật.

## 14. Tri-state gate có thể lập trình và kiểm thử độc lập

### 14.1. Ví dụ engine Python thuần xử lý policy fixtures

Đoạn mã dưới đây là **mô hình quyết định tối giản để giảng dạy**, không phải sản phẩm security gateway có thể triển khai ngay. Nó giả định dữ liệu evidence đã được parser/trusted aggregator xác minh theo schema; mã triển khai thật phải xác minh chữ ký/provenance, nguồn API đáng tin và authorization.

```python
from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class ControlEvidence:
    name: str
    execution: str
    coverage: str
    commit: str
    provenance_ok: bool = True
    assertions_verified: bool = True
    auth_verified: bool = True


@dataclass(frozen=True)
class Finding:
    finding_id: str
    risk: str
    commit: str
    confirmed: bool = False
    triage_pending: bool = False
    provenance_ok: bool = True


@dataclass(frozen=True)
class GateResult:
    verdict: Verdict
    reasons: tuple[str, ...]
    gaps: tuple[str, ...]


def evaluate(
    required: tuple[str, ...],
    target_commit: str,
    controls: list[ControlEvidence],
    findings: list[Finding],
) -> GateResult:
    blockers: list[str] = []
    gaps: list[str] = []

    # Đánh giá finding độc lập với sức khỏe của scanner khác.
    for finding in findings:
        if finding.commit != target_commit or not finding.provenance_ok:
            gaps.append("untrusted_or_stale_finding:" + finding.finding_id)
        elif finding.confirmed and finding.risk in {"P0", "P1"}:
            blockers.append(finding.finding_id)
        elif finding.triage_pending and finding.risk in {"P0", "P1"}:
            gaps.append("unresolved_risk:" + finding.finding_id)

    for control_name in required:
        matches = [c for c in controls if c.name == control_name]
        if len(matches) != 1:
            gaps.append("missing_or_duplicate_control:" + control_name)
            continue
        control = matches[0]
        if not control.provenance_ok or control.commit != target_commit:
            gaps.append("stale_or_untrusted:" + control_name)
        if control.execution != "COMPLETED":
            gaps.append("execution_incomplete:" + control_name)
        if control.coverage != "SUFFICIENT":
            gaps.append("coverage_incomplete:" + control_name)
        if not control.assertions_verified:
            gaps.append("assertions_unverified:" + control_name)
        if control_name in {"zap", "authz_api"} and not control.auth_verified:
            gaps.append("authentication_unverified:" + control_name)

    if blockers:
        return GateResult(Verdict.FAIL, tuple(blockers), tuple(gaps))
    if gaps:
        return GateResult(Verdict.INCONCLUSIVE, (), tuple(gaps))
    return GateResult(Verdict.PASS, (), ())
```

**Đặc điểm quan trọng:** confirmed blockers được tính **trước** khi xét thiếu coverage; vì vậy blocker đã xác minh và CodeQL timeout cho `FAIL` kèm gap. Nếu không có blocker mà Semgrep bị timeout, kết quả `INCONCLUSIVE`. Chỉ `COMPLETED + SUFFICIENT` trên mọi control bắt buộc với provenance/commit đúng mới đủ điều kiện PASS.

### 14.2. Đơn giản hóa có chủ đích

Mã trên **chưa xử lý** nhiều vấn đề production:

- Phê duyệt policy và phiên bản policy.
- Registry nguồn tin cậy cho mandatory controls và exceptions.
- Thời hạn freshness, artifact digest, cryptographic attestations.
- Trường hợp `NOT_APPLICABLE` đã phê duyệt.
- Severity/risk theo tài sản, thời gian triage và nhiều mức ngưỡng.
- Scan output có nhiều findings cùng root cause, false positive và duplicate.
- Finding được xác minh trên phiên bản khác nhưng vẫn ảnh hưởng bản hiện tại.
- Định nghĩa riêng của release gate, approvals, branch protections.
- Chi phí/độ tin cậy của parser JSON/SARIF và credential của reporter.

Đây là các phần cần mở rộng **có test** trong hệ thống thật. Không đặt một script ví dụ vào pipeline production rồi coi nó là security policy engine đã được phê duyệt.

### 14.3. Dùng bộ unit test để kiểm tra chính logic gate

```python
import unittest


REQUIRED = ("semgrep", "codeql", "authz_api", "zap")
COMMIT = "fixture-commit-A"


def healthy_controls():
    return [
        ControlEvidence(name, "COMPLETED", "SUFFICIENT", COMMIT)
        for name in REQUIRED
    ]


class SecurityGatePolicyTests(unittest.TestCase):
    def test_pass_when_all_required_evidence_is_valid(self):
        result = evaluate(REQUIRED, COMMIT, healthy_controls(), [])
        self.assertEqual(Verdict.PASS, result.verdict)

    def test_fail_on_confirmed_blocker(self):
        findings = [
            Finding("BOLA-01", "P1", COMMIT, confirmed=True)
        ]
        result = evaluate(
            REQUIRED, COMMIT, healthy_controls(), findings
        )
        self.assertEqual(Verdict.FAIL, result.verdict)
        self.assertIn("BOLA-01", result.reasons)

    def test_inconclusive_when_scanner_times_out(self):
        controls = healthy_controls()
        controls[0] = ControlEvidence(
            "semgrep", "TIMEOUT", "PARTIAL", COMMIT
        )
        result = evaluate(REQUIRED, COMMIT, controls, [])
        self.assertEqual(Verdict.INCONCLUSIVE, result.verdict)

    def test_inconclusive_when_authentication_not_verified(self):
        controls = healthy_controls()
        controls[-1] = ControlEvidence(
            "zap", "COMPLETED", "SUFFICIENT", COMMIT,
            auth_verified=False
        )
        result = evaluate(REQUIRED, COMMIT, controls, [])
        self.assertEqual(Verdict.INCONCLUSIVE, result.verdict)

    def test_fail_retains_coverage_gap(self):
        controls = healthy_controls()
        controls[1] = ControlEvidence(
            "codeql", "TOOL_ERROR", "PARTIAL", COMMIT
        )
        findings = [
            Finding("SECRET-01", "P0", COMMIT, confirmed=True)
        ]
        result = evaluate(REQUIRED, COMMIT, controls, findings)
        self.assertEqual(Verdict.FAIL, result.verdict)
        self.assertTrue(result.gaps)

    def test_inconclusive_when_build_differs(self):
        controls = healthy_controls()
        controls[0] = ControlEvidence(
            "semgrep", "COMPLETED", "SUFFICIENT", "old-commit"
        )
        result = evaluate(REQUIRED, COMMIT, controls, [])
        self.assertEqual(Verdict.INCONCLUSIVE, result.verdict)


if __name__ == "__main__":
    unittest.main()
```

Các test này chỉ mô phỏng data của policy engine, **không chạy Semgrep, CodeQL, ZAP**. Trong nhiệm vụ viết tài liệu này cũng không tạo file `test_gate.py` hay chạy Python. Khi tích hợp thật, cần test end-to-end runner và kiểm tra sai sót khi evidence API/SARIF thay đổi.

### 14.4. Một số ca cần bổ sung vào suite

- Thiếu `semgrep` hoàn toàn dù `codeql` và `zap` có kết quả.
- Hai bản ghi `zap` trùng nhau từ hai build khác nhau.
- Finding P1 `triage_pending` chưa xác minh; không tự coi PASS.
- Finding P3 đã xác minh nhưng không chặn theo chính sách mẫu; vẫn phải được theo dõi, không xóa khỏi report.
- Report bị cắt giữa JSON, parser trả error.
- Có confirmed P1 và đồng thời Semgrep không có provenance.
- Một control được đánh `NOT_APPLICABLE` nhưng không có approval hợp lệ.
- Policy version của run khác bản đã phê duyệt.

Với hệ thống lớn, bộ test chính sách nên được chạy khi **chính policy, exception rule, threshold, parser hoặc CI workflow thay đổi**, không chỉ khi mã ứng dụng thay đổi.

## 15. Mutation testing cho quality gate: cố tình làm bằng chứng hỏng

Một phương pháp hữu ích là **policy mutation testing**: thay đổi có kiểm soát các thuộc tính của fixture để xem gate có chuyển trạng thái đúng không. Đây là phép thử bộ máy ra quyết định, không phải hành động gây hại lên ứng dụng thật.

| Mutation an toàn trên fixture | Từ PASS kỳ vọng chuyển thành | Lỗi gate phát hiện được |
| --- | --- | --- |
| Đổi Semgrep execution sang `TIMEOUT` | INCONCLUSIVE | Fail-open khi công cụ lỗi |
| Xóa hẳn control CodeQL | INCONCLUSIVE | Chỉ kiểm tra result hiện có |
| Đổi commit scanner sang commit cũ | INCONCLUSIVE | Evidence stale |
| Tắt authenticated context của ZAP | INCONCLUSIVE | Quét login nhưng báo PASS |
| Đổi positive authz test sang `failed` | INCONCLUSIVE hoặc FAIL tùy bằng chứng | Test xanh giả do chặn mọi người |
| Thêm confirmed P1 BOLA | FAIL | Gate không đọc kết quả triage |
| Thêm confirmed P1 khi CodeQL timeout | FAIL + gap | Kết luận ưu tiên sai |
| Thêm finding P1 chưa triage | INCONCLUSIVE | Mặc định chưa xác minh là an toàn |
| Đổi report schema version | INCONCLUSIVE | Tin parser output lỗi |
| Đánh `NOT_APPLICABLE` không có lý do | INCONCLUSIVE | Che skipped bằng N/A |
| Cho PR tự sửa required controls | FAIL hoặc INCONCLUSIVE theo policy | Không có nguồn policy tin cậy |
| Thêm exception hết hạn | Không làm security gate PASS | Ngoại lệ giả/hết hiệu lực |

### 15.1. Quy tắc mutation không được đánh lừa

Một test case kiểu “đổi timeout rồi pipeline không deploy” chưa đủ nếu cổng trả `FAIL: Vulnerability Found` thay vì `INCONCLUSIVE: Scanner Timeout`. Trong **tầng phát hành**, cả hai đều bị block, nhưng trong **tầng phân tích bảo mật**, lý do và chủ sở hữu là khác nhau.

### 15.2. Kiểm tra khả năng độc lập

Nên để policy tests dùng **fixture sinh bên ngoài đường code của scanner**, không cho cùng một helper “tạo report” vừa đặt input vừa tự đặt expected verdict. Nếu hai phần cùng dùng một bug mapping, test có thể PASS dù policy engine sai. Viết expected outcomes bằng bảng được reviewer xác nhận trước và so sánh với output thật.

### 15.3. Test thay đổi policy

Giả sử P1 chặn nhưng P2 không chặn. Khi một tổ chức quyết định P2 về secret exposure cũng phải block:

1. Cập nhật `policy_version`.
2. Thêm case `P2 secret exposure -> FAIL`.
3. Giữ case `P2 low-impact config -> tracked` nếu chính sách vẫn cho phép.
4. Chạy unit policy tests, integration aggregator tests, kiểm tra dashboards.
5. Yêu cầu review/approval với thay đổi ảnh hưởng release.

**Không điều chỉnh threshold im lặng** để sửa một pipeline đỏ mà không ghi người có quyền phê duyệt.

## 16. Triage false positive không được biến thành cơ chế bỏ qua bằng chứng

### 16.1. Tách các trường hợp

| Tình huống | Kết luận đúng | Việc cần làm |
| --- | --- | --- |
| Semgrep match `getOriginalFilename()` nhưng object key do server sinh và không dùng filename làm path | Có thể FP của rule cụ thể | Code review + path/sink test |
| CodeQL báo injection nhưng sink thực dùng parameter binding và query model bị giới hạn | Có thể FP sau khi xác minh | Ghi source→sink, query pack và bằng chứng |
| ZAP thấy `Server: nginx` | Fingerprinting; rủi ro theo policy | Không gọi Critical chỉ vì banner |
| ZAP chỉ thấy login và không tìm BOLA | Coverage gap | Sửa auth và test A/B |
| CodeQL query không chạy trên Java module | Coverage gap/tool error | Không đánh FP |
| Test âm trả 404 nhưng B resource không tồn tại | Test invalid | Sửa fixture, chưa kết luận |
| Confirmed BOLA trên staging, production chưa deploy bản sửa | Remediation chưa đủ bằng chứng runtime | Giữ finding mở theo policy |
| Một CVE không áp do dependency chỉ là test scope | Not applicable nếu chứng minh | Lưu artifact/dependency evidence |

False positive phải là **kết luận có chứng cứ về một cảnh báo**, không phải tên trạng thái để “làm xanh CI”. Suppression nên có scope hẹp, lý do, reviewer, commit/rule ID và thời hạn xem lại. Khi code path hoặc runtime exposure thay đổi, cần triage lại.

### 16.2. Không lẫn “scanner false negative” và “chưa thử”

Chỉ nói **false negative của công cụ/rule** khi:

1. Lỗ hổng đã được xác minh.
2. Rule/suite **được kỳ vọng phát hiện loại lỗi đó** trong scope và ngôn ngữ hỗ trợ.
3. Scanner đã chạy đúng build/scope, không bị lỗi.
4. Công cụ không tạo finding phù hợp.

Nếu ZAP chưa đăng nhập, không thể gọi đó là “ZAP false negative của BOLA”. Nếu Semgrep không được cấu hình để tìm lỗi authorization logic, không thể kết luận rằng toàn bộ Semgrep bị FN chỉ vì test A/B tìm ra lỗi. Đây là **coverage/technique limitation**.

### 16.3. Phân quyền reviewer

Người viết code sửa finding có thể cung cấp bằng chứng, nhưng với finding rủi ro cao nên có reviewer độc lập theo policy. Không để người đóng PR đơn phương:

- Tự xóa mandatory control.
- Thay threshold release.
- Đánh một confirmed blocker thành FP không có review.
- Duyệt exception của chính mình.
- Sửa evidence đã được lưu và giữ nguyên timestamp/approval.

Phân quyền quản trị policy cũng là một phần của security quality gate.

## 17. Pipeline GitHub Actions: block cả FAIL lẫn INCONCLUSIVE, nhưng báo đúng lý do

### 17.1. Khung workflow minh họa

```yaml
name: security-evidence-gate-example
on:
  pull_request:

permissions:
  contents: read

jobs:
  policy-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Test deterministic gate policy
        run: python -m unittest discover -s tests/policy

  security-gate:
    needs: [policy-tests]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      # Thực tế phải có các job SAST/DAST/evidence collector
      # đã được phê duyệt và trusted evidence ingestion.
      - name: Evaluate approved policy on trusted evidence
        run: |
          echo "Placeholder: trusted aggregator required"
          exit 1
```

**Không coi snippet là pipeline sẵn sàng sử dụng.** Job `security-gate` cố ý thất bại vì chưa có aggregator; nó không bao giờ được tự cho PASS. Để triển khai:

- Dùng source policy đã được bảo vệ; PR không thể tự thay required checks.
- Tạo các job Semgrep/CodeQL/DAST/test cụ thể, đúng scope và tách secret/trust tier.
- Collector có quyền đọc kết quả hợp lệ và xác minh provenance, schema, build và coverage.
- Tạo một **structured report** có verdict và reasons; job trả nonzero cho cả FAIL và INCONCLUSIVE theo release policy.
- Không cho job collect chỉ dựa vào output tự khai của PR để cho phép deploy.
- Cấu hình required checks ở repository rules/branch protection ngoài workflow nếu cần.
- Actions và runtime cần pin theo full SHA/digest và review updates trong hệ thống thật; version tags ở đây chỉ minh họa.

### 17.2. Pseudocode tổng hợp release status

```text
if security_gate_result == "PASS":
    mark_security_check_success_for_scope()
elif security_gate_result == "FAIL":
    mark_security_check_failure("confirmed security policy violation")
elif security_gate_result == "INCONCLUSIVE":
    mark_security_check_failure("required evidence missing")
else:
    mark_security_check_failure("invalid gate result")

record_all_reasons_gaps_policy_version_and_build()
```

GitHub check run có nhiều cách biểu thị kết quả, nhưng **trạng thái riêng của security gate** nên được lưu ở structured report, không chỉ suy từ `exit 1`. Nếu tổ chức có cơ chế ngoại lệ, phải có **release decision** độc lập với kết luận bảo mật và audit đầy đủ.

### 17.3. Tình huống skipped jobs

Một job bắt buộc có thể không chạy vì path filters, điều kiện `if`, merge conflict hoặc workflow file bị thay đổi. Nền tảng CI có thể hiển thị skipped với ngữ nghĩa riêng; policy engine phải kiểm tra **bộ controls được yêu cầu so với thực tế đã chạy**. Không được chỉ lấy kết quả từ jobs xuất hiện rồi tính tất cả đều pass.

Ví dụ với PR chỉ sửa workflow/policy, có thể cần **kiểm tra nghiêm ngặt hơn** vì thay đổi làm ảnh hưởng chính cổng chất lượng. Cơ chế bắt buộc ngoài workflow giúp giảm nguy cơ PR tự xóa job.

### 17.4. Không trao secret để “cứu” một scan

Nếu CodeQL Java build cần dependency từ registry riêng, không đưa secret production vào job chạy scripts PR chưa duyệt chỉ để tăng coverage. Có thể dùng mirror/read-only test credential được đánh giá cẩn thận, sandbox hoặc kiểm tra theo giai đoạn trusted phù hợp. Nếu không thể chạy an toàn, báo **INCONCLUSIVE** và escalate; security gate không được yêu cầu hành vi phá trust boundary để đạt PASS.

## 18. Độ bao phủ có mẫu số: chính sách cần kiểm tra cái gì?

### 18.1. Đừng lấy số route tìm thấy làm tổng số test thành công

Giả sử một dự án có 24 tình huống API theo policy, gồm các tổ hợp:

```text
route x method x role x object-owner x state x expected-decision
```

Một ZAP spider phát hiện đủ URL chưa có nghĩa đã thử đầy đủ HTTP methods, role và trạng thái. Ngay cả khi gửi request, đó chưa phải bằng chứng rằng **security invariant** đã được kiểm tra.

Các mức có thể định nghĩa:

| Mức | Điều kiện đạt | Ví dụ |
| --- | --- | --- |
| `discovered` | Biết operation thuộc phạm vi | `GET /api/grades/{id}` trong OpenAPI |
| `reachable` | Request tới được handler trong context xác thực hợp lệ | Student A nhận response của endpoint |
| `exercised` | Scenario được chạy với fixture/tiền điều kiện | A hỏi bài đã seed thuộc B |
| `asserted` | Có oracle kiểm tra quyết định/response/hậu điều kiện | Expected deny và không lộ field B |
| `verified` | Kết quả đáng tin, đúng build, được review theo tiêu chí | Test pass, record evidence, suite healthy |

Nếu 24 case bắt buộc đã được định nghĩa, nhưng chỉ 22 được exercise, 18 có assertion và 15 được verified:

```text
Execution coverage = 22 / 24 = 91.7%
Assertion coverage = 18 / 24 = 75.0%
Verified coverage  = 15 / 24 = 62.5%
```

**Đây là ví dụ số học.** Cần công bố mẫu số 24 và tiêu chí từng mức. Không được dùng 22/22 để báo “100% coverage” chỉ vì bỏ hai case chưa chạy khỏi denominator.

### 18.2. Ngưỡng rủi ro quan trọng hơn tỷ lệ tổng

Giả sử policy mẫu yêu cầu:

- **100% các case bắt buộc mức rủi ro cao** phải verified.
- Các case khác đạt tối thiểu **95% verified coverage** trong phạm vi đã phê duyệt.
- Không có confirmed P0/P1, không có control bắt buộc bị missing/invalid.

Nếu 95% case thông thường được verified nhưng một **cross-tenant download** mức cao chưa được thử, không thể PASS. Gate **INCONCLUSIVE** vì thiếu case bắt buộc; nếu case đó đã chứng minh bị lộ dữ liệu, kết quả là **FAIL**.

Các ngưỡng 100% và 95% ở đây **chỉ là ví dụ chính sách**, không phải chuẩn bắt buộc của OWASP hoặc mọi pipeline. Chủ hệ thống có thể chọn mức khác theo giá trị dữ liệu, rủi ro, ngân sách kiểm tra và tiêu chuẩn tổ chức.

### 18.3. Tỷ lệ có trọng số rủi ro

Nếu chính sách dùng trọng số `w_i` đã phê duyệt cho case `i` và cờ `verified_i` bằng 1 khi có đủ bằng chứng:

\[
\mathrm{WeightedCoverage}
= \frac{\sum_{i=1}^{N}w_i\cdot \mathrm{verified}_i}
{\sum_{i=1}^{N} w_i}
\]

Ví dụ:

| Nhóm case | Số case | Trọng số mỗi case | Đã verified | Điểm hoàn thành |
| --- | ---: | ---: | ---: | ---: |
| Cross-tenant authorization | 4 | 5 | 3 | 15/20 |
| Upload/state transitions | 4 | 3 | 4 | 12/12 |
| Error headers | 8 | 1 | 8 | 8/8 |
| **Tổng** | **16** | — | **15** | **35/40 = 87,5%** |

Tỷ lệ `15/16 = 93,75%` trông cao nhưng case authorization còn thiếu có trọng số lớn. Tuy nhiên **weighted coverage vẫn không được thay thế điều kiện “mọi case bắt buộc mức cao phải verified”** nếu policy có hard gate. Không tự thay trọng số sau khi chạy để đạt mục tiêu.

### 18.4. Điều kiện “không áp dụng” phải được tính đúng

Nếu chức năng không có API, một số test DAST có thể được loại khỏi mẫu số **sau khi có quyết định applicability được duyệt**, và lý do phải được hiển thị. Nếu chỉ tạm không deploy được staging, case đó vẫn thuộc mẫu số và có trạng thái `blocked`; không được xóa để tăng coverage.

## 19. Phân biệt security gate, release gate và ngoại lệ

### 19.1. Cấp quyết định khác nhau

```mermaid
flowchart TD
    A["Evidence & policy version"] --> B["Security gate<br/>PASS / FAIL / INCONCLUSIVE"]
    B --> C{"Security PASS?"}
    C -->|"Có"| D["Release checklist<br/>functional, approval, provenance"]
    C -->|"Không"| E{"Authorized exception?<br/>Policy cho phép?"}
    E -->|"Không"| F["Release blocked"]
    E -->|"Có"| G["Document residual risk<br/>scope + owner + expiry"]
    G --> D
    D --> H{"Các điều kiện khác đạt?"}
    H -->|"Có"| I["Eligible for release"]
    H -->|"Không"| F
```

Một exception không đổi chữ **FAIL** thành “lỗ hổng đã sửa”, và cũng không biến `INCONCLUSIVE` thành “đã có đủ bằng chứng”. Trường hợp **thiếu bằng chứng** khó chấp nhận hơn một lỗ hổng đã hiểu rõ vì chưa biết rủi ro thực; nếu tổ chức cho phép một ngoại lệ vận hành, phải quy định thẩm quyền và giới hạn rõ hơn, không dùng cùng biểu mẫu tự động cho mọi ca.

### 19.2. Hồ sơ ngoại lệ được chấp thuận

| Trường | Yêu cầu |
| --- | --- |
| `exception_id` | Định danh duy nhất và link finding/gap |
| `policy_clause` | Điều khoản đang đề nghị lệch |
| `reason` | Lý do kinh doanh/kỹ thuật có thể kiểm tra |
| `asset_and_scope` | Service, môi trường, route/release cụ thể |
| `residual_risk` | Rủi ro còn tồn tại và tác động có thể xảy ra |
| `compensating_controls` | Các kiểm soát bù trừ thực sự có hiệu lực |
| `owner` | DRI và accountable owner |
| `approver` | Người có thẩm quyền, không chỉ tác giả patch |
| `approved_at` / `expires_at` | Thời hạn xác định, không vô hạn |
| `remediation_plan` | Cách sửa hoặc hoàn thiện evidence |
| `review_trigger` | Khi exploit/asset/exposure thay đổi phải đánh giá lại |
| `audit_evidence` | Bằng chứng đã khử nhạy cảm |

Ví dụ exception đã hết hạn không được đưa vào `active_exceptions` chỉ vì ticket còn trạng thái `approved`. Gate cần kiểm tra **thời gian hiện tại theo timezone/policy**, phiên bản điều khoản, scope và thẩm quyền. Với confirmed exploitation/secret compromise, quy trình incident có thể được ưu tiên hơn SLA/exception thông thường.

### 19.3. Chính sách giữ debt cũ và chặn debt mới

Tổ chức đôi khi có backlog finding tồn tại trước khi áp quality gate. Một mô hình được phê duyệt có thể:

1. Tạo **baseline findings** có ID, risk, owner và due date.
2. Chặn **finding mới** trên PR theo ngưỡng đã định.
3. Theo dõi debt cũ, aging và quá hạn; không xóa khỏi báo cáo.
4. Yêu cầu gate nghiêm ngặt hơn trên protected branch/release, nhất là tài sản critical.
5. Nếu PR tăng exposure của finding baseline, review lại risk và điều kiện release.

**Không dùng baseline để che lỗi mới** dưới tên cũ khi root cause/asset khác, và không reset thời hạn của finding gốc mỗi lần scan. Cổng chất lượng chỉ đáng tin khi việc triage, dedup và quản trị debt minh bạch.

### 19.4. Quyền của chính policy engine

Policy engine, parser và collector là thành phần có thể ảnh hưởng quyết định phát hành, nên cần:

- Source và config được bảo vệ, thay đổi qua review.
- Credentials tối thiểu; không chạy scripts PR với quyền deploy.
- Input validation và artifact size limits.
- Kiểm soát dependency/cập nhật công cụ.
- Audit không sửa được tùy tiện với policy version, build, người phê duyệt.
- Test tránh fail-open khi parser lỗi, network lỗi hoặc thiếu required job.

Một pipeline đánh giá bảo mật nhưng có thể bị PR tự sửa `if` để bỏ job **không chứng minh được chính sách**.

## 20. Mẫu báo cáo quality gate không che khoảng trống

### 20.1. Mẫu YAML cho một run có FAIL và INCOMPLETE song song

```yaml
assessment_id: "SEC-GATE-EXAMPLE-008"
service: "learning-grades-api-example"
environment: "staging"
policy:
  id: "SEC-GATE-v1.2"
  approved: true
build:
  source_commit: "fixture-commit-008"
  artifact_digest: "sha256:example-not-a-real-digest"
  staging_deployment_matches_artifact: true
required_controls:
  - "semgrep"
  - "codeql"
  - "authz_api"
  - "zap"
evidence:
  semgrep:
    execution: "completed"
    coverage: "sufficient"
    findings_confirmed_blocking: 0
  codeql:
    execution: "tool_error"
    coverage: "incomplete"
    reason: "Java extraction failed"
  authz_api:
    execution: "completed"
    coverage: "sufficient"
    verified_violation: "BOLA-EXAMPLE-01"
    affected_case: "student-A reads student-B grade"
  zap:
    execution: "completed"
    coverage: "auth_blocked"
    reason: "Expected API requests received login redirect"
triage:
  - finding_id: "BOLA-EXAMPLE-01"
    classification: "confirmed"
    risk_tier: "P1"
    owner: "grades-backend-team"
gate:
  result: "FAIL"
  reasons: ["Confirmed P1 BOLA-EXAMPLE-01"]
  gaps:
    - "CodeQL Java database unavailable"
    - "ZAP authenticated API coverage incomplete"
release:
  decision: "BLOCKED_BY_CONFIRMED_VIOLATION"
  exception_applied: false
audit:
  evidence_is_synthetic: true
  secrets_or_personal_data_in_report: false
  verifier: "security-reviewer-example"
```

Đây là **dữ liệu minh họa**, không phải kết quả quét thật. Chính sách xác định `FAIL` vì đã có BOLA được xác minh; lỗi CodeQL và ZAP được giữ dưới `gaps` để đội kỹ thuật còn biết việc phải hoàn tất sau khi sửa BOLA.

### 20.2. Cùng build nhưng không có finding đã xác minh

Nếu bỏ finding BOLA mà CodeQL vẫn `tool_error`, ZAP vẫn `auth_blocked` thì:

```yaml
gate:
  result: "INCONCLUSIVE"
  reasons: []
  gaps:
    - "CodeQL Java database unavailable"
    - "ZAP authenticated API coverage incomplete"
release:
  decision: "BLOCKED_PENDING_EVIDENCE"
```

**Không phải PASS.** Khi sửa CodeQL extraction, authenticated ZAP context và các controls bắt buộc chạy đủ, mới có cơ sở tính lại kết luận. Nếu sau khi chạy lại xuất hiện blocker mới, gate sẽ là FAIL.

### 20.3. Cấu trúc dashboard cần tránh hiểu lầm

| Cột báo cáo | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Target/build | `fixture-commit-008` | Các kết quả thuộc cùng bản |
| Policy | `SEC-GATE-v1.2` | Ngưỡng và scope |
| Security gate | `FAIL` | Có vi phạm confirmed |
| Execution health | `partial` | Một số scanner lỗi |
| Coverage | `incomplete` | Bề mặt chưa kiểm đủ |
| Confirmed blockers | `1` | Finding chặn đã được triage |
| Unresolved triage | `0` | Không có alert bắt buộc còn treo |
| Required controls missing | `codeql, zap-auth` | Việc phải sửa ở môi trường scan |
| Release decision | `blocked` | Không cho promote theo policy |
| DRI | `grades-backend-team` | Người chịu trách nhiệm finding |
| Scan owner | `devsecops-platform-team` | Người sửa lỗi tool/coverage |

Nếu dashboard chỉ hiển thị một con số `security_score=80`, rất khó phân biệt sự cố runner với confirmed BOLA. Đừng để chỉ số tổng che nguyên nhân và accountability.

## 21. Case study: từ cổng xanh giả tới ba kết luận đúng

### 21.1. Bối cảnh

Nhóm xây API kết quả học tập với các controls bắt buộc:

- Semgrep theo ruleset bảo mật Java và cấu hình Spring.
- CodeQL phân tích module backend.
- API authorization regression với student A/B và giảng viên đúng lớp.
- ZAP trên staging với authenticated context.

**Mục tiêu gate:** không cho release nếu confirmed P0/P1, và không pass khi bất kỳ control bắt buộc nào chưa có bằng chứng đáng tin. Các ngưỡng và vai trò do chủ sản phẩm/AppSec phê duyệt trước khi chạy.

### 21.2. Lượt chạy thứ nhất – “0 alerts” nhưng thực ra không đủ bằng chứng

Kết quả ghi nhận:

| Control | Quan sát | Kết luận |
| --- | --- | --- |
| Semgrep | Hoàn tất, không có confirmed P0/P1 trong phần Java đã quét | Tín hiệu hợp lệ cho phần SAST |
| CodeQL | Build Java extractor bị lỗi, database không đủ | **INCONCLUSIVE** |
| API authz | Negative test trả 404 nhưng không seed resource B | **INCONCLUSIVE** |
| ZAP | Chỉ nhận `302` về login | **INCONCLUSIVE** |

Pipeline cũ kiểm `if no high_alerts then PASS` và trả xanh. **Đó là fail-open của policy gate**. Kết luận đúng của lượt này là **INCONCLUSIVE**, release chờ hoàn thiện bằng chứng. Chưa có cơ sở kết luận API không có BOLA.

### 21.3. Lượt chạy thứ hai – khôi phục coverage và phát hiện lỗi thật

Nhóm sửa runner CodeQL, seed fixture B, xác minh A/B identity ở API và cấu hình ZAP context. Kết quả:

- CodeQL hoàn tất trên đúng commit, không tìm nguồn→sink chặn theo query hiện có.
- Student B đọc được điểm B (positive control).
- Student A đọc được điểm B và nhận nội dung trái policy (negative test thất bại).
- ZAP được cấu hình đúng, request/response xác nhận hành vi trên staging.
- Semgrep không có finding tương ứng; đây **không làm mất giá trị của finding BOLA**.

Kết luận gate: **FAIL** vì BOLA đã xác minh; giao backend owner sửa policy/Repository. Báo cáo ghi rõ Semgrep không được coi là công cụ đã phủ toàn bộ business authorization.

### 21.4. Lượt chạy thứ ba – sửa đúng nguyên nhân và xác minh

Bản sửa:

1. Ràng buộc query theo owner/tenant, policy teacher/course theo ngữ cảnh đáng tin.
2. Bổ sung MockMvc/integration tests: B đọc B được phép; A đọc B bị từ chối; teacher đúng lớp được phép, teacher khác lớp bị từ chối.
3. Kiểm tra endpoint list/export/bulk nếu dùng cùng dữ liệu.
4. Retest trên đúng staging image digest đã sửa, đảm bảo ZAP authentication vẫn hợp lệ.
5. Chạy lại Semgrep/CodeQL đúng policy version và module scope.
6. Kiểm tra hậu điều kiện, request logs đã khử nhạy cảm và các scanner không lỗi.

Khi toàn bộ **mandatory evidence** đạt và không có confirmed blocker, gate có thể là **PASS trong scope**. Finding chỉ được đóng theo định nghĩa `verified` của tổ chức; triển khai production cần quyết định release và bằng chứng rollout riêng.

### 21.5. Bài học chính từ ba lượt

| Lượt | Finding đã xác minh | Coverage bắt buộc | Gate đúng | Hành động |
| --- | --- | --- | --- | --- |
| 1 | Chưa xác định | Thiếu CodeQL/authz/ZAP | **INCONCLUSIVE** | Sửa evidence/runner/fixture |
| 2 | BOLA P1 | Đủ để xác minh lỗi | **FAIL** | Sửa nguyên nhân và test hồi quy |
| 3 | Không còn blocker trong scope | Đủ theo policy | **PASS** | Xem release approvals/rollout |

Việc **cùng một ứng dụng** đi qua INCONCLUSIVE → FAIL → PASS là hợp lý: thay đổi đầu tiên chỉ làm **bằng chứng tốt hơn** nên lộ lỗi thật, thay đổi thứ hai mới **khắc phục lỗi**. Không gọi lượt 1 “an toàn hơn” lượt 2 chỉ vì lượt 1 có ít cảnh báo.

## 22. Bài tập: chọn PASS, FAIL hay INCONCLUSIVE

Mọi tình huống dưới đây là **fixture giả định** theo policy mẫu chặn confirmed P0/P1 và yêu cầu đủ evidence cho các controls bắt buộc. Hãy tự xác định kết luận trước khi xem đáp án.

### Bài 1 – Scanner trống kết quả

Semgrep báo 0 alerts. CodeQL không có SARIF vì runner bị kill do hết RAM. API tests và ZAP đều đạt.

**Đáp án:** **INCONCLUSIVE**, vì CodeQL bắt buộc chưa hoàn tất. Khôi phục build/extractor, không gọi CodeQL false positive.

### Bài 2 – Có blocker và có tool error

API test có fixture A/B xác nhận student A xem được điểm B. Cùng lúc ZAP timeout.

**Đáp án:** **FAIL**, giữ `ZAP timeout` trong coverage gaps. Vi phạm đã xác minh có ưu tiên; thiếu ZAP vẫn cần xử lý.

### Bài 3 – Hành vi đúng nhưng kết quả stale

Semgrep, CodeQL, ZAP và API tests đều PASS trên commit `abc`. Release sẽ phát hành commit `def` có thay đổi Controller.

**Đáp án:** **INCONCLUSIVE** cho bản `def` nếu policy yêu cầu exact-build evidence. Chạy lại controls phù hợp trên build/commit dự định.

### Bài 4 – False positive có đủ bằng chứng

Semgrep flag `getOriginalFilename()` trong Service. Code review cho thấy filename chỉ dùng làm label, object key do server sinh và file không thoát quarantine. Reviewer xác minh không có sink nguy hiểm; mọi kiểm tra khác đầy đủ.

**Đáp án:** Có thể **PASS** nếu classification FP hợp lệ theo policy và không còn blockers/gaps. Ghi phạm vi suppression và lý do; không tắt toàn bộ rule.

### Bài 5 – Test BOLA trả 404

Negative test A GET B trả `404`. Nhưng test B GET B cũng trả `404` vì object B chưa được tạo.

**Đáp án:** **INCONCLUSIVE**. Test chưa chứng minh policy; seed object B, assert owner và positive control.

### Bài 6 – Finding suspected mức cao

CodeQL cho một source→sink cảnh báo High, chưa xác minh có reachability thật. Người phụ trách chưa triage; các controls khác hoàn tất.

**Đáp án:** **INCONCLUSIVE** nếu policy yêu cầu triage finding ở mức đó trước release. Có thể chặn tạm theo risk policy, nhưng chưa gọi confirmed vulnerability chỉ từ nhãn High.

### Bài 7 – Build không có HTTP

Một thư viện xử lý nội bộ không có HTTP runtime. Policy đã duyệt cho ZAP `NOT_APPLICABLE` với lý do rõ và các controls còn lại đủ.

**Đáp án:** **PASS trong scope**, nếu bằng chứng không có bề mặt HTTP và approval applicability hợp lệ. Không tự động coi skipped vì lỗi deployment là N/A.

### Bài 8 – Exception được duyệt

API có confirmed finding P1. Risk authority chấp thuận ngoại lệ có giới hạn, mitigation và ngày hết hạn, đúng scope release.

**Đáp án:** **Security gate = FAIL** về finding kỹ thuật. **Release decision** có thể `APPROVED_RISK_EXCEPTION` nếu policy cho phép; ghi residual risk, owner và expiry. Không sửa gate verdict thành PASS.

### Bài 9 – ZAP thấy login page

ZAP baseline trả 0 alerts. Các trang API private chỉ xuất hiện trong OpenAPI nhưng mọi request thực tế bị redirect đến login.

**Đáp án:** **INCONCLUSIVE** cho DAST authenticated coverage. Kiểm session/identity, chỉnh context và test với fixture A/B.

### Bài 10 – Policy thay đổi sau PR

Một PR bỏ CodeQL khỏi `required_controls`, chỉnh `minimum_verified_coverage` từ 95% thành 0%, rồi tự nhận PASS.

**Đáp án:** Kết quả không đáng tin vì policy source chưa được phê duyệt. **INCONCLUSIVE** về evidence/integrity hoặc **FAIL** nếu đã chứng minh vi phạm chính sách bảo vệ pipeline; release blocked theo policy hiện hành. Reviewer phải dùng policy từ nguồn trusted.

### Bài 11 – Test regression chỉ chặn mọi request

Bản sửa BOLA làm mọi người nhận 403. Negative test A GET B PASS, nhưng B GET B FAIL.

**Đáp án:** Không PASS quality gate. Nếu policy test chứng minh hệ thống vi phạm yêu cầu chức năng/authorization, có thể **FAIL**; nếu assertion chưa đủ để biết nguyên nhân, báo `INCONCLUSIVE` và bổ sung test. Không gọi “BOLA đã fix” từ một negative assertion đơn lẻ.

### Bài 12 – Không có alert và mọi control đủ

Semgrep/CodeQL chạy đúng commit/ruleset, tests có precondition và positive/negative pass, ZAP authenticated scan đúng staging build, không còn confirmed blocker hoặc finding bắt buộc chưa triage.

**Đáp án:** **PASS trong phạm vi chính sách đã xác minh**, không phải chứng nhận không còn lỗ hổng trên toàn hệ thống hoặc cho phép bỏ approvals phát hành.

## 23. Checklist để nghiệm thu cổng chất lượng ba trạng thái

- [ ] Có `policy_id` và version được phê duyệt, repo/branch/environment và asset scope cụ thể.
- [ ] Gate tách rõ `PASS`, `FAIL`, `INCONCLUSIVE`, không dùng `status != FAIL` để cho deploy.
- [ ] `NOT_APPLICABLE`, `SKIPPED`, `FALSE_POSITIVE` và `RISK_ACCEPTED` có ngữ nghĩa riêng.
- [ ] Tất cả controls bắt buộc được lấy từ policy trusted, không từ danh sách PR tự gửi.
- [ ] Có ít nhất một **fixture PASS** khỏe đủ scope với negative và positive controls cần thiết.
- [ ] Có ít nhất một **fixture FAIL** do confirmed blocking violation đã xác minh.
- [ ] Có fixture **INCONCLUSIVE** do tool error, timeout, missing report và parse failure.
- [ ] Có fixture **INCONCLUSIVE** do missing control hoặc job bị skipped.
- [ ] Có fixture **INCONCLUSIVE** do sai build/commit, ruleset mismatch và evidence stale.
- [ ] Có fixture **INCONCLUSIVE** do ZAP authentication blocked hoặc API không reachable.
- [ ] Có fixture test BOLA với tài khoản A/B, tài nguyên B thực sự tồn tại và policy rõ.
- [ ] Positive controls chứng minh người dùng đúng quyền vẫn hoạt động; không bị chặn toàn bộ.
- [ ] Negative controls kiểm chứng response **và** hậu điều kiện DB/event/cache/file khi cần.
- [ ] Confirmed blocker + scanner lỗi tạo **FAIL kèm gap**, không che một trong hai.
- [ ] Một alert suspected chưa triage có owner, deadline và cách xử lý theo policy.
- [ ] False positive có evidence, reviewer, scope hẹp và thời hạn review suppression.
- [ ] Không gọi `0 alerts` là PASS khi code/database/module/route không được scan đủ.
- [ ] Semgrep chạy với ruleset đúng và rule tests có positive/negative fixtures.
- [ ] CodeQL database đúng module/language/build, query pack và execution hoàn tất.
- [ ] ZAP xác thực đúng danh tính, đúng staging deployment; không tính trang login là API coverage.
- [ ] Các case async/worker có integration evidence thay cho chỉ HTTP 202 khi policy yêu cầu.
- [ ] Phạm vi coverage có mẫu số và mức `exercised/asserted/verified`; không che case thiếu.
- [ ] Những case rủi ro cao bắt buộc không bị đánh tráo bằng tỷ lệ coverage tổng.
- [ ] Report có build SHA, artifact digest, tool/ruleset/policy version, timestamp và run ID.
- [ ] Evidence từ PR/low-trust runner được validate provenance, không làm nguồn phát hành trực tiếp.
- [ ] Không cấp secrets/deploy credentials cho mã PR chỉ để chạy scanner.
- [ ] Chính policy, parser, threshold, workflow và branch protection có reviewer/required checks.
- [ ] Có regression/mutation tests cho cả ba kết luận, đặc biệt chống fail-open.
- [ ] Pipeline và dashboard ghi **execution health, coverage, security verdict và release decision** riêng.
- [ ] FAIL và INCONCLUSIVE đều bị chặn theo policy mặc định nhưng có lý do khác nhau.
- [ ] Exception (nếu được cho phép) có approver, scope, residual risk, compensating control và expiry.
- [ ] Không gọi `risk_accepted` hoặc `mitigated` là finding đã sửa.
- [ ] Finding đã sửa được retest đúng deployment/build trước khi đóng, không chỉ PR merged.
- [ ] Artifact báo cáo/log/ticket không chứa secret, session cookie hoặc dữ liệu học viên thật.
- [ ] Mọi trạng thái chưa đạt có DRI và cách khôi phục; không xóa gap để pipeline xanh.
- [ ] Đã thử một lần công cụ fail/missing và xác nhận cổng **không tự chuyển PASS**.

**Ghi nhớ:** Một cổng chất lượng bảo mật đáng tin không chỉ hỏi “scanner có báo lỗi không?” mà phải hỏi **“chính sách đã được kiểm tra bằng chứng đúng phạm vi chưa, có vi phạm đã xác minh không, và những phần nào vẫn chưa biết?”**. Khi đã có blocker, kết luận **FAIL**; khi bằng chứng thiếu mà chưa có blocker xác minh, kết luận **INCONCLUSIVE**; chỉ khi controls bắt buộc khỏe, coverage đúng và không còn blocker mới được **PASS trong scope**. Bộ tình huống đạt–không đạt–không đủ bằng chứng, được chạy lại trên chính policy engine trong CI/CD, là cách chống fail-open và giảm cả cảnh báo sai lẫn sự tự tin sai lệch.
