# Tránh đánh giá chất lượng chỉ bằng số test hoặc tỷ lệ pass

Một test suite có 5.000 test và tỷ lệ pass 99,8% chưa chắc bảo vệ sản phẩm tốt hơn suite có 800 test và tỷ lệ pass 97%. Suite lớn có thể chứa nhiều test trùng lặp, assertion yếu hoặc test không còn chạy. Tỷ lệ pass có thể tăng vì nhóm xóa test đang fail, chuyển chúng sang quarantine, tăng tolerance hoặc chỉ tính các lần retry đã pass. Ngược lại, tỷ lệ pass giảm có thể là tín hiệu tốt nếu suite vừa bổ sung kiểm tra cho các rủi ro trước đây chưa được phát hiện.

Đánh giá chất lượng kiểm thử cần kết hợp nhiều chiều: mức độ bao phủ rủi ro, khả năng phát hiện lỗi, độ tin cậy của kết quả, tốc độ phản hồi, chi phí bảo trì và chất lượng sản phẩm sau phát hành. Mỗi chỉ số phải có định nghĩa, mẫu số, phạm vi, nguồn dữ liệu và quyết định vận hành tương ứng. Mục tiêu là dùng metric để tìm điểm cần cải thiện, không biến metric thành mục tiêu khiến nhóm tối ưu con số và làm giảm giá trị của kiểm thử.

## 1. Vì sao số test và pass rate dễ gây hiểu nhầm?

Số lượng test chỉ cho biết có bao nhiêu test case hoặc invocation theo cách đếm đã chọn. Nó không cho biết các test đang bảo vệ rủi ro nào, assertion có đủ mạnh không, test có chạy trên artifact đúng không hoặc lỗi quan trọng có bị bỏ lọt không.

Pass rate cũng chỉ phản ánh kết quả trong phạm vi test đã chọn và thực sự chạy. Nếu suite bỏ qua test khó, không tính test quarantined, hoặc chỉ báo kết quả cuối sau retry thì tỷ lệ pass có thể tăng mà rủi ro không giảm.

| Chỉ số đơn lẻ | Có thể bị hiểu sai vì | Câu hỏi cần bổ sung |
|---|---|---|
| Tổng số test | Test trùng lặp, test quá nhỏ hoặc test không còn giá trị vẫn được tính. | Test bảo vệ requirement/risk nào? Có bao nhiêu test thực sự được chạy? |
| Pass rate | Không phản ánh test bị bỏ qua, flaky, retry hoặc scope được chọn. | Mẫu số gồm những invocation nào? First attempt hay final result? |
| Code coverage | Code được thực thi nhưng có thể không có assertion hữu ích. | Test có phát hiện được thay đổi sai trong logic đó không? |
| Số defect tìm thấy | Có thể tăng do sản phẩm tệ hơn hoặc do khả năng phát hiện tốt hơn. | Defect thuộc cohort nào, severity nào và được tìm ở giai đoạn nào? |
| Thời gian suite | Có thể giảm vì bỏ integration test hoặc rút ngắn kiểm tra không cần thiết. | Thời gian phản hồi giảm mà risk coverage và effectiveness có giữ được không? |
| Số lần retry pass | Có thể che first-attempt failure và flaky behavior. | Bao nhiêu invocation fail lần đầu rồi pass sau retry? |

Một chỉ số có thể hữu ích trong ngữ cảnh phù hợp, nhưng không đủ để kết luận chất lượng khi đứng một mình.

## 2. Dùng scorecard nhiều chiều

Một scorecard vận hành nên bao gồm ít nhất sáu chiều:

1. **Risk coverage:** các rủi ro và requirement quan trọng có được kiểm tra không?
2. **Defect detection effectiveness:** test có phát hiện được lỗi và ngăn lỗi lọt tới người dùng không?
3. **Execution reliability:** kết quả có ổn định, đầy đủ và có thể tin cậy không?
4. **Feedback efficiency:** nhóm nhận được kết quả có thể hành động nhanh đến mức nào?
5. **Maintainability:** suite có dễ hiểu, dễ sửa và ít nợ flaky/quarantine không?
6. **Release outcome:** chất lượng thực tế sau phát hành có cải thiện không?

Không cần biến mọi chiều thành một điểm tổng hợp duy nhất. Một dashboard tốt cho thấy các chỉ số cạnh nhau, giải thích quan hệ và cho phép drill down theo suite, service, layer, severity, environment và release cohort.

## 3. Định nghĩa metric trước khi đưa lên dashboard

Mỗi metric cần một hợp đồng đo lường. Nếu hai nhóm dùng cùng tên nhưng tính khác nhau, việc so sánh sẽ dẫn tới quyết định sai.

Một định nghĩa metric nên ghi:

- **Tên và câu hỏi:** chỉ số trả lời câu hỏi vận hành nào?
- **Đơn vị:** count, percentage, duration, score hoặc rate.
- **Numerator:** tử số gồm những bản ghi nào?
- **Denominator:** mẫu số gồm những bản ghi nào và vì sao?
- **Cohort/scope:** suite, service, layer, branch, environment hoặc release nào?
- **Time window:** theo run, ngày, tuần, sprint hay release cohort?
- **Inclusion/exclusion:** xử lý skip, not-run, retry, infra failure và quarantine ra sao?
- **Source of truth:** test report, CI, defect tracker, deployment metadata hay production telemetry?
- **Owner:** ai chịu trách nhiệm chất lượng dữ liệu và hành động tiếp theo?
- **Decision rule:** khi chỉ số thay đổi thì cần điều tra hoặc hành động gì?
- **Caveat:** giới hạn nào có thể làm metric bị hiểu sai?

Ví dụ, “pass rate 98%” không đủ rõ. Một định nghĩa hữu ích hơn là: “First-attempt pass rate của blocking API regression suite trong các invocation có attempt đầu hoàn tất, không gồm skipped/not-run; infra failures được báo cáo riêng; tính theo từng release candidate”.

### 3.1. Không trộn các đơn vị đếm

Phân biệt:

- **Test case:** kịch bản logic trong test inventory.
- **Invocation:** một lần gọi test case với input/parameter cụ thể trong một run.
- **Attempt:** một lần thực thi invocation.
- **Run:** một lần chạy suite hoặc pipeline.
- **Defect:** một vấn đề sản phẩm được quản lý trong defect tracker.

Một test case parameterized có thể tạo nhiều invocation; một invocation có thể có nhiều attempt. Không cộng attempt vào số invocation hoặc lấy số dòng report làm số test case.

### 3.2. Ghi version của định nghĩa metric

Nếu thay đổi cách tính flaky rate, risk weight hoặc pass rate, ghi metric definition version và thời điểm hiệu lực. Nếu không, dashboard lịch sử có thể so sánh các số được tính theo công thức khác nhau như thể chúng tương đương.

## 4. Đo mức bao phủ rủi ro thay vì chỉ đếm test

Coverage hữu ích nhất khi liên kết với requirement, business rule, threat, failure mode hoặc risk register. Một test chỉ có giá trị bao phủ nếu nó thực sự kiểm tra outcome tương ứng, không phải chỉ tồn tại hoặc chạy qua một đoạn code.

### 4.1. Requirement/risk coverage

Một cách tính cơ bản:

\[
Risk\ coverage = \frac{\text{Số rủi ro trọng yếu có test phù hợp}}{\text{Tổng số rủi ro trọng yếu đã xác định}} \times 100\%
\]

Ví dụ, nhóm xác định 40 rủi ro trọng yếu và có test phù hợp cho 34 rủi ro thì risk coverage là 85%. Cần lưu danh sách 6 rủi ro chưa được kiểm tra và quyết định chấp nhận, giảm thiểu hoặc bổ sung test.

Không nên coi mọi risk được liên kết với một test là đã được bao phủ hoàn toàn. Review cần xác nhận test có precondition, assertion và môi trường phù hợp với risk.

### 4.2. Risk-weighted coverage

Rủi ro có mức ảnh hưởng khác nhau. Có thể gán trọng số đã được thống nhất cho từng risk:

\[
Weighted\ coverage = \frac{\sum w_i \cdot covered_i}{\sum w_i} \times 100\%
\]

Trong đó `w_i` là trọng số rủi ro và `covered_i` bằng 1 nếu có test phù hợp đã được xác minh, bằng 0 nếu chưa có. Có thể dùng thang trọng số 1–5 hoặc phân loại Critical/High/Medium/Low, nhưng phải công bố quy tắc.

Ví dụ: rủi ro mất tiền có trọng số 5, lỗi hiển thị phụ có trọng số 1. Thiếu test cho rủi ro mất tiền cần được ưu tiên hơn thiếu test cho một chi tiết hiển thị nhỏ dù tổng số test có thể ít hơn.

### 4.3. Code coverage là tín hiệu bổ sung

Line/branch coverage giúp phát hiện code chưa được thực thi, nhưng không đo độ mạnh của assertion. Một test có thể chạy qua nhánh tính phí nhưng chỉ assert kết quả không null. Coverage cao không chứng minh kết quả tính phí đúng.

Dùng coverage để tìm vùng code chưa có test, sau đó kiểm tra behavior, assertion và risk mapping. Không đặt mục tiêu coverage phần trăm mà không xem xét chất lượng test.

### 4.4. Coverage cần gắn với test selection thực tế

Phân biệt test đã được thiết kế, test đã được chọn vào manifest và test đã thực sự hoàn tất. Nếu test tồn tại nhưng bị filter, skip hoặc worker không nhận, không tính nó như một bằng chứng execution cho release.

## 5. Đo khả năng phát hiện lỗi

Số test pass không cho biết test có phát hiện được lỗi hay không. Cần bổ sung metric về defect detection và độ nhạy của test.

### 5.1. Mutation score

