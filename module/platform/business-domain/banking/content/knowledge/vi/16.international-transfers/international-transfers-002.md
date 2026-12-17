# Thông tin thanh toán và chứng từ cho mục đích chuyển tiền

Một lệnh chuyển tiền quốc tế chỉ có thể được xử lý đúng khi ngân hàng xác định được ai là người chuyển, ai là người thụ hưởng, tiền đi qua ngân hàng nào, chuyển bằng loại tiền gì và khoản tiền dùng cho mục đích nào. Thông tin trên lệnh thanh toán phải nhất quán với chứng từ chứng minh mục đích. Tên người nhận đúng nhưng số tài khoản sai, hóa đơn đúng nhưng số tiền vượt phần còn phải trả, hoặc mục đích khai báo không phù hợp với hồ sơ đều có thể khiến lệnh bị giữ, sửa, từ chối hoặc hoàn trả.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Chuyển tiền quốc tế**. Nội dung tập trung vào dữ liệu thanh toán, mục đích chuyển tiền và chứng từ hỗ trợ; cách ngân hàng kiểm tra sự phù hợp giữa các dữ liệu; ảnh hưởng của tỷ giá, phí, thời điểm ghi Nợ và trạng thái thanh toán; cùng cách xử lý hồ sơ thiếu/sai và đối soát. Các yêu cầu chứng từ cụ thể phụ thuộc quy định ngoại hối hiện hành, quốc gia/corridor, đồng tiền, ngân hàng trung gian, loại khách hàng, sản phẩm và chính sách của ngân hàng. Danh mục trong bài là khung nghiệp vụ để xác định hồ sơ cần kiểm tra, không phải danh sách giấy tờ bắt buộc áp dụng đồng loạt cho mọi giao dịch.

## 1. Mục đích chuyển tiền là căn cứ của giao dịch

Mục đích chuyển tiền giải thích vì sao người chuyển gửi tiền ra nước ngoài hoặc vì sao người nhận nhận tiền từ nước ngoài. Mục đích phải thể hiện đúng bản chất nghĩa vụ hoặc nhu cầu thanh toán, không chỉ là một câu mô tả chung như “thanh toán”, “cá nhân” hoặc “chi phí”.

Ví dụ về nhóm mục đích:

- Thanh toán hàng hóa nhập khẩu.
- Thanh toán dịch vụ xuyên biên giới như tư vấn, phần mềm, vận tải, quảng cáo hoặc phí dịch vụ.
- Học phí, phí nhập học, chi phí sinh hoạt và chi phí liên quan đến học tập ở nước ngoài.
- Chi phí khám chữa bệnh, viện phí và dịch vụ y tế.
- Trợ cấp, hỗ trợ thân nhân, quà tặng hoặc chuyển tiền cho mục đích cá nhân hợp lệ.
- Trả nợ gốc, lãi hoặc nghĩa vụ tài chính theo hợp đồng vay.
- Đầu tư, góp vốn, chuyển lợi nhuận hoặc thu hồi vốn theo quy định áp dụng.
- Các mục đích khác được pháp luật và chính sách ngân hàng cho phép.

Mỗi mục đích có thể yêu cầu loại chứng từ, cách kiểm tra và thông tin khai báo khác nhau. Không dùng bộ chứng từ thanh toán hàng hóa để chứng minh một khoản học phí nếu tài liệu không thể hiện quan hệ học tập và nghĩa vụ học phí. Cũng không chọn mục đích “hỗ trợ thân nhân” để thay cho một khoản thanh toán dịch vụ chỉ nhằm giảm yêu cầu hồ sơ.

### Phân biệt ba thành phần

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Mục đích chuyển tiền | Vì sao khoản tiền được chuyển? | Thanh toán hóa đơn dịch vụ tư vấn |
| Thông tin thanh toán/remittance information | Người nhận cần biết khoản tiền này thanh toán cho nghĩa vụ nào? | Invoice INV-2026-015, phí tư vấn tháng 11 |
| Chứng từ hỗ trợ | Bằng chứng nào chứng minh mục đích và số tiền? | Hợp đồng dịch vụ, hóa đơn và biên bản nghiệm thu nếu áp dụng |

Mục đích là phân loại nghiệp vụ và căn cứ kiểm soát; nội dung thanh toán là thông tin gửi cùng giao dịch để người nhận phân bổ tiền; chứng từ là bằng chứng lưu trong hồ sơ ngân hàng. Ba thành phần liên quan nhưng không thay thế cho nhau.

## 2. Bộ thông tin của một lệnh chuyển tiền quốc tế

Thông tin lệnh phải đủ để ngân hàng xác định người trả, người nhận, ngân hàng nhận, số tiền và cách xử lý. Tùy hành lang thanh toán, biểu mẫu có thể yêu cầu thêm dữ liệu pháp lý, mã định danh, địa chỉ hoặc ngân hàng trung gian.

| Nhóm dữ liệu | Trường thường cần | Câu hỏi kiểm tra |
|---|---|---|
| Người chuyển | Họ tên/tên pháp lý, số tài khoản, địa chỉ, quốc gia cư trú và thông tin định danh cần thiết | Người yêu cầu có đúng chủ tài khoản hoặc người được ủy quyền không? |
| Người thụ hưởng | Tên đầy đủ, số tài khoản/IBAN, địa chỉ, quốc gia và thông tin định danh nếu tuyến yêu cầu | Tên và số tài khoản có khớp chứng từ và chỉ thị không? |
| Ngân hàng thụ hưởng | Tên ngân hàng, BIC/SWIFT, địa chỉ, quốc gia, mã ngân hàng nội địa nếu cần | Có xác định đúng ngân hàng và chi nhánh/tuyến nhận không? |
| Ngân hàng trung gian | Tên, BIC/SWIFT và tài khoản nostro/vostro hoặc thông tin tuyến nếu được yêu cầu | Tuyến thanh toán có đúng đồng tiền và ngân hàng nhận không? |
| Số tiền | Số tiền, loại tiền, tài khoản bị ghi Nợ và quy tắc chuyển đổi | Số tiền có phù hợp hóa đơn/nghĩa vụ và số dư không? |
| Ngày và thời hạn | Ngày yêu cầu, ngày giá trị dự kiến, ngày đến hạn hóa đơn | Có đáp ứng cut-off và thời hạn thanh toán không? |
| Mục đích | Nhóm mục đích, mã mục đích nếu tuyến yêu cầu, diễn giải | Mục đích có được phép và phù hợp chứng từ không? |
| Nội dung thanh toán | Số hợp đồng, số hóa đơn, kỳ thanh toán, mã khách hàng hoặc tham chiếu | Người nhận có thể nhận diện khoản thanh toán không? |
| Phí | OUR, SHA, BEN hoặc cách phân bổ phí được ngân hàng hỗ trợ | Người trả dự kiến chịu phí nào; người nhận dự kiến nhận ròng bao nhiêu? |
| Tỷ giá | Tỷ giá áp dụng, thời điểm báo giá, thời hạn hiệu lực và số tiền quy đổi | Khách hàng đã chấp thuận tỷ giá và tổng tiền ghi Nợ chưa? |
| Chứng từ | Loại tài liệu, số, ngày, bên phát hành, giá trị và thời hạn | Tài liệu có chứng minh được nghĩa vụ và số tiền chuyển không? |

Không phải mọi tuyến đều dùng IBAN; một số quốc gia sử dụng số tài khoản nội địa và mã clearing riêng. Không phải mọi giao dịch đều cần ngân hàng trung gian do khách hàng chỉ định. Ngân hàng cần hướng dẫn trường bắt buộc theo đồng tiền, quốc gia và tuyến thanh toán thực tế.

### Thông tin người thụ hưởng

Tên người thụ hưởng cần được ghi theo tên pháp lý hoặc tên tài khoản tại ngân hàng nhận. Không tự viết tắt hoặc thay đổi thứ tự tên nếu có nguy cơ làm sai lệch nhận dạng. Với doanh nghiệp, cần phân biệt tên giao dịch, tên pháp lý và tên người nhận thanh toán theo hóa đơn. Với cá nhân, cần ghi đúng tên trên tài khoản nhận và thông tin định danh theo yêu cầu của tuyến.

Số tài khoản/IBAN và mã ngân hàng phải được kiểm tra độc lập. Một ký tự sai có thể làm tiền đến tài khoản khác hoặc bị ngân hàng nhận từ chối. Việc kiểm tra định dạng hợp lệ không chứng minh chủ tài khoản là đúng người; nếu ngân hàng có dịch vụ xác minh người nhận, cần dùng kết quả theo phạm vi và độ tin cậy của dịch vụ đó.

### Nội dung thanh toán

Nội dung chuyển tiền nên đủ ngắn, rõ và có tham chiếu để bên nhận phân bổ. Ví dụ:

- Invoice INV-2026-015 dated 15 Nov 2026
- Tuition fee, student ID STU-2048, semester 1
- Medical expenses, patient reference MED-7781
- Loan repayment, agreement LN-0098, installment 12

Các chuỗi trên chỉ minh họa cách tham chiếu. Nội dung thực tế phải đúng hồ sơ và giới hạn ký tự/định dạng của tuyến. Không đưa dữ liệu nhạy cảm không cần thiết như số giấy tờ đầy đủ, thông tin y tế chi tiết hoặc bí mật thương mại vào trường tự do nếu không được yêu cầu.

## 3. Chứng từ theo nhóm mục đích

Chứng từ cần chứng minh được chủ thể, quan hệ giữa các bên, bản chất nghĩa vụ, số tiền và thời hạn. Một tài liệu có thể hỗ trợ nhiều nội dung, nhưng ngân hàng phải xác định phần nào của tài liệu đang được dùng làm bằng chứng.

| Mục đích | Chứng từ có thể cần xem xét | Điểm đối chiếu trọng yếu |
|---|---|---|
| Nhập khẩu hàng hóa | Hợp đồng mua bán, hóa đơn thương mại, chứng từ vận tải/hải quan hoặc tài liệu giao nhận theo giai đoạn thanh toán | Người mua/người bán, hàng hóa, số hóa đơn, đồng tiền, trị giá, điều khoản trả trước/trả sau |
| Dịch vụ quốc tế | Hợp đồng dịch vụ, hóa đơn, đề nghị thanh toán, biên bản nghiệm thu hoặc tài liệu xác nhận dịch vụ | Bên cung cấp, bên sử dụng, mô tả dịch vụ, kỳ cung cấp, giá trị và thời hạn |
| Học phí/đào tạo | Thư mời nhập học/xác nhận sinh viên, hóa đơn hoặc thông báo học phí, thông tin trường và kỳ học | Người học, trường nhận, kỳ học, khoản phải trả và hạn thanh toán |
| Y tế | Thư xác nhận/giấy hẹn điều trị, hóa đơn hoặc dự toán viện phí, thông tin cơ sở y tế | Người bệnh, cơ sở y tế, dịch vụ, thời gian và số tiền |
| Hỗ trợ thân nhân | Tài liệu xác định quan hệ hoặc thông tin người nhận theo yêu cầu, giải trình mục đích/nguồn tiền khi cần | Quan hệ người chuyển-người nhận, quốc gia cư trú, mục đích và điều kiện áp dụng |
| Trả nợ | Hợp đồng vay, lịch trả nợ, thông báo số tiền đến hạn và thông tin chủ nợ | Người vay, chủ nợ, số hợp đồng, gốc/lãi, kỳ hạn và tài khoản nhận |
| Đầu tư/góp vốn | Hồ sơ pháp lý, giấy phép/chấp thuận hoặc tài liệu đầu tư theo quy định, hợp đồng góp vốn và thông tin tài khoản vốn nếu áp dụng | Nhà đầu tư, doanh nghiệp nhận vốn, loại vốn, mục đích, hạn mức và kênh chuyển |
| Cổ tức/lợi nhuận | Hồ sơ sở hữu, nghị quyết/quyết định phân phối, báo cáo hoặc chứng từ xác định khoản được nhận | Người hưởng, tỷ lệ/quyền hưởng, số tiền, thuế/khấu trừ nếu có và tài khoản nhận |
| Chi phí cá nhân khác | Hóa đơn, xác nhận dịch vụ, thư yêu cầu thanh toán hoặc tài liệu phù hợp với bản chất khoản chi | Người thụ hưởng, quan hệ, mục đích cụ thể, số tiền và điều kiện được phép |

Đây là nhóm tài liệu có thể phát sinh, không phải yêu cầu cứng cho mọi giao dịch cùng loại. Có giao dịch được xử lý theo bộ hồ sơ đơn giản hơn; có giao dịch cần thêm chứng từ do giá trị, quốc gia, loại tiền, mức độ rủi ro hoặc quy định áp dụng.

### Thanh toán trước, thanh toán theo tiến độ và thanh toán sau

Với hợp đồng thương mại/dịch vụ, cần xác định khoản chuyển là:

- Tiền đặt cọc hoặc trả trước.
- Thanh toán một phần theo tiến độ.
- Thanh toán phần còn lại sau giao hàng/nghiệm thu.
- Thanh toán nhiều hóa đơn trong một lệnh.
- Thanh toán điều chỉnh, bù trừ hoặc hoàn tiền.

Chứng từ phải hỗ trợ đúng giai đoạn. Nếu chuyển tiền trả trước, hóa đơn cuối cùng có thể chưa tồn tại; hợp đồng và điều khoản trả trước có thể là bằng chứng chính nếu quy định cho phép. Nếu thanh toán phần còn lại, cần đối chiếu số đã thanh toán, khoản giảm trừ và số còn phải trả.

### Giao dịch cá nhân

Với học phí, y tế hoặc hỗ trợ thân nhân, tên người chuyển có thể khác tên người học/người bệnh/người nhận. Cần xác định mối quan hệ và căn cứ cho phép người chuyển thanh toán thay. Không từ chối chỉ vì tên trên hóa đơn không trùng tên người chuyển nếu có quan hệ hợp lệ; cũng không tự chấp nhận quan hệ chỉ dựa vào lời khai khi chính sách yêu cầu bằng chứng.

## 4. Kiểm tra tính nhất quán giữa lệnh và chứng từ

Một bộ chứng từ chỉ có giá trị hỗ trợ khi thông tin có thể đối chiếu với lệnh. Kiểm tra cần bao quát các chiều sau:

| Chiều kiểm tra | Câu hỏi | Dấu hiệu sai lệch |
|---|---|---|
| Chủ thể | Người chuyển, người thụ hưởng và bên trên hợp đồng/hóa đơn có quan hệ phù hợp không? | Bên nhận tiền khác bên cung cấp, không có giải trình hoặc ủy quyền |
| Mục đích | Nội dung lệnh có phản ánh nghĩa vụ trên chứng từ không? | Khai báo hỗ trợ cá nhân nhưng chứng từ thể hiện phí dịch vụ doanh nghiệp |
| Số tiền | Số tiền chuyển có bằng hoặc nhỏ hơn nghĩa vụ còn phải trả không? | Vượt hóa đơn, vượt tiến độ hoặc đã thanh toán đủ |
| Loại tiền | Đồng tiền chuyển có phù hợp hợp đồng/hóa đơn không? | Hợp đồng yêu cầu USD nhưng lệnh chọn loại tiền khác mà không có căn cứ |
| Thời hạn | Ngày chuyển có phù hợp ngày đến hạn và hiệu lực chứng từ không? | Hóa đơn đã hủy/hết hiệu lực hoặc thanh toán sau khi nghĩa vụ chấm dứt |
| Tham chiếu | Số hợp đồng/hóa đơn/kỳ thanh toán có chính xác không? | Số tham chiếu sai khiến người nhận không phân bổ được |
| Tính duy nhất | Nghĩa vụ này đã được thanh toán toàn bộ/một phần chưa? | Một hóa đơn đã thanh toán đủ nhưng tiếp tục được dùng cho lệnh khác |
| Tính xác thực | Tài liệu có nguồn phát hành, chữ ký/xác nhận và hình thức phù hợp không? | Tài liệu sửa chữa, thông tin không khớp hoặc nguồn không xác minh được |
| Điều kiện pháp lý | Mục đích và giao dịch có được phép theo quy định hiện hành không? | Mục đích hạn chế, thiếu chấp thuận hoặc vượt điều kiện áp dụng |

### Kiểm tra số tiền còn phải trả

Không chỉ so sánh số tiền lệnh với tổng giá trị hóa đơn. Cần tính số dư nghĩa vụ:

\[
\text{Số còn phải trả} =
\text{Giá trị nghĩa vụ}
- \text{Số đã thanh toán}
- \text{Khoản giảm trừ/điều chỉnh hợp lệ}
\]

Ví dụ, hóa đơn dịch vụ có giá trị 18.000 USD. Khách hàng đã thanh toán 5.000 USD ở đợt đầu và được nhà cung cấp xác nhận giảm trừ 1.000 USD. Số còn phải trả là 12.000 USD. Lệnh 12.000 USD phù hợp về số tiền nếu các điều kiện khác cũng đáp ứng. Lệnh 13.000 USD cần giải trình vì vượt số còn phải trả theo hồ sơ hiện có.

Nếu hợp đồng cho phép thanh toán trước nhiều kỳ, cần xác định tổng nghĩa vụ đã cam kết và phần đã chuyển trước. Không tự coi hóa đơn chưa phát hành là không có nghĩa vụ; cũng không dùng tổng giá trị hợp đồng làm bằng chứng đủ cho mọi khoản chuyển nếu điều khoản không cho phép trả trước.

