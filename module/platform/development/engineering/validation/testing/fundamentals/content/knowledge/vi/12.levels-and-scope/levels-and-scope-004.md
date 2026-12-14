# Kiểm thử hệ thống đối với hành vi của một sản phẩm hoàn chỉnh

Một ứng dụng đặt vé có thể có từng thành phần hoạt động tốt: dịch vụ tìm chuyến trả đúng danh sách, dịch vụ inventory giữ ghế, dịch vụ thanh toán ghi nhận giao dịch và dịch vụ thông báo gửi email. Tuy nhiên, khi khách thực hiện toàn bộ hành trình từ tìm chuyến đến nhận vé, hệ thống vẫn có thể thất bại: ghế đã hết hạn giữ nhưng vẫn được xác nhận, thanh toán thành công mà đơn hàng không cập nhật, email hiển thị sai giờ khởi hành hoặc khách xem được vé của tài khoản khác.

Những sai lệch này cần được đánh giá ở **cấp độ hệ thống (system testing)**. System testing kiểm tra một hệ thống đã tích hợp như một tổng thể, trong môi trường xác định, để đánh giá hệ thống có đáp ứng các yêu cầu chức năng và phi chức năng hay không. Trọng tâm là hành vi và thuộc tính của sản phẩm hoàn chỉnh trong phạm vi đã xác định, bao gồm tương tác giữa các thành phần và các luồng sử dụng quan trọng.

Bài học thuộc chương **Cấp độ và phạm vi** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Người học sẽ phân biệt system testing với các cấp độ khác, xác định phạm vi và test basis, thiết kế kịch bản dựa trên rủi ro, chuẩn bị môi trường/dữ liệu, kiểm tra chức năng và phi chức năng, ghi bằng chứng và đánh giá mức sẵn sàng của hệ thống.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Định nghĩa system testing và giải thích mục tiêu kiểm tra một sản phẩm tích hợp như một tổng thể.
2. Phân biệt system testing với component/unit testing, integration testing và acceptance testing.
3. Xác định test basis, phạm vi, ngoài phạm vi, giả định, phụ thuộc và môi trường cho system test.
4. Chọn test condition và test scenario theo yêu cầu, hành trình người dùng và rủi ro.
5. Thiết kế test case bao gồm tiền điều kiện, dữ liệu, bước, expected result và bằng chứng.
6. Lập kế hoạch kiểm thử chức năng và phi chức năng ở cấp hệ thống.
7. Chuẩn bị dữ liệu, cấu hình và môi trường đủ đại diện cho mục tiêu kiểm thử.
8. Phân loại kết quả, báo cáo defect, đánh giá bao phủ và trình bày rủi ro còn lại trước quyết định phát hành.

## 2. System testing là gì?

**System testing (kiểm thử hệ thống)** là cấp độ kiểm thử đánh giá một hệ thống tích hợp hoàn chỉnh so với các yêu cầu hệ thống đã xác định. Tùy phạm vi sản phẩm, hệ thống có thể bao gồm ứng dụng, dịch vụ, cơ sở dữ liệu, giao diện người dùng, cấu hình, hàng đợi, tích hợp với dịch vụ ngoài và các thành phần vận hành cần thiết.

System testing trả lời các câu hỏi như:

- Người dùng có hoàn thành được các luồng chức năng chính không?
- Các quy tắc nghiệp vụ có được thực thi nhất quán xuyên suốt hệ thống không?
- Dữ liệu có được truyền, lưu, hiển thị và cập nhật đúng qua các thành phần không?
- Hệ thống có đáp ứng yêu cầu hiệu năng, bảo mật, khả dụng, tương thích và phục hồi không?
- Khi có lỗi mạng, timeout, dữ liệu bất thường hoặc thao tác lặp, hệ thống phản ứng thế nào?
- Sản phẩm có đủ bằng chứng để chuyển sang đánh giá chấp nhận hoặc bước phát hành tiếp theo không?

System testing thường được thực hiện sau khi các thành phần cần thiết đã được tích hợp và có một bản build có thể triển khai. Nó có thể được lặp lại trong nhiều vòng phát triển, không nhất thiết chỉ diễn ra một lần ở cuối dự án.

### 2.1. Đối tượng kiểm thử ở cấp hệ thống

Tùy kiến trúc và phạm vi, đối tượng có thể gồm:

- Ứng dụng web, mobile, desktop hoặc thiết bị nhúng.
- Backend, API gateway, dịch vụ nghiệp vụ và cơ sở dữ liệu.
- Tích hợp với cổng thanh toán, email, SMS, bản đồ hoặc hệ thống đối tác.
- Hàng đợi, bộ lập lịch, cache, lưu trữ tệp và cơ chế đồng bộ.
- Cấu hình, phân quyền, feature flag và quy trình triển khai.
- Luồng nghiệp vụ xuyên nhiều thành phần từ đầu đến kết quả cuối.

Không phải mọi phụ thuộc bên ngoài đều cần được đưa vào mỗi lần system test. Có thể dùng sandbox hoặc dịch vụ mô phỏng để kiểm soát điều kiện, nhưng cần ghi rõ giới hạn: một kiểm thử với stub không chứng minh tích hợp production của đối tác hoạt động đúng.

### 2.2. Mục tiêu chính

System testing hướng tới việc đánh giá:

1. **Tính đầy đủ của chức năng:** hệ thống thực hiện được các chức năng theo yêu cầu.
2. **Tính đúng xuyên suốt:** dữ liệu và trạng thái nhất quán giữa các thành phần.
3. **Tính phù hợp của giao diện:** người dùng và hệ thống bên ngoài trao đổi đúng hợp đồng.
4. **Thuộc tính chất lượng:** hiệu năng, bảo mật, khả năng sử dụng, tương thích, độ tin cậy và phục hồi theo yêu cầu.
5. **Hành vi trong điều kiện lỗi:** hệ thống xử lý ngoại lệ, timeout, retry, tải và trạng thái không mong đợi.
6. **Mức sẵn sàng:** cung cấp bằng chứng cho quyết định chuyển sang acceptance test, release hoặc bước tiếp theo.

System test không chứng minh hệ thống không còn lỗi. Nó cho biết những gì đã được kiểm tra trong phạm vi, dữ liệu và môi trường đã ghi nhận.

## 3. Phân biệt system testing với các cấp độ khác

Các cấp độ kiểm thử khác nhau về đối tượng, mục tiêu và loại vấn đề thường được phát hiện. Chúng bổ sung cho nhau.

