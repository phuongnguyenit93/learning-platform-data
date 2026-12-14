# Vận dụng các nguyên tắc khi chọn và diễn giải một ca kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **bảy nguyên tắc kiểm thử** và chuyển từng nguyên tắc thành quyết định thực tế khi chọn ca kiểm thử (test case).
2. Lý giải vì sao một tập ca kiểm thử được chọn theo **rủi ro, giá trị biên, trạng thái và bối cảnh**, thay vì cố gắng kiểm tra mọi đầu vào.
3. Phân biệt **một ca kiểm thử**, **một lần thực thi** và **kết luận** được bằng chứng từ lần thực thi ấy hỗ trợ.
4. Diễn giải đúng các kết quả PASS, FAIL, BLOCKED và kết quả chưa thể kết luận; không suy từ một lần PASS rằng sản phẩm hoàn toàn không có lỗi.
5. Biết lúc nào cần làm rõ yêu cầu, thiết kế thêm ca kiểm thử, thay đổi bộ dữ liệu hoặc đánh giá lại mức bao phủ và mục tiêu người dùng.

## 1. Bắt đầu từ một quyết định thực tế: nên kiểm thử điều gì trước?

Giả sử nhóm phát triển một chức năng **đăng ký lớp học trực tuyến**, mỗi lớp có tối đa 30 chỗ. Học viên chọn lớp, gửi yêu cầu và nhận xác nhận khi đăng ký thành công. Nhóm có một buổi kiểm thử giới hạn thời gian trước khi phát hành.

Chỉ với chức năng tưởng như đơn giản này, người kiểm thử đã có rất nhiều câu hỏi:

- Khi lớp có 29 người, người thứ 30 đăng ký thành công chứ?
- Khi lớp đủ 30 người, hệ thống có từ chối người tiếp theo?
- Nếu hai người đăng ký gần như đồng thời lúc còn đúng một chỗ, có thể phát sinh người thứ 31 không?
- Nếu mạng chập chờn và người học gửi lại yêu cầu, có tạo hai bản ghi không?
- Nếu người học chưa từng đăng ký nhưng thực hiện trước giờ mở, kết quả phải thế nào?
- Khi hệ thống báo thành công, người học có thực sự nhìn thấy và hiểu mã xác nhận?

Không thể trả lời bằng cách chạy ngẫu nhiên vài thao tác rồi đánh giá “chức năng ổn”. Cần xác định **hành vi kỳ vọng**, chọn những tình huống mang lại nhiều thông tin nhất, thu thập **hành vi thực tế** và kết luận trong đúng phạm vi đã kiểm chứng.

### 1.1. Quy tắc giả định đã thống nhất cho bài thực hành

Để các ví dụ có kết quả mong đợi rõ ràng, ta dùng bộ yêu cầu sau. Đây là **quy tắc giả định của hệ thống minh họa**, không phải tiêu chuẩn chung cho mọi nền tảng đào tạo.

| Mã | Quy tắc cần kiểm chứng |
| --- | --- |
| R1 | Một lớp có tối đa **30 bản ghi đăng ký hợp lệ**. Nếu đã đủ chỗ, yêu cầu mới bị từ chối và không tạo bản ghi. |
| R2 | Mỗi học viên chỉ được có **một đăng ký hợp lệ trên cùng lớp**. Yêu cầu mới của người đã đăng ký được báo “Đã đăng ký”. |
| R3 | Chỉ nhận đăng ký trong khoảng **[09:00:00, 17:00:00)** của ngày mở đăng ký, theo múi giờ **Asia/Ho_Chi_Minh**. Mốc 09:00 được nhận; đúng 17:00 bị từ chối. Thời gian được xác định phía máy chủ. |
| R4 | Đăng ký thành công tạo đúng một bản ghi hợp lệ và trả về một mã xác nhận; thông báo cho học viên và dữ liệu lưu phải nhất quán. |
| R5 | Khi cùng một yêu cầu đăng ký được gửi lại với cùng mã nhận diện yêu cầu (request ID), hệ thống không tạo bản ghi trùng và trả về kết quả của yêu cầu ban đầu. |
| R6 | Trên giao diện được hỗ trợ, học viên có thể nhận biết trạng thái thành công/thất bại và đọc được mã xác nhận bằng bàn phím hoặc công cụ đọc màn hình. |

**Tiền đề chung:** Tài khoản thử nghiệm hợp lệ; lớp, danh sách đăng ký và đồng hồ thử nghiệm có thể được đặt lại; mỗi ca có dữ liệu riêng; không có tác vụ hủy đăng ký chạy đồng thời trừ khi ca kiểm thử nêu rõ. R1 và R4 được đánh giá dựa trên dữ liệu trạng thái phía máy chủ, không chỉ bằng bộ đếm đang hiển thị trên giao diện.

Từ đây, ta có một nguồn xác định điều gì là đúng: các quy tắc R1–R6 và tiêu chí chấp nhận được chủ sản phẩm xác nhận. Nguồn đó được gọi là **test oracle**. Nếu quy tắc chưa được làm rõ, người kiểm thử cần hỏi và ghi nhận giả định thay vì tự biến suy đoán thành kỳ vọng.

## 2. Bảy nguyên tắc kiểm thử: ý nghĩa, quyết định và giới hạn

Các nguyên tắc là **cách suy nghĩ để lựa chọn và diễn giải bằng chứng**. Chúng không phải danh sách thao tác phải làm nguyên xi cho mọi dự án.

