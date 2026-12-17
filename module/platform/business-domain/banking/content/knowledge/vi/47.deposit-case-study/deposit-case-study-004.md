# Xử lý khoản giữ tiền phát sinh trước yêu cầu rút tiền

Khách hàng có thể yêu cầu rút tiền trong khi tài khoản tiền gửi đã có một khoản giữ chỗ được tạo từ trước. Ngân hàng phải xác định khoản giữ đó phát sinh từ giao dịch nào, còn hiệu lực hay không, và có quyền giải phóng hay không trước khi chấp nhận lệnh rút. Nếu chỉ nhìn số dư sổ cái, ngân hàng có thể chi vượt số tiền khả dụng. Nếu tự giải phóng khoản giữ để đáp ứng yêu cầu rút, ngân hàng có thể làm mất bảo đảm của một lệnh thanh toán đang xử lý hoặc vi phạm phong tỏa/cầm cố.

Bài thực hành này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Thực hành tiền gửi**. Trọng tâm là phân tích hồ sơ khoản giữ tiền, số dư sổ cái, số dư khả dụng, quyền rút tiền, trạng thái lệnh, bút toán và cách đối soát. Kiến thức BA cơ bản không được lặp lại. Các ví dụ tập trung vào quy tắc tiền gửi, biến động số dư, ngoại lệ, quyền phê duyệt và tiêu chí nghiệm thu.

## 1. Tình huống nghiệp vụ

Ngân hàng quản lý tài khoản tiền gửi thanh toán của khách hàng cá nhân. Tài khoản đang có một khoản giữ chỗ được tạo trước khi khách hàng đến quầy yêu cầu rút tiền.

### Dữ kiện tại thời điểm khách hàng yêu cầu rút

| Thuộc tính | Giá trị |
|---|---|
| Khách hàng | CIF-10028 |
| Tài khoản tiền gửi | DDA-008812 |
| Đồng tiền | VND |
| Trạng thái tài khoản | Đang hoạt động |
| Số dư sổ cái | 500.000.000 |
| Khoản giữ tiền có trước | 120.000.000 |
| Mã khoản giữ | HOLD-900 |
| Lý do giữ | Giữ chỗ cho lệnh thanh toán PAY-730 đang chờ kết quả |
| Trạng thái PAY-730 | Đã tiếp nhận, đang chờ xác nhận từ tuyến thanh toán |
| Bút toán ghi Nợ PAY-730 | Chưa phát sinh |
| Phong tỏa pháp lý khác | 0 |
| Hạn mức thấu chi | 0 |
| Yêu cầu của khách hàng | Rút tiền mặt 450.000.000 |

Giả định khách hàng đã được xác minh danh tính, người yêu cầu có quyền rút, quầy có đủ tiền mặt và các giới hạn rút tiền khác đều đạt. Khoản 120 triệu là hold cho một lệnh thanh toán đang chờ, chưa phải bút toán ghi Nợ. Nếu hồ sơ thực tế cho thấy đây là phong tỏa pháp lý hoặc tài sản cầm cố, phải áp dụng nhánh xử lý tương ứng ở các phần sau.

### Câu hỏi cần giải quyết

1. Khách hàng có thể rút đủ 450 triệu không?
2. Ngân hàng có được tự giải phóng HOLD-900 để trả đủ tiền không?
3. Nếu sản phẩm cho phép rút một phần, số tiền tối đa có thể trả là bao nhiêu?
4. Nếu khách hàng không đồng ý rút một phần, giao dịch phải có kết quả nào?
5. Khi PAY-730 thành công, bị từ chối hoặc chưa rõ kết quả, hold và số dư thay đổi ra sao?
6. Bút toán nào được ghi khi trả tiền mặt, khi thanh toán PAY-730 và khi giải phóng hold?

## 2. Tính số dư khả dụng trước khi rút

Khoản giữ chỗ còn hiệu lực làm giảm số tiền khách hàng có thể sử dụng, dù chưa làm giảm số dư sổ cái.

\[
\text{Số dư khả dụng}
=\text{Số dư sổ cái}
-\text{Hold còn hiệu lực}
-\text{Phong tỏa hợp lệ}
\]

Thay dữ kiện:

\[
500.000.000-120.000.000-0=380.000.000\text{ VND}
\]

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 500.000.000 |
| Hold HOLD-900 | (120.000.000) |
| Phong tỏa khác | 0 |
| **Số dư khả dụng** | **380.000.000** |
| Khách hàng yêu cầu rút | 450.000.000 |
| **Phần vượt số dư khả dụng** | **70.000.000** |

Khách hàng thiếu 70 triệu khả dụng để rút đủ 450 triệu. Số dư sổ cái 500 triệu không phải căn cứ duy nhất để duyệt chi.

## 3. Xác định đúng bản chất khoản giữ tiền

Không phải mọi khoản hold đều có cùng quyền giải phóng. Trước khi quyết định rút tiền, giao dịch viên phải mở đúng hồ sơ hold và xác định căn cứ.

| Loại khoản giữ | Ví dụ | Quyền giải phóng |
|---|---|---|
| Giữ chỗ cho giao dịch đang xử lý | Chuyển khoản, thanh toán hóa đơn, giao dịch thẻ | Theo trạng thái lệnh gốc và quy tắc hủy/timeout |
| Giữ chỗ cho lệnh rút tiền đã được chấp nhận | Khách hàng đã lập lệnh rút tại quầy/kênh số | Theo đúng lệnh rút gốc; tránh trả tiền hai lần |
| Phong tỏa theo yêu cầu hợp lệ | Cơ quan có thẩm quyền hoặc quyết định theo quy định | Chỉ giải phóng khi có căn cứ và thẩm quyền tương ứng |
| Cầm cố/ký quỹ bảo đảm nghĩa vụ | Tiền gửi bảo đảm khoản vay/bảo lãnh | Theo hợp đồng bảo đảm, điều kiện giải chấp và phê duyệt |
| Giữ chỗ nghiệp vụ có thời hạn | Một số nghiệp vụ thu/chi đang chờ xác nhận | Theo thời hạn và trạng thái đã được quy định |

HOLD-900 trong tình huống chính là giữ chỗ cho PAY-730. Ngân hàng chưa nhận được kết quả cuối từ tuyến thanh toán nên không được coi hold đã hết hiệu lực chỉ vì khách hàng muốn rút tiền.

### Hồ sơ hold tối thiểu

