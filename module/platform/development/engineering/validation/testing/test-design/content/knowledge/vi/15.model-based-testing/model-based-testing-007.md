# Đối chiếu mô hình với yêu cầu thay vì coi mô hình luôn đúng

## Mục tiêu và phạm vi

Kiểm thử theo mô hình (Model-Based Testing – MBT) dùng một mô hình hành vi để mô tả cách hệ thống được kỳ vọng phản ứng với đầu vào, sự kiện, trạng thái hoặc điều kiện. Từ mô hình, nhóm có thể suy ra kịch bản, dữ liệu và test case một cách có hệ thống. Tuy nhiên, mô hình cũng là một sản phẩm do con người xây dựng. Nó có thể thiếu quy tắc, diễn giải sai yêu cầu, bỏ qua ngoại lệ, dùng giả định chưa được xác nhận hoặc không còn phù hợp sau khi nghiệp vụ thay đổi.

Vì vậy, một test suite được sinh ra từ mô hình không tự động chứng minh hệ thống đúng. Nếu mô hình sai, các test có thể chạy rất đầy đủ theo mô hình nhưng vẫn xác nhận hành vi sai. Muốn MBT tạo ra độ bao phủ có ý nghĩa, nhóm phải kiểm tra cả hai hướng: mô hình có nhất quán về cấu trúc và logic hay không, đồng thời mô hình có phản ánh đúng các yêu cầu và quy tắc nghiệp vụ đã được phê duyệt hay không.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào việc đối chiếu mô hình với nguồn yêu cầu có thẩm quyền. Người kiểm thử cần tìm ra yêu cầu bị bỏ sót, quy tắc bị diễn giải sai, chuyển tiếp được thêm không có căn cứ, guard không đầy đủ, trạng thái không cần thiết và các giả định chưa được xác nhận. Kết quả đối chiếu phải tạo được bằng chứng, quyết định xử lý và liên kết truy vết đến test case.

Sau bài học, người học có thể:

- Giải thích vì sao mô hình phải được kiểm tra trước khi dùng làm oracle hoặc sinh test.
- Phân biệt verification của mô hình với validation của mô hình.
- Xác định nguồn yêu cầu có thẩm quyền và phiên bản áp dụng.
- Truy vết yêu cầu đến trạng thái, chuyển tiếp, guard, hành động và test case.
- Truy vết ngược từ từng phần tử mô hình về yêu cầu hỗ trợ.
- Phát hiện quy tắc bị thiếu, chuyển tiếp thừa, guard sai và điều kiện mơ hồ.
- Đối chiếu luồng chính, luồng ngoại lệ, giới hạn, quyền, timeout và side effect.
- Dùng walkthrough, bảng chuyển trạng thái, mô phỏng và phân tích đồ thị để tìm sai lệch.
- Phân loại, ghi nhận và xử lý bất đồng giữa yêu cầu, mô hình và hành vi thực tế.
- Xác định ảnh hưởng khi yêu cầu hoặc mô hình thay đổi.
- Chỉ dùng mô hình đã được review và phê duyệt làm cơ sở sinh test trong phạm vi phù hợp.

## 1. Vì sao không được mặc định mô hình luôn đúng?

Mô hình giúp đơn giản hóa một hệ thống phức tạp. Khi đơn giản hóa, người thiết kế phải chọn trạng thái, sự kiện, điều kiện, hành động và mức chi tiết. Những lựa chọn này có thể làm mất thông tin hoặc tạo ra cách hiểu chưa được nghiệp vụ xác nhận.

Ví dụ, yêu cầu nói:

“Khách hàng có thể hủy đơn trước khi đơn được giao cho đơn vị vận chuyển.”

Một mô hình có thể diễn giải thành:

- Đơn ở trạng thái CREATED có thể hủy.
- Đơn ở trạng thái PAID có thể hủy.
- Đơn ở trạng thái PACKING có thể hủy.
- Đơn ở trạng thái SHIPPED không thể hủy.

Nhưng mô hình có thể bỏ qua các câu hỏi:

- Đơn đã thanh toán nhưng chưa đóng gói có được hủy không?
- Nếu đã tạo nhãn vận chuyển nhưng đơn vị vận chuyển chưa nhận hàng thì có được hủy không?
- Nếu khách hàng yêu cầu hủy đồng thời với thao tác bàn giao thì điều kiện nào quyết định?
- Khi hủy đơn đã thanh toán, có tự động hoàn tiền hay tạo yêu cầu hoàn tiền?
- Nếu có nhiều sản phẩm và chỉ một phần đã được giao, quy tắc áp dụng ra sao?

Mô hình có thể trông hợp lý nhưng chưa đủ căn cứ để kết luận. Các trạng thái hoặc chuyển tiếp được thêm theo suy luận của người thiết kế cần được đánh dấu là giả định và xác nhận.

### 1.1. Mô hình là một giả thuyết có thể kiểm tra

Có thể xem mô hình là cách diễn đạt có cấu trúc của cách hiểu hiện tại về yêu cầu. Nó phải có căn cứ từ:

- Requirement đã được phê duyệt.
- Acceptance criteria.
- Quy tắc nghiệp vụ và chính sách.
- Hợp đồng API hoặc giao diện.
- Quy định pháp lý hoặc kiểm soát nội bộ nếu áp dụng.
- Quyết định đã được chủ sở hữu nghiệp vụ xác nhận.
- Hành vi hiện tại đã được xác nhận là chuẩn nếu yêu cầu cho phép dùng hành vi đó làm cơ sở.

Mô hình không trở thành nguồn chân lý chỉ vì nó đã được vẽ, chạy qua công cụ hoặc sinh ra nhiều test case.

### 1.2. Test có thể đúng theo mô hình nhưng sai theo yêu cầu

Giả sử yêu cầu quy định một đơn đã hủy không được chuyển sang PAID. Mô hình lại có chuyển tiếp:

PENDING_PAYMENT + payment_success → PAID

và không xét trường hợp đơn bị hủy trong lúc callback thanh toán đến trễ. Test sinh từ mô hình có thể xác minh chuyển tiếp thanh toán thành công bình thường, đạt coverage 100% trên các chuyển tiếp được khai báo, nhưng vẫn không phát hiện lỗi callback đến sau khi hủy đơn.

Đây là lỗi ở mô hình hoặc phạm vi mô hình. Thêm nhiều test từ cùng mô hình không giải quyết được thiếu sót đó.

### 1.3. Hai câu hỏi phải được trả lời riêng

Khi review mô hình, luôn hỏi:

1. **Mô hình có nhất quán và được biểu diễn đúng không?** Ví dụ không có trạng thái không thể đạt tới ngoài dự kiến, không có chuyển tiếp mâu thuẫn, guard và hành động được định nghĩa rõ.
2. **Mô hình có đúng với yêu cầu không?** Mỗi quy tắc quan trọng có được thể hiện, không có hành vi tự thêm và mọi giả định đã được xác nhận.

Câu hỏi thứ nhất kiểm tra chất lượng nội tại của mô hình. Câu hỏi thứ hai kiểm tra sự phù hợp với nguồn yêu cầu.

## 2. Phân biệt verification và validation của mô hình

Hai hoạt động này có liên quan nhưng mục tiêu khác nhau.

- **Model verification:** kiểm tra mô hình được xây dựng đúng theo cấu trúc, quy ước và logic đã chọn hay không.
- **Model validation:** kiểm tra mô hình có phản ánh đúng nhu cầu và quy tắc nghiệp vụ của hệ thống hay không.

