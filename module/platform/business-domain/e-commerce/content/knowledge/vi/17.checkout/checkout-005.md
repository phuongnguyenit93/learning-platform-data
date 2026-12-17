# Tính và trình bày bản tổng kết tiền trước khi khách xác nhận

> **Trọng tâm bài học:** Tính và trình bày bản tổng kết trên đúng phần mua, tách từng lớp giảm khỏi nghĩa vụ và nguồn trả để khách biết chính xác nội dung sắp xác nhận. **Nguyên tắc cốt lõi:** Tổng khớp chưa đủ; mỗi đơn vị, khoản phí và nguồn phải có căn cứ ổn định để yêu cầu lặp không nhân thu và trả một phần không hoàn quá quyền.

## Mục tiêu học tập

- Phân biệt tiền hàng, nền xét, khoản giảm, tổng nghĩa vụ, nguồn trả dự kiến và thực thu trong một bản xác nhận.
- Tính và phân bổ từng lớp giảm, điểm đổi, phí và nguồn xuống từng đơn vị, bảo toàn tổng đến đồng.
- Thiết kế bản tổng kết ngắn cùng phần giải thích chi tiết, gắn sự đồng ý với đúng tập mua, phiên bản và nguồn trả.
- Đặc tả thay đổi số dư, điểm hoặc phương án giao, cùng tình huống tranh nguồn cuối, gửi lại và thu muộn.
- Kiểm chứng tiền và điểm khi trả một phần, bao gồm hai nguồn hoàn có trạng thái khác nhau và khoản đang chờ chiếm quyền.

## 1. Bản tổng kết tiền là nội dung khách sắp đồng ý, không chỉ là một phép cộng

Khách nhìn thấy “Cần thanh toán 793.400đ” rồi bấm xác nhận mua. Con số này vẫn chưa trả lời được họ đang mua những món nào, được giảm theo chương trình nào, có dùng 10.260 điểm hay không và 150.000đ số dư có thực sự được dùng để trả cho đơn hay chỉ đang được hiển thị như một quyền lợi. Nếu màn hình không phân biệt các ý nghĩa ấy, tổng số có thể đúng nhưng sự đồng ý của khách lại gắn với một giao dịch khác.

Trong thương mại điện tử, **bản tổng kết tiền trước xác nhận** cần nối được ba lớp:

- **Phần khách mua:** dòng, cấu hình, số lượng được chọn, quà và phương án nhận hàng.
- **Nghĩa vụ tiền của giao dịch:** tiền hàng sau từng lớp giảm, phí được tính, phần hỗ trợ và tổng giá trị phải được thanh toán.
- **Cách đáp ứng nghĩa vụ:** nguồn trả đã chọn, lượng điểm nếu được đổi theo chính sách giảm giá, số dư mua hàng và số cần trả bằng phương thức còn lại.

Một dòng “Đã tiết kiệm 366.600đ” không thay thế được bản tổng kết. Một dòng “Đã thanh toán 150.000đ” cũng không được dùng khi hệ thống mới dự định lấy 150.000đ từ số dư nhưng chưa có quyết định giữ hoặc ghi nợ thành công. Những nhãn này có thể làm khách hiểu rằng tiền đã được thu hoặc quyền đã được dành riêng, dù giao dịch chưa đi đến mốc đó.

Bài học tập trung vào việc tính, phân bổ và trình bày tiền ở ranh giới khách xác nhận. Việc xác thực người dùng, thiết kế mọi bước checkout hoặc tích hợp một cổng thanh toán cụ thể không phải trọng tâm. Thanh toán và giao hàng chỉ được xét khi chúng làm thay đổi số phải trả, nguồn trả, hiệu lực bản xác nhận hoặc quyền hoàn trên từng đơn vị hàng.

Đầu ra nghiệp vụ không phải một ảnh chụp có tổng đẹp mắt. Đó là một bản có thể dùng để giải thích: “Khách đã đồng ý mua đúng phần này, theo đúng cách tính này, với đúng nguồn trả này; mọi lần gửi lại cùng ý định đều phải dẫn về cùng kết quả.”

## 2. Phân biệt các con số trước khi đặt tên trường hoặc vẽ giao diện

### 2.1. Không dùng một trường “tổng tiền” cho nhiều nghĩa

| Con số | Ý nghĩa nghiệp vụ | Không được hiểu thành |
|---|---|---|
| Tiền hàng trước giảm | Thành tiền của phần hàng được chọn theo căn cứ giá đang được dùng | Toàn bộ hàng đang lưu trong giỏ, kể cả chưa chọn |
| Giảm trên dòng | Khoản giảm riêng cho một dòng hoặc một tập đơn vị | Giảm tiếp trên các dòng ngoài phạm vi |
| Nền xét điều kiện | Số được dùng kiểm tra ngưỡng của một chương trình | Luôn bằng nền thực nhận giảm hoặc tổng cần thanh toán |
| Giảm cấp giỏ | Khoản giảm theo chương trình phân bổ xuống tập dòng hợp lệ | Tiền tự thuộc về dòng nào được trả trước |
| Giá trị đổi điểm | Khoản giảm hoặc nguồn trả theo bản chất chính sách đã định | Đồng thời vừa giảm giá vừa là tiền đã thu |
| Phí trước hỗ trợ | Phí theo phương án giao, dịch vụ hoặc khoản mua thêm khách chọn | Tất cả đều được hỗ trợ bởi một nhãn “miễn phí giao” |
| Tổng nghĩa vụ | Giá trị giao dịch sau các khoản giảm và các phí hợp lệ | Số cần chuyển thêm nếu đã chọn một nguồn trả khác |
| Nguồn số dư dự kiến | Phần nghĩa vụ đề nghị thanh toán từ số dư mua hàng | Khoản khuyến mãi làm giảm giá trị hàng |
| Cần trả thêm | Nghĩa vụ còn lại sau các nguồn trả được chấp nhận | Số tiền đã được ngân hàng xác nhận thu |
| Khoản đang chờ | Số đang được xử lý nhưng chưa có kết quả cuối | Bằng không, có thể gửi thêm một lần đầy đủ |

Hai giỏ có cùng số cần chuyển thêm có thể khác hoàn toàn về quyền hoàn. Giỏ thứ nhất dùng mã giảm 100.000đ; giỏ thứ hai trả 100.000đ bằng số dư. Nếu trả lại hàng, giỏ thứ nhất không mặc nhiên được hoàn thêm 100.000đ tiền mặt, còn giỏ thứ hai có thể phải hoàn về đúng nguồn số dư theo chính sách nguồn trả.

### 2.2. Đơn vị tính phải xuyên suốt

“Giá 300.000đ” cần đi cùng đơn vị là một chiếc, một hộp hay một cấu hình đã hoàn tất. Với dòng có số lượng hai, khoản giảm trên dòng phải giải thích được đến từng đơn vị khi khách chỉ trả một chiếc. Với combo, có thể hiển thị một giá bộ nhưng vẫn cần căn cứ phân bổ cho các thành phần nếu chính sách cho phép hủy hoặc trả riêng.

Quà giá 0đ vẫn là một hàng phải thực hiện. Giá tham khảo của quà không được cộng vào số cần trả, không được cộng tiếp thành “tiết kiệm tiền” mà thiếu nhãn giải thích, và không trở thành khoản hoàn tự động khi khách gửi lại quà.

### 2.3. Chọn một cách xử lý giá đã gồm thuế hoặc chưa gồm thuế

Đặc tả cần ghi rõ giá và phí đang dùng đã bao gồm những nghĩa vụ nào, khoản nào sẽ được tính riêng và cơ sở nào được dùng. Không được vừa dùng giá đã gồm một khoản vừa cộng lại khoản ấy ở cuối.

Trong toàn bộ bộ dữ kiện của bài này, **các giá và phí đã là số phải tính theo giả định của tình huống; không phát sinh một lớp thuế tính thêm**. Bài không quy định cách lập chứng từ hay mức thuế áp dụng ngoài tình huống. Nếu hệ thống thực tế có lớp tính riêng, cần thêm nó vào đúng trình tự và dữ liệu phân bổ thay vì tự suy từ ví dụ này.

## 3. Chốt bộ dữ kiện và chính sách trước khi bấm máy tính

### 3.1. Giỏ mẫu G-51

Khách K-51 chọn mua toàn bộ phần sau và nhận tại địa chỉ Z1 bằng phương án giao tiêu chuẩn P1. Mọi dòng trong ví dụ là hàng của một bên bán; không có sự trộn lẫn khoản hỗ trợ giữa nhiều bên chịu tiền.

| Dòng | Đơn vị và số lượng chọn | Giá một đơn vị | Thành tiền trước giảm | Vai trò |
|---|---:|---:|---:|---|
| L-A | Bình A, 2 chiếc cùng cấu hình | 300.000đ | 600.000đ | Hàng mua, định danh A-1 và A-2 |
| L-B | Túi B, 1 chiếc | 400.000đ | 400.000đ | Hàng mua, định danh B-1 |
| L-C | Cốc C, 1 chiếc | 200.000đ | 200.000đ | Hàng mua, định danh C-1 |
| L-G | Quà G, 1 chiếc | 0đ | 0đ | Quà theo quyền, không phải hàng mua có doanh thu |

Tổng hàng mua trước giảm là 1.200.000đ. Nếu giỏ còn lưu một món khác nhưng chưa chọn, món ấy không tham gia mọi phép tính trong ca chính. Không được lấy giá trị toàn giỏ lưu để giúp phần chọn vượt ngưỡng.

### 3.2. Các quy tắc áp dụng cho ca chính

1. A giảm trực tiếp 10% trên giá 300.000đ mỗi chiếc. B và C không có giảm trực tiếp.
2. Mã M114 giảm 10% cho toàn bộ tiền hàng sau giảm trực tiếp, tối đa 114.000đ. Điều kiện là nền sau giảm trực tiếp đạt ít nhất 1.000.000đ. Phí và quà không tham gia nền xét hoặc nền nhận giảm.
3. Khách chọn đổi 10.260 điểm với tỷ lệ 1 điểm tương đương 10đ giảm tiền hàng. Theo **chính sách mẫu**, đây là một lớp giảm trên hàng sau mã, không phải một phương tiện thanh toán. Không phát sinh thu hay hoàn tiền mặt cho giá trị điểm đã đổi.
4. Ca chính cho phép lớp đổi điểm dùng cùng mã M114. Mức 102.600đ được phân bổ tỷ lệ theo tiền hàng sau mã, xuống từng đơn vị. Hệ thống không được vừa trừ lớp này khỏi hàng vừa tiếp tục liệt kê nó như một nguồn đã trả cho cùng nghĩa vụ.
5. Phí giao tiêu chuẩn là 40.000đ, phụ phí khu vực là 10.000đ. Quyền hỗ trợ giao giảm 30.000đ, chỉ tác động phí tiêu chuẩn. Khách còn chịu 20.000đ phí tổng cộng.
6. Quyền nhận G được xét theo nền hàng sau giảm trực tiếp, trước mã và trước đổi điểm, với ngưỡng 1.000.000đ. G còn đủ nguồn để giữ trong ca chính. Quyền này không tạo thêm giảm giá vào hàng.
7. Khách chọn trả 150.000đ bằng số dư mua hàng và phần còn lại qua phương thức ngân hàng. Số dư là nguồn thanh toán, không làm giảm giá trị giao dịch.
8. Bản tổng kết Q51 có hiệu lực sử dụng trong khoảng từ 09:00 đến trước 09:10, theo múi giờ UTC+7. Nó không tự giữ hàng, điểm, lượt mã hoặc số dư. Khi nhận ý định I51, cửa hàng phải chấp nhận đúng nội dung và chiếm đủ các nguồn cần thiết; nếu thiếu thì không tự thay thế bản khách đã đồng ý.
9. Sau chấp nhận, ca chính cho phép chờ thu ngân hàng trong 15 phút. Đây là hạn của trạng thái chờ thu/nguồn giữ đã được quyết định, không phải một lần kéo dài vô điều kiện của Q51.
10. Trong ví dụ trả một phần sau giao, giá và phân bổ của phần giữ được bảo lưu; không thu hồi G hoặc quyền hỗ trợ giao. Phí giao đã thực hiện không được hoàn trong ca ấy. Điểm đổi được phục hồi theo phân bổ và chính sách đã chốt; không đồng thời xử lý điểm tích mới vì bài không có chương trình tích điểm.

