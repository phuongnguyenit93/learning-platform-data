# Đánh giá quy trình bằng độ tin cậy, tốc độ phản hồi và khả năng duy trì

Một quy trình continuous inspection tốt cần làm được ba việc cùng lúc: tạo ra kết quả đáng tin cậy, đưa feedback đến developer đủ nhanh và có thể được vận hành lâu dài khi codebase, đội ngũ và công cụ thay đổi. Một pipeline chạy rất nhanh nhưng bỏ sót module hoặc dùng report cũ không phải là quy trình tốt. Một scanner phát hiện chính xác nhưng trả kết quả sau nhiều giờ có thể làm feedback mất giá trị. Một hệ thống có nhiều rule và dashboard nhưng không có owner, không quản lý version hoặc không thể cập nhật an toàn sẽ nhanh chóng trở thành gánh nặng.

Bài thực hành này đưa ra cách đánh giá quy trình theo ba chiều:

- **Độ tin cậy (reliability):** kết quả phân tích có đầy đủ, chính xác, ổn định, truy nguyên được và phản ánh đúng source revision hay không.
- **Tốc độ phản hồi (feedback speed):** developer nhận được kết quả có thể hành động nhanh đến đâu, và thời gian chờ nằm ở giai đoạn nào.
- **Khả năng duy trì (maintainability):** nhóm có thể quản lý cấu hình, rule, toolchain, baseline, exception và backlog qua nhiều chu kỳ mà không phụ thuộc vào một cá nhân hay thao tác thủ công hay không.

Ba chiều này cần được đánh giá riêng trước khi đưa ra kết luận. Không nên dùng một điểm tổng hợp duy nhất để che giấu một điểm yếu nghiêm trọng. Ví dụ, pipeline có P50 feedback tốt nhưng completeness thấp vẫn không đáng tin; một pipeline đáng tin nhưng mất nhiều ngày để cập nhật rule có thể khó duy trì.

## 1. Mục tiêu và phạm vi đánh giá

Đánh giá quy trình nhằm trả lời những câu hỏi thực tế:

1. Kết quả Quality Gate có phản ánh đúng commit và toàn bộ scope cần kiểm tra không?
2. Khi cùng một commit được phân tích lại, kết quả có ổn định và giải thích được không?
3. Developer nhận được feedback đủ sớm để sửa trong cùng vòng PR không?
4. Khi finding xuất hiện, nhóm có thể triage, gán owner, sửa và xác minh không?
5. Rule, Quality Profile, Gate và toolchain có được quản lý có version và có người sở hữu không?
6. Nhóm có thể nâng cấp analyzer hoặc thay đổi policy mà không tạo gián đoạn bất ngờ không?
7. Nợ kỹ thuật có được theo dõi và ngăn phát sinh thêm trên mã mới không?

### Chọn phạm vi

Trước khi đo, xác định:

- Repository, service và module nằm trong đánh giá.
- Ngôn ngữ, runtime và build system.
- Branch chính, nhánh release và loại pull request.
- Scanner, analyzer, Quality Profile và Quality Gate.
- Các check bắt buộc: build, test, coverage, static analysis, dependency scan và policy khác.
- Thời gian quan sát, ví dụ bốn đến tám tuần.
- Owner của pipeline và owner của từng module.
- Exclusions như generated code, vendor code hoặc archived module.

Với monorepo, nên đánh giá từng module quan trọng trước khi tổng hợp. Không giả định tất cả module có cùng build, test, owner hoặc mức rủi ro.

### Chốt đơn vị phân tích

Một metric có thể được đo ở cấp PR, CI run, finding, canonical finding, module hoặc repository. Hãy ghi đơn vị cho từng metric. Ví dụ, thời gian feedback được đo theo PR; tỷ lệ import đầy đủ đo theo analysis run; time to resolution đo theo canonical finding; độ phủ module đo theo danh sách module thuộc scope.

## 2. Mô hình đánh giá ba chiều

<table>
<thead>
<tr><th>Chiều</th><th>Câu hỏi cốt lõi</th><th>Bằng chứng chính</th><th>Rủi ro nếu yếu</th></tr>
</thead>
<tbody>
<tr><td><strong>Độ tin cậy</strong></td><td>Kết quả có đúng, đủ và truy nguyên được không?</td><td>Commit SHA, run metadata, raw report, import status, test/coverage, repeat runs</td><td>Gate pass giả, finding bị bỏ sót, dữ liệu không thể audit</td></tr>
<tr><td><strong>Tốc độ phản hồi</strong></td><td>Developer nhận feedback actionable nhanh đến đâu?</td><td>Queue time, analysis duration, PR-to-feedback P50/P90, notification latency</td><td>Feedback đến muộn, sửa lỗi tốn kém, PR bị kéo dài</td></tr>
<tr><td><strong>Khả năng duy trì</strong></td><td>Nhóm có quản trị và cải tiến quy trình qua thời gian không?</td><td>Version control, ownership, upgrade history, exception expiry, runbook, debt trend</td><td>Drift cấu hình, phụ thuộc cá nhân, chi phí vận hành tăng</td></tr>
</tbody>
</table>