Một mô hình có thể vượt qua verification nhưng thất bại validation. Ví dụ, sơ đồ không có lỗi cú pháp, mọi trạng thái đều có thể đạt tới, mọi chuyển tiếp có đủ trường, nhưng mô hình lại cho phép người dùng Guest thực hiện thao tác dành riêng cho Admin.

### 2.1. So sánh hai hoạt động

| Khía cạnh | Verification | Validation |
|---|---|---|
| Câu hỏi chính | Mô hình có được xây dựng đúng theo quy ước và logic đã định nghĩa không? | Mô hình có mô tả đúng yêu cầu và nghiệp vụ không? |
| Đối tượng đối chiếu | Quy tắc cấu trúc, quy ước mô hình, tính nhất quán nội tại | Requirement, policy, acceptance criteria, quyết định nghiệp vụ |
| Ví dụ | Trạng thái đích có tồn tại; guard có cú pháp hợp lệ | Chỉ Admin mới được phê duyệt; đơn đã hủy không được giao |
| Người tham gia | Tester, modeler, developer, người review kỹ thuật | BA, Product Owner, chuyên gia nghiệp vụ, tester, developer |
| Kết quả | Lỗi cấu trúc hoặc logic nội tại được phát hiện | Sai lệch giữa mô hình và nhu cầu được phát hiện |
| Bằng chứng | Báo cáo kiểm tra mô hình, phân tích đồ thị, kết quả mô phỏng | Ma trận truy vết, biên bản walkthrough, quyết định nghiệp vụ |

Verification và validation không thay thế nhau. Một mô hình cần vượt qua cả hai trước khi được dùng làm cơ sở sinh test cho phạm vi tương ứng.

### 2.2. Ví dụ

Yêu cầu đã phê duyệt:

- Tài khoản bị khóa không được đăng nhập.
- Admin có thể mở khóa tài khoản.
- Member không có quyền mở khóa tài khoản.

Mô hình có các trạng thái ACTIVE và LOCKED, cùng các chuyển tiếp:

- ACTIVE + failed_login_limit → LOCKED.
- LOCKED + unlock → ACTIVE.

Verification có thể xác nhận các trạng thái tồn tại, các chuyển tiếp có nguồn và đích hợp lệ, không có cạnh sai định dạng.

Validation phải kiểm tra guard của sự kiện unlock có giới hạn người gọi là Admin hay không. Nếu mô hình chỉ ghi LOCKED + unlock → ACTIVE mà không có điều kiện quyền, nó có thể nhất quán về cấu trúc nhưng thiếu quy tắc nghiệp vụ quan trọng.

### 2.3. Phân biệt lỗi mô hình với lỗi triển khai

Khi test phát hiện kết quả khác mô hình, chưa thể kết luận ngay implementation sai. Cần đối chiếu cả ba:

- Yêu cầu đã được phê duyệt.
- Mô hình được dùng để sinh test.
- Hành vi thực tế của hệ thống.

Có ba khả năng chính:

1. Mô hình sai, implementation phù hợp yêu cầu.
2. Mô hình đúng, implementation sai.
3. Yêu cầu chưa đủ rõ hoặc các nguồn yêu cầu mâu thuẫn, nên chưa thể kết luận.

Không sửa test để ép kết quả thực tế khớp mô hình khi mô hình chưa được xác nhận.

## 3. Xác định nguồn yêu cầu có thẩm quyền

Đối chiếu chỉ đáng tin khi biết dùng nguồn nào làm căn cứ. Một dự án có thể có nhiều tài liệu mô tả cùng một quy tắc nhưng khác phiên bản hoặc khác mức độ phê duyệt.

### 3.1. Thứ tự và trạng thái nguồn

Không tự áp đặt một thứ tự ưu tiên chung cho mọi dự án. Hãy dùng quy trình quản lý yêu cầu của tổ chức để xác định nguồn có thẩm quyền.

Các thông tin cần ghi:

- Requirement ID hoặc Rule ID.
- Nội dung nguyên bản hoặc liên kết đến nguồn.
- Phiên bản và ngày hiệu lực.
- Trạng thái phê duyệt.
- Người hoặc vai trò chịu trách nhiệm xác nhận.
- Phạm vi áp dụng.
- Các yêu cầu thay thế hoặc bị hủy.
- Liên kết đến quyết định thay đổi nếu có.

Tài liệu nháp, ghi chú cuộc họp hoặc trao đổi chưa xác nhận có thể giúp phát hiện câu hỏi, nhưng không nên tự biến thành oracle cuối cùng.

### 3.2. Khi nguồn mâu thuẫn

Ví dụ:

- Requirement A nói người dùng được hủy đơn trước khi giao.
- Policy B nói đơn đã thanh toán không thể hủy trực tiếp.
- Acceptance criterion C nói người dùng có thể yêu cầu hủy và hệ thống tạo yêu cầu hoàn tiền.

Ba nội dung có thể mô tả các phần khác nhau của cùng quy trình, hoặc thực sự mâu thuẫn. Người kiểm thử cần ghi nhận xung đột, xác định chủ sở hữu quyết định và tạm đánh dấu phần mô hình bị ảnh hưởng.

Không chọn nguồn thuận tiện nhất hoặc tự diễn giải để hoàn thành sơ đồ. Cho đến khi được xác nhận, không dùng chuyển tiếp còn tranh chấp làm oracle pass/fail.

### 3.3. Chuyển yêu cầu thành quy tắc có thể đối chiếu

Một câu yêu cầu thường chứa nhiều điều kiện. Hãy tách thành các quy tắc nguyên tử để có thể liên kết với mô hình.

Ví dụ:

“Khách hàng được hủy đơn chưa bàn giao cho đơn vị vận chuyển; nếu đã thanh toán thì hệ thống tạo yêu cầu hoàn tiền.”

Có thể tách:

- REQ-CAN-01: Khách hàng có thể yêu cầu hủy khi đơn chưa được bàn giao.
- REQ-CAN-02: Đơn đã bàn giao không được hủy theo luồng hủy thông thường.
- REQ-CAN-03: Nếu đơn đã thanh toán và yêu cầu hủy được chấp nhận, hệ thống tạo yêu cầu hoàn tiền.
- REQ-CAN-04: Hệ thống ghi nhận người yêu cầu và thời điểm hủy.
- REQ-CAN-05: Đơn đã hủy không được tiếp tục luồng giao hàng thông thường.

Các mã trên chỉ là ví dụ. Khi làm dự án, dùng ID thực từ hệ thống quản lý yêu cầu.

## 4. Truy vết hai chiều giữa yêu cầu và mô hình

Truy vết hai chiều giúp trả lời hai câu hỏi:

- Mỗi yêu cầu quan trọng được thể hiện ở đâu trong mô hình?
- Mỗi trạng thái, chuyển tiếp, guard hoặc hành động trong mô hình dựa trên yêu cầu nào?

Chỉ truy vết từ yêu cầu sang mô hình là chưa đủ. Nếu mô hình có chuyển tiếp không có nguồn yêu cầu, đó có thể là hành vi tự thêm hoặc giả định chưa được phê duyệt.

### 4.1. Các phần tử mô hình cần truy vết

Tùy loại mô hình, các phần tử cần truy vết gồm:

- Trạng thái.
- Sự kiện hoặc thao tác.
- Chuyển tiếp.
- Guard hoặc điều kiện.
- Hành động và side effect.
- Bất biến.
- Thời hạn, giới hạn và biến dữ liệu.
- Nhánh lỗi hoặc ngoại lệ.
- Trạng thái khởi đầu và kết thúc.