| Cấp độ | Đối tượng | Mục tiêu điển hình | Ví dụ |
|---|---|---|---|
| **Component/Unit testing** | Hàm, lớp hoặc thành phần riêng | Kiểm tra logic nội bộ trong phạm vi nhỏ | Tính khoản giảm giá 10% |
| **Integration testing** | Giao tiếp giữa hai hoặc nhiều thành phần | Kiểm tra contract, dữ liệu, trạng thái và tương tác | Booking gọi inventory và payment |
| **System testing** | Hệ thống tích hợp hoàn chỉnh trong phạm vi xác định | Đánh giá hành vi và thuộc tính của toàn hệ thống so với yêu cầu hệ thống | Khách tìm chuyến, chọn ghế, thanh toán và nhận vé |
| **Acceptance testing** | Sản phẩm/giải pháp theo tiêu chí chấp nhận và nhu cầu của bên liên quan | Đánh giá mức đáp ứng mục đích sử dụng hoặc điều kiện nghiệm thu | Nhân viên nghiệp vụ và khách đại diện xác nhận quy trình bán vé |

### 3.1. System testing và integration testing

Integration testing tập trung vào tương tác giữa các thành phần hoặc hệ thống. Ví dụ, kiểm tra dịch vụ booking gửi đúng request sang inventory, xử lý response và cập nhật trạng thái.

System testing nhìn rộng hơn: một hành trình hoàn chỉnh có vận hành đúng từ góc nhìn hệ thống hay không. Nó có thể bao gồm kiểm tra các tích hợp, nhưng câu hỏi trọng tâm là hệ thống tổng thể đáp ứng yêu cầu nào.

Một lỗi có thể xuất hiện ở cả hai cấp độ. Chẳng hạn payment callback không cập nhật booking có thể được phát hiện bằng integration test giữa payment và booking; system test luồng mua vé cũng có thể phát hiện cùng sai lệch khi khách không nhận được vé. Việc ghi nhận cấp độ phát hiện giúp phân tích vị trí và phạm vi ảnh hưởng.

### 3.2. System testing và end-to-end testing

End-to-end (E2E) mô tả việc kiểm tra một luồng xuyên qua các thành phần từ điểm bắt đầu đến kết quả cuối. E2E thường là một cách thiết kế/kỹ thuật được dùng trong system testing, nhưng phạm vi của hai thuật ngữ không luôn đồng nhất.

- Một system test có thể kiểm tra thuộc tính hệ thống tại một giao diện hoặc một phần chức năng mà không chạy toàn bộ hành trình.
- Một E2E test thường tập trung vào luồng người dùng hoặc giao dịch xuyên nhiều thành phần.
- Một E2E test qua hệ thống ngoài có thể thuộc phạm vi system test hoặc acceptance test tùy mục tiêu, test basis và người đánh giá.

Điều quan trọng là mô tả **phạm vi hệ thống và ranh giới kiểm thử**, không chỉ gắn nhãn E2E.

### 3.3. System testing và acceptance testing

System testing thường được nhóm phát triển/kiểm thử thực hiện dựa trên yêu cầu hệ thống. Acceptance testing đánh giá sản phẩm theo tiêu chí chấp nhận, nhu cầu nghiệp vụ hoặc điều kiện hợp đồng; người dùng, product owner hay chuyên gia nghiệp vụ có thể tham gia.

Một hệ thống có thể pass system test nhưng chưa được chấp nhận nếu trải nghiệm không phù hợp hoặc tiêu chí nghiệp vụ chưa đạt. Ngược lại, một phiên UAT thành công không thay thế kiểm tra kỹ thuật về tải, bảo mật, lỗi tích hợp và trạng thái dữ liệu.

## 4. Xác định phạm vi system testing

Phạm vi cần nêu rõ **cái gì được kiểm tra, cái gì không được kiểm tra, ở đâu, với điều kiện nào và dựa trên căn cứ nào**. Nếu phạm vi không rõ, kết luận test dễ bị hiểu rộng hơn bằng chứng thực tế.

### 4.1. Test basis

Test basis có thể bao gồm:

- Yêu cầu hệ thống và yêu cầu phi chức năng đã được duyệt.
- Acceptance criteria và quy tắc nghiệp vụ.
- Use case, user journey và sơ đồ trạng thái.
- API contract, giao thức và tài liệu tích hợp.
- Kiến trúc, mô hình dữ liệu và cấu hình.
- Threat model, ma trận quyền và chính sách bảo mật.
- Rủi ro, defect lịch sử, incident và yêu cầu vận hành.

Mỗi nguồn nên có ID/phiên bản để có thể truy vết. Khi các tài liệu mâu thuẫn, cần xác định nguồn có thẩm quyền và ghi quyết định trước khi chốt expected result.

### 4.2. In scope và out of scope

Ví dụ system test cho nền tảng đặt vé có thể bao gồm:

**In scope**

- Tìm chuyến, chọn chỗ, giữ chỗ và thanh toán.
- Trạng thái booking, inventory, payment và phát hành vé.
- Quyền truy cập vé và thông tin hành khách.
- Thông báo xác nhận và hiển thị giờ địa phương.
- Hiệu năng tìm chuyến theo tải được thống nhất.
- Hành vi khi timeout, retry và dịch vụ phụ thuộc gặp lỗi.

**Out of scope hoặc được kiểm tra riêng**

- Kiểm thử nội bộ chi tiết của từng thư viện bên thứ ba.
- Kiểm thử tải toàn bộ hạ tầng đối tác nếu không thuộc quyền kiểm soát.
- Đánh giá nghiệp vụ vận hành ngoài quy trình đặt vé đã xác định.
- Kiểm thử phá hoại hoặc xâm nhập production khi chưa có phê duyệt.

Out of scope không có nghĩa rủi ro biến mất. Cần ghi rõ lý do loại trừ, tác động và ai chịu trách nhiệm cho bằng chứng ở phạm vi khác.

### 4.3. Ranh giới hệ thống và phụ thuộc

Một sơ đồ ranh giới đơn giản:

~~~mermaid
flowchart LR
    U["Khách hàng / Web / Mobile"] --> G["API Gateway"]
    G --> S["Hệ thống đặt vé"]
    S --> B["Booking"]
    S --> I["Inventory"]
    S --> P["Payment Adapter"]
    S --> N["Notification"]
    P --> X["Cổng thanh toán ngoài"]
    N --> M["Email/SMS provider"]
    S --> D[("Cơ sở dữ liệu")]
