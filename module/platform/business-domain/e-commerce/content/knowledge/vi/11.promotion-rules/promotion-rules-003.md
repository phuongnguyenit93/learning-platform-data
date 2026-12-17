# Xác định ưu đãi trên dòng hàng, nhóm hàng và toàn giỏ

> **Trọng tâm:** Đặc tả ưu đãi cấp dòng, nhóm và toàn giỏ bằng tập góp điều kiện, tập nhận lợi ích và khoản phân bổ của từng phần mua. **Nguyên tắc cốt lõi:** Phạm vi quyền lợi không được suy từ vị trí giao diện; tổng đúng chỉ có ý nghĩa khi từng dòng, lượng và khoản hoàn lịch sử đều đúng.

## Mục tiêu học tập

- Phân biệt phạm vi kích hoạt, tập góp ngưỡng, tập hưởng và tập phân bổ của một chương trình.
- Thiết kế khóa nhóm, đơn vị cấp quyền và giới hạn để tách dòng, gộp dòng hoặc chia kiện không nhân ưu đãi.
- Tính ba lớp giảm theo thứ tự đã chọn và phân bổ phần dư xuống đúng dòng, phần lượng.
- Kiểm chứng thay đổi trước nhận đơn, tranh tồn hoặc lượt giảm cuối và yêu cầu gửi lại mà không tạo tác động trùng.
- Xác định quyền hoàn một phần từ giao dịch đã nhận, tách nghĩa vụ hoàn khỏi kết quả tiền thực tế.

Một giỏ có hai áo, một túi và một bình nước có thể đồng thời được giảm riêng cho áo, giảm cho nhóm thời trang và giảm thêm theo tổng đơn. Nếu đặc tả chỉ nói “áp ba ưu đãi”, đội phát triển vẫn chưa biết dòng nào góp vào ngưỡng, dòng nào nhận giảm, mức trần được dùng một lần hay nhiều lần, và khách được hoàn bao nhiêu khi chỉ trả một chiếc áo. Cùng một tổng thanh toán có thể che giấu những phân bổ sai ở bên dưới.

Bài học tập trung vào ba phạm vi tác động của ưu đãi: **dòng hàng**, **nhóm hàng** và **toàn giỏ**. Đầu ra cần có là một hợp đồng tính và phân bổ giải thích được đến từng phần số lượng, không chỉ một nhãn chương trình hay một ô tổng giảm. Các chính sách, mức tiền và thời hạn trong ví dụ đều là giả định phục vụ phân tích, không phải mặc định của một nền tảng hoặc quy định đang áp dụng.

## 1. Phạm vi ưu đãi trả lời câu hỏi nào?

Phạm vi cho biết một lần áp dụng ưu đãi đang xét những đối tượng nào và tạo quyền lợi cho phần nào của giao dịch. Nó không nhất thiết trùng với nơi nhập mã, nơi hiển thị thông báo hoặc nơi lưu số tiền giảm.

| Phạm vi | Đơn vị áp dụng thường gặp | Ví dụ | Điều cần phân xử |
|---|---|---|---|
| Dòng hàng | Một lựa chọn bán và phần lượng đủ điều kiện trong dòng | Giảm 10% cho áo A | Giảm mọi chiếc hay tối đa một chiếc? Hai dòng cùng SKU có được hưởng hai lần? |
| Nhóm hàng | Một tập dòng/lượng được xác định bằng quy tắc | Giảm 50.000đ cho hàng thời trang của S1 từ 900.000đ | Nhóm nào, cơ sở ngưỡng nào, một lần cho nhóm hay mỗi nhà bán? |
| Toàn giỏ | Một giỏ mua được xác định theo ngữ cảnh và phiên bản | Giảm 100.000đ khi tiền hàng đủ điều kiện từ 1.000.000đ | Một lần cho cả giỏ, nhưng khoản giảm được chia vào những dòng nào? |

Một ô nhập mã ở trang thanh toán có thể kích hoạt ưu đãi chỉ dành cho một dòng. Ngược lại, một nhãn “đang được giảm” trên thẻ áo có thể đang diễn giải phần được phân bổ từ ưu đãi cả giỏ. Vì vậy, **vị trí trên giao diện không xác định phạm vi nghiệp vụ**.

Cần tách thêm ba cách hiểu khác nhau:

- **Phạm vi chương trình:** nơi chương trình được công bố, chẳng hạn trên ứng dụng, tại một thị trường hoặc cho khách thành viên.
- **Phạm vi xét và cấp quyền lợi:** tập người, dòng, lượng, nhóm, đơn hay kiện được dùng trong lần đánh giá cụ thể.
- **Phạm vi phân bổ tiền:** nơi khoản giảm cuối cùng được ghi nhận để tính thành phần tiền, đối soát và hoàn từng phần.

Một ưu đãi toàn giỏ thường vẫn cần được phân bổ xuống dòng. Điều đó không biến nó thành nhiều ưu đãi dòng độc lập. Tổng của những phần được phân bổ phải bằng **một** khoản quyền lợi đã được xác định cho giỏ đó.

## 2. Chọn đúng đơn vị dòng và phần số lượng

Dòng mua không chỉ là mã sản phẩm cha. Ít nhất phải xác định được biến thể, chào bán hoặc nhà bán, đơn vị bán, lượng và điều kiện làm các phần mua có quyền lợi khác nhau.

Hai áo cùng mẫu nhưng khác màu có thể thuộc hai phạm vi khuyến mãi khác nhau. Cùng một biến thể do hai nhà bán cung cấp có thể chỉ một bên tài trợ giảm giá. Một SKU được bán theo chiếc và theo lốc không được cộng lượng trực tiếp khi xét “mua từ ba”.

| Thuộc tính của dòng | Vì sao ảnh hưởng tới ưu đãi |
|---|---|
| Mã sản phẩm và biến thể | Chương trình có thể áp cho mẫu nhưng loại một màu hoặc cấu hình |
| Mã chào bán, nhà bán | Ngưỡng và nguồn tài trợ có thể tách theo bên bán |
| Đơn vị bán và lượng chuẩn hóa | Ba lốc không đồng nghĩa ba chiếc; quy đổi phải có căn cứ |
| Đơn giá áp dụng và phiên bản giá | Phần trăm hoặc giá trị ngưỡng phải dùng đúng tầng tiền |
| Nguồn hình thành dòng | Quà, hàng tặng theo lượng hoặc hàng trả phí có thể có quy tắc khác |
| Lượng đã thuộc một quyền lợi | Một chiếc không được vừa làm hàng mua vừa làm hàng tặng nếu chính sách loại trừ |
| Ngữ cảnh mua | Kênh, thị trường, tài khoản, địa chỉ hoặc phương thức trả có thể đổi quyền |

### 2.1. Tách dòng trên màn hình không được nhân quyền lợi

Giả sử chương trình giảm 20.000đ cho mỗi khách khi mua SKU A, tối đa một lần trong một đơn. Khách mua hai A rồi tách thành hai dòng số lượng một không được nhận 40.000đ chỉ vì hệ thống lặp qua hai bản ghi. Đơn vị cấp quyền là **khách trong đơn**, còn hai dòng chỉ là cách biểu diễn.

Ngược lại, nếu chính sách là giảm 20.000đ cho từng chiếc đủ điều kiện, mua hai chiếc có quyền giảm 40.000đ kể cả giao diện gộp chúng vào một dòng. Cần viết rõ “mỗi chiếc”, “mỗi dòng chuẩn hóa”, “mỗi nhóm” hay “mỗi giỏ”, không dùng chung chữ “mỗi sản phẩm”.

### 2.2. Một dòng có thể chứa nhiều phần quyền lợi

Dòng A có lượng ba, chương trình chỉ giảm 10% cho tối đa hai chiếc. Khi đó cần phân biệt hai chiếc được hưởng và một chiếc không hưởng. Có thể trình bày dưới một dòng tổng hợp, nhưng dữ liệu tính tiền phải bảo toàn được lượng được giảm và cơ sở tiền tương ứng.

Nếu ba chiếc có thực trả khác nhau do giới hạn hoặc phần dư làm tròn, việc trả một chiếc sau mua phải xác định đúng phần lượng hoặc dùng một phương pháp phân bổ nhất quán đã chốt. Không được tùy chọn chiếc có số hoàn thấp nhất khi khách trả hàng, cũng không áp lại một phép chia mới mỗi lần trả.

### 2.3. Hàng không được mua không chỉ là hàng không được giảm

Dòng không đủ quyền mua do ngừng bán, không có phương án giao hoặc không giữ được tồn không được âm thầm giữ lại để giúp các dòng khác đạt ngưỡng. Trước điểm cam kết, nếu khách chọn chỉ mua phần còn lại, đó là một phiên bản giỏ cần được tính lại và xác nhận lại.

Cần phân biệt với hàng **được mua nhưng bị loại khỏi khuyến mãi**, chẳng hạn thẻ quà tặng trong một chương trình giả định. Dòng đó vẫn có thể có tiền phải trả, nhưng không góp ngưỡng hoặc không nhận giảm theo chính sách cụ thể.

## 3. Tách tập góp ngưỡng, tập nhận lợi ích và tập phân bổ

Đây là bước quan trọng nhất khi mô tả một ưu đãi. Một chữ “hợp lệ” thường đang che giấu ba tập khác nhau.

