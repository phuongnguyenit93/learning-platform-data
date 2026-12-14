# Kiểm thử khả dụng và khả năng tiếp cận của người dùng

> **Chương:** Các loại kiểm thử  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần kiểm thử khả dụng và khả năng tiếp cận?

Một nền tảng đặt vé xem phim có thể chạy đúng về mặt nghiệp vụ: tìm suất chiếu, chọn ghế, giữ chỗ, thanh toán và phát hành vé. Nhưng khách hàng vẫn có thể gặp khó khăn:

- Nút chọn ghế chỉ đổi màu nhưng không có trạng thái được thông báo cho người dùng trình đọc màn hình.
- Người chỉ dùng bàn phím không thể chuyển tới nút thanh toán vì thứ tự focus bị sai.
- Chữ xám nhạt trên nền sáng khó đọc với người có thị lực kém hoặc khi sử dụng điện thoại ngoài trời.
- Thông báo lỗi biến mất quá nhanh, người dùng không kịp đọc hoặc không biết cách sửa.
- Một người dùng mới không hiểu ghế đang được giữ hay đã mua thành công.
- Trên màn hình phóng to, nút xác nhận bị che khuất hoặc phải cuộn ngang liên tục.

Đây là những vấn đề khác nhau nhưng có thể giao nhau. **Kiểm thử khả dụng (usability testing)** xem người dùng có thể hoàn thành nhiệm vụ một cách hiệu quả, dễ hiểu và với mức nỗ lực phù hợp hay không. **Kiểm thử khả năng tiếp cận (accessibility testing)** đánh giá liệu người dùng với các khả năng, cách tương tác và công nghệ hỗ trợ khác nhau có thể tiếp cận, hiểu và sử dụng nội dung/chức năng hay không.

Một sản phẩm có thể dễ dùng với phần lớn người tham gia thử nghiệm nhưng vẫn tạo rào cản cho người dùng bàn phím hoặc trình đọc màn hình. Ngược lại, một giao diện có cấu trúc đáp ứng nhiều tiêu chí kỹ thuật về accessibility vẫn có thể khó hiểu, quy trình dài hoặc thông báo không rõ ràng.

Vì vậy, hai loại kiểm thử cần được tổ chức có chủ đích và bổ trợ cho nhau.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt usability testing và accessibility testing, hiểu vùng giao nhau và giới hạn của từng loại.
- Giải thích các nguyên tắc POUR: Perceivable, Operable, Understandable và Robust.
- Thiết kế nhiệm vụ, người tham gia, dữ liệu và môi trường thử nghiệm phù hợp.
- Kiểm tra thao tác bàn phím, focus, trình đọc màn hình, độ tương phản, phóng to, reflow, biểu mẫu và nội dung đa phương tiện.
- Kết hợp công cụ tự động, kiểm tra thủ công và đánh giá với người dùng có nhu cầu tiếp cận khác nhau.
- Đo lường khả năng hoàn thành nhiệm vụ, lỗi thao tác, mức trợ giúp và rào cản tiếp cận.
- Ghi nhận defect/finding có thể tái hiện, ưu tiên theo tác động và đánh giá lại sau sửa.

## 2. Phân biệt usability và accessibility

Hai khái niệm có liên quan nhưng trả lời các câu hỏi khác nhau.

| Khía cạnh | Usability — khả dụng | Accessibility — khả năng tiếp cận |
|---|---|---|
| Câu hỏi chính | Người dùng có hoàn thành mục tiêu dễ dàng, hiệu quả và ít nhầm lẫn không? | Người dùng với khả năng và phương thức tương tác khác nhau có thể tiếp cận và sử dụng chức năng không? |
| Trọng tâm | Hiệu quả, hiệu suất, mức hài lòng, khả năng học và khả năng ghi nhớ thao tác. | Loại bỏ rào cản về cảm nhận, thao tác, hiểu nội dung và tương thích công nghệ hỗ trợ. |
| Người tham gia | Người dùng mục tiêu với mức kinh nghiệm và bối cảnh phù hợp. | Bao gồm người khuyết tật và người dùng công nghệ hỗ trợ; cần xem xét nhiều dạng nhu cầu tiếp cận. |
| Bằng chứng | Tỷ lệ hoàn thành nhiệm vụ, thời gian, lỗi, mức trợ giúp, quan sát và phản hồi. | Kiểm tra tiêu chí kỹ thuật, thao tác bàn phím, screen reader, phóng to, tương phản và trải nghiệm thực tế. |
| Ví dụ vấn đề | Người dùng không biết bước tiếp theo để mua vé. | Nút mua vé không có accessible name hoặc không thể kích hoạt bằng bàn phím. |

### 2.1. Vùng giao nhau

Một lỗi có thể ảnh hưởng cả hai:

- Nhãn nút “Tiếp tục” không mô tả rõ hành động: người dùng mới khó hiểu; người dùng trình đọc màn hình cũng thiếu ngữ cảnh.
- Thông báo lỗi chỉ dùng màu đỏ: người dùng khó phân biệt màu có thể bỏ sót; công nghệ hỗ trợ có thể không nhận biết trạng thái.
- Focus bị chuyển lên đầu trang sau khi đóng hộp thoại: người dùng bàn phím mất vị trí, đồng thời quy trình trở nên khó sử dụng.
- Form có nhiều trường nhưng không chỉ ra trường nào bắt buộc: người dùng dễ mắc lỗi và người dùng công nghệ hỗ trợ khó hoàn tất.

### 2.2. Accessibility không chỉ dành cho một nhóm nhỏ

Khả năng tiếp cận hỗ trợ người:
- Có khuyết tật thị giác, thính giác, vận động, nhận thức hoặc thần kinh.
- Dùng trình đọc màn hình, phóng đại, điều khiển bằng giọng nói, switch hoặc bàn phím thay chuột.
- Tạm thời bị hạn chế do chấn thương, mỏi mắt, môi trường ồn hoặc ánh sáng kém.
- Dùng thiết bị cũ, màn hình nhỏ, mạng chậm hoặc ngôn ngữ không phải ngôn ngữ mẹ đẻ.

