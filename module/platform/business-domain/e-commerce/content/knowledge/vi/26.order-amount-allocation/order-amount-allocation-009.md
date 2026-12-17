# Phân biệt số tiền của khách với khoản nhà bán hoặc nền tảng tài trợ

> **Trọng tâm bài học:** Phân biệt giá khách phải trả, nguồn khách đã đáp ứng và khoản nhà bán hoặc nền tảng chịu cho cùng từng phần đơn hàng. **Nguyên tắc cốt lõi:** Tiền bù và số chuyển ròng không phải lượt khách trả thêm; hủy hoặc trả một phần phải giải quyết đúng quyền khách, đúng nguồn và riêng tiến độ đối soát giữa các bên.

## Mục tiêu học tập

- Phân loại giảm giá, nguồn thanh toán, khoản bù tài trợ và quyền thưởng sau mua theo hợp đồng của từng chương trình.
- Tính giá thực trả từng đơn vị cùng phần nhà bán và nền tảng chịu từ phân bổ đã chấp nhận.
- Đối chiếu tiền nguồn khách, quyền hoàn theo nguồn và số chuyển ròng nhà bán mà không đếm cùng giá trị hai lần.
- Thiết kế điều chỉnh sau hủy hoặc trả một phần khi hoàn khách, thu hồi tài trợ và điều chỉnh phí có tiến độ khác nhau.
- Viết tiêu chí nghiệm thu cho nguồn chưa rõ, chứng từ lặp, hai khoản thu thật và quyền của người giữ sản phẩm cuối.

## 1. Một đơn có nhiều bên chịu chi phí nhưng khách không trả nhiều lần

Khách mua một đơn hàng có giá trước ưu đãi 1.000.000 đồng, được nhà bán giảm 60.000 và nền tảng hỗ trợ thêm 100.000. Khách trả 840.000 tiền hàng. Sau đó nền tảng chuyển 100.000 hỗ trợ cho nhà bán. Nếu hệ thống coi lần chuyển này là khách thanh toán thêm, đơn sẽ có một khoản thu thừa giả. Nếu lấy tiền nhà bán thực nhận sau phí để tính quyền hoàn, khách lại có thể nhận thiếu số mình đã trả.

Vấn đề không nằm ở phép cộng. Vấn đề là ba số tiền có cùng đơn vị nhưng trả lời ba câu hỏi khác nhau:

- **Giá khách có nghĩa vụ trả:** sau khi áp dụng đúng giá, ưu đãi và phí đã chấp nhận, khách phải đáp ứng bao nhiêu cho từng phần đơn?
- **Nguồn thực sự đáp ứng nghĩa vụ:** khách đã trả bằng số dư, thẻ hoặc thu hộ bao nhiêu; nguồn nào đã xác nhận, nguồn nào mới đang chờ?
- **Bên chịu chi phí và đối soát:** nhà bán chấp nhận bớt phần nào, nền tảng cam kết bù phần nào, phí hoặc khoản điều chỉnh nào làm thay đổi tiền chuyển cho nhà bán?

Bài học tập trung vào việc phân biệt và nối các câu trả lời này đến từng dòng, từng đơn vị hàng. Các chính sách và con số đều là dữ kiện học tập được công bố cho từng ca, không phải quy định pháp lý, kế toán hay cam kết của một nền tảng cụ thể. Cách ghi nhận kế toán, thuế và thời điểm xuất chứng từ cần được xác định ở phạm vi triển khai thực tế; không suy chúng từ tên trường trong ví dụ.

## 2. Tách năm lớp giá trị trước khi lập báo cáo “đã trả”

### 2.1. Giá trị đơn và số phải trả của khách

Giá trước ưu đãi là căn cứ để giải thích cách hình thành giá, không tự là một khoản phải thu hiện hành. Giá phải trả là kết quả của chính sách đã chấp nhận: dòng nào tham gia ưu đãi, khoản nào được giảm, phí nào còn hiệu lực và quy tắc làm tròn nào được dùng.

Một mức giảm do nền tảng tài trợ có thể làm giảm số khách phải trả mà nhà bán vẫn được nền tảng bù phần tương ứng. Điều đó không làm mức giảm biến thành một khoản khách đã trả. Đơn có thể vừa đúng giá sau giảm đối với khách, vừa có một khoản phải đối soát giữa hai doanh nghiệp.

### 2.2. Nguồn thanh toán của khách

Một nguồn thanh toán đáp ứng nghĩa vụ sau khi có bằng chứng phù hợp. Cần phân biệt tiền đã thu, số dư đã sử dụng, tiền giữ hạn mức và nguồn mới dự kiến. Tên “ví”, “điểm” hoặc “số dư” trên màn hình không tự chứng minh đây là tiền của khách, khoản giảm hay hỗ trợ có điều kiện.

Nếu một số dư trong ca là giá trị khách đã nạp và được phép dùng thanh toán, việc trừ số dư ấy là một nguồn đáp ứng nghĩa vụ theo hợp đồng nguồn. Nếu cùng nhãn màn hình lại bao gồm điểm quảng bá chỉ được dùng như mã giảm, phần đó phải đi theo chính sách ưu đãi, không bị cộng lần nữa như tiền đã thu. Cần xác định bản chất trước khi tính.

### 2.3. Khoản tài trợ và quyền được bù

Khoản tài trợ trả lời ai chịu phần lợi ích đã cấp cho khách. Nó có thể là:

- Nhà bán tự giảm giá bán và không có khoản tiền bên ngoài bù lại.
- Nền tảng giảm số khách phải trả, sau đó bù cho nhà bán theo điều kiện chương trình.
- Hai bên cùng tài trợ một chương trình, mỗi bên chịu một phần được phân bổ rõ.
- Một bên cấp quyền lợi sau mua cho khách, không làm giảm giá phải trả lúc đặt đơn.

Quyền được nền tảng bù có thể còn phụ thuộc điều kiện hoàn tất, thời hạn kiểm tra hoặc việc hủy/trả. “Đã tính hỗ trợ” chưa đồng nghĩa “đã chuyển tiền hỗ trợ”. Ngược lại, tiền hỗ trợ đã chuyển không chứng minh khách đã trả đủ.

### 2.4. Phí và tiền chuyển cho nhà bán

Số chuyển ròng có thể bao gồm tiền thu hộ từ khách, hỗ trợ được bù, phí nền tảng, phí vận chuyển hoặc điều chỉnh của kỳ trước. Đây không phải một ảnh chụp trực tiếp của tiền khách đã trả cho một đơn.

Không được dùng một khoản chuyển ròng thiếu để tự sinh nợ khách. Cũng không được cộng toàn bộ một lô quyết toán vào số đã thanh toán của đơn đang mở. Cần xác định phạm vi đơn, kỳ, loại cấu phần và tham chiếu nguồn.

### 2.5. Quyền hoàn và dòng tiền thực hiện hoàn

Quyền khách nhận lại tiền xuất phát từ điều chỉnh hợp lệ của đơn và các nguồn đã đáp ứng, không phải từ số nhà bán muốn giữ sau phí. Khi hoàn cần biết đúng phần lượng, giá thực trả đã chốt, chính sách phí, nguồn trả ban đầu và tiến độ các lần thực hiện trước.

Điều chỉnh khoản tài trợ giữa nhà bán và nền tảng là công việc khác. Hai công việc liên quan cùng một đơn vị hàng nhưng không nhất thiết có cùng người nhận, cùng số tiền hoặc cùng thời điểm hoàn tất.

## 3. Dùng cùng một từ “tài trợ” vẫn có thể là các mô hình khác nhau

| Mô hình đã được chốt trong hợp đồng ca | Tác động đến nghĩa vụ khách | Điều cần theo dõi ngoài nguồn khách trả | Không được tự suy |
|---|---|---|---|
| Nhà bán giảm trực tiếp | Giảm giá phải trả của dòng tham gia | Phần giảm nhà bán chịu, không có khoản bù bên ngoài trong mô hình này | Nhà bán đã trả tiền mặt cho khách đúng bằng khoản giảm |
| Nền tảng cấp mã giảm và bù nhà bán | Giảm số khách phải trả | Quyền được bù, điều kiện đủ, số đã chuyển và điều chỉnh tài trợ | Khách đã trả cả số giảm vì nền tảng sẽ chuyển tiền |
| Đồng tài trợ | Giảm theo tổng lợi ích được chấp nhận | Thành phần nhà bán chịu và nền tảng chịu đến từng dòng | Toàn bộ mã do bên phát hành mã chịu |
| Số dư khách đã nạp hoặc được hoàn hợp lệ từ lần trước | Không tự giảm giá hàng; dùng để đáp ứng giá sau ưu đãi | Nguồn gốc số dư, lần sử dụng và quyền phục hồi | Mọi số dư đều là mã giảm hoặc mọi số dư đều đổi ra tiền mặt được |
| Điểm dùng như ưu đãi giảm giá | Giảm theo chính sách chương trình | Số điểm tiêu dùng, giá trị quy đổi và điều kiện khôi phục | Có một khoản thu tiền bằng giá trị điểm |
| Hoàn thưởng sau mua | Không giảm số phải trả ban đầu nếu chính sách nói vậy | Quyền thưởng, điều kiện phát sinh và điều chỉnh sau hủy/trả | Được trừ ngay phần thưởng dự kiến khỏi số cần thu |
| Bên thứ ba trả thay một phần nghĩa vụ | Phụ thuộc thỏa thuận về người trả và nghĩa vụ được đáp ứng | Khoản thanh toán trả thay có bằng chứng và quan hệ với đơn | Mọi khoản bên thứ ba chuyển đều là tài trợ giảm giá |

