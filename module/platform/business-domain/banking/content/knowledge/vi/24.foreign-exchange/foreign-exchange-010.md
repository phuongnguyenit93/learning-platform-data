# Thực hành đối chiếu hai vế tiền của giao dịch đổi ngoại tệ

## 1. Bản chất nghiệp vụ và mục tiêu đối chiếu

Một giao dịch đổi ngoại tệ giữa hai tài khoản của khách hàng thường tạo ra hai vế tiền có quan hệ với nhau:

- **Vế tiền đi:** ghi Nợ tài khoản nguồn bằng loại tiền khách hàng bán hoặc dùng để mua ngoại tệ.
- **Vế tiền đến:** ghi Có tài khoản đích bằng loại tiền khách hàng nhận.

Hai vế là hai mặt của cùng một giao dịch đổi ngoại tệ. Chúng phải được liên kết bằng một mã giao dịch, cùng tỷ giá đã xác nhận, cùng số tiền quy đổi và cùng trạng thái thực hiện. Phí dịch vụ, thuế và các khoản thu khác cần được theo dõi riêng, không nhập nhằng với hai vế tiền gốc.

Ví dụ khách hàng dùng VND mua 1.000 USD. Ngân hàng ghi Nợ tài khoản VND theo tỷ giá bán USD đã chốt và ghi Có 1.000 USD vào tài khoản ngoại tệ. Nếu ngân hàng chỉ ghi Nợ VND mà chưa ghi Có USD, giao dịch chưa hoàn tất đầy đủ đối với khách hàng. Nếu ghi Có USD nhưng không ghi Nợ VND hoặc không có nguồn tiền hợp lệ, ngân hàng đã tạo ra sai lệch tài chính.

Đối chiếu hai vế nhằm trả lời:

1. Khách hàng đã yêu cầu đổi từ loại tiền nào sang loại tiền nào?
2. Tỷ giá nào đã được báo, khách hàng xác nhận và ngân hàng khóa cho giao dịch?
3. Số tiền gốc bị ghi Nợ là bao nhiêu và số tiền ngoại tệ được ghi Có là bao nhiêu?
4. Phí được thu riêng hay đã nằm trong giá quy đổi?
5. Hai vế đã được ghi sổ đầy đủ, đúng một lần và cùng giao dịch chưa?
6. Số dư, hạn mức và vị thế ngoại tệ của ngân hàng thay đổi ra sao?
7. Nếu chỉ một vế thành công hoặc kết quả chưa rõ, khoản tiền đang ở trạng thái nào và phải xử lý thế nào?

Nội dung tập trung vào giao dịch đổi ngoại tệ qua tài khoản khách hàng. Tỷ giá, mức phí, hạn mức, thời gian hiệu lực báo giá và cách ghi nhận kế toán thực tế phải theo sản phẩm, biểu phí, quy định ngoại hối và chính sách của ngân hàng. Các con số trong ví dụ là giả định học tập.

## 2. Hai vế tiền và các đại lượng cần phân biệt

### 2.1. Vế tiền đi

Vế tiền đi là số tiền và loại tiền bị giảm ở tài khoản nguồn. Khi khách mua USD bằng VND:

- Loại tiền nguồn: VND.
- Tài khoản nguồn: tài khoản thanh toán VND.
- Số tiền gốc bị ghi Nợ: giá trị VND theo tỷ giá đã chốt.
- Phí: ghi riêng nếu khách hàng phải chịu.

Nếu khách bán USD để nhận VND, vế tiền đi là số USD bị ghi Nợ tài khoản ngoại tệ.

### 2.2. Vế tiền đến

Vế tiền đến là số tiền và loại tiền được ghi Có vào tài khoản nhận. Khi khách mua 1.000 USD:

- Loại tiền đích: USD.
- Tài khoản đích: tài khoản thanh toán USD của khách hàng.
- Số tiền ghi Có: 1.000 USD theo giao dịch đã xác nhận.

Số tiền ghi Có không được tự giảm do phí nếu khách hàng đã được báo và xác nhận rằng họ sẽ nhận đủ 1.000 USD, trừ khi cấu trúc sản phẩm quy định rõ phí được khấu trừ từ số tiền nhận.

### 2.3. Giá trị quy đổi

Giá trị quy đổi là số tiền ở một loại tiền được tính từ số tiền loại tiền kia theo tỷ giá áp dụng.

Nếu tỷ giá được niêm yết là VND cho một USD:

~~~text
VND phải trả = USD nhận x tỷ giá VND/USD
~~~

Nếu khách bán USD và nhận VND:

~~~text
VND nhận = USD bán x tỷ giá mua USD của ngân hàng
~~~

Không đảo chiều phép nhân/chia khi đổi cách biểu diễn tỷ giá. Trước khi tính, phải xác định rõ đồng tiền yết giá, đồng tiền định giá và ý nghĩa tỷ giá trong báo giá.

### 2.4. Phí và tổng tiền bị ghi Nợ

Phí không phải là một vế của số tiền quy đổi. Ví dụ:

~~~text
VND ghi Nợ cho giao dịch đổi tiền = 25.250.000
Phí dịch vụ riêng                  =     25.250
Tổng ghi Nợ tài khoản VND          = 25.275.250
~~~

Nếu ngân hàng báo “tổng tiền cần trả” đã bao gồm phí, phải thể hiện cách phân bổ để khách hàng hiểu bao nhiêu là tiền quy đổi và bao nhiêu là phí. Không cộng phí lần nữa khi đã bao gồm trong số tiền báo.

### 2.5. Giá trị kế toán theo đồng tiền hạch toán

Hai tài khoản khách hàng có thể được ghi sổ bằng hai loại tiền khác nhau. Để lập báo cáo tài chính, ngân hàng còn phải quy đổi các vế sang đồng tiền hạch toán theo tỷ giá và chính sách kế toán có hiệu lực. Giá trị quy đổi kế toán có thể khác số tiền khách trả theo tỷ giá bán lẻ vì ngân hàng có spread và vị thế ngoại tệ.

Vì vậy, đối chiếu phải giữ riêng:

- Số tiền và loại tiền trên tài khoản khách hàng.
- Tỷ giá giao dịch với khách hàng.
- Tỷ giá/giá trị quy đổi dùng cho sổ cái.
- Chênh lệch tỷ giá hoặc thu nhập kinh doanh ngoại tệ.
- Phí và thuế.

## 3. Tỷ giá mua, tỷ giá bán và hướng giao dịch

### 3.1. Khách hàng mua ngoại tệ

Khi khách hàng dùng VND mua USD, ngân hàng bán USD cho khách hàng. Tỷ giá áp dụng thường là tỷ giá bán USD của ngân hàng (ask/sell), theo loại giao dịch và kênh.

~~~text
Khách mua USD:
  Ghi Nợ VND = số USD mua x tỷ giá bán USD
  Ghi Có USD = số USD khách mua
~~~

### 3.2. Khách hàng bán ngoại tệ

Khi khách hàng bán USD và nhận VND, ngân hàng mua USD từ khách hàng. Tỷ giá áp dụng thường là tỷ giá mua USD của ngân hàng (bid/buy).

~~~text
Khách bán USD:
  Ghi Nợ USD = số USD khách bán
  Ghi Có VND = số USD bán x tỷ giá mua USD
~~~