### Chứng từ nhiều trang hoặc nhiều phiên bản

Khi hợp đồng/hóa đơn có phụ lục, sửa đổi hoặc nhiều phiên bản:

- Xác định phiên bản có hiệu lực tại ngày chuyển.
- Đối chiếu phụ lục thay đổi số tiền, đồng tiền, người nhận hoặc tiến độ.
- Kiểm tra chữ ký/xác nhận theo điều khoản.
- Không dùng trang đầu của hợp đồng cũ nếu phụ lục sau đã thay đổi điều khoản thanh toán.
- Lưu liên kết giữa bản gốc, phụ lục và lệnh chuyển.

## 5. Kiểm tra chất lượng và tính hợp lệ của chứng từ

Kiểm tra chứng từ không chỉ là xem có tệp đính kèm. Ngân hàng cần xác định tài liệu có đọc được, đúng chủ thể, đúng thời điểm và đủ thông tin chứng minh mục đích hay không.

| Tiêu chí | Cách kiểm tra |
|---|---|
| Đầy đủ | Có đủ trang, phụ lục và chữ ký/xác nhận cần thiết |
| Đọc được | Số tiền, loại tiền, ngày, tên các bên và nội dung không bị mờ/cắt |
| Hiệu lực | Chưa bị hủy, thay thế hoặc hết hiệu lực tại thời điểm giao dịch |
| Chủ thể | Tên và định danh các bên phù hợp hồ sơ khách hàng và thông tin thanh toán |
| Số tiền | Có thể xác định tổng nghĩa vụ, khoản đã trả và số còn phải trả |
| Ngày | Ngày ký, ngày hóa đơn, kỳ dịch vụ và ngày đến hạn có logic |
| Xác thực | Chữ ký, con dấu, xác nhận điện tử hoặc nguồn phát hành phù hợp yêu cầu |
| Ngôn ngữ | Có bản dịch/chứng thực khi quy định hoặc chính sách yêu cầu |
| Tính nhất quán | Không mâu thuẫn với mục đích, tài khoản nhận và nội dung lệnh |
| Trùng lặp | Không sử dụng cùng một nghĩa vụ để thanh toán vượt số tiền còn lại |

Không mặc định mọi tài liệu tiếng nước ngoài đều phải dịch công chứng; cũng không mặc định bản scan luôn đủ. Cần áp dụng yêu cầu theo loại giao dịch và chính sách đang có hiệu lực. Nếu cần bản dịch hoặc bản gốc, hồ sơ phải ghi rõ lý do, tài liệu cần bổ sung và thời hạn.

### Tài liệu thiếu hoặc không đọc được

Nếu tài liệu thiếu trang, mờ số tiền hoặc không có thông tin bên thụ hưởng:

1. Xác định trường nào chưa thể kiểm chứng.
2. Giữ lệnh ở trạng thái chờ bổ sung nếu chưa đủ điều kiện gửi.
3. Thông báo chính xác tài liệu/trường cần bổ sung.
4. Không tự điền giá trị từ email hoặc trao đổi miệng nếu chưa được chấp nhận làm bằng chứng.
5. Sau khi nhận bổ sung, kiểm tra lại các trường bị ảnh hưởng và lưu phiên bản tài liệu.

### Tài liệu có dấu hiệu bị sửa hoặc mâu thuẫn

Nếu số tiền trên hóa đơn bị sửa, tên người nhận khác hợp đồng hoặc tài liệu có dấu hiệu giả mạo:

- Không tự chỉnh sửa tài liệu để khớp lệnh.
- Không yêu cầu khách hàng chỉ gửi trang có thông tin phù hợp mà bỏ trang mâu thuẫn.
- Chuyển kiểm tra theo cấp kiểm soát/tuân thủ phù hợp.
- Lưu dấu vết phiên bản nhận được, người tiếp nhận và kết quả xác minh.
- Chỉ tiếp tục khi có bằng chứng đủ và quyết định theo thẩm quyền.

## 6. Mã mục đích và nội dung trong thông điệp thanh toán

Một số quốc gia, đồng tiền, ngân hàng nhận hoặc mạng thanh toán yêu cầu mã mục đích (purpose code), mã loại hình giao dịch hoặc dữ liệu báo cáo. Mã này thường có danh mục riêng theo tuyến và có thể thay đổi. Ngân hàng cần dùng đúng danh mục đang hiệu lực, không tự tạo mã hoặc sao chép mã của giao dịch khác.

### Mã mục đích và diễn giải tự do

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Mã mục đích | Phân loại giao dịch theo danh mục quy định của tuyến | Mã thanh toán hàng hóa/dịch vụ theo danh mục được hỗ trợ |
| Diễn giải thanh toán | Mô tả ngắn để người nhận phân bổ | Số hóa đơn và kỳ dịch vụ |
| Số tham chiếu | Liên kết với nghĩa vụ cụ thể | Invoice number, contract number, student ID |
| Thông tin pháp lý/báo cáo | Bổ sung dữ liệu theo yêu cầu của quốc gia hoặc ngân hàng nhận | Mã số thuế, quốc gia cư trú hoặc định danh theo tuyến |

Không dùng diễn giải tự do để thay cho mã mục đích bắt buộc. Ngược lại, mã mục đích đúng nhưng nội dung thanh toán trống hoặc sai tham chiếu vẫn có thể khiến người nhận không đối chiếu được khoản tiền.

### Dữ liệu trong thông điệp ngân hàng

Thông điệp thanh toán có thể được truyền qua SWIFT hoặc mạng thanh toán tương ứng. Tùy tuyến, dữ liệu có thể nằm trong thông điệp MT103, thông điệp ISO 20022 như pacs.008 hoặc cấu trúc riêng của hệ thống. Nhân viên nghiệp vụ cần hiểu ý nghĩa dữ liệu, không cần suy đoán vị trí trường nếu tuyến không hỗ trợ.

Các nhóm thông tin cần được giữ nhất quán:

- Người trả tiền và tài khoản nguồn.
- Người thụ hưởng và tài khoản nhận.
- Ngân hàng thụ hưởng và ngân hàng trung gian nếu có.
- Số tiền/loại tiền và ngày giá trị.
- Phí và chỉ dẫn phân bổ phí.
- Nội dung thanh toán và tham chiếu hóa đơn/hợp đồng.
- Mã mục đích, thông tin báo cáo hoặc thông tin bổ sung theo yêu cầu.
- Mã tham chiếu ngân hàng và định danh theo dõi giao dịch; ví dụ UETR nếu giao dịch SWIFT gpi/tuyến hỗ trợ.

Thông điệp phải phản ánh đúng chỉ thị đã được khách hàng phê duyệt. Nếu ngân hàng phải sửa dữ liệu vì lỗi định dạng hoặc yêu cầu từ ngân hàng nhận, cần lưu nội dung trước/sau sửa, căn cứ và người duyệt. Không sửa mục đích hoặc người thụ hưởng theo suy đoán để lệnh được đi tiếp.

## 7. Kiểm soát ngoại hối, tuân thủ và nguồn tiền

Chứng từ mục đích là một phần của kiểm soát giao dịch. Ngân hàng cần đánh giá giao dịch có phù hợp quy định ngoại hối, điều kiện chuyển tiền, phòng chống rửa tiền, cấm vận và chính sách quản trị rủi ro hay không.

Các nhóm kiểm tra có thể gồm:

- Khách hàng có quyền thực hiện giao dịch và tài khoản nguồn có được phép sử dụng không.
- Mục đích chuyển tiền có thuộc nhóm được phép theo quy định hiện hành không.
- Có cần giấy phép, chấp thuận, đăng ký hoặc tài liệu chuyên ngành không.
- Nguồn tiền có phù hợp với quy mô và mục đích giao dịch không.
- Người thụ hưởng, ngân hàng nhận, ngân hàng trung gian và quốc gia liên quan có phát sinh cảnh báo cấm vận/sàng lọc không.
- Thông tin các bên có trùng khớp với dữ liệu khách hàng và hồ sơ KYC không.
- Có dấu hiệu chia nhỏ giao dịch, thanh toán lặp bất thường hoặc sử dụng chứng từ không nhất quán không.

Một giao dịch có chứng từ thương mại đầy đủ vẫn có thể cần kiểm tra tuân thủ bổ sung. Ngược lại, giao dịch cá nhân hợp lệ có thể không cần bộ chứng từ thương mại. Không đồng nhất “có hóa đơn” với “được phép chuyển tiền”; quyết định phải dựa trên toàn bộ điều kiện áp dụng.

### Nguồn tiền và mục đích

Nguồn tiền trả lời tiền từ đâu; mục đích trả lời tiền được chuyển để làm gì. Hai thông tin này có liên hệ nhưng khác nhau. Ví dụ, khách hàng có tiền từ thu nhập hợp pháp nhưng vẫn cần chứng minh khoản chuyển ra nước ngoài phù hợp với mục đích được phép. Ngược lại, hóa đơn hợp lệ không tự chứng minh nguồn tiền của khách hàng.

