# Flaky test: kết quả thay đổi khi các điều kiện liên quan chưa được kiểm soát

## Mục tiêu học tập

Một test được chạy nhiều lần trên cùng phiên bản sản phẩm và cùng mục tiêu nhưng có lúc PASS, có lúc FAIL, dù nhóm chưa xác định được thay đổi nào giải thích kết quả. Đây là dấu hiệu của flaky test. Hiện tượng này làm giảm niềm tin vào bộ kiểm thử, khiến nhóm khó biết một lần FAIL có phải defect mới hay chỉ là nhiễu từ dữ liệu, môi trường, thời gian hoặc chính test.

Flaky test không đơn thuần là một test “khó chạy”. Nó là một vấn đề về tính xác định và độ tin cậy của bằng chứng. Có trường hợp lỗi nằm trong testware hoặc môi trường; cũng có trường hợp sự không ổn định phản ánh defect thật của sản phẩm, chẳng hạn race condition hoặc xử lý bất đồng bộ sai. Vì vậy, cần điều tra nguyên nhân thay vì tự động bỏ qua kết quả.

Sau bài học, người học có thể:

- Giải thích flaky test và phân biệt nó với defect tái hiện ổn định, lỗi môi trường và test bị thiết kế sai.
- Nhận diện nguồn gây kết quả không ổn định như timing, concurrency, dữ liệu dùng chung, thứ tự chạy, randomness và phụ thuộc ngoài.
- Thu thập bằng chứng đủ để so sánh các lần chạy.
- Tái hiện có kiểm soát bằng cách cố định dữ liệu, đồng hồ, seed và môi trường.
- Dùng điều kiện chờ, đồng bộ và cô lập thay cho sleep tùy tiện.
- Đánh giá retry, quarantine và việc đưa test trở lại suite chính.
- Đo lường flaky rate và ưu tiên xử lý theo tác động.
- Giữ nguyên ý nghĩa của kết quả đầu tiên, không để retry che giấu failure.

## 1. Flaky test là gì?

**Flaky test** là test có kết quả không ổn định giữa các lần chạy khi các yếu tố được cho là tương đương và không có thay đổi có chủ đích giải thích sự khác biệt. Cùng test, cùng build, cùng dữ liệu logic và cùng điều kiện dự kiến nhưng kết quả có thể thay đổi.

Ví dụ:

- Một test đăng nhập PASS trong 8 lần chạy nhưng FAIL ở lần thứ 9 vì request đôi khi hết thời gian chờ.
- Một test kiểm tra email đôi khi FAIL vì message đến sau thời điểm assertion.
- Một test kiểm tra tồn kho PASS khi chạy riêng nhưng FAIL khi chạy song song với test khác dùng chung sản phẩm.
- Một test giao diện đôi khi bấm nhầm phần tử vì trang chưa hoàn tất render.

Không phải mọi lỗi xuất hiện một lần rồi biến mất đều là flaky test. Một defect có thể chỉ xuất hiện khi điều kiện cụ thể xảy ra, và lần chạy lại không tái hiện vì điều kiện đó đã thay đổi. Nếu chưa xác định điều kiện tương đương, chưa nên kết luận đó là flaky test.

### 1.1. Tính xác định của test

Một test có tính xác định khi cùng đầu vào và các điều kiện liên quan được kiểm soát sẽ dẫn đến cùng kết quả quan sát được. Điều này không có nghĩa mọi lần chạy phải có cùng thời gian thực thi hoặc cùng ID ngẫu nhiên. Nó có nghĩa các khác biệt không liên quan không làm thay đổi kết luận của test.

Ví dụ, test kiểm tra phép cộng không nên phụ thuộc múi giờ máy chạy. Test kiểm tra hết hạn token cần kiểm soát clock. Test kiểm tra xử lý message cần xác định điều kiện message được xem là đã xử lý.

### 1.2. Flaky test ảnh hưởng đến chất lượng bằng chứng

Khi test không ổn định:

- Một lần FAIL có thể tạo cảnh báo sai và làm chậm điều tra.
- Một lần PASS sau retry có thể che giấu defect.
- Nhóm có thể bỏ qua cảnh báo vì đã quen với nhiễu.
- Pipeline mất thời gian chạy lại nhiều lần.
- Người phát triển khó tin vào kết quả regression.
- Báo cáo bao phủ có thể đánh giá quá cao mức độ xác minh thực tế.

Một suite có nhiều test nhưng thiếu ổn định có thể cung cấp bằng chứng kém hơn một suite nhỏ hơn nhưng có kết quả đáng tin và truy vết được.

