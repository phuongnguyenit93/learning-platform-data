# Chọn phần tự động hóa và phần cần đánh giá bởi con người

Không phải mọi hoạt động kiểm thử đều nên được tự động hóa. Một số kiểm tra có quy tắc rõ, đầu vào kiểm soát được và kết quả có thể xác định bằng máy; những kiểm tra khác cần người quan sát, đặt câu hỏi, hiểu ngữ cảnh hoặc đánh giá trải nghiệm. Nếu tự động hóa sai chỗ, nhóm có thể tốn nhiều công sức duy trì script nhưng vẫn bỏ sót lỗi quan trọng. Nếu chỉ kiểm tra thủ công, các phép kiểm tra lặp lại có thể chậm, thiếu nhất quán và khó chạy đủ thường xuyên.

**Lựa chọn tự động hóa** là quyết định phần nào của hoạt động kiểm thử nên được thực thi bằng công cụ, phần nào cần con người trực tiếp đánh giá và phần nào phù hợp với mô hình kết hợp. Quyết định này cần dựa trên mục tiêu kiểm thử, tính ổn định của quy tắc, khả năng quan sát kết quả, tần suất thực hiện, rủi ro, chi phí xây dựng và bảo trì, cùng giá trị của phán đoán con người.

Trong module **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Vì vậy, việc chọn tự động hóa hay đánh giá thủ công cũng phải được thiết kế như một quyết định có căn cứ: xác định rủi ro, bằng chứng cần thu thập, tiêu chí đạt và người chịu trách nhiệm.

## 1. Tự động hóa kiểm thử và đánh giá bởi con người

Tự động hóa kiểm thử sử dụng chương trình, framework hoặc công cụ để chuẩn bị dữ liệu, thực hiện thao tác, thu thập kết quả và so sánh với oracle. Con người thiết kế, review, diễn giải và chịu trách nhiệm về phạm vi cũng như kết luận.

Đánh giá bởi con người là hoạt động người kiểm thử trực tiếp quan sát và diễn giải hành vi của sản phẩm. Họ có thể thay đổi cách khám phá dựa trên điều vừa quan sát, nhận ra dấu hiệu bất thường chưa được mô tả trước và cân nhắc nhiều yếu tố ngữ cảnh.

Hai cách tiếp cận có mục tiêu chung là tìm bằng chứng về chất lượng, nhưng phù hợp với các loại câu hỏi khác nhau.

| Khía cạnh | Tự động hóa | Đánh giá bởi con người |
|---|---|---|
| Thực thi lặp lại | Nhanh và nhất quán khi môi trường ổn định | Tốn thời gian, kết quả có thể khác giữa người thực hiện |
| Quy tắc rõ ràng | Phù hợp với assertion có thể xác định | Có thể thực hiện nhưng khó mở rộng số lần |
| Phán đoán theo ngữ cảnh | Hạn chế nếu chưa mô hình hóa được quy tắc | Có thể cân nhắc mục đích, bối cảnh và trải nghiệm |
| Khám phá ngoài dự kiến | Thường đi theo đường đã lập trình | Có thể đổi hướng khi thấy tín hiệu mới |
| Số lượng trường hợp | Có thể chạy nhiều trường hợp với dữ liệu đa dạng | Số trường hợp bị giới hạn bởi thời gian |
| Bảo trì | Cần cập nhật script, fixture và môi trường | Cần kỹ năng, ghi chép và duy trì kiến thức |
| Bằng chứng | Log, report, trace, snapshot và kết quả assertion | Ghi chú, quan sát, ảnh, video và lập luận |
| Khả năng chạy liên tục | Có thể tích hợp vào pipeline | Cần lịch và người thực hiện |

Tự động hóa không loại bỏ trách nhiệm đánh giá. Một test tự động có thể pass vì oracle yếu, dữ liệu không đại diện hoặc script không đi qua hành vi cần kiểm tra. Tương tự, kiểm thử thủ công không mặc nhiên sâu hơn; nếu người kiểm thử chỉ lặp lại một kịch bản mà không đặt câu hỏi, hoạt động đó có thể không phát hiện thêm rủi ro.

## 2. Bắt đầu từ mục tiêu và rủi ro

Không nên bắt đầu bằng câu hỏi “Có thể viết script cho chức năng này không?”. Hãy bắt đầu bằng:

- Rủi ro nào cần giảm?
- Ai hoặc thành phần nào có thể chịu tác động?
- Hành vi nào cần được xác minh?
- Kết quả đúng có thể mô tả thành quy tắc rõ ràng không?
- Có thể quan sát kết quả bằng dữ liệu hoặc tín hiệu đáng tin cậy không?
- Cần kiểm tra thường xuyên đến mức nào?
- Con người có thể phát hiện điều gì mà script chưa mô tả được?

Ví dụ, với chức năng thanh toán, các rủi ro khác nhau cần cách kiểm tra khác nhau:

- Tổng tiền và phí phải tính đúng: thường phù hợp với test tự động có dữ liệu biên và oracle chính xác.
- Retry không được tạo giao dịch trùng: phù hợp với test tự động, có thể kiểm tra ledger và idempotency record.
- Người dùng có hiểu thông báo khi thanh toán thất bại không: cần đánh giá trải nghiệm và ngôn ngữ bởi con người.
- Quy trình xử lý tranh chấp có dễ hiểu với nhân viên hỗ trợ không: có thể cần usability test, phỏng vấn hoặc mô phỏng nghiệp vụ.

Một tính năng thường có nhiều lớp rủi ro. Không cần chọn một phương thức duy nhất cho toàn bộ tính năng.

## 3. Tiêu chí nhận diện ứng viên tự động hóa

Một test thường là ứng viên tốt khi có nhiều đặc điểm sau:

1. Quy tắc nghiệp vụ hoặc kỹ thuật rõ ràng.
2. Đầu vào và trạng thái ban đầu có thể tạo lặp lại.
3. Kết quả mong đợi có thể quan sát và xác minh bằng máy.
4. Thao tác được thực hiện thường xuyên.
5. Test có giá trị hồi quy sau nhiều lần thay đổi.
6. Số lượng tổ hợp hoặc dữ liệu cần kiểm tra lớn.
7. Việc thực hiện thủ công dễ sai hoặc tốn thời gian.
8. Môi trường và dependency có thể kiểm soát hoặc thay thế bằng test double phù hợp.
9. Script có thể ổn định qua các thay đổi giao diện không liên quan.
10. Chi phí xây dựng và bảo trì thấp hơn lợi ích dài hạn.

