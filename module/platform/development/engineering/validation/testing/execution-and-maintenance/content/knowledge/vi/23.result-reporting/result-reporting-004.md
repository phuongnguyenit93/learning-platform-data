# Tính thời lượng thực thi, thời gian chờ và thời gian toàn bộ đợt chạy

Một báo cáo kiểm thử không chỉ cần cho biết có bao nhiêu test đạt hoặc thất bại. Nhóm vận hành còn cần biết phải chờ bao lâu để pipeline bắt đầu, test thực sự chạy trong bao lâu và từ lúc yêu cầu được tạo đến khi có kết quả cuối cùng mất bao nhiêu thời gian. Ba khoảng thời gian này phản ánh các vấn đề khác nhau: năng lực của hệ thống CI, hiệu quả của test suite và trải nghiệm chờ kết quả của người phát triển.

Nếu chỉ đo thời gian thực thi test, nhóm có thể bỏ qua hàng đợi runner hoặc thời gian chuẩn bị môi trường đang chiếm phần lớn thời gian phản hồi. Ngược lại, nếu chỉ nhìn tổng thời gian pipeline, sẽ khó xác định nên tối ưu test, tăng năng lực runner hay cải thiện bước tổng hợp báo cáo. Vì vậy, cần định nghĩa thống nhất các mốc thời gian, thu thập bằng chứng theo từng giai đoạn và trình bày kết quả sao cho có thể so sánh giữa các lần chạy.

## 1. Phân biệt ba loại thời gian

Ba chỉ số cơ bản cần xuất hiện trong báo cáo là thời gian chờ, thời lượng thực thi và thời gian toàn bộ đợt chạy.

| Chỉ số | Điểm bắt đầu | Điểm kết thúc | Trả lời câu hỏi |
|---|---|---|---|
| Thời gian chờ (queue/wait time) | Khi CI nhận yêu cầu hoặc job đủ điều kiện được xếp hàng | Khi runner/job bắt đầu nhận việc | Bao lâu thì có tài nguyên để bắt đầu? |
| Thời lượng thực thi (execution duration) | Khi giai đoạn thực thi được đo bắt đầu | Khi giai đoạn đó hoàn tất | Công việc kiểm thử thực sự mất bao lâu? |
| Thời gian toàn bộ đợt chạy (end-to-end run duration) | Khi yêu cầu chạy được tạo hoặc chấp nhận | Khi kết quả cuối cùng được công bố | Người yêu cầu phải chờ bao lâu để có kết quả? |

Tên gọi có thể khác nhau giữa các nền tảng CI. Một nền tảng có thể hiển thị `queued`, `pending`, `waiting`, `in_progress` hoặc `duration`. Trước khi so sánh số liệu giữa các dự án, cần thống nhất mốc nào được tính vào từng chỉ số.

Ví dụ: một PR tạo pipeline lúc 10:00, job được xếp hàng đến 10:04, runner bắt đầu chuẩn bị môi trường lúc 10:04, test chạy từ 10:05:30 đến 10:12:30, báo cáo được tổng hợp xong lúc 10:13. Khi đó:

- Thời gian chờ runner: 4 phút.
- Thời gian chuẩn bị môi trường: 1 phút 30 giây.
- Thời lượng thực thi test: 7 phút.
- Thời gian tổng hợp và hoàn tất: 30 giây.
- Thời gian toàn bộ: 13 phút tính từ 10:00 đến 10:13.

Trong báo cáo, không nên gọi cả 13 phút là “thời gian test chạy”. Test chỉ thực thi 7 phút; phần còn lại thuộc hàng đợi, chuẩn bị và hoàn tất pipeline.

## 2. Xác định các mốc thời gian trong vòng đời một lần chạy

Để tính đúng, hãy ghi lại các sự kiện có mốc bắt đầu và kết thúc rõ ràng. Một pipeline kiểm thử có thể gồm các giai đoạn sau:

1. **Yêu cầu được tạo:** PR, push, lịch hoặc thao tác thủ công tạo yêu cầu chạy.
2. **Được đưa vào hàng đợi:** CI xác định job đủ điều kiện và chờ runner hoặc slot thực thi.
3. **Runner nhận job:** máy hoặc container bắt đầu xử lý job.
4. **Chuẩn bị môi trường:** checkout mã, tải dependency, khởi động dịch vụ, khôi phục dữ liệu và chạy migration.
5. **Thu thập test:** test runner khám phá test, nạp plugin, tạo fixture dùng chung và lập kế hoạch thực thi.
6. **Thực thi test:** test case bắt đầu và kết thúc; có thể gồm nhiều worker hoặc shard.
7. **Thu thập bằng chứng:** xuất log, báo cáo JUnit, coverage, trace và artifact.
8. **Tổng hợp kết quả:** hợp nhất kết quả từ job/shard, đánh giá điều kiện bắt buộc và cập nhật trạng thái pipeline.
9. **Dọn dẹp:** giải phóng tài nguyên, xóa dữ liệu tạm và kết thúc job.
10. **Công bố kết quả:** CI hiển thị trạng thái cuối cùng hoặc trả status check về PR.

Không phải dự án nào cũng cần đo từng giai đoạn, nhưng ít nhất nên phân biệt thời gian chờ runner, chuẩn bị, thực thi test và tổng thời gian. Với suite lớn, đo riêng thu thập test, setup fixture, teardown và upload artifact có thể giúp phát hiện phần chi phí đang tăng.

## 3. Công thức tính các chỉ số

Giả sử có các mốc thời gian:

- \(t_{request}\): thời điểm yêu cầu chạy được tạo.
- \(t_{start}\): thời điểm runner bắt đầu nhận job.
- \(t_{exec-start}\): thời điểm test bắt đầu thực thi.
- \(t_{exec-end}\): thời điểm thực thi test kết thúc.
- \(t_{complete}\): thời điểm kết quả cuối cùng được công bố.

Khi đó:

\[
T_{wait} = t_{start} - t_{request}
\]

\[
T_{execution} = t_{exec-end} - t_{exec-start}
\]

\[
T_{total} = t_{complete} - t_{request}
\]

Nếu các giai đoạn được thực hiện tuần tự và có ranh giới rõ ràng, có thể phân rã:

\[
T_{total} = T_{wait} + T_{setup} + T_{execution} + T_{report} + T_{cleanup}
\]

Trong thực tế, một pipeline có thể chạy upload artifact song song với teardown, hoặc chạy nhiều job đồng thời. Khi đó không được cộng tất cả thời lượng job để suy ra thời gian toàn bộ. Thời gian toàn bộ được tính theo thời điểm bắt đầu và kết thúc của lần chạy; các giai đoạn song song được phân tích theo đường găng (critical path).

Định nghĩa điểm kết thúc cũng cần nhất quán. Nếu mục tiêu là trải nghiệm người phát triển, kết thúc tại lúc status check hiển thị kết quả. Nếu mục tiêu là chi phí runner, kết thúc tại lúc runner giải phóng tài nguyên. Hai chỉ số có thể khác nhau và nên được đặt tên riêng.

## 4. Đo thời gian chờ trong CI

Thời gian chờ có thể phát sinh ở nhiều tầng:

- Job chờ runner phù hợp theo nhãn, hệ điều hành, kiến trúc hoặc vùng triển khai.
- Runner có đủ máy nhưng đã đạt giới hạn concurrency của tổ chức hoặc repository.
- Runner đang khởi tạo máy ảo, container hoặc môi trường ephemeral.
- Job chờ environment approval, khóa tài nguyên hoặc một job phụ thuộc hoàn tất.
- Lịch chạy bị trì hoãn do tải của nền tảng CI.

Không gộp mọi thời gian trước khi test bắt đầu thành “queue time” nếu có thể tách riêng. Ví dụ, thời gian chờ phê duyệt môi trường khác với thời gian chờ runner và cần người phụ trách khác nhau.

Nên lưu các mốc:

| Mốc | Ý nghĩa vận hành |
|---|---|
| `requested_at` | Người dùng hoặc sự kiện tạo yêu cầu |
| `queued_at` | Job được đưa vào hàng đợi |
| `runner_assigned_at` | Có runner nhận job |
| `job_started_at` | Bước đầu tiên của job bắt đầu |
| `approval_requested_at` / `approved_at` | Thời gian chờ phê duyệt nếu có |

Nếu runner được cấp phát ngay nhưng mất vài phút để khởi tạo container, đó là thời gian provisioning, không phải queue time. Việc phân loại chính xác giúp xác định nên tăng số runner, tối ưu image, giảm dependency cài đặt hay rút ngắn quy trình phê duyệt.

## 5. Đo thời lượng thực thi test

Thời lượng thực thi có thể được đo ở cấp suite, test case, fixture hoặc từng bước nghiệp vụ. Cần phân biệt:

- **Thời lượng test case:** từ lúc test bắt đầu đến khi test kết thúc, bao gồm các thao tác setup/teardown nằm trong phạm vi đo của runner.
- **Thời lượng fixture:** thời gian tạo và hủy fixture; fixture session có thể chỉ chạy một lần cho cả suite.
- **Thời gian thu thập test:** khám phá và nạp test trước khi test case bắt đầu.
- **Thời lượng suite:** từ lúc test runner bắt đầu cho đến khi runner hoàn tất, bao gồm collection và overhead của runner nếu được tính theo cách đó.

Tên chỉ số phải nói rõ phạm vi. Nếu báo cáo ghi “test duration” nhưng bao gồm cả cài dependency và khởi động database, số liệu đó không thể so sánh trực tiếp với báo cáo chỉ tính test case.

Với pytest, có thể dùng báo cáo thời lượng để xem các test chậm:

```bash
# Hiển thị 20 test chậm nhất
pytest --durations=20

# Bao gồm cả test rất ngắn trong báo cáo thời lượng
pytest --durations=0

# Xuất kết quả dạng JUnit XML để hệ thống CI tổng hợp
pytest --junitxml=reports/junit.xml
```

JUnit XML thường chứa thời lượng theo test case. Cần kiểm tra cách plugin và runner ghi nhận fixture, setup và teardown trước khi dùng số liệu này làm tổng thời lượng suite. Báo cáo thời lượng của test runner là một nguồn; timestamp của CI là nguồn khác để đo toàn bộ job.

## 6. Tính thời gian toàn bộ đợt chạy

Thời gian toàn bộ đợt chạy phản ánh thời gian từ yêu cầu ban đầu đến khi có kết quả cuối cùng. Đây là chỉ số gần với trải nghiệm người dùng CI nhất.

Ví dụ một pipeline có hai job:

| Giai đoạn | Job A: Unit | Job B: Integration |
|---|---:|---:|
| Queue | 2 phút | 3 phút |
| Setup | 1 phút | 2 phút |
| Test | 4 phút | 8 phút |
| Upload báo cáo | 30 giây | 1 phút |

Nếu hai job bắt đầu song song sau khi được cấp runner, thời gian toàn bộ không phải tổng 21 phút 30 giây. Đường găng của job B là 3 + 2 + 8 + 1 = 14 phút; job A kết thúc sau 7 phút 30 giây. Nếu thời điểm yêu cầu là mốc 0 và hai job được xếp hàng đồng thời, pipeline hoàn tất sau khoảng 14 phút, giả sử bước tổng hợp không thêm thời gian đáng kể.

Nếu job tổng hợp cần thêm 30 giây sau khi cả hai job kết thúc, thời gian toàn bộ là 14 phút 30 giây. Nếu hai job phải chạy tuần tự do dùng chung môi trường, thời gian có thể gần bằng tổng thời lượng của chúng. Vì vậy, cần lưu quan hệ phụ thuộc và thời điểm thực tế thay vì cộng số duration một cách máy móc.

Với sharding, thời gian hoàn tất suite thường bị chi phối bởi shard chậm nhất cộng thời gian tổng hợp. Nếu 4 shard lần lượt mất 4, 5, 6 và 11 phút, phần thực thi song song cần khoảng 11 phút; tổng số 26 phút chỉ là tổng công sức thực thi, không phải thời gian chờ kết quả khi các shard chạy đồng thời.

