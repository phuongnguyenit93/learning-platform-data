# Vai trò của con người trong khám phá, học và đánh giá trải nghiệm

**Chương:** Thủ công và tự động  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao phán đoán, sự tò mò và khả năng học hỏi của con người vẫn quan trọng trong kiểm thử phần mềm.
2. Phân biệt kiểm thử khám phá có định hướng với việc thao tác ngẫu nhiên hoặc chỉ làm theo checklist.
3. Lập charter, xác định phạm vi, timebox và câu hỏi cần khám phá cho một phiên kiểm thử.
4. Quan sát hành vi, đặt giả thuyết, thử nghiệm và điều chỉnh hướng kiểm tra dựa trên bằng chứng mới.
5. Đánh giá trải nghiệm sử dụng bằng nhiệm vụ thực tế, quan sát và phản hồi của người dùng.
6. Nhận diện thiên kiến của người kiểm thử và giảm ảnh hưởng của chúng lên kết luận.
7. Ghi chép bằng chứng đủ rõ để tái hiện, thảo luận và chuyển thành test case hoặc defect report.
8. Chọn phần việc phù hợp cho kiểm thử thủ công, tự động hóa hoặc kết hợp cả hai.
9. Cộng tác với người dùng, Product Owner, developer, designer và chuyên gia lĩnh vực trong quá trình đánh giá.
10. Bảo vệ quyền riêng tư, sự đồng ý và khả năng tiếp cận khi quan sát hoặc nghiên cứu trải nghiệm.

## 1. Vì sao con người vẫn giữ vai trò quan trọng?

Tự động hóa có thể chạy lại hàng nghìn lần một kịch bản, so sánh kết quả với expected, kiểm tra dữ liệu và cảnh báo khi một hành vi đã biết thay đổi. Nhưng phần mềm được dùng trong bối cảnh phong phú hơn những gì một bộ assertion có thể mô tả sẵn. Người dùng có mục tiêu, thói quen, mức hiểu biết, thiết bị và kỳ vọng khác nhau. Một tính năng có thể đáp ứng đúng từng yêu cầu kỹ thuật nhưng vẫn gây khó hiểu, tạo thêm bước không cần thiết hoặc khiến người dùng không biết phải làm gì tiếp theo.

Ví dụ, màn hình đăng ký khóa học có thể:

- Trả HTTP 200.
- Lưu bản ghi đăng ký đúng schema.
- Gửi email xác nhận.
- Chuyển trạng thái sang CONFIRMED.

Tất cả kiểm tra tự động đều PASS. Tuy nhiên, người học vẫn có thể không biết mình đã đăng ký thành công vì thông báo chỉ xuất hiện thoáng qua, mã khóa học khó tìm và email đến sau nhiều phút mà không có trạng thái chờ rõ ràng. Đây là vấn đề trải nghiệm cần được quan sát trong bối cảnh sử dụng.

Con người đóng góp những năng lực quan trọng:

- **Khám phá:** nhận ra hành vi, tình huống hoặc rủi ro chưa được mô tả.
- **Diễn giải:** hiểu điều gì có ý nghĩa với người dùng trong bối cảnh cụ thể.
- **Đặt câu hỏi:** tìm điểm mơ hồ, giả định và mâu thuẫn trong yêu cầu.
- **Thích nghi:** thay đổi hướng kiểm tra khi phát hiện thông tin mới.
- **Đánh giá:** cân nhắc mức độ hữu ích, dễ hiểu, phù hợp và tác động.
- **Đồng cảm:** nhìn vấn đề từ góc nhìn của nhóm người dùng khác nhau.
- **Kết nối bằng chứng:** tổng hợp phản hồi, hành vi, dữ liệu và quy tắc để đưa ra nhận định có căn cứ.

Vai trò của con người không làm giảm giá trị tự động hóa. Hai cách tiếp cận bổ trợ nhau: con người khám phá điều cần biết và xác định điều gì có ý nghĩa; tự động hóa giúp xác minh ổn định những quy tắc đã hiểu rõ và cần lặp lại.

## 2. Kiểm thử thủ công, khám phá và tự động hóa

Các thuật ngữ này liên quan nhưng không đồng nghĩa.

| Cách tiếp cận | Đặc điểm | Ví dụ |
|---|---|---|
| Kiểm thử thủ công theo kịch bản | Người kiểm thử thực hiện các bước đã xác định và so sánh expected | Chạy checklist tạo tài khoản |
| Kiểm thử khám phá (exploratory testing) | Học về sản phẩm, thiết kế và thực hiện thử nghiệm trong cùng quá trình | Thử nhiều cách tìm, chọn và hủy khóa học |
| Đánh giá trải nghiệm (UX/usability evaluation) | Quan sát người dùng thực hiện nhiệm vụ và đánh giá mức dễ hiểu, hiệu quả | Quan sát người học mới đăng ký khóa học |
| Kiểm thử tự động | Công cụ thực hiện các bước và assertion theo chương trình | API test xác minh trạng thái ghi danh |
| Kiểm thử hỗn hợp | Người kiểm thử khám phá, sau đó tự động hóa các kiểm tra lặp lại phù hợp | Tìm ra lỗi tính phí rồi viết regression test |

### 2.1. Thủ công không đồng nghĩa với khám phá

Một người có thể thực hiện test thủ công theo script mà không thay đổi hoặc tìm hiểu thêm. Ngược lại, exploratory testing là hoạt động có chủ đích: người kiểm thử có câu hỏi, dùng kỹ năng để khám phá, quan sát kết quả và điều chỉnh bước tiếp theo.

### 2.2. Khám phá không đồng nghĩa với thao tác ngẫu nhiên