Khi cần kiểm tra nguồn tiền, tài liệu có thể gồm sao kê, chứng từ thu nhập, hợp đồng bán tài sản hoặc chứng từ nhận tiền hợp pháp tùy trường hợp. Chỉ yêu cầu tài liệu cần thiết theo mức độ rủi ro và chính sách; không yêu cầu tràn lan ngoài căn cứ.

### Khi hồ sơ phải chuyển cấp

Chuyển cấp tuân thủ/kiểm soát khi:

- Mục đích không rõ hoặc có dấu hiệu không phù hợp quy định.
- Chứng từ mâu thuẫn, có dấu hiệu sửa chữa hoặc không xác minh được.
- Có cảnh báo sàng lọc cần phân tích.
- Giá trị, tần suất hoặc quốc gia nhận khác thường so với hồ sơ khách hàng.
- Giao dịch có cấu trúc phức tạp như nhiều bên thanh toán, chuyển qua nhiều ngân hàng hoặc trả thay.
- Có yêu cầu ngoại lệ về chứng từ, hạn mức hoặc thời hạn.

Trong thời gian chờ, lệnh phải có trạng thái và người phụ trách. Không báo khách hàng “đã chuyển” khi ngân hàng mới tiếp nhận hoặc đang thẩm định.

## 8. Tỷ giá, phí và số tiền ghi Nợ

Khách hàng thường yêu cầu chuyển một số tiền bằng ngoại tệ trong khi tài khoản nguồn là VND hoặc loại tiền khác. Ngân hàng cần xác định số tiền ngoại tệ người nhận dự kiến nhận, số tiền quy đổi, phí và tổng số tiền ghi Nợ.

### Ví dụ quy đổi và phí

Giả sử khách hàng chuyển 10.000 USD từ tài khoản VND. Tỷ giá bán được ngân hàng báo và khách hàng chấp thuận là 25.000 VND/USD. Phí chuyển tiền do người gửi chịu là 200.000 VND; giả định không có thuế hoặc phí khác:

| Thành phần | Số tiền |
|---|---:|
| Tiền gốc chuyển | 10.000 USD |
| Tỷ giá áp dụng | 25.000 VND/USD |
| Giá trị quy đổi tiền gốc | 250.000.000 VND |
| Phí ngân hàng gửi | 200.000 VND |
| Tổng ghi Nợ tài khoản VND | 250.200.000 VND |

Nếu số dư khả dụng trước giao dịch là 300.000.000 VND, số dư dự kiến sau khi ghi Nợ là 49.800.000 VND. Phép tính này giả định phí được thu bằng VND và không có phí đại lý/thuế khác ghi Nợ tài khoản. Nếu phí được thu bằng ngoại tệ hoặc ngân hàng áp dụng khoản phí bổ sung, tổng ghi Nợ phải tính lại theo biểu phí và tỷ giá có hiệu lực.

### Hiệu lực tỷ giá

Hồ sơ cần lưu:

- Tỷ giá được báo và thời điểm báo.
- Thời hạn khách hàng có thể chấp thuận.
- Tỷ giá cuối cùng được dùng khi ghi Nợ/chuyển đổi.
- Số tiền ngoại tệ và số tiền nội tệ tương ứng.
- Quy tắc xử lý khi lệnh bị sửa, hết hạn hoặc bị từ chối.
- Cách xử lý chênh lệch nếu giao dịch bị trả về bằng ngoại tệ sau khi đã quy đổi.

Nếu báo giá hết hiệu lực trước khi lệnh được chấp nhận, cần báo giá lại và lấy xác nhận theo quy tắc. Không dùng tỷ giá cũ chỉ vì khách hàng đã nhập lệnh trước đó nếu điều khoản không bảo lưu tỷ giá.

### Phân bổ phí OUR, SHA và BEN

| Chỉ dẫn phí | Bản chất phổ biến | Điều cần thông báo |
|---|---|---|
| OUR | Người chuyển chịu phí theo thỏa thuận/tuyến | Tổng chi phí người gửi có thể chịu; cần lưu ý phí phát sinh của ngân hàng trung gian/nhận theo điều kiện tuyến |
| SHA | Người gửi chịu phí ngân hàng gửi; phí ngân hàng trung gian/nhận thường do người thụ hưởng chịu | Số tiền người nhận có thể thấp hơn số tiền lệnh |
| BEN | Phí được khấu trừ vào số tiền người thụ hưởng nhận theo tuyến hỗ trợ | Người nhận nhận ròng sau khấu trừ; cần kiểm tra sản phẩm có cho phép |

Tên gọi và cách thực hiện có thể khác theo tuyến, hợp đồng ngân hàng đại lý và loại thanh toán. Không cam kết người thụ hưởng nhận đủ số tiền chỉ dựa trên lựa chọn OUR nếu tuyến vẫn có khoản phí không thể kiểm soát trước. Thông báo cho khách hàng về phí ngân hàng gửi, phí trung gian dự kiến và phí ngân hàng nhận nếu có thông tin.

### Phí và số tiền trên chứng từ

Chứng từ thương mại có thể quy định phí do bên mua hoặc bên bán chịu. Cần phân biệt:

- Số tiền nghĩa vụ theo hóa đơn/hợp đồng.
- Số tiền gốc trong lệnh chuyển.
- Phí ngân hàng và phí đại lý.
- Số tiền ròng dự kiến người thụ hưởng nhận.

Không cộng phí ngân hàng vào số tiền hóa đơn nếu hóa đơn không quy định khoản đó. Nếu khách hàng muốn chuyển thêm phí để người nhận nhận đủ tiền, cần thể hiện đúng chỉ dẫn phí và số tiền theo sản phẩm.

## 9. Xử lý thanh toán một phần, nhiều hóa đơn và chuyển tiền trả thay

Một lệnh có thể thanh toán một phần nghĩa vụ hoặc thanh toán nhiều nghĩa vụ cùng lúc nếu ngân hàng và tuyến hỗ trợ. Cần có bảng phân bổ rõ để tránh trả trùng hoặc không xác định được khoản nào đã thanh toán.

### Một hóa đơn thanh toán nhiều lần

Ví dụ hóa đơn INV-2026-015 có giá trị 18.000 USD. Khách hàng đã thanh toán 5.000 USD và được giảm trừ 1.000 USD. Số còn phải trả là 12.000 USD:

| Lần thanh toán | Số tiền | Tham chiếu | Số còn phải trả sau thanh toán |
|---|---:|---|---:|
| Giá trị hóa đơn ban đầu | 18.000 USD | INV-2026-015 | 18.000 USD |
| Thanh toán lần 1 | 5.000 USD | INV-2026-015 / part 1 | 13.000 USD |
| Giảm trừ được xác nhận | -1.000 USD | Credit note CN-2026-004 | 12.000 USD |
| Thanh toán lần 2 | 12.000 USD | INV-2026-015 / final | 0 USD |

Khi nhận lệnh lần 2, ngân hàng phải kiểm tra lịch sử thanh toán và chứng từ giảm trừ. Không dùng hóa đơn gốc 18.000 USD để cho phép chuyển 18.000 USD lần nữa.

### Một lệnh thanh toán nhiều hóa đơn

Nếu khách hàng chuyển tổng 25.000 USD để thanh toán ba hóa đơn, cần có bảng kê phân bổ:

| Hóa đơn | Số còn phải trả | Số phân bổ trong lệnh |
|---|---:|---:|
| INV-A | 8.000 USD | 8.000 USD |
| INV-B | 10.000 USD | 10.000 USD |
| INV-C | 7.000 USD | 7.000 USD |
| **Tổng** | **25.000 USD** | **25.000 USD** |

Tổng bảng kê phải bằng số tiền lệnh. Nếu phí ngân hàng không thuộc nghĩa vụ hóa đơn, không đưa vào tổng phân bổ hóa đơn. Nội dung chuyển tiền cần chứa tham chiếu đủ để người nhận nhận diện cả ba hóa đơn hoặc dẫn chiếu bảng kê.

### Thanh toán thay

Người chuyển có thể thanh toán nghĩa vụ cho một cá nhân/doanh nghiệp khác trong trường hợp được phép. Khi đó cần xác định:

- Ai là bên có nghĩa vụ trên hợp đồng/hóa đơn?
- Ai là người thực tế chuyển tiền?
- Quan hệ hoặc căn cứ nào cho phép thanh toán thay?
- Người thụ hưởng có xác nhận chấp nhận khoản thanh toán từ bên thứ ba không?
- Hồ sơ ngoại hối/thuế/tuân thủ có yêu cầu thêm tài liệu không?

