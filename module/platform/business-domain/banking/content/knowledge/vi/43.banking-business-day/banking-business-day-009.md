# Mở ngày mới với các khoản tồn từ ngày trước

Mở ngày nghiệp vụ mới là quá trình chuyển trạng thái hoạt động của ngân hàng từ ngày đã đóng sang ngày làm việc kế tiếp, đồng thời mang theo chính xác số dư, nghĩa vụ, khoản giữ và giao dịch chưa hoàn tất. Đây không phải thao tác đặt mọi tài khoản về 0 hoặc chạy lại các lệnh của ngày trước. Số dư cuối ngày trước trở thành số dư đầu ngày mới theo đúng phạm vi sổ và ngày hạch toán; các khoản pending tiếp tục được xử lý theo trạng thái hiện tại, không tự động ghi Nợ/Có lần nữa.

Ví dụ, cuối ngày 15/12, tài khoản khách hàng có số dư sổ cái 500 triệu VND, đang giữ 30 triệu cho một lệnh chuyển tiền đã được duyệt nhưng chưa ghi Nợ. Số dư khả dụng là 470 triệu. Khi mở ngày 16/12, số dư sổ cái đầu ngày vẫn là 500 triệu và khoản giữ hợp lệ 30 triệu tiếp tục được tính, nên số dư khả dụng đầu ngày vẫn là 470 triệu. Không được ghi Nợ 30 triệu chỉ vì mở ngày mới.

Ngày nghiệp vụ, ngày hạch toán, ngày giá trị và thời điểm hệ thống có thể khác nhau. Một lệnh được tạo cuối ngày nhưng chưa qua giờ cắt có thể được xử lý trong ngày kế tiếp; một khoản đã ghi Nợ nhưng clearing chưa hoàn tất vẫn là nghĩa vụ đang chờ. Ngân hàng phải xác định rõ trạng thái và ngày áp dụng cho từng loại giao dịch.

## 1. Mục tiêu và phạm vi mở ngày

Mở ngày mới phải bảo đảm:

- Số dư cuối ngày trước được chuyển sang số dư đầu ngày mới đúng theo từng tài khoản, sản phẩm, pháp nhân và đồng tiền.
- Sổ chi tiết và tài khoản kiểm soát trên sổ cái tổng hợp tiếp tục khớp trong cùng phạm vi.
- Khoản giữ, phong tỏa, ký quỹ và hạn chế sử dụng còn hiệu lực tiếp tục ảnh hưởng số dư khả dụng.
- Lệnh thanh toán, thu nợ, giải ngân, chuyển tiền hoặc giao dịch clearing chưa hoàn tất được mang sang đúng trạng thái.
- Khoản tiền đã ghi Nợ hoặc ghi Có hôm trước không bị ghi nhận lại chỉ vì chuyển ngày.
- Các khoản lãi, phí, tiền gửi đáo hạn, khoản vay đến hạn và nghĩa vụ định kỳ được xác định theo ngày giá trị/ngày đến hạn.
- Hạn mức theo ngày được chuyển kỳ đúng quy tắc; hạn mức cuốn chiếu không bị reset nhầm.
- Các giao dịch chưa rõ kết quả có mã tham chiếu, tuổi tồn, người phụ trách và thời hạn tra soát.
- Kênh giao dịch chỉ được mở khi các kiểm soát bắt buộc của ngày mới đạt yêu cầu.

Mở ngày có thể gồm nhiều bước nghiệp vụ và kiểm soát. Thứ tự cụ thể phụ thuộc sản phẩm, hệ thống thanh toán, lịch nghỉ và chính sách kế toán của ngân hàng. Các ví dụ trong bài là tình huống minh họa, không thay thế quy định sản phẩm hoặc quy trình nội bộ.

## 2. Các mốc ngày cần phân biệt

Một giao dịch có thể mang nhiều mốc thời gian. Nếu nhầm các mốc này, ngân hàng có thể tính sai lãi, ghi sai kỳ, áp dụng sai hạn mức hoặc xử lý lệnh pending như giao dịch mới.

| Mốc | Ý nghĩa |
|---|---|
| Ngày lịch | Ngày theo lịch dân sự tại múi giờ áp dụng |
| Ngày nghiệp vụ (business date) | Ngày hoạt động được ngân hàng mở để nhận và xử lý nghiệp vụ |
| Ngày hạch toán (posting/accounting date) | Ngày ghi nhận giao dịch vào sổ kế toán |
| Ngày giá trị (value date) | Ngày có hiệu lực tính lãi hoặc thanh toán theo quy tắc sản phẩm |
| Thời điểm tạo lệnh | Khi khách hàng/nhân viên bắt đầu lập chỉ thị |
| Thời điểm xác nhận | Khi khách hàng hoặc người duyệt xác nhận nội dung |
| Thời điểm ngân hàng chấp nhận | Khi lệnh vượt qua các kiểm tra để được tiếp nhận xử lý |
| Thời điểm quyết toán | Khi nghĩa vụ thanh toán liên ngân hàng hoàn tất theo hệ thống áp dụng |

Ví dụ khách hàng tạo lệnh lúc 23:55 ngày 15/12, nhưng giờ cắt chuyển tiền trong ngày là 23:00. Lệnh có thể được tiếp nhận vào ngày nghiệp vụ 16/12. Ngày giá trị phụ thuộc loại thanh toán và quy tắc của kênh; không mặc định là 15/12 chỉ vì khách hàng bấm xác nhận ngày đó.

### 2.1. Ngày nghiệp vụ không nhất thiết trùng ngày lịch

Ngày nghỉ cuối tuần/ngày lễ có thể khiến ngày nghiệp vụ kế tiếp khác ngày lịch kế tiếp. Một số giao dịch vẫn được tiếp nhận vào ngày nghỉ nhưng chỉ quyết toán vào ngày làm việc. Ngân hàng cần xác định riêng:

- Kênh có nhận lệnh vào ngày nghỉ hay không.
- Lệnh được ghi nhận vào ngày nghiệp vụ nào.
- Ngày giá trị dự kiến.
- Hạn mức ngày nào được sử dụng.
- Lãi/phí được tính từ ngày nào.
- Lệnh định kỳ rơi vào ngày nghỉ được dời sang ngày nào theo thỏa thuận.

Không tự động cộng một ngày vào mọi lệnh khi chuyển ngày; phải áp dụng lịch của sản phẩm và hệ thống thanh toán tương ứng.

### 2.2. Giờ cắt và múi giờ

Ngân hàng có thể có giờ cắt khác nhau cho chuyển tiền nội bộ, liên ngân hàng, ngoại tệ, thẻ, tiền gửi và xử lý lô. Cần lưu giờ cắt, múi giờ, ngày làm việc của hệ thống liên quan và quy tắc cho lệnh đã được tiếp nhận trước giờ cắt nhưng chưa hoàn tất.

