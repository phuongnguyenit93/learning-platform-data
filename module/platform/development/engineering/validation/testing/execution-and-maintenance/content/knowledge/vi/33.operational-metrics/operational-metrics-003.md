# Tỷ lệ thất bại, flaky rate và tỷ lệ pass sau retry

Trong vận hành kiểm thử, một lần chạy màu xanh chưa đủ để kết luận bộ kiểm thử đáng tin cậy. Một test có thể thất bại ở lần chạy đầu rồi vượt qua khi chạy lại; pipeline khi đó có thể thành công, nhưng tín hiệu ban đầu vẫn cho thấy có sự bất ổn cần điều tra. Ngược lại, một test thất bại lặp lại ổn định thường là dấu hiệu của lỗi sản phẩm, lỗi test hoặc cấu hình sai.

Bài học này thuộc phạm vi **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**: tổ chức các đợt kiểm thử có thể tái lập, ghi nhận kết quả và bằng chứng, phân tích thất bại, quản lý defect, bảo trì test suite và tích hợp các chỉ số vào CI/CD. Ba chỉ số chính cần được đọc cùng nhau là tỷ lệ thất bại, flaky rate và tỷ lệ pass sau retry.

Sau bài học, người vận hành có thể:

- Phân biệt thất bại ổn định, lỗi thực thi và test không ổn định (flaky test).
- Xác định tử số, mẫu số và phạm vi quan sát cho từng chỉ số.
- Đọc kết quả trước retry và sau retry mà không làm mất dấu lần thất bại đầu tiên.
- Dùng xu hướng chỉ số để ưu tiên điều tra, xử lý defect và cải thiện pipeline.

## 1. Ba chỉ số trả lời ba câu hỏi khác nhau

### Tỷ lệ thất bại

Tỷ lệ thất bại cho biết bao nhiêu test không đạt trong một phạm vi chạy đã xác định. Tuy nhiên, từ “thất bại” có thể chỉ lỗi assertion của sản phẩm hoặc test, cũng có thể bao gồm lỗi môi trường khiến test không chạy đến bước kiểm tra. Vì vậy, báo cáo vận hành nên tách ít nhất hai kết quả:

- **FAIL**: test đã thực thi và điều kiện kiểm tra không đạt, chẳng hạn giá trị thực tế khác kỳ vọng.
- **ERROR**: test không thể hoàn tất do lỗi thực thi, chẳng hạn runner mất kết nối, môi trường không sẵn sàng hoặc dịch vụ phụ thuộc không khởi động được.

`FAIL` và `ERROR` đều là kết quả không đạt của lần chạy, nhưng cần cách xử lý khác nhau. `FAIL` thường cần kiểm tra sản phẩm, test hoặc dữ liệu. `ERROR` thường cần kiểm tra môi trường, cấu hình, runner và dịch vụ phụ thuộc. Một số hệ thống gộp chúng thành trạng thái failed; nếu vậy, báo cáo vẫn nên lưu nguyên nhân chi tiết để phân tích được.

### Flaky rate

Một **flaky test** là test có kết quả không ổn định giữa những lần thực thi trong điều kiện có thể so sánh, dù mã sản phẩm, phiên bản test, cấu hình và dữ liệu đầu vào không thay đổi theo cách giải thích được sự khác biệt. Cùng một test có lúc PASS, lúc FAIL hoặc ERROR mà không có thay đổi liên quan là dấu hiệu cần điều tra.

Flaky rate đo mức độ phổ biến của các test không ổn định trong bộ test. Nó giúp trả lời câu hỏi: *Có bao nhiêu test trong phạm vi quan sát đang cho kết quả thiếu nhất quán?*

