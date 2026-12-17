# Dấu hiệu bất thường trong giao dịch so với hồ sơ khách hàng

Một giao dịch bất thường là giao dịch có đặc điểm khác đáng kể so với hồ sơ đã xác minh, mục đích sử dụng sản phẩm hoặc hành vi giao dịch hợp lý của khách hàng. Bất thường là tín hiệu cần kiểm tra, không tự động chứng minh gian lận. Ngân hàng cần đánh giá giao dịch trong bối cảnh khách hàng, kênh, người thụ hưởng, thời điểm, lịch sử gần đây và các sự kiện thay đổi hồ sơ.

Hồ sơ khách hàng tạo đường cơ sở để so sánh: nghề nghiệp hoặc ngành kinh doanh, nguồn thu nhập, quy mô dòng tiền dự kiến, mục đích tài khoản, địa bàn hoạt động, sản phẩm sử dụng, người thụ hưởng thường xuyên và lịch sử giao dịch. Khi một lệnh lệch khỏi đường cơ sở, ngân hàng xem xét mức độ lệch, số lượng tín hiệu đồng thời, giá trị tiền, khả năng khách hàng giải thích và hậu quả nếu giao dịch được thực hiện trái phép.

Kiểm soát gian lận phải gắn với trạng thái tiền. Cảnh báo chưa phải bút toán; giữ giao dịch làm giảm số dư khả dụng nhưng chưa nhất thiết làm giảm số dư sổ cái; từ chối trước khi ghi sổ không tạo khoản ghi Nợ cuối cùng; giao dịch đã ghi sổ chỉ được đảo/hoàn theo quy trình có liên kết với giao dịch gốc. Cần phân biệt retry cùng một lệnh với hai lệnh riêng biệt hợp lệ, kể cả khi cùng tài khoản nguồn, cùng số tiền và cùng người thụ hưởng.

Các ngưỡng, thời gian và số tiền trong bài là giả định học tập để minh họa cách đánh giá. Ngân hàng phải hiệu chỉnh theo sản phẩm, phân khúc khách hàng, khẩu vị rủi ro, hợp đồng, quy định và thẩm quyền được phê duyệt.

## 1. Hồ sơ khách hàng làm đường cơ sở kiểm soát

### 1.1. Hồ sơ cần dùng

Hồ sơ phục vụ so sánh giao dịch nên có các nhóm thông tin:

| Nhóm dữ liệu | Nội dung cần biết | Ý nghĩa khi đánh giá giao dịch |
|---|---|---|
| Định danh và quan hệ | Khách hàng cá nhân/doanh nghiệp, người đại diện, người được ủy quyền, chủ sở hữu hưởng lợi theo hồ sơ | Xác định ai có quyền ra lệnh và ai liên quan đến tài khoản. |
| Nghề nghiệp/ngành kinh doanh | Nghề nghiệp, ngành, quy mô và mô hình hoạt động đã khai báo | Ước lượng loại, quy mô và tần suất dòng tiền phù hợp. |
| Nguồn tiền | Lương, doanh thu, tiền bán tài sản, vốn góp, khoản vay hoặc nguồn đã xác minh | Đánh giá giao dịch có phù hợp nguồn tiền đã biết hay cần giải thích. |
| Mục đích tài khoản/sản phẩm | Tài khoản nhận lương, thanh toán kinh doanh, tiết kiệm, thẻ, khoản vay | Phân biệt giao dịch phù hợp với mục đích sử dụng. |
| Quy mô giao dịch | Giá trị đơn lẻ, tổng giá trị ngày/tháng, tần suất, số dư thường thấy | Nhận diện thay đổi đột ngột về số tiền và tốc độ luân chuyển. |
| Đối tác thường xuyên | Người thụ hưởng, nhà cung cấp, khách hàng, tài khoản liên kết | Nhận diện người thụ hưởng mới hoặc thay đổi bất thường. |
| Kênh và thiết bị | Quầy, ATM, ứng dụng, Internet Banking, thiết bị đã đăng ký | So sánh với cách khách hàng thường xác thực và giao dịch. |
| Địa bàn và thời gian | Khu vực hoạt động, múi giờ, khung giờ thường giao dịch | Phát hiện thay đổi địa lý hoặc thời gian cần kiểm tra. |
| Sự kiện gần đây | Đổi số điện thoại, thiết bị, mật khẩu, người đại diện, hạn mức, địa chỉ | Nhận diện giao dịch phát sinh ngay sau thay đổi nhạy cảm. |
| Lịch sử kiểm soát | Cảnh báo đã xác minh, tranh chấp, giao dịch bị từ chối, xác nhận của khách hàng | Tránh lặp lại cảnh báo đã giải quyết và nhận biết dấu hiệu tái diễn. |

Chỉ sử dụng dữ liệu cần thiết, có nguồn và có thời điểm cập nhật. Không suy đoán nghề nghiệp, thu nhập, quan hệ hoặc rủi ro chỉ từ tên, địa chỉ chung hay đặc điểm nhạy cảm không liên quan đến giao dịch.

### 1.2. Hồ sơ cá nhân và hồ sơ doanh nghiệp khác nhau

Khách hàng nhận lương thường có dòng tiền vào theo chu kỳ, sau đó chi tiêu và chuyển tiền cho một nhóm người thụ hưởng quen thuộc. Doanh nghiệp bán lẻ có thể có nhiều khoản thu nhỏ, tần suất cao và nhiều khoản chi cho nhà cung cấp. Doanh nghiệp xây dựng có thể có khoản thanh toán lớn theo tiến độ hợp đồng. Vì vậy, một ngưỡng tiền hoặc số lượng giao dịch dùng chung cho mọi khách hàng dễ tạo cảnh báo sai.

Với doanh nghiệp, cần xem xét thêm ngành nghề, mùa vụ, chu kỳ thu/chi, hợp đồng, danh sách nhà cung cấp, chi nhánh, tài khoản trả lương và người có thẩm quyền ký. Một khoản chuyển lớn có thể hợp lý nếu khớp hợp đồng hoặc kỳ thanh toán; cùng khoản tiền đó có thể bất thường nếu đi đến người thụ hưởng mới, không có mục đích rõ và xuất hiện ngay sau khi thay đổi người dùng được ủy quyền.

### 1.3. Hồ sơ phải có thời điểm hiệu lực

Mỗi thay đổi quan trọng cần lưu giá trị trước/sau, người yêu cầu, bằng chứng xác minh, người phê duyệt và thời điểm hiệu lực. Ví dụ, số điện thoại mới chỉ trở thành số liên hệ đáng tin cậy sau khi hoàn tất xác minh theo quy định. Không dùng một thay đổi vừa được nhập nhưng chưa xác minh để làm căn cứ bỏ cảnh báo cho giao dịch lớn.

Nếu khách hàng vừa đổi nghề nghiệp, mở rộng kinh doanh, bán tài sản hoặc đi công tác, có thể xuất hiện giao dịch khác thường nhưng hợp pháp. Cần ghi nhận thông tin cập nhật đã được xác minh để đường cơ sở phản ánh hoạt động mới; không hạ mức cảnh báo chỉ dựa trên lời giải thích chưa được kiểm tra.

## 2. Đường cơ sở giao dịch và cách so sánh

### 2.1. Các chỉ số đường cơ sở

Đường cơ sở có thể được mô tả bằng:

- Giá trị trung vị và khoảng dao động của giao dịch đơn lẻ.
- Tổng giá trị ghi Nợ/ghi Có trong ngày và trong kỳ.
- Số giao dịch trung bình theo giờ/ngày/tuần.
- Số người thụ hưởng mới trong một khoảng thời gian.
- Tỷ lệ tiền vào rồi chuyển ra trong thời gian ngắn.
- Tỷ lệ rút tiền mặt so với dòng tiền vào.
- Tần suất giao dịch quốc tế hoặc giao dịch ngoài địa bàn quen thuộc.
- Kênh, thiết bị và phương thức xác thực thường sử dụng.
- Mức sử dụng hạn mức và số lần giao dịch gần sát giới hạn.

Không chỉ so với trung bình. Một vài giao dịch rất lớn có thể kéo trung bình lên cao; trung vị, phân vị và khoảng dao động thường mô tả thói quen tốt hơn. Đường cơ sở cần đủ dữ liệu và được phân đoạn theo loại khách hàng, sản phẩm và thời gian.

### 2.2. So sánh với khách hàng và nhóm tương đồng

Nên kết hợp hai góc nhìn:

1. **So với chính khách hàng:** giao dịch có khác lịch sử gần đây và lịch sử dài hạn của tài khoản không?
2. **So với nhóm tương đồng:** quy mô và tần suất có khác đáng kể so với khách hàng cùng loại sản phẩm/ngành/quy mô không?

Nếu khách hàng mới chưa có lịch sử, đường cơ sở cá nhân còn yếu. Khi đó cần dựa vào hồ sơ đã xác minh, mục đích mở tài khoản, hạn mức được cấp và nhóm tương đồng; không coi thiếu lịch sử là bằng chứng gian lận.

### 2.3. Thay đổi hợp lý theo chu kỳ

Các thời điểm trả lương, thưởng, mùa bán hàng, kỳ đóng học phí, thanh toán hợp đồng, thuế hoặc ngày lễ có thể làm tăng dòng tiền. Hệ thống và nhân viên cần biết lịch mùa vụ đã được xác nhận. Một thay đổi có giải thích hợp lý vẫn phải kiểm tra nếu có dấu hiệu khác như thiết bị lạ, người thụ hưởng rủi ro hoặc khách hàng phủ nhận lệnh.

### 2.4. Không lấy một chỉ số làm kết luận

Giao dịch lớn hơn thường lệ có thể hợp pháp. Người thụ hưởng mới có thể là nhà cung cấp mới. Đăng nhập từ địa bàn khác có thể do khách hàng đi công tác. Cảnh báo mạnh hơn khi nhiều tín hiệu độc lập cùng xuất hiện, ví dụ tài khoản lâu không hoạt động, thiết bị mới, vừa đổi số điện thoại, thêm người thụ hưởng mới và chuyển gần hết số dư trong vài phút.

## 3. Nhóm dấu hiệu bất thường theo giao dịch

### 3.1. Bất thường về số tiền

- Giá trị đơn lẻ vượt xa mức thường thấy của khách hàng.
- Tổng tiền trong ngày tăng đột ngột dù từng giao dịch riêng lẻ không lớn.
- Giao dịch làm số dư giảm gần hết trong khi tài khoản thường duy trì số dư ổn định.
- Nhiều giao dịch được chia nhỏ quanh ngưỡng kiểm soát hoặc hạn mức.
- Số tiền không phù hợp với thu nhập, doanh thu hoặc mục đích sản phẩm đã khai báo.
- Số tiền chuyển đi gần bằng số tiền vừa nhận từ nguồn mới.

Chia nhỏ giao dịch là dấu hiệu cần xem xét khi các lệnh có liên hệ về thời gian, người thụ hưởng, mục đích và cách xác thực. Không mặc định các khoản thanh toán nhỏ lặp lại là gian lận; doanh nghiệp có thể có lịch chi trả hoặc thu hộ hợp pháp.

### 3.2. Bất thường về tần suất và tốc độ

- Nhiều lệnh liên tiếp trong vài phút sau thời gian dài không hoạt động.
- Số giao dịch tăng mạnh so với tần suất lịch sử.
- Nhiều người thụ hưởng mới được thêm rồi nhận tiền ngay.
- Tiền vào và rút/chuyển ra gần như ngay lập tức.
- Một tài khoản nhận tiền từ nhiều nguồn không liên quan rồi chuyển tiếp đi.
- Nhiều giao dịch thất bại, sau đó là một giao dịch thành công có giá trị lớn.

Đánh giá theo cả số lượng và tổng giá trị. Mười lệnh 5 triệu có thể tạo mức rủi ro khác một lệnh 50 triệu dù tổng tiền bằng nhau, nhất là khi người thụ hưởng, thiết bị hoặc mục đích khác nhau.

### 3.3. Bất thường về thời gian

- Giao dịch vào khung giờ hiếm khi được khách hàng sử dụng.
- Lệnh lớn phát sinh ngay sau đổi mật khẩu, đổi SIM, đăng ký thiết bị hoặc đặt lại thông tin xác thực.
- Tài khoản không hoạt động nhiều tháng đột nhiên có giao dịch lớn.
- Giao dịch diễn ra liên tục ngoài chu kỳ hoạt động thông thường của doanh nghiệp.
- Nhiều lệnh được tạo sát giờ cắt hoặc trong thời gian nhân viên khó xác minh.

Giao dịch ngoài giờ không tự động là gian lận. Cần so sánh với lịch sử, loại sản phẩm, lịch kinh doanh và các tín hiệu khác.

### 3.4. Bất thường về địa lý

- Giao dịch tại địa bàn khác xa nơi khách hàng thường hoạt động.
- Hai giao dịch gần nhau xuất hiện ở những địa điểm khó có thể di chuyển kịp.
- Giao dịch quốc tế không phù hợp với hồ sơ sử dụng sản phẩm.
- Địa bàn người thụ hưởng hoặc ngân hàng nhận khác với mục đích thanh toán đã khai báo.

Địa chỉ IP, vị trí thiết bị hoặc vị trí ATM có thể không chính xác tuyệt đối. VPN, roaming, mạng doanh nghiệp và dịch vụ định tuyến có thể làm sai lệch vị trí. Không từ chối chỉ dựa vào một tín hiệu địa lý chưa được xác minh.

### 3.5. Bất thường về thiết bị, kênh và xác thực

- Thiết bị mới được đăng ký ngay trước giao dịch lớn.
- Nhiều lần xác thực thất bại trước khi có giao dịch thành công.
- Thay đổi số điện thoại/email nhận OTP rồi chuyển tiền ngay.
- Chuyển từ giao dịch tại quầy quen thuộc sang kênh số mới hoặc ngược lại trong hoàn cảnh bất thường.
- Có dấu hiệu người khác kiểm soát phiên đăng nhập hoặc khách hàng phủ nhận việc thực hiện.

Một lần đổi điện thoại hợp pháp không phải bằng chứng chiếm đoạt tài khoản. Cần kiểm tra thời điểm, cách xác minh thiết bị, lịch sử khách hàng và việc khách hàng có xác nhận giao dịch hay không.

### 3.6. Bất thường về người thụ hưởng

- Người thụ hưởng mới nhận số tiền lớn ngay sau khi được thêm.
- Tên người thụ hưởng gần giống đối tác quen thuộc nhưng tài khoản nhận khác.
- Khách hàng thường chuyển cho một nhóm nhỏ nhưng đột nhiên chuyển tới nhiều tài khoản mới.
- Nhiều khách hàng không liên quan cùng chuyển tới một tài khoản nhận có dấu hiệu tập trung bất thường.
- Tài khoản nhận thay đổi ngay trước lần thanh toán hóa đơn hoặc hợp đồng.

