# Đối chiếu thông tin khai báo với giấy tờ và nguồn xác minh

Trong quy trình nhận biết khách hàng (KYC), ngân hàng phải xác định người đang đề nghị mở hoặc sử dụng dịch vụ là ai, người đó có tư cách gì và thông tin khai báo có căn cứ đáng tin cậy hay không. Việc khách hàng điền đủ biểu mẫu hoặc tải lên một ảnh giấy tờ chưa đủ để kết luận hồ sơ đã được xác minh. Cần đối chiếu từng thông tin trọng yếu với giấy tờ phù hợp, kiểm tra tính hợp lệ của giấy tờ và sử dụng nguồn xác minh có thẩm quyền hoặc độ tin cậy tương xứng.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Nhận biết khách hàng**. Nội dung tập trung vào cách đối chiếu hồ sơ cá nhân và tổ chức, đánh giá sai lệch, xác minh người đại diện và chủ sở hữu hưởng lợi, xử lý trường hợp chưa đủ bằng chứng, cũng như xác định ảnh hưởng của kết quả KYC đến việc mở tài khoản, sử dụng sản phẩm, hạn mức và quyền giao dịch. Các yêu cầu cụ thể phải tuân theo quy định pháp luật hiện hành, phạm vi dịch vụ được phép và chính sách KYC của ngân hàng.

## 1. Một hồ sơ KYC cần chứng minh điều gì?

Hồ sơ KYC cần tạo được mối liên hệ có thể kiểm tra giữa **thông tin khách hàng khai báo**, **giấy tờ khách hàng cung cấp**, **kết quả xác minh từ nguồn phù hợp** và **quyết định nghiệp vụ của ngân hàng**.

| Thành phần | Nội dung cần xác định | Ví dụ bằng chứng |
|---|---|---|
| Thông tin khai báo | Khách hàng tự nhận là ai, cư trú ở đâu, hoạt động trong lĩnh vực nào, mở tài khoản để làm gì | Biểu mẫu mở tài khoản, thông tin trên kênh số, câu trả lời trong hồ sơ |
| Giấy tờ nhận dạng hoặc pháp lý | Giấy tờ có đúng loại, đúng chủ thể, còn giá trị và có dấu hiệu nguyên vẹn không | Căn cước, hộ chiếu, giấy tờ thành lập, đăng ký doanh nghiệp, điều lệ hoặc văn bản ủy quyền |
| Kết quả xác minh | Thông tin trên giấy tờ có khớp nguồn xác minh thích hợp không; nguồn đó có đủ thẩm quyền và còn cập nhật không | Kết quả đối chiếu với cơ sở dữ liệu được phép truy cập, cơ quan đăng ký, tổ chức phát hành hoặc nguồn xác minh được ngân hàng chấp thuận |
| Liên hệ với người thực hiện | Người đang giao dịch có phải chủ thể, người đại diện hoặc người được ủy quyền hợp lệ không | Đối chiếu ảnh/chân dung, xác thực trực tiếp hoặc từ xa, giấy ủy quyền, quyết định bổ nhiệm |
| Hồ sơ rủi ro | Mục đích, bản chất quan hệ, chủ sở hữu hưởng lợi, nguồn tiền và dấu hiệu rủi ro có phù hợp không | Khai báo nghề nghiệp/hoạt động kinh doanh, cấu trúc sở hữu, giải trình nguồn tiền và kết quả sàng lọc |
| Quyết định KYC | Hồ sơ được chấp thuận, cần bổ sung, chuyển kiểm tra tăng cường hay bị từ chối theo chính sách nào | Trạng thái hồ sơ, lý do, người/cấp phê duyệt và dấu vết kiểm tra |

Các thành phần trên hỗ trợ lẫn nhau nhưng không thay thế cho nhau. Ví dụ, ảnh căn cước có thể cung cấp số định danh và ngày sinh; đối chiếu với nguồn xác minh phù hợp hỗ trợ xác nhận giấy tờ và dữ liệu; kiểm tra người xuất trình giúp xác định người đang yêu cầu dịch vụ có phải chủ thể trên giấy tờ. Kết quả sàng lọc danh sách cảnh báo lại trả lời một câu hỏi rủi ro khác, không tự nó chứng minh danh tính.

Ngân hàng cần lưu lại nguồn nào đã được sử dụng, trường dữ liệu nào được xác minh, kết quả, thời điểm tra cứu và người hoặc quy trình đưa ra quyết định. Chỉ lưu một nhãn chung như “đã KYC” sẽ không đủ để giải thích vì sao hồ sơ được chấp thuận khi phát sinh tra soát.

## 2. Đối chiếu hồ sơ khách hàng cá nhân

### Thông tin cần đối chiếu

Tùy loại khách hàng, sản phẩm và quy định áp dụng, hồ sơ cá nhân thường có các nhóm thông tin:

| Nhóm dữ liệu | Trường cần so sánh | Điểm cần chú ý |
|---|---|---|
| Nhận dạng | Họ tên, ngày sinh, giới tính nếu được thu thập, quốc tịch, số định danh hoặc số hộ chiếu | So sánh đúng ký tự, thứ tự tên, dấu tiếng Việt, cách phiên âm và trường dữ liệu tương ứng |
| Giấy tờ | Loại giấy tờ, cơ quan cấp, ngày cấp, ngày hết hạn, trạng thái hiệu lực | Không coi ảnh rõ nét là bằng chứng giấy tờ còn hiệu lực hoặc chưa bị thu hồi |
| Chân dung | Ảnh trên giấy tờ và người đang thực hiện xác minh | Đánh giá chất lượng ảnh, mức độ tương đồng và dấu hiệu giả mạo theo quy trình được phê duyệt |
| Địa chỉ | Địa chỉ cư trú, địa chỉ liên hệ và địa chỉ trên giấy tờ nếu có | Phân biệt địa chỉ thường trú, nơi ở hiện tại và địa chỉ nhận thư; khác nhau không mặc nhiên là gian lận |
| Liên hệ | Số điện thoại, email và phương thức liên hệ | Xác định thông tin thuộc quyền kiểm soát của khách hàng theo yêu cầu sản phẩm; không dùng số điện thoại làm bằng chứng duy nhất về danh tính |
| Nghề nghiệp và mục đích | Nghề nghiệp, lĩnh vực hoạt động, mục đích mở tài khoản và nhu cầu giao dịch dự kiến | Kiểm tra tính hợp lý với sản phẩm và hồ sơ rủi ro; không suy đoán chỉ từ một trường khai báo |
| Đại diện hoặc giám hộ | Quan hệ với khách hàng, căn cứ đại diện, phạm vi và hiệu lực quyền đại diện | Phải xác minh cả người được đại diện và người thực hiện thay, theo điều kiện pháp luật và sản phẩm |