Không tự động từ chối mọi khoản thanh toán thay, nhưng cũng không chấp nhận chỉ vì người chuyển nói rằng họ thanh toán hộ. Phải có căn cứ phù hợp với loại giao dịch và quy định.

## 10. Thông tin và chứng từ đối với chuyển tiền đến

Khi nhận tiền từ nước ngoài, ngân hàng Việt Nam cần xác định người thụ hưởng, số tiền, loại tiền, ngân hàng gửi, nội dung thanh toán và các yêu cầu kiểm tra trước khi ghi Có. Chứng từ có thể được yêu cầu nếu nội dung điện thanh toán chưa đủ rõ hoặc giao dịch thuộc nhóm cần chứng minh mục đích/điều kiện nhận tiền.

### Dữ liệu nhận từ ngân hàng gửi

- Tên người chuyển và thông tin tài khoản nếu có.
- Tên người thụ hưởng và tài khoản nhận.
- Ngân hàng gửi, ngân hàng trung gian và mã tham chiếu.
- Số tiền, loại tiền, ngày giá trị và chỉ dẫn phí.
- Nội dung thanh toán/remittance information.
- Mã mục đích hoặc dữ liệu tuân thủ theo tuyến.
- Định danh giao dịch như UETR nếu tuyến SWIFT gpi hỗ trợ.

### Khi nào cần yêu cầu bổ sung chứng từ

Ngân hàng có thể yêu cầu giải trình hoặc chứng từ khi:

- Nội dung chuyển tiền quá chung chung hoặc không xác định được bản chất.
- Tên người chuyển/người nhận không khớp hồ sơ hoặc có bên thứ ba.
- Khoản tiền có dấu hiệu là thanh toán hàng hóa, dịch vụ, vay, đầu tư hoặc mục đích cần tài liệu chuyên biệt.
- Có cảnh báo tuân thủ hoặc yêu cầu từ ngân hàng đại lý/ngân hàng gửi.
- Không xác định được người thụ hưởng hoặc tài khoản nhận.
- Có khác biệt về số tiền, loại tiền hoặc tham chiếu so với hồ sơ đã có.

Trong thời gian chờ, tiền có thể ở trạng thái chờ xử lý/chờ chứng từ theo quy định và điều kiện sản phẩm. Không ghi Có khả dụng nếu chưa đủ điều kiện; nếu có ghi Có tạm hoặc ghi Có có hạn chế, phải thể hiện đúng trạng thái và quyền sử dụng. Nếu quyết định hoàn trả, cần có căn cứ, mã giao dịch gốc và thông tin ngân hàng gửi.

### Ví dụ chuyển tiền đến có nội dung chưa rõ

Tài khoản doanh nghiệp nhận 40.000 USD từ nước ngoài, nội dung chỉ ghi PAYMENT. Ngân hàng chưa xác định được đây là thanh toán hóa đơn, khoản vay hay góp vốn. Cần:

1. Tra cứu thông tin điện thanh toán và ngân hàng gửi.
2. Liên hệ khách hàng thụ hưởng để yêu cầu giải trình mục đích.
3. Yêu cầu chứng từ phù hợp với bản chất khách hàng khai báo.
4. Kiểm tra người chuyển, người nhận, số tiền và điều kiện ngoại hối/tuân thủ.
5. Quyết định ghi Có, ghi Có có hạn chế, tiếp tục giữ hoặc hoàn trả theo quy định và chính sách.

Không tự gán mục đích thương mại chỉ vì người thụ hưởng là doanh nghiệp. Cũng không tự ghi Có khả dụng chỉ vì tiền đã đến tài khoản nostro nếu các điều kiện kiểm soát của khoản nhận chưa hoàn tất.

## 11. Trạng thái xử lý hồ sơ và lệnh thanh toán

Hồ sơ chứng từ và lệnh thanh toán cần có trạng thái riêng. Một hồ sơ đã đủ chứng từ không có nghĩa tiền đã được gửi; một lệnh đã gửi không có nghĩa người thụ hưởng đã được ghi Có.

| Trạng thái | Ý nghĩa | Việc tiếp theo |
|---|---|---|
| Nháp | Khách hàng đang nhập dữ liệu | Hoàn thiện thông tin và chứng từ |
| Đã tiếp nhận | Ngân hàng nhận lệnh và tài liệu | Kiểm tra đầy đủ và hợp lệ |
| Chờ bổ sung | Thiếu trường/chứng từ hoặc cần giải trình | Gửi yêu cầu cụ thể và theo dõi thời hạn |
| Đang kiểm tra | Đang kiểm tra mục đích, chứng từ, ngoại hối và tuân thủ | Hoàn tất đánh giá hoặc chuyển cấp |
| Chờ phê duyệt | Hồ sơ đủ điều kiện nhưng cần cấp duyệt | Người có thẩm quyền xem xét |
| Đã phê duyệt | Lệnh được phép tiếp tục theo điều kiện đã duyệt | Kiểm tra tỷ giá, phí, số dư và cut-off |
| Đã ghi Nợ nguồn | Tài khoản khách hàng đã giảm | Theo dõi chuyển tiền và tài khoản thanh toán |
| Đã gửi ngân hàng đại lý | Thông điệp đã được gửi đi | Theo dõi xác nhận tiếp nhận và trạng thái |
| Đang xử lý trung gian | Tiền đang qua ngân hàng trung gian/tuyến thanh toán | Tra cứu tham chiếu và thời gian dự kiến |
| Đã thanh toán/đã ghi Có người nhận | Có bằng chứng phù hợp về kết quả cuối | Đối chiếu phí, số tiền ròng và đóng hồ sơ |
| Bị từ chối | Ngân hàng hoặc đối tác từ chối | Xác định lý do và cách hoàn tiền |
| Đang sửa điện/repair | Ngân hàng nhận yêu cầu sửa dữ liệu | Xác minh nội dung sửa và phê duyệt |
| Đang hoàn trả | Khoản tiền bị trả về | Theo dõi số tiền, phí, tỷ giá và ghi Có lại khách hàng |
| Chưa rõ kết quả | Chưa xác định được giao dịch đã đến đâu | Tra cứu mã gốc, không gửi lệnh mới gây trùng |

Các nhãn trạng thái trên là mô hình nghiệp vụ tham khảo. Tên thực tế phụ thuộc ngân hàng và tuyến thanh toán. Khi nghiệm thu, cần xác định bằng chứng của từng trạng thái và mốc nào làm thay đổi số dư.

## 12. Ghi sổ, biến động số dư và xử lý hoàn trả

Chuyển tiền quốc tế có thể có nhiều mốc: ghi Nợ tài khoản khách hàng, chuyển đổi ngoại tệ, ghi nhận khoản phải trả/nostro, ngân hàng đại lý xử lý và ngân hàng thụ hưởng ghi Có. Không dùng một trạng thái “đã gửi” để kết luận tất cả các mốc đã hoàn tất.

### Ví dụ ghi Nợ tài khoản nguồn

Giả sử khách hàng chuyển 10.000 USD từ tài khoản VND với tỷ giá 25.000 VND/USD, phí gửi 200.000 VND. Nếu ngân hàng ghi Nợ ngay khi chấp nhận thanh toán:

- Tài khoản VND khách hàng giảm 250.000.000 VND tiền quy đổi.
- Tài khoản VND giảm thêm 200.000 VND phí.
- Tổng số dư sổ cái khách hàng giảm 250.200.000 VND.
- Nghĩa vụ thanh toán ngoại tệ được theo dõi qua tài khoản kế toán/nostro phù hợp.

Nếu ngân hàng chỉ giữ tiền trước khi ghi Nợ, số dư sổ cái chưa giảm nhưng số dư khả dụng giảm theo khoản giữ. Khi ghi Nợ, khoản giữ phải được giải phóng hoặc chuyển trạng thái tương ứng để không làm giảm khả dụng hai lần.

### Giao dịch bị từ chối trước khi gửi

Nếu hồ sơ bị từ chối trước khi ghi Nợ:

- Không ghi Nợ tiền gốc.
- Không ghi phí nếu điều kiện thu phí chưa phát sinh.
- Nếu có khoản giữ, giải phóng theo quy tắc.
- Lưu lý do từ chối và thông báo khách hàng.

### Giao dịch bị trả về sau khi đã ghi Nợ

Nếu ngân hàng đã ghi Nợ VND và mua/chuyển 10.000 USD nhưng giao dịch bị trả về:

- Xác định số USD thực nhận lại và phí bị khấu trừ trên tuyến.
- Xác định số tiền quy đổi khi ghi Có lại khách hàng theo điều khoản và chính sách tỷ giá.
- Phân biệt hoàn lại tiền gốc với hoàn phí.
- Xử lý chênh lệch tỷ giá nếu có theo chính sách, không tự mặc định dùng tỷ giá ban đầu.
- Liên kết bút toán hoàn trả với giao dịch chuyển gốc và mã tham chiếu.