Với thay đổi tài khoản nhà cung cấp, cần xác minh qua kênh liên hệ đã đăng ký trước đó, không chỉ dùng số điện thoại/email nằm trong thông báo thay đổi mới nhận được.

### 3.7. Bất thường về luồng tiền

- Tiền vừa nhận từ nguồn chưa biết đã được chuyển gần hết đi.
- Nhiều khoản vào từ các tài khoản không liên quan rồi chuyển tới cùng một người thụ hưởng.
- Dòng tiền đi qua tài khoản cá nhân nhưng có đặc điểm của hoạt động kinh doanh lớn.
- Tài khoản nhận tiền thường xuyên chuyển tiếp đi ngay mà không phù hợp mục đích đã khai báo.
- Tiền được chia qua nhiều tài khoản rồi tập trung lại.

Một mô hình dòng tiền bất thường có thể cần chuyển sang quy trình kiểm tra gian lận, kiểm soát tài chính bất hợp pháp hoặc rà soát tuân thủ liên quan. Không tự kết luận tội phạm chỉ từ mô hình giao dịch.

## 4. Dấu hiệu theo loại sản phẩm và kênh ngân hàng

### 4.1. Tài khoản thanh toán và chuyển khoản

Các dấu hiệu cần xem xét:

- Tài khoản lâu không hoạt động, sau đó nhận tiền và chuyển đi ngay.
- Thêm người thụ hưởng mới rồi chuyển gần hết số dư.
- Nhiều lệnh có tổng tiền cao bất thường trong thời gian ngắn.
- Thay đổi thông tin xác thực và hạn mức trước khi chuyển tiền.
- Lệnh chuyển có thông tin người thụ hưởng khác với nội dung giao dịch đã xác nhận.

Kiểm tra số dư khả dụng, số dư sổ cái, hạn mức giao dịch, các khoản giữ tiền hiện có và trạng thái từng lệnh trước khi quyết định giữ hoặc từ chối.

### 4.2. Thẻ thanh toán

Các dấu hiệu có thể gồm:

- Nhiều giao dịch nhỏ liên tiếp tại đơn vị chấp nhận thẻ mới.
- Giao dịch trực tuyến hoặc giao dịch không hiện diện thẻ tăng đột ngột.
- Nhiều lần từ chối rồi một giao dịch lớn thành công.
- Giao dịch tại các địa điểm không phù hợp với lịch sử hoặc khả năng di chuyển.
- Chi tiêu tăng mạnh ngay sau khi thẻ được cấp lại hoặc thông tin thẻ thay đổi.

Phân biệt giao dịch ủy quyền thẻ đang giữ tiền với giao dịch đã quyết toán. Hủy ủy quyền thường giải phóng khoản giữ; hoàn trả sau quyết toán phải có giao dịch credit/refund liên kết, không xóa giao dịch mua gốc.

### 4.3. Tiền mặt, ATM và quầy

Các dấu hiệu:

- Rút tiền mặt nhiều lần trong thời gian ngắn.
- Nhiều lần rút gần hạn mức mỗi lần hoặc hạn mức ngày.
- Rút tiền ngay sau khoản tiền lớn vừa vào.
- Giao dịch tại địa điểm hoặc thời gian khác thường.
- Người đến quầy không khớp hồ sơ đại diện/ủy quyền hoặc có dấu hiệu bị hướng dẫn từ xa.

Nhân viên phải kiểm tra giấy tờ, quyền giao dịch, tình trạng tài khoản và quy trình xác minh tại quầy. Không chỉ dựa vào chữ ký hoặc việc người giao dịch biết thông tin cá nhân nếu có dấu hiệu bị chiếm đoạt.

### 4.4. Tài khoản doanh nghiệp và trả lương

- Thay đổi người duyệt hoặc người thụ hưởng ngay trước kỳ thanh toán.
- Lệnh chi vượt quy mô hoạt động hoặc không khớp bảng kê.
- Một người khởi tạo và tự phê duyệt trái với ma trận phân quyền.
- Danh sách trả lương xuất hiện tài khoản mới hoặc thay đổi hàng loạt.
- Nhiều khoản thanh toán được chia nhỏ để né ngưỡng phê duyệt.

Đối chiếu hợp đồng, hóa đơn, bảng lương, danh sách nhà cung cấp, người ký và hạn mức theo từng cấp phê duyệt.

### 4.5. Tiền gửi, khoản vay và giải ngân

- Đề nghị thay đổi tài khoản nhận giải ngân sát ngày giải ngân.
- Tài khoản nhận tiền không thuộc người vay hoặc bên thụ hưởng được phê duyệt.
- Tất toán khoản vay bằng nguồn tiền bất thường rồi rút/chuyển ngay.
- Nhiều yêu cầu rút tiền gửi trước hạn không phù hợp lịch sử.
- Thay đổi thông tin liên hệ hoặc người nhận tiền trước khi yêu cầu giải ngân/đáo hạn.

Kiểm tra hợp đồng, người thụ hưởng, tài khoản nhận đã đăng ký, quyền phê duyệt và nguồn tiền. Không sửa tài khoản nhận giải ngân chỉ dựa trên email hoặc cuộc gọi chưa xác minh.

## 5. Kết hợp tín hiệu và phân tầng rủi ro

### 5.1. Đánh giá theo tổ hợp

Một giao dịch có thể có một tín hiệu yếu nhưng nhiều tín hiệu cùng xuất hiện tạo rủi ro cao hơn. Ví dụ:

| Tín hiệu | Mức cảnh báo tham khảo |
|---|---|
| Giá trị cao hơn mức thường thấy nhưng người thụ hưởng quen thuộc và thiết bị đã xác minh | Cần xem xét, chưa đủ kết luận. |
| Người thụ hưởng mới nhưng số tiền nhỏ, khách hàng xác nhận và mục đích rõ | Có thể yêu cầu xác thực bổ sung theo chính sách. |
| Tài khoản không hoạt động 90 ngày, thiết bị mới, vừa đổi SIM và thêm người thụ hưởng mới | Rủi ro cao hơn, cần xác minh trước khi thực hiện lệnh lớn. |
| Nhiều lệnh lớn liên tiếp, khách hàng phủ nhận, thiết bị không quen và tiền đang chờ xử lý | Cần giữ/từ chối theo thẩm quyền và quy trình. |

Không cộng điểm máy móc nếu dữ liệu đầu vào không đáng tin hoặc các tín hiệu phụ thuộc lẫn nhau. Ví dụ, vị trí lạ và địa chỉ IP lạ có thể cùng xuất phát từ một VPN, không phải hai bằng chứng độc lập.

### 5.2. Phân tầng xử lý minh họa

| Tầng | Tình trạng | Hành động nghiệp vụ |
|---|---|---|
| Thấp | Một dấu hiệu nhẹ, hồ sơ vẫn nhất quán | Ghi nhận, tiếp tục theo dõi hoặc xác thực thông thường. |
| Trung bình | Có một số thay đổi đáng kể nhưng chưa có bằng chứng chiếm đoạt | Yêu cầu xác thực bổ sung, kiểm tra mục đích hoặc xác nhận người thụ hưởng. |
| Cao | Nhiều tín hiệu độc lập, giá trị lớn hoặc có dấu hiệu tài khoản bị kiểm soát trái phép | Giữ giao dịch nếu được phép, chuyển chuyên viên xử lý và liên hệ khách hàng qua kênh đã xác minh. |
| Nghiêm trọng | Khách hàng phủ nhận, xác thực thất bại hoặc có bằng chứng gian lận rõ | Từ chối lệnh chưa ghi sổ, khóa phạm vi cần thiết hoặc xử lý giao dịch đã ghi sổ theo thẩm quyền và quy định. |

