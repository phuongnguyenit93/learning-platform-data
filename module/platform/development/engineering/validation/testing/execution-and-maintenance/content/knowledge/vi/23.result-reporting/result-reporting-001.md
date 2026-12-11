# Chuẩn hóa trạng thái pass, fail, error, skipped, aborted và blocked

Một đợt kiểm thử có thể chạy qua nhiều test runner, môi trường và pipeline. Mỗi công cụ lại dùng cách gọi khác nhau cho kết quả: có nơi trả về `passed`, `failed`, `timedOut`, `interrupted` hoặc `pending`; báo cáo JUnit phân biệt `failure`, `error` và `skipped`; hệ thống điều phối CI còn có trạng thái job bị hủy hoặc không thể khởi chạy. Nếu giữ nguyên cách gọi riêng của từng công cụ, báo cáo tổng hợp khó so sánh và người đọc không biết chính xác test đã chạy, thất bại, bị bỏ qua hay chưa thể bắt đầu.

Chuẩn hóa sáu trạng thái `pass`, `fail`, `error`, `skipped`, `aborted` và `blocked` tạo ra một ngôn ngữ chung cho test case, suite và báo cáo CI/CD. Quy tắc quan trọng là phải ghi nhận đúng điều đã xảy ra: assertion sai là `fail`; quá trình thực thi gặp lỗi khiến không thể đưa ra kết quả hợp lệ là `error`; test được chủ động bỏ qua là `skipped`; test đang chạy bị ngắt là `aborted`; điều kiện tiên quyết không sẵn sàng khiến test chưa thể bắt đầu là `blocked`. Trạng thái cuối cùng phải đi cùng lý do, bằng chứng và nguồn tạo kết quả để có thể truy vết.

## 1. Vì sao cần một bộ trạng thái thống nhất?

Trong một pipeline, unit test có thể chạy bằng Jest, integration test chạy bằng một harness riêng và UI test chạy bằng Playwright. Các công cụ có thể dùng tên trạng thái hoặc quy tắc exit code khác nhau. Khi tổng hợp, nhóm cần trả lời được những câu hỏi giống nhau:

- Test có thực sự được thực hiện không?
- Kết quả kiểm tra có đáp ứng mong đợi không?
- Có lỗi trong test, trong sản phẩm hay trong môi trường thực thi?
- Test có bị bỏ qua theo chính sách hay không thể chạy vì điều kiện tiên quyết?
- Test đã bắt đầu rồi bị dừng giữa chừng hay đã hoàn tất?
- Kết quả cuối cùng có đến từ lần chạy đầu hay từ một lần retry?

Một trạng thái chỉ có ý nghĩa khi cả nhóm hiểu giống nhau về điều kiện chuyển vào trạng thái đó. Ví dụ, nếu một nhóm dùng `error` cho mọi assertion thất bại, còn nhóm khác chỉ dùng `error` cho exception hoặc sự cố hạ tầng, số liệu chất lượng sẽ không thể so sánh.

Nên định nghĩa bộ trạng thái ở một lớp báo cáo chung. Adapter của từng runner chuyển kết quả riêng sang trạng thái chuẩn; báo cáo vẫn giữ trạng thái gốc, mã thoát, thông báo và dữ liệu của runner để không mất chi tiết khi cần điều tra.

## 2. Định nghĩa sáu trạng thái chuẩn

| Trạng thái | Ý nghĩa | Điều kiện thường gặp | Test đã bắt đầu? |
|---|---|---|---|
| `pass` | Test hoàn tất và tất cả điều kiện kiểm tra bắt buộc đều đạt | Assertion đạt, bước setup và teardown cần thiết hoàn tất | Có |
| `fail` | Test đã thực hiện được nhưng kết quả thực tế không đáp ứng mong đợi | Assertion sai, giá trị trả về sai, giao diện sai hoặc hành vi nghiệp vụ sai | Có |
| `error` | Quá trình thực thi gặp lỗi khiến test không thể đưa ra kết luận hợp lệ theo kịch bản | Exception ngoài dự kiến, lỗi fixture, runner crash, lỗi kết nối hoặc lỗi môi trường làm test không thực hiện được đầy đủ | Thường có, nhưng cũng có thể phát sinh khi setup |
| `skipped` | Test được chủ động không thực hiện theo lựa chọn hoặc chính sách | Test bị lọc khỏi lần chạy, annotation skip có chủ đích hoặc test không áp dụng cho cấu hình này | Không |
| `aborted` | Test hoặc lượt chạy đã bắt đầu nhưng bị dừng trước khi hoàn tất | Người dùng hủy, job bị dừng, timeout cấp suite hoặc runner nhận tín hiệu ngắt | Có hoặc đã khởi động một phần |
| `blocked` | Test chưa thể bắt đầu vì điều kiện tiên quyết hoặc dependency không sẵn sàng | Môi trường chưa được cấp, service bắt buộc không khả dụng, quyền hoặc fixture nền chưa được chuẩn bị | Không |

