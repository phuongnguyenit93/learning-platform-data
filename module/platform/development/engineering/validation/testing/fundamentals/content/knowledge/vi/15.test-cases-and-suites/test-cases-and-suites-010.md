# Độ chi tiết vừa đủ để người khác hiểu và tái hiện

> **Chương:** Ca kiểm thử và bộ kiểm  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Một ca kiểm thử tốt phải giúp người khác làm lại được

Hãy tưởng tượng một tester ghi vào test management tool:

> “Kiểm tra giữ ghế. Thực hiện như bình thường. Kết quả đúng.”

Người viết có thể nhớ mình đã làm gì, nhưng một tester khác không biết:
- Cần tài khoản nào và vai trò gì?
- Suất chiếu nào, ghế nào và trạng thái ban đầu ra sao?
- “Như bình thường” gồm những thao tác nào?
- Cần kiểm tra thông báo trên giao diện, response API hay trạng thái trong database?
- “Đúng” có nghĩa là gì?
- Nếu ghế đã được người khác giữ thì expected result có thay đổi không?

Một mô tả dài hàng trang cũng có thể không tốt nếu chứa mọi cú click, mọi chi tiết không liên quan, hoặc trộn nhiều mục tiêu khiến người thực hiện không biết điều gì cần kết luận.

**Mức chi tiết phù hợp** là mức đủ để một người có kỹ năng tương đương có thể hiểu mục tiêu, chuẩn bị điều kiện, thực hiện nhất quán và đánh giá kết quả bằng cùng một căn cứ — mà không cần hỏi lại người viết hoặc tự đoán các quy tắc quan trọng.

Một test case không cần ghi mọi thao tác cơ học nếu chúng hiển nhiên và ổn định. Nhưng nó phải nêu rõ các điều kiện, dữ liệu, bước và expected result có thể làm thay đổi kết luận. Mức chi tiết phụ thuộc rủi ro, người thực hiện, phương pháp test và độ phức tạp của hệ thống.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích thế nào là mức chi tiết đủ để người khác hiểu và tái hiện test.
- Chọn granularity phù hợp: một mục tiêu chính, ranh giới và kết quả có thể đánh giá.
- Viết tiền điều kiện, dữ liệu, bước thực hiện và expected result rõ ràng.
- Phân biệt bước cần ghi với chi tiết thao tác không tạo thêm giá trị.
- Làm rõ oracle, môi trường, dependency, thời gian và trạng thái ban đầu.
- Giảm sự phụ thuộc vào trí nhớ, kinh nghiệm cá nhân và giả định ngầm.
- Thiết kế test có thể tái hiện cho cả thực hiện thủ công lẫn tự động.
- Cân bằng khả năng tái hiện với khả năng bảo trì và mức rủi ro.

## 2. Thế nào là “vừa đủ”?

Một test case đủ chi tiết khi người thực hiện có thể trả lời được sáu câu hỏi:

1. **Kiểm tra điều gì?** Mục tiêu và yêu cầu/rủi ro liên quan là gì?
2. **Bắt đầu từ đâu?** Trạng thái hệ thống, tài khoản, quyền và dependency cần có?
3. **Dùng dữ liệu nào?** Giá trị đầu vào và trạng thái dữ liệu nào quan trọng?
4. **Làm gì?** Những bước nào cần thực hiện để kích hoạt hành vi?
5. **Quan sát gì?** Expected result và oracle nằm ở đâu?
6. **Ghi nhận thế nào?** Build, môi trường, actual result và evidence cần lưu?

Nếu thiếu thông tin khiến hai người có thể thực hiện theo hai cách khác nhau và đi đến kết luận khác nhau, mô tả thường chưa đủ rõ.

Ngược lại, nếu test case lặp lại chi tiết giao diện không liên quan, ghi mọi thao tác điều hướng chung, hoặc chứa hướng dẫn không ảnh hưởng kết quả, nó có thể quá dài và khó bảo trì.

### 2.1. Bốn thuộc tính của mức chi tiết phù hợp

| Thuộc tính | Ý nghĩa | Câu hỏi tự kiểm |
|---|---|---|
| **Rõ ràng** | Từ ngữ và điều kiện không mơ hồ. | Người khác có hiểu cùng một cách không? |
| **Có thể thực hiện** | Có đủ setup, dữ liệu, bước và quyền cần thiết. | Có thể bắt đầu mà không hỏi người viết? |
| **Có thể đánh giá** | Expected result và oracle có thể quan sát/đối chiếu. | Có thể xác định pass/fail bằng căn cứ nào? |
| **Có thể tái hiện** | Điều kiện quan trọng được kiểm soát hoặc ghi nhận. | Người khác có thể dựng lại trạng thái và lặp lại? |

Tính tái hiện không có nghĩa mọi lần chạy phải có cùng kết quả nếu test đang đánh giá hành vi ngẫu nhiên hoặc tải thực tế. Trong trường hợp đó, test phải ghi điều kiện, cách lấy mẫu và tiêu chí thống kê phù hợp.

## 3. Mức mô tả quá mơ hồ, quá chi tiết và vừa đủ

Xét mục tiêu: kiểm tra hệ thống từ chối khách thứ hai khi ghế đã được khách thứ nhất giữ hợp lệ.

### 3.1. Quá mơ hồ

> “Đăng nhập hai tài khoản, giữ cùng ghế, kiểm tra lỗi.”

Vấn đề:
- Không nêu suất chiếu và ghế ban đầu.
- Không nêu lượt giữ đầu có còn hiệu lực không.
- Không xác định thứ tự hay tính đồng thời của hai yêu cầu.
- Không nêu expected result cho từng khách.
- Không kiểm tra trạng thái dữ liệu cuối.
- “Kiểm tra lỗi” không phải oracle.