Các tầng này là ví dụ. Ngưỡng và hành động cụ thể phải được phê duyệt theo sản phẩm, kênh, mức tiền và khẩu vị rủi ro.

### 5.3. Xác minh khách hàng

Khi cần xác minh:

- Dùng số điện thoại hoặc kênh liên hệ đã đăng ký và đã xác minh trước sự kiện đáng ngờ.
- Không gọi vào số điện thoại vừa được thay đổi trong cùng phiên đáng ngờ nếu chưa xác minh độc lập.
- Hỏi khách hàng có nhận biết người thụ hưởng, số tiền, mục đích và thời điểm không.
- Với doanh nghiệp, xác minh người đại diện/người duyệt theo hồ sơ và ma trận quyền.
- Ghi nhận câu trả lời, thời gian, kênh và nhân viên thực hiện.
- Nếu khách hàng không liên lạc được, giữ trạng thái theo chính sách; không tự coi im lặng là đồng ý.

Không tiết lộ quy tắc phát hiện chi tiết hoặc thông tin có thể giúp đối tượng né kiểm soát. Nội dung trao đổi với khách hàng phải theo kịch bản được duyệt.

## 6. Quyết định kiểm soát và quyền phê duyệt

### 6.1. Các quyết định khác nhau

| Quyết định | Ý nghĩa | Tác động |
|---|---|---|
| Cảnh báo | Đánh dấu giao dịch cần xem xét | Chưa tự thay đổi số dư. |
| Xác thực bổ sung | Yêu cầu khách hàng xác nhận thêm | Giao dịch có thể chờ trong thời gian xác minh. |
| Giữ giao dịch | Tạm giữ tiền/lệnh trong phạm vi được phép | Số dư khả dụng giảm; số dư sổ cái có thể chưa đổi. |
| Từ chối trước ghi sổ | Không thực hiện lệnh | Không tạo khoản ghi Nợ cuối cùng; giải phóng khoản giữ nếu đã tạo. |
| Phong tỏa hạn chế | Hạn chế một số giao dịch hoặc phạm vi tài khoản | Chỉ áp dụng theo căn cứ và thẩm quyền; phải nêu rõ phạm vi. |
| Cho phép tiếp tục | Kết luận giao dịch hợp lệ sau xác minh | Tiếp tục xử lý và ghi sổ theo quy trình. |
| Đảo/hoàn/thu hồi | Xử lý giao dịch đã ghi sổ hoặc đã gửi đi | Cần liên kết giao dịch gốc, căn cứ và trạng thái thực tế. |

Không dùng một quyết định thay cho quyết định khác. Cảnh báo không đồng nghĩa phong tỏa; giữ giao dịch không đồng nghĩa đã từ chối; yêu cầu thu hồi liên ngân hàng không bảo đảm tiền sẽ quay về.

### 6.2. Ma trận quyền phê duyệt minh họa

| Vai trò | Có thể thực hiện | Không tự quyết định |
|---|---|---|
| Nhân viên giao dịch/chăm sóc | Thu thập thông tin, xác minh theo kịch bản, ghi nhận phản hồi | Tự giải phóng cảnh báo nghiêm trọng hoặc tự đảo bút toán. |
| Chuyên viên kiểm soát gian lận | Phân tích tín hiệu, đề xuất giữ/từ chối, xử lý cảnh báo theo quyền được giao | Vượt hạn mức phê duyệt hoặc tự thay đổi hồ sơ KYC. |
| Kiểm soát viên/quản lý | Phê duyệt quyết định theo hạn mức và loại rủi ro được giao | Phê duyệt giao dịch ngoài thẩm quyền hoặc bỏ qua lệnh phong tỏa hợp pháp. |
| Bộ phận vận hành thanh toán | Thực hiện giữ, giải phóng, từ chối hoặc tra soát theo quyết định đã duyệt | Tự kết luận khách hàng gian lận hoặc tự sửa nội dung phê duyệt. |
| Cấp quản lý rủi ro/pháp chế theo phân quyền | Quyết định trường hợp nghiêm trọng, phong tỏa phạm vi rộng hoặc ngoại lệ | Hành động ngoài căn cứ pháp lý/chính sách. |

Ngân hàng phải có nguyên tắc phân tách người đề xuất, người phê duyệt và người thực hiện đối với quyết định có ảnh hưởng lớn. Giao dịch giá trị cao hoặc có nguy cơ tổn thất lớn có thể cần phê duyệt hai cấp; ngưỡng phải theo chính sách thực tế.

### 6.3. Phạm vi hạn chế

Khi chỉ một lệnh chuyển tiền có dấu hiệu bất thường, cân nhắc giữ lệnh đó trước. Chỉ hạn chế toàn tài khoản hoặc nhiều kênh khi có căn cứ cho thấy quyền kiểm soát tài khoản bị xâm phạm hoặc quy định yêu cầu. Quyết định phải ghi rõ:

- Tài khoản, thẻ, kênh hoặc giao dịch bị hạn chế.
- Loại giao dịch bị chặn và giao dịch nào vẫn được phép.
- Lý do, căn cứ, người phê duyệt và thời điểm bắt đầu.
- Điều kiện rà soát lại và giải tỏa.
- Cách xử lý tiền đang giữ và giao dịch đang chờ.

## 7. Tác động đến số dư và bút toán

### 7.1. Phân biệt số dư sổ cái và số dư khả dụng

Số dư sổ cái phản ánh các bút toán đã ghi sổ. Số dư khả dụng phản ánh số tiền khách hàng có thể sử dụng sau khi xét các khoản giữ, phong tỏa và hạn chế hợp lệ.

\[
AvailableBalance = LedgerBalance - ExistingHolds - NewFraudHold
\]

Đây là công thức minh họa cho tài khoản không có khoản cộng/trừ khả dụng khác. Nếu có hạn mức thấu chi, khoản phong tỏa khác hoặc giao dịch chờ, phải đưa vào công thức theo chính sách sản phẩm.

### 7.2. Giữ giao dịch trước khi ghi sổ

Khi lệnh chuyển tiền bị giữ để xác minh:

- Số dư sổ cái chưa giảm nếu chưa có bút toán ghi Nợ.
- Số dư khả dụng giảm theo số tiền được giữ.
- Lệnh ở trạng thái chờ kiểm soát.
- Không ghi nhận giao dịch thành công cho người thụ hưởng.
- Nếu lệnh bị từ chối, giải phóng khoản giữ đúng một lần.
- Nếu lệnh được duyệt, chuyển từ khoản giữ sang giao dịch thanh toán, không giữ và trừ tiền hai lần.

### 7.3. Giao dịch được duyệt và ghi sổ

Khi giao dịch chuyển tiền được thực hiện:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng | Tiền gửi người thụ hưởng/clearing | Số tiền chuyển |

Tài khoản đối ứng cụ thể tùy chuyển nội bộ hay liên ngân hàng. Nếu khoản giữ đã tồn tại, khi ghi sổ phải giải phóng khoản giữ tương ứng để số dư khả dụng không bị trừ hai lần.