Các định nghĩa này mô tả trạng thái kết quả của test. Một test có thể có nhiều thuộc tính bổ sung như `duration`, `attempt`, `flaky`, `quarantined`, `reason` hoặc `owner`; các thuộc tính đó không thay thế trạng thái chuẩn.

### `pass` — hoàn tất và đạt yêu cầu

Chỉ gán `pass` khi test đã thực hiện các bước cần thiết và tất cả assertion bắt buộc đều đạt. Test không được xem là pass chỉ vì tiến trình trả exit code 0 nếu runner không thực sự chạy test hoặc report bị thiếu. Khi test có teardown bắt buộc, cần xác định chính sách rõ ràng: lỗi cleanup có thể làm kết quả test thành `error` nếu tài nguyên không được giải phóng và tính hợp lệ của lần chạy bị ảnh hưởng.

### `fail` — hành vi thực tế sai so với mong đợi

`fail` dùng cho kết quả kiểm tra không đạt: assertion sai, dữ liệu không đúng, API trả nội dung sai, giao diện hiển thị sai hoặc luồng nghiệp vụ không đáp ứng yêu cầu. Test đã chạy đủ để quan sát được sự khác biệt. Báo cáo cần ghi expected, actual, bước thất bại và bằng chứng liên quan.

Một HTTP 500 không tự động luôn là `fail` hay `error`. Nếu test đang kiểm tra rằng API trả lỗi 500 trong một kịch bản lỗi được mong đợi, kết quả có thể là `pass`. Nếu test mong API trả 200 nhưng nhận 500, đó thường là `fail` vì đã quan sát được kết quả không đúng. Nếu request không thể gửi do DNS hoặc môi trường mất kết nối và không thể đánh giá hành vi của API, có thể là `error`.

### `error` — lỗi thực thi hoặc lỗi khiến kết quả không hợp lệ

`error` biểu thị test không thể hoàn tất một cách đáng tin cậy vì quá trình thực thi gặp sự cố. Ví dụ: fixture không khởi tạo được, test runner ném exception ngoài dự kiến, browser process crash, database test không kết nối được hoặc lỗi lập trình trong chính test harness.

Ranh giới giữa `fail` và `error` cần dựa vào khả năng đánh giá kết quả. Nếu test đã nhận được kết quả hợp lệ và kết quả đó trái với mong đợi, dùng `fail`. Nếu test không thể lấy được dữ liệu hoặc thực hiện đủ điều kiện để đánh giá, dùng `error`. Khi một test phát hiện lỗi trong bước setup, ghi rõ `phase=setup`; không làm mất thông tin rằng test chưa vào được phần assertion.

### `skipped` — chủ động không chạy

`skipped` dùng khi test bị loại khỏi lần chạy theo lựa chọn rõ ràng: bộ lọc chỉ chọn một nhóm test, test được đánh dấu skip có lý do, hoặc test không áp dụng cho browser/feature hiện tại theo chính sách đã định. Lý do nên ghi rõ ai hoặc điều kiện nào quyết định bỏ qua.

Không dùng `skipped` để che một dependency bắt buộc đang hỏng. Nếu test quan trọng không thể chạy vì môi trường hoặc service cần thiết chưa sẵn sàng, dùng `blocked`. Nếu test đã chạy rồi bị ngắt, dùng `aborted`. Ba trạng thái này giúp báo cáo phân biệt quyết định lập kế hoạch với sự cố vận hành.

### `aborted` — đã bắt đầu nhưng bị ngắt