## 2. Phân biệt flaky test với các loại lỗi khác

Trước khi sửa, cần phân loại đúng vấn đề. Kết quả không ổn định có thể bắt nguồn từ test, sản phẩm, môi trường hoặc sự kết hợp của chúng.

| Loại | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Defect tái hiện ổn định | Cùng điều kiện thường xuyên tạo cùng sai lệch | Kiểm tra logic sản phẩm, yêu cầu và dữ liệu |
| Flaky test do testware | Assertion, selector, setup hoặc chờ đợi không đúng | Kiểm tra script, oracle, fixture và đồng bộ |
| Flaky test do môi trường | Tài nguyên, service hoặc cấu hình thay đổi | So sánh build, tải, dependency và cấu hình |
| Defect không xác định thời điểm | Race condition hoặc trạng thái cạnh tranh | Điều tra concurrency và thứ tự sự kiện |
| Dữ liệu không ổn định | Fixture dùng chung, dữ liệu cũ hoặc quota bị tiêu thụ | Kiểm tra seed, reset và namespace |
| Phụ thuộc ngoài | API đối tác, sandbox hoặc mạng phản hồi không ổn định | Kiểm tra contract, timeout và trạng thái dịch vụ |

### 2.1. Flaky không có nghĩa là lỗi giả

Một test có thể chỉ FAIL khi hai request đến gần như đồng thời. Đây có thể là defect thật trong cơ chế khóa hoặc transaction. Nếu test được chạy lại khi không còn cạnh tranh, nó PASS. Việc kết quả thay đổi không làm failure ban đầu mất giá trị.

Do đó, cần hỏi:

- Điều kiện nào khác nhau giữa lần PASS và FAIL?
- Test có kiểm soát điều kiện đó không?
- Hành vi sản phẩm có vi phạm yêu cầu khi điều kiện đó xảy ra không?
- Có bằng chứng về trạng thái sai hoặc side effect không?

### 2.2. Phân biệt với test có expected result sai

Nếu expected result không đúng hoặc không rõ, test có thể FAIL nhất quán dù sản phẩm hoạt động đúng. Đây là lỗi oracle hoặc test design, không nhất thiết là flaky. Khi expected result thay đổi tùy người thực hiện, cần chuẩn hóa quy tắc trước khi đánh giá độ ổn định.

## 3. Các nguồn phổ biến gây flaky test

### 3.1. Timing và xử lý bất đồng bộ

Một test gửi request rồi chờ một khoảng cố định trước khi kiểm tra trạng thái. Nếu hệ thống xử lý nhanh thì PASS; nếu tải cao hoặc queue chậm thì FAIL.

Nguyên nhân thường gặp:

- Sleep cố định không phản ánh điều kiện hoàn tất.
- UI chưa render xong.
- Job nền chưa xử lý message.
- Cache hoặc read replica chưa cập nhật.
- Callback đến sau assertion.
- Timeout quá ngắn hoặc không phù hợp với môi trường.

Giải pháp là chờ điều kiện có ý nghĩa, có timeout hữu hạn và thu thập trạng thái khi hết thời gian.

### 3.2. Race condition và concurrency

Hai test hoặc hai request có thể cùng đọc rồi cập nhật một tài nguyên. Kết quả phụ thuộc thứ tự scheduler hoặc thời điểm commit.

Ví dụ:

- Hai test cùng tiêu thụ lượt cuối của mã giảm giá.
- Hai request cùng đặt sản phẩm khi tồn kho chỉ còn một.
- Một test xóa tài khoản trong khi test khác đang đăng nhập.
- Hai worker ghi vào cùng một tệp hoặc cùng một bản ghi.

Nếu concurrency là mục tiêu kiểm thử, phải điều khiển và quan sát nó có chủ đích. Nếu không phải mục tiêu, cô lập tài nguyên hoặc chạy tuần tự nơi không thể cô lập.

### 3.3. Dữ liệu dùng chung hoặc không được reset

Test có thể phụ thuộc dữ liệu do lần chạy trước tạo:

- Tài khoản đã bị khóa.
- Quota đã hết.
- Đơn hàng đã được tạo.
- Mã giảm giá đã bị sử dụng.
- Queue còn message cũ.
- Database có bản ghi trùng.

Khi setup không đưa dữ liệu về trạng thái đã biết, test trở nên phụ thuộc thứ tự và lịch sử môi trường.

### 3.4. Thứ tự chạy và phụ thuộc ẩn