Mutation testing tạo các thay đổi nhỏ có chủ đích trong code, ví dụ đổi `>=` thành `>`, bỏ một điều kiện hoặc thay một giá trị trả về. Test “kill” mutant nếu phát hiện thay đổi đó qua failure.

\[
Mutation\ score = \frac{\text{Mutant bị test phát hiện}}{\text{Tổng mutant không tương đương được đánh giá}} \times 100\%
\]

Mutant tương đương là thay đổi không làm thay đổi behavior quan sát được; mutant không chạy được hoặc bị loại cần được phân loại riêng theo công cụ. Không đưa mutant equivalent vào mẫu số như thể test bỏ sót lỗi.

Mutation score thấp có thể chỉ ra assertion yếu hoặc input chưa chạm tới logic quan trọng. Mutation score cao cũng không bảo đảm mọi defect thực tế đều được phát hiện; mutation operators chỉ đại diện một tập thay đổi.

### 5.2. Defect escape rate

Defect escape đo lỗi được phát hiện sau khi thay đổi đã qua các gate kiểm thử trước phát hành. Cần xác định cohort và phạm vi attribution.

Một công thức thường dùng cho một release cohort:

\[
Escape\ rate = \frac{D_{post}}{D_{pre} + D_{post}} \times 100\%
\]

Trong đó:

- `D_pre`: defect được xác nhận trong các giai đoạn trước release thuộc cohort.
- `D_post`: defect liên quan được phát hiện sau release trong cửa sổ theo dõi đã định nghĩa.

Phải thống nhất cách tính defect duplicate, severity, incident không liên quan tới thay đổi và defect chưa được xác nhận. Không so sánh release có cửa sổ quan sát 2 ngày với release có cửa sổ 30 ngày mà không điều chỉnh.

### 5.3. Defect Removal Efficiency (DRE)

Có thể nhìn cùng dữ liệu dưới dạng hiệu quả loại bỏ defect trước release:

\[
DRE = \frac{D_{pre}}{D_{pre} + D_{post}} \times 100\%
\]

DRE và escape rate trong định nghĩa trên là hai cách nhìn bổ sung, có tổng bằng 100% nếu cùng cohort và cách phân loại. DRE cao không nên được tối ưu bằng cách trì hoãn ghi nhận defect trước release hoặc giảm chất lượng production monitoring.

### 5.4. Severity-weighted escape

Một lỗi Critical không tương đương một lỗi Low. Có thể báo cáo riêng theo severity hoặc dùng trọng số:

\[
Weighted\ escapes = \sum severity\_weight(defect_j)
\]

Không nên chỉ dùng tổng weighted score để che mất một incident Critical. Luôn hiển thị count theo severity cạnh tổng trọng số.

### 5.5. Defect detection lead time

Đo thời gian từ lúc defect được đưa vào hệ thống qua change/build tới lúc test hoặc monitoring phát hiện. Metric này giúp tìm defect bị phát hiện muộn trong pipeline. Cần thống nhất timestamp bắt đầu, thời điểm phát hiện, cách xử lý defect được phát hiện bởi nhiều gate và các trường hợp chưa biết chính xác thời điểm xuất hiện.

## 6. Đo độ tin cậy của kết quả thực thi

Một suite chỉ hữu ích nếu kết quả có thể tin cậy. Tỷ lệ pass cao nhưng phụ thuộc retry, test bị bỏ qua hoặc hạ tầng không ổn định không phải tín hiệu tốt.

### 6.1. First-attempt pass rate

\[
First\ attempt\ pass\ rate = \frac{\text{Invocation pass ở attempt đầu}}{\text{Invocation có terminal result được ghi nhận ở attempt đầu}} \times 100\%
\]

Trong định nghĩa này, attempt đầu có terminal result như `PASSED`, `FAILED`, `ERROR`, `TIMEOUT` hoặc `INFRA_ERROR` được tính vào mẫu số; `NOT_RUN`, missing result và cancellation trước khi có kết quả được theo dõi riêng. Báo cáo infra error và timeout thành nhóm riêng để người đọc phân biệt lỗi test với lỗi hạ tầng. Nếu tổ chức chọn loại infra failure khỏi mẫu số, cần công bố đó là metric definition khác và không so sánh trực tiếp với tỷ lệ có tính infra.

### 6.2. Flaky invocation rate

Một định nghĩa có thể dùng:

\[
Flaky\ rate = \frac{\text{Invocation có kết quả khác nhau giữa các attempt}}{\text{Invocation có từ 2 attempt trở lên}} \times 100\%
\]

Ghi rõ có tính infra retry hay chỉ tính kết quả test logic. Nếu worker bị mất rồi lần chạy sau pass, đó là infra retry; không nhất thiết chứng minh test logic flaky.

### 6.3. Retry recovery rate

\[
Retry\ recovery = \frac{\text{Invocation fail lần đầu rồi pass sau retry}}{\text{Invocation được retry sau failure}} \times 100\%
\]

