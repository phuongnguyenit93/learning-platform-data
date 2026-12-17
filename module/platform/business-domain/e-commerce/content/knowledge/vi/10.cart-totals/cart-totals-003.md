# Xác định thứ tự áp dụng giá, ưu đãi, thuế và phí

> **Trọng tâm:** Đặc tả thứ tự phụ thuộc giữa chọn giá, quyền ưu đãi, phân bổ, thuế và phí cho đúng phiên bản giỏ và từng dòng mua. **Nguyên tắc cốt lõi:** Mỗi quyết định chỉ dùng đầu vào đủ căn cứ; tổng đã chấp nhận phải đối chiếu được tới lịch sử từng dòng khi gửi lại, hủy hoặc trả một phần.

## Mục tiêu học tập

- Thiết kế đồ thị phụ thuộc cho tiền hàng, ưu đãi, thuế và phí thay vì áp một chuỗi cố định cho mọi cửa hàng.
- Xác định tập xét ngưỡng, tập nhận giảm và quyền kết hợp để một chương trình không tự bật/tắt trong cùng lần tính.
- Tính và đối chiếu các mốc G0, G1, G2, thuế từng thành phần và tổng nghĩa vụ của giỏ nhiều dòng.
- Kiểm chứng phân bổ và làm tròn để khoản hoàn của từng lượng trả bảo toàn số thực trả lịch sử.
- Thiết kế kết quả nghiệm thu cho phản hồi cũ, tranh chiếc cuối, gửi lại yêu cầu và dữ kiện tính phí/thuế chưa đủ.

Cùng một giỏ gồm hai áo và một túi có thể cho ra nhiều tổng tiền khác nhau nếu đội phát triển hiểu khác nhau về thời điểm xét ngưỡng ưu đãi, cơ sở tính thuế hoặc tiền hàng dùng để tính phí giao. Sai khác này không nhất thiết do phép cộng sai. Nó thường bắt đầu từ một câu chưa đủ rõ như “giảm 10%, áp mã rồi tính thuế và phí”.

Bài học tập trung vào việc biến câu đó thành **một hợp đồng tính tiền có thể tái hiện cho đúng giỏ và từng dòng đơn hàng**. Đầu ra cần giải thích được: giá nào thắng, ưu đãi nào được dùng, khoản giảm nằm ở dòng nào, thuế tính trên cơ sở nào, phí được quyết định từ dữ kiện nào và tổng đã xác nhận được bảo toàn ra sao khi có hủy hoặc trả một phần.

Các mức thuế, ngưỡng, phí và chính sách trong bài đều là **giả định học tập**, không phải mô tả pháp luật hay mặc định của một nền tảng. Khi triển khai thực tế, người phân tích phải dùng chính sách đã được chủ sở hữu nghiệp vụ xác nhận và quy tắc thuế phù hợp với thị trường đó.

## 1. Đầu ra cần chốt: một đồ thị phụ thuộc, không chỉ một danh sách bước

Một cách nói phổ biến là:

```text
Giá → Giảm giá → Thuế → Phí → Tổng tiền
```

Chuỗi này có thể dùng để giới thiệu nhưng chưa đủ để triển khai. Phí giao có thể chịu thuế, nên phải xác định phí trước khi tính phần thuế của phí. Một mã miễn phí giao cần biết phương án giao và phí gốc. Một mã giảm tiền hàng có thể được xét ngưỡng trước khi giảm nhưng tính số giảm sau ưu đãi dòng. Cùng một sản phẩm có thể có giá đã gồm thuế, khiến việc “cộng thuế” lần nữa trở thành lỗi.

Vì vậy, thứ tự đúng là **thứ tự mà mỗi quyết định đã có đủ đầu vào**, không phải một chuỗi áp dụng giống nhau cho mọi cửa hàng.

Một hợp đồng tối thiểu cần nêu:

| Quyết định | Phải biết trước | Phải xuất ra |
|---|---|---|
| Chọn giá áp dụng | Biến thể, nhà bán/chào bán, lượng, kênh, nhóm khách, thị trường, thời điểm hoặc báo giá còn hiệu lực | Nguồn giá, phiên bản, đơn vị, cơ sở thuế và đơn giá |
| Chọn ưu đãi dòng | Giá áp dụng, hàng đủ điều kiện, quyền khách, lượng hợp lệ | Số giảm từng dòng và lý do áp/không áp |
| Xét ưu đãi cấp giỏ | Cơ sở ngưỡng đã quy định, phạm vi hàng, quyền dùng và quy tắc kết hợp | Kế hoạch ưu đãi được chấp thuận |
| Phân bổ giảm cấp giỏ | Số giảm đã chốt, tập dòng nhận phân bổ, trọng số, cách làm tròn | Giảm phân bổ cho từng dòng/lượng |
| Chọn phí | Địa chỉ, phương án giao, nhóm giao, tiền hàng ở mốc được quy định, ưu đãi phí | Phí gốc, giảm phí và phí còn phải trả |
| Tính thuế | Cơ sở giá/giảm/phí của từng thành phần và ngữ cảnh thuế | Thành phần trước thuế, thuế và sau thuế |
| Chốt tổng và nguồn trả | Các thành phần tiền đã xác định, nguồn thanh toán được chọn | Nghĩa vụ trả, cách tài trợ và tiền còn cần thu |

Không nhất thiết ép mọi nhóm giao chạy cùng một bước đồng thời. Điều quan trọng là mỗi kết quả tổng hợp dùng cùng một phiên bản ngữ cảnh và không dùng lại đầu vào đã lỗi thời.

## 2. Chọn giá của đúng lựa chọn mua trước khi tính ưu đãi

### 2.1. Một dòng tiền phải có đúng căn cước

“Áo A” là chưa đủ. Một dòng tính tiền cần ít nhất mã biến thể, chào bán hoặc nhà bán, quy cách bán, đơn vị tiền và số lượng. Hai dòng cùng sản phẩm cha nhưng khác cỡ, khác nhà bán hoặc khác cam kết giá không được tự ghép để dùng một giá thấp nhất.

Giá trên thẻ tìm kiếm có thể là “từ 250.000đ” cho một biến thể khác. Con số này không phải đầu vào mặc định của dòng áo đen cỡ M giá 300.000đ mà khách thực sự chọn.

Cần tách ba hành động:

1. **Xác định giá áp dụng:** lọc các nguồn giá khách có quyền dùng, sau đó phân xử bằng chính sách ưu tiên.
2. **Xác định ưu đãi:** áp những chương trình được phép kết hợp với nguồn giá đó.
3. **Xác định quyền nhận giao dịch:** kiểm tra tồn, lượng giữ, điều kiện bán và các quyền có giới hạn tại điểm chấp nhận.

Giá hợp lệ không có nghĩa là còn chiếc cuối; tồn đủ không có nghĩa là mã giảm còn lượt. Cả ba có thể cùng cần được xác nhận để nhận đúng một đơn.

### 2.2. Giá đã giảm không được giảm lần hai vì đặt tên sai

Ví dụ độc lập: giá chuẩn của A là 300.000đ, bảng giá ứng dụng cho khách đủ quyền là 270.000đ. Nếu 270.000đ là **giá thay thế**, không tiếp tục trừ “chênh lệch bảng giá” 30.000đ khỏi nó. Một ưu đãi dòng 10% chỉ được tính thêm nếu chính sách cho phép kết hợp, khi đó giảm 27.000đ, còn 243.000đ trước các bước khác.

Nếu 270.000đ đã là giá sau chính ưu đãi 10% đang xét, chạy lại ưu đãi sẽ làm sai còn 243.000đ. Cần lưu nguồn và ý nghĩa của giá, không suy trạng thái xử lý từ việc con số nhỏ hơn giá niêm yết.

### 2.3. Chốt cơ sở thuế ngay từ nguồn giá

Đơn giá 330.000đ đã gồm thuế giả định 10% khác đơn giá 330.000đ chưa gồm thuế. Hai giá có thể cùng hiển thị một số nhưng tạo nghĩa vụ khác nhau.

Một bản ghi giá cần nêu rõ:

- Đồng tiền và đơn vị bán.
- Giá đã gồm hay chưa gồm thuế; thành phần nào thuộc phạm vi đó.
- Ngữ cảnh thị trường/thuế được dùng để giải thích giá.
- Quyền giữ giá, hạn và điều kiện giữ nếu có.
- Phiên bản nguồn và mốc quyết định.

Thiếu dữ kiện bắt buộc không được tự mặc định thuế bằng không hoặc chọn thị trường rẻ nhất để tạo ra một tổng có vẻ hoàn chỉnh.

