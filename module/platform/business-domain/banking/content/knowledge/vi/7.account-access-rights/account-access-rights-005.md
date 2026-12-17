# Quyền xem thông tin, lập lệnh và phê duyệt trên tài khoản

Quyền trên tài khoản quyết định ai được xem dữ liệu, ai được tạo yêu cầu giao dịch và ai có thể chấp thuận để ngân hàng thực hiện giao dịch. Ba quyền này có mục đích và tác động khác nhau. Người xem số dư không mặc nhiên được chuyển tiền; người lập lệnh không mặc nhiên được phê duyệt; người có quyền phê duyệt cũng chỉ được duyệt trong phạm vi tài khoản, loại giao dịch, hạn mức và thời gian được cấp.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Quyền trên tài khoản**. Nội dung tập trung vào cách xác định và kiểm soát quyền xem thông tin, lập lệnh và phê duyệt trên tài khoản cá nhân và tổ chức; cách quyền kết hợp với hạn mức, trạng thái tài khoản và trạng thái giao dịch; cách xử lý thay đổi, thu hồi quyền và các trường hợp ngoại lệ. Trọng tâm là chứng minh quyền được áp dụng đúng tại thời điểm giao dịch, đồng thời bảo đảm số dư và bút toán chỉ thay đổi khi lệnh đủ điều kiện.

## 1. Phân biệt các nhóm quyền

Không nên dùng một cờ “được truy cập tài khoản” để đại diện cho tất cả hành động. Mỗi quyền phải gắn với chủ thể, tài khoản/phạm vi tài khoản, loại hành động và điều kiện thực hiện.

| Nhóm quyền | Hành động được phép | Điều không tự động được phép |
|---|---|---|
| Xem thông tin | Xem số dư, sao kê, thông tin tài khoản, trạng thái lệnh và chứng từ trong phạm vi được cấp | Tạo lệnh, thay đổi thông tin, phê duyệt hoặc thực hiện giao dịch |
| Lập lệnh | Tạo yêu cầu chuyển tiền, thanh toán, rút tiền hoặc giao dịch khác theo sản phẩm | Tự chấp thuận lệnh nếu không có quyền phê duyệt tương ứng |
| Phê duyệt | Chấp thuận hoặc từ chối lệnh đã được lập, trong ngưỡng và vai trò được cấp | Sửa nội dung lệnh đã được lập hoặc tự tạo lệnh thay cho người lập |
| Thực hiện/giải ngân | Cho phép một hành động nghiệp vụ cụ thể được ghi nhận hoặc chuyển sang bước thực hiện theo quy trình | Vượt qua các kiểm tra số dư, hạn mức, trạng thái tài khoản hoặc kiểm soát bắt buộc |
| Quản trị người dùng/quyền | Đề nghị, cấp, sửa hoặc thu hồi quyền theo thẩm quyền | Tự cấp quyền cao hơn thẩm quyền hoặc tự phê duyệt thay đổi của chính mình nếu cần kiểm soát độc lập |
| Quản lý tài khoản | Thay đổi thông tin, đăng ký dịch vụ, khóa/mở hoặc đóng tài khoản theo phạm vi | Tự động được quyền chuyển tiền hoặc phê duyệt giao dịch |

Đối với một tài khoản, người dùng có thể chỉ được xem số dư mà không được xem toàn bộ thông tin định danh hoặc chứng từ nhạy cảm. Quyền xem cũng có thể được chia nhỏ: xem số dư hiện tại, xem sao kê, tải chứng từ, xem người thụ hưởng hoặc xem thông tin hạn mức. Cần xác định rõ dữ liệu nào được hiển thị, dữ liệu nào được che bớt và người dùng có được tải/xuất dữ liệu hay không.

### Phân biệt chủ tài khoản, người dùng và người thụ hưởng

- **Chủ tài khoản** là cá nhân hoặc tổ chức đứng tên quan hệ tài khoản với ngân hàng.
- **Người dùng tài khoản** là cá nhân được chủ tài khoản hoặc ngân hàng cấp quyền truy cập theo căn cứ hợp lệ.
- **Người lập lệnh** là người tạo yêu cầu giao dịch.
- **Người phê duyệt** là người có quyền chấp thuận yêu cầu theo ma trận thẩm quyền.
- **Người thụ hưởng** là bên nhận tiền hoặc quyền lợi từ giao dịch; vai trò này không tạo quyền truy cập tài khoản nguồn.
- **Người quản trị** là người quản lý danh sách người dùng hoặc phân quyền theo phạm vi được giao.

Một người có thể giữ nhiều vai trò nếu chính sách cho phép, nhưng cần kiểm tra quy tắc xung đột nhiệm vụ. Với quy trình yêu cầu maker-checker, người lập không được tự phê duyệt cùng một lệnh, kể cả khi người đó có quyền phê duyệt cho các lệnh khác.

## 2. Mô hình quyền theo tài khoản và hành động

Quyền hiệu lực cần được xác định từ nhiều chiều. Một quyền chỉ hợp lệ khi tất cả điều kiện bắt buộc cùng thỏa mãn.

| Chiều phân quyền | Nội dung cần xác định | Ví dụ |
|---|---|---|
| Chủ thể | Người dùng, vai trò, đơn vị hoặc nhóm được cấp quyền | Nhân viên kế toán, giám đốc tài chính |
| Khách hàng/tổ chức | CIF hoặc pháp nhân mà người dùng đại diện | Công ty A |
| Tài khoản | Một tài khoản, nhóm tài khoản hoặc toàn bộ tài khoản trong phạm vi được ủy quyền | Tài khoản thanh toán VND của công ty |
| Hành động | Xem, lập, duyệt, tải chứng từ, thay đổi hoặc quản trị | Lập lệnh chuyển tiền |
| Loại giao dịch | Chuyển nội bộ, liên ngân hàng, trả lương, thanh toán hóa đơn, rút tiền | Chuyển tiền liên ngân hàng |
| Kênh | Quầy, Internet Banking, Mobile Banking, API doanh nghiệp hoặc kênh khác | Kênh ngân hàng điện tử doanh nghiệp |
| Loại tiền | VND hoặc loại ngoại tệ được phép | Chỉ lập lệnh VND |
| Hạn mức | Mỗi giao dịch, tổng ngày/kỳ, số lượng hoặc giá trị cộng dồn | Tối đa 500 triệu VND/lệnh |
| Thời hạn | Ngày bắt đầu, ngày kết thúc, khung giờ hoặc trạng thái ủy quyền | Quyền có hiệu lực đến hết ngày 31/12 |
| Điều kiện bổ sung | Người thụ hưởng được phép, cấp duyệt bổ sung, xác thực tăng cường | Lệnh cho người thụ hưởng mới cần thêm một cấp duyệt |