### 3.2. Quá chi tiết nhưng không tăng khả năng tái hiện

> “Mở trình duyệt, nhìn vào góc trên bên trái, di chuyển chuột đến biểu tượng tài khoản, nhấn một lần, đợi hai giây, quan sát màn hình, đưa chuột xuống dưới…”

Nếu vị trí nút và thao tác không liên quan đến hành vi đang kiểm tra, các chi tiết này làm test dài hơn và dễ lỗi thời khi UI thay đổi. Chúng cũng không giải quyết câu hỏi quan trọng: trạng thái ghế có được bảo vệ khi có hai request hay không?

### 3.3. Vừa đủ cho một test thủ công

**Mục tiêu:** xác minh khách thứ hai không thể giữ ghế đang được khách thứ nhất giữ hợp lệ.

**Tiền điều kiện:**
- Build và môi trường được ghi trong execution.
- Suất chiếu S-101 đang mở bán.
- Ghế A12 đang AVAILABLE.
- Tài khoản H1 và H2 có quyền mua vé.
- Không có hold cũ cho A12.

**Bước thực hiện:**
1. Đăng nhập H1 và giữ ghế A12.
2. Xác nhận lượt giữ H1 đã được server tạo và chưa hết hạn.
3. Đăng nhập H2 trong phiên độc lập.
4. Yêu cầu giữ ghế A12.
5. Kiểm tra phản hồi của H2 và trạng thái cuối của A12.

**Expected result:**
- H1 có một lượt giữ hợp lệ.
- H2 không nhận được lượt giữ thành công; phản hồi phù hợp với API/UI contract.
- A12 vẫn gắn với lượt giữ H1 và không có hai hold còn hiệu lực.
- Không phát sinh đơn hoặc side effect trái phép cho H2.

Mô tả này đủ rõ để tester khác chuẩn bị cùng điều kiện và đánh giá kết quả. Nếu cần kiểm tra race condition với hai request thực sự đồng thời, phải thiết kế một test riêng có cách đồng bộ request, không dùng tuần tự ở trên để suy ra tính đồng thời.

## 4. Chọn granularity: một ca nên kiểm tra một mục tiêu chính

**Granularity** là mức phân chia test thành các ca nhỏ hay lớn. Một test case nên có một mục tiêu chính và một kết luận có thể hiểu được. Điều này không có nghĩa chỉ được có một assertion; một mục tiêu có thể cần kiểm tra nhiều hậu quả liên quan.

### 4.1. Khi một test quá lớn

Ví dụ một test “Mua vé hoàn chỉnh” gồm:
- Đăng nhập.
- Tìm phim.
- Chọn rạp.
- Chọn suất.
- Chọn ghế.
- Áp dụng mã giảm giá.
- Thanh toán.
- Nhận email.
- Hủy vé.
- Hoàn tiền.
- Đối soát báo cáo.

Nếu fail ở bước hoàn tiền, không rõ các bước trước có đạt hay không; nếu dữ liệu không được reset, lần chạy sau có thể không tái hiện. Test cũng khó chạy độc lập và khó xác định phạm vi regression.

Có thể tách thành các ca:
- Tìm suất chiếu theo rạp/ngày.
- Giữ ghế còn trống.
- Từ chối giữ ghế đã bán.
- Áp dụng mã giảm giá hợp lệ.
- Thanh toán thành công và phát hành vé.
- Hủy vé theo chính sách.
- Hoàn tiền và đối soát.

Có thể vẫn giữ một kịch bản end-to-end để kiểm tra hành trình tổng thể, nhưng không dùng nó thay thế các test nhỏ ở ranh giới phù hợp.

### 4.2. Khi một test quá vụn

Nếu mỗi cú click có một test case riêng, bộ test có thể chứa hàng trăm ca nhỏ không cung cấp kết luận độc lập. Thay đổi UI nhẹ sẽ làm nhiều test lỗi thời dù hành vi nghiệp vụ không đổi.

Không cần tách:
- Mở trang đăng nhập.
- Nhập username.
- Nhập password.
- Nhấn nút đăng nhập.

thành bốn test case riêng nếu mục tiêu duy nhất là xác minh đăng nhập hợp lệ. Có thể mô tả các thao tác này trong một test case.

### 4.3. Quy tắc chọn ranh giới

Tách test khi:
- Mục tiêu hoặc requirement khác nhau.
- Expected result/oracle khác nhau.
- Tiền điều kiện hoặc quyền cần thiết khác đáng kể.
- Một nhánh có thể fail độc lập và cần báo cáo riêng.
- Rủi ro hoặc tần suất chạy khác nhau.
- Một ca cần chạy độc lập trong suite hoặc pipeline.

Gộp bước khi:
- Chúng chỉ là phương tiện để tạo điều kiện cho cùng một mục tiêu.
- Kết quả của chúng không cần báo cáo riêng.
- Việc tách làm tăng bảo trì nhưng không tăng khả năng chẩn đoán.
- Các bước có phụ thuộc chặt và cùng một oracle.

## 5. Tiền điều kiện phải mô tả trạng thái cần có

Tiền điều kiện (preconditions) xác định trạng thái phải tồn tại trước khi bắt đầu test. Nó giúp loại bỏ sự phụ thuộc vào trạng thái còn sót từ lần chạy trước.

### 5.1. Tiền điều kiện nên cụ thể

Tránh:
- “Người dùng đã sẵn sàng.”
- “Dữ liệu hợp lệ.”
- “Hệ thống hoạt động.”
- “Có ghế để đặt.”

Nên ghi:
- Tài khoản H1 tồn tại, đã xác minh email và có role CUSTOMER.
- Suất chiếu S-101 đang mở bán, thời điểm hiện tại nằm trong cửa sổ bán.
- Ghế A12 có trạng thái AVAILABLE.
- Không tồn tại hold còn hiệu lực cho A12.
- Payment sandbox có thể nhận giao dịch test.
- Build 2.8.1 đã triển khai trên staging.

