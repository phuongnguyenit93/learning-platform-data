# Tính xác định và khả năng lặp lại của phép kiểm thử

Một test chạy hôm nay Pass nhưng ngày mai Fail dù code không đổi sẽ làm nhóm khó biết đâu là regression thật và đâu là nhiễu từ môi trường. Một test phụ thuộc vào dữ liệu của test trước có thể Pass khi chạy cả suite nhưng Fail khi chạy riêng. Một test bất đồng bộ có thể đọc trạng thái quá sớm; một test dùng thời gian thực có thể thay đổi kết quả khi qua nửa đêm; một test ngẫu nhiên có thể không tái hiện được lỗi nếu không lưu seed và điều kiện chạy.

Để kết quả kiểm thử đáng tin cậy, cùng một phiên bản phần mềm, cùng đầu vào và cùng trạng thái ban đầu cần dẫn đến kết luận nhất quán trong điều kiện đã xác định. Người kiểm thử cần kiểm soát các nguồn biến động, cô lập dữ liệu và dependency, quan sát đúng thời điểm, đồng thời lưu đủ thông tin để người khác tái hiện một failure.

**Tính xác định (determinism)** mô tả khả năng một phép kiểm thử cho kết quả dự đoán được khi các điều kiện liên quan giống nhau. **Khả năng lặp lại (repeatability)** là khả năng chạy lại phép thử trong cùng điều kiện và thu được kết quả nhất quán. **Khả năng tái lập (reproducibility)** nhấn mạnh việc một người hoặc môi trường khác có thể dựng lại điều kiện và xác nhận cùng hiện tượng dựa trên thông tin được ghi nhận.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào tính xác định và khả năng lặp lại để kết quả test có thể tin cậy, so sánh và dùng làm bằng chứng.

Sau bài học, người học có thể:

- Phân biệt determinism, repeatability, reproducibility và flaky test.
- Nhận diện nguồn không xác định từ thời gian, ngẫu nhiên, thứ tự chạy, dữ liệu dùng chung, concurrency và dependency ngoài.
- Kiểm soát đồng hồ, seed, fixture, môi trường và cấu hình.
- Thiết kế test cô lập, có thể chạy riêng hoặc song song mà không phụ thuộc lẫn nhau.
- Đồng bộ test bất đồng bộ bằng điều kiện quan sát và timeout thay vì sleep cố định.
- Phân biệt retry nghiệp vụ với retry test runner và tránh che giấu failure.
- Ghi nhận đủ bằng chứng để tái hiện lỗi trên máy khác hoặc trong CI.
- Đánh giá flaky test, phân loại nguyên nhân và ưu tiên sửa theo rủi ro.

## 1. Vì sao tính xác định quan trọng?

Một phép kiểm thử là một phép đo hành vi của phần mềm trong điều kiện cụ thể. Nếu điều kiện không được kiểm soát hoặc kết quả bị chi phối bởi yếu tố ngẫu nhiên ngoài mục tiêu, kết quả đo có thể không phản ánh chất lượng của phiên bản đang kiểm thử.

Khi test ổn định:

- Failure mới có ý nghĩa hơn vì ít bị nhiễu.
- Developer có thể tin vào tín hiệu từ CI.
- Defect dễ được tái hiện và điều tra.
- Có thể so sánh kết quả giữa các build.
- Test suite có thể chạy song song và mở rộng.
- Bằng chứng kiểm thử có thể được review và audit.
- Nhóm ít tốn thời gian chạy lại hoặc điều tra failure giả.

Khi test thiếu tính xác định:

- Một regression thật có thể bị xem là flaky rồi bỏ qua.
- Test có thể Pass do dữ liệu còn sót từ lần chạy trước.
- Kết quả phụ thuộc thời điểm, thứ tự hoặc máy chạy.
- Người khác không tái hiện được lỗi.
- Retry làm che failure và kéo dài thời gian phản hồi.
- Nhóm mất niềm tin vào pipeline và bắt đầu bỏ qua cảnh báo.

### 1.1. Tính xác định không có nghĩa mọi lần chạy phải mất cùng thời gian

Một test có thể chạy 1,2 giây ở máy này và 1,8 giây ở máy khác nhưng vẫn xác định nếu cả hai lần đều thỏa tiêu chí chức năng. Determinism chủ yếu nói về kết luận và hành vi được kiểm tra, không đòi hỏi mọi chỉ số vận hành giống hệt nhau.

Với test hiệu năng, thời gian chạy là đối tượng đo nên cần kiểm soát tải, phần cứng, warm-up, độ nhiễu và cách lấy mẫu. Khi đó, kết quả thường được đánh giá theo phân phối hoặc ngưỡng thống kê, không phải đòi hỏi một con số tuyệt đối giống nhau ở mọi lần chạy.

### 1.2. Kết quả ổn định không đồng nghĩa test tốt

Một test luôn Pass vì không có assertion có thể rất ổn định nhưng không tạo bằng chứng. Một test luôn Fail do cấu hình sai cũng ổn định nhưng vô dụng. Tính xác định cần đi cùng oracle đúng, observation phù hợp và assertion có khả năng phát hiện hành vi sai.

## 2. Phân biệt determinism, repeatability, reproducibility và flakiness

