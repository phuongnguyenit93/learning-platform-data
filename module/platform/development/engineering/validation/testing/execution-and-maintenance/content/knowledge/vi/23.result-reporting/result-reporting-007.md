# Đối chiếu số test dự kiến với số test thực sự đã chạy

Một test suite có thể báo “PASS” dù một phần test dự kiến chưa được discovery, bị skip hoặc không được chạy do runner dừng giữa chừng. Ngược lại, số test trong report có thể lớn hơn kế hoạch vì retry, chạy trùng giữa các shard hoặc parameterized test tạo nhiều invocation. Chỉ nhìn tổng số passed/failed không đủ để biết suite đã kiểm tra đầy đủ hay chưa.

**Đối chiếu số test dự kiến với số test thực sự đã chạy** là quá trình so sánh phạm vi test đã được chọn trước khi thực thi với test được framework discovery, test thực sự bắt đầu, kết quả cuối và số attempt phát sinh. Mục tiêu là phát hiện test bị thiếu, chạy ngoài kế hoạch, skip không mong đợi, trùng lặp, retry bất thường và report không đầy đủ.

Bài học này hướng dẫn cách xác định đúng mẫu số expected, phân biệt test case với invocation và attempt, chuẩn hóa trạng thái từ các framework, đối chiếu theo shard/matrix, xử lý dynamic/parameterized test, và đưa reconciliation vào CI gate. Kết quả đối chiếu cần cho biết rõ test nào được dự kiến, test nào đã chạy, test nào chưa chạy và lý do.

Sau bài học, người học có thể:

- Xác định expected test set từ inventory, filter, tag, suite và matrix.
- Phân biệt test definition, test invocation, unique test execution và retry attempt.
- Phân biệt discovered, started, passed, failed, aborted, skipped, canceled và unreported.
- Tính execution coverage, discovery coverage, pass rate và retry amplification với mẫu số rõ ràng.
- Đối chiếu test count từ JUnit, Maven Surefire/Failsafe, Gradle, pytest và CI report.
- Phát hiện test bị thiếu, test chạy ngoài kế hoạch và test bị chạy trùng giữa shard.
- Xử lý parameterized, dynamic, generated và flaky test.
- Tổng hợp kết quả nhiều browser/OS/shard mà không đếm nhầm.
- Thiết lập reconciliation gate và cảnh báo khi count không khớp.
- Lưu manifest, report và bằng chứng để truy vết từng lần chạy.

## 1. Vì sao cần đối chiếu số test?

Test report thường hiển thị số passed, failed, skipped và duration. Các con số này chỉ có ý nghĩa khi biết chúng được tính trên phạm vi nào.

Ví dụ, kế hoạch có 500 test nhưng report chỉ có 420 test. Pipeline có thể vẫn xanh nếu 80 test còn lại bị loại khỏi selection do filter sai. Một trường hợp khác, report có 520 test vì 20 test được chạy lại trong retry; điều đó không có nghĩa suite đã kiểm tra thêm 20 test độc lập.

Đối chiếu giúp trả lời:

- Có bao nhiêu test được dự kiến chạy?
- Có bao nhiêu test được framework discovery?
- Có bao nhiêu test thực sự bắt đầu?
- Có bao nhiêu test hoàn tất và có kết quả cuối?
- Có bao nhiêu test bị skip, cancel hoặc không có report?
- Có bao nhiêu attempt do retry hoặc rerun?
- Có test nào chạy ngoài selection hoặc bị chạy trùng?
- Các shard và job có đóng góp đủ kết quả không?

### 1.1. Đếm sai làm sai lệch kết luận chất lượng

Một pipeline có thể gặp các tình huống:

- Test bị loại do tag expression sai.
- Test mới thêm nhưng không nằm trong suite CI.
- Test bị disable nhưng vẫn được tính trong inventory.
- Test bị skip do precondition không thỏa.
- Runner bị kill trước khi flush report.
- Retry làm tổng testcase record tăng.
- Shard overlap khiến cùng test xuất hiện ở nhiều report.
- Parameterized test được tính là một method hoặc nhiều invocation tùy công cụ.

Nếu không phân biệt các trường hợp này, nhóm có thể báo cáo coverage hoặc pass rate sai.

### 1.2. Test count là bằng chứng về phạm vi thực thi

Test count không thay thế test result, nhưng cho biết kết quả có đại diện cho phạm vi đã cam kết hay không. Một suite có 100% pass trên 70% expected test vẫn chưa hoàn thành mục tiêu kiểm thử.

### 1.3. Đối chiếu phải gắn với cùng một phiên bản và selection

Không so expected count của commit hiện tại với actual count của một commit khác, một branch khác hoặc một bộ filter khác. Mỗi reconciliation phải gắn với run ID, commit, suite, filter, matrix và cấu hình discovery cụ thể.

## 2. Phân biệt các đơn vị được đếm

Trước khi tính toán, cần thống nhất “một test” nghĩa là gì.

### 2.1. Test definition

Test definition là test được khai báo trong source hoặc test inventory. Ví dụ một method `shouldCreateOrder()` là một definition.

Một definition có thể tạo nhiều invocation nếu dùng parameterized test, data provider hoặc chạy trên nhiều browser/OS.

### 2.2. Test invocation

Invocation là một lần áp dụng test definition với một bộ tham số hoặc một dimension cụ thể.

Ví dụ:

- Method `shouldFormatDate()` chạy với locale `vi-VN`.
- Cùng method chạy với locale `en-US`.
- Cùng method chạy trên Chromium và Firefox.

Tùy mục tiêu kiểm thử, mỗi tổ hợp có thể được tính là một invocation riêng.

### 2.3. Unique logical test

Unique logical test là một invocation được nhận diện bằng ID ổn định trong phạm vi run. Đây là đơn vị phù hợp để so sánh expected với actual mà không bị retry làm tăng số lượng.

Một test ID có thể được cấu tạo từ:

- Stable test case ID.
- Parameter/invocation ID.
- Browser/OS/device dimension nếu matrix là một phần của phạm vi kiểm thử.
- Feature/configuration dimension nếu nó tạo ra một trường hợp kiểm thử riêng.

Không đưa attempt number vào logical test ID vì retry vẫn là cùng một test.

