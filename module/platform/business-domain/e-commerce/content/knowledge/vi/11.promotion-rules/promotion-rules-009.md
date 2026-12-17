# Xác định cơ sở tính khuyến mãi khi đã có ưu đãi khác

> **Trọng tâm:** Đặc tả riêng cơ sở xét ngưỡng và cơ sở tạo lợi ích của một ưu đãi khi giỏ đã có các khoản giảm khác. **Nguyên tắc cốt lõi:** Chỉ dùng đúng tập hàng và tiền nhiệm được phép trên cùng phiên bản; sau cam kết phải bảo toàn phân bổ lịch sử thay vì tính lại như giỏ mới.

## Mục tiêu học tập

- Phân biệt quyền kết hợp, thứ tự tính, cơ sở ngưỡng và cơ sở lợi ích của từng chương trình.
- Thiết kế hợp đồng định danh tập góp, tập hưởng và những ưu đãi tiền nhiệm đến từng dòng hoặc phần lượng.
- Tính khoản thực áp, trần, phân bổ và ảnh hưởng tới phí giao khi nhiều lớp giảm cùng tồn tại.
- Viết ca nghiệm thu bắt cơ sở sai dù hai kết quả cùng chạm trần hoặc cùng cho một tổng.
- Kiểm chứng quyền tồn, suất, yêu cầu gửi lại và khoản hoàn lịch sử của một phần đơn.

Một giỏ đã được giảm trực tiếp ở sản phẩm, giảm thêm cho nhóm hàng rồi mới dùng mã toàn đơn có thể cho nhiều kết quả khác nhau dù mọi phép nhân đều đúng. Câu “giảm thêm 10% cho đơn từ 900.000đ” chưa cho biết ngưỡng dùng tiền trước hay sau các khoản giảm trước đó, 10% nhân với tiền nào và những dòng nào thực sự được nhận giảm. Nếu không chốt ba điều này, trang giỏ có thể hứa một quyền lợi mà bước xác nhận không thực hiện được; khi khách trả một phần, cửa hàng cũng không tìm được khoản thực trả của phần hàng đó.

Bài học tập trung vào **hợp đồng cơ sở tính**: đầu vào nào được dùng để xét điều kiện và tính lợi ích của một ưu đãi khi đã có các ưu đãi khác. Các cửa hàng, số tiền, ngưỡng, quyền kết hợp và chính sách sau mua dưới đây là giả định học tập, không phải quy tắc mặc định của một nền tảng hay quy định pháp lý hiện hành.

## 1. Tách những câu hỏi bị giấu trong chữ “giảm thêm”

Với mỗi ưu đãi P, người phân tích cần trả lời riêng ít nhất năm câu hỏi:

1. **P có được phép kết hợp không?** Một ưu đãi đứng trước trong phép tính chưa chắc được phép cùng tồn tại với P.
2. **P xét điều kiện trên tập hàng nào và lớp tiền nào?** Đây là cơ sở dùng để so ngưỡng, không nhất thiết là số tiền được nhân tỷ lệ giảm.
3. **P tạo lợi ích trên tập hàng nào và lớp tiền nào?** Đây là cơ sở tính quyền lợi.
4. **Khoản giảm thực sự được áp dụng là bao nhiêu?** Cần xét trần, giá trị còn lại của phần hưởng, làm tròn và quyền dùng còn có hiệu lực.
5. **Khoản giảm được chia cho dòng và lượng nào?** Phân bổ là căn cứ để giải thích tiền và xử lý sau mua, không phải một ưu đãi mới.

Ví dụ, chương trình có thể cho phép quần góp đủ ngưỡng nhưng chỉ áo nhận giảm. Hai điều này không mâu thuẫn nếu được công bố và đặc tả rõ. Ngược lại, lấy tổng giỏ để tính 10% rồi phân bổ cả vào một dòng bị loại không trở thành đúng chỉ vì tổng giảm vẫn dưới trần.

Không được suy chính sách từ vị trí trên màn hình. Một dòng mang nhãn “ưu đãi thứ hai” có thể là lựa chọn thay thế ưu đãi thứ nhất, không phải giảm tiếp lên kết quả của nó. Cũng không được mặc định “có lợi nhất” nghĩa là chọn từng khoản giảm lớn nhất rồi cộng tất cả: kế hoạch đó có thể vi phạm quyền kết hợp hoặc dùng cùng một suất nhiều lần.

## 2. Đặt tên các lớp tiền trước khi chọn cơ sở

### 2.1. Cơ sở giá không chỉ gồm số tiền

Một khoản tiền làm đầu vào phải xác định được đúng người bán, biến thể, đơn vị bán, lượng, đồng tiền, cơ sở thuế và phiên bản giỏ. Giá một lốc không được so trực tiếp với giá một chiếc. Giá thành viên của nhà bán S1 không được dùng cho đề xuất của S2 chỉ vì cùng một SKU thương mại.

Bài này dùng đơn giá bán đã chọn đúng quyền làm đầu vào; không lặp lại toàn bộ bài toán lựa chọn bảng giá. Nếu chưa chọn được giá có thẩm quyền, kết quả ưu đãi phụ thuộc vào giá ấy cũng chưa thể được gọi là đã xác nhận.

### 2.2. Từ điển lớp tiền tối thiểu

| Lớp tiền | Ý nghĩa trong một lần tính | Không được tự hiểu thành |
|---|---|---|
| Tiền hàng nền | Giá bán hợp lệ nhân lượng theo quy tắc lượng đã chọn | Giá gạch ngang hoặc giá của biến thể rẻ nhất |
| Tiền sau giảm trực tiếp | Tiền hàng nền trừ các giảm riêng của dòng được cho phép | Tiền sau mọi ưu đãi có thể tồn tại |
| Tiền sau tập tiền nhiệm của P | Tiền còn lại sau đúng các ưu đãi được định danh là đầu vào của P | Tổng sau tất cả khoản giảm đang thấy trên giao diện |
| Cơ sở xét ngưỡng P | Tổng phần tiền được phép góp điều kiện cho P | Số tiền bắt buộc phải nhận giảm |
| Cơ sở tính lợi ích P | Tổng phần tiền được phép làm căn cứ tạo lợi ích của P | Cơ sở ngưỡng hoặc tổng cần trả bằng thẻ |
| Khoản giảm thực áp P | Quyền lợi sau giới hạn, làm tròn và kiểm soát quyền | Toàn bộ phần trăm tính thử hoặc số tối đa quảng cáo |
| Tiền thực trả của dòng | Phần nghĩa vụ tiền hàng sau các phân bổ đã chấp nhận | Giá hiện tại khi khách mở lại đơn |

Tên như `after_discount` quá mơ hồ. Đặc tả nên gọi rõ “sau giảm trực tiếp L10, trước giảm nhóm G94” hoặc lưu danh sách tiền nhiệm theo ID/phiên bản. Mã trường trong bảng bàn giao có thể ngắn, nhưng định nghĩa phải đủ để nhóm khác dựng lại kết quả.

### 2.3. Ba tập hàng có thể khác nhau

- **Tập góp điều kiện Q:** Những dòng hoặc phần lượng được cộng vào cơ sở ngưỡng.
- **Tập hưởng lợi B:** Những dòng hoặc phần lượng được giảm, nhận quà hoặc nhận lợi ích khác.
- **Tập phân bổ A:** Những dòng hoặc phần lượng được ghi nhận phần giảm tiền thực tế.

Với giảm tiền hàng, tập phân bổ phải phù hợp với quyền hưởng và có giá trị đủ để nhận khoản giảm. Một mặt hàng góp ngưỡng nhưng không hưởng không được bị trừ tiền chỉ để làm tổng phân bổ đẹp hơn. Với giảm phí giao, đối tượng nhận phân bổ có thể là nhóm giao và khoản phí, không phải tiền hàng; đó là thành phần riêng.

## 3. Viết hợp đồng cơ sở tính cho từng chương trình

Một phiếu quy tắc nên có các nội dung sau, trước khi phát triển công thức:

| Nội dung cần chốt | Câu hỏi phải trả lời được |
|---|---|
| Định danh P và phiên bản | Chính sách nào tạo ra quyết định này? |
| Ngữ cảnh áp dụng | Người mua, kênh, vùng, thời điểm, nhà bán và đồng tiền nào? |
| Quyền kết hợp | P được đi cùng, thay thế hoặc loại trừ những ưu đãi nào? |
| Tập Q và đơn vị góp | Dòng nào, bao nhiêu lượng, theo biến thể, nhóm hay nhà bán? |
| Lớp tiền cho ngưỡng | Trước/sau những khoản giảm cụ thể nào? Có thuế, phí không? |
| Ngưỡng và phép so | Lớn hơn hay lớn hơn hoặc bằng; xét trước hay sau bước làm tròn nào? |
| Tập B và lớp tiền cho lợi ích | Tỷ lệ/số tiền/quà áp lên đúng phần nào? |
| Tập tiền nhiệm | Những kết quả nào bắt buộc phải hoàn tất trước khi tính P? |
| Giới hạn | Trần mỗi lượng/dòng/giỏ, trần giá trị còn lại, suất hoặc ngân sách nào? |
| Phân bổ | Cơ sở chia, khóa đồng hạng, chia tới phần lượng và xử lý phần dư ra sao? |
| Điểm cam kết | Lúc nào quyền được giữ, sử dụng, hết hạn hoặc giải phóng? |
| Sau mua | Hủy/trả có bảo lưu ưu đãi phần giữ lại không; căn cứ hoàn được lấy ở đâu? |