Các thuật ngữ liên quan nhưng mô tả những khía cạnh khác nhau.

| Khái niệm | Ý nghĩa | Câu hỏi thực tế |
| --- | --- | --- |
| Determinism | Cùng điều kiện liên quan tạo ra kết quả dự đoán được | Với cùng code, input, state và environment, test có cho cùng kết luận không? |
| Repeatability | Chạy lại trong cùng điều kiện cho kết quả nhất quán | Chạy lại trên cùng máy, cùng build và fixture có tái hiện kết quả không? |
| Reproducibility | Người khác hoặc môi trường khác dựng lại được hiện tượng từ thông tin đã ghi | Đồng nghiệp hoặc CI có thể tái hiện failure với cùng phiên bản và cấu hình không? |
| Flakiness | Kết quả thay đổi không giải thích được giữa các lần chạy tương đương | Vì sao cùng một test có lúc Pass, lúc Fail? |

### 2.1. Repeatability trong cùng môi trường

Ví dụ, một API test chạy trên cùng container, cùng database fixture và cùng build. Nếu chạy 20 lần, nó cần cho kết quả nhất quán theo hợp đồng.

Nếu lần đầu Pass nhưng lần thứ hai Fail vì test trước chưa cleanup dữ liệu, test không có tính độc lập và repeatability thấp.

### 2.2. Reproducibility giữa môi trường

Ví dụ, một defect chỉ xuất hiện trên CI nhưng không xuất hiện trên máy developer. Để tái lập, cần biết:

- Commit và build chính xác.
- Runtime, dependency và container image.
- Hệ điều hành, timezone và locale.
- Cấu hình và feature flags.
- Test data và seed.
- Lệnh chạy, test filter và mức song song.
- Log, trace và thời điểm failure.

Không phải mọi môi trường cần giống hệt từng byte. Nhưng các yếu tố có thể ảnh hưởng kết quả phải được ghi nhận hoặc chuẩn hóa.

### 2.3. Flaky test

Flaky test là test có thể cho kết quả khác nhau trong những lần chạy mà code và điều kiện liên quan không thay đổi đáng kể. Nguyên nhân có thể nằm ở test, sản phẩm, môi trường hoặc dependency.

Không nên kết luận một test flaky chỉ vì nó fail một lần. Cần thu thập bằng chứng, chạy lại có kiểm soát và xác định yếu tố thay đổi. Một defect race condition thực sự cũng có thể tạo ra failure không ổn định; gọi nó là flaky không có nghĩa được phép bỏ qua.

## 3. Các nguồn gây kết quả không xác định

Nguồn biến động thường xuất hiện ở nhiều lớp. Một test có thể chịu tác động đồng thời của clock, random generator, database dùng chung, scheduler và dịch vụ ngoài.

### 3.1. Thời gian thực

Test dùng trực tiếp đồng hồ hệ thống có thể thay đổi kết quả theo:

- Ngày hoặc thời điểm chạy.
- Múi giờ.
- Daylight saving time ở khu vực có áp dụng.
- Độ chính xác của timestamp.
- Đồng hồ giữa các máy lệch nhau.
- Thời gian trôi qua giữa bước chuẩn bị và bước assertion.

Ví dụ, test xác minh coupon hết hạn lúc 00:00 ngày 15/06. Nếu chạy sát ranh giới, thời gian thực có thể thay đổi giữa lúc tạo fixture và lúc gọi API.

### 3.2. Số ngẫu nhiên

Test tạo dữ liệu ngẫu nhiên có thể sinh ra đầu vào khác nhau mỗi lần. Nếu không lưu seed hoặc dữ liệu cụ thể, failure khó tái hiện.

Randomness có thể xuất hiện ở:

- Test data generator.
- Thuật toán sản phẩm.
- UUID hoặc ID sinh tự động.
- Randomized test order.
- Distributed scheduler hoặc load balancer.
- Dữ liệu giả lập do framework tạo.

### 3.3. Thứ tự chạy test

Test phụ thuộc trạng thái do test khác tạo ra sẽ có kết quả khác khi:

- Chạy riêng.
- Chạy toàn suite.
- Chạy theo thứ tự khác.
- Chạy song song.
- Chạy lại sau một test fail.

Một test không nên dựa vào việc test trước đã tạo user, đăng nhập hoặc cấu hình dữ liệu, trừ khi đó là một kịch bản tích hợp được quản lý rõ.

### 3.4. Dữ liệu dùng chung và trạng thái tồn dư

Các tài nguyên dễ gây xung đột:

- User hoặc tenant dùng chung.
- Bản ghi có khóa duy nhất.
- Hàng đợi message.
- File cùng tên.
- Bucket hoặc thư mục dùng chung.
- Cache hoặc session.
- Tồn kho, hạn mức và reservation.
- Dữ liệu sandbox có trạng thái tích lũy.

Cleanup thiếu hoặc cleanup sai thứ tự có thể làm test sau nhận trạng thái không mong đợi.

### 3.5. Đồng thời và race condition

Thread, process, worker hoặc request đồng thời có thể thay đổi thứ tự sự kiện. Một lỗi race có thể xuất hiện khi hai thao tác cùng đọc một giá trị rồi cùng cập nhật.