### 2.4. Execution attempt

Attempt là một lần bắt đầu thực thi logical test. Nếu test fail rồi retry, một logical test có hai attempt.

Ví dụ:

| Logical test | Attempt | Kết quả |
|---|---:|---|
| `orders.create.valid` | 1 | FAILED |
| `orders.create.valid` | 2 | PASSED |

Đây là một logical test và hai attempts. Nếu cộng hai record thành hai test độc lập, báo cáo sẽ phóng đại phạm vi kiểm thử.

### 2.5. Run, shard và matrix

- **Run:** toàn bộ lần chạy CI.
- **Shard:** một phần test được phân cho một worker/job.
- **Matrix:** một chiều chạy như browser, OS, runtime hoặc database version.
- **Attempt:** lần thử của một logical test trong run/shard/matrix.

Khi browser matrix là phạm vi yêu cầu, Chromium và Firefox là hai invocation khác nhau. Khi retry Chromium, attempt tăng nhưng logical invocation không tăng.

## 3. Xác định expected test set

Expected count không nên được lấy bằng cách đếm tất cả test method trong repository. Phải xác định đúng phạm vi sẽ chạy trong lần pipeline đó.

### 3.1. Nguồn expected

Expected test set có thể được tạo từ:

- Test inventory hoặc test management system.
- Test suite được cấu hình cho pipeline.
- Tag/marker expression.
- Package/module/path selection.
- Test impact analysis.
- Browser/OS/runtime matrix.
- Parameterized data set đã được xác định.
- Danh sách test được chọn sau khi áp dụng policy.

Nguồn nào được chọn làm chuẩn phải được ghi trong manifest.

### 3.2. Thứ tự tạo expected set

Một quy trình tham khảo:

1. Chọn module/suite cần chạy.
2. Áp dụng include/exclude pattern.
3. Áp dụng tag/marker và test category.
4. Áp dụng branch hoặc change-based selection nếu có.
5. Mở rộng parameterized/data-driven invocation.
6. Mở rộng matrix dimension.
7. Chuẩn hóa logical test ID.
8. Loại bỏ duplicate trong expected inventory.
9. Ghi expected manifest trước khi bắt đầu execution.

### 3.3. Phân biệt inventory với selection

Inventory có thể chứa 1.000 test, nhưng pull request chỉ chọn 120 test. Expected count của lần chạy pull request là 120, không phải 1.000.

Cần ghi riêng:

- Inventory count: số test được quản lý trong nguồn.
- Eligible count: số test đủ điều kiện theo policy.
- Selected count: số test được chọn cho run.
- Expected invocation count: số logical invocation sau khi mở rộng parameter/matrix.

Chỉ dùng `expected invocation count` làm mẫu số chính khi đối chiếu execution.

### 3.4. Excluded test phải có lý do

Các test bị loại do tag, platform hoặc policy không nằm trong expected set, nhưng nên có exclusion summary:

- Test ID hoặc nhóm.
- Rule loại trừ.
- Lý do.
- Branch/environment áp dụng.
- Người sở hữu policy nếu cần.

Điều này giúp phân biệt “không được chọn theo thiết kế” với “bị mất do cấu hình sai”.

## 4. Discovery, selection và execution là ba bước khác nhau

Một test có thể nằm trong expected set nhưng không được discovery; được discovery nhưng không bắt đầu; hoặc bắt đầu nhưng không có kết quả cuối.

### 4.1. Expected

Danh sách logical test invocation mà run cam kết thực thi.

### 4.2. Discovered

Test framework tìm thấy và đăng ký trong lần chạy. Tổng discovered có thể bao gồm ID ngoài expected; cần so sánh ID set thay vì chỉ so tổng count.

### 4.3. Selected

Test được scheduler chọn để chạy sau khi framework áp dụng filter, ordering và execution condition. Một số framework gộp selection vào discovery, nên adapter cần ghi rõ định nghĩa.

### 4.4. Started

Test có ít nhất một start event. Đây là mốc phù hợp để xác định test đã thực sự bắt đầu thực thi.

### 4.5. Completed

Test đã có trạng thái cuối như pass, fail hoặc aborted. Test bắt đầu nhưng runner mất trước khi có terminal event là incomplete, không được tính là pass.

### 4.6. Bảng phân biệt

| Giai đoạn | Câu hỏi | Ví dụ vấn đề |
|---|---|---|
| Expected | Run phải chạy test nào? | Selection manifest sai |
| Discovered | Framework có tìm thấy test không? | Plugin hoặc naming rule thiếu |
| Selected | Scheduler có đưa test vào execution không? | Filter hoặc condition loại test |
| Started | Test có bắt đầu không? | Runner crash, queue/capacity |
| Completed | Test có kết quả cuối không? | Process bị kill, report bị truncate |
| Reported | Kết quả có xuất hiện trong report không? | Reporter/listener không flush |

Không đồng nhất `discovered` với `started`, hoặc `started` với `completed`.

## 5. Chuẩn hóa trạng thái test

Các framework dùng tên và cách tính khác nhau. Nên chuẩn hóa về một mô hình chung trước khi tổng hợp.

### 5.1. Trạng thái cuối của logical test

Một mô hình có thể dùng:

| Trạng thái chuẩn hóa | Ý nghĩa |
|---|---|
| PASSED | Test hoàn tất và assertion đạt |
| FAILED | Assertion hoặc lỗi thực thi làm test không đạt |
| ABORTED | Test đã bắt đầu nhưng bị abort/assumption/cancel trong quá trình chạy |
| SKIPPED | Test được nhận diện nhưng không bắt đầu do runtime condition hoặc assumption |
| CANCELED_BEFORE_START | Run/shard bị hủy trước khi test bắt đầu |
| INCOMPLETE | Test đã bắt đầu nhưng không có terminal result |
| UNCLASSIFIED_BEFORE_START | Test thuộc expected set nhưng không có start, skip hoặc cancel event giải thích được |
| NOT_DISCOVERED | Expected test không được framework tìm thấy |
| UNEXPECTED | Framework chạy test không thuộc expected set |

Các trạng thái này cần mutually exclusive khi tạo final outcome cho từng logical test. Nếu framework ghi nhiều event, adapter phải áp dụng quy tắc ưu tiên để chọn trạng thái cuối và giữ event gốc trong raw report.

