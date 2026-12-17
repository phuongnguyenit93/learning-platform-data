# Thực hành tái lập biến động hạn mức từ hồ sơ và giao dịch

## 1. Mục tiêu nghiệp vụ

Hạn mức tín dụng là cam kết có điều kiện của ngân hàng đối với khách hàng. Số tiền được phê duyệt, số tiền đã cam kết trong hợp đồng, số dư khoản vay, nghĩa vụ ngoại bảng, phần đã dành chỗ cho giao dịch chờ xử lý và phần còn có thể sử dụng là các đại lượng khác nhau.

Khi một khoản vay được giải ngân, một thư tín dụng (LC) được phát hành, một bảo lãnh được giải tỏa hoặc một khoản gốc được thu, mức sử dụng hạn mức thay đổi theo quy tắc của sản phẩm và hợp đồng. Hồ sơ khoản vay, phê duyệt tín dụng, phụ lục hạn mức, điện LC, thư bảo lãnh, chứng từ thanh toán và bút toán phải cùng giải thích được biến động đó.

Bài thực hành tập trung vào việc tái lập số dư cam kết và mức sử dụng hạn mức từ các hồ sơ, sự kiện và ngày hiệu lực. Người học cần trả lời được:

- Hạn mức nào đã được phê duyệt và hạn mức nào đã có hiệu lực theo hợp đồng?
- Một khoản giải ngân, LC hoặc bảo lãnh tiêu thụ phần hạn mức nào?
- Khi thu gốc, sửa LC, thanh toán LC hoặc giải tỏa bảo lãnh, mức sử dụng thay đổi bao nhiêu?
- Khoản vay quay vòng và không quay vòng xử lý tiền gốc đã trả khác nhau thế nào?
- Khoản nào đang sử dụng hạn mức, khoản nào chỉ được dự phòng và khoản nào đã được giải phóng?
- Một yêu cầu gửi lại có phải giao dịch mới hay là lần gửi lại của cùng một yêu cầu?
- Khi hai yêu cầu hợp lệ cùng đến, hệ thống phải bảo vệ hạn mức tổng và tiểu hạn mức ra sao?
- Khi giao dịch chưa rõ kết quả, cần đối chiếu hồ sơ, bút toán và sổ cam kết nào trước khi thử lại?

Các số liệu trong bài là giả định đào tạo. Hệ số quy đổi LC/bảo lãnh, thứ tự sử dụng hạn mức, cách tính phí và thời điểm giải phóng thực tế phải theo hợp đồng, chính sách tín dụng và quy định của ngân hàng.

## 2. Các đại lượng phải tách biệt

| Đại lượng | Ý nghĩa nghiệp vụ | Căn cứ xác định |
|---|---|---|
| Hạn mức được phê duyệt | Mức tối đa cấp có thẩm quyền đã chấp thuận | Quyết định/phê duyệt tín dụng |
| Hạn mức cam kết có hiệu lực | Mức ngân hàng đã cam kết theo hợp đồng có hiệu lực, sau các điều kiện cần thiết | Hợp đồng tín dụng và phụ lục |
| Hạn mức sản phẩm/tiểu hạn mức | Phần cam kết dành riêng cho khoản vay, LC, bảo lãnh hoặc mục đích cụ thể | Quyết định cấp tín dụng và hợp đồng |
| Mức sử dụng đã ghi nhận | Nghĩa vụ đã phát sinh làm tiêu thụ hạn mức | Sổ khoản vay và sổ cam kết ngoại bảng |
| Mức dự phòng | Phần hạn mức đã dành cho yêu cầu được duyệt nhưng chưa hoàn tất giải ngân/phát hành | Hồ sơ yêu cầu và bản ghi reservation |
| Mức còn khả dụng | Phần có thể tiếp tục sử dụng sau khi trừ mức đã sử dụng và mức dự phòng | Sổ hạn mức tại thời điểm kiểm tra |
| Nghĩa vụ tiền tệ đã phát sinh | Dư nợ gốc, khoản phải thu do LC được thanh toán, hoặc nghĩa vụ tài chính khác | Sổ khoản vay/kế toán |
| Nghĩa vụ ngoại bảng | Cam kết LC hoặc bảo lãnh còn hiệu lực, chưa chuyển thành khoản phải thu đã tài trợ | Sổ cam kết và chứng từ phát hành |
| Hạn mức đã hủy/giảm | Phần cam kết không còn được rút hoặc phát hành theo phê duyệt/hợp đồng | Phụ lục, thông báo hủy hoặc sự kiện hết thời hạn |

**Không lấy hạn mức được phê duyệt làm số dư đã sử dụng.** Ví dụ, phê duyệt 5 tỷ VND không có nghĩa khách hàng đã vay 5 tỷ. Chỉ giao dịch giải ngân và các cam kết được phát hành mới tạo mức sử dụng theo quy tắc của ngân hàng.

**Không coi mọi khoản tiền khách trả là phần hạn mức được khôi phục.** Với hạn mức quay vòng, tiền gốc đã thu có thể tạo lại khả năng rút trong thời hạn còn hiệu lực. Với hạn mức không quay vòng, khoản gốc đã trả làm giảm dư nợ nhưng không mở lại quyền rút.

**Không trừ tiền ký quỹ khỏi mức sử dụng nếu chính sách không cho phép.** Tiền ký quỹ LC/bảo lãnh là tài sản bảo đảm hoặc nguồn thanh toán riêng; trong bài này, mức sử dụng được tính theo giá trị cam kết gộp, không bù trừ tiền ký quỹ.

## 3. Công thức tái lập hạn mức

Trong ví dụ, ngân hàng sử dụng giá trị danh nghĩa 100% của dư nợ gốc, LC chưa thanh toán và bảo lãnh còn hiệu lực để tính mức sử dụng. Các khoản lãi, phí chưa thanh toán được theo dõi riêng, không tiêu thụ hạn mức trong ví dụ.

\[
\text{Mức sử dụng} =
\text{Dư nợ gốc được tính hạn mức}
+ \text{Cam kết LC còn hiệu lực}
+ \text{Bảo lãnh còn hiệu lực}
\]

\[
\text{Khả dụng tổng} =
\text{Cam kết có hiệu lực}
- \text{Mức sử dụng}
- \text{Mức dự phòng}
\]

Với từng tiểu hạn mức:

\[
\text{Khả dụng tiểu hạn mức} =
\text{Tiểu hạn mức có hiệu lực}
- \text{Mức sử dụng thuộc tiểu hạn mức}
- \text{Dự phòng thuộc tiểu hạn mức}
\]

Một giao dịch chỉ được chấp nhận khi đồng thời đáp ứng:

1. Hạn mức tổng còn khả dụng.
2. Tiểu hạn mức tương ứng còn khả dụng.
3. Hạn mức và thời hạn sản phẩm còn hiệu lực.
4. Điều kiện giải ngân/phát hành đã hoàn tất.
5. Mục đích, đối tượng, đồng tiền và loại giao dịch phù hợp phê duyệt.
6. Các điều kiện tài chính, tài sản bảo đảm và nghĩa vụ khác không chặn giao dịch.

Nếu một tiểu hạn mức còn thiếu nhưng hạn mức tổng vẫn còn dư, ngân hàng không tự động chuyển phần dư từ tiểu hạn mức khác sang. Việc chuyển đổi phải có căn cứ phê duyệt và sửa đổi hợp đồng khi cần.

## 4. Hồ sơ hạn mức trong bài thực hành

### 4.1. Quyết định và hợp đồng