Các lựa chọn trên là **giả định học tập**, không phải khẳng định mọi cửa hàng phải vận hành như vậy. Nếu nghiệp vụ chọn xét lại mã, thu hồi quà hoặc coi điểm là nguồn trả, cần xây một nhánh chính sách khác với bộ số riêng. Không ghép kết quả của các nhánh vào cùng một lịch sử giao dịch.

## 4. Xây thứ tự tính và phạm vi của từng lớp

### 4.1. Một trình tự rõ ràng cho ca G-51

Thứ tự có ý nghĩa vì nền của lớp sau dùng kết quả lớp trước:

1. Chốt tập dòng và lượng được chọn, cấu hình, đơn vị tính và căn cứ giá.
2. Tính thành tiền từng dòng trước giảm.
3. Áp giảm trực tiếp của A vào đúng A-1 và A-2.
4. Xác định nền xét M114 và G; quyết định mã, mức giảm và quyền quà.
5. Phân bổ M114 xuống các đơn vị hàng nhận giảm.
6. Kiểm tra số điểm khách chọn, giới hạn sử dụng và quy tắc cộng hưởng; phân bổ 102.600đ giảm do điểm trên hàng sau mã.
7. Tính phí theo P1/Z1; áp hỗ trợ 30.000đ vào đúng phí tiêu chuẩn, không trừ tiếp vào phụ phí khu vực.
8. Cộng tiền hàng ròng với phí khách chịu thành tổng nghĩa vụ.
9. Áp nguồn số dư dự kiến, tính phần cần trả thêm; chuẩn bị quyết định giữ và sử dụng nguồn ở mốc được quy định.
10. Phát hành bản tổng kết có mã, phiên bản, thời hạn và tập điều kiện đủ để khách xác nhận.

Không áp mã lên phí chỉ vì một biến trung gian tên là `subtotal` chứa cả hàng và phí. Không lấy nền xét ngưỡng trước giảm trực tiếp nhưng lại giải thích là sau giảm trực tiếp. Không cần dùng một thuật toán kỹ thuật cụ thể để đặc tả được các kết quả này, nhưng phải ghi rõ đầu vào và các bất biến.

### 4.2. Nền xét và nền nhận có thể khác nhau

Ca chính cố ý dùng cùng nền 1.140.000đ cho điều kiện M114 và tập nhận giảm để dễ đối chiếu. Điều đó không phải quy tắc chung. Một chương trình khác có thể xét tổng hàng của cửa hàng nhưng chỉ giảm một nhóm hàng; khi ấy phải lưu cả hai tập.

Ví dụ nhánh độc lập: nếu M100 giảm 100.000đ chỉ cho B và C, sau giảm trực tiếp nền nhận là 600.000đ. Khoản này không được chia xuống A. Chỉ thay nhãn mã mà tái sử dụng bản phân bổ M114 của ca chính sẽ làm tiền trả từng món sai dù tổng giảm có vẻ hợp lý.

### 4.3. Các bất biến nên đưa vào yêu cầu

- Tổng thành tiền trước giảm bằng tổng giá đơn vị nhân lượng được chọn, theo đúng cấu hình.
- Mỗi khoản giảm được tính một lần, không làm tiền đơn vị âm và không vượt giá trị được phép nhận giảm.
- Tổng phân bổ của một lớp bằng đúng khoản giảm của lớp đó, đến đồng.
- Tổng tiền ròng từng đơn vị bằng tiền hàng ròng; quà giá 0 không tạo số phải thu.
- Phí khách chịu bằng phí hợp lệ trừ hỗ trợ đúng phạm vi; không âm, trừ khi có chính sách bù riêng được định danh khác.
- Tổng nghĩa vụ bằng tiền hàng ròng cộng phí khách chịu cùng các khoản khác được xác nhận, nếu có.
- Tổng các nguồn trả được chấp nhận bằng tổng nghĩa vụ; “cần trả thêm” không được âm hoặc bỏ sót một phần nguồn.
- Một khoản chỉ mang một bản chất trong cùng bản tính: giảm hoặc nguồn thanh toán, không đồng thời cả hai.

## 5. Ví dụ hoàn chỉnh: bản tổng kết Q51 và căn cứ giao dịch

### 5.1. Từ giá hàng đến tiền sau mã

Hai chiếc A giảm trực tiếp 60.000đ, còn 540.000đ. Nền M114 là 540.000 + 400.000 + 200.000 = 1.140.000đ, đạt ngưỡng. Mã giảm 114.000đ, đúng 10% nền và đúng trần.

| Dòng | Trước giảm | Giảm trực tiếp | Sau giảm trực tiếp | M114 phân bổ | Sau mã |
|---|---:|---:|---:|---:|---:|
| A × 2 | 600.000đ | 60.000đ | 540.000đ | 54.000đ | 486.000đ |
| B × 1 | 400.000đ | 0đ | 400.000đ | 40.000đ | 360.000đ |
| C × 1 | 200.000đ | 0đ | 200.000đ | 20.000đ | 180.000đ |
| G × 1 | 0đ | 0đ | 0đ | 0đ | 0đ |
| **Tổng** | **1.200.000đ** | **60.000đ** | **1.140.000đ** | **114.000đ** | **1.026.000đ** |

Quyền G được xác định trên nền 1.140.000đ của giả định, nên việc hàng sau mã xuống 1.026.000đ chưa làm mất G. Sau lớp đổi điểm, nền hàng còn thấp hơn nữa nhưng cũng không được tự chuyển nền xét quà sang con số mới.

### 5.2. Đổi điểm và phí giao

102.600đ đổi điểm bằng 10% của 1.026.000đ trong bộ số này. Đây là kết quả của lượng điểm khách chọn, không phải hệ thống tự chọn “đổi 10%” cho mọi khách.

| Đơn vị | Sau mã | Giảm do đổi điểm | Điểm đã phân bổ | Tiền hàng ròng |
|---|---:|---:|---:|---:|
| A-1 | 243.000đ | 24.300đ | 2.430 | 218.700đ |
| A-2 | 243.000đ | 24.300đ | 2.430 | 218.700đ |
| B-1 | 360.000đ | 36.000đ | 3.600 | 324.000đ |
| C-1 | 180.000đ | 18.000đ | 1.800 | 162.000đ |
| G-1 | 0đ | 0đ | 0 | 0đ |
| **Tổng** | **1.026.000đ** | **102.600đ** | **10.260** | **923.400đ** |

Phí phải được đối chiếu riêng:

- Phí tiêu chuẩn: 40.000đ.
- Hỗ trợ trên phí tiêu chuẩn: −30.000đ.
- Phụ phí khu vực: +10.000đ.
- Phí khách chịu: 40.000 − 30.000 + 10.000 = **20.000đ**.

Tổng nghĩa vụ Q51 là 923.400 + 20.000 = **943.400đ**. Sau nguồn số dư dự kiến 150.000đ, số cần trả thêm qua ngân hàng là **793.400đ**.

### 5.3. Một cách trình bày đủ rõ để xác nhận

Bản tổng kết có thể hiển thị như sau, đi cùng danh sách hàng mua và cấu hình ở phần trên:

```text
Bản tổng kết Q51 · phiên bản 1
Giao tiêu chuẩn P1 đến Z1
Có thể dùng để đề nghị mua trước 09:10, UTC+7

Tiền hàng trước giảm                     1.200.000đ
Giảm trực tiếp A                           -60.000đ
Mã M114                                  -114.000đ
Đổi 10.260 điểm                           -102.600đ
Tiền hàng sau giảm                         923.400đ

Phí giao tiêu chuẩn                         40.000đ
Hỗ trợ phí giao                            -30.000đ
Phụ phí khu vực                             10.000đ
Phí giao khách chịu                         20.000đ

Tổng giá trị cần thanh toán                 943.400đ
Dự kiến trả bằng số dư mua hàng            -150.000đ
Cần trả thêm qua ngân hàng                  793.400đ

Quà G × 1: 0đ, kèm theo điều kiện đã nêu.
Chưa có khoản ngân hàng nào được xác nhận thu.
Giá trị đổi điểm là giảm tiền hàng, không phải nguồn đã thanh toán.
```

Hai dòng 20.000đ “phí khách chịu” và các cấu phần 40.000/−30.000/10.000 là quan hệ tổng–chi tiết. Không được cộng cả 20.000đ lẫn ba cấu phần lần nữa. Tương tự, tiền hàng sau giảm 923.400đ đã bao gồm tác động của ba lớp giảm; không trừ chúng lại ở cuối.

Có thể rút gọn phần chi tiết sau một thao tác mở rộng trên màn hình nhỏ, nhưng tổng nghĩa vụ, nguồn đang dùng, phần cần trả thêm và mọi khoản phí khách phải chịu phải nhìn thấy đủ rõ trước nút xác nhận. Không giấu một khoản bắt buộc dưới nội dung quảng bá hoặc chỉ xuất hiện sau khi khách đã đồng ý mức cũ.

### 5.4. “Tiết kiệm” không được thay thế “phải trả”

Giảm tiền hàng của ca chính là 60.000 + 114.000 + 102.600 = **276.600đ**. Hỗ trợ giao là 30.000đ. Nếu muốn cộng thành một chỉ số lợi ích, phải nói rõ trong đó có 102.600đ giá trị khách đã dùng 10.260 điểm để đổi và 30.000đ hỗ trợ phí, không trình bày như toàn bộ là khoản được tặng thêm không điều kiện.

Số dư 150.000đ không được cộng vào “tiết kiệm”. Đây là một phần giá trị dùng để thanh toán. Giá tham khảo của G cũng không được lẫn vào 276.600đ giảm tiền hàng thực tế.

### 5.5. Sản phẩm bàn giao TK-Q51: từ bản hiển thị đến kết quả có thể đối chiếu

