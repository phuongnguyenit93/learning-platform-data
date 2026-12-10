# Rà soát chéo với người hiểu nghiệp vụ và người triển khai

Một bộ test case có thể trông rất đầy đủ nhưng vẫn kiểm tra sai điều mà sản phẩm cần bảo đảm. Người viết test có thể hiểu nhầm một quy tắc nghiệp vụ, bỏ sót ngoại lệ hoặc giả định một trạng thái không tồn tại. Ngược lại, một test có thể mô tả đúng nghiệp vụ nhưng không thể thực hiện vì không có cách tạo dữ liệu, quan sát kết quả hoặc điều khiển dependency trong hệ thống thực tế.

Rà soát chéo giúp phát hiện hai nhóm vấn đề này trước khi test được dùng làm bằng chứng. Người hiểu nghiệp vụ kiểm tra tính đúng đắn của quy tắc, điều kiện, ngoại lệ và kết quả đối với người dùng. Người triển khai kiểm tra tính khả thi kỹ thuật, trạng thái dữ liệu, ranh giới hệ thống, khả năng quan sát và cách thực hiện. Người thiết kế test kết nối hai góc nhìn thành test case rõ ràng, có thể chạy và có thể truy vết.

**Rà soát chéo (cross-review)** là hoạt động để những người có chuyên môn bổ sung xem xét cùng một yêu cầu, mô hình hoặc test design từ các góc nhìn khác nhau. Mục tiêu là tìm giả định sai, thiếu sót, mâu thuẫn và cách diễn đạt khó kiểm chứng; sau đó ghi nhận quyết định và cập nhật tài liệu. Đây không phải bước xin chữ ký hình thức, cũng không phải việc một người khác đọc lướt rồi nói “ổn”.

Bài học này tập trung vào việc tổ chức rà soát chéo với người hiểu nghiệp vụ và người triển khai khi thiết kế test case. Nội dung bao gồm chuẩn bị tài liệu, phân vai, đặt câu hỏi, kiểm tra ví dụ và ngoại lệ, đánh giá khả năng thực thi, ghi nhận phát hiện, giải quyết bất đồng, theo dõi hành động và xác nhận thay đổi. Ví dụ xuyên suốt sử dụng chức năng ghi danh khóa học của nền tảng học tập.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao test design cần được rà soát từ cả góc nhìn nghiệp vụ và triển khai.
- Phân biệt trách nhiệm của người hiểu nghiệp vụ, người triển khai và người thiết kế test.
- Chuẩn bị yêu cầu, quy tắc, mô hình, test case và câu hỏi trước buổi review.
- Kiểm tra tính đầy đủ, nhất quán và khả năng truy vết của test design.
- Đặt câu hỏi để làm rõ điều kiện, ngoại lệ, trạng thái và kết quả mong đợi.
- Đánh giá tính khả thi của dữ liệu, môi trường, công cụ và oracle.
- Phân loại phát hiện thành defect, clarification, assumption, risk hoặc improvement.
- Ghi nhận bất đồng và quyết định có căn cứ.
- Theo dõi hành động sau review và xác minh thay đổi.
- Chọn hình thức review phù hợp với độ phức tạp và rủi ro.
- Tránh thiên kiến, review hình thức và thay đổi yêu cầu không có phê duyệt.
- Tạo biên bản review có thể dùng cho truy vết và quyết định phát hành.

## 1. Vì sao cần rà soát chéo?

Thiết kế test thường đi qua nhiều lớp diễn giải:

1. Nhu cầu của người dùng hoặc mục tiêu sản phẩm.
2. Quy tắc nghiệp vụ và chính sách.
3. Yêu cầu, tiêu chí chấp nhận và mô hình hành vi.
4. Test condition, test scenario và test case.
5. Cách triển khai test, dữ liệu và phép quan sát.

Ở mỗi bước, ý nghĩa có thể bị thu hẹp, mở rộng hoặc thay đổi ngoài ý muốn. Rà soát chéo giúp kiểm tra xem chuỗi diễn giải có giữ đúng ý định ban đầu và có thể thực hiện được hay không.

### 1.1. Rủi ro khi chỉ một người tự rà soát

Người viết test có thể:

- Mang theo giả định cá nhân mà không nhận ra.
- Hiểu một thuật ngữ theo nghĩa kỹ thuật trong khi nghiệp vụ dùng nghĩa khác.
- Chỉ kiểm tra luồng thành công và bỏ qua chính sách ngoại lệ.
- Chọn expected result dựa trên implementation hiện tại thay vì hợp đồng.
- Thiết kế bước kiểm thử không thể tạo ra trạng thái cần thiết.
- Bỏ qua tác dụng phụ như thanh toán, phát event hoặc ghi audit.

Người triển khai có thể:

- Giải thích hệ thống đang hoạt động thế nào nhưng không xác nhận nó có đúng chính sách không.
- Coi giới hạn hiện tại của code là quy tắc nghiệp vụ.
- Bỏ qua hành vi được yêu cầu nhưng chưa được triển khai.
- Đề xuất bỏ test khó thay vì giải quyết cách kiểm chứng.

Người hiểu nghiệp vụ có thể:

- Mô tả mục tiêu ở mức khái quát mà chưa định nghĩa điều kiện biên.
- Không biết trạng thái kỹ thuật nào ảnh hưởng đến kết quả.
- Giả định thao tác xảy ra tức thời trong khi hệ thống xử lý bất đồng bộ.
- Bỏ qua lỗi từ provider hoặc các trạng thái chuyển tiếp.

Rà soát chéo kết hợp các góc nhìn để tìm những điểm mù này.

### 1.2. Hai câu hỏi cốt lõi

- **Đúng nghiệp vụ không?** Test có phản ánh chính sách, quy tắc, quyền lợi, ngoại lệ và kết quả mà người dùng cần không?
- **Thực hiện được không?** Có thể chuẩn bị trạng thái, kích hoạt hành vi, quan sát kết quả và phân biệt PASS/FAIL trong hệ thống không?

Một test chỉ tốt khi trả lời được cả hai câu hỏi.

### 1.3. Rà soát không thay thế kiểm thử thực thi