Không cần mọi điều kiện đều đúng. Đây là tập tiêu chí để đánh giá, không phải một luật cứng.

### 3.1. Quy tắc rõ và có thể quyết định

Ví dụ:

- Nếu số lượng bằng 0 thì không cho đặt hàng.
- Nếu version gửi lên khác version hiện tại thì trả conflict.
- Nếu tổng tiền sau giảm giá nhỏ hơn ngưỡng miễn phí vận chuyển thì tính phí.
- Nếu user không có quyền đọc hóa đơn thì không trả dữ liệu hóa đơn.

Những quy tắc này có thể chuyển thành bảng quyết định, điều kiện hoặc invariant. Máy có thể đánh giá kết quả nếu đầu vào và oracle được xác định.

Ngược lại, câu hỏi “Trang này có tạo cảm giác tin cậy không?” chưa có một oracle máy đủ rõ nếu nhóm chưa xác định các tiêu chí đo hoặc dữ liệu khảo sát phù hợp. Người kiểm thử có thể đánh giá bằng phương pháp định tính hoặc nghiên cứu người dùng.

### 3.2. Tần suất và khả năng tái sử dụng

Một test chạy mỗi lần build, mỗi lần deploy hoặc mỗi ngày có thể tạo giá trị tích lũy lớn. Một test chỉ chạy một lần cho một quyết định hiếm có thể không đáng đầu tư script, trừ khi hậu quả rủi ro rất cao.

Hãy xét:

- Số lần chạy dự kiến trong một tháng hoặc một năm.
- Số nhánh và bộ dữ liệu cần lặp.
- Số phiên bản hoặc môi trường cần xác minh.
- Số người cần thực hiện nếu làm thủ công.
- Thời gian thực hiện và thời gian phân tích kết quả.

Tần suất cao thường làm tăng lợi ích tự động hóa, nhưng không bù được một oracle sai hoặc một test quá mong manh.

### 3.3. Khả năng kiểm soát đầu vào và trạng thái

Test tự động cần tạo được trạng thái ban đầu đáng tin cậy. Nếu test phụ thuộc dữ liệu dùng chung, thời gian thực, dịch vụ ngoài không ổn định hoặc trạng thái không thể reset, kết quả có thể dao động.

Có thể cải thiện bằng:

- Fixture và factory tạo dữ liệu riêng.
- Seed cố định cho dữ liệu ngẫu nhiên.
- Clock abstraction để điều khiển thời gian.
- Fake hoặc stub cho dependency ngoài.
- Sandbox hoặc tenant riêng.
- API chuẩn bị dữ liệu dành cho test.
- Cleanup có kiểm soát sau mỗi lần chạy.

Nếu không thể kiểm soát dependency, cần cân nhắc test contract, test tích hợp có giới hạn hoặc đánh giá thủ công có chuẩn bị thay vì cố ép một E2E test mong manh.

### 3.4. Oracle có thể kiểm tra được

Test tự động cần biết điều gì chứng minh kết quả đúng. Oracle có thể là:

- Giá trị trả về hoặc HTTP status.
- Trạng thái database.
- Sự kiện được phát.
- Số lượng bản ghi hoặc tổng ledger.
- Trạng thái quyền truy cập.
- Invariant trên nhiều tài nguyên.
- Thời gian hoàn tất hoặc resource metric.

Nếu chỉ kiểm tra “trang đã mở” trong khi yêu cầu là “người dùng có thể hoàn thành giao dịch mà không bị tính phí hai lần”, oracle chưa đủ.

## 4. Những phần thường cần con người đánh giá

Con người có lợi thế khi tiêu chí phụ thuộc vào ngữ cảnh, cảm nhận, diễn giải hoặc phát hiện vấn đề chưa được dự đoán.

Những hoạt động thường cần người đánh giá:

- Khả năng sử dụng và mức độ dễ hiểu của quy trình.
- Tính rõ ràng, phù hợp và nhất quán của nội dung.
- Thẩm mỹ và bố cục giao diện.
- Khả năng tiếp cận trong những tình huống cần quan sát và diễn giải.
- Khả năng khám phá các đường đi bất ngờ.
- Sự phù hợp với quy trình thực tế của người dùng.
- Mức độ tin cậy và cảm giác an toàn.
- Các quyết định nghiệp vụ mơ hồ hoặc chưa được đặc tả đầy đủ.
- Chất lượng thông tin giải thích khi xảy ra lỗi.

Đây không có nghĩa mọi kiểm tra giao diện, accessibility hoặc nội dung đều phải thủ công. Nhiều quy tắc có thể tự động hóa, còn phần phán đoán cần con người.

### 4.1. Usability và trải nghiệm

Máy có thể kiểm tra:

- Nút có tồn tại và có thể kích hoạt.
- Label có được gắn với input.
- Luồng có chuyển đến trang đúng.
- Form hiển thị lỗi theo selector đã biết.
- Thời gian phản hồi dưới một ngưỡng.

Con người cần đánh giá:

- Người dùng có hiểu phải làm gì tiếp theo không?
- Thông báo lỗi có giải thích cách khắc phục không?
- Luồng có gây nhầm lẫn hoặc tạo áp lực không cần thiết không?
- Người dùng có hoàn thành mục tiêu mà không cần trợ giúp không?
- Các bước có phù hợp với ngữ cảnh sử dụng thực tế không?

Một kiểm tra tự động xác nhận nút “Thanh toán” có mặt không chứng minh người dùng hiểu số tiền cuối cùng hoặc điều kiện hoàn tiền.

### 4.2. Exploratory testing

Exploratory testing kết hợp học hỏi, thiết kế test và thực thi trong cùng hoạt động. Người kiểm thử quan sát phản hồi của hệ thống rồi quyết định bước tiếp theo.

Hoạt động này hữu ích khi:

- Tính năng mới có nhiều hành vi chưa được hiểu rõ.
- Đặc tả còn thiếu hoặc mâu thuẫn.
- Có nhiều trạng thái và tương tác khó dự đoán.
- Cần tìm lỗi ngoài các kịch bản đã viết.
- Cần đánh giá sản phẩm trong bối cảnh người dùng thực.

Khi phát hiện một quy tắc ổn định và có thể lặp lại, có thể chuyển finding thành test tự động hồi quy. Không nên tự động hóa mọi thao tác khám phá trước khi hiểu điều gì thực sự cần bảo vệ.

### 4.3. Đánh giá nội dung và ngữ cảnh

Máy có thể kiểm tra chuỗi bắt buộc, placeholder, định dạng, độ dài hoặc sự hiện diện của bản dịch. Con người cần xem câu chữ có tự nhiên, đúng sắc thái, dễ hiểu và phù hợp với hậu quả nghiệp vụ hay không.

Ví dụ thông báo “Giao dịch không thành công” có thể đúng về mặt chuỗi nhưng không đủ hữu ích. Người dùng cần biết liệu tiền đã bị trừ hay chưa và bước tiếp theo là gì. Đây là vấn đề nội dung và niềm tin, không chỉ là kiểm tra text.

## 5. Phần phù hợp với mô hình kết hợp

Nhiều hoạt động nên kết hợp tự động hóa và đánh giá bởi con người. Máy thực hiện phần lặp lại và thu thập bằng chứng; con người diễn giải, khám phá và đưa ra quyết định.

| Hoạt động | Phần tự động | Phần con người |
|---|---|---|
| Review giao diện | Screenshot, kiểm tra DOM, kích thước và trạng thái | Đánh giá bố cục, dễ hiểu, cảm nhận |
| Accessibility | Kiểm tra cấu trúc, role, label và một số quy tắc | Thử bằng bàn phím, screen reader và đánh giá trải nghiệm |
| API contract | So schema, status, header và payload | Đánh giá contract có phản ánh đúng nghiệp vụ không |
| Performance | Sinh workload, đo percentile và resource | Diễn giải trade-off và quyết định mức chấp nhận |
| Báo cáo | Tổng hợp số liệu và phát hiện ngưỡng vượt | Phân tích nguyên nhân và tác động |
| Exploratory | Chuẩn bị dữ liệu, ghi trace, lưu session | Chọn hướng khám phá và nhận diện hành vi lạ |
| Nội dung | Kiểm tra thiếu chuỗi, format và length | Đánh giá sắc thái, rõ ràng và tính phù hợp |
| Regression | Chạy bộ test ổn định | Review finding mới và quyết định test nào cần bổ sung |

Mô hình kết hợp thường tạo hiệu quả tốt hơn khi mỗi bên có vai trò rõ. Máy không nên đưa ra kết luận chủ quan chỉ từ một tín hiệu đơn giản; con người cũng không cần lặp lại thủ công các phép tính đã có oracle chính xác.

## 6. Ma trận quyết định tự động hóa hay đánh giá thủ công

Có thể dùng ma trận sau làm bước sàng lọc ban đầu.

| Đặc điểm test | Xu hướng lựa chọn | Lý do |
|---|---|---|
| Quy tắc rõ, kết quả xác định | Tự động hóa | Oracle có thể biểu diễn bằng điều kiện |
| Chạy thường xuyên và nhiều dữ liệu | Tự động hóa | Lợi ích lặp lại cao |
| Kiểm tra hồi quy quan trọng | Tự động hóa | Phát hiện sớm thay đổi ngoài ý muốn |
| Cần kiểm tra nhiều tổ hợp | Tự động hóa | Máy có thể tạo và chạy dữ liệu quy mô lớn |
| Đánh giá cảm nhận hoặc ngữ cảnh | Con người | Cần phán đoán |
| Hành vi mới chưa hiểu rõ | Exploratory bởi con người | Cần học trước khi đóng khung quy tắc |
| Có cả assertion rõ và trải nghiệm | Kết hợp | Máy kiểm tra phần xác định; người đánh giá phần diễn giải |
| Dependency không ổn định | Test tầng thấp hoặc contract; cân nhắc thủ công ở E2E | Tránh test mong manh và lỗi giả |
| Một lần kiểm tra hiếm, chi phí script cao | Thủ công có hướng dẫn | Có thể không thu hồi được chi phí tự động hóa |
| Rủi ro rất cao, hậu quả lớn | Kết hợp nhiều lớp | Cần bằng chứng độc lập và review |

Ma trận không phải quy tắc quyết định tuyệt đối. Một test có thể tự động hóa một phần, giữ phần còn lại cho người đánh giá.

## 7. Đánh giá chi phí và lợi ích

Tự động hóa có chi phí ban đầu và chi phí duy trì. Không nên chỉ so thời gian chạy một test thủ công với thời gian chạy script.

Các khoản chi phí:

- Phân tích yêu cầu và thiết kế oracle.
- Xây dựng framework hoặc fixture.
- Viết và review script.
- Tích hợp CI/CD.
- Duy trì dữ liệu test.
- Sửa script khi sản phẩm hoặc selector thay đổi.
- Điều tra flaky test và false failure.
- Nâng cấp môi trường và dependency.
- Đào tạo người vận hành và đọc báo cáo.

Lợi ích:

- Giảm thời gian thực thi lặp.
- Tăng tần suất kiểm tra.
- Tăng số lượng dữ liệu và tổ hợp có thể kiểm tra.
- Phản hồi sớm hơn.
- Kết quả nhất quán hơn.
- Có log và bằng chứng lặp lại.
- Giảm lỗi do thao tác thủ công.

### 7.1. Ước lượng điểm hòa vốn

Một mô hình đơn giản:

\[
\text{Net benefit} =
N(C_m - C_a) - C_i - C_{maint}
\]

Trong đó:

- \(N\): số lần dự kiến chạy trong khoảng thời gian đánh giá.
- \(C_m\): chi phí mỗi lần chạy thủ công.
- \(C_a\): chi phí mỗi lần chạy tự động, gồm vận hành và phân tích.
- \(C_i\): chi phí đầu tư ban đầu.
- \(C_{maint}\): chi phí bảo trì trong khoảng thời gian đó.

