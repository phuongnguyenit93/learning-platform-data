# Chọn dịch vụ chuyển tiền theo thời gian và phạm vi phục vụ

Ngân hàng có thể cung cấp nhiều dịch vụ chuyển tiền khác nhau. Các dịch vụ khác nhau về phạm vi ngân hàng nhận, thời gian xử lý, giờ phục vụ, hạn mức, đồng tiền, phí, khả năng tra cứu trạng thái và mức độ xác nhận cuối cùng. Chọn dịch vụ phù hợp không chỉ là chọn phương án nhanh nhất; cần bảo đảm dịch vụ có thể phục vụ ngân hàng thụ hưởng, tài khoản nhận, số tiền, loại tiền và thời điểm khách hàng yêu cầu.

Khi tiếp nhận một lệnh chuyển tiền, ngân hàng cần xác định **chuyển trong cùng ngân hàng hay liên ngân hàng, trong nước hay quốc tế, cần tiền đến trong bao lâu, dịch vụ có hoạt động tại thời điểm đó không, số tiền có nằm trong hạn mức không và khách hàng chấp thuận phí nào**. Thời gian hiển thị dự kiến phải phân biệt với thời điểm ngân hàng tiếp nhận, thời điểm ghi Nợ, thời điểm quyết toán và thời điểm người thụ hưởng được ghi Có.

## 1. Các tiêu chí chính để chọn dịch vụ

Một dịch vụ chuyển tiền phù hợp phải đáp ứng đồng thời các điều kiện về phạm vi, thời gian, số tiền, đồng tiền, người thụ hưởng, quyền giao dịch và chi phí.

| Tiêu chí | Câu hỏi nghiệp vụ | Dữ liệu cần kiểm tra |
|---|---|---|
| Phạm vi ngân hàng | Ngân hàng thụ hưởng có tham gia mạng lưới hoặc có quan hệ thanh toán phù hợp không? | Tên ngân hàng, mã định danh ngân hàng, quốc gia, chi nhánh hoặc kênh nhận |
| Phạm vi địa lý | Chuyển trong nước hay xuyên biên giới? | Quốc gia gửi/nhận, nơi cư trú, loại tiền và mục đích chuyển |
| Thời gian cần nhận | Khách hàng cần tiền đến gần như tức thời, trong ngày hay theo chu kỳ ngày làm việc? | Thời điểm tạo lệnh, giờ cut-off, lịch hoạt động, SLA và thời gian dự kiến |
| Tính sẵn sàng | Dịch vụ có nhận và xử lý lệnh vào ngày nghỉ, ngày lễ hoặc ngoài giờ không? | Lịch mạng thanh toán, lịch ngân hàng gửi/nhận, lịch đồng tiền và bảo trì |
| Hạn mức | Số tiền có vượt hạn mức theo giao dịch, ngày, khách hàng hoặc kênh không? | Số tiền, tổng giao dịch trong ngày, hạn mức còn lại, cấp phê duyệt |
| Đồng tiền | Dịch vụ có hỗ trợ đồng tiền gửi và đồng tiền nhận không? | Đồng tiền nguồn, đồng tiền đích, tỷ giá, thời điểm khóa tỷ giá và phí quy đổi |
| Người thụ hưởng | Thông tin người nhận có đủ và hợp lệ với dịch vụ không? | Tên, số tài khoản/IBAN, mã ngân hàng, địa chỉ hoặc thông tin bổ sung bắt buộc |
| Mục đích và kiểm soát | Giao dịch có đáp ứng điều kiện sản phẩm, quy định ngoại hối, sàng lọc và kiểm soát rủi ro không? | Mục đích chuyển, hồ sơ chứng minh, kết quả sàng lọc và trạng thái KYC |
| Chi phí | Tổng phí và cách phân bổ phí có phù hợp yêu cầu khách hàng không? | Phí ngân hàng gửi, phí mạng, phí ngân hàng trung gian/nhận và phương thức thu |
| Khả năng tra soát | Có thể nhận trạng thái, mã tham chiếu và kết quả cuối từ mạng thanh toán không? | Mã lệnh, mã tham chiếu mạng, thời gian phản hồi, quy trình tra soát/hoàn trả |

Nếu một tiêu chí bắt buộc không đáp ứng, ngân hàng phải từ chối dịch vụ đó hoặc đề nghị phương án khác để khách hàng xác nhận. Không tự đổi dịch vụ, đồng tiền, người thụ hưởng hoặc cách tính phí sau khi khách hàng đã xác nhận lệnh.

## 2. Phân biệt các nhóm dịch vụ chuyển tiền

Tên gọi sản phẩm có thể khác nhau giữa các ngân hàng. Về nghiệp vụ, có thể phân loại theo phạm vi và thời gian như sau:

| Nhóm dịch vụ | Phạm vi | Thời gian phục vụ điển hình | Khi phù hợp | Điểm cần xác nhận |
|---|---|---|---|---|
| Chuyển tiền nội bộ | Giữa các tài khoản trong cùng ngân hàng | Thường xử lý nhanh theo năng lực kênh; một số kênh hỗ trợ ngoài giờ | Người nhận có tài khoản cùng ngân hàng | Trạng thái tài khoản, hạn mức, thời điểm ghi sổ và khả năng nhận tiền |
| Chuyển tiền liên ngân hàng nhanh | Giữa các ngân hàng tham gia dịch vụ thanh toán nhanh trong nước | Có thể xử lý gần thời gian thực và ngoài giờ nếu dịch vụ/mạng hỗ trợ | Khách hàng cần tiền đến nhanh và ngân hàng nhận nằm trong phạm vi phục vụ | Ngân hàng nhận có tham gia, hạn mức, giờ phục vụ, trạng thái quyết toán và phí |
| Chuyển tiền liên ngân hàng thông thường | Giữa các ngân hàng trong nước theo chu kỳ xử lý/clearing | Phụ thuộc cut-off, ngày làm việc và chu kỳ bù trừ | Không cần nhận tức thời hoặc dịch vụ nhanh không phù hợp | Ngày tiếp nhận, chu kỳ xử lý, ngày giá trị, thời gian dự kiến và phí |
| Chuyển tiền giá trị lớn/khẩn | Giao dịch liên ngân hàng có yêu cầu xử lý theo kênh hoặc cơ chế riêng | Theo giờ hoạt động và điều kiện của hệ thống thanh toán tương ứng | Số tiền lớn hoặc yêu cầu thanh toán có thời điểm cụ thể | Hạn mức, cấp duyệt, hồ sơ, cut-off, tính cuối cùng của quyết toán và phí |
| Chuyển tiền quốc tế | Từ ngân hàng trong nước đến ngân hàng ở quốc gia khác hoặc ngược lại | Thường qua nhiều ngân hàng và múi giờ; có thể mất nhiều ngày làm việc | Người nhận ở nước ngoài, cần thanh toán ngoại tệ hoặc chuyển tiền xuyên biên giới | Quốc gia, đồng tiền, ngân hàng trung gian, mục đích, hồ sơ, phí, tỷ giá và sàng lọc |

Không được suy ra mọi dịch vụ nhanh đều hoạt động 24/7, mọi giao dịch giá trị lớn đều có cùng hạn mức hoặc mọi lệnh quốc tế đều mất cùng số ngày. Ngân hàng phải lấy thông tin từ biểu dịch vụ, lịch vận hành, quy tắc mạng và thỏa thuận đang có hiệu lực tại thời điểm khách hàng lập lệnh.

## 3. Chuyển tiền nội bộ và chuyển tiền liên ngân hàng

Chuyển tiền nội bộ chỉ cần điều chuyển nghĩa vụ giữa hai tài khoản trong cùng ngân hàng. Chuyển tiền liên ngân hàng còn phải xử lý nghĩa vụ thanh toán giữa ngân hàng gửi và ngân hàng nhận thông qua mạng hoặc tài khoản thanh toán tương ứng.

| Nội dung | Chuyển tiền nội bộ | Chuyển tiền liên ngân hàng |
|---|---|---|
| Ngân hàng nhận | Cùng ngân hàng | Ngân hàng khác |
| Định tuyến | Theo mã tài khoản và hệ thống nội bộ | Cần mã ngân hàng, mạng thanh toán và thông tin người thụ hưởng |
| Đối soát | Chủ yếu giữa tài khoản nguồn, tài khoản đích và sổ cái nội bộ | Thêm đối soát với thông điệp, xác nhận, tài khoản thanh toán và báo cáo của mạng/đối tác |
| Thời điểm ghi Có | Theo quy tắc hạch toán nội bộ | Theo xác nhận thanh toán, quy tắc nhận tiền và xử lý của ngân hàng thụ hưởng |
| Giao dịch chưa rõ | Tra cứu trạng thái nội bộ và bút toán | Tra cứu cả trạng thái ngân hàng gửi, mạng thanh toán và ngân hàng nhận |
| Phí | Theo biểu phí chuyển nội bộ nếu có | Có thể gồm phí ngân hàng gửi, phí mạng và phí trung gian/nhận |

Chuyển tiền nội bộ không nên được gắn nhãn liên ngân hàng chỉ vì khách hàng chọn một kênh điện tử. Ngược lại, giao dịch giữa hai ngân hàng trong cùng tập đoàn vẫn là liên ngân hàng nếu hai bên hạch toán và thanh toán qua pháp nhân/ngân hàng riêng.

## 4. Chuyển tiền nhanh trong nước

Dịch vụ chuyển tiền nhanh phù hợp khi khách hàng cần người nhận được ghi Có sớm và ngân hàng thụ hưởng nằm trong phạm vi mạng hỗ trợ. Tính nhanh phải được đánh giá theo toàn bộ hành trình: kiểm tra lệnh, xác thực, phê duyệt, kiểm tra số dư, gửi thông điệp, nhận kết quả thanh toán và ngân hàng nhận ghi Có cho người thụ hưởng.

Trước khi đề xuất dịch vụ nhanh, kiểm tra:

- Ngân hàng nhận và loại tài khoản thụ hưởng được mạng hỗ trợ.
- Số tiền nằm trong hạn mức theo giao dịch và hạn mức còn lại của khách hàng.
- Kênh gửi đang hoạt động và còn trong thời gian phục vụ.
- Thông tin người nhận đã được xác thực hoặc kiểm tra theo dịch vụ.
- Phí và thời gian dự kiến đã được thông báo.
- Lệnh đáp ứng yêu cầu xác thực, hạn mức, phê duyệt và sàng lọc.

“Đã tiếp nhận”, “đã gửi đến mạng”, “mạng đã chấp nhận”, “đã quyết toán” và “người nhận đã được ghi Có” là các trạng thái khác nhau. Chỉ thông báo tiền đến thành công khi ngân hàng có kết quả đủ căn cứ theo quy tắc dịch vụ. Nếu mạng xác nhận đã quyết toán nhưng ngân hàng thụ hưởng đang xử lý nội bộ, trạng thái cho khách hàng phải phản ánh đúng phần việc đã hoàn tất và phần còn chờ.