Mỗi chiều cần có metric định lượng và bằng chứng định tính. Metric giúp nhận ra xu hướng; review log, cấu hình, finding mẫu và phỏng vấn owner giúp giải thích nguyên nhân.

## 3. Chiều thứ nhất: đánh giá độ tin cậy

Độ tin cậy không đồng nghĩa với việc scanner chạy thành công. Một run có thể exit code 0 nhưng phân tích thiếu module, bỏ qua report hoặc dùng baseline sai. Cần đánh giá toàn bộ đường đi từ source đến kết quả Quality Gate.

### 3.1. Tính đúng revision và provenance

Mỗi kết quả cần liên kết được với:

- Repository/project identity.
- Commit SHA và branch/ref.
- PR ID hoặc merge request ID nếu có.
- CI workflow/run/job ID.
- Analyzer, scanner, plugin và runtime version.
- Quality Profile, rule configuration và Gate version.
- Baseline/reference được sử dụng.
- Report artifact và digest nếu có.
- Timestamp và trạng thái import.

Nếu dashboard chỉ hiển thị tổng số finding mà không biết kết quả thuộc commit nào, nhóm không thể xác nhận finding đã được sửa trong PR hiện tại hay đang xem report cũ.

### 3.2. Tính đầy đủ của phân tích

Độ đầy đủ trả lời câu hỏi: tất cả thành phần bắt buộc có được kiểm tra không?

Kiểm tra:

- Tất cả module trong scope đã được build và phân tích chưa?
- Scanner có bỏ qua file do source root hoặc exclusion sai không?
- Test suite bắt buộc có thực sự chạy không?
- Coverage report có được tạo và nhập không?
- Dependency scanner có nhìn thấy dependency trực tiếp và bắc cầu không?
- Generated code, test code và production code có được phân loại đúng không?
- Report có bị partial import hoặc timeout không?

Có thể đo:

| Metric | Công thức gợi ý | Ý nghĩa |
|---|---|---|
| Module analysis completeness | Số module được phân tích thành công / số module bắt buộc | Phạm vi module đã được đánh giá |
| Required check completion | Số check bắt buộc có kết quả hợp lệ / tổng check bắt buộc | Mức đầy đủ của pipeline |
| Report import success rate | Số report nhập đầy đủ / số report được tạo | Độ tin cậy của đường đi report |
| Test execution completeness | Số test suite bắt buộc đã chạy / tổng suite bắt buộc | Mức thực thi test |
| Coverage report availability | Số run có coverage report hợp lệ / số run cần coverage | Khả năng tạo coverage evidence |

Mẫu số phải đến từ danh sách scope và check bắt buộc đã được phê duyệt. Không được tính completeness bằng số job thành công nếu job đó không bao phủ đầy đủ module.

### 3.3. Tính chính xác và độ tin cậy của finding

Đánh giá bằng cách review mẫu finding:

- Finding có tái hiện trong source không?
- Rule có áp dụng đúng ngữ cảnh không?
- Location và symbol có chính xác không?
- Severity có phù hợp với tác động không?
- Finding có phải duplicate từ scanner khác không?
- Finding bị đánh dấu false positive có bằng chứng không?
- Có known issue nào mà scanner bỏ sót không?

Với bộ mẫu đã được chuyên gia gán nhãn, có thể ước lượng precision:

\[
Precision = \frac{True\ Positives}{True\ Positives + False\ Positives}
\]

Recall cần một tập vấn đề đã biết hoặc bộ test có ground truth:

\[
Recall = \frac{True\ Positives}{True\ Positives + False\ Negatives}
\]

Không nên tuyên bố recall chính xác nếu không có danh sách vấn đề thật để đối chiếu. Có thể bắt đầu bằng review mẫu, regression fixtures hoặc benchmark nội bộ.

### 3.4. Tính ổn định và khả năng lặp lại

Chạy lại cùng một commit với cùng cấu hình để kiểm tra:

- Finding identity có ổn định không?
- Số file/module được phân tích có giống nhau không?
- Coverage và metric có dao động bất thường không?
- Kết quả có phụ thuộc cache, runner hoặc thứ tự job không?
- Có flaky test hoặc nondeterministic build không?

Một metric gợi ý:

\[
Run\ Stability = \frac{Số\ lần\ chạy\ có\ kết\ quả\ tương\ đương}{Tổng\ số\ lần\ chạy\ đối\ chứng}
\]

