# Theo dõi tiến độ theo trạng thái thực tế của từng test

Theo dõi tiến độ kiểm thử là quá trình ghi nhận và trình bày trạng thái hiện tại của từng test trong một đợt chạy, dựa trên những gì thực sự đã xảy ra. Một bảng tiến độ đáng tin cậy phải cho biết test nào chưa được chạy, test nào đang chờ, test nào đang thực thi, test nào đã hoàn tất và kết quả cuối cùng là gì. Mỗi thay đổi trạng thái cần có thời điểm, nguồn phát sinh và bằng chứng để nhóm có thể giải thích kết quả.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, theo dõi trạng thái là cầu nối giữa thực thi, thu thập bằng chứng, phân tích thất bại, quản lý defect và kiểm thử hồi quy. Nó giúp QA, developer và người phụ trách phát hành nhìn thấy cùng một tình hình vận hành, phát hiện sớm điểm nghẽn và quyết định bước tiếp theo dựa trên dữ liệu có thể truy vết.

Một con số như “80% hoàn thành” chỉ có ý nghĩa khi biết tổng số test được tính, trạng thái nào được xem là hoàn tất và dữ liệu được cập nhật đến thời điểm nào. Nếu một test bị bỏ qua, bị chặn hoặc chưa từng bắt đầu nhưng bị tính như PASS, tiến độ sẽ không còn phản ánh thực tế.

## 1. Theo dõi ở cấp độ nào?

Một hệ thống kiểm thử thường có nhiều cấp thông tin. Cần phân biệt chúng để tránh dùng một trạng thái cho nhiều đối tượng khác nhau.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Test case | Định nghĩa điều kiện, bước và kết quả mong đợi | Kiểm tra người dùng tạo đơn hàng hợp lệ |
| Test attempt | Một lần thử thực thi một test case | Lần thử thứ nhất thất bại, lần thứ hai thành công |
| Test execution | Việc thực thi một test case trong một test run; có thể gồm nhiều attempt theo chính sách retry | Test tạo đơn được chạy trong build 1.8.2 |
| Test suite | Tập hợp test được chọn cho một mục tiêu | Regression cho dịch vụ đơn hàng |
| Test run | Một đợt chạy có định danh, gắn với build, môi trường và cấu hình | Regression run trên staging cho commit abc123 |
| Test campaign | Nhóm nhiều test run hoặc hoạt động kiểm thử theo một mục tiêu lớn | Kiểm thử phát hành phiên bản 1.8 |

Trạng thái cần được lưu ở đúng cấp. Một attempt có thể FAILED trong khi execution cuối cùng là PASSED sau khi retry. Một test suite có thể đang RUNNING trong khi một số test đã PASSED và một số khác còn QUEUED. Test run có thể vẫn RUNNING dù một test đã FAILED, vì các test còn lại chưa hoàn tất.

Không nên suy ra trạng thái của mọi test từ trạng thái tổng thể của suite hoặc pipeline. Trạng thái tổng thể là kết quả tổng hợp; trạng thái từng test là dữ liệu nguồn để giải thích kết quả đó.

## 2. Bộ trạng thái của một test

Tên trạng thái có thể khác nhau giữa các công cụ, nhưng nhóm cần định nghĩa rõ ý nghĩa và điều kiện chuyển trạng thái. Một bộ trạng thái thực dụng có thể gồm:

| Trạng thái | Ý nghĩa thực tế | Đã bắt đầu thực thi? | Có được tính hoàn tất? |
|---|---|---:|---:|
| NOT RUN | Test thuộc phạm vi nhưng chưa được lên lịch hoặc chưa bắt đầu | Không | Không |
| QUEUED | Test đã được đưa vào hàng đợi, đang chờ worker hoặc tài nguyên | Chưa | Không |
| RUNNING | Một attempt đang thực thi | Có | Không |
| PASSED | Kết quả thực tế đáp ứng điều kiện mong đợi theo chính sách đánh giá | Có | Có |
| FAILED | Kết quả thực tế không đáp ứng điều kiện mong đợi | Có | Có |
| BLOCKED | Không thể bắt đầu hoặc tiếp tục do thiếu điều kiện hay phụ thuộc | Có thể chưa | Có, nếu đã kết luận không thể chạy trong run này |
| SKIPPED | Test được chủ động loại khỏi lần chạy theo quy tắc hoặc quyết định đã ghi nhận | Không nhất thiết | Có |
| CANCELLED | Test bị dừng theo yêu cầu hủy hoặc do run bị hủy | Có thể đã bắt đầu | Có |
| TIMED OUT | Attempt vượt quá thời hạn thực thi được quy định | Có | Có |
| ERROR | Runner hoặc harness gặp lỗi khiến không thể đánh giá kết quả sản phẩm một cách tin cậy | Có thể đã bắt đầu | Có, nếu attempt đã kết thúc |

NOT RUN, QUEUED và RUNNING là các trạng thái chưa có kết quả cuối cùng. PASSED, FAILED, BLOCKED, SKIPPED, CANCELLED, TIMED OUT và ERROR là những trạng thái kết thúc của một test execution trong một test run. Nếu một trạng thái kết thúc được chạy lại, hệ thống phải tạo attempt mới và ghi lịch sử; không được xóa dấu vết lần chạy trước.

Cần thống nhất cách dùng BLOCKED, SKIPPED và ERROR:

- **BLOCKED** khi test không thể chạy do điều kiện tiên quyết chưa đáp ứng, chẳng hạn dịch vụ phụ thuộc chưa sẵn sàng hoặc test cần kết quả từ một bước trước chưa hoàn thành.
- **SKIPPED** khi có quyết định có chủ đích không chạy test, chẳng hạn test nằm ngoài phạm vi của một cấu hình hoặc được loại trừ theo quy tắc đã phê duyệt.
- **ERROR** khi công cụ thực thi hoặc môi trường chạy gặp lỗi kỹ thuật khiến không thể xác định test đã đánh giá hành vi sản phẩm hay chưa.
- **FAILED** khi có bằng chứng cho thấy hành vi thực tế không đáp ứng điều kiện mong đợi.
- **TIMED OUT** khi thời hạn thực thi đã hết. Sau đó có thể phân tích timeout do sản phẩm chậm, môi trường chậm hay timeout cấu hình quá thấp.

Không nên đổi mọi lỗi kỹ thuật thành FAILED. Điều đó làm số liệu defect sản phẩm tăng sai và khiến nhóm điều tra nhầm hướng. Cũng không nên đổi test không chạy được thành SKIPPED nếu nguyên nhân thực tế là một phụ thuộc bị lỗi; hai tình huống cần được báo cáo riêng.

### Trạng thái thực thi và nhãn chẩn đoán

Một số thuộc tính thường bị gộp nhầm với trạng thái:

- **FLAKY** mô tả tính không ổn định qua nhiều attempt hoặc nhiều lần chạy tương đương. Đây thường là nhãn chẩn đoán hoặc chỉ số lịch sử, không phải trạng thái kết thúc thay thế cho PASSED hay FAILED.
- **QUARANTINED** cho biết test đang bị cách ly khỏi một phần pipeline theo chính sách. Đây là trạng thái quản trị của test case hoặc cấu hình suite, không tự nói lên kết quả của attempt hiện tại.
- **HIGH RISK**, **OWNER MISSING** hoặc **KNOWN ISSUE** là nhãn phục vụ ưu tiên và quản lý.
- **SEVERITY** và **PRIORITY** mô tả mức tác động và thứ tự xử lý defect, không phải trạng thái thực thi test.

Ví dụ, một test có thể có kết quả hiện tại là PASSED, nhãn lịch sử FLAKY và trạng thái quản trị QUARANTINED. Ba thông tin này trả lời ba câu hỏi khác nhau: lần chạy hiện tại ra sao, lịch sử có ổn định không và test có được phép tham gia pipeline bắt buộc hay không.

## 3. Mô hình chuyển trạng thái

Trạng thái nên phản ánh sự kiện thực tế. Một luồng phổ biến bắt đầu từ NOT RUN, chuyển sang QUEUED, rồi RUNNING và kết thúc ở một trạng thái cuối.

~~~mermaid
stateDiagram-v2
    [*] --> NOT_RUN
    NOT_RUN --> QUEUED: được lập lịch
    QUEUED --> RUNNING: worker nhận test
    QUEUED --> SKIPPED: bị loại theo quy tắc
    QUEUED --> BLOCKED: thiếu điều kiện chạy
    QUEUED --> CANCELLED: bị hủy trước khi chạy
    RUNNING --> PASSED: assertion đạt
    RUNNING --> FAILED: assertion không đạt
    RUNNING --> TIMED_OUT: hết thời hạn
    RUNNING --> ERROR: runner hoặc harness lỗi
    RUNNING --> BLOCKED: phụ thuộc mất khả năng đáp ứng
    RUNNING --> CANCELLED: bị dừng
    PASSED --> QUEUED: tạo attempt mới theo chính sách
    FAILED --> QUEUED: retry có ghi nhận
    TIMED_OUT --> QUEUED: retry có ghi nhận
    ERROR --> QUEUED: retry sau khi xử lý điều kiện kỹ thuật
~~~

Sơ đồ mô tả các chuyển trạng thái thường gặp, không phải quy tắc cứng cho mọi công cụ. Nhóm cần xác định trạng thái nào được phép chuyển tiếp trong hệ thống của mình. Một chuyển trạng thái bất thường phải bị từ chối hoặc được ghi nhận như một thao tác sửa dữ liệu có kiểm soát.

Các nguyên tắc quan trọng:

1. Test chỉ chuyển sang RUNNING khi worker hoặc người thực thi thực sự nhận việc.
2. Test chỉ chuyển sang trạng thái kết thúc khi có sự kiện kết thúc hoặc quyết định vận hành được ghi nhận.
3. Một test đã kết thúc không được âm thầm quay về RUNNING; lần thử mới phải có attempt ID mới.
4. Mỗi chuyển trạng thái phải lưu trạng thái trước, trạng thái sau, thời điểm và tác nhân.
5. Nếu trạng thái đến trễ hoặc sự kiện trùng lặp, hệ thống phải xử lý idempotent để không đếm hai lần.
6. Thay đổi thủ công phải có người thực hiện, lý do và lịch sử trước/sau.

Với test thủ công, người kiểm thử có thể cập nhật trạng thái qua giao diện. Với test tự động, runner hoặc bộ điều phối pipeline phát sự kiện. Dù nguồn nào, định nghĩa trạng thái và quy tắc chuyển tiếp vẫn cần nhất quán.

## 4. Theo dõi trạng thái của từng attempt

Một test có thể được chạy lại vì retry, kiểm thử lại sau sửa lỗi hoặc thực hiện trên một cấu hình khác. Nếu chỉ lưu một ô trạng thái duy nhất, lịch sử quan trọng sẽ bị mất.

Ví dụ một test có hai attempt:

| Test ID | Attempt | Kết quả | Thời điểm | Ghi chú |
|---|---:|---|---|---|
| ORD-014 | 1 | FAILED | 09:12 | API trả về mã lỗi không mong đợi |
| ORD-014 | 2 | PASSED | 09:16 | Chạy lại sau khi dịch vụ tồn kho ổn định |