### Kiểm tra giấy tờ nhận dạng

Khi tiếp nhận căn cước, hộ chiếu hoặc giấy tờ nhận dạng được chấp nhận, cần kiểm tra tối thiểu:

1. **Đúng loại giấy tờ**: giấy tờ có thuộc danh mục được ngân hàng chấp nhận cho loại khách hàng và kênh mở tài khoản hay không.
2. **Đủ trường dữ liệu**: các trường cần thiết có đọc được, không bị che khuất, cắt mất hoặc mờ đến mức không thể xác minh.
3. **Còn giá trị sử dụng**: ngày hết hạn, tình trạng hiệu lực và các điều kiện sử dụng có đáp ứng tại thời điểm tiếp nhận không.
4. **Tính toàn vẹn**: ảnh hoặc bản sao có dấu hiệu chỉnh sửa, ghép ảnh, thay ký tự, thay chân dung hoặc can thiệp bất thường không.
5. **Tính nhất quán**: dữ liệu giữa mặt trước, mặt sau, vùng đọc máy hoặc dữ liệu chip/QR (nếu có và được phép khai thác) có mâu thuẫn không.
6. **Liên hệ với người xuất trình**: người thực hiện xác minh có phù hợp với ảnh và dữ liệu nhận dạng hay không; với xác minh từ xa cần đáp ứng các kiểm soát về sự hiện diện thật và chống giả mạo theo chính sách.

OCR chỉ giúp trích xuất dữ liệu từ ảnh. OCR đọc đúng số định danh không chứng minh giấy tờ thật; OCR đọc sai cũng chưa đủ để kết luận khách hàng khai gian. Kết quả trích xuất cần được so sánh với hình ảnh gốc và nguồn xác minh phù hợp. Tương tự, nhận diện khuôn mặt hoặc kiểm tra sự hiện diện là một lớp bằng chứng; phải xem kết quả, chất lượng đầu vào và ngưỡng quyết định đã được ngân hàng phê duyệt.

Nếu dữ liệu trên giấy tờ có ký tự không dấu, tên nước ngoài, tên đã phiên âm hoặc khác quy tắc hiển thị giữa các hệ thống, cần đối chiếu theo trường dữ liệu và quy tắc chuyển đổi được chấp thuận. Không tự động coi khác biệt về dấu, khoảng trắng hoặc thứ tự hiển thị là sai danh tính; đồng thời không bỏ qua khác biệt thực chất ở số định danh, ngày sinh hoặc chủ thể.

### Đối chiếu người đang yêu cầu dịch vụ

Với giao dịch tại quầy, nhân viên cần xác định người xuất trình giấy tờ và người ký hồ sơ có đúng là khách hàng hoặc người đại diện hợp lệ không. Với kênh số, cần xác định phương thức xác minh có ràng buộc với đúng khách hàng và đúng phiên mở tài khoản hay không.

Kết quả xác minh người thực hiện không nên được suy ra chỉ từ việc họ biết thông tin cá nhân, nhận được mã OTP hoặc có quyền truy cập một số điện thoại. Những yếu tố này có thể là thành phần xác thực theo quy trình, nhưng cần được đánh giá trong toàn bộ cơ chế nhận dạng và kiểm soát gian lận của ngân hàng.

Nếu một người mở hoặc vận hành tài khoản thay cho người khác, hồ sơ phải ghi nhận tư cách đại diện, căn cứ pháp lý, phạm vi ủy quyền, thời hạn và các giới hạn giao dịch. Quyền đại diện để nộp hồ sơ không mặc nhiên bao gồm quyền rút tiền, chuyển tiền, thay đổi thông tin hoặc đóng tài khoản.

## 3. Đối chiếu hồ sơ khách hàng tổ chức

Với doanh nghiệp hoặc tổ chức, KYC phải xác minh cả sự tồn tại hợp pháp của tổ chức lẫn những cá nhân có vai trò liên quan. Một giấy đăng ký doanh nghiệp không tự chứng minh người đang nộp hồ sơ có quyền đại diện, cũng không cho biết đầy đủ ai là người sở hữu hoặc kiểm soát cuối cùng.

| Chủ thể hoặc thông tin | Giấy tờ/thông tin thường dùng | Câu hỏi xác minh |
|---|---|---|
| Tổ chức | Giấy chứng nhận đăng ký doanh nghiệp, quyết định thành lập hoặc giấy tờ tương ứng với loại hình tổ chức | Tổ chức có tồn tại, đúng tên, mã số, địa chỉ và tình trạng pháp lý không? |
| Người đại diện theo pháp luật | Thông tin đăng ký, giấy tờ nhận dạng, quyết định bổ nhiệm nếu phù hợp | Người này có đang giữ chức vụ và có quyền đại diện tại thời điểm mở/sử dụng dịch vụ không? |
| Người được ủy quyền | Văn bản ủy quyền, giấy tờ nhận dạng, quyết định hoặc nghị quyết nội bộ nếu cần | Người ủy quyền có thẩm quyền; văn bản còn hiệu lực và bao gồm hành động đang yêu cầu không? |
| Người ký hồ sơ hoặc người vận hành tài khoản | Danh sách người được phép giao dịch, mẫu chữ ký hoặc cơ chế phê duyệt đã đăng ký | Người đó được quyền tạo lệnh, duyệt lệnh hay chỉ được tra cứu? |
| Cơ cấu sở hữu | Danh sách thành viên/cổ đông, sổ đăng ký thành viên, tài liệu sở hữu hoặc kiểm soát | Ai nắm giữ trực tiếp, gián tiếp hoặc có quyền kiểm soát tổ chức? |
| Chủ sở hữu hưởng lợi | Thông tin cá nhân, tỷ lệ sở hữu và căn cứ quyền kiểm soát theo quy định áp dụng | Cá nhân nào là người hưởng lợi cuối cùng hoặc kiểm soát thực chất; có tầng sở hữu trung gian nào cần làm rõ? |
| Hoạt động và địa điểm kinh doanh | Ngành nghề, giấy phép chuyên ngành nếu có, địa chỉ và tài liệu hoạt động | Hoạt động khai báo có phù hợp với ngành nghề, giấy phép và mục đích sử dụng tài khoản không? |

