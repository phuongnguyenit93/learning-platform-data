# Tỷ lệ ca đạt và giới hạn khi diễn giải kết quả

> **Chương: Độ bao phủ và số liệu** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Tỷ lệ ca kiểm thử đạt thường được dùng để theo dõi regression, đánh giá build và hỗ trợ quyết định phát hành. Tuy nhiên, con số như “95% pass” chỉ có ý nghĩa khi biết rõ mẫu số gồm những gì, test nào đã thực thi, test nào bị chặn, cách xử lý retry và phạm vi rủi ro được kiểm tra. Tỷ lệ cao không tự chứng minh sản phẩm ít defect; tỷ lệ thấp cũng không luôn có nghĩa sản phẩm kém nếu phần lớn test chưa chạy do môi trường. Bài học này hướng dẫn tính và trình bày tỷ lệ pass đúng cách, phân biệt các trạng thái kết quả, diễn giải xu hướng và nhận diện giới hạn của metric để tránh kết luận sai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa pass rate và xác định đúng tử số, mẫu số.
2. Phân biệt pass rate, execution rate, completion rate, failure rate và flaky rate.
3. Xử lý riêng các trạng thái pass, fail, blocked, not run, skipped và inconclusive.
4. Giải thích ảnh hưởng của retry, rerun, test trùng lặp và parameterized cases đến metric.
5. Tính tỷ lệ theo test case, test execution, build, suite và nhóm rủi ro.
6. Đọc kết quả cùng với test scope, coverage, severity, environment và thời điểm.
7. Nhận diện các giới hạn như mẫu nhỏ, thiên lệch chọn mẫu, test yếu, oracle sai và rủi ro chưa được kiểm tra.
8. Trình bày metric trung thực, có ngữ cảnh và có thể truy vết.
9. Sử dụng tỷ lệ pass như một tín hiệu quản lý chất lượng, không biến nó thành bằng chứng duy nhất để phát hành.

## 2. Tỷ lệ ca đạt là gì?

**Pass rate** là tỷ lệ các ca kiểm thử được đánh giá đạt trong một tập hợp thực thi được xác định.

Cách tính phổ biến khi chỉ xét những ca đã có kết quả pass hoặc fail:

\[
\text{Pass Rate} =
\frac{\text{Passed}}{\text{Passed}+\text{Failed}}\times 100\%
\]

Mẫu số ở đây là số ca có kết quả kết luận được. Các ca `blocked`, `not run` hoặc `inconclusive` được báo riêng, không tự động tính là pass hoặc fail.

Ví dụ: trong 100 ca đã thực thi và có kết luận, 92 ca pass, 8 ca fail:

\[
\text{Pass Rate} = \frac{92}{92+8}\times 100\%=92\%
\]

Kết luận đúng là: “92% trong số 100 ca đã thực thi và có kết luận đạt.” Không nên diễn đạt thành “92% toàn bộ sản phẩm hoạt động đúng” hoặc “92% yêu cầu đã được đáp ứng”.

### 2.1. Vì sao phải công bố mẫu số?

Hai nhóm có thể báo cùng 90% pass nhưng mức độ hoàn tất rất khác:

- Nhóm A: 90 pass, 10 fail, 0 blocked, 0 not run.
- Nhóm B: 9 pass, 1 fail, 70 blocked, 20 not run.

Cả hai đều có pass rate 90% trên số ca có kết luận, nhưng nhóm B mới thực thi được 10% kế hoạch. Chỉ nhìn pass rate sẽ che khuất phần lớn phạm vi chưa được kiểm tra.

Vì vậy, khi báo cáo pass rate, luôn đi kèm số lượng pass, fail, blocked, not run và tổng phạm vi dự kiến.

## 3. Phân biệt các trạng thái kết quả

Trước khi tính metric, nhóm phải thống nhất cách phân loại kết quả.