### 5.2. Phân biệt tiền điều kiện và bước thực hiện

- **Tiền điều kiện:** trạng thái đã có trước khi test bắt đầu.
- **Bước thực hiện:** hành động tester thực hiện trong test.
- **Expected result:** trạng thái/hành vi cần có sau hành động.

Ví dụ:
- Preconditions: H1 đã đăng nhập và A12 đang AVAILABLE.
- Step: H1 gửi yêu cầu giữ A12.
- Expected: server tạo một hold cho H1, trả thời điểm hết hạn và cập nhật trạng thái ghế.

Không ghi “đăng nhập H1” ở cả precondition và step nếu điều đó gây mâu thuẫn. Nếu test cần kiểm tra đăng nhập, hãy để hành động trong step; nếu không, mô tả phiên đăng nhập đã được chuẩn bị.

### 5.3. Tiền điều kiện có thể được tạo bằng setup chung

Một suite có thể có fixture hoặc setup script dùng chung để tạo tài khoản, suất chiếu và dữ liệu. Test case vẫn phải nêu điều kiện mà setup bảo đảm, ví dụ “fixture HOLD-AVAILABLE đã tạo S-101/A12 ở trạng thái AVAILABLE”.

Không bắt buộc lặp toàn bộ câu lệnh SQL hoặc cách tạo tài khoản trong từng test nếu setup đã được quản lý, có version và có thể chạy lại. Nhưng không được chỉ ghi “dùng data mặc định” khi không ai biết mặc định đó là gì.

## 6. Dữ liệu kiểm thử phải đủ để tái tạo trạng thái

Dữ liệu thường quyết định test có tái hiện được hay không. “Dùng một tài khoản hợp lệ” chưa đủ nếu quyền, trạng thái, lịch sử hoặc quan hệ dữ liệu ảnh hưởng kết quả.

### 6.1. Mô tả dữ liệu theo thuộc tính quan trọng

| Thuộc tính | Ví dụ cần ghi |
|---|---|
| Định danh | customer H1, show S-101, seat A12 |
| Trạng thái | AVAILABLE, HELD, SOLD, EXPIRED |
| Quyền | CUSTOMER, BOX_OFFICE, ADMIN |
| Thời gian | T0, expiresAt, timezone và đồng hồ tham chiếu |
| Quan hệ | H1 sở hữu hold H-100; order O-200 liên kết payment P-300 |
| Giá trị biên | số vé tối đa, số tiền 0, thời điểm đúng hạn |
| Tính duy nhất | mã giao dịch hoặc idempotency key |
| Dữ liệu phụ thuộc | promotion, venue, showtime, inventory |

Không đưa mật khẩu, token, số thẻ hoặc dữ liệu cá nhân thật vào test case hay log chia sẻ. Dùng secret store và dữ liệu giả lập/được bảo vệ theo chính sách.

### 6.2. Giá trị cụ thể hay quy tắc tạo dữ liệu?

Có thể ghi giá trị cụ thể khi:
- Test cần tái hiện một lỗi cụ thể.
- Giá trị biên phải chính xác.
- Dữ liệu là fixture cố định, được quản lý.
- Expected result phụ thuộc trực tiếp vào giá trị đó.

Có thể ghi quy tắc tạo dữ liệu khi:
- Giá trị cụ thể không quan trọng.
- Hệ thống có factory/fixture ổn định.
- Dữ liệu sinh tự động nhưng cần bảo đảm thuộc tính.

Ví dụ: “tạo một tài khoản CUSTOMER chưa có đơn” có thể đủ nếu factory bảo đảm trạng thái này. Nhưng “gửi callback trùng” cần ghi cùng event ID/idempotency key và số lần gửi để tái hiện.

### 6.3. Trạng thái ban đầu và dọn dẹp

Mỗi test cần biết:
- Dữ liệu được tạo mới hay dùng chung?
- Có thể reset sau test không?
- Test có side effect như giữ ghế, tạo đơn hoặc gửi email?
- Có thể chạy song song mà không tranh chấp dữ liệu không?
- Cleanup thất bại sẽ ảnh hưởng test sau thế nào?

Test độc lập thường tốt hơn khi tự chuẩn bị dữ liệu hoặc dùng fixture được cô lập. Nếu test phụ thuộc test trước, phải ghi dependency và bảo đảm suite thực thi đúng thứ tự; tránh phụ thuộc ngầm.

## 7. Viết bước thực hiện rõ nhưng không biến thành kịch bản click máy móc

Bước test cần cho biết hành động hoặc sự kiện quan trọng để kích hoạt điều kiện. Mức mô tả phụ thuộc phương pháp và người thực hiện.

### 7.1. Bước tốt thường có động từ và đối tượng

Ví dụ:
- “Gửi yêu cầu giữ ghế A12 bằng tài khoản H1.”
- “Gửi lại callback với cùng event ID.”
- “Truy vấn trạng thái đơn O-200 qua API hỗ trợ.”
- “Dùng phím Tab di chuyển tới nút xác nhận và nhấn Enter.”

Tránh:
- “Làm như thường lệ.”
- “Kiểm tra hệ thống.”
- “Thực hiện thao tác cần thiết.”
- “Chạy test.”

### 7.2. Khi nào cần ghi từng bước chi tiết?

Ghi từng bước khi:
- Thứ tự ảnh hưởng kết quả.
- Có trạng thái hoặc thời điểm nhạy cảm.
- Người thực hiện ít quen thuộc với hệ thống.
- Test cần tái hiện defect hoặc thao tác rủi ro cao.
- Có nhiều lựa chọn tương tự dễ gây nhầm.
- Cần thu bằng chứng ở một bước cụ thể.

