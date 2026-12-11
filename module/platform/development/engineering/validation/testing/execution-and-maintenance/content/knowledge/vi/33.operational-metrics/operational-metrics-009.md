# Dùng xu hướng chỉ số để chọn hành động cải tiến cụ thể

Một dashboard có thể hiển thị hàng chục con số nhưng vẫn không giúp nhóm kiểm thử quyết định nên cải thiện điều gì trước. Một lần chạy chậm có thể do runner quá tải; một tuần có nhiều test fail có thể do thay đổi sản phẩm hoặc môi trường; tỷ lệ pass tăng có thể chỉ vì nhiều test đã bị skip. Nếu chỉ nhìn một giá trị mới nhất hoặc màu xanh/đỏ, nhóm dễ chọn sai hành động và không biết cải tiến có hiệu quả hay không.

**Dùng xu hướng chỉ số để chọn hành động cải tiến cụ thể** là quá trình theo dõi metric qua nhiều lần chạy, release hoặc khoảng thời gian, phân tích thay đổi theo bối cảnh, xác định nguyên nhân có thể tác động và chọn một can thiệp có thể kiểm chứng. Metric chỉ có ích khi nó dẫn tới quyết định rõ: sửa flaky test nào, tăng năng lực runner ở đâu, bổ sung evidence cho nhóm test nào, thay đổi test selection ra sao hoặc giảm defect escape bằng cách nào.

Bài học này hướng dẫn cách chọn metric gắn với mục tiêu vận hành, xây baseline có thể so sánh, đọc trend và tín hiệu bất thường, phân tích nguyên nhân, ưu tiên cơ hội cải tiến, thiết kế thử nghiệm, giao owner và xác minh kết quả. Mục tiêu là biến dữ liệu vận hành test thành một vòng cải tiến có trách nhiệm và có thể truy vết.

Sau bài học, người học có thể:

- Chuyển mục tiêu chất lượng/vận hành thành một số metric có định nghĩa và mẫu số rõ.
- Phân biệt snapshot, trend, baseline, threshold, target và guardrail.
- Chọn cửa sổ thời gian và phân nhóm dữ liệu phù hợp.
- Nhận diện trend thực, biến động ngẫu nhiên, mùa vụ và thay đổi do instrumentation.
- Kết hợp leading indicator và lagging indicator để giải thích vấn đề.
- Tìm nguyên nhân từ metric bằng phân đoạn, correlation và evidence.
- Ưu tiên cơ hội cải tiến theo impact, confidence, effort và risk.
- Viết hypothesis, action, owner, target, deadline và cách xác minh.
- Thiết kế improvement experiment có baseline và guardrail.
- Đánh giá kết quả sau can thiệp, phát hiện tác dụng phụ và chuẩn hóa cải tiến.
- Tránh gaming metric hoặc tối ưu con số làm giảm chất lượng kiểm thử.

## 1. Vì sao cần đọc xu hướng thay vì nhìn một con số?

Metric tại một thời điểm chỉ mô tả một lát cắt. Nó không cho biết thay đổi đó là bình thường, bất thường, tạm thời hay phản ánh một vấn đề đang tích lũy.

Ví dụ, thời gian pipeline hôm nay tăng từ 18 lên 31 phút. Nếu chỉ nhìn con số này, nhóm có thể tăng runner capacity ngay. Nhưng khi phân tích thêm, có thể thấy một integration test mới chờ dependency bên ngoài, hoặc một shard bị phân bổ nhiều test hơn. Hành động phù hợp có thể là sửa polling, cải thiện test selection hoặc cân bằng shard thay vì tăng CPU.

### 1.1. Snapshot trả lời “hiện tại là bao nhiêu?”

Ví dụ:

- Test suite có 1.250 logical test.
- p95 duration là 27 phút.
- Có 14 test flaky trong tuần.
- Evidence completeness là 92%.
- Có 8 defect đang chờ retest.

Snapshot hữu ích để biết trạng thái hiện tại, nhưng chưa đủ để chọn ưu tiên.

### 1.2. Trend trả lời “đang thay đổi theo hướng nào?”

Trend cho thấy metric tăng, giảm, ổn định hoặc dao động trong một khoảng thời gian. Nó giúp nhận diện:

- Vấn đề mới xuất hiện sau một thay đổi.
- Vấn đề nhỏ nhưng tăng đều.
- Một cải tiến có hiệu quả duy trì hay chỉ nhất thời.
- Một nhóm test hoặc môi trường đang xấu đi.
- Một chỉ số được cải thiện trong khi chỉ số khác suy giảm.

### 1.3. Một điểm bất thường chưa chắc là xu hướng

Một lần pipeline timeout có thể là sự cố đơn lẻ. Nếu timeout tăng liên tục qua nhiều tuần và tập trung ở một runner pool, đó là tín hiệu cần hành động.

Không nên tạo project cải tiến lớn chỉ từ một điểm dữ liệu, trừ khi đó là sự cố nghiêm trọng cần xử lý ngay. Ngược lại, không nên bỏ qua một tín hiệu rủi ro cao chỉ vì chưa đủ dữ liệu để gọi là trend.

### 1.4. Trend không tự giải thích nguyên nhân

Metric cho biết điều gì thay đổi, không tự chứng minh vì sao. Ví dụ, defect escape rate tăng sau một release không có nghĩa nguyên nhân chắc chắn là regression suite. Cần liên kết với thay đổi scope, test coverage, deployment, telemetry và defect evidence.

## 2. Từ mục tiêu vận hành đến quyết định cải tiến

Bắt đầu bằng một vấn đề cần cải thiện, sau đó mới chọn metric. Nếu bắt đầu từ dashboard có sẵn, nhóm dễ tối ưu những con số dễ đo nhưng ít liên quan tới kết quả.

### 2.1. Xác định outcome mong muốn

Outcome nên mô tả tác động vận hành hoặc chất lượng:

- Giảm thời gian phản hồi của CI để developer nhận feedback sớm.
- Giảm flaky test để kết quả pass/fail đáng tin cậy.
- Tăng khả năng tái hiện failure bằng evidence đầy đủ.
- Giảm defect lọt qua release ở các luồng quan trọng.
- Tăng tỷ lệ test bắt buộc thực sự được thực thi.
- Giảm thời gian xử lý defect từ phát hiện tới xác minh.
- Tăng độ ổn định của test environment.

Outcome không nên chỉ là “tăng pass rate” nếu pass rate có thể tăng do skip test hoặc giảm phạm vi.

### 2.2. Xác định hành vi cần thay đổi

Outcome cần gắn với một hành vi hoặc cơ chế có thể tác động:

| Outcome | Cơ chế có thể cải thiện |
|---|---|
| CI feedback nhanh hơn | Giảm thời gian chờ dependency, cân bằng shard, chọn test phù hợp |
| Kết quả ổn định hơn | Sửa shared state, timing assumption, data collision |
| Dễ điều tra failure hơn | Chuẩn hóa log, correlation ID, screenshot và manifest |
| Ít defect lọt release hơn | Bổ sung risk-based regression, contract test, missing scenario |
| Môi trường ít gián đoạn hơn | Health check, resource quota, reset/cleanup |
| Defect được xác minh nhanh hơn | Retest readiness, build traceability, owner workflow |

### 2.3. Chọn metric chính và guardrail

Mỗi mục tiêu nên có một metric chính và một vài guardrail. Metric chính cho biết cải tiến có đạt outcome không; guardrail bảo đảm không làm hỏng chất lượng ở chiều khác.

Ví dụ, giảm pipeline duration:

- Metric chính: p95 duration của required pipeline.
- Guardrail: execution coverage không giảm, tỷ lệ all-skipped bằng 0, defect escape không tăng.
- Diagnostic metric: queue wait, test execution duration, shard imbalance.

Không nên chọn 10 metric chính cho một mục tiêu. Khi mọi chỉ số đều là ưu tiên cao, nhóm khó biết quyết định nào cần thực hiện trước.

### 2.4. Viết quyết định trước khi mở dashboard

Một câu hỏi tốt là: “Nếu metric tăng/giảm vượt ngưỡng, chúng ta sẽ làm gì?”

Nếu không có hành động nào có thể thay đổi, metric có thể chỉ phục vụ quan sát hoặc báo cáo. Không cần đưa mọi metric vào review hàng tuần.

## 3. Phân loại metric trong vận hành kiểm thử

Metric nên được phân nhóm để hiểu chúng đo điều gì và hành động nào có thể tác động.

### 3.1. Execution reliability

Đo mức độ test được thực thi đúng phạm vi và có kết quả đáng tin:

- Expected-to-discovered coverage.
- Execution coverage.
- Zero-discovery rate.
- All-skipped rate.
- Incomplete run rate.
- Required shard completion.
- Report availability.

### 3.2. Test stability

Đo mức độ kết quả lặp lại:

- Flaky test rate.
- Retry rate.
- Attempt amplification.
- Failure recurrence.
- Order-dependent failure.
- Parallel-only failure.
- Quarantine aging.

### 3.3. Speed and capacity

Đo thời gian và năng lực thực thi:

- Pipeline duration.
- Queue wait time.
- Test execution duration.
- p50/p95/p99 duration.
- Shard imbalance.
- Runner utilization.
- Resource saturation.
- Test setup/teardown duration.

### 3.4. Defect and regression effectiveness

Đo khả năng phát hiện và xử lý vấn đề:

- Defect detection by test layer.
- Defect escape rate.
- Reopen rate.
- Retest pass rate.
- Time to verify.
- Regression failure rate.
- Defect aging.
- Escaped defect severity.

### 3.5. Evidence and traceability

Đo khả năng giải thích và tái lập kết quả:

- Evidence completeness.
- Artifact validity rate.
- Traceability coverage.
- Correlation ID coverage.
- Capture failure rate.
- Time to evidence.
- Time to reproduce.

### 3.6. Environment and data quality

Đo độ tin cậy của điều kiện test:

- Environment setup success.
- Dependency readiness failures.
- Test data provisioning time.
- Cleanup failure rate.
- Resource leak count.
- Environment-caused abort rate.
- Fixture collision rate.

### 3.7. Cost and maintenance

Đo chi phí duy trì suite:

- Runner minutes/cost per run.
- Storage per run.
- Test maintenance lead time.
- Flaky remediation backlog.
- Quarantined test count.
- Failure triage effort.
- Cost per actionable failure.

Không phải metric nào cũng cần đưa lên dashboard cấp quản lý. Giữ metric chuyên sâu ở nơi team vận hành có thể drill down.

## 4. Chọn metric có thể dẫn tới hành động

Một metric tốt có định nghĩa rõ, dữ liệu đáng tin, owner và quyết định có thể thực hiện.

### 4.1. Bốn tiêu chí chọn

1. **Relevant:** liên quan trực tiếp tới outcome cần cải thiện.
2. **Actionable:** nhóm có thể tác động hoặc tìm được owner của cơ chế.
3. **Reliable:** cách tính, nguồn dữ liệu và mẫu số ổn định.
4. **Understandable:** người đọc biết metric tăng/giảm có ý nghĩa gì.

### 4.2. Metric yếu và metric hữu ích

| Metric yếu | Vấn đề | Metric/định nghĩa tốt hơn |
|---|---|---|
| Tổng số test pass | Không thấy scope hoặc skip | Pass count cùng expected/started/skipped |
| Average pipeline time | Che tail chậm | p50 và p95 theo workflow |
| Tổng số failure | Trộn product, test và infrastructure | Failure theo category và test layer |
| Tổng số retry | Không biết retry trên bao nhiêu test | Retry rate trên logical tests started |
| Số screenshot | Nhiều file không đồng nghĩa evidence đủ | Evidence completeness theo test type |
| Số defect đóng | Không phản ánh chất lượng closure | Time to verify, reopen rate, severity |
| Code coverage tổng | Không cho biết risk được test | Requirement/risk coverage và critical scenario execution |

### 4.3. Tránh metric vanity

Metric vanity tạo cảm giác tiến bộ nhưng không dẫn tới quyết định tốt. Ví dụ, tăng tổng số test bằng cách nhân bản case ít giá trị; giảm failure bằng cách quarantine test mà không theo dõi expiry; giảm duration bằng cách bỏ integration suite bắt buộc.

### 4.4. Mỗi metric cần có owner

Owner chịu trách nhiệm giải thích biến động, kiểm tra chất lượng dữ liệu và đề xuất hành động. Không nhất thiết owner phải tự sửa mọi nguyên nhân, nhưng phải biết ai cần tham gia.

## 5. Định nghĩa metric và mẫu số

Hai dashboard có thể hiển thị cùng tên metric nhưng tính khác nhau. Trước khi so sánh trend, cần chuẩn hóa định nghĩa.

### 5.1. Metric definition card

Mỗi metric nên có:

- Tên và mục đích.
- Công thức.
- Đơn vị.
- Numerator và denominator.
- Population được tính.
- Nguồn dữ liệu.
- Tần suất cập nhật.
- Phân nhóm.
- Owner.
- Exclusion/limitation.
- Threshold/target nếu có.

### 5.2. Ví dụ flaky test rate

Có thể định nghĩa theo test ID:

\[
FlakyRate = \frac{\text{Số logical test có outcome không nhất quán}}{\text{Số logical test có ít nhất 2 lần chạy so sánh được}} \times 100\%
\]