Ngân hàng cấp cho Công ty Cổ phần Minh Phát một hạn mức tín dụng quay vòng để tài trợ vốn lưu động và các cam kết thanh toán thương mại.

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-MP-017 |
| Mã hạn mức | FAC-2027-008 |
| Mã quyết định tín dụng | CR-APP-2027-008 |
| Mã hợp đồng | HĐHM-2027-008 |
| Khách hàng | Công ty Cổ phần Minh Phát |
| Đồng tiền hạn mức | VND |
| Hạn mức được phê duyệt | 5.000.000.000 VND |
| Hạn mức cam kết có hiệu lực | 5.000.000.000 VND |
| Loại hạn mức | Quay vòng |
| Ngày hiệu lực | 01/01/2027 |
| Hạn cuối giải ngân/phát hành mới | 30/09/2027 |
| Ngày hết hiệu lực cam kết | 31/12/2027 |
| Cơ chế sử dụng | Mức vay, LC và bảo lãnh cùng tiêu thụ hạn mức tổng |
| Hệ số tính LC/bảo lãnh | 100% giá trị danh nghĩa |
| Tiền ký quỹ | Theo từng giao dịch; không bù trừ mức sử dụng trong ví dụ |
| Lãi, phí | Theo hợp đồng riêng; không tính vào mức sử dụng hạn mức trong ví dụ |

Quyết định tín dụng và hợp đồng có cùng giá trị 5 tỷ VND trong tình huống này để dễ theo dõi. Trong hồ sơ thực tế, phải lưu riêng giá trị được phê duyệt, giá trị đã ký cam kết, giá trị có hiệu lực và giá trị được phép sử dụng tại từng thời điểm.

### 4.2. Các tiểu hạn mức

| Sản phẩm | Tiểu hạn mức | Quy tắc sử dụng |
|---|---:|---|
| Vay vốn lưu động và khoản phải thu từ LC được tài trợ | 3.500.000.000 | Dư nợ gốc còn lại tiêu thụ tiểu hạn mức |
| Thư tín dụng (LC) | 1.000.000.000 | Giá trị LC còn hiệu lực, chưa được thanh toán/giải phóng |
| Bảo lãnh ngân hàng | 500.000.000 | Giá trị bảo lãnh còn hiệu lực, chưa được giải tỏa |
| **Tổng** | **5.000.000.000** | Tổng ba tiểu hạn mức bằng hạn mức tổng |

Các tiểu hạn mức không phải ba hạn mức độc lập có thể cộng thêm ngoài 5 tỷ. Tổng mức sử dụng của chúng phải nằm trong hạn mức tổng và từng sản phẩm phải nằm trong tiểu hạn mức tương ứng.

### 4.3. Điều kiện chính

- Khoản vay được sử dụng cho vốn lưu động phục vụ hoạt động kinh doanh đã được phê duyệt.
- Mỗi lần giải ngân phải có đề nghị hợp lệ, chứng từ mục đích sử dụng vốn và xác nhận điều kiện tín dụng.
- LC chỉ được phát hành cho giao dịch mua hàng phù hợp với mục đích và hồ sơ thương mại được chấp thuận.
- Bảo lãnh chỉ được phát hành cho nghĩa vụ được ngân hàng phê duyệt, có người thụ hưởng và thời hạn xác định.
- Không có sự kiện vi phạm làm đình chỉ quyền sử dụng hạn mức.
- Giao dịch mới phải được phê duyệt trong thời hạn sử dụng từ 01/01/2027 đến hết 30/09/2027.
- Nghĩa vụ đã phát sinh tiếp tục được theo dõi cho đến khi thanh toán, hết trách nhiệm hoặc được giải phóng theo hợp đồng, kể cả khi thời hạn phát hành mới đã kết thúc.

## 5. Cách xác định mức sử dụng theo từng sản phẩm

### 5.1. Khoản vay

Mức sử dụng của tiểu hạn mức vay trong ví dụ bằng dư nợ gốc đã giải ngân và chưa thu hồi. Khi giải ngân, dư nợ tăng. Khi ngân hàng nhận và phân bổ tiền vào gốc, dư nợ giảm.

Khoản lãi phát sinh, phí cam kết, phí quản lý và lãi quá hạn được ghi nhận thành nghĩa vụ riêng. Chúng chỉ tiêu thụ hạn mức nếu hợp đồng hoặc chính sách tín dụng quy định rõ cách tính như vậy.

Với hạn mức quay vòng, gốc đã thu làm tăng khả năng rút lại trong thời hạn sử dụng, nhưng vẫn phải kiểm tra tiểu hạn mức, điều kiện giải ngân, thời hạn và các khoản dự phòng đang mở.

### 5.2. Thư tín dụng

Khi phát hành LC, giá trị cam kết thanh toán của ngân hàng làm tăng mức sử dụng ngoại bảng. Khi sửa tăng LC, phần tăng thêm tiêu thụ hạn mức. Khi sửa giảm, hủy hoặc hết hiệu lực, chỉ giải phóng phần được xác nhận đã giảm trách nhiệm theo điều kiện LC.

Khi LC được xuất trình và ngân hàng thanh toán:

- Phần LC đã được thanh toán giảm khỏi cam kết LC chưa thanh toán.
- Nếu ngân hàng tài trợ khoản thanh toán thành khoản phải thu/khoản vay đối với khách hàng, khoản tài trợ đó tăng trong tiểu hạn mức vay.
- Tổng mức sử dụng không giảm chỉ vì chuyển từ cam kết LC sang khoản vay được tài trợ.
- Không ghi nhận đồng thời toàn bộ giá trị đã thanh toán là LC còn hiệu lực và là khoản vay mới; phần đã chuyển đổi phải giảm ở sổ LC và tăng ở sổ khoản phải thu tương ứng.

Nếu khách hàng thanh toán ngay bằng tiền của mình và không phát sinh khoản tài trợ, phần LC đã thanh toán được giải phóng khỏi mức sử dụng sau khi bút toán thanh toán và nghĩa vụ LC được xác nhận.

### 5.3. Bảo lãnh

Khi phát hành bảo lãnh, ngân hàng ghi nhận cam kết ngoại bảng theo giá trị và thời hạn của thư bảo lãnh. Khi sửa tăng, mức sử dụng tăng; khi sửa giảm hoặc giải tỏa, chỉ giảm sau khi có chứng từ hợp lệ theo điều kiện bảo lãnh.

Không giải phóng bảo lãnh chỉ vì khách hàng yêu cầu hoặc vì ngày dự kiến hoàn thành nghĩa vụ đã qua. Cần kiểm tra thư bảo lãnh, điều kiện hết hiệu lực, thời gian xuất trình yêu cầu thanh toán và bằng chứng giải tỏa/chấm dứt trách nhiệm.

Nếu bảo lãnh bị gọi và ngân hàng phải thanh toán, phần cam kết bảo lãnh được chuyển thành khoản phải thu hoặc khoản tài trợ theo hồ sơ xử lý. Không giữ nguyên toàn bộ cam kết ngoại bảng đồng thời cộng toàn bộ số tiền đã trả vào khoản phải thu.

## 6. Tái lập chuỗi giao dịch của FAC-2027-008

### 6.1. Số dư đầu kỳ

Tại thời điểm hạn mức bắt đầu có hiệu lực ngày 01/01/2027:

| Thành phần | Mức sử dụng | Hạn mức |
|---|---:|---:|
| Vay vốn lưu động | 0 | 3.500.000.000 |
| LC | 0 | 1.000.000.000 |
| Bảo lãnh | 0 | 500.000.000 |
| **Tổng** | **0** | **5.000.000.000** |

Khả dụng tổng là 5 tỷ VND. Chưa có khoản vay, LC hoặc bảo lãnh nào phát sinh nên không ghi nhận mức sử dụng.

### 6.2. Giải ngân khoản vay lần thứ nhất

Ngày 05/01/2027, ngân hàng giải ngân 1.800.000.000 VND vào tài khoản của Minh Phát.

Điều kiện cần kiểm tra:

- Đề nghị giải ngân có chữ ký/thẩm quyền hợp lệ.
- Mục đích sử dụng vốn phù hợp quyết định tín dụng.
- Số tiền giải ngân không vượt tiểu hạn mức vay còn lại.
- Hạn mức tổng còn đủ.
- Tài sản bảo đảm và điều kiện duy trì còn hiệu lực.
- Không có lệnh giải ngân trùng đã được ghi nhận.

