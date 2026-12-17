# Cân đối tốc độ tiếp nhận với khả năng hoàn tất thanh toán

## 1. Bản chất nghiệp vụ

Trong giờ cao điểm, ngân hàng có thể nhận nhiều chỉ thị chuyển tiền, thanh toán hóa đơn, chi lương, thu nợ và giao dịch thẻ hơn khả năng xử lý hoặc quyết toán tức thời. Kênh giao dịch có thể tiếp nhận nhanh, nhưng ngân hàng vẫn phải bảo đảm từng chỉ thị được kiểm tra đúng, số dư và hạn mức không bị sử dụng vượt, quyền phê duyệt được tuân thủ, bút toán không bị lặp và trạng thái thanh toán phản ánh đúng kết quả thực tế.

Năng lực tiếp nhận và năng lực hoàn tất là hai khả năng khác nhau:

- **Tiếp nhận:** ngân hàng nhận được chỉ thị, xác định được khách hàng, mã giao dịch và nội dung yêu cầu; phản hồi cho kênh biết chỉ thị đã được nhận hay chưa.
- **Kiểm soát và chấp nhận:** ngân hàng kiểm tra xác thực, quyền, số dư khả dụng, hạn mức, trạng thái tài khoản và các quy tắc rủi ro; chỉ thị có thể được chấp nhận, giữ chờ hoặc từ chối.
- **Ghi sổ:** ngân hàng ghi Nợ/Có theo thời điểm hiệu lực đã quy định; khoản giữ có thể được chuyển thành bút toán ghi sổ.
- **Gửi và quyết toán:** chỉ thị được chuyển tới hệ thống thanh toán hoặc ngân hàng đối tác; nghĩa vụ phải trả/phải thu được quyết toán theo cơ chế gộp hoặc ròng.
- **Hoàn tất:** ngân hàng có đủ bằng chứng về kết quả cuối cùng theo loại giao dịch, bao gồm việc ghi Có người thụ hưởng nếu quy trình yêu cầu.

Một thông điệp được tiếp nhận không có nghĩa tiền đã được thanh toán. Một giao dịch được ghi Nợ khách hàng cũng không nhất thiết đã được ngân hàng thụ hưởng ghi Có. Khi lượng giao dịch vượt năng lực xử lý, ngân hàng phải điều tiết tiếp nhận, xếp hàng theo chính sách, bảo toàn số dư và công khai trạng thái chờ. Không được dùng phản hồi “thành công” để che việc lệnh còn nằm trong hàng đợi.

Đối với cùng một tài khoản, nhiều chỉ thị độc lập có thể đến gần như đồng thời. Mỗi chỉ thị phải được kiểm tra trên số dư và hạn mức còn lại tại thời điểm dành tiền hoặc ghi sổ. Một lệnh bị gửi lại qua nhiều kênh vẫn là cùng một chỉ thị; hai lệnh được khách hàng xác nhận riêng là hai giao dịch khác nhau, kể cả khi cùng số tiền và người thụ hưởng.

Bài này tập trung vào cân đối tốc độ tiếp nhận với năng lực hoàn tất thanh toán trong nghiệp vụ ngân hàng: hàng đợi, trạng thái, SLA, số dư, hạn mức, quyền phê duyệt, ghi sổ, clearing, retry và đối soát. Các ngưỡng hiệu năng trong ví dụ là giả định đào tạo; ngân hàng phải xác lập SLA thực tế theo sản phẩm, kênh, đối tác và lịch thanh toán.

## 2. Phân biệt năng lực tiếp nhận và năng lực hoàn tất

### 2.1. Các mốc nghiệp vụ

| Mốc | Câu hỏi nghiệp vụ | Phản hồi có thể trả |
|---|---|---|
| Nhận chỉ thị | Ngân hàng đã nhận được yêu cầu chưa? | Đã tiếp nhận hoặc không tiếp nhận |
| Xác thực | Khách hàng/người lập đã xác thực chưa? | Đã xác thực hoặc cần bổ sung |
| Kiểm tra điều kiện | Tài khoản, số dư, hạn mức và quyền có hợp lệ không? | Được phép xử lý, chờ hoặc từ chối |
| Dành tiền/hạn mức | Số tiền đã được giữ cho chỉ thị chưa? | Đã giữ hoặc không giữ |
| Ghi sổ | Bút toán khách hàng đã có hiệu lực chưa? | Đã ghi Nợ/Có |
| Gửi thanh toán | Chỉ thị đã được gửi đến hệ thống thanh toán chưa? | Đã gửi, chờ phản hồi |
| Quyết toán | Nghĩa vụ liên ngân hàng đã được thanh toán chưa? | Đã quyết toán hoặc đang chờ |
| Hoàn tất | Kết quả cuối cùng của người thụ hưởng/giao dịch là gì? | Thành công, trả về hoặc chưa rõ |

Kênh phải thể hiện đúng mốc mà ngân hàng đã đạt được. Không hiển thị “chuyển tiền thành công” chỉ vì yêu cầu đã được nhận hoặc đã qua bước kiểm tra số dư.

### 2.2. Tốc độ tiếp nhận không phải tốc độ thanh toán

Giả sử kênh nhận 120.000 chỉ thị trong một phút nhưng năng lực xử lý nghiệp vụ và thanh toán ổn định là 100.000 chỉ thị/phút. Nếu ngân hàng tiếp tục nhận toàn bộ mà không điều tiết, số chờ tăng khoảng 20.000 chỉ thị mỗi phút.

Sau 15 phút, nếu tốc độ không thay đổi và không có giao dịch được giải phóng khỏi hàng đợi:

\[
\text{Tồn đọng tăng}= (120.000-100.000)\times15=300.000\text{ chỉ thị}
\]

Con số tồn đọng này không phải 300.000 giao dịch đã được thanh toán. Đây là các chỉ thị cần tiếp tục kiểm tra, xử lý hoặc từ chối theo trạng thái thực tế.

### 2.3. Mục tiêu cân bằng

Ngân hàng cần đồng thời:

- Nhận chỉ thị trong giới hạn có thể quản lý.
- Không mất hoặc nhân đôi chỉ thị khi kênh gửi lại.
- Không dành cùng một khoản tiền cho nhiều chỉ thị độc lập vượt số dư.
- Không vượt hạn mức khách hàng, kênh, sản phẩm hoặc hạn mức thanh toán.
- Giữ đúng quyền lập/duyệt lệnh.
- Không làm sai thứ tự hoặc ngày giá trị.
- Hoàn tất trong cửa sổ thanh toán đã cam kết.
- Cho phép tra cứu và đối soát từng chỉ thị đang chờ.

## 3. Hồ sơ ngân hàng và tài khoản mẫu

### 3.1. Ngân hàng và kênh

Ngân hàng An Phát (BANK-A) cung cấp:

- Mobile Banking cho khách hàng cá nhân.
- Internet Banking cho khách hàng cá nhân và doanh nghiệp.
- Host-to-host cho doanh nghiệp gửi lô chi lương/thanh toán.
- Quầy giao dịch cho chỉ thị cần xử lý trực tiếp.
- Kết nối CLEARING-X để thanh toán liên ngân hàng.

Các kênh cùng sử dụng tài khoản nguồn và hạn mức theo chính sách sản phẩm. Một khách hàng có thể gửi lại một chỉ thị từ kênh khác nếu không nhận được phản hồi; hệ thống phải nhận diện được cùng chỉ thị gốc.