Ví dụ, ngân hàng nhận lại đủ 10.000 USD nhưng có phí đại lý 25 USD đã bị khấu trừ. Nếu phí đó do khách hàng chịu theo chỉ dẫn và điều khoản, số ngoại tệ hoàn về có thể là 9.975 USD. Nếu ngân hàng phải chịu phí do lỗi của mình, cách ghi nhận khác. Số tiền ghi Có VND còn phụ thuộc tỷ giá và điều khoản hoàn trả đã công bố.

### Bút toán minh họa

Bút toán cụ thể phụ thuộc mô hình kế toán ngoại tệ, tài khoản nostro và cách ngân hàng ghi nhận phí. Ở mức nghiệp vụ, cần bảo đảm:

- Ghi Nợ tiền gửi khách hàng đúng số tiền quy đổi và phí.
- Ghi nhận nghĩa vụ thanh toán ngoại tệ và tài khoản nostro/clearing phù hợp.
- Phí ngân hàng được ghi nhận riêng, không nhập nhằng với tiền gốc.
- Khi trả về, ghi nhận khoản tiền thực nhận lại, phí bị khấu trừ và khoản hoàn cho khách hàng theo căn cứ.
- Mọi bút toán đảo/hoàn phải liên kết với giao dịch gốc, không xóa lịch sử.

Không tự dùng một cặp Nợ/Có đơn giản cho mọi giao dịch nhiều loại tiền nếu chưa xác định tài khoản ngoại tệ, tỷ giá ghi sổ và tài khoản chênh lệch tỷ giá.

## 13. Gửi lại cùng lệnh và hai lệnh thanh toán độc lập

Người chuyển có thể gửi lại do mất phản hồi. Ngân hàng phải xác định đó là lần gửi lại của cùng chỉ thị hay một yêu cầu thanh toán mới. Việc phân biệt dựa trên mã lệnh gốc, khóa chống gửi trùng, chứng từ và ý định độc lập; không chỉ dựa vào số tiền hoặc người nhận.

### Một lệnh được gửi lại

Khách hàng gửi lệnh thanh toán hóa đơn INV-2026-015 trị giá 10.000 USD. Ngân hàng đã ghi Nợ và gửi thông điệp nhưng kênh không nhận phản hồi. Khách hàng gửi lại cùng mã lệnh và khóa chống gửi trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | FX-2026-015 | FX-2026-015 |
| Khóa chống gửi trùng | IDEM-FX-015 | IDEM-FX-015 |
| Chứng từ nghĩa vụ | INV-2026-015 | INV-2026-015 |
| Mã request | REQ-01 | REQ-02 |
| Mã thanh toán | PAY-INT-015 | Trả lại PAY-INT-015 |
| Mã tham chiếu tuyến | UETR/Bank Ref gốc nếu có | Tra cứu lại tham chiếu gốc |
| Bút toán ghi Nợ nguồn | JRN-015 | Không tạo bộ mới |
| Tác động tài chính | Ghi Nợ tiền gốc và phí một lần | 0 bổ sung |

Lần gửi lại phải trả về trạng thái của giao dịch gốc. Không mua ngoại tệ, ghi Nợ hoặc gửi thông điệp thanh toán lần hai cho cùng chỉ thị.

### Hai lệnh độc lập

Nếu khách hàng chủ động thanh toán hai nghĩa vụ độc lập, ví dụ hai hóa đơn khác nhau cùng trị giá 10.000 USD cho cùng một nhà cung cấp, phải có hai mã lệnh, hai bộ tham chiếu/chứng từ hoặc bằng chứng phân bổ độc lập. Mỗi lệnh có kiểm tra mục đích, số còn phải trả, tỷ giá, phí, quyền và bút toán riêng.

Nếu hai lệnh cùng dùng một hóa đơn duy nhất, ngân hàng cần kiểm tra liệu đó là thanh toán theo nhiều đợt được phép hay nguy cơ trả trùng. Hai mã lệnh khác nhau chưa đủ để chứng minh hai nghĩa vụ khác nhau.

### Kiểm tra thanh toán trùng hóa đơn

- Tổng số đã thanh toán theo lịch sử ngân hàng.
- Số tiền đã thanh toán qua ngân hàng khác nếu khách hàng khai báo và có chứng từ.
- Khoản giảm trừ/credit note.
- Số còn phải trả theo hợp đồng/hóa đơn.
- Mã tham chiếu và kỳ thanh toán của lệnh hiện tại.

Nếu chứng từ thể hiện cùng nghĩa vụ nhưng khách hàng khẳng định có hai đợt thanh toán, cần bảng phân bổ/điều khoản tiến độ hoặc xác nhận của bên nhận. Không tự gộp hai lệnh hợp lệ; cũng không chấp nhận hai lệnh cùng thanh toán vượt nghĩa vụ chỉ vì có hai request ID.

## 14. Ngoại lệ thường gặp và cách xử lý

| Ngoại lệ | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Thiếu mục đích | Chỉ ghi “payment” hoặc “personal” | Yêu cầu khai báo cụ thể và chứng từ phù hợp |
| Mục đích không khớp chứng từ | Lệnh ghi học phí nhưng tài liệu là hóa đơn dịch vụ | Yêu cầu sửa khai báo hoặc bổ sung căn cứ đúng bản chất; không tự sửa |
| Tên người thụ hưởng khác hóa đơn | Hóa đơn ghi công ty A, tài khoản nhận đứng tên công ty B | Xác minh quan hệ, ủy quyền hoặc chỉ dẫn thanh toán hợp lệ |
| Sai IBAN/số tài khoản | Định dạng không hợp lệ hoặc tên người nhận không khớp | Dừng gửi, xác minh với khách hàng/ngân hàng nhận theo kênh được phép |
| Sai BIC/ngân hàng trung gian | Tuyến không nhận đồng tiền hoặc mã ngân hàng sai | Kiểm tra tuyến và sửa theo xác nhận, lưu lịch sử thay đổi |
| Số tiền vượt nghĩa vụ | Lệnh cao hơn số còn phải trả | Yêu cầu giải trình, chứng từ bổ sung hoặc sửa số tiền |
| Hóa đơn đã thanh toán | Lịch sử có giao dịch trước đó | Tính lại số còn phải trả, ngăn thanh toán trùng |
| Chứng từ hết hiệu lực/bị thay thế | Có hóa đơn điều chỉnh hoặc hợp đồng mới | Dùng phiên bản hiệu lực và lưu liên kết tài liệu |
| Thiếu chứng từ ngoại hối/chấp thuận | Mục đích yêu cầu hồ sơ chuyên ngành | Chuyển bổ sung/kiểm tra cấp có thẩm quyền; chưa gửi khi điều kiện chưa đủ |
| Cảnh báo tuân thủ | Tên/ngân hàng/quốc gia khớp cảnh báo | Chuyển tuyến kiểm soát; xử lý theo kết quả, không bỏ qua cảnh báo |
| Tỷ giá hết hiệu lực | Khách hàng chấp thuận sau thời gian báo giá | Báo giá lại và lấy xác nhận theo quy tắc |
| Phí OUR/SHA/BEN không phù hợp | Khách hàng kỳ vọng nhận ròng khác với tuyến | Giải thích phí, xác nhận lại chỉ dẫn và số tiền dự kiến |
| Ngân hàng nhận yêu cầu sửa điện | Thiếu dữ liệu hoặc nội dung không rõ | Kiểm tra với hồ sơ gốc, phê duyệt sửa và lưu bản trước/sau |
| Giao dịch bị từ chối | Sai tài khoản, thiếu thông tin hoặc không được chấp nhận | Xác định tiền đã ở đâu, phí và tỷ giá hoàn; thông báo đúng trạng thái |
| Giao dịch chưa rõ kết quả | Timeout sau khi gửi | Tra cứu mã gốc/UETR nếu có; không gửi lệnh mới |
| Chuyển tiền đến chưa rõ mục đích | Điện nhận thiếu remittance info | Yêu cầu người thụ hưởng giải trình/chứng từ; ghi Có theo điều kiện |
| Thanh toán thay không có căn cứ | Người chuyển khác bên có nghĩa vụ | Yêu cầu tài liệu xác nhận quan hệ/căn cứ thanh toán thay |
| Nhiều hóa đơn nhưng tổng không khớp | Bảng phân bổ khác số tiền lệnh | Yêu cầu bảng kê sửa và đối chiếu lại tổng |

## 15. Đối soát và theo dõi giao dịch quốc tế

Đối soát cần nối hồ sơ khách hàng, chỉ thị thanh toán, chứng từ, thông điệp ngân hàng, tài khoản nguồn, tài khoản nostro/clearing, phí và kết quả tại ngân hàng thụ hưởng.

### Bộ dữ liệu cần đối chiếu

