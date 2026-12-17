# Phân biệt điểm thưởng, số dư mua hàng và mã giảm giá

> **Trọng tâm bài học:** Phân biệt khoản giảm giá, quyền điểm đã tiêu dùng và nguồn thanh toán để tính đúng số phải trả và cách đảo từng phần khi khách trả hàng. **Nguyên tắc cốt lõi:** Một giá trị chỉ được ghi nhận một lần trong đúng sổ; hoàn tiền, hoàn điểm đổi, thu hồi điểm tích và khôi phục mã phải có căn cứ cùng trạng thái riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại điểm thưởng, số dư mua hàng và mã theo tác động lên giá, quyền dùng và nguồn trả, thay vì dựa vào tên ô nhập trên giỏ.
2. Lập bảng phân bổ mã và số điểm nguyên đến từng đơn vị hàng, rồi kiểm chứng nghĩa vụ thanh toán không bị trừ số dư hai lần.
3. Mô tả mốc giữ, dùng, giải phóng và đảo quyền khi nhiều checkout tranh cùng quyền lợi hoặc sản phẩm cuối.
4. Tính tiền hoàn từng nguồn, điểm đổi được trả và điểm tích phải thu hồi cho một hoặc nhiều lần trả một phần.
5. Viết tiêu chí nghiệm thu có kết quả số và trạng thái rõ ràng cho yêu cầu gửi lại, hoàn còn chờ và khoản thu thực nhận đến muộn.

## 1. Vì sao ba quyền lợi này không phải một loại “tiền giảm”?

Giỏ hàng có tổng hàng 500.000đ, phí giao 30.000đ. Khách có thể dùng mã giảm 50.000đ, đổi 5.000 điểm để được giảm 50.000đ hoặc trả bằng số dư mua hàng 50.000đ. Trong ba phương án độc lập, số tiền khách cần chuyển thêm đều có thể là 480.000đ. Tuy nhiên, số tiền của dòng hàng, quyền lợi đã tiêu dùng và cách xử lý trả hàng không giống nhau.

Giả sử chương trình quy định đổi điểm là một khoản giảm trên hàng, còn số dư mua hàng là phương thức trả cho nghĩa vụ đã xác định:

| Phương án độc lập | Tiền hàng sau quyền lợi giảm giá | Phí giao | Nghĩa vụ phải thanh toán | Dùng số dư để trả | Cần trả bằng kênh khác |
|---|---:|---:|---:|---:|---:|
| Mã giảm 50.000đ | 450.000đ | 30.000đ | 480.000đ | 0đ | 480.000đ |
| Đổi 5.000 điểm, giá trị đổi 50.000đ | 450.000đ | 30.000đ | 480.000đ | 0đ | 480.000đ |
| Số dư mua hàng 50.000đ | 500.000đ | 30.000đ | 530.000đ | 50.000đ | 480.000đ |

Không cộng cả ba hàng của bảng vào một đơn. Đây là ba cách giải khác nhau cho cùng một giỏ ban đầu. Chỉ nhìn “khách chuyển thêm 480.000đ” sẽ không đủ để xác định số tiền được hoàn cho một sản phẩm.

Với hai phương án đầu, cần biết 50.000đ giảm đã được phân bổ vào dòng nào. Với phương án số dư, cần biết 50.000đ đã thanh toán cho đơn, nguồn nào cấp số dư và hoàn về đâu khi giao dịch bị đảo. Một chuỗi ký tự nhập ở ô “mã” cũng chưa chứng minh đó là mã giảm giá: mã của thẻ quà tặng đã mua có thể chỉ là cách truy cập một nguồn giá trị dùng để thanh toán.

Trong bài này:

- **Điểm thưởng** là đơn vị quyền lợi của chương trình, có thể đang chờ, đã khả dụng, được giữ cho một lần đổi hoặc đã dùng. Điểm không tự mang một tỷ giá cố định nếu chương trình chưa định nghĩa.
- **Số dư mua hàng** là giá trị trong một tài khoản phục vụ mua sắm của khách ở phạm vi được chỉ rõ. Bài tập coi số dư là nguồn thanh toán, không phải một khoản giảm trên giá hàng.
- **Mã giảm giá** là cách nhận diện hoặc yêu cầu áp dụng một quy tắc ưu đãi. Mã có thể còn hạn, nhưng chưa chắc giỏ hiện tại có quyền dùng.
- **Quyền lợi** không đồng nghĩa với tiền có thể rút, chuyển nhượng hay đổi ra tiền mặt. Những quyền đó phải được xác định riêng, không suy ra từ nhãn “ví”, “credit” hoặc “điểm”.

Mọi tỷ lệ đổi, điều kiện hoàn, thời hạn và cách phân bổ trong các ví dụ dưới đây đều là **giả định của chương trình học tập**, không phải mặc định áp dụng cho mọi cửa hàng. Bài tập tập trung vào tính đúng của giá, quyền dùng, nguồn trả và hoàn từng phần, không bàn cách hạch toán hoặc kết luận pháp lý cho các loại số dư.

## 2. Nhận diện bằng tác động nghiệp vụ, không bằng tên gọi

### 2.1. Điểm thưởng: có đơn vị và nguồn phát sinh riêng

Một khách nhìn thấy “15.000 điểm” cần được giải thích ít nhất bốn điều:

1. Bao nhiêu điểm đang thực sự khả dụng?
2. Khi đổi ở giỏ hiện tại, bao nhiêu điểm bị dùng và đổi được quyền lợi gì?
3. Quyền lợi đổi được là giảm giá, trả bằng giá trị đã chuyển đổi, nhận hàng hay quyền phục vụ khác?
4. Nếu đơn không thành công hoặc khách trả một phần, phần điểm nào được trả lại và phần điểm nào bị thu hồi?

“Có điểm” và “đủ điều kiện đổi điểm” là hai kết quả khác nhau. Điểm đang chờ đơn được giao không nhất thiết được dùng ngay; điểm của chương trình khác không nhất thiết dùng được ở cửa hàng này. Điểm có thể tồn tại theo từng lô có nguồn và ngày hết hạn khác nhau.

Không đồng nhất **điểm tích từ đơn** với **điểm dùng để đổi trên đơn**. Một đơn vừa dùng 12.000 điểm cũ, vừa dự kiến tạo 880 điểm mới, chứa hai quan hệ độc lập. Khi trả một món, hoàn điểm đã đổi và thu hồi điểm đã tích là hai phép điều chỉnh cần căn cứ riêng.

### 2.2. Số dư mua hàng: một nguồn trả, không nhất thiết một loại nguồn gốc

Hai khoản cùng được hiển thị là 100.000đ số dư có thể đến từ:

- Giá trị khách đã mua hoặc nạp trong phạm vi cửa hàng cho phép.
- Khoản hoàn của một đơn trước mà khách đã chọn nhận về tài khoản mua hàng.
- Khoản hỗ trợ hoặc quyền lợi khuyến mại do cửa hàng cấp.
- Giá trị được chuyển từ một chương trình điểm theo một giao dịch chuyển đổi cụ thể.

Không được tự suy rằng các nguồn có cùng quyền sử dụng, hết hạn hay cùng cách trả lại. Khi nguồn gốc dẫn đến quy tắc khác nhau, mô hình cần quản lý **từng ngăn hoặc từng lô nguồn**, kể cả màn hình đang trình bày một tổng số.

Ví dụ số dư hiển thị 180.000đ, gồm 100.000đ nguồn khách trả và 80.000đ quà cấp chỉ dùng mua hàng nhóm chăm sóc cá nhân. Giỏ chỉ có sách có thể chỉ dùng được 100.000đ. “Số dư tổng” không phải cam kết toàn bộ số đó đều trả được cho mọi giỏ.

Việc có cho rút, chuyển sang khách khác, dùng trả phí giao hay mua thêm thẻ giá trị phải là quyết định chính sách được xác nhận. Không tự thiết kế vòng “dùng số dư tặng để mua thẻ rồi hoàn thành số dư không hạn”.

### 2.3. Mã giảm giá: một quy tắc cần được xét trong ngữ cảnh

Một mã thường cần được xét cùng:

- Khách hoặc nhóm khách được dùng.
- Sản phẩm, biến thể, người bán, kênh và địa điểm phục vụ.
- Giá trị hoặc số lượng dùng xét ngưỡng.
- Thời hạn theo múi giờ của chương trình.
- Số lần được dùng theo khách, chương trình hoặc toàn chiến dịch.
- Quan hệ với điểm, giá thành viên và các ưu đãi khác.
- Mốc giữ lượt, sử dụng lượt và khôi phục lượt.

Một mã “NEW100” có thể giảm 100.000đ khi đơn đạt ngưỡng; nó không có nghĩa khách sở hữu một khoản số dư 100.000đ. Nếu giỏ không đủ điều kiện, không được dùng phần mã còn lại như tiền trả thêm.

Mã dùng một lần cũng không nhất thiết được coi đã dùng ngay khi người mua nhập vào ô mã. Cần phân biệt kiểm tra, giữ một lượt cho checkout và xác nhận sử dụng theo mốc đã chọn.

### 2.4. Bảng phân biệt phục vụ đặc tả

| Câu hỏi phân tích | Điểm thưởng | Số dư mua hàng theo mô hình bài | Mã giảm giá |
|---|---|---|---|
| Đơn vị gốc | Điểm của một chương trình | Giá trị theo đơn vị tiền và nguồn được theo dõi | Mã và quy tắc áp dụng |
| Tác động chính trong ví dụ | Đổi điểm thành giảm trên hàng | Trả cho nghĩa vụ sau giảm | Giảm trên tập hàng đủ điều kiện |
| Chỉ nhìn số tổng có đủ không? | Không; cần trạng thái, lô, tỷ lệ và giới hạn | Không; cần nguồn, phạm vi, phần giữ | Không; cần giỏ, khách và hạn mức |
| Có làm giảm tiền của dòng hàng không? | Có nếu cơ chế đổi là giảm giá | Không theo giả định bài | Có nếu quy tắc là giảm hàng |
| Có phải khách đã thanh toán cho đơn không? | Không chỉ vì đã hiển thị điểm dự kiến | Có khi phần sử dụng đã được xác nhận trả | Không chỉ vì mã đã hợp lệ |
| Cần giữ trước khi chốt không? | Có nếu cùng điểm có thể được đổi ở nhiều checkout | Có để tránh trả vượt phần khả dụng | Có nếu lượt dùng hữu hạn phải được bảo đảm |
| Đơn thất bại trước mốc sử dụng | Giải phóng phần điểm đang giữ | Giải phóng số dư đang giữ | Giải phóng lượt đang giữ |
| Trả một phần sau hoàn tất | Xét trả lại điểm đã đổi và thu hồi điểm đã tích | Hoàn theo nguồn và giới hạn đã trả | Xét lại theo chính sách; không tự biến tiền giảm thành tiền hoàn |
| Hết hạn xử lý thế nào? | Theo từng lô và quy tắc hoàn điểm | Theo nguồn và chính sách tương ứng | Theo hiệu lực mã hoặc lượt được cấp |
| Có thể cộng với loại khác không? | Chỉ khi quy tắc cho phép | Tách quyền trả khỏi quy tắc cộng ưu đãi | Theo chính sách cộng hưởng |
| Bằng chứng quan trọng | Giao dịch điểm, lô, tỷ lệ, phân bổ từng dòng | Giao dịch sử dụng, nguồn, số đã trả/hoàn | Phiên bản quy tắc, kết quả điều kiện, lượt sử dụng |