BA cần chọn mô hình thật của chương trình đang triển khai. Không ép tất cả chương trình vào một công thức chỉ vì đều hiển thị ở ô “tiết kiệm”. Đặc tả cần chỉ rõ mô hình nào áp dụng, mô hình nào không nằm trong phạm vi và dữ kiện nào còn phải xác minh.

Một mã có mệnh giá quảng cáo 100.000 cũng chưa chứng minh khách được giảm 100.000 hoặc nền tảng chịu đủ 100.000. Có thể tồn tại trần, giới hạn dòng, mức đồng tài trợ hoặc phần không đủ điều kiện. Phải dùng **số thực tế đã áp dụng và được chấp nhận**, không dùng mệnh giá để tự ghi tiền.

## 4. Hợp đồng phân tích cần chốt ở cấp chương trình và cấp đơn

### 4.1. Trước khi thiết kế phép tính

Mỗi khoản lợi ích cần trả lời tối thiểu các câu hỏi sau:

1. Lợi ích làm giảm nghĩa vụ hiện tại hay chỉ phát sinh sau mua?
2. Những dòng, phần lượng hoặc phí nào nhận lợi ích; những phần nào bị loại?
3. Số thực tế áp dụng được xác định trước hay sau ưu đãi khác?
4. Ai chịu khoản giảm, theo tỷ lệ hay theo số cố định; có giới hạn theo bên không?
5. Nếu nền tảng bù cho nhà bán, sự kiện nào làm phát sinh quyền được bù?
6. Quyền bù và số đã chuyển có được tách riêng không?
7. Hủy hoặc trả một phần giữ giá của phần còn lại hay tính lại theo quy tắc đã công bố?
8. Từng thành phần tài trợ bị điều chỉnh theo đơn vị hàng hay theo điều kiện khác?
9. Quyền hoàn của khách trả về nguồn nào; nguồn có giới hạn hoặc trạng thái riêng gì?
10. Khi khoản bù hoặc phí còn tranh chấp, có ảnh hưởng gì đến tiến độ giải quyết cho khách theo chính sách được phép?

Nếu chưa chốt được, ghi rõ khoảng trống. Không giải quyết bằng cách trừ chênh lệch vào tiền khách được hoàn hoặc yêu cầu khách trả thêm. Một câu “tài trợ theo chính sách nền tảng” không đủ nếu nhóm kiểm thử không biết chính sách nào, phiên nào và kết quả nào phải quan sát.

### 4.2. Tại thời điểm khách chấp nhận

Ảnh chụp cần giữ được giá gốc, từng khoản giảm thực tế, bên tài trợ, phân bổ đến phần lượng, phí và tổng khách phải trả. Thay đổi danh mục hoặc tỷ lệ tài trợ ngày hôm sau không được tự viết lại đơn cũ.

Danh tính yêu cầu chấp nhận, lần sử dụng ưu đãi và khoản thu là ba danh tính khác nhau. Cùng yêu cầu được gửi lại phải trả cùng kết quả đã chấp nhận; không tiêu mã lần hai. Một thông báo thu lặp không tạo khoản thu mới. Hai khoản thu thật lại phải được ghi đủ, dù chỉ có một lần hưởng ưu đãi và một nhu cầu hàng.

### 4.3. Luồng phân biệt giá, nguồn khách và tài trợ

```mermaid
flowchart TD
    A["Đọc phiên đơn và hợp đồng của từng lợi ích"] --> B{"Lợi ích có giảm nghĩa vụ hiện tại?"}
    B -->|Có| C["Chốt số thực áp và bên chịu đến từng phần lượng"]
    B -->|Không| D["Giữ nguồn đáp ứng hoặc quyền sau mua theo bản chất"]
    C --> E["Tính giá khách phải trả và giữ ảnh chụp đã chấp nhận"]
    D --> E
    E --> F["Xác minh từng nguồn khách; giữ khoản chưa rõ riêng"]
    F --> G{"Đã đáp ứng đủ nghĩa vụ khách?"}
    G -->|Chưa| H["Đối chiếu nguồn; tiền bù không tự bù thiếu hoặc mở giao"]
    G -->|Đủ| I["Kiểm quyền hàng hiện hành trước thực hiện"]
    C --> J["Theo dõi quyền được bù, số đã chuyển và phí riêng"]
    J --> K["Đối chiếu số chuyển nhà bán; không tăng tiền khách trả"]
    I --> L{"Có hủy hoặc trả phần lượng được chấp nhận?"}
    L -->|Chưa| M["Giữ kết quả hiện hành; tiếp tục việc chưa kết thúc"]
    L -->|Có| N["Chốt quyền khách từ giá thực trả và nguồn gốc"]
    N --> O["Giải quyết theo từng nguồn; tra lần hoàn còn chưa rõ"]
    L -->|Có| P["Tính điều chỉnh tài trợ và phí theo hợp đồng riêng"]
    O --> Q["Đối chiếu từng sổ và từng người nhận trước khi đóng"]
    P --> Q
    K --> Q
    H --> M
```

Sơ đồ mô tả hợp đồng kết quả, không quy định công nghệ xử lý. Nhánh J có thể còn chờ khi F đã chứng minh khách trả đủ; điều đó không sinh khoản khách phải trả thêm. Hai nhánh O và P cùng liên quan một phần lượng nhưng không thay kết quả cho nhau: hoàn khách xong không chứng minh đã thu hồi tài trợ, còn điều chỉnh tài trợ xong không chứng minh khách đã nhận tiền. Mỗi tác động phải nhận diện riêng; bản gửi lại tiếp tục đúng phần còn thiếu, không chạy lại mọi sổ.

## 5. Bộ số liệu mẫu: một giá khách trả và hai bên chịu ưu đãi

Cửa hàng Mây bán đơn `MAY-TT-009`. Mọi số tiền trong ca dùng VND. Giá hàng trong bảng là số dùng cho bài học; không phân tích thuế riêng. Hai chương trình cùng được phép áp dụng, với tổng và phân bổ đã được chốt như sau:

- `SELLER60`: nhà bán chịu 60.000, không có bên khác chuyển bù khoản này.
- `PLATFORM100`: nền tảng chịu 100.000 và bù cho nhà bán nếu phần hàng tương ứng được thực hiện hợp lệ.
- Cả hai chương trình phân bổ theo tỷ trọng giá hàng trước hai khoản giảm: dòng trà 60%, dòng bình 40%.
- Phí giao 30.000 không nhận hai khoản giảm. Trong nhánh vẫn giao một phần, phí được giữ nguyên; hủy toàn bộ trước giao thì bỏ toàn bộ phí.
- Sau chấp nhận đơn, hủy hoặc trả một phần giữ nguyên giá đơn vị gốc và không tính lại ngưỡng ưu đãi.

| Thành phần | Lượng | Giá trước giảm | Nhà bán chịu | Nền tảng chịu | Khách phải trả |
|---|---:|---:|---:|---:|---:|
| L1: trà, 300.000/hộp | 2 | 600.000 | 36.000 | 60.000 | 504.000 |
| L2: bình | 1 | 400.000 | 24.000 | 40.000 | 336.000 |
| Phí giao | Toàn đơn | 30.000 | 0 | 0 | 30.000 |
| Tổng | 3 đơn vị hàng | **1.030.000** | **60.000** | **100.000** | **870.000** |

Mỗi hộp trà có cùng bộ giá trị: gốc 300.000, nhà bán chịu 18.000, nền tảng chịu 30.000, khách trả 252.000. Phần lượng đã được xử lý phải có danh tính hoặc quan hệ ổn định để không dùng lại giá của cùng hộp trà khi khách gửi lại yêu cầu.

Đối chiếu hai cách nhìn:

```text
Cửa khách:    1.030.000 − 60.000 − 100.000 = 870.000 phải đáp ứng.
Cửa nhà bán:    870.000 từ khách + 100.000 được nền tảng bù = 970.000 trước phí.
```

970.000 gồm 940.000 của hàng sau phần nhà bán tự chịu và 30.000 phí giao. 60.000 là phần giá nhà bán đã nhường, **không phải một dòng tiền mới** để cộng vào 970.000 hoặc trừ lần nữa khỏi 870.000. Chương trình có thể đặt tên khác nhưng không được đổi bản chất đã chốt của ca.

## 6. Nguồn khách trả phải nối riêng đến từng phần giá trị

Trong ca, khách dùng hai nguồn được xác định rõ:

- `BAL-1`: 174.000 từ số dư khách đã nạp, có chứng cứ sử dụng thành công. Đây không phải điểm quảng bá.
- `CARD-1`: 696.000 đã thu thành công bằng thẻ.

Chính sách nguồn phân bổ 20%/80% cho từng phần giá trị đã chốt. Kết quả đều nguyên đồng nên không có phần dư trong ca này.

| Phần giá trị | Khách phải trả | BAL-1, 20% | CARD-1, 80% | Tài trợ nền tảng theo phần hàng |
|---|---:|---:|---:|---:|
| Hộp trà thứ nhất | 252.000 | 50.400 | 201.600 | 30.000 |
| Hộp trà thứ hai | 252.000 | 50.400 | 201.600 | 30.000 |
| Bình | 336.000 | 67.200 | 268.800 | 40.000 |
| Phí giao | 30.000 | 6.000 | 24.000 | 0 |
| Tổng | **870.000** | **174.000** | **696.000** | **100.000** |

Cột tài trợ cuối không tham gia tổng hai nguồn khách trả. Nó giải thích một quan hệ khác với cùng phần hàng. Nếu cộng 100.000 vào tổng khách trả, sẽ có 970.000 và sinh tiền thừa giả 100.000. Nếu coi BAL-1 là mã giảm rồi vẫn cộng 174.000 như nguồn, sẽ vừa bớt nghĩa vụ vừa ghi đáp ứng cùng một giá trị.

Phải tách **dự kiến dùng** khỏi **đã dùng**. Nếu BAL-1 mới giữ số dư hoặc CARD-1 đang chưa rõ, bảng có thể là kế hoạch nhưng chưa được dùng như chứng cứ đủ tiền. Tiền nền tảng sẽ bù cũng không lấp vào phần nguồn khách còn thiếu theo mô hình này.

Với ca phát sinh lẻ đồng, cần quy tắc phân bổ bảo toàn cả tổng nguồn và tổng giá trị từng đơn vị. Không chia độc lập rồi sửa một dòng tùy tiện. Danh tính phần lượng và thứ tự xử lý phần dư phải ổn định khi tách kiện, sắp xếp màn hình hoặc gửi lại yêu cầu.

## 7. Đối soát với nhà bán không phải lượt thanh toán thứ ba của khách

Để nhìn rõ chênh lệch, ca giả định thêm một cơ chế đối soát đơn giản:

- Tất cả nguồn khách trả và hỗ trợ đủ điều kiện được tập hợp để đối soát cho nhà bán.
- Phí nền tảng bằng 5% của giá hàng sau `SELLER60` nhưng trước `PLATFORM100`.
- Không tính phí trên 30.000 phí giao. Chưa xét phí ngân hàng, thuế của phí hoặc khoản khác kỳ.
- Nếu hoàn một phần hàng, phí tương ứng được điều chỉnh theo đúng phần giá trị này. Đây là chính sách học tập riêng của ca.

Cơ sở phí gốc là `1.000.000 − 60.000 = 940.000`; phí là 47.000. Số chuyển ròng cho nhà bán khi đơn đủ điều kiện đối soát:

| Cấu phần của đúng đơn | Tác động vào số chuyển | Có làm tăng tiền khách đã trả không? |
|---|---:|---|
| BAL-1 và CARD-1 đã xác nhận | +870.000 | Đã được tính một lần từ từng nguồn, không tính lại khi chuyển |
| Bù PLATFORM100 đủ điều kiện | +100.000 | Không, đây là phần nền tảng chịu |
| Phí nền tảng theo ca | −47.000 | Không, đây là chi phí/đối soát phía nhà bán |
| Chuyển ròng theo ca | **923.000** | Không phải số phải thu hoặc số khách đã trả |

923.000 vẫn bao gồm phần phí giao 30.000. Khoản cửa hàng phải thanh toán cho đơn vị vận chuyển là một quan hệ khác, không tự được trừ vào số đã trả của khách. Ví dụ không dùng 923.000 làm doanh thu kế toán hoặc lợi nhuận; nó chỉ là số chuyển ròng theo công thức đối soát đã nêu.

Nếu nền tảng mới công nhận quyền bù mà chưa chuyển 100.000, cần nhìn thấy **quyền phải đối soát** và **kết quả chuyển tiền** riêng. Đơn khách có thể đã trả đủ 870.000 trong khi nhà bán vẫn chưa nhận đủ khoản bù. Người hỗ trợ không được đổi đơn thành thiếu 100.000 rồi mời khách trả tiếp.

Một khoản chuyển ngân hàng có thể gộp nhiều đơn. Chỉ phần được xác định bằng chứng từ của `MAY-TT-009` mới giải thích được ca này. Không lấy một chênh lệch tổng kỳ để tùy ý gán cho một dòng hàng hoặc một khách.

## 8. Hủy hoặc trả một đơn vị: hai luồng điều chỉnh liên quan nhưng khác người nhận

Khách được chấp nhận trả một hộp trà sau giao. Chính sách ca giữ ưu đãi của phần còn lại, không hoàn phí giao; hàng trả có quy trình nhận và kiểm chất lượng độc lập. Khoản thu và số dư đã dùng đều đã được xác nhận đủ.

### 8.1. Quyền của khách

Một hộp trà có giá thực trả 252.000. Quyền được giải quyết bằng phục hồi BAL-1 50.400 và hoàn CARD-1 201.600 theo nguồn đã gán. Không hoàn 300.000 giá gốc; cũng không hoàn 282.000 là giá trước phần nền tảng tài trợ.

Nếu phục hồi số dư đã thành công nhưng hoàn thẻ còn chờ, khách mới được giải quyết 50.400 và còn 201.600. Không báo đã hoàn đủ 252.000; không mở một lần hoàn thẻ khác độc lập vì hết thời gian chờ. Từng lần thực hiện có danh tính riêng nhưng cùng thuộc một quyền trả của hộp trà đã chấp nhận.

### 8.2. Điều chỉnh phía tài trợ và phí

Nền tảng điều chỉnh 30.000 đã tài trợ cho hộp trà đó. Phần nhà bán tự chịu 18.000 được giữ trong lịch sử giá của đơn vị bị trả; nó không trở thành một khoản tiền mặt khác phải trả khách.

Phí tương ứng hộp trà là `5% × (300.000 − 18.000) = 14.100`. Theo giả định phí của ca, nhà bán được điều chỉnh lại 14.100. Số giảm ròng của khoản chuyển cho nhà bán khi các điều chỉnh đều được ghi nhận:

```text
Trả lại cho khách theo nguồn:          252.000
Thu hồi phần nền tảng đã bù:            30.000
Trừ phần phí được điều chỉnh lại:      −14.100
Giảm ròng số chuyển cho nhà bán:        267.900
```

267.900 **không phải** tiền khách được hoàn. Nó là tác động ròng của nhiều quan hệ đối soát. Việc một cấu phần hoàn tài trợ còn chờ không được giả thành khoản khách còn nợ hoặc làm mất quyền trả đã công nhận; tiến độ theo dõi từng bên phải rõ.

### 8.3. Đối chiếu sau khi xử lý xong

| Đại lượng hiện hành | Cách giải thích | Kết quả |
|---|---|---:|
| Giá hàng gốc còn thực hiện | Một trà và một bình | 700.000 |
| Phần nhà bán chịu của hàng còn lại | 18.000 + 24.000 | 42.000 |
| Phần nền tảng chịu còn lại | 30.000 + 40.000 | 70.000 |
| Giá hàng khách giữ | 700.000 − 42.000 − 70.000 | 588.000 |
| Phí giao còn hiệu lực | Không hoàn theo nhánh | 30.000 |
| Giá trị khách chịu hợp lệ | 588.000 + 30.000 | **618.000** |
| Phí nền tảng hiện hành | 5% × (700.000 − 42.000) | 32.900 |
| Số chuyển ròng nhà bán theo ca | 618.000 + 70.000 − 32.900 | **655.100** |