~~~

Trong system test, nhóm cần quyết định:

- Cổng thanh toán và nhà cung cấp email dùng sandbox, mock hay môi trường thật được cấp phép?
- Dữ liệu nào thuộc hệ thống, dữ liệu nào đến từ đối tác?
- Khi đối tác không phản hồi, expected result là gì?
- Log/trace có thể liên kết cùng một booking qua các dịch vụ không?
- Test có thể reset dữ liệu và tránh phát sinh giao dịch thật không?

Ranh giới rõ giúp biết kết luận nào thuộc hệ thống đang kiểm tra và kết luận nào phụ thuộc thành phần ngoài.

## 5. Phân tích rủi ro để ưu tiên system test

System test thường có phạm vi lớn và chi phí thực thi cao hơn test ở cấp thấp. Không thể kiểm tra mọi tổ hợp có thể có trong mọi môi trường. Cần ưu tiên theo hậu quả, khả năng phát sinh, mức phơi nhiễm và khả năng phát hiện.

### 5.1. Nhận diện rủi ro

Các nhóm rủi ro thường gặp:

- **Nghiệp vụ:** tính sai tiền, sai quyền, sai trạng thái, sai điều kiện hoàn/hủy.
- **Dữ liệu:** mất, trùng, sai định dạng, sai múi giờ hoặc không nhất quán.
- **Tích hợp:** timeout, callback lặp, message đến sai thứ tự, schema không tương thích.
- **Bảo mật:** truy cập trái quyền, rò rỉ thông tin, lạm dụng API.
- **Hiệu năng:** độ trễ, throughput, nghẽn tài nguyên và suy giảm khi tải tăng.
- **Khả năng sử dụng:** người dùng không hoàn tất tác vụ hoặc hiểu sai kết quả.
- **Vận hành:** deploy lỗi, rollback không hoạt động, thiếu log/cảnh báo hoặc backup không khôi phục được.

### 5.2. Ví dụ xếp ưu tiên

Có thể dùng thang tác động (Impact) và khả năng xảy ra (Likelihood) từ 1 đến 5 để thảo luận. Điểm tích số chỉ là cách xếp hạng tương đối, không phải xác suất thống kê nếu chưa có dữ liệu phù hợp.

| Rủi ro | Impact | Likelihood | Điểm minh họa | Hướng kiểm thử |
|---|---:|---:|---:|---|
| Hai khách mua thành công cùng một ghế | 5 | 4 | 20 | Luồng hệ thống và concurrency/integration |
| Thanh toán retry dẫn đến thu tiền hai lần | 5 | 3 | 15 | E2E, timeout, idempotency, đối soát |
| Khách xem được vé của tài khoản khác | 5 | 3 | 15 | System security/authorization |
| Hiển thị sai giờ khởi hành | 4 | 3 | 12 | System test nhiều múi giờ, notification |
| Tìm chuyến chậm ở giờ cao điểm | 3 | 3 | 9 | Performance test |
| Lệch vị trí biểu tượng trang trí | 1 | 2 | 2 | UI review/test theo phạm vi phù hợp |

Những điểm trên chỉ là ví dụ. Dự án thật phải dựa trên dữ liệu sự cố, kiến trúc, nhóm người dùng, nghĩa vụ hợp đồng và đánh giá của người có thẩm quyền. Rủi ro có hậu quả nghiêm trọng có thể cần kiểm tra bắt buộc dù khả năng xảy ra thấp.

### 5.3. Từ risk đến test condition

Ví dụ:

| Risk ID | Tình huống có thể gây hại | Test condition ở cấp hệ thống |
|---|---|---|
| R-01 | Giữ ghế hết hạn nhưng vẫn thanh toán/xác nhận | Hành trình thanh toán ở trước, đúng và sau hạn giữ |
| R-02 | Bán trùng ghế | Hai người đồng thời xác nhận cùng ghế |
| R-03 | Thu tiền trùng khi retry | Mất phản hồi sau thanh toán rồi gửi lại cùng khóa |
| R-04 | Lộ thông tin vé | Người dùng A truy cập ID vé của B |
| R-05 | Sai giờ khởi hành | Tạo vé và thông báo cho người dùng ở múi giờ khác |
| R-06 | Tìm chuyến quá chậm | Tải dự kiến duy trì trong khoảng thời gian đã thống nhất |

Một risk có thể cần nhiều test condition và test case ở nhiều cấp độ. System test nên chọn những kịch bản chứng minh hành vi tổng thể, còn unit/integration test kiểm tra sâu các điều kiện nội bộ và tương tác.

## 6. Lập kế hoạch system testing

Kế hoạch cần mô tả mục tiêu, phạm vi, test basis, chiến lược, môi trường, dữ liệu, nhân lực, lịch, tiêu chí và báo cáo.

### 6.1. Mục tiêu kiểm thử

Mục tiêu nên cụ thể, ví dụ:

- Xác minh khách có thể hoàn tất hành trình đặt vé từ tìm chuyến đến nhận vé.
- Xác minh một ghế không thể được bán thành công cho hai booking.
- Xác minh retry thanh toán không tạo giao dịch/vé trùng.
- Xác minh người dùng không thể xem vé của tài khoản khác.
- Đánh giá thời gian phản hồi tìm chuyến theo ngưỡng và tải đã duyệt.

Tránh mục tiêu chung chung như “test toàn bộ hệ thống” nếu không có tiêu chí đo, phạm vi và bằng chứng.

### 6.2. Chiến lược và phạm vi

Chọn:

- Luồng chức năng chính và nhánh ngoại lệ.
- Yêu cầu phi chức năng cần đánh giá ở cấp hệ thống.
- Thành phần/phụ thuộc tham gia và cách mô phỏng.
- Môi trường, thiết bị, trình duyệt, khu vực và cấu hình.
- Kỹ thuật kiểm thử: use case, state transition, decision table, exploratory, performance, security...
- Những kiểm tra tự động trong pipeline và những phiên kiểm thử thủ công.
- Phạm vi hồi quy khi có thay đổi.

### 6.3. Nguồn lực và lịch

Ước lượng cần xét số lượng luồng, độ phức tạp tích hợp, độ ổn định môi trường, thời gian tạo dữ liệu, phụ thuộc ngoài và thời gian điều tra defect. Nếu cổng thanh toán sandbox chỉ hoạt động trong khung giờ nhất định, đó là ràng buộc lịch cần đưa vào kế hoạch.