Bảng mô tả một mô hình cụ thể, không đóng khung mọi chương trình. Nếu cửa hàng dùng điểm để trả như một phương tiện thanh toán, cần thay cách phân loại và theo dõi tương ứng. Không giữ cách tính của “điểm là giảm giá” rồi đổi nhãn thành “điểm thanh toán”.

## 3. Tách bốn sổ để không cộng hoặc trừ hai lần

Một đặc tả checkout rõ ràng cần ít nhất bốn góc nhìn. Có thể triển khai dữ liệu theo nhiều cách, nhưng kết quả nghiệp vụ phải phân biệt được:

1. **Sổ giá và phân bổ:** giá từng dòng, khoản giảm nào áp dụng cho dòng nào, tiền dòng cuối cùng và phí.
2. **Sổ quyền lợi:** điểm được giữ/đổi, lượt mã được giữ/dùng và điều kiện đã chốt.
3. **Sổ thanh toán:** số dư đã trả, kênh khác đã thu, khoản thu còn thiếu hoặc đến thêm.
4. **Sổ hoàn và đảo quyền:** hồ sơ trả nào tạo khoản hoàn nào, khoản hoàn đang chờ hay thành công, điểm nào được trả hoặc thu hồi.

Cùng một con số có thể xuất hiện ở nhiều góc nhìn, nhưng không được cộng nhiều lần. Khoản “dùng 250.000đ số dư” vừa giải thích nguồn thanh toán vừa làm giảm phần phải trả thêm; nó không được trừ tiếp vào tiền dòng hàng.

Với các giả định giảm giá của bài:

```text
Tiền hàng sau mã
  = Tiền hàng gốc - Giảm theo mã

Tiền hàng cuối
  = Tiền hàng sau mã - Giá trị giảm do đổi điểm

Nghĩa vụ phải thanh toán
  = Tiền hàng cuối + Phí còn phải trả

Phần phải trả qua kênh khác
  = Nghĩa vụ phải thanh toán - Số dư dùng trả
```

Các phép tính phải tôn trọng phạm vi đủ điều kiện và không làm dòng âm. Không lấy “phần phải trả qua ngân hàng” làm nền tính quyền hoàn của dòng, vì một phần nghĩa vụ có thể đã được trả bằng số dư.

### 3.1. Chuyển điểm sang số dư là giao dịch khác với giảm bằng điểm

Giả sử có cơ chế chuyển 1.000 điểm thành 10.000đ số dư:

- Giao dịch chuyển thành công tiêu dùng 1.000 điểm và tạo 10.000đ trong đúng ngăn nguồn số dư.
- Lúc mua, 10.000đ này được dùng như số dư theo phạm vi quy định.
- Không tiếp tục trừ thêm 10.000đ ở dòng “giảm do đổi điểm” cho cùng 1.000 điểm đó.
- Nếu giao dịch chuyển bị gửi lại, không được tạo thêm 10.000đ lần thứ hai.
- Nếu chương trình không cho đảo chuyển, không được tự đổi khoản hoàn số dư trở lại thành điểm chỉ vì nguồn xa trước đó là điểm.

Đối với người mua, hai cách “đổi trực tiếp trên giỏ” và “chuyển trước thành số dư” có thể cùng giúp giảm tiền cần chuyển thêm. Đối với đặc tả, đó là hai đường đi với mốc sử dụng và nguồn hoàn khác nhau.

### 3.2. Trình tự tính phải là một phần của chính sách

Một quy tắc “giảm 10% tối đa 100.000đ, được dùng điểm tối đa 15%” chưa đủ nếu chưa biết 15% tính trên giá nào. Các lựa chọn có thể tạo kết quả khác nhau:

- Nền đổi điểm là tiền hàng trước hay sau mã.
- Nền xét ngưỡng mã có gồm phí, quà hoặc dòng không được giảm không.
- Giá thành viên có được tính là lớp giá trước mã hay một ưu đãi cạnh tranh với mã.
- Số dư dùng thanh toán có ảnh hưởng ngưỡng không.

Trong ví dụ chính, ngưỡng mã dùng tiền hàng trước mã; giới hạn giảm bằng điểm dùng tiền hàng sau mã; số dư **không** hạ nền xét ngưỡng vì là nguồn trả. Nếu thay trình tự, phải định nghĩa lại kết quả mong đợi, không để mỗi màn hình tự chọn một thứ tự.

## 4. Dữ kiện xuyên suốt: một giỏ dùng cả ba loại quyền lợi

### 4.1. Chính sách được chốt cho ví dụ

Tất cả giá trong ví dụ đã bao gồm các thành phần giá cần thiết của bài. Không có khoản thuế tính riêng. Phí giao không được giảm bằng mã hoặc điểm và không được hoàn khi khách đã nhận hàng rồi tự trả một phần. Chương trình cho dùng đồng thời mã, đổi điểm trực tiếp và số dư.

| Đối tượng | Quy tắc giả định |
|---|---|
| Mã C100 | Giảm đúng 100.000đ, chỉ phân bổ cho A; giỏ có tiền hàng trước giảm từ 900.000đ; một lượt/khách |
| Đổi điểm | 1 điểm đổi 10đ giảm trên hàng; dùng số điểm nguyên |
| Giới hạn đổi điểm | Tối đa 15% tiền hàng sau mã, không gồm phí giao |
| Phân bổ giảm điểm | Theo tỷ trọng tiền từng dòng sau mã; cùng một SKU nhiều đơn vị phải theo dõi đến đơn vị trả được |
| Tích điểm mới | 1 điểm cho mỗi 1.000đ tiền hàng cuối; tính phần nguyên riêng từng đơn vị, không tính phí |
| Mốc tích điểm | Điểm mới chuyển từ chờ sang khả dụng sau khi giao hàng đủ điều kiện theo quy tắc ví dụ |
| Chính sách trả một phần | Giữ nguyên phân bổ giá của hàng đã mua; không tính lại ngưỡng mã cho hàng còn giữ |
| Hoàn điểm đã đổi | Trả đúng phần điểm đổi đã phân bổ cho đơn vị được chấp nhận trả; lô hoàn có hạn theo chính sách đã công bố |
| Thu hồi điểm đã tích | Thu hồi đúng số điểm phát sinh từ đơn vị được trả |
| Khôi phục mã | Không cấp lại lượt mã khi chỉ trả một phần trong ví dụ này |
| Hoàn nguồn thanh toán | Hoàn về số dư trước, tối đa phần số dư của đơn chưa hoàn; phần còn lại về kênh ngân hàng của đơn |
| Xử lý gửi lại | Cùng ý định đặt, sử dụng quyền hoặc hồ sơ trả không tạo tác động nghiệp vụ mới |

Quy tắc “hoàn số dư trước” là lựa chọn minh họa đã được nêu rõ, không phải tiêu chuẩn chung. Trong hệ thống thực tế có thể cần trả theo nguồn đã phân bổ từng dòng hoặc lựa chọn đã được duyệt. Không được áp dụng ví dụ này cho một chương trình chưa xác nhận thứ tự hoàn.

“Không xét lại ngưỡng sau trả” cũng là giả định có chủ ý. Nếu cửa hàng chọn thu hồi ưu đãi khi không còn ngưỡng, đó là nhánh chính sách khác, cần báo rõ trước khi khách xác nhận và tính lại nghĩa vụ theo nhánh đó. Không trộn hai kết quả vào cùng một ca.

### 4.2. Giỏ, tài khoản và yêu cầu của khách

| Dòng | Số lượng | Giá một đơn vị | Tiền hàng gốc |
|---|---:|---:|---:|
| A | 2 | 400.000đ | 800.000đ |
| B | 1 | 300.000đ | 300.000đ |
| **Tổng hàng** | | | **1.100.000đ** |
| Phí giao | | | 40.000đ |

Khách có 15.000 điểm khả dụng, không có điểm đang giữ; số dư 250.000đ đủ phạm vi trả cho đơn và không có số dư đang giữ. Mã C100 có một lượt còn được dùng. Khách yêu cầu đổi 12.000 điểm và dùng toàn bộ 250.000đ số dư.

Trong ca chính, tất cả hàng đều đủ tồn, giữ hàng thành công và mọi điều kiện khách/mã được xác nhận tại thời điểm chốt. Các ca tranh tồn hoặc thanh toán đến muộn ở phần sau là ca độc lập, không cộng lịch sử của chúng vào ca chính.

### 4.3. Kiểm tra quyền trước khi trừ tiền

- Tiền hàng trước mã 1.100.000đ đạt ngưỡng 900.000đ.
- Mã chỉ giảm trên A. 100.000đ được chia 50.000đ cho mỗi A.
- Tiền hàng sau mã là 1.000.000đ.
- Giới hạn giảm bằng điểm là 15% × 1.000.000 = 150.000đ.
- Khách đổi 12.000 điểm, tương ứng 120.000đ; không vượt giới hạn hoặc điểm khả dụng.
- Số dư 250.000đ không làm thay đổi việc giỏ đã đạt ngưỡng mã và không làm đổi nền 1.000.000đ dùng tính trần điểm.

Nếu khách yêu cầu đổi 16.000 điểm, kết quả không phải cứ trừ đủ 160.000đ: yêu cầu vừa vượt 15.000 điểm khả dụng vừa vượt trần 150.000đ. Cửa hàng phải chọn rõ báo lỗi hay đề nghị mức tối đa, và chỉ chốt theo mức khách đã chấp thuận; không tự dùng nhiều hơn yêu cầu.

## 5. Ví dụ hoàn chỉnh: lập bốn sổ từ giỏ hàng đến trả B-1

### 5.1. Phân bổ hai lớp giảm giá

Sau mã, A có tổng 700.000đ, B có 300.000đ. Vì giảm bằng điểm phân bổ theo tỷ trọng 700.000:300.000:

- A nhận 84.000đ giảm, tương ứng 8.400 điểm.
- B nhận 36.000đ giảm, tương ứng 3.600 điểm.
- Mỗi A nhận 42.000đ giảm bằng điểm, tương ứng 4.200 điểm.