- Mã hold và mã giao dịch nguồn.
- Tài khoản, CIF và đồng tiền.
- Số tiền giữ ban đầu và số tiền còn giữ.
- Thời điểm tạo, thời điểm hết hạn dự kiến và thời điểm cập nhật gần nhất.
- Lý do và căn cứ nghiệp vụ.
- Trạng thái giao dịch gốc.
- Người/đơn vị tạo hold và thẩm quyền.
- Lịch sử tăng, giảm, chuyển thành ghi Nợ hoặc giải phóng.
- Liên kết đến journal nếu đã phát sinh bút toán.

Không giải phóng hold chỉ dựa trên mô tả miệng của khách hàng hoặc vì một trường trạng thái không được cập nhật. Phải kiểm tra giao dịch gốc và bằng chứng xác nhận.

## 4. Quyết định đối với yêu cầu rút 450 triệu

Với số dư khả dụng 380 triệu, ngân hàng có ba kết quả nghiệp vụ tùy chính sách sản phẩm và lựa chọn của khách hàng.

| Điều kiện | Kết quả |
|---|---|
| Sản phẩm cho phép rút một phần và khách hàng đồng ý nhận 380 triệu | Chấp nhận rút 380 triệu; 70 triệu còn thiếu không được chi |
| Sản phẩm cho phép rút một phần nhưng khách hàng không đồng ý giảm số tiền | Từ chối yêu cầu 450 triệu; giữ nguyên HOLD-900 |
| Sản phẩm không cho phép rút một phần | Từ chối yêu cầu 450 triệu; giữ nguyên HOLD-900 |

Không tự động trả 380 triệu khi khách hàng đã yêu cầu 450 triệu nếu khách hàng chưa chấp thuận thay đổi số tiền. Việc trả một phần là quyết định của khách hàng theo điều kiện sản phẩm và phải được lưu trong chứng từ.

### Kết quả đề xuất cho tình huống chính

Giả sử sản phẩm cho phép rút một phần và khách hàng xác nhận đồng ý nhận 380 triệu:

- Số tiền rút được chấp nhận: 380.000.000 VND.
- Số tiền yêu cầu ban đầu không được đáp ứng: 70.000.000 VND.
- HOLD-900 tiếp tục giữ 120.000.000 VND cho PAY-730.
- Ngân hàng tạo mã lệnh rút riêng, ví dụ WD-501.
- Ngân hàng giữ chỗ WD-501 trong lúc hoàn tất giao dịch tại quầy.
- Chỉ trả tiền sau khi kiểm tra quyền, chứng từ, tiền mặt và trạng thái ghi nhận theo quy trình.

## 5. Trình tự xử lý tại quầy

1. Nhận yêu cầu rút 450 triệu và xác minh khách hàng/người được ủy quyền.
2. Tra cứu DDA-008812 và xác nhận trạng thái tài khoản.
3. Lấy số dư sổ cái, toàn bộ hold và phong tỏa còn hiệu lực.
4. Mở hồ sơ HOLD-900, tra cứu PAY-730 và xác định chưa có kết quả cuối.
5. Tính số dư khả dụng 380 triệu.
6. Kiểm tra quy tắc rút một phần của sản phẩm và các giới hạn rút tiền.
7. Thông báo số tiền có thể rút và phần yêu cầu chưa đáp ứng.
8. Ghi nhận khách hàng đồng ý hoặc không đồng ý rút một phần.
9. Nếu đồng ý, tạo lệnh rút WD-501 với số tiền 380 triệu; nếu không, từ chối yêu cầu 450 triệu.
10. Giữ chỗ số tiền rút WD-501 để ngăn một lệnh khác dùng cùng số dư.
11. Hoàn tất kiểm tra/chữ ký và trả tiền theo trạng thái giao dịch.
12. Ghi nhận journal và biên nhận; giải phóng hold WD-501 khi chuyển sang posting theo quy tắc.
13. Giữ HOLD-900 cho đến khi PAY-730 có kết quả cuối đủ căn cứ.
14. Đối soát số dư, hold, tiền mặt, journal và trạng thái PAY-730.

## 6. Trạng thái của hai khoản giữ tiền

Sau khi khách hàng đồng ý rút 380 triệu, tài khoản có thể đồng thời có hai khoản giữ với mục đích khác nhau:

| Mã | Số tiền | Mục đích | Trạng thái |
|---|---:|---|---|
| HOLD-900 | 120.000.000 | Lệnh thanh toán PAY-730 | Pending, giữ nguyên |
| WD-HOLD-501 | 380.000.000 | Lệnh rút tiền WD-501 | Reserved cho đến khi trả tiền/ghi sổ |
| **Tổng hold** | **500.000.000** |  |  |

Trong giai đoạn cả hai hold còn hiệu lực:

\[
500.000.000-120.000.000-380.000.000=0
\]

Số dư khả dụng bằng 0. Đây là kết quả đúng vì toàn bộ 500 triệu đã được dành cho hai nghĩa vụ riêng, dù một nghĩa vụ chưa ghi Nợ.

Khi WD-501 được ghi Nợ 380 triệu, WD-HOLD-501 được giải phóng khỏi số tiền đang giữ. HOLD-900 vẫn còn 120 triệu. Không được vừa giảm số dư sổ cái 380 triệu vừa tiếp tục trừ WD-HOLD-501 thêm lần nữa.

## 7. Biến động số dư theo từng thời điểm

### Trước yêu cầu rút

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 500.000.000 |
| HOLD-900 | 120.000.000 |
| WD-HOLD-501 | 0 |
| Số dư khả dụng | 380.000.000 |

### Sau khi chấp nhận rút một phần và giữ chỗ WD-501

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 500.000.000 |
| HOLD-900 | 120.000.000 |
| WD-HOLD-501 | 380.000.000 |
| Số dư khả dụng | 0 |

### Sau khi trả tiền mặt và ghi Nợ 380 triệu

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 120.000.000 |
| HOLD-900 | 120.000.000 |
| WD-HOLD-501 | 0 |
| Số dư khả dụng | 0 |

### Nếu PAY-730 được thanh toán thành công

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái trước khi PAY-730 ghi Nợ | 120.000.000 |
| PAY-730 ghi Nợ | (120.000.000) |
| Số dư sổ cái sau PAY-730 | 0 |
| HOLD-900 sau khi chuyển thành ghi Nợ | 0 |
| Số dư khả dụng | 0 |

### Nếu PAY-730 bị từ chối và hold được giải phóng

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 120.000.000 |
| HOLD-900 sau giải phóng | 0 |
| Số dư khả dụng | 120.000.000 |