| Trạng thái | Ý nghĩa | Cách xử lý trong báo cáo |
| --- | --- | --- |
| **Pass** | Actual result đáp ứng expected result trong phạm vi test | Tử số pass rate |
| **Fail** | Có sai lệch đã xác minh so với oracle/tiêu chí | Tử số failure rate; cần triage |
| **Blocked** | Không thể thực thi hoặc kết luận do tiền điều kiện/dependency không sẵn sàng | Báo riêng; không tính là pass |
| **Not run** | Chưa được thực thi trong run/scope hiện tại | Báo riêng; không tính là pass |
| **Skipped** | Bị chủ động bỏ qua theo rule/cấu hình | Nêu lý do và phạm vi; không gộp ngầm vào pass |
| **Inconclusive** | Đã thực thi nhưng evidence/oracle chưa đủ để kết luận | Báo riêng và chỉ rõ điều cần làm rõ |
| **Aborted** | Bị dừng giữa chừng, ví dụ run bị hủy hoặc runner mất kết nối | Báo riêng hoặc phân loại theo quy ước đã thống nhất |

Không nên thay đổi trạng thái để làm metric đẹp hơn. Ví dụ, test fail do sản phẩm có defect không được chuyển thành blocked chỉ vì lỗi khó sửa; test blocked do sandbox ngừng hoạt động cũng không nên tính là product failure.

### 3.1. Phân biệt test case và test execution

- **Test case:** thiết kế kiểm thử có mục tiêu, điều kiện, dữ liệu và expected result.
- **Test execution:** một lần thực thi test case trên một build/môi trường/dữ liệu cụ thể.

Một test case có thể được chạy nhiều lần:

- Lần đầu fail, lần hai pass sau khi retry.
- Chạy trên nhiều browser hoặc cấu hình.
- Chạy trên nhiều build.
- Chạy với nhiều bộ dữ liệu trong parameterized test.

Nếu đếm mọi execution như một test case độc lập, metric có thể bị lệch. Báo cáo phải nói rõ đang đếm số test case duy nhất hay số lần thực thi.

## 4. Các tỷ lệ thường dùng và công thức

Không có một tỷ lệ duy nhất trả lời mọi câu hỏi. Chọn metric theo câu hỏi cần quản lý.

### 4.1. Pass rate trên số ca có kết luận

\[
\text{Pass Rate} =
\frac{P}{P+F}\times 100\%
\]

Trong đó P là số ca pass và F là số ca fail. Metric này cho biết tỷ lệ đạt trong số ca đã thực thi và có kết luận pass/fail; nó không phản ánh phần chưa chạy.

### 4.2. Failure rate trên số ca có kết luận

\[
\text{Failure Rate} =
\frac{F}{P+F}\times 100\%
\]

Nếu chỉ có hai kết quả pass/fail và cùng mẫu số thì pass rate cộng failure rate bằng 100%. Failure rate là tín hiệu cần triage, không đồng nghĩa toàn bộ failure là defect sản phẩm. Có thể có test bug hoặc lỗi cấu hình, nhưng phải phân loại bằng evidence.

### 4.3. Execution rate

Một cách định nghĩa hữu ích:

\[
\text{Execution Rate} =
\frac{\text{Số test đã bắt đầu thực thi}}{\text{Tổng test được lập kế hoạch}}\times 100\%
\]

Metric này cho biết kế hoạch đã được đưa vào thực thi đến đâu. Nhóm cần định nghĩa rõ test bị skip trước khi bắt đầu có được xem là đã bắt đầu hay không.

### 4.4. Completion rate

Có thể định nghĩa completion là tỷ lệ test đã có kết quả kết luận được trên tổng số test dự kiến:

\[
\text{Completion Rate} =
\frac{P+F}{N_{\text{planned}}}\times 100\%
\]

Định nghĩa khác có thể được dùng theo quy trình tổ chức, ví dụ tính cả blocked như một trạng thái đã được xử lý. Nếu vậy phải nêu rõ. Không dùng cùng tên cho hai công thức khác nhau mà không giải thích.

### 4.5. Planned pass share

Đôi khi nhóm muốn biết số ca pass chiếm bao nhiêu trong toàn bộ kế hoạch:

\[
\text{Planned Pass Share} =
\frac{P}{N_{\text{planned}}}\times 100\%
\]