`aborted` dùng khi test hoặc suite đã bắt đầu nhưng bị dừng trước khi hoàn tất, chẳng hạn người dùng nhấn Cancel, pipeline bị hủy, runner nhận SIGTERM hoặc thời gian tối đa của job đã hết. Không được tự suy luận rằng test thất bại về mặt chức năng nếu chưa có assertion hoặc bằng chứng cho kết luận đó.

Nếu test đã có assertion thất bại trước khi job bị hủy, giữ kết quả `fail` của test đó; các test đang chạy và bị ngắt có thể là `aborted`, còn test chưa được bắt đầu do job dừng có thể là `aborted` ở cấp lịch chạy hoặc được thống kê riêng là chưa thực thi. Cần lưu thời điểm và nguyên nhân ngắt.

### `blocked` — chưa thể bắt đầu do điều kiện tiên quyết

`blocked` dùng khi test được yêu cầu chạy nhưng không thể bắt đầu vì một dependency bắt buộc chưa sẵn sàng. Ví dụ: môi trường staging chưa được tạo, service phụ thuộc đang bảo trì, thông tin xác thực test chưa được cấp hoặc migration bắt buộc chưa hoàn tất.

Khác với `skipped`, `blocked` biểu thị một điều kiện cần được xử lý để test có thể chạy. Báo cáo nên ghi dependency nào đang chặn, người hoặc nhóm chịu trách nhiệm, thời điểm phát hiện và điều kiện để mở khóa. Không dùng `blocked` cho một test chỉ bị loại khỏi phạm vi theo kế hoạch.

## 3. Phân biệt các trạng thái dễ nhầm

Các trạng thái thường bị dùng lẫn khi báo cáo nhanh. Bảng sau giúp chọn đúng kết quả dựa trên điều đã xảy ra.

| Tình huống | Trạng thái | Giải thích |
|---|---|---|
| API trả 500 trong khi test mong 200 | `fail` | Đã nhận kết quả và kết quả trái mong đợi |
| API không thể truy cập do môi trường DNS hỏng | `error` | Không thể đánh giá API theo kịch bản |
| Test được đánh dấu không áp dụng cho WebKit theo ma trận đã duyệt | `skipped` | Quyết định bỏ qua có chủ đích |
| Test cần service staging nhưng service chưa được triển khai | `blocked` | Điều kiện tiên quyết chưa sẵn sàng |
| Test đang thao tác thì người dùng hủy pipeline | `aborted` | Đã bắt đầu nhưng bị ngắt |
| Assertion xác nhận thông báo lỗi đúng như đặc tả | `pass` | Hành vi lỗi là kết quả mong đợi của test |
| Test không được chọn bởi filter `--grep` | `skipped` hoặc `not_selected` ở lớp lập lịch | Nếu chỉ dùng sáu trạng thái, ghi `skipped` và reason là `filtered_out` |
| Test runner crash trước khi có thể thực hiện assertion | `error` hoặc `aborted` tùy nguyên nhân | Crash ngoài dự kiến là error; bị dừng có chủ đích là aborted |
| Job chưa cấp được runner nên test chưa bắt đầu | `blocked` ở cấp job/suite | Không có tài nguyên thực thi |

Không phân loại chỉ dựa vào tên exception hoặc exit code. Hãy xem test đã bắt đầu chưa, có quan sát được kết quả kiểm tra hợp lệ không, ai hoặc điều gì làm tiến trình dừng và test có được chủ động loại khỏi phạm vi không.

## 4. Mô hình dữ liệu kết quả chuẩn

Một record kết quả cần đủ thông tin để báo cáo và tái hiện. Không nên chỉ lưu một chuỗi trạng thái. Ví dụ cấu trúc tối thiểu:

```json
{
  "run_id": "ci-4821",
  "suite_id": "profile-regression",
  "test_id": "profile-save",
  "test_execution_id": "ci-4821-profile-save-attempt-0",
  "attempt": 0,
  "status": "fail",
  "phase": "assertion",
  "reason_code": "EXPECTED_ACTUAL_MISMATCH",
  "message": "Profile name was not updated",
  "started_at": "2026-12-11T04:10:00.000Z",
  "finished_at": "2026-12-11T04:10:03.250Z",
  "duration_ms": 3250,
  "raw_status": "failed",
  "runner": "playwright",
  "artifacts": ["trace.zip", "failure.png"]
}
```