Giải phóng hold không làm tăng số dư sổ cái. Nó chỉ làm số dư khả dụng tăng vì khoản tiền không còn bị giữ.

## 8. Nếu khách hàng không đồng ý rút một phần

Khách hàng yêu cầu 450 triệu và từ chối phương án 380 triệu:

- Lệnh rút WD-501 không được tạo ở trạng thái accepted/posted.
- Nếu đã tạo bản nháp hoặc giữ chỗ tạm thời, phải hủy và giải phóng đúng hold của lệnh rút sau khi xác nhận chưa chi tiền.
- HOLD-900 vẫn còn 120 triệu.
- Số dư sổ cái vẫn 500 triệu.
- Số dư khả dụng vẫn 380 triệu.
- Không ghi Nợ tài khoản tiền gửi và không ghi Có tiền mặt.
- Không thu phí rút tiền cho phần giao dịch chưa thực hiện, trừ khi biểu phí/hợp đồng quy định rõ phí yêu cầu riêng.

Nếu khách hàng muốn rút đủ 450 triệu, họ có thể yêu cầu hủy PAY-730 nếu lệnh còn được phép hủy. Ngân hàng chỉ giải phóng HOLD-900 sau khi xác nhận PAY-730 đã hủy/không thể tiếp tục thanh toán theo quy tắc tuyến. Nếu lệnh đã gửi đi hoặc chưa rõ kết quả, phải tra soát trước.

## 9. Xử lý khi lệnh thanh toán gốc có kết quả

HOLD-900 phải được xử lý theo trạng thái của PAY-730, không theo mong muốn rút tiền của khách hàng.

| Kết quả PAY-730 | Xử lý hold | Tác động tài khoản sau khi WD-501 đã rút 380 triệu |
|---|---|---|
| Thành công, ghi Nợ 120 triệu | Chuyển hold thành sử dụng/ghi Nợ; giải phóng trạng thái hold | Số dư sổ cái từ 120 triệu về 0 |
| Bị từ chối trước ghi Nợ | Giải phóng HOLD-900 | Số dư sổ cái 120 triệu, khả dụng 120 triệu |
| Khách hàng hủy hợp lệ trước khi gửi | Giải phóng sau khi xác nhận hủy có hiệu lực | Số dư sổ cái 120 triệu, khả dụng 120 triệu |
| Đã gửi, chưa rõ settlement | Tiếp tục giữ và tra soát | Số dư sổ cái 120 triệu, khả dụng 0 |
| Return sau khi đã ghi Nợ | Ghi nhận tiền hoàn theo số tiền thực nhận; đối chiếu tham chiếu gốc | Số dư tăng theo khoản hoàn thực tế |
| Return một phần | Chỉ ghi nhận phần hoàn thực nhận | Phần còn lại tiếp tục theo dõi |

Không giải phóng hold chỉ vì hết thời gian phản hồi nếu ngân hàng chưa xác định lệnh có thể tiếp tục được thanh toán hay không. Timeout không phải bằng chứng giao dịch thất bại.

## 10. Phân biệt hold giao dịch với phong tỏa/cầm cố tiền gửi

Nếu khoản 120 triệu không phải hold thanh toán mà là phong tỏa hoặc cầm cố, quyền rút có thể khác đáng kể.

### Phong tỏa pháp lý

- Xác định văn bản/quyết định, phạm vi tài khoản và số tiền bị phong tỏa.
- Kiểm tra ngày hiệu lực, cơ quan ban hành và điều kiện giải tỏa.
- Không giải phóng theo yêu cầu đơn phương của khách hàng.
- Nếu chỉ phong tỏa một phần, phần không bị phong tỏa có thể được xem xét rút theo quy tắc tài khoản và các hạn chế khác.
- Mọi thay đổi phải có người có thẩm quyền, chứng từ và dấu vết.

### Tiền gửi cầm cố/ký quỹ

- Kiểm tra hợp đồng bảo đảm và nghĩa vụ được bảo đảm.
- Xác định tài sản bảo đảm là toàn bộ khoản tiền gửi hay chỉ một phần.
- Kiểm tra tỷ lệ bảo đảm, dư nợ/nghĩa vụ còn lại và điều kiện giải chấp.
- Nếu toàn bộ khoản tiền gửi bị ràng buộc, không tự cho rút phần còn lại chỉ vì phép tính số dư khả dụng cho ra một số dương.
- Nếu chỉ một phần được cầm cố và hợp đồng cho phép rút phần còn lại, phải đánh giá lại khả năng bảo đảm và có phê duyệt cần thiết.

### Ví dụ

Khoản tiền gửi có gốc 500 triệu, trong đó 120 triệu được cầm cố riêng để bảo đảm nghĩa vụ. Nếu hợp đồng cho phép giải ngân/rút phần không cầm cố và tỷ lệ bảo đảm vẫn đạt, khách hàng có thể được xem xét rút tối đa 380 triệu. Nếu hợp đồng quy định toàn bộ khoản tiền gửi là tài sản bảo đảm không được tất toán từng phần, yêu cầu rút phải bị từ chối cho đến khi có giải chấp hợp lệ.

Không suy luận quyền rút chỉ từ số tiền hold. Phạm vi quyền được quyết định bởi căn cứ pháp lý/hợp đồng và chính sách sản phẩm.

## 11. Nếu tài khoản là tiền gửi có kỳ hạn

Đối với tiền gửi có kỳ hạn, ngoài số dư khả dụng còn phải kiểm tra điều khoản tất toán trước hạn và quyền rút một phần.

Các câu hỏi nghiệp vụ:

- Sản phẩm có cho rút một phần gốc không?
- Phần gốc còn lại có tiếp tục giữ kỳ hạn cũ không?
- Lãi phần rút trước hạn áp dụng mức nào?
- Phần gốc còn lại có giữ lãi suất ban đầu hay chuyển sang điều kiện khác?
- Khoản cầm cố/hold có bao phủ toàn bộ hợp đồng tiền gửi không?
- Có cần người nhận bảo đảm đồng ý trước khi rút?
- Phí hoặc khoản phạt tất toán có áp dụng không?

Nếu sản phẩm không cho rút một phần, không thể tự áp dụng phép tính 500 triệu trừ hold 120 triệu để chi 380 triệu. Khi đó khách hàng có thể phải tất toán toàn bộ nếu được phép; nhưng nếu khoản tiền gửi đang bị cầm cố hoặc phong tỏa, việc tất toán cũng có thể bị hạn chế.

