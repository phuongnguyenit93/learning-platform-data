# Thực hành xác định người được ký cho bộ hồ sơ rút tiền

Khi nhận một bộ hồ sơ rút tiền của khách hàng tổ chức, ngân hàng phải xác định đúng **ai có quyền ra lệnh, ai phải ký cùng, ai chỉ được nộp hồ sơ và ai được nhận tiền**. Những vai trò này có thể thuộc về các cá nhân khác nhau. Chức danh giám đốc, kế toán trưởng hoặc người mang hồ sơ đến quầy không tự động chứng minh người đó có quyền ký lệnh rút tiền.

Việc xác định người ký phải dựa trên hồ sơ pháp lý, điều lệ, nghị quyết hoặc quyết định có thẩm quyền, giấy ủy quyền và mẫu chữ ký đã đăng ký với ngân hàng. Quyền phải được kiểm tra theo đúng tài khoản, loại giao dịch, hạn mức, cách ký và thời điểm hiệu lực. Một bộ hồ sơ đủ chữ ký vẫn chưa đủ điều kiện chi tiền nếu tài khoản không có số dư khả dụng hoặc đang có khoản hạn chế liên quan.

Bài thực hành dưới đây dùng một tình huống giả định để phân tích bộ hồ sơ rút tiền mặt của doanh nghiệp. Các cá nhân, số tiền và ngưỡng phê duyệt chỉ là dữ liệu học tập, không phải quy định pháp luật hoặc hạn mức mặc định của ngân hàng.

## 1. Phân biệt người lập, người ký và người nhận tiền

Một bộ hồ sơ rút tiền có thể có nhiều người tham gia, nhưng mỗi người thực hiện một vai trò riêng:

| Vai trò | Công việc | Có tạo thẩm quyền ký lệnh rút tiền không? |
|---|---|---|
| Người lập yêu cầu | Chuẩn bị phiếu rút tiền, điền số tiền, tài khoản, mục đích và thông tin người nhận | Không, trừ khi người này đồng thời được đăng ký là người ký. |
| Người nộp hồ sơ | Giao chứng từ cho ngân hàng, bổ sung tài liệu và nhận thông báo xử lý | Không tự động có quyền ký hoặc thay đổi lệnh. |
| Người đại diện theo pháp luật | Đại diện tổ chức trong phạm vi pháp luật, điều lệ và hồ sơ đã xác minh | Chỉ được ký giao dịch ngân hàng khi phạm vi đại diện và đăng ký tại ngân hàng cho phép. |
| Người được ủy quyền | Thực hiện hành động cụ thể theo văn bản ủy quyền còn hiệu lực | Có thể ký nếu nội dung ủy quyền bao phủ đúng giao dịch và được ngân hàng chấp nhận. |
| Người ký giao dịch | Xác nhận lệnh theo mẫu chữ ký và ma trận thẩm quyền đã đăng ký | Có, trong đúng phạm vi tài khoản, loại giao dịch, hạn mức và cách ký. |
| Người nhận tiền | Trực tiếp nhận tiền mặt và ký xác nhận nhận tiền | Không. Quyền nhận tiền không đồng nghĩa quyền lập hoặc ký lệnh rút. |
| Người kiểm soát/phê duyệt nội bộ | Kiểm tra hoặc phê duyệt theo quy chế nội bộ của doanh nghiệp | Chỉ có quyền ký với ngân hàng nếu hồ sơ đăng ký và quy tắc ký xác lập quyền đó. |

Một cá nhân có thể đồng thời là người đại diện, người ký và người lập lệnh. Tuy nhiên, ngân hàng phải xác minh từng quyền theo căn cứ riêng. Ngược lại, người nhận tiền có thể không phải là nhân viên có quyền giao dịch trên tài khoản; người này chỉ được nhận đúng khoản tiền đã được phê duyệt và phải xuất trình giấy tờ theo quy trình.

## 2. Bộ hồ sơ dùng để xác định thẩm quyền

### 2.1. Hồ sơ pháp lý và đăng ký quyền tại ngân hàng

Để xác định người ký, cần đối chiếu các nhóm tài liệu phù hợp với loại hình tổ chức và quy định áp dụng:

| Tài liệu | Nội dung cần kiểm tra | Ý nghĩa đối với lệnh rút tiền |
|---|---|---|
| Hồ sơ định danh tổ chức | Tên pháp lý, mã đăng ký, tình trạng hoạt động, người đại diện | Xác nhận đúng khách hàng sở hữu tài khoản. |
| Điều lệ/quy chế quản trị | Cơ quan có quyền quyết định, nguyên tắc đại diện và giới hạn thẩm quyền | Xác định cơ chế phê duyệt nội bộ cần có. |
| Nghị quyết/quyết định | Người được bổ nhiệm, người được giao quyền, giới hạn và thời hạn | Là căn cứ tổ chức xác lập hoặc thay đổi thẩm quyền. |
| Giấy ủy quyền | Bên ủy quyền, bên nhận ủy quyền, hành động, phạm vi, thời hạn và quyền ủy quyền lại | Xác định quyền ký thay có bao phủ việc rút tiền không. |
| Hồ sơ đăng ký người ký tại ngân hàng | Danh sách người ký, tài khoản áp dụng, hạn mức, cách ký, ngày hiệu lực | Là căn cứ vận hành để kiểm tra chữ ký trên lệnh. |
| Mẫu chữ ký/chữ ký điện tử | Mẫu đã xác minh, trạng thái hiệu lực và phương thức xác thực | Đối chiếu chữ ký trên bộ hồ sơ với người được đăng ký. |
| Hồ sơ người nhận tiền | Họ tên, giấy tờ định danh, giấy giới thiệu/ủy quyền nhận tiền nếu cần | Xác nhận đúng người được phép nhận tiền mặt. |