1. **Hồ sơ khách hàng**: CIF, chủ tài khoản, người lập lệnh, người phê duyệt và quyền giao dịch.
2. **Chỉ thị thanh toán**: mã lệnh, tài khoản nguồn, người thụ hưởng, ngân hàng nhận, số tiền, loại tiền và ngày giá trị.
3. **Mục đích/chứng từ**: loại mục đích, mã mục đích, số hợp đồng/hóa đơn, tổng nghĩa vụ và số còn phải trả.
4. **Tỷ giá/phí**: báo giá, thời điểm hiệu lực, số tiền quy đổi, chỉ dẫn OUR/SHA/BEN và phí thực tế.
5. **Bút toán nguồn**: hold, ghi Nợ tiền gốc, phí và bút toán điều chỉnh.
6. **Thông điệp thanh toán**: mã tham chiếu ngân hàng, thông điệp gửi, phản hồi, yêu cầu sửa điện và UETR nếu có.
7. **Nostro/clearing**: số tiền ghi Nợ/Có, ngày giá trị, phí ngân hàng đại lý và khoản đang treo.
8. **Kết quả thụ hưởng**: xác nhận đã ghi Có, bị từ chối, đang xử lý hoặc hoàn trả.
9. **Sao kê/thông báo**: số tiền ghi Nợ khách hàng, số tiền ròng người nhận và trạng thái đã thông báo.

### Câu hỏi đối soát

- Mục đích trên lệnh có khớp với hợp đồng/hóa đơn và quy định áp dụng không?
- Người thụ hưởng trên lệnh có đúng bên nhận nghĩa vụ hoặc có căn cứ thanh toán thay không?
- Số tiền có khớp số còn phải trả sau các lần thanh toán/giảm trừ không?
- Mã mục đích và nội dung thanh toán có được truyền đúng tuyến không?
- Tỷ giá áp dụng có đúng báo giá khách hàng chấp thuận và thời điểm hiệu lực không?
- Tổng ghi Nợ khách hàng có khớp tiền gốc quy đổi và phí không?
- Phí ngân hàng trung gian có khớp chỉ dẫn và sao kê đại lý không?
- Tiền đã rời tài khoản nostro chưa; có xác nhận ngân hàng nhận/ghi Có không?
- Giao dịch có bị trả về hoặc yêu cầu sửa điện không?
- Nếu chưa rõ kết quả, mã gốc và UETR/Bank Ref có được dùng để truy tìm không?
- Có giao dịch gửi lại hoặc thanh toán trùng cùng hóa đơn không?
- Bút toán hoàn trả có khớp số ngoại tệ thực nhận, phí và tỷ giá hoàn không?

### Giao dịch chưa rõ kết quả

Nếu khách hàng không nhận được xác nhận nhưng tài khoản đã bị ghi Nợ, cần:

1. Giữ nguyên mã lệnh và khóa chống gửi trùng.
2. Kiểm tra trạng thái giao dịch trong hệ thống thanh toán và mã tham chiếu ngân hàng.
3. Tra cứu UETR qua SWIFT gpi nếu giao dịch và ngân hàng tham gia hỗ trợ; nếu không, dùng Bank Reference và kênh tra soát tương ứng.
4. Kiểm tra tài khoản nostro/clearing và phí đã phát sinh.
5. Yêu cầu ngân hàng đại lý/ngân hàng nhận xác nhận trạng thái nếu cần.
6. Nếu đã thanh toán/ghi Có, cập nhật kết quả cho lệnh gốc; không gửi lại.
7. Nếu bị từ chối/hoàn trả, xử lý tiền về và phí theo chứng từ thực tế.
8. Nếu chưa kết luận được, giữ trạng thái chưa rõ, có người phụ trách và thời hạn; không tạo lệnh mới với mã khác.

## 16. Tải cao, độ trễ và tính đúng của số dư

Cuối tháng, cuối năm hoặc thời điểm đến hạn thanh toán thương mại, số lượng lệnh quốc tế có thể tăng. Nghiệp vụ phải giữ được tính đúng của hồ sơ, tỷ giá, phí, số dư và trạng thái giao dịch.

### Yêu cầu độ trễ

Đo riêng:

- Thời gian kiểm tra dữ liệu bắt buộc và tính hợp lệ của tài khoản/ngân hàng nhận.
- Thời gian kiểm tra mục đích, chứng từ và sàng lọc tuân thủ.
- Thời gian báo giá, khách hàng chấp thuận tỷ giá và khóa tỷ giá theo quy tắc.
- Thời gian phê duyệt và ghi Nợ tài khoản nguồn.
- Thời gian tạo/gửi thông điệp thanh toán.
- Thời gian nhận phản hồi ngân hàng đại lý và xác định trạng thái cuối.
- Thời gian tra soát giao dịch chưa rõ và xử lý hoàn trả.

SLA cần có ngưỡng P95/P99 theo kênh, đồng tiền, quốc gia và thời điểm cut-off. Ví dụ minh họa, xác thực dữ liệu lệnh nội bộ có thể đặt mục tiêu P95 không quá 2 giây, P99 không quá 5 giây; thời gian chuyển qua ngân hàng đại lý phụ thuộc tuyến và lịch làm việc, cần SLA riêng. Các con số chính thức phải được ngân hàng xác định theo năng lực và cam kết, không phải chuẩn chung cho mọi giao dịch quốc tế.

### Tính đúng số dư và tỷ giá

- Một lệnh chỉ ghi Nợ tiền gốc và phí một lần dù khách hàng gửi lại.
- Hai lệnh độc lập phải được kiểm tra số dư và hạn mức riêng; không gộp theo cùng người thụ hưởng.
- Khoản giữ phải giảm số dư khả dụng đúng một lần và được chuyển trạng thái/giải phóng khi ghi Nợ hoặc hủy.
- Tỷ giá phải gắn với đúng lệnh, thời điểm chấp thuận và thời hạn hiệu lực.
- Nếu tỷ giá hết hạn, phải lấy xác nhận mới trước khi ghi Nợ theo quy tắc.
- Phí gửi và phí đại lý phải được phân loại riêng; không làm sai số tiền gốc trên chứng từ.
- Hoàn trả phải căn cứ số ngoại tệ thực nhận, phí bị khấu trừ và quy tắc tỷ giá; không tự dùng lại số VND ban đầu.
- Không đánh dấu hoàn tất khi mới có bằng chứng gửi điện mà chưa có trạng thái thanh toán phù hợp.

### Đối soát khi tải cao hoặc sau gián đoạn