Ví dụ:

- Một test thủ công tốn 20 phút.
- Chạy tự động và review kết quả tốn 3 phút.
- Test chạy 40 lần trong một quý.
- Đầu tư ban đầu 5 giờ.
- Bảo trì trong quý 2 giờ.

Tiết kiệm thực thi:

\[
40 \times (20 - 3) = 680 \text{ phút}
\]

Tương đương khoảng 11 giờ 20 phút. Sau khi trừ 7 giờ đầu tư và bảo trì, lợi ích thời gian ròng ước tính khoảng 4 giờ 20 phút.

Đây chỉ là mô hình ước lượng. Nó chưa tính giá trị phát hiện lỗi sớm, giảm rủi ro hoặc chi phí flaky test. Với chức năng rủi ro cao, lợi ích tránh sự cố có thể quan trọng hơn tiết kiệm thời gian.

### 7.2. Không tự động hóa chỉ vì có thể

Một test có thể viết script nhưng:

- Chỉ chạy một lần.
- Giao diện thay đổi thường xuyên.
- Oracle khó xác định.
- Môi trường phụ thuộc bên ngoài không ổn định.
- Người kiểm thử cần quan sát nhiều yếu tố ngoài dự kiến.
- Chi phí sửa script lớn hơn giá trị thu được.

Trong trường hợp đó, test thủ công có cấu trúc hoặc tự động hóa ở tầng khác có thể phù hợp hơn.

## 8. Chấm điểm ứng viên tự động hóa

Nhóm có thể dùng một thang điểm đơn giản để so sánh các ứng viên. Điểm số giúp thảo luận có cấu trúc, không thay thế quyết định chuyên môn.

Ví dụ chấm mỗi tiêu chí từ 1 đến 5:

| Tiêu chí | Điểm thấp | Điểm cao |
|---|---|---|
| Tần suất chạy | Rất hiếm | Chạy mỗi build hoặc thường xuyên |
| Độ ổn định | Hành vi thay đổi liên tục | Quy tắc và giao diện ổn định |
| Độ rõ của oracle | Khó xác định đúng/sai | Kết quả đo được rõ ràng |
| Khả năng chuẩn bị dữ liệu | Khó tạo và reset | Tạo/reset dễ, độc lập |
| Giá trị hồi quy | Ít tác động | Bảo vệ chức năng hoặc rủi ro quan trọng |
| Khối lượng lặp | Ít trường hợp | Nhiều dữ liệu hoặc tổ hợp |
| Chi phí bảo trì | Rất cao | Thấp và dễ sửa |
| Mức phù hợp với máy | Cần phán đoán sâu | Có thể quyết định bằng quy tắc |

Có thể cộng điểm cho các tiêu chí thuận lợi và trừ điểm cho chi phí hoặc tính mong manh. Nếu dùng điểm tổng, hãy công bố trọng số. Không nên dùng một ngưỡng chung cho mọi nhóm sản phẩm.

### 8.1. Trọng số theo rủi ro

Một phép kiểm tra tính tiền có thể được ưu tiên tự động hóa dù tần suất không quá cao, vì sai số tiền gây hậu quả lớn. Một kiểm tra màu sắc ít quan trọng có thể được đánh giá thủ công theo đợt.

Có thể đặt trọng số:

- Impact: mức độ hậu quả nếu lỗi lọt.
- Likelihood: khả năng lỗi xảy ra.
- Frequency: tần suất chạy.
- Repeatability: khả năng tạo điều kiện lặp.
- Oracle clarity: độ rõ của expected result.
- Maintenance cost: chi phí duy trì.

Một test rủi ro cao nhưng oracle chưa rõ có thể cần workshop với product owner trước khi tự động hóa. Không nên viết assertion dựa trên giả định chưa được xác nhận.

### 8.2. Kết quả phân loại

Sau khi đánh giá, gán một quyết định:

- Automate now: đủ điều kiện và lợi ích rõ.
- Automate later: có giá trị nhưng cần ổn định dữ liệu, API hoặc oracle trước.
- Hybrid: máy kiểm tra phần xác định, người đánh giá phần ngữ cảnh.
- Manual with charter: người thực hiện theo mục tiêu, phạm vi và ghi nhận bằng chứng.
- Defer: chưa đủ thông tin hoặc chưa có rủi ro đáng ưu tiên.

Mỗi quyết định cần có lý do và thời điểm xem xét lại.

## 9. Chọn đúng tầng để tự động hóa

Một test có thể tự động hóa ở nhiều tầng. Tầng càng thấp thường chạy nhanh và ổn định hơn, nhưng có thể không xác minh được toàn bộ tích hợp.

| Tầng | Phù hợp với | Hạn chế |
|---|---|---|
| Unit | Quy tắc thuần, phép tính, validation, state transition | Không chứng minh tích hợp thật |
| Component/service | Hành vi service với dependency được kiểm soát | Có thể bỏ sót cấu hình môi trường |
| API/contract | Schema, authorization, status, dữ liệu và tương tác service | Không xác minh đầy đủ trải nghiệm UI |
| Integration | Database, queue, cache và dependency thực | Chậm hơn, cần môi trường và dữ liệu |
| End-to-end | Workflow quan trọng qua nhiều thành phần | Dễ chậm và mong manh nếu phạm vi quá rộng |
| Visual/UI | Một số trạng thái hiển thị và luồng người dùng | Snapshot có thể nhạy với thay đổi không liên quan |

### 9.1. Tự động hóa quy tắc ở tầng thấp khi có thể

Ví dụ tính phí vận chuyển:

- Unit test kiểm tra các ngưỡng và quy tắc tính phí.
- API test xác minh contract trả tổng tiền và phí.
- Integration test xác minh dữ liệu đơn và transaction.
- E2E test xác minh người dùng có thể hoàn tất checkout.
- Con người đánh giá thông tin phí có dễ hiểu và được hiển thị đúng ngữ cảnh không.

Không cần đặt mọi tổ hợp giá trị biên vào E2E nếu có thể kiểm tra chính xác ở tầng unit hoặc API.