Nhấp mọi nút mà không có mục tiêu thường tạo nhiều hoạt động nhưng ít bằng chứng. Một phiên khám phá tốt có phạm vi, giả thuyết, rủi ro, ghi chép và thời gian xác định. Người kiểm thử có thể linh hoạt thay đổi hướng, nhưng vẫn biết mình đang học điều gì.

### 2.3. Tự động hóa không thay thế đánh giá trải nghiệm

Tự động hóa có thể kiểm tra thông báo có xuất hiện, nội dung có chứa khóa dịch, focus có nằm ở một phần tử và thao tác hoàn thành trong thời gian nhất định. Nhưng việc người dùng có hiểu thông báo, có tìm được hành động tiếp theo hoặc có cảm thấy quy trình hợp lý thường cần đánh giá của con người và người dùng đại diện.

## 3. Tư duy khám phá: học và kiểm thử đồng thời

Trong kiểm thử theo kịch bản, người kiểm thử thường biết trước các bước và expected. Trong exploratory testing, một phần hiểu biết về sản phẩm được hình thành ngay trong khi thử nghiệm.

Quá trình thường lặp lại:

1. Xác định mục tiêu hoặc câu hỏi.
2. Quan sát sản phẩm, yêu cầu và hành vi hiện tại.
3. Hình thành giả thuyết về cách hệ thống hoạt động hoặc nơi có rủi ro.
4. Thiết kế một thử nghiệm nhỏ để kiểm tra giả thuyết.
5. Thực hiện và thu thập bằng chứng.
6. Diễn giải kết quả, ghi điều đã học.
7. Chọn câu hỏi tiếp theo hoặc cập nhật test case.

~~~mermaid
flowchart TD
    A["Mục tiêu / câu hỏi"] --> B["Quan sát sản phẩm và bối cảnh"]
    B --> C["Hình thành giả thuyết"]
    C --> D["Thiết kế thử nghiệm"]
    D --> E["Thực hiện và thu bằng chứng"]
    E --> F["Diễn giải và ghi nhận"]
    F --> G{"Còn điều cần khám phá?"}
    G -->|Có| C
    G -->|Không| H["Tổng kết, test case hoặc defect"]
~~~

### 3.1. Giữ thái độ tò mò nhưng có kỷ luật

Người kiểm thử nên hỏi:

- Điều gì sẽ xảy ra nếu người dùng làm khác với luồng chính?
- Có giả định nào chưa được xác minh?
- Người mới sử dụng có hiểu nhãn hoặc hướng dẫn không?
- Trạng thái nào có thể xuất hiện trong lúc hệ thống xử lý?
- Có dữ liệu hoặc vai trò nào chưa được xem xét?
- Nếu mạng chậm hoặc người dùng rời trang, họ có thể tiếp tục không?

Mỗi câu hỏi nên gắn với rủi ro hoặc mục tiêu. Không cần kiểm tra mọi khả năng tưởng tượng nếu tác động rất thấp và không liên quan phạm vi.

### 3.2. Phân biệt dữ kiện, giả thuyết và kết luận

- **Dữ kiện:** người tham gia dừng ở màn hình chọn lịch trong 40 giây.
- **Giả thuyết:** nhãn “Tiếp tục” không cho biết bước tiếp theo.
- **Thử nghiệm:** yêu cầu người dùng mới hoàn thành tác vụ mà không hướng dẫn.
- **Kết quả:** ba người tham gia đều tìm nút khác trước khi chọn “Tiếp tục”.
- **Kết luận có giới hạn:** nhãn và vị trí nút có thể gây nhầm lẫn trong nhóm tham gia đã quan sát; cần kiểm tra thêm trước khi suy rộng.

Không biến một giả thuyết thành sự thật chỉ vì nó phù hợp với suy nghĩ ban đầu của nhóm.

## 4. Lập charter cho phiên kiểm thử khám phá

Charter là mô tả ngắn về mục tiêu, phạm vi và hướng khám phá. Nó giúp người kiểm thử tự do thử nghiệm trong giới hạn rõ ràng.

### 4.1. Thành phần của charter

- **Mục tiêu:** điều muốn tìm hiểu hoặc rủi ro cần đánh giá.
- **Đối tượng:** tính năng, luồng, vai trò hoặc thành phần.
- **Phạm vi:** khu vực được kiểm tra và phần ngoài phạm vi.
- **Góc nhìn:** người dùng mới, người dùng thường xuyên, quản trị viên hoặc nhóm đặc thù.
- **Hướng khám phá:** nhiệm vụ, biến thể, dữ liệu hoặc điều kiện.
- **Bằng chứng:** điều cần ghi nhận.
- **Timebox:** thời gian dành cho phiên.
- **Điều kiện dừng:** khi đạt mục tiêu, hết thời gian hoặc phát hiện rủi ro cần chuyển xử lý.

### 4.2. Ví dụ charter

~~~text
Charter: Khám phá trải nghiệm đăng ký khóa học lần đầu

Mục tiêu:
  Tìm điểm gây nhầm lẫn hoặc cản trở người học mới hoàn tất đăng ký.

Đối tượng:
  Tìm khóa học, xem chi tiết, chọn lịch và xác nhận đăng ký.

Góc nhìn:
  Người học chưa từng sử dụng nền tảng.

Hướng khám phá:
  Tìm khóa học bằng từ khóa khác nhau.
  So sánh lịch học.
  Thử quay lại và sửa lựa chọn.
  Quan sát trạng thái khi xác nhận chậm.

Bằng chứng:
  Bước người tham gia dừng, thao tác sai, câu hỏi và trạng thái hệ thống.

Timebox:
  45 phút.

Điều kiện dừng:
  Hoàn tất nhiệm vụ, hết thời gian hoặc gặp vấn đề nghiêm trọng.