Chỉ số này mô tả mức độ kết quả thay đổi sau retry. Nó không nên được gọi là “test quality pass rate”. Một tỷ lệ recovery cao có thể cho thấy flaky test, hạ tầng không ổn định hoặc retry policy quá rộng.

### 6.4. Quarantine burden

Theo dõi số test đang quarantine, tuổi quarantine, entry quá hạn, entry thiếu owner/issue và số invocation quarantine không có kết quả. Không chỉ báo cáo số test normal đang pass mà bỏ mất phần test bị cách ly.

### 6.5. Missing-result rate

\[
Missing\ result\ rate = \frac{\text{Planned invocation không có kết quả hợp lệ}}{\text{Tổng planned invocation}} \times 100\%
\]

Missing result có thể do worker mất, test không được lập lịch, reporter lỗi hoặc artifact thất lạc. Đây là khoảng trống bằng chứng, không phải pass hay skip mặc định.

## 7. Đo tốc độ phản hồi và chi phí kiểm thử

Suite nhanh giúp developer nhận feedback sớm, nhưng tối ưu tốc độ bằng cách bỏ test có thể làm giảm khả năng phát hiện lỗi. Cần đo tốc độ cùng risk coverage và effectiveness.

### 7.1. Time to actionable feedback

Đo thời gian từ commit/PR được đưa vào pipeline tới lúc có kết quả đủ để người phát triển hành động. Không chỉ đo thời gian test process; thời gian queue, provision environment, collect artifact và aggregate report cũng ảnh hưởng trải nghiệm.

Nên báo cáo p50 và p95. Trung bình có thể che những run bị queue lâu hoặc integration test kéo dài bất thường.

### 7.2. Test execution duration

Đo thời gian chạy theo suite, layer và test case. Theo dõi cả wall-clock duration và tổng compute time nếu CI chạy song song. Một suite có wall-clock ngắn nhưng dùng nhiều worker có thể tiêu tốn compute lớn.

### 7.3. Triage và diagnosis time

Đo thời gian từ failure tới khi có phân loại đáng tin cậy: product regression, test defect, infra failure, flaky hoặc artifact mismatch. Metric này phản ánh chất lượng report, log/trace và cách tổ chức test.

### 7.4. Cost per useful signal

Có thể theo dõi chi phí CI theo suite hoặc release, rồi đối chiếu với số failure/defect hữu ích được phát hiện. Không nên tạo một tỷ lệ “cost per defect” duy nhất để xếp hạng team vì defect rarity và risk profile khác nhau. Dùng để tìm suite tốn kém bất thường hoặc test chạy lâu mà ít bổ sung coverage.

## 8. Đo khả năng bảo trì test suite

Test suite là tài sản cần được duy trì. Các chỉ số sau giúp nhận diện nợ kiểm thử:

| Metric | Cách đọc | Hành động gợi ý |
|---|---|---|
| Test không có owner | Không rõ ai xử lý khi test hỏng. | Gán owner theo domain/team. |
| Quarantine age | Test bị cách ly quá lâu. | Review issue, nguyên nhân và exit criteria. |
| Disabled/skip inventory | Test không tham gia execution. | Xác nhận lý do, expiry và phạm vi gate. |
| Flaky hotspots | Một số test fail/pass không ổn định nhiều lần. | Điều tra fixture, synchronization, dependency. |
| Test duration outliers | Test chiếm phần lớn runtime. | Profile setup, I/O, wait và data cleanup. |
| Duplicate/overlapping tests | Nhiều test xác nhận cùng contract mà ít bổ sung. | Review test intent và risk mapping. |
| Obsolete test mapping | Test không còn liên kết requirement hoặc feature. | Cập nhật, thay thế hoặc retire có audit. |
| Maintenance change rate | Tần suất PR chỉ để sửa test/harness. | Tìm helper, fixture hoặc framework instability. |

Không nên tối ưu bằng cách xóa test chậm hoặc flaky ngay lập tức. Trước hết xác định test có bảo vệ rủi ro quan trọng hay không và liệu có thể làm nó ổn định/nhanh hơn.

## 9. Dashboard scorecard mẫu

Một dashboard release có thể trình bày các metric theo nhóm như sau. Số liệu dưới đây chỉ minh họa cách diễn giải, không phải ngưỡng chuẩn cho mọi dự án.

| Chiều | Metric | Ví dụ | Diễn giải |
|---|---|---:|---|
| Risk coverage | Critical risk coverage | 96% | Còn rủi ro Critical chưa có test phù hợp cần review. |
| Effectiveness | Mutation score trên module thay đổi | 78% | Cần xem mutant sống sót ở logic quan trọng nào. |
| Effectiveness | Post-release escaped defects | 2 High, 0 Critical | Điều tra theo release cohort và root cause. |
| Reliability | First-attempt pass rate | 92,9% | Không gộp pass sau retry vào con số này. |
| Reliability | Flaky invocation rate | 3,1% | Xem test hotspot và infra retry riêng. |
| Reliability | Planned invocation thiếu kết quả | 1,0% | Có khoảng trống evidence cần xử lý. |
| Efficiency | Feedback p95 | 18 phút | Kiểm tra queue time và suite chậm. |
| Maintainability | Quarantine quá hạn | 4 test | Cần owner review và kế hoạch gỡ. |
| Maintainability | Test không có owner | 7 test | Gán ownership để xử lý failure. |