Review có thể phát hiện test case sai, thiếu hoặc không khả thi. Nó không chứng minh implementation đã chạy đúng. Sau review vẫn cần thực thi test, thu thập bằng chứng và xử lý defect.

## 2. Những người tham gia và góc nhìn của họ

Thành phần tham gia phụ thuộc tổ chức. Một người có thể đảm nhiệm nhiều vai trò, nhưng cần xác định rõ trách nhiệm và thẩm quyền quyết định.

| Vai trò | Góc nhìn chính | Câu hỏi trọng tâm |
|---|---|---|
| Người hiểu nghiệp vụ / domain expert | Chính sách, quy tắc, thuật ngữ, ngoại lệ | Kết quả này có đúng với nghiệp vụ không? |
| Product owner / business analyst | Phạm vi, ưu tiên, tiêu chí chấp nhận | Yêu cầu nào là bắt buộc và điều gì nằm ngoài phạm vi? |
| Developer / implementer | Luồng xử lý, trạng thái, API, dữ liệu, dependency | Test có thể thực hiện và quan sát được không? |
| Architect / technical lead | Ranh giới, transaction, consistency, kiến trúc | Có bỏ sót tương tác hoặc giới hạn hệ thống không? |
| Tester / test designer | Coverage, oracle, dữ liệu, tính độc lập | Test có phát hiện được hành vi sai và truy vết được không? |
| Operations / SRE | Vận hành, phục hồi, metric, môi trường | Có thể quan sát và tái tạo điều kiện vận hành không? |
| Security / privacy specialist | Quyền, dữ liệu nhạy cảm, lạm dụng | Test có bao phủ rủi ro bảo mật liên quan không? |

Không phải mọi review đều cần tất cả vai trò. Chọn người theo chủ đề và rủi ro. Ví dụ, test tính toán học phí cần người hiểu chính sách giá; test transaction ghi danh đồng thời cần người hiểu database và triển khai.

### 2.1. Người hiểu nghiệp vụ xác nhận điều gì?

- Ý nghĩa của thuật ngữ và trạng thái.
- Điều kiện để một hành động được phép.
- Quy tắc ưu tiên khi nhiều điều kiện cùng xảy ra.
- Ngoại lệ, miễn trừ và tình huống hiếm.
- Kết quả đối với người dùng.
- Tác dụng phụ nghiệp vụ cần có hoặc bị cấm.
- Thứ tự và thời điểm có hiệu lực của chính sách.
- Phạm vi áp dụng theo vai trò, sản phẩm, tenant hoặc thời gian.

### 2.2. Người triển khai xác nhận điều gì?

- Thành phần nào nhận và xử lý hành động.
- Trạng thái được lưu ở đâu và thay đổi qua những bước nào.
- API, event, queue hoặc job nào liên quan.
- Transaction và ranh giới nguyên tử.
- Cách tạo dữ liệu đầu vào và trạng thái tiền điều kiện.
- Cách quan sát kết quả và tác dụng phụ.
- Dependency nào cần thật, có thể fake hoặc cần contract test.
- Timeout, retry, idempotency và eventual consistency.
- Giới hạn môi trường và khả năng tự động hóa.

### 2.3. Người thiết kế test chịu trách nhiệm kết nối

Người thiết kế test không chỉ ghi lại ý kiến. Họ cần:

- Đưa câu hỏi chưa rõ ra ánh sáng.
- Chuyển câu trả lời thành điều kiện kiểm thử cụ thể.
- Xác minh expected result không mâu thuẫn.
- Phân biệt quy tắc đã xác nhận với giả định.
- Đề xuất test bổ sung khi phát hiện gap.
- Cập nhật truy vết và ghi nhận quyết định.

Review không chuyển trách nhiệm phê duyệt chính sách từ chủ sở hữu nghiệp vụ sang tester hoặc developer.

## 3. Đối tượng cần đưa vào review

Rà soát chéo hiệu quả khi người tham gia cùng xem một bộ tài liệu có cấu trúc và biết phần nào cần xác minh.

### 3.1. Tài liệu đầu vào

- Mục tiêu hoặc yêu cầu nguồn.
- Business rule và glossary.
- Acceptance criteria.
- Quy trình hoặc state model.
- Decision table.
- API, event hoặc contract liên quan.
- Risk register hoặc defect lịch sử.
- Phạm vi phiên bản và nền tảng hỗ trợ.

### 3.2. Tài liệu test design

- Test condition.
- Test scenario.
- Test case với tiền điều kiện, dữ liệu, bước thực hiện và expected result.
- Ma trận truy vết.
- Phân lớp tương đương và giá trị biên.
- Bảng quyết định và chuyển trạng thái.
- Dữ liệu test và fixture.
- Test oracle và nguồn bằng chứng.
- Kế hoạch môi trường, dependency và cleanup.

### 3.3. Không yêu cầu reviewer đọc mọi thứ

Gửi đúng phần cần review và chỉ rõ câu hỏi. Nếu tài liệu dài, cung cấp:

- Tóm tắt phạm vi.
- Các quy tắc trọng yếu.
- Những thay đổi kể từ lần review trước.
- Các câu hỏi chưa được quyết định.
- Các test case đại diện.
- Các rủi ro hoặc phát hiện đã biết.

Reviewer vẫn cần đường dẫn đến nguồn chính thức để kiểm tra ngữ cảnh khi cần. Tóm tắt không thay thế nguồn yêu cầu.

## 4. Chuẩn bị trước buổi review

Review không nên bắt đầu bằng việc cả nhóm lần đầu đọc tài liệu trên màn hình. Người điều phối cần chuẩn bị để thời gian được dùng cho việc xác minh và giải quyết vấn đề.

### 4.1. Xác định mục tiêu review

Ví dụ:

- Xác nhận quy tắc ghi danh có được diễn giải đúng.
- Kiểm tra các trường hợp từ chối và ngoại lệ.
- Xác minh test đồng thời có oracle phù hợp.
- Đánh giá tính khả thi của test với database và event broker.
- Kiểm tra truy vết từ acceptance criteria đến test.