Một hợp đồng tốt còn phải nói rõ **không tính khoản nào**. Chẳng hạn, cơ sở ngưỡng chỉ gồm tiền hàng của S1 sau giảm dòng, không gồm hàng của S2, phí giao, thẻ quà tặng bán như hàng hóa hoặc số dư dùng để trả tiền. “Trừ tất cả những gì không liên quan” không đủ để lập ca kiểm thử.

Cần phân biệt thẻ quà tặng được bán như một mặt hàng với thẻ quà tặng dùng làm nguồn thanh toán. Việc loại mặt hàng thẻ quà tặng khỏi một chương trình không tự loại tiền của các hàng hóa khác đã được khách trả bằng thẻ ấy.

## 4. Những lựa chọn cơ sở thường gặp và hệ quả

### 4.1. Dùng tiền trước các ưu đãi khác

Cửa hàng có thể chủ ý xét ngưỡng theo tiền hàng nền, rồi cho P đi cùng giảm dòng. Cách này giúp quyền ngưỡng không bị mất chỉ vì một chương trình tiền nhiệm giảm giá. Nhưng nó không có nghĩa P được giảm vượt tiền hàng còn lại.

Ví dụ độc lập: hàng nền 500.000đ đã được giảm trực tiếp 450.000đ. P được tính bằng 20% tiền nền, tức 100.000đ, nhưng phần hưởng chỉ còn 50.000đ. Nếu hợp đồng giới hạn lợi ích theo giá trị còn lại, khoản thực áp chỉ là 50.000đ. Phần 50.000đ không dùng không thành số dư, tiền mặt hay quyền hoàn cho khách.

Nếu cửa hàng muốn phần dư trở thành quyền lợi khác, đó phải là một chương trình được định nghĩa riêng về nguồn, hạn và cách dùng, không được suy từ phép trừ âm.

### 4.2. Dùng tiền sau giảm trực tiếp

Đây là lựa chọn dễ giải thích khi giảm dòng đã trở thành giá mua hiện tại. Tuy vậy, vẫn cần chỉ rõ những loại giảm nào được tính là “trực tiếp”. Giá thành viên trong bảng giá là một nguồn giá, không nhất thiết là một dòng ưu đãi cần trừ thêm lần nữa.

Ví dụ độc lập: A có tiền hàng nền 600.000đ, giảm dòng 60.000đ. Nếu ngưỡng P là 550.000đ trên tiền sau giảm dòng, A chỉ góp 540.000đ và chưa đạt. Dùng tiền nền 600.000đ sẽ cho quyền sai, dù tỷ lệ giảm của P chưa được tính.

### 4.3. Dùng tiền sau một tập ưu đãi được phép

Không phải tất cả khoản giảm đứng trước đều là tiền nhiệm của P. P có thể xét ngưỡng trước giảm nhóm G nhưng tính lợi ích sau G. Hai cơ sở khác nhau cần được lưu như hai kết quả độc lập, không dùng chung một biến tổng.

Điều quan trọng là hợp đồng phải tái hiện được cùng kết quả nếu giao diện đổi cách sắp xếp dòng giảm. Vị trí hiển thị không được biến thành thứ tự nghiệp vụ.

### 4.4. Cơ sở ngưỡng khác cơ sở lợi ích

Ví dụ độc lập: giỏ có 800.000đ quần và 200.000đ áo sau giảm dòng. Chương trình cho toàn bộ hai loại góp ngưỡng 900.000đ nhưng chỉ áo được giảm 15%. Khi đủ điều kiện, lợi ích là 30.000đ, không phải 150.000đ. Khoản giảm chỉ phân bổ vào áo.

Cũng có thể chương trình cho một nhóm hàng làm điều kiện để một nhóm khác hưởng. Khi đó, bỏ một dòng góp ngưỡng trước nhận đơn có thể làm nhóm hưởng mất quyền; nhưng trả một dòng sau mua phải xử lý theo chính sách sau mua đã cam kết, không tự chạy lại giỏ hiện tại.

## 5. Chọn kế hoạch kết hợp rồi mới tính theo quan hệ phụ thuộc

### 5.1. Quyền kết hợp và thứ tự là hai hợp đồng riêng

Hai giảm 10% áp nối tiếp lên cùng cơ sở 1.000.000đ cho tiền còn lại 810.000đ, tương đương giảm 19% tiền gốc, không phải 20%. Nếu hợp đồng cho cả hai cùng tính trên tiền gốc, kết quả lại là 800.000đ. Không được dùng công thức của cách này để diễn giải quyền của cách kia.

Với một giảm cố định 100.000đ và một giảm 10% trên giỏ 1.000.000đ:

- Cố định trước, 10% sau: còn 900.000đ rồi giảm 90.000đ, cuối cùng 810.000đ.
- 10% trước, cố định sau: còn 900.000đ rồi giảm 100.000đ, cuối cùng 800.000đ.

Hai kế hoạch cùng có thể hợp lệ về mặt thiết kế. Người phân tích phải chọn theo chính sách được duyệt, không để thứ tự trả lời của hai dịch vụ quyết định kế hoạch nào thắng.

### 5.2. Thứ tự nên biểu diễn bằng quan hệ phụ thuộc

Nếu P2 dùng tiền sau P1, cần có kết quả P1 đã xác định cho cùng phiên bản giỏ. Nếu P1 không đủ điều kiện, tiền đầu vào P2 là kết quả với P1 bằng không theo hợp đồng; không được giữ số giảm P1 của phiên bản giỏ trước.

Nếu P1 phụ thuộc vào tiền sau P2 và P2 lại phụ thuộc vào tiền sau P1, chính sách đang có vòng lặp. Không được tự lặp tới khi “có vẻ ổn”, lấy phản hồi đến trước hoặc âm thầm dùng tổng cũ. Cần sửa hợp đồng thành quan hệ không vòng, hoặc thiết kế một cơ chế lựa chọn kế hoạch hữu hạn có tiêu chí, giới hạn và kết quả giải thích được. Trạng thái chưa phân xử không phải là không có ưu đãi.

### 5.3. Nhiều kế hoạch hợp lệ cần tiêu chí so sánh

Nếu chính sách cho chọn phương án tốt hơn, phải chốt tốt hơn theo khoản nào: tiền hàng, tổng gồm phí hay tổng nghĩa vụ đã xác định. Không thể so một phương án đã có phí giao với một phương án còn thiếu địa chỉ rồi gọi số thấp hơn là tổng có lợi nhất.

Mỗi kế hoạch phải được tính trọn với cùng dữ kiện, bao gồm ảnh hưởng tới ngưỡng phí và quyền quà. Không cộng mức giảm tốt nhất của kế hoạch A với quyền miễn phí giao chỉ tồn tại ở kế hoạch B nếu hai kế hoạch không cùng được áp dụng.

## 6. Công thức, trần và phân bổ phải cùng một nghĩa

Với ưu đãi P giảm theo tỷ lệ, có thể đặc tả đường tính như sau, với mọi ký hiệu đã được gắn phạm vi và phiên bản:

```text
Q_P = tổng đóng góp hợp lệ vào ngưỡng của P
B_P = tổng giá trị hợp lệ dùng tính lợi ích của P
Đạt_P = đủ điều kiện tham gia và Q_P thỏa phép so ngưỡng
D_tính_thử = tỷ_lệ_P × B_P
D_thực_áp = giới hạn và làm tròn theo hợp đồng
            trên D_tính_thử, trần_P và giá trị còn lại được phép giảm
```

Thứ tự giới hạn và làm tròn phải được ghi rõ, nhất là khi có bước tiền đặc biệt hoặc trần theo từng đơn vị lượng. Không dùng một công thức `min` chung nếu chương trình có trần ở nhiều cấp mà chưa xác định trần nào đã tiêu hao.

Sau khi chọn được **một tổng giảm có thẩm quyền**, mới phân bổ tổng đó xuống đúng tập hưởng. Nếu P2 dùng tiền sau P1 ở từng dòng, phải dùng phân bổ P1 đã chốt; không lấy tổng P1 chia đều tùy tiện. Hai cách phân bổ cùng khớp tổng có thể làm P2 khác nhau khi P2 chỉ áp lên một tập con.