## 5. Chuyển tiền liên ngân hàng thông thường theo chu kỳ

Dịch vụ thông thường phù hợp khi khách hàng không cần tiền đến ngay hoặc dịch vụ nhanh không hỗ trợ ngân hàng nhận, số tiền, loại giao dịch hay thời điểm yêu cầu. Lệnh có thể được gom và xử lý theo chu kỳ bù trừ hoặc giờ hoạt động của mạng thanh toán.

Các quy tắc cần xác định:

- Giờ cut-off nhận lệnh của từng kênh.
- Lệnh sau cut-off được chuyển sang chu kỳ nào.
- Ngày làm việc của ngân hàng gửi, ngân hàng nhận và mạng thanh toán.
- Ngày hạch toán và ngày giá trị tại ngân hàng gửi.
- Thời gian dự kiến người thụ hưởng được ghi Có.
- Cách xử lý ngày nghỉ, ngày lễ và giao dịch bị trả lại.
- Cách tính phí và điều kiện hoàn phí khi giao dịch không thành công.

Ví dụ, khách hàng tạo lệnh lúc 17:30 sau cut-off của dịch vụ thông thường. Ngân hàng có thể tiếp nhận yêu cầu ngay nhưng đưa lệnh vào chu kỳ kế tiếp. Ngày khởi tạo vẫn là ngày khách hàng gửi; ngày gửi qua mạng, ngày quyết toán và ngày người nhận được ghi Có có thể là ngày làm việc tiếp theo hoặc muộn hơn theo lịch dịch vụ. Không hiển thị “đã chuyển thành công” chỉ vì hệ thống đã nhận yêu cầu.

## 6. Chuyển tiền giá trị lớn hoặc khẩn

Giao dịch giá trị lớn hoặc cần thanh toán theo thời điểm cụ thể có thể cần kênh thanh toán riêng, xác minh bổ sung và cấp phê duyệt cao hơn. Không phải cứ chọn “khẩn” là giao dịch tự động được ưu tiên hoặc được miễn kiểm tra.

Ngân hàng cần kiểm tra:

1. Dịch vụ có hỗ trợ số tiền và loại giao dịch không.
2. Hạn mức theo giao dịch, khách hàng, tài khoản và ngày còn đủ không.
3. Hồ sơ chứng minh mục đích, nguồn tiền hoặc thông tin người thụ hưởng có đầy đủ không.
4. Quyền ký và số cấp phê duyệt có đáp ứng ma trận thẩm quyền không.
5. Lệnh còn trong giờ tiếp nhận của kênh thanh toán không.
6. Phí và thời gian dự kiến đã được khách hàng chấp thuận chưa.
7. Có rủi ro khiến giao dịch phải rà soát hoặc giữ lại không.

Với khách hàng doanh nghiệp, có thể cần nhiều người ký hoặc người lập lệnh và người duyệt độc lập. Hạn mức có thể tính cộng gộp các lệnh trong ngày, không chỉ từng lệnh riêng. Nếu lệnh vượt hạn mức, phải yêu cầu cấp duyệt hoặc phương án chia giao dịch chỉ khi chính sách cho phép; không chia nhỏ nhằm né kiểm soát.

## 7. Chuyển tiền quốc tế và phạm vi xuyên biên giới

Chuyển tiền quốc tế có thể đi qua ngân hàng đại lý hoặc ngân hàng trung gian trước khi đến ngân hàng thụ hưởng. Thời gian chịu ảnh hưởng của nhiều múi giờ, ngày nghỉ tại các quốc gia, đồng tiền, quy trình sàng lọc, thông tin người nhận và yêu cầu bổ sung chứng từ.

Các yếu tố cần kiểm tra:

| Yếu tố | Nội dung nghiệp vụ |
|---|---|
| Quốc gia gửi và nhận | Quốc gia có được phép phục vụ theo chính sách và quy định áp dụng không |
| Đồng tiền | Ngân hàng gửi có thể ghi Nợ đồng tiền nào, ngân hàng nhận trả đồng tiền nào |
| Tỷ giá | Tỷ giá áp dụng, thời điểm khóa tỷ giá, thời hạn hiệu lực và cách xử lý khi tỷ giá hết hiệu lực |
| Thông tin người nhận | Tên, địa chỉ, số tài khoản/IBAN, mã ngân hàng/BIC và thông tin bắt buộc của quốc gia nhận |
| Ngân hàng trung gian | Có cần ngân hàng đại lý, tài khoản nostro hoặc ngân hàng trung gian không |
| Mục đích chuyển | Mục đích, chứng từ và điều kiện ngoại hối có đáp ứng không |
| Sàng lọc | Kết quả kiểm tra danh sách cấm vận, AML và các yêu cầu tuân thủ |
| Phí | Phí ngân hàng gửi, phí ngân hàng trung gian và phí ngân hàng nhận; phương thức phân bổ |
| Thời gian | Giờ cut-off theo đồng tiền, lịch làm việc của các ngân hàng liên quan và thời gian tra soát |

Trong một số dịch vụ quốc tế, phí có thể được phân bổ theo các lựa chọn như người gửi chịu phí, chia phí hoặc người nhận chịu phí. Tên gọi và cách áp dụng phải theo biểu phí, thỏa thuận và thông điệp thanh toán của ngân hàng. Ngân hàng cần cho khách hàng biết số tiền dự kiến người nhận nhận được; không cam kết số tiền ròng nếu phí trung gian hoặc tỷ giá cuối cùng chưa thể xác định.