1. **Tập góp điều kiện:** những dòng/lượng được tính vào ngưỡng tiền, số lượng hoặc tổ hợp mua.
2. **Tập được hưởng:** những dòng/lượng hoặc thành phần được nhận quyền lợi nếu điều kiện đạt.
3. **Tập phân bổ tiền:** những đối tượng được chia khoản giảm đã xác định, cùng cơ sở chia và giới hạn nhận.

| Chính sách giả định | Tập góp điều kiện | Tập hưởng | Tập phân bổ |
|---|---|---|---|
| Mua hai áo, giảm 30.000đ cho túi | Hai áo đủ điều kiện | Túi được chọn | Dòng/lượng túi, không chia cho áo |
| Hàng của S1 từ 900.000đ được giảm 50.000đ | Hàng đủ điều kiện của S1 | Hàng đủ điều kiện của S1 | Các dòng đó theo tiền sau giảm dòng |
| Toàn đơn từ 1.000.000đ, giảm 100.000đ, loại thẻ quà tặng | Tập theo định nghĩa chương trình | Các dòng được hưởng, không có thẻ quà tặng | Đúng tập hưởng có cơ sở tiền dương |
| Mua hàng từ 500.000đ được miễn phí giao chuẩn | Hàng thuộc phạm vi xét ngưỡng | Thành phần phí giao chuẩn | Khoản phí/nhóm giao, không giả làm giảm tiền hàng |

Ba tập có thể trùng nhau, nhưng chỉ nên coi là trùng khi chính sách đã nói rõ. Đặc tả “đơn đạt ngưỡng thì giảm vào mọi dòng” là sai nếu chương trình có các dòng không được hưởng.

### 3.1. Định nghĩa cơ sở ngưỡng bằng tầng tiền

Không chỉ ghi “tổng hàng”. Cần chọn rõ:

- Giá niêm yết hay giá bán đã được chọn cho đúng người và chào bán?
- Trước hay sau giảm trực tiếp từng dòng?
- Trước hay sau ưu đãi nhóm được áp trước?
- Có bao gồm thuế trong con số đang xét không?
- Có bao gồm phí giao, quà tặng hoặc nguồn thanh toán không?
- So sánh số chính xác hay số tiền giao dịch đã làm tròn?

Ví dụ “ngưỡng 900.000đ tính trên tiền hàng đủ điều kiện sau giảm dòng, trước giảm nhóm này, đã gồm phần thuế nằm trong giá, không gồm phí giao” là một hợp đồng có thể kiểm thử. “Tổng thanh toán từ 900.000đ” không thay thế được câu đó.

### 3.2. Quyền lợi không phải nguồn thanh toán

Số dư, thẻ quà tặng hoặc một khoản trả trước dùng để thanh toán không tự làm giảm tiền hàng, cũng không tự làm giỏ mất ngưỡng. Nếu ưu đãi yêu cầu một phương thức trả cụ thể, quyền đó phải được đánh giá bằng quy tắc riêng. Không lấy “số còn phải trả bằng thẻ” làm cơ sở ngưỡng của một chương trình đã định nghĩa bằng tiền hàng.

## 4. Đặc tả ưu đãi cấp dòng hàng

Ưu đãi dòng xác định quyền lợi trên một lựa chọn mua hoặc phần lượng cụ thể. Các dạng biểu thức trông giống nhau có thể cho kết quả khác hẳn.

| Dạng quyền lợi | Công thức khái quát | Thông tin phải bổ sung |
|---|---|---|
| Giảm phần trăm | Tỷ lệ × cơ sở của lượng được hưởng | Cơ sở giá, lượng tối đa, mức trần, cấp làm tròn |
| Giảm cố định mỗi đơn vị | Mức giảm × lượng được hưởng | Đơn vị bán và trần không vượt tiền hợp lệ |
| Giảm cố định cho dòng | Một mức giảm trong phạm vi được định nghĩa | Chống tách dòng để nhận lặp |
| Giá ưu đãi cho lượng | Giá được xác định cho lượng đủ quyền | Thay giá nền hay giảm sau giá; không áp cả hai lần |
| Mua X nhận Y | Quyền nhận lượng Y từ lượng X hợp lệ | Cách chọn X/Y, dùng lại lượng, giới hạn, tồn và trả hàng |

### 4.1. Trần tiền và trần lượng là hai ràng buộc khác nhau

A có giá 300.000đ, mua ba chiếc. Giảm 10%, tối đa hai chiếc, trần tiền giảm 50.000đ cho phạm vi đã chọn:

- Cơ sở của hai chiếc là 600.000đ.
- Giảm danh nghĩa là 60.000đ.
- Quyền lợi sau trần là 50.000đ.
- Chiếc thứ ba không trở thành chiếc được giảm chỉ vì đã chạm trần.

Đây không phải “giảm 50.000đ mỗi chiếc”. Nếu trần áp một lần cho đơn, tách dòng hoặc tăng lượng vẫn không làm trần tăng. Nếu trần áp mỗi lượt nhóm đủ điều kiện, phải định nghĩa thế nào là một lượt và lượng nào đã được dùng.

### 4.2. Cùng SKU nhưng khác quyền không được gộp tùy tiện

Một A được mua từ S1, một A từ S2. Chương trình chỉ do S1 tài trợ. Tổng lượng hai A không làm cả hai cùng được giảm nếu chính sách không cho cộng xuyên nhà bán. Phản hồi phải chỉ rõ phần được hưởng và lý do phần còn lại không được hưởng.

### 4.3. Giá bằng không cần một căn cứ tích cực

Nếu ưu đãi làm thực trả của một chiếc bằng không, lưu rõ đó là kết quả hợp lệ của quy tắc nào và lượng nào. Không xử lý “không tìm thấy giá” bằng cách cho bằng không. Khoản giảm tiền hàng không vượt phần tiền được phép nhận; phần dư của mã không mặc nhiên là tiền được hoàn hoặc số dư mới cho khách.

Dòng miễn phí vẫn có thể cần giữ tồn, kiểm tra điều kiện giao và ghi nhận lượng. Không thu tiền cho dòng không đồng nghĩa không cần bảo vệ quyền lấy chiếc cuối.

## 5. Đặc tả ưu đãi trên nhóm hàng

Nhóm khuyến mãi là một tập được hình thành bằng quy tắc. Nó có thể là danh mục, thương hiệu, nhà bán, bộ sưu tập, một bộ sản phẩm hoặc những dòng đáp ứng cùng điều kiện. Nhóm này không tự trùng với nhóm giao, nhóm thuế hoặc nhóm thanh toán.

Một giỏ có thể có hai nhóm của hai nhà bán và trong mỗi nhóm lại có nhiều mức thuế. Ưu đãi theo nhà bán không cho phép tính thuế bằng một tỷ lệ chung. Việc chia kiện cũng không được tự nhân số lần nhận một ưu đãi vốn áp cho nhóm hàng của nhà bán trong giỏ.

### 5.1. Xác định khóa nhóm và số lần áp dụng

So sánh hai chính sách:

- **Chính sách A:** Hàng của mỗi nhà bán từ 900.000đ được giảm 50.000đ một lần cho nhà bán đó.
- **Chính sách B:** Tổng hàng thời trang của các nhà bán tham gia từ 900.000đ được giảm 50.000đ một lần cho cả giỏ.

Giỏ có S1 là 1.000.000đ và S2 là 1.000.000đ. A có thể tạo hai quyền lợi tổng 100.000đ nếu cả hai bên tham gia. B tạo một quyền lợi 50.000đ. Không thể suy ra kết quả từ chữ “giảm theo nhóm” nếu chưa có khóa nhóm và phạm vi đếm lần.

Cần ghi riêng các mức trần: mỗi nhóm, mỗi giỏ, mỗi khách và toàn chiến dịch. Trần chiến dịch không thay thế trần nhóm; nó chỉ có thể hạn chế thêm lượng quyền lợi được chấp nhận.

### 5.2. Một dòng thuộc nhiều nhóm không được tự cộng hai lần

Áo A vừa thuộc “thời trang” vừa thuộc “thương hiệu M”. Nếu ưu đãi xét hợp của hai nhóm, A chỉ góp một lần trong hợp. Không cộng tổng của hai danh mục rồi làm A xuất hiện hai lần.

Nếu hai chương trình độc lập, A có thể là ứng viên cho cả hai, nhưng quyền kết hợp phải được xét riêng. “Thuộc cả hai tập” không đồng nghĩa “được giảm cả hai”. Nếu một chương trình yêu cầu các lượng không chồng nhau, cần ghi rõ lượng đã được phân cho quyền lợi thứ nhất không còn được dùng lại ở quyền lợi thứ hai.

### 5.3. Chốt nhóm khi nào?

Trước nhận đơn, nhóm có thể thay đổi khi khách đổi biến thể, nhà bán, số lượng hoặc bỏ hàng. Danh mục hay quyền chương trình cũng có thể được cập nhật. Phải dùng dữ liệu cùng ngữ cảnh và phiên bản đánh giá, không lấy thành viên nhóm từ phản hồi cũ và giá từ phản hồi mới.

Sau nhận đơn, cần lưu bằng chứng tập góp ngưỡng, tập hưởng và khoản phân bổ đã được chấp nhận. Nếu danh mục hôm nay loại A khỏi nhóm, điều đó không tự làm mất phần giảm của đơn hôm qua hoặc thay căn cứ hoàn tiền. Việc điều chỉnh đơn đã nhận là một quyết định sau mua riêng, theo chính sách đã cam kết.

## 6. Đặc tả ưu đãi toàn giỏ mà không làm mờ tiền dòng