Ở cấp attempt, lần thứ nhất vẫn là FAILED và lần thứ hai là PASSED. Ở cấp execution, kết quả cuối cùng có thể là PASSED theo chính sách retry, đồng thời mang nhãn FLAKY hoặc RETRIED để thể hiện độ tin cậy cần xem xét.

Không xóa hoặc ghi đè attempt đầu tiên khi retry. Nếu báo cáo chỉ hiển thị PASSED cuối cùng, người đọc có thể kết luận sai rằng test đã ổn định ngay từ đầu.

Một bản ghi attempt nên lưu ít nhất:

- Attempt ID và Test ID.
- Test run ID và suite ID.
- Số thứ tự attempt.
- Trạng thái và thời điểm bắt đầu/kết thúc.
- Worker, agent hoặc người thực thi.
- Build, môi trường và cấu hình áp dụng.
- Lý do retry hoặc hủy, nếu có.
- Kết quả assertion, log, trace và liên kết bằng chứng.
- Mã lỗi hoặc loại lỗi được phân loại sau điều tra.

Cấp execution giữ kết quả tổng hợp của các attempt trong cùng test run. Cấp test case giữ thông tin định nghĩa và lịch sử qua nhiều run. Tách ba cấp này giúp phân biệt kết quả lần chạy hiện tại với chất lượng ổn định của test trong thời gian dài.

## 5. Quy tắc tổng hợp kết quả khi có retry

Retry cần có chính sách rõ ràng để không làm sai trạng thái cuối cùng. Ví dụ:

- Nếu attempt đầu PASSED, execution có thể kết thúc PASSED.
- Nếu attempt đầu FAILED và attempt tiếp theo PASSED, execution có thể kết thúc PASSED kèm thông tin đã retry và nhãn cần điều tra tính ổn định.
- Nếu tất cả attempt hợp lệ đều FAILED, execution kết thúc FAILED.
- Nếu attempt kết thúc vì lỗi runner, nhóm cần quyết định retry theo chính sách hạ tầng; kết quả ERROR phải còn trong lịch sử.
- Nếu test bị BLOCKED do phụ thuộc, không tự retry liên tục khi điều kiện chưa thay đổi.
- Nếu run bị hủy, attempt đang chạy phải được đánh dấu CANCELLED hoặc trạng thái hủy tương đương theo quy ước của công cụ.

Một ví dụ khác:

| Test | Attempt 1 | Attempt 2 | Kết quả execution | Nhận định |
|---|---|---|---|---|
| AUTH-001 | PASSED | — | PASSED | Hoàn tất bình thường |
| AUTH-002 | FAILED | PASSED | PASSED + RETRIED | Có dấu hiệu không ổn định |
| AUTH-003 | FAILED | FAILED | FAILED | Cần điều tra defect hoặc test |
| AUTH-004 | ERROR | ERROR | ERROR | Cần xử lý runner hoặc môi trường |
| AUTH-005 | BLOCKED | — | BLOCKED | Phụ thuộc chưa sẵn sàng |

Không nên đặt một số lần retry tùy tiện để “làm xanh” pipeline. Retry chỉ phù hợp khi có mục đích rõ ràng, có giới hạn, có lưu lịch sử và không che giấu lỗi sản phẩm. Với test quan trọng, một lần retry thành công sau thất bại vẫn cần được hiển thị để người phụ trách đánh giá rủi ro.

## 6. Tính tiến độ từ trạng thái thực tế

Tiến độ phải được tính trên một tập test đã xác định. Trước khi chạy, nhóm cần chốt phạm vi dự kiến hoặc ghi lại mỗi lần phạm vi thay đổi. Nếu mẫu số liên tục tăng hoặc giảm mà không có lịch sử, biểu đồ tiến độ sẽ gây hiểu nhầm.

Giả sử test run có 100 test trong phạm vi:

| Trạng thái | Số lượng |
|---|---:|
| PASSED | 58 |
| FAILED | 7 |
| RUNNING | 10 |
| QUEUED | 15 |
| BLOCKED | 4 |
| SKIPPED | 3 |
| NOT RUN | 3 |
| **Tổng** | **100** |

Nếu BLOCKED và SKIPPED đã được kết luận cho run này, số test ở trạng thái kết thúc là 58 + 7 + 4 + 3 = 72. Tiến độ hoàn tất theo trạng thái là 72%. Trong đó, chỉ 65 test đã được đánh giá kết quả sản phẩm theo ví dụ này (58 PASSED và 7 FAILED). Bốn test BLOCKED và ba test SKIPPED đã được xử lý về mặt vận hành nhưng không phải test đạt.

Các chỉ số nên được trình bày riêng:

**Tỷ lệ hoàn tất**

\[
\text{Completion} =
\frac{\text{Số test ở trạng thái kết thúc}}
{\text{Tổng test trong phạm vi}}
\times 100\%
\]

**Tỷ lệ thực thi**

\[
\text{Execution coverage} =
\frac{\text{Số test đã thực sự bắt đầu attempt}}
{\text{Tổng test trong phạm vi}}
\times 100\%
\]

**Tỷ lệ PASS trên kết quả được đánh giá**

\[
\text{Pass rate} =
\frac{\text{Số execution PASSED}}
{\text{Số execution PASSED + FAILED}}
\times 100\%
\]

Trong ví dụ, completion là 72%. Có 75 test đã bắt đầu attempt (58 PASSED, 7 FAILED và 10 RUNNING), nên execution coverage là 75%. Trong số đó, 65 test đã có kết quả đánh giá PASS hoặc FAIL; pass rate là \(58 / (58 + 7) \times 100\% \approx 89,2\%\). Các số liệu này trả lời những câu hỏi khác nhau và không được thay thế cho nhau.