Không cộng các số trên thành một “quality score” nếu không có mô hình trọng số, lý do và cách xử lý trade-off rõ ràng. Một Critical risk chưa được bao phủ không nên bị che bởi nhiều metric khác đang tốt.

### 9.1. Ví dụ đọc pass rate có retry

Giả sử một run có 1.000 planned invocation:

| Kết quả | Số invocation |
|---|---:|
| Không có kết quả hợp lệ | 10 |
| Attempt đầu pass | 920 |
| Attempt đầu fail assertion | 40 |
| Attempt đầu infra error | 20 |
| Attempt đầu timeout | 10 |
| Tổng có terminal result ở attempt đầu | 990 |

Trong 70 invocation được retry, kết quả retry là:

| Kết quả retry/final resolution | Số invocation |
|---|---:|
| Fail lần đầu, pass sau retry | 18 |
| Vẫn fail sau retry | 42 |
| Infra inconclusive sau retry | 10 |
| Tổng | 70 |

First-attempt pass rate là `920 / 990 = 92,9%`. Sau retry, có 938 invocation pass, 42 vẫn fail và 10 infra inconclusive. Tỷ lệ pass cuối trên các invocation có kết luận test là `938 / 980 = 95,7%`; nếu tính cả 10 infra inconclusive như kết quả không pass thì tỷ lệ trên toàn bộ 990 invocation là `94,7%`. Report cần nêu rõ mẫu số và không gộp hai cách tính. Cả hai cách nhìn đều phải giữ riêng 18 invocation chỉ pass sau retry, 42 failure còn lại và 10 infra inconclusive.

10 planned invocation không có kết quả phải được theo dõi riêng. Không đưa chúng vào mẫu số pass rate mà không giải thích, và không mặc định chúng là pass.

### 9.2. Drill down thay vì chỉ nhìn tổng

Khi metric thay đổi, phân tách theo:

- Test layer: unit, component, integration, API, UI, end-to-end.
- Service/module và owner.
- Criticality/risk class.
- Branch/PR/release cohort.
- Environment và deployment revision.
- Framework, worker pool và concurrency.
- First attempt, retry và final resolution.

Tổng toàn module có thể che một service có flaky rate cao hoặc một suite quan trọng bị bỏ chạy. Luôn có đường đi từ KPI tổng tới test/run/defect cụ thể.

## 10. Chọn metric theo mục tiêu vận hành

Không cần đo mọi thứ ngay từ đầu. Chọn metric theo câu hỏi cần trả lời và hành động mà nhóm có thể thực hiện.

| Câu hỏi | Metric nên xem | Hành động khi xấu đi |
|---|---|---|
| Rủi ro Critical có test bảo vệ không? | Critical/risk-weighted coverage | Bổ sung test hoặc ghi nhận risk acceptance có owner. |
| Test có phát hiện logic sai không? | Mutation score, defect detection, escaped defects | Review assertion, boundary và test selection. |
| Kết quả có đáng tin không? | First-attempt pass, flaky rate, missing result, infra failure | Điều tra test/infra, giữ attempt history. |
| Developer chờ feedback quá lâu ở đâu? | Queue time, feedback p50/p95, suite duration | Tối ưu provisioning, sharding hoặc test hotspot. |
| Nợ flaky đang tích tụ không? | Quarantine inventory/age, retry recovery | Gán owner, expiry và xử lý root cause. |
| Suite có thể bảo trì không? | Owner coverage, obsolete mapping, maintenance burden | Refactor fixture/helper và retire test có kiểm soát. |
| Chất lượng release có cải thiện không? | Escaped defects theo severity/cohort | Phân tích root cause và điều chỉnh risk coverage. |

Một metric chỉ nên được đưa lên dashboard chính khi có owner và hành động tương ứng. Metric không dẫn tới quyết định nào có thể để ở báo cáo phân tích định kỳ.

## 11. Tránh metric gaming và Goodhart's law

Khi metric trở thành mục tiêu thưởng/phạt, nhóm có thể tối ưu con số thay vì cải thiện chất lượng. Đây là rủi ro thường gặp khi đánh giá test team bằng pass rate, test count hoặc coverage percentage.