Phải ghi rõ hai lần chạy được coi là so sánh được khi cùng build, cùng config và cùng điều kiện liên quan. Nếu so sánh giữa nhiều commit hoặc môi trường khác nhau, outcome khác nhau có thể do sản phẩm thay đổi chứ không phải flaky behavior.

Một cách đo khác là retry recovery rate, tức tỷ lệ logical test fail ở attempt đầu nhưng pass ở retry. Đây là tín hiệu hữu ích nhưng không đồng nghĩa hoàn toàn với flaky rate.

### 5.3. Ví dụ execution coverage

\[
ExecutionCoverage = \frac{\text{Expected logical test IDs đã started}}{\text{Expected required logical test IDs}} \times 100\%
\]

Test bị skip không được tính là started. Nếu expected set thay đổi, phải ghi version hoặc segment để tránh so sánh sai.

### 5.4. Ví dụ evidence completeness

\[
EvidenceCompleteness = \frac{\text{Execution có đủ artifact bắt buộc theo policy}}{\text{Execution thuộc population yêu cầu evidence}} \times 100\%
\]

Không tính số file artifact trên tổng số file. Một execution có 20 screenshot nhưng thiếu manifest hoặc test ID vẫn có thể không complete.

### 5.5. Ví dụ defect reopen rate

\[
ReopenRate = \frac{\text{Defect đã đóng rồi được mở lại trong cohort}}{\text{Defect đã đóng trong cohort}} \times 100\%
\]

Cần định nghĩa cohort theo thời điểm đóng hoặc release. Không chia số reopen trong tuần cho số defect đóng trong tuần nếu các ticket không thuộc cùng population.

### 5.6. Không thay đổi định nghĩa giữa trend

Nếu thay parser, test identity hoặc cách tính mẫu số, tạo version mới cho metric. Ghi chú điểm chuyển đổi và tránh nối hai chuỗi dữ liệu như thể chúng hoàn toàn tương đương.

## 6. Xây baseline có thể so sánh

Baseline là mốc tham chiếu để biết metric hiện tại có thay đổi đáng kể hay không.

### 6.1. Chọn giai đoạn baseline

Có thể lấy:

- 4-8 tuần gần nhất với quy trình ổn định.
- Một số lượng run đủ lớn.
- Các release tương đương.
- Một giai đoạn sau khi đã sửa instrumentation.

Không lấy một run thành công duy nhất làm baseline cho pipeline có biến động lớn.

### 6.2. Loại trừ có lý do, không xóa dữ liệu bất lợi

Có thể loại sự kiện đặc biệt khỏi baseline nếu chúng không đại diện cho vận hành thông thường, nhưng phải giữ dữ liệu gốc và ghi lý do:

- Migration hạ tầng lớn.
- Runner outage đã được xác nhận.
- Test suite được mở rộng đáng kể.
- Instrumentation lỗi.
- Release freeze hoặc lịch chạy khác thường.

Không loại failure chỉ vì nó làm metric xấu đi.

### 6.3. Baseline theo cohort

So sánh cùng loại run:

- Pull request với pull request.
- Nightly full regression với nightly full regression.
- Browser Chromium với Chromium.
- Integration suite với integration suite.
- Runner class tương đương.
- Release cùng mức scope.

Baseline tổng hợp có thể che một cohort đang suy giảm.

### 6.4. Ghi baseline card

| Trường | Ví dụ |
|---|---|
| Metric | p95 required pipeline duration |
| Baseline window | 6 tuần ổn định |
| Population | Main branch, full regression |
| Baseline value | 24 phút |
| Variation | 20-29 phút |
| Source | CI run metadata |
| Exclusions | Runner migration tuần 2, ghi chú riêng |
| Owner | Test infrastructure |
| Last reviewed | Ngày review gần nhất |

## 7. Chọn cửa sổ thời gian và cách tổng hợp

Cửa sổ thời gian ảnh hưởng trực tiếp tới cách đọc trend.

### 7.1. Theo run

Phù hợp với pipeline chạy thường xuyên và có số lượng run đủ lớn. Nên phân biệt PR, nightly, release và rerun.

### 7.2. Theo ngày hoặc tuần

Phù hợp với xu hướng vận hành và defect. Cần lưu ý số run mỗi ngày có thể khác nhau; trung bình theo ngày có thể bị ảnh hưởng bởi ngày ít traffic.

### 7.3. Rolling window

Rolling window như 7 ngày hoặc 20 run giúp giảm nhiễu ngắn hạn. Ghi rõ metric là rolling average, rolling median hay percentile.

### 7.4. Median và percentile

- Median/p50 cho giá trị điển hình, ít bị ảnh hưởng bởi outlier.
- p90/p95 cho tail behavior.
- p99 hữu ích khi có nhiều quan sát và tail thực sự quan trọng.
- Mean hữu ích cho tổng chi phí hoặc workload nhưng dễ bị outlier kéo lệch.

Không dùng p99 trên population quá nhỏ rồi diễn giải như một xu hướng ổn định.

### 7.5. Không gộp các run có scope khác nhau

Một full regression 90 phút và một PR smoke suite 8 phút không nên gộp thành một pipeline duration trend. Tạo series riêng theo workflow và scope.

## 8. Phân biệt trend, noise và seasonality

Không phải mọi thay đổi đều là tín hiệu cần hành động.

### 8.1. Trend tăng/giảm

Trend là hướng thay đổi kéo dài qua nhiều điểm dữ liệu. Ví dụ p95 duration tăng dần qua 6 tuần dù số test và runner class không đổi.

### 8.2. Noise

Noise là dao động ngắn hạn do tải, network, scheduler hoặc số lượng test thay đổi. Dùng rolling window hoặc median để nhìn xu hướng chung.

### 8.3. Seasonality

Một số pipeline chạy nặng hơn vào đầu tuần hoặc trước release. So sánh cùng ngày/loại run nếu lịch vận hành có tính chu kỳ.

### 8.4. Change point

Một bước nhảy đột ngột sau khi đổi runner image, framework version hoặc test selection có thể là change point. Đánh dấu release/deployment/config change trên chart để liên kết sự kiện với biến động.

### 8.5. Quy tắc kiểm tra trước khi kết luận

Trước khi gọi là trend, kiểm tra:

- Có đủ số điểm dữ liệu không?
- Population có ổn định không?
- Công thức có thay đổi không?
- Có thay đổi instrumentation không?
- Có event lớn trùng thời điểm không?
- Tín hiệu có lặp lại ở cohort liên quan không?
- Mức thay đổi có đủ lớn để tác động quyết định không?

## 9. Phân đoạn dữ liệu để tìm nơi phát sinh vấn đề

Metric tổng thể cho biết có vấn đề nhưng thường không cho biết vấn đề ở đâu.

### 9.1. Phân đoạn theo test layer