Ví dụ độc lập: A và B đều có tiền 100.000đ. P1 giảm tổng 60.000đ. Nếu P1 phân bổ 30.000đ mỗi dòng, cơ sở P2 chỉ áp A còn 70.000đ. Nếu chính sách đúng của P1 là chỉ giảm A 60.000đ, cơ sở P2 chỉ còn 40.000đ. Tổng giỏ sau P1 đều là 140.000đ nhưng P2 giảm 10% A lần lượt là 7.000đ và 4.000đ. Vì vậy, không thể dùng tổng giỏ thay cho bằng chứng phân bổ.

### 6.1. Làm tròn và phần dư

Một cách chia có thể được chọn cho bài toán mẫu là lấy phần nguyên theo đơn vị tiền nhỏ nhất, rồi phân phối phần dư theo phần thập phân lớn nhất; đồng hạng dùng khóa dòng ổn định. Đây là chính sách mẫu, không phải quy tắc bắt buộc cho mọi cửa hàng.

Phải xác định khoản nào là tổng nguồn, tập nào nhận và số lượng nào nằm trong tập. Không để thứ tự dòng trên màn hình quyết định người nhận đồng dư. Nếu hoàn từng chiếc, cần phân bổ tiếp xuống lượng hoặc có quy tắc quyền tiền lũy kế ổn định, bảo đảm trả hết không dư và không hoàn vượt.

### 6.2. Trần có thể che giấu cơ sở sai

P giảm 12%, trần 100.000đ. Cơ sở đúng 890.000đ và cơ sở sai 940.000đ đều cho khoản thực áp 100.000đ vì cùng chạm trần. Một ca kiểm thử chỉ nhìn tổng sẽ không bắt được lỗi.

Cần có thêm ca độc lập dưới trần: cơ sở 650.000đ phải cho 78.000đ; nếu lỡ dùng 700.000đ thì ra 84.000đ. Đồng thời kiểm cả chính giá trị cơ sở và những dòng cấu thành nó, không chỉ so kết quả sau trần.

## 7. Sản phẩm mẫu: ba ưu đãi, hai cơ sở và hồ sơ từ giỏ tới hoàn

### 7.1. Dữ kiện và chính sách cố định

Cửa hàng Mộc bán trên một kênh, một nhà bán, bằng VND. Khách là thành viên hợp lệ; đủ tồn và đủ quyền dùng các chương trình ở nhánh cơ sở. Đơn giá đã là tiền hàng cuối về mặt thuế trong tình huống này; không có thuế cộng thêm. Mọi số tiền tính theo đồng nguyên.

| Dòng | Lượng | Đơn giá bán nền | Tiền hàng nền |
|---|---:|---:|---:|
| A — áo | 2 chiếc | 300.000đ | 600.000đ |
| B — túi | 1 chiếc | 400.000đ | 400.000đ |
| C — bình | 1 chiếc | 200.000đ | 200.000đ |
| Tổng | | | 1.200.000đ |

Các chương trình được phép đi cùng nhau đúng theo thứ tự dưới đây:

| Chương trình | Cơ sở xét điều kiện | Cơ sở tính quyền lợi | Quyền lợi và phạm vi |
|---|---|---|---|
| L10 | A đúng SKU và lượng mua hợp lệ | Tiền hàng nền A | Giảm 10% A |
| G94 | A+B sau L10 từ 900.000đ trở lên | A+B sau L10 | Giảm cố định 94.000đ, phân bổ theo tỷ trọng tiền A+B sau L10 |
| V10 | Thành viên hợp lệ; A+B sau L10, **trước G94**, từ 900.000đ trở lên | A+B **sau L10 và G94** | Giảm 10%, tối đa 100.000đ, phân bổ theo tiền còn lại của A+B |
| H | Toàn bộ A+B+C sau mọi giảm tiền hàng từ 1.000.000đ trở lên | Phí giao của nhóm duy nhất | Miễn phí giao 30.000đ nếu đạt; không đạt thì trả 30.000đ |

C không góp điều kiện và không hưởng G94/V10, nhưng được góp vào cơ sở H theo chính sách riêng. Không dùng mã hay số dư trả tiền nào để thay đổi các cơ sở này. Sau khi đơn đã được nhận và thu tiền, chính sách mẫu bảo lưu ưu đãi phần hàng giữ lại khi khách trả một phần; phí giao 30.000đ không hoàn trong nhánh trả sau giao được xét ở đây.

### 7.2. Tính L10 rồi lưu mốc sau giảm trực tiếp

- L10 giảm A: 600.000 × 10% = 60.000đ.
- A còn 540.000đ; B vẫn 400.000đ; C vẫn 200.000đ.
- Mốc A+B sau L10 là **940.000đ**.

Mốc 940.000đ vừa là cơ sở ngưỡng G94, vừa là cơ sở ngưỡng V10. Cả hai cần được ghi nhận bằng định nghĩa của chúng, không chỉ giữ một tổng tạm rồi ghi đè.

### 7.3. Tính G94 và phân bổ trước khi tính lợi ích V10

A+B đạt ngưỡng 900.000đ. G94 giảm 94.000đ, phân bổ theo tỷ trọng 540.000 : 400.000:

- A nhận 94.000 × 540.000 / 940.000 = 54.000đ.
- B nhận 94.000 × 400.000 / 940.000 = 40.000đ.
- A còn 486.000đ; B còn 360.000đ.
- A+B sau G94 là **846.000đ**.

V10 vẫn đạt ngưỡng vì cơ sở điều kiện của nó là 940.000đ. Không lấy 846.000đ để loại quyền mà chính sách cho xét trước G94.

### 7.4. Tính lợi ích V10 và phí giao

Cơ sở lợi ích V10 là 846.000đ. Khoản giảm 10% bằng 84.600đ, chưa chạm trần 100.000đ. Phân bổ theo tiền sau G94:

- A nhận 48.600đ; còn 437.400đ.
- B nhận 36.000đ; còn 324.000đ.
- C vẫn 200.000đ.

| Thành phần | A | B | C | Tổng |
|---|---:|---:|---:|---:|
| Tiền hàng nền | 600.000đ | 400.000đ | 200.000đ | 1.200.000đ |
| L10 | 60.000đ | 0đ | 0đ | 60.000đ |
| Sau L10 | 540.000đ | 400.000đ | 200.000đ | 1.140.000đ |
| G94 | 54.000đ | 40.000đ | 0đ | 94.000đ |
| Sau G94 | 486.000đ | 360.000đ | 200.000đ | 1.046.000đ |
| V10 | 48.600đ | 36.000đ | 0đ | 84.600đ |
| Tiền hàng cuối | 437.400đ | 324.000đ | 200.000đ | 961.400đ |

Đối chiếu: tổng giảm 60.000 + 94.000 + 84.600 = **238.600đ**; tiền hàng nền 1.200.000 − 238.600 = **961.400đ**.

H dùng 961.400đ, thấp hơn 1.000.000đ, nên không miễn phí giao. Tổng phải trả là **991.400đ**, gồm 961.400đ tiền hàng và 30.000đ phí giao. Nếu ở một nhánh thanh toán độc lập khách dùng 100.000đ thẻ quà tặng và 891.400đ thẻ ngân hàng, nghĩa vụ vẫn là 991.400đ; khoản 100.000đ không phải giảm thêm và không làm đổi kết quả H.

### 7.5. Một sai cơ sở có thể lan sang quyền phí

Nếu triển khai nhầm V10 xét ngưỡng sau G94, hệ thống sẽ thấy 846.000đ và từ chối V10. Tiền hàng khi đó là 1.046.000đ; H lại cho miễn phí giao. Tổng sai cuối cùng là **1.046.000đ**, chênh 54.600đ so với kết quả đúng 991.400đ.

Không được giải thích lỗi này như “thiếu đúng 84.600đ tiền mã”. Có hai quyết định sai khác nối tiếp: mất V10 và thay đổi quyền H. Muốn tìm nguyên nhân phải đối chiếu từng cơ sở cùng quan hệ phụ thuộc, không chỉ trừ hai tổng.

### 7.6. Bỏ dòng trước nhận khác trả dòng sau mua

Nhánh độc lập trước nhận: khách bỏ B, chỉ mua hai A và một C. A sau L10 là 540.000đ; cả G94 và V10 không đạt ngưỡng 900.000đ. Tiền hàng là 740.000đ, phí giao 30.000đ, tổng mới **770.000đ**. Hệ thống phải cho khách xác nhận tổng và quyền mới, không giữ 54.000đ/48.600đ giảm A từ giỏ cũ.

Nhánh sau mua: đơn O1 đã thu đủ 991.400đ và giao đủ theo bảng cơ sở. Hai A được phân bổ tiền hàng cuối bằng nhau, mỗi chiếc **218.700đ**. Khách được chấp thuận trả một A:

- Nghĩa vụ hoàn tiền hàng là 218.700đ, không phải 300.000đ hay 270.000đ.
- A giữ lại vẫn có thực trả 218.700đ; B giữ 324.000đ; C giữ 200.000đ; phí giữ 30.000đ.
- Tổng giữ 772.700đ cộng hoàn 218.700đ bằng đúng 991.400đ.

Không xét lại ngưỡng V10 trên lượng còn giữ để tự truy thu ưu đãi. Nếu khách trả B trong một nhánh độc lập khác, nghĩa vụ hoàn là 324.000đ và tổng giữ là 667.400đ, khác với tổng 770.000đ của giỏ bỏ B **trước** nhận. Hai nhánh không cộng dồn với nhau.

Chỉ ghi “đã hoàn” khi có kết quả thành công thực tế. Trong lúc yêu cầu hoàn đang chờ, quyền tiền tương ứng phải được giữ cho chính nghĩa vụ đó để lần gửi lại không tạo khoản hoàn thứ hai.

### 7.7. Gói quyết định đầu-cuối có thể bàn giao

Dùng đúng dữ kiện nhánh cơ sở mục 7.1–7.6: giỏ G1 phiên bản 7, L10/G94/V10/H theo các hợp đồng đã nêu, nhận toàn giỏ. Khách thanh toán toàn bộ bằng thẻ trong nhánh này, không dùng nhánh thẻ quà tặng độc lập. Khách xác nhận 991.400đ; các quyền tồn và chương trình đều được giữ hợp lệ tại lúc nhận O1. Sau thu đủ và giao đủ, một A được chấp thuận trả. RF1 là nghĩa vụ hoàn duy nhất cho lần trả ấy, ban đầu chưa có kết quả, sau đó được bên thanh toán xác nhận thành công. Các mã G1/O1/RF1 chỉ giúp nối bằng chứng, không tạo thêm giao dịch ngoài kịch bản.

| Quy tắc Given–When–Then | Đầu vào và sự kiện | Kết quả quan sát và bằng chứng phải giữ |
|---|---|---|
| CS-01 — Tính đúng tiền nhiệm | Cho G1/v7 đủ quyền; khi tính L10 rồi G94 rồi V10 | L10 = 60.000đ; G94 = 94.000đ. Lưu Q của V10 = 940.000đ, B của V10 = 846.000đ, thực áp V10 = 84.600đ và phân bổ A/B/C đúng bảng mục 7.4 |
| CS-02 — Chốt quyền và tổng | Cho khách xác nhận 991.400đ của G1/v7; khi chấp nhận toàn bộ giỏ | Một O1 có hàng 961.400đ, phí 30.000đ, quyền giữ tồn/suất hợp lệ và ảnh chụp chính sách. Nếu một quyền bắt buộc không giữ được thì không nhận một phần thay khách, không để tài nguyên còn lại bị giữ treo |
| CS-03 — Gửi lại | Cho O1 đã nhận; khi cùng mã/cùng nội dung được gửi lại, kể cả chương trình hiện tại đổi | Trả đúng O1 với trạng thái hiện tại; không tạo đơn, giữ tồn, tiêu suất hoặc thu thêm. Cùng mã nhưng đổi lượng phải báo xung đột nội dung, không dùng tổng cũ cho lượng mới |
| CS-04 — Thu và thực hiện | Cho O1 hợp lệ; khi bên thanh toán xác nhận thu 991.400đ rồi giao đủ | Ghi một khoản thu thực có tham chiếu; giữ lịch sử A = 437.400đ, B = 324.000đ, C = 200.000đ và phí 30.000đ. Thông báo thu lặp không làm tăng tiền đã thu |
| CS-05 — Chấp thuận trả | Cho O1 đã thu và giao đủ, chưa có hoàn; khi chấp thuận trả một A | RF1 có nghĩa vụ tiền hàng 218.700đ từ đúng một nửa dòng A; giữ quyền tiền này cho RF1 khi đang xử lý, chưa ghi đã hoàn. Phần giữ 772.700đ không bị xét lại ngưỡng V10/H |
| CS-06 — Kết quả hoàn | Cho RF1 đang chờ; khi nhận thành công 218.700đ rồi nhận lại cùng kết quả | Một khoản hoàn thành công 218.700đ; thu ròng 772.700đ. Cùng nghĩa vụ/tham chiếu không ghi lần hai; 772.700 + 218.700 = 991.400đ. Nếu chưa rõ kết quả thì tiếp tục đối soát RF1 thay vì mở nghĩa vụ mới |

**Vì sao chọn thiết kế này?**

1. **Giữ hai mốc riêng cho V10:** Q = 940.000đ trả lời quyền tham gia, B = 846.000đ trả lời số được giảm. Không mất quyền chỉ vì G94 đã hạ tiền, cũng không tính V10 trên khoản mà G94 đã giảm.
2. **Phân bổ tiền nhiệm trước ưu đãi tập con:** Lưu giảm L10/G94/V10 theo dòng để một chương trình chỉ áp A có đầu vào thật của A, không lấy tổng chia lại theo cảm tính.
3. **Đối chiếu cả phí và nghĩa vụ cuối:** H phụ thuộc tiền sau giảm hàng; mất V10 có thể đổi cả phí. Bảng nghiệm thu vì vậy kiểm cơ sở, khoản giảm, phí và tổng chứ không chỉ một cột tiết kiệm.
4. **Tách quyết định mới khỏi lịch sử O1:** G1 có thể thay đổi trước nhận, còn RF1 bám lượng và phân bổ O1 đã trả. Điều này bảo vệ quyền lợi khi giá, mã hoặc thứ tự giao diện đổi sau mua.

**Nhánh ngoại lệ độc lập — tiền nhiệm chưa xác định:** Giả sử G94 chưa có kết quả do chưa xác minh được quyền của nhóm hàng, các dữ kiện khác như mục 7.1. Không điền G94 = 0 chỉ để tính V10, vì B của V10 đang phụ thuộc G94; cả tiền hàng sau giảm và H cũng chưa đủ căn cứ để gọi là tổng cuối. Có thể chờ xác minh hoặc đề nghị một kế hoạch không G94/V10 nếu chính sách cho phép, nhưng phải tính trọn phí/quyền và xin xác nhận mới. Kết quả v7 đến muộn không được ghi đè v8 đã bỏ B. Đây không phải nhánh trả một A ở CS-05 và không được cộng tiền giữa hai nhánh.

## 8. Giữ đúng cơ sở qua các trạng thái giao dịch

```mermaid
flowchart TD
    A["Nhận yêu cầu cùng phiên bản giỏ"] --> B{"Đã xử lý cùng mã và nội dung?"}
    B -->|"Có"| C["Trả kết quả hiện có, không tính thành giao dịch mới"]
    B -->|"Chưa"| D["Xác định dòng, giá và ngữ cảnh có thẩm quyền"]
    D --> E{"Đủ dữ kiện và quyền kết hợp?"}
    E -->|"Chưa rõ hoặc xung đột"| F["Chờ kiểm tra, không hứa khoản giảm chắc chắn"]
    E -->|"Đủ"| G["Chọn kế hoạch và thứ tự không vòng"]
    G --> H["Tính, giới hạn và phân bổ từng tiền nhiệm"]
    H --> I["Chốt riêng cơ sở ngưỡng và lợi ích của P"]
    I --> J["Tính tiền cuối, thuế và phí theo phụ thuộc"]
    J --> K{"Khách xác nhận đúng bộ tiền và quyền còn đủ?"}
    K -->|"Không"| L["Báo thay đổi, không tự nhận tổng khác"]
    K -->|"Có"| M["Chấp nhận đơn với quyền tồn và ưu đãi nhất quán"]
    M --> N["Lưu phân bổ lịch sử cho thu, hủy và hoàn từng phần"]
```

Sơ đồ không quy định kiến trúc kỹ thuật. Điều cần nghiệm thu là kết quả chấp nhận chỉ tồn tại khi giá, ưu đãi, tồn và lựa chọn khách thuộc cùng một quyết định có căn cứ. Không nhất thiết mọi nguồn phải trả lời cùng thời điểm vật lý, nhưng không được lắp kết quả còn hiệu lực của giỏ cũ vào dòng và địa chỉ mới.

### 8.1. Dữ kiện chưa rõ khác với không đủ quyền

Nếu dịch vụ thành viên hoặc xác minh phương thức trả tiền chưa có kết quả, trạng thái P có thể là chưa xác định. Cửa hàng có thể cho khách đợi hoặc chủ động chọn mua không dùng P với tổng mới. Không tự bỏ P rồi thu tổng cao hơn dưới lần xác nhận cũ.