Nếu tổ chức quyết định đưa TIMED OUT vào mẫu số của pass rate, cần công bố quy tắc đó và áp dụng nhất quán. BLOCKED, SKIPPED, CANCELLED, NOT RUN và ERROR cần được hiển thị riêng để người xem hiểu phạm vi chưa được đánh giá. Với một số hệ thống, ERROR có thể được phân tích là lỗi hạ tầng và không đưa vào mẫu số đánh giá sản phẩm; quyết định này cần được ghi rõ trong định nghĩa chỉ số.

### Không thay đổi mẫu số một cách âm thầm

Khi test được thêm, bỏ hoặc loại khỏi phạm vi, cần lưu sự kiện thay đổi phạm vi cùng lý do, người quyết định và thời điểm. Có thể hiển thị hai con số:

- **Phạm vi ban đầu:** tập test đã được phê duyệt trước khi chạy.
- **Phạm vi hiện tại:** tập test sau các thay đổi có ghi nhận.

Nếu cần so sánh giữa các lần chạy, phải nêu rõ dùng phạm vi ban đầu hay phạm vi hiện tại. Việc bỏ một test khó hoặc lỗi thời có thể là quyết định hợp lệ, nhưng không được làm biến mất dấu vết của nó khỏi báo cáo.

## 7. Bảng tiến độ cần cho biết điều gì?

Một bảng theo dõi hữu ích phải giúp người xem trả lời nhanh: test nào đang chạy, test nào thất bại, test nào bị chặn, ai đang phụ trách và bằng chứng ở đâu.

Các trường nên có:

| Trường | Mục đích |
|---|---|
| Test ID và tên | Định danh test và giúp nhận diện chức năng |
| Suite hoặc nhóm | Xem tiến độ theo phạm vi |
| Trạng thái hiện tại | Thể hiện trạng thái thực tế mới nhất |
| Attempt hiện tại | Biết test đã thử bao nhiêu lần |
| Người/worker phụ trách | Xác định đầu mối xử lý |
| Thời điểm cập nhật | Đánh giá dữ liệu có mới hay không |
| Thời gian chạy | Phát hiện test kéo dài hoặc timeout |
| Môi trường/build | Xác định ngữ cảnh kết quả |
| Lý do BLOCKED/ERROR | Biết điều kiện nào đang cản trở |
| Defect liên quan | Theo dõi xử lý lỗi sản phẩm |
| Evidence | Mở log, ảnh, trace hoặc báo cáo |
| Nhãn bổ sung | RETRIED, FLAKY, QUARANTINED hoặc mức rủi ro |

Người xem nên lọc được theo trạng thái, suite, người phụ trách, mức rủi ro, thời gian và defect. Có thể nhóm theo suite hoặc thành phần để phát hiện một vùng đang có nhiều lỗi hoặc bị chặn.

Một bảng mẫu:

| Test ID | Chức năng | Trạng thái | Attempt | Phụ trách | Cập nhật gần nhất |
|---|---|---|---:|---|---|
| AUTH-001 | Đăng nhập hợp lệ | PASSED | 1 | QA A | 09:10 |
| AUTH-002 | Đăng nhập sai mật khẩu | FAILED | 1 | QA A | 09:12 |
| ORD-014 | Tạo đơn hợp lệ | RUNNING | 2 | Worker 03 | 09:16 |
| ORD-015 | Tạo đơn vượt tồn kho | BLOCKED | 0 | QA B | 09:14 |
| PAY-006 | Thanh toán sandbox | QUEUED | 0 | Worker 02 | 09:15 |
| PROF-003 | Cập nhật hồ sơ | SKIPPED | 0 | QA C | 09:11 |

Bảng trên là ảnh chụp trạng thái tại một thời điểm. Nếu dữ liệu thay đổi, bảng phải cập nhật từ nguồn sự kiện hoặc kho trạng thái chuẩn. Không nên để người dùng phải đoán liệu một test RUNNING đã bị treo hay dữ liệu chưa được làm mới.

## 8. Từ sự kiện đến trạng thái hiển thị

Một cách vận hành đáng tin cậy là lưu các sự kiện thay đổi trạng thái, sau đó xây dựng trạng thái hiện tại từ sự kiện mới nhất hợp lệ. Ví dụ:

- test.scheduled: test được đưa vào phạm vi và hàng đợi.
- test.started: worker bắt đầu attempt.
- test.progress: runner gửi thông tin tiến trình nếu công cụ hỗ trợ.
- test.passed: attempt đạt điều kiện mong đợi.
- test.failed: attempt không đạt assertion.
- test.blocked: không thể chạy do điều kiện tiên quyết.
- test.skipped: test được loại theo quy tắc.
- test.timed_out: attempt hết thời hạn.
- test.error: runner hoặc harness gặp lỗi.
- test.cancelled: attempt hoặc execution bị hủy.

Mỗi sự kiện nên mang định danh test run, test ID, attempt ID, sequence hoặc version, thời điểm xảy ra, nguồn phát và payload cần thiết. Ví dụ:

~~~json
{
  "event_id": "evt-8f21",
  "event_type": "test.failed",
  "run_id": "run-2026-12-11-004",
  "test_id": "ORD-014",
  "attempt_id": "ORD-014-attempt-1",
  "sequence": 12,
  "occurred_at": "2026-12-11T09:12:35+07:00",
  "actor": "worker-03",
  "reason_code": "ASSERTION_MISMATCH",
  "evidence": [
    "reports/run-004/ORD-014/attempt-1/trace.json"
  ]
}
~~~

Đây là ví dụ cấu trúc minh họa. Tên trường và định dạng thời gian cần được thống nhất trong hệ thống thực tế. Nên lưu thời gian theo chuẩn có múi giờ hoặc UTC và hiển thị theo múi giờ người xem.