| Nguyên tắc | Ảnh hưởng đến việc **chọn** test case | Ảnh hưởng đến việc **diễn giải** kết quả |
| --- | --- | --- |
| **1. Kiểm thử cho thấy sự hiện diện của khiếm khuyết, không chứng minh chúng vắng mặt** | Chọn tình huống có khả năng bộc lộ sai lệch đáng kể. | PASS chỉ có nghĩa các điều kiện đã quan sát phù hợp kỳ vọng ở lần chạy đó. |
| **2. Kiểm thử toàn diện là bất khả thi** | Dùng phân hoạch tương đương, giá trị biên và ưu tiên rủi ro để lấy mẫu. | Nói rõ trường hợp chưa kiểm tra và giới hạn bao phủ. |
| **3. Kiểm thử sớm giúp tiết kiệm thời gian và chi phí** | Kiểm tra yêu cầu, ví dụ và thiết kế trước khi có mã chạy. | Phát hiện mơ hồ trong đặc tả cũng là kết quả hữu ích. |
| **4. Khiếm khuyết có xu hướng tập trung thành cụm** | Tăng chú ý tới vùng có lịch sử lỗi, thay đổi nhiều hoặc liên kết phức tạp. | Nhiều lỗi ở một vùng là tín hiệu cập nhật rủi ro, không phải bằng chứng mọi vùng khác đều an toàn. |
| **5. Các bài kiểm thử có thể mất dần khả năng phát hiện lỗi mới** | Làm mới dữ liệu, bổ sung điều kiện, ca khám phá khi phần mềm thay đổi. | Một bộ test lặp lại luôn PASS có thể vẫn bỏ sót loại lỗi chưa từng kiểm tra. |
| **6. Kiểm thử phụ thuộc bối cảnh** | Chọn mức độ, kỹ thuật, công cụ và mức bảo đảm phù hợp hậu quả của lỗi. | Kết luận “đủ kiểm thử” phải gắn với bối cảnh sử dụng và rủi ro chấp nhận. |
| **7. Không tìm thấy khiếm khuyết không đồng nghĩa sản phẩm hữu ích** | Kiểm tra cả mục tiêu, quy trình và trải nghiệm của người dùng. | Đúng đặc tả chưa chắc đã đáp ứng nhu cầu thực tế. |

Trong một số tài liệu cũ, nguyên tắc 5 được gọi là **“nghịch lý thuốc trừ sâu” (pesticide paradox)**. Cách diễn đạt “các bài kiểm thử bị mòn” (tests wear out) nhấn mạnh yêu cầu cải tiến liên tục, không có nghĩa phải xóa các bài kiểm thử hồi quy đang mang lại giá trị.

### 2.1. Nguyên tắc 1: PASS không phải chứng chỉ “không có lỗi”

Giả sử TC-01 kiểm tra một học viên mới đăng ký khi lớp đang có 10/30 người. Kết quả là lớp tăng thành 11/30 và trả mã xác nhận đúng.

Từ kết quả đó, ta **có thể** nói: “Trong môi trường X, với lớp còn 20 chỗ và một yêu cầu hợp lệ, đăng ký thành công theo R1 và R4”. Ta **không thể** nói: “Hệ thống không có lỗi về sức chứa”, vì chưa thử lúc lớp đầy hoặc hai người đăng ký đồng thời.

Nguyên tắc này hướng việc chọn ca sang các giả thuyết có thể gây lỗi: dữ liệu biên, thay đổi trạng thái, yêu cầu lặp hoặc tích hợp giữa các dịch vụ. Khi có FAIL, bằng chứng cho thấy **hành vi sai lệch** trong điều kiện đã tái hiện; nguyên nhân chính xác vẫn cần điều tra.

### 2.2. Nguyên tắc 2: không thể thử hết, nên phải lấy mẫu có lý do

Một lớp có thể có 0–30 người, nhiều múi giờ, nhiều trình duyệt, hàng nghìn tài khoản, các mức độ trễ mạng và vô số thứ tự gửi yêu cầu. Số tổ hợp tăng rất nhanh. Ngay cả khi chỉ xét 31 mức số chỗ, 3 trạng thái học viên, 3 thời điểm và 4 trạng thái mạng, đã có **31 × 3 × 3 × 4 = 1.116** tổ hợp, chưa kể số người đồng thời và thiết bị.

Vì vậy, ta chọn ví dụ đại diện:

- **Phân hoạch tương đương:** lớp còn chỗ và lớp đã đầy; học viên mới và học viên đã đăng ký.
- **Giá trị biên:** 29/30 trước đăng ký, 30/30 trước đăng ký; 08:59:59, 09:00:00 và 17:00:00 theo đồng hồ máy chủ.
- **Chuyển trạng thái:** còn một chỗ → hết chỗ; chưa đăng ký → đã đăng ký; chưa mở → đang mở → đã đóng.
- **Kết hợp theo rủi ro:** chỉ còn một chỗ **và** có hai yêu cầu đồng thời; yêu cầu đã ghi thành công **và** mạng làm mất phản hồi.

Giá trị biên thường hiệu quả vì lỗi so sánh có thể xảy ra tại dấu **nhỏ hơn**, **nhỏ hơn hoặc bằng**, hoặc khi trạng thái vừa đổi. Dữ liệu đại diện không cam kết tìm ra mọi khiếm khuyết; nó giúp dùng nguồn lực có chủ đích.

### 2.3. Nguyên tắc 3: kiểm thử có thể bắt đầu trước khi chương trình tồn tại

Khi đọc câu yêu cầu “Một lớp có 30 chỗ”, người kiểm thử nên hỏi sớm:

1. 30 là số người đã gửi yêu cầu hay số **đăng ký hợp lệ**?
2. Khi còn một chỗ và có hai yêu cầu cùng lúc, hệ thống chọn ai? Có cam kết **không vượt 30** không?
3. Yêu cầu gửi lại sau timeout là một đăng ký mới hay là tiếp tục yêu cầu trước?
4. “Đăng ký trong ngày” được xác định theo đồng hồ/múi giờ nào?

Đây là **kiểm thử tĩnh** đối với yêu cầu và thiết kế: xem xét, phát hiện mâu thuẫn, thiếu điều kiện, thiếu tiêu chí quan sát. Sửa quy tắc trước lúc xây dựng thường tiết kiệm hơn thay đổi nhiều lớp ứng dụng sau khi đã phát hành. Không phải mọi câu hỏi đều là defect; đôi khi đó là một khoảng trống cần người chịu trách nhiệm nghiệp vụ quyết định.

### 2.4. Nguyên tắc 4: vùng có nhiều lỗi đáng được chú ý hơn

Giả sử qua ba đợt phát triển, phần xử lý đăng ký đồng thời thường gây lỗi, trong khi trang giới thiệu lớp hiếm khi phát sinh vấn đề. Ta có lý do tăng trọng số kiểm thử quanh giao dịch tạo đăng ký, kiểm soát sức chứa và xử lý gửi lại.