### Xác minh tư cách và quyền đại diện

Ngân hàng cần phân biệt:

- **Người đại diện theo pháp luật**: quyền đại diện được xác định theo hồ sơ pháp lý và quy định áp dụng.
- **Người được ủy quyền**: quyền phát sinh từ văn bản ủy quyền hoặc căn cứ hợp lệ khác, có phạm vi và thời hạn cụ thể.
- **Người lập lệnh**: được tạo yêu cầu giao dịch theo phân quyền của tổ chức.
- **Người phê duyệt lệnh**: được chấp thuận giao dịch trong hạn mức và vai trò đã đăng ký.
- **Người thụ hưởng hoặc bên liên quan**: có thể xuất hiện trong giao dịch nhưng không vì thế trở thành người đại diện hoặc chủ tài khoản.

Ví dụ, một nhân viên kế toán có thể được phép lập lệnh chuyển tiền nhưng không được tự phê duyệt lệnh. Một giám đốc chi nhánh có thể ký hồ sơ mở tài khoản theo ủy quyền nội bộ nhưng không có quyền thay đổi người đại diện theo pháp luật. Hồ sơ phải thể hiện đúng phạm vi quyền thay vì chỉ lưu chức danh.

### Xác định chủ sở hữu hưởng lợi

Với tổ chức có nhiều tầng sở hữu, cần lần theo cấu trúc từ khách hàng trực tiếp đến cá nhân hoặc cá nhân cuối cùng có quyền sở hữu, hưởng lợi hoặc kiểm soát theo tiêu chí áp dụng. Tài liệu có thể gồm danh sách cổ đông/thành viên, sơ đồ sở hữu, hồ sơ của công ty mẹ, thỏa thuận kiểm soát hoặc tài liệu tương đương.

Không nên dừng ở pháp nhân đứng tên trực tiếp nếu cấu trúc sở hữu cho thấy có công ty trung gian hoặc quyền kiểm soát thông qua thỏa thuận. Cũng không được mặc định người đại diện theo pháp luật là chủ sở hữu hưởng lợi. Khi không xác định được cá nhân cuối cùng sau các bước kiểm tra hợp lý, hồ sơ phải ghi rõ phần cấu trúc chưa làm rõ, lý do, biện pháp bổ sung và cấp có thẩm quyền xem xét theo quy định; không tự điền một cá nhân để hoàn tất biểu mẫu.

Ngưỡng sở hữu, cách xác định quyền kiểm soát và trường hợp phải nhận diện chủ sở hữu hưởng lợi phụ thuộc quy định pháp luật và chính sách đang có hiệu lực. Không sử dụng một tỷ lệ cố định cho mọi loại hình tổ chức hoặc mọi thời điểm.

## 4. Chọn nguồn xác minh phù hợp

Nguồn xác minh phải phù hợp với loại dữ liệu cần kiểm tra. Một nguồn có thể đáng tin cậy đối với một trường nhưng không có thẩm quyền xác nhận mọi thông tin trong hồ sơ.

| Nguồn | Có thể hỗ trợ xác minh | Giới hạn cần nhận biết |
|---|---|---|
| Cơ sở dữ liệu hoặc dịch vụ xác minh chính thức được phép truy cập | Trạng thái giấy tờ, thông tin định danh hoặc dữ liệu đăng ký theo phạm vi dịch vụ | Chỉ xác nhận các trường và thời điểm mà nguồn cung cấp; cần lưu kết quả và mã tra cứu |
| Cơ quan đăng ký doanh nghiệp/cơ quan cấp phép | Tên, mã số, tình trạng đăng ký, người đại diện hoặc giấy phép theo dữ liệu công bố | Dữ liệu công bố có thể có độ trễ; không nhất thiết thể hiện mọi thay đổi nội bộ hoặc quyền giao dịch tại ngân hàng |
| Giấy tờ gốc hoặc bản điện tử hợp lệ do tổ chức phát hành | Thông tin pháp lý, quyền đại diện hoặc quan hệ sở hữu tùy loại tài liệu | Cần kiểm tra nguồn phát hành, chữ ký/con dấu/chữ ký số và hiệu lực; bản chụp do khách hàng gửi không tự chứng minh tính xác thực |
| Chip, mã QR hoặc vùng đọc máy trên giấy tờ | Dữ liệu được mã hóa hoặc dữ liệu nhận dạng theo tiêu chuẩn của giấy tờ | Chỉ sử dụng khi thiết bị, quy trình và quyền truy cập được chấp thuận; dữ liệu đọc được không thay thế mọi bước xác minh |
| Hồ sơ đã có tại ngân hàng | Lịch sử định danh, quan hệ khách hàng, tài khoản và thay đổi trước đây | Có thể đã cũ hoặc được thu thập theo mục đích khác; phải kiểm tra thời điểm và mức độ cập nhật |
| Tổ chức cung cấp dịch vụ xác minh được ngân hàng phê duyệt | Kết quả kiểm tra giấy tờ, khuôn mặt hoặc dữ liệu theo hợp đồng | Cần hiểu phạm vi, chất lượng, nguồn dữ liệu và giới hạn của kết quả; ngân hàng vẫn chịu trách nhiệm quyết định nghiệp vụ |
| Danh sách cảnh báo, danh sách trừng phạt và dữ liệu PEP theo nguồn được phê duyệt | Hỗ trợ sàng lọc rủi ro về đối tượng và mối liên hệ cần xem xét | Có thể có trùng tên hoặc dữ liệu thiếu; kết quả trùng khớp cần được phân tích, không tự động kết luận là cùng người |
| Nguồn công khai hoặc tài liệu khách hàng bổ sung | Hỗ trợ làm rõ hoạt động, địa chỉ, cơ cấu hoặc thông tin chưa đủ | Chất lượng không đồng đều; không thay thế nguồn có thẩm quyền khi cần xác nhận pháp lý |