Định nghĩa “tương đương” cần cho phép các trường thay đổi hợp lý như timestamp hoặc thứ tự report, nhưng không bỏ qua thay đổi finding, scope hoặc trạng thái Gate.

### 3.5. Phân biệt Pass, Fail và Not Evaluated

Pipeline phải phân biệt:

- **Passed:** tất cả check bắt buộc chạy đầy đủ và điều kiện Gate đạt.
- **Failed:** check chạy đầy đủ và phát hiện vi phạm policy.
- **Error:** check hoặc hệ thống xử lý gặp lỗi kỹ thuật.
- **Not evaluated:** thiếu dữ liệu hoặc thiếu một check bắt buộc nên chưa thể kết luận.

Report thiếu không được chuyển thành zero finding. Scanner timeout không được xem như Gate pass. Nếu một module bắt buộc không được phân tích, kết quả tổng thể cần phản ánh trạng thái chưa đánh giá hoặc lỗi theo policy.

## 4. Chiều thứ hai: đánh giá tốc độ phản hồi

Tốc độ phản hồi đo thời gian từ thay đổi code đến khi developer nhận được kết quả có thể hành động. Scanner runtime chỉ là một phần của thời gian đó.

### 4.1. Định nghĩa time to feedback

Với mỗi PR:

\[
TTF = t_{first\ actionable\ feedback} - t_{PR\ update}
\]

Mốc kết thúc là lúc kết quả cần thiết hiển thị được cho developer, không chỉ là lúc scanner process hoàn tất. Nếu report được tạo nhưng upload/import thất bại, feedback chưa đến nơi.

Phân biệt các metric:

- Commit-to-feedback.
- PR-to-first-feedback.
- Time to complete all required checks.
- Scanner analysis duration.
- Report delivery/import latency.
- CI queue time.

Không so sánh các nhóm dùng mốc bắt đầu và kết thúc khác nhau.

### 4.2. Phân rã thời gian pipeline

\[
T_{feedback} = T_{queue} + T_{setup} + T_{build/test} + T_{analysis} + T_{report/import} + T_{notification}
\]

Đây là cách phân rã theo các stage tuần tự. Nếu job chạy song song, dùng critical path hoặc timestamp end-to-end thay vì cộng toàn bộ thời lượng job.

| Giai đoạn | Cần đo | Câu hỏi chẩn đoán |
|---|---|---|
| Queue | Thời gian chờ runner | Có thiếu runner hoặc concurrency không? |
| Setup | Checkout, restore cache, tool bootstrap | Có tải lại tool/dependency không cần thiết không? |
| Build/test | Compile và test prerequisite | Có build lại nhiều lần hoặc chạy suite không phù hợp ở mọi PR không? |
| Analysis | Scanner runtime | Có thể dùng incremental analysis hoặc tối ưu rule không? |
| Report/import | Upload, parse, map và lưu report | Có timeout, schema mismatch hoặc API bottleneck không? |
| Notification | PR annotation/status update | Kết quả có được hiển thị và thông báo kịp thời không? |

### 4.3. Dùng median và percentile

Theo dõi:

- P50/median: trải nghiệm điển hình.
- P75: mức chậm của một phần đáng kể PR.
- P90/P95: đuôi phân phối và các trường hợp chậm.
- Sample size: số PR trong cohort.

Không chỉ báo cáo average. Một số PR rất chậm có thể làm average tăng, trong khi median vẫn tốt; ngược lại median tốt có thể che một nhóm PR có P90 rất cao.

Ví dụ:

| Metric | Baseline | Mục tiêu minh họa |
|---|---:|---:|
| PR-to-feedback P50 | 9 phút | Dưới 7 phút |
| PR-to-feedback P90 | 34 phút | Dưới 18 phút |
| Required checks completion | 94% | Trên 99% |
| Report delivery P90 | 4 phút | Dưới 2 phút |

Không áp dụng mục tiêu này máy móc. Cần dùng baseline thực tế và giữ guardrail về độ đầy đủ, accuracy và scanner coverage.

### 4.4. Feedback nhanh nhưng vẫn đầy đủ

Có thể chia pipeline thành nhiều lớp:

- **Fast feedback:** format, lint, unit test chọn lọc và rule nhẹ có thể chạy nhanh.
- **PR quality checks:** static analysis, coverage, security checks và Quality Gate cần thiết.
- **Extended checks:** integration test, full dependency scan, architecture checks hoặc kiểm tra nặng hơn.
- **Scheduled analysis:** full scan hoặc các kiểm tra không cần chạy cho từng thay đổi nhỏ.

Việc phân lớp cần được policy phê duyệt. Không được bỏ một check bắt buộc mà không đánh dấu phạm vi hoặc rủi ro. Kết quả nhanh ban đầu nên cho biết check nào đã hoàn tất và check nào còn đang chạy.

## 5. Chiều thứ ba: đánh giá khả năng duy trì