Ví dụ, một nhân viên có quyền lập lệnh trên tài khoản thanh toán VND của Công ty A qua Internet Banking, tối đa 100 triệu VND mỗi lệnh và 500 triệu VND mỗi ngày. Quyền đó không cho phép người này lập lệnh trên tài khoản tiền gửi có kỳ hạn, tài khoản ngoại tệ hoặc tài khoản của Công ty B.

Quyền theo vai trò giúp cấp quyền nhất quán cho nhóm người dùng, nhưng vẫn cần kiểm tra phạm vi cụ thể của từng người. Không được suy ra một người có quyền chỉ vì chức danh của họ giống một vai trò đã được cấp cho người khác. Căn cứ ủy quyền, hồ sơ đăng ký và phê duyệt của khách hàng phải được lưu theo chính sách.

## 3. Quyền xem thông tin tài khoản

Quyền xem giúp khách hàng hoặc người dùng kiểm tra thông tin và giám sát giao dịch. Đây là quyền truy cập dữ liệu, không làm thay đổi số dư. Tuy vậy, hiển thị dữ liệu sai phạm vi có thể làm lộ thông tin tài chính hoặc dữ liệu của người khác.

### Các phạm vi xem thường gặp

| Loại thông tin | Câu hỏi phân quyền |
|---|---|
| Thông tin tài khoản | Người dùng được xem số tài khoản đầy đủ hay chỉ một phần; có xem chủ tài khoản và loại tiền không? |
| Số dư | Có xem số dư sổ cái, số dư khả dụng, khoản đang giữ và hạn mức còn lại không? |
| Sao kê | Được xem kỳ nào, thời gian bao lâu, có được tải xuống không? |
| Giao dịch | Có xem toàn bộ giao dịch hay chỉ giao dịch do mình lập/được giao xử lý? |
| Chứng từ | Có được xem biên nhận, chứng từ chuyển tiền, hóa đơn phí hoặc tài liệu đính kèm không? |
| Người thụ hưởng | Có được xem/sử dụng danh sách người thụ hưởng đã lưu không? |
| Người dùng và quyền | Có được xem danh sách người dùng, vai trò và lịch sử thay đổi quyền không? |
| Dữ liệu nhạy cảm | Trường nào phải che bớt; ai được xem đầy đủ theo căn cứ công việc? |

Với tổ chức, chủ tài khoản có thể muốn nhân viên kế toán xem sao kê nhưng không được xem hồ sơ nhân sự hoặc thông tin người dùng ngoài phạm vi. Một người chỉ có quyền xem có thể cần tra cứu trạng thái lệnh để đối chiếu, nhưng không được sửa hoặc hủy lệnh nếu chưa có quyền tương ứng.

### Quy tắc hiển thị số dư

Khi hiển thị số dư, cần phân biệt:

- **Số dư sổ cái**: số dư hình thành từ bút toán đã ghi sổ.
- **Số dư khả dụng**: số tiền có thể sử dụng theo quy tắc sản phẩm sau khi tính khoản giữ, phong tỏa, hạn chế và hạn mức thấu chi còn khả dụng nếu có.
- **Khoản đang giữ**: số tiền đã dành cho giao dịch đang xử lý.
- **Hạn mức còn lại**: phần hạn mức giao dịch hoặc tín dụng chưa được sử dụng trong kỳ.

Người dùng có quyền xem số dư không nên nhận một con số không có nhãn hoặc thời điểm cập nhật. Nếu dữ liệu đang trễ, kênh cần thể hiện thời điểm tra cứu hoặc trạng thái dữ liệu để người dùng không hiểu nhầm số dư cũ là số dư hiện tại.

Ví dụ, số dư sổ cái là 50.000.000 VND, đang giữ 8.000.000 VND và không có khoản thấu chi. Số dư khả dụng là 42.000.000 VND. Người dùng chỉ được xem sao kê có thể không thấy đầy đủ chi tiết khoản giữ; người được cấp quyền xem chi tiết tài khoản có thể xem thêm mã lệnh và lý do giữ theo chính sách.

## 4. Quyền lập lệnh

Quyền lập lệnh cho phép người dùng tạo yêu cầu giao dịch. Lập lệnh chưa đồng nghĩa ngân hàng đã chấp thuận hoặc ghi sổ. Một lệnh có thể ở trạng thái nháp, chờ phê duyệt, bị từ chối, hết hiệu lực hoặc được chấp thuận để thực hiện.

Khi cấp quyền lập lệnh, cần xác định:

1. Tài khoản nguồn nào được phép sử dụng.
2. Loại giao dịch nào được tạo.
3. Kênh và loại tiền nào được phép.
4. Hạn mức mỗi lệnh và hạn mức cộng dồn.
5. Người thụ hưởng nào được phép hoặc có cần xác minh bổ sung khi thêm mới.
6. Thời gian có thể lập lệnh và ngày giá trị được phép.
7. Người dùng có được sửa, lưu nháp, hủy lệnh trước khi duyệt hay không.
8. Điều kiện xác thực nào phải hoàn tất trước khi gửi lệnh.

### Trạng thái lệnh do người dùng lập

| Trạng thái | Ý nghĩa | Tác động đến số dư |
|---|---|---|
| Nháp | Người dùng mới nhập dữ liệu, chưa gửi lệnh | Không giữ tiền, không ghi sổ |
| Đã gửi/chờ duyệt | Lệnh đã được gửi vào quy trình phê duyệt | Thông thường chưa ghi Nợ; có thể giữ tiền nếu sản phẩm quy định |
| Bị từ chối | Người duyệt hoặc quy tắc kiểm soát từ chối | Giải tỏa khoản giữ nếu có; không ghi sổ giao dịch |
| Hết hiệu lực | Quá thời hạn phê duyệt hoặc ngày thực hiện | Xử lý khoản giữ và hạn mức theo quy tắc sản phẩm |
| Đã duyệt/chờ thực hiện | Đủ phê duyệt, chờ bước thực hiện | Có thể đã dành hạn mức hoặc giữ tiền; chưa chắc đã ghi sổ |
| Đang xử lý | Lệnh đã được chuyển sang xử lý | Phải theo dõi khoản giữ và trạng thái ghi sổ |
| Đã ghi sổ | Bút toán đã được ghi nhận | Số dư sổ cái thay đổi |
| Hoàn tất | Đã đạt điều kiện cuối cùng của loại giao dịch | Kết quả phải khớp bút toán và xác nhận thanh toán nếu có |
| Đã hủy/đảo/hoàn trả | Lệnh bị hủy hoặc giao dịch đã ghi sổ được xử lý bù trừ/hoàn trả | Cần kiểm tra bút toán và khoản giữ tương ứng |