### 6.4. Rủi ro của chính hoạt động kiểm thử

System test cũng có rủi ro:

- Dữ liệu dùng chung bị thay đổi giữa các ca.
- Môi trường không đại diện hoặc dịch vụ ngoài không ổn định.
- Test tự động flaky khiến kết quả khó tin.
- Test tải gây ảnh hưởng hệ thống khác.
- Giao dịch thật phát sinh ngoài ý muốn.
- Log chứa thông tin cá nhân hoặc bí mật.

Cần xác định cách cô lập, giới hạn tải, reset, bảo vệ dữ liệu, xử lý sự cố và phân loại blocked.

## 7. Thiết kế test scenario và test case ở cấp hệ thống

System test thường bắt đầu từ hành trình người dùng, yêu cầu hệ thống, trạng thái và rủi ro. Một scenario mô tả mục tiêu sử dụng; test case cụ thể hóa dữ liệu, tiền điều kiện, bước và expected result.

### 7.1. Ví dụ hệ thống đặt vé tàu

Giả sử có các yêu cầu đã được chủ sở hữu phê duyệt cho bài học:

| ID | Yêu cầu minh họa |
|---|---|
| SYS-01 | Khách tìm được chuyến theo ga đi, ga đến và ngày đi hợp lệ |
| SYS-02 | Hệ thống không xác nhận bán cùng một ghế/chuyến cho hơn một booking |
| SYS-03 | Ghế giữ trong 10 phút; tại hoặc sau hạn, booking chưa thanh toán không được xác nhận |
| SYS-04 | Retry cùng khóa idempotency không tạo lần thu tiền hoặc vé thứ hai |
| SYS-05 | Khách chỉ xem được vé thuộc tài khoản mình |
| SYS-06 | Vé và thông báo hiển thị giờ theo múi giờ địa phương đã xác định |
| SYS-07 | Tìm chuyến đạt p95 ≤ 2 giây ở tải 100 request/giây trong 10 phút trên môi trường performance đã thống nhất |

Đây là dữ liệu minh họa, không phải chuẩn chung của ngành. Dự án thật cần xác nhận chính sách thời hạn giữ, tải mục tiêu, múi giờ và contract với các bên liên quan.

### 7.2. Scenario: khách mua vé thành công

**Mục tiêu:** xác minh hành trình từ tìm chuyến đến nhận vé.

**Tiền điều kiện:**

- Build và môi trường system test đã được xác định.
- Có tài khoản khách thử nghiệm và quyền hợp lệ.
- Chuyến tàu còn ghế, lịch chạy và giá đã được seed.
- Cổng thanh toán ở sandbox và có phương thức thanh toán thử.
- Dịch vụ thông báo được cấu hình vào sandbox/test mailbox.

**Các bước:**

1. Đăng nhập bằng tài khoản khách.
2. Tìm chuyến theo ga đi, ga đến và ngày hợp lệ.
3. Chọn chuyến và ghế còn trống.
4. Giữ ghế và kiểm tra thời hạn giữ.
5. Áp dụng mã khuyến mãi nếu thuộc kịch bản.
6. Gửi thanh toán sandbox.
7. Chờ kết quả thanh toán/callback theo luồng đã định.
8. Mở trang vé và kiểm tra thông tin.
9. Kiểm tra email/thông báo xác nhận.

**Expected result:**

- Chuyến và ghế được chọn đúng với dữ liệu.
- Booking chuyển sang trạng thái đã thanh toán theo quy tắc.
- Chỉ có một giao dịch thanh toán có hiệu lực.
- Vé được phát hành đúng một lần và liên kết đúng booking/khách.
- Giờ, ga, ghế, giá và mã tham chiếu nhất quán giữa UI, API, vé và thông báo.
- Không có dữ liệu của tài khoản khác xuất hiện.

### 7.3. Test case hệ thống mẫu

| Test ID | Scenario/điều kiện | Expected result trọng tâm | Rủi ro |
|---|---|---|---|
| SYS-T01 | Khách mua vé với chuyến còn ghế và thanh toán thành công | Một booking PAID, một giao dịch hợp lệ, một vé phát hành | R-03 |
| SYS-T02 | Giữ ghế rồi xác nhận tại đúng mốc 10 phút | Không được xác nhận booking đã hết hạn | R-01 |
| SYS-T03 | Hai khách xác nhận cùng ghế gần như đồng thời | Tối đa một booking thành công; trạng thái inventory nhất quán | R-02 |
| SYS-T04 | Thanh toán thành công nhưng client timeout, sau đó retry cùng khóa | Không thu tiền/vé lần hai; trạng thái được trả theo contract | R-03 |
| SYS-T05 | Khách A truy cập ID vé của khách B | Từ chối theo chính sách, không tiết lộ dữ liệu vé | R-04 |
| SYS-T06 | Khách ở múi giờ khác mở vé và nhận thông báo | Thời gian hiển thị theo quy tắc địa phương đã duyệt | R-05 |
| SYS-T07 | Tìm chuyến dưới tải mục tiêu | p95 và tỷ lệ lỗi đáp ứng ngưỡng đã thống nhất | R-06 |

Không phải mọi test case hệ thống đều cần đi qua UI. Một số có thể dùng API hoặc công cụ điều khiển dữ liệu để kiểm tra hành vi hệ thống. Tuy nhiên, phải bảo đảm đường đi được chọn vẫn đại diện cho mục tiêu và ranh giới đang đánh giá.

### 7.4. Kiểm tra thời điểm hết hạn

Nếu ghế được giữ lúc 10:00:00 UTC và hạn giữ là 10:10:00 UTC, test condition theo biên:

| Test ID | Thời điểm xác nhận | Expected |
|---|---|---|
| SYS-HOLD-01 | 10:09:59 UTC | Có thể xác nhận nếu các điều kiện khác đúng |
| SYS-HOLD-02 | 10:10:00 UTC | Không được xác nhận |
| SYS-HOLD-03 | 10:10:01 UTC | Không được xác nhận |

Ở system test, cần kiểm tra kết quả xuyên suốt: booking, inventory và payment không ở trạng thái mâu thuẫn. Có thể dùng fake clock ở cấp thấp để kiểm tra logic thời gian; ở system test cần có cách kiểm soát thời gian hoặc tạo trạng thái có thể tái lập mà không chờ thật 10 phút trong mỗi lần chạy.

### 7.5. Kiểm thử tranh chấp ghế