Đây không phải pass rate trên số ca đã kết luận. Nó giảm khi có nhiều test chưa chạy hoặc bị blocked. Cần đặt tên rõ để người đọc không nhầm.

### 4.6. Ví dụ tổng hợp

Kế hoạch có 120 test case:

| Trạng thái | Số lượng |
| --- | ---: |
| Pass | 90 |
| Fail | 10 |
| Blocked | 8 |
| Not run | 12 |
| **Tổng planned** | **120** |

Từ đó:

- Pass rate trên kết quả kết luận: \(90/(90+10)=90\%\).
- Failure rate trên kết quả kết luận: \(10/(90+10)=10\%\).
- Completion rate theo định nghĩa P+F: \(100/120\approx83.3\%\).
- Planned pass share: \(90/120=75\%\).
- Blocked share: \(8/120\approx6.7\%\).
- Not-run share: \(12/120=10\%\).

Một báo cáo tốt sẽ trình bày toàn bộ phân bố, không chỉ con số 90%.

## 5. Chọn đơn vị đếm và phạm vi đo

Metric chỉ có ý nghĩa khi phạm vi đo rõ ràng.

### 5.1. Theo test case duy nhất

Mỗi test case được tính một lần trong một scope, dù đã retry nhiều lần. Cần quy định kết quả cuối cùng được xác định thế nào:

- First-attempt result: kết quả lần chạy đầu.
- Final result: kết quả sau quy trình retry đã định.
- Latest result: kết quả lần chạy gần nhất.

Không trộn ba cách này trong cùng một dashboard.

### 5.2. Theo test execution

Mỗi lần chạy được tính là một execution. Hữu ích để theo dõi độ ổn định qua nhiều lần chạy, tác động của retry, flaky behavior và so sánh các môi trường hoặc browser.

Một test case chạy 10 lần không nên được hiểu như 10 test case độc lập khi báo cáo phạm vi yêu cầu.

### 5.3. Theo build, suite hoặc release

Ghi rõ:

- Build/commit hoặc release.
- Test suite và version.
- Environment.
- Browser/device nếu liên quan.
- Khoảng thời gian thực thi.
- Bộ test được chọn theo trigger nào.

Không so sánh hai build nếu suite, môi trường hoặc tiêu chí chọn test khác nhau mà không nêu điều chỉnh.

### 5.4. Test parameterized và data-driven

Một test function có thể chạy với nhiều bộ dữ liệu. Ví dụ một test kiểm tra phí giao hàng cho ba giá trị dưới, bằng và trên ngưỡng.

Nhóm cần chọn cách báo:

- Đếm một test definition.
- Đếm ba test instance/execution.
- Báo cả hai: một definition, ba data cases.

Với coverage theo rủi ro, ba trường hợp dữ liệu có thể tạo bằng chứng khác nhau và không nên bị gộp thành một con số khiến mất thông tin.

## 6. Retry, rerun và flaky test ảnh hưởng thế nào?

Retry có thể làm kết quả cuối trông tốt hơn mà không cải thiện độ ổn định của test hoặc sản phẩm.

### 6.1. First attempt và final outcome

Ví dụ:

- 100 test case được chạy lần đầu.
- 95 pass, 5 fail.
- Cả 5 test fail đều pass sau retry.

Nếu chỉ báo kết quả cuối, nhóm có thể nói 100/100 pass; nhưng lần chạy đầu chỉ đạt 95/100. Hai số đo trả lời hai câu hỏi khác nhau:

- First-attempt pass rate: độ ổn định/kết quả ngay lần đầu.
- Final pass rate after retry: kết quả cuối sau chính sách retry.

Phải báo rõ cả hai nếu retry có thể ảnh hưởng quyết định.

### 6.2. Flaky rate

Một cách định nghĩa theo test case:

\[
\text{Flaky Test Rate} =
\frac{\text{Số test có kết quả không nhất quán qua các lần chạy}}
{\text{Số test được lặp đủ điều kiện}}\times100\%
\]

Ví dụ: trong 40 test được chạy lặp theo cùng quy trình, 3 test có lúc pass lúc fail. Flaky test rate theo mẫu này là \(3/40=7.5\%\).