Một lần FAIL rồi PASS sau retry là **tín hiệu nghi ngờ flaky**, nhưng chưa đủ để kết luận. Lần retry có thể đã chạy trên runner khác, dùng dữ liệu khác, gặp trạng thái môi trường khác hoặc tình cờ chạy sau khi một dịch vụ phục hồi. Cần kiểm tra các lần chạy tương đương và bằng chứng đi kèm trước khi gắn nhãn flaky.

### Tỷ lệ pass sau retry

Tỷ lệ pass sau retry đo khả năng các test không đạt ở lần đầu đạt ở lần chạy lại theo chính sách retry đã chọn. Chỉ số này cho biết retry đang khôi phục được bao nhiêu trường hợp, nhưng không chứng minh lỗi ban đầu vô hại.

Nếu tỷ lệ pass sau retry cao trong khi flaky rate cũng cao, pipeline có thể thường xuyên che khuất các test không ổn định. Nếu tỷ lệ pass sau retry thấp, lỗi có thể tái hiện ổn định hoặc retry không xử lý đúng nguyên nhân. Cần đọc các chỉ số cùng với loại lỗi và mức độ nghiêm trọng của test.

## 2. Chuẩn hóa dữ liệu trước khi tính

Muốn so sánh chỉ số giữa các lần chạy, hệ thống cần lưu kết quả theo từng **test case và từng attempt**. Không ghi đè kết quả lần đầu bằng kết quả retry. Mỗi attempt cần giữ được mối liên hệ với cùng một test case và một lượt chạy CI.

Một bản ghi kết quả nên có tối thiểu các trường sau:

| Trường | Ý nghĩa |
| --- | --- |
| `run_id` | Định danh lượt chạy pipeline hoặc test suite. |
| `test_case_id` | Định danh ổn định của test case qua các lần chạy. |
| `attempt_no` | Số thứ tự lần thực thi, bắt đầu từ 1. |
| `outcome` | `PASS`, `FAIL`, `ERROR`, `SKIP` hoặc `CANCELLED`. |
| `failure_type` | Phân loại nguyên nhân, ví dụ assertion, timeout, network, runner hoặc test data. |
| `commit_sha` | Phiên bản mã được kiểm thử. |
| `environment` | Môi trường, phiên bản dịch vụ, cấu hình và nền tảng liên quan. |
| `runner_id` | Máy hoặc worker thực thi test. |
| `started_at`, `duration` | Thời điểm bắt đầu và thời lượng attempt. |
| `artifact_refs` | Liên kết đến log, screenshot, trace, report và dữ liệu chẩn đoán. |
| `retry_reason`, `retry_policy` | Lý do chạy lại và phiên bản chính sách retry. |

Quy ước trạng thái phải nhất quán. `SKIP` là test được chủ động bỏ qua; `CANCELLED` là lần chạy bị hủy trước khi có kết quả cuối. Hai trạng thái này thường không nằm trong mẫu số của tỷ lệ pass/fail, nhưng cần được đếm và báo cáo riêng để phát hiện suite bị bỏ qua quá nhiều. Không tự động đổi `ERROR` thành `FAIL` hoặc ngược lại khi chưa có quy tắc phân loại rõ ràng.

Trước khi so sánh, hãy xác định rõ phạm vi: một pipeline, một commit, một nhánh, một môi trường, một nền tảng hay một cửa sổ thời gian. Không trộn kết quả của các suite khác nhau hoặc các môi trường khác nhau vào cùng một tỷ lệ nếu chưa giải thích được sự khác biệt.

## 3. Công thức và mẫu số

Các tổ chức có thể chọn định nghĩa khác nhau. Điều quan trọng là đặt tên chỉ số rõ ràng, công bố tử số và mẫu số, rồi giữ nguyên định nghĩa khi so sánh theo thời gian. Các công thức dưới đây tính theo **test case**, không tính từng attempt như một test độc lập.