Có thể mô tả ở mức cao khi:
- Người thực hiện là chuyên gia có cùng quy trình chuẩn.
- Bước chỉ là điều hướng thông thường và không ảnh hưởng oracle.
- Procedure chuẩn đã được tham chiếu bằng ID/version.
- Test là exploratory và mục tiêu là quan sát cách người dùng tự khám phá.

### 7.3. Một bước nên có một hành động chính

Tránh bước kiểu:
> “Đăng nhập, tìm suất chiếu, chọn ghế, thanh toán, mở email và xác nhận vé.”

Nên tách thành các bước theo mốc có kết quả cần quan sát. Không cần tách từng click nhỏ, nhưng phải phân chia tại điểm trạng thái thay đổi hoặc bằng chứng quan trọng.

### 7.4. Ghi rõ thời gian và đồng bộ khi chúng quan trọng

Với test timeout/concurrency:
- Dùng đồng hồ server hoặc test clock đã thống nhất.
- Nêu mốc T0 và khoảng chờ.
- Ghi request/event ID.
- Nêu cách gửi đồng thời hoặc thứ tự request.
- Ghi tiêu chí khi timestamp bằng đúng ngưỡng.
- Không dựa vào “đợi một lúc” nếu thời gian ảnh hưởng kết quả.

Ví dụ “đợi 8 phút” có thể không đủ nếu test phụ thuộc thời điểm bắt đầu và sai số scheduler. Nên dùng test clock/fixture nếu hệ thống hỗ trợ, hoặc ghi rõ mốc bắt đầu, thời điểm quan sát và tolerance.

## 8. Expected result và test oracle phải kiểm chứng được

Expected result là kết quả mong đợi. **Test oracle** là căn cứ hoặc cơ chế để quyết định actual result có đúng không.

### 8.1. Expected result mơ hồ

Không nên:
- “Hiển thị thành công.”
- “Không xảy ra lỗi.”
- “Dữ liệu đúng.”
- “Hệ thống phản hồi bình thường.”

Nên:
- “API trả status 409 theo contract khi ghế đang được giữ.”
- “Không tạo hold thứ hai; database chỉ có một hold còn hiệu lực cho seat A12.”
- “Order O-200 giữ trạng thái PENDING cho đến khi nhận kết quả thanh toán hợp lệ.”
- “Người dùng nhìn thấy thông báo ‘Đang xử lý thanh toán’ và có đường tra cứu trạng thái.”

### 8.2. Expected result theo từng bước hay cuối test?

Ghi kết quả tại từng bước khi:
- Bước đó là checkpoint quan trọng.
- Failure ở bước nào giúp khoanh vùng.
- Trạng thái trung gian cần được xác minh.
- Bước sau có thể che mất lỗi trước đó.

Ghi kết quả cuối khi:
- Các bước trước chỉ là setup.
- Chỉ có một oracle tổng hợp có ý nghĩa.
- Không cần kết luận riêng cho từng hành động.

Thực tế có thể kết hợp cả hai: checkpoint cho trạng thái giữ ghế, sau đó expected cuối cho dữ liệu và hành trình.

### 8.3. Chọn oracle phù hợp

| Loại hành vi | Oracle có thể dùng |
|---|---|
| API | Contract, HTTP status, response schema và headers. |
| Dữ liệu | Constraint, trạng thái bản ghi, quan hệ và invariant. |
| UI | Nội dung, trạng thái điều khiển, focus và thông báo. |
| Thanh toán | Payment reference, số tiền, trạng thái provider và đối soát. |
| Thời gian | Clock nguồn, timestamp, timezone và tolerance đã định. |
| Hiệu năng | Ngưỡng latency/throughput, percentile, tải và thời lượng. |
| Nghiệp vụ | Acceptance criteria, policy và quy tắc đã được chủ sở hữu duyệt. |

Không dùng một response code làm oracle duy nhất nếu failure có thể để lại side effect sai trong database hoặc hệ thống bên ngoài.

## 9. Môi trường và dependency phải được ghi ở đúng mức

Không phải test nào cũng cần ghi mọi chi tiết máy chủ. Nhưng phải ghi điều kiện có thể làm kết quả khác nhau.

### 9.1. Thông tin môi trường thường quan trọng

- Build/version/commit.
- Environment và cấu hình/feature flag.
- Browser/OS/device khi kiểm tra UI.
- API version hoặc contract.
- Database/schema và trạng thái migration.
- Dependency/sandbox/mock.
- Locale, timezone và clock.
- Quyền tài khoản.
- Network, concurrency hoặc mức tải nếu liên quan.

### 9.2. Dùng tham chiếu thay cho sao chép dài

Nếu môi trường được quản lý tập trung, test có thể ghi:
- Environment profile: STAGING-VN-02, version 4.
- Data fixture: HOLD-AVAILABLE-v3.
- Setup procedure: SETUP-BOOKING-01.
- Contract: PAYMENT-CALLBACK-v2.

Điều kiện là các tham chiếu phải tồn tại, được version hóa và người thực hiện có quyền truy cập. Một liên kết hỏng hoặc tài liệu thay đổi không có lịch sử làm test mất khả năng tái hiện.

### 9.3. Phân biệt điều kiện cần và thông tin chỉ để tham khảo

Không đưa mọi thông tin môi trường vào precondition nếu nó không ảnh hưởng kết quả. Ví dụ màu theme không quan trọng cho API concurrency test; nhưng browser/zoom rất quan trọng cho accessibility test.

Ghi đủ để giải thích kết quả và tái hiện, không cần biến test case thành bản kiểm kê toàn bộ hạ tầng.

## 10. Tính xác định, tính độc lập và khả năng lặp lại