Khả năng duy trì là năng lực tiếp tục vận hành, giải thích, cập nhật và cải thiện quy trình mà không phụ thuộc vào kiến thức ngầm hoặc thao tác thủ công.

### 5.1. Quản trị cấu hình

Kiểm tra:

- Analyzer, scanner, plugin và runtime có được pin version không?
- CI actions/plugins có tham chiếu bất biến khi cần không?
- Container image quan trọng có dùng digest không?
- Dependency có lockfile hoặc cơ chế verification phù hợp không?
- Quality Profile và Gate có version history không?
- Thay đổi rule, severity, parameter và exclusion có được review không?
- Có thể tái tạo cấu hình đã dùng cho một run lịch sử không?

Một cấu hình chỉ tồn tại trong giao diện quản trị mà không có snapshot/audit có thể khó tái tạo. Nên quản lý cấu hình dưới dạng code hoặc export snapshot theo khả năng nền tảng.

### 5.2. Ownership và quy trình xử lý finding

Mỗi phần quan trọng cần có owner:

- Platform/CI owner chịu trách nhiệm runner, workflow và report integration.
- Quality profile owner chịu trách nhiệm rule, severity và policy.
- Service/module owner chịu trách nhiệm finding trong phạm vi code.
- Security owner chịu trách nhiệm vulnerability policy và exception liên quan.
- Developer/reviewer xác minh remediation trong PR.

Theo dõi:

- Tỷ lệ finding đã có owner.
- Thời gian từ first seen đến triage/assignment.
- Số finding quá hạn.
- Tỷ lệ reopen.
- Tỷ lệ exception hết hạn chưa được review.
- Số module không có owner rõ ràng.

### 5.3. Nâng cấp và tương thích

Quy trình cần có cách:

1. Theo dõi release và security advisory.
2. Đánh giá tương thích với ngôn ngữ, runtime, build và report schema.
3. Chạy old/new analyzer trên cùng commit.
4. So sánh finding, metric, runtime và Quality Gate.
5. Review false positive, missing finding và rule mapping.
6. Rollout theo shadow/pilot/advisory/enforcement khi phù hợp.
7. Lưu quyết định và rollback reference.

Không giữ toolchain cũ vô thời hạn chỉ để tránh delta. Cũng không nâng version trực tiếp trên toàn bộ repository mà không kiểm tra tác động.

### 5.4. Quản lý exception và baseline

Exception cần có:

- Finding/rule và scope cụ thể.
- Lý do, risk owner và người phê duyệt.
- Ngày tạo, ngày hết hạn hoặc review date.
- Bằng chứng và điều kiện thu hồi.
- Audit trail khi thay đổi.

Baseline cần gắn với commit/reference và có lịch sử. Không reset baseline để biến finding mới thành legacy hoặc làm Gate xanh.

### 5.5. Nợ kỹ thuật và khả năng cải tiến

Theo dõi:

- Finding mới trên new code.
- Backlog legacy theo severity/category.
- Technical debt item có owner và acceptance criteria.
- Coverage trên mã mới và vùng rủi ro.
- Duplication/complexity tại hotspot.
- Finding tái xuất hiện sau remediation.
- Thời gian triage và time to resolution.

Không dùng số finding giảm đơn lẻ làm bằng chứng cải tiến. Số lượng có thể giảm vì rule bị tắt, scope bị thu hẹp hoặc report thiếu.

## 6. Thiết kế bộ metric cân bằng

Một bộ metric nên có leading indicators (dấu hiệu sớm), outcome indicators (kết quả) và guardrails (điều kiện bảo vệ chất lượng).

| Chiều | Metric | Vai trò |
|---|---|---|
| Reliability | Required check completion | Guardrail về độ đầy đủ |
| Reliability | Report import success rate | Guardrail về đường đi dữ liệu |
| Reliability | Analysis repeatability | Độ ổn định |
| Reliability | Finding precision sample | Chất lượng detector |
| Reliability | Reopen rate | Chất lượng remediation |
| Feedback speed | PR-to-feedback P50/P90 | Trải nghiệm end-to-end |
| Feedback speed | Queue time P90 | Bottleneck hạ tầng |
| Feedback speed | Analysis duration | Hiệu năng scanner |
| Feedback speed | Report delivery latency | Hiệu năng tích hợp |
| Maintainability | Configuration drift/change history | Quản trị cấu hình |
| Maintainability | Finding ownership rate | Khả năng xử lý |
| Maintainability | Exception overdue rate | Kiểm soát ngoại lệ |
| Maintainability | Tool upgrade lead time | Khả năng cập nhật |
| Maintainability | Legacy debt trend | Khả năng cải tiến dài hạn |

### Không gộp thành một điểm số duy nhất