Một test PASS khi chạy sau test A nhưng FAIL khi chạy độc lập, hoặc ngược lại. Điều này thường cho thấy test đang dùng chung trạng thái, biến toàn cục, cache, cấu hình hoặc fixture.

Một test phải tự chuẩn bị tiền điều kiện. Không dựa vào test trước để tạo dữ liệu hoặc cấu hình cần thiết.

### 3.5. Randomness và dữ liệu sinh ngẫu nhiên

Test dùng dữ liệu ngẫu nhiên có thể tạo ra trường hợp đặc biệt hiếm. Nếu không lưu random seed và input cụ thể, failure khó tái hiện.

Ngay cả khi lưu seed, thay đổi generator, thứ tự gọi hoặc phiên bản thư viện có thể làm dãy giá trị khác. Cần lưu cả input đã gây lỗi, generator/version và seed nếu có.

### 3.6. Thời gian, múi giờ và lịch

Các test về hết hạn, lịch, thanh toán định kỳ hoặc báo cáo có thể phụ thuộc:

- Đồng hồ hệ thống.
- Múi giờ máy chạy.
- Giờ mùa hè ở môi trường có áp dụng.
- Ranh giới ngày, tháng, năm.
- Timestamp theo giây hay mili giây.
- Ngày lễ hoặc lịch làm việc.

Test nên dùng clock giả lập hoặc thời điểm cố định khi phù hợp, đồng thời ghi timezone và đơn vị thời gian.

### 3.7. Mạng và dịch vụ phụ thuộc

Mạng có độ trễ và lỗi tạm thời. Dịch vụ ngoài có thể giới hạn tốc độ, bảo trì hoặc trả response thay đổi. Sandbox có thể không ổn định như môi trường test nội bộ.

Không nên giả định mọi lỗi kết nối đều là defect sản phẩm. Nhưng cũng không nên bỏ qua lỗi retry, timeout hoặc xử lý trạng thái không xác định nếu đó là trách nhiệm của sản phẩm.

### 3.8. Tài nguyên và tải môi trường

Test có thể không ổn định khi:

- CPU hoặc bộ nhớ bị tranh chấp.
- Disk hoặc connection pool cạn.
- Container khởi động chậm.
- Port bị chiếm.
- Dung lượng đĩa không đủ.
- CI runner có cấu hình khác máy phát triển.

Ghi nhận tài nguyên và thời gian ở lần chạy để phân biệt vấn đề môi trường với lỗi logic.

### 3.9. UI, selector và hoạt ảnh

UI test có thể phụ thuộc:

- Selector không duy nhất hoặc dựa vào vị trí.
- Phần tử bị che hoặc chưa tương tác được.
- Animation chưa hoàn tất.
- Nội dung tải lười.
- Viewport, font hoặc độ phân giải khác nhau.
- Focus hoặc hover thay đổi.

Ưu tiên locator theo vai trò, nhãn hoặc định danh ổn định; chờ điều kiện tương tác thay vì sleep.

## 4. Chẩn đoán bằng cách so sánh các lần chạy

Một lần chạy FAIL và một lần PASS là điểm bắt đầu điều tra, không phải kết luận. Cần thu thập metadata để tìm khác biệt.

### 4.1. Lưu metadata của mỗi lần chạy

Nên ghi:

- Execution ID, test ID và test suite.
- Build, commit và phiên bản test code.
- Environment profile và cấu hình quan trọng.
- Dataset/fixture version và ID tài nguyên.
- Random seed và input cụ thể nếu có.
- Thời điểm, timezone và clock mode.
- Worker, thứ tự chạy và mức concurrency.
- Retry count và kết quả từng attempt.
- Log, trace, screenshot và request/response.

Không lưu secret hoặc dữ liệu cá nhân thật trong artifact. Dùng tham chiếu an toàn và che thông tin nhạy cảm.

### 4.2. So sánh lần PASS và FAIL

Lập bảng khác biệt:

| Yếu tố | Lần PASS | Lần FAIL | Câu hỏi |
| --- | --- | --- | --- |
| Build | 4.8.2 | 4.8.2 | Có cùng artifact không? |
| Dataset | orders-v3 | orders-v3 | Có cùng trạng thái ban đầu không? |
| Worker | 1 | 4 | Có race hoặc tài nguyên dùng chung không? |
| Thời điểm | 10:00 UTC | 10:03 UTC | Có gần ranh giới hết hạn không? |
| Dependency | Sandbox ổn định | Timeout | Có lỗi bên ngoài hay xử lý retry sai? |
| Test order | Chạy độc lập | Chạy sau suite | Có phụ thuộc trạng thái trước không? |

