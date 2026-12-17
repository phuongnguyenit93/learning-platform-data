# Hạn mức giao dịch theo kênh và nhóm khách hàng

Hạn mức giao dịch quy định số tiền tối đa mà khách hàng, tài khoản hoặc người được ủy quyền có thể thực hiện trong một phạm vi và khoảng thời gian nhất định. Một giao dịch có thể đồng thời chịu hạn mức mỗi lần, hạn mức ngày của kênh, hạn mức tổng hợp của khách hàng, hạn mức tài khoản, hạn mức người dùng, hạn mức người thụ hưởng và giới hạn của sản phẩm hoặc tuyến thanh toán. Vì vậy, việc kiểm tra hạn mức phải xác định đúng phạm vi cộng dồn và đúng chủ thể chịu hạn mức trước khi cho phép ghi Nợ.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Kênh giao dịch**. Nội dung tập trung vào cách ngân hàng thiết kế và vận hành hạn mức theo kênh và nhóm khách hàng: khách hàng cá nhân, khách hàng ưu tiên, hộ kinh doanh, doanh nghiệp nhỏ và vừa, doanh nghiệp lớn, đơn vị trả lương và khách hàng tổ chức. Bài làm rõ sự khác nhau giữa hạn mức khách hàng, tài khoản, người dùng và kênh; hạn mức mỗi giao dịch và hạn mức cộng dồn; cơ chế giữ chỗ, giải phóng, ghi nhận và khôi phục hạn mức; quyền phê duyệt; và xử lý ngoại lệ.

Hạn mức không phải số tiền được cộng thêm vào số dư. Một lệnh chuyển tiền phải đồng thời đáp ứng hạn mức và số dư khả dụng/hạn mức thấu chi được phép. Một lệnh bị gửi lại do timeout phải dùng lại kết quả và phần hạn mức đã giữ của lệnh gốc; hai lệnh hợp lệ độc lập cùng ghi Nợ một tài khoản phải tiêu thụ hạn mức riêng và được kiểm tra cộng dồn. Khi tải cao, ngân hàng phải giữ chỗ hạn mức nguyên tử, phản hồi trạng thái trong SLA, bảo đảm số dư không âm ngoài thỏa thuận và đối soát được giao dịch chưa rõ kết quả.

## 1. Hạn mức giao dịch và mục tiêu kiểm soát

Hạn mức là giới hạn nghiệp vụ được gắn với một chủ thể, một loại giao dịch, một kênh hoặc một khoảng thời gian. Ngân hàng sử dụng hạn mức để:

- Giới hạn mức tiền có thể rút, chuyển, thanh toán hoặc chi trả trong một lần.
- Giới hạn tổng giá trị giao dịch trong ngày, tuần, tháng hoặc kỳ quy định.
- Phân biệt khả năng giao dịch theo nhóm khách hàng và mức độ xác thực.
- Bảo vệ khách hàng trước giao dịch trái phép, nhầm lẫn hoặc bị chiếm quyền.
- Kiểm soát quyền sử dụng tài khoản của người đại diện, người được ủy quyền và nhân viên doanh nghiệp.
- Tuân thủ giới hạn sản phẩm, tuyến thanh toán, quy định pháp lý và chính sách rủi ro.
- Tạo cơ sở phê duyệt ngoại lệ và truy vết trách nhiệm.

Hạn mức có thể giới hạn giá trị, số lượng giao dịch hoặc cả hai. Ví dụ, khách hàng được chuyển tối đa 100 triệu VND/ngày nhưng không quá 20 lệnh/ngày; dù tổng giá trị còn dưới 100 triệu, lệnh thứ 21 vẫn có thể bị từ chối do vượt số lượng.

### Hạn mức khác số dư và hạn mức tín dụng

| Đại lượng | Ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| Số dư sổ cái | Số tiền đã ghi nhận trên sổ tài khoản | Có bao nhiêu tiền được hạch toán? |
| Số dư khả dụng | Số tiền có thể sử dụng sau giữ chỗ/phong tỏa và các giới hạn liên quan | Khách hàng có đủ tiền cho lệnh này không? |
| Hạn mức giao dịch | Mức tối đa được phép thực hiện trong phạm vi xác định | Khách hàng còn quyền giao dịch bao nhiêu? |
| Hạn mức thấu chi | Khoản tín dụng cho phép tài khoản chi vượt số dư theo hợp đồng | Tài khoản được phép âm đến mức nào? |
| Hạn mức tín dụng | Mức cấp tín dụng theo quyết định/hợp đồng | Khách hàng còn khả năng rút vốn hoặc sử dụng tín dụng bao nhiêu? |

Ví dụ tài khoản có số dư sổ cái 80 triệu, giữ chỗ 10 triệu, số dư khả dụng 70 triệu; hạn mức chuyển khoản ngày còn 50 triệu. Lệnh chuyển 60 triệu không được chấp nhận dù tài khoản có 70 triệu khả dụng, vì vượt hạn mức giao dịch còn lại. Lệnh 45 triệu có thể được chấp nhận nếu đáp ứng các điều kiện khác.

## 2. Các chiều xác định hạn mức

Một chính sách hạn mức cần xác định ít nhất chủ thể, loại giao dịch, kênh, thời gian, đồng tiền và cách cộng dồn.

| Chiều | Ví dụ | Câu hỏi nghiệp vụ |
|---|---|---|
| Chủ thể khách hàng | Cá nhân, hộ kinh doanh, SME, doanh nghiệp lớn | Hạn mức gắn với CIF, pháp nhân hay nhóm liên quan? |
| Tài khoản | Tài khoản thanh toán VND, tài khoản ngoại tệ, tài khoản chuyên thu | Hạn mức dùng chung hay riêng từng tài khoản? |
| Người dùng | Chủ tài khoản, kế toán viên, giám đốc, người được ủy quyền | Người dùng có hạn mức riêng không? |
| Kênh | Mobile Banking, Internet Banking, quầy, ATM, POS, API/Host-to-Host, Contact Center | Mỗi kênh có giới hạn riêng nào? |
| Loại giao dịch | Chuyển nội bộ, liên ngân hàng, thanh toán hóa đơn, rút tiền mặt, chuyển quốc tế | Giao dịch nào tiêu thụ cùng một hạn mức? |
| Người thụ hưởng | Đã lưu, mới tạo, tài khoản tin cậy, bên thứ ba | Có hạn mức riêng theo người nhận không? |
| Khoảng thời gian | Mỗi lần, ngày, tuần, tháng, kỳ lương | Thời điểm reset và múi giờ nào? |
| Đồng tiền | VND, USD, EUR và ngoại tệ khác | Quy đổi theo tỷ giá nào để kiểm tra hạn mức? |
| Tuyến thanh toán | Nội bộ, NAPAS, chuyển nhanh, chuyển thường, SWIFT | Có giới hạn theo tuyến/giờ cut-off không? |
| Mức xác thực | Mật khẩu, OTP, sinh trắc học, chữ ký số, thiết bị tin cậy | Hạn mức nào áp dụng sau mức xác thực này? |

Không nên dùng một trường “limit” duy nhất để biểu diễn tất cả các chiều. Cần phân biệt các hạn mức độc lập và quy tắc kết hợp chúng.

## 3. Hạn mức theo kênh giao dịch

Mỗi kênh có mức độ xác thực, quy trình kiểm soát, chi phí và rủi ro khác nhau. Ngân hàng có thể đặt hạn mức khác nhau nhưng phải công bố rõ cách cộng dồn giữa các kênh.