Một ca concurrency cần:

- Hai tài khoản hoặc phiên độc lập.
- Cùng chuyến và cùng ghế.
- Cơ chế đồng bộ thời điểm gửi request.
- Dữ liệu và trạng thái ban đầu được xác minh.
- Kiểm tra response của cả hai request.
- Kiểm tra trạng thái cuối trong booking, inventory và vé phát hành.

Expected không chỉ là “một request trả lỗi”. Phải xác minh **không tồn tại hai booking/vé có hiệu lực cho cùng ghế/chuyến**. Chạy nhiều lần có kiểm soát có thể tăng khả năng phát hiện race condition, nhưng một số lần pass không chứng minh không có lỗi trong mọi điều kiện.

## 8. Kiểm thử chức năng ở cấp hệ thống

Functional system testing xác minh các chức năng và quy tắc nghiệp vụ khi toàn hệ thống được sử dụng trong điều kiện đã xác định.

### 8.1. Luồng chính và luồng thay thế

Với một hành trình, cần xem:

- Luồng thành công điển hình.
- Dữ liệu hợp lệ ở ranh giới.
- Người dùng thiếu quyền hoặc trạng thái không phù hợp.
- Dữ liệu không hợp lệ hoặc tài nguyên không còn khả dụng.
- Thao tác lặp, refresh, back/forward hoặc mở nhiều tab.
- Timeout, mất mạng và phản hồi chậm.
- Hủy, hoàn tác, retry và phục hồi.

Không cần biến mọi tổ hợp thành một test E2E riêng. Có thể kiểm tra logic sâu hơn ở unit/integration và chọn system scenario đại diện cho các rủi ro xuyên hệ thống.

### 8.2. Kiểm tra nhất quán dữ liệu

Khi cùng một thông tin xuất hiện ở nhiều nơi, so sánh:

- Giá trị request và response.
- Trạng thái trong UI và API.
- Bản ghi booking/inventory/payment.
- Thông điệp được phát ra và dữ liệu người nhận.
- Nội dung vé, email và lịch sử giao dịch.

Ví dụ, API báo thanh toán thành công nhưng vé vẫn ở trạng thái pending là sai lệch hệ thống dù dịch vụ payment riêng lẻ đã pass test.

### 8.3. Kiểm tra quyền và hành vi theo vai trò

System test có thể xác minh hành vi với nhiều vai trò:

- Khách chỉ xem tài nguyên thuộc tài khoản mình.
- Nhân viên hỗ trợ chỉ thực hiện thao tác được cấp.
- Quản trị viên có quyền quản lý theo chính sách.
- Token hết hạn hoặc bị thu hồi không còn được chấp nhận.

Phải dùng tài khoản/role độc lập và dữ liệu phân biệt. Một test chỉ kiểm tra nút bị ẩn trên UI không đủ chứng minh backend từ chối request trái quyền.

## 9. Kiểm thử phi chức năng ở cấp hệ thống

System testing không chỉ kiểm tra chức năng. Nhiều thuộc tính chất lượng chỉ có ý nghĩa khi đánh giá sản phẩm tích hợp trong môi trường tương đối đại diện.

### 9.1. Performance testing

Đánh giá thời gian phản hồi, throughput, tài nguyên và tỷ lệ lỗi trong điều kiện tải đã xác định.

Các kiểu thường gặp:

- **Load testing:** tải dự kiến hoặc mục tiêu vận hành.
- **Stress testing:** vượt mức dự kiến để tìm giới hạn và cách hệ thống suy giảm.
- **Spike testing:** tải tăng/giảm đột ngột.
- **Endurance/soak testing:** tải kéo dài để phát hiện rò rỉ tài nguyên hoặc suy giảm.
- **Scalability testing:** đánh giá khả năng tăng năng lực khi thêm tài nguyên.

Một kế hoạch đo cần ghi endpoint/tác vụ, mô hình tải, thời gian ramp-up/duy trì, dữ liệu, cấu hình, percentile, tỷ lệ lỗi và tài nguyên. Không so sánh hai kết quả nếu môi trường hoặc cách tạo tải khác đáng kể mà không giải thích.

### 9.2. Security testing

Kiểm tra các hành vi liên quan xác thực, phân quyền, bảo vệ dữ liệu, session, đầu vào, audit và cấu hình bảo mật theo phạm vi được phép.

Ví dụ:

- Tài khoản A không truy cập được vé của B bằng cách đổi ID.
- Request không có token hoặc token hết hạn bị từ chối.
- Người dùng không thể thực hiện thao tác quản trị.
- Dữ liệu nhạy cảm không xuất hiện trong log/response không cần thiết.
- Cơ chế giới hạn request và kiểm soát lỗi hoạt động theo yêu cầu.

System security testing cần tuân thủ phạm vi, quyền và quy trình an toàn. Kiểm thử xâm nhập chuyên sâu có thể là hoạt động riêng với kế hoạch và phê duyệt tương ứng.

### 9.3. Usability và accessibility

Đánh giá người dùng mục tiêu có thể hiểu và hoàn thành tác vụ không, thông báo có giúp phục hồi lỗi không, và giao diện có hỗ trợ phương thức truy cập đã cam kết không.

Ví dụ:

- Khách phân biệt được “đang giữ chỗ” và “đã mua vé”.
- Khi thanh toán đang chờ, UI không báo thành công quá sớm.
- Người dùng hiểu đúng giờ khởi hành và múi giờ.
- Luồng chính có thể thao tác bằng bàn phím và công nghệ hỗ trợ theo tiêu chí đã thống nhất.

Usability test cần người tham gia và kịch bản phù hợp; một script tự động click qua giao diện không thể thay thế quan sát cách người dùng hiểu sản phẩm.

### 9.4. Compatibility và localization

Kiểm tra ma trận thiết bị, trình duyệt, hệ điều hành, độ phân giải, ngôn ngữ, định dạng ngày/giờ, tiền tệ và múi giờ được hỗ trợ.

Không nhất thiết chạy mọi tổ hợp. Chọn cấu hình đại diện và tổ hợp rủi ro cao; ghi rõ ma trận đã kiểm tra và phần chưa bao phủ.

### 9.5. Reliability, resilience và recovery

Đánh giá khả năng tiếp tục hoạt động hoặc phục hồi khi một thành phần lỗi:

- Dịch vụ thanh toán timeout.
- Notification provider không sẵn sàng.
- Message bị gửi lặp hoặc đến trễ.
- Một instance bị restart.
- Kết nối cơ sở dữ liệu bị gián đoạn.
- Deploy mới cần rollback.