Tên trạng thái trên từng kênh có thể khác nhau. Khi nghiệm thu, cần căn cứ vào ý nghĩa nghiệp vụ và bằng chứng ghi sổ, không dựa riêng vào màu sắc hoặc nhãn hiển thị.

### Sửa lệnh sau khi lập

Nếu lệnh đã được gửi chờ duyệt, việc sửa số tiền, tài khoản nguồn, người thụ hưởng, loại tiền, phí hoặc ngày giá trị có thể làm thay đổi rủi ro và căn cứ phê duyệt. Khi có thay đổi trọng yếu, cần xác định lệnh cũ có bị hủy và tạo phiên bản mới hay phải gửi lại toàn bộ quy trình duyệt. Phê duyệt cũ không được tự động áp dụng cho nội dung đã thay đổi.

Một lệnh đã được duyệt nhưng chưa thực hiện chỉ được sửa/hủy theo quy tắc sản phẩm và trạng thái. Sau khi ghi sổ, không sửa lịch sử lệnh để che thay đổi; nếu cần điều chỉnh phải tạo giao dịch đảo hoặc giao dịch mới có căn cứ và liên kết với giao dịch gốc.

## 5. Quyền phê duyệt và nguyên tắc maker-checker

Quyền phê duyệt cho phép người có thẩm quyền quyết định một lệnh có được chuyển sang bước thực hiện hay không. Phê duyệt phải gắn với đúng nội dung lệnh và đúng thời điểm. Người duyệt cần có đủ quyền theo tài khoản, loại giao dịch, hạn mức, kênh và thời hạn.

### Ma trận phê duyệt

Một ma trận phê duyệt có thể dựa trên giá trị lệnh, loại giao dịch, loại khách hàng, người thụ hưởng hoặc rủi ro. Ví dụ minh họa:

| Tổng số tiền một lệnh | Người lập | Cấp phê duyệt cần có |
|---|---|---|
| Đến 50 triệu VND | Nhân viên kế toán | Một người duyệt thuộc nhóm quản lý |
| Trên 50 đến 500 triệu VND | Nhân viên kế toán | Một quản lý cấp cao được ủy quyền |
| Trên 500 triệu VND | Nhân viên kế toán | Hai người duyệt độc lập theo danh sách được đăng ký |

Các ngưỡng trên chỉ minh họa cấu trúc ma trận, không phải chuẩn ngân hàng. Ma trận thực tế phải theo thỏa thuận, điều lệ, giấy ủy quyền, chính sách sản phẩm và quy định hiện hành. Cần xác định rõ tính theo tiền gốc hay tổng tiền gốc cộng phí; theo từng lệnh hay tổng giá trị trong ngày; và cách xử lý nhiều loại tiền.

### Quy tắc maker-checker

- Người lập tạo lệnh và chịu trách nhiệm về dữ liệu nhập.
- Người duyệt kiểm tra nội dung, điều kiện, số tiền, người thụ hưởng và căn cứ giao dịch.
- Một lệnh có thể cần một hoặc nhiều cấp duyệt.
- Người lập không được tự duyệt chính lệnh đó khi chính sách yêu cầu phân tách nhiệm vụ.
- Người duyệt không được duyệt lệnh vượt hạn mức hoặc ngoài phạm vi tài khoản của mình.
- Nếu lệnh bị sửa trọng yếu sau khi duyệt, phê duyệt cũ phải được đánh giá lại theo quy tắc.
- Mỗi quyết định duyệt/từ chối phải lưu người thực hiện, vai trò, thời điểm, nội dung lệnh và lý do.

### Phê duyệt phải gắn với nội dung cụ thể

Người duyệt cần biết rõ mình đang phê duyệt lệnh nào: tài khoản nguồn, người thụ hưởng, số tiền, loại tiền, phí, ngày giá trị và nội dung. Nếu sau khi duyệt, một trường trọng yếu thay đổi thì không thể dùng phê duyệt cũ cho lệnh mới.

Ví dụ, người duyệt chấp thuận lệnh chuyển 80.000.000 VND cho nhà cung cấp A. Nếu người lập sửa người thụ hưởng thành nhà cung cấp B hoặc sửa số tiền thành 180.000.000 VND, đây là nội dung khác và phải đi qua kiểm tra/phê duyệt phù hợp. Hệ thống cần lưu phiên bản lệnh được duyệt để tra soát.

## 6. Hạn mức và cách quyền tương tác với số dư

Quyền cho biết ai được thực hiện hành động; hạn mức xác định giá trị hoặc tần suất tối đa của hành động đó. Một người có quyền lập lệnh vẫn có thể bị từ chối nếu vượt hạn mức cá nhân, hạn mức tài khoản hoặc hạn mức sản phẩm.

| Loại hạn mức | Phạm vi | Ví dụ |
|---|---|---|
| Hạn mức mỗi giao dịch | Giá trị tối đa của một lệnh | Tối đa 100 triệu VND/lệnh |
| Hạn mức ngày | Tổng giá trị trong ngày của một người, tài khoản hoặc tổ chức | Tổng lệnh đã duyệt không vượt 500 triệu VND/ngày |
| Hạn mức tháng/kỳ | Tổng giá trị trong kỳ | Hạn mức thanh toán 5 tỷ VND/tháng |
| Hạn mức theo kênh | Giới hạn riêng cho Mobile, Internet Banking, quầy hoặc API | Chuyển tiền trên kênh số tối đa 200 triệu VND/lệnh |
| Hạn mức theo loại giao dịch | Giới hạn theo chuyển tiền, thanh toán, rút tiền hoặc loại nghiệp vụ | Chuyển quốc tế có ngưỡng riêng |
| Hạn mức tín dụng/thấu chi | Phần vốn được phép sử dụng ngoài số dư tiền gửi theo hợp đồng | Số dư khả dụng có thể bao gồm phần thấu chi còn lại |
| Hạn mức người dùng | Giá trị người dùng được lập hoặc duyệt | Người lập tối đa 100 triệu; người duyệt tối đa 500 triệu |