Không lấy tỷ giá bán để tính tiền VND trả cho khách khi khách bán USD, trừ khi sản phẩm có cơ chế giá riêng được công bố.

### 3.3. Cặp tỷ giá và cách đọc

Nếu bảng giá ghi 1 USD = 25.250 VND:

- 25.250 là số VND cho mỗi 1 USD.
- Khách mua 1.000 USD cần 25.250.000 VND trước phí.
- Khách bán 1.000 USD nhận theo tỷ giá mua USD, có thể thấp hơn tỷ giá bán.

Nếu hệ thống lưu cặp USD/VND hoặc VND/USD theo quy ước khác, cần đọc đúng đồng tiền cơ sở và đồng tiền định giá. Không chỉ lưu con số 25.250 mà thiếu mã cặp tiền.

### 3.4. Spread

Spread là chênh lệch giữa giá ngân hàng mua và giá ngân hàng bán cùng một ngoại tệ trong điều kiện so sánh tương đương. Spread phản ánh một phần thu nhập và chi phí/rủi ro của hoạt động kinh doanh ngoại tệ.

Ví dụ tỷ giá mua USD là 25.150 VND/USD và tỷ giá bán USD là 25.250 VND/USD. Chênh lệch là 100 VND/USD. Với 1.000 USD, chênh lệch giữa hai mức giá là 100.000 VND. Đây là phép so sánh hai chiều giá, không phải mặc định toàn bộ 100.000 đồng là lợi nhuận ròng của một giao dịch cụ thể.

## 4. Hồ sơ giao dịch đổi ngoại tệ

### 4.1. Thông tin lệnh

Mỗi giao dịch cần lưu:

- Mã giao dịch đổi ngoại tệ duy nhất.
- Khách hàng/CIF và chủ tài khoản.
- Tài khoản nguồn, loại tiền và số tiền nguồn.
- Tài khoản đích, loại tiền và số tiền đích.
- Hướng giao dịch: khách mua hay bán ngoại tệ.
- Cặp tiền và quy ước yết giá.
- Tỷ giá mua/bán áp dụng.
- Mã báo giá, thời điểm báo và thời điểm hết hiệu lực.
- Thời điểm khách xác nhận.
- Ngày giao dịch và ngày giá trị.
- Phí, thuế và bên chịu phí.
- Kênh giao dịch và người khởi tạo.
- Người phê duyệt nếu vượt ngưỡng hoặc cần đồng phê duyệt.
- Trạng thái của từng vế tiền và trạng thái chung.

### 4.2. Thông tin hạn mức và nguồn tiền

Hồ sơ cần thể hiện:

- Số dư sổ cái và số dư khả dụng của tài khoản nguồn trước giao dịch.
- Các khoản giữ chỗ khác.
- Hạn mức giao dịch ngoại tệ theo khách hàng, kênh, loại tiền và ngày.
- Hạn mức của người khởi tạo/người phê duyệt nếu có.
- Kết quả kiểm tra tài khoản đích có thể nhận loại tiền đó không.
- Căn cứ mục đích/chứng từ nếu giao dịch thuộc trường hợp cần kiểm tra.

Không chỉ kiểm tra số dư khi tạo báo giá. Tại thời điểm khách xác nhận và ngân hàng chấp nhận giao dịch, số dư và hạn mức phải còn đủ theo quy tắc.

### 4.3. Thông tin hạch toán và đối soát

Lưu riêng mã bút toán cho:

- Vế ghi Nợ tài khoản nguồn.
- Vế ghi Có tài khoản đích.
- Phí và thuế.
- Tài khoản ngoại tệ/FX position/clearing liên quan.
- Bút toán điều chỉnh hoặc đảo.
- Giao dịch quyết toán với ngân hàng đại lý nếu có.

Mọi bút toán phải liên kết được với mã giao dịch đổi ngoại tệ gốc. Không dùng riêng ngày, số tiền hoặc tên khách hàng để ghép hai vế.

## 5. Báo giá, xác nhận và khóa tỷ giá

### 5.1. Nội dung báo giá

Báo giá cần xác định:

- Cặp tiền.
- Hướng mua/bán của khách hàng.
- Số tiền khách muốn nhận hoặc số tiền khách muốn bán.
- Tỷ giá áp dụng.
- Số tiền dự kiến ở vế còn lại.
- Phí và thuế.
- Tổng tiền cần ghi Nợ hoặc số tiền ròng dự kiến ghi Có.
- Ngày giá trị.
- Kênh và điều kiện giao dịch.
- Thời điểm hết hiệu lực báo giá.

Nếu khách chọn “mua 1.000 USD”, ngân hàng phải báo số VND cần trả. Nếu khách chọn “dùng 25.000.000 VND để mua USD”, ngân hàng phải tính số USD nhận được theo tỷ giá và quy tắc làm tròn. Không được nhầm hai loại yêu cầu.

### 5.2. Khóa tỷ giá

Khi khách hàng xác nhận báo giá còn hiệu lực, giao dịch phải gắn với đúng tỷ giá và phiên bản báo giá đã được chấp nhận. Nếu báo giá hết hiệu lực trước khi khách xác nhận, ngân hàng cần báo giá mới.

Nếu đã xác nhận và ngân hàng chấp nhận giao dịch theo điều kiện đã công bố, không tự thay tỷ giá chỉ vì thị trường biến động sau đó. Trường hợp giao dịch chưa được chấp nhận hoặc có điều khoản báo giá đặc biệt, phải áp dụng đúng điều khoản và lưu bằng chứng.

### 5.3. Báo giá hết hạn khi đang xử lý

Phải phân biệt:

- Báo giá hết hạn trước khi khách xác nhận: không được dùng báo giá cũ để tạo giao dịch mới.
- Khách đã xác nhận và ngân hàng đã khóa tỷ giá: xử lý theo giao dịch đã chấp nhận.
- Giao dịch đã chấp nhận nhưng chưa hoàn tất do sự cố nội bộ: không tự lấy tỷ giá mới để ghi một vế còn thiếu.
- Giao dịch bị hủy hợp lệ trước điểm cam kết: giải phóng giữ chỗ và xử lý phí theo điều khoản.

### 5.4. Thay đổi số tiền sau xác nhận

Nếu khách thay đổi số tiền nguồn hoặc số tiền đích sau khi đã xác nhận:

- Tạo phiên bản báo giá mới.
- Tính lại vế tiền còn lại và phí.
- Kiểm tra lại số dư và hạn mức.
- Yêu cầu xác nhận/phê duyệt lại nếu thay đổi làm thay đổi nghĩa vụ.
- Không sửa trực tiếp một vế của giao dịch đã được chấp nhận.

## 6. Vòng đời giao dịch đổi ngoại tệ