Nếu thông tin người thụ hưởng thiếu hoặc không hợp lệ, ngân hàng có thể yêu cầu bổ sung trước khi gửi lệnh. Nếu giao dịch bị ngân hàng trung gian hoặc ngân hàng nhận từ chối sau khi đã gửi, khoản tiền có thể được hoàn về sau khi trừ các phí được phép. Cần theo dõi giao dịch hoàn trả riêng, không tự giả định tiền đã về tài khoản nguồn ngay khi nhận thông báo từ chối.

## 8. Quy tắc chọn dịch vụ theo nhu cầu thời gian

Thời gian khách hàng mong muốn phải được chuyển thành một cam kết có thể kiểm tra. Ngân hàng nên phân biệt thời gian xử lý tại ngân hàng gửi, thời gian mạng thanh toán, thời gian ngân hàng nhận xử lý và thời gian người thụ hưởng có thể sử dụng tiền.

| Nhu cầu của khách hàng | Dịch vụ nên xem xét | Điều kiện cần xác nhận |
|---|---|---|
| Người nhận cần tiền trong thời gian ngắn, kể cả ngoài giờ | Chuyển nhanh trong nước | Ngân hàng nhận tham gia, dịch vụ đang hoạt động, hạn mức và phí phù hợp |
| Người nhận cùng ngân hàng | Chuyển nội bộ | Tài khoản đích hợp lệ và ngân hàng cho phép giao dịch tại thời điểm yêu cầu |
| Không cần tiền đến ngay, muốn dùng dịch vụ thông thường | Chuyển liên ngân hàng theo chu kỳ | Cut-off, ngày làm việc, chu kỳ xử lý và thời gian dự kiến |
| Cần thanh toán giá trị lớn hoặc theo giờ cụ thể | Kênh giá trị lớn/khẩn được ngân hàng hỗ trợ | Hạn mức, hồ sơ, cấp phê duyệt, giờ hoạt động và tính cuối cùng của quyết toán |
| Người nhận ở nước ngoài | Chuyển tiền quốc tế | Quốc gia, đồng tiền, ngân hàng trung gian, mục đích, chứng từ, tỷ giá và phí |
| Dịch vụ nhanh không hỗ trợ ngân hàng nhận hoặc loại giao dịch | Chuyển thông thường hoặc kênh khác được phép | Khách hàng chấp thuận thời gian, phí và điều kiện mới trước khi xác nhận |

Nếu khách hàng yêu cầu tiền đến trước một thời điểm cụ thể, ngân hàng phải nói rõ thời gian đó là dự kiến hay được cam kết. Nếu không thể bảo đảm, cần thông báo khả năng trễ và cho khách hàng quyết định tiếp tục hay hủy trước khi giao dịch được gửi không thể thu hồi.

## 9. Quy tắc chọn dịch vụ theo phạm vi ngân hàng và tài khoản nhận

Phạm vi phục vụ không chỉ là quốc gia hoặc tên ngân hàng. Dịch vụ có thể chỉ hỗ trợ một số loại tài khoản, đồng tiền, loại giao dịch hoặc nhóm khách hàng.

Trước khi cho phép khách hàng xác nhận, kiểm tra:

- Ngân hàng thụ hưởng có nằm trong danh sách định tuyến của dịch vụ.
- Mã ngân hàng và chi nhánh có đúng định dạng.
- Tài khoản/IBAN có cấu trúc phù hợp với quốc gia nhận.
- Loại tài khoản thụ hưởng có được nhận tiền từ dịch vụ đó không.
- Đồng tiền chuyển có được hỗ trợ và có cần quy đổi không.
- Dịch vụ có giới hạn theo loại khách hàng, mục đích hoặc kênh không.
- Ngân hàng nhận có đang ngừng nhận hoặc tạm dừng dịch vụ không.

Nếu ngân hàng nhận không hỗ trợ dịch vụ nhanh, ngân hàng gửi có thể đề xuất dịch vụ thông thường nếu thông tin và điều kiện phù hợp. Không được tự định tuyến sang một dịch vụ khác có thời gian, phí hoặc rủi ro khác mà không thông báo và nhận xác nhận của khách hàng.

## 10. Hạn mức, quyền phê duyệt và kiểm soát trước khi gửi

Mỗi dịch vụ có thể có hạn mức khác nhau. Hạn mức dịch vụ của mạng thanh toán không nhất thiết bằng hạn mức ngân hàng cấp cho khách hàng. Giao dịch chỉ được gửi khi đồng thời đáp ứng hạn mức sản phẩm, hạn mức khách hàng, hạn mức kênh, hạn mức còn lại trong ngày và quyền phê duyệt.

| Loại kiểm soát | Ví dụ quy tắc |
|---|---|
| Hạn mức theo giao dịch | Một lệnh không vượt số tiền tối đa của dịch vụ hoặc sản phẩm |
| Hạn mức ngày | Tổng số tiền các lệnh hợp lệ trong ngày không vượt ngưỡng khách hàng được cấp |
| Hạn mức theo kênh | Mobile Banking, Internet Banking và quầy có thể có ngưỡng khác nhau |
| Hạn mức theo khách hàng | Cá nhân, doanh nghiệp, nhóm rủi ro hoặc phân khúc có điều kiện khác nhau |
| Hạn mức ngoại tệ | Có thể chịu thêm giới hạn theo đồng tiền, mục đích và quy định ngoại hối |
| Quyền ký/phê duyệt | Lệnh doanh nghiệp có thể cần một hoặc nhiều người ký; lệnh lớn có thể cần cấp duyệt bổ sung |