## 3. Định nghĩa từng mốc tiền, đặc biệt là cơ sở xét ngưỡng

Từ “tạm tính” có thể được nhiều nhóm hiểu khác nhau. Hãy đặt tên theo thành phần và mốc của phép tính.

| Ký hiệu trong bài | Ý nghĩa |
|---|---|
| G0 | Tổng giá hàng đủ điều kiện trước ưu đãi dòng |
| G1 | Tổng hàng sau ưu đãi dòng, trước ưu đãi cấp giỏ |
| Dg | Tổng giảm cấp giỏ được chấp thuận cho tiền hàng |
| G2 | Tiền hàng sau toàn bộ giảm tiền hàng: G1 − Dg |
| T_hàng | Thuế của các thành phần tiền hàng theo giả định đã chốt |
| F0 | Phí gốc của phương án đáp ứng đã chọn |
| Df | Giảm áp riêng vào phí |
| F1 | Phí còn phải trả: F0 − Df |
| T_phí | Thuế của phí nếu phí đó được tính theo cơ sở chưa thuế và chịu thuế |
| P | Tổng nghĩa vụ trả của giao dịch trong phạm vi đang xét |

Với một giỏ **giá chưa thuế**, không có thành phần khác, công thức theo hợp đồng mẫu là:

```text
P = G2 + T_hàng + F1 + T_phí
```

Công thức này không được bê nguyên sang giỏ giá đã gồm thuế rồi cộng lại toàn bộ thuế. Trong giỏ giá đã gồm thuế, phần thuế thường được tách để giải thích/đối soát từ số sau thuế, không phải tự tạo một khoản cộng mới.

### 3.1. Ngưỡng phải ghi đúng mốc và phạm vi

Một mã có mô tả “đơn từ 900.000đ giảm 94.000đ” còn thiếu ít nhất năm quyết định:

1. 900.000đ là G0, G1 hay G2?
2. Có gồm thuế, phí giao hoặc phí dịch vụ không?
3. Tính toàn giỏ hay chỉ các dòng thuộc chương trình/nhà bán đó?
4. Dùng lượng khách đang chọn mua hay toàn bộ hàng còn lưu trong giỏ?
5. Dấu bằng tại 900.000đ được chấp nhận hay bị loại?

Mẫu đủ rõ: “Mã V94 áp dụng khi G1 của các dòng tiền hàng thuộc S1, chưa thuế và không gồm phí, lớn hơn hoặc bằng 900.000đ. Ngưỡng được xét trước khi trừ chính V94; chỉ lượng khách xác nhận mua mới được tính.”

Như vậy G1 = 940.000đ đạt ngưỡng. Việc G2 sau giảm còn 846.000đ không làm V94 tự mất hiệu lực trong cùng lần tính.

### 3.2. Tránh vòng lặp ưu đãi tự làm mất điều kiện của mình

Nếu đặc tả vừa yêu cầu “xét ngưỡng sau mọi ưu đãi” vừa yêu cầu tự bỏ V94 khi tổng dưới ngưỡng, hệ thống có thể lặp:

```text
940.000đ → đủ ngưỡng → giảm 94.000đ → 846.000đ
→ dưới ngưỡng → bỏ mã → 940.000đ → lại đủ ngưỡng ...
```

Đây là lỗi hợp đồng nghiệp vụ, không phải chuyện chọn một thứ tự chạy ngẫu nhiên. Phải xác định cơ sở ngưỡng cố định cho một lần tính hoặc đưa ra quy tắc đánh giá chương trình nhất quán có thể kiểm chứng. Không dùng số vòng lặp tối đa để che một định nghĩa mâu thuẫn.

## 4. Xác định kế hoạch ưu đãi trước khi phân bổ số tiền giảm

### 4.1. Phạm vi, cơ sở và kết hợp là ba điều khác nhau

Một chương trình có thể chỉ áp vào A nhưng xét ngưỡng theo A+B. Một chương trình khác chỉ xét và giảm trên B. Cần ghi riêng:

- **Tập xét điều kiện:** những dòng/lượng dùng để kiểm ngưỡng.
- **Tập nhận ưu đãi:** những dòng/lượng được giảm.
- **Cơ sở tính giảm:** giá gốc, giá sau ưu đãi trước đó hay số tiền khác đã xác định.
- **Giới hạn:** mức trần, số lượng tối đa, lượt dùng hoặc ngân sách.
- **Kết hợp:** chương trình nào được đồng thời tồn tại, chương trình nào loại nhau.
- **Thứ tự:** nếu được kết hợp, bước nào được thực hiện trước và vì sao.

Không thể suy từ nhãn “mã cấp đơn” rằng mọi dòng, thuế và phí đều được giảm theo cùng một tỷ lệ.

### 4.2. Tỷ lệ giảm nối tiếp không cộng số phần trăm tùy ý

Ví dụ độc lập, dòng hàng 1.000.000đ, hai ưu đãi 10% rồi 20%, cả hai được phép nối tiếp:

- Sau ưu đãi thứ nhất: 900.000đ.
- Giảm thứ hai: 180.000đ.
- Còn lại: 720.000đ, tổng giảm 280.000đ.

Không phải giảm 30% để còn 700.000đ. Đổi thứ tự hai tỷ lệ có thể cho cùng kết quả toán học khi không có trần và làm tròn, nhưng điều đó không chứng minh các chương trình luôn hoán đổi được. Một mức giảm cố định, mức trần hoặc ngưỡng phụ thuộc bước trước sẽ làm kết quả thay đổi.

Ví dụ 1.000.000đ, giảm cố định 100.000đ rồi giảm 10% còn 810.000đ; giảm 10% rồi giảm 100.000đ còn 800.000đ. Chính sách phải chọn, không để thứ tự phản hồi của dịch vụ quyết định.

### 4.3. Không tự chọn kế hoạch rẻ nhất nếu cửa hàng chưa quy định

Khi hai mã loại nhau, có thể có chính sách ưu tiên mã khách nhập, chọn lợi nhất, hoặc yêu cầu khách chọn. Không dùng một chính sách thay cho chính sách khác chỉ vì tổng cuối thuận lợi hơn trong một ca.

Nếu chọn lợi nhất, phải nêu **đại lượng tối ưu**: giảm tiền hàng nhiều nhất hay tổng phải trả thấp nhất sau cả thuế/phí? Một mã giảm tiền hàng lớn có thể không được kết hợp miễn phí giao. Khi đó so riêng tiền hàng có thể chọn sai tổng.

Kế hoạch ưu đãi cần được xác định trước khi phân bổ, để không có tình trạng bảng phân bổ giữ tiền của mã đã bị loại.

## 5. Phân bổ giảm cấp giỏ để giữ đúng tiền của từng dòng

### 5.1. Phân bổ là một phần của hợp đồng, không chỉ phục vụ báo cáo

Không lưu chỉ một số “đơn giảm 94.000đ”. Khi trả một A trong dòng hai A, hệ thống phải biết phần giảm đã thuộc chiếc đó bao nhiêu. Dữ liệu phân bổ còn giúp xác định cơ sở thuế và đối soát khi chỉ hủy một phần lượng.

Trong hợp đồng mẫu, V94 được phân bổ theo tiền hàng sau ưu đãi dòng của những dòng đủ quyền nhận giảm:

```text
Giảm phân bổ dòng i
= Tổng giảm cấp giỏ × G1_i / Tổng G1 của tập nhận giảm
```

Điều kiện bảo toàn:

- Tổng phân bổ bằng đúng tổng giảm đã chấp thuận.
- Không phân bổ vào dòng/phí không đủ điều kiện.
- Không làm tiền hàng của dòng âm.
- Tổng tiền của các đơn vị trong dòng bằng tiền của cả dòng.
- Có quy tắc ổn định cho phần dư sau làm tròn.

Nếu một dòng chỉ được nhận giảm tối đa bằng giá trị còn lại, cần quy tắc xử lý phần vượt: phân phối lại trong tập đủ điều kiện theo chính sách hoặc giới hạn tổng giảm. Không âm thầm đẩy phần vượt sang phí giao.

### 5.2. Phần dư phải có chủ sở hữu rõ ràng

Ví dụ độc lập: ba dòng có cùng trọng số, giảm chung 10đ, đơn vị nhỏ nhất là 1đ. Chia đều tạo 3,333...đ mỗi dòng. Hợp đồng có thể quy định phân bổ theo phần dư lớn nhất, nếu bằng nhau dùng thứ tự mã dòng ổn định: L1 nhận 4đ, L2 nhận 3đ, L3 nhận 3đ.