Các ID và giá trị trong ví dụ là dữ liệu giả lập. Những trường nên cân nhắc:

- `run_id`, `suite_id`, `test_id` và `test_execution_id` để liên kết lần chạy.
- `status` là một trong sáu trạng thái chuẩn.
- `raw_status` và `runner` lưu kết quả gốc để kiểm tra adapter.
- `phase` cho biết setup, execution, assertion, teardown hoặc scheduling.
- `reason_code` là mã ổn định để thống kê; `message` mô tả cho người đọc.
- `started_at`, `finished_at`, `duration_ms` hỗ trợ phân tích thời gian.
- `attempt`, `worker`, `shard`, `browser` và `environment` giải thích điều kiện chạy.
- `artifacts` trỏ đến log, trace, screenshot, report hoặc bằng chứng khác.

Không phải mọi trạng thái đều có `started_at` hoặc `duration_ms`. Test bị `blocked` trước khi bắt đầu có thể không có thời điểm bắt đầu; test `skipped` theo filter cũng không có duration thực thi. Thay vì đặt duration bằng 0 như thể test đã chạy, hãy để null hoặc không ghi trường đó. `finished_at` có thể là thời điểm hệ thống xác định test không thể tiếp tục.

## 5. Ánh xạ trạng thái từ test runner

Mỗi runner có mô hình riêng. Nên viết adapter chuyển dữ liệu gốc sang trạng thái chuẩn và lưu cả hai. Không nên sửa báo cáo gốc để ép mọi công cụ dùng chung một cách gọi.

| Kết quả từ runner hoặc nền tảng | Trạng thái chuẩn gợi ý | Lưu ý |
|---|---|---|
| Assertion/test passed | `pass` | Chỉ khi test thực sự được thực thi và hoàn tất |
| Assertion failed | `fail` | Lưu expected/actual và stack trace |
| Unhandled exception, fixture failure, runner error | `error` | Ghi phase và nguồn lỗi |
| Explicit skip, pending, filtered out | `skipped` | Ghi lý do và chính sách bỏ qua |
| Interrupted, cancelled sau khi bắt đầu | `aborted` | Lưu tín hiệu hoặc actor hủy |
| Dependency/environment prerequisite unavailable trước khi chạy | `blocked` | Một số runner không có trạng thái này; adapter có thể lấy từ bước orchestration |
| Timeout trong test | Thường là `error` nếu không thể đánh giá; có thể là `fail` nếu timeout chính là điều kiện bị kiểm tra | Dựa vào mục tiêu test và phase |

### JUnit XML

JUnit XML thường biểu diễn test case bằng các phần tử `<testcase>`. Kết quả lỗi assertion thường được ghi bằng `<failure>`, lỗi thực thi bằng `<error>` và test bị bỏ qua bằng `<skipped>`. JUnit không có một cách biểu diễn phổ quát, thống nhất cho `aborted` và `blocked` giữa mọi producer/consumer.

Vì vậy, nếu dùng JUnit, hãy giữ file XML theo schema mà công cụ hỗ trợ và lưu trạng thái mở rộng trong report JSON hoặc metadata riêng. Không giả mạo `blocked` thành `skipped` nếu cần thống kê hai trường hợp khác nhau. Nếu buộc phải ánh xạ sang JUnit để hiển thị, ghi lý do chuẩn trong message/property hoặc file phụ, đồng thời giữ trạng thái chuẩn trong nguồn dữ liệu chính.

### Playwright Test

Playwright có thể cung cấp trạng thái kết quả như `passed`, `failed`, `timedOut`, `skipped` hoặc `interrupted` tùy loại kết quả và phiên bản. Adapter có thể ánh xạ `passed` sang `pass`, `failed` sang `fail` khi assertion sai, `skipped` sang `skipped`, `interrupted` sang `aborted`. `timedOut` cần xem phase và mục tiêu: timeout của thao tác khiến test không thể hoàn tất thường là `error`; nếu test đang kiểm tra một deadline nghiệp vụ và xác nhận thời gian vượt ngưỡng, kết quả có thể là `pass` hoặc `fail` theo assertion.

