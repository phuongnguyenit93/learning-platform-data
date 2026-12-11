# Phân biệt kết quả đầy đủ với báo cáo từ lần chạy bị ngắt

Một báo cáo kiểm thử chỉ có ý nghĩa khi người đọc biết phạm vi nào đã được thực thi, phạm vi nào còn thiếu và kết quả được chốt trong điều kiện nào. Trong CI/CD, một test run có thể kết thúc bình thường sau khi toàn bộ test đã chạy, hoặc bị dừng giữa chừng do timeout, runner mất kết nối, hạ tầng lỗi, fail-fast hay người vận hành hủy. Cả hai trường hợp đều có thể tạo report, nhưng mức độ đầy đủ của bằng chứng rất khác nhau.

Không đồng nhất trạng thái kết thúc của pipeline với kết quả kiểm thử. Một run có thể hoàn tất nhưng có test fail. Một run bị ngắt có thể chứa nhiều test đã pass và một số test đã fail, nhưng chưa có dữ liệu cho phần còn lại. Một report được tạo thành công cũng không chứng minh toàn bộ ma trận đã được thực thi.

Bài này giải thích cách phân biệt kết quả đầy đủ với báo cáo từ lần chạy bị ngắt, cách mô hình hóa trạng thái, tính coverage, bảo toàn kết quả một phần, xử lý retry/resume và trình bày giới hạn của kết luận trong báo cáo.

## 1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| Test run | Một lần thực thi có run ID, phạm vi, cấu hình và môi trường xác định |
| Test suite | Nhóm test được chọn để thực thi trong run |
| Test case | Một đơn vị kiểm tra cụ thể |
| Attempt | Một lần thực thi của test case hoặc shard; có thể có nhiều attempt do retry |
| Execution status | Trạng thái thực thi của run, suite, shard hoặc test |
| Test outcome | Kết quả đánh giá của test đã thực thi, ví dụ pass hoặc fail |
| Report | Bản ghi tổng hợp trạng thái, kết quả, metadata và bằng chứng |
| Artifact | Log, screenshot, trace, video, XML/JSON report và file bằng chứng |

Một run có thể có nhiều suite; mỗi suite có nhiều test case; mỗi test case có thể có một hoặc nhiều attempt. Báo cáo cần giữ các cấp này riêng để tránh cộng trùng hoặc suy diễn sai.

## 2. Kết quả đầy đủ là gì?

Kết quả đầy đủ là kết quả có đủ dữ liệu cho toàn bộ phạm vi đã được xác định trước khi chạy. Để xem một run là hoàn tất về mặt thực thi, cần xác nhận:

- Phạm vi test dự kiến đã được chốt, có thể truy vết theo suite version hoặc manifest.
- Mỗi test case thuộc phạm vi đều có trạng thái cuối hợp lệ, hoặc được loại khỏi phạm vi theo policy đã định nghĩa trước.
- Không còn test, shard hoặc worker ở trạng thái RUNNING hoặc QUEUED mà chưa được xử lý.
- Các test bị skip có lý do và quy tắc áp dụng rõ ràng.
- Kết quả retry đã được tổng hợp theo policy, không đếm trùng các attempt.
- Metadata về commit, cấu hình, môi trường và thời điểm thực thi có đủ để diễn giải.
- Report và artifact cần thiết đã được thu thập hoặc ghi nhận rõ phần bị thiếu.

Đầy đủ không đồng nghĩa tất cả test pass. Một run có 95 test pass và 5 test fail vẫn có thể là COMPLETED nếu toàn bộ phạm vi đã thực thi và kết quả đã được chốt. Khi đó run là hoàn tất với lỗi kiểm thử, ví dụ COMPLETED_WITH_FAILURES.

## 3. Báo cáo từ lần chạy bị ngắt là gì?