Bộ TK-Q51 dùng toàn bộ dữ kiện G-51 tại mục 3 và các bảng mục 5.1–5.3. Đầu ra không chỉ là bản chữ cho khách: nó gồm bản nội dung đã đồng ý, phân bổ theo đơn vị, gán nguồn ở mục 6.2 và sổ quyết định dưới đây. Các định danh là dữ kiện mẫu phục vụ nghiệm thu, không bắt buộc hệ thống dùng đúng tên trường.

| Thành phần bàn giao | Nội dung chốt cho ca chính | Điều kiện dùng |
|---|---|---|
| Phần mua | A-1/A-2/B-1/C-1 cùng cấu hình; G-1 theo quyền; Z1/P1 | Món chưa chọn không góp ngưỡng hoặc được tự đưa vào đơn |
| Bản tiền | A10 → M114 → đổi 10.260 điểm; hàng 923.400đ; phí 20.000đ; nghĩa vụ 943.400đ | Giữ cả nền xét và từng phân bổ, không chỉ tổng |
| Bản nguồn | Dự kiến số dư 150.000đ, ngân hàng 793.400đ; thứ tự gán A-1/A-2/B-1/C-1/phí | Mốc xem chưa phải giữ hoặc thực thu |
| Bản đồng ý | Q51/v1 của G-51/v8, K-51, nội dung nguồn trả và quà; dùng mới [09:00,09:10), UTC+7 | Đổi nguồn dù tổng không đổi vẫn phải theo bản khách đồng ý |
| Kết quả nhận | I51 → một O51 lúc 09:08 khi đủ hàng/quyền/điểm/số dư; chờ thu đến 09:23 | Chưa rõ kết quả thì đối chiếu I51, không mở cam kết thứ hai |
| Căn cứ trả B | R-B51 nhận đúng B-1; 324.000đ về ngân hàng, 3.600 điểm phục hồi; phí/G bảo lưu như mục 3 | Không dùng hiệu số giỏ mới để thay phần B đã trả |

**Sổ diễn biến ca thành công.** Chính sách mẫu trừ điểm và ghi nợ số dư khi thu đủ và chuyển phục vụ. Lượng giữ A:2/B:1/C:1/G:1 chuyển sang nghĩa vụ rồi xuất một lần; không vừa ghi giữ vừa ghi nghĩa vụ riêng cho cùng lượng. Hồ sơ điểm RP-B51 và tiền RF-B51 là hai kết quả độc lập dưới một quyền trả B.

| Mốc | Điều khách/vận hành thấy | Tiền theo nguồn | Điểm và lượng |
|---|---|---|---|
| CS00 — xem Q51 lúc 09:00 | Nghĩa vụ 943.400đ; dự kiến số dư 150.000đ; cần trả thêm 793.400đ | Thực thu 0đ; không ghi “đã trả 150.000đ” | Dự kiến đổi 10.260, chưa tự giữ; G hiển thị 0đ |
| CS01 — chấp nhận I51 lúc 09:08 | Một O51 đúng Q51/v1; chờ thu trước 09:23 | Giữ số dư 150.000đ; ngân hàng chưa thu | Giữ 10.260 điểm và A:2/B:1/C:1/G:1 đúng một lần |
| CS02 — gửi lại I51 lúc 09:11 | Trả O51 hoặc trạng thái của I51; không ép đồng ý giá hiện tại | Không thêm giữ, ghi nợ hay lệnh thu đầy đủ mới | Không giữ thêm điểm/quà/hàng dù Q51 hết hạn dùng mới |
| CS03 — thu đủ lúc 09:12, chuyển phục vụ rồi giao đủ | “Đã thanh toán” có căn cứ theo từng nguồn; phần hàng thuộc O51 | Ghi nợ số dư 150.000đ, ngân hàng 793.400đ; tổng 943.400đ | Trừ 10.260 điểm một lần, chuyển giữ và xuất đúng lượng; tác vụ 09:23 không giải phóng lượng phải giao |
| CS04 — nhận B-1 và duyệt R-B51 | Quyền hoàn tiền 324.000đ, quyền phục hồi 3.600 điểm | RF-B51 chờ 324.000đ, chưa được gọi tiền đã về | B vào khu kiểm tra; chưa tăng khả dụng hứa bán |
| CS05 — RP-B51 thành công, RF-B51 còn chờ | “Điểm đã phục hồi; tiền đang xử lý” | Hoàn tiền thành công 0đ; đang chờ 324.000đ chiếm toàn bộ quyền B-1 | Phục hồi 3.600 điểm một lần; điểm đổi ròng 6.660 |
| CS06 — RF-B51 thành công, xác nhận tới lại | Hồ sơ tiền hoàn tất đúng một lần; xem được nguồn/căn cứ | Hoàn ngân hàng 324.000đ; ngân hàng ròng 469.400đ + số dư ròng 150.000đ = 619.400đ | Không phục hồi điểm lần hai, không nhận B lần hai |

Nhánh thiếu B **trước CS01** độc lập với ca thành công: giữ B của K-52 phải được tôn trọng, không nhận Q51 đủ hàng. Mức 324.000đ không phải số được phép trừ đơn giản để nhận giỏ thiếu B, vì nền mã và quà cũng đổi. Phải tính bản lựa chọn mới rồi xin đồng ý nếu khách muốn tiếp tục.

Nhánh thu muộn **thay CS03 trở đi** dùng đúng mục 9.4: đến 09:23 đã xác định hết giữ hợp lệ, điểm và số dư chưa dùng được giải phóng, B thuộc K-52, cửa hàng không tiếp tục đơn. Thực nhận ngân hàng 793.400đ phát sinh một nghĩa vụ hoàn 793.400đ, không hoàn 943.400đ hoặc phục hồi điểm lần hai. Không cộng khoản hoàn B sau giao vào nhánh này vì nhánh không giao B.

### 5.6. Vì sao chọn cách thiết kế này?

1. **Tách bản giá và bản nguồn** giúp giải thích tình huống mất 50.000đ số dư: nghĩa vụ vẫn 943.400đ nhưng ngân hàng tăng từ 793.400đ lên 843.400đ. Nếu một trường duy nhất vừa là giá vừa là nguồn, hệ thống khó nhận ra phải xin đồng ý khác.
2. **Giữ phân bổ và thứ tự gán nguồn theo định danh ổn định** cho phép trả B chỉ hoàn ngân hàng 324.000đ; trả A-1 lại chia 150.000đ số dư và 68.700đ ngân hàng. Đổi thứ tự hiển thị không được đổi quyền ấy.
3. **Tách ba hạn và nhận diện ý định trước xét bản hết hạn** bảo vệ O51 đã nhận 09:08 khi khách gửi lại 09:11. Không dùng hạn Q51 để hủy đơn, cũng không dùng O51 để kéo dài quyền dùng mới Q51 cho người khác.
4. **Quyền điều chỉnh có trạng thái riêng theo tiền và điểm** ngăn nhãn “đã hoàn” che khoản tiền chưa rõ. Cùng R-B51 đã chiếm quyền thì nhân viên thứ hai không được phát thêm 324.000đ, dù việc phục hồi điểm đã xong.

### 5.7. Bộ Given–When–Then cho TK-Q51 và nhánh biên

| Mã | Given — dữ kiện đầu | When — hành động | Then — kết quả nghiệm thu |
|---|---|---|---|
| CS-G1 | G-51 đúng dữ kiện mục 3, chưa giữ nguồn | Xem Q51 | Hàng ròng 923.400đ; phí 20.000đ; nghĩa vụ 943.400đ; dự kiến số dư 150.000đ và ngân hàng 793.400đ, không báo đã thu |
| CS-G2 | Q51/v1 đã đồng ý; đủ A:2/B:1/C:1/G:1, điểm và số dư lúc 09:08 | Chấp nhận I51 rồi gửi lại cùng nội dung 09:11 | Một O51 và một bộ giữ; không từ chối kết quả cũ chỉ vì 09:10 đã qua |
| CS-G3 | Nhánh trước chấp nhận: khả dụng số dư chỉ còn 100.000đ, các lớp hàng còn nguyên | I51 đề nghị nguồn của Q51/v1 | Không tự thu 843.400đ; trả lựa chọn bản mới có số dư 100.000đ/ngân hàng 843.400đ nếu khách chọn phương án đó |
| CS-G4 | O51 đã thu đủ 09:12 và chuyển phục vụ | Tác vụ chờ thu cũ chạy 09:23 | Không giải phóng hàng, không đảo điểm/số dư đã dùng; bản tiền O51 giữ nguyên |
| CS-G5 | O51 giao/thu đủ, nhận đúng B-1 đủ điều kiện | Duyệt R-B51, RP-B51 thành công còn RF-B51 chờ | Chỉ phục hồi 3.600 điểm; 324.000đ chờ chiếm quyền, không gọi hoàn tất mọi nguồn |
| CS-G6 | CS05 đã xảy ra, RF-B51 chưa rõ | Hồ sơ khác nhắm B-1 hoặc cùng xác nhận hoàn tiền tới hai lần | Không cấp thêm quyền B-1; sau thành công tổng tiền hoàn 324.000đ, ròng 619.400đ, điểm đổi ròng 6.660 |
| CS-G7 | Nhánh độc lập: Q51 còn hạn nhưng B cuối đã thuộc K-52 | Xin chấp nhận đủ bản Q51 | Không nhận thiếu theo giá cũ, không giành lại B hoặc tự đổi quà/điểm; đối chiếu phần giữ tạm |
| CS-G8 | Nhánh độc lập đã hết/giải phóng giữ 09:23, chưa ghi nợ số dư/điểm, không tiếp tục | Thực nhận ngân hàng 793.400đ, thông báo tới lặp | Một thực thu và một nghĩa vụ hoàn 793.400đ, không 943.400đ; không cộng khoản trả B của ca thành công |

Các bảng là **sản phẩm yêu cầu và kết quả mong đợi** để chuẩn bị nghiệm thu, không phải bằng chứng đã chạy cổng thanh toán, render giao diện hoặc kiểm thử hệ thống. Mỗi nhánh độc lập phải khởi tạo lại bộ dữ kiện riêng.

## 6. Nguồn trả, điểm và làm tròn phải giải thích được đến từng đơn vị

### 6.1. Tách dự kiến, giữ và thực hiện

Trước khi I51 được chấp nhận, Q51 mới cho biết khách **muốn dùng** 10.260 điểm và 150.000đ số dư. Hai phiên checkout có thể cùng nhìn thấy các lượng ấy. Để không dùng vượt, ở mốc chính sách quy định phải có kết quả giữ hoặc sử dụng đủ, gắn với đúng ý định.