| Trạng thái | Ý nghĩa |
|---|---|
| Nháp | Khách hàng đang nhập yêu cầu |
| Đã báo giá | Ngân hàng đã báo tỷ giá và phí |
| Chờ khách xác nhận | Báo giá còn hiệu lực, chưa có chấp thuận cuối |
| Đã xác nhận | Khách chấp nhận tỷ giá và số tiền |
| Chờ kiểm tra | Đang kiểm tra tài khoản, hạn mức, quyền và điều kiện |
| Đã giữ tiền | Số tiền nguồn và phí cần thiết đã được dành |
| Đang thực hiện | Ngân hàng đang ghi nhận hai vế tiền |
| Hoàn tất | Cả hai vế gốc và các khoản phí được ghi nhận đúng |
| Thất bại trước ghi sổ | Không vế nào được ghi sổ cuối; khoản giữ được giải phóng |
| Chờ xử lý một vế | Một vế đã ghi sổ hoặc có hiệu lực, vế kia chưa rõ |
| Đang đảo/điều chỉnh | Đang đưa giao dịch về trạng thái đúng theo kết quả thực tế |
| Đã đảo | Các tác động đã được đảo theo chứng từ và quy tắc |
| Đang đối soát | Đã ghi nhận giao dịch nhưng còn chờ đối chiếu FX/clearing |

Không hiển thị “hoàn tất” chỉ vì một vế đã ghi sổ. Trạng thái tổng phải phản ánh cả vế tiền đi, vế tiền đến và các nghĩa vụ liên quan.

## 7. Đối chiếu hai vế của một giao dịch

### 7.1. Khóa liên kết

Hai vế phải cùng có:

- Mã giao dịch đổi ngoại tệ.
- Mã khách hàng và chủ thể giao dịch.
- Cặp tiền.
- Hướng mua/bán.
- Mã báo giá và tỷ giá đã khóa.
- Số tiền nguồn và số tiền đích.
- Ngày giao dịch/ngày giá trị.
- Trạng thái thực hiện.

Mã bút toán của hai vế có thể khác nhau, nhưng phải cùng tham chiếu về một mã giao dịch gốc.

### 7.2. Đối chiếu số tiền

Với giao dịch mua USD bằng VND:

~~~text
VND gốc phải ghi Nợ
= USD gốc phải ghi Có x tỷ giá bán USD đã khóa
~~~

Phép đối chiếu phải xét:

- Tỷ giá đã khóa đúng cặp tiền và hướng giao dịch.
- Số tiền USD ghi Có đúng số tiền khách xác nhận mua.
- Số tiền VND ghi Nợ đúng kết quả tính và quy tắc làm tròn.
- Phí/thuế tách riêng.
- Không ghi nhận phí hai lần.

### 7.3. Không cộng trực tiếp hai loại tiền

Không thể cộng 25.250.000 VND với 1.000 USD để tạo tổng giao dịch. Hai vế khác loại tiền; phải đối chiếu bằng tỷ giá đã khóa hoặc quy đổi về đồng tiền hạch toán theo tỷ giá kế toán phù hợp.

Báo cáo khách hàng nên hiển thị cả hai số tiền và loại tiền. Báo cáo sổ cái cần thêm giá trị quy đổi và tài khoản đối ứng để kiểm tra cân đối.

## 8. Bài thực hành: khách mua USD bằng VND

### 8.1. Dữ kiện

Khách hàng Công ty Minh Phát mua ngoại tệ để thanh toán nhà cung cấp:

| Thuộc tính | Giá trị minh họa |
|---|---:|
| Tài khoản nguồn | Tài khoản thanh toán VND |
| Số dư sổ cái VND trước giao dịch | 30.000.000 VND |
| Số dư khả dụng VND trước giao dịch | 30.000.000 VND |
| Tài khoản đích | Tài khoản thanh toán USD |
| Số dư USD trước giao dịch | 200 USD |
| Hướng giao dịch | Khách mua USD, ngân hàng bán USD |
| Số tiền USD khách yêu cầu nhận | 1.000 USD |
| Tỷ giá tham chiếu minh họa | 25.200 VND/USD |
| Tỷ giá bán USD báo cho khách | 25.250 VND/USD |
| Phí dịch vụ | 0,1% giá trị VND quy đổi |
| Ngày giá trị | Ngày giao dịch, giả định không có ngày nghỉ |

Giả định:

- Báo giá còn hiệu lực và khách đã xác nhận.
- Không có khoản giữ khác.
- Tài khoản VND và USD đều hoạt động, được phép ghi Nợ/Ghi Có.
- Khách chịu phí dịch vụ riêng.
- Không có thuế khác trong ví dụ.
- Ngân hàng áp dụng cách ghi nhận spread minh họa ở phần kế toán; sơ đồ tài khoản thực tế có thể khác.

### 8.2. Yêu cầu tự giải

1. Tính số VND gốc phải ghi Nợ để mua 1.000 USD.
2. Tính phí dịch vụ và tổng tiền VND bị ghi Nợ.
3. Tính số dư VND và USD sau giao dịch.
4. Xác định hai vế tiền gốc và phân biệt với phí.
5. Tính chênh lệch giữa tỷ giá bán cho khách và tỷ giá tham chiếu.
6. Nêu các điều kiện phải kiểm tra trước khi giữ tiền và ghi sổ.
7. Nếu chỉ ghi Nợ VND nhưng chưa ghi Có USD, giao dịch phải ở trạng thái nào và xử lý ra sao?
8. Nếu khách gửi lại cùng mã giao dịch sau timeout, ngân hàng có được ghi Nợ/ghi Có thêm lần nữa không?

## 9. Đáp án và phép tính

### 9.1. Vế tiền USD

Khách yêu cầu nhận 1.000 USD:

~~~text
USD ghi Có = 1.000 USD
~~~

Đây là vế tiền đến của giao dịch.

### 9.2. Vế tiền VND

Tỷ giá bán USD là 25.250 VND/USD:

~~~text
VND gốc phải ghi Nợ
= 1.000 x 25.250
= 25.250.000 VND
~~~

Đây là vế tiền đi của giao dịch đổi ngoại tệ.

### 9.3. Phí dịch vụ

Phí bằng 0,1% giá trị VND quy đổi:

~~~text
Phí = 25.250.000 x 0,1%
    = 25.250 VND
~~~

Phí được thu riêng, không làm giảm số USD ghi Có.

### 9.4. Tổng ghi Nợ và số dư sau giao dịch

~~~text
Tổng VND ghi Nợ
= 25.250.000 + 25.250
= 25.275.250 VND

Số dư VND sau giao dịch
= 30.000.000 - 25.275.250
= 4.724.750 VND

Số dư USD sau giao dịch
= 200 + 1.000
= 1.200 USD
~~~

Số dư khả dụng VND còn 4.724.750 đồng nếu không có khoản giữ hoặc giao dịch khác. Số dư USD tăng 1.000 USD. Không quy đổi số dư USD sau giao dịch sang VND để cộng trực tiếp với số dư VND khi hiển thị số dư tài khoản.

### 9.5. Chênh lệch tỷ giá minh họa

Chênh lệch giữa tỷ giá bán cho khách và tỷ giá tham chiếu:

~~~text
25.250 - 25.200 = 50 VND/USD

Chênh lệch quy đổi cho 1.000 USD
= 50 x 1.000
= 50.000 VND
~~~

50.000 đồng là chênh lệch giữa hai mức tỷ giá trong ví dụ. Đây không mặc nhiên là lợi nhuận ròng sau mọi chi phí, định giá vị thế, nguồn ngoại tệ và điều chỉnh kế toán.

## 10. Bút toán hai vế và phí

### 10.1. Vế trên tài khoản khách hàng

Sổ phụ tài khoản khách hàng cần thể hiện hai dòng có cùng mã giao dịch:

~~~text
Tài khoản VND:
  Nợ  25.250.000 VND  - Mua 1.000 USD, tỷ giá 25.250