Báo cáo từ lần chạy bị ngắt phản ánh trạng thái tại thời điểm việc thực thi dừng lại hoặc không thể tiếp tục. Nó có thể chứa kết quả hợp lệ của các test đã hoàn tất trước thời điểm ngắt, cùng dữ liệu một phần của test đang chạy, nhưng không đại diện cho toàn bộ phạm vi dự kiến.

Nguyên nhân phổ biến gồm pipeline vượt timeout, runner hoặc container mất kết nối, database/browser grid/service phụ thuộc gặp sự cố, người vận hành hủy run, fail-fast dừng test còn lại, deployment thay đổi giữa lúc chạy, process bị kill do thiếu tài nguyên hoặc collector ngừng nhận dữ liệu.

Run bị ngắt vẫn nên có báo cáo. Báo cáo giúp bảo toàn những gì đã quan sát được, chỉ ra phần chưa chạy và cung cấp bằng chứng để điều tra hoặc quyết định chạy tiếp. Trạng thái phải thể hiện rõ PARTIAL, INTERRUPTED, CANCELLED hoặc tên tương đương theo policy.

## 4. Ba lớp trạng thái

Không nên dùng một trường status để biểu diễn mọi ý nghĩa. Nên tách ít nhất ba lớp: run status cho toàn bộ lần chạy; execution status cho từng suite, shard hoặc test case; test outcome cho kết quả của test đã thực thi.

### Run status tham khảo

| Run status | Ý nghĩa |
| --- | --- |
| PLANNED | Run đã được tạo nhưng chưa bắt đầu |
| RUNNING | Đang thực thi |
| COMPLETED | Toàn bộ phạm vi đã có trạng thái cuối hợp lệ |
| COMPLETED_WITH_FAILURES | Toàn bộ phạm vi đã kết thúc nhưng có test fail/error |
| PARTIAL | Đã có kết quả nhưng còn phần chưa hoàn tất |
| INTERRUPTED | Việc thực thi bị gián đoạn bởi sự cố hoặc dừng bất thường |
| CANCELLED | Run bị hủy theo yêu cầu hoặc policy |
| BLOCKED | Không thể bắt đầu hoặc tiếp tục do điều kiện tiên quyết |
| INFRA_ERROR | Hạ tầng ngăn việc thực thi hoặc thu thập kết quả |

### Execution status tham khảo

| Execution status | Ý nghĩa |
| --- | --- |
| NOT_SCHEDULED | Chưa được đưa vào worker |
| QUEUED | Đang chờ worker hoặc tài nguyên |
| RUNNING | Đã bắt đầu nhưng chưa có kết quả cuối |
| COMPLETED | Đã kết thúc và có outcome |
| TIMED_OUT | Vượt thời hạn |
| CANCELLED | Bị hủy |
| LOST | Mất heartbeat hoặc không xác định được worker |
| BLOCKED | Không đáp ứng điều kiện để chạy |
| SKIPPED | Không chạy theo policy có lý do |

### Test outcome tham khảo

| Outcome | Ý nghĩa |
| --- | --- |
| PASSED | Assertion và điều kiện của test đạt |
| FAILED | Test chạy được nhưng kết quả không đúng kỳ vọng |
| ERROR | Test không thể hoàn thành do exception hoặc harness/setup error |
| SKIPPED | Test được loại khỏi thực thi theo điều kiện hoặc policy |
| ABORTED | Test đã bắt đầu nhưng bị hủy trước khi có outcome cuối |
| UNKNOWN | Không đủ dữ liệu để xác định outcome |

Ví dụ: run status có thể là INTERRUPTED, một test case có outcome PASSED, một test case khác FAILED, test đang chạy có execution status ABORTED và các test chưa được lập lịch là NOT_SCHEDULED. Đây là mô tả chính xác hơn một nhãn FAIL chung.

## 5. Ví dụ ma trận kết quả một phần

Giả sử suite có 100 test case trong phạm vi:

| Trạng thái tại thời điểm chốt | Số lượng |
| --- | ---: |
| PASSED | 68 |
| FAILED | 5 |
| ERROR | 2 |
| SKIPPED theo policy | 5 |
| RUNNING/ABORTED/UNKNOWN | 3 |
| NOT_SCHEDULED | 17 |
| **Tổng** | **100** |

Trong ví dụ này, 75 test có outcome cuối (68 pass, 5 fail, 2 error), 5 test được skip hợp lệ, còn 20 test chưa có kết quả cuối hoặc chưa chạy. Báo cáo không thể gọi đây là kết quả đầy đủ cho toàn bộ 100 test.

Nếu policy định nghĩa 5 test SKIPPED nằm ngoài phạm vi bắt buộc, báo cáo phải nêu rõ điều đó. Không được âm thầm bỏ chúng khỏi mẫu số sau khi run đã bắt đầu.

## 6. Tính coverage và pass rate đúng cách

Coverage và pass rate trả lời hai câu hỏi khác nhau. Execution coverage cho biết bao nhiêu test trong phạm vi đã có outcome cuối:

~~~text
Execution coverage =
    Tests with final outcome / Planned in-scope tests * 100
~~~

Với ví dụ trên, nếu 75 test có outcome cuối trên tổng 100 test trong phạm vi, coverage là 75%.

Pass rate nên nêu rõ mẫu số. Một cách tính phổ biến là số test pass chia cho số test có outcome PASSED hoặc FAILED; một số hệ thống tính ERROR vào mẫu số đánh giá. Cần định nghĩa policy và ghi rõ.

~~~text
Pass rate (completed assertions) =
    Passed / (Passed + Failed) * 100
~~~

Theo cách tính này, pass rate là 68/(68+5) = 93,15%. Nếu tính cả 2 ERROR vào mẫu số, tỷ lệ là 68/75 = 90,67%. Báo cáo cần ghi công thức đang dùng.

Không được trình bày 93,15% như pass rate của toàn bộ suite khi chỉ 75/100 test có outcome cuối. Hãy ghi rõ pass rate chỉ áp dụng cho test có assertion outcome và execution coverage là 75%.

SKIPPED có thể là kết quả hợp lệ theo điều kiện đã định nghĩa; NOT_SCHEDULED là test chưa được chạy. Hai trạng thái này có ý nghĩa khác nhau và không nên gộp.

## 7. Thời điểm và nguyên nhân ngắt

Một báo cáo từ run bị ngắt cần ghi run_id, report revision, started_at, interrupted_at, closed_at, close_reason và nguồn phát sinh sự kiện. Cũng cần lưu commit/build version, test suite version, môi trường, cấu hình, matrix snapshot, worker cuối cùng gửi heartbeat, test/shard đang chạy và artifact thu được trước khi dừng.

Các close_reason có thể gồm TIMEOUT, USER_CANCELLED, RUNNER_LOST, INFRASTRUCTURE_FAILURE, FAIL_FAST, RESOURCE_EXHAUSTED hoặc COLLECTOR_FAILURE.

Không suy ra nguyên nhân chỉ từ việc report bị thiếu. Nếu chưa xác định được, ghi UNKNOWN và nêu bằng chứng còn thiếu. Worker mất heartbeat không chứng minh test assertion fail.

## 8. Bảo toàn kết quả một phần

Khi run bị ngắt, cần giữ nguyên kết quả đã hoàn tất trước đó. Không xóa report, không chuyển test đã pass thành UNKNOWN và không biến test chưa chạy thành SKIPPED chỉ để báo cáo có vẻ gọn hơn.

- Giữ outcome cuối của test đã hoàn tất.
- Với test đang chạy, ghi ABORTED/UNKNOWN hoặc execution status phù hợp; không tự tạo pass/fail.
- Với test chưa bắt đầu, ghi NOT_SCHEDULED.
- Với test bị block, ghi BLOCKED và reason code.
- Với artifact chỉ ghi được một phần, đánh dấu partial artifact.
- Ghi timestamp của lần cập nhật cuối cùng và report revision.
- Giữ raw report để có thể tái kiểm tra cách aggregator tổng hợp.