Khi kiểm tra hạn mức, cần xác định trạng thái nào làm tiêu thụ hạn mức: lúc tạo lệnh, gửi duyệt, được duyệt, giữ tiền hay ghi sổ. Nếu hạn mức ngày được tính theo lệnh đã duyệt, lệnh chờ duyệt có thể chưa tiêu thụ hạn mức; nếu chính sách dành trước hạn mức ngay khi tiếp nhận thì phải thể hiện rõ. Khi lệnh bị từ chối, hủy hoặc hết hiệu lực, phần hạn mức đã dành phải được giải phóng theo thời hạn quy định.

### Ví dụ về quyền và hạn mức

Một nhân viên có quyền lập lệnh tối đa 100.000.000 VND/lệnh và tổng 300.000.000 VND/ngày. Người duyệt có quyền phê duyệt tối đa 500.000.000 VND/lệnh. Tài khoản công ty có số dư khả dụng 250.000.000 VND.

| Lệnh | Giá trị | Kết quả kiểm tra |
|---|---:|---|
| Lệnh 1 | 80.000.000 VND | Trong hạn mức người lập, người duyệt và số dư |
| Lệnh 2 | 100.000.000 VND | Trong hạn mức mỗi lệnh; tổng ngày của người lập là 180 triệu |
| Lệnh 3 | 150.000.000 VND | Vượt hạn mức mỗi lệnh của người lập dù người duyệt có hạn mức cao hơn |
| Lệnh 4 | 100.000.000 VND | Nếu lệnh 1 và 2 đã được tính vào hạn mức ngày, tổng sẽ là 280 triệu; lệnh 4 làm tổng thành 280 triệu nếu tính 80+100+100, vẫn dưới 300 triệu nhưng tài khoản chỉ còn 70 triệu khả dụng nên không đủ tiền |

Ví dụ cho thấy phải kiểm tra độc lập quyền người lập, quyền người duyệt, hạn mức ngày và số dư tài khoản. Một lệnh vượt một điều kiện không thể được chấp nhận chỉ vì đáp ứng các điều kiện còn lại.

### Số dư và khoản giữ tiền

Khi lệnh được chấp thuận hoặc chuyển sang thực hiện, ngân hàng có thể giữ tiền để bảo đảm số dư không bị sử dụng cho giao dịch khác. Khoản giữ làm giảm số dư khả dụng, còn số dư sổ cái có thể chưa đổi.

Ví dụ, số dư sổ cái là 250.000.000 VND. Một lệnh 80.000.000 VND cộng phí 5.000 VND được giữ tiền:

| Trạng thái | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước lệnh | 250.000.000 | 0 | 250.000.000 |
| Sau khi giữ tiền | 250.000.000 | 80.005.000 | 169.995.000 |
| Sau khi ghi sổ | 169.995.000 | 0 | 169.995.000 |

Quyền phê duyệt không tự làm giảm số dư. Số dư chỉ thay đổi khi có khoản giữ hoặc bút toán theo quy tắc sản phẩm. Khi ghi sổ, phải giải tỏa khoản giữ tương ứng để không trừ hai lần. Nếu lệnh bị từ chối trước ghi sổ, khoản giữ phải được giải phóng và không tạo bút toán ghi Nợ trái quy tắc.

## 7. Cấp, thay đổi và thu hồi quyền

Quyền tài khoản có thể phát sinh từ hồ sơ đăng ký ban đầu, văn bản ủy quyền, yêu cầu của chủ tài khoản hoặc thay đổi tổ chức. Mỗi lần cấp hoặc thay đổi phải có căn cứ, phạm vi và thời điểm hiệu lực.

### Cấp quyền ban đầu

Khi đăng ký người dùng, cần xác minh:

- Danh tính người dùng và mối quan hệ với chủ tài khoản.
- Căn cứ người này được chủ tài khoản chỉ định hoặc ủy quyền.
- Vai trò và hành động được phép.
- Tài khoản, nhóm tài khoản và loại giao dịch trong phạm vi.
- Hạn mức và cấp phê duyệt.
- Kênh truy cập và phương thức xác thực.
- Ngày bắt đầu, ngày hết hạn và điều kiện chấm dứt quyền.
- Người/cấp phê duyệt việc cấp quyền.

Với doanh nghiệp, danh sách người dùng và ma trận phê duyệt cần được xác nhận bởi người có thẩm quyền của tổ chức. Một nhân viên mới được thêm vào danh sách nội bộ chưa tự động có quyền giao dịch tại ngân hàng nếu chưa hoàn tất thủ tục đăng ký và xác minh theo yêu cầu.

### Thay đổi quyền

Các thay đổi thường gặp gồm chuyển vai trò, tăng/giảm hạn mức, thêm tài khoản, thêm người thụ hưởng, thay đổi kênh hoặc kéo dài thời hạn. Khi thay đổi, cần xác định:

1. Ai yêu cầu và căn cứ nào cho phép thay đổi?
2. Người yêu cầu có quyền đề nghị thay đổi không?
3. Ai có thẩm quyền phê duyệt?
4. Thay đổi ảnh hưởng đến lệnh đang chờ duyệt hay không?
5. Thời điểm hiệu lực là lúc phê duyệt, lúc ngân hàng ghi nhận hay một ngày được chỉ định?
6. Người dùng có cần xác thực hoặc thông báo lại trước khi dùng quyền mới không?

Tăng hạn mức không được tự động áp dụng cho các lệnh đã bị từ chối trước đó nếu quy tắc yêu cầu khách hàng lập lại. Giảm hạn mức có thể ảnh hưởng đến lệnh đang chờ; cần có chính sách rõ về việc giữ nguyên hạn mức tại thời điểm tạo lệnh hay kiểm tra lại tại thời điểm phê duyệt/thực hiện.

### Thu hồi và hết hiệu lực

Quyền có thể chấm dứt do hết hạn ủy quyền, người dùng nghỉ việc, thay đổi đại diện, khách hàng yêu cầu, phát hiện rủi ro hoặc tài khoản bị khóa. Hồ sơ cần lưu căn cứ, thời điểm tiếp nhận, thời điểm quyền bị vô hiệu và các lệnh đang chờ liên quan.

Khi quyền bị thu hồi, cần phân biệt:

- Lệnh chưa gửi: người dùng không thể tiếp tục lập hoặc gửi lệnh.
- Lệnh đã gửi chờ duyệt: xử lý theo chính sách, có thể hủy hoặc yêu cầu người có quyền hiện tại xem xét lại.
- Lệnh đã duyệt nhưng chưa thực hiện: xác định việc thu hồi có làm dừng thực hiện hay không theo quy tắc và căn cứ.
- Lệnh đã ghi sổ: không thể xóa hiệu lực bút toán chỉ vì người lập hoặc người duyệt sau đó bị thu hồi quyền; giao dịch được xem xét theo quyền có hiệu lực tại thời điểm phê duyệt/thực hiện và quy trình xử lý sai phạm nếu có.

Không nên chỉ xóa người dùng khỏi danh sách mà không lưu lịch sử. Lịch sử quyền cần thể hiện ai đã cấp, thay đổi, thu hồi, thời điểm hiệu lực và các giao dịch được thực hiện trong thời gian quyền còn hiệu lực.

## 8. Quyền trên tài khoản cá nhân, đồng sở hữu và tổ chức

### Tài khoản cá nhân

Chủ tài khoản cá nhân thường trực tiếp sử dụng tài khoản hoặc chỉ định người được phép theo quy định. Khi cấp quyền cho người khác, cần xác định rõ quyền xem, quyền thực hiện giao dịch, quyền nhận thông báo và phạm vi ủy quyền. Việc cho người thân xem số dư không mặc nhiên cho phép người đó rút hoặc chuyển tiền.

Với tài khoản của người chưa thành niên hoặc người cần đại diện, quyền của người đại diện phải theo quy định pháp luật và điều kiện sản phẩm. Không mặc định người đại diện được tự do thực hiện mọi giao dịch nếu có giới hạn theo độ tuổi, mục đích hoặc loại tài khoản.

### Tài khoản đồng sở hữu

Nếu sản phẩm cho phép đồng sở hữu, điều khoản tài khoản phải xác định cách các chủ sở hữu cùng thực hiện quyền. Có thể có quy tắc một người được giao dịch độc lập, hai người phải cùng xác nhận hoặc phân chia quyền theo loại hành động. Cần kiểm tra đúng thỏa thuận mở tài khoản.

| Cách vận hành | Quy tắc cần xác định |
|---|---|
| Một chủ sở hữu được thao tác độc lập | Ai trong nhóm được quyền lập lệnh và phê duyệt? |
| Cần chữ ký/xác nhận chung | Cần bao nhiêu chủ sở hữu và vai trò nào? |
| Quyền khác nhau theo hành động | Ai được xem, ai được rút, ai được thay đổi thông tin? |
| Có thay đổi chủ sở hữu | Thời điểm quyền cũ chấm dứt và điều kiện cập nhật hồ sơ là gì? |

Không áp dụng ma trận của tài khoản cá nhân một chủ cho tài khoản đồng sở hữu nếu thỏa thuận yêu cầu đồng thuận.

### Tài khoản tổ chức

Tài khoản tổ chức thường có nhiều người dùng và nhiều cấp phê duyệt. Cần tách quyền theo tài khoản, chi nhánh, đơn vị, loại giao dịch và hạn mức. Ví dụ:

| Người dùng | Xem số dư/sao kê | Lập lệnh | Phê duyệt | Quản trị người dùng |
|---|---|---|---|---|
| Nhân viên kế toán A | Có | Có | Không | Không |
| Kế toán trưởng B | Có | Có | Có trong ngưỡng được cấp | Không |
| Giám đốc tài chính C | Có | Không hoặc có theo ủy quyền | Có cấp cao | Không |
| Quản trị viên D | Có thể xem thông tin người dùng | Không mặc nhiên có | Không mặc nhiên có | Đề nghị/quản lý trong phạm vi |

Ma trận chỉ là ví dụ. Vai trò thực tế phải được khách hàng đăng ký, ngân hàng xác minh và cấu hình theo thẩm quyền. Quản trị viên kỹ thuật của doanh nghiệp không tự động có quyền tài chính.

## 9. Kiểm soát người thụ hưởng và thay đổi thông tin giao dịch

Quyền lập lệnh và phê duyệt cần kết hợp với kiểm soát người thụ hưởng. Việc một người được lập lệnh không có nghĩa người đó được tự do thêm người thụ hưởng mới hoặc thay đổi thông tin người nhận mà không có kiểm soát.

Các quy tắc thường cần xác định:

- Ai được thêm, sửa, xóa người thụ hưởng đã lưu?
- Người thụ hưởng mới có cần xác thực hoặc phê duyệt độc lập không?
- Thay đổi số tài khoản, ngân hàng nhận hoặc tên người thụ hưởng có làm mất hiệu lực phê duyệt cũ không?
- Có thời gian chờ trước khi chuyển tiền đến người thụ hưởng mới không?
- Có hạn mức riêng cho người thụ hưởng mới hoặc giao dịch đầu tiên không?
- Ai được xem danh sách người thụ hưởng và thông tin tài khoản đầy đủ?

Nếu người lập lệnh thay đổi người thụ hưởng sau khi người duyệt đã chấp thuận, lệnh phải được đánh giá lại. Phê duyệt phải gắn với dữ liệu người thụ hưởng đã được duyệt, không chỉ gắn với số tiền.

## 10. Gửi lại lệnh, hai lệnh độc lập và quyền phê duyệt

Trong giao dịch ngân hàng, phải phân biệt việc gửi lại cùng một lệnh với việc khách hàng tạo hai lệnh hợp lệ. Quyền phê duyệt và hạn mức phải được áp dụng theo từng lệnh nghiệp vụ.

### Một lệnh được gửi lại

Khách hàng doanh nghiệp tạo lệnh ORD-5001 chuyển 80.000.000 VND. Người A lập lệnh, người B phê duyệt đúng thẩm quyền. Ngân hàng đã ghi sổ nhưng phản hồi bị gián đoạn. Kênh gửi lại yêu cầu với cùng mã lệnh và khóa chống gửi trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | ORD-5001 | ORD-5001 |
| Khóa chống gửi trùng | IDEM-5001 | IDEM-5001 |
| Người lập | A | A |
| Người phê duyệt | B | B đã duyệt lệnh gốc |
| Mã lần gửi | REQ-01 | REQ-02 |
| Mã giao dịch lõi | TX-5001 | Trả lại TX-5001 |
| Mã bút toán | JRN-5001 | Không tạo bộ mới |
| Tác động số dư | Ghi Nợ 80.000.000 VND và phí theo biểu phí một lần | Không phát sinh tác động mới |

Lần gửi lại không yêu cầu người duyệt phê duyệt thêm một giao dịch tài chính mới. Hệ thống cần trả về trạng thái và kết quả đã có của lệnh gốc, đồng thời lưu dấu vết lần gửi lại.

