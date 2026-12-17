# Xử lý số lượng lẻ, trọng lượng dự kiến và trọng lượng thực tế

> Trọng tâm là nối lượng khách chọn, lượng cửa hàng dành để đáp ứng, lượng thực tế được giao và lượng dùng để tính tiền trên từng dòng hàng. Nguyên tắc cốt lõi: một lượng dự kiến không tự trở thành bằng chứng đã giao; một lần cân mới cũng không tự cho phép thu thêm tiền, đổi ưu đãi hoặc hoàn vượt phần khách thực trả.

## Mục tiêu học tập

- Phân biệt số lượng có thể chia nhỏ với số đơn vị đóng gói bắt buộc nguyên chiếc.
- Xác định lượng dự kiến, khoảng chấp nhận, lượng giữ và lượng thực tế của một dòng hàng cân.
- Tính lại giá, ưu đãi, số phải thu và số được hoàn từ đúng đơn vị đo và bản điều kiện đã được chấp nhận.
- Viết kết quả nghiệp vụ cho cân vượt khoảng, thiếu hàng, tranh phần tồn cuối và sự kiện cân hoặc thanh toán bị gửi lại.
- Đối soát phần lượng và phần tiền khi chỉ một phần của dòng hàng được giao, trả hoặc hoàn.

## 1. Tách bốn câu hỏi trước khi cho phép nhập số lẻ

Một ô số lượng nhận được `1,5` không có nghĩa mọi hàng hóa đều bán được theo số lẻ. Cần biết người mua đang chọn 1,5 đơn vị gì, đơn vị đó có thể chia trong nghiệp vụ hay không và cửa hàng thực hiện cam kết bằng cách nào.

| Câu hỏi | Ví dụ trả lời | Hệ quả cần đặc tả |
|---|---|---|
| Đơn vị khách mua là gì? | Kg cà chua, túi hạt 200 g, hộp 6 cốc | Cùng xuất hiện trọng lượng nhưng không cùng cách nhập lượng |
| Lượng khách chọn có được chia nhỏ không? | Cho phép 0,250 kg; túi chỉ nhận số nguyên | Không dùng một kiểm tra số thập phân chung cho mọi mặt hàng |
| Đơn giá áp cho đơn vị nào? | 60.000 đồng/kg; 50.000 đồng/túi | Không nhân 1.500 g trực tiếp với giá của 1 kg |
| Bằng chứng đáp ứng là gì? | Khối lượng tịnh đã cân; số túi đã giao | Không coi nhãn “đã đóng gói” là đủ để tính tiền mọi dòng |

### 1.1. Có khối lượng không đồng nghĩa bán theo cân thực tế

Một túi hạt được công bố 200 g, giá 50.000 đồng/túi, có thể được bán theo số túi. Trong mô hình đó, khách mua 3 túi, không phải mua một dòng 0,600 kg với giá được tính lại sau mỗi lần cân kho. Khối lượng 200 g là quy cách của một đơn vị bán; số túi là lượng giao dịch.

Ngược lại, rau bán 60.000 đồng/kg có thể cho khách chọn mục tiêu 1,500 kg rồi tính tiền theo lượng tịnh thực giao trong khoảng được phép. Khi đó cả đơn vị đo, độ chia nhỏ và mốc xác nhận khối lượng đều là một phần của quy tắc tính tiền.

Phải xác định trường hợp nào đang áp dụng trước khi thiết kế giỏ hàng, giữ tồn và hậu mãi. Không suy từ ảnh “gói 500 g”, tên sản phẩm hay số thập phân hiện trên giao diện.

### 1.2. Số lượng lẻ là khả năng nghiệp vụ, không phải chỉ là kiểu dữ liệu

- Một cuộn vải có thể bán theo mét với bước 0,1 m nếu cửa hàng cung cấp dịch vụ cắt như vậy.
- Một chai nguyên vẹn thường được đặt theo số chai; `0,5 chai` không hợp lệ nếu cửa hàng không có đơn vị bán nửa chai.
- Một thùng gồm 12 chai có thể cho mua 0,5 thùng nếu hợp đồng quy định đó là 6 chai. Nhưng không vì thế chấp nhận 0,53 thùng hoặc bất kỳ giá trị thập phân nào.
- Một đơn vị bán “bộ” có thể gồm nhiều thành phần nhưng vẫn phải nhận số bộ nguyên. Việc cho phép trả một thành phần của bộ là chính sách khác, không làm số bộ đặt ban đầu tự trở thành số lẻ.

Điều kiện số lượng phải bao gồm đơn vị, tối thiểu, tối đa và bước hợp lệ. Ví dụ: hàng cân cho đặt từ 0,200 kg, theo bước 0,050 kg. `0,350 kg` hợp lệ; `0,225 kg` không hợp lệ dù lớn hơn tối thiểu. Hệ thống nên nêu điều kiện để khách chọn lại, không âm thầm làm tròn lên rồi tính tiền.

## 2. Mô hình lượng của một dòng hàng cân

Lượng không chỉ có một giá trị “quantity” được thay đổi liên tục. Cần giữ rõ các góc nhìn để giải thích khách đã chọn gì và cửa hàng đã làm gì.

| Khái niệm | Ý nghĩa | Không được suy ra |
|---|---|---|
| Lượng dự kiến | Mục tiêu khách chọn khi tính giỏ | Chưa chứng minh lượng cuối đã giao |
| Khoảng chấp nhận | Cận dưới và cận trên được khách chấp nhận cho lần mua | Không phải quyền giao tùy ý nếu còn điều kiện khác |
| Lượng giữ | Tài nguyên được dành theo cơ chế giữ của cửa hàng | Không mặc nhiên là lượng phải thu tiền |
| Lượng cân tịnh được xác nhận | Kết quả đo của phần hàng cụ thể sau trừ bao bì theo quy tắc | Chưa tự chứng minh khách đã nhận hoặc tiền đã thu |
| Lượng thực giao | Phần hàng có bằng chứng giao theo cam kết | Không đồng nghĩa toàn bộ dòng đã được nhận đủ |
| Lượng khách đã nhận | Kết quả nhận được xác định theo bằng chứng phù hợp | Không xóa các phần đang thiếu hoặc tranh chấp |
| Lượng được chấp nhận trả/điều chỉnh | Phạm vi đã được duyệt theo chính sách | Không tự chứng minh đã hoàn tiền |

Một đơn có thể lưu giá trị ước tính khi khách chấp nhận, rồi bổ sung bản xác nhận lượng thực tế. Bản ước tính không cần bị xóa để “tránh hai số khác nhau”. Chính việc giữ cả hai cùng căn cứ chuyển tiếp giúp đối chiếu vì sao tiền cuối tăng hoặc giảm.

### 2.1. Khoảng chấp nhận phải đủ rõ để kiểm thử