Đây là định nghĩa theo test case trong tập được lặp, không phải tỷ lệ mọi execution thất bại. Nhóm cần ghi số lần lặp, môi trường và tiêu chí xác định không nhất quán.

### 6.3. Vì sao retry không phải cách sửa gốc?

Retry có thể che race condition, shared state và cleanup lỗi, timeout vượt SLA, dependency không ổn định, test data va chạm, wait condition sai hoặc defect sản phẩm xuất hiện không thường xuyên.

Nếu dùng retry:

- Lưu kết quả lần đầu.
- Lưu tất cả lần retry.
- Ghi lý do retry và giới hạn số lần.
- Phân biệt retry của test runner với retry của ứng dụng.
- Không biến pass sau retry thành bằng chứng rằng lần fail trước không quan trọng.

### 6.4. Phân loại flaky

Flaky test là biểu hiện không ổn định; nguyên nhân có thể thuộc test, sản phẩm hoặc môi trường. Không mặc định mọi flaky đều là lỗi automation.

| Nguồn | Ví dụ |
| --- | --- |
| Test design | Assertion dựa vào timing hoặc thứ tự không được cam kết |
| Test data | Dữ liệu dùng chung, không cleanup |
| Test harness | Fixture race, selector không ổn định |
| Product | Race condition hoặc trạng thái bất đồng bộ |
| Environment | CPU/network/load biến động |
| External dependency | Sandbox rate limit hoặc provider gián đoạn |

## 7. Diễn giải pass rate theo rủi ro

Một tỷ lệ tổng hợp có thể che giấu một nhóm rủi ro quan trọng đang fail hoặc chưa chạy.

### 7.1. Không phải mọi test có trọng số như nhau

Ví dụ suite có:

- 80 test giao diện ít rủi ro.
- 15 test luồng đơn hàng.
- 5 test thanh toán và phân quyền có rủi ro cao.

Nếu 80 test UI pass và 20 test còn lại fail, pass rate tổng là 80%. Nhưng nếu 5 test thanh toán đều fail, mức rủi ro release nghiêm trọng hơn nhiều so với con số tổng thể gợi ý.

### 7.2. Phân tầng theo nhóm rủi ro

Báo riêng critical business flows, payment/financial correctness, authentication/authorization, data integrity and recovery, integration contracts, performance/security và UI/usability. Trong mỗi nhóm, trình bày planned, pass, fail, blocked và not run.

Không gộp nhóm critical vào tổng số lớn để làm giảm mức nổi bật của failure.

### 7.3. Risk-weighted pass score

Có thể xây dựng điểm tổng hợp có trọng số để hỗ trợ theo dõi:

\[
\text{Weighted Pass Score} =
\frac{\sum_i w_i \cdot p_i}{\sum_i w_i}\times100\%
\]

Trong đó \(w_i\) là trọng số rủi ro của test/claim; \(p_i=1\) nếu pass và \(p_i=0\) nếu fail theo định nghĩa đã chọn.

Với blocked/not run, không nên âm thầm gán bằng 0 hoặc 1. Có thể báo riêng phần trọng số đã được kiểm tra, tỷ lệ trọng số được thực thi/kết luận và phần trọng số còn chưa có bằng chứng. Trọng số phải có rationale và được thống nhất trước khi xem kết quả.

Weighted score không thay thế phân tích từng failure critical.

### 7.4. Không để điểm tổng che giấu failure nghiêm trọng

Một chính sách có thể quy định bất kỳ test critical nào fail đều chặn phát hành, dù weighted score cao. Đây là quyết định theo risk acceptance, không phải phép tính pass rate. Quy tắc gate phải được xác định trước và có owner.

## 8. Pass rate không phải coverage

Hai metric trả lời hai câu hỏi khác nhau:

- **Pass rate:** trong các test đã có kết luận, bao nhiêu test đạt?
- **Coverage:** những requirement, risk, code element, branch, state hoặc workflow nào đã được kiểm tra?

Ví dụ, 100 test cùng kiểm tra happy path có thể pass 100%, nhưng chưa bao phủ quyền truy cập, giá trị biên, timeout, retry, transaction rollback, concurrency hoặc dữ liệu không hợp lệ.