Tuy nhiên, cần đọc dữ liệu đúng:

- **Số lỗi nhiều** có thể vì chức năng phức tạp, thay đổi liên tục hoặc được kiểm thử nhiều hơn.
- **Số lỗi ít** có thể do vùng ấy ổn định, nhưng cũng có thể vì ít người kiểm tra.
- **Lỗi nghiêm trọng** và **lỗi lặp lại** có thể đáng chú ý hơn tổng số lỗi nhỏ.

Tập trung vào cụm lỗi giúp phân bổ công sức; vẫn cần một mức bao phủ tối thiểu ở các luồng và thành phần khác.

### 2.5. Nguyên tắc 5: chạy mãi một bộ test có thể tạo cảm giác an toàn giả

Giả sử suite tự động chỉ có ca “10/30 → 11/30” và luôn PASS qua 50 bản dựng. Điều đó hữu ích để phát hiện hồi quy ở nhánh thông thường, nhưng không kiểm tra 30/30, yêu cầu đồng thời hay đồng hồ hết hạn.

Cải thiện bằng cách:

- Giữ các ca hồi quy đã từng phát hiện lỗi thực tế; thêm ca cho một failure mới sau khi đã hiểu nguyên nhân.
- Định kỳ đánh giá lại rủi ro, bổ sung giá trị biên và dữ liệu thực tế được ẩn danh/an toàn.
- Kiểm tra thay đổi mã, cấu hình và luồng tích hợp để điều chỉnh test suite.
- Xen kẽ kiểm thử khám phá: đặt câu hỏi mới, thử thứ tự thao tác bất thường, xem nơi hệ thống có thể hiểu sai trạng thái.
- Rà soát các ca luôn PASS nhưng kiểm tra quá ít hoặc dùng oracle sai; thay vì chỉ tăng số lượng bài test.

Tính lặp lại giúp kiểm soát hồi quy; **độ đa dạng có định hướng** giúp tìm lớp khiếm khuyết chưa được phát hiện.

### 2.6. Nguyên tắc 6: bối cảnh quyết định mức độ kiểm thử

Một lỗi lệch biểu tượng trên trang giới thiệu lớp có hậu quả khác với lỗi cho phép 31 người vào lớp 30 chỗ. Để kiểm tra sức chứa, có thể cần kiểm thử ở tầng xử lý giao dịch và kho dữ liệu, với các yêu cầu gửi đồng thời và độ trễ có kiểm soát. Để kiểm tra việc học viên nhận biết trạng thái, cần quan sát giao diện và hành vi người dùng, bao gồm hỗ trợ bàn phím/công cụ đọc màn hình nếu đó là yêu cầu.

Đối với ứng dụng có ảnh hưởng đến an toàn, tài chính hoặc nghĩa vụ pháp lý, phạm vi và bằng chứng kiểm thử có thể phải chặt chẽ hơn. **Không có một số lượng test case chung** bảo đảm mức chất lượng phù hợp cho mọi hệ thống.

### 2.7. Nguyên tắc 7: mọi test đúng đặc tả vẫn có thể bỏ lỡ mục tiêu

Giả sử R1–R5 đều PASS nhưng nút “Đăng ký” nằm ngoài vùng xem trên điện thoại, người học sử dụng bàn phím không thể tới nút, hoặc thông báo thành công không thể được đọc bởi công cụ hỗ trợ. Hệ thống có thể đúng về số chỗ nhưng **không phục vụ được một nhóm người học**.

Đây là lý do cần kết hợp:

- **Verification:** Hệ thống có tuân thủ R1–R6 và các tiêu chí đã thống nhất?
- **Validation:** Người học có thực sự tìm được lớp, hoàn tất đăng ký và hiểu kết quả trong bối cảnh họ sử dụng?

Kiểm thử chức năng là cần thiết, nhưng **không thay thế** việc xem xét nhu cầu và trải nghiệm thực.

## 3. Lựa chọn ca kiểm thử theo rủi ro trong thời gian giới hạn

### 3.1. Đặt câu hỏi về hậu quả trước khi đếm ca kiểm thử

Khi không đủ thời gian chạy tất cả, ưu tiên theo hai trục dễ hiểu:

- **Tác động:** Nếu lỗi xảy ra, hậu quả với người học, người vận hành và dữ liệu là gì?
- **Khả năng:** Lỗi có thể xuất hiện đến mức nào, xét sự phức tạp, thay đổi gần đây, lịch sử lỗi, tần suất thao tác và các phụ thuộc?

Trong thực tế cần cân nhắc thêm **khả năng phát hiện bằng cách khác**, chi phí khôi phục, yêu cầu bắt buộc và mức bao phủ hiện có. Ma trận sau là **đánh giá minh họa**, không phải số liệu đo từ một dự án thực.

| Rủi ro | Tác động | Khả năng giả định | Hướng kiểm thử |
| --- | --- | --- | --- |
| Vượt 30 chỗ khi hai người cùng đăng ký | Cao | Trung bình | Ưu tiên cao: gửi song song, quan sát số bản ghi phía máy chủ. |
| Đăng ký trùng do gửi lại sau timeout | Cao | Trung bình | Ưu tiên cao: kiểm tra request ID và trạng thái sau lần gửi lại. |
| Nhận học viên thứ 31 khi lớp đã đầy | Cao | Trung bình | Ưu tiên cao: ca ở ranh giới 30/30. |
| Nhận đăng ký ngoài khung giờ | Trung bình | Trung bình | Kiểm tra chính xác hai mốc mở/đóng ở đồng hồ máy chủ. |
| Không báo mã xác nhận cho công cụ đọc màn hình | Trung bình đến cao tùy người dùng mục tiêu | Chưa rõ | Kiểm tra khả năng truy cập theo yêu cầu R6, làm rõ mức độ sử dụng thực tế. |
| Văn bản phụ trên trang giới thiệu xuống dòng xấu | Thấp | Trung bình | Kiểm tra khi đã bảo đảm các rủi ro quan trọng hơn. |