Nếu collector ngừng hoạt động, cần phân biệt test không chạy với test có thể đã chạy nhưng report chưa được thu thập. Khi không có bằng chứng, dùng UNKNOWN/LOST và tránh suy đoán.

## 9. Retry và chọn kết quả cuối

Retry tạo nhiều attempt cho cùng test case. Báo cáo cần giữ lịch sử từng attempt và chỉ chọn một kết quả chính theo retry policy.

| Test | Attempt 1 | Attempt 2 | Kết quả tổng hợp |
| --- | --- | --- | --- |
| T-014 | FAILED | PASSED | PASSED_AFTER_RETRY hoặc FLAKY theo policy |
| T-015 | TIMED_OUT | PASSED | PASSED_AFTER_RETRY; giữ timeout history |
| T-016 | PASSED | Không retry | PASSED |
| T-017 | RUNNER_LOST | Không retry | UNKNOWN/INTERRUPTED |

Không cộng số test của tất cả attempt như thể chúng là các test case khác nhau. Nếu retry chạy lại toàn bộ suite, attempt trước và sau có thể chứa kết quả trùng. Aggregator phải dùng test ID, attempt ID và policy chọn kết quả.

Nếu một test fail rồi pass khi retry, không xóa lần fail đầu. Lịch sử đó có thể cho thấy flaky test, môi trường không ổn định hoặc lỗi timing. Báo cáo nên phân biệt PASSED, PASSED_AFTER_RETRY, FLAKY, FAILED và INCOMPLETE theo định nghĩa của dự án.

## 10. Phân biệt resume với rerun

Resume tiếp tục một run bị ngắt dựa trên checkpoint hoặc trạng thái đã lưu. Rerun tạo một lần thực thi mới, thường chạy lại toàn bộ hoặc một phần phạm vi.

| Đặc điểm | Resume | Rerun |
| --- | --- | --- |
| Run identity | Thường giữ run ID gốc và thêm segment/resume ID | Tạo run ID mới, có thể tham chiếu parent run |
| Test đã hoàn tất | Giữ kết quả nếu checkpoint đáng tin cậy và môi trường không đổi | Có thể chạy lại theo phạm vi được chọn |
| Test chưa chạy | Tiếp tục từ phần còn thiếu | Được lập lịch trong run mới |
| Môi trường | Cần xác minh vẫn tương thích | Có thể dùng môi trường mới |
| Mục tiêu | Hoàn tất phần còn thiếu | Xác minh lại hoặc tái lập toàn bộ/nhóm test |

Không resume mù quáng nếu commit, dữ liệu, schema, feature flag hoặc môi trường đã thay đổi. Khi điều kiện đầu vào khác, kết quả cũ và mới có thể không thuộc cùng một phép thử. Hãy tạo run mới hoặc đánh dấu rõ các segment có environment fingerprint khác nhau.

Checkpoint an toàn cần được ghi bền vững sau khi test có outcome cuối, gắn với run ID, suite version, commit, environment fingerprint, test ID ổn định và attempt ID. Không ghi COMPLETED trước khi artifact tối thiểu được lưu. Nếu test tạo side effect ngoài checkpoint, resume có thể thực thi lặp thao tác; cần idempotency key hoặc cleanup/compensation phù hợp.

## 11. Báo cáo tạm thời và báo cáo cuối

Báo cáo tạm thời được tạo trong lúc run đang chạy. Nó cần có snapshot timestamp và trạng thái RUNNING/IN_PROGRESS; số liệu có thể thay đổi khi test tiếp tục hoàn tất. Nội dung nên có phạm vi dự kiến, suite/matrix version, số test pass/fail/error/skipped, số test queued/running/not scheduled, coverage, lỗi đã quan sát, worker đang hoạt động và cảnh báo rằng số liệu chưa phải kết quả cuối.