Không kết luận quyền ký chỉ từ danh thiếp, chức danh in trên giấy giới thiệu, email hoặc lời xác nhận qua điện thoại. Nếu tài liệu pháp lý và hồ sơ đăng ký tại ngân hàng mâu thuẫn, phải xác minh và cập nhật theo quy trình; không tự chọn tài liệu thuận tiện để cho phép giao dịch.

### 2.2. Những trường dữ liệu phải khớp

Trước khi kết luận một người có quyền ký, cần kiểm tra:

- Đúng pháp nhân và đúng mã khách hàng.
- Đúng tài khoản và loại tiền được áp dụng.
- Đúng loại giao dịch: rút tiền mặt, chuyển khoản, tất toán tiền gửi hay giao dịch khác.
- Đúng hạn mức theo từng người và theo nhóm chữ ký.
- Đúng cách ký: một người ký, hai người ký đồng thời hoặc ký theo ngưỡng.
- Đúng thời hạn ủy quyền và ngày hiệu lực của quyết định.
- Quyền chưa bị thu hồi, đình chỉ hoặc thay thế.
- Mẫu chữ ký và phương thức xác thực còn hiệu lực.

Quyền ký trên tài khoản thanh toán không tự động mở rộng sang tài khoản tiền gửi có kỳ hạn, tài khoản vay, tài khoản ký quỹ hoặc tài khoản của pháp nhân khác trong cùng tập đoàn. Cần kiểm tra đúng phạm vi được đăng ký.

## 3. Tình huống thực hành: Công ty Sao Mai rút tiền mặt

### 3.1. Hồ sơ khách hàng và số dư tài khoản

Công ty TNHH Sao Mai có tài khoản thanh toán VND tại ngân hàng. Bộ hồ sơ khách hàng và đăng ký người ký đã được tiếp nhận trước đó. Tại thời điểm nhận yêu cầu rút tiền, thông tin tài khoản như sau:

| Chỉ tiêu | Số tiền/trạng thái |
|---|---:|
| Số dư sổ cái | 1.850.000.000 đồng |
| Khoản giữ cho nghĩa vụ bảo đảm đã đăng ký | 150.000.000 đồng |
| Khoản dành tiền cho một lệnh thanh toán đang chờ | 200.000.000 đồng |
| Số dư khả dụng | 1.500.000.000 đồng |
| Hạn mức thấu chi | Không có |

Hai khoản 150 triệu đồng và 200 triệu đồng là các khoản độc lập, không chồng lấn. Số dư khả dụng được xác định:

\[
1.850.000.000-150.000.000-200.000.000=1.500.000.000\text{ đồng}
\]

Số dư sổ cái phản ánh các bút toán đã ghi nhận. Khoản giữ và khoản dành tiền làm giảm khả năng sử dụng tiền nhưng chưa phải là khoản ghi nợ cuối cùng trong tình huống này.

### 3.2. Ma trận thẩm quyền đã đăng ký

Hồ sơ đăng ký tại ngân hàng có quyết định nội bộ hợp lệ và được ngân hàng chấp nhận, với ma trận giả định sau:

| Cá nhân | Chức danh/vai trò | Quyền đã đăng ký |
|---|---|---|
| Bà Lan (A) | Tổng giám đốc, người đại diện theo pháp luật | Được ký một mình lệnh rút tiền đến 300 triệu đồng/giao dịch. |
| Ông Minh (B) | Giám đốc tài chính, người ký được đăng ký | Được ký một mình lệnh rút tiền đến 300 triệu đồng/giao dịch. |
| A và B | Hai người ký | Phải cùng ký một lệnh có giá trị trên 300 triệu đến 1 tỷ đồng. |
| A và B cùng với nghị quyết riêng | Cấp phê duyệt giao dịch lớn | Lệnh trên 1 tỷ đồng cần nghị quyết/quyết định riêng theo hồ sơ và vẫn phải có chữ ký A+B. |
| Bà Hoa (C) | Kế toán trưởng, người lập hồ sơ | Được chuẩn bị và nộp chứng từ; không có quyền ký lệnh rút tiền theo hồ sơ đăng ký. |
| Anh Nam (D) | Nhân viên được chỉ định nhận tiền | Chỉ được nhận tiền khi có tên trên lệnh và giấy ủy quyền/giới thiệu nhận tiền hợp lệ; không có quyền ký lệnh. |

Các điều kiện bổ sung của hồ sơ giả định:

- Mẫu chữ ký của A và B đã được xác minh, còn hiệu lực và áp dụng cho đúng tài khoản VND.
- Quyết định bổ nhiệm/ủy quyền của A và B có hiệu lực tại ngày lập lệnh; ngân hàng chưa nhận thông báo thu hồi.
- Quy tắc trên áp dụng cho rút tiền mặt tại quầy, không mặc nhiên áp dụng cho giao dịch vay vốn, thế chấp hoặc tài khoản khác.
- D chỉ được nhận khoản tiền được ghi rõ trên chứng từ; việc D được nhận tiền không thay thế chữ ký A+B.
- Không có văn bản phong tỏa hoặc hạn chế bổ sung ảnh hưởng đến số tiền rút trong tình huống ban đầu.

### 3.3. Yêu cầu rút tiền

Công ty nộp phiếu rút tiền mặt với các thông tin:

| Trường thông tin | Giá trị |
|---|---|
| Khách hàng | Công ty TNHH Sao Mai |
| Tài khoản nguồn | Tài khoản thanh toán VND đã nêu trong hồ sơ |
| Số tiền | 780.000.000 đồng |
| Bằng chữ | Bảy trăm tám mươi triệu đồng |
| Mục đích | Chi trả các khoản chi hoạt động theo chứng từ nội bộ |
| Người lập/nộp hồ sơ | Bà Hoa (C) |
| Người ký | Bà Lan (A) và ông Minh (B) |
| Người nhận tiền mặt | Anh Nam (D) |
| Ngày yêu cầu | Nằm trong thời hạn hiệu lực của hồ sơ đăng ký |

Giả định phiếu rút tiền đã được A và B ký đúng mẫu trên cùng một phiên bản chứng từ; thông tin số tiền bằng số và bằng chữ khớp nhau; D có giấy tờ định danh trùng với thông tin người nhận và giấy giới thiệu/ủy quyền nhận tiền hợp lệ theo yêu cầu của ngân hàng.

## 4. Cách xác định người được ký trong tình huống

### 4.1. So sánh số tiền với ma trận thẩm quyền

Số tiền yêu cầu là 780 triệu đồng. Khoản này:

- Lớn hơn hạn mức 300 triệu đồng mà A được ký một mình.
- Lớn hơn hạn mức 300 triệu đồng mà B được ký một mình.
- Nằm trong khoảng trên 300 triệu đến 1 tỷ đồng, cần A và B cùng ký.
- Không vượt 1 tỷ đồng nên không cần nghị quyết riêng cho giao dịch lớn theo ma trận giả định.

Do đó, bộ hồ sơ cần chữ ký của cả A và B. Chữ ký của C với vai trò kế toán trưởng/người lập hồ sơ không thay thế được chữ ký của A hoặc B. D là người nhận tiền nên không được tính là người ký phê duyệt lệnh.

### 4.2. Kiểm tra chữ ký trên cùng một lệnh

Hai chữ ký phải xác nhận cùng một nội dung rút tiền. Nếu A ký phiếu 780 triệu đồng nhưng sau đó C sửa thành 980 triệu đồng, chữ ký cũ không còn là phê duyệt cho nội dung mới. Ngân hàng phải yêu cầu chứng từ mới hoặc quy trình sửa đổi có xác nhận lại của những người có thẩm quyền.

Tương tự, nếu một chữ ký nằm trên phiếu rút tiền và chữ ký còn lại nằm trên một giấy rời không xác định rõ mã lệnh, số tiền và tài khoản, ngân hàng không được mặc nhiên ghép hai chữ ký thành một phê duyệt chung. Bằng chứng phê duyệt phải liên kết rõ với cùng lệnh.

### 4.3. Kiểm tra người nhận tiền

D không phải người ký lệnh. Ngân hàng chỉ giao tiền cho D nếu hồ sơ nhận tiền đáp ứng yêu cầu: tên, giấy tờ định danh, giấy giới thiệu/ủy quyền nhận tiền và các thông tin khác khớp với lệnh đã phê duyệt.

Nếu D không xuất trình được giấy tờ hoặc người đến nhận không phải D, ngân hàng dừng bước giao tiền và liên hệ khách hàng theo kênh xác minh đã đăng ký. Không cho phép C hoặc một người khác nhận thay chỉ vì họ là người nộp hồ sơ, trừ khi có căn cứ ủy quyền nhận tiền hợp lệ.

## 5. Quy trình xử lý bộ hồ sơ rút tiền