Một test có thể được viết rất chi tiết nhưng vẫn không tái hiện được nếu phụ thuộc vào yếu tố không kiểm soát.

### 10.1. Những nguồn gây không xác định

- Thời gian thực và timezone.
- Random data hoặc thứ tự dữ liệu.
- Request đồng thời và race condition.
- Mạng, queue và dịch vụ bên ngoài.
- Retry tự động.
- Dữ liệu dùng chung giữa test.
- Cache hoặc trạng thái còn sót.
- Scheduler/background job.
- Tài nguyên môi trường và tải thay đổi.

### 10.2. Cách kiểm soát

- Dùng seed cố định cho random khi cần tái hiện.
- Dùng test clock hoặc clock injection cho logic thời gian.
- Tạo fixture riêng, có reset và cleanup.
- Dùng correlation ID và event ID để theo dõi.
- Đồng bộ concurrency bằng barrier/latch hoặc cơ chế phù hợp.
- Mock/stub dependency khi mục tiêu không phải kiểm tra tích hợp thật.
- Khi cần kiểm tra dependency thật, ghi phiên bản và điều kiện dịch vụ.
- Không dùng sleep cố định nếu có thể chờ điều kiện quan sát được.
- Ghi retry count và lần chạy gốc, không chỉ lần chạy cuối.

### 10.3. Độc lập giữa các test

Một test độc lập:
- Có thể chạy riêng hoặc trong suite mà không cần test khác tạo dữ liệu ngầm.
- Không phụ thuộc thứ tự nếu không khai báo.
- Không làm hỏng dữ liệu khiến test kế tiếp sai.
- Có thể chạy lại mà không tạo side effect không kiểm soát.

Nếu cần dependency, mô tả rõ:
- Test/setup nào phải chạy trước?
- Dữ liệu hoặc artifact nào được tạo?
- Cách xác nhận setup thành công?
- Cách cleanup và phục hồi khi bước giữa fail?

## 11. Mức chi tiết khác nhau giữa manual test và automated test

Mục tiêu là cùng một hành vi và oracle có thể được hiểu nhất quán; cách diễn đạt có thể khác theo phương pháp.

### 11.1. Manual test

Nên ghi:
- Vai trò và tài khoản.
- Màn hình/điều kiện bắt đầu.
- Hành động quan trọng.
- Cách nhận biết trạng thái.
- Expected result.
- Cách thu bằng chứng và reset dữ liệu.

Có thể tham chiếu procedure chuẩn cho các thao tác đăng nhập/điều hướng phổ biến nếu procedure đó ổn định.

### 11.2. Automated test

Ngoài mục tiêu và expected result, cần xác định:
- Fixture/setup và teardown.
- Selector/API/client hoặc abstraction được dùng.
- Test data/parameter.
- Wait condition và timeout.
- Assertion/checkpoint.
- Dependency/mock.
- Cách thu log, screenshot, trace hoặc report khi fail.
- Retry policy và cách phân biệt flaky với failure thật.

Ví dụ, không nên mô tả automation chỉ là “chạy script booking_test.py”. Cần ghi script kiểm tra điều gì, data fixture nào, oracle nào và kết quả được lưu ở đâu.

### 11.3. Manual và automation có thể dùng chung test case

Nếu mục tiêu, precondition và oracle giống nhau, hai phương pháp có thể cùng tham chiếu một test case ID, với procedure/implementation riêng. Nếu automation chỉ kiểm tra API còn manual kiểm tra hành trình UI, phạm vi và bằng chứng khác nhau; cần mô tả hoặc tách test rõ ràng.

## 12. Ví dụ hoàn chỉnh: callback thanh toán được gửi lặp

### 12.1. Mục tiêu

Xác minh callback có cùng event ID được xử lý idempotent, không tạo giao dịch hoặc vé trùng.

### 12.2. Test case ở mức vừa đủ

**ID:** TC-PAY-021  
**Tên:** Không tạo giao dịch hoặc vé trùng khi callback thanh toán được gửi lặp  
**Mục tiêu:** Xác minh xử lý callback lặp theo hợp đồng payment integration.  
**Liên kết:** REQ-PAY-03; RISK-PAY-02.  
**Cấp độ/loại:** Integration; functional, idempotency.

**Tiền điều kiện:**
- Build có payment callback handler phiên bản đã ghi trong execution.
- Payment sandbox/test provider sẵn sàng.
- Order O-200 đang ở trạng thái PENDING.
- Chưa có payment record thành công cho O-200.
- Event ID EVT-9001 và payment reference PAY-7001 được dành riêng cho test.
- Callback được ký/xác thực theo contract test.
- Dữ liệu được cô lập, không dùng chung với test khác.

**Dữ liệu:**
- orderId: O-200.
- eventId: EVT-9001.
- paymentReference: PAY-7001.
- amount: 250000 VND.
- currency: VND.
- eventType: PAYMENT_SUCCEEDED.

**Bước thực hiện:**
1. Gửi callback hợp lệ với EVT-9001 cho O-200.
2. Chờ điều kiện xử lý hoàn tất theo cơ chế đồng bộ/quan sát được của hệ thống.
3. Ghi response và trạng thái order/payment/ticket.
4. Gửi lại đúng callback với cùng EVT-9001 và payload.
5. Chờ xử lý hoàn tất và truy vấn lại trạng thái.
6. Đối chiếu số bản ghi payment, order và ticket liên quan.

**Expected result:**
- Callback đầu tiên được xử lý theo contract; order chuyển sang trạng thái đã thanh toán.
- Callback lặp được xử lý idempotent; không tạo payment record hoặc ticket thứ hai.
- Order vẫn có một kết quả thanh toán hợp lệ.
- Tổng tiền và currency không thay đổi ngoài quy tắc đã duyệt.
- Response cho callback lặp tuân theo contract.
- Log/trace cho phép nhận diện cùng event ID mà không làm lộ dữ liệu nhạy cảm.