Ưu đãi toàn giỏ xác định một quyền lợi trên giỏ theo định nghĩa đã chọn. Tuy vậy, giỏ không phải lúc nào cũng là toàn bộ những gì đang được lưu trong tài khoản khách.

Cần chốt những dòng nào đang được chọn để mua, loại tiền, người mua, thị trường, kênh, tập nhà bán và phiên bản giỏ. Các món “để mua sau”, sản phẩm không đủ quyền mua hoặc dòng chưa được xác định giá không được âm thầm góp vào một tổng có nhãn chắc chắn.

### 6.1. “Toàn giỏ” không có nghĩa mọi thành phần đều được giảm

Chương trình giảm 100.000đ tiền hàng có thể không áp cho phí giao hoặc thuế tính ngoài giá. Chương trình miễn phí giao có thể chỉ áp cho giao chuẩn và có trần, không bao gồm phụ phí đặc biệt. Phải lưu rõ thành phần được hưởng thay vì đặt một tổng âm không có loại tiền thành phần.

Nếu giỏ có nhiều nhà bán, cần biết chương trình có áp xuyên nhà bán không. Nếu chỉ một bên tài trợ, phần giảm không được dồn sang hàng của bên khác chỉ để tổng khớp.

### 6.2. Bắt buộc có quy tắc phân bổ

Một quyền lợi toàn giỏ 100.000đ phải có cách đi xuống các dòng đủ điều kiện. Ví dụ phân bổ theo tiền hàng sau các giảm đã áp trước, giới hạn mỗi dòng không vượt cơ sở của dòng. Cần xác định:

- Tập nhận và cơ sở trọng số.
- Khoản tiền được phân bổ là tổng quyền lợi nào.
- Đơn vị tiền nhỏ nhất và cách xử lý phần dư.
- Khóa đồng hạng ổn định, không phụ thuộc thứ tự hiển thị.
- Cách chia tiếp vào phần lượng trong dòng.
- Trường hợp mọi trọng số bằng không hoặc không còn dòng nhận hợp lệ.

Nếu không có tập nhận hợp lệ, không tự gán khoản giảm vào dòng bất kỳ hay phí giao. Kết quả phải thể hiện ưu đãi không áp dụng được hoặc cần xử lý theo quy tắc rõ ràng, không tạo tiền âm.

### 6.3. Không diễn giải quyền lợi lớn hơn thực tế

Mã có giá trị danh nghĩa 100.000đ nhưng phần được hưởng chỉ còn 60.000đ không có nghĩa khách tiết kiệm 100.000đ. Giao diện, dòng đơn và đối soát phải phân biệt mức danh nghĩa, mức áp dụng thực tế và phần chưa dùng. Phần chưa dùng chỉ có giá trị tiếp nếu điều khoản cụ thể cho phép; không tự biến thành quyền tiền mới.

## 7. Kết hợp ba phạm vi: chọn thứ tự và quyền chồng ưu đãi

Ba phạm vi không tự xác định thứ tự áp dụng. Một mô hình có thể chọn giảm dòng trước, giảm nhóm sau rồi giảm giỏ; mô hình khác có thể đặt các chương trình loại trừ và chỉ chọn một phương án. Cần ghi đó là **chính sách đã chọn**, không mô tả như quy luật mặc định.

### 7.1. Lập đường phụ thuộc trước công thức

Một kế hoạch tính mẫu có thể là:

1. Xác định đúng dòng/lượng, quyền mua và giá bán nền.
2. Chọn các ưu đãi dòng được phép cùng tồn tại.
3. Tính tiền sau giảm dòng và dùng làm cơ sở xét nhóm.
4. Xác định quyền lợi nhóm, phân bổ xuống tập hưởng.
5. Dùng tầng tiền sau nhóm để xét ưu đãi giỏ.
6. Phân bổ ưu đãi giỏ xuống dòng/lượng.
7. Tính các thành phần thuế/phí theo hợp đồng riêng, rồi đối chiếu nghĩa vụ phải trả.

Nếu miễn phí giao có ngưỡng, phải nói ngưỡng đó dùng tầng tiền nào. Không thể vừa dùng phí sau giảm để xét chính ưu đãi làm giảm phí vừa không có quy tắc giải vòng phụ thuộc.

### 7.2. Quyền kết hợp cần chỉ rõ ở đúng mức

| Quan hệ cần chốt | Câu hỏi cụ thể |
|---|---|
| Dòng với dòng | Hai mức giảm trên cùng A cộng nối tiếp, cộng tỷ lệ hay loại trừ? |
| Dòng với nhóm | Nhóm được xét trên tiền trước hay sau giảm dòng? A đã giảm có còn góp ngưỡng? |
| Nhóm với nhóm | Cùng phần lượng có thể được dùng hai lần không? Hai nhóm chồng nhau xử lý thế nào? |
| Nhóm với giỏ | Chỉ kết hợp với một số chương trình hay mọi chương trình? |
| Tiền hàng với phí | Hai loại lợi ích có thể cùng tồn tại nhưng có cơ sở riêng không? |
| Chương trình với giá đặc biệt | Giá thành viên/giá hợp đồng có bị loại khỏi tập hưởng không? |

“Chọn có lợi nhất” cũng chưa đủ. Cần định nghĩa phương án so sánh, phạm vi tối ưu, các ràng buộc phải giữ và cách xử lý đồng hạng. Một phương án giảm nhiều tiền hàng hơn nhưng làm mất miễn phí giao có thể không cho tổng phải trả thấp nhất. Nếu chính sách không tối ưu tự động, không tự thay mã khách đã chọn bằng một phương án khác chỉ vì một thành phần có số giảm lớn hơn.

### 7.3. Quyền được báo giá và quyền được nhận không giống nhau

Một giỏ xem trước đủ điều kiện không đồng nghĩa đã chiếm được lượt dùng mã, ngân sách hoặc quà cuối. Điểm chấp nhận giao dịch phải bảo vệ các ràng buộc đang có hiệu lực. Nếu quyền lợi thay đổi trước cam kết, hiển thị tổng và quyền mới cho khách lựa chọn; không âm thầm tăng tiền hoặc thay quà.

## 8. Sản phẩm mẫu: giảm dòng, giảm nhóm và giảm giỏ

### 8.1. Bộ dữ kiện độc lập

Giỏ G1 có ba dòng, các giá dưới đây đã bao gồm mọi phần thuế nằm trong giá theo giả định; không tính thuế tách riêng. Phí giao cố định 20.000đ, không được giảm và không được hoàn trong ca trả hàng này. Khách đủ quyền dùng cả ba chương trình, lượng/tồn và ngân sách đều đủ tại điểm chấp nhận. Đơn thanh toán trước bằng một nguồn tiền, đã thu thành công và giao đủ trước nhánh trả hàng.

| Dòng | Chào bán | Nhà bán | Nhóm | Lượng | Giá/chiếc | Tiền nền |
|---|---|---|---|---:|---:|---:|
| A | A-ĐEN-M-S1 | S1 | Thời trang | 2 | 300.000đ | 600.000đ |
| B | B-NÂU-S1 | S1 | Thời trang | 1 | 400.000đ | 400.000đ |
| C | C-500-S2 | S2 | Gia dụng | 1 | 200.000đ | 200.000đ |
| Tổng | | | | | | 1.200.000đ |

Ba quy tắc mẫu:

- **L10:** giảm 10% cho toàn bộ lượng A, tính trên giá bán nền; không có trần tiền ngoài giới hạn không vượt giá trị lượng được hưởng.
- **G50:** hàng thời trang của **S1**, tiền sau giảm dòng từ 900.000đ, được giảm 50.000đ một lần cho nhóm đó. Phân bổ vào A và B theo tiền sau giảm dòng.
- **O100:** tiền hàng của mọi dòng A/B/C sau các giảm trước từ 1.000.000đ, được giảm 100.000đ một lần cho G1. Phân bổ theo tiền sau giảm nhóm. Không gồm phí giao.

Chính sách cho phép ba chương trình kết hợp theo thứ tự L10 → G50 → O100. Các ngưỡng đều bao gồm dấu bằng. Phân bổ dùng phần nguyên rồi cấp đơn vị tiền còn dư theo phần lẻ lớn nhất; đồng hạng dùng mã dòng ổn định. Sau nhận đơn, bảo lưu phân bổ và ưu đãi của phần giữ lại nếu trả một phần theo điều kiện mẫu; không xét lại ngưỡng như giỏ mới.

### 8.2. Tính từng lớp trước khi cộng tổng

Sau L10, A giảm 60.000đ còn 540.000đ. B vẫn 400.000đ và C vẫn 200.000đ. Tổng tiền hàng sau giảm dòng là 1.140.000đ.

Nhóm S1 góp 540.000 + 400.000 = 940.000đ, đạt ngưỡng G50. C không góp ngưỡng này và không nhận bất kỳ phần nào của G50.

Phần giảm lý thuyết của G50:

- A: 50.000 × 540.000 / 940.000 ≈ 28.723,404đ.
- B: 50.000 × 400.000 / 940.000 ≈ 21.276,596đ.

Lấy phần nguyên cho tổng 49.999đ; đồng còn lại thuộc B vì có phần lẻ lớn hơn. A nhận 28.723đ, B nhận 21.277đ. Tiền sau nhóm của A là 511.277đ, B là 378.723đ, C là 200.000đ; tổng 1.090.000đ.

O100 được xét trên **1.090.000đ**, không phải 1.200.000đ hay tổng có phí giao. Giỏ đạt ngưỡng. Phân bổ 100.000đ:

| Dòng | Cơ sở O100 | Giảm lý thuyết xấp xỉ | Giảm nguyên sau chia dư | Tiền hàng cuối |
|---|---:|---:|---:|---:|
| A | 511.277đ | 46.906,147đ | 46.906đ | 464.371đ |
| B | 378.723đ | 34.745,229đ | 34.745đ | 343.978đ |
| C | 200.000đ | 18.348,624đ | 18.349đ | 181.651đ |
| Tổng | 1.090.000đ | 100.000đ | 100.000đ | 990.000đ |

Phần nguyên của O100 cộng thành 99.999đ; C nhận đồng còn lại. Không đổi bên nhận dư chỉ vì khách sắp xếp A xuống cuối màn hình.

### 8.3. Bảng đối chiếu đầy đủ

| Thành phần | A | B | C | Tổng |
|---|---:|---:|---:|---:|
| Tiền hàng nền | 600.000đ | 400.000đ | 200.000đ | 1.200.000đ |
| Giảm L10 | 60.000đ | 0đ | 0đ | 60.000đ |
| Giảm G50 | 28.723đ | 21.277đ | 0đ | 50.000đ |
| Giảm O100 | 46.906đ | 34.745đ | 18.349đ | 100.000đ |
| Tiền hàng sau giảm | 464.371đ | 343.978đ | 181.651đ | 990.000đ |

Tổng giảm tiền hàng thực tế là 210.000đ. Nghĩa vụ của đơn D1 là 990.000 + 20.000 phí giao = **1.010.000đ**. Không gọi phí giao 20.000đ là một phần của tiền hàng được giảm.

Bằng chứng cần lưu không chỉ là “D1 giảm 210.000đ”, mà gồm ba quyền lợi, cơ sở ngưỡng của G50/O100 và phần giảm của từng dòng. Nếu chỉ lưu một tổng, không thể tái hiện việc C không được hưởng G50.

### 8.4. Chia A xuống từng chiếc và hoàn lịch sử

Chọn hai phần lượng ổn định A-1 và A-2. L10 chia 30.000đ mỗi chiếc. G50 của A là 28.723đ; theo khóa đồng hạng đã chọn, A-1 nhận 14.362đ và A-2 nhận 14.361đ. O100 của A chia 23.453đ mỗi chiếc, phù hợp với phân bổ xuống phần lượng theo cơ sở còn lại.

| Phần lượng | Nền | L10 | G50 | O100 | Thực trả tiền hàng |
|---|---:|---:|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 14.362đ | 23.453đ | 232.185đ |
| A-2 | 300.000đ | 30.000đ | 14.361đ | 23.453đ | 232.186đ |
| Tổng A | 600.000đ | 60.000đ | 28.723đ | 46.906đ | 464.371đ |

Sau giao, khách trả A-1 và việc trả được chấp thuận. Theo chính sách mẫu, nghĩa vụ hoàn tiền hàng là **232.185đ**, không phải 300.000đ, 270.000đ hoặc một nửa số đã làm tròn lại theo cách khác. Phí giao không hoàn trong nhánh này. Sau khi bên thanh toán xác nhận hoàn thành công, tiền thu ròng còn 777.815đ:

232.186đ của A-2 + 343.978đ của B + 181.651đ của C + 20.000đ phí giao = 777.815đ.

Một thông báo hoàn thành công bị gửi lại không tạo khoản hoàn thứ hai. Nếu RF1 đang chờ hoặc chưa rõ kết quả, theo dõi nghĩa vụ và tham chiếu đó; không tự coi là thất bại để phát lệnh độc lập lần nữa. Nếu sau này A-2 được chấp thuận trả, phần quyền còn lại của A phải bám 232.186đ và lịch sử trước đó.

### 8.5. Bỏ hàng trước nhận đơn là nhánh khác

Hai nhánh sau **độc lập** với D1 đã mua, không cộng tiếp vào lịch sử hoàn ở trên:

- **G2 bỏ B trước nhận:** A sau L10 là 540.000đ, C là 200.000đ. Nhóm S1 chỉ có 540.000đ nên không có G50; tổng 740.000đ chưa đạt O100. Tiền mới gồm phí là **760.000đ**, cần khách xác nhận cho phiên bản G2.
- **G3 bỏ C trước nhận:** A/B sau L10 có 940.000đ, đạt G50 còn 890.000đ. Không đạt O100; cộng phí thành **910.000đ**. Không giữ O100 chỉ vì phiên bản G1 từng đạt.

Sự khác nhau không phải phép tính thất thường. Trước nhận, khách đang chọn một giỏ mới; sau nhận, cửa hàng đang giải quyết quyền lịch sử của phần giao dịch đã có. Chính sách sau mua khác có thể yêu cầu đánh giá lại một số quyền lợi, nhưng phải được chốt rõ, không tự suy từ thuật toán tính giỏ.

### 8.6. Sản phẩm bàn giao: quyết định từ giỏ tới kết quả hoàn

Bộ bàn giao cho tình huống G1 gồm quy tắc L10/G50/O100 và thứ tự ở mục 8.1, các bảng tính mục 8.2–8.4, hai nhánh đổi giỏ độc lập ở mục 8.5 và hợp đồng chuyển trạng thái dưới đây. Mỗi hàng là một kiểm chứng Given–When–Then của **cùng một** dòng đời D1, trừ nơi ghi rõ nhánh độc lập; không cộng các nhánh G2/G3 vào tiền của D1.

| Mã | Cho trước | Khi | Kết quả và bằng chứng cần bàn giao |
|---|---|---|---|
| PV-01 — Xem trước | G1 đúng ba lựa chọn bán và đủ dữ kiện của mục 8.1 | Đánh giá ba ưu đãi | L10 60.000đ; G50 50.000đ chỉ vào A/B; O100 100.000đ vào A/B/C; tiền hàng 990.000đ và tổng 1.010.000đ. Lưu căn cứ từng tập, chưa tuyên bố giữ tồn/lượt chỉ vì đã tính được tiền |
| PV-02 — Nhận đơn | Khách xác nhận đúng phiên bản G1 và tổng 1.010.000đ; kiểm tra cuối còn đủ quyền | Chấp nhận ý định R1 thành D1 | Ghi đúng một đơn với A×2/B×1/C×1; bảo vệ lượng, lượt/ngân sách và lưu phân bổ lịch sử ở mục 8.3–8.4. Khi thu được xác nhận thành công, ghi một khoản thu 1.010.000đ; gửi yêu cầu thu chưa phải đã thu |
| PV-03 — Gửi lại | R1 đã được nhận; danh mục hoặc chương trình hiện tại sau đó đổi | Nhận lại R1 cùng nội dung | Trả về cùng D1 và trạng thái hiện tại, không giữ thêm, dùng thêm lượt hoặc thu lại. Cùng R1 nhưng đổi lượng/chào bán được trả xung đột nội dung, không tự sửa D1 |
| PV-04 — Trả đúng phần | D1 đã thu đủ, giao đủ; A-1 được chấp thuận trả và chưa có hoàn trước đó | Lập RF1 cho A-1 | Một nghĩa vụ tiền hàng 232.185đ gắn A-1 và căn cứ lịch sử; A-2/B/C tiếp tục giữ quyền đã nhận; phí 20.000đ không hoàn theo giả định. Chưa xác nhận tiền thì chỉ thể hiện phải hoàn/đang hoàn |
| PV-05 — Hoàn và nhận lặp | RF1 có cùng mã nghĩa vụ và tham chiếu xử lý | Nhận kết quả thành công, rồi nhận lại kết quả đó | Chỉ ghi đã hoàn 232.185đ một lần; thu ròng 777.815đ và quyền còn lại của A là 232.186đ. Kết quả chưa rõ phải được đối soát, không tạo khoản hoàn độc lập dùng lại cùng quyền |
| PV-06 — Phiên bản đổi | Nhánh độc lập G2 hoặc G3 thay dòng trước nhận, chưa là D1 | Tái tính và khách xem lại | G2 có tổng 760.000đ; G3 là 910.000đ. Gắn đúng phiên bản và giải thích quyền mất/giữ; phản hồi G1 đến muộn không ghi đè, chỉ nhận giao dịch sau xác nhận phù hợp |

**Vì sao chọn các điểm thiết kế này?**

1. **Lưu từng nguồn giảm thay vì một tổng:** 210.000đ không cho biết C bị loại khỏi G50. Liên kết chương trình → tập hưởng → phân bổ chứng minh đúng bên tài trợ và giúp kiểm được một lỗi chuyển giảm giữa các dòng dù tổng không đổi.
2. **Khóa nhóm và đơn vị lượng độc lập với giao diện:** nhóm thời trang S1 chỉ có một quyền G50; tách A thành hai dòng hoặc tách giao không cấp lại 50.000đ. Hai phần A-1/A-2 lưu tiền ổn định để giải quyết đồng dư khi trả từng chiếc.
3. **Tách tính xem trước khỏi nhận giao dịch:** một phép tính đúng không phân xử được chiếc hoặc lượt giảm cuối. Điểm nhận bảo vệ các giới hạn cùng bộ tiền khách xác nhận, còn phiên bản giỏ ngăn lấy tập hưởng cũ ghép giá mới.
4. **Giữ lịch sử và tách ba trạng thái tiền:** nghĩa vụ hoàn, yêu cầu hoàn và kết quả thành công không đồng nhất. Cách này bảo toàn ưu đãi phần giữ và ngăn timeout hoặc thông báo lặp làm hoàn hai lần cho A-1.