## 7. Tính toán trong môi trường song song

Khi nhiều test chạy đồng thời, có ít nhất ba đại lượng cần phân biệt:

- **Elapsed time / wall-clock time:** thời gian thực tế trôi qua từ lúc bắt đầu đến lúc kết thúc.
- **Cumulative execution time:** tổng thời lượng của tất cả test hoặc worker; có thể lớn hơn elapsed time nhiều lần.
- **Critical-path duration:** thời gian của chuỗi công việc phụ thuộc quyết định thời điểm hoàn tất sớm nhất.

Ví dụ 4 worker cùng chạy trong 5 phút. Elapsed time là khoảng 5 phút, trong khi tổng worker time có thể xấp xỉ 20 phút nếu cả 4 worker đều bận toàn bộ thời gian. Không thể nói suite chạy mất 20 phút theo nghĩa người dùng phải chờ 20 phút.

Với job song song, hãy báo cáo cả elapsed time và tổng worker/test time nếu cần đánh giá mức sử dụng tài nguyên. Khi có bước tuần tự trước hoặc sau giai đoạn song song, mô hình đơn giản là:

\[
T_{suite} \approx T_{serial-before} + \max(T_{shard_1},\ldots,T_{shard_n}) + T_{serial-after}
\]

Mô hình này hữu ích khi các shard độc lập và bắt đầu gần cùng thời điểm. Nếu runner được cấp phát lệch nhau hoặc có dependency giữa các job, hãy tính critical path từ timestamp thực tế.

## 8. Đo thời gian bằng đồng hồ phù hợp

Khi đo duration trong cùng một tiến trình, ưu tiên đồng hồ monotonic như `time.perf_counter()` trong Python. Đồng hồ monotonic đo khoảng thời gian trôi qua và không bị điều chỉnh bởi đồng bộ giờ hệ thống như đồng hồ lịch.

```python
import time

started = time.perf_counter()
run_test_step()
elapsed_seconds = time.perf_counter() - started

print(f"Execution: {elapsed_seconds:.3f}s")
```

Đối với mốc thời gian cần liên kết giữa nhiều hệ thống, lưu timestamp UTC có timezone, ví dụ ISO 8601. Tuy nhiên, không nên trừ timestamp từ hai máy khác nhau nếu chưa biết đồng hồ đã được đồng bộ đến mức nào. Sai lệch NTP hoặc clock drift có thể tạo duration âm hoặc sai lệch.

Quy tắc thực hành:

- Dùng monotonic clock để đo duration trong cùng tiến trình hoặc cùng host.
- Dùng timestamp UTC để lưu sự kiện và đối chiếu giữa các dịch vụ.
- Đồng bộ thời gian hệ thống bằng NTP hoặc cơ chế tương đương.
- Lưu nguồn tạo timestamp và độ chính xác nếu cần phân tích ở mức mili giây.
- Không cộng duration lồng nhau hai lần. Ví dụ suite duration đã bao gồm test duration thì không cộng cả hai thành tổng mới.

## 9. Tính trung bình, phân vị và xu hướng

Một lần chạy đơn lẻ không đủ để mô tả hiệu năng vận hành. Thời gian chờ và thực thi thường biến động theo tải CI, số runner, cache dependency, kích thước suite và trạng thái dịch vụ phụ trợ.

Nên theo dõi:

- **Mean:** thời gian trung bình; hữu ích để ước lượng tổng chi phí nhưng nhạy với outlier.
- **Median (p50):** giá trị giữa; thường mô tả trải nghiệm điển hình tốt hơn mean.
- **p90/p95/p99:** các phân vị cao; cho thấy các lần chạy chậm và mức độ biến động ở đuôi.
- **Min/max:** giá trị thấp nhất/cao nhất; dùng để hiểu biên nhưng không đại diện xu hướng.
- **Count:** số lần chạy trong cửa sổ thống kê; phân vị từ quá ít mẫu có thể thiếu ổn định.

Ví dụ bảng theo dõi theo tuần:

| Chỉ số | Tuần trước | Tuần này | Thay đổi |
|---|---:|---:|---:|
| Queue p50 | 45 giây | 60 giây | +15 giây |
| Queue p95 | 3 phút | 6 phút | +3 phút |
| Execution p50 | 8 phút | 7 phút 30 giây | -30 giây |
| Total duration p50 | 12 phút | 13 phút | +1 phút |
| Số lần chạy | 420 | 438 | +18 |

Trong ví dụ, test suite đã nhanh hơn 30 giây ở median, nhưng thời gian toàn bộ lại tăng một phút vì hàng đợi lâu hơn. Nếu chỉ theo dõi execution duration, nhóm có thể bỏ lỡ vấn đề năng lực runner.

Khi tính phân vị, nhóm các lần chạy có điều kiện tương đương: loại trigger, runner class, suite, nhánh, môi trường và kích thước test. Không trộn PR smoke test với nightly regression suite trong cùng một phân vị tổng hợp. Cũng cần tách run bị hủy, bị lỗi hạ tầng hoặc không hoàn tất nếu chúng không đo cùng một đại lượng; tuy nhiên, vẫn theo dõi tỷ lệ và thời gian chờ của các run đó như chỉ số vận hành riêng.

## 10. Phân tích thời gian chờ và thời gian thực thi tăng

Khi một chỉ số tăng, cần tìm đúng giai đoạn gây ra thay đổi.

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Queue tăng, execution ổn định | Thiếu runner, giới hạn concurrency, runner label quá hẹp | Theo dõi số job chờ, mức sử dụng runner và thời gian provisioning |
| Queue ổn định, setup tăng | Dependency tải chậm, image lớn, checkout hoặc migration chậm | Cache dependency, tối ưu image, đo riêng từng bước setup |
| Setup ổn định, execution tăng | Test tăng, dữ liệu lớn hơn, fixture chậm hoặc regression | So sánh thời lượng theo test, nhóm và fixture |
| Chỉ một shard tăng mạnh | Phân bổ test lệch hoặc một nhóm có test chậm | Xem duration từng test, cân bằng shard theo lịch sử |
| Execution tăng khi bật parallel | Tranh chấp database, CPU, lock hoặc dữ liệu dùng chung | Kiểm tra tải dịch vụ phụ trợ và mức concurrency thực tế |
| Report/cleanup tăng | Artifact lớn, upload chậm, teardown rò rỉ tài nguyên | Đo dung lượng, mạng và từng hook hoàn tất |
| Total tăng nhưng các job không tăng | Chờ phê duyệt, dependency hoặc bước tổng hợp | Kiểm tra các khoảng thời gian nằm ngoài job test |

Không nên tối ưu test chậm nhất một cách máy móc. Một test 10 phút có thể là kiểm thử hồi quy quan trọng cần thiết; trong khi 100 test nhỏ mỗi test tốn thêm 2 giây do fixture bị tạo lại có thể gây tổng chi phí lớn hơn. Hãy ưu tiên theo tổng thời gian, tần suất chạy và tác động tới đường găng.

## 11. Ghi nhận dữ liệu thời gian trong báo cáo

Mỗi lần chạy nên có một record tổng hợp với các trường nhất quán. Ví dụ:

```json
{
  "run_id": "ci-8421",
  "trigger": "pull_request",
  "commit_sha": "4f2a9c1",
  "requested_at": "2026-12-11T10:00:00+07:00",
  "runner_started_at": "2026-12-11T10:04:00+07:00",
  "execution_started_at": "2026-12-11T10:05:30+07:00",
  "execution_finished_at": "2026-12-11T10:12:30+07:00",
  "completed_at": "2026-12-11T10:13:00+07:00",
  "queue_seconds": 240,
  "setup_seconds": 90,
  "execution_seconds": 420,
  "report_seconds": 30,
  "total_seconds": 780,
  "test_summary": {
    "passed": 812,
    "failed": 2,
    "skipped": 6
  }
}
```

Đây là dữ liệu minh họa. Trong hệ thống thực, duration nên được tính từ mốc sự kiện đáng tin cậy và lưu cùng nguồn đo. Nếu có approval, provisioning, collection, cleanup hoặc nhiều job song song, hãy thêm các trường riêng thay vì ép mọi giai đoạn vào `setup_seconds`.