Với sản phẩm cho rút một phần, phải tách rõ phần gốc được rút và phần gốc còn lại. Lãi phải tính theo điều khoản cho từng phần, không tính toàn bộ khoản tiền gửi theo một mức lãi suất giả định.

## 12. Lãi đã tích lũy và số tiền được rút

Lãi tạm tính chưa được ghi Có vào tài khoản không mặc nhiên là số dư có thể rút.

Ví dụ khoản tiền gửi có:

- Gốc ghi sổ: 500 triệu VND.
- Lãi tạm tính đến ngày yêu cầu: 6 triệu VND.
- Hold trên gốc: 120 triệu VND.
- Số dư khả dụng từ gốc: 380 triệu VND.

Nếu lãi 6 triệu chưa đến kỳ trả hoặc chưa được ghi Có, ngân hàng không cộng 6 triệu vào số tiền có thể chi. Nếu sản phẩm cho phép trả lãi cùng lúc khi rút/tất toán, số lãi phải được tính lại theo ngày giá trị, kỳ hạn và quy tắc rút trước hạn.

Khi giao dịch được thực hiện:

- Tách gốc được rút khỏi lãi được trả.
- Tách lãi đã ghi Có khỏi lãi dự thu/chưa đến hạn.
- Không trả lãi dự kiến như một khoản tiền đã thuộc quyền sử dụng nếu điều kiện chưa đạt.
- Lưu ngày giá trị và cách tính lãi để có thể đối soát.

## 13. Phí rút tiền và khoản khấu trừ

Phí chỉ được tính theo biểu phí và sự kiện thực tế.

| Trường hợp | Cách xử lý |
|---|---|
| Yêu cầu 450 triệu bị từ chối toàn bộ | Không thu phí rút đã thực hiện nếu biểu phí không quy định phí yêu cầu riêng |
| Khách hàng đồng ý rút 380 triệu | Tính phí theo số tiền/sản phẩm/kênh thực tế được thực hiện |
| Tất toán trước hạn | Áp dụng quy tắc lãi/phí của sản phẩm |
| Hold bị giải phóng sau khi lệnh gốc thất bại | Không thu phí rút từ việc giải phóng hold |
| Có phí xử lý lệnh thanh toán PAY-730 | Đối chiếu phí riêng với giao dịch gốc; không gộp vào hold gốc |

Biên nhận cần thể hiện gốc rút, lãi trả (nếu có), phí, thuế và số tiền mặt thực giao. Không giảm số tiền gốc rút bằng một khoản phí không có căn cứ.

## 14. Bút toán khi tạo hold, rút tiền và thanh toán lệnh gốc

Sơ đồ tài khoản thực tế phụ thuộc ngân hàng. Các bút toán sau minh họa theo góc nhìn kế toán ngân hàng, với tiền gửi khách hàng là một khoản nợ phải trả của ngân hàng.

### 14.1. Tạo HOLD-900 cho PAY-730

Giả định hold là giữ chỗ nghiệp vụ, chưa ghi Nợ:

- Tạo hồ sơ hold 120 triệu trong sổ theo dõi hold/sub-ledger.
- Số dư sổ cái tiền gửi không đổi.
- Không ghi journal Nợ/Có tiền gửi tại thời điểm chỉ giữ chỗ.
- Số dư khả dụng giảm từ 500 triệu xuống 380 triệu.

### 14.2. Tạo WD-HOLD-501 cho khoản rút 380 triệu

- Ghi hồ sơ giữ chỗ 380 triệu gắn WD-501.
- Số dư sổ cái vẫn 500 triệu.
- Tổng hold là 500 triệu.
- Số dư khả dụng bằng 0.

### 14.3. Trả tiền mặt và ghi Nợ khoản tiền gửi

Khi đã hoàn tất điều kiện trả tiền và ghi nhận giao dịch:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-WD-501 | Tiền gửi thanh toán khách hàng | 380.000.000 |  |
| JRN-WD-501 | Tiền mặt tại quỹ |  | 380.000.000 |
| **Tổng** |  | **380.000.000** | **380.000.000** |

WD-HOLD-501 được giải phóng/chuyển trạng thái sử dụng đúng một lần. Số dư sổ cái còn 120 triệu, HOLD-900 còn 120 triệu, số dư khả dụng bằng 0.

### 14.4. PAY-730 được thanh toán thành công

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-PAY-730 | Tiền gửi thanh toán khách hàng | 120.000.000 |  |
| JRN-PAY-730 | Tài khoản clearing/thanh toán |  | 120.000.000 |
| **Tổng** |  | **120.000.000** | **120.000.000** |

HOLD-900 được chuyển thành khoản đã sử dụng và giải phóng trạng thái hold. Số dư sổ cái còn 0. Không ghi thêm một journal chỉ để xóa hold.

### 14.5. PAY-730 bị từ chối và hold được giải phóng

- Cập nhật PAY-730 sang rejected/cancelled theo bằng chứng.
- Giải phóng HOLD-900.
- Không ghi Nợ tiền gửi 120 triệu.
- Không ghi Có tiền mặt hoặc clearing.
- Số dư sổ cái vẫn 120 triệu sau khi khách hàng đã rút 380 triệu.
- Số dư khả dụng tăng từ 0 lên 120 triệu.

Giải phóng hold là thay đổi trạng thái giữ chỗ, không phải một giao dịch tiền mới.

## 15. Trường hợp lệnh rút bị timeout hoặc không rõ đã trả tiền chưa

Giao dịch rút tại quầy có thể bị gián đoạn sau khi hệ thống nhận lệnh, giữ chỗ hoặc ghi Nợ nhưng trước khi giao dịch viên nhận được xác nhận cuối.

Không được lập lệnh rút mới ngay khi không thấy phản hồi.

### Các trạng thái cần phân biệt

- Đã tiếp nhận yêu cầu rút.
- Đã giữ chỗ số tiền rút.
- Đã được phê duyệt.
- Đã ghi Nợ tài khoản.
- Đã xuất tiền khỏi quỹ.
- Đã giao tiền cho khách hàng và có xác nhận nhận tiền.
- Đã hủy trước khi ghi Nợ.
- Đã ghi Nợ nhưng chưa xác định tiền đã giao hay chưa.