### Hai lệnh độc lập

Nếu khách hàng tạo ORD-5001 và ORD-5002 như hai chỉ thị độc lập, mỗi lệnh có người lập, xác thực và phê duyệt phù hợp, thì mỗi lệnh cần được đánh giá hạn mức và số dư riêng. Dù hai lệnh có cùng người thụ hưởng và cùng số tiền, chúng vẫn là hai giao dịch nếu có bằng chứng chỉ thị độc lập.

| Thuộc tính | Lệnh 1 | Lệnh 2 |
|---|---|---|
| Mã lệnh | ORD-5001 | ORD-5002 |
| Khóa chống gửi trùng | IDEM-5001 | IDEM-5002 |
| Chỉ thị | Chỉ thị độc lập thứ nhất | Chỉ thị độc lập thứ hai |
| Người lập | A | A hoặc người có quyền khác |
| Phê duyệt | B | B hoặc cấp duyệt theo ma trận |
| Mã giao dịch | TX-5001 | TX-5002 |
| Bút toán | JRN-5001 | JRN-5002 |

Không được gộp hai lệnh chỉ dựa trên số tiền, tài khoản nguồn, người thụ hưởng hoặc thời điểm gần nhau. Ngược lại, không được coi hai lần gửi của cùng một lệnh là hai giao dịch chỉ vì mã lần gửi khác nhau.

### Lệnh chờ duyệt khi quyền thay đổi

Nếu người lập hoặc người duyệt bị thu hồi quyền trong lúc lệnh đang chờ duyệt, ngân hàng cần áp dụng chính sách rõ: lệnh bị hủy, tiếp tục chờ người khác có quyền duyệt hay phải lập lại. Không để một lệnh được phê duyệt bởi người đã hết hiệu lực ủy quyền tại thời điểm quyết định.

Nếu lệnh đã được duyệt nhưng chưa ghi sổ, cần xác định quy tắc có kiểm tra lại quyền tại thời điểm thực hiện hay không. Với thay đổi quyền có hiệu lực trước khi thực hiện, quyết định phải tuân thủ điều khoản và chính sách kiểm soát đã công bố; không tự động giả định quyền tại lúc lập lệnh đủ cho mọi giai đoạn sau.

## 11. Ngoại lệ và xử lý sai quyền

| Ngoại lệ | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Người chỉ có quyền xem cố lập lệnh | Vai trò không có quyền tạo giao dịch | Từ chối hành động; lưu lý do và không tạo lệnh |
| Người lập tự phê duyệt | Cùng một người xuất hiện ở cả hai vai trò trong quy trình maker-checker | Chặn phê duyệt hoặc chuyển người duyệt độc lập |
| Người duyệt vượt hạn mức | Số tiền hoặc tổng kỳ vượt quyền được cấp | Từ chối hoặc chuyển đúng cấp duyệt; không hạ số tiền ngầm |
| Sai phạm vi tài khoản | Người dùng có quyền trên tài khoản khác nhưng không có quyền trên tài khoản nguồn | Từ chối và ghi rõ tài khoản ngoài phạm vi |
| Quyền hết hạn | Thời điểm giao dịch sau ngày hết hiệu lực | Không cho phép hành động mới; xử lý lệnh chờ theo chính sách |
| Quyền bị thu hồi khi lệnh chờ duyệt | Người lập/duyệt không còn quyền | Áp dụng quy tắc hủy hoặc chuyển duyệt; lưu trạng thái |
| Nội dung lệnh đổi sau phê duyệt | Số tiền, tài khoản, người thụ hưởng hoặc ngày giá trị thay đổi | Yêu cầu phê duyệt lại theo nội dung mới |
| Cấp trùng hoặc xung đột quyền | Một người vừa có vai trò lập và duyệt trái quy tắc | Rà soát ma trận, vô hiệu quyền xung đột và lưu phê duyệt |
| Dữ liệu quyền chưa đồng bộ | Kênh hiển thị quyền cũ sau khi ngân hàng thu hồi | Không cho phép giao dịch dựa trên bản quyền lỗi thời; tra soát và đồng bộ |
| Tài khoản bị khóa/phong tỏa | Người dùng có quyền nhưng tài khoản không cho phép giao dịch | Áp dụng trạng thái tài khoản; quyền cá nhân không vượt qua hạn chế tài khoản |
| Lệnh gửi lại sau mất phản hồi | Có nhiều request cho cùng mã lệnh | Tra cứu và trả lại kết quả gốc; không tạo bút toán hoặc lần phê duyệt tài chính mới |
| Hai lệnh hợp lệ cùng thông tin | Hai mã lệnh và hai chỉ thị độc lập | Xử lý riêng và áp dụng quyền/hạn mức cho từng lệnh |

Sai quyền có thể dẫn đến giao dịch trái phép, lộ dữ liệu, sai số dư hoặc tranh chấp giữa ngân hàng và chủ tài khoản. Khi phát hiện, cần xác định hành động đã xảy ra ở giai đoạn nào: chỉ xem dữ liệu, lập lệnh, phê duyệt, giữ tiền hay đã ghi sổ. Biện pháp xử lý phải phù hợp với trạng thái thực tế; không thể hoàn tác một lần xem dữ liệu bằng cách đảo bút toán, cũng không thể chỉ xóa quyền để giải quyết một giao dịch đã ghi sổ.

## 12. Đối soát quyền, lệnh và bút toán

Khi tra soát một giao dịch, cần nối được quyền hiệu lực với lệnh và bút toán. Tối thiểu phải có:

1. Mã khách hàng/tổ chức và tài khoản nguồn.
2. Người dùng, vai trò và phạm vi quyền tại thời điểm thực hiện.
3. Căn cứ cấp quyền, ngày hiệu lực và thời điểm thu hồi nếu có.
4. Mã lệnh nghiệp vụ và các phiên bản nội dung lệnh.
5. Người lập, người duyệt, số cấp duyệt và thời điểm từng quyết định.
6. Kết quả kiểm tra hạn mức, số dư và trạng thái tài khoản.
7. Mã giao dịch lõi, mã bút toán và khoản giữ tiền.
8. Mã tham chiếu hệ thống thanh toán nếu giao dịch đi ra ngoài.
9. Sao kê, biên nhận và thông báo gửi khách hàng.

### Các câu hỏi đối soát