| Chỉ số | Công thức | Cách đọc |
| --- | --- | --- |
| Tỷ lệ assertion fail lần đầu | `Số test có attempt 1 = FAIL / Số test có attempt 1 = PASS hoặc FAIL × 100%` | Đo tỷ lệ kiểm tra không đạt trong số test đã có kết quả assertion. `ERROR` được theo dõi riêng. |
| Tỷ lệ execution error lần đầu | `Số test có attempt 1 = ERROR / Số test có attempt 1 = PASS, FAIL hoặc ERROR × 100%` | Đo tỷ lệ test không hoàn tất do lỗi thực thi trong tổng số test có kết quả. |
| Tỷ lệ không đạt lần đầu | `Số test có attempt 1 = FAIL hoặc ERROR / Số test có attempt 1 = PASS, FAIL hoặc ERROR × 100%` | Cho biết tỷ lệ test không đạt rộng hơn, bao gồm cả assertion fail và execution error. |
| Flaky test prevalence | `Số test case được xác nhận flaky / Số test case đủ điều kiện quan sát × 100%` | Đo tỷ lệ test không ổn định trong tập test có đủ số lần chạy tương đương. |
| Tỷ lệ pass sau retry | `Số test không đạt lần đầu và có kết quả cuối sau retry = PASS / Số test không đạt lần đầu đã được retry × 100%` | Đo tỷ lệ khôi phục trong nhóm thực sự được chạy lại. |
| Tỷ lệ pass cuối cùng của suite | `Số test có kết quả cuối = PASS / Số test có kết quả cuối = PASS, FAIL hoặc ERROR × 100%` | Cho biết trạng thái cuối của suite sau khi áp dụng chính sách retry. |

Với flaky test prevalence, cần quy định tiêu chí xác nhận. Ví dụ, một nhóm có thể yêu cầu test được quan sát ít nhất 5 lần trong cùng một commit hoặc trên các commit không có thay đổi liên quan, cùng cấu hình và môi trường tương đương. Con số 5 chỉ là ví dụ về chính sách lấy mẫu, không phải ngưỡng phổ quát. Test chưa đủ số lần quan sát nên được ghi là **chưa đủ dữ liệu**, không mặc định là ổn định.

Tỷ lệ pass sau retry có mẫu số là những test không đạt lần đầu **đã được retry**. Vì vậy, hãy báo cáo thêm độ bao phủ retry: số test không đạt đủ điều kiện đã được retry chia cho tổng số test không đạt đủ điều kiện. Nếu chỉ retry một nhóm nhỏ được chọn lọc, tỷ lệ pass sau retry có thể tạo ấn tượng tốt hơn thực tế.

Khi có nhiều hơn một lần retry, hãy thống nhất “kết quả cuối” là kết quả của attempt cuối cùng theo chính sách. Nếu nhóm muốn đo trường hợp “đã từng pass ở bất kỳ lần retry nào”, hãy đặt tên riêng, chẳng hạn `recovered_at_any_retry`, và không trộn nó với tỷ lệ pass cuối cùng.

## 4. Ví dụ tính toán

Giả sử một lượt CI có 1.000 test case và kết quả attempt đầu tiên như sau:

| Kết quả lần đầu | Số test |
| --- | ---: |
| PASS | 950 |
| FAIL | 40 |
| ERROR | 10 |
| **Tổng** | **1.000** |

Chính sách cho phép retry 40 test bị `FAIL`. Sau retry, 26 test đạt `PASS` và 14 test vẫn `FAIL`. Mười test `ERROR` không được retry trong lượt này.

Từ dữ liệu trên:

- Tỷ lệ assertion fail lần đầu = `40 / (950 + 40) × 100%` = **4,04%**.
- Tỷ lệ execution error lần đầu = `10 / 1.000 × 100%` = **1,00%**.
- Tỷ lệ không đạt lần đầu = `(40 + 10) / 1.000 × 100%` = **5,00%**.
- Tỷ lệ pass sau retry = `26 / 40 × 100%` = **65,00%**.
- Tỷ lệ pass cuối cùng của suite = `(950 + 26) / 1.000 × 100%` = **97,60%**.