| Mốc | Điểm đổi | Số dư mua hàng | Ngân hàng |
|---|---|---|---|
| Xem Q51 | Dự kiến 10.260, chưa tự làm giảm khả dụng | Dự kiến 150.000đ, chưa được gọi là đã thu | Cần trả thêm 793.400đ |
| I51 được chấp nhận, giữ đủ | Giữ 10.260 theo quyền của O51 | Giữ 150.000đ theo O51 | Chờ thu 793.400đ |
| Thu đủ và chuyển phục vụ theo ca chính | Trừ 10.260 một lần | Ghi nợ 150.000đ một lần | Xác nhận thu 793.400đ một lần |
| Thất bại chắc chắn trước dùng nguồn | Giải phóng phần giữ theo hạn/chính sách | Giải phóng phần giữ | Không ghi đã thu khi chỉ nhận lỗi kết nối |
| Trả B sau giao, theo ca chính | Phục hồi 3.600 điểm theo hồ sơ trả | Không hoàn số dư cho B nếu B chưa dùng nguồn ấy | Hoàn 324.000đ ngân hàng một lần |

Bảng là các mốc của chính sách mẫu. Nếu hệ thống ghi nợ số dư ở mốc sớm hơn, bản tổng kết và luồng thất bại phải diễn đạt đúng mốc đó, không dùng nguyên chữ “giữ” để che một lần ghi nợ đã xảy ra.

### 6.2. Chốt quy tắc gán nguồn khi trả nhiều nguồn

Tổng nguồn khớp chưa đủ nếu không biết món trả sẽ về nguồn nào. Ca chính chọn một quy tắc minh họa: số dư được gán theo thứ tự ổn định A-1, A-2, B-1, C-1, sau đó phí, đến hết 150.000đ; phần còn lại trả ngân hàng. Đây chỉ là quy tắc mẫu, không phải tiêu chuẩn mặc định cho mọi dịch vụ.

| Phần nghĩa vụ | Giá trị sau mọi giảm | Gán số dư | Gán ngân hàng |
|---|---:|---:|---:|
| A-1 | 218.700đ | 150.000đ | 68.700đ |
| A-2 | 218.700đ | 0đ | 218.700đ |
| B-1 | 324.000đ | 0đ | 324.000đ |
| C-1 | 162.000đ | 0đ | 162.000đ |
| Phí khách chịu | 20.000đ | 0đ | 20.000đ |
| **Tổng** | **943.400đ** | **150.000đ** | **793.400đ** |

Với quy tắc này, trả A-1 theo ca bảo lưu làm phát sinh quyền hoàn 150.000đ về số dư và 68.700đ về ngân hàng, kèm phục hồi 2.430 điểm. Không được hoàn cả 218.700đ ngân hàng rồi tiếp tục ghi có 150.000đ số dư.

Nếu doanh nghiệp chọn hoàn nguồn theo tỷ trọng hoặc một quy tắc khác, cần đặc tả giới hạn từng nguồn, phần đã hoàn, phần đang xử lý và cách làm tròn. Khách nên biết bản chất “hoàn về nguồn nào” từ chính sách có thể tiếp cận trước xác nhận; không cần dồn mọi dòng kỹ thuật vào phần tổng ngắn.

### 6.3. Phần dư một đồng không được để màn hình tự quyết

Nhánh độc lập để kiểm tra làm tròn: có ba đơn vị X1, X2, X3 cùng 100.000đ và mã giảm tổng 10.000đ. Quy tắc mẫu là lấy phần nguyên trước, giao phần dư theo phần lẻ giảm dần; hòa thì theo định danh đơn vị ổn định.

Mỗi phần lý tưởng là 3.333,333…đ. Sau phần nguyên, đã phân 9.999đ; một đồng còn lại được gán cho X1. Kết quả:

- X1 giảm 3.334đ, ròng 96.666đ.
- X2 và X3 mỗi đơn vị giảm 3.333đ, ròng 96.667đ.
- Tổng giảm 10.000đ, tổng hàng ròng 290.000đ.

Đổi thứ tự hiển thị X3 lên đầu không được chuyển đồng dư từ X1 sang X3 trong bản đã chốt. Nếu khách trả X1, quyền hàng gốc là 96.666đ theo giả định bảo lưu, không phải 96.667đ do chia lại tổng cho ba.

## 7. Trình bày thay đổi và lựa chọn, không chỉ làm nổi bật con số thấp nhất

### 7.1. Điều gì phải thấy trước nút xác nhận?

Người phân tích cần chỉ rõ thông tin luôn hiện và thông tin được mở xem chi tiết. Ít nhất khách phải biết tập hàng được chọn, lượng/cấu hình, tổng nghĩa vụ, nguồn trả, số trả thêm, phương án nhận hàng và mọi phí bắt buộc. Các điều kiện có thể làm mất quà hoặc phát sinh xử lý khác khi trả một phần phải được dẫn rõ tới chính sách phù hợp.

Tên nút cần khớp hành động. “Xác nhận mua và tiếp tục trả 793.400đ” khác “Đã trả 793.400đ”. Trong ca COD độc lập, “Cần trả khi nhận” khác “Cần trả ngay”. Cùng một con số không cho phép dùng cùng nhãn.

### 7.2. Khi số dư không đủ, không tự che bằng nguồn khác

Giả sử trước I51, một giao dịch khác làm số dư khả dụng chỉ còn 100.000đ. Nếu vẫn dùng toàn bộ nội dung còn lại của Q51, tổng nghĩa vụ vẫn 943.400đ nhưng phần ngân hàng sẽ tăng thành **843.400đ**.

Đó là một bản nguồn trả khác. Không được giữ nhãn “đã dùng 150.000đ số dư” rồi thu 843.400đ; cũng không được tự tăng số ngân hàng trong một lệnh dựa trên đồng ý 793.400đ. Cần trả thay đổi, cho khách chọn dùng 100.000đ hoặc đổi nguồn, rồi đồng ý đúng bản mới theo chính sách.

Trong nhánh không dùng số dư nhưng vẫn đổi điểm như cũ, ngân hàng phải đáp ứng toàn bộ **943.400đ**. Không được cộng lại 150.000đ vào tổng nghĩa vụ; chỉ thay cơ cấu nguồn.

### 7.3. Khi điểm không đủ, thay đổi là giá hàng, không chỉ nguồn

Nếu khách bỏ đổi điểm và mọi điều kiện khác vẫn được giả định giữ nguyên, hàng sau mã là 1.026.000đ; cộng phí 20.000đ được **1.046.000đ**. Dùng số dư 150.000đ thì ngân hàng cần **896.000đ**.

So với ca chính, tổng nghĩa vụ tăng 102.600đ và tiền theo đơn vị cũng thay đổi: A trở lại 243.000đ mỗi chiếc, B 360.000đ, C 180.000đ. Vì vậy không đủ chỉ báo “điểm không khả dụng”. Cần thể hiện giá trị tác động, số điểm không còn sử dụng, tổng mới và nguồn trả mới; bản Q51 cũ không được dùng để nhận mức mới.

### 7.4. Thay một phương án giao có thể đổi cả hàng và quyền

Nếu khách chuyển từ P1/Z1 sang một phương án khác, phải tính lại khả năng phục vụ, cấu phần phí và quyền hỗ trợ trên đúng tập mua. Không mặc định chỉ thay 20.000đ phí ở cuối. Phương án mới có thể làm một dòng không giao được, khiến ngưỡng mã/quà thay đổi hoặc yêu cầu khách chọn lại phần mua.

Trong một nhánh giả định riêng, nếu chỉ phí khách chịu đổi từ 20.000đ sang 35.000đ và mọi lớp hàng/nguồn còn nguyên, tổng nghĩa vụ thành **958.400đ**, ngân hàng thành **808.400đ**. Cần ghi rõ đây là nhánh chỉ đổi phí; không dùng kết quả ấy khi đồng thời thiếu B hoặc hết quyền hỗ trợ.

### 7.5. Cùng tổng nhưng nội dung khác vẫn có thể cần đồng ý lại

Hai bản cùng tổng 943.400đ không tương đương nếu một bản dùng G khác, đổi cấu hình A, đổi nhà bán, đổi thời điểm giao hoặc chuyển 20.000đ từ phí sang giá hàng có quyền hoàn khác. Yêu cầu xác nhận cần gắn với nội dung có ý nghĩa nghiệp vụ, không chỉ một trường tổng.

Không được dùng tổng bằng nhau để tự thay mã, giảm chất lượng cấu hình hoặc chuyển một khoản bắt buộc thành khoản “tự nguyện” mà khách chưa chọn. Phần giải thích có thể ngắn, nhưng phải chỉ ra đúng điều thay đổi và lựa chọn của khách.

## 8. Gắn sự đồng ý với đúng bản, đúng thời điểm và đúng ý định

### 8.1. Bản tổng kết cần định danh gì?

Q51 phải liên kết được với phiên bản giỏ, tập chọn, cấu hình, phương án giao, chủ thể hưởng quyền, các phiên bản chương trình và cơ cấu nguồn trả. Nếu mỗi dịch vụ gửi về một kết quả từ thời điểm khác nhau, giao diện không được ghép chúng thành một bản có vẻ hoàn chỉnh.

Một hồ sơ bàn giao mẫu có thể được diễn đạt bằng dữ liệu nghiệp vụ sau, không bắt buộc dùng đúng tên kỹ thuật:

```text
Bản xác nhận: Q51/v1; giỏ G-51/v8; ý định đặt I51
Phần mua: A-1, A-2, B-1, C-1; quyền quà G-1
Ngữ cảnh: K-51, Z1, phương án P1; tiền tệ VND
Giá và chương trình: căn cứ giá đã dùng; A10; M114; đổi 10.260 điểm
Tiền: hàng ròng 923.400; phí ròng 20.000; nghĩa vụ 943.400
Nguồn: số dư dự kiến 150.000; ngân hàng 793.400
Hiệu lực dùng Q51: [09:00, 09:10), UTC+7
Tình trạng nguồn: chưa giữ ở mốc phát hành Q51
Sự đồng ý: đúng Q51/v1 và nội dung nguồn trả, không chỉ đúng tổng
```

Không cần lưu dữ liệu nhạy cảm thanh toán không phục vụ việc tính hay giải thích; mã tham chiếu nguồn được phép dùng và kết quả nghiệp vụ thường có ích hơn việc sao chép chi tiết thẻ. Không cho người nhận hàng xem số dư hoặc thông tin thanh toán riêng của người mua chỉ vì hai vai trò cùng liên quan một đơn.

### 8.2. Ba hạn không thay thế nhau

- Hạn Q51 cho biết đến khi nào bản được dùng để đề nghị mua theo điều kiện đã nêu.
- Hạn giữ nguồn cho biết một lượng hàng, điểm hoặc quyền đang bị chiếm đến mốc nào và theo trạng thái nào.
- Hạn chờ thu cho biết cách xử lý đơn chưa đủ tiền theo phương thức đã chọn.

Trong ca chính, I51 được chấp nhận 09:08. Cửa sổ chờ thu 15 phút kết thúc 09:23. Q51 hết hiệu lực dùng mới ở 09:10 không làm O51 mất cam kết lúc 09:10. Nếu thu đủ lúc 09:12 và chuyển sang phục vụ, tác vụ hết chờ thu cũ lúc 09:23 không được tự giải phóng hàng đang có nghĩa vụ giao.