Báo cáo cuối được phát hành khi run đã đóng theo điều kiện hoàn tất hoặc điều kiện dừng. Nếu run bị ngắt, báo cáo cuối vẫn có thể được phát hành nhưng phải mang trạng thái PARTIAL/INTERRUPTED/CANCELLED và giữ rõ phần chưa có kết quả.

Không gọi report là COMPLETE chỉ vì pipeline đã dừng. Pipeline dừng là sự kiện điều phối; completeness phải được xác định từ phạm vi test và trạng thái cuối của từng phần.

## 12. Ví dụ báo cáo khi run bị timeout

Giả sử regression suite có 80 test case. Pipeline timeout khi đã có dữ liệu cho 50 test:

| Trạng thái | Số lượng |
| --- | ---: |
| PASSED | 43 |
| FAILED | 4 |
| ERROR | 3 |
| RUNNING khi timeout | 2 |
| NOT_SCHEDULED | 28 |
| **Tổng** | **80** |

Tại thời điểm chốt, run status là INTERRUPTED, close reason là TIMEOUT, tests with final outcome là 50/80 = 62,5%, pass rate trên PASSED + FAILED là 43/47 = 91,49%. Có 3 ERROR, 2 test đang chạy khi timeout và 28 test chưa được lập lịch.

Kết luận hợp lệ: 4 test đã fail trong phần được thực thi; 3 test gặp error; coverage mới đạt 62,5%. Không thể kết luận toàn bộ regression suite pass hoặc fail với tỷ lệ 91,49%. Tỷ lệ đó chỉ áp dụng cho test có assertion outcome.

## 13. Ví dụ report dạng YAML

Report máy đọc được nên giữ summary, close reason, phạm vi dự kiến, trạng thái từng test và attempt history. Ví dụ:

~~~yaml
run_id: regression-8421
report_revision: 3
run_status: INTERRUPTED
close_reason: TIMEOUT
started_at: 2026-12-11T02:00:00Z
interrupted_at: 2026-12-11T02:45:00Z
scope:
  suite: api-regression
  suite_version: commit-abc123
  planned_tests: 80
summary:
  passed: 43
  failed: 4
  errors: 3
  running_at_stop: 2
  not_scheduled: 28
  tests_with_final_outcome: 50
  execution_coverage_percent: 62.5
  pass_rate_denominator: passed-plus-failed
  pass_rate_percent: 91.49
limitations:
  - 28 tests were not scheduled before timeout
  - 2 tests were running when the run was interrupted
  - Pass rate applies only to tests with assertion outcomes
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Report thực tế cần liệt kê đủ test hoặc shard theo mức chi tiết của hệ thống, không chỉ có số tổng. Các reference phải trỏ tới artifact thực tế; không tự tạo đường dẫn giả.

## 14. Phân loại nguyên nhân dừng và lỗi test

| Nhóm | Ví dụ | Cách phản ánh |
| --- | --- | --- |
| Product/test failure | Assertion sai, response sai, UI behavior sai | Test outcome FAILED |
| Test harness error | Setup/teardown exception, fixture lỗi | ERROR |
| Environment failure | Browser node, DB hoặc service không sẵn sàng | BLOCKED/ERROR/INFRA_ERROR theo cấp |
| Timeout | Test/job vượt deadline | TIMED_OUT và close reason TIMEOUT |
| Runner loss | Worker mất heartbeat hoặc bị thu hồi | LOST/UNKNOWN |
| User cancellation | Người vận hành dừng run | CANCELLED |
| Fail-fast | Pipeline dừng theo policy sau lỗi nghiêm trọng | INTERRUPTED/STOPPED_BY_POLICY |
| Collector failure | Test có thể chạy nhưng report không được thu thập | UNKNOWN/REPORT_INCOMPLETE |