~~~

### 4.3. Timebox không phải giới hạn cứng cho mọi phát hiện

Timebox giúp tránh kéo dài vô hạn và tạo cơ hội so sánh các phiên. Nếu phát hiện rủi ro nghiêm trọng, người kiểm thử có thể dừng để bảo toàn bằng chứng và báo đúng người phụ trách. Ghi rõ lý do thay đổi kế hoạch.

### 4.4. Charter không phải test script

Charter xác định nơi cần khám phá và điều muốn học, không bắt buộc một chuỗi thao tác cố định. Người kiểm thử có thể thay đổi hướng khi quan sát thấy một tình huống mới có giá trị.

## 5. Kỹ thuật khám phá có định hướng

Một số kỹ thuật giúp người kiểm thử mở rộng góc nhìn mà không phải thử ngẫu nhiên.

### 5.1. Tour theo hành trình người dùng

Đi theo một nhiệm vụ từ đầu tới cuối:

- Tìm thông tin.
- Bắt đầu thao tác.
- Nhập hoặc chọn dữ liệu.
- Xác nhận.
- Theo dõi trạng thái.
- Xử lý khi cần sửa, hủy hoặc tiếp tục.

Trong mỗi bước, quan sát thông tin người dùng cần, phản hồi hệ thống và khả năng quay lại.

### 5.2. Tour theo vai trò

Thử cùng một chức năng với các vai trò khác nhau:

- Người dùng mới.
- Người dùng thường xuyên.
- Người dùng chỉ có quyền đọc.
- Quản trị viên.
- Nhân viên hỗ trợ.
- Người dùng thuộc tenant khác.

Mục tiêu là tìm sự khác biệt về quyền, ngữ cảnh và kỳ vọng. Không sử dụng tài khoản hoặc dữ liệu thật nếu không cần thiết.

### 5.3. Tour theo dữ liệu

Thay đổi dữ liệu để quan sát hành vi:

- Rỗng, thiếu, dài hoặc có Unicode.
- Giá trị nhỏ nhất/lớn nhất.
- Dữ liệu trùng.
- Dữ liệu đã hết hạn.
- Trạng thái hiếm hoặc quan hệ bất thường.

Kỹ thuật này bổ trợ phân hoạch tương đương và phân tích giá trị biên.

### 5.4. Tour theo trạng thái

Quan sát hành vi khi đối tượng ở các trạng thái khác nhau:

- DRAFT, PENDING, CONFIRMED, CANCELLED.
- Đang hoạt động, bị khóa, hết hạn.
- Đã thanh toán, đang đối soát, hoàn tiền.

Đặt câu hỏi: người dùng có thấy đúng hành động được phép không? Hệ thống có chặn chuyển trạng thái không hợp lệ không? Trạng thái trung gian có dễ hiểu không?

### 5.5. Tour theo lỗi và gián đoạn

Thử trong môi trường an toàn:

- Mạng chậm hoặc mất kết nối.
- Reload hoặc quay lại trang.
- Session hết hạn.
- Gửi request lặp.
- Dependency trả lỗi.
- Người dùng đóng tab giữa tác vụ.

Quan sát khả năng tiếp tục, dữ liệu có bị mất và trạng thái có nhất quán không.

### 5.6. Heuristic và checklist gợi ý

Heuristic là gợi ý để đặt câu hỏi, không phải quy tắc kết luận tự động:

- **Visibility:** người dùng có biết hệ thống đang xử lý gì không?
- **Feedback:** sau thao tác, có phản hồi đủ rõ không?
- **Consistency:** cùng hành vi có cùng cách gọi và phản hồi không?
- **Error recovery:** người dùng có hiểu cách sửa và tiếp tục không?
- **Control:** có thể quay lại, hủy hoặc sửa khi phù hợp không?
- **Accessibility:** người dùng với khả năng khác nhau có hoàn thành được nhiệm vụ không?
- **Trust:** trạng thái, phí, quyền và hậu quả có được trình bày minh bạch không?

## 6. Con người học được gì từ quan sát?

Quan sát giúp phát hiện khoảng cách giữa cách nhóm thiết kế nghĩ người dùng sẽ thao tác và cách họ thực sự thao tác.

### 6.1. Quan sát hành vi thay vì chỉ nghe nhận xét

Người tham gia có thể nói “dễ dùng” vì lịch sự nhưng vẫn mất nhiều thời gian, nhấn nhầm hoặc cần trợ giúp. Ngược lại, một người có thể nói “khó” nhưng hoàn thành nhiệm vụ nhanh do đã quen với sản phẩm.

Hãy ghi nhận:

- Người tham gia bắt đầu ở đâu.
- Họ nhìn hoặc tìm kiếm điều gì.
- Họ chọn và bỏ qua hành động nào.
- Họ dừng, quay lại hoặc thử lại ở đâu.
- Họ hỏi gì và hiểu thông tin ra sao.
- Nhiệm vụ có hoàn tất không.
- Có cần người điều phối trợ giúp không.

### 6.2. Không suy đoán suy nghĩ từ một hành động

Người dùng dừng 10 giây không nhất thiết vì giao diện khó hiểu. Có thể họ đang đọc, bị gián đoạn hoặc suy nghĩ. Hãy hỏi trung lập sau nhiệm vụ hoặc kết hợp quan sát với phỏng vấn.

### 6.3. Phân biệt hành vi quan sát và diễn giải

| Quan sát | Diễn giải cần kiểm chứng |
|---|---|
| Người dùng nhấn nút Back hai lần | Có thể họ không biết cách sửa lựa chọn |
| Người dùng bỏ qua phần phí | Có thể thông tin phí khó thấy |
| Người dùng nhập lại email ba lần | Có thể validation hoặc thông báo chưa rõ |
| Người dùng rời trang khi spinner chạy | Có thể họ nghĩ hệ thống bị treo |