Hồ sơ giao dịch phải lưu người khởi tạo, người xác nhận, người phê duyệt, hạn mức được áp dụng, kết quả kiểm tra số dư và trạng thái sàng lọc. Khi hạn mức hoặc quyền thay đổi trong lúc lệnh đang chờ, phải xác định thời điểm kiểm tra và thời điểm hiệu lực của thay đổi; không tự áp dụng quyết định mới hồi tố cho giao dịch đã hoàn tất hợp lệ.

## 11. Phí, tỷ giá và số tiền người nhận thực nhận

Trước khi khách hàng xác nhận, ngân hàng cần công bố số tiền ghi Nợ tài khoản nguồn, phí, thuế nếu có, tỷ giá và số tiền dự kiến đến tài khoản thụ hưởng. Với chuyển tiền quốc tế, phí trung gian hoặc tỷ giá của ngân hàng nhận có thể làm số tiền ròng khác dự kiến.

Ví dụ chuyển trong nước:

| Khoản mục | Số tiền |
|---|---:|
| Số tiền chuyển | 5.000.000 đồng |
| Phí dịch vụ | 11.000 đồng |
| Tổng ghi Nợ nếu thu phí từ tài khoản nguồn | 5.011.000 đồng |

Ngân hàng phải kiểm tra số dư có thể sử dụng đủ cho tổng số tiền ghi Nợ, không chỉ riêng số tiền chuyển. Nếu phí thu riêng bằng tiền mặt hoặc từ tài khoản khác, chứng từ phải thể hiện phương thức thu đó.

Với chuyển tiền quốc tế, cần lưu tỷ giá báo cho khách hàng, thời điểm báo, thời hạn hiệu lực, số tiền gốc theo đồng tiền nguồn, số tiền quy đổi và các loại phí. Nếu tỷ giá hết hiệu lực trước khi lệnh được xác nhận, cần báo tỷ giá mới và nhận lại chấp thuận nếu điều khoản yêu cầu. Không tự thay tỷ giá sau khi khách hàng đã chấp thuận mà không có căn cứ hợp đồng.

## 12. Vòng đời giao dịch và bút toán chuyển tiền đi

Một lệnh chuyển tiền liên ngân hàng thường trải qua các trạng thái: khởi tạo, kiểm tra thông tin, xác thực, chờ phê duyệt, kiểm tra số dư, giữ chỗ hoặc ghi Nợ, gửi mạng, nhận xác nhận, quyết toán, ngân hàng nhận ghi Có và hoàn tất. Tên trạng thái có thể khác nhau nhưng phải phân biệt rõ yêu cầu đã tiếp nhận với tiền đã được chuyển và người nhận đã nhận được tiền.

Ví dụ khách hàng chuyển 5.000.000 đồng từ tài khoản thanh toán:

### 12.1. Khi ngân hàng ghi Nợ và tạo nghĩa vụ thanh toán

Theo mô hình hạch toán phổ biến, sau khi lệnh được chấp nhận và ghi Nợ:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 5.000.000 | |
| Phải trả chuyển tiền liên ngân hàng/tài khoản thanh toán chờ | | 5.000.000 |

Số dư ghi sổ của khách hàng giảm 5 triệu đồng. Khoản phải trả thanh toán liên ngân hàng tăng tương ứng. Nếu trước đó đã tạo giữ chỗ 5 triệu, khi ghi Nợ phải giải phóng giữ chỗ tương ứng để không trừ tiền hai lần trong số dư có thể sử dụng.

### 12.2. Khi ngân hàng hoàn tất quyết toán

Khi nghĩa vụ thanh toán được quyết toán qua tài khoản thanh toán hoặc tài khoản ngân hàng đại lý, bút toán đối ứng có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền liên ngân hàng/tài khoản thanh toán chờ | 5.000.000 | |
| Tài khoản thanh toán tại ngân hàng trung ương/ngân hàng đại lý | | 5.000.000 |

Tên tài khoản cụ thể phụ thuộc sơ đồ kế toán và cơ chế quyết toán của ngân hàng. Bản chất là nghĩa vụ chuyển tiền đã được tất toán bằng tài sản thanh toán tương ứng.

Nếu giao dịch bị từ chối trước khi quyết toán nhưng tài khoản khách hàng đã bị ghi Nợ, ngân hàng hoàn trả bằng bút toán có tham chiếu:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền liên ngân hàng/tài khoản thanh toán chờ | 5.000.000 | |
| Tiền gửi khách hàng | | 5.000.000 |

Không xóa bút toán ghi Nợ ban đầu. Nếu kết quả chưa rõ, giữ nghĩa vụ chờ và tra soát; không tự hoàn tiền hoặc gửi lại lệnh mới khi chưa xác định trạng thái.

## 13. Giao dịch chuyển tiền đến và ghi Có người thụ hưởng

Khi ngân hàng nhận thông điệp chuyển tiền đến, phải xác định tiền đã được quyết toán hay mới chỉ là thông báo, tài khoản thụ hưởng có tồn tại và được phép nhận không, thông tin người nhận có khớp không và có yêu cầu kiểm tra bổ sung nào không.

Khi tiền đã được nhận/quyết toán và người thụ hưởng được xác định hợp lệ, bút toán khái quát có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán tại ngân hàng trung ương/ngân hàng đại lý | 5.000.000 | |
| Tiền gửi khách hàng thụ hưởng | | 5.000.000 |