Có thể dùng thang maturity cho từng chiều, nhưng nên giữ điểm riêng. Một điểm trung bình có thể che giấu reliability thấp nếu speed và maintainability cao.

Nếu tổ chức vẫn cần điểm tổng hợp, phải công bố trọng số, ngưỡng tối thiểu từng chiều và cách xử lý missing data. Không cho phép điểm cao ở speed bù trừ cho việc bỏ sót check bắt buộc.

## 7. Thang đánh giá maturity gợi ý

Thang dưới đây là công cụ tự đánh giá, không phải chuẩn chứng nhận.

| Mức | Reliability | Feedback speed | Maintainability |
|---|---|---|---|
| 0 — Chưa có | Không có kết quả hoặc không biết scope | Không có thời gian đo | Không có owner/cấu hình quản lý |
| 1 — Thủ công | Kết quả phụ thuộc máy cá nhân, thiếu provenance | Feedback không ổn định, thường sau merge | Rule/tool thay đổi thủ công, không có lịch sử |
| 2 — Tự động cơ bản | CI chạy được nhưng còn thiếu report hoặc module | Có feedback PR nhưng chưa đo stage/percentile | Có owner một phần, version và exception quản lý chưa đều |
| 3 — Có kiểm soát | Scope, commit, report và Gate truy nguyên được | Có P50/P90 và phân tích bottleneck | Cấu hình có version, upgrade/review và ownership rõ |
| 4 — Cải tiến liên tục | Repeatability, completeness và finding quality được theo dõi | Tối ưu critical path mà vẫn giữ guardrails | Có governance, expiry, audit, roadmap và feedback loop định kỳ |

Chấm điểm cần trích dẫn bằng chứng cho từng mức. Không nâng mức chỉ vì đã cài công cụ hoặc có dashboard.

## 8. Quy trình đánh giá thực tế theo từng bước

### Bước 1: Lập inventory

Tạo danh sách repository/module, owner, ngôn ngữ, build tool, scanner, profile, gate và check bắt buộc.

### Bước 2: Chọn observation window

Chọn khoảng thời gian đủ đại diện cho hoạt động bình thường, có PR nhỏ/lớn và các loại thay đổi khác nhau. Ghi các giai đoạn có incident, freeze hoặc nâng cấp toolchain.

### Bước 3: Thu thập raw evidence

Thu thập:

- CI run logs và status.
- Commit/PR metadata.
- Scanner raw reports.
- Report import status.
- Quality Gate result và điều kiện.
- Analyzer/profile/gate versions.
- Test/coverage reports.
- Finding lifecycle events.
- Exception và suppression records.
- Runner queue/runtime metrics.

### Bước 4: Xác minh chất lượng dữ liệu

Kiểm tra commit linkage, report completeness, duplicate records, missing events, timestamp/timezone, module scope và consistency giữa raw report với dashboard.

### Bước 5: Tính metric theo hợp đồng đã định nghĩa

Ghi start/end event, cohort, unit, exclusions, aggregation và sample size. Tách new code với legacy code; tách finding với debt item.

### Bước 6: Review mẫu

Chọn mẫu finding theo severity, category và module để đánh giá false positive, location, remediation guidance và dedup. Review các PR có feedback chậm và các finding có TTR dài.

### Bước 7: Chấm maturity theo từng chiều

Chấm reliability, feedback speed và maintainability riêng. Mỗi điểm cần có bằng chứng và giới hạn.

### Bước 8: Chọn cải tiến

Ưu tiên bottleneck có tác động rõ và có thể đo lại. Ví dụ: sửa report import, tăng runner capacity, đồng bộ profile hoặc gán owner tự động.

### Bước 9: Đo lại và review

So sánh cùng định nghĩa/cohort sau cải tiến. Kiểm tra guardrails để bảo đảm tốc độ tăng không làm giảm độ tin cậy.

## 9. Ví dụ thực hành: đánh giá pipeline của một dịch vụ thanh toán

Giả sử nhóm Payments có một Java service với ba module: API, worker đối soát và batch báo cáo. Pipeline chạy build, unit test, JaCoCo, static analysis và dependency scan.

### 9.1. Baseline thu thập

Quan sát bốn tuần, nhóm thu được dữ liệu minh họa:

| Chỉ số | Kết quả baseline |
|---|---:|
| PR đủ điều kiện | 120 |
| Required check completion | 96% |
| Report import success | 97% |
| Analysis repeatability | 98% |
| Finding precision sample | 91% |
| PR-to-feedback P50 | 8 phút |
| PR-to-feedback P90 | 29 phút |
| Queue time P90 | 11 phút |
| Finding ownership rate | 82% |
| High finding TTR P50 | 3 ngày |
| High finding TTR P90 | 16 ngày |
| Exception quá hạn | 9 |

Các số liệu trên chỉ là ví dụ để minh họa phương pháp đánh giá.