### 3.2. Hồ sơ khách hàng cá nhân

| Thuộc tính | Giá trị |
|---|---:|
| Mã khách hàng | CUS-AP-081 |
| Tài khoản nguồn | 111-222-333 |
| Đồng tiền | VND |
| Số dư kế toán | 100.000.000 |
| Khoản giữ cho nghĩa vụ khác | 10.000.000 |
| Số dư khả dụng | 90.000.000 |
| Hạn mức chuyển trong ngày | 100.000.000 |
| Hạn mức đã sử dụng | 20.000.000 |
| Hạn mức còn lại | 80.000.000 |

Không có thấu chi. Khoản giữ 10 triệu là nghĩa vụ khác, không được dùng cho lệnh chuyển tiền trong ví dụ.

### 3.3. Hai chỉ thị độc lập đến gần như đồng thời

Khách hàng xác nhận hai lệnh riêng đến hai người thụ hưởng:

| Thuộc tính | Lệnh A | Lệnh B |
|---|---|---|
| Business transaction ID | TX-AP-20270630-501 | TX-AP-20270630-502 |
| Channel request ID | MOB-501 | WEB-502 |
| Số tiền | 50.000.000 | 45.000.000 |
| Người thụ hưởng | CTY Minh Long | CTY Hưng Phát |
| Xác nhận của khách | Riêng | Riêng |
| Thời điểm đến ngân hàng | 09:00:00.100 | 09:00:00.120 |

Mỗi lệnh riêng lẻ đều nhỏ hơn số dư khả dụng 90 triệu và hạn mức còn lại 80 triệu. Tuy nhiên, tổng hai lệnh là 95 triệu, vượt số dư khả dụng 90 triệu và vượt hạn mức còn lại 80 triệu. Ngân hàng không được chấp nhận cả hai chỉ vì mỗi lần kiểm tra riêng đều thấy số dư cũ.

### 3.4. Quy tắc xử lý giả định

Để minh họa, ngân hàng áp dụng:

- Chỉ dành tiền sau khi xác thực và kiểm tra tài khoản.
- Dành tiền và hạn mức theo thứ tự chỉ thị được ngân hàng tiếp nhận hợp lệ.
- Lệnh đầu tiên được chấp nhận nếu đáp ứng đủ số dư và hạn mức.
- Lệnh sau được kiểm tra lại trên số dư/hạn mức còn lại sau khi lệnh trước đã dành tiền.
- Nếu không đủ điều kiện, lệnh sau bị từ chối hoặc chuyển trạng thái chờ theo chính sách sản phẩm; không được báo đã thanh toán.
- Khoản giữ dành cho một giao dịch chỉ được chuyển thành ghi Nợ một lần.

## 4. Hàng đợi nghiệp vụ và trạng thái xử lý

### 4.1. Vì sao cần hàng đợi

Hàng đợi giúp ngân hàng điều tiết chỉ thị khi số lượng yêu cầu đến nhanh hơn khả năng kiểm tra, phê duyệt, ghi sổ hoặc thanh toán. Hàng đợi phải có ý nghĩa nghiệp vụ:

- Chỉ thị đã tiếp nhận nhưng chưa được kiểm tra.
- Chỉ thị đã xác thực nhưng chờ kiểm tra số dư/hạn mức.
- Chỉ thị đã dành tiền nhưng chờ bước phê duyệt hoặc gửi thanh toán.
- Chỉ thị đã ghi sổ nhưng chờ clearing/quyết toán.
- Chỉ thị chưa rõ kết quả cần tra cứu, không được gửi lặp.

Không phải mọi giao dịch đang chờ đều có cùng tác động số dư. Phải ghi rõ đã giữ tiền chưa, đã giữ hạn mức chưa, đã ghi Nợ/Có chưa và đã gửi ra ngoài chưa.

### 4.2. Trạng thái đề xuất

| Trạng thái | Ý nghĩa | Tác động số dư/hạn mức |
|---|---|---|
| RECEIVED | Đã nhận chỉ thị | Chưa đổi |
| VALIDATING | Đang xác thực/kiểm tra | Chưa đổi hoặc theo quy tắc giữ riêng |
| QUEUED | Chờ đến lượt kiểm tra | Chưa mặc nhiên giữ tiền |
| RESERVED | Đã dành tiền và hạn mức | Khả dụng và hạn mức còn lại giảm |
| AWAITING_APPROVAL | Chờ người có quyền duyệt | Giữ theo quyết định và thời hạn |
| APPROVED | Đã được duyệt, chờ ghi sổ/gửi | Không tự ghi Nợ nếu chưa posting |
| POSTED | Đã ghi sổ khách hàng | Ledger thay đổi; khoản giữ tương ứng được giải phóng |
| SENT | Đã gửi hệ thống thanh toán | Theo dõi nghĩa vụ, không gửi chỉ thị mới |
| CLEARING_PENDING | Chờ clearing/quyết toán | Phải thu/phải trả còn mở |
| SETTLED | Đã quyết toán | Tài khoản thanh toán/Nostro thay đổi theo bằng chứng |
| BENEFICIARY_PENDING | Chờ xác nhận ghi Có người nhận | Không ghi Nợ khách hàng lần hai |
| COMPLETED | Hoàn tất theo quy tắc sản phẩm | Trạng thái cuối |
| REJECTED | Bị từ chối cuối cùng | Giải phóng khoản giữ/hạn mức nếu có |
| UNKNOWN | Chưa xác định kết quả | Tra cứu cùng mã; không gửi lệnh mới |
| RETURNED/REVERSED | Bị trả về/đảo có căn cứ | Bút toán đảo/hoàn riêng |

Tên trạng thái trong hệ thống có thể khác, nhưng ý nghĩa và tác động tài chính phải được xác định rõ.

### 4.3. Phản hồi cho khách hàng

Kênh nên phân biệt tối thiểu:

- “Đã tiếp nhận yêu cầu”: ngân hàng đã nhận chỉ thị, chưa cam kết thanh toán.
- “Đang xử lý”: chỉ thị đang được kiểm tra hoặc nằm trong hàng đợi.
- “Đã giữ tiền”: số tiền đã được dành cho chỉ thị.
- “Đã ghi Nợ”: tài khoản khách hàng đã bị trích.
- “Đang chờ ngân hàng nhận”: đã gửi/đang chờ kết quả đối tác.
- “Đã hoàn tất”: đạt điều kiện hoàn tất cuối cùng.
- “Chưa rõ kết quả”: cần tra cứu; khách không nên lập lệnh mới cùng mục đích trước khi có kết quả.

Thông báo phải tránh khiến khách hiểu “đã tiếp nhận” là tiền đã tới người nhận.

## 5. Kiểm tra số dư và hạn mức khi nhiều lệnh đồng thời

### 5.1. Số dư khả dụng

\[
\text{Số dư khả dụng}
=\text{Số dư kế toán}-\text{Khoản giữ/phong tỏa hợp lệ}
\]

Tài khoản mẫu có số dư kế toán 100 triệu, khoản giữ khác 10 triệu, nên số dư khả dụng là 90 triệu.

Khi dành tiền cho lệnh A 50 triệu:

\[
\text{Khả dụng còn lại}=90-50=40\text{ triệu}
\]

Lệnh B 45 triệu không còn đủ số dư khả dụng. Nếu không có thấu chi/hạn mức bổ sung được duyệt, lệnh B không được dành tiền.