Không nên loại bỏ mọi concurrency khỏi test. Nếu concurrency là rủi ro của sản phẩm, cần kiểm tra nó có kiểm soát. Mục tiêu là phân biệt:

- Nhiễu do test tự tranh chấp dữ liệu.
- Race condition thực sự trong sản phẩm.
- Sự khác biệt lịch thực thi không ảnh hưởng hợp đồng.

### 3.6. Dependency và mạng

API bên ngoài, DNS, TLS, rate limit, sandbox, message broker hoặc dịch vụ xác thực có thể không ổn định. Test cần biết khi nào đang kiểm tra sản phẩm và khi nào đang kiểm tra dependency.

Có thể dùng test double cho unit test, nhưng vẫn cần contract hoặc integration test ở boundary quan trọng. Không nên giả định một mock ổn định chứng minh provider thật ổn định.

### 3.7. Môi trường và cấu hình

Khác biệt có thể đến từ:

- Phiên bản runtime hoặc thư viện.
- Locale, encoding hoặc timezone.
- Biến môi trường và feature flag.
- Browser hoặc driver.
- Database version, collation và isolation level.
- Resource limit và CPU scheduling.
- Network proxy và certificate.
- Cấu hình cache hoặc retry.

Một test có thể ổn định trên máy developer nhưng không tái lập trên CI vì hai môi trường không tương đương.

## 4. Kiểm soát thời gian trong test

Không nên để logic nghiệp vụ phụ thuộc trực tiếp vào clock thật khi test cần xác minh một thời điểm cụ thể.

### 4.1. Tiêm clock hoặc time provider

Thay vì gọi đồng hồ hệ thống ở nhiều nơi, ứng dụng có thể nhận một Clock interface hoặc Time Provider. Test truyền clock cố định.

Ví dụ minh họa:

~~~python
class FixedClock:
    def now(self):
        return "2026-06-15T10:00:00Z"

def test_coupon_expired():
    clock = FixedClock()
    service = CouponService(clock=clock)
    coupon = make_coupon(expires_at="2026-06-15T09:59:59Z")

    result = service.validate(coupon)

    assert result.is_valid is False
    assert result.reason == "EXPIRED"
~~~

Ví dụ dùng chuỗi thời gian để minh họa; trong code thực tế nên dùng kiểu thời gian có timezone và phép so sánh rõ ràng.

### 4.2. Kiểm tra trước, tại và sau ranh giới

Với coupon hết hạn lúc T, thiết kế các trường hợp:

- T trừ một đơn vị độ chính xác: còn hiệu lực nếu quy tắc cho phép.
- Đúng T: kết quả theo quy tắc inclusive hoặc exclusive.
- T cộng một đơn vị: hết hạn.

Phải xác định rõ hợp đồng là **now < expiresAt** hay **now <= expiresAt**. Không tự giả định cách xử lý tại ranh giới.

### 4.3. Kiểm soát timezone và định dạng

- Dùng timestamp có timezone hoặc quy ước UTC rõ.
- Chuyển đổi tại boundary theo timezone nghiệp vụ.
- Không dựa vào timezone mặc định của máy chạy.
- Xác định định dạng ngày và locale.
- Kiểm tra ngày nhuận và thời điểm chuyển ngày nếu liên quan.
- Tránh so sánh chuỗi ngày theo thứ tự từ điển nếu định dạng không bảo đảm thứ tự thời gian.

### 4.4. Kiểm soát timeout và deadline

Test chờ một trạng thái bất đồng bộ nên dùng deadline có giới hạn và đồng hồ phù hợp. Timeout của test harness cần phân biệt với timeout của request sản phẩm.

Ghi rõ:

- Thời hạn chờ tối đa.
- Điều kiện hoàn tất.
- Trạng thái cuối khi hết thời gian.
- Số lần polling hoặc retry.
- Thời gian thực thi của dependency nếu có thể quan sát.

## 5. Kiểm soát randomness và seed

Random data có ích để mở rộng miền đầu vào, đặc biệt trong property-based testing và fuzz testing. Nhưng random test phải tái hiện được.

### 5.1. Dùng seed có thể ghi nhận

Seed khởi tạo bộ sinh số ngẫu nhiên. Khi failure xảy ra, ghi seed để có thể tạo lại chuỗi dữ liệu tương ứng.

Ví dụ:

~~~python
seed = 481516
rng = Random(seed)
payload = generate_order(rng)

result = validate_order(payload)

assert result.is_valid == expected_validity(payload)
~~~

Test thực tế cần ghi cả payload được sinh, seed, phiên bản generator và các tham số cấu hình. Seed đơn lẻ có thể chưa đủ nếu có nhiều random generator hoặc thứ tự gọi generator thay đổi.

### 5.2. Dùng generator riêng thay vì trạng thái ngẫu nhiên toàn cục

Một random generator dùng chung có thể bị test khác tiêu thụ thêm số ngẫu nhiên, làm chuỗi kết quả đổi theo thứ tự chạy. Tạo generator riêng cho từng test hoặc từng property run giúp cô lập nguồn randomness.

### 5.3. Ghi lại input khi failure

Khi random test fail, lưu:

- Seed.
- Input cụ thể sau khi sinh.
- Phiên bản generator và thuật toán.
- Tham số giới hạn hoặc miền giá trị.
- Số vòng lặp hoặc iteration index.
- Build, môi trường và test configuration.

Input cụ thể là bằng chứng hữu ích ngay cả khi seed không còn tái tạo được do generator đã thay đổi.

### 5.4. Shrinking và thu nhỏ input

Property-based testing thường có thể thu nhỏ input gây lỗi để tìm trường hợp đơn giản nhất vẫn tái hiện failure. Ví dụ, một danh sách 100 dòng hàng có thể được thu nhỏ thành hai dòng gây lỗi tính tổng.

Khi ghi nhận defect, lưu cả input gốc và input đã thu nhỏ, cùng seed và thông tin chạy. Không chỉ lưu thông báo “property failed”.

### 5.5. Không loại bỏ randomness khỏi mọi test

Randomness có thể giúp khám phá nhiều đầu vào và tìm defect khó đoán. Điều cần thiết là:

- Có oracle hoặc property rõ.
- Có seed và input tái lập.
- Có giới hạn số vòng lặp và thời gian.
- Có cách thu nhỏ failure.
- Có phân loại giữa lỗi sản phẩm và lỗi generator.

## 6. Dữ liệu kiểm thử cô lập và có thể tái tạo

Test data cần được tạo theo mục tiêu, có trạng thái ban đầu rõ và không phụ thuộc lần chạy trước.

### 6.1. Arrange dữ liệu ngay trong test

Mỗi test nên chuẩn bị dữ liệu mà nó cần, hoặc dùng fixture dùng chung có hợp đồng và tính bất biến rõ. Tránh phụ thuộc vào dữ liệu được tạo thủ công từ trước nhưng không được kiểm tra.

Ví dụ:

- Tạo user riêng cho test phân quyền.
- Tạo order riêng cho test hủy đơn.
- Seed danh mục có version xác định.
- Chuẩn bị tồn kho đúng số lượng cần kiểm tra.
- Tạo khóa học có sức chứa và trạng thái rõ.

### 6.2. Xác minh tiền điều kiện

Trước khi Act, kiểm tra fixture ở trạng thái mong đợi:

- Coupon thực sự còn hạn hoặc hết hạn.
- User có đúng role.
- Tồn kho đúng số lượng.
- Chưa tồn tại bản ghi trùng.
- Queue hoặc topic không có message cũ của test khác.

Tên fixture không thay thế bằng chứng về trạng thái thực tế.

### 6.3. Dùng dữ liệu duy nhất và namespace

Khi test chạy song song, ID hoặc namespace riêng giúp tránh va chạm. Có thể dùng run ID, test ID hoặc tenant riêng, nhưng phải bảo đảm giá trị sinh ra có thể được ghi nhận và cleanup.

Không dùng timestamp đơn thuần làm ID duy nhất nếu nhiều test có thể tạo dữ liệu cùng độ chính xác thời gian.

### 6.4. Cleanup an toàn

Cleanup cần:

- Thực hiện kể cả khi assertion fail.
- Xóa theo thứ tự phụ thuộc.
- Không xóa dữ liệu dùng chung.
- Có thể chạy lặp.
- Không che giấu failure chính.
- Lưu bằng chứng trước khi xóa nếu cần điều tra.

Với thao tác không thể hoàn tác, sử dụng sandbox hoặc cơ chế giả lập phù hợp.

### 6.5. Tránh test phụ thuộc thứ tự

Một test nên chạy được độc lập. Nếu test cần một chuỗi bước nghiệp vụ, gom các bước đó thành một scenario có chủ đích thay vì phụ thuộc vào test case khác.

Có thể kiểm tra sự độc lập bằng cách:

- Chạy test riêng.
- Chạy test theo thứ tự ngẫu nhiên.
- Chạy test nhiều lần.
- Chạy song song khi phù hợp.
- Chạy suite trên database sạch.

Nếu kết quả thay đổi, tìm trạng thái dùng chung hoặc dependency ẩn.

## 7. Kiểm soát môi trường để tái lập

Môi trường kiểm thử không cần giống production ở mọi chi tiết, nhưng phải tương thích với claim đang kiểm tra và được mô tả rõ.

### 7.1. Phiên bản và cấu hình

Ghi lại:

- Commit hoặc build ID.
- Runtime và dependency versions.
- Container image hoặc OS.
- Database engine và version.
- Browser và driver nếu có UI test.
- Feature flags.
- Locale, encoding và timezone.
- Cấu hình timeout, retry và concurrency.

### 7.2. Cấu hình bất biến

Ưu tiên cấu hình được version hóa và nạp theo cách lặp lại. Tránh chỉnh tay một môi trường dùng chung mà không ghi lại thay đổi.

Nếu cần cấu hình bí mật:

- Dùng secret manager hoặc cơ chế cấp phát an toàn.
- Không ghi secret vào log.
- Dùng credential riêng cho test.
- Giới hạn quyền và thời hạn.
- Thu hồi sau khi không còn cần.

### 7.3. Dependency ngoài

Với unit test, dùng test double để cô lập dependency. Với contract/integration test, dùng sandbox hoặc service test được quản lý.