Nếu đúng 09:10 mới có một ý định **mới** dùng Q51, bản nằm ngoài khoảng [09:00, 09:10). Phải xử lý theo kết quả tái đánh giá hoặc chính sách bản hết hạn, không tùy máy khách đọc 09:09:59 mà nhận bản cũ.

Nếu gửi lại **I51 đã được chấp nhận lúc 09:08** vào 09:11, phải truy lại kết quả I51. Không được coi đây là một ý định mới bị tính lại theo giá hiện tại chỉ vì Q51 đã qua hạn.

### 8.3. Đường đi quyết định

```mermaid
flowchart TD
    A["Nhận yêu cầu xác nhận cùng mã ý định"] --> B{"Nội dung khớp ý định đã ghi nhận?"}
    B -- "Đã có và khớp" --> C["Trả kết quả cũ hoặc trạng thái đang đối chiếu"]
    B -- "Cùng mã nhưng khác" --> D["Trả xung đột, không thu hay giữ thêm"]
    B -- "Ý định mới" --> E{"Đúng bản khách đồng ý và còn điều kiện dùng?"}
    E -- "Không" --> F["Tính và giải thích bản mới, chờ lựa chọn"]
    E -- "Có" --> G["Kiểm tra và chiếm đủ hàng, quyền, điểm, nguồn trả"]
    G --> H{"Kết quả nguồn đã rõ?"}
    H -- "Chưa rõ" --> C
    H -- "Thiếu hoặc thất bại" --> I["Không nhận bản cũ, đối chiếu phần giữ và trả lựa chọn"]
    H -- "Đủ" --> J["Chấp nhận một O51 cùng bản tiền và nguồn"]
    J --> K["Theo dõi thực thu theo từng nguồn"]
    K --> L{"Đủ điều kiện chuyển phục vụ?"}
    L -- "Có" --> M["Chuyển nghĩa vụ, bảo toàn bản phân bổ"]
    L -- "Chưa" --> K
```

Nhánh chưa rõ kết quả không phải thất bại chắc chắn. Nhánh thiếu nguồn không mặc định cho phép nhận một phần giỏ: nếu doanh nghiệp hỗ trợ nhận một phần, phải có bản mới và sự đồng ý phù hợp cho phần đó. Sơ đồ này mô tả kết quả nghiệp vụ cần thấy, không xác định cách triển khai giao dịch giữa các dịch vụ.

## 9. Hàng cuối, nguồn cuối và yêu cầu gửi lại phải bảo vệ cùng bản tiền

### 9.1. Hai khách cùng thấy bản tổng kết hợp lệ

B chỉ còn một chiếc, cả K-51 và K-52 đều đã thấy báo giá có B. Vì Q51 không tự giữ, cả hai màn hình cùng hiển thị B chưa chứng minh cửa hàng bán vượt. Điểm quyết định là kết quả chiếm nguồn và chấp nhận giao dịch.

Nếu K-52 đã giữ B trước khi I51 có kết quả chấp nhận, hệ thống không được nhận O51 đủ A/B/C chỉ vì Q51 còn hạn. Theo ca mẫu không nhận thiếu, cần trả rằng B không còn đáp ứng, giải quyết phần giữ tạm còn lại và cho K-51 chọn lại. Không được tự bỏ B rồi tiếp tục thu 793.400đ hoặc giữ nguyên mã/quà theo nền cũ.

Thiếu B cũng có thể làm nền sau giảm trực tiếp còn 740.000đ, không đạt M114 và G. Đây là lý do kết quả lựa chọn lại không thể chỉ lấy tổng cũ trừ 324.000đ. 324.000đ là phần tiền B **của một đơn đã chốt trong ca chính**, không phải chênh lệch báo giá cho một giỏ chưa đủ điều kiện.

### 9.2. Hai tab cùng dùng điểm hoặc số dư

K-51 mở hai tab, mỗi tab muốn đổi 10.260 điểm và dùng 150.000đ số dư. Dù hàng không trùng, quyền điểm và số dư vẫn là nguồn chung. Phân tích cần yêu cầu kiểm tra ở mốc chiếm nguồn, không chỉ lúc nhập số điểm.

Nếu tab thứ nhất đã giữ đủ, tab thứ hai phải nhận kết quả thiếu khả dụng hoặc một bản lựa chọn khác; không được nhận cả hai dựa trên số hiển thị cũ. Giải phóng một giữ sau thất bại không được vô tình giải phóng giữ của giao dịch đã được chấp nhận.

### 9.3. Cùng một ý định phải có một kết quả ổn định

Nếu trình duyệt mất phản hồi sau 09:08, khách gửi lại I51 cùng nội dung. Kết quả cần trả là O51 hoặc trạng thái đối chiếu I51, không thêm O52, không giữ thêm G, không trừ thêm 10.260 điểm hoặc ghi nợ thêm 150.000đ.

Nếu cùng I51 nhưng khách đã bỏ điểm hoặc thay Z1 bằng Z2, đó là xung đột nội dung. Không sửa ngầm O51 theo lần gửi sau. Có thể yêu cầu một ý định mới khi đã xác định rõ trạng thái cũ và các bước thay đổi được phép; không nhân cam kết trong giai đoạn còn chưa rõ.

### 9.4. Tiền đến sau hết giữ không tự phục hồi bản tổng kết

Nhánh độc lập: I51 đã được chấp nhận 09:08 nhưng chưa trừ điểm, chưa ghi nợ số dư và chưa có thu ngân hàng trong cửa sổ chờ. Đến 09:23, việc hết giữ được xác định hợp lệ, mọi nguồn đã giải phóng, B đã được dành cho K-52. Sau đó mới thực nhận 793.400đ ngân hàng.

Theo chính sách nhánh không tiếp tục khi thiếu hàng, phải ghi nhận một khoản thu muộn thực sự và một nghĩa vụ hoàn **793.400đ**, theo dõi đến kết quả. Không hoàn 943.400đ vì 150.000đ số dư chưa từng bị ghi nợ. Không phục hồi 10.260 điểm lần nữa vì chúng mới được giải phóng, chưa bị trừ. Không lấy B của K-52 hoặc thu bổ sung 150.000đ để ép thành đơn cũ.

Nếu thực tế nguồn số dư đã bị ghi nợ trước đó, đó là dữ kiện khác: cần đối chiếu từng nguồn và hoàn đúng khoản thực nhận. Không dùng số “dự kiến dùng” làm bằng chứng thực thu.

## 10. Theo dõi sau xác nhận để chứng minh bản tổng kết dùng được khi trả một phần

### 10.1. Ca chính từ Q51 sang O51

I51 được chấp nhận 09:08 với đủ hàng, điểm, lượt và nguồn số dư. Thu ngân hàng thành công 793.400đ lúc 09:12; cửa hàng ghi nợ số dư 150.000đ và trừ 10.260 điểm một lần, chuyển nguồn giữ sang nghĩa vụ phục vụ theo chính sách mẫu. Sau đó giao đủ A-1/A-2/B-1/C-1/G-1.

Tổng thực thu là 150.000 + 793.400 = **943.400đ**. Điểm đổi đã giảm giá hàng 102.600đ; không cộng giá trị ấy thành thực thu 1.046.000đ. Hàng quà được giao nhưng doanh thu quà vẫn 0đ.

### 10.2. Trả riêng B-1

Khách được chấp nhận trả B-1. Theo ca bảo lưu đã nêu:

- Hạn mức tiền hàng của B-1 là **324.000đ**, không phải 400.000đ giá trước giảm, cũng không phải 360.000đ sau mã nhưng trước điểm.
- Điểm đổi gắn B-1 là **3.600 điểm**, phục hồi một lần theo chính sách hồ sơ trả.
- Nguồn đã trả B-1 là ngân hàng 324.000đ; ca này không hoàn vào số dư.
- Không thu hồi G hoặc hỗ trợ giao trong ca chính, không hoàn phí 20.000đ đã thực hiện.
- Hàng B nhận về vào trạng thái kiểm tra; hoàn tiền thành công không tự làm B trở lại khả dụng bán.

Sau hoàn tiền thành công, giá trị tiền còn giữ là 943.400 − 324.000 = **619.400đ**. Đối chiếu bằng phần còn lại: A-1 218.700 + A-2 218.700 + C-1 162.000 + phí 20.000 = 619.400đ.

Theo từng nguồn, số dư còn dùng ròng 150.000đ, ngân hàng còn thu ròng 793.400 − 324.000 = 469.400đ; tổng 619.400đ. Điểm đổi ròng còn tiêu 10.260 − 3.600 = **6.660 điểm**. Tiền và điểm là hai sổ, không cộng 3.600 điểm vào 324.000đ rồi gọi đó là “tiền đã hoàn”.

### 10.3. Khoản hoàn đang chờ vẫn chiếm quyền

Khi nghĩa vụ hoàn B-1 đã được duyệt nhưng ngân hàng chưa rõ kết quả, 324.000đ ấy đang chiếm quyền hoàn của B-1. Khách gửi lại cùng hồ sơ phải thấy trạng thái hiện tại; một nhân viên khác mở hồ sơ thứ hai nhắm cùng B-1 không được cấp thêm 324.000đ.

Nếu phục hồi điểm đã thành công nhưng tiền còn chờ, giao diện không được gắn nhãn chung “hoàn tất mọi thứ”. Cần phân biệt trạng thái tiền và trạng thái điểm. Khi xác nhận hoàn ngân hàng tới hai lần, tổng hoàn tiền vẫn 324.000đ, điểm phục hồi vẫn 3.600.

### 10.4. Không dùng số giảm của giỏ sửa lại để quyết định hoàn đơn

Sau mua, khách có thể mở một giỏ mới chỉ chứa A và C; mã M114 khi ấy không đạt ngưỡng. Điều đó không viết lại bản O51 hoặc cho phép thu hồi ngầm 114.000đ trong ca bảo lưu. Nếu doanh nghiệp có chính sách xét lại quyền khi trả, cần tính một nghĩa vụ mới theo nguyên nhân và chính sách đã chốt, trình bày khoản điều chỉnh riêng; không gọi hiệu số giỏ hiện tại là “giá B đã trả”.

Đây là phép thử quan trọng của bản tổng kết: nếu không thể dùng nó để giải thích 324.000đ, 3.600 điểm và nguồn ngân hàng, tài liệu mới dừng ở phần nhìn thấy trước nút bấm chứ chưa đủ làm căn cứ giao dịch.

## 11. Dữ liệu bàn giao và ma trận nghiệm thu

### 11.1. Giữ căn cứ, không chỉ giữ tổng cuối