### 7.4. Giao dịch bị từ chối

Nếu lệnh bị từ chối trước ghi sổ, không tạo bút toán giảm tiền gửi khách hàng. Nếu đã giữ tiền, giải phóng khoản giữ; số dư khả dụng tăng lại, số dư sổ cái không đổi.

### 7.5. Giao dịch đã ghi sổ nhưng sau đó xác định gian lận

Không xóa bút toán gốc. Tùy trạng thái thanh toán:

- Nếu tiền còn trong nội bộ ngân hàng và có căn cứ phong tỏa hợp lệ, giữ phần tiền có thể kiểm soát.
- Nếu tiền đã chuyển sang ngân hàng khác, gửi yêu cầu tra soát/thu hồi theo quy trình; không khẳng định thu hồi thành công trước khi có xác nhận.
- Nếu được hoàn trả, ghi nhận dòng tiền hoàn về có liên kết giao dịch gốc.
- Nếu phát sinh tổn thất, xử lý theo quy trình tổn thất gian lận và tranh chấp.

### 7.6. Ví dụ bút toán khoản giữ

Khoản giữ trước ghi sổ có thể được theo dõi ở sổ phụ/trạng thái giữ tiền, không nhất thiết là bút toán kế toán sổ cái. Nếu hệ thống kế toán có tài khoản kiểm soát ngoại bảng cho khoản giữ, dùng đúng sơ đồ tài khoản được duyệt. Không tự ghi giảm tiền gửi khách hàng trước khi giao dịch thực sự được ghi sổ.

## 8. Tình huống thực hành: tài khoản C-204 có chuỗi chuyển tiền bất thường

### 8.1. Hồ sơ và lịch sử thông thường

Khách hàng cá nhân C-204 đã sử dụng tài khoản thanh toán trong 3 năm. Hồ sơ đã xác minh:

| Thuộc tính | Hồ sơ/đường cơ sở |
|---|---|
| Nguồn thu chính | Lương hàng tháng |
| Tiền lương thường nhận | 32–38 triệu VND/tháng |
| Chuyển khoản đơn lẻ thường thấy | 6–12 triệu VND |
| Tổng chuyển đi trong ngày thường thấy | 0–15 triệu VND |
| Người thụ hưởng thường xuyên | 3 tài khoản trong nước đã lưu |
| Kênh thường dùng | Ứng dụng ngân hàng trên thiết bị đã đăng ký |
| Hoạt động gần đây | Không có giao dịch chủ động trong 90 ngày |
| Số dư sổ cái trước tình huống | 520 triệu VND |
| Khoản giữ hợp lệ đã có | 20 triệu VND |
| Số dư khả dụng trước tình huống | 500 triệu VND |

Trong cùng ngày, hồ sơ ghi nhận số điện thoại vừa thay đổi và một thiết bị mới được đăng ký. Sau đó, khách hàng thêm người thụ hưởng mới và phát sinh ba lệnh chuyển tiền liên tiếp trong 20 phút.

### 8.2. Ba lệnh cần kiểm tra

| Mã giao dịch | Số tiền | Người thụ hưởng | Thời điểm | Trạng thái ban đầu |
|---|---:|---|---|---|
| T-901 | 85.000.000 | Người thụ hưởng mới A | 10:02 | Chờ kiểm soát |
| T-902 | 82.000.000 | Người thụ hưởng mới B | 10:09 | Chờ kiểm soát |
| T-903 | 79.000.000 | Người thụ hưởng mới C | 10:18 | Chờ kiểm soát |
| **Tổng** | **246.000.000** | 3 người thụ hưởng mới | 20 phút | |

Các tín hiệu cùng xuất hiện:

- Tổng tiền chuyển đi trong 20 phút là 246 triệu, cao hơn nhiều so với mức thường ngày 0–15 triệu.
- Cả ba người thụ hưởng đều mới.
- Tài khoản vừa hoạt động lại sau 90 ngày không có giao dịch chủ động.
- Thiết bị và số điện thoại vừa thay đổi.
- Tổng lệnh chiếm gần một nửa số dư khả dụng trước đó.

Các dấu hiệu đủ để chuyển sang xác minh tăng cường theo giả định chính sách. Chúng chưa tự chứng minh khách hàng bị chiếm đoạt tài khoản.

### 8.3. Tính số dư khi giữ cả ba lệnh

Trước khi giữ:

\[
Available = 520 - 20 = 500\ triệu\ VND
\]

Tổng tiền giữ:

\[
NewFraudHold = 85 + 82 + 79 = 246\ triệu\ VND
\]

Sau khi giữ:

\[
Available = 520 - 20 - 246 = 254\ triệu\ VND
\]

| Chỉ tiêu | Trước giữ | Sau giữ |
|---|---:|---:|
| Số dư sổ cái | 520 triệu | 520 triệu |
| Khoản giữ cũ | 20 triệu | 20 triệu |
| Khoản giữ mới do kiểm soát | 0 | 246 triệu |
| Số dư khả dụng | 500 triệu | 254 triệu |
| Tiền đã chuyển thành công | 0 | 0 |

Giữ giao dịch làm giảm số dư khả dụng 246 triệu nhưng chưa làm giảm số dư sổ cái. Không được hiển thị cho khách hàng hoặc bộ phận đối soát rằng cả ba khoản đã thanh toán thành công.

### 8.4. Kết quả xác minh

Giả định ngân hàng liên hệ qua số điện thoại đã đăng ký trước khi thay đổi:

- Khách hàng xác nhận T-901 là khoản thanh toán hợp lệ cho giao dịch mua tài sản đã thỏa thuận.
- Khách hàng phủ nhận T-902 và T-903.
- Bộ phận kiểm soát xác định hai lệnh sau không có xác nhận hợp lệ và từ chối theo thẩm quyền.

Đối với T-901, ngân hàng tiếp tục thanh toán 85 triệu. Khoản giữ T-901 được giải phóng khi chuyển sang ghi sổ; không vừa giữ 85 triệu vừa trừ thêm 85 triệu khỏi số dư khả dụng.

Đối với T-902 và T-903, ngân hàng từ chối trước ghi sổ và giải phóng tổng 161 triệu đang giữ. Không phát sinh bút toán ghi Nợ khách hàng cho hai lệnh này.

### 8.5. Số dư sau xử lý

Sau khi T-901 được ghi sổ:

\[
LedgerAfter = 520 - 85 = 435\ triệu\ VND
\]

Sau khi T-902 và T-903 bị từ chối, chỉ còn khoản giữ cũ 20 triệu:

\[
AvailableAfter = 435 - 20 = 415\ triệu\ VND
\]

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dư sổ cái ban đầu | 520 triệu |
| T-901 đã ghi Nợ | 85 triệu |
| Số dư sổ cái cuối | 435 triệu |
| Khoản giữ cũ còn hiệu lực | 20 triệu |
| T-902 và T-903 bị từ chối | 161 triệu được giải phóng |
| Số dư khả dụng cuối | 415 triệu |

Số dư khả dụng tăng từ 254 triệu lên 415 triệu khi hai lệnh bị từ chối và khoản giữ được giải phóng; số dư sổ cái chỉ giảm 85 triệu do T-901 thực sự được ghi sổ.

## 9. Phân biệt retry với hai lệnh hợp lệ cùng tài khoản

### 9.1. Một lệnh bị gửi lại