Hai mươi sáu test được khôi phục giúp trạng thái cuối của suite tăng lên 97,60%, nhưng lần chạy đầu vẫn có 5,00% test không đạt. Báo cáo chỉ hiển thị trạng thái cuối sẽ bỏ qua tín hiệu này. Cần giữ cả hai góc nhìn: chất lượng kết quả đầu tiên và khả năng phục hồi sau retry.

Flaky test prevalence được tính trên một tập quan sát khác. Ví dụ, trong 200 test case có ít nhất 5 lần chạy tương đương trong cửa sổ 7 ngày, nhóm xác nhận 8 test có kết quả lúc PASS, lúc FAIL mà không có thay đổi liên quan. Flaky test prevalence là `8 / 200 × 100%` = **4,00%**. Không lấy 26 test pass sau retry trong ví dụ trên làm tử số flaky rate: đó là số test được retry và khôi phục, chưa phải số test được xác nhận flaky.

## 5. Diễn giải chỉ số để tìm nguyên nhân

Không có một chỉ số đơn lẻ nào giải thích đầy đủ tình trạng test suite. Hãy đọc xu hướng và phân nhóm theo nguyên nhân:

| Dấu hiệu | Khả năng cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| Assertion fail tăng, flaky prevalence thấp | Regression của sản phẩm, test expectation lỗi hoặc dữ liệu kiểm thử thay đổi | So sánh commit, kiểm tra assertion, yêu cầu nghiệp vụ và test data; tạo defect khi xác nhận lỗi sản phẩm. |
| Flaky prevalence tăng, pass sau retry cao | Race condition, phụ thuộc thời gian, thứ tự test, trạng thái dùng chung hoặc tài nguyên thiếu ổn định | So sánh log và trace giữa các attempt; kiểm tra đồng bộ, isolation, seed, dữ liệu và phụ thuộc bên ngoài. |
| Execution error tăng | Runner, mạng, môi trường, cấu hình hoặc dịch vụ phụ thuộc gặp sự cố | Đối chiếu runner, thời điểm triển khai môi trường, health check, quota và log hạ tầng. |
| Tỷ lệ pass cuối cao nhưng không đạt lần đầu cũng cao | Retry đang che khuất tín hiệu bất ổn | Xem lại retry coverage, danh sách test được retry và xu hướng flaky; không dùng màu xanh cuối pipeline làm bằng chứng duy nhất. |
| Retry pass thấp, cùng test tiếp tục FAIL | Lỗi có khả năng tái hiện hoặc retry không giải quyết nguyên nhân | Tập trung vào lần lỗi đầu, tái hiện trên cùng commit và dữ liệu, rồi xử lý sản phẩm hoặc test. |

Phân tích theo lát cắt thường hữu ích hơn một con số tổng. Nên xem theo test suite, test case, nhóm chức năng, nhánh, commit, hệ điều hành, trình duyệt, runner, môi trường, loại lỗi và chủ sở hữu. Nếu lỗi chỉ xuất hiện trên một runner hoặc một nền tảng, số liệu tổng có thể làm loãng tín hiệu.

Khi số lần chạy ít, hãy hiển thị cả số lượng và tỷ lệ. Chẳng hạn, 1 test flaky trong 10 test là 10%, còn 100 test flaky trong 1.000 test cũng là 10%; quy mô và mức độ ảnh hưởng khác nhau. Có thể dùng cửa sổ thời gian trượt để quan sát xu hướng, nhưng phải giữ khả năng truy ngược đến từng lượt chạy. Khi số lượng test thay đổi đáng kể, hãy ghi nhận thay đổi mẫu số trước khi kết luận tỷ lệ đã cải thiện hay suy giảm.