Khi đánh giá nguồn, cần xem xét năm yếu tố:

1. **Thẩm quyền**: nguồn có quyền hoặc cơ sở hợp lệ để xác nhận trường dữ liệu đó không?
2. **Độ tin cậy**: dữ liệu do chủ thể có trách nhiệm phát hành/cập nhật hay do bên thứ ba tự tổng hợp?
3. **Tính cập nhật**: thời điểm dữ liệu có đủ gần với thời điểm ra quyết định không?
4. **Phạm vi**: nguồn xác nhận danh tính, hiệu lực giấy tờ, tình trạng pháp nhân hay chỉ cung cấp thông tin tham khảo?
5. **Khả năng truy vết**: có thể lưu mã tham chiếu, thời gian, kết quả và phiên bản nguồn để kiểm tra lại không?

Không phải lúc nào ngân hàng cũng có thể truy cập trực tiếp mọi cơ sở dữ liệu. Nếu nguồn xác minh không khả dụng, cần dùng phương án thay thế đã được ngân hàng phê duyệt, ghi rõ giới hạn và áp dụng trạng thái chờ hoặc kiểm tra bổ sung khi bằng chứng chưa đủ. Không được mô tả một lần tra cứu thất bại như kết quả xác minh thành công.

### Phân biệt xác minh danh tính với sàng lọc rủi ro

Các hoạt động sau có liên quan nhưng trả lời những câu hỏi khác nhau:

- **Xác minh danh tính**: khách hàng có đúng là người hoặc tổ chức được khai báo không?
- **Xác minh tư cách**: người nộp hồ sơ hoặc giao dịch có quyền đại diện và phạm vi quyền phù hợp không?
- **Xác định chủ sở hữu hưởng lợi**: cá nhân nào sở hữu hoặc kiểm soát cuối cùng theo tiêu chí áp dụng?
- **Sàng lọc PEP, trừng phạt và danh sách cảnh báo**: khách hàng hoặc bên liên quan có trùng khớp với đối tượng cần kiểm tra tăng cường hoặc hạn chế theo quy định không?
- **Đánh giá mục đích và nguồn tiền**: quan hệ tài khoản và dòng tiền dự kiến có hợp lý với thông tin hoạt động, nghề nghiệp và rủi ro đã biết không?

Kết quả “không có kết quả trùng khớp” trên danh sách sàng lọc không thay thế việc xác minh giấy tờ. Ngược lại, giấy tờ định danh hợp lệ cũng không có nghĩa khách hàng đương nhiên được miễn sàng lọc rủi ro hoặc được chấp thuận mọi sản phẩm.

## 5. So sánh dữ liệu và đánh giá sai lệch

Khi đối chiếu, cần so sánh theo từng trường, xác định mức độ trọng yếu và xem xét nguồn nào có thẩm quyền cao hơn đối với trường đó. Không nên dùng một kết quả khớp tổng thể để bỏ qua một trường định danh quan trọng bị sai.

| Mức kết quả | Mô tả | Hướng xử lý nghiệp vụ |
|---|---|---|
| Khớp | Dữ liệu khai báo, giấy tờ và nguồn xác minh thống nhất trong phạm vi cần thiết | Ghi nhận bằng chứng và tiếp tục các bước KYC khác |
| Khác biệt có thể giải thích | Khác cách viết, địa chỉ mới, thay đổi hợp pháp hoặc sai khác do định dạng | Thu thập bằng chứng giải thích, cập nhật đúng trường và lưu lịch sử |
| Không khớp trọng yếu | Sai số định danh, ngày sinh, chủ thể, tình trạng pháp lý hoặc quyền đại diện | Tạm dừng quyết định liên quan; yêu cầu làm rõ hoặc chuyển cấp có thẩm quyền |
| Chưa xác minh được | Nguồn không truy cập được, dữ liệu không đủ hoặc giấy tờ không thể kiểm tra | Giữ trạng thái chờ; dùng nguồn thay thế đã được chấp thuận hoặc yêu cầu bổ sung |
| Có dấu hiệu giả mạo/gian lận | Tài liệu bị can thiệp, chân dung không phù hợp hoặc dấu hiệu giả mạo khác | Chuyển quy trình xử lý nghi vấn; bảo toàn bằng chứng và hạn chế xử lý theo chính sách |
| Trùng hồ sơ hoặc định danh | Một dữ liệu nhận dạng liên kết đến nhiều hồ sơ khách hàng hoặc có hồ sơ cũ | Kiểm tra khả năng trùng người, thay đổi giấy tờ hoặc lỗi tạo CIF; không tự hợp nhất hồ sơ |

### Đánh giá khác biệt theo mức độ trọng yếu

**Khác biệt thường có thể giải thích**:

- Tên hiển thị thiếu dấu hoặc khác cách viết hoa/thường nhưng số định danh và các trường cốt lõi khớp.
- Địa chỉ cư trú hiện tại khác địa chỉ cũ trên giấy tờ do khách hàng đã chuyển nơi ở; có bằng chứng cập nhật phù hợp.
- Tên tổ chức có thay đổi hợp pháp và có tài liệu đăng ký thay đổi.
- Người đại diện đã được thay thế nhưng một nguồn dữ liệu chưa cập nhật; cần xác minh tài liệu thay đổi và thời điểm hiệu lực.

**Khác biệt cần dừng để xác minh**:

- Số định danh, số hộ chiếu hoặc ngày sinh không khớp với nguồn xác minh có thẩm quyền.
- Ảnh trên giấy tờ không phù hợp với người đang thực hiện xác minh.
- Giấy tờ hết hạn hoặc có thông tin về việc bị thu hồi, hủy hay mất hiệu lực.
- Tổ chức đã chấm dứt, bị đình chỉ hoặc có trạng thái pháp lý ảnh hưởng đến quyền mở/sử dụng tài khoản.
- Văn bản ủy quyền không còn hiệu lực, không đúng người ký hoặc không bao gồm giao dịch đang yêu cầu.
- Cấu trúc sở hữu không xác định được cá nhân kiểm soát cuối cùng trong trường hợp phải xác định.

Một sai lệch không nên được giải quyết bằng cách ghi đè dữ liệu gốc. Hồ sơ cần giữ giá trị khách hàng khai báo, giá trị trên giấy tờ, giá trị nguồn xác minh, kết luận đối chiếu và bằng chứng giải thích. Nếu có cập nhật, cần lưu ai cập nhật, căn cứ, thời điểm và giá trị trước đó để phục vụ kiểm tra.

### Xử lý trường hợp trùng tên trong sàng lọc

Tên khách hàng trùng với một cá nhân trong danh sách PEP hoặc danh sách trừng phạt không tự động chứng minh đó là cùng người. Cần đối chiếu thêm các yếu tố được phép sử dụng như ngày sinh, quốc tịch, số định danh, địa chỉ, chức vụ hoặc thông tin tổ chức liên quan. Kết quả cần được phân loại rõ: trùng khớp đã xác nhận, không trùng khớp có căn cứ, hay chưa đủ dữ liệu để kết luận.

Nếu chưa đủ dữ liệu, hồ sơ phải ở trạng thái chờ xem xét theo quy trình sàng lọc. Không được tự đánh dấu “không trùng” chỉ vì thiếu trường dữ liệu, cũng không được tự kết luận khách hàng là đối tượng bị hạn chế chỉ từ một tên giống nhau.

## 6. Ví dụ đối chiếu hồ sơ cá nhân

Các dữ liệu dưới đây hoàn toàn minh họa, không đại diện cho một khách hàng thực tế.

Khách hàng khai báo họ tên “Nguyễn Minh An”, ngày sinh 12/03/1992, số định danh kết thúc bằng 4821 và địa chỉ liên hệ hiện tại tại Quận 3. Ảnh giấy tờ nhận dạng có họ tên và ngày sinh tương ứng; địa chỉ trên tài liệu cũ là Quận 10. Nguồn xác minh được ngân hàng chấp thuận trả về số định danh, họ tên và ngày sinh phù hợp, đồng thời xác nhận giấy tờ còn giá trị tại thời điểm tra cứu.

| Trường | Khách hàng khai báo | Giấy tờ | Nguồn xác minh | Nhận định |
|---|---|---|---|---|
| Họ tên | Nguyễn Minh An | Nguyễn Minh An | Nguyễn Minh An | Khớp |
| Ngày sinh | 12/03/1992 | 12/03/1992 | 12/03/1992 | Khớp |
| Số định danh | Kết thúc 4821 | Kết thúc 4821 | Kết thúc 4821 | Khớp trong phạm vi dữ liệu được hiển thị |
| Địa chỉ | Quận 3 | Quận 10 | Không cung cấp địa chỉ cư trú hiện tại | Khác biệt cần làm rõ theo yêu cầu sản phẩm |
| Hiệu lực giấy tờ | Khai báo còn hiệu lực | Còn hạn theo dữ liệu hiển thị | Nguồn xác minh xác nhận còn giá trị | Khớp |

Trong trường hợp này, khác biệt địa chỉ không làm thay đổi kết luận về các trường nhận dạng cốt lõi. Tuy nhiên, ngân hàng vẫn phải thu thập hoặc xác minh địa chỉ hiện tại nếu sản phẩm, quy định hoặc chính sách yêu cầu. Không được tự sửa địa chỉ trên giấy tờ cũ thành địa chỉ mới; phải ghi nhận hai loại địa chỉ và bằng chứng cập nhật.

Nếu nguồn xác minh trả về ngày sinh khác hoặc số định danh không khớp, hồ sơ phải chuyển sang trạng thái cần làm rõ. Nhân viên không được chọn giá trị trên biểu mẫu chỉ vì khách hàng đã ký xác nhận, cũng không được tự kết luận giấy tờ giả nếu chưa có quy trình kiểm tra dấu hiệu giả mạo.

## 7. Ví dụ đối chiếu hồ sơ tổ chức

Một công ty cổ phần đề nghị mở tài khoản thanh toán. Hồ sơ khai báo tên công ty, mã số doanh nghiệp, địa chỉ trụ sở, người đại diện theo pháp luật và hai người được phép lập/phê duyệt lệnh. Cấu trúc sở hữu thể hiện một pháp nhân nắm giữ cổ phần, bên dưới pháp nhân đó có các cá nhân sở hữu cuối cùng.

Ngân hàng cần đối chiếu riêng:

1. Tên, mã số và tình trạng pháp lý của công ty với nguồn đăng ký phù hợp.
2. Người đại diện theo pháp luật với dữ liệu đăng ký và giấy tờ nhận dạng.
3. Quyền của người ký hồ sơ với căn cứ đại diện, nghị quyết hoặc văn bản có hiệu lực.
4. Người lập lệnh và người phê duyệt với danh sách phân quyền giao dịch mà tổ chức đăng ký.
5. Từng tầng sở hữu với tài liệu thành viên/cổ đông và thông tin của pháp nhân trung gian.
6. Cá nhân sở hữu hoặc kiểm soát cuối cùng theo tiêu chí áp dụng với hồ sơ nhận dạng tương ứng.
7. Hoạt động kinh doanh, mục đích mở tài khoản và dòng tiền dự kiến với thông tin tổ chức cung cấp.