### 5.2. Hạn mức còn lại

\[
\text{Hạn mức còn lại}
=\text{Hạn mức ngày}-\text{Đã dùng}-\text{Đang giữ cho lệnh hợp lệ}
\]

Trước hai lệnh:

\[
100-20=80\text{ triệu}
\]

Sau khi dành 50 triệu cho A:

\[
100-20-50=30\text{ triệu}
\]

Lệnh B 45 triệu vượt hạn mức còn lại 30 triệu. Vì vậy, ngay cả khi số dư khả dụng đủ, B vẫn không được chấp nhận theo hạn mức mẫu.

### 5.3. Bảng trạng thái sau khi xử lý A

| Chỉ tiêu | Trước A | Sau khi dành 50 triệu cho A |
|---|---:|---:|
| Số dư kế toán | 100.000.000 | 100.000.000 |
| Khoản giữ khác | 10.000.000 | 10.000.000 |
| Khoản giữ cho A | 0 | 50.000.000 |
| Số dư khả dụng | 90.000.000 | 40.000.000 |
| Hạn mức đã dùng | 20.000.000 | 20.000.000 |
| Hạn mức đang giữ | 0 | 50.000.000 |
| Hạn mức còn lại | 80.000.000 | 30.000.000 |

Lệnh B bị kiểm tra trên trạng thái mới: cần 45 triệu nhưng chỉ còn 40 triệu khả dụng và 30 triệu hạn mức. Lệnh B phải bị từ chối hoặc chờ theo chính sách; không được dành một phần 30/40 triệu nếu sản phẩm không hỗ trợ thanh toán một phần.

### 5.4. Khi A được ghi Nợ

Khi lệnh A được duyệt và ghi Nợ:

| Chỉ tiêu | Trước ghi Nợ A | Sau ghi Nợ A |
|---|---:|---:|
| Số dư kế toán | 100.000.000 | 50.000.000 |
| Khoản giữ khác | 10.000.000 | 10.000.000 |
| Khoản giữ A | 50.000.000 | 0 |
| Số dư khả dụng | 40.000.000 | 40.000.000 |
| Hạn mức đã dùng | 20.000.000 | 70.000.000 |
| Hạn mức đang giữ | 50.000.000 | 0 |
| Hạn mức còn lại | 30.000.000 | 30.000.000 |

Khi chuyển từ RESERVED sang POSTED, số dư kế toán giảm 50 triệu, khoản giữ A được giải phóng và hạn mức đang giữ chuyển thành hạn mức đã dùng. Số dư khả dụng không giảm thêm lần nữa tại thời điểm ghi Nợ.

### 5.5. Khi A bị từ chối trước ghi Nợ

Nếu A bị từ chối cuối cùng khi mới ở trạng thái RESERVED:

- Số dư kế toán vẫn 100 triệu.
- Khoản giữ A 50 triệu được giải phóng.
- Số dư khả dụng trở lại 90 triệu.
- Hạn mức đang giữ 50 triệu được trả lại.
- Hạn mức đã dùng vẫn 20 triệu.
- Hạn mức còn lại trở lại 80 triệu.
- Không tạo bút toán hoàn tiền vì chưa ghi Nợ.

Lệnh B có thể được đánh giá lại nếu còn hiệu lực, khách chưa hủy và chính sách cho phép xếp lại. Phải kiểm tra lại số dư/hạn mức tại thời điểm đánh giá; không tự động chấp nhận chỉ vì A đã bị từ chối.

## 6. Ngăn sử dụng trùng số dư trong giờ cao điểm

### 6.1. Tình huống kiểm tra đồng thời

Nếu hai lệnh A 50 triệu và B 45 triệu cùng đọc trạng thái ban đầu:

- Cả hai đều thấy số dư khả dụng 90 triệu.
- Cả hai đều thấy hạn mức còn lại 80 triệu.
- Mỗi lệnh riêng lẻ đều có vẻ đủ điều kiện.
- Tổng nhu cầu 95 triệu vượt khả dụng và hạn mức.

Ngân hàng phải có một kết quả nghiệp vụ tuần tự hoặc được kiểm soát tương đương: chỉ một lệnh được dành tiền trước, lệnh sau phải nhìn thấy phần còn lại mới nhất. Không được để cả hai lệnh cùng chiếm dụng cùng 90 triệu khả dụng.

### 6.2. Quy tắc giữ tiền

Khoản giữ phải:

- Gắn với một business transaction ID.
- Có số tiền, đồng tiền, tài khoản và thời hạn.
- Giữ đúng phần số dư khả dụng được dành.
- Giữ hạn mức tương ứng nếu chính sách tính hạn mức tại thời điểm reserve.
- Có trạng thái đã tạo, đã chuyển thành ghi sổ, đã giải phóng hoặc hết hiệu lực.
- Không được tạo lần hai khi cùng chỉ thị được gửi lại.

Nếu khoản giữ hết hạn, ngân hàng phải xác định chỉ thị còn có thể được thanh toán hay không trước khi giải phóng. Không giải phóng tiền trong khi lệnh đã gửi ra ngoài và vẫn có thể quyết toán.

### 6.3. Kiểm tra lại trước khi ghi sổ

Khi chỉ thị nằm trong hàng đợi lâu:

- Kiểm tra khoản giữ còn hiệu lực.
- Kiểm tra tài khoản có bị phong tỏa/hạn chế mới không.
- Kiểm tra quyền phê duyệt còn hiệu lực.
- Kiểm tra hạn mức có thay đổi theo ngày/chu kỳ không.
- Kiểm tra lệnh có bị khách hủy hoặc đối tác từ chối không.
- Kiểm tra giao dịch đã được ghi sổ từ một lần gửi khác chưa.

Không dùng kết quả kiểm tra số dư tại thời điểm tiếp nhận làm căn cứ duy nhất để ghi sổ sau nhiều phút hoặc nhiều giờ.

## 7. Kiểm soát hạn mức ở nhiều cấp

### 7.1. Các loại hạn mức

Một lệnh chuyển tiền có thể chịu nhiều hạn mức:

- Hạn mức trên một giao dịch.
- Hạn mức tổng theo ngày của khách hàng.
- Hạn mức theo tài khoản.
- Hạn mức theo kênh.
- Hạn mức theo nhóm người thụ hưởng hoặc loại giao dịch.
- Hạn mức doanh nghiệp theo người lập/người duyệt.
- Hạn mức thanh toán/liquidity của ngân hàng với hệ thống thanh toán hoặc đối tác.

Chỉ thị chỉ được chấp nhận khi đáp ứng tất cả hạn mức bắt buộc. Việc tăng hạn mức ở một cấp không tự động tăng hạn mức ở các cấp khác.

### 7.2. Hạn mức đã dùng và hạn mức đang giữ

Phải phân biệt:

- **Đã dùng:** giao dịch đã đạt mốc tính vào hạn mức theo chính sách.
- **Đang giữ:** số hạn mức đã được dành cho chỉ thị đang xử lý.
- **Được giải phóng:** chỉ thị bị từ chối/hủy hợp lệ trước mốc sử dụng hạn mức.
- **Được hoàn lại:** giao dịch đã ghi sổ nhưng sau đó bị đảo/hoàn theo quy định.

Không cộng cả phần đang giữ và phần đã dùng cho cùng một giao dịch. Khi RESERVED chuyển POSTED, phải chuyển trạng thái sử dụng, không nhân đôi hạn mức.