### 5.2. Trạng thái của attempt

Attempt có thể có trạng thái riêng:

- PASSED.
- FAILED.
- ABORTED.
- TIMED_OUT.
- CANCELED.
- INFRA_ERROR.
- INCOMPLETE.

Logical test có thể có nhiều attempt nhưng chỉ có một final status theo retry policy.

### 5.3. Disabled và filtered không giống skipped

Test bị disable hoặc loại khỏi selection trước khi run thường không thuộc expected set của execution đó. Test đã được chọn nhưng framework đánh dấu skipped do assumption hoặc runtime condition cần được báo riêng.

Không cộng toàn bộ test disabled trong repository vào số skipped của một pipeline nếu chúng không nằm trong expected selection.

### 5.4. Aborted khác với failed

Một test có thể abort do assumption không thỏa hoặc điều kiện môi trường không phù hợp. Một số framework phân loại abort riêng. Không tự động coi abort là pass; cũng không gộp abort vào failure mà không giữ reason.

### 5.5. Canceled khác với skipped

Canceled thường phản ánh run/job bị dừng. Skipped thường phản ánh điều kiện test không được đáp ứng hoặc test bị vô hiệu hóa. Phân biệt hai loại để xác định lỗi do test policy hay do orchestration.

Nếu test đã bắt đầu rồi bị cancel, map thành trạng thái terminal ABORTED khi framework có ghi nhận kết thúc; nếu không có terminal event, giữ trạng thái INCOMPLETE và lưu cancellation source trong attempt metadata.

## 6. Công thức đối chiếu số lượng

Dùng ký hiệu thống nhất giúp report và dashboard tránh hiểu nhầm.

### 6.1. Các biến chính

- \(E\): số logical test invocation dự kiến.
- \(D\): số expected logical test ID xuất hiện trong discovery, tức giao giữa expected set và discovered set.
- \(D_{all}\): tổng số logical test ID được discovery, bao gồm cả ID ngoài expected set.
- \(X\): số logical test invocation có ít nhất một start event.
- \(A\): tổng số execution attempts của expected logical tests, bao gồm retry.
- \(P\): số logical test cuối cùng PASSED.
- \(F\): số logical test cuối cùng FAILED.
- \(B\): số logical test đã bắt đầu nhưng kết thúc ABORTED.
- \(I\): số logical test đã bắt đầu nhưng không có terminal result.
- \(S\): số logical test SKIPPED trước khi bắt đầu.
- \(C\): số logical test CANCELED trước khi bắt đầu.
- \(N\): số expected logical test NOT_DISCOVERED.
- \(U\): số expected logical test đã discovery nhưng không có start, skip hoặc cancel event giải thích được.

### 6.2. Reconciliation theo final outcome

Khi mỗi expected logical test được gán đúng một trạng thái cuối:

\[
E = P + F + B + I + S + C + N + U
\]

Các nhóm trên phải không chồng lặp. Nếu một test có retry, chỉ tính logical test một lần trong final outcome.

### 6.3. Số test đã bắt đầu

\[
X = P + F + B + I
\]

Đây là số logical test duy nhất đã có ít nhất một start event.

### 6.4. Tổng attempts

\[
A \geq X
\]

Khi có retry hoặc rerun, \(A\) lớn hơn \(X\). Nếu không retry, mỗi logical test bắt đầu thường có một attempt. Cần kiểm tra adapter có đếm attempt bị mất report hoặc process restart hay không.

### 6.5. Khoảng cách expected và started

\[
Gap_{not\_started} = E - X
\]

Gap này cần được phân rã thành skipped, canceled trước start, not discovered và unclassified-before-start. Nếu còn một phần không giải thích được, reconciliation chưa đầy đủ.

\[
Gap_{not\_started} = S + C + N + U
\]

### 6.6. Discovery mismatch

\[
D = |ExpectedIDs \cap DiscoveredIDs|
\]

\[

MissingDiscovery = |ExpectedIDs - DiscoveredIDs| = E - D
\]

\[
UnexpectedDiscovery = |DiscoveredIDs - ExpectedIDs|
\]

So sánh theo ID set, không chỉ so tổng count. Hai tập có cùng số lượng nhưng khác test ID vẫn là mismatch.

## 7. Ví dụ đối chiếu một test run

Giả sử pipeline dự kiến chạy 120 logical test invocation. Sau khi tổng hợp report:

- Expected: 120.
- Discovered expected IDs: 119; unexpected discovered IDs: 0.
- Started unique: 116.
- Total attempts: 121.
- Passed: 108.
- Failed: 5.
- Aborted after start: 1.
- Incomplete after start: 2.
- Skipped before start: 2.
- Canceled before start: 1.
- Not discovered: 1.
- Unclassified before start: 0.

Kiểm tra:

\[
X = 108 + 5 + 1 + 2 = 116
\]

\[
E = 108 + 5 + 1 + 2 + 2 + 1 + 1 = 120
\]

\[
Gap_{not\_started} = 120 - 116 = 4
\]

Bốn test chưa bắt đầu được giải thích bởi hai skipped, một canceled và một not discovered; không còn test nào ở nhóm unclassified-before-start. Có năm attempt bổ sung so với 116 logical test đã bắt đầu:

\[
RetryAttempts = 121 - 116 = 5
\]

Đây là số attempt vượt thêm, không nhất thiết là năm logical test khác nhau.

### 7.1. Các tỷ lệ trong ví dụ

- Discovery coverage: \(D/E = 119/120 = 99.17\%\), trong đó D chỉ tính expected IDs đã được discovery.
- Execution coverage: \(116/120 = 96.67\%\).
- Terminal outcome coverage: \((108+5+1)/120 = 95\%\).
- Pass rate trên test có kết quả pass/fail: \(108/(108+5) = 95.58\%\).
- Attempt amplification: \(121/116 = 1.043\).

Pass rate ở đây loại aborted và incomplete khỏi mẫu số. Report phải ghi rõ quy ước này. Nếu tổ chức muốn tính aborted là không đạt, cần nêu riêng policy và không thay đổi công thức âm thầm.

### 7.2. Kết luận vận hành