Nếu journal ghi Nợ nhưng chưa có bằng chứng tiền đã giao, phải kiểm tra quỹ, chứng từ chi tiền và nhật ký giao dịch. Nếu xác nhận tiền chưa giao, xử lý hoàn/đảo theo quy trình có thẩm quyền. Nếu tiền đã giao, trả trạng thái giao dịch gốc; không trả thêm lần nữa.

Nếu chỉ giữ chỗ nhưng chưa ghi Nợ và khách hàng hủy hợp lệ, giải phóng WD-HOLD-501 sau khi xác nhận hủy. HOLD-900 cho PAY-730 vẫn được giữ nguyên.

## 16. Phân biệt retry một lệnh rút và hai yêu cầu rút độc lập

### Một lệnh bị gửi lại

Khách hàng lập WD-501 rút 380 triệu. Giao dịch đã được trả tiền và ghi Nợ nhưng màn hình bị timeout. Kênh hoặc nhân viên gửi lại cùng WD-501:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh rút | WD-501 | WD-501 |
| Khóa chống gửi trùng | IDEM-WD-501 | IDEM-WD-501 |
| Request ID | REQ-WD-01 | REQ-WD-02 |
| Tài khoản | DDA-008812 | DDA-008812 |
| Số tiền | 380.000.000 | 380.000.000 |
| Journal ghi Nợ | Một lần | 0 bổ sung |
| Tiền mặt đã giao | Một lần | 0 bổ sung |
| Tác động hold/hạn mức | Một lần | 0 bổ sung |

Lần gửi lại phải trả trạng thái WD-501. Không tạo journal ghi Nợ thứ hai, không xuất tiền mặt lần hai và không tạo hold mới.

### Hai yêu cầu rút độc lập

Sau khi PAY-730 vẫn pending và số dư khả dụng còn 380 triệu, khách hàng tạo hai yêu cầu riêng:

- WD-601: rút 250 triệu.
- WD-602: rút 200 triệu.

Đây là hai chỉ thị độc lập nếu khách hàng đã xác nhận riêng từng yêu cầu. Tổng số tiền là 450 triệu, vượt 380 triệu khả dụng. Nếu WD-601 giữ chỗ trước, khả dụng còn 130 triệu và WD-602 bị từ chối do thiếu 70 triệu. Nếu WD-602 giữ chỗ trước, khả dụng còn 180 triệu và WD-601 bị từ chối do thiếu 70 triệu.

Không gộp hai yêu cầu thành một lệnh 450 triệu, và cũng không coi một yêu cầu là retry chỉ vì cùng CIF/tài khoản.

### Dấu hiệu xác định

- Mã lệnh rút gốc và khóa chống gửi trùng.
- Chỉ thị khách hàng/chứng từ ký xác nhận.
- Request ID và lịch sử gửi lại.
- Tài khoản, số tiền, đồng tiền và kênh.
- Thời điểm nhận, chấp nhận, giữ chỗ, ghi Nợ và trả tiền.
- Biên nhận tiền mặt và mã journal.

Request ID khác nhau không đủ để kết luận là hai yêu cầu độc lập. Hai yêu cầu cùng số tiền cũng không đủ để kết luận là retry.

### Đối chiếu lệnh chuyển tiền PAY-730 bị gửi lại và hai lệnh độc lập

HOLD-900 đang giữ 120 triệu cho PAY-730. Nếu kênh gửi lại PAY-730 do timeout, ngân hàng phải nhận diện cùng chỉ thị gốc:

| Dấu vết | Lệnh gốc | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-730 | PAY-730 |
| Khóa chống gửi trùng | IDEM-PAY-730 | IDEM-PAY-730 |
| Request ID | REQ-PAY-01 | REQ-PAY-02 |
| Tài khoản nguồn/đích | ACC-01/ACC-02 | ACC-01/ACC-02 |
| Số tiền/đồng tiền | 120.000.000 VND | 120.000.000 VND |
| Hold | HOLD-900: 120 triệu | Không tạo hold mới |
| Ghi Nợ | Chỉ một lần nếu PAY-730 thành công | 0 bổ sung |

Lần gửi lại chỉ trả trạng thái PAY-730. HOLD-900 vẫn là một khoản giữ 120 triệu; không tăng thành 240 triệu và không ghi Nợ hai lần.

Nếu khách hàng tạo hai chỉ thị chuyển tiền riêng PAY-731 và PAY-732, hai lệnh phải được đối chiếu độc lập. Với số dư khả dụng 380 triệu sau HOLD-900, nếu PAY-731 là 250 triệu và PAY-732 là 200 triệu thì chỉ lệnh được giữ chỗ trước có thể được chấp nhận; lệnh còn lại thiếu 70 triệu. Hai lệnh có người thụ hưởng hoặc chỉ thị riêng không được gộp thành retry chỉ vì cùng tài khoản nguồn.

## 17. Hai yêu cầu rút đồng thời trên cùng tài khoản

Khi tải cao, hai quầy hoặc hai kênh có thể đồng thời kiểm tra cùng một số dư khả dụng.

Với 380 triệu khả dụng, hai yêu cầu độc lập 250 triệu và 200 triệu không thể cùng được giữ chỗ. Ngân hàng phải quyết định theo thứ tự chấp nhận có thể truy vết:

| Thứ tự | Hold được tạo trước | Khả dụng còn lại | Kết quả yêu cầu sau |
|---|---:|---:|---|
| Nhánh A | 250.000.000 | 130.000.000 | Rút 200 triệu bị từ chối |
| Nhánh B | 200.000.000 | 180.000.000 | Rút 250 triệu bị từ chối |

Không được để cả hai lệnh cùng dựa trên số dư ban đầu 380 triệu rồi cùng chi. Nếu một lệnh bị hủy trước khi trả tiền và chưa ghi Nợ, chỉ giải phóng hold của lệnh đó; lệnh còn lại có thể được đánh giá lại theo số dư mới.

## 18. Ảnh hưởng đến hạn mức và quyền rút

Ngoài số dư, ngân hàng cần kiểm tra:

- Hạn mức rút tiền mặt theo ngày/kênh/khách hàng.
- Giới hạn giao dịch tại quầy và giới hạn theo người được ủy quyền.
- Điều kiện chữ ký/chủ tài khoản đồng sở hữu.
- Hạn mức sản phẩm tiền gửi.
- Giới hạn theo hợp đồng bảo đảm hoặc phong tỏa.
- Trạng thái tài khoản và các hạn chế giao dịch.

