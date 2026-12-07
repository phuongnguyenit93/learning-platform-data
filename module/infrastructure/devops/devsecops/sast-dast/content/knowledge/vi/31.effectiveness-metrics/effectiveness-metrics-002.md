# Theo dõi tỷ lệ quét thành công và tỷ lệ đăng nhập hợp lệ

Một nhóm DevSecOps chạy OWASP ZAP mỗi đêm lên ứng dụng Java/Spring Boot và thống kê: “98% lượt quét thành công, 99% request đăng nhập trả HTTP 200”. Tuy nhiên, phần lớn scanner chỉ nhìn thấy trang đăng nhập thay vì các API cần xác thực. Một nhóm khác báo CodeQL exit code 0 nhưng database phân tích thiếu module xử lý thanh toán. Các dashboard đều màu xanh, trong khi **phạm vi phân tích thực chưa được xác minh**.

Tỷ lệ quét thành công (*scan success rate*) và tỷ lệ đăng nhập hợp lệ (*valid login rate*) giúp theo dõi hiệu quả vận hành SAST/DAST, nhưng chỉ có ý nghĩa khi xác định rõ **đơn vị đo, tử số, mẫu số, cửa sổ thời gian, điều kiện xác minh, thời điểm ghi nhận và cách tính retry**. Một lần tool chạy xong không tự chứng minh đã kiểm đúng bề mặt; HTTP 200 không đủ chứng minh session đã vượt được authentication và authorization.

Bài **“Theo dõi tỷ lệ quét thành công và tỷ lệ đăng nhập hợp lệ”** thuộc chương **Đo lường hiệu quả**, module **DEVSECOPS_SAST_DAST**. Module hướng tới phân biệt **SAST và DAST**, đọc và xác minh lỗ hổng, đồng thời đưa **Semgrep, CodeQL và OWASP ZAP** vào **CI/CD**. Các chỉ số trong bài giúp đội đánh giá **độ tin cậy của phép kiểm và khả năng truy cập các chức năng cần quét**, không thay thế việc phân tích true positive, false positive, false negative và tác động bảo mật.

> **Giới hạn:** Các công thức, YAML/JSON, SQL, Prometheus và Python trong bài là các mô hình thực hành nội bộ. Chúng không phải schema chính thức của ZAP, Semgrep, CodeQL hay Burp. Tên trạng thái/feature/API có thể khác theo phiên bản. Không chạy scanner trên mục tiêu chưa được cấp phép; không ghi token, session cookie, mật khẩu hay dữ liệu cá nhân vào telemetry.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **execution success**, **scan completion**, **verified coverage**, **authentication validity** và **security gate result**.
2. Xác định **scan obligation, run attempt, auth attempt, session checkpoint và required operation** để thiết kế mẫu số đúng.
3. Tính tỷ lệ quét thành công theo obligation, first attempt và eventual completion, có xử lý retry, timeout và các scan không được kích hoạt.
4. Tính tỷ lệ đăng nhập hợp lệ theo login flow, phiên hoặc checkpoint mà không nhầm HTTP status với xác thực.
5. Thiết kế positive/negative controls cho user, role, tenant, object ownership và API handler reachability.
6. Phân loại 200/302/401/403/429, CSRF, session expiry, token refresh và lỗi phát hiện do auth.
7. Kiểm chứng kết quả khác nhau của **Semgrep/CodeQL SAST** và **ZAP DAST** bằng bằng chứng phù hợp.
8. Thiết kế sự kiện/manifest có run ID, commit/image digest, scope, rules, auth principal, trạng thái và provenance.
9. Xây dashboard, SLI/SLO, alert và CI gate không để scanner lỗi bị biến thành “0 vulnerabilities”.
10. Phân tích tình huống drift, mẫu số bằng không, retries, aggregation bias, dữ liệu thiếu và yêu cầu bảo vệ telemetry.
11. Thực hành tính số liệu và các lab Python offline với kiểm thử minh họa.

## 1. Vì sao hai tỷ lệ này cần được theo dõi riêng?

**Tỷ lệ quét thành công** trả lời: trong những đợt quét cần thực hiện, bao nhiêu đợt đã hoàn thành **đúng điều kiện được duyệt**? Nó giúp phát hiện CI flaky, scanner timeout, thay đổi rule/config, thiếu build extraction, target sai và các báo cáo không hợp lệ.

**Tỷ lệ đăng nhập hợp lệ** trả lời: khi DAST cần truy cập chức năng có đăng nhập, các phiên hoặc lần kiểm tra xác thực có thực sự dùng đúng principal/role/tenant để chạm tới API cần kiểm không? Nó giúp phát hiện login script lỗi, cookie/token hết hạn, CSRF sai, SSO redirect, lockout hoặc scan đi nhầm phạm vi public.

Không thể cộng hai tỷ lệ làm một “điểm bảo mật” duy nhất. Một scanner có thể:
- Hoàn thành 100% execution nhưng chỉ 20% operations được reached đúng role.
- Đăng nhập thành công 99% lần nhưng phần lớn scan bị timeout.
- Quét đủ API nhưng phát hiện vulnerability nghiêm trọng; **scan thành công, release không đạt**.
- Gửi request bằng anonymous và báo 0 findings; **runtime coverage thất bại**.

### 1.1. Bảng năm tầng kiểm chứng

| Tầng | Câu hỏi | Thất bại điển hình |
| --- | --- | --- |
| Scheduler/CI | Job bắt buộc có được khởi chạy? | Path filter bỏ job, queue không có worker |
| Execution | Scanner có chạy đến terminal result hợp lệ? | Timeout, crash, report export lỗi |
| Source/runtime scope | Các files/modules hoặc routes cần kiểm thực sự được phân tích? | Build thiếu module, chỉ quét login page |
| DAST authentication | Đúng user/role/tenant/session và handler? | Redirect login, CSRF sai, token expired |
| Findings/gate | Đã review findings và quyết định rủi ro? | Report rỗng do parse lỗi, High issue chưa xử lý |

**Đạt một tầng không bảo đảm những tầng sau.** Ghi mỗi tầng như một sự kiện riêng và giữ lý do.

## 2. Đơn vị đo: obligation khác attempt

Một **scan obligation** là yêu cầu quét theo policy cho một artifact/scope ở thời điểm cần có kết quả. Một **attempt** là một lần thực thi scanner nhằm đáp ứng obligation.

Ví dụ:
- PR ở commit A yêu cầu một CodeQL scan.
- Lần chạy đầu bị lỗi build.
- Retry lần hai hoàn thành với đúng database/modules.
- Đó là **một obligation, hai attempts**, không phải hai PR đã quét.

### 2.1. Mỗi loại chỉ số có đơn vị khác nhau

| Đơn vị | Ví dụ | Dùng để đo |
| --- | --- | --- |
| Scheduled obligation | Một lần DAST release-gate cần chạy | End-to-end verified success |
| Scan attempt | Một invocation scanner kể cả retry | Tool reliability, retry load |
| Verified scan | Analysis hoàn tất đúng source/target/scope/policy | Số lần có evidence sử dụng được |
| Login attempt | Một login flow được thực hiện | Login-flow success |
| Authenticated session | Một phiên sau login/refresh đã xác nhận identity | Session validity |
| Session checkpoint | Probe `/api/me`, role/tenant, own-object test | Auth validity theo thời gian |
| Required operation | API/method/role cần kiểm | Authenticated operation coverage |
| Security finding | Issue do SAST/DAST phát hiện | TP/FP/FN, remediation |

Không dùng số request HTTP thành công chia cho số scan attempts. Không lấy số login attempts thay thế cho số checkpoint sessions trong một run kéo dài.

### 2.2. Tách các cohort

Phân nhóm theo ít nhất:
- Scanner và kỹ thuật (Semgrep, CodeQL, ZAP).
- Project/service và criticality.
- Môi trường, build/image digest, commit.
- Policy/rule configuration revision.
- Scan mode: PR, nightly, release.
- DAST role/tenant/auth method.
- Cửa sổ thời gian và nghĩa vụ đến hạn.

Tỷ lệ chung 99% có thể che một service thanh toán luôn thất bại; cần xem cả **phân phối theo service** và các nhóm ưu tiên cao.

## 3. Scan lifecycle và từ điển trạng thái

Một hệ thống quan sát có thể dùng các trạng thái nội bộ:

| Status | Ý nghĩa | Verified success? |
| --- | --- | --- |
| `PLANNED` | Nghĩa vụ quét đã được tạo | Chưa |
| `QUEUED` / `RUNNING` | Đang chờ/đang chạy | Chưa |
| `COMPLETE_VERIFIED` | Đúng artifact, scope, policy, completion và report | Có |
| `COMPLETE_PARTIAL` | Tool kết thúc nhưng thiếu scope/modules/rules | Không |
| `AUTH_COVERAGE_GAP` | DAST không giữ được auth hoặc handler reachability | Không cho authenticated scan |
| `TARGET_MISMATCH` | Quét sai host/image/commit | Không |
| `FAILED` | Build/scanner/runner lỗi | Không |
| `TIMED_OUT` / `CANCELLED` | Chưa hoàn tất hợp lệ | Không |
| `BLOCKED_SAFETY` | Phạm vi/side effect vượt quyền | Không |
| `INVALID_REPORT` | Parse/schema/pagination không hợp lệ | Không |
| `NOT_RUN` | Nghĩa vụ không có attempt | Không |
| `NOT_APPLICABLE` | Không thuộc cohort theo policy có approval | Không đưa vào denominator liên quan |

Các tên trên **không phải enum của vendor**; cần adapter map nguồn status với policy có phiên bản.

**Một scan tìm thấy High issue vẫn có thể COMPLETE_VERIFIED.** Đó là scanner làm đúng việc; kết quả **security gate** có thể BLOCK_FINDINGS. Không đánh giá scan “thất bại” chỉ vì nó tìm thấy lỗ hổng.

### 3.1. Mô hình luồng

```mermaid
flowchart TD
 A["Required scan obligation"] --> B{"Scheduler invoked?"}
 B -- "No" --> C["NOT_RUN"]
 B -- "Yes" --> D{"Scanner terminal status valid?"}
 D -- "No" --> E["FAILED / TIMEOUT / CANCELLED"]
 D -- "Yes" --> F{"Right artifact, policy and scope?"}
 F -- "No" --> G["PARTIAL / TARGET_MISMATCH"]
 F -- "Yes" --> H{"Authenticated DAST required?"}
 H -- "Yes" --> I{"Valid principal and required APIs reached?"}
 I -- "No" --> J["AUTH_COVERAGE_GAP"]
 I -- "Yes" --> K["COMPLETE_VERIFIED"]
 H -- "No" --> K
 K --> L["Independent findings triage and gate"]
```

Một scan bị timeout có thể đã phát hiện vulnerability thật. **Giữ finding để review**, nhưng không dùng phần report chưa đầy đủ để cho release PASS.

## 4. Công thức tỷ lệ quét thành công có deadline

Với cohort các obligations **đến hạn** trong cửa sổ quan sát:

\[
\mathrm{VerifiedOnTimeScanRate}
=\frac{\#\{\text{obligations completed, verified and on time}\}}
{\#\{\text{required obligations due}\}}\times100\%.
\]

Trong đó:
- **Required** do policy/scheduler đã phê duyệt quyết định, không do scanner tự chọn.
- **Due** là obligation có deadline thuộc cửa sổ.
- **Verified** đòi đúng source/target, scanner output, scope và report.
- **On time** đòi completion trước deadline và grace period được định nghĩa.
- **N/A** khi không có nghĩa vụ đến hạn, không gán 100%.

### 4.1. Ví dụ số học

Trong một tuần có 20 nghĩa vụ quét:
- 14 hoàn thành đầy đủ đúng hạn.
- 2 kết thúc nhưng DAST auth bị hỏng.
- 1 scanner timeout.
- 1 job bị scheduler bỏ sót.
- 1 hoàn thành hợp lệ nhưng quá deadline.
- 1 report export/parse lỗi.

Khi đó:
- On-time verified success = `14/20 = 70%`.
- Eventual verified success = `15/20 = 75%` nếu scan trễ được hoàn tất trong thời gian tổng kết.
- Không gọi 18/20 là success chỉ vì 2 scan auth-gap có terminal exit code.
- Ghi breakdown 2 auth gaps, 1 timeout, 1 missing, 1 late, 1 invalid report.

SLO có thể chọn on-time metric làm headline và eventual metric làm phụ; không thay định nghĩa sau khi nhìn kết quả.

## 5. Attempt completion, first-pass success và retry amplification

Để thấy retry load ẩn dưới metric obligation:

\[
\mathrm{AttemptCompletionRate}
=\frac{\#\{\text{eligible attempts terminal-complete}\}}
{\#\{\text{eligible attempts started}\}}\times100\%
\]

\[
\mathrm{FirstAttemptVerifiedRate}
=\frac{\#\{\text{obligations hoàn tất hợp lệ ngay lần đầu}\}}
{\#\{\text{obligations đến hạn}\}}\times100\%.
\]

\[
\mathrm{RetryAmplification}
=\frac{\text{số attempts thực}}{\text{số obligations có attempt}}.
\]

**Terminal-complete** chỉ đo scanner đã kết thúc; nó có thể cao hơn verified success khi còn thiếu scope/auth. Giữ cả hai trường.

### 5.1. Ví dụ retries

10 obligations:
- 7 thành công ngay lần đầu.
- 2 thất bại lần đầu rồi retry thành công.
- 1 thất bại cả hai lần.

Tổng attempts = `7 + 4 + 2 = 13`.
- First-attempt verified = `7/10 = 70%`.
- Eventual verified = `9/10 = 90%`.
- Retry amplification = `13/10 = 1,3`.
- Attempt-level verified = `9/13 ≈ 69,2%` nếu mỗi obligation chỉ có một attempt hoàn tất hợp lệ.

Chỉ báo “90% eventually pass” có thể che scanner flaky và chi phí chạy thêm. Cần dashboard cả first pass và retry.

## 6. Mẫu số bằng 0, missing runs và exclusions

Không có obligations đến hạn trong một ngày thì tỷ lệ là **N/A**, không tự ghi 100%. Tương tự, không có login checkpoint thì valid login rate không xác định.

| Tình huống | Quyết định mẫu số |
| --- | --- |
| Không có obligation trong cửa sổ | Denominator=0, rate N/A |
| Job required không được trigger | Vẫn là obligation failure |
| Scanner offline không có attempt | Không tự exclude khỏi required cohort |
| Exploratory ad-hoc scan | Báo riêng, không trộn required scans |
| Nhiều retries cho một obligation | Một obligation, nhiều attempts |
| Scan chưa đến deadline | Pending, không tính false fail quá sớm |
| Accepted skip theo policy trước thời điểm chạy | Ghi lý do/approval, cohort versioned |
| Report/telemetry bị mất | UNKNOWN, không tự pass |
| Service decommission | Approved change mới được loại future obligations |
| Scanner login N/A với SAST | Không đưa vào DAST auth denominator |

Không cho người mở PR tự tạo `skip=true` hoặc sửa mẫu số để dashboard xanh.

## 7. Cửa sổ thời gian, cohort và weighted aggregation

Một scan chạy từ 23:55 thứ Hai đến 00:30 thứ Ba có thể được gán theo **start time**, **completion time** hoặc **obligation due date**. Chọn cách nào cần ghi rõ và duy trì nhất quán.

- **Due-time cohort** phù hợp SLO của nghĩa vụ quét.
- **Execution-time cohort** phù hợp chẩn đoán số attempts, scanner load, retry và latency.
- Ghi timestamps UTC trong events, hiển thị theo timezone nhóm nếu cần.
- Không dùng những obligations chưa đến deadline để tạo false failure.

### 7.1. Bẫy gộp tỷ lệ

Project A: 99/100 scan success. Project B: 0/2.

- Global volume-weighted rate = `99/102 ≈ 97,1%`.
- Unweighted per-project mean = `(99% + 0%)/2 = 49,5%`.

Cả hai cách đều hợp lý với câu hỏi khác nhau, nhưng **97,1% không chứng minh Project B được bảo vệ**. Hiển thị counts và phân tích theo service, risk tier, environment và auth role.

## 8. SAST và DAST có tiêu chí verified completion khác nhau

### 8.1. Semgrep SAST

Một scan verified cần:
- Đúng source commit và source roots.
- Rule/config versions được duyệt và thực sự loaded.
- Những files/languages/modules bắt buộc đã được phân tích.
- Parser errors/skipped files/ignore patterns được ghi.
- Report hợp lệ, không bị parser drop.
- Tool execution hoàn tất theo scanner contract.
- Findings được báo riêng với scan execution.

Một CI exit code khác 0 vì **finding vi phạm policy** có thể là gate failure, không phải scanner bị hỏng. Tách `execution_status` và `finding_gate_status`.

### 8.2. CodeQL SAST

Kiểm thêm:
- Database creation và build extraction thành công.
- Đủ modules/languages expected.
- Query suites/packs versions đúng.
- Query execution hoàn tất và SARIF/report hợp lệ.
- Không dùng database cũ/thiếu module.
- Report gắn đúng source commit.

Một CodeQL report “0 issues” với DB thiếu module xử lý auth **không phải full-scope success**.

### 8.3. ZAP DAST và scanner tương đương

Verified completion cần:
- Đúng running target image, environment và scan policy.
- Scope/authorization hợp lệ, không gửi ngoài target.
- Routes/methods/roles bắt buộc reached/tested.
- Session/CSRF hợp lệ nếu scan cần authenticated APIs.
- Passive/active stages completed theo plan.
- Report hợp lệ, không thiếu pages hoặc findings vì parser.
- Không có fatal scanner errors/timeout, không vượt safety limits.
- Cleanup được xác minh nếu thuộc required run contract.

**Terminal COMPLETED nhưng chỉ kiểm trang login = execution complete, authenticated coverage failure.**

### 8.4. Vì sao SAST không có “application login validity rate”?

Semgrep/CodeQL phân tích source, không có session của user trong ứng dụng chạy. `app_login_validity` phải là `NOT_APPLICABLE` cho SAST, không tự gán 0% hoặc 100%. Nếu CI token hết hạn khi upload SARIF, đó là **CI credential health**, metric khác với **DAST app login**.

## 9. Scan success không phải detection effectiveness

Một scan hoàn tất đáng tin có thể không tìm thấy issue, nhưng điều đó không chứng minh:
- Không có lỗ hổng.
- Các quy tắc có độ nhạy đủ cao.
- Không có false negatives.
- Authorization và business logic đã được test.
- Feature flags chưa bật staging đã được kiểm.
- Findings đã được triage đúng.

Để đo năng lực phát hiện, cần **ground-truth cases** và các chỉ số riêng:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

Không được coi một scan không đến được API là TN. **Zero findings + auth coverage gap ≠ zero vulnerabilities**. Đội nên có hai dashboard liên kết: *scan reliability/authenticated coverage* và *verified findings/remediation*.

## 10. “Đăng nhập hợp lệ” không chỉ là HTTP 200

Với DAST, phải tách ba mức:
1. **Login-flow validity:** login/refresh có tạo session cho đúng test principal?
2. **Session checkpoint validity:** tại một thời điểm, session còn dùng được, đúng role/tenant?
3. **Authenticated operation coverage:** session đó thực sự kiểm được các API bắt buộc?

`POST /login` trả 200 với HTML “Invalid password” không đạt. `GET /api/me` trả 200 nhưng identity của buyer B khi test dùng buyer A cũng không đạt. Ngược lại, buyer A đọc object B2 và nhận 403 **có thể là authorization negative control đúng**, không phải login thất bại.

### 10.1. Oracle hợp lệ cho login

Một login `VALID` khi:
- Đúng host/environment và tài khoản test được phép.
- Endpoint identity read-only xác nhận **principal, role, tenant** expected.
- Positive-control operation có quyền thực sự reached/allowed.
- Không chỉ dựa cookie existence, token decode, redirect hoặc status 200.
- Không có login page, anonymous fallback, cached response người khác.
- Evidence có thể review mà không lưu token/session ID trong metrics.

Không phải hệ thống nào có `/api/me`. Dùng endpoint identity hoặc control read-only thay thế do service owner định nghĩa; nếu không thể kiểm an toàn, ghi auth validity là `UNKNOWN`.

### 10.2. Phân loại thông qua positive/negative controls

| Tình huống | Auth/session | Authorization | Đánh giá |
| --- | --- | --- | --- |
| A đọc A1 200 đúng fixture | VALID nếu identity A đã xác minh | Positive PASS | Có thể scan A |
| A đọc B2 bị 403 | Có thể VALID | Negative PASS | Không tính login fail |
| A→A1 và A→B2 đều 403 | UNKNOWN | Deny-all hoặc CSRF sai | `AUTH_COVERAGE_GAP` |
| 200 nhưng body là login HTML | INVALID | Chưa kiểm | `AUTH_COVERAGE_GAP` |
| `/api/me` trả principal B thay A | INVALID | Chưa kiểm | `PRINCIPAL_MISMATCH`, điều tra |
| Positive API trả 429 | Có thể VALID | Chưa tới handler | `THROTTLED_COVERAGE_GAP` |
| 401 token expired | INVALID tại checkpoint | Chưa đến authz | Refresh có giới hạn |

## 11. Công thức tỷ lệ login-flow hợp lệ

Một **eligible login attempt** là một flow thử đăng nhập/refresh **bằng credential test dự kiến hợp lệ**. Negative security tests cố ý nhập sai mật khẩu **không** thuộc mẫu số này.

\[
\mathrm{ValidLoginFlowRate}
=\frac{\text{eligible attempts đạt identity + positive controls}}
{\text{eligible login attempts được thực hiện}}\times100\%.
\]

Nếu cần đo độ tin cậy đối với các nghĩa vụ login **đã lên lịch**, tạo metric khác có mẫu số `required planned login attempts`. Đừng dùng số đã thực hiện làm mẫu số duy nhất vì login job bị bỏ qua sẽ biến mất.

### 11.1. Ví dụ

Trong 20 eligible login attempts:
- 15 xác nhận đúng buyer A/role/tenant.
- 2 trả trang login dù HTTP 200.
- 1 token hết hạn khi gọi identity endpoint.
- 1 timeout.
- 1 trả principal B thay A.

Tỷ lệ = `15/20 = 75%`.

Trường hợp principal B là vấn đề isolation nghiêm trọng hơn metric thấp thông thường. Không chỉ retry vô hạn rồi xóa evidence sai danh tính.

### 11.2. Mẫu số bằng không

Một run public-only không cần login có metric **N/A** (auth requirement `NONE`), không phải 100%. Một authenticated run bắt buộc login nhưng script không chạy là **planned login failure** chứ không phải `N/A`.

## 12. Tỷ lệ session checkpoint và thiếu telemetry

Để biết session còn sống trong scan dài, tạo checkpoints trước scan, giữa các nhóm routes, sau refresh và trước kết thúc.

\[
\mathrm{ObservedCheckpointValidity}
=\frac{\text{checkpoints thực hiện và VALID}}
{\text{checkpoints có kết quả quan sát được}}\times100\%.
\]

\[
\mathrm{PlannedCheckpointCoverage}
=\frac{\text{checkpoints có kết quả}}
{\text{required checkpoints theo plan}}\times100\%.
\]

\[
\mathrm{PlannedCheckpointSuccess}
=\frac{\text{required checkpoints VALID}}
{\text{required checkpoints theo plan}}\times100\%.
\]

### 12.1. Ví dụ dễ hiểu sai

Một run cần 10 checkpoints:
- 6 có kết quả; 5 valid, 1 invalid.
- 4 mất vì runner crash.

Khi đó:
- Observed validity = `5/6 ≈ 83,3%`.
- Planned coverage = `6/10 = 60%`.
- Planned success = `5/10 = 50%`.

Một dashboard chỉ in 83,3% sẽ che **40% checkpoint thiếu evidence**. Luôn hiển thị cả ba và counts. Nếu kế hoạch không có checkpoint, tỷ lệ là N/A, không giả định session tốt.

## 13. Tỷ lệ API coverage khi đã xác thực

Một session hợp lệ không chứng minh scanner đã kiểm mọi endpoint cần thiết. Lập tập **required operation-role pairs** = `(method, route template, principal/role, tenant/test state)`.

\[
\mathrm{AuthenticatedOperationCoverage}
=\frac{\text{required pairs tested bằng identity hợp lệ}}
{\text{required pairs trong approved scope}}\times100\%.
\]

Đưa vào tử số khi:
- Request thực tế đến handler.
- Principal/role/tenant đúng.
- Input/state đủ cho operation.
- Phép kiểm theo plan đã hoàn tất.
- Không bị redirect login, CSRF failure hoặc 429 trước handler.
- Không vi phạm scan safety.

### 13.1. Ví dụ

| Required operation | Identity | Handler | Tested | Count |
| --- | --- | --- | --- | --- |
| GET /api/me bằng buyer A | VALID | Reached | YES | 1 |
| GET /orders/A1 bằng buyer A | VALID | Reached | YES | 1 |
| GET /orders/B2 bằng buyer A | VALID | Reached | Negative oracle YES | 1 |
| GET /orders/search bằng buyer A | EXPIRED | NO | NO | 0 |
| GET /exports/{id} bằng support S | UNKNOWN | NO | NO | 0 |
| GET /api/me bằng support S | VALID | Reached | YES | 1 |

Coverage = `4/6 ≈ 66,7%`. Không nói “đã kiểm private API” chỉ vì buyer A đăng nhập được ở đầu scan.

### 13.2. Đừng dùng admin thay mọi role

Buyer, support và admin có bề mặt khác nhau. Dùng account admin cho toàn bộ scan không chứng minh policies cho buyer được kiểm. BOLA cần A1/B2 fixtures, positive A→A1 và B→B2, negative A→B2 theo quyền thực. Nếu expected deny trả 403, không tự giảm login-validity metric.

## 14. Session continuity: khoảng trống giữa các checkpoint

Hai checkpoint valid ở đầu và cuối không bảo đảm session valid trong toàn bộ thời gian ở giữa. Có thể token hết hạn giữa scan, một số probes nhận 401, rồi auth refresh thành công trước checkpoint cuối.

Cần ghi:
- Timestamps auth state transitions.
- 401/302 bất thường của operations cần auth.
- Checkpoint trước mỗi nhóm operation quan trọng.
- Checkpoint ngay sau refresh/re-login.
- Những operation bị bỏ lỡ trong khoảng session invalid.
- Retry/refresh counts để phát hiện login storms.
- Khoảng lấy mẫu lớn nhất và độ bất định.

Nếu telemetry đủ dày, có thể **ước lượng**:

\[
\mathrm{ValidSessionTimeFraction}
=\frac{\text{thời gian được xác minh valid}}
{\text{thời gian yêu cầu session}}\times100\%.
\]

Không suy thời gian liên tục từ hai phép kiểm đầu/cuối. Với mẫu rời rạc, sử dụng checkpoint validity và operation coverage làm chỉ số chính.

## 15. Đọc 200/302/401/403/429 theo ngữ cảnh phép kiểm

| Mã/hiện tượng | Có thể là | Cần đối chiếu |
| --- | --- | --- |
| 200 JSON đúng principal | Session có thể hợp lệ | Schema, identity, role, tenant |
| 200 HTML login | Chưa authenticated cho API | Content type/body signature |
| 204 trên probe riêng | Có thể hợp lệ | Identity oracle độc lập |
| 302/303 đến login | Session expired/auth required | Redirect chain |
| 401 | Missing/expired token | Challenge/token lifecycle |
| 403 | Authorization deny hoặc CSRF/WAF | Positive control, handler logs |
| 404 | Route/object không tồn tại | Route inventory, test fixture |
| 429 | Rate limit | Retry-After, scanner budget |
| 5xx | App/proxy lỗi | Healthcheck/traces, impact |
| 200 nhưng dữ liệu user khác | Identity/cache mismatch | **Dừng và điều tra** |
| MFA/CAPTCHA challenge | Automation chưa có test flow phù hợp | Approval/identity governance |

Một 403 trên A→B2 có thể là kết quả negative authorization test đúng. 403 trên A→A1 khi expected allow có thể là session/CSRF lỗi. **Không đếm tất cả 2xx thành login valid, không đếm mọi 4xx thành invalid login.**

### 15.1. Cách hiểu deny-all

- A→A1 trả 200 đúng JSON A1, A→B2 trả 403: chứng cứ auth hợp lệ và negative authz có thể đạt.
- A→A1 và A→B2 đều 403: có thể thiếu CSRF hoặc principal sai; **chưa chứng minh BOLA được ngăn**.
- A→B2 trả 200 dữ liệu B2: nguy cơ BOLA, cần oracle/triage; không phải “login success issue” đơn thuần.

## 16. Cookie, OAuth/OIDC, SSO và token refresh

Các nguyên nhân làm valid-login rate giảm:
- OAuth/OIDC redirect/state/nonce chưa hoàn tất.
- Access token hết hạn, refresh flow bị lỗi.
- Cookie `Secure`, `HttpOnly`, `SameSite` hoặc Domain/Path khiến session không được gửi.
- CSRF token không đồng bộ với login session.
- Scanner fuzz nhầm Authorization/cookie.
- SSO/MFA/CAPTCHA chưa có test automation được duyệt.
- Session rotation làm cookie cũ vô hiệu.
- Wrong Host/proxy domain, redirect khác site.
- Sticky session, load balancer hoặc cache không nhất quán.
- Login retries gây rate limit/lockout.

| Cơ chế | Điểm kiểm | Lưu ý |
| --- | --- | --- |
| Form + session cookie | Identity API, own-object positive | Không log cookie value |
| Bearer/JWT | Server identity và operation reachability | Decode client claims không đủ |
| OAuth/OIDC | Full approved login flow và app session | Không bypass MFA trái phép |
| API key | Identity/role ở handler | Không dùng production key |
| mTLS | Test cert identity và authorized API | Certificate valid ≠ authz valid |
| Multi-role | Context và checkpoints riêng | Không dùng admin cho buyer |

Nếu không thể tự động hóa auth an toàn, ghi `AUTH_AUTOMATION_UNSUPPORTED` và chuyển sang controlled manual/API test; không hạ oracle validity để tỷ lệ tăng.

## 17. Taxonomy lỗi auth để sửa đúng nguyên nhân

| Reason code nội bộ | Dấu hiệu | Phân công |
| --- | --- | --- |
| `INVALID_CREDENTIAL` | Test credential sai/hết hạn | Identity fixture owner |
| `LOGIN_REDIRECT_LOOP` | 302 lặp | SSO/proxy/app |
| `CSRF_MISMATCH` | Positive operation 403 | Login script/app |
| `EXPIRED_SESSION` | Valid trước, 401 sau | Session/refresh |
| `WRONG_PRINCIPAL` | Identity khác expected | **Security incident review** |
| `ROLE_TENANT_MISMATCH` | Role/tenant sai | Test identity/app |
| `REFRESH_FAILED` | Renew không thành công | Automation/identity |
| `RATE_LIMITED` | 429 hoặc account lockout | Scanner budget/auth |
| `MFA_UNSUPPORTED` | Không có test flow được phép | Governance |
| `MISSING_POSITIVE_CONTROL` | Chưa xác minh own-object | Test harness |
| `HANDLER_NOT_REACHED` | Login/404 thay API | Discovery/scope |
| `TELEMETRY_MISSING` | Checkpoint không được ghi | Metrics pipeline |
| `PRINCIPAL_CACHE_LEAK` | Dữ liệu khác tenant | App/cache, ưu tiên cao |

Lưu **nhiều reason codes trên cùng run** nếu cần; đừng chỉ giữ một trường failure chung. Negative test cố ý trả 401 không được ghi là scanner mất session.

## 18. Kịch bản healthcheck phiên an toàn

Trên `orders-api` staging với dữ liệu giả:
1. Seed buyer A/B và objects A1/B2.
2. Ghi run ID, fixture principal IDs không nhạy cảm.
3. Login buyer A bằng flow chính thức.
4. `GET /api/me` xác minh identity/role/tenant A.
5. `GET /api/orders/A1` phải thành công.
6. `GET /api/orders/B2` phải bị deny và không lộ dữ liệu B2.
7. Kiểm CSRF bằng requests được phép, không tự kích hoạt mutation nguy hiểm.
8. Ghi checkpoint đã redaction; không lưu raw bearer token/cookie.
9. Kiểm lại giữa các nhóm operations, sau refresh và cuối scan.
10. Nếu principal đổi, dừng và điều tra; đánh dấu operations trong khoảng affected là chưa tested.
11. Revoke credentials, reset synthetic fixtures, verify cleanup.

### 18.1. State machine mẫu

```mermaid
stateDiagram-v2
    [*] --> AUTH_REQUIRED
    AUTH_REQUIRED --> LOGIN_IN_PROGRESS
    LOGIN_IN_PROGRESS --> VALIDATED: identity + own-object
    LOGIN_IN_PROGRESS --> AUTH_FAILED: invalid identity
    VALIDATED --> EXPIRED: 401 or expiration
    VALIDATED --> PRINCIPAL_MISMATCH: unexpected identity
    EXPIRED --> REFRESHING
    REFRESHING --> VALIDATED: refreshed + revalidated
    REFRESHING --> AUTH_FAILED
    PRINCIPAL_MISMATCH --> STOP_AND_INVESTIGATE
    AUTH_FAILED --> STOP_OR_APPROVED_RETRY
```

Không được dùng việc scanner vẫn gửi HTTP traffic làm bằng chứng session hợp lệ. **Identity và handler reachability** là hai điều kiện khác nhau.

## 19. Thiết kế event metrics: không chỉ một boolean

Một scan obligation nên lưu:
- `obligation_id`, `attempt_id`, `run_id`.
- `service`, `environment`, `scanner` và `technique`.
- `source_commit`, `target_image_digest`.
- `scope_revision`, `rule_or_policy_revision`.
- `required_modules` hoặc `required_operation_role_pairs`.
- `scheduled_at`, `deadline_at`, `started_at`, `completed_at` UTC.
- `execution_state`, `coverage_state`, `report_state`, `safety_state`.
- `retry_index`, `terminal_reason_codes`.
- Raw findings và reviewed findings tách riêng.
- `data_quality_state` khi sự kiện bị thiếu/corrupt.

Với DAST thêm:
- `auth_context_id` (opaque ID không chứa secret).
- `test_role`, `test_tenant_fixture` dạng nhãn giả.
- `login_flow_id`, `checkpoint_id`.
- `principal_match`, `role_match`, `tenant_match` do trusted probe xác minh.
- `positive_control_passed`, `negative_control_passed`.
- `reached_operation_pairs`/`coverage_gaps`.
- `refresh_count`, `auth_failure_reasons`.

### 19.1. JSON event nội bộ minh họa

```json
{
  "schema_version": "training-effectiveness-v1",
  "event_type": "scan_attempt_finished",
  "obligation_id": "OB-2026-EXAMPLE-001",
  "run_id": "RUN-001",
  "attempt_id": "RUN-001-A2",
  "service": "synthetic-orders-api",
  "scanner": "ZAP",
  "technique": "DAST_AUTHENTICATED",
  "environment": "isolated-staging",
  "target_image_digest": "record-from-deployment-controller",
  "scope_revision": "approved-api-scope-v1",
  "policy_revision": "approved-zap-policy-v1",
  "scheduled_at_utc": "2026-12-01T00:00:00Z",
  "deadline_at_utc": "2026-12-01T02:00:00Z",
  "execution_state": "COMPLETE",
  "coverage_state": "AUTH_COVERAGE_GAP",
  "report_state": "VALID",
  "auth": {
    "required": true,
    "test_role": "buyer-a-fixture",
    "required_checkpoints": 10,
    "observed_checkpoints": 6,
    "valid_checkpoints": 5,
    "required_operation_pairs": 6,
    "tested_operation_pairs": 4,
    "reason_codes": ["EXPIRED_SESSION"]
  },
  "verified_scan_success": false,
  "blocking_findings": null,
  "evidence": "restricted-redacted-run-record"
}
```

Đây **không phải ZAP-native JSON**. `verified_scan_success=false` dù scanner COMPLETE và report VALID là đúng, vì authenticated coverage thiếu. `blocking_findings=null` là **chưa xác định**, không phải không có finding.

### 19.2. Đảm bảo nguồn dữ liệu đáng tin

Trusted collector/evaluator phải lấy bằng chứng từ:
- Scheduler/obligation registry.
- CI/scanner run events.
- Deployment artifact identity.
- Trusted scan config registry.
- API identity checkpoints/gateway access logs.
- Report parser có version/schema tests.
- Cleanup/authorization records.

Một file JSON trong PR tự khai `scan_success=true` không phải evidence độc lập. Không cho người mở PR thay policy hoặc scan ID rồi tự cho qua gate.

## 20. Chuẩn hóa sự kiện theo schema và nguồn gốc

Không tính tỷ lệ từ việc grep chuỗi “Scan finished” trong log:
- Tool có thể ghi finished trước khi report export.
- Job có retry hoặc có nhiều phases.
- Logs có thể mất do runner crash.
- Một report cũ có thể được upload ở run mới.
- Identity checkpoint có thể thuộc image trước khi deploy.
- Scheduler có thể không tạo job mà metrics pipeline không biết.

### 20.1. Data flow

```mermaid
flowchart LR
    A["Trusted scheduler"] --> B["Required obligations"]
    C["Scanner and CI attempts"] --> D["Schema validation + event storage"]
    E["Auth probes and gateway"] --> D
    F["Artifact + policy registry"] --> D
    B --> G["Metric evaluation"]
    D --> G
    G --> H["Versioned verdict + reason codes"]
    H --> I["Dashboard, SLO, alerts"]
    H --> J["Current-artifact CI gate"]
```

Cần xử lý duplicate events, out-of-order messages, partial writes và retries. Giữ event history; snapshot aggregation là kết quả **có version logic**, không ghi đè mất raw sự kiện.

### 20.2. Ba trạng thái đồng thời

Một run có thể có:
- `execution_state=COMPLETE`.
- `coverage_state=AUTH_COVERAGE_GAP`.
- `security_finding_state=CONFIRMED_HIGH`.

Diễn giải: tool đã chạy xong, kiểm thử authenticated không đủ và vẫn có một lỗ hổng thật cần xử lý. Một nhãn PASS/FAIL duy nhất không hỗ trợ debugging.

## 21. Thu thập dữ liệu từ từng loại công cụ

### 21.1. Semgrep

- Source commit/ruleset hash.
- CLI/CI result, exit mode.
- Files analyzed, skipped/ignored, parser/config errors.
- Report JSON/SARIF khi workflow hỗ trợ.
- Scan duration và warnings.
- Positive-control fixture khi đánh giá quality của rules.

Nếu Semgrep trả nonzero vì **finding vi phạm policy**, có thể đó là **gate failure**, không phải execution failure. Đọc contract invocation/version thực đang dùng.

### 21.2. CodeQL

- Database create/build/extraction result.
- Languages/modules captured.
- Query suites/packs revisions.
- Query execution completed, SARIF/report valid.
- Source commit.
- Trạng thái extraction/capture errors.

Nếu database thiếu auth module, một query run thành công vẫn có **source coverage gap**.

### 21.3. ZAP

- Plan/job/stage status, policy revision, rule config.
- Context, test user/role/session config.
- Discovered/reached/tested operation inventory.
- Identity and own-object positive controls.
- Auth checkpoints/refresh events.
- Passive/active completion, scan errors.
- Report validity và normalized findings.
- Request budgets/safety/cleanup.

Không có ZAP alert khi chỉ thấy `302 /login` **không phải DAST success**.

### 21.4. Burp hoặc DAST khác khi có trong hệ thống

Khả năng API tự động hóa có thể phụ thuộc edition/license. Nếu chỉ kiểm manual, báo **human-reviewed coverage/sign-off** riêng, không bịa scanner API completion. Với orchestration thật, kiểm job terminal status, pagination, identity và report provenance.

## 22. Pipeline CI/CD: làm scan metrics song song finding gate

Một pipeline có thể:
1. Tạo obligation từ trusted PR/release policy.
2. Pin commit và deploy đúng image digest.
3. Kiểm scanner credentials/scope/ruleset.
4. Chạy Semgrep/CodeQL/ZAP theo job tương ứng.
5. Thu exit/error/stage/report và metadata.
6. Chạy auth probes nếu DAST cần login.
7. So actual coverage với approved inventory.
8. Tính verdict cho obligation, lưu reason codes.
9. Tính metrics ở dashboard theo cùng logic có version.
10. Triage findings và áp finding gate riêng.
11. Cleanup/revoke test credentials và lưu evidence.
12. Trả quyết định release với scope limitations.

| Sự kiện | Scan verified? | Finding/release gate |
| --- | --- | --- |
| Semgrep đủ scope phát hiện High issue | Có | Có thể BLOCK_FINDINGS |
| CodeQL hoàn tất query nhưng DB thiếu module | Không | BLOCK_INCOMPLETE |
| ZAP đủ auth/coverage và không blocking findings | Có | Có thể PASS_WITH_SCOPE |
| ZAP “COMPLETE” nhưng chỉ thấy login | Không | BLOCK_AUTH_COVERAGE |
| Runner timeout, JSON rỗng | Không | BLOCK_INCOMPLETE |
| Report parse lỗi | Không | BLOCK_INVALID_REPORT |
| Scan đủ nhưng gửi ngoài scope | Không hợp lệ/safety breach | SAFETY_INCIDENT_STOP |

**SLO tuần đạt 99% không cho phép một release cụ thể bỏ required scan.** Gate phải dựa trên scan của **đúng build/artifact**, không dựa một tỷ lệ toàn tổ chức.

### 22.1. Mẫu pipeline contract, không phải vendor config

```yaml
# Nội bộ, KHÔNG phải ZAP/GitHub Actions schema.
scan_effectiveness_contract:
  service: "synthetic-orders-api"
  obligation_source: "trusted-release-policy"
  techniques:
    - "Semgrep-SAST"
    - "CodeQL-SAST"
    - "ZAP-authenticated-DAST"
  artifact:
    source_commit: "resolve-from-ci"
    staging_image_digest: "resolve-from-deployment"
    scan_scope_revision: "resolve-from-trusted-registry"
  execution:
    full_scan_completion_required: true
    required_modules_or_operations_verified: true
    report_valid_required: true
    failure_state: "BLOCK_INCOMPLETE"
  dast_auth:
    roles: ["buyer-a-test", "support-test"]
    identity_oracle: "approved-read-only-identity-probe"
    own_object_positive: true
    other_tenant_negative: true
    checkpoint_schedule: "before-between-after"
    on_principal_mismatch: "STOP_AND_INVESTIGATE"
    on_missing_checkpoints: "BLOCK_COVERAGE"
  metrics:
    obligation_success: "trusted-evaluator-calculates"
    first_attempt_success: "trusted-evaluator-calculates"
    login_validity: "trusted-evaluator-calculates"
    checkpoint_coverage: "trusted-evaluator-calculates"
    authenticated_operation_coverage: "trusted-evaluator-calculates"
  release:
    require_current_build_verified: true
    unknown_data_fails_closed: true
    findings_evaluated_separately: true
```

Các trường `true` ở trên chỉ là **yêu cầu chính sách**, không chứng minh job đã chạy hoặc được approve.

## 23. Chỉ số dẫn xuất nên xuất hiện trên dashboard

| Metric | Công thức / ý nghĩa | Tác dụng |
| --- | --- | --- |
| `required_scan_obligations` | Đếm obligations đến hạn | Denominator |
| `verified_on_time_scans` | Số obligations hợp lệ đúng hạn | Numerator |
| `first_pass_verified` | Verified ngay first attempt | Độ ổn định |
| `eventually_verified` | Verified sau retries | Recovery |
| `scan_attempts_total` | Số attempts thực | Chi phí và load |
| `execution_completed_attempts` | Attempts terminal-complete | Tool health |
| `required_auth_logins` | Login flows theo plan | Planned denominator |
| `eligible_login_attempts` | Login attempts thực hiện | Flow health |
| `valid_login_attempts` | Identity + positive control đạt | Login-flow numerator |
| `required_auth_checkpoints` | Số checkpoints theo plan | Planned denominator |
| `observed_auth_checkpoints` | Probes có kết quả | Data availability |
| `valid_auth_checkpoints` | Probes valid | Checkpoint numerator |
| `required_operation_pairs` | Approved operation × role set | Coverage denominator |
| `tested_authenticated_pairs` | Đã tới handler bằng identity đúng | Coverage numerator |
| `auth_gap_runs` | Runs có auth coverage gap | Root cause trend |
| `missing_scan_runs` | Obligations không có attempt | Scheduler health |
| `invalid_report_runs` | Report parse/format lỗi | Adapter health |
| `scan_duration_seconds` | Elapsed time per attempt | Timeout/budget |
| `login_refresh_attempts` | Refresh volume | Session churn |
| `session_mismatch_events` | Principal khác expected | **Security investigation** |

### 23.1. Đừng nhầm metrics với goals

Một đội có thể đặt SLO vận hành, ví dụ **98% obligations hoàn tất hợp lệ đúng hạn mỗi tháng** cho một cohort và **99% checkpoint validity** cho authenticated DAST. Đây là **mục tiêu nội bộ minh họa**, không phải industry standard hoặc tiêu chuẩn OWASP.

Cần ghi:
- Cohort và scope.
- Mẫu số tối thiểu/sample count.
- Monitoring window.
- SLO owner và incident threshold.
- Cách xử lý excluded/unknown.
- Whether SLO áp dụng cả retries hay first-pass.
- SLO có hậu quả gì (alert, cải tiến reliability), và **không thay release gate**.

## 24. Dashboard nên trả lời cả “bao nhiêu” lẫn “vì sao”

Một dashboard hữu ích có bốn phần:

**A. Coverage nghĩa vụ**
- Required scans đến hạn và đã hoàn tất.
- Tỷ lệ verified on-time / eventual / first attempt.
- Missing runs, pending quá deadline, retry amplification.
- Nhóm dịch vụ quan trọng chưa có scan hợp lệ.

**B. Execution health**
- Scanner failures/timeouts/cancelled.
- Duration p50/p95, queue latency, retry count.
- Parser/report invalid, rule loading/extraction errors.
- Policy/target artifact drift.

**C. DAST authentication health**
- Eligible login attempts, valid login rate.
- Planned/observed/valid session checkpoints.
- Role-specific operation coverage.
- 401/302(login)/403(CSRF)/429 frequency theo ý nghĩa.
- Token refresh failures, wrong-principal alerts.

**D. Security results**
- Confirmed High-impact findings, FP/duplicate/unknown counts.
- Time to triage/remediate/retest.
- Critical uncovered risk classes.
- Findings xuất hiện dù scan incomplete.

### 24.1. Bảng ví dụ một tuần

| Service | Due scans | Verified on time | Success | Auth checkpoints VALID/required | Required API pairs tested |
| --- | ---: | ---: | ---: | ---: | ---: |
| orders-api | 20 | 18 | 90% | 84/100 (84%) | 18/20 (90%) |
| identity-api | 10 | 6 | 60% | 30/80 (37,5%) | 5/12 (41,7%) |
| public-catalog | 20 | 20 | 100% | N/A (public-only) | N/A for auth |
| **Toàn bộ** | **50** | **44** | **88%** | **114/180 (63,3%)** | **23/32 (71,9%)** |

**Số liệu chỉ minh họa.** Tỷ lệ toàn bộ 88% dễ che identity-api chỉ 60% và authenticated coverage thấp. Khi gộp auth metrics, **loại cohort N/A** nhưng hiển thị riêng lý do public-only.

### 24.2. Visual narrative hữu ích

- Line chart success by week, giữ numerator/denominator.
- Stacked bar reason codes per service, không chỉ một “failed” tổng.
- Heatmap scan × role × operation với trạng thái reached/tested/missing.
- Latency/retry chart để phát hiện scheduler bottleneck.
- “Last verified scan age” cho service critical.
- Bảng top auth failures: expired token, redirect loop, CSRF mismatch.
- Widget còn **N/A** thay vì tô xanh khi không có observation.

Không cần vẽ đường số liệu giả rồi tuyên bố là kết quả thật. Dashboard nên lấy từ event registry đã kiểm.

## 25. Chọn SLI/SLO: phục vụ reliability, không biến thành compliance tự động

Một **SLI** là phép đo có định nghĩa; **SLO** là mục tiêu của SLI trong một khoảng, ví dụ:
- `VerifiedOnTimeScanRate ≥ 98%` mỗi tháng cho required nightly SAST.
- `PlannedCheckpointSuccess ≥ 99%` theo rolling window của DAST authenticated.
- `AuthenticatedOperationCoverage = 100%` cho tập operations bắt buộc của **một release** trước khi dùng DAST gate.

Đây là **mục tiêu ví dụ**, phải được service/AppSec/platform owners chốt theo rủi ro, ngân sách và môi trường.

### 25.1. “Tất cả route” là yêu cầu khác với “99% checkpoint”

Có thể chấp nhận một ít checkpoint fail trong SLO vận hành nếu có recovery, nhưng không được bỏ scan một route dùng để xử lý dữ liệu khách hàng nhạy cảm khi release policy yêu cầu coverage đầy đủ. Một SLO trung bình **không tự là quality gate cho artifact cụ thể**.

### 25.2. Error budget

Nếu SLO success là 99%, tỷ lệ lỗi được phép về mặt mục tiêu vận hành là 1%. Với 1.000 obligations đủ điều kiện, ngân sách lý thuyết là 10 obligations không đạt.

Nếu thực tế có 30 không đạt:
- Success = 970/1000 = 97%.
- Failure fraction = 3%.
- Failure fraction / allowed = 3% / 1% = **3× error-budget burn**.

**Không có nghĩa được phép bỏ qua 10 lần quét bắt buộc cho release**. Budget giúp ưu tiên reliability, không thay quyền ra quyết định security.

### 25.3. Tỷ lệ với ít mẫu

Nếu hôm nay có 1 scan bắt buộc và thất bại, success = 0% về mặt số học nhưng chưa đủ để kết luận cả hệ thống có trend xấu. Nên:
- Hiển thị sample size.
- Có tối thiểu mẫu cho paging thresholds hoặc kết hợp incident signal.
- Theo dõi critical service missing runs độc lập với sample threshold.
- So theo cohort và rolling windows hợp lý.
- Không “làm mượt” đến mức che sự cố High-impact.

## 26. Cảnh báo: vận hành tốt cần phân tầng

### 26.1. Khẩn cấp hoặc yêu cầu điều tra ngay

- Scanner gửi request ngoài phạm vi được phê duyệt.
- DAST identity probe thấy **wrong principal/tenant**.
- Lộ dữ liệu tenant khác trong auth regression.
- Scan có unexpected state mutation hoặc external payment/email.
- Credential/token rò rỉ vào report/log.
- Required release scan sai target image/commit.
- Một service critical không có verified scan trước gate.

Đây không chỉ là “metric thấp”; có thể là sự cố bảo mật/quản trị.

### 26.2. Cảnh báo cần sửa trong ngày

- On-time verified scan success giảm dưới SLO trên cohort đủ mẫu.
- Auth checkpoint success giảm rõ sau deploy.
- Nhiều `401`/login redirects trên required operation pairs.
- CodeQL extraction fail ở module bắt buộc.
- Semgrep skipped files tăng vì rule/ignore drift.
- Report parser/schema error lặp.
- Retry amplification cao hơn baseline.
- DAST scan duration liên tục gần timeout.

### 26.3. Theo dõi dài hạn

- Scope coverage trượt theo modules/routes mới.
- Token refresh thất bại theo chu kỳ TTL.
- Thời gian scan tăng do repo/phạm vi lớn hơn.
- Nhiều false positive làm reviewer quá tải.
- Service critical có khoảng cách giữa các scans verified ngày càng dài.

### 26.4. Tránh alert storms

Nếu cùng một SSO outage khiến 200 requests nhận 401, không phát 200 pages giống nhau. Nhóm theo `run_id + auth_context + reason_code`, gắn một incident và nêu affected operations. Nhưng **không xóa số lượng request** vì chúng hữu ích để phân tích tải và thời điểm mất session.

## 27. Khi tỷ lệ giảm, không suy ngay scanner “kém”

Một suy giảm có thể do:
- Tool version, rule pack và scan configuration thay.
- Application deploy thay auth/session behavior.
- Test identity bị khóa/hết hạn.
- Staging network/proxy/certificate lỗi.
- CI concurrency tăng.
- Database/memory thiếu nên scanner timeout.
- Source module mới không nằm trong scope.
- API spec thiếu route hoặc changed method.
- Report adapter không tương thích version.
- Telemetry collector bị mất events.
- Lịch quét tăng lên, denominator đổi.
- Cách tính metric thay revision.

Để điều tra, đối chiếu **changepoint** với:
- Deploy/build/config changes.
- Scanner/CI upgrade.
- Auth provider changes.
- Source/route inventory.
- Failure taxonomy và top impacted services.
- Raw result/provenance.
- Positive/negative controls trước và sau.

Không “fix metric” bằng việc bỏ các thất bại khỏi mẫu số hoặc giảm yêu cầu auth validity.

## 28. Mô hình dữ liệu quan hệ cho tính toán chính xác

Có thể lưu dữ liệu trong những bảng **nội bộ** như sau (không phải bảng của SonarQube/CodeQL/ZAP):

### 28.1. Bảng `scan_obligations`

| Column | Ý nghĩa |
| --- | --- |
| `obligation_id` | ID duy nhất cho nghĩa vụ |
| `service_id` | Service |
| `technique` | SAST/DAST mode |
| `due_at_utc` | Deadline |
| `required` | Thuộc cohort theo policy |
| `policy_revision` | Snapshot chính sách |
| `source_commit` / `image_digest` | Target identity |
| `verified_at_utc` | Thời điểm verified completion nếu có |
| `verified_success` | Boolean từ trusted evaluator, không do PR |
| `on_time` | Completion trước deadline |
| `terminal_reason` | Failure/success reason |

### 28.2. Bảng `scan_attempts`

| Column | Ý nghĩa |
| --- | --- |
| `attempt_id` | ID duy nhất |
| `obligation_id` | Foreign key |
| `attempt_index` | 1, 2, ... |
| `started_at_utc` / `ended_at_utc` | Timing |
| `execution_status` | Complete/failed/timeout... |
| `coverage_status` | Complete/partial/auth gap |
| `report_valid` | Parser/schema evidence |
| `scanner_version` / `ruleset_digest` | Provenance |
| `reason_codes` | Breakdown |

### 28.3. Bảng `auth_checkpoints`

| Column | Ý nghĩa |
| --- | --- |
| `checkpoint_id` | Unique trong run |
| `obligation_id` | Liên kết scan |
| `auth_context_id` | Không chứa credential |
| `role` / `fixture_tenant` | Nhãn an toàn |
| `planned_at_utc` | Mốc theo lịch |
| `observed_at_utc` | Null nếu không có evidence |
| `identity_valid` | Null nếu unknown |
| `positive_control_valid` | Null nếu unknown |
| `reason_codes` | Auth failure taxonomy |

**Khuyến nghị:** Tách bảng schedule/checkpoint expected khỏi event observed; nếu chỉ lưu observed events, những events bị mất **không xuất hiện trong mẫu số**.

## 29. SQL minh họa: tính tỷ lệ theo nghĩa vụ đến hạn

Giả định dùng PostgreSQL và schema nội bộ ở trên. Đây là **pseudocode SQL đào tạo**, không chạy trên production và có thể cần sửa kiểu dữ liệu/schema thực:

```sql
-- Example 1: denominator từ obligation registry, không từ scan logs.
SELECT
    service_id,
    technique,
    COUNT(*) AS due_obligations,
    COUNT(*) FILTER (
        WHERE verified_success = TRUE
          AND on_time = TRUE
    ) AS verified_on_time,
    ROUND(
      100.0 * COUNT(*) FILTER (
          WHERE verified_success = TRUE
            AND on_time = TRUE
      ) / NULLIF(COUNT(*), 0),
      2
    ) AS success_pct
FROM scan_obligations
WHERE required = TRUE
  AND due_at_utc >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND due_at_utc <  TIMESTAMPTZ '2026-12-08 00:00:00+00'
GROUP BY service_id, technique
ORDER BY service_id, technique;
```

`NULLIF(COUNT(*),0)` tránh chia 0. Truy vấn ở trên không tạo hàng cho một service **không có obligations**; dashboard phải đối chiếu **service inventory** nếu cần hiển thị N/A và cảnh báo missing expected schedule.

### 29.1. Tránh nhân đôi obligation vì join attempts

Sai phổ biến: join `scan_obligations` với `scan_attempts` rồi `COUNT(*)`, khiến nghĩa vụ có 3 retries chiếm 3 lần denominator. Nếu cần attempt count, tính trong một subquery/CTE rồi join kết quả đã aggregate theo `obligation_id`.

```sql
WITH attempt_count AS (
    SELECT obligation_id, COUNT(*) AS attempts
    FROM scan_attempts
    GROUP BY obligation_id
)
SELECT
    o.service_id,
    COUNT(*) AS obligations_with_any_attempt,
    SUM(a.attempts) AS total_attempts,
    ROUND(
      SUM(a.attempts)::numeric / NULLIF(COUNT(*), 0), 2
    ) AS retry_amplification
FROM scan_obligations o
JOIN attempt_count a USING (obligation_id)
WHERE o.required = TRUE
GROUP BY o.service_id;
```

Truy vấn này đếm **chỉ obligations có attempt**, theo đúng định nghĩa amplification. Báo thêm obligations không có attempt ở một metric khác.

### 29.2. Checkpoint coverage và validity bằng SQL

Giả sử một row tồn tại cho **mỗi planned checkpoint**, kể cả khi không có event:

```sql
SELECT
    role,
    COUNT(*) AS required_checkpoints,
    COUNT(*) FILTER (
        WHERE observed_at_utc IS NOT NULL
    ) AS observed_checkpoints,
    COUNT(*) FILTER (
        WHERE observed_at_utc IS NOT NULL
          AND identity_valid = TRUE
          AND positive_control_valid = TRUE
    ) AS valid_checkpoints,
    ROUND(
      100.0 * COUNT(*) FILTER (
          WHERE observed_at_utc IS NOT NULL
            AND identity_valid = TRUE
            AND positive_control_valid = TRUE
      ) / NULLIF(COUNT(*), 0),
      2
    ) AS planned_success_pct
FROM auth_checkpoints
WHERE planned_at_utc >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND planned_at_utc <  TIMESTAMPTZ '2026-12-08 00:00:00+00'
GROUP BY role;
```

Đây là planned success, **không phải observed validity**; nếu muốn observed validity cần chia cho observed count. Trong một hệ thống thật, chỉ dùng `role` làm group label nếu role là danh mục nhỏ và không làm lộ identity.

## 30. Prometheus: counter/gauge và giới hạn cardinality

Một thiết kế metric có thể dùng counters:
- `devsecops_scan_obligations_finalized_total{scanner,service_tier,result}`.
- `devsecops_scan_attempts_total{scanner,result,reason}`.
- `devsecops_auth_checkpoints_total{service_tier,role,result}`.
- `devsecops_auth_checkpoints_planned_total{service_tier,role}`.
- `devsecops_authenticated_operations_total{service_tier,role,result}`.

Cần có **exact-once hoặc idempotent increment** từ trusted evaluator; không phát lại counter khi collector retry. Mỗi scan obligation finalized là **một event**, không phải một event cho từng attempt.

### 30.1. Ví dụ PromQL cho on-time rate

```promql
sum(increase(
  devsecops_scan_obligations_finalized_total{result="verified_on_time"}[7d]
))
/
sum(increase(
  devsecops_scan_obligations_finalized_total[7d]
))
```

Nếu denominator là 0, hiển thị **N/A / No data**, không tự thay bằng 100%. `increase()` có thể tạo giá trị số thực do extrapolation khi scrape không liên tục; với báo cáo kiểm toán counts chính xác, dựa thêm vào event store.

### 30.2. Ví dụ PromQL cho checkpoint validity

```promql
sum(increase(
  devsecops_auth_checkpoints_total{result="valid"}[7d]
))
/
sum(increase(
  devsecops_auth_checkpoints_total[7d]
))
```

Nó trả **observed checkpoint validity** nếu counter được tăng khi có một checkpoint quan sát hợp lệ/invalid/unknown theo contract. Để báo planned checkpoint success phải dùng **planned denominator**, không tự coi mọi checkpoint thiếu telemetry là một observed invalid mà không ghi reason.

### 30.3. Không đưa dữ liệu high-cardinality hoặc secret vào labels

Không dùng làm Prometheus labels:
- Full URL/query string.
- Raw username/email/tenant ID.
- Bearer token/cookie/session ID.
- Raw scanner issue ID hoặc per-run UUID.
- Unique image digest/commit làm label cho metric lâu dài.
- Arbitrary error messages hay HTTP body.

Các giá trị này gây **cardinality explosion** và rủi ro bảo mật. Dùng nhãn danh mục ổn định như `scanner`, `service_tier`, `role_class`, `result`, `reason_code`; lưu run-level detail ở hệ thống log/event store hạn chế quyền.

## 31. Tính toàn vẹn và quyền riêng tư của chính metrics

Metric đo quét bảo mật cũng là dữ liệu nhạy cảm:
- Biết service nào không có scan có thể giúp kẻ tấn công.
- Auth failure logs có thể chứa test principal, tenant, token.
- Report có thể chứa source snippets, HTTP response PII.
- Run IDs/URLs có thể liên kết đến endpoint nội bộ.
- Tags có thể bộc lộ architecture hoặc lịch kiểm thử.

Thực hành:
1. Log tối thiểu thông tin đủ chẩn đoán.
2. Redact mọi secret/PII, không đưa raw HTTP vào metrics.
3. Phân quyền dashboard theo need-to-know.
4. Giữ raw evidence ở kho restricted, có retention/TTL.
5. Hash/digest nếu cần kiểm integrity, tránh coi hash là cách ẩn mọi thông tin.
6. Ghi policy/schema version và provenance.
7. Monitor metrics collector errors/missing events.
8. Test parser và dedup để không đếm trùng.
9. Kiểm ownership và approval khi đổi SLO/denominator.
10. Có quy trình incident nếu log/report tiết lộ credentials.

Một dashboard do CI PR tự xuất JSON `success=true` mà không có nguồn đáng tin **không thể dùng làm security gate**.

## 32. Lab Python offline 1: đo scan success không đếm trùng retry

Lab này mô phỏng registry của **required scan obligations**. Nó không gọi Semgrep, CodeQL, ZAP, CI hoặc network và không truy cập filesystem. Mục tiêu:
- Tính đúng tỷ lệ success theo obligation.
- Có tách first-attempt và eventual.
- Giữ scan required nhưng không có run trong denominator.
- Không nhân denominator vì có retries.
- Trả `None` khi mẫu số bằng 0.
- Reject dữ liệu không nhất quán và ID trùng.
- Không cho `AUTH_COVERAGE_GAP`/`INVALID_REPORT` là verified success.

### 32.1. Mô hình input và kết quả

```python
# training_scan_reliability.py
# Python 3.10+, chỉ dùng standard library.
from dataclasses import dataclass
from typing import Optional
import unittest


TERMINAL_OUTCOMES = frozenset({
    "COMPLETE_VERIFIED",
    "COMPLETE_PARTIAL",
    "AUTH_COVERAGE_GAP",
    "TARGET_MISMATCH",
    "FAILED",
    "TIMED_OUT",
    "CANCELLED",
    "BLOCKED_SAFETY",
    "INVALID_REPORT",
    "NOT_RUN",
    "UNKNOWN",
})


@dataclass(frozen=True)
class ScanObligation:
    obligation_id: str
    required: bool
    due: bool
    outcome: str
    on_time: bool
    attempts: int
    first_attempt_verified: bool


@dataclass(frozen=True)
class ScanMetrics:
    due: int
    on_time_verified: int
    eventual_verified: int
    first_pass_verified: int
    obligations_with_attempt: int
    total_attempts: int
    missing_run: int
    failed_or_unknown: int

    def on_time_rate(self) -> Optional[float]:
        return self.on_time_verified / self.due if self.due else None

    def eventual_rate(self) -> Optional[float]:
        return self.eventual_verified / self.due if self.due else None

    def first_pass_rate(self) -> Optional[float]:
        return self.first_pass_verified / self.due if self.due else None

    def retry_amplification(self) -> Optional[float]:
        return (
            self.total_attempts / self.obligations_with_attempt
            if self.obligations_with_attempt else None
        )


def evaluate_scans(rows: list[ScanObligation]) -> ScanMetrics:
    seen: set[str] = set()
    due = on_time = eventual = first = attempted = tries = missing = bad = 0

    for row in rows:
        if not row.obligation_id.strip():
            raise ValueError("blank obligation ID")
        if row.obligation_id in seen:
            raise ValueError("duplicate obligation ID")
        seen.add(row.obligation_id)

        if row.outcome not in TERMINAL_OUTCOMES:
            raise ValueError("invalid outcome")
        if row.attempts < 0:
            raise ValueError("negative attempt count")
        if row.outcome == "NOT_RUN" and row.attempts != 0:
            raise ValueError("NOT_RUN must have zero attempts")
        if row.outcome != "NOT_RUN" and row.attempts == 0:
            raise ValueError("outcome cannot exist without attempt")
        if row.first_attempt_verified:
            if row.outcome != "COMPLETE_VERIFIED" or row.attempts < 1:
                raise ValueError("first pass cannot be unverified")
        if row.on_time and row.outcome != "COMPLETE_VERIFIED":
            raise ValueError("on-time verification needs verified outcome")

        # Chỉ obligations bắt buộc ĐÃ ĐẾN HẠN mới vào mẫu số.
        if not row.required or not row.due:
            continue

        due += 1
        verified = row.outcome == "COMPLETE_VERIFIED"

        if verified:
            eventual += 1
            if row.on_time:
                on_time += 1
            if row.first_attempt_verified:
                first += 1
        else:
            bad += 1

        if row.attempts > 0:
            attempted += 1
            tries += row.attempts
        else:
            missing += 1

    return ScanMetrics(
        due=due,
        on_time_verified=on_time,
        eventual_verified=eventual,
        first_pass_verified=first,
        obligations_with_attempt=attempted,
        total_attempts=tries,
        missing_run=missing,
        failed_or_unknown=bad,
    )


def obligation(
    obligation_id: str,
    outcome: str = "COMPLETE_VERIFIED",
    attempts: int = 1,
    on_time: bool = True,
    first_pass: bool = True,
    required: bool = True,
    due: bool = True,
) -> ScanObligation:
    return ScanObligation(
        obligation_id, required, due, outcome,
        on_time, attempts, first_pass
    )


class ScanReliabilityTests(unittest.TestCase):
    def test_one_success(self):
        m = evaluate_scans([obligation("a")])
        self.assertEqual(m.on_time_rate(), 1.0)
        self.assertEqual(m.eventual_rate(), 1.0)

    def test_zero_obligations_is_na(self):
        m = evaluate_scans([])
        self.assertIsNone(m.on_time_rate())
        self.assertIsNone(m.eventual_rate())
        self.assertIsNone(m.retry_amplification())

    def test_missing_required_run_is_failure(self):
        m = evaluate_scans([
            obligation("a", "NOT_RUN", attempts=0,
                       on_time=False, first_pass=False),
        ])
        self.assertEqual(m.due, 1)
        self.assertEqual(m.missing_run, 1)
        self.assertEqual(m.on_time_rate(), 0.0)

    def test_auth_gap_not_verified(self):
        m = evaluate_scans([
            obligation("a", "AUTH_COVERAGE_GAP",
                       on_time=False, first_pass=False),
        ])
        self.assertEqual(m.eventual_rate(), 0.0)

    def test_invalid_report_not_verified(self):
        m = evaluate_scans([
            obligation("a", "INVALID_REPORT",
                       on_time=False, first_pass=False),
        ])
        self.assertEqual(m.failed_or_unknown, 1)

    def test_late_verified_not_on_time(self):
        m = evaluate_scans([
            obligation("a", on_time=False, first_pass=True),
        ])
        self.assertEqual(m.on_time_rate(), 0.0)
        self.assertEqual(m.eventual_rate(), 1.0)
        self.assertEqual(m.first_pass_rate(), 1.0)

    def test_retry_does_not_multiply_obligation(self):
        m = evaluate_scans([
            obligation("a", attempts=2, first_pass=False),
        ])
        self.assertEqual(m.due, 1)
        self.assertEqual(m.total_attempts, 2)
        self.assertEqual(m.retry_amplification(), 2.0)

    def test_ten_obligations_thirteen_attempts(self):
        rows = [
            obligation(f"first-{i}") for i in range(7)
        ]
        rows.extend([
            obligation(f"retry-{i}", attempts=2, first_pass=False)
            for i in range(2)
        ])
        rows.append(
            obligation("failed", "FAILED", attempts=2,
                       on_time=False, first_pass=False)
        )
        m = evaluate_scans(rows)
        self.assertEqual((m.due, m.total_attempts), (10, 13))
        self.assertAlmostEqual(m.on_time_rate(), 0.9)
        self.assertAlmostEqual(m.first_pass_rate(), 0.7)
        self.assertAlmostEqual(m.retry_amplification(), 1.3)

    def test_not_due_not_in_denominator(self):
        m = evaluate_scans([
            obligation("future", due=False),
        ])
        self.assertEqual(m.due, 0)

    def test_nonrequired_not_in_denominator(self):
        m = evaluate_scans([
            obligation("ad-hoc", required=False),
        ])
        self.assertEqual(m.due, 0)

    def test_duplicate_id_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([obligation("a"), obligation("a")])

    def test_blank_id_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([obligation(" ")])

    def test_invalid_outcome_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([obligation("a", outcome="MAGIC_PASS")])

    def test_negative_attempt_count_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", attempts=-1)
            ])

    def test_not_run_with_attempts_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="NOT_RUN", attempts=1,
                           on_time=False, first_pass=False)
            ])

    def test_outcome_without_attempt_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="FAILED", attempts=0,
                           on_time=False, first_pass=False)
            ])

    def test_first_pass_invalid_status_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="FAILED",
                           on_time=False, first_pass=True)
            ])

    def test_unverified_on_time_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="FAILED",
                           on_time=True, first_pass=False)
            ])


if __name__ == "__main__":
    unittest.main()
```

Nếu người học lưu file trong **lab riêng**, có thể chạy sau:

```bash
python -m unittest -v training_scan_reliability
```

**Chưa chạy Python hoặc unit tests trong STEP 4.** 18 phép kiểm trên minh họa logic, không chứng thực scanner thực. Trong production:
- Registry cần ghi đúng obligations trước chạy.
- Outcome và on-time phải tính từ trusted status/provenance.
- Tất cả attempts/retries cần được thu đủ.
- `COMPLETE_VERIFIED` phải kiểm source/target/scope và report.
- Scan đã xảy ra sau deadline có thể tạo nhiều loại timestamp; cần policy rõ.
- Không để PR tự khai outcome/first pass.
- Các obligations chưa đến hạn không nên bị coi thất bại sớm.
- Nếu dữ liệu đáng ngờ, đánh dấu unknown và đối chiếu nguồn.

### 32.2. Hạn chế có chủ ý của bài tập

Mô hình không xử lý:
- Event time và due-time windows.
- Retry order và idempotent event ingestion.
- Partial coverage của từng module.
- Auth checkpoints/tenant.
- Findings risk/quality gate.
- Canceled runs safety incident và cleanup.
- Confidence intervals/trend detection.
- Duplicate worker jobs trong cùng attempt.
- Eventual completion sau observation window.

Từng phần nên được kiểm bằng integration tests trước khi dùng verdict ở release.

## 33. Lab Python offline 2: tỷ lệ đăng nhập và checkpoint không bị “đẹp giả”

Bài thứ hai tách ba tập dữ liệu:
- **Login attempts:** lần đăng nhập dự kiến dùng tài khoản hợp lệ.
- **Required checkpoints:** các phép thử identity/session lên lịch, kể cả khi mất telemetry.
- **Required operation-role pairs:** những API thực sự cần kiểm bằng principal đúng.

Nhờ vậy có thể phân biệt:
- Login flow hoạt động nhưng checkpoint mất.
- Checkpoint valid nhưng API chưa reached.
- Positive control sai do account/role.
- Negative login cố ý dùng mật khẩu sai không làm giảm reliability của scanner login bình thường.
- Zero denominator là `N/A`.
- Duplicate events không được đếm hai lần.

### 33.1. Mô hình tính toán

```python
# training_auth_reliability.py
# Python 3.10+, standard library only.
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class LoginAttempt:
    attempt_id: str
    eligible: bool
    started: bool
    identity_match: Optional[bool]
    own_object_positive: Optional[bool]


@dataclass(frozen=True)
class AuthCheckpoint:
    checkpoint_id: str
    required: bool
    observed: bool
    identity_match: Optional[bool]
    own_object_positive: Optional[bool]


@dataclass(frozen=True)
class RequiredOperation:
    operation_key: str
    required: bool
    reached: bool
    session_valid: bool
    tested: bool


@dataclass(frozen=True)
class AuthMetrics:
    planned_logins: int
    attempted_eligible_logins: int
    valid_login_attempts: int
    required_checkpoints: int
    observed_checkpoints: int
    valid_checkpoints: int
    required_operations: int
    tested_authenticated_operations: int

    def valid_login_rate(self) -> Optional[float]:
        n = self.attempted_eligible_logins
        return self.valid_login_attempts / n if n else None

    def planned_login_success(self) -> Optional[float]:
        n = self.planned_logins
        return self.valid_login_attempts / n if n else None

    def observed_checkpoint_validity(self) -> Optional[float]:
        n = self.observed_checkpoints
        return self.valid_checkpoints / n if n else None

    def planned_checkpoint_coverage(self) -> Optional[float]:
        n = self.required_checkpoints
        return self.observed_checkpoints / n if n else None

    def planned_checkpoint_success(self) -> Optional[float]:
        n = self.required_checkpoints
        return self.valid_checkpoints / n if n else None

    def authenticated_operation_coverage(self) -> Optional[float]:
        n = self.required_operations
        return self.tested_authenticated_operations / n if n else None


def unique_nonempty_ids(items, key_name: str) -> None:
    seen: set[str] = set()
    for item in items:
        key = getattr(item, key_name)
        if not isinstance(key, str) or not key.strip():
            raise ValueError("missing unique key")
        if key in seen:
            raise ValueError("duplicate key")
        seen.add(key)


def evaluate_auth(
    logins: list[LoginAttempt],
    checks: list[AuthCheckpoint],
    operations: list[RequiredOperation],
) -> AuthMetrics:
    unique_nonempty_ids(logins, "attempt_id")
    unique_nonempty_ids(checks, "checkpoint_id")
    unique_nonempty_ids(operations, "operation_key")

    planned_login = attempted_login = valid_login = 0
    required_checks = observed_checks = valid_checks = 0
    required_ops = tested_ops = 0

    for login in logins:
        if not login.started and (
            login.identity_match is not None
            or login.own_object_positive is not None
        ):
            raise ValueError("unstarted login has result")

        # eligible=False: intentional bad-credential negative tests
        # không thuộc SLI của scanner login bình thường.
        if not login.eligible:
            continue

        planned_login += 1
        if login.started:
            attempted_login += 1
            if (
                login.identity_match is True
                and login.own_object_positive is True
            ):
                valid_login += 1

    for check in checks:
        if not check.observed and (
            check.identity_match is not None
            or check.own_object_positive is not None
        ):
            raise ValueError("missing checkpoint has invented result")

        if not check.required:
            continue

        required_checks += 1
        if check.observed:
            observed_checks += 1
            if (
                check.identity_match is True
                and check.own_object_positive is True
            ):
                valid_checks += 1

    for operation in operations:
        if operation.tested and (
            not operation.reached or not operation.session_valid
        ):
            raise ValueError("tested operation lacks valid session/handler")

        if not operation.required:
            continue

        required_ops += 1
        if operation.tested:
            tested_ops += 1

    return AuthMetrics(
        planned_logins=planned_login,
        attempted_eligible_logins=attempted_login,
        valid_login_attempts=valid_login,
        required_checkpoints=required_checks,
        observed_checkpoints=observed_checks,
        valid_checkpoints=valid_checks,
        required_operations=required_ops,
        tested_authenticated_operations=tested_ops,
    )


def valid_login(key="l1") -> LoginAttempt:
    return LoginAttempt(key, True, True, True, True)


def valid_check(key="c1") -> AuthCheckpoint:
    return AuthCheckpoint(key, True, True, True, True)


def valid_operation(key="GET:orders:buyer-A") -> RequiredOperation:
    return RequiredOperation(key, True, True, True, True)


class AuthReliabilityTests(unittest.TestCase):
    def test_all_three_rates_one(self):
        m = evaluate_auth(
            [valid_login()], [valid_check()], [valid_operation()]
        )
        self.assertEqual(m.valid_login_rate(), 1.0)
        self.assertEqual(m.planned_checkpoint_success(), 1.0)
        self.assertEqual(m.authenticated_operation_coverage(), 1.0)

    def test_zero_samples_is_not_100_percent(self):
        m = evaluate_auth([], [], [])
        self.assertIsNone(m.valid_login_rate())
        self.assertIsNone(m.planned_checkpoint_success())
        self.assertIsNone(m.authenticated_operation_coverage())

    def test_missing_planned_login_not_excluded(self):
        m = evaluate_auth(
            [
                valid_login(),
                LoginAttempt("missing", True, False, None, None),
            ], [], []
        )
        self.assertEqual(m.valid_login_rate(), 1.0)
        self.assertEqual(m.planned_login_success(), 0.5)

    def test_invalid_login_reduces_attempt_rate(self):
        m = evaluate_auth([
            valid_login("good"),
            LoginAttempt("bad", True, True, False, False),
        ], [], [])
        self.assertEqual(m.valid_login_rate(), 0.5)

    def test_wrong_principal_is_invalid(self):
        m = evaluate_auth([
            LoginAttempt("mismatch", True, True, False, True),
        ], [], [])
        self.assertEqual(m.valid_login_rate(), 0.0)

    def test_negative_bad_password_excluded(self):
        m = evaluate_auth([
            valid_login("real"),
            LoginAttempt("negative-test", False, True, False, False),
        ], [], [])
        self.assertEqual(m.planned_logins, 1)
        self.assertEqual(m.valid_login_rate(), 1.0)

    def test_missing_checkpoint_lowers_planned_success(self):
        m = evaluate_auth([], [
            valid_check(),
            AuthCheckpoint("missing", True, False, None, None),
        ], [])
        self.assertEqual(m.observed_checkpoint_validity(), 1.0)
        self.assertEqual(m.planned_checkpoint_coverage(), 0.5)
        self.assertEqual(m.planned_checkpoint_success(), 0.5)

    def test_observed_invalid_checkpoint(self):
        m = evaluate_auth([], [
            AuthCheckpoint("expired", True, True, False, False),
        ], [])
        self.assertEqual(m.observed_checkpoint_validity(), 0.0)

    def test_unknown_observed_identity_not_valid(self):
        m = evaluate_auth([], [
            AuthCheckpoint("unknown", True, True, None, None),
        ], [])
        self.assertEqual(m.planned_checkpoint_success(), 0.0)

    def test_zero_checkpoints_na(self):
        m = evaluate_auth([valid_login()], [], [])
        self.assertIsNone(m.observed_checkpoint_validity())

    def test_optional_checkpoint_not_counted(self):
        m = evaluate_auth([], [
            AuthCheckpoint("optional", False, False, None, None),
        ], [])
        self.assertEqual(m.required_checkpoints, 0)

    def test_missing_operation_lowers_coverage(self):
        m = evaluate_auth([], [], [
            valid_operation("own"),
            RequiredOperation("search", True, False, False, False),
        ])
        self.assertEqual(m.authenticated_operation_coverage(), 0.5)

    def test_operation_claimed_tested_without_auth_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [], [
                RequiredOperation("bad", True, True, False, True),
            ])

    def test_operation_claimed_tested_without_handler_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [], [
                RequiredOperation("bad", True, False, True, True),
            ])

    def test_optional_operation_not_in_denominator(self):
        m = evaluate_auth([], [], [
            RequiredOperation("optional", False, False, False, False),
        ])
        self.assertIsNone(m.authenticated_operation_coverage())

    def test_duplicate_login_ids_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([valid_login(), valid_login()], [], [])

    def test_duplicate_checkpoint_ids_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [valid_check(), valid_check()], [])

    def test_duplicate_operation_ids_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [], [
                valid_operation(), valid_operation()
            ])

    def test_missing_checkpoint_with_result_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [
                AuthCheckpoint("c", True, False, True, True),
            ], [])

    def test_unstarted_login_with_result_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([
                LoginAttempt("l", True, False, True, True),
            ], [], [])


if __name__ == "__main__":
    unittest.main()
```

Người học có thể lưu file trong lab riêng và tự chạy:

```bash
python -m unittest -v training_auth_reliability
```

**Không chạy Python/tests trong bước biên soạn này.** 20 test functions chỉ minh họa bất biến logic; không khẳng định đã được QA chạy thực. Các input `identity_match=True` và `session_valid=True` trong production phải được **trusted probe xác minh**, không do PR tự khai.

### 33.2. Hạn chế của mô hình

- Không thực hiện login, CSRF/OIDC/SSO.
- Không hiểu quyền owner/tenant trong business DB.
- Không phân biệt 403 expected denial và denial do CSRF tự động.
- Không phân loại partial scan stages/false positives.
- Không chặn scanner ngoài scope.
- Không hỗ trợ session valid-time integral.
- Không tích hợp OpenTelemetry/Prometheus thật.
- Không chứng minh test fixtures được seed đúng.
- Không xác minh scan completion/rule execution.
- Không phản ánh role-dependent coverage nếu `operation_key` bị map sai.
- Không giải quyết security incident khi `wrong principal`.
- Không tạo release verdict độc lập.

Mục tiêu là giúp người học nhận thấy **đăng nhập thành công, checkpoint hợp lệ và operation coverage là ba phép đo khác nhau**.

## 34. Gắn hai lab: scan success phải phụ thuộc required auth evidence

Một system thật có thể kết hợp:
1. Scan obligation đầy đủ chưa?
2. Tool execution hoàn tất chưa?
3. Target/build/rule/scope có khớp?
4. Với authenticated DAST, login plan có đạt identity checks?
5. Required session checkpoints và operations có đạt contract?
6. Report có hợp lệ và mọi trang dữ liệu đã được lấy?
7. Safety/cleanup có đạt?
8. Findings risk gate có cần chặn không?

Các điều kiện 1–7 quyết định **verified scan completion**; điều kiện 8 quyết định **security risk acceptance**.

### 34.1. Ví dụ hai kết quả khác nhau

**Run A:** ZAP hoàn tất, report valid, không có High findings nhưng authenticated operation coverage chỉ 3/10. Verdict: `AUTH_COVERAGE_GAP`; metrics success=false, không ghi release PASS.

**Run B:** ZAP hoàn tất, tất cả 10/10 required operations reached, có một confirmed High issue. Verdict: scan `COMPLETE_VERIFIED`; security gate `BLOCK_FINDINGS`.

Đây là cặp ví dụ cốt lõi: **tool tìm ra lỗ hổng không phải công cụ chạy lỗi**; công cụ không kiểm đủ thì không đáng tin dù report sạch.

## 35. Hai mươi tình huống làm sai tỷ lệ

| Mã | Quan sát | Kết luận sai | Cách xử lý |
| --- | --- | --- | --- |
| T1 | ZAP zero alerts vì chỉ thấy login | DAST success | `AUTH_COVERAGE_GAP` |
| T2 | Semgrep nonzero exit do security findings | Scanner crash | Tách execution và finding gate |
| T3 | CodeQL DB thiếu auth module | Full scan success | `PARTIAL_COVERAGE` |
| T4 | Required PR scan bị scheduler skip | Không có trong denominator | `NOT_RUN` vẫn tính |
| T5 | Một scan retry bốn lần | Bốn release scans | Một obligation, bốn attempts |
| T6 | Không có scan đến hạn | Báo 100% | `N/A`, count=0 |
| T7 | HTTP 200 nhưng body login HTML | Valid login | Identity và positive control |
| T8 | Buyer A→B2 bị 403 | Login failed | Negative authz có thể PASS |
| T9 | A→A1 và A→B2 đều 403 | BOLA được chặn | Deny-all/CSRF có thể sai |
| T10 | Token refresh ở cuối run | Cả run valid | Kiểm interval invalid, missed APIs |
| T11 | Mất bốn checkpoints | Chỉ báo validity 5/6 | Báo planned 5/10 và missing |
| T12 | SAST không có user login | Login validity 100% | `N/A` |
| T13 | DAST dùng admin | Buyer routes tested | Tách role/tenant |
| T14 | Global success 99%, service critical 0% | Hệ thống ổn | Alert riêng critical service |
| T15 | Scan complete sau deadline | On-time success | Tách eventual/on-time |
| T16 | JSON parser fail trả [] | No vulnerabilities | `INVALID_REPORT` |
| T17 | Image đổi khi scan đang chạy | Result dùng được | `TARGET_MISMATCH` |
| T18 | DAST probes đa số bị 429 | Scan đã kiểm đủ | `THROTTLED_COVERAGE_GAP` |
| T19 | Login negative test cố nhập sai pass | Giảm scanner login reliability | Tách intentional negative cohort |
| T20 | Scanner tìm High issue | Scan failed | Verified scan, finding gate BLOCK |

Với mỗi tình huống, cần xác định **đơn vị đo, tử/mẫu, evidence, failure reason, owner và liệu artifact hiện tại đã đủ căn cứ ra quyết định release hay chưa**.

## 36. Case study: một tuần có 30 nghĩa vụ quét

Giả sử một nhóm vận hành:
- 30 required scan obligations đến hạn.
- 24 hoàn thành verified đúng hạn.
- 2 hoàn thành verified nhưng trễ.
- 2 DAST execution complete nhưng auth coverage gap.
- 1 CodeQL timeout.
- 1 scheduler skip.

Trong các DAST jobs:
- 40 eligible login flows theo plan, 32 thực hiện, 28 valid.
- 120 required session checkpoints, 100 observed, 85 valid.
- 70 required authenticated operation-role pairs, 42 tested.

### 36.1. Tính số

| Metric | Phép tính | Kết quả |
| --- | --- | --- |
| On-time verified scan success | `24/30` | 80% |
| Eventual verified success | `26/30` | 86,7% |
| Login validity among attempted | `28/32` | 87,5% |
| Planned login success | `28/40` | 70% |
| Observed checkpoint validity | `85/100` | 85% |
| Planned checkpoint coverage | `100/120` | 83,3% |
| Planned checkpoint success | `85/120` | 70,8% |
| Authenticated operation coverage | `42/70` | 60% |

**Các số liệu đều giả định.** Không so tỷ lệ của SAST với tỷ lệ đăng nhập, vì chúng có đối tượng/mẫu số khác. Một tuần có on-time scan success 80%, nhưng thiếu auth coverage còn nghiêm trọng hơn ở những API bắt buộc.

### 36.2. Đọc số đúng cách

- Hai scan auth-gap không thể tính verified completion.
- Planned login success 70% thấp hơn 87,5% observed vì 8 flows **không thực hiện**.
- Session checkpoint thiếu 20/120 có thể làm khuất khoảng session invalid.
- Operation coverage 60% không đủ nếu release policy yêu cầu 100% ở những routes critical.
- Một CodeQL timeout là vấn đề SAST/CI, **không đưa vào login denominator**.
- Findings từ những run partial vẫn được giữ và xử lý.

### 36.3. Ưu tiên cải thiện

Sửa scheduler skip, CodeQL timeout và auth refresh/CSRF; bổ sung checkpoint telemetry, kiểm positive controls; giảm login retry storms; rerun affected operations trên đúng image; giữ quality gate fail-closed cho đến khi đủ evidence.

## 37. Runbook khi tỷ lệ success giảm

```mermaid
flowchart TD
    A["SLI falls / required scan missing"] --> B{"Metric cohort or data pipeline changed?"}
    B -- "Yes" --> C["Audit schema, denominator, duplicates"]
    B -- "No" --> D{"Scheduler and scanner started?"}
    D -- "No" --> E["Fix CI, queue, permissions"]
    D -- "Yes" --> F{"Execution, scope and report verified?"}
    F -- "No" --> G["Build, rules, extraction, target, parser"]
    F -- "Yes" --> H{"DAST requires auth?"}
    H -- "Yes" --> I{"Identity and operations reached?"}
    I -- "No" --> J["Login, CSRF, session, role, fixture"]
    I -- "Yes" --> K["Triage findings separately"]
    H -- "No" --> K
    C --> L["Recompute trusted metrics"]
    E --> L
    G --> L
    J --> L
    K --> L
```

### 37.1. Checklist cho on-call

1. Ghi SLI revision, cohort, time window và counts.
2. So planned obligations với attempts có trong collector.
3. Phân tách affected services, scanner và auth roles.
4. Kiểm top reason codes và scanner completion.
5. So source/image/policy versions trước/sau.
6. Với SAST, kiểm file inventory, CodeQL extraction và rule loading.
7. Với DAST, kiểm identity, own-object control, CSRF, token refresh và reached operations.
8. Tìm missing events, duplicate event IDs hoặc parser errors.
9. Nếu có wrong principal/out-of-scope/side effects, **dừng và xử lý theo incident policy**.
10. Sửa root causes, rerun trong scope được phép với retry budget.
11. Recompute metrics từ trusted registry, không sửa bằng tay mẫu số.
12. Lưu postmortem và update automation/regression tests.

Không retry vô hạn: nhiều lần login có thể khóa tài khoản, nhiều active probes có thể làm staging quá tải.

## 38. Giám sát chính hệ thống đo

Một metric pipeline cũng có thể sai. Theo dõi:
- Tỷ lệ ingest events thành công.
- Required obligations không có attempts.
- Thời gian từ scanner completion đến metric finalized.
- Số event duplicate/out-of-order.
- Số `UNKNOWN`, `INVALID_REPORT`, `TELEMETRY_MISSING`.
- Schema migration/adapter version mismatches.
- Checkpoint emission gaps.
- Report stale hoặc target mismatch.
- Độ trễ khi on-call phản hồi.
- Số thay đổi policy/exception không được phê duyệt.

### 38.1. Trigger đánh giá lại SLI

- Scanner/CI/ruleset version đổi.
- Ứng dụng thêm language, module, route hoặc role.
- Auth flow từ session cookie sang OIDC hoặc thay token TTL.
- Thay cadence PR/nightly/release.
- Thêm scanner mới hoặc đổi coverage policy.
- Metrics schema/Prometheus exporter đổi.
- Có false PASS vì auth hoặc report integrity.
- Service mới xử lý dữ liệu nhạy cảm hơn.

**SLI phải được versioned và có thể tái tính từ raw events**, nếu không các trend trước/sau thay đổi có thể không so sánh được.

## 39. Mẫu báo cáo hiệu quả tuần (minh họa)

```yaml
# Internal report, KHÔNG phải vendor schema và KHÔNG phải số liệu thật.
weekly_scan_effectiveness:
  report_id: "TRAINING-METRICS-031"
  period_utc: "2026-12-01/2026-12-08"
  cohort: "required-due-obligations"
  formula_revision: "training-v1"
  source: "trusted-obligation-and-events"
  reviewed_by: "NOT_ASSIGNED"

  scan_results:
    due_required: 30
    verified_on_time: 24
    verified_eventual: 26
    auth_coverage_gap: 2
    tool_timeout: 1
    missing_run: 1
    on_time_pct: 80.0
    eventual_pct: 86.67

  auth_results:
    planned_eligible_logins: 40
    attempted_eligible_logins: 32
    valid_logins: 28
    attempted_login_valid_pct: 87.5
    planned_login_success_pct: 70.0
    required_checkpoints: 120
    observed_checkpoints: 100
    valid_checkpoints: 85
    planned_checkpoint_success_pct: 70.83

  api_coverage:
    required_operation_role_pairs: 70
    tested_operation_role_pairs: 42
    coverage_pct: 60.0

  controls:
    source_and_policy_provenance: "NOT_MEASURED"
    scanner_report_integrity: "NOT_MEASURED"
    credentials_revoked: "NOT_VERIFIED"

  security_findings:
    confirmed_critical: null
    pending_triage: null
    release_decision: "NOT_EVALUATED"

  actions:
    - "investigate-scheduler-skip"
    - "fix-auth-refresh-and-checkpoints"
    - "investigate-codeql-timeout"
    - "improve-required-route-coverage"

  limitations:
    - "All values are synthetic training examples"
```

Không lấy `NOT_MEASURED` làm thành công. Trong báo cáo thật cần owner, run links/evidence đã redaction, scan versions, timestamps, điều kiện exclude và phương án xử lý failures.

## 40. Thực hành: tính tỷ lệ cho sáu scan obligations

Giả sử một CI pipeline có dữ liệu:

| ID | Scanner | Attempts | Execution | Coverage | On-time verified? | Finding |
| --- | --- | ---: | --- | --- | --- | --- |
| R1 | Semgrep | 1 | COMPLETE | VERIFIED | YES | High confirmed |
| R2 | CodeQL | 2 | Retry then COMPLETE | VERIFIED | YES | 0 new |
| R3 | ZAP | 1 | COMPLETE | LOGIN_ONLY | NO | 0 |
| R4 | ZAP | 1 | COMPLETE | VERIFIED | YES | Medium pending |
| R5 | Semgrep | 1 | TIMED_OUT | UNKNOWN | NO | Partial |
| R6 | ZAP | 0 | NOT_RUN | UNKNOWN | NO | Unknown |

R1–R6 là **sáu required obligations**, đều đến hạn. R2 có hai attempts vì retry.

### 40.1. Bài toán

1. Đếm obligations, attempts và những obligations có ít nhất một attempt.
2. Tính eventual verified scan success.
3. Tính first-attempt verified rate.
4. Tính on-time verified rate.
5. Tính retry amplification.
6. Giải thích vì sao R1 có thể scan success nhưng release blocked.
7. Giải thích vì sao R3 không có DAST verified coverage.
8. R5 đã có partial findings thì xử lý thế nào?
9. R6 missing run phải xuất hiện ở đâu?
10. Thiết kế hai auth probes cho buyer A và support S.
11. Chọn Prometheus labels không chứa token/user ID.
12. Nêu vì sao Medium pending ở R4 không tự là false positive.

### 40.2. Đáp án định hướng

- Required obligations: **6**.
- Attempts: **6** (R1=1, R2=2, R3=1, R4=1, R5=1, R6=0).
- Obligations có attempt: **5**.
- Verified obligations: R1, R2, R4 = **3/6 = 50%** eventual/on-time verified.
- First-attempt verified: R1, R4 = **2/6 ≈ 33,3%**.
- Retry amplification: `6/5 = 1,2`.
- R1 scanner hoạt động hợp lệ; finding High có thể làm `BLOCK_FINDINGS`.
- R3 execution hoàn tất nhưng auth không hợp lệ; `AUTH_COVERAGE_GAP`.
- R5 incomplete, vẫn giữ findings đã thấy để triage.
- R6 vẫn thuộc denominator; không có attempt vì scheduler fail.
- R4 cần review Medium theo context, không hạ severity tự động.

**Lưu ý:** Số attempts = 6, không phải 7; khi có bảng nhiều attempts, cần cộng theo đúng từng obligation và tránh nhân bản denominator khi join. Nếu một báo cáo tính nhầm, cần sửa trước khi dùng kết luận.

## 41. Câu hỏi tự kiểm

1. Vì sao scanner exit 0 không nhất thiết là verified scan success?
2. Vì sao CodeQL database thiếu module không được tính full-scope success?
3. Semgrep phát hiện High issue có là scanner failure không?
4. Vì sao cần obligation registry để đo missing runs?
5. Retry bốn lần làm tăng obligations hay attempts?
6. Phân biệt first-pass, eventual và on-time verified.
7. Không có obligations đến hạn, tỷ lệ là bao nhiêu?
8. Vì sao tỷ lệ weighted toàn công ty có thể che service critical 0%?
9. HTTP 200 login HTML có là valid login?
10. Làm sao xác minh principal, role và tenant đúng?
11. A→B2 trả 403 có nghĩa session invalid không?
12. A→A1 cũng 403 cần kiểm gì?
13. Tại sao checkpoint validity không đủ nếu telemetry bị mất?
14. Phân biệt login-flow validity và authenticated operation coverage.
15. Refresh thành công cuối scan có chứng minh cả scan valid?
16. 401, 403 và 429 có ngữ nghĩa gì khác nhau?
17. SAST login validity nên là N/A hay 100%?
18. Có tính intentional wrong-password tests vào reliability không?
19. Scanner timeout nhưng có finding thật: làm gì?
20. Security findings gate và scan integrity gate khác nhau thế nào?
21. Nêu ba trường không được cho vào metric labels.
22. Nếu parser lỗi rồi trả [] sẽ gây rủi ro gì?
23. Ai có quyền thay đổi cohort/exception policy?
24. SLO 99% tuần có cho phép một release bỏ scan bắt buộc?
25. Khi identity probe trả principal khác expected phải làm gì?

### 41.1. Đáp án ngắn

1. Scope/coverage/report có thể thiếu.
2. Thiếu dữ liệu source.
3. Không; finding gate có thể block.
4. Để đếm nghĩa vụ bị bỏ không có event scanner.
5. Attempts tăng; obligations không đổi.
6. Khác thứ tự lần thử và deadline.
7. N/A, count=0.
8. Project nhiều runs có thể áp đảo service ít runs.
9. Không; cần identity/positive control.
10. Endpoint identity và own-object positive oracle.
11. Không, negative authz deny có thể đúng.
12. Session/CSRF/harness và positive control.
13. Observed chỉ đo dữ liệu còn lại, cần planned denominator.
14. Một metric kiểm login flow, một metric kiểm API thực tested.
15. Không; có thể mất quyền giữa scan.
16. Auth thiếu, authz/CSRF deny, throttling.
17. N/A với application login.
18. Không, đó là cohort negative tests riêng.
19. Giữ finding và đánh dấu scan incomplete.
20. Một scan tìm lỗi vẫn có thể completed.
21. Cookie/token, user email, full URL/query.
22. False-clean security verdict.
23. Owner có thẩm quyền, approval và audit.
24. Không, release kiểm artifact riêng.
25. Dừng/điều tra principal mismatch, bảo toàn evidence an toàn.

## 42. Checklist triển khai đo hiệu quả quét và xác thực

### A. Định nghĩa hai nhóm chỉ số

- [ ] Có owner và metric definition revision.
- [ ] Có required obligations trước khi scanner chạy.
- [ ] Chọn time window/due-time cohort nhất quán.
- [ ] Phân biệt scan obligation, attempt và retry.
- [ ] Tách execution completion khỏi verified coverage.
- [ ] Có first-pass, on-time và eventual metric.
- [ ] Mẫu số 0 trả N/A, không tự đặt 100%.
- [ ] Dữ liệu missing hoặc unknown không được tự coi PASS.
- [ ] Có chính sách exclusions/accepted skips được phê duyệt.
- [ ] SLO vận hành không tự thay finding/release gate.

### B. DAST authentication và operation reachability

- [ ] Sử dụng test accounts/tenants được cấp phép.
- [ ] Có identity endpoint hoặc oracle tương đương.
- [ ] Positive own-object control xác nhận quyền hợp lệ.
- [ ] Negative other-object control có expected denial.
- [ ] Không coi 200 HTML login page là valid.
- [ ] Không coi mọi 403 là login failure.
- [ ] Checkpoints có lịch, observed và missing counts.
- [ ] Kiểm lại sau refresh/session rotation.
- [ ] Có operation-role inventory và coverage riêng.
- [ ] Intentionally invalid password tests thuộc cohort khác.
- [ ] Có giới hạn login retries/rate/account lockout.
- [ ] Wrong principal/tenant mismatch phải được điều tra ưu tiên.

### C. Scanner và dữ liệu quan sát

- [ ] Semgrep source/rules/files/ignored paths được kiểm.
- [ ] CodeQL build extraction/modules/query suites được kiểm.
- [ ] ZAP context/auth/operations/rules/report đúng plan.
- [ ] Report gắn đúng source commit/image/scan run.
- [ ] CI exit code findings không bị nhầm scanner crash.
- [ ] Scanner timeout/report invalid không tạo zero findings giả.
- [ ] Event IDs và retries không bị đếm trùng.
- [ ] Data ingest missing events được phát hiện.
- [ ] Metrics có numerator, denominator, sample count, time window.
- [ ] Có breakdown service, scanner, environment và role.
- [ ] Không gắn token, cookie, email hay run UUID vào Prometheus labels.
- [ ] Raw evidence được redaction và lưu restricted có retention.

### D. CI/CD, quality gate và ứng phó

- [ ] Required scan không chạy → BLOCK_INCOMPLETE.
- [ ] Wrong artifact → TARGET_MISMATCH.
- [ ] Source module thiếu → COVERAGE_GAP.
- [ ] Login/page-only → AUTH_COVERAGE_GAP.
- [ ] Scanner incomplete → không PASS dù partial findings có giá trị.
- [ ] Scan hoàn tất có issue thật → security finding gate riêng.
- [ ] Tỷ lệ SLO chung cao không override một release scan thiếu.
- [ ] Có request/time/role/tenant safety controls cho DAST.
- [ ] Có cleanup/revoke temporary credentials sau scan.
- [ ] Có runbook, owner, escalation và incident handling.
- [ ] Có canary/regression tests khi đổi auth/scanner/policy.
- [ ] Có kế hoạch đánh giá lại SLI khi scope/stack thay đổi.

## 43. Tổng kết

- **Scan success rate phải đo theo required obligations**, kể cả những job bị scheduler bỏ sót. Retries là attempts riêng; không nhân đôi mẫu số obligation.
- **Tool terminal completion khác verified scan completion.** Phải có đúng artifact, source/modules/API scope, rule policy, authentication (nếu DAST yêu cầu) và báo cáo hợp lệ.
- **Login validity không phải tỷ lệ HTTP 200.** Identity/role/tenant và positive control phải đúng; một 403 ở negative authorization test có thể hoàn toàn hợp lệ.
- **Có ba góc nhìn xác thực khác nhau:** login-flow success, session checkpoint validity/coverage và authenticated operation coverage. Không lấy metric này thay metric khác.
- **N/A và UNKNOWN phải được giữ nguyên nghĩa.** Missing checkpoint, parser failure hoặc sample size bằng 0 không được tự chuyển thành 100% hay “0 vulnerabilities”.
- **Semgrep/CodeQL thuộc SAST**, không có application login session như ZAP. Chúng phải được đo qua source extraction, ruleset và report integrity.
- **Findings và scanner reliability độc lập:** scanner tìm thấy lỗ hổng không phải tool failure; scanner không kiểm đủ nhưng trả report rỗng không phải security success.
- **SLO phục vụ cải tiến vận hành**, còn release gate xét scan và findings của đúng artifact theo risk policy.
- **Dashboard đáng tin cần counts, denominators, cohorts, reasons, provenance và limitations**, không chỉ một con số xanh.
- **Metrics là dữ liệu bảo mật cần bảo vệ**: tránh PR tự khai success, mất telemetry, duplicate events, rò rỉ secret và policy drift.

Áp dụng các nguyên tắc này giúp đội DevSecOps đo được **scanner có thực sự chạy đến nơi cần kiểm hay không**, trước khi dùng phát hiện SAST/DAST để đưa ra quyết định bảo mật.