**Oracle/evidence:**
- Payment callback contract.
- Order/payment/ticket state và ràng buộc dữ liệu.
- Event ID, payment reference, correlation ID.
- Response/log đã bảo vệ thông tin nhạy cảm.

**Điều kiện cleanup:**
- Hủy hoặc đánh dấu dữ liệu test theo quy trình sandbox.
- Không xóa log cần thiết cho audit.
- Reset fixture trước lần chạy tiếp theo.

### 12.3. Vì sao chi tiết này là vừa đủ?

Test đã nêu:
- Mục tiêu và rủi ro.
- Trạng thái ban đầu.
- Dữ liệu nhận diện.
- Hành động có thứ tự.
- Điểm chờ để tránh race do test quan sát quá sớm.
- Expected result ở API và dữ liệu.
- Oracle và bằng chứng.
- Cleanup.

Không cần mô tả cách mở từng menu trong công cụ gửi callback nếu công cụ đó có procedure chuẩn được tham chiếu. Nếu kiểm tra race condition, cần test riêng gửi callback đồng thời hoặc lặp nhiều lần theo cách có thể đồng bộ.

## 13. Ví dụ khác: kiểm tra giữ ghế hết hạn

**Mục tiêu:** ghế được giải phóng sau khi lượt giữ hết hạn theo quy tắc server.

**Tiền điều kiện:**
- Test clock hoặc cơ chế điều khiển thời gian đã được cấu hình.
- Suất S-101 đang mở bán.
- A12 đang được H1 giữ.
- expiresAt được xác định theo server clock.
- Scheduler/expiry worker hoạt động trong môi trường test.

**Bước:**
1. Xác nhận hold H-100 có expiresAt là T0 + 8 phút.
2. Đặt test clock trước thời điểm hết hạn một khoảng đã định.
3. Kiểm tra A12 vẫn được giữ.
4. Đưa clock qua mốc hết hạn theo cơ chế test.
5. Chờ điều kiện expiry worker xử lý, không chỉ chờ một khoảng sleep tùy ý.
6. Truy vấn trạng thái hold và seat.
7. Yêu cầu H2 giữ A12.

**Expected result:**
- Trước mốc hết hạn, H1 vẫn có hold hợp lệ.
- Sau khi xử lý hết hạn, hold H-100 chuyển trạng thái phù hợp.
- A12 trở lại trạng thái có thể giữ theo quy tắc.
- H2 có thể giữ ghế nếu không có điều kiện khác ngăn cản.
- Không có hai hold còn hiệu lực.

Test cần nêu rõ mốc “đúng bằng thời hạn” được xử lý theo chính sách nào. Nếu requirement chưa quy định, phải làm rõ trước khi chốt expected result.

## 14. Điều chỉnh mức chi tiết theo rủi ro và người thực hiện

Không có một độ dài chuẩn cho mọi test case.

| Bối cảnh | Mức chi tiết nên có | Lý do |
|---|---|---|
| Test smoke đơn giản | Mục tiêu, build/môi trường, bước ngắn và expected result. | Hành vi ít nhánh, cần phản hồi nhanh. |
| Test nghiệp vụ nhiều trạng thái | Preconditions, data, steps/checkpoint và oracle cụ thể. | Dễ hiểu sai trạng thái hoặc điều kiện. |
| Test concurrency/payment/security | Request/event ID, thời điểm, role, dependency, trạng thái dữ liệu và bằng chứng. | Failure khó tái hiện, tác động cao. |
| Test exploratory | Charter, mục tiêu, giới hạn, dữ liệu, ghi chú quan sát và session evidence. | Không thể liệt kê trước mọi bước. |
| Test automation | Fixture, setup/teardown, parameter, wait, assertion, dependency và artifact. | Cần chạy ổn định và chẩn đoán khi fail. |
| Test UAT/usability | Vai trò, nhiệm vụ trung lập, điều kiện, tiêu chí quan sát và cách ghi nhận. | Cần tránh dẫn dắt người tham gia. |

### 14.1. Rủi ro càng cao, mô tả càng cần chặt chẽ

Với luồng thanh toán, quyền truy cập, dữ liệu cá nhân, concurrency và migration:
- Nêu rõ trạng thái ban đầu.
- Ghi chính xác dữ liệu và định danh.
- Xác định oracle ở nhiều lớp nếu cần.
- Ghi điều kiện thời gian và dependency.
- Nêu side effect và cleanup.
- Lưu evidence có thể phục vụ điều tra.

Với test hiển thị ít rủi ro, có thể dùng bước ngắn hơn, nhưng expected result vẫn cần rõ.

### 14.2. Kinh nghiệm người thực hiện không thay thế nội dung test

Một chuyên gia có thể tự suy ra nhiều điều, nhưng test case không nên phụ thuộc vào việc chỉ một người hiểu. Nếu cần kỹ năng chuyên môn, hãy ghi:
- Kỹ năng hoặc quyền cần có.
- Procedure/standard được tham chiếu.
- Công cụ hoặc môi trường chuyên biệt.
- Cách xác nhận setup và expected result.

Điều này giúp người khác có cùng năng lực thực hiện mà không phải hỏi người viết.

## 15. Dùng tham chiếu và abstraction mà không làm mất khả năng tái hiện

Có thể tái sử dụng:
- Setup procedure.
- Fixture/data factory.
- Test helper.
- API contract.
- Environment profile.
- Chuẩn thao tác chung.
- Bước xác thực danh tính hoặc cấp quyền.

Nhưng tham chiếu phải đủ chính xác để tìm và biết phiên bản.

### 15.1. Tham chiếu tốt