| Đơn vị có thể trả | Giá gốc | Giảm mã | Sau mã | Điểm đã đổi | Giá trị giảm điểm | Tiền hàng cuối |
|---|---:|---:|---:|---:|---:|---:|
| A-1 | 400.000đ | 50.000đ | 350.000đ | 4.200 | 42.000đ | 308.000đ |
| A-2 | 400.000đ | 50.000đ | 350.000đ | 4.200 | 42.000đ | 308.000đ |
| B-1 | 300.000đ | 0đ | 300.000đ | 3.600 | 36.000đ | 264.000đ |
| **Tổng** | **1.100.000đ** | **100.000đ** | **1.000.000đ** | **12.000** | **120.000đ** | **880.000đ** |

Kiểm tra ba bất biến:

1. Tổng giảm mã 100.000đ chỉ nằm trên tập đủ điều kiện A.
2. Tổng điểm đã đổi bằng 12.000 và tổng giá trị giảm điểm bằng 120.000đ.
3. Tổng tiền hàng cuối 880.000đ bằng 1.100.000 − 100.000 − 120.000.

Ở ví dụ này không có phần lẻ. Với giỏ khác, phải xác định cách làm tròn giá trị giảm và cách phân bổ **số điểm nguyên**. Không chia được giá trị tiền thành từng đồng rồi mặc định luôn suy ngược thành số điểm nguyên. Nếu tỷ lệ 1 điểm = 10đ, một phân bổ 33.333đ không thể được biểu diễn chính xác bằng điểm nguyên theo tỷ lệ đó.

Một cách đặc tả phù hợp là phân bổ số điểm nguyên trước theo tỷ trọng, xử lý phần dư bằng thứ tự định danh ổn định, sau đó đổi số điểm mỗi đơn vị sang giá trị tiền. Cần kiểm tra lại trần giảm và tiền dòng không âm. Đó là một lựa chọn chính sách; không để giao diện và dịch vụ tính hai cách khác nhau.

### 5.2. Số dư trả cho nghĩa vụ, không giảm thêm tiền hàng

```text
Tiền hàng cuối                 880.000đ
Phí giao                       40.000đ
Nghĩa vụ phải thanh toán       920.000đ

Thanh toán bằng số dư          250.000đ
Thanh toán qua ngân hàng       670.000đ
Tổng đã trả                    920.000đ
```

Sau khi cả hai nguồn được xác nhận:

- Khách không còn phải trả thêm cho ca chính.
- Số dư dùng 250.000đ được ghi là đã trả, không tiếp tục là phần khả dụng.
- 12.000 điểm đã đổi không còn dùng được ở đơn khác.
- Lượt mã C100 được ghi sử dụng theo mốc chương trình.
- Tiền A-1 vẫn là 308.000đ, A-2 vẫn 308.000đ và B-1 vẫn 264.000đ; không lấy 250.000đ số dư trừ tiếp vào ba dòng.

Nếu chỉ thu ngân hàng được 600.000đ thay vì 670.000đ, chưa thể kết luận đơn đã được trả đủ. Phần thiếu là 70.000đ, dù giao diện có thể đã hiển thị “sử dụng quyền lợi thành công”.

### 5.3. Tích điểm không phải trả lại toàn bộ điểm vừa dùng

Tiền hàng cuối lần lượt là 308.000đ, 308.000đ và 264.000đ. Theo quy tắc tích đã chọn:

| Đơn vị | Nền tích điểm | Điểm mới của đơn vị |
|---|---:|---:|
| A-1 | 308.000đ | 308 |
| A-2 | 308.000đ | 308 |
| B-1 | 264.000đ | 264 |
| **Tổng** | **880.000đ** | **880** |

Phí giao 40.000đ không tạo điểm. Số dư 250.000đ là nguồn trả nên không bị trừ lần nữa khỏi nền 880.000đ. Nếu chương trình muốn loại phần thanh toán bằng số dư khuyến mại khỏi nền tích, phải định nghĩa một nhánh khác và lưu phân bổ nguồn cần thiết.

Ngay sau đổi, điểm cũ còn 3.000. Khi 880 điểm mới được chuyển khả dụng, tổng khả dụng là 3.880, với giả định không có giao dịch khác hay hết hạn. Con số 880 là điểm mới tích, không phải một phần của 12.000 điểm được trả lại.

### 5.4. Sản phẩm mẫu: sổ quyết định của một giao dịch đầu-cuối

Dùng đúng giỏ, tài khoản và chính sách ở mục 4, không thêm một chương trình mới. Đặt tên ý định mua là `YDM-01`, đơn được chấp nhận là `DH-01`, lần trả B-1 là `TRA-B-01`; mỗi thao tác giữ/dùng/đảo có định danh riêng và liên kết về các đối tượng này. Tiền và điểm trong bảng là hai đơn vị khác nhau, không quy đổi để cộng chung.

Để có một sản phẩm kiểm chứng được, ca mẫu chốt rõ thêm các mốc: quyền điểm và lượt mã chỉ chuyển từ giữ sang dùng khi hai nguồn trả của đơn đều được xác nhận đủ; điểm mới chỉ khả dụng sau giao đủ điều kiện. Khi nhận trả B-1 được chấp nhận, hai điều chỉnh điểm được thực hiện một lần theo `TRA-B-01`, độc lập với kết quả hoàn tiền từng nguồn. Điểm được trả về đúng lô hoàn và hạn theo chính sách đã công bố; trong khoảng diễn biến này lô đó khả dụng ngay và không có hết hạn hoặc giao dịch khác.

| Bước | Quyết định được chấp nhận | Sổ giá và tiền | Sổ điểm, mã và nguồn trả |
|---|---|---|---|
| CS00 | Xem giỏ, chưa cam kết giữ | Giá gốc 1.100.000đ; dự kiến hàng cuối 880.000đ và phí 40.000đ | Điểm khả dụng 15.000; số dư khả dụng 250.000đ; C100 còn một lượt; chưa tiêu quyền |
| CS01 | Giữ đủ 2 A và 1 B, giữ quyền cho YDM-01 | Bản phân bổ A-1/A-2/B-1 là 308.000/308.000/264.000đ; nghĩa vụ 920.000đ | Giữ 12.000 điểm và 250.000đ số dư, giữ một lượt C100; khả dụng còn 3.000 điểm và 0đ số dư; chưa tích 880 điểm |
| CS02 | Xác nhận đủ nguồn trả, chấp nhận DH-01 | Số dư trả 250.000đ và ngân hàng thu 670.000đ, tổng 920.000đ | 12.000 điểm và một lượt mã chuyển sang dùng đúng một lần; 250.000đ không còn là tiền giữ mà là nguồn đã trả; điểm mới còn chờ |
| CS03 | Giao đủ điều kiện, cùng sự kiện giao có thể đến lại | Tiền hàng không thay đổi vì được giao | Cộng 880 điểm mới một lần; khả dụng 3.880 điểm; không cấp lại C100 |
| CS04 | Chấp nhận nhận trả B-1 theo TRA-B-01 | Duyệt quyền hoàn 264.000đ; hàng giữ còn hai A; phí 40.000đ không hoàn | Trả 3.600 điểm đổi, thu hồi 264 điểm tích một lần, khả dụng 7.216; mã không được khôi phục |
| CS05 | Hoàn nguồn số dư thành công, khoản ngân hàng còn chờ | Thành công 250.000đ về số dư; dành 14.000đ cho khoản ngân hàng đang xử lý; chưa được báo đã hoàn đủ 264.000đ | Số dư tài khoản khả dụng 250.000đ theo nguồn hoàn; điểm vẫn 7.216, không lặp điều chỉnh theo mỗi nguồn |
| CS06 | Gửi lại TRA-B-01 hoặc thử xem trạng thái | Trả lại hồ sơ và khoản đang chờ; không thêm khoản 250.000đ hoặc 14.000đ | Không cộng thêm 3.600 điểm, không thu hồi thêm 264 điểm, không mở lượt C100 mới |
| CS07 | Xác nhận ngân hàng hoàn 14.000đ thành công, kết quả có thể gửi lặp | Tổng hoàn thành công 264.000đ; tiền ròng 656.000đ = hai A 616.000đ + phí 40.000đ; không còn hoàn chờ | Điểm 7.216 và số dư 250.000đ không đổi; DH-01 giữ liên kết nguồn và phân bổ lịch sử |

Sổ trên là sản phẩm đầu ra mẫu, không thay thế bảng chi tiết từng đơn vị ở mục 5.1. Bản đối chiếu trả B phải đồng thời cho thấy quyền hoàn 264.000đ, hai nguồn nhận, 3.600 điểm đổi được trả và 264 điểm tích bị thu hồi. Đến CS05, tiền ròng đã thu sau phần hoàn thành công là 670.000đ; chênh 14.000đ so với nghĩa vụ còn lại 656.000đ chính là khoản hoàn ngân hàng đang chờ, không phải khoản phí mới.

### 5.5. Vì sao chọn cách thiết kế này?

1. **Tách lớp giá khỏi nguồn trả:** tiền cuối B-1 vẫn là 264.000đ bất kể đơn đã dùng số dư bao nhiêu. Cách này tránh lấy riêng 670.000đ ngân hàng làm nền hoàn hoặc trừ thêm số dư vào hàng.
2. **Chốt phân bổ đến đơn vị:** A-1 và A-2 có định danh ổn định, mỗi món giữ đúng phần mã và điểm. Trả một A không buộc phải phân bổ lại phần của món còn giữ; tỷ lệ mới cũng không sửa đơn cũ.
3. **Tách hai chiều điểm:** trả 3.600 điểm cũ không phải đảo 264 điểm mới. Lưu hai tác động giúp đối chiếu 7.216 điểm và xử lý thiếu điểm tích mà không tự khấu trừ tiền mặt trái chính sách.
4. **Dành hạn mức cho khoản hoàn chờ:** khoản 14.000đ được giữ trong chính hồ sơ, còn khoản số dư đã thành công được đánh dấu riêng. Thử lại chỉ giải quyết phần chưa có kết quả chắc chắn, không tái hoàn cả quyền 264.000đ.

**Nhánh biên độc lập thay thế CS01:** giả sử giữ quyền thành công nhưng một giao dịch khác đã giữ đơn vị B cuối trước khi YDM-01 hoàn tất giữ hàng. Chính sách ca yêu cầu đủ hàng nên không nhận DH-01 theo giỏ cũ; giải phóng đúng quyền còn đang giữ của YDM-01, không đảo phần người khác sở hữu. Nếu sau đó có 670.000đ ngân hàng thực sự mới nhận cho ý định đã hết hạn, ghi nhận một khoản thu và xử lý theo quy tắc đơn thất bại; không tái sử dụng điểm, lượt mã hoặc hàng mà giao dịch khác đang có. Nhánh này thay đường thành công CS01–CS07, không cộng tiền của nó vào sổ hoàn B. Thông báo lặp của một khoản thu đã biết chỉ cập nhật cùng khoản, không sinh thêm thu hoặc hoàn.