Nếu ngân hàng đã nhận tiền nhưng chưa xác định được tài khoản thụ hưởng, khoản tiền phải được theo dõi trong tài khoản chờ hoặc nghĩa vụ phải trả phù hợp. Không ghi Có nhầm tài khoản chỉ để hoàn tất giao dịch. Khi xác định được người nhận, chuyển khoản từ tài khoản chờ sang tiền gửi khách hàng theo quy trình.

Nếu tài khoản thụ hưởng bị đóng, phong tỏa, chặn ghi Có hoặc thông tin sai, ngân hàng xử lý theo quy tắc mạng và chính sách nội bộ: yêu cầu làm rõ, giữ khoản tiền chờ, từ chối hoặc hoàn trả. Phải lưu mã tham chiếu gốc và lý do; không tự chuyển tiền sang tài khoản khác có tên gần giống.

## 14. Trạng thái chưa rõ kết quả, tra soát và hoàn trả

Lệnh có thể bị timeout sau khi ngân hàng đã gửi đến mạng nhưng chưa nhận phản hồi. Khi đó không thể kết luận giao dịch thất bại chỉ từ việc ứng dụng không nhận được kết quả. Ngân hàng phải tra cứu bằng mã lệnh gốc và mã tham chiếu mạng.

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| Mới tạo/chưa xác thực | Khách hàng chưa hoàn tất chỉ thị | Cho phép sửa/hủy theo chính sách; chưa ghi Nợ |
| Chờ phê duyệt | Đang chờ người có thẩm quyền | Chưa gửi mạng nếu quy trình yêu cầu duyệt trước |
| Đã giữ chỗ | Đã dành tiền cho lệnh | Số dư ghi sổ chưa đổi; số dư có thể sử dụng giảm |
| Đã ghi Nợ/chờ gửi | Tài khoản đã bị ghi Nợ, lệnh chưa có kết quả gửi cuối | Theo dõi nghĩa vụ thanh toán; không tạo lệnh thứ hai |
| Đã gửi/chờ phản hồi | Mạng đã nhận hoặc ngân hàng đã gửi nhưng chưa có kết quả cuối | Tra cứu theo mã gốc; giữ trạng thái chưa rõ |
| Đã quyết toán | Nghĩa vụ giữa các ngân hàng đã được quyết toán theo bằng chứng mạng | Đối chiếu tài khoản thanh toán và chờ kết quả ghi Có tại ngân hàng nhận nếu cần |
| Đã ghi Có người thụ hưởng | Ngân hàng nhận đã ghi Có tài khoản đích | Hoàn tất theo bằng chứng xác nhận |
| Bị từ chối | Mạng hoặc ngân hàng nhận từ chối | Xác định tiền đã bị ghi Nợ chưa; hoàn trả nếu đủ điều kiện |
| Đã hoàn trả | Tiền được trả về ngân hàng gửi hoặc tài khoản nguồn | Ghi nhận bút toán hoàn trả và phí theo điều khoản |

Nếu giao dịch đã ghi Nợ nhưng chưa có xác nhận cuối, ngân hàng cần kiểm tra trạng thái mạng, tài khoản thanh toán, báo cáo quyết toán và thông tin ngân hàng nhận. Không ghi Có lại khách hàng chỉ vì quá thời gian phản hồi. Nếu đã có bằng chứng thất bại và tiền được hoàn về, ghi bút toán hoàn trả riêng. Nếu giao dịch thành công, trả kết quả của lệnh gốc và không gửi lệnh mới.

## 15. Phân biệt retry cùng lệnh với hai lệnh hợp lệ

Một khách hàng có thể gửi lại cùng một lệnh vì không nhận được phản hồi. Đây là yêu cầu lấy lại kết quả của cùng chỉ thị, không phải một giao dịch mới. Hai lệnh hợp lệ có mã lệnh riêng và được khách hàng xác nhận riêng; cả hai có thể cùng trừ tiền từ một tài khoản nếu mỗi lệnh đều đáp ứng số dư, hạn mức và quyền phê duyệt.

| Trường hợp | Dấu hiệu | Kết quả nghiệp vụ |
|---|---|---|
| Retry cùng lệnh | Cùng mã lệnh gốc, cùng nội dung và cùng người yêu cầu | Trả trạng thái của lệnh gốc; không tạo thêm giữ chỗ, phí, ghi Nợ hoặc thông điệp thanh toán |
| Hai lệnh hợp lệ | Hai mã lệnh khác nhau và hai lần xác nhận riêng | Kiểm tra độc lập; nếu đủ điều kiện thì mỗi lệnh ghi Nợ và thanh toán một lần |
| Cùng mã nhưng nội dung đổi | Mã lệnh cũ nhưng số tiền, người thụ hưởng hoặc đồng tiền khác | Từ chối hoặc chuyển ngoại lệ xung đột; không ghi đè lệnh đã có |
| Không rõ kết quả sau khi gửi mạng | Chưa biết mạng đã nhận/quyết toán hay chưa | Tra cứu mã gốc và đối soát; không gửi lại như lệnh mới |

Ví dụ: tài khoản có số dư có thể sử dụng 12 triệu đồng. Khách hàng tạo lệnh IB-701 chuyển 4 triệu đồng. Ứng dụng timeout và gửi lại IB-701. Ngân hàng trả trạng thái của lệnh gốc, không giữ chỗ hoặc ghi Nợ thêm. Sau đó khách hàng chủ động tạo lệnh IB-702 cũng chuyển 4 triệu đồng. Đây là lệnh độc lập. Nếu quyền và hạn mức cho phép, cả hai lệnh có thể được thực hiện với tổng ghi Nợ 8 triệu đồng.