Sau khi hệ thống phục hồi, phải đối chiếu các lệnh đã ghi Nợ nhưng chưa gửi, đã gửi nhưng chưa nhận phản hồi, đã thanh toán nhưng chưa cập nhật kênh, bị trả về và đang chờ sửa điện. Danh sách ngoại lệ cần giữ mã lệnh, mã tham chiếu, UETR nếu có, số tiền, loại tiền, tài khoản nguồn, ngân hàng nhận, người phụ trách và thời hạn. Không xóa trạng thái chờ chỉ vì batch đã chạy xong.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| INTL-01 | Khách hàng lập lệnh chuyển quốc tế | Có đủ thông tin người chuyển, người thụ hưởng, tài khoản, ngân hàng nhận, loại tiền và số tiền |
| INTL-02 | Tuyến yêu cầu BIC/SWIFT hoặc IBAN | Kiểm tra định dạng và tính nhất quán với ngân hàng/quốc gia nhận |
| INTL-03 | Tuyến dùng mã ngân hàng nội địa | Thu thập đúng mã clearing/local code; không bắt buộc IBAN nếu tuyến không dùng |
| INTL-04 | Lệnh có mục đích chuyển tiền | Mục đích được khai báo rõ, phù hợp bản chất và thuộc nhóm được phép |
| INTL-05 | Mục đích cần mã purpose code | Dùng đúng danh mục/mã có hiệu lực theo tuyến; không tự tạo mã |
| INTL-06 | Có nội dung thanh toán/remittance info | Nội dung có tham chiếu nghĩa vụ đủ để người nhận phân bổ và không chứa dữ liệu nhạy cảm thừa |
| INTL-07 | Thanh toán hàng hóa/dịch vụ | Chứng từ chứng minh bên, nghĩa vụ, số tiền, đồng tiền và giai đoạn thanh toán |
| INTL-08 | Thanh toán học phí/y tế/cá nhân | Chứng từ phù hợp mục đích và quan hệ người chuyển-người thụ hưởng/người học/người bệnh |
| INTL-09 | Trả nợ/đầu tư/góp vốn | Có hợp đồng và chấp thuận/tài liệu chuyên ngành khi quy định yêu cầu |
| INTL-10 | Số tiền lệnh so với hóa đơn/hợp đồng | Không vượt số còn phải trả sau thanh toán trước và giảm trừ hợp lệ, trừ khi có căn cứ khác |
| INTL-11 | Một hóa đơn thanh toán nhiều lần | Theo dõi tổng đã trả và số còn lại; không trả trùng nghĩa vụ |
| INTL-12 | Một lệnh thanh toán nhiều hóa đơn | Bảng phân bổ khớp tổng lệnh; mỗi hóa đơn có tham chiếu riêng |
| INTL-13 | Thanh toán thay | Có căn cứ quan hệ/ủy quyền/chỉ dẫn phù hợp; người nhận và nghĩa vụ được xác định |
| INTL-14 | Chứng từ thiếu, mờ hoặc mâu thuẫn | Chuyển chờ bổ sung/kiểm tra; không tự điền hoặc sửa tài liệu |
| INTL-15 | Giao dịch cần kiểm soát ngoại hối/tuân thủ | Hoàn tất kiểm tra và phê duyệt theo quy định; cảnh báo chưa xử lý không bị bỏ qua |
| INTL-16 | Tỷ giá được báo cho khách hàng | Lưu tỷ giá, thời điểm, thời hạn hiệu lực và xác nhận của khách hàng |
| INTL-17 | Tỷ giá hết hiệu lực trước khi ghi Nợ | Báo giá lại và lấy xác nhận theo quy tắc; không dùng tỷ giá cũ trái điều khoản |
| INTL-18 | Chỉ dẫn phí OUR/SHA/BEN | Áp dụng đúng tuyến và biểu phí; thông báo khả năng khấu trừ phí đại lý |
| INTL-19 | Ghi Nợ tài khoản nguồn | Tổng ghi Nợ khớp tiền gốc quy đổi, phí và các khoản hợp lệ |
| INTL-20 | Lệnh được gửi qua ngân hàng đại lý | Có mã tham chiếu/thông điệp gửi; trạng thái gửi không bị coi nhầm là đã ghi Có người nhận |
| INTL-21 | Ngân hàng nhận yêu cầu sửa điện | Nội dung sửa được đối chiếu với hồ sơ, phê duyệt và lưu lịch sử trước/sau |
| INTL-22 | Giao dịch bị từ chối/hoàn trả | Xác định tiền thực nhận lại, phí, tỷ giá và số tiền ghi Có lại khách hàng theo quy tắc |
| INTL-23 | Giao dịch chuyển tiền đến thiếu mục đích | Yêu cầu giải trình/chứng từ; xử lý ghi Có có điều kiện/giữ/hoàn theo chính sách |
| INTL-24 | Một lệnh bị gửi lại cùng mã/khóa | Trả trạng thái gốc; không ghi Nợ, mua ngoại tệ, thu phí hoặc gửi điện lần hai |
| INTL-25 | Hai lệnh độc lập cùng người nhận/số tiền | Xử lý riêng khi có hai chỉ thị/nghĩa vụ độc lập; kiểm tra thanh toán trùng theo chứng từ |
| INTL-26 | Giao dịch chưa rõ kết quả | Tra cứu mã gốc, Bank Ref/UETR nếu có và nostro; không tạo lệnh mới |
| INTL-27 | Đối soát cuối ngày | Hồ sơ, tỷ giá, phí, bút toán nguồn, nostro, trạng thái ngân hàng nhận và sao kê khớp hoặc có ngoại lệ |
| INTL-28 | Tải cao | P95/P99 đáp ứng SLA; không ghi Nợ trùng, sai tỷ giá, sai phí hoặc mất giao dịch chờ |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — thanh toán một phần hóa đơn dịch vụ**

- Hóa đơn INV-2026-015 có giá trị 18.000 USD.
- Khách hàng đã thanh toán 5.000 USD và có credit note hợp lệ 1.000 USD.
- Khách hàng yêu cầu chuyển 12.000 USD.
- Kết quả đạt: số còn phải trả được tính là 12.000 USD; lệnh và nội dung thanh toán tham chiếu đúng hóa đơn/credit note; không cho phép chuyển vượt nghĩa vụ khi chưa có căn cứ.

**Tình huống 2 — học phí do người thân thanh toán**

- Người chuyển là cha/mẹ, người học đứng tên thư nhập học và hóa đơn học phí, trường ở nước ngoài là người thụ hưởng.
- Kết quả đạt: hồ sơ xác định được người học, trường, kỳ học, số tiền và quan hệ người chuyển-người học theo yêu cầu; không bắt buộc tên người chuyển phải trùng người học nếu có căn cứ thanh toán thay hợp lệ.

**Tình huống 3 — tỷ giá và phí**

- Khách hàng chuyển 10.000 USD từ VND, tỷ giá chấp thuận 25.000 VND/USD, phí gửi 200.000 VND.
- Kết quả đạt: tiền gốc quy đổi 250.000.000 VND; tổng ghi Nợ giả định 250.200.000 VND; nếu phí đại lý bị trừ thêm theo SHA/BEN, số tiền ròng người nhận được giải thích theo sao kê thực tế.

**Tình huống 4 — gửi lại cùng lệnh sau mất phản hồi**

- Lệnh FX-2026-015 đã ghi Nợ và gửi điện; kênh mất phản hồi; khách hàng gửi lại cùng mã lệnh/khóa chống gửi trùng.
- Kết quả đạt: tra cứu trạng thái PAY-INT-015; không ghi Nợ, thu phí hoặc gửi điện lần hai; cập nhật kết quả cho lệnh gốc.

**Tình huống 5 — hai lệnh độc lập cùng nhà cung cấp**

- Khách hàng có hai hóa đơn độc lập, mỗi hóa đơn 10.000 USD, cùng người thụ hưởng và cùng loại tiền.
- Kết quả đạt: hai lệnh có tham chiếu/chứng từ riêng và được kiểm tra độc lập; cả hai được xử lý nếu nghĩa vụ còn phải trả và điều kiện đáp ứng; không gộp theo người nhận.

**Tình huống 6 — chuyển tiền đến chưa rõ mục đích**

- Tài khoản doanh nghiệp nhận 40.000 USD với nội dung PAYMENT, chưa có chứng từ xác định nghĩa vụ.
- Kết quả đạt: yêu cầu giải trình và chứng từ phù hợp; kiểm tra người chuyển, mục đích, nguồn và điều kiện tuân thủ; chỉ ghi Có khả dụng hoặc hoàn trả theo quyết định có căn cứ.

## 18. Checklist rà soát thông tin và chứng từ chuyển tiền quốc tế

Khi tiếp nhận hoặc tra soát một lệnh, cần xác nhận:

1. Ai là người chuyển và ai là người thụ hưởng; có bên thứ ba hoặc thanh toán thay không?
2. Tên, số tài khoản/IBAN, BIC/SWIFT và mã ngân hàng nội địa có đúng tuyến không?
3. Số tiền, loại tiền, ngày giá trị và ngân hàng trung gian đã được xác định chưa?
4. Mục đích có mô tả đúng bản chất giao dịch và thuộc nhóm được phép không?
5. Mã mục đích, nội dung thanh toán và tham chiếu có nhất quán không?
6. Chứng từ có chứng minh quan hệ, nghĩa vụ, số tiền và thời hạn không?
7. Số tiền chuyển có khớp số còn phải trả sau các lần thanh toán/giảm trừ không?
8. Chứng từ có đủ trang, đúng phiên bản, đọc được và còn hiệu lực không?
9. Có cần giấy phép/chấp thuận, kiểm tra ngoại hối, nguồn tiền hoặc tuân thủ bổ sung không?
10. Tỷ giá được chấp thuận còn hiệu lực và tổng ghi Nợ đã được thông báo chưa?
11. Chỉ dẫn OUR/SHA/BEN có đúng mong muốn và điều kiện tuyến không?
12. Lệnh đã ghi Nợ, gửi ngân hàng đại lý, được ghi Có hay đang chưa rõ kết quả?
13. Có yêu cầu sửa điện, từ chối hoặc hoàn trả chưa; phí và tỷ giá hoàn được xử lý ra sao?
14. Đây là một lệnh gửi lại hay một nghĩa vụ/lệnh độc lập?
15. Hồ sơ, thông điệp, bút toán, nostro, phí và sao kê có thể đối chiếu được không?

Một lệnh chuyển tiền quốc tế được xử lý đúng khi ngân hàng chứng minh được **đúng người trả, đúng người nhận, đúng ngân hàng, đúng mục đích, đúng nghĩa vụ, đúng số tiền/loại tiền và đúng chứng từ; đồng thời theo dõi được tỷ giá, phí, bút toán và kết quả thanh toán đến cuối cùng**. Khi thông tin và chứng từ nhất quán, ngân hàng có thể giảm yêu cầu sửa điện, hạn chế thanh toán trùng, giải thích rõ số tiền ghi Nợ và xử lý có kiểm soát các giao dịch chưa rõ kết quả.