### Jest và các runner khác

Jest có thể báo test passed, failed, pending hoặc todo; các adapter nên phân biệt assertion fail với lỗi khởi tạo suite, lỗi môi trường và test được bỏ qua. Một số runner không thể tự phân biệt `blocked` với `skipped` vì dependency readiness được quản lý ở CI. Khi đó, orchestration layer cần tạo record `blocked` và liên kết với test hoặc suite chưa được chạy.

## 6. Quy tắc phân loại khi test có nhiều sự kiện

Một test có thể gặp nhiều sự kiện trong cùng lần thực thi. Ví dụ, assertion đã thất bại rồi teardown cũng lỗi; hoặc test đang chạy thì job bị hủy. Để trạng thái cuối không phụ thuộc vào thứ tự ghi log, hãy định nghĩa quy tắc phân loại theo sự kiện có bằng chứng và lưu mọi lỗi liên quan.

Một cách tiếp cận:

1. Nếu test đã hoàn tất và assertion bắt buộc không đạt, trạng thái test là `fail`.
2. Nếu test không thể đưa ra kết luận hợp lệ vì lỗi thực thi trước khi có verdict, trạng thái là `error`.
3. Nếu test chưa được lên lịch theo chính sách, trạng thái là `skipped`.
4. Nếu test được yêu cầu chạy nhưng dependency bắt buộc chưa sẵn sàng, trạng thái là `blocked`.
5. Nếu test đã bắt đầu rồi bị ngắt trước khi có verdict, trạng thái là `aborted`.
6. Nếu tất cả bước bắt buộc hoàn tất và assertion đạt, trạng thái là `pass`.

Nếu assertion đã thất bại trước khi teardown gặp lỗi, trạng thái chính thường vẫn là `fail`, còn lỗi teardown được lưu trong `cleanup_errors`. Nếu không có assertion fail nhưng teardown thất bại khiến trạng thái môi trường không tin cậy, có thể phân loại `error`. Hãy thống nhất quy tắc và lưu `phase` để người đọc hiểu toàn bộ chuỗi sự kiện.

Không ghi đè trạng thái đã có bằng trạng thái của một sự kiện đến sau mà không lưu lịch sử. Một record có thể có `status=fail`, `cleanup_status=error` và nhiều artifact. Nhờ vậy, báo cáo giữ được kết quả kiểm tra lẫn vấn đề dọn dẹp.

## 7. Tổng hợp trạng thái của suite và toàn bộ run

Trạng thái của từng test không tự động quyết định trạng thái suite nếu chưa có chính sách tổng hợp. Một suite có thể gồm 100 test pass, 2 test skipped và 1 test blocked. Người đọc cần biết số lượng từng trạng thái, test nào bắt buộc và liệu suite đã hoàn tất đủ phạm vi hay chưa.

Nên báo cáo cả phân bố và trạng thái tổng hợp:

```json
{
  "run_id": "ci-4821",
  "suite_status": "blocked",
  "counts": {
    "pass": 100,
    "fail": 0,
    "error": 0,
    "skipped": 2,
    "aborted": 0,
    "blocked": 1
  },
  "required_tests_complete": false
}
```

Một chính sách tổng hợp thường dùng:

- Có ít nhất một test `fail` hoặc `error`: suite không đạt; trạng thái tổng hợp là `fail` hoặc `error` theo chính sách ưu tiên của tổ chức, đồng thời giữ cả hai số đếm.
- Không có fail/error nhưng còn test bắt buộc `blocked`: suite là `blocked` vì chưa hoàn thành phạm vi cần thiết.
- Không có fail/error/blocked nhưng có test đang chạy bị ngắt: suite là `aborted`.
- Test chỉ `skipped` theo chính sách và toàn bộ test bắt buộc đã được đánh giá: suite có thể là `pass`, kèm số lượng skipped.
- Tất cả test bắt buộc đạt và không còn test chưa được đánh giá: suite là `pass`.

Nếu báo cáo chỉ cho phép một trạng thái tổng hợp, cần định nghĩa thứ tự ưu tiên rõ ràng. Ví dụ, lỗi kiểm tra đã được xác nhận có thể ưu tiên hơn sự kiện abort ở các test khác; `blocked` cần được giữ nếu thiếu test bắt buộc; `aborted` biểu thị run không hoàn tất. Tốt hơn hết là hiển thị `suite_status` cùng counts để không làm mất thông tin do một trạng thái duy nhất không thể diễn tả toàn bộ suite.