Câu “trọng lượng có thể chênh lệch một chút” không cho biết khi nào được tự xử lý và khi nào cần khách xác nhận lại. Cần chốt ít nhất:

1. Mục tiêu và đơn vị đo.
2. Cận dưới, cận trên hoặc cách tính hai cận đó.
3. Cận có được tính vào khoảng hay không.
4. Độ chính xác của lượng đo và quy tắc đối chiếu.
5. Cách xử lý khi ngoài khoảng, khi khách không phản hồi hoặc khi không thể cung ứng.
6. Mức tiền tối đa và điều kiện tài chính khác, nếu lượng tăng làm tiền tăng.

Ví dụ mục tiêu 1,500 kg, cho phép từ **1,350 đến 1,650 kg**, gồm cả hai cận. Lượng xác nhận 1,420 kg nằm trong khoảng; 1,660 kg nằm ngoài. Không làm tròn 1,660 thành 1,650 để biến một kết quả ngoài phạm vi thành hợp lệ.

Khoảng lượng và trần tiền là hai điều kiện độc lập. Một kết quả cân nằm trong khoảng vẫn có thể làm tổng tiền vượt mức khách chấp nhận nếu giá, phí hoặc ưu đãi được tính theo những quy tắc khác. Ngược lại, không được giao thiếu dưới cận chỉ vì tiền cuối thấp hơn dự kiến.

### 2.2. Độ chia nhỏ khi chọn có thể khác độ chính xác khi cân

Khách có thể đặt mục tiêu theo bước 50 g, còn kho ghi nhận cân thực tế theo bước 10 g. Mục tiêu 1.500 g và thực tế 1.420 g đều có thể hợp lệ trong mô hình này. Không ép kết quả đo về bước nhập giỏ 50 g để cho hai trường “giống nhau”.

Tuy nhiên, độ chính xác không được hiểu như quyền tạo nhiều chữ số có vẻ chính xác hơn bằng chứng. Nếu nguồn đo chỉ xác nhận tới 10 g, không ghi thêm 1.421,37 g như kết quả đã biết. Độ phân giải của thiết bị, cách xử lý bì và điều kiện đo cần được xác định với bên vận hành; bài học không giả định mọi cân đều đáp ứng mọi mức chính xác.

## 3. Đơn vị chuẩn, quy đổi và làm tròn

### 3.1. Gắn đơn vị vào mọi phép tính

Lựa chọn hiển thị có thể là kg nhưng hồ sơ giao dịch vẫn phải phân biệt một lượng 1.500 **g** với 1.500 **kg**. Một cách tổ chức là quy về đơn vị nhỏ nhất được hỗ trợ, chẳng hạn gram nguyên, để so sánh lượng và cộng trừ nhất quán. Đây là lựa chọn minh họa; không bắt mọi ngành dùng gram.

Công thức cho giá theo kg và lượng xác nhận theo g:

```text
Tiền hàng trước giảm = Đơn giá cho 1 kg × Lượng tính tiền theo g / 1.000
```

Với giá 60.000 đồng/kg, lượng 1.420 g, kết quả là `60.000 × 1.420 / 1.000 = 85.200 đồng`. Khối lượng tịnh được dùng, không phải khối lượng cả hộp. Nếu bì thay đổi, kết quả đo cần chỉ ra bì đã dùng và phép trừ tương ứng, không trừ một giá trị mặc định không còn đúng.

Cần giữ rõ quan hệ giữa đơn vị nhập, đơn vị tính tiền và đơn vị quản lý tồn. Nếu một loại hàng dùng cân nặng để tính giá nhưng theo dõi khả năng cung ứng theo số khay, phải có quy tắc nối khay với phạm vi trọng lượng; không tự biến 1 khay thành 1 kg khi chưa có định mức hoặc kết quả đo.

### 3.2. Làm tròn tiền theo mốc được công bố

Giả sử cửa hàng dùng VND nguyên, tính tiền trước giảm của mỗi dòng từ lượng đã xác nhận rồi làm tròn tới đồng, tính khoản giảm của dòng rồi làm tròn tới đồng; phần đúng nửa đồng làm tròn lên. Quy tắc này chỉ là giả định của bộ mẫu.

Phải chốt thêm cách phân bổ nếu có khoản giảm toàn giỏ và phần dư làm tròn. Một khoản giảm 10.000 đồng chia cho ba dòng không thể vừa chia đều số nguyên vừa để cả ba nhận 3.333 đồng mà vẫn tuyên bố đã phân bổ đủ. Có thể dùng một thứ tự phân bổ phần dư xác định, miễn tổng các phần đúng khoản giảm và truy vết được.

Không làm tròn lượng trước rồi mới nhân giá nếu hợp đồng yêu cầu tính theo lượng đo chính xác. Không làm tròn tiền mỗi lần nhận sự kiện rồi cộng dồn chênh lệch nhiều lần. Bản tiền cuối cần tái lập được từ dữ kiện nguồn và phiên bản quy tắc.

### 3.3. Lượng đặt, lượng giao và lượng hoàn phải cùng căn cứ quy đổi

Khách mua 2 hộp, mỗi hộp 6 cốc, không được ghi trả 3 cốc bằng phép trừ `2 − 3`. Phải phân biệt 2 hộp đặt, 12 cốc cấu thành và 3 cốc được chấp nhận trả nếu chính sách cho phép. Tương tự, một dòng hàng cân đã xác nhận 1.420 g không được ghi trả 0,2 mà bỏ đơn vị.

Nếu bao gói hoặc quy cách hiện tại thay đổi sau mua, hậu mãi vẫn dùng quy cách của dòng đã chốt. Việc cửa hàng đổi từ hộp 6 sang hộp 4 không làm đơn cũ tự có ít hàng hơn hoặc đổi số tiền đã trả cho mỗi phần.

## 4. Giữ hàng trước khi biết lượng chính xác

### 4.1. Chọn một chính sách giữ có thể bảo vệ cam kết

Cửa hàng phải quyết định lượng nào được dùng để kiểm tra và giữ. Có thể giữ theo cận trên đã cho phép, theo đơn vị gói thực có hoặc theo một cơ chế năng lực khác phù hợp vận hành. Không có một công thức duy nhất đúng cho mọi hàng cân.

Nếu giữ theo lượng dự kiến nhưng cho phép giao tăng, cần giải thích nguồn cung cho phần tăng và hành vi khi phần đó không còn. Không được đồng thời hứa cận trên cho nhiều khách rồi viện lý do “ước tính” khi tổng thực tế vượt lượng khả dụng.

Trong bộ mẫu của bài, cửa hàng **giữ bằng cận trên** cho các dòng cân. Sau khi xác nhận lượng thực tế hợp lệ và chốt phân bổ, phần không dùng được giải phóng đúng một lần. Cách này bảo vệ phần tăng cho phép nhưng làm lượng sẵn bán tạm thời thấp hơn so với giữ theo mục tiêu; đây là một đánh đổi vận hành có chủ đích.