Pipeline chưa thể được coi là hoàn tất đầy đủ chỉ vì 108 test pass và 5 test fail đã có report. Cần điều tra một test không được discovery, hai test incomplete và một test canceled. Năm retry attempt cũng cần được phân tích để xác định flaky hoặc transient infrastructure failure.

## 8. Xây dựng expected manifest

Expected manifest ghi lại phạm vi test trước khi execution bắt đầu. Đây là cơ sở đối chiếu có thể kiểm chứng.

### 8.1. Nội dung manifest

Nên lưu:

- Run ID và commit.
- Suite/module.
- Include/exclude filters.
- Tag/marker expression.
- Test runner và version.
- Test discovery plugin/engine.
- Matrix dimensions.
- Shard count và assignment.
- Expected logical test IDs hoặc danh sách có thể tái tạo.
- Parameter/data set version.
- Generation timestamp.
- Lý do test bị loại khỏi inventory nếu cần.

### 8.2. Ví dụ expected manifest

~~~json
{
  "run_id": "CI-1842",
  "commit": "7f3a2c1",
  "suite": "checkout-regression",
  "selection": {
    "include_tags": ["regression", "checkout"],
    "exclude_tags": ["manual", "quarantined"],
    "matrix": {
      "browser": ["chromium", "firefox"]
    }
  },
  "expected": {
    "logical_invocations": 120,
    "unique_test_ids": 120,
    "source": "test-selection-manifest-v3"
  },
  "runner": {
    "framework": "JUnit Platform",
    "framework_version": "recorded-by-build"
  },
  "generated_at": "2026-12-11T04:30:00Z"
}
~~~

Đây là ví dụ minh họa. Giá trị count và ID phải được tạo từ test selection thực tế. Không dùng số lịch sử cố định nếu test set thay đổi theo commit.

### 8.3. Lưu danh sách ID khi có thể

Chỉ lưu `expected_count: 120` chưa đủ để tìm test bị thiếu. Nên lưu danh sách stable IDs hoặc file selection manifest có thể tái tạo.

Nếu danh sách quá lớn, lưu file riêng cùng checksum và reference trong manifest.

### 8.4. Tạo expected trước khi chạy

Không tạo expected bằng cách đọc report sau execution vì khi đó danh sách có thể đã mất test bị thiếu. Expected phải được đóng băng trước khi scheduler bắt đầu hoặc trước khi test discovery có thể thay đổi theo runtime.

Nếu test chỉ được tạo động trong runtime, lưu expected static scope và một discovery manifest sau bước discovery; báo rõ hai giai đoạn.

## 9. Chuẩn hóa test ID để so sánh

So sánh theo tên hiển thị dễ tạo false duplicate hoặc false missing. Cần định nghĩa ID ổn định.

### 9.1. Thành phần ID

Một logical test ID có thể gồm:

~~~text
<module>/<class-or-feature>/<test-case>/<invocation>/<matrix>
~~~

Ví dụ:

~~~text
checkout/OrderApiTest/createOrder/locale-vi-VN/browser-chromium
~~~

Không đưa attempt number, timestamp hoặc shard ID vào logical ID. Các giá trị đó thuộc execution metadata.

### 9.2. Parameterized test

Với parameterized test, ID nên bao gồm parameter case ID hoặc giá trị đã chuẩn hóa. Không dùng toàn bộ object `toString()` nếu nó chứa dữ liệu không ổn định hoặc nhạy cảm.

Ví dụ:

- `price-rounding/currency-VND`
- `price-rounding/currency-USD`

### 9.3. Dynamic test

Dynamic test có thể được sinh trong lúc chạy. Cần tạo ID từ parent test ID và child display/key ổn định. Nếu child ID thay đổi theo thứ tự sinh, việc so sánh giữa run có thể sai.

### 9.4. Matrix test

Nếu test chạy trên nhiều browser hoặc runtime và mỗi chiều là yêu cầu riêng, thêm dimension vào logical ID. Nếu matrix chỉ là cách phân phối hạ tầng và không làm thay đổi trường hợp kiểm thử, không đưa dimension đó vào identity.

Quy tắc identity phải nhất quán giữa expected generator, test framework adapter và report aggregator.

## 10. Đối chiếu parameterized và data-driven test

Parameterized test tạo nhiều invocation từ một definition. Đếm method sẽ thấp hơn số trường hợp thực thi.

### 10.1. Đếm definition hay invocation?

Ví dụ một method kiểm tra 8 loại currency:

- Definition count: 1.
- Invocation count: 8.
- Attempt count: có thể lớn hơn 8 nếu retry.

Nếu yêu cầu kiểm thử là xác minh đủ 8 currency, expected count phải là 8 invocation.

### 10.2. Data provider thay đổi theo môi trường

Nếu test data được lấy từ database hoặc API, số invocation có thể thay đổi. Nên lưu snapshot/reference của dataset hoặc ít nhất lưu:

- Dataset version.
- Số record đã chọn.
- Filter query/version.
- Checksum hoặc data batch ID.
- Thời điểm snapshot.

Nếu dataset trả về 9 record thay vì 10, report cần cho thấy sự khác biệt giữa expected data volume và invocation thực tế.

### 10.3. Không nhân bản test ID giữa các tham số

Nếu mọi invocation chỉ có cùng method name, aggregator có thể gộp 8 invocation thành một. Dùng parameter index hoặc stable case key để phân biệt, nhưng tránh dùng index nếu thứ tự dataset không ổn định.

## 11. Đối chiếu retry và flaky test

Retry làm tăng số lần thực thi, nhưng không làm tăng số logical test dự kiến.

### 11.1. Lưu attempt riêng

Mỗi attempt cần:

- Logical test ID.
- Attempt number.
- Start/end timestamp.
- Worker/shard.
- Outcome.
- Failure category.
- Log/artifact reference.

Không ghi đè attempt đầu bằng report retry.

### 11.2. Final status và attempt status

Ví dụ:

| Test ID | Attempt 1 | Attempt 2 | Final status |
|---|---|---|---|
| `checkout.submit` | FAILED | PASSED | PASSED/RECOVERED theo policy |
| `orders.cancel` | FAILED | FAILED | FAILED |
| `profile.load` | PASSED | - | PASSED |