| Kênh | Giao dịch điển hình | Hạn mức thường cần quản lý |
|---|---|---|
| Mobile Banking | Chuyển khoản, thanh toán hóa đơn, nạp tiền, QR | Mỗi lần, ngày, người nhận mới, thiết bị/mức xác thực |
| Internet Banking | Chuyển khoản, thanh toán, quản lý tài khoản | Mỗi lần, ngày, nhóm người nhận, chữ ký/OTP |
| Quầy | Rút tiền, chuyển tiền, nộp/rút tiền mặt, tất toán | Mỗi lần, ngày, hồ sơ nhận diện và thẩm quyền ký |
| ATM | Rút tiền, chuyển khoản, truy vấn | Mỗi lần, ngày, số lần, hạn mức tiền mặt của máy/thẻ |
| POS/QR | Thanh toán hàng hóa/dịch vụ | Mỗi giao dịch, ngày, loại thẻ, merchant và kiểm soát gian lận |
| Contact Center | Yêu cầu dịch vụ hoặc giao dịch được phép | Phạm vi thao tác, xác minh khách hàng và hạn mức đặc biệt |
| API/Host-to-Host | Lệnh chi trả hàng loạt, payroll, thanh toán nhà cung cấp | Mỗi file/lệnh, ngày, người lập/người duyệt, tài khoản và tổng lô |
| Kênh quốc tế | Chuyển tiền ra nước ngoài, thanh toán ngoại thương | Mỗi lệnh, ngày, đồng tiền, mục đích và tuyến ngân hàng đại lý |

### Ví dụ hạn mức khác nhau theo kênh

Giả sử một khách hàng cá nhân có chính sách minh họa:

| Kênh | Hạn mức mỗi giao dịch | Hạn mức riêng trong ngày |
|---|---:|---:|
| Mobile Banking | 50.000.000 VND | 80.000.000 VND |
| Internet Banking | 100.000.000 VND | 120.000.000 VND |
| Quầy | 300.000.000 VND | 500.000.000 VND |
| ATM | 10.000.000 VND | 20.000.000 VND |

Các con số trên chỉ minh họa cách cấu hình, không phải biểu phí hay giới hạn chung của thị trường. Nếu chính sách còn có hạn mức tổng hợp đa kênh 150 triệu/ngày, một lệnh phải qua cả hạn mức riêng kênh lẫn hạn mức tổng hợp đó.

## 4. Hạn mức theo nhóm khách hàng

Nhóm khách hàng là cơ sở để áp dụng chính sách phù hợp với nhu cầu giao dịch, hồ sơ, sản phẩm và mức độ kiểm soát. Việc phân nhóm phải dựa trên tiêu chí được ngân hàng phê duyệt và dữ liệu hồ sơ hợp lệ.

| Nhóm khách hàng | Nhu cầu giao dịch thường gặp | Yếu tố có thể ảnh hưởng hạn mức |
|---|---|---|
| Cá nhân phổ thông | Chuyển khoản, thanh toán, rút tiền | Mức xác thực, lịch sử sử dụng, loại tài khoản |
| Khách hàng ưu tiên | Giao dịch giá trị lớn, chuyển nhiều người nhận | Gói dịch vụ, mức xác thực và phê duyệt |
| Hộ kinh doanh | Thu/chi hàng ngày, thanh toán nhà cung cấp | Doanh số, tài khoản kinh doanh, người được ủy quyền |
| SME | Payroll, thanh toán nhà cung cấp, thuế/phí | Vai trò người dùng, số lượng chữ ký, hạn mức theo tài khoản |
| Doanh nghiệp lớn | Lô thanh toán lớn, nhiều công ty con, nhiều cấp duyệt | Hợp đồng ngân hàng, ma trận quyền, hạn mức lô và ngày |
| Đơn vị trả lương | Chi lương hàng loạt theo kỳ | Hạn mức file, tổng lô, ngày chi và tài khoản nguồn |
| Tổ chức/đơn vị công | Thu chi theo dự toán và thẩm quyền | Quyết định, chữ ký, ngân sách và quy định áp dụng |
| Merchant/đơn vị chấp nhận thanh toán | Nhận thanh toán thẻ/QR và hoàn tiền | Hạn mức giao dịch, doanh số, hoàn tiền và rủi ro chargeback |

Nhóm khách hàng không tự động quyết định mọi hạn mức. Hạn mức hiệu lực còn phụ thuộc sản phẩm, loại tài khoản, kênh, người dùng, mức xác thực, tuyến thanh toán và các giới hạn khác. Khách hàng được nâng nhóm dịch vụ không có nghĩa mọi tài khoản hoặc người dùng đều được nâng hạn mức.

### Hồ sơ làm căn cứ phân nhóm

- Loại chủ thể: cá nhân, hộ kinh doanh, doanh nghiệp, tổ chức.
- Hồ sơ định danh/KYC và tình trạng xác minh.
- Tình trạng pháp lý và người đại diện hợp lệ.
- Sản phẩm/gói dịch vụ đang sử dụng.
- Tài khoản và đồng tiền được phép giao dịch.
- Hợp đồng dịch vụ và thỏa thuận hạn mức.
- Mức xác thực và phương thức ký lệnh.
- Kết quả thẩm định/rủi ro nếu chính sách yêu cầu.

Nếu hồ sơ hết hạn, người đại diện thay đổi hoặc tài khoản bị hạn chế, ngân hàng phải áp dụng chính sách tương ứng; không tiếp tục dùng nhóm khách hàng cũ khi điều kiện không còn đáp ứng.

## 5. Các loại hạn mức cần phân biệt

### Hạn mức mỗi giao dịch

Giới hạn số tiền tối đa của một lệnh. Ví dụ Mobile Banking cho phép tối đa 50 triệu/lệnh. Lệnh 51 triệu bị từ chối dù hạn mức ngày còn nhiều.

### Hạn mức cộng dồn trong ngày

Tổng giá trị các giao dịch thuộc cùng phạm vi trong ngày. Ví dụ khách hàng có hạn mức 100 triệu/ngày; đã chuyển 70 triệu thì còn 30 triệu.

### Hạn mức số lượng giao dịch

Giới hạn số lệnh trong một khoảng thời gian. Ví dụ tối đa 30 lệnh chuyển/ngày, không phụ thuộc tổng tiền.

### Hạn mức theo người thụ hưởng

Có thể đặt hạn mức riêng cho người nhận mới, người nhận đã lưu, tài khoản tin cậy hoặc người thụ hưởng có rủi ro cao. Cần xác định hạn mức áp dụng theo từng người nhận hay nhóm người nhận.

### Hạn mức theo loại giao dịch/tuyến thanh toán

Chuyển nội bộ, chuyển nhanh liên ngân hàng, chuyển thường, chuyển quốc tế, thanh toán hóa đơn và rút tiền mặt có thể dùng các hạn mức khác nhau. Một số loại giao dịch có thể đồng thời tiêu thụ hạn mức kênh và hạn mức tổng hợp.

### Hạn mức theo chu kỳ

Ngày, tuần, tháng, kỳ lương hoặc chu kỳ hợp đồng. Mốc bắt đầu/kết thúc phải được quy định, kể cả cách xử lý ngày nghỉ và múi giờ.

### Hạn mức tín dụng/thấu chi liên quan

Nếu tài khoản có thấu chi, số dư khả dụng có thể bao gồm phần thấu chi được phép. Tuy nhiên, hạn mức chuyển tiền vẫn là một lớp kiểm soát riêng. Việc còn hạn mức chuyển không có nghĩa khách hàng được vượt hạn mức thấu chi.

## 6. Phạm vi cộng dồn: khách hàng, tài khoản, người dùng và kênh

Một chính sách phải nêu rõ hạn mức được cộng dồn ở cấp nào. Đây là nguyên nhân phổ biến khiến khách hàng vượt hạn mức tổng dù từng kênh riêng lẻ vẫn còn hạn mức.

| Phạm vi | Cách cộng dồn | Ví dụ |
|---|---|---|
| CIF/khách hàng | Tổng các tài khoản thuộc cùng khách hàng | Hai tài khoản cá nhân cùng dùng một hạn mức ngày |
| Pháp nhân | Tổng các tài khoản của cùng doanh nghiệp | Tài khoản chi lương và tài khoản thanh toán nhà cung cấp |
| Tài khoản | Chỉ giao dịch ghi Nợ từ một tài khoản | Tất cả kênh dùng chung hạn mức tài khoản |
| Người dùng | Tổng giao dịch do một người tạo/duyệt | Một kế toán lập lệnh trên nhiều tài khoản |
| Kênh | Tổng giao dịch qua Mobile/Internet/quầy riêng | Mobile có một hạn mức ngày riêng |
| Loại giao dịch | Tổng giao dịch chuyển nhanh hoặc quốc tế | Chuyển nhanh có hạn mức riêng |
| Người thụ hưởng | Tổng tiền đến một người nhận | Giới hạn rủi ro với tài khoản mới |
| Nhóm liên quan | Tổng theo nhóm pháp nhân nếu chính sách quy định | Công ty mẹ và công ty con có hạn mức dùng chung |