| Bước | Nội dung kiểm tra | Kết quả cần ghi nhận |
|---|---|---|
| 1. Nhận hồ sơ | Nhận diện khách hàng, tài khoản, số tiền, mục đích và mã yêu cầu | Hồ sơ được gắn với đúng CIF/tài khoản và có mã tham chiếu. |
| 2. Kiểm tra người yêu cầu | Xác định C là người lập/nộp; kiểm tra giấy tờ nếu người nộp cần được xác minh | Không suy ra quyền ký từ việc nộp hồ sơ. |
| 3. Kiểm tra căn cứ thẩm quyền | Đối chiếu điều lệ, nghị quyết, ủy quyền và đăng ký người ký tại ngân hàng | Xác định ma trận ký và hạn mức đang hiệu lực. |
| 4. Đối chiếu chữ ký | So khớp A+B với mẫu chữ ký và kiểm tra cả hai cùng ký đúng một lệnh | Xác nhận đủ chữ ký và nội dung không bị thay đổi sau khi ký. |
| 5. Kiểm tra tài khoản | Kiểm tra trạng thái, số dư, khoản giữ, hạn mức và hạn chế | Xác định giao dịch có thể thực hiện hay cần chờ/từ chối. |
| 6. Dành tiền | Khi hồ sơ được chấp nhận theo quy trình, dành 780 triệu đồng để tránh sử dụng trùng số dư | Số dư khả dụng giảm; số dư sổ cái chưa đổi nếu chưa chi tiền. |
| 7. Chuẩn bị và giao tiền | Kiểm tra người nhận D, giấy tờ và số tiền thực giao | D ký xác nhận nhận đủ tiền; ghi nhận thời điểm giao tiền. |
| 8. Ghi sổ | Ghi nợ tài khoản khách hàng và ghi có tiền mặt quỹ theo nghiệp vụ thực tế | Số dư sổ cái giảm đúng số tiền đã giao; khoản dành tiền được giải phóng tương ứng. |
| 9. Đóng hồ sơ | Lưu chứng từ, chữ ký, biên nhận và trạng thái cuối | Có thể truy nguyên ai yêu cầu, ai ký, ai nhận và bút toán nào được tạo. |

Thời điểm dành tiền và thời điểm ghi nợ cuối cùng phụ thuộc quy trình sản phẩm của ngân hàng. Trong ví dụ này, ngân hàng dành tiền khi lệnh đã được phê duyệt và ghi nợ sổ cái khi tiền thực tế được giao, có xác nhận nhận tiền. Nếu quy trình của ngân hàng ghi nợ ngay khi chấp nhận lệnh, phải dùng mốc đó nhất quán và quy định rõ cách đảo/hoàn khi việc chi tiền không hoàn tất.

## 6. Kết quả số dư và bút toán của giao dịch 780 triệu đồng

### 6.1. Trước khi nhận lệnh

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 1.850.000.000 |
| Khoản giữ hiện hữu | 150.000.000 |
| Khoản dành tiền cho lệnh đang chờ khác | 200.000.000 |
| Số dư khả dụng | 1.500.000.000 |

### 6.2. Sau khi lệnh rút 780 triệu được phê duyệt và dành tiền

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 1.850.000.000 |
| Khoản giữ hiện hữu | 150.000.000 |
| Khoản dành cho lệnh thanh toán khác | 200.000.000 |
| Khoản dành cho lệnh rút tiền | 780.000.000 |
| Số dư khả dụng còn lại | 720.000.000 |

Tính toán:

\[
1.850.000.000-150.000.000-200.000.000-780.000.000=720.000.000
\]

Ở thời điểm này, số dư sổ cái chưa giảm vì ngân hàng mới dành tiền theo giả định quy trình. Số dư khả dụng giảm để ngăn một giao dịch khác sử dụng cùng phần tiền.

### 6.3. Khi giao đủ tiền cho D và ghi sổ

Bút toán khái quát theo góc nhìn ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả Công ty Sao Mai | Tiền mặt tại quỹ | 780.000.000 |

Sau khi ghi sổ và giải phóng khoản dành tiền tương ứng:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái mới | 1.070.000.000 |
| Khoản giữ hiện hữu | 150.000.000 |
| Khoản dành cho lệnh thanh toán khác | 200.000.000 |
| Số dư khả dụng mới | 720.000.000 |

Số dư sổ cái mới là 1.850.000.000 - 780.000.000 = 1.070.000.000 đồng. Số dư khả dụng vẫn là 720.000.000 đồng vì khoản dành tiền rút 780 triệu đã chuyển thành ghi nợ sổ cái; hai trạng thái không được trừ cùng một khoản hai lần.

Nếu giao dịch bị hủy trước khi giao tiền, ngân hàng giải phóng khoản dành 780 triệu đồng theo quy trình; số dư sổ cái vẫn 1.850.000.000 đồng và số dư khả dụng trở lại 1.500.000.000 đồng nếu không có thay đổi khác. Không tạo bút toán ghi nợ rồi ghi có giả tạo chỉ để phản ánh một lệnh chưa chi tiền nếu quy trình chỉ mới dành tiền ngoài sổ cái.

## 7. Đánh giá các biến thể của bộ hồ sơ