Một lệnh đã được ghi Nợ theo ngày hạch toán 15/12 nhưng quyết toán sang 16/12 không được ghi Nợ lần nữa vào ngày 16/12. Phần còn chờ phải tiếp tục ở tài khoản thanh toán/clearing hoặc tài khoản trung gian phù hợp.

## 3. Số dư cuối ngày trước và số dư đầu ngày mới

Đối với từng tài khoản và đồng tiền, số dư đã ghi sổ cuối ngày trước là cơ sở chuyển sang số dư đầu ngày mới:

Số dư đầu ngày mới = Số dư cuối ngày trước sau các bút toán chốt hợp lệ.

Phải xác định rõ số dư nào đang được chuyển:

- Số dư sổ cái của tài khoản khách hàng.
- Số dư tài khoản kiểm soát trên GL.
- Dư nợ gốc khoản vay.
- Lãi phải thu/lãi phải trả.
- Phí phải thu/phải trả.
- Số dư tài khoản clearing/suspense.
- Số dư theo nguyên tệ và số quy đổi báo cáo.

Không dùng số dư khả dụng làm số dư mở sổ nếu khoản giữ chưa được ghi sổ. Số dư khả dụng là kết quả tính từ số dư đã ghi sổ sau khi xét các khoản giữ, phong tỏa và hạn chế.

### 3.1. Ví dụ tài khoản tiền gửi

Cuối ngày 15/12, tài khoản khách hàng có:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 500.000.000 VND |
| Khoản giữ cho lệnh chuyển đã duyệt | 30.000.000 VND |
| Khoản phong tỏa khác | 0 VND |
| Số dư khả dụng | 470.000.000 VND |

Đầu ngày 16/12, nếu khoản giữ vẫn còn hiệu lực:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái đầu ngày | 500.000.000 VND |
| Khoản giữ chuyển tiếp | 30.000.000 VND |
| Số dư khả dụng đầu ngày | 470.000.000 VND |

Không phát sinh bút toán Nợ/Có mới chỉ vì mở ngày. Khi lệnh thực sự được thực hiện, khoản giữ được tiêu thụ và bút toán ghi Nợ phát sinh theo trạng thái giao dịch.

### 3.2. Ví dụ sổ chi tiết và GL

Giả sử tổng số dư Có của các tài khoản tiền gửi VND cuối ngày 15/12 là 10 tỷ đồng. Tài khoản kiểm soát tiền gửi khách hàng trên GL cũng có số dư Có 10 tỷ đồng cho cùng phạm vi. Khi mở ngày 16/12, số dư đầu ngày của sổ chi tiết và GL đều là 10 tỷ đồng, trừ khi có bút toán điều chỉnh mở ngày hợp lệ được phê duyệt và phản ánh đồng nhất.

Nếu sổ chi tiết mở ngày là 10 tỷ nhưng GL mở ngày là 9,98 tỷ, chênh lệch 20 triệu phải được phân loại và xử lý. Không được ghi một bút toán điều chỉnh 20 triệu không có nguồn chỉ để hai số dư bằng nhau.

## 4. Các loại khoản tồn cần mang sang ngày mới

Không phải tất cả khoản tồn đều giống nhau. Cần phân loại theo bản chất, trạng thái, tác động số dư và hành động tiếp theo.

| Loại khoản tồn | Ví dụ | Tác động khi mở ngày |
|---|---|---|
| Số dư đã ghi sổ | Tiền gửi, dư nợ gốc, lãi phải thu | Chuyển số dư đầu ngày theo sổ |
| Khoản giữ (hold) | Giữ tiền cho lệnh chuyển đã chấp nhận | Tiếp tục giảm số dư khả dụng nếu còn hiệu lực |
| Phong tỏa/ký quỹ | Phong tỏa theo hợp đồng hoặc yêu cầu có thẩm quyền | Duy trì hạn chế theo phạm vi và thời hạn |
| Lệnh chờ phê duyệt | Lệnh tạo hôm trước nhưng chưa đủ chữ ký | Tiếp tục chờ hoặc hết hạn theo chính sách; chưa ghi Nợ |
| Lệnh đã duyệt, chưa ghi Nợ | Đã đủ phê duyệt nhưng chờ xử lý | Giữ hạn mức/hold nếu quy định; không tự ghi Nợ |
| Đã ghi Nợ, chưa quyết toán | Tiền đã trừ khách hàng, clearing đang chờ | Theo dõi khoản phải trả/tiền đang chuyển; không ghi Nợ lại |
| Tiền đến chưa phân bổ | Đã nhận tiền nhưng chưa xác định người thụ hưởng | Giữ khoản chưa phân bổ/suspense theo chính sách |
| Lệnh hoàn/đảo đang chờ | Đang chờ ngân hàng nhận trả tiền | Theo dõi trạng thái hoàn; chưa ghi Có khách hàng nếu chưa đủ căn cứ |
| Lãi/phí phải thu hoặc phải trả | Lãi vay dự thu, lãi tiền gửi phải trả | Chuyển số dư và tiếp tục tính theo kỳ mới |
| Khoản vay đến hạn/quá hạn | Kỳ trả nợ rơi vào ngày mới | Áp dụng lịch thu nợ và phân loại theo quy tắc |
| Tiền gửi đáo hạn | Tiền gửi có kỳ hạn đến ngày tất toán | Thực hiện chỉ thị đáo hạn/đảo kỳ sau khi kiểm tra điều kiện |
| Lệnh định kỳ đến ngày chạy | Trả lương, thanh toán hóa đơn định kỳ | Tạo hoặc xử lý lệnh theo lịch và phê duyệt |
| Tài khoản suspense/clearing | Chênh lệch chưa xác định | Chuyển tiếp với tuổi tồn, chủ xử lý và SLA |

Khoản tồn chỉ được mang sang khi còn hợp lệ. Ví dụ khoản giữ đã hết hạn hoặc lệnh đã bị hủy trước khi mở ngày phải được giải phóng theo quy trình; không tiếp tục trừ khả dụng chỉ vì trạng thái hôm trước chưa được cập nhật.

## 5. Xử lý khoản giữ, phong tỏa và số dư khả dụng

Khoản giữ là phần tiền tạm thời không thể sử dụng cho giao dịch khác theo quy tắc sản phẩm. Khoản giữ thường làm giảm số dư khả dụng nhưng không làm thay đổi số dư sổ cái ngay tại thời điểm tạo.

### 5.1. Điều kiện mang khoản giữ sang

Khi mở ngày, cần kiểm tra:

- Mã lệnh hoặc căn cứ tạo hold.
- Số tiền còn giữ.
- Tài khoản và đồng tiền.
- Trạng thái lệnh liên quan.
- Thời điểm bắt đầu và thời điểm hết hiệu lực.
- Có yêu cầu giải phóng, hủy hoặc điều chỉnh nào đã được chấp nhận không.
- Hold đã được tiêu thụ một phần hay chưa.

Nếu lệnh đã ghi Nợ toàn bộ số tiền, hold tương ứng phải được tiêu thụ/giải phóng để không giảm số dư khả dụng lần thứ hai. Nếu lệnh chỉ ghi Nợ một phần, phần hold còn lại phải được tính đúng theo số tiền còn chờ.

### 5.2. Ví dụ hold còn hiệu lực

Số dư sổ cái 200 triệu VND; hold cho lệnh A là 50 triệu; hold cho lệnh B là 20 triệu. Không có hạn chế khác:

| Chỉ tiêu | Cuối ngày trước | Đầu ngày mới |
|---|---:|---:|
| Số dư sổ cái | 200 triệu | 200 triệu |
| Hold A | 50 triệu | 50 triệu |
| Hold B | 20 triệu | 20 triệu |
| Số dư khả dụng | 130 triệu | 130 triệu |

Nếu lệnh A đã ghi Nợ 50 triệu vào cuối ngày trước nhưng hold chưa được giải phóng, mở ngày phải đối chiếu sự kiện ghi Nợ và hold để tránh tính trừ hai lần. Số dư sổ cái sau ghi Nợ sẽ là 150 triệu; hold A không còn được giữ thêm 50 triệu nếu đã được tiêu thụ.

### 5.3. Phong tỏa và hạn chế pháp lý

Phong tỏa có thể áp dụng cho toàn bộ hoặc một phần số dư, có thời hạn hoặc đến khi có quyết định giải tỏa. Khi mở ngày, phải duy trì theo đúng phạm vi, người có thẩm quyền và ngày hiệu lực. Không tự giải tỏa chỉ vì sang ngày mới hoặc ngày hết hạn theo lịch nếu còn điều kiện pháp lý khác cần xác nhận.

Nếu phong tỏa hết hiệu lực, việc giải tỏa phải có sự kiện và bằng chứng phù hợp. Cập nhật số dư khả dụng không đồng nghĩa ghi Có tiền vào tài khoản; số dư sổ cái có thể không đổi.

## 6. Lệnh thanh toán còn tồn từ ngày trước

Lệnh thanh toán cần được mang sang theo trạng thái đã đạt được, không khởi động lại từ đầu.

### 6.1. Chưa đủ phê duyệt

Lệnh được tạo ngày trước nhưng còn thiếu chữ ký:

- Giữ trạng thái chờ phê duyệt nếu thời hạn hiệu lực còn.
- Kiểm tra người duyệt còn quyền và ủy quyền còn hiệu lực vào ngày mới.
- Kiểm tra hạn mức ngày mới và hạn mức cuốn chiếu.
- Nếu lệnh hết hạn hoặc người lập hủy, chuyển trạng thái theo quy tắc và giải phóng khoản giữ nếu có.
- Không ghi Nợ chỉ vì lệnh được mở lại trong ngày mới.

### 6.2. Đã phê duyệt, chưa ghi Nợ

Lệnh đã đủ phê duyệt nhưng chưa thực hiện:

- Kiểm tra phê duyệt có còn hiệu lực và lệnh có quá hạn không.
- Kiểm tra tài khoản nguồn còn hoạt động và đủ số dư khả dụng.
- Kiểm tra hạn mức/ngày thực hiện và giờ cắt.
- Nếu số tiền hoặc người nhận đã thay đổi, áp dụng quy trình phiên bản và phê duyệt lại.
- Chỉ ghi Nợ khi giao dịch thực sự được chấp nhận thực hiện.

### 6.3. Đã ghi Nợ, chưa quyết toán

Đây là tình huống dễ gây ghi Nợ trùng. Ví dụ ngày 15/12 ngân hàng đã ghi Nợ 40 triệu từ tài khoản khách hàng và ghi Có khoản phải trả thanh toán liên ngân hàng, nhưng hệ thống clearing chưa xác nhận. Khi mở ngày 16/12:

- Số dư tiền gửi khách hàng đã giảm 40 triệu từ hôm trước.
- Khoản phải trả thanh toán/clearing 40 triệu tiếp tục tồn tại.
- Lệnh vẫn ở trạng thái đang xử lý/tra soát.
- Không ghi Nợ khách hàng thêm 40 triệu.
- Tra cứu clearing và ngân hàng nhận bằng mã tham chiếu gốc.

Khi thanh toán thành công, ngân hàng ghi giảm khoản phải trả clearing và giảm tài sản tiền/dự trữ tương ứng. Nếu thất bại và tiền được hoàn, ghi nhận bút toán hoàn liên kết lệnh gốc theo đường đi thực tế của tiền.

### 6.4. Đã gửi nhưng chưa nhận phản hồi cuối

Nếu ngân hàng đã gửi lệnh sang hệ thống thanh toán nhưng chưa nhận phản hồi cuối, cần giữ nguyên mã lệnh và mã tham chiếu. Không tạo một lệnh mới với mã khác chỉ để thử lại. Lần gửi lại thông điệp kỹ thuật (nếu được phép) phải gắn cùng chỉ thị gốc và không tạo tác động tài chính thứ hai.

### 6.5. Đã thất bại hoặc đã hoàn

Chỉ khi có kết quả thất bại cuối cùng và trạng thái hoàn tiền phù hợp mới được giải phóng khoản giữ/ghi Có lại khách hàng. Nếu lệnh đã bị từ chối trước khi ghi Nợ, không có bút toán hoàn tiền; chỉ giải phóng hold. Nếu đã ghi Nợ rồi tiền hoàn về, cần hạch toán chân tiền hoàn và ghi Có lại tài khoản khách hàng theo đúng quy trình.

## 7. Ví dụ bút toán giao dịch chuyển tiếp qua ngày

Giả sử khách hàng chuyển 40 triệu VND liên ngân hàng. Ngày 15/12 ngân hàng ghi Nợ tài khoản khách hàng và ghi nhận khoản phải trả thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 40.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 40.000.000 |

Tại thời điểm mở ngày 16/12, nếu clearing chưa quyết toán, hai số dư được mang sang:

- Nghĩa vụ tiền gửi khách hàng đã giảm 40 triệu.
- Khoản phải trả thanh toán còn 40 triệu.
- Không có bút toán ghi Nợ khách hàng mới.

Khi thanh toán qua tài khoản dự trữ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 40.000.000 | |
| Tiền gửi/dự trữ tại ngân hàng trung ương | | 40.000.000 |