Khách hàng tạo lệnh T-901 chuyển 85 triệu. Ngân hàng đã tiếp nhận và giữ tiền, nhưng ứng dụng bị timeout nên gửi lại cùng mã lệnh gốc T-901.

Kết quả đúng:

- Tra cứu mã lệnh gốc, mã giao dịch ngân hàng và trạng thái giữ.
- Trả lại trạng thái của T-901.
- Không tạo thêm khoản giữ 85 triệu.
- Không tạo thêm bút toán ghi Nợ.
- Không gửi thêm 85 triệu cho người thụ hưởng.
- Lưu lần truyền lại để tra soát nhưng không coi là lệnh mới.

### 9.2. Hai lệnh hợp lệ cùng tài khoản, cùng số tiền

Khách hàng chủ động tạo hai lệnh riêng:

- T-910: chuyển 40 triệu cho nhà cung cấp A, có mã lệnh và xác thực riêng.
- T-911: chuyển 40 triệu cho nhà cung cấp A, có mã lệnh và xác thực riêng.

Nếu cả hai lệnh đều được khách hàng xác nhận, có hai chỉ thị thanh toán riêng và hai dòng giao dịch hợp lệ, ngân hàng phải ghi nhận cả hai. Cùng tài khoản nguồn, cùng số tiền và cùng người thụ hưởng không đủ để kết luận giao dịch thứ hai là retry.

### 9.3. Dấu hiệu phân biệt

| Dấu hiệu | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã chỉ thị gốc | Cùng mã hoặc liên kết rõ với lệnh gốc | Hai mã chỉ thị riêng |
| Sự kiện xác thực | Một sự kiện xác thực cho lệnh gốc, thông điệp được gửi lại | Có căn cứ xác thực riêng cho từng lệnh |
| Dòng tiền | Một nghĩa vụ thanh toán | Hai nghĩa vụ thanh toán |
| Khoản giữ | Một khoản giữ | Hai khoản giữ riêng |
| Bút toán ghi Nợ | Một lần | Hai lần nếu cả hai được thực hiện |
| Số tiền | Gửi lại cùng lệnh thường giữ nguyên số tiền | Có thể cùng số tiền hoặc khác nhau |
| Xử lý | Trả trạng thái gốc, không xử lý tiền lần hai | Xử lý từng lệnh theo xác thực và kiểm soát riêng |

Không deduplicate chỉ theo tài khoản nguồn, số tiền, người thụ hưởng hoặc thời điểm gần nhau. Ngược lại, mã giao dịch khác nhau cũng chưa đủ để kết luận là hai lệnh độc lập nếu một mã chỉ là thông điệp retry/đối tác gửi lại. Cần liên kết mã chỉ thị gốc, sự kiện xác thực và dòng tiền.

### 9.4. Hai lệnh độc lập nhưng một lệnh bị giữ

Nếu T-910 được duyệt và T-911 bị giữ để xác minh, chỉ T-910 được ghi sổ. T-911 tiếp tục ở trạng thái chờ; số tiền giữ của T-911 làm giảm số dư khả dụng nhưng chưa tạo bút toán ghi Nợ. Nếu T-911 bị từ chối, giải phóng đúng khoản giữ của T-911, không đảo giao dịch T-910.

## 10. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Giao dịch lớn nhưng người thụ hưởng quen thuộc | Kiểm tra mục đích, hợp đồng và xác thực | Không tự từ chối chỉ vì số tiền cao; xử lý theo tổ hợp tín hiệu. |
| Người thụ hưởng mới nhưng số tiền nhỏ | Kiểm tra thiết bị, xác thực và lịch sử | Có thể yêu cầu xác thực bổ sung theo chính sách. |
| Khách hàng vừa đổi điện thoại hợp pháp | Xác minh thay đổi qua kênh đã đăng ký trước đó | Cập nhật hồ sơ sau xác minh; không coi thiết bị mới là bằng chứng duy nhất. |
| Khách hàng đi công tác | Xác minh thông tin hành trình hoặc xác nhận theo chính sách | Đánh giá lại tín hiệu địa lý; không mặc định vị trí lạ là gian lận. |
| Doanh nghiệp có kỳ thanh toán lớn | Đối chiếu hợp đồng, hóa đơn, bảng kê và người duyệt | Ghi nhận ngoại lệ hợp lệ có bằng chứng và thời hạn. |
| Tài khoản lâu không hoạt động, nay nhận lương | Kiểm tra nguồn tiền và chu kỳ trả lương | Đánh giá theo hồ sơ; không tự giữ chỉ vì tài khoản ngủ đông. |
| Nhiều giao dịch nhỏ gần ngưỡng | Xem xét tổng tiền, thời gian, người thụ hưởng và mục đích | Đánh giá dấu hiệu chia nhỏ; không cộng cơ học các giao dịch không liên quan. |
| Khách hàng xác nhận một phần chuỗi lệnh | Đối chiếu từng mã lệnh và số tiền | Chỉ giải phóng/ghi sổ lệnh đã xác minh; xử lý các lệnh còn lại riêng. |
| Khách hàng không liên lạc được | Kiểm tra kênh đã đăng ký và thời hạn xử lý | Giữ trạng thái theo chính sách; không coi im lặng là chấp thuận. |
| Tài khoản nguồn bị trừ nhưng lệnh đang chờ | Tra cứu trạng thái thanh toán và khoản giữ | Không tạo lệnh mới; xác định giao dịch đã giữ, đã ghi sổ hay thất bại. |
| Giao dịch đã ghi sổ nhưng khách hàng phủ nhận | Kiểm tra xác thực, thiết bị, người thụ hưởng và trạng thái tiền | Mở tra soát; yêu cầu thu hồi nếu phù hợp; không tự xóa bút toán. |
| Người thụ hưởng đã nhận tiền | Kiểm tra khả năng phong tỏa/thu hồi theo kênh và pháp luật | Gửi yêu cầu thu hồi; chỉ ghi nhận hoàn tiền khi thực nhận. |
| Lệnh bị từ chối sau khi đã giữ | Đối chiếu khoản giữ và mã lệnh | Giải phóng khoản giữ một lần; không tạo bút toán ghi Nợ cuối cùng. |
| Giao dịch retry sau timeout | Tra cứu mã chỉ thị gốc và trạng thái | Trả trạng thái gốc; không giữ hoặc ghi Nợ lần hai. |
| Hai lệnh cùng tài khoản và cùng số tiền | Kiểm tra hai chỉ thị và xác thực riêng | Ghi nhận cả hai nếu là hai lệnh hợp lệ độc lập. |
| Số dư khả dụng lệch số dư sổ cái | Đối chiếu các khoản giữ, phong tỏa và giao dịch chờ | Tìm đúng khoản giữ thiếu/trùng; không sửa số dư sổ cái để che sai lệch. |
| Cảnh báo bị lặp do nhiều tín hiệu phụ thuộc | Kiểm tra nguồn và mối liên hệ tín hiệu | Gộp theo vụ việc nhưng giữ chi tiết từng tín hiệu. |
| Hồ sơ khách hàng thiếu/cũ | Kiểm tra ngày cập nhật và nguồn xác minh | Đánh dấu độ tin cậy thấp; yêu cầu cập nhật, không tự kết luận rủi ro thấp. |
| Giao dịch hợp lệ theo mùa vụ | Kiểm tra lịch mùa vụ/hợp đồng đã xác minh | Ghi nhận ngoại lệ có thời hạn và người duyệt. |
| Phát hiện dấu hiệu gian lận trên nhiều tài khoản liên quan | Kiểm tra quan hệ giao dịch và phạm vi rủi ro | Chuyển cấp kiểm soát; hạn chế phạm vi theo căn cứ và thẩm quyền. |

