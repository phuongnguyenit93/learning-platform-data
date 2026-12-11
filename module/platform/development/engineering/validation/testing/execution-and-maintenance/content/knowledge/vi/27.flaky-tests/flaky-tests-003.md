# Đo tỷ lệ thất bại theo test và theo điều kiện thực thi

Một test có lúc pass, lúc fail không thể được đánh giá chỉ bằng trạng thái của lần chạy gần nhất. Để nhận biết test thất thường (flaky test), nhóm cần đo tần suất thất bại qua nhiều lần thực thi và xem lỗi tập trung ở test nào, runner nào, môi trường nào hoặc điều kiện nào. Nếu chỉ nhìn tỷ lệ pass chung của toàn suite, một nhóm test ổn định có thể che khuất một test thường xuyên lỗi; ngược lại, một runner có vấn đề có thể khiến nhiều test bị quy nhầm là lỗi sản phẩm.

Trong vận hành kiểm thử, tỷ lệ thất bại là một chỉ số cần có đơn vị đếm, mẫu số, phạm vi thời gian và quy tắc phân loại rõ ràng. Bài học này trình bày cách thu thập dữ liệu, tính tỷ lệ theo test và điều kiện thực thi, diễn giải độ bất định thống kê, nhận diện nguyên nhân có khả năng và chuyển số liệu thành hành động bảo trì test suite.

## 1. Phân biệt test thất bại và test thất thường

Một lần test fail chưa đủ để kết luận test flaky. Có thể đó là defect sản phẩm tái hiện ổn định, dữ liệu đầu vào sai, môi trường không sẵn sàng hoặc lỗi hạ tầng runner. Flaky test là test có kết quả thay đổi giữa các lần thực thi trong những điều kiện được xem là tương đương, hoặc có xác suất thất bại không ổn định do một yếu tố biến động.

Phân biệt các khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Test failure | Một lần thực thi không đạt assertion hoặc điều kiện mong đợi | API trả 500 thay vì 200 |
| Flaky test | Cùng test có kết quả không nhất quán qua các lần chạy tương đương | Cùng commit và dữ liệu, test lúc pass lúc timeout |
| Infrastructure failure | Runner hoặc hạ tầng không hoàn tất được test theo cách có thể đánh giá kết quả sản phẩm | Máy runner mất kết nối trước khi test bắt đầu |
| Product defect | Hành vi sản phẩm sai và có thể tái hiện theo điều kiện xác định | Một payload hợp lệ luôn làm API trả sai kết quả |
| Test environment issue | Điều kiện môi trường sai hoặc không ổn định làm sai lệch kết quả | Database test chưa sẵn sàng khi suite bắt đầu |

Một test có thể vừa flaky vừa phơi bày defect sản phẩm phụ thuộc timing. Vì vậy, không nên gắn nhãn flaky chỉ để loại lỗi khỏi báo cáo. Cần lưu bằng chứng và điều kiện của từng lần chạy để phân biệt hành vi không ổn định của test, sản phẩm và môi trường.

## 2. Xác định đơn vị đếm trước khi tính tỷ lệ

Trước khi tính, cần phân biệt **execution** và **attempt**:

- **Execution:** một test instance được chạy trong một ngữ cảnh xác định, chẳng hạn test ID, test run, commit, môi trường và bộ dữ liệu.
- **Attempt:** một lần runner thực sự thử execution đó. Retry hoặc rerun có thể tạo thêm attempt.

Ví dụ, một test được chạy lần đầu và fail, sau đó tự động retry và pass. Đó là một execution có hai attempts. Nếu coi hai attempt là hai execution độc lập, báo cáo sẽ phóng đại số lượt kiểm thử và làm sai mẫu số.

Các tỷ lệ thường dùng cần được đặt tên chính xác:

| Chỉ số | Công thức | Trả lời câu hỏi |
| --- | --- | --- |
| First-attempt failure rate | Số execution có attempt đầu thất bại / số execution có attempt đầu hoàn tất | Test thường fail ngay lần đầu đến mức nào? |
| Attempt failure rate | Số attempt thất bại / tổng attempt có kết quả pass hoặc fail | Bao nhiêu phần trăm lượt thử không đạt? |
| Final execution failure rate | Số execution có trạng thái cuối là failed / số execution có trạng thái cuối là pass hoặc fail | Sau retry theo chính sách, bao nhiêu execution vẫn thất bại? |
| Retry rate | Số execution cần ít nhất một retry / số execution có attempt đầu hoàn tất | Bao nhiêu execution cần chạy lại? |
| Flaky-test prevalence | Số test ID được xác nhận có kết quả không nhất quán / số test ID được đánh giá | Bao nhiêu test trong suite có dấu hiệu thất thường? |

Các tỷ lệ trên không thay thế nhau. Final execution failure rate có thể thấp dù first-attempt failure rate cao nếu retry thường xuyên làm test pass. Nếu chỉ báo cáo trạng thái cuối, nhóm có thể bỏ qua tín hiệu flaky quan trọng.

### Chọn mẫu số đúng

Một attempt chỉ được đưa vào mẫu số của tỷ lệ test pass/fail khi runner thực sự thực thi test và có kết quả đánh giá được. Cần phân loại riêng:

- `passed`: attempt hoàn tất và đạt.
- `failed`: attempt hoàn tất nhưng assertion hoặc hành vi không đạt.
- `infra_error`: runner hoặc hạ tầng làm attempt không thể được đánh giá.
- `cancelled`: bị hủy trước khi có kết quả cuối.
- `skipped` hoặc `not_run`: không được thực thi.
- `timed_out`: timeout khi test đang thực thi; cần phân biệt timeout do sản phẩm/test với timeout do runner bị mất khả năng hoạt động.

Không âm thầm đưa skipped, cancelled hoặc not-run vào nhóm pass. Không gộp infra error vào test failure nếu mục tiêu là đo độ ổn định của test trên sản phẩm; hãy báo cáo tỷ lệ lỗi hạ tầng riêng. Nếu timeout là hành vi sản phẩm đang được kiểm tra, giữ nó là test failure và ghi rõ tiêu chí timeout.

## 3. Đo tỷ lệ theo từng test

Với mỗi test ID, tổng hợp số execution, số attempt đầu thất bại, số retry, số execution cuối thất bại và thời gian quan sát. Giữ định danh ổn định giữa các lần đổi tên test để lịch sử không bị chia thành nhiều chuỗi dữ liệu.

Ví dụ dữ liệu của một test trong một khoảng thời gian:

| Chỉ số | Giá trị |
| --- | ---: |
| Executions có attempt đầu hoàn tất | 200 |
| Attempt đầu pass | 194 |
| Attempt đầu fail | 6 |
| Executions cần retry | 5 |
| Retry attempts | 5 |
| Retry pass | 5 |
| Execution cuối failed | 1 |
| Tổng attempts | 205 |

Từ dữ liệu này:

\[
FirstAttemptFailureRate = \frac{6}{200} \times 100\% = 3\%
\]

\[
AttemptFailureRate = \frac{6}{205} \times 100\% \approx 2.93\%
\]

\[
FinalExecutionFailureRate = \frac{1}{200} \times 100\% = 0.5\%
\]

\[
RetryRate = \frac{5}{200} \times 100\% = 2.5\%
\]

Nếu dashboard chỉ hiển thị final execution failure rate là 0,5%, nó bỏ qua việc 3% execution fail ngay lần đầu. Với mục tiêu phát hiện flaky test, first-attempt failure rate và retry rate là tín hiệu quan trọng hơn.

### Không chỉ xếp hạng theo tỷ lệ

Một test chạy 1 lần và fail có tỷ lệ 100%, nhưng chưa đủ dữ liệu để kết luận nó flaky. Một test chạy 2.000 lần và fail 20 lần có tỷ lệ 1%, nhưng có thể gây gián đoạn CI thường xuyên hơn. Khi xếp hạng test cần xem cả:

- Tỷ lệ thất bại.
- Số lần thực thi và số lần thất bại tuyệt đối.
- Số ngày hoặc thời gian quan sát.
- Tác động tới pipeline, release và thời gian điều tra.
- Độ tập trung theo môi trường, runner, shard hoặc dữ liệu.

Một dashboard hữu ích có thể sắp xếp theo số lần fail, tỷ lệ fail và thời gian CI bị mất, thay vì chỉ một thứ hạng duy nhất.

## 4. Đo tỷ lệ theo điều kiện thực thi

Tỷ lệ theo test ID cho biết test nào có vấn đề; phân đoạn theo điều kiện giúp tìm yếu tố liên quan. Mỗi lần chạy nên lưu các trường có thể giải thích kết quả:

| Nhóm điều kiện | Metadata nên ghi |
| --- | --- |
| Mã nguồn và artifact | Repository, commit SHA, branch, artifact digest, phiên bản test suite |
| Runner | Runner ID/class, CPU/RAM, image, hệ điều hành, phiên bản agent |
| Runtime và client | Runtime, browser, browser driver, framework và dependency version |
| Môi trường | Dev/staging/pre-production, region, cấu hình service và revision |
| Tải và song song | Shard ID, worker count, concurrency, queue wait, resource pressure |
| Dữ liệu | Dataset/snapshot revision, fixture ID, tenant, seed ngẫu nhiên |
| Thời gian | Timestamp, timezone, thời lượng, ngày/khung giờ chạy |
| Dependency | Service version, endpoint nội bộ, trạng thái health check và correlation ID |
| Retry | Attempt number, retry policy, trigger tự động/thủ công và lý do chạy lại |

Không cần lưu mọi trường trong mọi loại test. Chọn metadata có khả năng ảnh hưởng đến test và ghi nhất quán. Không lưu token, mật khẩu, dữ liệu cá nhân hoặc payload nhạy cảm để phục vụ phân tích tỷ lệ.

### Ví dụ phân đoạn theo runner

Giả sử cùng test ID được chạy trên hai nhóm runner:

| Nhóm runner | Executions | First-attempt failures | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Runner A | 80 | 5 | 6,25% |
| Runner B | 120 | 1 | 0,83% |
| Tổng | 200 | 6 | 3,00% |

Tỷ lệ chung 3% che khuất sự khác biệt lớn giữa hai nhóm. Đây là dấu hiệu cần điều tra runner A: image, CPU/RAM, tải, clock, network hoặc dependency. Tuy nhiên, sự khác biệt chưa chứng minh runner A là nguyên nhân. Có thể runner A được dùng vào khung giờ tải cao hoặc chạy một bộ dữ liệu khác. Cần kiểm tra các yếu tố này trước khi kết luận.

### Phân đoạn theo nhiều chiều

Có thể so sánh cùng một test theo:

- Runner image hoặc hệ điều hành.
- Browser/runtime version.
- Môi trường hoặc region.
- Chạy tuần tự so với chạy song song.
- Shard, worker count hoặc mức tải.
- Dataset, seed hoặc loại tài khoản.
- Khung giờ và phiên bản dependency.

Tránh tạo quá nhiều nhóm nhỏ khiến mỗi nhóm chỉ có một vài lần chạy. Chọn chiều dựa trên giả thuyết kỹ thuật và đủ dữ liệu để so sánh. Nếu nhiều điều kiện thay đổi cùng lúc, cần thiết kế lần chạy đối chứng để tách ảnh hưởng.

## 5. Độ bất định và kích thước mẫu

Tỷ lệ quan sát được là ước lượng từ số lần chạy, không phải xác suất thật đã biết chính xác. Với `k` lần thất bại trên `n` lần thử hợp lệ:

\[
\hat{p} = \frac{k}{n}
\]

Khi `n` nhỏ, một lần fail có thể làm tỷ lệ thay đổi mạnh. Vì vậy, nên hiển thị cả số đếm `k/n`, tỷ lệ phần trăm và khoảng tin cậy (confidence interval) nếu dùng số liệu để so sánh hoặc ra quyết định.