Tách unit, component, integration, API, UI/E2E, performance và security. Nếu p95 tăng chủ yếu ở UI suite, tối ưu database test có thể không giúp.

### 9.2. Phân đoạn theo module hoặc domain

Nhóm theo checkout, payment, identity, order, inventory hoặc service owner. Tránh dùng tên folder không ổn định làm dimension duy nhất; nên có module ID rõ.

### 9.3. Phân đoạn theo môi trường và runner

So sánh:

- Runner image/version.
- CPU/RAM class.
- Container pool.
- Region.
- Browser/device.
- Database version.
- Dependency mode (real/mock).

Một runner pool có failure rate cao hơn có thể chỉ ra vấn đề hạ tầng cục bộ.

### 9.4. Phân đoạn theo thời điểm và trigger

Phân biệt PR, nightly, release, manual rerun, scheduled scan và post-deploy validation. Cùng một test có thể có hành vi khác do concurrency hoặc dữ liệu.

### 9.5. Phân đoạn theo failure category

Tách assertion failure, timeout, environment, test data, setup/teardown, discovery, report, infrastructure và unknown. Nếu phần unknown lớn, hành động đầu tiên có thể là cải thiện classification thay vì sửa test.

### 9.6. Tránh phân đoạn quá nhỏ

Phân đoạn quá nhiều tạo cohort chỉ có vài quan sát. Ghi sample size và tránh kết luận mạnh từ nhóm quá nhỏ. Dùng drill-down khi có tín hiệu, không tạo hàng trăm dashboard mặc định.

## 10. Kết hợp leading và lagging indicators

Lagging indicator phản ánh kết quả đã xảy ra. Leading indicator báo hiệu vấn đề có thể xảy ra trước khi outcome xấu xuất hiện.

| Mục tiêu | Leading indicators | Lagging indicators |
|---|---|---|
| Giảm flaky test | Retry trend, timing variance, shared-resource contention | Flaky rate, false failure |
| Giảm defect escape | Critical scenario execution, requirement coverage, test selection gaps | Production defect count/severity |
| Tăng CI reliability | Runner health, queue wait, setup failure | Pipeline failure/incomplete rate |
| Cải thiện evidence | Capture hook success, manifest validation | Evidence completeness, time to reproduce |
| Tăng tốc feedback | Queue time, shard imbalance, slow-test tail | p95 pipeline duration |
| Giảm defect aging | Ready-for-retest queue, owner assignment delay | Time to verify, time to close |

### 10.1. Leading indicator không phải bằng chứng outcome

Tăng số test được chọn không chứng minh defect escape giảm. Cần theo dõi cả outcome sau release và quality of coverage.

### 10.2. Lagging indicator thường tới muộn

Defect production có thể chỉ xuất hiện sau nhiều tuần. Trong thời gian đó, leading indicators giúp phát hiện lỗ hổng sớm nhưng cần tránh kết luận quá chắc.

### 10.3. Dùng cặp metric để cân bằng

Ví dụ, giảm p95 pipeline duration đi kèm execution coverage ổn định và defect escape không tăng. Nếu duration giảm nhưng expected test IDs bị thiếu, đó không phải cải tiến tốt.

## 11. Đọc các xu hướng metric quan trọng

Phần này đưa ra cách diễn giải và hành động có thể xem xét cho những nhóm metric phổ biến trong vận hành test.

### 11.1. Flaky test rate tăng

Dấu hiệu:

- Số logical test có outcome không nhất quán tăng.
- Retry recovery tăng.
- Failure tập trung ở test UI hoặc test dùng shared data.
- Cùng test fail trên một runner hoặc thời điểm cụ thể.

Hành động có thể:

- Xác định top test IDs theo số lần flaky.
- Lưu attempt history và trace.
- Kiểm tra sleep cố định, polling, clock, network và shared state.
- Chạy test lặp trong điều kiện có kiểm soát.
- Sửa nguyên nhân rồi giảm quarantine theo từng đợt.

Không tăng retry limit để làm pipeline xanh mà không theo dõi first-attempt failure.

### 11.2. p95 pipeline duration tăng

Dấu hiệu:

- Queue wait tăng.
- Một shard kéo dài hơn phần còn lại.
- Test setup/teardown chiếm nhiều thời gian.
- Số test tăng nhưng duration tăng nhanh hơn.
- Dependency chậm hoặc runner bão hòa.

Hành động có thể:

- Phân rã queue, setup, execution, upload và gate time.
- Tối ưu slowest tests trước.
- Cân bằng shard theo historical duration.
- Loại bỏ wait/polling không cần thiết.
- Tăng runner capacity nếu có evidence saturation.
- Giữ required test scope và guardrail coverage.

### 11.3. Skip rate tăng

Dấu hiệu:

- Một nhóm test bị skip sau thay đổi tag/filter.
- Skip reason tập trung ở environment precondition.
- Quarantine tăng nhưng không có expiry.
- Critical test bị skip.

Hành động có thể:

- So expected IDs với discovered/selected.
- Kiểm tra allowlist và expiry.
- Khôi phục dependency/test data.
- Bổ sung gate chặn all-skipped hoặc critical skip.
- Chuyển test quarantine về owner backlog.

Không xem skip rate thấp là tốt nếu nhóm đang chuyển test khó sang disabled.

### 11.4. Defect reopen rate tăng

Dấu hiệu:

- Retest không tái hiện đúng môi trường ban đầu.
- Fix chỉ xử lý symptom.
- Regression scope không bao phủ consumer.
- Closure thiếu evidence hoặc expected behavior mơ hồ.

Hành động có thể:

- Review mẫu defect reopened theo root cause.
- Bổ sung retest precondition và build traceability.
- Cải thiện closure checklist.
- Thêm regression test tại layer phù hợp.
- Yêu cầu independent verification cho nhóm defect nghiêm trọng.

### 11.5. Evidence completeness giảm

Dấu hiệu:

- Report thiếu ở một số shard.
- Screenshot/trace không flush trước teardown.
- Manifest không có test ID hoặc attempt.
- Artifact upload fail sau runner termination.

Hành động có thể:

- Kiểm tra capture hook và artifact upload condition.
- Tạo manifest trước execution.
- Upload report trong always/finally path.
- Kiểm tra artifact tồn tại và parse được.
- Tách test outcome khỏi evidence collection outcome.

### 11.6. Environment failure tăng

Dấu hiệu:

- Setup/readiness failure tăng.
- Nhiều suite fail cùng thời điểm.
- Failure tập trung ở một runner pool hoặc dependency.
- Cleanup failure làm resource tồn đọng.

Hành động có thể:

- Correlate theo runner, environment và dependency.
- Thêm readiness/health check có timeout.
- Cô lập namespace/resource theo run.
- Tăng observability của provisioning.
- Sửa cleanup và resource quota.