Nếu khách hàng tạo đồng thời hai lệnh độc lập, mỗi lệnh 8 triệu đồng trong khi số dư có thể sử dụng chỉ 12 triệu đồng, ngân hàng không được chấp nhận cả hai rồi để số dư âm ngoài hạn mức được phép. Kết quả từng lệnh phải phản ánh thứ tự xử lý, giữ chỗ và số dư còn lại.

Không dùng số tài khoản nguồn, CIF, số tiền hoặc người thụ hưởng làm khóa chống gửi trùng duy nhất. Những dữ liệu này có thể giống nhau trong hai giao dịch hợp lệ. Mã lệnh phải gắn với một chỉ thị cụ thể và nội dung không được thay đổi khi retry.

## 16. Chọn dịch vụ khi giao dịch có nhiều ràng buộc

Một số trường hợp cần ưu tiên điều kiện bắt buộc trước khi xét thời gian:

| Tình huống | Cách xử lý |
|---|---|
| Khách hàng cần nhận ngay nhưng ngân hàng thụ hưởng không tham gia dịch vụ nhanh | Đề xuất dịch vụ thông thường nếu phù hợp; thông báo lại thời gian và phí để khách hàng xác nhận |
| Số tiền vượt hạn mức dịch vụ nhanh nhưng nằm trong hạn mức kênh giá trị lớn | Kiểm tra hồ sơ và cấp phê duyệt; chỉ chuyển kênh nếu khách hàng đồng ý và dịch vụ đáp ứng |
| Khách hàng chọn chuyển quốc tế nhưng thiếu thông tin người nhận | Yêu cầu bổ sung thông tin trước khi gửi; không tự điền hoặc suy đoán người thụ hưởng |
| Lệnh sau cut-off nhưng khách hàng yêu cầu đến trong ngày | Kiểm tra dịch vụ khác có còn hoạt động và hỗ trợ người nhận không; không cam kết khi không có căn cứ |
| Tài khoản nguồn có đủ tiền chuyển nhưng không đủ phí | Thông báo tổng tiền cần ghi Nợ; chỉ thực hiện khi khách hàng nạp bổ sung hoặc chọn phương thức thu phí hợp lệ |
| Tài khoản nguồn bị hạn chế ghi Nợ | Không chuyển qua kênh khác để né hạn chế; chỉ xử lý khi căn cứ hạn chế cho phép hoặc được gỡ hợp lệ |
| Kết quả sàng lọc cần rà soát | Giữ lệnh theo quy trình; không tự chọn dịch vụ khác để bỏ qua kiểm soát |
| Giao dịch đã gửi nhưng chưa rõ kết quả | Tra soát lệnh gốc; không tạo lệnh mới dù dịch vụ khác có vẻ nhanh hơn |

Ngân hàng nên đưa ra phương án thay thế với thông tin so sánh đủ rõ: thời gian dự kiến, giờ phục vụ, phạm vi ngân hàng nhận, hạn mức, tổng phí, tỷ giá và điều kiện. Khách hàng phải xác nhận phương án mới trước khi ngân hàng thay đổi dịch vụ.

## 17. Tải cao, độ trễ và đối soát cuối ngày

Khi nhiều lệnh được gửi đồng thời, ngân hàng phải giữ đúng số dư, hạn mức và trạng thái của từng lệnh. Dịch vụ nhanh có thể có thời gian phản hồi ngắn nhưng vẫn cần theo dõi riêng độ trễ kiểm tra lệnh, gửi mạng, nhận xác nhận, quyết toán và ghi Có tại ngân hàng nhận.

Các yêu cầu nghiệp vụ:

- Đo độ trễ p95 và p99 từ lúc khách hàng xác nhận đến từng mốc: tiếp nhận, phê duyệt, ghi Nợ, gửi mạng, quyết toán và ghi Có người thụ hưởng.
- Số dư có thể sử dụng phải phản ánh mọi khoản giữ chỗ và ghi Nợ đã có hiệu lực trước khi chấp nhận lệnh mới.
- Hai lệnh độc lập cạnh tranh số dư phải được kiểm tra trên số dư cập nhật; không cùng sử dụng một phần tiền vượt số dư và hạn mức.
- Retry cùng mã không tạo thêm giữ chỗ, phí, bút toán hoặc thông điệp thanh toán; hai mã lệnh riêng vẫn được xét độc lập.
- Hạn mức ngày phải cộng gộp đúng phạm vi khách hàng, tài khoản và kênh theo chính sách.
- Khi mạng chậm hoặc không có kết quả, giữ trạng thái chưa rõ và tra cứu theo mã gốc; không tự hoàn tiền hoặc gửi lệnh mới.
- Bản ghi ngày giao dịch, ngày hạch toán, ngày giá trị và thời điểm gửi mạng phải được bảo toàn để tra soát.

Đối soát cuối ngày cần so khớp danh sách lệnh gửi đi, lệnh đến, thông điệp mạng, kết quả quyết toán, tài khoản thanh toán, tài khoản chờ, tiền gửi khách hàng, phí và giao dịch hoàn trả. Các khoản chưa khớp phải có mã lệnh, mã tham chiếu mạng, ngân hàng đối tác, số tiền, đồng tiền, trạng thái, nguyên nhân, người phụ trách và thời hạn xử lý.