### 7.3. Hạn mức ngân hàng và thanh khoản quyết toán

Ngân hàng cũng cần kiểm soát khả năng thanh toán:

- Số dư khả dụng trên tài khoản settlement/Nostro.
- Hạn mức thấu chi hoặc tín dụng intraday được cấp.
- Vị thế ròng dự kiến trong chu kỳ clearing.
- Hạn mức đối tác và giới hạn theo đồng tiền.
- Khoản tiền đã dành cho các lệnh khác.

Nếu ngân hàng thiếu thanh khoản quyết toán, không nên tiếp tục đẩy lệnh ra ngoài như thể mọi lệnh sẽ hoàn tất ngay. Có thể tiếp tục tiếp nhận theo chính sách, nhưng phải quản lý trạng thái chờ, ưu tiên và thông báo rõ.

## 8. Quyền phê duyệt trong tải cao

### 8.1. Giao dịch cá nhân

Đối với khách hàng cá nhân:

- Chủ tài khoản hoặc người được ủy quyền phải xác nhận đúng giao dịch.
- Xác thực tăng cường áp dụng theo rủi ro và chính sách.
- Giao dịch vượt hạn mức phải bị từ chối hoặc yêu cầu quy trình tăng hạn mức riêng.
- Không dùng một lần xác thực cho hai chỉ thị độc lập nếu quy định yêu cầu xác nhận từng giao dịch.

### 8.2. Giao dịch doanh nghiệp theo lô

Đối với lô chi lương hoặc thanh toán nhà cung cấp:

- Hồ sơ lô có mã batch riêng.
- Mỗi dòng thanh toán có mã giao dịch riêng.
- Người lập lô không mặc nhiên có quyền duyệt lô.
- Người duyệt phải xem tổng giá trị, số dòng, tài khoản nguồn và phạm vi người thụ hưởng.
- Có thể yêu cầu duyệt hai cấp hoặc duyệt theo ngưỡng.
- Nếu duyệt một phần, phải xác định rõ dòng nào được duyệt và dòng nào bị giữ/từ chối.

Không được coi phê duyệt batch là cho phép bỏ qua kiểm tra số dư/hạn mức từng dòng nếu chính sách yêu cầu kiểm tra từng giao dịch.

### 8.3. Thay đổi quyền khi lệnh đang chờ

Nếu quyền của người duyệt hết hiệu lực hoặc bị thu hồi trong lúc lệnh đang chờ:

- Kiểm tra thời điểm hiệu lực thu hồi.
- Không dùng quyền đã hết hiệu lực để phê duyệt.
- Chuyển lệnh sang chờ người có thẩm quyền khác.
- Duy trì hoặc giải phóng khoản giữ theo quy tắc và thời hạn.
- Lưu lịch sử người duyệt cũ và người duyệt mới.

## 9. Xếp thứ tự và ưu tiên hàng đợi

### 9.1. Nguyên tắc

Hàng đợi cần có quy tắc công khai và kiểm toán được:

- Thứ tự tiếp nhận hợp lệ.
- Cut-off của từng loại thanh toán.
- Ngày giá trị.
- Mức độ ưu tiên theo cam kết dịch vụ.
- Thời gian chờ tối đa.
- Điều kiện phụ thuộc vào phê duyệt hoặc xác minh.
- Tình trạng thanh khoản và khả năng xử lý của đối tác.

Không ưu tiên một giao dịch bằng cách bỏ qua xác thực, số dư, hạn mức, kiểm soát gian lận hoặc quyền phê duyệt.

### 9.2. Nhóm ưu tiên minh họa

| Nhóm | Ví dụ | Quy tắc |
|---|---|---|
| P1 — thời hạn thanh toán gần | Lệnh sắp đến cut-off, thanh toán có SLA cụ thể | Ưu tiên trong nhóm đã đủ điều kiện |
| P2 — giao dịch thông thường | Chuyển tiền cá nhân/nhà cung cấp | Theo thứ tự hợp lệ và năng lực |
| P3 — batch có lịch | Chi lương, thanh toán theo lô | Xử lý theo cửa sổ và phê duyệt batch |
| HOLD — chờ điều kiện | Chờ xác thực, phê duyệt hoặc tra soát | Không đưa vào luồng thanh toán như lệnh đã sẵn sàng |

Các nhóm là ví dụ. Ngân hàng cần tránh để P1 chiếm toàn bộ năng lực khiến P2/P3 chờ vô hạn; có thể dùng giới hạn tỷ trọng hoặc thời gian chờ tối đa đã phê duyệt.

### 9.3. Công bằng và chống tồn đọng lâu

Mỗi nhóm phải theo dõi:

- Số chỉ thị đang chờ.
- Tuổi chỉ thị lâu nhất.
- Tỷ lệ lệnh đến cut-off nhưng chưa xử lý.
- Tỷ lệ lệnh bị từ chối do hết hạn.
- Số tiền đã giữ trong hàng đợi.
- Số tiền đang chờ quyết toán.

Nếu chỉ thị đã giữ tiền nhưng chờ quá lâu, ngân hàng cần xem xét thời hạn giữ, khả năng giải phóng và thông báo khách. Không để khoản giữ tồn tại vô hạn chỉ vì hàng đợi chưa được xử lý.

## 10. Điều tiết tiếp nhận và phản hồi kênh

### 10.1. Khi năng lực còn đủ

Kênh có thể tiếp nhận và chuyển chỉ thị vào luồng xử lý bình thường. Phản hồi cho khách cần nêu rõ:

- Mã giao dịch nghiệp vụ.
- Thời điểm tiếp nhận.
- Số tiền và tài khoản nguồn.
- Trạng thái hiện tại.
- Có giữ tiền hay chưa.
- Thời gian dự kiến cập nhật tiếp theo nếu có.

### 10.2. Khi hàng đợi tăng nhanh

Ngân hàng có thể:

- Giới hạn số lượng chỉ thị mới theo kênh/sản phẩm.
- Trả thông báo bận và hướng dẫn khách thử lại sau.
- Tiếp nhận nhưng đánh dấu rõ trạng thái queued nếu chính sách cho phép.
- Tạm ngừng loại giao dịch không khẩn cấp theo kế hoạch vận hành.
- Giữ năng lực cho giao dịch bắt buộc/đến cut-off nếu đã được phê duyệt.

Nếu từ chối tiếp nhận, phải trả mã lỗi rõ ràng để khách biết chỉ thị chưa được nhận. Nếu đã tiếp nhận, phải trả mã giao dịch để khách tra cứu; không yêu cầu khách gửi lại bằng một mã mới.

### 10.3. Không tạo cảm giác thành công giả

Không trả trạng thái “thành công” khi:

- Chỉ mới nhận yêu cầu.
- Chưa kiểm tra đủ số dư/hạn mức.
- Chưa hoàn tất phê duyệt.
- Đã giữ tiền nhưng chưa ghi sổ.
- Đã ghi Nợ nhưng chưa rõ kết quả thanh toán.
- Clearing mới nhận/chấp nhận nhưng chưa quyết toán.

## 11. Phân biệt retry cùng chỉ thị và hai chỉ thị hợp lệ

### 11.1. Retry cùng mã

Lệnh A có business transaction ID TX-AP-20270630-501. Mobile Banking timeout sau khi gửi, khách mở Internet Banking và gửi lại cùng yêu cầu.

Kênh có thể tạo channel request ID mới nhưng vẫn phải tham chiếu TX-AP-20270630-501:

- Nếu A đã RESERVED, trả trạng thái đã giữ và số tiền giữ hiện tại.
- Nếu A đã POSTED, trả trạng thái đã ghi sổ.
- Nếu A đã SETTLED, trả kết quả quyết toán.
- Nếu A đang UNKNOWN, tra cứu lệnh gốc; không tạo chỉ thị mới.
- Nếu A bị REJECTED cuối cùng và chưa có hiệu lực tài chính, khách có thể tạo lệnh mới sau khi xác nhận lại.

Retry không tạo thêm khoản giữ, không tiêu thụ hạn mức lần hai và không ghi Nợ thêm.

### 11.2. Hai chỉ thị độc lập

Lệnh A TX-AP-20270630-501 và lệnh B TX-AP-20270630-502 có mã khác nhau, khách xác nhận riêng và người thụ hưởng khác nhau. Đây là hai giao dịch độc lập.

Hệ thống không được gộp B vào A chỉ vì đến gần nhau. Mỗi lệnh cần:

- Kiểm tra số dư/hạn mức riêng theo trạng thái mới nhất.
- Xác thực và phê duyệt theo yêu cầu riêng.
- Khoản giữ riêng.
- Bút toán riêng.
- Mã clearing riêng.
- Trạng thái thanh toán riêng.

Trong ví dụ, A được dành 50 triệu. B cần 45 triệu nhưng số dư khả dụng còn 40 triệu và hạn mức còn 30 triệu, nên B không đủ điều kiện. B là lệnh độc lập nhưng bị từ chối/chờ theo chính sách, không phải retry.

### 11.3. Hai lệnh độc lập có thể cùng được chấp nhận

Nếu khách có số dư khả dụng và hạn mức đủ cho tổng hai lệnh, hai chỉ thị riêng có thể cùng được chấp nhận. Ví dụ số dư khả dụng 100 triệu, hạn mức còn 100 triệu, hai lệnh độc lập 45 triệu và 35 triệu:

- Sau khi dành tiền cho cả hai: tổng giữ 80 triệu.
- Số dư khả dụng còn 20 triệu.
- Hạn mức còn lại bằng 20 triệu nếu hạn mức ban đầu đúng 100 triệu và chưa có khoản dùng khác.
- Khi ghi sổ từng lệnh, từng khoản giữ được chuyển thành ghi Nợ riêng.

Không được giới hạn cứng một tài khoản chỉ có một giao dịch đang xử lý nếu sản phẩm cho phép nhiều chỉ thị độc lập và số dư/hạn mức đủ.

## 12. Timeout, trạng thái chưa rõ và tra cứu

### 12.1. Timeout trước khi ngân hàng nhận chỉ thị

Nếu kênh chưa nhận được xác nhận tiếp nhận:

- Kênh có thể gửi lại theo cơ chế được quy định.
- Phải dùng cùng mã chỉ thị nghiệp vụ nếu chỉ là retry.
- Nếu ngân hàng chưa tạo bản ghi, lần gửi lại có thể tạo bản ghi đầu tiên.
- Nếu ngân hàng đã nhận nhưng phản hồi bị mất, hệ thống phải trả lại trạng thái bản ghi cũ.

### 12.2. Timeout sau khi đã giữ tiền

Nếu ngân hàng đã giữ tiền nhưng kênh timeout:

- Tra cứu theo business transaction ID.
- Trả lại trạng thái RESERVED hoặc trạng thái mới nhất.
- Không giữ thêm tiền.
- Không giảm hạn mức thêm lần nữa.
- Không yêu cầu khách lập lệnh mới để “thử lại”.

### 12.3. Timeout sau khi đã ghi Nợ hoặc gửi clearing

Nếu đã ghi Nợ khách hàng hoặc đã gửi lệnh thanh toán:

- Tra cứu sổ khách hàng và GL.
- Tra cứu trạng thái clearing theo mã tham chiếu.
- Nếu đã quyết toán, trả kết quả gốc.
- Nếu đang chờ, giữ trạng thái UNKNOWN/CLEARING_PENDING.
- Nếu từ chối cuối cùng, xử lý bút toán đảo và giải phóng nghĩa vụ theo căn cứ.
- Không tạo mã thanh toán mới cho cùng chỉ thị chỉ vì timeout.

### 12.4. Trạng thái UNKNOWN

UNKNOWN không đồng nghĩa thành công hoặc thất bại. Phải có:

- Mã giao dịch gốc.
- Mã clearing/reference nếu đã có.
- Thời điểm gửi cuối.
- Bên đang giữ trạng thái cuối cùng.
- Số tiền đã giữ/đã ghi Nợ.
- Số dư và hạn mức hiện tại.
- Chủ xử lý và hạn tra cứu.

Chỉ đóng UNKNOWN khi có bằng chứng cuối cùng: đã quyết toán, bị từ chối, bị trả về hoặc được xác định không tồn tại và chưa có hiệu lực tài chính.

## 13. Ghi sổ trong tải cao

### 13.1. Khi dành tiền

Dành tiền là kiểm soát số dư khả dụng. Với lệnh A 50 triệu:

- Ledger vẫn 100 triệu.
- Khoản giữ khác 10 triệu.
- Khoản giữ A 50 triệu.
- Available còn 40 triệu.
- Hạn mức đang giữ 50 triệu.

Khoản giữ cần liên kết với business transaction ID và có thời hạn. Nhiều alert hoặc nhiều lần gửi cùng mã không tạo nhiều khoản giữ.

### 13.2. Khi ghi Nợ khách hàng

Khi A được duyệt và ghi Nợ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 50.000.000 | |
| Phải trả hệ thống thanh toán/đối tác | | 50.000.000 |

Khoản giữ A được giải phóng đồng thời với việc ghi Nợ. Không giảm số dư khả dụng thêm 50 triệu sau khi khoản giữ đã được chuyển thành ghi Nợ.

### 13.3. Khi clearing quyết toán

Khi CLEARING-X xác nhận đã trừ 50 triệu khỏi tài khoản settlement của ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hệ thống thanh toán | 50.000.000 | |
| Tiền gửi tại ngân hàng thanh toán | | 50.000.000 |

Không ghi Nợ tài khoản khách hàng lần nữa ở bước quyết toán.

### 13.4. Khi lệnh bị từ chối

Nếu lệnh bị từ chối trước ghi Nợ:

- Giải phóng khoản giữ.
- Trả hạn mức đang giữ.
- Không tạo bút toán hoàn tiền.

Nếu lệnh đã ghi Nợ nhưng bị từ chối cuối cùng trước quyết toán:

- Đảo phải trả và ghi Có lại tiền gửi khách hàng theo bút toán tham chiếu gốc.
- Khôi phục hạn mức theo chính sách.
- Giữ audit trail của lệnh gốc và bút toán đảo.

Nếu tiền đã quyết toán rồi mới bị trả về, xử lý dòng tiền hoàn và bút toán hoàn riêng; không dùng kịch bản từ chối trước quyết toán.

## 14. Thanh toán gộp, ròng và khả năng hoàn tất

### 14.1. Giao dịch gộp

Trong thanh toán gộp, từng lệnh có kết quả quyết toán riêng. Nếu 1.000 lệnh trong batch, ngân hàng phải lưu kết quả từng lệnh:

- Đã quyết toán.
- Bị từ chối.
- Chờ quyết toán.
- Đã trả về.