### 8.1. Coverage cao vẫn có thể có test yếu

Line/branch coverage có thể tăng dù assertion không kiểm tra kết quả quan trọng. Một dòng code được thực thi không đồng nghĩa hành vi được xác minh đúng.

### 8.2. Pass rate cao vẫn có thể bỏ sót requirement

Nếu một requirement không có test, nó không xuất hiện trong mẫu số pass rate. Vì vậy, phải kết hợp requirement/risk traceability, test design coverage, test execution status, defect severity và chất lượng oracle/assertion.

## 9. Ảnh hưởng của mẫu nhỏ và thiên lệch chọn mẫu

### 9.1. Mẫu nhỏ dễ biến động

90% của 10 test là 9 test pass; 90% của 1.000 test là 900 test pass. Tỷ lệ giống nhau nhưng mức độ ổn định của ước lượng và phạm vi bằng chứng khác nhau.

Không diễn giải tỷ lệ trên mẫu nhỏ như một ước lượng chắc chắn về chất lượng toàn hệ thống.

### 9.2. Test được chọn không đại diện

Nếu pipeline chỉ chạy test nhanh/happy path, test chậm và critical có thể bị loại, integration có thể không chạy, hoặc những khu vực thường fail có thể bị skip. Kết quả pass rate khi đó phản ánh tập test đã chọn, không phản ánh toàn bộ rủi ro sản phẩm.

### 9.3. Survivorship bias trong test suite

Nếu nhóm liên tục xóa hoặc quarantine test flaky mà không theo dõi rủi ro bị mất, suite còn lại có thể trông ổn định hơn nhưng coverage suy giảm.

Theo dõi test bị skip/quarantine và lý do, thời điểm bắt đầu, owner và hạn xử lý, requirement/risk không còn được kiểm tra, cùng điều kiện đưa test trở lại.

## 10. So sánh xu hướng theo thời gian

Trend giúp phát hiện thay đổi, nhưng chỉ có ý nghĩa nếu scope và cách tính nhất quán.

### 10.1. Điều kiện so sánh

Khi so sánh build A và B, kiểm tra cùng suite/version hoặc ghi nhận thay đổi, cùng định nghĩa trạng thái và mẫu số, môi trường tương đương, cùng chính sách retry, cùng cách đếm test case/execution và thay đổi test selection.

Nếu một build chạy 500 test và build sau chạy 300 test vì 200 test bị skip, pass rate có thể tăng mà không phản ánh chất lượng tốt hơn.

### 10.2. Phân tích theo thời gian

Theo dõi pass rate lần đầu, failure rate và phân loại nguyên nhân, completion/execution rate, blocked/not-run share, flaky rate, defect critical còn mở, risk coverage và thời gian thực thi.

Không chỉ nhìn một điểm dữ liệu. Xem xu hướng qua nhiều build và các thay đổi về scope.

### 10.3. Tránh Simpson's paradox

Tỷ lệ tổng có thể tăng dù từng nhóm đều giảm, hoặc ngược lại, khi tỷ trọng các nhóm thay đổi. Ví dụ build mới chạy nhiều test đơn giản hơn và ít test critical hơn; tổng pass rate tăng dù nhóm critical không cải thiện.

Hãy xem tỷ lệ tổng cùng với breakdown theo nhóm rủi ro, suite, môi trường và test level.

## 11. Ví dụ tính metric bằng Python

Ví dụ sau minh họa cách báo cáo nhiều trạng thái riêng biệt. Đây là phép tính trên dữ liệu đã tổng hợp, không phải công cụ thay thế test management system.

```python
results = {
    "passed": 90,
    "failed": 10,
    "blocked": 8,
    "not_run": 12,
}

planned = sum(results.values())
conclusive = results["passed"] + results["failed"]

pass_rate = (
    results["passed"] / conclusive * 100
    if conclusive else None
)
failure_rate = (
    results["failed"] / conclusive * 100
    if conclusive else None
)
completion_rate = (
    conclusive / planned * 100
    if planned else None
)
planned_pass_share = (
    results["passed"] / planned * 100
    if planned else None
)

print({
    "planned": planned,
    "conclusive": conclusive,
    "pass_rate": pass_rate,
    "failure_rate": failure_rate,
    "completion_rate": completion_rate,
    "planned_pass_share": planned_pass_share,
})
```