**Nhánh ngoại lệ độc lập — còn hàng nhưng hết lượt O100:** giả sử G1 còn đúng dữ kiện tiền, nhưng ở điểm nhận không lấy được lượt/ngân sách O100 cuối cùng. Không tạo D1 với tổng mới 1.110.000đ rồi tự thu, vì khách chỉ xác nhận 1.010.000đ. Theo phương án mẫu, lần nhận này không thành công và các giữ tạm của lần thử được kết thúc đúng một lần; trả bản tính mới không có O100, gồm tiền hàng 1.090.000đ và phí 20.000đ, để khách quyết định. Nếu chính sách cho bảo lưu một phần giữ thì phải có hạn và thông báo riêng, không mặc nhiên coi G1 đã mua. Một lần thử mới chỉ chấp nhận sau xác nhận bộ quyền và tổng mới; yêu cầu gửi lại lần thất bại không được tự trở thành đơn mới có tổng cao hơn.

## 9. Bảo vệ phạm vi ưu đãi trong vòng đời giao dịch

### 9.1. Đổi giỏ, đổi nhóm và dữ liệu đến muộn

Mỗi kết quả cần gắn phiên bản giỏ, tập lựa chọn bán và ngữ cảnh dùng khi tính. Khi khách đổi địa chỉ hoặc nhà bán, kết quả cũ không được ghi đè kết quả mới chỉ vì đến muộn hơn. Việc chỉ tổng tiền giống nhau không chứng minh hai kết quả tương đương: cùng tổng có thể khác quyền quà, phí, tập hưởng hoặc số hoàn theo dòng.

Nếu thay một dòng khiến nhóm mất ngưỡng, phải làm mới các ưu đãi phụ thuộc rồi giải thích khoản thay đổi. Không chỉ bỏ phần giảm của dòng vừa xóa trong khi giữ nguyên quyền lợi cả nhóm và toàn giỏ vốn đã mất điều kiện.

### 9.2. Hai khách tranh chiếc cuối hoặc lượt giảm cuối

Tồn hàng, ngân sách tiền giảm, lượt dùng theo khách và số lượng quà là các giới hạn khác nhau. Một giỏ có thể đủ tiền và đúng nhóm nhưng không chiếm được quyền lợi cuối cùng. Tại điểm chấp nhận cần bảo đảm tổng cam kết không vượt từng giới hạn.

Ví dụ chỉ còn một A. Hai khách đều nhìn thấy L10/G50/O100 trên bản xem trước. Chỉ một giao dịch được giữ A hợp lệ. Giao dịch không giữ được A không được tiếp tục thu theo giỏ cũ như thể quyền mua vẫn còn. Nếu khách chọn mua B/C, phải tính một phiên bản mới và xác nhận lại.

Nếu còn hàng nhưng hết ngân sách O100, không tự bỏ O100 rồi thu số tiền cao hơn. Có thể trả kết quả cần xác nhận lại giá/quyền mới hoặc từ chối theo chính sách; không tạo đơn có tiền vượt số khách đã chấp thuận. Các giữ tạm phải có cách kết thúc và không trừ ngân sách hai lần khi chuyển thành giao dịch được nhận.

### 9.3. Yêu cầu gửi lại

Cùng mã ý định và cùng nội dung đã được chấp nhận phải nối về cùng giao dịch và bộ ưu đãi của giao dịch đó. Không chạy lại G50/O100 theo danh mục hiện tại rồi tạo thêm đơn, giữ thêm tồn hoặc dùng thêm lượt mã.

Nếu cùng mã nhưng số lượng, chào bán hoặc phiên bản giỏ khác, đây là xung đột nội dung, không phải một lần gửi lại hợp lệ. Kết quả cần yêu cầu xử lý rõ; không tự ghép tiền của ý định cũ với dòng của ý định mới.

Khi lần đầu chưa rõ thành công hay chưa, cần tra cứu và đối soát trạng thái theo tham chiếu. Không gọi mọi lần không nhận được phản hồi là chưa có giao dịch.

### 9.4. Hủy, trả và tiền đến sau

Hủy một dòng chưa giao, trả một phần đã giao và hoàn tiền là ba sự kiện khác nhau. Dữ liệu phải chỉ rõ lượng nào được chấp thuận, khoản tiền nào có nghĩa vụ hoàn và kết quả tiền thực tế nào đã xảy ra.

Tiền đến sau khi đơn chờ đã hết quyền thực hiện không tự phục hồi các ưu đãi hoặc tồn cũ. Ghi nhận khoản thu thực, không bỏ qua vì đơn đã kết thúc; sau đó giải quyết nghĩa vụ tiền theo quyết định phù hợp. Ngược lại, một đơn đã thu trong quyền hợp lệ không được hủy bởi tác vụ hết hạn của giai đoạn trước chỉ vì tác vụ đó chạy muộn.

## 10. Hồ sơ quy tắc và đầu ra bàn giao

Không cần ép mọi chương trình vào một công thức duy nhất. Cần một bộ thông tin đủ để cùng đầu vào tạo cùng kết quả nghiệp vụ và tái hiện được phần tiền đã chấp nhận.

| Nhóm thông tin | Nội dung tối thiểu |
|---|---|
| Danh tính | Mã và phiên bản chương trình, phạm vi kênh/thị trường, thời gian và nguồn duyệt |
| Quyền người mua | Nhóm khách, giới hạn lượt, nguồn xác nhận và trạng thái chưa rõ |
| Đơn vị áp dụng | Dòng, phần lượng, khóa nhóm, giỏ; số lần trong từng phạm vi |
| Tập góp | Quy tắc chọn dòng/lượng, gộp trùng và loại trừ |
| Cơ sở điều kiện | Tầng tiền hoặc lượng, đơn vị, dấu bằng, làm tròn và thời điểm đánh giá |
| Tập hưởng | Dòng/lượng/thành phần nhận quyền lợi, không suy tự động từ tập góp |
| Biểu thức lợi ích | Tỷ lệ, số tiền, lượng quà, trần tiền/lượng và cách giải quyết phần vượt |
| Kết hợp | Quan hệ với các chương trình và giá đặc biệt; thứ tự hoặc chính sách chọn phương án |
| Phân bổ | Tổng nguồn, tập nhận, trọng số, phần dư, khóa đồng hạng và chia xuống lượng |
| Cam kết | Điểm kiểm tra có thẩm quyền, quyền giữ tạm, hạn và điều kiện chuyển trạng thái |
| Sau mua | Bảo lưu hoặc điều chỉnh quyền lợi, phân bổ lịch sử, giới hạn hoàn lũy kế |
| Bằng chứng | Phiên bản giỏ, lựa chọn bán, kết quả từng quy tắc, lý do không áp dụng, liên kết giao dịch |

### 10.1. Bảng quyết định rút gọn

| Mã | Điều kiện | Kết quả mong đợi |
|---|---|---|
| R01 | A đủ quyền L10 nhưng dòng khác không thuộc tập hưởng | Chỉ giảm trên lượng A hợp lệ; không lan qua dòng khác |
| R02 | Hai dòng cùng SKU bị tách để vượt trần mỗi đơn | Chuẩn hóa phạm vi; tổng quyền lợi không vượt trần đã chọn |
| R03 | A thuộc hai nhóm trong một hợp xét ngưỡng | A góp đúng một lần trong hợp |
| R04 | Nhóm S1 đạt G50, S2 không tham gia | C không góp/nhận G50; tổng giảm G50 vẫn 50.000đ |
| R05 | Tập góp đạt nhưng không còn dòng hưởng hợp lệ | Không tạo tiền âm hoặc gán giảm vào thành phần tùy ý |
| R06 | O100 đạt theo tầng sau nhóm | Một quyền lợi 100.000đ; tổng phân bổ dòng đúng 100.000đ |
| R07 | Khách đổi nhà bán hoặc bỏ dòng trước nhận | Tái đánh giá các phụ thuộc và xác nhận bộ tiền/quyền mới |
| R08 | Chương trình hết lượt hoặc không giữ được tồn tại điểm nhận | Không thu theo tổng chưa được xác nhận; xử lý giữ tạm theo chính sách |
| R09 | Cùng ý định/cùng nội dung đã nhận được gửi lại | Cùng giao dịch, không thêm giữ/tài trợ/lượt mã/thu tiền |
| R10 | Đơn đã mua có phần trả được chấp thuận | Xác định nghĩa vụ theo đúng dòng/lượng và lịch sử; không tính giỏ mới |
| R11 | Khoản hoàn chưa rõ hoặc kết quả gửi lặp | Không tạo nghĩa vụ hoặc khoản hoàn trùng; theo dõi đúng tham chiếu |
| R12 | Phản hồi giỏ cũ về sau phản hồi mới | Không ghi đè kết quả hiện hành, kể cả khi hai tổng trùng nhau |

### 10.2. Luồng quyết định

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh"] --> B["Xác định dòng, lượng và quyền mua"]
    B --> C["Chọn giá nền và ứng viên ưu đãi"]
    C --> D["Xác định tập góp, tập hưởng và khóa nhóm"]
    D --> E{"Đủ dữ kiện và chính sách kết hợp rõ?"}
    E -- "Không" --> F["Báo chưa xác định; không chốt tổng giả"]
    E -- "Có" --> G["Tính dòng, nhóm, giỏ theo phụ thuộc đã chọn"]
    G --> H["Phân bổ từng khoản xuống dòng và lượng"]
    H --> I["Đối chiếu tổng, trần và phiên bản"]
    I --> J{"Khách xác nhận và giữ được các quyền cần thiết?"}
    J -- "Không" --> K["Kết thúc giữ tạm hoặc trả tổng mới để xác nhận"]
    J -- "Có" --> L["Nhận giao dịch, lưu tiền và quyền lịch sử"]
    L --> M["Gửi lại nối cùng kết quả, không nhân tác động"]
    L --> N["Hủy hoặc trả phần lượng theo quyết định riêng"]
    N --> O["Theo dõi nghĩa vụ và kết quả hoàn không trùng"]