Không gộp tất cả thành FAILED. Test failure phản ánh behavior được kiểm tra; infrastructure failure phản ánh điều kiện thực thi hoặc thu thập không đáp ứng.

## 15. Tính nhất quán và chống trùng report

CI có thể gửi lại webhook hoặc collector nhận report nhiều lần. Aggregator phải xử lý idempotent để không nhân đôi test counts.

Một khóa nhận dạng có thể gồm:

~~~text
run_id + suite_id + test_id + attempt_id + report_revision
~~~

Nếu cùng khóa và payload giống nhau, bỏ qua lần gửi lặp. Nếu cùng khóa nhưng payload khác, ghi conflict và giữ raw payload để điều tra. Không cho report từ attempt cũ ghi đè attempt mới hơn. Chỉ tăng test count khi một outcome được chọn theo policy. Ghi cả timestamp nhận report và timestamp phát sinh sự kiện.

Không chỉ dùng timestamp của worker để sắp xếp vì đồng hồ giữa runner có thể lệch. Dùng attempt ID, revision hoặc sequence do coordinator quản lý.

## 16. Artifact và bằng chứng khi run bị ngắt

Artifact có thể được tạo một phần. Ví dụ video browser chưa đóng file, XML report chưa flush, trace chưa được export hoặc log bị cắt khi process bị kill.

Báo cáo nên phân biệt COMPLETE (artifact đã được đóng và xác minh), PARTIAL (có nội dung nhưng bị ngắt giữa chừng), MISSING (artifact dự kiến không được tạo hoặc không thu thập được), CORRUPT (artifact tồn tại nhưng không đọc/parse được) và UNKNOWN (chưa xác định được trạng thái artifact).

Thu thập tối thiểu console log, application log, test report thô, screenshot/video/trace nếu đã được ghi, worker log, heartbeat, exit code, environment manifest, commit, cấu hình và timeline timeout/cancellation/collector events.

Không sửa raw artifact để làm nó trông hoàn chỉnh. Nếu cần tạo report tổng hợp từ artifact một phần, hãy lưu nó như derived report và giữ reference tới nguồn gốc.

## 17. Quyết định CI gate khi run chưa đầy đủ

| Điều kiện | Kết quả gate tham khảo |
| --- | --- |
| Toàn bộ phạm vi hoàn tất, không có test fail/error | PASS |
| Toàn bộ phạm vi hoàn tất, có test fail/error | FAIL |
| Run bị ngắt, coverage chưa đủ | INCOMPLETE hoặc INFRA_FAILURE |
| Run bị hủy theo yêu cầu | CANCELLED |
| Một phần test bị block bởi dependency | BLOCKED/INCOMPLETE |
| Report collector lỗi, không xác minh được kết quả | REPORT_INVALID hoặc INCOMPLETE |

Không chuyển PARTIAL thành PASS chỉ vì phần đã chạy không có lỗi. Với một số pipeline, có thể cho phép tiếp tục bước không phụ thuộc; điều kiện đó cần được định nghĩa rõ theo risk policy.

Nếu fail-fast dừng run sau một defect nghiêm trọng, gate có thể FAIL vì defect đã được xác nhận, đồng thời report vẫn phải ghi coverage chưa đầy đủ. Gate result và report completeness là hai thuộc tính độc lập.

## 18. Quy trình xử lý khi run bị ngắt

1. Chốt snapshot và ghi thời điểm phát hiện.
2. Thu thập run status, close reason và trạng thái worker.
3. Đối chiếu danh sách test dự kiến với test có report.
4. Giữ nguyên outcome của test đã hoàn tất.
5. Đánh dấu test đang chạy, chưa chạy hoặc mất trạng thái theo đúng execution status.
6. Thu thập artifact hoàn chỉnh và một phần; ghi rõ completeness.
7. Tính coverage và pass rate với mẫu số được công bố.
8. Xác định có thể resume hay cần tạo rerun mới.
9. Phát hành report PARTIAL/INTERRUPTED có limitations.
10. Sau khi resume/rerun, phát hành revision hoặc run mới có liên kết tới lần trước.

