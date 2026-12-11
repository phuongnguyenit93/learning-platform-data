# Tổng hợp báo cáo khi một phần ma trận chưa hoàn tất

Một đợt kiểm thử có thể được chia thành nhiều phần chạy song song theo browser, hệ điều hành, cấu hình, nhóm test, dữ liệu, tenant hoặc shard. Khi một số phần đã kết thúc nhưng phần khác vẫn đang chạy, bị timeout hoặc chưa được cấp worker, hệ thống cần tạo báo cáo tổng hợp phản ánh đúng trạng thái tại thời điểm chốt. Báo cáo phải cho biết phần nào đã có kết quả, phần nào chưa có, mức độ bao phủ thực tế và những kết luận nào còn bị giới hạn bởi dữ liệu thiếu.

Điểm khó của báo cáo một phần là phân biệt trạng thái thực thi với kết quả kiểm thử. Một shard chưa chạy không phải là shard pass; một shard đang chạy không phải là shard fail; một shard có test fail nhưng đã hoàn tất vẫn là phần đã thực thi. Nếu gộp các trạng thái này thành một nhãn chung, người đọc có thể hiểu nhầm một ma trận chưa hoàn chỉnh thành một đợt kiểm thử thành công.

Bài này trình bày cách mô hình hóa ma trận, xác định trạng thái từng phần, tính coverage, tổng hợp kết quả một cách bảo toàn thông tin và phát hành báo cáo tạm thời hoặc báo cáo cuối cùng có thể truy vết.

## 1. Ma trận kiểm thử và đơn vị công việc

Ma trận kiểm thử mô tả các tổ hợp cần được thực thi. Mỗi chiều của ma trận đại diện cho một biến cần kiểm tra, chẳng hạn:

- Browser và browser version.
- Hệ điều hành hoặc container image.
- Viewport hoặc thiết bị.
- Database engine/version.
- Locale, timezone hoặc feature flag.
- Test suite, test group hoặc package.
- Tenant, dataset hoặc cấu hình tích hợp.

Ví dụ ma trận cross-browser và viewport:

| Cell | Browser | Viewport | Test group |
| --- | --- | --- | --- |
| C01 | Chrome | Desktop | Checkout |
| C02 | Chrome | Mobile | Checkout |
| C03 | Firefox | Desktop | Checkout |
| C04 | Firefox | Mobile | Checkout |
| C05 | Edge | Desktop | Checkout |
| C06 | Edge | Mobile | Checkout |

Trong ví dụ này có sáu cell dự kiến. Một cell có thể được chạy như một shard/job riêng hoặc là một phần trong job lớn hơn. Cần xác định rõ đơn vị báo cáo: cell, shard, job, test class hay test case. Không trộn các cấp này trong cùng một phép đếm.

### Phân biệt cell và shard

- Cell là một tổ hợp cấu hình trong ma trận cần có kết quả.
- Shard là một đơn vị phân chia công việc để thực thi; một shard có thể xử lý một hoặc nhiều cell.
- Job là đơn vị lập lịch của CI; một job có thể chạy một shard hoặc nhiều shard.
- Test case là đơn vị kiểm tra nghiệp vụ hoặc kỹ thuật nằm bên trong cell.

Nếu một job chạy ba cell, job hoàn tất không có nghĩa cả ba cell đều hoàn tất. Báo cáo nên giữ trạng thái ở cấp cell, sau đó mới tổng hợp lên cấp shard/job/run.

## 2. Phân biệt trạng thái thực thi và kết quả test

Trạng thái thực thi cho biết công việc đã đi đến đâu. Kết quả test cho biết những test đã thực thi có kết quả gì. Hai khái niệm này cần được lưu riêng.