- Người lập có quyền trên đúng tài khoản, loại giao dịch và kênh không?
- Người duyệt có đúng cấp và đủ hạn mức tại thời điểm phê duyệt không?
- Người lập và người duyệt có vi phạm quy tắc maker-checker không?
- Nội dung lệnh tại thời điểm duyệt có giống nội dung đã ghi sổ không?
- Quyền có hết hạn hoặc bị thu hồi giữa các bước không?
- Hạn mức ngày/kỳ có được tính đúng theo trạng thái lệnh không?
- Giao dịch có bị gửi lại và tạo hiệu ứng tài chính trùng không?
- Bút toán và số dư có khớp với lệnh đã được duyệt không?
- Nếu quyền bị cấp sai, giao dịch đã dừng ở bước nào và cần xử lý hậu quả gì?

Một sai lệch về quyền cần có mã tra soát, người dùng, tài khoản, hành động, thời điểm, căn cứ quyền, mã lệnh/giao dịch và kết quả xử lý. Không xóa lịch sử quyền hoặc sửa người duyệt trên lệnh cũ để làm cho dữ liệu khớp.

## 13. Yêu cầu khi tải cao và thay đổi quyền đồng thời

Khi có nhiều giao dịch đồng thời, ngân hàng phải bảo đảm kiểm tra quyền, hạn mức và số dư dựa trên trạng thái có hiệu lực. Nếu quyền vừa bị thu hồi nhưng một kênh vẫn dùng bản quyền cũ, giao dịch có thể được lập hoặc phê duyệt trái phép. Nếu nhiều lệnh cùng kiểm tra một hạn mức ngày hoặc một số dư cũ, hệ thống có thể cho phép vượt ngưỡng.

Các yêu cầu nghiệp vụ cần xác định:

- Quyền được kiểm tra tại các mốc nào: lập lệnh, gửi duyệt, phê duyệt, thực hiện và ghi sổ.
- Thời điểm hiệu lực của cấp/thu hồi quyền và cách xử lý lệnh đang chờ.
- Một người không thể tự phê duyệt lệnh nếu quy tắc yêu cầu người duyệt độc lập, kể cả khi có nhiều phiên đăng nhập.
- Tổng giá trị lệnh được chấp nhận không vượt hạn mức người dùng, tài khoản, tổ chức và sản phẩm theo quy tắc.
- Nhiều lệnh cùng tài khoản không thể cùng sử dụng một phần số dư vượt quá số tiền khả dụng.
- Một lệnh được gửi lại chỉ có một hiệu ứng tài chính; hai lệnh độc lập có phê duyệt riêng được xử lý riêng.
- Dữ liệu quyền và trạng thái lệnh phải nhất quán giữa các kênh; không để một kênh tiếp tục cho phép quyền đã bị thu hồi.
- Lịch sử quyết định và bút toán phải truy vết được sau khi dịch vụ phục hồi.

### Độ trễ và tính đúng

SLA cần đo riêng độ trễ kiểm tra quyền, kiểm tra hạn mức, quyết định phê duyệt, ghi nhận thay đổi quyền và đồng bộ trạng thái đến các kênh. Cần thống nhất ngưỡng P95/P99 theo kênh và tải đỉnh. Ví dụ minh họa, kiểm tra quyền và trả kết quả có thể đặt mục tiêu P95 không quá 1 giây, P99 không quá 3 giây; việc thu hồi quyền có hiệu lực phải theo thời hạn chặt chẽ đã công bố và không được phụ thuộc vào một bản quyền cũ trên kênh.

Các con số minh họa không phải chuẩn chung. SLA chính thức phải dựa trên yêu cầu sản phẩm, thỏa thuận với khách hàng và năng lực vận hành. Độ trễ thấp nhưng để người đã bị thu hồi quyền tiếp tục phê duyệt, cho phép vượt hạn mức hoặc ghi Nợ trùng là không đạt.

### Giao dịch chưa rõ kết quả

Nếu người dùng đã gửi lệnh nhưng không nhận được phản hồi, không được yêu cầu họ tạo một lệnh mới với mã khác ngay lập tức. Cần tra cứu mã lệnh gốc, kiểm tra quyền đã được xác minh tại thời điểm tiếp nhận/phê duyệt, trạng thái ghi sổ và dữ liệu hệ thống thanh toán. Nếu lệnh đã thực hiện, trả lại kết quả gốc; nếu chưa thực hiện và có quyền tiếp tục, xử lý theo mã gốc; nếu chưa thể xác định, chuyển ngoại lệ có người chịu trách nhiệm và thời hạn.