Không coi `skipped` là pass trong số liệu coverage. Cũng không tính `blocked` như thể test đã chạy và thất bại. Báo cáo nên tách tỷ lệ test được thực thi, tỷ lệ pass trong số test đã thực thi và tỷ lệ test chưa được đánh giá.

## 8. Xử lý retry và flaky test

Retry làm phát sinh nhiều attempt cho cùng một test. Ví dụ, attempt đầu fail nhưng attempt thứ hai pass. Kết quả cuối của test có thể là `pass` nếu chính sách chấp nhận retry, nhưng báo cáo cần thêm `flaky=true` hoặc `passed_after_retry` để thể hiện lần đầu đã thất bại.

Ví dụ cấu trúc:

```json
{
  "test_id": "profile-save",
  "final_status": "pass",
  "flaky": true,
  "attempts": [
    {"attempt": 0, "status": "fail", "reason_code": "ASSERTION_TIMEOUT"},
    {"attempt": 1, "status": "pass"}
  ]
}
```

Không xóa attempt fail khi retry thành công. Nếu tất cả attempt đều lỗi, trạng thái cuối nên phản ánh nguyên nhân có bằng chứng tốt nhất: `fail` nếu assertion sai ổn định; `error` nếu runner hoặc môi trường ngăn test hoàn tất; `aborted` nếu bị hủy; `blocked` nếu dependency chưa sẵn sàng. Retry không được biến một test không chạy thành pass.

Test được quarantine có thể vẫn chạy để thu thập dữ liệu nhưng không được âm thầm loại khỏi báo cáo. Ghi `quarantined=true`, lý do, owner và thời hạn xem xét; trạng thái từng lần chạy vẫn là một trong sáu giá trị chuẩn.

## 9. Mã lý do và bằng chứng đi kèm

Trạng thái cho biết loại kết quả; reason code giải thích nguyên nhân cụ thể. Nên dùng mã ổn định, có thể thống kê, và tách khỏi message tự do.

| Trạng thái | Ví dụ reason code | Bằng chứng nên lưu |
|---|---|---|
| `pass` | `ASSERTIONS_MET`, `EXPECTED_ERROR_OBSERVED` | Kết quả assertion, report, thời gian chạy |
| `fail` | `ASSERTION_MISMATCH`, `UNEXPECTED_RESPONSE`, `UI_STATE_MISMATCH` | Expected/actual, screenshot, response, trace |
| `error` | `FIXTURE_SETUP_ERROR`, `BROWSER_CRASH`, `DB_CONNECTION_ERROR`, `HARNESS_EXCEPTION` | Stack trace, log, request ID, môi trường |
| `skipped` | `FILTERED_OUT`, `EXPLICIT_SKIP`, `NOT_APPLICABLE` | Quy tắc filter, lý do và người phê duyệt nếu cần |
| `aborted` | `USER_CANCELLED`, `JOB_TIMEOUT`, `RUNNER_INTERRUPTED` | Tín hiệu dừng, thời điểm, trạng thái test khi bị ngắt |
| `blocked` | `ENVIRONMENT_NOT_READY`, `DEPENDENCY_UNAVAILABLE`, `CREDENTIAL_NOT_PROVISIONED` | Dependency thiếu, health check, người phụ trách |

Mỗi defect nên lưu `run_id`, `test_id`, `test_execution_id`, attempt, timestamp, browser hoặc môi trường, request/correlation ID và đường dẫn artifact liên quan. Nhờ đó, trạng thái không chỉ là nhãn mà còn dẫn đến bằng chứng để điều tra.

## 10. Ví dụ adapter chuẩn hóa kết quả

Đoạn TypeScript sau minh họa cách ánh xạ một số kết quả từ runner sang trạng thái chuẩn. Adapter thực tế cần mở rộng theo loại runner, phiên bản và dữ liệu lỗi mà công cụ cung cấp.