Ghi cả hai cột riêng biệt để tránh nhầm nhận định với dữ kiện.

## 7. Đánh giá usability bằng nhiệm vụ thực tế

Usability testing đánh giá người dùng có thể hoàn thành mục tiêu trong điều kiện sử dụng cụ thể hay không. Không chỉ hỏi họ có thích giao diện.

### 7.1. Viết nhiệm vụ trung lập

Nhiệm vụ nên mô tả mục tiêu, không hướng dẫn chính xác nút cần nhấn.

Ví dụ chưa tốt:

> Hãy nhấn nút “Đăng ký ngay” ở góc dưới bên phải rồi chọn lịch thứ Hai.

Ví dụ tốt hơn:

> Bạn muốn tham gia khóa học nhập môn và cần chọn lịch phù hợp với buổi tối. Hãy đăng ký một lịch mà bạn có thể tham dự.

Nhiệm vụ thứ hai cho phép quan sát cách người dùng tìm và quyết định.

### 7.2. Chỉ số định lượng có thể thu thập

| Chỉ số | Ý nghĩa | Cần lưu ý |
|---|---|---|
| Task success | Tỷ lệ hoàn thành nhiệm vụ | Định nghĩa rõ hoàn thành độc lập hay có trợ giúp |
| Time on task | Thời gian hoàn thành | Bối cảnh, độ quen thuộc và gián đoạn ảnh hưởng |
| Error rate | Lỗi hoặc thao tác sai | Cần định nghĩa đơn vị đếm |
| Assistance rate | Mức cần người điều phối trợ giúp | Ghi loại và thời điểm trợ giúp |
| Abandonment | Tỷ lệ bỏ dở | Tìm hiểu nguyên nhân, không chỉ đếm |
| Satisfaction | Mức hài lòng tự báo cáo | Không thay thế quan sát hiệu quả |

Một con số đơn lẻ không giải thích nguyên nhân. Kết hợp số liệu với quan sát và phản hồi.

### 7.3. Mẫu ghi nhận nhiệm vụ

~~~text
Participant: P-03
Task: Đăng ký khóa học buổi tối
Result: Hoàn thành có trợ giúp
Time: 3 phút 20 giây
Observed:
  - Mở bộ lọc lịch học hai lần.
  - Không nhận ra nhãn "Lịch linh hoạt".
  - Hỏi liệu chọn lịch có thể đổi sau này không.
Assistance:
  - Người điều phối giải thích chính sách đổi lịch.
Interpretation:
  - Nhãn và thông tin về khả năng đổi lịch có thể chưa rõ.
Follow-up:
  - Kiểm tra nội dung trợ giúp và cách trình bày lịch.
~~~

Mã participant là định danh nghiên cứu giả, không dùng tên hoặc thông tin cá nhân không cần thiết.

### 7.4. Cỡ mẫu và tính đại diện

Một vài phiên usability có thể phát hiện vấn đề rõ ràng, nhưng không đủ để khẳng định tỷ lệ phổ biến cho toàn bộ người dùng. Chọn người tham gia theo nhóm mục tiêu, kinh nghiệm, thiết bị và nhu cầu tiếp cận. Ghi rõ số lượng, cách tuyển và giới hạn của mẫu.

## 8. Phỏng vấn và phản hồi người dùng

Phỏng vấn giúp hiểu bối cảnh và lý do đằng sau hành vi. Cách đặt câu hỏi ảnh hưởng lớn đến chất lượng thông tin.

### 8.1. Dùng câu hỏi mở và trung lập

Thay vì hỏi:

- “Bạn thấy nút này khó tìm đúng không?”
- “Bạn có thích cách thiết kế mới không?”
- “Bạn có muốn thêm tính năng X không?”

Hãy hỏi:

- “Bạn đã tìm hành động tiếp theo như thế nào?”
- “Bạn nghĩ điều gì sẽ xảy ra sau khi chọn mục này?”
- “Lần gần nhất bạn gặp tình huống tương tự là khi nào?”
- “Bạn thường giải quyết công việc này bằng cách nào?”

### 8.2. Tránh dẫn dắt người tham gia

Không giải thích trước ý nghĩa của một nhãn nếu mục tiêu là đánh giá người dùng tự hiểu nó ra sao. Không khen hoặc chê một thao tác trong lúc thử nghiệm. Dùng lời nhắc trung lập như “Bạn đang nghĩ gì?” khi cần, nhưng không liên tục ngắt quãng nhiệm vụ.

### 8.3. Tách nhu cầu khỏi giải pháp đề xuất

Người dùng nói “Cần nút gửi lại email” có thể đang muốn nhận lại liên kết xác minh bị thất lạc. Hãy tìm nhu cầu gốc trước khi kết luận cần thêm một nút cụ thể.

### 8.4. Ghi nhận ý kiến trái chiều

Một người muốn ít bước hơn; người khác muốn nhiều xác nhận hơn để tránh nhầm lẫn. Đây có thể là nhu cầu của hai nhóm khác nhau. Không lấy ý kiến phổ biến nhất làm quy tắc duy nhất nếu nhóm nhỏ có nhu cầu tiếp cận hoặc rủi ro đặc biệt.

## 9. Thiên kiến của người kiểm thử và người quan sát

Con người có thể vô tình tìm bằng chứng ủng hộ suy nghĩ ban đầu hoặc diễn giải hành vi theo kinh nghiệm của chính mình.