### 4.2. Chuyển giữ sang tiêu thụ không được trừ hai lần

Giả sử có 1.100 g nho khả dụng, giữ 1.100 g cho một dòng và cuối cùng giao 1.080 g:

- Khi giữ: lượng còn có thể nhận mới là 0 g trong phạm vi nguồn này.
- Khi thực hiện: 1.080 g được ghi nhận đã dùng cho dòng; 20 g không dùng được nhả theo quy tắc.
- Sau hoàn tất và không có phân bổ khác: lượng vật lý khả dụng còn 20 g, không phải âm 1.080 g vì vừa trừ giữ vừa trừ giao hai lần.

Nếu mức đặt nhỏ nhất là 200 g thì còn 20 g không có nghĩa đủ cho một đơn mới 200 g. Phải kiểm tra lượng yêu cầu của đơn mới. Có lượng dư và có thể đáp ứng một dòng hợp lệ là hai điều khác nhau.

Hao hụt, loại bỏ hàng lỗi hoặc sai số kiểm kê cần có tác động riêng. Không dùng việc “nhả phần giữ dư” để che một phần hàng đã hỏng hoặc không còn bán được.

### 4.3. Tranh phần tồn cuối phải theo đúng tài nguyên

Hai khách chọn cùng sản phẩm cha nhưng khác cỡ hoặc khác loại đóng gói có thể không tranh cùng nguồn. Ngược lại, hai chào bán hoặc hai quy cách bán có thể dùng chung một lô cân. Cần xác định đúng biến thể, nguồn và lượng cần giữ, không cộng tồn theo nhãn hiển thị.

Khi hai yêu cầu cùng cần 1.100 g từ nguồn chỉ còn 1.100 g, không được cả hai giữ thành công. Yêu cầu thua phải nhận kết quả không đáp ứng hoặc phương án khác theo chính sách; không âm thầm giảm lượng dưới cận để làm cả hai có đơn.

## 5. Từ kết quả cân tới số phải trả

Một kết quả cân hợp lệ cần gắn với đúng dòng, phần đáp ứng và phiên bản. Nếu phải cân lại, kết quả mới phải thay thế hoặc điều chỉnh kết quả cũ có truy vết, không được cộng thêm như thể đã giao một phần độc lập mới.

```mermaid
flowchart TD
    A["Khách chọn lượng và khoảng chấp nhận"] --> B["Tính tiền dự kiến và kiểm tra trần tiền"]
    B --> C["Giữ tài nguyên theo chính sách"]
    C --> D["Cân và xác nhận lượng tịnh đúng dòng"]
    D --> E{"Lượng nằm trong khoảng?"}
    E -->|Không| F["Yêu cầu xác nhận lại hoặc xử lý không đáp ứng"]
    E -->|Có| G["Tính giá và ưu đãi theo lượng xác nhận"]
    G --> H{"Tiền và điều kiện thanh toán còn hợp lệ?"}
    H -->|Không| I["Giữ giao dịch chờ quyết định không tự thu thêm"]
    H -->|Có| J["Chốt tiền cuối và ghi tác động một lần"]
    J --> K["Giao đúng phần lượng và theo dõi bằng chứng nhận"]
    K --> L["Xét hậu mãi theo dòng và tiền đã chốt"]
```

### 5.1. Quyền dùng ưu đãi có thể phụ thuộc lượng cuối

Nếu giảm 10% mọi hàng cân không có ngưỡng, lượng tăng hoặc giảm trong khoảng chỉ làm tiền giảm tỷ lệ thuận theo phần hàng đủ điều kiện. Nhưng mã yêu cầu “mua đủ 2 kg” cần chốt dùng tổng dự kiến, tổng được xác nhận hay tổng thực giao để xét ngưỡng.

Ví dụ hai dòng dự kiến tổng 2,000 kg nhưng cuối chỉ 1,940 kg. Không được vừa xét ngưỡng theo dự kiến khi có lợi cho khách, vừa tính giảm theo thực tế khi có lợi cho cửa hàng mà không có chính sách nhất quán. Nếu quyền ưu đãi đã được bảo đảm tại một mốc, ghi rõ phạm vi bảo đảm; nếu phải tính lại, khách phải được biết điều kiện và cách xử lý số tiền thay đổi.

Tương tự, phí giao miễn theo ngưỡng tiền cần được tách khỏi giảm giá hàng. Một lượng cuối thấp hơn có thể làm mất ngưỡng theo một chính sách, nhưng không tự cho phép cộng phí sau mua ngoài điều kiện đã chấp nhận.

### 5.2. Trần tiền, giữ tiền và tiền đã thu không phải một số

Khách chấp nhận mức tối đa 410.000 đồng không chứng minh cửa hàng đã thu 410.000 đồng. Trong một phương thức hỗ trợ giữ tiền rồi thu theo số cuối, cần theo dõi riêng hạn mức đang giữ, số đã thu và phần được giải phóng. Nếu phương thức không hỗ trợ cách đó, luồng phải khác; không đặc tả khả năng tài chính không tồn tại.

Nếu đã thu theo ước tính và tiền cuối thấp hơn, có thể phát sinh nghĩa vụ hoàn chênh lệch. Nếu tiền cuối cao hơn, cần căn cứ cho khoản bổ sung hoặc phương án giảm lượng/hủy theo thỏa thuận. Không tự thực hiện một lần thu mới chỉ vì có trọng lượng tăng.

Với COD, số phải thu cần đúng số cuối được chấp nhận và gắn đúng kiện/phần giao. Một lần tiền về sau không được tạo lại nghĩa vụ giao hoặc ghi nhận doanh thu lặp. Bài này chỉ mô tả kết quả nghiệp vụ, không giả định một nhà cung cấp thanh toán cụ thể.

## 6. Ví dụ hoàn chỉnh: hai dòng cân và một dòng đóng túi

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc bán ba mặt hàng sau. Giá trong ví dụ đã bao gồm các thành phần giá phải trả cho hàng; không cộng thêm thuế hay phụ phí khác. Tất cả khoản tiền đều tính bằng đồng.

| Dòng | Mặt hàng và đơn vị bán | Lượng khách chọn | Khoảng được chấp nhận | Đơn giá | Lượng giữ |
|---|---|---:|---:|---:|---:|
| L1 | Cà chua bán theo kg | 1,500 kg | 1,350–1,650 kg | 60.000/kg | 1.650 g |
| L2 | Nho bán theo kg | 1,000 kg | 0,900–1,100 kg | 150.000/kg | 1.100 g |
| L3 | Hạt, túi 200 g | 3 túi | Đúng 3 túi | 50.000/túi | 3 túi |

Các giả định độc lập cần giữ:

- Lượng mục tiêu của hàng cân nhập theo bước 50 g; kết quả cân xác nhận theo bước 10 g. Hai cận ở bảng đều được tính vào khoảng chấp nhận.
- Cận trên được giữ từ cùng nguồn hàng dùng cho lần mua. Trước giao dịch có 5.000 g cà chua, 1.100 g nho và 5 túi hạt khả dụng; không có phân bổ hay hao hụt khác trong ca này.
- Giảm 10% **chỉ tiền hai dòng hàng cân**, tính lại theo lượng được xác nhận; không có ngưỡng, không có trần giảm và không cộng mã khác.
- Dòng túi có giá theo túi, không cân lại để thay đổi giá. Phí giao cố định 20.000 đồng cho cả ca; không thay đổi khi lượng cân nằm trong khoảng.
- Khách chấp nhận cơ chế điều chỉnh theo lượng thực tế trong khoảng, tổng cuối không vượt 410.000 đồng. Phương thức của riêng ca mẫu hỗ trợ giữ hạn mức 410.000 đồng, sau đó thu đúng số cuối và giải phóng phần còn lại.
- Cửa hàng chỉ chốt giao khi cả ba dòng đáp ứng được các điều kiện. Không có nhánh tự giao một phần trong luồng thành công này.
- Các nhánh hậu mãi dưới đây giả định yêu cầu đã được xét và chấp nhận theo chính sách của ví dụ; không suy ra mọi thực phẩm luôn được trả. Hàng trả không tự được cộng lại vào khả dụng.

### 6.2. Bản tính dự kiến và bản xác nhận cuối

Kết quả cân tịnh hợp lệ: L1 là **1.420 g**, L2 là **1.080 g**. Dòng L3 đủ 3 túi. Cả hai kết quả cân đều nằm trong khoảng, đúng độ chia 10 g.

| Thành phần | Theo lượng dự kiến | Theo lượng xác nhận |
|---|---:|---:|
| L1 trước giảm | 1,500 × 60.000 = 90.000 | 1,420 × 60.000 = 85.200 |
| L1 giảm 10% | 9.000 | 8.520 |
| L1 tiền hàng phải trả | 81.000 | **76.680** |
| L2 trước giảm | 1,000 × 150.000 = 150.000 | 1,080 × 150.000 = 162.000 |
| L2 giảm 10% | 15.000 | 16.200 |
| L2 tiền hàng phải trả | 135.000 | **145.800** |
| L3 tiền 3 túi | 150.000 | **150.000** |
| Phí giao | 20.000 | **20.000** |
| **Tổng** | **386.000** | **392.480** |

Tiền cuối tăng **6.480 đồng** so với ước tính, nhưng vẫn không vượt trần 410.000 đồng. Số thu là **392.480 đồng**, không phải mức giữ 410.000 đồng và cũng không phải 386.000 đồng ước tính. Phần hạn mức không thu là **17.520 đồng**; theo giả định nó được giải phóng, không ghi là một khoản hoàn từ tiền đã thu.

Tổng kiểm tra theo một đường khác: hàng cân trước giảm `85.200 + 162.000 = 247.200`; giảm `24.720`; hàng cân sau giảm `222.480`; cộng túi `150.000` và phí `20.000` bằng **392.480 đồng**.

### 6.3. Nhật ký đầu-cuối cần bàn giao

| Mốc | Sự kiện và bằng chứng | Lượng/tài nguyên | Tiền và kết quả cho khách |
|---|---|---|---|
| E1 | Khách xác nhận giỏ C-71 phiên bản 3 | Mục tiêu, khoảng và 3 túi ở bảng 6.1 | Thấy 386.000 dự kiến, trần 410.000 và quy tắc điều chỉnh |
| E2 | Yêu cầu đặt R-71 giữ đủ ba dòng | Giữ 1.650 g L1, 1.100 g L2, 3 túi L3 | Một yêu cầu nghiệp vụ có thể tra cứu, chưa suy đã thu |
| E3 | Xác nhận giữ hạn mức của phương thức mẫu | Không tạo giữ hàng mới | Giữ tiền tối đa 410.000; tiền đã thu vẫn 0 |
| E4 | Kho xác nhận cân W-71 cho đúng phần đáp ứng | L1 1.420 g, L2 1.080 g, L3 3 túi | Có dữ kiện để tính bản tiền cuối; chưa báo đã giao |
| E5 | Chốt bản tiền F-71 | Phân bổ thực hiện đúng lượng xác nhận, giải phóng phần giữ dư một lần | Tổng 392.480, còn trong trần, khách được cung cấp bản cuối |
| E6 | Có kết quả thu hợp lệ gắn F-71 | Không giữ hoặc đóng gói thêm | Đã thu 392.480; phần hạn mức còn lại được giải phóng theo phương thức |
| E7 | Giao và nhận theo bằng chứng của ca | Nhận 1.420 g, 1.080 g và 3 túi | Không coi tin thu tiền là bằng chứng nhận hàng |
| E8 | Chấp nhận yêu cầu Q-71 cho 200 g L1 | Khoanh đúng 200 g của L1; không tác động L2/L3 | Có nghĩa vụ hoàn 10.800 theo chính sách, chưa báo đã hoàn |
| E9 | Kết quả hoàn Q-71 hoàn thành | Ghi lượng đã được xử lý; hàng nhận lại phải qua quyết định riêng nếu có | Đã hoàn 10.800; tiền thu ròng còn 381.680 |

Dấu nhận diện R-71 và W-71 dùng để nối đúng yêu cầu và kết quả, không phải đề xuất cấu trúc khóa bắt buộc. Một thông báo lặp của cùng tác động phải được nhận diện. Nếu kho cân lại trước E5 và xác nhận bản mới, hồ sơ phải chỉ ra bản nào còn hiệu lực; không cộng hai lần khối lượng.

### 6.4. Đối soát lượng và tiền sau luồng

| Tài nguyên | Trước giao dịch | Giữ trước khi cân | Lượng dùng thực hiện | Phần giữ không dùng | Khả dụng còn lại sau thực hiện |
|---|---:|---:|---:|---:|---:|
| Cà chua | 5.000 g | 1.650 g | 1.420 g | 230 g | **3.580 g** |
| Nho | 1.100 g | 1.100 g | 1.080 g | 20 g | **20 g** |
| Túi hạt | 5 túi | 3 túi | 3 túi | 0 túi | **2 túi** |

Đây là kết quả trước mọi quyết định nhập lại hàng hậu mãi. Không cộng ngay 200 g được chấp nhận trả vào 3.580 g cà chua khả dụng; tình trạng thực tế, chính sách và bằng chứng kiểm nhận vẫn cần được xử lý riêng.

Hoàn 200 g L1: tiền trước giảm `60.000 × 200 / 1.000 = 12.000`; giảm phân bổ cho phần đó `1.200`; tiền thực trả của phần được hoàn là **10.800 đồng**. Không lấy giá niêm yết 12.000 đồng, không lấy tỷ lệ 200/1.500 theo lượng dự kiến và không tự hoàn một phần phí giao cố định.