Sau giải ngân:

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Dư nợ gốc | 0 | +1.800.000.000 | 1.800.000.000 |
| LC | 0 | 0 | 0 |
| Bảo lãnh | 0 | 0 | 0 |
| Mức sử dụng tổng | 0 | +1.800.000.000 | 1.800.000.000 |
| Khả dụng tổng | 5.000.000.000 | -1.800.000.000 | 3.200.000.000 |

Tiểu hạn mức vay còn 1,7 tỷ VND. Số dư khoản vay tăng đúng số tiền đã giải ngân; không tăng bằng toàn bộ hạn mức 5 tỷ.

### 6.3. Phát hành LC

Ngày 10/01/2027, ngân hàng phát hành LC trị giá 700.000.000 VND, thời hạn xuất trình theo điều kiện LC và ngày hết hạn 30/06/2027.

Sau phát hành:

| Thành phần | Mức sử dụng sau phát hành |
|---|---:|
| Dư nợ gốc | 1.800.000.000 |
| LC còn hiệu lực | 700.000.000 |
| Bảo lãnh | 0 |
| **Tổng mức sử dụng** | **2.500.000.000** |
| **Khả dụng tổng** | **2.500.000.000** |

Tiểu hạn mức LC còn 300 triệu VND. LC là cam kết thanh toán của ngân hàng, nên tiêu thụ hạn mức ngay khi được phát hành có hiệu lực; không chờ đến khi người thụ hưởng xuất trình chứng từ.

### 6.4. Phát hành bảo lãnh

Ngày 15/01/2027, ngân hàng phát hành bảo lãnh thực hiện hợp đồng trị giá 500.000.000 VND.

| Thành phần | Mức sử dụng sau phát hành |
|---|---:|
| Dư nợ gốc | 1.800.000.000 |
| LC | 700.000.000 |
| Bảo lãnh | 500.000.000 |
| **Tổng mức sử dụng** | **3.000.000.000** |
| **Khả dụng tổng** | **2.000.000.000** |

Tiểu hạn mức bảo lãnh đã sử dụng hết 500 triệu. Dù hạn mức tổng còn 2 tỷ, ngân hàng không được phát hành thêm bảo lãnh nếu chưa có giải tỏa hoặc tăng tiểu hạn mức theo phê duyệt hợp lệ.

### 6.5. Thu gốc khoản vay

Ngày 05/02/2027, Minh Phát thanh toán 400.000.000 VND tiền gốc. Giả định tiền đã được nhận và phân bổ toàn bộ vào gốc theo hợp đồng.

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Dư nợ gốc | 1.800.000.000 | -400.000.000 | 1.400.000.000 |
| LC | 700.000.000 | 0 | 700.000.000 |
| Bảo lãnh | 500.000.000 | 0 | 500.000.000 |
| Mức sử dụng tổng | 3.000.000.000 | -400.000.000 | 2.600.000.000 |
| Khả dụng tổng | 2.000.000.000 | +400.000.000 | 2.400.000.000 |

Vì đây là hạn mức quay vòng và còn trong thời hạn sử dụng, phần gốc đã thu 400 triệu khôi phục khả năng rút vốn. Nếu khoản vay là không quay vòng, dư nợ vẫn giảm 400 triệu nhưng khả năng rút không tự tăng.

### 6.6. Sửa tăng giá trị LC

Ngày 10/02/2027, khách hàng yêu cầu sửa LC tăng từ 700.000.000 lên 900.000.000 VND. Ngân hàng phê duyệt và phát hành sửa đổi tăng 200.000.000 VND.

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Dư nợ gốc | 1.400.000.000 | 0 | 1.400.000.000 |
| LC | 700.000.000 | +200.000.000 | 900.000.000 |
| Bảo lãnh | 500.000.000 | 0 | 500.000.000 |
| Mức sử dụng tổng | 2.600.000.000 | +200.000.000 | 2.800.000.000 |
| Khả dụng tổng | 2.400.000.000 | -200.000.000 | 2.200.000.000 |

Tiểu hạn mức LC còn 100 triệu. Hồ sơ sửa đổi phải có phê duyệt, chấp thuận của các bên liên quan theo điều kiện LC và điện sửa đổi có hiệu lực. Một yêu cầu sửa tăng đang chờ phê duyệt chưa được tính là LC đã phát hành; nếu đã được duyệt và dành chỗ, phải ghi nhận dự phòng tương ứng.

### 6.7. Giải tỏa một phần bảo lãnh

Ngày 20/02/2027, bên thụ hưởng xác nhận giải tỏa 200.000.000 VND trong bảo lãnh 500.000.000 VND. Ngân hàng nhận đủ chứng từ theo điều kiện bảo lãnh và xác nhận phần trách nhiệm giảm có hiệu lực.

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Dư nợ gốc | 1.400.000.000 | 0 | 1.400.000.000 |
| LC | 900.000.000 | 0 | 900.000.000 |
| Bảo lãnh | 500.000.000 | -200.000.000 | 300.000.000 |
| Mức sử dụng tổng | 2.800.000.000 | -200.000.000 | 2.600.000.000 |
| Khả dụng tổng | 2.200.000.000 | +200.000.000 | 2.400.000.000 |

Tiểu hạn mức bảo lãnh còn 200 triệu. Không giải phóng toàn bộ 500 triệu khi chứng từ chỉ giải phóng một phần 200 triệu.

### 6.8. Giải ngân khoản vay lần thứ hai

Ngày 01/03/2027, ngân hàng giải ngân thêm 900.000.000 VND.

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Dư nợ gốc | 1.400.000.000 | +900.000.000 | 2.300.000.000 |
| LC | 900.000.000 | 0 | 900.000.000 |
| Bảo lãnh | 300.000.000 | 0 | 300.000.000 |
| Mức sử dụng tổng | 2.600.000.000 | +900.000.000 | 3.500.000.000 |
| Khả dụng tổng | 2.400.000.000 | -900.000.000 | 1.500.000.000 |

Tiểu hạn mức vay còn 1,2 tỷ. Tổng sử dụng vẫn thấp hơn hạn mức tổng và cả ba tiểu hạn mức đều đáp ứng.

### 6.9. LC được xuất trình và ngân hàng thanh toán

Ngày 05/03/2027, người thụ hưởng xuất trình bộ chứng từ hợp lệ trị giá 400.000.000 VND. Ngân hàng thanh toán và theo thỏa thuận tài trợ, ghi nhận khoản phải thu/khoản vay hoàn trả LC 400.000.000 VND đối với Minh Phát.

Trước khi thanh toán:

- Dư nợ gốc vay vốn lưu động: 2,3 tỷ.
- LC còn hiệu lực: 900 triệu.
- Bảo lãnh: 300 triệu.
- Tổng mức sử dụng: 3,5 tỷ.

Sau thanh toán và chuyển thành khoản tài trợ:

- Dư nợ gốc trong tiểu hạn mức vay: 2,3 tỷ + 400 triệu = 2,7 tỷ.
- LC còn hiệu lực chưa thanh toán: 900 triệu - 400 triệu = 500 triệu.
- Bảo lãnh: 300 triệu.
- Tổng mức sử dụng: 2,7 tỷ + 500 triệu + 300 triệu = 3,5 tỷ.
- Khả dụng tổng vẫn là 1,5 tỷ.

Đây là chuyển loại mức sử dụng từ cam kết LC sang khoản tài trợ đã phát sinh. Không ghi giảm tổng mức sử dụng 400 triệu rồi cũng không cộng thêm 400 triệu vào tổng sử dụng; hai bước giảm LC và tăng dư nợ bù trừ nhau.

### 6.10. Thu thêm gốc khoản vay

Ngày 10/03/2027, Minh Phát thanh toán 500.000.000 VND tiền gốc và ngân hàng xác nhận phân bổ toàn bộ vào gốc.