Tài khoản USD:
  Có   1.000 USD      - Nhận ngoại tệ từ giao dịch FX

Phí dịch vụ:
  Nợ      25.250 VND  - Phí giao dịch đổi ngoại tệ
~~~

Hai vế tiền gốc phải cùng được xác nhận. Phí là dòng riêng và có mã phí/diễn giải riêng, nhưng cùng liên kết với mã giao dịch đổi ngoại tệ.

### 10.2. Bút toán sổ cái minh họa

Để minh họa cân đối theo VND, giả định giá trị ghi nhận của nghĩa vụ tiền gửi USD tại tỷ giá tham chiếu 25.200 VND/USD. Khi đó:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản VND       25.250.000
Có  Tiền gửi khách hàng - tài khoản USD       25.200.000
Có  Thu nhập kinh doanh ngoại tệ                  50.000
~~~

Bút toán trên là mô hình giản lược để giải thích hai vế và spread: ngân hàng giảm nghĩa vụ tiền gửi VND, tăng nghĩa vụ tiền gửi USD theo giá trị quy đổi kế toán giả định và ghi nhận chênh lệch giá. Ngân hàng thực tế có thể dùng tài khoản vị thế ngoại tệ, tài khoản giao dịch ngoại tệ, tài khoản trung gian hoặc tỷ giá ghi sổ khác; phải theo sơ đồ tài khoản và chính sách kế toán đã phê duyệt.

Phí dịch vụ ghi riêng:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản VND           25.250
Có  Thu nhập phí dịch vụ                          25.250
~~~

Nếu có thuế, phần thuế phải được tách theo quy định. Không gộp phí vào thu nhập kinh doanh ngoại tệ nếu ngân hàng phân loại hai khoản này khác nhau.

### 10.3. Khi ngân hàng phải giao ngoại tệ qua tài khoản Nostro

Nếu giao dịch làm phát sinh nghĩa vụ chuyển USD ra ngoài hoặc điều chuyển USD giữa các tài khoản của ngân hàng, cần đối chiếu tài khoản Nostro/clearing:

~~~text
Nợ  Tài khoản nghĩa vụ/clearing ngoại tệ
Có  Tiền gửi tại ngân hàng đại lý (Nostro) USD
~~~

Bút toán cụ thể tùy việc ngân hàng ghi Có tài khoản USD của khách hàng nội bộ hay chuyển tiền ra ngân hàng khác. Không phải mọi giao dịch mua USD để ghi Có tài khoản USD trong cùng ngân hàng đều tạo ra một khoản thanh toán Nostro ngay tại thời điểm đổi tiền.

### 10.4. Không hoàn tất một vế riêng lẻ

Nếu VND đã bị ghi Nợ nhưng USD chưa được ghi Có:

- Giao dịch không được báo hoàn tất.
- Khoản tiền phải được theo dõi ở tài khoản chờ/clearing hoặc trạng thái xử lý một vế.
- Tra cứu bút toán, lệnh ghi Có USD và kết quả xử lý.
- Nếu có thể hoàn tất an toàn, ghi Có USD đúng một lần theo tỷ giá đã khóa.
- Nếu không thể hoàn tất, đảo/hoàn vế VND theo quy trình và bằng chứng.

Không tạo một giao dịch FX mới với tỷ giá hiện tại để bù vế USD còn thiếu. Làm vậy có thể khiến khách chịu tỷ giá khác với báo giá đã xác nhận.

## 11. Giữ tiền, số dư và hạn mức

### 11.1. Kiểm tra trước khi chấp nhận

Với khách mua USD bằng VND, ngân hàng cần kiểm tra:

- Tài khoản VND còn hoạt động và được phép ghi Nợ.
- Số dư khả dụng đủ cho tiền gốc cộng phí phải thu ngay.
- Tài khoản USD có thể nhận tiền và đúng chủ thể.
- Hạn mức mua ngoại tệ/giao dịch theo ngày còn đủ.
- Người khởi tạo và phê duyệt đúng thẩm quyền.
- Tỷ giá còn hiệu lực và khách đã xác nhận.
- Chứng từ/mục đích được đáp ứng nếu giao dịch thuộc trường hợp cần kiểm tra.

Nếu khách mua USD bằng VND, không kiểm tra hạn mức USD như thể đó là số tiền ghi Nợ tài khoản nguồn; cần áp dụng đúng hạn mức theo sản phẩm, hướng giao dịch và quy định.

### 11.2. Giữ tiền khi khách xác nhận

Trong ví dụ, ngân hàng cần dành:

~~~text
Tiền gốc VND: 25.250.000
Phí dịch vụ:      25.250
Tổng giữ:     25.275.250 VND
~~~

Nếu mô hình giữ chỗ được áp dụng:

- Số dư sổ cái VND vẫn là 30.000.000 đồng.
- Số dư khả dụng giảm còn 4.724.750 đồng.
- Tài khoản USD chưa tăng trước khi vế ghi Có được thực hiện.
- Hạn mức được dành theo quy tắc sản phẩm.

Khi giao dịch hoàn tất, khoản giữ được chuyển thành ghi Nợ; không vừa giữ tiền vừa ghi Nợ thêm lần nữa.

### 11.3. Hạn mức giao dịch ngoại tệ

Hạn mức có thể áp dụng theo:

- Giá trị mỗi giao dịch.
- Tổng giá trị mua/bán trong ngày.
- Khách hàng hoặc nhóm khách hàng.
- Loại ngoại tệ và mục đích giao dịch.
- Kênh giao dịch/chi nhánh.
- Người lập và người phê duyệt.
- Quy định hoặc điều kiện sản phẩm.

Nếu giao dịch bị hủy trước khi thực hiện, phần hạn mức đã dành phải được giải phóng. Nếu chỉ một vế đang chờ, hạn mức không được tự giải phóng toàn bộ khi rủi ro giao dịch vẫn tồn tại.

### 11.4. Thay đổi hạn mức hoặc số dư trong lúc chờ

Nếu giao dịch chỉ mới báo giá, ngân hàng phải kiểm tra lại số dư/hạn mức khi khách xác nhận. Nếu đã giữ tiền hợp lệ, giao dịch tiếp tục theo trạng thái giữ và quy tắc đã chấp nhận. Không dùng số dư khả dụng cũ để chấp nhận nhiều giao dịch đổi ngoại tệ đồng thời.

## 12. Giao dịch theo chiều ngược lại: khách bán USD lấy VND

Giả sử khách bán 500 USD và ngân hàng mua USD theo tỷ giá 25.150 VND/USD:

~~~text
USD ghi Nợ = 500 USD
VND ghi Có = 500 x 25.150
            = 12.575.000 VND
~~~

Nếu phí riêng là 10.000 VND và thu từ tài khoản VND, cần xác định sản phẩm thu phí ở tài khoản nào. Nếu thu phí từ số tiền VND nhận:

~~~text
VND ghi Có gộp: 12.575.000
Phí:                10.000
VND nhận ròng:  12.565.000
~~~

Nếu phí được thu từ một tài khoản VND khác, số tiền ghi Có từ giao dịch đổi tiền vẫn là 12.575.000 đồng và dòng phí xuất hiện ở tài khoản chịu phí. Không tự giảm số USD ghi Nợ để bù phí VND.