Logical test count là 3; attempt count là 5. Final status có một trạng thái cho mỗi logical test.

### 11.3. Retry không được che test bị thiếu

Nếu test không được discovery hoặc không bắt đầu, retry không thể bù cho missing test khác. Reconciliation phải dùng ID set và attempt history.

### 11.4. Chỉ số retry

Có thể theo dõi:

\[
RetryRate = \frac{UniqueTestsWithRetry}{UniqueTestsStarted}
\]

\[
AttemptAmplification = \frac{TotalAttempts}{UniqueTestsStarted}
\]

Định nghĩa rõ retry gồm rerun tự động, rerun thủ công hay chỉ retry do framework. Không trộn các loại mà không phân biệt.

## 12. Đối chiếu test chạy song song và nhiều shard

Parallel execution thường tạo nhiều report. Cần tổng hợp đúng để tránh thiếu hoặc đếm trùng.

### 12.1. Expected assignment theo shard

Expected manifest có thể chia test ID thành các shard không chồng lặp:

- Shard 1: 40 IDs.
- Shard 2: 40 IDs.
- Shard 3: 40 IDs.

Tổng expected là 120 nếu assignment disjoint.

### 12.2. Kiểm tra shard overlap và missing

Với mỗi shard, so sánh:

- Expected IDs của shard.
- Discovered IDs.
- Started IDs.
- Reported IDs.
- Shard completion state.

Sau đó hợp nhất bằng set union:

\[
ActualUnique = |S_1 \cup S_2 \cup \dots \cup S_n|
\]

Không chỉ cộng số testcase record từ từng report nếu cùng một ID có thể xuất hiện ở nhiều shard.

### 12.3. Phân biệt duplicate có chủ đích

Có thể cố ý chạy cùng test trên nhiều browser, OS hoặc runtime. Khi đó dimension tương ứng phải là một phần logical ID. Nếu hai shard cùng chạy một ID và cùng matrix dimension ngoài chủ đích, đó là duplicate execution cần ghi nhận.

### 12.4. Shard bị mất

Nếu shard không upload report hoặc runner biến mất:

- Giữ shard state là missing/incomplete.
- Không suy ra shard có zero test.
- Không coi phần test của shard là skipped có chủ đích.
- So expected assignment với manifest và runner heartbeat.
- Có thể retry shard nếu operation an toàn, nhưng giữ attempt cũ.

### 12.5. Cân bằng shard không thay đổi expected count

Chuyển test từ shard 1 sang shard 2 không làm thay đổi tổng expected logical tests. Tuy nhiên, cần version hóa assignment để có thể giải thích kết quả theo từng run.

## 13. Dynamic test và discovery tại runtime

Một số framework sinh test dựa trên dữ liệu, trạng thái hệ thống hoặc code chạy lúc discovery. Expected count có thể không biết đầy đủ trước khi bắt đầu.

### 13.1. Tách static expected và runtime discovered

Lưu hai con số:

- Static expected: phạm vi test được cam kết theo suite/config.
- Runtime discovered: số logical invocation framework tạo ra sau discovery.

Nếu dynamic children chỉ được tạo sau khi gọi API hoặc đọc fixture, lưu discovery output và input reference.

### 13.2. Định nghĩa ngưỡng thay đổi

Có thể yêu cầu:

- Discovered count bằng expected count.
- Hoặc discovered count nằm trong range được chấp nhận.
- Hoặc tất cả test IDs bắt buộc có mặt, trong khi dynamic IDs được kiểm tra theo rule.

Không dùng tolerance phần trăm để che việc một test quan trọng biến mất. Test critical nên được đối chiếu theo ID bắt buộc.

### 13.3. Runtime-generated data

Nếu số invocation phụ thuộc dữ liệu runtime, lưu data snapshot ID, record count và selection query. Nếu không thể tái tạo chính xác, report cần ghi rõ giới hạn của expected count.

### 13.4. Discovery error

Nếu test engine lỗi khi discovery, không được báo `expected=0, actual=0, pass`. Trạng thái đúng là discovery error hoặc run incomplete; pipeline gate phải chặn kết luận pass.

## 14. Đối chiếu test bị skip, disabled hoặc không chạy

Số lượng không chạy cần có lý do cụ thể.

### 14.1. Nhóm không chạy

- Excluded trước selection.
- Disabled/ignored theo annotation hoặc marker.
- Skipped do assumption/precondition.
- Canceled trước start.
- Not discovered.
- Runner mất hoặc report không đầy đủ.
- Dependency/environment setup thất bại.
- Shard không khởi chạy.

### 14.2. Excluded không thuộc expected

Nếu test bị loại khỏi scope theo policy, không đưa vào expected count. Nhưng ghi exclusion summary để review phạm vi.

### 14.3. Skipped trong expected set

Nếu test đã được chọn nhưng runtime condition khiến nó skip, nó vẫn thuộc expected set và cần được tính vào skipped. Policy có thể cho phép skip có lý do, nhưng không nên tự động coi tất cả skipped là acceptable.

### 14.4. Skip không có reason

Nếu report chỉ ghi skipped mà không có reason, ghi trạng thái `SKIPPED_UNKNOWN_REASON` hoặc tương đương trong normalized report. Cần điều tra filter, assumption, environment condition hoặc framework listener.

### 14.5. Canceled và incomplete

Canceled do pipeline bị dừng khác với skip theo thiết kế. Incomplete thường cho thấy test đã bắt đầu nhưng không có terminal event. Hai loại này cần xuất hiện riêng trong report.

## 15. Đọc test count từ các framework

Framework và reporter có cách đặt tên field khác nhau. Nên tạo adapter chuẩn hóa thay vì cộng trực tiếp các trường có tên gần giống nhau.

### 15.1. JUnit Platform/JUnit Jupiter

JUnit Platform `TestExecutionSummary` cung cấp các counter như:

- Tests found.
- Tests started.
- Tests skipped.
- Tests succeeded.
- Tests failed.
- Tests aborted.
- Container counts riêng.

Không cộng container count vào test count. Container như test class hoặc suite không phải test invocation. Cần kiểm tra semantics và version của engine/listener đang dùng, nhất là với dynamic và parameterized test.