Kiểm từ lịch sử: khách đã đáp ứng 870.000, được trả lại 252.000, còn 618.000. Số chuyển ròng của nhà bán là `923.000 − 267.900 = 655.100`. Hai kết quả cùng đúng nhưng không phải cùng một đối tượng. Không chọn số nhỏ hơn để giảm quyền khách hoặc số lớn hơn để báo khách bị thu thừa.

## 9. Ví dụ hoàn chỉnh: tiền khách, tài trợ và hoàn có ba tiến độ khác nhau

### 9.1. Diễn tiến chính của MAY-TT-009

Đơn được chấp nhận với đúng ảnh chụp giá ở mục 5. Ban đầu chỉ có một bình cuối đủ bán; quyền giữ của đơn được cấp hợp lệ. Không có khoản thu ngoài hai nguồn BAL-1 và CARD-1. Phần nền tảng bù và phí áp đúng giả định mục 7.

| Mốc | Bằng chứng hoặc quyết định | Cửa khách và quyền hàng | Cửa tài trợ/đối soát |
|---|---|---|---|
| M1 | Khách chấp nhận giá 870.000, giữ đủ trà 2 và bình 1 | Một đơn, một lần sử dụng mỗi quyền ưu đãi | Lưu phân bổ SELLER60 và PLATFORM100, chưa giả đã chuyển tiền |
| M2 | BAL-1 dùng 174.000 thành công; CARD-1 thu 696.000 thành công | Đáp ứng đủ 870.000; kiểm quyền hàng trước thực hiện | Nền tảng chưa chuyển bù cũng không tạo nợ khách |
| M3 | Kho kiểm quyền hiện hành và giao trà 2, bình 1 | Tiêu thụ lượng đúng một lần; không còn giữ như chưa giao | Chưa lấy việc giao làm bằng chứng đã chuyển tiền cho nhà bán |
| M4 | Sau giao, đủ điều kiện bù và đối soát gốc; các cấu phần được chốt | Không tăng tiền khách đã trả hoặc phát thêm lần giao | Bù 100.000, phí 47.000, số chuyển ròng 923.000 |
| M5 | Nhận và chấp nhận trả đúng một hộp trà | Mở quyền trả 252.000 theo 50.400/201.600 | Mở điều chỉnh tài trợ 30.000 và phí 14.100 theo ca |
| M6 | BAL-REF-1 phục hồi 50.400 thành công; CARD-REF-1 chưa rõ | Đã giải quyết 50.400, còn 201.600; không nhận thêm trà chỉ vì khách hỏi lại | Từng cấu phần điều chỉnh có trạng thái riêng, chưa dùng số dự kiến như đã chuyển |
| M7 | Tin CARD-1 được gửi lại; khách xem lại yêu cầu trả | Không tăng thu, không tăng lượng trả, tra cùng CARD-REF-1 | Không tăng hoặc tạo lại quyền bù của hộp trà đã trả |
| M8 | CARD-REF-1 hoàn thành 201.600; các điều chỉnh đối soát cũng đủ bằng chứng | Hoàn/khôi phục tổng 252.000, khách chịu hợp lệ 618.000 | Bù còn 70.000, phí còn 32.900, ròng nhà bán 655.100 |
| M9 | Kết quả hoàn và chứng từ tài trợ được gửi lại | Giữ tổng và quyền hiện có | Không thu hồi tài trợ, điều chỉnh phí hoặc chuyển tiền lần hai |

Sổ nguồn sau M8: BAL-1 còn phục vụ đơn `174.000 − 50.400 = 123.600`; CARD-1 còn phục vụ đơn `696.000 − 201.600 = 494.400`; tổng 618.000. Sổ tài trợ nền tảng còn 70.000, không trộn vào hai con số nguồn này.

Các mã trong ca nhằm liên kết bằng chứng, không yêu cầu một thiết kế cơ sở dữ liệu cụ thể. Bản bàn giao tốt phải truy được từ hộp trà đã trả đến quyền 252.000, hai phần nguồn, phần nền tảng 30.000 và phí 14.100 mà không gọi chúng là bốn khoản khách được nhận.

### 9.2. Nhánh thay thế: hủy toàn bộ trước giao

Nhánh này thay M3–M9, không cộng vào chuỗi đã giao rồi trả một trà. Giả sử tiền khách đã xác nhận đủ nhưng đơn được hủy toàn bộ trước bàn giao theo đúng chính sách, bỏ cả phí giao.

- Khách có quyền được trả lại đủ 870.000: BAL-1 174.000, CARD-1 696.000.
- Nếu PLATFORM100 chưa phát sinh quyền bù, không tạo một khoản 100.000 giả chỉ để rồi hoàn nó.
- Nếu nền tảng đã bù 100.000 trong biến thể đã có bằng chứng, cần điều chỉnh lại đúng 100.000 giữa nền tảng và nhà bán.
- Nếu phí 47.000 đã được ghi nhận, giả định ca cho điều chỉnh toàn bộ; phải theo dõi bằng chứng riêng, không sửa lịch sử thành chưa từng có phí.
- Không trả khách 1.030.000 hoặc 970.000. 160.000 ưu đãi không phải tiền khách đã đáp ứng.
- Quyền giữ kết thúc theo đúng lượng chưa giao. Nếu bình đã được cấp hợp lệ cho khách khác sau hủy, tiền hoặc tài trợ đến muộn không giành bình về.

Khi mọi cấu phần của nhánh hủy đã giải quyết, giá trị khách chịu bằng 0 và số ròng nhà bán trong phạm vi đơn cũng bằng 0 theo giả định ca. Hai kết quả bằng nhau ở nhánh này không cho phép coi hai sổ là một ở mọi trạng thái trung gian.

### 9.3. Những quyết định thiết kế giải thích bộ kết quả

1. **Tách nhường giá khỏi chuyển tiền:** SELLER60 giải thích 60.000 giá nhà bán chịu, không phải nguồn thu thứ ba. PLATFORM100 vừa giảm nghĩa vụ khách vừa tạo quan hệ bù riêng, nên 870.000 vẫn là tổng nguồn khách dù nhà bán có thêm 100.000 bù.
2. **Neo theo hộp trà và nguồn đã gán:** phần lượng trả mang giá 252.000, gồm 50.400 số dư và 201.600 thẻ. Cấu phần 30.000 tài trợ và 14.100 phí đi theo cùng hộp nhưng không được cộng vào quyền khách; nhờ vậy có thể truy từ một quyết định trả đến từng người nhận.
3. **Giữ ba tiến độ độc lập:** M6 chưa đóng quyền khách vì thẻ còn chưa rõ; M8 chỉ được ghi hoàn tất từng sổ khi có bằng chứng của chính sổ đó. Việc bù chưa xong không làm mất quyền trả đã công nhận, còn hoàn khách xong không tự hoàn tất đối soát.
4. **Dùng cầu nối để giải thích thay vì ép hai số bằng nhau:** 252.000 + 30.000 − 14.100 = 267.900 giải thích chênh lệch ròng nhà bán. Nhờ giữ dấu và loại cấu phần, quyền khách vẫn 252.000 trong khi số chuyển nhà bán giảm 267.900; không tạo thêm khoản thu hoặc nợ khách để ép khớp.

Sản phẩm mẫu cần bàn giao gồm ảnh chụp giá mục 5, ma trận nguồn mục 6, nhật ký M1–M9 và bảng đối chiếu sau trả ở mục 8.3. Người nghiệm thu phải chỉ ra đang chạy chuỗi đã giao rồi trả một trà hay nhánh 9.2 hủy toàn bộ trước giao. Hai nhánh thay thế nhau: không vừa giữ 618.000 của chuỗi chính vừa cộng quyền hoàn toàn bộ 870.000, và không cấp lại chiếc bình đã thuộc người mua khác chỉ vì khoản bù đến muộn.

## 10. Quyền lợi sau mua, số dư quảng bá và giới hạn của việc “hoàn đúng nguồn”

### 10.1. Hoàn thưởng dự kiến không phải tiền đã trả

Giả sử một đơn khác có tổng phải trả 620.000, khách trả đủ bằng thẻ. Chương trình hứa tặng 60.000 vào tài khoản thưởng sau khi đơn đáp ứng điều kiện. Trước khi thưởng phát sinh, giá phải trả vẫn 620.000; không báo khách chỉ cần trả 560.000.

Khi thưởng được cấp, cần lưu riêng người cấp, điều kiện và quyền sử dụng. Một con số “chi phí hiệu dụng 560.000” có thể là thông tin minh họa lợi ích, nhưng không được ghi đè tổng đơn hoặc khoản thu lịch sử. Nếu chương trình điều chỉnh thưởng khi trả hàng, đó là một tiến trình quyền thưởng khác, không tự là một khoản hoàn tiền thành công.