Nếu quyền bị thu hồi trong khi giao dịch chưa rõ kết quả, cần phân biệt quyền tại thời điểm lệnh được lập, thời điểm phê duyệt và thời điểm thực hiện. Quyết định tiếp tục hay dừng phải theo chính sách hiệu lực quyền và trạng thái giao dịch, đồng thời lưu đầy đủ dấu vết.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| AR-01 | Người dùng chỉ được cấp quyền xem | Có thể xem đúng dữ liệu trong phạm vi; không lập, duyệt hoặc thay đổi giao dịch |
| AR-02 | Người dùng được xem sao kê nhưng không được xem dữ liệu nhạy cảm ngoài phạm vi | Dữ liệu hiển thị/che bớt đúng chính sách; không tải được trường bị cấm |
| AR-03 | Người dùng được lập lệnh trên một tài khoản cụ thể | Chỉ tạo lệnh trên tài khoản, loại giao dịch và kênh được cấp |
| AR-04 | Người lập không có quyền phê duyệt | Không thể tự duyệt lệnh; lệnh chuyển đúng trạng thái chờ người có quyền |
| AR-05 | Người dùng được phê duyệt trong một ngưỡng | Chỉ duyệt lệnh trong hạn mức, phạm vi và thời hạn được cấp |
| AR-06 | Lệnh cần nhiều cấp phê duyệt | Chỉ thực hiện khi đủ số người và vai trò duyệt theo ma trận |
| AR-07 | Lệnh thay đổi số tiền hoặc người thụ hưởng sau khi duyệt | Phê duyệt cũ không còn hiệu lực cho nội dung trọng yếu đã đổi; yêu cầu duyệt lại |
| AR-08 | Người dùng có quyền trên tài khoản A nhưng không có quyền trên B | Từ chối hành động trên B và lưu lý do |
| AR-09 | Quyền đã hết hạn hoặc bị thu hồi | Không chấp nhận hành động mới sau thời điểm hiệu lực thu hồi |
| AR-10 | Quyền bị thu hồi khi lệnh đang chờ duyệt | Xử lý theo chính sách; không duyệt bởi người không còn quyền |
| AR-11 | Tài khoản bị khóa/phong tỏa | Quyền người dùng không vượt qua hạn chế tài khoản; hành động bị chặn theo quy tắc |
| AR-12 | Lệnh vượt hạn mức người lập | Từ chối hoặc yêu cầu quy trình khác được phép; không chấp nhận chỉ vì người duyệt có hạn mức cao hơn |
| AR-13 | Lệnh vượt số dư khả dụng | Không giữ hoặc ghi Nợ vượt số dư và hạn mức thấu chi được phép |
| AR-14 | Hai lệnh độc lập cùng tài khoản được gửi đồng thời | Kiểm tra tổng số tiền nhất quán; không vượt số dư hoặc hạn mức |
| AR-15 | Một lệnh được gửi lại cùng mã và khóa chống gửi trùng | Trả lại kết quả gốc; không tạo lần phê duyệt tài chính hoặc bút toán thứ hai |
| AR-16 | Hai lệnh độc lập có cùng số tiền và người thụ hưởng | Xử lý riêng nếu có chỉ thị và phê duyệt độc lập |
| AR-17 | Thay đổi quyền của người dùng | Lưu căn cứ, người duyệt, thời điểm hiệu lực và lịch sử quyền cũ/mới |
| AR-18 | Người quản trị đề nghị thay đổi quyền | Chỉ thay đổi trong phạm vi quản trị được cấp; đáp ứng kiểm soát phê duyệt |
| AR-19 | Quyền thay đổi giữa các kênh | Các kênh phản ánh cùng trạng thái quyền theo thời hạn SLA; không sử dụng quyền đã bị thu hồi |
| AR-20 | Giao dịch đã ghi sổ | Có thể nối người lập, người duyệt, quyền hiệu lực, lệnh, bút toán và số dư |
| AR-21 | Mất phản hồi sau khi gửi lệnh | Tra cứu theo mã gốc; không tạo giao dịch mới gây trùng; trạng thái chưa rõ có người và thời hạn xử lý |
| AR-22 | Tải cao | P95/P99 đáp ứng SLA đã chốt; không cấp sai quyền, vượt hạn mức, ghi Nợ trùng hoặc mất dấu vết |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — người chỉ có quyền xem**

- Người dùng C được cấp quyền xem số dư và sao kê của tài khoản A.
- C thử tạo lệnh chuyển tiền và tải chứng từ ngoài phạm vi.
- Kết quả đạt: C xem được đúng dữ liệu; thao tác lập lệnh và truy cập ngoài phạm vi bị từ chối, có dấu vết.

**Tình huống 2 — maker-checker**

- Người A lập lệnh chuyển 80.000.000 VND; người B có quyền phê duyệt.
- A thử tự phê duyệt; sau đó B phê duyệt lệnh gốc.
- Kết quả đạt: A bị chặn tự duyệt; B duyệt được nếu đúng hạn mức và phạm vi; chỉ có một lệnh được thực hiện.

**Tình huống 3 — thay đổi nội dung sau phê duyệt**

- Người B duyệt lệnh chuyển cho nhà cung cấp X.
- Người A thay người thụ hưởng thành Y hoặc thay số tiền.
- Kết quả đạt: nội dung thay đổi phải được kiểm tra và phê duyệt lại; không dùng quyết định duyệt cũ để thực hiện nội dung mới.

**Tình huống 4 — thu hồi quyền trong lúc chờ duyệt**

- Người A lập lệnh, sau đó quyền của A bị thu hồi trước khi người B duyệt.
- Kết quả đạt: hệ thống áp dụng đúng quy tắc lệnh chờ; người không còn quyền không thể tiếp tục hành động; quyết định xử lý có dấu vết.

**Tình huống 5 — gửi lại cùng lệnh**

- Lệnh ORD-5001 đã ghi sổ nhưng phản hồi bị mất; người dùng gửi lại cùng mã lệnh và khóa.
- Kết quả đạt: trả lại trạng thái TX-5001; chỉ một bộ bút toán và một hiệu ứng ghi Nợ; không yêu cầu phê duyệt giao dịch mới.

**Tình huống 6 — hai lệnh độc lập cạnh tranh hạn mức**

- Người lập có hạn mức ngày còn 150.000.000 VND; hai lệnh độc lập mỗi lệnh 100.000.000 VND được gửi gần như đồng thời.
- Kết quả đạt: tổng hạn mức được dành/tiêu thụ không vượt quy tắc; chỉ số lệnh được chấp nhận phù hợp với hạn mức còn lại; kết quả từng lệnh rõ ràng.

## 15. Checklist rà soát quyền trên tài khoản

Khi rà soát một quyền hoặc giao dịch cụ thể, cần xác nhận:

1. Ai là chủ tài khoản và ai là người dùng được cấp quyền?
2. Người dùng được xem, lập, duyệt, thực hiện hay quản trị hành động nào?
3. Quyền áp dụng trên tài khoản, loại giao dịch, kênh và loại tiền nào?
4. Hạn mức mỗi lệnh và hạn mức cộng dồn là bao nhiêu; trạng thái nào làm tiêu thụ hạn mức?
5. Quyền có căn cứ hợp lệ, người phê duyệt và thời hạn hiệu lực không?
6. Có yêu cầu maker-checker hoặc nhiều cấp phê duyệt không?
7. Nội dung lệnh tại thời điểm phê duyệt có giống nội dung được thực hiện không?
8. Quyền có bị thay đổi hoặc thu hồi giữa lúc lập, duyệt và thực hiện không?
9. Tài khoản có đang bị khóa, phong tỏa hoặc hạn chế làm ảnh hưởng đến quyền giao dịch không?
10. Giao dịch đã giữ tiền, ghi sổ hoặc hoàn tất ở bước nào?
11. Nếu có gửi lại, đây là cùng một lệnh hay một chỉ thị mới độc lập?
12. Bút toán, số dư, sao kê và dữ liệu đối tác có khớp với lệnh được duyệt không?
13. Lịch sử cấp, sửa, thu hồi quyền và quyết định phê duyệt có thể truy vết không?

Một giao dịch chỉ được xem là được ủy quyền đúng khi ngân hàng chứng minh được **đúng người, đúng tài khoản, đúng hành động, đúng hạn mức, đúng thời hạn và đúng nội dung lệnh đã được phê duyệt**. Quyền xem, quyền lập và quyền duyệt cần được kiểm soát riêng; mọi quyết định phải liên kết với trạng thái tài khoản, số dư và bút toán thực tế.