Nếu clearing trả về giao dịch thất bại trước khi tiền được chuyển ra, ngân hàng có thể đảo khoản phải trả và ghi Có lại tiền gửi khách hàng theo trạng thái thực tế:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 40.000.000 | |
| Tiền gửi khách hàng | | 40.000.000 |

Nếu tiền đã quyết toán ra ngoài rồi mới được hoàn về, cần ghi nhận tài sản tiền nhận lại và khoản phải trả hoàn tiền trước khi ghi Có lại tiền gửi khách hàng. Không dùng cùng một bút toán hoàn cho cả hai trường hợp.

## 8. Tiền đến chưa phân bổ và khoản suspense

Ngân hàng có thể nhận được tiền trong ngày trước nhưng chưa xác định chính xác tài khoản khách hàng, hóa đơn hoặc mục đích. Khoản này cần được mang sang ngày mới với trạng thái chưa phân bổ.

Ví dụ ngân hàng nhận 25 triệu VND qua hệ thống thanh toán nhưng mã người thụ hưởng không khớp. Khi nhận tiền, bút toán minh họa có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/dự trữ tại ngân hàng trung ương | 25.000.000 | |
| Phải trả tiền nhận chưa xác định/chờ phân bổ | | 25.000.000 |

Đầu ngày mới:

- Tiền đã nhận vẫn nằm trong tài sản tiền.
- Khoản phải trả/chưa phân bổ 25 triệu vẫn tồn tại.
- Chưa ghi Có vào tài khoản khách hàng cụ thể.
- Giao dịch có mã tham chiếu, tuổi tồn và người xử lý.

Khi xác định đúng người nhận:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả tiền nhận chưa xác định/chờ phân bổ | 25.000.000 | |
| Tiền gửi khách hàng được xác định | | 25.000.000 |

Không phân bổ dựa trên tên gần giống hoặc số tiền trùng với hóa đơn mà chưa có bằng chứng. Không chuyển khoản chờ sang thu nhập chỉ vì chưa tìm được người nhận trong ngày.

## 9. Khoản vay, lịch trả nợ và trạng thái quá hạn

Khi mở ngày mới, ngân hàng phải chuyển tiếp dư nợ gốc, lãi phải thu, phí phải thu, dự phòng và lịch nghĩa vụ theo đúng hợp đồng.

### 9.1. Dư nợ gốc

Dư nợ gốc cuối ngày trước là dư nợ gốc đầu ngày mới sau các bút toán giải ngân, thu gốc, điều chỉnh hợp lệ và chốt sổ. Không tự cộng lãi vào gốc trừ khi có thỏa thuận và bút toán nhập gốc hợp lệ.

Ví dụ dư nợ gốc cuối ngày 15/12 là 800 triệu VND. Đầu ngày 16/12 vẫn là 800 triệu nếu chưa có giao dịch gốc mới hoặc điều chỉnh được ghi nhận.

### 9.2. Lãi phải thu

Lãi đã dự thu đến cuối ngày trước được chuyển tiếp trong tài khoản lãi phải thu. Ngày mới tiếp tục tính lãi cho khoảng thời gian mới theo cơ sở tính lãi, ngày giá trị, lịch nghỉ và điều khoản khoản vay.

Không tính lại toàn bộ lãi của ngày trước khi mở ngày mới. Không ghi nhận cùng một ngày lãi hai lần do batch dự thu được chạy lại.

Ví dụ lãi phải thu cuối ngày trước là 4 triệu VND. Ngày mới phát sinh thêm 200.000 VND lãi theo lịch:

| Thành phần | Số tiền |
|---|---:|
| Lãi phải thu đầu ngày | 4.000.000 |
| Lãi phát sinh ngày mới | 200.000 |
| Lãi đã thu trong ngày | 0 |
| Lãi phải thu cuối ngày mới | 4.200.000 |

### 9.3. Khoản đến hạn và quá hạn

Khoản vay đến hạn trong ngày mới phải được đưa vào danh sách thu nợ theo lịch. Việc chuyển trạng thái từ trong hạn sang quá hạn phải theo điều khoản, ngày đến hạn, thời gian ân hạn và quy định áp dụng. Không mặc định cứ mở ngày sau ngày đến hạn là toàn bộ dư nợ gốc chuyển quá hạn; có thể chỉ phần nghĩa vụ đến hạn chưa trả bị quá hạn theo quy tắc.

### 9.4. Thu nợ tự động

Nếu có chỉ thị trích nợ tự động:

- Kiểm tra tài khoản nguồn và quyền trích nợ.
- Kiểm tra số dư khả dụng và khoản giữ.
- Xác định thứ tự phân bổ tiền vào phí, lãi, gốc theo hợp đồng/chính sách.
- Xác định giờ chạy và số lần thử lại.
- Nếu không đủ tiền, ghi nhận số tiền thu được và phần còn thiếu theo đúng quy tắc; không ghi nhận đã thu toàn bộ.
- Nếu timeout, tra cứu mã thu nợ gốc trước khi chạy lại.

## 10. Tiền gửi có kỳ hạn đáo hạn

Tiền gửi có kỳ hạn có thể đáo hạn vào ngày nghiệp vụ mới. Ngân hàng phải áp dụng đúng chỉ thị của khách hàng và điều khoản sản phẩm:

- Tất toán gốc và lãi vào tài khoản thanh toán.
- Tái tục cả gốc và lãi.
- Tái tục gốc, trả lãi ra tài khoản thanh toán.
- Tái tục theo kỳ hạn khác nếu khách hàng đã chỉ thị và sản phẩm cho phép.
- Chờ xác nhận nếu hồ sơ không có chỉ thị hợp lệ hoặc điều kiện tái tục chưa rõ.

Khi mở ngày, chỉ xác định khoản đến hạn và điều kiện xử lý. Bút toán tất toán/tái tục phát sinh khi sự kiện đáo hạn được thực hiện theo lịch và trạng thái thực tế.

Ví dụ tiền gửi có kỳ hạn gốc 1 tỷ VND, lãi đến hạn 30 triệu VND, chỉ thị tái tục gốc:

- Gốc 1 tỷ được mở khoản tiền gửi kỳ hạn mới nếu đủ điều kiện tái tục.
- Lãi 30 triệu được ghi Có vào tài khoản thanh toán nếu chỉ thị quy định trả lãi ra ngoài.
- Không cộng lãi vào gốc nếu khách hàng không chọn tái tục cả gốc và lãi.

Nếu lệnh tất toán đã được xử lý cuối ngày trước, ngày mới không được tất toán lại. Cần kiểm tra mã khoản tiền gửi và trạng thái đáo hạn để tránh trả trùng.

## 11. Hạn mức và quyền phê duyệt khi chuyển ngày