Không xóa báo cáo lần chạy bị ngắt sau khi rerun thành công. Report cũ là bằng chứng về sự cố và có thể giúp nhận diện flaky test hoặc vấn đề hạ tầng.

## 19. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xem pipeline dừng là run đã hoàn tất | Report thiếu test nhưng mang nhãn complete | Đối chiếu với phạm vi dự kiến |
| Coi test chưa chạy là pass hoặc skip | Coverage bị thổi phồng | Dùng NOT_SCHEDULED/UNKNOWN |
| Gộp run interruption với assertion failure | Không phân biệt defect và hạ tầng | Tách run status, execution status, outcome |
| Chỉ báo pass rate của phần đã chạy | Người đọc hiểu nhầm là tỷ lệ toàn suite | Báo coverage và mẫu số cùng pass rate |
| Xóa attempt fail sau retry pass | Mất dấu hiệu flaky | Giữ attempt history |
| Resume sau khi môi trường đã đổi | Trộn kết quả từ điều kiện khác nhau | Kiểm tra environment fingerprint hoặc tạo run mới |
| Đếm tất cả retry thành test riêng | Test count bị nhân lên | Chọn attempt theo policy |
| Report một phần bị coi là raw report hoàn chỉnh | Kết luận dựa trên bằng chứng thiếu | Đánh dấu artifact completeness |
| Không ghi close reason | Không xác định được nguyên nhân dừng | Ghi timeout/cancel/runner loss/infra reason |
| Report trùng làm tăng counts | Số liệu tổng hợp sai | Idempotency key và revision |

## 20. Checklist phân biệt kết quả đầy đủ và report bị ngắt

Trước khi đánh dấu run là COMPLETED, hãy xác nhận:

- [ ] Phạm vi test đã được chốt và có version/snapshot.
- [ ] Tất cả test in-scope có trạng thái cuối hoặc được loại theo policy đã định nghĩa trước.
- [ ] Không còn test/shard/worker RUNNING, QUEUED hoặc LOST chưa được xử lý.
- [ ] Test outcome được tách khỏi execution status.
- [ ] Retry được tổng hợp theo policy và không đếm trùng.
- [ ] Coverage và pass rate có công thức, tử số và mẫu số rõ.
- [ ] SKIPPED, NOT_SCHEDULED, BLOCKED và UNKNOWN được phân biệt.
- [ ] Artifact được đánh dấu COMPLETE/PARTIAL/MISSING/CORRUPT.
- [ ] Commit, suite version, environment và config được ghi nhận.
- [ ] Nếu run bị ngắt, close reason và thời điểm ngắt được lưu.
- [ ] Báo cáo nêu rõ phần chưa chạy và giới hạn kết luận.
- [ ] CI gate không coi kết quả partial là PASS.
- [ ] Resume/rerun có run/attempt identity và liên kết lịch sử.
- [ ] Raw report và bằng chứng gốc vẫn được bảo toàn.

Phân biệt kết quả đầy đủ với báo cáo từ lần chạy bị ngắt là yêu cầu cốt lõi để diễn giải đúng chất lượng và độ bao phủ của một đợt kiểm thử. Kết quả đầy đủ cần bao phủ toàn bộ phạm vi đã chốt và có trạng thái cuối cho từng phần; báo cáo bị ngắt chỉ phản ánh những gì đã quan sát tại thời điểm dừng. Khi tách run status, execution status và test outcome, công bố coverage/pass rate đúng mẫu số, giữ lịch sử retry và artifact, đồng thời nêu rõ close reason, nhóm có thể đưa ra quyết định dựa trên bằng chứng mà không biến dữ liệu một phần thành kết luận toàn diện.