| Thành phần | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Dư nợ gốc | 2.700.000.000 | -500.000.000 | 2.200.000.000 |
| LC | 500.000.000 | 0 | 500.000.000 |
| Bảo lãnh | 300.000.000 | 0 | 300.000.000 |
| Mức sử dụng tổng | 3.500.000.000 | -500.000.000 | 3.000.000.000 |
| Khả dụng tổng | 1.500.000.000 | +500.000.000 | 2.000.000.000 |

Tiểu hạn mức vay còn 1,3 tỷ, LC còn 500 triệu và bảo lãnh còn 200 triệu.

### 6.11. Bảng tổng hợp lịch sử biến động

Đơn vị: tỷ VND.

| Ngày | Sự kiện | Dư nợ vay | LC còn hiệu lực | Bảo lãnh còn hiệu lực | Tổng sử dụng | Khả dụng tổng |
|---|---|---:|---:|---:|---:|---:|
| 01/01 | Hạn mức có hiệu lực | 0,0 | 0,0 | 0,0 | 0,0 | 5,0 |
| 05/01 | Giải ngân 1,8 | 1,8 | 0,0 | 0,0 | 1,8 | 3,2 |
| 10/01 | Phát hành LC 0,7 | 1,8 | 0,7 | 0,0 | 2,5 | 2,5 |
| 15/01 | Phát hành bảo lãnh 0,5 | 1,8 | 0,7 | 0,5 | 3,0 | 2,0 |
| 05/02 | Thu gốc 0,4 | 1,4 | 0,7 | 0,5 | 2,6 | 2,4 |
| 10/02 | Tăng LC 0,2 | 1,4 | 0,9 | 0,5 | 2,8 | 2,2 |
| 20/02 | Giải tỏa bảo lãnh 0,2 | 1,4 | 0,9 | 0,3 | 2,6 | 2,4 |
| 01/03 | Giải ngân 0,9 | 2,3 | 0,9 | 0,3 | 3,5 | 1,5 |
| 05/03 | LC thanh toán 0,4, chuyển thành khoản vay | 2,7 | 0,5 | 0,3 | 3,5 | 1,5 |
| 10/03 | Thu gốc 0,5 | 2,2 | 0,5 | 0,3 | 3,0 | 2,0 |

Số liệu trong bảng là mức sử dụng sau khi sự kiện đã hoàn tất và được ghi nhận có hiệu lực. Lệnh đang chờ phê duyệt hoặc chờ giải ngân phải được thể hiện ở phần dự phòng, không nhập nhầm vào số dư đã sử dụng.

## 7. Quản lý dự phòng hạn mức

### 7.1. Vì sao cần dự phòng

Một giao dịch có thể đã được phê duyệt nhưng chưa chuyển tiền hoặc chưa phát hành chứng từ cuối cùng. Nếu ngân hàng chỉ kiểm tra hạn mức tại thời điểm duyệt mà không dành chỗ, nhiều yêu cầu có thể cùng được duyệt dựa trên một phần khả dụng.

Ví dụ tại ngày 10/03/2027:

- Hạn mức tổng: 5 tỷ.
- Mức sử dụng: 3 tỷ.
- Khả dụng trước dự phòng: 2 tỷ.
- Một đề nghị giải ngân 600 triệu đã được phê duyệt, đang chờ hoàn tất thanh toán.

Ngân hàng ghi nhận dự phòng 600 triệu:

| Chỉ tiêu | Trước dự phòng | Sau dự phòng |
|---|---:|---:|
| Mức sử dụng đã ghi nhận | 3.000.000.000 | 3.000.000.000 |
| Dự phòng đang mở | 0 | 600.000.000 |
| Khả dụng cho yêu cầu mới | 2.000.000.000 | 1.400.000.000 |

Khi giải ngân thành công:

- Dư nợ gốc tăng 600 triệu.
- Dự phòng 600 triệu được đóng.
- Mức sử dụng đã ghi nhận tăng 600 triệu.
- Khả dụng mới vẫn là 1,4 tỷ.

Khi giao dịch bị hủy trước khi giải ngân:

- Không tăng dư nợ gốc.
- Đóng dự phòng sau khi có xác nhận hủy.
- Khả dụng được khôi phục về 2 tỷ.

Không đồng thời giữ dự phòng 600 triệu và cộng thêm 600 triệu dư nợ sau khi giao dịch đã giải ngân. Đây là cùng một cam kết chuyển trạng thái, không phải hai lần sử dụng.

### 7.2. Vòng đời dự phòng

| Trạng thái | Cách xử lý hạn mức |
|---|---|
| Mới tiếp nhận | Chưa dự phòng nếu chưa đạt điều kiện giữ chỗ theo quy trình |
| Đang thẩm định | Có thể chưa giữ chỗ hoặc giữ chỗ tạm thời theo chính sách |
| Được duyệt và giữ chỗ | Tăng dự phòng, giảm khả dụng cho yêu cầu khác |
| Đang giải ngân/phát hành | Tiếp tục giữ chỗ cho đến khi có kết quả |
| Hoàn tất | Chuyển dự phòng thành mức sử dụng đã ghi nhận |
| Từ chối/hủy/hết hiệu lực | Giải phóng dự phòng sau khi xác minh trạng thái cuối |
| Chưa rõ kết quả | Giữ trạng thái chờ đối soát; không tự giải phóng hoặc tạo thêm giao dịch |

Thời hạn giữ chỗ phải có quy tắc rõ ràng. Nếu dự phòng hết thời gian mà chưa có kết quả, ngân hàng cần đối chiếu với kênh giải ngân/phát hành trước khi giải phóng để tránh giải phóng nhầm một giao dịch đã hoàn tất nhưng phản hồi bị mất.

## 8. Phân biệt retry và hai giao dịch hợp lệ

### 8.1. Một yêu cầu bị gửi lại

Ngày 10/03/2027, Minh Phát gửi yêu cầu giải ngân 600 triệu với mã yêu cầu DR-2027-0310-006. Kênh trả lời chậm nên khách hàng gửi lại đúng yêu cầu này với cùng mã tham chiếu.

Đây là một chỉ thị nghiệp vụ được truyền lại. Ngân hàng phải tra cứu mã yêu cầu và trả lại trạng thái hiện tại:

- Nếu đang giữ chỗ: trả trạng thái đang chờ, không tạo thêm dự phòng.
- Nếu đã giải ngân: trả kết quả đã giải ngân, không tạo thêm bút toán.
- Nếu bị từ chối: trả lại kết quả từ chối, trừ khi khách tạo yêu cầu mới theo quy trình.
- Nếu chưa rõ kết quả: tiếp tục đối soát giao dịch gốc, không phát hành một lệnh tài chính mới.

Với mã yêu cầu trên, số tiền dự phòng hoặc số tiền giải ngân chỉ được ghi nhận một lần. Số lần gửi thông điệp không làm tăng mức sử dụng.

### 8.2. Hai yêu cầu độc lập

Ngày 10/03/2027, khách hàng có thể gửi hai yêu cầu giải ngân độc lập:

| Thuộc tính | Yêu cầu A | Yêu cầu B |
|---|---|---|
| Mã yêu cầu | DR-2027-0310-006A | DR-2027-0310-006B |
| Số tiền | 600.000.000 | 600.000.000 |
| Chứng từ | Bộ chứng từ A | Bộ chứng từ B |
| Mục đích | Thanh toán nhà cung cấp A | Thanh toán nhà cung cấp B |
| Chữ ký/phê duyệt | Hồ sơ A | Hồ sơ B |

Đây là hai chỉ thị riêng. Nếu cả hai được xác thực, được duyệt và đều nằm trong khả dụng tổng/tiểu hạn mức, ngân hàng phải ghi nhận cả hai. Không gộp chúng thành một chỉ thị chỉ vì cùng khách hàng và cùng số tiền.

Ngược lại, nếu chỉ thị A được gửi lại nhiều lần với cùng mã yêu cầu và cùng nội dung, ngân hàng chỉ được xử lý tài chính một lần.