Hold 120 triệu không phải là khoản đã sử dụng hạn mức rút tiền mặt, trừ khi chính sách sản phẩm quy định rõ. Lệnh rút 380 triệu được chấp nhận sẽ tiêu thụ hạn mức theo chu kỳ tương ứng. Retry WD-501 không tiêu thụ hạn mức lần hai; WD-601 và WD-602 là hai yêu cầu riêng và phải cộng dồn.

Quyền giải phóng hold phải tách khỏi quyền duyệt rút tiền. Giao dịch viên có thể có quyền lập lệnh rút nhưng không có quyền giải tỏa cầm cố hoặc phong tỏa pháp lý.

## 19. Thông tin cần thông báo cho khách hàng

Thông báo phải giải thích được số tiền có thể rút và lý do phần còn lại chưa thể chi, trong phạm vi được phép tiết lộ.

Ví dụ khi khách hàng đồng ý rút một phần:

> Tài khoản hiện có số dư 500.000.000 VND. Trong đó, 120.000.000 VND đang được giữ cho một giao dịch chưa có kết quả cuối. Số dư có thể sử dụng để rút hiện tại là 380.000.000 VND. Ngân hàng có thể thực hiện yêu cầu rút 380.000.000 VND nếu quý khách xác nhận đồng ý rút một phần.

Ví dụ khi khách hàng không đồng ý:

> Yêu cầu rút 450.000.000 VND chưa thể thực hiện vì số dư khả dụng hiện tại là 380.000.000 VND. Khoản giữ tiền hiện hữu vẫn được duy trì trong khi ngân hàng xác minh trạng thái giao dịch liên quan.

Không tiết lộ thông tin điều tra, dữ liệu người thụ hưởng hoặc nội dung hạn chế theo quy định. Không thông báo rằng khoản giữ đã được giải phóng khi chỉ mới gửi yêu cầu giải phóng.

## 20. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều yêu cầu rút tiền và truy vấn số dư có thể đến cùng lúc. Ngân hàng cần đo độ trễ nhưng không được đánh đổi tính đúng của số dư và quyền giữ tiền.

### Chỉ tiêu cần đo

- Thời gian tra cứu số dư sổ cái và hold.
- Thời gian tính số dư khả dụng.
- Thời gian xác minh trạng thái hold gốc.
- Thời gian kiểm tra quyền rút và hạn mức.
- Thời gian từ nhận yêu cầu đến accepted/rejected.
- Thời gian từ accepted đến ghi Nợ và trả tiền.
- Thời gian cập nhật số dư sau posting.
- Thời gian tra cứu lệnh timeout/unknown.

### Mục tiêu minh họa

| Nghiệp vụ | Điểm kết thúc | Mục tiêu ví dụ ở tải đỉnh |
|---|---|---|
| Tra cứu số dư và hold | Trả số dư sổ cái, hold và khả dụng | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Kiểm tra điều kiện rút | Trả kết quả đủ tiền/quyền/giới hạn | P95 ≤ 2 giây; P99 ≤ 5 giây |
| Chấp nhận lệnh rút | Trả accepted/rejected và mã tham chiếu | P95 ≤ 2 giây; P99 ≤ 5 giây |
| Cập nhật số dư sau ghi Nợ | Truy vấn phản ánh journal | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Tra cứu trạng thái hold | Trả trạng thái và số tiền còn giữ | P95 ≤ 1 giây; P99 ≤ 2 giây |

Các ngưỡng trên chỉ là ví dụ để xây dựng SLA. Ngân hàng cần xác định riêng SLA chi tiền tại quầy và thời gian chờ kết quả từ tuyến thanh toán bên ngoài.

### Điều kiện tính đúng

- Truy vấn sau khi tạo hold phải phản ánh hold đó.
- Kiểm tra số dư và tạo hold cho lệnh rút phải dựa trên cùng trạng thái tài chính có hiệu lực.
- Hai lệnh độc lập không được cùng sử dụng một phần số dư.
- Một lệnh retry không tạo hold, journal hoặc khoản chi lần hai.
- Khi hold chuyển thành ghi Nợ, không trừ hold thêm lần nữa.
- Khi giải phóng hold, số dư khả dụng chỉ tăng đúng số tiền được giải phóng.
- Hold PAY-730 vẫn tồn tại nếu trạng thái lệnh gốc chưa rõ.

## 21. Xử lý giao dịch chưa rõ kết quả

Nếu PAY-730 hoặc WD-501 bị timeout, ngân hàng cần tra cứu trước khi cho phép lặp lại thao tác.

### Với PAY-730

1. Tra cứu mã PAY-730 và HOLD-900.
2. Kiểm tra journal ghi Nợ, trạng thái gửi đi và phản hồi tuyến.
3. Nếu đã thanh toán, chuyển hold thành sử dụng và giải phóng trạng thái hold.
4. Nếu bị từ chối/hủy có hiệu lực, giải phóng hold.
5. Nếu đã gửi nhưng chưa rõ kết quả, tiếp tục giữ và mở tra soát.
6. Ghi nhận người xử lý, SLA và thời điểm phải xem xét lại.

### Với WD-501

1. Tra cứu mã lệnh rút và khóa chống gửi trùng.
2. Kiểm tra WD-HOLD-501, journal ghi Nợ và biên nhận tiền mặt.
3. Đối chiếu quỹ tiền mặt và xác nhận khách hàng đã nhận tiền hay chưa.
4. Nếu đã trả tiền, trả trạng thái WD-501 và không chi thêm.
5. Nếu chưa trả tiền và chưa ghi Nợ, hủy/giải phóng hold theo thẩm quyền.
6. Nếu đã ghi Nợ nhưng chưa rõ tiền đã giao, mở ngoại lệ tiền mặt; không tạo lệnh mới.
7. Khi có kết luận, ghi nhận hoàn/đảo hoặc xác nhận hoàn tất theo bằng chứng.

Mỗi giao dịch unknown phải có mã, số tiền, trạng thái, hold, người phụ trách, SLA và kết quả đối soát. Không để trạng thái unknown tự hết hạn rồi tự động trả lại toàn bộ tiền khi chưa có bằng chứng.

## 22. Đối soát cuối ngày

Đối soát phải xác nhận khoản giữ có trước, lệnh rút mới và các bút toán phát sinh không bị ghi nhận trùng.

### Dữ liệu cần đối chiếu