Không phải trạng thái nào cũng có một requirement riêng. Một trạng thái có thể được suy ra từ nhiều quy tắc, nhưng nguồn suy luận phải được ghi rõ.

### 4.2. Ma trận yêu cầu đến mô hình

Ví dụ cho quy trình đơn hàng:

| Requirement ID | Quy tắc đã xác nhận | Phần tử mô hình | Mức truy vết |
|---|---|---|---|
| REQ-ORD-01 | Đơn mới được tạo ở trạng thái chờ thanh toán | ST-CREATED, TR-01 | Đầy đủ |
| REQ-PAY-02 | Thanh toán hợp lệ đưa đơn sang PAID | TR-03, guard G-PAY-01 | Đầy đủ |
| REQ-CAN-01 | Được hủy trước khi bàn giao | TR-05, guard G-CAN-01 | Một phần |
| REQ-CAN-03 | Đơn đã thanh toán được chấp nhận hủy phải tạo yêu cầu hoàn tiền | ACT-REFUND-01 | Thiếu liên kết trạng thái đích |
| REQ-DEL-04 | Đơn đã bàn giao không được hủy theo luồng thường | Chưa có | Chưa thể hiện |

Các mức có thể dùng:

- **Đầy đủ:** quy tắc và điều kiện cần thiết được thể hiện rõ.
- **Một phần:** có phần tử mô hình nhưng thiếu điều kiện, hành động hoặc nhánh.
- **Chưa thể hiện:** không tìm thấy phần tử mô hình tương ứng.
- **Chờ xác nhận:** yêu cầu chưa rõ hoặc nguồn mâu thuẫn.

### 4.3. Ma trận mô hình đến yêu cầu

| Model ID | Phần tử mô hình | Requirement nguồn | Đánh giá |
|---|---|---|---|
| ST-01 | CREATED | REQ-ORD-01 | Có căn cứ |
| ST-02 | PENDING_PAYMENT | REQ-ORD-01 | Có căn cứ |
| TR-03 | PENDING_PAYMENT → PAID | REQ-PAY-02 | Có căn cứ |
| TR-08 | CANCELLED → PENDING_PAYMENT | Không tìm thấy | Chuyển tiếp chưa có căn cứ |
| G-04 | attempts < 5 | Không tìm thấy quy tắc giới hạn | Giả định cần xác nhận |

Ma trận này giúp phát hiện phần tử mô hình thừa hoặc có căn cứ yếu. Nếu một chuyển tiếp không có requirement trực tiếp, có thể nó là hệ quả cần thiết của quy tắc khác; hãy ghi rõ lập luận và người phê duyệt.

### 4.4. Đánh giá độ bao phủ truy vết

Có thể báo cáo riêng:

\[
RequirementModelCoverage =
\frac{\text{Số yêu cầu trong phạm vi được mô hình thể hiện đầy đủ}}
{\text{Tổng số yêu cầu trong phạm vi}}
\times 100\%
\]

\[
ModelRequirementTraceability =
\frac{\text{Số phần tử mô hình có nguồn hoặc quyết định được phê duyệt}}
{\text{Tổng số phần tử mô hình cần truy vết}}
\times 100\%
\]

Hai tỷ lệ đo hai hướng khác nhau. Tỷ lệ yêu cầu được mô hình hóa cao không chứng minh mô hình không chứa chuyển tiếp thừa. Tỷ lệ phần tử mô hình có nguồn cao cũng không chứng minh mọi yêu cầu đã được thể hiện. Không gộp chúng thành một con số duy nhất.

Mẫu số phải được xác định rõ: chỉ tính yêu cầu trong phạm vi mô hình và phần tử mô hình cần truy vết. Các mục ngoài phạm vi hoặc đã bị thay thế cần được phân loại rõ thay vì âm thầm bỏ khỏi báo cáo.

## 5. Đối chiếu yêu cầu với mô hình trạng thái

Với mô hình trạng thái, việc đối chiếu cần xem xét không chỉ tên trạng thái mà cả sự kiện, điều kiện, hành động và kết quả.

### 5.1. Đối chiếu trạng thái

Với mỗi trạng thái, hỏi:

- Trạng thái này có được yêu cầu hoặc quy tắc nào hỗ trợ không?
- Định nghĩa có phân biệt được với trạng thái khác không?
- Điều kiện đi vào trạng thái có đúng không?
- Có dữ liệu hoặc hành vi quan sát được để xác định trạng thái không?
- Trạng thái có thể đạt tới theo một chuỗi hợp lệ không?
- Trạng thái có bị bỏ sót so với vòng đời nghiệp vụ không?
- Trạng thái kết thúc có đúng phạm vi không?

Tên trạng thái như FAILED, CLOSED hoặc DONE thường quá chung. Cần xác định thất bại ở bước nào, đóng vì lý do gì và đã hoàn tất nghiệp vụ nào.

### 5.2. Đối chiếu chuyển tiếp

Với mỗi chuyển tiếp, hỏi:

- Sự kiện kích hoạt có được yêu cầu cho phép không?
- Trạng thái nguồn có đúng không?
- Trạng thái đích có đúng không?
- Guard có đủ tất cả điều kiện không?
- Điều kiện biên có được xác định rõ không?
- Có chuyển tiếp nào bị bỏ sót khi điều kiện không đạt?
- Hành động và side effect có đúng không?
- Sự kiện lặp hoặc đến muộn có làm chuyển trạng thái sai không?

### 5.3. Đối chiếu chuyển tiếp không hợp lệ

Không chỉ kiểm tra những mũi tên có trong sơ đồ. Cần kiểm tra cả những sự kiện mà mô hình không cho phép.

Ví dụ, nếu đơn đã CANCELLED, mô hình không có chuyển tiếp payment_success. Điều đó có thể có nghĩa callback phải bị từ chối, bị ghi nhận để đối soát hoặc kích hoạt một quy trình xử lý ngoại lệ. Không có mũi tên không tự động xác định được hành vi cụ thể.

Đối chiếu yêu cầu phải làm rõ điều hệ thống cần làm khi nhận sự kiện đó. Nếu yêu cầu chưa nói, ghi nhận khoảng trống thay vì diễn giải sự im lặng của sơ đồ thành “bỏ qua”.

### 5.4. Đối chiếu guard và điều kiện biên

Guard cần được diễn đạt chính xác:

- amount == orderAmount hay amount >= orderAmount?
- Thời điểm hiện tại < deadline hay <= deadline?
- Số lần thử < maxAttempts hay <= maxAttempts?
- Vai trò là Admin hay Admin có quyền cụ thể?
- Đơn chưa bàn giao hay trạng thái vận chuyển bằng một giá trị nhất định?

Các toán tử, đơn vị, múi giờ, độ chính xác và cách xử lý null có thể thay đổi kết quả. Khi yêu cầu dùng từ mơ hồ như “trước hạn”, “đủ số lượng” hoặc “đã xác nhận”, cần yêu cầu định nghĩa có thể kiểm thử.

## 6. Đối chiếu các loại mô hình khác nhau

Không phải mô hình nào cũng là sơ đồ trạng thái. Cách đối chiếu phụ thuộc loại mô hình.