**Thứ tự ưu tiên không đồng nghĩa có thể bỏ qua mãi mãi** các trường hợp còn lại. Nó là thứ tự đầu tư bằng chứng khi nguồn lực hữu hạn.

### 3.2. Danh sách test case ứng viên

Trong bảng sau, mỗi ca bắt đầu từ **trạng thái lớp độc lập**; không chạy TC-02 xong rồi lấy 30/30 làm dữ liệu ngầm cho TC-03. Với các ca cần giờ cụ thể, dùng đồng hồ thử nghiệm phía máy chủ.

| Ca | Trạng thái/đầu vào | Kết quả mong đợi cốt lõi | Lý do chọn |
| --- | --- | --- | --- |
| **TC-01** | 10/30; học viên mới; 10:00; một yêu cầu | Thành công; lên 11/30; một mã xác nhận. | Luồng cơ bản, đối chứng trước các ca khó. |
| **TC-02** | 29/30; học viên mới; 10:00 | Thành công; lên đúng 30/30. | Giá trị biên còn một chỗ. |
| **TC-03** | 30/30; học viên mới; 10:00 | Từ chối; vẫn 30/30; không có mã đăng ký mới. | Nhánh lớp đầy, tác động cao. |
| **TC-04** | 29/30; hai học viên mới A và B gửi đồng thời; 10:00 | Đúng một người được nhận, một người bị từ chối; tổng đúng 30/30. | Rủi ro tranh chấp một chỗ, kiểm tra tính toàn vẹn. |
| **TC-05** | 25/30; học viên C đã đăng ký; gửi yêu cầu **mới** | Báo “Đã đăng ký”; vẫn 25/30, không có bản ghi thứ hai của C. | Phân hoạch học viên đã có đăng ký. |
| **TC-06** | 29/30; cùng học viên D gửi lại **cùng request ID** sau khi lần đầu thành công nhưng mất phản hồi | Một đăng ký D; tổng 30/30; yêu cầu gửi lại trả kết quả tương ứng với đăng ký ban đầu. | Xử lý gửi lại và tính nhất quán. |
| **TC-07** | 25/30; học viên mới; 08:59:59 | Từ chối; vẫn 25/30. | Ngay trước mốc mở. |
| **TC-08** | 25/30; học viên mới; 09:00:00 | Thành công; lên 26/30. | Ngay tại mốc mở. |
| **TC-09** | 25/30; học viên mới; 17:00:00 | Từ chối; vẫn 25/30. | Ngay tại mốc đóng. |
| **TC-10** | Đăng ký thành công trên giao diện di động được hỗ trợ; chỉ dùng bàn phím/công cụ đọc màn hình | Người học nhận biết trạng thái và mã xác nhận một cách rõ ràng. | R6 và mục tiêu sử dụng thực tế. |

Các ký hiệu 10/30, 29/30 và 30/30 là **số đăng ký hợp lệ đang tồn tại / sức chứa** trước khi bắt đầu ca. “Đồng thời” ở TC-04 cần được tổ chức thực sự tại tầng nhận yêu cầu, không đơn thuần là hai thao tác bấm gần nhau trên một máy.

Nếu chỉ có nguồn lực cho **sáu ca** trong vòng chạy đầu, giả sử phần đăng ký đồng thời mới thay đổi và đã từng có lỗi gửi lại, một lựa chọn có thể giải thích được là **TC-01, TC-02, TC-03, TC-04, TC-05, TC-06**. TC-01 xác nhận luồng cơ sở hoạt động; TC-02/03 kiểm tra ngưỡng; TC-04/06 kiểm tra những rủi ro tác động cao; TC-05 bảo vệ quy tắc không trùng học viên. TC-07–09 và TC-10 là **khoảng trống có ghi nhận**, cần đưa vào lịch kiểm thử tiếp theo hoặc điều chỉnh ưu tiên nếu yêu cầu giờ/khả năng truy cập là bắt buộc với phát hành.

Không nên diễn giải “đã hoàn thành 6/10 ca” thành “chất lượng đạt 60%” hay “đã bao phủ 60% lỗi”. Đó chỉ là **tỷ lệ thực thi trong danh sách đang có**, chưa nói được chất lượng chọn ca hoặc rủi ro còn lại.

### 3.3. Sơ đồ quyết định khi chọn ca

~~~mermaid
flowchart TD
    A["Một yêu cầu hoặc luồng cần kiểm thử"] --> B{"Kỳ vọng đã đủ rõ để xác định PASS/FAIL?"}
    B -->|"Chưa"| C["Làm rõ quy tắc, dữ liệu và oracle"]
    B -->|"Rồi"| D["Liệt kê rủi ro và trạng thái quan trọng"]
    C --> D
    D --> E["Chọn phân hoạch, biên, chuyển trạng thái, tổ hợp có rủi ro"]
    E --> F{"Giới hạn thời gian hoặc môi trường?"}
    F -->|"Có"| G["Ưu tiên theo tác động, khả năng và chi phí bằng chứng"]
    F -->|"Không đáng kể"| H["Thực thi theo phạm vi đã thống nhất"]
    G --> H
    H --> I["Ghi kết quả, bằng chứng và khoảng trống"]
    I --> J["Cập nhật rủi ro và chọn thêm ca khi cần"]
~~~

## 4. Viết một test case để kết quả có thể được diễn giải

Một ca kiểm thử tốt phải **đủ cụ thể để người khác tái hiện**, biết phải quan sát ở đâu, và biết một kết quả PASS thực sự xác nhận điều gì.

### 4.1. Ví dụ chi tiết: TC-04 — cạnh tranh chỗ cuối cùng