Đây là **một chính sách mẫu**, không phải quy tắc duy nhất. Điểm cần bảo vệ là tổng đúng 10đ và kết quả không đổi chỉ vì thứ tự thẻ trên giao diện thay đổi. Khi trả L2, căn cứ phần giảm đã phân bổ của L2 là 3đ, không tính lại cả đơn như thể L2 vừa rời giỏ.

Nếu cả dòng có ba đơn vị và tổng thực trả 100đ, phân bổ hoàn từng đơn vị cũng cần giữ tổng 100đ, chẳng hạn 33đ, 33đ và 34đ theo quy tắc đã lưu. Ba lần hoàn không được cùng làm tròn thành 33đ để bỏ sót 1đ, cũng không cùng 34đ để hoàn quá 2đ.

## 6. Đặt thuế và phí đúng vị trí phụ thuộc

### 6.1. Giá chưa thuế: tính thuế trên cơ sở đã được chính sách xác định

Giả định một món giá chưa thuế 300.000đ, ưu đãi đủ điều kiện 30.000đ làm giảm cơ sở thuế, mức thuế học tập 10%:

```text
Cơ sở sau giảm = 300.000 − 30.000 = 270.000đ
Thuế = 270.000 × 10% = 27.000đ
Tiền hàng sau thuế = 297.000đ
```

Không tính thuế 30.000đ từ giá gốc rồi chỉ giảm tiền hàng để thu 300.000đ, trừ khi hợp đồng thuế của thị trường thực sự yêu cầu một cơ sở khác và đã được xác định rõ. Không phải mọi loại hỗ trợ, điểm thưởng hoặc nguồn trả tiền đều làm giảm cơ sở thuế.

### 6.2. Giá đã gồm thuế: tách thành phần, không cộng lần hai

Với một món giá đã gồm thuế 330.000đ, cùng mức thuế giả định 10%, giảm 10% trên giá sau thuế và cho phép giảm cơ sở tương ứng:

```text
Giá sau giảm đã gồm thuế = 330.000 × 90% = 297.000đ
Phần trước thuế = 297.000 / 1,10 = 270.000đ
Thuế nằm trong giá = 297.000 − 270.000 = 27.000đ
```

Kết quả 297.000đ tương đương ví dụ chưa thuế ở trên. Nếu lại cộng 27.000đ vào 297.000đ, khách bị tính thuế lần hai.

Cần lưu dấu vết cả cơ sở và phần thuế nhưng không cộng một thành phần hai lần vào tổng. Với nhiều mức thuế, có miễn thuế hoặc cấu trúc giá khác, phải có hợp đồng riêng; không lấy một thuế suất trung bình tự suy để giải thích toàn bộ giỏ.

### 6.3. Phí có thể là đầu vào của thuế, không phải luôn bước cuối

Phí giao 30.000đ chưa thuế, chịu thuế giả định 10%, sẽ tạo tổng phí 33.000đ. Nếu một mã giảm phí 10.000đ được giả định làm giảm cơ sở thuế của phí, phí còn 20.000đ, thuế phí 2.000đ, tổng 22.000đ.

Không giữ thuế phí 3.000đ từ phí gốc để thu 23.000đ theo hợp đồng này. Ngược lại, nếu “30.000đ” là phí đã gồm thuế, không cộng thêm 3.000đ theo công thức của phí chưa thuế.

Một nhóm giao có thể có phí khác nhóm còn lại. Mã miễn phí giao cũng có thể chỉ đủ quyền cho một nhóm, có mức trần hoặc loại dịch vụ. Phải giảm vào đúng thành phần, không trừ một lần ở tổng đơn rồi vẫn để các nhóm báo nguyên phí như đã thu.

### 6.4. Miễn phí theo ngưỡng cần một mốc tiền độc lập

Trong tình huống chính của bài, ngưỡng miễn phí là G1 ≥ 1.000.000đ, chưa thuế và trước V94. G1 = 940.000đ nên không được miễn. Không lấy G0 = 1.000.000đ để miễn nhầm; cũng không lấy P có cả phí để làm khách tự đủ điều kiện miễn phí nhờ chính phí đó.

Nếu cửa hàng chọn mốc sau mọi giảm giá, hãy ghi đúng mốc G2 thay cho G1. Đây là một quyết định nghiệp vụ khác, không phải lỗi cần “tối ưu” cho giống mẫu.

## 7. Sản phẩm mẫu: hợp đồng tính tiền giỏ hai dòng và hoàn một phần

### 7.1. Dữ kiện và giả định

Cửa hàng S1 bán bằng VND; đơn vị làm tròn nhỏ nhất là 1đ. Khách đủ quyền dùng ưu đãi trong ca này. Không có phí hoặc thuế nào khác ngoài những khoản được nêu.

| Thành phần | Dữ kiện |
|---|---|
| Dòng L1 | Hai A cùng biến thể, giá áp dụng 300.000đ/chiếc, chưa thuế |
| Dòng L2 | Một B, giá áp dụng 400.000đ/chiếc, chưa thuế |
| Ưu đãi dòng | A giảm 10% trên tiền hàng chưa thuế; B không giảm dòng |
| V94 | Giảm cố định 94.000đ khi G1 của A+B ≥ 900.000đ; xét trước chính V94; được kết hợp ưu đãi A |
| Phân bổ V94 | Theo tỷ trọng G1 của hai dòng; phân bổ ổn định tới đơn vị khi có trả một phần |
| Thuế hàng | Giả định A 10%, B 5%; mọi giảm tiền hàng nêu trên làm giảm cơ sở tính thuế |
| Phí giao | Một nhóm giao, 30.000đ chưa thuế; miễn khi G1 ≥ 1.000.000đ; không có mã giảm phí |
| Thuế phí | Giả định 10% trên phí còn phải trả |
| Thanh toán | Toàn bộ nghĩa vụ được thu bằng một nguồn thẻ sau khi nhận đơn; không có số dư hay khoản ứng trước |
| Trả hàng | Sau khi giao, cho phép trả một A; bảo lưu ưu đãi của phần giữ; phí giao không hoàn trong ca này |

Giả định đủ tồn tại lần tính cơ sở; các nhánh thiếu tồn sẽ được tách riêng ở mục 9. Không lấy kết quả của một nhánh độc lập cộng vào nhánh cơ sở.

### 7.2. Bước 1: chọn giá và tính ưu đãi dòng

| Chỉ tiêu | L1: hai A | L2: một B | Tổng |
|---|---:|---:|---:|
| G0 | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm dòng | 60.000đ | 0đ | 60.000đ |
| G1 | 540.000đ | 400.000đ | 940.000đ |

Nguồn giá áp dụng được xác định trước khi tính 10% của A. Giá trị G1 = 940.000đ dùng cho cả hai quy tắc ngưỡng đã định nghĩa, không phải chọn mốc có lợi nhất cho từng thông báo.

### 7.3. Bước 2: xét chương trình và phân bổ

- V94 đạt vì 940.000đ ≥ 900.000đ.
- Miễn phí giao không đạt vì 940.000đ < 1.000.000đ.
- Trọng số L1:L2 là 540.000:400.000 = 54:40.
- L1 nhận 54.000đ của V94; L2 nhận 40.000đ.

| Chỉ tiêu | L1 | L2 | Tổng |
|---|---:|---:|---:|
| G1 | 540.000đ | 400.000đ | 940.000đ |
| V94 phân bổ | 54.000đ | 40.000đ | 94.000đ |
| G2 | 486.000đ | 360.000đ | 846.000đ |

L1 có hai đơn vị đồng nhất trong ca này, nên mỗi A mang G2 = 243.000đ. Không ghi một A giữ toàn bộ 54.000đ giảm cấp giỏ mà không có quy tắc phân bổ giải thích được.

### 7.4. Bước 3: thuế, phí và tổng

| Thành phần | Cơ sở chưa thuế | Thuế suất giả định | Thuế | Sau thuế |
|---|---:|---:|---:|---:|
| L1 | 486.000đ | 10% | 48.600đ | 534.600đ |
| L2 | 360.000đ | 5% | 18.000đ | 378.000đ |
| Phí giao | 30.000đ | 10% | 3.000đ | 33.000đ |
| Tổng | 876.000đ | Không dùng suất bình quân | 69.600đ | **945.600đ** |

Trong tổng cơ sở 876.000đ có 846.000đ tiền hàng và 30.000đ phí. Thuế hàng là 66.600đ, thuế phí là 3.000đ. Có thể hiển thị gộp thuế 69.600đ nếu chính sách giao diện cho phép, nhưng dữ liệu vẫn phải giải thích được từng thành phần.