Không nên suy đoán nhu cầu của một người từ chẩn đoán hoặc nhãn cá nhân. Hãy tập trung vào nhiệm vụ, rào cản, phương thức tương tác và điều kiện sử dụng.

## 3. Nguyên tắc POUR và cách áp dụng

Một khung nền tảng phổ biến trong accessibility là bốn nguyên tắc POUR:

1. **Perceivable — Có thể cảm nhận:** thông tin và thành phần giao diện phải được trình bày theo cách người dùng có thể nhận biết.
2. **Operable — Có thể thao tác:** thành phần và điều hướng phải sử dụng được bằng các phương thức tương tác phù hợp.
3. **Understandable — Có thể hiểu:** thông tin và cách vận hành phải dễ hiểu, có thể dự đoán.
4. **Robust — Tương thích bền vững:** nội dung phải hoạt động với các trình duyệt và công nghệ hỗ trợ hiện tại, cũng như tương lai trong phạm vi tiêu chuẩn.

| Nguyên tắc | Câu hỏi kiểm thử | Ví dụ ở hệ thống đặt vé |
|---|---|---|
| Perceivable | Người dùng có nhận biết trạng thái, nhãn, lỗi và nội dung không? | Trạng thái ghế được thể hiện bằng chữ/semantics, không chỉ bằng màu. |
| Operable | Có thể điều khiển bằng bàn phím hoặc phương thức hỗ trợ không? | Có thể chọn ghế, mở hộp thoại và thanh toán mà không cần chuột. |
| Understandable | Nội dung, nhãn và phản hồi có rõ ràng, nhất quán không? | “Đang giữ chỗ, chưa thanh toán” phân biệt rõ với “Đã mua vé”. |
| Robust | Cấu trúc có được công nghệ hỗ trợ nhận diện đúng không? | Nút, trường nhập và trạng thái có tên/role/value phù hợp trong accessibility tree. |

POUR không phải checklist thay thế tiêu chuẩn chi tiết. Nó giúp phân loại vấn đề và đặt câu hỏi đúng trước khi chọn tiêu chí, test case và bằng chứng.

## 4. Tiêu chuẩn và mức độ phù hợp

**Web Content Accessibility Guidelines (WCAG)** là bộ hướng dẫn kỹ thuật phổ biến để đánh giá khả năng tiếp cận nội dung web. WCAG 2.2 tổ chức tiêu chí theo bốn nguyên tắc POUR và có các mức phù hợp A, AA và AAA.

- **Level A:** các tiêu chí nền tảng; thiếu chúng có thể tạo rào cản nghiêm trọng.
- **Level AA:** mức thường được nhiều tổ chức chọn làm mục tiêu tuân thủ cho website/dịch vụ; yêu cầu cụ thể còn phụ thuộc luật, hợp đồng và chính sách áp dụng.
- **Level AAA:** mức cao hơn, không phải lúc nào cũng khả thi hoặc cần áp dụng đồng nhất cho toàn bộ nội dung.

Không được mặc định một mức WCAG là yêu cầu pháp lý cho mọi quốc gia, ngành hoặc sản phẩm. Nhóm phải xác định tiêu chuẩn, phiên bản, mức phù hợp và nghĩa vụ cụ thể từ bên sở hữu sản phẩm/pháp chế/tuân thủ.

### 4.1. Một số tiêu chí WCAG thường gặp

| Chủ đề | Ví dụ tiêu chí | Ý nghĩa thực hành |
|---|---|---|
| Văn bản thay thế | 1.1.1 Non-text Content | Hình ảnh có ý nghĩa cần alternative text phù hợp; hình trang trí có thể dùng alt rỗng để được bỏ qua. |
| Captions | 1.2.2 Captions (Prerecorded) | Video ghi sẵn có lời thoại cần phụ đề đồng bộ theo tiêu chí áp dụng. |
| Cấu trúc | 1.3.1 Info and Relationships | Quan hệ, tiêu đề, nhãn và cấu trúc phải có thể xác định bằng chương trình. |
| Màu sắc | 1.4.1 Use of Color | Không dùng màu sắc làm phương tiện duy nhất truyền đạt thông tin. |
| Tương phản chữ | 1.4.3 Contrast (Minimum) | Tương phản tối thiểu thường là 4.5:1 cho văn bản thường và 3:1 cho văn bản lớn theo định nghĩa tiêu chí. |
| Phóng to/reflow | 1.4.4 Resize Text; 1.4.10 Reflow | Người dùng có thể phóng to và đọc nội dung mà không mất thông tin/chức năng trong điều kiện tiêu chí quy định. |
| Bàn phím | 2.1.1 Keyboard | Chức năng có thể thao tác bằng bàn phím, trừ ngoại lệ được tiêu chí quy định. |
| Focus | 2.4.7 Focus Visible; 2.4.11 Focus Not Obscured (Minimum) | Vị trí focus cần nhìn thấy và không bị che khuất theo yêu cầu. |
| Tên/nhãn | 2.5.3 Label in Name | Tên có thể truy cập cần chứa nội dung nhãn hiển thị theo tiêu chí. |
| Kích thước mục tiêu | 2.5.8 Target Size (Minimum) | Mục tiêu tương tác cần đạt kích thước hoặc ngoại lệ được tiêu chí quy định; WCAG 2.2 AA dùng mốc tối thiểu 24 × 24 CSS pixel với các ngoại lệ cụ thể. |
| Ngôn ngữ | 3.1.1 Language of Page | Ngôn ngữ mặc định của trang được xác định bằng chương trình. |
| Lỗi biểu mẫu | 3.3.1 Error Identification; 3.3.2 Labels or Instructions | Lỗi và hướng dẫn cần được trình bày rõ và có thể nhận biết. |
| Tương thích | 4.1.2 Name, Role, Value | Thành phần giao diện có tên, vai trò và giá trị/trạng thái có thể xác định bằng chương trình. |

Bảng là một số ví dụ, không phải toàn bộ WCAG. Khi đánh giá chính thức, cần tham chiếu đúng phiên bản và nguyên văn tiêu chí được yêu cầu; không kết luận tuân thủ chỉ từ bảng tóm tắt.

### 4.2. Tiêu chí phù hợp phải gắn với phạm vi