Kho sự kiện giữ lịch sử bất biến hoặc có cơ chế hiệu chỉnh được kiểm soát. Bảng trạng thái hiện tại là bản chiếu phục vụ truy vấn nhanh. Khi sự kiện đến trễ hoặc bị gửi lặp, bộ xử lý cần kiểm tra event ID, attempt ID và thứ tự phiên bản để tránh lùi trạng thái hoặc tăng bộ đếm hai lần.

Một ví dụ: runner gửi test.passed sau khi attempt đã bị đánh dấu CANCELLED vì người vận hành hủy run. Hệ thống cần xác định sự kiện nào hợp lệ theo thứ tự và chính sách hủy, thay vì để sự kiện đến sau tự động ghi đè trạng thái. Cần lưu cả sự kiện đến trễ để điều tra, nhưng không được âm thầm thay đổi kết quả đã chốt.

## 9. Phân biệt trạng thái test với trạng thái test run

Test run là đối tượng bao ngoài nhiều test. Nó có vòng đời riêng, ví dụ:

| Trạng thái test run | Ý nghĩa |
|---|---|
| CREATED | Run đã được tạo, chưa chuẩn bị |
| PREPARING | Đang chuẩn bị môi trường, dữ liệu và cấu hình |
| RUNNING | Có test đang thực thi hoặc còn test chờ xử lý |
| COMPLETED | Phạm vi đã xử lý xong theo tiêu chí và không có kết quả lỗi cần báo |
| COMPLETED WITH ISSUES | Đã kết thúc nhưng có FAILED, TIMED OUT, ERROR hoặc rủi ro chưa được giải quyết |
| BLOCKED | Run không thể tiếp tục do điều kiện chung |
| CANCELLED | Run bị hủy theo quyết định có ghi nhận |
| ERROR | Bộ điều phối hoặc hạ tầng của run gặp lỗi nghiêm trọng |

Tên trạng thái run có thể khác theo công cụ. Điều quan trọng là định nghĩa cách tổng hợp. Ví dụ, một run không nên chuyển COMPLETED chỉ vì mọi test đã rời RUNNING nếu còn test NOT RUN hoặc QUEUED. Run chỉ được kết thúc khi phạm vi đã được xử lý theo quy tắc đã thống nhất, hoặc khi có quyết định rõ ràng rằng phần còn lại bị hủy, chặn hay loại khỏi phạm vi.

Một test FAILED không nhất thiết làm run dừng ngay. Nếu chính sách cho phép tiếp tục, các test độc lập vẫn có thể chạy để thu thập thêm bằng chứng. Ngược lại, một điều kiện chung như môi trường không sẵn sàng có thể khiến nhiều test chuyển BLOCKED và run chuyển BLOCKED.

Báo cáo nên hiển thị đồng thời trạng thái run và phân bố trạng thái test. Chỉ hiển thị “Run: COMPLETED WITH ISSUES” không đủ để biết có bao nhiêu test thất bại, bị chặn hay chưa chạy.

## 10. Theo dõi phụ thuộc và trạng thái BLOCKED

Một test có thể phụ thuộc vào kết quả của test hoặc bước chuẩn bị khác. Ví dụ, kiểm thử hoàn tiền cần có giao dịch đã thanh toán. Nếu bước tạo giao dịch chưa hoàn tất, test hoàn tiền có thể QUEUED hoặc BLOCKED tùy mô hình điều phối.

Cần phân biệt:

- **QUEUED:** test đủ điều kiện chạy nhưng đang chờ tài nguyên hoặc vị trí trong hàng đợi.
- **BLOCKED:** test chưa đủ điều kiện chạy vì phụ thuộc hoặc điều kiện tiên quyết chưa đáp ứng.
- **NOT RUN:** test chưa được lên lịch hoặc chưa có quyết định đưa vào hàng đợi.

Lý do BLOCKED nên có mã phân loại và thông tin phụ thuộc. Ví dụ:

| Test | Trạng thái | Lý do | Phụ thuộc |
|---|---|---|---|
| PAY-012 | BLOCKED | Chưa có giao dịch thanh toán | PAY-004 |
| INV-008 | BLOCKED | Dịch vụ tồn kho chưa healthy | Inventory API |
| AUTH-020 | QUEUED | Đang chờ worker | Worker pool |
| PROF-005 | NOT RUN | Chưa đến giai đoạn thực thi | — |

Khi điều kiện được khôi phục, hệ thống có thể lập lịch lại test BLOCKED bằng một sự kiện mới. Lịch sử phải cho biết thời gian bị chặn, nguyên nhân, thời điểm giải quyết và số lần chuyển trạng thái. Không nên để BLOCKED kéo dài mà không có người phụ trách hoặc thời điểm xem xét.

Nếu một test bị chặn bởi test khác, cần thể hiện quan hệ phụ thuộc để người điều phối biết việc sửa test nguồn có thể giải phóng những test nào. Tuy nhiên, không được đánh dấu test phụ thuộc là FAILED chỉ vì test nguồn thất bại; kết quả đó chưa chứng minh hành vi của test phụ thuộc sai.

## 11. Phát hiện test chạy lâu, treo hoặc mất cập nhật

Một test RUNNING trong thời gian dài có thể đang xử lý bình thường, bị treo, chờ dịch vụ hoặc runner mất kết nối. Trạng thái RUNNING đơn lẻ không đủ để phân biệt các trường hợp này.

Nên theo dõi:

- Thời điểm bắt đầu và thời gian thực thi đã trôi qua.
- Thời gian tối đa dự kiến hoặc timeout được cấu hình.
- Heartbeat hoặc cập nhật tiến trình gần nhất.
- Trạng thái worker và kết nối với bộ điều phối.
- Log, trace hoặc bước hiện tại nếu runner cung cấp.
- Thời gian chạy lịch sử của test tương tự.