### 9.2. Giữ E2E cho hành trình có giá trị

E2E phù hợp với một số workflow cốt lõi, chẳng hạn đăng nhập, mua hàng, hoàn tiền hoặc cấp quyền. Nên giữ số lượng vừa đủ và ưu tiên luồng có rủi ro nghiệp vụ lớn.

Nếu một test E2E kiểm tra quá nhiều điều kiện không liên quan, khi fail sẽ khó xác định nguyên nhân. Tách test theo mục tiêu và giữ oracle rõ.

## 10. Ví dụ lựa chọn cho một chức năng

Giả sử chức năng checkout có các yêu cầu:

- Tổng tiền phải tính đúng.
- Coupon phải tuân theo ngày hiệu lực và giới hạn sử dụng.
- Không tạo hai đơn khi người dùng retry.
- Người dùng phải hiểu phí, giảm giá và tổng tiền trước khi xác nhận.
- Luồng checkout phải dễ sử dụng trên điện thoại.

Có thể phân chia:

| Yêu cầu | Phương pháp chính | Lý do |
|---|---|---|
| Tính tổng tiền | Tự động hóa unit/API | Quy tắc số học và oracle rõ |
| Coupon theo thời gian | Tự động hóa với clock kiểm soát | Có thể kiểm tra biên thời gian lặp lại |
| Giới hạn coupon đồng thời | Integration/concurrency automation | Cần kiểm tra invariant dữ liệu |
| Retry không tạo đơn trùng | API/integration automation | Có thể kiểm tra operation ID và database |
| Thông tin phí dễ hiểu | Đánh giá bởi con người | Cần hiểu ngữ cảnh và ngôn ngữ |
| Checkout trên mobile | Kết hợp | Máy kiểm tra layout cơ bản; người đánh giá thao tác thật |

### 10.1. Test case tự động: tính tổng

| Trường | Nội dung |
|---|---|
| Test ID | AUTO-CHECKOUT-001 |
| Requirement | REQ-CHECKOUT-TOTAL-01 |
| Đầu vào | Giá 200.000, số lượng 2, giảm giá 10%, phí 15.000 |
| Hành động | Gọi hàm tính tổng hoặc API preview |
| Expected | Thành tiền 400.000; giảm 40.000; tổng 375.000 |
| Oracle | Kết quả tính toán và response |
| Lý do tự động hóa | Quy tắc xác định, chạy lặp với nhiều bộ dữ liệu |

### 10.2. Charter đánh giá thủ công: tính dễ hiểu của tổng tiền

| Trường | Nội dung |
|---|---|
| Test ID | MAN-CHECKOUT-002 |
| Requirement | REQ-CHECKOUT-UX-02 |
| Mục tiêu | Đánh giá người dùng có hiểu các thành phần của tổng tiền |
| Bối cảnh | Người dùng mới, màn hình điện thoại |
| Nhiệm vụ | Thêm sản phẩm, áp coupon và xem tổng trước khi xác nhận |
| Quan sát | Có phân biệt giá gốc, giảm giá, phí và số tiền phải trả không? |
| Bằng chứng | Ghi chú quan sát, thời gian hoàn thành, điểm vướng |
| Kết luận | Người đánh giá tổng hợp theo tiêu chí usability đã thống nhất |

Hai test bổ sung cho nhau: một test chứng minh phép tính đúng, test kia đánh giá người dùng có hiểu kết quả.

## 11. Thiết kế charter cho kiểm thử thủ công

Kiểm thử thủ công vẫn cần cấu trúc. Một charter tốt xác định mục tiêu và ranh giới nhưng để người kiểm thử linh hoạt khám phá.

Một charter có thể gồm:

- Mission: điều muốn tìm hiểu hoặc rủi ro muốn khám phá.
- Scope: chức năng, vai trò và môi trường.
- Setup: dữ liệu, tài khoản và trạng thái ban đầu.
- Timebox: thời lượng thực hiện.
- Heuristics: câu hỏi hoặc hướng quan sát.
- Evidence: ghi chú, ảnh, video, log hoặc trace.
- Exit criteria: điều kiện kết thúc.
- Findings: lỗi, câu hỏi và điểm cần làm rõ.

Ví dụ:

> Khám phá luồng khôi phục mật khẩu với mục tiêu tìm điểm gây nhầm lẫn hoặc khiến người dùng không biết tài khoản đang ở trạng thái nào. Thử email hợp lệ, email chưa đăng ký, liên kết hết hạn, mở liên kết trên thiết bị khác và gửi lại yêu cầu. Ghi lại thông tin mà người dùng nhìn thấy, khả năng tiếp tục và các điểm không nhất quán.

Charter không phải kịch bản cứng. Người kiểm thử có thể đi theo dấu hiệu mới, nhưng cần ghi lại điều đã thử và bằng chứng để nhóm có thể thảo luận.

## 12. Chuyển finding thủ công thành test tự động

Một trong những cách tạo bộ regression tốt là dùng kết quả exploratory testing để phát hiện quy tắc và chuyển các lỗi có thể tái hiện thành test tự động.

Quy trình:

1. Người kiểm thử khám phá và phát hiện hành vi bất thường.
2. Ghi lại trạng thái ban đầu, dữ liệu, hành động và kết quả.
3. Xác nhận lỗi với người hiểu nghiệp vụ hoặc chủ sở hữu yêu cầu.
4. Tìm điều kiện tối thiểu để tái hiện.
5. Xác định tầng test phù hợp.
6. Viết oracle rõ ràng.
7. Thêm test hồi quy vào suite phù hợp.
8. Giữ charter hoặc exploratory session nếu còn vùng rủi ro chưa được mô hình hóa.

Không nên tự động hóa ngay một lỗi chỉ tái hiện ngẫu nhiên mà chưa hiểu điều kiện. Trước tiên cần thu thập trace, dữ liệu và lịch thực thi để tạo reproduction ổn định.

### 12.1. Ví dụ chuyển finding

Finding: khi hai người cùng áp coupon còn một lượt, cả hai đơn đều được giảm giá.

Thông tin ban đầu:

- Coupon limit = 1.
- Hai user có giỏ hàng hợp lệ.
- Hai request checkout được gửi đồng thời.
- Cả hai response đều báo coupon applied.

Quy tắc cần xác nhận: tổng số lần áp dụng coupon không vượt giới hạn.

Test tự động có thể dùng barrier tại bước kiểm tra quota và xác minh chỉ một giao dịch được chấp nhận, coupon usage không vượt 1 và ledger đơn hàng phản ánh đúng.

Nếu chưa rõ chính sách khi hai user cùng tranh lượt cuối, cần xác nhận expected result với product owner trước khi đóng assertion.

## 13. Chọn tự động hóa cho regression

Regression test xác minh thay đổi mới không làm hỏng hành vi đã có. Đây thường là nhóm ứng viên tự động hóa có giá trị cao vì chạy lặp sau nhiều thay đổi.

Ưu tiên:

- Quy tắc tính toán cốt lõi.
- Phân quyền và ranh giới dữ liệu.
- Validation và giá trị biên.
- API contract.
- State transition quan trọng.
- Transaction và idempotency.
- Workflow doanh thu hoặc dữ liệu quan trọng.
- Lỗi đã từng xảy ra và có reproduction ổn định.

Giữ một số test thủ công cho:

- Khám phá thay đổi mới.
- Đánh giá UX và nội dung.
- Các tình huống hiếm cần ngữ cảnh.
- Những vùng có oracle chưa thể biểu diễn đủ bằng máy.

### 13.1. Không đồng nhất regression với E2E

Regression có thể chạy ở unit, API, integration, contract hoặc E2E. Chọn tầng thấp nhất có thể kiểm tra rủi ro với độ tin cậy đủ cao.

Một test unit chạy nhanh có thể bảo vệ hàng trăm giá trị biên. Một E2E smoke test xác minh tích hợp và workflow quan trọng. Một session exploratory có thể tìm ra rủi ro mới chưa có trong suite.

## 14. Tự động hóa và test oracle

Oracle yếu là một trong những nguyên nhân khiến automation tạo cảm giác an toàn giả.

Ví dụ:

- Kiểm tra trang trả 200 nhưng không kiểm tra dữ liệu.
- Kiểm tra nút tồn tại nhưng không kiểm tra hành động.
- Kiểm tra toast thành công nhưng không xác minh transaction đã commit.
- Kiểm tra một bản ghi xuất hiện nhưng không kiểm tra duplicate.
- So sánh screenshot pixel tuyệt đối dù nội dung động không ảnh hưởng nghiệp vụ.

### 14.1. Oracle nên kiểm tra đúng invariant

Với thao tác tạo đơn:

- Có đúng một order theo operation ID.
- Tổng tiền và dòng hàng đúng.
- Trạng thái đơn hợp lệ.
- Payment reference đúng nếu đã thanh toán.
- Event được phát theo contract.
- Retry không tạo side effect thứ hai.

Một test có thể chỉ kiểm tra một phần invariant nếu mục tiêu rõ. Nhưng báo cáo không nên diễn giải test đó như bằng chứng cho toàn bộ workflow.

### 14.2. Đánh giá con người cũng cần tiêu chí

Để kết quả thủ công có thể thảo luận và lặp lại, hãy định nghĩa:

- Ai là nhóm người đánh giá.
- Bối cảnh sử dụng.
- Nhiệm vụ cần hoàn thành.
- Tiêu chí quan sát.
- Cách ghi nhận mức độ nghiêm trọng.
- Số người hoặc số phiên cần thiết nếu có nghiên cứu người dùng.

Con người vẫn có thể bất đồng. Hãy lưu bằng chứng và cách diễn giải thay vì biến một nhận xét chủ quan thành sự thật tuyệt đối.

## 15. Rủi ro của tự động hóa quá mức

Tự động hóa không đúng cách có thể làm giảm chất lượng kiểm thử:

- Test phụ thuộc selector hoặc cấu trúc DOM không ổn định.
- Assertion kiểm tra chi tiết triển khai thay vì contract.
- Snapshot quá nhạy với thay đổi không liên quan.
- Test dùng chung dữ liệu và gây ảnh hưởng lẫn nhau.
- Retry tự động che flaky test.
- Test suite chạy lâu đến mức nhóm bỏ qua kết quả.
- False positive làm mất niềm tin.
- False negative do oracle không đầy đủ.
- Test chỉ đi qua happy path.
- Framework phức tạp khiến việc sửa test cần nhiều kiến thức hơn việc sửa sản phẩm.

### 15.1. Flaky test

Flaky test cho kết quả khác nhau dù code và điều kiện quan trọng không thay đổi. Nguyên nhân có thể là race condition, sleep cố định, dependency không ổn định, dữ liệu dùng chung, clock hoặc môi trường.

Không nên chỉ tăng số lần retry để làm pipeline xanh. Retry có thể giúp thu thập bằng chứng nhưng không giải quyết nguyên nhân. Cần phân loại flaky, ghi lịch thực thi và sửa điểm không xác định.

### 15.2. Chi phí bảo trì

Một suite có nhiều test nhưng thường xuyên fail giả có thể làm chậm phản hồi. Theo dõi:

- Thời gian chạy.
- Tỷ lệ flaky.
- Tỷ lệ lỗi sản phẩm được phát hiện.
- Chi phí bảo trì.
- Tỷ lệ test bị bỏ qua hoặc vô hiệu hóa.
- Thời gian điều tra failure.

Xóa hoặc sửa test dựa trên phân tích rủi ro và bằng chứng, không chỉ vì test làm pipeline đỏ.

## 16. Rủi ro của kiểm thử thủ công quá mức

Chỉ dựa vào thủ công cũng có giới hạn:

- Các bước lặp lại dễ bị bỏ sót.
- Người kiểm thử có thể quên dữ liệu biên.
- Khó chạy nhiều tổ hợp.
- Khó lặp lại chính xác sau thay đổi.
- Kết quả phụ thuộc kỹ năng và thời gian của từng người.
- Regression có thể không được kiểm tra ở mọi build.
- Bằng chứng và traceability có thể thiếu nhất quán.