### 9.2. Phát hiện theo ba chiều

**Reliability**

- Một số module bị bỏ qua khi build profile không được kích hoạt.
- Report import thất bại ở một số run nhưng dashboard không hiển thị trạng thái partial rõ ràng.
- Finding precision tương đối tốt nhưng sample false positive tập trung ở generated source.

**Feedback speed**

- P50 ở mức chấp nhận được.
- P90 cao do runner queue vào giờ cao điểm.
- Report import thêm nhiều phút sau khi scanner hoàn tất.

**Maintainability**

- Chưa có owner cho một phần finding legacy.
- Exception hết hạn chưa được review.
- Analyzer version được nâng cấp thủ công ở từng repository.

### 9.3. Chấm maturity

| Chiều | Mức | Lý do |
|---|---:|---|
| Reliability | 2 | Tự động nhưng còn thiếu module/report completeness |
| Feedback speed | 2 | Có feedback PR, P90 và queue còn cao |
| Maintainability | 2 | Có cấu hình cơ bản nhưng exception và upgrade chưa có governance đầy đủ |

Điểm số này không phải xếp hạng chất lượng code. Nó cho biết quy trình đang cần cải thiện ở đâu.

### 9.4. Kế hoạch cải tiến

| Ưu tiên | Hành động | Kết quả mong đợi | Metric xác minh |
|---|---|---|---|
| 1 | Chặn trạng thái Gate khi required module/report thiếu | Không pass giả | Required check completion, import success |
| 2 | Sửa source roots/exclusions cho generated code | Giảm finding nhiễu | Precision sample, scope completeness |
| 3 | Tăng runner capacity hoặc tối ưu queue | Giảm feedback tail latency | Queue P90, PR feedback P90 |
| 4 | Cải thiện report import và PR annotation | Feedback đến sớm hơn | Report delivery P90 |
| 5 | Gán owner theo module/path | Finding được triage nhanh | Ownership rate, assignment delay |
| 6 | Tạo lịch exception review và expiry | Giảm exception tồn đọng | Overdue exception rate |
| 7 | Pin analyzer và rollout qua pilot | Upgrade có thể kiểm soát | Upgrade lead time, rollback events |

### 9.5. Guardrails sau cải tiến

Nhóm chỉ chấp nhận tối ưu speed nếu:

- Required checks vẫn chạy đầy đủ.
- Report import không suy giảm.
- Finding precision không giảm ngoài ngưỡng đã thống nhất.
- Không có module bị loại khỏi scope ngoài phê duyệt.
- Quality Gate vẫn đánh giá đúng baseline và new code.

## 10. Phân tích tình huống: nhanh nhưng không đáng tin

Một nhóm giảm pipeline từ 25 phút xuống 8 phút. Tuy nhiên, review cho thấy họ đã bỏ full dependency scan và không còn đợi report coverage import. Dashboard vẫn hiển thị trạng thái pass.

Đánh giá:

- Feedback speed có vẻ cải thiện.
- Reliability suy giảm vì check bắt buộc không còn chạy.
- Maintainability có thể suy giảm nếu thay đổi này không được version hóa và phê duyệt.

Kết luận: đây không phải cải tiến tổng thể. Cần khôi phục required checks hoặc định nghĩa lại rõ các lớp feedback, hiển thị trạng thái pending cho check dài và chỉ cho phép merge khi policy bắt buộc hoàn tất.

## 11. Phân tích tình huống: chính xác nhưng quá chậm

Một scanner security có precision cao nhưng mất 45 phút để hoàn tất trên mọi PR. Developer thường merge sau khi chỉ xem unit test, còn security report đến muộn.

Hướng xử lý:

- Phân tích stage để xác định thời gian ở build, scanner hay report import.
- Chạy fast checks cho rule nhẹ và incremental analysis nếu có hỗ trợ.
- Dùng cache an toàn, pin toolchain và tránh build trùng.
- Chạy full scan theo lịch hoặc trước release nếu policy cho phép, nhưng vẫn giữ các security checks bắt buộc trên PR.
- Hiển thị rõ trạng thái check đang chạy; không coi pending là pass.

Đánh giá lại cả TTF lẫn completeness. Mục tiêu là giảm thời gian chờ mà không làm mất phát hiện quan trọng.

## 12. Phân tích tình huống: quy trình chạy tốt nhưng khó duy trì

Pipeline có kết quả chính xác và nhanh, nhưng chỉ một kỹ sư biết cách cập nhật Quality Profile. Exception được ghi trong spreadsheet riêng, analyzer version khác nhau giữa repository và không có rollback.

Rủi ro:

- Cấu hình drift giữa các project.
- Thay đổi rule không được review.
- Người sở hữu rời nhóm khiến quy trình bị đình trệ.
- Exception hết hạn không được xử lý.
- Không thể tái tạo kết quả cũ.