Sau hoàn thành: `392.480 − 10.800 = 381.680 đồng`. Phần tiền hàng L1 còn gắn với lượng chưa trả là `76.680 − 10.800 = 65.880 đồng`, tương ứng **1.220 g** theo chính sách tỷ lệ của ca này. Tổng lại: `65.880 + 145.800 + 150.000 + 20.000 = 381.680 đồng`.

Nếu tiếp nhận yêu cầu khác cho L1 trong khi Q-71 vẫn đang xử lý, phải trừ cả 200 g đã dành cho Q-71 khỏi lượng còn có thể xét mới, không đợi đến lúc hoàn tiền xong mới bảo vệ phần lượng. Lặp Q-71 trả kết quả hiện có, không tạo lần hoàn 10.800 đồng thứ hai.

### 6.5. Những quyết định thiết kế và nhánh ngoại lệ độc lập

**Các lựa chọn cần giải thích:** giữ cận trên bảo vệ khả năng giao tăng; lưu lượng xác nhận tách mục tiêu giúp giải thích chênh lệch; giảm theo dòng không ngưỡng làm căn cứ hoàn xác định; trần tiền độc lập với khoảng lượng ngăn thu vượt; tách giữ tiền và thu tiền không biến phần giải phóng thành hoàn giả.

Những nhánh sau là các ca độc lập, không cộng dồn với luồng chính:

- **L1 cân được 1.660 g:** ngoài cận trên 1.650 g, chưa được chốt giao theo chấp nhận cũ. Cân/chọn lại trong khoảng nếu vận hành cho phép, hoặc yêu cầu xác nhận một phương án mới. Không cắt số trên hồ sơ còn hàng thực vẫn là 1.660 g.
- **Hai yêu cầu tranh 1.100 g nho cuối:** chỉ một yêu cầu được giữ đủ nguồn theo chính sách mẫu. Yêu cầu còn lại không được báo nhận bán toàn giỏ; các phần đã giữ cần hoàn tác và phần tiền được xử lý theo kết quả thực có.
- **Kết quả thu E6 mất phản hồi:** giữ trạng thái chờ xác minh gắn cùng giao dịch; không khởi tạo một lần thu 392.480 đồng độc lập. Chỉ có thông báo xác nhận hợp lệ mới được ghi đã thu.
- **Lượng hợp lệ nhưng tổng tiền vượt mức được chấp nhận do một điều kiện khác:** dừng trước thu/giao theo cam kết cũ và xử lý xác nhận lại hoặc phương án không đáp ứng. Không dùng câu “hàng cân có chênh lệch” để bỏ qua trần tiền.

## 7. Tiêu chí nghiệm thu có thể kiểm chứng

### AC1 — Không chấp nhận số lẻ sai đơn vị bán

**Given** L3 bán theo túi nguyên 200 g, **When** khách nhập 1,5 túi, **Then** yêu cầu không được chấp nhận như 1,5 túi hợp lệ và cũng không tự chuyển thành 300 g hàng cân. Khách nhận quy tắc để chọn lại.

### AC2 — Không đánh đồng bước chọn và bước cân

**Given** L1 cho chọn mục tiêu theo 50 g và ghi lượng cân theo 10 g, **When** khách chọn 1.500 g rồi kho xác nhận 1.420 g trong khoảng, **Then** 1.420 g không bị từ chối chỉ vì không là bội số 50 g; căn cứ tính tiền dùng đúng lượng được phép xác nhận.

### AC3 — Không đưa lượng ngoài khoảng vào luồng tự chốt

**Given** khoảng L1 là 1.350–1.650 g gồm hai cận, **When** lượng tịnh xác nhận là 1.660 g, **Then** bản tiền/giao của chấp nhận cũ không được tự chốt. Kết quả ngoài khoảng được giữ đúng để xử lý, không sửa số đo thành cận trên.

### AC4 — Phần tồn cuối không được giữ hai lần

**Given** còn 1.100 g nho trong cùng nguồn, không có giữ trước, **When** hai yêu cầu độc lập cùng cần giữ 1.100 g, **Then** tổng giữ hợp lệ không vượt 1.100 g. Việc gửi lại yêu cầu thắng không giữ thêm 1.100 g.

### AC5 — Cân lại không cộng thêm lượng giao

**Given** một phần đáp ứng đã có kết quả cân cũ nhưng chưa chốt tiền, **When** kết quả cân mới được xác nhận thay thế bản cũ cho cùng phần, **Then** hồ sơ chỉ có một bản lượng hiệu lực cho phép tính cuối; lịch sử bản cũ vẫn truy vết được, không cộng hai bản thành tổng giao.

### AC6 — Thu theo tiền cuối có căn cứ, không theo hạn mức giữ

**Given** bản cuối của ca mẫu là 392.480 đồng, hạn mức 410.000 đồng, **When** thu được xác nhận, **Then** số đã thu là 392.480; 17.520 còn lại được theo dõi đúng là phần hạn mức không thu, không ghi nhận hoàn từ một khoản thu 410.000 không xảy ra.

### AC7 — Hoàn dựa trên lượng thực và ưu đãi đã chốt

**Given** L1 đã giao 1.420 g, tiền hàng sau giảm 76.680 đồng, **When** yêu cầu cho 200 g được chấp nhận theo chính sách mẫu, **Then** nghĩa vụ hoàn là 10.800 đồng; L2, L3 và phí giao không bị thay đổi. Chỉ ghi đã hoàn khi kết quả hoàn có bằng chứng phù hợp.

### AC8 — Yêu cầu chồng phần lượng không làm vượt quyền lợi