Không chỉ so sánh nhãn môi trường. Cần kiểm tra cấu hình và trạng thái thực tế ở thời điểm chạy.

### 4.3. Chạy lặp có kiểm soát

Có thể chạy lại test để ước lượng mức độ không ổn định, nhưng cần giữ nguyên các điều kiện có liên quan và ghi kết quả từng lần.

Ví dụ:

- Chạy độc lập với fixture mới.
- Chạy trong suite.
- Chạy song song với worker khác.
- Chạy trên cùng build và cùng profile.
- Chạy với random seed cố định.

Thay đổi một yếu tố tại một thời điểm giúp xác định yếu tố liên quan. Nếu cùng lúc đổi build, dữ liệu, runner và cấu hình, kết quả khó diễn giải.

### 4.4. Tái hiện điều kiện gây lỗi

Khi đã có giả thuyết, tạo điều kiện gần nhất với lần FAIL:

1. Dùng đúng build và test version.
2. Khôi phục fixture và trạng thái ban đầu.
3. Cố định clock hoặc random seed khi liên quan.
4. Tái tạo concurrency hoặc thứ tự sự kiện.
5. Thu log và trace đầy đủ.
6. Chạy lại và xác minh failure còn xuất hiện.

Nếu failure biến mất, ghi lại khác biệt. Không tự động đóng defect hoặc xóa artifact gốc.

## 5. Làm cho test ổn định bằng cách kiểm soát thời gian

### 5.1. Chờ điều kiện thay vì sleep tùy tiện

Thay vì chờ cố định 5 giây rồi đọc trạng thái, hãy chờ đến khi điều kiện cần thiết đúng hoặc timeout:

~~~python
deadline = monotonic_now() + 10
while monotonic_now() < deadline:
    state = read_order_state(order_id)
    if state == "PAID":
        break
    wait_briefly()
else:
    raise TimeoutError("Order did not reach PAID")
~~~

Đây là pseudocode minh họa. Trong dự án, dùng helper chờ có polling interval và timeout rõ ràng. Khi hết timeout, ghi trạng thái cuối, request ID và log liên quan.

### 5.2. Chọn timeout có căn cứ

Timeout cần dựa trên SLA, đặc tính môi trường và mục tiêu test. Timeout quá ngắn tạo false failure; timeout quá dài làm pipeline chậm và che giấu sự cố.

Có thể phân biệt:

- Timeout của request.
- Timeout chờ trạng thái bất đồng bộ.
- Deadline toàn test.
- Timeout khởi động môi trường.

Mỗi timeout cần thông báo lỗi có ý nghĩa để biết điều gì đã không hoàn tất.

### 5.3. Clock giả lập

Với test phụ thuộc thời gian, dùng clock có thể điều khiển để:

- Đặt thời điểm hiện tại.
- Tiến đồng hồ theo bước.
- Kiểm tra trước, đúng và sau deadline.
- Tái tạo ngày cuối tháng hoặc năm nhuận.

Không thay đổi đồng hồ hệ thống dùng chung của runner nếu có thể ảnh hưởng test khác. Ưu tiên clock injection ở thành phần đang kiểm tra.

### 5.4. Tránh phụ thuộc animation và rendering

Với UI test:

- Chờ phần tử hiển thị và có thể tương tác.
- Chờ response hoặc trạng thái tải hoàn tất.
- Dùng locator ổn định theo ngữ nghĩa.
- Tắt animation trong môi trường test nếu phù hợp và không làm mất mục tiêu kiểm thử.
- Ghi viewport và trình duyệt.

## 6. Kiểm soát dữ liệu và trạng thái

### 6.1. Fixture độc lập theo test

Mỗi test nên tạo dữ liệu riêng hoặc dùng fixture bất biến. Với dữ liệu mutable như số dư, quota, tồn kho và trạng thái đơn, ưu tiên namespace theo execution.

### 6.2. Setup và cleanup an toàn

Setup phải tạo trạng thái đã biết và xác minh sau khi tạo. Cleanup chỉ xóa tài nguyên do test sở hữu, chạy được nhiều lần và không che lỗi chính.

Nếu test bị kill đột ngột, có thể dùng TTL, lease hoặc job cleanup cho tài nguyên mồ côi. Không xóa dữ liệu dùng chung bằng truy vấn rộng.

### 6.3. Kiểm tra phụ thuộc thứ tự