Các phép kiểm tra có oracle rõ và tần suất cao nên được cân nhắc tự động hóa để giải phóng thời gian cho hoạt động khám phá và đánh giá có giá trị cao hơn.

## 17. Xác định phạm vi automation theo rủi ro

Không cần tự động hóa toàn bộ ứng dụng. Có thể chia phạm vi theo rủi ro:

| Mức rủi ro | Ví dụ | Cách tiếp cận |
|---|---|---|
| Rất cao | Tính tiền, phân quyền, giao dịch, dữ liệu quan trọng | Automation nhiều tầng, review con người và kiểm soát release |
| Cao | Workflow cốt lõi, tích hợp quan trọng | API/integration regression và một số E2E |
| Trung bình | Tìm kiếm, lọc, cấu hình thông thường | Automation theo giá trị và đánh giá thủ công có mục tiêu |
| Thấp | Nội dung ít tác động, khu vực thay đổi thường xuyên | Kiểm tra thủ công hoặc automation nhẹ |

Phân loại phải theo hậu quả và khả năng xảy ra, không chỉ theo số lượng người dùng. Một thao tác hiếm nhưng gây mất dữ liệu có thể cần kiểm soát mạnh.

### 17.1. Kết hợp độ phủ và độ tin cậy

Một bộ test tốt không chỉ tối đa số lượng script. Cần cân bằng:

- Độ phủ quy tắc.
- Độ phủ dữ liệu và giá trị biên.
- Độ phủ workflow.
- Khả năng phát hiện lỗi thực.
- Độ ổn định của test.
- Tốc độ phản hồi.
- Chi phí bảo trì.

Nếu một test E2E chậm và flaky kiểm tra 20 quy tắc, có thể tách phần lớn quy tắc thành unit/API test rồi giữ một E2E smoke cho tích hợp.

## 18. Ma trận quyết định theo ví dụ

| Hạng mục | Oracle rõ? | Lặp thường xuyên? | Cần phán đoán? | Quyết định gợi ý |
|---|---|---|---|---|
| Tính VAT | Có | Có | Thấp | Tự động hóa |
| Kiểm tra role API | Có | Có | Thấp | Tự động hóa |
| Xác minh p95 theo workload | Có, nếu metric được định nghĩa | Theo release hoặc capacity review | Có ở phần diễn giải | Kết hợp |
| Đánh giá ngôn ngữ lỗi | Một phần | Theo thay đổi nội dung | Cao | Kết hợp |
| Khám phá workflow mới | Chưa đầy đủ | Khi có thay đổi lớn | Cao | Con người trước, sau đó tự động hóa finding ổn định |
| Kiểm tra file upload với nhiều kích thước | Có | Có | Thấp đến vừa | Tự động hóa ở API/integration |
| Đánh giá cảm giác tin cậy khi thanh toán | Khó biểu diễn hoàn toàn | Theo nghiên cứu hoặc thay đổi UX | Cao | Con người |
| Kiểm tra duplicate request | Có | Có | Thấp | Tự động hóa |
| Kiểm tra bố cục responsive | Một phần | Theo thay đổi UI | Có | Kết hợp |

## 19. Thiết kế test plan cho phần tự động và thủ công

Một test plan có thể ghi rõ:

| Trường | Nội dung |
|---|---|
| Requirement ID | Yêu cầu nguồn |
| Risk ID | Rủi ro được giảm |
| Test ID | Định danh test |
| Test objective | Mục tiêu kiểm tra |
| Method | Automated, manual hoặc hybrid |
| Layer | Unit, API, integration, E2E, exploratory |
| Input/setup | Dữ liệu và trạng thái ban đầu |
| Expected result | Kết quả cần xác minh |
| Oracle/evidence | Cách đánh giá |
| Frequency | Khi nào chạy hoặc đánh giá |
| Owner | Người hoặc nhóm chịu trách nhiệm |
| Maintenance trigger | Điều kiện cần review hoặc cập nhật |

### 19.1. Ví dụ phân rã yêu cầu

Requirement: “Người dùng có thể thanh toán đơn hàng an toàn và hiểu rõ số tiền phải trả.”

| Test ID | Mục tiêu | Method | Evidence |
|---|---|---|---|
| PAY-AUTO-01 | Tính tổng, thuế và phí đúng | Automated unit/API | Giá trị và response |
| PAY-AUTO-02 | Retry không tạo payment trùng | Automated integration | Ledger và idempotency record |
| PAY-AUTO-03 | Người không có quyền không xem payment của tenant khác | Automated API/security | Status, body và audit |
| PAY-HYB-04 | Thông tin phí hiển thị rõ trước xác nhận | Hybrid | DOM/screenshot và đánh giá người dùng |
| PAY-MAN-05 | Khám phá luồng khi provider trả kết quả không rõ | Manual exploratory + trace | Session notes, trace và finding |

Một requirement lớn có thể được bao phủ bởi nhiều test với phương pháp khác nhau. Không cần ép tất cả vào một kịch bản.

## 20. Quản lý test thủ công và tự động cùng nhau

Để tránh hai nhóm hoạt động tách rời:

- Dùng chung requirement ID và risk ID.
- Dùng quy ước test ID phân biệt method nếu hữu ích.
- Lưu kết quả test trong cùng nơi quản lý test hoặc liên kết được.
- Ghi version sản phẩm và môi trường.
- Liên kết automation report với manual session.
- Chuyển finding đã xác nhận thành regression.
- Review định kỳ test trùng lặp hoặc test không còn giá trị.

### 20.1. Tránh đếm trùng độ phủ

Nếu một test tự động và một test thủ công cùng kiểm tra một assertion, không nên tính chúng như hai quy tắc nghiệp vụ độc lập. Có thể báo:

- Requirement coverage.
- Risk coverage.
- Method coverage.
- Execution coverage.

Các chỉ số này trả lời câu hỏi khác nhau.

### 20.2. Báo cáo trạng thái có ý nghĩa

Một test tự động có thể là:

- Passed.
- Failed.
- Blocked.
- Skipped.
- Flaky hoặc inconclusive.

Một đánh giá thủ công có thể là:

- Đạt tiêu chí.
- Không đạt.
- Có finding cần điều tra.
- Chưa đủ bằng chứng.
- Bị chặn bởi môi trường hoặc dữ liệu.