Hai vế của chiều bán ngoại tệ vẫn phải có cùng mã giao dịch và tỷ giá mua USD đã khóa. Không dùng tỷ giá bán USD của ngân hàng để tính VND trả khách.

## 13. Làm tròn và sai lệch số tiền

### 13.1. Độ chính xác của tỷ giá

Tỷ giá có thể được lưu với nhiều chữ số thập phân hơn số chữ số hiển thị cho khách. Cần quy định:

- Độ chính xác tỷ giá dùng tính toán.
- Độ chính xác số tiền từng loại tiền.
- Quy tắc làm tròn.
- Thời điểm làm tròn.
- Cách xử lý chênh lệch làm tròn trên sổ cái.

Không làm tròn tỷ giá quá sớm rồi dùng kết quả đó cho cả hai vế nếu quy tắc sản phẩm yêu cầu độ chính xác cao hơn.

### 13.2. Làm tròn phí

Nếu phí là tỷ lệ phần trăm, cần xác định phí tính trên số tiền nguồn hay số tiền đích, trước hay sau quy đổi và làm tròn theo đơn vị tiền nào. Ví dụ phí 0,1% trong bài tính trên 25.250.000 VND và cho kết quả đúng 25.250 VND.

### 13.3. Sai lệch một đơn vị tiền nhỏ

Nếu hệ thống tính được số tiền VND 25.250.000, nhưng bút toán ghi Nợ 25.249.999 hoặc 25.250.001:

- Kiểm tra tỷ giá có độ chính xác khác nhau không.
- Kiểm tra quy tắc làm tròn và đơn vị tiền nhỏ nhất.
- Kiểm tra phiên bản báo giá.
- Kiểm tra có phí bị gộp nhầm hay không.
- Kiểm tra có hai lần làm tròn ở hai hệ thống không.

Không tự ghi nhận chênh lệch vào phí hoặc thu nhập ngoại tệ để cân bằng nếu chưa có quy tắc và căn cứ.

## 14. Phân biệt retry cùng giao dịch với hai giao dịch đổi tiền hợp lệ

### 14.1. Một giao dịch bị gửi lại

Công ty Minh Phát xác nhận mua 1.000 USD theo mã FX-001, tỷ giá 25.250 VND/USD. Ngân hàng đã giữ tiền và ghi Nợ VND, nhưng phản hồi ghi Có USD bị timeout. Kênh gửi lại cùng mã FX-001 và cùng dữ liệu.

Đây là retry của cùng giao dịch:

- Tra cứu trạng thái của FX-001.
- Kiểm tra vế VND đã ghi Nợ hay còn giữ.
- Kiểm tra vế USD đã ghi Có hay chưa.
- Nếu USD đã ghi Có, trả trạng thái gốc; không ghi Có thêm.
- Nếu USD chưa ghi Có nhưng có thể tiếp tục an toàn, hoàn tất đúng vế còn thiếu theo tỷ giá đã khóa.
- Nếu không thể hoàn tất, đảo/hoàn vế VND theo quy trình.
- Không tạo thêm phí hoặc tiêu thụ hạn mức lần hai.

### 14.2. Hai giao dịch độc lập cùng số tiền

Công ty Minh Phát có hai nghĩa vụ riêng và xác nhận hai lệnh:

- FX-001: mua 1.000 USD để thanh toán hóa đơn A.
- FX-002: mua 1.000 USD để thanh toán hóa đơn B.

Hai giao dịch có mã riêng, báo giá và xác nhận riêng, hồ sơ mục đích riêng nếu cần. Nếu số dư, hạn mức và điều kiện cho phép, cả hai có thể được thực hiện. Kết quả là ghi Nợ tổng cộng 50.500.000 VND tiền gốc và ghi Có tổng cộng 2.000 USD, chưa kể phí riêng.

Không gộp hai giao dịch thành một chỉ vì cùng khách hàng, cùng loại tiền và cùng số tiền. Cũng không coi một retry là giao dịch thứ hai chỉ vì hệ thống tạo ra một lần truyền tin khác.

### 14.3. Bảng so sánh

| Tiêu chí | Retry cùng giao dịch | Hai giao dịch hợp lệ |
|---|---|---|
| Chỉ thị của khách | Một lần xác nhận | Hai lần xác nhận riêng |
| Mã giao dịch | Cùng mã FX gốc | Hai mã FX khác nhau |
| Báo giá | Cùng báo giá đã khóa | Mỗi lệnh có báo giá/điều kiện riêng |
| Hai vế tiền | Một cặp vế Nợ/Có | Hai cặp vế Nợ/Có |
| Phí | Thu một lần theo lệnh gốc | Tính riêng cho từng lệnh |
| Hạn mức | Chỉ tiêu thụ một lần | Tiêu thụ theo cả hai giao dịch |
| Xử lý timeout | Tra cứu và tiếp tục/đảo phần còn thiếu | Theo dõi độc lập từng mã |

### 14.4. Cùng mã nhưng khác dữ liệu

Nếu FX-001 được gửi lại với số tiền USD, tài khoản nguồn, tài khoản đích hoặc tỷ giá khác:

- Không coi đó là retry hợp lệ.
- Từ chối xung đột dữ liệu.
- Giữ nguyên kết quả và dấu vết của lệnh gốc.
- Yêu cầu tạo lệnh mới và xác nhận/phê duyệt lại nếu khách muốn giao dịch khác.

## 15. Xử lý khi chỉ một vế được ghi sổ

### 15.1. VND đã ghi Nợ, USD chưa ghi Có

Đây là ngoại lệ nghiêm trọng vì khách đã mất số dư nguồn nhưng chưa nhận ngoại tệ. Cần:

1. Tra cứu mã giao dịch và mã bút toán VND.
2. Kiểm tra lệnh ghi Có USD đã được tạo, gửi hoặc bị từ chối chưa.
3. Kiểm tra tài khoản USD có bị hạn chế/không nhận được tiền không.
4. Xác định tiền VND đang ở tài khoản chờ, tài khoản FX hay clearing.
5. Nếu giao dịch còn hiệu lực và điều kiện cho phép, hoàn tất vế USD theo tỷ giá đã khóa.
6. Nếu không thể hoàn tất, đảo vế VND và phí theo quy tắc.
7. Đối chiếu lại số dư khả dụng, hạn mức và vị thế ngoại tệ.

Không để trạng thái một vế kéo dài mà không có chủ sở hữu xử lý và thời hạn.

### 15.2. USD đã ghi Có, VND chưa ghi Nợ

Đây là trường hợp ngân hàng đã tăng tài sản tiền gửi ngoại tệ của khách nhưng chưa thu được tiền nguồn. Cần:

- Xác minh giao dịch ghi Nợ VND có bị từ chối hay đang chờ.
- Không tự ghi Nợ tài khoản VND lần nữa nếu kết quả chưa rõ.
- Nếu không thể thu tiền nguồn, xử lý thu hồi/điều chỉnh theo quyền và hợp đồng.
- Nếu phải đảo USD, chỉ thực hiện theo căn cứ, đúng số tiền và có dấu vết.
- Kiểm tra khách có sử dụng/chuyển tiếp số USD vừa ghi Có hay chưa; trường hợp này cần xử lý theo quy định và thẩm quyền, không tự ý ghi Nợ tài khoản khác.

### 15.3. Cả hai vế đã ghi sổ nhưng khách nhận timeout