Chạy test:

- Riêng lẻ.
- Theo thứ tự ngược.
- Theo thứ tự ngẫu nhiên.
- Trong suite đầy đủ.
- Song song nếu suite hỗ trợ.

Nếu chỉ một thứ tự gây lỗi, tìm trạng thái hoặc tài nguyên được test trước để lại.

### 6.4. Reset cache và queue

Cache hoặc queue tồn dư có thể làm test đọc dữ liệu cũ hoặc xử lý message của lần chạy khác. Dùng key, topic hoặc correlation ID riêng; xóa hoặc reset theo namespace; xác minh trạng thái trước khi bắt đầu.

## 7. Kiểm soát randomness và concurrency

### 7.1. Lưu random seed và input

Với property-based testing hoặc fuzzing, lưu:

- Random seed.
- Generator và phiên bản.
- Cấu hình số lần sinh và giới hạn dữ liệu.
- Input cụ thể đã gây lỗi.
- Phiên bản test code.

Input cụ thể quan trọng vì thay đổi thứ tự gọi generator có thể làm chuỗi ngẫu nhiên khác dù seed giữ nguyên.

### 7.2. Giảm thiểu input

Nếu một input lớn gây failure, giảm dần phần tử, độ dài hoặc cấu trúc nhưng sau mỗi thay đổi phải chạy lại. Giữ bản gốc và bản rút gọn. Không đánh dấu minimized nếu failure đã biến mất.

### 7.3. Điều khiển concurrency

Với lỗi race:

- Dùng barrier hoặc latch để điều khiển thời điểm.
- Ghi số worker và thứ tự sự kiện.
- Cấp tài nguyên riêng trừ khi đang kiểm tra cạnh tranh.
- Đọc trạng thái trước và sau thao tác.
- Lặp lại với lịch chạy có kiểm soát.

Sleep không bảo đảm hai worker thực sự chạy đồng thời. Cần điểm đồng bộ có thể quan sát.

### 7.4. Phân biệt flaky do concurrency và defect concurrency

Nếu hai request cùng đặt sản phẩm cuối nhưng hệ thống tạo hai đơn vượt tồn kho, đó có thể là defect. Nếu hai test chỉ tình cờ dùng chung một fixture và xóa dữ liệu của nhau, đó là lỗi cô lập testware. Cần xác minh ranh giới sở hữu dữ liệu và kết quả nghiệp vụ trước khi phân loại.

## 8. Phụ thuộc ngoài và môi trường

### 8.1. Stub, fake và sandbox

Với phụ thuộc ngoài, có thể dùng stub hoặc fake để kiểm soát phản hồi trong unit/component test. Integration test cần kiểm tra hợp đồng với dịch vụ thật hoặc sandbox phù hợp.

Nếu dùng sandbox, ghi rõ giới hạn về tải, quota, trạng thái và độ ổn định. Không để test phụ thuộc dữ liệu sandbox dùng chung nếu nhà cung cấp có thể thay đổi nó.

### 8.2. Retry ở tầng ứng dụng

Retry là một hành vi sản phẩm cần kiểm tra. Không nên chỉ tăng retry của test runner để làm pipeline xanh.

Nếu sản phẩm retry request:

- Xác minh loại lỗi nào được retry.
- Kiểm tra số lần và khoảng cách retry.
- Kiểm tra idempotency.
- Xác minh không tạo side effect trùng.
- Ghi nhận trạng thái khi timeout xảy ra sau commit.

### 8.3. Cấu hình và tài nguyên runner

Ghi cấu hình quan trọng: CPU/memory limit, số worker, phiên bản runtime, browser, locale, timezone, endpoint và feature flag. Nếu lỗi chỉ xuất hiện trên runner có tải cao, cần kiểm tra tài nguyên trước khi tăng timeout một cách tùy tiện.

## 9. Đánh giá retry và quarantine

Retry và quarantine có thể giúp duy trì pipeline trong khi điều tra, nhưng không được làm mất thông tin về độ ổn định.

### 9.1. Retry không biến failure thành PASS

Nếu attempt đầu FAIL và attempt thứ hai PASS, kết quả cần ghi nhận:

- Attempt 1: FAIL.
- Attempt 2: PASS.
- Tổng kết: flaky/retried, cần điều tra.

Không chỉ hiển thị trạng thái cuối PASS mà xóa dấu vết attempt đầu. Nếu không, defect hoặc vấn đề testware có thể bị che.

### 9.2. Khi nào dùng retry?

Retry có thể hữu ích để:

- Thu thập thêm bằng chứng về failure không ổn định.
- Xác định tỷ lệ tái hiện.
- Tạm thời giảm gián đoạn pipeline trong khi issue đã được theo dõi.

Retry không nên là giải pháp lâu dài cho test không ổn định. Số lần retry phải giới hạn và kết quả từng lần phải được lưu.

### 9.3. Quarantine test

Quarantine là tách test không ổn định khỏi gate chính trong thời gian điều tra. Khi quarantine:

- Ghi test ID và lý do.
- Gắn owner.
- Tạo issue theo dõi.
- Ghi phạm vi kiểm thử bị giảm.
- Đặt thời hạn review.
- Chạy ở job riêng nếu vẫn cần thu bằng chứng.

Không xóa test hoặc bỏ qua âm thầm. Quarantine có nghĩa là suite chính hiện không dùng test đó làm gate, và rủi ro bao phủ cần được báo cáo.

### 9.4. Điều kiện đưa test trở lại

Trước khi bỏ quarantine:

- Nguyên nhân đã được xác định hoặc rủi ro đã được kiểm soát.
- Test có setup, dữ liệu và oracle rõ.
- Đã chạy lặp trên môi trường mục tiêu.
- Đã chạy độc lập và trong suite.
- Đã thử song song nếu có liên quan.
- Artifact và trạng thái từng attempt có thể truy vết.

Không yêu cầu một số lần PASS cố định như bằng chứng tuyệt đối. Cần chọn số lần và điều kiện chạy phù hợp với rủi ro.

## 10. Đo lường flaky rate và ưu tiên xử lý

Đo lường giúp biết mức độ ảnh hưởng và xác định test nào cần xử lý trước.

### 10.1. Flaky rate

Một cách đo đơn giản là:

\[
\text{Flaky rate} =
\frac{\text{số lần execution có kết quả thay đổi giữa các attempt}}
{\text{tổng số execution được đánh giá}}
\times 100\%
\]

Định nghĩa mẫu số cần nhất quán. Có thể đo theo test, theo execution hoặc theo pipeline. Ghi rõ khoảng thời gian, số lần chạy và cách xử lý retry.

### 10.2. Các chỉ số bổ sung

- Tỷ lệ FAIL đầu tiên nhưng PASS sau retry.
- Số test flaky duy nhất.
- Số lần pipeline bị chặn do flaky test.
- Thời gian điều tra trung bình.
- Tỷ lệ test quarantine.
- Tuổi của issue flaky chưa xử lý.
- Tỷ lệ failure được phân loại là sản phẩm, testware hoặc môi trường.

### 10.3. Ưu tiên theo tác động

Ưu tiên xử lý:

1. Test quan trọng cho luồng giao dịch, bảo mật hoặc dữ liệu.
2. Test thường xuyên chặn pipeline hoặc tạo cảnh báo sai.
3. Test có failure không ổn định che giấu defect thật.
4. Test có thể được sửa bằng cải thiện setup, selector hoặc đồng bộ đơn giản.
5. Test ít chạy hoặc có rủi ro thấp hơn.

Không chỉ xếp theo tần suất. Một flaky test hiếm nhưng liên quan đến thanh toán hoặc phân quyền vẫn có thể có tác động cao.

## 11. Ví dụ xuyên suốt: xác nhận thanh toán bất đồng bộ

Một test gửi yêu cầu thanh toán, sau đó chờ đơn chuyển sang PAID. Test hiện đang dùng sleep 2 giây rồi đọc trạng thái. Khi pipeline tải cao, callback có thể đến sau 2 giây nên test FAIL. Khi chạy lại, callback đã xử lý nên test PASS.

### 11.1. Giả thuyết ban đầu

- Callback được xử lý bất đồng bộ.
- Sleep cố định không gắn với trạng thái hoàn tất.
- Test có thể đọc từ replica chưa đồng bộ.
- Retry của test runner có thể chạy trên đơn đã được cập nhật.

### 11.2. Bằng chứng cần thu thập

- Order ID và payment request ID.
- Timestamp gửi request, nhận callback và cập nhật trạng thái.
- Correlation ID giữa payment service và order service.
- Trạng thái database hoặc API tại mỗi thời điểm.
- Build, môi trường, tải và số worker.
- Kết quả của từng attempt, không chỉ lần cuối.

### 11.3. Cách sửa test

