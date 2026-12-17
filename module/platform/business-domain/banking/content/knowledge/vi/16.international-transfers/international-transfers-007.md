# Khoản chuyển bị yêu cầu bổ sung thông tin

Trong chuyển tiền quốc tế, ngân hàng gửi hoặc ngân hàng trung gian có thể yêu cầu bổ sung thông tin sau khi đã tiếp nhận lệnh. Yêu cầu này thường được gọi là Request for Information (RFI), repair hoặc investigation tùy tuyến thanh toán và quy trình của từng ngân hàng. Giao dịch có thể đang được giữ để chờ thông tin về người gửi, người hưởng, mục đích thanh toán, nguồn tiền, hóa đơn hoặc dữ liệu còn thiếu trong thông điệp.

Yêu cầu bổ sung thông tin không đồng nghĩa giao dịch đã bị từ chối, đã bị hủy hoặc tiền đã được trả lại. Khoản chuyển có thể đã bị ghi Nợ tài khoản khách hàng và đã rời ngân hàng gửi; tiền đang nằm tại ngân hàng đại lý/trung gian hoặc đang chờ kiểm tra ở ngân hàng thụ hưởng. Ngân hàng phải tra cứu đúng trạng thái, xác định ai đang yêu cầu, cần thông tin gì, hạn phản hồi và tiền đang ở đâu trước khi quyết định bước tiếp theo.

Bài này tập trung vào khoản chuyển quốc tế bị yêu cầu bổ sung thông tin, từ lúc nhận RFI đến khi trả lời, tiếp tục thanh toán, bị từ chối hoặc được hoàn trả. Cần phân biệt yêu cầu sửa dữ liệu kỹ thuật, yêu cầu làm rõ nghiệp vụ và yêu cầu kiểm tra tuân thủ. Hồ sơ, thời hạn, quyền phê duyệt, phí, tỷ giá và cách hạch toán phải theo tuyến thanh toán, hợp đồng, chính sách ngân hàng và quy định áp dụng; ví dụ kế toán dưới đây chỉ là mô hình nghiệp vụ khái niệm.

## 1. Bản chất của yêu cầu bổ sung thông tin

### 1.1. Vì sao khoản chuyển bị yêu cầu làm rõ

Một khoản chuyển quốc tế đi qua nhiều tổ chức và hệ thống. Ngân hàng gửi, ngân hàng đại lý, ngân hàng trung gian, ngân hàng thụ hưởng hoặc đơn vị xử lý thanh toán có thể phát hiện thông tin thiếu, không nhất quán hoặc cần kiểm tra thêm. Các nguyên nhân thường gặp:

- Tên, địa chỉ hoặc thông tin định danh của người gửi/người hưởng thiếu hoặc không thống nhất giữa các trường.
- Số tài khoản, IBAN, mã ngân hàng, BIC/SWIFT hoặc thông tin định tuyến chưa đầy đủ hay không phù hợp với quốc gia/ngân hàng nhận.
- Nội dung chuyển tiền quá chung chung, không nêu được mục đích kinh tế hoặc không khớp với loại giao dịch.
- Thiếu hóa đơn, hợp đồng, chứng từ thương mại, chứng từ dịch vụ hoặc giấy tờ chứng minh quan hệ giữa các bên khi tuyến thanh toán yêu cầu.
- Số tiền, loại tiền, quốc gia, ngành nghề, tần suất hoặc bên liên quan cần được rà soát theo quy định kiểm soát của ngân hàng.
- Thông tin người hưởng trung gian, ngân hàng đại lý hoặc bên thụ hưởng cuối cùng không đủ để xác định luồng thanh toán.
- Có kết quả sàng lọc cần làm rõ danh tính, tên gần giống với đối tượng cảnh báo hoặc thông tin không nhất quán.
- Thông điệp thanh toán bị lỗi định dạng, thiếu trường bắt buộc hoặc có dữ liệu không thể xử lý tự động.

Không phải mọi yêu cầu đều xuất phát từ nghi ngờ vi phạm. Một số yêu cầu chỉ là sửa lỗi dữ liệu hoặc bổ sung trường thông tin theo quy tắc của ngân hàng nhận. Ngược lại, yêu cầu về mục đích, nguồn tiền hoặc chủ sở hữu hưởng lợi có thể liên quan đến kiểm tra tuân thủ và cần được xử lý theo thẩm quyền chuyên trách.

### 1.2. RFI không đồng nghĩa với từ chối

RFI là yêu cầu cung cấp thêm dữ liệu để bên xử lý có thể tiếp tục đánh giá. Trong thời gian chờ, giao dịch có thể ở trạng thái pending, on hold, repair hoặc investigation. Chỉ khi nhận được thông báo từ chối chính thức hoặc có quyết định chấm dứt theo quy trình mới chuyển sang trạng thái rejected/returned/cancelled tương ứng.

| Trạng thái | Ý nghĩa | Tác động nghiệp vụ thường gặp |
|---|---|---|
| `PENDING_INFO` | Đang chờ khách hàng/ngân hàng gửi bổ sung dữ liệu | Chưa có kết quả cuối; khoản tiền có thể đã bị giữ hoặc ghi Nợ |
| `UNDER_REVIEW` | Đã nhận thông tin, đang kiểm tra | Chưa được coi là chấp thuận; tiếp tục theo dõi khoản chuyển |
| `REPAIR_REQUIRED` | Dữ liệu thông điệp cần sửa theo quy tắc xử lý | Có thể cần sửa trường thông tin qua kênh được phép |
| `RELEASED` | Bên kiểm tra đã cho phép tiếp tục | Giao dịch quay lại luồng thanh toán; chưa chắc đã ghi Có người hưởng |
| `REJECTED` | Bên có thẩm quyền từ chối xử lý | Xử lý hoàn/return theo trạng thái tiền thực tế |
| `RETURN_PENDING` | Đang thực hiện trả tiền về ngân hàng gửi | Chưa tất toán nghĩa vụ hoàn trả cho đến khi nhận được giá trị |
| `RETURNED` | Tiền trả đã được nhận và đối soát | Có thể hoàn lại khách hàng sau khi xác định số tiền thực nhận và phí |
| `CANCEL_REQUESTED` | Đã gửi yêu cầu hủy/recall | Chưa chứng minh lệnh đã bị hủy hoặc tiền đã quay về |
| `COMPLETED` | Thanh toán hoàn tất theo bằng chứng của tuyến | Đối chiếu kết quả ngân hàng thụ hưởng và bút toán |

Các tên trạng thái trên là cách mô tả nghiệp vụ. Mỗi ngân hàng có thể dùng mã trạng thái khác; phải ánh xạ đúng ý nghĩa và không gộp trạng thái chờ thông tin với trạng thái từ chối.

### 1.3. Phân biệt RFI, repair, screening và recall

| Nghiệp vụ | Mục đích | Ví dụ |
|---|---|---|
| RFI | Xin thêm thông tin để đánh giá/tiếp tục giao dịch | Yêu cầu hóa đơn và mục đích thanh toán |
| Repair | Sửa dữ liệu thông điệp bị thiếu/sai định dạng | Bổ sung địa chỉ hoặc sửa mã ngân hàng theo quy tắc |
| AML/sanctions screening | Làm rõ cảnh báo về chủ thể/giao dịch | Yêu cầu thông tin nhận diện để phân biệt trùng tên |
| Recall/cancellation request | Đề nghị dừng hoặc thu hồi khoản đã gửi | Người gửi phát hiện nhập nhầm người hưởng |
| Return | Ngân hàng/tuyến trả tiền về | Ngân hàng nhận từ chối và phát lệnh hoàn trả |

RFI không tự động hủy lệnh. Recall không bảo đảm thu hồi thành công. Return chỉ được xác nhận khi tiền thực sự quay về và được đối soát. Một giao dịch có thể trải qua nhiều nghiệp vụ liên tiếp, nhưng mỗi nghiệp vụ phải có mã tham chiếu, trạng thái và bằng chứng riêng.

## 2. Các bên tham gia và nơi giữ khoản tiền

### 2.1. Các bên trong luồng chuyển tiền

Một khoản chuyển quốc tế có thể có:

- Người chuyển tiền/khách hàng của ngân hàng gửi.
- Ngân hàng gửi (ordering institution/bank).
- Một hoặc nhiều ngân hàng đại lý/trung gian (correspondent/intermediary banks).
- Ngân hàng thụ hưởng (beneficiary bank).
- Người hưởng cuối cùng.
- Đơn vị vận hành hệ thống thanh toán hoặc nhà cung cấp dịch vụ thanh toán có liên quan.

RFI có thể đến từ ngân hàng trung gian hoặc ngân hàng thụ hưởng. Ngân hàng gửi phải xác định chính xác tổ chức nào đang yêu cầu, thông tin cần trả lời qua kênh nào và bên nào đang kiểm soát khoản tiền. Không gửi tài liệu cho một địa chỉ email hoặc người liên hệ chưa được xác minh là kênh chính thức.

### 2.2. Xác định tiền đang ở đâu

Tại thời điểm nhận RFI, khoản tiền có thể ở một trong các trạng thái:

1. Ngân hàng gửi chưa trích tiền; lệnh đang chờ kiểm tra nội bộ hoặc đang giữ số tiền trong tài khoản khách hàng.
2. Ngân hàng gửi đã ghi Nợ khách hàng nhưng chưa phát lệnh thanh toán ra ngoài.
3. Ngân hàng gửi đã gửi lệnh và ghi nhận nghĩa vụ thanh toán; tiền đang chờ tại tài khoản thanh toán/correspondent của ngân hàng gửi.
4. Ngân hàng trung gian đã nhận tiền nhưng đang giữ để chờ thông tin.
5. Ngân hàng thụ hưởng đã nhận tiền nhưng chưa ghi Có tài khoản người hưởng.
6. Ngân hàng thụ hưởng đã ghi Có người hưởng; RFI có thể liên quan đến yêu cầu hậu kiểm hoặc tra soát.

Các trạng thái này có tác động khác nhau đến số dư và khả năng hoàn tiền. Ngân hàng gửi không thể hứa hoàn tiền ngay nếu tiền đã rời tài khoản Nostro và đang bị ngân hàng trung gian giữ. Cần lấy bằng chứng từ hệ thống thanh toán, sao kê correspondent, phản hồi đối tác và sổ kế toán.

### 2.3. Mốc thời gian cần lưu

| Mốc | Ý nghĩa |
|---|---|
| Khách hàng tạo lệnh | Thời điểm khách hàng đưa ra chỉ thị |
| Ngân hàng tiếp nhận/xác thực | Xác định ngân hàng đã nhận chỉ thị hợp lệ hay chưa |
| Đặt giữ hoặc ghi Nợ khách hàng | Xác định tiền đã bị chiếm dụng/giảm số dư ở thời điểm nào |
| Gửi thông điệp thanh toán | Thời điểm lệnh rời ngân hàng gửi |
| Ngân hàng trung gian nhận/ghi nợ Nostro | Theo dõi việc sử dụng tài sản thanh toán |
| RFI được phát hành/nhận | Bắt đầu thời hạn phản hồi theo yêu cầu |
| Ngân hàng gửi chuyển RFI cho khách hàng | Thời điểm khách hàng được thông báo |
| Nhận tài liệu bổ sung | Theo dõi phiên bản và thời điểm tiếp nhận |
| Gửi phản hồi cho bên yêu cầu | Bằng chứng ngân hàng đã trả lời |
| Release/reject/return/credit | Kết quả xử lý và thời điểm có hiệu lực |

Không dùng ngày khách hàng gửi tài liệu làm ngày phản hồi chính thức nếu ngân hàng chưa kiểm tra, phê duyệt và gửi tới bên yêu cầu.

## 3. Phân loại yêu cầu và xác định thông tin cần bổ sung

### 3.1. Thiếu dữ liệu người chuyển/người hưởng

Yêu cầu có thể liên quan đến tên pháp lý, địa chỉ, quốc gia cư trú/đăng ký, mã định danh, số tài khoản hoặc thông tin ngân hàng. Cần xác định trường nào thực sự thiếu và nguồn dữ liệu hợp lệ để bổ sung.

Không tự sửa tên hoặc địa chỉ dựa trên suy đoán. Nếu dữ liệu khách hàng tại ngân hàng gửi không khớp với thông điệp, cần xác minh hồ sơ khách hàng và quyền cập nhật. Nếu tên người hưởng do khách hàng nhập sai, yêu cầu khách hàng xác nhận thông tin từ nguồn đáng tin cậy và xử lý theo quy tắc sửa lệnh.

### 3.2. Thiếu mục đích thanh toán

Nội dung như “payment”, “services” hoặc “personal transfer” có thể không đủ chi tiết cho một số tuyến hoặc loại giao dịch. Bên xử lý có thể yêu cầu mô tả bản chất kinh tế, hàng hóa/dịch vụ, quan hệ giữa người gửi và người nhận hoặc lý do chuyển tiền.

Mục đích cần phản ánh giao dịch thực tế, ví dụ thanh toán hóa đơn dịch vụ, học phí, viện phí, tiền hàng, chuyển tiền hỗ trợ gia đình hoặc chuyển vốn theo căn cứ được phép. Không hướng dẫn khách hàng chọn một mục đích khác chỉ để vượt qua kiểm tra. Nếu mục đích thực tế không phù hợp với sản phẩm, quy định hoặc giấy phép, chuyển bộ phận có thẩm quyền xem xét.

### 3.3. Yêu cầu chứng từ thương mại/dịch vụ

Tùy bản chất giao dịch, tài liệu có thể gồm:

- Hóa đơn thương mại hoặc hóa đơn dịch vụ.
- Hợp đồng mua bán, hợp đồng dịch vụ hoặc đơn đặt hàng.
- Vận đơn, chứng từ giao nhận hoặc tài liệu chứng minh hàng hóa.
- Thông báo học phí, giấy báo viện phí, thư mời hoặc chứng từ chi phí.
- Hồ sơ đầu tư, vay, góp vốn hoặc thanh toán theo thỏa thuận.
- Tài liệu xác nhận quan hệ giữa người chuyển và người hưởng nếu cần.

Không yêu cầu toàn bộ danh mục cho mọi giao dịch. Chỉ yêu cầu tài liệu phù hợp với loại thanh toán, tuyến và nội dung RFI. Nếu chứng từ có dữ liệu của bên thứ ba, chỉ thu thập phần cần thiết và xử lý theo chính sách bảo mật.

### 3.4. Yêu cầu chứng minh nguồn tiền

Khi cần làm rõ nguồn tiền, tài liệu có thể gồm sao kê, bảng lương, hợp đồng bán tài sản, chứng từ kinh doanh, hồ sơ vay hoặc tài liệu khác phù hợp với hoàn cảnh khách hàng. Ngân hàng cần đánh giá tính hợp lý giữa nguồn tiền, hoạt động của khách hàng, số tiền và mục đích chuyển.

Không mặc định một loại chứng từ duy nhất chứng minh được mọi nguồn tiền. Nếu tài liệu không đầy đủ, mâu thuẫn hoặc có dấu hiệu bị sửa, chuyển kiểm tra chuyên trách. Không yêu cầu khách hàng cung cấp mật khẩu, mã OTP hoặc quyền truy cập tài khoản ngân hàng khác để chứng minh nguồn tiền.

### 3.5. Làm rõ người hưởng cuối cùng/chủ sở hữu hưởng lợi

Một giao dịch có thể có bên đặt hàng, bên thanh toán, bên nhận trung gian và người hưởng cuối cùng khác nhau. Nếu bên xử lý yêu cầu làm rõ, cần thu thập quan hệ giữa các bên, vai trò trong hợp đồng và lý do tiền được chuyển tới tài khoản cụ thể.

Với pháp nhân, có thể cần tên pháp lý, địa chỉ đăng ký, mã đăng ký doanh nghiệp hoặc thông tin chủ sở hữu hưởng lợi tùy quy định. Không mặc định người ký hợp đồng là chủ sở hữu hưởng lợi; cũng không yêu cầu dữ liệu cá nhân vượt quá căn cứ.

### 3.6. Làm rõ cảnh báo sàng lọc

Nếu RFI phát sinh từ kết quả sàng lọc tên gần giống, ngân hàng cần xác định dữ liệu nào được yêu cầu để phân biệt chủ thể: tên đầy đủ, ngày sinh, quốc gia, địa chỉ, mã định danh hoặc thông tin pháp nhân. Kết quả tên gần giống không tự động là kết luận trùng khớp; việc giải tỏa cảnh báo phải do bộ phận có thẩm quyền quyết định.

Không tiết lộ cho khách hàng nội dung cảnh báo mật hoặc thông tin thuộc diện hạn chế thông báo. Chỉ yêu cầu tài liệu và giải thích ở mức được phép. Nếu quy định cấm tiết lộ lý do, sử dụng nội dung thông báo đã được pháp chế/tuân thủ phê duyệt.

## 4. Nội dung yêu cầu và cách quản lý hồ sơ bổ sung

### 4.1. Ghi nhận chính xác câu hỏi của bên yêu cầu

Khi nhận RFI, nhân viên phải lưu nguyên nội dung hoặc bản diễn giải đã được xác thực, mã tham chiếu, bên yêu cầu, thời điểm, hạn phản hồi, ngôn ngữ và kênh trả lời. Cần phân tách:

- Trường thông tin cần bổ sung.
- Tài liệu chứng minh được yêu cầu.
- Câu hỏi cụ thể cần khách hàng trả lời.
- Yêu cầu sửa thông điệp hay chỉ bổ sung ngoài thông điệp.
- Hạn trả lời và hậu quả nếu không trả lời.
- Đầu mối/đơn vị tiếp nhận phản hồi.

Không gửi một câu hỏi chung như “vui lòng bổ sung hồ sơ” nếu bên yêu cầu đã nêu rõ trường thiếu. Khách hàng cần biết tài liệu nào được yêu cầu, định dạng/chất lượng cần thiết và hạn cuối.

### 4.2. Lập danh mục hồ sơ theo từng yêu cầu