### Ví dụ cộng dồn đa kênh

Khách hàng có:

- Hạn mức Mobile Banking: 80 triệu/ngày.
- Hạn mức Internet Banking: 100 triệu/ngày.
- Hạn mức tổng hợp CIF: 120 triệu/ngày.

Trong ngày, khách hàng đã chuyển 70 triệu qua Mobile. Sau đó yêu cầu chuyển thêm 60 triệu qua Internet:

- Mobile sau giao dịch đầu còn 10 triệu hạn mức riêng.
- Internet còn 100 triệu hạn mức riêng trước lệnh thứ hai.
- Hạn mức tổng hợp CIF chỉ còn 50 triệu.
- Lệnh 60 triệu phải bị từ chối hoặc khách hàng phải giảm số tiền xuống tối đa 50 triệu nếu các điều kiện khác đáp ứng.

Không kiểm tra riêng hạn mức Internet rồi chấp nhận 60 triệu, vì như vậy tổng CIF sẽ thành 130 triệu, vượt mức 120 triệu.

### Quy tắc kết hợp hạn mức

Với các hạn mức là trần độc lập cùng áp dụng cho một giao dịch, số tiền được phép không vượt mức nhỏ nhất còn khả dụng trong các phạm vi đó. Tuy nhiên, không phải mọi hạn mức đều cộng chung một cách máy móc. Cần phân biệt:

- **Hạn mức song song:** mỗi trần kiểm soát độc lập; phải đồng thời đáp ứng tất cả.
- **Hạn mức dùng chung:** nhiều kênh/loại giao dịch tiêu thụ cùng một ngân sách hạn mức.
- **Hạn mức riêng:** chỉ tiêu thụ bởi một kênh hoặc loại giao dịch.
- **Hạn mức thay thế:** một chính sách cao hơn thay thế mức mặc định khi điều kiện được đáp ứng.

Quy tắc phải chỉ rõ hạn mức nào được dùng chung, hạn mức nào riêng và trường hợp nào được thay thế.

## 7. Xác định hạn mức hiệu lực cho một giao dịch

Trước khi cho phép giao dịch, ngân hàng cần xác định tất cả chính sách áp dụng:

1. Xác định khách hàng/CIF và nhóm khách hàng hiện hành.
2. Xác định tài khoản nguồn, trạng thái, đồng tiền và số dư khả dụng.
3. Xác định người dùng, vai trò, quyền ký và phạm vi được ủy quyền.
4. Xác định kênh và loại giao dịch.
5. Xác định người thụ hưởng và trạng thái tin cậy/mới.
6. Lấy hạn mức mỗi giao dịch, số lượng và tổng giá trị theo từng phạm vi.
7. Xác định hạn mức đã sử dụng, đang giữ chỗ và còn khả dụng trong chu kỳ.
8. Áp dụng trần sản phẩm, tuyến thanh toán và giới hạn bắt buộc.
9. Kiểm tra mức xác thực và phê duyệt bổ sung.
10. Chỉ cho phép nếu tất cả điều kiện đạt và hạn mức được giữ chỗ thành công.

### Ví dụ

Một khách hàng cá nhân có:

- Hạn mức mỗi giao dịch Mobile: 50 triệu.
- Hạn mức Mobile trong ngày còn 35 triệu.
- Hạn mức tổng hợp CIF trong ngày còn 45 triệu.
- Hạn mức người thụ hưởng mới còn 20 triệu.
- Số dư khả dụng tài khoản: 60 triệu.

Khách hàng muốn chuyển 25 triệu cho người nhận mới:

- Không vượt hạn mức mỗi giao dịch 50 triệu.
- Không vượt hạn mức Mobile còn 35 triệu.
- Không vượt hạn mức CIF còn 45 triệu.
- Nhưng vượt hạn mức người nhận mới còn 20 triệu.
- Vì vậy lệnh 25 triệu bị từ chối hoặc yêu cầu giảm xuống tối đa 20 triệu theo chính sách.

Việc khách hàng có 60 triệu khả dụng không làm thay đổi kết quả kiểm tra hạn mức.

## 8. Hạn mức theo mức xác thực và thiết bị

Hạn mức có thể khác nhau theo mức xác thực, nhưng việc nâng hạn mức phải dựa trên phương thức xác thực thực sự được áp dụng cho giao dịch đó.

Ví dụ chính sách minh họa:

| Mức xác thực | Mô tả | Hạn mức giao dịch/ngày giả định |
|---|---|---:|
| Cơ bản | Đăng nhập và mật khẩu | Chỉ truy vấn hoặc giao dịch giá trị thấp |
| OTP | OTP theo kênh được ngân hàng chấp thuận | 20 triệu/lệnh, 50 triệu/ngày |
| Sinh trắc học | Xác thực sinh trắc học đạt yêu cầu | 100 triệu/lệnh, 200 triệu/ngày |
| Thiết bị tin cậy và xác thực tăng cường | Thiết bị đã đăng ký, xác minh bổ sung | Theo gói được phê duyệt |
| Chữ ký số doanh nghiệp | Chữ ký hợp lệ theo chứng thư và ma trận ký | Theo hạn mức pháp nhân, tài khoản và người ký |

Các mức trên chỉ minh họa. Hạn mức thực tế phải theo chính sách ngân hàng và quy định hiện hành. Nếu giao dịch bắt buộc xác thực tăng cường mà khách hàng chỉ hoàn tất OTP cơ bản, hệ thống không được áp hạn mức cao hơn.

### Thiết bị mới hoặc thay đổi yếu tố xác thực

Ngân hàng có thể áp dụng hạn mức thấp hơn trong thời gian kiểm soát sau khi:

- Đăng ký thiết bị mới.
- Đổi số điện thoại hoặc phương thức nhận OTP.
- Đặt lại mật khẩu.
- Khôi phục quyền truy cập.
- Thay đổi thông tin người đại diện/người dùng.
- Có dấu hiệu chiếm quyền hoặc rủi ro gian lận.

Thời gian áp dụng hạn mức giảm và điều kiện gỡ bỏ phải được quy định; không tự nâng hạn mức chỉ vì khách hàng đăng nhập thành công.

## 9. Hạn mức cho khách hàng doanh nghiệp và quyền người dùng

Doanh nghiệp thường có nhiều người dùng và nhiều cấp phê duyệt. Hạn mức phải gắn với pháp nhân, tài khoản, người dùng, loại giao dịch và ma trận ký.

### Các vai trò thường gặp

| Vai trò | Quyền điển hình | Kiểm soát hạn mức |
|---|---|---|
| Người lập lệnh (Maker) | Tạo lệnh hoặc file thanh toán | Giới hạn giá trị được lập/lô được tạo |
| Người kiểm soát | Kiểm tra dữ liệu và chứng từ | Không tự động có quyền phê duyệt cuối |
| Người duyệt (Checker/Approver) | Phê duyệt theo ma trận ký | Giới hạn theo cấp ký và tài khoản |
| Người quản trị doanh nghiệp | Quản lý người dùng/quyền trong phạm vi được phép | Không mặc nhiên có quyền chuyển tiền |
| Người ký cuối | Ký lệnh theo ủy quyền pháp lý | Phải còn hiệu lực và đủ thẩm quyền |

### Ví dụ ma trận phê duyệt

Doanh nghiệp có quy tắc:

- Maker được lập lệnh tối đa 500 triệu/lệnh.
- Lệnh đến 100 triệu cần một người duyệt.
- Lệnh trên 100 triệu đến 1 tỷ cần hai người duyệt độc lập.
- Lệnh trên 1 tỷ cần cấp ký cao hơn theo hồ sơ ủy quyền.
- Hạn mức chi trong ngày của tài khoản là 3 tỷ.