### 15.2. Maven Surefire và Failsafe

Surefire/Failsafe thường tạo XML report với các thuộc tính như `tests`, `failures`, `errors`, `skipped` và duration. Các thuộc tính này hữu ích cho summary, nhưng có thể không đủ để phân biệt logical test với attempt hoặc duplicate giữa shard.

Đọc testcase record và metadata cần thiết để đối chiếu theo ID. Không cộng cả report tổng hợp và report con nếu chúng mô tả cùng test.

### 15.3. Gradle Test

Gradle lưu binary test results và XML/HTML report tùy cấu hình. Report XML thường nằm trong `build/test-results/`. Khi dùng nhiều test task, fork hoặc subproject, cần gom đúng output của từng task và tránh đọc lại report tổng hợp trùng với report gốc.

### 15.4. pytest

pytest hiển thị collected count và các outcome như passed, failed, skipped, xfailed, xpassed, errors. Khi dùng xdist, report cuối thường được tổng hợp từ worker; cần giữ worker/attempt context nếu cần điều tra lỗi phân tán.

`xfailed` không giống pass thông thường; `xpassed` có nghĩa test được đánh dấu expected failure nhưng lại pass. Policy cần định nghĩa chúng được tính vào final status nào.

### 15.5. Cucumber/BDD

Cucumber có thể báo feature, rule, scenario, example và step. Không cộng step count vào scenario count. Scenario Outline có thể tạo nhiều example invocation. Chọn đơn vị phù hợp với yêu cầu và giữ cả summary cấp scenario lẫn step nếu cần.

### 15.6. Chuẩn hóa trước khi tổng hợp

Một normalized record nên có:

~~~json
{
  "logical_test_id": "checkout.OrderTest.createOrder.locale-vi",
  "run_id": "CI-1842",
  "shard_id": "shard-02",
  "attempt": 1,
  "framework": "JUnit Platform",
  "event": "terminal",
  "status": "FAILED",
  "duration_ms": 842,
  "failure_category": "assertion"
}
~~~

Đây là cấu trúc nội bộ minh họa. Adapter phải giữ raw report reference để có thể kiểm tra khi normalized count không khớp.

## 16. Ví dụ đọc JUnit XML

JUnit XML không phải một chuẩn duy nhất được mọi framework triển khai hoàn toàn giống nhau, nhưng cấu trúc `testsuite/testcase` phổ biến có thể dùng làm đầu vào cho adapter.

### 16.1. Ví dụ report

~~~xml
<testsuite name="OrderServiceTest"
           tests="4"
           failures="1"
           errors="0"
           skipped="1"
           time="2.41">
  <testcase classname="com.example.OrderServiceTest"
            name="createsOrder"
            time="0.42" />
  <testcase classname="com.example.OrderServiceTest"
            name="rejectsInvalidAddress"
            time="0.18">
    <failure message="Expected 400 but was 500">
      Assertion details and stack trace
    </failure>
  </testcase>
  <testcase classname="com.example.OrderServiceTest"
            name="requiresExternalGateway"
            time="0">
    <skipped message="Gateway unavailable" />
  </testcase>
  <testcase classname="com.example.OrderServiceTest"
            name="calculatesTax"
            time="0.31" />
</testsuite>
~~~

Trong ví dụ này có bốn testcase record: hai pass, một fail và một skipped. Tổng số test record là 4; số đã bắt đầu phụ thuộc semantics của reporter và cách nó ghi skipped. Không nên chỉ lấy `tests` rồi kết luận cả bốn đã thực sự chạy.

### 16.2. Parser minh họa

Có thể dùng XML parser để đọc từng `testcase`, phân loại child node và tạo normalized record. Ví dụ Python sau chỉ minh họa một report đơn giản:

~~~python
from pathlib import Path
import xml.etree.ElementTree as ET

def read_junit_report(report_path):
    root = ET.parse(report_path).getroot()
    records = []

    for case in root.iter("testcase"):
        status = "PASSED"
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")

        if failure is not None:
            status = "FAILED"
        elif error is not None:
            status = "ERROR"
        elif skipped is not None:
            status = "SKIPPED"

        logical_id = "{}::{}".format(
            case.get("classname", ""),
            case.get("name", "")
        )

        records.append({
            "logical_test_id": logical_id,
            "status": status,
            "duration_seconds": float(case.get("time", "0"))
        })

    return records

all_records = []
for report in Path("target").rglob("TEST-*.xml"):
    all_records.extend(read_junit_report(report))

print("testcase_records:", len(all_records))
~~~

Parser này đếm testcase record trong các file đã tìm được. Nó chưa deduplicate retry, chưa phân biệt attempt và có thể cần adapter riêng cho parameterized test, nested suite, duplicate report hoặc format mở rộng. Không dùng `classname::name` làm stable ID nếu reporter không đưa parameter vào tên.

### 16.3. Không cộng summary và testcase record hai lần

Một số report có root `testsuites` chứa nhiều `testsuite`. Dùng `root.iter("testcase")` để duyệt testcase record; không cộng thêm các thuộc tính `tests` ở root và child suite cùng lúc.

### 16.4. Kiểm tra report thiếu hoặc rỗng

Nếu expected set có 200 test nhưng không có file XML, trạng thái không phải “0 failed”. Cần báo `REPORT_MISSING` hoặc `REPORT_EMPTY` và phân loại execution incomplete.

## 17. Tổng hợp và đối chiếu kết quả

Reconciliation nên có hai lớp: so sánh số lượng tổng và so sánh identity set.

### 17.1. Count reconciliation

Kiểm tra các đẳng thức:

- Expected bằng tổng final outcome categories.
- Started bằng các logical test đã bắt đầu.
- Attempts không nhỏ hơn started unique.
- Discovered count phù hợp với expected theo policy.
- Mỗi shard có report hoặc trạng thái missing rõ.

### 17.2. ID reconciliation

Tính các tập:

- Missing discovery: expected IDs không có trong discovery.
- Unexpected discovery: discovered IDs không thuộc expected.
- Missing execution: expected IDs không có start event.
- Unexpected execution: started IDs không thuộc expected.
- Duplicate execution: một logical ID có nhiều execution ngoài retry/matrix policy.
- Missing terminal: started IDs không có terminal result.