Expected phải định nghĩa trạng thái an toàn, dữ liệu được bảo toàn, thông báo và khả năng tiếp tục. Không nên chỉ kiểm tra hệ thống “không crash”; cần xác minh trạng thái cuối và tính nhất quán.

## 10. Chuẩn bị môi trường và dữ liệu system test

### 10.1. Môi trường cần đủ đại diện

Ghi rõ:

1. Build/commit, version và feature flags.
2. Cấu hình ứng dụng, dịch vụ và database.
3. Phiên bản dịch vụ phụ thuộc, sandbox/mock/real endpoint.
4. Hạ tầng, tài nguyên, số instance và network.
5. Thiết bị, trình duyệt, hệ điều hành, ngôn ngữ và múi giờ.
6. Đồng hồ hệ thống và cách điều khiển thời gian nếu test có thời hạn.
7. Cơ chế logging, metrics, tracing và quyền truy cập bằng chứng.

Môi trường staging có thể gần production nhưng vẫn khác dữ liệu, tải, quyền, mạng hoặc cấu hình. Kết luận phải giới hạn theo môi trường đã thử.

### 10.2. Chuẩn bị test data

Test data nên bao gồm:

- Tài khoản với vai trò/quyền khác nhau.
- Dữ liệu nghiệp vụ hợp lệ và không hợp lệ.
- Trạng thái trước/sau cho booking, payment và inventory.
- Dữ liệu sát biên thời gian, số tiền, số lượng và giới hạn.
- Dữ liệu có thể tạo tranh chấp đồng thời.
- Dữ liệu đủ lớn và phân bố phù hợp cho performance test.

Mỗi ca cần biết dữ liệu được tạo từ đâu, ai sở hữu, cách reset và cách tránh ảnh hưởng ca khác. Ưu tiên dữ liệu tổng hợp/ẩn danh; không dùng dữ liệu thanh toán thật hoặc thông tin cá nhân thật ngoài chính sách được phép.

### 10.3. Quản lý trạng thái và cleanup

System test thường tạo nhiều đối tượng liên quan. Cần:

- Tạo ID duy nhất cho test run.
- Ghi lại trạng thái ban đầu.
- Cô lập dữ liệu giữa test.
- Dọn booking, payment giả lập và notification sau chạy.
- Có cách khôi phục môi trường nếu test bị dừng giữa chừng.
- Kiểm tra cleanup không xóa dữ liệu của nhóm khác.

Nếu test không thể tự reset, cần ghi quy trình và người chịu trách nhiệm. Dữ liệu còn sót có thể làm các ca sau thất bại giả hoặc che giấu defect.

## 11. Entry criteria và exit criteria

### 11.1. Entry criteria – điều kiện bắt đầu

Ví dụ các điều kiện cần xem xét:

- Test basis, phạm vi và acceptance criteria có phiên bản rõ.
- Build có thể triển khai và đúng phiên bản được giao.
- Các thành phần trong phạm vi đã tích hợp ở mức cần thiết.
- Môi trường và dịch vụ phụ thuộc sẵn sàng.
- Dữ liệu, tài khoản, quyền và công cụ quan sát đã chuẩn bị.
- Test case, expected result và test procedure được review.
- Các blocker khiến kết quả không thể diễn giải đã được xử lý hoặc có quyết định.

Nếu một phần điều kiện chưa đạt, nhóm có thể chạy những test độc lập vẫn có ý nghĩa và đánh dấu phần còn lại BLOCKED. Không nên biến điều kiện bắt đầu thành lý do trì hoãn mọi phản hồi.

### 11.2. Exit criteria – điều kiện kết thúc

Ví dụ:

- Các test ưu tiên cao đã được thực thi hoặc có quyết định xử lý.
- Kết quả PASS/FAIL/BLOCKED/NOT RUN được tổng hợp.
- Defect nghiêm trọng được sửa, xác minh hoặc có quyết định chấp nhận rủi ro.
- Các yêu cầu quan trọng có bằng chứng truy vết.
- Thuộc tính phi chức năng quan trọng được đo trong điều kiện đã duyệt.
- Rủi ro chưa kiểm tra, giới hạn môi trường và giả định được báo cáo.
- Có kế hoạch giám sát, rollback hoặc xử lý sau phát hành khi phù hợp.

Không nên tuyên bố “không còn defect” như một bảo đảm tuyệt đối. Exit criteria giúp đưa ra quyết định dựa trên bằng chứng và rủi ro còn lại.

### 11.3. Ví dụ tiêu chí quyết định phát hành

Với hệ thống đặt vé, tổ chức có thể yêu cầu:

- Không còn defect nghiêm trọng về bán trùng ghế, thu tiền trùng hoặc truy cập trái quyền mà chưa có biện pháp xử lý được phê duyệt.
- Các luồng tìm chuyến, giữ ghế, thanh toán và nhận vé đạt tiêu chí hệ thống.
- Kết quả performance test đáp ứng ngưỡng đã thống nhất.
- Smoke test sau triển khai đạt.
- Monitoring và cảnh báo cho giao dịch lỗi, latency và trạng thái booking đã sẵn sàng.

Đây là ví dụ. Ngưỡng, mức độ nghiêm trọng và người có quyền chấp nhận rủi ro phải do tổ chức xác định.

## 12. Thực thi, ghi nhận defect và báo cáo

### 12.1. Phân loại kết quả

- **PASS:** actual phù hợp expected trong điều kiện đã ghi và bằng chứng cần thiết được xác nhận.
- **FAIL:** actual khác expected; có sai lệch được xác nhận.
- **BLOCKED:** chưa thể thực hiện/kết luận vì môi trường, dữ liệu, quyền, phụ thuộc hoặc test basis.
- **NOT RUN:** chưa thực thi.
- **SKIPPED/NOT APPLICABLE:** bỏ qua có lý do và được ghi nhận theo quy trình.

Một test fail không tự động chứng minh defect thuộc ứng dụng. Cần kiểm tra build, dữ liệu, script, oracle và môi trường trước khi kết luận.

### 12.2. Nội dung bug report ở cấp hệ thống