Lệnh 800 triệu được Maker lập hợp lệ nhưng chỉ có một Checker phê duyệt thì chưa đủ điều kiện thực hiện. Lệnh 1,2 tỷ không được phê duyệt chỉ bởi hai Checker cấp thấp nếu ma trận yêu cầu người ký cấp cao hơn.

### Hạn mức của Maker và Approver không cộng thành hạn mức doanh nghiệp

Hạn mức người lập giới hạn giá trị được tạo; quyền phê duyệt giới hạn giá trị được ký. Hạn mức doanh nghiệp/tài khoản giới hạn tổng tiền được chi. Các kiểm soát này tồn tại đồng thời, không cộng hạn mức Maker với hạn mức Approver.

### Người dùng bị thay đổi hoặc thu hồi quyền

Khi nhân viên nghỉ việc, đổi chức vụ hoặc ủy quyền hết hiệu lực:

- Thu hồi quyền theo ngày/giờ hiệu lực.
- Kiểm tra các lệnh đang chờ duyệt do người đó lập hoặc ký.
- Không dùng chữ ký/ủy quyền hết hiệu lực để hoàn tất lệnh mới.
- Ghi nhận người thay thế theo hồ sơ pháp lý và phê duyệt.
- Giữ nhật ký thay đổi quyền và lệnh bị ảnh hưởng.

## 10. Hạn mức theo tài khoản và quan hệ giữa nhiều tài khoản

Một khách hàng có thể có nhiều tài khoản: tài khoản thanh toán, tài khoản chuyên thu, tài khoản ngoại tệ, tài khoản ký quỹ hoặc tài khoản trả lương. Cần xác định hạn mức được gắn với CIF hay từng tài khoản.

### Ví dụ

Doanh nghiệp có:

- Tài khoản A: hạn mức chi 1 tỷ/ngày.
- Tài khoản B: hạn mức chi 500 triệu/ngày.
- Hạn mức tổng hợp pháp nhân: 1,2 tỷ/ngày.

Đã chi 800 triệu từ A và 300 triệu từ B. Tổng pháp nhân đã chi 1,1 tỷ, còn 100 triệu. Dù tài khoản A còn 200 triệu và B còn 200 triệu theo hạn mức riêng, lệnh tiếp theo ở bất kỳ tài khoản nào cũng chỉ được tối đa 100 triệu nếu hạn mức pháp nhân dùng chung.

Nếu chính sách quy định hạn mức riêng theo tài khoản và không có trần pháp nhân chung, hai tài khoản có thể có ngân sách độc lập. Phải cấu hình đúng chính sách đã ký.

### Tài khoản đồng sở hữu hoặc tài khoản ủy quyền

Với tài khoản đồng sở hữu, tài khoản hộ kinh doanh hoặc tài khoản có người được ủy quyền:

- Xác định chủ thể chịu hạn mức.
- Xác định quyền của từng người ký.
- Xác định hạn mức chung của tài khoản và hạn mức riêng của người dùng.
- Xác định có cần đồng thuận của nhiều chủ tài khoản không.
- Không cộng hạn mức của từng người dùng để vượt trần tài khoản.

## 11. Hạn mức theo người thụ hưởng và danh sách tin cậy

Ngân hàng có thể áp dụng giới hạn thấp hơn cho người thụ hưởng mới, thay đổi thông tin nhận tiền hoặc chưa xác minh. Người nhận đã lưu có thể được áp dụng hạn mức cao hơn nếu đáp ứng điều kiện.

### Các trạng thái người thụ hưởng

| Trạng thái | Ví dụ | Kiểm soát |
|---|---|---|
| Mới tạo | Khách hàng vừa nhập tài khoản nhận | Hạn mức thấp, xác thực tăng cường hoặc thời gian chờ |
| Đang xác minh | Chưa hoàn tất kiểm tra | Chưa cho giao dịch hoặc giới hạn theo chính sách |
| Đã xác minh | Thông tin đã được xác nhận | Áp dụng hạn mức nhóm phù hợp |
| Tin cậy | Được khách hàng xác nhận và qua điều kiện ngân hàng | Có thể áp dụng mức cao hơn |
| Thay đổi thông tin | Sửa tài khoản/tên người nhận | Đánh giá lại như người nhận mới nếu chính sách quy định |
| Bị cảnh báo/hạn chế | Có dấu hiệu gian lận hoặc tra soát | Giảm hạn mức hoặc chặn theo quyết định |

### Ví dụ

Khách hàng có hạn mức chuyển 50 triệu/lệnh nhưng người thụ hưởng mới chỉ có hạn mức 10 triệu/lệnh trong 24 giờ đầu. Lệnh 20 triệu bị từ chối hoặc yêu cầu giảm xuống 10 triệu. Sau khi hoàn tất xác minh và thời gian chờ theo chính sách, hạn mức người nhận có thể được cập nhật.

Không tự động coi người nhận mới là tin cậy chỉ vì khách hàng đã chuyển một khoản nhỏ trước đó.

## 12. Hạn mức rút tiền mặt, thẻ và thanh toán

Hạn mức chuyển khoản và hạn mức tiền mặt/thanh toán cần được phân biệt vì nguồn kiểm soát và cách cộng dồn khác nhau.

### Rút tiền ATM

Có thể đồng thời chịu:

- Hạn mức mỗi lần của thẻ.
- Hạn mức rút tiền trong ngày của thẻ.
- Hạn mức tài khoản liên kết.
- Giới hạn tiền mặt của ATM.
- Số lần giao dịch và kiểm soát rủi ro.

Nếu ATM chỉ có thể chi 5 triệu nhưng hạn mức thẻ còn 20 triệu, khách hàng không thể rút 10 triệu từ máy đó trong một lần.

### Thanh toán POS/QR

Hạn mức có thể được xác định theo thẻ, tài khoản, merchant, loại giao dịch, giao dịch không tiếp xúc và phương thức xác thực. Giao dịch hoàn tiền (refund) không mặc nhiên khôi phục hạn mức đã dùng cho đến khi giao dịch refund được xác nhận và chính sách quy định cách khôi phục.

### Hạn mức rút tiền tại quầy

Có thể phụ thuộc số tiền, loại tiền mặt sẵn có, quy trình xác minh, thông báo trước và quyền ký. Việc quầy có đủ tiền không đồng nghĩa khách hàng có quyền rút vượt hạn mức hoặc vượt quyền đại diện.

## 13. Hạn mức giao dịch ngoại tệ và quy đổi

Giao dịch ngoại tệ có thể tiêu thụ hạn mức theo đồng tiền giao dịch hoặc theo đồng tiền cơ sở của ngân hàng. Phải quy định:

- Đồng tiền dùng để đo hạn mức.
- Tỷ giá tham chiếu và thời điểm lấy tỷ giá.
- Quy tắc làm tròn.
- Xử lý tỷ giá thay đổi giữa lúc kiểm tra và lúc ghi nhận.
- Phí chuyển tiền có tính vào hạn mức hay không.
- Quy tắc khi giao dịch bị sửa số tiền hoặc trả lại.

### Ví dụ

Khách hàng có hạn mức chuyển quốc tế 100.000 USD/ngày. Đã chuyển 60.000 USD. Lệnh mới là 35.000 USD, phí 50 USD:

- Nếu hạn mức tính trên số tiền gốc, tổng sử dụng là 95.000 USD, còn 5.000 USD.
- Nếu chính sách tính cả phí vào hạn mức, tổng sử dụng là 95.050 USD, còn 4.950 USD.

Quy tắc tính phí phải được nêu trong sản phẩm; không tự suy ra từ số tiền bị ghi Nợ tài khoản.

Nếu hạn mức chung được đo bằng VND, ví dụ lệnh 10.000 USD phải quy đổi theo tỷ giá được chỉ định cho kiểm tra hạn mức. Cần giữ tỷ giá kiểm tra và tỷ giá hạch toán nếu khác nhau để giải thích chênh lệch.

## 14. Cửa sổ thời gian và thời điểm reset hạn mức