Hạn mức có thể gắn với ngày nghiệp vụ, ngày lịch, kỳ cuốn chiếu, tài khoản, pháp nhân, người dùng, người duyệt hoặc loại giao dịch. Mở ngày mới cần tính lại đúng loại hạn mức.

### 11.1. Hạn mức theo ngày

Hạn mức ngày có thể được reset khi sang ngày nghiệp vụ mới theo chính sách. Ví dụ người dùng có hạn mức chuyển 500 triệu VND/ngày; ngày 15/12 đã dùng 450 triệu. Khi mở ngày nghiệp vụ 16/12, bộ đếm có thể bắt đầu lại từ 0 nếu đó là hạn mức theo ngày nghiệp vụ.

Không reset trước khi ngày mới thực sự được mở. Không reset hạn mức theo múi giờ khác với múi giờ quy định của sản phẩm.

### 11.2. Hạn mức cuốn chiếu

Hạn mức 7 ngày hoặc 30 ngày cuốn chiếu không reset toàn bộ khi mở ngày. Giao dịch chỉ rời cửa sổ tính khi đủ số ngày theo quy tắc. Phải tính cả các giao dịch đã chấp nhận trong cửa sổ, bao gồm giao dịch chưa quyết toán nếu chính sách hạn mức tính từ thời điểm chấp nhận.

### 11.3. Hạn mức đã giữ cho lệnh pending

Nếu lệnh đã duyệt hôm trước và chiếm hạn mức nhưng chưa thực hiện, cần xác định:

- Hạn mức bị chiếm ở ngày tạo, ngày duyệt hay ngày thực hiện.
- Lệnh có tiếp tục chiếm hạn mức ngày mới không.
- Nếu hết hạn, khoản hạn mức có được giải phóng không.
- Khi lệnh thực hiện, có tính vào hạn mức ngày mới hay không.

Không vừa giữ hạn mức ở ngày cũ vừa tính lại toàn bộ ở ngày mới nếu chính sách không yêu cầu. Cũng không bỏ qua lệnh pending khi kiểm tra tổng nghĩa vụ của tài khoản.

### 11.4. Hiệu lực quyền người duyệt

Người duyệt có thể thay đổi vai trò hoặc hết hạn ủy quyền qua đêm. Lệnh chờ duyệt phải kiểm tra quyền tại thời điểm phê duyệt thực tế, không chỉ dựa trên quyền lúc tạo lệnh. Nếu người duyệt không còn quyền, chuyển yêu cầu sang người có thẩm quyền khác theo ma trận.

## 12. Lệnh định kỳ và lịch giao dịch ngày mới

Lệnh định kỳ, trả lương, thu nợ tự động và thanh toán hóa đơn có thể đến ngày chạy khi mở ngày. Cần phân biệt mẫu/lịch với lệnh cụ thể.

- Mẫu định kỳ chứa tài khoản nguồn, người thụ hưởng, số tiền/công thức, lịch, ngày hiệu lực và giới hạn.
- Mỗi lần chạy tạo lệnh riêng có mã, ngày thực hiện, trạng thái và phê duyệt theo chính sách.
- Lệnh con đã tạo hoặc đã duyệt hôm trước không tự thay đổi theo mẫu mới nếu không có quy tắc cập nhật.
- Nếu ngày chạy rơi vào ngày nghỉ, áp dụng quy tắc ngày làm việc kế tiếp hoặc ngày trước đó đã thỏa thuận.
- Nếu số dư không đủ, xử lý theo chính sách: bỏ qua, chờ bổ sung, thử lại theo lịch hoặc yêu cầu xác nhận; không tự chia nhỏ nếu chưa được phép.

Khi một lệnh định kỳ bị timeout sau khi ghi Nợ, lần chạy lại phải tra cứu mã lệnh con gốc. Không tạo một lệnh mới với mã khác chỉ vì bộ lập lịch không nhận được phản hồi.

## 13. Quy trình nghiệp vụ mở ngày mới

Một quy trình mở ngày có thể gồm các bước sau. Trình tự thực tế phải phù hợp với hệ thống kế toán, thanh toán và lịch nghiệp vụ của ngân hàng.

1. **Xác nhận ngày trước đã đóng:** kiểm tra trạng thái chốt sổ, batch ghi sổ, số dư và danh sách ngoại lệ còn mở.
2. **Xác định ngày nghiệp vụ mới:** áp dụng lịch làm việc, múi giờ, ngày nghỉ và giờ cắt của từng hệ thống/sản phẩm.
3. **Chuyển số dư đầu ngày:** mang số dư cuối ngày trước của sổ chi tiết và GL sang ngày mới theo đúng đồng tiền/phạm vi.
4. **Mang khoản giữ và phong tỏa:** kiểm tra hiệu lực, số tiền còn giữ, khoản đã tiêu thụ, lệnh đã hủy và thời hạn.
5. **Mang trạng thái thanh toán pending:** giữ nguyên mã lệnh, mã clearing, số tiền đã ghi Nợ và phần còn chờ.
6. **Mang khoản chưa phân bổ/suspense:** giữ nguyên số tiền, nguyên nhân, tuổi tồn, người xử lý và SLA.
7. **Xác định nghĩa vụ đến hạn:** khoản vay, tiền gửi đáo hạn, lãi/phí, lịch thu nợ và lệnh định kỳ.
8. **Tính lại hạn mức và quyền:** reset đúng bộ đếm theo ngày; duy trì hạn mức cuốn chiếu; kiểm tra quyền và ủy quyền còn hiệu lực.
9. **Chạy kiểm soát số dư:** tính số dư khả dụng từ số dư ghi sổ và các khoản hạn chế hợp lệ; xác nhận sổ chi tiết/GL đầu ngày khớp.
10. **Rà soát ngoại lệ trọng yếu:** giao dịch ghi Nợ chưa rõ, chênh lệch GL, suspense quá hạn, hold không có căn cứ hoặc lệnh đã hết hạn.
11. **Cho phép mở kênh theo điều kiện:** chỉ mở các nghiệp vụ cần thiết khi kiểm soát bắt buộc đạt hoặc có phê duyệt ngoại lệ theo thẩm quyền.
12. **Ghi nhận nhật ký mở ngày:** lưu ngày nghiệp vụ, thời điểm, người/đơn vị chịu trách nhiệm, kết quả và các ngoại lệ được chấp nhận.

Mở ngày có thể được thực hiện theo từng hệ thống hoặc từng loại nghiệp vụ. Nếu một kênh thanh toán chưa sẵn sàng, ngân hàng phải xác định rõ kênh nào được mở và kênh nào tiếp tục hạn chế; không công bố toàn bộ ngày đã sẵn sàng khi các kiểm soát trọng yếu chưa đạt.

## 14. Đối soát đầu ngày

Đối soát đầu ngày xác nhận các số dư và khoản tồn được chuyển đúng từ ngày trước.