| Execution status | Ý nghĩa | Có kết quả test cuối cùng không? |
| --- | --- | --- |
| PLANNED | Đã nằm trong ma trận nhưng chưa được lập lịch | Không |
| QUEUED | Đang chờ worker hoặc tài nguyên | Không |
| RUNNING | Đang được thực thi | Chưa có kết quả cuối |
| COMPLETED | Đã kết thúc bình thường và đã chốt kết quả | Có |
| FAILED_TO_START | Không khởi tạo được môi trường hoặc worker | Không hoặc chỉ có lỗi setup |
| TIMED_OUT | Vượt quá thời hạn thực thi | Có thể có kết quả một phần |
| CANCELLED | Bị hủy theo yêu cầu hoặc do pipeline | Có thể có kết quả một phần |
| BLOCKED | Không thể chạy vì dependency hoặc điều kiện tiên quyết | Không |
| SKIPPED | Được loại khỏi lần chạy theo policy có ghi nhận | Không |
| LOST | Mất heartbeat hoặc không xác định được trạng thái worker | Chưa xác định |

Kết quả test ở cấp test case có thể là PASSED, FAILED, ERROR, SKIPPED hoặc NOT_RUN. Một cell có execution status COMPLETED vẫn có thể chứa test case FAILED. Ngược lại, cell TIMED_OUT có thể có một số test đã pass trước khi hết thời gian, nhưng không được xem như cell đã hoàn tất đầy đủ.

Không dùng một trường status duy nhất để biểu diễn cả hai lớp. Nên có ít nhất execution_status và test_outcome_summary.

## 3. Mô hình dữ liệu cho một cell

Một cell nên có định danh ổn định và metadata đủ để đối chiếu với ma trận dự kiến:

| Field | Mục đích |
| --- | --- |
| run_id | Định danh toàn bộ đợt kiểm thử |
| matrix_id | Phiên bản hoặc định danh ma trận |
| cell_id | Định danh tổ hợp cấu hình |
| shard_id | Đơn vị công việc được giao |
| dimensions | Các giá trị browser, OS, DB, viewport, locale... |
| execution_status | Trạng thái thực thi |
| started_at / ended_at | Thời điểm bắt đầu và kết thúc |
| attempt | Lần thực thi hoặc retry |
| expected_tests | Số test dự kiến trong cell |
| executed_tests | Số test đã bắt đầu hoặc có kết quả |
| passed / failed / errors / skipped | Tổng hợp kết quả test |
| artifact_refs | Log, report, screenshot, trace và file bằng chứng |
| worker_id | Worker/runner thực tế xử lý cell |
| updated_at | Thời điểm trạng thái được cập nhật gần nhất |

Dimensions phải lấy từ cấu hình thực tế hoặc returned capabilities của worker khi có thể. Ví dụ browser version được yêu cầu và browser version thực tế có thể khác nhau; báo cáo cần giữ cả hai nếu sự khác biệt có ý nghĩa.

## 4. Xác định trạng thái tổng thể của ma trận

Trạng thái tổng thể cần trả lời hai câu hỏi:

1. Ma trận đã hoàn thành thực thi chưa?
2. Các test đã thực thi cho kết quả tốt hay có lỗi?

Một quy tắc tổng hợp tham khảo:

| Điều kiện tại thời điểm chốt | Run status đề xuất |
| --- | --- |
| Tất cả cell đã có trạng thái cuối và không có cell bị loại ngoài policy | COMPLETED |
| Còn cell PLANNED, QUEUED, RUNNING hoặc BLOCKED | IN_PROGRESS |
| Đã chạm deadline, một số cell chưa có kết quả đầy đủ | PARTIAL |
| Có cell FAILED_TO_START, TIMED_OUT, LOST hoặc CANCELLED và run đã đóng | PARTIAL hoặc INTERRUPTED theo policy |
| Không có cell nào chạy được | NOT_EXECUTED hoặc BLOCKED |
| Tất cả cell hoàn tất nhưng có test fail | COMPLETED_WITH_FAILURES |

Tên trạng thái có thể khác theo hệ thống, nhưng ngữ nghĩa phải được định nghĩa rõ. COMPLETED chỉ mô tả mức hoàn tất thực thi; nó không đồng nghĩa tất cả test pass. PARTIAL mô tả độ đầy đủ của ma trận; bên trong partial vẫn có thể có cell pass và cell fail.

### Không suy ra trạng thái chỉ từ số test fail

Một run có zero failed tests nhưng còn hai cell chưa chạy không thể được báo là pass hoàn toàn. Tương tự, một run có test fail trong cell đã hoàn tất và các cell còn lại chưa chạy phải thể hiện đồng thời hai thông tin: đã quan sát thấy lỗi và coverage chưa đầy đủ.