### 11.7. Defect escape tăng

Dấu hiệu:

- Defect production tập trung ở behavior chưa có regression.
- Test selection bỏ qua module thay đổi.
- Contract/integration test thiếu.
- Severity cao dù test count tăng.

Hành động có thể:

- Phân loại escaped defect theo root cause và layer.
- Mapping defect tới requirement/test gap.
- Bổ sung test ở layer phát hiện sớm nhất nhưng vẫn có fidelity phù hợp.
- Cập nhật impact analysis/test selection.
- Kiểm tra liệu test mới có assertion thực sự phát hiện lỗi.

## 12. Tìm nguyên nhân từ trend

Không chọn hành động chỉ dựa trên tương quan. Cần tìm evidence giải thích cơ chế.

### 12.1. Bắt đầu từ nơi metric thay đổi

Tìm:

- Cohort nào đóng góp phần lớn biến động?
- Test IDs hoặc module nào nổi bật?
- Thời điểm bắt đầu thay đổi?
- Runner/environment nào bị ảnh hưởng?
- Có thay đổi source, framework, config hoặc dependency nào gần đó?

### 12.2. Dùng phân rã

Ví dụ pipeline duration có thể phân rã:

\[
T_{pipeline} = T_{queue} + T_{setup} + T_{execution} + T_{report} + T_{gate}
\]

Nếu p95 tăng do queue wait, tối ưu test code sẽ không giải quyết đúng nguyên nhân. Nếu execution tăng do một nhóm test chậm, hãy drill down vào nhóm đó.

### 12.3. Correlation không chứng minh causation

Nếu runner memory tăng cùng lúc flaky rate tăng, đó là một giả thuyết. Cần kiểm tra test có chạy trên runner đó không, thời điểm failure có trùng memory pressure không và liệu thay đổi memory có làm kết quả ổn định hơn.

### 12.4. Dùng timeline sự kiện

Đánh dấu:

- Commit/merge lớn.
- Framework/runner upgrade.
- Thay đổi test selection.
- Data migration.
- Dependency outage.
- Feature flag rollout.
- Thay đổi CI concurrency.
- Release freeze hoặc lịch test.

Timeline giúp khoanh vùng nguyên nhân nhưng không thay thế điều tra.

### 12.5. Phân tích Pareto

Sắp xếp test IDs, module hoặc failure category theo số lần xảy ra hoặc chi phí gây ra. Một nhóm nhỏ thường đóng góp phần lớn retry hoặc duration. Ưu tiên nơi có impact lớn và có thể sửa.

Không dùng Pareto để bỏ qua nhóm ít xảy ra nhưng có severity cao, chẳng hạn test bảo mật critical.

## 13. Ưu tiên cơ hội cải tiến

Không thể cải thiện mọi metric cùng lúc. Chọn việc theo impact, confidence, effort và risk.

### 13.1. Bốn chiều ưu tiên

- **Impact:** mức cải thiện kỳ vọng đối với outcome.
- **Confidence:** mức độ chắc chắn rằng nguyên nhân đã được hiểu.
- **Effort:** thời gian và nguồn lực cần thiết.
- **Risk:** nguy cơ gây tác dụng phụ hoặc giảm coverage.

### 13.2. Ma trận tham khảo

| Cơ hội | Impact | Confidence | Effort | Ưu tiên gợi ý |
|---|---|---|---|---|
| Sửa 5 UI test flaky chiếm nhiều retry | Cao | Cao | Trung bình | Cao |
| Tăng runner size khi chưa đo saturation | Trung bình | Thấp | Cao | Thấp tới khi có evidence |
| Sửa filter làm thiếu critical test | Rất cao | Cao | Thấp | Khẩn cấp |
| Tối ưu một test hiếm chạy hàng tháng | Thấp | Cao | Trung bình | Thấp |
| Bổ sung correlation ID cho integration suite | Cao | Cao | Trung bình | Cao |

### 13.3. Score không thay thế judgment

Có thể dùng score đơn giản để sắp xếp, nhưng các risk bắt buộc như missing security test hoặc all-skipped pipeline cần xử lý theo policy, không phụ thuộc điểm ưu tiên trung bình.

### 13.4. Chọn một vấn đề có owner rõ

Một action không có owner hoặc không có quyền tác động thường không tiến triển. Nếu nguyên nhân thuộc platform team, chuyển action tới đúng owner và giữ liên kết với metric của test team.

## 14. Chuyển metric thành hypothesis và action

Một metric chỉ trở thành cải tiến khi được chuyển thành một giả thuyết có thể kiểm chứng.

### 14.1. Cấu trúc hypothesis

Có thể dùng mẫu:

> Vì [evidence/nguyên nhân giả định], nếu chúng ta [can thiệp cụ thể] cho [population], thì [metric outcome] sẽ thay đổi từ [baseline] tới [target] trong [time window], trong khi [guardrail] không xấu đi.

Ví dụ:

> Vì 60% retry của UI suite đến từ 8 test dùng shared customer account, nếu cấp account riêng theo test worker và reset state sau mỗi test, flaky rate của nhóm này sẽ giảm từ 9% xuống dưới 3% trong 3 tuần, trong khi execution coverage và p95 duration không xấu đi.

### 14.2. Action cần cụ thể

Một action nên mô tả:

- Thay đổi nào sẽ được thực hiện.
- Phạm vi test/service/environment.
- Owner.
- Deadline.
- Dependency.
- Evidence cần tạo.
- Metric dùng để xác minh.
- Guardrail.
- Điều kiện rollback hoặc dừng.

“Cải thiện flaky test” là mục tiêu, chưa phải action. “Tách customer fixture theo worker cho 8 test IDs và loại bỏ shared mutable account” là action có thể review.

### 14.3. Chọn target có căn cứ

Target có thể dựa trên:

- Baseline lịch sử.
- Service level objective nội bộ.
- Release requirement.
- Khả năng kỹ thuật đã đo.
- Mức giảm đủ tạo tác động vận hành.

Không chọn target chỉ vì số tròn hoặc vì muốn dashboard xanh.

### 14.4. Chia action lớn thành bước

Nếu cần thay đổi framework, fixture, CI config và test inventory, tách thành work items theo dependency. Đo metric sau từng bước để biết can thiệp nào tạo hiệu quả.

## 15. Thiết kế improvement experiment

Thử nghiệm cải tiến giúp xác định thay đổi có thực sự tạo ra kết quả mong muốn không.

### 15.1. Ghi baseline trước can thiệp

Lưu:

- Metric definition/version.
- Population và cohort.
- Baseline window.
- Baseline value và variation.
- Guardrail hiện tại.
- Known confounders.

### 15.2. Chọn phạm vi thử nghiệm

Có thể thử trên:

- Một module.
- Một nhóm test IDs.
- Một runner pool.
- Một shard.
- Một workflow.
- Một release candidate.

Thử nghiệm nhỏ giúp giảm blast radius và dễ rollback.

### 15.3. Giữ điều kiện so sánh tương đương

Khi có thể, giữ ổn định commit mix, runner class, test selection, workload, environment và time window. Nếu có thay đổi khác đồng thời, ghi lại để tránh gán nhầm tác động.

### 15.4. Đặt guardrail trước khi bắt đầu

Ví dụ với tối ưu pipeline:

- Execution coverage không giảm.
- Critical test IDs vẫn được chạy.
- All-skipped rate bằng 0.
- Defect escape không tăng.
- Evidence completeness giữ trên target.

Nếu guardrail vi phạm, dừng hoặc rollback dù metric chính được cải thiện.

### 15.5. Định nghĩa kết quả trước

Một experiment có thể kết thúc là:

- Successful: đạt target và guardrails.
- Partially successful: cải thiện một phần nhưng chưa đạt target.
- Inconclusive: sample size hoặc điều kiện chưa đủ.
- Failed: không cải thiện hoặc guardrail bị vi phạm.
- Rolled back: tác dụng phụ vượt ngưỡng.

Không đổi target sau khi đã nhìn kết quả để biến experiment thành successful.

## 16. Ví dụ: chọn hành động từ xu hướng flaky test

Giả sử nhóm theo dõi 4 tuần trên cùng một cohort UI regression. Population là các logical test có ít nhất hai lần chạy so sánh được trong tuần.

| Tuần | Test có kết quả không nhất quán | Test đủ điều kiện so sánh | Flaky rate |
|---|---:|---:|---:|
| W1 | 8 | 180 | 4,4% |
| W2 | 11 | 182 | 6,0% |
| W3 | 14 | 184 | 7,6% |
| W4 | 15 | 185 | 8,1% |

### 16.1. Diễn giải

Flaky rate tăng qua bốn tuần. Trước khi kết luận, nhóm xác nhận metric definition và cohort không đổi, test IDs được nhận diện ổn định và số test đủ điều kiện so sánh tương đương.

### 16.2. Drill down

Phân tích failure history cho thấy 9 trong 15 test không nhất quán sử dụng chung một customer fixture. Các failure thường xuất hiện khi chạy parallel và có log về trạng thái account thay đổi giữa test.

Đây là evidence hỗ trợ giả thuyết shared state, nhưng cần xác nhận bằng reproduction hoặc thử nghiệm cách ly.

### 16.3. Hypothesis và action

- Hypothesis: shared customer account bị cập nhật đồng thời làm test UI có outcome không ổn định.
- Action: cấp account/namespace riêng cho mỗi test worker; cleanup sau test; giữ test IDs và workload không đổi.
- Owner: UI test owner.
- Target: flaky rate của 9 test dưới 2% trong 2 tuần.
- Guardrail: execution coverage, p95 duration và defect detection không giảm.

### 16.4. Đánh giá sau thay đổi

So sánh cùng cohort và cùng định nghĩa. Nếu flaky rate giảm nhưng test duration tăng đáng kể, cần đánh giá trade-off. Nếu rate không đổi, quay lại phân tích timing, network hoặc browser state thay vì tiếp tục mở rộng fixture isolation không có evidence.

## 17. Ví dụ: chọn hành động từ xu hướng pipeline chậm

Giả sử p95 duration của nightly regression tăng từ 22 lên 34 phút trong một tháng.

### 17.1. Phân rã thời gian

| Thành phần | Baseline | Hiện tại |
|---|---:|---:|
| Queue wait | 2 phút | 3 phút |
| Environment setup | 3 phút | 4 phút |
| Test execution | 14 phút | 24 phút |
| Report/upload/gate | 3 phút | 3 phút |
| Tổng | 22 phút | 34 phút |

Phần tăng chủ yếu nằm ở test execution. Queue và setup chỉ tăng nhẹ.

### 17.2. Drill down

Theo shard:

- Shard 1-3 giữ quanh 13-16 phút.
- Shard 4 tăng lên 24 phút.
- Shard 4 nhận một nhóm UI test mới có video recording và polling dài.

### 17.3. Hành động

- Đo duration từng test trong shard 4.
- Thay fixed sleep bằng condition-based wait nếu phù hợp.
- Chuyển video capture sang on-failure nếu policy cho phép.
- Cân bằng lại shard dựa trên historical duration.
- Giữ nguyên required test IDs và evidence bắt buộc.

### 17.4. Guardrail

Theo dõi execution coverage, UI failure rate, evidence completeness và p95. Không loại test chậm khỏi suite chỉ để giảm duration nếu chúng vẫn là required coverage.

## 18. Ví dụ: evidence completeness giảm

Giả sử evidence completeness của integration suite giảm từ 98% xuống 86% sau khi CI runner image được nâng cấp.

### 18.1. Xác định pattern

Phân đoạn cho thấy thiếu service log ở các job dùng container mới; test result vẫn có nhưng artifact collector không còn tìm thấy thư mục log cũ.

### 18.2. Hypothesis

Runner image mới thay đổi working directory hoặc output path, khiến collector đọc sai vị trí.

### 18.3. Action

- Xác minh đường dẫn thực tế từ job log.
- Cập nhật artifact path trong collector.
- Thêm validation manifest và file existence.
- Tạo negative test để collector fail khi report bắt buộc missing.
- Chạy thử trên một shard trước khi rollout toàn suite.

### 18.4. Xác minh

Evidence completeness cần trở lại target; artifact validity và upload success phải cùng đạt. Không chỉ đếm số file đã upload vì collector có thể upload file sai hoặc rỗng.

## 19. Dashboard và annotation phục vụ quyết định

Dashboard nên giúp người đọc đi từ outcome tới nguyên nhân và action.

### 19.1. Trang tổng quan

Nên hiển thị:

- Outcome cần cải thiện.
- Metric chính và target.
- Trend theo thời gian.
- Baseline và threshold.
- Sample size.
- Guardrail.
- Top cohort đóng góp biến động.
- Action đang mở và owner.

### 19.2. Drill-down

Từ metric tổng thể, người đọc cần mở được:

- Module/test layer.
- Test IDs hoặc failure category.
- Runner/environment.
- Run ID/build/commit.
- Evidence và defect liên quan.
- Action/experiment đã triển khai.

### 19.3. Annotation

Đánh dấu các sự kiện:

- Framework upgrade.
- Runner migration.
- Test selection change.
- Test data refresh.
- Dependency outage.
- Feature rollout.
- Thay đổi concurrency.
- Bắt đầu/kết thúc improvement experiment.

Không đọc chart mà thiếu lịch sử thay đổi quan trọng.

### 19.4. Hiển thị sample size và data freshness