Không đặt mục tiêu quá rộng như “review toàn bộ test design” nếu không có đủ thời gian và người có chuyên môn.

### 4.2. Chốt phạm vi và phiên bản

Ghi:

- Module hoặc chức năng.
- Release hoặc build.
- Phiên bản yêu cầu.
- Phiên bản test design.
- Phạm vi bao gồm và loại trừ.
- Các phụ thuộc đã biết.

Nếu reviewer xem bản cũ trong khi test designer đã cập nhật, phát hiện có thể không còn áp dụng.

### 4.3. Gửi tài liệu trước

Gửi trước thời điểm review:

- Link đến yêu cầu và test design.
- Mục tiêu và phạm vi.
- Câu hỏi cần người hiểu nghiệp vụ trả lời.
- Câu hỏi cần người triển khai xác minh.
- Quy ước ghi nhận finding.
- Thời hạn phản hồi nếu review bất đồng bộ.

### 4.4. Chuẩn bị các ví dụ cụ thể

Thay vì hỏi “quy tắc có đúng không?”, đưa ví dụ:

- Khóa học còn đúng một chỗ.
- Khóa học vừa đóng đăng ký.
- Người học bị khóa sau khi mở trang ghi danh.
- Hai request cùng gửi ở thời điểm gần nhau.
- Thanh toán timeout nhưng provider có thể đã xử lý.

Ví dụ cụ thể giúp phát hiện cách hiểu khác nhau nhanh hơn.

### 4.5. Kiểm tra readiness

Trước buổi review, xác nhận:

- Reviewer có đúng chuyên môn.
- Tài liệu có phiên bản và liên kết nguồn.
- Các câu hỏi có thể trả lời trong phạm vi người tham gia.
- Người có thẩm quyền quyết định chính sách có mặt hoặc có kênh phản hồi.
- Có đủ thời gian cho các rủi ro quan trọng.

Nếu thiếu người có thẩm quyền, có thể ghi nhận câu hỏi nhưng không tự biến ý kiến của người khác thành quyết định chính thức.

## 5. Quy trình review theo từng bước

Một quy trình đơn giản có thể gồm sáu bước:

1. Mở đầu và nhắc lại mục tiêu, phạm vi.
2. Xác nhận thuật ngữ và quy tắc nguồn.
3. Đi qua test condition và scenario.
4. Rà soát test case, dữ liệu, expected result và bằng chứng.
5. Ghi finding, quyết định và hành động.
6. Tổng kết phần đã thống nhất, phần còn mở và owner.

### 5.1. Mở đầu

Người điều phối nhắc:

- Mục tiêu review.
- Phiên bản tài liệu.
- Phạm vi.
- Vai trò và quyền quyết định.
- Cách ghi nhận finding.
- Thời gian cho từng chủ đề.

### 5.2. Xác nhận ngôn ngữ nghiệp vụ

Trước khi review các test case, thống nhất thuật ngữ:

- “Đăng ký mở” có nghĩa là được phép gửi request hay được phép hoàn tất ghi danh?
- “Còn chỗ” được tính theo enrollment đã xác nhận hay cả reservation đang giữ?
- “Đã thanh toán” là provider xác nhận hay hệ thống đã commit trạng thái?
- “Hủy” có giải phóng chỗ ngay hay cần xử lý nền?

Một thuật ngữ mơ hồ có thể khiến nhiều test case đều sai theo cùng một cách.

### 5.3. Review theo quy tắc, không chỉ theo từng dòng

Với mỗi quy tắc:

- Xác định điều kiện.
- Xác định kết quả.
- Tìm trường hợp đúng và sai.
- Kiểm tra biên và ngoại lệ.
- Kiểm tra trạng thái trước/sau.
- Kiểm tra tác dụng phụ.
- Xem test nào cung cấp bằng chứng.

Điều này giúp reviewer thấy được khoảng trống giữa quy tắc và test, thay vì chỉ sửa câu chữ.

### 5.4. Review tính khả thi

Với mỗi test case, hỏi:

- Có thể tạo tiền điều kiện không?
- Có thể tạo dữ liệu ở đúng trạng thái không?
- Hành động nào kích hoạt logic?
- Test quan sát kết quả từ đâu?
- Có độ trễ hoặc eventual consistency không?
- Có thể chạy lại mà không bị dữ liệu cũ ảnh hưởng không?
- Dependency nào cần thật?
- Test cleanup những gì?

### 5.5. Kết thúc review

Tóm tắt:

- Quy tắc đã được xác nhận.
- Test case đã được chấp nhận.
- Finding cần sửa.
- Câu hỏi chờ quyết định.
- Rủi ro còn lại.
- Owner và thời hạn.
- Phiên bản tài liệu sẽ được cập nhật.

Không kết thúc chỉ bằng câu “mọi người đồng ý”.

## 6. Rà soát nghiệp vụ: các câu hỏi trọng tâm

Người hiểu nghiệp vụ nên tập trung vào tính đúng đắn và tính đầy đủ của hành vi được mô tả.

### 6.1. Điều kiện cho phép và từ chối

- Ai được phép thực hiện hành động?
- Cần thỏa những điều kiện nào?
- Có điều kiện nào ưu tiên hơn điều kiện khác?
- Nếu nhiều điều kiện không hợp lệ cùng lúc, lỗi nào được trả?
- Có trường hợp miễn trừ không?
- Quy tắc có khác nhau theo tenant, loại khóa học hoặc nhóm người dùng không?

### 6.2. Biên và ngoại lệ

- Giá trị nhỏ nhất/lớn nhất được chấp nhận là gì?
- Điều gì xảy ra ngay dưới và trên biên?
- Trường thiếu khác null hoặc rỗng không?
- Hành vi có khác khi dữ liệu cũ hoặc chưa đồng bộ không?
- Có ngoại lệ theo thời gian, múi giờ hoặc lịch học không?

### 6.3. Trạng thái và chuyển trạng thái

- Những trạng thái nào tồn tại?
- Sự kiện nào cho phép chuyển trạng thái?
- Có chuyển đổi bị cấm không?
- Trạng thái terminal có thể bị thay đổi không?
- Hành động lặp có idempotent không?
- Hủy, hoàn tiền hoặc retry có thay đổi kết quả không?