### 5.6. Given–When–Then cho bộ đầu ra mẫu

| Mã | Given | When | Then |
|---|---|---|---|
| CS-G1 | Giỏ và quyền đúng mục 4, chưa có giữ của YDM-01 | Khách chấp nhận dùng C100, 12.000 điểm và 250.000đ số dư | Nghĩa vụ 920.000đ, ngân hàng cần 670.000đ; lưu bảng 308.000/308.000/264.000đ, không giảm tiếp bởi nguồn trả |
| CS-G2 | CS01 đã giữ quyền nhưng chưa xác nhận đủ nguồn thanh toán | Một sự kiện chỉ cho thấy ngân hàng thu 600.000đ | Thiếu 70.000đ so với phần ngân hàng phải trả; không tự đánh dấu trả đủ hoặc tích 880 điểm khả dụng |
| CS-G3 | CS02 đã hoàn tất, cùng ý định được gửi lại | YDM-01 đến lần thứ hai với cùng nội dung | Trả DH-01 hiện có, không dùng thêm 12.000 điểm, 250.000đ hoặc lượt C100 |
| CS-G4 | Đã giao đủ và lần đầu cộng 880 điểm | Sự kiện giao cùng nội dung đến lại | Điểm khả dụng vẫn 3.880, không cộng thêm 880 |
| CS-G5 | CS03 và B-1 đủ điều kiện nhận trả | TRA-B-01 được chấp nhận | Quyền hoàn 264.000đ; hai điều chỉnh +3.600 và −264 điểm; không hoàn thêm 36.000đ tiền giảm điểm |
| CS-G6 | CS05, số dư đã hoàn 250.000đ, ngân hàng 14.000đ còn chờ | Khách gửi lại yêu cầu hoặc nhân viên xem xét thử lại | Một hồ sơ và cùng khoản ngân hàng; không cấp số dư thêm và không lặp tác động điểm |
| CS-G7 | CS05, ngân hàng xác nhận khoản 14.000đ thành công | Thông báo thành công được gửi hai lần | Tổng hoàn chỉ 264.000đ, tiền ròng 656.000đ; trạng thái cuối không bị một thông báo chờ cũ ghi đè |
| CS-G8 | Nhánh biên đã hết hạn/giải phóng, đơn vị B cuối thuộc giao dịch khác | Một khoản ngân hàng thực nhận mới đến cho YDM-01 | Ghi khoản thu một lần và xử lý ngoại lệ tiền; không phục hồi tự động quyền hoặc lấy hàng của giao dịch khác |

## 6. Vòng đời: khả dụng, giữ, dùng và đảo là các mốc khác nhau

### 6.1. Không dùng một cờ “đã áp dụng” cho mọi đối tượng

| Đối tượng | Trước checkout | Khi chờ chốt | Khi giao dịch đạt mốc sử dụng | Khi thất bại trước mốc | Sau trả một phần |
|---|---|---|---|---|---|
| Điểm đổi | Khả dụng theo lô | Giữ 12.000 điểm | Dùng 12.000 điểm | Giải phóng phần giữ | Trả phần điểm của đơn vị được trả |
| Số dư | Khả dụng theo nguồn | Giữ 250.000đ | Dùng 250.000đ để trả | Giải phóng phần giữ | Hoàn theo nguồn/chính sách đã chốt |
| Lượt mã | Còn quyền dùng | Giữ một lượt nếu cần | Xác nhận một lượt sử dụng | Giải phóng lượt giữ | Chỉ khôi phục nếu chính sách cho phép |
| Điểm mới | Chưa phát sinh hoặc dự kiến | Dự kiến theo giỏ | Có thể ở trạng thái chờ | Xóa hoặc đảo dự kiến chưa đủ điều kiện | Thu hồi phần điểm đã tích của hàng trả |

“Hoàn điểm” trong dòng đầu và “thu hồi điểm” trong dòng cuối có chiều tác động ngược nhau. Đặt chung một trường “điểm điều chỉnh” mà không ghi nguồn sẽ khiến vận hành khó biết vì sao số dư điểm thay đổi.

Các thời điểm trong bảng phải được khóa theo chính sách thực tế. Có cửa hàng chốt dùng lượt mã khi đơn được chấp nhận, nơi khác chốt khi trả đủ. Điều quan trọng là định nghĩa một kết quả nhất quán cho gửi lại, hết hạn và hủy, chứ không coi một mốc là đúng cho mọi nơi.

### 6.2. Hết hạn phải đi cùng trạng thái và lịch sử

Một lô điểm hết hạn lúc khách đang ở màn hình thanh toán có thể dẫn đến nhiều lựa chọn hợp lệ về nghiệp vụ, nhưng phải chọn rõ:

- Giữ quyền đổi đến hết thời hạn checkout đã cấp.
- Chỉ kiểm tra lại tại mốc chốt và từ chối nếu quyền đã hết.
- Gia hạn chỉ trong phạm vi đã cam kết khi giữ thành công.

Không tự áp một cách ở giỏ, cách khác ở thanh toán. Khi giải phóng điểm sau thất bại, cũng không tự chuyển lô đã hết hạn thành điểm khả dụng mới. Quy tắc khôi phục/điều chỉnh phải ghi rõ hạn và lý do.

Tương tự, trả điểm đã đổi sau nhiều ngày cần biết khôi phục đúng lô cũ hay cấp lô hoàn mới, hạn nào áp dụng và khi nào khách được dùng. “Hoàn 3.600 điểm” chưa đủ để nghiệm thu nếu 3.600 điểm đó được cấp rồi hết hạn ngay mà khách không được giải thích.

### 6.3. Sơ đồ nhận diện tác động của một quyền lợi

```mermaid
flowchart TD
    A["Khách chọn dùng quyền lợi trên giỏ"] --> B{"Đang dùng loại quyền nào?"}
    B --> C["Mã: kiểm tra điều kiện và lượt"]
    B --> D["Điểm: kiểm tra lô, mức đổi và cơ chế đổi"]
    B --> E["Số dư: kiểm tra nguồn và phạm vi trả"]
    C --> F["Xác định khoản giảm trên tập hàng đủ điều kiện"]
    D --> G{"Đổi trực tiếp thành giảm giá?"}
    G -->|Có| F
    G -->|Chuyển thành số dư| H["Giao dịch chuyển: dùng điểm và tạo số dư đúng một lần"]
    H --> E
    E --> I["Giữ nguồn trả cho nghĩa vụ sau giảm"]
    F --> J["Phân bổ giảm vào từng đơn vị hàng"]
    J --> K["Chốt nghĩa vụ và nguồn thanh toán"]
    I --> K
    K --> L["Theo dõi sử dụng, thu tiền và giao hàng"]
    L --> M["Khi hủy hoặc trả: đảo đúng quyền và hoàn đúng nguồn"]
```

Đây là sơ đồ phân biệt tác động, không phải thứ tự kỹ thuật bắt buộc. Việc giữ nguồn và giữ tồn phải được điều phối để không xác nhận một đơn đã tiêu quyền nhưng không còn khả năng giao theo cam kết.

## 7. Đặc tả dùng đồng thời mà không tiêu quyền vượt khả dụng

### 7.1. Một khách mở hai checkout

Giả sử một khách có 12.000 điểm khả dụng, số dư 250.000đ và một lượt mã. Hai checkout X và Y cùng yêu cầu dùng toàn bộ các quyền đó.

Kết quả không được là cả hai đều xác nhận đã đổi 12.000 điểm, cùng trả bằng 250.000đ số dư và cùng dùng lượt mã. Kết quả cần xác định được:

1. Checkout nào được giữ quyền nào và đến khi nào.
2. Phần khả dụng mà checkout kia nhìn thấy sau giữ.
3. Nếu không giữ được đủ các nguồn cần thiết, checkout còn được tiếp tục theo phương án nào.
4. Phương án thay thế có làm tăng tiền khách cần trả và có được khách chấp thuận không.
5. Khi checkout bị hủy hoặc hết hạn, quyền nào được giải phóng và quyền nào đã dùng phải đảo theo giao dịch.

Không dùng “đã kiểm tra còn đủ” làm bằng chứng quyền còn đủ đến lúc chốt. Kiểm tra và cam kết sử dụng là hai mốc có thể bị giao dịch khác xen vào.

### 7.2. Món hàng cuối và quyền lợi bị giữ dở

Giả sử X giữ được điểm và số dư, nhưng không giữ được sản phẩm cuối vì Y đã được chấp nhận trước. Nếu chương trình yêu cầu đủ hàng mới nhận đơn:

- X không được xác nhận đơn thành công theo giỏ cũ.
- Phần điểm/số dư/lượt mã mà X đang giữ phải được giải phóng theo đúng quyết định thất bại của X.
- Không đảo hoặc giải phóng quyền mà Y đang giữ chỉ vì cùng khách hoặc cùng sản phẩm.
- Nếu X sửa giỏ, phải tính lại điều kiện mã, trần điểm và nghĩa vụ; không kế thừa mù kết quả của giỏ đã thiếu hàng.
- Nếu đề nghị khách tiếp tục không mã hoặc ít điểm hơn, cần hiển thị chênh lệch và lấy sự chấp thuận cần thiết trước khi chốt mức thu cao hơn.

Một sự kiện giải phóng bị gửi lại không được cộng thêm điểm hoặc tiền vào phần khả dụng lần thứ hai. “Giải phóng” chỉ đưa phần đang giữ về trạng thái phù hợp, không tạo một quyền lợi mới.

### 7.3. Cùng ý định đặt được gửi lại

Khách nhấn đặt lại vì không thấy kết quả, hoặc trình duyệt gửi lại sau mất kết nối. Đặc tả cần yêu cầu:

- Nhận diện đúng ý định đặt và bản giỏ đã được chấp thuận.
- Trả lại đơn, trạng thái hoặc kết quả đã có của cùng ý định.
- Không tạo hai đơn, hai lần đổi điểm, hai lượt mã hoặc hai khoản thanh toán số dư.
- Không cấp điểm mới hai lần vì có hai thông báo giao hàng giống nhau.
- Yêu cầu có cùng mã nhận diện nhưng nội dung khác phải được xử lý như xung đột, không âm thầm lấy kết quả cũ cho một giỏ khác.

Mã đơn, mã đổi điểm, mã dùng số dư và mã lượt mã cần liên kết được. Không đòi chúng phải là cùng một chuỗi, nhưng phải có khả năng đối chiếu một tác động thuộc về giao dịch nào.

### 7.4. Tiền đến sau khi giữ quyền đã hết hạn

Một checkout đã hết hạn và giải phóng điểm, số dư, mã cùng tồn không tự trở lại trạng thái thành công chỉ vì có thông báo ngân hàng đến muộn.