### 10.2. Cùng nhãn ví có thể chứa những quyền khác nhau

Một số dư có thể gồm tiền khách nạp, khoản hoàn từ đơn cũ và quyền khuyến mại bị giới hạn. Trước khi cho sử dụng hoặc khôi phục cần biết phần nào đã dùng cho đơn và theo điều kiện nào.

“Hoàn đúng nguồn” không có nghĩa mọi quyền đều trở thành tiền rút được. Ngược lại, cũng không có nghĩa được tự chuyển phần khách đã trả bằng thẻ thành điểm khuyến mại. Cần chính sách đã chấp nhận về nguồn, thời hạn, tính chuyển đổi và cách xử lý nguồn hết hiệu lực. Khi dữ kiện thiếu, giữ trạng thái cần xác minh, không tự làm phương án tiện cho bên bán.

### 10.3. Bên tài trợ thay đổi không được âm thầm đổi quyền khách

Nhà bán và nền tảng có thể tranh luận ai chịu một khoản 30.000 trong đối soát. Nếu giá đơn và quyền trả đã chấp nhận không đổi, tranh luận đó không đủ để bắt khách trả thêm 30.000 hoặc giảm tiền hoàn từ 252.000 xuống 222.000.

Nếu có một điều chỉnh thực sự theo hợp đồng khách, phải chỉ ra căn cứ, thời điểm, phạm vi và nội dung được chấp nhận. Không dùng một thay đổi tỷ lệ tài trợ nội bộ để lùi sửa ảnh chụp giá hoặc che chênh lệch kỳ trước.

## 11. Các ca cạnh tranh phải kiểm tra ngoài phép cộng tổng

### 11.1. Hai người cùng mua sản phẩm cuối

Một mã nền tảng còn hiệu lực và một bảng phân bổ đúng không tạo thêm tồn. Nếu An được giữ bình cuối, Bình không được hứa có bình chỉ vì hệ thống đã tính xong hỗ trợ cho Bình. Việc giữ lượt ưu đãi phải theo phạm vi của đúng ý định mua, không cấp thêm một quyền hàng từ dòng tài trợ.

Nếu khoản thu của Bình đến sau khi đơn không được thực hiện, phải ghi tiền thật và giải quyết quyền khách theo chính sách. Đơn dừng không xóa tiền; tiền hoặc khoản bù nền tảng cũng không tước quyền hàng của An.

### 11.2. Một khoản thu được báo nhiều lần

Cùng CARD-1 xuất hiện qua thông báo và truy vấn chỉ tăng bằng chứng, không tăng số khách trả từ 696.000 lên 1.392.000. Tin chuyển bù nền tảng lặp cũng không tăng số nền tảng đã trả. Cần nhận diện riêng nghiệp vụ của mỗi sổ, không dùng một mã đơn để thay danh tính mọi giao dịch.

### 11.3. Hai khoản thu thật

Nếu khách bị thu thêm một khoản thẻ 870.000 thật, tổng nguồn khách đáp ứng đã ghi nhận là 1.740.000. Không được bỏ khoản thứ hai vì cùng mã đơn; cũng không nhân SELLER60, PLATFORM100 hoặc lượng hàng. Theo chính sách giữ một nghĩa vụ mua, phần thu thừa cần có nghĩa vụ hoàn riêng đúng nguồn.

Nếu sau đó trả một trà, quyền 252.000 do trả hàng không biến mất vì đã hoàn 870.000 thu thừa. Hai nguyên nhân và phạm vi khác nhau; tổng hợp tiền phải giữ đầy đủ các nguồn cùng hạn mức, không hoàn tất cả vào một khoản thẻ không đủ giá trị.

### 11.4. Trả một đơn vị trong lúc đang điều chỉnh tài trợ

Hai tác vụ cùng đọc “chưa hoàn” không được cùng mở hai lần thực hiện độc lập cho 252.000. Một điều chỉnh nền tảng đang chờ không được dùng để làm hồ sơ khách quay về chưa trả hoặc mở lại lượng đã trả. Cần kiểm thử kết quả duy nhất cho cùng phần lượng và phần nghĩa vụ, không chỉ khóa nút trên một màn hình.

Sau gián đoạn, tiếp tục phần còn thiếu. Nếu tiền khách đã hoàn xong nhưng phần thu hồi tài trợ chưa có kết quả, không hoàn khách lần nữa khi phục hồi. Nếu mới ghi nghĩa vụ khách mà chưa gửi một phần nguồn, không bỏ dở nó chỉ vì chứng từ tài trợ đã hoàn tất.

## 12. Hồ sơ bàn giao để truy từ con số tổng về quyền từng bên

| Nhóm thông tin | Dữ kiện phải giải thích được | Sai lầm được ngăn |
|---|---|---|
| Phiên đơn | Đơn, dòng nguồn, lượng, giá và chính sách đã chấp nhận | Tính lại bằng danh mục hôm nay |
| Lợi ích áp dụng | Chương trình, số thực áp, thứ tự, phạm vi dòng/phí | Cộng cả mệnh giá quảng cáo hoặc trừ hai lần |
| Nguồn tài trợ | Phần nhà bán chịu, phần nền tảng chịu, điều kiện đủ và phiên | Cho rằng bên phát hành mã chịu toàn bộ |
| Nguồn khách trả | Loại quyền, nguồn gốc số dư, lần sử dụng/thu và kết quả | Biến điểm giảm thành tiền khách trả |
| Phân bổ phần lượng | Giá thực trả, cấu phần tài trợ và phần nguồn của mỗi đơn vị | Trả một món nhưng dùng giá trung bình sai |
| Quyền hậu mãi | Phần lượng đã chấp nhận, lý do, số được giải quyết | Hoàn hai lần cùng một hộp trà |
| Lần thực hiện theo nguồn | Số đã xong, đang chờ, chưa rõ, thất bại có kết luận | Gửi hoàn là ghi đã hoàn hoặc thử lại chồng |
| Đối soát nhà bán | Khoản bù, phí, số đã chuyển và các điều chỉnh có tham chiếu | Dùng số chuyển ròng làm nợ khách |
| Quyền hàng | Giữ, chuyển, hủy, giao, nhận trả và chất lượng | Tài trợ hoặc hoàn tự tạo tồn bán được |
| Vận hành | Bằng chứng thiếu, thẩm quyền, người phụ trách, cửa kiểm tiếp | Đóng hồ sơ khi còn tiền phải giải quyết |

Không cần sao chép dữ liệu thanh toán nhạy cảm vào bài phân tích. Tham chiếu tới bằng chứng được kiểm soát truy cập thường phù hợp hơn là đưa thông tin nguồn không cần thiết vào màn hình hỗ trợ. Hồ sơ của một khách không được mở các đơn ứng viên khác chỉ vì đang đối chiếu số tiền giống nhau.

### Bộ tiêu chí nghiệm thu của MAY-TT-009