| Loại mô hình | Thành phần cần đối chiếu | Câu hỏi trọng tâm |
|---|---|---|
| State transition model | State, event, guard, action, transition | Mọi trạng thái và chuyển tiếp có đúng vòng đời không? |
| Decision table | Điều kiện, tổ hợp điều kiện, hành động | Có thiếu hoặc thừa rule combination không? |
| Activity / workflow model | Bước, nhánh, luồng song song, điểm kết thúc | Thứ tự và nhánh xử lý có đúng quy trình không? |
| Sequence model | Actor, message, thứ tự gọi, phản hồi | Tương tác giữa các thành phần có khớp hợp đồng không? |
| Data model | Entity, field, relationship, constraint | Dữ liệu và ràng buộc có phản ánh yêu cầu không? |
| Rule model | Điều kiện, biểu thức, kết quả | Logic và ưu tiên rule có đúng không? |
| Use case model | Actor, goal, main flow, alternative flow | Mục tiêu và luồng ngoại lệ có đầy đủ không? |

Ví dụ, một decision table có thể có đủ tổ hợp điều kiện nhưng hành động trong một cột vẫn sai theo requirement. Một sequence diagram có thể đúng thứ tự gọi nhưng bỏ sót phản hồi lỗi. Mỗi loại mô hình cần tiêu chí đối chiếu riêng.

### 6.1. Đối chiếu decision table

Với bảng quyết định, kiểm tra:

- Mỗi điều kiện có nguồn yêu cầu.
- Các giá trị Yes/No hoặc miền giá trị được định nghĩa rõ.
- Tổ hợp điều kiện hợp lệ và không hợp lệ được phân loại đúng.
- Mọi rule quan trọng đều có hành động.
- Không có hai rule chồng lấn nhưng cho kết quả mâu thuẫn.
- Không có tổ hợp cần xử lý nhưng bị bỏ trống.
- Thứ tự ưu tiên được quy định nếu nhiều rule cùng khớp.

### 6.2. Đối chiếu workflow hoặc activity model

Kiểm tra:

- Điểm bắt đầu và kết thúc.
- Bước bắt buộc.
- Nhánh điều kiện.
- Luồng lỗi và phục hồi.
- Bước song song và điều kiện đồng bộ.
- Vai trò chịu trách nhiệm.
- Điều kiện chuyển sang bước tiếp theo.
- Các bước có thể bị bỏ qua hoặc thực hiện lặp.

### 6.3. Đối chiếu sequence model

Kiểm tra:

- Actor và thành phần tham gia.
- Message và API operation.
- Thứ tự request/response.
- Điều kiện timeout hoặc retry.
- Mã lỗi và phản hồi.
- Ranh giới transaction.
- Tính idempotent.
- Thông điệp trùng hoặc đến sai thứ tự.

## 7. Phương pháp phát hiện sai lệch

Không nên chỉ đọc sơ đồ một lần rồi xác nhận. Kết hợp nhiều cách review để tìm các loại lỗi khác nhau.

### 7.1. Walkthrough theo từng yêu cầu

Chọn một requirement, lần theo các phần tử mô hình liên quan và mô phỏng một tình huống cụ thể.

Ví dụ:

- Yêu cầu: đơn đã thanh toán được hủy nếu chưa bàn giao.
- Tiền điều kiện: đơn ở PAID, chưa bàn giao.
- Sự kiện: khách hàng yêu cầu hủy.
- Guard: quyền khách hàng hợp lệ, trạng thái vận chuyển chưa bàn giao.
- Hành động: ghi nhận hủy và tạo yêu cầu hoàn tiền.
- Trạng thái đích: theo quy trình hủy/hoàn tiền đã phê duyệt.

Hỏi từng bước xem mô hình có thể biểu diễn đủ hay không. Nếu không, ghi nhận phần thiếu thay vì thêm chuyển tiếp tùy ý trong lúc review.

### 7.2. Walkthrough theo tình huống thực tế

Ngoài đi từ requirement, hãy chọn các kịch bản từ góc nhìn người dùng hoặc hệ thống:

- Luồng thành công bình thường.
- Người dùng hủy giữa chừng.
- Dịch vụ ngoài trả lỗi.
- Timeout rồi callback đến muộn.
- Sự kiện lặp.
- Quyền không đủ.
- Dữ liệu ở sát ngưỡng.
- Một bước thất bại sau khi bước trước đã tạo side effect.
- Hai thao tác cạnh tranh trên cùng tài nguyên.

Đi từ tình huống có thể làm lộ những yêu cầu chưa được tách thành rule.

### 7.3. Ma trận sự kiện–trạng thái

Liệt kê mọi trạng thái và sự kiện quan trọng. Với mỗi ô, ghi một trong các nhãn:

- Hợp lệ và có chuyển tiếp.
- Không được phép.
- No-op hoặc giữ trạng thái.
- Không áp dụng.
- Cần xử lý ngoại lệ.
- Chưa có đặc tả.

Các ô chưa có đặc tả là đầu mối cần làm rõ. Không tự động đổi mọi ô trống thành “không được phép”.

### 7.4. Phân tích khả năng đạt tới và đường cụt

Dùng phân tích đồ thị hoặc model checker để tìm:

- Trạng thái không thể đạt tới.
- Trạng thái không có đường thoát nhưng không được định nghĩa là kết thúc.
- Chuyển tiếp không thể thực hiện do guard mâu thuẫn.
- Vòng lặp không có điều kiện kết thúc.
- Trạng thái kết thúc vẫn có đường chuyển tiếp bất thường.
- Bất biến có thể bị vi phạm theo một chuỗi sự kiện.

Kết quả phân tích chỉ cho biết điều gì đúng theo mô hình đã mã hóa. Một trạng thái không thể đạt tới có thể là lỗi mô hình, nhưng cũng có thể là trạng thái dự phòng hoặc trạng thái chỉ đạt được từ hệ thống ngoài. Cần đối chiếu yêu cầu trước khi quyết định.

### 7.5. Mô phỏng và sinh chuỗi

Chạy mô phỏng hoặc sinh chuỗi sự kiện từ mô hình để kiểm tra các đường đi. So sánh mỗi chuỗi với kịch bản yêu cầu:

- Chuỗi có thể xảy ra trong nghiệp vụ không?
- Có thiếu bước bắt buộc không?
- Có cho phép sự kiện không được yêu cầu không?
- Trạng thái cuối có phù hợp không?
- Hành động có phát sinh đúng một lần không?

Mô phỏng là cách kiểm tra tính nhất quán và khám phá đường đi. Nó không chứng minh mô hình phù hợp yêu cầu nếu nguồn yêu cầu không được đưa vào quá trình đối chiếu.

### 7.6. Review độc lập

Người tạo mô hình thường có xu hướng nhìn thấy điều họ định diễn đạt. Một người review độc lập có thể phát hiện:

- Giả định không được ghi.
- Thuật ngữ mơ hồ.
- Trạng thái trùng nghĩa.
- Chuyển tiếp thừa.
- Nhánh ngoại lệ bị bỏ qua.
- Hành động phụ chưa được mô tả.

Với quy tắc quan trọng, nên có đại diện nghiệp vụ xác nhận ngữ nghĩa thay vì chỉ có người thiết kế mô hình tự duyệt.

## 8. Ví dụ thực hành: đối chiếu mô hình hủy đơn hàng

Ví dụ sau minh họa cách tìm sai lệch giữa yêu cầu và mô hình. Các mã, trạng thái và quy tắc là dữ liệu giả định để học phương pháp; dự án thực tế phải dùng requirement đã được phê duyệt.

### 8.1. Bộ yêu cầu nguồn

Giả sử các yêu cầu được xác nhận như sau:

| Requirement ID | Nội dung |
|---|---|
| REQ-ORD-01 | Đơn mới được tạo ở trạng thái PENDING_PAYMENT. |
| REQ-PAY-02 | Thanh toán hợp lệ khi đơn đang chờ đưa đơn sang PAID. |
| REQ-CAN-03 | Khách hàng có thể yêu cầu hủy khi đơn chưa được bàn giao cho đơn vị vận chuyển. |
| REQ-CAN-04 | Nếu đơn đã thanh toán và yêu cầu hủy được chấp nhận, hệ thống tạo yêu cầu hoàn tiền. |
| REQ-DEL-05 | Đơn đã bàn giao cho đơn vị vận chuyển không được hủy theo luồng thông thường. |
| REQ-EVT-06 | Callback thanh toán lặp không được ghi nhận thanh toán nhiều lần. |
| REQ-AUD-07 | Hệ thống lưu người yêu cầu và thời điểm hủy. |

Các yêu cầu này chưa nói rõ callback thanh toán thành công đến sau khi đơn đã hủy phải được xử lý thế nào. Đây là một điểm chưa đủ đặc tả, cần ghi nhận để hỏi chủ sở hữu nghiệp vụ.

### 8.2. Mô hình ban đầu cần review

Giả sử mô hình hiện tại có:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: payment_success
    PENDING_PAYMENT --> CANCELLED: cancel_order
    PAID --> CANCELLED: cancel_order
    CANCELLED --> PENDING_PAYMENT: payment_success
~~~

Mô hình có thể chạy và không có lỗi cú pháp. Tuy nhiên, khi đối chiếu với yêu cầu:

- Chuyển PENDING_PAYMENT → PAID chưa ghi guard xác thực callback.
- Chuyển PAID → CANCELLED chưa mô tả điều kiện chưa bàn giao.
- Chuyển PAID → CANCELLED chưa thể hiện hành động tạo yêu cầu hoàn tiền.
- Chuyển CANCELLED → PENDING_PAYMENT không có căn cứ và trái với cách hiểu thông thường về đơn đã hủy; cần hỏi lại thay vì tự kết luận.
- Không có điều kiện chặn hủy sau khi bàn giao.
- Không thể hiện audit data của yêu cầu hủy.
- Chưa có cách xử lý callback lặp.
- Chưa có quy tắc cho callback đến muộn sau hủy.

### 8.3. Ma trận đối chiếu

| Requirement | Mô hình hiện tại | Sai lệch | Hành động |
|---|---|---|---|
| REQ-ORD-01 | Trạng thái khởi đầu PENDING_PAYMENT | Không có | Giữ |
| REQ-PAY-02 | Có chuyển tiếp sang PAID, thiếu guard | Thiếu điều kiện xác thực | Bổ sung guard theo hợp đồng thanh toán |
| REQ-CAN-03 | Có chuyển tiếp hủy từ PENDING_PAYMENT và PAID | Thiếu điều kiện chưa bàn giao | Bổ sung guard trạng thái vận chuyển |
| REQ-CAN-04 | PAID → CANCELLED không có action hoàn tiền | Thiếu side effect | Bổ sung hành động tạo yêu cầu hoàn tiền |
| REQ-DEL-05 | Không có guard về bàn giao | Thiếu quy tắc chặn | Bổ sung nhánh từ chối hoặc hành vi được phê duyệt |
| REQ-EVT-06 | Không có xử lý callback lặp | Thiếu hành vi idempotent | Bổ sung xử lý sự kiện trùng |
| REQ-AUD-07 | Không có audit action | Thiếu bằng chứng nghiệp vụ | Bổ sung người yêu cầu và thời điểm |
| Chưa có requirement | CANCELLED → PENDING_PAYMENT | Chuyển tiếp chưa có căn cứ | Đánh dấu giả định; xác nhận hoặc loại bỏ |
| Chưa có requirement | Callback thành công đến sau hủy | Khoảng trống đặc tả | Yêu cầu quyết định nghiệp vụ |

### 8.4. Mô hình sau khi được xác nhận

Sau khi chủ sở hữu nghiệp vụ xác nhận các guard và quy tắc ngoại lệ, mô hình có thể được cập nhật. Ví dụ dưới đây giả định:

- Đơn chưa bàn giao có thể được hủy.
- Nếu đơn đã thanh toán, yêu cầu hủy được chấp nhận sẽ tạo yêu cầu hoàn tiền.
- Callback lặp được xử lý idempotent.
- Đơn đã bàn giao không thể hủy theo luồng thông thường.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: payment_success [verified]
    PENDING_PAYMENT --> CANCELLED: cancel_order [not handed over] / record_cancellation_audit
    PAID --> CANCELLED: cancel_order [not handed over] / record_cancellation_audit + create_refund_request
    PAID --> PAID: cancel_order [handed over] / reject
    PAID --> PAID: duplicate_payment_callback [idempotent]
~~~

Mô hình này vẫn cần thể hiện hoặc liên kết đến trạng thái giao hàng nếu trạng thái bàn giao thuộc một máy trạng thái độc lập. Guard not handed over phải truy vết đến nguồn dữ liệu vận chuyển có thẩm quyền. Quy tắc callback thành công đến sau khi đơn đã hủy và yêu cầu hủy lặp chưa có trong bộ yêu cầu nguồn; vì vậy chúng vẫn là điểm cần làm rõ, chưa được đưa thành chuyển tiếp chuẩn.

### 8.5. Test case sau đối chiếu

| Test ID | Initial state | Event / condition | Expected result | Requirement |
|---|---|---|---|---|
| TC-CAN-01 | PENDING_PAYMENT | Hủy khi chưa bàn giao | Đơn sang CANCELLED, lưu audit | REQ-CAN-03, REQ-AUD-07 |
| TC-CAN-02 | PAID | Hủy khi chưa bàn giao | Đơn sang CANCELLED, tạo một yêu cầu hoàn tiền | REQ-CAN-03, REQ-CAN-04 |
| TC-CAN-03 | PAID | Hủy khi đã bàn giao | Từ chối theo luồng hủy thông thường | REQ-DEL-05 |
| TC-CAN-04 | PAID | Callback thanh toán lặp | Giữ PAID, không ghi nhận thanh toán lần hai | REQ-EVT-06 |
| TC-CAN-05 | CANCELLED | Callback thanh toán đến muộn | Xử lý theo quyết định đối soát đã phê duyệt | Requirement cần bổ sung |
| TC-CAN-06 | CANCELLED | Yêu cầu hủy lặp | Không tạo audit hoặc yêu cầu hoàn tiền trùng ngoài chính sách | Quy tắc idempotency cần xác nhận |

TC-CAN-05 và TC-CAN-06 chưa nên được xem là test pass/fail chính thức nếu chưa có oracle được phê duyệt. Có thể giữ chúng ở trạng thái chờ làm rõ để đảm bảo khoảng trống không bị quên.

## 9. Phân loại sai lệch giữa yêu cầu và mô hình

Dùng taxonomy nhất quán giúp nhóm trao đổi và xử lý nhanh hơn.