## 5. Tính matrix completeness và test coverage

Coverage cần có mẫu số rõ ràng. Nếu ma trận dự kiến có 20 cell, 15 cell đã hoàn tất, 2 cell đang chạy và 3 cell chưa bắt đầu, tỷ lệ cell hoàn tất là:

\[
\text{Cell completion} = \frac{15}{20} \times 100 = 75\%
\]

Không tính cell RUNNING hoặc QUEUED là cell hoàn tất. Có thể báo riêng execution progress:

\[
\text{Execution progress} =
\frac{\text{Completed cells}+\text{Active cells}}{\text{Planned cells}}
\]

Với ví dụ trên, progress là 17/20 = 85%, trong khi completion vẫn là 75%. Hai chỉ số trả lời hai câu hỏi khác nhau.

Coverage theo test case cũng cần tách riêng:

\[
\text{Test execution coverage} =
\frac{\text{Executed test cases}}{\text{Expected test cases}} \times 100
\]

Không gộp cell coverage và test case coverage thành một tỷ lệ duy nhất nếu mỗi cell có số test khác nhau. Ví dụ một cell chứa 200 test và một cell chỉ chứa 5 test; tính theo cell sẽ cho trọng số ngang nhau, còn tính theo test case sẽ có trọng số theo số lượng test.

### Báo cả tử số và mẫu số

Thay vì chỉ hiển thị “75%”, báo cáo nên ghi “15/20 cell hoàn tất”. Nếu ma trận thay đổi giữa run, phải ghi matrix version hoặc snapshot ID làm căn cứ cho mẫu số.

## 6. Phân biệt phần chưa hoàn tất với phần không áp dụng

Một cell không chạy có thể thuộc nhiều trường hợp khác nhau:

- Chưa được lập lịch do thiếu worker.
- Đang chờ dependency.
- Bị block do môi trường không sẵn sàng.
- Bị hủy do deadline hoặc người vận hành.
- Không áp dụng theo support matrix.
- Bị loại theo policy có phê duyệt.

Không gộp tất cả vào SKIPPED. Nếu cell không áp dụng, cần có lý do, rule hoặc phiên bản support matrix. Nếu cell chưa chạy do thiếu tài nguyên, đó là gap thực thi và phải làm giảm completion coverage.

Một cell SKIPPED hợp lệ chỉ được loại khỏi mẫu số nếu policy ma trận định nghĩa trước rằng cell đó không thuộc phạm vi run. Không được loại cell sau khi thấy nó fail hoặc khó chạy để cải thiện tỷ lệ pass.

## 7. Quy tắc tổng hợp partial results

Aggregator nên tổng hợp theo các quy tắc có tính bảo toàn thông tin:

1. Đối chiếu kết quả thực tế với danh sách cell dự kiến, không chỉ tổng hợp những shard đã gửi report.
2. Giữ lại cell chưa có report như PLANNED, QUEUED, LOST hoặc trạng thái phù hợp; không tự xem là pass.
3. Tách execution status khỏi test outcome.
4. Tổng hợp test counts từ attempt được chọn theo retry policy, không cộng tất cả retry thành test case độc lập.
5. Giữ bằng chứng của mọi attempt, kể cả attempt fail trước khi retry pass.
6. Ghi thời điểm chốt báo cáo và trạng thái có thể thay đổi hay không.
7. Nêu rõ các giới hạn kết luận do cell hoặc test case chưa thực thi.

Nếu report của một cell đến trễ sau khi báo cáo tạm thời đã phát hành, aggregator cần tạo revision mới hoặc cập nhật báo cáo với timestamp/version mới. Không sửa lịch sử âm thầm khiến người đọc không biết số liệu đã thay đổi.

## 8. Chọn attempt khi có retry

Một cell có thể có nhiều attempt vì worker crash, timeout, lỗi hạ tầng hoặc retry theo policy. Báo cáo cần phân biệt attempt với cell.

Ví dụ:

| Cell | Attempt | Kết quả | Ghi chú |
| --- | ---: | --- | --- |
| C03 | 1 | TIMED_OUT | Worker mất heartbeat |
| C03 | 2 | COMPLETED | 48 pass, 1 fail |