| Thiên kiến | Biểu hiện | Cách giảm ảnh hưởng |
|---|---|---|
| Confirmation bias | Chỉ tìm tình huống xác nhận giả thuyết | Chủ động tìm bằng chứng trái chiều |
| Anchoring | Bám vào nhận định đầu tiên | Ghi nhiều giả thuyết trước khi kết luận |
| Availability bias | Đánh giá quá cao lỗi vừa gặp gần đây | Dùng dữ liệu và mức tác động để ưu tiên |
| Observer effect | Người tham gia thay đổi hành vi vì đang bị quan sát | Giải thích mục tiêu, tạo không khí thoải mái, tránh can thiệp |
| Leading question | Câu hỏi gợi sẵn câu trả lời | Dùng câu hỏi mở, trung lập |
| Expert blind spot | Người quen sản phẩm cho rằng thao tác hiển nhiên | Quan sát người mới và nhóm mục tiêu thực |
| Sampling bias | Chỉ chọn người dễ tiếp cận | Tuyển người theo các phân khúc liên quan |
| Recency bias | Chỉ nhớ sự kiện gần nhất | Ghi chép ngay trong phiên và tổng hợp theo mẫu |

### 9.1. Chủ động tìm bằng chứng phản bác

Nếu giả thuyết là “người dùng không tìm thấy nút xác nhận”, hãy thử:

- Người dùng có thấy nút nhưng không hiểu hậu quả?
- Nút có bị vô hiệu hóa do điều kiện chưa đạt?
- Thông tin trước đó khiến họ không muốn tiếp tục?
- Có vấn đề mạng khiến thao tác không phản hồi?

Một kết luận tốt xem xét những cách giải thích thay thế.

### 9.2. Phân biệt mức độ tin cậy

Ghi nhận:

- Điều đã quan sát trực tiếp.
- Điều người tham gia tự báo cáo.
- Điều suy ra từ dữ liệu hệ thống.
- Điều mới là giả thuyết.
- Điều đã được xác nhận qua nhiều nguồn.

Không dùng một lời nhận xét cá nhân để khẳng định toàn bộ nhóm người dùng đều gặp cùng vấn đề.

## 10. Khả năng tiếp cận và sự đa dạng của người dùng

Trải nghiệm không giống nhau giữa mọi người. Một luồng có thể dễ với người dùng chuột và màn hình lớn nhưng khó với người chỉ dùng bàn phím, trình đọc màn hình hoặc thiết bị di động.

### 10.1. Các góc nhìn cần xem xét

- Người mới và người dùng thường xuyên.
- Người dùng trên điện thoại, máy tính bảng và desktop.
- Người dùng chỉ thao tác bằng bàn phím.
- Người dùng dùng screen reader hoặc phóng to màn hình.
- Người dùng có kết nối mạng chậm.
- Người dùng có mức hiểu biết kỹ thuật khác nhau.
- Người dùng ở locale, ngôn ngữ hoặc múi giờ khác nhau.

### 10.2. Không giả lập khuyết tật một cách hời hợt

Một bài thử bịt mắt hoặc chỉ dùng một tay trong vài phút không thể thay thế nghiên cứu với người có nhu cầu tiếp cận thực tế. Có thể dùng công cụ kiểm tra tự động và heuristic để tìm vấn đề ban đầu, nhưng cần tham vấn người dùng có trải nghiệm liên quan khi đánh giá tác động.

### 10.3. Quan sát mà không áp đặt

Không mặc định người dùng phải thích một kiểu tương tác. Hãy hỏi họ cần hoàn thành nhiệm vụ gì, những rào cản nào xuất hiện và giải pháp nào giúp họ kiểm soát tốt hơn.

## 11. Ghi chép bằng chứng trong phiên khám phá

Khám phá chỉ có giá trị khi những gì đã học được ghi lại đủ rõ để nhóm sử dụng.

### 11.1. Nhật ký phiên

Ghi:

- Ngày, build, môi trường và thiết bị.
- Charter và timebox.
- Người thực hiện hoặc mã người tham gia phù hợp.
- Các khu vực đã khám phá.
- Điều kiện và dữ liệu quan trọng.
- Hành động đã thử.
- Kết quả quan sát.
- Câu hỏi và giả thuyết mới.
- Defect, rủi ro hoặc test idea phát sinh.
- Những gì chưa kiểm tra.

### 11.2. Phân biệt note, finding và defect

- **Note:** ghi nhận điều xảy ra trong phiên.
- **Finding:** nhận định có ý nghĩa được rút ra từ một hoặc nhiều bằng chứng.
- **Test idea:** câu hỏi hoặc kịch bản cần kiểm tra tiếp.
- **Defect:** hành vi thực tế không đáp ứng căn cứ đã xác nhận.
- **Usability issue:** rào cản hoặc khó khăn trong trải nghiệm cần đánh giá, có thể chưa phải defect kỹ thuật.

Không biến mọi điều người dùng không thích thành defect nếu chưa có yêu cầu hoặc tiêu chí. Nhưng cũng không bỏ qua vấn đề chỉ vì chưa có test case từ trước; có thể ghi finding để nhóm quyết định.

### 11.3. Bằng chứng cần đủ để tái hiện

Một finding có thể cần:

- Bước và điều kiện tái hiện.
- Vai trò và trạng thái dữ liệu.
- Thời điểm, locale và thiết bị.
- Screenshot hoặc video đã được phép thu thập.
- Request/response hoặc correlation ID đã mask.
- Expected nếu có căn cứ.
- Actual.
- Tần suất và mức độ ảnh hưởng quan sát được.

### 11.4. Không ghi quá mức cần thiết

Ghi đủ bằng chứng nhưng tránh thu thập mật khẩu, thông tin thanh toán, nội dung riêng tư hoặc dữ liệu định danh không cần thiết. Dùng tài khoản thử và dữ liệu tổng hợp khi có thể.