### 14.1. Đối soát số dư

- Số dư cuối ngày trước bằng số dư đầu ngày mới của từng tài khoản/sản phẩm/đồng tiền.
- Tổng sổ chi tiết khớp tài khoản kiểm soát GL.
- Dư nợ gốc, lãi phải thu, lãi phải trả và phí phải thu được tách riêng.
- Số dư tài khoản clearing/suspense chuyển đúng theo trạng thái.
- Số dư nguyên tệ không bị cộng nhầm với số quy đổi báo cáo.

### 14.2. Đối soát khoản giữ

- Tổng hold theo từng tài khoản khớp sổ quản lý hold.
- Hold đã tiêu thụ không còn giảm khả dụng thêm.
- Hold hết hạn/hủy được giải phóng theo đúng sự kiện.
- Hold còn hiệu lực có mã lệnh/căn cứ và ngày hết hạn.
- Số dư khả dụng đầu ngày khớp số dư ghi sổ trừ các khoản giữ/phong tỏa hợp lệ.

### 14.3. Đối soát lệnh thanh toán

- Lệnh đã ghi Nợ hôm trước không bị ghi Nợ lại.
- Lệnh chưa ghi Nợ không bị đánh dấu đã thanh toán.
- Lệnh đã gửi nhưng chưa có phản hồi cuối giữ nguyên mã tham chiếu.
- Lệnh hoàn/đảo được liên kết với lệnh gốc.
- Lệnh bị hủy trước thực hiện không còn chiếm hold/hạn mức trái chính sách.

### 14.4. Đối soát khoản đến và suspense

- Tiền đã nhận nhưng chưa phân bổ có số dư và mã tham chiếu.
- Tiền đã phân bổ không còn nằm trong suspense.
- Khoản chờ không bị ghi nhận thành thu nhập/chi phí do chuyển ngày.
- Tuổi tồn tăng đúng một ngày nghiệp vụ hoặc theo lịch làm việc áp dụng.
- Break quá SLA được chuyển cấp và có người chịu trách nhiệm.

## 15. Phân biệt retry với hai giao dịch hợp lệ khi mở ngày

Giao dịch có thể được gửi lại sau khi ngày mới mở vì ứng dụng, bộ lập lịch hoặc hệ thống thanh toán không nhận được phản hồi. Cần phân biệt retry cùng chỉ thị với một lệnh mới được khách hàng xác nhận riêng.

**Retry cùng lệnh:** cùng mã yêu cầu gốc/idempotency key, cùng tài khoản nguồn, người nhận, số tiền, đồng tiền và nội dung đã xác nhận. Lần gửi lại phải truy vấn trạng thái lệnh cũ; không ghi Nợ, thu phí, giữ tiền hoặc tạo bút toán clearing lần hai.

**Hai lệnh hợp lệ:** hai chỉ thị riêng, mỗi lệnh có mã riêng và được khách hàng xác nhận độc lập. Cùng một tài khoản có thể bị ghi Nợ hai lần nếu cả hai lệnh đều hợp lệ, số dư khả dụng và hạn mức đủ.

| Dấu hiệu | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại | Hai chỉ thị xác nhận riêng |
| Trạng thái ngày trước | Có thể đã ghi Nợ/đang pending | Mỗi lệnh có vòng đời riêng |
| Tác động số dư | Một lần cho lệnh gốc | Mỗi lệnh một lần |
| Phí | Một lần theo lệnh gốc | Theo từng lệnh nếu biểu phí quy định |
| Đối soát | Nối lần gửi lại về mã gốc | Đối chiếu từng mã lệnh |

Ví dụ ngày 15/12, khách hàng gửi lệnh A chuyển 20 triệu VND. Ngân hàng đã ghi Nợ nhưng ứng dụng timeout. Ngày 16/12 khách hàng bấm gửi lại cùng mã A: ngân hàng phải trả trạng thái lệnh A, không ghi Nợ thêm 20 triệu. Nếu khách hàng chủ động lập lệnh B chuyển thêm 20 triệu với mã mới và xác nhận riêng, lệnh B là giao dịch độc lập nếu đủ số dư/hạn mức.

Không coi lệnh cùng người nhận và cùng số tiền là retry chỉ vì chúng gần nhau về thời gian. Cũng không coi thông điệp gửi lại qua kênh khác là một chỉ thị mới nếu nó cùng xuất phát từ lệnh gốc.

## 16. Timeout và giao dịch chưa rõ kết quả qua ngày

Timeout có thể xảy ra trước ghi Nợ, sau ghi Nợ, sau khi gửi clearing hoặc sau khi ngân hàng nhận đã ghi Có nhưng phản hồi chưa về. Khi mở ngày mới, không được xóa trạng thái cũ hoặc tạo lệnh thay thế khi chưa tra cứu.

Thông tin cần tra cứu:

- Mã lệnh và mã yêu cầu gốc.
- Ngày nghiệp vụ/ngày hạch toán của lệnh.
- Tài khoản nguồn, tài khoản đích, số tiền và đồng tiền.
- Trạng thái hold và số dư khả dụng trước/sau.
- Mã bút toán sổ chi tiết và GL.
- Mã tham chiếu clearing/settlement.
- Sao kê tài khoản thanh toán/dự trữ/nostro.
- Phản hồi ngân hàng nhận.
- Trạng thái hoàn/đảo và mã giao dịch liên quan.
- Lịch sử retry và người xử lý.

### 16.1. Quy tắc theo trạng thái

| Trạng thái cuối ngày trước | Cách mang sang ngày mới |
|---|---|
| Chưa ghi Nợ, chưa gửi | Tiếp tục theo trạng thái duyệt/hạn hiệu lực; không tự thực hiện nếu thiếu điều kiện |
| Đã ghi Nợ, clearing pending | Giữ khoản phải trả/clearing và mã gốc; không ghi Nợ lại |
| Đã gửi, chưa có phản hồi cuối | Tra cứu trạng thái tại hệ thống thanh toán; không tạo lệnh mới |
| Đã quyết toán thành công | Giữ trạng thái thành công; không chạy lại |
| Đã bị từ chối trước ghi Nợ | Giữ trạng thái thất bại; giải phóng hold nếu còn |
| Đã ghi Nợ, tiền hoàn đang về | Theo dõi chân hoàn; chưa ghi Có khách hàng trước khi có căn cứ |
| Đã hoàn tiền và ghi Có lại | Kết thúc lệnh gốc; lần thanh toán mới phải có chỉ thị mới |

### 16.2. Tuổi tồn và chuyển cấp

Khoản pending cần có tuổi tồn theo ngày nghiệp vụ, SLA theo kênh và cấp chịu trách nhiệm. Ví dụ giao dịch clearing nội địa có SLA trong ngày làm việc, trong khi thanh toán quốc tế có thể có thời gian tra soát dài hơn. Không áp dụng một ngưỡng chung cho mọi loại giao dịch.