Tương tự, nếu P1 chưa được xác định, P2 dùng tiền sau P1 không được giả định P1 bằng không để chốt đơn, trừ khi có một nhánh dự phòng rõ ràng mà khách đã xác nhận.

### 8.2. Sau khi đã nhận đơn

Đơn cần giữ quyết định đã chấp nhận: phiên bản chính sách, cơ sở từng chương trình, khoản thực áp, phân bổ và trạng thái quyền. Chương trình hết hạn hôm sau không làm các khoản giảm lịch sử biến mất. Mở lại đơn không phải mở lại một giỏ mới để tính ưu đãi hôm nay.

Nếu sửa đơn đã nhận được cho phép, đó là một nghiệp vụ điều chỉnh có phạm vi, chênh tiền và xác nhận riêng. Không ghi đè lịch sử rồi dùng bản mới để giải thích khoản tiền đã thu.

## 9. Các ranh giới tiền dễ bị đưa nhầm vào cơ sở

### 9.1. Thuế

Cần ghi cơ sở tiền đã gồm hay chưa gồm thuế, khoản giảm làm thay đổi phần tiền nào và mức làm tròn ở đâu. Không cộng thuế lần hai vào giá đã gồm thuế. Với nhiều nhóm thuế, không gộp mọi tiền rồi áp một tỷ lệ chung chỉ vì ưu đãi được gọi là toàn giỏ.

Các quy tắc về thuế phải được xác nhận cho thị trường thực tế; bài này không đặt ra mức thuế hay nghĩa vụ chứng từ. Khi dùng một thị trường giả định để kiểm công thức, cần ghi rõ đó là giả định và giữ cùng cơ sở cho ca trước/sau ưu đãi.

### 9.2. Phí giao và giảm phí

“Đơn từ 1.000.000đ” phải nói có bao gồm phí hay không. Nếu quyền miễn phí được xét trên tổng đã cộng chính phí đó hoặc đã trừ chính quyền miễn phí đang xét, có thể tạo vòng lặp hoặc quyền không ổn định.

Giảm phí giao không tự làm giảm tiền hàng của tập hưởng P. Một ưu đãi tiền hàng có thể làm mất miễn phí giao; phải tính phụ thuộc theo chính sách, không bỏ qua chênh phí vì đã chọn chương trình có số giảm lớn hơn.

### 9.3. Nguồn trả tiền

Tiền từ số dư, thẻ quà tặng hoặc nhiều phương tiện trả tiền dùng để đáp ứng nghĩa vụ sau ưu đãi. Nếu chính sách không quy định khác, chúng không làm giảm cơ sở tiền hàng và không được cộng vào “tiết kiệm”. Điều kiện phương thức trả tiền của chương trình là một chiều đủ quyền riêng; chọn nhãn thẻ trên giao diện chưa chắc là bằng chứng đủ quyền.

### 9.4. Đồng tiền và lượng âm

Ngưỡng 100.000đ không được so với một tổng USD chỉ vì hệ thống đang hiển thị cả hai. Phải dùng cùng đồng tiền và quy tắc chuyển đổi có thẩm quyền của lần tính. Hoàn tiền sau mua bám nguyên tệ và phân bổ lịch sử phù hợp, không chạy lại tỷ giá của ưu đãi mới.

Dòng trả hàng âm, khoản bù tiền hoặc hàng tặng 0đ không được tùy tiện đưa vào cơ sở giỏ mới. Phải chốt chúng là giao dịch sau mua hay thành phần hợp lệ của lần mua hiện tại. Giá chưa biết không được biểu diễn như giá 0đ để làm lọt một phép tính.

## 10. Tranh chiếc cuối, suất cuối và yêu cầu gửi lại

### 10.1. Tính đủ điều kiện chưa phải đã có quyền dùng

Hai khách cùng có thể nhận bản xem trước đạt V10 trong khi chương trình chỉ còn một lượt. Lượt xem trước không phải quyền đã giữ, giống như nhìn thấy tồn bằng một không có nghĩa đã mua được chiếc cuối.

Tại điểm chấp nhận phải bảo vệ các bất biến:

- Tổng lượng được cam kết không vượt lượng hợp lệ có thể đáp ứng.
- Tổng quyền ưu đãi đang giữ hoặc đã dùng không vượt trần theo hợp đồng.
- Một quyền không bị đếm hai lần khi chuyển từ giữ tạm sang đơn đã trả tiền.
- Nếu không thể nhận một phần bắt buộc của kế hoạch, không để tồn hoặc suất còn lại bị giữ treo ngoài chính sách.

Nếu hết V10 nhưng hàng vẫn còn, cửa hàng có thể đề nghị một kế hoạch không V10. Đề nghị phải nêu tổng mới, quyền phí/quà thay đổi và cần xác nhận phù hợp; không tự thu theo kế hoạch thay thế.

### 10.2. Chống lặp theo ý định và nội dung

Cùng mã yêu cầu và cùng nội dung đã được chấp nhận phải nối về đúng đơn và quyết định cũ. Không chạy lại bảng ưu đãi hiện tại rồi tạo đơn, giữ tồn, tiêu lượt mã hoặc thu thêm lần nữa.

Cùng mã nhưng đổi lượng, người bán hoặc phương thức làm thay đổi quyền phải được nhận diện là xung đột nội dung, không mượn kết quả cũ để cho phần thêm hưởng quyền. Một mã mới cũng không cho phép nhận lại quyền một lần đã dùng; mã chống lặp và giới hạn nghiệp vụ là hai kiểm soát khác nhau.

### 10.3. Phản hồi cũ, hết hạn và tiền đến muộn

Phản hồi tính P2 cho giỏ phiên bản 7 không được ghi đè giỏ phiên bản 8 đã bỏ dòng góp ngưỡng. Kết quả gửi lại cho một đơn đã nhận có thể trình bày trạng thái hiện tại của đơn, nhưng không được làm mất căn cứ tiền lịch sử.

Hết hạn giữ ưu đãi không đồng nghĩa mọi đơn đã nhận đều mất ưu đãi. Phải phân biệt quyền của đơn còn chờ xác nhận với khoản tiền đã được chấp nhận theo chính sách. Nếu đơn đã kết thúc do hết hạn rồi tiền đến, ghi nhận khoản tiền thực tế, không tự phục hồi đơn và tái giữ chiếc cuối; theo dõi nghĩa vụ xử lý tiền tới kết quả.

## 11. Bảng quyết định và tiêu chí nghiệm thu

### 11.1. Bảng quyết định rút gọn

| Mã | Dữ kiện | Kết quả cần quan sát |
|---|---|---|
| D01 | P được phép đi cùng tiền nhiệm, dữ kiện đầy đủ | Tính P trên đúng mốc tiền đã định danh |
| D02 | P không được kết hợp với P1 | Chọn/đề nghị kế hoạch hợp lệ, không cộng cả hai |
| D03 | P xét ngưỡng trước P1 nhưng tính lợi ích sau P1 | Giữ hai cơ sở riêng, không dùng một tổng thay thế |
| D04 | P1 không đạt trên giỏ mới | Khoản P1 bằng không theo hợp đồng mới; không giữ phân bổ giỏ cũ |
| D05 | P1 chưa rõ, P2 phụ thuộc P1 | Chưa chốt P2 như đã có kết quả chắc chắn |
| D06 | Tập Q rộng hơn tập B | Hàng chỉ góp ngưỡng không bị nhận giảm ngoài quyền |
| D07 | Lợi ích tính thử vượt phần hưởng còn lại | Giới hạn theo hợp đồng, không tạo dòng âm hoặc tín dụng ngầm |
| D08 | Tổng P1 đúng nhưng phân bổ dòng sai | Chặn nghiệm thu vì cơ sở P2 theo tập con có thể sai |
| D09 | Hai cơ sở khác nhau cùng chạm trần | Kiểm thêm cơ sở và ca dưới trần, không chỉ kiểm tổng |
| D10 | Hết suất hoặc hết chiếc cuối khi chốt | Không chấp nhận vượt quyền; thay kế hoạch phải xác nhận mới |
| D11 | Gửi lại cùng ý định/nội dung | Trả giao dịch cũ, không thêm tác động hàng, suất hoặc tiền |
| D12 | Trả một phần đơn đã nhận | Dùng phân bổ lịch sử và chính sách sau mua, không tính lại giỏ mới |

### 11.2. Bộ tiêu chí nghiệm thu cụ thể