| Trường | Ví dụ |
|---|---|
| Title | Booking không chuyển sang PAID sau callback thanh toán thành công |
| Requirement/Risk | SYS-04 / R-03 |
| Environment/build | System test staging, build đã ghi nhận |
| Preconditions | Booking hợp lệ, payment sandbox sẵn sàng |
| Steps | Tạo booking, gửi thanh toán, nhận callback thành công, đọc trạng thái booking |
| Expected | Booking chuyển PAID; một giao dịch và một vé hợp lệ |
| Actual | Payment thành công nhưng booking vẫn PENDING |
| Evidence | Request/response, correlation ID, log/trace, trạng thái dữ liệu đã che thông tin nhạy cảm |
| Impact | Khách bị trừ tiền nhưng không nhận vé |
| Severity/Priority | Gán theo tiêu chí dự án và hậu quả |

Bug report cần tách điều quan sát được khỏi giả thuyết nguyên nhân. Ví dụ “payment callback không được xử lý” chỉ nên ghi là giả thuyết cho đến khi trace chứng minh.

### 12.3. Báo cáo system test

Báo cáo nên nêu:

- Phạm vi, build, môi trường, dữ liệu và thời gian thực thi.
- Test basis và các yêu cầu/rủi ro trọng tâm.
- Số lượng test theo trạng thái, không gộp blocked/not run vào pass.
- Defect theo severity, trạng thái và ảnh hưởng.
- Kết quả phi chức năng kèm điều kiện đo.
- Bằng chứng truy vết và các giới hạn.
- Rủi ro còn lại, khuyến nghị và người quyết định.

Không nên chỉ báo “95% test pass” mà không nói 5% còn lại thuộc rủi ro gì, test nào chưa chạy và môi trường có đại diện không.

## 13. Bao phủ system test theo yêu cầu và rủi ro

### 13.1. Ma trận truy vết

| Requirement/Risk | Test ID | Loại kiểm tra | Trạng thái ví dụ |
|---|---|---|---|
| SYS-01: tìm chuyến | SYS-T01 | Functional/system | Chưa chạy |
| SYS-02: không bán trùng | SYS-T03 | Concurrency/system | Chưa chạy |
| SYS-03: hết hạn giữ | SYS-T02 | State/time boundary | Chưa chạy |
| SYS-04: retry không thu trùng | SYS-T04 | E2E/integration | Chưa chạy |
| SYS-05: quyền xem vé | SYS-T05 | Security/system | Chưa chạy |
| SYS-06: giờ địa phương | SYS-T06 | Compatibility/localization | Chưa chạy |
| SYS-07: p95 tìm chuyến | SYS-T07 | Performance/system | Chưa chạy |

Truy vết xuôi cho biết mỗi yêu cầu có test nào; truy vết ngược cho biết một test hỗ trợ yêu cầu/rủi ro nào. Các trạng thái trong bảng là kế hoạch minh họa, không phải kết quả thực thi.

### 13.2. Các góc nhìn bao phủ

- **Requirement coverage:** yêu cầu nào có test và bằng chứng hợp lệ?
- **Scenario coverage:** luồng chính, luồng thay thế và ngoại lệ nào đã được kiểm tra?
- **State/transition coverage:** trạng thái và chuyển đổi nào đã được thực thi?
- **Environment coverage:** thiết bị, trình duyệt, cấu hình và khu vực nào đã được kiểm tra?
- **Risk coverage:** rủi ro ưu tiên cao nào có bằng chứng giảm thiểu?
- **Non-functional coverage:** thuộc tính chất lượng nào đã được đo và trong điều kiện nào?

Không một chỉ số duy nhất mô tả toàn bộ chất lượng hệ thống. Code coverage không chứng minh hệ thống đáp ứng nghiệp vụ; số lượng E2E test cao không bảo đảm concurrency/security đã được kiểm tra.

### 13.3. Ưu tiên phần chưa bao phủ

Khi còn thời gian hạn chế, xem xét:

1. Hậu quả nếu lỗi xảy ra.
2. Khả năng và tần suất điều kiện kích hoạt.
3. Mức độ phơi nhiễm với người dùng hoặc dữ liệu.
4. Khả năng phát hiện sau phát hành.
5. Bằng chứng đã có ở cấp thấp hơn.
6. Chi phí và độ tin cậy của phép kiểm tra bổ sung.

Nếu unit test đã bao phủ công thức giá tốt, system test có thể tập trung vào việc tổng tiền nhất quán giữa UI, API, đơn hàng và cổng thanh toán. Nếu concurrency là rủi ro lớn, cần test tích hợp/system phù hợp thay vì chỉ tăng số test UI.

## 14. Hồi quy ở cấp hệ thống

Thay đổi một thành phần có thể ảnh hưởng hành vi xuyên hệ thống. Regression testing chọn các test phù hợp để phát hiện tác động ngoài ý muốn.

Ví dụ thay đổi cách tính giá có thể ảnh hưởng:

- Trang báo giá và giỏ hàng.
- Tổng tiền đơn hàng.
- Request sang payment provider.
- Biên nhận và lịch sử giao dịch.
- Hoàn tiền/hủy đơn.
- Báo cáo doanh thu.

Không nhất thiết chạy mọi system test sau mọi commit. Có thể chọn test theo impact analysis, chạy bộ smoke nhanh ở CI và bộ hồi quy rộng hơn trước release. Các test ưu tiên cao cần được chạy lại khi thay đổi chạm đến vùng rủi ro.

Confirmation testing kiểm tra defect cụ thể đã được sửa; regression testing kiểm tra thay đổi không gây lỗi ở vùng liên quan. Hai hoạt động có mục tiêu khác nhau nhưng thường được thực hiện cùng đợt.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Nhầm system test với unit test mở rộng | Không kiểm tra hành vi hệ thống tích hợp | Xác định đối tượng và ranh giới toàn hệ thống |
| Chỉ chạy happy path | Bỏ sót trạng thái, retry, lỗi phụ thuộc và quyền | Chọn nhánh theo yêu cầu và rủi ro |
| Coi E2E là toàn bộ system test | Bỏ qua thuộc tính hệ thống không nằm trong một hành trình UI | Kết hợp API/system, non-functional và các điểm quan sát khác |
| Chỉ kiểm tra UI | Bỏ sót trạng thái lưu và giao dịch | Đối chiếu response, dữ liệu và tác động phụ phù hợp |
| Dùng môi trường không đại diện mà không ghi giới hạn | Kết luận bị hiểu quá mức | Ghi build, cấu hình, dữ liệu, tải và phụ thuộc |
| Test dữ liệu dùng chung | Kết quả phụ thuộc thứ tự và trạng thái cũ | Cô lập, seed và reset dữ liệu |
| Chỉ nhìn tỷ lệ pass | Che giấu rủi ro cao chưa chạy | Báo theo requirement/risk và trạng thái |
| Coi staging pass là production chắc chắn ổn | Bỏ qua tải, dữ liệu và cấu hình thật | Kết hợp canary, monitoring và recovery plan |
| Không kiểm tra tác động phụ | Response đúng nhưng dữ liệu/trạng thái sai | Kiểm tra trạng thái cuối và giao dịch liên quan |