## 12. Từ khám phá đến test case và tự động hóa

Một phiên khám phá thường tạo ra nhiều hiểu biết mới. Không phải mọi phát hiện đều cần tự động hóa ngay.

### 12.1. Phân loại kết quả sau phiên

| Kết quả | Hành động tiếp theo |
|---|---|
| Defect có thể tái hiện | Tạo defect report với bằng chứng |
| Quy tắc chưa rõ | Tạo câu hỏi làm rõ cho chủ sở hữu |
| Kịch bản quan trọng, lặp lại | Viết test case rõ expected |
| Kiểm tra ổn định, lặp thường xuyên | Đánh giá tự động hóa |
| Vấn đề trải nghiệm cần hiểu thêm | Tổ chức nghiên cứu hoặc usability session |
| Rủi ro chưa thể kiểm tra | Ghi khoảng trống và điều kiện cần thiết |

### 12.2. Tiêu chí phù hợp để tự động hóa

Nên cân nhắc tự động hóa khi:

- Quy tắc và expected đã rõ.
- Dữ liệu và môi trường có thể tái lập.
- Hành vi cần chạy lại thường xuyên.
- Kết quả có thể quan sát bằng assertion đáng tin cậy.
- Chi phí bảo trì thấp hơn lợi ích lặp lại.

Ví dụ, sau khi khám phá xác định quy tắc “đơn không được chuyển PAID khi gateway trả DECLINED”, nhóm có thể viết API/integration test để chạy mỗi lần thay đổi.

### 12.3. Giữ con người trong vòng đánh giá

Một số hoạt động vẫn cần đánh giá của con người:

- Mức dễ hiểu của nội dung.
- Tính hợp lý của hành trình.
- Cảm giác tin cậy và minh bạch.
- Khả năng tìm kiếm và định hướng.
- Mức phù hợp với nhu cầu của các nhóm người dùng.

Có thể tự động hóa các tín hiệu hỗ trợ như thời gian, focus, lỗi accessibility hoặc trạng thái UI, nhưng không nên xem các tín hiệu đó là toàn bộ trải nghiệm.

### 12.4. Không tự động hóa một quy tắc còn mơ hồ

Nếu nhóm chưa thống nhất “thông báo đủ rõ” nghĩa là gì, một assertion kiểm tra chuỗi cố định có thể khóa một cách diễn đạt chưa được đánh giá. Hãy làm rõ tiêu chí, tham vấn người dùng hoặc người có chuyên môn rồi mới chọn phần có thể kiểm tra tự động.

## 13. Cộng tác trong phiên khám phá

Khám phá có thể được thực hiện cá nhân hoặc theo nhóm. Nhiều góc nhìn giúp phát hiện giả định mà một người dễ bỏ qua.

### 13.1. Pair testing

Hai người cùng khám phá:

- Một người điều khiển sản phẩm.
- Một người quan sát, ghi chú và đặt câu hỏi.

Có thể đổi vai để cả hai cùng hiểu sản phẩm. Pair testing hữu ích khi quy trình phức tạp, rủi ro cao hoặc cần trao đổi liên tục.

### 13.2. Mob testing

Một nhóm cùng tập trung vào một mục tiêu khám phá. Người điều phối giữ phạm vi và thời gian; các thành viên luân phiên đề xuất giả thuyết hoặc điều khiển. Cần tránh để một người có tiếng nói lớn chi phối mọi kết luận.

### 13.3. Ba góc nhìn: nghiệp vụ, phát triển và kiểm thử

Product Owner/Business Analyst giải thích mục tiêu và quy tắc; developer làm rõ thiết kế và giới hạn kỹ thuật; tester đặt câu hỏi, tìm ngoại lệ và xác định bằng chứng. Designer hoặc người hỗ trợ khách hàng có thể bổ sung góc nhìn trải nghiệm.

### 13.4. Debrief sau phiên

Kết thúc phiên, nhóm nên:

1. Tóm tắt mục tiêu đã đạt và phần chưa khám phá.
2. Chia sẻ các finding có bằng chứng.
3. Phân biệt defect, câu hỏi mở và usability issue.
4. Chọn rủi ro cần xử lý trước.
5. Xác định test case hoặc hoạt động nghiên cứu tiếp theo.
6. Ghi người phụ trách và thời hạn cho hành động.

## 14. Chọn mức độ ưu tiên cho phát hiện

Không phải mọi vấn đề đều có cùng mức tác động. Có thể ưu tiên theo:

- Mức cản trở hoàn thành nhiệm vụ cốt lõi.
- Số nhóm người dùng bị ảnh hưởng.
- Tần suất xuất hiện.
- Mức nghiêm trọng của hậu quả.
- Khả năng người dùng tự phục hồi.
- Rủi ro tài chính, bảo mật, riêng tư hoặc tuân thủ.
- Khả năng xảy ra trong điều kiện thực tế.

Ví dụ:

| Finding | Tác động | Hướng ưu tiên |
|---|---|---|
| Người dùng không thể hoàn tất đăng ký | Chặn nhiệm vụ cốt lõi | Cao |
| Thông báo phí xuất hiện sau khi xác nhận | Có thể gây mất niềm tin hoặc tranh chấp | Cao |
| Nhãn phụ khó hiểu nhưng có cách khác để tiếp tục | Gây chậm và nhầm lẫn | Trung bình |
| Khoảng cách giữa hai biểu tượng hơi lệch | Ảnh hưởng thẩm mỹ nhỏ | Thấp hơn |

Đây là ví dụ minh họa. Vấn đề accessibility, an toàn hoặc quyền riêng tư có thể có mức ưu tiên cao dù chỉ ảnh hưởng một nhóm nhỏ.