Với dữ liệu nhị thức, khoảng Wilson 95% là một lựa chọn thực tế, đặc biệt khi tỷ lệ gần 0 hoặc 1. Đặt `z = 1.96`, tâm và nửa độ rộng của khoảng là:

\[
Center = \frac{\hat{p}+\frac{z^2}{2n}}{1+\frac{z^2}{n}}
\]

\[
HalfWidth = \frac{z\sqrt{\frac{\hat{p}(1-\hat{p})}{n}+\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}
\]

Khoảng tin cậy là `Center ± HalfWidth`, giới hạn trong khoảng 0 đến 1. Không cần tính thủ công trong dashboard nếu thư viện thống kê đã được kiểm chứng; điều quan trọng là dùng cùng phương pháp cho các nhóm cần so sánh. Wilson giả định các quan sát gần độc lập và có xác suất thất bại tương đối ổn định. Nếu nhiều lần chạy bị gom cụm theo cùng một pipeline, runner hoặc khoảng thời gian, chúng có thể tương quan; khi đó cần phân tích theo cụm hoặc so sánh các nhóm ghép cặp thay vì xem mọi lần chạy là quan sát độc lập.

Nếu quan sát 0 lỗi trong `n` lần chạy, không thể kết luận xác suất lỗi bằng 0. Quy tắc gần đúng “3/n” cho cận trên 95% giúp diễn giải: với 0 lỗi trong 100 lần chạy, tần suất lỗi thực vẫn có thể xấp xỉ tới 3% ở cận trên. Vì thế, cần ghi `0/100` thay vì `0% flaky` như một khẳng định chắc chắn.

Không đặt ngưỡng số lần chạy chung cho mọi test. Test quan trọng hoặc có lịch sử lỗi hiếm cần nhiều quan sát hơn. Khi dữ liệu còn ít, hiển thị “chưa đủ mẫu” thay vì xếp hạng như thể các tỷ lệ có độ tin cậy ngang nhau.

## 6. So sánh điều kiện một cách công bằng

Khi thấy một điều kiện có tỷ lệ fail cao hơn, kiểm tra xem hai nhóm có thực sự tương đương:

- Cùng test ID và phiên bản test.
- Cùng commit hoặc cùng artifact nếu mục tiêu là so sánh runner.
- Cùng dataset/seed hoặc dữ liệu được ghép cặp tương đương.
- Cùng retry policy và tiêu chí timeout.
- Cùng định nghĩa trạng thái và cách loại bỏ infra error.
- Số lượng mẫu đủ lớn để nhận diện chênh lệch có ý nghĩa.

Nếu runner A chỉ chạy browser mới còn runner B chỉ chạy browser cũ, không thể tách ảnh hưởng runner khỏi browser chỉ bằng tỷ lệ tổng. Hãy chạy ma trận đối chứng trong đó cùng test, browser, commit và dữ liệu được chạy trên cả hai runner.

### Cẩn thận với tỷ lệ gộp

Tỷ lệ toàn suite là:

\[
PooledRate = \frac{\sum_i Failures_i}{\sum_i Executions_i}
\]

Đây là tỷ lệ theo execution và chịu ảnh hưởng của số lần chạy ở mỗi test. Trung bình đơn giản các tỷ lệ từng test (mỗi test có trọng số bằng nhau) trả lời câu hỏi khác. Không trộn hai cách tính trong cùng một nhãn “failure rate”.

Khi phân bố test giữa các điều kiện khác nhau, tỷ lệ gộp có thể che khuất hoặc đảo ngược xu hướng bên trong từng nhóm (Simpson's paradox). Ví dụ, runner A có thể nhận nhiều test vốn khó hơn, nên tỷ lệ gộp cao dù với cùng test và điều kiện tương đương thì runner A không tệ hơn. Luôn xem số liệu theo test và theo điều kiện trước khi quy nguyên nhân cho một nhóm.

## 7. Phân loại nguyên nhân thất bại trước khi hành động

Tỷ lệ chỉ cho biết tần suất. Muốn biết phải sửa gì, cần phân loại kết quả thất bại theo bằng chứng:

| Nhóm | Dấu hiệu thường gặp | Hướng điều tra |
| --- | --- | --- |
| Product defect | Cùng đầu vào và phiên bản tạo cùng hành vi sai | Tái hiện, thu nhỏ đầu vào, xác minh logic và regression test |
| Test defect | Locator sai, assertion không đúng, setup/teardown thiếu hoặc test dựa vào thứ tự | Review test code, fixture, oracle và dependency giữa test |
| Timing/race | Lỗi phụ thuộc tải, thứ tự, overlap hoặc delay | Thu thập trace thời gian, kiểm tra synchronization và shared state |
| Test data | Trùng dữ liệu, seed không kiểm soát, dữ liệu tồn dư hoặc snapshot sai | Kiểm tra fixture, namespace, dataset revision và cleanup |
| Environment/runner | Lỗi tập trung trên image, máy, region hoặc cấu hình cụ thể | So sánh runner, resource pressure, network, clock và health check |
| External dependency | Timeout, rate limit hoặc lỗi dịch vụ ngoài | Đối chiếu telemetry, trạng thái dependency và chính sách retry |
| Unknown | Bằng chứng chưa đủ hoặc các giả thuyết còn ngang nhau | Thu thập thêm log/trace và thiết kế phép thử phân biệt |

Không ép mọi lỗi vào một nhóm khi chưa đủ bằng chứng. Giữ `unknown` như trạng thái hợp lệ và theo dõi thời gian cần để phân loại. Tỷ lệ lỗi hạ tầng, test defect và product defect nên được báo cáo riêng nếu mục tiêu đo lường khác nhau.

## 8. Quy trình đo và phân tích theo chu kỳ

Một quy trình vận hành có thể thực hiện theo các bước:

1. **Xác định phạm vi:** chọn test suite, khoảng thời gian, commit/branch và môi trường cần theo dõi.
2. **Chuẩn hóa định danh:** dùng test ID, execution ID, attempt ID, run ID và shard ID ổn định.
3. **Thu thập kết quả:** lưu trạng thái từng attempt, thời lượng, retry và metadata điều kiện.
4. **Làm sạch dữ liệu:** loại bản ghi trùng do upload lặp; phân loại cancelled, skipped, not-run và infra error theo quy tắc công bố.
5. **Tính chỉ số:** tính first-attempt, attempt, final execution và retry rate theo từng test.
6. **Phân đoạn:** so sánh theo runner, môi trường, browser, concurrency, seed, dataset và thời gian khi có giả thuyết phù hợp.
7. **Đánh giá độ tin cậy:** hiển thị `k/n`, khoảng tin cậy hoặc trạng thái chưa đủ mẫu.
8. **Điều tra và hành động:** phân loại nguyên nhân, lưu bằng chứng, giao owner và xác minh bản sửa.
9. **Theo dõi sau sửa:** so sánh với baseline trong cùng điều kiện và xem tỷ lệ có giảm bền vững không.

Giữ lại dữ liệu thô để có thể tính lại khi quy tắc báo cáo thay đổi. Không chỉ lưu tỷ lệ đã tổng hợp vì sau đó không thể tách theo điều kiện hoặc kiểm tra cách đếm.

## 9. Mô hình dữ liệu và ví dụ tổng hợp

Một record attempt có thể chứa:

```json
{
  "test_id": "PAYMENT-042",
  "test_run_id": "run-8421",
  "execution_id": "exec-8421-017",
  "attempt_id": "attempt-1",
  "attempt_number": 1,
  "commit_sha": "a1b2c3d4e5f6",
  "environment": "staging",
  "runner_class": "linux-medium",
  "runner_image": "ci-runner-2026.12",
  "browser": "chromium-132",
  "shard_id": "shard-02",
  "concurrency": 4,
  "dataset_revision": "checkout-fixtures-v8",
  "seed": 271828,
  "duration_ms": 18432,
  "status": "failed",
  "failure_category": "timeout"
}
```

Đây là cấu trúc minh họa. Không lưu secret hoặc payload cá nhân trong record. `failure_category` nên được phân loại bằng quy tắc thống nhất và có thể cập nhật khi điều tra có thêm bằng chứng.

### Ví dụ báo cáo theo test và điều kiện

| Test ID | Điều kiện | Executions | First-attempt failures | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| PAYMENT-042 | Runner A, concurrency 4 | 80 | 5 | 6,25% |
| PAYMENT-042 | Runner B, concurrency 4 | 120 | 1 | 0,83% |
| LOGIN-011 | Mọi runner, concurrency 1 | 300 | 0 | 0% (0/300) |
| SEARCH-008 | Mọi runner, concurrency 8 | 150 | 9 | 6,00% |

Từ bảng này, PAYMENT-042 cần được kiểm tra theo runner; SEARCH-008 cần xem ảnh hưởng của concurrency và dependency; LOGIN-011 chưa có lỗi trong 300 executions nhưng không thể khẳng định rủi ro bằng 0. Trước khi kết luận, cần xem khoảng thời gian, commit, dữ liệu và cách phân bổ test giữa các runner.

## 10. Thiết kế dashboard theo nhu cầu vận hành

Dashboard nên hỗ trợ ba cấp độ:

**Cấp suite:**

- First-attempt failure rate và final execution failure rate.
- Retry rate, infra error rate và số test chưa đủ mẫu.
- Xu hướng theo ngày, tuần, release và nhánh.
- Thời gian CI bị kéo dài do retry hoặc test thất bại.

**Cấp test:**

- Test ID, số execution, số first-attempt failure, retry và final failure.
- Tỷ lệ `k/n`, khoảng tin cậy hoặc chỉ báo mẫu nhỏ.
- Lần fail gần nhất, failure category, owner và trạng thái defect.
- Phân đoạn điều kiện có chênh lệch đáng kể.

**Cấp điều kiện:**

- Runner image/class, OS, browser/runtime và environment.
- Concurrency, shard, dataset, seed và dependency.
- Số executions và failure rate trong từng nhóm.
- Danh sách test bị ảnh hưởng chung bởi một điều kiện.

Luôn hiển thị khoảng thời gian, bộ lọc, quy tắc tính và mẫu số cạnh tỷ lệ. Khi người dùng lọc theo runner hoặc môi trường, số tổng và danh sách test phải phản ánh cùng phạm vi. Không hiển thị `0%` mà bỏ số đếm `0/n`, vì người đọc cần biết độ lớn của mẫu.

## 11. Đặt ngưỡng cảnh báo và quyết định hành động

Không có một ngưỡng failure rate phù hợp cho mọi test. Ngưỡng cần dựa trên baseline, độ quan trọng của test, chi phí CI và hậu quả của false alarm. Có thể bắt đầu bằng các tín hiệu:

- First-attempt failure rate tăng rõ so với baseline gần đây.
- Retry rate tăng dù final execution failure rate vẫn thấp.
- Một test bắt đầu fail tập trung trên một runner image hoặc môi trường.
- Nhiều test độc lập cùng lỗi trên một shard, region hoặc dependency.
- Test có tỷ lệ fail thấp nhưng số lần thất bại tuyệt đối hoặc tác động release cao.
- Tỷ lệ infra error tăng hoặc số report bị thiếu vượt mức chấp nhận.

Khi cảnh báo, hãy kiểm tra số lượng mẫu, khoảng thời gian, thay đổi commit và điều kiện thực thi trước khi mở defect. Có thể tạm quarantine một test gây cản trở pipeline nếu có chính sách rõ ràng, owner và thời hạn khắc phục; vẫn cần chạy hoặc theo dõi nó ở một job riêng để không mất tín hiệu chất lượng. Không loại test khỏi mẫu số mà không ghi lại phạm vi và lý do.

Retry có thể giúp pipeline tiếp tục nhưng phải có giới hạn. Lưu mọi attempt, đánh dấu execution pass-after-retry và theo dõi xu hướng. Nếu chỉ lưu trạng thái cuối, nhóm sẽ mất dữ liệu quan trọng để nhận diện flaky test.

## 12. Xác minh hiệu quả sau khi sửa flaky test

Sau khi thay đổi test, fixture, runner hoặc môi trường, cần so sánh trước/sau trong điều kiện tương đương:

1. Giữ cùng test ID và định nghĩa failure oracle.
2. Chọn khoảng thời gian và số executions đủ lớn, có thể so sánh với baseline.
3. Giữ hoặc ghi rõ commit, runner, browser, dataset, concurrency và retry policy.
4. So sánh first-attempt failure rate, retry rate và final execution failure rate.
5. Kiểm tra xem lỗi có chuyển sang điều kiện khác hay chỉ bị che bởi retry/quarantine.
6. Xác minh regression coverage vẫn còn và test vẫn kiểm tra đúng hành vi nghiệp vụ.

Một test không fail trong vài lần chạy sau sửa chưa chứng minh đã ổn định. Hãy theo dõi qua đủ chu kỳ CI có điều kiện đại diện và ghi rõ giới hạn nếu số liệu còn ít. Nếu thay đổi môi trường hoặc runner cùng lúc với bản sửa test, không thể quy toàn bộ cải thiện cho riêng bản sửa đó.

## 13. Những sai lầm thường gặp khi đo tỷ lệ thất bại

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gộp attempts thành executions | Retry làm sai mẫu số và phóng đại số test | Lưu execution ID và attempt ID riêng |
| Chỉ nhìn trạng thái cuối | Flaky test được retry thành pass và biến mất khỏi báo cáo | Báo first-attempt failure và retry rate |
| So sánh các nhóm có điều kiện khác nhau | Quy nhầm nguyên nhân cho runner hoặc môi trường | Ghép cặp test, commit, dữ liệu và chính sách chạy |
| Chỉ hiển thị phần trăm | Mẫu nhỏ tạo cảm giác chắc chắn giả | Hiển thị `k/n`, khoảng tin cậy và trạng thái mẫu nhỏ |
| Gộp infra error vào test failure | Đánh giá sai chất lượng sản phẩm/test | Phân loại riêng và công bố quy tắc mẫu số |
| Xóa test flaky khỏi dashboard | Mất tín hiệu và che rủi ro | Quarantine có owner, thời hạn và job theo dõi riêng |
| Kết luận từ một lần fail hoặc pass | Không phân biệt defect ổn định với biến động | Thu thập nhiều lần chạy và giữ điều kiện có thể so sánh |

## 14. Tiêu chí hoàn thành

Quy trình đo tỷ lệ thất bại có thể sử dụng trong vận hành khi:

- Test ID, execution ID và attempt ID được phân biệt và ổn định.
- First-attempt failure, attempt failure, final execution failure và retry rate có định nghĩa riêng.
- Skipped, cancelled, not-run, timeout và infra error được phân loại rõ; mẫu số được công bố.
- Metadata đủ để phân đoạn theo runner, môi trường, runtime, concurrency, dữ liệu và thời gian.
- Dashboard hiển thị số đếm, tỷ lệ, khoảng bất định hoặc cảnh báo mẫu nhỏ.
- So sánh điều kiện giữ các yếu tố quan trọng tương đương và không suy diễn nguyên nhân từ tương quan đơn thuần.
- Failure được phân loại theo bằng chứng, có owner và hành động xử lý.
- Hiệu quả sau sửa được đo lại trong điều kiện đại diện, vẫn giữ lịch sử retry và phạm vi test.

Hãy chọn một test có lịch sử retry, tính riêng first-attempt failure rate và final execution failure rate, sau đó phân đoạn theo runner hoặc concurrency. Kiểm tra lại số đếm thô để chắc chắn không có attempt bị tính thành execution mới. Khi số liệu có mẫu số rõ, điều kiện có thể so sánh và độ bất định được thể hiện trung thực, nhóm sẽ nhận diện flaky test sớm hơn và tập trung điều tra vào đúng yếu tố gây thất bại.