| Phát hiện | Kết luận ban đầu | Xử lý |
|---|---|---|
| Tên và mã số doanh nghiệp khớp nguồn đăng ký | Có bằng chứng về thông tin pháp nhân | Tiếp tục kiểm tra tình trạng hoạt động và các trường khác |
| Người ký hồ sơ khác người đại diện trong dữ liệu đăng ký | Chưa đủ căn cứ về quyền ký | Kiểm tra ủy quyền, nghị quyết và phạm vi quyền |
| Người lập lệnh được đăng ký nhưng không có quyền phê duyệt | Phân quyền tách biệt | Cấu hình đúng vai trò; không cho người lập tự duyệt nếu quy tắc yêu cầu người duyệt khác |
| Cấu trúc sở hữu dừng ở một công ty trung gian | Chưa xác định đầy đủ chủ sở hữu hưởng lợi | Yêu cầu tài liệu về các tầng sở hữu tiếp theo hoặc chuyển cấp xem xét |
| Địa chỉ khai báo khác địa chỉ đăng ký | Có sai khác cần phân loại | Xác định đây là trụ sở, địa điểm kinh doanh hay địa chỉ liên hệ; yêu cầu căn cứ phù hợp |

Kết quả KYC của tổ chức chỉ hoàn chỉnh khi ngân hàng xác định được pháp nhân, người đại diện, người được ủy quyền, người có quyền vận hành tài khoản và chủ sở hữu hưởng lợi theo yêu cầu. Việc một pháp nhân có đăng ký hợp lệ không thay thế kiểm tra quyền giao dịch của từng cá nhân.

## 8. Kết quả KYC ảnh hưởng đến sản phẩm và quyền giao dịch

KYC là một điều kiện đầu vào quan trọng của quan hệ ngân hàng. Kết quả xác minh có thể quyết định ngân hàng có được thiết lập quan hệ, cung cấp loại sản phẩm nào, cho phép kênh nào và áp dụng mức kiểm soát nào. Cần tách quyết định KYC khỏi quyết định phê duyệt từng giao dịch.

| Kết quả hồ sơ | Tác động nghiệp vụ có thể áp dụng |
|---|---|
| Đã xác minh đầy đủ, đáp ứng điều kiện | Có thể tiếp tục mở tài khoản hoặc cung cấp sản phẩm trong phạm vi được phép, sau khi hoàn tất các kiểm tra khác |
| Thiếu dữ liệu hoặc nguồn chưa phản hồi | Giữ hồ sơ chờ bổ sung/xác minh; giới hạn hành động theo quy định và chính sách, không tự coi là đã KYC |
| Giấy tờ hết hạn hoặc thông tin cần cập nhật | Yêu cầu cập nhật; áp dụng biện pháp hạn chế phù hợp với quy định và loại giao dịch |
| Có sai lệch trọng yếu | Tạm dừng quyết định bị ảnh hưởng, chuyển cấp xác minh hoặc từ chối nếu không đáp ứng điều kiện |
| Thuộc diện cần thẩm định tăng cường | Thu thập thêm thông tin về mục đích, nguồn tiền/tài sản, quan hệ và phê duyệt ở cấp có thẩm quyền theo chính sách |
| Có kết quả trùng khớp danh sách hạn chế đã xác nhận | Áp dụng quy trình xử lý và nghĩa vụ tương ứng; không tự ý mở hoặc cho phép giao dịch trái quy định |
| Thông tin thay đổi sau khi mở tài khoản | Cập nhật hồ sơ, đánh giá lại rủi ro và điều chỉnh quyền/sản phẩm nếu cần |

### Không đồng nhất KYC với hạn mức giao dịch

Một hồ sơ KYC đầy đủ không có nghĩa khách hàng tự động được cấp hạn mức cao hoặc mọi giao dịch đều được duyệt. Hạn mức còn phụ thuộc loại tài khoản, sản phẩm, kênh, thỏa thuận, lịch sử và đánh giá rủi ro, quy định pháp luật cũng như quyết định phê duyệt riêng.

Tương tự, một giao dịch có thể đáp ứng hạn mức số tiền nhưng vẫn bị từ chối vì tài khoản đang bị hạn chế, người tạo lệnh không có quyền, thiếu người phê duyệt hoặc phát sinh cảnh báo cần kiểm tra. KYC xác định hồ sơ và tư cách khách hàng; kiểm soát giao dịch xác định lệnh cụ thể có được phép thực hiện hay không.

Với khách hàng doanh nghiệp, kết quả KYC còn là cơ sở cấu hình người lập lệnh, người duyệt, số cấp duyệt và phạm vi tài khoản được sử dụng. Nếu một người hết hiệu lực ủy quyền, quyền giao dịch của người đó phải được rà soát và cập nhật theo quy trình, dù hồ sơ pháp nhân vẫn còn hợp lệ.

## 9. Cập nhật và rà soát hồ sơ KYC

KYC không chỉ thực hiện một lần khi mở tài khoản. Thông tin khách hàng có thể thay đổi và dữ liệu từ nguồn xác minh có thể được cập nhật. Ngân hàng cần xác định trường hợp nào phải rà soát lại, thời điểm nào cần thu thập bằng chứng mới và hành động nào bị ảnh hưởng nếu khách hàng chưa hoàn tất cập nhật.

Các sự kiện thường cần xem xét cập nhật:

- Giấy tờ nhận dạng hết hạn, bị thay thế, mất hoặc bị thu hồi.
- Khách hàng thay đổi tên, quốc tịch, địa chỉ hoặc thông tin liên hệ.
- Tổ chức thay đổi tên, địa chỉ, người đại diện, tình trạng pháp lý hoặc cơ cấu sở hữu.
- Người được ủy quyền thay đổi hoặc văn bản ủy quyền hết hiệu lực.
- Thay đổi người lập lệnh, người duyệt, hạn mức hoặc ma trận phê duyệt của tổ chức.
- Hoạt động, mục đích tài khoản hoặc dòng tiền thực tế thay đổi đáng kể so với hồ sơ đã khai báo.
- Phát sinh cảnh báo, thông tin bất lợi hoặc dấu hiệu cần đánh giá rủi ro lại.

Khi cập nhật, cần giữ liên kết giữa hồ sơ cũ và hồ sơ mới, ngày hiệu lực của thay đổi, tài liệu làm căn cứ và người phê duyệt. Không ghi đè lịch sử khiến ngân hàng không thể xác định tại thời điểm một giao dịch trước đây, khách hàng đã được xác minh theo dữ liệu nào và ai có quyền thực hiện.