Khi có nhiều job, lưu mảng job/shard gồm queue, setup, execution, report, trạng thái và thời điểm bắt đầu/kết thúc. Báo cáo cấp run có thể hiển thị đường găng, job chậm nhất và tổng worker time. Không cộng `queue_seconds` của tất cả job để gọi đó là thời gian chờ của toàn pipeline; có thể báo cáo tổng queue-seconds như mức tiêu thụ tài nguyên chờ, nhưng cần đặt tên rõ.

## 12. Dùng thời lượng để lập kế hoạch và cải thiện CI

Các số liệu thời gian có thể dùng để:

- Dự báo thời điểm PR có kết quả và đặt mục tiêu phản hồi theo loại suite.
- Xác định giờ cao điểm khiến runner queue tăng.
- Quyết định bổ sung runner, thay đổi concurrency hoặc tách runner theo workload.
- Chọn test cần tối ưu dựa trên tổng thời gian và mức ảnh hưởng tới critical path.
- Thiết kế shard cân bằng theo thời lượng lịch sử.
- Phát hiện test hoặc fixture có regression về thời gian.
- Đánh giá tác động của cache dependency, container image và môi trường ephemeral.

Khi đặt SLO cho CI, cần định nghĩa rõ loại run và điểm bắt đầu/kết thúc. Ví dụ: “95% PR smoke pipeline có status cuối cùng trong vòng 12 phút, tính từ khi CI nhận event đến khi status check được cập nhật”. Cách định nghĩa này đo trải nghiệm đầu-cuối; nếu chỉ nói “test hoàn tất trong 8 phút” thì chưa rõ thời gian queue và setup có được tính hay không.

Không đặt mục tiêu thời gian bằng cách loại bỏ test cần thiết hoặc tăng concurrency vượt khả năng của dịch vụ phụ trợ. Tối ưu nên đi cùng độ tin cậy: theo dõi tỷ lệ lỗi, flaky test, test bị bỏ qua và mức độ bao phủ để bảo đảm giảm thời gian không làm suy giảm chất lượng kiểm thử.

## 13. Checklist báo cáo thời gian

- [ ] Đã định nghĩa rõ queue, execution và total duration.
- [ ] Có timestamp cho yêu cầu, runner start, execution start/end và hoàn tất.
- [ ] Tách queue runner, approval và provisioning nếu cần.
- [ ] Tách setup, collection, test, report và cleanup khi các giai đoạn có ý nghĩa vận hành.
- [ ] Không cộng thời lượng các job chạy song song để tính elapsed time.
- [ ] Phân biệt elapsed time, cumulative worker time và critical path.
- [ ] Dùng monotonic clock cho duration nội bộ và UTC timestamp cho sự kiện phân tán.
- [ ] Báo cáo thời lượng theo test, suite, shard và job.
- [ ] Theo dõi mean, median, p95/p99 và số lượng mẫu theo nhóm run tương đương.
- [ ] Phân tích thay đổi theo từng giai đoạn trước khi quyết định tối ưu.
- [ ] Lưu dữ liệu gắn với run ID, commit, trigger và môi trường.
- [ ] Mục tiêu SLO có điểm bắt đầu, kết thúc và phạm vi run rõ ràng.

## Kết luận

Thời gian chờ cho biết CI mất bao lâu để cấp tài nguyên; thời lượng thực thi cho biết test hoặc suite mất bao lâu để chạy; thời gian toàn bộ phản ánh thời gian người yêu cầu phải chờ kết quả cuối cùng. Cần ghi nhận mốc sự kiện rõ ràng, phân tách setup và báo cáo, tính đúng đường găng khi chạy song song và dùng thống kê trên các nhóm run tương đương. Khi báo cáo cả queue, execution, elapsed time và critical path, nhóm có thể xác định chính xác nút thắt, lập kế hoạch năng lực CI và cải thiện tốc độ phản hồi mà vẫn giữ độ tin cậy của test suite.