## 16. Bài tập thực hành

### Bài 1 – Phân biệt cấp độ

Phân loại các hoạt động sau:

1. Kiểm tra hàm tính giảm giá với một input.
2. Kiểm tra booking gọi inventory đúng contract.
3. Kiểm tra khách tìm chuyến, giữ ghế, thanh toán và nhận vé.
4. Nhân viên nghiệp vụ xác nhận quy trình đặt vé phù hợp chính sách vận hành.

**Gợi ý:** (1) component/unit; (2) integration; (3) system/E2E; (4) acceptance/UAT. Một số bài test có thể có phạm vi giao nhau; phân loại theo mục tiêu và test basis.

### Bài 2 – Xác định phạm vi

Một system test kiểm tra mua vé qua web, payment sandbox và email sandbox. Hãy nêu ba điều cần ghi trong phạm vi và hai giới hạn không thể kết luận từ test này.

**Gợi ý:** Ghi build, môi trường, các thành phần và sandbox; ghi luồng thanh toán, dữ liệu và kết quả mong đợi. Không thể kết luận cổng thanh toán production hoặc nhà cung cấp email thật hoạt động giống sandbox; không thể suy ra hiệu năng production nếu tải/môi trường không đại diện.

### Bài 3 – Thiết kế test case hết hạn

Ghế được giữ lúc 10:00:00 UTC, hết hạn sau 10 phút và tại đúng mốc hết hạn không được xác nhận. Hãy viết ba test case ở trước, đúng và sau biên.

**Đáp án:** 10:09:59 được xác nhận nếu các điều kiện khác đúng; 10:10:00 bị từ chối; 10:10:01 bị từ chối. Ở cấp hệ thống, kiểm tra thêm trạng thái booking, inventory và payment.

### Bài 4 – Rủi ro concurrency

Hai khách cùng chọn ghế A12. Chỉ kiểm tra response của request thứ hai trả lỗi có đủ không? Vì sao?

**Đáp án:** Chưa đủ. Cần kiểm tra trạng thái cuối của booking, inventory và vé; bảo đảm tối đa một booking/vé có hiệu lực cho A12 trên chuyến đó và không có giao dịch phụ sai.

### Bài 5 – Đánh giá kết quả hiệu năng

Nhóm báo cáo p95=1,8 giây nhưng không ghi tải, dữ liệu hoặc môi trường. Có thể kết luận SYS-07 đạt không?

**Đáp án:** Chưa. Cần điều kiện tải 100 request/giây trong 10 phút, môi trường đã thống nhất, endpoint, dữ liệu, số mẫu, tỷ lệ lỗi và phương pháp đo. Một con số p95 thiếu bối cảnh không đủ làm bằng chứng.

### Bài 6 – Phân tích rủi ro còn lại

Tất cả test chức năng đã pass nhưng concurrency test bị blocked do môi trường không hỗ trợ gửi request đồng thời. Có nên báo cáo hệ thống đã hoàn tất system test không?

**Gợi ý:** Báo rõ phần chức năng đã chạy và concurrency test bị blocked; nêu rủi ro bán trùng ghế còn chưa có bằng chứng, phương án môi trường/thay thế và người có thẩm quyền quyết định. Không tính blocked là pass.

## 17. Checklist system testing

- [ ] Đã xác định hệ thống, phiên bản, ranh giới và phụ thuộc.
- [ ] Test basis và yêu cầu hệ thống có phiên bản rõ.
- [ ] In scope, out of scope, giả định và giới hạn được ghi nhận.
- [ ] Rủi ro ưu tiên cao được chuyển thành test condition/scenario.
- [ ] Có luồng chính, nhánh thay thế, lỗi, trạng thái và ngoại lệ phù hợp.
- [ ] Expected result có oracle đáng tin và có thể kiểm tra.
- [ ] Môi trường, dữ liệu, tài khoản, quyền và cấu hình đủ đại diện.
- [ ] Có test chức năng và phi chức năng theo yêu cầu.
- [ ] Tích hợp ngoài dùng sandbox/mock/real service được ghi rõ.
- [ ] Có kiểm tra dữ liệu/trạng thái cuối và tác động phụ quan trọng.
- [ ] Entry criteria và exit criteria được thống nhất.
- [ ] PASS/FAIL/BLOCKED/NOT RUN được phân loại chính xác.
- [ ] Defect có steps, expected, actual, evidence, impact và traceability.
- [ ] Ma trận yêu cầu/rủi ro/test cho biết phần đã chạy và chưa chạy.
- [ ] Rủi ro còn lại, giới hạn môi trường và khuyến nghị phát hành được báo cáo.
- [ ] Có kế hoạch hồi quy, smoke, monitoring và rollback phù hợp.

## 18. Ghi nhớ

**System testing đánh giá một hệ thống tích hợp hoàn chỉnh như một tổng thể** so với yêu cầu hệ thống. Nó kiểm tra hành vi xuyên thành phần và các thuộc tính chất lượng trong phạm vi, môi trường và dữ liệu đã xác định. System testing khác component/unit và integration testing về trọng tâm; khác acceptance testing về mục tiêu và tiêu chí đánh giá, dù các hoạt động có thể bổ sung cho nhau.

Một system test có giá trị bắt đầu bằng test basis và ranh giới rõ, ưu tiên theo rủi ro, có scenario/test case với expected result đáng tin, môi trường và dữ liệu có thể tái lập, cùng bằng chứng về trạng thái cuối. Ngoài luồng chức năng, cần xem xét hiệu năng, bảo mật, usability, tương thích và phục hồi khi các thuộc tính đó thuộc yêu cầu.

Kết luận system testing phải nêu **đã kiểm tra gì, trên build và môi trường nào, bằng chứng ra sao, test nào blocked/not run và rủi ro nào còn lại**. Đó là cơ sở để nhóm quyết định bước tiếp theo một cách minh bạch, thay vì chỉ dựa vào số lượng test hoặc một tỷ lệ pass.