```ts
type CanonicalStatus =
  | 'pass'
  | 'fail'
  | 'error'
  | 'skipped'
  | 'aborted'
  | 'blocked';

type RunnerResult = {
  status: string;
  assertionFailed?: boolean;
  prerequisiteUnavailable?: boolean;
  cancellationRequested?: boolean;
  testStarted?: boolean;
};

function normalizeResult(result: RunnerResult): CanonicalStatus {
  if (result.prerequisiteUnavailable && !result.testStarted) {
    return 'blocked';
  }

  if (result.cancellationRequested) {
    return 'aborted';
  }

  switch (result.status) {
    case 'passed':
      return 'pass';
    case 'failed':
      return result.assertionFailed ? 'fail' : 'error';
    case 'skipped':
    case 'pending':
    case 'todo':
      return 'skipped';
    case 'interrupted':
    case 'cancelled':
      return 'aborted';
    case 'timedOut':
    case 'error':
    default:
      return 'error';
  }
}
```

Đây là ví dụ chính sách, không phải adapter dùng chung cho mọi runner. `failed` có thể đại diện assertion failure hoặc exception tùy công cụ; adapter cần đọc loại lỗi và phase để phân biệt `fail` với `error`. `timedOut` cũng cần xem test đang kiểm tra deadline hay bị timeout trong lúc thực thi. Hủy bởi người dùng hoặc pipeline được ánh xạ thành `aborted`, kể cả những test đã được lập lịch nhưng chưa kịp bắt đầu; `blocked` chỉ dành cho dependency hoặc điều kiện tiên quyết chưa sẵn sàng. Khi chưa đủ thông tin, không nên suy đoán; giữ raw status và đánh dấu cần phân loại bổ sung trong report nội bộ.

## 11. Những lỗi báo cáo thường gặp

- Gộp `fail` và `error` thành một loại khiến khó phân biệt defect sản phẩm với sự cố test harness.
- Gộp `skipped` và `blocked` làm mất khác biệt giữa quyết định bỏ qua với dependency chưa sẵn sàng.
- Gộp `aborted` thành `fail` dù test chưa có cơ hội đưa ra kết quả.
- Đánh dấu suite pass khi report thiếu hoặc không có test nào thực sự được thực thi.
- Đánh dấu test pass sau retry nhưng xóa attempt fail ban đầu.
- Chỉ lưu exit code của job mà không lưu kết quả từng test.
- Dùng message tự do làm mã nguyên nhân khiến báo cáo khó tổng hợp.
- Ánh xạ mọi timeout thành cùng một trạng thái mà không xem mục tiêu test và phase.
- Đếm test skipped như test đã pass khi tính coverage hoặc tỷ lệ thành công.

## 12. Checklist chuẩn hóa kết quả

- [ ] Đã định nghĩa rõ sáu trạng thái và điều kiện chuyển trạng thái.
- [ ] `fail` được dùng cho kết quả kiểm tra không đạt; `error` cho lỗi thực thi làm kết quả không hợp lệ.
- [ ] `skipped`, `aborted` và `blocked` có lý do riêng và không bị gộp.
- [ ] Adapter giữ raw status, runner, exit code và thông tin lỗi gốc.
- [ ] Mỗi kết quả liên kết với run ID, test ID và test execution ID.
- [ ] Retry lưu từng attempt và đánh dấu flaky khi phù hợp.
- [ ] Suite report có số đếm từng trạng thái và chính sách tổng hợp rõ ràng.
- [ ] Test chưa bắt đầu không bị tính như test đã thực thi.
- [ ] Có reason code ổn định và artifact phù hợp cho từng trạng thái.
- [ ] Báo cáo không làm mất lỗi cleanup hoặc lỗi phụ xảy ra sau assertion.
- [ ] Có kiểm tra adapter bằng các tình huống pass, fail, error, skip, abort và block.

Chuẩn hóa `pass`, `fail`, `error`, `skipped`, `aborted` và `blocked` giúp các báo cáo từ nhiều runner có thể so sánh mà vẫn giữ đúng ngữ nghĩa. Khi mỗi trạng thái có tiêu chí rõ ràng, adapter lưu trạng thái gốc, retry được ghi riêng và suite report hiển thị cả số đếm lẫn phạm vi chưa thực thi, nhóm có thể đánh giá kết quả kiểm thử chính xác hơn và truy tìm nguyên nhân dựa trên bằng chứng.