1. Tạo đơn mới theo namespace của execution.
2. Gửi request thanh toán.
3. Chờ đến khi trạng thái PAID hoặc hết timeout hợp lý.
4. Nếu hết timeout, lưu trạng thái cuối và trace.
5. Đọc lại đơn qua API hoặc điểm quan sát phù hợp.
6. Cleanup theo namespace sau khi giữ artifact cần thiết.

~~~python
deadline = monotonic_now() + 15
while monotonic_now() < deadline:
    order = get_order(order_id)
    if order["status"] == "PAID":
        break
    wait_briefly()
else:
    capture_trace(order_id)
    raise TimeoutError("Payment callback was not applied in time")

assert order["status"] == "PAID"
~~~

Đây là pseudocode. Nếu yêu cầu quy định thời gian xử lý tối đa, timeout phải bám theo tiêu chí đó. Không tăng timeout vô hạn để làm test PASS.

### 11.4. Kiểm tra sản phẩm riêng

Ngoài sửa cách chờ, cần xác minh callback được xử lý đúng khi:

- Callback gửi trùng.
- Callback đến chậm.
- Callback đến sai thứ tự.
- Request ban đầu timeout nhưng giao dịch đã commit.
- Hai callback đến gần đồng thời.

Flaky test đã giúp phát hiện một vùng bất ổn; điều tra không nên dừng ở việc thay sleep bằng polling nếu sản phẩm còn defect về idempotency hoặc trạng thái.

## 12. Quy trình xử lý một flaky test

1. **Ghi nhận:** giữ test ID, execution ID, attempt đầu tiên và artifact.
2. **Xác nhận:** chạy lại trong điều kiện đã ghi, không đổi nhiều yếu tố cùng lúc.
3. **So sánh:** đối chiếu build, fixture, môi trường, thời gian, worker và dependency.
4. **Phân loại giả thuyết:** testware, dữ liệu, môi trường, phụ thuộc hoặc defect sản phẩm.
5. **Tái hiện:** kiểm soát seed, clock, trạng thái và concurrency.
6. **Sửa nguyên nhân:** cải thiện test, cô lập dữ liệu, đồng bộ hoặc sửa sản phẩm.
7. **Xác minh:** chạy độc lập, trong suite và trong điều kiện liên quan.
8. **Theo dõi:** cập nhật flaky rate và issue.
9. **Quarantine có thời hạn nếu cần:** giữ test trong trạng thái theo dõi, không bỏ qua.
10. **Đưa trở lại gate:** khi có bằng chứng ổn định phù hợp với rủi ro.

~~~mermaid
flowchart TD
    A[Test FAIL không ổn định] --> B[Giữ artifact và metadata]
    B --> C[Chạy lại có kiểm soát]
    C --> D{Điều kiện các lần chạy tương đương?}
    D -->|Không| E[So sánh môi trường, dữ liệu và cấu hình]
    E --> C
    D -->|Có| F[Phân loại testware, môi trường hoặc sản phẩm]
    F --> G[Sửa nguyên nhân và tái hiện]
    G --> H{Đủ bằng chứng ổn định?}
    H -->|Chưa| I[Theo dõi hoặc quarantine có thời hạn]
    I --> C
    H -->|Có| J[Đưa lại suite và theo dõi flaky rate]
~~~

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tăng sleep cho đến khi test PASS | Chậm nhưng vẫn có thể flaky | Chờ điều kiện có ý nghĩa với timeout rõ |
| Retry rồi chỉ lưu kết quả cuối | Che giấu failure đầu tiên | Lưu mọi attempt và trạng thái tổng hợp |
| Cho rằng flaky luôn là lỗi test | Có thể bỏ qua race condition của sản phẩm | Kiểm tra trạng thái và side effect |
| Dùng dữ liệu chung mutable | Test phụ thuộc thứ tự | Fixture riêng hoặc reset có kiểm soát |
| Không lưu random seed/input | Không tái hiện được trường hợp lỗi | Lưu seed, generator và input cụ thể |
| Chạy lại trên môi trường khác | Không xác định được yếu tố gây khác biệt | Giữ profile và build tương đương |
| Quarantine không thời hạn | Bao phủ giảm mà không ai chịu trách nhiệm | Owner, issue, thời hạn và review |
| Chỉ kiểm tra chạy riêng lẻ | Bỏ sót xung đột trong suite | Chạy suite, đảo thứ tự và song song |
| Selector dựa vào vị trí | UI thay đổi nhỏ làm test hỏng | Locator theo ngữ nghĩa ổn định |
| Tăng timeout không có căn cứ | Che giấu sự cố hiệu năng | Dựa trên SLA và ghi thời gian thực tế |
| Cleanup xóa dữ liệu trước khi lưu bằng chứng | Mất khả năng điều tra | Lưu artifact trước cleanup |
| Đưa test lại suite chỉ vì vài lần PASS | Chưa đủ bằng chứng | Xác minh theo nhiều điều kiện liên quan |