### 8.3. Kiểm tra trong tình huống tải cao

Tại ngày 10/03, mức sử dụng là 3 tỷ, khả dụng tổng 2 tỷ và tiểu hạn mức vay còn 1,3 tỷ. Hai yêu cầu độc lập, mỗi yêu cầu 800 triệu, đến gần như đồng thời:

1. Yêu cầu A được kiểm tra và giữ chỗ 800 triệu. Khả dụng tổng còn 1,2 tỷ; khả dụng tiểu hạn mức vay còn 500 triệu.
2. Yêu cầu B được kiểm tra sau đó. Dù trước khi có A, yêu cầu B riêng lẻ phù hợp tiểu hạn mức, sau khi A đã giữ chỗ, B không còn đủ 800 triệu trong tiểu hạn mức vay và phải bị từ chối/chờ theo chính sách.
3. Nếu A được gửi lại với cùng mã, hệ thống trả lại trạng thái của A; không giữ thêm 800 triệu.
4. Nếu B có mã khác, đó vẫn là giao dịch riêng. Nó không được bỏ qua hoặc gộp vào A; trạng thái của B được quyết định theo khả dụng tại thời điểm kiểm tra.

Việc kiểm tra và giữ chỗ phải là một quyết định nguyên tử đối với hạn mức tổng và tiểu hạn mức. Không để hai yêu cầu cùng đọc số dư cũ rồi cùng chiếm một phần khả dụng đã không còn.

## 9. Điều kiện phê duyệt và quyền sử dụng hạn mức

### 9.1. Phê duyệt cấp hạn mức và phê duyệt giao dịch

Hai loại phê duyệt có mục đích khác nhau:

| Loại phê duyệt | Nội dung | Ví dụ |
|---|---|---|
| Phê duyệt cấp hạn mức | Cho phép ngân hàng cam kết một mức tổng, tiểu hạn mức, thời hạn, mục đích và điều kiện | Phê duyệt 5 tỷ cho Minh Phát |
| Phê duyệt giao dịch | Cho phép sử dụng một phần hạn mức cho một khoản vay, LC hoặc bảo lãnh cụ thể | Phê duyệt giải ngân 900 triệu hoặc phát hành LC 700 triệu |
| Phê duyệt sửa đổi | Thay đổi giá trị, thời hạn, mục đích, tiểu hạn mức hoặc điều kiện cam kết | Tăng LC thêm 200 triệu |
| Phê duyệt miễn/ngoại lệ | Chấp thuận miễn một điều kiện hoặc xử lý sai lệch trong thẩm quyền | Miễn một chứng từ theo chính sách được phép |

Phê duyệt hạn mức 5 tỷ không đồng nghĩa mọi yêu cầu sử dụng đều được tự động chấp thuận. Mỗi giao dịch phải đáp ứng điều kiện riêng và quyền phê duyệt tương ứng.

### 9.2. Ma trận kiểm soát ví dụ

| Vai trò nghiệp vụ | Trách nhiệm |
|---|---|
| Quan hệ khách hàng | Tiếp nhận yêu cầu, kiểm tra mục đích và bộ chứng từ ban đầu |
| Vận hành tín dụng | Kiểm tra điều kiện hợp đồng, số dư, tiểu hạn mức và trạng thái giao dịch |
| Bộ phận kiểm soát | Đối chiếu chứng từ, dữ liệu khách hàng, tài sản bảo đảm và kết quả giữ chỗ |
| Người có thẩm quyền phê duyệt | Phê duyệt giao dịch trong hạn mức thẩm quyền |
| Bộ phận giải ngân/phát hành | Thực hiện lệnh sau khi điều kiện và phê duyệt hoàn tất |
| Kế toán/đối soát | Kiểm tra bút toán, sổ khoản vay, sổ LC/bảo lãnh và chênh lệch |

Người lập yêu cầu không tự phê duyệt giao dịch của mình nếu quy định phân quyền yêu cầu kiểm soát độc lập. Thay đổi hạn mức tổng hoặc tiểu hạn mức phải được phê duyệt theo cấp có thẩm quyền; người vận hành không tự điều chỉnh số dư để làm cho giao dịch vượt hạn mức trở nên hợp lệ.

### 9.3. Khi cần phê duyệt lại

Phải xem xét phê duyệt lại khi:

- Số tiền yêu cầu vượt mức đã duyệt.
- Thay đổi mục đích hoặc loại sản phẩm.
- Tăng giá trị LC/bảo lãnh hoặc kéo dài thời hạn ngoài phạm vi đã duyệt.
- Chuyển tiểu hạn mức giữa các sản phẩm.
- Gia hạn hạn mức hoặc thay đổi ngày hết hiệu lực.
- Tài sản bảo đảm giảm giá trị, mất hiệu lực hoặc thay đổi chủ sở hữu.
- Khách hàng vi phạm điều kiện tài chính hoặc phát sinh sự kiện làm dừng quyền sử dụng.

Nếu phê duyệt mới chưa có hiệu lực hoặc phụ lục chưa được ký/hoàn tất theo điều kiện hợp đồng, không tính phần tăng vào hạn mức khả dụng.

## 10. Hết hạn, hủy và giải phóng cam kết

### 10.1. Hết thời hạn sử dụng mới

Ngày 30/09/2027 là ngày cuối được giải ngân/phát hành mới trong tình huống này. Sau ngày đó:

- Không tiếp nhận sử dụng mới từ phần hạn mức còn lại.
- Không tự động gia hạn chỉ vì khách hàng vẫn còn hạn mức chưa dùng.
- Các khoản vay, LC và bảo lãnh đã phát sinh vẫn được theo dõi theo ngày đáo hạn, ngày hết hạn và điều kiện của từng chứng từ.
- Phần cam kết chưa sử dụng được xử lý theo điều khoản hủy/giảm trong hợp đồng.

### 10.2. Hết hiệu lực cam kết tổng

Ngày 31/12/2027 là ngày hết hiệu lực cam kết tổng. Tuy nhiên, khoản vay đã giải ngân không biến mất và LC/bảo lãnh còn trách nhiệm không được tự động xóa chỉ vì hạn mức tổng hết hiệu lực.

Ngân hàng tiếp tục theo dõi:

- Dư nợ gốc đến khi thu đủ.
- Lãi và phí đến khi tất toán.
- LC đến khi thanh toán, hết trách nhiệm hoặc được hủy hợp lệ.
- Bảo lãnh đến khi hết trách nhiệm theo thư bảo lãnh và thời gian xuất trình yêu cầu.
- Các khoản phải thu hình thành khi ngân hàng đã thanh toán theo LC/bảo lãnh.

### 10.3. Phân biệt ngày hết hạn và ngày giải phóng

Ngày hết hạn ghi trên LC/bảo lãnh là một điều kiện quan trọng, nhưng việc giải phóng cam kết còn phụ thuộc điều khoản xuất trình, yêu cầu thanh toán và bằng chứng ngân hàng không còn trách nhiệm.

Ví dụ, thư bảo lãnh hết hạn ngày 30/09 nhưng cho phép người thụ hưởng xuất trình yêu cầu đến hết ngày làm việc tiếp theo hoặc trong một khoảng thời gian bổ sung. Không được giải phóng mức sử dụng trước khi kết thúc đúng thời hạn trách nhiệm và hoàn tất kiểm tra yêu cầu đã nhận.

### 10.4. Hủy phần hạn mức chưa sử dụng

Khi khách hàng yêu cầu hủy 500 triệu hạn mức chưa sử dụng:

- Xác định phần cam kết chưa dùng và không có dự phòng đang mở.
- Kiểm tra điều khoản hủy và phí hủy nếu có.
- Lấy phê duyệt đúng thẩm quyền.
- Ghi nhận ngày hiệu lực hủy.
- Giảm hạn mức cam kết có hiệu lực 500 triệu.
- Không giảm dư nợ, LC hoặc bảo lãnh đã phát sinh.