Không ép kết quả chủ quan vào pass/fail nếu chưa có tiêu chí và bằng chứng đủ rõ.

## 21. Vai trò của con người trong vòng đời automation

Con người tham gia ở nhiều bước:

1. Xác định rủi ro và ưu tiên.
2. Làm rõ yêu cầu và expected result.
3. Chọn tầng test và phương pháp.
4. Review script, fixture và oracle.
5. Diễn giải failure và phân biệt lỗi sản phẩm với lỗi test.
6. Khám phá vùng chưa có test.
7. Đánh giá kết quả theo bối cảnh phát hành.
8. Quyết định test nào cần thêm, sửa hoặc bỏ.

Tự động hóa tốt làm giảm công việc lặp để con người tập trung vào câu hỏi khó hơn. Nó không biến chất lượng thành một con số pass/fail không cần diễn giải.

## 22. Khi nào cần đánh giá lại quyết định?

Quyết định automation không phải vĩnh viễn. Cần xem xét lại khi:

- Quy tắc nghiệp vụ thay đổi.
- UI hoặc API thay đổi thường xuyên.
- Test bắt đầu flaky.
- Chi phí bảo trì vượt lợi ích.
- Dependency đã có sandbox hoặc contract ổn định hơn.
- Một finding mới cho thấy oracle hiện tại thiếu.
- Tần suất chạy thay đổi.
- Rủi ro nghiệp vụ tăng hoặc giảm.
- Sản phẩm chuyển sang kiến trúc hoặc nền tảng mới.

Một test thủ công có thể trở thành ứng viên tự động hóa khi hành vi đã ổn định. Một test tự động có thể được chuyển thành hybrid nếu phần đánh giá cần phán đoán tăng lên.

## 23. Những sai lầm thường gặp

- **Tự động hóa mọi thứ:** làm tăng bảo trì và có thể bỏ qua phán đoán cần thiết.
- **Không tự động hóa regression ổn định:** lãng phí thời gian lặp lại.
- **Chọn theo công cụ sẵn có:** phương pháp bị chi phối bởi framework thay vì rủi ro.
- **Không có oracle rõ:** test pass nhưng không chứng minh hành vi đúng.
- **Đặt quá nhiều assertion trong một E2E:** khó chẩn đoán và dễ mong manh.
- **Tự động hóa UI quá sâu:** script phụ thuộc chi tiết giao diện thay đổi thường xuyên.
- **Dùng screenshot làm oracle tuyệt đối:** bỏ qua nội dung động và khác biệt môi trường.
- **Chỉ chạy happy path:** không kiểm tra rủi ro, biên và lỗi.
- **Dùng retry để che flaky:** mất tín hiệu về độ tin cậy.
- **Không lưu kết quả thủ công:** finding khó tái hiện và truy vết.
- **Không chuyển bug tái hiện được thành regression:** lỗi cũ có thể quay lại.
- **Không review chi phí bảo trì:** suite phình to nhưng giá trị giảm.
- **Coi automation coverage là quality:** nhiều script không chứng minh rủi ro đã được kiểm soát.
- **Không xem lại quyết định:** test không còn phù hợp với sản phẩm mới.

## 24. Checklist chọn phần tự động hóa

| Nhóm | Câu hỏi |
|---|---|
| Risk | Rủi ro nào được giảm và hậu quả ra sao? |
| Rule | Hành vi đúng có được mô tả rõ không? |
| Oracle | Máy có thể xác định pass/fail đáng tin cậy không? |
| Data | Có thể tạo và reset đầu vào không? |
| Environment | Dependency và môi trường có kiểm soát được không? |
| Frequency | Test cần chạy bao lâu một lần? |
| Repetition | Có nhiều dữ liệu hoặc tổ hợp cần lặp không? |
| Stability | Hành vi và giao diện có ổn định đủ không? |
| Layer | Tầng nào kiểm tra rủi ro với chi phí thấp nhất? |
| Human judgment | Có cần phán đoán về UX, nội dung hoặc ngữ cảnh không? |
| Maintenance | Ai duy trì và chi phí dự kiến là bao nhiêu? |
| Evidence | Bằng chứng được lưu và truy vết ra sao? |
| Hybrid | Có thể chia phần máy kiểm tra và phần người đánh giá không? |
| Review trigger | Khi nào cần xem lại quyết định? |

## 25. Quy trình thực hành

Khi quyết định phần nào nên tự động hóa và phần nào cần con người đánh giá:

1. Đọc requirement và xác định risk cần kiểm soát.
2. Tách yêu cầu lớn thành các hành vi và invariant có thể kiểm tra.
3. Xác định đầu vào, trạng thái ban đầu và oracle cho từng hành vi.
4. Đánh giá tính ổn định, tần suất, khả năng lặp và kiểm soát dữ liệu.
5. Xác định phần cần phán đoán theo ngữ cảnh hoặc khám phá ngoài dự kiến.
6. Ước lượng chi phí xây dựng, chạy, bảo trì và phân tích.
7. Chọn automated, manual, hybrid, automate later hoặc defer.
8. Chọn tầng test phù hợp với từng rủi ro.
9. Viết test case hoặc charter với expected result và evidence.
10. Gắn test với requirement, risk và owner.
11. Chạy thử, đánh giá độ ổn định và giá trị phát hiện lỗi.
12. Chuyển finding thủ công có reproduction ổn định thành regression test.
13. Review flaky rate, chi phí bảo trì và độ phủ rủi ro định kỳ.
14. Cập nhật quyết định khi sản phẩm, dữ liệu hoặc yêu cầu thay đổi.

Quyết định tự động hóa tốt không nhằm tối đa số lượng script. Nó nhằm dùng máy cho những kiểm tra có quy tắc, dữ liệu và oracle đủ rõ; dành thời gian con người cho khám phá, diễn giải và đánh giá ngữ cảnh; đồng thời kết hợp cả hai ở những rủi ro quan trọng. Khi mỗi lựa chọn có lý do, expected result, evidence và owner, nhóm có thể duy trì bộ test hiệu quả mà không nhầm số lượng automation với mức độ bảo đảm chất lượng.