| Cách làm lệch metric | Con số có thể đẹp lên | Tác hại | Countermetric/guardrail |
|---|---|---|---|
| Xóa test đang fail | Pass rate tăng | Mất risk coverage. | Theo dõi test inventory change và risk mapping. |
| Chuyển test sang skip/quarantine | Blocking pass rate tăng | Test không còn chặn gate. | Báo quarantine count, age, owner và health gate. |
| Tăng retry rồi chỉ báo final pass | Final pass rate tăng | Che flaky/infra failure. | First-attempt pass và retry recovery riêng. |
| Nới tolerance/expected | Pass rate tăng | Chấp nhận kết quả sai. | Review assertion diff, contract reference và mutation/negative control. |
| Tạo nhiều test trùng lặp | Test count tăng | Không tăng coverage thực. | Risk coverage, duplicate/overlap review. |
| Bỏ integration test để suite nhanh | Duration giảm | Rủi ro liên service không được kiểm tra. | Risk coverage và escaped defects. |
| Tách một test thành nhiều invocation giả | Count tăng | Làm sai trend và denominator. | Phân biệt case, invocation và attempt. |
| Trì hoãn ghi defect | Pre-release defect giảm | Escape rate có thể bị bóp méo. | Đối chiếu incident/production telemetry và audit trail. |

### 11.1. Không dùng một metric làm KPI cá nhân đơn lẻ

Pass rate hoặc số defect tìm được phụ thuộc vào độ khó của module, risk profile, dữ liệu và thay đổi sản phẩm. Dùng metric để phát hiện xu hướng và hỗ trợ nhóm, không xếp hạng cá nhân theo số test pass/fail.

### 11.2. Theo dõi thay đổi phạm vi

Khi test selection, suite composition hoặc requirement thay đổi, ghi lại thay đổi đó cạnh biểu đồ. Một pass rate tăng sau khi loại 30% test không thể so sánh trực tiếp với kỳ trước.

### 11.3. Review các thay đổi có thể làm metric đẹp bất thường

Alert hoặc review thủ công khi có thay đổi lớn về test count, skip/quarantine, assertion tolerance, retry policy, suite selection hoặc severity classification. Không giả định thay đổi đó sai; yêu cầu rationale và evidence.

## 12. So sánh theo cohort và tránh kết luận sai

Metric test phụ thuộc loại sản phẩm, suite, release size, môi trường và mức độ thay đổi. So sánh hai nhóm khác profile có thể dẫn tới kết luận sai.

Ví dụ không nên so sánh trực tiếp:

- Unit suite chạy vài giây với UI end-to-end suite chạy qua browser grid.
- Release nhỏ không đổi schema với release có database migration lớn.
- Service có ít external dependency với service phụ thuộc nhiều hệ thống bên ngoài.
- Một release được quan sát 7 ngày với release khác mới phát hành 1 ngày.

Nên so sánh theo cohort tương đồng: cùng layer, service/domain, risk class, loại thay đổi và cửa sổ quan sát. Nếu cần benchmark toàn tổ chức, chuẩn hóa định nghĩa và nêu rõ khác biệt profile.

### 12.1. Dùng median và percentile cho duration

Duration thường có phân phối lệch. Median cho biết trải nghiệm điển hình; p95 cho thấy phần đuôi chậm ảnh hưởng tới một nhóm run. Trung bình có thể bị kéo bởi vài job bất thường.

### 12.2. Xử lý dữ liệu ít

Một service chỉ có hai release trong kỳ có thể có escape rate 50% chỉ vì một defect. Hiển thị count cùng rate và ghi cảnh báo sample nhỏ. Không kết luận xu hướng chỉ từ một cohort nhỏ.

### 12.3. Cohort cần đủ thời gian trưởng thành

Defect escape cần cửa sổ quan sát sau phát hành. Release mới chưa đủ tuổi phải được đánh dấu `PROVISIONAL` hoặc `OBSERVATION_PENDING`; không so sánh nó như cohort đã hoàn tất.

## 13. Đặt ngưỡng và mục tiêu có căn cứ

Không có một tỷ lệ pass, coverage hoặc mutation score lý tưởng áp dụng cho mọi hệ thống. Ngưỡng nên dựa trên baseline, risk appetite, SLO, lịch sử sự cố và chi phí phát hiện muộn.

Quy trình đặt ngưỡng:

1. Thu baseline qua đủ chu kỳ release/run đại diện.
2. Phân đoạn theo suite/layer/risk để hiểu biến thiên tự nhiên.
3. Xác định mức rủi ro chấp nhận được và hậu quả nếu vượt ngưỡng.
4. Đặt alert threshold và action threshold riêng nếu cần.
5. Chỉ định owner và hành động cụ thể khi vượt ngưỡng.
6. Review định kỳ sau thay đổi kiến trúc, suite hoặc policy.

Ví dụ, team có thể đặt mục tiêu giảm p95 feedback từ 25 xuống 18 phút trong khi giữ nguyên critical risk coverage và không tăng escaped defects. Đây là mục tiêu cân bằng. Chỉ đặt “giảm thời gian suite 30%” có thể khuyến khích bỏ test có giá trị.

### 13.1. Phân biệt SLI, SLO và alert

- **SLI:** cách đo thực tế, ví dụ p95 feedback time hoặc missing-result rate.
- **SLO:** mục tiêu đã thống nhất cho SLI trong cửa sổ thời gian.
- **Alert:** tín hiệu yêu cầu hành động khi SLI vượt ngưỡng hoặc có sự kiện nghiêm trọng.