| Mã | Cho trước – Khi | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Giá gốc hàng 1.000.000, SELLER60 và PLATFORM100 hợp lệ; chốt giỏ | Khách phải trả 870.000 gồm phí, có phân bổ 36/24 và 60/40 nghìn theo dòng |
| AC-02 | Hai hộp trà cùng cơ cấu giá; yêu cầu giá đơn vị | Mỗi hộp 252.000, nhà bán chịu 18.000, nền tảng chịu 30.000; tổng đơn vị khớp dòng |
| AC-03 | BAL-1 dùng 174.000, CARD-1 thu 696.000 đã xác minh; cộng tiền khách | Tổng 870.000, không cộng thêm 100.000 tài trợ |
| AC-04 | CARD-1 mới giữ hạn mức hoặc chưa rõ; nền tảng đã chuyển bù | Không dùng tiền bù thay bằng chứng khoản thu khách hoặc tự cho giao |
| AC-05 | Khách đã trả đủ, nền tảng chưa chuyển bù; nhân viên nhắc trả | Chặn yêu cầu trả thêm 100.000, giữ công việc đối soát riêng |
| AC-06 | Đủ điều kiện đối soát gốc; tính số chuyển ròng | Cơ sở phí 940.000, phí 47.000, ròng 923.000; không ghi đây là tiền khách trả |
| AC-07 | Chấp nhận trả một trà; xác định quyền tiền | Quyền 252.000 theo 50.400 BAL và 201.600 thẻ, không hoàn 300.000 hoặc 282.000 |
| AC-08 | BAL-REF-1 thành công, CARD-REF-1 chưa rõ; khách xem lại | Đã giải quyết 50.400, còn 201.600; cùng hồ sơ, không báo hoàn đủ |
| AC-09 | Cùng yêu cầu trả gửi lại trong lúc hoàn thẻ chờ | Không tiêu thụ hộp trà thứ hai, không phục hồi BAL hoặc hoàn thẻ độc lập lần hai |
| AC-10 | Điều chỉnh tài trợ 30.000 và phí 14.100 được chốt | Tác động ròng đối soát 267.900, không dùng làm số hoàn khách |
| AC-11 | Mọi phần của nhánh trả một trà đã hoàn tất; đối chiếu | Khách chịu 618.000; tài trợ còn 70.000; phí còn 32.900; ròng nhà bán 655.100 |
| AC-12 | Chứng từ bù hoặc điều chỉnh phí được chuyển lại | Không tăng lần chuyển, lần thu hồi hoặc số khách đã trả/hoàn |
| AC-13 | Nhánh độc lập hủy toàn bộ trước giao; tiền khách đã đủ | Quyền khách 870.000 gồm phí; điều chỉnh bù/phí theo tình trạng thực tế, không hoàn 1.030.000 |
| AC-14 | Hai khoản thẻ thật cùng đơn; phân loại khoản thứ hai | Ghi đủ tiền thật và nghĩa vụ trả thừa; không nhân ưu đãi, số đơn hoặc lượng hàng |
| AC-15 | Bình cuối đã thuộc đơn khác sau quyết định dừng; tiền/bù tới | Ghi sự thật tiền nhưng không phục hồi quyền bình hoặc tự xác nhận mua mới |
| AC-16 | Kỳ đối soát có phí/chênh lệch của đơn khác; lập hồ sơ đơn này | Không gán chênh tổng kỳ thành nợ hoặc khoản hoàn của khách MAY-TT-009 |
| AC-17 | Tỷ lệ tài trợ nội bộ thay đổi sau chốt; khách trả một trà | Quyền theo ảnh chụp vẫn 252.000 nếu không có căn cứ điều chỉnh giá khách; xử lý tài trợ riêng |
| AC-18 | Tiền khách đã giải quyết xong nhưng hoàn tài trợ còn mở; khôi phục tác vụ | Không trả khách lần nữa; tiếp tục đúng phần đối soát còn thiếu cùng tham chiếu |

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Mọi khoản vào đơn đều gọi là khách trả | Tài trợ bị cộng thành tiền khách, tạo thừa giả | Tách nguồn khách, khoản bù và loại nghiệp vụ |
| Lấy mệnh giá mã làm số tài trợ | Ghi vượt phần thực áp hoặc bỏ phần nhà bán chịu | Dùng kết quả chương trình đã chấp nhận đến từng dòng |
| Bên phát hành mã mặc nhiên chịu toàn bộ | Đối soát sai bên và khó xử lý trả một phần | Lưu thành phần đồng tài trợ và phiên hợp đồng |
| Nhà bán tự giảm được ghi như một khoản chuyển tiền | Cộng thêm tiền không tồn tại hoặc trừ giá hai lần | Phân biệt nhường giá với khoản được bên ngoài bù |
| Số dư khách nạp bị coi là mã giảm | Nghĩa vụ giảm sai và nguồn hoàn mất dấu | Xác định nguồn gốc quyền, giữ nó như nguồn đáp ứng trong ca |
| Điểm giảm giá vừa giảm nghĩa vụ vừa tăng đã trả | Nhân lợi ích và tạo hoàn vượt | Chọn đúng bản chất, một giá trị không được đóng hai vai cùng lúc |
| Lấy số chuyển ròng nhà bán làm số khách trả | Khách bị đòi bù phí hoặc hoàn thiếu | Tách sổ tiền khách với sổ phí và đối soát |
| Nền tảng chưa bù thì đòi khách trả phần hỗ trợ | Chuyển rủi ro giữa doanh nghiệp thành nợ khách | Dùng giá khách đã chấp nhận; theo dõi quyền bù riêng |
| Hoàn giá gốc hoặc giá trước trợ cấp | Khách nhận cả phần mình chưa trả | Dùng giá thực trả phần lượng và chính sách đã chốt |
| Chỉ trả tiền khách khi thu hồi tài trợ xong | Quyền đã công nhận bị treo không có căn cứ chính sách | Theo dõi hai trách nhiệm riêng, có người phụ trách và tiến độ đúng thỏa thuận |
| Hoàn cho khách bằng số tác động ròng đối soát | Trộn nhiều người nhận và phí vào một quyền hoàn | Tính từng luồng, đối chiếu bằng cầu nối thay vì đồng nhất tổng |
| Hoàn thưởng dự kiến trừ ngay khỏi giá cần thu | Giao khi khách chưa đáp ứng đủ nghĩa vụ hiện tại | Giữ chương trình thưởng và thời điểm đủ điều kiện riêng |
| Gửi lại yêu cầu trả chọn thêm đơn vị mới | Hai quyền được mở từ cùng một món | Gắn phần lượng đã xử lý với danh tính hồ sơ |
| Hai khoản thu thật bị gộp theo mã đơn | Khách mất tiền thừa nhưng hệ thống báo đúng tổng | Nhận diện khoản thu riêng, phân bổ về một nghĩa vụ mua |
| Tiền hoặc hỗ trợ đến muộn mở lại sản phẩm cuối | Hứa cùng hàng cho hai khách | Tách quyết định tiền khỏi hiệu lực quyền hàng |
| Bù hoặc hoàn xong tự nhập hàng trả vào khả dụng | Bán lại hàng chưa nhận hoặc chưa kiểm chất lượng | Nhận trả, chất lượng và tiến độ tiền có chứng cứ độc lập |

## 14. Bài thực hành

Làm từng đề trước khi mở đối chiếu. Các bài không nối tiếp nhau và không dùng thêm dữ kiện của MAY-TT-009 nếu đề không nêu.

### Bài 1. Giá khách trả khác với số nhà bán nhận

Đơn có hai áo giá 200.000/áo và một túi giá 500.000. Nhà bán chịu tổng giảm 50.000: 20.000 cho dòng hai áo, 30.000 cho túi. Nền tảng chịu tổng giảm 90.000: 40.000 cho dòng hai áo, 50.000 cho túi; phần này được bù cho nhà bán. Phí giao 20.000 không giảm. Giá và ưu đãi giữ nguyên khi trả một áo; phí không hoàn khi khách còn giữ hàng.

Đã xác nhận đủ hai nguồn: số dư khách nạp 180.000 và thẻ 600.000. Nguồn của mỗi áo sau giảm là 40.000 số dư và 130.000 thẻ; nguồn của túi là 96.000 và 324.000; nguồn phí là 4.000 và 16.000. Phí nền tảng của ca bằng 10% tiền hàng sau phần nhà bán chịu nhưng trước phần nền tảng chịu, không tính phí giao và điều chỉnh theo hàng trả.

Khách trả một áo hợp lệ sau giao. Hãy lập bảng giá ban đầu, quyền giải quyết theo nguồn, phần tài trợ điều chỉnh và phí được điều chỉnh. Tính số chuyển ròng nhà bán trước/sau khi các phần đã xử lý xong. Nêu vì sao không trả khách bằng số giảm ròng của khoản chuyển cho nhà bán.

### Bài 2. Hoàn thưởng sau mua không phải khoản giảm lúc trả tiền

Đơn độc lập có hàng 600.000, phí giao 20.000; khách trả đủ 620.000 bằng thẻ. Nền tảng sau đó cấp thưởng quảng bá 60.000 vào một tài khoản thưởng, không phải tiền khách nạp. Chính sách giả định: trả một món giá thực trả 200.000 sẽ điều chỉnh giảm 20.000 thưởng **chưa sử dụng**, không khấu trừ vào quyền hoàn thẻ; phí giao không hoàn. Toàn bộ thưởng vẫn chưa dùng. Khi trả món, khoản hoàn thẻ mới được gửi, chưa có kết quả cuối.

Nêu giá cần thu gốc, quyền hoàn thẻ, quyền thưởng còn lại theo chính sách và nội dung có thể thông báo lúc này. Nếu thưởng 20.000 cần điều chỉnh đã bị dùng ở một biến thể khác, điều gì chưa được tự làm khi đề không cấp quy tắc xử lý trường hợp đó?

### Bài 3. Cùng một nhãn số dư, hai mô hình khác nhau

Một món có giá trước lợi ích 500.000, không phí, không thuế riêng. Màn hình cùng hiển thị “dùng 120.000 số dư, trả ngoài 380.000”. Xét hai mô hình **thay thế** đã được xác minh:

- A: toàn bộ 120.000 là tiền khách đã nạp, dùng để đáp ứng giá 500.000.
- B: 120.000 hiển thị gồm 80.000 tiền khách nạp và mã khuyến mại 40.000 do nền tảng tài trợ. Mã thực sự giảm nghĩa vụ khách 40.000; nền tảng bù đúng 40.000 cho nhà bán. Phần tiền ngoài 380.000 đã thu thật.

Không có phí đối soát trong hai mô hình. Hủy toàn bộ trước giao, hoàn đầy đủ các nguồn khách đã đáp ứng; mã B chỉ được khôi phục quyền dùng theo chính sách, không đổi thành tiền mặt. Tính nghĩa vụ, tiền khách đã đáp ứng, số trước phí nhà bán có căn cứ nhận và quyền trả lại khi hủy cho từng mô hình. Chỉ ra dữ kiện nào bị mất nếu chỉ giữ một trường `wallet_used = 120000`.

### Bài 4. Hai khoản thu thật sau khi quyền mua đã dừng

Một sản phẩm cuối có giá gốc 1.000.000. Nhà bán giảm 60.000, nền tảng giảm 100.000; giá khách phải trả là 840.000, không phí. Lần A chưa rõ khi hết hạn; quyết định dừng hợp lệ đã nhả hàng và khách khác đã có quyền giữ. Sau đó nguồn xác nhận A đã thu thật 840.000. Do một lỗi phát hành, lần B của cùng ý định mua cũng thu thật 840.000. Không có khoản hoàn nào đã gửi hoặc hoàn tất.

Chính sách của ca không phục hồi đơn cũ và trả lại đầy đủ tiền thật của đơn không thực hiện. Tài trợ nền tảng không đủ điều kiện vì đơn không thực hiện. Trong một biến thể kiểm tra riêng, nền tảng vẫn chuyển nhầm 100.000 cho nhà bán và phải đối soát trả lại đúng khoản đó.

Hãy tính tiền khách cần được giải quyết theo hai nguồn A/B, tiền tài trợ cần xử lý trong biến thể và lượng hàng tối đa được phép giao theo đơn cũ. Viết bốn tiêu chí nghiệm thu về khoản thu thật, tin lặp, khoản bù nhầm và quyền của người mua sau.

## 15. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Tự đối chiếu Bài 1 — Ba luồng có ba số khác nhau</summary>

Giá hàng trước giảm là 900.000. Dòng áo còn `400.000 − 20.000 − 40.000 = 340.000`, tức 170.000/áo. Túi còn `500.000 − 30.000 − 50.000 = 420.000`. Cộng phí 20.000, khách phải trả và đã đáp ứng 780.000, đúng `180.000 + 600.000`.

Cơ sở phí nền tảng ban đầu là `900.000 − 50.000 = 850.000`, phí 85.000. Số chuyển ròng nhà bán là `780.000 + 90.000 − 85.000 = 785.000`. Đây không chứng minh khách trả 785.000.

Trả một áo: khách có quyền 170.000 theo số dư 40.000 và thẻ 130.000. Nền tảng điều chỉnh 20.000 tài trợ, phần nhà bán chịu của áo là 10.000 không thành một khoản trả khách. Phí được điều chỉnh là `10% × (200.000 − 10.000) = 19.000`.

Khách còn chịu 610.000 gồm áo 170.000, túi 420.000 và phí 20.000. Tài trợ nền tảng còn 70.000. Phí nền tảng còn `85.000 − 19.000 = 66.000`. Ròng nhà bán là `610.000 + 70.000 − 66.000 = 614.000`, giảm `785.000 − 614.000 = 171.000`.

171.000 gồm 170.000 trả khách + 20.000 thu hồi tài trợ − 19.000 điều chỉnh phí. Khách chỉ được giải quyết 170.000 theo dữ kiện của quyền trả; dùng 171.000 sẽ trộn một điều chỉnh phí giữa doanh nghiệp vào quyền khách. Các số dự kiến chỉ trở thành đã thực hiện khi có bằng chứng phù hợp cho từng nguồn.

</details>

<details>
<summary>Tự đối chiếu Bài 2 — Tách số đã trả khỏi lợi ích được cấp sau</summary>

Nghĩa vụ lúc mua là 620.000, không phải 560.000. Khoản thu lịch sử vẫn 620.000. Trả món tạo quyền hoàn thẻ 200.000; khi khoản hoàn mới gửi, chưa được ghi khách đã nhận 200.000. Sau khi hoàn thành công, tiền thu ròng gắn với đơn là 420.000, gồm hàng giữ 400.000 và phí 20.000.

Thưởng quảng bá được điều chỉnh từ 60.000 xuống 40.000 theo chính sách đã nêu, trong sổ thưởng riêng. Không gọi 20.000 giảm thưởng là tiền khách trả thêm và không giảm quyền hoàn thẻ xuống 180.000. Khách cần thấy một hồ sơ hoàn thẻ 200.000 đang xử lý và điều chỉnh quyền thưởng tương ứng, không thấy nhãn “đã hoàn 220.000”.

Nếu phần thưởng cần điều chỉnh đã dùng ở biến thể khác, đề chưa quy định cách thu hồi, bù trừ hoặc xử lý ngoại lệ. Không tự sinh nợ, trừ thêm vào hoàn thẻ hoặc đổi quy tắc hết hạn để vá chênh lệch. Cần kiểm chính sách và thẩm quyền cho biến thể đó, giữ dấu vết phần quyền đã dùng và việc chưa giải quyết. Không cộng biến thể này vào ca toàn bộ thưởng chưa dùng.

</details>

<details>
<summary>Tự đối chiếu Bài 3 — Nhãn ví không thay hợp đồng nguồn</summary>

| Kết luận | Mô hình A | Mô hình B |
|---|---:|---:|
| Giá trước lợi ích | 500.000 | 500.000 |
| Mã giảm nghĩa vụ | 0 | 40.000 |
| Nghĩa vụ khách | 500.000 | 460.000 |
| Số dư khách đã dùng | 120.000 | 80.000 |
| Tiền ngoài đã thu | 380.000 | 380.000 |
| Tổng khách đáp ứng | 500.000 | 460.000 |
| Nền tảng bù theo ca | 0 | 40.000 |
| Giá trị trước phí nhà bán có căn cứ nhận | 500.000 | 500.000 |
| Trả lại nguồn khách khi hủy | Số dư 120.000 + ngoài 380.000 | Số dư 80.000 + ngoài 380.000 |

B phải điều chỉnh riêng 40.000 tài trợ nếu đã bù và khôi phục quyền mã theo điều kiện đã nêu, không trả thêm 40.000 tiền mặt cho khách. Việc hai mô hình có cùng 380.000 trả ngoài và cùng 500.000 trước phí phía nhà bán không làm quyền khách giống nhau.

Một trường số dư tổng 120.000 mất nguồn gốc, bản chất giảm hay đáp ứng, hạn mức trả lại từng loại và đối tác chịu 40.000. Cần giữ thành phần cùng chính sách và quan hệ đến phần giá trị của món. Không khắc phục bằng cách gọi chung mọi phần “đã thu” hoặc “đã giảm”.

</details>

<details>
<summary>Tự đối chiếu Bài 4 — Tiền thật phải giải quyết đủ, hàng không tự hồi sinh</summary>

A và B là hai khoản thu thật độc lập, tổng 1.680.000. Đơn cũ không được thực hiện nên toàn bộ tiền khách cần trả lại theo ca là 1.680.000: từ A 840.000 và B 840.000. Không giới hạn ở một giá đơn 840.000; không dùng giá gốc 1.000.000 để làm tổng hoàn. Nhà bán tự giảm 60.000 không phải một khoản tiền đã nhận để trả khách.

Khoản tài trợ không đủ điều kiện nên số được bù hợp lệ bằng 0. Trong biến thể đã chuyển nhầm, phải xử lý trả lại 100.000 giữa nhà bán và nền tảng. Nó không nâng quyền khách lên 1.780.000, không giảm quyền khách xuống 1.580.000 và không trở thành lần C của khách. Khi chưa có kết quả chuyển lại, hồ sơ đối soát còn mở riêng.

Lượng tối đa được giao theo đơn cũ là 0. Tiền của A/B hoặc tiền bù nhầm không lấy quyền sản phẩm cuối khỏi người mua sau.