## 15. Bảo vệ người tham gia và dữ liệu nghiên cứu

Khi quan sát hoặc phỏng vấn người dùng, nhóm có trách nhiệm tôn trọng quyền và sự thoải mái của họ.

### 15.1. Sự đồng ý và mục đích

- Giải thích mục đích buổi thử.
- Nói rõ hoạt động nào được ghi âm hoặc ghi hình.
- Xin sự đồng ý phù hợp trước khi ghi.
- Cho phép người tham gia dừng hoặc bỏ qua câu hỏi.
- Không gây áp lực để họ tiếp tục.

### 15.2. Tối thiểu hóa dữ liệu

- Chỉ thu thập dữ liệu cần cho mục tiêu.
- Dùng participant ID thay cho tên khi có thể.
- Mask thông tin trên screenshot và log.
- Giới hạn người được truy cập bản ghi.
- Xác định thời hạn lưu trữ và cách xóa.
- Không đưa dữ liệu nghiên cứu vào báo cáo công khai khi chưa được phép.

### 15.3. Tôn trọng người tham gia

Đánh giá sản phẩm, không đánh giá năng lực cá nhân. Nếu người tham gia không hoàn thành nhiệm vụ, đó là bằng chứng về tương tác giữa người dùng, bối cảnh và thiết kế. Không chế giễu, đổ lỗi hoặc hướng dẫn quá sớm để làm đẹp kết quả.

## 16. Những sai lầm thường gặp trong kiểm thử do con người dẫn dắt

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Thao tác ngẫu nhiên không có charter | Nhiều hoạt động nhưng ít kết luận | Đặt mục tiêu, phạm vi và timebox |
| Chỉ làm theo script | Bỏ qua hành vi ngoài dự kiến | Dành phiên khám phá có định hướng |
| Chỉ hỏi người dùng có thích không | Thu ý kiến chung, thiếu bằng chứng hành vi | Dùng nhiệm vụ thực tế và quan sát |
| Câu hỏi dẫn dắt | Người tham gia xác nhận giả định của nhóm | Hỏi trung lập và mở |
| Người kiểm thử giải thích trước | Che mất vấn đề người dùng tự gặp | Quan sát trước, hỏi sau |
| Chỉ thử bằng tài khoản của chuyên gia | Bỏ sót khó khăn của người mới | Chọn nhóm người dùng đại diện |
| Suy rộng từ một người | Kết luận thiếu cơ sở | Ghi giới hạn mẫu và tìm thêm bằng chứng |
| Ghi nhận diễn giải như dữ kiện | Khó kiểm chứng finding | Tách quan sát, giả thuyết và kết luận |
| Không ghi build hoặc dữ liệu | Không tái hiện được vấn đề | Ghi môi trường và điều kiện |
| Tự động hóa mọi thứ vừa khám phá | Test mong manh, chi phí bảo trì cao | Chỉ tự động hóa quy tắc ổn định, rõ expected |
| Không debrief | Kiến thức không chuyển thành hành động | Tổng kết và phân công follow-up |
| Ghi hình không có đồng ý | Xâm phạm quyền riêng tư | Xin phép và tối thiểu hóa dữ liệu |

## 17. Mẫu tổ chức một phiên khám phá

### 17.1. Trước phiên

- Đọc mục tiêu và yêu cầu hiện có.
- Chọn rủi ro hoặc câu hỏi chưa được trả lời.
- Chuẩn bị môi trường, tài khoản và dữ liệu thử.
- Viết charter và timebox.
- Xác định bằng chứng có thể thu thập.
- Kiểm tra quyền ghi hình/ghi âm nếu có.

### 17.2. Trong phiên

- Ghi build, thiết bị, locale và điều kiện môi trường.
- Thực hiện nhiệm vụ theo charter.
- Quan sát và ghi hành vi.
- Thử giả thuyết bằng thay đổi nhỏ có kiểm soát.
- Ghi defect, finding và câu hỏi mở.
- Giữ bằng chứng có thể tái hiện.
- Điều chỉnh hướng khi có thông tin mới.

### 17.3. Sau phiên

- Tổng hợp điều đã học.
- Kiểm tra lại finding quan trọng.
- Tạo defect report khi có căn cứ.
- Chuyển quy tắc ổn định thành test case.
- Đánh giá phần có thể tự động hóa.
- Ghi rủi ro và phần chưa kiểm tra.
- Chia sẻ kết quả với đúng chủ sở hữu.

### 17.4. Mẫu debrief

~~~text
Session: EXP-COURSE-REG-01
Build: test-build-2026.12
Charter: Đăng ký khóa học lần đầu
Timebox: 45 phút

Đã khám phá:
  - Tìm khóa học và chọn lịch.
  - Sửa lựa chọn trước xác nhận.
  - Theo dõi trạng thái khi phản hồi chậm.

Finding:
  - Người tham gia không nhận ra trạng thái đang chờ.
  - Một trường hợp nhấn xác nhận hai lần tạo hai request.

Defect candidate:
  - Kiểm tra idempotency của yêu cầu đăng ký.

Question:
  - Người học có được đổi lịch sau xác nhận không?

Follow-up:
  - Xác minh quy tắc đổi lịch với Product Owner.
  - Tạo regression test cho request lặp nếu defect được xác nhận.

Giới hạn:
  - Chỉ quan sát nhóm người học mới trên desktop.
~~~

## 18. Bài tập vận dụng

### Bài tập 1 — Viết charter khám phá

**Tình huống:** Một ứng dụng ngân hàng vừa thay đổi luồng chuyển tiền. Hãy viết charter 30 phút để khám phá khả năng người dùng hiểu phí, người nhận và trạng thái giao dịch.