Không biến mọi metric thành SLO. Một số metric phù hợp để quan sát xu hướng hoặc làm trigger cho review.

### 13.2. Dùng guardrail cho mục tiêu tối ưu

Nếu mục tiêu là giảm runtime, guardrail có thể là critical risk coverage không giảm, escaped defects không tăng và first-attempt reliability không xấu đi. Nếu mục tiêu là tăng pass rate, guardrail gồm test inventory, skip/quarantine và assertion changes.

## 14. Nhịp vận hành và review metric

Metric có ích khi được review đúng nhịp và gắn với quyết định.

| Nhịp | Nội dung review | Đầu ra |
|---|---|---|
| Mỗi CI run | Failure, infra, missing result, first-attempt/retry, artifact mismatch | Quyết định gate và owner xử lý failure. |
| Hàng ngày | Flaky hotspot, queue/runtime outlier, quarantine mới/quá hạn | Triage và ưu tiên sửa. |
| Hàng tuần | Risk coverage, test maintenance, feedback p50/p95, defect trends | Kế hoạch cải thiện suite/hạ tầng. |
| Mỗi release | Escape theo severity, regression effectiveness, cohort completeness | Release quality review và risk acceptance. |
| Hàng quý | Metric definitions, SLO, ownership, data quality và metric gaming | Điều chỉnh scorecard và governance. |

### 14.1. Một review tốt phải dẫn tới hành động

Với mỗi metric bất thường, ghi:

- Quan sát: chỉ số nào thay đổi và trong cohort nào?
- Phạm vi: test/service/release nào đóng góp phần lớn?
- Nguyên nhân giả thuyết: test, sản phẩm, hạ tầng, selection hay dữ liệu?
- Bằng chứng: run/attempt/defect/trace nào hỗ trợ giả thuyết?
- Hành động: ai làm gì và khi nào review lại?

Không tạo ticket chỉ để “cải thiện metric” nếu chưa biết vấn đề cụ thể. Ticket nên mô tả nguyên nhân hoặc rủi ro cần giảm.

## 15. Dữ liệu và pipeline tạo metric

Để scorecard đáng tin, cần thu dữ liệu từ các nguồn khác nhau nhưng giữ khóa liên kết.

Nguồn thường gặp:

- Test runner report: case ID, invocation, attempt, status và duration.
- CI orchestrator: run ID, queue time, worker, retry, cancellation.
- Artifact/deployment metadata: commit, build ID, image digest, environment.
- Defect tracker: defect ID, severity, discovery phase, affected release.
- Requirement/risk register: risk ID, weight, owner và test mapping.
- Mutation tool: mutant ID, status, affected code và test set.
- Production telemetry: incident, error rate, support issue và release attribution.
- Test inventory: owner, lifecycle, quarantine, disabled và contract reference.

### 15.1. Khóa liên kết tối thiểu

Nên có các khóa như `test_case_id`, `run_id`, `invocation_id`, `attempt_id`, `source_revision`, `artifact_digest`, `deployment_id`, `release_id` và `defect_id` khi phù hợp. Khóa logic cần ổn định qua rename/move; khóa thực thi phải duy nhất cho mỗi run/attempt.

### 15.2. Idempotency và dữ liệu trùng

Reporter có thể gửi lại event khi mất acknowledgement. Dùng event ID/attempt ID ổn định để aggregator deduplicate; nếu không, retry delivery có thể làm tăng số attempt và làm sai pass rate.

### 15.3. Xử lý missing và late-arriving data

Defect tracker hoặc production incident có thể cập nhật sau khi release report đã tạo. Dashboard cần thể hiện cohort đang provisional và có thể được cập nhật khi dữ liệu trưởng thành. Giữ audit trail của metric snapshot và thời điểm tính.

### 15.4. Bảo vệ dữ liệu

Metric dashboard nên dùng ID kỹ thuật và dữ liệu tổng hợp. Không đưa secret, token, payload nhạy cảm hoặc thông tin cá nhân vào label. Giới hạn quyền truy cập log/trace và chỉ lưu field cần thiết cho phân tích.

## 16. Ví dụ phân tích một thay đổi metric

Giả sử sau một refactor, dashboard cho thấy pass rate tăng từ 94% lên 99%, runtime giảm 20% và số test giảm 15%.

Không kết luận ngay suite đã tốt hơn. Review cần kiểm tra:

1. Test count giảm do loại duplicate hay do xóa test đang fail?
2. Critical risk coverage có giữ nguyên không?
3. Test nào chuyển sang skip/quarantine và có owner/expiry không?
4. First-attempt pass rate tăng hay chỉ final pass sau retry tăng?
5. Mutation score/negative controls có giữ được độ nhạy không?
6. Runtime giảm do tối ưu fixture/provisioning hay do bỏ integration/end-to-end checks?
7. Có artifact/deployment mismatch hoặc test selection thay đổi không?
8. Release cohort đã có đủ thời gian quan sát escaped defects chưa?