Nếu khách yêu cầu hủy 500 triệu nhưng đang có dự phòng 200 triệu, chỉ phần chưa bị ràng buộc mới được hủy theo quy tắc hợp đồng; phải xử lý dự phòng trước hoặc loại trừ phần đang chờ.

## 11. Bút toán và sổ cam kết

Các bút toán dưới đây minh họa mối liên hệ giữa sổ khoản vay, tiền gửi và sổ ngoại bảng. Tài khoản cụ thể phụ thuộc hệ thống tài khoản và chính sách kế toán của ngân hàng.

### 11.1. Giải ngân khoản vay

Khi giải ngân 1,8 tỷ VND vào tài khoản tiền gửi của Minh Phát:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng | 1.800.000.000 | |
| Tiền gửi thanh toán của Minh Phát | | 1.800.000.000 |

Sổ hạn mức ghi tăng mức sử dụng vay 1,8 tỷ. Sổ khoản vay ghi dư nợ gốc 1,8 tỷ. Hai sổ phải liên kết cùng mã hợp đồng, mã hạn mức, mã giải ngân và ngày giá trị.

### 11.2. Thu gốc

Khi thu 400 triệu tiền gốc:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của Minh Phát | 400.000.000 | |
| Cho vay khách hàng | | 400.000.000 |

Sổ khoản vay giảm dư nợ gốc 400 triệu; sổ hạn mức giảm mức sử dụng vay tương ứng và tăng khả dụng nếu khoản vay quay vòng còn thời hạn.

Nếu khách chuyển 450 triệu, trong đó 20 triệu là lãi và 30 triệu là phí, chỉ 400 triệu được phân bổ vào gốc. Mức sử dụng hạn mức giảm 400 triệu, không giảm toàn bộ 450 triệu.

### 11.3. Phát hành LC

Phát hành LC 700 triệu làm tăng cam kết ngoại bảng. Ví dụ sổ cam kết:

| Sổ cam kết LC | Giá trị |
|---|---:|
| Mã LC | LC-MP-2027-001 |
| Giá trị phát hành | 700.000.000 |
| Đã thanh toán | 0 |
| Đã hủy/giảm có hiệu lực | 0 |
| Cam kết còn lại | 700.000.000 |

Sổ hạn mức ghi tăng sử dụng LC 700 triệu. Việc nhận ký quỹ 10% (nếu có) được ghi nhận riêng theo tài khoản tiền gửi ký quỹ và không tự giảm cam kết LC trong ví dụ.

### 11.4. Thanh toán LC và chuyển thành khoản tài trợ

Khi ngân hàng thanh toán 400 triệu cho người thụ hưởng và tài trợ khoản phải thu đối với khách hàng:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Khoản phải thu/cho vay tài trợ LC | 400.000.000 | |
| Tiền gửi thanh toán tại ngân hàng đại lý/tiền thanh toán | | 400.000.000 |

Đồng thời:

- Sổ cam kết LC giảm 400 triệu.
- Sổ khoản vay/tài trợ LC tăng dư nợ 400 triệu.
- Sổ hạn mức chuyển 400 triệu từ tiểu hạn mức LC sang tiểu hạn mức vay.
- Tổng mức sử dụng hạn mức tổng không đổi.

Nếu khách hàng thanh toán bằng tiền gửi và không phát sinh khoản tài trợ, bút toán phải phản ánh thu tiền/chi tiền và phần LC được giải phóng; không tạo dư nợ khoản vay.

### 11.5. Phát hành và giải tỏa bảo lãnh

Phát hành bảo lãnh được ghi nhận trong sổ cam kết ngoại bảng theo giá trị và thời hạn. Khi giải tỏa một phần 200 triệu:

- Lưu văn bản giải tỏa hoặc bằng chứng hợp lệ từ người thụ hưởng.
- Giảm giá trị cam kết bảo lãnh còn lại từ 500 triệu xuống 300 triệu.
- Giảm mức sử dụng bảo lãnh 200 triệu.
- Tăng khả dụng tổng và tiểu hạn mức bảo lãnh 200 triệu.
- Lưu sự kiện giải tỏa, người kiểm tra và ngày hiệu lực.

Không ghi giảm dư nợ khoản vay vì giải tỏa bảo lãnh không phải là thu nợ.

### 11.6. Dự phòng hạn mức

Giữ chỗ 600 triệu cho giao dịch đang chờ không tạo bút toán Nợ/Có của dư nợ vay nếu tiền chưa giải ngân. Nó là số dư quản trị cam kết. Khi giao dịch hoàn tất, chuyển dự phòng sang sử dụng đã ghi nhận; khi hủy hợp lệ, giải phóng dự phòng.

### 11.7. Đảo giao dịch và điều chỉnh

Nếu một bút toán giải ngân sai phải được đảo:

- Lưu bút toán gốc, bút toán đảo và lý do.
- Kiểm tra tiền đã thực sự chuyển đi hay chưa.
- Nếu tiền đã chuyển, cần có giao dịch thu hồi/hoàn tiền thực tế; không chỉ đảo sổ khoản vay.
- Giảm mức sử dụng theo đúng sự kiện đảo/thu hồi có hiệu lực.
- Giữ liên kết giữa giao dịch gốc và giao dịch điều chỉnh.

Không xóa lịch sử giao dịch để làm cho số dư hiện tại khớp với hạn mức.

## 12. Đối soát cuối ngày

### 12.1. Các sổ phải đối chiếu

| Nguồn | Nội dung cần đối chiếu |
|---|---|
| Quyết định tín dụng | Hạn mức tổng, tiểu hạn mức, thời hạn, điều kiện và thẩm quyền |
| Hợp đồng/phụ lục | Giá trị cam kết có hiệu lực, ngày hiệu lực và các thay đổi |
| Sổ khoản vay | Dư nợ gốc, giải ngân, thu gốc, ngày giá trị |
| Sổ LC | Giá trị phát hành, sửa đổi, thanh toán, hủy và cam kết còn lại |
| Sổ bảo lãnh | Giá trị phát hành, sửa đổi, yêu cầu thanh toán, giải tỏa và hết trách nhiệm |
| Sổ dự phòng | Các yêu cầu đã giữ chỗ, trạng thái và thời điểm hết hạn giữ chỗ |
| Sổ cái kế toán | Bút toán tiền, khoản vay, khoản phải thu, phí và tài khoản ngoại bảng |
| Sao kê/đối tác thanh toán | Tiền thực nhận, tiền thực chuyển và trạng thái thanh toán |

### 12.2. Các phương trình kiểm tra

Đối với khoản vay:

\[
\text{Dư nợ gốc cuối ngày}
= \text{Dư nợ đầu ngày}
+ \text{Giải ngân có hiệu lực}
- \text{Gốc đã thu}
\pm \text{Điều chỉnh hợp lệ}
\]

Đối với LC:

\[
\text{LC còn hiệu lực}
= \text{Giá trị phát hành}
+ \text{Sửa tăng}
- \text{Sửa giảm}
- \text{Phần đã thanh toán/chuyển đổi}
- \text{Phần hủy/giải phóng có hiệu lực}
\]

Đối với bảo lãnh:

\[
\text{Bảo lãnh còn hiệu lực}
= \text{Giá trị phát hành}
+ \text{Sửa tăng}
- \text{Sửa giảm}
- \text{Phần đã gọi/đã thanh toán}
- \text{Phần giải tỏa có hiệu lực}
\]

Đối với hạn mức:

\[
\text{Khả dụng tổng}
= \text{Cam kết tổng có hiệu lực}
- \text{Mức sử dụng}
- \text{Dự phòng đang mở}
\]

Tổng mức sử dụng của các sản phẩm phải khớp với tổng mức sử dụng hạn mức. Tổng dự phòng không được trùng với mức đã ghi nhận. Mọi chênh lệch phải có mã sự kiện và trạng thái xử lý.

### 12.3. Giao dịch chưa rõ kết quả

Nếu yêu cầu giải ngân, thanh toán LC hoặc phát hành bảo lãnh timeout:

1. Tra cứu mã yêu cầu gốc, mã giao dịch và mã tham chiếu của kênh.
2. Kiểm tra trạng thái phê duyệt và dự phòng hạn mức.
3. Đối chiếu bút toán tiền và sổ sản phẩm.
4. Kiểm tra xác nhận của ngân hàng đại lý/người thụ hưởng nếu có.
5. Phân loại kết quả: chưa gửi, đã gửi nhưng chưa xác nhận, đã hoàn tất, bị từ chối hoặc cần điều tra.
6. Chỉ gửi lại khi đã xác định yêu cầu gốc chưa tạo hiệu lực tài chính và quy trình cho phép.

Không giải phóng dự phòng chỉ vì ứng dụng không nhận được phản hồi. Không tạo khoản vay thứ hai nếu giải ngân đầu tiên đã được ghi nhận nhưng phản hồi bị mất.

### 12.4. Tải cao và độ trễ

Vào ngày cuối kỳ hoặc khi nhiều chi nhánh cùng giải ngân/phát hành:

- Truy vấn khả dụng phải phản ánh cả mức sử dụng đã ghi nhận và dự phòng còn hiệu lực.
- Kiểm tra và giữ chỗ phải nhất quán giữa hạn mức tổng và tiểu hạn mức.
- Hai giao dịch đồng thời không được sử dụng cùng một phần khả dụng.
- Giao dịch đã hoàn tất phải có kết quả tra cứu được bằng mã tham chiếu.
- Mọi timeout phải giữ trạng thái chưa rõ cho đến khi đối soát xong.
- Số dư hạn mức sau xử lý phải khớp với sổ khoản vay, sổ cam kết và kế toán.

Có thể đặt mục tiêu tham chiếu p95 dưới 2 giây cho truy vấn khả dụng và p99 dưới 5 giây cho phản hồi giữ chỗ nội bộ trong điều kiện tải bình thường. Đây là giả định SLA để kiểm thử, không phải chuẩn bắt buộc cho mọi ngân hàng. Dù độ trễ tăng, hệ thống phải bảo toàn tính đúng của hạn mức và không cho phép vượt hạn mức do hai yêu cầu cùng đọc một số dư cũ.

## 13. Tình huống thực hành

### 13.1. Đề bài

Dựa trên hồ sơ FAC-2027-008, tái lập mức sử dụng và khả dụng sau các sự kiện:

1. Ngày 05/01 giải ngân 1,8 tỷ VND.
2. Ngày 10/01 phát hành LC 700 triệu VND.
3. Ngày 15/01 phát hành bảo lãnh 500 triệu VND.
4. Ngày 05/02 thu 400 triệu tiền gốc.
5. Ngày 10/02 sửa tăng LC thêm 200 triệu.
6. Ngày 20/02 giải tỏa một phần bảo lãnh 200 triệu.
7. Ngày 01/03 giải ngân thêm 900 triệu.
8. Ngày 05/03 thanh toán 400 triệu theo LC và chuyển phần đã thanh toán thành khoản tài trợ cho khách hàng.
9. Ngày 10/03 thu 500 triệu tiền gốc.
10. Tại ngày 10/03, xem xét dự phòng 600 triệu cho một yêu cầu giải ngân đang chờ.

Yêu cầu:

- Tính mức sử dụng của từng sản phẩm và khả dụng tổng sau mỗi sự kiện.
- Tính khả dụng từng tiểu hạn mức.
- Chỉ ra thời điểm LC được chuyển thành khoản tài trợ và ảnh hưởng đến tổng mức sử dụng.
- Phân biệt phần dự phòng với mức sử dụng đã ghi nhận.
- Xử lý hai yêu cầu độc lập cùng thời điểm và yêu cầu retry cùng mã.
- Liệt kê hồ sơ và bút toán cần đối chiếu trước khi đóng giao dịch.

### 13.2. Hướng dẫn tự đối chiếu

Tại ngày 10/03 sau khi thu 500 triệu gốc:

| Thành phần | Mức sử dụng | Tiểu hạn mức | Còn khả dụng |
|---|---:|---:|---:|
| Vay/tài trợ LC | 2.200.000.000 | 3.500.000.000 | 1.300.000.000 |
| LC | 500.000.000 | 1.000.000.000 | 500.000.000 |
| Bảo lãnh | 300.000.000 | 500.000.000 | 200.000.000 |
| **Tổng** | **3.000.000.000** | **5.000.000.000** | **2.000.000.000** |

Nếu giữ chỗ 600 triệu cho yêu cầu giải ngân:

- Mức sử dụng đã ghi nhận vẫn là 3 tỷ.
- Dự phòng tăng 600 triệu.
- Khả dụng tổng cho yêu cầu mới còn 1,4 tỷ.
- Tiểu hạn mức vay còn khả dụng sau dự phòng là 700 triệu.

Nếu giao dịch 600 triệu hoàn tất, dự phòng đóng và dư nợ tăng lên 2,8 tỷ. Tổng mức sử dụng thành 3,6 tỷ; khả dụng tổng vẫn là 1,4 tỷ.

Nếu giao dịch bị hủy hợp lệ trước giải ngân, dự phòng được giải phóng và khả dụng tổng trở lại 2 tỷ.