**Gợi ý đáp án:**

- Mục tiêu: tìm điểm gây nhầm lẫn hoặc nguy cơ xác nhận sai giao dịch.
- Phạm vi: nhập người nhận, số tiền, xem phí, xác nhận và theo dõi trạng thái.
- Góc nhìn: người dùng mới và người thường xuyên.
- Hướng: người nhận mới/cũ, số tiền khác nhau, mạng chậm sau xác nhận, quay lại lịch sử.
- Bằng chứng: hiểu đúng người nhận, phí, trạng thái; thao tác sai; khả năng tra cứu.
- Timebox: 30 phút.
- Không dùng giao dịch thật; sử dụng sandbox và tài khoản thử.

### Bài tập 2 — Tách quan sát và diễn giải

**Tình huống:** Người tham gia nhìn màn hình thanh toán 15 giây, cuộn lên xuống rồi hỏi “Tôi sẽ bị trừ tiền ngay à?”.

Hãy ghi một quan sát, một giả thuyết và một câu hỏi tiếp theo.

**Gợi ý đáp án:**

- Quan sát: người tham gia dừng 15 giây, cuộn hai lần và hỏi về thời điểm trừ tiền.
- Giả thuyết: thông tin về thời điểm thanh toán chưa rõ.
- Câu hỏi trung lập: “Bạn hiểu điều gì sẽ xảy ra sau khi xác nhận?”.
- Không kết luận ngay rằng người dùng không đọc hoặc giao diện chắc chắn gây nhầm lẫn.

### Bài tập 3 — Chọn phần cần tự động hóa

**Tình huống:** Trong phiên khám phá, nhóm phát hiện:

1. Công thức tính phí sai với địa chỉ vùng xa.
2. Nhãn nút “Tiếp tục” khiến người dùng mới phân vân.
3. Request đăng ký lặp tạo hai bản ghi.

Hãy phân loại follow-up.

**Gợi ý đáp án:**

- Công thức phí: làm rõ quy tắc, tạo test case và tự động hóa unit/API regression.
- Nhãn nút: đánh giá lại nội dung với người dùng, có thể kiểm tra localization key và hiển thị tự động nhưng usability vẫn cần con người.
- Request lặp: xác nhận defect, viết test integration/API cho idempotency và có thể bổ sung E2E smoke.

### Bài tập 4 — Giảm thiên kiến

**Tình huống:** Tester tin rằng người dùng không thích quy trình nhiều bước. Trong phiên thử, tester liên tục hỏi “Bạn có thấy quy trình dài quá không?”.

Hãy nêu thiên kiến và cách sửa.

**Gợi ý đáp án:**

Đây là confirmation bias và leading question. Hãy giao nhiệm vụ trung lập, quan sát nơi người dùng dừng hoặc bỏ dở, hỏi “Bạn nghĩ gì ở bước này?” và tìm cả bằng chứng cho thấy quy trình nhiều bước có thể giúp họ hiểu hoặc kiểm soát tốt hơn.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Exploratory testing khác thao tác ngẫu nhiên như thế nào?  
**Đáp án:** Có mục tiêu, giả thuyết, phạm vi, timebox, quan sát và ghi nhận; người kiểm thử học và điều chỉnh hướng có chủ đích.

**Câu 2.** Vì sao người dùng hoàn thành nhiệm vụ không đồng nghĩa trải nghiệm đã tốt?  
**Đáp án:** Họ có thể cần trợ giúp, mất nhiều thời gian, thao tác sai hoặc không hiểu trạng thái; cần xem nhiều bằng chứng.

**Câu 3.** Charter có phải test script không?  
**Đáp án:** Không. Charter định hướng điều cần khám phá, còn người kiểm thử được điều chỉnh bước theo điều học được.

**Câu 4.** Vì sao cần tách quan sát khỏi diễn giải?  
**Đáp án:** Để tránh coi giả thuyết là dữ kiện và giúp người khác đánh giá lại kết luận.

**Câu 5.** Khi nào nên tự động hóa phát hiện từ phiên khám phá?  
**Đáp án:** Khi quy tắc và expected đã rõ, dữ liệu/môi trường tái lập được và việc chạy lặp có giá trị.

**Câu 6.** Một vài người tham gia có đủ để khẳng định toàn bộ người dùng gặp vấn đề không?  
**Đáp án:** Không. Cần ghi giới hạn mẫu và bổ sung bằng chứng phù hợp trước khi suy rộng.

**Câu 7.** Vì sao cần xin đồng ý trước khi ghi hình phiên usability?  
**Đáp án:** Để tôn trọng quyền riêng tư, minh bạch mục đích và cho người tham gia quyền lựa chọn.

## Ghi nhớ

Con người mang đến khả năng khám phá, học hỏi, diễn giải bối cảnh và đánh giá trải nghiệm mà một bộ script cố định khó bao quát. Exploratory testing có định hướng giúp tester hình thành giả thuyết, thử nghiệm, quan sát và điều chỉnh trong một charter rõ ràng. Usability evaluation cần nhiệm vụ thực tế, người tham gia phù hợp và ghi nhận hành vi thay vì chỉ hỏi họ có thích sản phẩm hay không.

Hãy tách dữ kiện khỏi diễn giải, chủ động tìm bằng chứng trái chiều, ghi giới hạn của mẫu và bảo vệ quyền riêng tư. Sau mỗi phiên, chuyển điều đã học thành defect report, câu hỏi làm rõ, test case hoặc cơ hội tự động hóa. Tự động hóa phù hợp với quy tắc ổn định và lặp lại; con người tiếp tục giữ vai trò đánh giá mức dễ hiểu, phù hợp, tin cậy và hữu ích trong bối cảnh sử dụng thật.