Kết quả tương ứng: planned 120, conclusive 100, pass rate 90%, failure rate 10%, completion rate khoảng 83,3% và planned pass share 75%.

Khi dữ liệu bằng 0, không chia cho 0 hoặc hiển thị 0% như thể đã có test. Hãy ghi N/A hoặc “chưa có dữ liệu” cùng số lượng thực thi bằng 0.

## 12. Trình bày dashboard và báo cáo có trách nhiệm

Một dashboard hữu ích nên hiển thị:

| Nhóm thông tin | Chỉ số |
| --- | --- |
| Phạm vi | Planned, selected, unique test cases, executions |
| Kết quả | Pass, fail, blocked, not run, skipped, inconclusive |
| Tỷ lệ | First-attempt pass, final pass, completion, failure |
| Độ ổn định | Flaky tests/rate, rerun count |
| Rủi ro | Critical failures, open high-severity defects, untested risks |
| Coverage | Requirement/risk coverage, branch/line coverage nếu phù hợp |
| Vận hành | Duration, environment health, dependency failures |

### 12.1. Ví dụ câu báo cáo tốt

> Trong build 2.8.1 trên QA-2, suite checkout dự kiến 120 test case. Có 90 pass, 10 fail, 8 blocked và 12 not run. Pass rate trên 100 ca có kết luận là 90%; completion rate theo P+F trên kế hoạch là 83,3%. Hai test thuộc nhóm thanh toán critical đang fail; 8 test bị blocked do sandbox. Kết quả chưa đủ để kết luận toàn bộ luồng thanh toán đạt. Các failure và blocked cases đang được triage theo owner riêng.

### 12.2. Ví dụ câu báo cáo gây hiểu lầm

> Build đạt 90%, chất lượng tốt và sẵn sàng phát hành.

Câu này không nêu mẫu số, trạng thái chưa chạy, phạm vi test, severity, open defects hoặc tiêu chí release. Pass rate đơn lẻ không đủ để đưa ra kết luận đó.

## 13. Dùng pass rate trong quyết định phát hành

Pass rate có thể là một tín hiệu trong release readiness, nhưng quyết định cần xét thêm:

- Test critical đã chạy và pass chưa?
- Có defect severity cao còn mở không?
- Các rủi ro chưa được kiểm tra là gì?
- Blocked/not run có ảnh hưởng phạm vi release không?
- Môi trường test có đủ đại diện không?
- Có thay đổi lớn nào chưa được regression?
- Có workaround, rollback hoặc monitoring được phê duyệt không?
- Tiêu chí release và risk acceptance do ai phê duyệt?

Một release gate có thể yêu cầu không có critical test fail, không có defect vượt ngưỡng severity được phép, các test bắt buộc đã hoàn tất, blocked/not run được đánh giá và chấp nhận rõ ràng, rủi ro còn lại có owner và phương án kiểm soát. Ngưỡng cụ thể phải do tổ chức/project xác định. Không tự đặt một tỷ lệ pass chung cho mọi sản phẩm.

## 14. Giới hạn và nguy cơ diễn giải sai