Khi lập kế hoạch, ghi:
- Chuẩn/phiên bản, mức phù hợp và phạm vi áp dụng.
- Trang, luồng, trạng thái và nội dung thuộc phạm vi.
- Thành phần bên thứ ba hoặc nội dung ngoài quyền kiểm soát.
- Ngoại lệ, lý do và người có thẩm quyền phê duyệt.
- Phương pháp kiểm tra và bằng chứng cho từng tiêu chí.

Một website có thể có trang đăng nhập, checkout, trang kết quả và hộp thoại dùng chung. Nếu chỉ kiểm tra trang chủ, không thể kết luận toàn bộ hành trình mua vé đạt yêu cầu accessibility.

## 5. Kiểm thử khả dụng: đánh giá nhiệm vụ thực tế

Usability testing quan sát người dùng mục tiêu thực hiện nhiệm vụ, thay vì chỉ hỏi họ có thích giao diện hay không.

### 5.1. Các khía cạnh thường đánh giá

- **Effectiveness — hiệu quả:** người dùng có hoàn thành đúng mục tiêu không?
- **Efficiency — hiệu suất:** cần bao nhiêu thời gian, thao tác hoặc nỗ lực?
- **Satisfaction — hài lòng:** người dùng cảm nhận trải nghiệm thế nào?
- **Learnability — dễ học:** người mới có hiểu cách bắt đầu không?
- **Memorability — dễ nhớ:** người dùng quay lại sau thời gian gián đoạn có thể tiếp tục không?
- **Error recovery — phục hồi sau lỗi:** người dùng có hiểu và sửa được lỗi không?

### 5.2. Thiết kế nhiệm vụ

Nhiệm vụ nên mô tả mục tiêu bằng ngôn ngữ tự nhiên, tránh chỉ dẫn từng nút bấm nếu đang muốn quan sát cách người dùng tự tìm đường.

Ví dụ:
> “Hãy chọn hai ghế cạnh nhau cho suất chiếu tối nay, giữ chỗ và hoàn tất mua vé. Sau đó tìm vé đã mua trong tài khoản.”

Người điều phối có thể quan sát:
- Người dùng tìm suất chiếu bằng cách nào?
- Có hiểu trạng thái ghế trống/đang giữ/đã bán không?
- Có nhận ra thời hạn giữ chỗ?
- Có hiểu bước thanh toán và xác nhận?
- Khi gặp lỗi, họ có biết cách tiếp tục?
- Có tìm được vé sau khi mua?

### 5.3. Tránh câu hỏi dẫn dắt

Không nên hỏi: “Bạn có thấy nút thanh toán màu xanh không?” khi mục tiêu là đánh giá khả năng tìm nút.

Nên hỏi: “Bạn sẽ làm gì tiếp theo để hoàn tất mua vé?” Sau đó quan sát hành vi, không vội giải thích. Ghi lại nơi người dùng dừng, thao tác nhầm, câu hỏi, mức trợ giúp và cách họ diễn giải trạng thái.

### 5.4. Định lượng và định tính

| Chỉ số | Cách sử dụng | Giới hạn |
|---|---|---|
| Task completion rate | Tỷ lệ người tham gia hoàn thành nhiệm vụ theo định nghĩa trước. | Mẫu nhỏ/không đại diện không thể suy rộng toàn bộ người dùng. |
| Time on task | Thời gian hoàn thành từng nhiệm vụ. | Cần thống nhất điểm bắt đầu/kết thúc và điều kiện hỗ trợ. |
| Error rate | Số lỗi thao tác hoặc lần đi sai đường theo quy tắc ghi nhận. | Phải định nghĩa thế nào là một lỗi và mức độ. |
| Assistance rate | Số lần cần gợi ý hoặc hỗ trợ. | Người điều phối phải dùng quy trình nhất quán. |
| Satisfaction rating | Đánh giá cảm nhận sau nhiệm vụ, ví dụ thang điểm ngắn. | Cảm nhận không tự chứng minh hiệu quả hoặc accessibility. |
| Think-aloud/observation | Ghi cách người dùng hiểu, dự đoán và ra quyết định. | Có thể làm thay đổi hành vi; cần hướng dẫn nhẹ nhàng. |

Có thể dùng bảng hỏi chuẩn hóa như SUS hoặc thang đánh giá nhiệm vụ nếu nhóm hiểu cách áp dụng và giới hạn của nó. Không dùng một điểm hài lòng đơn lẻ làm bằng chứng rằng sản phẩm dễ dùng với mọi nhóm.

## 6. Kiểm thử khả năng tiếp cận: bắt đầu từ phương thức tương tác

Người dùng có thể truy cập sản phẩm theo nhiều cách. Kế hoạch kiểm thử cần bao phủ các phương thức quan trọng đối với sản phẩm và người dùng mục tiêu.

| Nhu cầu/phương thức | Rào cản cần tìm | Cách kiểm tra |
|---|---|---|
| Thị giác | Thiếu alt, tương phản thấp, focus khó thấy, nội dung bị cắt khi phóng to. | Kiểm tra semantics, contrast, zoom, reflow và trình đọc màn hình. |
| Thính giác | Nội dung video/audio không có phụ đề hoặc bản thay thế phù hợp. | Kiểm tra captions, transcript và thông báo âm thanh có phương án khác. |
| Vận động | Không thao tác được bằng bàn phím, mục tiêu quá nhỏ, thao tác kéo bắt buộc. | Keyboard-only, switch/voice input phù hợp, target size và phương án thay thế. |
| Nhận thức/học tập | Câu chữ phức tạp, quy trình khó đoán, giới hạn thời gian không rõ. | Thử nhiệm vụ, kiểm tra ngôn ngữ, hướng dẫn, lỗi và khả năng tiếp tục. |
| Nhạy cảm với chuyển động | Animation hoặc nội dung nhấp nháy gây khó chịu. | Kiểm tra tùy chọn giảm chuyển động và nội dung gây kích thích. |
| Ngôn ngữ | Nội dung không khai báo ngôn ngữ, thuật ngữ không nhất quán. | Kiểm tra language metadata, bản địa hóa và đọc bằng công nghệ hỗ trợ. |