**Given** Q-71 cho 200 g L1 đã được chấp nhận và còn đang hoàn, **When** một yêu cầu mới xin trả cả 1.420 g của chính dòng đó, **Then** hệ thống đối chiếu phần đã dành/đã xử lý, không duyệt thêm toàn bộ 1.420 g. Gửi lại Q-71 không sinh nghĩa vụ hoàn mới; yêu cầu hợp lệ cho phần còn lại vẫn được xét theo chính sách.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch | Cách sửa cụ thể |
|---|---|---|
| Cho mọi dòng nhập số thập phân vì hệ thống hỗ trợ số lẻ | Khách đặt nửa túi hoặc một phần bộ không cung ứng được | Cấu hình đơn vị, bước và tập lượng hợp lệ theo mặt hàng bán |
| Dùng lượng dự kiến làm lượng đã giao | Tính sai tiền và quyền trả khi cân lệch | Giữ mục tiêu riêng, bổ sung lượng xác nhận và bằng chứng đáp ứng |
| Nhân giá/kg với gram mà không quy đổi | Tiền lớn gấp 1.000 lần | Đưa đơn vị và hệ số vào công thức; kiểm bằng một bộ dữ kiện mẫu |
| Cân ngoài khoảng nhưng sửa về cận để cho qua | Hồ sơ sai hàng thực giao, mất căn cứ chấp nhận | Giữ nguyên kết quả đo, đi nhánh cân/chọn lại hoặc xác nhận phương án mới |
| Giữ theo mục tiêu nhưng hứa cận trên cho mọi khách | Phần tăng của nhiều đơn tranh nguồn không còn đủ | Chốt chính sách giữ và cách phân bổ phần tăng, kiểm tranh tồn theo đúng tài nguyên |
| Giải phóng phần giữ dư mỗi lần nhận tin cân lặp | Tăng khả dụng giả và bán vượt | Gắn tác động giải phóng với bản lượng hiệu lực, nhận diện lặp và thay thế có truy vết |
| Thu mức giữ tiền rồi coi phần không dùng là hoàn mặc định | Báo sai dòng tiền, có thể tạo hoàn từ khoản chưa thu | Tách hạn mức, đã thu, chưa thu và đã hoàn theo bằng chứng thực tế |
| Dùng giá hoặc quy cách hiện tại để hoàn đơn cũ | Hoàn thiếu/thừa, tính sai lượng gốc khi đổi gói | Tra bản lượng, đơn giá, quy đổi và phân bổ ưu đãi đã chốt cho dòng |
| Chỉ trừ lượng đã hoàn xong khi xét yêu cầu mới | Hai hồ sơ cùng được dành cho một phần hàng | Tính cả lượng/tiền đang cam kết cho yêu cầu được chấp nhận và còn xử lý |

## Bài thực hành

### Bài 1 — Phân biệt số lẻ và quy cách bán

Cửa hàng có ba chào bán độc lập: gạo cân theo kg, cho mục tiêu từ 0,500 kg theo bước 0,250 kg; hộp 6 cốc bán theo hộp nguyên; dây bán theo mét với bước 0,1 m và tối thiểu 0,5 m. Khách lần lượt yêu cầu 0,750 kg gạo, 0,5 hộp cốc và 0,55 m dây.

Hãy lập bảng hợp lệ/không hợp lệ, nêu quy tắc bị vi phạm và thông tin phải hiển thị để khách chọn lại. Không tự giả định cửa hàng bán cốc lẻ hoặc cho cắt dây theo centimet.

### Bài 2 — Tính tiền từ cân thực tế rồi hoàn một phần

Một dòng táo có mục tiêu 2,000 kg, khoảng chấp nhận 1,800–2,200 kg, giữ theo cận trên; giá 80.000 đồng/kg. Kho xác nhận 1,950 kg tịnh. Giảm 10% tiền táo, không ngưỡng, không trần; phí giao cố định 15.000 đồng. Không có khoản phải cộng khác. Khách chấp nhận điều chỉnh trong khoảng với trần tổng 180.000 đồng. Phương thức của ca hỗ trợ giữ tối đa trần rồi thu đúng số cuối.

Tính tiền dự kiến, tiền cuối, phần hạn mức không thu, và tiền hoàn nếu sau nhận hàng có yêu cầu cho 0,300 kg đã được chấp nhận. Chính sách giữ nguyên giảm đã phân bổ, không hoàn phí giao trong nhánh này. Tách thời điểm đã duyệt hoàn khỏi đã hoàn thành.

### Bài 3 — Thiết kế cân lại và tranh phần cuối

Nguồn hàng còn 1.000 g, mỗi yêu cầu mục tiêu 900 g với khoảng 800–1.000 g. Cửa hàng giữ cận trên, không bán vượt; hai yêu cầu R-A/R-B đến đồng thời và chưa có giữ trước. Yêu cầu thắng được cân lần đầu 960 g nhưng sau đó kho xác nhận cân lại 940 g cho **cùng phần hàng**, trước khi chốt tiền. Thông báo cân lại bị gửi hai lần. Khối lượng tính tiền của lần cân sau là 940 g. Đơn giá 100.000 đồng/kg, không giảm hoặc phí giao. Chỉ được khởi tạo thu khi lượng và tiền đã chốt hợp lệ.

Hãy viết hai nhánh kết quả theo bên thắng giữ, lượng dùng tính tiền, lượng dư khả dụng sau thực hiện và ba tiêu chí nghiệm thu để việc cân lại/gửi lại không tạo hàng hoặc tiền trùng. Không giả định R-A thắng vì tên xuất hiện trước.

### Bài 4 — Bàn giao lượng cân và quyền trả khi khoản hoàn còn chờ

Một đơn độc lập có L1 là lê bán theo kg: mục tiêu 1,500 kg, khoảng chấp nhận 1,350–1,650 kg gồm hai cận, giá 100.000 đồng/kg, giảm 10% không ngưỡng và không trần. L2 là 2 túi hạt nguyên, giá 40.000 đồng/túi, không giảm; phí giao cố định 20.000 đồng. Khách chấp nhận điều chỉnh trong khoảng với trần tổng 260.000 đồng. Phương thức của ca cho giữ tối đa 260.000 rồi thu đúng số cuối; phần không thu được giải phóng, không coi là hoàn.

Nguồn trước đơn có 2.000 g lê và 5 túi khả dụng, không có giữ trước hay hao hụt. Chính sách giữ cận trên cho L1 và đúng số túi cho L2. Kho ghi W4-1 là 1.610 g, sau đó xác nhận W4-2 là **1.620 g thay thế W4-1 cho cùng phần hàng**, trước khi chốt tiền. W4-2 được nhận hai lần. Sau khi tiền cuối đã thu và cả hai dòng đã nhận đủ, hồ sơ Q4 được chấp nhận cho **300 g lê**, số hoàn theo giá sau giảm đã chốt, không hoàn phí giao; kết quả hoàn hiện vẫn đang xử lý. Một yêu cầu Q5 khác mã tiếp tục xin trả **1.400 g của chính L1**. Chính sách không duyệt hai hồ sơ chồng phần lượng; hàng trả không tự nhập lại khả dụng. Mọi dữ kiện của bài này độc lập với các bài trước.

Hãy bàn giao: (a) bảng dự kiến, tiền cuối, hạn mức không thu và tiền hoàn đã duyệt/đã hoàn tại thời điểm Q4 còn chờ; (b) bảng lượng giữ, lượng dùng, phần nhả và lượng còn có thể xét trả; (c) kết quả cho Q5 và tiền thu ròng sau khi riêng Q4 được xác nhận hoàn thành; (d) ba tiêu chí Given–When–Then cho cân thay thế, tin lặp và yêu cầu chồng lượng. Không giả định đã hoàn tiền chỉ vì Q4 được duyệt.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Bảng kiểm tra theo quy tắc của từng chào bán:

| Yêu cầu | Kết quả | Căn cứ và thông tin chọn lại |
|---|---|---|
| 0,750 kg gạo | Hợp lệ | Đạt tối thiểu 0,500 kg và đúng bước 0,250 kg; chưa tự suy đã giữ hoặc giao |
| 0,5 hộp cốc | Không hợp lệ | Chỉ bán hộp nguyên; hiển thị 1 hộp gồm 6 cốc là một lựa chọn hợp lệ, không tự chuyển thành đơn 3 cốc |
| 0,55 m dây | Không hợp lệ | Đạt tối thiểu nhưng sai bước 0,1 m; cho khách chọn lại, chẳng hạn 0,5 m hoặc 0,6 m, không âm thầm tăng lên rồi thu thêm |

Quy cách mô tả vật chứa và khả năng chia nhỏ của đơn vị bán là hai điều khác nhau, nên không dùng một phép làm tròn chung để sửa cả ba yêu cầu.

**Bài 2.** Dự kiến: tiền táo trước giảm 160.000, giảm 16.000, cộng phí 15.000 thành **159.000 đồng**. Thực tế: `1,950 × 80.000 = 156.000`; giảm 15.600; tiền hàng 140.400; cộng phí thành **155.400 đồng**. Tiền cuối trong trần 180.000; phần hạn mức không thu là **24.600 đồng**, không gọi là hoàn nếu chưa từng thu. Hoàn 0,300 kg: `0,300 × 80.000 × 90% = 21.600 đồng`. Khi mới duyệt, ghi nghĩa vụ hoàn 21.600 và tiền đã hoàn vẫn 0. Sau xác nhận hoàn thành, tiền thu ròng là **133.800 đồng**. Phí 15.000 giữ nguyên theo giả định; phần táo chưa trả 1,650 kg có giá sau giảm 118.800, cộng phí đúng 133.800.

**Bài 3.** R-A hoặc R-B đều có thể là bên thắng; chỉ bên đó giữ 1.000 g và được tiếp tục, bên kia không đủ nguồn theo ca. Cân sau thay thế bản 960 g nên tiền cuối là **94.000 đồng** từ 940 g, không cộng 960 + 940 và không thu lại khi nhận tin lặp. Sau thực hiện không có hao hụt hay phân bổ khác, nguồn còn **60 g** khả dụng; không giải phóng thêm 60 g lần thứ hai.

Ba tiêu chí có thể viết: (1) tổng giữ của R-A/R-B không vượt 1.000 g và gửi lại yêu cầu thắng không tăng giữ; (2) xác nhận bản cân sau làm một lượng 940 g hiệu lực cho đúng phần, lưu bản 960 g để truy vết nhưng không tính cộng; (3) mọi tin lặp của bản sau giữ nguyên tác động lượng 940 g, khả dụng 60 g và tối đa một lần thu hợp lệ 94.000 đồng cho nghĩa vụ đó. Nếu kết quả thu chưa rõ thì tiếp tục xác minh giao dịch gốc, không tạo khoản thu độc lập.

**Bài 4.** W4-2 thay W4-1, nên L1 tính theo 1.620 g, không theo 1.610 g và không cộng thành 3.230 g. Lượng cuối trong khoảng; L2 vẫn là 2 túi, không tự chuyển thành một dòng hàng cân để tính lại giá.

| Chỉ tiêu tiền | Kết quả và căn cứ |
|---|---|
| Tổng dự kiến | Lê `1,500 × 100.000 × 90% = 135.000`; cộng 80.000 tiền túi và 20.000 phí = **235.000 đồng** |
| Tổng cuối đã thu | Lê `1,620 × 100.000 × 90% = 145.800`; cộng 80.000 và 20.000 = **245.800 đồng** |
| Hạn mức không thu | `260.000 − 245.800 = 14.200 đồng`, là phần giải phóng giữ tiền, không phải tiền đã hoàn |
| Q4 đã được duyệt | `0,300 × 100.000 × 90% = 27.000 đồng` phải hoàn cho đúng 300 g |
| Q4 còn đang xử lý | Tiền đã hoàn **0 đồng**; nghĩa vụ hoàn còn mở **27.000 đồng**; tiền thu ròng hiện vẫn **245.800 đồng** |
| Sau xác nhận Q4 hoàn thành | Đã hoàn **27.000 đồng**, tiền thu ròng **218.800 đồng**; không cộng 14.200 đồng giải phóng vào tổng hoàn |

| Phạm vi | Giữ ban đầu | Dùng thực hiện | Nhả giữ dư một lần | Khả dụng sau thực hiện | Lượng còn có thể xét trả mới khi Q4 đã được chấp nhận |
|---|---:|---:|---:|---:|---|
| L1 lê | 1.650 g | 1.620 g | 30 g | **380 g** = 2.000 − 1.620 | **1.320 g** = 1.620 − 300; không đợi Q4 hoàn xong mới dành 300 g |
| L2 hạt | 2 túi | 2 túi | 0 túi | **3 túi** = 5 − 2 | 2 túi theo dữ kiện, vẫn phải xét điều kiện trả riêng nếu có yêu cầu |

Q5 yêu cầu 1.400 g lớn hơn 1.320 g còn có thể xét, nên **không được duyệt nguyên yêu cầu**. Cần phản hồi phần vượt 80 g để khách sửa yêu cầu hoặc xử lý theo quy trình đã công bố, không âm thầm coi Q5 là bản gửi lại Q4, không tự tăng lượng được trả và không tự duyệt 1.320 g thay khách. Phần 1.320 g còn lại có tiền hàng sau giảm 118.800 đồng; cộng L2 80.000 và phí 20.000 đúng 218.800 sau khi Q4 hoàn thành. Con số 380 g sẵn bán thuộc nguồn tồn sau giao; 1.320 g còn có thể xét trả thuộc quyền hậu mãi của khách, không phải hai cách đo cùng một số dư kho.

Ba tiêu chí nghiệm thu:

1. **Given** W4-1 và W4-2 thuộc cùng phần đáp ứng, W4-2 được xác nhận thay thế trước chốt, **When** tính bản tiền cuối, **Then** dùng đúng 1.620 g, giữ lịch sử 1.610 g và chốt 245.800 đồng, không cộng hai kết quả đo.
2. **Given** tác động W4-2 đã được áp dụng, **When** nhận lại cùng sự kiện, **Then** không nhả thêm 30 g, không tạo thêm khoản thu; tồn sau thực hiện vẫn 380 g lê và 3 túi. Trạng thái thu chỉ theo kết quả thực của giao dịch gốc.
3. **Given** Q4 đã dành 300 g và 27.000 đồng nhưng chưa hoàn xong, **When** nhận Q5 cho 1.400 g hoặc nhận lại Q4, **Then** Q5 không được duyệt vượt 1.320 g còn có thể xét, còn Q4 nhận lại kết quả cũ. Chỉ xác nhận hoàn thành của đúng Q4 mới làm tiền đã hoàn tăng 27.000 đồng một lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bước khách chọn mục tiêu và độ chính xác của kết quả cân có thể khác nhau mà không mâu thuẫn?
2. Khoảng lượng hợp lệ có tự bảo đảm tiền cuối nằm trong mức khách chấp nhận không? Cần đối chiếu thêm điều gì?
3. Khi giữ theo cận trên rồi giao thấp hơn cận đó, vì sao không được vừa trừ lượng giữ vừa trừ lại toàn bộ lượng giao khỏi cùng số dư khả dụng?
4. Phần hạn mức được giải phóng và khoản hoàn tiền đã thu khác nhau ở căn cứ nào? Vì sao trộn hai số làm sai đối soát?
5. Khi cân lại hoặc tiếp nhận thêm yêu cầu trả, vì sao phải chỉ rõ đó là thay thế cùng phần hàng hay một phần độc lập mới?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Bước chọn là quy tắc nhận nhu cầu; độ chính xác cân là quy tắc ghi nhận bằng chứng.** Khách có thể chọn theo 50 g còn kho xác nhận theo 10 g. Điều kiện là đơn vị, khoảng và cách tính tiền đã rõ; không ép số đo hợp lệ về bước nhập giỏ hoặc tạo chữ số mà nguồn đo không chứng minh.
2. **Không.** Phải tính lại theo đúng lượng hiệu lực, giá, ưu đãi, phí và quy tắc làm tròn, rồi so với trần tiền và điều kiện thanh toán. Lượng trong khoảng không cho phép thu vượt trần; tiền thấp hơn trần cũng không cho phép giao dưới cận.
3. **Giữ là dành tài nguyên, còn thực hiện là chuyển cách sử dụng phần đã dành.** Nếu hai thao tác cùng giảm lại toàn bộ nguồn một lần nữa sẽ trừ kép. Cần đối soát phần thực dùng, phần nhả và tồn vật lý để cùng một lượng hàng chỉ bị tiêu thụ một lần, không tăng khả dụng giả khi tin nhả bị lặp.
4. **Giải phóng áp cho phần được giữ nhưng chưa thu; hoàn áp cho tiền đã thu có nghĩa vụ trả lại.** Khách có thể thấy khả năng sử dụng tiền được khôi phục ở cả hai trường hợp, nhưng sổ giao dịch phải khác. Gộp phần chưa thu vào tổng hoàn sẽ làm sai số đã thu, tiền thu ròng và giới hạn hoàn còn lại.
5. **Định danh phần hàng quyết định tác động được thay thế hay cộng mới.** Cân lại cùng phần không làm lượng giao tăng thêm; yêu cầu trả khác mã vẫn có thể chồng lên lượng đã dành cho hồ sơ cũ. Phải đối chiếu dòng, phần lượng, bản hiệu lực và tác động đã thực hiện thay vì coi mã tin hoặc mã hồ sơ mới là bằng chứng có quyền mới.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng chỉ rõ đơn vị bán, đơn vị tính giá và đơn vị quản lý tồn; phép quy đổi có căn cứ.
- [ ] Bộ lượng được phép chọn nêu tối thiểu, tối đa và bước; không chấp nhận số lẻ cho đơn vị nguyên khi chưa có chính sách.
- [ ] Tách lượng mục tiêu, khoảng gồm/không gồm cận, lượng giữ, lượng đo hiệu lực và lượng có bằng chứng giao/nhận.
- [ ] Độ chính xác cân và quy tắc xử lý bì được xác định; không làm tròn số đo để che kết quả ngoài khoảng.
- [ ] Chính sách giữ bảo vệ đúng tài nguyên hữu hạn; hai khách tranh phần cuối không cùng được giữ vượt khả dụng.
- [ ] Bản tiền dùng đúng lượng hiệu lực, phạm vi ưu đãi, phí và quy tắc làm tròn; tổng phần phân bổ khớp tổng giao dịch.
- [ ] Kiểm tra độc lập khoảng lượng và trần tiền trước khi chốt thu/giao; có nhánh xác nhận lại hoặc không đáp ứng khi vi phạm.
- [ ] Phân biệt hạn mức giữ, số đã thu, phần không thu được giải phóng, nghĩa vụ hoàn và số đã hoàn thành.
- [ ] Cân thay thế, yêu cầu đặt và thông báo lặp không nhân lượng giao, nhả tồn, khoản thu hoặc khoản hoàn.
- [ ] Yêu cầu hậu mãi truy về lượng thực, quy cách và ưu đãi đã chốt; tính cả phần đang dành cho hồ sơ xử lý khi xét yêu cầu mới.
- [ ] Hàng được chấp nhận trả không tự tăng khả dụng; còn tách điều kiện kiểm nhận và khả năng bán lại khỏi việc hoàn tiền.

## 8. Ghi nhớ khi bàn giao yêu cầu

Một dòng hàng có lượng thay đổi cần trả lời được bốn điều: khách chấp nhận khoảng nào; cửa hàng dành nguồn theo lượng nào; kết quả đo nào đang có hiệu lực; tiền và quyền hậu mãi được tính từ bản nào. Các con số không phải giống nhau, nhưng phải nối được và giải thích được chênh lệch.

Đừng sửa lượng đặt ban đầu để che một lần giao thiếu, dùng một nhãn “đã cân” thay bằng chứng nhận hàng hoặc coi phần hạn mức chưa thu là tiền đã hoàn. Thiết kế đúng phải bảo vệ cùng lúc phần tồn cuối, mức tiền khách đã chấp nhận và phần lượng còn có thể xét hậu mãi, kể cả khi yêu cầu hoặc sự kiện bị gửi lại.

## Tài liệu tham khảo

1. [Square Developer — Create Orders](https://developer.squareup.com/docs/orders-api/create-orders). Tra cứu các mục về lượng phân số và đơn vị đo ở dòng đơn, cách biểu diễn độ chính xác cùng quan hệ lượng–giá. Đây là ví dụ nền tảng để đối chiếu dữ liệu, không thay thế chính sách bước chọn, khoảng cân và giữ hàng của cửa hàng mẫu.
2. [Shopify Help Center — Displaying unit prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/unit-pricing). Tra cứu đơn giá theo đơn vị, lượng toàn gói và đơn vị cơ sở để phân biệt giá so sánh với số lượng bán. Việc hiển thị giá/kg không tự chứng minh sản phẩm được cân lại và tính tiền theo lượng giao thực tế.
3. [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method). Tra cứu tách giữ hạn mức và thu tiền, thu thấp hơn số được giữ cùng giới hạn hỗ trợ của từng phương thức. Dùng để rà soát giả định thanh toán của ví dụ; không coi cơ chế này có ở mọi phương thức hoặc coi giải phóng tiền chưa thu là hoàn tiền đã thu.