Mỗi RFI có checklist riêng để theo dõi đủ/thiếu, phiên bản, nguồn và kết quả kiểm tra:

| Trường theo dõi | Nội dung |
|---|---|
| Mã RFI | Tham chiếu yêu cầu từ ngân hàng trung gian/thụ hưởng |
| Câu hỏi | Nội dung cần làm rõ theo từng mục |
| Tài liệu cần có | Tên tài liệu và yêu cầu về thời kỳ/phạm vi |
| Nguồn tài liệu | Khách hàng, hệ thống hồ sơ, đơn vị kinh doanh hoặc đối tác |
| Thời điểm nhận | Ngày giờ tiếp nhận từng tài liệu |
| Phiên bản | Tên file, số phiên bản, ngày phát hành và người cung cấp |
| Kết quả kiểm tra | Đủ, thiếu, không đọc được, hết hiệu lực, mâu thuẫn hoặc cần xác minh |
| Người kiểm tra/phê duyệt | Đơn vị và người chịu trách nhiệm |
| Hành động | Gửi bổ sung, yêu cầu sửa, chuyển tuân thủ, trả lời đối tác hoặc từ chối |

Không thay thế tài liệu cũ bằng file mới mà không lưu lịch sử. Nếu khách hàng gửi bản sửa, cần xác định điểm thay đổi và lý do.

### 4.3. Kiểm tra tính nhất quán

Thông tin bổ sung phải được so sánh với lệnh gốc, hồ sơ khách hàng, chứng từ và các bên liên quan. Ví dụ tên trên hóa đơn khác tên người hưởng có thể do người bán sử dụng pháp nhân thu hộ; ngân hàng cần có tài liệu chứng minh quan hệ. Không tự kết luận chỉ dựa trên một tên gần giống.

Các điểm thường cần đối chiếu:

- Người gửi, người hưởng, người mua, người bán và bên ký hợp đồng.
- Số tiền, loại tiền, điều khoản thanh toán và số hóa đơn.
- Ngày chứng từ, kỳ dịch vụ, hàng hóa và nội dung lệnh.
- Nguồn tiền, hoạt động kinh doanh và mục đích chuyển.
- Quốc gia, ngân hàng trung gian, tuyến thanh toán và loại tiền.
- Các lần chuyển trước có liên quan, nếu được phép sử dụng để đánh giá.

Nếu có mâu thuẫn, nêu rõ trường nào không nhất quán và yêu cầu giải thích/chứng từ bổ sung. Không tự điều chỉnh dữ liệu giao dịch để khớp với chứng từ.

### 4.4. Bảo vệ dữ liệu và kênh nhận hồ sơ

Khách hàng cần gửi hồ sơ qua kênh bảo mật do ngân hàng chỉ định. Nhân viên phải xác minh người gửi tài liệu và quyền cung cấp. Không yêu cầu khách hàng gửi giấy tờ tùy thân, sao kê hoặc hợp đồng qua tài khoản cá nhân, ứng dụng nhắn tin không được phép hoặc email không bảo mật.

Chỉ truy cập hồ sơ theo vai trò. Khi chuyển tài liệu cho ngân hàng đại lý/đối tác, chỉ gửi trường cần thiết theo yêu cầu và thỏa thuận chia sẻ dữ liệu. Việc lưu giữ, che dữ liệu, mã hóa và thời hạn xóa phải theo chính sách ngân hàng và quy định áp dụng.

## 5. Luồng xử lý từ lúc nhận RFI đến khi có kết quả

### 5.1. Tiếp nhận và xác thực yêu cầu

Ngân hàng gửi xác minh RFI đến từ đúng ngân hàng trung gian, ngân hàng thụ hưởng hoặc đơn vị xử lý có quyền yêu cầu. Kiểm tra mã tham chiếu giao dịch, số tiền, loại tiền, người hưởng, ngày chuyển và nội dung. Nếu yêu cầu không khớp giao dịch hoặc đến từ kênh không xác thực, không gửi hồ sơ khách hàng; chuyển đầu mối vận hành/tuân thủ xác minh.

### 5.2. Tra cứu trạng thái thanh toán và tiền

Trước khi liên hệ khách hàng, tra cứu lệnh gốc và xác định:

- Lệnh đã được xác thực và phê duyệt chưa.
- Tài khoản nguồn đã bị giữ hay ghi Nợ chưa.
- Thông điệp đã gửi tới ngân hàng trung gian chưa.
- Tiền đã rời Nostro hoặc đã được ngân hàng trung gian ghi nhận chưa.
- Bên nào đang giữ tiền và có thể tiếp tục xử lý sau khi nhận thông tin.
- Có lệnh sửa đổi, hủy, recall hoặc return nào đang chạy không.

Thông tin này quyết định cách tư vấn cho khách hàng. Nếu tiền đã ghi Nợ và đang bị giữ ở correspondent, không nói rằng tiền vẫn nằm nguyên trong tài khoản nguồn. Nếu chỉ mới đặt hold, không thông báo rằng khoản tiền đã thanh toán ra nước ngoài.

### 5.3. Phân loại và giao trách nhiệm

RFI cần được phân loại theo nghiệp vụ: sửa dữ liệu, bổ sung mục đích/chứng từ, xác minh nguồn tiền, làm rõ người hưởng, screening hoặc điều tra giao dịch. Giao đúng đơn vị xử lý, chẳng hạn vận hành thanh toán quốc tế, quan hệ khách hàng, tuân thủ, AML, pháp chế hoặc ngoại hối.

Mỗi yêu cầu có một đầu mối chịu trách nhiệm tổng hợp và theo dõi thời hạn. Bộ phận kinh doanh không tự kết luận giải tỏa cảnh báo tuân thủ; bộ phận vận hành không tự thay đổi nội dung thương mại nếu chưa có căn cứ.

### 5.4. Thông báo khách hàng

Thông báo cần nêu rõ:

- Giao dịch nào đang cần bổ sung thông tin, dùng mã tham chiếu dễ tra cứu.
- Trạng thái hiện tại ở mức được phép tiết lộ.
- Thông tin/tài liệu cần cung cấp cụ thể.
- Hạn ngân hàng cần nhận hồ sơ và hạn phản hồi tới đối tác nếu có thể công bố.
- Kênh gửi tài liệu an toàn và cách liên hệ hỗ trợ.
- Hệ quả có thể xảy ra nếu không có thông tin, ví dụ tiếp tục bị giữ, bị từ chối hoặc hoàn trả theo quy tắc.

Không cam kết chắc chắn tiền sẽ được chuyển ngay sau khi nộp tài liệu. Bên yêu cầu có thể cần thời gian kiểm tra hoặc yêu cầu thêm thông tin.

### 5.5. Kiểm tra, phê duyệt và gửi phản hồi

Khi nhận đủ hồ sơ, ngân hàng kiểm tra tính đầy đủ, hợp lệ và nhất quán. Nếu cần sửa thông điệp, phải xác định trường nào được phép sửa, ai có quyền phê duyệt và liệu có cần khách hàng xác nhận lại nội dung thanh toán. Nếu tài liệu có dấu hiệu giả mạo, mâu thuẫn hoặc làm phát sinh rủi ro, chuyển tuân thủ/pháp chế trước khi phản hồi.

Phản hồi gửi đối tác phải trả lời đúng câu hỏi, đính kèm tài liệu phù hợp, tham chiếu đúng RFI và lưu bằng chứng gửi/nhận. Không gửi toàn bộ hồ sơ khách hàng nếu chỉ cần một phần. Nếu chưa đủ thông tin, có thể gửi phản hồi một phần hoặc xin gia hạn nếu quy tắc kênh cho phép; không đánh dấu hoàn tất RFI khi còn mục chưa trả lời.

### 5.6. Theo dõi kết quả sau phản hồi

Sau khi gửi, theo dõi xác nhận nhận hồ sơ, kết quả kiểm tra và trạng thái giao dịch. Kết quả có thể là release, yêu cầu thêm, reject, return hoặc không phản hồi. Nếu được release, giao dịch quay lại luồng thanh toán; ngân hàng vẫn phải chờ bằng chứng ghi Có/hoàn tất theo kênh. Nếu bị từ chối, xử lý tiền theo trạng thái thực tế và thông báo khách hàng trong phạm vi được phép.

## 6. Hạn phản hồi và xử lý khi khách hàng chưa cung cấp đủ

### 6.1. Hạn của đối tác và hạn nội bộ

RFI có thể có hạn trả lời do ngân hàng trung gian hoặc quy tắc thanh toán quy định. Ngân hàng gửi cần đặt hạn nội bộ sớm hơn để có thời gian liên hệ khách hàng, kiểm tra và phê duyệt. Hạn nội bộ không được vượt quá hạn đối tác.

Lưu riêng:

- Thời điểm RFI được phát hành và ngân hàng gửi nhận.
- Hạn cuối đối tác yêu cầu phản hồi.
- Hạn ngân hàng gửi yêu cầu khách hàng nộp tài liệu.
- Thời gian dự phòng để kiểm tra và phê duyệt.
- Hạn gia hạn được đối tác chấp thuận (nếu có).