| Loại sai lệch | Mô tả | Ví dụ |
|---|---|---|
| Missing requirement mapping | Yêu cầu không có phần tử mô hình tương ứng | Không mô hình hóa timeout |
| Missing condition | Có chuyển tiếp nhưng thiếu guard | Cho hủy mà không xét đã bàn giao |
| Missing action | Trạng thái đích đúng nhưng thiếu side effect | Hủy đơn đã thanh toán nhưng không tạo hoàn tiền |
| Incorrect transition | Nguồn hoặc đích sai | Đơn đã hủy có thể quay lại chờ thanh toán |
| Extra transition | Mô hình cho phép hành vi không có căn cứ | Member có thể phê duyệt |
| Incorrect guard | Điều kiện sai toán tử, dữ liệu hoặc quyền | Cho retry khi attempts bằng giới hạn |
| Incorrect state meaning | Trạng thái mơ hồ hoặc trùng nghĩa | CLOSED vừa là hủy vừa là hoàn tất |
| Missing negative behavior | Không mô tả xử lý sự kiện bị cấm | Nhận callback sau trạng thái kết thúc |
| Missing timing rule | Thiếu timeout, deadline hoặc thứ tự | Không rõ callback đến đúng hạn được xử lý ra sao |
| Missing invariant | Không bảo vệ điều kiện luôn đúng | Một giao dịch bị thu tiền hai lần |
| Ambiguous source | Yêu cầu mơ hồ hoặc mâu thuẫn | Hai tài liệu quy định thời hạn khác nhau |
| Stale model | Mô hình chưa cập nhật theo requirement mới | Quy trình mới có hoàn tiền nhưng mô hình cũ không có |

Không phải mọi sai lệch đều là lỗi implementation. Phân loại trước để biết cần sửa mô hình, làm rõ yêu cầu hay mở defect cho hệ thống.

## 10. Xử lý giả định và yêu cầu chưa rõ

Mô hình thường cần giả định để tiến hành thiết kế. Vấn đề không nằm ở việc có giả định, mà ở việc giả định bị ẩn hoặc bị coi như quy tắc đã phê duyệt.

### 10.1. Ghi nhận giả định

Mỗi giả định cần có:

- Assumption ID.
- Nội dung giả định.
- Lý do cần giả định.
- Phần tử mô hình bị ảnh hưởng.
- Rủi ro nếu giả định sai.
- Người chịu trách nhiệm xác nhận.
- Trạng thái: Open, Confirmed, Rejected hoặc Superseded.
- Quyết định và ngày xác nhận.

Ví dụ:

| Assumption ID | Giả định | Ảnh hưởng | Trạng thái |
|---|---|---|---|
| ASM-01 | Callback đến sau khi hủy sẽ vào đối soát | TR-LATE-01 | Open |
| ASM-02 | Hủy đơn đã thanh toán tạo yêu cầu hoàn tiền | ACT-REFUND-01 | Confirmed |
| ASM-03 | Yêu cầu hủy lặp không tạo side effect mới | TR-CANCEL-DUP | Open |

Chỉ giả định đã được xác nhận mới được dùng làm oracle chuẩn. Giả định mở có thể hỗ trợ khám phá nhưng phải được đánh dấu trong test artifact.

### 10.2. Câu hỏi làm rõ tốt

Câu hỏi nên mô tả điều kiện và kết quả cần quyết định:

- Nếu callback thành công đến sau khi đơn đã hủy, hệ thống phải đối soát, hoàn tiền hay từ chối?
- Thời điểm bàn giao được xác định khi tạo nhãn hay khi đơn vị vận chuyển xác nhận nhận hàng?
- Hủy đơn đã thanh toán có tạo yêu cầu hoàn tiền tự động hay cần phê duyệt?
- Khi hai yêu cầu hủy và bàn giao xảy ra đồng thời, nguồn thời gian hoặc transaction nào quyết định?
- Có cho phép retry khi số lần thử bằng giới hạn tối đa không?

Tránh câu hỏi chung như “luồng này xử lý thế nào?” vì khó nhận được quyết định có thể kiểm thử.

### 10.3. Trạng thái chờ làm rõ

Nếu chưa có quyết định:

- Đánh dấu phần tử mô hình liên quan là TBD hoặc Pending clarification.
- Không dùng phần tử đó làm oracle pass/fail.
- Ghi test case khám phá nếu cần quan sát hành vi hiện tại.
- Liên kết câu hỏi với requirement và model ID.
- Theo dõi người quyết định và thời hạn cần phản hồi.
- Cập nhật mô hình, test và truy vết sau khi có quyết định.

Không xóa câu hỏi chỉ vì test đã được sinh hoặc một cách xử lý đã xuất hiện trong implementation.

## 11. Dùng mô hình để sinh test sau khi đã đối chiếu

Sau khi mô hình được review và xác nhận, có thể dùng nó để sinh test. Tuy nhiên, mỗi test vẫn cần liên kết với nguồn yêu cầu độc lập.

### 11.1. Quy trình sinh test có kiểm soát

1. Chọn phiên bản mô hình đã được phê duyệt.
2. Xác định phạm vi trạng thái, chuyển tiếp, guard và hành động.
3. Chọn tiêu chí bao phủ: state, transition, transition pair, path hoặc guard.
4. Sinh chuỗi và test data từ mô hình.
5. Gắn requirement ID và model element ID cho từng test.
6. Xác định expected result từ requirement hoặc oracle được phê duyệt.
7. Review các test được sinh để phát hiện giả định hoặc đường đi không hợp lệ.
8. Bổ sung test requirement-based cho phần chưa được mô hình hóa.
9. Ghi nhận coverage của mô hình và coverage yêu cầu riêng.
10. Thực thi và phân loại sai lệch giữa model, requirement và implementation.

### 11.2. Không dùng model output làm oracle duy nhất

Nếu test được sinh từ mô hình và expected result cũng chỉ được đọc từ chính mô hình, có thể tạo ra vòng lặp tự xác nhận: mô hình nói A, test mong đợi A, hệ thống trả A, test pass. Nhưng nếu yêu cầu thực tế là B, toàn bộ quy trình vẫn sai.

Vì vậy, expected result phải được đối chiếu với requirement có thẩm quyền hoặc oracle độc lập. Với test model-based, lưu cả:

- Model version.
- Model element hoặc transition ID.
- Requirement ID.
- Test generation rule.
- Expected result source.
- Assumption hoặc constraint áp dụng.

### 11.3. Test từ mô hình và test từ yêu cầu bổ sung nhau

| Nguồn thiết kế test | Mục tiêu | Ví dụ |
|---|---|---|
| Model-based | Bao phủ trạng thái, chuyển tiếp và chuỗi | Mọi chuyển tiếp thanh toán hợp lệ |
| Requirement-based | Kiểm tra từng quy tắc đã nêu | Quyền hủy đơn trước bàn giao |
| Risk-based | Ưu tiên tình huống có tác động cao | Callback đến muộn sau khi hủy |
| Exploratory | Khám phá khoảng trống hoặc hành vi bất ngờ | Hai sự kiện cạnh tranh |
| Regression | Giữ bằng chứng cho lỗi từng xảy ra | Thu tiền lặp do webhook trùng |

Không ép mọi yêu cầu vào mô hình nếu cách biểu diễn không phù hợp. Có thể giữ một số test requirement-based hoặc risk-based riêng và liên kết chúng với mô hình ở mức phù hợp.

## 12. Kiểm tra tính đầy đủ và nhất quán của mô hình

Ngoài đối chiếu nội dung, cần kiểm tra cấu trúc mô hình.

### 12.1. Kiểm tra tính đầy đủ

- Mỗi requirement trong phạm vi có liên kết đến phần tử mô hình hoặc có lý do loại trừ.
- Mọi trạng thái cần thiết đều có định nghĩa.
- Các sự kiện chính và ngoại lệ được xem xét.
- Guard có đủ điều kiện.
- Side effect quan trọng được mô tả.
- Trạng thái kết thúc và hành vi sau kết thúc rõ ràng.
- Các nhánh lỗi, timeout và retry được đánh giá.
- Các biến dữ liệu có miền và giới hạn.
- Mọi điểm chưa rõ được ghi nhận.