Hướng cải thiện:

- Version hóa profile/gate hoặc lưu snapshot.
- Gán owner và reviewer cho cấu hình.
- Đưa exception vào hệ thống có audit/expiry.
- Pin analyzer/plugin và tạo lịch nâng cấp.
- Viết runbook cho triage, import failure và rollback.
- Kiểm tra cấu hình theo định kỳ.

## 13. Liên kết Quality Profile, Gate và new-code policy

Một quy trình có thể duy trì được cần cân bằng hai mục tiêu:

1. Ngăn vấn đề mới đi vào codebase.
2. Giảm dần backlog legacy có ưu tiên.

Quality Profile xác định rule được áp dụng; Quality Gate xác định điều kiện pass/fail; baseline xác định đâu là mã mới. Ba thành phần cần được quản lý cùng nhau.

### New-code gate

Ví dụ điều kiện:

- Không thêm finding security Critical/High thuộc rule bắt buộc.
- Coverage trên mã mới đạt ngưỡng được thống nhất.
- Duplication trên mã mới không vượt giới hạn.
- Required analysis và report import phải hoàn tất.

Ngưỡng cụ thể phải dựa trên loại dự án, tool definition và baseline đã xác minh. Không lấy một ngưỡng phổ biến trên mạng áp dụng cho mọi repository.

### Legacy backlog

Finding cũ cần được:

- Deduplicate và giữ source provenance.
- Phân loại theo risk/severity/category.
- Gắn owner và remediation plan.
- Đưa vào debt register nếu phản ánh chi phí dài hạn.
- Có exception có thời hạn nếu chưa thể xử lý.

Không reset baseline để làm sạch backlog. Cũng không yêu cầu mọi finding legacy phải được sửa trước khi cho phép bất kỳ PR mới nào nếu điều đó không phù hợp với chiến lược chuyển đổi đã được phê duyệt.

## 14. Quản trị thay đổi và vận hành dài hạn

Đánh giá maintainability cần xem xét vòng đời của cấu hình và công cụ.

### Thay analyzer hoặc profile

Trước khi thay đổi:

1. Ghi version cũ và mới.
2. Chọn cùng commit để chạy đối chứng.
3. So sánh finding new/absent/updated/merged/split.
4. Review mẫu finding và false positive.
5. So sánh metric, runtime và report schema.
6. Mô phỏng Quality Gate.
7. Rollout shadow/pilot/advisory nếu tác động rộng.
8. Lưu quyết định và rollback reference.

### Quản lý exception

Mỗi exception cần có lý do, scope, risk owner, approval, expiry/review date và bằng chứng. Dashboard nên hiển thị exception sắp hết hạn và exception quá hạn.

### Quản lý baseline

Baseline cần gắn commit/reference, có owner và lịch sử thay đổi. Chỉ cập nhật khi có lý do rõ, review và lưu snapshot. Không tự động cập nhật baseline sau khi Gate fail.

### Quản lý report và artifact

Lưu report đủ lâu để điều tra và audit theo chính sách. Gắn report với commit, run ID, analyzer/profile version và digest nếu cần. Phân quyền truy cập theo mức nhạy cảm của source/evidence.

## 15. Thiết kế scorecard có bằng chứng

Scorecard nên có các cột:

| Trường | Ý nghĩa |
|---|---|
| Dimension | Reliability, Feedback Speed hoặc Maintainability |
| Metric/criterion | Chỉ số hoặc điều kiện được đánh giá |
| Definition | Công thức, event, scope và đơn vị |
| Baseline | Giá trị trong observation window |
| Target | Mục tiêu có guardrail |
| Evidence | Report/log/config/issue reference |
| Confidence | High, Medium hoặc Low |
| Owner | Người chịu trách nhiệm |
| Gap | Khoảng trống đã xác định |
| Action | Hành động cải tiến |
| Review date | Ngày đánh giá lại |

### Confidence của kết luận

- **High:** có dữ liệu đầy đủ, đúng revision, provenance và lặp lại được.
- **Medium:** có bằng chứng sử dụng được nhưng còn giới hạn về scope hoặc mẫu.
- **Low:** dữ liệu thủ công, thiếu metadata hoặc chưa xác minh.

Confidence không thay thế severity. Một rủi ro nghiêm trọng vẫn cần xử lý ngay cả khi bằng chứng ban đầu chưa đầy đủ.

## 16. Những lỗi thường gặp khi đánh giá quy trình