Nếu cả VND đã ghi Nợ và USD đã ghi Có nhưng ứng dụng không nhận được phản hồi:

- Trạng thái giao dịch vẫn là hoàn tất nếu hai vế và các điều kiện đã đạt.
- Retry cùng mã chỉ trả kết quả gốc.
- Không ghi Nợ/ghi Có lần hai.
- Thông báo cho khách bằng mã giao dịch gốc.

### 15.4. Đảo giao dịch

Nếu cần đảo một giao dịch đã hoàn tất:

- Xác định có được phép đảo theo trạng thái và quy tắc sản phẩm không.
- Ghi nhận giao dịch đảo liên kết mã gốc.
- Đảo hai vế theo đúng số tiền và tỷ giá/giá trị kế toán quy định.
- Xử lý phí riêng theo biểu phí.
- Tính chênh lệch tỷ giá nếu thời điểm đảo có tỷ giá khác và hợp đồng quy định khách chịu/được hưởng.
- Cập nhật hạn mức và số dư sau đảo.

Không xóa hai bút toán gốc hoặc ghi đè tỷ giá cũ. Đảo là một sự kiện mới có liên kết với giao dịch gốc.

## 16. Quản lý biến động tỷ giá và ngày giá trị

### 16.1. Tỷ giá thị trường thay đổi sau khi xác nhận

Nếu báo giá đã được xác nhận và ngân hàng đã chấp nhận giao dịch, biến động tỷ giá thị trường sau đó không tự động thay đổi số tiền của giao dịch. Ngân hàng phải thực hiện theo tỷ giá đã khóa hoặc điều khoản đã được khách hàng chấp nhận.

Nếu báo giá hết hiệu lực trước xác nhận, phải báo giá lại. Không dùng tỷ giá cũ chỉ vì khách đã nhập số tiền.

### 16.2. Ngày giao dịch và ngày giá trị

Phân biệt:

- Ngày khách tạo yêu cầu.
- Ngày khách xác nhận báo giá.
- Ngày ngân hàng chấp nhận giao dịch.
- Ngày hạch toán hai vế.
- Ngày giá trị của từng loại tiền.
- Ngày quyết toán với đối tác nếu có.

Với giao dịch spot hoặc giao dịch có ngày giá trị tương lai, hai loại tiền có thể có quy tắc lịch làm việc khác nhau. Phải lưu ngày giá trị và lịch nghỉ áp dụng cho từng đồng tiền/cặp tiền.

### 16.3. Lệnh chờ qua ngày

Nếu giao dịch chưa được chấp nhận cuối và báo giá hết hiệu lực qua ngày:

- Không tự động thực hiện theo tỷ giá cũ.
- Kiểm tra lại tỷ giá, số dư, hạn mức và điều kiện.
- Yêu cầu khách xác nhận lại nếu điều kiện thay đổi.

Nếu giao dịch đã được chấp nhận và khóa tỷ giá, việc ghi sổ chậm do xử lý nội bộ phải theo cam kết đã xác nhận; không tự định giá lại để chuyển rủi ro sang khách hàng.

## 17. Đối chiếu vị thế ngoại tệ và nguồn thanh toán của ngân hàng

Hai vế trên tài khoản khách hàng phải được nối với hoạt động quản lý ngoại tệ của ngân hàng:

- Nguồn USD để ghi Có cho khách.
- Nghĩa vụ VND ngân hàng nhận từ khách.
- Vị thế ngoại tệ phát sinh khi mua/bán.
- Tài khoản FX trading/clearing.
- Tiền gửi tại ngân hàng đại lý (Nostro) nếu có chuyển tiền/điều chuyển.
- Giao dịch hedge hoặc giao dịch đối ứng nếu ngân hàng thực hiện.

Không phải mọi giao dịch đổi ngoại tệ bán lẻ đều tạo ra một lệnh chuyển Nostro tức thời. Nếu ngân hàng dùng tồn quỹ/vị thế sẵn có để ghi Có tài khoản USD nội bộ, việc quản lý nguồn USD được thực hiện trong sổ vị thế và thanh khoản ngoại tệ.

### 17.1. Đối chiếu theo mã giao dịch

Mỗi giao dịch cần khớp:

- Vế Nợ VND hoặc ngoại tệ bán.
- Vế Có ngoại tệ mua hoặc VND nhận.
- Phí/thuế.
- Giá trị quy đổi kế toán.
- Tài khoản vị thế ngoại tệ.
- Khoản clearing/Nostro nếu phát sinh.
- Chênh lệch tỷ giá/thu nhập kinh doanh ngoại tệ.

### 17.2. Không bù trừ sai giao dịch

Nếu một giao dịch mua USD bị thiếu vế Có, không dùng vế Có của một giao dịch FX khác để bù chỉ vì cùng khách hàng và cùng số tiền. Mỗi mã giao dịch phải được đối chiếu riêng; các giao dịch đối ứng/hedge của ngân hàng cần có quan hệ tham chiếu rõ ràng theo sổ vị thế, không được thay thế bằng một giao dịch khách hàng khác.

## 18. Bằng chứng và hồ sơ tra soát giao dịch đổi tiền

Khi khách phản ánh bị trừ VND nhưng không nhận USD, nhận sai số tiền hoặc tỷ giá không đúng, cần thu thập:

### 18.1. Bằng chứng từ khách hàng

- Xác nhận báo giá và mã giao dịch.
- Biên nhận giao dịch hoặc ảnh chụp màn hình đã che dữ liệu nhạy cảm.
- Sao kê tài khoản nguồn và tài khoản đích.
- Số tiền khách yêu cầu đổi và số tiền khách thấy đã ghi nhận.
- Thời điểm, kênh và yêu cầu xử lý.

Không yêu cầu PIN, CVV, mật khẩu hoặc mã xác thực một lần.

### 18.2. Bằng chứng nội bộ

- Báo giá gốc, tỷ giá, thời điểm hết hạn.
- Xác nhận của khách và phiên bản lệnh.
- Kết quả kiểm tra số dư/hạn mức/quyền.
- Bút toán hai vế và phí.
- Số dư trước/sau ở cả hai loại tiền.
- Nhật ký giữ tiền, ghi sổ, timeout, retry và đảo.
- Tài khoản FX position/clearing/Nostro liên quan.

### 18.3. Kết luận theo phạm vi bằng chứng

Phải phân biệt:

- Đã báo giá nhưng khách chưa xác nhận.
- Khách đã xác nhận nhưng ngân hàng chưa chấp nhận.
- Đã giữ tiền nhưng chưa ghi sổ.
- Một vế đã ghi sổ, vế còn lại chưa rõ.
- Cả hai vế đã ghi sổ.
- Đã quyết toán/đã điều chỉnh.

Không nói “đã đổi tiền thành công” khi mới có một vế. Nếu khách đã bị ghi Nợ nhưng vế nhận chưa có, phải nêu rõ khoản tiền đang chờ xử lý và thời điểm cập nhật tiếp theo.

## 19. Tải cao, độ trễ và tính đúng của hai vế

Trong thời điểm tỷ giá biến động hoặc cuối ngày, nhiều khách hàng có thể đồng thời xác nhận báo giá. Ngân hàng cần phản hồi nhanh nhưng không được sử dụng cùng số dư nguồn cho nhiều giao dịch hoặc ghi một vế nhiều lần.