Có thể đặt ngưỡng cảnh báo dựa trên percentile thời gian chạy lịch sử thay vì một con số cố định cho mọi test. Ví dụ, nếu một test thường hoàn tất trong vài giây nhưng đã chạy lâu hơn nhiều lần mức percentile 95, hệ thống có thể gắn nhãn LONG RUNNING và yêu cầu kiểm tra. Nhãn này không tự động đổi trạng thái test thành FAILED.

Nếu heartbeat mất, hệ thống nên chuyển sang trạng thái giám sát trung gian như SUSPECTED STALE hoặc ghi nhận cảnh báo, rồi xác minh worker trước khi kết luận ERROR hay CANCELLED. Tránh kết thúc một attempt chỉ vì một gói cập nhật bị trễ trong mạng.

Timeout phải được cấu hình phù hợp với mục đích test. Một timeout quá ngắn tạo lỗi giả; một timeout quá dài làm chậm pipeline và giữ worker không cần thiết. Mỗi timeout cần lưu giá trị áp dụng để có thể giải thích vì sao attempt kết thúc.

## 12. Theo dõi flaky test và kết quả sau retry

Flaky test cần được nhận diện qua lịch sử, không chỉ qua trạng thái của một attempt. Các dấu hiệu gồm:

- Cùng build và cấu hình nhưng kết quả PASS/FAIL thay đổi.
- Test thường thất bại ở lần đầu rồi thành công khi retry.
- Thất bại tập trung ở thời điểm môi trường tải cao.
- Kết quả thay đổi theo thứ tự hoặc mức độ chạy song song.
- Test phụ thuộc vào dữ liệu, đồng hồ hoặc dịch vụ ngoài không được kiểm soát.

Nên theo dõi tỷ lệ flaky theo cửa sổ thời gian, test ID, suite, môi trường và loại runner. Một test có nhãn FLAKY vẫn cần trạng thái execution cụ thể trong run hiện tại. Ví dụ, execution có thể PASSED sau retry nhưng lịch sử vẫn cho thấy độ tin cậy thấp.

Khi dashboard ghi “PASSED (2 attempts)” hoặc “PASSED, retried”, người xem hiểu rằng test đã đạt ở lần cuối nhưng có sự cố trước đó. Nếu chính sách phát hành yêu cầu không có retry ở test quan trọng, hệ thống có thể coi kết quả này là cần xem xét hoặc không đủ điều kiện tự động phát hành.

## 13. Thiết kế dashboard và cảnh báo

Dashboard nên phục vụ các vai trò khác nhau nhưng dùng cùng nguồn trạng thái.

**QA và test engineer** cần xem từng test, attempt, bằng chứng, lỗi và người phụ trách để điều tra nhanh.

**Developer** cần lọc theo component, commit, pull request và defect để biết thay đổi nào gây ra thất bại.

**Release owner** cần xem phạm vi đã hoàn tất, tỷ lệ PASS, lỗi nghiêm trọng, test bị chặn, test chưa chạy và rủi ro còn lại.

**Platform hoặc DevOps** cần thấy worker, queue, thời gian chạy, lỗi runner, môi trường và xu hướng sử dụng tài nguyên.

Các vùng thông tin thường hữu ích:

1. Tóm tắt run: ID, build, môi trường, thời gian và trạng thái tổng thể.
2. Phân bố trạng thái: số lượng và tỷ lệ từng trạng thái.
3. Danh sách test: trạng thái hiện tại, attempt, owner và thời điểm cập nhật.
4. Test cần chú ý: FAILED, BLOCKED, ERROR, TIMED OUT và RUNNING quá lâu.
5. Tiến độ theo suite hoặc component.
6. Xu hướng: thời gian chạy, tỷ lệ flaky, tỷ lệ retry và lịch sử thất bại.
7. Liên kết bằng chứng và defect.

Cảnh báo cần gắn với hành động. Ví dụ:

- FAILED ở test thuộc luồng thanh toán quan trọng: thông báo người phụ trách và liên kết defect hoặc run.
- BLOCKED kéo dài: yêu cầu kiểm tra phụ thuộc hoặc môi trường.
- Worker mất heartbeat: chuyển cảnh báo đến người vận hành runner.
- Tỷ lệ retry tăng: mở điều tra độ ổn định của suite.
- Còn test NOT RUN gần thời hạn phát hành: hiển thị rõ phạm vi chưa có bằng chứng.

Không nên gửi cảnh báo cho mọi chuyển trạng thái nếu điều đó tạo quá nhiều thông báo. Có thể gom sự kiện theo nhóm, đặt ngưỡng và ưu tiên theo rủi ro. Tuy vậy, dashboard vẫn cần giữ đầy đủ lịch sử để điều tra sau này.

## 14. Tích hợp với CI/CD

Trong CI/CD, trạng thái test thường được cập nhật tự động từ test runner, job orchestrator và hệ thống báo cáo. Pipeline cần giữ liên kết giữa job, test run, test case, attempt và artifact.

Một luồng tổng quát:

~~~mermaid
flowchart TD
    A["Commit hoặc sự kiện phát hành"] --> B["Tạo test run và chốt phạm vi"]
    B --> C["Chuẩn bị môi trường và dữ liệu"]
    C --> D{"Preflight đạt?"}
    D -- "Không" --> E["Ghi BLOCKED hoặc ERROR"]
    D -- "Có" --> F["Lập lịch test"]
    F --> G["Worker nhận test"]
    G --> H["Gửi sự kiện bắt đầu và kết quả"]
    H --> I["Cập nhật trạng thái từng test"]
    I --> J["Tổng hợp dashboard và báo cáo"]
    J --> K{"Đạt điều kiện phát hành?"}
    K -- "Có" --> L["Cho phép bước tiếp theo"]
    K -- "Không" --> M["Giữ lại và chuyển xử lý"]