| Trường hợp | Kết quả xác định thẩm quyền | Xử lý nghiệp vụ |
|---|---|---|
| Phiếu 780 triệu có A và B ký đúng mẫu | Đủ người ký theo ma trận | Tiếp tục kiểm tra số dư, trạng thái và người nhận tiền. |
| Phiếu 780 triệu chỉ có A ký | Thiếu chữ ký B | Không chấp nhận lệnh, không dành tiền và không ghi nợ. |
| Phiếu 250 triệu có A ký | A có quyền ký một mình đến 300 triệu | Có thể tiếp tục nếu mọi điều kiện khác hợp lệ. |
| Phiếu 250 triệu có B ký | B có quyền ký một mình đến 300 triệu | Có thể tiếp tục nếu mọi điều kiện khác hợp lệ. |
| Phiếu 450 triệu chỉ có B ký | Vượt hạn mức ký một mình của B | Yêu cầu A+B cùng ký; không ghi nợ khi chưa đủ chữ ký. |
| Phiếu 1,2 tỷ có A+B ký nhưng thiếu nghị quyết riêng | Thiếu căn cứ cho giao dịch trên 1 tỷ | Yêu cầu nghị quyết/quyết định riêng; chữ ký A+B chưa đủ. |
| Phiếu 780 triệu có A+B, nhưng C sửa số tiền thành 980 triệu sau khi ký | Chữ ký không còn xác nhận nội dung đã sửa | Yêu cầu lập lại hoặc xác nhận lại theo quy trình. |
| C ký thay A vì là kế toán trưởng | Không có quyền ký thay trong hồ sơ | Từ chối chữ ký C; yêu cầu người có thẩm quyền ký. |
| D là người đến nhận tiền nhưng không có tên trên lệnh | Chưa đủ căn cứ giao tiền | Dừng giao tiền và yêu cầu hồ sơ nhận tiền hợp lệ. |
| A bị thu hồi quyền trước ngày lập lệnh nhưng hồ sơ cũ chưa cập nhật | Quyền đang có xung đột, cần xác minh căn cứ và thời điểm | Tạm dừng xử lý; không dùng hồ sơ cũ nếu đã có bằng chứng thu hồi có hiệu lực. |
| A và B ký hợp lệ nhưng số dư khả dụng chỉ còn 700 triệu | Đủ thẩm quyền nhưng không đủ tiền | Từ chối hoặc đề nghị điều chỉnh số tiền theo quy trình; không vượt số dư khả dụng. |
| Tài khoản bị hạn chế ghi nợ | Chữ ký có thể hợp lệ nhưng giao dịch bị hạn chế | Kiểm tra phạm vi hạn chế và căn cứ gỡ; không chi tiền khi lệnh thuộc phạm vi cấm. |

Điểm quan trọng là phải đưa ra hai kết luận riêng: **thẩm quyền ký có hợp lệ không** và **tài khoản có đủ điều kiện chi tiền không**. Một kết luận “đủ chữ ký” không thay thế kiểm tra số dư, phong tỏa, khoản giữ hoặc điều kiện giao dịch.

## 8. Thay đổi và thu hồi quyền ký

Quyền ký có thể thay đổi khi doanh nghiệp bổ nhiệm người mới, miễn nhiệm người cũ, sửa hạn mức, thay đổi quy tắc ký hoặc thu hồi giấy ủy quyền. Khi nhận thông tin thay đổi, ngân hàng cần xác định:

- Tài liệu thay đổi có thẩm quyền và đúng pháp nhân không.
- Ngày ký, ngày phê duyệt và ngày có hiệu lực.
- Quyền nào bị thu hồi, quyền nào được cấp mới và tài khoản nào bị ảnh hưởng.
- Có lệnh đã lập, đã ký một phần, đã đủ chữ ký, đã dành tiền hoặc đã ghi sổ hay không.
- Ai có thẩm quyền phê duyệt cập nhật tại ngân hàng và thời điểm quyền mới có hiệu lực trên kênh giao dịch.

Ví dụ, quyết định thu hồi quyền của A có hiệu lực từ ngày 10 nhưng ngân hàng nhận được ngày 12. Một phiếu rút tiền A ký ngày 9 và B ký ngày 11 cần được xem xét theo điều khoản ủy quyền, quy tắc phê duyệt và hiệu lực của quyết định. Không thể chỉ dựa trên ngày nhân viên nhập thông tin vào hệ thống để kết luận chữ ký hợp lệ hay không.

Khi quyền bị thu hồi, ngân hàng phải ngăn việc dùng quyền đó cho lệnh mới sau thời điểm hiệu lực. Lệnh đã ghi sổ trước đó vẫn giữ lịch sử; nếu có sai phạm hoặc căn cứ xử lý hồi tố, cần quy trình riêng. Không xóa chữ ký hoặc bút toán lịch sử khi cập nhật người ký mới.

## 9. Phân biệt gửi lại cùng một yêu cầu rút tiền với hai yêu cầu độc lập

Khi khách hàng gửi lại hồ sơ do chưa nhận được phản hồi, ngân hàng phải nhận diện cùng một yêu cầu bằng mã tham chiếu và nội dung. Nếu hai phiếu có mã khác nhau và phản ánh hai nhu cầu rút tiền độc lập, mỗi phiếu cần được đánh giá riêng.

### 9.1. Gửi lại cùng một lệnh

Giả sử phiếu R-100 yêu cầu rút 780 triệu đồng, đã được A+B ký và ngân hàng đã dành tiền, nhưng phản hồi đến doanh nghiệp bị mất. Khách hàng gửi lại R-100 với cùng mã, cùng tài khoản và cùng số tiền.

Kết quả đúng:

- Tra cứu hồ sơ R-100 và trả lại trạng thái đã có.
- Không tạo thêm một khoản dành tiền 780 triệu đồng.
- Không giao tiền hai lần cho cùng một yêu cầu.
- Không ghi nợ tài khoản lần thứ hai.
- Nếu lệnh gốc đang chờ chuẩn bị tiền, tiếp tục xử lý cùng hồ sơ và không yêu cầu ký lại trừ khi nội dung hoặc hiệu lực thẩm quyền đã thay đổi.

### 9.2. Hai yêu cầu độc lập