### 19.1. Chỉ số cần theo dõi

Theo dõi riêng:

- Thời gian lấy tỷ giá và tạo báo giá.
- Thời gian khách xác nhận và ngân hàng khóa báo giá.
- Thời gian kiểm tra số dư/hạn mức.
- Thời gian tạo khoản giữ.
- Thời gian ghi Nợ vế nguồn.
- Thời gian ghi Có vế đích.
- Thời gian ghi nhận phí và spread.
- Thời gian cập nhật số dư hai tài khoản.
- Thời gian đối chiếu vị thế ngoại tệ và clearing.

Theo dõi p50, p95, p99, tỷ lệ timeout, tỷ lệ giao dịch chỉ có một vế và tỷ lệ phải đảo theo cặp tiền, kênh và khung giờ. Mục tiêu cụ thể theo SLA ngân hàng. Ví dụ minh họa: p95 báo giá trực tuyến dưới 1 giây và p95 hoàn tất hai vế dưới 3 giây sau khi khách xác nhận; đây không phải chuẩn chung cho mọi ngân hàng.

### 19.2. Giữ tính đúng khi giao dịch đồng thời

Ngân hàng cần bảo đảm:

- Nguồn tiền được giữ/kiểm tra đồng thời một cách nhất quán.
- Mỗi mã FX chỉ có một cặp vế tiền có hiệu lực.
- Hai vế dùng cùng tỷ giá đã khóa.
- Phí được thu một lần.
- Giao dịch không thể báo hoàn tất nếu một vế chưa thành công.
- Retry cùng mã không tiêu thụ thêm số dư hoặc hạn mức.
- Hai giao dịch độc lập chỉ được chấp nhận khi số dư/hạn mức còn đủ sau các khoản giữ trước đó.

Ví dụ tài khoản VND có 30.000.000 đồng. Hai lệnh độc lập cùng yêu cầu mua 1.000 USD với tỷ giá 25.250, phí riêng 25.250 đồng mỗi lệnh. Mỗi lệnh cần 25.275.250 đồng. Chỉ một lệnh có thể được chấp nhận đầy đủ nếu không có thấu chi; lệnh còn lại phải bị từ chối hoặc chờ theo quy tắc. Không để hai lệnh cùng đọc số dư ban đầu rồi cùng ghi Nợ.

### 19.3. Giao dịch chưa rõ kết quả

Nếu timeout sau khi khách xác nhận:

1. Tra cứu mã FX gốc và báo giá đã khóa.
2. Kiểm tra khoản giữ nguồn và hạn mức.
3. Tra cứu bút toán Nợ và Có theo từng loại tiền.
4. Kiểm tra trạng thái tài khoản FX position/clearing.
5. Nếu cả hai vế đã ghi sổ, trả kết quả gốc.
6. Nếu chỉ một vế đã ghi sổ, khóa việc tạo giao dịch mới và xử lý hoàn tất/đảo vế còn lại.
7. Nếu chưa có vế nào ghi sổ và giao dịch không còn hiệu lực, giải phóng khoản giữ theo quy tắc.
8. Giữ dấu vết từng lần thử và thông báo khách hàng.

Không yêu cầu khách tạo giao dịch FX mới chỉ vì ứng dụng không nhận được phản hồi. Cũng không lấy tỷ giá hiện tại để hoàn tất vế còn thiếu của giao dịch đã khóa tỷ giá.

### 19.4. Đối soát cuối ngày

Đối soát theo từng mã giao dịch:

- Lệnh và báo giá đã xác nhận.
- Vế Nợ và số tiền/loại tiền.
- Vế Có và số tiền/loại tiền.
- Tỷ giá và ngày giá trị.
- Phí/thuế.
- Khoản giữ còn tồn.
- Bút toán đảo/điều chỉnh.
- Giá trị quy đổi sổ cái.
- Vị thế ngoại tệ và tài khoản clearing/Nostro.
- Trạng thái giao dịch và phản hồi khách hàng.

Danh sách ngoại lệ cần có:

- Đã ghi Nợ nguồn nhưng chưa ghi Có đích.
- Đã ghi Có đích nhưng chưa ghi Nợ nguồn.
- Hai vế dùng khác tỷ giá hoặc khác mã giao dịch.
- Phí bị thu hai lần.
- Giao dịch retry tạo thêm bút toán.
- Hai giao dịch độc lập bị gộp.
- Khoản giữ chưa giải phóng sau khi giao dịch thất bại.
- Vị thế ngoại tệ không khớp với hai vế khách hàng.
- Chênh lệch làm tròn chưa được giải thích.

## 20. Bài tập tự đối chiếu

### 20.1. Dữ kiện

Khách hàng cá nhân bán 800 EUR để nhận VND:

| Thuộc tính | Giá trị minh họa |
|---|---:|
| Số dư EUR trước giao dịch | 1.200 EUR |
| Số dư VND trước giao dịch | 5.000.000 VND |
| Số EUR khách bán | 800 EUR |
| Tỷ giá mua EUR của ngân hàng | 27.100 VND/EUR |
| Phí dịch vụ | 20.000 VND, thu riêng từ tài khoản VND |
| Hạn mức bán EUR còn lại | 1.000 EUR |
| Không có khoản giữ khác | Có |

### 20.2. Yêu cầu

1. Xác định vế tiền đi và vế tiền đến.
2. Tính số tiền VND ghi Có.
3. Tính số dư EUR và VND sau giao dịch.
4. Tính số tiền khả dụng của hạn mức sau giao dịch.
5. Nếu ngân hàng ghi Nợ 800 EUR nhưng chưa ghi Có VND, cần tra cứu và xử lý thế nào?
6. Nếu khách gửi lại cùng mã giao dịch, có được ghi Có VND lần nữa không?

### 20.3. Đáp án tự kiểm tra

Vế tiền đi:

~~~text
Ghi Nợ tài khoản EUR = 800 EUR
~~~

Vế tiền đến:

~~~text
Ghi Có tài khoản VND = 800 x 27.100
                       = 21.680.000 VND
~~~

Phí dịch vụ thu riêng từ tài khoản VND:

~~~text
Tổng ghi Nợ tài khoản VND do nhận tiền và phí
= 20.000 VND
~~~

Số dư sau giao dịch:

~~~text
Số dư EUR = 1.200 - 800
          = 400 EUR

Số dư VND = 5.000.000 + 21.680.000 - 20.000
          = 26.660.000 VND

Hạn mức bán EUR còn lại
= 1.000 - 800
= 200 EUR
~~~

Nếu đã ghi Nợ 800 EUR nhưng chưa ghi Có VND, giao dịch phải ở trạng thái một vế/chưa hoàn tất. Tra cứu mã FX, bút toán, tài khoản VND đích và tỷ giá đã khóa; nếu đủ điều kiện thì ghi Có đúng 21.680.000 VND một lần, nếu không thể hoàn tất thì đảo 800 EUR theo quy trình. Retry cùng mã chỉ trả kết quả gốc hoặc tiếp tục vế còn thiếu, không tạo thêm một lần ghi Có 21.680.000 VND.

## 21. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra giao dịch đổi ngoại tệ từ báo giá đến ghi sổ và đối soát hai vế. Tỷ giá, hạn mức, phí, ngày giá trị và bút toán thực tế phải theo sản phẩm và chính sách ngân hàng.