Không phải mọi phương thức đều áp dụng giống nhau cho mọi sản phẩm. Hãy dựa trên chức năng, đối tượng sử dụng, nền tảng và tiêu chí cần đáp ứng.

## 7. Kiểm tra bàn phím và focus

Đây là một trong các bước thủ công có giá trị cao, thường có thể thực hiện mà không cần thiết bị chuyên biệt.

### 7.1. Luồng kiểm tra cơ bản

1. Tải trang và không dùng chuột.
2. Dùng Tab/Shift+Tab để di chuyển qua các thành phần có thể tương tác.
3. Dùng Enter/Space để kích hoạt nút hoặc điều khiển phù hợp.
4. Dùng phím mũi tên khi điều khiển theo pattern yêu cầu, chẳng hạn radio group hoặc menu.
5. Mở và đóng hộp thoại; kiểm tra focus được đưa vào đúng vùng và quay về vị trí hợp lý.
6. Thử thao tác chọn ghế, áp dụng mã, nhập thông tin và thanh toán.
7. Xác nhận không có keyboard trap trừ tình huống modal được thiết kế đúng và có cách thoát.
8. Kiểm tra focus indicator nhìn thấy và không bị sticky header hoặc overlay che.

### 7.2. Ví dụ rào cản

- Ghế chỉ chọn được bằng click chuột.
- Nút đóng hộp thoại không nhận focus.
- Tab nhảy từ phần đầu trang xuống footer, bỏ qua form.
- Focus biến mất khi nền có cùng màu.
- Hộp thoại mở nhưng focus vẫn ở phía sau.
- Đóng hộp thoại thì focus về đầu trang thay vì điều khiển đã mở nó.
- Menu yêu cầu hover chuột, không có cách mở bằng bàn phím.

### 7.3. Kiểm tra thứ tự focus

Thứ tự focus cần phản ánh thứ tự đọc và trình tự thao tác có ý nghĩa. Không dùng tabindex dương để ép thứ tự tùy tiện; ưu tiên thứ tự DOM hợp lý và semantics native.

Với hộp thoại:
- Khi mở, focus được chuyển vào nội dung dialog.
- Khi dialog là modal, thao tác bàn phím không đi vào nội dung nền.
- Có tên/tiêu đề dialog phù hợp.
- Có cách đóng rõ ràng nếu chức năng yêu cầu.
- Khi đóng, focus trở lại điều khiển khởi tạo hoặc vị trí hợp lý.

## 8. Kiểm tra trình đọc màn hình và semantics

Trình đọc màn hình dựa trên accessibility tree được trình duyệt/hệ điều hành cung cấp. Nó không đơn giản đọc mọi thứ đang nhìn thấy trên màn hình.

### 8.1. Những gì cần kiểm tra

- Tên, vai trò và trạng thái của nút, liên kết, checkbox, radio, select và các điều khiển.
- Cấu trúc heading, landmark, danh sách, bảng và vùng nội dung.
- Nhãn của trường nhập và mối liên hệ giữa label với input.
- Văn bản thay thế của ảnh có ý nghĩa; ảnh trang trí được bỏ qua hợp lý.
- Trạng thái động như loading, lỗi, kết quả tìm kiếm hoặc cập nhật giỏ được thông báo.
- Thứ tự đọc có hợp lý so với bố cục và luồng nhiệm vụ.
- Ngôn ngữ trang và phần nội dung đổi ngôn ngữ được khai báo phù hợp.

### 8.2. Dùng semantics native trước

Ví dụ HTML có cấu trúc tốt:

~~~html
<label for="email">Địa chỉ email</label>
<input id="email" name="email" type="email" autocomplete="email" required>

<button type="submit">Tiếp tục thanh toán</button>
~~~

Ví dụ này cung cấp nhãn gắn với trường và nút có tên rõ. Không cần thêm ARIA role nếu HTML native đã biểu đạt đúng semantics.

Ví dụ trạng thái ghế:

~~~html
<button type="button" aria-pressed="true" aria-label="Ghế A12, đang được chọn">
  A12
</button>
~~~

Đây là minh họa cho một nút chọn có trạng thái. Trong sản phẩm thật, cần kiểm tra accessible name, trạng thái sau khi bỏ chọn, thông tin ghế không khả dụng và cách điều hướng qua lưới ghế. Không dùng ARIA để che một cấu trúc HTML sai; nguyên tắc thực hành là ưu tiên phần tử native khi có thể.

### 8.3. Kiểm tra thông báo động

Khi người dùng áp dụng mã giảm giá, hệ thống có thể hiển thị “Mã đã được áp dụng”. Nếu chỉ thêm text vào DOM mà không có cơ chế thông báo phù hợp, người dùng trình đọc màn hình có thể không biết nội dung vừa thay đổi.

Kiểm tra:
- Thông báo có được đọc khi cần không?
- Mức độ khẩn cấp có phù hợp không?
- Có tránh đọc lặp quá nhiều hoặc cắt ngang nội dung quan trọng không?
- Focus có bị di chuyển không cần thiết không?
- Nội dung có thể tìm lại nếu người dùng bỏ lỡ thông báo không?

Live region/ARIA live có thể hữu ích cho trạng thái động, nhưng cần dùng thận trọng và kiểm tra trên tổ hợp trình duyệt/trình đọc màn hình thực tế.

## 9. Kiểm tra thị giác: tương phản, phóng to và reflow

### 9.1. Tương phản và màu sắc

Không chỉ đo tương phản văn bản. Hãy xem:
- Văn bản thường và văn bản lớn.
- Icon hoặc đường viền có ý nghĩa.
- Trạng thái focus, selected, disabled và error.
- Thành phần điều khiển và biểu đồ.
- Nội dung trên nền ảnh hoặc gradient.

WCAG 2.2 criterion 1.4.3 thường yêu cầu tỷ lệ tương phản tối thiểu 4.5:1 cho văn bản thường và 3:1 cho văn bản lớn, với các định nghĩa và ngoại lệ trong tiêu chí. Criterion 1.4.11 có yêu cầu tương phản cho thành phần giao diện và đồ họa có ý nghĩa. Hãy tham chiếu đúng tiêu chí thay vì áp một con số cho mọi yếu tố.