Cần phân biệt hai sự việc:

- **Thông báo trùng của khoản thu đã biết:** không tạo thêm một lần thu hoặc một nghĩa vụ hoàn mới.
- **Khoản tiền thực sự mới nhận sau khi checkout hết hạn:** phải ghi nhận đúng một khoản thu mới, sau đó xử lý theo chính sách đơn thất bại/không còn hàng; không phớt lờ tiền chỉ vì không còn đơn hợp lệ.

Nếu chính sách cho thử lập lại đơn, phải kiểm tra lại hàng và quyền, đồng thời xác nhận lại mức giá nếu khác cam kết trước. Không lấy quyền điểm đã dùng ở checkout khác để “khôi phục” đơn cũ.

## 8. Trả một phần: tách hoàn tiền, hoàn điểm, thu hồi điểm và lượt mã

### 8.1. Trả B-1 trong ca chính

Sau khi đơn đã được trả đủ và giao, khách được chấp nhận trả B-1. Không có giao dịch khác. Điểm mới 880 đã được chuyển khả dụng. Theo chính sách đã nêu:

- B-1 có tiền hàng cuối 264.000đ.
- B-1 đã dùng 3.600 điểm cũ, tương ứng 36.000đ giảm.
- B-1 đã tạo 264 điểm mới.
- B-1 không nhận giảm từ mã C100.
- Phí giao 40.000đ không hoàn trong ca trả một phần này.

Kết quả cần tách thành bốn quyết định:

| Quyết định | Kết quả |
|---|---:|
| Quyền hoàn từ phần đã trả cho B-1 | 264.000đ |
| Điểm đổi được trả lại | 3.600 điểm |
| Điểm mới phải thu hồi | 264 điểm |
| Lượt C100 được cấp lại | 0 lượt |

Không hoàn thêm 36.000đ bằng tiền nếu đã trả lại 3.600 điểm theo quy tắc này. Không hoàn giá gốc B 300.000đ rồi lại trả 3.600 điểm; như vậy cùng phần quyền lợi giảm sẽ được trả hai lần.

### 8.2. Hoàn 264.000đ về nguồn nào?

Ban đầu đơn được trả bằng số dư 250.000đ và ngân hàng 670.000đ. Chưa có khoản hoàn nào. Theo thứ tự hoàn nguồn đã chốt:

| Nguồn | Đã trả cho đơn | Hoàn thành công cho B-1 | Phần đã trả chưa hoàn sau đó |
|---|---:|---:|---:|
| Số dư mua hàng | 250.000đ | 250.000đ | 0đ |
| Ngân hàng | 670.000đ | 14.000đ | 656.000đ |
| **Tổng** | **920.000đ** | **264.000đ** | **656.000đ** |

656.000đ giữ lại đúng bằng A-1 308.000đ + A-2 308.000đ + phí giao 40.000đ. Tiền ngân hàng chưa hoàn không đồng nghĩa toàn bộ số tiền đó là giá hàng còn giữ; trong đó có phí giao.

250.000đ được ghi có lại tài khoản số dư không phải một mã giảm mới. Khi khách dùng khoản đó ở đơn khác, nó tiếp tục là nguồn trả theo nguồn gốc và quy tắc đã xác định. Không tự đổi toàn bộ 264.000đ thành một mã khuyến mại có ngưỡng mua mới nếu khách chưa chọn và chính sách không quy định.

### 8.3. Đối chiếu điểm trước và sau trả

```text
Điểm ban đầu                         15.000
Đổi trên đơn                        -12.000
Tích mới sau giao                       +880
Khả dụng trước trả                    3.880

Trả lại điểm đã đổi của B-1           +3.600
Thu hồi điểm đã tích của B-1            -264
Khả dụng sau xử lý trả                 7.216
```

Có thể kiểm tra theo một cách khác:

- 3.000 điểm cũ không dùng.
- 3.600 điểm đổi được trả lại vì B-1 đã trả.
- 616 điểm mới được giữ từ A-1 và A-2.
- Tổng 7.216 điểm.

Nếu khách đã dùng điểm mới ở đơn khác trước khi trả B, cần nhánh thu hồi thiếu điểm: cho phép sổ điều chỉnh âm, treo thu hồi hay xử lý ngoại lệ theo chính sách. Không tự khấu trừ 2.640đ vào tiền hoàn B vì 264 điểm có tỷ lệ đổi 10đ, trừ khi có một cơ chế đã được xác nhận riêng. Tỷ lệ điểm đổi không tự là quyền thu thêm tiền mặt.

### 8.4. Nếu sau đó trả tiếp một A

Đây là bước nối tiếp ca chính đã trả B-1, không phải một ca độc lập:

- A-1 có quyền hoàn 308.000đ và 4.200 điểm đổi.
- Thu hồi 308 điểm đã tích của A-1.
- Số dư gốc 250.000đ của đơn đã hoàn hết ở lần trả B; 308.000đ lần này về ngân hàng theo giả định.
- Tổng tiền đã hoàn trở thành 572.000đ.
- Phần tiền giữ lại là 920.000 − 572.000 = 348.000đ, bằng A-2 308.000đ + phí giao 40.000đ.
- Điểm sau lần trả này là 7.216 + 4.200 − 308 = 11.108.

Khoản giảm mã 50.000đ từng phân bổ cho A-1 không biến thành khoản hoàn thêm. Việc chỉ còn một A không làm tự cấp lại C100 vì chính sách ca chính giữ giá đã chốt và không khôi phục mã khi trả một phần.

### 8.5. Hoàn đang chờ không phải hoàn thành công

Hồ sơ trả B có thể đã được duyệt nhưng khoản 14.000đ ngân hàng còn chờ kết quả. Cần theo dõi riêng:

- Quyền hoàn đã duyệt.
- Phần quyền đã được dành cho yêu cầu hoàn đang xử lý.
- Phần hoàn đã thành công.
- Phần thất bại có thể thử lại cho cùng yêu cầu.

Không tạo hồ sơ hoàn mới 264.000đ chỉ vì khách chưa nhìn thấy tiền về. Nếu đã hoàn số dư 250.000đ thành công và ngân hàng 14.000đ đang chờ, thử lại không được hoàn số dư thêm 250.000đ.

Thông báo thành công đến sau một lần báo chờ hoặc lỗi không chắc chắn phải được đối chiếu với đúng khoản hoàn gốc. Không vừa ghi thành công khoản cũ vừa phát sinh khoản mới cho cùng phần quyền.

## 9. Khi chính sách khác: chỉ đổi một giả định mỗi nhánh

### 9.1. Điểm được chuyển thành nguồn thanh toán

Ca độc lập: thay vì giảm trực tiếp 120.000đ bằng 12.000 điểm, khách đã chuyển điểm thành 120.000đ số dư, rồi dùng số dư đó trả.

Không được dùng bảng tiền hàng 880.000đ của ca chính. Nếu mã vẫn giảm 100.000đ và không có giảm bằng điểm:

- Tiền hàng sau mã là 1.000.000đ.
- Cộng phí 40.000đ thành nghĩa vụ 1.040.000đ.
- 120.000đ từ nguồn chuyển điểm và 250.000đ số dư khác cùng trả 370.000đ.
- Ngân hàng trả 670.000đ.

Dù số ngân hàng vẫn là 670.000đ như ca chính, nghĩa vụ và nguồn hoàn khác nhau. Khi trả hàng, phải dùng phân bổ giá 1.000.000đ và quy tắc nguồn số dư của nhánh chuyển đổi, không cộng thêm hoàn điểm như cơ chế giảm trực tiếp.

### 9.2. Số dư khuyến mại chỉ được dùng cho một nhóm hàng

Ca độc lập: khách có 250.000đ hiển thị, nhưng 80.000đ thuộc ngăn chỉ dùng mua A, còn 170.000đ dùng cho mọi hàng. Nếu giỏ mới chỉ mua B:

- Không mặc định dùng được cả 250.000đ.
- Phần 80.000đ vẫn tồn tại nhưng không đủ điều kiện cho giỏ này.
- Nếu tiếp tục mua B, phải hiển thị phần khả dụng cho giỏ và phần cần trả thêm.
- Khi hoàn một đơn đã dùng ngăn khuyến mại, phải giữ được nguồn để không nâng quyền của 80.000đ thành số dư không hạn/phạm vi rộng hơn.

Nếu cửa hàng quyết định có ngoại lệ nguồn hoàn, cần lưu quyết định và thẩm quyền, không làm bằng cách mất dấu nguồn.

### 9.3. Mã có điều kiện cấm cộng với đổi điểm

Ca độc lập: chương trình không cho C100 đi cùng đổi điểm trực tiếp. Không còn được tính 100.000đ + 120.000đ như ca chính.

Đặc tả cần nêu có cho khách lựa chọn hay tự đề xuất phương án tốt nhất. Nếu dùng phương án tối ưu, cần giải thích tiêu chí tối ưu: ít tiền phải trả hôm nay, giữ điểm cho khách, hay theo lựa chọn đã lưu? Không âm thầm dùng điểm chỉ để tối đa hóa số giảm tiền mặt.

Số dư là nguồn trả có thể vẫn được dùng sau khi khách chọn một ưu đãi. Không tự đưa nó vào nhóm “không được cộng mã” chỉ vì màn hình đặt các quyền trong cùng khu vực.

### 9.4. Hoàn toàn bộ trước giao và cấp lại mã

Ca độc lập: chính sách cho khôi phục C100 khi hủy toàn bộ trước giao, và mọi nguồn đã được dùng cần đảo. Một lần hủy hợp lệ phải xác định:

- Lượt mã được khôi phục hay mã mới được cấp, với hiệu lực nào.
- Điểm cũ khôi phục theo lô nào.
- Số dư trả lại đúng nguồn nào.
- Thu ngân hàng đã thành công phải hoàn bao nhiêu; chưa thu thì không ghi hoàn tiền giả.
- Điểm mới còn dự kiến phải hủy, không phát sinh thu hồi từ phần chưa từng khả dụng.
- Tồn đã giữ được giải phóng đúng lượng và đúng một lần.

Không lấy “khôi phục lượt mã” làm lý do gia hạn tự động một mã đã hết hạn. Nếu mã mới được cấp để hỗ trợ khách, đó là một quyết định cấp quyền mới cần được nhận diện riêng.

## 10. Bộ dữ liệu tối thiểu để giải thích kết quả cho khách và vận hành

Không phải hệ thống nào cũng cần trình bày tất cả trường trên màn hình. Tuy nhiên, phải trả lời được các câu hỏi sau từ dữ kiện của giao dịch đã chốt:

| Nhóm dữ kiện | Cần giải thích được điều gì? |
|---|---|
| Dòng và đơn vị hàng | Đơn vị nào có thể trả; giá gốc, giá sau từng lớp và số đã giao/trả |
| Khách/chương trình | Quyền dùng thuộc tài khoản hoặc chương trình nào tại mốc kiểm tra |
| Mã giảm | Mã nào, phiên bản nào, nền xét ngưỡng, tập nhận giảm, lượt giữ/dùng |
| Đổi điểm | Số điểm, tỷ lệ, lô nguồn, giới hạn, thời hạn giữ và phân bổ theo đơn vị |
| Tích điểm | Nền tính, cách làm tròn, số dự kiến/chờ/khả dụng của từng đơn vị |
| Số dư | Nguồn/lô, giá trị khả dụng/giữ/dùng, phạm vi và điều kiện nguồn |
| Thanh toán | Nghĩa vụ, từng nguồn đã trả, giao dịch thu và phần còn thiếu |
| Hoàn | Hồ sơ trả, đơn vị trả, quyền hoàn, nguồn hoàn, số đang chờ và thành công |
| Đảo quyền | Hoàn điểm đổi, thu hồi điểm tích, giải phóng hoặc khôi phục mã |
| Bằng chứng lựa chọn | Khách đã đồng ý mức dùng điểm, nguồn trả và phương án thay thế nào |
| Liên kết gửi lại | Ý định đặt, yêu cầu dùng quyền và hồ sơ trả đã có kết quả nào |
| Lý do ngoại lệ | Tại sao được cấp lại, bỏ thu hồi hoặc đổi nguồn; ai quyết định |

Không dùng tỷ lệ điểm hiện tại để tính lại một đơn cũ nếu giao dịch cũ đã chốt tỷ lệ khác. Tương tự, sửa chương trình mã hôm nay không làm đổi khoản giảm đã phân bổ vào B hoặc A của đơn trước.

Bản đối chiếu khách nhận có thể ngắn, nhưng nên tách được:

```text
Hàng trả B-1:
- Hoàn phần đã thanh toán: 264.000đ
  + Về số dư mua hàng: 250.000đ
  + Về ngân hàng: 14.000đ
- Trả lại điểm đã đổi: 3.600 điểm
- Điều chỉnh điểm đã tích từ hàng trả: -264 điểm
- Phí giao không hoàn trong ca này: 40.000đ
- Mã C100 không được cấp lại do đây là trả một phần
```

Đây là bản giải thích kết quả giả định đã hoàn thành; nếu ngân hàng còn chờ, phải đổi trạng thái tương ứng thay vì thông báo “đã hoàn” cho toàn bộ.

## 11. Ma trận tình huống nghiệm thu theo kết quả quan sát được

Các ca độc lập được nêu rõ; không cộng tồn, điểm hay tiền của nhiều ca vào nhau.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| PL-01 | Giỏ 500.000đ + phí 30.000đ, dùng số dư 50.000đ | Nghĩa vụ 530.000đ; số dư trả 50.000đ; kênh khác 480.000đ; tiền hàng không thành 450.000đ |
| PL-02 | Cùng giỏ độc lập, mã giảm hàng 50.000đ | Tiền hàng 450.000đ; nghĩa vụ 480.000đ; không ghi 50.000đ là nguồn đã thanh toán |
| PL-03 | Cùng giỏ độc lập, 5.000 điểm đổi thành giảm 50.000đ | Tiền hàng 450.000đ; dùng đúng 5.000 điểm; không tạo thêm nguồn số dư 50.000đ |
| PL-04 | Ca chính áp C100 | Chỉ A nhận 100.000đ giảm; B không nhận giảm mã |
| PL-05 | Ca chính đổi 12.000 điểm | Giá trị giảm 120.000đ, trần 150.000đ; A-1/A-2/B-1 nhận 4.200/4.200/3.600 điểm |
| PL-06 | Ca chính dùng số dư 250.000đ | Nghĩa vụ 920.000đ, ngân hàng 670.000đ; không trừ số dư thêm lần nữa khỏi tiền hàng |
| PL-07 | Ca chính yêu cầu đổi 16.000 điểm | Không chốt mức vượt khả dụng/trần; nếu đề xuất giảm mức phải chỉ rõ và theo chấp thuận |
| PL-08 | Ca độc lập có 180.000đ tổng số dư, 80.000đ không đúng phạm vi | Phần dùng cho giỏ không vượt 100.000đ; không hiển thị toàn bộ như số có thể dùng |
| PL-09 | Hai checkout cùng tranh 12.000 điểm và 250.000đ | Không tổng sử dụng nào vượt nguồn; xác định được chủ phần giữ và phần checkout còn lại có thể dùng |
| PL-10 | Một lượt C100 bị yêu cầu ở hai checkout | Tối đa một lượt được xác nhận sử dụng; thất bại/giải phóng không nhân số lượt |
| PL-11 | Giữ quyền thành công nhưng không còn món cuối, ca độc lập | Không nhận đơn theo giỏ cũ; giải phóng đúng quyền đang giữ của checkout thất bại |
| PL-12 | Ý định đặt ca chính được gửi hai lần | Một đơn và một bộ tác động điểm/số dư/mã; lần sau trả lại kết quả đã có |
| PL-13 | Cùng mã nhận diện nhưng bản giỏ khác | Báo xung đột hoặc yêu cầu xác nhận lại; không âm thầm áp kết quả giỏ trước |
| PL-14 | Checkout hết hạn rồi thông báo thu đến muộn | Không tự tái giữ quyền/tồn; phân biệt thông báo trùng và tiền thực nhận mới để xử lý |
| PL-15 | Giao ca chính đủ điều kiện tích | Chỉ 880 điểm mới khả dụng; phí 40.000đ không tạo điểm |
| PL-16 | Sự kiện đủ điều kiện tích được gửi lại | Không cộng thêm 880 điểm lần thứ hai |
| PL-17 | Trả B-1 trong ca chính | Quyền hoàn 264.000đ; trả 3.600 điểm đổi; thu hồi 264 điểm tích; không cấp lại C100 |
| PL-18 | Hoàn B-1 thành công theo nguồn | Số dư 250.000đ + ngân hàng 14.000đ; tổng chưa hoàn 656.000đ |
| PL-19 | Cùng hồ sơ B-1 được gửi lại | Không trả thêm tiền/điểm, không thu hồi thêm 264 điểm và không tăng lượt mã |
| PL-20 | Số dư hoàn xong, 14.000đ ngân hàng còn chờ | Không báo toàn bộ đã hoàn; thử lại không tạo thêm khoản 250.000đ số dư |
| PL-21 | Sau trả B-1, trả tiếp A-1 | Hoàn thêm 308.000đ ngân hàng; trả 4.200 điểm; thu hồi 308 điểm; điểm còn 11.108 |
| PL-22 | Ca độc lập chuyển 12.000 điểm thành số dư 120.000đ | Không giảm tiền hàng thêm 120.000đ; nghĩa vụ 1.040.000đ; các nguồn trả tổng đúng nghĩa vụ |
| PL-23 | Tỷ lệ điểm đổi thay đổi sau khi đơn được chốt | Đơn cũ và quyền trả được giải thích theo tỷ lệ/phân bổ đã chốt, không theo tỷ lệ mới |
| PL-24 | Hoàn điểm sau khi lô cũ đã hết hạn | Kết quả theo đúng chính sách lô hoàn được công bố; không tự mất điểm hoặc gia hạn ngoài quy tắc |

Ma trận chỉ có giá trị khi dữ kiện đầu vào, mốc áp dụng và kết quả mong đợi đủ cụ thể. “Hệ thống xử lý đúng ví” không đủ để kiểm tra ba đối tượng đang có tác động khác nhau.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả ở giỏ, đơn hoặc trả hàng | Cách sửa trong yêu cầu |
|---|---|---|
| Đặt mọi thứ vào một dòng “ưu đãi” | Không biết phần nào giảm giá, phần nào đã trả | Tách lớp giảm, quyền tiêu dùng và nguồn thanh toán |
| Coi mã có giá trị mệnh giá là số dư | Phần mã không dùng hết bị chuyển thành tiền trái quy tắc | Xác định mã là quy tắc hay quyền truy cập nguồn giá trị |
| Cho điểm một tỷ lệ mặc định vĩnh viễn | Đơn cũ bị tính lại theo chương trình mới | Chốt tỷ lệ và phân bổ theo giao dịch |
| Trừ số dư như giảm giá | Tiền hàng bị giảm hai lần hoặc nền tích sai | Giữ nghĩa vụ sau giảm rồi mới đối trừ nguồn trả |
| Chỉ giữ số dư tổng, không giữ nguồn | Hoàn làm rộng phạm vi hoặc kéo dài hạn ngoài chính sách | Giữ nguồn/lô và cách hoàn của từng phần |
| Cộng hoàn điểm đổi với hoàn toàn bộ giá gốc | Khách nhận hai lần phần đã được giảm | Hoàn phần đã trả và hoàn điểm theo cơ chế đã chọn |
| Không thu hồi điểm mới tích từ hàng trả | Khách giữ quyền lợi của phần mua đã đảo | Gắn nền tích và số điểm với đơn vị hàng |
| Thu hồi điểm chưa từng được cấp | Tài khoản bị trừ điểm vì xóa một khoản dự kiến | Phân biệt dự kiến/chờ/khả dụng trước khi đảo |
| Chỉ kiểm tra đủ quyền, không giữ hoặc chốt quyền | Nhiều checkout cùng dùng một nguồn | Định nghĩa cam kết giữ, dùng và giải phóng |
| Báo “hoàn tất” khi mới tạo yêu cầu hoàn | Khách không nhận đủ nhưng hệ thống coi đã xong | Theo dõi đang chờ, thành công và thất bại từng khoản |
| Dùng gửi lại như một giao dịch mới | Trừ hoặc hoàn quyền và tiền nhiều lần | Liên kết ý định và kết quả nghiệp vụ đã có |
| Tự cấp lại mã khi trả một món | Vượt giới hạn lượt hoặc tạo ưu đãi mới không được duyệt | Tách chính sách trả một phần, hủy toàn bộ và cấp ngoại lệ |
| Làm tròn tiền trước rồi suy ra điểm lẻ | Không thể hoàn đúng số điểm nguyên từng món | Chốt thứ tự phân bổ điểm và phần dư ổn định |
| Không nói rõ thay đổi phương án thanh toán | Khách bị thu thêm khi quyền không còn | Hiển thị kết quả mới và lấy chấp thuận trước chốt |

Không thể sửa tất cả sai lệch bằng cách thêm một trạng thái “đã xử lý”. Mỗi sai lệch cần trở lại câu hỏi gốc: giá nào đã chốt, quyền nào đã dùng, nguồn nào đã trả và yêu cầu nào đang được đảo.

## Bài thực hành

### Bài 1. Cùng số chuyển thêm nhưng khác bản chất