Nếu doanh nghiệp lập R-101 và R-102, mỗi phiếu rút 200 triệu đồng, hai mã khác nhau và hai nhu cầu chi tiền riêng, mỗi lệnh phải được kiểm tra thẩm quyền và số dư riêng. Với ma trận giả định, A hoặc B có thể ký một mình từng lệnh vì mỗi lệnh không vượt 300 triệu đồng. Nếu cả hai lệnh được chấp nhận và số dư khả dụng đủ, tổng số tiền rút là 400 triệu đồng và có hai bộ chứng từ, hai lần giao tiền, hai bút toán riêng.

Không gộp hai lệnh chỉ vì cùng tài khoản và cùng người nhận tiền. Ngược lại, không coi một lệnh bị gửi lại là lệnh độc lập chỉ vì thông điệp đến ngân hàng lần thứ hai.

### 9.3. Hai lệnh độc lập cạnh tranh số dư

Nếu số dư khả dụng là 1,5 tỷ đồng và hai lệnh độc lập lần lượt yêu cầu rút 780 triệu đồng và 800 triệu đồng, tổng nhu cầu là 1,58 tỷ đồng, vượt số dư khả dụng 80 triệu đồng. Dù cả hai bộ hồ sơ đều đủ chữ ký theo hạn mức, ngân hàng không được dành tiền cho cả hai trên cùng số dư ban đầu.

Nếu lệnh 780 triệu được dành tiền trước, số dư khả dụng còn 720 triệu đồng; lệnh 800 triệu không đủ điều kiện về số dư. Nếu lệnh 800 triệu được dành trước, số dư khả dụng còn 700 triệu đồng; lệnh 780 triệu không đủ điều kiện. Kết quả phụ thuộc thứ tự chấp nhận hợp lệ, nhưng tổng số tiền đã dành và đã chi không được vượt số dư khả dụng và hạn mức thấu chi được cấp.

## 10. Ngoại lệ thường gặp khi kiểm tra bộ hồ sơ rút tiền

| Ngoại lệ | Kiểm tra bổ sung | Kết quả mong đợi |
|---|---|---|
| Chữ ký không khớp mẫu | Xác minh lại người ký và mẫu chữ ký đang có hiệu lực | Tạm dừng xử lý, yêu cầu xác thực theo quy trình. |
| Giấy ủy quyền hết hạn | Kiểm tra ngày hiệu lực và điều kiện gia hạn | Không chấp nhận chữ ký dựa trên ủy quyền đã hết hiệu lực. |
| Giấy ủy quyền không nêu quyền rút tiền | Kiểm tra nội dung và phạm vi hành động | Không suy diễn quyền rút tiền từ cụm từ chung chung. |
| Thiếu chữ ký thứ hai | Đối chiếu ma trận ký theo số tiền | Không dành tiền và không ghi nợ. |
| Hai chữ ký trên hai phiên bản phiếu khác nhau | Đối chiếu số tiền, tài khoản và mã lệnh của từng bản | Yêu cầu xác nhận lại trên cùng nội dung. |
| Số tiền bằng số và bằng chữ khác nhau | Xác minh chứng từ gốc và quy tắc xử lý sai lệch | Không tự chọn một giá trị để chi tiền. |
| Người nhận tiền khác người được chỉ định | Xác minh giấy ủy quyền nhận tiền và danh tính | Không giao tiền cho người chưa được chấp thuận. |
| Tài khoản có khoản giữ/phong tỏa | Xác định phần tiền bị hạn chế và căn cứ | Chỉ sử dụng số dư khả dụng hợp lệ; không vượt phạm vi được phép. |
| Quyền ký bị thu hồi nhưng hệ thống chưa đồng bộ | Xác minh ngày hiệu lực và bằng chứng thu hồi | Tạm dừng lệnh liên quan, cập nhật quyền trước khi tiếp tục. |
| Khách hàng gửi lại phiếu do mất phản hồi | Tra cứu mã yêu cầu và trạng thái gốc | Không dành tiền, giao tiền hoặc ghi nợ lần hai. |
| Lệnh vượt hạn mức nhưng có chữ ký đủ số lượng | Kiểm tra cấp phê duyệt bổ sung theo ma trận | Yêu cầu nghị quyết/phê duyệt riêng nếu quy tắc quy định. |
| Tài khoản không đủ số dư khả dụng | Tính lại số dư sau khoản giữ và giao dịch chờ | Từ chối hoặc xử lý số tiền khác theo yêu cầu mới có phê duyệt. |

## 11. Yêu cầu khi xử lý số lượng lớn và tải cao

Khi nhiều chi nhánh hoặc nhiều khách hàng gửi hồ sơ rút tiền đồng thời, ngân hàng phải giữ đúng thẩm quyền và số dư. Không được bỏ qua bước kiểm tra chữ ký để giảm thời gian chờ, cũng không được dành cùng một phần tiền cho hai lệnh khác nhau.

Các yêu cầu nghiệp vụ cần đo lường gồm:

- **Độ trễ:** xác định SLA từ lúc tiếp nhận hồ sơ đến lúc xác minh thẩm quyền, phê duyệt, dành tiền và hoàn tất chi tiền; theo dõi P95/P99 theo kênh và loại giao dịch.
- **Tính đúng thẩm quyền:** mỗi lệnh được đối chiếu với phiên bản ma trận ký có hiệu lực tại thời điểm phê duyệt; chữ ký phải gắn với đúng nội dung lệnh.
- **Tính đúng số dư:** kiểm tra số dư khả dụng sau khi tính các khoản giữ và lệnh đã dành tiền; hai lệnh cạnh tranh không thể sử dụng cùng một phần số dư.
- **Chống xử lý lặp:** cùng mã yêu cầu gửi lại chỉ tạo một lần dành tiền, một lần giao tiền và một lần ghi nợ.
- **Đối soát kết quả chưa rõ:** nếu phản hồi mất sau khi đã dành tiền hoặc đã giao tiền, truy vấn cùng mã gốc và đối chiếu biên nhận, quỹ tiền mặt, sổ cái và trạng thái hồ sơ.
- **Lưu dấu vết:** lưu người lập, người ký, người nhận, thời điểm phê duyệt, thời điểm giao tiền và mã bút toán.

Nếu ngân hàng chưa xác định được việc giao tiền đã hoàn tất hay chưa, hồ sơ phải ở trạng thái chờ xác minh. Không cho phép khách hàng gửi lại bằng mã mới để thử lại, vì có thể dẫn đến giao tiền hoặc ghi nợ hai lần. Đối soát cuối ngày phải chỉ ra các lệnh đã được phê duyệt nhưng chưa chi, đã chi nhưng thiếu xác nhận, hoặc đã ghi nợ nhưng thiếu chứng từ giao tiền.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để kiểm tra việc xác định người ký và xử lý phiếu rút tiền. Hạn mức, thời hạn, loại chứng từ và quy tắc xác minh phải thay bằng hồ sơ và chính sách thực tế của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| SIGN-01 | Phiếu rút 250 triệu đồng chỉ có chữ ký A | Đủ thẩm quyền theo hạn mức A; tiếp tục các kiểm tra còn lại. |
| SIGN-02 | Phiếu rút 250 triệu đồng chỉ có chữ ký B | Đủ thẩm quyền theo hạn mức B; tiếp tục các kiểm tra còn lại. |
| SIGN-03 | Phiếu rút 450 triệu đồng chỉ có chữ ký A | Thiếu chữ ký B; không dành tiền và không ghi nợ. |
| SIGN-04 | Phiếu rút 780 triệu đồng có A+B ký đúng mẫu | Đủ chữ ký theo ma trận; tiếp tục kiểm tra số dư và người nhận. |
| SIGN-05 | Phiếu rút 1,2 tỷ đồng có A+B nhưng thiếu nghị quyết riêng | Không đủ căn cứ phê duyệt; yêu cầu bổ sung nghị quyết/quyết định. |
| SIGN-06 | C ký thay A nhưng C chỉ có quyền lập/nộp hồ sơ | Không chấp nhận chữ ký C thay cho A. |
| SIGN-07 | D có giấy nhận tiền nhưng không có quyền ký | D chỉ được nhận tiền theo lệnh hợp lệ; không tính D là người ký. |
| SIGN-08 | Người ký có chức danh giám đốc nhưng không có trong đăng ký người ký tại ngân hàng | Không suy ra quyền ký từ chức danh; yêu cầu xác minh và đăng ký hợp lệ. |
| SIGN-09 | Giấy ủy quyền hết hạn trước ngày lập phiếu | Chữ ký dựa trên giấy ủy quyền không hợp lệ; không xử lý lệnh. |
| SIGN-10 | Quyền ký bị thu hồi có hiệu lực trước thời điểm ký | Không chấp nhận chữ ký theo quyền đã bị thu hồi sau khi xác minh căn cứ. |
| SIGN-11 | A và B ký hai bản có số tiền khác nhau | Không ghép chữ ký; yêu cầu hai người xác nhận cùng một nội dung. |
| SIGN-12 | Phiếu rút 780 triệu được sửa thành 980 triệu sau khi ký | Chữ ký cũ không áp dụng cho nội dung đã sửa; yêu cầu ký lại. |
| SIGN-13 | Phiếu rút 780 triệu đủ chữ ký nhưng số dư khả dụng chỉ còn 700 triệu | Không chi tiền; báo không đủ số dư khả dụng hoặc yêu cầu lập lệnh mới với số tiền phù hợp. |
| SIGN-14 | Tài khoản bị hạn chế ghi nợ trong phạm vi bao gồm rút tiền mặt | Không chi tiền dù chữ ký hợp lệ; chỉ tiếp tục khi căn cứ hạn chế được gỡ đúng thẩm quyền. |
| SIGN-15 | Phiếu R-100 được gửi lại cùng mã và cùng nội dung sau khi đã dành tiền | Trả trạng thái R-100; không dành thêm 780 triệu đồng. |
| SIGN-16 | R-101 và R-102 là hai lệnh riêng, mỗi lệnh 200 triệu, ký hợp lệ | Hai lệnh được xử lý riêng; tổng ghi nợ 400 triệu nếu số dư đủ. |
| SIGN-17 | Hai lệnh độc lập 780 triệu và 800 triệu cùng cạnh tranh số dư khả dụng 1,5 tỷ | Không dành tiền cho cả hai; lệnh được chấp nhận trước làm giảm khả dụng và lệnh còn lại bị kiểm tra lại. |
| SIGN-18 | Đã dành tiền 780 triệu nhưng giao dịch bị hủy trước khi giao tiền | Giải phóng khoản dành; không ghi nợ sổ cái nếu chưa đến mốc ghi sổ theo quy trình. |
| SIGN-19 | D xuất trình giấy tờ không khớp người nhận ghi trên phiếu | Dừng giao tiền; yêu cầu xác minh/ủy quyền nhận thay hợp lệ. |
| SIGN-20 | Đã giao tiền cho D và nhận biên nhận hợp lệ | Ghi nợ tài khoản khách hàng, ghi có tiền mặt quỹ và lưu liên kết tới phiếu rút. |
| SIGN-21 | Mất phản hồi sau khi giao tiền hoặc ghi sổ | Tra cứu mã lệnh gốc, đối chiếu biên nhận/quỹ/sổ cái; không giao tiền hoặc ghi nợ lần hai. |
| SIGN-22 | Nhiều phiếu rút được xử lý đồng thời trên cùng tài khoản | Số dư khả dụng được kiểm tra sau từng khoản dành tiền; không sử dụng trùng số dư. |
| SIGN-23 | Đo tải xử lý hồ sơ rút tiền | Báo cáo P95/P99 theo SLA; không giảm bước kiểm tra thẩm quyền hoặc tính đúng số dư. |
| SIGN-24 | Đối soát cuối ngày có phiếu đủ chữ ký nhưng thiếu bút toán hoặc biên nhận | Đưa vào danh sách tồn đọng có mã lệnh, số tiền, trạng thái, người phụ trách và thời hạn xử lý. |