Nếu runtime giảm do bỏ test trùng lặp, risk coverage giữ nguyên, mutation score không suy giảm và escaped defects ổn định qua các cohort đủ trưởng thành, đây có thể là cải thiện thật. Nếu test Critical bị skip và retry pass được tính chung, dashboard xanh hơn nhưng evidence yếu đi.

## 17. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Đánh giá team theo tổng số test | Khuyến khích tạo test trùng hoặc vụn. | Đo risk coverage và test effectiveness. |
| Dùng pass rate làm thước đo duy nhất | Che skip, retry, missing result và scope change. | Tách first attempt, final, quarantine và infra. |
| Dùng line coverage thay cho test quality | Code được chạy nhưng assertion có thể yếu. | Bổ sung mutation và contract review. |
| Gộp mọi defect thành một count | Không phản ánh severity và release impact. | Phân loại theo severity/cohort/root cause. |
| So sánh suite khác bản chất | Kết luận sai do profile khác nhau. | Cohort tương đồng và chuẩn hóa định nghĩa. |
| Chỉ xem average duration | Che p95 và tail latency. | Hiển thị median, p95 và queue time. |
| Tính retry như test mới | Làm sai denominator và test count. | Tách case, invocation và attempt. |
| Coi not-run là pass/skip | Mất khoảng trống bằng chứng. | Báo missing-result riêng. |
| Tạo một điểm quality tổng hợp không giải thích | Che trade-off và risk Critical. | Scorecard nhiều chiều, không che metric gốc. |
| Đặt target không có owner/action | Metric thành báo cáo hình thức. | Gắn mỗi ngưỡng với quyết định và owner. |

## 18. Checklist thiết kế operational test metrics

### Định nghĩa

- [ ] Metric trả lời một câu hỏi vận hành cụ thể.
- [ ] Có numerator, denominator, unit và time window.
- [ ] Phân biệt test case, invocation, attempt và run.
- [ ] Có inclusion/exclusion cho skip, not-run, retry, infra và quarantine.
- [ ] Có source of truth, owner và version định nghĩa.

### Cân bằng chất lượng

- [ ] Có risk/requirement coverage.
- [ ] Có effectiveness signal như mutation hoặc defect escape.
- [ ] Có first-attempt reliability và flaky rate.
- [ ] Có missing-result và quarantine burden.
- [ ] Có feedback latency và maintenance burden.
- [ ] Có release outcome theo severity/cohort.

### Chống gaming

- [ ] Không dùng pass rate hoặc test count làm KPI duy nhất.
- [ ] Theo dõi xóa/skip/quarantine và thay đổi test selection.
- [ ] Giữ attempt history khi retry.
- [ ] Review thay đổi tolerance, expected và assertion.
- [ ] Metric có guardrail và action owner.
- [ ] Không so sánh cohort khác bản chất mà thiếu giải thích.

### Dữ liệu và vận hành

- [ ] Report có stable test ID và run/invocation/attempt ID.
- [ ] Artifact/deployment/release được liên kết khi cần.
- [ ] Duplicate delivery được deduplicate.
- [ ] Late/missing data được thể hiện rõ.
- [ ] Dashboard hỗ trợ drill down tới run/test/defect.
- [ ] Metric được review theo nhịp và quyết định đã định.

## 19. Duy trì scorecard trong CI/CD

Tạo scorecard từ dữ liệu test runner, CI orchestrator, test inventory, defect tracker, risk register và production telemetry. Chuẩn hóa schema và metric definitions; mỗi run cần ghi source revision, artifact identity, suite selection và attempt history. Dashboard nên tách blocking suite, quarantine lane, infra result và missing evidence.

Trong CI, dùng metric tức thời để quyết định gate như test failure, missing result, artifact mismatch hoặc critical risk test chưa chạy. Dùng metric theo cohort như escape rate, DRE và mutation trend cho review định kỳ; không cố tính kết luận release quality từ một run đơn lẻ.

Khi thay đổi pipeline hoặc test suite, ghi lại thay đổi composition, selection, retry policy và metric definition. Theo dõi guardrail để chắc chắn tối ưu runtime không làm giảm risk coverage hoặc tăng escaped defects. Khi số liệu bất thường, mở drill-down tới invocation, attempt, defect và evidence thay vì yêu cầu nhóm làm đẹp dashboard.

Chất lượng kiểm thử không nằm ở việc có bao nhiêu test hoặc pipeline xanh bao nhiêu phần trăm. Nó nằm ở việc nhóm đã kiểm tra đúng rủi ro, phát hiện được hành vi sai, nhận kết quả đáng tin và phản hồi đủ nhanh để giảm rủi ro trước khi phát hành. Một scorecard đa chiều với định nghĩa minh bạch giúp biến dữ liệu CI/CD thành quyết định vận hành có thể kiểm chứng.