| Thành phần | Mô tả |
| --- | --- |
| ID và mục tiêu | TC-04 — bảo đảm sức chứa không vượt 30 khi hai học viên khác nhau đồng thời tranh chỗ cuối. |
| Quy tắc liên kết | R1 và R4; liên quan rủi ro vượt sức chứa. |
| Môi trường | Môi trường kiểm thử có thể đặt lại danh sách đăng ký; có công cụ gửi hai request gần như đồng thời và xem trạng thái máy chủ. |
| Tiền điều kiện | Đúng 29 đăng ký hợp lệ; A và B chưa đăng ký; lớp mở lúc 10:00; không có tác vụ khác làm thay đổi lớp. |
| Dữ liệu đầu vào | Hai tài khoản hợp lệ A, B; mỗi tài khoản gửi một yêu cầu mới với request ID riêng. |
| Cách thực hiện | (1) Đặt lại lớp về 29/30; (2) chuẩn bị hai request; (3) kích hoạt đồng thời qua cơ chế kiểm thử được hỗ trợ; (4) chờ hai request hoàn tất hoặc hết ngưỡng chờ đã thống nhất; (5) đối chiếu phản hồi và dữ liệu lưu. |
| Kỳ vọng | **Chính xác một** yêu cầu thành công; yêu cầu kia bị từ chối do hết chỗ; sau cùng có **30 đăng ký hợp lệ**, không có bản ghi trùng của A/B. |
| Điểm quan sát | Phản hồi API, mã đăng ký, danh sách hoặc số bản ghi hợp lệ ở nguồn dữ liệu phía máy chủ; có thể thêm hiển thị UI. |
| Bằng chứng | Định danh lần chạy, hai request ID, thời điểm gửi/nhận, phản hồi, ảnh/chứng cứ trạng thái lớp cuối cùng, phiên bản ứng dụng và môi trường. |

TC-04 không bắt buộc **A phải thắng**: đó không phải quy tắc được nêu. Một trong hai được nhận là hợp lệ nếu các điều kiện khác đúng. Viết kỳ vọng “A thành công, B thất bại” sẽ gây **false failure** (báo FAIL giả) khi B hợp lệ được nhận trước.

Khi sử dụng công cụ gửi yêu cầu song song, cần đảm bảo phép thử thật sự tạo ra cạnh tranh. Nếu A đã được xử lý hoàn toàn trước lúc B được gửi, kết quả chỉ chứng minh hệ thống biết từ chối khi lớp đã đầy; nó **chưa kiểm tra đầy đủ** phần xử lý đồng thời.

### 4.2. Ví dụ đối chiếu: TC-06 — yêu cầu gửi lại không đồng nghĩa yêu cầu mới

TC-06 phải giữ **cùng request ID** khi gửi lại. Nếu đổi request ID, hành động có thể bị diễn giải là **một yêu cầu đăng ký mới**, và kết quả dựa theo R2 chứ không trực tiếp kiểm chứng R5.

Các bước cốt lõi:

1. Khởi tạo lớp 29/30, học viên D chưa đăng ký, thời gian hợp lệ.
2. Gửi yêu cầu với request ID X; để yêu cầu được máy chủ ghi nhận thành công nhưng mô phỏng việc phía khách không nhận được phản hồi.
3. Gửi lại đúng yêu cầu với request ID X.
4. Kiểm tra có **một** bản ghi D, lớp 30/30 và phản hồi gửi lại tham chiếu **cùng mã xác nhận**.

Điểm khó là **khẳng định được yêu cầu đầu đã commit** và trạng thái chờ/timeout được mô phỏng đúng. Nếu chỉ tắt mạng trước khi request đầu tới máy chủ, phép thử đã chuyển sang một tình huống khác. Vì vậy, thiết kế công cụ/môi trường là một phần của độ tin cậy của ca kiểm thử.

### 4.3. Test oracle không được lấy từ chính đầu ra cần kiểm tra

Kỳ vọng “sau TC-04 là 30/30” xuất phát từ R1 và trạng thái ban đầu **29/30**, không phải từ con số màn hình đang hiển thị. Nếu dùng ngay số đếm của ứng dụng làm oracle, hệ thống có thể lưu 31 bản ghi nhưng vẫn hiển thị 30 và ca kiểm thử sẽ bỏ sót lỗi.

Cần phân biệt:

- **Oracle nghiệp vụ:** quy tắc và tiêu chí đã được xác nhận.
- **Dữ liệu tạo tình huống:** 29 bản ghi hợp lệ đã chuẩn bị từ trước.
- **Bằng chứng thực tế:** phản hồi và trạng thái lưu sau hành động.
- **Kết luận:** đối chiếu thực tế với oracle, ghi rõ điều kiện và giới hạn.

Nếu chưa có cách quan sát trạng thái lưu, không nên biến “UI hiển thị 30” thành kết luận chắc chắn “không thể có overbooking”.

## 5. Đọc kết quả đúng: từ quan sát đến kết luận

### 5.1. Phân biệt các trạng thái thường dùng

| Trạng thái | Khi nào dùng | Điều có thể kết luận |
| --- | --- | --- |
| **PASS** | Đã thực thi trong tiền điều kiện hợp lệ; mọi điều kiện cần kiểm tra đều khớp kỳ vọng. | Ca **đạt trong điều kiện đã kiểm tra**. |
| **FAIL** | Có sai lệch đáng tin cậy giữa thực tế và oracle, sau khi xác minh điều kiện chạy. | Một hành vi không đáp ứng kỳ vọng; cần ghi lỗi/điều tra. |
| **BLOCKED** | Không thể thực thi hoặc đạt điều kiện đo do môi trường, dữ liệu, công cụ hay phụ thuộc cản trở. | Chưa có kết quả kiểm chứng cho ca này. |
| **NOT RUN** | Chưa bắt đầu thực thi. | Không có bằng chứng sản phẩm hoạt động đúng hay sai từ ca ấy. |
| **INCONCLUSIVE** (nếu quy trình có trạng thái này) | Đã chạy nhưng bằng chứng chưa đủ hoặc không đáng tin để quyết định PASS/FAIL. | Cần đo lại, làm rõ oracle hay cải thiện công cụ; không được gán PASS. |

Một số hệ thống quản lý kiểm thử dùng tên trạng thái khác. Điều cốt lõi là **không che giấu sự thiếu bằng chứng bằng trạng thái PASS**.

### 5.2. Cùng một ca, các quan sát khác nhau đưa đến kết luận khác nhau

Giả sử thực thi TC-04 với lớp 29/30:

| Điều quan sát | Cách diễn giải phù hợp |
| --- | --- |
| A được nhận, B bị từ chối; cuối cùng 30 bản ghi hợp lệ | **PASS**, nếu đã xác minh hai request thực sự cạnh tranh và các bằng chứng đầy đủ. |
| A và B đều được báo thành công; cuối cùng 31 bản ghi hợp lệ | **FAIL** rõ ràng với R1; có thể ghi nhận failure vượt sức chứa. |
| A và B đều được báo thành công; cuối cùng 30 bản ghi hợp lệ | **FAIL** về tính nhất quán phản hồi theo R4; cần điều tra yêu cầu nào thực sự được ghi. |
| A và B đều bị từ chối; cuối cùng vẫn 29 bản ghi | **FAIL** nếu tiền điều kiện và hệ thống hợp lệ, vì một chỗ vẫn còn và yêu cầu đủ điều kiện. |
| Màn hình hiển thị 30 nhưng không xem được số bản ghi phía máy chủ | **Chưa đủ bằng chứng** để đánh giá điều kiện cốt lõi R1; cần thêm quan sát. |
| Công cụ chỉ gửi lần lượt A rồi B, không có cạnh tranh thực | Kết quả có thể dùng cho một ca tuần tự; **không kết luận TC-04 đã kiểm tra đồng thời**. |
| Dịch vụ chuẩn bị dữ liệu lỗi, lớp thực tế bắt đầu 30/30 | Tiền điều kiện sai; đặt lại dữ liệu và chạy lại, hoặc ghi **BLOCKED** nếu không thể chuẩn bị. |

Diễn giải kết quả phải nêu được **phạm vi**: phiên bản nào, môi trường nào, dữ liệu nào, thao tác nào và điểm quan sát nào. Không cần biến báo cáo thành văn bản dài, nhưng phải đủ để một đồng nghiệp có thể kiểm tra lại.

### 5.3. Một PASS, nhiều PASS và tỷ lệ PASS nói được điều gì?

Ví dụ chạy 20 lần TC-04 và cả 20 lần đều PASS. Điều đó cho thấy 20 lần thử trong cấu hình được sử dụng đã không phát hiện sự cố vượt sức chứa. Nhưng không chứng minh mọi lịch trình xử lý đồng thời trong hệ thống thực đều an toàn: cấu hình độ trễ, tải, thứ tự tác vụ và thiết bị có thể chưa được đại diện.

Nếu suite có 40/40 PASS, câu phát biểu chặt chẽ là:

> Trên phiên bản được kiểm thử, **40 ca đã thực thi đều đạt các kết quả kỳ vọng của chính chúng**, theo dữ liệu và môi trường đã ghi nhận. Các tình huống chưa nằm trong suite vẫn là giới hạn cần đánh giá theo rủi ro.

Tỷ lệ PASS là **chỉ số theo dõi thực thi**, không phải xác suất “phần mềm không có lỗi”. Nó còn có thể gây hiểu lầm khi bộ test chỉ gồm các tình huống dễ hoặc khi một test không kiểm tra kết quả quan trọng.

### 5.4. Khi FAIL xảy ra: tách hiện tượng và giả thuyết nguyên nhân

Giả sử hai học viên cùng được nhận và lớp tăng từ 29 thành 31:

1. **Failure** là biểu hiện sai có thể quan sát: hệ thống nhận 31 bản ghi dù quy tắc giới hạn 30.
2. **Defect** có thể là khiếm khuyết trong cơ chế kiểm tra sức chứa, khóa giao dịch, điều kiện cập nhật hoặc quy tắc nghiệp vụ đã triển khai.
3. **Error** là sai sót của con người có thể dẫn đến defect, chẳng hạn hiểu rằng chỉ cần kiểm tra số chỗ ở giao diện là đủ.

Phần 2 và 3 chỉ là **giả thuyết cần điều tra**; không nên đưa một nguyên nhân chưa xác minh vào tiêu đề lỗi như sự thật. Lỗi cũng có thể xuất hiện vì dữ liệu thử bị can thiệp, đồng bộ chậm hoặc cấu hình không đúng.

Một báo cáo sự cố tốt nên có: điều kiện ban đầu, bước tái hiện, kỳ vọng theo R1, kết quả thực tế, phiên bản/môi trường, hai request ID, bằng chứng số bản ghi và mức độ ảnh hưởng. **Severity** thể hiện tác động; **priority** thể hiện mức cần xử lý trong kế hoạch. Hai khái niệm liên quan nhưng không đồng nhất.

Sau khi lỗi được sửa, cần:

- **Retest:** chạy lại ca đã phát hiện failure để kiểm tra hành vi cụ thể nay đã đúng.
- **Regression test:** chạy thêm các ca liên quan để xem bản sửa có làm hỏng các nhánh trước đây hoạt động đúng không.
- **Bổ sung ca kiểm thử:** nếu sự cố tiết lộ một tổ hợp chưa có trong suite, ghi nhận ca đó thành tài sản kiểm thử có thể lặp lại.

## 6. Không có một cấp độ hay một cách kiểm thử phù hợp cho mọi nguyên tắc

| Câu hỏi cần trả lời | Điểm kiểm tra / loại kiểm thử gợi ý | Vì sao lựa chọn này có ích? |
| --- | --- | --- |
| Hàm xét thời gian có nhận đúng 09:00 và từ chối đúng 17:00? | **Unit test**, giá trị biên với đồng hồ giả lập | Nhanh, lặp lại được, xác định lỗi so sánh thời gian rõ. |
| Hai request tới dịch vụ có tạo 31 bản ghi không? | **Integration test** hoặc kiểm thử thành phần có kho dữ liệu/giao dịch | Quan sát cơ chế cập nhật cùng lúc và kết quả bền vững. |
| Một học viên gửi lại yêu cầu có nhận cùng mã không? | **API/integration test** với request ID cố định | Phân biệt việc gửi lại và yêu cầu mới; dễ ghi request/response. |
| Người học có hoàn tất đăng ký trên điện thoại không? | **System/acceptance test**, thử thủ công và công cụ hỗ trợ | Kiểm tra toàn bộ luồng và khả năng hiểu kết quả trong bối cảnh dùng. |
| Sửa lỗi tranh chấp chỗ có làm hỏng đăng ký bình thường không? | **Regression test** tự động cho các nhánh trọng yếu | Phát hiện lỗi tái xuất hiện sau thay đổi. |
| Hệ thống làm gì khi timeout, mở nhiều tab, đăng nhập lại? | **Exploratory testing** có ghi chú và bằng chứng | Tìm giả thuyết mới mà danh sách ca hiện tại chưa diễn tả. |