Kiểm tra độc lập:

```text
Tiền hàng sau giảm và thuế: 534.600 + 378.000 = 912.600đ
Phí sau thuế: 30.000 + 3.000 = 33.000đ
Tổng nghĩa vụ: 912.600 + 33.000 = 945.600đ
```

### 7.5. Bước 4: chấp nhận và lưu bằng chứng

Khi khách xác nhận 945.600đ, hệ thống phải chấp nhận đúng phiên bản giỏ, lựa chọn giao, quyền ưu đãi và căn cứ tiền vừa trình bày. Nếu có thay đổi ảnh hưởng tiền trước điểm đó, phải tạo kết quả mới và xin xác nhận phù hợp, không thu theo một tổng khác mà vẫn hiển thị đã dùng tổng cũ.

Đơn D1 được nhận trong ca cơ sở lưu tối thiểu:

- Biến thể/chào bán, lượng và nguồn giá cho L1/L2.
- Giảm dòng, mã V94, quyền kết hợp và mốc ngưỡng G1.
- Phân bổ 54.000đ/40.000đ và phân bổ tiền của từng đơn vị cần thiết.
- Cơ sở thuế, phần thuế và cơ sở giá đã/chưa thuế của từng thành phần.
- Phí nhóm giao, ngưỡng phí và kết quả không đủ miễn.
- Tổng 945.600đ, đơn vị tiền, phiên bản ngữ cảnh và tham chiếu xử lý chống lặp.

Không cần lưu dư dữ liệu cá nhân để giải thích một phép tính. Chỉ giữ các định danh và bằng chứng nghiệp vụ cần thiết theo phạm vi truy cập phù hợp.

### 7.6. Bước 5: trả một A sau mua

Sau khi D1 đã thu đủ, giao đủ, một A được chấp thuận trả theo giả định bảo lưu ưu đãi:

```text
Tiền hàng chưa thuế của một A sau toàn bộ giảm: 243.000đ
Thuế đã nằm trong nghĩa vụ của một A: 24.300đ
Nghĩa vụ hoàn tiền hàng cho một A: 267.300đ
```

Phần giữ lại gồm một A 267.300đ, B 378.000đ và phí 33.000đ, tổng 678.300đ. Đối chiếu:

```text
267.300đ phải hoàn + 678.300đ phần giữ = 945.600đ đã thu
```

Đây là quyền hoàn từ giao dịch lịch sử, không tính lại V94 trên giỏ còn lại để truy thu ưu đãi. Chỉ khi bên thanh toán xác nhận hoàn thành công mới ghi “đã hoàn 267.300đ”. Gửi lại cùng yêu cầu hoặc cùng kết quả không tạo thêm khoản hoàn.

### 7.7. Nhánh độc lập: khách bỏ một A trước khi chấp nhận

Giỏ lúc này có một A và một B. Đây chưa phải D1 và không có nghĩa vụ hoàn:

- G0 = 700.000đ.
- Giảm dòng A = 30.000đ, nên G1 = 670.000đ.
- V94 không đạt 900.000đ; G2 = 670.000đ.
- Thuế A = 27.000đ; thuế B = 20.000đ.
- Phí giao vẫn 30.000đ và thuế phí 3.000đ.
- Tổng mới = 670.000 + 47.000 + 33.000 = **750.000đ**.

Khách phải nhìn thấy V94 đã mất quyền và tổng mới trước xác nhận. Không lấy 945.600đ trừ 267.300đ để ra 678.300đ cho giỏ chưa nhận; con số đó thuộc nhánh trả hàng sau mua có chính sách bảo lưu khác.

### 7.8. Gói quy tắc đầu-cuối để bàn giao

Bộ đầu ra cho phát triển và kiểm thử gồm từ điển G0/G1/G2 ở mục 3, bảng tính 7.2–7.4, bảng quyết định dưới đây và dấu vết tối thiểu ở 7.5. Đây là các quy tắc của cửa hàng mẫu, không phải mặc định của sản phẩm được dẫn trong tài liệu tham khảo. Trước mỗi nhánh độc lập phải khôi phục dữ kiện; không cộng lượng hoặc tiền của D1 vào nhánh giỏ đã bỏ A.

| Mã | Given — dữ kiện trước sự kiện | When — sự kiện | Then — kết quả và bằng chứng bắt buộc |
|---|---|---|---|
| TT-01 | Giỏ C1 có hai A, một B; giá/chương trình hợp lệ; địa chỉ và dịch vụ giao đã xác định; đủ tồn và quyền mã | Tính báo giá Q1 | G0 1.000.000đ, G1 940.000đ, V94 94.000đ phân bổ 54.000đ/40.000đ; thuế hàng 66.600đ, phí sau thuế 33.000đ; trình tổng 945.600đ cùng phiên bản Q1 |
| TT-02 | Q1 còn hợp lệ, K1 xác nhận đủ hai dòng và tổng; mọi quyền được phân xử tại điểm nhận | Nhận yêu cầu R1 lần đầu | Tạo một D1 với tổng 945.600đ và phân bổ lịch sử; có tham chiếu quyền giữ hợp lệ, không gọi báo giá tự nó là giữ tồn. Ca cơ sở chỉ chuyển sang đã thu khi có bằng chứng thu đủ qua thẻ |
| TT-03 | R1 đã được nhận thành D1; kết nối khách bị ngắt | Nhận lại R1 cùng nội dung sau khi giá hiện hành đổi | Nối về đúng D1 và trạng thái hiện tại; không tạo đơn, giữ, lượt mã hay khoản thu mới. Cùng mã nhưng đổi lượng/địa chỉ phải trả xung đột, không sửa D1 |
| TT-04 | D1 đã thu đủ 945.600đ, giao đủ; chưa có hoàn; một A được chấp thuận trả | Lập nghĩa vụ hoàn RF1 | RF1 gắn L1 và lượng một; cơ sở 243.000đ, thuế 24.300đ, tổng 267.300đ; phần giữ 678.300đ. Không xét lại V94 bằng giỏ hiện tại, không gọi mới lập RF1 là đã hoàn |
| TT-05 | RF1 đang chờ kết quả | Nhận bằng chứng thành công 267.300đ hai lần cùng tham chiếu | Ghi đúng một kết quả hoàn 267.300đ; hoàn lũy kế không tăng lần hai; 267.300đ đã hoàn + 678.300đ phần giữ = 945.600đ đã thu; không phát sinh thêm giải phóng lượng do thông báo lặp |
| TT-06 | Nhánh độc lập chưa nhận đơn: khách bỏ một A khỏi giỏ hai A, một B | Tính phiên bản giỏ mới | G1 670.000đ nên không dùng V94; thuế hàng 47.000đ, phí sau thuế 33.000đ, tổng mới 750.000đ. Trình và nhận xác nhận mới trước giao dịch; không lấy tổng D1 trừ khoản hoàn lịch sử |

**Vì sao chọn thiết kế này?**

1. **Cơ sở ngưỡng có tên và mốc cố định:** cả V94 và miễn phí giao dùng G1 nhưng có ngưỡng khác nhau; kiểm được mỗi quyết định mà không rơi vào vòng lặp lấy G2 xét lại V94.
2. **Phân bổ trước giải thích thuế:** mỗi dòng nhận đúng phần giảm rồi tính thuế theo suất giả định riêng; tổng đúng không che việc L1 và L2 bị tính sai nhưng bù trừ nhau.
3. **Tách tiền hàng, phí và nguồn trả:** phí chịu thuế có cơ sở riêng; trả bằng thẻ hay số dư không tự thay số giảm hoặc cơ sở thuế. Giao diện có thể gộp trình bày nhưng dữ liệu vẫn đối chiếu được.
4. **Chốt lịch sử tại điểm nhận:** hoàn từng phần là quyết định trên dòng đã mua, không phải một lần báo giá mới. Tham chiếu ý định và tham chiếu hoàn bảo vệ các tác động trước gửi lại nhưng không thay kiểm tra quyền tồn.

**Ngoại lệ — chưa xác định được cơ sở thuế/phí:** Q1 không được coi là đầy đủ nếu địa chỉ cần cho thị trường thuế hoặc phương án giao còn thiếu, hoặc nguồn tính thuế báo lỗi. Giữ phần giá đã biết đúng mức chắc chắn, chỉ rõ khoản còn chờ và chưa cho xác nhận một tổng đầy đủ bằng cách gán 0đ. Khi có dữ kiện hợp lệ, tạo Q2, tính lại các thành phần bị ảnh hưởng và yêu cầu khách xác nhận Q2; phản hồi Q1 đến muộn không được ghi đè. Nếu chỉ một dòng không được nhận và khách chọn phần còn lại, cũng phải tạo báo giá phù hợp phần đó thay vì âm thầm trừ tiền của dòng thất bại.