1. **Hai cơ sở riêng:** Với giỏ cơ sở mục 7, hệ thống ghi V10 có cơ sở điều kiện 940.000đ và cơ sở lợi ích 846.000đ, không chỉ ghi tổng giảm 84.600đ.
2. **Đúng tập hàng:** C không góp ngưỡng G94/V10 và không nhận phân bổ của chúng; vẫn được góp vào H theo chính sách riêng.
3. **Đúng tiền nhiệm:** G94 dùng phân bổ sau L10; V10 dùng tiền sau G94 cho lợi ích nhưng không dùng nó cho ngưỡng.
4. **Đúng tổng và thành phần:** Kết quả cơ sở là tiền hàng 961.400đ, phí 30.000đ, tổng 991.400đ; các dòng và từng khoản giảm đối chiếu khớp bảng.
5. **Không đếm giảm hai lần:** Giá đầu vào đã chọn và L10 chỉ được trừ theo hợp đồng một lần; nhãn giá thành viên không tự sinh thêm một khoản giảm.
6. **Chính xác tại ngưỡng:** Với cơ sở V10 lần lượt 899.999đ, 900.000đ và 900.001đ, phép so “từ” cho kết quả không đạt, đạt, đạt; các dữ kiện khác giữ độc lập và hợp lệ.
7. **Trần không che lỗi:** Có ca dưới trần chứng minh 12% của 650.000đ là 78.000đ, không dùng nhầm 700.000đ; có ca chạm/vượt trần để kiểm khoản thực áp.
8. **Giới hạn phần hưởng:** Với ví dụ 500.000đ đã giảm 450.000đ ở mục 4.1, ưu đãi tiếp theo không làm dòng âm hoặc tạo quyền tiền mặt ngoài chính sách.
9. **Quyền kết hợp:** Một kế hoạch chứa hai ưu đãi loại trừ bị nhận diện trước khi chốt; không tùy thứ tự phản hồi mà chọn kết quả.
10. **Phụ thuộc hợp lệ:** Cấu hình có vòng lặp được báo chưa thể xác định kế hoạch; hệ thống không lấy tổng của giỏ cũ để tránh vòng.
11. **Dữ kiện chưa rõ:** Mất kết quả xác minh thành viên không tự được gọi là không đủ quyền; nếu khách chọn mua không mã thì cần bộ tiền mới được xác nhận.
12. **Giỏ thay đổi:** Bỏ B trước nhận trong mục 7.6 cho tổng 770.000đ và không giữ các phần giảm A từ G94/V10.
13. **Giữ đúng nguồn tiền:** Dùng 100.000đ thẻ quà tặng và 891.400đ thẻ ở nhánh độc lập không làm thay đổi tiền hàng hoặc quyền H.
14. **Phản hồi cũ:** Kết quả phiên bản 7 không ghi đè phiên bản 8; thao tác chốt không dùng bộ tiền mà khách chưa xác nhận.
15. **Chiếc/suất cuối:** Hai yêu cầu song song không cùng nhận vượt tồn hoặc suất; phía không được nhận không bị thu theo bộ tiền chưa được chấp nhận.
16. **Gửi lại:** Cùng mã/cùng nội dung trả đúng đơn, phân bổ và quyền đã có; cùng mã/khác nội dung được xử lý xung đột, không tăng giữ hoặc tiêu lượt.
17. **Hoàn lịch sử:** O1 đã thu và giao đủ, trả một A được chấp thuận thì nghĩa vụ hoàn tiền hàng là 218.700đ; phần giữ vẫn 772.700đ, không xét lại ngưỡng như giỏ mới.
18. **Kết quả tiền bất đồng bộ:** Yêu cầu hoàn đang chờ chưa được ghi đã hoàn; xác nhận thành công gửi hai lần chỉ ghi một khoản 218.700đ cho cùng nghĩa vụ, tổng hoàn không vượt quyền lịch sử.

Bằng chứng nghiệm thu nên lưu bộ giỏ, phiên bản chính sách, từng tập Q/B/A, giá trị cơ sở, khoản giảm tính thử/thực áp, phân bổ và quyết định chấp nhận. Chỉ lưu ảnh tổng cuối không đủ để chứng minh P2 đã dùng đúng cơ sở.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách sửa |
|---|---|---|
| Gọi mọi thứ là “tiền sau giảm” | Ngưỡng và lợi ích dùng khác chính sách | Định danh mốc và tiền nhiệm của từng cơ sở |
| Ngưỡng bằng cơ sở nhân tỷ lệ | Giảm vào hàng chỉ góp điều kiện | Tách Q, B và A tới phần lượng |
| Thứ tự hiển thị là thứ tự tính | Đổi giao diện làm đổi tiền | Chốt đồ thị phụ thuộc bằng ID/phiên bản |
| Có thứ tự nghĩa là được kết hợp | Áp đồng thời các quyền loại trừ | Kiểm kế hoạch hợp lệ trước công thức |
| Tổng P1 đúng là phân bổ thế nào cũng được | P2 trên tập con và hoàn từng phần sai | Kiểm cả khoản phân bổ từng dòng/lượng |
| Trần che hết sai cơ sở nên coi là đạt | Lỗi chỉ lộ khi giỏ nhỏ hoặc đổi cấu hình | Kiểm giá trị cơ sở và ca dưới trần |
| Chưa xác minh được thì mặc định không ưu đãi | Khách bị thu tổng cao hơn lần xác nhận | Có trạng thái chưa rõ và nhánh lựa chọn có xác nhận |
| Ưu đãi dư tạo tiền âm hoặc số dư | Phát sinh quyền tiền không được phê duyệt | Giới hạn đúng tập hưởng và chính sách phần dư |
| Tiền thẻ quà tặng là giảm giá | Sai cơ sở ngưỡng, thổi phồng tiết kiệm | Tách nghĩa vụ tiền và nguồn trả |
| Xem trước đạt thì đã giữ được suất | Nhiều khách cùng tiêu lượt cuối | Bảo vệ quyền tại điểm cam kết |
| Trả hàng là dựng lại giỏ còn giữ | Thu hồi ưu đãi hoặc hoàn sai tiền lịch sử | Dùng phân bổ gốc và chính sách sau mua |
| Timeout nghĩa là thất bại chắc chắn | Gửi thêm lệnh thu/hoàn gây trùng | Theo dõi cùng nghĩa vụ, tham chiếu và kết quả thực tế |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập, không cộng tiền, số lượt hoặc kết quả của bài này vào bài khác. Các số tiền là giả định; không có thuế cộng thêm ngoài dữ kiện đã nêu.

### Bài 1. Ngưỡng trước tiền nhiệm, lợi ích sau tiền nhiệm

Giỏ có một X giá nền 400.000đ và một Y giá nền 600.000đ. L giảm 25% chỉ X. G được dùng cùng L, giảm cố định 90.000đ trên X+Y sau L nếu cơ sở đó từ 850.000đ trở lên; G phân bổ theo tỷ trọng tiền sau L. R được dùng cùng L/G, xét ngưỡng X+Y sau L **trước G** từ 850.000đ, rồi giảm 20% X+Y **sau G**, tối đa 150.000đ. R phân bổ theo tiền sau G. Miễn phí giao nếu tiền hàng sau tất cả giảm từ 700.000đ; nếu không thì phí 20.000đ. Khách đủ mọi điều kiện và quyền dùng, chỉ có một nhà bán.

1. Tính riêng cơ sở ngưỡng và cơ sở lợi ích R, các khoản giảm, tiền từng dòng và tổng phải trả.
2. Nếu triển khai nhầm ngưỡng R theo tiền sau G thì kết quả sai là gì, kể cả phí?
3. Đơn đúng đã trả đủ và giao đủ. Y được chấp thuận trả, chính sách bảo lưu ưu đãi phần giữ lại và không hoàn phí giao. Xác định nghĩa vụ hoàn và tổng giữ. Không tính lại giỏ như lần mua mới.

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. L giảm X 100.000đ; X còn 300.000đ, Y 600.000đ, tổng sau L 900.000đ. G đạt và chia 30.000đ cho X, 60.000đ cho Y; còn X 270.000đ và Y 540.000đ, tổng 810.000đ. R xét ngưỡng trên 900.000đ nên đạt; lợi ích trên 810.000đ là 162.000đ nhưng bị giới hạn thành 150.000đ. Chia R: X 50.000đ, Y 100.000đ. Tiền cuối X 220.000đ, Y 440.000đ, tổng hàng 660.000đ; chưa đạt miễn phí 700.000đ nên cộng 20.000đ, phải trả **680.000đ**. Tổng giảm hàng là 340.000đ, khớp 1.000.000 − 660.000.
2. Nếu dùng cơ sở ngưỡng 810.000đ sau G, R bị từ chối sai. Tiền hàng 810.000đ lại đạt miễn phí giao; tổng sai **810.000đ**, cao hơn kết quả đúng 130.000đ. Không chỉ ghi “thiếu 150.000đ giảm R” vì quyền phí cũng đã đổi.
3. Nghĩa vụ hoàn Y là **440.000đ** sau khi việc trả được chấp thuận, chỉ ghi đã hoàn khi có kết quả thực tế. Tổng giữ X 220.000đ cộng phí 20.000đ là 240.000đ. Giữ 240.000 + hoàn 440.000 = thu gốc 680.000đ. Không lấy 540.000đ trước R hoặc 600.000đ giá nền để hoàn.