| Nhóm dữ liệu | Nội dung cần đối chiếu được | Hậu quả nếu thiếu |
|---|---|---|
| Phạm vi mua | Dòng/đơn vị được chọn, cấu hình, nhà bán, quà và quan hệ phụ thuộc | Tổng có thể của một tập hàng khác |
| Căn cứ giá | Giá đơn vị, lượng, phiên bản hoặc điều kiện bảo lưu | Không giải thích được giá nào đã được đồng ý |
| Chương trình | Nền xét, tập nhận, tỷ lệ/trần, phiên bản và thứ tự | Áp đúng tổng nhưng sai dòng hoặc sai ngưỡng |
| Phân bổ | Từng lớp giảm, điểm, tiền ròng từng đơn vị, quy tắc phần dư | Trả một phần phải chia lại tùy thời điểm |
| Phí | Phương án/địa chỉ, cấu phần, khoản hỗ trợ và phạm vi | Hỗ trợ bị trừ hai lần hoặc phí bị giấu |
| Nguồn trả | Dự kiến/giữ/ghi nợ/thực thu theo nguồn, gán nguồn và giới hạn | Nhầm số dư với giảm, hoàn vượt thực nhận |
| Hiệu lực | Mốc phát hành/hết hiệu lực, hạn giữ, hạn chờ thu, múi giờ | Hết báo giá làm mất đơn đã nhận hoặc giữ vô hạn |
| Sự đồng ý | Bản khách đã xác nhận và thay đổi phải xin lại | Không chứng minh được khách đồng ý mức nào |
| Tính duy nhất | Ý định, nội dung tương ứng, kết quả và trạng thái chưa rõ | Gửi lại nhân đơn, điểm hoặc nguồn tiền |
| Điều chỉnh | Hồ sơ trả, quyền hoàn, khoản đang chờ/đã hoàn, điểm đã phục hồi | Hai hồ sơ dùng lại cùng quyền B-1 |

Các trường phục vụ giải thích không nhất thiết đều hiện trên bản ngắn. Giao diện khách hàng và đầu ra vận hành có thể khác mức chi tiết nhưng phải đọc cùng một bộ tiền và trạng thái, không tự tính thành hai sự thật.

### 11.2. Hai mươi bốn tiêu chí theo kết quả có thể quan sát

| Mã | Dữ kiện hoặc hành động | Kết quả cần thấy |
|---|---|---|
| TT01 | Q51 với A:2/B:1/C:1/G:1 | Hàng trước giảm 1.200.000đ, không cộng giá tham khảo G |
| TT02 | Áp giảm A10 | A sau giảm trực tiếp 540.000đ, tổng nền 1.140.000đ |
| TT03 | Kiểm tra M114 | Đạt ngưỡng; giảm 114.000đ, phân bổ A/B/C là 54.000/40.000/20.000đ |
| TT04 | Kiểm tra quyền G | Xét nền 1.140.000đ đúng mốc của chính sách, không chuyển sang nền sau điểm |
| TT05 | Khách chọn đổi 10.260 điểm | Giảm 102.600đ trên hàng; A1/A2/B/C nhận 24.300/24.300/36.000/18.000đ |
| TT06 | Đối chiếu hàng ròng | A1/A2/B/C là 218.700/218.700/324.000/162.000đ, tổng 923.400đ |
| TT07 | Tính phí P1/Z1 | 40.000 − 30.000 + 10.000 = 20.000đ, không hỗ trợ vào phụ phí lần nữa |
| TT08 | Hiển thị bản tổng kết | Nghĩa vụ 943.400đ, nguồn số dư dự kiến 150.000đ, ngân hàng 793.400đ |
| TT09 | Chỉ mở Q51 | Không hiện đã thu ngân hàng hoặc tự ghi nợ nguồn chỉ do xem bản |
| TT10 | Bỏ dùng số dư, các điều kiện khác giữ nguyên | Nghĩa vụ vẫn 943.400đ; ngân hàng 943.400đ; xin đồng ý đúng nguồn mới |
| TT11 | Số dư chỉ còn 100.000đ trước chấp nhận | Không thu theo bản cũ; đề nghị bản có ngân hàng 843.400đ nếu khách chọn dùng 100.000đ |
| TT12 | Bỏ đổi điểm, các điều kiện khác giữ nguyên | Hàng 1.026.000đ, nghĩa vụ 1.046.000đ, ngân hàng 896.000đ nếu số dư vẫn 150.000đ |
| TT13 | Mở lại cùng bản rồi đổi thứ tự dòng | Không đổi phân bổ hoặc gán nguồn đã chốt chỉ vì thứ tự hiển thị |
| TT14 | Hai bản cùng tổng nhưng đổi cấu hình/phân bổ/nguồn | Phân biệt nội dung, không tự nhận sự đồng ý cũ chỉ do tổng bằng nhau |
| TT15 | Ý định mới dùng Q51 đúng 09:10 | Q51 ngoài khoảng hiệu lực dùng mới, cần kết quả xử lý bản hết hạn |
| TT16 | I51 đã được nhận 09:08, gửi lại 09:11 cùng nội dung | Trả cùng O51/trạng thái, không tạo nguồn giữ hay trừ điểm thêm |
| TT17 | Cùng I51 nhưng đổi địa chỉ hoặc lượng điểm | Trả xung đột nội dung, không sửa ngầm cam kết đã nhận |
| TT18 | B cuối bị K-52 giữ trước I51 | Không nhận đủ Q51 hoặc tự bỏ B; trả lựa chọn và xử lý nguồn tạm đúng phạm vi |
| TT19 | Hai tab dùng cùng điểm/số dư | Không chiếm vượt khả dụng; kết quả tab sau phản ánh nguồn thực ở mốc chấp nhận |
| TT20 | Thu đủ lúc 09:12, hạn chờ thu cũ tới 09:23 | Không giải phóng hàng hoặc nguồn đã chuyển phục vụ vì tác vụ cũ |
| TT21 | Nhánh hết giữ, chưa ghi nợ số dư/điểm, nhận muộn 793.400đ | Một thực thu và một nghĩa vụ hoàn 793.400đ; không lấy B của người khác |
| TT22 | Sau giao, chấp nhận trả B-1 trong ca chính | Quyền hoàn 324.000đ ngân hàng và phục hồi 3.600 điểm; không hoàn phí/G |
| TT23 | Gửi lại khi tiền B còn chờ, điểm đã phục hồi | Không tạo thêm tiền hoặc điểm; thể hiện hai trạng thái khác nhau |
| TT24 | Hai xác nhận hoàn B thành công cùng khoản | Tổng hoàn 324.000đ một lần; tiền ròng 619.400đ, điểm đổi ròng 6.660, hàng nhận kiểm tra chưa tự bán lại |

Ma trận này là yêu cầu nghiệm thu trên tình huống, không phải lời khẳng định đã chạy một hệ thống thật. Khi chuyển thành ca thực thi, mỗi ca cần bộ dữ liệu ban đầu riêng hoặc đánh dấu chính xác ca nối tiếp, tránh cộng tiền của nhánh thu muộn vào lịch sử trả B sau giao.

## Lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện hoặc hệ quả | Cách sửa yêu cầu |
|---|---|---|
| Chỉ lưu “793.400đ phải trả” | Không biết nghĩa vụ gốc hay nguồn số dư, không giải thích được hoàn | Lưu ba lớp: hàng/quyền, nghĩa vụ, nguồn trả |
| Trừ số dư như một khuyến mãi | Doanh thu và quyền hoàn theo dòng bị thấp giả | Giữ số dư ở sổ nguồn thanh toán, không trừ vào giá hàng |
| Đổi điểm vừa giảm hàng vừa thành nguồn trả | Khách được hưởng cùng giá trị hai lần | Chốt bản chất chính sách và một vị trí tính duy nhất |
| Cộng cả phí tổng lẫn phí chi tiết | Thu 40.000đ thay vì 20.000đ phí khách chịu trong ca chính | Phân biệt quan hệ tổng–chi tiết trên cả dữ liệu và giao diện |
| Lấy tổng toàn giỏ làm nền | Món không chọn giúp đạt ngưỡng mã/quà | Tính trên đúng tập mua đã xác định |
| Cùng tổng thì tự đổi nội dung | Đổi nguồn, cấu hình hoặc quyền hoàn mà khách không biết | So sánh nội dung có ý nghĩa, không chỉ so sánh một số |
| Dùng nhãn “đã trả” cho nguồn dự kiến | Khách tưởng tiền đã được giữ/thu | Thể hiện rõ dự kiến, giữ, ghi nợ và kết quả thực thu |
| Làm tròn từng dòng nhưng không đối chiếu | Tổng con lệch hoặc quyền hoàn đổi khi sắp xếp | Có quy tắc phần dư ổn định và kiểm tra tổng mỗi lớp |
| Q còn hạn nên coi hàng đã giữ | Hai khách cùng được hứa chiếc B cuối | Tách hiệu lực giá khỏi kết quả chiếm nguồn và nhận đơn |
| Gửi lại là tính một bản mới | Nhân đơn/điểm/số dư hoặc trả mức giá khác cho cùng ý định | Nhận diện cùng nội dung trước khi tái đánh giá ý định mới |
| Hết Q thì tự hủy O51 | Đơn nhận 09:08 bị giải phóng 09:10 dù chờ thu tới 09:23 | Tách hạn báo giá, nguồn giữ và trạng thái chờ thu |
| Bỏ điểm nhưng chỉ sửa ô “cần trả thêm” | Phân bổ hoàn B vẫn 324.000đ dù B mới là 360.000đ | Phát hành đầy đủ bản hàng, nguồn và đồng ý mới |
| Hoàn B theo giá niêm yết hoặc hiệu số giỏ hiện tại | Hoàn quá thực trả hoặc thu hồi ưu đãi ngầm | Dùng bản phân bổ O51 và đúng chính sách trả, không dùng giỏ mới |
| Khoản hoàn chưa rõ coi như chưa tồn tại | Hai hồ sơ đồng thời gửi hai lần 324.000đ | Khoản chờ chiếm quyền và được đối chiếu tới kết quả cuối |

Các sai lầm có thể không lộ khi kiểm tra một lần mua thành công. Những phép thử quan trọng là đổi nguồn ngay trước xác nhận, cùng tổng nhưng đổi phân bổ, tranh món cuối, gửi lại sau mất phản hồi và chỉ trả một đơn vị.

## Bài thực hành

### Bài 1. Tự lập bản tổng kết và giải thích ba loại số

Một giỏ độc lập có X × 2, mỗi X giá 250.000đ; Y × 1 giá 300.000đ. X giảm trực tiếp 10%. Mã M75 giảm 10% trên toàn bộ hàng sau giảm trực tiếp, tối đa 75.000đ, nếu nền đạt 700.000đ. Khách đổi 6.750 điểm, mỗi điểm giảm 10đ tiền hàng sau mã; lớp này được phép cộng hưởng và phân bổ tỷ lệ. Phí tiêu chuẩn 35.000đ, hỗ trợ 20.000đ chỉ trên phí tiêu chuẩn, phụ phí 5.000đ. Khách chọn số dư 100.000đ, ngân hàng trả phần còn lại. Mọi giá/phí đã là số dùng cho tình huống, không có lớp thuế tính thêm.

1. Tính hàng trước giảm, sau giảm trực tiếp, mã, điểm, hàng ròng và phí khách chịu.
2. Lập tổng nghĩa vụ, phần số dư dự kiến và phần ngân hàng; nêu con số nào không được gọi là “đã thu” ở mốc chỉ xem bản.
3. Phân bổ đến từng X và Y. Trong nhánh trả Y sau giao với giá các món giữ được bảo lưu và phí không hoàn, tính tiền hàng được hoàn và điểm đổi cần phục hồi.
4. Khách bỏ số dư nhưng giữ điểm: những con số nào thay đổi, những con số nào không thay đổi?