Không tự đặt một số ngày cố định cho mọi RFI. Thời hạn phụ thuộc kênh, quốc gia, loại yêu cầu, hợp đồng và thông báo của bên yêu cầu.

### 6.2. Khách hàng phản hồi một phần

Nếu khách hàng chỉ cung cấp một số tài liệu, cập nhật checklist theo từng mục. Đánh giá phần đã nhận có đủ để trả lời một phần hay không. Không đánh dấu hoàn tất chỉ vì đã nhận được một file.

Nếu tài liệu chưa đủ, yêu cầu cụ thể phần còn thiếu, giải thích định dạng hoặc nội dung cần làm rõ. Nếu hạn gần đến, chuyển cấp quản lý để quyết định xin gia hạn, gửi phản hồi một phần hoặc xử lý theo chính sách.

### 6.3. Khách hàng không phản hồi

Nếu không nhận được hồ sơ đúng hạn, ngân hàng đánh giá các lựa chọn được phép: tiếp tục giữ giao dịch, yêu cầu gia hạn, từ chối hoặc đề nghị return. Không tự động giải phóng hold/hoàn tiền nếu lệnh và tiền vẫn đang ở ngân hàng trung gian. Cũng không giữ vô thời hạn mà không có trạng thái, người phụ trách và mốc rà soát.

Thông báo khách hàng cần nêu hậu quả theo đúng điều khoản và quy định, tránh khẳng định chắc chắn một kết quả mà ngân hàng chưa kiểm soát.

### 6.4. Tài liệu không hợp lệ hoặc mâu thuẫn

Tài liệu không đọc được, thiếu trang, hết hiệu lực, không khớp số tiền/người hưởng hoặc có dấu hiệu chỉnh sửa phải được ghi nhận rõ. Yêu cầu bản thay thế hoặc giải thích. Nếu có dấu hiệu giả mạo, chuyển bộ phận có thẩm quyền; không tự sửa tài liệu hoặc tiếp tục xử lý chỉ để đáp ứng deadline.

### 6.5. Gia hạn và nhiều vòng RFI

Một giao dịch có thể nhận nhiều vòng câu hỏi. Mỗi vòng cần có mã/phiên bản, ngày nhận, mục bổ sung, hạn trả lời và liên kết với RFI trước. Khi đối tác gia hạn, lưu xác nhận và hạn mới. Không xóa deadline cũ; cần giữ lịch sử để giải thích vì sao giao dịch còn pending.

## 7. Tác động đến số dư, khoản giữ và hạn mức

### 7.1. Trường hợp chưa ghi Nợ khách hàng

Ngân hàng có thể đặt giữ tiền khi lệnh được chấp nhận nhưng chưa gửi thanh toán. Nếu sau đó phát sinh RFI trước khi tiền rời ngân hàng, số dư sổ cái có thể chưa thay đổi nhưng số dư khả dụng đã giảm theo khoản giữ.

Ví dụ tài khoản A có số dư sổ cái 100.000.000 VND. Ngân hàng giữ 30.000.000 VND cho lệnh chuyển quốc tế, chưa ghi Nợ:

| Chỉ tiêu | Trước lệnh | Khi chờ bổ sung thông tin |
|---|---:|---:|
| Số dư sổ cái | 100.000.000 VND | 100.000.000 VND |
| Hold chuyển quốc tế | 0 VND | 30.000.000 VND |
| Số dư khả dụng | 100.000.000 VND | 70.000.000 VND |

Trong thời gian chờ, không được để khách hàng sử dụng lại 30.000.000 VND nếu hold còn hiệu lực. Nếu lệnh bị hủy hợp lệ và chưa phát sinh thanh toán, giải phóng hold đúng một lần.

### 7.2. Trường hợp đã ghi Nợ và gửi thanh toán

Nếu ngân hàng đã ghi Nợ tài khoản khách hàng và gửi lệnh, RFI không tự động ghi Có lại nguồn. Khoản tiền có thể đã được thanh toán qua tài khoản Nostro hoặc đang bị ngân hàng trung gian giữ. Số dư khách hàng vẫn giảm cho đến khi có căn cứ hoàn trả và tiền thực tế quay về theo quy tắc.

Ví dụ A chuyển 30.000.000 VND quy đổi sang ngoại tệ. Ngân hàng đã ghi Nợ A, phát sinh phí và chuyển tiền qua ngân hàng đại lý. Sau đó ngân hàng đại lý yêu cầu bổ sung hợp đồng. Trong khi chờ:

- Không ghi Nợ A lần thứ hai.
- Không ghi Có lại A chỉ vì giao dịch đang bị giữ.
- Theo dõi tiền/giá trị ở Nostro, clearing hoặc trạng thái thanh toán liên quan.
- Ghi nhận phí và tỷ giá theo giao dịch gốc; không tự thu thêm phí chuyển tiền khi chỉ gửi bổ sung thông tin.
- Chỉ hoàn tiền khi có return/settlement về và xác định số tiền thực nhận.

### 7.3. Khi RFI được giải quyết và thanh toán tiếp

Nếu đối tác chấp nhận thông tin và release khoản chuyển, ngân hàng tiếp tục theo dõi giao dịch gốc. Việc release không tạo một lệnh mới và không ghi Nợ khách hàng lần nữa. Cần xác định tiền đã rời Nostro hay chưa, phí/tỷ giá có thay đổi không và trạng thái cuối của người hưởng.

### 7.4. Khi giao dịch bị từ chối và trả tiền

Nếu đối tác từ chối và tiền được trả về, ngân hàng đối chiếu số tiền nhận lại, loại tiền, phí correspondent, chênh lệch tỷ giá và các khoản khấu trừ được phép. Chỉ sau khi xác nhận giá trị đã về và được ghi nhận, ngân hàng mới hoàn lại khách hàng theo điều khoản và chính sách. Không hoàn trước trên giả định tiền chắc chắn sẽ quay về nếu chưa có căn cứ cấp tín dụng/ứng trước riêng.

### 7.5. Hạn mức và phong tỏa

Khoản chuyển đang chờ RFI có thể tiếp tục chiếm dụng hạn mức giao dịch/ngày hoặc hạn mức ngoại tệ theo chính sách. Nếu lệnh bị hủy hoặc trả lại, hạn mức được giải phóng theo mốc quy định. Nếu tiền đã ghi Nợ, không được vừa giảm số dư vừa giữ một khoản hold tương ứng làm giảm khả dụng hai lần.

Nếu tài khoản bị phong tỏa hoặc có hạn chế khác trong lúc giao dịch đang pending, ngân hàng cần xác định thời điểm hiệu lực và phạm vi lệnh. Không tự giải phóng tiền đang bị hạn chế để hoàn giao dịch nếu chưa có căn cứ. Cũng không sử dụng phần tiền đã dành cho lệnh khác để thực hiện giao dịch mới.

## 8. Ngoại hối, phí và số tiền khách hàng nhận

### 8.1. Phân biệt số tiền nguồn, số tiền chuyển và số tiền nhận

Chuyển tiền quốc tế có thể có ba giá trị khác nhau:

- Số tiền khách hàng bị ghi Nợ bằng đồng tiền tài khoản nguồn.
- Số tiền thanh toán bằng đồng tiền lệnh chuyển.
- Số tiền người hưởng thực nhận sau phí trung gian, phí ngân hàng nhận hoặc chuyển đổi ngoại tệ (nếu có).

RFI không làm thay đổi tự động các giá trị này. Nếu đối tác yêu cầu sửa số tiền, loại tiền hoặc người hưởng, cần xác định đó là sửa đổi lệnh gốc hay hủy và lập lệnh mới. Khách hàng phải xác nhận lại khi thay đổi ảnh hưởng nghĩa vụ tài chính hoặc nội dung chỉ thị.

### 8.2. Tỷ giá và thời hạn báo giá

Nếu ngân hàng đã bán ngoại tệ cho khách hàng hoặc khóa tỷ giá khi nhận lệnh, phải xác định báo giá còn hiệu lực trong thời gian RFI hay không. Một số sản phẩm giữ tỷ giá trong khoảng thời gian nhất định; nếu việc chờ kéo dài, điều khoản có thể quy định tỷ giá được cố định, điều chỉnh hoặc hủy giao dịch ngoại hối.

Không tự đổi tỷ giá giữa chừng mà không có căn cứ và thông báo. Nếu cần báo giá mới, xác định số tiền ngoại tệ, số tiền VND, chênh lệch, phí và yêu cầu khách hàng xác nhận lại. Nếu tiền đã được thanh toán ra ngoài, thay đổi tỷ giá có thể phát sinh rủi ro ngoại hối cho ngân hàng và không thể xử lý như một lệnh chưa thực hiện.

### 8.3. Phí OUR/SHA/BEN và phí bổ sung

Phân bổ phí theo lựa chọn OUR/SHA/BEN (hoặc quy tắc tương đương) ảnh hưởng số tiền khách hàng chịu và số tiền người hưởng nhận. Khi RFI kéo dài hoặc giao dịch bị trả, ngân hàng phải xác định phí nào đã phát sinh, phí nào được hoàn, phí correspondent nào đã bị khấu trừ và phí nào được phép thu thêm.