</details>

### Bài 2. Tập góp rộng, tập hưởng hẹp

Giỏ có hai A, mỗi chiếc 100.000đ, và một B giá 200.000đ. P1 giảm cố định 80.000đ chỉ cho dòng hai A; không giảm B. P2 được dùng cùng P1: xét ngưỡng toàn bộ A+B **sau P1** từ 300.000đ, nhưng chỉ giảm **50% B sau P1**, tối đa 200.000đ mỗi giỏ. Không phí, không thuế cộng thêm. Không có giới hạn suất trong ca này.

1. Tính cơ sở ngưỡng P2, cơ sở lợi ích P2, khoản giảm và tiền cuối từng dòng.
2. Một đặc tả lấy 50% của tổng sau P1 để tính P2 rồi trừ vào B. Chỉ rõ số tiền sai và vì sao tổng còn không âm vẫn chưa đúng.
3. Nếu khách dùng 50.000đ số dư và phần còn lại bằng thẻ, số phải thu thẻ là bao nhiêu? Việc đó có làm cơ sở P2 đổi không?
4. Nhánh độc lập: khách bỏ toàn bộ A trước chốt, chỉ mua B. Tính lại quyền P2 và tổng cần xác nhận.

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. Tiền nền A 200.000đ, B 200.000đ. Sau P1: A 120.000đ, B 200.000đ; cơ sở ngưỡng P2 là **320.000đ**, đạt 300.000đ. Cơ sở lợi ích chỉ là **200.000đ của B**; P2 giảm 100.000đ, dưới trần. Tiền cuối A 120.000đ, B 100.000đ, tổng **220.000đ**.
2. Cách sai lấy 50% × 320.000 = 160.000đ, giảm B còn 40.000đ, tổng thành 160.000đ. Cả tiền dòng và tổng vẫn không âm nhưng khách nhận thừa 60.000đ vì A chỉ góp ngưỡng, không làm cơ sở hưởng P2. Kiểm trần hoặc chặn âm không thay thế kiểm phạm vi.
3. Thẻ thu **170.000đ**, số dư đáp ứng 50.000đ; tổng nguồn bằng nghĩa vụ 220.000đ. Số dư không phải ưu đãi, không làm đổi cơ sở ngưỡng 320.000đ hay cơ sở lợi ích 200.000đ.
4. Khi bỏ A trước chốt, P1 không còn phần hưởng. B chỉ góp 200.000đ, không đạt ngưỡng 300.000đ của P2. Tổng mới **200.000đ**; khách cần xác nhận theo giỏ mới. Không giữ P2 bằng kết quả của giỏ có A.

</details>

### Bài 3. Từ cơ sở đúng đến cam kết không bị lặp

Giỏ độc lập có một X giá 600.000đ và một Y giá 400.000đ. L giảm 10% X. P giảm cố định 100.000đ nếu toàn giỏ sau L từ 900.000đ, phân bổ theo tiền sau L; P được dùng cùng L. Tồn X khả dụng chỉ còn một, chương trình P chỉ còn một lượt; Y đủ tồn. Hai khách K1/K2 cùng xem được giỏ này. Chính sách nhận toàn bộ giỏ; thất bại một quyền bắt buộc thì không nhận một phần thay khách. Không phí hoặc thuế cộng thêm.

Để không mất thời gian ở phép chia, phân bổ đúng của P được cho sẵn: X 57.447đ, Y 42.553đ, tổng 100.000đ. Sau mua, bảo lưu ưu đãi phần giữ lại; trả Y được chấp thuận thì hoàn theo phân bổ lịch sử. Mỗi nghĩa vụ tiền có tham chiếu riêng; chưa rõ kết quả không được tạo nghĩa vụ trùng.

1. Tính cơ sở P và tiền cuối từng dòng/tổng. Xác định số được hoàn nếu Y được trả sau mua.
2. Viết kết quả nghiệp vụ khi hai khách cùng chốt chiếc và lượt cuối. Có được tự nhận đơn của người thua với tổng không P không?
3. K1 đã nhận đơn O1, gửi lại cùng mã/cùng nội dung; sau đó gửi cùng mã nhưng tăng lượng X lên hai. Hai lần đó phải xử lý khác nhau thế nào?
4. Y đã được chấp thuận trả, yêu cầu hoàn đang chờ rồi xác nhận thành công đến hai lần. Nêu số tiền được ghi nhận, quyền đang chờ và bằng chứng cần đối chiếu.

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Sau L, X 540.000đ, Y 400.000đ; cơ sở P **940.000đ**, đủ ngưỡng. Sau phân bổ P, X **482.553đ**, Y **357.447đ**, tổng **840.000đ**. Nghĩa vụ hoàn Y là **357.447đ**; phần X giữ nguyên 482.553đ. Không lấy giá nền Y 400.000đ hoặc chia đều P 50.000đ cho mỗi dòng.
2. Tối đa một giỏ được chấp nhận với X và lượt P theo chính sách, không tạo hai đơn cùng cam kết chiếc cuối hoặc tiêu hai lượt. Việc giữ các quyền phải nhất quán; không để phía thất bại giữ treo phần tài nguyên còn lại. Có thể đề nghị mua theo kế hoạch khác nếu hợp lệ, nhưng tổng không P là 940.000đ và cần xác nhận mới, không tự nhận/thu thay khách.
3. Cùng mã/cùng nội dung trả về O1 và quyết định đã có, không thêm đơn, tồn giữ, lượt P hoặc khoản thu. Cùng mã/tăng lượng là xung đột nội dung, không lấy O1 hợp thức hóa phần X thứ hai. Một ý định mới phải qua quyền tồn, ưu đãi và xác nhận riêng; không được cấp lại lượt đã dùng.
4. Khi hoàn đang chờ, giữ quyền 357.447đ cho đúng nghĩa vụ trả Y, hiển thị đang xử lý và theo dõi cùng tham chiếu. Chỉ sau bằng chứng thành công mới ghi một khoản hoàn 357.447đ; thông báo thành công lặp không tăng lũy kế. Đối chiếu dòng/lượng gốc, phân bổ P, khoản thu O1, nghĩa vụ trả Y, tham chiếu xử lý và kết quả thực tế. Phần giữ 482.553đ cộng hoàn 357.447đ khớp thu 840.000đ.

</details>

### Bài 4. Thiết kế hai cơ sở và bắt lỗi bị quyền phí che một phần

Ca độc lập, VND nguyên đồng, không thuế cộng thêm, thu toàn bộ bằng thẻ. A của S1 gồm hai chiếc giá nền 250.000đ/chiếc; B của S1 gồm một chiếc 400.000đ; C của S2 gồm một chiếc 300.000đ. L20 giảm 20% chỉ A. G80 được kết hợp L20: xét A+B của S1 sau L20 từ 800.000đ, giảm cố định 80.000đ vào A+B theo tỷ trọng tiền sau L20. V10 được kết hợp L20/G80: xét A+B của S1 sau L20 **trước G80** từ 800.000đ, nhưng chỉ giảm 10% **A sau G80**, tối đa 50.000đ mỗi giỏ. H xét toàn bộ A+B+C sau mọi giảm tiền hàng từ 1.000.000đ để miễn phí giao; không đạt thì phí 20.000đ. Không có giảm khác. Đủ tồn và quyền ở ca cơ sở; mỗi chiếc A nhận phần phân bổ bằng nhau. Sau mua, bảo lưu ưu đãi phần giữ, không hoàn phí giao.