Không áp dụng một ngưỡng flaky rate hoặc failure rate giống nhau cho mọi dự án. Hãy thiết lập baseline từ dữ liệu lịch sử, xác định mức chấp nhận theo mức độ quan trọng của suite và rủi ro phát hành, sau đó quy định ngưỡng cảnh báo, người chịu trách nhiệm và thời hạn xử lý. Với test bảo vệ luồng thanh toán, phân quyền hoặc dữ liệu quan trọng, một lỗi không ổn định có thể cần ưu tiên cao dù tỷ lệ tổng thấp.

## 6. Retry trong quy trình CI/CD

Retry là cơ chế hỗ trợ chẩn đoán và giảm tác động của gián đoạn tạm thời. Nếu retry không có giới hạn hoặc không lưu kết quả từng attempt, nó làm tăng thời gian pipeline và khiến đội ngũ mất dấu lỗi ban đầu.

Một chính sách retry có thể vận hành tốt cần có các nguyên tắc sau:

1. **Phân loại trước khi retry.** Chỉ retry các trường hợp được chính sách cho phép, chẳng hạn lỗi hạ tầng tạm thời hoặc test đã được đánh dấu cần theo dõi tính ổn định. Lỗi assertion quan trọng và có khả năng tái hiện cần được điều tra ngay; không mặc định chạy lại mọi test.
2. **Giới hạn số lần.** Đặt số lần retry tối đa và thời gian chờ rõ ràng. Không để retry vô hạn hoặc tạo vòng lặp khiến pipeline kéo dài không kiểm soát.
3. **Giữ nguyên bằng chứng.** Lưu kết quả, log, trace, screenshot, seed, cấu hình và runner của từng attempt. Kết quả retry không được ghi đè attempt đầu.
4. **Giữ điều kiện có thể so sánh.** Ghi lại commit, phiên bản test, cấu hình, dữ liệu và môi trường. Nếu retry đổi runner hoặc khởi tạo lại dịch vụ, phải ghi nhận thay đổi đó để tránh diễn giải sai nguyên nhân.
5. **Đưa test không ổn định vào quy trình xử lý có chủ sở hữu.** Có thể tạm quarantine một test nếu nó gây nhiễu nghiêm trọng, nhưng cần ghi lý do, người phụ trách, thời hạn xem xét và điều kiện đưa test trở lại. Không xóa test quan trọng chỉ để pipeline xanh.
6. **Quy định trạng thái pipeline minh bạch.** Báo riêng `passed on first attempt`, `passed after retry`, `failed` và `execution error`. Quy tắc chặn phát hành phải xét mức độ quan trọng và chính sách chất lượng của dự án; retry pass không tự động biến một lần chạy ban đầu không đạt thành một lần chạy sạch.

Ví dụ, pipeline có thể cho phép retry một lần với lỗi mạng tạm thời, đồng thời gắn nhãn `passed after retry` khi lần sau thành công. Với assertion fail trong luồng nghiệp vụ quan trọng, pipeline giữ trạng thái cần điều tra hoặc chặn phát hành theo quy tắc của nhóm. Dù áp dụng chính sách nào, báo cáo phải cho biết test nào đã retry và tại sao.

## 7. Quy trình xử lý test flaky và defect

Khi phát hiện test có kết quả không ổn định, hãy xử lý theo một quy trình có thể truy vết:

1. **Xác nhận tín hiệu.** Kiểm tra test case, số lần quan sát, commit, môi trường và trạng thái từng attempt. Loại trừ trường hợp mã hoặc dữ liệu đã thay đổi giữa hai lần chạy.
2. **Thu thập bằng chứng.** Lưu log, stack trace, screenshot, video hoặc trace, request/response liên quan, seed ngẫu nhiên, thời gian, runner và cấu hình.
3. **Tái hiện có kiểm soát.** Chạy lại cùng commit, cùng cấu hình và dữ liệu. Nếu có thể, lặp lại trong môi trường sạch và thay đổi từng yếu tố một để xác định yếu tố gây nhiễu.
4. **Phân loại nguyên nhân.** Xác định đó là defect sản phẩm, defect của test, vấn đề dữ liệu, môi trường hay hạ tầng. Một timeout có thể là lỗi sản phẩm hoặc lỗi runner; cần bằng chứng trước khi phân loại.
5. **Tạo và liên kết defect.** Ghi điều kiện tái hiện, kết quả mong đợi/thực tế, phạm vi ảnh hưởng, bằng chứng, mức độ nghiêm trọng và test liên quan. Liên kết defect với run ID và commit để có thể truy vết.
6. **Sửa và xác minh.** Sửa nguyên nhân gốc, chạy test mục tiêu, chạy hồi quy liên quan và quan sát nhiều lần trong điều kiện tương đương. Không chỉ xác nhận bằng một lần PASS.
7. **Đóng theo bằng chứng.** Cập nhật trạng thái defect, bỏ quarantine khi đủ điều kiện, theo dõi flaky prevalence và retry rate sau sửa để xác nhận cải thiện bền vững.

Các nguyên nhân phổ biến gồm sleep cố định thay cho chờ điều kiện, race condition, dữ liệu dùng chung, thứ tự test phụ thuộc nhau, cleanup không đầy đủ, phụ thuộc dịch vụ bên ngoài, giới hạn tài nguyên, đồng hồ hệ thống và seed ngẫu nhiên không được lưu. Cách sửa nên nhắm vào nguyên nhân: chờ theo điều kiện, cô lập dữ liệu, làm sạch trạng thái, giả lập phụ thuộc khi phù hợp và ghi lại seed để tái hiện.

## 8. Đưa chỉ số vào dashboard và nhịp vận hành

Dashboard nên giúp người trực hoặc người phụ trách trả lời nhanh: điều gì thay đổi, bắt đầu từ khi nào, ảnh hưởng đến test nào và ai đang xử lý. Một bảng theo dõi hữu ích thường có:

- Tỷ lệ assertion fail, execution error và không đạt lần đầu theo lượt pipeline.
- Flaky test prevalence theo cửa sổ thời gian, kèm số test đủ điều kiện quan sát.
- Tỷ lệ pass sau retry, retry coverage và số attempt phát sinh.
- Tỷ lệ pass cuối cùng của suite cùng số test PASS, FAIL, ERROR, SKIP và CANCELLED.
- Danh sách test flaky hoặc thất bại nhiều lần, liên kết log và defect, chủ sở hữu và tuổi của vấn đề.
- Bộ lọc theo commit, nhánh, suite, nền tảng, runner và môi trường.

Trong mỗi lần review vận hành, hãy so sánh với baseline, kiểm tra thay đổi đột biến, xác định test hoặc nhóm môi trường đóng góp nhiều nhất, rồi giao người xử lý và thời hạn. Khi thay đổi retry policy, runner, cấu trúc suite hoặc cách tính mẫu số, hãy ghi lại thời điểm thay đổi để người đọc hiểu được điểm gãy trên biểu đồ.

Không tối ưu chỉ số bằng cách loại bỏ test khó, tăng retry vô hạn hoặc đổi cách tính giữa kỳ. Mục tiêu là tăng độ tin cậy của tín hiệu kiểm thử và giảm thời gian tìm nguyên nhân, trong khi vẫn giữ được khả năng phát hiện regression. Một pipeline nhanh và xanh nhưng che khuất lỗi không đáp ứng mục tiêu đó.

## 9. Ví dụ truy vấn tổng hợp theo test case

Đoạn SQL minh họa dưới đây giả định bảng `test_attempts` có một dòng cho mỗi attempt và các trường `run_id`, `test_case_id`, `attempt_no`, `outcome`. Cần điều chỉnh tên bảng, cú pháp và quy tắc lọc theo hệ thống thực tế. Truy vấn giữ riêng kết quả đầu tiên và kết quả cuối cùng của mỗi test trong một lượt chạy:

```sql
WITH ranked_attempts AS (
    SELECT
        run_id,
        test_case_id,
        attempt_no,
        outcome,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, test_case_id
            ORDER BY attempt_no ASC
        ) AS first_rank,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, test_case_id
            ORDER BY attempt_no DESC
        ) AS last_rank
    FROM test_attempts
    WHERE run_id = :run_id
),
per_test AS (
    SELECT
        test_case_id,
        MAX(CASE WHEN first_rank = 1 THEN outcome END) AS first_outcome,
        MAX(CASE WHEN last_rank = 1 THEN outcome END) AS final_outcome,
        MAX(attempt_no) AS attempt_count
    FROM ranked_attempts
    GROUP BY test_case_id
)
SELECT
    COUNT(*) AS tests_with_result,
    SUM(CASE WHEN first_outcome = 'FAIL' THEN 1 ELSE 0 END)
        AS first_attempt_failures,
    SUM(CASE WHEN first_outcome = 'ERROR' THEN 1 ELSE 0 END)
        AS first_attempt_errors,
    SUM(CASE
        WHEN first_outcome IN ('FAIL', 'ERROR') AND attempt_count > 1
        THEN 1 ELSE 0
    END) AS retried_non_pass_tests,
    SUM(CASE
        WHEN first_outcome IN ('FAIL', 'ERROR')
         AND attempt_count > 1
         AND final_outcome = 'PASS'
        THEN 1 ELSE 0
    END) AS passed_after_retry,
    SUM(CASE WHEN final_outcome = 'PASS' THEN 1 ELSE 0 END)
        AS final_passes
FROM per_test
WHERE first_outcome IN ('PASS', 'FAIL', 'ERROR');
```

Kết quả tổng hợp cung cấp các số đếm nền để tính tỷ lệ theo công thức ở trên. Trước khi dùng cho báo cáo chính thức, cần kiểm tra dữ liệu có nhiều attempt trùng số thứ tự hay không, cách xử lý test bị hủy, và liệu `ERROR` có được phép retry theo chính sách hay không. Flaky test prevalence cần thêm lịch sử nhiều lượt chạy và quy tắc xác nhận flaky; không thể suy ra đầy đủ từ một `run_id` duy nhất.

## 10. Checklist vận hành

- [ ] Đã thống nhất định nghĩa PASS, FAIL, ERROR, SKIP và CANCELLED.
- [ ] Mỗi attempt có định danh và được lưu độc lập; attempt đầu không bị ghi đè.
- [ ] Dashboard hiển thị riêng kết quả lần đầu, kết quả sau retry và kết quả cuối cùng.
- [ ] Tử số, mẫu số, cửa sổ thời gian và phạm vi suite được công bố rõ.
- [ ] Flaky test chỉ được xác nhận khi có đủ lần quan sát trong điều kiện tương đương.
- [ ] Retry có điều kiện áp dụng, giới hạn số lần, lý do và người chịu trách nhiệm.
- [ ] Log, trace, seed, cấu hình, runner và liên kết defect có thể truy xuất.
- [ ] Test bị quarantine có chủ sở hữu, thời hạn xem xét và tiêu chí đưa trở lại.
- [ ] Xu hướng được phân tích theo suite, commit, môi trường và nền tảng; thay đổi chính sách được ghi nhận.

Khi các chỉ số được định nghĩa nhất quán và gắn với bằng chứng của từng attempt, đội ngũ có thể phân biệt regression với sự bất ổn của test hoặc môi trường, đánh giá tác động thực của retry và ưu tiên bảo trì đúng chỗ. Điều cần theo dõi không chỉ là pipeline cuối cùng có PASS hay không, mà còn là mức độ đáng tin cậy và khả năng tái lập của toàn bộ quá trình kiểm thử.