### 6.4. Kết quả và tác dụng phụ

- Người dùng nhìn thấy thông báo nào?
- Dữ liệu nào được tạo hoặc cập nhật?
- Có gửi thông báo hoặc phát event không?
- Có thu tiền, giữ chỗ hoặc giải phóng tài nguyên không?
- Nếu thất bại giữa chừng, trạng thái nào được giữ lại?

### 6.5. Ví dụ không đủ rõ

Phát biểu: “Người học có thể ghi danh khi khóa học còn chỗ.”

Cần làm rõ:

- Tài khoản phải hoạt động không?
- Vai trò nào được ghi danh?
- Đăng ký phải đang mở không?
- Reservation đang chờ có chiếm chỗ không?
- Có cho phép ghi danh lặp không?
- Chỗ được giữ tại thời điểm nào?
- Thanh toán thất bại có giải phóng chỗ không?

Không nên viết expected result cho đến khi các điều kiện ảnh hưởng kết quả đã được xác nhận hoặc được ghi rõ là giả định.

## 7. Rà soát triển khai: các câu hỏi trọng tâm

Người triển khai giúp xác nhận test có thể thực hiện trên hệ thống thật và chỉ ra các ranh giới dễ bị bỏ sót.

### 7.1. Luồng xử lý

- Request đi qua thành phần nào?
- Kiểm tra quyền diễn ra ở đâu?
- Business rule được thực thi ở service hay database?
- Có bước bất đồng bộ không?
- Khi nào trạng thái được commit?
- Có event hoặc callback sau commit không?

### 7.2. Dữ liệu và transaction

- Test có thể tạo dữ liệu nền chính xác không?
- Những bản ghi nào cần tồn tại trước hành động?
- Có ràng buộc unique hoặc foreign key không?
- Transaction bao gồm những thao tác nào?
- Isolation level có ảnh hưởng kết quả không?
- Cleanup có thể xóa dữ liệu mà không phá dữ liệu dùng chung không?

### 7.3. Dependency và tích hợp

- Có API hoặc message broker liên quan không?
- Có thể fake dependency nào và cần dùng thật dependency nào?
- Contract có phiên bản không?
- Retry và timeout hoạt động ra sao?
- Có thể quan sát request, event và response không?
- Test có thể phân biệt lỗi từ ứng dụng với lỗi môi trường không?

### 7.4. Khả năng quan sát

- Kết quả được lưu ở đâu?
- Có correlation ID không?
- Có thể truy vấn trạng thái cuối không?
- Event có thể được thu thập trong test không?
- Log hoặc metric nào chứng minh tác dụng phụ?
- Có độ trễ nhất quán cần chờ không?

### 7.5. Không biến implementation hiện tại thành luật nghiệp vụ

Developer có thể nói “code hiện tại cho phép X”. Điều đó không chứng minh chính sách muốn cho phép X. Review cần ghi nhận:

- Hành vi hiện tại.
- Hành vi được yêu cầu.
- Khoảng cách giữa hai bên.
- Người có thẩm quyền xác nhận quy tắc.

Nếu implementation sai yêu cầu, test phải giữ expected result theo yêu cầu đã xác nhận để phát hiện defect.

## 8. Rà soát chất lượng của test case

Sau khi xác nhận quy tắc, cả hai góc nhìn cùng xem test case có thể chứng minh quy tắc đó không.

### 8.1. Tiền điều kiện

- Có mô tả đủ trạng thái cần thiết không?
- Trạng thái được tạo bằng API, fixture hay migration?
- Có phụ thuộc vào test khác không?
- Có trạng thái nào có thể thay đổi trong lúc chạy không?

### 8.2. Đầu vào

- Dữ liệu có đại diện cho lớp hoặc biên không?
- Giá trị có hợp lệ theo schema không?
- Có thiếu trường, null, empty hoặc enum lạ không?
- Dữ liệu có thể tái lập không?
- Có dùng dữ liệu cá nhân hoặc bí mật không cần thiết không?

### 8.3. Bước thực hiện

- Hành động có kích hoạt đúng luồng cần kiểm tra không?
- Có bước nào không cần thiết?
- Thứ tự bước có được hợp đồng quy định không?
- Có cần đồng bộ hóa hoặc chờ điều kiện không?
- Có tạo race hoặc side effect ngoài mục tiêu không?

### 8.4. Expected result

- Kết quả có cụ thể và quan sát được không?
- Có kiểm tra cả trạng thái và tác dụng phụ quan trọng không?
- Có phân biệt lỗi nghiệp vụ với lỗi kỹ thuật không?
- Có kiểm tra dữ liệu cuối và lịch sử khi cần không?
- Expected có xuất phát từ yêu cầu thay vì implementation không?

### 8.5. Khả năng tái lập

- Test có độc lập không?
- Có kiểm soát clock, random và thứ tự không?
- Có deadline cho thao tác bất đồng bộ không?
- Có cleanup sau PASS và FAIL không?
- Có thể chạy trong CI với dữ liệu và môi trường đã định nghĩa không?

## 9. Ví dụ xuyên suốt: rà soát test ghi danh khóa học

Giả sử yêu cầu ban đầu:

“Người học đang hoạt động có thể ghi danh khóa học nếu đăng ký đang mở và còn chỗ. Hệ thống không được vượt sức chứa.”

### 9.1. Test design ban đầu

| Test ID | Tình huống | Expected |
|---|---|---|
| ENR-01 | Người học hợp lệ, khóa học mở, còn chỗ | Ghi danh thành công |
| ENR-02 | Khóa học hết chỗ | Từ chối |
| ENR-03 | Khóa học đóng | Từ chối |

Bảng này là điểm khởi đầu, nhưng chưa đủ để chứng minh toàn bộ yêu cầu.

### 9.2. Góc nhìn nghiệp vụ

Người hiểu nghiệp vụ đặt câu hỏi:

- Người học có thể ghi danh nếu tài khoản bị khóa không?
- Reservation đang chờ có được tính vào sức chứa không?
- Nếu người học đã ghi danh, request lặp trả kết quả gì?
- Nếu thanh toán bị từ chối, chỗ có được giải phóng ngay không?
- Khi hai người cùng tranh một chỗ, ai được ưu tiên?
- Khóa học đóng trong lúc request đang xử lý thì kết quả thế nào?

Sau khi chủ sở hữu xác nhận chính sách, có thể bổ sung:

- Tài khoản không hoạt động bị từ chối.
- Reservation hợp lệ chiếm chỗ trong thời gian giữ.
- Request lặp cùng idempotency key không tạo ghi danh thứ hai.
- Thanh toán thất bại giải phóng reservation theo quy trình.
- Không quy định người thắng giữa hai request cạnh tranh nếu không có chính sách ưu tiên.

### 9.3. Góc nhìn triển khai

Developer xác nhận:

- API tạo reservation trước khi gọi provider thanh toán.
- Reservation có thời hạn.
- Worker cập nhật trạng thái thanh toán bất đồng bộ.
- Ghi danh và event xác nhận được commit theo transaction/outbox.
- Endpoint đọc trạng thái có thể trễ ngắn so với event.

Thông tin này làm rõ các test cần thiết:

- Chờ reservation được tạo bằng điều kiện có deadline.
- Kiểm tra expiration và release.
- Gửi callback thanh toán lặp.
- Xác minh event chỉ được phát theo trạng thái commit.
- Không kiểm tra trạng thái ngay lập tức bằng sleep cố định.

### 9.4. Test case sau review

| Test ID | Điều kiện | Hành động | Expected |
|---|---|---|---|
| ENR-01 | Tài khoản hoạt động, vai trò learner, đăng ký mở, còn chỗ | Ghi danh | Một enrollment được xác nhận |
| ENR-02 | Còn 0 chỗ | Ghi danh | Từ chối; không tạo enrollment |
| ENR-03 | Đăng ký đóng | Ghi danh | Từ chối theo mã lỗi đã thống nhất |
| ENR-04 | Tài khoản bị khóa | Ghi danh | Từ chối; không giữ chỗ |
| ENR-05 | Reservation đang còn hiệu lực chiếm chỗ cuối | Ghi danh người khác | Từ chối hoặc chờ theo chính sách |
| ENR-06 | Cùng idempotency key gửi lặp | Gửi hai request | Chỉ một kết quả nghiệp vụ và một tác dụng phụ |
| ENR-07 | Hai người tranh một chỗ | Gửi đồng thời | Không vượt sức chứa; một xác nhận tối đa |
| ENR-08 | Payment callback gửi lặp | Phát callback hai lần | Không thu tiền hoặc ghi danh trùng |
| ENR-09 | Thanh toán thất bại | Hoàn tất callback thất bại | Reservation được giải phóng theo thời hạn |
| ENR-10 | Khóa học đóng trong lúc xử lý | Cạnh tranh thay đổi trạng thái | Kết quả theo điểm kiểm tra và chính sách đã xác nhận |

### 9.5. Review tính khả thi

| Test | Góc nhìn nghiệp vụ cần xác nhận | Góc nhìn triển khai cần xác nhận |
|---|---|---|
| ENR-05 | Reservation nào chiếm chỗ và trong bao lâu? | Nguồn dữ liệu và trạng thái reservation |
| ENR-06 | Idempotency key có phạm vi theo người học hay request? | Unique constraint và nơi lưu key |
| ENR-07 | Có quy tắc ưu tiên người thắng không? | Transaction isolation và cơ chế giữ chỗ |
| ENR-08 | Callback lặp có được xem là bình thường không? | Deduplication và idempotent handler |
| ENR-09 | Khi nào chỗ được giải phóng? | Worker, timeout và cleanup |
| ENR-10 | Chính sách khi khóa học đóng giữa request là gì? | Thời điểm kiểm tra và transaction boundary |

### 9.6. Kết quả review

Review có thể kết luận:

- Quy tắc ghi danh cơ bản đã rõ.
- Quy tắc ưu tiên giữa hai request chưa được xác định; không được giả định A hoặc B thắng.
- Cơ chế reservation và callback cần test tích hợp.
- Test concurrency cần database phù hợp, không chỉ fake repository.
- Một số trạng thái đọc có eventual consistency; cần wait condition có deadline.
- Test case cần bổ sung expected effects cho enrollment, reservation, payment và event.

Những kết luận này là đầu vào cho bản test design tiếp theo và quyết định của chủ sở hữu nghiệp vụ.

## 10. Phân loại phát hiện trong review

Không phải mọi nhận xét đều là defect. Phân loại giúp biết ai cần xử lý và quyết định nào cần thiết.

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Requirement defect | Yêu cầu mâu thuẫn, thiếu hoặc sai | Hai tài liệu quy định thời hạn reservation khác nhau |
| Test design defect | Test không kiểm tra đúng hoặc đủ | Test hết chỗ nhưng không xác minh không tạo enrollment |
| Implementation concern | Cách thực thi có thể cản trở test hoặc tạo rủi ro | Không có cách truy vấn trạng thái reservation |
| Clarification | Cần người có thẩm quyền giải thích | Callback đến sau khi reservation hết hạn xử lý thế nào? |
| Assumption | Điều đang tạm giả định nhưng chưa xác nhận | Mọi khóa học dùng cùng timezone |
| Risk | Hậu quả có thể xảy ra nếu điểm chưa rõ không được xử lý | Có thể giữ chỗ vô thời hạn |
| Improvement | Đề xuất tăng độ rõ hoặc khả năng bảo trì | Đổi tên test case cho dễ đọc |
| Out of scope | Vấn đề được ghi nhận nhưng không thuộc phạm vi review | Kiểm tra giao diện trang hồ sơ |

### 10.1. Clarification không phải lỗi

Nếu yêu cầu chưa nói rõ điều kiện, reviewer nên đặt câu hỏi và ghi trạng thái chờ quyết định. Không tự sửa expected result theo ý kiến cá nhân.

### 10.2. Assumption phải có owner

Mỗi giả định cần:

- Nội dung.
- Lý do phải giả định.
- Tác động nếu sai.
- Người xác nhận.
- Thời hạn cần xác nhận.
- Cách xử lý nếu chưa có quyết định.

### 10.3. Improvement không được che finding nghiêm trọng

Góp ý về tên hoặc định dạng không nên làm lu mờ lỗi về quyền, dữ liệu hoặc quy tắc nghiệp vụ. Phân loại theo tác động và ưu tiên xử lý.

## 11. Ghi nhận finding và theo dõi hành động

Finding cần đủ thông tin để người nhận có thể xử lý mà không phải hỏi lại toàn bộ bối cảnh.

### 11.1. Mẫu finding

~~~text
Finding ID:
Review session:
Artifact / version:
Location / Test ID:
Category:
Description:
Evidence / source:
Expected or rule:
Observed issue:
Impact / risk:
Suggested action:
Owner:
Due date:
Disposition:
Resolution evidence:
Reviewer verification:
~~~

### 11.2. Mô tả finding cụ thể

Không nên:

“Test ghi danh chưa tốt.”

Nên:

“REV-ENR-04 — ENR-07 chỉ kiểm tra số lượng enrollment sau khi hai request hoàn tất. Test chưa kiểm tra reservation đang hoạt động và event xác nhận, nên có thể bỏ sót trường hợp hai request cùng được xác nhận nhưng một reservation bị dọn sau đó. Đề nghị bổ sung assertion cho reservation và event log; nguồn: ENR-AC-06 và chính sách giữ chỗ.”

### 11.3. Ưu tiên

Có thể phân loại:

- Critical: có thể làm sai tiền, mất dữ liệu, cấp quyền trái phép hoặc vi phạm yêu cầu bắt buộc.
- High: ảnh hưởng lớn đến luồng chính hoặc nhiều người dùng.
- Medium: ảnh hưởng có giới hạn, có workaround.
- Low: cải thiện độ rõ, bảo trì hoặc báo cáo.

Thang mức độ cần phù hợp quy ước của nhóm. Không dùng severity chỉ dựa vào mức khó sửa.

### 11.4. Theo dõi trạng thái

Một finding có thể đi qua:

- Open.
- Clarification pending.
- Assigned.
- Updated.
- Ready for re-review.
- Verified.
- Accepted with rationale.
- Deferred.

Không đóng finding chỉ vì tác giả trả lời “đã sửa”. Reviewer hoặc người được giao cần kiểm tra thay đổi và bằng chứng.

## 12. Giải quyết bất đồng

Bất đồng thường xuất hiện khi yêu cầu chưa đủ rõ hoặc khi nghiệp vụ và kỹ thuật nhìn cùng một hành vi từ hai góc độ khác nhau.

### 12.1. Tách ba loại câu hỏi

1. **Sự thật hiện tại:** hệ thống đang hoạt động thế nào?
2. **Yêu cầu mong muốn:** nghiệp vụ muốn hành vi nào?
3. **Cách triển khai:** giải pháp nào có thể đáp ứng yêu cầu?

Không dùng câu trả lời cho một loại để thay thế loại khác. “Code đang làm như vậy” chỉ mô tả hiện trạng; nó không tự quyết định chính sách.

### 12.2. Trở về nguồn có thẩm quyền

Khi hai người hiểu quy tắc khác nhau:

- Tìm yêu cầu hoặc chính sách đã phê duyệt.
- Kiểm tra glossary và quyết định trước đó.
- Xác định ai có thẩm quyền quyết định.
- Ghi lại cách hiểu đang tranh luận.
- Chuyển câu hỏi đến owner nếu nguồn chưa đủ.

Không biểu quyết để thay thế quyết định nghiệp vụ nếu người tham gia không có thẩm quyền.

### 12.3. Dùng ví dụ và phản ví dụ

Nếu tranh luận “reservation có chiếm chỗ không?”, hãy thử:

- Một reservation còn hiệu lực.
- Một reservation đã hết hạn.
- Hai reservation cùng lúc cho chỗ cuối.
- Reservation đã thanh toán nhưng chưa có enrollment.
- Callback thất bại đến sau khi reservation hết hạn.

Ví dụ làm rõ hệ quả của từng cách hiểu.

### 12.4. Ghi quyết định và tác động

Quyết định cần ghi:

- Câu hỏi.
- Các phương án.
- Phương án được chọn.
- Người quyết định.
- Ngày và phiên bản áp dụng.
- Yêu cầu, test case và thành phần bị ảnh hưởng.
- Rủi ro còn lại.

Nếu chưa có quyết định, giữ trạng thái open hoặc assumption; không tự đóng.

## 13. Các hình thức review

Chọn cách review theo rủi ro, độ phức tạp và mức cần tương tác.

### 13.1. Asynchronous review

Reviewer đọc tài liệu và ghi nhận nhận xét qua công cụ quản lý hoặc tài liệu chung.

Phù hợp khi:

- Nội dung tương đối độc lập.
- Reviewer cần thời gian kiểm tra nguồn.
- Câu hỏi có thể trả lời riêng.
- Nhóm phân tán múi giờ.

Giới hạn:

- Dễ kéo dài nếu câu hỏi chưa rõ.
- Bất đồng phức tạp khó giải quyết qua comment rời rạc.
- Người tham gia có thể không đọc cùng phiên bản.

### 13.2. Walkthrough

Tác giả dẫn người tham gia qua quy tắc và test case, giải thích ý định và mời phản hồi.

Phù hợp khi:

- Test design mới.
- Cần truyền đạt ngữ cảnh.
- Có nhiều luồng hoặc trạng thái.
- Reviewer chưa quen sản phẩm.

Tác giả nên để thời gian cho câu hỏi và không biến walkthrough thành buổi thuyết trình chỉ để xin đồng thuận.

### 13.3. Inspection

Review có cấu trúc với vai trò, checklist, tiêu chí và biên bản finding.

Phù hợp khi:

- Chức năng có rủi ro cao.
- Quy tắc phức tạp.
- Có yêu cầu tuân thủ hoặc audit.
- Sai sót có hậu quả lớn.