```

Sơ đồ không yêu cầu mọi cửa hàng phải dùng thứ tự L10/G50/O100. Nó yêu cầu **thứ tự đã chọn** được áp dụng nhất quán và điểm chấp nhận bảo vệ cả tiền lẫn quyền mua. Tính được một tổng xem trước không thay thế được kiểm tra tồn hoặc ngân sách tại điểm đó.

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Đúng phạm vi dòng:** Với A/B/C ở mục 8, L10 chỉ tạo 60.000đ cho A; B và C không có phân bổ của L10.
2. **Không nhân quyền qua tách dòng:** Với ưu đãi cố định tối đa một lần mỗi đơn, tách cùng lượng thành nhiều dòng không làm tăng tổng giảm; nếu chính sách thực sự theo từng đơn vị thì gộp dòng không làm mất quyền.
3. **Đúng biến thể và bên bán:** Cùng sản phẩm cha nhưng biến thể hoặc chào bán bị loại không được hưởng qua thông tin của một lựa chọn khác.
4. **Phân biệt các tập:** Chương trình mua áo giảm túi chỉ dùng áo làm điều kiện và phân bổ tiền giảm vào túi đủ quyền; không chia ngược cho mọi dòng góp ngưỡng.
5. **Không đếm trùng nhóm:** Một A thuộc cả hai nhãn trong hợp xét ngưỡng chỉ góp một lần; số tiền điều kiện không tăng khi thêm nhãn thứ hai.
6. **Đúng số lần theo khóa nhóm:** Chính sách mỗi nhà bán có kết quả khác chính sách gộp xuyên nhà bán đúng như cấu hình đã chọn; chia kiện không nhân quyền giảm.
7. **Ngưỡng tại biên:** Các ca 899.999đ, 900.000đ và 900.001đ của G50 được tính trên cùng tầng tiền sau giảm dòng; chỉ hai ca sau đạt theo dấu bằng đã chọn.
8. **Thứ tự không bị đảo:** G1 dùng 940.000đ cho G50 và 1.090.000đ cho O100; không xét O100 trên tổng nền hoặc tổng gồm phí.
9. **Bảo toàn từng chương trình:** Phân bổ G50 là A 28.723đ/B 21.277đ/C 0đ; O100 là A 46.906đ/B 34.745đ/C 18.349đ; mỗi tổng khớp quyền lợi riêng.
10. **Phần dư ổn định:** Đảo thứ tự hiển thị hoặc gửi lại cùng bản tính không đổi bên nhận đồng dư hay thực trả của phần lượng đã chốt.
11. **Giới hạn nhận giảm:** Mã vượt giá trị tập hưởng không làm tiền hàng âm; phần chưa dùng không trở thành khoản hoàn hoặc giảm phí ngoài phạm vi.
12. **Đổi giỏ trước nhận:** G2 bỏ B cho tổng có phí 760.000đ; G3 bỏ C cho tổng 910.000đ. Không giữ ưu đãi đã mất điều kiện, chỉ nhận đơn sau xác nhận phù hợp.
13. **Tồn cuối:** Hai khách tranh một A chỉ có tối đa một đơn vị được cam kết; bên không được A không phát sinh đơn/thu theo giỏ cũ chưa được xác nhận lại.
14. **Quyền lợi cuối:** Khi hết lượt O100 tại điểm nhận nhưng hàng còn, hệ thống không âm thầm thu tăng 100.000đ; kết quả và giữ tạm tuân theo phương án xử lý đã chốt.
15. **Gửi lại và xung đột:** Cùng ý định/cùng nội dung trả cùng giao dịch không tăng lượt hay thu; cùng mã khác số lượng hoặc chào bán được nhận diện là xung đột.
16. **Hoàn đúng phần lịch sử:** D1 trả A-1 được chấp thuận cho nghĩa vụ 232.185đ; sau hoàn thành công, đối chiếu thu ròng 777.815đ, không chạy lại ngưỡng G50/O100.
17. **Không hoàn trùng:** Kết quả RF1 thành công gửi hai lần chỉ ghi một khoản; trạng thái chưa rõ không được tự tạo thêm yêu cầu hoàn độc lập vượt quyền còn lại.
18. **Phản hồi đúng phiên bản:** Kết quả G1 cũ không ghi đè G2 dù đến muộn hoặc dù tổng hai bản bằng nhau; phần hiển thị vẫn giải thích đúng tập hưởng, phí và quyền quà hiện hành.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách đặc tả lại |
|---|---|---|
| Nhập mã ở giỏ nên mã áp cho mọi dòng | Dòng hoặc nhà bán bị loại vẫn nhận giảm | Ghi riêng phạm vi kích hoạt, tập góp và tập hưởng |
| Dòng giao diện là đơn vị cấp quyền | Khách tách dòng để nhận nhiều lần hoặc bị mất quyền khi gộp | Chốt đơn vị lượng và trần theo phạm vi nghiệp vụ |
| Cộng tổng các danh mục chồng nhau | Một chiếc góp ngưỡng nhiều lần | Dựng hợp dòng/lượng không trùng hoặc phân chia lượng rõ |
| Nhóm khuyến mãi chính là nhóm giao | Tách kiện làm đổi số lần giảm, thuế hoặc tài trợ | Dùng khóa nhóm riêng cho từng mục đích |
| Mọi dòng góp ngưỡng đều nhận tiền giảm | Hoàn sai dòng và chuyển ưu đãi sang hàng không hưởng | Xác định tập hưởng/phân bổ độc lập |
| Áp ba chương trình theo thứ tự lặp của hệ thống | Kết quả thay đổi theo thứ tự dữ liệu | Chốt phụ thuộc và quan hệ kết hợp trước khi tính |
| Chỉ lưu tổng giảm 210.000đ | Không tái hiện được từng nguồn giảm và quyền hoàn | Lưu quyền lợi và phân bổ của mỗi chương trình theo dòng/lượng |
| Làm tròn từng phần rồi bỏ chênh lệch | Tổng dòng lệch tổng giỏ, trả hết vẫn dư tiền | Có tổng nguồn, chia dư và khóa ổn định |
| Số dư trả tiền được tính thành giảm giá | Thổi phồng lợi ích và làm mất quyền hoàn nguồn | Tách nghĩa vụ sau giảm khỏi phương tiện dùng để trả |
| Đạt ngưỡng trên giỏ xem trước là đã giữ quyền | Hết hàng/lượt nhưng vẫn nhận đơn sai tiền | Kiểm và bảo vệ các quyền ở điểm chấp nhận có thẩm quyền |
| Hoàn sau mua bằng giỏ còn lại hiện tại | Tự thu hồi ưu đãi hoặc hoàn sai thực trả | Dùng chính sách sau mua và phân bổ lịch sử của đúng phần lượng |
| Gửi yêu cầu hoàn đồng nghĩa đã hoàn | Thông báo sai, timeout gây phát lệnh và hoàn lặp | Tách nghĩa vụ, yêu cầu, tham chiếu và kết quả thực tế |

Khi rà một đặc tả, nên tìm một dòng mà tổng đúng nhưng quyền sai: ví dụ chuyển 10.000đ giảm từ A sang C rồi bù ngược để tổng không đổi. Nếu bộ kiểm thử chỉ đối chiếu tổng cuối và vẫn cho qua, nó chưa chứng minh được phạm vi ưu đãi.

## Bài thực hành

### Bài 1. Một nhóm đạt ngưỡng không có nghĩa mọi dòng được giảm

Ba dòng đã có giá hợp lệ, đều được mua, không có thuế/phí tách riêng:

- A của S1: hai chiếc, 250.000đ/chiếc; thuộc nhóm thời trang.
- B của S1: một chiếc 300.000đ; thuộc nhóm thời trang.
- C của S2: một chiếc 200.000đ; thuộc nhóm gia dụng.

L10 giảm 10% toàn bộ lượng A. G40 giảm 40.000đ một lần cho nhóm thời trang S1 nếu tiền sau L10 từ 750.000đ, phân bổ theo tiền sau L10. O80 giảm 80.000đ cho toàn giỏ nếu tiền hàng sau nhóm từ 900.000đ, phân bổ vào mọi dòng theo tiền sau nhóm. Cho phép kết hợp L10 → G40 → O80. Không có trần khác, dùng đồng nguyên và phần dư lớn nhất.

1. Xác định tập góp, tập hưởng và tiền cơ sở của G40.
2. Tính phân bổ G40 và tiền sau nhóm của từng dòng.
3. Giỏ có O80 không, và tổng tiền hàng cuối là bao nhiêu?
4. Nếu C bị bỏ **trước nhận đơn**, tính lại tổng và chỉ rõ quyền nào đổi.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. A sau L10 còn 450.000đ; B là 300.000đ, C là 200.000đ. G40 chỉ xét A/B thuộc S1, cơ sở 750.000đ và đạt đúng biên. A/B là tập hưởng; C không góp hoặc nhận G40.
2. Tỷ trọng 450:300 là 3:2. A nhận 24.000đ, B nhận 16.000đ. Sau nhóm: A 426.000đ, B 284.000đ, C 200.000đ, tổng 910.000đ.
3. O80 đạt. Tổng cuối là 830.000đ. Nếu phân bổ: A lý thuyết 37.450,549đ, B 24.967,033đ, C 17.582,418đ. Phần nguyên cộng 79.999đ; đồng còn lại cho A. Giảm O80 A 37.451đ/B 24.967đ/C 17.582đ. Thực trả A 388.549đ/B 259.033đ/C 182.418đ, cộng 830.000đ.
4. Bỏ C: A/B sau L10 vẫn 750.000đ, G40 vẫn đạt và còn 710.000đ. Không đạt O80; tổng tiền hàng mới là 710.000đ. Không giữ O80 chỉ vì giỏ trước đạt, cũng không tính đây là hoàn tiền của giao dịch đã nhận.

</details>

### Bài 2. Chống đếm trùng và nhân quyền lợi

Một chương trình giảm 60.000đ một lần cho giỏ nếu **hợp** hàng thuộc danh mục X hoặc thương hiệu M có tiền hàng sau giảm dòng từ 600.000đ. Toàn bộ khoản giảm chia vào những dòng thuộc hợp đó theo tiền sau giảm dòng. D có giá trị 400.000đ, thuộc cả X và M; E có 200.000đ, chỉ thuộc X; F có 100.000đ, không thuộc tập nào. Không có các ưu đãi khác, thuế/phí hoặc trần bổ sung.

Một chương trình khác, xét độc lập, giảm 15.000đ cho SKU Z một lần mỗi đơn, bất kể số dòng. Khách mua hai Z rồi tách thành hai dòng số lượng một.

1. Cơ sở ngưỡng của chương trình thứ nhất là bao nhiêu? Vì sao không phải 1.000.000đ hoặc 700.000đ?
2. Tính phần giảm cho D/E/F và tiền hàng cuối giỏ D/E/F.
3. Nếu chia D thành hai dòng 200.000đ cùng quyền, tổng giảm có đổi không? Cần bảo vệ thông tin nào?
4. Hai dòng Z được nhận tổng bao nhiêu từ chương trình độc lập? Nếu điều khoản đổi thành “15.000đ mỗi chiếc”, kết quả thay đổi thế nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Hợp gồm D/E không trùng, cơ sở 600.000đ và đạt dấu bằng. 1.000.000đ là kết quả đếm D hai lần qua X và M; 700.000đ đã đưa F ngoài phạm vi vào ngưỡng.
2. D nhận 40.000đ, E 20.000đ, F 0đ. Thực trả D 360.000đ/E 180.000đ/F 100.000đ, tổng 640.000đ. Đây là một quyền lợi 60.000đ, không phải hai quyền lợi theo hai nhãn.
3. Tổng quyền lợi vẫn 60.000đ nếu nội dung mua không đổi. Cần giữ danh tính lựa chọn bán, lượng, phạm vi một lần mỗi giỏ và quan hệ chuẩn hóa để cách tách dòng không tạo thêm quyền. Có thể chia phần của D cho hai dòng tương ứng, nhưng không cấp lại 60.000đ cho từng dòng.
4. Điều khoản một lần mỗi đơn cho tổng 15.000đ, không phải 30.000đ. Nếu thực sự là mỗi chiếc và không có giới hạn khác, hai chiếc được giảm 30.000đ; gộp chúng vào một dòng cũng không được làm mất quyền của chiếc thứ hai. Hai chương trình trong bài là những ca độc lập, không cộng chúng vào một giỏ chung không được đề cho.

</details>

### Bài 3. Giữ đúng quyền trước nhận và tiền sau mua

Giỏ H gồm A của S1, hai chiếc giá 300.000đ/chiếc, và B của S2, một chiếc giá 400.000đ. Giá đã gồm phần thuế trong giá giả định; không có thuế tách riêng. Mã K100 giảm 100.000đ khi tổng tiền hàng trước mã từ 900.000đ; tập góp và tập hưởng là A/B, không có giảm dòng/nhóm khác. Phân bổ K100 theo tiền hàng: A nhận 60.000đ, B nhận 40.000đ. Phí giao 20.000đ không giảm, không hoàn theo chính sách bài. Sau nhận, bảo lưu ưu đãi của phần giữ lại khi trả hàng hợp lệ. A chia thực trả đều theo chiếc.

Xét ba nhánh **độc lập**:

- Nhánh H1: khách bỏ một A trước nhận đơn.
- Nhánh H2: hai khách cùng gửi giỏ có một A trong khi chỉ còn một A khả dụng; mỗi người đã xem được báo giá, chưa có giữ tồn hoặc giao dịch nào.
- Nhánh H3: H gốc đã được nhận thành D-H, thu đủ thành công và giao đủ. Khách trả một A, được chấp thuận; chưa có hoàn trước đó. Kết quả hoàn thành công RF-H sau đó gửi hai lần. Giá bán A hiện tại đã tăng lên 350.000đ.

1. Tính tiền H gốc và H1, gồm phí. H1 có được giữ K100 không?
2. Nêu kết quả cần kiểm ở H2 đối với tồn, tổng được xác nhận và yêu cầu gửi lại; không cần giả định khách nào thắng.
3. Tính nghĩa vụ hoàn H3 và thu ròng sau hoàn thành công. Giá mới có thay căn cứ không?
4. Phản hồi “đã hoàn” được phép xuất hiện từ khi nào? Nếu RF-H chưa rõ kết quả thì cần tránh hành vi gì?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. H gốc có tiền hàng 1.000.000đ, giảm 100.000đ còn 900.000đ, cộng phí thành 920.000đ. H1 có một A và B, tiền hàng 700.000đ, không đạt mã; tổng mới 720.000đ. Phải xác nhận bản mới, không giữ phần mã của H gốc. Đây là đổi giỏ trước nhận, không phải trả hàng.
2. H2 chỉ được chấp nhận tối đa một A cho hai người; việc xem báo giá không giữ chiếc cuối. Bên không giữ được A không được bị thu như thể toàn giỏ cũ vẫn thực hiện được. Nếu thay phần mua hoặc mất quyền mã, cần bộ tiền/quyền mới và xác nhận phù hợp. Cùng ý định/cùng nội dung đã nhận nối cùng giao dịch, không giữ/thu/dùng mã thêm; cùng mã khác nội dung phải được nhận diện là xung đột. Không tự giả định việc còn đủ tiền bảo đảm đủ tồn hoặc ngân sách mã.
3. A thực trả 540.000đ cho hai chiếc, mỗi chiếc 270.000đ; B 360.000đ. Nghĩa vụ hoàn một A là 270.000đ. Khi hoàn thành công, thu ròng còn 650.000đ = A giữ 270.000đ + B 360.000đ + phí 20.000đ. Giá mới 350.000đ không thay căn cứ lịch sử và không xét lại ngưỡng như H1. Hai thông báo RF-H chỉ ghi một kết quả, không thành 540.000đ hoàn.
4. Chỉ ghi đã hoàn khi có xác nhận kết quả thực tế phù hợp từ bên xử lý, không phải khi lập nghĩa vụ hoặc phát yêu cầu. Nếu chưa rõ, giữ theo dõi đúng tham chiếu và đối soát; không tự kết luận thất bại rồi tạo khoản hoàn mới độc lập, không giải phóng quyền hoàn đang chờ để lần khác dùng trùng.

</details>

### Bài 4. Thiết kế ba phạm vi khi nhóm chồng nhau và một dòng bị loại

Ca độc lập, giá đều đã gồm mọi phần thuế trong giá; không có thuế tách riêng. Giỏ J có A của S1 gồm hai chiếc 200.000đ/chiếc, thuộc thời trang và nhãn M; B của S1 một chiếc 300.000đ, chỉ thuộc thời trang; C của S2 một chiếc 300.000đ, chỉ thuộc M; D là thẻ quà tặng được bán bởi S2 giá 100.000đ, được mua nhưng bị loại khỏi toàn bộ các tập khuyến mãi dưới đây. Phí giao cố định 20.000đ, không giảm/không hoàn trong bài. Tồn, quyền khách và lượt chương trình đủ tại lần nhận gốc; đơn được thanh toán trước bằng một nguồn tiền.

Cho phép kết hợp L10 → G60 → O90. L10 giảm 10% toàn bộ A. G60 giảm 60.000đ một lần cho nhóm thời trang của S1 nếu tiền sau L10 từ 600.000đ, chia theo tiền sau L10. O90 xét **hợp không trùng** của thời trang hoặc M sau G60; từ 900.000đ giảm 90.000đ, chia theo tiền sau G60 trong hợp đó. Mọi ngưỡng bao gồm bằng; đồng nguyên, chia dư theo phần lẻ lớn nhất, đồng hạng theo mã ổn định. Sau nhận, bảo lưu phân bổ và ưu đãi của phần giữ khi trả hợp lệ.

1. Xác định các tập của G60/O90; giải thích vì sao A không góp O90 hai lần và D không được chia giảm.
2. Tính tiền từng lớp, phân bổ G60/O90 và tổng có phí. Chia thực trả A xuống hai chiếc ổn định.
3. Nhánh độc lập J2 bỏ C **trước nhận**: tính lại tổng và nêu xác nhận cần có. Một kết quả J cũ về muộn được xử lý thế nào?
4. Nhánh khác: J gốc đã nhận thành DJ, thu đủ và giao đủ; C được chấp thuận trả, chưa có hoàn nào. Tính nghĩa vụ hoàn và thu ròng sau thành công; nêu cách xử lý kết quả hoàn lặp hoặc chưa rõ.
5. Viết hai tiêu chí Given–When–Then kiểm đúng phạm vi khi tách A thành hai dòng và khi hết lượt O90 ngay tại điểm nhận.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. G60 chỉ xét và chia vào A/B thuộc thời trang S1; C không thuộc nhà bán đó, D bị loại. O90 gồm hợp A/B/C, mỗi phần lượng chỉ một lần dù A có cả hai nhãn. D vẫn có tiền phải trả 100.000đ nhưng không tạo ngưỡng hoặc nhận giảm; quyền mua và quyền khuyến mãi là hai quyết định khác nhau.
2. L10 giảm A 40.000đ, còn A 360.000đ/B 300.000đ/C 300.000đ/D 100.000đ. G60 có cơ sở 660.000đ, đạt ngưỡng: A nhận 32.727đ, B 27.273đ theo phần dư lớn nhất; sau nhóm A 327.273đ/B 272.727đ/C 300.000đ/D 100.000đ. O90 xét 900.000đ của A/B/C, đạt đúng biên; các phần lý thuyết 32.727,3đ/27.272,7đ/30.000đ nên chia A 32.727đ/B 27.273đ/C 30.000đ/D 0đ. Thực trả A 294.546đ/B 245.454đ/C 270.000đ/D 100.000đ, tiền hàng 910.000đ; thêm phí là **930.000đ**. A chia hai phần 147.273đ, không có đồng dư ở lớp thực trả cuối này. Mỗi tổng nguồn G60/O90 khớp riêng, không chỉ khớp tổng giảm 190.000đ.
3. J2 vẫn có L10 và G60 như cũ, nhưng hợp sau nhóm chỉ A/B với 600.000đ nên không có O90. Tiền hàng là A 327.273đ + B 272.727đ + D 100.000đ = 700.000đ; tổng có phí **720.000đ**, cần khách xác nhận bộ quyền/tiền mới trước nhận. Kết quả J đến muộn không ghi đè J2 vì khác phiên bản và tập mua, dù cách hiển thị có thể đã thay.
4. Nghĩa vụ hoàn C là **270.000đ** theo phân bổ DJ, không phải 300.000đ hoặc tính lại như J2. Sau xác nhận thành công, thu ròng **660.000đ** = A 294.546đ + B 245.454đ + D 100.000đ + phí 20.000đ. Cùng kết quả chỉ ghi một khoản hoàn. Nếu chưa rõ kết quả, giữ liên kết nghĩa vụ và tham chiếu, đối soát trước khi có quyết định xử lý tiếp; không giải phóng quyền đang chờ để tạo khoản hoàn độc lập lần hai.
5. **Ca tách dòng:** Cho J giữ cùng lượng A×2 và cùng chào bán, khi hiển thị A thành hai dòng, thì G60 vẫn tổng 60.000đ, O90 vẫn 90.000đ và không đếm A hai lần qua nhãn; phân bổ theo quan hệ lượng chuẩn hóa ổn định. **Ca lượt cuối:** Cho khách xác nhận 930.000đ nhưng O90 hết lượt ở điểm nhận, khi kiểm tra cuối thất bại, thì không nhận/thu giỏ theo tổng chưa được xác nhận mới; kết thúc giữ tạm theo chính sách và đưa bộ tiền/quyền mới cho khách. Nếu bỏ O90 mà các đầu vào khác giữ nguyên, tổng mới có phí là 1.020.000đ, không tự thu thêm 90.000đ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ưu đãi nhập bằng mã ở trang thanh toán vẫn có thể chỉ áp cho một dòng?
2. Khi nào tập góp điều kiện khác tập hưởng và tập phân bổ? Nêu một ví dụ không dùng số tiền.
3. Một dòng thuộc hai danh mục có được góp ngưỡng hai lần không? Điều gì phải được chốt nếu hai chương trình khác nhau cùng nhắm tới dòng đó?
4. Vì sao chia kiện không được tự nhân một ưu đãi theo nhóm nhà bán?
5. Nếu tổng giảm vẫn đúng nhưng chuyển một phần giảm từ A sang C bị loại, bộ nghiệm thu cần phát hiện bằng bằng chứng nào?
6. Vì sao sau trả một phần không mặc nhiên chạy lại thuật toán tính giỏ mới, và vì sao timeout hoàn không đồng nghĩa thất bại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Ô nhập chỉ là cách kích hoạt. Phạm vi được định nghĩa bởi luật và tập hưởng, nên mã có thể chỉ giảm đúng SKU, biến thể hoặc lượng được chỉ định mà không lan tới mọi dòng.
2. Trong “mua áo được giảm túi”, áo chứng minh điều kiện còn túi nhận tiền giảm; phân bổ đi vào túi đủ quyền. Phí giao được giảm là ví dụ tập hưởng ở thành phần phí, không đồng nhất với những dòng góp ngưỡng.
3. Trong một hợp danh mục, cùng phần lượng chỉ xuất hiện một lần. Với hai chương trình, phải chốt quyền kết hợp, thứ tự/cơ sở và có được dùng lại cùng lượng hay không; tư cách ứng viên không tự cho hai quyền lợi.
4. Khóa nhóm nhà bán và phạm vi một lần trong giỏ không đổi chỉ vì vận hành chia giao. Nếu mỗi kiện lại cấp quyền, số tiền phụ thuộc cách đóng gói thay vì điều khoản khách đã xác nhận.
5. Cần đối chiếu nguồn chương trình, tập hưởng và phân bổ từng dòng/lượng với bộ kỳ vọng, không chỉ tổng. Liên kết chương trình–dòng cho thấy C có nhận nhầm khoản thuộc G50 hay không, dù một dòng khác bị giảm bù.
6. Giỏ mới xét điều kiện hiện tại trước cam kết; trả sau mua giải quyết phần giao dịch lịch sử theo chính sách đã nhận, có phân bổ và hoàn lũy kế. Timeout chỉ là chưa có kết quả chắc chắn; cần theo dõi tham chiếu và quyền đang chờ, không tự phát khoản tiền mới gây hoàn trùng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ưu đãi chỉ rõ phạm vi dòng, khóa nhóm hoặc giỏ, cùng đơn vị lượng và số lần cấp quyền.
- [ ] Tập góp, tập hưởng và tập phân bổ được ghi riêng; có ca cả ba khác nhau hoặc dòng được mua nhưng bị loại khỏi ưu đãi.
- [ ] Biến thể, chào bán, nhà bán và đơn vị bán được bảo toàn; tách/gộp dòng không nhân hoặc làm mất quyền theo điều khoản.
- [ ] Nhóm chồng nhau dùng hợp không trùng hoặc quy tắc chia lượng rõ; chia kiện không đổi khóa nhóm khuyến mãi.
- [ ] Ngưỡng có tầng tiền, thành phần loại trừ, đơn vị, dấu bằng và ca ngay dưới/đúng/trên biên.
- [ ] Thứ tự và quyền kết hợp đã chốt; một phép lặp hay thứ tự phản hồi không thay đổi kết quả.
- [ ] Tổng mỗi chương trình bằng tổng phân bổ hợp lệ; trần tiền/lượng không tạo dòng âm hoặc chuyển giảm sang bên không hưởng.
- [ ] Phần dư và chia xuống lượng có khóa ổn định; đổi thứ tự hiển thị không thay tiền lịch sử của chiếc trả.
- [ ] Bỏ dòng hoặc đổi nhà bán trước nhận làm mới các quyền phụ thuộc và được khách xác nhận; bản cũ không ghi đè bản mới.
- [ ] Hai khách tranh tồn/lượt cuối không vượt giới hạn; mất quyền không âm thầm làm tăng số tiền thu so với xác nhận.
- [ ] Cùng ý định/cùng nội dung nối cùng giao dịch; khác nội dung được phát hiện, không dùng thêm lượt, giữ hoặc thu thêm do gửi lại.
- [ ] Trả từng phần bám dòng/lượng và phân bổ gốc; nghĩa vụ, kết quả chưa rõ và hoàn thành công được tách, tổng hoàn không dùng trùng quyền.

## Kết luận

Kết quả phân tích đạt yêu cầu khi có thể đi từ một câu khuyến mãi tới tập góp điều kiện, tập hưởng, một quyền lợi có giới hạn, phân bổ xuống dòng/lượng và bằng chứng của giao dịch đã nhận. Dòng, nhóm và toàn giỏ là những phạm vi phối hợp với nhau; không phạm vi nào được dùng để che mất tiền và quyền lợi của một phần đơn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và mô hình tham khảo, không khẳng định thứ tự L10/G50/O100, khóa nhóm S1 hay chính sách bảo lưu của ví dụ là mặc định Shopify. Khi áp dụng nền tảng cụ thể, phải kiểm tra phiên bản và điều khoản chương trình tương ứng.

1. [Shopify Admin API — DiscountApplication](https://shopify.dev/docs/api/admin-graphql/latest/interfaces/DiscountApplication): Tra cứu ý định áp dụng, loại đối tượng đích, cách phân bổ và thứ tự của một nguồn giảm.
2. [Shopify Admin API — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): Tra cứu khoản giảm thực tế trên từng dòng và liên kết về nguồn áp dụng, phục vụ phân biệt luật với kết quả phân bổ.
3. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations): Đối chiếu việc phân lớp giảm sản phẩm, đơn và phí giao, cùng quyền kết hợp cần được cấu hình rõ.
4. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders): Tham khảo xử lý hoàn toàn bộ hoặc một phần, tách lựa chọn phần hàng, khoản tiền và phí giao.