Không dùng màu sắc làm phương tiện duy nhất. Ví dụ, ghế đã bán nên có nhãn hoặc trạng thái có thể nhận biết, không chỉ đổi sang màu xám.

### 9.2. Phóng to và reflow

Kiểm tra:
- Zoom trình duyệt tới mức yêu cầu trong tiêu chí.
- Kích thước viewport nhỏ.
- Nội dung không bị cắt, chồng lấn hoặc mất chức năng.
- Người dùng không phải cuộn ngang hai chiều cho nội dung thông thường khi tiêu chí reflow áp dụng.
- Dialog, menu và bảng có thể truy cập ở màn hình nhỏ.
- Người dùng có thể phóng to chữ mà không mất thông tin.

### 9.3. Không dựa vào ảnh chụp duy nhất

Ảnh chụp có thể giúp ghi defect nhưng không thể thay thế kiểm tra tương tác. Focus, thứ tự đọc, semantics, zoom và screen reader cần được kiểm tra trong trạng thái hoạt động.

## 10. Kiểm tra nội dung, biểu mẫu và thông báo lỗi

Nội dung là một phần của khả năng tiếp cận. Một form đúng kỹ thuật vẫn có thể gây rào cản nếu nhãn, hướng dẫn hoặc lỗi không rõ.

### 10.1. Biểu mẫu

Kiểm tra:
- Mỗi trường có label hoặc accessible name phù hợp.
- Trường bắt buộc được chỉ rõ bằng văn bản/semantics, không chỉ dấu màu.
- Placeholder không thay thế label.
- Hướng dẫn định dạng xuất hiện trước hoặc tại thời điểm cần thiết.
- Nhóm trường liên quan có legend/heading phù hợp.
- Lỗi gắn với đúng trường và được thông báo.
- Sau khi submit sai, người dùng biết trường nào cần sửa và cách sửa.
- Dữ liệu đã nhập không bị mất không cần thiết.

Ví dụ thông báo lỗi tốt:
> “Ngày sinh không hợp lệ. Nhập theo định dạng ngày/tháng/năm, ví dụ 05/09/1995.”

Thông báo “Invalid input” không chỉ rõ trường và cách khắc phục.

### 10.2. Lỗi và xác nhận hành động

Với thao tác thanh toán hoặc hủy vé:
- Cảnh báo cần rõ hậu quả.
- Người dùng có thể kiểm tra lại trước hành động không thể đảo ngược.
- Thông báo thành công/thất bại không chỉ dựa vào màu hoặc âm thanh.
- Nếu thao tác đang xử lý, trạng thái chờ được hiển thị và thông báo phù hợp.
- Khi lỗi xảy ra, người dùng biết có thể thử lại hay cần tra cứu trạng thái trước.

### 10.3. Ngôn ngữ và khả năng hiểu

- Dùng câu ngắn, từ phổ biến và nhất quán.
- Giải thích thuật ngữ nghiệp vụ cần thiết.
- Không dùng hướng dẫn chỉ dựa trên vị trí như “nhấn nút bên phải”.
- Nêu rõ thời hạn, điều kiện và hậu quả.
- Giữ thông báo nhất quán giữa web, mobile, email và hỗ trợ khách hàng.

## 11. Nội dung âm thanh, video và chuyển động

Kiểm thử accessibility cần xét các phương thức nội dung ngoài văn bản.

| Nội dung | Kiểm tra |
|---|---|
| Video có lời thoại | Captions đồng bộ, chính xác, nhận diện người nói/âm thanh quan trọng khi phù hợp. |
| Audio không có video | Bản chép lời hoặc phương án thay thế theo tiêu chí áp dụng. |
| Video có thông tin hình ảnh quan trọng | Xem xét audio description hoặc mô tả thay thế khi cần. |
| Âm thanh cảnh báo | Có tín hiệu thị giác/văn bản tương đương; không chỉ phát tiếng. |
| Animation/chuyển động | Có thể tắt/giảm chuyển động khi cần; không gây mất kiểm soát hoặc gây khó chịu. |
| Nội dung tự động phát | Có cách tạm dừng/dừng/điều khiển phù hợp với tiêu chí. |
| Nội dung nhấp nháy | Tránh vượt ngưỡng gây rủi ro theo hướng dẫn áp dụng. |

Ví dụ, thông báo “Thanh toán thành công” chỉ phát âm thanh sẽ không đủ cho người không nghe được; thông báo chỉ hiện chữ trong một vùng không được công nghệ hỗ trợ nhận biết có thể không đủ cho người dùng trình đọc màn hình.

## 12. Kết hợp công cụ tự động và kiểm tra thủ công

Công cụ tự động giúp phát hiện nhanh một số vấn đề, nhưng không thể đánh giá đầy đủ usability hoặc accessibility.

### 12.1. Công cụ tự động có thể hỗ trợ

- Thiếu accessible name hoặc label trong các cấu trúc có thể phát hiện.
- Một số lỗi cấu trúc heading/landmark.
- Tương phản màu trong các trường hợp công cụ tính được.
- Giá trị ARIA không hợp lệ.
- Một số vi phạm quy tắc WCAG được mã hóa.
- Một số vấn đề HTML và semantics.

Ví dụ công cụ/hệ sinh thái có thể dùng gồm axe, Lighthouse, WAVE và accessibility checker của nền tảng. Chọn công cụ phù hợp stack và duy trì phiên bản/rule set rõ ràng.

### 12.2. Công cụ không thể tự đánh giá đầy đủ

- Alt text có truyền tải đúng ý nghĩa ảnh hay không.
- Nhãn có dễ hiểu với người dùng không.
- Thứ tự đọc có phù hợp mục đích không.
- Người dùng có hoàn thành nhiệm vụ tự nhiên không.
- Thông báo có đủ hữu ích và đúng thời điểm không.
- Nội dung có phù hợp ngữ cảnh, ngôn ngữ và mức hiểu biết không.
- Một người dùng cụ thể có thể sử dụng sản phẩm với công nghệ hỗ trợ của họ không.

Do đó, **không được kết luận sản phẩm accessible chỉ vì scanner báo không có lỗi**. Tương tự, scanner có finding không đồng nghĩa mọi finding đều là defect; cần triage theo ngữ cảnh và tiêu chí.