1. CIF và tài khoản tiền gửi.
2. Số dư sổ cái đầu/cuối ngày.
3. HOLD-900 và trạng thái PAY-730.
4. WD-HOLD-501 và trạng thái WD-501.
5. Các hold khác và phong tỏa hợp lệ.
6. Số dư khả dụng trước/sau từng sự kiện.
7. Journal ghi Nợ/ghi Có.
8. Sổ quỹ và biên nhận tiền mặt.
9. Hạn mức rút tiền và hạn mức theo sản phẩm.
10. Phí, lãi và ngày giá trị nếu có.
11. Lịch sử retry, hủy, timeout, return và reversal.
12. Người lập, người kiểm soát và người phê duyệt.

### Cầu nối số dư trong tình huống chính

Sau khi khách hàng rút 380 triệu:

\[
500.000.000-380.000.000=120.000.000\text{ VND}
\]

Số dư sổ cái còn 120 triệu; HOLD-900 còn 120 triệu; số dư khả dụng bằng 0.

Nếu PAY-730 thành công:

\[
120.000.000-120.000.000=0
\]

Nếu PAY-730 bị từ chối và hold được giải phóng, số dư sổ cái vẫn 120 triệu nhưng số dư khả dụng tăng lên 120 triệu.

### Câu hỏi đối soát

- HOLD-900 có gắn đúng PAY-730 và đúng 120 triệu không?
- PAY-730 đã có kết quả cuối hay vẫn pending/unknown?
- WD-501 có đúng số tiền khách hàng đồng ý rút không?
- Có biên nhận tiền mặt và journal tương ứng không?
- WD-HOLD-501 đã được chuyển trạng thái đúng một lần chưa?
- Có khoản hold nào bị giải phóng khi lệnh gốc chưa có kết quả không?
- Có lệnh rút retry nào tạo hai lần ghi Nợ hoặc hai lần chi tiền không?
- Hai lệnh rút độc lập có được kiểm tra cộng dồn không?
- Số dư khả dụng có khớp số dư sổ cái trừ hold/phong tỏa không?
- Phí và lãi có tính trên đúng số tiền thực hiện không?

## 23. Quyền phê duyệt và hồ sơ ngoại lệ

| Vai trò | Trách nhiệm |
|---|---|
| Giao dịch viên | Tiếp nhận yêu cầu, kiểm tra hồ sơ và lập lệnh rút |
| Kiểm soát viên | Kiểm tra số dư, hold, quyền rút, số tiền và chứng từ |
| Quản lý quầy | Phê duyệt ngoại lệ trong hạn mức được giao |
| Bộ phận thanh toán | Xác minh PAY-730 và trạng thái tuyến |
| Bộ phận quản lý tài sản bảo đảm | Xác minh cầm cố/ký quỹ và điều kiện giải chấp |
| Bộ phận pháp chế/tuân thủ | Xác nhận căn cứ phong tỏa và điều kiện giải tỏa khi cần |
| Kế toán/vận hành | Đối chiếu journal, quỹ và bút toán điều chỉnh |

Hồ sơ ngoại lệ cần có:

- Mã hold và mã lệnh rút.
- Tài khoản, CIF, số tiền và đồng tiền.
- Loại hold và căn cứ tạo.
- Số dư sổ cái, hold, phong tỏa và khả dụng.
- Yêu cầu rút ban đầu và số tiền khách hàng chấp thuận thực hiện.
- Trạng thái giao dịch gốc.
- Journal, biên nhận tiền mặt và chứng từ liên quan.
- Lý do giải phóng/từ chối/giữ nguyên hold.
- Người lập, người kiểm soát và người phê duyệt.
- Thời điểm và kết quả đối soát.

Người có quyền duyệt rút tiền không mặc nhiên có quyền giải chấp tài sản hoặc gỡ phong tỏa. Phải kiểm tra đúng thẩm quyền cho từng loại hold.

## 24. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| DEP-004-01 | Tra cứu số dư sổ cái | Lấy đúng số dư 500 triệu trước giao dịch |
| DEP-004-02 | Tra cứu hold hiện hữu | Nhận diện HOLD-900 số tiền 120 triệu |
| DEP-004-03 | Xác định nguồn hold | Liên kết HOLD-900 với PAY-730 |
| DEP-004-04 | Trạng thái lệnh gốc | Nhận biết PAY-730 đang pending/unknown, chưa có kết quả cuối |
| DEP-004-05 | Tính số dư khả dụng | Tính đúng 500 - 120 = 380 triệu |
| DEP-004-06 | Yêu cầu rút vượt khả dụng | Nhận diện yêu cầu 450 triệu vượt 70 triệu |
| DEP-004-07 | Rút một phần | Chỉ chấp nhận 380 triệu khi sản phẩm cho phép và khách hàng đồng ý |
| DEP-004-08 | Không đồng ý rút một phần | Từ chối yêu cầu 450 triệu, không ghi Nợ |
| DEP-004-09 | Sản phẩm không cho rút một phần | Từ chối hoặc xử lý tất toán theo đúng điều khoản |
| DEP-004-10 | Hold giao dịch pending | Không tự giải phóng khi chưa có kết quả PAY-730 |
| DEP-004-11 | Hold phong tỏa pháp lý | Chỉ giải phóng khi có căn cứ và đúng thẩm quyền |
| DEP-004-12 | Hold cầm cố/ký quỹ | Kiểm tra hợp đồng, phạm vi tài sản và điều kiện giải chấp |
| DEP-004-13 | Tạo hold lệnh rút | WD-HOLD-501 đúng 380 triệu, gắn WD-501 |
| DEP-004-14 | Số dư sau hold lệnh rút | Số dư khả dụng bằng 0 khi tổng hold là 500 triệu |
| DEP-004-15 | Ghi Nợ rút tiền | Journal ghi Nợ tiền gửi 380 triệu, Có tiền mặt 380 triệu |
| DEP-004-16 | Chuyển hold sang posting | Không trừ WD-HOLD-501 lần hai sau khi ghi Nợ |
| DEP-004-17 | PAY-730 thành công | Ghi Nợ tiền gửi 120 triệu và Có clearing đúng một lần |
| DEP-004-18 | PAY-730 bị từ chối | Giải phóng HOLD-900, không ghi Nợ tiền gửi |
| DEP-004-19 | PAY-730 unknown | Giữ hold và mở tra soát |
| DEP-004-20 | Return một phần | Chỉ ghi nhận số tiền thực nhận và giữ phần còn lại để tra soát |
| DEP-004-21 | Lãi tích lũy chưa ghi Có | Không cộng vào số dư khả dụng nếu chưa đủ điều kiện |
| DEP-004-22 | Lãi tất toán/rút trước hạn | Tính theo điều khoản sản phẩm và phần gốc thực hiện |
| DEP-004-23 | Phí rút | Tính theo biểu phí và giao dịch thực hiện |
| DEP-004-24 | Retry cùng lệnh rút/chuyển tiền | Không tạo hold, journal, ghi Nợ hoặc chi tiền lần hai |
| DEP-004-25 | Hai lệnh rút/chuyển độc lập | Đối chiếu riêng, cộng dồn số tiền và không vượt khả dụng |
| DEP-004-26 | Hai lệnh đồng thời | Chỉ chấp nhận lệnh được giữ chỗ hợp lệ trước |
| DEP-004-27 | Timeout tại quầy | Tra cứu journal/quỹ/biên nhận trước khi xử lý lại |
| DEP-004-28 | Quyền phê duyệt | Tách quyền rút tiền với quyền giải phóng hold/cầm cố/phong tỏa |
| DEP-004-29 | Đối soát cuối ngày | Số dư, hold, journal, quỹ và trạng thái lệnh gốc khớp |
| DEP-004-30 | Hồ sơ ngoại lệ | Có mã, căn cứ, người xử lý, SLA và phê duyệt |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — yêu cầu rút vượt số dư khả dụng**