## 11. Tải cao, độ trễ và tính đúng của kiểm soát

Khi lượng giao dịch tăng mạnh, ngân hàng phải phát hiện và xử lý tín hiệu đủ nhanh để khoản tiền chưa xác minh không được chuyển đi ngoài ý muốn. Đồng thời, không được để cảnh báo trùng làm giữ tiền hai lần hoặc khiến giao dịch hợp lệ bị treo vô thời hạn.

### 11.1. Chỉ số độ trễ và tồn đọng

- P95/P99 từ khi nhận lệnh đến khi hoàn tất kiểm tra trước ghi sổ.
- P95/P99 từ khi phát sinh tín hiệu đến khi cảnh báo xuất hiện cho chuyên viên.
- P95/P99 từ khi cảnh báo được nhận đến khi có quyết định giữ/cho phép/từ chối.
- Tuổi tồn đọng giao dịch đang giữ và cảnh báo chưa được nhận xử lý.
- Tỷ lệ cảnh báo được xác nhận là gian lận, cảnh báo sai và cảnh báo cần thêm thông tin.
- Tỷ lệ lệnh bị timeout, retry, giữ trùng hoặc ghi Nợ trùng.
- Thời gian giải phóng khoản giữ sau khi từ chối hoặc xác minh hợp lệ.

SLA phải phân biệt thời gian xử lý nội bộ với thời gian chờ khách hàng, ngân hàng nhận, đơn vị chấp nhận thẻ hoặc đối tác thanh toán.

### 11.2. Tính đúng khi nhiều lệnh đồng thời

- Từng lệnh có mã chỉ thị gốc và trạng thái riêng.
- Một lệnh retry không tạo thêm khoản giữ, bút toán hoặc lệnh thanh toán.
- Hai lệnh độc lập phải có hai chỉ thị và căn cứ xác thực riêng.
- Tổng khoản giữ không vượt số tiền được phép giữ và không làm số dư khả dụng sai.
- Khi giữ chuyển sang ghi sổ, giải phóng khoản giữ tương ứng đúng một lần.
- Khi từ chối, giải phóng khoản giữ đúng một lần.
- Khi giao dịch đã ghi sổ bị hoàn/đảo, liên kết với giao dịch gốc và số tiền thực tế.
- Quyết định kiểm soát không được áp dụng sang giao dịch khác chỉ vì cùng tài khoản hoặc cùng người thụ hưởng.

### 11.3. Giao dịch chưa rõ kết quả

Nếu kênh thanh toán timeout sau khi gửi lệnh, tra cứu mã chỉ thị gốc, mã giao dịch ngân hàng, khoản giữ và trạng thái thanh toán. Không gửi lại bằng mã lệnh mới trước khi xác định lệnh đầu thành công, đang chờ hay thất bại.

Nếu tài khoản đã bị giữ nhưng chưa rõ giao dịch có được ghi sổ, giữ trạng thái chờ và đối chiếu sổ phụ, clearing và ngân hàng nhận. Không giải phóng khoản giữ khi lệnh vẫn có thể được thực hiện; cũng không ghi Nợ lần hai nếu trạng thái gốc đã thành công.

Nếu giao dịch đã ghi sổ và khách hàng phủ nhận, thực hiện tra soát và yêu cầu thu hồi theo quy trình. Không hứa chắc tiền sẽ được thu hồi; không tạo bút toán hoàn trả trước khi tiền thực sự quay về hoặc có căn cứ kế toán phù hợp.

## 12. Đối soát cuối ngày

### 12.1. Đối soát giao dịch và cảnh báo

Đối chiếu:

1. Tổng số lệnh nhận trong ngày theo từng kênh.
2. Danh sách lệnh được thực hiện, giữ, từ chối, hết hạn hoặc chưa rõ kết quả.
3. Cảnh báo đã tạo, đã nhận xử lý, đang mở và đã đóng.
4. Mã chỉ thị gốc, mã giao dịch ngân hàng và các thông điệp retry.
5. Kết quả xác minh của khách hàng và quyết định phê duyệt.
6. Giao dịch đã ghi sổ nhưng phát sinh khiếu nại hoặc yêu cầu thu hồi.

### 12.2. Đối soát số dư

Đối chiếu số dư sổ cái, số dư khả dụng, khoản giữ cũ, khoản giữ do kiểm soát, phong tỏa khác, giao dịch ghi Nợ/Có và khoản giải phóng. Tổng khoản giữ phải truy nguyên được đến từng lệnh và không được đếm lặp do retry.

### 12.3. Đối soát bút toán

Với giao dịch được thực hiện, đối chiếu bút toán ghi Nợ tài khoản nguồn và ghi Có/clearing tài khoản nhận. Với lệnh bị từ chối trước ghi sổ, xác nhận không có bút toán ghi Nợ cuối cùng và khoản giữ đã được giải phóng. Với giao dịch đã hoàn/đảo, kiểm tra mã tham chiếu gốc, số tiền, ngày giá trị và bút toán đối ứng.

### 12.4. Sai lệch cần phát hiện

- Cảnh báo được đóng nhưng lệnh vẫn đang giữ tiền.
- Lệnh bị từ chối nhưng khoản giữ chưa được giải phóng.
- Lệnh đã ghi sổ nhưng khoản giữ vẫn còn, làm giảm số dư khả dụng hai lần.
- Retry tạo hai khoản giữ hoặc hai bút toán.
- Hai lệnh độc lập bị gộp làm mất một khoản ghi Nợ hợp lệ.
- Cảnh báo bị bỏ qua do hồ sơ khách hàng cũ hoặc mapping sai.
- Giao dịch đã hoàn tiền nhưng trạng thái tranh chấp chưa được cập nhật.
- Tài khoản bị hạn chế rộng hơn phạm vi được phê duyệt.
- Người không đủ thẩm quyền giải phóng giao dịch rủi ro cao.
- Cảnh báo chưa xử lý quá SLA hoặc không có người phụ trách.