1. Chỉ nhìn pipeline duration mà bỏ qua report delivery và queue.
2. Chỉ nhìn số finding mà không kiểm tra completeness.
3. Coi scanner exit code 0 là bằng chứng mọi module đã được phân tích.
4. Gộp false positive, accepted risk và fixed thành một nhóm resolved.
5. Chỉ báo cáo median mà không xem P90 và issue còn mở.
6. Tối ưu speed bằng cách bỏ required checks.
7. Dùng một điểm tổng hợp để che giấu reliability thấp.
8. So sánh các cohort có scope, severity mix hoặc metric definition khác nhau.
9. Không version hóa analyzer, profile, gate và exclusions.
10. Không có owner cho rule, exception, finding và module.
11. Reset baseline để làm dashboard xanh.
12. Đánh giá maintainability chỉ qua việc có tài liệu mà không kiểm tra tài liệu còn dùng được không.
13. Không lưu raw evidence và không thể tái tạo kết quả.
14. Dùng metric để xếp hạng cá nhân thay vì cải tiến hệ thống.

## 17. Checklist đánh giá ba chiều

### Reliability

- [ ] Kết quả gắn đúng repository, commit, branch và CI run.
- [ ] Analyzer, profile, gate và toolchain version được ghi nhận.
- [ ] Tất cả module và required checks được phân tích đầy đủ.
- [ ] Build/test/coverage/report được tạo và import hợp lệ.
- [ ] Có phân biệt Passed, Failed, Error và Not evaluated.
- [ ] Có kiểm tra finding mẫu, false positive và duplicate.
- [ ] Có thể chạy lại cùng commit và giải thích kết quả.
- [ ] Raw report và provenance có thể truy xuất.

### Feedback speed

- [ ] Start/end event của time to feedback được định nghĩa.
- [ ] Có PR-to-feedback P50/P90 và sample size.
- [ ] Queue, build, analysis, import và notification được phân rã.
- [ ] Kết quả nhanh và kết quả đang pending được phân biệt.
- [ ] Tối ưu không làm giảm required check completion.
- [ ] Có theo dõi PR hoặc finding có thời gian phản hồi vượt mục tiêu.

### Maintainability

- [ ] Toolchain và analyzer được pin/upgrade có kiểm soát.
- [ ] Quality Profile/Gate có version history và owner.
- [ ] Rule/exclusion/parameter changes được review.
- [ ] Exception có approval, scope và expiry.
- [ ] Baseline có reference và không bị reset tùy tiện.
- [ ] Finding/debt item có owner và remediation criteria.
- [ ] Có runbook cho failure, triage, upgrade và rollback.
- [ ] Có lịch review metric, profile và backlog.

## 18. Mẫu kế hoạch cải tiến 30-60-90 ngày

Kế hoạch nên được điều chỉnh theo mức maturity và năng lực nhóm. Ví dụ:

| Giai đoạn | Trọng tâm | Đầu ra |
|---|---|---|
| 0-30 ngày | Xác minh reliability và dữ liệu | Inventory, metric definitions, completeness checks, evidence register |
| 31-60 ngày | Giảm bottleneck feedback và chuẩn hóa ownership | Queue/import improvements, owner mapping, triage SLA, exception review |
| 61-90 ngày | Củng cố governance và cải tiến dài hạn | Analyzer upgrade process, profile versioning, new-code gate, debt roadmap |

Mỗi hành động cần owner, ngày hoàn thành, metric xác minh và guardrail. Nếu reliability chưa đạt mức tối thiểu, ưu tiên sửa tính đầy đủ và truy nguyên trước khi tối ưu tốc độ hoặc mở rộng enforcement.

## 19. Nguyên tắc thực hành

- Đánh giá reliability, feedback speed và maintainability thành ba chiều riêng.
- Bắt đầu bằng scope, revision và metric contract rõ ràng.
- Kiểm tra completeness, correctness, provenance và repeatability trước khi tin Quality Gate.
- Đo end-to-end feedback bằng timestamp actionable, không chỉ scanner runtime.
- Dùng median/P90, sample size và stage breakdown để tìm bottleneck.
- Theo dõi ownership, exception, baseline, upgrade và debt backlog để đánh giá khả năng duy trì.
- Không đánh đổi required checks hoặc độ chính xác chỉ để rút ngắn pipeline.
- Không dùng một điểm tổng hợp hoặc metric đơn lẻ làm kết luận chất lượng quy trình.
- Gắn mỗi kết luận với evidence, confidence, owner và hành động cụ thể.
- Đo lại sau cải tiến với cùng định nghĩa và guardrails.

Một quy trình continuous inspection trưởng thành không chỉ chạy được hoặc tạo nhiều finding. Nó phải tạo kết quả đáng tin cậy trên đúng source, phản hồi đủ nhanh để developer hành động và có governance đủ rõ để nhóm vận hành qua nhiều lần thay đổi. Đánh giá ba chiều cùng bằng chứng, metric và kế hoạch cải tiến giúp nhóm nhận diện đúng điểm nghẽn, bảo vệ chất lượng mã mới và giảm dần chi phí duy trì codebase.