Kiểm thử **tự động** đặc biệt phù hợp với tình huống nhiều dữ liệu và kết quả xác định rõ (ví dụ kiểm tra ngưỡng, số lượng bản ghi, request ID). Kiểm thử **thủ công** hữu ích khi đánh giá thông báo, cách thao tác, khả năng sử dụng và hiện tượng bất thường. Hai cách có thể hỗ trợ nhau. Việc tự động hóa một test case có oracle sai sẽ chỉ khiến kết luận sai được lặp lại nhanh hơn.

## 7. Truy vết và đánh giá khoảng trống sau mỗi vòng kiểm thử

Chọn được ca tốt là bước đầu; cần biết **tại sao ca ấy tồn tại và kết quả của nó hỗ trợ điều gì**. Bảng truy vết gắn nhu cầu, rủi ro, quy tắc và bằng chứng:

| Nhu cầu / rủi ro | Quy tắc | Ca liên quan | Bằng chứng quyết định |
| --- | --- | --- | --- |
| Một lớp không vượt sức chứa | R1, R4 | TC-02, TC-03, TC-04 | Bản ghi hợp lệ và phản hồi sau đăng ký. |
| Không có hai đăng ký của cùng học viên | R2, R5 | TC-05, TC-06 | Số bản ghi theo học viên, request ID, mã xác nhận. |
| Không nhận đăng ký ngoài khung giờ | R3 | TC-07, TC-08, TC-09 | Giờ phía máy chủ, phản hồi và trạng thái lưu. |
| Học viên biết kết quả đăng ký | R4, R6 | TC-01, TC-10 | Thông báo, mã xác nhận và khả năng tiếp cận. |

Sau vòng chạy, người kiểm thử có thể đánh giá ba chiều **khác nhau**:

1. **Bao phủ yêu cầu/rủi ro:** Quy tắc quan trọng nào có ca? Rủi ro nào chưa có tình huống?
2. **Bao phủ thực thi:** Ca nào đã chạy, PASS/FAIL/BLOCKED/NOT RUN? Điều kiện môi trường có hợp lệ?
3. **Bao phủ về bằng chứng:** Ca đã chạy thực sự quan sát đến đâu — UI, API, dữ liệu lưu, thiết bị hay trải nghiệm người dùng?

Ví dụ, TC-03 PASS tại UI nhưng chưa được phép xem dữ liệu lưu có thể đóng góp bằng chứng cho thông báo “Hết chỗ”; nó **chưa đủ** để khẳng định không có bản ghi thứ 31. Cần ghi rõ phần còn lại để người quản lý quyết định có chấp nhận rủi ro không.

### 7.1. Khi nào nên thay đổi danh sách ưu tiên?

Không cần cố định thứ tự kiểm thử từ đầu đến cuối. Có những tín hiệu hợp lý để sắp xếp lại:

- Có một defect nghiêm trọng mới ở khu vực trước đó ít được chú ý.
- Bản phát hành thay đổi phần tính sức chứa, múi giờ hoặc cơ chế gửi lại.
- Dữ liệu vận hành cho thấy học viên thường gặp timeout hoặc dùng thiết bị/công cụ hỗ trợ chưa được thử.
- Một điều kiện kiểm thử liên tục bị BLOCKED do thiếu môi trường; cần cải thiện hạ tầng đo trước khi khẳng định phạm vi ấy đã được kiểm tra.
- Người sở hữu sản phẩm làm rõ hoặc sửa yêu cầu, khiến oracle và một số kết quả kỳ vọng thay đổi.

Việc **cập nhật ưu tiên** chính là vận dụng nguyên tắc kiểm thử phụ thuộc bối cảnh, khiếm khuyết tập trung và kiểm thử cần được làm mới.

## 8. Những kết luận sai thường gặp và cách sửa

| Diễn giải hấp tấp | Vì sao chưa đủ | Kết luận hoặc hành động phù hợp |
| --- | --- | --- |
| “TC-01 PASS nên tính năng đăng ký không có lỗi.” | Chỉ kiểm tra đường đi thông thường. | PASS trong điều kiện 10/30; thêm ca biên và đồng thời theo rủi ro. |
| “Đã chạy 100% số ca nên đã thử mọi tình huống.” | Số ca phụ thuộc vào những gì đã liệt kê. | Tách tỷ lệ thực thi khỏi bao phủ yêu cầu/rủi ro. |
| “20 lần đồng thời PASS, chắc chắn không còn race condition.” | Các lịch trình xử lý và tải còn chưa quan sát. | Nêu cấu hình/thử nghiệm và rủi ro còn lại; mở rộng theo mức tác động. |
| “Nhiều lỗi ở tạo đăng ký thì không cần xem trang xác nhận.” | Cụm lỗi không xóa rủi ro nơi khác. | Tăng độ sâu ở điểm nóng nhưng duy trì kiểm tra hành trình người dùng. |
| “Suite cũ xanh hết nên không cần test mới.” | Test cũ có thể bỏ sót nhánh, thay đổi cấu hình và cách dùng. | Giữ hồi quy có ích, bổ sung dữ liệu và giả thuyết mới. |
| “Màn hình hiện 30, vậy không có người thứ 31.” | UI có thể khác dữ liệu lưu. | Quan sát nguồn dữ liệu có thẩm quyền. |
| “Bị timeout nên tính năng FAIL.” | Không rõ lỗi sản phẩm, công cụ hay môi trường. | Xác minh điều kiện, thu bằng chứng; dùng BLOCKED/chưa kết luận khi phù hợp. |
| “Đúng đặc tả là người học chắc chắn hài lòng.” | Đặc tả có thể bỏ sót nhu cầu thực. | Thêm kiểm thử chấp nhận, khả năng truy cập và validation. |

## 9. Bài tập thực hành và hướng dẫn tự đối chiếu

### Bài tập 1 — Chọn ca khi chỉ còn ít thời gian