### 12.1. Kết quả tự đối chiếu tình huống Sao Mai

Với phiếu rút 780 triệu đồng của Công ty Sao Mai:

1. A và B là hai người phải ký vì số tiền lớn hơn 300 triệu và không vượt 1 tỷ đồng.
2. C được lập và nộp hồ sơ nhưng không được tính là người ký.
3. D chỉ được nhận tiền nếu được ghi tên và có giấy tờ nhận tiền hợp lệ; D không thay thế A hoặc B.
4. Số dư khả dụng ban đầu là 1,5 tỷ đồng nên đủ để dành 780 triệu đồng; sau khi dành, còn 720 triệu đồng khả dụng.
5. Khi giao tiền và ghi sổ, số dư sổ cái giảm từ 1,85 tỷ xuống 1,07 tỷ đồng; số dư khả dụng còn 720 triệu đồng nếu hai khoản giữ hiện hữu không đổi.
6. Nếu cùng phiếu R-100 được gửi lại, chỉ xử lý một lần. Nếu có một phiếu độc lập với mã khác, phiếu đó phải được đánh giá riêng về thẩm quyền và số dư.

Người xử lý chỉ được kết luận “đủ điều kiện chi tiền” sau khi cả ba lớp đã được xác nhận: **đúng người ký và cách ký, đúng điều kiện tài khoản/số dư, đúng người nhận tiền**. Nếu thiếu một lớp, hồ sơ phải chờ bổ sung hoặc bị từ chối có lý do.

## 13. Checklist rà soát bộ hồ sơ rút tiền

Trước khi chi tiền, người xử lý cần xác nhận:

- [ ] Đúng pháp nhân, CIF, tài khoản và loại tiền.
- [ ] Điều lệ, nghị quyết, giấy ủy quyền và hồ sơ đăng ký người ký còn hiệu lực.
- [ ] Số tiền nằm trong hạn mức của cá nhân hoặc nhóm chữ ký.
- [ ] Đủ số lượng người ký và đúng tổ hợp chữ ký theo ma trận.
- [ ] Chữ ký khớp mẫu và cùng xác nhận một nội dung phiếu rút.
- [ ] Không có thay đổi chứng từ sau khi ký mà chưa được xác nhận lại.
- [ ] Người lập/nộp hồ sơ được phân biệt với người ký giao dịch.
- [ ] Người nhận tiền đúng người được chỉ định và đã xác minh giấy tờ.
- [ ] Tài khoản không có hạn chế cấm giao dịch; số dư khả dụng đủ sau khi tính khoản giữ và lệnh chờ.
- [ ] Khoản dành tiền, thời điểm giao tiền, biên nhận và bút toán được liên kết cùng mã lệnh.
- [ ] Yêu cầu gửi lại được nhận diện để không dành tiền, giao tiền hoặc ghi nợ lặp.
- [ ] Hồ sơ, quyết định, người xử lý, người phê duyệt và kết quả đối soát được lưu đầy đủ.

Ma trận ký và bộ hồ sơ phải được đối chiếu theo quy định pháp luật, điều lệ khách hàng, quyết định/ủy quyền và thỏa thuận tài khoản đang có hiệu lực. Không suy diễn quyền từ chức danh hoặc quan hệ nội bộ. Khi chứng từ mâu thuẫn, quyền đã bị thu hồi hoặc kết quả giao dịch chưa rõ, cần giữ trạng thái chờ xử lý và chuyển đúng cấp; không chi tiền chỉ vì đã nhận đủ số lượng chữ ký.