~~~

Các điểm cần kiểm soát:

- Mỗi test run có ID duy nhất và gắn với commit/build.
- Runner gửi sự kiện có attempt ID và thứ tự để nhận diện retry.
- Job lưu báo cáo ngay cả khi thất bại hoặc bị hủy.
- Pipeline không coi job thành công là mọi test đều PASSED nếu có test bị bỏ qua hoặc không chạy.
- Quy tắc chặn phát hành được định nghĩa trước, ví dụ test bắt buộc phải PASSED và không có lỗi nghiêm trọng chưa xử lý.
- Lỗi runner và lỗi sản phẩm được phân biệt để chuyển đúng nhóm.
- Sự kiện đến trễ, gửi lặp hoặc mất kết nối được xử lý có kiểm soát.
- Dashboard cho biết thời điểm cập nhật cuối cùng và nguồn dữ liệu.

Ví dụ cấu trúc kết quả tổng hợp:

~~~json
{
  "run_id": "run-2026-12-11-004",
  "scope": {
    "planned": 100,
    "scope_version": 3
  },
  "counts": {
    "passed": 58,
    "failed": 7,
    "running": 10,
    "queued": 15,
    "blocked": 4,
    "skipped": 3,
    "not_run": 3
  },
  "updated_at": "2026-12-11T09:17:00+07:00"
}
~~~

Đây là dữ liệu minh họa. Trong hệ thống thực tế, số lượng cần được tính từ trạng thái chuẩn theo test execution, không cộng trực tiếp các attempt như thể mỗi attempt là một test khác nhau.

## 15. Quy trình cập nhật trạng thái cho test thủ công

Không phải mọi test đều được chạy bởi automation. Với test thủ công, người kiểm thử cần cập nhật trạng thái ngay khi có sự kiện quan trọng và đính kèm bằng chứng.

Một quy trình đơn giản:

1. Nhận test đã được phân công và kiểm tra điều kiện tiền đề.
2. Chuyển sang RUNNING khi thực sự bắt đầu.
3. Ghi kết quả quan sát được, bước đã thực hiện và dữ liệu sử dụng.
4. Chuyển sang PASSED hoặc FAILED khi hoàn tất đánh giá.
5. Nếu không thể tiếp tục, chọn BLOCKED và ghi rõ điều kiện cản trở.
6. Nếu chủ động không thực hiện, chọn SKIPPED và ghi lý do, người quyết định hoặc quy tắc áp dụng.
7. Đính kèm ảnh, log, video hoặc liên kết defect phù hợp.
8. Nếu chạy lại sau sửa lỗi, tạo attempt mới và liên kết với defect hoặc lần chạy trước.

Người kiểm thử không nên chọn PASSED chỉ vì không thấy lỗi trong một bước nếu test case còn các bước bắt buộc chưa thực hiện. Nếu cần dừng giữa chừng, trạng thái phải thể hiện test chưa hoàn tất theo quy ước của nhóm.

Với test thủ công, hệ thống nên lưu người cập nhật và thời điểm. Nếu một người sửa trạng thái sau khi đã hoàn tất, cần lưu lý do và lịch sử để báo cáo không mất tính kiểm toán.

## 16. Ví dụ: theo dõi regression cho luồng đặt hàng

Giả sử nhóm kiểm thử một thay đổi ở luồng đặt hàng với 12 test. Tại thời điểm xem dashboard:

| Nhóm | Test | Trạng thái |
|---|---|---|
| Đăng nhập | AUTH-001 | PASSED |
| Đăng nhập | AUTH-002 | PASSED |
| Danh mục | CAT-004 | PASSED |
| Tạo đơn | ORD-010 | PASSED |
| Tạo đơn | ORD-011 | FAILED |
| Tạo đơn | ORD-012 | RUNNING |
| Tạo đơn | ORD-013 | QUEUED |
| Tồn kho | INV-005 | BLOCKED |
| Tồn kho | INV-006 | BLOCKED |
| Thanh toán | PAY-003 | PASSED |
| Thanh toán | PAY-004 | SKIPPED |
| Hồ sơ | PROF-002 | NOT RUN |

Từ bảng này, nhóm có thể thấy:

- 5 test PASSED và 1 test FAILED đã có kết quả đánh giá.
- 1 test đang RUNNING và 1 test đang QUEUED.
- 2 test BLOCKED do điều kiện tồn kho chưa sẵn sàng.
- 1 test SKIPPED theo quyết định đã ghi nhận.
- 1 test chưa được chạy.

Tiến độ hoàn tất là 9/12 nếu BLOCKED và SKIPPED đã được chốt là trạng thái kết thúc cho run. Tỷ lệ PASS trong số test có kết quả đánh giá là 5/6. Hai chỉ số này không thể thay thế cho nhau: nhóm đã xử lý trạng thái của 9 test, nhưng chỉ có 6 test đã được đánh giá PASS/FAIL.

ORD-011 cần được phân tích và liên kết với defect nếu bằng chứng xác nhận lỗi sản phẩm. INV-005 và INV-006 cần một đầu mối xử lý dịch vụ tồn kho; khi điều kiện được khôi phục, nhóm có thể đưa chúng trở lại hàng đợi bằng một attempt mới hoặc một sự kiện lập lịch mới theo chính sách. ORD-012 và ORD-013 vẫn cần được theo dõi. PROF-002 cần được xác định có nằm trong phạm vi bắt buộc trước khi kết thúc run hay không.