ID reconciliation quan trọng hơn tổng count. Expected có A, B, C; actual có A, B, X vẫn có cùng count 3 nhưng test C bị thiếu và X chạy ngoài kế hoạch.

### 17.3. Kiểm tra duplicate

Duplicate có thể đến từ:

- Shard assignment overlap.
- Job chạy cùng suite hai lần.
- Retry bị tính như test mới.
- Report bị upload hai lần.
- Matrix dimension bị bỏ khỏi hoặc thêm sai vào logical ID.
- Test discovery plugin tạo record trùng.

Phân biệt duplicate report record với duplicate execution thật bằng run ID, shard, attempt và timestamp.

### 17.4. Kiểm tra terminal result

Một test có thể có start event nhưng không có kết quả cuối vì:

- Process crash.
- Runner bị kill.
- Reporter không flush.
- Test timeout và listener không ghi terminal event.
- Artifact bị truncate.

Không tự gán pass cho test thiếu terminal result. Đánh dấu incomplete và điều tra.

## 18. Đưa reconciliation vào CI/CD gate

Count reconciliation nên chạy như một bước rõ ràng sau khi tất cả test job/shard hoàn tất và report đã được upload.

### 18.1. Pipeline flow

~~~mermaid
flowchart TD
    A[Generate expected manifest] --> B[Run test shards]
    B --> C[Upload raw reports]
    C --> D[Normalize test events]
    D --> E[Merge by logical test ID]
    E --> F[Reconcile expected vs actual]
    F --> G{Counts and IDs consistent?}
    G -->|Yes| H[Publish summary]
    G -->|No| I[Fail reconciliation gate]
    H --> J[Evaluate quality gate]
    I --> K[Publish mismatch evidence]
    J --> L[Continue release decision]
    K --> M[Block release]
~~~

Report upload và reconciliation cần chạy cả khi test job fail. Reconciliation có thể kết luận `INCOMPLETE` nhưng vẫn xuất report để người điều tra biết test nào thiếu.

### 18.2. Gate conditions

Một gate có thể yêu cầu:

- Expected manifest tồn tại và thuộc đúng commit/run.
- Tất cả shard bắt buộc đã báo trạng thái.
- Không có expected ID bị thiếu discovery ngoài policy.
- Không có unexpected ID.
- Không có duplicate execution ngoài retry/matrix policy.
- Mọi started test có terminal result hoặc được phân loại incomplete.
- Missing/incomplete count không vượt ngưỡng cho phép.
- Required test result đạt quality gate.

### 18.3. Không gate chỉ theo tổng count

Không chỉ kiểm tra `expected_count == actual_count`. Cần so ID set, attempt, shard và trạng thái. Hai tập khác nhau vẫn có thể có cùng số lượng.

### 18.4. Ví dụ GitHub Actions

~~~yaml
jobs:
  reconcile:
    needs: [unit-tests, integration-tests]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Download test reports
        uses: actions/download-artifact@v4
        with:
          pattern: test-report-*
          path: collected-reports/
          merge-multiple: true

      - name: Reconcile expected and actual tests
        run: node scripts/reconcile-tests.mjs
        env:
          EXPECTED_MANIFEST: reports/expected-tests.json
          REPORT_DIR: collected-reports/

      - name: Upload reconciliation summary
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reconciliation
          path: reports/reconciliation/
          if-no-files-found: ignore
~~~

Đây là cấu trúc minh họa. Script reconciliation phải trả exit code khác 0 khi gate không đạt, đồng thời ghi summary trước khi thoát. Nếu một test job bị canceled hoặc không upload report, reconciliation phải thể hiện shard/report missing; `always()` không thể khôi phục artifact chưa từng được tạo.

### 18.5. Phân biệt reconciliation gate và test quality gate

- Reconciliation gate trả lời: phạm vi expected có được discovery/execution/report đầy đủ không?
- Test quality gate trả lời: các test đã chạy có pass theo policy không?

Có thể reconciliation pass nhưng test quality gate fail vì assertion failure. Cũng có thể test result pass nhưng reconciliation fail vì thiếu một nhóm test. Hai gate cần được báo riêng.

## 19. Thiết kế report đối chiếu dễ đọc

Report cần trình bày summary trước, sau đó cung cấp danh sách ID và lý do.

### 19.1. Summary mẫu

~~~text
Run: CI-1842
Commit: 7f3a2c1
Suite: checkout-regression

Expected logical tests : 120
Discovered expected IDs: 119
Unexpected discovered  : 0
Started unique         : 116
Total attempts         : 121

Final outcomes:
  Passed               : 108
  Failed               : 5
  Aborted after start   : 1
  Incomplete            : 2
  Skipped before start  : 2
  Canceled before start : 1
  Not discovered        : 1
  Unclassified before start: 0

Reconciliation: INCOMPLETE
Reasons:
  - 1 expected test not discovered
  - 2 started tests have no terminal result
  - 1 test canceled before start
  - 2 tests skipped before start
~~~

Summary này giúp reviewer thấy ngay khoảng cách và trạng thái. Phần tiếp theo nên liệt kê test ID bị thiếu, không chỉ đưa tổng số.

### 19.2. Danh sách mismatch

Nên có các bảng:

- Missing discovery IDs.
- Unexpected discovery IDs.
- Missing start IDs.
- Incomplete IDs.
- Duplicate IDs và vị trí report.
- Skipped IDs và skip reason.
- Canceled IDs và cancellation source.
- Shard không có report.

### 19.3. Link tới raw evidence

Mỗi mismatch nên liên kết tới:

- Raw XML/JSON report.
- Job/shard log.
- Framework discovery output.
- Test selection manifest.
- Attempt report.
- Runner diagnostic nếu có.

Không chỉ lưu screenshot của summary; người điều tra cần mở được dữ liệu nguồn.

## 20. Xử lý các trường hợp đặc biệt

### 20.1. Test được thêm hoặc xóa trong cùng commit

Expected manifest phải được tạo từ commit đang chạy. Nếu so với baseline, phân loại test added/removed/renamed. Không coi test mới là unexpected nếu nó nằm trong source và selection policy của commit đó.

### 20.2. Rename test ID