Mỗi sai lệch phải có Customer ID, Account ID, mã lệnh, mã giao dịch, tín hiệu, số tiền, trạng thái giữ/ghi sổ, quyết định, người phê duyệt và người xử lý. Không chỉnh số dư bằng tay khi chưa truy nguyên giao dịch.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các ngưỡng trong tình huống là giả định. Khi áp dụng thực tế, tiêu chí phải gắn với phân khúc, sản phẩm, hạn mức, hồ sơ khách hàng và ma trận phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FC-01 | Giao dịch nằm trong khoảng giá trị và tần suất thường thấy, người thụ hưởng quen thuộc, xác thực hợp lệ | Không tạo cảnh báo nghiêm trọng chỉ vì một yếu tố đơn lẻ. |
| FC-02 | Giá trị giao dịch cao hơn nhiều so với đường cơ sở cá nhân | Tạo tín hiệu để đánh giá thêm; không tự kết luận gian lận. |
| FC-03 | Tổng tiền trong ngày tăng đột ngột dù từng lệnh nhỏ | Đánh giá tổng giá trị và mối liên hệ các lệnh. |
| FC-04 | Tài khoản không hoạt động 90 ngày rồi chuyển tiền lớn | Kết hợp với thiết bị, người thụ hưởng và xác thực để phân tầng. |
| FC-05 | Thiết bị mới và số điện thoại vừa đổi trước lệnh lớn | Yêu cầu xác minh qua kênh đã đăng ký trước sự kiện. |
| FC-06 | Người thụ hưởng mới nhận tiền lớn ngay sau khi được thêm | Đánh giá rủi ro và xác thực người thụ hưởng theo chính sách. |
| FC-07 | Vị trí giao dịch khác thường nhưng các tín hiệu khác bình thường | Không từ chối chỉ dựa vào vị trí; xem xét độ tin cậy dữ liệu. |
| FC-08 | Nhiều lần xác thực thất bại trước lệnh thành công | Tăng mức kiểm tra theo chính sách. |
| FC-09 | Doanh nghiệp có hợp đồng thanh toán lớn đã xác minh | Ghi nhận ngoại lệ có căn cứ; vẫn kiểm tra quyền duyệt và tài khoản nhận. |
| FC-10 | Một giao dịch bị cảnh báo nhưng khách hàng xác nhận qua kênh đã đăng ký | Ghi nhận bằng chứng và quyết định theo quyền; không tự giải phóng nếu còn tín hiệu độc lập khác. |
| FC-11 | Khách hàng phủ nhận lệnh chưa ghi sổ | Giữ/từ chối theo thẩm quyền; không tạo bút toán ghi Nợ cuối cùng. |
| FC-12 | Cảnh báo được tạo nhưng chưa có quyết định | Giao dịch giữ trạng thái chờ theo thời hạn; có người phụ trách. |
| FC-13 | Lệnh 85m, 82m, 79m bị giữ trên tài khoản có ledger520m, hold cũ20m | Ledger vẫn520m; available254m. |
| FC-14 | T-901 85m được xác minh và ghi sổ | Ledger giảm còn435m; khoản giữ T-901 được giải phóng đúng một lần. |
| FC-15 | T-902 và T-903 tổng161m bị từ chối trước ghi sổ | Không ghi Nợ; giải phóng hold161m; available cuối415m khi hold cũ20m còn. |
| FC-16 | Cùng mã lệnh T-901 được gửi lại sau timeout | Không tạo khoản giữ, bút toán hoặc thanh toán thứ hai. |
| FC-17 | T-910 và T-911 cùng tài khoản, cùng người thụ hưởng, mỗi lệnh40m, có chỉ thị/xác thực riêng | Xử lý như hai lệnh độc lập nếu cả hai hợp lệ. |
| FC-18 | Hai lệnh độc lập, một được duyệt một bị giữ | Chỉ ghi sổ lệnh được duyệt; giữ riêng lệnh còn lại. |
| FC-19 | Lệnh bị từ chối sau khi đã giữ tiền | Giải phóng khoản giữ một lần; ledger không đổi. |
| FC-20 | Lệnh được duyệt sau khi đã giữ tiền | Chuyển hold sang ghi sổ; không trừ khả dụng hai lần. |
| FC-21 | Giao dịch đã ghi sổ bị khách hàng phủ nhận | Mở tra soát/thu hồi; không xóa bút toán gốc. |
| FC-22 | Tiền đã chuyển sang ngân hàng khác, yêu cầu thu hồi được gửi | Chỉ ghi nhận thu hồi thành công khi có xác nhận tiền quay về. |
| FC-23 | Cảnh báo từ IP lạ và vị trí lạ có cùng nguồn VPN | Không coi hai tín hiệu phụ thuộc là hai bằng chứng độc lập. |
| FC-24 | Hồ sơ khách hàng thiếu hoặc đã cũ | Gắn độ tin cậy thấp và yêu cầu cập nhật; không mặc định rủi ro thấp. |
| FC-25 | Nhiều lệnh nhỏ liên tiếp gần ngưỡng | Đánh giá tổng tiền, người thụ hưởng, thời gian và mục đích. |
| FC-26 | Một giao dịch retry và một giao dịch độc lập cùng số tiền | Dựa trên mã chỉ thị gốc, xác thực và dòng tiền; không deduplicate theo số tiền. |
| FC-27 | Một khoản giữ bị tạo hai lần do retry | Phát hiện khoản giữ trùng; chỉ giữ một lần và khôi phục số dư khả dụng đúng. |
| FC-28 | Cảnh báo rủi ro cao chờ xử lý quá SLA | Có escalation, người nhận và thời hạn xử lý; không tự đóng cảnh báo. |
| FC-29 | Cuối ngày số dư khả dụng không khớp ledger trừ các hold | Xác định khoản giữ/ghi sổ/release thiếu hoặc trùng theo mã lệnh. |
| FC-30 | Cảnh báo đóng nhưng giao dịch vẫn pending hoặc hold | Không đóng vụ việc cho đến khi trạng thái giao dịch và tiền được đối chiếu. |

## 14. Checklist đánh giá giao dịch bất thường

- [ ] Hồ sơ khách hàng đã xác minh và có ngày cập nhật.
- [ ] Loại khách hàng, nghề nghiệp/ngành và mục đích tài khoản phù hợp.
- [ ] Giá trị đơn lẻ và tổng giá trị được so với đường cơ sở phù hợp.
- [ ] Tần suất và tốc độ giao dịch được đánh giá theo khoảng thời gian.
- [ ] Người thụ hưởng mới và thay đổi thông tin nhận tiền đã được kiểm tra.
- [ ] Kênh, thiết bị, xác thực và thay đổi SIM/số liên hệ được xem xét.
- [ ] Dấu hiệu địa lý được đánh giá theo độ tin cậy, không dùng đơn lẻ.
- [ ] Các tín hiệu phụ thuộc lẫn nhau không bị đếm trùng như bằng chứng độc lập.
- [ ] Đã kiểm tra giao dịch theo mùa vụ, hợp đồng hoặc mục đích hợp lệ.
- [ ] Đã xác định trạng thái initiated, pending, hold, posted, rejected hoặc reversed.
- [ ] Đã phân biệt số dư sổ cái và số dư khả dụng.
- [ ] Quyết định giữ/từ chối/phong tỏa đúng phạm vi và thẩm quyền.
- [ ] Khách hàng được xác minh qua kênh đã đăng ký trước sự kiện.
- [ ] Retry cùng mã lệnh không tạo thêm khoản giữ hoặc bút toán.
- [ ] Hai lệnh độc lập có chỉ thị và xác thực riêng được ghi nhận riêng.
- [ ] Giao dịch đã ghi sổ được xử lý qua tra soát/hoàn/thu hồi có liên kết.
- [ ] Cảnh báo có người phụ trách, thời hạn và kết quả xử lý.
- [ ] Số dư, khoản giữ, bút toán và sao kê được đối soát cuối ngày.

Dấu hiệu bất thường chỉ cho biết giao dịch cần được đánh giá trong bối cảnh hồ sơ khách hàng. Quyết định phải dựa trên tổ hợp tín hiệu đáng tin cậy, bằng chứng xác minh, trạng thái thanh toán và quyền phê duyệt. Giữ tiền, từ chối lệnh, phong tỏa tài khoản và đảo giao dịch là các hành động khác nhau, có tác động khác nhau đến số dư và phải được ghi nhận riêng. Retry cùng mã lệnh chỉ là gửi lại một chỉ thị; hai lệnh độc lập từ cùng tài khoản phải được xử lý riêng nếu có căn cứ xác thực và hai nghĩa vụ thanh toán thực tế.