Bạn phải chọn **ba ca** trong TC-01–TC-10. Nhóm vừa sửa lỗi vượt sức chứa khi hai yêu cầu đồng thời; chưa có bằng chứng cho tình huống lớp đầy. Hãy đưa ra lựa chọn, giải thích dựa trên nguyên tắc 2, 4 và 6, rồi ghi rõ một rủi ro chưa được kiểm chứng.

**Một phương án hợp lý:** TC-01, TC-03, TC-04. TC-01 xác nhận luồng đăng ký cơ bản; TC-03 kiểm tra lớp đã đầy; TC-04 nhằm đúng lỗi đồng thời mới sửa. Rủi ro còn lại gồm cơ chế gửi lại TC-06 và khung giờ TC-07–09. Nếu sửa lỗi là rủi ro rất cao, có thể chọn TC-02, TC-03, TC-04 để tập trung giá trị biên thay cho luồng cơ sở; điều cốt lõi là **lý do và phần chưa bao phủ được nêu rõ**.

### Bài tập 2 — Phân tích câu kết luận quá mạnh

Người kiểm thử báo: “TC-04 chạy 10 lần, tất cả PASS. Hệ thống đã chứng minh không thể vượt 30 chỗ trong mọi điều kiện”. Câu này sai ở đâu? Viết lại một câu chính xác.

**Gợi ý tự đối chiếu:** Vi phạm nguyên tắc 1 và 2. Một câu đúng hơn: “Trong 10 lần thử TC-04 với cấu hình, số chỗ và cách kích hoạt đồng thời đã ghi nhận, không phát hiện trường hợp vượt sức chứa; cần tiếp tục đánh giá những biến thể tải và thời điểm chưa thử theo rủi ro.”

### Bài tập 3 — Kết luận theo bằng chứng

TC-04 dự kiến chạy khi lớp 29/30. Công cụ gửi hai request nhưng hệ thống test chỉ cho xem giao diện “Đã đủ 30 chỗ”, không có quyền đọc trạng thái máy chủ. Bạn có cho PASS không? Cần thêm điều gì?

**Gợi ý tự đối chiếu:** Chưa đủ bằng chứng để kết luận toàn bộ TC-04 PASS. Cần xác minh hai yêu cầu thật sự cạnh tranh, kết quả của từng request và **số bản ghi hợp lệ cuối cùng**. Có thể ghi tạm trạng thái chưa kết luận hoặc BLOCKED do thiếu khả năng quan sát, tùy quy trình nhóm.

### Bài tập 4 — Không có defect có nghĩa là đáp ứng nhu cầu?

TC-01–TC-09 đều PASS. Tuy nhiên, học viên dùng điện thoại với công cụ đọc màn hình không thể biết đăng ký thành công hay chưa. Hãy nêu nguyên tắc liên quan và đề xuất ca tiếp theo.

**Gợi ý tự đối chiếu:** Nguyên tắc 7 (và nguyên tắc 6). Cần thực thi TC-10, quan sát thông báo và mã xác nhận qua công cụ hỗ trợ, đối chiếu R6. Đồng thời trao đổi với nhóm sản phẩm/người dùng để xác nhận luồng thật sự giải quyết mục tiêu đăng ký lớp.

### Bài tập 5 — Làm mới một bộ kiểm thử

Suite chỉ có TC-01 và TC-02, chạy xanh ổn định trong nhiều tháng. Sau thay đổi, có báo lỗi học viên gửi lại request sau timeout bị tạo hai bản ghi. Hãy nêu kế hoạch ngắn và nguyên tắc áp dụng.

**Gợi ý tự đối chiếu:** Thu bằng chứng và xác định R5; thêm ca TC-06 cùng dữ liệu timeout/cùng request ID; chạy lại sau sửa và hồi quy TC-01, TC-02, TC-05. Nguyên tắc 5 nhắc phải cập nhật các tình huống thử; nguyên tắc 4 giúp tăng chú ý vùng có lỗi; nguyên tắc 1 nhắc không kết luận sản phẩm hết lỗi chỉ từ lần chạy xanh.

## 10. Checklist khi chuẩn bị và kết luận một ca kiểm thử

Trước khi chọn và chạy ca, tự kiểm tra:

- [ ] Tôi biết **nhu cầu/rủi ro** và **quy tắc** mà ca này kiểm tra.
- [ ] Tôi xác định được **đầu vào**, **tiền điều kiện**, **hành động** và **kết quả mong đợi**.
- [ ] Tôi chọn tình huống vì **giá trị biên**, phân hoạch, trạng thái, lịch sử lỗi hay tác động; không chỉ vì dễ chạy.
- [ ] Tôi có **oracle độc lập với đầu ra** của sản phẩm đang thử.
- [ ] Tôi biết phải quan sát tại **UI, API, dữ liệu lưu hay hành vi người dùng** để hỗ trợ kết luận.
- [ ] Tôi có dữ liệu, môi trường, phiên bản, đồng hồ và quyền truy cập cần thiết.
- [ ] Tôi phân biệt rõ **PASS/FAIL/BLOCKED/chưa kết luận** theo chất lượng bằng chứng.
- [ ] Tôi ghi nhận **khoảng trống chưa thử** và tránh tuyên bố “không có lỗi”.
- [ ] Tôi xem liệu bộ ca cần cập nhật vì rủi ro, mã nguồn, dữ liệu hoặc hành vi người dùng đã thay đổi.

## Ghi nhớ

**Nguyên tắc kiểm thử không chọn test case thay bạn; chúng giúp bạn giải thích vì sao chọn ca ấy và kết quả thực sự chứng minh điều gì.** Một ca tốt cần có mục tiêu, oracle, dữ liệu và điểm quan sát rõ ràng. Một kết luận tốt luôn có phạm vi, bằng chứng và giới hạn.

Khi thời gian hữu hạn, hãy ưu tiên những lỗi có hậu quả lớn, điều kiện biên và các điểm đã từng phát sinh vấn đề; đồng thời giữ liên hệ với nhu cầu người dùng. Đó là nền tảng để thiết kế kiểm thử, đánh giá bao phủ theo rủi ro và báo cáo chất lượng sản phẩm một cách có trách nhiệm.