Không đánh dấu cả batch thành công nếu còn lệnh chưa có kết quả cuối cùng.

### 14.2. Thanh toán ròng

Trong thanh toán ròng, hệ thống có thể tổng hợp các khoản chuyển đi và chuyển đến thành một vị thế ròng. Ví dụ:

- Tổng lệnh đi được chấp nhận: 120 tỷ.
- Tổng lệnh đến được chấp nhận: 95 tỷ.
- Nghĩa vụ ròng phải trả: 25 tỷ.

Tài khoản thanh toán của ngân hàng có thể chỉ bị trừ 25 tỷ khi quyết toán. Tuy nhiên, 120 tỷ lệnh đi và 95 tỷ lệnh đến vẫn phải được lưu theo từng giao dịch để cập nhật tài khoản khách hàng, đối soát và xử lý trả về.

### 14.3. Khi thanh khoản ngân hàng không đủ

Nếu vị thế ròng dự kiến 25 tỷ nhưng số dư khả dụng trên tài khoản settlement chỉ 20 tỷ và hạn mức intraday còn 3 tỷ:

- Năng lực quyết toán hiện tại chỉ có 23 tỷ.
- Thiếu 2 tỷ so với nghĩa vụ ròng.
- Ngân hàng phải điều phối thanh khoản hoặc xử lý theo quy tắc của hệ thống thanh toán.
- Không tự ghi nhận toàn bộ batch là đã quyết toán.
- Các lệnh chưa quyết toán tiếp tục ở trạng thái chờ.

Không được dùng số dư kế toán 30 tỷ nếu 10 tỷ trong đó bị phong tỏa để kết luận có đủ 25 tỷ khả dụng.

## 15. Xử lý batch và giao dịch một phần

### 15.1. Batch có nhiều chỉ thị

Batch chi lương cần lưu:

- Batch ID.
- Mã doanh nghiệp và tài khoản nguồn.
- Tổng số dòng và tổng số tiền.
- Người lập/người duyệt.
- Phiên bản file và checksum/định danh theo chính sách.
- Mã giao dịch riêng của từng dòng.
- Trạng thái từng dòng và trạng thái tổng hợp batch.

Batch được tiếp nhận không đồng nghĩa mọi dòng được chấp nhận. Một số dòng có thể sai tài khoản, vượt hạn mức, thiếu thông tin hoặc bị từ chối.

### 15.2. Duyệt một phần

Nếu người duyệt chỉ chấp thuận 90 trong 100 dòng:

- Lưu rõ 90 dòng được duyệt.
- 10 dòng còn lại ở trạng thái chờ/từ chối.
- Tổng số tiền được duyệt phải bằng tổng các dòng được duyệt.
- Không ghi sổ tổng batch 100 dòng.
- Không dùng quyết định duyệt một phần để tự động duyệt các dòng còn lại.

### 15.3. Thanh toán một phần

Chỉ cho phép thanh toán một phần nếu sản phẩm và hệ thống thanh toán hỗ trợ. Khi đó phải lưu:

- Số tiền ban đầu.
- Số tiền đã thanh toán.
- Số tiền còn lại.
- Mã giao dịch của từng phần hoặc tham chiếu thanh toán.
- Trạng thái phần còn lại.

Nếu không hỗ trợ partial settlement, lệnh thiếu tiền hoặc không đủ hạn mức phải bị từ chối/chờ theo quy tắc, không tự chia nhỏ thành nhiều lần thanh toán.

## 16. Đối soát cuối ngày trong điều kiện tải cao

### 16.1. Các nguồn cần đối chiếu

| Nguồn | Nội dung |
|---|---|
| Nhật ký kênh | Các lần gửi, channel request ID và phản hồi |
| Sổ giao dịch nghiệp vụ | Business transaction ID, số tiền và trạng thái |
| Sổ khoản giữ | Số tiền đã dành, đã giải phóng, đã chuyển thành ghi Nợ |
| Sổ hạn mức | Đã dùng, đang giữ, được trả lại |
| Sổ phụ khách hàng | Ghi Nợ/Có và số dư kế toán/khả dụng |
| Sổ cái GL | Phải thu/phải trả, tiền gửi thanh toán, phí và điều chỉnh |
| Clearing | Đã nhận, chấp nhận, quyết toán, từ chối, trả về |
| Sao kê settlement/Nostro | Dòng tiền thực tế và số dư |
| Ngân hàng thụ hưởng | Kết quả ghi Có người nhận hoặc trạng thái tra soát |

### 16.2. Đối chiếu số lượng và số tiền

Không chỉ so tổng số lượng yêu cầu với tổng số bút toán. Cần phân biệt:

- Số chỉ thị nghiệp vụ duy nhất.
- Số lần gửi từ các kênh.
- Số alert hoặc sự kiện phát lại.
- Số giao dịch đã giữ.
- Số giao dịch đã ghi sổ.
- Số giao dịch đã gửi clearing.
- Số giao dịch đã quyết toán.
- Số giao dịch bị từ chối/trả về.
- Số giao dịch UNKNOWN.

Số lần gửi có thể lớn hơn số chỉ thị duy nhất do retry. Số giao dịch ghi sổ không được lớn hơn số chỉ thị có hiệu lực nếu không có lý do nghiệp vụ như hai lệnh độc lập.

### 16.3. Kiểm tra số dư và hạn mức

Với mỗi tài khoản:

\[
\text{Ledger cuối}
=\text{Ledger đầu}+\text{Tổng Có}-\text{Tổng Nợ}\pm\text{Điều chỉnh}
\]

\[
\text{Available cuối}
=\text{Ledger cuối}-\text{Khoản giữ/phong tỏa hợp lệ}
\]

Với hạn mức ngày:

\[
\text{Còn lại}
=\text{Hạn mức}-\text{Đã dùng}-\text{Đang giữ}
\]

Đối chiếu riêng từng business transaction ID để phát hiện:

- Một chỉ thị có nhiều khoản giữ.
- Một chỉ thị có nhiều bút toán Nợ.
- Một khoản giữ chưa được giải phóng sau khi từ chối.
- Một giao dịch đã ghi Nợ nhưng vẫn bị tính là đang giữ hạn mức.
- Hai lệnh độc lập bị gộp nhầm.

### 16.4. Danh sách giao dịch chưa rõ kết quả

Mỗi giao dịch UNKNOWN/PENDING phải có:

- Mã giao dịch và mã clearing/reference.
- Số tiền, đồng tiền, tài khoản nguồn/đích.
- Số dư đã giữ hoặc đã ghi Nợ.
- Thời điểm gửi cuối và trạng thái cuối đã biết.
- Bên đang chờ phản hồi.
- Ngày giá trị dự kiến.
- Tuổi tồn, chủ xử lý và hạn tra soát.
- Kết quả cuối cùng và mã bút toán đảo/hoàn nếu có.

Không đóng đối soát chỉ vì đã gửi tra soát hoặc hết ngày. Phải chuyển khoản tồn sang danh sách theo dõi ngày tiếp theo với đầy đủ trạng thái.

## 17. SLA và chỉ số vận hành nghiệp vụ

### 17.1. Tách SLA theo mốc

Ví dụ SLA tham chiếu trong điều kiện tải đã thỏa thuận:

| Chỉ số | Mục tiêu minh họa | Ý nghĩa |
|---|---:|---|
| Phản hồi tiếp nhận p95 | ≤ 1 giây | Khách biết ngân hàng đã nhận yêu cầu |
| Phản hồi tiếp nhận p99 | ≤ 3 giây | Giới hạn đuôi thời gian phản hồi |
| Kiểm tra số dư/hạn mức p95 | ≤ 500 ms | Đưa ra kết quả kiểm tra ban đầu |
| Tra cứu trạng thái p95 | ≤ 2 giây | Khách/nhân viên xem được trạng thái mới nhất |
| Tra cứu trạng thái p99 | ≤ 5 giây | Giới hạn truy vấn chậm |
| Phản ánh kết quả clearing | Theo SLA đối tác/cut-off | Không thể đồng nhất với SLA phản hồi kênh |

Đây là ngưỡng ví dụ để thiết kế kiểm thử. Thời gian clearing/quyết toán phụ thuộc hệ thống thanh toán, loại giao dịch, ngày nghỉ và thỏa thuận với đối tác; không cam kết theo SLA tiếp nhận của Mobile Banking.

### 17.2. Chỉ số hàng đợi

Theo dõi:

- Số chỉ thị đang chờ theo kênh và loại giao dịch.
- Tuổi chờ p50/p95/p99 và chỉ thị lâu nhất.
- Tốc độ chỉ thị đến và tốc độ hoàn tất.
- Số tiền đang bị giữ trong hàng đợi.
- Số tiền đã ghi Nợ nhưng chưa quyết toán.
- Tỷ lệ giao dịch vượt cut-off.
- Tỷ lệ timeout và UNKNOWN.
- Tỷ lệ retry trên mỗi chỉ thị duy nhất.
- Tỷ lệ từ chối do số dư/hạn mức.

### 17.3. Chỉ số chất lượng tài chính

- Số giao dịch ghi Nợ trùng.
- Số tài khoản bị sử dụng vượt số dư khả dụng.
- Số giao dịch vượt hạn mức.
- Số khoản giữ không được giải phóng đúng hạn.
- Số chênh lệch clearing/Nostro chưa xử lý.
- Số giao dịch UNKNOWN vượt SLA.
- Giá trị tiền đang chuyển theo tuổi tồn.

Một hệ thống có thời gian phản hồi nhanh nhưng tạo bút toán trùng hoặc sai số dư không đạt chất lượng dịch vụ.

## 18. Tình huống thực hành

### 18.1. Đề bài

Dựa trên tài khoản CUS-AP-081:

1. Số dư kế toán 100.000.000 VND.
2. Khoản giữ khác 10.000.000 VND; số dư khả dụng 90.000.000 VND.
3. Hạn mức ngày 100.000.000 VND; đã dùng 20.000.000 VND; còn 80.000.000 VND.
4. Lệnh A TX-AP-20270630-501 chuyển 50.000.000 VND được gửi từ Mobile Banking.
5. Lệnh B TX-AP-20270630-502 chuyển 45.000.000 VND được gửi từ Internet Banking gần như đồng thời.
6. Hai lệnh có xác nhận riêng.
7. Kênh Mobile Banking timeout sau khi gửi lệnh A; khách thử tra cứu từ Internet Banking.
8. Lệnh A được dành tiền và sau đó được ghi Nợ; lệnh B chưa được dành tiền.

Yêu cầu:

- Xác định số dư khả dụng và hạn mức còn lại sau khi dành tiền cho A.
- Quyết định trạng thái của B và giải thích vì sao không thể chấp nhận cả hai.
- Nêu cách xử lý khi khách tra cứu/gửi lại A từ Internet Banking.
- Lập bút toán khi A được ghi Nợ và khi clearing quyết toán.
- Nêu trạng thái nếu clearing timeout sau khi đã gửi.
- Xác định các trường cần đối chiếu cuối ngày.

### 18.2. Hướng dẫn tự đối chiếu

Trước A:

- Ledger 100 triệu.
- Khoản giữ khác 10 triệu.
- Available 90 triệu.
- Hạn mức còn 80 triệu.

Sau khi dành A 50 triệu:

- Ledger vẫn 100 triệu.
- Tổng giữ 60 triệu.
- Available còn 40 triệu.
- Hạn mức đang giữ 50 triệu.
- Hạn mức còn lại 30 triệu.

B cần 45 triệu, vượt cả available 40 triệu và limit remaining 30 triệu. B phải bị từ chối/chờ theo chính sách, không được ghi Nợ hoặc dành thêm tiền.

Khi A ghi Nợ:

- Ledger còn 50 triệu.
- Khoản giữ khác 10 triệu.
- Available còn 40 triệu.
- Hạn mức đã dùng 70 triệu.
- Hạn mức còn lại 30 triệu.

Retry A cùng business transaction ID chỉ trả trạng thái A. Không tạo khoản giữ hoặc ghi Nợ lần hai. Nếu clearing timeout, tra cứu cùng mã và giữ UNKNOWN/CLEARING_PENDING đến khi có kết quả cuối.