Không thu lại phí chuyển tiền chỉ vì ngân hàng gửi thêm thông tin cho cùng một lệnh. Nếu khách hàng hủy và lập lệnh mới, phí của lệnh mới áp dụng theo biểu phí và thỏa thuận. Phí phát sinh từ ngân hàng trung gian cần có căn cứ từ sao kê/điện báo và được xử lý đúng điều khoản.

### 8.4. Ví dụ số tiền hoàn trả

Giả sử khách hàng bị ghi Nợ 1.000 USD cho lệnh chuyển. Sau khi bị từ chối, ngân hàng nhận lại 985 USD do ngân hàng trung gian khấu trừ 15 USD theo quy tắc phí. Tỷ giá mua lại/ghi Có quy định tại ngày nhận tiền là 25.000 VND/USD. Số tiền quy đổi trước phí khác là 24.625.000 VND.

Ngân hàng phải xác định ai chịu 15 USD và cách áp dụng tỷ giá theo hợp đồng. Không tự động hoàn đủ số VND ban đầu nếu khoản hoàn bằng USD và tỷ giá thay đổi; cũng không tự khấu trừ phí nếu điều khoản yêu cầu ngân hàng chịu. Sao kê Nostro, thông tin return và chính sách phí là căn cứ đối chiếu.

## 9. Bút toán kế toán theo từng giai đoạn

### 9.1. Chỉ đặt giữ tiền

Nếu ngân hàng chỉ giữ tiền mà chưa ghi Nợ sổ cái, số dư tiền gửi khách hàng không thay đổi. Hold được theo dõi ở sổ phụ khoản giữ hoặc cơ chế quản lý khả dụng. Không tạo bút toán giảm tiền gửi chỉ để phản ánh trạng thái RFI.

### 9.2. Ghi Nợ khách hàng và chuyển vào tài khoản thanh toán

Khi ngân hàng ghi Nợ tài khoản khách hàng và đưa tiền vào luồng thanh toán, bút toán khái niệm có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 30.000.000 VND | |
| Tài khoản thanh toán quốc tế/clearing phải trả | | 30.000.000 VND |

Khi thực hiện thanh toán qua ngân hàng đại lý, tùy cách hạch toán, ngân hàng có thể ghi giảm tài sản Nostro và tất toán tài khoản clearing. Ví dụ khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Clearing phải trả cho giao dịch | 30.000.000 VND | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 30.000.000 VND |

Thực tế có thể dùng nhiều tài khoản trung gian, ngoại tệ và bút toán quy đổi. Điều quan trọng là không coi RFI là lý do để tự ghi Có lại khách hàng khi tiền chưa quay về.

### 9.3. RFI phát sinh sau khi đã gửi thanh toán

Khi ngân hàng trung gian giữ tiền để chờ thông tin, ngân hàng gửi theo dõi giao dịch theo mã thanh toán và đối chiếu Nostro/correspondent. Nếu tiền đã bị ghi nợ khỏi Nostro, không có bút toán đảo chỉ vì nhận RFI. Nếu sao kê cho thấy tiền chưa bị trích và vẫn nằm ở tài khoản ngân hàng gửi, xử lý theo trạng thái thực tế.

Nếu khoản tiền đang ở tài khoản suspense/clearing của ngân hàng trung gian, ngân hàng gửi không được tự ghi nhận một tài sản hoặc khoản phải thu mới nếu chưa có bằng chứng và chính sách kế toán. Cần đối chiếu sao kê, thông báo đối tác và tài khoản tương ứng.

### 9.4. Khi nhận tiền trả về

Khi ngân hàng nhận được tiền hoàn trả, ghi nhận tài sản thanh toán tăng và tất toán khoản phải thu/clearing/return đang theo dõi theo đúng cấu trúc tài khoản. Sau đó hoàn tiền khách hàng theo tỷ giá và phí áp dụng.

Nếu hoàn cho khách hàng bằng VND, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Khoản phải trả/clearing hoàn tiền khách hàng | Số tiền hoàn theo giá trị được xác nhận | |
| Tiền gửi phải trả khách hàng | | Số tiền thực ghi Có |

Phí correspondent, chênh lệch tỷ giá hoặc khoản giữ lại được hạch toán riêng theo căn cứ. Không gộp chênh lệch vào số tiền gốc mà không giải thích.

### 9.5. Phí và chênh lệch tỷ giá

Phí đã thu, phí đã trả cho correspondent và chênh lệch tỷ giá cần được ghi nhận theo chính sách. Khi hoàn trả, phải xác định phần phí hoàn được, phần phí không hoàn được và phần tổn thất tỷ giá. Không tự kết chuyển phần chênh lệch thành thu nhập hoặc chi phí nếu chưa xác định bản chất.

## 10. Sửa thông tin, hủy lệnh và lập lệnh mới

### 10.1. Bổ sung thông tin nhưng giữ nguyên lệnh gốc

Nếu RFI chỉ yêu cầu thêm địa chỉ, mục đích hoặc chứng từ mà không thay đổi chỉ thị thanh toán, ngân hàng có thể gửi bổ sung thông tin gắn với cùng mã tham chiếu. Không tạo lệnh mới và không ghi Nợ lại. Cần lưu nội dung đã gửi, người phê duyệt và xác nhận đối tác.

### 10.2. Sửa trường thông tin trên thông điệp

Nếu cần sửa tên, địa chỉ, tài khoản hoặc thông tin định tuyến, phải xác định quy tắc thanh toán có cho phép amendment/repair hay yêu cầu hủy và lập lệnh mới. Việc sửa phải có chỉ thị hoặc xác nhận của khách hàng khi ảnh hưởng người hưởng, số tiền, loại tiền hoặc bản chất thanh toán.

Không sửa người hưởng cuối cùng hoặc số tài khoản chỉ dựa trên yêu cầu của một bên trung gian nếu không có chỉ thị hợp lệ. Nếu nội dung sửa làm thay đổi người nhận hoặc số tiền, đánh giá lại xác thực, hạn mức, sàng lọc và phí.

### 10.3. Hủy hoặc recall

Nếu khách hàng yêu cầu hủy trong lúc RFI đang xử lý, ngân hàng kiểm tra giao dịch có còn khả năng dừng hay không. Gửi yêu cầu cancel/recall không đồng nghĩa lệnh đã bị hủy. Tiền có thể vẫn đang ở ngân hàng trung gian hoặc đã được ghi Có người hưởng.

Ngân hàng phải chờ xác nhận từ bên xử lý, theo dõi việc trả tiền và chỉ hoàn khách hàng sau khi tiền về hoặc có cơ chế ứng trước được phê duyệt riêng. Không tạo một lệnh chuyển mới thay thế khi lệnh cũ chưa rõ trạng thái, vì có thể dẫn tới hai lần thanh toán.

### 10.4. Lập lệnh mới sau khi lệnh cũ đã bị trả

Nếu lệnh gốc đã được return và tiền đã về, khách hàng có thể lập lệnh mới với thông tin đã sửa. Lệnh mới phải có mã mới, được xác thực/phê duyệt lại, kiểm tra hạn mức và tỷ giá, đồng thời liên kết với lệnh cũ để giải thích lý do chuyển lại.

Không dùng lại mã lệnh cũ cho một chỉ thị mới. Không xóa lệnh gốc bị trả; lịch sử phải thể hiện lệnh cũ, RFI, kết quả từ chối/return và lệnh mới.

## 11. Phân biệt retry cùng lệnh và hai lệnh độc lập

### 11.1. Gửi lại cùng lệnh do timeout

Khi khách hàng hoặc ngân hàng gửi không nhận được phản hồi, cùng một lệnh có thể được gửi lại. Nếu cùng mã lệnh/transaction reference và cùng dữ liệu thanh toán, đây là retry của một giao dịch. Ngân hàng phải tra cứu trạng thái gốc và trả kết quả hiện tại.

Retry không được:

- Ghi Nợ tài khoản khách hàng lần thứ hai.
- Đặt thêm hold cho cùng số tiền.
- Tạo thêm thông điệp thanh toán độc lập ra hệ thống quốc tế.
- Thu phí chuyển tiền lần thứ hai.
- Tạo một RFI mới tách rời mà không liên kết với giao dịch gốc.
- Làm mới tỷ giá hoặc ngày giá trị một cách âm thầm.

Nếu cùng mã nhưng số tiền, loại tiền, người hưởng hoặc ngân hàng nhận khác, phải báo xung đột và tra soát. Không dùng bản tin đến sau để ghi đè lệnh gốc đã xác thực.

### 11.2. Hai lệnh độc lập cùng tài khoản nguồn

Hai lệnh có mã riêng, được khách hàng lập và xác thực độc lập, là hai giao dịch khác nhau dù cùng người hưởng, cùng số tiền và cùng thời điểm. Nếu mỗi lệnh 1.000 USD và tài khoản nguồn đủ tiền/hạn mức, ngân hàng có thể xử lý cả hai. Mỗi lệnh phải có kiểm tra riêng, hold riêng, phí theo biểu phí và mã tham chiếu riêng.