### 12.3. Ma trận phương pháp

| Phương pháp | Mục tiêu phù hợp | Hạn chế |
|---|---|---|
| Automated scan | Phát hiện lỗi quy tắc lặp lại nhanh. | False positive/negative; không hiểu đầy đủ ngữ nghĩa. |
| Keyboard-only | Kiểm tra khả năng thao tác, focus và thứ tự. | Không mô phỏng mọi công nghệ hỗ trợ. |
| Screen reader | Kiểm tra semantics, tên, trạng thái và luồng đọc. | Cần người thử có kỹ năng; hành vi khác theo tổ hợp công nghệ. |
| Zoom/reflow/contrast | Kiểm tra trình bày và khả năng nhận biết. | Không đánh giá toàn bộ trải nghiệm. |
| Expert review | Đánh giá tiêu chí, cấu trúc và rủi ro. | Có thể bỏ sót vấn đề chỉ người dùng thực gặp. |
| Usability study với người dùng | Quan sát nhiệm vụ, rào cản và mức trợ giúp. | Cần tuyển chọn phù hợp, thiết kế nghiên cứu và diễn giải giới hạn mẫu. |

## 13. Tổ chức kiểm thử với người dùng có nhu cầu tiếp cận

Đánh giá với người dùng khuyết tật hoặc người dùng công nghệ hỗ trợ cung cấp bằng chứng quan trọng về trải nghiệm thực tế. Việc tổ chức cần tôn trọng, có chuẩn bị và tránh coi người tham gia là công cụ để “chứng minh” sản phẩm.

### 13.1. Chuẩn bị

- Xác định nhiệm vụ và câu hỏi nghiên cứu.
- Mời người tham gia phù hợp với phương thức tương tác liên quan.
- Hỏi trước về công nghệ hỗ trợ/thiết lập họ muốn dùng, không yêu cầu tiết lộ chẩn đoán không cần thiết.
- Bảo đảm tài liệu mời, biểu mẫu đồng thuận và phần thưởng (nếu có) tiếp cận được.
- Cho phép nghỉ, đổi phương thức hoặc dừng phiên.
- Thông báo cách ghi âm/ghi hình và xin đồng thuận riêng.
- Bảo vệ dữ liệu cá nhân, đặc biệt khi nhiệm vụ chứa thông tin thật.

### 13.2. Trong phiên

- Giao nhiệm vụ trung lập.
- Không cầm chuột hoặc thao tác thay khi chưa được yêu cầu.
- Quan sát rào cản, cách người tham gia thích ứng và mức hỗ trợ.
- Hỏi điều gì khiến họ dừng hoặc không chắc chắn.
- Không đổ lỗi cho người dùng khi họ không hoàn thành nhiệm vụ.
- Ghi cả những chiến lược họ dùng thành công, không chỉ lỗi.

### 13.3. Sau phiên

- Tổng hợp vấn đề theo nhiệm vụ, mức ảnh hưởng và nhóm rào cản.
- Phân biệt vấn đề sản phẩm với vấn đề thiết lập/môi trường.
- Xác nhận cách diễn giải với người tham gia khi có điểm chưa rõ.
- Không công bố danh tính hoặc thông tin nhạy cảm khi chưa có sự đồng ý.
- Chuyển phát hiện thành action item có owner và cách xác minh sau sửa.

Một vài phiên thử định tính có thể phát hiện rào cản quan trọng nhưng không tạo ra ước lượng đại diện cho toàn bộ dân số. Nếu cần đo tỷ lệ, phải thiết kế mẫu và phương pháp định lượng phù hợp.

## 14. Thiết kế test case khả dụng và accessibility

Ví dụ ma trận test cho hành trình đặt vé:

| ID | Điều kiện/phương thức | Hành động | Expected result |
|---|---|---|---|
| A11Y-01 | Chỉ dùng bàn phím | Tìm suất chiếu, chọn ghế, tiếp tục thanh toán. | Tất cả chức năng cần thiết có thể thao tác; focus nhìn thấy và theo thứ tự hợp lý. |
| A11Y-02 | Trình đọc màn hình | Di chuyển qua lưới ghế. | Tên/role/trạng thái ghế được đọc rõ; ghế không khả dụng được nhận biết. |
| A11Y-03 | Phóng to/reflow | Phóng to và thu hẹp viewport. | Không mất thông tin/chức năng; không có nội dung quan trọng bị che. |
| A11Y-04 | Tương phản | Kiểm tra chữ, focus, trạng thái và điều khiển. | Đáp ứng ngưỡng/tiêu chí áp dụng; trạng thái không chỉ dựa vào màu. |
| A11Y-05 | Form lỗi | Gửi email sai định dạng. | Lỗi được xác định bằng văn bản, gắn với trường và hướng dẫn sửa. |
| USE-01 | Người dùng mới | Mua vé từ tìm kiếm đến nhận vé. | Hoàn thành nhiệm vụ theo tiêu chí; thời gian/lỗi/trợ giúp được ghi. |
| USE-02 | Thanh toán gián đoạn | Thử tiếp tục sau timeout. | Người dùng hiểu trạng thái và biết tra cứu trước khi gửi lại. |
| A11Y-06 | Giảm chuyển động | Bật thiết lập reduce motion. | Chuyển động không cần thiết được giảm theo hỗ trợ đã thiết kế. |
| A11Y-07 | Công nghệ hỗ trợ | Đọc thông báo cập nhật trạng thái giữ ghế. | Thay đổi quan trọng được thông báo, không gây đọc lặp quá mức. |

Expected result cần cụ thể theo ứng dụng, tiêu chuẩn, thiết bị và công nghệ hỗ trợ được chọn. Không dùng cùng một kết quả chung “accessible” cho mọi test case.

### 14.1. Test case phải ghi môi trường

Ghi tối thiểu:
- Build/version, trình duyệt/hệ điều hành và viewport.
- Công nghệ hỗ trợ và phiên bản nếu có.
- Thiết lập zoom, contrast, reduce motion hoặc input method.
- Tài khoản/role và dữ liệu.
- Các bước thực hiện, expected/actual và bằng chứng.
- Điều kiện có thể làm kết quả khác nhau.