LC được thanh toán 400 triệu và chuyển thành khoản tài trợ không làm tổng sử dụng thay đổi: LC giảm 400 triệu, dư nợ tài trợ tăng 400 triệu. Nếu khách hàng dùng tiền của mình thanh toán và không phát sinh tài trợ, tổng sử dụng giảm 400 triệu sau khi việc thanh toán và giải phóng LC có hiệu lực.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| LIM-01 | Phê duyệt hạn mức 5 tỷ nhưng chưa giải ngân/phát hành | Mức sử dụng bằng 0 |
| LIM-02 | Hợp đồng có hiệu lực đúng 5 tỷ | Khả dụng ban đầu bằng 5 tỷ |
| LIM-03 | Yêu cầu vượt hạn mức tổng | Từ chối hoặc yêu cầu điều chỉnh có phê duyệt |
| LIM-04 | Tiểu hạn mức vay còn thiếu dù hạn mức tổng còn dư | Không tự chuyển dư từ sản phẩm khác |
| LIM-05 | Chuyển tiểu hạn mức | Chỉ có hiệu lực sau phê duyệt và sửa đổi hợp lệ |
| LIM-06 | Hạn mức hết thời hạn phát hành mới | Không nhận giao dịch mới; tiếp tục theo dõi nghĩa vụ cũ |
| LOAN-01 | Giải ngân 1,8 tỷ | Dư nợ và mức sử dụng vay tăng đúng 1,8 tỷ |
| LOAN-02 | Thu gốc 400 triệu | Dư nợ và mức sử dụng vay giảm đúng 400 triệu |
| LOAN-03 | Thu 450 triệu gồm 400 triệu gốc, 20 triệu lãi, 30 triệu phí | Chỉ giảm mức sử dụng vay 400 triệu |
| LOAN-04 | Hạn mức quay vòng còn thời hạn, thu gốc hợp lệ | Khả dụng được khôi phục theo số gốc thực thu |
| LOAN-05 | Hạn mức không quay vòng, thu gốc | Dư nợ giảm nhưng không tự khôi phục quyền rút |
| LC-01 | Phát hành LC 700 triệu | Mức sử dụng LC tăng 700 triệu ngay khi có hiệu lực |
| LC-02 | Sửa tăng LC 200 triệu | Mức sử dụng tăng đúng 200 triệu sau khi sửa đổi có hiệu lực |
| LC-03 | Sửa giảm LC 200 triệu | Chỉ giải phóng 200 triệu khi đủ điều kiện và có hiệu lực |
| LC-04 | Thanh toán LC 400 triệu bằng khoản tài trợ | LC giảm 400 triệu, dư nợ tài trợ tăng 400 triệu; tổng sử dụng không đổi |
| LC-05 | Thanh toán LC bằng tiền khách, không tài trợ | Giảm LC và tổng sử dụng sau khi thanh toán có hiệu lực |
| LC-06 | Tiền ký quỹ LC 10% | Không tự giảm mức sử dụng gộp trong ví dụ |
| BG-01 | Phát hành bảo lãnh 500 triệu | Mức sử dụng bảo lãnh tăng 500 triệu |
| BG-02 | Giải tỏa một phần 200 triệu | Cam kết còn lại là 300 triệu |
| BG-03 | Chỉ có yêu cầu của khách, chưa có chứng từ giải tỏa | Không giảm mức sử dụng bảo lãnh |
| BG-04 | Bảo lãnh hết ngày dự kiến nhưng còn thời gian xuất trình | Tiếp tục giữ mức sử dụng đến khi hết trách nhiệm |
| RES-01 | Giữ chỗ 600 triệu đã duyệt | Khả dụng giảm 600 triệu; dư nợ chưa tăng |
| RES-02 | Dự phòng chuyển thành giải ngân | Dự phòng đóng và dư nợ tăng cùng số tiền; khả dụng không thay đổi do chuyển trạng thái |
| RES-03 | Dự phòng bị hủy hợp lệ | Giải phóng dự phòng; không tạo bút toán dư nợ |
| RES-04 | Timeout khi chưa rõ giao dịch đã hoàn tất | Giữ trạng thái chờ đối soát; không tự giải phóng |
| IDEM-01 | Cùng mã yêu cầu được gửi lại nhiều lần | Chỉ một dự phòng và một hiệu lực tài chính |
| IDEM-02 | Hai mã yêu cầu độc lập cùng số tiền | Theo dõi và kiểm tra khả dụng riêng cho từng yêu cầu |
| IDEM-03 | Retry sau khi giao dịch gốc đã hoàn tất | Trả lại kết quả gốc, không giải ngân lần hai |
| IDEM-04 | Hai yêu cầu đồng thời cùng sử dụng một phần khả dụng | Chỉ chấp nhận tổng mức nằm trong hạn mức và tiểu hạn mức |
| AUTH-01 | Người lập tự phê duyệt giao dịch trái quy tắc phân quyền | Từ chối |
| AUTH-02 | Sửa tăng hạn mức chưa có phụ lục hiệu lực | Không cộng phần tăng vào khả dụng |
| AUTH-03 | Giao dịch vượt thẩm quyền người phê duyệt | Chuyển cấp có thẩm quyền |
| LED-01 | Giải ngân khoản vay | Sổ khoản vay và sổ hạn mức tăng khớp |
| LED-02 | Thu gốc | Sổ tiền, sổ khoản vay và sổ hạn mức giảm/khôi phục khớp |
| LED-03 | Phát hành LC | Sổ LC và sổ hạn mức tăng khớp |
| LED-04 | Thanh toán LC có tài trợ | Sổ LC giảm, sổ khoản vay tăng, tổng sử dụng không đổi |
| LED-05 | Giải tỏa bảo lãnh | Sổ bảo lãnh và sổ hạn mức giảm cùng giá trị |
| REC-01 | Đối chiếu cuối ngày | Tổng sử dụng bằng tổng dư nợ được tính hạn mức và cam kết ngoại bảng |
| REC-02 | Đối chiếu hạn mức tổng | Cam kết hiệu lực trừ sử dụng và dự phòng bằng khả dụng |
| REC-03 | Chênh lệch giữa sổ LC và sổ hạn mức | Tạo ngoại lệ có mã, chủ xử lý và trạng thái |
| REC-04 | Bút toán đảo giải ngân | Có liên kết giao dịch gốc và bằng chứng dòng tiền |
| EXP-01 | Hết thời hạn sử dụng mới | Chặn phát hành/giải ngân mới |
| EXP-02 | Hết hiệu lực hạn mức tổng | Không xóa dư nợ hoặc cam kết còn trách nhiệm |
| EXP-03 | Hủy phần hạn mức chưa sử dụng | Chỉ giảm cam kết chưa sử dụng theo phê duyệt |
| PERF-01 | Nhiều yêu cầu đồng thời | Không vượt hạn mức tổng hoặc tiểu hạn mức |
| PERF-02 | Truy vấn khả dụng tải cao | Đạt SLA p95/p99 đã thống nhất và phản ánh dự phòng |
| PERF-03 | Timeout sau khi đã ghi nhận giao dịch | Tra cứu được trạng thái, không tạo hiệu lực lần hai |
| PERF-04 | Hai giao dịch hợp lệ độc lập | Ghi nhận riêng từng giao dịch nếu cả hai đáp ứng hạn mức |

## 15. Kết luận mẫu hồ sơ hạn mức

FAC-2027-008 có hạn mức quay vòng 5 tỷ VND, gồm tiểu hạn mức vay 3,5 tỷ, LC 1 tỷ và bảo lãnh 500 triệu. Tại ngày 10/03/2027 sau các giao dịch trong tình huống, dư nợ vay là 2,2 tỷ, LC còn hiệu lực 500 triệu, bảo lãnh còn hiệu lực 300 triệu. Tổng mức sử dụng là 3 tỷ và khả dụng tổng là 2 tỷ.

Việc thanh toán 400 triệu theo LC và chuyển thành khoản tài trợ làm giảm cam kết LC 400 triệu đồng thời tăng dư nợ tài trợ 400 triệu; tổng sử dụng không đổi. Việc thu 500 triệu gốc sau đó làm giảm tổng mức sử dụng 500 triệu và khôi phục khả dụng do hạn mức quay vòng còn thời hạn.

Một yêu cầu giải ngân đã giữ chỗ phải được tính vào phần khả dụng cho giao dịch mới. Khi hoàn tất, dự phòng chuyển thành dư nợ; khi hủy hợp lệ, dự phòng được giải phóng. Retry cùng mã yêu cầu không tạo mức sử dụng thứ hai. Hai yêu cầu có mã và chứng từ độc lập được kiểm tra riêng, có thể cùng được ghi nhận nếu cả hai đáp ứng hạn mức tổng, tiểu hạn mức và điều kiện phê duyệt.

Hồ sơ chỉ được coi là khớp khi quyết định tín dụng, hợp đồng/phụ lục, sổ khoản vay, sổ LC, sổ bảo lãnh, sổ dự phòng, bút toán và dòng tiền thực tế giải thích cùng một trạng thái. Khi kết quả giao dịch chưa rõ, phải đối soát mã tham chiếu và bút toán gốc trước khi thử lại hoặc giải phóng hạn mức.

## 16. Những điểm cần nhớ

- Hạn mức được phê duyệt, cam kết có hiệu lực, mức sử dụng, dự phòng và khả dụng là các số dư khác nhau.
- Giao dịch chỉ được thực hiện khi đủ khả dụng tổng, khả dụng tiểu hạn mức và điều kiện sản phẩm.
- Giải ngân làm tăng dư nợ; thu gốc làm giảm dư nợ theo số tiền thực tế được phân bổ vào gốc.
- Hạn mức quay vòng có thể khôi phục khả dụng khi thu gốc trong thời hạn; hạn mức không quay vòng thì không tự khôi phục.
- LC và bảo lãnh tiêu thụ hạn mức từ khi cam kết có hiệu lực theo chính sách được xác định.
- Khi LC/bảo lãnh chuyển thành khoản tài trợ, phải giảm cam kết tương ứng và tăng khoản phải thu; không tính trùng.
- Dự phòng giữ chỗ làm giảm khả dụng nhưng chưa phải dư nợ hoặc cam kết đã phát hành.
- Retry cùng mã không tạo giao dịch tài chính thứ hai; hai chỉ thị hợp lệ độc lập phải được kiểm tra và ghi nhận riêng.
- Hết thời hạn sử dụng mới không xóa các nghĩa vụ đã phát sinh.
- Đối soát phải nối quyết định, hợp đồng, giao dịch, sổ sản phẩm, bút toán và tiền thực tế.