Nếu ngân hàng đã ghi Nợ nhưng chưa có kết quả cuối, khoản phải trả chuyển tiền phải được theo dõi và đối chiếu với báo cáo mạng/tài khoản thanh toán. Nếu ngân hàng đã nhận tiền đến nhưng chưa ghi Có người thụ hưởng, khoản tiền phải nằm trong tài khoản chờ phù hợp và có người chịu trách nhiệm xử lý. Không tạo bút toán bù hoặc hoàn trả chỉ để làm khớp tổng số cuối ngày.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| IB-01 | Khách hàng chọn dịch vụ nhanh nhưng ngân hàng nhận không nằm trong phạm vi phục vụ | Không cho xác nhận dịch vụ nhanh; đề xuất phương án phù hợp và hiển thị lại thời gian/phí. |
| IB-02 | Khách hàng chọn dịch vụ thông thường trước cut-off | Lệnh được đưa vào chu kỳ phù hợp; ngày tiếp nhận, ngày gửi, ngày giá trị và thời gian dự kiến được lưu rõ. |
| IB-03 | Khách hàng gửi lệnh sau cut-off | Lệnh được xử lý theo chu kỳ tiếp theo hoặc dịch vụ khác được hỗ trợ; không cam kết thời gian của chu kỳ đã đóng. |
| IB-04 | Giao dịch phát sinh vào ngày nghỉ/ngày lễ | Áp dụng lịch dịch vụ và lịch ngân hàng liên quan; ngày giá trị và thời gian dự kiến được xác định đúng. |
| IB-05 | Khách hàng yêu cầu chuyển tiền giá trị lớn | Kiểm tra hạn mức, hồ sơ, người ký, cấp duyệt và giờ hoạt động trước khi gửi. |
| IB-06 | Khách hàng chuyển tiền quốc tế thiếu thông tin bắt buộc | Yêu cầu bổ sung; không gửi lệnh hoặc tự suy đoán dữ liệu người thụ hưởng. |
| IB-07 | Dịch vụ quốc tế có phí trung gian chưa xác định | Hiển thị phí đã biết và cảnh báo khoản phí có thể phát sinh theo điều khoản; không cam kết sai số tiền ròng. |
| IB-08 | Tỷ giá báo cho khách hàng hết hiệu lực trước khi xác nhận | Báo tỷ giá mới và lấy chấp thuận lại khi cần; không tự thay đổi tỷ giá đã chấp thuận. |
| IB-09 | Tài khoản nguồn đủ tiền chuyển nhưng thiếu phí | Không thực hiện nếu tổng ghi Nợ vượt số dư có thể sử dụng; thông báo tổng tiền cần có. |
| IB-10 | Lệnh cần phê duyệt nhiều cấp | Chỉ gửi khi đủ chữ ký/phê duyệt theo ma trận; lưu người duyệt và thời điểm. |
| IB-11 | Hai lệnh độc lập cạnh tranh số dư | Kiểm tra tuần tự trên số dư sau giữ chỗ/ghi Nợ; không chấp nhận vượt số dư và hạn mức. |
| IB-12 | Cùng một mã lệnh chuyển tiền được gửi lại sau timeout | Trả trạng thái lệnh gốc; không tạo thêm giữ chỗ, phí, ghi Nợ hoặc thông điệp mạng. |
| IB-13 | Hai mã lệnh khác nhau cùng chuyển từ một tài khoản | Xử lý độc lập; nếu đủ điều kiện thì mỗi lệnh có một lần ghi Nợ và thanh toán riêng. |
| IB-14 | Cùng mã lệnh nhưng đổi số tiền hoặc người thụ hưởng | Từ chối hoặc đưa vào ngoại lệ xung đột; không ghi đè lệnh gốc. |
| IB-15 | Ngân hàng gửi đã ghi Nợ nhưng chưa nhận kết quả mạng | Giữ trạng thái chưa rõ, theo dõi nghĩa vụ thanh toán và tra cứu mã gốc; không hoàn tiền hoặc gửi lệnh mới. |
| IB-16 | Mạng xác nhận quyết toán nhưng ngân hàng nhận chưa xác nhận ghi Có | Hiển thị đúng trạng thái quyết toán và phần ghi Có còn chờ; tiếp tục tra soát ngân hàng nhận. |
| IB-17 | Ngân hàng nhận tài khoản không tồn tại hoặc bị chặn ghi Có | Xử lý từ chối/chờ/hoàn trả theo quy tắc; không ghi Có nhầm tài khoản. |
| IB-18 | Giao dịch bị từ chối sau khi tài khoản nguồn đã ghi Nợ | Hoàn trả bằng bút toán riêng có tham chiếu; chỉ ghi Có khách hàng khi đủ căn cứ tiền được hoàn. |
| IB-19 | Giao dịch quốc tế bị ngân hàng trung gian trả lại | Theo dõi số tiền hoàn, phí và tỷ giá; cập nhật trạng thái và bút toán theo kết quả thực tế. |
| IB-20 | Đối soát cuối ngày có lệnh đã ghi Nợ nhưng chưa có kết quả cuối | Có danh sách ngoại lệ theo mã lệnh/mã mạng, số tiền, trạng thái, tài khoản chờ, người phụ trách và thời hạn; không tự tạo bút toán bù. |

Việc chọn dịch vụ chuyển tiền đạt yêu cầu khi phạm vi ngân hàng nhận, thời gian phục vụ, hạn mức, đồng tiền, phí và điều kiện tuân thủ được kiểm tra trước khi khách hàng xác nhận; trạng thái tiếp nhận, ghi Nợ, gửi mạng, quyết toán và ghi Có được phân biệt; mỗi lệnh chỉ tạo một lần tác động số dư; và mọi giao dịch chưa rõ kết quả được tra soát theo mã gốc đến khi có kết luận.