Ví dụ, một lỗi chỉ xuất hiện trên một tổ hợp trình duyệt và screen reader cần ghi chính xác tổ hợp đó để nhóm tái hiện.

## 15. Ghi nhận và ưu tiên defect

Một accessibility/usability finding cần đủ thông tin để developer và người sở hữu sản phẩm hiểu tác động.

### 15.1. Mẫu báo cáo finding

~~~text
FINDING ID:
BUILD / ENVIRONMENT:
PAGE / COMPONENT / USER JOURNEY:
STANDARD / CRITERION (nếu áp dụng):
USER ROLE / INPUT METHOD / ASSISTIVE TECHNOLOGY:
PRECONDITION:
STEPS TO REPRODUCE:
EXPECTED:
ACTUAL:
BARRIER / USER IMPACT:
EVIDENCE:
FREQUENCY / SCOPE:
SEVERITY / PRIORITY:
OWNER / NEXT ACTION:
RETEST METHOD:
~~~

Ví dụ:
- **Finding:** A11Y-02 — nút chọn ghế không có tên truy cập phù hợp.
- **Điều kiện:** Web build 1.4, trình duyệt và screen reader được ghi trong test run.
- **Bước:** Dùng phím Tab đến lưới ghế, di chuyển tới ghế A12.
- **Expected:** Người dùng nhận biết ghế, trạng thái trống/đang giữ/đã bán và khả năng chọn.
- **Actual:** Trình đọc màn hình chỉ đọc “button”, không có tên hoặc trạng thái hữu ích.
- **Tác động:** Người dùng không thể chọn ghế có đủ thông tin.
- **Hành động:** Sửa accessible name/semantics và kiểm tra lại cả keyboard lẫn screen reader.

### 15.2. Ưu tiên theo tác động và khả năng chặn nhiệm vụ

Có thể xem xét:
- Người dùng có bị chặn hoàn toàn khỏi một chức năng thiết yếu không?
- Có workaround tiếp cận được không?
- Vấn đề ảnh hưởng bao nhiêu luồng/trang/nhóm người dùng?
- Có liên quan tiêu chí bắt buộc, hợp đồng hoặc quy định không?
- Có thể dẫn đến giao dịch sai, mất dữ liệu hoặc thao tác không thể đảo ngược không?
- Có thể tái hiện ổn định trên cấu hình hỗ trợ không?

Không xếp ưu tiên chỉ theo số người tham gia gặp lỗi trong một mẫu nhỏ. Một rào cản có thể ảnh hưởng nghiêm trọng đến một nhóm người dùng dù nhóm thử nghiệm nhỏ.

### 15.3. Retest và regression

Sau khi sửa:
- Retest đúng bước tái hiện và tổ hợp công nghệ.
- Kiểm tra các trạng thái liên quan: focus, selected, disabled, error, loading.
- Regression các luồng bàn phím, screen reader và responsive bị ảnh hưởng.
- Chạy lại scanner nếu rule liên quan.
- Kiểm tra với người dùng khi thay đổi ảnh hưởng đáng kể đến trải nghiệm hoặc cách hiểu.
- Ghi rõ finding đã đóng, còn tồn tại hay được chấp nhận có điều kiện.

## 16. Kết hợp usability, accessibility và tiêu chí phát hành

Một release gate tốt không dựa duy nhất vào điểm usability hoặc số lỗi scanner.

| Câu hỏi | Bằng chứng |
|---|---|
| Người dùng mục tiêu có hoàn thành nhiệm vụ quan trọng? | Task completion, quan sát, lỗi và mức trợ giúp. |
| Các phương thức tương tác thiết yếu có hoạt động? | Keyboard, screen reader, zoom, input method và semantics. |
| Tiêu chuẩn accessibility đã chọn có được đáp ứng? | Mapping tiêu chí, kết quả thủ công/tự động và ngoại lệ. |
| Nội dung và trạng thái có dễ hiểu? | Thử nhiệm vụ, phản hồi, review nội dung và thông báo lỗi. |
| Các rào cản nghiêm trọng còn lại là gì? | Finding, tác động, workaround và owner. |
| Có thể hỗ trợ/vận hành khi người dùng gặp vấn đề? | Kênh hỗ trợ, hướng dẫn, monitoring và quy trình xử lý. |

### 16.1. Khi nào chưa nên phát hành rộng?

Cần cân nhắc hoãn hoặc giới hạn rollout khi:
- Người dùng không thể hoàn thành một nhiệm vụ thiết yếu bằng phương thức truy cập cần hỗ trợ.
- Có rào cản nghiêm trọng vi phạm tiêu chí bắt buộc hoặc cam kết.
- Luồng thanh toán/đặt chỗ có thể dẫn tới hành động sai do thông tin trạng thái không tiếp cận được.
- Form quan trọng không thể nhận biết hoặc sửa lỗi.
- Chưa có bằng chứng cho các trang/luồng rủi ro cao.
- Ngoại lệ chưa được người có thẩm quyền đánh giá.

Việc chấp nhận ngoại lệ cần theo chính sách và thẩm quyền, không được biến việc thiếu bằng chứng thành tuyên bố đạt.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Coi usability và accessibility là một | Có thể bỏ sót rào cản kỹ thuật hoặc trải nghiệm. | Xác định mục tiêu và bằng chứng riêng, rồi kết hợp. |
| Chỉ chạy scanner | Bỏ sót ngữ nghĩa, luồng, keyboard và vấn đề thực tế. | Kết hợp tự động, thủ công, chuyên gia và người dùng. |
| Chỉ thử bằng chuột | Không phát hiện lỗi keyboard/focus. | Thử keyboard-only và phương thức hỗ trợ liên quan. |
| Chỉ kiểm tra contrast | Bỏ sót semantics, cấu trúc, thông báo và tương tác. | Bao phủ POUR và hành trình hoàn chỉnh. |
| Chỉ dùng ARIA để sửa | Có thể tạo semantics sai hoặc xung đột. | Ưu tiên HTML native, dùng ARIA đúng khi cần và kiểm tra thực tế. |
| Hỏi người dùng “có thích không?” | Phản hồi chung chung, thiếu bằng chứng nhiệm vụ. | Giao nhiệm vụ, quan sát và đo tiêu chí rõ. |
| Dẫn dắt người tham gia | Kết quả không phản ánh hành vi tự nhiên. | Dùng prompt trung lập, chỉ trợ giúp theo quy tắc đã định. |
| Chỉ thử với người dùng nội bộ | Thiếu đa dạng khả năng và bối cảnh. | Mời người dùng đại diện, gồm người dùng công nghệ hỗ trợ. |
| Kết luận từ mẫu nhỏ | Suy rộng không có căn cứ. | Nêu giới hạn và chọn phương pháp phù hợp. |
| Không ghi phiên bản assistive technology | Không tái hiện được lỗi. | Ghi thiết bị, hệ điều hành, trình duyệt và phiên bản công nghệ hỗ trợ. |