Hạn mức ngày cần quy định thời điểm bắt đầu/kết thúc và múi giờ. Khách hàng có thể giao dịch sát thời điểm reset; ngân hàng phải tránh tính một giao dịch vào hai ngày hoặc bỏ sót giao dịch.

Các lựa chọn chính sách:

- Ngày lịch theo múi giờ của ngân hàng.
- Ngày kinh doanh theo lịch vận hành.
- Chu kỳ 24 giờ tính từ thời điểm giao dịch đầu tiên.
- Chu kỳ theo ngày lương hoặc ngày chốt hợp đồng.

### Ví dụ reset ngày

Khách hàng chuyển 90 triệu lúc 23:58 ngày 10/06 và một lệnh khác lúc 00:02 ngày 11/06. Nếu hạn mức reset theo ngày lịch tại múi giờ đã quy định, hai lệnh thuộc hai ngày khác nhau. Nếu dùng cửa sổ trượt 24 giờ, cả hai có thể cùng tiêu thụ một cửa sổ.

Phải xác định giao dịch được tính vào ngày nào: thời điểm giữ chỗ, thời điểm ghi Nợ, ngày giá trị hay thời điểm thanh toán. Với chuyển tiền, quy tắc thường phải dựa trên sự kiện được chính sách xác định rõ, không trộn lẫn ngày tạo lệnh với ngày hiệu lực tài chính.

### Giao dịch qua cut-off/ngày nghỉ

Nếu lệnh được tạo trước cut-off nhưng được xử lý sau cut-off, hạn mức ngày có thể tiêu thụ theo ngày chấp nhận lệnh hoặc ngày ghi Nợ tùy chính sách. Cần quy định rõ cho từng kênh và tuyến. Không chuyển hạn mức sang ngày khác chỉ vì batch settlement chạy muộn nếu lệnh đã được giữ chỗ từ ngày trước.

## 15. Kiểm tra hạn mức và giữ chỗ trước khi ghi Nợ

Đối với giao dịch có thể ghi Nợ hoặc phát sinh nghĩa vụ thanh toán, kiểm tra hạn mức phải gắn với việc giữ chỗ để tránh hai lệnh đồng thời cùng sử dụng một phần hạn mức.

### Trình tự nghiệp vụ

1. Nhận lệnh và xác thực khách hàng/người dùng.
2. Xác định nhóm khách hàng, tài khoản, kênh, loại giao dịch và người thụ hưởng.
3. Tải các hạn mức áp dụng và phiên bản chính sách có hiệu lực.
4. Tính số tiền quy đổi để kiểm tra hạn mức nếu khác đồng tiền.
5. Tính phần hạn mức đã dùng và đang giữ chỗ trong từng phạm vi.
6. Kiểm tra hạn mức mỗi giao dịch, tổng giá trị, số lượng và số dư khả dụng.
7. Giữ chỗ đồng thời trên tất cả các hạn mức dùng chung.
8. Nếu tất cả giữ chỗ thành công, chuyển lệnh sang bước thực hiện/ghi Nợ.
9. Khi ghi Nợ hoặc thanh toán thành công, chuyển giữ chỗ thành sử dụng chính thức.
10. Nếu lệnh bị từ chối/hủy trước hiệu lực, giải phóng phần giữ chỗ tương ứng.

Không giữ chỗ hạn mức riêng kênh nhưng quên hạn mức tổng hợp CIF. Không cho lệnh qua bước kiểm tra nếu giữ chỗ ở một phạm vi đã thất bại.

### Công thức hạn mức còn khả dụng

\[
\text{Hạn mức còn khả dụng}
=\text{Hạn mức hiệu lực}
-\text{Đã sử dụng}
-\text{Đang giữ chỗ}
\]

Giá trị này được tính riêng cho từng phạm vi và loại hạn mức. Một lệnh chỉ được phép khi số tiền yêu cầu không vượt hạn mức còn khả dụng của tất cả các phạm vi áp dụng.

### Ví dụ

Hạn mức CIF trong ngày 120 triệu. Đã ghi nhận 70 triệu, đang giữ chỗ 20 triệu cho một lệnh chưa có kết quả:

\[
120-70-20=30\text{ triệu VND}
\]

Khách hàng chỉ còn 30 triệu hạn mức CIF khả dụng. Không được bỏ qua 20 triệu giữ chỗ chỉ vì chưa có phản hồi cuối từ tuyến thanh toán.

## 16. Khi nào sử dụng, giải phóng hoặc khôi phục hạn mức?

Hạn mức có vòng đời riêng, không phải lúc nào cũng được tiêu thụ tại thời điểm khách hàng bấm nút.

| Sự kiện | Tác động hạn mức |
|---|---|
| Khởi tạo lệnh chưa qua kiểm tra | Chưa tiêu thụ hoặc giữ chỗ |
| Kiểm tra đạt và giữ chỗ thành công | Giảm hạn mức còn khả dụng |
| Ghi Nợ thành công | Chuyển giữ chỗ thành đã sử dụng |
| Thanh toán thành công sau clearing | Ghi nhận sử dụng theo quy tắc sản phẩm; không giữ chỗ trùng |
| Từ chối trước khi ghi Nợ | Giải phóng giữ chỗ |
| Hủy hợp lệ trước khi có hiệu ứng tài chính | Giải phóng phần giữ chỗ chưa sử dụng |
| Timeout chưa rõ kết quả | Giữ trạng thái chờ, tra cứu trước khi giải phóng |
| Return/refund sau khi giao dịch đã hoàn tất | Khôi phục hạn mức theo chính sách và sự kiện tài chính được xác nhận |
| Đảo giao dịch do hạch toán sai | Điều chỉnh hạn mức theo phạm vi giao dịch gốc, có tham chiếu |

### Timeout không đồng nghĩa thất bại

Nếu hệ thống không nhận được phản hồi sau khi gửi lệnh, có thể lệnh đã ghi Nợ hoặc đã đến ngân hàng nhận. Không giải phóng hạn mức ngay và cũng không tạo lệnh mới. Tra cứu mã lệnh, journal, trạng thái tài khoản và settlement trước khi quyết định.

### Return sau khi đã ghi Nợ

Nếu giao dịch đã ghi Nợ và sau đó bị trả lại, ngân hàng xác định:

- Tiền đã được hoàn về tài khoản nguồn chưa.
- Ngày giá trị hoàn trả.
- Giao dịch gốc có bị đảo hoàn toàn hay một phần.
- Hạn mức được khôi phục vào ngày nào và ở phạm vi nào.
- Có khoản phí không được hoàn lại không.

Không khôi phục hạn mức chỉ vì có thông báo return nếu tiền và giao dịch gốc chưa có trạng thái cuối cùng theo quy tắc.

## 17. Phân biệt retry một lệnh với hai lệnh hợp lệ cùng ghi Nợ

Đây là quy tắc quan trọng nhất khi hạn mức được tiêu thụ theo ngày và theo tài khoản.

### Một lệnh bị gửi lại do timeout

Khách hàng gửi PAY-001 chuyển 25.000.000 VND. Lệnh đã được chấp nhận, giữ chỗ và ghi Nợ tài khoản nguồn, nhưng ứng dụng không nhận được phản hồi nên gửi lại cùng lệnh:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Request ID | REQ-01 | REQ-02 |
| Tài khoản nguồn | ACC-01 | ACC-01 |
| Người thụ hưởng | BEN-01 | BEN-01 |
| Số tiền | 25.000.000 VND | 25.000.000 VND |
| Mã tham chiếu thanh toán | BANK-REF-001 | BANK-REF-001 |
| Sử dụng hạn mức | 25 triệu một lần | 0 bổ sung |
| Ghi Nợ tài khoản | 25 triệu một lần | 0 bổ sung |

Retry phải trả trạng thái của PAY-001, bao gồm phần hạn mức đã giữ/đã sử dụng. Không tiêu thụ thêm hạn mức ngày, không ghi Nợ lần hai và không tạo khoản thanh toán thứ hai.

### Hai lệnh hợp lệ độc lập

Khách hàng chủ động tạo hai lệnh riêng:

- PAY-101: chuyển 25 triệu cho nhà cung cấp A.
- PAY-102: chuyển 15 triệu cho nhà cung cấp B.

Hai lệnh có mã nghiệp vụ và chỉ thị riêng. Nếu cả hai được xác thực và tài khoản đủ số dư:

| Chỉ tiêu | Sau PAY-101 | Sau PAY-102 |
|---|---:|---:|
| Tiền ghi Nợ lũy kế | 25.000.000 | 40.000.000 |
| Hạn mức ngày đã sử dụng | 25.000.000 | 40.000.000 |
| Hạn mức còn lại (trần 100 triệu) | 75.000.000 | 60.000.000 |

Hai lệnh độc lập phải tiêu thụ hạn mức hai lần và ghi Nợ hai lần. Không được gộp thành retry chỉ vì cùng tài khoản nguồn hoặc cùng ngày.

### Hai lệnh độc lập nhưng tổng vượt hạn mức

Hạn mức ngày còn 30 triệu. Hai lệnh độc lập 20 triệu và 15 triệu được gửi gần như đồng thời:

- Nếu lệnh 20 triệu giữ chỗ trước, hạn mức còn 10 triệu; lệnh 15 triệu không được chấp nhận.
- Nếu lệnh 15 triệu giữ chỗ trước, hạn mức còn 15 triệu; lệnh 20 triệu không được chấp nhận.
- Không được chấp nhận cả hai dựa trên cùng số dư hạn mức ban đầu 30 triệu.
- Nếu lệnh đầu bị từ chối và giải phóng giữ chỗ, lệnh còn lại có thể được xét lại.

Kết quả phụ thuộc thứ tự xử lý/ưu tiên đã công bố; tổng sử dụng không được vượt hạn mức.

### Dấu hiệu nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Mã tham chiếu của hệ thống thanh toán.
- Tài khoản nguồn, người thụ hưởng và số tiền.
- Chỉ thị khách hàng hoặc chứng từ doanh nghiệp.
- Thời điểm tạo, giữ chỗ, ghi Nợ và settlement.
- Kênh, loại giao dịch và phạm vi hạn mức.
- Trạng thái giao dịch gốc và lịch sử retry.

Request ID khác nhau không chứng minh đó là hai lệnh độc lập. Hai giao dịch có cùng số tiền cũng không chứng minh là retry. Phải đối chiếu danh tính chỉ thị và tham chiếu tài chính.

## 18. Thay đổi hạn mức, ngoại lệ và phê duyệt

Thay đổi hạn mức có thể làm tăng rủi ro và ảnh hưởng khả năng chi tiền. Phải xác định ai có quyền yêu cầu, thẩm định, phê duyệt, thực hiện và ngày hiệu lực.

### Các loại thay đổi

- Tăng/giảm hạn mức mặc định của nhóm khách hàng.
- Tăng/giảm hạn mức riêng cho một khách hàng.
- Tăng/giảm hạn mức một tài khoản hoặc một người dùng.
- Thay đổi hạn mức một kênh hoặc loại giao dịch.
- Cấp ngoại lệ trong thời hạn ngắn.
- Khóa hoặc giảm hạn mức do rủi ro.
- Khôi phục hạn mức sau khi xác minh sự cố/return.

### Hồ sơ thay đổi hạn mức

- Yêu cầu của khách hàng/người đại diện hợp lệ.
- Lý do và mục đích sử dụng.
- Nhóm khách hàng, sản phẩm và tài khoản liên quan.
- Hạn mức hiện tại và hạn mức đề xuất.
- Thời hạn áp dụng và ngày hết hiệu lực.
- Phương thức xác thực và quyền người dùng.
- Đánh giá rủi ro/chứng từ bổ sung nếu yêu cầu.
- Cấp phê duyệt và người thực hiện.
- Lịch sử trước/sau và thông báo cho khách hàng.

### Ngoại lệ một lần

Nếu khách hàng cần chuyển 200 triệu trong một ngày trong khi hạn mức thông thường là 100 triệu, ngân hàng có thể xem xét ngoại lệ theo thẩm quyền. Quyết định cần ghi:

- Giao dịch/khoản thanh toán cụ thể.
- Tài khoản nguồn và người thụ hưởng.
- Số tiền tối đa.
- Kênh được phép.
- Thời hạn và số lần sử dụng.
- Người/cấp phê duyệt.
- Điều kiện xác thực và chứng từ.

Không nâng hạn mức vĩnh viễn nếu nhu cầu chỉ là một giao dịch. Sau khi hết hiệu lực, hệ thống phải tự trở về chính sách trước đó.

### Phê duyệt và hiệu lực

Yêu cầu tăng hạn mức không có hiệu lực chỉ vì đã nhập trên màn hình. Cần phân biệt trạng thái:

1. Khởi tạo yêu cầu.
2. Chờ hồ sơ/xác minh.
3. Đang thẩm định.
4. Đã phê duyệt.
5. Đã cập nhật cấu hình.
6. Có hiệu lực từ thời điểm xác định.
7. Hết hiệu lực/thu hồi.

Nếu đã duyệt nhưng chưa đồng bộ cấu hình đến kênh, không được trả thông báo rằng hạn mức mới đã sử dụng được. Phải xác nhận thời điểm hiệu lực trên các hệ thống liên quan.

## 19. Tác động đến số dư, phí và bút toán

Kiểm tra hạn mức không tạo bút toán tiền. Bút toán chỉ phát sinh khi giao dịch tài chính được ghi nhận. Phần giữ chỗ có thể làm giảm số dư khả dụng nhưng không nhất thiết làm giảm số dư sổ cái.

### Ví dụ chuyển tiền

Khách hàng có số dư sổ cái 100 triệu, không có khoản phong tỏa khác. Lệnh chuyển 30 triệu được chấp nhận:

| Thời điểm | Số dư sổ cái | Giữ chỗ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước lệnh | 100.000.000 | 0 | 100.000.000 |
| Sau giữ chỗ | 100.000.000 | 30.000.000 | 70.000.000 |
| Sau ghi Nợ thành công | 70.000.000 | 0 | 70.000.000 |

Giữ chỗ không phải bút toán ghi Nợ. Khi ghi Nợ thành công, bút toán minh họa:

| Journal | Tài khoản | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-TRF-001 | Tiền gửi thanh toán khách hàng | 30.000.000 |  |
| JRN-TRF-001 | Tiền thanh toán/clearing |  | 30.000.000 |
| **Tổng** |  | **30.000.000** | **30.000.000** |

Tài khoản kế toán cụ thể phụ thuộc kênh và thời điểm settlement. Ví dụ này chỉ minh họa tổng Nợ/Có.

### Phí giao dịch

Nếu phí 10.000 VND được thu riêng, cần xác định:

- Phí có tiêu thụ hạn mức giao dịch hay không.
- Phí có được cộng vào số tiền kiểm tra số dư khả dụng không.
- Phí được thu cùng bút toán hay journal riêng.
- Phí có được hoàn khi giao dịch return không.

Không mặc định phí luôn được tính vào hạn mức hoặc luôn nằm ngoài hạn mức.

### Return và hoàn hạn mức

Nếu lệnh 30 triệu đã ghi Nợ rồi được trả lại, ngân hàng cần:

- Ghi nhận tiền hoàn về tài khoản theo ngày giá trị.
- Đảo/ghi nhận lại các tài khoản đối ứng theo quy tắc.
- Cập nhật số dư sổ cái và khả dụng.
- Khôi phục hạn mức theo phạm vi và ngày hiệu lực đã quy định.
- Xử lý phí nếu chính sách cho phép hoàn.

Không khôi phục hạn mức hai lần nếu thông điệp return được gửi lại.

## 20. Kiểm soát hạn mức khi tải cao và giao dịch đồng thời

Khi nhiều giao dịch cùng sử dụng một hạn mức khách hàng hoặc một tài khoản, kiểm tra riêng lẻ có thể dẫn đến vượt hạn mức nếu các lệnh cùng đọc một số dư hạn mức cũ.

### Ví dụ hai lệnh cùng lúc