Ghi rõ:

- Dependency thật hay giả lập.
- Endpoint và phiên bản contract.
- Dữ liệu sandbox.
- Giới hạn rate hoặc quota.
- Trạng thái dịch vụ tại thời điểm chạy.

Nếu test fail do provider không sẵn sàng, không kết luận ngay sản phẩm có defect. Nhưng cũng không đổi test thành Pass; cần báo Error hoặc Inconclusive theo quy ước và lưu bằng chứng.

### 7.4. Hermetic test

Hermetic test là test được cô lập khỏi những dependency ngoài không cần thiết và có thể chạy trong môi trường kiểm soát. Một unit test hermetic thường không phụ thuộc mạng, đồng hồ thật, dữ liệu dùng chung hoặc filesystem bên ngoài.

Không phải mọi integration test đều cần hermetic tuyệt đối. Với test tích hợp, dependency là một phần đối tượng kiểm tra. Điều quan trọng là biết dependency nào được đưa vào, điều kiện của nó và cách tái lập môi trường.

## 8. Xử lý bất đồng bộ và concurrency

### 8.1. Chờ theo điều kiện thay vì sleep cố định

Một worker có thể xử lý event sau vài trăm mili giây hoặc vài giây. Sleep cố định 500 ms có thể quá ngắn ở CI và quá dài ở máy nhanh.

Ưu tiên chờ điều kiện với timeout:

~~~python
deadline = monotonic_now() + 5.0
while monotonic_now() < deadline:
    state = repository.get(order_id).status
    if state == "CONFIRMED":
        break
    wait_for_next_poll()

assert state == "CONFIRMED"
~~~

Đây là pseudocode. Implementation cần xử lý trường hợp repository trả lỗi, dữ liệu chưa tồn tại và timeout; không được dùng giá trị state cũ nếu lần đọc cuối thất bại.

### 8.2. Đồng bộ bằng barrier hoặc latch

Khi kiểm tra race condition, cần điều khiển thời điểm các actor bắt đầu để tạo cạnh tranh có chủ đích. Barrier hoặc latch giúp hai request cùng đi tới điểm quan trọng trước khi tiếp tục.

Test cần ghi nhận:

- Trạng thái ban đầu.
- Số actor.
- Điểm đồng bộ.
- Kết quả từng actor.
- Trạng thái cuối.
- Bất biến cần được bảo vệ.

### 8.3. Phân biệt race trong test và race trong sản phẩm

Race trong test có thể do nhiều test cùng sửa một record. Race trong sản phẩm là hai thao tác hợp lệ của người dùng làm vi phạm bất biến.

Để phân biệt:

- Cô lập test data.
- Dùng ID và namespace riêng.
- Kiểm tra log/correlation ID.
- Chạy test concurrency chuyên biệt với dữ liệu ban đầu xác định.
- Xác minh trạng thái cuối từ nguồn có thẩm quyền.

Không giải quyết race sản phẩm bằng cách tuần tự hóa toàn bộ test nếu concurrency là rủi ro thật cần kiểm tra.

### 8.4. Eventual consistency

Nếu hợp đồng cho phép cập nhật trễ, test phải kiểm tra trạng thái hội tụ trong một thời hạn đã định thay vì yêu cầu tức thì. Cần xác định:

- Trạng thái cuối mong đợi.
- Thời hạn chấp nhận.
- Cách quan sát tiến trình.
- Hành vi khi quá thời hạn.
- Có thể có trạng thái trung gian nào.

Không chờ vô hạn và không bỏ qua timeout.

## 9. Retry: khi nào có ích và khi nào che giấu lỗi?

Retry là một nguồn gây hiểu nhầm trong test. Cần phân biệt retry của ứng dụng với retry của test runner.

### 9.1. Retry ở tầng sản phẩm

Retry nghiệp vụ hoặc kỹ thuật có thể là một phần hợp đồng, ví dụ client thử lại request khi gặp lỗi tạm thời. Test cần xác minh:

- Điều kiện nào cho phép retry.
- Số lần tối đa.
- Backoff và giới hạn thời gian.
- Idempotency để tránh side effect trùng.
- Cách xử lý khi kết quả lần trước chưa xác định.
- Kết quả cuối khi hết retry.

Đây là hành vi sản phẩm nên cần test rõ.

### 9.2. Retry ở test runner

Test runner có thể chạy lại một test sau failure. Điều này đôi khi giúp thu thập thêm thông tin về tính không ổn định, nhưng không làm failure đầu tiên biến mất.

Nếu dùng:

- Giới hạn số lần.
- Giữ kết quả lần chạy đầu.
- Ghi lý do retry.
- Theo dõi test nào thường xuyên retry.
- Không tính test có retry thành Pass sạch nếu chính sách yêu cầu ổn định ở lần đầu.

### 9.3. Retry không thay thế điều tra

Nếu một test fail 1 lần trong 10 lần chạy, cần tìm nguồn biến động. Có thể là race condition thật, dữ liệu dùng chung, timeout quá ngắn hoặc dependency không ổn định. Chỉ tăng timeout hoặc số retry có thể che defect và làm CI chậm hơn.