> “Tạo trạng thái ban đầu bằng fixture HOLD-AVAILABLE-v3 theo setup procedure SETUP-BOOKING-01 phiên bản 2. Sau setup, xác minh S-101/A12 có trạng thái AVAILABLE.”

Tham chiếu này có ID, version và bước xác nhận kết quả setup.

### 15.2. Tham chiếu yếu

> “Dùng dữ liệu chuẩn.”  
> “Thực hiện theo quy trình chung.”  
> “Dùng môi trường như mọi khi.”

Không có tên/version/đường dẫn hoặc owner, những cụm từ này phụ thuộc trí nhớ và thói quen từng nhóm.

### 15.3. Abstraction có lợi khi

- Một thao tác lặp lại ở nhiều test.
- Có helper/fixture được bảo trì tập trung.
- Chi tiết triển khai thay đổi thường xuyên nhưng hợp đồng sử dụng ổn định.
- Người đọc vẫn biết điều kiện và kết quả cần xác minh.

Abstraction có hại khi che mất hành động quan trọng hoặc khiến test không thể hiểu độc lập. Hãy ghi phần khác biệt của test tại chỗ và tham chiếu phần setup chung.

## 16. Tái hiện defect và ghi nhận actual result

Test case được viết tốt giúp tái hiện failure; defect report cần bổ sung thông tin của lần chạy thực tế.

### 16.1. Tách test definition và execution evidence

**Test definition** mô tả điều kiện và kết quả mong đợi ổn định.

**Execution evidence** ghi:
- Test case ID và version.
- Execution/run ID.
- Build/commit và environment.
- Data/fixture thực tế.
- Người hoặc automation thực hiện.
- Thời điểm, timezone và correlation ID.
- Actual result, status và artifact.
- Defect liên quan.

Không sửa test definition để biến actual result của lần chạy thành expected result. Nếu requirement thay đổi, cập nhật test có review và giữ lịch sử.

### 16.2. Khi test không tái hiện được

Nếu lần chạy sau không tái hiện:
- So sánh build và cấu hình.
- So sánh data và trạng thái ban đầu.
- So sánh timestamp/timezone và dependency.
- Kiểm tra retry, queue và concurrency.
- Xem log/trace của lần failure ban đầu.
- Xác định test có vô tình dựa vào trạng thái cũ hay không.

Không vội đóng defect chỉ vì “không tái hiện được” trên môi trường khác. Ghi rõ khác biệt và mức tin cậy của kết luận.

### 16.3. Mẫu evidence tối thiểu

~~~text
TEST CASE ID / VERSION:
EXECUTION ID:
BUILD / COMMIT:
ENVIRONMENT / CONFIG:
DATA / FIXTURE:
PRECONDITION VERIFIED:
STEPS EXECUTED:
EXPECTED:
ACTUAL:
RESULT: PASS / FAIL / BLOCKED / NOT RUN
LOG / TRACE / SCREENSHOT / REQUEST ID:
DEFECT LINK:
LIMITATIONS / NOTES:
~~~

Bằng chứng phải tuân thủ chính sách dữ liệu. Che hoặc loại bỏ token, secret, thông tin thẻ và dữ liệu cá nhân không cần thiết.

## 17. Review một test case trước khi đưa vào sử dụng

Một reviewer không chỉ sửa chính tả. Họ đánh giá khả năng thực thi, kết luận và bảo trì.

### 17.1. Các câu hỏi review

- Mục tiêu có một trọng tâm đủ rõ?
- Test basis và requirement/risk liên quan có được nêu?
- Preconditions mô tả trạng thái, không lẫn với hành động?
- Dữ liệu có thể tạo lại và cô lập?
- Steps có thứ tự và động từ cụ thể?
- Expected result có thể quan sát/đối chiếu?
- Oracle có căn cứ được chấp thuận?
- Có bước nào thừa hoặc thiếu?
- Dependency và thời gian có được kiểm soát?
- Người khác có thể thực hiện mà không hỏi người viết?
- Có thể xác định chính xác failure ở bước nào?
- Test có trùng với ca khác hoặc gom nhiều mục tiêu?
- Cleanup và side effect đã rõ?
- Mức chi tiết có tương xứng với rủi ro?

### 17.2. Thử nghiệm “người đọc độc lập”

Một cách review hữu ích:
1. Chọn một người có kỹ năng tương đương nhưng chưa viết test.
2. Đưa test case và các tài liệu tham chiếu được nêu.
3. Không giải thích miệng thêm.
4. Quan sát điểm người đó phải đoán hoặc hỏi.
5. Đối chiếu cách thực hiện và kết luận với ý định của tác giả.
6. Sửa mô tả tại những chỗ tạo ra nhiều cách hiểu.

Nếu người đọc không thể thực hiện vì thiếu quyền hoặc môi trường, ghi đó là dependency/setup issue; không kết luận test case đã đủ rõ.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ ghi mục tiêu chung | Người khác không biết điều kiện và cách đánh giá. | Ghi precondition, data, steps và expected result. |
| Ghi mọi cú click | Test dài, dễ lỗi thời, che mất mục tiêu. | Ghi thao tác làm thay đổi trạng thái hoặc ảnh hưởng oracle. |
| Gộp quá nhiều hành vi | Failure khó khoanh vùng, kết quả khó diễn giải. | Chia theo mục tiêu và oracle độc lập. |
| Tách từng thao tác nhỏ thành test riêng | Bộ test vụn, tăng bảo trì mà không tăng coverage. | Gộp các bước phục vụ cùng một mục tiêu. |
| Dùng “dữ liệu hợp lệ” | Không tái tạo được trạng thái. | Nêu fixture, thuộc tính, role và trạng thái quan trọng. |
| Dùng “kết quả đúng” | Không có căn cứ pass/fail. | Nêu expected result và oracle cụ thể. |
| Dựa vào dữ liệu còn sót | Kết quả phụ thuộc thứ tự chạy. | Setup/cleanup và cô lập dữ liệu. |
| Dùng sleep tùy ý cho test thời gian | Flaky và chậm. | Dùng clock/test hook hoặc chờ điều kiện quan sát được. |
| Không ghi build/môi trường | Không giải thích được khác biệt kết quả. | Lưu execution context riêng. |
| Tham chiếu tài liệu không version | Quy trình thay đổi làm test mất ý nghĩa. | Dùng ID/version và kiểm tra tham chiếu. |
| Chỉ người viết mới hiểu test | Test không thể chuyển giao. | Thực hiện independent reader review. |