### 21.1. Báo giá và chỉ thị

1. **Đúng cặp tiền:** Mã cặp tiền và quy ước yết giá được lưu rõ.
2. **Đúng hướng:** Phân biệt khách mua ngoại tệ và khách bán ngoại tệ.
3. **Đúng tỷ giá:** Khách mua áp dụng tỷ giá bán của ngân hàng; khách bán áp dụng tỷ giá mua theo sản phẩm.
4. **Đúng báo giá:** Mã báo giá, thời điểm tạo và hết hiệu lực được lưu.
5. **Xác nhận:** Giao dịch chỉ được chấp nhận theo báo giá khách đã xác nhận và còn hiệu lực.
6. **Không định giá lại:** Giao dịch đã khóa tỷ giá không tự dùng tỷ giá mới để hoàn tất vế còn thiếu.
7. **Đúng số tiền:** Phân biệt khách nhập số tiền muốn mua với số tiền nguồn muốn dùng.
8. **Đúng ngày giá trị:** Ngày giao dịch và ngày giá trị được lưu theo lịch áp dụng cho cặp tiền.

### 21.2. Hai vế tiền và phí

9. **Vế nguồn:** Đúng tài khoản, loại tiền và số tiền ghi Nợ.
10. **Vế đích:** Đúng tài khoản, loại tiền và số tiền ghi Có.
11. **Cùng mã:** Hai vế liên kết cùng mã giao dịch FX.
12. **Cùng tỷ giá:** Hai vế khớp số tiền theo tỷ giá đã khóa và quy tắc làm tròn.
13. **Phí riêng:** Phí/thuế được tách khỏi tiền gốc và thu đúng một lần.
14. **Không trừ phí hai lần:** Tổng tiền ghi Nợ không cộng lặp khoản phí đã bao gồm trong báo giá.
15. **Đúng số dư:** Số dư từng tài khoản sau giao dịch phản ánh đúng vế Nợ/Có và phí.
16. **Đúng giá trị quy đổi:** Giá trị sổ cái, spread và chênh lệch tỷ giá được ghi theo chính sách kế toán.

### 21.3. Quyền, hạn mức và trạng thái

17. **Đúng chủ tài khoản:** Tài khoản nguồn và đích được xác minh theo quy tắc sản phẩm.
18. **Đúng quyền:** Người lập/phê duyệt đáp ứng ma trận quyền tại thời điểm xác nhận.
19. **Đúng hạn mức:** Kiểm tra hạn mức giao dịch, ngày, khách hàng, kênh và loại tiền.
20. **Đủ nguồn:** Số dư khả dụng đủ cho vế nguồn và phí phải thu.
21. **Giữ chỗ:** Khoản giữ giảm khả dụng nhưng không tạo Ghi Nợ cuối nếu mô hình chưa ghi sổ.
22. **Tất toán giữ:** Khi giao dịch hoàn tất, khoản giữ chuyển thành ghi sổ đúng một lần.
23. **Tách trạng thái:** Báo giá, xác nhận, giữ tiền, ghi Nợ, ghi Có và quyết toán được phân biệt.
24. **Không hoàn tất một vế:** Giao dịch có một vế chưa thành công không được hiển thị hoàn tất.

### 21.4. Retry, lỗi một vế và đảo

25. **Retry cùng mã:** Gửi lại cùng mã và cùng dữ liệu chỉ trả trạng thái gốc/tiếp tục phần còn thiếu, không tạo cặp bút toán thứ hai.
26. **Xung đột mã:** Cùng mã nhưng khác cặp tiền, tài khoản hoặc số tiền bị từ chối và đưa vào tra soát.
27. **Hai giao dịch độc lập:** Hai mã và hai lần xác nhận riêng được xử lý độc lập nếu đủ số dư/hạn mức.
28. **Lỗi vế Nợ:** Nếu vế nguồn thất bại, không ghi Có ngoại tệ như giao dịch hoàn tất.
29. **Lỗi vế Có:** Nếu vế nguồn đã ghi Nợ nhưng vế đích lỗi, giao dịch ở trạng thái chờ/điều chỉnh và có thời hạn xử lý.
30. **Đảo giao dịch:** Đảo có mã liên kết với lệnh gốc, số tiền và tỷ giá/giá trị kế toán được xác định.
31. **Giải phóng hạn mức:** Giao dịch hủy/thất bại giải phóng đúng khoản giữ và hạn mức theo trạng thái thực tế.
32. **Không bù sai:** Không dùng vế của giao dịch khác để bù giao dịch thiếu vế.

### 21.5. Tải cao và đối soát

33. **Cạnh tranh số dư:** Nhiều lệnh đồng thời không được cùng sử dụng một số dư nguồn cũ.
34. **Độ trễ:** Có p50, p95, p99 cho báo giá, xác nhận, giữ tiền, ghi Nợ, ghi Có và cập nhật số dư.
35. **Giao dịch chưa rõ:** Timeout không tự động bị coi là thất bại; tra cứu mã FX và cả hai vế trước retry.
36. **Đối soát hai vế:** Mọi giao dịch hoàn tất có đủ bút toán Nợ/Có và cùng mã FX.
37. **Đối soát phí/tỷ giá:** Phí, tỷ giá, làm tròn và spread khớp báo giá và chính sách.
38. **Đối soát vị thế:** Hai vế khách hàng khớp với tài khoản vị thế ngoại tệ/clearing/Nostro liên quan.
39. **Đối soát cuối ngày:** Giao dịch một vế, giữ chỗ tồn, phí trùng và chênh lệch tỷ giá được đưa vào danh sách ngoại lệ.
40. **Dấu vết:** Mọi báo giá, xác nhận, phê duyệt, ghi sổ, retry, đảo và điều chỉnh có thời điểm, người/cơ chế thực hiện và mã tham chiếu.

## 22. Nguyên tắc vận hành xuyên suốt

Giao dịch đổi ngoại tệ giữa hai tài khoản phải được nhìn nhận như một giao dịch thống nhất gồm vế tiền đi và vế tiền đến. Mỗi vế có loại tiền và số tiền riêng, nhưng cùng dựa trên một chỉ thị, một mã giao dịch, một báo giá đã xác nhận và một quy tắc ngày giá trị. Phí, thuế và chênh lệch tỷ giá cần được tách riêng để khách hàng và ngân hàng đối chiếu được.

Ngân hàng phải kiểm tra số dư khả dụng, hạn mức và quyền trước khi chấp nhận; giữ nguồn tiền theo mô hình sản phẩm; và không báo hoàn tất khi mới ghi sổ một vế. Nếu một vế lỗi, phải hoàn tất vế còn thiếu theo tỷ giá đã khóa hoặc đảo giao dịch theo quy trình có căn cứ. Không dùng tỷ giá hiện tại hoặc giao dịch khác để bù sai lệch.

Retry cùng mã không được tạo thêm lần ghi Nợ/ghi Có; hai giao dịch độc lập cần có hai chỉ thị, hai báo giá và hai cặp bút toán riêng. Khi kết quả chưa rõ, tra cứu cả hai tài khoản, bút toán, khoản giữ, tỷ giá và vị thế ngoại tệ trước khi gửi lại hoặc điều chỉnh. Trong tải cao, tốc độ xử lý phải đi cùng tính đúng của số dư từng loại tiền và khả năng đối soát đầy đủ hai vế.