### 9.4. Idempotency khi retry thao tác có side effect

Với thao tác tạo thanh toán, gửi email hoặc đăng ký tài nguyên, retry có thể tạo side effect trùng nếu không có idempotency. Test cần kiểm tra:

- Cùng idempotency key không tạo hai giao dịch logic.
- Request retry trả kết quả nhất quán theo hợp đồng.
- Request khác key được xử lý độc lập.
- Timeout sau khi provider đã xử lý không làm tạo giao dịch trùng.

## 10. Thiết kế test có khả năng tái lập

Một test case có thể được mô tả bằng các yếu tố sau:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Claim | Hành vi hoặc bất biến cần xác minh |
| Build | Commit, version hoặc artifact |
| Environment | OS, runtime, database, browser, config |
| Input | Payload, fixture và seed |
| Initial state | Trạng thái ban đầu đã xác minh |
| Action | Lệnh hoặc thao tác thực hiện |
| Observation | Response, state, event, log hoặc metric |
| Oracle | Nguồn xác định kết quả đúng |
| Timing | Clock, timezone, deadline, timeout |
| Concurrency | Số actor, mức song song, điểm đồng bộ |
| Outcome | Pass, Fail, Error, Skipped hoặc Inconclusive |
| Artifacts | Log, trace, screenshot, payload, report |

### 10.1. Ghi lại lệnh và filter chạy

Không chỉ ghi “chạy unit test”. Hãy ghi command, test filter, profile, environment variables liên quan và mức song song. Hai lệnh khác nhau có thể chạy tập test hoặc cấu hình khác nhau.

### 10.2. Lưu input cụ thể

Nếu test sinh dữ liệu, lưu payload thực tế cùng seed. Nếu dữ liệu chứa thông tin nhạy cảm, phải che hoặc dùng dữ liệu tổng hợp trước khi chia sẻ.

### 10.3. Lưu trạng thái ban đầu

Ghi lại những trạng thái cần để tái hiện: bản ghi liên quan, feature flag, tồn kho, queue offset hoặc trạng thái sandbox. Không cần dump toàn bộ hệ thống nếu chỉ một phần nhỏ liên quan.

### 10.4. Bằng chứng failure

Thu thập:

- Test ID và lần chạy.
- Timestamp có timezone.
- Build và environment.
- Seed và input.
- Expected và actual.
- Stack trace.
- Log có correlation ID.
- Request/response đã che dữ liệu nhạy cảm.
- Trạng thái trước và sau thao tác.

Bằng chứng cần đủ để tái hiện mà không tiết lộ secret hoặc dữ liệu cá nhân.

## 11. Điều tra flaky test theo phương pháp

Không nên sửa flaky test bằng cách tăng timeout hoặc retry trước khi biết nguyên nhân. Dùng một quy trình có cấu trúc.

### Bước 1: Xác nhận hiện tượng

Chạy lại có kiểm soát cùng build, input và cấu hình. Ghi rõ test Pass/Fail ở mỗi lần. Không thay đổi nhiều yếu tố cùng lúc.

### Bước 2: Phân loại nguồn biến động

Kiểm tra các nhóm:

- Thời gian và timezone.
- Randomness và seed.
- Dữ liệu dùng chung.
- Thứ tự chạy.
- Concurrency.
- Dependency/network.
- Môi trường và cấu hình.
- Oracle hoặc observation không đủ.

### Bước 3: Cô lập

Chạy test riêng, chạy suite theo thứ tự khác, chạy song song hoặc tuần tự có kiểm soát. Mỗi phép thử cần có giả thuyết rõ để xác định nguồn.

### Bước 4: Thu hẹp

Giảm input, số actor hoặc số bước nhưng vẫn giữ failure. Tắt từng dependency không liên quan nếu mục tiêu là tìm nguồn nhiễu.

### Bước 5: Sửa nguyên nhân gốc

Ví dụ:

- Tiêm clock thay vì dùng giờ thực.
- Dùng RNG riêng và lưu seed.
- Tạo fixture riêng.
- Chờ theo condition thay vì sleep.
- Đồng bộ concurrency bằng barrier.
- Cô lập dependency hoặc thêm contract test.
- Chuẩn hóa timezone và phiên bản môi trường.

### Bước 6: Xác minh bản sửa

Chạy lại:

- Test đã fail.
- Test liên quan cùng boundary.
- Test riêng và test trong suite.
- Test song song nếu liên quan.
- Một số lần lặp có kiểm soát để đánh giá độ ổn định.

### Bước 7: Theo dõi

Theo dõi tỷ lệ flaky, retry, thời gian điều tra và test bị quarantine. Nếu vẫn có failure không giải thích được, không nên đánh dấu vấn đề đã giải quyết.

## 12. Kiểm tra tính ổn định của chính test suite

Test suite cũng là một hệ thống cần được kiểm tra.

### 12.1. Chạy độc lập

Chạy từng test riêng để phát hiện test thiếu setup hoặc phụ thuộc trạng thái trước.

### 12.2. Chạy theo thứ tự ngẫu nhiên

Randomize thứ tự để tìm test phụ thuộc order. Khi failure xuất hiện, lưu seed hoặc thứ tự thực tế để tái lập.

### 12.3. Chạy lặp