Mỗi chart cần cho biết số run/test được tính và thời điểm cập nhật gần nhất. Metric stale hoặc có sample nhỏ cần cảnh báo để tránh quyết định từ dữ liệu thiếu.

### 19.5. Dashboard không thay thế action register

Chart cho biết xu hướng; action register cho biết ai đang làm gì, tới khi nào và kết quả được xác minh ra sao. Hai phần nên liên kết nhưng có mục đích riêng.

## 20. Threshold, target và guardrail

Ba khái niệm này không nên dùng lẫn nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Baseline | Mức tham chiếu lịch sử | p95 hiện tại ổn định quanh 24 phút |
| Threshold | Ngưỡng kích hoạt điều tra/cảnh báo | p95 vượt 30 phút trong 3 run liên tiếp |
| Target | Kết quả mong muốn sau cải tiến | p95 dưới 25 phút |
| Guardrail | Điều kiện không được xấu đi | Execution coverage không giảm |

### 20.1. Đặt threshold theo dữ liệu

Có thể dùng percentile lịch sử, control limit hoặc SLO. Tránh đặt threshold tùy ý mà không xem variation tự nhiên.

### 20.2. Phân biệt warning và blocking

Không phải mọi metric vượt threshold đều phải block pipeline. Một số chỉ cần tạo alert hoặc action item; một số khác như no-discovery, all-skipped hoặc thiếu critical test phải block theo policy.

### 20.3. Hysteresis và nhiều lần vi phạm

Để tránh alert nhấp nháy do một điểm bất thường, có thể yêu cầu threshold bị vượt trong nhiều run hoặc dùng rolling window. Với sự cố critical, không chờ đủ nhiều điểm mới hành động.

### 20.4. Target có thể thay đổi nhưng phải có lịch sử

Khi suite, workload hoặc SLO thay đổi, target có thể cần điều chỉnh. Ghi version, lý do, owner và thời điểm hiệu lực để trend không bị diễn giải sai.

## 21. Review cadence và quản lý action

Metric cần được xem xét theo nhịp vận hành phù hợp.

### 21.1. Sau mỗi run

Tự động kiểm tra:

- Required test execution.
- All-skipped/no-discovery.
- Report missing.
- Critical failure.
- Environment outage.
- Gate result.

Đây là kiểm soát tức thời, không cần đợi buổi review tuần.

### 21.2. Hàng tuần

Team review:

- Trend flaky và retry.
- Slowest tests và p95 duration.
- Evidence completeness.
- Environment/setup failures.
- Defect aging và reopen.
- Action/experiment đang mở.

Chọn một số ít action có impact cao.

### 21.3. Theo release

Review:

- Risk/requirement coverage.
- Escaped defects.
- Regression effectiveness.
- Accepted limitations.
- Quarantine aging.
- Residual risk và release decision.

### 21.4. Action register

| Trường | Nội dung |
|---|---|
| Action ID | Định danh |
| Metric/signal | Trend dẫn tới action |
| Evidence | Run/chart/defect IDs |
| Hypothesis | Nguyên nhân giả định |
| Action | Thay đổi cụ thể |
| Owner | Người chịu trách nhiệm |
| Due date | Hạn hoàn thành |
| Target | Metric cần đạt |
| Guardrail | Điều kiện không được xấu đi |
| Status | Proposed/active/blocked/done |
| Verification | Kết quả sau can thiệp |
| Decision | Adopt/adjust/rollback |

### 21.5. Không đóng action chỉ vì đã merge code

Action chỉ hoàn tất khi đã triển khai, metric được đo lại trong cửa sổ phù hợp và kết quả được ghi nhận. Nếu chưa đủ sample, trạng thái là awaiting evidence hoặc inconclusive.

## 22. Tránh gaming metric và hành động sai lệch

Khi metric trở thành mục tiêu, nhóm có thể vô tình tối ưu con số thay vì cải thiện chất lượng.

### 22.1. Pass rate tăng bằng cách bỏ test

Nếu skip hoặc quarantine tăng, pass rate có thể đẹp hơn dù coverage giảm. Luôn đọc pass rate cùng expected, started, skipped và critical ID coverage.

### 22.2. Duration giảm bằng cách giảm scope

Giảm số test có thể rút ngắn pipeline. Theo dõi execution coverage, test selection manifest và defect escape để phát hiện scope bị thu hẹp.

### 22.3. Defect đóng nhanh bằng cách đổi disposition

Nếu deferred hoặc won't-fix được tính như fixed, time-to-close sẽ đẹp giả tạo. Báo cáo theo disposition và giữ riêng fixed-and-verified.

### 22.4. Flaky rate giảm bằng cách quarantine

Quarantine có thể là biện pháp tạm thời, nhưng cần theo dõi quarantined test count, age, owner và criticality. Không xóa test khỏi denominator mà không ghi policy.

### 22.5. Evidence completeness tăng bằng file rỗng

Chỉ kiểm tra artifact existence sẽ bị đánh lừa bởi file rỗng hoặc report không parse được. Kiểm tra schema, content, metadata và liên kết với run/test ID.

### 22.6. Tối ưu metric bằng một metric đối trọng

Dùng guardrail để phát hiện trade-off. Ví dụ duration giảm nhưng coverage không giảm, evidence completeness không giảm và defect escape không tăng.

## 23. Chất lượng dữ liệu metric

Quyết định tốt cần dữ liệu đúng và nhất quán.

### 23.1. Nguồn dữ liệu

Các nguồn thường gặp:

- Test framework reports.
- CI job/run metadata.
- Artifact manifests.
- Defect tracker.
- Test management inventory.
- Observability/logging.
- Runner and environment telemetry.
- Release/deployment records.

Ghi source of truth cho từng metric và cách xử lý dữ liệu thiếu.

### 23.2. Identity và deduplication

Dùng run ID, logical test ID, attempt, shard, commit và environment để tránh đếm trùng. Không dùng display name đơn lẻ nếu parameterized test có nhiều invocation.

### 23.3. Late-arriving data

Report hoặc defect link có thể đến muộn. Dashboard cần xác định thời điểm dữ liệu được chốt và cách cập nhật lại kỳ đã qua.

### 23.4. Missing data không phải zero

Nếu report không upload, metric không có dữ liệu hoặc run incomplete. Không thay giá trị missing bằng 0 vì có thể làm trend trông tốt hơn.

### 23.5. Thay đổi instrumentation

Khi parser, framework hoặc event schema thay đổi:

- Version hóa metric definition.
- Chạy song song parser cũ/mới nếu cần.
- Đối chiếu sai lệch.
- Ghi annotation trên dashboard.
- Xác định điểm bắt đầu chuỗi dữ liệu mới.

## 24. Ví dụ action plan hoàn chỉnh