Nếu chỉ lệnh thứ nhất bị RFI, lệnh thứ hai vẫn được xử lý theo trạng thái riêng nếu không có cảnh báo/hạn chế áp dụng chung cho khách hàng hoặc giao dịch. Không tự động dừng cả hai chỉ vì một lệnh cần bổ sung thông tin, trừ khi chính sách tuân thủ yêu cầu.

### 11.3. Bảng phân biệt

| Trường hợp | Nhận diện | Cách xử lý |
|---|---|---|
| Cùng mã lệnh, cùng dữ liệu, gửi lại | Một giao dịch gốc | Tra cứu trạng thái; không ghi Nợ, hold, phí hoặc gửi thanh toán lần hai |
| Cùng mã nhưng nội dung thay đổi | Xung đột dữ liệu | Dừng xử lý tự động; xác minh amendment hợp lệ hoặc yêu cầu mã mới |
| Hai mã riêng, hai chỉ thị độc lập | Hai giao dịch | Kiểm tra số dư/hạn mức và xử lý riêng từng lệnh |
| Một lệnh bị RFI, lệnh kia không có RFI | Hai trạng thái riêng | Chỉ giữ lệnh bị yêu cầu, trừ khi có căn cứ áp dụng chung |
| Lệnh cũ bị return, khách hàng lập lệnh mới | Lệnh mới sau kết quả cuối | Mã mới, xác thực lại và liên kết với lệnh cũ |
| Chỉ gửi lại câu trả lời RFI | Một phản hồi bổ sung | Dùng cùng mã RFI/giao dịch; không tạo lệnh thanh toán mới |

### 11.4. Ví dụ hai lệnh hợp lệ

Tài khoản A có đủ số dư khả dụng để chuyển 2.000 USD và đáp ứng hạn mức. Khách hàng lập hai lệnh độc lập tới cùng người hưởng, mỗi lệnh 1.000 USD, với hai mã khác nhau. Ngân hàng gửi cả hai. Ngân hàng trung gian yêu cầu bổ sung hóa đơn cho lệnh thứ nhất; lệnh thứ hai đã được chuyển tiếp bình thường.

Ngân hàng phải giữ trạng thái `PENDING_INFO` riêng cho lệnh thứ nhất. Lệnh thứ hai được đối soát theo mã riêng và có thể hoàn tất nếu đáp ứng mọi kiểm soát. Không gộp hai lệnh thành một khoản 2.000 USD và không dùng chứng từ của lệnh thứ nhất cho lệnh thứ hai nếu chứng từ không bao phủ cả hai giao dịch.

## 12. Ngoại lệ và quyết định xử lý

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| RFI không khớp mã giao dịch | Gửi nhầm hồ sơ cho giao dịch khác | Xác minh mã tham chiếu và bên yêu cầu; chưa gửi dữ liệu khách hàng |
| Yêu cầu đến từ email/đầu mối chưa xác thực | Rò rỉ dữ liệu hoặc lừa đảo | Xác minh qua kênh chính thức trước khi phản hồi |
| Khách hàng gửi tài liệu thiếu trang | Phản hồi không đủ nội dung | Yêu cầu bổ sung phần thiếu, giữ checklist và deadline |
| Chứng từ có số tiền khác lệnh | Không chứng minh được giao dịch | Yêu cầu giải thích/chứng từ bổ sung; không tự sửa số tiền |
| Người ký hợp đồng khác người hưởng | Không rõ quan hệ các bên | Yêu cầu tài liệu chứng minh vai trò/ủy quyền/thu hộ nếu phù hợp |
| Nguồn tiền không phù hợp hồ sơ | Rủi ro tuân thủ | Chuyển kiểm tra chuyên trách; không tự kết luận hoặc bỏ qua |
| Kết quả screening gần trùng | Có thể là false positive hoặc trùng thực | Thu thập dữ liệu phân biệt và chờ phê duyệt của đơn vị có thẩm quyền |
| Khách hàng không phản hồi đúng hạn | Giao dịch bị treo hoặc đối tác trả lại | Xin gia hạn nếu được phép hoặc xử lý theo quy tắc; không tự ghi Có lại nguồn |
| Đối tác yêu cầu thêm nhiều vòng | Kéo dài thời gian và tăng chi phí | Quản lý từng vòng, hạn và người phụ trách; đánh giá tính cần thiết |
| Đối tác release nhưng chưa có xác nhận thanh toán | Báo hoàn tất sai | Theo dõi trạng thái settlement và xác nhận ngân hàng nhận |
| Đối tác từ chối nhưng tiền chưa về | Hoàn tiền sớm làm phát sinh rủi ro | Theo dõi return; chỉ hoàn khi có căn cứ tiền đã về hoặc ứng trước được duyệt |
| Recall đang chờ nhưng khách hàng lập lệnh mới | Có nguy cơ chuyển hai lần | Cảnh báo trạng thái lệnh cũ; xác nhận chỉ thị mới và kiểm soát tổng số tiền |
| Tỷ giá hết hiệu lực trong thời gian RFI | Sai số tiền khách hàng chịu | Áp dụng điều khoản báo giá; xin xác nhận lại nếu cần |
| Phí trung gian bị khấu trừ | Số tiền trả về thấp hơn số tiền đi | Đối chiếu sao kê và điều khoản phân bổ phí |
| Giao dịch đã ghi Có người hưởng | Không thể tự thu hồi | Gửi recall/tra soát theo quy tắc; không ghi Nợ tài khoản người hưởng trái căn cứ |

### 12.1. Khi yêu cầu bổ sung làm thay đổi bản chất giao dịch

Nếu tài liệu cho thấy mục đích thực tế khác với nội dung lệnh, người hưởng khác với bên trong hợp đồng hoặc nguồn tiền không phù hợp, ngân hàng phải đánh giá lại toàn bộ chỉ thị. Không chỉ bổ sung câu chữ để thông điệp “được thông qua”. Có thể cần khách hàng lập lệnh mới, hủy lệnh cũ hoặc từ chối theo quyết định có thẩm quyền.

### 12.2. Khi khách hàng yêu cầu thay người hưởng

Thay người hưởng là thay đổi trọng yếu, không phải chỉ bổ sung thông tin. Ngân hàng phải xác định có thể amendment theo tuyến hay cần hủy và lập lệnh mới. Cần xác thực lại khách hàng, kiểm tra người hưởng mới, sàng lọc, hạn mức, mục đích, phí và tỷ giá. Không chuyển tiền sang người khác dựa trên email không xác thực.

### 12.3. Khi đối tác không trả lời sau khi nhận hồ sơ

Nếu ngân hàng đã gửi tài liệu nhưng không nhận phản hồi, theo dõi xác nhận giao nhận, liên hệ đầu mối chính thức và tra cứu trạng thái thanh toán. Không gửi lặp tài liệu nhạy cảm vô hạn; nếu phải gửi lại, liên kết cùng mã RFI và kiểm soát phiên bản. Escalate theo hạn đã thống nhất.

## 13. Đối soát cuối ngày và khoản chưa rõ kết quả

### 13.1. Các nguồn cần đối chiếu

Đối soát một khoản chuyển đang RFI cần liên kết:

- Lệnh gốc và dữ liệu xác thực/phê duyệt của khách hàng.
- Bản ghi hold hoặc bút toán ghi Nợ tài khoản nguồn.
- Thông điệp thanh toán và mã tham chiếu quốc tế.
- Nhật ký gửi/nhận RFI, nội dung yêu cầu và các lần phản hồi.
- Sao kê Nostro/correspondent và dữ liệu clearing/settlement.
- Phí, tỷ giá, số tiền gốc và số tiền thực nhận/trả về.
- Trạng thái ngân hàng trung gian/ngân hàng thụ hưởng.
- Bút toán hoàn tiền, điều chỉnh hoặc return nếu phát sinh.

Mỗi RFI phải liên kết với một giao dịch gốc. Một giao dịch có thể có nhiều vòng RFI nhưng không vì thế mà tạo nhiều khoản ghi Nợ hoặc nhiều giao dịch thanh toán.