Tần suất rà soát định kỳ phụ thuộc mức độ rủi ro, loại khách hàng, quy định hiện hành và chính sách ngân hàng. Không nên áp dụng một chu kỳ duy nhất cho tất cả khách hàng nếu chính sách phân loại rủi ro yêu cầu mức rà soát khác nhau. Sự kiện rủi ro mới có thể yêu cầu rà soát sớm hơn lịch định kỳ.

## 10. Ngoại lệ thường gặp và cách xử lý

| Ngoại lệ | Rủi ro nghiệp vụ | Cách xử lý cần thể hiện |
|---|---|---|
| Ảnh giấy tờ mờ hoặc thiếu mặt | Không đủ dữ liệu để đọc và kiểm tra tính toàn vẹn | Yêu cầu cung cấp lại theo kênh được phép; giữ hồ sơ chờ |
| Giấy tờ hết hạn | Không đáp ứng điều kiện nhận dạng tại thời điểm kiểm tra | Yêu cầu giấy tờ còn hiệu lực hoặc áp dụng quy trình phù hợp với trường hợp đặc thù |
| OCR và dữ liệu khai báo khác nhau | Có thể do lỗi trích xuất hoặc khách hàng khai sai | Đối chiếu ảnh gốc và nguồn xác minh; không tự chọn một giá trị |
| Số định danh không khớp nguồn | Nguy cơ nhầm người hoặc dữ liệu không chính xác | Dừng bước bị ảnh hưởng, xác minh lại và lưu kết quả |
| Ảnh chân dung không khớp | Nguy cơ người khác sử dụng giấy tờ | Chuyển quy trình xác minh trực tiếp/tăng cường hoặc xử lý nghi vấn |
| Nguồn xác minh không truy cập được | Chưa có bằng chứng độc lập | Dùng nguồn thay thế đã phê duyệt hoặc chờ; ghi rõ thời điểm và lỗi nguồn |
| Nguồn dữ liệu cũ hơn giấy tờ thay đổi | Có thể tạo sai lệch giả | Kiểm tra ngày hiệu lực, tài liệu thay đổi và nguồn cập nhật có thẩm quyền |
| Trùng CIF hoặc nhiều hồ sơ cùng định danh | Nguy cơ tạo nhiều hồ sơ cho một khách hàng hoặc hợp nhất nhầm người | Tra soát theo quy trình quản lý CIF; không tự gộp chỉ dựa vào tên |
| Người ký không đúng thẩm quyền | Giao kết hoặc giao dịch có thể không hợp lệ | Kiểm tra căn cứ đại diện, thời hạn và phạm vi ủy quyền |
| Không xác định được chủ sở hữu hưởng lợi | Thiếu thông tin về người kiểm soát cuối cùng | Yêu cầu tài liệu bổ sung và chuyển cấp có thẩm quyền; xử lý theo quy định |
| Trùng tên trong danh sách cảnh báo | Có thể là trùng người hoặc trùng tên | So sánh thêm dữ liệu nhận dạng; ghi kết luận và căn cứ |
| Khách hàng không hợp tác cung cấp thông tin cần thiết | Không đủ căn cứ để hoàn tất KYC | Áp dụng chính sách từ chối, tạm dừng hoặc hạn chế quan hệ phù hợp |

Mỗi ngoại lệ cần có trạng thái rõ ràng, lý do, tài liệu còn thiếu, đơn vị hoặc người chịu trách nhiệm, thời hạn xử lý và điều kiện để chuyển sang bước tiếp theo. Trạng thái “chờ xác minh” không được tính như “đã xác minh”. Trường hợp có dấu hiệu giả mạo phải được xử lý theo quy trình kiểm soát gian lận và lưu bằng chứng phù hợp; không tự sửa hồ sơ để vượt qua kiểm tra.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau giúp xác định quy trình đối chiếu KYC có cho ra kết quả nhất quán và có thể tra soát hay không. Danh mục giấy tờ, nguồn xác minh và điều kiện chấp thuận thực tế phải được cấu hình theo chính sách ngân hàng và quy định hiện hành.

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| KYC-01 | Khách hàng cá nhân khai báo thông tin và cung cấp giấy tờ hợp lệ | Các trường nhận dạng bắt buộc được đối chiếu; lưu loại giấy tờ, thời điểm và kết quả |
| KYC-02 | Giấy tờ hết hạn hoặc không thuộc danh mục chấp nhận | Hồ sơ không được đánh dấu xác minh hoàn tất; trả lý do và yêu cầu xử lý phù hợp |
| KYC-03 | OCR trích xuất khác dữ liệu khai báo | Có bước kiểm tra ảnh gốc/nguồn xác minh; không tự động chấp thuận hoặc từ chối chỉ dựa trên OCR |
| KYC-04 | Số định danh hoặc ngày sinh không khớp nguồn xác minh có thẩm quyền | Hồ sơ chuyển trạng thái cần làm rõ; không mở quyền sử dụng phụ thuộc vào trường chưa xác minh |
| KYC-05 | Địa chỉ hiện tại khác địa chỉ trên giấy tờ cũ | Phân biệt đúng loại địa chỉ, thu thập căn cứ cần thiết và giữ lịch sử |
| KYC-06 | Người thực hiện xác minh không khớp với chủ thể trên giấy tờ | Không hoàn tất bước nhận dạng; kích hoạt quy trình kiểm tra bổ sung |
| KYC-07 | Người đại diện hoặc người được ủy quyền nộp hồ sơ | Kiểm tra căn cứ, thời hạn, phạm vi đại diện và danh tính người thực hiện |
| KYC-08 | Tổ chức đề nghị mở tài khoản | Xác minh pháp nhân, tình trạng pháp lý, người đại diện và người có quyền vận hành tài khoản |
| KYC-09 | Tổ chức có nhiều tầng sở hữu | Lần theo cấu trúc đến cá nhân sở hữu/kiểm soát cuối cùng theo tiêu chí áp dụng; lưu căn cứ và phần chưa xác định |
| KYC-10 | Người lập lệnh và người phê duyệt của doanh nghiệp khác nhau | Cấu hình đúng vai trò và phạm vi; không cấp quyền vượt quá căn cứ đã xác minh |
| KYC-11 | Kết quả sàng lọc trùng tên | Đối chiếu thêm trường nhận dạng; phân loại trùng, không trùng có căn cứ hoặc chưa đủ dữ liệu |
| KYC-12 | Nguồn xác minh tạm thời không khả dụng | Lưu lỗi và thời điểm; dùng nguồn thay thế được chấp thuận hoặc giữ hồ sơ chờ |
| KYC-13 | Khách hàng cập nhật giấy tờ hoặc thông tin pháp lý | Lưu giá trị cũ/mới, căn cứ, ngày hiệu lực và người xử lý; rà soát quyền bị ảnh hưởng |
| KYC-14 | Hồ sơ có sai lệch trọng yếu hoặc dấu hiệu giả mạo | Chuyển đúng cấp xử lý; không cho phép tự sửa dữ liệu để hoàn tất hồ sơ |
| KYC-15 | Hồ sơ KYC đã hoàn tất nhưng giao dịch vượt hạn mức hoặc thiếu phê duyệt | Giao dịch vẫn phải chịu kiểm soát hạn mức/quyền riêng; KYC hoàn tất không tự động duyệt giao dịch |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — dữ liệu cá nhân khớp nhưng địa chỉ thay đổi**