Giả sử mục tiêu là giảm thời gian điều tra flaky UI test.

### 24.1. Signal

Trong 4 tuần, retry recovery rate tăng từ 3% lên 8%. Phần lớn failure thuộc checkout UI và không có trace ở attempt đầu.

### 24.2. Phân tích

- 70% retry recovery của cohort đến từ 6 test.
- Các test chạy trên cùng browser worker pool.
- Attempt đầu thiếu network trace vì capture chỉ bật sau retry.
- Failure thường có timeout ở bước chờ cập nhật order.

### 24.3. Hypothesis

Nếu bật trace on-first-failure cho 6 test và thay fixed sleep bằng condition-based wait, nhóm sẽ giảm retry recovery và rút ngắn thời gian điều tra mà không làm tăng p95 duration đáng kể.

### 24.4. Action register

| Action | Owner | Hạn | Kết quả mong muốn |
|---|---|---|---|
| Bật trace khi first failure | UI automation owner | Tuần 1 | Evidence đầy đủ cho attempt đầu |
| Thay fixed sleep ở 6 test | Feature test owner | Tuần 2 | Giảm timing-related failure |
| Chạy repeated test trong runner pool tương đương | CI owner | Tuần 2 | Xác nhận mức ổn định |
| Review metric và guardrail | QA lead | Tuần 4 | Quyết định adopt/adjust |

### 24.5. Guardrail và kết quả

Guardrail gồm execution coverage, critical scenario coverage, p95 duration và evidence completeness. Sau 4 tuần, so sánh cùng cohort, cùng test IDs và cùng runner class. Nếu evidence completeness tăng nhưng flaky rate không giảm, chỉ kết luận phần capture đã cải thiện; không tuyên bố timing issue đã được giải quyết.

## 25. Template metric decision và improvement action

Có thể dùng mẫu sau cho mỗi cơ hội cải tiến:

~~~markdown
## Improvement decision: IMP-___

- Outcome cần cải thiện:
- Metric chính:
- Metric definition/version:
- Baseline window và cohort:
- Baseline value/variation:
- Trend và thời điểm bắt đầu:
- Sample size/data freshness:
- Segmentation đã kiểm tra:
- Evidence và liên kết run/defect:
- Nguyên nhân đã xác nhận:
- Hypothesis:
- Action cụ thể:
- Population/phạm vi áp dụng:
- Owner:
- Due date:
- Target:
- Guardrails:
- Experiment window:
- Kết quả sau can thiệp:
- Tác dụng phụ/giới hạn:
- Decision: adopt / adjust / rollback / inconclusive
- Follow-up:
~~~

### 25.1. Ví dụ ghi một quyết định ngắn

~~~yaml
action_id: IMP-017
outcome: reduce_ui_flakiness
metric: flaky_test_rate
baseline:
  window: "4 weeks"
  value: "8.1%"
cohort:
  suite: checkout-ui
  runner_pool: linux-browser-v3
hypothesis: "Shared customer state causes parallel-only failures"
action: "Allocate isolated customer fixture per worker"
owner: ui-test-owner
target: "< 3% within 3 weeks"
guardrails:
  - "execution coverage unchanged"
  - "p95 duration increase below 5%"
  - "critical test IDs remain required"
verification:
  window: "3 weeks after rollout"
  compare_same_cohort: true
status: proposed
~~~

Ví dụ này dùng dữ liệu giả lập. Target cần được duyệt dựa trên baseline và năng lực thực tế; không copy nguyên xi cho suite khác.

## 26. Checklist dùng trend để chọn hành động

### Metric và baseline

- [ ] Outcome cần cải thiện được mô tả rõ.
- [ ] Metric chính và guardrail được chọn.
- [ ] Công thức, numerator, denominator và population được định nghĩa.
- [ ] Baseline có đủ dữ liệu và cùng cohort.
- [ ] Cửa sổ thời gian và cách tổng hợp được ghi.
- [ ] Sample size và data freshness được hiển thị.
- [ ] Thay đổi instrumentation được annotation.

### Phân tích trend

- [ ] Đã phân biệt trend với noise/seasonality.
- [ ] Đã phân đoạn theo test layer/module/runner/failure category.
- [ ] Đã kiểm tra các thay đổi gần thời điểm metric dịch chuyển.
- [ ] Đã kết hợp leading và lagging indicators.
- [ ] Missing data không bị coi là zero.
- [ ] Correlation chưa bị diễn giải thành causation.

### Action và experiment

- [ ] Hypothesis gắn với evidence.
- [ ] Action cụ thể, có owner và deadline.
- [ ] Target có căn cứ từ baseline/SLO.
- [ ] Guardrail bảo vệ coverage, reliability và defect detection.
- [ ] Phạm vi thử nghiệm và rollback condition rõ.
- [ ] Kết quả được đo lại trên cohort tương đương.
- [ ] Action chỉ đóng khi có verification evidence.

### Governance và học hỏi

- [ ] Action register liên kết metric, run và defect.
- [ ] Metric definition có version.
- [ ] Dashboard có annotation và drill-down.
- [ ] Không tối ưu metric bằng cách bỏ test hoặc đổi denominator.
- [ ] Kết quả successful/partial/inconclusive/failed được ghi rõ.
- [ ] Cải tiến hiệu quả được chuẩn hóa và chia sẻ với owner liên quan.

## 27. Nguyên tắc vận hành cần ghi nhớ

- Bắt đầu từ outcome cần cải thiện, không bắt đầu từ số liệu dễ đo.
- Đọc trend qua nhiều điểm dữ liệu và cohort có thể so sánh.
- Định nghĩa metric, mẫu số, source và owner trước khi đặt target.
- Dùng leading indicators để phát hiện sớm và lagging indicators để xác minh outcome.
- Phân đoạn dữ liệu trước khi chọn nguyên nhân.
- Correlation là manh mối; cần evidence về cơ chế gây ra biến động.
- Ưu tiên action theo impact, confidence, effort và risk.
- Mỗi action cần hypothesis, owner, deadline, target và guardrail.
- Đo baseline trước và xác minh sau can thiệp.
- Không đánh đổi execution coverage, evidence hoặc defect detection để làm đẹp một metric.
- Missing data phải được thể hiện là missing/incomplete, không phải zero.
- Chỉ chuẩn hóa cải tiến sau khi kết quả được xác minh trong cohort phù hợp.

Xu hướng chỉ số có giá trị khi nó thay đổi được một quyết định vận hành. Khi nhóm định nghĩa metric nhất quán, đọc trend theo đúng bối cảnh, tìm nguyên nhân bằng evidence và gắn mỗi can thiệp với owner cùng tiêu chí xác minh, việc cải tiến test operations trở thành một vòng lặp có thể đo lường thay vì những hành động rời rạc dựa trên cảm giác.