### 13.2. Các trường hợp lệch

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Khách hàng đã bị ghi Nợ, nhưng lệnh chưa gửi | Ledger giảm, không có thông điệp ra | Kiểm tra tài khoản clearing và trạng thái lệnh; tiếp tục hoặc đảo theo quyết định |
| Đã gửi lệnh, RFI đang chờ | Có tham chiếu thanh toán và RFI | Giữ nguyên giao dịch gốc; theo dõi nơi giữ tiền và deadline |
| Nostro đã bị trích, chưa có xác nhận người hưởng | Sao kê correspondent ghi nợ, trạng thái pending | Không hoàn khách hàng chỉ từ trạng thái pending; tra soát đối tác |
| Đối tác release, nhưng chưa có settlement cuối | RFI đóng nhưng trạng thái thanh toán chưa hoàn tất | Tiếp tục theo dõi thanh toán; không báo người hưởng đã nhận |
| Return đã gửi nhưng tiền chưa về | Có thông điệp return, chưa có giá trị nhận | Giữ khoản chờ; không ghi Có khách hàng quá sớm |
| Tiền return về nhưng chưa hoàn khách hàng | Nostro/clearing tăng, khách hàng chưa được ghi Có | Đối chiếu số tiền, phí, tỷ giá và hoàn theo chính sách |
| Cùng mã thanh toán xuất hiện nhiều lần | Có thể retry hoặc bản sao thông điệp | Xác định giao dịch gốc; không ghi Nợ/settlement lần hai |
| Hai mã riêng cùng số tiền/người hưởng | Hai chỉ thị có thể độc lập | Đối chiếu từng lệnh, từng RFI và từng khoản tiền |
| RFI đã trả lời nhưng hồ sơ chưa được cập nhật | Có bằng chứng gửi, trạng thái nội bộ vẫn chờ | Đồng bộ trạng thái theo mã và lưu xác nhận nhận |
| Phí/tỷ giá không khớp số tiền return | Số tiền về khác số tiền đi | Phân tích phí và chênh lệch ngoại hối; không tự ghi Có đủ số tiền ban đầu |

### 13.3. Báo cáo cuối ngày

Báo cáo cần có số lượng và giá trị theo trạng thái: chờ thông tin, chờ khách hàng, chờ kiểm tra nội bộ, đã gửi phản hồi, chờ đối tác, đã release, bị từ chối, return pending, returned và chưa rõ kết quả. Mỗi dòng phải có mã giao dịch, ngân hàng trung gian, loại tiền, số tiền, ngày gửi, ngày RFI, hạn phản hồi, tuổi khoản, số tiền đã ghi Nợ, vị trí tiền theo bằng chứng mới nhất và người phụ trách.

Tổng số tiền đang bị giữ/đã ghi Nợ phải được phân biệt; không cộng hold và bút toán đã ghi Nợ cho cùng giao dịch như hai khoản tiền riêng. Đối chiếu số tiền ở Nostro với sao kê correspondent, các khoản clearing/suspense và khoản phải trả khách hàng.

### 13.4. Giao dịch chưa rõ kết quả

Timeout khi gửi phản hồi RFI hoặc truy vấn trạng thái không chứng minh đối tác chưa nhận được. Tra cứu theo mã tham chiếu, xác nhận giao nhận và trạng thái thanh toán trước khi gửi lại. Nếu đã gửi phản hồi nhưng chưa nhận ACK, có thể gửi lại cùng nội dung và cùng tham chiếu theo quy tắc; không tạo một lệnh thanh toán mới.

Nếu chưa rõ tiền đã được trích khỏi Nostro hay chưa, đối chiếu sao kê và hệ thống correspondent trước khi hạch toán. Không tự ghi Nợ lại khách hàng hoặc ghi Có hoàn tiền dựa trên timeout.

## 14. Yêu cầu khi tải cao

### 14.1. Độ trễ theo từng chặng

Đo riêng thời gian:

- Từ khi ngân hàng nhận RFI đến khi xác thực nguồn yêu cầu.
- Từ khi nhận RFI đến khi tra cứu trạng thái thanh toán và vị trí tiền.
- Từ khi gửi yêu cầu khách hàng đến khi nhận đủ hồ sơ.
- Thời gian kiểm tra tính đầy đủ, xác minh và phê duyệt.
- Thời gian gửi phản hồi đến ngân hàng trung gian và nhận xác nhận.
- Thời gian từ release đến khi thanh toán tiếp hoặc xác nhận kết quả.
- Thời gian từ return đến khi tiền về, đối soát và hoàn khách hàng.

Theo dõi thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout, tỷ lệ RFI quá hạn, số vòng bổ sung, tuổi khoản và giá trị tiền đang bị giữ. Ngưỡng thời gian phải theo từng tuyến/quốc gia/ngân hàng đại lý và SLA đã phê duyệt; không dùng một con số chung cho mọi RFI.

### 14.2. Độ đúng của trạng thái và dữ liệu

Khi nhiều RFI đến đồng thời, phản hồi phải gắn đúng mã giao dịch, đúng ngân hàng yêu cầu và đúng bộ hồ sơ. Không gắn tài liệu của khách hàng A vào giao dịch của khách hàng B. Nếu có nhiều vòng RFI, phiên bản mới phải liên kết với vòng trước và không ghi đè nội dung đã gửi.

### 14.3. Độ đúng số dư và hạn mức

Một giao dịch đã bị ghi Nợ không được ghi Nợ lại khi nhận RFI, retry hoặc gửi bổ sung tài liệu. Một hold đang hiệu lực chỉ được tính một lần. Hai lệnh độc lập phải được xét riêng nhưng tổng số tiền giữ/ghi Nợ không vượt số dư khả dụng cộng hạn mức được phép.

Khi lệnh bị release, không tự giải phóng khoản tiền nếu giao dịch vẫn đang được thanh toán. Khi lệnh bị return, không hoàn khách hàng trước khi xác nhận giá trị về hoặc có phê duyệt ứng trước riêng. Các mốc cập nhật khả dụng, hạn mức và phí phải nhất quán trên các kênh.

### 14.4. Hàng đợi và cảnh báo

Theo dõi số lượng RFI theo hạn phản hồi, tuổi khoản, giá trị, ngân hàng trung gian và đơn vị xử lý. Cảnh báo khi gần hết hạn, quá hạn, thiếu hồ sơ, đối tác không phản hồi, Nostro có khoản treo hoặc tiền return chưa được hoàn khách hàng. Mỗi cảnh báo phải có người nhận và hành động tiếp theo.

### 14.5. Retry có kiểm soát

Khi gửi lại phản hồi RFI do timeout, dùng cùng tham chiếu và nội dung đã được phê duyệt. Khi gửi lại truy vấn trạng thái, không tạo một thanh toán mới. Nếu sửa câu trả lời hoặc tài liệu, tăng phiên bản và lưu lý do. Nếu khách hàng lập lệnh mới sau khi lệnh cũ bị trả, phải cấp mã giao dịch mới và thực hiện đầy đủ kiểm soát.

## 15. Hồ sơ và dấu vết kiểm toán

Mỗi giao dịch bị yêu cầu bổ sung thông tin phải có hồ sơ đủ để tái dựng lệnh gốc, lý do RFI, tài liệu nhận được, quyết định và tác động tài chính. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Lệnh gốc | Mã giao dịch, người gửi/người hưởng, ngân hàng nhận, số tiền, loại tiền, mục đích và ngày giá trị |
| Tuyến thanh toán | Ngân hàng đại lý/trung gian, mã định tuyến, mã thông điệp và tài khoản Nostro liên quan |
| RFI | Mã yêu cầu, bên yêu cầu, ngày giờ nhận, câu hỏi, hạn phản hồi và phiên bản |
| Hồ sơ | Tài liệu cần, tài liệu nhận, nguồn, phiên bản, kết quả kiểm tra và người phê duyệt |
| Kiểm soát | Kết quả screening, quyết định tuân thủ, quyền phê duyệt và căn cứ được phép lưu |
| Số dư | Hold, số tiền đã ghi Nợ, số tiền clearing/Nostro, hạn mức và phí |
| Kết quả | Release, yêu cầu thêm, reject, cancel, recall, return, settlement hoặc trạng thái chưa rõ |
| Hoàn tiền | Số tiền return thực nhận, loại tiền, tỷ giá, phí correspondent, số tiền ghi Có khách hàng |
| Lịch sử | Các lần retry, sửa đổi, phản hồi, người xử lý, thời điểm và lý do |