## 19. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| LOAD-01 | Tốc độ tiếp nhận lớn hơn tốc độ hoàn tất | Hàng đợi tăng được đo và hiển thị |
| LOAD-02 | Tốc độ hoàn tất tăng lại cao hơn lượng đến | Tồn đọng giảm, không bỏ mất chỉ thị |
| LOAD-03 | Kênh quá tải | Trả thông báo bận hoặc trạng thái queued rõ ràng |
| LOAD-04 | Đã tiếp nhận chỉ thị | Có business transaction ID để tra cứu |
| ST-01 | Chỉ mới RECEIVED | Không báo đã thanh toán |
| ST-02 | Chỉ thị QUEUED chưa reserve | Không giảm số dư khả dụng/hạn mức |
| ST-03 | Chỉ thị RESERVED | Giảm available và hạn mức còn lại đúng một lần |
| ST-04 | RESERVED chuyển POSTED | Ledger giảm, hold tương ứng được giải phóng |
| ST-05 | Clearing mới nhận thông điệp | Chưa đánh dấu SETTLED |
| ST-06 | Clearing xác nhận quyết toán | Cập nhật tài khoản settlement theo bằng chứng |
| ST-07 | UNKNOWN | Không tự kết luận thành công/thất bại |
| BAL-01 | Ledger100m, hold10m | Available90m |
| BAL-02 | Reserve lệnh A50m | Available40m |
| BAL-03 | Sau reserve A, hạn mức ngày | Remaining30m |
| BAL-04 | Lệnh B45m đến sau A | Không chấp nhận do available40m và limit30m |
| BAL-05 | Ghi Nợ A50m sau reserve | Ledger50m, available40m |
| BAL-06 | Từ chối A trước posting | Release hold, available90m |
| BAL-07 | Hai lệnh 45m và 35m, available/limit đủ100m | Có thể reserve tổng80m nếu cả hai độc lập và hợp lệ |
| LIM-01 | Kiểm tra hạn mức nhiều cấp | Chỉ chấp nhận khi tất cả hạn mức bắt buộc đủ |
| LIM-02 | RESERVED chuyển POSTED | Chuyển từ reserved sang used, không tính hai lần |
| LIM-03 | Giao dịch bị từ chối cuối cùng | Trả lại hạn mức đang giữ theo chính sách |
| LIM-04 | Ngân hàng thiếu thanh khoản settlement | Không đánh dấu batch đã quyết toán |
| AUTH-01 | Giao dịch cá nhân | Đủ xác thực và quyền trước khi xử lý |
| AUTH-02 | Batch doanh nghiệp | Lưu maker, checker và tổng giá trị được duyệt |
| AUTH-03 | Duyệt một phần batch | Chỉ các dòng được duyệt mới đi tiếp |
| AUTH-04 | Quyền người duyệt hết hiệu lực | Không dùng quyền cũ để phê duyệt |
| QUEUE-01 | Nhiều nhóm ưu tiên | Áp dụng quy tắc ưu tiên đã công bố |
| QUEUE-02 | P1 liên tục đến | Không để P2/P3 tồn vô hạn |
| QUEUE-03 | Khoản giữ chờ quá lâu | Có tuổi tồn, thời hạn và xử lý release |
| IDEM-01 | Retry cùng business ID từ kênh khác | Trả trạng thái chỉ thị gốc |
| IDEM-02 | Retry sau RESERVED | Không tạo khoản giữ lần hai |
| IDEM-03 | Retry sau POSTED | Không ghi Nợ lần hai |
| IDEM-04 | Retry sau SETTLED | Trả kết quả gốc, không gửi lệnh mới |
| IDEM-05 | Hai chỉ thị khác business ID, xác nhận riêng | Đánh giá độc lập |
| IDEM-06 | Hai chỉ thị cùng tài khoản và số tiền | Không deduplicate chỉ theo số tiền/tài khoản |
| PAY-01 | Ghi Nợ khách hàng | Tạo nghĩa vụ phải trả đúng số tiền |
| PAY-02 | Clearing quyết toán | Nợ phải trả/Có tài khoản settlement |
| PAY-03 | Timeout sau khi gửi clearing | Tra cứu cùng mã, không gửi chỉ thị mới |
| PAY-04 | Batch gross | Trạng thái từng giao dịch được giữ riêng |
| PAY-05 | Batch net | Vị thế ròng khớp báo cáo clearing, giao dịch gộp vẫn truy vết được |
| PAY-06 | Thanh toán một phần không được hỗ trợ | Không tự chia lệnh |
| PAY-07 | Thanh toán một phần được hỗ trợ | Lưu số tiền đã trả và phần còn lại |
| REC-01 | Đối soát số lần gửi và số chỉ thị | Retry không làm tăng số chỉ thị duy nhất |
| REC-02 | Đối soát khoản giữ | Không có hold trùng hoặc hold tồn sai trạng thái |
| REC-03 | Đối soát số dư/hạn mức | Ledger, available, used và reserved nhất quán |
| REC-04 | Đối soát clearing/settlement | Phân biệt sent, accepted và settled |
| REC-05 | UNKNOWN qua ngày | Có mã, tuổi tồn, chủ xử lý và hạn tra soát |
| REC-06 | Sao kê tải lại | Không nhân đôi bút toán |
| SLA-01 | Phản hồi tiếp nhận | Đạt p95/p99 đã thống nhất |
| SLA-02 | Tra cứu trạng thái | Hiển thị đúng mốc nghiệp vụ mới nhất |
| SLA-03 | Giao dịch vượt SLA clearing | Có trạng thái chờ và tra soát |
| SLA-04 | Tải cao | Không đánh đổi tính đúng số dư/hạn mức để tăng tốc |

## 20. Kết luận mẫu hồ sơ

Tài khoản CUS-AP-081 có số dư kế toán 100 triệu VND, khoản giữ khác 10 triệu, số dư khả dụng 90 triệu. Hạn mức chuyển ngày 100 triệu đã dùng 20 triệu, còn 80 triệu. Hai chỉ thị độc lập A 50 triệu và B 45 triệu đến gần như đồng thời. Mỗi lệnh riêng lẻ có vẻ đủ điều kiện nếu kiểm tra trên cùng trạng thái ban đầu, nhưng tổng nhu cầu 95 triệu vượt số dư khả dụng và hạn mức còn lại.

Ngân hàng dành 50 triệu cho A trước. Sau reserve, số dư kế toán vẫn 100 triệu, số dư khả dụng còn 40 triệu, hạn mức đang giữ 50 triệu và hạn mức còn lại 30 triệu. B cần 45 triệu nên không đủ điều kiện; B được từ chối hoặc chờ theo chính sách sản phẩm. Khi A được ghi Nợ, ledger còn 50 triệu, khoản giữ A được giải phóng, available còn 40 triệu, hạn mức đã dùng 70 triệu và còn 30 triệu. Khi clearing quyết toán, ngân hàng ghi Nợ phải trả và ghi Có tài khoản settlement; không ghi Nợ khách hàng lần nữa.

Mobile Banking timeout và khách tra cứu A từ Internet Banking không tạo giao dịch mới. Cùng business transaction ID TX-AP-20270630-501 phải trả trạng thái gốc: đã giữ, đã ghi Nợ, đang chờ clearing hoặc đã quyết toán. Nếu clearing timeout sau khi nhận lệnh, giao dịch ở trạng thái chưa rõ kết quả và được tra cứu theo mã tham chiếu; không gửi một lệnh mới với mã khác.

Hồ sơ chỉ được đóng khi từng chỉ thị có trạng thái cuối hoặc khoản tồn được chuyển sang danh sách theo dõi; số dư khách hàng, khoản giữ, hạn mức, phải trả clearing và tài khoản settlement khớp với bằng chứng. Tốc độ tiếp nhận chỉ được coi là đạt khi ngân hàng vẫn giữ được tính đúng của số dư, quyền phê duyệt và khả năng xác định kết quả thanh toán của từng giao dịch.

## 21. Những điểm cần nhớ

- Tiếp nhận, xác thực, reserve, ghi sổ, gửi clearing, quyết toán và hoàn tất là các mốc khác nhau.
- Khi lượng chỉ thị đến vượt năng lực hoàn tất, hàng đợi tăng; cần điều tiết và thông báo trạng thái chính xác.
- Chỉ thị QUEUED chưa mặc nhiên làm giảm số dư khả dụng hoặc hạn mức.
- Khoản giữ phải gắn với business transaction ID và chỉ tạo một lần.
- Số dư khả dụng và hạn mức phải được kiểm tra lại trên trạng thái mới nhất khi nhiều lệnh đồng thời.
- RESERVED chuyển POSTED là chuyển trạng thái giữ thành ghi sổ, không được trừ khả dụng hai lần.
- Hạn mức có phần đã dùng và phần đang giữ; không tính trùng cùng một giao dịch.
- Quyền phê duyệt, xác thực và maker-checker không được bỏ qua vì tải cao.
- Ưu tiên hàng đợi không được vượt qua kiểm soát bắt buộc hoặc làm nhóm khác chờ vô hạn.
- Retry cùng mã chỉ có một hiệu lực tài chính; hai chỉ thị độc lập có mã và xác nhận riêng được đánh giá riêng.
- Timeout sau khi gửi clearing là UNKNOWN cho đến khi có bằng chứng cuối.
- Thanh toán gộp/ròng có cách quyết toán khác nhau nhưng từng giao dịch gốc vẫn phải truy vết.
- Không báo thành công khi mới tiếp nhận, giữ tiền hoặc gửi lệnh.
- Đối soát cuối ngày phải nối số lần gửi, chỉ thị duy nhất, bút toán, khoản giữ, hạn mức, clearing và sao kê.
- SLA phản hồi kênh khác SLA quyết toán của hệ thống thanh toán/đối tác.
- Không đánh đổi tính đúng của số dư và khả năng tra soát để đạt chỉ tiêu tốc độ.