1. Lập bảng từng dòng qua L20, G80, V10; ghi riêng Q/B của V10, quyền H và tổng phải trả.
2. Nếu dùng nhầm A+B sau G80 để xét ngưỡng V10, tổng sai là bao nhiêu? Vì sao sai giảm 36.000đ nhưng chênh tổng không phải 36.000đ?
3. Nhánh trước nhận độc lập: khách bỏ C. Tính tổng mới và nêu cần xác nhận điều gì. Có giữ nguyên quyền miễn phí từ phép tính sai ở câu 2 không?
4. Đơn đúng ca cơ sở đã được thu đủ và giao đủ. Một A được chấp thuận trả, chưa có hoàn nào. Xác định nghĩa vụ hoàn, phần giữ và xử lý khi kết quả hoàn chưa rõ rồi được gửi thành công hai lần.
5. Đề xuất tối thiểu ba ca nghiệm thu ngoài ca cơ sở: một ca phát hiện sai cơ sở lợi ích khi trần che một phần chênh lệch, một ca phản hồi giỏ cũ và một ca suất V10 cuối. Không tự thu theo phương án thay thế.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. A nền 500.000đ, L20 giảm 100.000đ nên A còn 400.000đ; B 400.000đ, C 300.000đ. Q của G80 và V10 cùng là 800.000đ, đạt tại dấu bằng. G80 chia A 40.000đ, B 40.000đ; còn A 360.000đ, B 360.000đ. B của V10 chỉ là 360.000đ của A, không phải tổng S1 720.000đ. V10 giảm 36.000đ, dưới trần 50.000đ; cuối A **324.000đ**, B **360.000đ**, C **300.000đ**. Tiền hàng **984.000đ**, H không đạt, cộng phí 20.000đ thành **1.004.000đ**. Tổng giảm 100.000 + 80.000 + 36.000 = 216.000đ; nền 1.200.000 − 216.000 = 984.000đ.
2. Cơ sở ngưỡng sai 720.000đ làm mất V10. Tiền hàng sai 1.020.000đ lại được miễn phí H, nên tổng sai **1.020.000đ**, cao hơn đúng **16.000đ**. Khoản giảm bị mất 36.000đ được bù một phần bởi phí 20.000đ bị miễn sai; chỉ kiểm chênh tổng sẽ không định vị được hai quyết định.
3. Bỏ C không đổi Q/B của các ưu đãi S1. A 324.000đ và B 360.000đ, tổng hàng 684.000đ, phí 20.000đ, tổng **704.000đ**. Cần xác nhận đúng giỏ không C và bộ tiền/quyền mới; không mang miễn phí từ một phép tính sai hoặc từ phiên bản khác sang. C chỉ góp H, không được dùng để giữ quyền V10.
4. Một A có thực trả 324.000/2 = **162.000đ**. Nghĩa vụ hoàn 162.000đ và phần giữ **842.000đ**, gồm A còn lại 162.000đ, B 360.000đ, C 300.000đ, phí 20.000đ. Đối chiếu 842.000 + 162.000 = 1.004.000đ. Khi chưa rõ, giữ quyền 162.000đ cho cùng nghĩa vụ/tham chiếu, không ghi đã hoàn hoặc mở yêu cầu tiền độc lập. Xác nhận thành công lặp chỉ ghi một khoản 162.000đ; không xét lại ngưỡng hay giá hiện hành.
5. **Ca cơ sở lợi ích:** nếu dùng nhầm 720.000đ của A+B, 10% là 72.000đ rồi bị chặn thành 50.000đ, vẫn sai 14.000đ so với 36.000đ; kiểm tập hưởng A và cơ sở 360.000đ, không chỉ trần. **Ca phiên bản:** phản hồi của giỏ v1 có C đến sau v2 đã bỏ C không được khôi phục C/phí/quyền cũ hoặc cho chốt tổng 1.004.000đ dưới xác nhận v2. **Ca suất cuối:** hai khách cùng có bản xem trước đạt V10 nhưng chỉ tối đa một quyền được nhận; phía hết suất phải được thông báo và chỉ mua phương án khác sau xác nhận bộ tiền/quyền mới. Các ca độc lập, không cộng lũy kế với lần hoàn câu 4.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “sau giảm” chưa đủ để định nghĩa cơ sở của một ưu đãi?
2. Một dòng góp ngưỡng nhưng không hưởng giảm có được nhận phân bổ để cân tổng không?
3. Quyền kết hợp và quan hệ tiền nhiệm khác nhau thế nào?
4. Vì sao hai ca đều chạm trần chưa chứng minh cơ sở đúng?
5. Nếu tiền nhiệm chưa rõ, có thể mặc định bằng không rồi chốt ưu đãi sau nó không?
6. Khi chương trình đã hết hạn, vì sao đơn cũ vẫn cần giữ căn cứ phân bổ và trạng thái hoàn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cần định danh khoản nào đã trừ, trên tập dòng/lượng nào và phiên bản nào. Tổng “sau giảm” của toàn giỏ có thể khác tiền của tập con được hưởng và khác cơ sở dùng xét ngưỡng.
2. Không. Tập phân bổ phải phù hợp quyền hưởng; dùng hàng chỉ góp điều kiện để nhận giảm làm sai cơ sở của chương trình kế tiếp và tiền hoàn, dù tổng cộng vẫn khớp.
3. Quyền kết hợp xác định các chương trình được cùng tồn tại trong kế hoạch. Quan hệ tiền nhiệm xác định kết quả nào là đầu vào của phép tính sau; cho phép kết hợp không tự chỉ ra dùng tiền trước hay sau khoản kia.
4. Trần có thể ép hai kết quả tính thử khác nhau về cùng khoản thực áp. Cần kiểm giá trị cơ sở, tập cấu thành và ca dưới trần để lộ sai lệch bị che.
5. Không mặc định như vậy để nhận đơn. Chưa rõ không đồng nghĩa không đạt; phải chờ hoặc theo nhánh dự phòng được định nghĩa, tính trọn bộ tiền và nhận xác nhận phù hợp trước cam kết.
6. Hết hạn chỉ tác động quyền mới theo hợp đồng, không xóa thực trả đã được nhận. Khoản hoàn phải bám dòng/lượng gốc và nghĩa vụ đang xử lý, để không thu hồi ưu đãi tùy tiện hoặc hoàn trùng khi kết quả đến muộn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ưu đãi có Q/B/A, đơn vị lượng, nhà bán và cơ sở tiền được định nghĩa riêng, không dùng nhãn “tổng sau giảm” thiếu nghĩa.
- [ ] Cơ sở ngưỡng và cơ sở lợi ích ghi rõ tiền nhiệm, phiên bản và các khoản không góp; có ca hai cơ sở khác nhau.
- [ ] Quyền kết hợp được kiểm trước khi thực hiện thứ tự tính; cấu hình vòng hoặc xung đột không được tự chốt như không ưu đãi.
- [ ] Phân bổ tiền nhiệm được chốt tới đúng tập hưởng trước khi chương trình sau dùng đầu vào của tập con.
- [ ] Ca ngay dưới, bằng và trên ngưỡng dùng đúng phép so và cấp làm tròn; có ca dưới trần để bắt cơ sở sai.
- [ ] Lợi ích thực áp không vượt trần hoặc giá trị còn lại của phần được giảm; phần dư không thành tiền mặt hay tín dụng ngầm.
- [ ] Phí giao được tính lại theo đúng lớp tiền đã quy định; bộ bằng chứng phát hiện cả lỗi ưu đãi lẫn lỗi quyền phí nối tiếp.
- [ ] Thuế, tiền tệ và nguồn thanh toán giữ đúng vai trò; giá thiếu hoặc dữ kiện chưa rõ không được biến thành số không chắc chắn.
- [ ] Đổi giỏ và phản hồi đến muộn không trộn Q/B/phân bổ của hai phiên bản; tổng thay thế chỉ được nhận sau xác nhận đúng.
- [ ] Hai khách tranh tồn hoặc suất cuối không tạo cam kết vượt quyền; nhánh thất bại không để tài nguyên bắt buộc giữ treo.
- [ ] Cùng mã/cùng nội dung trả giao dịch cũ; cùng mã/khác nội dung bị phát hiện, không thêm đơn, giữ, tiêu suất hay thu tiền.
- [ ] Hủy/trả một phần bám phân bổ lịch sử; nghĩa vụ hoàn đang chờ có quyền riêng, kết quả lặp không tăng hoàn lũy kế.

## Kết luận và gói bàn giao

Cơ sở tính khuyến mãi cần tồn tại như một quyết định có thể giải thích: **tập nào góp, lớp tiền nào được dùng, tiền nhiệm nào đã trừ, tập nào hưởng và phiên bản nào đã được chấp nhận**. Khi các đầu vào ấy rõ, phép tính trên giỏ, quyền lúc chốt và tiền hoàn của từng phần đơn mới cùng nói một sự thật.

## Tài liệu tham khảo

Các nguồn sau dùng đối chiếu khái niệm và ví dụ nền tảng cụ thể; không biến thứ tự, ngưỡng hay chính sách hoàn của cửa hàng Mộc thành mặc định Shopify/Stripe. Khi triển khai cần xác nhận năng lực, cấu hình và phiên bản đang dùng.

1. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra cứu quyền kết hợp, lớp ưu đãi và cơ sở áp dụng sau ưu đãi sản phẩm; đối chiếu vì sao các lớp giảm khác nhau có thứ tự/cơ sở riêng.
2. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount). Tra cứu phạm vi hàng góp điều kiện, mức tối thiểu và phân biệt nguồn trả bằng thẻ quà tặng/số dư với tiền dùng xét điều kiện.
3. [Shopify Storefront API — DiscountAllocation](https://shopify.dev/docs/api/storefront/latest/objects/DiscountAllocation). Tra cứu khoản giảm thực phân bổ cho dòng hàng hoặc dòng phí, cùng liên kết về chương trình tạo ra khoản đó.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn từng phần, giới hạn tổng hoàn và kết quả đang chờ/thất bại để tách nghĩa vụ hoàn khỏi thao tác gửi yêu cầu.