Bốn tiêu chí mẫu: (1) khi đủ bằng chứng A/B là hai khoản thật thì sổ khách ghi 1.680.000 cùng hai nguồn hoàn; (2) tin mã khác nhưng cùng A hoặc B không tăng thu hoặc quyền hoàn; (3) chứng từ bù nhầm 100.000 chỉ tạo công việc đúng đối tác, không đổi tổng nguồn khách; (4) sau quyết định dừng, nhận tiền hoặc thử lại xử lý không phát giữ/giao cho đơn cũ và không xóa quyền hợp lệ của khách sau.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao một mã do nền tảng phát hành chưa chứng minh nền tảng chịu toàn bộ mệnh giá quảng cáo của mã?
2. Một khoản bên thứ ba trả thay và một khoản bù ưu đãi cho nhà bán khác nhau ở điểm nào khi tính nghĩa vụ khách đã được đáp ứng?
3. Tại sao số chuyển ròng nhà bán có thể lớn hơn tiền khách trả ở ca này nhưng vẫn không có khoản khách trả thừa?
4. Cùng nhãn số dư, vì sao cần giữ nguồn gốc và thành phần thay vì chỉ lưu một số tổng đã dùng?
5. Nếu hoàn thẻ cho khách chưa rõ nhưng thu hồi tài trợ đã xong, có được đóng quyền trả hoặc gửi một khoản hoàn thẻ mới độc lập không?
6. Vì sao thay đổi tỷ lệ tài trợ nội bộ hoặc nhận tiền bù sau hủy không tự làm đổi giá đơn cũ và quyền sản phẩm cuối?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Bên phát hành chỉ là một vai trong chương trình. Số thực áp còn phụ thuộc phạm vi, điều kiện, trần và hợp đồng đồng tài trợ; phải lưu phần từng bên chịu đến dòng hoặc phần lượng, không dùng mệnh giá để ghi khoản bù không tồn tại.
2. Trả thay có thể đáp ứng một phần nghĩa vụ khách nếu đúng thỏa thuận, nguồn và bằng chứng. Bù ưu đãi trong ca lại thanh toán quan hệ nền tảng–nhà bán sau khi giá khách đã được giảm; cộng nó vào nguồn khách sẽ vừa giảm nghĩa vụ vừa ghi trả thêm cùng giá trị. Cần xác định mô hình trước khi cộng tiền.
3. Khách đáp ứng 870.000; khoản bù 100.000 và phí 47.000 tạo ròng nhà bán 923.000. Phần chênh 53.000 thuộc hai quan hệ ngoài nguồn khách, không chứng minh khách trả thêm. Cần cầu nối có loại cấu phần, không lấy hai tổng khác đối tượng trừ nhau để lập hoàn thừa.
4. Số dư có thể trộn tiền đã nạp, tiền hoàn cũ hoặc quyền quảng bá. Chúng khác tác động đến giá, khả năng khôi phục và hạn mức nguồn; chỉ một số tổng có thể khiến mã giảm bị tính như tiền hoặc tiền khách được đổi thành điểm ngoài thỏa thuận. Phải giữ bản chất cùng quan hệ đến phần giá trị đã dùng.
5. Không. Thu hồi tài trợ chỉ hoàn tất trách nhiệm giữa hai bên đó, không chứng minh 201.600 thẻ đã trả khách. Tiếp tục cùng hồ sơ hoàn đang mở, bảo vệ phần còn có khả năng tác động và kiểm kết quả trước khi thực hiện thay thế được phép; không xóa quyền hoặc hoàn chồng vì một sổ khác đã xong.
6. Ảnh chụp giá và quyết định hàng có căn cứ riêng đã được chấp nhận. Đổi bên chịu tiền không tự sửa quyền khách, còn tiền bù đến sau không tạo lại giữ chỗ đã nhả. Muốn điều chỉnh thật phải có căn cứ, thẩm quyền và phạm vi phù hợp; không lấy hàng đã thuộc khách sau hoặc lùi sửa lịch sử cho khớp đối soát.

</details>

## 17. Checklist nghiệm thu

- [ ] Phân loại từng lợi ích thành giảm nghĩa vụ, nguồn đáp ứng hoặc quyền sau mua từ hợp đồng cụ thể, không chỉ từ nhãn giao diện.
- [ ] Giữ mệnh giá, số thực áp, bên chịu, phạm vi và thứ tự của từng chương trình theo đúng phiên khách đã chấp nhận.
- [ ] Tái lập được giá từng đơn vị và phí riêng; tổng giảm theo dòng và tổng nguồn khách khớp đúng nghĩa vụ, không cộng tài trợ vào đã trả.
- [ ] Kiểm nguồn gốc số dư và bằng chứng đã dùng/đã thu; quyền giữ hoặc kết quả chưa rõ không tự thành tiền đáp ứng đủ.
- [ ] Đối chiếu riêng quyền được bù, số bù đã chuyển, phí và số chuyển ròng nhà bán; chênh lệch đối soát không tự sinh nợ khách.
- [ ] Hủy hoặc trả một đơn vị dùng giá thực trả và nguồn gốc; không hoàn giá niêm yết hoặc số tác động ròng giữa doanh nghiệp.
- [ ] Từng quyền khách có phần đã giải quyết, phần chưa xong và lần thực hiện theo nguồn; hoàn chưa rõ không bị mở chồng hay báo đã hoàn đủ.
- [ ] Điều chỉnh tài trợ và phí gắn cùng phần lượng nhưng có người nhận, bằng chứng và tiến độ riêng; một sổ xong không đóng thay sổ khác.
- [ ] Thử cùng yêu cầu trả và chứng từ chuyển lại; không tiêu thụ đơn vị thứ hai, tăng thu, tăng hoàn hoặc thu hồi tài trợ lần nữa.
- [ ] Thử hai khoản thu thật cùng đơn; ghi đủ tiền nguồn, xử lý thu thừa mà không nhân ưu đãi hoặc nhu cầu hàng.
- [ ] Thử tiền hoặc bù tới sau hủy trên sản phẩm cuối; giải quyết từng trách nhiệm mà không phục hồi giữ chỗ hoặc tước quyền khách khác.
- [ ] Thông tin khách phân biệt đang xử lý với đã hoàn; hồ sơ đối soát còn mở có người phụ trách và không lộ dữ liệu nguồn nhạy cảm.

## 18. Chốt bản phân tích bằng ba phép đối chiếu độc lập

Một bản phân tích đạt mục tiêu khi giải thích được đồng thời:

- **Đối chiếu giá:** giá gốc, từng lợi ích và phí tạo đúng số khách có nghĩa vụ chịu, đến từng phần lượng và đúng phiên đã chấp nhận.
- **Đối chiếu nguồn khách:** các nguồn đã xác minh, số đã trả lại và nghĩa vụ còn mở khớp quyền khách; ưu đãi không bị tính thành tiền và khoản thu thật không bị bỏ vì đơn đã dừng.
- **Đối chiếu giữa các bên:** nhà bán, nền tảng và đơn vị cung cấp dịch vụ có khoản bù, phí và điều chỉnh truy được; các chênh lệch ấy không âm thầm viết lại tiền hoặc quyền hàng của khách.

Ba phép đối chiếu phải có cầu nối nhưng không được thay thế nhau. Cùng một hộp trà có giá gốc 300.000, khách trả 252.000, nền tảng chịu 30.000 và phí được điều chỉnh 14.100. Giữ rõ bốn ý nghĩa đó giúp xử lý đúng một lần mua, đúng một lần trả của phần lượng, và đủ từng trách nhiệm tiền còn lại mà không tạo khoản thu hoặc khoản hoàn tưởng tượng.

## 19. Tài liệu tham khảo

Các nguồn sau dùng đối chiếu cách tách đối tượng và quan hệ tiền trong một nền tảng cụ thể. Chúng không xác lập tỷ lệ tài trợ, phí hay quyền hoàn giả định của MAY-TT-009; khi triển khai phải kiểm đúng hợp đồng và phiên áp dụng.

1. [Shopify GraphQL Admin — DiscountApplication](https://shopify.dev/docs/api/admin-graphql/latest/interfaces/DiscountApplication): Tra ý định áp dụng giảm, phương pháp phân bổ, phạm vi và thứ tự; phân biệt quy tắc nguồn với số giảm thực tế trên dòng, không suy bên tài trợ từ tên mã.
2. [Shopify GraphQL Admin — OrderTransaction](https://shopify.dev/docs/api/admin-graphql/latest/objects/OrderTransaction): Tra loại và trạng thái thu/hoàn, số tiền, giao dịch cha, phí và thông tin quyết toán; dùng để yêu cầu truy riêng nguồn khách thay vì lấy số chuyển ròng làm đã trả.
3. [Stripe Connect — Create separate charges and transfers](https://docs.stripe.com/connect/separate-charges-and-transfers?platform=web&integration=custom&ui=elements&api-integration=paymentintents): Tra sự tách biệt khoản thu, chuyển tiền, phí và xử lý hoàn/đảo chuyển trong mô hình này; dùng đối chiếu vì sao hoàn khách không tự chứng minh điều chỉnh phía nhà bán đã hoàn tất.