Chạy test quan trọng nhiều lần trong điều kiện tương đương. Tỷ lệ failure không ổn định là tín hiệu cần điều tra, nhưng số lần chạy không thay thế phân tích nguyên nhân.

### 12.4. Chạy song song

Chạy song song để phát hiện va chạm tài nguyên và race trong test harness. Nếu test không được thiết kế để chạy song song, ghi rõ giới hạn và lý do; không mặc định mọi test đều an toàn song song.

### 12.5. Chạy trên môi trường sạch

Tạo database/container hoặc namespace mới để xác minh test không dựa vào trạng thái cũ. So sánh với môi trường dùng lâu ngày để tìm dữ liệu tồn dư.

## 13. Đo độ ổn định và quản lý flaky test

### 13.1. Chỉ số có ích

- Tỷ lệ Pass/Fail qua các lần chạy tương đương.
- Tỷ lệ flaky đã xác nhận.
- Tỷ lệ test cần retry.
- Số test bị quarantine.
- Thời gian trung bình điều tra failure.
- Tỷ lệ failure tái hiện được trên môi trường khác.
- Thời gian chạy suite và độ biến động.
- Số defect thật được phát hiện sau khi loại nhiễu.

### 13.2. Phân loại trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| Pass | Assertion được thực thi và đạt |
| Fail | Assertion cho thấy hành vi sai |
| Error | Test không hoàn thành vì lỗi harness, môi trường hoặc lỗi ngoài kết quả nghiệp vụ |
| Skipped | Test được bỏ qua theo điều kiện hoặc cấu hình |
| Inconclusive | Không đủ bằng chứng để kết luận |
| Flaky suspected | Có dấu hiệu kết quả thay đổi giữa các lần chạy |
| Quarantined | Test tạm thời được cách ly có quản lý, không được xem là Pass |

Không gộp Error, Skipped, Inconclusive hoặc Quarantined vào Pass.

### 13.3. Quarantine có thời hạn

Nếu cần cách ly test:

- Ghi owner.
- Ghi lý do và bằng chứng.
- Đánh giá ảnh hưởng tới release.
- Đặt thời hạn review.
- Tạo issue theo dõi.
- Giữ test trong báo cáo với trạng thái rõ.

Quarantine là biện pháp tạm thời, không phải cách loại bỏ tín hiệu failure.

## 14. Ví dụ thực hành: test hết hạn và múi giờ

Yêu cầu: coupon có hiệu lực đến 23:59:59 theo timezone nghiệp vụ. Sau thời điểm đó, coupon phải bị từ chối.

### 14.1. Test thiếu tính xác định

~~~python
def test_coupon_expiry():
    coupon = make_coupon(expires_at=system_now() + one_minute())
    assert service.validate(coupon).is_valid
~~~

Test có thể fail nếu thao tác chạy chậm hơn một phút hoặc clock khác nhau. Fixture và assertion phụ thuộc thời gian thực.

### 14.2. Test kiểm soát clock

~~~python
def test_coupon_valid_before_expiry():
    clock = FixedClock("2026-06-15T23:59:58+07:00")
    coupon = make_coupon(expires_at="2026-06-15T23:59:59+07:00")

    result = service(clock).validate(coupon)

    assert result.is_valid is True
~~~

### 14.3. Test tại và sau ranh giới

Tạo các test riêng cho:

- 23:59:58: còn hiệu lực.
- 23:59:59: kết quả theo quy tắc inclusive/exclusive đã xác nhận.
- 00:00:00 ngày tiếp theo: hết hạn.

Chuyển các thời điểm sang UTC đúng cách khi hệ thống lưu UTC. Kiểm tra cả timezone nghiệp vụ và timezone của môi trường chạy để phát hiện giả định sai.

## 15. Ví dụ thực hành: random test cho phép tính tổng

Một hàm tính tổng đơn hàng nhận danh sách dòng hàng, số lượng, đơn giá, giảm giá và thuế.

### 15.1. Property cần bảo vệ

Ví dụ property:

- Tổng không âm nếu mọi thành phần theo hợp đồng không âm.
- Thêm một dòng hàng có giá trị dương không làm tổng trước thuế giảm, trừ khi có quy tắc giảm giá theo ngưỡng.
- Kết quả phải khớp mô hình tính độc lập và quy tắc làm tròn.

Không dùng chính hàm production làm oracle cho property.

### 15.2. Tạo dữ liệu có seed

Mỗi iteration dùng generator riêng, ghi seed và payload. Nếu test fail, lưu input cụ thể để tạo regression test xác định.

### 15.3. Thu nhỏ failure

Nếu lỗi xuất hiện với 30 dòng hàng, giảm số dòng và giá trị để tìm trường hợp tối thiểu. Một test regression có thể được tạo từ input đã thu nhỏ, bên cạnh property test tổng quát.

### 15.4. Giới hạn và kiểm soát

Đặt số iteration và thời gian chạy phù hợp. Không để random test tạo giao dịch thật, gửi email hoặc thay đổi tài nguyên bên ngoài. Dùng fixture và môi trường an toàn.

## 16. Ví dụ thực hành: hai request giữ chỗ đồng thời