## 8. Sơ đồ và bảng quyết định cho một lần tính

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh mua"] --> B{"Đủ dữ kiện bắt buộc?"}
    B -- "Không" --> C["Trả phần đã biết và dữ kiện còn thiếu; chưa chốt tổng"]
    B -- "Có" --> D["Chọn giá đúng biến thể và chào bán"]
    D --> E["Tính ưu đãi dòng và cơ sở ngưỡng cố định"]
    E --> F["Chọn kế hoạch ưu đãi được kết hợp"]
    F --> G["Phân bổ giảm tiền hàng; xác định phí và giảm phí"]
    G --> H["Tính hoặc tách thuế đúng cơ sở từng thành phần"]
    H --> I["Bảo toàn làm tròn; trình tổng và phiên bản"]
    I --> J{"Khách xác nhận và còn đủ quyền nhận đơn?"}
    J -- "Không" --> K["Không tạo cam kết mới; trả lý do hoặc báo giá mới"]
    J -- "Có" --> L["Ghi một đơn với phân bổ lịch sử; theo dõi thu và hoàn riêng"]
```

Sơ đồ có thứ tự tổng quát của hợp đồng mẫu. Trong bước G, tính phí có thể phụ thuộc G1 chứ không nhất thiết chờ G2; việc gom chung không cho phép thay mốc ngưỡng. Bước H cần cơ sở phí cuối để tính thuế phí. Với thuế đã gồm trong giá, bước này là tách thành phần phù hợp chứ không cộng lại thuế.

| Mã | Điều kiện của lần tính | Kết quả phải xác định |
|---|---|---|
| Q1 | Chưa biết địa chỉ và phí phụ thuộc địa chỉ | Tiền hàng có thể được trình bày ở mức đã biết; tổng đầy đủ chưa được chốt, phí không tự thành 0đ |
| Q2 | Nguồn giá không hợp lệ hoặc xung đột chưa phân xử | Không suy giá từ thẻ sản phẩm hay chọn ngẫu nhiên để tiếp tục |
| Q3 | V94 đạt G1 nhưng G2 dưới ngưỡng | V94 giữ hiệu lực trong chính lần tính đó theo hợp đồng mẫu |
| Q4 | Hai mã không được kết hợp | Chọn kế hoạch theo chính sách đã công bố; chỉ phân bổ kế hoạch thắng |
| Q5 | Phí chưa thuế có giảm phí | Xác định phí sau giảm trước khi tính thuế phí theo giả định |
| Q6 | Giá đã gồm thuế | Tách thuế trong giá; không cộng phần đó lần hai |
| Q7 | Khách sửa lượng trước nhận | Tạo phiên bản mới; tính lại giá bậc, ngưỡng, giảm, thuế và phí bị ảnh hưởng |
| Q8 | Cùng yêu cầu đã nhận được gửi lại | Trả tham chiếu/kết quả của giao dịch cũ và trạng thái phù hợp; không tạo đơn hay khoản thu mới |
| Q9 | Cùng mã yêu cầu nhưng nội dung khác | Phát hiện xung đột; không coi phần thay đổi là đã được khách chấp thuận trước |
| Q10 | Trả một phần sau mua | Dùng dòng/lượng và phân bổ lịch sử, chính sách đã cam kết, khoản hoàn trước đó |

## 9. Giữ đúng thứ tự khi dữ liệu, tồn và yêu cầu cùng thay đổi

### 9.1. Tính lại theo phiên bản, không chắp các kết quả khác thời điểm

Một phản hồi phí 30.000đ cho địa chỉ X không được ghép vào giỏ mới đã đổi sang Y. Tương tự, kết quả “V94 đủ điều kiện” của giỏ hai A không chứng minh giỏ một A vẫn đủ điều kiện.

Mỗi kết quả thành phần cần gắn với ngữ cảnh áp dụng. Có thể tái sử dụng phần không bị ảnh hưởng nếu hợp đồng cho phép, nhưng tổng cuối phải chỉ ra cùng một phiên bản hợp lệ. Phản hồi đến muộn không được ghi đè báo giá mới chỉ vì nó về sau.

Nếu thay đổi địa chỉ làm đổi thuế hoặc phương án giao, hãy xác định thành phần cần tính lại và xin xác nhận tổng mới. Không sửa riêng nhãn thuế trong khi vẫn thu theo một số cũ không có căn cứ.

### 9.2. Hai khách tranh chiếc cuối

Nhánh độc lập: chỉ còn một A, K1 và K2 đều được xem báo giá có A. Báo giá đúng tiền không tự giữ tồn. Tại điểm nhận giao dịch, tổng lượng chấp nhận cho A chỉ được tối đa một.

- Bên thắng có đúng một quyền nhận A và đúng phân bổ của đơn được nhận.
- Bên thua không bị thu tiền cho một đơn A không được nhận.
- Nếu cho phép mua B riêng, phải trình lại tổng của phần còn lại, kể cả V94, thuế và phí; không tự nhận B thay khách.
- Nếu chính sách yêu cầu nguyên giỏ, lần nhận thất bại không được để quyền giữ tạm cho B hoặc lượt mã giảm bị treo mà không có đường giải phóng/đối soát.

Nếu mã ưu đãi cũng chỉ còn một lượt, quyền tồn và quyền dùng mã cần được phân xử để một kết quả “được nhận” không hứa đồng thời một lượng hàng hay một lượt mã cho nhiều giao dịch. Không dùng việc trừ lượt sau thanh toán để mặc nhiên bảo đảm đã đủ quyền ở bước trước.

### 9.3. Gửi lại không phải là cơ hội chọn giá mới cho một đơn cũ

Khách bấm đặt hàng, kết nối ngắt, rồi gửi lại cùng mã và cùng nội dung. Nếu giao dịch đầu đã nhận, không chạy lại bảng giá hiện tại để tạo đơn thứ hai hoặc sửa tiền D1. Phản hồi phải nối về cùng giao dịch, đồng thời cho biết trạng thái hiện tại khi cần, không giả rằng đơn hết hạn vẫn đang chờ trả chỉ vì phản hồi cũ từng nói vậy.

Nếu lần đầu chưa có kết quả chắc chắn, cần tra cứu/đối soát theo cùng ý định trước khi tạo một cam kết khác. Khóa chống lặp không tự giải quyết mọi chính sách, nhưng đặc tả phải nêu rõ sự kiện nào không được lặp: nhận đơn, giữ hàng, tiêu lượt mã, thu tiền, giải phóng và hoàn.

Cùng khóa nhưng đổi lượng hoặc địa chỉ là xung đột nội dung, không phải bản sao hợp lệ của yêu cầu đã nhận. Không kéo dài hạn giữ giá hoặc tồn chỉ vì người dùng bấm gửi lại.

### 9.4. Tiền đến khi quyền nhận đã kết thúc

Trong một nhánh độc lập, quyền giữ hết hạn và đơn đã kết thúc trước khi kết quả tiền đến. Khi nhận bằng chứng tiền thực thu, không tự phục hồi A, tái dùng V94 hay lấy giá mới đặt đơn khác.

Phải ghi đúng tiền đã đến và theo dõi nghĩa vụ xử lý theo chính sách, có thể là hoàn khoản đã thu. “Đơn không được thực hiện” không có nghĩa là có thể bỏ qua tiền thật; “đã gửi lệnh hoàn” cũng không có nghĩa là khách đã nhận tiền.

## 10. Bộ tiêu chí nghiệm thu trọng tâm

1. **Đúng lựa chọn bán:** Với A cùng sản phẩm cha có giá cỡ khác nhau, dòng cỡ M chỉ nhận nguồn giá của đúng biến thể/chào bán đủ quyền. Không dùng giá “từ” của cỡ S.
2. **Giá thay thế không giảm trùng:** Khi 270.000đ là giá thay thế đã chọn, hệ thống không trừ lại chênh lệch 30.000đ như một ưu đãi nếu không có chương trình riêng được cho phép.
3. **Cơ sở ngưỡng cố định:** Với ca mục 7, V94 đạt từ G1 = 940.000đ dù G2 = 846.000đ. Không lặp bật/tắt mã.
4. **Đúng dấu bằng:** Với giỏ kiểm thử độc lập có G1 đúng 900.000đ và các điều kiện khác đạt, V94 được dùng; một giỏ khác thấp hơn 1đ thì không đạt.
5. **Đúng phạm vi ưu đãi:** Một dòng không thuộc tập nhận giảm không được nhận phân bổ chỉ để làm tổng trông cân.
6. **Tổng phân bổ:** Ca mục 7 có V94 phân bổ L1 54.000đ, L2 40.000đ; tổng bằng 94.000đ và mỗi A mang giảm cấp giỏ 27.000đ.
7. **Thuế đúng từng dòng:** Thuế L1 48.600đ, L2 18.000đ. Không lấy một mức thuế duy nhất cho giỏ hai mức giả định.
8. **Phí đúng cơ sở ngưỡng:** G1 = 940.000đ không đủ miễn phí tại ngưỡng 1.000.000đ; không dùng G0 để miễn nhầm.
9. **Thuế phí đúng:** Phí chưa thuế 30.000đ và mức giả định 10% tạo phí sau thuế 33.000đ trong ca cơ sở.
10. **Không cộng thuế hai lần:** Món giá đã gồm thuế 330.000đ giảm 10% theo ví dụ mục 6.2 phải trả 297.000đ, phần thuế 27.000đ chỉ là thành phần trong số đó.
11. **Bỏ dòng trước nhận:** Giỏ một A và một B theo mục 7.7 có tổng 750.000đ; V94 bị loại và tổng mới được xác nhận trước nhận đơn.
12. **Trả sau mua:** D1 đã thu 945.600đ, trả một A được chấp thuận thì nghĩa vụ hoàn 267.300đ; phần giữ 678.300đ theo giả định bảo lưu và không hoàn phí.
13. **Làm tròn bảo toàn:** Bộ dữ liệu ba dòng chia 10đ giảm theo chính sách 4/3/3 cho tổng đúng 10đ; đổi thứ tự giao diện không đổi chủ sở hữu phần dư.
14. **Ngữ cảnh thiếu:** Khi chưa biết địa chỉ mà phí bắt buộc phụ thuộc địa chỉ, không chốt tổng đầy đủ bằng cách mặc định phí 0đ; kết quả phân biệt chưa xác định với miễn phí.
15. **Phản hồi cũ:** Phí/ưu đãi của phiên bản giỏ trước không ghi đè tổng của phiên bản sau, kể cả khi phản hồi cũ đến muộn.
16. **Tranh chiếc cuối và gửi lại:** Hai khách tranh một A chỉ có tối đa một A được nhận; gửi lại yêu cầu thành công không tạo thêm đơn, giữ, lượt mã hay khoản thu.
17. **Hoàn bất đồng bộ:** RF1 mới gửi chưa được hiển thị “đã hoàn”; hai thông báo thành công của cùng RF1 chỉ ghi một khoản hoàn 267.300đ.
18. **Đối chiếu được tới dòng:** Từ tổng D1 truy được nguồn giá, ưu đãi, cơ sở ngưỡng, phân bổ, thuế, phí và phiên bản đã xác nhận; sửa bảng giá hiện tại không viết lại bằng chứng đó.

Các ca có dữ kiện độc lập phải được thiết lập lại rõ ràng. Ca kiểm ngưỡng 900.000đ không mặc nhiên dùng số lượng, tồn hoặc khoản hoàn đã phát sinh trong ca D1.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách viết lại đặc tả |
|---|---|---|
| Mọi số đều gọi là tạm tính | Mỗi dịch vụ xét ngưỡng trên một số khác | Đặt tên G0/G1/G2 hoặc tên nghiệp vụ tương đương, kèm thành phần và mốc |
| Cứ giá thấp nhất là giá khách được dùng | Dùng sai nhóm, kênh hoặc nhà bán | Xác minh quyền và phạm vi rồi mới phân xử giá |
| Cộng tỷ lệ giảm nối tiếp | Sai số giảm và cơ sở thuế | Ghi thứ tự, cơ sở từng bước và quyền kết hợp |
| Xét ngưỡng lại sau chính ưu đãi mà không có quy tắc | Vòng lặp bật/tắt mã | Chốt mốc ngưỡng độc lập hoặc chính sách phân xử có kết quả xác định |
| Giảm cấp đơn chỉ lưu ở tổng | Không biết hoàn phần nào và tính thuế dòng sai | Phân bổ tới đúng tập dòng/lượng, bảo toàn phần dư |
| Thuế luôn cộng sau tất cả phí | Bỏ sót thuế phí hoặc thuế hai lần | Xác định cơ sở đã/chưa thuế cho từng thành phần và đồ thị phụ thuộc |
| Ví trả trước là giảm giá | Hạ sai cơ sở thuế và nghĩa vụ đơn | Tách giá/giảm khỏi nguồn tài trợ cho nghĩa vụ đã chốt |
| Phí chưa có phản hồi là miễn phí | Thu thêm bất ngờ ở bước sau | Có trạng thái chưa xác định và điều kiện được phép chốt tổng |
| Giỏ hiện tại là căn cứ hoàn của đơn cũ | Truy thu ưu đãi ngoài chính sách hoặc hoàn vượt thực trả | Dùng lịch sử dòng, lượng, phân bổ và hoàn lũy kế |
| Bấm gửi lại thì tính lại từ đầu như một giao dịch mới | Nhân đôi giữ, lượt mã, thu hoặc hoàn | Nối cùng ý định/nội dung với cùng giao dịch; xử lý xung đột riêng |
| Chỉ kiểm thử tổng cuối | Tổng có thể đúng do hai lỗi bù nhau | Kiểm từng mốc tiền và đối chiếu tới dòng, thuế, phí |

Ví dụ về nguồn tài trợ: nghĩa vụ 945.600đ có thể được trả bằng số dư trả trước 100.000đ và thẻ 845.600đ. Nghĩa vụ vẫn là 945.600đ, không tự giảm cơ sở thuế xuống 845.600đ. Khi hoàn, cần chính sách phân chia nguồn hoàn riêng; ví dụ nguồn trả này không thay đổi giả định một nguồn thẻ của ca D1 ở mục 7.

## Bài thực hành

### Bài 1. Viết hợp đồng và tính từng mốc

Một giỏ độc lập có L1 gồm hai X, giá 200.000đ/chiếc chưa thuế, và L2 một Y giá 300.000đ chưa thuế. X giảm dòng 10%; Y không giảm dòng. Mã C66 giảm 66.000đ nếu tổng hàng sau giảm dòng, trước C66, chưa thuế và không gồm phí đạt từ 650.000đ. Hai dòng đều được nhận giảm, phân bổ theo tiền sau giảm dòng. Thuế học tập của X là 10%, Y là 5%; giảm nêu trên làm giảm cơ sở thuế. Phí giao 20.000đ chưa thuế, chịu thuế giả định 10%, không được miễn hoặc giảm. Không có thành phần khác.

1. Xác định G0, G1, quyền dùng C66, phân bổ và G2 từng dòng.
2. Tính thuế hàng, thuế phí và tổng nghĩa vụ.
3. Sau khi thu đủ và giao đủ, một X được chấp thuận trả. Chính sách bảo lưu ưu đãi của phần giữ và không hoàn phí. Tính nghĩa vụ hoàn và số tiền của phần giữ.
4. Viết một tiêu chí bắt lỗi “lấy G2 để xét lại chính C66”.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. G0 = 700.000đ. Giảm X 40.000đ, nên G1_X = 360.000đ, G1_Y = 300.000đ, tổng G1 = 660.000đ. C66 đạt ngưỡng. Phân bổ 66.000đ theo 360:300 cho X 36.000đ, Y 30.000đ. G2_X = 324.000đ, G2_Y = 270.000đ, tổng G2 = 594.000đ.
2. Thuế X = 32.400đ; thuế Y = 13.500đ; thuế phí = 2.000đ. Tổng = 324.000 + 270.000 + 32.400 + 13.500 + 20.000 + 2.000 = **661.900đ**.
3. Một X mang cơ sở 162.000đ và thuế 16.200đ, nghĩa vụ hoàn **178.200đ**. Phần giữ là một X 178.200đ, Y 283.500đ và phí 22.000đ, tổng **483.700đ**. 178.200 + 483.700 = 661.900đ. Không chạy lại ngưỡng C66 sau mua theo giả định đã cho.
4. Cho G1 = 660.000đ và các quyền khác đạt, khi áp C66 làm G2 còn 594.000đ, hệ thống vẫn giữ C66 trong cùng lần tính; không loại mã, không bật/tắt lặp. Đồng thời kiểm tổng 661.900đ và phân bổ 36.000đ/30.000đ, không chỉ kiểm nhãn mã còn hiện.

</details>

### Bài 2. Giá đã gồm thuế, giảm phí và nguồn thanh toán

Một ca độc lập có hai M giá 220.000đ/chiếc **đã gồm thuế giả định 10%**. Khách được giảm 10% tiền hàng trên giá đã gồm thuế; không có mã tiền hàng khác. Phí giao 33.000đ đã gồm cùng mức thuế. Một mã giảm phí 11.000đ được áp trên phí sau thuế; theo giả định, giảm này làm giảm phần cơ sở và thuế của phí tương ứng. Khách chọn số dư trả trước 100.000đ, phần còn lại trả bằng thẻ. Không có khoản khác.

1. Tính nghĩa vụ tiền hàng và tách cơ sở/thuế.
2. Tính phí cuối và tách cơ sở/thuế.
3. Tính tổng nghĩa vụ, số dư được dùng và số cần thu qua thẻ.
4. Một đặc tả cộng thêm 38.000đ thuế sau khi đã cộng tiền hàng cuối và phí cuối. Hãy chỉ ra lỗi và viết phép đối chiếu đúng.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Tiền hàng trước giảm sau thuế 440.000đ; giảm 44.000đ, còn **396.000đ**, gồm cơ sở 360.000đ và thuế 36.000đ.
2. Phí 33.000 − 11.000 = **22.000đ**, gồm cơ sở 20.000đ và thuế 2.000đ.
3. Nghĩa vụ = 396.000 + 22.000 = **418.000đ**. Dùng số dư 100.000đ và thu thẻ **318.000đ**. Số dư là nguồn trả, không phải một giảm giá làm giảm cơ sở thuế.
4. 38.000đ đã nằm trong 418.000đ. Cộng thêm tạo 456.000đ và tính thuế hai lần. Đối chiếu đúng: cơ sở 360.000 + 20.000 = 380.000đ; thuế 36.000 + 2.000 = 38.000đ; tổng 418.000đ. Đồng thời 100.000 + 318.000 = 418.000đ là đối chiếu nguồn trả, không phải phép tính lại giá.

</details>

### Bài 3. Đổi giỏ, chiếc cuối và yêu cầu gửi lại

Dữ kiện độc lập: A 300.000đ/chiếc chưa thuế, giảm dòng 10%; B 400.000đ chưa thuế, không giảm dòng. V94 giảm 94.000đ khi G1 của A+B sau giảm dòng, trước V94 đạt từ 900.000đ; phân bổ theo G1. Thuế giả định A 10%, B 5%, giảm tiền hàng làm giảm cơ sở thuế. Một nhóm giao có phí 30.000đ chưa thuế và thuế phí 10%, miễn chỉ khi G1 đạt từ 1.000.000đ. Thu toàn bộ bằng thẻ sau nhận; không có khoản khác. Thiết lập ca mới: khách K1 xem giỏ hai A + một B với tổng 945.600đ. Trước khi K1 xác nhận, một giao dịch khác đã lấy mất một A; hiện chỉ còn đúng một A để K1 tranh với K2. Cửa hàng không tự nhận phần còn lại của giỏ nếu khách chưa chọn. K1 đổi sang một A + một B, được báo tổng mới; K2 đồng thời yêu cầu chiếc A cuối. Giả sử K1 thắng và đơn D3 được nhận rồi thu đủ tổng mới. K1 gửi lại cùng mã/cùng nội dung sau khi bảng giá A đã thay đổi. Sau giao, một A của D3 được chấp thuận trả; chính sách D3 bảo lưu tiền của phần giữ và không hoàn phí. Không có khoản hoàn trước đó.

1. Tổng mới K1 cần xác nhận là bao nhiêu và vì sao không dùng 678.300đ?
2. K1/K2 có thể nhận tối đa tổng cộng bao nhiêu A? Nếu K2 muốn mua B riêng thì cần bước gì?
3. Yêu cầu gửi lại của K1 được xử lý thế nào? Nếu K1 đổi số lượng với mã đã dùng thì sao?
4. Tính nghĩa vụ hoàn A của D3. Phân biệt khoản này với hoàn một A của D1 trong ca mục 7.
5. Viết kết quả mong đợi khi thông báo thành công của cùng khoản hoàn đến hai lần.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. Tổng mới là **750.000đ**: A sau giảm dòng 270.000đ, B 400.000đ, G1 = 670.000đ không đủ V94; thuế hàng 47.000đ, phí sau thuế 33.000đ. 678.300đ thuộc phần giữ của D1 đã mua và được bảo lưu ưu đãi sau trả hàng, không phải báo giá mới của một giỏ chưa được nhận.
2. Tổng lượng A được nhận cho cả hai tối đa **một**. Theo giả định K1 thắng, K2 không được thu tiền cho yêu cầu A thất bại. Nếu K2 chọn B riêng, phải có tổng và quyền ưu đãi/phí mới được trình rồi xác nhận trước khi nhận giao dịch đó; không tự tạo đơn B từ yêu cầu giỏ thất bại.
3. Cùng mã/cùng nội dung nối về D3 và trạng thái phù hợp, không chọn lại giá A hiện tại, không tạo đơn/giữ/thu lần nữa. Cùng mã/khác nội dung phải bị nhận diện xung đột; không sửa D3 như thể lượng mới đã được chấp thuận trước.
4. A của D3 có cơ sở 270.000đ, thuế 27.000đ, nên nghĩa vụ hoàn **297.000đ**. Phần giữ là B 420.000đ và phí 33.000đ, tổng 453.000đ; 297.000 + 453.000 = 750.000đ. A của D1 chỉ mang thực trả 267.300đ do có V94 phân bổ. Hai khoản thuộc hai giao dịch độc lập, không dùng thay cho nhau.
5. Trước kết quả chưa gọi là đã hoàn. Sau hai thông báo thành công của cùng nghĩa vụ/tham chiếu, chỉ ghi một khoản hoàn **297.000đ**, hoàn lũy kế D3 là 297.000đ, không giải phóng thêm lượng hoặc tạo một hoàn mới. Phần giữ vẫn 453.000đ.

</details>

### Bài 4. Thiết kế thứ tự cho hai nhóm giao và phản hồi cũ

Ca độc lập có L1: hai C giá 150.000đ/chiếc chưa thuế của S1, và L2: một D giá 200.000đ chưa thuế của S2. Không có ưu đãi dòng. Mã M50 giảm cố định 50.000đ khi G1 của L1+L2 chưa thuế, không gồm phí, đạt từ 500.000đ; chỉ L1 được nhận giảm. Thuế học tập C 10%, D 5%, M50 làm giảm cơ sở thuế C. Nhóm giao S1 thu phí 20.000đ chưa thuế, được mã giảm phí riêng 5.000đ; phần phí còn lại chịu thuế học tập 10%. Nhóm S2 thu phí 22.000đ đã gồm thuế học tập 10%, không được mã giảm phí. M50 được kết hợp mã phí. Làm tròn tới 1đ; mọi số ở ca này chia hết. Khách trả toàn bộ bằng thẻ sau nhận. Sau giao đủ, cho phép trả một C, bảo lưu ưu đãi phần giữ và không hoàn phí; chưa có hoàn trước đó.

Các câu 1–3 xét giỏ cơ sở đầy đủ địa chỉ và tồn. Câu 4 là nhánh độc lập trước nhận: khách đổi địa chỉ, nên phí của cả hai nhóm cần tính lại và đang chờ; phản hồi phí cũ của địa chỉ trước về muộn. Chưa có đơn nào được nhận ở nhánh này.

1. Vẽ hoặc mô tả các phụ thuộc; nêu riêng tập xét M50, tập nhận M50 và cơ sở thuế/phí.
2. Lập bảng từng dòng và từng nhóm giao, tính tổng phải trả; phân biệt thuế nằm trong phí S2 với khoản phải cộng.
3. Sau khi đơn cơ sở đã thu đủ và giao đủ, tính nghĩa vụ hoàn một C và phần giữ. Viết kết quả khi xác nhận cùng khoản hoàn thành công đến hai lần.
4. Đặc tả giao diện và điều kiện được nhận đơn khi chưa có phí mới; phản hồi cũ có được khôi phục tổng đã biết không?

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Giá/lượng tạo G1; G1 của C+D = 500.000đ dùng xét M50 trước chính mã. Chỉ L1 nhận 50.000đ, không phân bổ sang D. Sau giảm, tính thuế hàng trên từng cơ sở; riêng phí S1 phải trừ 5.000đ rồi tính thuế, còn phí S2 phải tách thuế trong giá. Tổng chỉ chốt khi đủ các nhánh, đúng cùng phiên bản địa chỉ.
2. L1 có G1 300.000đ, M50 50.000đ, cơ sở cuối 250.000đ, thuế 25.000đ, sau thuế 275.000đ. L2 có cơ sở 200.000đ, thuế 10.000đ, sau thuế 210.000đ. Phí S1 còn 15.000đ chưa thuế, thuế 1.500đ, phải trả 16.500đ. Phí S2 22.000đ gồm cơ sở 20.000đ và thuế 2.000đ, không cộng 2.000đ lần nữa. Tổng nghĩa vụ **523.500đ**; tổng cơ sở 485.000đ và tổng thuế 38.500đ. Thẻ thu 523.500đ, không coi nguồn trả là một lần giảm mới.
3. Một C mang cơ sở sau giảm 125.000đ, thuế 12.500đ, nghĩa vụ hoàn **137.500đ**. Phần giữ là một C 137.500đ + D 210.000đ + phí hai nhóm 38.500đ = **386.000đ**; hai phần cộng lại 523.500đ. Lập yêu cầu chưa phải đã hoàn. Hai xác nhận thành công cùng tham chiếu chỉ ghi một hoàn 137.500đ, không tăng lượng trả hoặc tiền hoàn lần hai. Không xét lại M50 sau trả.
4. Hiển thị phần hàng đã xác định và trạng thái phí cần tính lại, không gọi phí bằng 0đ hoặc tổng cũ là tổng cuối. Gắn kết quả với phiên bản giỏ/địa chỉ; loại phản hồi địa chỉ cũ dù tới muộn. Chỉ nhận đơn sau khi có phí hợp lệ cho cả hai nhóm, tổng đầy đủ mới và xác nhận của khách; không tự nhận một nhóm trước nếu chưa có chính sách/lựa chọn đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thứ tự giá → giảm → thuế → phí không đủ cho mọi giỏ?
2. Tập xét ngưỡng và tập nhận giảm có bắt buộc giống nhau không? Nếu không, cần lưu gì riêng?
3. Có thể chứng minh mọi thành phần đúng chỉ bằng việc tổng cuối bằng kỳ vọng không? Vì sao?
4. Hai giá đều ghi 330.000đ nhưng một đã gồm thuế, một chưa gồm thuế. Cần quyết định gì trước khi gộp vào tổng?
5. Một mã còn hiện trên màn hình và báo giá còn hạn có chứng minh khách chắc chắn nhận được chiếc cuối không?
6. Vì sao cùng việc bỏ một món có thể tạo tổng mới trước nhận nhưng không làm tính lại ưu đãi của đơn sau trả hàng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Phí có thể là đầu vào tính thuế phí, mã phí cần biết phí gốc và ngưỡng có mốc riêng. Phải dùng đồ thị phụ thuộc để mỗi quyết định có đủ dữ kiện; nhãn chuỗi đơn giản không quyết định cơ sở thuế hay ngưỡng.
2. Không. Có thể xét A+B nhưng chỉ giảm A. Cần lưu riêng tập/giá trị dùng xét ngưỡng và tập/phân bổ nhận giảm, nếu không thuế và hoàn từng dòng có thể sai dù tổng giảm đúng.
3. Không. Hai lỗi ở thuế L1 và L2 có thể bù nhau. Cần kiểm mốc G0/G1/G2, số giảm, thuế, phí và phân bổ từng dòng, rồi mới đối chiếu tổng.
4. Xác định cơ sở giá, thị trường/ngữ cảnh, thành phần chịu thuế và giảm tác động tới cơ sở nào. Giá đã gồm thuế cần tách đúng phần nằm trong số thu, không cộng thuế đó lần hai; thiếu ngữ cảnh không suy thành thuế 0.
5. Không. Quyền giá, quyền mã và quyền tồn là các ràng buộc riêng. Điểm nhận phải phân xử tất cả quyền cần thiết, bảo đảm tổng lượng được nhận không vượt lượng hợp lệ và xử lý gửi lại không tiêu thêm quyền.
6. Trước nhận là giỏ mới nên lượng và điều kiện phải tính lại, có thể mất ngưỡng. Sau mua là quyền hoàn của dòng/lượng lịch sử theo chính sách đã chấp nhận; trong mẫu bảo lưu ưu đãi, không lấy giỏ hiện tại viết lại phân bổ cũ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng định danh được biến thể, chào bán, quy cách, lượng và nguồn giá đủ quyền dùng.
- [ ] Từ điển tiền định nghĩa thành phần và mốc của G0/G1/G2, không dùng chung nhãn tạm tính mơ hồ.
- [ ] Mỗi ưu đãi có tập xét, tập nhận, cơ sở, ngưỡng gồm dấu bằng và quyền kết hợp rõ ràng.
- [ ] Đồ thị không có vòng lặp tự loại/tự phục hồi mã vì xét lại ngưỡng bằng tiền sau chính mã đó.
- [ ] Tổng giảm phân bổ bằng giảm đã chấp thuận; không chuyển giảm sang dòng/phí ngoài tập nhận.
- [ ] Giá và phí ghi rõ đã/chưa thuế; kiểm từng suất giả định và không cộng thuế đã nằm trong giá lần hai.
- [ ] Phí từng nhóm được tính từ đúng địa chỉ, dịch vụ và mốc ngưỡng; giảm phí xảy ra đúng trước/tách thuế theo hợp đồng.
- [ ] Phần dư làm tròn có quy tắc ổn định tới dòng/lượng; tổng hoàn nhiều lần không vượt thực trả lịch sử.
- [ ] Tổng cuối chỉ dùng thành phần cùng phiên bản hợp lệ; thiếu dữ kiện hoặc lỗi nguồn không bị biểu diễn thành miễn phí/thuế 0.
- [ ] Thay giỏ trước nhận trình đúng tổng mới; gửi lại không tạo thêm đơn, giữ tồn, tiêu lượt mã hoặc khoản thu.
- [ ] Ca tranh chiếc cuối kiểm cả bên thắng và bên thua; mua phần còn lại cần lựa chọn và xác nhận tổng phù hợp.
- [ ] Trả một phần truy được phân bổ gốc, số đã hoàn và nghĩa vụ đang xử lý; chỉ ghi đã hoàn từ bằng chứng thành công, không ghi lặp.

## Kết luận: thứ tự phải tái hiện được quyền lợi, không chỉ tạo ra một số

Một đặc tả thứ tự tính tiền hoàn chỉnh cho phép nhóm phát triển và kiểm thử đi từ đúng lựa chọn bán tới một bộ kết quả nhất quán: giá, quyền ưu đãi, phân bổ, thuế, phí, tổng và nguồn trả. Mỗi bước cần đầu vào, phạm vi, mốc xét và bằng chứng phiên bản đủ rõ để không phụ thuộc thứ tự phản hồi hay trạng thái giao diện cũ.

Trước khi nhận giao dịch, thay đổi giỏ có thể làm mất quyền ưu đãi và đòi xác nhận tổng mới. Sau khi đã nhận, quyền tiền của từng dòng bám giao dịch lịch sử và chính sách đã cam kết. Bảo vệ ranh giới đó, cùng với tranh chiếc cuối và xử lý gửi lại đúng một lần, là cách giữ cho phép tính vẫn đúng khi giỏ hàng trở thành đơn thật, có tiền thật và có trả một phần.


## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu mô hình và cách đặc tả của từng nền tảng, không xác nhận các mức thuế giả định, ngưỡng hay thứ tự ưu đãi của cửa hàng mẫu là quy tắc chung. Ví dụ tỷ lệ nối tiếp ở mục 4.2 chỉ áp dụng khi hợp đồng đã chọn cách tính nối tiếp; một nền tảng có thể quy định cơ sở chung khác.

1. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra phân loại ưu đãi sản phẩm/đơn/phí giao, quyền kết hợp và thứ tự/cơ sở tính cụ thể để tránh suy từ tên mã.
2. [Stripe Docs — Calculate tax](https://docs.stripe.com/tax/calculating). Tra ảnh hưởng của giảm giá, dữ kiện ngữ cảnh và cách làm tròn/phân bổ thuế; dùng để đặt câu hỏi cho hợp đồng thị trường thực tế.
3. [Stripe API — The Tax Transaction object](https://docs.stripe.com/api/tax/transactions/object). Tra thành phần tiền hàng, phí giao, phần thuế và ngữ nghĩa giá đã gồm/chưa gồm thuế khi thiết kế dữ liệu đối chiếu.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra hoàn một phần, giới hạn theo tiền đã thu và các trạng thái xử lý để phân biệt nghĩa vụ, yêu cầu và kết quả hoàn.