Không xóa lệnh gốc hoặc ghi đè hồ sơ đã gửi. Tài liệu mới phải có phiên bản; phản hồi bổ sung phải liên kết với RFI; bút toán hoàn/đảo phải liên kết với giao dịch gốc. Quyền xem tài liệu nhạy cảm cần được giới hạn theo vai trò và thời hạn lưu giữ.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận RFI được quản lý đúng trạng thái, hồ sơ, thời hạn, số dư và kết quả thanh toán. Hạn phản hồi, loại tài liệu, phí, tỷ giá và quyền override phải được cấu hình theo tuyến thanh toán và chính sách được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-INTL-RFI-01 | Nhận RFI từ ngân hàng trung gian có mã giao dịch hợp lệ | Xác thực bên yêu cầu, liên kết đúng lệnh gốc và ghi nhận thời điểm/hạn phản hồi |
| BANK-INTL-RFI-02 | RFI đến từ địa chỉ/kênh chưa xác thực | Không gửi hồ sơ khách hàng; xác minh qua đầu mối chính thức |
| BANK-INTL-RFI-03 | RFI thiếu mã tham chiếu hoặc không khớp số tiền/người hưởng | Chuyển xác minh; không gắn vào giao dịch gần giống theo suy đoán |
| BANK-INTL-RFI-04 | RFI yêu cầu bổ sung địa chỉ người hưởng | Yêu cầu đúng trường còn thiếu; xác minh dữ liệu trước khi gửi phản hồi |
| BANK-INTL-RFI-05 | RFI yêu cầu mục đích thanh toán | Thu thập mục đích thực tế và chứng từ phù hợp; không hướng dẫn khai sai mục đích |
| BANK-INTL-RFI-06 | RFI yêu cầu hóa đơn/hợp đồng | Kiểm tra số tiền, bên ký, người hưởng, ngày và nội dung; lưu phiên bản tài liệu |
| BANK-INTL-RFI-07 | RFI yêu cầu chứng minh nguồn tiền | Thu thập tài liệu phù hợp với nguồn tiền; chuyển chuyên trách nếu có mâu thuẫn |
| BANK-INTL-RFI-08 | RFI yêu cầu làm rõ chủ thể hưởng cuối cùng | Xác định quan hệ, vai trò và quyền nhận; không suy đoán từ tên tài khoản |
| BANK-INTL-RFI-09 | RFI liên quan kết quả screening gần trùng | Chuyển đơn vị có thẩm quyền xác minh; không tự giải tỏa cảnh báo |
| BANK-INTL-RFI-10 | Khách hàng nộp thiếu một phần hồ sơ | Checklist thể hiện rõ mục đã đủ/chưa đủ; không đánh dấu RFI hoàn tất |
| BANK-INTL-RFI-11 | Tài liệu không đọc được/hết hiệu lực/mâu thuẫn | Ghi nhận lỗi cụ thể và yêu cầu bản hợp lệ; lưu lịch sử tài liệu cũ |
| BANK-INTL-RFI-12 | Khách hàng gửi hồ sơ qua kênh không được phép | Hướng dẫn chuyển sang kênh bảo mật; không sử dụng tài liệu chưa xác minh |
| BANK-INTL-RFI-13 | RFI có hạn phản hồi của đối tác | Lưu hạn đối tác và hạn nội bộ sớm hơn; cảnh báo trước hạn |
| BANK-INTL-RFI-14 | Khách hàng không phản hồi đúng hạn | Xử lý theo quy tắc gia hạn/giữ/từ chối/return; không tự giải phóng tiền |
| BANK-INTL-RFI-15 | Đối tác yêu cầu bổ sung vòng hai | Tạo phiên RFI mới liên kết vòng trước; lưu câu hỏi, tài liệu và deadline riêng |
| BANK-INTL-RFI-16 | Chỉ đặt hold 30.000.000 VND, chưa ghi Nợ | Ledger khách hàng không đổi; khả dụng giảm đúng 30.000.000 VND |
| BANK-INTL-RFI-17 | Khách hàng đã bị ghi Nợ và lệnh đã gửi, sau đó phát sinh RFI | Không ghi Nợ lần hai và không tự ghi Có hoàn tiền khi chưa có return |
| BANK-INTL-RFI-18 | Đối tác release sau khi nhận đủ thông tin | Tiếp tục giao dịch gốc; không tạo lệnh mới hoặc thu phí chuyển tiền lần hai |
| BANK-INTL-RFI-19 | Đối tác reject nhưng tiền chưa về | Theo dõi return; không hoàn khách hàng trước khi có căn cứ tiền về/ứng trước được duyệt |
| BANK-INTL-RFI-20 | Tiền return đã về với số tiền thấp hơn số tiền đi | Đối chiếu phí/tỷ giá và ghi Có khách hàng theo số tiền thực nhận, điều khoản và phê duyệt |
| BANK-INTL-RFI-21 | Khách hàng yêu cầu hủy khi RFI đang xử lý | Kiểm tra khả năng dừng; gửi cancel/recall nếu được phép; không coi yêu cầu đã thành công khi chưa có xác nhận |
| BANK-INTL-RFI-22 | RFI chỉ yêu cầu bổ sung dữ liệu, không đổi chỉ thị | Gửi thông tin gắn mã giao dịch gốc; không tạo lệnh mới hoặc ghi Nợ lại |
| BANK-INTL-RFI-23 | Thay đổi người hưởng/số tiền/loại tiền theo yêu cầu | Xác định amendment hay hủy/lập mới; xác thực và phê duyệt lại khi cần |
| BANK-INTL-RFI-24 | Cùng mã lệnh được gửi lại sau timeout | Tra cứu trạng thái gốc; chỉ một hold, một lần ghi Nợ và một thanh toán |
| BANK-INTL-RFI-25 | Cùng mã lệnh nhưng số tiền/người hưởng thay đổi | Báo xung đột; không ghi đè giao dịch gốc |
| BANK-INTL-RFI-26 | Hai lệnh độc lập cùng tài khoản nguồn, cùng người hưởng và số tiền | Quản lý hai mã riêng; kiểm tra số dư/hạn mức và phí cho từng lệnh |
| BANK-INTL-RFI-27 | Chỉ lệnh thứ nhất có RFI, lệnh thứ hai đã gửi độc lập | Theo dõi trạng thái riêng; không tự gộp hoặc giữ lệnh thứ hai nếu không có căn cứ chung |
| BANK-INTL-RFI-28 | RFI được gửi lại do phản hồi timeout | Gửi lại cùng tham chiếu/nội dung đã duyệt; không tạo lệnh thanh toán mới |
| BANK-INTL-RFI-29 | Release đã được nhận nhưng chưa có bằng chứng settlement cuối | Không báo người hưởng đã nhận tiền; tiếp tục tra cứu trạng thái thanh toán |
| BANK-INTL-RFI-30 | Return message đã gửi nhưng Nostro chưa nhận tiền | Giữ trạng thái return pending; không ghi Có hoàn khách hàng quá sớm |
| BANK-INTL-RFI-31 | Đã nhận return nhưng chưa hoàn khách hàng | Đối chiếu số tiền, phí, tỷ giá và ghi Có khách hàng theo quy trình |
| BANK-INTL-RFI-32 | Đối soát cuối ngày giao dịch RFI | RFI, hold, ghi Nợ, Nostro/clearing, phí và return liên kết được theo mã gốc |
| BANK-INTL-RFI-33 | Nhiều RFI đồng thời ở tải đỉnh | Đạt p95/p99 theo từng chặng; không gắn nhầm hồ sơ hoặc bỏ lỡ deadline |
| BANK-INTL-RFI-34 | Tra cứu lịch sử một giao dịch đã có nhiều vòng RFI | Tái dựng được từng yêu cầu, tài liệu, phản hồi, quyết định, bút toán và kết quả cuối |

### Ví dụ kiểm tra tổng hợp

Khách hàng A có tài khoản VND và yêu cầu chuyển quốc tế 1.000 USD cho nhà cung cấp B. Ngân hàng đã xác thực lệnh, khóa tỷ giá theo điều khoản sản phẩm, ghi Nợ tài khoản A và gửi thanh toán qua ngân hàng đại lý. Sau đó ngân hàng đại lý gửi RFI yêu cầu hóa đơn và làm rõ vì sao bên nhận tiền khác tên người bán trên hợp đồng. Ngân hàng đại lý xác nhận khoản tiền đang bị giữ và chưa chuyển tiếp cho ngân hàng thụ hưởng. Khách hàng cung cấp hóa đơn và văn bản giải thích quan hệ thu hộ. Giả định hồ sơ hợp lệ, được phê duyệt và đối tác release giao dịch.

Kết quả cần quan sát:

1. Ngân hàng liên kết RFI với đúng mã lệnh 1.000 USD, xác thực bên yêu cầu và ghi nhận deadline; trạng thái chuyển thành `PENDING_INFO`.
2. Vì tài khoản A đã bị ghi Nợ và tiền đã được gửi, số dư A không được ghi Nợ lần hai và không được ghi Có lại chỉ vì RFI.
3. Hồ sơ hóa đơn và văn bản giải thích được lưu theo phiên bản, kiểm tra tính nhất quán giữa người mua, người bán, bên nhận tiền và điều khoản thu hộ; bộ phận có thẩm quyền phê duyệt trước khi gửi.
4. Phản hồi được gửi cùng mã tham chiếu/RFI. Nếu phản hồi bị timeout, tra cứu xác nhận hoặc gửi lại cùng nội dung; không tạo thanh toán mới.
5. Khi đối tác xác nhận release, lệnh gốc quay lại luồng thanh toán. Không tạo thêm hold, ghi Nợ hoặc phí chuyển tiền cho cùng lệnh; vẫn chờ bằng chứng thanh toán cuối.
6. Nếu thay vì release, đối tác reject và trả tiền, ngân hàng chờ xác nhận return và đối chiếu số tiền thực nhận, phí correspondent, tỷ giá trước khi hoàn khách hàng.
7. Đối soát cuối ngày thể hiện một lệnh gốc, một RFI (hoặc các vòng liên kết), một lần ghi Nợ khách hàng, trạng thái tiền tại ngân hàng đại lý và kết quả release/settlement. Không có giao dịch trùng do retry.

Khi nghiệm thu, phải đối chiếu lệnh gốc, hồ sơ bổ sung, phê duyệt, mã RFI, thông điệp thanh toán, số dư khách hàng, tài khoản clearing/Nostro, phí, tỷ giá và xác nhận đối tác. Chỉ thấy hồ sơ đã gửi hoặc trạng thái “đã release” chưa đủ để kết luận người hưởng đã nhận tiền.