<details>
<summary>Phần tự đối chiếu bài 1</summary>

1. Hàng trước giảm 800.000đ. X giảm trực tiếp tổng 50.000đ còn 450.000đ, cộng Y 300.000đ được nền 750.000đ. M75 đạt ngưỡng, giảm 75.000đ, sau mã 675.000đ. 6.750 điểm giảm 67.500đ; hàng ròng 607.500đ. Phí 35.000 − 20.000 + 5.000 = 20.000đ.
2. Nghĩa vụ 627.500đ. Dự kiến số dư 100.000đ và ngân hàng 527.500đ. Chỉ xem bản không chứng minh đã giữ hoặc đã ghi nợ số dư; 527.500đ là cần trả thêm, chưa phải thực thu.
3. Mã phân bổ X tổng 45.000đ, mỗi X 22.500đ; Y 30.000đ. Sau mã mỗi X 202.500đ, Y 270.000đ. Điểm giảm mỗi X 20.250đ, tương ứng 2.025 điểm; Y giảm 27.000đ, tương ứng 2.700 điểm. Mỗi X ròng 182.250đ, Y ròng 243.000đ. Trả Y theo giả định cho quyền tiền hàng 243.000đ và phục hồi 2.700 điểm, không hoàn thêm 27.000đ tiền mặt do điểm. Nguồn tiền hoàn cần theo phân bổ nguồn đã chốt; đề chưa chọn quy tắc gán nguồn nên không được tự khẳng định 243.000đ đều về ngân hàng.
4. Nghĩa vụ vẫn 627.500đ, phân bổ hàng/điểm và phí không đổi. Số dư dự kiến về 0đ, ngân hàng tăng thành 627.500đ. Cần đồng ý đúng bản nguồn mới; không ghi nghĩa vụ 727.500đ.

</details>

### Bài 2. Một đồng phần dư và hai nguồn trả

Ba đơn vị P1/P2/P3, mỗi đơn vị 100.000đ, cùng nhận mã giảm tổng 10.000đ. Quy tắc phần dư giống mục 6.3: hòa thì P1 trước P2 trước P3. Không có điểm hoặc quà. Phí khách chịu 15.000đ, không hoàn trong tình huống trả một phần. Khách trả bằng số dư 120.000đ và ngân hàng phần còn lại. Gán số dư theo thứ tự ổn định P1/P2/P3/phí, không gán theo thứ tự hiển thị. Đơn đã được thu và giao đủ. Khách được duyệt trả P2, chính sách bảo lưu các món giữ.

1. Tính tiền ròng mỗi đơn vị, nghĩa vụ và ngân hàng.
2. Gán nguồn cho từng đơn vị và phí. Khi đảo thứ tự trình bày P3/P2/P1, các giá trị ấy có đổi không?
3. Tính quyền hoàn P2 theo từng nguồn và tiền ròng sau khi cả hai nguồn hoàn thành.
4. Nếu hoàn nguồn số dư của P2 đã thành công nhưng ngân hàng còn chờ, một hồ sơ khác xin hoàn cùng P2 cần được xử lý thế nào?

<details>
<summary>Phần tự đối chiếu bài 2</summary>

1. P1 giảm 3.334đ còn 96.666đ. P2 và P3 giảm 3.333đ, mỗi đơn vị còn 96.667đ. Hàng 290.000đ, nghĩa vụ 305.000đ; ngân hàng 185.000đ sau số dư 120.000đ.
2. P1 gán số dư 96.666đ. P2 gán số dư còn 23.334đ và ngân hàng 73.333đ. P3 gán ngân hàng 96.667đ; phí gán ngân hàng 15.000đ. Tổng ngân hàng 73.333 + 96.667 + 15.000 = 185.000đ. Đổi thứ tự màn hình không đổi định danh, phần dư hoặc nguồn đã gán.
3. P2 có quyền hoàn tổng 96.667đ, gồm 23.334đ số dư và 73.333đ ngân hàng. Sau thành công cả hai, tiền ròng 305.000 − 96.667 = 208.333đ, khớp P1 96.666 + P3 96.667 + phí 15.000. Theo nguồn còn ròng số dư 96.666đ và ngân hàng 111.667đ.
4. Toàn bộ quyền P2 đã được chiếm bởi hồ sơ được duyệt, dù hai nguồn khác trạng thái. Không hoàn số dư lần hai hoặc phát lệnh ngân hàng đầy đủ mới. Trả trạng thái hiện tại, đối chiếu khoản ngân hàng cũ tới kết quả cuối. Không gọi toàn bộ hồ sơ “hoàn tất” khi ngân hàng chưa rõ.

</details>

### Bài 3. Bản còn hạn, nguồn cuối và tiền đến muộn

Ca này độc lập với hai bài trước. Bản Q90 phát hành 14:00, dùng được đến trước 14:10 UTC+7; không tự giữ nguồn. Giỏ M × 2 giá 300.000đ mỗi chiếc và N × 1 giá 400.000đ; mã giảm tổng 100.000đ phân bổ tỷ lệ trên hàng, không có điểm. Phí khách chịu 20.000đ. Khách chọn số dư 200.000đ và ngân hàng phần còn lại. Số dư gán theo thứ tự M1/M2/N/phí. N chỉ còn một chiếc. I90 được chấp nhận 14:08 với đủ nguồn, cửa sổ chờ thu 12 phút. Trong ca trả sau giao, các món giữ được bảo lưu và phí không hoàn.

1. Tính phân bổ mã, tiền mỗi đơn vị, nghĩa vụ và ngân hàng. Nêu hồ sơ tối thiểu phải liên kết với sự đồng ý Q90.
2. Khách gửi lại I90 cùng nội dung lúc 14:11. Cần trả kết quả gì? Một ý định mới dùng Q90 đúng 14:10 có được xử lý giống vậy không?
3. Nhánh A: thu ngân hàng thành công lúc 14:15, số dư ghi nợ và chuyển phục vụ đúng chính sách; sau giao khách trả N. Tính tiền hoàn và tiền ròng, nêu tác động của tác vụ hạn chờ thu cũ lúc 14:20.
4. Nhánh B thay cho nhánh A: tới 14:20 chưa có thu, số dư mới giữ chưa ghi nợ; đã xác định hợp lệ việc giải phóng và N thuộc khách khác. Ngân hàng sau đó thực nhận đúng phần chuyển thêm. Cần ghi nhận, hoàn và giải thích thế nào? Có cộng thêm khoản hoàn N của nhánh A không?
5. Đề xuất ba tiêu chí nghiệm thu cho cùng mã ý định khác nội dung, giữ món cuối và khoản hoàn chưa rõ kết quả.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

1. Hàng trước giảm 1.000.000đ; hai M nhận 60.000đ giảm, còn 540.000đ, mỗi M 270.000đ. N nhận 40.000đ giảm, còn 360.000đ. Nghĩa vụ 920.000đ, số dư 200.000đ, ngân hàng 720.000đ. Hồ sơ cần đúng tập M1/M2/N, cấu hình/nguồn giao, giá và mã, phí, cơ cấu và quy tắc gán nguồn, bản/phiên bản/thời hạn Q90, ý định I90 và bằng chứng đồng ý đúng nội dung. Chỉ lưu 720.000đ không đủ.
2. I90 đã chấp nhận 14:08 nên gửi lại 14:11 dẫn về cùng kết quả O90, không giữ hay thu thêm. Ý định mới dùng Q90 đúng 14:10 nằm ngoài khoảng hiệu lực; cần xử lý bản hết hạn hoặc xin đồng ý bản mới, không được nhận dựa vào lần xem cũ.
3. Số dư gán M1 200.000đ, ngân hàng gán M1 70.000đ, M2 270.000đ, N 360.000đ, phí 20.000đ. Trả N hoàn ngân hàng 360.000đ một lần; ròng 560.000đ, khớp hai M 540.000đ và phí 20.000đ. Thu đủ lúc 14:15 đã chuyển trạng thái phục vụ; tác vụ chờ thu cũ lúc 14:20 không giải phóng hàng đang phải giao.
4. Nhánh B ghi một khoản ngân hàng thực nhận 720.000đ và một nghĩa vụ hoàn 720.000đ theo chính sách không tiếp tục khi thiếu N. Không hoàn 920.000đ vì số dư chưa từng ghi nợ; giải phóng số dư không phải một khoản tiền đã hoàn. Không lấy N của người khác, không tự chốt mức giá mới. Không cộng thêm 360.000đ nhánh A vì B không có giao hàng và trả N.
5. Có thể yêu cầu: cùng I90 nhưng thay cấu hình/nguồn trả phải trả xung đột, không sửa O90; N cuối chỉ thuộc một kết quả giữ hợp lệ, bên thua không được nhận thiếu theo bản cũ; khi khoản hoàn đã gửi chưa rõ, hồ sơ lặp không tạo lệnh đầy đủ mới và xác nhận thành công lặp chỉ làm hoàn một lần. Mỗi tiêu chí cần dữ kiện khởi đầu và số tiền/trạng thái quan sát được.

</details>

### Bài 4. Thiết kế bản tổng kết có điểm, hai nguồn và hai hồ sơ trả

Ca Z61 độc lập với các bài trước. U-1/U-2 mỗi chiếc 200.000đ, V-1 giá 100.000đ, tất cả được chọn. U giảm trực tiếp 10%; mã M46 giảm 10% hàng sau giảm trực tiếp, tối đa 46.000đ, nếu nền ít nhất 450.000đ. Khách đổi 4.140 điểm, mỗi điểm giảm 10đ trên hàng sau mã, được cộng hưởng và phân bổ tỷ lệ. Không có quà hay chương trình tích điểm. Phí tiêu chuẩn 25.000đ được hỗ trợ 15.000đ, phụ phí 5.000đ không nhận hỗ trợ; không tính thêm thuế trong bộ số này.

Q61/v1 dự kiến dùng số dư 100.000đ, ngân hàng phần còn lại. Gán nguồn theo U-1/U-2/V-1/phí. Q61 dùng mới [12:00,12:10), UTC+7, không tự giữ nguồn. Tất cả nguồn được giữ đủ khi I61 chấp nhận 12:08; thu đủ và chuyển phục vụ lúc 12:12, rồi giao đủ. Cửa sổ chờ thu kết thúc 12:20. Trả sau giao bảo lưu các món giữ, không hoàn phí; phục hồi điểm đổi theo đơn vị một lần khi được duyệt trả.