Cell C03 có kết quả cuối được chọn theo retry policy là COMPLETED với 1 test fail. Attempt đầu vẫn phải được lưu làm bằng chứng. Không cộng 48 pass của attempt 2 với các test có thể đã chạy trong attempt 1, trừ khi có mô hình resume/checkpoint bảo đảm không trùng.

### Quy tắc chọn attempt

- Nếu attempt trước không tạo được test result, attempt sau có thể trở thành attempt được chọn.
- Nếu attempt trước có kết quả một phần và attempt sau chạy lại toàn bộ, chọn một attempt làm kết quả chính; giữ attempt kia trong history.
- Nếu hệ thống resume từ checkpoint, cần xác định test case nào đã hoàn tất và chống ghi nhận trùng.
- Nếu retry pass sau một lần fail, đánh dấu PASSED_AFTER_RETRY hoặc FLAKY theo policy; không xóa lần fail đầu.
- Nếu retry vẫn đang chạy khi deadline đến, cell vẫn là PARTIAL/IN_PROGRESS theo trạng thái chốt, không tự chọn attempt cũ làm kết quả hoàn chỉnh nếu policy không cho phép.

## 9. Xử lý timeout, worker mất kết nối và report đến trễ

Worker có thể dừng gửi heartbeat vì process crash, network partition, runner bị thu hồi hoặc agent bị treo. Không nên chuyển RUNNING sang FAILED ngay khi thiếu một heartbeat. Dùng heartbeat timeout, grace period và trạng thái LOST/UNKNOWN để phân biệt mất liên lạc với kết quả test fail.

Quy trình tham khảo:

1. Ghi nhận heartbeat cuối và thời điểm worker mất liên lạc.
2. Chờ grace period theo policy.
3. Kiểm tra runner/job status nếu nguồn dữ liệu có sẵn.
4. Đóng attempt là LOST hoặc TIMED_OUT nếu không thể khôi phục.
5. Quyết định retry hoặc giữ cell chưa hoàn tất.
6. Khi report đến muộn, xác minh attempt ID và trạng thái run trước khi nhận.

Mỗi report cần có run_id, cell_id, attempt_id và sequence/version. Điều này giúp aggregator từ chối report trùng hoặc report cũ ghi đè trạng thái mới.

## 10. Chống trùng và cập nhật trạng thái idempotent

CI có thể gửi lại webhook hoặc worker có thể retry gửi report. Aggregator cần xử lý cùng một report nhiều lần mà không nhân đôi số test.

Một khóa idempotency có thể gồm:

~~~text
run_id + cell_id + attempt_id + report_revision
~~~

Khi nhận report:

- Nếu khóa đã tồn tại và payload giống nhau, bỏ qua lần gửi lặp.
- Nếu cùng khóa nhưng payload khác, đánh dấu conflict và yêu cầu kiểm tra.
- Nếu report có revision mới hợp lệ, cập nhật trạng thái theo thứ tự version.
- Không cho attempt cũ ghi đè attempt mới hơn.
- Giữ raw report để audit khi aggregator phải xử lý conflict.

Không dùng mỗi cell_id làm khóa nếu một cell có nhiều attempt. Cũng không dùng timestamp đơn lẻ để xác định thứ tự khi đồng hồ worker có thể lệch.

## 11. Báo cáo tạm thời và báo cáo cuối cùng

### Báo cáo tạm thời

Báo cáo tạm thời được phát hành khi một số cell đã có kết quả và run vẫn còn hoạt động. Nó giúp người vận hành biết tiến độ, phát hiện lỗi sớm và quyết định có cần can thiệp.

Nội dung nên có:

- Run ID và matrix version.
- Snapshot time và report revision.
- Số cell completed, active, queued, blocked và chưa bắt đầu.
- Completion coverage và execution progress.
- Test counts từ các cell/attempt đã được chọn.
- Cell fail, timeout hoặc mất worker đã biết.
- Các cell chưa có kết quả và lý do nếu xác định được.
- Cảnh báo rằng kết quả chưa đại diện cho toàn ma trận.

### Báo cáo cuối cùng