Hạn mức CIF còn 50 triệu. Hai lệnh độc lập 30 triệu và 25 triệu được gửi gần như đồng thời. Nếu cả hai cùng đọc giá trị còn 50 triệu mà không giữ chỗ nguyên tử, hệ thống có thể chấp nhận tổng 55 triệu.

Kết quả đúng phải là:

- Một lệnh giữ chỗ 30 triệu trước, hạn mức còn 20 triệu; lệnh 25 triệu bị từ chối/chờ.
- Hoặc lệnh 25 triệu giữ chỗ trước, hạn mức còn 25 triệu; lệnh 30 triệu bị từ chối/chờ.
- Tổng số tiền được chấp nhận không vượt 50 triệu.

### Yêu cầu nghiệp vụ khi tải cao

- Giữ chỗ hạn mức đồng thời ở mọi phạm vi dùng chung.
- Không để hai giao dịch dùng cùng một phần hạn mức.
- Chuyển giữ chỗ thành đã sử dụng đúng một lần khi ghi Nợ/hoàn tất theo quy tắc.
- Giải phóng giữ chỗ đúng một lần khi lệnh bị từ chối/hủy hợp lệ.
- Timeout chưa rõ kết quả phải giữ trạng thái chờ và tra cứu trước retry.
- Hai lệnh độc lập phải được kiểm tra cộng dồn; retry không tiêu thụ thêm.
- Số dư khả dụng và hạn mức phải cập nhật nhất quán với các giao dịch cùng tài khoản.
- Có cơ chế phát hiện chênh lệch giữa sổ hạn mức, journal và trạng thái thanh toán.

### Độ trễ và SLA

Nên đo riêng:

- Thời gian tải chính sách hạn mức.
- Thời gian kiểm tra nhiều phạm vi hạn mức.
- Thời gian giữ chỗ và phản hồi cho kênh.
- Thời gian ghi Nợ và cập nhật số dư khả dụng.
- Thời gian giải phóng giữ chỗ sau từ chối/hủy.
- Thời gian tra cứu trạng thái giao dịch timeout.
- Thời gian đồng bộ hạn mức thay đổi đến các kênh.
- Thời gian đối soát cuối ngày.

Ví dụ ngưỡng nội bộ minh họa: với giao dịch nội bộ đã đủ dữ liệu, kiểm tra và giữ chỗ hạn mức có thể đặt P95 không quá 500 ms, P99 không quá 1 giây; phản hồi kết quả bước tiếp theo cho kênh có thể đặt P95 không quá 2 giây, P99 không quá 5 giây ở tải mục tiêu. Đây là ví dụ xây dựng SLA, không phải chuẩn chung; cần đo riêng độ trễ của tuyến thanh toán bên ngoài.

## 21. Đối soát hạn mức và giao dịch cuối ngày

Đối soát cần chứng minh tổng hạn mức đã sử dụng, đang giữ, được giải phóng và được khôi phục khớp với các lệnh tài chính.

### Dữ liệu cần đối chiếu

1. CIF/khách hàng và nhóm khách hàng tại thời điểm giao dịch.
2. Tài khoản nguồn và trạng thái tài khoản.
3. Người dùng, vai trò và quyền ký.
4. Kênh, loại giao dịch, người thụ hưởng và tuyến thanh toán.
5. Phiên bản chính sách hạn mức có hiệu lực.
6. Hạn mức mỗi giao dịch, ngày, số lượng và các phạm vi cộng dồn.
7. Hạn mức đầu kỳ, đã sử dụng, đang giữ chỗ, giải phóng và còn lại.
8. Mã lệnh nghiệp vụ, request ID, khóa chống gửi trùng.
9. Mã tham chiếu thanh toán, trạng thái ghi Nợ và settlement.
10. Journal ghi Nợ, phí và các bút toán đảo/return.
11. Giao dịch bị từ chối, hủy, timeout hoặc đang tra soát.
12. Thay đổi hạn mức, phê duyệt và ngày hiệu lực.
13. Giao dịch retry và hai lệnh độc lập cùng tài khoản.
14. Số dư sổ cái, số dư khả dụng và khoản giữ chỗ.

### Câu hỏi đối soát

- Giao dịch có được áp đúng nhóm khách hàng và phiên bản chính sách không?
- Hạn mức mỗi giao dịch và hạn mức tổng hợp có được kiểm tra đồng thời không?
- Các kênh có cộng dồn đúng vào CIF/tài khoản/pháp nhân theo quy tắc không?
- Lệnh bị retry có làm tiêu thụ hạn mức hoặc ghi Nợ thêm không?
- Hai lệnh độc lập có được tính hai lần và kiểm tra tổng cộng dồn không?
- Giữ chỗ của lệnh timeout có được giữ cho đến khi xác minh kết quả không?
- Giao dịch từ chối/hủy có giải phóng giữ chỗ đúng một lần không?
- Return/refund có khôi phục hạn mức đúng ngày và đúng phạm vi không?
- Thay đổi hạn mức đã được phê duyệt và đồng bộ đến kênh chưa?
- Tổng tiền ghi Nợ có khớp số dư và các lệnh được chấp nhận không?
- Có giao dịch vượt hạn mức hoặc số dư khả dụng không?
- Các khoản chênh lệch đã có mã ngoại lệ, chủ xử lý và thời hạn chưa?

### Cầu nối hạn mức

Với một phạm vi hạn mức trong một chu kỳ:

\[
\begin{aligned}
\text{Đã sử dụng cuối kỳ}={}&
\text{Đã sử dụng đầu kỳ}\\
&+\text{Giao dịch hoàn tất}\\
&-\text{Giao dịch được khôi phục hạn mức}
\end{aligned}
\]

\[
\text{Còn khả dụng}
=\text{Hạn mức hiệu lực}
-\text{Đã sử dụng}
-\text{Đang giữ chỗ}
\]