## 19. Bài tập thực hành

### Tình huống

Một test case hiện tại được ghi như sau:

> “Đăng nhập, chọn ghế, thanh toán, kiểm tra vé. Kết quả đúng.”

Nhóm phát hiện đôi khi khách bị thu tiền nhưng không có vé. Không ai tái hiện được vì tài khoản, suất chiếu và callback dùng chung giữa các lần chạy.

**Yêu cầu:**

1. Chỉ ra các thông tin còn thiếu.
2. Tách mục tiêu test nếu cần.
3. Viết lại một test case ở mức vừa đủ cho callback thanh toán thành công.
4. Nêu expected result và oracle ở API, dữ liệu và ticket.
5. Xác định dữ liệu/fixture và cleanup để test có thể lặp.
6. Nêu thông tin execution cần lưu khi test fail.

### Gợi ý lời giải

Một test case có thể tập trung vào “phát hành đúng một vé sau callback thanh toán thành công”.

**Preconditions:**
- Order O-501 ở trạng thái PENDING.
- Chưa có payment thành công hoặc ticket cho O-501.
- Callback test provider được xác thực.
- Payment reference PAY-501 dành riêng cho lần chạy.
- Build, environment và fixture được ghi.

**Steps:**
1. Gửi callback PAYMENT_SUCCEEDED cho O-501 với reference PAY-501 và amount theo order.
2. Chờ handler hoàn tất theo điều kiện quan sát được.
3. Truy vấn order/payment/ticket.
4. Gửi lại callback cùng event ID nếu mục tiêu bao gồm idempotency.
5. Đối chiếu trạng thái và số lượng bản ghi.

**Expected:**
- Order có trạng thái thanh toán thành công theo state model.
- Có đúng một payment record hợp lệ.
- Có đúng một ticket được phát hành.
- Amount/currency khớp order và contract.
- Callback lặp không tạo record/ticket trùng nếu được kiểm tra.
- Event ID/correlation ID có thể truy vết.

**Cleanup:** đánh dấu hoặc xóa dữ liệu sandbox theo quy trình, giữ evidence cần thiết, reset fixture để lần chạy kế tiếp độc lập.

Nếu mục tiêu chỉ kiểm tra callback thành công, tách test idempotency thành ca riêng. Nếu mục tiêu là toàn bộ hành trình mua vé, giữ một E2E test nhưng vẫn duy trì test tích hợp nhỏ để khoanh vùng lỗi.

## 20. Checklist mức chi tiết và khả năng tái hiện

### Mục tiêu và phạm vi
- [ ] Mục tiêu chính được diễn đạt rõ?
- [ ] Test basis/requirement/risk được liên kết?
- [ ] Granularity phù hợp, không quá lớn hoặc quá vụn?
- [ ] Người thực hiện biết kết quả nào cần kết luận?

### Điều kiện và dữ liệu
- [ ] Preconditions mô tả trạng thái ban đầu?
- [ ] Tài khoản, role, data và dependency đủ cụ thể?
- [ ] Fixture/setup có ID/version và cách xác nhận?
- [ ] Timezone, clock, concurrency và random được kiểm soát khi cần?
- [ ] Cleanup và side effect đã rõ?

### Thực hiện và đánh giá
- [ ] Steps có động từ, thứ tự và checkpoint cần thiết?
- [ ] Không có chi tiết cơ học không tạo thêm giá trị?
- [ ] Expected result có thể quan sát?
- [ ] Oracle có nguồn và cách đối chiếu?
- [ ] API, UI, dữ liệu hoặc side effect được kiểm tra đúng mức rủi ro?
- [ ] Build, environment và execution ID được lưu?

### Bảo trì và chuyển giao
- [ ] Người có kỹ năng tương đương có thể chạy mà không hỏi tác giả?
- [ ] Tham chiếu procedure/fixture có version và truy cập được?
- [ ] Test độc lập hoặc dependency được khai báo?
- [ ] Evidence đủ để điều tra khi fail?
- [ ] Test đã được review và có owner bảo trì?

## 21. Ghi nhớ

**Độ chi tiết tốt không được đo bằng số dòng.** Nó được đo bằng khả năng người khác hiểu mục tiêu, dựng đúng trạng thái, thực hiện nhất quán, quan sát expected result và giải thích kết luận. Ghi rõ những điều có thể làm thay đổi kết quả: preconditions, dữ liệu, quyền, thứ tự, thời gian, dependency, oracle và môi trường. Dùng setup/fixture/procedure có quản lý để tránh lặp chi tiết không cần thiết.

Một test case quá mơ hồ buộc người thực hiện phải đoán; một test case quá vụn làm tăng chi phí bảo trì; một test case vừa đủ cho phép chuyển giao, tái hiện và chẩn đoán. Hãy điều chỉnh mức chi tiết theo rủi ro, độ phức tạp và người sử dụng test, rồi kiểm tra bằng một người đọc độc lập.

Trước khi đưa test vào suite, hãy hỏi: **“Một người khác có thể bắt đầu từ cùng điều kiện, làm đúng các bước quan trọng, đối chiếu cùng oracle và đi đến kết luận có thể giải thích được không?”**