Báo cáo cuối cùng chỉ phát hành khi điều kiện đóng run đã được đáp ứng: tất cả cell đã kết thúc, hoặc deadline/điều kiện dừng đã đóng run theo policy. Nếu còn cell chưa hoàn tất, báo cáo cuối vẫn phải có trạng thái PARTIAL/INTERRUPTED và liệt kê phần thiếu.

Không gọi báo cáo là FINAL/COMPLETE chỉ vì aggregator đã ngừng chờ. Việc chốt do deadline cần được phân biệt với việc toàn bộ ma trận đã hoàn tất.

## 12. Ví dụ báo cáo ma trận một phần

Giả sử run có sáu cell theo browser và viewport:

| Cell | Browser | Viewport | Execution status | Test summary |
| --- | --- | --- | --- | --- |
| C01 | Chrome | Desktop | COMPLETED | 42 pass, 1 fail |
| C02 | Chrome | Mobile | COMPLETED | 43 pass |
| C03 | Firefox | Desktop | COMPLETED | 40 pass, 2 fail |
| C04 | Firefox | Mobile | RUNNING | Chưa chốt |
| C05 | Edge | Desktop | QUEUED | Chưa chạy |
| C06 | Edge | Mobile | BLOCKED | Browser node chưa sẵn sàng |

Tại thời điểm snapshot:

- 3/6 cell hoàn tất: completion 50%.
- 1/6 cell đang chạy.
- 1/6 cell đang chờ.
- 1/6 cell bị block.
- Trong ba cell hoàn tất có 125 test pass và 3 test fail.
- Các kết quả này chỉ đại diện cho một nửa ma trận cell.

Không được báo “tỷ lệ pass toàn run = 125/128” mà không nêu rõ ba cell còn lại chưa có kết quả. Có thể báo tỷ lệ pass trong phần đã thực thi là 125/128 = 97,66%, kèm nhãn “executed portion only”. Tỷ lệ này không dự đoán kết quả của C04, C05 và C06.

## 13. Cấu trúc báo cáo máy đọc được

Một báo cáo JSON có thể giữ cả summary và danh sách cell:

~~~json
{
  "run_id": "ui-regression-8421",
  "matrix_id": "browser-viewport-v3",
  "report_revision": 4,
  "snapshot_at": "2026-12-11T04:30:00Z",
  "run_status": "PARTIAL",
  "matrix": {
    "planned_cells": 6,
    "completed_cells": 3,
    "active_cells": 1,
    "queued_cells": 1,
    "blocked_cells": 1,
    "completion_percent": 50.0
  },
  "executed_results": {
    "passed": 125,
    "failed": 3,
    "errors": 0,
    "skipped": 0,
    "test_execution_coverage": "3 completed cells only"
  },
  "cells": [
    {
      "cell_id": "C01",
      "execution_status": "COMPLETED",
      "selected_attempt": 1,
      "passed": 42,
      "failed": 1
    },
    {
      "cell_id": "C04",
      "execution_status": "RUNNING"
    },
    {
      "cell_id": "C05",
      "execution_status": "QUEUED"
    },
    {
      "cell_id": "C06",
      "execution_status": "BLOCKED",
      "reason_code": "BROWSER_NODE_UNAVAILABLE"
    }
  ],
  "limitations": [
    "Results do not cover all planned matrix cells.",
    "Pass rate applies only to completed cells."
  ]
}
~~~

Ví dụ chỉ hiển thị một phần danh sách cell để minh họa cấu trúc. Report thực tế phải có đủ cell dự kiến, kể cả cell chưa chạy. Nếu chỉ đưa các cell có report vào JSON, aggregator sẽ không thể phân biệt cell bị bỏ sót với cell không thuộc ma trận.

## 14. Pseudocode cho aggregator

Aggregator nên bắt đầu từ ma trận kế hoạch, sau đó ghép report thực tế vào từng cell. Cách làm này giúp giữ được mẫu số và nhận diện cell chưa có kết quả.

~~~text
planned_cells = load_matrix_snapshot(run_id)
reports = load_reports(run_id)