- Khách hàng khai báo địa chỉ cư trú hiện tại khác địa chỉ trên giấy tờ cũ.
- Số định danh, họ tên, ngày sinh và hiệu lực giấy tờ được nguồn xác minh phù hợp xác nhận.
- Kết quả đạt: các trường nhận dạng được xác minh; địa chỉ được phân loại đúng, có bằng chứng cập nhật nếu cần; hệ thống giữ cả thông tin lịch sử và thông tin hiện tại.

**Tình huống 2 — giấy tờ không khớp nguồn**

- Khách hàng tải ảnh giấy tờ có số định danh khác với kết quả nguồn xác minh.
- Kết quả đạt: hồ sơ không được đánh dấu hoàn tất; có lý do sai lệch, thời điểm tra cứu, nguồn đã dùng và bước yêu cầu khách hàng làm rõ. Không tạo CIF mới để né kết quả không khớp.

**Tình huống 3 — người được ủy quyền giao dịch cho doanh nghiệp**

- Người nộp hồ sơ không phải người đại diện theo pháp luật nhưng cung cấp văn bản ủy quyền.
- Kết quả đạt: ngân hàng xác minh người ủy quyền, người được ủy quyền, hiệu lực và phạm vi văn bản. Quyền mở hồ sơ, lập lệnh và phê duyệt được xác định riêng theo nội dung ủy quyền và phân quyền đã đăng ký.

**Tình huống 4 — cấu trúc sở hữu có pháp nhân trung gian**

- Tổ chức khách hàng có cổ đông là một pháp nhân khác; hồ sơ ban đầu chưa thể hiện cá nhân sở hữu cuối cùng.
- Kết quả đạt: ngân hàng yêu cầu dữ liệu về tầng sở hữu tiếp theo, xác định cá nhân sở hữu/kiểm soát theo tiêu chí áp dụng hoặc ghi rõ chưa thể xác định và chuyển cấp xem xét. Không tự dùng người đại diện làm chủ sở hữu hưởng lợi thay thế.

**Tình huống 5 — hồ sơ KYC đầy đủ nhưng lệnh vượt quyền**

- Doanh nghiệp đã hoàn tất KYC, người lập lệnh tạo một lệnh chuyển tiền nhưng không có vai trò phê duyệt.
- Kết quả đạt: hồ sơ khách hàng vẫn có trạng thái KYC phù hợp, nhưng lệnh không được duyệt cho đến khi có người đúng thẩm quyền thực hiện. Dấu vết phải chỉ rõ thiếu quyền ở cấp giao dịch.

## 12. Checklist đọc một hồ sơ KYC

Khi rà soát hồ sơ cá nhân hoặc tổ chức, cần trả lời được các câu hỏi sau:

1. Chủ thể khai báo là ai và đang yêu cầu mở hoặc sử dụng sản phẩm nào?
2. Giấy tờ được cung cấp có đúng loại, còn giá trị, đủ dữ liệu và có thể kiểm tra tính toàn vẹn không?
3. Các trường nhận dạng trọng yếu có khớp giữa khai báo, giấy tờ và nguồn xác minh phù hợp không?
4. Nguồn xác minh có đủ thẩm quyền, độ tin cậy, tính cập nhật và khả năng truy vết cho trường dữ liệu đang kiểm tra không?
5. Người nộp hồ sơ, người đại diện, người được ủy quyền, người lập lệnh và người phê duyệt có được xác định đúng vai trò không?
6. Với tổ chức, cấu trúc sở hữu đã được làm rõ đến cá nhân sở hữu hoặc kiểm soát cuối cùng theo tiêu chí áp dụng chưa?
7. Kết quả sàng lọc rủi ro có được phân biệt với kết quả xác minh danh tính không?
8. Mọi sai lệch đã được phân loại, giải thích hoặc chuyển đúng cấp xử lý chưa?
9. Trạng thái KYC có phản ánh đúng mức bằng chứng đã thu thập không?
10. Quyền mở tài khoản, sử dụng sản phẩm, lập lệnh và phê duyệt có phù hợp với kết quả KYC và căn cứ phân quyền không?
11. Hồ sơ có lưu nguồn, thời điểm, kết quả, căn cứ cập nhật và lịch sử thay đổi để phục vụ tra soát không?

Một hồ sơ KYC có chất lượng phải giúp ngân hàng giải thích được **đã xác minh chủ thể nào, dựa trên giấy tờ và nguồn nào, trường nào còn sai lệch, ai có quyền đại diện và quyết định đó cho phép khách hàng thực hiện những hoạt động ngân hàng nào**. Khi bằng chứng chưa đủ, trạng thái hồ sơ và quyền dịch vụ phải phản ánh đúng phần chưa được xác minh; không được biến một lần tiếp nhận giấy tờ thành kết luận KYC hoàn tất.