1. Lập bản tổng kết từ hàng trước giảm đến nghĩa vụ và cơ cấu nguồn; chỉ ra nhãn ở mốc xem khác nhãn sau thu đủ.
2. Phân bổ giảm mã, điểm và nguồn đến U-1/U-2/V-1 cùng phí; kiểm tổng tiền và điểm.
3. Nhánh độc lập trước chấp nhận: số dư chỉ còn 60.000đ. Lập cơ cấu mới; nêu điều phải xin đồng ý dù tổng nghĩa vụ không đổi. Không cộng nhánh này vào ca đã thu theo Q61/v1.
4. Ca chính: R-U1 được duyệt và phục hồi điểm; hoàn số dư của U-1 đã thành công nhưng phần ngân hàng còn chờ. R-V1 khác được duyệt, phục hồi điểm và hoàn ngân hàng thành công. Tính quyền/nguồn của từng hồ sơ, số tiền đã hoàn, đang chờ, tiền thực giữ và tiền ròng cuối nếu mọi khoản xong.
5. Nhân viên thứ hai xin hoàn lại U-1 vì thấy ngân hàng chưa xong; sau đó cùng xác nhận thành công tới hai lần. Đặc tả kết quả tiền, điểm và số dư; giải thích tác vụ 12:20 có được giải phóng hàng hay không.
6. Viết bốn GWT phủ bản nguồn thay đổi, gửi lại sau hạn Q61, khoản chờ chiếm quyền và hai hồ sơ nhắm hai đơn vị khác nhau. Nêu dữ liệu tối thiểu cần lưu để không coi 4.140 điểm là tiền thực thu.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

1. Hàng trước giảm 500.000đ; U giảm trực tiếp tổng 40.000đ, nền 460.000đ đạt ngưỡng. M46 giảm 46.000đ còn 414.000đ; đổi 4.140 điểm giảm 41.400đ còn hàng ròng 372.600đ. Phí khách chịu 25.000 − 15.000 + 5.000 = 15.000đ; nghĩa vụ **387.600đ**, dự kiến số dư 100.000đ, cần ngân hàng **287.600đ**. Lúc xem chỉ là dự kiến/cần trả thêm; sau xác nhận nguồn thành công mới báo số dư đã ghi nợ và ngân hàng đã thu, không gọi lớp điểm là nguồn tiền đã thu.
2. Mỗi U sau giảm trực tiếp 180.000đ, nhận mã 18.000đ còn 162.000đ, đổi 1.620 điểm giảm 16.200đ, ròng **145.800đ**. V nhận mã 10.000đ còn 90.000đ, đổi 900 điểm giảm 9.000đ, ròng **81.000đ**. Điểm 1.620 + 1.620 + 900 = 4.140. U-1 gán số dư 100.000đ/ngân hàng 45.800đ; U-2 ngân hàng 145.800đ; V-1 ngân hàng 81.000đ; phí ngân hàng 15.000đ. Tổng ngân hàng 45.800 + 145.800 + 81.000 + 15.000 = 287.600đ; cộng số dư thành 387.600đ.
3. Nghĩa vụ vẫn 387.600đ, hàng/điểm/phí không đổi. Số dư 60.000đ, ngân hàng **327.600đ**, tăng 40.000đ so với Q61/v1. Bản nguồn mới phải được khách đồng ý và kiểm lại khả dụng; không tự nhận mức ngân hàng mới dưới sự đồng ý 287.600đ.
4. R-U1 có quyền tiền 145.800đ: 100.000đ số dư và 45.800đ ngân hàng, kèm 1.620 điểm. R-V1 có quyền 81.000đ ngân hàng và 900 điểm. Khi số dư U-1 cùng ngân hàng V-1 đã xong, **đã hoàn tiền 181.000đ**, **đang chờ 45.800đ**, thực giữ tiền 387.600 − 181.000 = **206.600đ**. Toàn bộ quyền 226.800đ đã được hai hồ sơ chiếm; không lấy thực giữ 206.600đ làm quyền cấp lại. Sau xong phần còn chờ, tổng hoàn 226.800đ, ròng **160.800đ** = U-2 145.800đ + phí 15.000đ. Số dư ròng 0đ; ngân hàng ròng 160.800đ; điểm phục hồi 2.520, đổi ròng 1.620.
5. U-1 đã có hồ sơ chiếm toàn bộ quyền; trả trạng thái R-U1, đối chiếu khoản ngân hàng 45.800đ cũ, không hoàn lại số dư 100.000đ hoặc phục hồi thêm 1.620 điểm. Hai xác nhận chỉ ghi thành công 45.800đ một lần; cuối như câu 4. Thu đủ và chuyển phục vụ 12:12 đã thay trạng thái chờ thu; tác vụ 12:20 không được dùng hạn cũ để giải phóng nghĩa vụ giao của đơn.
6. GWT có thể là: (a) còn 60.000đ số dư trước chấp nhận, khi đề nghị Q61/v1, thì không tự thu 327.600đ mà chờ đồng ý bản nguồn mới; (b) I61 đã nhận 12:08, khi gửi lại cùng nội dung 12:11, thì trả cùng O61 và không giữ/thu thêm; (c) R-U1 còn 45.800đ ngân hàng chờ, khi hồ sơ khác nhắm U-1, thì không cấp thêm tiền hoặc điểm; (d) R-U1 và R-V1 nhắm hai đơn vị khác, khi duyệt hợp lệ, thì tổng quyền 226.800đ chia đúng nguồn/đơn vị và hoàn không trùng. Lưu phiên bản phần mua/giá/chương trình, từng phân bổ tiền–điểm, gán nguồn, sự đồng ý, I61/O61, kết quả giữ/thu từng nguồn, hồ sơ trả và kết quả điều chỉnh. Điểm là lớp giảm có sổ phục hồi riêng, nên thực thu chỉ gồm số dư và ngân hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số cần chuyển thêm không đủ chứng minh giá trị giao dịch hoặc số tiền đã được thu?
2. Điều gì khác nhau khi cùng 50.000đ là giảm do điểm hoặc một phần trả bằng số dư?
3. Vì sao đổi thứ tự hiển thị không được đổi đồng dư và nguồn đã gán của đơn đã chấp nhận?
4. Khi báo giá hết hạn nhưng ý định đã được nhận trước đó, yêu cầu gửi lại phải dựa trên hồ sơ nào?
5. Vì sao thấy điểm đã phục hồi chưa đủ để nói hồ sơ trả đã hoàn tất?
6. Trong nhánh chỉ thực nhận ngân hàng sau hết giữ, vì sao không được hoàn cả tổng nghĩa vụ dự kiến?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Nó chỉ là phần còn thiếu sau cơ cấu nguồn dự kiến. Q51 cần chuyển 793.400đ nhưng nghĩa vụ là 943.400đ; chỉ mốc xác nhận thu từng nguồn mới chứng minh thực thu, không phải con số trên bản.
2. Theo bản chất mẫu, điểm giảm tiền hàng nên làm đổi phần tiền ròng và có thể phải phục hồi điểm khi trả. Số dư đáp ứng nghĩa vụ mà không giảm giá hàng; hoàn phải kiểm nguồn thực đã dùng. Không xử lý cùng 50.000đ ở cả hai vị trí.
3. Đồng dư và nguồn thuộc bản phân bổ theo định danh ổn định, phục vụ quyền hoàn. Đổi giao diện không phải sự kiện thương mại cho phép đổi nghĩa vụ hoặc quyền của một đơn vị.
4. Tra I51 và nội dung tương ứng để trả O51 hoặc trạng thái đang đối chiếu; nếu cùng khóa nhưng khác nội dung thì trả xung đột. Hạn báo giá chỉ xét cho ý định mới dùng bản đó, không viết lại kết quả đã nhận.
5. Tiền và điểm là hai kết quả khác nhau: RP-B51 có thể xong còn RF-B51 chờ. Phải thể hiện riêng trạng thái và giữ toàn bộ quyền B đã chiếm, không cấp khoản đầy đủ lần hai.
6. Dự kiến nguồn không phải thực thu. Mục 9.4 chỉ thực nhận ngân hàng 793.400đ, số dư chưa ghi nợ và điểm chưa trừ; chỉ phát nghĩa vụ hoàn khoản thực nhận, còn giải phóng nguồn không được ghi thành tiền đã hoàn.

</details>

## Checklist nghiệm thu

- [ ] Bản tóm tắt và phần chi tiết dùng cùng tập dòng, lượng chọn, cấu hình, phương án giao và tiền tệ.
- [ ] Phân biệt hàng trước giảm, từng nền xét/nhận, lớp điểm đổi, tổng nghĩa vụ và nguồn trả; không trừ cùng giá trị hai lần.
- [ ] Ca Q51 khớp hàng 923.400đ, phí 20.000đ, nghĩa vụ 943.400đ và nguồn 150.000/793.400đ.
- [ ] Kiểm từng lớp phân bổ đến đơn vị và phần dư nguyên đồng; đổi thứ tự hiển thị không đổi bản đã chốt.
- [ ] Nêu đủ phí bắt buộc, phạm vi hỗ trợ, nguồn dự kiến và phần trả thêm trước nút xác nhận; không gọi dự kiến là đã thu.
- [ ] Đổi số dư/điểm/phương án giao hoặc cùng tổng khác nội dung tạo bản giải thích và sự đồng ý đúng phạm vi.
- [ ] Tách hạn Q51, hạn giữ và chờ thu; kiểm ý định mới đúng 09:10 cùng gửi lại I51 đã nhận 09:08.
- [ ] Tranh B cuối hoặc điểm/số dư dùng chung chỉ chấp nhận khi đủ nguồn; không tự nhận thiếu dưới bản cũ.
- [ ] Yêu cầu lặp/xung đột nội dung/kết quả chưa rõ không sinh thêm đơn, giữ, trừ điểm hoặc khoản thu.
- [ ] Nhánh thu muộn chỉ hoàn 793.400đ thực nhận khi số dư chưa ghi nợ; không cộng với ca trả B sau giao.
- [ ] R-B51 khớp 324.000đ ngân hàng/3.600 điểm; đang chờ chiếm quyền, sau xong ròng 619.400đ/6.660 điểm đổi ròng.
- [ ] Hai nguồn hoàn có trạng thái riêng; nhận hàng vào kiểm tra không tự tăng khả dụng, và chỉ người được phép mới xem chi tiết nguồn trả.

## Ghi nhớ

Bản tổng kết tốt giúp khách biết mình sắp đồng ý điều gì và giúp cửa hàng giữ nguyên căn cứ ấy khi giao dịch đi tiếp. Kết quả cần bảo toàn không chỉ là số cuối, mà còn là phần mua, từng lớp giảm, phí, nguồn thực trả, hiệu lực, tính duy nhất của ý định và quyền hoàn của từng đơn vị.

## Tài liệu tham khảo

1. [Shopify Storefront API — CartCost](https://shopify.dev/docs/api/storefront/latest/objects/CartCost). Tra cứu sự phân biệt chi phí giỏ ước tính, tổng và số dự kiến cần trả tại checkout; không suy ra kết quả thực thu từ một bản tính giỏ.
2. [Shopify Admin GraphQL — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation). Tra cứu khoản giảm thực được phân bổ trên dòng hàng hoặc dòng giao và liên kết tới chương trình, làm căn cứ tách quy tắc khỏi kết quả tiền.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn từng phần, giới hạn theo phương thức, phí giao và quyết định nhập lại hàng; quy tắc gán nguồn và phục hồi điểm trong bài vẫn là chính sách mẫu đã nêu.