Khi vượt SLA, chuyển cấp cho bộ phận thanh toán/đối soát và thông báo khách hàng theo chính sách. Mở ngày mới không làm tuổi tồn trở về 0.

## 17. Các ngoại lệ nghiệp vụ khi mở ngày

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Số dư đầu ngày khác số dư cuối ngày trước | Sai carry-forward hoặc bút toán chốt thiếu | Đối chiếu từng tài khoản, đồng tiền, ngày hạch toán và bút toán điều chỉnh |
| GL không khớp tổng sổ chi tiết | Sai batch hoặc mapping | Tìm mã batch/bút toán thiếu, không tự cân bằng |
| Hold hôm trước còn nhưng lệnh đã ghi Nợ | Giảm khả dụng hai lần | Đối chiếu bút toán với hold, tiêu thụ/giải phóng phần đã ghi Nợ |
| Hold hết hạn nhưng vẫn tồn | Chặn tiền khách hàng sai | Xác minh điều kiện hết hạn và giải phóng theo quy trình |
| Lệnh đã ghi Nợ nhưng clearing pending | Ghi Nợ trùng ngày mới | Giữ khoản phải trả và truy vấn mã clearing gốc |
| Lệnh chưa ghi Nợ bị đánh dấu thành công | Báo sai trạng thái cho khách hàng | Kiểm tra bút toán và xác nhận ngân hàng nhận |
| Tiền đến chưa phân bổ | Ghi Có sai khách hàng | Giữ suspense/phải trả chưa xác định và xác minh người nhận |
| Khoản suspense bị reset khi chuyển ngày | Mất tuổi tồn và trách nhiệm xử lý | Mang mã, tuổi tồn, người xử lý và SLA sang ngày mới |
| Khoản vay đến hạn rơi vào ngày nghỉ | Thu nợ/quá hạn sai ngày | Áp dụng lịch và điều khoản sản phẩm |
| Lãi ngày trước bị tính lại | Ghi nhận lãi trùng | Kiểm tra kỳ tính lãi, ngày giá trị và batch dự thu |
| Tiền gửi đáo hạn bị tất toán hai lần | Trả trùng gốc/lãi | Tra cứu mã khoản tiền gửi và sự kiện đáo hạn đã xử lý |
| Hạn mức ngày không reset | Chặn giao dịch ngày mới sai | Kiểm tra ngày nghiệp vụ và bộ đếm theo ngày |
| Hạn mức cuốn chiếu bị reset | Cho vượt hạn mức | Giữ cửa sổ tính 7/30 ngày theo quy tắc |
| Người duyệt hết ủy quyền | Duyệt lệnh trái thẩm quyền | Kiểm tra quyền tại thời điểm phê duyệt ngày mới |
| Lệnh định kỳ chạy lại sau timeout | Trừ tiền hai lần | Tra cứu mã lệnh con gốc trước khi chạy lại |
| Ngày mới mở nhưng một hệ thống chưa chốt ngày cũ | Lệch ngày và sai báo cáo | Chỉ mở nghiệp vụ phụ thuộc khi điều kiện chốt liên quan đạt |

## 18. Yêu cầu khi tải cao

Đầu ngày thường có nhiều hoạt động đồng thời: khách hàng truy vấn số dư, lệnh định kỳ chạy, thu nợ tự động, giao dịch chuyển tiền qua đêm được xử lý tiếp và nhân viên vận hành rà soát ngoại lệ. Ngân hàng phải đáp ứng độ trễ mà vẫn giữ đúng số dư và trạng thái.

- **Độ trễ mở ngày:** đo thời gian từ khi bắt đầu mở ngày đến khi số dư đầu ngày, hold, hạn mức và trạng thái pending sẵn sàng cho từng kênh; theo dõi SLA, p95 và p99.
- **Tính đúng carry-forward:** số dư cuối ngày trước khớp số dư đầu ngày mới theo từng sổ/tài khoản/đồng tiền; không mất hoặc nhân đôi giao dịch.
- **Tính đúng số dư khả dụng:** tính từ số dư đã ghi sổ trừ hold/phong tỏa còn hiệu lực; hold đã tiêu thụ không bị tính lại.
- **Không ghi sổ trùng:** batch mở ngày hoặc batch giao dịch gửi lại phải dùng mã gốc; cùng chỉ thị chỉ tạo một tác động tài chính.
- **Xử lý đồng thời:** nhiều lệnh đầu ngày phải kiểm tra số dư sau các hold và lệnh đã chấp nhận; không dùng số dư cũ để cho phép trừ vượt.
- **Hạn mức:** reset bộ đếm theo ngày nghiệp vụ đúng một lần; duy trì hạn mức cuốn chiếu và hạn mức đang bị chiếm bởi lệnh pending theo chính sách.
- **Pending qua ngày:** theo dõi tuổi tồn, SLA, mã clearing, người xử lý và kết quả cuối; không xóa hàng đợi khi mở ngày.
- **Đối soát đầu ngày:** phát hiện sớm chênh lệch subledger-GL, hold, clearing, suspense và số dư nguyên tệ.
- **Lệnh định kỳ:** không chạy trùng khi scheduler retry; mỗi lần thực hiện có mã lệnh con riêng và liên kết mẫu.
- **Khả năng phục vụ:** nếu một kênh chưa đạt điều kiện, giới hạn đúng kênh/loại giao dịch bị ảnh hưởng; không làm sai số dư để đáp ứng chỉ tiêu thời gian.

SLA cần tách thời gian mở sổ chi tiết, mở GL, nạp hold, tính số dư khả dụng, cập nhật hạn mức, xử lý lệnh định kỳ và đối soát pending. Chỉ số “ngày đã mở” không đủ nếu số dư hoặc các khoản giữ chưa sẵn sàng cho giao dịch.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Chức năng mở ngày mới với các khoản tồn từ ngày trước được nghiệm thu khi đáp ứng:

1. **Đúng ngày nghiệp vụ:** ngày mới được xác định theo lịch làm việc, múi giờ và giờ cắt của sản phẩm/kênh.
2. **Đúng ngày hạch toán/ngày giá trị:** hai mốc được lưu riêng và áp dụng đúng quy tắc.
3. **Carry-forward số dư:** số dư cuối ngày trước bằng số dư đầu ngày mới cho cùng tài khoản, đồng tiền và phạm vi.
4. **Khớp subledger-GL:** tổng sổ chi tiết và tài khoản kiểm soát đầu ngày khớp hoặc có break được phân loại/ủy quyền xử lý.
5. **Tách available/booked:** số dư khả dụng không bị dùng thay cho số dư ghi sổ.
6. **Hold còn hiệu lực:** khoản giữ hợp lệ được mang sang và làm giảm khả dụng đúng số tiền còn lại.
7. **Hold đã tiêu thụ:** phần đã ghi Nợ không tiếp tục giảm khả dụng lần nữa.
8. **Phong tỏa:** hạn chế có căn cứ và còn hiệu lực tiếp tục được áp dụng; giải tỏa có sự kiện/bằng chứng.
9. **Lệnh chờ duyệt:** không ghi Nợ khi chưa đủ quyền/phê duyệt.
10. **Lệnh đã duyệt chưa thực hiện:** kiểm tra lại hiệu lực, số dư, hạn mức và giờ cắt trước khi ghi Nợ.
11. **Lệnh đã ghi Nợ:** không bị ghi Nợ lại khi chuyển ngày; khoản clearing tiếp tục được theo dõi.
12. **Lệnh đã quyết toán:** không được chạy lại hoặc ghi nhận thêm lần nữa.
13. **Lệnh thất bại/hoàn:** chỉ giải phóng hold/ghi Có khách hàng theo trạng thái và bằng chứng hoàn hợp lệ.
14. **Tiền đến chưa phân bổ:** được theo dõi bằng khoản chưa phân bổ/suspense, không tự gán cho khách hàng.
15. **Khoản suspense:** mã, số tiền, tuổi tồn, người xử lý và SLA được mang sang ngày mới.
16. **Khoản vay:** dư nợ gốc, lãi phải thu, phí và nghĩa vụ đến hạn được chuyển đúng; lãi ngày trước không tính trùng.
17. **Tiền gửi đáo hạn:** thực hiện đúng chỉ thị tất toán/tái tục, không trả gốc/lãi hai lần.
18. **Hạn mức ngày:** reset đúng một lần theo ngày nghiệp vụ và múi giờ quy định.
19. **Hạn mức cuốn chiếu:** không reset nhầm khi mở ngày; giao dịch trong cửa sổ vẫn được tính.
20. **Quyền phê duyệt:** kiểm tra hiệu lực người duyệt/ủy quyền tại thời điểm duyệt.
21. **Lệnh định kỳ:** mỗi kỳ tạo đúng một lệnh con; retry không tạo lệnh thanh toán trùng.
22. **Retry an toàn:** cùng mã yêu cầu gốc chỉ tạo một lần giữ tiền, ghi Nợ, thu phí và thanh toán.
23. **Hai lệnh độc lập:** hai chỉ thị riêng có thể cùng trừ một tài khoản nếu đủ số dư/hạn mức; mỗi lệnh có mã và bút toán riêng.
24. **Timeout:** tra cứu mã gốc, sổ chi tiết, GL, clearing, sao kê và tài khoản trung gian trước khi gửi lại/hoàn tiền.
25. **Đối soát đầu ngày:** có báo cáo số dư đầu, hold, pending, suspense, hạn mức và các break.
26. **SLA tải cao:** đo p95/p99 cho mở ngày, cập nhật số dư, hold, hạn mức và đối soát; không mất/nhân đôi giao dịch.
27. **Nhật ký mở ngày:** lưu ngày nghiệp vụ, thời điểm, người thực hiện, kết quả kiểm soát và ngoại lệ được chấp nhận.

## 20. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Cuối ngày 15/12, tài khoản có số dư sổ cái 500 triệu VND và hold 30 triệu cho lệnh đã duyệt nhưng chưa ghi Nợ. Xác định số dư đầu ngày 16/12 và số dư khả dụng nếu hold còn hiệu lực.
2. Ngày 15/12, ngân hàng đã ghi Nợ khách hàng 40 triệu và ghi Có khoản phải trả clearing. Clearing chưa phản hồi khi mở ngày 16/12. Nêu số dư nào đã thay đổi, khoản nào phải mang sang và bút toán nào chưa được ghi lại.
3. Ngân hàng nhận 25 triệu VND nhưng chưa xác định được người thụ hưởng. Nêu cách ghi nhận, cách mang sang ngày mới và điều kiện để ghi Có tài khoản khách hàng.
4. Khoản vay có dư nợ gốc 800 triệu và lãi phải thu cuối ngày trước 4 triệu. Ngày mới phát sinh thêm 200.000 đồng lãi, chưa thu nợ. Tính lãi phải thu cuối ngày mới và giải thích vì sao không tính lại lãi ngày trước.
5. Người dùng có hạn mức 500 triệu/ngày đã sử dụng 450 triệu ngày trước và hạn mức 7 ngày cuốn chiếu. Nêu bộ đếm nào có thể reset khi mở ngày mới và bộ đếm nào phải tiếp tục tính.
6. Một lệnh định kỳ đã ghi Nợ ngày trước nhưng bộ lập lịch timeout. Ngày mới bộ lập lịch chạy lại. Nêu cách phân biệt retry cùng lệnh với một kỳ thanh toán mới.

Khi giải, cần nêu ngày nghiệp vụ, ngày hạch toán, ngày giá trị, số dư sổ cái, số dư khả dụng, hold, trạng thái lệnh, mã tham chiếu, tài khoản clearing/suspense, hạn mức và bút toán. Không cộng dồn dữ kiện giữa các tình huống và không coi mở ngày là lý do ghi nhận lại giao dịch hôm trước.

## 21. Kết luận

Mở ngày mới phải chuyển tiếp số dư đã ghi sổ và các nghĩa vụ còn hiệu lực từ ngày trước. Số dư cuối ngày trước là cơ sở của số dư đầu ngày mới; hold và phong tỏa tiếp tục ảnh hưởng số dư khả dụng theo căn cứ; giao dịch pending giữ nguyên mã và trạng thái, còn khoản clearing/suspense phải có người xử lý và SLA.

Ngân hàng cần phân biệt ngày nghiệp vụ, ngày hạch toán và ngày giá trị; xử lý đúng khoản vay đến hạn, tiền gửi đáo hạn, lãi/phí và hạn mức. Hạn mức theo ngày có thể reset theo ngày nghiệp vụ, nhưng hạn mức cuốn chiếu không được reset nhầm. Quyền người duyệt phải còn hiệu lực tại thời điểm phê duyệt.

Khi tải cao hoặc timeout qua ngày, phải tra cứu mã giao dịch gốc, bút toán, hold, clearing và sao kê trước khi retry. Một lệnh gửi lại chỉ được tạo một tác động tài chính; hai chỉ thị hợp lệ riêng vẫn phải được ghi nhận riêng nếu đáp ứng số dư và hạn mức. Mở ngày chỉ được coi là đạt khi số dư đầu ngày, khoản giữ, pending, hạn mức và các kiểm soát đối soát đã sẵn sàng theo phạm vi cho phép.