for cell in planned_cells:
    attempts = reports
        .filter(report.cell_id == cell.id)
        .group_by(attempt_id)

    if attempts is empty:
        cell.execution_status = PLANNED_OR_QUEUED
        continue

    validate_report_identity(attempts)
    selected = select_attempt_by_retry_policy(attempts)
    cell.execution_status = derive_execution_status(selected)
    cell.test_summary = summarize_selected_attempt(selected)
    cell.attempt_history = preserve_all_attempts(attempts)

summary = aggregate_cells(planned_cells)
summary.completion = completed_cells / planned_cells
summary.status = derive_run_status(planned_cells, close_reason)

publish_report(summary, revision, snapshot_time)
~~~

Hàm chọn attempt và suy ra run status phải được định nghĩa theo policy của dự án. Không nên để từng report worker tự quyết định trạng thái tổng thể.

## 15. Điều kiện đóng run và deadline

Một đợt kiểm thử có thể kết thúc theo nhiều điều kiện:

- Tất cả cell đã có trạng thái cuối.
- Đạt deadline đã cấu hình.
- Người vận hành chủ động hủy run.
- Có lỗi hạ tầng khiến không thể tiếp tục.
- Chính sách fail-fast dừng phần còn lại sau một lỗi nghiêm trọng.

Report cần ghi close_reason và closed_at. Nếu đóng do deadline, trạng thái nên phản ánh partial completion. Nếu đóng do fail-fast, phải liệt kê cell bị cancel hoặc chưa chạy do policy. Không được coi cell chưa được schedule là test pass.

Fail-fast là lựa chọn vận hành, không phải phép đo coverage. Một run bị dừng sớm có thể đã phát hiện blocker quan trọng, nhưng không có đủ dữ liệu để kết luận các cell còn lại.

## 16. Phân loại lỗi và mức độ ảnh hưởng

Khi tổng hợp, phân biệt lỗi test với lỗi hạ tầng:

| Nhóm | Ví dụ | Tác động tới báo cáo |
| --- | --- | --- |
| Product/test failure | Assertion fail, response sai, UI behavior sai | Test outcome FAILED |
| Test harness error | Setup/teardown exception, fixture lỗi | Test ERROR hoặc cell setup failure |
| Environment failure | Browser node unavailable, DB không sẵn sàng | Cell BLOCKED/FAILED_TO_START |
| Execution timeout | Test hoặc job vượt deadline | TIMED_OUT; có thể có kết quả một phần |
| Worker loss | Runner mất heartbeat, process bị thu hồi | LOST/UNKNOWN cho tới khi chốt |
| Policy cancellation | Fail-fast hoặc người vận hành dừng run | CANCELLED với close reason |

Không gộp lỗi hạ tầng vào số test assertion fail. Đồng thời, không bỏ chúng khỏi báo cáo: chúng làm giảm độ bao phủ thực thi và có thể ngăn việc đưa ra kết luận về chất lượng.

## 17. Đánh giá mức độ tin cậy của kết luận

Báo cáo partial cần nêu rõ kết luận nào có thể đưa ra và kết luận nào chưa đủ bằng chứng.

Có thể kết luận:

- Một test cụ thể đã fail trong cell đã hoàn tất.
- Một browser/OS combination đã có kết quả trong attempt được chọn.
- Một cell bị block do nguyên nhân hạ tầng đã ghi nhận.
- Phần ma trận đã hoàn tất chiếm một tỷ lệ xác định.

Chưa thể kết luận:

- Toàn bộ ma trận pass khi còn cell chưa chạy.
- Một cấu hình không có defect khi chưa có kết quả của cell đó.
- Tỷ lệ fail của toàn suite bằng tỷ lệ fail trong phần đã thực thi nếu các cell có quy mô khác nhau.
- Lỗi chỉ thuộc một browser nếu các browser khác chưa chạy.
- Test flaky chỉ từ một lần fail và một lần retry pass mà không giữ điều kiện attempt.

Nếu cell có số lượng test khác nhau, cần báo cả số test và số cell. Nếu một nhóm test quan trọng chưa chạy, nêu tên nhóm đó thay vì chỉ đưa phần trăm tổng quát.

## 18. Bằng chứng và khả năng truy vết

Mỗi dòng tổng hợp nên dẫn được tới report gốc hoặc artifact tương ứng. Bằng chứng hữu ích gồm:

- Run ID, matrix ID/version và report revision.
- Cell ID, shard ID, worker ID và attempt ID.
- Build/commit, test suite version và environment manifest.
- Browser/driver, OS/container, DB version và cấu hình thực tế.
- Start/end time, heartbeat cuối và close reason.
- Raw test report, application log, browser console, screenshot/video.
- Trace ID, request ID hoặc correlation ID nếu lỗi đi qua nhiều service.
- Retry history và rule chọn attempt.

Đường dẫn artifact phải ổn định, phân biệt cell/attempt và tuân theo quyền truy cập. Không đưa secret hoặc dữ liệu cá nhân vào báo cáo tổng hợp.

## 19. Các lỗi thường gặp khi tổng hợp partial report

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ tổng hợp shard đã gửi report | Cell bị thiếu biến mất khỏi mẫu số | Bắt đầu từ matrix snapshot dự kiến |
| Coi QUEUED/RUNNING là pass | Báo cáo lạc quan sai | Tách execution status và test outcome |
| Gộp timeout vào assertion failure | Không phân biệt lỗi sản phẩm và hạ tầng | Phân loại failure theo layer |
| Cộng kết quả của mọi retry | Đếm trùng test case | Chọn attempt chính và giữ history riêng |
| Xóa attempt fail khi retry pass | Che flaky behavior | Giữ mọi attempt và đánh dấu passed-after-retry |
| Chỉ báo phần trăm, không có mẫu số | Người đọc không biết quy mô thiếu | Báo tử số/mẫu số và matrix version |
| Đưa cell không áp dụng ra khỏi mẫu số sau khi chạy | Làm đẹp coverage | Chỉ loại theo policy có trước và ghi lý do |
| Report đến trễ ghi đè trạng thái mới | Trạng thái run lùi về quá khứ | Dùng attempt ID, revision và version ordering |
| Đóng run nhưng vẫn ghi COMPLETED | Nhầm deadline với hoàn tất | Ghi close reason và PARTIAL/INTERRUPTED |
| Không lưu artifact theo cell | Không thể điều tra lỗi cụ thể | Liên kết raw report và evidence refs |

## 20. Checklist phát hành báo cáo một phần

Trước khi phát hành partial report, hãy xác nhận:

- [ ] Có matrix snapshot/version xác định mẫu số.
- [ ] Mọi cell dự kiến đều xuất hiện trong báo cáo.
- [ ] Cell, shard, job và test case được phân biệt rõ.
- [ ] Execution status và test outcome được lưu riêng.
- [ ] Cell chưa chạy, đang chạy, bị block hoặc bị hủy có lý do/trạng thái rõ.
- [ ] Completion và progress có công thức và mẫu số minh bạch.
- [ ] Test pass/fail chỉ tính từ attempt được chọn theo retry policy.
- [ ] Attempt fail, timeout và retry history vẫn được lưu.
- [ ] Report trùng hoặc đến trễ được xử lý idempotent.
- [ ] Snapshot time, report revision và close reason được ghi.
- [ ] Kết luận giới hạn theo phần ma trận đã thực thi.
- [ ] Artifact và raw report truy vết được theo run/cell/attempt.
- [ ] Secret và dữ liệu cá nhân không bị đưa vào report.
- [ ] Báo cáo cuối cùng chỉ dùng trạng thái COMPLETED khi điều kiện hoàn tất thực sự được đáp ứng.

Tổng hợp báo cáo khi một phần ma trận chưa hoàn tất là công việc bảo toàn trạng thái, mẫu số và lịch sử thực thi. Bắt đầu từ ma trận dự kiến, theo dõi từng cell và attempt, tách trạng thái thực thi khỏi kết quả test, tính coverage minh bạch và ghi rõ thời điểm chốt sẽ giúp người đọc hiểu chính xác phần nào đã được kiểm tra. Báo cáo tốt vẫn hữu ích khi chưa đủ dữ liệu: nó chỉ ra lỗi đã quan sát, phần còn thiếu, nguyên nhân chưa chạy và giới hạn của kết luận, đồng thời giữ bằng chứng để tiếp tục hoặc tái lập đợt kiểm thử.