Yêu cầu: nếu còn một chỗ, tối đa một trong hai request đồng thời được xác nhận.

### 16.1. Trạng thái ban đầu

- Khóa học có sức chứa 10.
- Đã có 9 đăng ký hiệu lực.
- Hai request thuộc hai học viên khác nhau.
- Cả hai đều đủ điều kiện.

### 16.2. Tạo concurrency có kiểm soát

1. Chuẩn bị hai actor độc lập.
2. Đồng bộ để hai request bắt đầu gần như cùng lúc.
3. Thu response và correlation ID.
4. Chờ transaction hoàn tất.
5. Đọc số đăng ký hiệu lực từ database.

### 16.3. Assertion

- Chính xác một request được xác nhận nếu hợp đồng yêu cầu giữ chỗ thành công cho một người.
- Request còn lại nhận kết quả hết chỗ hoặc lỗi cạnh tranh theo hợp đồng.
- Tổng đăng ký hiệu lực không vượt 10.
- Không có reservation hoặc event trùng.

### 16.4. Tái lập và điều tra

Ghi seed hoặc lịch chạy nếu công cụ hỗ trợ, trạng thái ban đầu, số actor, thời điểm bắt đầu và trace. Không chỉ lưu response của hai request; trạng thái cuối là bằng chứng quan trọng.

## 17. Những sai lầm thường gặp

- **Dùng thời gian thực trong mọi test:** test thay đổi theo thời điểm chạy.
- **Không lưu seed:** random failure không tái hiện được.
- **Dùng RNG toàn cục:** thứ tự test làm thay đổi dữ liệu sinh.
- **Chia sẻ fixture:** test chạy riêng và chạy suite cho kết quả khác nhau.
- **Cleanup thiếu:** trạng thái cũ làm test sau Pass hoặc Fail sai.
- **Dùng sleep cố định:** test bất đồng bộ flaky và chậm.
- **Retry vô điều kiện:** che giấu failure thật.
- **Tuần tự hóa mọi test:** tránh được va chạm của harness nhưng bỏ sót concurrency defect.
- **Không ghi môi trường:** không biết khác biệt nào gây failure trên CI.
- **Chỉ lưu log cuối:** thiếu input, trạng thái đầu và trace để tái hiện.
- **Nhầm lỗi dependency với defect sản phẩm:** không phân loại Error và Fail.
- **Quarantine vô thời hạn:** suite mất dần phạm vi bảo vệ mà không ai theo dõi.
- **Đồng nhất ổn định với đúng:** test luôn Pass nhưng assertion có thể vô nghĩa.

## 18. Checklist thiết kế phép kiểm thử xác định và có thể lặp lại

### Đầu vào và trạng thái

- [ ] Test có claim, oracle và assertion rõ.
- [ ] Dữ liệu ban đầu được tạo hoặc xác minh trong test.
- [ ] Test không phụ thuộc trạng thái của test khác.
- [ ] ID, namespace và tài nguyên dùng chung được cô lập.
- [ ] Random seed và input cụ thể được lưu khi cần.

### Thời gian và đồng bộ

- [ ] Clock và timezone được kiểm soát.
- [ ] Giá trị biên thời gian được xác định rõ.
- [ ] Test bất đồng bộ chờ theo điều kiện và có timeout.
- [ ] Concurrency được kiểm soát hoặc kiểm tra có chủ đích.
- [ ] Retry được giới hạn và không che failure.

### Môi trường và dependency

- [ ] Build, runtime, dependency và config được ghi nhận.
- [ ] Dependency thật, sandbox và test double được phân biệt.
- [ ] Locale, encoding và timezone được chuẩn hóa khi liên quan.
- [ ] Secret và dữ liệu nhạy cảm được bảo vệ.
- [ ] Cleanup an toàn, có thể lặp và không xóa bằng chứng cần thiết.

### Kết quả và tái lập

- [ ] Có thể chạy test riêng, trong suite và theo thứ tự khác.
- [ ] Có thể chạy song song nếu test được thiết kế cho concurrency.
- [ ] Failure lưu input, seed, trạng thái đầu, build và trace.
- [ ] Pass, Fail, Error, Skipped, Inconclusive và Quarantined được phân biệt.
- [ ] Flaky test có owner, nguyên nhân hoặc kế hoạch điều tra.
- [ ] Không dùng retry hoặc quarantine để che giấu rủi ro.

## Kết luận

Tính xác định và khả năng lặp lại là nền tảng để xem kết quả kiểm thử như bằng chứng đáng tin cậy. Muốn đạt được điều đó, cần kiểm soát thời gian, randomness, dữ liệu, thứ tự chạy, concurrency, dependency và môi trường; đồng thời quan sát đúng trạng thái với oracle rõ. Test cần tự chuẩn bị và cô lập dữ liệu, lưu seed và input khi dùng random, chờ điều kiện bất đồng bộ với timeout, và ghi lại build cùng cấu hình để người khác tái hiện failure. Retry chỉ là công cụ hỗ trợ điều tra hoặc một phần hợp đồng nghiệp vụ, không phải cách biến failure thành Pass. Một suite tốt vừa ổn định vừa nhạy với defect, và báo cáo trung thực mọi trạng thái chưa có kết luận.