### 12.2. Kiểm tra tính nhất quán

- Cùng một trạng thái không có hai định nghĩa mâu thuẫn.
- Một chuyển tiếp không có hai kết quả đích khác nhau trong cùng điều kiện.
- Guard không tự mâu thuẫn hoặc không thể thỏa mãn ngoài ý muốn.
- Các hành động không vi phạm bất biến.
- Trạng thái kết thúc không nhận chuyển tiếp thông thường ngoài quy tắc đã xác nhận.
- Mô hình trạng thái riêng không mâu thuẫn với mô hình thanh toán hoặc giao hàng.
- Sơ đồ, bảng và tài liệu mô tả cùng phiên bản.
- Tên và ID phần tử được dùng nhất quán trong test.

### 12.3. Kiểm tra khả năng đạt tới

Một trạng thái không thể đạt tới có thể chỉ ra:

- Thiếu chuyển tiếp.
- Guard quá chặt.
- Trạng thái khởi đầu sai.
- Sự kiện chưa được mô hình hóa.
- Trạng thái dự phòng không thuộc phạm vi.
- Một yêu cầu bị diễn giải sai.

Không tự động xóa trạng thái không thể đạt tới. Hãy xác định trạng thái đó có được yêu cầu hay chỉ là giả định trong mô hình.

### 12.4. Kiểm tra trạng thái không có lối ra

Một trạng thái không có chuyển tiếp đi ra có thể là trạng thái kết thúc hợp lệ. Nếu không phải trạng thái kết thúc, cần hỏi:

- Có thiếu sự kiện tiếp tục không?
- Có thiếu timeout hoặc phục hồi không?
- Đối tượng có bị kẹt vĩnh viễn không?
- Trạng thái đó chỉ là trạng thái trung gian nội bộ?
- Có quy trình bên ngoài xử lý tiếp không?

Kết quả phân tích đồ thị cần được diễn giải theo nghiệp vụ, không chỉ theo số cạnh.

## 13. Quản lý sai lệch và thay đổi mô hình

Khi phát hiện sai lệch, cần có quy trình để sửa đúng artifact và bảo toàn lịch sử quyết định.

### 13.1. Phân loại nơi cần sửa

| Phát hiện | Hành động phù hợp |
|---|---|
| Yêu cầu rõ, mô hình thiếu hoặc sai | Sửa mô hình và cập nhật truy vết |
| Mô hình phù hợp yêu cầu, implementation sai | Mở defect cho implementation |
| Yêu cầu mơ hồ hoặc mâu thuẫn | Tạo clarification item, chưa chốt oracle |
| Mô hình có phần tử không có căn cứ | Xác nhận giả định, bổ sung nguồn hoặc loại bỏ |
| Requirement mới thay đổi hành vi | Đánh giá tác động, cập nhật mô hình và test |
| Test sinh ra không đúng với model version | Kiểm tra generator, cấu hình và artifact test |

Không sửa mô hình chỉ để làm cho test hiện tại pass. Không sửa expected result chỉ để khớp implementation khi chưa có quyết định yêu cầu.

### 13.2. Đánh giá tác động khi yêu cầu thay đổi

Khi một requirement thay đổi, tìm các liên kết:

- Trạng thái hoặc chuyển tiếp bị ảnh hưởng.
- Guard và action liên quan.
- Các mô hình khác phụ thuộc.
- Test case đã sinh.
- Test regression.
- Data setup và automation.
- Báo cáo coverage.
- Tài liệu hoặc quyết định liên quan.

Ví dụ, nếu ngưỡng retry thay đổi từ 3 lên 5, cần cập nhật guard, test ở các giá trị ngay dưới/tại/vượt giới hạn, chuỗi retry, báo cáo coverage và mọi test phụ thuộc.

### 13.3. Phiên bản hóa

Nên quản lý phiên bản riêng hoặc liên kết phiên bản giữa:

- Requirement baseline.
- Model artifact.
- Test design.
- Test data.
- Test generation configuration.
- Kết quả thực thi.

Mỗi test run cần biết được nó được tạo từ model version nào và requirement baseline nào. Nếu không, kết quả pass ở phiên bản cũ có thể bị hiểu nhầm là bằng chứng cho yêu cầu mới.

### 13.4. Ghi nhận quyết định

Một quyết định sửa mô hình nên ghi:

- Sai lệch phát hiện.
- Requirement nguồn.
- Model element bị ảnh hưởng.
- Mô hình trước và sau.
- Người xác nhận.
- Lý do thay đổi.
- Test case cần thêm, sửa hoặc retire.
- Coverage trước và sau.
- Phiên bản hiệu lực.

Lịch sử này giúp reviewer hiểu vì sao một đường đi được thêm hoặc bỏ, đồng thời tránh lặp lại tranh luận cũ.

## 14. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi mô hình là nguồn chân lý | Test sinh ra có thể xác nhận hành vi sai | Đối chiếu mô hình với requirement đã phê duyệt |
| Chỉ kiểm tra cú pháp và cấu trúc | Mô hình hợp lệ về hình thức nhưng sai nghiệp vụ | Thực hiện cả verification và validation |
| Chỉ truy vết từ yêu cầu sang mô hình | Bỏ sót chuyển tiếp hoặc guard tự thêm | Truy vết hai chiều |
| Dùng tài liệu nháp làm oracle | Kết luận test không ổn định | Xác định nguồn có thẩm quyền và phiên bản |
| Bỏ qua chuyển tiếp không hợp lệ | Không phát hiện hành vi bị cấm | Review cả sự kiện không được phép ở từng trạng thái |
| Không kiểm tra guard | Mô hình chấp nhận sai quyền, ngưỡng hoặc điều kiện | Tách và kiểm tra từng điều kiện guard |
| Chỉ kiểm tra trạng thái đích | Bỏ sót side effect hoặc bất biến bị vi phạm | Kiểm tra action, dữ liệu và tác động phụ |
| Coi ô trống là Not allowed | Biến thiếu đặc tả thành quy tắc ngầm | Phân biệt Not allowed, N/A, No-op và TBD |
| Giữ giả định mà không đánh dấu | Giả định bị xem như yêu cầu | Quản lý assumption và người xác nhận |
| Dùng model output làm oracle duy nhất | Tạo vòng lặp tự xác nhận | Đối chiếu expected result với nguồn độc lập |
| Xóa trạng thái không thể đạt tới ngay | Có thể xóa nhầm trạng thái dự phòng hoặc trạng thái ngoài phạm vi | Điều tra nguồn và phạm vi trước khi sửa |
| Không cập nhật test sau khi model đổi | Test và mô hình không còn đồng bộ | Phân tích tác động và phiên bản hóa |
| Báo một tỷ lệ coverage duy nhất | Che khuất thiếu sót ở từng hướng truy vết | Báo riêng requirement-to-model và model-to-requirement |

## 15. Quy trình thực hành từ yêu cầu đến mô hình được xác nhận

Có thể áp dụng trình tự sau:

1. **Chốt nguồn:** xác định requirement baseline, phiên bản và người có thẩm quyền.
2. **Tách quy tắc:** chuyển câu yêu cầu thành các quy tắc nguyên tử có ID.
3. **Xác định phạm vi mô hình:** đối tượng, luồng, ngoại lệ và phần không thuộc phạm vi.
4. **Đọc mô hình hiện tại:** liệt kê trạng thái, chuyển tiếp, guard, action và biến dữ liệu.
5. **Lập truy vết hai chiều:** requirement-to-model và model-to-requirement.
6. **Walkthrough theo yêu cầu:** lần theo từng rule trong mô hình.
7. **Walkthrough theo kịch bản:** kiểm tra luồng chính, lỗi, timeout, retry và sự kiện trùng.
8. **Review chuyển tiếp âm:** xác định hành vi bị cấm và hành vi chưa rõ.
9. **Kiểm tra cấu trúc:** tính nhất quán, khả năng đạt tới, trạng thái kết thúc và bất biến.
10. **Ghi sai lệch:** phân loại missing, extra, incorrect, ambiguous hoặc stale.
11. **Xác nhận giả định:** đưa câu hỏi đến đúng chủ sở hữu nghiệp vụ.
12. **Sửa mô hình:** chỉ cập nhật theo quyết định đã có căn cứ.
13. **Review lại:** kiểm tra cả hai chiều và đối chiếu các biểu diễn liên quan.
14. **Phê duyệt phiên bản:** xác định model version đủ điều kiện sinh test.
15. **Sinh và truy vết test:** liên kết model element, requirement và expected result.
16. **Đánh giá coverage:** báo riêng coverage mô hình, coverage yêu cầu và kết quả thực thi.

## 16. Mẫu biểu dùng trong thực tế

### 16.1. Mẫu ma trận requirement-to-model

| Requirement ID | Requirement summary | Model element ID | Coverage | Evidence / Comment |
|---|---|---|---|---|
| REQ-001 | Quy tắc nghiệp vụ 1 | ST-01, TR-01 | Full / Partial / Missing | Bằng chứng hoặc khoảng trống |
| REQ-002 | Quy tắc nghiệp vụ 2 | G-02, ACT-02 | Full / Partial / Missing | Bằng chứng hoặc khoảng trống |

### 16.2. Mẫu ma trận model-to-requirement

| Model element ID | Element type | Requirement / Decision ID | Rationale | Approval |
|---|---|---|---|---|
| ST-01 | State | REQ-001 | Trạng thái được yêu cầu | Approved |
| TR-02 | Transition | DEC-004 | Hệ quả của quy tắc đã xác nhận | Approved |
| G-03 | Guard | ASM-002 | Giả định đang chờ xác nhận | Pending |

### 16.3. Mẫu log sai lệch

| Field | Nội dung |
|---|---|
| Discrepancy ID | MD-001 |
| Requirement ID | REQ-001 |
| Model element ID | TR-03 |
| Type | Missing condition / Extra transition / Incorrect action |
| Description | Mô tả sai lệch có thể tái hiện |
| Impact | Ảnh hưởng đến hành vi hoặc coverage |
| Decision owner | Vai trò chịu trách nhiệm xác nhận |
| Resolution | Sửa model / sửa requirement / mở defect / chờ làm rõ |
| Status | Open / Confirmed / Resolved / Deferred |
| Evidence | Link requirement, sơ đồ, bảng và test liên quan |

### 16.4. Mẫu test case có nguồn oracle độc lập

| Field | Nội dung |
|---|---|
| Test Case ID | TC-MBT-001 |
| Requirement ID | REQ-001 |
| Model version | MODEL-v1.2 |
| Model element ID | TR-01 |
| Initial state | STATE_A |
| Event / Input | EVENT_X |
| Guard data | Dữ liệu kiểm tra điều kiện |
| Expected result | Kết quả lấy từ requirement đã phê duyệt |
| Oracle source | Requirement ID, phiên bản, acceptance criterion |
| Generated by | Generator / Manual |
| Assumption | Assumption ID hoặc None |
| Evidence | Response, state, record và side effect |

### 16.5. Mẫu biên bản review mô hình

| Hạng mục | Kết quả | Ghi chú |
|---|---|---|
| Requirement baseline | Approved / Pending | Phiên bản nguồn |
| Requirement-to-model trace | Full / Partial / Gap | Các requirement còn thiếu |
| Model-to-requirement trace | Full / Partial / Unjustified | Phần tử chưa có căn cứ |
| Internal consistency | Pass / Fail | Lỗi cấu trúc và logic |
| Scenario walkthrough | Pass / Gap | Kịch bản chưa biểu diễn |
| Negative behavior | Pass / Gap / TBD | Sự kiện bị cấm hoặc ngoại lệ |
| Assumptions | Closed / Open | Giả định chưa xác nhận |
| Model version | Version ID | Phiên bản được review |
| Approval | Approved / Rework / Conditional | Người xác nhận và phạm vi |

## 17. Checklist trước khi dùng mô hình để sinh test

- [ ] Nguồn yêu cầu và phiên bản áp dụng đã được xác định.
- [ ] Các quy tắc quan trọng đã được tách thành requirement hoặc rule có ID.
- [ ] Phạm vi mô hình và phần ngoài phạm vi được nêu rõ.
- [ ] Mọi trạng thái quan trọng có định nghĩa và căn cứ.
- [ ] Mọi chuyển tiếp có nguồn yêu cầu hoặc quyết định được phê duyệt.
- [ ] Guard, toán tử, đơn vị và điều kiện biên được diễn đạt rõ.
- [ ] Hành động và side effect được đối chiếu với quy tắc nguồn.
- [ ] Có truy vết từ yêu cầu đến mô hình.
- [ ] Có truy vết ngược từ mô hình về yêu cầu hoặc quyết định.
- [ ] Các chuyển tiếp thừa hoặc giả định chưa xác nhận được đánh dấu.
- [ ] Hành vi của sự kiện không hợp lệ, lặp, đến muộn và timeout đã được xem xét.
- [ ] Mô hình không có mâu thuẫn nội tại chưa giải quyết.
- [ ] Trạng thái không thể đạt tới hoặc không có lối ra đã được điều tra.
- [ ] Walkthrough theo yêu cầu và theo kịch bản đã được thực hiện.
- [ ] Tỷ lệ requirement-to-model và model-to-requirement được báo cáo riêng nếu dùng.
- [ ] Expected result của test có oracle từ requirement hoặc nguồn độc lập.
- [ ] Test sinh ra liên kết với model version và requirement ID.
- [ ] Giả định mở không bị dùng làm oracle chính thức.
- [ ] Sai lệch và quyết định sửa mô hình có lịch sử.
- [ ] Phiên bản mô hình được phê duyệt trước khi dùng làm cơ sở sinh test.

## Kết luận

Mô hình là công cụ biểu diễn cách hiểu về hệ thống, không phải bằng chứng tự thân rằng cách hiểu đó đúng. Verification kiểm tra tính nhất quán và cấu trúc của mô hình; validation đối chiếu mô hình với yêu cầu và quy tắc nghiệp vụ có thẩm quyền. Cả hai đều cần thiết trước khi dùng mô hình làm cơ sở sinh test.

Truy vết hai chiều giúp phát hiện cả yêu cầu bị bỏ sót lẫn phần tử mô hình không có căn cứ. Walkthrough theo yêu cầu, walkthrough theo kịch bản, phân tích chuyển tiếp âm, mô phỏng và kiểm tra bất biến giúp tìm ra các khoảng trống mà coverage được tính từ mô hình đơn thuần không thể cho thấy. Khi sai lệch hoặc giả định chưa rõ, hãy ghi nhận và xác nhận trước khi chốt oracle. Test case cuối cùng cần liên kết được với requirement, model version và nguồn expected result độc lập.