| Cách diễn giải sai | Vì sao sai | Cách diễn giải đúng |
| --- | --- | --- |
| 100% pass nghĩa là không còn defect | Chỉ các test trong scope đã pass | Nêu scope, coverage và rủi ro chưa kiểm tra |
| 90% pass nghĩa là 90% requirement đúng | Test không tương đương requirement; có thể trùng lặp | Dùng traceability và risk coverage |
| Blocked được tính là pass vì không fail | Chưa có bằng chứng đạt | Báo blocked riêng |
| Retry pass thì bỏ qua lần fail đầu | Che flaky hoặc defect gián đoạn | Báo first-attempt và final outcome |
| Nhiều test hơn luôn tốt hơn | Có thể là test trùng hoặc yếu | Đánh giá detection power và risk relevance |
| Branch coverage cao nghĩa là test tốt | Có thể thiếu assertion/oracle | Review expected result và mutation/detection |
| Pass rate tăng nghĩa là build tốt hơn | Scope/mẫu số/môi trường có thể đổi | So sánh cùng định nghĩa và breakdown |
| Tất cả fail đều là product defect | Có test bug, setup hoặc environment issue | Triage từng failure bằng evidence |
| Mọi test flaky đều là lỗi automation | Có thể là race/defect sản phẩm | Phân loại nguồn flaky |
| Một tỷ lệ tổng đủ quyết định release | Che giấu failure critical và rủi ro chưa test | Kết hợp gate, severity, coverage và risk acceptance |

## 15. Sai lầm thường gặp khi tính và báo cáo

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Không ghi mẫu số | Không thể diễn giải tỷ lệ | Ghi P/F và tổng planned |
| Gộp blocked/not run vào pass | Thổi phồng kết quả | Báo từng trạng thái riêng |
| Trộn test case với execution | Đếm lặp không nhất quán | Nêu đơn vị đo |
| Chỉ báo final pass sau retry | Che failure lần đầu | Báo first-attempt và retry outcomes |
| Thay đổi suite mà không ghi nhận | So sánh trend sai | Version hóa test selection |
| Gộp nhóm critical với test ít rủi ro | Che failure quan trọng | Breakdown theo risk category |
| Xóa flaky tests khỏi metric | Tạo survivorship bias | Theo dõi quarantine và risk coverage |
| Dùng tỷ lệ pass làm release gate duy nhất | Quyết định thiếu căn cứ | Kết hợp severity, coverage, open risks và criteria |
| Làm tròn quá sớm | Sai lệch tổng hợp | Tính từ số lượng gốc, chỉ làm tròn khi hiển thị |
| Hiển thị 0% khi chưa chạy test | Gây hiểu nhầm là tất cả fail | Hiển thị N/A và count = 0 |

## 16. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Tính pass rate và completion rate

Một suite có 200 test planned: 150 pass, 20 fail, 10 blocked, 20 not run.

**Câu hỏi:** Tính pass rate trên ca có kết luận, completion rate theo P+F và planned pass share.

**Đáp án gợi ý:**

- Conclusive = 150 + 20 = 170.
- Pass rate = 150/170 ≈ 88,2%.
- Completion = 170/200 = 85%.
- Planned pass share = 150/200 = 75%.
- Báo riêng 10 blocked và 20 not run.

### Bài tập 2 — Retry làm thay đổi kết luận

100 test chạy lần đầu: 94 pass, 6 fail. Sau retry, 5 test fail chuyển sang pass, 1 vẫn fail.

**Câu hỏi:** Nên báo tỷ lệ nào?

**Đáp án gợi ý:** First-attempt pass rate = 94%; final pass rate sau retry = 99% nếu quy ước lấy kết quả cuối; còn 1 test fail. Cần nêu 5 test chỉ pass sau retry và điều tra flaky/defect, không chỉ báo 99%.

### Bài tập 3 — Nhóm critical

Suite có 500 test, pass rate tổng 98%. Trong 10 test payment critical, 2 test fail.

**Câu hỏi:** Có thể kết luận payment đã đạt không?

**Đáp án gợi ý:** Không. Cần báo riêng nhóm payment: 8/10 pass, 2/10 fail; đánh giá impact và release gate. Tỷ lệ tổng bị chi phối bởi các test khác và che giấu failure critical.

### Bài tập 4 — Blocked do môi trường

40 test integration bị blocked vì database test không sẵn sàng; 60 test unit pass.

**Câu hỏi:** Nếu pass rate trên kết quả có kết luận là 100%, báo cáo cần nói gì?

**Đáp án gợi ý:** 60/60 test có kết luận pass = 100%, nhưng chỉ 60/100 planned có kết luận; completion 60%, 40 blocked. Không thể kết luận integration đã được xác minh.

### Bài tập 5 — Đếm parameterized tests

Một test definition chạy 12 data rows, 10 pass và 2 fail.