Nếu nhóm chỉ hiển thị “75% hoàn thành” mà không có phân bố trạng thái, người phụ trách phát hành sẽ không biết 25% còn lại là test đang chạy, test bị chặn hay test chưa bắt đầu. Phân bố trạng thái giúp quyết định hành động cụ thể hơn.

## 17. Các lỗi thường gặp khi theo dõi tiến độ

**Đếm mọi trạng thái khác NOT RUN thành hoàn tất:** QUEUED và RUNNING vẫn đang diễn ra. Cần định nghĩa tập trạng thái kết thúc và tính completion theo tập đó.

**Coi BLOCKED hoặc SKIPPED là PASS:** hai trạng thái này không chứng minh hành vi sản phẩm đạt yêu cầu. Cần báo cáo riêng.

**Ghi đè attempt cũ khi retry:** làm mất lịch sử thất bại. Cần tạo attempt mới và giữ kết quả của từng lần thử.

**Dùng trạng thái suite thay cho trạng thái từng test:** che khuất test cụ thể đang lỗi hoặc bị chặn. Cần lưu trạng thái chi tiết và chỉ tổng hợp ở lớp báo cáo.

**Để test RUNNING vô thời hạn:** dashboard không thể phân biệt test lâu bất thường với runner mất kết nối. Cần theo dõi thời gian, heartbeat và timeout.

**Thay đổi phạm vi mà không lưu lịch sử:** làm sai mẫu số và khiến phần trăm tiến độ không thể so sánh. Cần version hóa phạm vi và ghi lý do thay đổi.

**Cập nhật trạng thái thủ công mà không có lý do:** khiến người xem không biết ai đã thay đổi kết quả và tại sao. Cần lưu actor, timestamp và reason.

**Nhận sự kiện trùng lặp hoặc đến sai thứ tự:** có thể làm bộ đếm tăng hai lần hoặc trạng thái lùi. Cần event ID, attempt ID, sequence và xử lý idempotent.

**Chỉ hiển thị phần trăm tổng thể:** không cho biết điểm nghẽn nằm ở suite, môi trường hay worker nào. Cần phân bố trạng thái và bộ lọc theo nhóm.

**Coi PASSED sau retry là hoàn toàn ổn định:** che khuất flaky test. Cần giữ lịch sử attempt và hiển thị nhãn RETRIED hoặc FLAKY.

## 18. Checklist triển khai theo dõi trạng thái

**Trước test run**

- [ ] Chốt phạm vi test và lưu phiên bản phạm vi.
- [ ] Thống nhất ý nghĩa từng trạng thái và điều kiện kết thúc.
- [ ] Xác định chính sách retry, timeout, hủy và xử lý phụ thuộc.
- [ ] Gán test ID, run ID và cơ chế tạo attempt ID.
- [ ] Kiểm tra runner, worker, dashboard và nơi lưu bằng chứng.
- [ ] Xác định người phụ trách cho test quan trọng và phụ thuộc chung.

**Trong test run**

- [ ] Cập nhật trạng thái khi có sự kiện thực tế.
- [ ] Ghi thời điểm, actor và attempt cho mỗi lần chuyển trạng thái.
- [ ] Giữ lại lịch sử của mọi retry.
- [ ] Theo dõi test RUNNING lâu, heartbeat và worker.
- [ ] Ghi rõ lý do BLOCKED, SKIPPED, ERROR và CANCELLED.
- [ ] Hiển thị thời điểm cập nhật cuối cùng của dashboard.
- [ ] Kiểm tra số lượng test theo trạng thái có khớp phạm vi hay không.

**Khi kết thúc**

- [ ] Xác nhận không còn test ở trạng thái chưa xử lý ngoài kế hoạch.
- [ ] Tổng hợp completion, execution coverage và pass rate theo định nghĩa đã công bố.
- [ ] Báo cáo riêng FAILED, BLOCKED, SKIPPED, ERROR và TIMED OUT.
- [ ] Liên kết defect, bằng chứng và các attempt.
- [ ] Lưu snapshot kết quả và lịch sử sự kiện.
- [ ] Ghi rõ phần chưa được kiểm thử và rủi ro còn lại.
- [ ] Xác nhận trạng thái test run phù hợp với trạng thái từng test.

## 19. Nguyên tắc cần duy trì

Theo dõi tiến độ theo trạng thái thực tế cần dựa trên các nguyên tắc:

1. **Trạng thái có định nghĩa:** mọi thành viên hiểu giống nhau về PASS, FAIL, BLOCKED, SKIPPED và các trạng thái khác.
2. **Trạng thái có bằng chứng:** kết quả được gắn với attempt, thời điểm, môi trường và artifact.
3. **Lịch sử không bị mất:** retry và điều chỉnh trạng thái đều để lại dấu vết.
4. **Tiến độ có mẫu số rõ:** phạm vi test được xác định và mọi thay đổi đều được ghi nhận.
5. **Chỉ số không đánh tráo ý nghĩa:** completion, execution coverage và pass rate được trình bày riêng.
6. **Tổng hợp có thể giải thích:** trạng thái run được tính từ trạng thái test theo quy tắc công khai.
7. **Cập nhật đáng tin cậy:** sự kiện trùng lặp, đến trễ hoặc sai thứ tự không làm hỏng trạng thái.
8. **Có người chịu trách nhiệm:** test lỗi, test bị chặn, runner mất kết nối và trạng thái bất thường đều có đầu mối xử lý.

Khi mỗi test phản ánh đúng trạng thái hiện tại và giữ được lịch sử chuyển trạng thái, nhóm có thể biết phần việc nào đã hoàn tất, phần nào còn đang chạy và phần nào cần can thiệp. Tiến độ lúc đó trở thành bằng chứng vận hành để điều phối kiểm thử, xử lý defect, tổ chức hồi quy và đánh giá điều kiện phát hành.