## 18. Bài tập thực hành

### Tình huống

Một ứng dụng đặt vé có các vấn đề được phản ánh:
- Người dùng bàn phím không thể mở bộ chọn ghế.
- Screen reader đọc mỗi ghế là “button” mà không đọc mã ghế hoặc trạng thái.
- Người dùng phóng to 200% không thấy nút xác nhận do bị thanh cố định che.
- Một số người dùng mới nhấn “Giữ chỗ” nhưng tưởng đã mua vé.
- Công cụ tự động không báo lỗi trên trang này.

**Yêu cầu:**

1. Phân loại mỗi vấn đề theo usability, accessibility hoặc cả hai.
2. Xác định nguyên tắc POUR liên quan.
3. Đề xuất test case, phương thức và expected result cho từng vấn đề.
4. Giải thích vì sao scanner không phát hiện lỗi không đủ để kết luận trang đạt.
5. Đề xuất tiêu chí và bằng chứng cần có trước release.

### Gợi ý lời giải

| Vấn đề | Phân loại/nguyên tắc | Test và expected result |
|---|---|---|
| Không mở được bộ chọn ghế bằng bàn phím | Accessibility — Operable; đồng thời ảnh hưởng usability | Keyboard-only: mở, di chuyển, chọn và xác nhận ghế bằng phím; focus nhìn thấy và trạng thái được cập nhật. |
| Screen reader chỉ đọc “button” | Accessibility — Perceivable/Robust | Screen reader: mỗi ghế có tên, role và trạng thái đủ hiểu để lựa chọn. |
| Nút bị che khi zoom 200% | Accessibility — Perceivable/Operable; usability | Zoom/reflow: nút xác nhận vẫn nhìn thấy và thao tác được, không mất nội dung/chức năng. |
| Nhầm giữ chỗ với mua vé | Usability và có thể accessibility | Task test: người dùng giải thích đúng trạng thái, biết cần thanh toán và nhận diện kết quả cuối. |

Scanner có thể không hiểu rằng nút bị che trong một viewport cụ thể, accessible name tuy có nhưng không có ý nghĩa, hoặc thông báo đúng về kỹ thuật nhưng gây nhầm lẫn. Vì vậy cần test thủ công, screen reader, zoom và nghiên cứu người dùng.

Trước release, nhóm cần bằng chứng cho luồng chọn ghế bằng keyboard, tên/trạng thái được screen reader đọc, reflow/focus không bị che và người dùng hiểu rõ giữ chỗ khác thanh toán. Mỗi finding phải có owner, retest và quyết định rủi ro tồn dư.

## 19. Checklist kiểm thử khả dụng và khả năng tiếp cận

### Usability
- [ ] Nhiệm vụ phản ánh mục tiêu thực tế của người dùng?
- [ ] Người tham gia phù hợp với vai trò và bối cảnh?
- [ ] Có ghi task completion, time, errors và assistance theo định nghĩa?
- [ ] Người điều phối không dẫn dắt người tham gia?
- [ ] Phản hồi được liên kết với nhiệm vụ và finding cụ thể?

### Accessibility
- [ ] Có xác định chuẩn, phiên bản, mức phù hợp và phạm vi?
- [ ] Đã xem xét bốn nguyên tắc POUR?
- [ ] Chức năng thiết yếu thao tác được bằng bàn phím?
- [ ] Focus nhìn thấy, theo thứ tự hợp lý và không bị che?
- [ ] Tên/role/value, label, heading và landmark phù hợp?
- [ ] Trình đọc màn hình thông báo nội dung và trạng thái quan trọng?
- [ ] Contrast, zoom, reflow và màu sắc được kiểm tra?
- [ ] Form, lỗi, hướng dẫn, video/audio và chuyển động được đánh giá theo phạm vi?
- [ ] Có kiểm tra thủ công với công nghệ hỗ trợ và người dùng phù hợp?

### Kết luận và theo dõi
- [ ] Tool, rule set, build, trình duyệt và assistive technology được ghi?
- [ ] Finding có expected/actual, tác động và bước tái hiện?
- [ ] False positive/accepted exception có căn cứ và owner?
- [ ] Retest/regression đã thực hiện sau sửa?
- [ ] Rủi ro còn lại và giới hạn mẫu/môi trường được báo cáo?
- [ ] Quyết định phát hành do người có thẩm quyền đưa ra trên cơ sở bằng chứng?

## 20. Ghi nhớ

**Usability testing** xem người dùng có thể hoàn thành nhiệm vụ hiệu quả và dễ hiểu không. **Accessibility testing** xem người dùng với các khả năng, phương thức tương tác và công nghệ hỗ trợ khác nhau có thể tiếp cận và sử dụng sản phẩm không. Hai hoạt động có vùng giao nhau nhưng không thay thế nhau.

Hãy kết hợp nguyên tắc POUR, tiêu chí phù hợp, kiểm tra tự động, keyboard, screen reader, zoom/reflow, review chuyên gia và thử nghiệm với người dùng. Công cụ tự động giúp phát hiện một số lỗi lặp lại; bằng chứng về khả năng sử dụng và tiếp cận thực tế cần quan sát tương tác và bối cảnh.

Trước khi kết luận một trải nghiệm đạt, hãy hỏi: **“Ai có thể hoàn thành nhiệm vụ, bằng phương thức nào, với rào cản nào, dựa trên tiêu chí và bằng chứng gì, và ai vẫn có nguy cơ bị bỏ lại?”**