- Số dư sổ cái 500 triệu, HOLD-900 120 triệu, khách hàng yêu cầu rút 450 triệu.
- Kết quả đạt: số dư khả dụng là 380 triệu; phần vượt là 70 triệu; không giải phóng HOLD-900 để đủ tiền.

**Tình huống 2 — khách hàng đồng ý rút một phần**

- Sản phẩm cho phép rút một phần và khách hàng đồng ý nhận 380 triệu.
- Kết quả đạt: tạo WD-501/WD-HOLD-501 380 triệu; sau ghi Nợ, sổ cái còn 120 triệu, hold cũ 120 triệu, khả dụng 0.

**Tình huống 3 — khách hàng từ chối rút một phần**

- Khách hàng giữ yêu cầu 450 triệu và không đồng ý giảm số tiền.
- Kết quả đạt: từ chối yêu cầu, không ghi Nợ, không trả tiền mặt, HOLD-900 vẫn 120 triệu.

**Tình huống 4 — PAY-730 thành công sau khi rút**

- WD-501 đã rút 380 triệu; PAY-730 sau đó được xác nhận thanh toán 120 triệu.
- Kết quả đạt: ghi Nợ 120 triệu đúng một lần; số dư sổ cái về 0; HOLD-900 được chuyển thành sử dụng/giải phóng trạng thái hold.

**Tình huống 5 — PAY-730 bị từ chối**

- WD-501 đã rút 380 triệu; PAY-730 bị từ chối trước ghi Nợ.
- Kết quả đạt: giải phóng HOLD-900; số dư sổ cái 120 triệu và khả dụng 120 triệu.

**Tình huống 6 — retry và hai lệnh chuyển tiền độc lập**

- PAY-730 120 triệu được gửi lại cùng mã/khóa chống gửi trùng; khách hàng tạo PAY-731 250 triệu và PAY-732 200 triệu với chỉ thị riêng khi số dư khả dụng là 380 triệu.
- Kết quả đạt: retry PAY-730 không tạo hold/ghi Nợ lần hai; PAY-731/PAY-732 được đối chiếu riêng, chỉ lệnh được giữ chỗ trước có thể được chấp nhận.

**Tình huống 7 — hold là tài sản cầm cố**

- Khoản 120 triệu thuộc hợp đồng cầm cố tiền gửi, không phải hold thanh toán.
- Kết quả đạt: kiểm tra phạm vi cầm cố và điều kiện giải chấp; không tự giải phóng theo yêu cầu rút; chỉ xem xét phần không bị ràng buộc nếu hợp đồng và sản phẩm cho phép.

## 25. Checklist xử lý khoản giữ tiền trước yêu cầu rút

Trước khi chấp nhận hoặc từ chối lệnh rút, xác nhận:

1. Tài khoản và CIF có đúng khách hàng không?
2. Người yêu cầu có quyền rút tiền không?
3. Tài khoản đang hoạt động hay có hạn chế?
4. Số dư sổ cái hiện tại là bao nhiêu?
5. Có những hold nào còn hiệu lực?
6. Mỗi hold gắn với giao dịch/căn cứ nào?
7. Hold là giữ chỗ thanh toán, phong tỏa hay cầm cố?
8. Trạng thái giao dịch gốc là pending, success, rejected hay unknown?
9. Có journal ghi Nợ cho giao dịch gốc chưa?
10. Hold có số tiền còn giữ khác số tiền ban đầu không?
11. Có phong tỏa hoặc hạn chế khác trên tài khoản không?
12. Số dư khả dụng sau khi trừ hold/phong tỏa là bao nhiêu?
13. Yêu cầu rút có vượt số dư khả dụng không?
14. Sản phẩm có cho rút một phần không?
15. Khách hàng có đồng ý số tiền rút một phần không?
16. Có điều kiện tất toán trước hạn hoặc cầm cố không?
17. Lãi đã được ghi Có hay mới chỉ là lãi tạm tính?
18. Phí rút/tất toán được tính theo quy tắc nào?
19. Lệnh rút có được giữ chỗ riêng và gắn mã giao dịch không?
20. Quyền giao dịch viên/kiểm soát viên có đủ không?
21. Có yêu cầu phê duyệt giải phóng hold riêng không?
22. Nếu timeout, đã tra cứu lệnh gốc, journal và biên nhận tiền mặt chưa?
23. Có nguy cơ retry cùng lệnh hoặc hai lệnh độc lập cùng sử dụng số dư không?
24. Bút toán Nợ/Có có khớp số tiền thực chi không?
25. Hold, số dư, quỹ tiền mặt và trạng thái giao dịch đã được đối soát chưa?

Khoản giữ tiền phát sinh trước yêu cầu rút chỉ được giải phóng theo đúng căn cứ và trạng thái của giao dịch gốc. Trong tình huống này, số dư khả dụng là **380 triệu VND**, nên yêu cầu rút 450 triệu chỉ có thể được thực hiện một phần nếu sản phẩm cho phép và khách hàng đồng ý. Ngân hàng phải giữ nguyên hold 120 triệu khi PAY-730 chưa có kết quả cuối, ghi nhận riêng lệnh rút và đối soát số dư, journal, tiền mặt cùng trạng thái thanh toán để bảo đảm không chi vượt tiền hoặc ghi Nợ hai lần.