Khi đổi tên class/method, ID set có thể báo một test missing và một test unexpected. Dùng stable test management ID hoặc mapping alias để phân biệt rename với thay đổi scope.

### 20.3. Test quarantined

Test bị quarantine có thể không nằm trong required expected set, nhưng cần được báo trong quarantine inventory riêng: ID, lý do, owner, ngày bắt đầu và expiry/review date. Không xóa khỏi báo cáo hoàn toàn.

### 20.4. Rerun failed tests only

Rerun chỉ chạy các test fail ở run trước. Expected set của rerun là tập subset riêng, nhưng cần liên kết với parent run và giữ final result của run gốc. Không cộng rerun count vào expected count của full suite.

### 20.5. Partial rerun hoặc resume shard

Khi resume shard bị gián đoạn, phân biệt test đã hoàn thành ở attempt trước với test được chạy lại. Dùng logical ID và attempt metadata để tránh double count.

### 20.6. Test selection dựa trên impact analysis

Nếu pipeline chỉ chạy test liên quan tới file thay đổi, lưu rule và dependency graph/version của impact analysis. Expected count có thể thay đổi theo commit; so sánh với full suite count sẽ tạo cảnh báo sai.

### 20.7. Test tạo child process hoặc nested suite

Một test có thể khởi chạy test con hoặc test harness riêng. Quyết định child đó là logical test độc lập hay chỉ là internal step. Tránh cộng cả parent và child vào cùng denominator nếu test inventory chỉ quản lý parent.

## 21. Chỉ số theo dõi độ đầy đủ của test execution

| Chỉ số | Công thức/ý nghĩa | Cách sử dụng |
|---|---|---|
| Discovery coverage | D / E, trong đó D là expected IDs được discovery | Phát hiện test không được framework tìm thấy |
| Execution coverage | Started unique / Expected unique | Đo phạm vi thực sự bắt đầu |
| Terminal outcome coverage | Logical tests có terminal result / Expected unique | Phát hiện run/report incomplete |
| Pass rate | Passed / (Passed + Failed) | Đánh giá kết quả pass/fail với mẫu số rõ |
| Skip rate | Skipped / Expected unique | Theo dõi test được chọn nhưng không chạy |
| Not-discovered rate | Not discovered / Expected unique | Phát hiện discovery/filter issue |
| Incomplete rate | Incomplete / Expected unique | Phát hiện runner/report loss |
| Retry rate | Unique tests có retry / Started unique | Theo dõi flaky/transient failure |
| Attempt amplification | Total attempts / Started unique | Đo chi phí retry |
| Unexpected discovery rate | Unexpected discovered / D_all | Phát hiện selection drift |
| Unexpected execution rate | Unexpected started / All started unique | Phát hiện test chạy ngoài selection |
| Unclassified-before-start rate | U / E | Phát hiện test không có trạng thái giải thích được |
| Duplicate execution count | Logical IDs chạy trùng ngoài policy | Phát hiện shard overlap |
| Shard completion rate | Shard có report hợp lệ / Expected shards | Theo dõi độ đầy đủ CI |
| Report availability | Report hợp lệ / Report dự kiến | Phát hiện artifact upload failure |

Các chỉ số phải dùng cùng một identity policy và cùng định nghĩa trạng thái. Không so sánh dashboard giữa các thời kỳ nếu mẫu số đã thay đổi mà không ghi chú.

## 22. Checklist đối chiếu expected và actual test count

### Expected scope

- [ ] Expected set được tạo trước execution.
- [ ] Expected dựa trên đúng commit, suite và filter.
- [ ] Parameterized invocation và matrix được mở rộng theo policy.
- [ ] Test bị exclude/disabled có reason.
- [ ] Expected IDs ổn định và không chứa attempt/shard tùy tiện.

### Discovery và execution

- [ ] Discovered count được lấy riêng với started count.
- [ ] Mỗi test có logical ID.
- [ ] Retry được đếm thành attempt riêng.
- [ ] Skipped, aborted, canceled, incomplete và unclassified-before-start được phân biệt.
- [ ] Started test thiếu terminal result được đánh dấu incomplete.
- [ ] Test không được discovery có danh sách ID.

### Shard và report

- [ ] Expected assignment của từng shard được lưu.
- [ ] Shard overlap và missing được kiểm tra.
- [ ] Matrix dimension được đưa vào ID khi cần.
- [ ] Raw reports không bị cộng trùng.
- [ ] Reporter/parser version được ghi.
- [ ] Report thiếu hoặc rỗng không bị coi là zero failure.

### Gate và truy vết

- [ ] Count reconciliation và quality gate được báo riêng.
- [ ] ID set được so sánh, không chỉ tổng count.
- [ ] Mismatch có reason và evidence link.
- [ ] Run ID, commit, attempt và environment được lưu.
- [ ] CI gate fail khi expected test bị thiếu ngoài policy.
- [ ] Summary giữ lại kết quả ngay cả khi reconciliation fail.

## 23. Nguyên tắc vận hành cần ghi nhớ

- Xác định expected từ selection thực tế của run, không từ tổng inventory.
- Phân biệt test definition, invocation, logical test và attempt.
- Discovery, started, completed và reported là các giai đoạn khác nhau.
- Retry tăng attempt count, không tăng unique logical test count.
- Dùng stable test ID để phát hiện missing, unexpected và duplicate.
- Mở rộng parameterized/matrix dimensions theo đúng mục tiêu kiểm thử.
- Tách skipped, aborted, canceled, not discovered và incomplete.
- Tổng hợp shard bằng logical ID set, không chỉ cộng testcase record.
- Đọc semantics của framework/reporter trước khi chuẩn hóa counter.
- Giữ raw report và manifest để kiểm chứng kết quả tổng hợp.
- Đưa reconciliation gate vào CI và báo riêng với test quality gate.
- Không kết luận suite pass khi expected scope chưa được thực thi hoặc report chưa đầy đủ.

Đối chiếu expected với actual giúp nhóm biết chính xác suite đã kiểm tra phần nào và phần nào còn thiếu. Khi expected manifest được tạo trước run, test ID được chuẩn hóa, retry và shard được tách đúng, kết quả báo cáo trở nên đáng tin cậy và có thể truy vết qua từng lần thực thi.