Các công thức được tính riêng cho từng bucket hạn mức. Không cộng giao dịch của hai bucket riêng nếu chính sách không quy định chúng dùng chung; cũng không bỏ qua một bucket tổng hợp chỉ vì bucket kênh còn hạn mức.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| CH-LIMIT-01 | Xác định nhóm khách hàng | Nhóm dựa trên hồ sơ hợp lệ và phiên bản chính sách có hiệu lực |
| CH-LIMIT-02 | Một giao dịch chịu nhiều hạn mức | Kiểm tra đồng thời tất cả trần áp dụng |
| CH-LIMIT-03 | Hạn mức mỗi giao dịch | Từ chối lệnh vượt mức dù hạn mức ngày còn |
| CH-LIMIT-04 | Hạn mức ngày theo kênh | Cộng dồn đúng giao dịch thuộc kênh |
| CH-LIMIT-05 | Hạn mức tổng hợp CIF/pháp nhân | Cộng dồn đúng giữa các tài khoản/kênh theo chính sách |
| CH-LIMIT-06 | Hạn mức tài khoản | Không vượt trần của tài khoản nguồn |
| CH-LIMIT-07 | Hạn mức người dùng | Người dùng chỉ lập/ký trong phạm vi được cấp |
| CH-LIMIT-08 | Doanh nghiệp có Maker/Checker | Áp dụng đủ số lượng và cấp người duyệt theo ma trận ký |
| CH-LIMIT-09 | Quyền đại diện hết hiệu lực | Không cho người dùng tiếp tục ký lệnh mới bằng quyền đã hết hạn |
| CH-LIMIT-10 | Người thụ hưởng mới | Áp dụng hạn mức/điều kiện xác minh dành cho người nhận mới |
| CH-LIMIT-11 | Người thụ hưởng tin cậy | Chỉ áp mức cao hơn khi đủ điều kiện và có trạng thái hợp lệ |
| CH-LIMIT-12 | Mức xác thực không đủ | Không áp hạn mức cao hơn mức xác thực đã hoàn tất |
| CH-LIMIT-13 | Thiết bị mới/đổi yếu tố xác thực | Áp dụng hạn mức giảm/thời gian chờ theo chính sách |
| CH-LIMIT-14 | Nhiều tài khoản cùng CIF | Cộng dồn đúng ở CIF hoặc giữ riêng theo chính sách |
| CH-LIMIT-15 | Tài khoản doanh nghiệp | Kết hợp hạn mức pháp nhân, tài khoản và người dùng |
| CH-LIMIT-16 | Hạn mức theo loại giao dịch/tuyến | Áp đúng bucket nội bộ, liên ngân hàng, quốc tế, ATM/POS hoặc loại khác |
| CH-LIMIT-17 | Hạn mức ngoại tệ | Quy đổi theo tỷ giá, thời điểm và quy tắc làm tròn đã quy định |
| CH-LIMIT-18 | Phí giao dịch | Tính vào/ngoài hạn mức và số dư theo chính sách sản phẩm |
| CH-LIMIT-19 | Reset hạn mức ngày | Reset đúng mốc giờ, múi giờ và chu kỳ |
| CH-LIMIT-20 | Giao dịch qua cut-off/ngày nghỉ | Tiêu thụ hạn mức theo sự kiện ngày đã được quy định |
| CH-LIMIT-21 | Giữ chỗ hạn mức | Giảm hạn mức khả dụng ngay khi giữ chỗ thành công |
| CH-LIMIT-22 | Ghi Nợ thành công | Chuyển giữ chỗ sang đã sử dụng đúng một lần |
| CH-LIMIT-23 | Từ chối/hủy trước hiệu lực | Giải phóng giữ chỗ đúng một lần |
| CH-LIMIT-24 | Timeout chưa rõ kết quả | Giữ trạng thái chờ; tra cứu journal/settlement trước khi giải phóng hoặc retry |
| CH-LIMIT-25 | Một lệnh bị gửi lại | Không ghi Nợ và không tiêu thụ hạn mức lần hai |
| CH-LIMIT-26 | Hai lệnh hợp lệ độc lập | Mỗi lệnh tiêu thụ hạn mức riêng và ghi Nợ riêng |
| CH-LIMIT-27 | Hai lệnh đồng thời cùng tài khoản | Tổng ghi Nợ và hạn mức sử dụng không vượt khả dụng |
| CH-LIMIT-28 | Return/refund đã xác nhận | Khôi phục hạn mức đúng phạm vi và ngày hiệu lực theo chính sách |
| CH-LIMIT-29 | Thay đổi hạn mức | Có hồ sơ, phê duyệt, ngày hiệu lực, lịch sử trước/sau và đồng bộ kênh |
| CH-LIMIT-30 | Đối soát cuối ngày | Hạn mức, giữ chỗ, journal, settlement và số dư khớp hoặc có ngoại lệ |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — cộng dồn đa kênh**

- Hạn mức Mobile 80 triệu/ngày, Internet 100 triệu/ngày, CIF tổng hợp 120 triệu/ngày.
- Khách hàng đã chuyển 70 triệu qua Mobile, sau đó muốn chuyển 60 triệu qua Internet.
- Kết quả đạt: lệnh thứ hai bị từ chối hoặc giảm xuống tối đa 50 triệu do hạn mức CIF còn 50 triệu.

**Tình huống 2 — người thụ hưởng mới**

- Hạn mức mỗi giao dịch chung là 50 triệu; người nhận mới có hạn mức 10 triệu trong 24 giờ đầu.
- Khách hàng chuyển 20 triệu.
- Kết quả đạt: không vượt hạn mức người nhận mới; yêu cầu giảm hoặc từ chối theo chính sách.

**Tình huống 3 — doanh nghiệp thiếu người duyệt**

- Lệnh 800 triệu cần hai Checker độc lập; mới có một người duyệt.
- Kết quả đạt: lệnh vẫn ở trạng thái chờ duyệt, chưa ghi Nợ và chưa tiêu thụ hạn mức sử dụng chính thức ngoài phần giữ chỗ theo chính sách.

**Tình huống 4 — retry cùng lệnh**

- PAY-001 trị giá 25 triệu đã ghi Nợ và giữ/tiêu thụ hạn mức; ứng dụng timeout rồi gửi lại PAY-001.
- Kết quả đạt: trả trạng thái gốc, không ghi Nợ và không tiêu thụ hạn mức thêm.

**Tình huống 5 — hai lệnh độc lập vượt hạn mức**

- Hạn mức còn 30 triệu; PAY-101 là 20 triệu và PAY-102 là 15 triệu, có chỉ thị riêng.
- Kết quả đạt: chỉ chấp nhận tối đa một lệnh theo thứ tự giữ chỗ; không sử dụng 35 triệu từ hạn mức 30 triệu.

**Tình huống 6 — hai lệnh độc lập và số dư khả dụng**

- Số dư khả dụng 40 triệu; hai lệnh riêng 25 triệu và 15 triệu; hạn mức còn tối thiểu 40 triệu.
- Kết quả đạt: cả hai lệnh được ghi Nợ tổng 40 triệu và mỗi lệnh tiêu thụ hạn mức đúng một lần.

**Tình huống 7 — timeout chưa rõ kết quả**

- PAY-201 đã bị ghi Nợ nhưng kênh không nhận được trạng thái; khách hàng thử gửi lại.
- Kết quả đạt: giữ hạn mức ở trạng thái chờ, tra cứu mã tham chiếu/journal/settlement; không giải phóng hoặc ghi Nợ lần hai trước khi xác minh.

## 23. Checklist rà soát hạn mức giao dịch

Trước khi bật hoặc điều chỉnh một chính sách hạn mức, xác nhận:

1. Nhóm khách hàng và hồ sơ làm căn cứ là gì?
2. Hạn mức gắn với CIF, pháp nhân, tài khoản hay người dùng?
3. Kênh và loại giao dịch nào chịu hạn mức?
4. Có hạn mức mỗi lần, ngày, số lượng, tuần/tháng hoặc theo kỳ không?
5. Những kênh/loại giao dịch nào dùng chung một bucket?
6. Có trần tổng hợp CIF/pháp nhân không?
7. Hạn mức tài khoản và người dùng có được kiểm tra đồng thời không?
8. Ma trận Maker/Checker và quyền đại diện có còn hiệu lực không?
9. Người thụ hưởng mới/tin cậy được xác định thế nào?
10. Mức xác thực nào cho phép sử dụng hạn mức cao hơn?
11. Thiết bị mới hoặc đổi yếu tố xác thực có hạn mức giảm không?
12. Hạn mức ngoại tệ quy đổi theo tỷ giá và thời điểm nào?
13. Phí có được tính vào hạn mức và số dư khả dụng không?
14. Hạn mức reset theo ngày lịch, ngày kinh doanh hay cửa sổ trượt?
15. Giao dịch qua cut-off/ngày nghỉ được tính vào chu kỳ nào?
16. Hạn mức được giữ chỗ ở thời điểm nào?
17. Khi ghi Nợ thành công, giữ chỗ chuyển sang sử dụng ra sao?
18. Khi từ chối/hủy, giữ chỗ được giải phóng thế nào?
19. Khi timeout, hệ thống tra cứu trạng thái nào trước khi retry?
20. Một lệnh bị gửi lại có bị tiêu thụ hạn mức lần hai không?
21. Hai lệnh độc lập cùng tài khoản có được cộng dồn và kiểm tra số dư không?
22. Return/refund khôi phục hạn mức theo ngày và phạm vi nào?
23. Ai có quyền thay đổi, phê duyệt và cấp ngoại lệ?
24. Hạn mức mới có ngày hiệu lực và được đồng bộ đến tất cả kênh không?
25. Hạn mức, số dư, journal, settlement và ngoại lệ đã đối soát cuối ngày chưa?

Hạn mức giao dịch được vận hành đúng khi ngân hàng xác định rõ **chủ thể chịu hạn mức, phạm vi cộng dồn, kênh và loại giao dịch, chu kỳ tính, mức xác thực, quyền phê duyệt và vòng đời giữ chỗ**. Một retry chỉ sử dụng hạn mức của lệnh gốc; hai lệnh độc lập cùng ghi Nợ phải tiêu thụ hạn mức riêng và được kiểm tra cộng dồn trên cùng tài khoản, khách hàng và các bucket dùng chung.