Giỏ độc lập gồm C giá 600.000đ và phí giao 20.000đ. Ba phương án độc lập:

- P: mã giảm trên C 60.000đ.
- Q: đổi 6.000 điểm, 1 điểm giảm 10đ trên C.
- R: dùng số dư 60.000đ để trả, không có giảm giá.

Khách trả toàn bộ C sau khi đã nhận hàng, phí giao không hoàn. Với Q, chính sách trả lại điểm đã đổi và hoàn tiền hàng cuối; với R, hoàn về số dư trước tối đa phần số dư đã trả, còn lại về ngân hàng. Không có điểm mới tích ở bài này.

Yêu cầu:

1. Tính nghĩa vụ và số ngân hàng phải trả của mỗi phương án.
2. Với P và Q, xác định tiền của C sau quyền lợi.
3. Tính tiền được hoàn và quyền được trả ở từng phương án.
4. Giải thích vì sao cùng trả ngân hàng một mức không đồng nghĩa cùng một khoản hoàn.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

P: C còn 540.000đ; cộng phí thành nghĩa vụ 560.000đ; ngân hàng trả 560.000đ. Trả C được hoàn 540.000đ; không tự trả thêm 60.000đ mã hoặc cấp lại mã khi bài chưa có chính sách cấp lại.

Q: C còn 540.000đ; nghĩa vụ và ngân hàng cùng 560.000đ. Trả C được hoàn 540.000đ và trả 6.000 điểm theo cơ chế đổi trực tiếp. Không hoàn thêm 60.000đ tiền thay cho phần điểm đã được trả lại.

R: C vẫn 600.000đ; nghĩa vụ 620.000đ; số dư trả 60.000đ, ngân hàng trả 560.000đ. Trả C có quyền hoàn 600.000đ: 60.000đ về số dư và 540.000đ về ngân hàng. Phần ngân hàng còn giữ là phí giao 20.000đ.

Cả ba có ngân hàng thu 560.000đ, nhưng R đã được trả tổng 620.000đ bằng hai nguồn, còn P/Q có nghĩa vụ sau giảm 560.000đ. Q còn có một giao dịch điểm cần đảo. Không dùng số thu ngân hàng làm giá trị hàng được trả.

</details>

### Bài 2. Tự lập sổ tiền, điểm và trả một phần

Giỏ độc lập có D hai đơn vị, mỗi đơn vị 250.000đ; E một đơn vị 300.000đ; phí giao 30.000đ. Mã M80 giảm 80.000đ chỉ vào D, chia đều hai đơn vị. Cho đổi điểm trực tiếp: 1 điểm = 10đ giảm; khách đổi 7.200 điểm, phân bổ số điểm theo tiền hàng sau mã. Giới hạn đổi là 20% tiền hàng sau mã. Khách có 10.000 điểm khả dụng và 200.000đ số dư phù hợp.

Quy tắc tích mới là phần nguyên 1 điểm/1.000đ tiền hàng cuối của từng đơn vị, không tính phí. Sau giao, điểm mới đã khả dụng. Trả một phần giữ nguyên phân bổ, trả điểm đổi theo món, thu hồi điểm mới của món. Hoàn tiền về số dư trước, tối đa phần số dư chưa hoàn. Phí giao không hoàn. Mã không cấp lại khi trả một phần.

Yêu cầu:

1. Kiểm tra trần đổi và lập tiền cuối của D-1, D-2, E-1.
2. Tính tổng nghĩa vụ, số dư và ngân hàng đã trả.
3. Tính điểm mới tích và điểm khả dụng sau giao.
4. Khi trả E-1, tính tiền hoàn từng nguồn, điểm đổi trả, điểm mới thu hồi và điểm khả dụng sau trả.
5. Nêu kết quả nếu yêu cầu trả E-1 được gửi lại.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Sau mã, mỗi D là 210.000đ; E là 300.000đ; tổng 720.000đ. Trần đổi 20% là 144.000đ. 7.200 điểm tạo giảm 72.000đ nên trong giới hạn và khả dụng.

Phân bổ điểm D-1/D-2/E-1 theo 210.000:210.000:300.000 được 2.100/2.100/3.000 điểm; tương ứng 21.000/21.000/30.000đ giảm. Tiền hàng cuối là 189.000đ, 189.000đ và 270.000đ; tổng 648.000đ.

Nghĩa vụ cộng phí là 678.000đ. Số dư trả 200.000đ, ngân hàng trả 478.000đ. Điểm mới tích là 189 + 189 + 270 = 648. Sau giao điểm khả dụng là 10.000 − 7.200 + 648 = 3.448.

Trả E-1: quyền hoàn 270.000đ, gồm 200.000đ số dư và 70.000đ ngân hàng; trả lại 3.000 điểm đổi, thu hồi 270 điểm tích. Khả dụng thành 3.448 + 3.000 − 270 = 6.178 điểm. Tiền giữ lại 678.000 − 270.000 = 408.000đ, bằng hai D 378.000đ cộng phí 30.000đ.

Gửi lại cùng hồ sơ E-1 không làm thay đổi thêm tiền, điểm, lượt mã hoặc số lượng trả. Nếu phần ngân hàng đang chờ, lần gửi lại chỉ phản ánh trạng thái của chính khoản đang xử lý, không tạo lần hoàn thứ hai.

</details>

### Bài 3. Hai checkout và một khoản tiền đến muộn

Ca độc lập: khách có 8.000 điểm, số dư 150.000đ và một lượt mã K. Một sản phẩm chỉ còn một đơn vị khả dụng. Checkout X yêu cầu giữ toàn bộ quyền để mua sản phẩm, nhưng hết hạn trước khi chốt. Hệ thống đã xác nhận giải phóng đúng điểm, số dư, lượt K và tồn của X.

Sau đó checkout Y được chấp nhận, dùng 5.000 điểm, trả bằng số dư 100.000đ và sử dụng lượt K. Y giữ đơn vị hàng cuối. Tiếp theo có hai sự kiện:

- Một thông báo lặp về việc giải phóng X.
- Một khoản ngân hàng 200.000đ thực sự mới đến, có liên kết ý định thanh toán của X; X chưa từng được ghi nhận thu khoản này.

Quy tắc ca này không tự nhận lại đơn hết hạn và không tự bán hàng khi không đủ tồn. Khoản tiền đến cho ý định đã thất bại phải được ghi nhận và hoàn về nguồn thu qua một hồ sơ xử lý riêng; không đổi thành số dư nếu khách chưa chọn.

Yêu cầu:

1. Tính quyền còn khả dụng sau khi Y dùng, giả định không có giao dịch khác hoặc hết hạn mới.
2. Thông báo giải phóng X lặp có được cộng thêm 8.000 điểm và 150.000đ không?
3. Khoản ngân hàng mới có làm X được quyền dùng lại K hoặc lấy hàng của Y không?
4. Nêu dữ kiện và kết quả cần có để xử lý khoản 200.000đ, kể cả khi thông báo thu hoặc hoàn bị gửi lại.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Sau Y, khách còn 3.000 điểm và 50.000đ số dư khả dụng; lượt K đã dùng, hàng cuối đã thuộc cam kết của Y. Thông báo giải phóng X lặp không tạo thêm điểm, số dư, lượt hay tồn.

Khoản 200.000đ là tiền thực nhận mới, khác một thông báo thu trùng. Phải ghi đúng khoản thu và trạng thái xử lý, nhưng không tự phục hồi đơn X, không lấy quyền hoặc hàng đang thuộc Y. Theo quy tắc đề bài, tạo quyền hoàn 200.000đ về nguồn ngân hàng của khoản đó; chưa được báo đã hoàn cho đến khi có kết quả thành công.

Cần liên kết khoản thu thực tế, ý định X đã hết hạn, lý do không nhận lại đơn, hồ sơ hoàn, số đang chờ/thành công và mã nhận diện các sự kiện. Thông báo thu trùng không tăng tiền đã thu; gửi lại yêu cầu hoàn không tạo hồ sơ mới cho cùng 200.000đ; kết quả hoàn thành công lặp chỉ được ghi một lần. Không ghi thêm số dư 200.000đ song song với khoản hoàn ngân hàng.

</details>

### Bài 4. Thiết kế hoàn nhiều nguồn khi hai người cùng xử lý

Giỏ độc lập có F hai đơn vị, mỗi đơn vị 200.000đ; G một đơn vị 300.000đ; phí giao 20.000đ. Mã M70 giảm đúng 70.000đ chỉ vào G khi tổng hàng trước giảm đạt 700.000đ. Điểm được đổi trực tiếp thành giảm, 1 điểm = 10đ, tối đa 15% tiền hàng sau mã. Khách có 8.000 điểm và yêu cầu đổi 6.300 điểm; phân bổ số điểm nguyên theo tỷ trọng tiền sau mã. Số dư đủ phạm vi là 150.000đ, dùng hết để trả; ngân hàng thu phần còn lại. Mỗi đơn vị hàng tích phần nguyên 1 điểm/1.000đ tiền hàng cuối, điểm mới đã khả dụng sau giao.

Chính sách trả giữ nguyên phân bổ, trả điểm đổi của món, thu hồi điểm tích của món tại mốc nhận trả được chấp nhận. Lô điểm hoàn được dùng ngay trong ca, không có giao dịch khác hoặc hết hạn. Hoàn tiền về số dư trước, tối đa số dư đã trả của đơn chưa được hoàn hoặc dành cho khoản hoàn khác; sau đó về ngân hàng. Phí không hoàn, mã không cấp lại khi trả một phần. Mỗi đơn vị hàng chỉ thuộc một hồ sơ trả được chấp nhận; mỗi tác động điểm và nguồn hoàn có định danh gắn hồ sơ.

Diễn biến: hai nhân viên cùng yêu cầu nhận trả **cùng F-1**, hồ sơ thắng có mã `R-F`; hệ thống đã hoàn số dư cho R-F nhưng khoản ngân hàng của R-F còn chờ. Sau đó nhận trả G-1 bằng hồ sơ mới `R-G`, trong khi khoản R-F chưa có kết quả cuối. Cuối cùng các khoản ngân hàng thành công và một thông báo thành công cũ bị gửi lại.

Yêu cầu:

1. Kiểm tra quyền đổi và lập bảng tiền, điểm đổi, điểm mới của F-1/F-2/G-1; tính nghĩa vụ và hai nguồn đã trả.
2. Tính điểm sau giao, sau chấp nhận trả F-1 và sau chấp nhận trả G-1.
3. Lập sổ hoàn của R-F/R-G, phân biệt quyền duyệt, nguồn thành công, nguồn còn chờ và tiền ròng cuối cùng.
4. Viết ít nhất bốn Given–When–Then để chặn hai hồ sơ cùng nhận F-1, hoàn lại số dư đã hết hạn mức, nhân tác động điểm và ghi lặp kết quả ngân hàng.
5. Chỉ ra các liên kết tối thiểu cần lưu để vận hành giải thích vì sao G-1 không được hoàn về số dư dù tài khoản đang hiển thị có số dư sau R-F.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. Tổng hàng 700.000đ đạt ngưỡng M70. Sau mã F-1/F-2/G-1 là 200.000/200.000/230.000đ, tổng 630.000đ. Trần điểm đổi tương ứng 94.500đ, tức tối đa 9.450 điểm theo trần tiền; khả dụng chỉ 8.000 điểm nhưng yêu cầu 6.300 vẫn hợp lệ. Phân bổ theo 200:200:230 cho 6.300 điểm cho kết quả đúng 2.000/2.000/2.300 điểm, giảm 20.000/20.000/23.000đ. Tiền cuối là 180.000/180.000/207.000đ, tổng hàng 567.000đ; cộng phí thành 587.000đ. Số dư trả 150.000đ, ngân hàng 437.000đ. Điểm mới từng đơn vị là 180/180/207, tổng 567.
2. Sau giao: 8.000 − 6.300 + 567 = 2.267 điểm. Sau R-F được chấp nhận: 2.267 + 2.000 − 180 = 4.087 điểm. Sau R-G: 4.087 + 2.300 − 207 = 6.180 điểm. Hai yêu cầu cho F-1 không tạo hai lần +2.000/−180; thử lại tiền cũng không lặp tác động điểm đã thành công.
3. R-F có quyền hoàn 180.000đ: 150.000đ số dư đã thành công, 30.000đ ngân hàng đang chờ. R-G có quyền hoàn 207.000đ: hoàn ngân hàng toàn bộ vì hạn mức số dư gốc đã dùng hết ở R-F. Nếu cả hai khoản ngân hàng đang xử lý thì tổng hoàn chờ 237.000đ; hoàn thành công hiện tại 150.000đ; quyền hoàn tổng 387.000đ. Khi ngân hàng xác nhận đủ, tổng hoàn thành công 387.000đ, còn chờ 0đ, ngân hàng đã hoàn 237.000đ không vượt 437.000đ đã thu. Tiền ròng 587.000 − 387.000 = 200.000đ, bằng F-2 180.000đ + phí 20.000đ. Trong trạng thái còn chờ, không gọi 200.000đ là tiền ròng đã quyết toán xong.
4. Các tiêu chí mẫu:
   - **Given** F-1 chưa trả, **When** hai nhân viên đồng thời đề nghị nhận trả cùng đơn vị, **Then** chỉ một hồ sơ có quyền nhận F-1 và quyền hoàn 180.000đ; hồ sơ còn lại trả kết quả đã có hoặc xung đột, không tạo nghĩa vụ thứ hai.
   - **Given** 150.000đ số dư gốc của đơn đã hoàn ở R-F, **When** duyệt R-G, **Then** toàn bộ 207.000đ về ngân hàng theo nguồn gốc đơn, không dùng số dư khả dụng hiện tại làm hạn mức hoàn lần nữa.
   - **Given** R-F đã trả 2.000 điểm đổi và thu hồi 180 điểm mới, **When** khoản 30.000đ còn chờ bị xem/thử lại, **Then** điểm không thay đổi thêm; khoản thử lại vẫn thuộc R-F.
   - **Given** ngân hàng đã xác nhận cả 30.000đ và 207.000đ, **When** kết quả thành công của R-F đến lại, **Then** ngân hàng đã hoàn vẫn 237.000đ, tổng hoàn vẫn 387.000đ và điểm vẫn 6.180.
5. Cần gắn đơn vị F-1/G-1 với hồ sơ, bản giá/mã, phân bổ điểm đổi và điểm tích; gắn từng nguồn đã trả với hạn mức đã hoàn/đang dành; nối từng lệnh hoàn, kết quả và thao tác điểm về hồ sơ. Tài khoản có 150.000đ sau R-F là quyền có thể dùng cho giao dịch mới, không khôi phục hạn mức số dư từng trả cho đơn cũ. Mã M70 giữ trạng thái đã dùng theo chính sách trả một phần; không tạo một khoản hoàn tiền 70.000đ riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã giảm có mệnh giá 100.000đ không tự tương đương số dư mua hàng 100.000đ?
2. Nếu cùng 1.000 điểm đã được chuyển thành số dư, điều gì sai khi checkout vẫn ghi thêm giảm do đổi trực tiếp chính 1.000 điểm đó?
3. Hai nguồn thanh toán đã trả đủ có cho phép bỏ bảng tiền từng đơn vị khi thiết kế trả một phần không? Vì sao?
4. Tại sao hoàn điểm đã đổi và thu hồi điểm đã tích không được gộp thành một tác động không có nguồn?
5. Số dư tài khoản tăng sau một lần hoàn có làm tăng hạn mức hoàn về số dư của chính đơn cũ không?
6. Một khoản ngân hàng thực nhận sau hết hạn checkout khác thông báo lặp của khoản thu đã biết ở điểm nào, và có tự phục hồi quyền mua không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Mã là yêu cầu áp một quy tắc với điều kiện và lượt, không phải nguồn đã trả. Số dư trả cho nghĩa vụ đã tính; cùng mệnh giá không cho cùng nền tiền hàng, quyền hoàn hoặc hạn sử dụng.
2. Một quyền gốc bị hưởng hai lần: giao dịch chuyển đã tiêu điểm và tạo nguồn trả, nên tiếp tục giảm trực tiếp bằng cùng điểm sẽ hạ cả nghĩa vụ lẫn nguồn cần trả sai thêm một lần. Phải chọn đúng đường đã thực hiện và truy vết giao dịch chuyển.
3. Không. Nguồn trả giải thích tổng nghĩa vụ đã được thanh toán; bảng phân bổ mới xác định tiền cuối và điểm của từng món. Khi trả một phần phải biết đúng món đã hưởng lớp giảm nào, không chỉ biết ngân hàng thu tổng bao nhiêu.
4. Hai tác động đảo hai giao dịch khác nhau và có thể khác lô, hạn hoặc trạng thái khả dụng. Lưu nguồn riêng giúp xử lý trường hợp điểm tích đã tiêu mà vẫn giải thích đúng phần điểm cũ cần trả, không tự quy thành tiền khấu trừ.
5. Không. Hạn mức hoàn của đơn dựa trên nguồn thực sự đã trả trừ phần hoàn thành công và phần đang dành cho hoàn chờ. Số dư tài khoản là khả năng dùng cho giao dịch tiếp theo; không được lấy nó để hoàn lặp đơn cũ.
6. Tiền thực nhận mới phải được ghi nhận và xử lý một lần theo chính sách cho checkout thất bại; thông báo trùng không thêm thu. Cả hai đều không tự làm quyền hoặc tồn đã giải phóng trở lại, nhất là khi một giao dịch khác đã sử dụng chúng.

</details>

## Checklist nghiệm thu

- [ ] Phân loại rõ mỗi quyền làm giảm giá hay trả cho nghĩa vụ; một lần chuyển điểm không bị đổi trực tiếp thêm lần nữa.
- [ ] Lưu tỷ lệ điểm, lô nguồn, hạn và mốc dùng của giao dịch; sửa chương trình không làm thay đổi đơn cũ.
- [ ] Xác nhận nền xét ngưỡng mã, trần đổi điểm, phạm vi nguồn số dư và chính sách cộng hưởng trước khi chốt tiền.
- [ ] Tổng giảm mã và điểm khớp từng đơn vị; số điểm nguyên, phần dư ổn định và tiền dòng không âm.
- [ ] Tổng hai nguồn đã trả khớp nghĩa vụ sau giảm cộng phí; không trừ số dư thêm khỏi tiền hàng hoặc nền tích ngoài chính sách.
- [ ] Giữ, dùng, giải phóng điểm/số dư/lượt mã có chủ sở hữu; hai checkout không cùng tiêu quá quyền còn có.
- [ ] Khi thiếu món cuối sau giữ quyền, chỉ giải phóng đúng phần đang giữ của checkout thất bại và không nhận đơn theo giỏ cũ.
- [ ] Cùng ý định đặt hoặc hồ sơ trả được gửi lại không tạo thêm đơn, tác động điểm, lượt mã hoặc tiền thu/hoàn.
- [ ] Trả một phần tách quyền hoàn tiền, điểm đổi trả lại, điểm tích thu hồi và lượt mã; mỗi tác động có kết quả riêng.
- [ ] Hạn mức hoàn mỗi nguồn trừ cả phần thành công lẫn phần đang dành; hai hồ sơ không cùng nhận một đơn vị hàng trả.
- [ ] Khoản hoàn chờ/thất bại chưa chắc chắn không được báo thành công hoặc tạo thêm nguồn hoàn; kết quả muộn không ghi đè trạng thái cuối sai.
- [ ] Đối chiếu ít nhất hai lần trả nối tiếp và một khoản thu thực nhận muộn; giải thích được tiền ròng, điểm, mã và nguồn hoàn theo lịch sử.

## Ghi nhớ

Điều cần giữ sau cùng là một đường giải thích liền mạch: **giá hàng được giảm bởi quy tắc nào; quyền nào được tiêu dùng; nghĩa vụ được trả từ nguồn nào; và khi đảo một phần, từng tiền hoặc quyền quay về đâu**. Khi bốn câu trả lời này còn bị gộp vào một nhãn “ưu đãi”, đặc tả chưa đủ chắc để xử lý checkout đồng thời, gửi lại yêu cầu và hoàn từng phần.

## Tài liệu tham khảo

1. [Shopify Help Center — Store credit](https://help.shopify.com/en/manual/customers/store-credit). Tra cứu số dư như phương thức thanh toán, lịch sử, hạn và hoàn về số dư; không suy nguồn trả là khoản giảm giá.
2. [Adobe Commerce — Reward and loyalty programs](https://experienceleague.adobe.com/en/docs/commerce-admin/marketing/merchandising/reward-points/rewards-loyalty). Tra cứu tỷ lệ đổi, hết hạn, hoàn điểm đã dùng và thu hồi điểm tích; cách xử lý của sản phẩm có thể khác giả định đổi điểm trực tiếp của bài.
3. [Shopify Help Center — Discount types](https://help.shopify.com/en/manual/discounts/discount-types). Tra cứu các loại giảm theo sản phẩm, đơn hoặc phí và điều kiện áp dụng, để phân biệt quy tắc ưu đãi với nguồn thanh toán.

Các tài liệu trên dùng để đối chiếu khái niệm và lựa chọn đặc tả của từng nền tảng, không biến chính sách riêng của Shopify hoặc Adobe thành quy tắc mặc định cho mọi cửa hàng. Các ngưỡng, tỷ lệ, mốc dùng và thứ tự hoàn trong bài vẫn theo bộ giả định đã công bố.