**Câu hỏi:** Nên báo 1 test hay 12 test?

**Đáp án gợi ý:** Báo cả hai: 1 definition, 12 data instances/executions; pass rate theo instance là 10/12 ≈ 83,3%. Nếu đếm definition đơn lẻ sẽ mất thông tin về dữ liệu biên bị fail.

### Bài tập 6 — Flaky rate

Trong 30 test được chạy lặp theo cùng quy trình, 3 test có kết quả lúc pass lúc fail.

**Câu hỏi:** Flaky test rate theo test case là bao nhiêu? Cần ghi thêm gì?

**Đáp án gợi ý:** 3/30 = 10%. Ghi số lần lặp mỗi test, build, môi trường, seed, thứ tự và mọi lần fail; điều tra test harness, shared state, product race và dependency.

### Bài tập 7 — Coverage và pass rate

100 test đều pass nhưng chỉ trace được 20% requirement critical.

**Câu hỏi:** Kết luận chất lượng thế nào?

**Đáp án gợi ý:** Pass rate trên scope thực thi là 100%, nhưng coverage theo requirement/risk critical còn thấp. Cần xác định 80% requirement chưa có test/evidence và ưu tiên bổ sung; không nói sản phẩm đã được kiểm thử đầy đủ.

### Bài tập 8 — So sánh hai build

Build A có 100 test, 90 pass. Build B có 60 test, 58 pass vì 40 test chậm bị bỏ khỏi pipeline.

**Câu hỏi:** Có thể nói B tốt hơn vì pass rate tăng từ 90% lên 96,7% không?

**Đáp án gợi ý:** Không thể kết luận như vậy nếu chưa xem scope. B có tỷ lệ trên tập nhỏ hơn nhưng 40 test bị bỏ khỏi phép so sánh. Báo thay đổi test selection, completion và risk coverage; so sánh trên tập test chung hoặc phân tầng theo nhóm.

## 17. Checklist trước khi công bố pass rate

### Phạm vi và định nghĩa

- [ ] Ghi build, suite, môi trường và khoảng thời gian.
- [ ] Nêu đơn vị đếm: test case, data instance hay execution.
- [ ] Công bố công thức và mẫu số.
- [ ] Phân biệt first-attempt, final và latest result.

### Phân bố trạng thái

- [ ] Có số lượng pass và fail.
- [ ] Có số lượng blocked, not run, skipped và inconclusive.
- [ ] Tổng trạng thái khớp tổng planned/selected theo định nghĩa.
- [ ] Không tính trạng thái chưa có kết luận như pass.

### Rủi ro và coverage

- [ ] Breakdown theo nhóm rủi ro quan trọng.
- [ ] Nêu critical failures và open defects.
- [ ] Nêu requirement/risk chưa có evidence.
- [ ] Không dùng line/branch coverage thay cho risk coverage.

### Độ tin cậy và diễn giải

- [ ] Retry và flaky behavior được báo riêng.
- [ ] Suite/environment thay đổi được ghi nhận.
- [ ] Mẫu nhỏ và giới hạn được nêu.
- [ ] Không suy ra chất lượng toàn sản phẩm từ một tỷ lệ.
- [ ] Release decision dựa trên criteria và risk acceptance có owner.

---

## Ghi nhớ

Pass rate chỉ có ý nghĩa khi mẫu số, đơn vị đếm, phạm vi và cách xử lý retry được công bố rõ. Hãy phân biệt pass/fail với blocked/not run/inconclusive; báo cả execution hoặc completion rate để không che phần chưa có bằng chứng. Phân tầng theo rủi ro, xem first-attempt cùng final outcome, theo dõi flaky tests và kiểm tra tính tương đương của suite khi so sánh build. Pass rate không phải coverage, không đo trực tiếp chất lượng oracle và không chứng minh sản phẩm không còn defect. **Dùng tỷ lệ pass như một tín hiệu trong bức tranh chất lượng gồm coverage, severity, open risks, độ ổn định và tiêu chí phát hành; luôn nêu rõ điều con số cho biết và điều nó không thể chứng minh.**