## 14. Checklist review độ ổn định của test

1. **Đầu vào:** Dữ liệu và tiền điều kiện có xác định không?
2. **Cô lập:** Test có dùng tài nguyên mutable chung không?
3. **Thời gian:** Có sleep cố định hoặc timeout không có căn cứ không?
4. **Bất đồng bộ:** Test có chờ trạng thái hoàn tất thực sự không?
5. **Thứ tự:** Test có chạy độc lập và không phụ thuộc test trước không?
6. **Concurrency:** Tài nguyên và worker có được điều khiển khi cần không?
7. **Ngẫu nhiên:** Seed và input gây lỗi có được lưu không?
8. **Môi trường:** Build, profile, dependency và tài nguyên runner có được ghi không?
9. **UI:** Selector và điều kiện tương tác có ổn định không?
10. **Oracle:** Expected result có rõ và độc lập không?
11. **Bằng chứng:** Mọi attempt có log, trace và execution ID không?
12. **Retry:** Kết quả ban đầu có được giữ lại không?
13. **Quarantine:** Có owner, issue và thời hạn review không?
14. **Phân loại:** Đã xem xét khả năng defect sản phẩm chưa?

## 15. Bài tập tự kiểm tra

Một test tự động kiểm tra chức năng đặt chỗ cuối cùng. Test tạo một suất có một chỗ trống, sau đó gửi request đặt chỗ và xác minh số chỗ còn lại bằng 0. Test PASS khi chạy riêng. Trong CI, hai worker đôi khi cùng chạy test trên một suất dùng chung; khi đó một worker nhận lỗi “sold out”, worker kia PASS. Nhóm đã cấu hình retry hai lần và dashboard chỉ hiển thị PASS cuối cùng.

Hãy:

1. Phân loại các nguyên nhân có thể gây flaky.
2. Đề xuất bằng chứng cần giữ từ từng worker.
3. Nêu cách thiết kế lại fixture nếu mục tiêu là kiểm tra luồng đặt chỗ thông thường.
4. Nêu cách thiết kế nếu mục tiêu là kiểm tra cạnh tranh đặt chỗ cuối cùng.
5. Đề xuất cách báo cáo retry để không che giấu vấn đề.

<details>
<summary>Gợi ý đáp án</summary>

- Nếu mục tiêu là luồng đặt chỗ thông thường, hai worker không nên dùng chung suất có thể tiêu thụ. Tạo fixture hoặc suất riêng theo execution ID, xác minh tiền điều kiện và cleanup theo namespace.
- Nếu mục tiêu là concurrency, dùng một suất chung có chủ đích, đồng bộ hai request bằng barrier và xác minh chỉ một request được thành công, trạng thái còn lại đúng theo hợp đồng. Đây là test concurrency có thiết kế, không phải chia sẻ dữ liệu tình cờ.
- Giữ execution ID, worker ID, request ID, thời điểm gửi, trạng thái trước/sau, build, fixture ID, log và trace của cả hai worker.
- Lưu từng attempt: lần đầu FAIL do sold out, retry PASS nếu có. Dashboard phải hiển thị dấu hiệu flaky/retried và không chỉ hiển thị PASS cuối.
- Điều tra xem API có xử lý xung đột và tính nhất quán tồn chỗ đúng không. Không kết luận đây chỉ là lỗi test trước khi kiểm tra quy tắc đặt chỗ cuối cùng.

</details>

## Ghi nhớ

Flaky test là dấu hiệu kết quả kiểm thử chưa đủ xác định dưới những điều kiện được cho là tương đương. Nguyên nhân có thể nằm ở testware, dữ liệu, môi trường, phụ thuộc ngoài hoặc defect sản phẩm như race condition. Hãy giữ metadata và mọi attempt, so sánh các lần PASS/FAIL, kiểm soát thời gian, trạng thái, randomness và concurrency, đồng thời ưu tiên điều kiện chờ và fixture cô lập. Retry chỉ hỗ trợ thu thập bằng chứng; nó không biến failure thành PASS. Quarantine phải có owner và thời hạn. Chỉ đưa test trở lại gate khi có bằng chứng ổn định phù hợp với rủi ro và vẫn báo cáo rõ giới hạn bao phủ.