Inspection cần chuẩn bị kỹ và có người điều phối để tập trung vào lỗi của artifact, không biến thành đánh giá cá nhân.

### 13.4. Pair review

Hai người cùng xem một test design và đặt câu hỏi trực tiếp.

Phù hợp với:

- Một nhóm test case nhỏ.
- Cần làm rõ nhanh.
- Người triển khai và tester cần xác minh khả năng quan sát.

Nếu cần quyết định chính sách, vẫn phải có owner nghiệp vụ.

## 14. Checklist cho người hiểu nghiệp vụ

- [ ] Thuật ngữ và trạng thái được dùng đúng.
- [ ] Mục tiêu người dùng được phản ánh trong test.
- [ ] Điều kiện cho phép và từ chối đầy đủ.
- [ ] Quy tắc ưu tiên giữa nhiều điều kiện được xác định.
- [ ] Giá trị biên và ngoại lệ quan trọng được xét.
- [ ] Vai trò, quyền và phạm vi dữ liệu được bao phủ.
- [ ] Thời điểm hiệu lực của chính sách được xác định.
- [ ] Trạng thái chuyển tiếp và terminal được kiểm tra.
- [ ] Hành động lặp và retry có quy tắc rõ.
- [ ] Tác dụng phụ như thanh toán, giữ chỗ và thông báo được xem xét.
- [ ] Expected result phù hợp với chính sách đã phê duyệt.
- [ ] Không có giả định nghiệp vụ chưa được ghi nhận.

## 15. Checklist cho người triển khai

- [ ] Luồng xử lý và thành phần liên quan được xác định.
- [ ] Trạng thái và nơi lưu dữ liệu được hiểu rõ.
- [ ] Tiền điều kiện có thể tạo bằng cách được hỗ trợ.
- [ ] API, event, queue và dependency được nhận diện.
- [ ] Transaction và ranh giới nguyên tử được xem xét.
- [ ] Cách quan sát kết quả và tác dụng phụ khả thi.
- [ ] Eventual consistency và độ trễ được tính đến.
- [ ] Timeout, retry, idempotency và cancellation được xem xét.
- [ ] Test data và cleanup không ảnh hưởng môi trường dùng chung.
- [ ] Dependency fake và thật được chọn đúng mục tiêu.
- [ ] Môi trường có thể chạy test đủ đại diện.
- [ ] Log, metric, trace hoặc correlation ID hỗ trợ chẩn đoán.
- [ ] Không dùng implementation hiện tại để tự thay thế quy tắc nghiệp vụ.

## 16. Checklist cho người thiết kế test và điều phối review

- [ ] Mục tiêu, phạm vi và phiên bản review được công bố.
- [ ] Người tham gia có chuyên môn và quyền quyết định phù hợp.
- [ ] Tài liệu nguồn và test design được gửi trước.
- [ ] Mỗi test case có ID và liên kết nguồn.
- [ ] Tiền điều kiện, đầu vào, hành động và expected result rõ.
- [ ] Oracle kiểm tra đúng kết quả và tác dụng phụ.
- [ ] Test bao phủ lớp, biên, trạng thái và rủi ro quan trọng.
- [ ] Có phân biệt defect, clarification, assumption, risk và improvement.
- [ ] Finding có bằng chứng, tác động, owner và thời hạn.
- [ ] Bất đồng được chuyển đến nguồn có thẩm quyền.
- [ ] Quyết định và thay đổi được ghi lại.
- [ ] Hành động đã hoàn thành được xác minh trước khi đóng.
- [ ] Các câu hỏi còn mở và rủi ro còn lại được báo cáo.

## 17. Mẫu agenda và biên bản review

### 17.1. Agenda

~~~text
Tên review:
Chức năng / module:
Release / build:
Phiên bản yêu cầu:
Phiên bản test design:

Mục tiêu:
Phạm vi:
Ngoài phạm vi:

Người hiểu nghiệp vụ:
Người triển khai:
Người thiết kế test:
Người điều phối:

1. Xác nhận mục tiêu và phạm vi
2. Xác nhận thuật ngữ và quy tắc nguồn
3. Rà soát scenario và điều kiện
4. Rà soát dữ liệu, bước và expected result
5. Rà soát khả năng thực thi và bằng chứng
6. Ghi finding và quyết định
7. Chốt owner, deadline và re-review
~~~

### 17.2. Biên bản

~~~text
REVIEW ID:
DATE:
ARTIFACT / VERSION:
PARTICIPANTS:
SCOPE:

CONFIRMED RULES:
- Rule ID:
- Decision:
- Decision owner:
- Source:

FINDINGS:
- Finding ID:
- Category:
- Location / Test ID:
- Description:
- Evidence:
- Impact:
- Priority:
- Owner:
- Due date:
- Status:

OPEN QUESTIONS:
- Question:
- Required decision maker:
- Due date:
- Temporary assumption (if any):

ACCEPTED RISKS:
- Risk:
- Rationale:
- Approver:
- Scope / expiry:
- Monitoring / mitigation:

REVIEW OUTCOME:
- Accepted / changes required / blocked / partial
- Re-review required:
- Next review date:
~~~

### 17.3. Ví dụ finding

~~~text
Finding ID: REV-ENR-07
Category: Test design defect
Location: ENR-07
Description:
Test xác minh số enrollment cuối nhưng không kiểm tra reservation
và event xác nhận. Một reservation dư có thể bị cleanup sau đó,
khiến trạng thái cuối trông đúng dù hệ thống đã phát xác nhận trùng.
Evidence:
ENR-AC-06; enrollment event contract v2.
Impact:
Có thể gửi thông báo hoặc kích hoạt thanh toán hai lần.
Suggested action:
Kiểm tra reservation, event count và idempotency key.
Owner: Test designer
Disposition: Open
~~~

## 18. Đo hiệu quả của review

Review không nên được đánh giá chỉ bằng số comment hoặc số người tham gia. Một review có ích khi phát hiện vấn đề quan trọng và làm rõ quyết định trước khi chi phí sửa tăng.

Có thể theo dõi:

- Số finding theo loại và mức độ.
- Tỷ lệ finding được xác nhận là có giá trị.
- Số câu hỏi nghiệp vụ được giải quyết.
- Thời gian từ finding đến quyết định.
- Tỷ lệ hành động hoàn tất đúng hạn.
- Số defect được phát hiện sau review nhưng lẽ ra có thể tìm thấy trong review.
- Số test bị sửa vì hiểu sai yêu cầu.
- Tỷ lệ finding tái diễn ở các lần review sau.

### 18.1. Không tối ưu số finding

Nhiều comment nhỏ không nhất thiết là review tốt. Reviewer không nên cố tìm lỗi câu chữ để tăng số lượng. Ưu tiên finding có ảnh hưởng đến tính đúng, khả năng kiểm thử, rủi ro hoặc truy vết.

### 18.2. Review không phải đánh giá cá nhân

Mục tiêu là cải thiện artifact và quyết định. Tránh gắn finding với năng lực hoặc tính cách của tác giả. Ghi rõ vấn đề, bằng chứng và hành động cần thiết.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ mời developer review test | Có thể bỏ sót chính sách nghiệp vụ | Mời domain expert hoặc owner phù hợp |
| Chỉ mời người hiểu nghiệp vụ | Test có thể không thực hiện được | Có người triển khai xác minh khả năng kỹ thuật |
| Review không có phạm vi | Thảo luận lan man và bỏ sót nội dung | Chốt mục tiêu, artifact và phiên bản |
| Chỉ đọc câu chữ | Không phát hiện gap về dữ liệu và oracle | Đi qua quy tắc, trạng thái và bằng chứng |
| Coi implementation hiện tại là yêu cầu | Hợp thức hóa defect | Đối chiếu nguồn đã phê duyệt |
| Không ghi câu hỏi chưa rõ | Giả định trở thành expected result | Tạo clarification và owner |
| Đồng ý miệng rồi không cập nhật tài liệu | Quyết định không truy vết được | Ghi biên bản và version |
| Đóng finding khi tác giả nói đã sửa | Có thể bỏ sót lỗi còn lại | Re-review và xác minh bằng chứng |
| Chấp nhận mọi đề xuất của reviewer | Phạm vi bị thay đổi ngoài thẩm quyền | Xác định quyền quyết định |
| Bỏ qua khả năng quan sát | Test chạy nhưng không chứng minh được kết quả | Xác định oracle và nguồn bằng chứng |
| Dùng một buổi review cho mọi rủi ro | Không đủ độ sâu | Chọn walkthrough, pair review hoặc inspection |
| Chỉ đo số lượng comment | Khuyến khích finding nhỏ và hình thức | Đánh giá giá trị, tác động và hành động |

## 20. Quy trình rà soát chéo hoàn chỉnh

1. Xác định mục tiêu, phạm vi và phiên bản artifact.
2. Chọn người hiểu nghiệp vụ, người triển khai và vai trò hỗ trợ theo rủi ro.
3. Gửi yêu cầu, quy tắc, mô hình và test design trước review.
4. Chuẩn bị câu hỏi về chính sách, ngoại lệ, trạng thái và khả năng thực thi.
5. Xác nhận thuật ngữ và nguồn có thẩm quyền.
6. Rà soát từng quy tắc với scenario và test condition tương ứng.
7. Kiểm tra tiền điều kiện, dữ liệu, hành động và expected result.
8. Kiểm tra oracle, tác dụng phụ, dependency, môi trường và cleanup.
9. Phân loại finding và xác định mức ưu tiên.
10. Chuyển câu hỏi chính sách chưa rõ đến đúng decision owner.
11. Ghi quyết định, assumption, risk, owner và deadline.
12. Cập nhật test design và ma trận truy vết.
13. Re-review những phần đã thay đổi.
14. Đóng finding khi đã xác minh hoặc có quyết định chấp nhận phù hợp.
15. Lưu biên bản và báo cáo phần còn mở.

## 21. Checklist tổng kết

- [ ] Có người hiểu nghiệp vụ và người triển khai tham gia đúng phạm vi.
- [ ] Mục tiêu và phiên bản tài liệu được xác định.
- [ ] Nguồn yêu cầu và thuật ngữ có thể truy cập.
- [ ] Quy tắc, ngoại lệ và điều kiện ưu tiên đã được xem xét.
- [ ] Test case có tiền điều kiện, đầu vào, hành động và expected result.
- [ ] Lớp tương đương, biên, trạng thái và tổ hợp rủi ro được xem xét.
- [ ] Tác dụng phụ và dữ liệu cuối được kiểm tra.
- [ ] Cách tạo dữ liệu và quan sát kết quả khả thi.
- [ ] Transaction, dependency, retry và eventual consistency được xem xét.
- [ ] Assumption và câu hỏi chưa quyết định được ghi rõ.
- [ ] Finding có phân loại, bằng chứng, tác động, owner và deadline.
- [ ] Quyết định nghiệp vụ do người có thẩm quyền xác nhận.
- [ ] Bất đồng có nguồn tham chiếu và kết luận truy vết được.
- [ ] Thay đổi sau review được re-review.
- [ ] Finding chỉ đóng sau khi xác minh hoặc có quyết định chấp nhận.
- [ ] Rủi ro còn lại và phần ngoài phạm vi được báo cáo.

## Kết luận

Rà soát chéo với người hiểu nghiệp vụ và người triển khai giúp kiểm tra cả tính đúng đắn lẫn khả năng thực hiện của test design. Người hiểu nghiệp vụ xác nhận quy tắc, ngoại lệ và kết quả; người triển khai xác nhận trạng thái, ranh giới, dữ liệu và cách quan sát; người thiết kế test kết nối các ý kiến thành test case có oracle và truy vết rõ. Hãy chuẩn bị mục tiêu và nguồn, đi qua từng quy tắc, ghi finding cùng bằng chứng, chuyển câu hỏi chính sách đến đúng người quyết định và xác minh thay đổi trước khi đóng. Một buổi review có giá trị khi làm lộ giả định, giải quyết điểm mơ hồ và tạo ra hành động cụ thể, chứ không chỉ tạo ra một dấu xác nhận.
